# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_stage_m1_c0_constr.py
==================================================
Stage M1: First Full-Geometry Constrained Case 3 Coarse Donor (PK_C3_STAGE_M1_C0_CONSTR)
authorized by HND-METHODC-CASE3-STAGEL-LOCAL-20261208-001 (APPROVE_BOUNDED_STAGE_M):
  - Isolated Stage M run dir D:\\mc3_local\\stage_m\\m1_c0_constr (Stage L preserved untouched);
  - Unchanged Package 304 UEL f42_mixed_uel_v3_r2.for (DF936C9F...);
  - Hardened Package 306 launcher (L1-LAUNCHER-01..05): strict ifx + MSVC link.exe
    version check, once-only local reservation ledger, streaming logs, fail-closed
    current-job datacheck gate (mtime >= t0, exact JOB COMPLETED, zero fatal errors),
    and 2h inactivity / 8h total watchdog;
  - 16-digit .fil validation against .dat + .odb + lossless UEL snapshots (L0-FIL-01,
    fail-closed on any missing record);
  - Full-geometry constraint-aware equilibrium audit (9,560 free DOFs, 48 Dirichlet,
    16 RP *EQUATIONs, KKT stationarity, projection, raw [0,1] admissibility,
    K0-BOUND-SEMANTICS-01 bound adjustment audit, L0-DOF-ACCOUNTING-01);
  - Common-displacement & chronological-branch comparison against authentic K2 reference.
