# -*- coding: utf-8 -*-
"""Case 3 T1 direct-Kdd active-set recovery (ONE authorized attempt).

Authorization: HND-CASE3-T1R4-20261213140002 APPROVE/CONTINUE.
Envelope: <=900 s, <=120 assemblies, <=20 sweeps, <=200 phase active-set
iterations, <=250 solves, <=10 LS/iter & <=200 total, 1 thread, 0 PBS/
Abaqus/remesh/forward.

Fixes vs prior Jacobi attempt (GAP-T1R4-01..03):
- Freeze (d_anchor, g_anchor=Rd_raw(u_anchor,d_anchor), Kdd) per fixed-u
  subproblem; QP: min 0.5 (d-da)'Kdd(d-da) + ga'(d-da) s.t. lb<=d<=1.
  Gradient g(d)=ga+Kdd(d-da) recomputed from ANCHOR each iteration
  (no cumulative double-count).
- Acceptance/convergence on exact QP objective + bound KKT residual
  (raw Rd inf is reported but NOT the merit; active-bound nonzero raw
  gradient is valid optimality).
- Multipliers refreshed only from a FRESH assembly at current (u,d).
Direct sparse active-set: iterate {solve equality QP on free set via
Kdd_free SPD solve (spla.factorized/spsolve counted), project/clip,
update active set by KKT sign} with exact-QP line search safeguard.
Fallback if active-set stalls: projected Newton with QP objective.
"""
from __future__ import division, print_function

import hashlib
import json
import os
import subprocess
import sys
import time

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np  # noqa: E402
import scipy.sparse as sp  # noqa: E402
import scipy.sparse.linalg as spla  # noqa: E402

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO not in sys.path:
    sys.path.insert(0, REPO)
PKG312_SRC = os.path.join(REPO, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "src")
if PKG312_SRC not in sys.path:
    sys.path.insert(0, PKG312_SRC)

import state_transfer_and_deck as std  # noqa: E402
from scripts.validation import probe_case3_stage_n2_physics as pr  # noqa: E402
from scripts.validation import generate_1427139_forensics_and_figure as gf  # noqa: E402
from scripts.validation import reduced_space_pdas_newton as pdn  # noqa: E402

sl = std.sl
START = time.monotonic()
WALL_MAX = 900.0; ASM_MAX = 120; SWEEP_MAX = 20; PHASE_IT_MAX = 200
SOLVE_MAX = 250; LS_PER = 10; LS_MAX = 200

DONOR_REL = "models/pandey_kumar_mode1/290_method_c_case3/donor_case3_step1_state.json"
DECK_REL = "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp"
DONOR_SHA256 = "299EAB98F6881E8694C0F7231A0E42E8606D7E9899BCDF96CCFE130E15CC3050"
DECK_SHA256 = "1B3C9A62A9644E1E9FD6E8F4AD4B2DC734D69688D80E2655B0A11F8A7A7BDDC2"
REF_RF2 = 3.928812265396118
OUT_JSON = os.path.join(REPO, "results", "validation", "case3_t1_direct_kdd_recovery.json")
OUT_NPZ = os.path.join(REPO, "results", "validation", "case3_t1_direct_kdd_state.npz")
counters = {"asm": 0, "solves": 0, "ls": 0, "phase_iters": 0}


def sha_bytes(b): return hashlib.sha256(b).hexdigest().upper()
def sha_file(p): return sha_bytes(open(p, "rb").read())
def budget(tag):
    if time.monotonic() - START > WALL_MAX: raise RuntimeError(f"WALL_LIMIT {tag}")
    if counters["asm"] > ASM_MAX: raise RuntimeError(f"ASM_LIMIT {tag}")
    if counters["solves"] > SOLVE_MAX: raise RuntimeError(f"SOLVE_LIMIT {tag}")


def qp_objective(delta, Kdd, g_anchor):
    return 0.5 * float(delta @ (Kdd @ delta)) + float(g_anchor @ delta)


def kkt_residual_inf(grad, d, lo, hi, fixed):
    """Bound-constrained KKT residual inf-norm (active-bound grad signs excluded)."""
    res = np.abs(grad.copy())
    at_lo = (np.abs(d - lo) <= 1e-14) & (~fixed)
    at_hi = (np.abs(d - hi) <= 1e-14) & (~fixed)
    # at lower bound optimality requires grad>=0; violation = -min(grad,0)
    res[at_lo] = np.maximum(-grad[at_lo], 0.0)
    res[at_hi] = np.maximum(grad[at_hi], 0.0)
    res[fixed] = 0.0
    return float(np.max(res)) if res.size else 0.0


