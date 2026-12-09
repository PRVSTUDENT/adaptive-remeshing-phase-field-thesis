# -*- coding: utf-8 -*-
"""
Prepare Isolated Package 312 R5 Candidate Decks Using REV312-R4-G01 Genuine
Incremental-Displacement Initialization (f42_mixed_uel_v3_r2_incr_u.for):
  1. PK_C3_CTRL_A_SAME_MESH_INCR_U.inp   (C3-CONTROL-A: N1 same-mesh identity)
  2. PK_C3_STAGE_N2_LVL1_INCR_U.inp       (Progressive 1-level conformal N2: max_levels=1, h_perp ~0.316 mm)
  3. PK_C3_STAGE_N2_LVL2_INCR_U.inp       (Existing 2-level conformal N2: max_levels=2, h_perp ~0.160 mm)

All 3 preserve frozen N1 donor hashes, frozen shared GP transfer (6B421EB1...),
frozen Package 304 UEL (DF936C9F... remains untouched in 304_...), unchanged
material constants (E=210, nu=0.30, Gc=0.00228, l0=0.285, k_res=1e-7),
exact 8-field ROTATION controls, and RIKS strictly as Step-2-Advance (last step).
Zero PBS submissions are executed here.
"""

from __future__ import division, print_function

import json
import os
import shutil
import sys
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

PKG312_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc")
PKG312_SRC = os.path.join(PKG312_DIR, "src")
if PKG312_SRC not in sys.path:
    sys.path.insert(0, PKG312_SRC)

import state_transfer_and_deck as std  # noqa: E402
import hpc_controller as ctrl  # noqa: E402

sl = std.sl
sn = std.sn
n3 = std.n3

PROPS_MAT = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
DONOR_INP = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n1_imfd026_r1", "PK_C3_STAGE_N1_C0_CONSTR.inp")
DONOR_NPZ = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n1_imfd026_r1", "PK_C3_STAGE_N1_C0_CONSTR_terminal_donor_state.npz")
N2_LVL2_NPZ = os.path.join(PKG312_DIR, "n2_package", "PK_C3_STAGE_N2_C1_CONSTR_transferred_state.npz")
N2_LVL2_INP = os.path.join(PKG312_DIR, "n2_package", "PK_C3_STAGE_N2_C1_CONSTR.inp")
CAND_ROOT = os.path.join(PKG312_DIR, "n2_r5_incr_u_candidates")
UEL_INCR_SRC = os.path.join(PKG312_SRC, "f42_mixed_uel_v3_r2_incr_u.for")


