# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_phase1_hold_experiments.py
=======================================================
Phase 1 controlled local Abaqus comparison:
- Experiment H1-A: Legacy hardcoded hold displacement (u2 = 0.0500 mm -> 0.0600 mm)
- Experiment H1-B: Corrected actual terminal hold displacement (u2 = 0.0561101101 mm -> 0.0661101101 mm)

Keeps identical: donor state, receiver mesh (6,835 elems), GP history-transfer method,
nodal damage-transfer method, frozen UEL (CE8D5EDC...), material parameters, solver settings
(Step-1-Hold *STATIC, Step-2-Advance *STATIC 0.002/1.0/1e-14/0.005), and 1-CPU serial execution.
"""

from __future__ import print_function, division

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG298_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "298_method_c_case3_defect_resolution_r1")
if PKG298_DIR not in sys.path:
    sys.path.insert(0, PKG298_DIR)

import case3_defect_resolution_orchestrator as orch  # noqa: E402

DONOR_PHYS_INP = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "PK_METHOD_C_CASE3_COARSE_PHYS.inp")
DONOR_STATE_JSON = os.path.join(PKG298_DIR, "fixtures", "PK_METHOD_C_CASE3_COARSE_JOB1_state_corrected.json")
RECEIVER_PHYS_INP = os.path.join(PKG298_DIR, "fixtures", "PK_METHOD_C_CASE3_CYCLE1_PHYS_6835.inp")
FROZEN_UEL_PATH = os.path.join(PKG298_DIR, "f42_mixed_uel.for")
RUN_BASE = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase1_hold")
OUT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_phase1_hold_h1a_h1b_comparison.json")

VS2022_DIR = r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools"
ONEAPI_SETVARS = r"C:\Program Files (x86)\Intel\oneAPI\setvars.bat"


def run_abaqus_cmd(work_dir, abaqus_args, timeout_s=3600):
    """Runs an Abaqus command in work_dir with VS2022 + Intel oneAPI environment initialized."""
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
        cwd=work_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    try:
        out, _ = p.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        p.kill()
        out, _ = p.communicate()
        raise RuntimeError("Abaqus command timed out after %ds: %s" % (timeout_s, " ".join(abaqus_args)))
    dt = time.time() - t0
    txt = out.decode("utf-8", errors="replace")
    return p.returncode, dt, txt


def read_uel_energy_csv(csv_path):
    rows = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append({
                "step": int(r["Step"].strip()),
                "increment": int(r["Increment"].strip()),
                "total_time": float(r["TotalTime"].strip()),
                "step_time": float(r["StepTime"].strip()),
                "e_el_kNmm": float(r["E_elastic_kNmm"].strip()),
                "e_frac_kNmm": float(r["E_fracture_kNmm"].strip()),
                "e_tot_kNmm": float(r["E_total_kNmm"].strip()),
            })
    return rows


def extract_odb_step1_step2_metrics(odb_path, initial_d_elem, mesh_elements, out_json):
    """Runs abaqus python helper to extract Step-1-Hold and Step-2-Advance metrics from ODB."""
    helper = os.path.join(RUN_BASE, "_odb_phase1_extract.py")
    helper_code = '''# -*- coding: utf-8 -*-
import json, math, os, sys
import odbAccess

odb_path, out_path = sys.argv[1], sys.argv[2]
odb = odbAccess.openOdb(odb_path, readOnly=True)
try:
    inst = list(odb.rootAssembly.instances.values())[0]
    num_elems = len(inst.elements)
    num_phys = num_elems // 3
    node_coords = {int(n.label): (float(n.coordinates[0]), float(n.coordinates[1])) for n in inst.nodes}

    def _frame_summary(fr):
        u_rp = None
        rf_rp = None
        if "U" in fr.fieldOutputs:
            for v in fr.fieldOutputs["U"].values:
                if v.nodeLabel == 999999:
                    u_rp = [float(v.data[0]), float(v.data[1])]
                    break
        if "RF" in fr.fieldOutputs:
            for v in fr.fieldOutputs["RF"].values:
                if v.nodeLabel == 999999:
                    rf_rp = [float(v.data[0]), float(v.data[1])]
                    break
        sdv1_by_phys = {}
        if "SDV1" in fr.fieldOutputs:
            for v in fr.fieldOutputs["SDV1"].values:
                if int(v.integrationPoint) == 1:
                    pe = (int(v.elementLabel) - 1) % num_phys + 1
                    sdv1_by_phys[pe] = float(v.data)
        d_vals = list(sdv1_by_phys.values())
        tip_cands = []
        for pe, dv in sdv1_by_phys.items():
            if dv >= 0.95:
                el = inst.elements[pe - 1]
                xs = [node_coords[int(n)][0] for n in el.connectivity]
                ys = [node_coords[int(n)][1] for n in el.connectivity]
                cx = sum(xs) / float(len(xs))
                cy = sum(ys) / float(len(ys))
                if abs(cy - 70.0) <= 12.0 and cx >= 9.0:
                    tip_cands.append((cx, cy))
        tip_cands.sort(key=lambda t: (t[0], -abs(t[1] - 70.0)), reverse=True)
        tip = tip_cands[0] if tip_cands else (10.0, 70.0)
        return {
            "increment": int(getattr(fr, "incrementNumber", -1)),
            "step_time": float(fr.frameValue),
            "rp_u2_mm": u_rp[1] if u_rp else None,
            "rp_rf2_kN": rf_rp[1] if rf_rp else None,
            "d_elem_max": max(d_vals) if d_vals else None,
            "d_elem_min": min(d_vals) if d_vals else None,
            "d_elem_mean": (sum(d_vals) / float(len(d_vals))) if d_vals else None,
            "tip_x_elem_095": float(tip[0]),
            "tip_y_elem_095": float(tip[1]),
            "sdv1_by_phys": {str(k): v for k, v in sdv1_by_phys.items()},
        }

    res = {"steps": {}}
    for sname in odb.steps.keys():
        st = odb.steps[sname]
        frames = [fr for fr in st.frames if int(getattr(fr, "incrementNumber", 0)) > 0]
        if frames:
            res["steps"][sname] = {
                "first_frame": _frame_summary(frames[0]),
                "last_frame": _frame_summary(frames[-1]),
                "num_saved_frames": len(frames),
            }
    with open(out_path, "w") as f:
        json.dump(res, f, indent=2)
finally:
    odb.close()
'''
    with open(helper, "w", encoding="utf-8", newline="\n") as f:
        f.write(helper_code)
    rc, dt, txt = run_abaqus_cmd(RUN_BASE, ["python", helper, odb_path, out_json], timeout_s=300)
    if rc != 0:
        raise RuntimeError("ODB extract failed (rc=%d): %s" % (rc, txt))
    data = json.load(open(out_json, "r", encoding="utf-8"))

    # Compute damage redistribution metrics against initial mapped element damage
    for sname, sdata in data["steps"].items():
        for fkey in ("first_frame", "last_frame"):
            sdv1 = {int(k): float(v) for k, v in sdata[fkey].pop("sdv1_by_phys").items()}
            diffs = [sdv1[e] - initial_d_elem[e] for e in sorted(initial_d_elem.keys())]
            sdata[fkey]["delta_d_min"] = min(diffs)
            sdata[fkey]["delta_d_max"] = max(diffs)
            sdata[fkey]["delta_d_rms"] = math.sqrt(sum(x * x for x in diffs) / float(len(diffs)))
            sdata[fkey]["healing_elems_lt_1e4"] = sum(1 for x in diffs if x < -1.0e-4)
            sdata[fkey]["healing_elems_lt_1e3"] = sum(1 for x in diffs if x < -1.0e-3)
    return data


def prepare_decks():
    os.makedirs(RUN_BASE, exist_ok=True)
    with open(DONOR_STATE_JSON, "r", encoding="utf-8") as f:
        raw_donor = json.load(f)

    donor_state = {
        "u_nodal": {int(k): v for k, v in raw_donor["u_nodal"].items()},
        "d_nodal": {int(k): float(v) for k, v in raw_donor["d_nodal"].items()},
        "h_gp": {(int(k.split("_")[0]), int(k.split("_")[1])): float(v) for k, v in raw_donor["h_gp"].items()},
        "terminal_u2": float(raw_donor["terminal_u2"]),
        "terminal_rf2": float(raw_donor["terminal_rf2"]),
        "peak_rf2": float(raw_donor["peak_rf2"]),
    }

    inst = orch.Case3DefectResolutionOrchestrator(
        run_dir=RUN_BASE,
        cpus=1,
        gp_transfer_mode="legacy",  # Keep identical to legacy for pure Phase 1 single-variable isolation
        step2_solver_mode="STATIC",
    )
    inst.verify_prerequisites()
    transfer = inst.transfer_state(DONOR_PHYS_INP, RECEIVER_PHYS_INP, donor_state)

    r_mesh = inst._legacy.parse_physical_inp(RECEIVER_PHYS_INP)
    initial_d_elem = {}
    for eid, conn in r_mesh["elements"].items():
        initial_d_elem[eid] = sum(transfer["recip_d"].get(n, 0.0) for n in conn) / float(len(conn))

    # Compute initial mapped tip_x from recip_d
    r_nodes = r_mesh["nodes"]
    init_tip_x, init_tip_y = inst._legacy.extract_robust_crack_tip(
        transfer["recip_d"], r_nodes, notch_x=10.0, notch_y=70.0, ref_y=raw_donor["tip_y"]
    )

    configs = {
        "h1a": {
            "job_name": "PK_C3_PHASE1_H1A_LEGACY_HOLD",
            "donor_u2": 0.0500,
            "target_u2": 0.0600,
            "label": "Experiment H1-A (Legacy hardcoded hold u2=0.0500 mm)",
        },
        "h1b": {
            "job_name": "PK_C3_PHASE1_H1B_CORRECTED_HOLD",
            "donor_u2": donor_state["terminal_u2"],
            "target_u2": donor_state["terminal_u2"] + 0.0100,
            "label": "Experiment H1-B (Corrected actual terminal hold u2=%.10f mm)" % donor_state["terminal_u2"],
        },
    }

    deck_paths = {}
    for key, cfg in configs.items():
        wdir = os.path.join(RUN_BASE, key)
        os.makedirs(wdir, exist_ok=True)
        uel_dst = os.path.join(wdir, "f42_mixed_uel.for")
        shutil.copy2(FROZEN_UEL_PATH, uel_dst)
        assert orch.compute_sha256(uel_dst) == orch.FROZEN_UEL_SHA256
        with open(os.path.join(wdir, "abaqus_v6.env"), "w", encoding="utf-8") as ef:
            ef.write("ask_delete = OFF\n")
        inp_path = os.path.join(wdir, cfg["job_name"] + ".inp")
        orch.assemble_coupled_deck(
            receiver_phys_inp=RECEIVER_PHYS_INP,
            out_deck_path=inp_path,
            recip_d=transfer["recip_d"],
            recip_h_gp=transfer["recip_h_gp"],
            donor_u2=cfg["donor_u2"],
            target_u2=cfg["target_u2"],
            cycle_idx=1,
            step2_solver_mode="STATIC",
        )
        deck_paths[key] = inp_path
        cfg["work_dir"] = wdir
        cfg["inp_path"] = inp_path
        cfg["inp_sha256"] = orch.compute_sha256(inp_path)

    # Verify exact single-variable isolation between H1-A and H1-B decks
    lines_a = open(deck_paths["h1a"], "r", encoding="utf-8").read().splitlines()
    lines_b = open(deck_paths["h1b"], "r", encoding="utf-8").read().splitlines()
    assert len(lines_a) == len(lines_b)
    diffs = [(i + 1, lines_a[i], lines_b[i]) for i in range(len(lines_a)) if lines_a[i] != lines_b[i]]
    assert len(diffs) == 4, "Expected exactly 4 line diffs (2 comments + 2 *BOUNDARY lines), got %d: %r" % (len(diffs), diffs)
    assert "N_RP, 2, 2," in diffs[2][1] and "N_RP, 2, 2," in diffs[3][1]

    return raw_donor, initial_d_elem, (init_tip_x, init_tip_y), configs, diffs


def main():
    parser = argparse.ArgumentParser(description="Run Phase 1 H1-A vs H1-B local Abaqus experiments")
    parser.add_argument("--datacheck-only", action="store_true", help="Only build decks and run Abaqus datachecks")
    args = parser.parse_args()

    raw_donor, initial_d_elem, init_tip, configs, deck_diffs = prepare_decks()
    print("Prepared H1-A and H1-B decks with exact 4-line BC isolation (0 mesh/IC/material diffs).")

    results = {
        "experiment": "PHASE1_C0_TO_C1_HOLD_DISPLACEMENT_COMPARISON",
        "execution_environment": "Local Windows 11 PC, Abaqus 2024, Intel Fortran Compiler 2026.0 (ifx), 1 CPU serial",
        "donor_provenance": {
            "donor_state_json": os.path.relpath(DONOR_STATE_JSON, REPO_ROOT).replace("\\", "/"),
            "donor_state_sha256": orch.compute_sha256(DONOR_STATE_JSON),
            "donor_phys_inp": os.path.relpath(DONOR_PHYS_INP, REPO_ROOT).replace("\\", "/"),
            "donor_phys_sha256": orch.compute_sha256(DONOR_PHYS_INP),
            "receiver_phys_inp": os.path.relpath(RECEIVER_PHYS_INP, REPO_ROOT).replace("\\", "/"),
            "receiver_phys_sha256": orch.compute_sha256(RECEIVER_PHYS_INP),
            "uel_sha256": orch.FROZEN_UEL_SHA256,
            "step_name": raw_donor["step_name"],
            "increment": raw_donor["increment"],
            "step_time": raw_donor["step_time"],
            "donor_terminal_u2_mm": raw_donor["terminal_u2"],
            "donor_terminal_rf2_kN": raw_donor["terminal_rf2"],
            "donor_peak_rf2_kN": raw_donor["peak_rf2"],
            "donor_step1_rf2_kN": raw_donor["step1_rf2"],
            "donor_e_el_kNmm": 0.11900896,
            "donor_e_frac_kNmm": 0.0057432253,
            "donor_e_tot_kNmm": 0.12475218,
            "donor_tip_x_mm": raw_donor["tip_x"],
            "donor_tip_y_mm": raw_donor["tip_y"],
            "mapped_initial_tip_x_mm": init_tip[0],
            "mapped_initial_tip_y_mm": init_tip[1],
        },
        "deck_diff_count": len(deck_diffs),
        "deck_diffs": [{"line": ln, "h1a": la, "h1b": lb} for ln, la, lb in deck_diffs],
        "runs": {},
    }

    for key in ("h1a", "h1b"):
        cfg = configs[key]
        wdir = cfg["work_dir"]
        jname = cfg["job_name"]

        # 1. Datacheck in isolated dc/ subdir so uel_energy_balance.csv is never overwritten
        dc_dir = os.path.join(wdir, "dc")
        os.makedirs(dc_dir, exist_ok=True)
        shutil.copy2(os.path.join(wdir, "f42_mixed_uel.for"), os.path.join(dc_dir, "f42_mixed_uel.for"))
        shutil.copy2(os.path.join(wdir, "abaqus_v6.env"), os.path.join(dc_dir, "abaqus_v6.env"))
        shutil.copy2(cfg["inp_path"], os.path.join(dc_dir, jname + ".inp"))
        dc_job = jname + "_DC"
        rc_dc, dt_dc, out_dc = run_abaqus_cmd(
            dc_dir, ["job=" + dc_job, "input=" + jname, "user=f42_mixed_uel.for", "cpus=1", "datacheck", "interactive"],
            timeout_s=600,
        )
        dc_dat = os.path.join(dc_dir, dc_job + ".dat")
        dc_txt = open(dc_dat, "r", encoding="utf-8", errors="replace").read() if os.path.isfile(dc_dat) else ""
        dc_pass = (rc_dc == 0 and "***ERROR" not in dc_txt)
        print("[%s] Datacheck rc=%d dt=%.2fs pass=%s" % (key.upper(), rc_dc, dt_dc, dc_pass))
        if not dc_pass:
            raise RuntimeError("Datacheck failed for %s:\n%s" % (key, out_dc))

        run_rec = {
            "label": cfg["label"],
            "job_name": jname,
            "inp_sha256": cfg["inp_sha256"],
            "datacheck": {"rc": rc_dc, "walltime_s": round(dt_dc, 3), "pass": dc_pass},
            "prescribed_hold_u2_mm": float("%.10f" % cfg["donor_u2"]),
            "prescribed_target_u2_mm": float("%.10f" % cfg["target_u2"]),
        }

        if not args.datacheck_only:
            sta_path = os.path.join(wdir, jname + ".sta")
            odb_path = os.path.join(wdir, jname + ".odb")
            csv_path = os.path.join(wdir, "uel_energy_balance.csv")
            saved_csv_path = os.path.join(wdir, jname + "_uel_energy_balance.csv")
            csv_ok = False
            for cp in (saved_csv_path, csv_path):
                if os.path.isfile(cp) and len(read_uel_energy_csv(cp)) > 0:
                    csv_ok = True
                    if cp != saved_csv_path:
                        shutil.copy2(cp, saved_csv_path)
                    break
            already_done = (
                os.path.isfile(sta_path)
                and os.path.isfile(odb_path)
                and csv_ok
                and (
                    "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in open(sta_path, "r", encoding="utf-8", errors="replace").read()
                    or "THE ANALYSIS HAS NOT BEEN COMPLETED" in open(sta_path, "r", encoding="utf-8", errors="replace").read()
                )
            )
            if already_done:
                rc_run, dt_run = 0, None
                print("[%s] Reusing already-completed local solver outputs in %s" % (key.upper(), wdir))
            else:
                rc_run, dt_run, out_run = run_abaqus_cmd(
                    wdir, ["job=" + jname, "input=" + jname, "user=f42_mixed_uel.for", "cpus=1", "interactive"],
                    timeout_s=3600,
                )
                if os.path.isfile(csv_path):
                    shutil.copy2(csv_path, saved_csv_path)
            dat_path = os.path.join(wdir, jname + ".dat")
            dat_txt = open(dat_path, "r", encoding="utf-8", errors="replace").read() if os.path.isfile(dat_path) else ""
            import re as _re
            m_cpu = _re.findall(r"TOTAL CPU TIME \(SEC\)\s*=\s*([0-9E.+\-]+)", dat_txt)
            m_wall = _re.findall(r"WALLCLOCK TIME \(SEC\)\s*=\s*([0-9E.+\-]+)", dat_txt)
            cpu_s = float(m_cpu[-1]) if m_cpu else None
            wall_s = float(m_wall[-1]) if m_wall else (round(dt_run, 3) if dt_run is not None else None)
            sta_info = orch.parse_sta_file(sta_path)
            dat_info = orch.extract_rf_u_from_dat(dat_path, sta_path=sta_path)
            energy_rows = read_uel_energy_csv(saved_csv_path)
            step1_energy = [r for r in energy_rows if r["step"] == 1]
            step2_energy = [r for r in energy_rows if r["step"] == 2]

            odb_metrics = extract_odb_step1_step2_metrics(
                odb_path, initial_d_elem, None, os.path.join(wdir, jname + "_phase1_metrics.json")
            )
            s1_odb = odb_metrics["steps"]["Step-1-Hold"]["last_frame"]
            s2_odb = odb_metrics["steps"]["Step-2-Advance"]["last_frame"]

            donor_rf2 = raw_donor["terminal_rf2"]
            hold_rf2 = s1_odb["rp_rf2_kN"]
            rf2_jump_pct = ((hold_rf2 - donor_rf2) / donor_rf2) * 100.0
            e_el_hold = step1_energy[-1]["e_el_kNmm"]
            e_frac_hold = step1_energy[-1]["e_frac_kNmm"]
            e_tot_hold = step1_energy[-1]["e_tot_kNmm"]

            run_rec["solver"] = {
                "rc": rc_run,
                "walltime_s": wall_s,
                "cpu_time_s": cpu_s,
                "total_converged_increments": sta_info["total_converged_increments"],
                "cutback_floor_reached": sta_info["cutback_floor_reached"],
                "step1_hold": {
                    "u2_mm": s1_odb["rp_u2_mm"],
                    "rf2_kN": hold_rf2,
                    "rf2_continuity_vs_c0_terminal_pct": rf2_jump_pct,
                    "rf2_continuity_vs_c0_step1_pct": ((hold_rf2 - raw_donor["step1_rf2"]) / raw_donor["step1_rf2"]) * 100.0,
                    "e_el_kNmm": e_el_hold,
                    "e_frac_kNmm": e_frac_hold,
                    "e_tot_kNmm": e_tot_hold,
                    "e_el_delta_vs_c0_pct": ((e_el_hold - 0.11900896) / 0.11900896) * 100.0,
                    "e_frac_delta_vs_c0_pct": ((e_frac_hold - 0.0057432253) / 0.0057432253) * 100.0,
                    "e_tot_delta_vs_c0_pct": ((e_tot_hold - 0.12475218) / 0.12475218) * 100.0,
                    "d_elem_max": s1_odb["d_elem_max"],
                    "delta_d_min": s1_odb["delta_d_min"],
                    "delta_d_max": s1_odb["delta_d_max"],
                    "delta_d_rms": s1_odb["delta_d_rms"],
                    "healing_elems_lt_1e4": s1_odb["healing_elems_lt_1e4"],
                    "tip_x_elem_095_mm": s1_odb["tip_x_elem_095"],
                    "tip_y_elem_095_mm": s1_odb["tip_y_elem_095"],
                    "tip_advance_during_hold_mm": s1_odb["tip_x_elem_095"] - init_tip[0],
                },
                "step2_advance_terminal": {
                    "u2_mm": s2_odb["rp_u2_mm"],
                    "rf2_kN": s2_odb["rp_rf2_kN"],
                    "dat_terminal_u2_mm": dat_info["terminal_u2"],
                    "dat_terminal_rf2_kN": dat_info["terminal_rf2"],
                    "e_el_kNmm": step2_energy[-1]["e_el_kNmm"],
                    "e_frac_kNmm": step2_energy[-1]["e_frac_kNmm"],
                    "e_tot_kNmm": step2_energy[-1]["e_tot_kNmm"],
                    "d_elem_max": s2_odb["d_elem_max"],
                    "tip_x_elem_095_mm": s2_odb["tip_x_elem_095"],
                    "tip_y_elem_095_mm": s2_odb["tip_y_elem_095"],
                },
            }
            print("[%s] Solve rc=%d wall=%.2fs | Hold u2=%.10f RF2=%.6f kN (%.4f%% vs C0) | E_el=%.6f E_frac=%.6f E_tot=%.6f | tip_x=%.4f" % (
                key.upper(), rc_run, wall_s or 0.0,
                s1_odb["rp_u2_mm"], hold_rf2, rf2_jump_pct,
                e_el_hold, e_frac_hold, e_tot_hold, s1_odb["tip_x_elem_095"]
            ))

        results["runs"][key] = run_rec

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print("Wrote Phase 1 comparison summary to:", OUT_JSON)


if __name__ == "__main__":
    main()
