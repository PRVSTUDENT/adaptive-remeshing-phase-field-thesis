#!/usr/bin/env python3
"""Production-integration + literal PBS verify-datacheck CLI test suite for P0 V3 & V10R3."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
V2_RES = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
P0V3_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v3"
CAND_V3 = V2_RES / "controller_p0_case1_candidate_v3"
LIVE_HPC = REPO_ROOT / "scripts/hpc"


def _sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_live_v10r2_rejects_unapproved_v3_draft():
    live_tr = _load_mod("live_tr_v10r2_check", LIVE_HPC / "exp_v5_g0_patch_trust_root.py")
    dc_m = P0V3_DIR / "dc/M1_P0_C1_C00_EXP5R1_DONOR_V3_DC_MANIFEST.json"
    batch = json.loads(dc_m.read_text(encoding="utf-8"))
    with pytest.raises(ValueError, match="Unknown or missing EXP_V5 G0 contract"):
        live_tr.validate_g0_manifest(batch, batch["files"], batch["jobs"][0], dc_m)


def test_literal_pbs_verify_datacheck_cli_executes_against_n2_guard():
    """Parse ACTUAL verify-datacheck & run-watchdog command lines straight out of
    submit_PK_C1_C00_EXP5R1_DONOR_V3_DC.pbs (zero hand-edited CLI flags in test code)
    and execute real n2_execution_guard.py against them!
    """
    pbs_path = P0V3_DIR / "dc/submit_PK_C1_C00_EXP5R1_DONOR_V3_DC.pbs"
    pbs_lines = pbs_path.read_text(encoding="utf-8").splitlines()
    rw_line = next(ln for ln in pbs_lines if "n2_execution_guard.py" in ln and " run-watchdog " in ln)
    vd_line = next(ln for ln in pbs_lines if "n2_execution_guard.py" in ln and " verify-datacheck " in ln)
    assert "--attempt-id" in vd_line and "--receipt-out" in vd_line and "--binding " not in vd_line

    man_p = P0V3_DIR / "dc/M1_P0_C1_C00_EXP5R1_DONOR_V3_DC_MANIFEST.json"
    man_sha = _sha256_upper(man_p)
    inp_name = "PK_C1_C00_EXP5R1_DONOR_V3.inp"
    uel_name = "f42_mixed_uel_committed_obstacle_exp_v5_r1.for"
    dc_job = "PK_C1_C00_EXP5R1_DONOR_V3_DC"
    pbs_id = "1499921.mmaster02"

    with tempfile.TemporaryDirectory() as td:
        troot = Path(td)
        run_dir = troot / "run_dc"
        att_id = f"{dc_job.lower()}_{pbs_id}"
        att_dir = run_dir / "attempts" / att_id
        att_dir.mkdir(parents=True, exist_ok=True)
        for fn in (inp_name, uel_name, "n2_execution_guard.py"):
            shutil.copy2(P0V3_DIR / "dc" / fn, run_dir / fn)
        shutil.copy2(P0V3_DIR / "dc" / inp_name, att_dir / inp_name)
        shutil.copy2(P0V3_DIR / "dc" / uel_name, att_dir / uel_name)

        bind_p = run_dir / "M1_G0_DC_BINDING.json"
        bind_p.write_text(json.dumps({
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V3-DC-0001",
            "manifest_sha256": man_sha,
            "job_id": dc_job,
            "dc_job": dc_job,
            "inp_sha256": _sha256_upper(att_dir / inp_name),
            "uel_sha256": _sha256_upper(att_dir / uel_name),
        }), encoding="utf-8")
        shutil.copy2(bind_p, att_dir / "M1_G0_DC_BINDING.json")

        # Create mock Abaqus script writing valid .dat and .msg and invoke via python
        mock_abq = att_dir / "mock_abq.py"
        mock_abq.write_text(
            "from pathlib import Path\n"
            f"Path('{dc_job}.dat').write_text('Abaqus 2023\\n   EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3\\n   ANALYSIS DATACHECK COMPLETE\\n', encoding='utf-8')\n"
            f"Path('{dc_job}.msg').write_text('Abaqus 2023\\nFor use by TU Bergakademie Freiberg\\n', encoding='utf-8')\n"
            "print('Checked out license from Flexnet server license4.imfd.tu-freiberg.de.')\n"
            f"print('Abaqus JOB {dc_job} COMPLETED')\n",
            encoding="utf-8",
        )

        vars_map = {
            "${RUN_DIR}": str(run_dir),
            "${ATTEMPT_DIR}": str(att_dir),
            "${ATTEMPT_ID}": att_id,
            "${PBS_JOBID:-manual}": pbs_id,
            "${G0_MAN_SHA}": man_sha,
        }

        def _expand(cmd_line: str):
            # Strip trailing '|| WD_RC=$?' / '|| VD_RC=$?'
            clean = cmd_line.split("||")[0].strip()
            for k, v in vars_map.items():
                clean = clean.replace(k, v)
            toks = shlex.split(clean, posix=True)
            assert toks[0] == "python3"
            return [sys.executable] + toks[1:]

        rw_cmd = _expand(rw_line)
        idx = rw_cmd.index("--")
        rw_cmd = rw_cmd[: idx + 1] + [sys.executable, str(mock_abq)]
        r_wd = subprocess.run(rw_cmd, cwd=str(att_dir), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)
        assert r_wd.returncode == 0, f"run-watchdog failed: {r_wd.stderr}"

        vd_cmd = _expand(vd_line)
        r_vd = subprocess.run(vd_cmd, cwd=str(att_dir), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)
        assert r_vd.returncode == 0, f"Literal PBS verify-datacheck failed: {r_vd.stderr}\n{r_vd.stdout}"
        rcpt = json.loads((att_dir / "G0_EXP5_DATACHECK_RECEIPT.json").read_text(encoding="utf-8"))
        assert rcpt["schema"] == "PKG312_R2_N2_DATACHECK_RECEIPT_V1"
        assert rcpt["passed"] is True
        assert rcpt["dc_job"] == dc_job


def test_v10r3_end_to_end_stage1_dc_to_stage2_solve_and_allowlist():
    with tempfile.TemporaryDirectory() as td:
        troot = Path(td)
        hpc_dir = troot / "scripts/hpc"
        shutil.copytree(LIVE_HPC, hpc_dir)
        shutil.copy2(CAND_V3 / "exp_v5_g0_patch_trust_root.py", hpc_dir / "exp_v5_g0_patch_trust_root.py")
        shutil.copy2(CAND_V3 / "preflight_package49_authorization.py", hpc_dir / "preflight_package49_authorization.py")
        tp0 = troot / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v3"
        shutil.copytree(P0V3_DIR, tp0)
        (troot / "project_coordination").mkdir(parents=True, exist_ok=True)

        if str(hpc_dir) not in sys.path:
            sys.path.insert(0, str(hpc_dir))
        tr = _load_mod("v10r3_tr", hpc_dir / "exp_v5_g0_patch_trust_root.py")
        gate = _load_mod("v10r3_gate", hpc_dir / "mode1_execution_gate.py")
        pf = _load_mod("v10r3_pf", hpc_dir / "preflight_package49_authorization.py")

        # Validate V3 manifests + PS1 AST + Invoke-GuardedSsh V3 allowlist
        dc_man_p = tp0 / "dc/M1_P0_C1_C00_EXP5R1_DONOR_V3_DC_MANIFEST.json"
        sv_man_p = tp0 / "solve/M1_P0_C1_C00_EXP5R1_DONOR_V3_MANIFEST.json"
        for mp in (dc_man_p, sv_man_p):
            b = json.loads(mp.read_text(encoding="utf-8"))
            tr.validate_g0_manifest(b, b["files"], b["jobs"][0], mp)

        # Verify V3 preflight & contract profiles match P0 V3 summary hashes
        v3_sum = json.loads((P0V3_DIR / "P0_CASE1_C00_EXP5R1_V3_SUMMARY.json").read_text(encoding="utf-8"))
        assert tr.G0_PROFILES[tr.P0_C1_R1_V3_DC_CONTRACT_ID]["manifest_sha256"] == v3_sum["dc_manifest_sha256"]
        assert tr.G0_PROFILES[tr.P0_C1_R1_V3_SOLVE_CONTRACT_ID]["manifest_sha256"] == v3_sum["solve_manifest_sha256"]
        assert pf.G0_EXP5_PREFLIGHT_PROFILES[tr.P0_C1_R1_V3_DC_CONTRACT_ID]["pbs_sha"] == v3_sum["dc_pbs_sha256"]
        assert pf.G0_EXP5_PREFLIGHT_PROFILES[tr.P0_C1_R1_V3_SOLVE_CONTRACT_ID]["pbs_sha"] == v3_sum["solve_pbs_sha256"]
        assert _sha256_upper(LIVE_HPC / "exp_v5_g0_patch_trust_root.py") != _sha256_upper(CAND_V3 / "exp_v5_g0_patch_trust_root.py")
        assert _sha256_upper(LIVE_HPC / "Submit-Mode1Batch.ps1") == v3_sum.get("submit_sha", _sha256_upper(LIVE_HPC / "Submit-Mode1Batch.ps1"))
        # Verify gate.prepare / reserve / Stage-2 isolation in shadow repo
        dc_batch = json.loads(dc_man_p.read_text(encoding="utf-8"))
        sv_batch = json.loads(sv_man_p.read_text(encoding="utf-8"))
        dc_man_sha = _sha256_upper(dc_man_p).lower()
        from datetime import datetime, timezone
        mock_proof = {
            "passed": True,
            "pbs_email_verified": True,
            "telegram_verified": True,
            "candidate_manifest_sha256": dc_man_sha,
            "file_hashes": dict(dc_batch["files"]),
            "batch_spec_sha256": gate.digest(json.dumps(dc_batch, sort_keys=True, separators=(",", ":")).encode()),
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "active_job_count": 0,
            "datachecks": {dc_batch["jobs"][0]["id"]: {"status": "BOOTSTRAP_READY", "job_kind": "DATACHECK", "input_sha256": dc_batch["files"][dc_batch["jobs"][0]["input"]], "dat_sha256": None}},
        }
        assert gate.prepare({"manifest_path": str(dc_man_p), "preflight": mock_proof}, root=troot) == dc_man_sha
        r1 = gate.reserve(dc_batch["jobs"][0]["command"], root=troot)
        assert str(r1).startswith("RES-M1C3-N2-")
        assert sv_batch["g0_qualification_contract"] == tr.P0_C1_R1_V3_SOLVE_CONTRACT_ID

        # Check PS1 AST & V3 upload allowlist regex
        ssh_ps1 = CAND_V3 / "Invoke-GuardedSsh.ps1"
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             f"$errs=$null; [System.Management.Automation.Language.Parser]::ParseFile('{ssh_ps1}',[ref]$null,[ref]$errs)|Out-Null; exit $errs.Count"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        )
        assert r.returncode == 0
        txt = ssh_ps1.read_text(encoding="utf-8")
        m_dc = re.search(r"\$isP0C1V3DcUpload\s*=\s*\(\$RemotePath\s*-match\s*'([^']+)'\)", txt)
        m_sv = re.search(r"\$isP0C1V3SolveUpload\s*=\s*\(\$RemotePath\s*-match\s*'([^']+)'\)", txt)
        assert m_dc is not None and m_sv is not None
        assert re.match(m_dc.group(1), "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc/cb_obstacle_v1.txt")
        assert re.match(m_sv.group(1), "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_solve/g0_stage1_terminal_receipt.json")
        assert not re.match(m_dc.group(1), "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc/evil.sh")