def _validate_incr_u_inp_strict(inp_path, expected_n_phys, expected_n_u5):
    import re
    max_len = 0
    step_names = []
    saw_u11 = False
    saw_u13 = False
    saw_u5 = False
    has_u11_elems = False
    has_u13_elems = False
    nodes = {}
    u5 = {}
    u11_13 = {}
    init_sol = {}
    init_sol_lines = {}
    mode = None
    cur_eid = None
    cur_expected_len = 34
    with open(inp_path, "r", encoding="utf-8") as fh:
        for ln in fh:
            s = ln.rstrip("\r\n")
            max_len = max(max_len, len(s))
            st = s.strip()
            if not st or st.startswith("**"):
                continue
            su = st.upper()
            if su.startswith("*USER ELEMENT") and "TYPE=U11" in su:
                saw_u11 = ("PROPERTIES=8" in su and "VARIABLES=34" in su)
            elif su.startswith("*USER ELEMENT") and "TYPE=U13" in su:
                saw_u13 = ("PROPERTIES=8" in su and "VARIABLES=34" in su)
            elif su.startswith("*USER ELEMENT") and "TYPE=U5" in su:
                saw_u5 = ("PROPERTIES=14" in su and "VARIABLES=34" in su)
            elif su.startswith("*STEP"):
                m = re.search(r"NAME\s*=\s*([^,\s]+)", st, re.I)
                step_names.append(m.group(1) if m else "")
            if su.startswith("*"):
                mode = None
                cur_eid = None
                if su.startswith("*NODE") and not any(su.startswith(k) for k in ("*NODE OUTPUT", "*NODE PRINT", "*NODE FILE")):
                    mode = "NODE"
                elif su.startswith("*ELEMENT") and "TYPE=U11" in su:
                    mode = "U11"
                    has_u11_elems = True
                elif su.startswith("*ELEMENT") and "TYPE=U13" in su:
                    mode = "U13"
                    has_u13_elems = True
                elif su.startswith("*ELEMENT") and "TYPE=U5" in su:
                    mode = "U5"
                elif su.startswith("*INITIAL CONDITIONS") and "TYPE=SOLUTION" in su:
                    mode = "INIT_SOL"
                continue
            parts = [p.strip() for p in st.split(",") if p.strip()]
            if mode == "NODE":
                nid_i = int(parts[0])
                if nid_i in nodes:
                    raise ValueError("Duplicate *NODE ID %d in %s" % (nid_i, inp_path))
                nodes[nid_i] = (float(parts[1]), float(parts[2]))
            elif mode in ("U11", "U13"):
                eid_i = int(parts[0])
                if eid_i in u11_13:
                    raise ValueError("Duplicate physical element ID %d in %s" % (eid_i, inp_path))
                u11_13[eid_i] = [int(p) for p in parts[1:]]
            elif mode == "U5":
                u5_i = int(parts[0])
                if u5_i in u5:
                    raise ValueError("Duplicate U5 element ID %d in %s" % (u5_i, inp_path))
                u5[u5_i] = int(parts[1])
            elif mode == "INIT_SOL":
                if cur_eid is None or len(init_sol[cur_eid]) >= cur_expected_len:
                    cur_eid = int(parts[0])
                    if cur_eid in init_sol:
                        raise ValueError("Duplicate *INITIAL CONDITIONS element ID %d in %s" % (cur_eid, inp_path))
                    cur_expected_len = 34
                    init_sol[cur_eid] = [float(p) for p in parts[1:]]
                    init_sol_lines[cur_eid] = 1
                else:
                    init_sol[cur_eid].extend(float(p) for p in parts)
                    init_sol_lines[cur_eid] += 1

    if max_len > 256:
        raise ValueError("Line length > 256 in %s: %d" % (inp_path, max_len))
    if (has_u11_elems and not saw_u11) or (has_u13_elems and not saw_u13) or not saw_u5:
        raise ValueError(
            "Missing uniform VARIABLES=34 INCR_U *USER ELEMENT headers in %s (u11=%s/%s, u13=%s/%s, u5=%s)"
            % (inp_path, has_u11_elems, saw_u11, has_u13_elems, saw_u13, saw_u5)
        )
    expected_init_ids = set(u11_13.keys()) | set(u5.keys())
    if set(init_sol.keys()) != expected_init_ids:
        raise ValueError("Exact *INITIAL CONDITIONS membership mismatch in %s (%d != %d)" % (inp_path, len(init_sol), len(expected_init_ids)))
    if step_names != ["Step-1-Hold", "Step-2-Advance"]:
        raise ValueError("Unexpected steps in %s: %s" % (inp_path, step_names))
    if len(u11_13) != expected_n_phys or len(u5) != expected_n_u5:
        raise ValueError("Topology count mismatch: phys=%d!=%d u5=%d!=%d" % (len(u11_13), expected_n_phys, len(u5), expected_n_u5))
    max_dx, max_dy = 0.0, 0.0
    u5_by_nid = {nid: u5_eid for u5_eid, nid in u5.items()}
    for eid in u11_13:
        if len(init_sol.get(eid, [])) != 34 or init_sol_lines.get(eid) != 5:
            raise ValueError("Elem %d expected 34 SVARS across 5 lines, got %d (%s lines)" % (eid, len(init_sol.get(eid, [])), init_sol_lines.get(eid)))
    for u5_eid, nid in u5.items():
        sv = init_sol.get(u5_eid, [])
        if len(sv) != 34 or init_sol_lines.get(u5_eid) != 5:
            raise ValueError("U5 %d expected 34 SVARS across 5 lines, got %d (%s lines)" % (u5_eid, len(sv), init_sol_lines.get(u5_eid)))
        dx, dy = abs(sv[4] - nodes[nid][0]), abs(sv[5] - nodes[nid][1])
        max_dx, max_dy = max(max_dx, dx), max(max_dy, dy)
        if dx > 1.0e-12 or dy > 1.0e-12:
            raise ValueError("U5 %d coord error dx=%.3e dy=%.3e > 1e-12" % (u5_eid, dx, dy))
    # REV312-R5-G02: exact parity between element-local SVARS(31..34) and U5 SVARS(7) D_BASE_0
    max_elem_vs_u5_dbase = 0.0
    for eid, conn in u11_13.items():
        sv_e = init_sol[eid]
        for loc_i, nid in enumerate(conn):
            u5_eid = u5_by_nid[nid]
            d_elem = sv_e[30 + loc_i]
            d_u5 = init_sol[u5_eid][6]
            diff = abs(d_elem - d_u5)
            if diff > max_elem_vs_u5_dbase:
                max_elem_vs_u5_dbase = diff
            if diff > 1.0e-15:
                raise ValueError(
                    "REV312-R5-G02 mismatch elem %d node %d: SVARS(%d)=%.15e != U5 SVARS(7)=%.15e"
                    % (eid, nid, 31 + loc_i, d_elem, d_u5)
                )
    return {
        "inp_sha256": std.compute_sha256(inp_path),
        "max_line_len": max_len,
        "step_names": step_names,
        "uniform_nsvars": 34,
        "expected_n_phys": int(expected_n_phys),
        "expected_n_u5": int(expected_n_u5),
        "u5_coord_check": {"u5_coord_precision_valid": True, "n_u5_checked": len(u5), "max_dx_mm": max_dx, "max_dy_mm": max_dy},
        "g02_elem_vs_u5_dbase_max_diff": float(max_elem_vs_u5_dbase),
    }


