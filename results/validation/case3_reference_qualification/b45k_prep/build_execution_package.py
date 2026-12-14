"""Finalize C3-B45K-FIXED-RIKS-DATACHECK-V1 execution package (offline; deck/UEL untouched)."""
import hashlib, pathlib, json, shutil
ROOT = pathlib.Path(__file__).resolve().parents[4]
OUT = ROOT / "results/validation/case3_reference_qualification/b45k_prep"
RUN_DIR = "/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1"
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""): h.update(c)
    return h.hexdigest().upper()

# 1) finalized PBS (proven 325 pattern; hash gates retained; reservation-bound guard; -r n)
cand_sha = sha(OUT / "PK_C3_B45K_RIKS.inp"); uel_sha = sha(OUT / "f42_mixed_uel.for")
assert cand_sha == "B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9"
assert uel_sha == "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
pbs = f"""#!/bin/bash
# C3-B45K-FIXED-RIKS-DATACHECK-V1 — DATACHECK ONLY (Decision A HND-C22R-B45KDC-20261214-002 GRANT; 0 retries; no solve)
#PBS -N C3_B45K_RIKS_DC
#PBS -l select=1:ncpus=1:mem=16gb
#PBS -l walltime=02:00:00
#PBS -q entry_imfdfkmq
#PBS -j oe
#PBS -r n
#PBS -o {RUN_DIR}/submit_C3_B45K_RIKS_DC.log
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de
set -euo pipefail
RUN_DIR="{RUN_DIR}"
mkdir -p "${{RUN_DIR}}/attempts"
cd "${{RUN_DIR}}"
if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi
export JOB_NAME="C3_B45K_RIKS_DC"
export NOTIFICATION_CONFIG="${{NOTIFICATION_CONFIG:-${{HOME}}/.config/adaptive-remeshing/notifications.env}}"
source "${{RUN_DIR}}/job_notifications.sh"
notification_load_config
notification_install_terminal_trap
notify_start
if ! type module >/dev/null 2>&1; then source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true; fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
module load python/gcc/11.4.0/3.11.7
command -v ifort
# mandatory runtime identity checks (fail-closed before Abaqus)
ACTUAL_UEL=$(sha256sum "${{RUN_DIR}}/f42_mixed_uel.for" | awk '{{print $1}}')
ACTUAL_INP=$(sha256sum "${{RUN_DIR}}/PK_C3_B45K_RIKS.inp" | awk '{{print $1}}')
if [ "${{ACTUAL_UEL,,}}" != "{uel_sha.lower()}" ]; then echo "ERROR UEL mismatch act=${{ACTUAL_UEL}}"; exit 1; fi
if [ "${{ACTUAL_INP,,}}" != "{cand_sha.lower()}" ]; then echo "ERROR INP mismatch act=${{ACTUAL_INP}}"; exit 1; fi
echo "Identity OK UEL=${{ACTUAL_UEL}} INP=${{ACTUAL_INP}}"
ATTEMPT_ID="c3b45k_riks_dc_${{PBS_JOBID:-manual}}"
ATTEMPT_DIR="${{RUN_DIR}}/attempts/${{ATTEMPT_ID}}"
mkdir -p "${{ATTEMPT_DIR}}"
cp -p "${{RUN_DIR}}/PK_C3_B45K_RIKS.inp" "${{ATTEMPT_DIR}}/PK_C3_B45K_RIKS.inp"
cp -p "${{RUN_DIR}}/f42_mixed_uel.for" "${{ATTEMPT_DIR}}/f42_mixed_uel.for"
cd "${{ATTEMPT_DIR}}"
python3 "${{RUN_DIR}}/n2_execution_guard.py" run-watchdog --work-dir "${{ATTEMPT_DIR}}" --stdout-log "${{ATTEMPT_DIR}}/C3_B45K_RIKS_DC_stdout.log" --sta-path "${{ATTEMPT_DIR}}/C3_B45K_RIKS_DC.sta" --inactivity-s 1800 --wall-s 6900 --exec-record "${{ATTEMPT_DIR}}/C3_B45K_RIKS_DC_exec_record.json" --attempt-id "${{ATTEMPT_ID}}" --reservation-id "RES-C3B45K-RIKS-DC-{cand_sha[:6]}" -- abaqus job=C3_B45K_RIKS_DC input="PK_C3_B45K_RIKS.inp" user="f42_mixed_uel.for" cpus=1 memory="16 gb" datacheck interactive
echo "C3_B45K_RIKS_DC_FINISHED"
"""
pbs_path = OUT / "submit_C3_B45K_RIKS_DC_FINAL.pbs"
pbs_path.write_bytes(pbs.replace("\r\n", "\n").encode("utf-8"))
pbs_sha = sha(pbs_path)

