# -*- coding: utf-8 -*-
import os, re, json, glob

def parse_job(run_dir, job_name):
    st = {"job_name": job_name}
    dat_p = os.path.join(run_dir, job_name + ".dat")
    msg_p = os.path.join(run_dir, job_name + ".msg")
    sta_p = os.path.join(run_dir, job_name + ".sta")

    if os.path.isfile(dat_p):
        txt = open(dat_p, "r", errors="replace").read()
        m = re.search(r"TOTAL NUMBER OF VARIABLES IN THE MODEL\s+(\d+)", txt)
        if m: st["total_vars"] = int(m.group(1))
        m_mem = re.search(
            r"PROCESS\s+FLOATING PT\s+MINIMUM MEMORY\s+MEMORY TO[\s\S]*?\n\s*1\s+([0-9.E+-]+)\s+([0-9.]+)\s+([0-9.]+)",
            txt
        )
        if m_mem:
            st["flops_per_iter"] = float(m_mem.group(1))
            st["min_mem_mb"] = float(m_mem.group(2))
            st["incore_mem_mb"] = float(m_mem.group(3))

    if os.path.isfile(msg_p):
        active_eqs = 0
        cpu_s = 0.0
        wall_s = 0.0
        peak_gb = 0.0
        with open(msg_p, "r", errors="replace") as f:
            for line in f:
                if "NUMBER OF EQUATIONS:" in line:
                    mm = re.search(r"NUMBER OF EQUATIONS:\s*(\d+)", line)
                    if mm: active_eqs = max(active_eqs, int(mm.group(1)))
                elif "TOTAL CPU TIME (SEC)" in line and "ELAPSED" not in line:
                    mm = re.search(r"TOTAL CPU TIME \(SEC\)\s*=\s*([0-9.E+-]+)", line)
                    if mm: cpu_s = float(mm.group(1))
                elif "WALLCLOCK TIME (SEC)" in line and "ELAPSED" not in line:
                    mm = re.search(r"WALLCLOCK TIME \(SEC\)\s*=\s*([0-9.E+-]+)", line)
                    if mm: wall_s = float(mm.group(1))
                elif "MEMORY PEAK (GB)" in line:
                    mm = re.search(r"MEMORY PEAK \(GB\)\s*=\s*([0-9.E+-]+)", line)
                    if mm: peak_gb = max(peak_gb, float(mm.group(1)))
        st["active_eqs"] = active_eqs
        st["cpu_s"] = cpu_s
        st["wall_s"] = wall_s
        st["peak_mem_gb"] = peak_gb

    if os.path.isfile(sta_p):
        conv = cut = iters = conv_iters = 0
        with open(sta_p, "r", errors="replace") as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) >= 6 and parts[0].isdigit() and parts[1].isdigit():
                    att = parts[2]
                    try: tot_it = int(parts[5])
                    except ValueError: tot_it = 0
                    iters += tot_it
                    if att.endswith("U"):
                        cut += 1
                    else:
                        conv += 1
                        conv_iters += tot_it
        st["sta_converged_incs"] = conv
        st["sta_cutbacks"] = cut
        st["sta_attempts"] = conv + cut
        st["sta_total_iters"] = iters
        st["sta_converged_iters"] = conv_iters
    return st

def summarize_run(label, run_dir, jobs):
    per = [parse_job(run_dir, j) for j in jobs]
    tot = {
        "label": label,
        "run_dir": run_dir,
        "converged_incs": sum(x.get("sta_converged_incs", 0) for x in per),
        "cutbacks": sum(x.get("sta_cutbacks", 0) for x in per),
        "attempts": sum(x.get("sta_attempts", 0) for x in per),
        "sta_total_iters": sum(x.get("sta_total_iters", 0) for x in per),
        "sta_converged_iters": sum(x.get("sta_converged_iters", 0) for x in per),
        "solver_wall_s": sum(x.get("wall_s", 0.0) for x in per),
        "solver_cpu_s": sum(x.get("cpu_s", 0.0) for x in per),
        "min_vars": min(x.get("total_vars", 0) for x in per),
        "max_vars": max(x.get("total_vars", 0) for x in per),
        "max_active_eqs": max(x.get("active_eqs", 0) for x in per),
        "max_min_mem_mb": max(x.get("min_mem_mb", 0.0) for x in per),
        "max_incore_mem_mb": max(x.get("incore_mem_mb", 0.0) for x in per),
        "max_flops_per_iter": max(x.get("flops_per_iter", 0.0) for x in per),
        "max_peak_mem_gb": max(x.get("peak_mem_gb", 0.0) for x in per),
        "per_job": per,
    }
    return tot

out = {
    "case1_normal_1425082": summarize_run(
        "Case 1 Area-Refined Normal (Job 1425082)",
        "/scratchtemp/pr21vyci/runs/cost_analysis_extended/case1_normal",
        ["PK_COST_CASE1_NORMAL"]
    ),
    "case1_mc_narrow_1425061": summarize_run(
        "Case 1 Method C Narrow-Band (Job 1425061)",
        "/scratchtemp/pr21vyci/runs/cost_analysis/case1_method_c",
        ["PK_METHOD_C_CASE1_COARSE_JOB1", "PK_METHOD_C_CASE1_CYCLE1", "PK_METHOD_C_CASE1_CYCLE2", "PK_METHOD_C_CASE1_CYCLE3", "PK_METHOD_C_CASE1_CYCLE4"]
    ),
    "case1_mc_final_1425354_accepted": summarize_run(
        "Case 1 Method C Final-Stage Accepted Cycles (Job 1425354)",
        "/scratchtemp/pr21vyci/runs/post_meeting_dec2/case1_final_stage_entryq",
        ["PK_METHOD_C_CASE1_COARSE_JOB1", "PK_METHOD_C_CASE1_CYCLE1", "PK_METHOD_C_CASE1_CYCLE2", "PK_METHOD_C_CASE1_CYCLE3", "PK_METHOD_C_CASE1_CYCLE4"]
    ),
    "case1_mc_final_1425354_all_incl_rollback": summarize_run(
        "Case 1 Method C Final-Stage Total incl. Rollback (Job 1425354)",
        "/scratchtemp/pr21vyci/runs/post_meeting_dec2/case1_final_stage_entryq",
        ["PK_METHOD_C_CASE1_COARSE_JOB1", "PK_METHOD_C_CASE1_CYCLE1", "PK_METHOD_C_CASE1_CYCLE2", "PK_METHOD_C_CASE1_CYCLE3", "PK_METHOD_C_CASE1_CYCLE4_pre_final_stage", "PK_METHOD_C_CASE1_CYCLE4"]
    ),
}
print(json.dumps(out, indent=2))
