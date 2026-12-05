#!/usr/bin/env python3
"""
Extract complete Case 3 sensitivity (w_half=1.5 mm: Jobs 1425369 Cycles 0-27 + 1425778 Cycles 28-60),
baseline Case 3 (w_half=1.0 mm: Job 1425070) curves/tips, and Case 5 RIKS normal (Job 1425705)
metrics/curves from the HPC cluster into lightweight JSON bundles.
"""

from __future__ import print_function
import glob
import hashlib
import json
import os
import re
import sys

W15_INIT_DIR = "/scratchtemp/pr21vyci/runs/post_meeting_dec2/case3_sensitivity_w15"
W15_RES_DIR = "/scratch/pr21vyci/runs/post_meeting_dec2/case3_sensitivity_w15_resume"
W10_BASE_DIR = "/scratchtemp/pr21vyci/runs/cost_analysis_extended/case3_method_c"
C5_RIKS_DIR = "/scratch/pr21vyci/runs/normal_baseline_resolution/case5_normal_riks"
C5_STAT_DIR = "/scratchtemp/pr21vyci/runs/cost_analysis_extended/case5_normal"
C5_MC_DIR = "/scratchtemp/pr21vyci/runs/cost_analysis_extended/case5_method_c"


def sha256_file(path):
    if not os.path.isfile(path):
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().upper()


def parse_abaqus_sta(sta_path):
    if not os.path.isfile(sta_path):
        return {
            "exists": False,
            "converged_incs": 0,
            "cutbacks": 0,
            "attempts": 0,
            "sta_total_iters": 0,
            "step_conv": {},
            "step_cutbacks": {},
            "riks_neg_dlpf_count": 0,
            "riks_lpf_reversals": 0,
            "last_converged": None,
            "last_unconverged": None,
        }
    step_conv = {}
    step_cutbacks = {}
    sta_total_iters = 0
    neg_lpf_count = 0
    prev_lpf = None
    lpf_reversals = 0
    last_conv = None
    last_unconv = None
    with open(sta_path, "r", errors="replace") as f:
        for line in f:
            s = line.strip().split()
            if len(s) >= 8:
                try:
                    st = int(s[0])
                    inc = int(s[1])
                    att_s = s[2].upper()
                    tot_it = int(s[5])
                    sta_total_iters += tot_it
                    is_riks = (s[-1].upper() == "R")
                    lpf = float(s[6]) if is_riks else float(s[7])
                    dlpf = float(s[7]) if is_riks else float(s[8])
                    if "U" in att_s:
                        step_cutbacks[st] = step_cutbacks.get(st, 0) + 1
                        last_unconv = {
                            "step": st, "inc": inc, "att": att_s,
                            "lpf": lpf, "dlpf": dlpf, "riks": is_riks,
                        }
                    else:
                        step_conv[st] = step_conv.get(st, 0) + 1
                        last_conv = {
                            "step": st, "inc": inc, "att": att_s,
                            "lpf": lpf, "dlpf": dlpf, "riks": is_riks,
                        }
                        if is_riks:
                            if dlpf < 0.0:
                                neg_lpf_count += 1
                            if prev_lpf is not None and lpf < prev_lpf:
                                lpf_reversals += 1
                            prev_lpf = lpf
                except Exception:
                    pass
    conv_tot = sum(step_conv.values())
    cut_tot = sum(step_cutbacks.values())
    return {
        "exists": True,
        "converged_incs": conv_tot,
        "cutbacks": cut_tot,
        "attempts": conv_tot + cut_tot,
        "sta_total_iters": sta_total_iters,
        "step_conv": step_conv,
        "step_cutbacks": step_cutbacks,
        "riks_neg_dlpf_count": neg_lpf_count,
        "riks_lpf_reversals": lpf_reversals,
        "last_converged": last_conv,
        "last_unconverged": last_unconv,
    }


