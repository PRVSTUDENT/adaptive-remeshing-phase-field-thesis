# -*- coding: utf-8 -*-
import os, sys, re, json, glob, tarfile

def parse_msg_and_dat(run_dir, case_num):
    patterns = [
        "PK_METHOD_C_CASE%d_COARSE_JOB1" % case_num,
        "PK_METHOD_C_CASE%d_CYCLE*" % case_num,
    ]
    all_jobs = set()
    for pat in patterns:
        for ext in (".dat", ".msg", ".sta"):
            for p in glob.glob(os.path.join(run_dir, pat + ext)):
                all_jobs.add(os.path.splitext(os.path.basename(p))[0])

    def sort_key(jn):
        if "COARSE" in jn:
            return (0, 0, jn)
        m = re.search(r"CYCLE(\d+)", jn)
        cyc = int(m.group(1)) if m else 999
        is_pre = 0 if "pre_final_stage" in jn else 1
        return (1, cyc, is_pre, jn)

    all_jobs = sorted(all_jobs, key=sort_key)

    cycles_stats = []
    pre_rollback_stats = []
    totals = {
        "converged_incs": 0,
        "cutbacks": 0,
        "attempts": 0,
        "msg_eq_iters": 0,
        "sta_iters_sum": 0,
        "solver_wall_s": 0.0,
        "solver_cpu_s": 0.0,
        "max_vars": 0,
        "max_active_eqs": 0,
        "max_min_mem_mb": 0.0,
        "max_incore_mem_mb": 0.0,
        "max_flops_per_iter": 0.0,
        "max_peak_mem_gb": 0.0,
    }
    totals_incl_rollback = dict(totals)

    for jn in all_jobs:
        is_pre = ("pre_final_stage" in jn)
        st = {"job_name": jn, "is_pre_final_stage": is_pre}
        dat_p = os.path.join(run_dir, jn + ".dat")
        msg_p = os.path.join(run_dir, jn + ".msg")
        sta_p = os.path.join(run_dir, jn + ".sta")

        if os.path.isfile(dat_p):
            txt = open(dat_p, "r", errors="replace").read()
            m = re.search(r"TOTAL NUMBER OF VARIABLES IN THE MODEL\s+(\d+)", txt)
            if m:
                st["total_vars"] = int(m.group(1))
            # Parse MEMORY ESTIMATE table row for process 1
            m_mem = re.search(
                r"PROCESS\s+FLOATING PT\s+MINIMUM MEMORY\s+MEMORY TO[\s\S]*?\n\s*1\s+([0-9.E+-]+)\s+([0-9.]+)\s+([0-9.]+)",
                txt
            )
            if m_mem:
                st["flops_per_iter"] = float(m_mem.group(1))
                st["min_mem_mb"] = float(m_mem.group(2))
                st["incore_mem_mb"] = float(m_mem.group(3))

        if os.path.isfile(msg_p):
            eq_iters = 0
            cutbacks = 0
            converged = 0
            active_eqs = 0
            cpu_s = 0.0
            wall_s = 0.0
            peak_gb = 0.0
            with open(msg_p, "r", errors="replace") as f:
                for line in f:
                    if "EQUILIBRIUM ITERATION" in line:
                        eq_iters += 1
                    elif "THE INCREMENT WILL BE ATTEMPTED AGAIN" in line or "TIME INCREMENT REQUIRED IS LESS THAN" in line:
                        cutbacks += 1
                    elif "CONVERGED" in line and "THE ITERATION HAS" in line:
                        converged += 1
                    elif "NUMBER OF EQUATIONS:" in line:
                        mm = re.search(r"NUMBER OF EQUATIONS:\s*(\d+)", line)
                        if mm:
                            active_eqs = max(active_eqs, int(mm.group(1)))
                    elif "TOTAL CPU TIME (SEC)" in line and "ELAPSED" not in line:
                        mm = re.search(r"TOTAL CPU TIME \(SEC\)\s*=\s*([0-9.E+-]+)", line)
                        if mm:
                            cpu_s = float(mm.group(1))
                    elif "WALLCLOCK TIME (SEC)" in line and "ELAPSED" not in line:
                        mm = re.search(r"WALLCLOCK TIME \(SEC\)\s*=\s*([0-9.E+-]+)", line)
                        if mm:
                            wall_s = float(mm.group(1))
                    elif "MEMORY PEAK (GB)" in line:
                        mm = re.search(r"MEMORY PEAK \(GB\)\s*=\s*([0-9.E+-]+)", line)
                        if mm:
                            peak_gb = max(peak_gb, float(mm.group(1)))
            st["msg_eq_iters"] = eq_iters
            st["msg_cutbacks"] = cutbacks
            st["msg_converged"] = converged
            st["active_eqs"] = active_eqs
            st["cpu_s"] = cpu_s
            st["wall_s"] = wall_s
            st["peak_mem_gb"] = peak_gb

        if os.path.isfile(sta_p):
            sta_conv = 0
            sta_cut = 0
            sta_iters = 0
            with open(sta_p, "r", errors="replace") as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) >= 6 and parts[0].isdigit() and parts[1].isdigit():
                        att = parts[2]
                        try:
                            tot_it = int(parts[5])
                        except ValueError:
                            tot_it = 0
                        sta_iters += tot_it
                        if att.endswith("U"):
                            sta_cut += 1
                        else:
                            sta_conv += 1
            st["sta_converged_incs"] = sta_conv
            st["sta_cutbacks"] = sta_cut
            st["sta_attempts"] = sta_conv + sta_cut
            st["sta_iters_sum"] = sta_iters

        def accum(tgt, s):
            tgt["converged_incs"] += s.get("sta_converged_incs", 0)
            tgt["cutbacks"] += s.get("sta_cutbacks", 0)
            tgt["attempts"] += s.get("sta_attempts", 0)
            tgt["msg_eq_iters"] += s.get("msg_eq_iters", 0)
            tgt["sta_iters_sum"] += s.get("sta_iters_sum", 0)
            tgt["solver_wall_s"] += s.get("wall_s", 0.0)
            tgt["solver_cpu_s"] += s.get("cpu_s", 0.0)
            tgt["max_vars"] = max(tgt["max_vars"], s.get("total_vars", 0))
            tgt["max_active_eqs"] = max(tgt["max_active_eqs"], s.get("active_eqs", 0))
            tgt["max_min_mem_mb"] = max(tgt["max_min_mem_mb"], s.get("min_mem_mb", 0.0))
            tgt["max_incore_mem_mb"] = max(tgt["max_incore_mem_mb"], s.get("incore_mem_mb", 0.0))
            tgt["max_flops_per_iter"] = max(tgt["max_flops_per_iter"], s.get("flops_per_iter", 0.0))
            tgt["max_peak_mem_gb"] = max(tgt["max_peak_mem_gb"], s.get("peak_mem_gb", 0.0))

        accum(totals_incl_rollback, st)
        if is_pre:
            pre_rollback_stats.append(st)
        else:
            cycles_stats.append(st)
            accum(totals, st)

    bulky = []
    for ext in ("*.odb", "*.res", "*.pac", "*.stt", "*.mdl", "*.abq", "*.sel"):
        bulky.extend(glob.glob(os.path.join(run_dir, ext)))
    bulky = [os.path.basename(b) for b in bulky]

    return {
        "run_dir": run_dir,
        "cycles_stats": cycles_stats,
        "pre_rollback_stats": pre_rollback_stats,
        "totals_final_accepted_cycles": totals,
        "totals_including_rollback_attempt": totals_incl_rollback,
        "remaining_bulky_binaries": bulky,
    }

