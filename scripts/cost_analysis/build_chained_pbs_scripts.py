# -*- coding: utf-8 -*-
"""
scripts/cost_analysis/build_chained_pbs_scripts.py
=================================================
Generates self-chaining PBS execution scripts for the 13 remaining cost analysis jobs:
- 8 area-refined normal runs
- 5 Method C campaign runs

Each job script:
1. Traps/captures solver return code.
2. Writes STATUS file ('SUCCESS (exit code 0)' or 'FAILED (exit code X)').
3. Executes extract_cost_metrics.py to produce both JSON and CSV summaries.
4. Purges bulky simulation outputs (.odb, .res, .pac, .stt, .simdir) to maintain /scratchtemp clean.
5. Submits the next job in sequence via qsub regardless of exit code (except the 13th job).
"""

from __future__ import print_function
import os

CHAIN_JOBS = [
    # 1. Case 1 Normal Redo
    {
        "id": "case1_normal",
        "pbs_name": "PK_COST_EXT_C1_N",
        "rel_dir": "models/computational_cost_analysis/case1/normal",
        "remote_dir": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/case1_normal",
        "type": "normal",
        "job_file": "PK_COST_CASE1_NORMAL",
        "case_id": "case1",
        "title": "Case 1 Area-Refined Normal Baseline Analysis (Redo)",
        "next_remote_pbs": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/case2_normal/submit_case2_normal.pbs"
    },
    # 2. Case 2 Normal Redo
    {
        "id": "case2_normal",
        "pbs_name": "PK_COST_EXT_C2_N",
        "rel_dir": "models/computational_cost_analysis/case2/normal",
        "remote_dir": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/case2_normal",
        "type": "normal",
        "job_file": "PK_COST_CASE2_NORMAL",
        "case_id": "case2",
        "title": "Case 2 Area-Refined Normal Baseline Analysis (Redo)",
        "next_remote_pbs": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/case3_normal/submit_case3_normal.pbs"
    },
    # 3. Case 3 Normal Redo
    {
        "id": "case3_normal",
        "pbs_name": "PK_COST_EXT_C3_N",
        "rel_dir": "models/computational_cost_analysis/case3/normal",
        "remote_dir": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/case3_normal",
        "type": "normal",
        "job_file": "PK_COST_CASE3_NORMAL",
        "case_id": "case3",
        "title": "Case 3 Area-Refined Normal Baseline Analysis (Redo)",
        "next_remote_pbs": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/case5_normal/submit_case5_normal.pbs"
    },
    # 4. Case 5 Normal
    {
        "id": "case5_normal",
        "pbs_name": "PK_COST_EXT_C5_N",
        "rel_dir": "models/computational_cost_analysis/case5/normal",
        "remote_dir": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/case5_normal",
        "type": "normal",
        "job_file": "PK_COST_CASE5_NORMAL",
        "case_id": "case5",
        "title": "Case 5 Area-Refined Normal Baseline Analysis",
        "next_remote_pbs": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/novel_normal/submit_novel_normal.pbs"
    },
    # 5. Novel Normal
    {
        "id": "novel_normal",
        "pbs_name": "PK_COST_EXT_NOVEL_N",
        "rel_dir": "models/computational_cost_analysis/novel/normal",
        "remote_dir": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/novel_normal",
        "type": "normal",
        "job_file": "PK_COST_NOVEL_NORMAL",
        "case_id": "novel",
        "title": "Novel Benchmark Area-Refined Normal Baseline Analysis",
        "next_remote_pbs": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/complex1_normal/submit_complex1_normal.pbs"
    },
    # 6. Complex 1 Normal
    {
        "id": "complex1_normal",
        "pbs_name": "PK_COST_EXT_CPX1_N",
        "rel_dir": "models/computational_cost_analysis/complex1/normal",
        "remote_dir": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/complex1_normal",
        "type": "normal",
        "job_file": "PK_COST_C1_NORMAL",
        "case_id": "complex1",
        "title": "Complex Problem 1 Area-Refined Normal Baseline Analysis",
        "next_remote_pbs": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/complex2_normal/submit_complex2_normal.pbs"
    },
    # 7. Complex 2 Normal
    {
        "id": "complex2_normal",
        "pbs_name": "PK_COST_EXT_CPX2_N",
        "rel_dir": "models/computational_cost_analysis/complex2/normal",
        "remote_dir": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/complex2_normal",
        "type": "normal",
        "job_file": "PK_COST_C2_NORMAL",
        "case_id": "complex2",
        "title": "Complex Problem 2 Area-Refined Normal Baseline Analysis",
        "next_remote_pbs": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/complex3_normal/submit_complex3_normal.pbs"
    },
    # 8. Complex 3 Normal
    {
        "id": "complex3_normal",
        "pbs_name": "PK_COST_EXT_CPX3_N",
        "rel_dir": "models/computational_cost_analysis/complex3/normal",
        "remote_dir": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/complex3_normal",
        "type": "normal",
        "job_file": "PK_COST_C3_NORMAL",
        "case_id": "complex3",
        "title": "Complex Problem 3 Area-Refined Normal Baseline Analysis",
        "next_remote_pbs": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/case5_method_c/submit_case5_method_c.pbs"
    },
    # 9. Case 5 Method C
    {
        "id": "case5_method_c",
        "pbs_name": "PK_COST_EXT_C5_MC",
        "rel_dir": "models/computational_cost_analysis/case5/method_c",
        "remote_dir": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/case5_method_c",
        "type": "method_c",
        "command": "python3 case5_single_job_orchestrator.py --run-dir \"${RUN_DIR}\" --cpus 1 --n-adaptive-steps 12 --load-increment 0.0005 --coarse-u2 0.0050",
        "case_id": "case5",
        "title": "Case 5 Method C Adaptive Analysis (Single-Job Multi-Cycle Orchestrator)",
        "next_remote_pbs": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/novel_method_c/submit_novel_method_c.pbs"
    },
    # 10. Novel Method C
    {
        "id": "novel_method_c",
        "pbs_name": "PK_COST_EXT_NOVEL_MC",
        "rel_dir": "models/computational_cost_analysis/novel/method_c",
        "remote_dir": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/novel_method_c",
        "type": "method_c",
        "command": "python3 run_novel_campaign.py --run-dir . --publish-dir . --cpus 1 --max-cycles 10",
        "case_id": "novel",
        "title": "Novel Benchmark Adaptive Analysis (Method C In-Job Campaign)",
        "next_remote_pbs": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/complex1_method_c/submit_complex1_method_c.pbs"
    },
    # 11. Complex 1 Method C
    {
        "id": "complex1_method_c",
        "pbs_name": "PK_COST_EXT_CPX1_MC",
        "rel_dir": "models/computational_cost_analysis/complex1/method_c",
        "remote_dir": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/complex1_method_c",
        "type": "method_c",
        "command": "python3 run_two_hole_campaign.py --run-dir . --publish-dir . --cpus 1 --max-cycles 10",
        "case_id": "complex1",
        "title": "Complex Problem 1 Adaptive Analysis (Method C In-Job Campaign)",
        "next_remote_pbs": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/complex2_method_c/submit_complex2_method_c.pbs"
    },
    # 12. Complex 2 Method C
    {
        "id": "complex2_method_c",
        "pbs_name": "PK_COST_EXT_CPX2_MC",
        "rel_dir": "models/computational_cost_analysis/complex2/method_c",
        "remote_dir": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/complex2_method_c",
        "type": "method_c",
        "command": "python3 run_double_notch_campaign.py --run-dir . --publish-dir . --cpus 1 --max-cycles 10",
        "case_id": "complex2",
        "title": "Complex Problem 2 Adaptive Analysis (Method C In-Job Campaign)",
        "next_remote_pbs": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/complex3_method_c/submit_complex3_method_c.pbs"
    },
    # 13. Complex 3 Method C (TERMINAL JOB IN CHAIN)
    {
        "id": "complex3_method_c",
        "pbs_name": "PK_COST_EXT_CPX3_MC",
        "rel_dir": "models/computational_cost_analysis/complex3/method_c",
        "remote_dir": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/complex3_method_c",
        "type": "method_c",
        "command": "python3 run_mixed_load_campaign.py --run-dir . --publish-dir . --cpus 1 --max-cycles 10",
        "case_id": "complex3",
        "title": "Complex Problem 3 Adaptive Analysis (Method C In-Job Campaign - Chain Terminal)",
        "next_remote_pbs": None
    }
]