def parse_abaqus_msg(msg_path):
    if not os.path.isfile(msg_path):
        return {
            "exists": False,
            "msg_iterations": 0,
            "peak_memory_mb": 0.0,
            "wall_time_s": 0.0,
            "cpu_time_s": 0.0,
            "user_time_s": 0.0,
            "sys_time_s": 0.0,
            "errors": [],
            "warnings_count": 0,
        }
    iterations = 0
    peak_memory_mb = 0.0
    wall_time_s = 0.0
    cpu_time_s = 0.0
    user_time_s = 0.0
    sys_time_s = 0.0
    errors = []
    warnings_count = 0
    with open(msg_path, "r", errors="replace") as f:
        for line in f:
            u = line.upper()
            if "ITERATION" in u and ("SUMMARY" in u or "EQUILIBRIUM" in u or "ITERATION NUMBER" in u):
                iterations += 1
            if "***ERROR" in u:
                errors.append(line.strip())
            if "***WARNING" in u:
                warnings_count += 1
            if "MEMORY PEAK (GB)" in u:
                m = re.search(r"MEMORY PEAK\s*\(GB\)\s*=\s*([\d.]+)", line, re.IGNORECASE)
                if m:
                    peak_memory_mb = max(peak_memory_mb, float(m.group(1)) * 1024.0)
            elif "WALLCLOCK TIME (SEC)" in u:
                m = re.search(r"WALLCLOCK TIME\s*\(SEC\)\s*=\s*([\d.E+-]+)", line, re.IGNORECASE)
                if m:
                    wall_time_s = float(m.group(1))
            elif "TOTAL CPU TIME (SEC)" in u:
                m = re.search(r"TOTAL CPU TIME\s*\(SEC\)\s*=\s*([\d.E+-]+)", line, re.IGNORECASE)
                if m:
                    cpu_time_s = float(m.group(1))
            elif "USER TIME (SEC)" in u:
                m = re.search(r"USER TIME\s*\(SEC\)\s*=\s*([\d.E+-]+)", line, re.IGNORECASE)
                if m:
                    user_time_s = float(m.group(1))
            elif "SYSTEM TIME (SEC)" in u:
                m = re.search(r"SYSTEM TIME\s*\(SEC\)\s*=\s*([\d.E+-]+)", line, re.IGNORECASE)
                if m:
                    sys_time_s = float(m.group(1))
            else:
                m_mem = re.search(r"(\d+(?:\.\d+)?)\s*(?:M[Bb]|MEGABYTES)", line)
                if m_mem:
                    val = float(m_mem.group(1))
                    if val > peak_memory_mb:
                        peak_memory_mb = val
    return {
        "exists": True,
        "msg_iterations": iterations,
        "peak_memory_mb": round(peak_memory_mb, 1),
        "wall_time_s": round(wall_time_s, 2),
        "cpu_time_s": round(cpu_time_s, 2),
        "user_time_s": round(user_time_s, 2),
        "sys_time_s": round(sys_time_s, 2),
        "errors": errors[-10:],
        "warnings_count": warnings_count,
    }


def parse_inp_stats(inp_path, phys_inp_path=None):
    target = inp_path if (inp_path and os.path.isfile(inp_path)) else phys_inp_path
    if not target or not os.path.isfile(target):
        return {"nodes": 0, "physical_elements": 0, "total_elements": 0, "active_dofs": 0, "exists": False}
    nodes = 0
    u1 = 0
    u3 = 0
    cpe = 0
    mode = None
    with open(target, "r", errors="replace") as f:
        for raw in f:
            l = raw.strip()
            if not l or l.startswith("**"):
                continue
            if l.startswith("*"):
                mode = None
                u = l.upper()
                if u.startswith("*NODE") and not u.startswith("*NODE PRINT") and not u.startswith("*NODE OUTPUT") and not u.startswith("*NODEFILE"):
                    mode = "NODE"
                elif "*ELEMENT" in u and "TYPE=U1" in u:
                    mode = "U1"
                elif "*ELEMENT" in u and "TYPE=U3" in u:
                    mode = "U3"
                elif "*ELEMENT" in u and ("TYPE=CPE" in u or "TYPE=CPS" in u):
                    mode = "CPE"
                continue
            if mode == "NODE":
                nodes += 1
            elif mode == "U1":
                u1 += 1
            elif mode == "U3":
                u3 += 1
            elif mode == "CPE":
                cpe += 1
    phys = (u1 + u3) if (u1 + u3) > 0 else cpe
    tot = phys * 3
    dofs = (nodes - 1) * 3 + 2 if nodes > 1 else 0
    return {
        "nodes": nodes,
        "physical_elements": phys,
        "total_elements": tot,
        "active_dofs": dofs,
        "exists": True,
    }