def main():
    case_num = int(sys.argv[1])
    run_dir = sys.argv[2]
    out_tgz = sys.argv[3]
    stats = parse_msg_and_dat(run_dir, case_num)
    stats_path = os.path.join(run_dir, "cluster_solver_stats.json")
    with open(stats_path, "w") as f:
        json.dump(stats, f, indent=2)

    summary_path = os.path.join(run_dir, "METHOD_C_CASE%d_FULL_RUN_SUMMARY.json" % case_num)
    last_job = None
    if os.path.isfile(summary_path):
        sdata = json.load(open(summary_path))
        if sdata.get("cycles"):
            last_job = sdata["cycles"][-1]["job_name"]

    files_to_pack = [stats_path]
    if os.path.isfile(summary_path):
        files_to_pack.append(summary_path)
    for pat in ("PK_METHOD_C_CASE%d_COARSE_JOB1" % case_num, "PK_METHOD_C_CASE%d_CYCLE*" % case_num):
        for ext in (".dat", ".sta"):
            for p in sorted(glob.glob(os.path.join(run_dir, pat + ext))):
                files_to_pack.append(p)
    if last_job:
        for suf in ("_PHYS.inp", "_damage_field.json"):
            cand = os.path.join(run_dir, last_job + suf)
            if os.path.isfile(cand):
                files_to_pack.append(cand)

    # Deduplicate preserving order
    seen = set()
    uniq_files = []
    for fp in files_to_pack:
        if fp not in seen:
            seen.add(fp)
            uniq_files.append(fp)

    with tarfile.open(out_tgz, "w:gz") as tf:
        for fp in uniq_files:
            tf.add(fp, arcname=os.path.basename(fp))

    print("PACKED_FILES:", [os.path.basename(x) for x in uniq_files])
    print("TGZ_BYTES:", os.path.getsize(out_tgz))
    print("BULKY_REMAINING:", stats["remaining_bulky_binaries"])
    print("TOTALS_ACCEPTED:", json.dumps(stats["totals_final_accepted_cycles"]))
    print("TOTALS_INCL_ROLLBACK:", json.dumps(stats["totals_including_rollback_attempt"]))

if __name__ == "__main__":
    main()
