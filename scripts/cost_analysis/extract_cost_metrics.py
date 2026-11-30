# -*- coding: utf-8 -*-
"""
scripts/cost_analysis/extract_cost_metrics.py
=============================================
Automated extraction and auditing of computational cost metrics from Abaqus run directories:
- Wall-clock time (total elapsed)
- CPU time (user + system)
- Total Abaqus increments and iterations (from .sta and .msg)
- Peak memory usage (from .msg)
- Element and node counts, active degrees of freedom (DOFs)
- Output size on disk: pre-purge scratch with exact additive breakdown (ODB, logs, temp solver, json, other) and post-purge retained size
- Physical observables: peak RF2, terminal RF2, terminal displacement
- Method C specific metrics: adaptive cycle count, per-transfer gate values (force continuity, healing), damage monotonicity

Produces standardized JSON and CSV summaries conforming to METHOD_C_COST_ANALYSIS_V1 / EXTENDED.
"""

from __future__ import print_function, division
import os
import sys
import re
import json
import glob


def parse_abaqus_log(log_path):
    """Extracts CPU time and wall-clock elapsed time from Abaqus .log file."""
    cpu_time_s = 0.0
    wall_time_s = 0.0
    if not os.path.isfile(log_path):
        return {"cpu_time_s": cpu_time_s, "wall_time_s": wall_time_s, "found": False}

    with open(log_path, "r") as f:
        content = f.read()

    m_cpu = re.search(r"Total CPU time\s*:\s*([\d.]+)\s*seconds", content, re.IGNORECASE)
    if m_cpu:
        cpu_time_s = float(m_cpu.group(1))
    else:
        m_user = re.search(r"User time\s*:\s*([\d.]+)\s*seconds", content, re.IGNORECASE)
        m_sys = re.search(r"System time\s*:\s*([\d.]+)\s*seconds", content, re.IGNORECASE)
        if m_user:
            cpu_time_s += float(m_user.group(1))
        if m_sys:
            cpu_time_s += float(m_sys.group(1))

    m_wall = re.search(r"Elapsed time\s*:\s*([\d.]+)\s*seconds", content, re.IGNORECASE)
    if m_wall:
        wall_time_s = float(m_wall.group(1))

    return {
        "cpu_time_s": round(cpu_time_s, 2),
        "wall_time_s": round(wall_time_s, 2),
        "found": True
    }


def parse_abaqus_sta(sta_path):
    """Extracts total increments and cutbacks from Abaqus .sta file."""
    if not os.path.isfile(sta_path):
        return {"total_increments": 0, "cutbacks": 0, "steps": {}, "found": False}

    increments = 0
    cutbacks = 0
    steps = {}

    with open(sta_path, "r") as f:
        for line in f:
            line_str = line.strip()
            if not line_str:
                continue
            if line_str.startswith("SUMMARY") or line_str.startswith("STEP") or line_str.startswith("-") or line_str.startswith("STATUS"):
                continue
            parts = line_str.split()
            if len(parts) >= 6:
                try:
                    step_id = int(parts[0])
                    inc_id = int(parts[1])
                    increments += 1
                    if step_id not in steps:
                        steps[step_id] = 0
                    steps[step_id] += 1
                except ValueError:
                    if "1U" in line_str or "CUTBACK" in line_str:
                        cutbacks += 1

    return {
        "total_increments": increments,
        "cutbacks": cutbacks,
        "steps": steps,
        "found": True
    }