# 2) guard copy (qualified implementation, verbatim)
guard_src = ROOT / "models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/n2_execution_guard.py"
if not guard_src.exists():
    guard_src = ROOT / "models/pandey_kumar_mode1/325_c22_restart_investigation/c3_fixed_riks_prep/n2_execution_guard.py"
shutil.copyfile(guard_src, OUT / "n2_execution_guard.py")
guard_sha = sha(OUT / "n2_execution_guard.py"); notif_sha = sha(OUT / "job_notifications.sh")

command = f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq {RUN_DIR}/submit_C3_B45K_RIKS_DC_FINAL.pbs"'
manifest = {
  "batch_name": "M1_C3_B45K_RIKS_DC_BATCH",
  "campaign_id": "CASE3_FIXED_MESH_RIKS_REFERENCE",
  "adapter": "mode1-qualified-batch-v2",
  "execution_entrypoint": "scripts/hpc/Invoke-Mode1Execution.ps1",
  "scientific_scope": "MODE1",
  "technical_stage": "CASE3_METHOD_C_N2",
  "execution_boundary_classification": "BOUNDED_FIXED_MESH_RIKS_DATACHECK_ONLY",
  "automatic_retry": False,
  "max_submissions": 1,
  "remote_run_dir": RUN_DIR,
  "files": {
    "PK_C3_B45K_RIKS.inp": cand_sha.lower(),
    "f42_mixed_uel.for": uel_sha.lower(),
    "job_notifications.sh": notif_sha.lower(),
    "n2_execution_guard.py": guard_sha.lower(),
    "submit_C3_B45K_RIKS_DC_FINAL.pbs": pbs_sha.lower()
  },
  "jobs": [{
    "id": "C3_B45K_RIKS_DC",
    "job_kind": "DATACHECK_BOOTSTRAP",
    "purpose": "B-mesh (45,009 el) RIKS datacheck only; RIKS data 0.002,1.0,1E-14,0.002,1.0 (5 fields: init arc, est. total arc scale, min arc, max arc, max LPF — B45K-CLAR-03); 1 CPU/16GB/2h. NO SOLVE. Step-1 parity NOT a datacheck criterion (B45K-CLAR-01).",
    "input": "PK_C3_B45K_RIKS.inp",
    "user_subroutine": "f42_mixed_uel.for",
    "pbs": "submit_C3_B45K_RIKS_DC_FINAL.pbs",
    "datacheck": "C3_B45K_RIKS_DC.dat",
    "cpus": 1, "memory_gb": 16, "walltime_hours": 2,
    "queue": "entry_imfdfkmq", "execution": "single-rank serial",
    "max_submissions": 1, "depends_on": [],
    "command": command,
    "command_sha256": hashlib.sha256(command.encode()).hexdigest()
  }],
  "hypothesis": "Frozen CE8D5EDC B-mesh RIKS candidate (declared UEL substitution vs historical E5C98B6F REF-B — B45K-CLAR-02) is input-processing compatible. Datacheck proves compatibility ONLY (B45K-CLAR-05).",
  "acceptance": "Datacheck COMPLETE 0 errors; executed hashes exact; RIKS Step-2 accepted by input processor; STOP — solve needs separate Decision A.",
  "submission_authorized": True, "datacheck_authorized": True, "solve_authorized": False,
  "activation": "Bound to validated reply HND-C22R-B45KDC-20261214-002 (APPROVE/GRANT conditional; B45K-CLAR-01..05 + mandatory finalization). Named-job once-only via mode1_execution_gate. HOLD_AT_V3 preserved outside this single datacheck.",
  "review_correlation_id": "HND-C22R-B45KDC-20261214-002"
}
mpath = OUT / "C3_B45K_RIKS_DC_AUTHORIZATION.json"
mpath.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
print("PBS_FINAL", pbs_sha)
print("GUARD", guard_sha, "from", str(guard_src.relative_to(ROOT)))
print("MANIFEST", sha(mpath))
print("CMD_SHA", manifest["jobs"][0]["command_sha256"])