"""

from __future__ import division, print_function

import csv
import importlib.util
import json
import os
import re
import shutil
import sys

import numpy as np

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG305_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "305_method_c_case3_stage_l_full_scale")
PKG306_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "306_method_c_case3_stage_m_full_scale")
ORIG_C0_INP = r"D:\mc3_local\full_run\PK_METHOD_C_CASE3_COARSE_JOB1.inp"
STAGE_L_DIR = r"D:\mc3_local\stage_l\l1_c0_constr"
EVID_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_m_package306", "m1_c0_constr")
OUT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_m1_c0_constr.json")
OUT_K2_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_k2_c0_donor_reproduction.json")
K2_CHRON_CSV = os.path.join(
    REPO_ROOT, "results", "validation", "evidence_stage_k_package304", "k2_c0_auth_u3",
    "PK_C3_STAGE_K2_C0_AUTH_U3_chronological_rf_u2.csv",
)


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sl = _load("run_m1_pkg305", os.path.join(PKG305_DIR, "stage_l_full_scale.py"))
ml = _load("run_m1_pkg306", os.path.join(PKG306_DIR, "stage_m_launcher.py"))
v3r2 = sl.v3r2


def parse_abq_dat_metrics(dat_path):
    info = {
        "total_variables_in_model": None,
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
    crit_all = json.load(open(os.path.join(PKG306_DIR, "PROSPECTIVE_ACCEPTANCE_CRITERIA.json"), "r", encoding="utf-8"))
    crit = crit_all["M1_constrained_coarse_donor"]
    acc = crit["acceptance"]
    job = crit["job_name"]
    run_dir = crit["run_dir"]
    dc_dir = os.path.join(run_dir, "dc")
    assert os.path.abspath(run_dir) != os.path.abspath(STAGE_L_DIR), "L1-LAUNCHER-04: M1 must not overwrite Stage L dir"

    assert sl.compute_sha256(ml.UEL_V3_R2_PATH) == ml.EXPECTED_UEL_V3_R2_SHA256, "Package 304 UEL hash mismatch!"

    mesh = sl.parse_case3_mesh_and_sets_from_inp(ORIG_C0_INP)
    nodes, quads, tris, nsets, equations = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"], mesh["equations"]
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    props_mat = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
    h_zero = {(e, g): 0.0 for e in quads for g in range(1, 5)}
    h_zero.update({(e, 1): 0.0 for e in tris})
    lb0 = {n: 0.0 for n in phase_nids}
    ub1 = {n: 1.0 for n in phase_nids}

    os.makedirs(dc_dir, exist_ok=True)
    inp_p = os.path.join(run_dir, job + ".inp")
    dc_job = job + "_DC"
    dc_dat_p = os.path.join(dc_dir, dc_job + ".dat")
    dc_log_p = os.path.join(dc_dir, dc_job + "_wrapper_stdout.log")
    sl_log_p = os.path.join(run_dir, job + "_wrapper_stdout.log")
    sta_p = os.path.join(run_dir, job + ".sta")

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

    dc_res = None
    sl_res = None
    dc_chk = None

    if not audit_only:
        print("[M1] Writing serialized deck:", inp_p, flush=True)
        sl.write_case3_full_scale_v3_r2_deck(
            inp_p, nodes, quads, tris, nsets, equations, props_mat, h_zero, step_lines, lb0, ub1,
            pen_c=1.0, commit_stat_tol=1.0e-6, commit_feas_tol=1.0e-7, snapshot_flag=1,
            heading="PK_C3_STAGE_M1_C0_CONSTR: FULL-GEOMETRY CONSTRAINED C0 DONOR (PKG304 UEL-V3-R2)",
        )
        val_meta = sl.validate_serialized_stage_l_deck(inp_p, expected_n_phys=4671, expected_n_u5=4812)
        print("[M1] Serialized deck VALID! SHA256=%s" % val_meta["inp_sha256"], flush=True)

        shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
        shutil.copy2(ml.UEL_V3_R2_PATH, os.path.join(run_dir, "f42_mixed_uel_v3_r2.for"))
        shutil.copy2(ml.UEL_V3_R2_PATH, os.path.join(dc_dir, "f42_mixed_uel_v3_r2.for"))
        for d in (run_dir, dc_dir):
            with open(os.path.join(d, "abaqus_v6.env"), "w", encoding="utf-8") as ef:
                ef.write("ask_delete = OFF\n")

        # 1. Once-only reservation & Datacheck (1/1)
        ml.reserve_local_execution_once(ml.STAGE_M_LEDGER_PATH, "M1_DC", {
            "job_name": dc_job, "inp_sha256": val_meta["inp_sha256"], "uel_sha256": ml.EXPECTED_UEL_V3_R2_SHA256
        })
        print("[M1] Running hardened Datacheck (1/1)...", flush=True)
        dc_res = ml.run_abaqus_streamed_monitored(
            dc_dir,
            ["job=" + dc_job, "input=" + job, "user=f42_mixed_uel_v3_r2", "datacheck", "interactive", "ask_delete=OFF"],
            stdout_log_path=dc_log_p,
            inactivity_limit_s=1800,
            total_wall_limit_s=3600,
        )
        dc_chk = ml.validate_datacheck_completed_strict(
            dc_res["returncode"], dc_res["stdout"], dc_dat_p, dc_job, min_mtime_epoch=dc_res["launch_epoch"]
        )
        ml.update_local_reservation_status(ml.STAGE_M_LEDGER_PATH, "M1_DC", {
            "status": "PASS" if dc_chk["passed"] else "FAIL_NO_RETRY",
            "wall_s": round(dc_res["wall_s"], 3),
            "gate": dc_chk,
        })
        if not dc_chk["passed"]:
            print("[M1] DATACHECK FAILED STRICT GATE (NO RETRY, SOLVE NOT LAUNCHED): %r" % (dc_chk,), flush=True)
            sys.exit(2)
        print("[M1] Datacheck PASSED STRICT GATE in %.2fs! (ifx=%s, link=%s)" % (
            dc_res["wall_s"], dc_res["toolchain"]["ifx_version"], dc_res["toolchain"]["msvc_link_version"]
        ), flush=True)

        # 2. Once-only reservation & 1-CPU sequential solve (1/1)
        ml.reserve_local_execution_once(ml.STAGE_M_LEDGER_PATH, "M1_SOLVE", {
            "job_name": job, "inp_sha256": val_meta["inp_sha256"], "uel_sha256": ml.EXPECTED_UEL_V3_R2_SHA256
        })
        print("[M1] Running authorized 1-CPU sequential solve (1/1)...", flush=True)
        sl_res = ml.run_abaqus_streamed_monitored(
            run_dir,
            ["job=" + job, "user=f42_mixed_uel_v3_r2", "cpus=1", "interactive", "ask_delete=OFF"],
            stdout_log_path=sl_log_p,
            sta_path=sta_p,
            inactivity_limit_s=7200,
            total_wall_limit_s=28800,
        )
        ml.update_local_reservation_status(ml.STAGE_M_LEDGER_PATH, "M1_SOLVE", {
            "status": "FINISHED_RC_%d" % sl_res["returncode"],
            "wall_s": round(sl_res["wall_s"], 3),
            "timed_out_reason": sl_res["timed_out_reason"],
        })
        print("[M1] Solve finished rc=%d wall=%.2fs timeout=%r" % (
            sl_res["returncode"], sl_res["wall_s"], sl_res["timed_out_reason"]
        ), flush=True)
    else:
        val_meta = sl.validate_serialized_stage_l_deck(inp_p, expected_n_phys=4671, expected_n_u5=4812)

    # --- Full Chronological Audit ---
    dat_p = os.path.join(run_dir, job + ".dat")
    msg_p = os.path.join(run_dir, job + ".msg")
    fil_p = os.path.join(run_dir, job + ".fil")
    odb_p = os.path.join(run_dir, job + ".odb")
    eng_p = os.path.join(run_dir, "uel_energy_balance.csv")
    u5_csv_p = os.path.join(run_dir, "uel_u5_state_audit.csv")
    rb_csv_p = os.path.join(run_dir, "uel_commit_rollback_audit.csv")
    snap_p = os.path.join(run_dir, "uel_rollback_snapshots.csv")

    sta_info = v3r2.parse_authoritative_sta_rows(sta_p)
    accepted_sta = sta_info["accepted_rows"]
    rejected_sta = [r for r in sta_info["all_attempts"] if r["rejected_attempt"]]
    dat_stats = parse_abq_dat_metrics(dat_p)
    dc_stats = parse_abq_dat_metrics(dc_dat_p)
    msg_stats = parse_msg_solver_stats(msg_p)
    eng_rows = {(int(r["step"]), int(r["increment"])): r for r in v3r2.parse_energy_csv_strict(eng_p)}
    u5_rows = {(int(r["step"]), int(r["increment"])): r for r in v3r2.parse_u5_state_audit_csv(u5_csv_p)}

    # Parse *NODE PRINT NSET=N_RP from .dat for independent L0-FIL-01 cross-check
    dat_rp_blocks = {(b["step"], b["increment"]): b["values"] for b in v3r2.parse_all_node_print_blocks_from_dat(dat_p, ("U1", "U2", "RF1", "RF2"))}

    print("[M1] Parsing 16-digit ASCII .fil (%s)..." % fil_p, flush=True)
    fil_incs = sl.parse_ascii_fil_nodal_u_rf(fil_p)
    fil_by_key = {(inc["step"], inc["increment"]): inc for inc in fil_incs if inc["step"] is not None}
    print("[M1] Parsed %d .fil increments, %d .sta accepted, %d .sta cutbacks, %d .dat RP blocks." % (
        len(fil_by_key), len(accepted_sta), len(rejected_sta), len(dat_rp_blocks)
    ), flush=True)

    # Stream lossless snapshot LOP2_COMMIT records for exact 16-digit verification
    snap_commits_by_key = {}
    if os.path.isfile(snap_p):
        with open(snap_p, "r", encoding="utf-8") as sf:
            reader = csv.DictReader(sf)
            for row in reader:
                if row["Event"].strip() != "LOP2_COMMIT":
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
    lower_set = set(int(x) for x in nsets["N_LOWER_HOLE"])
    upper_set = set(int(x) for x in nsets["N_UPPER_HOLE"])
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
    max_fil_vs_dat_rp_u2 = 0.0
    max_fil_vs_dat_rp_rf2 = 0.0
    fil_missing_nodes_total = 0

    for sta_r in accepted_sta:
        key = (int(sta_r["step"]), int(sta_r["increment"]))
        if key not in fil_by_key:
            raise RuntimeError("L0-FIL-01 fail-closed: accepted increment %s missing from .fil!" % (key,))
        finc = fil_by_key[key]

        u_by_nid = {}
        rf_by_nid = {}
        d_by_nid = {}
        lam_by_nid = {}
        for nid in nodes:
            if nid not in finc["U"]:
                fil_missing_nodes_total += 1
                raise RuntimeError("L0-FIL-01 fail-closed: node %d missing U record in .fil at %s!" % (nid, key))
            uvals = finc["U"][nid]
            if len(uvals) < 2:
                raise RuntimeError("L0-FIL-01 fail-closed: node %d U record has len=%d at %s" % (nid, len(uvals), key))
            u_by_nid[nid] = [float(uvals[0]), float(uvals[1])]
            if nid in lb_cur:
                if len(uvals) < 4:
                    raise RuntimeError("L0-FIL-01 fail-closed: phase node %d U record has len=%d (<4) at %s" % (nid, len(uvals), key))
                d_by_nid[nid] = float(uvals[2])
                lam_by_nid[nid] = float(uvals[3])
            # RF records: required on all Dirichlet & RP nodes; interior free nodes have zero RF (may be omitted or 0 in .fil)
            if nid in finc["RF"]:
                rfvals = finc["RF"][nid]
                rf_by_nid[nid] = (float(rfvals[0]), float(rfvals[1]))
            else:
                if nid == rp_nid or nid in lower_set or nid in upper_set:
                    raise RuntimeError("L0-FIL-01 fail-closed: constrained node %d missing RF record in .fil at %s!" % (nid, key))
                rf_by_nid[nid] = (0.0, 0.0)

        # Cross-check .fil RP vs .dat *NODE PRINT RP
        if key in dat_rp_blocks and rp_nid in dat_rp_blocks[key]:
            du2_rp = abs(u_by_nid[rp_nid][1] - dat_rp_blocks[key][rp_nid]["U2"])
            drf2_rp = abs(rf_by_nid[rp_nid][1] - dat_rp_blocks[key][rp_nid]["RF2"])
            max_fil_vs_dat_rp_u2 = max(max_fil_vs_dat_rp_u2, du2_rp)
            max_fil_vs_dat_rp_rf2 = max(max_fil_vs_dat_rp_rf2, drf2_rp)

        aud = sl.audit_full_geometry_case3_increment(
            nodes, quads, tris, nsets, props_mat,
            u_by_nid, rf_by_nid, d_by_nid, lam_by_nid, h_prev, lb_cur, ub1,
            d_prev_by_nid=d_prev, pen_c=1.0,
            stat_tol=acc["phase_stationarity_inf_max_kNmm"],
            phi_tol=acc["projection_residual_inf_max_kNmm"],
            feas_tol=acc["damage_feasibility_tolerance"],
            mech_tol=acc["mechanical_free_dof_inf_max_kN"],
        )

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
        h_prev = aud["h_trial"]
        lb_cur = aud["next_lb_by_nid"]
        d_prev = d_by_nid

    # Save exact 16-digit terminal donor state for M2
    term_rec = chron_records[-1]
    term_key = (term_rec["step"], term_rec["increment"])
    term_fil = fil_by_key[term_key]
    sorted_all_nids = sorted(nodes.keys())
    out_npz = os.path.join(run_dir, job + "_terminal_donor_state.npz")
    gp_keys_sorted = sorted(h_prev.keys())
    np.savez(
        out_npz,
        all_nids=np.array(sorted_all_nids, dtype=np.int64),
        phase_nids=np.array(phase_nids, dtype=np.int64),
        u_term=np.array([[term_fil["U"][n][0], term_fil["U"][n][1]] for n in sorted_all_nids], dtype=np.float64),
        d_term=np.array([term_fil["U"][n][2] for n in phase_nids], dtype=np.float64),
        lam_term=np.array([term_fil["U"][n][3] for n in phase_nids], dtype=np.float64),
        lb_term=np.array([lb_cur[n] for n in phase_nids], dtype=np.float64),
        gp_eids=np.array([k[0] for k in gp_keys_sorted], dtype=np.int64),
        gp_kpts=np.array([k[1] for k in gp_keys_sorted], dtype=np.int64),
        h_term=np.array([h_prev[k] for k in gp_keys_sorted], dtype=np.float64),
        terminal_step=np.int64(term_rec["step"]),
        terminal_increment=np.int64(term_rec["increment"]),
        terminal_u2_mm=np.float64(term_rec["u2_rp_mm"]),
        terminal_rf2_kN=np.float64(term_rec["rf2_rp_kN"]),
    )
    donor_state_sha256 = sl.compute_sha256(out_npz)

    os.makedirs(EVID_DIR, exist_ok=True)
    for src, dst_name in [
        (sta_p, job + "_sta.txt"),
        (dc_dat_p, dc_job + "_dat.txt"),
        (dc_log_p, dc_job + "_wrapper_stdout.log"),
        (sl_log_p, job + "_wrapper_stdout.log"),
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

    # Common-state K2 comparison
    k2 = json.load(open(OUT_K2_JSON, "r", encoding="utf-8"))
    k2_term = k2["historical_reproduction_parity"]
    k2_rows = list(csv.DictReader(open(K2_CHRON_CSV, "r", encoding="utf-8")))
    stiff_l1 = chron_records[0]["rf2_rp_kN"] / chron_records[0]["u2_rp_mm"]
    stiff_k2 = float(k2_rows[0]["rf2_kN"]) / float(k2_rows[0]["u2_mm"])
    rec_005 = min(chron_records, key=lambda r: abs(r["u2_rp_mm"] - 0.05))
    k2_005 = [r for r in k2_rows if int(r["step"]) == 1 and int(r["increment"]) == 50][0]
    peak_rec = max(chron_records, key=lambda r: r["rf2_rp_kN"])

    step2_recs = [r for r in chron_records if r["step"] == 2]
    has_reversal = any(step2_recs[i]["u2_rp_mm"] < step2_recs[i - 1]["u2_rp_mm"] - 1e-9 for i in range(1, len(step2_recs)))
    all_passed = all(r["pass"] for r in chron_records)
    raw_term_min = float(term_rec["raw_min_d"])
    raw_term_max = float(term_rec["raw_max_d"])
    raw_term_exact_0_1 = (raw_term_min >= 0.0) and (raw_term_max <= 1.0)
    raw_term_within_tol = (raw_term_min >= -acc["damage_feasibility_tolerance"]) and (
        raw_term_max <= 1.0 + acc["damage_feasibility_tolerance"]
    )
    m1_pass = (
        sta_info["completed_successfully"]
        and all_passed
        and raw_term_within_tol
        and term_rec["raw_max_d"] >= 0.5
        and term_rec["u2_rp_mm"] >= 0.056
    )

    out = {
        "stage": "M1_constrained_full_geometry_coarse_donor",
        "job_name": job,
        "classification": "PASS" if m1_pass else "FAIL",
        "completed_at_utc": ml.utc_now_iso(),
        "units": sl.PHYSICAL_UNITS,
        "provenance": {
            "uel_v3_r2_sha256": sl.compute_sha256(ml.UEL_V3_R2_PATH),
            "serialized_inp_sha256": val_meta["inp_sha256"],
            "orig_c0_mesh_sha256": sl.compute_sha256(ORIG_C0_INP),
            "terminal_donor_state_npz": out_npz,
            "terminal_donor_state_sha256": donor_state_sha256,
            "sta_sha256": sl.compute_sha256(sta_p),
            "fil_sha256": sl.compute_sha256(fil_p),
            "odb_sha256": sl.compute_sha256(odb_p) if os.path.isfile(odb_p) else None,
            "toolchain_verified": dc_res["toolchain"] if dc_res else None,
            "datacheck_strict_gate": dc_chk,
        },
        "dof_accounting_L0_DOF_ACCOUNTING_01": {
            "nominal_physical_nodal_unknowns_4_per_phase_node": 19248,
            "independent_free_mechanical_dofs": 9560,
            "dirichlet_prescribed_mechanical_dofs": 48,
            "eliminated_rp_equation_constraints": 16,
            "reference_point_nodes": 1,
            "actual_abq_dat_total_variables_in_model": dat_stats["total_variables_in_model"] or dc_stats["total_variables_in_model"],
            "actual_abq_msg_equations": msg_stats["msg_equations"],
        },
        "solver_resources_and_timing": {
            "datacheck_wrapper_wall_s": round(dc_res["wall_s"], 3) if dc_res else None,
            "solve_wrapper_wall_s": round(sl_res["wall_s"], 3) if sl_res else None,
            "abq_dc_cpu_s": dc_stats["abq_cpu_s"],
            "abq_solve_cpu_s": dat_stats["abq_cpu_s"],
            "abq_solve_wall_s": dat_stats["abq_wall_s"],
            "msg_memory_mb": msg_stats["msg_memory_mb"],
            "dat_memory_mb_est": dat_stats["memory_mb_est"] or dc_stats["memory_mb_est"],
            "msg_total_equil_iters": msg_stats["msg_total_iters"],
            "accepted_increments_total": len(chron_records),
            "step1_increments": sum(1 for r in chron_records if r["step"] == 1),
            "step2_riks_increments": len(step2_recs),
            "sta_unsuccessful_attempts_count": len(rejected_sta),
        },
        "fil_validation_L0_FIL_01": {
            "fil_increments_matched_to_sta": len(chron_records),
            "fil_missing_nodes_total": fil_missing_nodes_total,
            "max_fil_vs_dat_rp_u2_diff_mm": max_fil_vs_dat_rp_u2,
            "max_fil_vs_dat_rp_rf2_diff_kN": max_fil_vs_dat_rp_rf2,
            "max_fil_vs_snapshot_d_diff": max_fil_vs_snap_d,
            "max_fil_vs_snapshot_lam_diff": max_fil_vs_snap_lam,
            "max_audit_vs_snapshot_h_diff": max_h_audit_vs_snap,
            "fil_16digit_precision_verified": (max_fil_vs_snap_d <= 1e-12 and max_fil_vs_snap_lam <= 1e-12),
        },
        "summary_metrics": {
            "completed_successfully": sta_info["completed_successfully"],
            "all_increments_pass_strict_gates": all_passed,
            "peak_rf2_kN": peak_rec["rf2_rp_kN"],
            "peak_at_u2_mm": peak_rec["u2_rp_mm"],
            "peak_at_step_inc": [peak_rec["step"], peak_rec["increment"]],
            "terminal_step_inc": [term_rec["step"], term_rec["increment"]],
            "terminal_u2_mm": term_rec["u2_rp_mm"],
            "terminal_rf2_kN": term_rec["rf2_rp_kN"],
            "terminal_lpf_sta": term_rec["sta_lpf"],
            "terminal_lpf_fil": term_rec["fil_lpf"],
            "displacement_reversal_observed_in_riks": has_reversal,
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
            "k0_bound_semantics_01_audit": {
                "total_next_bound_adjustments_below_lb": sum(r["bound_adjustments_below_lb"] for r in chron_records),
                "total_next_bound_adjustments_above_ub": sum(r["bound_adjustments_above_ub"] for r in chron_records),
                "max_next_bound_adjustment_mag": max(r["max_bound_adjustment_mag"] for r in chron_records),
            },
            "terminal_raw_admissibility": {
                "raw_min_d": raw_term_min,
                "raw_max_d": raw_term_max,
                "count_below_0": term_rec["count_d_below_0"],
                "count_above_1": term_rec["count_d_above_1"],
                "exact_0_1_admissible": raw_term_exact_0_1,
                "within_feasibility_tol": raw_term_within_tol,
                "m2_exact_raw_eligibility": "ELIGIBLE_EXACT_RAW_0_1" if raw_term_exact_0_1 else (
                    "WITHIN_SOLVER_TOL_ONLY_HOLD_M2_FOR_REVIEW" if raw_term_within_tol else "INADMISSIBLE_HOLD_M2"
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
        "common_state_comparison_against_K2": {
            "initial_stiffness_M1_kN_per_mm": stiff_l1,
            "initial_stiffness_K2_kN_per_mm": stiff_k2,
            "initial_stiffness_diff_pct": 100.0 * (stiff_l1 - stiff_k2) / stiff_k2,
            "common_u2_00500mm_rf2_M1_kN": rec_005["rf2_rp_kN"],
            "common_u2_00500mm_rf2_K2_kN": float(k2_005["rf2_kN"]),
            "common_u2_00500mm_rf2_diff_pct": 100.0 * (rec_005["rf2_rp_kN"] - float(k2_005["rf2_kN"])) / float(k2_005["rf2_kN"]),
            "peak_rf2_M1_kN": peak_rec["rf2_rp_kN"],
            "peak_u2_M1_mm": peak_rec["u2_rp_mm"],
            "peak_rf2_K2_kN": k2_term["repro_peak_rf2_kN"],
            "peak_rf2_diff_pct": 100.0 * (peak_rec["rf2_rp_kN"] - k2_term["repro_peak_rf2_kN"]) / k2_term["repro_peak_rf2_kN"],
            "terminal_u2_M1_mm_prospective_00575": term_rec["u2_rp_mm"],
            "terminal_u2_K2_mm_historical_00561": k2_term["repro_terminal_u2_mm"],
            "raw_d_range_M1": [raw_term_min, raw_term_max],
            "raw_d_range_K2": [k2["authentic_nodal_u3_audit"]["raw_u3_min"], k2["authentic_nodal_u3_audit"]["raw_u3_max"]],
            "k2_nodes_outside_0_1": k2["authentic_nodal_u3_audit"]["count_u3_below_zero"] + k2["authentic_nodal_u3_audit"]["count_u3_above_one"],
            "m1_nodes_outside_0_1": term_rec["count_d_below_0"] + term_rec["count_d_above_1"],
            "abq_solve_cpu_M1_s": dat_stats["abq_cpu_s"],
            "abq_solve_cpu_K2_s": k2["timing"]["abq_solve_cpu_s"],
            "comparison_note": "Common-state comparisons evaluated at u2=0.0500 mm and peak force; M1 terminal 0.0575 mm vs K2 terminal 0.05611 mm are separate physical endpoints. Differences reflect combined coupled residual, same-state history, and nodal constraints simultaneously.",
        },
        "chronological_summary_csv": "results/validation/evidence_stage_m_package306/m1_c0_constr/" + job + "_chronological_audit.csv",
    }

    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)

    print("============================================================")
    print("M1 RESULT:", out["classification"])
    print("  Accepted incs:", len(chron_records), "(Step1:", out["solver_resources_and_timing"]["step1_increments"], "Step2 RIKS:", len(step2_recs), "Cutbacks:", len(rejected_sta), ")")
    print("  Equations (msg):", msg_stats["msg_equations"], "| Total vars (dat):", out["dof_accounting_L0_DOF_ACCOUNTING_01"]["actual_abq_dat_total_variables_in_model"], "| CPU:", dat_stats["abq_cpu_s"], "s")
    print("  Peak RF2: %.6f kN @ u2=%.6f mm (K2: %.6f kN)" % (peak_rec["rf2_rp_kN"], peak_rec["u2_rp_mm"], k2_term["repro_peak_rf2_kN"]))
    print("  Terminal: S%d I%d u2=%.8f mm RF2=%.6f kN tip_x=%.3f mm (n_d>=0.5: %d)" % (
        term_rec["step"], term_rec["increment"], term_rec["u2_rp_mm"], term_rec["rf2_rp_kN"], term_rec["tip_x_mm"], term_rec["count_nodes_d_ge_05"]
    ))
    print("  Raw terminal d range: [%.9e, %.9f] (<0: %d, >1: %d) -> %s" % (
        raw_term_min, raw_term_max, term_rec["count_d_below_0"], term_rec["count_d_above_1"],
        out["summary_metrics"]["terminal_raw_admissibility"]["m2_exact_raw_eligibility"]
    ))
    print("  Max residuals: mech_free=%.3e kN, dirichlet=%.3e kN, rp_coup=%.3e kN, stat=%.3e kN*mm, phi=%.3e kN*mm, feas=%.3e" % (
        out["summary_metrics"]["max_free_mech_residual_kN"],
        out["summary_metrics"]["max_dirichlet_rf_residual_kN"],
        out["summary_metrics"]["max_rp_coupling_residual_kN"],
        out["summary_metrics"]["max_stationarity_inf_kNmm"],
        out["summary_metrics"]["max_phi_inf_kNmm"],
        out["summary_metrics"]["max_feasibility_violation"],
    ))
    print("  .fil cross-check: vs .dat RP (u2=%.3e, rf2=%.3e) | vs snapshot (d=%.3e, lam=%.3e, H=%.3e)" % (
        max_fil_vs_dat_rp_u2, max_fil_vs_dat_rp_rf2, max_fil_vs_snap_d, max_fil_vs_snap_lam, max_h_audit_vs_snap
    ))
    print("  Energies (J = kN*mm): W_ext=%.6f, E_el=%.6f, E_fr=%.6f, E_tot=%.6f, gap=%.6f (%.2f%%)" % (
        term_rec["w_ext_cum_kNmm"], term_rec["e_elas_kNmm"], term_rec["e_frac_kNmm"], term_rec["e_total_kNmm"],
        term_rec["energy_gap_w_minus_etot_kNmm"], out["summary_metrics"]["terminal_energies_kNmm"]["gap_pct_of_w_ext"],
    ))
    print("============================================================")


if __name__ == "__main__":
    main()