def parse_dat_rf(dat_path):
    if not os.path.isfile(dat_path):
        return {"exists": False, "points": []}
    points = []
    with open(dat_path, "r", errors="replace") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) >= 3 and parts[0] == "999999":
                try:
                    u2 = float(parts[1])
                    rf2 = float(parts[2])
                    points.append((u2, rf2))
                except ValueError:
                    pass
    if not points:
        return {"exists": True, "points": []}
    peak_idx = max(range(len(points)), key=lambda i: abs(points[i][1]))
    du_reversals = sum(1 for i in range(1, len(points)) if points[i][0] < points[i - 1][0])
    return {
        "exists": True,
        "count": len(points),
        "step1_u2_mm": round(points[0][0], 6),
        "step1_rf2_kn": round(points[0][1], 6),
        "peak_u2_mm": round(points[peak_idx][0], 6),
        "peak_rf2_kn": round(points[peak_idx][1], 6),
        "terminal_u2_mm": round(points[-1][0], 6),
        "terminal_rf2_kn": round(points[-1][1], 6),
        "u2_reversals_snapback_count": du_reversals,
        "points": [[round(u, 8), round(r, 8)] for u, r in points],
    }


def parse_state_scalars(state_path):
    if not os.path.isfile(state_path):
        return {"exists": False}
    with open(state_path, "r") as f:
        d = json.load(f)
    out = {"exists": True}
    for k, v in d.items():
        if not isinstance(v, (list, dict)):
            out[k] = v
    if "d_nodal" in d and isinstance(d["d_nodal"], dict) and d["d_nodal"]:
        out["d_max_nodal"] = max(float(x) for x in d["d_nodal"].values())
    return out


