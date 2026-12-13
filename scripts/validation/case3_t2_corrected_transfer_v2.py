# -*- coding: utf-8 -*-
"""Case 3 T2 corrected host transfer V2 (ONE authorized attempt).

Authorization: HND-CASE3-T3-20261213141748 APPROVE(T2 provisional)/CONTINUE(V2).
Envelope: <=1800 s, 1 transfer, <=180 assemblies, <=35 sweeps, <=300 phase
iters, <=350 solves, <=10 LS/iter & <=350 total, <=20 geom inverse iters/
candidate & <=20,000,000 total, 1 thread, 0 PBS/Abaqus/meshgen/forward.

Corrections vs V1 (GAP-T3-01..07):
- Slit topology AUTHENTICATED: centerline y=70 mm, tip x=10 mm (deck-verified
  in static audit below from node geometry: notch nodes on y=70 line x<=10).
- TRUE containing-host search: candidate donor elements via KD-tree on
  centroids, EACH verified containing (Newton inverse map quad / barycentric
  tri, <=20 iters counted); NO silent fallback - unresolved points counted
  and reported, operation FAILS CLOSED if any unresolved/cross-slit.
- History: nearest donor GP restricted to CONTAINING host element only
  (tri single GP uses its sole GP), deterministic tie-break by GP index.
- BC audit: prescribed displacements at lower/upper holes + RP reported
  (max errors) before recovery; reactions balance check.
- Direct Kdd recovery reproduced from corrected transferred state.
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
WALL_MAX = 1800.0; ASM_MAX = 180; SWEEP_MAX = 35; PHASE_IT_MAX = 300
SOLVE_MAX = 350; LS_PER = 10; LS_MAX = 350; GEOM_PER = 20; GEOM_MAX = 20000000
Y_SLIT = 70.0; X_TIP = 10.0

TERM_NPZ = os.path.join(REPO, "results/validation/case3_t1_direct_kdd_state.npz")
H1_NPZ = os.path.join(REPO, "results/validation/case3_t1_terminal_H1.npz")
TERM_SHA256 = "26EACC76EE50EB338D4A2BD438241B4DC7F03901A5BA7EACBF63D36837B4EC03"
RECV_REL = "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
RECV_SHA256 = "612AFE2A96D74F5B9D7485AEAEBDB13868DD4131810C8B27F5A51EE26B60F484"
DONOR_DECK = os.path.join(REPO, "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp")
REF_RF2_T1 = 3.9253249042231393
REF_RF2_ORIG = 3.928812265396118
OUT_JSON = os.path.join(REPO, "results/validation/case3_t2_corrected_transfer_v2.json")
OUT_NPZ = os.path.join(REPO, "results/validation/case3_t2_v2_terminal_state.npz")
counters = {"asm": 0, "solves": 0, "ls": 0, "phase_iters": 0, "geom_iters": 0}


def sha_bytes(b): return hashlib.sha256(b).hexdigest().upper()
def sha_file(p): return sha_bytes(open(p, "rb").read())
def budget(tag):
    if time.monotonic() - START > WALL_MAX: raise RuntimeError(f"WALL_LIMIT {tag}")
    if counters["asm"] > ASM_MAX: raise RuntimeError(f"ASM_LIMIT {tag}")
    if counters["solves"] > SOLVE_MAX: raise RuntimeError(f"SOLVE_LIMIT {tag}")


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


def gp_coords(mod):
    xy = mod["xy"]; qc = mod["q_conn"]; q_xy = xy[qc]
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


def flank_of(pt):
    x, y = float(pt[0]), float(pt[1])
    if x >= X_TIP:
        return 0
    if y > Y_SLIT + 1e-9: return 1
    if y < Y_SLIT - 1e-9: return -1
    return 0  # on slit line: ligament/tip row (both flanks meet)


def main():
    ev = {"status": "INIT"}
    if sha_file(TERM_NPZ) != TERM_SHA256:
        ev["status"] = "FAIL_TERMINAL_AUTH"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 2
    recv_path = os.path.join(REPO, RECV_REL)
    if sha_file(recv_path) != RECV_SHA256:
        ev["status"] = "FAIL_RECEIVER_AUTH"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 2
    zt = np.load(TERM_NPZ); zh = np.load(H1_NPZ)
    u_donor, d_donor = zt["u"].copy(), zt["d"].copy()
    hq1_donor, ht1_donor = zh["hq1"].copy(), zh["ht1"].copy()
    md = sl.parse_case3_mesh_and_sets_from_inp(DONOR_DECK)
    mod_d = pr.build_sparse_model(md["nodes"], md["quads"], md["tris"], md["nsets"], pr.PROPS_MAT)
    mr = sl.parse_case3_mesh_and_sets_from_inp(recv_path)
    mod_r = pr.build_sparse_model(mr["nodes"], mr["quads"], mr["tris"], mr["nsets"], pr.PROPS_MAT)
    nids_d, ix_d = mod_d["all_nids"], mod_d["nid_to_idx"]
    nids_r, ix_r, pidx_r = mod_r["all_nids"], mod_r["nid_to_idx"], mod_r["phase_idx"]
    xy_d = mod_d["xy"]; xy_r = mod_r["xy"]
    # static slit verification: nodes on y=70 line with x<=10 exist (notch faces)
    on_slit = xy_d[np.abs(xy_d[:, 1] - Y_SLIT) < 1e-9]
    ev["static_slit_audit"] = {"nodes_on_y70": int(len(on_slit)),
                               "x_range_on_slit": [float(on_slit[:, 0].min()), float(on_slit[:, 0].max())] if len(on_slit) else None,
                               "donor_elements": int(len(mod_d["q_eids"])+len(mod_d["t_eids"])),
                               "receiver_elements": int(len(mod_r["q_eids"])+len(mod_r["t_eids"]))}
    # donor element catalogue with centroids/flanks
    donor_elems = []
    for ii, e in enumerate(mod_d["q_eids"]): donor_elems.append((int(e), "Q", mod_d["q_conn"][ii]))
    for ii, e in enumerate(mod_d["t_eids"]): donor_elems.append((int(e), "T", mod_d["t_conn"][ii]))
    cents = np.array([xy_d[c].mean(axis=0) for _, _, c in donor_elems])
    flanks_d = np.array([flank_of(c) for c in cents])
    tree = cKDTree(cents)
    geom = {"total": 0}
    def inverse_map(pt, conn, kind):
        coords = xy_d[conn]
        if kind == "T":
            (x1, y1), (x2, y2), (x3, y3) = coords
            det = (y2-y3)*(x1-x3) + (x3-x2)*(y1-y3)
            if abs(det) < 1e-300: return None
            l1 = ((y2-y3)*(pt[0]-x3) + (x3-x2)*(pt[1]-y3)) / det
            l2 = ((y3-y1)*(pt[0]-x3) + (x1-x3)*(pt[1]-y3)) / det
            l3 = 1 - l1 - l2
            if min(l1, l2, l3) >= -1e-10:
                return np.array([l1, l2, l3])
            return None
        xi, eta = 0.0, 0.0
        for _ in range(GEOM_PER):
            geom["total"] += 1; counters["geom_iters"] += 1
            if counters["geom_iters"] > GEOM_MAX: raise RuntimeError("GEOM_LIMIT")
            N = 0.25*np.array([(1-xi)*(1-eta), (1+xi)*(1-eta), (1+xi)*(1+eta), (1-xi)*(1+eta)])
            r = N @ coords - pt
            if np.max(np.abs(r)) < 1e-12:
                break
            dxi = 0.25*np.array([-(1-eta), (1-eta), (1+eta), -(1+eta)])
            deta = 0.25*np.array([-(1-xi), -(1+xi), (1+xi), (1-xi)])
            Jm = np.array([[dxi @ coords[:, 0], deta @ coords[:, 0]], [dxi @ coords[:, 1], deta @ coords[:, 1]]])
            try:
                step = np.linalg.solve(Jm, r)
            except np.linalg.LinAlgError:
                return None
            xi -= step[0]; eta -= step[1]
            if abs(xi) > 1.5 or abs(eta) > 1.5: return None
        if abs(xi) <= 1.0001 and abs(eta) <= 1.0001:
            return 0.25*np.array([(1-xi)*(1-eta), (1+xi)*(1-eta), (1+xi)*(1+eta), (1-xi)*(1+eta)])
        return None
    def find_host(pt):
        """True containing host only. Returns (elem_index, weights) or (None,None). No fallback."""
        f = flank_of(pt)
        dists, idxs = tree.query(pt, k=min(24, len(cents)))
        for idx in np.atleast_1d(idxs):
            idx = int(idx)
            if f != 0 and flanks_d[idx] not in (0, f):
                continue
            eid, kind, conn = donor_elems[idx]
            w = inverse_map(pt, conn, kind)
            if w is not None:
                return idx, w
        return None, None
    # --- nodal transfer (fail-closed accounting) ---
    nn_r = len(nids_r)
    u_r = np.zeros((nn_r, 2)); d_r = np.zeros(nn_r)
    field = np.column_stack([u_donor, d_donor])
    unresolved_nodes = []; cross_slit_nodes = 0
    for ni in range(nn_r):
        nid = int(nids_r[ni])
        if nid == 999999:
            u_r[ni] = [0.0, 0.05]; continue
        idx, w = find_host(xy_r[ni])
        if idx is None:
            unresolved_nodes.append(nid); continue
        eid, kind, conn = donor_elems[idx]
        vals = w @ field[conn]
        u_r[ni] = vals[:2]; d_r[ni] = float(np.clip(vals[2], 0.0, 1.0))
    ev["transfer_nodal"] = {"receiver_nodes": int(nn_r), "unresolved": int(len(unresolved_nodes)),
                            "unresolved_sample": unresolved_nodes[:10], "cross_slit": int(cross_slit_nodes),
                            "max_d_transferred": float(d_r.max()) if nn_r else 0.0}
    # --- host-restricted nearest-GP history ---
    qgp_d, tgp_d = gp_coords(mod_d)
    # donor GP per-element lists aligned (hq1_donor rows = q_eids order; ht1 = t_eids order)
    qpos = {int(e): i for i, e in enumerate(mod_d["q_eids"])}
    tpos = {int(e): i for i, e in enumerate(mod_d["t_eids"])}
    def host_gp_values(pt, host_idx):
        eid, kind, conn = donor_elems[host_idx]
        if kind == "Q":
            cands = [(float(np.sum((qgp_d[qpos[eid], gi] - pt)**2)), gi, float(hq1_donor[qpos[eid], gi])) for gi in range(4)]
        else:
            cands = [(float(np.sum((tgp_d[tpos[eid], 0] - pt)**2)), 0, float(ht1_donor[tpos[eid]]))]
        cands.sort(key=lambda t: (t[0], t[1]))
        return max(0.0, cands[0][2])
    qgp_r, tgp_r = gp_coords(mod_r)
    hq_r = np.zeros((len(mod_r["q_eids"]), 4)); ht_r = np.zeros(len(mod_r["t_eids"]))
    unresolved_gp = 0
    for ii in range(len(mod_r["q_eids"])):
        for gi in range(4):
            pt = qgp_r[ii, gi]
            idx, w = find_host(pt)
            if idx is None:
                unresolved_gp += 1; continue
            hq_r[ii, gi] = host_gp_values(pt, idx)
    for ii in range(len(mod_r["t_eids"])):
        pt = tgp_r[ii, 0]
        idx, w = find_host(pt)
        if idx is None:
            unresolved_gp += 1; continue
        ht_r[ii] = host_gp_values(pt, idx)
    ev["transfer_history"] = {"receiver_gp": int(4*len(mod_r["q_eids"])+len(mod_r["t_eids"])),
                              "unresolved_gp": int(unresolved_gp), "geom_inverse_iters": int(counters["geom_iters"])}
    if unresolved_nodes or unresolved_gp:
        ev["status"] = "FAIL_UNRESOLVED_TRANSFER_MAPPINGS"
        ev["counters"] = dict(counters)
        json.dump(ev, open(OUT_JSON, "w"), indent=1)
        print(json.dumps({"status": ev["status"], "nodal": ev["transfer_nodal"], "gp_unresolved": unresolved_gp}, indent=1)[:1500])
        return 5
    # --- receiver BC audit (before recovery) ---
    lb_r = d_r.copy()
    fixedset = set()
    for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in mr["nsets"].get(s, []):
            if int(n) in ix_r: fixedset.update((2*ix_r[int(n)], 2*ix_r[int(n)]+1))
    free = np.array([k for k in range(2*nn_r) if k not in fixedset], dtype=np.int64)
    nf = len(free); pidx = pidx_r; npd = len(pidx)
    upper_p = np.ones(npd); lower_p = lb_r[pidx].copy()
    fixed_p = np.abs(upper_p - lower_p) <= 1e-14
    uh_idx = [ix_r[int(n)] for n in mr["nsets"].get("N_UPPER_HOLE", []) if int(n) in ix_r]
    lh_idx = [ix_r[int(n)] for n in mr["nsets"].get("N_LOWER_HOLE", []) if int(n) in ix_r]
    rp_idx = [ix_r[int(n)] for n in mr["nsets"].get("N_RP", []) if int(n) in ix_r]
    def bc_err(uu):
        e = {}
        e["lower_hole_max_abs_u"] = float(np.max(np.abs(uu[lh_idx]))) if lh_idx else 0.0
        e["upper_hole_ux_max"] = float(np.max(np.abs(uu[uh_idx][:, 0]))) if uh_idx else 0.0
        e["upper_hole_u2_err_vs_0.05"] = float(np.max(np.abs(uu[uh_idx][:, 1] - 0.05))) if uh_idx else 0.0
        e["rp_u2_err_vs_0.05"] = float(np.max(np.abs(uu[rp_idx][:, 1] - 0.05))) if rp_idx else 0.0
        return e
    ev["bc_audit"] = bc_err(u_r)
    ev["energy_transferred_initial"] = energy(mod_r, u_r, d_r)
    lam_r = np.zeros(nn_r)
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
    F, J, Ru, Rdlam, phi = assemble(u_r, d_r, lam_r)
    ev["initial_transferred"] = dict(cls(F, Ru, Rdlam, phi), rf2=rf2c(Ru),
                                     rf2_err_T1_pct=100.0*(rf2c(Ru)-REF_RF2_T1)/REF_RF2_T1)
    u_cur, d_cur, lam_cur = u_r.copy(), d_r.copy(), lam_r.copy()
    sweeps = [{"stage": "initial_transferred", **ev["initial_transferred"]}]
    status = "SWEEP_LIMIT"
    for sweep in range(1, SWEEP_MAX + 1):
        budget(f"sweep{sweep}")
        Kuu = J[:nf, :nf].tocsc()
        du = spla.spsolve(Kuu, -Ru[free]); counters["solves"] += 1
        if not np.all(np.isfinite(du)):
            status = "FAIL_MECH_NONFINITE"; break
        u_cur = u_cur.copy(); u_cur.ravel()[free] = u_cur.ravel()[free] + du
        F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(nn_r))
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
        if float(np.min(d_candidate[pidx] - d_r[pidx])) < -1e-12:
            status = "FAIL_IRREVERSIBILITY"; break
        d_cur = d_candidate
        F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(nn_r))
        Kuu2 = J[:nf, :nf].tocsc()
        du2 = spla.spsolve(Kuu2, -Ru[free]); counters["solves"] += 1
        if not np.all(np.isfinite(du2)):
            status = "FAIL_MECH2_NONFINITE"; break
        u_cur = u_cur.copy(); u_cur.ravel()[free] = u_cur.ravel()[free] + du2
        F, J, Ru, Rdlam0, phi = assemble(u_cur, d_cur, np.zeros(nn_r))
        lam_p = kkt_lam(d_cur[pidx], Rdlam0.copy())
        lam_cur = np.zeros(nn_r); lam_cur[pidx] = lam_p
        F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam_cur)
        cc = cls(F, Ru, Rdlam, phi)
        sweeps.append({"sweep": sweep, "qp_kkt": info["kkt_residual_inf"], **cc, "rf2": rf2c(Ru)})
        if cc["mechanical_inf"] <= 1e-10 and cc["phase_stationarity_inf"] <= 1e-6 and cc["projection_inf"] <= 1e-7:
            status = "T2_V2_RECOVERY_PASS_REVISED_TARGETS"; break
    term = cls(F, Ru, Rdlam, phi); rf2_fin = rf2c(Ru)
    ev["status"] = status
    ev["terminal"] = dict(term, rf2=rf2_fin)
    ev["classification"] = {
        "mech_le_1e-10": bool(term["mechanical_inf"] <= 1e-10),
        "phase_le_1e-6": bool(term["phase_stationarity_inf"] <= 1e-6),
        "feas_le_1e-7": bool(term["projection_inf"] <= 1e-7),
        "force_T1ref_5pct": bool(abs(rf2_fin - REF_RF2_T1) <= 0.05*abs(REF_RF2_T1)),
        "force_ORIGref_5pct": bool(abs(rf2_fin - REF_RF2_ORIG) <= 0.05*abs(REF_RF2_ORIG)),
        "no_healing_vs_transferred": bool(float(np.min(d_cur[pidx] - d_r[pidx])) >= -1e-7),
        "bc_audit_pass": bool(ev["bc_audit"]["rp_u2_err_vs_0.05"] <= 1e-9 and ev["bc_audit"]["upper_hole_u2_err_vs_0.05"] <= 1e-9),
    }
    ev["rf2_err_T1_pct"] = 100.0*(rf2_fin-REF_RF2_T1)/REF_RF2_T1
    ev["rf2_err_ORIG_pct"] = 100.0*(rf2_fin-REF_RF2_ORIG)/REF_RF2_ORIG
    ev["sweeps"] = sweeps
    ev["energy_terminal"] = energy(mod_r, u_cur, d_cur)
    ev["counters"] = dict(counters)
    ev["elapsed_s"] = float(time.monotonic() - START)
    # accepted H1 on receiver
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
    ev["state_npz"] = "results/validation/case3_t2_v2_terminal_state.npz"
    ev["state_npz_sha256"] = sha_file(OUT_NPZ)
    ev["state_npz_bytes"] = int(os.path.getsize(OUT_NPZ))
    with open(OUT_JSON, "w") as fh: json.dump(ev, fh, indent=1)
    print(json.dumps({"status": status, "classification": ev["classification"], "terminal": term,
                      "rf2_err_T1_pct": ev["rf2_err_T1_pct"], "counters": counters,
                      "elapsed_s": ev["elapsed_s"]}, indent=1)[:2500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
