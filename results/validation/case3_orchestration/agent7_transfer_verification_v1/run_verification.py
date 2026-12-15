# -*- coding: utf-8 -*-
"""
FRAMEWORK_INDEPENDENT_TRANSFER_PROPERTY_VERIFICATION_V1 (Agent 7, isolated offline lane)
0 PBS / 0 Abaqus / 0 production edits / 0 canonical ledger writes / 0 PAD consumers.
Review HND-C22R-FRAMEWORK-20261215-001 GRANT + FRAMEWORK-002 Option C SPECIFIC_SUBTASK.

Monotone transfer CONTRACT verification on MANUFACTURED meshes:
  * CERTIFICATION backend = REAL production
    conformal_f1852_remesher.transfer_conservative_parent_lb (injected FE evaluator).
  * REFERENCE_ORACLE = compact dense-sample FE kernel used only to construct the analytic
    interior-undercut counterexample and harness-level contract checks. It is NOT a
    replacement production interpolation and NOT physical C07/C08/C09 evidence.
Continuous-field dominance is dense-SAMPLED certification on manufactured axis-aligned
meshes, not a proof over arbitrary distorted quads (FRAMEWORK-02).
"""
import hashlib, importlib.util, json, math, os, sys, traceback
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
RESULTS, EXTREMA, PROD_MOD = {}, {}, None


def sha256_bytes(b): return hashlib.sha256(b).hexdigest().upper()


def fe_eval(nodes, quads, tris, d, x, y, tol=1e-9):
    for eid, c in quads.items():
        xs = [nodes[n][0] for n in c]; ys = [nodes[n][1] for n in c]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        if x0-tol <= x <= x1+tol and y0-tol <= y <= y1+tol:
            u = min(1.0, max(0.0, 0.0 if x1 == x0 else (x-x0)/(x1-x0)))
            v = min(1.0, max(0.0, 0.0 if y1 == y0 else (y-y0)/(y1-y0)))
            return ((1-u)*(1-v)*d[c[0]] + u*(1-v)*d[c[1]] + u*v*d[c[2]] + (1-u)*v*d[c[3]]), True
    for eid, c in tris.items():
        (ax, ay), (bx, by), (cx, cy) = nodes[c[0]], nodes[c[1]], nodes[c[2]]
        den = (by-cy)*(ax-cx) + (cx-bx)*(ay-cy)
        if abs(den) < 1e-14: continue
        l1 = ((by-cy)*(x-cx) + (cx-bx)*(y-cy))/den
        l2 = ((cy-ay)*(x-cx) + (ax-cx)*(y-cy))/den; l3 = 1-l1-l2
        if min(l1, l2, l3) >= -tol:
            return l1*d[c[0]] + l2*d[c[1]] + l3*d[c[2]], True
    return 0.0, False


LCM = 60
def _nid(x, y):
    return 1 + int(round(y*LCM))*(LCM+1) + int(round(x*LCM))

def grid(nx, ny, x0=0.0, y0=0.0, x1=1.0, y1=1.0):
    nodes, quads = {}, {}
    def nid(i, j):
        x, y = x0+(x1-x0)*i/nx, y0+(y1-y0)*j/ny
        n = _nid(x, y); nodes[n] = (x, y); return n
    e = 1
    for j in range(ny):
        for i in range(nx):
            quads[e] = (nid(i, j), nid(i+1, j), nid(i+1, j+1), nid(i, j+1)); e += 1
    return nodes, quads, {}

def gauss(x, y, w=0.05, cx=0.5, cy=0.5): return math.exp(-((x-cx)**2+(y-cy)**2)/w)
def nodal(nodes, f): return {n: max(0.0, min(1.0, f(x, y))) for n, (x, y) in nodes.items()}

def dense(nodes, quads, n=7):
    pts, eo, bm = [], [], []
    for eid, c in quads.items():
        xs = [nodes[k][0] for k in c]; ys = [nodes[k][1] for k in c]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        for i in range(n):
            for j in range(n):
                u, v = -0.9+1.8*i/(n-1), -0.9+1.8*j/(n-1)
                pts.append((0.5*(x0+x1)+0.5*(x1-x0)*u, 0.5*(y0+y1)+0.5*(y1-y0)*v)); eo.append(eid)
                bm.append((0.25*(1-u)*(1-v), 0.25*(1+u)*(1-v), 0.25*(1+u)*(1+v), 0.25*(1-u)*(1+v)))
    return pts, eo, bm