def generate_chained_script(cfg):
    remote_dir = cfg["remote_dir"]
    pbs_name = cfg["pbs_name"]
    title = cfg["title"]
    case_id = cfg["case_id"]
    next_pbs = cfg["next_remote_pbs"]

    lines = [
        "#!/bin/bash",
        "#PBS -N " + pbs_name,
        "#PBS -l select=1:ncpus=1:mpiprocs=1:ompthreads=1:mem=8gb",
        "#PBS -l walltime=72:00:00",
        "#PBS -q entry_imfdfkmq",
        "#PBS -j oe",
        "#PBS -r n",
        "#PBS -o " + remote_dir + "/pbs_execution.log",
        "#PBS -m abe",
        "#PBS -M pr21vyci@mailserver.tu-freiberg.de",
        "",
        "# Set non-fatal mode for execution so downstream chain steps ALWAYS run",
        "set -uo pipefail",
        "",
        "RUN_DIR=\"" + remote_dir + "\"",
        "mkdir -p \"${RUN_DIR}\"",
        "cd \"${RUN_DIR}\"",
        "",
        "export JOB_NAME=\"" + pbs_name + "\"",
        "export NOTIFICATION_CONFIG=\"${NOTIFICATION_CONFIG:-${HOME}/.config/adaptive-remeshing/notifications.env}\"",
        "",
        "if [ -f \"${RUN_DIR}/job_notifications.sh\" ]; then",
        "    source \"${RUN_DIR}/job_notifications.sh\"",
        "elif [ -f \"${HOME}/projects/adaptive-remeshing/scripts/hpc/notifications/job_notifications.sh\" ]; then",
        "    source \"${HOME}/projects/adaptive-remeshing/scripts/hpc/notifications/job_notifications.sh\"",
        "fi",
        "",
        "if type notification_load_config >/dev/null 2>&1; then",
        "    notification_load_config",
        "    notification_install_terminal_trap",
        "    notify_start",
        "fi",
        "",
        "if ! type module >/dev/null 2>&1; then source /etc/profile.d/lmod.sh; fi",
        "module purge",
        "module load gcc/11.4.0 intel/2024.2.0 abaqus/2023",
        "",
        "echo \"=================================================================\"",
        "echo \"" + title + "\"",
        "echo \"Host: $(hostname)\"",
        "echo \"Start time: $(date)\"",
        "echo \"Run directory: ${RUN_DIR}\"",
        "echo \"=================================================================\"",
        ""
    ]

    if cfg["type"] == "normal":
        job_file = cfg["job_file"]
        lines.extend([
            "# Execute Abaqus solver on 1 CPU",
            "rm -f " + job_file + ".lck",
            "SOLVER_EXIT=0",
            "abaqus job=" + job_file + " input=" + job_file + " user=f42_mixed_uel.for cpus=1 interactive || SOLVER_EXIT=$?",
            "",
            "if [ ${SOLVER_EXIT} -eq 0 ]; then",
            "    echo \"SUCCESS (exit code 0)\" > \"${RUN_DIR}/STATUS\"",
            "else",
            "    echo \"FAILED (exit code ${SOLVER_EXIT})\" > \"${RUN_DIR}/STATUS\"",
            "fi",
            "",
            "echo \"=================================================================\"",
            "echo \"Extracting computational cost metrics...\"",
            "echo \"=================================================================\"",
            "python3 /scratchtemp/pr21vyci/runs/cost_analysis_extended/extract_cost_metrics.py \\",
            "    --mode normal \\",
            "    --dir \"${RUN_DIR}\" \\",
            "    --job " + job_file + " \\",
            "    --case " + case_id + " \\",
            "    --out-json \"${RUN_DIR}/" + case_id + "_normal_metrics.json\" \\",
            "    --out-csv \"${RUN_DIR}/" + case_id + "_normal_metrics.csv\" || echo \"WARNING: Metrics extraction failed\"",
            ""
        ])
    else:
        command = cfg["command"]
        lines.extend([
            "# Execute in-allocation Python campaign runner on 1 CPU",
            "SOLVER_EXIT=0",
            command + " || SOLVER_EXIT=$?",
            "",
            "if [ ${SOLVER_EXIT} -eq 0 ]; then",
            "    echo \"SUCCESS (exit code 0)\" > \"${RUN_DIR}/STATUS\"",
            "else",
            "    echo \"FAILED (exit code ${SOLVER_EXIT})\" > \"${RUN_DIR}/STATUS\"",
            "fi",
            "",
            "echo \"=================================================================\"",
            "echo \"Extracting computational cost metrics...\"",
            "echo \"=================================================================\"",
            "python3 /scratchtemp/pr21vyci/runs/cost_analysis_extended/extract_cost_metrics.py \\",
            "    --mode method_c \\",
            "    --dir \"${RUN_DIR}\" \\",
            "    --case " + case_id + " \\",
            "    --out-json \"${RUN_DIR}/" + case_id + "_method_c_metrics.json\" \\",
            "    --out-csv \"${RUN_DIR}/" + case_id + "_method_c_metrics.csv\" || echo \"WARNING: Metrics extraction failed\"",
            ""
        ])

    lines.extend([
        "echo \"=================================================================\"",
        "echo \"Purging bulky scratch files to preserve /scratchtemp capacity...\"",
        "echo \"=================================================================\"",
        "rm -f \"${RUN_DIR}\"/*.odb \"${RUN_DIR}\"/*.res \"${RUN_DIR}\"/*.pac \"${RUN_DIR}\"/*.stt \"${RUN_DIR}\"/*.023 \"${RUN_DIR}\"/*.mdl \"${RUN_DIR}\"/*.abq \"${RUN_DIR}\"/*.sel \"${RUN_DIR}\"/*.sim || true",
        "rm -rf \"${RUN_DIR}\"/*.simdir || true",
        ""
    ])

    if next_pbs:
        lines.extend([
            "echo \"=================================================================\"",
            "echo \"Submitting next chained job: " + next_pbs + "\"",
            "echo \"=================================================================\"",
            "if [ -f \"" + next_pbs + "\" ]; then",
            "    /opt/pbs/bin/qsub \"" + next_pbs + "\" || echo \"ERROR: Chained qsub submission failed for " + next_pbs + "\"",
            "else",
            "    echo \"ERROR: Next script " + next_pbs + " not found!\"",
            "fi",
            ""
        ])
    else:
        lines.extend([
            "echo \"=================================================================\"",
            "echo \"FINAL JOB IN SELF-CHAINED SUITE COMPLETED.\"",
            "echo \"All 13 jobs executed autonomously.\"",
            "echo \"=================================================================\"",
            ""
        ])

    lines.extend([
        "echo \"=================================================================\"",
        "echo \"" + title + " Finished\"",
        "echo \"End time: $(date)\"",
        "echo \"=================================================================\"",
        ""
    ])

    return "\n".join(lines)


def main():
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    print("Generating 13 chained PBS scripts in:", repo_root)

    for cfg in CHAIN_JOBS:
        script_content = generate_chained_script(cfg)
        local_dir = os.path.join(repo_root, cfg["rel_dir"])
        os.makedirs(local_dir, exist_ok=True)
        pbs_file = [f for f in os.listdir(local_dir) if f.endswith(".pbs") and "combined" not in f and "final" not in f]
        if not pbs_file:
            script_path = os.path.join(local_dir, "submit_" + cfg["id"] + ".pbs")
        else:
            script_path = os.path.join(local_dir, pbs_file[0])

        with open(script_path, "w", newline="\n") as f:
            f.write(script_content)
        print("Generated: %s -> %s" % (cfg["id"], script_path))

    print("\nAll 13 chained PBS scripts successfully generated!")


if __name__ == "__main__":
    main()