def _save_state_npz(npz_path, nodes, phase_nids, u_by_nid, d_by_nid, lb_by_nid, lam_by_nid, h_gp, donor, d_base_by_nid=None):
    all_nids = sorted(nodes.keys())
    p_nids = sorted(phase_nids)
    gp_keys = sorted(h_gp.keys())
    d_base_src = d_base_by_nid if d_base_by_nid is not None else d_by_nid
    np.savez(
        npz_path,
        all_nids=np.array(all_nids, dtype=np.int64),
        phase_nids=np.array(p_nids, dtype=np.int64),
        u_mapped=np.array([u_by_nid[n] for n in all_nids], dtype=np.float64),
        d_mapped=np.array([d_by_nid[n] for n in p_nids], dtype=np.float64),
        d_base=np.array([d_base_src[n] for n in p_nids], dtype=np.float64),
        lb_mapped=np.array([lb_by_nid[n] for n in p_nids], dtype=np.float64),
        lam_init=np.array([lam_by_nid.get(n, 0.0) for n in p_nids], dtype=np.float64),
        lam_base=np.array([lam_by_nid.get(n, 0.0) for n in p_nids], dtype=np.float64),
        gp_eids=np.array([k[0] for k in gp_keys], dtype=np.int64),
        gp_kpts=np.array([k[1] for k in gp_keys], dtype=np.int64),
        h_mapped=np.array([h_gp[k] for k in gp_keys], dtype=np.float64),
        donor_u2_mm=np.array(donor["terminal_u2_mm"], dtype=np.float64),
        donor_rf2_kN=np.array(donor["terminal_rf2_kN"], dtype=np.float64),
    )


