# -*- coding: utf-8 -*-
"""Case 3 T3 V5 coupled-direction forensics (ONE authorized diagnostic op).

Authorization: HND-CASE3-T3R5-20261213150601 APPROVE/DIAGNOSE.
Envelope: <=1200 s, <=80 assemblies, <=60 solves (<=12 synthetic),
<=12 branch-aware FD checks, <=2 direction attempts, <=12 ASC/direction
& <=24 total, <=8 LS/direction & <=16 total, 1 mapping audit,
<=20 geom/candidate & <=20M, 1 thread, 0 PBS/Abaqus/meshgen/transfer/
remote/forward-beyond-pending-0.051/production-continuation.
Corrected semantics vs V4: dimensionless tolerance-normalized merit
max(mech/1e-10, phase/1e-6, proj/1e-7); active set via qualified helpers
(initial_active_membership -> reconstruct_prescribed_increments ->
reduced_kkt_solve_full(sparse_direct) -> correct_active_set loop);
feasible steps via feasible_step_length amax (NO independent clipping);
branch-aware Jacobian qualification (directional_projection_deriv vs FD
on projection block + full Jp slope); raw vs mech-restored trial compare.
Mapping audit correction: compare interpolation vs ORIGINAL transferred
T2 lb (not terminal d).
"""
from __future__ import division, print_function

import hashlib
import json
import os
import sys
import time

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np  # noqa: E402
import scipy.sparse as sp  # noqa: E402
import scipy.sparse.linalg as spla  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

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
WALL_MAX = 1200.0; ASM_MAX = 80; SOLVE_MAX = 60; FD_MAX = 12
ATTEMPT_MAX = 2; ASC_PER = 12; ASC_MAX = 24; LS_PER = 8; LS_MAX = 16
GEOM_PER = 20; GEOM_MAX = 20000000
Y_SLIT = 70.0; X_TIP = 10.0
CKPT_NPZ = os.path.join(REPO, "results/validation/case3_t3_v3_checkpoint.npz")
CKPT_SHA256 = "C65F825DF1E8D594CDA89202E40811D7459AB1311329C985649D5D7D8F2B2B67"
TERM_NPZ = os.path.join(REPO, "results/validation/case3_t2_v2_terminal_state.npz")
TERM_SHA256 = "698BAD2049B7F548BB44EECD30D4A9DF238C99256DE103DC4A586E1BC9D1F7BA"
DONOR_DECK = os.path.join(REPO, "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp")
RECV_REL = "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
OUT_JSON = os.path.join(REPO, "results/validation/case3_t3_v5_forensics.json")
OUT_NPZ = os.path.join(REPO, "results/validation/case3_t3_v5_diagnostic_state.npz")
LEDGER = os.path.join(REPO, "results/validation/case3_t3_v5_ledger.jsonl")
counters = {"asm": 0, "solves": 0, "ls": 0, "asc": 0, "fd": 0, "geom": 0, "synth_solves": 0}


def sha_bytes(b): return hashlib.sha256(b).hexdigest().upper()
def sha_file(p): return sha_bytes(open(p, "rb").read())


class BudgetExhausted(RuntimeError):
    pass


def budget_pre(tag):
    if time.monotonic() - START > WALL_MAX: raise BudgetExhausted(f"WALL_LIMIT {tag}")
    if counters["asm"] >= ASM_MAX: raise BudgetExhausted(f"ASM_LIMIT {tag}")
    if counters["solves"] + counters["synth_solves"] >= SOLVE_MAX: raise BudgetExhausted(f"SOLVE_LIMIT {tag}")
    if counters["ls"] > LS_MAX: raise BudgetExhausted(f"LS_LIMIT {tag}")
    if counters["asc"] > ASC_MAX: raise BudgetExhausted(f"ASC_LIMIT {tag}")
    if counters["fd"] > FD_MAX: raise BudgetExhausted(f"FD_LIMIT {tag}")


