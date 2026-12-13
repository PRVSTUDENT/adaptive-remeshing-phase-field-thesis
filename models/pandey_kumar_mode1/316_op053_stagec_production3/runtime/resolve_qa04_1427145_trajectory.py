# -*- coding: utf-8 -*-
"""Resolve REV312-N2RES-R3-QA04/QA05 on 1427145 N1_CTRL: separate solver LPF, StepTime, branch identity & W_ext."""

from __future__ import division, print_function

import csv
import hashlib
import json
import os
import re
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EV145 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427145_n1_ctrl_solve_pass")
DONOR_NPZ = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc",
    "n1_res_ctrl_same_mesh", "PK_C3_N1_CTRL_INCR_U_transferred_state.npz"
)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def parse_sta_accepted(sta_path):
    """Parse accepted increments from Abaqus .sta file (distinguishing solver_lpf vs StepTime)."""
    rows = {}
    for line in open(sta_path, "r", encoding="utf-8", errors="replace"):
        s = line.strip()
        if not s or not s[0].isdigit():
            continue
        parts = s.split()
        # Rejected attempts carry 'U' on ATT (e.g., 1U)
        if len(parts) < 8 or "U" in parts[2]:
            continue
        step = int(parts[0])
        inc = int(parts[1])
        att = int(parts[2])
        equil = int(parts[4])
        is_riks = parts[-1] == "R"
        if step == 1 and not is_riks:
            rows[(step, inc)] = {
                "step": step, "inc": inc, "att": att, "equil_iters": equil,
                "is_riks": False, "solver_lpf_from_sta": None, "solver_dlpf_from_sta": None,
                "sta_total_time": float(parts[6]), "sta_step_time": float(parts[7]),
            }
        elif is_riks and len(parts) >= 9:
            rows[(step, inc)] = {
                "step": step, "inc": inc, "att": att, "equil_iters": equil,
                "is_riks": True, "solver_lpf_from_sta": float(parts[6]), "solver_dlpf_from_sta": float(parts[7]),
                "sta_total_time": None, "sta_step_time": None,
            }
    return rows


def classify_riks_branch(step, du2, u2_inc):
    """Classify RIKS chronological branch using actual displacement direction and Hold displacement."""
    if int(step) == 1:
        return "STEP1_HOLD"
    if float(du2) < 0.0:
        return "RIKS_SNAPBACK_UNLOADING"
    if float(u2_inc) <= 0.0:
        return "RIKS_RELOADING_BELOW_HOLD_U2"
    return "RIKS_RELOADING_PAST_HOLD_U2"


