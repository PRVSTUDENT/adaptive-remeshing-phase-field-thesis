# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_stage_k1_cutback_rollback.py
=========================================================
Stage K1: Authentic Abaqus Cutback & Lossless Array-Level Rollback Probe
(max 1 datacheck + max 1 1-CPU serial solve, automatic_retry=false)
using isolated Package 304 (f42_mixed_uel_v3_r2.for).

Preserves historical failed J3 files untouched under separate job identity
PK_C3_STAGE_K1_CUTBACK_ROLLBACK.
"""

from __future__ import division, print_function

import importlib.util
import json
import os
import shutil
import sys

import numpy as np

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG304_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "304_method_c_case3_uel_v3_r2")
J1_SCRIPT = os.path.join(REPO_ROOT, "scripts", "validation", "run_case3_stage_j1_static_probe.py")


def _load_mod(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


v3r2 = _load_mod("stage_k1_pkg304", os.path.join(PKG304_DIR, "case3_uel_v3_r2.py"))
j1 = _load_mod("stage_k1_j1_helpers", J1_SCRIPT)

NODES = j1.NODES
QUADS = j1.QUADS
TRIS = j1.TRIS
PROPS_MAT = j1.PROPS_MAT
H_ZERO = {k: 0.0 for k in j1.H_INIT}
LB_RIKS = np.array([0.40, 0.35, 0.05, 0.40, 0.25, 0.05, 0.05, 0.05, 0.05], dtype=np.float64)
LB_RIKS_MAP = {nid: float(LB_RIKS[nid - 1]) for nid in range(1, 10)}
UB_MAP = {nid: 1.0 for nid in range(1, 10)}

RUN_BASE = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "stage_k_package304")
EVID_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_k_package304")
OUT_K1_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_k1_cutback_rollback.json")


def _common_outputs():
    return [
        "*OUTPUT, FIELD, FREQUENCY=1\n*NODE OUTPUT\nU, UR, RF, RM\n*ELEMENT OUTPUT, ELSET=umatelem\nS, SDV",
        "*NODE PRINT, FREQ=1, SUMMARY=NO\nU1, U2",
        "*NODE PRINT, FREQ=1, SUMMARY=NO\nU3, UR1",
        "*NODE PRINT, FREQ=1, SUMMARY=NO\nRF1, RF2",
    ]


def main():
    audit_only = "--audit-only" in sys.argv[1:]
    crit = json.load(open(v3r2.CRITERIA_PATH, "r", encoding="utf-8"))["K1_authentic_Abaqus_cutback_and_array_rollback"]

    job = "PK_C3_STAGE_K1_CUTBACK_ROLLBACK"
    wdir = os.path.join(RUN_BASE, "k1_cutback_rollback")
    dc_dir = os.path.join(wdir, "dc")
    os.makedirs(dc_dir, exist_ok=True)
    inp_p = os.path.join(wdir, job + ".inp")
    dc_dat_p = os.path.join(dc_dir, job + "_DC.dat")

    step_lines = [
        "*STEP, NAME=HOLD_PRE_0005, NLGEOM=NO, INC=20, UNSYMM=YES",
        "*STATIC\n1.0, 1.0, 1.0E-06, 1.0",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT\n1.0E-08, 1.0E-08",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION\n1.0E-08, 1.0E-08",
        "*BOUNDARY\nN_BOT, 1, 2, 0.0\nN_SIDES, 1, 1, 0.0\nN_TOP, 2, 2, 0.0050000000",
        *_common_outputs(),
        "*END STEP",
        "*STEP, NAME=JUMP_CUTBACK_0080, NLGEOM=NO, INC=60, UNSYMM=YES",
        "*STATIC\n1.0, 1.0, 1.0E-06, 1.0",
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION\n3, 4, 4, 4, 4, 5, , 10",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT\n1.0E-08, 1.0E-08",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION\n1.0E-08, 1.0E-08",
        "*BOUNDARY, OP=NEW\nN_BOT, 1, 2, 0.0\nN_SIDES, 1, 1, 0.0\nN_TOP, 2, 2, 0.0800000000",
        *_common_outputs(),
        "*END STEP",
    ]

    dc_w = 0.0
    sl_w = 0.0
    topo_meta = None
    if not audit_only:
        meta = v3r2.write_small_uel_v3_r2_probe_deck(
            inp_p, NODES, QUADS, TRIS, PROPS_MAT, H_ZERO, step_lines,
            lb_vec=LB_RIKS, ub_vec=np.ones(9), pen_c=1.0,
            commit_stat_tol=1.0e-7, commit_feas_tol=1.0e-9, snapshot_flag=1,
        )
        topo_meta = meta["topology"]
        # Pre-datacheck validation of controls line (I_0 >= 3)
        inp_txt = open(inp_p, "r", encoding="utf-8").read()
        assert "3, 4, 4, 4, 4, 5, , 10" in inp_txt, "Corrected TIME INCREMENTATION controls missing"

        shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
        shutil.copy2(v3r2.UEL_V3_R2_PATH, os.path.join(wdir, "f42_mixed_uel_v3_r2.for"))
        shutil.copy2(v3r2.UEL_V3_R2_PATH, os.path.join(dc_dir, "f42_mixed_uel_v3_r2.for"))
        for d in (wdir, dc_dir):
            with open(os.path.join(d, "abaqus_v6.env"), "w", encoding="utf-8") as ef:
                ef.write("ask_delete = OFF\n")

        dc_rc, dc_w, dc_out = j1.run_abaqus_cmd(
            dc_dir, ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel_v3_r2", "datacheck", "interactive", "ask_delete=OFF"]
        )
        dc_dat_txt = open(dc_dat_p, "r", encoding="utf-8", errors="replace").read() if os.path.isfile(dc_dat_p) else ""
        assert dc_rc == 0 and "***ERROR" not in dc_dat_txt and "FATAL ERRORS" not in dc_dat_txt, (
            "K1 datacheck failed (NO automatic retry):\n%s\n%s" % (dc_out[-800:], dc_dat_txt[-1200:])
        )

        sl_rc, sl_w, sl_out = j1.run_abaqus_cmd(
            wdir, ["job=" + job, "user=f42_mixed_uel_v3_r2", "cpus=1", "interactive", "ask_delete=OFF"]
        )

    sta_p = os.path.join(wdir, job + ".sta")
    sta_info = v3r2.parse_authoritative_sta_rows(sta_p)
    z_u12 = j1.extract_odb_zero_u12_nids(os.path.join(wdir, job + ".odb"))
    audit = v3r2.audit_chronological_v3_run(
        wdir, job, NODES, QUADS, TRIS, PROPS_MAT, H_ZERO, LB_RIKS_MAP, UB_MAP,
        stat_tol=crit["phase_stationarity_inf_max_kNmm"],
        phi_tol=crit["projection_residual_inf_max_kNmm"],
        mech_tol=crit["mechanical_equilibrium_inf_max_kN"],
        feas_tol=crit["STATIC_damage_feasibility_tolerance"],
        free_mech_dofs_fn=j1.free_mech_mask_9node,
        pen_c=1.0,
        is_riks=False,
        require_completed=True,
        verified_zero_u12_nids_by_key=z_u12,
    )

    # Full 18-DOF mechanical equilibrium check at every accepted increment
    dat_p = os.path.join(wdir, job + ".dat")
    u12_blks = {(b["step"], b["increment"]): b["values"] for b in v3r2.parse_all_node_print_blocks_from_dat(dat_p, ("U1", "U2"))}
    rf_blks = {(b["step"], b["increment"]): b["values"] for b in v3r2.parse_all_node_print_blocks_from_dat(dat_p, ("RF1", "RF2"))}
    h_ref = dict(H_ZERO)
    max_eq18 = 0.0
    for rec in audit["increments"]:
        key = (rec["step"], rec["increment"])
        u_by_nid = {n: ([u12_blks[key][n]["U1"], u12_blks[key][n]["U2"]] if n in u12_blks[key] else [0.0, 0.0]) for n in sorted(NODES)}
        asm = v3r2.assemble_combined_system_residuals(
            NODES, QUADS, TRIS, PROPS_MAT, u_by_nid, rec["d_by_nid"], h_ref, rec["lb_used"], UB_MAP, rec["lam_by_nid"], pen_c=1.0
        )
        rf_vec = np.array([val for n in sorted(NODES) for val in (rf_blks[key][n]["RF1"], rf_blks[key][n]["RF2"])], dtype=np.float64)
        eq18 = float(np.max(np.abs(asm["r_u_global"] - rf_vec)))
        rec["full_18dof_mech_rf_eq_inf_kN"] = eq18
        rec["u2_top_mm"] = float(sum(u_by_nid[n][1] for n in (7, 8, 9)) / 3.0)
        max_eq18 = max(max_eq18, eq18)
        h_ref = asm["h_trial"]

    # Lossless per-node & per-GP array rollback verification (V303-ROLLBACK-AUDIT-01)
    sta_rejected_attempts = [r for r in sta_info["all_attempts"] if r["rejected_attempt"]]
    sta_rejected_keys = set((r["step"], r["increment"]) for r in sta_rejected_attempts)
    sn_events = v3r2.parse_rollback_snapshots_csv(os.path.join(wdir, "uel_rollback_snapshots.csv"))
    # Expected 9 U5 nodes, 2*4 + 4*1 = 12 GPs
    rb_pairs = v3r2.verify_array_level_rollback_snapshots(
        sn_events, expected_n_nodes=9, expected_n_gps=12, sta_rejected_keys=sta_rejected_keys
    )

    max_err_d = max((p["restoration_err_max_d"] for p in rb_pairs), default=1.0)
    max_err_lb = max((p["restoration_err_max_lb"] for p in rb_pairs), default=1.0)
    max_err_lam = max((p["restoration_err_max_lam"] for p in rb_pairs), default=1.0)
    max_err_h = max((p["restoration_err_max_h"] for p in rb_pairs), default=1.0)
    max_err_ph = max((p["restoration_err_max_phase"] for p in rb_pairs), default=1.0)
    max_array_err = max(max_err_d, max_err_lb, max_err_lam, max_err_h, max_err_ph)
    all_hash_match = bool(rb_pairs) and all(p["exact_hash_match"] for p in rb_pairs)
    nonzero_excursion = any(p["rejected_excursion_max_h"] > 1.0e-9 or p["rejected_excursion_max_d"] > 1.0e-9 for p in rb_pairs)

    ev_sub = os.path.join(EVID_DIR, "k1_cutback_rollback")
    os.makedirs(ev_sub, exist_ok=True)
    for src, dst_name in [
        (inp_p, job + ".inp"),
        (sta_p, job + "_sta.txt"),
        (dat_p, job + "_dat.txt"),
        (os.path.join(wdir, job + ".msg"), job + "_msg.txt"),
        (dc_dat_p, job + "_DC_dat.txt"),
        (os.path.join(wdir, "uel_energy_balance.csv"), job + "_uel_energy_balance.csv"),
        (os.path.join(wdir, "uel_u5_state_audit.csv"), job + "_uel_u5_state_audit.csv"),
        (os.path.join(wdir, "uel_commit_rollback_audit.csv"), job + "_uel_commit_rollback_audit.csv"),
        (os.path.join(wdir, "uel_rollback_snapshots.csv"), job + "_uel_rollback_snapshots.csv"),
    ]:
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(ev_sub, dst_name))

    terminal_u2 = audit["increments"][-1]["u2_top_mm"] if audit["increments"] else 0.0
    rollback_pass = (
        len(sta_rejected_attempts) >= crit["minimum_authentic_rejected_attempts_or_cutbacks"]
        and len(rb_pairs) >= crit["minimum_authentic_rejected_attempts_or_cutbacks"]
        and nonzero_excursion
        and all_hash_match
        and max_array_err <= crit["maximum_array_level_rollback_error"]
        and max_err_h <= crit["maximum_history_pollution_error"]
    )
    coupled_path_pass = (
        audit["completed_successfully"]
        and audit["all_passed"]
        and max_eq18 <= crit["mechanical_equilibrium_inf_max_kN"]
        and abs(terminal_u2 - 0.080) <= 1.0e-6
    )
    k1_pass = rollback_pass and coupled_path_pass

    out = {
        "stage": "K1_authentic_Abaqus_cutback_and_array_rollback",
        "job_name": job,
        "inp_sha256": v3r2.compute_sha256(inp_p),
        "uel_v3_r2_sha256": v3r2.compute_sha256(v3r2.UEL_V3_R2_PATH),
        "datacheck_wall_s": round(dc_w, 3),
        "solve_wall_s": round(sl_w, 3),
        "units": v3r2.PHYSICAL_UNITS,
        "topology": topo_meta,
        "criteria": crit,
        "completed_successfully": audit["completed_successfully"],
        "terminal_u2_mm": terminal_u2,
        "accepted_increments": len(audit["increments"]),
        "sta_unsuccessful_attempts_count": len(sta_rejected_attempts),
        "sta_unsuccessful_attempts": sta_rejected_attempts,
        "lossless_rollback_pairs_count": len(rb_pairs),
        "lossless_rollback_pairs": rb_pairs,
        "max_array_restoration_error": max_array_err,
        "max_history_pollution_error": max_err_h,
        "all_committed_vs_restored_hashes_match": all_hash_match,
        "max_stationarity_inf_kNmm": max(r["stationarity_inf"] for r in audit["increments"]),
        "max_phi_inf_kNmm": max(r["phi_inf"] for r in audit["increments"]),
        "max_mech_free_inf_kN": max(r["mech_free_inf"] for r in audit["increments"]),
        "max_18dof_mech_eq_inf_kN": max_eq18,
        "max_feas_viol": max(r["feasibility_violation"] for r in audit["increments"]),
        "rollback_pass": bool(rollback_pass),
        "coupled_path_pass": bool(coupled_path_pass),
        "k1_pass": bool(k1_pass),
        "increments": audit["increments"],
    }
    os.makedirs(os.path.dirname(OUT_K1_JSON), exist_ok=True)
    with open(OUT_K1_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)

    print(
        "K1_RESULT:", "PASS" if k1_pass else "FAIL",
        "rb_pass=%s path_pass=%s" % (rollback_pass, coupled_path_pass),
        "incs=%d sta_rej=%d rb_pairs=%d max_arr_err=%.3e max_stat=%.3e eq18=%.3e u2_end=%.5f"
        % (
            len(audit["increments"]), len(sta_rejected_attempts), len(rb_pairs),
            max_array_err, out["max_stationarity_inf_kNmm"], max_eq18, terminal_u2,
        ),
    )
    return 0 if k1_pass else 2


if __name__ == "__main__":
    raise SystemExit(main())
