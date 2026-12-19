#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build Stage B (Cases 1 and 4) single-job autonomous driver packages."""
import gzip
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DRV_DIR = HERE
sys.path.insert(0, str(DRV_DIR))
import autonomous_driver_v1 as core  # noqa: E402
import autonomous_driver_abaqus as abaqus_core  # noqa: E402

SPECS = [
    {
        "case_id": "case1",
        "config_name": "case1_v2.json",
        "out_dir": "P0_case1_singlejob_v2_entryq",
        "bundle_name": "AUTODRV_C1_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V2.pbs",
        "manifest_name": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V2_MANIFEST.json",
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V2",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v2_entryq",
        "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V2",
        "batch_name": "M1_AUTODRV_C1_SINGLEJOB_EQ_V2",
        "campaign_id": "AUTODRV_V1_CASE1_V2",
        "operation_id": "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V2",
        "purpose": "Stage B Case 1 single-job autonomous driver V2 severance validation: slit-safe red_green_current progressive refinement, 100 Step-2 incs, real protocol rollback to earlier donor Step-2 increments on gate breach; max_cycles=30, u2_advance 0.0003 mm, gates/tolerances/physics unchanged.",
    },
    {
        "case_id": "case4",
        "config_name": "case4_v2.json",
        "out_dir": "P2_case4_singlejob_v2_entryq",
        "bundle_name": "AUTODRV_C4_BUNDLE.tar.gz",
        "pbs_name": "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V2.pbs",
        "manifest_name": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V2_MANIFEST.json",
        "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V2",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v2_entryq",
        "contract_id": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V2",
        "batch_name": "M1_AUTODRV_C4_SINGLEJOB_EQ_V2",
        "campaign_id": "AUTODRV_V1_CASE4_V2",
        "operation_id": "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V2",
        "purpose": "Stage B Case 4 seven-hole single-job autonomous driver V2 severance validation: DAT-selected single-frame coarse ODB extraction (fixing V1 1430242 OOM Exit 137) + real protocol rollback to earlier donor Step-2 increments; max_cycles=30, u2_advance 0.0004 mm, gates/tolerances/physics unchanged.",
    },
]


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def build_one(spec):
    cfg = core.load_case_config(path=HERE / "autonomous_driver_configs" / spec["config_name"])
    assert cfg["case_id"] == spec["case_id"], (cfg["case_id"], spec["case_id"])
    out_dir = REPO / "models" / "pandey_kumar_mode1" / "336_autonomous_driver_v1" / spec["out_dir"]
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    bundle_manifest = abaqus_core.bundle_source_manifest(cfg, repo_root=REPO)
    assert bundle_manifest["all_present"], bundle_manifest["missing"]
    bundle_path = out_dir / spec["bundle_name"]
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
    bundle_sha = sha256_file(bundle_path)

    notif_src = REPO / "scripts" / "hpc" / "notifications" / "job_notifications.sh"
    notif_dst = out_dir / "job_notifications.sh"
    shutil.copyfile(notif_src, notif_dst)
    notif_sha = sha256_file(notif_dst)

    walltime_str = spec.get("walltime", "12:00:00")
    walltime_hours = int(spec.get("walltime_hours", 12))
    memory_gb = int(spec.get("memory_gb", 16))
    base_pbs = core.emit_pbs_template(
        case_id=spec["case_id"],
        run_dir=spec["run_dir"],
        job_name=spec["job_name"],
        walltime=walltime_str,
        bundle_root="$RUN_DIR/bundle",
        memory_gb=memory_gb,
    )
    config_rel = "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/" + spec["config_name"]
    out_lines = []
    for ln in base_pbs.split("\n"):
        if ln.strip().startswith("python3 ") and "autonomous_driver_v1.py" in ln:
            out_lines.append('mkdir -p "${RUN_DIR}/bundle"')
            out_lines.append('tar -xzf "${RUN_DIR}/' + spec["bundle_name"] + '" -C "${RUN_DIR}/bundle"')
            out_lines.append(
                'python3 "${BUNDLE_ROOT}/results/validation/adaptive_increment_controller_v1/autonomous_driver_v1.py" '
                'run --mode real --repo-root "${BUNDLE_ROOT}" '
                '--config "${BUNDLE_ROOT}/' + config_rel + '" '
                '--run-dir "${RUN_DIR}" --resume'
            )
        else:
            out_lines.append(ln)
            if ln.strip() == "export OMP_NUM_THREADS=1":
                out_lines.append("export OPENBLAS_NUM_THREADS=1")
    pbs_text = "\n".join(out_lines).replace("\r\n", "\n")
    assert "module load gcc/11.4.0 intel/2024.2.0 abaqus/2023" in pbs_text
    assert "module load python/gcc/11.4.0/3.11.7" in pbs_text
    pbs_path = out_dir / spec["pbs_name"]
    pbs_path.write_bytes(pbs_text.encode("utf-8"))
    pbs_sha = sha256_file(pbs_path)

    bash_ok = None
    bash_stderr = ""
    _bash = shutil.which("bash")
    if _bash:
        bc = subprocess.run([_bash, "-n", str(pbs_path)], capture_output=True, text=True)
        bash_ok = (bc.returncode == 0)
        bash_stderr = bc.stderr

    uel_rel = cfg["coarse_donor"]["uel_rel"]
    uel_sha = sha256_file(REPO / uel_rel).upper()
    driver_files = [
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1.py",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_abaqus.py",
        config_rel,
    ]
    driver_hashes = {rel: sha256_file(REPO / rel) for rel in driver_files}

    tmp = Path(tempfile.mkdtemp(prefix="autodrv_stageb_smoke_"))
    try:
        with tarfile.open(bundle_path, "r:gz") as _tf:
            _tf.extractall(tmp)
        _drv = tmp / "results/validation/adaptive_increment_controller_v1"
        _smoke = subprocess.run(
            [sys.executable, "-c",
             f"import sys; sys.path.insert(0, r'{_drv}'); import autonomous_driver_abaqus as ad; "
             f"ob=ad.build_obstacle_text({{1:(0.0,0.0),2:(1.0,0.0),3:(1.0,1.0),4:(0.0,1.0)}}, {{1:[1,2,3,4]}}, {{}}, {{}}); "
             f"print('BUNDLE_IMPORT_OK', len(ob['text']))"],
            cwd=str(tmp), capture_output=True, text=True)
        if "BUNDLE_IMPORT_OK" not in _smoke.stdout:
            raise SystemExit("BUNDLE_IMPORT_SMOKE_FAILED " + spec["case_id"] + ": " + _smoke.stderr[-2000:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    files_map = {
        spec["bundle_name"]: bundle_sha,
        spec["pbs_name"]: pbs_sha,
        "job_notifications.sh": notif_sha,
    }
    command = 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entryq ' + spec["run_dir"] + '/' + spec["pbs_name"] + '"'
    command_sha = hashlib.sha256(command.encode("utf-8")).hexdigest().lower()
    manifest = {
        "adapter": "mode1-autonomous-driver-v1",
        "batch_name": spec["batch_name"],
        "scientific_scope": "MODE1",
        "technical_stage": "AUTONOMOUS_DRIVER_V1",
        "campaign_id": spec["campaign_id"],
        "operation_id": spec["operation_id"],
        "g0_qualification_contract": spec["contract_id"],
        "stage": 1,
        "stage_kind": "AUTONOMOUS_SINGLE_JOB",
        "stage_job_name": spec["job_name"],
        "remote_run_dir": spec["run_dir"],
        "config_rel": config_rel,
        "config_max_cycles": int(cfg["cycle"]["max_cycles"]),
        "config_u2_advance_mm": float(cfg["cycle"]["u2_advance_mm"]),
        "controller_entrypoint": "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1.py -ManifestPath models/pandey_kumar_mode1/336_autonomous_driver_v1/" + spec["out_dir"] + "/" + spec["manifest_name"],
        "direct_qsub_prohibited": True,
        "purpose": spec["purpose"],
        "acceptance": "Single PBS job completes autonomous driver run; terminal status recorded.",
        "acceptance_criteria": ["AC1-SINGLE-JOB-AUTONOMOUS-DRIVER-" + spec["case_id"].upper()],
        "max_submissions": 1,
        "automatic_retry": False,
        "uel_source": uel_rel,
        "uel_sha256": uel_sha,
        "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
        "driver_source_hashes": driver_hashes,
        "files": files_map,
        "jobs": [{
            "id": spec["job_name"],
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "input": spec["bundle_name"],
            "pbs": spec["pbs_name"],
            "command": command,
            "command_sha256": command_sha,
            "cpus": 1,
            "memory_gb": memory_gb,
            "walltime_hours": walltime_hours,
            "queue": "entryq",
            "execution": "single-rank serial",
            "mpi": False,
            "smp": False,
            "depends_on": [],
            "max_submissions": 1,
            "purpose": "Autonomous Method C " + spec["case_id"] + " single job.",
        }],
        "resources": {"ncpus": 1, "memory_gb_max": memory_gb, "walltime_hours_max": walltime_hours},
    }
    manifest_path = out_dir / spec["manifest_name"]
    manifest_path.write_bytes((json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    manifest_sha = sha256_file(manifest_path)
    summary = {
        "out_dir": str(out_dir),
        "bundle_sha256": bundle_sha,
        "pbs_sha256": pbs_sha,
        "manifest_sha256": manifest_sha,
        "command_sha256": command_sha,
        "notif_sha256": notif_sha,
        "uel_sha256": uel_sha.lower(),
        "memory_gb": memory_gb,
        "walltime_hours": walltime_hours,
        "bash_n_ok": bash_ok,
        "bash_n_stderr": bash_stderr,
        "file_sizes": {p.name: p.stat().st_size for p in out_dir.iterdir() if p.is_file()},
        "bundle_files": [e["rel"] for e in bundle_manifest["files"]],
    }
    (out_dir / "BUILD_SUMMARY.json").write_bytes((json.dumps(summary, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return {
        "case_id": spec["case_id"],
        "manifest_sha256": manifest_sha.upper(),
        "pbs_sha256": pbs_sha.upper(),
        "bundle_sha256": bundle_sha.upper(),
        "command_sha256": command_sha.upper(),
        "notif_sha256": notif_sha.upper(),
    }


def main():
    results = [build_one(s) for s in SPECS]
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
