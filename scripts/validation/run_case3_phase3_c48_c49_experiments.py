# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_phase3_c48_c49_experiments.py
==========================================================
Phase 3 controlled local Abaqus comparison (C48 -> C49):
- Control (C49-Legacy-GP): Legacy c3_orch.transfer_gp_history (with H_1/3 tri bug + 4-GP mean)
- Candidate (C49-Patched-R2): Package 297 R2 transfer_gp_history (unmodified shared engine 6B421EB1...)

Keeps identical: C48 donor state (D8F51CA3...), C49 receiver mesh (22,850 elems, ECA0A9E0...),
nodal damage/displacement transfer, frozen UEL (CE8D5EDC...), material parameters,
solver controls (*STATIC, RIKS; u2: 0.2894 -> 0.2994 mm), and 1-CPU serial execution.
Deck diff is strictly confined to *INITIAL CONDITIONS, TYPE=SOLUTION (0 non-IC diffs).
"""

from __future__ import print_function, division

import argparse
import csv
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG297_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2")
PKG298_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "298_method_c_case3_defect_resolution_r1")
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
if PKG298_DIR not in sys.path:
    sys.path.insert(0, PKG298_DIR)

import case3_defect_resolution_orchestrator as orch  # noqa: E402

C48_PHYS_INP = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3",
    "phase1d_hold_force_investigation", "PK_METHOD_C_CASE3_CYCLE48_PHYS.inp"
)
C48_STATE_JSON = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3",
    "local_windows_full_run", "PK_METHOD_C_CASE3_CYCLE48_state.json"
)
C49_PHYS_INP = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3",
    "phase1b_wake_preserving_validation", "PK_METHOD_C_CASE3_CYCLE49_PHYS.inp"
)
R2_PATCHED_INP = os.path.join(PKG297_DIR, "PK_METHOD_C_CASE3_STAGE_C_C49_R2_PATCHED.inp")
FROZEN_UEL_PATH = os.path.join(PKG297_DIR, "f42_mixed_uel.for")
RUN_BASE = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase3_c48_c49")
OUT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_phase3_c48_c49_gp_comparison.json")

VS2022_DIR = r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools"
ONEAPI_SETVARS = r"C:\Program Files (x86)\Intel\oneAPI\setvars.bat"


def run_abaqus_cmd(work_dir, abaqus_args, timeout_s=7200):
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
        raise RuntimeError("Abaqus command timed out after %ds: %s" % (timeout_s, arg_str))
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
                "e_el_kNmm": float(r["E_elastic_kNmm"].strip()),
                "e_frac_kNmm": float(r["E_fracture_kNmm"].strip()),
                "e_tot_kNmm": float(r["E_total_kNmm"].strip()),
            })
    return rows


def extract_c49_odb_metrics(odb_path, initial_d_elem, out_json):
    helper = os.path.join(RUN_BASE, "_odb_phase3_extract.py")
    helper_code = '''# -*- coding: utf-8 -*-
import json, math, sys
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
        far_side_d_max = 0.0
        for pe, dv in sdv1_by_phys.items():
            el = inst.elements[pe - 1]
            xs = [node_coords[int(n)][0] for n in el.connectivity]
            ys = [node_coords[int(n)][1] for n in el.connectivity]
            cx = sum(xs) / float(len(xs))
            cy = sum(ys) / float(len(ys))
            if cx >= 46.0 and dv > far_side_d_max:
                far_side_d_max = dv
            if dv >= 0.95 and abs(cy - 60.0) <= 18.0 and cx >= 9.0:
                tip_cands.append((cx, cy))
        tip_cands.sort(key=lambda t: (t[0], -abs(t[1] - 60.0)), reverse=True)
        tip = tip_cands[0] if tip_cands else (10.0, 70.0)
        return {
            "increment": int(getattr(fr, "incrementNumber", -1)),
            "step_time": float(fr.frameValue),
            "rp_u2_mm": u_rp[1] if u_rp else None,
            "rp_rf2_kN": rf_rp[1] if rf_rp else None,
            "d_elem_max": max(d_vals) if d_vals else None,
            "d_elem_min": min(d_vals) if d_vals else None,
            "far_side_d_max": far_side_d_max,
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
    rc, _, txt = run_abaqus_cmd(RUN_BASE, ["python", helper, odb_path, out_json], timeout_s=600)
    if rc != 0:
        raise RuntimeError("ODB extract failed (rc=%d): %s" % (rc, txt))
    data = json.load(open(out_json, "r", encoding="utf-8"))
    for sname, sdata in data["steps"].items():
        sdv1 = {int(k): float(v) for k, v in sdata["last_frame"].pop("sdv1_by_phys").items()}
        diffs = [sdv1[e] - initial_d_elem[e] for e in sorted(initial_d_elem.keys())]
        sdata["last_frame"]["delta_d_min"] = min(diffs)
        sdata["last_frame"]["delta_d_max"] = max(diffs)
        sdata["last_frame"]["healing_elems_lt_1e4"] = sum(1 for x in diffs if x < -1.0e-4)
        sdata["last_frame"]["healing_elems_lt_1e3"] = sum(1 for x in diffs if x < -1.0e-3)
    return data


def prepare_decks():
    os.makedirs(RUN_BASE, exist_ok=True)
    legacy = orch._import_290()
    r2 = orch._import_297()

    with open(C48_STATE_JSON, "r", encoding="utf-8") as f:
        raw_c48 = json.load(f)
    u_nodal = {int(k): v for k, v in raw_c48["u_nodal"].items()}
    d_nodal = {int(k): float(v) for k, v in raw_c48["d_nodal"].items()}
    h_gp = {(int(k.split("_")[0]), int(k.split("_")[1])): float(v) for k, v in raw_c48["h_gp"].items()}

    d_mesh = legacy.parse_physical_inp(C48_PHYS_INP)
    r_mesh = legacy.parse_physical_inp(C49_PHYS_INP)
    _, recip_d = legacy.transfer_nodal_fields(d_mesh, u_nodal, d_nodal, r_mesh, slit_y=70.0, slit_a0=10.0)
    h_legacy = legacy.transfer_gp_history(d_mesh, h_gp, r_mesh, limiter_mode="convex_clamp", slit_y=70.0, slit_a0=10.0)

    initial_d_elem = {
        eid: sum(recip_d.get(n, 0.0) for n in conn) / float(len(conn))
        for eid, conn in r_mesh["elements"].items()
    }

    configs = {
        "c49_legacy_gp": {
            "job_name": "PK_C3_PHASE3_C49_LEGACY_GP",
            "label": "Control C49 (Legacy c3_orch.transfer_gp_history)",
            "h_gp": h_legacy,
        },
        "c49_patched_r2": {
            "job_name": "PK_C3_PHASE3_C49_PATCHED_R2",
            "label": "Patched C49 (Package 297 R2 shared-engine GP transfer)",
            "h_gp": None,  # Copy exact R2 patched deck to preserve bitwise 4C3B098A...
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
        if key == "c49_patched_r2":
            shutil.copy2(R2_PATCHED_INP, inp_path)
            assert orch.compute_sha256(inp_path) == "4C3B098A9BE3A63423040E2BCE50BCEE22CDBE38F53295623D026A04143822C5"
        else:
            r2.assemble_coupled_deck(
                receiver_phys_inp=C49_PHYS_INP,
                out_deck_path=inp_path,
                recip_d=recip_d,
                recip_h_gp=cfg["h_gp"],
                donor_u2=0.2894,
                target_u2=0.2994,
                cycle_idx=49,
                l0=0.2850,
                Gc=0.002280,
            )
        cfg["work_dir"] = wdir
        cfg["inp_path"] = inp_path
        cfg["inp_sha256"] = orch.compute_sha256(inp_path)
        deck_paths[key] = inp_path

    # Verify exact 0 non-IC line diffs between Control and Patched R2 decks
    la = open(deck_paths["c49_legacy_gp"], "r", encoding="utf-8").read().splitlines()
    lb = open(deck_paths["c49_patched_r2"], "r", encoding="utf-8").read().splitlines()
    assert len(la) == len(lb) == 160102
    ic_start = la.index("*INITIAL CONDITIONS, TYPE=SOLUTION")
    eq_start = la.index("*EQUATION")
    non_ic_diffs = sum(1 for i in range(len(la)) if not (ic_start < i < eq_start) and la[i] != lb[i])
    ic_diffs = sum(1 for i in range(ic_start + 1, eq_start) if la[i] != lb[i])
    assert non_ic_diffs == 0, "Expected 0 non-IC diffs, got %d" % non_ic_diffs
    assert ic_diffs == 2656, "Expected 2656 IC diffs, got %d" % ic_diffs

    return initial_d_elem, configs, non_ic_diffs, ic_diffs


def main():
    parser = argparse.ArgumentParser(description="Run Phase 3 C48 -> C49 legacy vs R2 patched Abaqus comparison")
    parser.add_argument("--datacheck-only", action="store_true")
    parser.add_argument("--cpus", type=int, default=1)
    args = parser.parse_args()

    initial_d_elem, configs, non_ic_diffs, ic_diffs = prepare_decks()
    print("Prepared C49 legacy vs R2 patched decks: total=160,102 lines, non_IC_diffs=%d, IC_diffs=%d" % (non_ic_diffs, ic_diffs))

    donor_rf2 = 2.311824
    donor_e_el = 0.33452
    donor_e_frac = 0.26196
    donor_e_tot = donor_e_el + donor_e_frac

    results = {
        "experiment": "PHASE3_C48_TO_C49_TRIANGLE_GP_TRANSFER_COMPARISON",
        "execution_environment": "Local Windows 11 PC, Abaqus 2024, Intel Fortran Compiler 2026.0 (ifx), %d CPU(s)" % args.cpus,
        "deck_isolation": {"total_lines": 160102, "non_ic_diffs": non_ic_diffs, "ic_diffs": ic_diffs},
        "donor_c48_reference": {
            "u2_mm": 0.2894,
            "rf2_kN": donor_rf2,
            "e_el_kNmm": donor_e_el,
            "e_frac_kNmm": donor_e_frac,
            "e_tot_kNmm": donor_e_tot,
        },
        "runs": {},
    }

    for key in ("c49_legacy_gp", "c49_patched_r2"):
        cfg = configs[key]
        wdir = cfg["work_dir"]
        jname = cfg["job_name"]

        dc_dir = os.path.join(wdir, "dc")
        os.makedirs(dc_dir, exist_ok=True)
        shutil.copy2(os.path.join(wdir, "f42_mixed_uel.for"), os.path.join(dc_dir, "f42_mixed_uel.for"))
        shutil.copy2(os.path.join(wdir, "abaqus_v6.env"), os.path.join(dc_dir, "abaqus_v6.env"))
        shutil.copy2(cfg["inp_path"], os.path.join(dc_dir, jname + ".inp"))
        dc_job = jname + "_DC"
        rc_dc, dt_dc, out_dc = run_abaqus_cmd(
            dc_dir, ["job=" + dc_job, "input=" + jname, "user=f42_mixed_uel.for", "cpus=%d" % args.cpus, "datacheck", "interactive"],
            timeout_s=600,
        )
        dc_dat = os.path.join(dc_dir, dc_job + ".dat")
        dc_txt = open(dc_dat, "r", encoding="utf-8", errors="replace").read() if os.path.isfile(dc_dat) else ""
        dc_pass = (rc_dc == 0 and "***ERROR" not in dc_txt)
        print("[%s] Datacheck rc=%d dt=%.2fs pass=%s" % (key, rc_dc, dt_dc, dc_pass))
        if not dc_pass:
            raise RuntimeError("Datacheck failed for %s:\n%s" % (key, out_dc))

        rec = {
            "label": cfg["label"],
            "job_name": jname,
            "inp_sha256": cfg["inp_sha256"],
            "datacheck": {"rc": rc_dc, "walltime_s": round(dt_dc, 3), "pass": dc_pass},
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
                print("[%s] Reusing completed outputs" % key)
            else:
                rc_run, dt_run, _ = run_abaqus_cmd(
                    wdir, ["job=" + jname, "input=" + jname, "user=f42_mixed_uel.for", "cpus=%d" % args.cpus, "interactive"],
                    timeout_s=7200,
                )
                if os.path.isfile(csv_path):
                    shutil.copy2(csv_path, saved_csv_path)
            dat_path = os.path.join(wdir, jname + ".dat")
            dat_txt = open(dat_path, "r", encoding="utf-8", errors="replace").read() if os.path.isfile(dat_path) else ""
            m_cpu = re.findall(r"TOTAL CPU TIME \(SEC\)\s*=\s*([0-9E.+\-]+)", dat_txt)
            m_wall = re.findall(r"WALLCLOCK TIME \(SEC\)\s*=\s*([0-9E.+\-]+)", dat_txt)
            cpu_s = float(m_cpu[-1]) if m_cpu else None
            wall_s = float(m_wall[-1]) if m_wall else (round(dt_run, 3) if dt_run is not None else None)
            sta_info = orch.parse_sta_file(sta_path)
            dat_info = orch.extract_rf_u_from_dat(dat_path, sta_path=sta_path)
            energy_rows = read_uel_energy_csv(saved_csv_path)
            s1_e = [r for r in energy_rows if r["step"] == 1][-1]
            s2_e = [r for r in energy_rows if r["step"] == 2][-1]
            odb_metrics = extract_c49_odb_metrics(odb_path, initial_d_elem, os.path.join(wdir, jname + "_phase3_metrics.json"))
            s1_o = odb_metrics["steps"]["Step-1-Hold"]["last_frame"]
            s2_o = odb_metrics["steps"]["Step-2-Advance"]["last_frame"]

            rec["solver"] = {
                "rc": rc_run,
                "walltime_s": wall_s,
                "cpu_time_s": cpu_s,
                "total_converged_increments": sta_info["total_converged_increments"],
                "cutback_floor_reached": sta_info["cutback_floor_reached"],
                "step1_hold": {
                    "u2_mm": s1_o["rp_u2_mm"],
                    "rf2_kN": s1_o["rp_rf2_kN"],
                    "rf2_delta_pct": ((s1_o["rp_rf2_kN"] - donor_rf2) / donor_rf2) * 100.0,
                    "e_el_kNmm": s1_e["e_el_kNmm"],
                    "e_frac_kNmm": s1_e["e_frac_kNmm"],
                    "e_tot_kNmm": s1_e["e_tot_kNmm"],
                    "e_el_delta_pct": ((s1_e["e_el_kNmm"] - donor_e_el) / donor_e_el) * 100.0,
                    "e_frac_delta_pct": ((s1_e["e_frac_kNmm"] - donor_e_frac) / donor_e_frac) * 100.0,
                    "e_tot_delta_pct": ((s1_e["e_tot_kNmm"] - donor_e_tot) / donor_e_tot) * 100.0,
                    "delta_d_min": s1_o["delta_d_min"],
                    "healing_elems_lt_1e4": s1_o["healing_elems_lt_1e4"],
                    "healing_elems_lt_1e3": s1_o["healing_elems_lt_1e3"],
                },
                "step2_advance_terminal": {
                    "u2_mm": s2_o["rp_u2_mm"],
                    "rf2_kN": s2_o["rp_rf2_kN"],
                    "dat_u2_mm": dat_info["terminal_u2"],
                    "dat_rf2_kN": dat_info["terminal_rf2"],
                    "e_el_kNmm": s2_e["e_el_kNmm"],
                    "e_frac_kNmm": s2_e["e_frac_kNmm"],
                    "e_tot_kNmm": s2_e["e_tot_kNmm"],
                    "delta_d_min": s2_o["delta_d_min"],
                    "healing_elems_lt_1e4": s2_o["healing_elems_lt_1e4"],
                    "far_side_d_max": s2_o["far_side_d_max"],
                    "tip_x_elem_095_mm": s2_o["tip_x_elem_095"],
                },
            }
            print("[%s] Solve rc=%d wall=%ss | Hold RF2=%.6f kN (%.4f%%) | E_el=%.6f E_frac=%.6f | Step2 term u2=%.6f RF2=%.6f" % (
                key, rc_run, wall_s, s1_o["rp_rf2_kN"], rec["solver"]["step1_hold"]["rf2_delta_pct"],
                s1_e["e_el_kNmm"], s1_e["e_frac_kNmm"], s2_o["rp_u2_mm"], s2_o["rp_rf2_kN"]
            ))

        results["runs"][key] = rec

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print("Wrote Phase 3 comparison to:", OUT_JSON)


if __name__ == "__main__":
    main()