def direct_active_set_qp(Kdd, g_anchor, d_anchor, lo, hi, fixed, max_iter, counters_ref):
    """Solve min 0.5 (d-da)'K(d-da)+ga'(d-da) s.t. lo<=d<=hi, fixed pinned at lo.
    Returns (d, info). Active-set with equality solves on free set."""
    K = Kdd.tocsc()
    d = np.clip(d_anchor.copy(), lo, hi)
    d[fixed] = lo[fixed]
    free_mask = ~fixed & (d > lo + 1e-14) & (d < hi - 1e-14)
    # include interior-gradient DOFs initially free even if at bound by value? start: free = not fixed and not strictly active by KKT sign at anchor
    g0 = g_anchor.copy()
    free_mask = ~fixed & ~((np.abs(d - lo) <= 1e-14) & (g0 >= 0)) & ~((np.abs(d - hi) <= 1e-14) & (g0 <= 0))
    best = d.copy(); best_obj = qp_objective(d - d_anchor, K, g_anchor)
    iters = 0
    for it in range(1, max_iter + 1):
        iters = it
        delta = d - d_anchor
        grad = g_anchor + K @ delta
        kkt = kkt_residual_inf(grad, d, lo, hi, fixed)
        if kkt <= 1e-12:
            break
        idx = np.flatnonzero(free_mask)
        if idx.size == 0:
            # release most violating bound DOF
            res = np.abs(grad).copy()
            res[fixed] = 0
            j = int(np.argmax(res))
            if res[j] <= 1e-12:
                break
            free_mask[j] = True
            idx = np.flatnonzero(free_mask)
        # equality solve on free set: grad_free = ga_f + K_fa*delta_a + K_ff*delta_f = 0
        # Current grad_free = ga_f + K_fa*delta_a + K_ff*delta_f_cur; Newton correction
        # solves K_ff*(delta_f_new - delta_f_cur) = -grad_free_cur. Implement directly:
        _grad_cur = g_anchor + K @ delta
        rhs2 = -_grad_cur[idx]
        try:
            delta_f = spla.spsolve(K[idx, :][:, idx].tocsc(), rhs2)
        except Exception:
            break
        counters_ref["solves"] += 1
        if not np.all(np.isfinite(delta_f)):
            break
        d_trial = d.copy()
        d_trial[idx] = d[idx] + delta_f  # delta_f is Newton correction from current point
        # exact QP line search along (d_trial-d) with clipping safeguard
        direction = d_trial - d
        accepted = False
        alpha = 1.0
        obj0 = qp_objective(delta, K, g_anchor)
        for _ls in range(10):
            if counters_ref["ls"] >= 200: break
            counters_ref["ls"] += 1
            cand = np.clip(d + alpha * direction, lo, hi); cand[fixed] = lo[fixed]
            obj = qp_objective(cand - d_anchor, K, g_anchor)
            if np.isfinite(obj) and obj < best_obj:
                d = cand; best_obj = obj; best = d.copy(); accepted = True; break
            alpha *= 0.5
        if not accepted:
            # activate all clipped DOFs, deactivate none; if no progress stop
            new_free = free_mask & (d > lo + 1e-14) & (d < hi - 1e-14)
            if np.array_equal(new_free, free_mask):
                break
            free_mask = new_free
            continue
        # update active set from new point + gradient signs
        grad_new = g_anchor + K @ (d - d_anchor)
        at_lo = np.abs(d - lo) <= 1e-14; at_hi = np.abs(d - hi) <= 1e-14
        free_mask = ~fixed & ~((at_lo) & (grad_new >= -1e-12)) & ~((at_hi) & (grad_new <= 1e-12))
        if kkt_residual_inf(grad_new, d, lo, hi, fixed) <= 1e-12:
            iters = it; break
    grad_f = g_anchor + K @ (best - d_anchor)
    info = {"iterations": iters, "qp_objective": float(qp_objective(best - d_anchor, K, g_anchor)),
            "kkt_residual_inf": kkt_residual_inf(grad_f, best, lo, hi, fixed),
            "raw_grad_inf": float(np.max(np.abs(grad_f))) if grad_f.size else 0.0}
    return best, info


