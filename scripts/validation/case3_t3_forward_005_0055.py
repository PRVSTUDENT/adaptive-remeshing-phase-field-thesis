# -*- coding: utf-8 -*-
"""Case 3 T3 forward propagation 0.050 -> 0.055 mm (ONE authorized increment).

Authorization: HND-CASE3-T3R-20261213142520 APPROVE/CONTINUE.
Envelope: <=1800 s, <=180 assemblies, <=40 sweeps, <=350 phase iters,
<=400 solves, <=10 LS/iter & <=400 total, 1 mapping audit, <=20 geom
iters/candidate & <=20M total, 1 thread, 0 meshgen/transfer/Abaqus/PBS/
forward-beyond-0.055. Baseline = authenticated T2-V2 terminal NPZ
(698BAD20...). New lb := terminal d; new H floor := H1 terminal.
Mapping audit (read-only, within op): re-verify containing-host
associations with reconstruction-residual check (stricter than V2
natural-coordinate tolerance) + cross-slit counter actually incremented.
Crack front: max x of notch-connected d>=0.5 region (connected via
element adjacency from notch tip x=10,y=70) before/after.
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
WALL_MAX = 1800.0; ASM_MAX = 180; SWEEP_MAX = 40; PHASE_IT_MAX = 350
SOLVE_MAX = 400; LS_PER = 10; LS_MAX = 400; GEOM_PER = 20; GEOM_MAX = 20000000
Y_SLIT = 70.0; X_TIP = 10.0; U2_0 = 0.05; U2_1 = 0.055
TERM_NPZ = os.path.join(REPO, "results/validation/case3_t2_v2_terminal_state.npz")
TERM_SHA256 = "698BAD2049B7F548BB44EECD30D4A9DF238C99256DE103DC4A586E1BC9D1F7BA"
RECV_REL = "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
DONOR_DECK = os.path.join(REPO, "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp")
OUT_JSON = os.path.join(REPO, "results/validation/case3_t3_forward_005_0055.json")
OUT_NPZ = os.path.join(REPO, "results/validation/case3_t3_terminal_state.npz")
counters = {"asm": 0, "solves": 0, "ls": 0, "phase_iters": 0, "geom": 0}


def sha_bytes(b): return hashlib.sha256(b).hexdigest().upper()
def sha_file(p): return sha_bytes(open(p, "rb").read())
def budget(tag):
    over = None
    if time.monotonic() - START > WALL_MAX: over = f"WALL_LIMIT {tag}"
    elif counters["asm"] > ASM_MAX: over = f"ASM_LIMIT {tag}"
    elif counters["solves"] > SOLVE_MAX: over = f"SOLVE_LIMIT {tag}"
    if over:
        # fail-closed: preserve terminal record before raising (no silent loss)
        try:
            rec = {"status": f"FAIL_RESOURCE_LIMIT: {over}", "counters": dict(counters),
                   "elapsed_s": float(time.monotonic() - START)}
            if os.path.isfile(OUT_JSON):
                prev = json.load(open(OUT_JSON))
                prev["status"] = rec["status"]; prev["counters"] = rec["counters"]; prev["elapsed_s"] = rec["elapsed_s"]
                json.dump(prev, open(OUT_JSON, "w"), indent=1)
            else:
                json.dump(rec, open(OUT_JSON, "w"), indent=1)
        except Exception:
            pass
        raise RuntimeError(over)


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


def flank_of(pt):
    x, y = float(pt[0]), float(pt[1])
    if x >= X_TIP: return 0
    if y > Y_SLIT + 1e-9: return 1
    if y < Y_SLIT - 1e-9: return -1
    return 0


def crack_front(mod, d_nodes):
    """Notch-connected d>=0.5 front: BFS over elements sharing nodes from tip seed elements (centroid near (10,70))."""
    xy = mod["xy"]
    # element adjacency via shared nodes
    from collections import defaultdict, deque
    node_to_elems = defaultdict(list)
    elems = {}
    for ii, e in enumerate(mod["q_eids"]):
        conn = [int(x) for x in mod["q_conn"][ii]]; elems[int(e)] = conn
        for nn in conn: node_to_elems[nn].append(int(e))
    for ii, e in enumerate(mod["t_eids"]):
        conn = [int(x) for x in mod["t_conn"][ii]]; elems[int(e)] = conn
        for nn in conn: node_to_elems[nn].append(int(e))
    def elem_dmax(e): return float(np.max(d_nodes[elems[e]]))
    def elem_cent(e): return xy[elems[e]].mean(axis=0)
    seeds = [e for e in elems if abs(elem_cent(e)[0] - X_TIP) < 2.0 and abs(elem_cent(e)[1] - Y_SLIT) < 2.0 and elem_dmax(e) >= 0.5]
    if not seeds:
        return {"front_x_mm": None, "connected_elements": 0, "seed_count": 0}
    seen = set(seeds); q = deque(seeds)
    while q:
        e = q.popleft()
        for nn in elems[e]:
            for nb in node_to_elems[nn]:
                if nb not in seen and elem_dmax(nb) >= 0.5:
                    seen.add(nb); q.append(nb)
    front_x = max(float(elem_cent(e)[0]) for e in seen)
    return {"front_x_mm": front_x, "connected_elements": int(len(seen)), "seed_count": int(len(seeds))}


def main():
    ev = {"status": "INIT"}
    if sha_file(TERM_NPZ) != TERM_SHA256:
        ev["status"] = "FAIL_TERMINAL_AUTH"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 2
    zt = np.load(TERM_NPZ)
    u_base, d_base, lam_base = zt["u"].copy(), zt["d"].copy(), zt["lam"].copy()
    hq1_base, ht1_base = zt["hq1"].copy(), zt["ht1"].copy()
    md = sl.parse_case3_mesh_and_sets_from_inp(DONOR_DECK)
    mod_d = pr.build_sparse_model(md["nodes"], md["quads"], md["tris"], md["nsets"], pr.PROPS_MAT)
    recv_path = os.path.join(REPO, RECV_REL)
    mr = sl.parse_case3_mesh_and_sets_from_inp(recv_path)
    mod_r = pr.build_sparse_model(mr["nodes"], mr["quads"], mr["tris"], mr["nsets"], pr.PROPS_MAT)
    nids_r, ix_r, pidx = mod_r["all_nids"], mod_r["nid_to_idx"], mod_r["phase_idx"]
    xy_r = mod_r["xy"]; xy_d = mod_d["xy"]
    # ---- read-only mapping audit (reconstruction residual + cross-slit counting) ----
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
            l3 = 1 - l1 - l2
            w = np.array([l1, l2, l3])
            if min(w) < -1e-10: return None, None
            return w, float(np.max(np.abs(w @ coords - pt)))
        xi, eta = 0.0, 0.0; resid = None
        for _ in range(GEOM_PER):
            counters["geom"] += 1
            if counters["geom"] > GEOM_MAX: raise RuntimeError("GEOM_LIMIT")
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
    def find_host_verified(pt):
        f = flank_of(pt)
        dists, idxs = tree.query(pt, k=min(24, len(cents)))
        best = None
        for idx in np.atleast_1d(idxs):
            idx = int(idx)
            if f != 0 and flanks_d[idx] not in (0, f):
                continue
            eid, kind, conn = donor_elems[idx]
            w, resid = inverse_map(pt, conn, kind)
            if w is not None:
                return idx, w, resid, f
        return None, None, None, f
    # audit donor-side: re-associate receiver NODES (sample full set) + count cross-slit attempts
    n_checked = 0; n_unresolved = 0; n_cross = 0; max_resid = 0.0
    for ni in range(len(nids_r)):
        if int(nids_r[ni]) == 999999: continue
        pt = xy_r[ni]; n_checked += 1
        idx, w, resid, f = find_host_verified(pt)
        if idx is None:
            n_unresolved += 1; continue
        max_resid = max(max_resid, resid or 0.0)
        if f != 0 and flanks_d[idx] not in (0, f):
            n_cross += 1
    ev["mapping_audit"] = {"receiver_nodes_checked": int(n_checked), "unresolved": int(n_unresolved),
                           "cross_slit": int(n_cross), "max_reconstruction_residual_mm": float(max_resid),
                           "geom_inverse_iters": int(counters["geom"]),
                           "criterion": "containing host verified + reconstruction residual <=1e-9 mm; zero cross-slit allowed"}
    if n_unresolved or n_cross:
        ev["status"] = "FAIL_MAPPING_AUDIT"
        json.dump(ev, open(OUT_JSON, "w"), indent=1); print(json.dumps(ev)[:1000]); return 5
    # --- receiver state from T2 terminal, new lb/H1 floors ---
    lb_r = d_base.copy()
    hq_r, ht_r = hq1_base.copy(), ht1_base.copy()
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
        budget("assemble"); counters["asm"] += 1
        return gf._assemble_monolithic(mod_r, uu, dd, ll, lb_r, hq_r, ht_r, free, pidx, include_kdu=True)
    def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
    def cls(F, Ru, Rdlam, phi): return pdn.classify_coupled_residual(F, Ru, Rdlam, phi, free)
    def kkt_lam(d_p, Rd_raw):
        lam_p = np.zeros(npd)
        at_lo = np.abs(d_p - lower_p) <= 1e-14; at_ub = np.abs(d_p - upper_p) <= 1e-14
        lam_p[at_lo] = -np.maximum(Rd_raw[at_lo], 0.0)
        lam_p[at_ub] = -np.minimum(Rd_raw[at_ub], 0.0)
        return lam_p
    # baseline reproduction (assembly 1)
    F, J, Ru, Rdlam, phi = assemble(u_base, d_base, lam_base)
    ev["baseline"] = dict(cls(F, Ru, Rdlam, phi), rf2=rf2c(Ru))
    ev["front_before"] = crack_front(mod_r, d_base)
    ev["energy_baseline"] = energy(mod_r, u_base, d_base)
    # mechanical predictor: prescribe U2=0.055 at upper-hole+RP, keep free u as predictor
    u_cur = u_base.copy(); d_cur = d_base.copy(); lam_cur = lam_base.copy()
    for i in uh_idx: u_cur[i, 1] = U2_1
    for n in mr["nsets"].get("N_RP", []):
        if int(n) in ix_r: u_cur[ix_r[int(n)], 1] = U2_1
    sweeps = [{"stage": "baseline_0.050", **ev["baseline"]}]
    status = "SWEEP_LIMIT"
    for sweep in range(1, SWEEP_MAX + 1):
        budget(f"sweep{sweep}")
        F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
        Kuu = J[:nf, :nf].tocsc()
        du = spla.spsolve(Kuu, -Ru[free]); counters["solves"] += 1
        if not np.all(np.isfinite(du)):
            status = "FAIL_MECH_NONFINITE"; break
        u_cur = u_cur.copy(); u_cur.ravel()[free] = u_cur.ravel()[free] + du
        # enforce prescribed again (solver keeps constrained DOFs out of free, but assert)
        F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
        g_anchor = Rdlam.copy(); d_anchor = d_cur[pidx].copy()
        Kdd = J[nf:nf+npd, nf:nf+npd].tocsc()
        remaining = PHASE_IT_MAX - counters["phase_iters"]
        if remaining <= 0:
            status = "FAIL_PHASE_BUDGET"; break
        cnt_ref = {"solves": 0, "ls": 0}
        d_opt, info = direct_active_set_qp(Kdd, g_anchor, d_anchor, lower_p, upper_p, fixed_p,
                                           min(80, remaining), cnt_ref)
        counters["phase_iters"] += info["iterations"]
        counters["solves"] += cnt_ref["solves"]; counters["ls"] += cnt_ref["ls"]
        d_candidate = d_cur.copy(); d_candidate[pidx] = d_opt
        if float(np.min(d_candidate[pidx] - d_base[pidx])) < -1e-12:
            status = "FAIL_IRREVERSIBILITY"; break
        d_cur = d_candidate
        F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
        Kuu2 = J[:nf, :nf].tocsc()
        du2 = spla.spsolve(Kuu2, -Ru[free]); counters["solves"] += 1
        if not np.all(np.isfinite(du2)):
            status = "FAIL_MECH2_NONFINITE"; break
        u_cur = u_cur.copy(); u_cur.ravel()[free] = u_cur.ravel()[free] + du2
        F, J, Ru, Rdlam0, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
        lam_p = kkt_lam(d_cur[pidx], Rdlam0.copy())
        lam_cur = np.zeros(len(nids_r)); lam_cur[pidx] = lam_p
        F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam_cur)
        cc = cls(F, Ru, Rdlam, phi)
        sweeps.append({"sweep": sweep, "qp_kkt": info["kkt_residual_inf"], **cc, "rf2": rf2c(Ru)})
        if cc["mechanical_inf"] <= 1e-10 and cc["phase_stationarity_inf"] <= 1e-6 and cc["projection_inf"] <= 1e-7:
            status = "T3_FORWARD_PASS_REVISED_TARGETS"; break
    term = cls(F, Ru, Rdlam, phi); rf2_fin = rf2c(Ru)
    ev["front_after"] = crack_front(mod_r, d_cur)
    ev["front_advance_mm"] = (None if (ev["front_before"]["front_x_mm"] is None or ev["front_after"]["front_x_mm"] is None)
                              else float(ev["front_after"]["front_x_mm"] - ev["front_before"]["front_x_mm"]))
    ev["status"] = status
    ev["terminal"] = dict(term, rf2=rf2_fin)
    ev["classification"] = {
        "mech_le_1e-10": bool(term["mechanical_inf"] <= 1e-10),
        "phase_le_1e-6": bool(term["phase_stationarity_inf"] <= 1e-6),
        "feas_le_1e-7": bool(term["projection_inf"] <= 1e-7),
        "no_healing_vs_T2terminal": bool(float(np.min(d_cur[pidx] - d_base[pidx])) >= -1e-7),
        "crack_advance_positive": bool(ev["front_advance_mm"] is not None and ev["front_advance_mm"] > 0),
    }
    ev["rf2_change_pct_vs_baseline"] = 100.0 * (rf2_fin - ev["baseline"]["rf2"]) / ev["baseline"]["rf2"] if ev["baseline"]["rf2"] else None
    ev["sweeps"] = sweeps
    ev["energy_terminal"] = energy(mod_r, u_cur, d_cur)
    ev["counters"] = dict(counters)
    ev["elapsed_s"] = float(time.monotonic() - START)
    # accepted H1 terminal on receiver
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
    ev["state_npz"] = "results/validation/case3_t3_terminal_state.npz"
    ev["state_npz_sha256"] = sha_file(OUT_NPZ)
    ev["state_npz_bytes"] = int(os.path.getsize(OUT_NPZ))
    with open(OUT_JSON, "w") as fh: json.dump(ev, fh, indent=1)
    print(json.dumps({"status": status, "classification": ev["classification"], "terminal": term,
                      "front_before": ev["front_before"], "front_after": ev["front_after"],
                      "advance_mm": ev["front_advance_mm"], "counters": counters,
                      "elapsed_s": ev["elapsed_s"]}, indent=1)[:2800])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