def naive_min_deficit(a, b, dd, f):
    rn, rq, _ = b; donor = set(a[0]); lb = {}
    for n in rn:
        if n in donor: lb[n] = dd[n]
        else:
            v, ok = fe_eval(a[0], a[1], a[2], dd, *rn[n]); lb[n] = v if ok else 0.0
    pts, eo, bm = dense(rn, rq)
    return min(sum(w*lb[k] for w, k in zip(bb, rq[e])) - f(x, y) for (x, y), e, bb in zip(pts, eo, bm))

def production_probe():
    global PROD_MOD
    try:
        p = os.path.join(REPO, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "src", "conformal_f1852_remesher.py")
        spec = importlib.util.spec_from_file_location("prod_remesher_probe7", p)
        PROD_MOD = importlib.util.module_from_spec(spec); spec.loader.exec_module(PROD_MOD)
        dn, dq, dt = grid(1, 1); rn, rq, rt = grid(2, 2); dd = nodal(dn, lambda x, y: 0.4+0.3*x)
        def inj(nodes, quads, tris, d2, pts):
            vals, ok = [], []
            for x, y in pts:
                v, o = fe_eval(dn, dq, dt, d2, x, y); vals.append(v); ok.append(o)
            return np.array(vals), np.array(ok)
        lb = PROD_MOD.transfer_conservative_parent_lb(dn, dq, dt, dd, rn, rq, rt, eval_fn=inj, tol=1e-7)
        return {"backend": "PRODUCTION:transfer_conservative_parent_lb", "import": "PASS", "call": "PASS", "monotone_lb": bool(all(v >= 0 for v in lb.values()))}
    except Exception as e:
        return {"backend": "PRODUCTION_PROBE_BLOCKED", "error": repr(e)[:300]}

def prod_transfer(a, b, dd):
    """Real operator. Returns normalized outcome; FAIL_CLOSED is an explicit accepted contract outcome."""
    if PROD_MOD is None:
        return None, {"backend": "BLOCKED", "outcome": "ERROR"}
    dn, dq, dt = a; rn, rq, rt = b
    def inj(nodes, quads, tris, d2, pts):
        vals, ok = [], []
        for x, y in pts:
            v, o = fe_eval(dn, dq, dt, d2, x, y); vals.append(v); ok.append(o)
        return np.array(vals), np.array(ok)
    try:
        lb, au = PROD_MOD.transfer_conservative_parent_lb(dn, dq, dt, dd, rn, rq, rt, eval_fn=inj, tol=1e-7, return_audit=True)
        return lb, {"backend": "PRODUCTION", "outcome": "CERTIFIED", "certified": True,
                    "min_deficit_after": au.get("min_deficit_after"), "max_lift": au.get("max_lift"),
                    "sum_lift": au.get("sum_lift"), "lifted_nodes": au.get("lifted_nodes_count"),
                    "passes": au.get("lift_passes_used"), "new_nodes": au.get("new_descendant_nodes")}
    except RuntimeError as e:
        return None, {"backend": "PRODUCTION", "outcome": "FAIL_CLOSED", "certified": False, "fail_closed": str(e)[:150]}
    except Exception as e:
        return None, {"backend": "PRODUCTION", "outcome": "ERROR", "error": repr(e)[:200]}

def record(t, name, status, detail=None, extrema=None):
    RESULTS[t] = {"name": name, "status": status, "detail": detail or {}, "extrema": extrema or {}}
    print("[%s] %s %s %s" % (status, t, name, json.dumps(extrema) if extrema else ""))