def build_all_candidates():
    os.makedirs(CAND_ROOT, exist_ok=True)
    uel_dst = os.path.join(CAND_ROOT, "f42_mixed_uel_v3_r2_incr_u.for")
    shutil.copy2(UEL_INCR_SRC, uel_dst)
    uel_sha = std.compute_sha256(uel_dst)

    donor = std.load_verified_donor_state(
        DONOR_INP,
        DONOR_NPZ,
        expected_npz_sha256=std.EXPECTED_N1_NPZ_SHA256,
        expected_inp_sha256=std.EXPECTED_N1_INP_SHA256,
    )
    dm = donor["mesh"]
    d_phase_nids = sorted(set(n for c in list(dm["quads"].values()) + list(dm["tris"].values()) for n in c))
    u2_hold = float(donor["terminal_u2_mm"])

    manifest = {"schema": "PKG312_R5_INCR_U_CANDIDATES_V1", "uel_incr_u_sha256": uel_sha, "candidates": {}}

    # 1. C3-CONTROL-A: Same-mesh N1 INCR_U identity deck
    c_a_dir = os.path.join(CAND_ROOT, "c3_control_a_same_mesh")
    os.makedirs(c_a_dir, exist_ok=True)
    c_a_inp = os.path.join(c_a_dir, "PK_C3_CTRL_A_SAME_MESH_INCR_U.inp")
    c_a_npz = os.path.join(c_a_dir, "PK_C3_CTRL_A_SAME_MESH_INCR_U_transferred_state.npz")
    steps_a = std.build_incremental_u_step_lines_validated(delta_u2_mm=0.01, rp_nid=int(dm["nsets"]["N_RP"][0]))
    ub1_d = {n: 1.0 for n in d_phase_nids}
    std.write_case3_incr_u_deck_hp(
        c_a_inp,
        dm["nodes"], dm["quads"], dm["tris"], dm["nsets"], dm["equations"],
        PROPS_MAT, donor["h_gp"], steps_a,
        u_base_by_nid=donor["u_by_nid"], d_base_by_nid=donor["d_by_nid"],
        lb_by_nid=donor["lb_by_nid"], ub_by_nid=ub1_d, lam_base_by_nid=donor["lam_by_nid"],
        hold_u2_mm=u2_hold,
        heading="PK_C3_CTRL_A_SAME_MESH_INCR_U: REV312-R4-G01 IDENTITY CONTROL",
    )
    _save_state_npz(
        c_a_npz, dm["nodes"], d_phase_nids, donor["u_by_nid"], donor["d_by_nid"],
        donor["lb_by_nid"], donor["lam_by_nid"], donor["h_gp"], donor,
        d_base_by_nid=donor["d_by_nid"],
    )
    val_a = _validate_incr_u_inp_strict(c_a_inp, len(dm["quads"]) + len(dm["tris"]), len(d_phase_nids))
    hpc_a = ctrl.write_n2_hpc_bundle(
        c_a_dir,
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_312_case3_ctrl_a_incr_u",
        dc_job_id="M1_MC_C3_CTRL_A_DC",
        solve_job_id="M1_MC_C3_CTRL_A_SOLVE",
        inp_name="PK_C3_CTRL_A_SAME_MESH_INCR_U.inp",
        uel_src_path=UEL_INCR_SRC,
        adapter="mode1-case3-methodc-incr-u-v1",
        hypothesis="Isolated REV312-R4-G01 / R5-G02 uniform-NSVARS=34 incremental-DOF initialization (U_total=U_base+dU, D_total=D_base+dD, LAM_total=LAM_base+dLAM) reproduces N1 same-mesh equilibrium RF2=4.178104169212716 kN at Step-1-Hold (du2=0) and advances cleanly under trailing RIKS Step-2-Advance.",
        dc_job_stem="PK_C3_CTRL_A_SAME_MESH_INCR_U_DC",
        solve_job_stem="PK_C3_CTRL_A_SAME_MESH_INCR_U",
        manifest_filename="M1_MC_C3_CTRL_A_AUTHORIZATION.json",
        historical_cumulative_pbs_submissions=118,
        solve_walltime_hours=2,
        acceptance_text=(
            "INCR_U 2-step same-mesh Control A schedule (Step-1-Hold *STATIC at du2=0.0, physical u2=0.05753526875958086 mm; "
            "trailing Step-2-Advance *STATIC, RIKS du2=+0.01 mm -> physical u2=0.06753526875958085 mm): "
            "Step-1-Hold near-precision same-mesh RF2 identity vs donor 4.178104169212716 kN (formal gate <= 5.0%), "
            "complete physical u/d/lam reconstruction, all frozen residuals (mech/dir/rp<=1e-7, mpc<=1e-12, stat/phi<=1e-6), "
            "exact physical [0,1] bounds, irreversibility <= 1e-7, full LOP2_COMMIT coverage; Advance rejected if Hold fails."
        ),
        dc_purpose="Case 3 C3-CONTROL-A same-mesh INCR_U (2-step, uniform NSVARS=34) datacheck on Compute Cluster 2019",
        solve_purpose="Case 3 C3-CONTROL-A same-mesh INCR_U (Step-1-Hold du2=0 + trailing RIKS Step-2-Advance) bounded solve",
    )
    manifest["candidates"]["C3_CONTROL_A_SAME_MESH"] = {
        "inp_path": c_a_inp, "npz_path": c_a_npz, "npz_sha256": std.compute_sha256(c_a_npz), "validation": val_a,
        "manifest_path": hpc_a["manifest_path"], "manifest_sha256": hpc_a["manifest_sha256"],
        "n_elems": len(dm["quads"]) + len(dm["tris"]), "n_phase_nodes": len(d_phase_nids),
    }

    # 2. N2_LVL1: Progressive 1-level conformal F1852 refinement (max_levels=1) + INCR_U
    l1_dir = os.path.join(CAND_ROOT, "n2_lvl1_progressive")
    os.makedirs(l1_dir, exist_ok=True)
    rem1 = std.generate_f1852_conformal_receiver_mesh(
        dm["nodes"], dm["quads"], dm["tris"],
        donor["d_by_nid"],
        donor_u_by_nid=donor["u_by_nid"],
        donor_lb_by_nid=donor["lb_by_nid"],
        nsets=dm["nsets"],
        equations=dm["equations"],
        l0_mm=0.285, h_bg_mm=2.0, max_levels=1,
    )
    r1_nodes, r1_quads, r1_tris, r1_nsets = rem1["nodes"], rem1["quads"], rem1["tris"], rem1["nsets"]
    r1_eqs = rem1["equations"]
    r1_p_nids = sorted(set(n for c in list(r1_quads.values()) + list(r1_tris.values()) for n in c))
    d_phys_mesh = {"nodes": dm["nodes"], "quads": dm["quads"], "tris": dm["tris"]}
    r1_phys_mesh = {"nodes": r1_nodes, "quads": r1_quads, "tris": r1_tris}
    h1_recv, gp1_stats = std.pkg297_r2.transfer_gp_history(
        d_phys_mesh,
        donor["h_gp"],
        r1_phys_mesh,
        limiter_mode="convex_clamp",
        slit_y=70.0,
        slit_a0=10.0,
        bin_size=0.4,
        return_audit=True,
    )
    if gp1_stats.get("fallback_total_count", 0) != 0 or gp1_stats.get("gp_coverage_pct", 0.0) != 100.0:
        raise RuntimeError("Unexpected GP fallback/coverage in LVL1: %s" % gp1_stats)
    r1_pts = np.array([r1_nodes[n] for n in r1_p_nids], dtype=np.float64)
    d_u1 = {n: donor["u_by_nid"][n][0] for n in d_phase_nids}
    d_u2 = {n: donor["u_by_nid"][n][1] for n in d_phase_nids}
    u1_l1, ok1 = sl._eval_fe_field_at_points(dm["nodes"], dm["quads"], dm["tris"], d_u1, r1_pts)
    u2_l1, ok2 = sl._eval_fe_field_at_points(dm["nodes"], dm["quads"], dm["tris"], d_u2, r1_pts)
    if not (np.all(ok1) and np.all(ok2)):
        raise RuntimeError("LVL1 displacement interpolation incomplete coverage on phase nodes")
    r1_u = {int(n): (float(rem1["u_by_nid"][n][0]), float(rem1["u_by_nid"][n][1])) for n in r1_nodes}
    r1_u[int(r1_nsets["N_RP"][0])] = (0.0, u2_hold)
    l1_inp = os.path.join(l1_dir, "PK_C3_STAGE_N2_LVL1_INCR_U.inp")
    l1_npz = os.path.join(l1_dir, "PK_C3_STAGE_N2_LVL1_INCR_U_transferred_state.npz")
    steps_l1 = std.build_incremental_u_step_lines_validated(delta_u2_mm=0.01, rp_nid=int(r1_nsets["N_RP"][0]))
    ub1_l1 = {n: 1.0 for n in r1_p_nids}
    std.write_case3_incr_u_deck_hp(
        l1_inp, r1_nodes, r1_quads, r1_tris, r1_nsets, r1_eqs, PROPS_MAT, h1_recv, steps_l1,
        u_base_by_nid=r1_u, d_base_by_nid=rem1["lb_by_nid"], lb_by_nid=rem1["lb_by_nid"],
        ub_by_nid=ub1_l1, lam_base_by_nid={n: 0.0 for n in r1_p_nids}, hold_u2_mm=u2_hold,
        heading="PK_C3_STAGE_N2_LVL1_INCR_U: PROGRESSIVE 1-LEVEL F1852 + INCR_U",
    )
    _save_state_npz(
        l1_npz, r1_nodes, r1_p_nids, r1_u, rem1["d_by_nid"], rem1["lb_by_nid"],
        {}, h1_recv, donor, d_base_by_nid=rem1["lb_by_nid"],
    )
    val_l1 = _validate_incr_u_inp_strict(l1_inp, len(r1_quads) + len(r1_tris), len(r1_p_nids))
    l1_mesh_aud = n3.audit_mesh_identity_and_quality_m3(r1_nodes, r1_quads, r1_tris, val_l1["inp_sha256"], l0_mm=0.285)
    gp1_summary = {
        str(k): v
        for k, v in gp1_stats.items()
        if not isinstance(v, (dict, list))
    }
    manifest["candidates"]["N2_LVL1_PROGRESSIVE_INCR_U"] = {
        "inp_path": l1_inp, "npz_path": l1_npz, "npz_sha256": std.compute_sha256(l1_npz),
        "validation": val_l1, "mesh_audit": l1_mesh_aud, "gp_transfer_stats": gp1_summary,
    }

    # 3. N2_LVL2: Existing 2-level conformal N2 mesh & mapped fields wrapped with INCR_U
    l2_dir = os.path.join(CAND_ROOT, "n2_lvl2_existing")
    os.makedirs(l2_dir, exist_ok=True)
    rm2 = sl.parse_case3_mesh_and_sets_from_inp(N2_LVL2_INP)
    z2 = np.load(N2_LVL2_NPZ)
    r2_all = [int(x) for x in z2["all_nids"]]
    r2_p = [int(x) for x in z2["phase_nids"]]
    r2_u = {r2_all[i]: (float(z2["u_mapped"][i, 0]), float(z2["u_mapped"][i, 1])) for i in range(len(r2_all))}
    r2_d = {r2_p[i]: float(z2["d_mapped"][i]) for i in range(len(r2_p))}
    r2_lb = {r2_p[i]: float(z2["lb_mapped"][i]) for i in range(len(r2_p))}
    r2_h = {(int(z2["gp_eids"][i]), int(z2["gp_kpts"][i])): float(z2["h_mapped"][i]) for i in range(len(z2["gp_eids"]))}
    l2_inp = os.path.join(l2_dir, "PK_C3_STAGE_N2_LVL2_INCR_U.inp")
    l2_npz = os.path.join(l2_dir, "PK_C3_STAGE_N2_LVL2_INCR_U_transferred_state.npz")
    steps_l2 = std.build_incremental_u_step_lines_validated(delta_u2_mm=0.01, rp_nid=int(rm2["nsets"]["N_RP"][0]))
    ub1_l2 = {n: 1.0 for n in r2_p}
    std.write_case3_incr_u_deck_hp(
        l2_inp, rm2["nodes"], rm2["quads"], rm2["tris"], rm2["nsets"], rm2["equations"], PROPS_MAT, r2_h, steps_l2,
        u_base_by_nid=r2_u, d_base_by_nid=r2_lb, lb_by_nid=r2_lb,
        ub_by_nid=ub1_l2, lam_base_by_nid={n: 0.0 for n in r2_p}, hold_u2_mm=u2_hold,
        heading="PK_C3_STAGE_N2_LVL2_INCR_U: EXISTING 6360-ELEM F1852 + INCR_U",
    )
    _save_state_npz(
        l2_npz, rm2["nodes"], r2_p, r2_u, r2_d, r2_lb,
        {n: 0.0 for n in r2_p}, r2_h, donor, d_base_by_nid=r2_lb,
    )
    val_l2 = _validate_incr_u_inp_strict(l2_inp, len(rm2["quads"]) + len(rm2["tris"]), len(r2_p))
    hpc_l2 = ctrl.write_n2_hpc_bundle(
        l2_dir,
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_lvl2_incr_u",
        dc_job_id="M1_MC_C3_N2_INCR_DC",
        solve_job_id="M1_MC_C3_N2_INCR_SOLVE",
        inp_name="PK_C3_STAGE_N2_LVL2_INCR_U.inp",
        uel_src_path=UEL_INCR_SRC,
        adapter="mode1-case3-methodc-incr-u-v1",
        hypothesis="Isolated REV312-R4-G01 / R5-G02 genuine INCR_U mapped mechanical state on N2 6360-elem conformal mesh eliminates U=0 unloading/reloading crash and diagnoses coupled Hold RF2=3.6750 kN (-12.04% vs coarse N1, diagnostic if |dRF2|>5%).",
        dc_job_stem="PK_C3_STAGE_N2_LVL2_INCR_U_DC",
        solve_job_stem="PK_C3_STAGE_N2_LVL2_INCR_U",
        manifest_filename="M1_MC_C3_N2_INCR_U_AUTHORIZATION.json",
        historical_cumulative_pbs_submissions=118,
        solve_walltime_hours=8,
        acceptance_text=(
            "INCR_U 2-step N2_LVL2 conformal diagnostic schedule (Step-1-Hold *STATIC at du2=0.0, physical u2=0.05753526875958086 mm; "
            "trailing Step-2-Advance *STATIC, RIKS du2=+0.01 mm -> physical u2=0.06753526875958085 mm): "
            "Unchanged formal production continuity gate |Delta RF2| <= 5.0% vs N1 (4.178104169212716 kN) preserved; "
            "predicted coarse-N1-to-refined-N2 jump (-12.04%, 3.6750 kN) classified as DIAGNOSTIC_ONLY if |Delta RF2| > 5.0%, "
            "all frozen residuals, physical bounds, irreversibility, and LOP2_COMMIT coverage enforced."
        ),
        dc_purpose="Case 3 N2_LVL2 conformal INCR_U (2-step, uniform NSVARS=34) datacheck on Compute Cluster 2019",
        solve_purpose="Case 3 N2_LVL2 conformal INCR_U (Step-1-Hold du2=0 + trailing RIKS Step-2-Advance) bounded diagnostic solve",
    )
    manifest["candidates"]["N2_LVL2_EXISTING_INCR_U"] = {
        "inp_path": l2_inp, "npz_path": l2_npz, "npz_sha256": std.compute_sha256(l2_npz), "validation": val_l2,
        "manifest_path": hpc_l2["manifest_path"], "manifest_sha256": hpc_l2["manifest_sha256"],
        "n_elems": len(rm2["quads"]) + len(rm2["tris"]), "n_phase_nodes": len(r2_p),
    }

    man_p = os.path.join(CAND_ROOT, "CANDIDATES_MANIFEST.json")
    with open(man_p, "w", encoding="utf-8", newline="\n") as mf:
        json.dump(manifest, mf, indent=2)
    print("CANDIDATES_READY:", man_p)
    for k, v in manifest["candidates"].items():
        print(" ", k, "inp_sha=", v["validation"]["inp_sha256"])
    return manifest


if __name__ == "__main__":
    build_all_candidates()
