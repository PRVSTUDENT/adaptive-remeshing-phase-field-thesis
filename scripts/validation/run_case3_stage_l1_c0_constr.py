# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_stage_l1_c0_constr.py
==================================================
Stage L1: First Full-Geometry Constrained Case 3 Coarse Donor (PK_C3_STAGE_L1_C0_CONSTR)
  - Uses qualified Package 304 (f42_mixed_uel_v3_r2.for, DF936C9F...) UNCHANGED;
  - Uses exact original Case 3 4,671-element coarse mesh (4,542 Q4 + 129 T3, 4,812 phase nodes + RP 999999);
  - Starts from exact benchmark admissible initial state (d_0 = 0, H_0 = 0, lb_0 = 0, ub = 1, lam_0 = 0);
  - Validates the ACTUAL serialized .inp file on disk before consuming the 1 authorized datacheck;
  - Runs 1 local datacheck + 1 sequential 1-CPU local solve (automatic_retry=false, 0 HPC, 0 SSH);
  - Audits EVERY accepted increment chronologically at 16-digit double precision (.fil + snapshots)
    for full-geometry constraint-aware mechanical equilibrium (9,560 free DOFs + 48 Dirichlet + RP coupling),
    phase KKT stationarity, projection residual, raw [0, 1] admissibility, irreversibility,
    K0-BOUND-SEMANTICS-01 bound adjustments, chronological energy/work, and K2 reference comparison.