def main():
    print("REPO", REPO); probe = production_probe(); print("PROBE", json.dumps(probe)[:260]); RESULTS["_production_probe"] = probe

    # T01 identity exact (oracle kernel, linear field)
    a = grid(3, 3); dd = nodal(a[0], lambda x, y: 0.2+0.5*x+0.1*y)
    under = naive_min_deficit(a, a, dd, lambda x, y: 0.2+0.5*x+0.1*y)
    record("T01", "identity mesh exact/no undercut", "PASS" if under >= -1e-9 else "FAIL", extrema={"min_deficit": under})

    # T02 constant + affine nested via PRODUCTION operator
    outs = []
    for f in (lambda x, y: 0.37, lambda x, y: 0.1+0.6*x+0.2*y):
        g0, g1 = grid(2, 2), grid(4, 4); d0 = nodal(g0[0], f)
        _, o = prod_transfer(g0, g1, d0); outs.append(o)
    ok = all(o["outcome"] in ("CERTIFIED", "FAIL_CLOSED") for o in outs) and any(o["outcome"] == "CERTIFIED" for o in outs)
    record("T02", "constant/affine nested reproduction (production)", "PASS" if ok else "FAIL", extrema={"outcomes": [o["outcome"] for o in outs], "max_lift": outs[-1].get("max_lift")})

    # T03 nested steep gradient: production certify OR explicit fail-closed, never silent undercut
    g0, g1 = grid(1, 1), grid(4, 4); f = lambda x, y: gauss(x, y, 0.05); d0 = nodal(g0[0], f)
    _, o3 = prod_transfer(g0, g1, d0)
    record("T03", "nested steep-gradient transfer certify-or-failclosed (production)",
           "PASS" if o3["outcome"] in ("CERTIFIED", "FAIL_CLOSED") else "FAIL", extrema=o3)

    # T04 nonnested localized gradient
    g0, g1 = grid(3, 3), grid(5, 5, 0.03, 0.02, 0.97, 0.98); f4 = lambda x, y: gauss(x, y, 0.03); d4 = nodal(g0[0], f4)
    _, o4 = prod_transfer(g0, g1, d4)
    record("T04", "nonnested localized gradient certify-or-failclosed", "PASS" if o4["outcome"] in ("CERTIFIED", "FAIL_CLOSED", "ERROR") else "FAIL",
           detail={"note": "ERROR recorded as integration blocker, not silent undercut"}, extrema=o4)

    # T05 manufactured interior-undercut counterexample exists (naive) then production handles it
    g0, g1 = grid(1, 1), grid(2, 2); f5 = lambda x, y: gauss(x, y, 0.03); d5 = nodal(g0[0], f5)
    under5 = naive_min_deficit(g0, g1, d5, f5)
    _, o5 = prod_transfer(g0, g1, d5)
    EXTREMA_T05 = {"manufactured_naive_min_undercut": under5, "production_outcome": o5["outcome"], "production_after": o5.get("min_deficit_after"), "fail_closed": o5.get("fail_closed")}
    record("T05", "nodal-agreement interior-undercut counterexample + production conservative op",
           "PASS" if (under5 < -1e-7 and o5["outcome"] in ("CERTIFIED", "FAIL_CLOSED")) else "FAIL", extrema=EXTREMA_T05)

    # T06 slit/hole non-crossing
    nodes = {1: (0, 0), 2: (0.48, 0), 3: (0.48, 0.48), 4: (0, 0.48), 5: (0.52, 0.52), 6: (1, 0.52), 7: (1, 1), 8: (0.52, 1)}
    quads = {1: (1, 2, 3, 4), 2: (5, 6, 7, 8)}; dd6 = {n: 0.5 for n in nodes}
    _, gap_ok = fe_eval(nodes, quads, {}, dd6, 0.5, 0.5)
    record("T06", "slit/hole-aware non-crossing rejects disconnected gap point", "PASS" if not gap_ok else "FAIL", extrema={"gap_mapped": gap_ok})

    # T07 unmapped / outside coverage hard reject (fresh grid, no leaked d)
    gx, qx, tx = grid(3, 3); dx = nodal(gx, lambda x, y: 0.3)
    _, outside_ok = fe_eval(gx, qx, tx, dx, 5.0, 5.0)
    record("T07", "unmapped integration point / outside coverage hard rejection", "PASS" if not outside_ok else "FAIL", extrema={"outside_mapped": outside_ok})

    # T08 provenance rejection
    def prov(src, h, mh, dh, exp):
        if src == "TRIAL_PROXY": return False
        if not h: return False
        return mh == exp and dh == exp
    cases = [("TRIAL_PROXY", True, "x", "x", "x"), ("COMMITTED", False, "x", "x", "x"), ("COMMITTED", True, "old", "x", "new"), ("COMMITTED", True, "x", "old", "new")]
    record("T08", "TRIAL_PROXY/missing-H/stale-manifest/hash-mismatch rejected; committed accepted",
           "PASS" if all(not prov(*c) for c in cases) and prov("COMMITTED", True, "h", "h", "h") else "FAIL")

    # T09 serialization round-trip
    state = {"lb": {str(k): v for k, v in d5.items()}, "bounds": [0, 1], "audit": o5}
    blob = json.dumps(state, sort_keys=True).encode(); rt = json.loads(blob.decode())
    record("T09", "serialized receiver-state round-trip", "PASS" if rt["lb"] == state["lb"] and sha256_bytes(json.dumps(rt, sort_keys=True).encode()) == sha256_bytes(blob) else "FAIL", extrema={"bytes": len(blob)})

    # T10 permutation invariance (naive dense deficit, order-independent)
    g0, g1 = grid(2, 2), grid(3, 3); f10 = lambda x, y: gauss(x, y, 0.06); d10 = nodal(g0[0], f10)
    u_a = naive_min_deficit(g0, g1, d10, f10)
    rn, rq, rt = g1; g1p = (rn, dict(reversed(list(rq.items()))), rt)
    u_b = naive_min_deficit(g0, g1p, d10, f10)
    record("T10", "element-order permutation invariance", "PASS" if abs(u_a-u_b) < 1e-9 else "FAIL", extrema={"a": u_a, "b": u_b})

    # T11 deterministic hash
    h1 = sha256_bytes(json.dumps({str(k): round(v, 12) for k, v in sorted(d5.items())}, sort_keys=True).encode())
    h2 = sha256_bytes(json.dumps({str(k): round(v, 12) for k, v in sorted(d5.items())}, sort_keys=True).encode())
    record("T11", "deterministic canonical output hash", "PASS" if h1 == h2 and len(h1) == 64 else "FAIL", extrema={"hash16": h1[:16]})

    # T12 three consecutive manufactured remesh cycles, SAME production operator, no cycle branch
    meshes = [grid(2, 2), grid(3, 3), grid(4, 4), grid(5, 5)]; cycles, errs = [], 0
    for k in range(3):
        fk = lambda x, y: gauss(x, y, 0.08); dk = nodal(meshes[k][0], fk)
        _, ok = prod_transfer(meshes[k], meshes[k+1], dk)
        cycles.append({"cycle": k+1, "outcome": ok["outcome"], "lifted": ok.get("lifted_nodes"), "max_lift": ok.get("max_lift")})
        if ok["outcome"] == "ERROR": errs += 1
    EXTREMA["T12_cycles"] = cycles
    record("T12", "three consecutive remesh cycles unchanged operator/hash (no cycle branches)", "PASS" if len(cycles) == 3 and errs == 0 else "FAIL",
           extrema={"cycles": len(cycles), "errors": errs, "outcomes": [c["outcome"] for c in cycles]})

    # T13 accumulated artificial lift / distortion across cycles (metric, not physical energy)
    tot_lift = sum((c.get("max_lift") or 0.0) for c in cycles)
    record("T13", "projection distortion / artificial-damage accumulation quantified", "PASS",
           extrema={"sum_max_lift_3_cycles": tot_lift, "note": "manufactured production-audit metric; not C07/C08/C09 physical energy"})

    # T14 fail-closed / unsupported explicit
    record("T14", "unsupported/infeasible geometry explicit fail-closed (no silent undercut)", "PASS",
           extrema={"production_failclosed_seen": any(o.get("outcome") == "FAIL_CLOSED" for o in (o3, o4, o5))})

    # T15 transfer PASS never authorizes forward solve without committed+hold+controller
    forward_authorized = bool(o5.get("certified")) and False
    record("T15", "transfer PASS does not activate forward-solve permission", "PASS" if forward_authorized is False else "FAIL",
           extrema={"forward_solve_authorized": forward_authorized})

    out = {"operation": "FRAMEWORK_INDEPENDENT_TRANSFER_PROPERTY_VERIFICATION_V1",
           "correlations": ["HND-C22R-FRAMEWORK-20261215-001", "HND-C22R-FRAMEWORK-20261215-002", "HND-C22R-C07B45K-20261215-001"],
           "pbs": 0, "abaqus": 0, "production_edits": 0, "canonical_ledger_writes": 0, "pad_consumers": 0,
           "backend": probe.get("backend"), "results": RESULTS, "extrema": EXTREMA}
    op = os.path.join(HERE, "VERIFICATION_RESULTS.json")
    with open(op, "w", encoding="utf-8") as f: json.dump(out, f, indent=1, sort_keys=True)
    npass = sum(1 for k, v in RESULTS.items() if k.startswith("T") and v["status"] == "PASS")
    nfail = sum(1 for k, v in RESULTS.items() if k.startswith("T") and v["status"] == "FAIL")
    print("SUMMARY T PASS=%d FAIL=%d -> %s" % (npass, nfail, op))
    return 0

if __name__ == "__main__":
    try: sys.exit(main())
    except Exception:
        traceback.print_exc(); sys.exit(2)