def parse_abaqus_msg(msg_path):
    """Extracts total equilibrium iterations, peak memory usage, and job time summary from Abaqus .msg file."""
    if not os.path.isfile(msg_path):
        return {
            "total_iterations": 0, "peak_memory_mb": 0.0,
            "wall_time_s": 0.0, "cpu_time_s": 0.0, "user_time_s": 0.0, "sys_time_s": 0.0,
            "found": False
        }

    iterations = 0
    peak_memory_mb = 0.0
    wall_time_s = 0.0
    cpu_time_s = 0.0
    user_time_s = 0.0
    sys_time_s = 0.0

    with open(msg_path, "r", errors="ignore") as f:
        for line in f:
            u = line.upper()
            if "ITERATION" in u and ("SUMMARY" in u or "EQUILIBRIUM" in u or "ITERATION NUMBER" in u):
                iterations += 1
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
        "total_iterations": iterations,
        "peak_memory_mb": round(peak_memory_mb, 1),
        "wall_time_s": round(wall_time_s, 2),
        "cpu_time_s": round(cpu_time_s, 2),
        "user_time_s": round(user_time_s, 2),
        "sys_time_s": round(sys_time_s, 2),
        "found": True
    }


def parse_abaqus_inp_stats(inp_path):
    """Extracts element and node counts, and computes total active DOFs."""
    if not os.path.isfile(inp_path):
        return {"nodes": 0, "physical_elements": 0, "total_elements": 0, "active_dofs": 0, "found": False}

    nodes = 0
    u1_elements = 0
    u3_elements = 0
    in_nodes = False
    in_u1 = False
    in_u3 = False

    with open(inp_path, "r") as f:
        for line in f:
            l = line.strip()
            if not l or l.startswith("**"):
                continue
            if l.startswith("*"):
                in_nodes = False
                in_u1 = False
                in_u3 = False
                u = l.upper()
                if u.startswith("*NODE") and not u.startswith("*NODE PRINT") and not u.startswith("*NODE OUTPUT") and not u.startswith("*NODEFILE"):
                    in_nodes = True
                elif "*ELEMENT" in u and "TYPE=U1" in u:
                    in_u1 = True
                elif "*ELEMENT" in u and "TYPE=U3" in u:
                    in_u3 = True
                continue
            if in_nodes:
                nodes += 1
            elif in_u1:
                u1_elements += 1
            elif in_u3:
                u3_elements += 1

    phys_elements = u1_elements + u3_elements
    total_elements = phys_elements * 3  # 3-layer formulation
    active_dofs = (nodes - 1) * 3 + 2 if nodes > 1 else 0

    return {
        "nodes": nodes,
        "physical_elements": phys_elements,
        "total_elements": total_elements,
        "active_dofs": active_dofs,
        "found": True
    }


def parse_abaqus_dat_forces(dat_path):
    """Extracts peak RF2, terminal RF2, and terminal U2 from Abaqus .dat file for node set N_RP."""
    if not os.path.isfile(dat_path):
        return {"peak_rf2_kn": None, "terminal_rf2_kn": None, "terminal_u2_mm": None, "found": False}

    u2_values = []
    rf2_values = []

    with open(dat_path, "r", errors="ignore") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) >= 3 and parts[0] == "999999":
                try:
                    u2 = float(parts[1])
                    rf2 = float(parts[2])
                    u2_values.append(u2)
                    rf2_values.append(rf2)
                except ValueError:
                    pass

    if u2_values:
        return {
            "peak_rf2_kn": round(max(rf2_values), 6),
            "terminal_rf2_kn": round(rf2_values[-1], 6),
            "terminal_u2_mm": round(u2_values[-1], 6),
            "found": True
        }
    return {"peak_rf2_kn": None, "terminal_rf2_kn": None, "terminal_u2_mm": None, "found": False}