def main():
    import numpy as np
    dz = np.load(DONOR_NPZ)
    # node 999999 u2 at Hold
    rp_idx = list(int(x) for x in dz["all_nids"]).index(999999)
    u2_hold = float(dz["u_mapped"][rp_idx, 1])

    sta_map = parse_sta_accepted(os.path.join(EV145, "PK_C3_N1_CTRL_INCR_U_sta.txt"))
    dat_text = open(os.path.join(EV145, "PK_C3_N1_CTRL_INCR_U_dat.txt"), "r", encoding="utf-8", errors="replace").read()
    dat_matches = re.findall(
        r"INCREMENT\s+(\d+)\s+SUMMARY.*?NODE FOOT-\s+U1\s+U2\s+RF1\s+RF2.*?\n\s*999999\s+([-\d.E+]+)\s+([-\d.E+]+)",
        dat_text, re.S,
    )
    eb_rows = list(csv.DictReader(open(os.path.join(EV145, "uel_energy_balance.csv"), "r", encoding="utf-8")))
    u5_rows = list(csv.DictReader(open(os.path.join(EV145, "uel_u5_state_audit.csv"), "r", encoding="utf-8")))
    assert len(sta_map) == 234 and len(dat_matches) == 234 and len(eb_rows) == 234 and len(u5_rows) == 234

    with open(os.path.join(EV145, "n1_ctrl_1427145_audit.json"), "r", encoding="utf-8") as fh:
        orig_audit = json.load(fh)

    traj = []
    w_ext_cum = 0.0
    e_tot_hold = float(eb_rows[0]["E_total_kNmm"])
    for k in range(234):
        step = int(eb_rows[k]["Step"])
        inc = int(eb_rows[k]["Increment"])
        assert int(dat_matches[k][0]) == inc
        srec = sta_map[(step, inc)]
        u2_inc = float(dat_matches[k][1])
        rf2 = float(dat_matches[k][2])
        u2_tot = u2_hold + u2_inc
        du2 = 0.0 if k == 0 else (u2_tot - traj[-1]["u2_total_mm"])
        dw_ext = 0.0 if k == 0 else 0.5 * (rf2 + traj[-1]["rf2_kN"]) * du2
        w_ext_cum += dw_ext
        e_el = float(eb_rows[k]["E_elastic_kNmm"])
        e_fr = float(eb_rows[k]["E_fracture_kNmm"])
        e_tot = float(eb_rows[k]["E_total_kNmm"])
        step_time = float(eb_rows[k]["StepTime"])
        tot_time = float(eb_rows[k]["TotalTime"])
        lpf_exact = (u2_inc / 0.025) if step == 2 else None

        branch = classify_riks_branch(step, du2, u2_inc)

        traj.append({
            "seq": k + 1,
            "step": step,
            "inc": inc,
            "att": srec["att"],
            "equil_iters": srec["equil_iters"],
            "chronological_branch": branch,
            "solver_lpf_from_sta": srec["solver_lpf_from_sta"],
            "solver_dlpf_from_sta": srec["solver_dlpf_from_sta"],
            "lpf_exact_from_u2_inc": lpf_exact,
            "uel_step_time": step_time,
            "uel_total_time": tot_time,
            "u2_inc_mm": u2_inc,
            "u2_total_mm": u2_tot,
            "rf2_kN": rf2,
            "dw_ext_step2_kNmm": dw_ext,
            "w_ext_step2_cum_kNmm": w_ext_cum,
            "e_elastic_kNmm": e_el,
            "e_fracture_kNmm": e_fr,
            "e_total_kNmm": e_tot,
            "delta_e_total_since_hold_kNmm": e_tot - e_tot_hold,
            "signed_energy_defect_kNmm": w_ext_cum - (e_tot - e_tot_hold),
            "max_assembled_rd_abs": float(u5_rows[k]["MaxAssembledRdAbs"]),
            "max_phi_abs": float(u5_rows[k]["MaxPhiAbs"]),
            "min_delta_d_committed": float(u5_rows[k]["MinDeltaDCommitted"]),
        })

    csv_path = os.path.join(EV145, "n1_ctrl_1427145_trajectory_r2.csv")
    with open(csv_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(traj[0].keys()))
        w.writeheader()
        w.writerows(traj)

    # Update key_frame_audits cleanly in r2 audit (preserving original audit and r1 files untouched!)
    corrected_kf = []
    for kf in orig_audit["job_1427145_n1_ctrl_solve"]["key_frame_audits"]:
        rec = next(r for r in traj if r["step"] == kf["step"] and r["inc"] == kf["inc"])
        new_kf = dict(kf)
        new_kf["odb_frame_value_steptime"] = kf["lpf"] if kf["step"] == 2 else 1.0
        new_kf["solver_lpf_from_sta"] = rec["solver_lpf_from_sta"]
        new_kf["lpf_exact_from_u2_inc"] = rec["lpf_exact_from_u2_inc"]
        new_kf["chronological_branch"] = rec["chronological_branch"]
        new_kf["w_ext_step2_cum_kNmm"] = rec["w_ext_step2_cum_kNmm"]
        new_kf["signed_energy_defect_kNmm"] = rec["signed_energy_defect_kNmm"]
        del new_kf["lpf"]
        corrected_kf.append(new_kf)

    r2 = {
        "schema": "PKG312_1427145_AUDIT_R2_QA10_BRANCH_FIXED_V1",
        "supersedes": "results/validation/evidence_stage_n2_1427145_n1_ctrl_solve_pass/n1_ctrl_1427145_audit_r1.json",
        "original_audit_preserved_sha256": sha256_file(os.path.join(EV145, "n1_ctrl_1427145_audit.json")),
        "r1_audit_preserved_sha256": sha256_file(os.path.join(EV145, "n1_ctrl_1427145_audit_r1.json")),
        "qa10_resolution_note": (
            "Corrected RIKS chronological branch labels using actual displacement increment sign du2 and Hold offset "
            "u2_inc (RIKS_SNAPBACK_UNLOADING, RIKS_RELOADING_BELOW_HOLD_U2, RIKS_RELOADING_PAST_HOLD_U2), so Inc 172 "
            "(u2_total=0.051765 > 0.046783 mm) is correctly labeled RIKS_RELOADING_PAST_HOLD_U2."
        ),
        "terminal_inc233": traj[-1],
        "inc172_matched_control": next(r for r in traj if r["step"] == 2 and r["inc"] == 172),
        "step2_cumulative_external_work_kNmm": w_ext_cum,
        "step2_delta_e_total_kNmm": traj[-1]["delta_e_total_since_hold_kNmm"],
        "step2_signed_energy_defect_kNmm": traj[-1]["signed_energy_defect_kNmm"],
        "key_frame_audits": corrected_kf,
        "trajectory_csv_sha256": sha256_file(csv_path),
    }
    r2_path = os.path.join(EV145, "n1_ctrl_1427145_audit_r2.json")
    with open(r2_path, "w", encoding="utf-8") as fh:
        json.dump(r2, fh, indent=2)
    print("QA10_R2_OK", r2_path, sha256_file(r2_path))
    print("Terminal STA LPF:", traj[-1]["solver_lpf_from_sta"], "Exact LPF:", traj[-1]["lpf_exact_from_u2_inc"],
          "UEL StepTime:", traj[-1]["uel_step_time"], "W_ext:", w_ext_cum, "dE_tot:", traj[-1]["delta_e_total_since_hold_kNmm"],
          "Defect:", traj[-1]["signed_energy_defect_kNmm"])


if __name__ == "__main__":
    main()