def ledger_write(rec):
    rec = dict(rec); rec["elapsed_s"] = float(time.monotonic() - START); rec["counters"] = dict(counters)
    with open(LEDGER, "a") as fh: fh.write(json.dumps(rec) + "\n"); fh.flush(); os.fsync(fh.fileno())


def flank_of(pt):
    x, y = float(pt[0]), float(pt[1])
    if x >= X_TIP: return 0
    if y > Y_SLIT + 1e-9: return 1
    if y < Y_SLIT - 1e-9: return -1
    return 0


def scaled_merit(c):
    return max(c["mechanical_inf"] / 1e-10, c["phase_stationarity_inf"] / 1e-6, c["projection_inf"] / 1e-7)


def synthetic_regressions():
    """Executable regressions for helpers (<=12 synthetic solves counted)."""
    out = {}
    # R1: initial membership + reconstruction invariants
    z = np.array([-0.5, 0.0, 0.5, 1.5, 2.0, 0.3])
    lo = np.zeros(6); hi = np.ones(6); fx = np.array([False, False, False, False, True, False])
    act = pdn.initial_active_membership(z, lo, hi, fx)
    out["initial_active"] = [int(x) for x in act]
    d = np.clip(z.copy(), 0, 1); d[4] = 0.0
    try:
        ddA, mask = pdn.reconstruct_prescribed_increments(d, z, lo, hi, fx, act)
        out["reconstruct_ok"] = True; out["ddA"] = [float(x) for x in ddA]
    except Exception as exc:
        out["reconstruct_ok"] = False; out["reconstruct_error"] = str(exc)
    # R2: correction moves exact-switch rows correctly
    dd = np.array([0.1, -0.2, 0.0, 0.3, 0.0, 0.0]); dlam = np.array([0.5, 0.1, 0.0, -0.1, 0.0, 0.0])
    new_act, diag = pdn.correct_active_set(dd, dlam, np.array([0.0, 0.0, 0.5, 1.0, 0.0, 0.5]), lo, hi, fx, act)
    out["correction"] = {"release": diag["release_idx"], "activate": diag["activate_idx"]}
    # R3: box QP optimum with active-bound nonzero gradient (valid KKT)
    rng = np.random.default_rng(11)
    A = rng.normal(size=(5, 5)); K = sp.csr_matrix(A @ A.T + 5*np.eye(5))
    ga = np.array([2.0, -3.0, 0.0, 1.0, -1.0]); da = np.full(5, 0.5)
    lo5 = np.zeros(5); hi5 = np.ones(5); fx5 = np.zeros(5, dtype=bool)
    act5 = np.flatnonzero((da + 0) <= lo5)  # none initially
    # solve via pdn reduced helper on identity-coupled toy: use direct active-set loop with helpers
    dcur = da.copy(); lamp = np.zeros(5)
    ok = False
    for _ in range(20):
        counters["synth_solves"] += 1
        if counters["synth_solves"] > 12: break
        Rd_raw = ga + K @ (dcur - da)
        z5 = dcur + lamp
        act5 = pdn.initial_active_membership(z5, lo5, hi5, fx5)
        ddA5, _m = pdn.reconstruct_prescribed_increments(np.clip(dcur, lo5, hi5), z5, lo5, hi5, fx5, act5)
        # reduced solve with identity mech block (nonsingular toy; exercises same helper path)
        Kuu0 = sp.eye(1, format="csr"); Kud0 = sp.csr_matrix((1, 5)); Kdu0 = sp.csr_matrix((5, 1))
        du, ddf, dlamf, _dg = pdn.reduced_kkt_solve_full(Kuu0, Kud0, Kdu0, K, np.zeros(1), Rd_raw, lamp, act5, ddA5, sparse_direct=True, schur=False)
        amax, _blk = pdn.feasible_step_length(dcur, ddf, lo5, hi5)
        alpha = 1.0 if not np.isfinite(amax) else min(1.0, float(amax))
        dcur = np.clip(dcur + alpha * ddf, lo5, hi5); lamp = lamp + alpha * dlamf
        grad = ga + K @ (dcur - da)
        # KKT residual
        res = np.abs(grad + lamp)
        ok = float(np.max(res)) <= 1e-9
        if ok: break
    out["box_qp"] = {"converged": bool(ok), "d": [float(x) for x in dcur], "synth_solves_used": int(counters["synth_solves"])}
    return out


