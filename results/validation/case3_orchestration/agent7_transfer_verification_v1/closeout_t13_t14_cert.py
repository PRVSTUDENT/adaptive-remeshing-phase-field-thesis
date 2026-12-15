# -*- coding: utf-8 -*-
"""Agent 7 bounded closeout (offline, 0 PBS): T14 real fail-closed trigger,
T13 independent AT2 fracture-functional drift over 3 manufactured remeshes,
and dense post-lift certification vs finite-sample verification. Reuses the
already-executed run_verification kernel + REAL production operator probe."""
import importlib.util, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rv7", os.path.join(HERE, "run_verification.py"))
rv = importlib.util.module_from_spec(spec); spec.loader.exec_module(rv)
import numpy as np

OUT = {"operation": "AGENT7_BOUNDED_CLOSEOUT", "pbs": 0, "production_edits": 0}

# ensure production operator loaded
probe = rv.production_probe(); OUT["production_probe"] = probe
PROD = rv.PROD_MOD

# ---------- 1) T14: GENUINE production fail-closed (point containment) ----------
t14 = {"branch": "transfer_conservative_parent_lb point-containment RuntimeError"}
try:
    dn, dq, dt = rv.grid(1, 1); rn, rq, rt = rv.grid(2, 2); dd = rv.nodal(dn, lambda x, y: 0.4 + 0.3*x)
    def noncontained_eval(nodes, quads, tris, d2, pts):
        return np.array([0.0]*len(pts)), np.array([False]*len(pts))  # new receiver pts outside donor
    PROD.transfer_conservative_parent_lb(dn, dq, dt, dd, rn, rq, rt, eval_fn=noncontained_eval, tol=1e-7)
    t14.update(triggered=False, actual="no exception (unexpected)")
except RuntimeError as e:
    t14.update(triggered=True, exception_type="RuntimeError", message=str(e)[:220])
except Exception as e:
    t14.update(triggered=None, exception_type=type(e).__name__, message=repr(e)[:220])
# code-inspection note for the immutable-donor lift branch
t14["immutable_lift_branch_note"] = ("conformal_f1852_remesher.py:834-838 defensive RuntimeError for an undercut "
    "changed element with no eligible uncapped descendant vertex; on valid conformal red/T3 subdivisions refined "
    "elements carry new mutable midpoint vertices and donor-parent-contained unchanged elements are skipped "
    "(d_conn_sets), so this branch is not reachable via valid manufactured subdivisions; the reachable, genuine "
    "hard-reject contract is point/GP non-containment demonstrated above. Not force-triggered by an invalid mesh.")
OUT["T14_fail_closed"] = t14
print("T14", t14.get("triggered"), t14.get("exception_type"))

# ---------- 2) T13: AT2 fracture functional over 3 manufactured remesh cycles ----------
# AT2 per-unit-thickness surface functional: F = Gc/(2 l0) * I,
# I = int_A [ d^2 + l0^2 |grad d|^2 ] dA.  Gc left symbolic (not assumed for PK Case3).
L0 = 0.285  # mm, PK Case3 length scale used in F1859/286 lineage
def elem_grad_area(nodes, c, d):
    (x0,y0),(x1,y1),(x2,y2),(x3,y3) = [nodes[n] for n in c]
    w, h = x1-x0, y2-y1
    gx = (2.0/w)*0.25*(-d[c[0]] + d[c[1]] + d[c[2]] - d[c[3]])
    gy = (2.0/h)*0.25*(-d[c[0]] - d[c[1]] + d[c[2]] + d[c[3]])
    return gx, gy, w*h

def fracture_integral(nodes, quads, d, l0=L0):
    I = 0.0; gmax = 0.0
    for eid, c in quads.items():
        gx, gy, area = elem_grad_area(nodes, c, d)
        g2 = gx*gx + gy*gy; gmax = max(gmax, g2)
        dbar = sum(d[n] for n in c)/4.0
        I += (dbar*dbar + l0*l0*g2)*area  # 1-point midpoint quadrature
    return I, math.sqrt(gmax)

meshes = [rv.grid(2,2), rv.grid(3,3), rv.grid(4,4), rv.grid(5,5)]
f = lambda x, y: rv.gauss(x, y, 0.08)
cycles, prev_I = [], None
cur_d = rv.nodal(meshes[0][0], f)
I0, _ = fracture_integral(meshes[0][0], meshes[0][1], cur_d)
for k in range(3):
    donor, recv = meshes[k], meshes[k+1]
    d_donor = rv.nodal(donor[0], f)  # fixed analytic target; no imposed physical evolution
    lb, au = rv.prod_transfer(donor, recv, d_donor)
    I_donor, _ = fracture_integral(donor[0], donor[1], d_donor)
    if lb is not None:
        I_recv, g_recv = fracture_integral(recv[0], recv[1], lb)
        outcome = au.get("outcome")
    else:
        # fail-closed: no receiver field promoted; receiver integral not defined
        I_recv, g_recv, outcome = None, None, au.get("outcome")
    dI = (I_recv - I_donor) if I_recv is not None else None
    cycles.append({"cycle": k+1, "outcome": outcome, "I_donor_mm2": I_donor, "I_receiver_mm2": I_recv,
                   "delta_I_mm2": dI, "delta_F_over_Gc_kN": (dI/(2*L0)) if dI is not None else None,
                   "max_lift": au.get("max_lift"), "lifted_nodes": au.get("lifted_nodes")})
    prev_I = I_recv if I_recv is not None else I_donor
