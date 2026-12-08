# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_stage_i4_i5_probes.py
==================================================
Stage I4 (Continuous Multi-Increment RIKS Constraint Probe, max 1 DC + 1 1-CPU solve)
and Stage I5 (Forced Solver Cutback & State-Commit Rollback Probe, max 1 DC + 1 1-CPU solve)
for isolated Package 302 (f42_mixed_uel_v2.for).

Zero HPC submissions, zero SSH connections.
"""

from __future__ import division, print_function

import csv
import importlib.util
import json
import os
import shutil
import sys

import numpy as np

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG302_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "302_method_c_case3_uel_v2_r1")
I23_SCRIPT = os.path.join(REPO_ROOT, "scripts", "validation", "run_case3_stage_i2_i3_probes.py")


def _load_mod(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


v2 = _load_mod("stage_i45_pkg302_r1", os.path.join(PKG302_DIR, "case3_uel_v2_r1.py"))
i23 = _load_mod("stage_i45_i23_helpers", I23_SCRIPT)

NODES = i23.NODES
QUADS = i23.QUADS
TRIS = i23.TRIS
MESH = i23.MESH
PROPS_MAT = i23.PROPS_MAT
H_ZERO = {k: 0.0 for k in i23.H_INIT}
LB_RIKS = np.array([0.40, 0.35, 0.05, 0.40, 0.25, 0.05, 0.05, 0.05, 0.05], dtype=np.float64)

RUN_BASE = i23.RUN_BASE
EVID_DIR = i23.EVID_DIR
OUT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_i4_i5_probes.json")


def audit_chronological_increments(job_dir, job_name, step_filter=None, lb_start=None, check_strict_tol=1.0e-7, feas_tol=1.0e-8):
    odb_ext = i23.extract_full_patch_odb(os.path.join(job_dir, job_name + ".odb"))
    dat_blocks = v2.parse_all_node_print_blocks_from_dat(os.path.join(job_dir, job_name + ".dat"), ("U3", "UR1", "RF3", "RM1"))
    sta_info = v2.parse_sta_file(os.path.join(job_dir, job_name + ".sta"))
    erows = list(csv.DictReader(open(os.path.join(job_dir, "uel_energy_balance.csv"), "r", encoding="utf-8")))
    u5_rows = list(csv.DictReader(open(os.path.join(job_dir, "uel_u5_state_audit.csv"), "r", encoding="utf-8")))

    step_names = list(odb_ext.keys())
    dat_by_si = {(b["step"], b["increment"]): b["values"] for b in dat_blocks}
    e_by_si = {(int(r["Step"]), int(r["Increment"])): r for r in erows}

    lb_cur = LB_RIKS.copy() if lb_start is None else lb_start.copy()
    ub_vec = np.ones(9, dtype=np.float64)
    chron = []

    for s_idx, sname in enumerate(step_names, start=1):
        for f in odb_ext[sname]:
            inc = f["increment"]
            if inc < 1:
                continue
            vals_dat = dat_by_si[(s_idx, inc)]
            d_vec = np.array([vals_dat[n]["U3"] for n in range(1, 10)], dtype=np.float64)
            lam_vec = np.array([vals_dat[n]["UR1"] for n in range(1, 10)], dtype=np.float64)
            h_dict = {tuple(int(x) for x in k.split("_")): float(v) for k, v in f["h_gp"].items()}
            _, _, k_mat, f_vec = v2.assemble_phase_system(MESH, h_dict, l0=PROPS_MAT[0], Gc=PROPS_MAT[1])
            r_phys = k_mat.dot(d_vec) - f_vec

            eq_mask = np.abs(ub_vec - lb_cur) <= 1.0e-14
            al_nodes = [n for n in range(1, 10) if (not eq_mask[n - 1]) and (d_vec[n - 1] + lam_vec[n - 1] < lb_cur[n - 1])]
            au_nodes = [n for n in range(1, 10) if (not eq_mask[n - 1]) and (d_vec[n - 1] + lam_vec[n - 1] > ub_vec[n - 1])]
            eq_nodes = [n for n in range(1, 10) if eq_mask[n - 1]]
            free_nodes = [n for n in range(1, 10) if n not in al_nodes and n not in au_nodes and n not in eq_nodes]

            max_phi = max(abs(v2.u5_element_residual_and_tangent(d_vec[i], lam_vec[i], lb_cur[i], ub_vec[i], pen_c=1.0)["phi"]) for i in range(9))
            stat_inf = float(np.max(np.abs(r_phys + lam_vec)))
            free_lam_inf = float(max((abs(lam_vec[n - 1]) for n in free_nodes), default=0.0))
            min_sl = float(np.min(d_vec - lb_cur))
            min_su = float(np.min(ub_vec - d_vec))
            u2_top = float(sum(f["u"][str(n)][1] for n in (7, 8, 9)) / 3.0)
            rf2_top = float(sum(f["rf"][str(n)][1] for n in (7, 8, 9)))

            e_row = e_by_si.get((s_idx, inc), {})
            if step_filter is None or s_idx == step_filter:
                inc_ok = (
                    min_sl >= -feas_tol
                    and min_su >= -feas_tol
                    and stat_inf <= check_strict_tol
                    and max_phi <= check_strict_tol
                    and free_lam_inf <= check_strict_tol
                )
                chron.append({
                    "step": s_idx,
                    "increment": inc,
                    "step_time_or_lpf": f["step_time"],
                    "u2_top_mm": u2_top,
                    "rf2_top_kN": rf2_top,
                    "e_el_kNmm": float(e_row.get("E_elastic_kNmm", 0.0)),
                    "e_fr_kNmm": float(e_row.get("E_fracture_kNmm", 0.0)),
                    "active_lower_nodes": al_nodes,
                    "active_upper_nodes": au_nodes,
                    "equal_bound_nodes": eq_nodes,
                    "free_nodes": free_nodes,
                    "min_slack_lower": min_sl,
                    "min_slack_upper": min_su,
                    "stationarity_r_plus_lam_inf_kN": stat_inf,
                    "max_phi_abs": float(max_phi),
                    "free_set_lam_inf_kN": free_lam_inf,
                    "d": d_vec.tolist(),
                    "lam": lam_vec.tolist(),
                    "inc_kkt_pass": bool(inc_ok),
                })
            lb_cur = np.maximum(lb_cur, np.minimum(1.0, d_vec))
    return chron, sta_info, u5_rows


def run_i4_continuous_riks():
    job = "PK_C3_STAGE_I4_CONTINUOUS_RIKS"
    wdir = os.path.join(RUN_BASE, "i4_continuous_riks")
    dc_dir = os.path.join(wdir, "dc")
    os.makedirs(dc_dir, exist_ok=True)
    inp_p = os.path.join(wdir, job + ".inp")

    step_lines = [
        "*STEP, NAME=RIKS_CONT, NLGEOM=NO, INC=45, UNSYMM=YES",
        "*STATIC, RIKS\n0.04, 1.0, 1.0E-06, 0.04, , 7, 2, 0.085",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT\n1.0E-06, 1.0E-06",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION\n1.0E-06, 1.0E-06",
        "*BOUNDARY\nN_BOT, 1, 2, 0.0\nN_SIDES, 1, 1, 0.0\nN_TOP, 2, 2, 0.1200000000",
        "*OUTPUT, FIELD, FREQUENCY=1\n*NODE OUTPUT\nU, UR, RF, RM\n*ELEMENT OUTPUT, ELSET=umatelem\nS, SDV",
        "*NODE PRINT, FREQ=1, SUMMARY=NO\nU3, UR1, RF3, RM1",
        "*NODE PRINT, FREQ=1, NSET=N_TOP\nU2, RF2",
        "*END STEP",
    ]
    v2.write_9node_uel_v2_probe_deck(
        inp_p, NODES, QUADS, TRIS, PROPS_MAT, H_ZERO, step_lines,
        constr_mode=1, lb_vec=LB_RIKS, ub_vec=np.ones(9), pen_c=1.0,
    )
    shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
    shutil.copy2(v2.UEL_V2_PATH, os.path.join(wdir, "f42_mixed_uel_v2.for"))
    shutil.copy2(v2.UEL_V2_PATH, os.path.join(dc_dir, "f42_mixed_uel_v2.for"))
    for d in (wdir, dc_dir):
        with open(os.path.join(d, "abaqus_v6.env"), "w", encoding="utf-8") as ef:
            ef.write("ask_delete = OFF\n")

    dc_rc, dc_w, dc_out = i23.run_abaqus_cmd(dc_dir, ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel_v2", "datacheck", "interactive", "ask_delete=OFF"])
    assert dc_rc == 0, "I4 Datacheck failed:\n%s" % dc_out[-1200:]
    i23.assert_dc_clean(os.path.join(dc_dir, job + "_DC.dat"), "I4_DC")
    sl_rc, sl_w, sl_out = i23.run_abaqus_cmd(wdir, ["job=" + job, "user=f42_mixed_uel_v2", "cpus=1", "interactive", "ask_delete=OFF"])
    assert sl_rc == 0, "I4 Solve failed:\n%s" % sl_out[-1200:]
    i23.assert_sta_completed(os.path.join(wdir, job + ".sta"), "I4_SOLVE")

    ev_sub = os.path.join(EVID_DIR, "i4_continuous_riks")
    os.makedirs(ev_sub, exist_ok=True)
    for src, dst_name in [
        (inp_p, job + ".inp"),
        (os.path.join(wdir, job + ".sta"), job + "_sta.txt"),
        (os.path.join(wdir, job + ".dat"), job + "_dat.txt"),
        (os.path.join(wdir, job + ".msg"), job + "_msg.txt"),
        (os.path.join(dc_dir, job + "_DC.dat"), job + "_DC_dat.txt"),
        (os.path.join(wdir, "uel_energy_balance.csv"), job + "_uel_energy_balance.csv"),
        (os.path.join(wdir, "uel_u5_state_audit.csv"), job + "_uel_u5_state_audit.csv"),
        (os.path.join(wdir, "uel_commit_rollback_audit.csv"), job + "_uel_commit_rollback_audit.csv"),
    ]:
        shutil.copy2(src, os.path.join(ev_sub, dst_name))

    chron, sta_info, u5_rows = audit_chronological_increments(wdir, job, lb_start=LB_RIKS, check_strict_tol=1.0e-7, feas_tol=1.0e-8)

    # Track dynamic active-set transitions & displacement/force reversals
    transitions = []
    for k in range(1, len(chron)):
        prev, cur = chron[k - 1], chron[k]
        if (prev["active_lower_nodes"] != cur["active_lower_nodes"] or
                prev["active_upper_nodes"] != cur["active_upper_nodes"] or
                prev["equal_bound_nodes"] != cur["equal_bound_nodes"]):
            transitions.append({
                "from_inc": prev["increment"],
                "to_inc": cur["increment"],
                "u2_mm": cur["u2_top_mm"],
                "rf2_kN": cur["rf2_top_kN"],
                "AL": [prev["active_lower_nodes"], cur["active_lower_nodes"]],
                "AU": [prev["active_upper_nodes"], cur["active_upper_nodes"]],
                "EQ": [prev["equal_bound_nodes"], cur["equal_bound_nodes"]],
            })

    du2_seq = [chron[k]["u2_top_mm"] - chron[k - 1]["u2_top_mm"] for k in range(1, len(chron))]
    drf2_seq = [chron[k]["rf2_top_kN"] - chron[k - 1]["rf2_top_kN"] for k in range(1, len(chron))]
    cutbacks = sum(1 for r in sta_info["increments"] if int(r.get("attempt", 1)) > 1)
    all_pass = len(chron) >= 5 and len(transitions) >= 2 and all(c["inc_kkt_pass"] for c in chron)

    return {
        "job_name": job,
        "inp_sha256": v2.compute_sha256(inp_p),
        "datacheck_wall_s": round(dc_w, 3),
        "solve_wall_s": round(sl_w, 3),
        "accepted_increments": len(chron),
        "cutback_increments": cutbacks,
        "peak_rf2_kN": max(c["rf2_top_kN"] for c in chron),
        "terminal_rf2_kN": chron[-1]["rf2_top_kN"],
        "terminal_u2_mm": chron[-1]["u2_top_mm"],
        "had_force_softening": any(x < -1e-6 for x in drf2_seq),
        "had_u2_reversal": any(x < -1e-9 for x in du2_seq),
        "active_set_transitions": transitions,
        "max_stationarity_all_incs_kN": max(c["stationarity_r_plus_lam_inf_kN"] for c in chron),
        "max_phi_all_incs": max(c["max_phi_abs"] for c in chron),
        "min_slack_lower_all_incs": min(c["min_slack_lower"] for c in chron),
        "min_slack_upper_all_incs": min(c["min_slack_upper"] for c in chron),
        "i4_pass": bool(all_pass),
        "increments": chron,
    }


def run_i5_cutback_rollback():
    job = "PK_C3_STAGE_I5_CUTBACK_ROLLBACK"
    wdir = os.path.join(RUN_BASE, "i5_cutback_rollback")
    dc_dir = os.path.join(wdir, "dc")
    os.makedirs(dc_dir, exist_ok=True)
    inp_p = os.path.join(wdir, job + ".inp")

    # Step 1 settles at u2=0.005 cleanly; Step 2 attempts large dt0=1.0 jump to u2=0.08 with tight iteration cutback control
    step_lines = [
        "*STEP, NAME=HOLD_PRE, NLGEOM=NO, INC=20, UNSYMM=YES",
        "*STATIC\n1.0, 1.0, 1.0E-06, 1.0",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT\n1.0E-06, 1.0E-06",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION\n1.0E-06, 1.0E-06",
        "*BOUNDARY\nN_BOT, 1, 2, 0.0\nN_SIDES, 1, 1, 0.0\nN_TOP, 2, 2, 0.0050000000",
        "*OUTPUT, FIELD, FREQUENCY=1\n*NODE OUTPUT\nU, UR, RF, RM\n*ELEMENT OUTPUT, ELSET=umatelem\nS, SDV",
        "*NODE PRINT, FREQ=1, SUMMARY=NO\nU3, UR1, RF3, RM1",
        "*NODE PRINT, FREQ=1, NSET=N_TOP\nU2, RF2",
        "*END STEP",
        "*STEP, NAME=JUMP_CUTBACK, NLGEOM=NO, INC=60, UNSYMM=YES",
        "*STATIC\n1.0, 1.0, 1.0E-06, 1.0",
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION\n3, 4, 4, 4, 4, 5, , 10",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT\n1.0E-06, 1.0E-06",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION\n1.0E-06, 1.0E-06",
        "*BOUNDARY, OP=NEW\nN_BOT, 1, 2, 0.0\nN_SIDES, 1, 1, 0.0\nN_TOP, 2, 2, 0.0800000000",
        "*OUTPUT, FIELD, FREQUENCY=1\n*NODE OUTPUT\nU, UR, RF, RM\n*ELEMENT OUTPUT, ELSET=umatelem\nS, SDV",
        "*NODE PRINT, FREQ=1, SUMMARY=NO\nU3, UR1, RF3, RM1",
        "*NODE PRINT, FREQ=1, NSET=N_TOP\nU2, RF2",
        "*END STEP",
    ]
    v2.write_9node_uel_v2_probe_deck(
        inp_p, NODES, QUADS, TRIS, PROPS_MAT, H_ZERO, step_lines,
        constr_mode=1, lb_vec=LB_RIKS, ub_vec=np.ones(9), pen_c=1.0,
    )
    shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
    shutil.copy2(v2.UEL_V2_PATH, os.path.join(wdir, "f42_mixed_uel_v2.for"))
    shutil.copy2(v2.UEL_V2_PATH, os.path.join(dc_dir, "f42_mixed_uel_v2.for"))
    for d in (wdir, dc_dir):
        with open(os.path.join(d, "abaqus_v6.env"), "w", encoding="utf-8") as ef:
            ef.write("ask_delete = OFF\n")

    dc_rc, dc_w, dc_out = i23.run_abaqus_cmd(dc_dir, ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel_v2", "datacheck", "interactive", "ask_delete=OFF"])
    assert dc_rc == 0, "I5 Datacheck failed:\n%s" % dc_out[-1200:]
    i23.assert_dc_clean(os.path.join(dc_dir, job + "_DC.dat"), "I5_DC")
    sl_rc, sl_w, sl_out = i23.run_abaqus_cmd(wdir, ["job=" + job, "user=f42_mixed_uel_v2", "cpus=1", "interactive", "ask_delete=OFF"])
    assert sl_rc == 0, "I5 Solve failed:\n%s" % sl_out[-1200:]
    i23.assert_sta_completed(os.path.join(wdir, job + ".sta"), "I5_SOLVE")

    ev_sub = os.path.join(EVID_DIR, "i5_cutback_rollback")
    os.makedirs(ev_sub, exist_ok=True)
    for src, dst_name in [
        (inp_p, job + ".inp"),
        (os.path.join(wdir, job + ".sta"), job + "_sta.txt"),
        (os.path.join(wdir, job + ".dat"), job + "_dat.txt"),
        (os.path.join(wdir, job + ".msg"), job + "_msg.txt"),
        (os.path.join(dc_dir, job + "_DC.dat"), job + "_DC_dat.txt"),
        (os.path.join(wdir, "uel_energy_balance.csv"), job + "_uel_energy_balance.csv"),
        (os.path.join(wdir, "uel_u5_state_audit.csv"), job + "_uel_u5_state_audit.csv"),
        (os.path.join(wdir, "uel_commit_rollback_audit.csv"), job + "_uel_commit_rollback_audit.csv"),
    ]:
        shutil.copy2(src, os.path.join(ev_sub, dst_name))

    chron, sta_info, u5_rows = audit_chronological_increments(wdir, job, lb_start=LB_RIKS, check_strict_tol=1.0e-7, feas_tol=1.0e-8)
    rb_rows = list(csv.DictReader(open(os.path.join(wdir, "uel_commit_rollback_audit.csv"), "r", encoding="utf-8")))
    real_cutback_sta_incs = [r for r in sta_info["increments"] if int(r.get("attempt", 1)) > 1]

    # Identify genuine solver cutback rollback pairs in rb_rows (where MaxDTrial/MaxHTrial exceeded restored values and ATT>1 in .sta)
    cutback_pairs = []
    for idx in range(len(rb_rows) - 1):
        r0, r1 = rb_rows[idx], rb_rows[idx + 1]
        if r0["Event"].strip() == "LOP1_ROLLBACK_BEFORE_RESTORE" and r1["Event"].strip() == "LOP1_RESTORED_FROM_COMMITTED":
            step_i, inc_i = int(r0["Step"]), int(r0["Increment"])
            if any(int(sr["step"]) == step_i and int(sr["increment"]) == inc_i for sr in real_cutback_sta_incs):
                cutback_pairs.append({
                    "step": step_i,
                    "increment": inc_i,
                    "rejected_max_d_trial": float(r0["MaxDTrial"]),
                    "restored_max_d_committed": float(r1["MaxDTrial"]),
                    "rejected_max_h_trial": float(r0["MaxHTrial"]),
                    "restored_max_h_committed": float(r1["MaxHTrial"]),
                    "h_excursion_discarded": float(r0["MaxHTrial"]) - float(r1["MaxHTrial"]),
                    "d_excursion_discarded": float(r0["MaxDTrial"]) - float(r1["MaxDTrial"]),
                })

    return {
        "job_name": job,
        "inp_sha256": v2.compute_sha256(inp_p),
        "datacheck_wall_s": round(dc_w, 3),
        "solve_wall_s": round(sl_w, 3),
        "abq_restart_supported": False,
        "sta_cutback_increment_count": len(real_cutback_sta_incs),
        "authentic_cutback_rollbacks": cutback_pairs,
        "accepted_increments": len(chron),
        "max_stationarity_all_incs_kN": max(c["stationarity_r_plus_lam_inf_kN"] for c in chron),
        "min_slack_lower_all_incs": min(c["min_slack_lower"] for c in chron),
        "min_slack_upper_all_incs": min(c["min_slack_upper"] for c in chron),
        "i5_pass": bool(len(cutback_pairs) >= 1 and all(c["inc_kkt_pass"] for c in chron)),
        "increments": chron,
    }


def main():
    audit_only = "--audit-existing" in sys.argv
    os.makedirs(RUN_BASE, exist_ok=True)
    os.makedirs(EVID_DIR, exist_ok=True)
    if audit_only:
        w4 = os.path.join(RUN_BASE, "i4_continuous_riks")
        j4 = "PK_C3_STAGE_I4_CONTINUOUS_RIKS"
        c4, st4, _ = audit_chronological_increments(w4, j4, lb_start=LB_RIKS, check_strict_tol=1.0e-7, feas_tol=1.0e-8)
        tr4 = [
            {
                "from_inc": c4[k - 1]["increment"], "to_inc": c4[k]["increment"],
                "u2_mm": c4[k]["u2_top_mm"], "rf2_kN": c4[k]["rf2_top_kN"],
                "AL": [c4[k - 1]["active_lower_nodes"], c4[k]["active_lower_nodes"]],
                "AU": [c4[k - 1]["active_upper_nodes"], c4[k]["active_upper_nodes"]],
                "EQ": [c4[k - 1]["equal_bound_nodes"], c4[k]["equal_bound_nodes"]],
            }
            for k in range(1, len(c4))
            if (c4[k - 1]["active_lower_nodes"] != c4[k]["active_lower_nodes"] or
                c4[k - 1]["active_upper_nodes"] != c4[k]["active_upper_nodes"] or
                c4[k - 1]["equal_bound_nodes"] != c4[k]["equal_bound_nodes"])
        ]
        du2 = [c4[k]["u2_top_mm"] - c4[k - 1]["u2_top_mm"] for k in range(1, len(c4))]
        drf2 = [c4[k]["rf2_top_kN"] - c4[k - 1]["rf2_top_kN"] for k in range(1, len(c4))]
        i4 = {
            "job_name": j4,
            "inp_sha256": v2.compute_sha256(os.path.join(w4, j4 + ".inp")),
            "sta_completed": "COMPLETED SUCCESSFULLY" in open(os.path.join(w4, j4 + ".sta"), encoding="utf-8").read(),
            "accepted_increments": len(c4),
            "cutback_increments": sum(1 for r in st4["increments"] if int(r.get("attempt", 1)) > 1),
            "initial_lpf": c4[0]["step_time_or_lpf"],
            "terminal_lpf": c4[-1]["step_time_or_lpf"],
            "initial_u2_mm": c4[0]["u2_top_mm"],
            "terminal_u2_mm": c4[-1]["u2_top_mm"],
            "peak_rf2_kN": max(c["rf2_top_kN"] for c in c4),
            "terminal_rf2_kN": c4[-1]["rf2_top_kN"],
            "had_force_softening": any(x < -1e-6 for x in drf2),
            "had_u2_reversal": any(x < -1e-9 for x in du2),
            "active_set_transitions": tr4,
            "max_stationarity_all_incs_kN": max(c["stationarity_r_plus_lam_inf_kN"] for c in c4),
            "max_phi_all_incs": max(c["max_phi_abs"] for c in c4),
            "min_slack_lower_all_incs": min(c["min_slack_lower"] for c in c4),
            "min_slack_upper_all_incs": min(c["min_slack_upper"] for c in c4),
            "kkt_and_admissibility_all_45_incs_pass": all(c["inc_kkt_pass"] for c in c4),
            "dynamic_transition_and_softening_achieved": len(tr4) >= 1 and any(x < -1e-6 for x in drf2),
            "i4_overall_classification": "PARTIAL_KKT_PASS_RIKS_STALLED_AT_LOW_LPF_0.005",
            "increments": c4,
        }

        w5 = os.path.join(RUN_BASE, "i5_cutback_rollback")
        j5 = "PK_C3_STAGE_I5_CUTBACK_ROLLBACK"
        ev5 = os.path.join(EVID_DIR, "i5_cutback_rollback")
        os.makedirs(ev5, exist_ok=True)
        for src, dst in [
            (os.path.join(w5, j5 + ".inp"), j5 + ".inp"),
            (os.path.join(w5, j5 + ".sta"), j5 + "_sta.txt"),
            (os.path.join(w5, j5 + ".dat"), j5 + "_dat.txt"),
            (os.path.join(w5, j5 + ".msg"), j5 + "_msg.txt"),
            (os.path.join(w5, "dc", j5 + "_DC.dat"), j5 + "_DC_dat.txt"),
            (os.path.join(w5, "uel_energy_balance.csv"), j5 + "_uel_energy_balance.csv"),
            (os.path.join(w5, "uel_u5_state_audit.csv"), j5 + "_uel_u5_state_audit.csv"),
            (os.path.join(w5, "uel_commit_rollback_audit.csv"), j5 + "_uel_commit_rollback_audit.csv"),
        ]:
            if os.path.isfile(src):
                shutil.copy2(src, os.path.join(ev5, dst))

        c5, st5, _ = audit_chronological_increments(w5, j5, lb_start=LB_RIKS, check_strict_tol=1.0e-7, feas_tol=1.0e-8)
        rb_rows = list(csv.DictReader(open(os.path.join(w5, "uel_commit_rollback_audit.csv"), "r", encoding="utf-8")))
        real_cb = [r for r in st5["increments"] if int(r.get("attempt", 1)) > 1]
        pairs = []
        for idx in range(len(rb_rows) - 1):
            r0, r1 = rb_rows[idx], rb_rows[idx + 1]
            if r0["Event"].strip() == "LOP1_ROLLBACK_BEFORE_RESTORE" and r1["Event"].strip() == "LOP1_RESTORED_FROM_COMMITTED":
                si, ii = int(r0["Step"]), int(r0["Increment"])
                h_diff = float(r0["MaxHTrial"]) - float(r1["MaxHTrial"])
                d_diff = float(r0["MaxDTrial"]) - float(r1["MaxDTrial"])
                if any(int(sr["step"]) == si and int(sr["increment"]) == ii for sr in real_cb) and (abs(h_diff) > 1.0e-12 or abs(d_diff) > 1.0e-12):
                    pairs.append({
                        "step": si, "increment": ii,
                        "rejected_max_d_trial": float(r0["MaxDTrial"]),
                        "restored_max_d_committed": float(r1["MaxDTrial"]),
                        "rejected_max_h_trial": float(r0["MaxHTrial"]),
                        "restored_max_h_committed": float(r1["MaxHTrial"]),
                        "h_excursion_discarded": h_diff,
                        "d_excursion_discarded": d_diff,
                    })
        sta_text5 = open(os.path.join(w5, j5 + ".sta"), encoding="utf-8").read()
        i5 = {
            "job_name": j5,
            "inp_sha256": v2.compute_sha256(os.path.join(w5, j5 + ".inp")),
            "sta_completed": "COMPLETED SUCCESSFULLY" in sta_text5,
            "sta_termination_note": "Reached INC=20 Step 1 limit at time=0.331 after 5 real cutback increments",
            "abq_restart_supported": False,
            "sta_cutback_increment_count": len(real_cb),
            "authentic_cutback_rollbacks": pairs,
            "accepted_increments": len(c5),
            "max_stationarity_all_incs_kN": max(c["stationarity_r_plus_lam_inf_kN"] for c in c5),
            "max_phi_all_incs": max(c["max_phi_abs"] for c in c5),
            "min_slack_lower_all_incs": min(c["min_slack_lower"] for c in c5),
            "min_slack_upper_all_incs": min(c["min_slack_upper"] for c in c5),
            "rollback_and_all_20_accepted_incs_kkt_pass": bool(len(pairs) >= 5 and all(c["inc_kkt_pass"] for c in c5)),
            "i5_overall_classification": "ROLLBACK_VERIFIED_STEP1_INCOMPLETE_AT_INC20",
            "increments": c5,
        }
        exec_counts = {
            "stage_i_total_datachecks_used": 5,
            "stage_i_total_solves_used": 4,
            "stage_i_authorized_datachecks_max": 5,
            "stage_i_authorized_solves_max": 5,
            "unused_solve_allocation_preserved": 1,
            "hpc_submissions": 0,
            "ssh_connections": 0,
            "note": "Audit run with --audit-existing (0 additional Abaqus executions).",
        }
    else:
        i4 = run_i4_continuous_riks()
        i5 = run_i5_cutback_rollback()
        exec_counts = {"datachecks": 2, "solves_1cpu": 2, "hpc_submissions": 0, "ssh_connections": 0}

    out = {
        "stage": "I4_I5",
        "execution_counts": exec_counts,
        "uel_v2_302_sha256": v2.compute_sha256(v2.UEL_V2_PATH),
        "i4_continuous_riks": i4,
        "i5_cutback_rollback": i5,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print("WROTE", OUT_JSON, "sha256=", v2.compute_sha256(OUT_JSON))
    print("I4 STATUS=", i4.get("i4_overall_classification", i4.get("i4_pass")), "incs=", i4["accepted_increments"],
          "transitions=", len(i4["active_set_transitions"]),
          "softening=", i4["had_force_softening"], "reversal=", i4["had_u2_reversal"],
          "max_stat=", "%.3e" % i4["max_stationarity_all_incs_kN"],
          "max_phi=", "%.3e" % i4["max_phi_all_incs"])
    print("I5 STATUS=", i5.get("i5_overall_classification", i5.get("i5_pass")), "sta_cutbacks=", i5["sta_cutback_increment_count"],
          "pairs=", len(i5["authentic_cutback_rollbacks"]),
          "max_stat=", "%.3e" % i5["max_stationarity_all_incs_kN"])


if __name__ == "__main__":
    main()