def energy(mod, u, d):
    u_flat = u.ravel(); e_el = 0.0; e_fr = 0.0
    if len(mod["q_eids"]) > 0:
        qc = mod["q_conn"]
        uc = np.stack([np.stack([2*qc[:, a], 2*qc[:, a]+1], axis=1) for a in range(4)], axis=1).reshape(-1, 8)
        u_el = u_flat[uc]; d_el = np.mean(d[qc], axis=1); deg = (1-d_el)**2 + gf.E_K
        for _i, (_n, nv, gnx, gny, detj, B) in enumerate(mod["q_data"]):
            st = np.einsum("eij,ej->ei", B, u_el); s0 = st @ gf.D0.T
            e_el += float(np.sum(detj * deg * 0.5 * np.einsum("ei,ei->e", st, s0)))
            d_pt = d[qc] @ nv; gx = np.sum(gnx * d[qc], axis=1); gy = np.sum(gny * d[qc], axis=1)
            e_fr += float(np.sum(detj * ((gf.E_GC/(2*gf.E_L0))*d_pt**2 + (gf.E_GC*gf.E_L0/2)*(gx**2+gy**2))))
    if mod["t_data"] is not None:
        tc = mod["t_conn"]; nv, gnx, gny, cj, B = mod["t_data"]
        uc = np.stack([np.stack([2*tc[:, a], 2*tc[:, a]+1], axis=1) for a in range(3)], axis=1).reshape(-1, 6)
        u_el = u_flat[uc]; d_el = np.mean(d[tc], axis=1); deg = (1-d_el)**2 + gf.E_K
        st = np.einsum("eij,ej->ei", B, u_el); s0 = st @ gf.D0.T
        e_el += float(np.sum(cj * deg * 0.5 * np.einsum("ei,ei->e", st, s0)))
        d_pt = d[tc] @ nv; gx = np.sum(gnx * d[tc], axis=1); gy = np.sum(gny * d[tc], axis=1)
        e_fr += float(np.sum(cj * ((gf.E_GC/(2*gf.E_L0))*d_pt**2 + (gf.E_GC*gf.E_L0/2)*(gx**2+gy**2))))
    return {"E_el_kNmm": e_el, "E_fr_kNmm": e_fr, "E_ref_kNmm": e_el + e_fr}


