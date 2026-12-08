# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_stage_j2_j3_probes.py
==================================================
Stage J2 (Pre-Equilibrated Continuous RIKS, max 1 DC + 1 1-CPU solve) and
Stage J3 (Cutback & State-Commit Rollback Validation, max 1 DC + 1 1-CPU solve)
for Package 303 (f42_mixed_uel_v3.for).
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
PKG303_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "303_method_c_case3_uel_v3_r1")
J1_SCRIPT = os.path.join(REPO_ROOT, "scripts", "validation", "run_case3_stage_j1_static_probe.py")


def _load_mod(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


v3 = _load_mod("stage_j23_pkg303_r1", os.path.join(PKG303_DIR, "case3_uel_v3_r1.py"))
j1 = _load_mod("stage_j23_j1_helpers", J1_SCRIPT)

NODES = j1.NODES
QUADS = j1.QUADS
TRIS = j1.TRIS
MESH = j1.MESH
PROPS_MAT = j1.PROPS_MAT
H_ZERO = {k: 0.0 for k in j1.H_INIT}
LB_RIKS = np.array([0.40, 0.35, 0.05, 0.40, 0.25, 0.05, 0.05, 0.05, 0.05], dtype=np.float64)
LB_RIKS_MAP = {nid: float(LB_RIKS[nid - 1]) for nid in range(1, 10)}
UB_MAP = {nid: 1.0 for nid in range(1, 10)}

RUN_BASE = j1.RUN_BASE
EVID_DIR = j1.EVID_DIR
OUT_J2_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_j2_riks_probe.json")
OUT_J3_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_j3_rollback_probe.json")


def _common_outputs():
    return [
        "*OUTPUT, FIELD, FREQUENCY=1\n*NODE OUTPUT\nU, UR, RF, RM\n*ELEMENT OUTPUT, ELSET=umatelem\nS, SDV",
        "*NODE PRINT, FREQ=1, SUMMARY=NO\nU1, U2",
        "*NODE PRINT, FREQ=1, SUMMARY=NO\nU3, UR1",
        "*NODE PRINT, FREQ=1, SUMMARY=NO\nRF1, RF2",
    ]


def _copy_evidence(wdir, dc_dir, job, ev_sub):
    os.makedirs(ev_sub, exist_ok=True)
    for src, dst_name in [
        (os.path.join(wdir, job + ".inp"), job + ".inp"),
        (os.path.join(wdir, job + ".sta"), job + "_sta.txt"),
        (os.path.join(wdir, job + ".dat"), job + "_dat.txt"),
        (os.path.join(wdir, job + ".msg"), job + "_msg.txt"),
        (os.path.join(dc_dir, job + "_DC.dat"), job + "_DC_dat.txt"),
        (os.path.join(wdir, "uel_energy_balance.csv"), job + "_uel_energy_balance.csv"),
        (os.path.join(wdir, "uel_u5_state_audit.csv"), job + "_uel_u5_state_audit.csv"),
        (os.path.join(wdir, "uel_commit_rollback_audit.csv"), job + "_uel_commit_rollback_audit.csv"),
    ]:
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(ev_sub, dst_name))


def _node_u2_top_by_key(dat_path):
    u12_blocks = {(b["step"], b["increment"]): b["values"] for b in v3.parse_all_node_print_blocks_from_dat(dat_path, ("U1", "U2"))}
    return {k: sum(vals[n]["U2"] for n in (7, 8, 9)) / 3.0 for k, vals in u12_blocks.items()}