def extract_case3_run(mode_label, base_dir_c0_27, base_dir_c28_60):
    jobs = ["PK_METHOD_C_CASE3_COARSE_JOB1"] + ["PK_METHOD_C_CASE3_CYCLE%d" % i for i in range(1, 61)]
    cycle_records = []
    all_rf_points = [[0.0, 0.0]]
    gates = []
    prev_term_rf2 = None
    total_wall = 0.0
    total_cpu = 0.0
    total_wall_c0_27 = 0.0
    total_wall_c28_60 = 0.0
    total_cpu_c0_27 = 0.0
    total_cpu_c28_60 = 0.0
    total_incs = 0
    total_cutbacks = 0
    total_sta_iters = 0
    total_msg_iters = 0
    peak_mem = 0.0
    peak_elems = 0
    peak_dofs = 0
    peak_rf2 = 0.0
    peak_rf2_u2 = 0.0
    d_max_series = []
    d_monotonic = True
    max_d_so_far = -1.0

    for idx, job in enumerate(jobs):
        c_dir = base_dir_c0_27 if idx <= 27 else base_dir_c28_60
        source_job = "1425369" if (mode_label == "w15" and idx <= 27) else ("1425778" if mode_label == "w15" else "1425070")
        msg_d = parse_abaqus_msg(os.path.join(c_dir, job + ".msg"))
        sta_d = parse_abaqus_sta(os.path.join(c_dir, job + ".sta"))
        inp_d = parse_inp_stats(
            os.path.join(c_dir, job + ".inp"),
            os.path.join(c_dir, job + "_PHYS.inp"),
        )
        dat_d = parse_dat_rf(os.path.join(c_dir, job + ".dat"))
        st_d = parse_state_scalars(os.path.join(c_dir, job + "_state.json"))

        total_wall += msg_d["wall_time_s"]
        total_cpu += msg_d["cpu_time_s"]
        if idx <= 27:
            total_wall_c0_27 += msg_d["wall_time_s"]
            total_cpu_c0_27 += msg_d["cpu_time_s"]
        else:
            total_wall_c28_60 += msg_d["wall_time_s"]
            total_cpu_c28_60 += msg_d["cpu_time_s"]

        total_incs += sta_d["converged_incs"]
        total_cutbacks += sta_d["cutbacks"]
        total_sta_iters += sta_d["sta_total_iters"]
        total_msg_iters += msg_d["msg_iterations"]
        peak_mem = max(peak_mem, msg_d["peak_memory_mb"])
        peak_elems = max(peak_elems, inp_d["physical_elements"])
        peak_dofs = max(peak_dofs, inp_d["active_dofs"])

        if dat_d.get("peak_rf2_kn") is not None and dat_d["peak_rf2_kn"] > peak_rf2:
            peak_rf2 = dat_d["peak_rf2_kn"]
            peak_rf2_u2 = dat_d["peak_u2_mm"]

        if dat_d.get("points"):
            all_rf_points.extend(dat_d["points"])

        gate_info = None
        if idx > 0 and prev_term_rf2 is not None and dat_d.get("step1_rf2_kn") is not None:
            post_rf2 = dat_d["step1_rf2_kn"]
            delta_rf2 = post_rf2 - prev_term_rf2
            delta_pct = (delta_rf2 / prev_term_rf2) * 100.0 if abs(prev_term_rf2) > 1e-9 else 0.0
            passed = abs(delta_pct) <= 5.0
            gate_info = {
                "cycle": idx,
                "donor_term_rf2_kn": round(prev_term_rf2, 6),
                "step1_reequilibration_rf2_kn": round(post_rf2, 6),
                "delta_rf2_kn": round(delta_rf2, 6),
                "delta_pct": round(delta_pct, 4),
                "passed": passed,
            }
            gates.append(gate_info)

        if dat_d.get("terminal_rf2_kn") is not None:
            prev_term_rf2 = dat_d["terminal_rf2_kn"]

        d_val = st_d.get("d_max_nodal")
        if d_val is not None:
            if d_val + 1e-6 < max_d_so_far:
                d_monotonic = False
            max_d_so_far = max(max_d_so_far, d_val)
            d_max_series.append(round(d_val, 6))

        rec = {
            "cycle": idx,
            "job_name": job,
            "source_pbs_job": source_job,
            "wall_time_s": msg_d["wall_time_s"],
            "cpu_time_s": msg_d["cpu_time_s"],
            "converged_increments": sta_d["converged_incs"],
            "cutbacks": sta_d["cutbacks"],
            "sta_total_iters": sta_d["sta_total_iters"],
            "msg_iterations": msg_d["msg_iterations"],
            "physical_elements": inp_d["physical_elements"],
            "nodes": inp_d["nodes"],
            "active_dofs": inp_d["active_dofs"],
            "step1_rf2_kn": dat_d.get("step1_rf2_kn"),
            "peak_rf2_kn": dat_d.get("peak_rf2_kn"),
            "terminal_rf2_kn": dat_d.get("terminal_rf2_kn"),
            "terminal_u2_mm": dat_d.get("terminal_u2_mm"),
            "tip_x_mm": st_d.get("tip_x"),
            "tip_y_mm": st_d.get("tip_y"),
            "d_max": d_val,
            "gate": gate_info,
        }
        cycle_records.append(rec)

    gate_failures = [g for g in gates if not g["passed"]]
    pre_sev_gates = [g for g in gates if g["cycle"] <= 21]
    pre_sev_pass = sum(1 for g in pre_sev_gates if g["passed"])
    term_rf2 = cycle_records[-1]["terminal_rf2_kn"]
    term_u2 = cycle_records[-1]["terminal_u2_mm"]
    load_drop_pct = ((peak_rf2 - term_rf2) / peak_rf2 * 100.0) if (peak_rf2 and term_rf2 is not None) else None

    return {
        "mode_label": mode_label,
        "total_cycles": 60,
        "total_jobs": len(jobs),
        "solver_wall_time_s": round(total_wall, 2),
        "solver_cpu_time_s": round(total_cpu, 2),
        "solver_wall_c0_27_s": round(total_wall_c0_27, 2),
        "solver_wall_c28_60_s": round(total_wall_c28_60, 2),
        "solver_cpu_c0_27_s": round(total_cpu_c0_27, 2),
        "solver_cpu_c28_60_s": round(total_cpu_c28_60, 2),
        "total_increments": total_incs,
        "total_cutbacks": total_cutbacks,
        "total_sta_iters": total_sta_iters,
        "total_msg_iters": total_msg_iters,
        "peak_memory_mb": round(peak_mem, 1),
        "initial_elements": cycle_records[0]["physical_elements"],
        "peak_elements": peak_elems,
        "terminal_elements": cycle_records[-1]["physical_elements"],
        "peak_active_dofs": peak_dofs,
        "peak_rf2_kn": round(peak_rf2, 6),
        "peak_rf2_u2_mm": round(peak_rf2_u2, 6),
        "terminal_rf2_kn": term_rf2,
        "terminal_displacement_mm": term_u2,
        "terminal_rf2_pct_of_peak": round((term_rf2 / peak_rf2) * 100.0, 4) if (peak_rf2 and term_rf2 is not None) else None,
        "load_drop_pct": round(load_drop_pct, 4) if load_drop_pct is not None else None,
        "terminal_tip_x_mm": cycle_records[-1]["tip_x_mm"],
        "terminal_tip_y_mm": cycle_records[-1]["tip_y_mm"],
        "force_continuity_gates_evaluated": len(gates),
        "force_continuity_gates_passed": len(gates) - len(gate_failures),
        "force_continuity_gate_failures": len(gate_failures),
        "force_continuity_pass_rate_pct": round(((len(gates) - len(gate_failures)) / float(len(gates))) * 100.0, 2) if gates else 100.0,
        "pre_severance_c1_21_passed": pre_sev_pass,
        "pre_severance_c1_21_total": len(pre_sev_gates),
        "damage_monotonicity_pass": d_monotonic,
        "d_max_series": d_max_series,
        "per_cycle_metrics": cycle_records,
        "rf_curve_points": all_rf_points,
    }