def compute_directory_output_size(run_dir):
    """
    Computes disk usage of simulation outputs with exact additive pre-purge breakdown
    and post-purge retained estimate.
    """
    odb_bytes = 0
    logs_bytes = 0
    temp_solver_bytes = 0
    json_bytes = 0
    other_bytes = 0

    if not os.path.isdir(run_dir):
        return {
            "pre_purge_total_mb": 0.0,
            "odb_mb": 0.0,
            "logs_mb": 0.0,
            "temp_solver_mb": 0.0,
            "json_mb": 0.0,
            "other_mb": 0.0,
            "post_purge_retained_mb": 0.0,
            "breakdown_exact_sum": 0.0
        }

    for root, dirs, files in os.walk(run_dir):
        for f in files:
            fp = os.path.join(root, f)
            try:
                sz = os.path.getsize(fp)
            except OSError:
                sz = 0
            ext = os.path.splitext(f)[1].lower()
            fn = f.lower()

            if ext == ".odb":
                odb_bytes += sz
            elif ext in (".log", ".msg", ".sta", ".dat", ".prt"):
                logs_bytes += sz
            elif ext in (".sim", ".pac", ".res", ".stt", ".mdl", ".abq", ".023", ".cid", ".com", ".lck", ".sel") or "smabulk" in fn or "simdir" in root.lower():
                temp_solver_bytes += sz
            elif ext == ".json":
                json_bytes += sz
            else:
                other_bytes += sz

    total_pre_purge_bytes = odb_bytes + logs_bytes + temp_solver_bytes + json_bytes + other_bytes
    retained_post_purge_bytes = logs_bytes + json_bytes + other_bytes

    to_mb = lambda b: round(b / (1024.0 * 1024.0), 3)

    return {
        "pre_purge_total_mb": to_mb(total_pre_purge_bytes),
        "odb_mb": to_mb(odb_bytes),
        "logs_mb": to_mb(logs_bytes),
        "temp_solver_mb": to_mb(temp_solver_bytes),
        "json_mb": to_mb(json_bytes),
        "other_mb": to_mb(other_bytes),
        "post_purge_retained_mb": to_mb(retained_post_purge_bytes),
        "breakdown_exact_sum": round(to_mb(odb_bytes) + to_mb(logs_bytes) + to_mb(temp_solver_bytes) + to_mb(json_bytes) + to_mb(other_bytes), 3)
    }


def extract_normal_cost_metrics(run_dir, job_name):
    """Extracts complete cost and physical metrics for a normal (one-shot) baseline analysis."""
    log_info = parse_abaqus_log(os.path.join(run_dir, job_name + ".log"))
    sta_info = parse_abaqus_sta(os.path.join(run_dir, job_name + ".sta"))
    msg_info = parse_abaqus_msg(os.path.join(run_dir, job_name + ".msg"))
    inp_info = parse_abaqus_inp_stats(os.path.join(run_dir, job_name + ".inp"))
    dat_forces = parse_abaqus_dat_forces(os.path.join(run_dir, job_name + ".dat"))
    disk_info = compute_directory_output_size(run_dir)

    wall_time = log_info["wall_time_s"] if log_info["wall_time_s"] > 0 else msg_info["wall_time_s"]
    cpu_time = log_info["cpu_time_s"] if log_info["cpu_time_s"] > 0 else msg_info["cpu_time_s"]

    return {
        "job_name": job_name,
        "analysis_type": "NORMAL_BASELINE",
        "wall_time_s": wall_time,
        "cpu_time_s": cpu_time,
        "total_increments": sta_info["total_increments"],
        "total_iterations": msg_info["total_iterations"],
        "cutbacks": sta_info["cutbacks"],
        "peak_memory_mb": msg_info["peak_memory_mb"],
        "physical_elements": inp_info["physical_elements"],
        "total_elements": inp_info["total_elements"],
        "nodes": inp_info["nodes"],
        "active_dofs": inp_info["active_dofs"],
        "peak_rf2_kn": dat_forces["peak_rf2_kn"],
        "terminal_rf2_kn": dat_forces["terminal_rf2_kn"],
        "terminal_displacement_mm": dat_forces["terminal_u2_mm"],
        "output_size_pre_purge_mb": disk_info["pre_purge_total_mb"],
        "output_size_post_purge_retained_mb": disk_info["post_purge_retained_mb"],
        "scratch_breakdown": {
            "odb_mb": disk_info["odb_mb"],
            "logs_mb": disk_info["logs_mb"],
            "temp_solver_mb": disk_info["temp_solver_mb"],
            "json_mb": disk_info["json_mb"],
            "other_mb": disk_info["other_mb"],
            "total_sum_mb": disk_info["breakdown_exact_sum"]
        }
    }


