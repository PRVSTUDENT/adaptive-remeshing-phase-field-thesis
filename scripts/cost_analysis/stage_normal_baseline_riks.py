#!/usr/bin/env python3
"""
Stage Case 2 (33,085 el, CE8D5EDC) and Case 5 (155,054 el, D9C47D11)
area-refined normal baseline re-runs using Step-2 *STATIC, RIKS on /scratch/pr21vyci.

Authorized under Goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 /
HND-METHOD-C-NORMAL-BASELINE-RESOLUTION-002 (Option B: *STATIC, RIKS).
"""

import hashlib
import os
import shutil
import stat
from pathlib import Path

SCRATCH_ROOT = Path("/scratch/pr21vyci/runs/normal_baseline_resolution")
SRC_ROOT = Path("/scratchtemp/pr21vyci/runs/cost_analysis_extended")

CASES = [
    {
        "case": "case2",
        "dir_name": "case2_normal_riks",
        "src_dir": SRC_ROOT / "case2_normal",
        "src_inp": "PK_COST_CASE2_NORMAL.inp",
        "dst_inp": "PK_NORM_CASE2_RIKS.inp",
        "job_name": "PK_NORM_CASE2_RIKS",
        "pbs_name": "PK_NORM_C2_RIKS",
        "pbs_file": "submit_case2_normal_riks.pbs",
        "target_u2": "9.39500000e-03",
        "expected_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
        "walltime": "36:00:00",
    },
    {
        "case": "case5",
        "dir_name": "case5_normal_riks",
        "src_dir": SRC_ROOT / "case5_normal",
        "src_inp": "PK_COST_CASE5_NORMAL.inp",
        "dst_inp": "PK_NORM_CASE5_RIKS.inp",
        "job_name": "PK_NORM_CASE5_RIKS",
        "pbs_name": "PK_NORM_C5_RIKS",
        "pbs_file": "submit_case5_normal_riks.pbs",
        "target_u2": "1.01050000e-02",
        "expected_uel_sha256": "D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114",
        "walltime": "36:00:00",
    },
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def build_step2_riks(target_u2: str) -> str:
    return (
        f"*STEP, NAME=Step-2, NLGEOM=NO, INC=20000\n"
        f"*STATIC, RIKS\n"
        f"0.001, 1.0, 1.0E-14, 0.002, 1.0\n"
        f"*CONTROLS, PARAMETERS=TIME INCREMENTATION\n"
        f", , , , , , , 15\n"
        f"*BOUNDARY, OP=MOD\n"
        f"N_RP, 2, 2, {target_u2}\n"
        f"*OUTPUT, FIELD, FREQUENCY=99999\n"
        f"*NODE OUTPUT, NSET=N_RP\n"
        f"U, RF\n"
        f"*ELEMENT OUTPUT, ELSET=umatelem\n"
        f"S, SDV\n"
        f"*OUTPUT, HISTORY, FREQUENCY=1\n"
        f"*NODE OUTPUT, NSET=N_RP\n"
        f"U2, RF2\n"
        f"*NODE PRINT, FREQ=1, NSET=N_RP\n"
        f"U2, RF2\n"
        f"*EL PRINT, FREQ=0\n"
        f"*END STEP\n"
    )


def build_pbs(cfg: dict, run_dir: Path) -> str:
    case = cfg["case"]
    job = cfg["job_name"]
    pbs_name = cfg["pbs_name"]
    walltime = cfg["walltime"]
    return f"""#!/bin/bash
#PBS -N {pbs_name}
#PBS -l select=1:ncpus=1:mpiprocs=1:ompthreads=1:mem=8gb
#PBS -l walltime={walltime}
#PBS -q entryq
#PBS -j oe
#PBS -r n
#PBS -o {run_dir}/pbs_execution.log
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de

set -uo pipefail

RUN_DIR="{run_dir}"
mkdir -p "${{RUN_DIR}}"
cd "${{RUN_DIR}}"

if [[ "$(pwd -P)" =~ ^/home/ ]]; then
    echo "ERROR: Refusing to run Abaqus solver under /home/"
    exit 88
fi

export JOB_NAME="{pbs_name}"
export NOTIFICATION_CONFIG="${{NOTIFICATION_CONFIG:-${{HOME}}/.config/adaptive-remeshing/notifications.env}}"

if [ -f "${{RUN_DIR}}/job_notifications.sh" ]; then
    source "${{RUN_DIR}}/job_notifications.sh"
elif [ -f "${{HOME}}/projects/adaptive-remeshing/scripts/hpc/notifications/job_notifications.sh" ]; then
    source "${{HOME}}/projects/adaptive-remeshing/scripts/hpc/notifications/job_notifications.sh"
fi

if type notification_load_config >/dev/null 2>&1; then
    notification_load_config
    notification_install_terminal_trap
    notify_start
fi

if ! type module >/dev/null 2>&1; then source /etc/profile.d/lmod.sh; fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023

echo "================================================================="
echo "Area-Refined Normal Baseline RIKS Re-Run ({case})"
echo "Host: $(hostname)"
echo "Start time: $(date)"
echo "Run directory: ${{RUN_DIR}} (resolved: $(pwd -P))"
echo "UEL SHA-256: $(sha256sum f42_mixed_uel.for)"
echo "================================================================="

rm -f {job}.lck
SOLVER_EXIT=0
abaqus job={job} input={job} user=f42_mixed_uel.for cpus=1 interactive || SOLVER_EXIT=$?

if [ ${{SOLVER_EXIT}} -eq 0 ]; then
    echo "SUCCESS (exit code 0)" > "${{RUN_DIR}}/STATUS"
else
    echo "FAILED (exit code ${{SOLVER_EXIT}})" > "${{RUN_DIR}}/STATUS"
fi

echo "================================================================="
echo "Extracting computational cost metrics..."
echo "================================================================="
python3 {SCRATCH_ROOT}/extract_cost_metrics.py \\
    --mode normal \\
    --dir "${{RUN_DIR}}" \\
    --job {job} \\
    --case {case} \\
    --out-json "${{RUN_DIR}}/{case}_normal_riks_metrics.json" \\
    --out-csv "${{RUN_DIR}}/{case}_normal_riks_metrics.csv" || echo "WARNING: Metrics extraction failed"

echo "================================================================="
echo "Purging bulky scratch files to keep /scratch clean..."
echo "================================================================="
rm -f "${{RUN_DIR}}"/*.odb "${{RUN_DIR}}"/*.res "${{RUN_DIR}}"/*.pac "${{RUN_DIR}}"/*.stt "${{RUN_DIR}}"/*.023 "${{RUN_DIR}}"/*.mdl "${{RUN_DIR}}"/*.abq "${{RUN_DIR}}"/*.sel "${{RUN_DIR}}"/*.sim || true
rm -rf "${{RUN_DIR}}"/*.simdir || true

echo "================================================================="
echo "Finished ({case}) at $(date) with SOLVER_EXIT=${{SOLVER_EXIT}}"
echo "================================================================="
exit ${{SOLVER_EXIT}}
"""


def main() -> None:
    SCRATCH_ROOT.mkdir(parents=True, exist_ok=True)
    # Copy shared extractor script
    src_extractor = SRC_ROOT / "extract_cost_metrics.py"
    dst_extractor = SCRATCH_ROOT / "extract_cost_metrics.py"
    shutil.copy2(src_extractor, dst_extractor)

    for cfg in CASES:
        run_dir = SCRATCH_ROOT / cfg["dir_name"]
        run_dir.mkdir(parents=True, exist_ok=True)

        # 1. Copy and verify UEL
        src_uel = cfg["src_dir"] / "f42_mixed_uel.for"
        dst_uel = run_dir / "f42_mixed_uel.for"
        shutil.copy2(src_uel, dst_uel)
        actual_uel_sha = sha256_file(dst_uel)
        if actual_uel_sha != cfg["expected_uel_sha256"]:
            raise RuntimeError(
                f"UEL SHA mismatch for {cfg['case']}: got {actual_uel_sha}, expected {cfg['expected_uel_sha256']}"
            )

        # 2. Copy notifications helper
        src_notif = cfg["src_dir"] / "job_notifications.sh"
        dst_notif = run_dir / "job_notifications.sh"
        shutil.copy2(src_notif, dst_notif)
        dst_notif.chmod(dst_notif.stat().st_mode | stat.S_IXUSR)

        # 3. Copy .inp preserving every byte before *STEP, NAME=Step-2
        src_inp = cfg["src_dir"] / cfg["src_inp"]
        raw = src_inp.read_text(encoding="utf-8", errors="strict")
        marker = "*STEP, NAME=Step-2"
        idx = raw.find(marker)
        if idx < 0:
            raise RuntimeError(f"Could not locate {marker} in {src_inp}")
        prefix = raw[:idx]
        # Verify Step-1 and Step-2 markers
        if "*STEP, NAME=Step-1" not in prefix:
            raise RuntimeError(f"Step-1 missing before Step-2 in {src_inp}")
        new_inp_text = prefix + build_step2_riks(cfg["target_u2"])
        dst_inp = run_dir / cfg["dst_inp"]
        with dst_inp.open("w", encoding="utf-8", newline="\n") as f:
            f.write(new_inp_text)

        # Verify prefix parity
        written = dst_inp.read_text(encoding="utf-8")
        assert written[:idx] == prefix, f"Prefix parity check failed for {cfg['case']}"

        # 4. Write PBS script
        dst_pbs = run_dir / cfg["pbs_file"]
        with dst_pbs.open("w", encoding="utf-8", newline="\n") as f:
            f.write(build_pbs(cfg, run_dir))
        dst_pbs.chmod(dst_pbs.stat().st_mode | stat.S_IXUSR)

        print(f"=== STAGED {cfg['case'].upper()} ===")
        print(f"RUN_DIR: {run_dir}")
        print(f"UEL_SHA256: {actual_uel_sha}")
        print(f"INP_SHA256: {sha256_file(dst_inp)}")
        print(f"PBS_SHA256: {sha256_file(dst_pbs)}")
        print(f"PREFIX_BYTES_IDENTICAL: {len(prefix)}")


if __name__ == "__main__":
    main()
