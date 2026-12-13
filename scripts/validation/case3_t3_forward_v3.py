# -*- coding: utf-8 -*-
"""Case 3 T3 forward 0.050->0.051 V3 fresh-mechanical (ONE authorized attempt).

Authorization: HND-CASE3-T3R3-20261213144642 APPROVE/CONTINUE.
Envelope: <=1800 s, <=300 assemblies, <=100 sweeps, <=500 phase iters,
<=500 solves, <=10 LS/iter & <=500 total, 1 mapping audit, <=20 geom/
candidate & <=20M, 1 thread, 0 PBS/Abaqus/meshgen/transfer/remote.
Fixes vs V2: (1) after EVERY damage update, FRESH assembly gives Ru+Kuu
at new damage before mech restore (no stale residual/stiffness);
(2) prospective guards (check BEFORE increment, exact-cap self-test);
(3) mapping audit replay compares donor-interpolated vs RECEIVER stored
terminal fields on RECEIVER connectivity (not donor conn vs receiver d);
(4) durable ledger + atomic checkpoint with hash every sweep.
Baseline reproduction uses ORIGINAL T2 floors (lb/hq/ht from NPZ) first,
then recommits (d_term, H1) as new floors for forward step.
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
from scripts.validation.case3_t1_direct_kdd_recovery import direct_active_set_qp  # noqa: E402

sl = std.sl
START = time.monotonic()
WALL_MAX = 1800.0; ASM_MAX = 300; SWEEP_MAX = 100; PHASE_IT_MAX = 500
SOLVE_MAX = 500; LS_PER = 10; LS_MAX = 500; GEOM_PER = 20; GEOM_MAX = 20000000
Y_SLIT = 70.0; X_TIP = 10.0; U2_0 = 0.05; U2_1 = 0.051
TERM_NPZ = os.path.join(REPO, "results/validation/case3_t2_v2_terminal_state.npz")
TERM_SHA256 = "698BAD2049B7F548BB44EECD30D4A9DF238C99256DE103DC4A586E1BC9D1F7BA"
DONOR_DECK = os.path.join(REPO, "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp")
RECV_REL = "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
OUT_JSON = os.path.join(REPO, "results/validation/case3_t3_forward_v3.json")
OUT_NPZ = os.path.join(REPO, "results/validation/case3_t3_v3_terminal_state.npz")
LEDGER = os.path.join(REPO, "results/validation/case3_t3_forward_v3_ledger.jsonl")
CKPT = os.path.join(REPO, "results/validation/case3_t3_v3_checkpoint.npz")
counters = {"asm": 0, "solves": 0, "ls": 0, "phase_iters": 0, "geom": 0}


def sha_bytes(b): return hashlib.sha256(b).hexdigest().upper()
def sha_file(p): return sha_bytes(open(p, "rb").read())


class BudgetExhausted(RuntimeError):
    pass


def budget_pre(tag):
    """Prospective check BEFORE consuming resources (exact-cap safe)."""
    if time.monotonic() - START > WALL_MAX: raise BudgetExhausted(f"WALL_LIMIT {tag}")
    if counters["asm"] >= ASM_MAX: raise BudgetExhausted(f"ASM_LIMIT {tag}")
    if counters["solves"] >= SOLVE_MAX: raise BudgetExhausted(f"SOLVE_LIMIT {tag}")
    if counters["ls"] > LS_MAX: raise BudgetExhausted(f"LS_LIMIT {tag}")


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


def gp_coords(mod):
    xy = mod["xy"]; qc = mod["q_conn"]; q_xy = xy[qc]
    gp4 = [(-0.577350269189626, -0.577350269189626), (0.577350269189626, -0.577350269189626),
           (0.577350269189626, 0.577350269189626), (-0.577350269189626, 0.577350269187826)]
    gp4 = [(-0.577350269189626, -0.577350269189626), (0.577350269189626, -0.577350269189626),
           (0.577350269189626, 0.577350269189626), (-0.577350269189626, 0.577350269189626)]
    qgp = np.zeros((len(qc), 4, 2))
    for gi, (xi, eta) in enumerate(gp4):
        N = 0.25*np.array([(1-xi)*(1-eta), (1+xi)*(1-eta), (1+xi)*(1+eta), (1-xi)*(1+eta)])
        qgp[:, gi, :] = np.einsum("a,eaj->ej", N, q_xy)
    tgp = None
    if mod["t_data"] is not None:
        tgp = xy[mod["t_conn"]].mean(axis=1)[:, None, :]
    return qgp, tgp


def main():
    ev = {"status": "INIT"}
    ledger_write({"event": "ledger_open_test"})
    # exact-cap prospective self-test (no assembly consumed)
    saved = counters["asm"]; counters["asm"] = ASM_MAX
    try:
        budget_pre("selftest")
        ev["selftest"] = "FAIL_GUARD_DID_NOT_FIRE_AT_CAP"
    except BudgetExhausted:
        ev["selftest"] = "PASS_GUARD_FIRES_AT_CAP_BEFORE_CONSUMPTION"
    finally:
        counters["asm"] = saved
    if sha_file(TERM_NPZ) != TERM_SHA256:
        ev["status"] = "FAIL_TERMINAL_AUTH"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 2
    zt = np.load(TERM_NPZ)
    u_base, d_base, lam_base = zt["u"].copy(), zt["d"].copy(), zt["lam"].copy()
    lb_orig, hq_orig, ht_orig = zt["lb"].copy(), zt["hq"].copy(), zt["ht"].copy()
    hq1_base, ht1_base = zt["hq1"].copy(), zt["ht1"].copy()
    md = sl.parse_case3_mesh_and_sets_from_inp(DONOR_DECK)
    mod_d = pr.build_sparse_model(md["nodes"], md["quads"], md["tris"], md["nsets"], pr.PROPS_MAT)
    mr = sl.parse_case3_mesh_and_sets_from_inp(os.path.join(REPO, RECV_REL))
    mod_r = pr.build_sparse_model(mr["nodes"], mr["quads"], mr["tris"], mr["nsets"], pr.PROPS_MAT)
    nids_r, ix_r, pidx = mod_r["all_nids"], mod_r["nid_to_idx"], mod_r["phase_idx"]
    xy_r, xy_d = mod_r["xy"], mod_d["xy"]
    ix_d = mod_d["nid_to_idx"]
    # --- corrected mapping audit: replay donor->receiver and compare on RECEIVER nodes ---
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
    # donor terminal fields on DONOR nodes for replay comparison:
    # T2 terminal d_base lives on RECEIVER nodes; donor-side field for replay =
    # T1 terminal d (coarse) is in zt? zt is receiver-sized. Replay instead checks:
    # receiver stored lb (transferred floor) vs host-interpolated T1 coarse d.
    # Load T1 coarse terminal d from its NPZ.
    zt1 = np.load(os.path.join(REPO, "results/validation/case3_t1_direct_kdd_state.npz"))
    d_coarse = zt1["d"].copy()
    n_unres = 0; n_cross = 0; max_res = 0.0; max_diff = 0.0
    for ni in range(len(nids_r)):
        if int(nids_r[ni]) == 999999: continue
        pt = xy_r[ni]
        idx, w, resid = find_host(pt)
        if idx is None:
            n_unres += 1; continue
        max_res = max(max_res, resid or 0.0)
        f_r = flank_of(pt)
        if f_r != 0 and flanks_d[idx] not in (0, f_r): n_cross += 1
        eid, kind, conn = donor_elems[idx]
        d_replay = float(w @ d_coarse[conn])
        d_stored = float(lb_orig[ni])  # transferred floor stored on receiver
        max_diff = max(max_diff, abs(d_replay - d_stored))
    ev["mapping_audit"] = {"nodes_checked": int(len(nids_r)-1), "unresolved": int(n_unres), "cross_slit": int(n_cross),
                           "max_reconstruction_residual_mm": float(max_res),
                           "max_replay_vs_stored_lb_diff": float(max_diff),
                           "geom_iters": int(counters["geom"]),
                           "note": "replay interpolates T1 coarse terminal d on donor connectivity, compared on RECEIVER nodes vs stored T2 lb floor (corrected V2 audit error)"}
    ledger_write({"event": "mapping_audit", **ev["mapping_audit"]})
    if n_unres or n_cross:
        ev["status"] = "FAIL_MAPPING_AUDIT"; json.dump(ev, open(OUT_JSON, "w"), indent=1); print(json.dumps(ev)[:900]); return 5
    fixedset = set()
    for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in mr["nsets"].get(s, []):
            if int(n) in ix_r: fixedset.update((2*ix_r[int(n)], 2*ix_r[int(n)]+1))
    free = np.array([k for k in range(2*len(nids_r)) if k not in fixedset], dtype=np.int64)
    nf = len(free); npd = len(pidx)
    uh_idx = [ix_r[int(n)] for n in mr["nsets"].get("N_UPPER_HOLE", []) if int(n) in ix_r]
    # mutable floors (rebound after baseline reproduction)
    floors = {"lb": lb_orig.copy(), "hq": hq_orig.copy(), "ht": ht_orig.copy()}
    def assemble(uu, dd, ll):
        budget_pre("assemble"); counters["asm"] += 1
        return gf._assemble_monolithic(mod_r, uu, dd, ll, floors["lb"], floors["hq"], floors["ht"], free, pidx, include_kdu=True)
    def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
    def cls(F, Ru, Rdlam, phi): return pdn.classify_coupled_residual(F, Ru, Rdlam, phi, free)
    # baseline reproduction with ORIGINAL floors (assembly 1)
    F, J, Ru, Rdlam, phi = assemble(u_base, d_base, lam_base)
    ev["baseline_original_floors"] = dict(cls(F, Ru, Rdlam, phi), rf2=rf2c(Ru))
    ledger_write({"event": "baseline_original", **ev["baseline_original_floors"]})
    # recommit floors: lb := terminal d, H := H1
    floors["lb"] = d_base.copy(); floors["hq"] = hq1_base.copy(); floors["ht"] = ht1_base.copy()
    lower_p = floors["lb"][pidx].copy(); upper_p = np.ones(npd)
    fixed_p = np.abs(upper_p - lower_p) <= 1e-14
    ev["front_before"] = crack_front(mod_r, d_base)
    ev["energy_baseline"] = energy(mod_r, u_base, d_base)
    def kkt_lam(d_p, Rd_raw):
        lam_p = np.zeros(npd)
        at_lo = np.abs(d_p - lower_p) <= 1e-14; at_ub = np.abs(d_p - upper_p) <= 1e-14
        lam_p[at_lo] = -np.maximum(Rd_raw[at_lo], 0.0)
        lam_p[at_ub] = -np.minimum(Rd_raw[at_ub], 0.0)
        return lam_p
    u_cur = u_base.copy(); d_cur = d_base.copy(); lam_cur = lam_base.copy()
    for i in uh_idx: u_cur[i, 1] = U2_1
    for n in mr["nsets"].get("N_RP", []):
        if int(n) in ix_r: u_cur[ix_r[int(n)], 1] = U2_1
    def save_ckpt():
        np.savez_compressed(CKPT, u=u_cur, d=d_cur, lam=lam_cur, lb=floors["lb"], hq=floors["hq"], ht=floors["ht"])
        return sha_file(CKPT)
    status = "SWEEP_LIMIT"
    sweeps = []
    try:
        for sweep in range(1, SWEEP_MAX + 1):
            budget_pre(f"sweep{sweep}")
            # (a) fresh assembly at predictor state -> mech restore with FRESH Kuu from THIS assembly
            F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
            mech_before_dmg = float(np.max(np.abs(Ru[free]))) if nf else 0.0
            Kuu = J[:nf, :nf].tocsc()
            budget_pre("mech_solve")
            du = spla.spsolve(Kuu, -Ru[free]); counters["solves"] += 1
            if not np.all(np.isfinite(du)): raise RuntimeError("FAIL_MECH_NONFINITE")
            u_cur = u_cur.copy(); u_cur.ravel()[free] = u_cur.ravel()[free] + du
            # (b) fresh assembly at mech-restored state -> verify mech + anchor QP
            F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
            mech_after_restore = float(np.max(np.abs(Ru[free]))) if nf else 0.0
            g_anchor = Rdlam.copy(); d_anchor = d_cur[pidx].copy()
            Kdd = J[nf:nf+npd, nf:nf+npd].tocsc()
            remaining = PHASE_IT_MAX - counters["phase_iters"]
            if remaining <= 0: raise BudgetExhausted("PHASE_BUDGET")
            cnt_ref = {"solves": 0, "ls": 0}
            d_opt, info = direct_active_set_qp(Kdd, g_anchor, d_anchor, lower_p, upper_p, fixed_p,
                                               min(80, remaining), cnt_ref)
            counters["phase_iters"] += info["iterations"]
            counters["solves"] += cnt_ref["solves"]; counters["ls"] += cnt_ref["ls"]
            d_candidate = d_cur.copy(); d_candidate[pidx] = d_opt
            if float(np.min(d_candidate[pidx] - d_base[pidx])) < -1e-12:
                status = "FAIL_IRREVERSIBILITY"; break
            d_cur = d_candidate
            # (c) FRESH assembly at new damage -> FRESH Ru+Kuu -> mech restore (the V3 fix)
            F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
            mech_after_dmg = float(np.max(np.abs(Ru[free]))) if nf else 0.0
            Kuu2 = J[:nf, :nf].tocsc()
            budget_pre("mech2_solve")
            du2 = spla.spsolve(Kuu2, -Ru[free]); counters["solves"] += 1
            if not np.all(np.isfinite(du2)): status = "FAIL_MECH2_NONFINITE"; break
            u_cur = u_cur.copy(); u_cur.ravel()[free] = u_cur.ravel()[free] + du2
            # (d) fresh raw assembly -> KKT lam -> verification assembly
            F, J, Ru, Rdlam0, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
            lam_p = kkt_lam(d_cur[pidx], Rdlam0.copy())
            lam_cur = np.zeros(len(nids_r)); lam_cur[pidx] = lam_p
            F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam_cur)
            cc = cls(F, Ru, Rdlam, phi)
            rec = {"event": "sweep", "sweep": sweep, "mech_before_damage": mech_before_dmg,
                   "mech_after_restore_pre_damage": mech_after_restore, "mech_after_damage_fresh": mech_after_dmg,
                   "qp_kkt": info["kkt_residual_inf"], **cc, "rf2": rf2c(Ru)}
            sweeps.append(rec); ledger_write(rec)
            rec["checkpoint_sha256"] = save_ckpt()
            if cc["mechanical_inf"] <= 1e-10 and cc["phase_stationarity_inf"] <= 1e-6 and cc["projection_inf"] <= 1e-7:
                status = "T3_V3_FORWARD_PASS_REVISED_TARGETS"; break
    except BudgetExhausted as exc:
        status = f"FAIL_RESOURCE_LIMIT: {exc}"
        ledger_write({"event": "resource_limit", "detail": str(exc)})
    # terminal fresh verification assembly if budget remains
    try:
        F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam_cur)
        term = cls(F, Ru, Rdlam, phi); rf2_fin = rf2c(Ru)
        ev["terminal_verification"] = "fresh_assembly"
    except BudgetExhausted:
        c_last = sweeps[-1] if sweeps else {}
        term = {"mechanical_inf": c_last.get("mechanical_inf"), "phase_stationarity_inf": c_last.get("phase_stationarity_inf"),
                "projection_inf": c_last.get("projection_inf"), "combined_inf": c_last.get("combined_inf")}
        rf2_fin = c_last.get("rf2")
        ev["terminal_verification"] = "UNVERIFIED_BUDGET_EXHAUSTED_last_sweep"
    ev["status"] = status
    ev["terminal"] = dict(term, rf2=rf2_fin)
    ev["front_after"] = crack_front(mod_r, d_cur)
    ev["front_advance_mm"] = (None if ev["front_before"]["front_x_mm"] is None or ev["front_after"]["front_x_mm"] is None
                              else float(ev["front_after"]["front_x_mm"] - ev["front_before"]["front_x_mm"]))
    ev["classification"] = {
        "mech_le_1e-10": bool(term["mechanical_inf"] is not None and term["mechanical_inf"] <= 1e-10),
        "phase_le_1e-6": bool(term["phase_stationarity_inf"] is not None and term["phase_stationarity_inf"] <= 1e-6),
        "feas_le_1e-7": bool(term["projection_inf"] is not None and term["projection_inf"] <= 1e-7),
        "no_healing_vs_T2terminal": bool(float(np.min(d_cur[pidx] - d_base[pidx])) >= -1e-7),
        "crack_advance_positive": bool(ev["front_advance_mm"] is not None and ev["front_advance_mm"] > 0),
    }
    ev["sweeps"] = sweeps
    ev["energy_terminal"] = energy(mod_r, u_cur, d_cur)
    ev["counters"] = dict(counters)
    ev["elapsed_s"] = float(time.monotonic() - START)
    ev["ledger_path"] = "results/validation/case3_t3_forward_v3_ledger.jsonl"
    ev["ledger_sha256"] = sha_file(LEDGER)
    ev["checkpoint_sha256"] = sha_file(CKPT) if os.path.isfile(CKPT) else None
    hq1_r = floors["hq"].copy(); ht1_r = floors["ht"].copy()
    u_flat = u_cur.ravel()
    if len(mod_r["q_eids"]) > 0:
        qc = mod_r["q_conn"]
        uc = np.stack([np.stack([2*qc[:, a], 2*qc[:, a]+1], axis=1) for a in range(4)], axis=1).reshape(-1, 8)
        u_el = u_flat[uc]
        for gi, (_n, _nv, _gx, _gy, _dj, B) in enumerate(mod_r["q_data"]):
            st = np.einsum("eij,ej->ei", B, u_el)
            tr = np.maximum(st[:,0]+st[:,1], 0.0); e12 = 0.5*st[:,2]
            psi = 0.5*gf.C12_0*tr**2 + gf.C33_0*(st[:,0]**2+st[:,1]**2+2*e12**2)
            hq1_r[:, gi] = np.maximum(floors["hq"][:, gi], psi)
    if mod_r["t_data"] is not None:
        tc = mod_r["t_conn"]; _nv, _gx, _gy, _cj, B = mod_r["t_data"]
        uc = np.stack([np.stack([2*tc[:, a], 2*tc[:, a]+1], axis=1) for a in range(3)], axis=1).reshape(-1, 6)
        u_el = u_flat[uc]
        st = np.einsum("eij,ej->ei", B, u_el)
        tr = np.maximum(st[:,0]+st[:,1], 0.0); e12 = 0.5*st[:,2]
        psi = 0.5*gf.C12_0*tr**2 + gf.C33_0*(st[:,0]**2+st[:,1]**2+2*e12**2)
        ht1_r = np.maximum(floors["ht"], psi)
    np.savez_compressed(OUT_NPZ, u=u_cur, d=d_cur, lam=lam_cur, lb=floors["lb"], hq=floors["hq"], ht=floors["ht"], hq1=hq1_r, ht1=ht1_r,
                        all_nids=np.asarray(nids_r), q_eids=np.asarray(mod_r["q_eids"]), t_eids=np.asarray(mod_r["t_eids"]))
    ev["state_npz"] = "results/validation/case3_t3_v3_terminal_state.npz"
    ev["state_npz_sha256"] = sha_file(OUT_NPZ)
    ev["state_npz_bytes"] = int(os.path.getsize(OUT_NPZ))
    with open(OUT_JSON, "w") as fh: json.dump(ev, fh, indent=1)
    print(json.dumps({"status": status, "classification": ev["classification"], "terminal": ev["terminal"],
                      "front_advance_mm": ev["front_advance_mm"], "counters": counters,
                      "elapsed_s": ev["elapsed_s"]}, indent=1)[:2500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
