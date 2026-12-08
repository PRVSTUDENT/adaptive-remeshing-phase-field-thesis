# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_stage_n1_c0_constr.py
==================================================
Stage N1: Full-Geometry Constrained Case 3 Coarse Donor (PK_C3_STAGE_N1_C0_CONSTR)
implementing ALL frozen Stage N0/N1 requirements from Package 307 and Muse Stage M
review HND-METHODC-CASE3-STAGEM-LOCAL-20261208-001:
  - Fail-closed N0-LICENSE-01 check BEFORE any reservation or Abaqus launch;
  - 16-digit high-precision serialization (Package 306 write_case3_full_scale_v3_r2_deck_hp);
  - N0-DECK-01 strict serialized-deck audit (NaN/Inf, duplicates, SVARS(4), <=1e-12 mm);
  - Separate Stage N once-only reservation ledger (0 HPC, cumulative PBS 113 preserved);
  - N0-DATACHECK-01 fail-closed fresh DAT+MSG gate;
  - N0-WATCHDOG-01 accepted-increment-only 2h inactivity / 8h wall cap;
  - N1-ENDPOINT-01 (0.0575 mm prescribed target, rejecting premature stop / max-inc);
  - N1-RAW-BOUNDS-01 (independent exact raw [0.0, 1.0] N2 authorization gate);
  - Matched-displacement comparison vs historical K2 (u2=0.0500 mm, peak, u2=0.05611 mm);
  - Signed chronological external-work and internal-energy accounting (kN*mm = J).

CLI modes:
  --preflight-only : Pure offline N0 preflight + full-scale HP N1 deck build & N0-DECK-01
                     verification (0 Abaqus runs, 0 ledger reservations). Writes
                     results/validation/case3_stage_n0_preflight_report.json.
  --execute        : Enforces N0-LICENSE-01 fail-closed (exit 3 if blocked, 0 Abaqus runs).
                     When a legitimately authorized Abaqus license is supplied, runs 1 DC
                     + 1 1-CPU sequential solve and full chronological audit.
  --audit-only     : Re-audits an existing N1 run directory without invoking Abaqus.