def extract_case5():
    out = {}
    for label, d_path, job in [
        ("case5_normal_riks_1425705", C5_RIKS_DIR, "PK_NORM_CASE5_RIKS"),
        ("case5_normal_static_1425228", C5_STAT_DIR, "PK_COST_CASE5_NORMAL"),
    ]:
        sta_d = parse_abaqus_sta(os.path.join(d_path, job + ".sta"))
        msg_d = parse_abaqus_msg(os.path.join(d_path, job + ".msg"))
        dat_d = parse_dat_rf(os.path.join(d_path, job + ".dat"))
        inp_d = parse_inp_stats(os.path.join(d_path, job + ".inp"))
        uel_sha = sha256_file(os.path.join(d_path, "f42_mixed_uel.for"))
        metrics_json = None
        mj_path = os.path.join(d_path, "case5_normal_riks_metrics.json" if label.endswith("1425705") else "case5_normal_metrics.json")
        if os.path.isfile(mj_path):
            with open(mj_path, "r") as f:
                metrics_json = json.load(f)
        out[label] = {
            "run_dir": d_path,
            "job_name": job,
            "uel_sha256": uel_sha,
            "sta": sta_d,
            "msg": msg_d,
            "inp": inp_d,
            "dat": dat_d,
            "existing_metrics_json": metrics_json,
        }

    # Also extract Case 5 Method C (1425158) RF curve
    mc_jobs = ["PK_METHOD_C_CASE5_COARSE_JOB1"] + ["PK_METHOD_C_CASE5_CYCLE%d" % i for i in range(1, 5)]
    mc_pts = [[0.0, 0.0]]
    mc_cycles = []
    for i, job in enumerate(mc_jobs):
        dat_d = parse_dat_rf(os.path.join(C5_MC_DIR, job + ".dat"))
        sta_d = parse_abaqus_sta(os.path.join(C5_MC_DIR, job + ".sta"))
        msg_d = parse_abaqus_msg(os.path.join(C5_MC_DIR, job + ".msg"))
        if dat_d.get("points"):
            mc_pts.extend(dat_d["points"])
        mc_cycles.append({
            "cycle": i,
            "job_name": job,
            "sta": sta_d,
            "msg": msg_d,
            "peak_rf2_kn": dat_d.get("peak_rf2_kn"),
            "terminal_rf2_kn": dat_d.get("terminal_rf2_kn"),
            "terminal_u2_mm": dat_d.get("terminal_u2_mm"),
        })
    out["case5_method_c_1425158"] = {
        "run_dir": C5_MC_DIR,
        "uel_sha256": sha256_file(os.path.join(C5_MC_DIR, "f42_mixed_uel.for")),
        "cycles": mc_cycles,
        "rf_curve_points": mc_pts,
    }
    return out


def main():
    w15_c27_sha = sha256_file(os.path.join(W15_RES_DIR, "PK_METHOD_C_CASE3_CYCLE27_state.json"))
    w15_uel_sha = sha256_file(os.path.join(W15_RES_DIR, "f42_mixed_uel.for"))
    w15 = extract_case3_run("w15", W15_INIT_DIR, W15_RES_DIR)
    w15["verified_cycle27_state_sha256"] = w15_c27_sha
    w15["verified_uel_sha256"] = w15_uel_sha

    w10 = extract_case3_run("w10", W10_BASE_DIR, W10_BASE_DIR)
    w10["verified_uel_sha256"] = sha256_file(os.path.join(W10_BASE_DIR, "f42_mixed_uel.for"))

    case3_bundle = {
        "w15_sensitivity_1425369_plus_1425778": w15,
        "w10_baseline_1425070": w10,
    }
    out_c3 = "/scratchtemp/pr21vyci/runs/post_meeting_dec2_case3_sensitivity_bundle.json"
    with open(out_c3, "w") as f:
        json.dump(case3_bundle, f, indent=2)
    print("WROTE", out_c3, "size", os.path.getsize(out_c3))

    case5_bundle = extract_case5()
    out_c5 = "/scratchtemp/pr21vyci/runs/normal_baseline_case5_riks_bundle.json"
    with open(out_c5, "w") as f:
        json.dump(case5_bundle, f, indent=2)
    print("WROTE", out_c5, "size", os.path.getsize(out_c5))


if __name__ == "__main__":
    main()