def extract_method_c_cost_metrics(run_dir, summary_json_name=None):
    """Extracts complete cost, physical, and gate metrics for a Method C multi-cycle adaptive analysis."""
    summary_path = None
    if summary_json_name and os.path.isfile(os.path.join(run_dir, summary_json_name)):
        summary_path = os.path.join(run_dir, summary_json_name)
    else:
        matches = glob.glob(os.path.join(run_dir, "*FULL_RUN_SUMMARY.json"))
        if matches:
            summary_path = matches[0]

    cycle_data = []
    total_wall_s = 0.0
    total_cpu_s = 0.0
    total_increments = 0
    total_iterations = 0
    max_peak_memory_mb = 0.0
    max_elements = 0
    max_dofs = 0
    terminal_elements = 0
    peak_rf2_kn = 0.0
    terminal_rf2_kn = 0.0
    terminal_u2_mm = 0.0
    gate_records = []
    d_max_history = []
    damage_monotonic = True

    cycles = []
    if summary_path and os.path.isfile(summary_path):
        with open(summary_path, "r") as sf:
            s_data = json.load(sf)
        peak_rf2_kn = s_data.get("peak_rf2_kn", 0.0)
        terminal_rf2_kn = s_data.get("terminal_rf2_kn", 0.0)
        cycles = s_data if isinstance(s_data, list) else s_data.get("cycles", [])
    else:
        # Fallback: scan for individual *_SUMMARY.json files
        individual_summaries = sorted(glob.glob(os.path.join(run_dir, "*SUMMARY.json")))
        for isf in individual_summaries:
            if "FULL_RUN_SUMMARY" in isf:
                continue
            try:
                with open(isf, "r") as sf:
                    c_data = json.load(sf)
                    if isinstance(c_data, dict) and "cycle" in c_data:
                        cycles.append(c_data)
            except Exception:
                pass
        cycles.sort(key=lambda c: c.get("cycle", 0))
        if cycles:
            peak_rf2_kn = max(c.get("peak_rf2_kn", 0.0) for c in cycles)
            last_c = cycles[-1]
            terminal_rf2_kn = last_c.get("terminal_rf2_kn", last_c.get("terminal_rf2", 0.0))

    if cycles:
        # Check if pre-existing metrics json exists with pre-purge metrics
        existing_metrics_path = None
        for mf in glob.glob(os.path.join(run_dir, "*method_c_metrics.json")):
            existing_metrics_path = mf
            break
        fallback_metrics = {}
        if existing_metrics_path and os.path.isfile(existing_metrics_path):
            try:
                with open(existing_metrics_path, "r") as exf:
                    fallback_metrics = json.load(exf)
            except Exception:
                pass

        for c in cycles:
            c_name = c.get("job_name", "")
            c_log = parse_abaqus_log(os.path.join(run_dir, c_name + ".log"))
            c_sta = parse_abaqus_sta(os.path.join(run_dir, c_name + ".sta"))
            c_msg = parse_abaqus_msg(os.path.join(run_dir, c_name + ".msg"))
            c_inp = parse_abaqus_inp_stats(os.path.join(run_dir, c_name + ".inp"))

            c_wall = c.get("elapsed_seconds")
            if c_wall is None or c_wall == 0.0:
                c_wall = c_log["wall_time_s"] if c_log["wall_time_s"] > 0 else c_msg["wall_time_s"]
            c_cpu = c_log["cpu_time_s"] if c_log["cpu_time_s"] > 0 else c_msg["cpu_time_s"]
            total_wall_s += c_wall
            total_cpu_s += c_cpu
            total_increments += c_sta["total_increments"]
            total_iterations += c_msg["total_iterations"]
            max_peak_memory_mb = max(max_peak_memory_mb, c_msg["peak_memory_mb"])

            phys_elems = c.get("mesh_elements", c_inp["physical_elements"])
            max_elements = max(max_elements, phys_elems)
            terminal_elements = phys_elems
            dofs = c_inp["active_dofs"]
            max_dofs = max(max_dofs, dofs)

            d_max = c.get("max_damage", 0.0)
            if d_max_history and (d_max < d_max_history[-1] - 1e-5):
                damage_monotonic = False
            d_max_history.append(d_max)

            if c.get("terminal_u2_mm") is not None:
                terminal_u2_mm = c["terminal_u2_mm"]
            elif c.get("terminal_uy_mm") is not None:
                terminal_u2_mm = c["terminal_uy_mm"]

            gr = c.get("gate_results")
            if gr:
                gate_records.append({
                    "cycle": c.get("cycle"),
                    "force_continuity_delta_pct": gr.get("force_continuity_delta_pct"),
                    "force_continuity_pass": gr.get("force_continuity_pass"),
                    "zero_healing_pass": gr.get("zero_healing_pass", gr.get("global_max_damage_nonhealing_pass", gr.get("damage_nonhealing_pass")))
                })

            cycle_data.append({
                "cycle": c.get("cycle"),
                "job_name": c_name,
                "wall_time_s": round(c_wall, 1),
                "cpu_time_s": c_cpu,
                "increments": c_sta["total_increments"],
                "iterations": c_msg["total_iterations"],
                "elements": phys_elems,
                "nodes": c.get("mesh_nodes", c_inp["nodes"]),
                "d_max": d_max
            })

        # Apply fallback from pre-purge metrics if raw solver files were already cleaned
        if fallback_metrics:
            if total_cpu_s == 0.0 and fallback_metrics.get("cpu_time_s", 0.0) > 0.0:
                total_cpu_s = fallback_metrics["cpu_time_s"]
            if total_increments == 0 and fallback_metrics.get("total_increments", 0) > 0:
                total_increments = fallback_metrics["total_increments"]
            if total_iterations == 0 and fallback_metrics.get("total_iterations", 0) > 0:
                total_iterations = fallback_metrics["total_iterations"]
            if max_peak_memory_mb == 0.0 and fallback_metrics.get("peak_memory_mb", 0.0) > 0.0:
                max_peak_memory_mb = fallback_metrics["peak_memory_mb"]
            if max_dofs == 0 and fallback_metrics.get("peak_active_dofs", 0) > 0:
                max_dofs = fallback_metrics["peak_active_dofs"]

    disk_info = compute_directory_output_size(run_dir)

    return {
        "analysis_type": "METHOD_C_ADAPTIVE",
        "total_cycles": len(cycle_data),
        "wall_time_s": round(total_wall_s, 2),
        "cpu_time_s": round(total_cpu_s, 2),
        "total_increments": total_increments,
        "total_iterations": total_iterations,
        "peak_memory_mb": max_peak_memory_mb,
        "initial_elements": cycle_data[0]["elements"] if cycle_data else 0,
        "terminal_elements": terminal_elements,
        "peak_elements": max_elements,
        "peak_active_dofs": max_dofs,
        "peak_rf2_kn": peak_rf2_kn,
        "terminal_rf2_kn": terminal_rf2_kn,
        "terminal_displacement_mm": terminal_u2_mm,
        "damage_monotonicity": "PASS (monotonically non-decreasing)" if damage_monotonic else "VIOLATED",
        "per_transfer_gates": gate_records,
        "output_size_pre_purge_mb": disk_info["pre_purge_total_mb"],
        "output_size_post_purge_retained_mb": disk_info["post_purge_retained_mb"],
        "scratch_breakdown": {
            "odb_mb": disk_info["odb_mb"],
            "logs_mb": disk_info["logs_mb"],
            "temp_solver_mb": disk_info["temp_solver_mb"],
            "json_mb": disk_info["json_mb"],
            "other_mb": disk_info["other_mb"],
            "total_sum_mb": disk_info["breakdown_exact_sum"]
        },
        "per_cycle_metrics": cycle_data
    }