"""

from __future__ import division, print_function

import argparse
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
PKG307_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale")
ORIG_C0_INP = r"D:\mc3_local\full_run\PK_METHOD_C_CASE3_COARSE_JOB1.inp"
EVID_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n_package307", "n1_c0_constr")
OUT_PREFLIGHT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_n0_preflight_report.json")
OUT_N1_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_n1_c0_constr.json")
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


sn = _load("run_n1_pkg307_preflight", os.path.join(PKG307_DIR, "stage_n_preflight_and_transfer.py"))
sl = sn.sl
ml = sn.ml
v3r2 = sl.v3r2


def parse_abq_dat_metrics(dat_path):
    info = {"total_variables_in_model": None, "abq_cpu_s": None, "abq_wall_s": None, "memory_mb_est": None}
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


def run_preflight_only(orig_c0_inp=ORIG_C0_INP, msg_sample=None, stdout_sample=None, out_json=OUT_PREFLIGHT_JSON, check_toolchain=True):
    rep = sn.run_stage_n0_preflight_audit(
        orig_c0_inp=orig_c0_inp,
        msg_sample_path=msg_sample or sn.DEFAULT_M1_MSG_SAMPLE,
        stdout_sample_path=stdout_sample or sn.DEFAULT_M1_STDOUT_SAMPLE,
        check_toolchain=check_toolchain,
    )
    os.makedirs(os.path.dirname(out_json), exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(rep, fh, indent=2)
    print("[N0 PREFLIGHT] overall_status=%s | non_license_ok=%s | licensed=%s | inp_sha256=%s | max_dx=%.3e | max_dy=%.3e" % (
        rep["overall_status"],
        rep["non_license_n0_preflight_pass"],
        rep["license_entitlement_N0_LICENSE_01"]["licensed_execution_authorized"],
        rep["full_scale_n1_deck_audit_N0_DECK_01"]["validation"]["inp_sha256"],
        rep["full_scale_n1_deck_audit_N0_DECK_01"]["validation"]["max_dx_mm"],
        rep["full_scale_n1_deck_audit_N0_DECK_01"]["validation"]["max_dy_mm"],
    ), flush=True)
    return rep


def audit_completed_stage_n1(run_dir, job, inp_p, dc_dir, dc_job, dc_res=None, sl_res=None, dc_chk=None, out_json=OUT_N1_JSON):
    crit_all = json.load(open(sn.STAGE_N_CRITERIA_PATH, "r", encoding="utf-8"))
    crit = crit_all["N1_constrained_coarse_donor"]
    acc = crit["acceptance_thresholds"]
    end_rule = crit["endpoint_acceptance_rule_N1_ENDPOINT_01"]

    mesh = sl.parse_case3_mesh_and_sets_from_inp(ORIG_C0_INP)
    nodes, quads, tris, nsets = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"]
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    props_mat = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
    h_zero = {(e, g): 0.0 for e in quads for g in range(1, 5)}
    h_zero.update({(e, 1): 0.0 for e in tris})
    lb0 = {n: 0.0 for n in phase_nids}
    ub1 = {n: 1.0 for n in phase_nids}

    val_meta = sn.validate_serialized_stage_n_deck_strict(inp_p, expected_n_phys=4671, expected_n_u5=4812, max_coord_err=1.0e-12)

    dat_p = os.path.join(run_dir, job + ".dat")
    dc_dat_p = os.path.join(dc_dir, dc_job + ".dat")
    msg_p = os.path.join(run_dir, job + ".msg")
    sta_p = os.path.join(run_dir, job + ".sta")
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
    dat_rp_blocks = {(b["step"], b["increment"]): b["values"] for b in v3r2.parse_all_node_print_blocks_from_dat(dat_p, ("U1", "U2", "RF1", "RF2"))}

    fil_incs = sl.parse_ascii_fil_nodal_u_rf(fil_p)
    fil_by_key = {(inc["step"], inc["increment"]): inc for inc in fil_incs if inc["step"] is not None}

    snap_commits_by_key = {}
    if os.path.isfile(snap_p):
        with open(snap_p, "r", encoding="utf-8") as sf:
            for row in csv.DictReader(sf):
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

    for sta_r in accepted_sta:
        key = (int(sta_r["step"]), int(sta_r["increment"]))
        if key not in fil_by_key:
            raise RuntimeError("L0-FIL-01 fail-closed: accepted increment %s missing from .fil" % (key,))
        finc = fil_by_key[key]
        u_by_nid, rf_by_nid, d_by_nid, lam_by_nid = {}, {}, {}, {}
        for nid in nodes:
            if nid not in finc["U"] or len(finc["U"][nid]) < 2:
                raise RuntimeError("L0-FIL-01 fail-closed: missing U record for node %d at %s" % (nid, key))
            uvals = finc["U"][nid]
            u_by_nid[nid] = [float(uvals[0]), float(uvals[1])]
            if nid in lb_cur:
                if len(uvals) < 4:
                    raise RuntimeError("L0-FIL-01 fail-closed: missing phase/lam DOF for node %d at %s" % (nid, key))
                d_by_nid[nid] = float(uvals[2])
                lam_by_nid[nid] = float(uvals[3])
            if nid in finc["RF"]:
                rf_by_nid[nid] = (float(finc["RF"][nid][0]), float(finc["RF"][nid][1]))
            else:
                if nid == rp_nid or nid in lower_set or nid in upper_set:
                    raise RuntimeError("L0-FIL-01 fail-closed: constrained node %d missing RF at %s" % (nid, key))
                rf_by_nid[nid] = (0.0, 0.0)

        if key in dat_rp_blocks and rp_nid in dat_rp_blocks[key]:
            max_fil_vs_dat_rp_u2 = max(max_fil_vs_dat_rp_u2, abs(u_by_nid[rp_nid][1] - dat_rp_blocks[key][rp_nid]["U2"]))
            max_fil_vs_dat_rp_rf2 = max(max_fil_vs_dat_rp_rf2, abs(rf_by_nid[rp_nid][1] - dat_rp_blocks[key][rp_nid]["RF2"]))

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
            max_fil_vs_snap_d = max(max_fil_vs_snap_d, max(abs(d_by_nid[n] - sb["d_comm"][n]) for n in phase_nids))
            max_fil_vs_snap_lam = max(max_fil_vs_snap_lam, max(abs(lam_by_nid[n] - sb["lam_comm"][n]) for n in phase_nids))
            max_h_audit_vs_snap = max(max_h_audit_vs_snap, max(abs(aud["h_trial"][gk] - sb["h_comm"][gk]) for gk in aud["h_trial"]))

        u2_cur = aud["u2_rp_mm"]
        rf2_cur = aud["rf2_rp_kN"]
        # Signed chronological external work (preserves RIKS displacement reversals)
        w_ext_cum += 0.5 * (prev_rf2 + rf2_cur) * (u2_cur - prev_u2)
        prev_u2, prev_rf2 = u2_cur, rf2_cur

        eng_r = eng_rows.get(key, {})
        u5_r = u5_rows.get(key, {})
        tip_info = extract_crack_tip(d_by_nid, nodes, thresh=0.5)
        chron_records.append({
            "step": key[0],
            "increment": key[1],
            "sta_step_time": sta_r["step_time"],
            "sta_total_time": sta_r["total_time"],
            "sta_lpf": sta_r["lpf"],
            "fil_lpf": finc["lpf"],
            "u2_rp_mm": u2_cur,
            "rf2_rp_kN": rf2_cur,
            "w_ext_cum_kNmm": w_ext_cum,
            "e_elas_kNmm": aud["e_elas_kNmm"],
            "e_frac_kNmm": aud["e_frac_kNmm"],
            "e_total_kNmm": aud["e_total_kNmm"],
            "energy_gap_w_minus_etot_kNmm": w_ext_cum - aud["e_total_kNmm"],
            "max_free_mech_residual_kN": aud["max_free_mech_residual_kN"],
            "max_dirichlet_rf_residual_kN": aud["max_dirichlet_rf_residual_kN"],
            "rp_coupling_residual_kN": aud["rp_coupling_residual_kN"],
            "mpc_kinematic_err_mm": aud["mpc_kinematic_err_mm"],
            "stationarity_inf_kNmm": aud["stationarity_inf_kNmm"],
            "phi_inf_kNmm": aud["phi_inf_kNmm"],
            "feasibility_violation": aud["feasibility_violation"],
            "raw_min_d": aud["raw_min_d"],
            "raw_max_d": aud["raw_max_d"],
            "count_d_below_0": aud["count_d_below_0"],
            "count_d_above_1": aud["count_d_above_1"],
            "min_dd_vs_prev": aud["min_dd_vs_prev"],
            "tip_x_mm": tip_info["tip_x_mm"],
            "tip_y_mm": tip_info["tip_y_mm"],
            "count_nodes_d_ge_05": tip_info["count_nodes_ge_thresh"],
            "uel_max_rd": u5_r.get("max_rd"),
            "uel_max_phi": u5_r.get("max_phi"),
            "pass": aud["pass"],
        })
        h_prev = aud["h_trial"]
        lb_cur = aud["next_lb_by_nid"]
        d_prev = d_by_nid

    term_rec = chron_records[-1]
    term_fil = fil_by_key[(term_rec["step"], term_rec["increment"])]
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

    step2_recs = [r for r in chron_records if r["step"] == 2]
    all_passed = all(r["pass"] for r in chron_records)
    elig = sn.evaluate_n1_donor_eligibility(
        completed_successfully=sta_info["completed_successfully"],
        all_increments_pass_strict_gates=all_passed,
        chron_u2_step2=[r["u2_rp_mm"] for r in step2_recs],
        raw_term_min_d=float(term_rec["raw_min_d"]),
        raw_term_max_d=float(term_rec["raw_max_d"]),
        step2_max_inc_limit=250,
        target_u2_mm=end_rule["target_u2_mm"],
        endpoint_tol_mm=end_rule["tolerance_mm"],
        feas_tol=acc["damage_feasibility_tolerance"],
        min_damage_for_driver=acc["maximum_damage_required_for_damage_driver"],
    )

    # Matched-state comparison against authentic K2 (at u2=0.0500, peak, AND matched u2=0.05611 mm)
    k2 = json.load(open(OUT_K2_JSON, "r", encoding="utf-8"))
    k2_term = k2["historical_reproduction_parity"]
    k2_rows = list(csv.DictReader(open(K2_CHRON_CSV, "r", encoding="utf-8")))
    rec_005 = min(chron_records, key=lambda r: abs(r["u2_rp_mm"] - 0.05))
    k2_005 = [r for r in k2_rows if int(r["step"]) == 1 and int(r["increment"]) == 50][0]
    k2_term_u2 = float(k2_term["repro_terminal_u2_mm"])
    rec_k2_match = min(chron_records, key=lambda r: abs(r["u2_rp_mm"] - k2_term_u2))
    peak_rec = max(chron_records, key=lambda r: r["rf2_rp_kN"])

    os.makedirs(EVID_DIR, exist_ok=True)
    chron_csv_p = os.path.join(EVID_DIR, job + "_chronological_audit.csv")
    with open(chron_csv_p, "w", encoding="utf-8", newline="") as cf:
        w = csv.DictWriter(cf, fieldnames=list(chron_records[0].keys()))
        w.writeheader()
        w.writerows(chron_records)

    out = {
        "stage": "N1_constrained_full_geometry_coarse_donor",
        "job_name": job,
        "donor_source_class": "STAGE_N1_CONSTRAINED_AUTHENTIC",
        "classification": "PASS_N2_ELIGIBLE" if elig["n2_authorized_exact_raw"] else (
            "PASS_COUPLED_HOLD_N2_RAW_BOUNDS" if elig["n1_coupled_pass"] else "FAIL_HOLD_N2"
        ),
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
            "datacheck_strict_v2": dc_chk,
        },
        "donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS": elig,
        "solver_resources_and_timing": {
            "abq_dc_cpu_s": dc_stats["abq_cpu_s"],
            "abq_solve_cpu_s": dat_stats["abq_cpu_s"],
            "abq_solve_wall_s": dat_stats["abq_wall_s"],
            "msg_equations": msg_stats["msg_equations"],
            "msg_memory_mb": msg_stats["msg_memory_mb"],
            "msg_total_equil_iters": msg_stats["msg_total_iters"],
            "accepted_increments_total": len(chron_records),
            "step2_riks_increments": len(step2_recs),
            "sta_unsuccessful_attempts_count": len(rejected_sta),
        },
        "fil_validation_L0_FIL_01": {
            "max_fil_vs_dat_rp_u2_diff_mm": max_fil_vs_dat_rp_u2,
            "max_fil_vs_dat_rp_rf2_diff_kN": max_fil_vs_dat_rp_rf2,
            "max_fil_vs_snapshot_d_diff": max_fil_vs_snap_d,
            "max_fil_vs_snapshot_lam_diff": max_fil_vs_snap_lam,
            "max_audit_vs_snapshot_h_diff": max_h_audit_vs_snap,
        },
        "matched_state_comparison_against_K2": {
            "common_u2_00500mm_rf2_N1_kN": rec_005["rf2_rp_kN"],
            "common_u2_00500mm_rf2_K2_kN": float(k2_005["rf2_kN"]),
            "matched_k2_terminal_u2_mm": k2_term_u2,
            "nearest_N1_u2_to_k2_term_mm": rec_k2_match["u2_rp_mm"],
            "nearest_N1_rf2_at_k2_term_kN": rec_k2_match["rf2_rp_kN"],
            "k2_terminal_rf2_kN": float(k2_term["repro_terminal_rf2_kN"]),
            "peak_rf2_N1_kN": peak_rec["rf2_rp_kN"],
            "peak_rf2_K2_kN": float(k2_term["repro_peak_rf2_kN"]),
        },
        "terminal_summary": term_rec,
    }
    os.makedirs(os.path.dirname(out_json), exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    return out


def execute_stage_n1(license_msg_sample=None, license_stdout_sample=None, authorized_org_patterns=None):
    # FAIL-CLOSED N0-LICENSE-01 BEFORE ANY RESERVATION OR ABAQUS LAUNCH
    lic = sn.verify_abaqus_license_entitlement_preflight(
        msg_sample_path=license_msg_sample or sn.DEFAULT_M1_MSG_SAMPLE,
        stdout_sample_path=license_stdout_sample or sn.DEFAULT_M1_STDOUT_SAMPLE,
        authorized_org_patterns=authorized_org_patterns,
    )
    if not lic["licensed_execution_authorized"]:
        print("[N1] HALTED BEFORE RESERVATION / EXECUTION (%s): %s" % (lic["code"], "; ".join(lic["reasons"])), flush=True)
        return {"status": "BLOCKED_N0_LICENSE_01", "license_preflight": lic, "reservations_created": 0, "abaqus_launches": 0}

    crit_all = json.load(open(sn.STAGE_N_CRITERIA_PATH, "r", encoding="utf-8"))
    crit = crit_all["N1_constrained_coarse_donor"]
    job = crit["job_name"]
    run_dir = crit["run_dir"]
    dc_dir = os.path.join(run_dir, "dc")
    os.makedirs(dc_dir, exist_ok=True)

    pref = run_preflight_only(
        msg_sample=license_msg_sample,
        stdout_sample=license_stdout_sample,
        check_toolchain=True,
    )
    if not pref["ready_for_live_execution"]:
        raise RuntimeError("Stage N0 preflight failed: %s" % pref["overall_status"])

    inp_p = pref["full_scale_n1_deck_audit_N0_DECK_01"]["staged_n1_inp_path"]
    inp_sha = pref["full_scale_n1_deck_audit_N0_DECK_01"]["validation"]["inp_sha256"]
    dc_job = job + "_DC"
    dc_dat_p = os.path.join(dc_dir, dc_job + ".dat")
    dc_msg_p = os.path.join(dc_dir, dc_job + ".msg")
    dc_log_p = os.path.join(dc_dir, dc_job + "_wrapper_stdout.log")
    sl_log_p = os.path.join(run_dir, job + "_wrapper_stdout.log")
    sta_p = os.path.join(run_dir, job + ".sta")

    shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
    shutil.copy2(ml.UEL_V3_R2_PATH, os.path.join(run_dir, "f42_mixed_uel_v3_r2.for"))
    shutil.copy2(ml.UEL_V3_R2_PATH, os.path.join(dc_dir, "f42_mixed_uel_v3_r2.for"))
    for d in (run_dir, dc_dir):
        with open(os.path.join(d, "abaqus_v6.env"), "w", encoding="utf-8") as ef:
            ef.write("ask_delete = OFF\n")

    sn.reserve_stage_n_execution_once(sn.STAGE_N_LEDGER_PATH, "N1_DC", {
        "job_name": dc_job, "inp_sha256": inp_sha, "uel_sha256": ml.EXPECTED_UEL_V3_R2_SHA256,
    })
    dc_res = sn.run_abaqus_stage_n_monitored(
        dc_dir,
        ["job=" + dc_job, "input=" + job, "user=f42_mixed_uel_v3_r2", "datacheck", "interactive", "ask_delete=OFF"],
        stdout_log_path=dc_log_p,
        license_msg_sample_path=license_msg_sample or sn.DEFAULT_M1_MSG_SAMPLE,
        license_stdout_sample_path=license_stdout_sample or sn.DEFAULT_M1_STDOUT_SAMPLE,
        authorized_org_patterns=authorized_org_patterns,
        total_wall_limit_s=3600.0,
        is_datacheck=True,
    )
    dc_chk = sn.validate_datacheck_completed_strict_v2(
        dc_res["returncode"], dc_res["stdout"], dc_dat_p, dc_msg_p, dc_job,
        min_mtime_epoch=dc_res["launch_epoch"], timed_out_reason=dc_res["timed_out_reason"],
    )
    ml.update_local_reservation_status(sn.STAGE_N_LEDGER_PATH, "N1_DC", {
        "status": "PASS" if dc_chk["passed"] else "FAIL_DATACHECK_NO_RETRY",
        "wall_s": round(dc_res["wall_s"], 3),
        "gate_v2": dc_chk,
    })
    if not dc_chk["passed"]:
        print("[N1] FAIL_DATACHECK_NO_RETRY (0 solves launched): %r" % (dc_chk,), flush=True)
        return {"status": "FAIL_DATACHECK_NO_RETRY", "dc_chk": dc_chk}

    sn.reserve_stage_n_execution_once(sn.STAGE_N_LEDGER_PATH, "N1_SOLVE", {
        "job_name": job, "inp_sha256": inp_sha, "uel_sha256": ml.EXPECTED_UEL_V3_R2_SHA256,
    })
    sl_res = sn.run_abaqus_stage_n_monitored(
        run_dir,
        ["job=" + job, "user=f42_mixed_uel_v3_r2", "cpus=1", "interactive", "ask_delete=OFF"],
        stdout_log_path=sl_log_p,
        license_msg_sample_path=license_msg_sample or sn.DEFAULT_M1_MSG_SAMPLE,
        license_stdout_sample_path=license_stdout_sample or sn.DEFAULT_M1_STDOUT_SAMPLE,
        authorized_org_patterns=authorized_org_patterns,
        sta_path=sta_p,
        inactivity_limit_s=7200.0,
        total_wall_limit_s=28800.0,
        is_datacheck=False,
    )
    ml.update_local_reservation_status(sn.STAGE_N_LEDGER_PATH, "N1_SOLVE", {
        "status": "FINISHED_RC_%d" % sl_res["returncode"],
        "wall_s": round(sl_res["wall_s"], 3),
        "timed_out_reason": sl_res["timed_out_reason"],
        "accepted_increments_observed": sl_res["accepted_increments_observed"],
    })
    return audit_completed_stage_n1(run_dir, job, inp_p, dc_dir, dc_job, dc_res=dc_res, sl_res=sl_res, dc_chk=dc_chk)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Stage N1 constrained Case 3 donor runner (Package 307)")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight-only", action="store_true", help="Pure offline N0 preflight + full-scale N1 HP deck validation (0 Abaqus runs)")
    mode.add_argument("--execute", action="store_true", help="Execute N1 (fail-closed on N0-LICENSE-01)")
    mode.add_argument("--audit-only", action="store_true", help="Audit an existing completed N1 run dir")
    ap.add_argument("--license-msg", default=None)
    ap.add_argument("--license-stdout", default=None)
    ap.add_argument("--skip-toolchain-check", action="store_true")
    args = ap.parse_args(argv)

    if args.preflight_only:
        rep = run_preflight_only(
            msg_sample=args.license_msg,
            stdout_sample=args.license_stdout,
            check_toolchain=(not args.skip_toolchain_check),
        )
        return 0 if rep["non_license_n0_preflight_pass"] else 1
    if args.execute:
        res = execute_stage_n1(license_msg_sample=args.license_msg, license_stdout_sample=args.license_stdout)
        if res.get("status") == "BLOCKED_N0_LICENSE_01":
            return 3
        return 0 if res.get("classification", "").startswith("PASS") else 2
    if args.audit_only:
        crit = json.load(open(sn.STAGE_N_CRITERIA_PATH, "r", encoding="utf-8"))["N1_constrained_coarse_donor"]
        job = crit["job_name"]
        run_dir = crit["run_dir"]
        res = audit_completed_stage_n1(run_dir, job, os.path.join(run_dir, job + ".inp"), os.path.join(run_dir, "dc"), job + "_DC")
        return 0 if res.get("classification", "").startswith("PASS") else 2
    return 1


if __name__ == "__main__":
    sys.exit(main())
