#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import gzip
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DRV_DIR = HERE
CORE = None
sys.path.insert(0, str(DRV_DIR))
import autonomous_driver_v1 as core  # noqa: E402

cfg = core.load_case_config(path=HERE / "autonomous_driver_configs" / "case2_v5.json")

OUT_DIR = REPO / "models" / "pandey_kumar_mode1" / "336_autonomous_driver_v1" / "P1_case2_singlejob_v5_entryq"
BUNDLE_NAME = "AUTODRV_C2_BUNDLE.tar.gz"
PBS_NAME = "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V5.pbs"
MANIFEST_NAME = "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V5_MANIFEST.json"
JOB_NAME = "PK_AUTODRV_C2_SINGLEJOB_EQ_V5"
RUN_DIR = "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v5_entryq"
CONTRACT_ID = "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V5"

# Clean output dir
if OUT_DIR.exists():
    shutil.rmtree(OUT_DIR)
OUT_DIR.mkdir(parents=True, exist_ok=True)

# 1. Bundle
import autonomous_driver_abaqus as abaqus_core  # noqa: E402

bundle_manifest = abaqus_core.bundle_source_manifest(cfg, repo_root=REPO)
assert bundle_manifest["all_present"], bundle_manifest["missing"]

bundle_path = OUT_DIR / BUNDLE_NAME
with bundle_path.open("wb") as f:
    gz = gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0)
    tf = tarfile.open(fileobj=gz, mode="w", format=tarfile.GNU_FORMAT)
    for entry in sorted(bundle_manifest["files"], key=lambda x: x["rel"]):
        p = REPO / entry["rel"]
        ti = tf.gettarinfo(str(p), arcname=entry["rel"])
        ti.mtime = 0
        ti.uid = 0
        ti.gid = 0
        ti.uname = ""
        ti.gname = ""
        ti.mode = 0o644
        with p.open("rb") as fh:
            tf.addfile(ti, fh)
    tf.close()
    gz.close()

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()

bundle_sha = sha256_file(bundle_path)

# 2. job_notifications.sh exact bytes
notif_src = REPO / "scripts" / "hpc" / "notifications" / "job_notifications.sh"
notif_dst = OUT_DIR / "job_notifications.sh"
shutil.copyfile(notif_src, notif_dst)
notif_sha = sha256_file(notif_dst)

# 3. PBS from template + adjustments
base_pbs = core.emit_pbs_template(
    case_id="case2",
    run_dir=RUN_DIR,
    job_name=JOB_NAME,
    walltime="12:00:00",
    bundle_root="$RUN_DIR/bundle",
)
# Replace invocation line and add tar extraction. Build manually via line filtering.
lines = base_pbs.split("\n")
out_lines = []
for ln in lines:
    if ln.strip().startswith("python3 ") and "autonomous_driver_v1.py" in ln:
        # add tar extraction before python invocation
        out_lines.append('mkdir -p "${RUN_DIR}/bundle"')
        out_lines.append('tar -xzf "${RUN_DIR}/' + BUNDLE_NAME + '" -C "${RUN_DIR}/bundle"')
        out_lines.append(
            'python3 "${BUNDLE_ROOT}/results/validation/adaptive_increment_controller_v1/autonomous_driver_v1.py" '
            'run --mode real --repo-root "${BUNDLE_ROOT}" '
            '--config "${BUNDLE_ROOT}/results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v5.json" '
            '--run-dir "${RUN_DIR}" --resume'
        )
    else:
        out_lines.append(ln)
        if ln.strip() == "export OMP_NUM_THREADS=1":
            out_lines.append("export OPENBLAS_NUM_THREADS=1")
pbs_text = "\n".join(out_lines)
# ensure LF
pbs_text = pbs_text.replace("\r\n", "\n")
# Verify module load both present (template already has)
assert "module load gcc/11.4.0 intel/2024.2.0 abaqus/2023" in pbs_text
assert "module load python/gcc/11.4.0/3.11.7" in pbs_text
pbs_path = OUT_DIR / PBS_NAME
pbs_path.write_bytes(pbs_text.encode("utf-8"))
pbs_sha = sha256_file(pbs_path)

# bash -n
import shutil as _sh
_bash = _sh.which("bash")
if _bash:
    bash_check = subprocess.run([_bash, "-n", str(pbs_path)], capture_output=True, text=True)
    bash_ok = (bash_check.returncode == 0)
    bash_stderr = bash_check.stderr
else:
    bash_ok = None
    bash_stderr = "bash not found on build host"

# 4. UEL source hash
uel_rel = cfg["coarse_donor"]["uel_rel"]
uel_src = REPO / uel_rel
uel_sha = sha256_file(uel_src).upper()

# driver source hashes
driver_files = [
    "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1.py",
    "results/validation/adaptive_increment_controller_v1/autonomous_driver_abaqus.py",
    "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v5.json",
]
driver_hashes = {rel: sha256_file(REPO / rel) for rel in driver_files}