def generate_case_comparison(case_id, normal_metrics, method_c_metrics, out_json_path, out_csv_path):
    """Generates comparative cost analysis JSON and CSV conforming to METHOD_C_COST_ANALYSIS_V1/EXTENDED."""
    def calc_ratio(mc_val, norm_val):
        if norm_val is not None and norm_val > 0 and mc_val is not None:
            return round(float(mc_val) / float(norm_val), 4)
        return 0.0

    comparison = {
        "case_id": case_id,
        "metrics": {
            "wall_time_s": {
                "normal": normal_metrics["wall_time_s"],
                "method_c": method_c_metrics["wall_time_s"],
                "ratio_mc_to_normal": calc_ratio(method_c_metrics["wall_time_s"], normal_metrics["wall_time_s"])
            },
            "cpu_time_s": {
                "normal": normal_metrics["cpu_time_s"],
                "method_c": method_c_metrics["cpu_time_s"],
                "ratio_mc_to_normal": calc_ratio(method_c_metrics["cpu_time_s"], normal_metrics["cpu_time_s"])
            },
            "increments": {
                "normal": normal_metrics["total_increments"],
                "method_c": method_c_metrics["total_increments"],
                "ratio_mc_to_normal": calc_ratio(method_c_metrics["total_increments"], normal_metrics["total_increments"])
            },
            "iterations": {
                "normal": normal_metrics["total_iterations"],
                "method_c": method_c_metrics["total_iterations"],
                "ratio_mc_to_normal": calc_ratio(method_c_metrics["total_iterations"], normal_metrics["total_iterations"])
            },
            "elements": {
                "normal_fixed": normal_metrics["physical_elements"],
                "method_c_initial": method_c_metrics["initial_elements"],
                "method_c_terminal": method_c_metrics["terminal_elements"],
                "ratio_terminal_to_normal": calc_ratio(method_c_metrics["terminal_elements"], normal_metrics["physical_elements"])
            },
            "dofs": {
                "normal_fixed": normal_metrics["active_dofs"],
                "method_c_peak": method_c_metrics["peak_active_dofs"],
                "ratio_mc_to_normal": calc_ratio(method_c_metrics["peak_active_dofs"], normal_metrics["active_dofs"])
            },
            "peak_memory_mb": {
                "normal": normal_metrics["peak_memory_mb"],
                "method_c": method_c_metrics["peak_memory_mb"],
                "ratio_mc_to_normal": calc_ratio(method_c_metrics["peak_memory_mb"], normal_metrics["peak_memory_mb"])
            },
            "output_size_pre_purge_mb": {
                "normal": normal_metrics["output_size_pre_purge_mb"],
                "method_c": method_c_metrics["output_size_pre_purge_mb"],
                "ratio_mc_to_normal": calc_ratio(method_c_metrics["output_size_pre_purge_mb"], normal_metrics["output_size_pre_purge_mb"])
            },
            "output_size_post_purge_retained_mb": {
                "normal": normal_metrics["output_size_post_purge_retained_mb"],
                "method_c": method_c_metrics["output_size_post_purge_retained_mb"],
                "ratio_mc_to_normal": calc_ratio(method_c_metrics["output_size_post_purge_retained_mb"], normal_metrics["output_size_post_purge_retained_mb"])
            },
            "peak_rf2_kn": {
                "normal": normal_metrics["peak_rf2_kn"],
                "method_c": method_c_metrics["peak_rf2_kn"],
                "ratio_mc_to_normal": calc_ratio(method_c_metrics["peak_rf2_kn"], normal_metrics["peak_rf2_kn"])
            },
            "terminal_rf2_kn": {
                "normal": normal_metrics["terminal_rf2_kn"],
                "method_c": method_c_metrics["terminal_rf2_kn"],
                "ratio_mc_to_normal": calc_ratio(method_c_metrics["terminal_rf2_kn"], normal_metrics["terminal_rf2_kn"])
            },
            "terminal_displacement_mm": {
                "normal": normal_metrics["terminal_displacement_mm"],
                "method_c": method_c_metrics["terminal_displacement_mm"],
                "ratio_mc_to_normal": calc_ratio(method_c_metrics["terminal_displacement_mm"], normal_metrics["terminal_displacement_mm"])
            }
        },
        "method_c_cycles": method_c_metrics["total_cycles"],
        "damage_monotonicity": method_c_metrics.get("damage_monotonicity", "N/A"),
        "per_transfer_gates": method_c_metrics.get("per_transfer_gates", []),
        "normal_raw": normal_metrics,
        "method_c_raw": method_c_metrics
    }

    with open(out_json_path, "w") as jf:
        json.dump(comparison, jf, indent=2)
    print("Saved comparison JSON to: %s" % out_json_path)

    # Write CSV
    with open(out_csv_path, "w") as cf:
        cf.write("Metric,Normal_Baseline,Method_C_Adaptive,Ratio_MC_to_Normal\n")
        m = comparison["metrics"]
        cf.write("Wall Time (s),%.2f,%.2f,%.4f\n" % (m["wall_time_s"]["normal"], m["wall_time_s"]["method_c"], m["wall_time_s"]["ratio_mc_to_normal"]))
        cf.write("CPU Time (s),%.2f,%.2f,%.4f\n" % (m["cpu_time_s"]["normal"], m["cpu_time_s"]["method_c"], m["cpu_time_s"]["ratio_mc_to_normal"]))
        cf.write("Increments,%d,%d,%.4f\n" % (m["increments"]["normal"], m["increments"]["method_c"], m["increments"]["ratio_mc_to_normal"]))
        cf.write("Iterations,%d,%d,%.4f\n" % (m["iterations"]["normal"], m["iterations"]["method_c"], m["iterations"]["ratio_mc_to_normal"]))
        cf.write("Elements (Physical),%d,%d (term),%.4f\n" % (m["elements"]["normal_fixed"], m["elements"]["method_c_terminal"], m["elements"]["ratio_terminal_to_normal"]))
        cf.write("Active DOFs,%d,%d,%.4f\n" % (m["dofs"]["normal_fixed"], m["dofs"]["method_c_peak"], m["dofs"]["ratio_mc_to_normal"]))
        cf.write("Peak Memory (MB),%.1f,%.1f,%.4f\n" % (m["peak_memory_mb"]["normal"], m["peak_memory_mb"]["method_c"], m["peak_memory_mb"]["ratio_mc_to_normal"]))
        cf.write("Output Size Pre-Purge (MB),%.2f,%.2f,%.4f\n" % (m["output_size_pre_purge_mb"]["normal"], m["output_size_pre_purge_mb"]["method_c"], m["output_size_pre_purge_mb"]["ratio_mc_to_normal"]))
        cf.write("Output Size Post-Purge Retained (MB),%.2f,%.2f,%.4f\n" % (m["output_size_post_purge_retained_mb"]["normal"], m["output_size_post_purge_retained_mb"]["method_c"], m["output_size_post_purge_retained_mb"]["ratio_mc_to_normal"]))
        norm_peak = m["peak_rf2_kn"]["normal"] if m["peak_rf2_kn"]["normal"] is not None else 0.0
        mc_peak = m["peak_rf2_kn"]["method_c"] if m["peak_rf2_kn"]["method_c"] is not None else 0.0
        cf.write("Peak RF2 (kN),%.6f,%.6f,%.4f\n" % (norm_peak, mc_peak, m["peak_rf2_kn"]["ratio_mc_to_normal"]))
        norm_term = m["terminal_rf2_kn"]["normal"] if m["terminal_rf2_kn"]["normal"] is not None else 0.0
        mc_term = m["terminal_rf2_kn"]["method_c"] if m["terminal_rf2_kn"]["method_c"] is not None else 0.0
        cf.write("Terminal RF2 (kN),%.6f,%.6f,%.4f\n" % (norm_term, mc_term, m["terminal_rf2_kn"]["ratio_mc_to_normal"]))
        norm_u2 = m["terminal_displacement_mm"]["normal"] if m["terminal_displacement_mm"]["normal"] is not None else 0.0
        mc_u2 = m["terminal_displacement_mm"]["method_c"] if m["terminal_displacement_mm"]["method_c"] is not None else 0.0
        cf.write("Terminal Displacement (mm),%.6f,%.6f,%.4f\n" % (norm_u2, mc_u2, m["terminal_displacement_mm"]["ratio_mc_to_normal"]))
    print("Saved comparison CSV to: %s" % out_csv_path)

    return comparison