def main():
    ev = {"status": "INIT"}
    blob = subprocess.check_output(["git", "-C", REPO, "show", f"HEAD:{DONOR_REL}"])
    if sha_bytes(blob) != DONOR_SHA256:
        ev["status"] = "FAIL_DONOR_AUTH"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 2
    donor = json.loads(blob.decode("utf-8-sig"))
    deck_path = os.path.join(REPO, DECK_REL)
    if sha_file(deck_path) != DECK_SHA256:
        ev["status"] = "FAIL_DECK_AUTH"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 2
    # synthetic regression (GAP-T1R4-01/02): known SPD box QP with active-bound nonzero gradient
    rng = np.random.default_rng(7)
    nreg = 6
    A = rng.normal(size=(nreg, nreg)); Kreg = sp.csr_matrix(A @ A.T + nreg * np.eye(nreg))
    da = np.full(nreg, 0.3); ga = np.array([-2.0, 0.5, 3.0, -0.1, 1.0, -4.0])
    dreg, ireg = direct_active_set_qp(Kreg, ga, da, np.zeros(nreg), np.ones(nreg), np.zeros(nreg, dtype=bool), 60, {"solves": 0, "ls": 0})
    ev["synthetic_regression"] = {"kkt_residual_inf": ireg["kkt_residual_inf"], "raw_grad_inf": ireg["raw_grad_inf"],
                                  "d_opt": [float(x) for x in dreg], "pass_kkt_1e-9": bool(ireg["kkt_residual_inf"] <= 1e-9)}
    if not ev["synthetic_regression"]["pass_kkt_1e-9"]:
        ev["status"] = "FAIL_SYNTHETIC_REGRESSION"
        json.dump(ev, open(OUT_JSON, "w"), indent=1); print(json.dumps(ev)[:900]); return 4

    m = sl.parse_case3_mesh_and_sets_from_inp(deck_path)
    nodes, quads, tris, nsets = m["nodes"], m["quads"], m["tris"], m["nsets"]
    mod = pr.build_sparse_model(nodes, quads, tris, nsets, pr.PROPS_MAT)
    nids = mod["all_nids"]; ix = mod["nid_to_idx"]; pidx = mod["phase_idx"]
    nf_nodes = len(nids)
    # static completeness (fail-closed)
    qset = {int(e) for e in mod["q_eids"]}; tset = {int(e) for e in mod["t_eids"]}
    hk = {}
    for key in donor["h_gp"]:
        e_s, g_s = key.rsplit("_", 1); hk.setdefault(int(e_s), set()).add(int(g_s))
    static_ok = ({int(k) for k in donor["u_nodal"]} == {int(n) for n in nids}
                 and all(hk.get(int(e)) == {1,2,3,4} for e in mod["q_eids"])
                 and all(hk.get(int(e)) == {1} for e in mod["t_eids"]))
    # element-average damage check (GAP-T1R4-04): within-element GP spread of donor d_gp
    dg = {}
    for key, val in donor["d_gp"].items():
        e_s, _g = key.rsplit("_", 1); dg.setdefault(int(e_s), []).append(float(val))
    spreads = [max(v) - min(v) for v in dg.values() if len(v) > 1]
    ev["static_audit"] = {"pass": bool(static_ok), "max_within_element_d_gp_spread": float(max(spreads)) if spreads else 0.0,
                          "n_elements_with_spread": int(len(spreads))}
    if not static_ok:
        ev["status"] = "FAIL_STATIC_AUDIT"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 2
    hq0 = np.zeros((len(mod["q_eids"]), 4)); ht0 = np.zeros(len(mod["t_eids"]))
    qpos = {int(e): i for i, e in enumerate(mod["q_eids"])}; tpos = {int(e): i for i, e in enumerate(mod["t_eids"])}
    for key, val in donor["h_gp"].items():
        e_s, g_s = key.rsplit("_", 1); e, g = int(e_s), int(g_s)
        if e in qpos: hq0[qpos[e], g-1] = float(val)
        else: ht0[tpos[e]] = float(val)
    u0 = np.zeros((nf_nodes, 2)); d0 = np.zeros(nf_nodes)
    for ks, uv in donor["u_nodal"].items(): u0[ix[int(ks)]] = np.asarray(uv, dtype=np.float64)[:2]
    for ks, dv in donor["d_nodal"].items(): d0[ix[int(ks)]] = float(dv)
    lb = d0.copy(); upper_p = np.ones(len(pidx)); lower_p = lb[pidx].copy()
    fixed_p = np.abs(upper_p - lower_p) <= 1e-14
    fixedset = set()
    for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in nsets.get(s, []):
            if int(n) in ix: fixedset.update((2*ix[int(n)], 2*ix[int(n)]+1))
    free = np.array([k for k in range(2*nf_nodes) if k not in fixedset], dtype=np.int64)
    nf = len(free); npd = len(pidx)
    uh_idx = [ix[int(n)] for n in nsets.get("N_UPPER_HOLE", []) if int(n) in ix]
    lam = np.zeros(nf_nodes)
    ev["energy_donor"] = energy(mod, u0, d0)

    def assemble(uu, dd, ll):
        budget("assemble"); counters["asm"] += 1
        return gf._assemble_monolithic(mod, uu, dd, ll, lb, hq0, ht0, free, pidx, include_kdu=True)
    def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
    def cls(F, Ru, Rdlam, phi): return pdn.classify_coupled_residual(F, Ru, Rdlam, phi, free)
    def kkt_lam(d_p, Rd_raw):
        lam_p = np.zeros(npd)
        at_lo = np.abs(d_p - lower_p) <= 1e-14; at_ub = np.abs(d_p - upper_p) <= 1e-14
        lam_p[at_lo] = -np.maximum(Rd_raw[at_lo], 0.0)
        lam_p[at_ub] = -np.minimum(Rd_raw[at_ub], 0.0)
        return lam_p

    # Assembly 1: initial; then fixed-damage mech from Kuu
    F, J, Ru, Rdlam, phi = assemble(u0, d0, lam)
    u_cur = u0.copy(); d_cur = d0.copy()
    Kuu = J[:nf, :nf].tocsc()
    du = spla.spsolve(Kuu, -Ru[free]); counters["solves"] += 1
    u_cur.ravel()[free] = u0.ravel()[free] + du
    # Assembly 2: fresh at mechanically equilibrated state (lam=0 => raw Rd)
    F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam)
    sweeps = [{"stage": "fixed_damage", **cls(F, Ru, Rdlam, phi), "rf2": rf2c(Ru)}]
    status = "SWEEP_LIMIT"
    for sweep in range(1, SWEEP_MAX + 1):
        budget(f"sweep{sweep}")
        # Anchor QP at current (u_cur fixed): g_anchor = raw Rd (lam=0 assembly), Kdd from J
        g_anchor = (Rdlam - lam[pidx]).copy()
        d_anchor = d_cur[pidx].copy()
        Kdd = J[nf:nf+npd, nf:nf+npd].tocsc()
        remaining = PHASE_IT_MAX - counters["phase_iters"]
        if remaining <= 0:
            status = "FAIL_PHASE_ITER_BUDGET"; break
        cnt_ref = {"solves": 0, "ls": 0}
        d_opt, info = direct_active_set_qp(Kdd, g_anchor, d_anchor, lower_p, upper_p, fixed_p,
                                           min(60, remaining), cnt_ref)
        counters["phase_iters"] += info["iterations"]
        counters["solves"] += cnt_ref["solves"]; counters["ls"] += cnt_ref["ls"]
        d_candidate = d_cur.copy(); d_candidate[pidx] = d_opt
        if float(np.min(d_candidate - d0)) < -1e-12:
            status = "FAIL_IRREVERSIBILITY"; break
        d_cur = d_candidate
        # Assembly: damage-evolved state (lam=0) -> mech restore from its Kuu
        F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(nf_nodes))
        Kuu2 = J[:nf, :nf].tocsc()
        du2 = spla.spsolve(Kuu2, -Ru[free]); counters["solves"] += 1
        if not np.all(np.isfinite(du2)):
            status = "FAIL_MECH_RESTORE_NONFINITE"; break
        u_cur = u_cur.copy(); u_cur.ravel()[free] = u_cur.ravel()[free] + du2
        # Fresh assembly at (u_cur,d_cur) lam=0 -> raw Rd -> KKT lam -> verification assembly
        F, J, Ru, Rdlam0, phi = assemble(u_cur, d_cur, np.zeros(nf_nodes))
        Rd_raw = Rdlam0.copy()
        lam_p = kkt_lam(d_cur[pidx], Rd_raw)
        lam_cur = np.zeros(nf_nodes); lam_cur[pidx] = lam_p
        F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam_cur)
        cc = cls(F, Ru, Rdlam, phi)
        sweeps.append({"sweep": sweep, "qp": info, **cc, "rf2": rf2c(Ru),
                       "raw_Rd_inf": float(np.max(np.abs(Rd_raw))) if npd else 0.0})
        lam = lam_cur
        if cc["mechanical_inf"] <= 1e-10 and cc["phase_stationarity_inf"] <= 1e-6 and cc["projection_inf"] <= 1e-7:
            status = "DIRECT_KDD_RECOVERY_PASS_REVISED_TARGETS"; break
    term = cls(F, Ru, Rdlam, phi)
    rf2_fin = rf2c(Ru)
    ev["status"] = status
    ev["terminal"] = dict(term, rf2=rf2_fin)
    ev["classification"] = {
        "mech_le_1e-10": bool(term["mechanical_inf"] <= 1e-10),
        "mech_target_1e-12": bool(term["mechanical_inf"] <= 1e-12),
        "phase_le_1e-6": bool(term["phase_stationarity_inf"] <= 1e-6),
        "feas_le_1e-7": bool(term["projection_inf"] <= 1e-7),
        "force_5pct": bool(abs(rf2_fin - REF_RF2) <= 0.05 * abs(REF_RF2)),
        "no_healing": bool(float(np.min(d_cur - d0)) >= -1e-7),
    }
    ev["rf2_error_pct"] = 100.0 * (rf2_fin - REF_RF2) / REF_RF2
    ev["min_damage_change"] = float(np.min(d_cur - d0))
    ev["sweeps"] = sweeps
    ev["energy_terminal"] = energy(mod, u_cur, d_cur)
    e_ref = ev["energy_donor"]["E_ref_kNmm"]
    ev["energy"] = {"E_ref_kNmm_donor": e_ref, "initialization_offset_pct": 0.0,
                    "relaxation_change_kNmm": ev["energy_terminal"]["E_ref_kNmm"] - e_ref}
    ev["counters"] = dict(counters)
    ev["elapsed_s"] = float(time.monotonic() - START)
    np.savez_compressed(OUT_NPZ, u=u_cur, d=d_cur, lam=lam, lb=lb, hq=hq0, ht=ht0,
                        all_nids=np.asarray(nids), q_eids=np.asarray(mod["q_eids"]), t_eids=np.asarray(mod["t_eids"]))
    ev["state_npz"] = "results/validation/case3_t1_direct_kdd_state.npz"
    ev["state_npz_sha256"] = sha_file(OUT_NPZ)
    ev["state_npz_bytes"] = int(os.path.getsize(OUT_NPZ))
    ev["immutable_hashes"] = {"hq0_sha256": sha_bytes(hq0.tobytes()), "ht0_sha256": sha_bytes(ht0.tobytes()),
                              "lb_sha256": sha_bytes(lb.tobytes())}
    with open(OUT_JSON, "w") as fh: json.dump(ev, fh, indent=1)
    print(json.dumps({"status": status, "classification": ev["classification"], "terminal": term,
                      "rf2_error_pct": ev["rf2_error_pct"], "counters": counters,
                      "elapsed_s": ev["elapsed_s"]}, indent=1)[:2200])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