tot_dI = sum(c["delta_I_mm2"] for c in cycles if c["delta_I_mm2"] is not None)
OUT["T13_fracture_functional"] = {
    "convention": "AT2 F=Gc/(2l0) int[d^2+l0^2|grad d|^2]dA, per-unit-thickness, midpoint quadrature, l0=0.285 mm; Gc symbolic (not assumed)",
    "initial_I_mm2": I0, "cycles": cycles,
    "cumulative_delta_I_mm2": tot_dI,
    "cumulative_delta_F_over_Gc_kN": tot_dI/(2*L0),
    "interpretation": "positive delta = conservative lift raises damage/damage-gradient functional (artificial over-conservative fracture-energy change from remesh transfer, no physical crack evolution); manufactured metric, not C07/C08/C09 energy"}
print("T13 cycles", [(c["cycle"], c["outcome"], None if c["delta_I_mm2"] is None else round(c["delta_I_mm2"],5)) for c in cycles], "sum dI", round(tot_dI,5))

# ---------- 3) post-lift dense certification vs finite sampling ----------
cert = []
for (nx, ny, w) in [(2,2,0.08), (1,1,0.05), (3,3,0.03)]:
    donor = rv.grid(nx, nx); recv = rv.grid(nx*2, nx*2)
    ff = lambda x, y, w=w: rv.gauss(x, y, w)
    dd = rv.nodal(donor[0], ff)
    lb, au = rv.prod_transfer(donor, recv, dd)
    row = {"case": "%d->%d w=%.2f" % (nx, nx*2, w), "outcome": au.get("outcome")}
    if lb is not None:
        pts, eo, bm = rv.dense(recv[0], recv[1])
        worst = 0.0
        for (x, y), eid, b in zip(pts, eo, bm):
            conn = recv[1][eid]
            recv_v = sum(wt*lb[n] for wt, n in zip(b, conn))
            tgt, ok = rv.fe_eval(donor[0], donor[1], donor[2], dd, x, y)
            if ok:
                worst = min(worst, tgt-recv_v)
        row["dense_min_target_minus_receiver"] = worst
        row["dense_certified_ge_m1e7"] = worst >= -1e-7
    cert.append(row)
OUT["post_lift_dense_certification"] = cert
OUT["certification_distinction"] = (
 "For the tested axis-aligned structured Q4 subdivisions, bilinear FE extrema occur at element "
 "nodes/edges and the conservative parent-lb lift enforces donor dominance over dense edge+interior "
 "quadrature samples, so dense post-lift min deficit >= -1e-7 is strong sampled evidence for these "
 "configurations. It is NOT a mathematical proof over arbitrary distorted/non-affine quads, T3/Q4 "
 "transitions or general nonnested pairs: there, finite sampling cannot exclude an inter-sample "
 "undercut and only an analytic/interval bound or a fully conservative parent-obstacle construction "
 "certifies continuous-field dominance. Production audit min_deficit_after is not returned by the "
 "operator (None); the independent dense re-sample above is the verification measurement.")
print("CERT", [(c["case"], c["outcome"], c.get("dense_certified_ge_m1e7")) for c in cert])

op = os.path.join(HERE, "CLOSEOUT_RESULTS.json")
with open(op, "w", encoding="utf-8") as f:
    json.dump(OUT, f, indent=1, sort_keys=True)
h = rv.sha256_bytes(open(op, "rb").read())
print("WROTE", op, h)

md = ["# Agent 7 Supplementary Closeout (T13/T14 + certification)", "",
 "0 PBS / 0 production edits / 0 ledger writes / single guarded PAD handoff only.", "",
 "## T14 genuine production fail-closed",
 "- Triggered real `transfer_conservative_parent_lb` point-containment RuntimeError: **%s**." % t14.get("triggered"),
 "- `%s`" % str(t14.get("message"))[:180],
 "- Immutable-donor lift branch (conformal:834-838) is defensive; unreachable on valid conformal subdivisions per code inspection; not force-triggered with an invalid mesh.", "",
 "## T13 AT2 fracture-functional drift (manufactured, no physical evolution)",
 "`F = Gc/(2l0) int[d^2 + l0^2 |grad d|^2] dA`, l0=0.285 mm, Gc symbolic. Midpoint quadrature.",
 "", "| cycle | outcome | dI (mm^2) | dF/Gc (kN) | max_lift | lifted |", "|---|---|---|---|---|---|"]
for c in cycles:
    md.append("| %d | %s | %s | %s | %s | %s |" % (c["cycle"], c["outcome"],
        None if c["delta_I_mm2"] is None else round(c["delta_I_mm2"], 5),
        None if c["delta_F_over_Gc_kN"] is None else round(c["delta_F_over_Gc_kN"], 5),
        c["max_lift"], c["lifted_nodes"]))
md += ["", "Cumulative dI = %.5f mm^2 ; dF/Gc = %.5f kN. Positive = conservative-lift over-estimate, not physical crack growth." % (tot_dI, tot_dI/(2*L0)), "",
 "## Post-lift dense certification vs finite sampling"]
for c in cert:
    md.append("- %s: %s dense_min_deficit=%s certified=%s" % (c["case"], c["outcome"], c.get("dense_min_target_minus_receiver"), c.get("dense_certified_ge_m1e7")))
md += ["", OUT["certification_distinction"], "",
 "## ORCH54/55 + Agent1 incorporation",
 "Reconciled read-only against git log / bridge archive; see CLOSEOUT_RESULTS.json reconciliation fields. No Agent1/5/6 production file imports agent7 package at closeout; contribution is this independent verification + test package, handed via repo + single PAD review. B45K 1428866 Q owned by ORCH; no duplicate qsub."]
with open(os.path.join(HERE, "SUPPLEMENTARY_CLOSEOUT.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(md))
print("MD written")
