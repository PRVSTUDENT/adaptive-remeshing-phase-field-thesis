# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_stage_h2_c1_riks.py
================================================
Stage H2 (per HND-METHODC-CASE3-P4B-P5-LOCAL-20261207-001):
Corrected C0 -> C1 RIKS continuation diagnostic.

Isolates ONLY the Step-2 continuation method (*STATIC -> *STATIC, RIKS) + *NODE PRINT U3
against Phase 1 Experiment H1-B (which stalled at Step-2 Inc 12, u2=0.056131 mm):
- Identical C0 donor (Step-2 Inc 12, actual_terminal_u2 = 0.0561101101 mm, RF2 = 4.241979 kN)
- Identical C1 receiver mesh (6,835 physical elements)
- Identical GP history transfer, nodal d transfer, Step-1-Hold, material, and frozen UEL (CE8D5EDC...)
- Strict local ceiling: 1 datacheck + 1 1-CPU solve, 0 HPC submissions, 0 SSH.
"""

from __future__ import print_function, division

import csv
import json
import os
import shutil
import subprocess
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG301_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "301_method_c_case3_defect_resolution_r4")
if PKG301_DIR not in sys.path:
    sys.path.insert(0, PKG301_DIR)

from case3_defect_resolution_r4 import (  # noqa: E402
    FROZEN_UEL_SHA256,
    _import_290,
    compute_sha256,
    extract_rf_u_from_dat,
    parse_node_print_u3_from_dat,
    parse_sta_file,
)

H1B_INP = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase1_hold", "h1b", "PK_C3_PHASE1_H1B_CORRECTED_HOLD.inp")
H1B_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_phase1_hold_h1a_h1b_comparison.json")
C1_PHYS_INP = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "298_method_c_case3_defect_resolution_r1", "fixtures", "PK_METHOD_C_CASE3_CYCLE1_PHYS_6835.inp")
FROZEN_UEL_PATH = os.path.join(PKG301_DIR, "f42_mixed_uel.for")

RUN_DIR = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "stage_h2_c1_riks")
EVID_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_h2_c1_riks")
OUT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_h2_c1_riks.json")
FIG_PATH = os.path.join(REPO_ROOT, "results", "figures", "case3_defect_resolution", "fig_case3_stage_h2_c1_riks.png")

VS2022_DIR = r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools"
ONEAPI_SETVARS = r"C:\Program Files (x86)\Intel\oneAPI\setvars.bat"


def run_abaqus_cmd(work_dir, abaqus_args, timeout_s=3600):
    bat_path = os.path.join(work_dir, "_run_abq_cmd.bat")
    arg_str = subprocess.list2cmdline(abaqus_args)
    with open(bat_path, "w", encoding="utf-8", newline="\r\n") as bf:
        bf.write("@echo off\n")
        if abaqus_args and abaqus_args[0] != "python":
            bf.write('set "VS2022INSTALLDIR=%s"\n' % VS2022_DIR)
            bf.write('call "%s" intel64 vs2022 > nul\n' % ONEAPI_SETVARS)
        bf.write("abaqus %s\n" % arg_str)
    t0 = time.time()
    p = subprocess.Popen(
        ["cmd.exe", "/c", bat_path],
        cwd=work_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    out, _ = p.communicate(timeout=timeout_s)
    return p.returncode, time.time() - t0, out.decode("utf-8", errors="replace")


def read_uel_energy_csv(csv_path):
    rows = []
    with open(csv_path, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({
                "step": int(r["Step"].strip()),
                "increment": int(r["Increment"].strip()),
                "total_time": float(r["TotalTime"].strip()),
                "step_time": float(r["StepTime"].strip()),
                "e_elas_kNmm": float(r["E_elastic_kNmm"].strip()),
                "e_frac_kNmm": float(r["E_fracture_kNmm"].strip()),
                "e_tot_kNmm": float(r["E_total_kNmm"].strip()),
            })
    return rows


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--postprocess-only", action="store_true")
    args = parser.parse_args()

    assert compute_sha256(FROZEN_UEL_PATH) == FROZEN_UEL_SHA256
    assert os.path.isfile(H1B_INP), "Missing H1-B reference deck: %s" % H1B_INP

    os.makedirs(RUN_DIR, exist_ok=True)
    os.makedirs(EVID_DIR, exist_ok=True)
    dc_dir = os.path.join(RUN_DIR, "dc")
    os.makedirs(dc_dir, exist_ok=True)

    job = "PK_C3_STAGE_H2_C1_RIKS"
    inp_p = os.path.join(RUN_DIR, job + ".inp")

    if not args.postprocess_only:
        # Build isolated single-variable RIKS deck directly from H1-B deck
        with open(H1B_INP, "r", encoding="utf-8") as f:
            h1b_lines = f.read().splitlines()

        s2_idx = next(i for i, l in enumerate(h1b_lines) if l.startswith("*STEP, NAME=Step-2-Advance"))
        pre_s2 = []
        for line in h1b_lines[:s2_idx]:
            if line.strip() == "*END STEP":
                pre_s2.append("*NODE PRINT, FREQ=1, SUMMARY=NO")
                pre_s2.append("U3")
            pre_s2.append(line)

        s2_riks = [
            "*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=5000",
            "*STATIC, RIKS",
            "0.002, 1.0, 1.0E-14, 0.05, 1.0",
            "*BOUNDARY, OP=MOD",
            "N_RP, 2, 2, 0.0661101101",
            "*OUTPUT, FIELD, FREQUENCY=1",
            "*NODE OUTPUT, NSET=N_RP",
            "U, RF",
            "*NODE OUTPUT, NSET=N_LOWER_HOLE",
            "RF",
            "*NODE OUTPUT",
            "U",
            "*ELEMENT OUTPUT, ELSET=umatelem",
            "S, MISESERI, MISESAVG, EVOL, SDV",
            "*NODE PRINT, FREQ=1, NSET=N_RP",
            "U2, RF2",
            "*NODE PRINT, FREQ=1, SUMMARY=NO",
            "U3",
            "*END STEP",
        ]
        new_lines = pre_s2 + s2_riks
        with open(inp_p, "w", encoding="utf-8", newline="\n") as out:
            out.write("\n".join(new_lines) + "\n")

        s1_end_h1b = h1b_lines.index("*END STEP")
        assert h1b_lines[:s1_end_h1b] == new_lines[:s1_end_h1b], "Pre-Step1/Step1 lines must match H1-B bitwise!"

        shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
        shutil.copy2(FROZEN_UEL_PATH, os.path.join(RUN_DIR, "f42_mixed_uel.for"))
        shutil.copy2(FROZEN_UEL_PATH, os.path.join(dc_dir, "f42_mixed_uel.for"))
        env_p = os.path.join(RUN_DIR, "abaqus_v6.env")
        with open(env_p, "w", encoding="utf-8") as ef:
            ef.write("ask_delete = OFF\n")
        shutil.copy2(env_p, os.path.join(dc_dir, "abaqus_v6.env"))

        print("Stage H2 Datacheck:", job)
        dc_rc, dc_w, dc_out = run_abaqus_cmd(dc_dir, ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel", "datacheck", "interactive", "ask_delete=OFF"])
        assert dc_rc == 0, "Stage H2 Datacheck failed:\n%s" % dc_out[-1000:]

        print("Stage H2 1-CPU Solve:", job)
        sl_rc, sl_w, sl_out = run_abaqus_cmd(RUN_DIR, ["job=" + job, "user=f42_mixed_uel", "cpus=1", "interactive", "ask_delete=OFF"])
        assert sl_rc == 0, "Stage H2 Solve failed:\n%s" % sl_out[-1000:]
    else:
        dc_w = 0.0
        sl_w = 0.0

    dat_p = os.path.join(RUN_DIR, job + ".dat")
    sta_p = os.path.join(RUN_DIR, job + ".sta")
    msg_p = os.path.join(RUN_DIR, job + ".msg")
    odb_p = os.path.join(RUN_DIR, job + ".odb")
    uel_csv = os.path.join(RUN_DIR, "uel_energy_balance.csv")
    uel_keep = os.path.join(RUN_DIR, job + "_uel_energy_balance.csv")
    shutil.copy2(uel_csv, uel_keep)

    sta_parsed = parse_sta_file(sta_p)
    dat_parsed = extract_rf_u_from_dat(dat_p, sta_p)
    erows = read_uel_energy_csv(uel_keep)
    m290 = _import_290()
    c1_mesh = m290.parse_physical_inp(C1_PHYS_INP)
    c1_nids = sorted(int(n) for n in c1_mesh["nodes"] if int(n) != 999999)

    hold_u3 = parse_node_print_u3_from_dat(dat_p, c1_nids, 1, 1, sta_p)
    last_s2_inc = sta_parsed["increments"][-1]["increment"] if sta_parsed["increments"][-1]["step"] == 2 else None
    term_u3 = parse_node_print_u3_from_dat(dat_p, c1_nids, 2, last_s2_inc, sta_p) if last_s2_inc else None

    # Archive text evidence
    shutil.copy2(sta_p, os.path.join(EVID_DIR, job + "_sta.txt"))
    shutil.copy2(os.path.join(dc_dir, job + "_DC.dat"), os.path.join(EVID_DIR, job + "_DC_dat.txt"))
    shutil.copy2(uel_keep, os.path.join(EVID_DIR, job + "_uel_energy_balance.csv"))
    with open(os.path.join(EVID_DIR, job + "_msg_tail.txt"), "w", encoding="utf-8") as mf:
        mf.write("\n".join(open(msg_p, "r", encoding="utf-8", errors="replace").read().splitlines()[-120:]) + "\n")
    with open(os.path.join(EVID_DIR, job + "_chronological_rf_u2.csv"), "w", encoding="utf-8", newline="") as cf:
        w = csv.writer(cf)
        w.writerow(["step_number", "step_name", "increment", "step_time", "dt", "is_riks", "u2_mm", "rf2_kN"])
        for r in dat_parsed["chronological_history"]:
            w.writerow([r["step_number"], r["step_name"], r["increment"], r["step_time"], r["dt"], r["is_riks"], r["u2_mm"], r["rf2_kN"]])

    h1b_ref = json.load(open(H1B_JSON, "r", encoding="utf-8"))
    donor_rf2 = float(h1b_ref["donor_provenance"]["donor_terminal_rf2_kN"])
    hold_rf2 = float(dat_parsed["step1_rf2"])
    hold_rf2_diff_pct = 100.0 * (hold_rf2 - donor_rf2) / donor_rf2
    term_u2 = float(dat_parsed["terminal_u2"])
    term_rf2 = float(dat_parsed["terminal_rf2"])
    tip_term = m290.extract_robust_crack_tip(term_u3["u3_raw"], c1_mesh["nodes"], notch_x=10.0, notch_y=70.0) if term_u3 else None

    # Plot Stage H2 H1-B (*STATIC) vs Stage H2 (*STATIC, RIKS) chronological comparison
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 4.9), dpi=180)
    plt.subplots_adjust(wspace=0.25)
    h1b_chron_csv = os.path.join(REPO_ROOT, "results", "validation", "evidence_p1p3", "h1b", "PK_C3_PHASE1_H1B_CORRECTED_HOLD_chronological_rf_u2.csv")
    h1b_chron = list(csv.DictReader(open(h1b_chron_csv, "r", encoding="utf-8")))
    h1b_u2 = [float(r["u2_mm"]) for r in h1b_chron]
    h1b_rf2 = [float(r["rf2_kN"]) for r in h1b_chron]
    riks_u2 = [r["u2_mm"] for r in dat_parsed["chronological_history"]]
    riks_rf2 = [r["rf2_kN"] for r in dat_parsed["chronological_history"]]

    axes[0].plot(h1b_u2, h1b_rf2, "rs--", ms=4, lw=1.6, label="H1-B *STATIC (cutback stall @ 0.05613 mm)")
    axes[0].plot(riks_u2, riks_rf2, "bo-", ms=3.5, lw=1.7, label="Stage H2 *STATIC, RIKS (u2_end=%.5f mm)" % term_u2)
    axes[0].axvline(0.0561101101, color="gray", ls=":", lw=1.0, label="Hold u2 = 0.056110 mm")
    axes[0].set_title("Stage H2 C0 -> C1 Continuation: *STATIC vs *STATIC, RIKS\n(Identical donor/mesh/H/IC/UEL; Hold RF2 diff=%.4f%%)" % hold_rf2_diff_pct, fontsize=9.2)
    axes[0].set_xlabel("Displacement u2 [mm]"); axes[0].set_ylabel("Reaction Force RF2 [kN]")
    axes[0].legend(fontsize=7.6); axes[0].grid(alpha=0.25)

    # Panel 2: Terminal U3 field map after RIKS advance
    phys_nids = c1_nids
    xs = np.array([c1_mesh["nodes"][n][0] for n in phys_nids])
    ys = np.array([c1_mesh["nodes"][n][1] for n in phys_nids])
    u3_t = np.array([term_u3["u3_raw"][n] for n in phys_nids]) if term_u3 else np.zeros_like(xs)
    sc = axes[1].scatter(xs, ys, c=u3_t, s=2.2, cmap="inferno", vmin=0.0, vmax=1.0)
    if tip_term:
        axes[1].plot(tip_term[0], tip_term[1], "c*", ms=9, label="Tip=(%.2f, %.2f) mm" % tip_term)
    axes[1].set_title("Stage H2 Terminal Authentic DAT U3\n(min=%.5f, max=%.5f; unconstrained healing persists)" % (float(np.min(u3_t)), float(np.max(u3_t))), fontsize=9.2)
    axes[1].set_xlabel("x [mm]"); axes[1].set_ylabel("y [mm]")
    axes[1].set_xlim(5, 45); axes[1].set_ylim(55, 80)
    axes[1].legend(fontsize=7.8, loc="upper right"); axes[1].grid(alpha=0.2)
    plt.colorbar(sc, ax=axes[1], label="d (U3)")
    fig.savefig(FIG_PATH, dpi=180, bbox_inches="tight")
    plt.close(fig)

    payload = {
        "experiment": "Stage H2 Corrected C0 -> C1 RIKS Continuation Diagnostic",
        "execution_counts": {"datachecks": 1, "solves_1cpu": 1, "hpc_pbs": 0, "ssh": 0},
        "job_name": job,
        "deck_sha256": compute_sha256(inp_p),
        "odb_sha256": compute_sha256(odb_p),
        "dat_sha256": compute_sha256(dat_p),
        "sta_sha256": compute_sha256(sta_p),
        "datacheck_wrapper_s": round(dc_w, 3),
        "solve_wrapper_s": round(sl_w, 3),
        "sta_summary": {
            "total_converged_increments": sta_parsed["total_converged_increments"],
            "terminal_converged": sta_parsed["terminal_converged"],
            "cutback_floor_reached": sta_parsed["cutback_floor_reached"],
            "incomplete_analysis": sta_parsed["incomplete_analysis"],
        },
        "hold_u2_mm": float(dat_parsed["step1_u2"]),
        "hold_rf2_kN": hold_rf2,
        "hold_rf2_diff_vs_c0_pct": hold_rf2_diff_pct,
        "hold_force_gate_pass": abs(hold_rf2_diff_pct) <= 5.0,
        "hold_u3_min": float(hold_u3["min_raw"]),
        "hold_u3_max": float(hold_u3["max_raw"]),
        "hold_e_elas_kNmm": erows[0]["e_elas_kNmm"],
        "hold_e_frac_kNmm": erows[0]["e_frac_kNmm"],
        "hold_e_tot_kNmm": erows[0]["e_tot_kNmm"],
        "terminal_u2_mm": term_u2,
        "terminal_rf2_kN": term_rf2,
        "terminal_e_elas_kNmm": erows[-1]["e_elas_kNmm"],
        "terminal_e_frac_kNmm": erows[-1]["e_frac_kNmm"],
        "terminal_e_tot_kNmm": erows[-1]["e_tot_kNmm"],
        "terminal_u3_min": float(np.min(u3_t)),
        "terminal_u3_max": float(np.max(u3_t)),
        "terminal_overshoot_above_1": int(np.sum(u3_t > 1.0)),
        "terminal_undershoot_below_0": int(np.sum(u3_t < 0.0)),
        "terminal_tip_x_mm": float(tip_term[0]) if tip_term else None,
        "terminal_tip_y_mm": float(tip_term[1]) if tip_term else None,
        "chronological_history": dat_parsed["chronological_history"],
        "figure": {"path": os.path.relpath(FIG_PATH, REPO_ROOT).replace("\\", "/"), "sha256": compute_sha256(FIG_PATH)},
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print("STAGE H2 COMPLETE:", OUT_JSON, "term_u2=", term_u2, "term_rf2=", term_rf2, "tip=", tip_term)


if __name__ == "__main__":
    main()
