# -*- coding: utf-8 -*-
"""Case 3 T2 nonmatching transfer + fixed-load recovery (ONE authorized attempt).

Authorization: HND-CASE3-T2-20261213141022 APPROVE/CONTINUE.
Envelope: <=1800 s, <=160 assemblies, <=30 sweeps, <=250 phase iters,
<=300 solves, <=10 LS/iter & <=300 total, 1 transfer, 1 thread,
0 PBS/Abaqus/meshgen/forward. Receiver = JOB2 deck physical mesh
(23126 el, sha-pinned). Transfer: seam-guarded host interpolation for
nodal u/d + HOST_NEAREST_GP for H1 (qualified principles; Mode1 engine
is 1x1-geometry-specific so Case-3 slit guard implemented here:
slit along y=60? -- classified by donor/receiver geometry: Case 3 slit
is horizontal notch at mid-height extending from left edge; guard =
recipient node/GP flank by donor host centroid side relative to slit
line y = slit_y for x < tip_x (derived from deck node coordinates:
notch tip x from donor damage front / deck geometry audit in-code).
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
from scripts.validation.case3_t1_direct_kdd_recovery import direct_active_set_qp, kkt_residual_inf  # noqa: E402

sl = std.sl
START = time.monotonic()
WALL_MAX = 1800.0; ASM_MAX = 160; SWEEP_MAX = 30; PHASE_IT_MAX = 250
SOLVE_MAX = 300; LS_PER = 10; LS_MAX = 300

TERM_NPZ = os.path.join(REPO, "results/validation/case3_t1_direct_kdd_state.npz")
H1_NPZ = os.path.join(REPO, "results/validation/case3_t1_terminal_H1.npz")
TERM_SHA256 = "26EACC76EE50EB338D4A2BD438241B4DC7F03901A5BA7EACBF63D36837B4EC03"
RECV_REL = "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
RECV_SHA256 = "612AFE2A96D74F5B9D7485AEAEBDB13868DD4131810C8B27F5A51EE26B60F484"
REF_RF2_T1 = 3.9253249042231393
REF_RF2_ORIG = 3.928812265396118
OUT_JSON = os.path.join(REPO, "results/validation/case3_t2_transfer_recovery.json")
OUT_NPZ = os.path.join(REPO, "results/validation/case3_t2_terminal_state.npz")
counters = {"asm": 0, "solves": 0, "ls": 0, "phase_iters": 0}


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
    """All GP coords in assembler order: quads (nq,4,2) then tris (nt,2)."""
    xy = mod["xy"]; qc = mod["q_conn"]
    q_xy = xy[qc]
    gp4 = [(-0.577350269189626, -0.577350269189626), (0.577350269189626, -0.577350269189626),
           (0.577350269189626, 0.577350269189626), (-0.577350269189626, 0.577350269189626)]
    qgp = np.zeros((len(qc), 4, 2))
    for gi, (xi, eta) in enumerate(gp4):
        N = 0.25*np.array([(1-xi)*(1-eta), (1+xi)*(1-eta), (1+xi)*(1+eta), (1-xi)*(1+eta)])
        qgp[:, gi, :] = np.einsum("a,eaj->ej", N, q_xy)
    tgp = None
    if mod["t_data"] is not None:
        tc = mod["t_conn"]; t_xy = xy[tc]
        cent = t_xy.mean(axis=1)
        tgp = cent[:, None, :]
    return qgp, tgp


def main():
    ev = {"status": "INIT"}
    # --- authenticate terminal + H1 ---
    if sha_file(TERM_NPZ) != TERM_SHA256:
        ev["status"] = "FAIL_TERMINAL_AUTH"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 2
    zt = np.load(TERM_NPZ); zh = np.load(H1_NPZ)
    u_donor, d_donor = zt["u"].copy(), zt["d"].copy()
    hq1_donor, ht1_donor = zh["hq1"].copy(), zh["ht1"].copy()
    hq0_donor, ht0_donor = zt["hq"].copy(), zt["ht"].copy()
    # donor model (coarse) for GP coords / host search
    deck_donor = os.path.join(REPO, "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp")
    md = sl.parse_case3_mesh_and_sets_from_inp(deck_donor)
    mod_d = pr.build_sparse_model(md["nodes"], md["quads"], md["tris"], md["nsets"], pr.PROPS_MAT)
    # --- receiver mesh from JOB2 deck (physical CPE blocks via parser) ---
    recv_path = os.path.join(REPO, RECV_REL)
    if sha_file(recv_path) != RECV_SHA256:
        ev["status"] = "FAIL_RECEIVER_AUTH"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 2
    mr = sl.parse_case3_mesh_and_sets_from_inp(recv_path)
    nodes_r, quads_r, tris_r, nsets_r = mr["nodes"], mr["quads"], mr["tris"], mr["nsets"]
    mod_r = pr.build_sparse_model(nodes_r, quads_r, tris_r, nsets_r, pr.PROPS_MAT)
    nids_r = mod_r["all_nids"]; ix_r = mod_r["nid_to_idx"]; pidx_r = mod_r["phase_idx"]
    ev["receiver"] = {"sha256": RECV_SHA256, "nodes": int(len(nids_r)), "quads": int(len(mod_r["q_eids"])),
                      "tris": int(len(mod_r["t_eids"])), "physical_elements": int(len(mod_r["q_eids"])+len(mod_r["t_eids"])),
                      "gauss_points": int(4*len(mod_r["q_eids"])+len(mod_r["t_eids"]))}
    if ev["receiver"]["physical_elements"] != 23126:
        ev["status"] = "FAIL_RECEIVER_ELEMENT_COUNT"
        json.dump(ev, open(OUT_JSON, "w"), indent=1); print(json.dumps(ev)[:800]); return 2
    # --- seam guard geometry: slit y from donor nodes with duplicate-x discontinuity:
    # derive slit_y as y-coord with max node density gap: use deck notch: nodes at x~0 line.
    xy_d = mod_d["xy"]
    # slit line: horizontal line y=const where donor has nodes spanning x in [0, tip]; estimate tip from max-damage front +0.5
    # Simpler robust guard: flank by sign of (y - y_slit) for x < x_tip, unrestricted beyond tip.
    # Determine y_slit as median y of left-edge (x<1e-9) nodes excluding top/bottom rows.
    left = xy_d[xy_d[:, 0] < 1e-9]
    y_slit = float(np.median(left[:, 1])) if len(left) else 60.0
    # x_tip: max x with donor nodal d>0.5 (damage front)
    d_donor_nodes = d_donor
    front = xy_d[d_donor_nodes > 0.5]
    x_tip = float(front[:, 0].max()) if len(front) else 0.0
    ev["seam_guard"] = {"y_slit_estimated": y_slit, "x_tip_from_d_gt_0.5": x_tip,
                        "note": "flank guard applies only for x < x_tip+tol; beyond tip unrestricted (ligament)"}
    def flank(xy):
        x, y = xy
        if x >= x_tip - 1e-9:
            return 0
        return 1 if y >= y_slit else -1
    # --- transfer nodal u/d via host-element shape interpolation (seam-guarded) ---
    # donor element centroids + flank for host search
    xy_donor = mod_d["xy"]
    def elem_centroids(mod):
        cents = {}
        for e in mod["q_eids"]:
            cents[int(e)] = xy_donor if False else None
        return cents
    # Build donor element list with conn (indices) and centroids/flanks
    donor_elems = []  # (eid, kind, conn_idx)
    for e in mod_d["q_eids"]: donor_elems.append((int(e), "Q", mod_d["q_conn"][list(mod_d["q_eids"]).index(e)]))
    # faster: rebuild with enumerate
    donor_elems = []
    for ii, e in enumerate(mod_d["q_eids"]): donor_elems.append((int(e), "Q", mod_d["q_conn"][ii]))
    for ii, e in enumerate(mod_d["t_eids"]): donor_elems.append((int(e), "T", mod_d["t_conn"][ii]))
    cents = np.array([xy_donor[c].mean(axis=0) for _, _, c in donor_elems])
    flanks_d = np.array([flank(c) for c in cents])
    tree = cKDTree(cents)
    def host_interp(pt, field_nodal):
        """field_nodal: (nnodes, k) donor nodal values. Returns interpolated vector."""
        f = flank(pt)
        # candidate hosts ordered by centroid distance; pick first containing element on same flank (or any if ligament)
        dists, idxs = tree.query(pt, k=min(12, len(cents)))
        for idx in np.atleast_1d(idxs):
            eid, kind, conn = donor_elems[int(idx)]
            if f != 0 and flanks_d[int(idx)] not in (0, f):
                continue
            coords = xy_donor[conn]
            if kind == "Q":
                # inverse bilinear via Newton
                xi, eta = 0.0, 0.0
                ok = True
                for _ in range(20):
                    N = 0.25*np.array([(1-xi)*(1-eta), (1+xi)*(1-eta), (1+xi)*(1+eta), (1-xi)*(1+eta)])
                    xest = N @ coords
                    r = xest - pt
                    if np.max(np.abs(r)) < 1e-12: break
                    dNdxi = 0.25*np.array([-(1-eta), (1-eta), (1+eta), -(1+eta)])
                    dNdeta = 0.25*np.array([-(1-xi), -(1+xi), (1+xi), (1-xi)])
                    Jm = np.array([[dNdxi @ coords[:, 0], dNdeta @ coords[:, 0]],
                                   [dNdxi @ coords[:, 1], dNdeta @ coords[:, 1]]])
                    try:
                        step = np.linalg.solve(Jm, r)
                    except np.linalg.LinAlgError:
                        ok = False; break
                    xi -= step[0]; eta -= step[1]
                    if abs(xi) > 1.5 or abs(eta) > 1.5: ok = False; break
                if ok and abs(xi) <= 1.0001 and abs(eta) <= 1.0001:
                    N = 0.25*np.array([(1-xi)*(1-eta), (1+xi)*(1-eta), (1+xi)*(1+eta), (1-xi)*(1+eta)])
                    return N @ field_nodal[conn], eid, kind
            else:
                # barycentric
                (x1, y1), (x2, y2), (x3, y3) = coords
                det = (y2-y3)*(x1-x3) + (x3-x2)*(y1-y3)
                if abs(det) < 1e-300: continue
                l1 = ((y2-y3)*(pt[0]-x3) + (x3-x2)*(pt[1]-y3)) / det
                l2 = ((y3-y1)*(pt[0]-x3) + (x1-x3)*(pt[1]-y3)) / det
                l3 = 1 - l1 - l2
                if min(l1, l2, l3) >= -1e-9:
                    return np.array([l1, l2, l3]) @ field_nodal[conn], eid, kind
        # fallback: nearest centroid element, nearest-GP style nodal nearest (documented)
        idx = int(np.atleast_1d(idxs)[0]); eid, kind, conn = donor_elems[idx]
        # nearest donor node of host element
        dd = np.sum((coords_of(conn, xy_donor) - pt)**2, axis=1)
        j = int(np.argmin(dd))
        return field_nodal[conn[j]].copy(), eid, kind
    def coords_of(conn, xy): return xy[conn]
    # nodal transfer (receiver nodes excluding RP handled by BC prescription later)
    nn_r = len(nids_r)
    u_r = np.zeros((nn_r, 2)); d_r = np.zeros(nn_r)
    field = np.column_stack([u_donor, d_donor])
    xy_r = mod_r["xy"]
    n_host_fallback = 0
    for ni in range(nn_r):
        nid = int(nids_r[ni])
        if nid == 999999:
            u_r[ni] = [0.0, 0.05]; d_r[ni] = 0.0; continue
        vals, eid, kind = host_interp(xy_r[ni], field)
        u_r[ni] = vals[:2]; d_r[ni] = min(1.0, max(0.0, float(vals[2])))
    ev["transfer_nodal"] = {"receiver_nodes": int(nn_r), "max_d_transferred": float(d_r.max())}
    # --- HOST_NEAREST_GP history transfer (H1) ---
    qgp_d, tgp_d = gp_coords(mod_d)
    # donor GP flat arrays aligned: quads (nq,4) then tris (nt,)
    donor_gp_xy = []; donor_h_flat = []; donor_gp_owner = []
    for ii, e in enumerate(mod_d["q_eids"]):
        for gi in range(4):
            donor_gp_xy.append(qgp_d[ii, gi]); donor_h_flat.append(hq1_donor[ii, gi]); donor_gp_owner.append((int(e), "Q", gi))
    for ii, e in enumerate(mod_d["t_eids"]):
        donor_gp_xy.append(tgp_d[ii, 0]); donor_h_flat.append(ht1_donor[ii]); donor_gp_owner.append((int(e), "T", 0))
    donor_gp_xy = np.array(donor_gp_xy); donor_h_flat = np.array(donor_h_flat)
    donor_flank_gp = np.array([flank(p) for p in donor_gp_xy])
    tree_gp = cKDTree(donor_gp_xy)
    qgp_r, tgp_r = gp_coords(mod_r)
    hq_r = np.zeros_like(qgp_r[:, :, 0]); ht_r = np.zeros(len(mod_r["t_eids"]))
    # quad GPs
    for ii in range(len(mod_r["q_eids"])):
        for gi in range(4):
            pt = qgp_r[ii, gi]; f = flank(pt)
            dists, idxs = tree_gp.query(pt, k=min(16, len(donor_gp_xy)))
            chosen = None
            for j in np.atleast_1d(idxs):
                if f == 0 or donor_flank_gp[int(j)] in (0, f):
                    chosen = int(j); break
            if chosen is None: chosen = int(np.atleast_1d(idxs)[0])
            hq_r[ii, gi] = max(0.0, float(donor_h_flat[chosen]))
    for ii in range(len(mod_r["t_eids"])):
        pt = tgp_r[ii, 0]; f = flank(pt)
        dists, idxs = tree_gp.query(pt, k=min(16, len(donor_gp_xy)))
        chosen = None
        for j in np.atleast_1d(idxs):
            if f == 0 or donor_flank_gp[int(j)] in (0, f):
                chosen = int(j); break
        if chosen is None: chosen = int(np.atleast_1d(idxs)[0])
        ht_r[ii] = max(0.0, float(donor_h_flat[chosen]))
    ev["transfer_history"] = {"receiver_gp": int(4*len(mod_r["q_eids"])+len(mod_r["t_eids"])),
                              "hq_max": float(hq_r.max()) if hq_r.size else 0.0,
                              "ht_max": float(ht_r.max()) if ht_r.size else 0.0,
                              "operator": "HOST_NEAREST_GP seam-guarded (Case3 slit guard; qualified-principle reimplementation, Mode1 engine is 1x1-specific)"}
    # --- receiver BCs from receiver deck sets (Case3 sets expected) ---
    lb_r = d_r.copy()
    # irreversibility vs donor cannot compare pointwise across meshes; lb := transferred d (floor)
    fixedset = set()
    for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in nsets_r.get(s, []):
            if int(n) in ix_r: fixedset.update((2*ix_r[int(n)], 2*ix_r[int(n)]+1))
    free = np.array([k for k in range(2*nn_r) if k not in fixedset], dtype=np.int64)
    nf = len(free); pidx = pidx_r; npd = len(pidx)
    upper_p = np.ones(npd); lower_p = lb_r[pidx].copy()
    fixed_p = np.abs(upper_p - lower_p) <= 1e-14
    uh_idx = [ix_r[int(n)] for n in nsets_r.get("N_UPPER_HOLE", []) if int(n) in ix_r]
    lam_r = np.zeros(nn_r)
    ev["receiver_bc"] = {"sets_found": sorted(nsets_r.keys()), "free_dofs": int(nf), "phase_dofs": int(npd)}
    if not uh_idx:
        ev["status"] = "FAIL_RECEIVER_BC_SETS"
        json.dump(ev, open(OUT_JSON, "w"), indent=1); print(json.dumps(ev)[:800]); return 2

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
    # initial transferred diagnostics
    F, J, Ru, Rdlam, phi = assemble(u_r, d_r, lam_r)
    ev["initial_transferred"] = dict(cls(F, Ru, Rdlam, phi), rf2=rf2c(Ru),
                                     rf2_err_T1_pct=100.0*(rf2c(Ru)-REF_RF2_T1)/REF_RF2_T1,
                                     rf2_err_orig_pct=100.0*(rf2c(Ru)-REF_RF2_ORIG)/REF_RF2_ORIG)
    u_cur, d_cur, lam_cur = u_r.copy(), d_r.copy(), lam_r.copy()
    sweeps = [{"stage": "initial_transferred", **ev["initial_transferred"]}]
    status = "SWEEP_LIMIT"
    for sweep in range(1, SWEEP_MAX + 1):
        budget(f"sweep{sweep}")
        # fixed-damage mech restore from current J
        Kuu = J[:nf, :nf].tocsc()
        du = spla.spsolve(Kuu, -Ru[free]); counters["solves"] += 1
        if not np.all(np.isfinite(du)):
            status = "FAIL_MECH_NONFINITE"; break
        u_cur = u_cur.copy(); u_cur.ravel()[free] = u_cur.ravel()[free] + du
        F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(nn_r))
        Rd_raw = Rdlam.copy()
        g_anchor = Rd_raw.copy(); d_anchor = d_cur[pidx].copy()
        Kdd = J[nf:nf+npd, nf:nf+npd].tocsc()
        cnt_ref = {"solves": 0, "ls": 0}
        remaining = PHASE_IT_MAX - counters["phase_iters"]
        if remaining <= 0:
            status = "FAIL_PHASE_BUDGET"; break
        d_opt, info = direct_active_set_qp(Kdd, g_anchor, d_anchor, lower_p, upper_p, fixed_p,
                                           min(80, remaining), cnt_ref)
        counters["phase_iters"] += info["iterations"]
        counters["solves"] += cnt_ref["solves"]; counters["ls"] += cnt_ref["ls"]
        d_candidate = d_cur.copy(); d_candidate[pidx] = d_opt
        if float(np.min(d_candidate[pidx] - d_r[pidx])) < -1e-12:
            status = "FAIL_IRREVERSIBILITY"; break
        d_cur = d_candidate
        # fresh assembly -> mech restore -> fresh raw Rd -> KKT lam -> verify assembly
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
            status = "T2_RECOVERY_PASS_REVISED_TARGETS"; break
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
    }
    ev["rf2_err_T1_pct"] = 100.0*(rf2_fin-REF_RF2_T1)/REF_RF2_T1
    ev["rf2_err_ORIG_pct"] = 100.0*(rf2_fin-REF_RF2_ORIG)/REF_RF2_ORIG
    ev["sweeps"] = sweeps
    # accepted H1 on receiver: max(H_transferred, psi+(u_term)) pointwise GP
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
    ev["energy_terminal"] = energy(mod_r, u_cur, d_cur)
    ev["energy_transferred_initial"] = energy(mod_r, u_r, d_r)
    ev["counters"] = dict(counters)
    ev["elapsed_s"] = float(time.monotonic() - START)
    np.savez_compressed(OUT_NPZ, u=u_cur, d=d_cur, lam=lam_cur, lb=lb_r, hq=hq_r, ht=ht_r, hq1=hq1_r, ht1=ht1_r,
                        all_nids=np.asarray(nids_r), q_eids=np.asarray(mod_r["q_eids"]), t_eids=np.asarray(mod_r["t_eids"]))
    ev["state_npz"] = "results/validation/case3_t2_terminal_state.npz"
    ev["state_npz_sha256"] = sha_file(OUT_NPZ)
    ev["state_npz_bytes"] = int(os.path.getsize(OUT_NPZ))
    with open(OUT_JSON, "w") as fh: json.dump(ev, fh, indent=1)
    print(json.dumps({"status": status, "classification": ev["classification"], "terminal": term,
                      "rf2_err_T1_pct": ev["rf2_err_T1_pct"], "counters": counters,
                      "elapsed_s": ev["elapsed_s"]}, indent=1)[:2500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
