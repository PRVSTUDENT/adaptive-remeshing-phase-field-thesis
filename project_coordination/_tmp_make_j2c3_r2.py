import hashlib
import json
from pathlib import Path

root = Path(r"D:\Master thesis\normal-baselines-20261217")
base = root / "models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison"
src = base / "rerun_r1"
dst = base / "rerun_r2"

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()

UEL = "E5C98B6F601B1CD586571F8E24F357D15ABBD1C5D5487B52903BA249734279B2"

# build DC and solve dirs
for kind in ("dc", "solve"):
    (dst / kind).mkdir(parents=True, exist_ok=True)
    inp_text = (src / kind / "PK_F1859_J2_C3_RERUN.inp").read_text(encoding="utf-8")
    assert ".001, 1.0, 1.0e-8, .001\n" in inp_text
    inp_text = inp_text.replace(".001, 1.0, 1.0e-8, .001\n", "0.0001, 1.0, 1.0e-12, 0.00025\n")
    (dst / kind / "PK_F1859_J2_C3_RERUN.inp").write_bytes(inp_text.encode("utf-8"))
    (dst / kind / "f42_native_miseseri_interface_v1.for").write_bytes((src / kind / "f42_native_miseseri_interface_v1.for").read_bytes())
    (dst / kind / "job_notifications.sh").write_bytes((src / kind / "job_notifications.sh").read_bytes())

INP = sha(dst / "dc/PK_F1859_J2_C3_RERUN.inp")
assert sha(dst / "solve/PK_F1859_J2_C3_RERUN.inp") == INP
assert sha(dst / "solve/f42_native_miseseri_interface_v1.for") == UEL


def pbs(kind):
    is_dc = kind == "dc"
    name = "F1859_J2_C3_RERUN_R2_DC" if is_dc else "F1859_J2_C3_RERUN_R2_SOLVE"
    job = "F1859_J2_C3_RERUN_R2_RUN"
    job_abq = "F1859_J2_C3_RERUN_R2"
    rundir = "/scratchtemp/pr21vyci/runs/f1859_j2c3_rerun_r2_dc" if is_dc else "/scratchtemp/pr21vyci/runs/f1859_j2c3_rerun_r2_solve"
    wall = "01:00:00" if is_dc else "168:00:00"
    dcf = " datacheck" if is_dc else ""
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
abaqus job={job_abq} input=PK_F1859_J2_C3_RERUN.inp user=f42_native_miseseri_interface_v1.for cpus=1 memory="16 gb" double=both interactive{dcf}
RC=$?
set -e
echo "END $(date -u +%FT%TZ) rc=$RC"
exit $RC
"""


for kind in ("dc", "solve"):
    name = "submit_F1859_J2_C3_RERUN_R2_DC.pbs" if kind == "dc" else "submit_F1859_J2_C3_RERUN_R2_SOLVE.pbs"
    (dst / kind / name).write_bytes(pbs(kind).replace("\r\n", "\n").encode("utf-8"))

summary = {
    "retry": "R2",
    "source_deck": "rerun_r1/PK_F1859_J2_C3_RERUN.inp",
    "deck_sha256": INP,
    "uel_sha256": UEL,
    "changes_from_R1": [
        "Step-2 *STATIC line .001, 1.0, 1.0e-8, .001 -> 0.0001, 1.0, 1.0e-12, 0.00025",
        "R1 changes retained: no *RESTART, FIELD freq 10 both steps, CONTROLS TIME INCREMENTATION 20,20,25,35,30,15,50,10, CONTROLS LINE SEARCH 4, INC 100000, *NODE PRINT FREQ=1 U2/RF2",
    ],
    "unchanged": "45,009 physical elements, geometry, holes, notch, BCs, prescribed displacement (Step-1 0.05 mm, Step-2 1.5 mm), material, phase-field formulation, native MISESERI UEL, loading history",
    "datacheck_job": "F1859_J2_C3_RERUN_R2_DC",
    "solve_job": "F1859_J2_C3_RERUN_R2_SOLVE",
}
(dst / "RERUN_R2_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
print(json.dumps(summary, indent=2))