# 4b. Bundle extracted import smoke test (must succeed in clean temp dir)
import tempfile
_tmp = Path(tempfile.mkdtemp(prefix="autodrv_bundle_smoke_"))
try:
    with tarfile.open(bundle_path, "r:gz") as _tf:
        _tf.extractall(_tmp)
    _drv = _tmp / "results/validation/adaptive_increment_controller_v1"
    _smoke = subprocess.run(
        [sys.executable, "-c",
         f"import sys; sys.path.insert(0, r'{_drv}'); import autonomous_driver_abaqus as ad; "
         f"ob=ad.build_obstacle_text({{1:(0.0,0.0),2:(1.0,0.0),3:(1.0,1.0),4:(0.0,1.0)}}, {{1:[1,2,3,4]}}, {{}}, {{}}); "
         f"print('BUNDLE_IMPORT_OK', len(ob['text']))"],
        cwd=str(_tmp), capture_output=True, text=True)
    import_smoke_ok = ("BUNDLE_IMPORT_OK" in _smoke.stdout)
    import_smoke_err = _smoke.stderr[-2000:]
    if not import_smoke_ok:
        raise SystemExit("BUNDLE_IMPORT_SMOKE_FAILED: " + import_smoke_err)
finally:
    import shutil as _sh2
    _sh2.rmtree(_tmp, ignore_errors=True)

# 5. Manifest
files_map = {
    BUNDLE_NAME: bundle_sha,
    PBS_NAME: pbs_sha,
    "job_notifications.sh": notif_sha,
}
command = 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entryq ' + RUN_DIR + '/' + PBS_NAME + '"'
command_sha = hashlib.sha256(command.encode("utf-8")).hexdigest().lower()

manifest = {
    "adapter": "mode1-autonomous-driver-v1",
    "batch_name": "M1_AUTODRV_C2_SINGLEJOB_EQ_V5",
    "scientific_scope": "MODE1",
    "technical_stage": "AUTONOMOUS_DRIVER_V1",
    "campaign_id": "AUTODRV_V1_CASE2_V5",
    "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V5",
    "g0_qualification_contract": CONTRACT_ID,
    "stage": 1,
    "stage_kind": "AUTONOMOUS_SINGLE_JOB",
    "stage_job_name": JOB_NAME,
    "remote_run_dir": RUN_DIR,
    "config_rel": "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v5.json",
    "config_max_cycles": 40,
    "config_u2_advance_mm": 0.0003,
    "controller_entrypoint": "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1.py -ManifestPath models/pandey_kumar_mode1/336_autonomous_driver_v1/P1_case2_singlejob_v5_entryq/" + MANIFEST_NAME,
    "direct_qsub_prohibited": True,
    "purpose": "Case 2 single-job autonomous driver V5 severance continuation after V4 (job 1430223, 16 accepted cycles then cycle-17 mesh-selection-induced Step-1 hold failure): fresh full run, max_cycles=40, u2_advance 0.0003 mm unchanged, gates/tolerances/physics unchanged; corridor y-band fix preserves 3310-el mesh near collapse.",
    "acceptance": "Single PBS job completes autonomous driver run; terminal status recorded.",
    "acceptance_criteria": ["AC1-SINGLE-JOB-AUTONOMOUS-DRIVER-CASE2"],
    "max_submissions": 1,
    "automatic_retry": False,
    "uel_source": uel_rel,
    "uel_sha256": uel_sha,
    "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
    "driver_source_hashes": driver_hashes,
    "files": files_map,
    "jobs": [
        {
            "id": JOB_NAME,
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "input": BUNDLE_NAME,
            "pbs": PBS_NAME,
            "command": command,
            "command_sha256": command_sha,
            "cpus": 1,
            "memory_gb": 16,
            "walltime_hours": 12,
            "queue": "entryq",
            "execution": "single-rank serial",
            "mpi": False,
            "smp": False,
            "depends_on": [],
            "max_submissions": 1,
            "purpose": "Autonomous Method C Case 2 single job.",
        }
    ],
    "resources": {
        "ncpus": 1,
        "memory_gb_max": 16,
        "walltime_hours_max": 12,
    },
}

manifest_path = OUT_DIR / MANIFEST_NAME
manifest_text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
manifest_path.write_bytes(manifest_text.encode("utf-8"))
manifest_sha = sha256_file(manifest_path)

# BUILD_SUMMARY
summary = {
    "out_dir": str(OUT_DIR),
    "bundle_sha256": bundle_sha,
    "pbs_sha256": pbs_sha,
    "manifest_sha256": manifest_sha,
    "command_sha256": command_sha,
    "notif_sha256": notif_sha,
    "uel_sha256": uel_sha.lower(),
    "bash_n_ok": bash_ok,
    "bash_n_stderr": bash_stderr,
    "file_sizes": {p.name: p.stat().st_size for p in OUT_DIR.iterdir() if p.is_file()},
    "bundle_files": [e["rel"] for e in bundle_manifest["files"]],
}
(OUT_DIR / "BUILD_SUMMARY.json").write_bytes((json.dumps(summary, indent=2, sort_keys=True) + "\n").encode("utf-8"))

print(json.dumps({
    "manifest_sha256": manifest_sha.upper(),
    "pbs_sha256": pbs_sha.upper(),
    "bundle_sha256": bundle_sha.upper(),
    "command_sha256": command_sha.upper(),
    "notif_sha256": notif_sha.upper(),
    "bash_n_ok": bash_ok,
}, indent=2, sort_keys=True))