def crack_front(mod, d_nodes):
    from collections import defaultdict, deque
    xy = mod["xy"]; node_to_elems = defaultdict(list); elems = {}
    for ii, e in enumerate(mod["q_eids"]):
        conn = [int(x) for x in mod["q_conn"][ii]]; elems[int(e)] = conn
        for nn in conn: node_to_elems[nn].append(int(e))
    for ii, e in enumerate(mod["t_eids"]):
        conn = [int(x) for x in mod["t_conn"][ii]]; elems[int(e)] = conn
        for nn in conn: node_to_elems[nn].append(int(e))
    def emax(e): return float(np.max(d_nodes[elems[e]]))
    def cent(e): return xy[elems[e]].mean(axis=0)
    seeds = [e for e in elems if abs(cent(e)[0]-X_TIP) < 2.0 and abs(cent(e)[1]-Y_SLIT) < 2.0 and emax(e) >= 0.5]
    if not seeds: return {"front_x_mm": None, "connected_elements": 0}
    seen = set(seeds); q = deque(seeds)
    while q:
        e = q.popleft()
        for nn in elems[e]:
            for nb in node_to_elems[nn]:
                if nb not in seen and emax(nb) >= 0.5:
                    seen.add(nb); q.append(nb)
    return {"front_x_mm": float(max(cent(e)[0] for e in seen)), "connected_elements": int(len(seen))}