def run_or_audit_j2(audit_only=False):
    crit = json.load(open(v3.CRITERIA_PATH, "r", encoding="utf-8"))["J2_pre_equilibrated_continuous_RIKS"]
    job = "PK_C3_STAGE_J2_PRE_EQ_RIKS"
    wdir = os.path.join(RUN_BASE, "j2_pre_eq_riks")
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
        "*STEP, NAME=RIKS_CONT_0085, NLGEOM=NO, INC=45, UNSYMM=YES",
        "*STATIC, RIKS\n0.025, 1.0, 1.0E-06, 0.08, 1.0, 7, 2, 0.085",
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION\n8, 12",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT\n1.0E-08, 1.0E-08",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION\n1.0E-08, 1.0E-08",
        "*BOUNDARY\nN_BOT, 1, 2, 0.0\nN_SIDES, 1, 1, 0.0\nN_TOP, 2, 2, 0.0850000000",
        *_common_outputs(),
        "*END STEP",
    ]

    dc_w = 0.0
    sl_w = 0.0
    if not audit_only:
        v3.write_small_uel_v3_probe_deck(
            inp_p, NODES, QUADS, TRIS, PROPS_MAT, H_ZERO, step_lines,
            lb_vec=LB_RIKS, ub_vec=np.ones(9), pen_c=1.0, commit_stat_tol=1.0e-7,
        )
        shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
        shutil.copy2(v3.UEL_V3_PATH, os.path.join(wdir, "f42_mixed_uel_v3.for"))
        shutil.copy2(v3.UEL_V3_PATH, os.path.join(dc_dir, "f42_mixed_uel_v3.for"))
        for d in (wdir, dc_dir):
            with open(os.path.join(d, "abaqus_v6.env"), "w", encoding="utf-8") as ef:
                ef.write("ask_delete = OFF\n")

        dc_rc, dc_w, dc_out = j1.run_abaqus_cmd(
            dc_dir, ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel_v3", "datacheck", "interactive", "ask_delete=OFF"]
        )
        dc_dat_txt = open(dc_dat_p, "r", encoding="utf-8", errors="replace").read()
        assert dc_rc == 0 and "***ERROR" not in dc_dat_txt and "FATAL ERRORS" not in dc_dat_txt, dc_dat_txt[-1200:]

        sl_rc, sl_w, sl_out = j1.run_abaqus_cmd(
            wdir, ["job=" + job, "user=f42_mixed_uel_v3", "cpus=1", "interactive", "ask_delete=OFF"]
        )

    sta_p = os.path.join(wdir, job + ".sta")
    sta_txt = open(sta_p, "r", encoding="utf-8", errors="replace").read()
    assert "COMPLETED SUCCESSFULLY" in sta_txt, sta_txt[-800:]

    z_u12 = j1.extract_odb_zero_u12_nids(os.path.join(wdir, job + ".odb"))
    audit = v3.audit_chronological_v3_run(
        wdir, job, NODES, QUADS, TRIS, PROPS_MAT, H_ZERO, LB_RIKS_MAP, UB_MAP,
        stat_tol=crit["stationarity_inf_max_kNmm"],
        phi_tol=crit["projection_residual_inf_max_kNmm"],
        mech_tol=crit["mechanical_nodal_equilibrium_inf_max_kN"],
        feas_tol=crit["damage_feasibility_tolerance"],
        free_mech_dofs_fn=j1.free_mech_mask_9node,
        pen_c=1.0,
        is_riks=True,
        require_completed=True,
        verified_zero_u12_nids_by_key=z_u12,
    )
    u2_map = _node_u2_top_by_key(os.path.join(wdir, job + ".dat"))
    for r in audit["increments"]:
        r["u2_top_mm"] = u2_map[(r["step"], r["increment"])]

    step1_incs = [r for r in audit["increments"] if r["step"] == 1]
    riks_incs = [r for r in audit["increments"] if r["step"] == 2]
    transitions = []
    for k in range(1, len(audit["increments"])):
        p_r, c_r = audit["increments"][k - 1], audit["increments"][k]
        if p_r["branches"] != c_r["branches"]:
            transitions.append({
                "from": [p_r["step"], p_r["increment"]],
                "to": [c_r["step"], c_r["increment"]],
                "u2_top_mm": c_r["u2_top_mm"],
                "lpf": c_r["lpf"],
                "rf2_top_kN": c_r["rf2_top_kN"],
                "branches_before": p_r["branches"],
                "branches_after": c_r["branches"],
            })

    rf2_seq = [r["rf2_top_kN"] for r in audit["increments"]]
    u2_seq = [r["u2_top_mm"] for r in audit["increments"]]
    peak_rf2 = max(rf2_seq)
    peak_idx = rf2_seq.index(peak_rf2)
    term_rf2 = rf2_seq[-1]
    softening = any(rf2_seq[k] < rf2_seq[k - 1] - 1.0e-5 for k in range(1, len(rf2_seq))) and (term_rf2 < 0.5 * peak_rf2)
    u2_adv = u2_seq[-1] - step1_incs[-1]["u2_top_mm"]

    j2_pass = (
        audit["completed_successfully"]
        and audit["all_passed"]
        and len(step1_incs) >= 1
        and len(riks_incs) >= crit["minimum_accepted_RIKS_increments"]
        and len(transitions) >= 1
        and u2_adv > 0.01
        and softening
    )
    _copy_evidence(wdir, dc_dir, job, os.path.join(EVID_DIR, "j2_pre_eq_riks"))

    out = {
        "stage": "J2_pre_equilibrated_continuous_RIKS",
        "job_name": job,
        "inp_sha256": v3.compute_sha256(inp_p),
        "uel_v3_sha256": v3.compute_sha256(v3.UEL_V3_PATH),
        "datacheck_wall_s": round(dc_w, 3),
        "solve_wall_s": round(sl_w, 3),
        "units": v3.PHYSICAL_UNITS,
        "criteria": crit,
        "completed_successfully": audit["completed_successfully"],
        "step1_increments": len(step1_incs),
        "riks_increments": len(riks_incs),
        "u2_start_riks_mm": step1_incs[-1]["u2_top_mm"],
        "u2_terminal_mm": u2_seq[-1],
        "u2_advancement_mm": u2_adv,
        "lpf_first_riks": riks_incs[0]["lpf"] if riks_incs else None,
        "lpf_terminal": riks_incs[-1]["lpf"] if riks_incs else None,
        "peak_rf2_kN": peak_rf2,
        "peak_at_u2_mm": u2_seq[peak_idx],
        "terminal_rf2_kN": term_rf2,
        "softening_observed": bool(softening),
        "active_set_transitions_count": len(transitions),
        "active_set_transitions": transitions,
        "max_stationarity_inf_kNmm": max(r["stationarity_inf"] for r in audit["increments"]),
        "max_phi_inf_kNmm": max(r["phi_inf"] for r in audit["increments"]),
        "max_mech_free_inf_kN": max(r["mech_free_inf"] for r in audit["increments"]),
        "max_feas_viol": max(r["feasibility_violation"] for r in audit["increments"]),
        "j2_pass": bool(j2_pass),
        "increments": audit["increments"],
    }
    with open(OUT_J2_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print(
        "J2_RESULT:", "PASS" if j2_pass else "FAIL",
        "step1_incs=", len(step1_incs), "riks_incs=", len(riks_incs),
        "u2=%.4f->%.4f" % (out["u2_start_riks_mm"], out["u2_terminal_mm"]),
        "lpf=%s->%s" % (out["lpf_first_riks"], out["lpf_terminal"]),
        "RF2_peak=%.4f->%.4f" % (peak_rf2, term_rf2),
        "transitions=", len(transitions),
        "max_stat=%.3e" % out["max_stationarity_inf_kNmm"],
    )
    return out


def run_or_audit_j3(audit_only=False):
    crit = json.load(open(v3.CRITERIA_PATH, "r", encoding="utf-8"))["J3_cutback_and_state_commit_validation"]
    job = "PK_C3_STAGE_J3_CUTBACK_ROLLBACK"
    wdir = os.path.join(RUN_BASE, "j3_cutback_rollback")
    dc_dir = os.path.join(wdir, "dc")
    os.makedirs(dc_dir, exist_ok=True)
    inp_p = os.path.join(wdir, job + ".inp")
    dc_dat_p = os.path.join(dc_dir, job + "_DC.dat")

    # Step 1 settles at u2=0.005 cleanly; Step 2 jumps 0.005 -> 0.080 at dt0=1.0 with tight iter cutback limit
    step_lines = [
        "*STEP, NAME=HOLD_PRE, NLGEOM=NO, INC=20, UNSYMM=YES",
        "*STATIC\n1.0, 1.0, 1.0E-06, 1.0",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT\n1.0E-08, 1.0E-08",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION\n1.0E-08, 1.0E-08",
        "*BOUNDARY\nN_BOT, 1, 2, 0.0\nN_SIDES, 1, 1, 0.0\nN_TOP, 2, 2, 0.0050000000",
        *_common_outputs(),
        "*END STEP",
        "*STEP, NAME=JUMP_CUTBACK, NLGEOM=NO, INC=60, UNSYMM=YES",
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
    if not audit_only:
        v3.write_small_uel_v3_probe_deck(
            inp_p, NODES, QUADS, TRIS, PROPS_MAT, H_ZERO, step_lines,
            lb_vec=LB_RIKS, ub_vec=np.ones(9), pen_c=1.0, commit_stat_tol=1.0e-7,
        )
        shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
        shutil.copy2(v3.UEL_V3_PATH, os.path.join(wdir, "f42_mixed_uel_v3.for"))
        shutil.copy2(v3.UEL_V3_PATH, os.path.join(dc_dir, "f42_mixed_uel_v3.for"))
        for d in (wdir, dc_dir):
            with open(os.path.join(d, "abaqus_v6.env"), "w", encoding="utf-8") as ef:
                ef.write("ask_delete = OFF\n")

        dc_rc, dc_w, dc_out = j1.run_abaqus_cmd(
            dc_dir, ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel_v3", "datacheck", "interactive", "ask_delete=OFF"]
        )
        dc_dat_txt = open(dc_dat_p, "r", encoding="utf-8", errors="replace").read()
        assert dc_rc == 0 and "***ERROR" not in dc_dat_txt and "FATAL ERRORS" not in dc_dat_txt, dc_dat_txt[-1200:]

        sl_rc, sl_w, sl_out = j1.run_abaqus_cmd(
            wdir, ["job=" + job, "user=f42_mixed_uel_v3", "cpus=1", "interactive", "ask_delete=OFF"]
        )

    sta_p = os.path.join(wdir, job + ".sta")
    sta_info = v3.parse_authoritative_sta_rows(sta_p)
    z_u12 = j1.extract_odb_zero_u12_nids(os.path.join(wdir, job + ".odb"))
    audit = v3.audit_chronological_v3_run(
        wdir, job, NODES, QUADS, TRIS, PROPS_MAT, H_ZERO, LB_RIKS_MAP, UB_MAP,
        stat_tol=crit["stationarity_inf_max_kNmm"],
        phi_tol=crit["stationarity_inf_max_kNmm"],
        mech_tol=crit["stationarity_inf_max_kNmm"],
        feas_tol=1.0e-8,
        free_mech_dofs_fn=j1.free_mech_mask_9node,
        pen_c=1.0,
        is_riks=False,
        require_completed=True,
        verified_zero_u12_nids_by_key=z_u12,
    )

    rb_rows = v3.parse_rollback_audit_csv(os.path.join(wdir, "uel_commit_rollback_audit.csv"))
    u5_by_si = {(r["step"], r["increment"]): r for r in v3.parse_u5_state_audit_csv(os.path.join(wdir, "uel_u5_state_audit.csv"))}
    real_cb_keys = sorted(set((r["step"], r["increment"]) for r in sta_info["rows"] if int(r["attempt_token"].rstrip("Uu")) > 1))

    # Match genuine cutback rollback events where trial excursion was wiped clean to committed pre-inc state
    rollback_pairs = []
    for k in range(len(rb_rows) - 1):
        r0, r1 = rb_rows[k], rb_rows[k + 1]
        if r0["event"] == "LOP1_ROLLBACK_BEFORE_RESTORE" and r1["event"] == "LOP1_RESTORED_FROM_COMMITTED":
            key = (r0["step"], r0["increment"])
            if key in real_cb_keys:
                prev_idx = next((idx for idx, rec in enumerate(audit["increments"]) if (rec["step"], rec["increment"]) == key), None)
                prev_rec = audit["increments"][prev_idx - 1] if (prev_idx is not None and prev_idx > 0) else None
                prev_h = u5_by_si[(prev_rec["step"], prev_rec["increment"])]["max_hist_committed"] if prev_rec else 0.0
                prev_dmax = u5_by_si[(prev_rec["step"], prev_rec["increment"])]["max_d"] if prev_rec else 0.0
                restore_h_err = abs(r1["max_h_trial"] - prev_h)
                restore_d_err = abs(r1["max_d_trial"] - prev_dmax)
                h_exc = r0["max_h_trial"] - r1["max_h_trial"]
                if abs(h_exc) > 1.0e-12 or abs(r0["max_d_trial"] - r1["max_d_trial"]) > 1.0e-12:
                    rollback_pairs.append({
                        "step": key[0],
                        "increment": key[1],
                        "attempt": r0["attempt"],
                        "rejected_max_d_trial": r0["max_d_trial"],
                        "restored_max_d_trial": r1["max_d_trial"],
                        "expected_committed_dmax": prev_dmax,
                        "restore_d_diff": restore_d_err,
                        "rejected_max_h_trial": r0["max_h_trial"],
                        "restored_max_h_trial": r1["max_h_trial"],
                        "expected_committed_hmax": prev_h,
                        "restore_h_diff": restore_h_err,
                        "h_excursion_discarded": h_exc,
                    })

    _copy_evidence(wdir, dc_dir, job, os.path.join(EVID_DIR, "j3_cutback_rollback"))
    max_restore_d_diff = max((p["restore_d_diff"] for p in rollback_pairs), default=1.0)
    max_restore_h_diff = max((p["restore_h_diff"] for p in rollback_pairs), default=1.0)
    j3_pass = (
        audit["completed_successfully"]
        and audit["all_passed"]
        and len(rollback_pairs) >= crit["minimum_authentic_rejected_attempts"]
        and max_restore_d_diff <= crit["rollback_state_difference_max"]
        and max_restore_h_diff <= crit["history_pollution_tolerance"]
    )
    out = {
        "stage": "J3_cutback_and_state_commit_validation",
        "job_name": job,
        "inp_sha256": v3.compute_sha256(inp_p),
        "uel_v3_sha256": v3.compute_sha256(v3.UEL_V3_PATH),
        "datacheck_wall_s": round(dc_w, 3),
        "solve_wall_s": round(sl_w, 3),
        "units": v3.PHYSICAL_UNITS,
        "criteria": crit,
        "completed_successfully": audit["completed_successfully"],
        "accepted_increments": len(audit["increments"]),
        "sta_cutback_keys": [list(x) for x in real_cb_keys],
        "authentic_rollback_pairs_count": len(rollback_pairs),
        "authentic_rollback_pairs": rollback_pairs,
        "max_restore_d_diff": max_restore_d_diff,
        "max_restore_h_diff": max_restore_h_diff,
        "max_stationarity_inf_kNmm": max(r["stationarity_inf"] for r in audit["increments"]),
        "j3_pass": bool(j3_pass),
        "increments": audit["increments"],
    }
    with open(OUT_J3_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print(
        "J3_RESULT:", "PASS" if j3_pass else "FAIL",
        "completed=", audit["completed_successfully"],
        "incs=", len(audit["increments"]),
        "cb_pairs=", len(rollback_pairs),
        "restore_d_err=%.3e" % max_restore_d_diff,
        "restore_h_err=%.3e" % max_restore_h_diff,
        "max_stat=%.3e" % out["max_stationarity_inf_kNmm"],
    )
    return out


def main():
    args = sys.argv[1:]
    audit_only = "--audit-only" in args
    do_j2 = "--run-j2" in args or "--audit-j2" in args or (audit_only and "--run-j3" not in args)
    do_j3 = "--run-j3" in args or "--audit-j3" in args
    rc = 0
    if do_j2:
        r2 = run_or_audit_j2(audit_only=(audit_only or "--audit-j2" in args))
        if not r2["j2_pass"]:
            rc = 2
    if do_j3:
        r3 = run_or_audit_j3(audit_only=(audit_only or "--audit-j3" in args))
        if not r3["j3_pass"]:
            rc = 3
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