"""

from __future__ import division, print_function

import csv
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time

import numpy as np

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG305_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "305_method_c_case3_stage_l_full_scale")
ORIG_C0_INP = r"D:\mc3_local\full_run\PK_METHOD_C_CASE3_COARSE_JOB1.inp"
RUN_DIR = r"D:\mc3_local\stage_l\l1_c0_constr"
EVID_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_l_package305", "l1_c0_constr")
OUT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_l1_c0_constr.json")
OUT_STATE_NPZ = os.path.join(RUN_DIR, "PK_C3_STAGE_L1_C0_CONSTR_terminal_donor_state.npz")
OUT_K2_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_k2_c0_donor_reproduction.json")
K2_CHRON_CSV = os.path.join(
    REPO_ROOT, "results", "validation", "evidence_stage_k_package304", "k2_c0_auth_u3",
    "PK_C3_STAGE_K2_C0_AUTH_U3_chronological_rf_u2.csv",
)

ABAQUS_CMD = r"C:\SIMULIA\Commands\abaqus.bat"
IFORT_VARS = r"C:\Program Files (x86)\Intel\oneAPI\setvars.bat"


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sl = _load("run_l1_pkg305", os.path.join(PKG305_DIR, "stage_l_full_scale.py"))
v3r2 = sl.v3r2


def run_abaqus_local(work_dir, abq_args, stdout_log_path=None):
    return sl.run_abaqus_local_verified(work_dir, abq_args, stdout_log_path=stdout_log_path)


def parse_abq_dat_metrics(dat_path):
    """Extract solver equation counts, memory estimates, and CPU/wall times from Abaqus .dat/.msg."""
    info = {
        "total_variables_in_model": None,
        "floating_point_ops_per_iter": None,
        "abq_cpu_s": None,
        "abq_wall_s": None,
        "memory_mb_est": None,
    }
    if not os.path.isfile(dat_path):
        return info
    txt = open(dat_path, "r", encoding="utf-8", errors="replace").read()
    m_var = re.search(r"TOTAL NUMBER OF VARIABLES IN THE MODEL\s+(\d+)", txt)
    if m_var:
        info["total_variables_in_model"] = int(m_var.group(1))
    m_cpu = re.search(r"TOTAL CPU TIME \(SEC\)\s*=\s*([0-9.eE+-]+)", txt)
    if m_cpu:
        info["abq_cpu_s"] = float(m_cpu.group(1))
    m_wall = re.search(r"WALLCLOCK TIME \(SEC\)\s*=\s*([0-9.eE+-]+)", txt)
    if m_wall:
        info["abq_wall_s"] = float(m_wall.group(1))
    m_mem = re.search(r"MEMORY TO MINIMIZE I/O\s+([0-9.]+)\s*(Mbytes|Gbytes)", txt, re.I)
    if m_mem:
        val = float(m_mem.group(1))
        info["memory_mb_est"] = val * 1024.0 if m_mem.group(2).lower().startswith("g") else val
    return info


def parse_msg_solver_stats(msg_path):
    """Extract actual solver memory, equation counts, and iteration counts from Abaqus .msg."""
    info = {"msg_equations": None, "msg_memory_mb": None, "msg_total_iters": 0}
    if not os.path.isfile(msg_path):
        return info
    txt = open(msg_path, "r", encoding="utf-8", errors="replace").read()
    m_eq = re.search(r"NUMBER OF EQUATIONS\s+(\d+)", txt)
    if m_eq:
        info["msg_equations"] = int(m_eq.group(1))
    m_mem = re.search(r"MEMORY ALLOCATED FOR THE SOLVER\s+([0-9.]+)\s*(Mbytes|Gbytes)", txt, re.I)
    if m_mem:
        val = float(m_mem.group(1))
        info["msg_memory_mb"] = val * 1024.0 if m_mem.group(2).lower().startswith("g") else val
    info["msg_total_iters"] = len(re.findall(r"EQUILIBRIUM ITERATION\s+\d+", txt))
    return info


def extract_crack_tip(d_by_nid, nodes, thresh=0.5, notch_x=10.0, notch_y=70.0):
    damaged = [(nodes[n][0], nodes[n][1], d_by_nid[n], n) for n in d_by_nid if d_by_nid[n] >= thresh]
    if not damaged:
        return {"max_d_above_thresh": False, "count_nodes_ge_thresh": 0, "tip_x_mm": notch_x, "tip_y_mm": notch_y, "extension_x_mm": 0.0}
    farthest = max(damaged, key=lambda t: t[0])
    return {
        "max_d_above_thresh": True,
        "count_nodes_ge_thresh": len(damaged),
        "tip_x_mm": float(farthest[0]),
        "tip_y_mm": float(farthest[1]),
        "tip_node_id": int(farthest[3]),
        "tip_d": float(farthest[2]),
        "extension_x_mm": float(farthest[0] - notch_x),
    }


def main():
    audit_only = "--audit-only" in sys.argv[1:]
    crit_all = json.load(open(sl.CRITERIA_PATH, "r", encoding="utf-8"))
    crit = crit_all["L1_constrained_coarse_donor"]
    acc = crit["acceptance"]
    job = crit["job_name"]

    assert sl.compute_sha256(sl.UEL_V3_R2_PATH) == sl.EXPECTED_UEL_V3_R2_SHA256, "Package 304 UEL hash mismatch!"

    mesh = sl.parse_case3_mesh_and_sets_from_inp(ORIG_C0_INP)
    nodes, quads, tris, nsets, equations = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"], mesh["equations"]
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    props_mat = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
    h_zero = {(e, g): 0.0 for e in quads for g in range(1, 5)}
    h_zero.update({(e, 1): 0.0 for e in tris})
    lb0 = {n: 0.0 for n in phase_nids}
    ub1 = {n: 1.0 for n in phase_nids}

    os.makedirs(RUN_DIR, exist_ok=True)
    dc_dir = os.path.join(RUN_DIR, "dc")
    os.makedirs(dc_dir, exist_ok=True)
    inp_p = os.path.join(RUN_DIR, job + ".inp")
    dc_dat_p = os.path.join(dc_dir, job + "_DC.dat")

    step_lines = [
        "** ----------------------------------------------------------",
        "** STEP 1: Pre-critical constrained STATIC to u2 = 0.0500 mm",
        "** ----------------------------------------------------------",
        "*STEP, NAME=Step-1, NLGEOM=NO, INC=100, UNSYMM=YES",
        "*STATIC",
        "0.05, 1.0, 1.0E-06, 0.05",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT",
        "1.0E-08, 1.0E-08",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION",
        "1.0E-08, 1.0E-08",
        "*BOUNDARY",
        "N_LOWER_HOLE, 1, 2, 0.0",
        "N_UPPER_HOLE, 1, 1, 0.0",
        "N_RP, 1, 1, 0.0",
        "N_RP, 2, 2, 0.0500000000",
        "*FILE FORMAT, ASCII",
        "*NODE FILE, FREQUENCY=1",
        "U, RF",
        "*OUTPUT, FIELD, FREQUENCY=1",
        "*NODE OUTPUT",
        "U, UR, RF, RM",
        "*ELEMENT OUTPUT, ELSET=umatelem",
        "S, MISESERI, MISESAVG, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP",
        "U1, U2, RF1, RF2",
        "*END STEP",
        "** ----------------------------------------------------------",
        "** STEP 2: Continuous constrained RIKS past peak to u2 = 0.0575 mm",
        "** ----------------------------------------------------------",
        "*STEP, NAME=Step-2, NLGEOM=NO, INC=250, UNSYMM=YES",
        "*STATIC, RIKS",
        "0.04, 1.0, 1.0E-07, 0.04, 1.0, 999999, 2, 0.0575000000",
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
        "8, 12",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT",
        "1.0E-08, 1.0E-08",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION",
        "1.0E-08, 1.0E-08",
        "*BOUNDARY",
        "N_LOWER_HOLE, 1, 2, 0.0",
        "N_UPPER_HOLE, 1, 1, 0.0",
        "N_RP, 1, 1, 0.0",
        "N_RP, 2, 2, 0.0650000000",
        "*NODE FILE, FREQUENCY=1",
        "U, RF",
        "*OUTPUT, FIELD, FREQUENCY=1",
        "*NODE OUTPUT",
        "U, UR, RF, RM",
        "*ELEMENT OUTPUT, ELSET=umatelem",
        "S, MISESERI, MISESAVG, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP",
        "U1, U2, RF1, RF2",
        "*END STEP",
    ]

    dc_wall_s = 0.0
    solve_wall_s = 0.0
    dc_rc = 0
    solve_rc = 0
    val_meta = None

    if not audit_only:
        print("[L1] Writing serialized deck:", inp_p, flush=True)
        sl.write_case3_full_scale_v3_r2_deck(
            inp_p, nodes, quads, tris, nsets, equations, props_mat, h_zero, step_lines, lb0, ub1,
            pen_c=1.0, commit_stat_tol=1.0e-6, commit_feas_tol=1.0e-7, snapshot_flag=1,
            heading="PK_C3_STAGE_L1_C0_CONSTR: FULL-GEOMETRY CONSTRAINED C0 DONOR (PKG304 UEL-V3-R2)",
        )
        print("[L1] Validating actual serialized .inp on disk before datacheck...", flush=True)
        val_meta = sl.validate_serialized_stage_l_deck(inp_p, expected_n_phys=4671, expected_n_u5=4812)
        print("[L1] Serialized deck VALID! SHA256=%s" % val_meta["inp_sha256"], flush=True)

        shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
        shutil.copy2(sl.UEL_V3_R2_PATH, os.path.join(RUN_DIR, "f42_mixed_uel_v3_r2.for"))
        shutil.copy2(sl.UEL_V3_R2_PATH, os.path.join(dc_dir, "f42_mixed_uel_v3_r2.for"))
        for d in (RUN_DIR, dc_dir):
            with open(os.path.join(d, "abaqus_v6.env"), "w", encoding="utf-8") as ef:
                ef.write("ask_delete = OFF\n")

        print("[L1] Running authorized Datacheck (1/1)...", flush=True)
        dc_log_p = os.path.join(dc_dir, job + "_DC_wrapper_stdout.log")
        dc_rc, dc_wall_s, dc_out = run_abaqus_local(
            dc_dir,
            ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel_v3_r2", "datacheck", "interactive", "ask_delete=OFF"],
            stdout_log_path=dc_log_p,
        )
        dc_chk = sl.validate_datacheck_completed_strict(dc_rc, dc_out, dc_dat_p)
        if not dc_chk["passed"]:
            print("[L1] DATACHECK FAILED STRICT GATE (NO AUTOMATIC RETRY): %r" % (dc_chk,), flush=True)
            print(dc_out[-1500:], flush=True)
            sys.exit(2)
        print("[L1] Datacheck PASSED cleanly in %.2fs!" % dc_wall_s, flush=True)

        print("[L1] Running authorized 1-CPU sequential solve (1/1)...", flush=True)
        sl_log_p = os.path.join(RUN_DIR, job + "_wrapper_stdout.log")
        solve_rc, solve_wall_s, solve_out = run_abaqus_local(
            RUN_DIR,
            ["job=" + job, "user=f42_mixed_uel_v3_r2", "cpus=1", "interactive", "ask_delete=OFF"],
            stdout_log_path=sl_log_p,
        )
        print("[L1] Solve finished rc=%d wrapper_wall=%.2fs" % (solve_rc, solve_wall_s), flush=True)
    else:
        val_meta = sl.validate_serialized_stage_l_deck(inp_p, expected_n_phys=4671, expected_n_u5=4812)

    # --- Chronological Audit ---
    sta_p = os.path.join(RUN_DIR, job + ".sta")
    dat_p = os.path.join(RUN_DIR, job + ".dat")
    msg_p = os.path.join(RUN_DIR, job + ".msg")
    fil_p = os.path.join(RUN_DIR, job + ".fil")
    eng_p = os.path.join(RUN_DIR, "uel_energy_balance.csv")
    u5_csv_p = os.path.join(RUN_DIR, "uel_u5_state_audit.csv")
    rb_csv_p = os.path.join(RUN_DIR, "uel_commit_rollback_audit.csv")
    snap_p = os.path.join(RUN_DIR, "uel_rollback_snapshots.csv")

    sta_info = v3r2.parse_authoritative_sta_rows(sta_p)
    accepted_sta = sta_info["accepted_rows"]
    rejected_sta = [r for r in sta_info["all_attempts"] if r["rejected_attempt"]]
    dat_stats = parse_abq_dat_metrics(dat_p)
    dc_stats = parse_abq_dat_metrics(dc_dat_p)
    msg_stats = parse_msg_solver_stats(msg_p)
    eng_rows = {(int(r["step"]), int(r["increment"])): r for r in v3r2.parse_energy_csv_strict(eng_p)}
    u5_rows = {(int(r["step"]), int(r["increment"])): r for r in v3r2.parse_u5_state_audit_csv(u5_csv_p)}

    print("[L1] Parsing 16-digit ASCII .fil (%s)..." % fil_p, flush=True)
    fil_incs = sl.parse_ascii_fil_nodal_u_rf(fil_p)
    fil_by_key = {(inc["step"], inc["increment"]): inc for inc in fil_incs if inc["step"] is not None}
    print("[L1] Parsed %d .fil increments, %d .sta accepted increments, %d .sta cutbacks." % (
        len(fil_by_key), len(accepted_sta), len(rejected_sta)
    ), flush=True)

    # Cross-check lossless snapshot terminal state (stream LOP2_COMMIT records lightly if huge)
    snap_commits_by_key = {}
    if os.path.isfile(snap_p):
        with open(snap_p, "r", encoding="utf-8") as sf:
            reader = csv.DictReader(sf)
            for row in reader:
                ev = row["Event"].strip()
                if ev != "LOP2_COMMIT":
                    continue
                key = (int(row["Step"]), int(row["Increment"]))
                blk = snap_commits_by_key.setdefault(key, {"d_comm": {}, "lb_comm": {}, "lam_comm": {}, "h_comm": {}})
                kind = row["Kind"].strip()
                if kind == "NODE":
                    nid = int(row["Idx2"])
                    blk["d_comm"][nid] = float(row["Val2"])
                    blk["lb_comm"][nid] = float(row["Val3"])
                    blk["lam_comm"][nid] = float(row["Val6"])
                elif kind == "GP":
                    blk["h_comm"][(int(row["Idx1"]), int(row["Idx2"]))] = float(row["Val2"])

    rp_nid = int(nsets["N_RP"][0])
    h_prev = dict(h_zero)
    lb_cur = dict(lb0)
    d_prev = dict(lb0)

    chron_records = []
    w_ext_cum = 0.0
    prev_u2 = 0.0
    prev_rf2 = 0.0
    max_fil_vs_snap_d = 0.0
    max_fil_vs_snap_lam = 0.0
    max_h_audit_vs_snap = 0.0

    for sta_r in accepted_sta:
        key = (int(sta_r["step"]), int(sta_r["increment"]))
        finc = fil_by_key[key]

        u_by_nid = {}
        rf_by_nid = {}
        d_by_nid = {}
        lam_by_nid = {}
        for nid in nodes:
            uvals = finc["U"].get(nid, [0.0, 0.0, 0.0, 0.0])
            rfvals = finc["RF"].get(nid, [0.0, 0.0, 0.0, 0.0])
            u_by_nid[nid] = [float(uvals[0]) if len(uvals) > 0 else 0.0, float(uvals[1]) if len(uvals) > 1 else 0.0]
            rf_by_nid[nid] = (float(rfvals[0]) if len(rfvals) > 0 else 0.0, float(rfvals[1]) if len(rfvals) > 1 else 0.0)
            if nid in lb_cur:
                d_by_nid[nid] = float(uvals[2]) if len(uvals) > 2 else 0.0
                lam_by_nid[nid] = float(uvals[3]) if len(uvals) > 3 else 0.0

        aud = sl.audit_full_geometry_case3_increment(
            nodes, quads, tris, nsets, props_mat,
            u_by_nid, rf_by_nid, d_by_nid, lam_by_nid, h_prev, lb_cur, ub1,
            d_prev_by_nid=d_prev, pen_c=1.0,
            stat_tol=acc["phase_stationarity_inf_max_kNmm"],
            phi_tol=acc["projection_residual_inf_max_kNmm"],
            feas_tol=acc["damage_feasibility_tolerance"],
            mech_tol=acc["mechanical_free_dof_inf_max_kN"],
        )

        # Cross-check 16-digit .fil vs lossless UEL snapshot
        if key in snap_commits_by_key:
            sb = snap_commits_by_key[key]
            d_diff = max(abs(d_by_nid[n] - sb["d_comm"][n]) for n in phase_nids)
            l_diff = max(abs(lam_by_nid[n] - sb["lam_comm"][n]) for n in phase_nids)
            h_diff = max(abs(aud["h_trial"][gk] - sb["h_comm"][gk]) for gk in aud["h_trial"])
            max_fil_vs_snap_d = max(max_fil_vs_snap_d, d_diff)
            max_fil_vs_snap_lam = max(max_fil_vs_snap_lam, l_diff)
            max_h_audit_vs_snap = max(max_h_audit_vs_snap, h_diff)

        u2_cur = aud["u2_rp_mm"]
        rf2_cur = aud["rf2_rp_kN"]
        dw = 0.5 * (prev_rf2 + rf2_cur) * (u2_cur - prev_u2)
        w_ext_cum += dw
        prev_u2, prev_rf2 = u2_cur, rf2_cur

        eng_r = eng_rows.get(key, {})
        u5_r = u5_rows.get(key, {})
        tip_info = extract_crack_tip(d_by_nid, nodes, thresh=0.5)

        rec = {
            "step": key[0],
            "increment": key[1],
            "sta_step_time": sta_r["step_time"],
            "sta_total_time": sta_r["total_time"],
            "sta_lpf": sta_r["lpf"],
            "fil_lpf": finc["lpf"],
            "eng_step_time": eng_r.get("step_time"),
            "eng_total_time": eng_r.get("total_time"),
            "u2_rp_mm": u2_cur,
            "rf2_rp_kN": rf2_cur,
            "w_ext_cum_kNmm": w_ext_cum,
            "e_elas_kNmm": aud["e_elas_kNmm"],
            "e_frac_kNmm": aud["e_frac_kNmm"],
            "e_total_kNmm": aud["e_total_kNmm"],
            "uel_e_elas_kNmm": eng_r.get("e_elastic_kNmm"),
            "uel_e_frac_kNmm": eng_r.get("e_fracture_kNmm"),
            "uel_e_total_kNmm": eng_r.get("e_total_kNmm"),
            "energy_gap_w_minus_etot_kNmm": w_ext_cum - aud["e_total_kNmm"],
            "max_free_mech_residual_kN": aud["max_free_mech_residual_kN"],
            "max_dirichlet_rf_residual_kN": aud["max_dirichlet_rf_residual_kN"],
            "rp_coupling_residual_kN": aud["rp_coupling_residual_kN"],
            "mpc_kinematic_err_mm": aud["mpc_kinematic_err_mm"],
            "global_fy_balance_kN": aud["global_fy_balance_kN"],
            "stationarity_inf_kNmm": aud["stationarity_inf_kNmm"],
            "phi_inf_kNmm": aud["phi_inf_kNmm"],
            "feasibility_violation": aud["feasibility_violation"],
            "raw_min_d": aud["raw_min_d"],
            "raw_max_d": aud["raw_max_d"],
            "count_d_below_0": aud["count_d_below_0"],
            "count_d_above_1": aud["count_d_above_1"],
            "min_dd_vs_prev": aud["min_dd_vs_prev"],
            "bound_adjustments_below_lb": aud["bound_adjustments_below_lb"],
            "bound_adjustments_above_ub": aud["bound_adjustments_above_ub"],
            "max_bound_adjustment_mag": aud["max_bound_adjustment_mag"],
            "active_lower": aud["active_lower"],
            "active_upper": aud["active_upper"],
            "active_eq": aud["active_eq"],
            "active_free": aud["active_free"],
            "uel_max_rd": u5_r.get("max_rd"),
            "uel_max_phi": u5_r.get("max_phi"),
            "tip_x_mm": tip_info["tip_x_mm"],
            "tip_y_mm": tip_info["tip_y_mm"],
            "count_nodes_d_ge_05": tip_info["count_nodes_ge_thresh"],
            "pass": aud["pass"],
        }
        chron_records.append(rec)

        # Advance state for next increment
        h_prev = aud["h_trial"]
        lb_cur = aud["next_lb_by_nid"]
        d_prev = d_by_nid

    # Save exact 16-digit terminal donor state for L2
    term_rec = chron_records[-1]
    term_key = (term_rec["step"], term_rec["increment"])
    term_fil = fil_by_key[term_key]
    sorted_all_nids = sorted(nodes.keys())
    u_term_arr = np.array([[term_fil["U"][n][0], term_fil["U"][n][1]] for n in sorted_all_nids], dtype=np.float64)
    d_term_arr = np.array([term_fil["U"][n][2] for n in phase_nids], dtype=np.float64)
    lam_term_arr = np.array([term_fil["U"][n][3] for n in phase_nids], dtype=np.float64)
    lb_term_arr = np.array([lb_cur[n] for n in phase_nids], dtype=np.float64)
    gp_keys_sorted = sorted(h_prev.keys())
    h_term_arr = np.array([h_prev[k] for k in gp_keys_sorted], dtype=np.float64)
    np.savez(
        OUT_STATE_NPZ,
        all_nids=np.array(sorted_all_nids, dtype=np.int64),
        phase_nids=np.array(phase_nids, dtype=np.int64),
        u_term=u_term_arr,
        d_term=d_term_arr,
        lam_term=lam_term_arr,
        lb_term=lb_term_arr,
        gp_eids=np.array([k[0] for k in gp_keys_sorted], dtype=np.int64),
        gp_kpts=np.array([k[1] for k in gp_keys_sorted], dtype=np.int64),
        h_term=h_term_arr,
        terminal_step=np.int64(term_rec["step"]),
        terminal_increment=np.int64(term_rec["increment"]),
        terminal_u2_mm=np.float64(term_rec["u2_rp_mm"]),
        terminal_rf2_kN=np.float64(term_rec["rf2_rp_kN"]),
    )
    donor_state_sha256 = sl.compute_sha256(OUT_STATE_NPZ)

    # Copy compact evidence into repository
    os.makedirs(EVID_DIR, exist_ok=True)
    for src, dst_name in [
        (sta_p, job + "_sta.txt"),
        (dc_dat_p, job + "_DC_dat.txt"),
        (eng_p, job + "_uel_energy_balance.csv"),
        (u5_csv_p, job + "_uel_u5_state_audit.csv"),
        (rb_csv_p, job + "_uel_commit_rollback_audit.csv"),
    ]:
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(EVID_DIR, dst_name))

    chron_csv_p = os.path.join(EVID_DIR, job + "_chronological_audit.csv")
    with open(chron_csv_p, "w", encoding="utf-8", newline="") as cf:
        w = csv.DictWriter(cf, fieldnames=list(chron_records[0].keys()))
        w.writeheader()
        w.writerows(chron_records)

    # Compare against K2 unconstrained reference
    k2 = json.load(open(OUT_K2_JSON, "r", encoding="utf-8"))
    k2_term = k2["historical_reproduction_parity"]
    peak_rec = max(chron_records, key=lambda r: r["rf2_rp_kN"])
    stiff_l1 = chron_records[0]["rf2_rp_kN"] / chron_records[0]["u2_rp_mm"]
    k2_rows = list(csv.DictReader(open(K2_CHRON_CSV, "r", encoding="utf-8")))
    stiff_k2 = float(k2_rows[0]["rf2_kN"]) / float(k2_rows[0]["u2_mm"])

    step2_recs = [r for r in chron_records if r["step"] == 2]
    has_displacement_reversal = any(
        step2_recs[i]["u2_rp_mm"] < step2_recs[i - 1]["u2_rp_mm"] - 1e-9 for i in range(1, len(step2_recs))
    )
    all_passed = all(r["pass"] for r in chron_records)
    raw_term_min = float(term_rec["raw_min_d"])
    raw_term_max = float(term_rec["raw_max_d"])
    raw_term_exact_0_1 = (raw_term_min >= 0.0) and (raw_term_max <= 1.0)
    raw_term_within_tol = (raw_term_min >= -acc["damage_feasibility_tolerance"]) and (
        raw_term_max <= 1.0 + acc["damage_feasibility_tolerance"]
    )
    total_bound_adj_low = sum(r["bound_adjustments_below_lb"] for r in chron_records)
    total_bound_adj_high = sum(r["bound_adjustments_above_ub"] for r in chron_records)
    max_bound_adj_all = max(r["max_bound_adjustment_mag"] for r in chron_records)

    l1_pass = (
        sta_info["completed_successfully"]
        and all_passed
        and raw_term_within_tol
        and term_rec["raw_max_d"] >= 0.5
        and term_rec["u2_rp_mm"] >= 0.056
    )

    out = {
        "stage": "L1_constrained_full_geometry_coarse_donor",
        "job_name": job,
        "classification": "PASS" if l1_pass else "FAIL",
        "units": sl.PHYSICAL_UNITS,
        "provenance": {
            "uel_v3_r2_sha256": sl.compute_sha256(sl.UEL_V3_R2_PATH),
            "serialized_inp_sha256": val_meta["inp_sha256"],
            "orig_c0_mesh_sha256": sl.compute_sha256(ORIG_C0_INP),
            "terminal_donor_state_npz": OUT_STATE_NPZ,
            "terminal_donor_state_sha256": donor_state_sha256,
            "sta_sha256": sl.compute_sha256(sta_p),
            "fil_sha256": sl.compute_sha256(fil_p),
            "odb_sha256": sl.compute_sha256(os.path.join(RUN_DIR, job + ".odb")),
        },
        "serialized_deck_preflight": val_meta,
        "solver_resources_and_timing": {
            "datacheck_wrapper_wall_s": round(dc_wall_s, 3),
            "solve_wrapper_wall_s": round(solve_wall_s, 3),
            "abq_dc_cpu_s": dc_stats["abq_cpu_s"],
            "abq_solve_cpu_s": dat_stats["abq_cpu_s"],
            "abq_solve_wall_s": dat_stats["abq_wall_s"],
            "total_variables_in_model": dat_stats["total_variables_in_model"] or dc_stats["total_variables_in_model"],
            "msg_equations": msg_stats["msg_equations"],
            "msg_memory_mb": msg_stats["msg_memory_mb"],
            "dat_memory_mb_est": dat_stats["memory_mb_est"] or dc_stats["memory_mb_est"],
            "msg_total_equil_iters": msg_stats["msg_total_iters"],
            "accepted_increments_total": len(chron_records),
            "step1_increments": sum(1 for r in chron_records if r["step"] == 1),
            "step2_riks_increments": len(step2_recs),
            "sta_unsuccessful_attempts_count": len(rejected_sta),
        },
        "summary_metrics": {
            "completed_successfully": sta_info["completed_successfully"],
            "all_increments_pass_strict_gates": all_passed,
            "n_free_mech_dofs": 9560,
            "n_dirichlet_mech_dofs": 48,
            "peak_rf2_kN": peak_rec["rf2_rp_kN"],
            "peak_at_u2_mm": peak_rec["u2_rp_mm"],
            "peak_at_step_inc": [peak_rec["step"], peak_rec["increment"]],
            "terminal_step_inc": [term_rec["step"], term_rec["increment"]],
            "terminal_u2_mm": term_rec["u2_rp_mm"],
            "terminal_rf2_kN": term_rec["rf2_rp_kN"],
            "terminal_lpf_sta": term_rec["sta_lpf"],
            "terminal_lpf_fil": term_rec["fil_lpf"],
            "displacement_reversal_observed_in_riks": has_displacement_reversal,
            "terminal_tip_x_mm": term_rec["tip_x_mm"],
            "terminal_tip_y_mm": term_rec["tip_y_mm"],
            "terminal_count_nodes_d_ge_05": term_rec["count_nodes_d_ge_05"],
            "max_free_mech_residual_kN": max(r["max_free_mech_residual_kN"] for r in chron_records),
            "max_dirichlet_rf_residual_kN": max(r["max_dirichlet_rf_residual_kN"] for r in chron_records),
            "max_rp_coupling_residual_kN": max(r["rp_coupling_residual_kN"] for r in chron_records),
            "max_mpc_kinematic_err_mm": max(r["mpc_kinematic_err_mm"] for r in chron_records),
            "max_stationarity_inf_kNmm": max(r["stationarity_inf_kNmm"] for r in chron_records),
            "max_phi_inf_kNmm": max(r["phi_inf_kNmm"] for r in chron_records),
            "max_feasibility_violation": max(r["feasibility_violation"] for r in chron_records),
            "min_chronological_dd": min(r["min_dd_vs_prev"] for r in chron_records),
            "max_fil_vs_snapshot_d_diff": max_fil_vs_snap_d,
            "max_fil_vs_snapshot_lam_diff": max_fil_vs_snap_lam,
            "max_audit_vs_snapshot_h_diff": max_h_audit_vs_snap,
            "k0_bound_semantics_01_audit": {
                "total_next_bound_adjustments_below_lb": total_bound_adj_low,
                "total_next_bound_adjustments_above_ub": total_bound_adj_high,
                "max_next_bound_adjustment_mag": max_bound_adj_all,
            },
            "terminal_raw_admissibility": {
                "raw_min_d": raw_term_min,
                "raw_max_d": raw_term_max,
                "count_below_0": term_rec["count_d_below_0"],
                "count_above_1": term_rec["count_d_above_1"],
                "exact_0_1_admissible": raw_term_exact_0_1,
                "within_feasibility_tol": raw_term_within_tol,
                "l2_exact_raw_eligibility": "ELIGIBLE_EXACT_RAW_0_1" if raw_term_exact_0_1 else (
                    "WITHIN_SOLVER_TOL_ONLY_REVIEW_NEEDED" if raw_term_within_tol else "INADMISSIBLE_HOLD_L2"
                ),
            },
            "terminal_energies_kNmm": {
                "w_ext_cum_kNmm": term_rec["w_ext_cum_kNmm"],
                "e_elas_kNmm": term_rec["e_elas_kNmm"],
                "e_frac_kNmm": term_rec["e_frac_kNmm"],
                "e_total_kNmm": term_rec["e_total_kNmm"],
                "gap_w_minus_etot_kNmm": term_rec["energy_gap_w_minus_etot_kNmm"],
                "gap_pct_of_w_ext": 100.0 * term_rec["energy_gap_w_minus_etot_kNmm"] / term_rec["w_ext_cum_kNmm"] if term_rec["w_ext_cum_kNmm"] else 0.0,
            },
        },
        "comparison_against_K2_unconstrained_reference": {
            "initial_stiffness_L1_kN_per_mm": stiff_l1,
            "initial_stiffness_K2_kN_per_mm": stiff_k2,
            "initial_stiffness_diff_pct": 100.0 * (stiff_l1 - stiff_k2) / stiff_k2,
            "peak_rf2_L1_kN": peak_rec["rf2_rp_kN"],
            "peak_rf2_K2_kN": k2_term["repro_peak_rf2_kN"],
            "peak_rf2_diff_pct": 100.0 * (peak_rec["rf2_rp_kN"] - k2_term["repro_peak_rf2_kN"]) / k2_term["repro_peak_rf2_kN"],
            "terminal_u2_L1_mm": term_rec["u2_rp_mm"],
            "terminal_u2_K2_mm": k2_term["repro_terminal_u2_mm"],
            "terminal_rf2_L1_kN": term_rec["rf2_rp_kN"],
            "terminal_rf2_K2_kN": k2_term["repro_terminal_rf2_kN"],
            "raw_d_range_L1": [raw_term_min, raw_term_max],
            "raw_d_range_K2": [k2["authentic_nodal_u3_audit"]["raw_u3_min"], k2["authentic_nodal_u3_audit"]["raw_u3_max"]],
            "k2_nodes_outside_0_1": k2["authentic_nodal_u3_audit"]["count_u3_below_zero"] + k2["authentic_nodal_u3_audit"]["count_u3_above_one"],
            "l1_nodes_outside_0_1": term_rec["count_d_below_0"] + term_rec["count_d_above_1"],
            "abq_solve_cpu_L1_s": dat_stats["abq_cpu_s"],
            "abq_solve_cpu_K2_s": k2["timing"]["abq_solve_cpu_s"],
            "attribution_note": "Relative to frozen K2, Package 304 changes coupled residual architecture, same-state history iteration semantics, and nodal box constraints simultaneously; differences are not attributed solely to the nodal constraint.",
        },
        "chronological_summary_csv": "results/validation/evidence_stage_l_package305/l1_c0_constr/" + job + "_chronological_audit.csv",
    }

    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)

    print("============================================================")
    print("L1 RESULT:", out["classification"])
    print("  Accepted incs:", len(chron_records), "(Step1:", out["solver_resources_and_timing"]["step1_increments"], "Step2 RIKS:", len(step2_recs), "Cutbacks:", len(rejected_sta), ")")
    print("  Peak RF2: %.6f kN @ u2=%.6f mm (K2: %.6f kN)" % (peak_rec["rf2_rp_kN"], peak_rec["u2_rp_mm"], k2_term["repro_peak_rf2_kN"]))
    print("  Terminal: S%d I%d u2=%.8f mm RF2=%.6f kN tip_x=%.3f mm (n_d>=0.5: %d)" % (
        term_rec["step"], term_rec["increment"], term_rec["u2_rp_mm"], term_rec["rf2_rp_kN"], term_rec["tip_x_mm"], term_rec["count_nodes_d_ge_05"]
    ))
    print("  Raw terminal d range: [%.9e, %.9f] (<0: %d, >1: %d) -> %s" % (
        raw_term_min, raw_term_max, term_rec["count_d_below_0"], term_rec["count_d_above_1"],
        out["summary_metrics"]["terminal_raw_admissibility"]["l2_exact_raw_eligibility"]
    ))
    print("  Max residuals: mech_free=%.3e kN, dirichlet=%.3e kN, rp_coup=%.3e kN, stat=%.3e kN*mm, phi=%.3e kN*mm, feas=%.3e" % (
        out["summary_metrics"]["max_free_mech_residual_kN"],
        out["summary_metrics"]["max_dirichlet_rf_residual_kN"],
        out["summary_metrics"]["max_rp_coupling_residual_kN"],
        out["summary_metrics"]["max_stationarity_inf_kNmm"],
        out["summary_metrics"]["max_phi_inf_kNmm"],
        out["summary_metrics"]["max_feasibility_violation"],
    ))
    print("  Energies (kN*mm = J): W_ext=%.6f, E_el=%.6f, E_fr=%.6f, E_tot=%.6f, gap=%.6f (%.2f%%)" % (
        term_rec["w_ext_cum_kNmm"], term_rec["e_elas_kNmm"], term_rec["e_frac_kNmm"], term_rec["e_total_kNmm"],
        term_rec["energy_gap_w_minus_etot_kNmm"], out["summary_metrics"]["terminal_energies_kNmm"]["gap_pct_of_w_ext"],
    ))
    print("  Cross-check 16-digit .fil vs snapshot: max|dd|=%.3e, max|dlam|=%.3e, max|dH|=%.3e" % (
        max_fil_vs_snap_d, max_fil_vs_snap_lam, max_h_audit_vs_snap
    ))
    print("============================================================")


if __name__ == "__main__":
    main()
