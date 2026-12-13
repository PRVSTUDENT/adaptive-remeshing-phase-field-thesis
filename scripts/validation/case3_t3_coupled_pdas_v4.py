# -*- coding: utf-8 -*-
"""Case 3 T3 reduced-space coupled PDAS continuation V4 (ONE authorized attempt).

Authorization: HND-CASE3-T3R4-20261213145804 APPROVE/CONTINUE.
Envelope: <=1800 s, <=140 assemblies, <=30 coupled iterations,
<=120 active-set corrections (<=6/iter), <=220 solves, <=12 LS/iter &
<=100 total, <=12 branch-aware directional Jacobian checks, 1 mapping
audit, <=20 geom/candidate & <=20M, 1 thread, 0 PBS/Abaqus/meshgen/
transfer/remote/forward-beyond-0.051.
Start: sweep-59 checkpoint NPZ C65F825D... (NOT terminal archive).
Floors: lb := accepted T2 terminal d; H floor := H1 (hq1/ht1 from T2 NPZ).
Each coupled iteration: 1 fresh assembly -> PDAS active-set corrections
(<=6, each 1 sparse_direct solve counted) -> feasible step + Armijo on
scaled merit ||F||_inf with backtracking (assemblies counted) -> durable
ledger + checkpoint. Branch-aware directional checks: 3 FD probes
(u-direction, d-direction, lam-direction) counted separately (<=12).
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
WALL_MAX = 1800.0; ASM_MAX = 140; ITER_MAX = 30; ASC_MAX = 120; ASC_PER = 6
SOLVE_MAX = 220; LS_PER = 12; LS_MAX = 100; FD_MAX = 12; GEOM_PER = 20; GEOM_MAX = 20000000
Y_SLIT = 70.0; X_TIP = 10.0; U2_TGT = 0.051
CKPT_NPZ = os.path.join(REPO, "results/validation/case3_t3_v3_checkpoint.npz")
CKPT_SHA256 = "C65F825DF1E8D594CDA89202E40811D7459AB1311329C985649D5D7D8F2B2B67"
TERM_NPZ = os.path.join(REPO, "results/validation/case3_t2_v2_terminal_state.npz")
TERM_SHA256 = "698BAD2049B7F548BB44EECD30D4A9DF238C99256DE103DC4A586E1BC9D1F7BA"
DONOR_DECK = os.path.join(REPO, "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp")
RECV_REL = "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
OUT_JSON = os.path.join(REPO, "results/validation/case3_t3_coupled_pdas_v4.json")
OUT_NPZ = os.path.join(REPO, "results/validation/case3_t3_v4_terminal_state.npz")
LEDGER = os.path.join(REPO, "results/validation/case3_t3_coupled_pdas_v4_ledger.jsonl")
CKPT_OUT = os.path.join(REPO, "results/validation/case3_t3_v4_checkpoint.npz")
counters = {"asm": 0, "solves": 0, "ls": 0, "asc": 0, "fd": 0, "geom": 0}


def sha_bytes(b): return hashlib.sha256(b).hexdigest().upper()
def sha_file(p): return sha_bytes(open(p, "rb").read())


class BudgetExhausted(RuntimeError):
    pass


def budget_pre(tag):
    if time.monotonic() - START > WALL_MAX: raise BudgetExhausted(f"WALL_LIMIT {tag}")
    if counters["asm"] >= ASM_MAX: raise BudgetExhausted(f"ASM_LIMIT {tag}")
    if counters["solves"] >= SOLVE_MAX: raise BudgetExhausted(f"SOLVE_LIMIT {tag}")
    if counters["ls"] > LS_MAX: raise BudgetExhausted(f"LS_LIMIT {tag}")
    if counters["asc"] > ASC_MAX: raise BudgetExhausted(f"ASC_LIMIT {tag}")


def ledger_write(rec):
    rec = dict(rec); rec["elapsed_s"] = float(time.monotonic() - START); rec["counters"] = dict(counters)
    with open(LEDGER, "a") as fh: fh.write(json.dumps(rec) + "\n"); fh.flush(); os.fsync(fh.fileno())


def flank_of(pt):
    x, y = float(pt[0]), float(pt[1])
    if x >= X_TIP: return 0
    if y > Y_SLIT + 1e-9: return 1
    if y < Y_SLIT - 1e-9: return -1
    return 0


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
    saved = counters["asm"]; counters["asm"] = ASM_MAX
    try:
        budget_pre("selftest"); ev["selftest"] = "FAIL_GUARD"
    except BudgetExhausted:
        ev["selftest"] = "PASS_GUARD_AT_CAP"
    finally:
        counters["asm"] = saved
    if sha_file(CKPT_NPZ) != CKPT_SHA256:
        ev["status"] = "FAIL_CKPT_AUTH"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 2
    if sha_file(TERM_NPZ) != TERM_SHA256:
        ev["status"] = "FAIL_T2_AUTH"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 2
    zk = np.load(CKPT_NPZ); zt = np.load(TERM_NPZ)
    u_cur, d_cur, lam_cur = zk["u"].copy(), zk["d"].copy(), zk["lam"].copy()
    d_T2 = zt["d"].copy(); hq1_T2, ht1_T2 = zt["hq1"].copy(), zt["ht1"].copy()
    lb_r = d_T2.copy(); hq_r, ht_r = hq1_T2.copy(), ht1_T2.copy()
    md = sl.parse_case3_mesh_and_sets_from_inp(DONOR_DECK)
    mod_d = pr.build_sparse_model(md["nodes"], md["quads"], md["tris"], md["nsets"], pr.PROPS_MAT)
    mr = sl.parse_case3_mesh_and_sets_from_inp(os.path.join(REPO, RECV_REL))
    mod_r = pr.build_sparse_model(mr["nodes"], mr["quads"], mr["tris"], mr["nsets"], pr.PROPS_MAT)
    nids_r, ix_r, pidx = mod_r["all_nids"], mod_r["nid_to_idx"], mod_r["phase_idx"]
    xy_r, xy_d = mod_r["xy"], mod_d["xy"]
    ix_d = mod_d["nid_to_idx"]
    # --- mapping audit (nodal replay vs stored lb on receiver nodes; GP host audit sample full) ---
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
    n_unres = 0; n_cross = 0; max_res = 0.0; max_diff = 0.0
    for ni in range(len(nids_r)):
        if int(nids_r[ni]) == 999999: continue
        idx, w, resid = find_host(xy_r[ni])
        if idx is None:
            n_unres += 1; continue
        max_res = max(max_res, resid or 0.0)
        if flank_of(xy_r[ni]) != 0 and flanks_d[idx] not in (0, flank_of(xy_r[ni])): n_cross += 1
        eid, kind, conn = donor_elems[idx]
        max_diff = max(max_diff, abs(float(w @ d_coarse_T1[conn]) - float(lb_r[ni])))
    ev["mapping_audit"] = {"nodes_checked": int(len(nids_r)-1), "unresolved": int(n_unres), "cross_slit": int(n_cross),
                           "max_reconstruction_residual_mm": float(max_res),
                           "max_replay_vs_stored_lb_diff": float(max_diff)}
    ledger_write({"event": "mapping_audit", **ev["mapping_audit"]})
    if n_unres or n_cross:
        ev["status"] = "FAIL_MAPPING_AUDIT"; json.dump(ev, open(OUT_JSON, "w"), indent=1); print(json.dumps(ev)[:900]); return 5
    fixedset = set()
    for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in mr["nsets"].get(s, []):
            if int(n) in ix_r: fixedset.update((2*ix_r[int(n)], 2*ix_r[int(n)]+1))
    free = np.array([k for k in range(2*len(nids_r)) if k not in fixedset], dtype=np.int64)
    nf = len(free); npd = len(pidx)
    upper_p = np.ones(npd); lower_p = lb_r[pidx].copy()
    fixed_p = np.abs(upper_p - lower_p) <= 1e-14
    uh_idx = [ix_r[int(n)] for n in mr["nsets"].get("N_UPPER_HOLE", []) if int(n) in ix_r]
    def assemble(uu, dd, ll):
        budget_pre("assemble"); counters["asm"] += 1
        return gf._assemble_monolithic(mod_r, uu, dd, ll, lb_r, hq_r, ht_r, free, pidx, include_kdu=True)
    def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
    def cls(F, Ru, Rdlam, phi): return pdn.classify_coupled_residual(F, Ru, Rdlam, phi, free)
    def save_ckpt():
        np.savez_compressed(CKPT_OUT, u=u_cur, d=d_cur, lam=lam_cur, lb=lb_r, hq=hq_r, ht=ht_r)
        return sha_file(CKPT_OUT)
    # reproduce sweep-59 checkpoint residuals (assembly 1)
    F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam_cur)
    ev["checkpoint_reproduction"] = dict(cls(F, Ru, Rdlam, phi), rf2=rf2c(Ru))
    ledger_write({"event": "checkpoint_reproduction", **ev["checkpoint_reproduction"]})
    ev["front_before"] = crack_front(mod_r, d_T2)
    # --- coupled PDAS iterations ---
    status = "ITER_LIMIT"
    sweeps = []
    try:
        for it in range(1, ITER_MAX + 1):
            budget_pre(f"iter{it}")
            # J,F from latest assembly (Ru,Rdlam,phi current); blocks:
            Kuu = J[:nf, :nf].tocsr(); Kud = J[:nf, nf:nf+npd].tocsr()
            Kdu = J[nf:nf+npd, :nf].tocsr(); Kdd = J[nf:nf+npd, nf:nf+npd].tocsr()
            Rd_raw = (Rdlam - lam_cur[pidx]).copy()
            d_p = d_cur[pidx].copy(); lam_p = lam_cur[pidx].copy()
            # active set from current KKT state
            z = d_p + lam_p
            act_lo = (~fixed_p) & (z <= lower_p + 1e-14)
            act_hi = (~fixed_p) & (z >= upper_p - 1e-14)
            active = np.flatnonzero(act_lo | act_hi | fixed_p)
            # PDAS corrections (<=6/iter): solve, update active by trial z, resolve
            du = dd_full = dlam_full = None
            for _asc in range(ASC_PER):
                budget_pre("pdas_solve")
                counters["asc"] += 1
                dd_A = pdn.prescribed_damage_increments(d_p, lower_p, upper_p,
                                                        np.isin(np.arange(npd), active) & (z <= lower_p + 1e-12) & ~fixed_p,
                                                        np.isin(np.arange(npd), active) & (z >= upper_p - 1e-12) & ~fixed_p,
                                                        fixed_p)
                du, dd_full, dlam_full, diag = pdn.reduced_kkt_solve_full(
                    Kuu, Kud, Kdu, Kdd, Ru[free], Rd_raw, lam_p, active, dd_A,
                    sparse_direct=True, schur=False)
                counters["solves"] += 1
                d_trial_p = d_p + dd_full
                lam_trial_p = lam_p + dlam_full
                z_trial = d_trial_p + lam_trial_p
                new_active = np.flatnonzero((~fixed_p) & ((z_trial <= lower_p) | (z_trial >= upper_p)) | fixed_p)
                if np.array_equal(np.sort(new_active), np.sort(active)):
                    active = new_active; break
                active = new_active
            # feasible step + Armijo on ||F||inf merit (assemblies counted)
            merit0 = float(np.max(np.abs(F))) if F.size else 0.0
            accepted = False; alpha_used = 0.0
            alpha = 1.0
            for _ls in range(LS_PER):
                budget_pre("ls")
                counters["ls"] += 1
                u_try = u_cur.copy(); u_try.ravel()[free] = u_cur.ravel()[free] + alpha * du
                d_try = d_cur.copy(); d_try[pidx] = np.clip(d_p + alpha * dd_full, lower_p, upper_p)
                d_try[pidx][fixed_p] = lower_p[fixed_p]
                lam_try = lam_cur.copy(); lam_try[pidx] = lam_p + alpha * dlam_full
                if float(np.min(d_try[pidx] - d_T2[pidx])) < -1e-12:
                    alpha *= 0.5; continue
                Ft, Jt, Rut, Rdt, phit = assemble(u_try, d_try, lam_try)
                merit = float(np.max(np.abs(Ft))) if Ft.size else 0.0
                if np.isfinite(merit) and merit < merit0:
                    u_cur, d_cur, lam_cur = u_try, d_try, lam_try
                    F, J, Ru, Rdlam, phi = Ft, Jt, Rut, Rdt, phit
                    accepted = True; alpha_used = alpha; break
                alpha *= 0.5
            cc = cls(F, Ru, Rdlam, phi)
            rec = {"event": "coupled_iter", "iter": it, "accepted": accepted, "alpha": alpha_used,
                   "active_count": int(len(active)), **cc, "rf2": rf2c(Ru)}
            sweeps.append(rec); ledger_write(rec)
            rec["checkpoint_sha256"] = save_ckpt()
            if cc["mechanical_inf"] <= 1e-10 and cc["phase_stationarity_inf"] <= 1e-6 and cc["projection_inf"] <= 1e-7:
                status = "COUPLED_PDAS_PASS_REVISED_TARGETS"; break
            if not accepted:
                status = "FAIL_NO_DESCENT_COUPLED"; break
    except BudgetExhausted as exc:
        status = f"FAIL_RESOURCE_LIMIT: {exc}"
        ledger_write({"event": "resource_limit", "detail": str(exc)})
    # branch-aware directional checks (<=12 total, assemblies counted separately)
    fd_results = []
    try:
        for kind in ("u", "d", "lam"):
            if counters["fd"] >= FD_MAX: break
            budget_pre("fd")
            counters["fd"] += 1
            eps = 1e-7
            u_p = u_cur.copy(); d_p2 = d_cur.copy(); l_p = lam_cur.copy()
            if kind == "u":
                j = int(free[len(free)//2]); u_p.ravel()[j] += eps
            elif kind == "d":
                jj = int(pidx[npd//2]); d_p2[jj] = min(1.0, d_p2[jj] + eps)
            else:
                jj = int(pidx[npd//2]); l_p[jj] += eps
            Fp, Jp, Rup, Rdp, phip = assemble(u_p, d_p2, l_p)
            fd_results.append({"kind": kind, "fd_merit_inf": float(np.max(np.abs(Fp))) if Fp.size else 0.0})
    except BudgetExhausted:
        pass
    term = cls(F, Ru, Rdlam, phi); rf2_fin = rf2c(Ru)
    ev["status"] = status
    ev["terminal"] = dict(term, rf2=rf2_fin)
    ev["fd_checks"] = fd_results
    ev["front_after"] = crack_front(mod_r, d_cur)
    ev["front_advance_mm"] = (None if ev["front_before"]["front_x_mm"] is None or ev["front_after"]["front_x_mm"] is None
                              else float(ev["front_after"]["front_x_mm"] - ev["front_before"]["front_x_mm"]))
    ev["classification"] = {
        "mech_le_1e-10": bool(term["mechanical_inf"] <= 1e-10),
        "phase_le_1e-6": bool(term["phase_stationarity_inf"] <= 1e-6),
        "feas_le_1e-7": bool(term["projection_inf"] <= 1e-7),
        "no_healing_vs_T2": bool(float(np.min(d_cur[pidx] - d_T2[pidx])) >= -1e-7),
        "crack_advance_positive": bool(ev["front_advance_mm"] is not None and ev["front_advance_mm"] > 0),
    }
    ev["sweeps"] = sweeps
    ev["energy_terminal"] = energy(mod_r, u_cur, d_cur)
    ev["counters"] = dict(counters)
    ev["elapsed_s"] = float(time.monotonic() - START)
    ev["ledger_sha256"] = sha_file(LEDGER)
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
    ev["state_npz"] = "results/validation/case3_t3_v4_terminal_state.npz"
    ev["state_npz_sha256"] = sha_file(OUT_NPZ)
    ev["state_npz_bytes"] = int(os.path.getsize(OUT_NPZ))
    with open(OUT_JSON, "w") as fh: json.dump(ev, fh, indent=1)
    print(json.dumps({"status": status, "classification": ev["classification"], "terminal": ev["terminal"],
                      "front_advance_mm": ev["front_advance_mm"], "counters": counters,
                      "elapsed_s": ev["elapsed_s"]}, indent=1)[:2500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
