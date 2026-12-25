from pathlib import Path

root = Path(r"D:\Master thesis\normal-baselines-20261217")
out = root / "models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/rerun_r1"
srcdir = root / "models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/job2_adaptive_case3"
for k in ("dc", "solve"):
    (out / k).parent.mkdir(parents=True, exist_ok=True)

INP = "96E8FB3CDE8596D8307211712BE31BE5CFC5B6CAA0AFD7DCCD19EC43E231AAC2"
UEL = "E5C98B6F601B1CD586571F8E24F357D15ABBD1C5D5487B52903BA249734279B2"

def pbs(kind):
    is_dc = kind == "dc"
    name = "F1859_J2_C3_RERUN_R1_DC" if is_dc else "F1859_J2_C3_RERUN_R1_SOLVE"
    rundir = "/scratchtemp/pr21vyci/runs/f1859_j2c3_rerun_r1_dc" if is_dc else "/scratchtemp/pr21vyci/runs/f1859_j2c3_rerun_r1_solve"
    wall = "01:00:00" if is_dc else "168:00:00"
    dcflag = " datacheck" if is_dc else ""
    return f"""#!/bin/bash
#PBS -N {name}
#PBS -l select=1:ncpus=1:mem=16gb
#PBS -l walltime={wall}
#PBS -q entryq
#PBS -j oe
#PBS -o {rundir}/pbs_execution.log
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de

set -euo pipefail
RUN_DIR="{rundir}"
cd "${{RUN_DIR}}"
export JOB_NAME="{name}"
if [[ -f job_notifications.sh ]]; then
  source "${{RUN_DIR}}/job_notifications.sh"
  notification_load_config || true
  notification_install_terminal_trap || true
  notify_start || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
python3 - <<'PYEOF'
import hashlib, sys
pairs = [("PK_F1859_J2_C3_RERUN.inp", "{INP}"), ("f42_native_miseseri_interface_v1.for", "{UEL}")]
for f, exp in pairs:
    got = hashlib.sha256(open(f, "rb").read()).hexdigest().upper()
    print(f, got, "MATCH" if got == exp else "MISMATCH")
    if got != exp:
        sys.exit(41)
PYEOF
echo "START $(date -u +%FT%TZ)"
set +e
abaqus job=F1859_J2_C3_RERUN_R1 input=PK_F1859_J2_C3_RERUN.inp user=f42_native_miseseri_interface_v1.for cpus=1 memory="16 gb" double=both interactive{dcflag}
RC=$?
set -e
echo "END $(date -u +%FT%TZ) rc=$RC"
exit $RC
"""

for k in ("dc", "solve"):
    name = "submit_F1859_J2_C3_RERUN_R1_DC.pbs" if k == "dc" else "submit_F1859_J2_C3_RERUN_R1_SOLVE.pbs"
    (out / k / name).write_bytes(pbs(k).replace("\r\n", "\n").encode("utf-8"))
    for f in ("job_notifications.sh",):
        (out / k / f).write_bytes((srcdir / f).read_bytes())
print("written")