def parse_cli():
    import argparse
    parser = argparse.ArgumentParser(description="Extract cost metrics from Abaqus run directories")
    parser.add_argument("--dir", default=None, help="Run directory")
    parser.add_argument("--job", default=None, help="Job name (for normal analysis)")
    parser.add_argument("--case", default="1", help="Benchmark case ID (case1, case2, case3, case5, novel, complex1, complex2, complex3)")
    parser.add_argument("--mode", choices=["normal", "method_c", "compare"], default="normal", help="Analysis mode")
    parser.add_argument("--normal-dir", default=None, help="Normal run dir for compare")
    parser.add_argument("--method-c-dir", default=None, help="Method C run dir for compare")
    parser.add_argument("--out-json", default=None, help="Output JSON path")
    parser.add_argument("--out-csv", default=None, help="Output CSV path")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_cli()
    if args.mode == "normal":
        job = args.job or ("PK_COST_CASE%s_NORMAL" % str(args.case).replace("case", ""))
        metrics = extract_normal_cost_metrics(args.dir or ".", job)
        print(json.dumps(metrics, indent=2))
        if args.out_json:
            with open(args.out_json, "w") as jf:
                json.dump(metrics, jf, indent=2)
            print("Wrote normal metrics to: %s" % args.out_json)
        if args.out_csv:
            with open(args.out_csv, "w") as cf:
                cf.write("Metric,Value\n")
                for k, v in metrics.items():
                    if isinstance(v, dict):
                        for sub_k, sub_v in v.items():
                            cf.write("%s.%s,%s\n" % (k, sub_k, str(sub_v)))
                    else:
                        cf.write("%s,%s\n" % (k, str(v)))
            print("Wrote normal metrics to: %s" % args.out_csv)
    elif args.mode == "method_c":
        metrics = extract_method_c_cost_metrics(args.dir or ".")
        print(json.dumps(metrics, indent=2))
        if args.out_json:
            with open(args.out_json, "w") as jf:
                json.dump(metrics, jf, indent=2)
            print("Wrote Method C metrics to: %s" % args.out_json)
        if args.out_csv:
            with open(args.out_csv, "w") as cf:
                cf.write("Metric,Value\n")
                for k, v in metrics.items():
                    if isinstance(v, dict):
                        for sub_k, sub_v in v.items():
                            cf.write("%s.%s,%s\n" % (k, sub_k, str(sub_v)))
                    elif isinstance(v, list):
                        cf.write("%s,%d items\n" % (k, len(v)))
                    else:
                        cf.write("%s,%s\n" % (k, str(v)))
            print("Wrote Method C metrics to: %s" % args.out_csv)
    elif args.mode == "compare":
        n_job = args.job or ("PK_COST_CASE%s_NORMAL" % str(args.case).replace("case", ""))
        n_metrics = extract_normal_cost_metrics(args.normal_dir or args.dir, n_job)
        mc_metrics = extract_method_c_cost_metrics(args.method_c_dir or args.dir)
        out_j = args.out_json or ("case%s_cost_comparison.json" % str(args.case))
        out_c = args.out_csv or ("case%s_cost_comparison.csv" % str(args.case))
        generate_case_comparison(str(args.case), n_metrics, mc_metrics, out_j, out_c)