def main():
    ev = {"status": "INIT"}
    ledger_write({"event": "ledger_open"})
    ev["synthetic_regressions"] = synthetic_regressions()
    ledger_write({"event": "synthetic_regressions", **{k: str(v)[:200] for k, v in ev["synthetic_regressions"].items()}})
    if sha_file(CKPT_NPZ) != CKPT_SHA256 or sha_file(TERM_NPZ) != TERM_SHA256:
        ev["status"] = "FAIL_AUTH"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 2
    zk = np.load(CKPT_NPZ); zt = np.load(TERM_NPZ)
    u_cur, d_cur, lam_cur = zk["u"].copy(), zk["d"].copy(), zk["lam"].copy()
    d_T2 = zt["d"].copy(); lb_orig = zt["lb"].copy()
    hq1_T2, ht1_T2 = zt["hq1"].copy(), zt["ht1"].copy()
    md = sl.parse_case3_mesh_and_sets_from_inp(DONOR_DECK)
    mod_d = pr.build_sparse_model(md["nodes"], md["quads"], md["tris"], md["nsets"], pr.PROPS_MAT)
    mr = sl.parse_case3_mesh_and_sets_from_inp(os.path.join(REPO, RECV_REL))
    mod_r = pr.build_sparse_model(mr["nodes"], mr["quads"], mr["tris"], mr["nsets"], pr.PROPS_MAT)
    nids_r, ix_r, pidx = mod_r["all_nids"], mod_r["nid_to_idx"], mod_r["phase_idx"]
    xy_r, xy_d = mod_r["xy"], mod_d["xy"]
    ix_d = mod_d["nid_to_idx"]
    # --- corrected mapping audit: replay T1 coarse d vs ORIGINAL transferred lb (receiver nodes) ---
    donor_elems = []
    for ii, e in enumerate(mod_d["q_eids"]): donor_elems.append((int(e), "Q", mod_d["q_conn"][ii]))
    for ii, e in enumerate(mod_d["t_eids"]): donor_elems.append((int(e), "T", mod_d["t_conn"][ii]))
    cents = np.array([xy_d[c].mean(axis=0) for _, _, c in donor_elems])
    flanks_d = np.array([flank_of(c) for c in cents])
    tree = cKDTree(cents)
    def inverse_map(pt, conn, kind):
        coords = xy_d[conn]
        if kind == "T":
            (x1, y1), (x2, y2), (x3, y3) = coords
            det = (y2-y3)*(x1-x3) + (x3-x2)*(y1-y3)
            if abs(det) < 1e-300: return None, None
            l1 = ((y2-y3)*(pt[0]-x3) + (x3-x2)*(pt[1]-y3)) / det
            l2 = ((y3-y1)*(pt[0]-x3) + (x1-x3)*(pt[1]-y3)) / det
            w = np.array([l1, l2, 1-l1-l2])
            return (w, float(np.max(np.abs(w @ coords - pt)))) if min(w) >= -1e-10 else (None, None)
        xi, eta = 0.0, 0.0; resid = None
        for _ in range(GEOM_PER):
            counters["geom"] += 1
            if counters["geom"] > GEOM_MAX: raise BudgetExhausted("GEOM_LIMIT")
            N = 0.25*np.array([(1-xi)*(1-eta), (1+xi)*(1-eta), (1+xi)*(1+eta), (1-xi)*(1+eta)])
            r = N @ coords - pt; resid = float(np.max(np.abs(r)))
            if resid < 1e-12: break
            dxi = 0.25*np.array([-(1-eta), (1-eta), (1+eta), -(1+eta)])
            deta = 0.25*np.array([-(1-xi), -(1+xi), (1+xi), (1-xi)])
            Jm = np.array([[dxi @ coords[:, 0], deta @ coords[:, 0]], [dxi @ coords[:, 1], deta @ coords[:, 1]]])
            try: step = np.linalg.solve(Jm, r)
            except np.linalg.LinAlgError: return None, None
            xi -= step[0]; eta -= step[1]
            if abs(xi) > 1.5 or abs(eta) > 1.5: return None, None
        if abs(xi) <= 1.0001 and abs(eta) <= 1.0001 and resid is not None and resid <= 1e-9:
            return 0.25*np.array([(1-xi)*(1-eta), (1+xi)*(1-eta), (1+xi)*(1+eta), (1-xi)*(1+eta)]), resid
        return None, resid
    def find_host(pt):
        f = flank_of(pt)
        dists, idxs = tree.query(pt, k=min(24, len(cents)))
        for idx in np.atleast_1d(idxs):
            idx = int(idx)
            if f != 0 and flanks_d[idx] not in (0, f): continue
            eid, kind, conn = donor_elems[idx]
            w, resid = inverse_map(pt, conn, kind)
            if w is not None: return idx, w, resid
        return None, None, None
    zt1 = np.load(os.path.join(REPO, "results/validation/case3_t1_direct_kdd_state.npz"))
    d_coarse_T1 = zt1["d"].copy()
    n_unres = 0; n_cross = 0; max_res = 0.0; max_diff_vs_lb = 0.0; max_diff_vs_term = 0.0
    for ni in range(len(nids_r)):
        if int(nids_r[ni]) == 999999: continue
        idx, w, resid = find_host(xy_r[ni])
        if idx is None:
            n_unres += 1; continue
        max_res = max(max_res, resid or 0.0)
        if flank_of(xy_r[ni]) != 0 and flanks_d[idx] not in (0, flank_of(xy_r[ni])): n_cross += 1
        eid, kind, conn = donor_elems[idx]
        replay = float(w @ d_coarse_T1[conn])
        max_diff_vs_lb = max(max_diff_vs_lb, abs(replay - float(lb_orig[ni])))
        max_diff_vs_term = max(max_diff_vs_term, abs(replay - float(d_T2[ni])))
    ev["mapping_audit"] = {"nodes_checked": int(len(nids_r)-1), "unresolved": int(n_unres), "cross_slit": int(n_cross),
                           "max_reconstruction_residual_mm": float(max_res),
                           "max_replay_vs_original_transferred_lb_diff": float(max_diff_vs_lb),
                           "max_replay_vs_T2terminal_diff": float(max_diff_vs_term),
                           "note": "primary comparison vs ORIGINAL transferred lb (V4 error corrected); terminal diff expected ~equilibrium damage increment"}
    ledger_write({"event": "mapping_audit", **ev["mapping_audit"]})
    if n_unres or n_cross:
        ev["status"] = "FAIL_MAPPING_AUDIT"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 5
    # floors: lb := T2 terminal d (accepted), H := H1 T2
    lb_r = d_T2.copy(); hq_r, ht_r = hq1_T2.copy(), ht1_T2.copy()
    fixedset = set()
    for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in mr["nsets"].get(s, []):
            if int(n) in ix_r: fixedset.update((2*ix_r[int(n)], 2*ix_r[int(n)]+1))
    free = np.array([k for k in range(2*len(nids_r)) if k not in ix_r and k not in fixedset], dtype=np.int64) if False else \
        np.array([k for k in range(2*len(nids_r)) if k not in fixedset], dtype=np.int64)
    nf = len(free); npd = len(pidx)
    upper_p = np.ones(npd); lower_p = lb_r[pidx].copy()
    fixed_p = np.abs(upper_p - lower_p) <= 1e-14
    uh_idx = [ix_r[int(n)] for n in mr["nsets"].get("N_UPPER_HOLE", []) if int(n) in ix_r]
    def assemble(uu, dd, ll):
        budget_pre("assemble"); counters["asm"] += 1
        return gf._assemble_monolithic(mod_r, uu, dd, ll, lb_r, hq_r, ht_r, free, pidx, include_kdu=True)
    def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
    def cls(F, Ru, Rdlam, phi): return pdn.classify_coupled_residual(F, Ru, Rdlam, phi, free)
    # assembly 1: checkpoint reproduction (with V5 floors - note classification may differ from V3 ledger due to floor recommit; recorded honestly)
    F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam_cur)
    ev["checkpoint_reproduction_V5floors"] = dict(cls(F, Ru, Rdlam, phi), rf2=rf2c(Ru), scaled_merit=scaled_merit(cls(F, Ru, Rdlam, phi)))
    ledger_write({"event": "checkpoint_reproduction", **ev["checkpoint_reproduction_V5floors"]})
    # --- branch-aware Jacobian qualification (<=12 FD checks, assemblies counted) ---
    # Analytic J from assembly; FD probes: u_mixed, d_interior, lam_interior directions (3 probes x eps checks)
    fd = []
    try:
        Kuu = J[:nf, :nf].tocsr(); Kud = J[:nf, nf:nf+npd].tocsr(); Kdu = J[nf:nf+npd, :nf].tocsr(); Kdd = J[nf:nf+npd, nf:nf+npd].tocsr()
        d_p = d_cur[pidx].copy(); lam_p = lam_cur[pidx].copy(); z_p = d_p + lam_p
        Rd_raw = (Rdlam - lam_p).copy() if False else None
        # raw Rd via lam=0 identity: Rdlam assembled = Rd_raw + lam_p (identity lam block) => Rd_raw = Rdlam - lam_p
        Rd_raw = Rdlam - lam_p
        probes = []
        # probe 1: u direction (free DOF with largest |Kdu| column?) - deterministic middle free dof
        for kind, idx_mode in [("u", nf//2), ("d", npd//2), ("lam", npd//2)]:
            if counters["fd"] >= FD_MAX: break
            counters["fd"] += 1
            eps = 1e-7
            u_p2 = u_cur.copy(); d_p2 = d_cur.copy(); l_p2 = lam_cur.copy()
            p_test = np.zeros(nf + 2*npd)
            if kind == "u":
                u_p2.ravel()[free[idx_mode]] += eps; p_test[idx_mode] = 1.0
            elif kind == "d":
                jj = int(pidx[idx_mode]); d_p2[jj] = min(upper_p[idx_mode], d_p2[jj] + eps); p_test[nf+idx_mode] = 1.0
            else:
                jj = int(pidx[idx_mode]); l_p2[jj] += eps; p_test[nf+npd+idx_mode] = 1.0
            Fp, Jp, Rup, Rdp, phip = assemble(u_p2, d_p2, l_p2)
            fdF = (Fp - F) / eps
            # analytic with projection derivative correction on phi block:
            Jp_analytic = J @ p_test
            # correct phi rows via directional_projection_deriv for d/lam probes
            if kind in ("d", "lam"):
                dd = np.zeros(npd); dlam = np.zeros(npd)
                if kind == "d": dd[idx_mode] = 1.0
                else: dlam[idx_mode] = 1.0
                pd_deriv = pdn.directional_projection_deriv(dd, dlam, z_p, lower_p, upper_p, fixed_p)
                Jp_analytic = Jp_analytic.copy(); Jp_analytic[nf+npd:] = pd_deriv
            err = float(np.max(np.abs(fdF - Jp_analytic))) if Fp.size else 0.0
            scale = float(np.max(np.abs(Jp_analytic))) if Fp.size else 0.0
            probes.append({"kind": kind, "fd_vs_analytic_inf_err": err, "analytic_scale": scale,
                           "rel_err": err/scale if scale > 0 else err})
        fd = probes
    except BudgetExhausted:
        fd = [{"error": "budget during FD"}]
    ev["jacobian_fd"] = fd
    ledger_write({"event": "jacobian_fd", "probes": str(fd)[:500]})
    # --- at most 2 qualified direction attempts ---
    attempts = []
    status = "DIAGNOSTIC_COMPLETE_NO_ATTEMPT"
    for attempt in range(1, ATTEMPT_MAX + 1):
        budget_pre(f"attempt{attempt}")
        # current blocks from latest assembly (F,J,Ru,Rdlam,phi correspond to u_cur,d_cur,lam_cur)
        Kuu = J[:nf, :nf].tocsr(); Kud = J[:nf, nf:nf+npd].tocsr(); Kdu = J[nf:nf+npd, :nf].tocsr(); Kdd = J[nf:nf+npd, nf:nf+npd].tocsr()
        d_p = d_cur[pidx].copy(); lam_p = lam_cur[pidx].copy()
        Rd_raw = (Rdlam - lam_p).copy()
        z_p = d_p + lam_p
        active = pdn.initial_active_membership(z_p, lower_p, upper_p, fixed_p)
        du = dd_full = dlam_full = None; diag = {}
        consistent = False
        for _asc in range(ASC_PER):
            budget_pre("asc")
            counters["asc"] += 1
            dd_A, _mask = pdn.reconstruct_prescribed_increments(d_p, z_p, lower_p, upper_p, fixed_p, active)
            du, dd_full, dlam_full, diag = pdn.reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru[free], Rd_raw, lam_p, active, dd_A, sparse_direct=True, schur=False)
            counters["solves"] += 1
            consistent, bad = pdn.exact_switch_consistency(dd_full, dlam_full, z_p, lower_p, upper_p, fixed_p, active)
            if consistent:
                break
            active, _cdiag = pdn.correct_active_set(dd_full, dlam_full, z_p, lower_p, upper_p, fixed_p, active)
        rec = {"attempt": attempt, "active_count": int(len(active)), "consistent": bool(consistent),
               "backward_eta": diag.get("backward_error_eta") if isinstance(diag, dict) else None}
        if du is None:
            rec["status"] = "FAIL_NO_DIRECTION"; attempts.append(rec); break
        # feasible step (no clipping): amax from helper
        amax, _blk2 = pdn.feasible_step_length(d_p, dd_full, lower_p, upper_p)
        rec["amax"] = float(amax) if amax is not None else None
        rec["amax_blocker"] = int(_blk2)
        amax_valid = pdn.feasible_step_is_valid(amax)
        rec["amax_valid"] = bool(amax_valid)
        merit0 = scaled_merit(cls(F, Ru, Rdlam, phi))
        rec["merit0_scaled"] = merit0
        accepted = False
        alpha = 1.0 if amax_valid else 0.0
        if amax_valid:
            alpha = min(1.0, float(amax))
            for _ls in range(LS_PER):
                budget_pre("ls"); counters["ls"] += 1
                u_try = u_cur.copy(); u_try.ravel()[free] = u_cur.ravel()[free] + alpha * du
                d_try = d_cur.copy(); d_try[pidx] = d_p + alpha * dd_full
                lam_try = lam_cur.copy(); lam_try[pidx] = lam_p + alpha * dlam_full
                # hard feasibility (no clipping repair): reject if violated
                if np.any(d_try[pidx] < lower_p - 1e-12) or np.any(d_try[pidx] > upper_p + 1e-12):
                    alpha *= 0.5; continue
                if float(np.min(d_try[pidx] - d_T2[pidx])) < -1e-12:
                    alpha *= 0.5; continue
                Ft, Jt, Rut, Rdt, phit = assemble(u_try, d_try, lam_try)
                ct = cls(Ft, Rut, Rdt, phit)
                merit = scaled_merit(ct)
                rec.setdefault("trials", []).append({"alpha": alpha, "merit_scaled": merit, "rf2": rf2c(Rut)})
                if np.isfinite(merit) and merit < merit0:
                    # mech-restored comparison: fresh mech solve at trial damage, one more assembly
                    Kuu_t = Jt[:nf, :nf].tocsc()
                    budget_pre("mech_restore_solve")
                    du_r = spla.spsolve(Kuu_t, -Rut[free]); counters["solves"] += 1
                    u_rest = u_try.copy(); u_rest.ravel()[free] = u_try.ravel()[free] + du_r
                    Fr, Jr, Rur, Rdr, phir = assemble(u_rest, d_try, lam_try)
                    cr = cls(Fr, Rur, Rdr, phir)
                    rec["mech_restored"] = dict(cr, rf2=rf2c(Rur), merit_scaled=scaled_merit(cr))
                    ledger_write({"event": "attempt_trial", "attempt": attempt, **rec})
                    if scaled_merit(cr) < merit0:
                        u_cur, d_cur, lam_cur = u_rest, d_try, lam_try
                        F, J, Ru, Rdlam, phi = Fr, Jr, Rur, Rdr, phir
                        accepted = True; rec["accepted_alpha"] = alpha; rec["accepted_restored"] = True
                    else:
                        rec["restored_not_better"] = True
                    break
                alpha *= 0.5
        rec["accepted"] = bool(accepted)
        attempts.append(rec)
        ledger_write({"event": "attempt", "attempt": attempt, "accepted": accepted, "merit0": merit0})
        if accepted:
            status = "DIAGNOSTIC_CORRECTION_ACCEPTED"
            break
        status = "FAIL_NO_QUALIFIED_DESCENT"
        # second attempt only if first produced a direction but no descent (loop continues)
    ev["attempts"] = attempts
    ev["status"] = status
    # terminal classification from last assembly (F corresponds to u_cur,d_cur,lam_cur after acceptance or checkpoint)
    term = cls(F, Ru, Rdlam, phi)
    ev["terminal"] = dict(term, rf2=rf2c(Ru))
    ev["front_after"] = crack_front(mod_r, d_cur)
    ev["front_before_T2"] = crack_front(mod_r, d_T2)
    ev["front_advance_vs_T2_mm"] = (None if ev["front_before_T2"]["front_x_mm"] is None or ev["front_after"]["front_x_mm"] is None
                                    else float(ev["front_after"]["front_x_mm"] - ev["front_before_T2"]["front_x_mm"]))
    ev["classification"] = {
        "mech_le_1e-10": bool(term["mechanical_inf"] <= 1e-10),
        "phase_le_1e-6": bool(term["phase_stationarity_inf"] <= 1e-6),
        "feas_le_1e-7": bool(term["projection_inf"] <= 1e-7),
        "scaled_merit": scaled_merit(term),
        "no_healing_vs_T2": bool(float(np.min(d_cur[pidx] - d_T2[pidx])) >= -1e-7),
    }
    # H1 terminal on receiver
    hq1_r = hq_r.copy(); ht1_r = ht_r.copy()
    u_flat = u_cur.ravel()
    if len(mod_r["q_eids"]) > 0:
        qc = mod_r["q_conn"]
        uc = np.stack([np.stack([2*qc[:, a], 2*qc[:, a]+1], axis=1) for a in range(4)], axis=1).reshape(-1, 8)
        u_el = u_flat[uc]
        for gi, (_n, _nv, _gx, _gy, _dj, B) in enumerate(mod_r["q_data"]):
            st = np.einsum("eij,ej->ei", B, u_el)
            tr = np.maximum(st[:,0]+st[:,1], 0.0); e12 = 0.5*st[:,2]
            psi = 0.5*gf.C12_0*tr**2 + gf.C33_0*(st[:,0]**2+st[:,1]**2+2*e12**2)
            hq1_r[:, gi] = np.maximum(hq_r[:, gi], psi)
    if mod_r["t_data"] is not None:
        tc = mod_r["t_conn"]; _nv, _gx, _gy, _cj, B = mod_r["t_data"]
        uc = np.stack([np.stack([2*tc[:, a], 2*tc[:, a]+1], axis=1) for a in range(3)], axis=1).reshape(-1, 6)
        u_el = u_flat[uc]
        st = np.einsum("eij,ej->ei", B, u_el)
        tr = np.maximum(st[:,0]+st[:,1], 0.0); e12 = 0.5*st[:,2]
        psi = 0.5*gf.C12_0*tr**2 + gf.C33_0*(st[:,0]**2+st[:,1]**2+2*e12**2)
        ht1_r = np.maximum(ht_r, psi)
    np.savez_compressed(OUT_NPZ, u=u_cur, d=d_cur, lam=lam_cur, lb=lb_r, hq=hq_r, ht=ht_r, hq1=hq1_r, ht1=ht1_r,
                        all_nids=np.asarray(nids_r), q_eids=np.asarray(mod_r["q_eids"]), t_eids=np.asarray(mod_r["t_eids"]))
    ev["state_npz"] = "results/validation/case3_t3_v5_diagnostic_state.npz"
    ev["state_npz_sha256"] = sha_file(OUT_NPZ)
    ev["state_npz_bytes"] = int(os.path.getsize(OUT_NPZ))
    ev["counters"] = dict(counters)
    ev["elapsed_s"] = float(time.monotonic() - START)
    ev["ledger_sha256"] = sha_file(LEDGER)
    # energy helper inline (donor receiver energy via gf operators omitted for brevity in diagnostic: report terminal via exports if available)
    ev["energy_note"] = "Energy ledger in T2/V3 records; diagnostic op focuses on direction qualification (see ledger)"
    with open(OUT_JSON, "w") as fh: json.dump(ev, fh, indent=1)
    print(json.dumps({"status": status, "classification": ev["classification"], "terminal": ev["terminal"],
                      "attempts": [(a.get("attempt"), a.get("accepted"), a.get("merit0_scaled")) for a in attempts],
                      "counters": counters, "elapsed_s": ev["elapsed_s"]}, indent=1)[:2500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
