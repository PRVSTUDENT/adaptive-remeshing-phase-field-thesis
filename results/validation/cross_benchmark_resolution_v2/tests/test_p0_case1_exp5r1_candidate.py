#!/usr/bin/env python3
"""End-to-end offline production-integration & readiness test suite for P0 Case 1 C00 EXP_V5_R1 V2 (P0-R01..R04)."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
V2_RES = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
P0V2_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v2"
CAND_V2_DIR = V2_RES / "controller_p0_case1_candidate_v2"
LIVE_HPC = REPO_ROOT / "scripts/hpc"


def _sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _load_shadow_gate_and_preflight(shadow_hpc: Path):
    if str(shadow_hpc) not in sys.path:
        sys.path.insert(0, str(shadow_hpc))
    tr = _load_mod("exp_v5_g0_patch_trust_root", shadow_hpc / "exp_v5_g0_patch_trust_root.py")
    gate = _load_mod("mode1_execution_gate_p0v2", shadow_hpc / "mode1_execution_gate.py")
    pf = _load_mod("preflight_p0v2", shadow_hpc / "preflight_package49_authorization.py")
    return tr, gate, pf


def _build_shadow_repo_v2(troot: Path):
    hpc_dir = troot / "scripts/hpc"
    shutil.copytree(LIVE_HPC, hpc_dir)
    # Overlay ONLY the 3 changed isolated V10R2 scripts/hpc/ files; live gate + Invoke-Mode1Execution.ps1 stay untouched
    shutil.copy2(CAND_V2_DIR / "exp_v5_g0_patch_trust_root.py", hpc_dir / "exp_v5_g0_patch_trust_root.py")
    shutil.copy2(CAND_V2_DIR / "preflight_package49_authorization.py", hpc_dir / "preflight_package49_authorization.py")
    shutil.copy2(CAND_V2_DIR / "Submit-Mode1Batch.ps1", hpc_dir / "Submit-Mode1Batch.ps1")

    tp0 = troot / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v2"
    shutil.copytree(P0V2_DIR, tp0)
    (troot / "project_coordination").mkdir(parents=True, exist_ok=True)
    return hpc_dir, tp0


def _run_genuine_p0_dc_producer(
    scratch_root: Path,
    dc_pkg_dir: Path,
    dc_man_sha_lower: str,
    pbs_job_id: str,
    ctrl_res_id: str,
) -> dict:
    """Execute ACTUAL n2_execution_guard.py run-watchdog + verify-datacheck for P0 Stage-1 DC."""
    run_rel = "scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_dc"
    run_dir_fs = scratch_root / run_rel
    att_id = f"pk_c1_c00_exp5r1_donor_v2_dc_{pbs_job_id}"
    att_dir = run_dir_fs / "attempts" / att_id
    att_dir.mkdir(parents=True, exist_ok=True)

    inp_name = "PK_C1_C00_EXP5R1_DONOR_V2.inp"
    uel_name = "f42_mixed_uel_committed_obstacle_exp_v5_r1.for"
    dc_job = "PK_C1_C00_EXP5R1_DONOR_V2_DC"
    solve_job = "PK_C1_C00_EXP5R1_DONOR_V2"
    shutil.copy2(dc_pkg_dir / inp_name, att_dir / inp_name)
    shutil.copy2(dc_pkg_dir / uel_name, att_dir / uel_name)
    inp_sha = _sha256_upper(att_dir / inp_name)
    uel_sha = _sha256_upper(att_dir / uel_name)

    binding_path = run_dir_fs / "M1_G0_DC_BINDING.json"
    binding_obj = {
        "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V2-DC-0001",
        "controller_reservation_id": ctrl_res_id,
        "manifest_sha256": dc_man_sha_lower.upper(),
        "job_id": dc_job,
        "dc_job": dc_job,
        "inp_sha256": inp_sha,
        "uel_sha256": uel_sha,
    }
    binding_path.write_text(json.dumps(binding_obj, indent=2), encoding="utf-8")

    # Mock Abaqus datacheck writing authentic heading + ANALYSIS DATACHECK COMPLETE + .msg
    mock_solver = att_dir / "mock_abaqus_dc.py"
    mock_solver.write_text(
        "from pathlib import Path\n"
        f"Path({str(att_dir / (dc_job + '.dat'))!r}).write_text(\n"
        "'Abaqus 2023\\n'\n"
        "'   EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V2\\n'\n"
        "'   TOTAL NUMBER OF VARIABLES IN THE MODEL 8965\\n'\n"
        "'   ANALYSIS DATACHECK COMPLETE\\n', encoding='utf-8')\n"
        f"Path({str(att_dir / (dc_job + '.msg'))!r}).write_text(\n"
        "'Abaqus 2023\\nFor use by TU Bergakademie Freiberg\\n', encoding='utf-8')\n"
        "print('Checked out license from Flexnet server license.tu-freiberg.de.')\n"
        "print('Abaqus JOB PK_C1_C00_EXP5R1_DONOR_V2_DC COMPLETED')\n",
        encoding="utf-8",
    )

    guard_py = dc_pkg_dir / "n2_execution_guard.py"
    stdout_log = att_dir / f"{dc_job}_stdout.log"
    sta_p = att_dir / f"{dc_job}.sta"
    ex_p = att_dir / f"{dc_job}_exec_record.json"
    dg_p = att_dir / "G0_EXP5_DATACHECK_RECEIPT.json"

    r_wd = subprocess.run(
        [
            sys.executable, str(guard_py), "run-watchdog",
            "--work-dir", str(att_dir),
            "--stdout-log", str(stdout_log),
            "--sta-path", str(sta_p),
            "--inactivity-s", "60",
            "--wall-s", "120",
            "--no-sta-watchdog",
            "--exec-record", str(ex_p),
            "--attempt-id", att_id,
            "--reservation-id", "RES-M1P0-C1-C00-EXP5R1-V2-DC-0001",
            "--", sys.executable, str(mock_solver),
        ],
        cwd=str(att_dir), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
    )
    assert r_wd.returncode == 0
    shutil.copy2(att_dir / f"{dc_job}.dat", run_dir_fs / f"{dc_job}.dat")

    r_vd = subprocess.run(
        [
            sys.executable, str(guard_py), "verify-datacheck",
            "--attempt-id", att_id,
            "--reservation-id", "RES-M1P0-C1-C00-EXP5R1-V2-DC-0001",
            "--attempt-dir", str(att_dir),
            "--dc-job", dc_job,
            "--dc-dat", str(att_dir / f"{dc_job}.dat"),
            "--dc-msg", str(att_dir / f"{dc_job}.msg"),
            "--dc-stdout", str(stdout_log),
            "--attempt-inp", str(att_dir / inp_name),
            "--attempt-uel", str(att_dir / uel_name),
            "--manifest-sha256", dc_man_sha_lower.upper(),
            "--exec-record", str(ex_p),
            "--expected-inp-sha256", inp_sha,
            "--expected-uel-sha256", uel_sha,
            "--pbs-job-id", pbs_job_id,
            "--binding-json", str(binding_path),
            "--receipt-out", str(dg_p),
        ],
        cwd=str(att_dir), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
    )
    assert r_vd.returncode == 0

    sched_p = att_dir / f"qstat_{pbs_job_id}.json"
    sched_p.write_text(
        json.dumps({
            "Job_Id": pbs_job_id,
            "Job_Name": dc_job,
            "job_state": "F",
            "Exit_status": 0,
            "Output_Path": f"/{run_rel}/submit_{dc_job}.log",
        }),
        encoding="utf-8",
    )
    notif_p = att_dir / f"submit_{dc_job}.log"
    notif_p.write_text(f"PBS_JOBID={pbs_job_id}\n{dc_job}_FINISHED\n", encoding="utf-8")

    return {
        "attempt_id": att_id,
        "dat_path": att_dir / f"{dc_job}.dat",
        "dat_sha256": _sha256_upper(att_dir / f"{dc_job}.dat"),
        "sched_path": sched_p,
        "exec_record_path": ex_p,
        "dc_guard_receipt_path": dg_p,
        "notification_path": notif_p,
    }


def test_p0_v2_deck_and_checkpoint_contract_hygiene():
    inp_dc = P0V2_DIR / "dc/PK_C1_C00_EXP5R1_DONOR_V2.inp"
    inp_sv = P0V2_DIR / "solve/PK_C1_C00_EXP5R1_DONOR_V2.inp"
    assert inp_dc.read_bytes() == inp_sv.read_bytes()
    txt = inp_dc.read_text(encoding="utf-8")
    assert "UR3" not in txt and "U, UR" not in txt and "N_RP, 1, 1" not in txt
    assert "*AMPLITUDE, NAME=RAMP_HOLD_C1_DONOR" in txt
    assert "*BOUNDARY, AMPLITUDE=RAMP_HOLD_C1_DONOR\nN_RP, 2, 2, 0.008850" in txt
    assert "*NSET, NSET=N_PHYS, GENERATE\n1, 2988, 1" in txt
    assert txt.count("*NODE PRINT, FREQ=5, NSET=N_PHYS\nU1, U2, U3") == 2
    assert txt.count("*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2") == 2
    assert txt.count("*OUTPUT, FIELD, FREQUENCY=1") == 2
    ckpt = json.loads((V2_RES / "P0_CASE1_DONOR_CHECKPOINT_ACCEPTANCE_CONTRACT.json").read_text(encoding="utf-8"))
    assert ckpt["selected_donor_checkpoint"]["step"] == 1
    assert ckpt["selected_donor_checkpoint"]["prescribed_u2_mm"] == 0.00885
    assert "G_CKPT_01_newly_committed_mechanical_equilibrium" in ckpt["mandatory_transfer_admission_gates"]


def test_live_controller_rejects_non_executable_p0_v2_draft():
    live_tr = _load_mod("live_tr_p0v2_check", LIVE_HPC / "exp_v5_g0_patch_trust_root.py")
    dc_m = P0V2_DIR / "dc/M1_P0_C1_C00_EXP5R1_DONOR_V2_DC_MANIFEST.json"
    batch = json.loads(dc_m.read_text(encoding="utf-8"))
    with pytest.raises(ValueError, match="Unknown or missing EXP_V5 G0 contract"):
        live_tr.validate_g0_manifest(batch, batch["files"], batch["jobs"][0], dc_m)


def test_p0_r01_full_positive_and_negative_production_integration_end_to_end():
    """P0-R01: Full positive & negative production integration exercising ACTUAL preflight check(payload),
    ACTUAL mode1_execution_gate.prepare/reserve/record_g0_stage1_outcome, ACTUAL Submit-Mode1Batch.ps1,
    ACTUAL n2_execution_guard.py run-watchdog + verify-datacheck, Stage-2 receipt staging after deleting
    Windows harvest copy, duplicate-submission rejection, and foreign G0-R1 receipt rejection!
    """
    with tempfile.TemporaryDirectory() as td:
        troot = Path(td)
        hpc_dir, tp0 = _build_shadow_repo_v2(troot)
        tr, gate, pf = _load_shadow_gate_and_preflight(hpc_dir)

        tdc_man = tp0 / "dc/M1_P0_C1_C00_EXP5R1_DONOR_V2_DC_MANIFEST.json"
        tsv_man = tp0 / "solve/M1_P0_C1_C00_EXP5R1_DONOR_V2_MANIFEST.json"
        dc_batch = json.loads(tdc_man.read_text(encoding="utf-8"))
        sv_batch = json.loads(tsv_man.read_text(encoding="utf-8"))
        dc_man_sha = hashlib.sha256(tdc_man.read_bytes()).hexdigest().lower()
        sv_man_sha = hashlib.sha256(tsv_man.read_bytes()).hexdigest().lower()

        scratch_root = troot / "linux_fs"
        dc_run_fs = scratch_root / "scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_dc"
        sv_run_fs = scratch_root / "scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_solve"
        dc_run_fs.mkdir(parents=True, exist_ok=True)
        sv_run_fs.mkdir(parents=True, exist_ok=True)
        for src_dir, dst_dir in ((tp0 / "dc", dc_run_fs), (tp0 / "solve", sv_run_fs)):
            for item in src_dir.iterdir():
                if item.is_file():
                    shutil.copy2(item, dst_dir / item.name)

        fake_home = troot / "fake_home"
        cfg_file = fake_home / ".config/adaptive-remeshing/notifications.env"
        cfg_file.parent.mkdir(parents=True, exist_ok=True)
        cfg_file.write_text("TELEGRAM_BOT_TOKEN=mock\nTELEGRAM_CHAT_ID=mock\n", encoding="utf-8")

        ag_dir = troot / ".agents/scripts"
        ag_dir.mkdir(parents=True, exist_ok=True)
        ssh_log = troot / "mock_ssh.log"
        (troot / ".agents/qsub-safety-gate.ps1").write_text('Write-Output \'{"decision":"allow","reason":"mock"}\'\n', encoding="utf-8")
        (ag_dir / "Invoke-GuardedSsh.ps1").write_text(
            "param([string]$RemoteCommand='',[string]$UploadFile='',[string]$RemotePath='')\n"
            "if($UploadFile){\n"
            f"  Add-Content -LiteralPath '{ssh_log}' -Value ('UPLOAD ' + $UploadFile + ' -> ' + $RemotePath)\n"
            "  'GUARDED_UPLOAD_COMPLETE'\n"
            "} else {\n"
            f"  Add-Content -LiteralPath '{ssh_log}' -Value $RemoteCommand\n"
            "  if($RemoteCommand -match '^qsub '){\n"
            "    if($RemoteCommand -match 'DC'){'1499911.mmaster02'}else{'1499912.mmaster02'}\n"
            "  } else { 'OK' }\n"
            "}\n",
            encoding="utf-8",
        )

        class _FakeProc:
            def __init__(self, rc=0, out=""):
                self.returncode = rc
                self.stdout = out
                self.stderr = ""

        real_sub_run = subprocess.run
        real_sub_call = subprocess.call

        def _mock_sub_run(cmd, *args, **kwargs):
            if isinstance(cmd, (list, tuple)) and cmd and cmd[0] == "qstat":
                if len(cmd) >= 2 and cmd[1] == "-Qf":
                    return _FakeProc(0, "Queue: entry_imfdfkmq\nqueue_type = Route\nroute_destinations = normal_imfdfkmq\nenabled = True\nstarted = True\n")
                return _FakeProc(0, "Job Id: 1429182.mmaster02\n    job_state = R\n")
            return real_sub_run(cmd, *args, **kwargs)

        def _mock_sub_call(cmd, *args, **kwargs):
            if isinstance(cmd, (list, tuple)) and len(cmd) >= 2 and cmd[0] == "bash" and cmd[1] == "-n":
                return 0
            return real_sub_call(cmd, *args, **kwargs)

        def _mock_run_shell(body, expected_status=0):
            m = re.search(r"export CAPTURE=([^\n]+)", body)
            if m:
                cap_p = Path(m.group(1).strip())
                if "notify_submitted PREFLIGHT_TEST" in body:
                    cap_p.write_text(
                        "[PREFLIGHT_TEST - SUBMITTED]\n[PREFLIGHT_TEST - STARTED]\n"
                        "[PREFLIGHT_TEST - COMPLETED]\n[PREFLIGHT_TEST - COMPLETED]\n"
                        "[PREFLIGHT_TEST - FAILED]\n[PREFLIGHT_TEST - TERMINATED]\n",
                        encoding="utf-8",
                    )
                elif expected_status == 0:
                    cap_p.write_text("[PREFLIGHT_TEST - COMPLETED]\n", encoding="utf-8")
                elif expected_status == 1:
                    cap_p.write_text("[PREFLIGHT_TEST - FAILED]\n", encoding="utf-8")
                elif expected_status == 143:
                    cap_p.write_text("[PREFLIGHT_TEST - TERMINATED]\n", encoding="utf-8")
                return ""
            return " /opt/intel/ifort"

        orig = (pf._remote_fs_path, pf._stat_mode, pf.subprocess.run, pf.subprocess.call, pf.run_shell, pf.shutil.which, pf.Path.home)
        try:
            pf._remote_fs_path = lambda p: scratch_root / p.lstrip("/")
            pf._stat_mode = lambda p: 0o600
            pf.subprocess.run = _mock_sub_run
            pf.subprocess.call = _mock_sub_call
            pf.run_shell = _mock_run_shell
            pf.shutil.which = lambda name: "/usr/sbin/sendmail" if name == "sendmail" else None
            pf.Path.home = classmethod(lambda cls: fake_home)

            def _payload(man_obj, man_name, man_sha):
                return {
                    "files": man_obj["files"],
                    "manifest_filename": man_name,
                    "manifest_sha256": man_sha,
                    "command_sha256": man_obj["jobs"][0]["command_sha256"],
                    "submission_queue": "entry_imfdfkmq",
                    "batch": copy.deepcopy(man_obj),
                }

            # 1. ACTUAL Stage-1 DC preflight check(payload)
            dc_proof = pf.check(_payload(dc_batch, tdc_man.name, dc_man_sha))
            assert dc_proof["passed"] is True
            assert dc_proof["datacheck_verified"] == "BOOTSTRAP_READY"
            assert dc_proof["datachecks"]["PK_C1_C00_EXP5R1_DONOR_V2_DC"]["status"] == "BOOTSTRAP_READY"

            # 2. ACTUAL gate.prepare -> gate.reserve -> Submit-Mode1Batch.ps1 for Stage-1 DC
            assert gate.prepare({"manifest_path": str(tdc_man), "preflight": dc_proof}, root=troot) == dc_man_sha
            r1 = gate.reserve(dc_batch["jobs"][0]["command"], root=troot)
            assert str(r1).startswith("RES-M1C3-N2-")
            ps_dc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                 str(hpc_dir / "Submit-Mode1Batch.ps1"), "-ManifestPath", str(tdc_man), "-Job", "PK_C1_C00_EXP5R1_DONOR_V2_DC"],
                cwd=str(troot), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
            )
            assert ps_dc.returncode == 0, f"Stage-1 Submit failed: {ps_dc.stdout}\n{ps_dc.stderr}"
            assert "1499911.mmaster02" in ps_dc.stdout
            assert "M1_G0_DC_BINDING.json" in ssh_log.read_text(encoding="utf-8")

            # Duplicate Stage-1 reservation MUST fail closed
            with pytest.raises(Exception):
                gate.reserve(dc_batch["jobs"][0]["command"], root=troot)

            # 3. ACTUAL n2_execution_guard.py producer (run-watchdog + verify-datacheck)
            prod = _run_genuine_p0_dc_producer(scratch_root, tp0 / "dc", dc_man_sha, "1499911.mmaster02", r1)

            # Copy DAT to a separate local harvest path and then delete it after recording to prove cross-platform POSIX rehash!
            win_harvest_dat = troot / "win_harvest" / "PK_C1_C00_EXP5R1_DONOR_V2_DC.dat"
            win_harvest_dat.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(prod["dat_path"], win_harvest_dat)

            # 4. Negative check: Stage-2 preflight with foreign G0 R1 1429275 receipt MUST FAIL CLOSED
            g0_foreign = REPO_ROOT / "project_coordination/g0_stage1_terminal_receipt.json"
            shutil.copy2(g0_foreign, sv_run_fs / "g0_stage1_terminal_receipt.json")
            with pytest.raises(Exception):
                pf.check(_payload(sv_batch, tsv_man.name, sv_man_sha))
            (sv_run_fs / "g0_stage1_terminal_receipt.json").unlink()

            # 5. ACTUAL record_g0_stage1_outcome -> authentic V3 receipt
            rcpt_out = troot / "project_coordination/p0_c1_v2_stage1_terminal_receipt.json"
            rec = gate.record_g0_stage1_outcome(
                tdc_man, pbs_job_id="1499911.mmaster02", exit_status=0,
                dat_path=win_harvest_dat,
                scheduler_terminal_path=prod["sched_path"],
                exec_record_path=prod["exec_record_path"],
                notification_evidence_path=prod["notification_path"],
                dc_guard_receipt_path=prod["dc_guard_receipt_path"],
                receipt_out_path=rcpt_out,
                root=troot,
            )
            assert rec["schema"] == "G0_EXP5_STAGE1_TERMINAL_RECEIPT_V3"
            assert rec["dat_sha256"] == prod["dat_sha256"]
            # Replay / overwrite MUST fail
            with pytest.raises(Exception):
                gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id="1499911.mmaster02", exit_status=0,
                    dat_path=win_harvest_dat,
                    scheduler_terminal_path=prod["sched_path"],
                    exec_record_path=prod["exec_record_path"],
                    notification_evidence_path=prod["notification_path"],
                    dc_guard_receipt_path=prod["dc_guard_receipt_path"],
                    root=troot,
                )

            # Delete Windows harvest copy & stage unchanged V3 receipt to Stage-2 remote dir
            win_harvest_dat.unlink()
            shutil.copy2(rcpt_out, sv_run_fs / "g0_stage1_terminal_receipt.json")

            # 6. ACTUAL Stage-2 SOLVE preflight check(payload)
            sv_proof = pf.check(_payload(sv_batch, tsv_man.name, sv_man_sha))
            assert sv_proof["passed"] is True
            assert sv_proof["datacheck_verified"] == "PASS"
            assert sv_proof["datachecks"]["PK_C1_C00_EXP5R1_DONOR_V2"]["status"] == "PASS"
            assert sv_proof["datachecks"]["PK_C1_C00_EXP5R1_DONOR_V2"]["receipt_sha256"] == rec["receipt_sha256"]

            # 7. ACTUAL gate.prepare -> gate.reserve -> Submit-Mode1Batch.ps1 for Stage-2 SOLVE
            assert gate.prepare({"manifest_path": str(tsv_man), "preflight": sv_proof}, root=troot) == sv_man_sha
            r2 = gate.reserve(sv_batch["jobs"][0]["command"], root=troot)
            assert str(r2).startswith("RES-M1C3-N2-")
            ps_sv = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                 str(hpc_dir / "Submit-Mode1Batch.ps1"), "-ManifestPath", str(tsv_man), "-Job", "PK_C1_C00_EXP5R1_DONOR_V2"],
                cwd=str(troot), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
            )
            assert ps_sv.returncode == 0, f"Stage-2 Submit failed: {ps_sv.stdout}\n{ps_sv.stderr}"
            assert "1499912.mmaster02" in ps_sv.stdout

            # 8. Duplicate Stage-2 reservation MUST fail closed
            with pytest.raises(Exception):
                gate.reserve(sv_batch["jobs"][0]["command"], root=troot)

            # 9. Foreign G0 R1 receipt in ledger MUST also fail assert_g0_dependency_ready
            g0_rcpt_obj = json.loads(g0_foreign.read_text(encoding="utf-8"))
            with pytest.raises(ValueError, match="contract_id mismatch"):
                tr.assert_g0_dependency_ready(sv_batch, {"g0_exp5_reservations": {}, "g0_exp5_stage1_dc": {"PK_C1_C00_EXP5R1_DONOR_V2_DC": g0_rcpt_obj}})

            # Verify 75 KB cb_obstacle_v1.txt routed via -UploadFile (avoiding Windows 32KB cmdline overflow)
            ssh_log_txt = ssh_log.read_text(encoding="utf-8")
            assert "UPLOAD " in ssh_log_txt and "/mode1_c1_c00_exp5r1_donor_v2_dc/cb_obstacle_v1.txt" in ssh_log_txt
            assert "/mode1_c1_c00_exp5r1_donor_v2_solve/cb_obstacle_v1.txt" in ssh_log_txt

            # Emit machine-readable P0-R01 integration proof artifact
            proof_out = V2_RES / "P0_R01_PRODUCTION_INTEGRATION_PROOF.json"
            proof_out.write_text(json.dumps({
                "schema": "P0_R01_PRODUCTION_INTEGRATION_PROOF_V1",
                "candidate_version": "V10R2",
                "large_obstacle_upload_fallback_verified": True,
                "stage1_preflight_passed": dc_proof["passed"],
                "stage1_datacheck_status": dc_proof["datachecks"]["PK_C1_C00_EXP5R1_DONOR_V2_DC"]["status"],
                "stage1_controller_reservation": r1,
                "stage1_mock_pbs_id": "1499911.mmaster02",
                "stage1_duplicate_reservation_rejected": True,
                "genuine_n2_guard_receipt_schema": "PKG312_R2_N2_DATACHECK_RECEIPT_V1",
                "stage1_v3_receipt_schema": rec["schema"],
                "stage1_v3_receipt_digest": rec["receipt_sha256"],
                "stage1_replay_rejected": True,
                "foreign_g0_r1_receipt_rejected_by_preflight_and_gate": True,
                "windows_harvest_deleted_before_stage2_preflight": True,
                "stage2_preflight_passed": sv_proof["passed"],
                "stage2_datacheck_status": sv_proof["datachecks"]["PK_C1_C00_EXP5R1_DONOR_V2"]["status"],
                "stage2_controller_reservation": r2,
                "stage2_mock_pbs_id": "1499912.mmaster02",
                "stage2_duplicate_reservation_rejected": True,
            }, indent=2) + "\n", encoding="utf-8")
        finally:
            (pf._remote_fs_path, pf._stat_mode, pf.subprocess.run, pf.subprocess.call, pf.run_shell, pf.shutil.which, pf.Path.home) = orig


def test_isolated_v10r2_guarded_ssh_ast_and_allowlist():
    for ps1 in (CAND_V2_DIR / "Invoke-GuardedSsh.ps1", CAND_V2_DIR / "Submit-Mode1Batch.ps1", LIVE_HPC / "Invoke-Mode1Execution.ps1"):
        r = subprocess.run(
            [
                "powershell", "-NoProfile", "-Command",
                f"$errs=$null; [System.Management.Automation.Language.Parser]::ParseFile('{ps1}',[ref]$null,[ref]$errs)|Out-Null; exit $errs.Count",
            ],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        )
        assert r.returncode == 0, f"PS1 AST errors in {ps1.name}: {r.stderr}"
    ssh_ps1 = CAND_V2_DIR / "Invoke-GuardedSsh.ps1"
    txt = ssh_ps1.read_text(encoding="utf-8")

    # Positive & negative regex test directly against the extracted $isP0C1V2DcUpload / $isP0C1V2SolveUpload patterns
    m_dc = re.search(r"\$isP0C1V2DcUpload\s*=\s*\(\$RemotePath\s*-match\s*'([^']+)'\)", txt)
    m_sv = re.search(r"\$isP0C1V2SolveUpload\s*=\s*\(\$RemotePath\s*-match\s*'([^']+)'\)", txt)
    assert m_dc is not None and m_sv is not None, "P0 V2 upload allowlist regexes missing from Invoke-GuardedSsh.ps1"
    pat_dc = re.compile(m_dc.group(1))
    pat_sv = re.compile(m_sv.group(1))
    for fname in (
        "preflight_package49_authorization.py",
        "PK_C1_C00_EXP5R1_DONOR_V2.inp",
        "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
        "n2_execution_guard.py",
        "job_notifications.sh",
        "submit_PK_C1_C00_EXP5R1_DONOR_V2_DC.pbs",
        "M1_P0_C1_C00_EXP5R1_DONOR_V2_DC_MANIFEST.json",
        "cb_obstacle_v1.txt",
        "cb_obstacle_v1.sha256",
    ):
        assert pat_dc.match(f"/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_dc/{fname}"), f"DC regex rejected {fname}"
    for fname in (
        "preflight_package49_authorization.py",
        "g0_stage1_terminal_receipt.json",
        "PK_C1_C00_EXP5R1_DONOR_V2.inp",
        "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
        "n2_execution_guard.py",
        "job_notifications.sh",
        "submit_PK_C1_C00_EXP5R1_DONOR_V2.pbs",
        "M1_P0_C1_C00_EXP5R1_DONOR_V2_MANIFEST.json",
        "cb_obstacle_v1.txt",
        "cb_obstacle_v1.sha256",
    ):
        assert pat_sv.match(f"/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_solve/{fname}"), f"SOLVE regex rejected {fname}"
    # Negative checks
    assert not pat_dc.match("/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_dc/evil.sh")
    assert not pat_dc.match("/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_dc/g0_stage1_terminal_receipt.json")
    assert not pat_sv.match("/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_solve/submit_PK_C1_C00_EXP5R1_DONOR_V2_DC.pbs")
    assert not pat_dc.match("/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_dc/PK_C1_C00_EXP5R1_DONOR.inp")


def test_p0_r04_topology_and_hash_proof_present_and_passing():
    proof = json.loads((V2_RES / "P0_R04_TOPOLOGY_AND_HASH_PROOF.json").read_text(encoding="utf-8"))
    assert proof["all_checks_passed"] is True
    assert proof["geometry_and_topology_verification"]["max_coordinate_difference_mm"] == 0.0
    slit = proof["geometry_and_topology_verification"]["slit_duplication_and_isolation_audit"]
    assert slit["open_slit_topology_verified"] is True
    assert slit["coincident_slit_flank_node_pairs_count"] == 25
    assert slit["elements_spanning_across_slit_count"] == 0
    assert slit["welded_slit_nodes_count"] == 0


def test_v10r2_preserves_g0_r1_manifest_validation_and_small_contract_path():
    tr = _load_mod("v10r2_tr_compat", CAND_V2_DIR / "exp_v5_g0_patch_trust_root.py")
    g0r1_dc = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_hanging_patch_q1/dc/M1_EXP5R1_PATCH_EQ_Q1_DC_MANIFEST.json"
    g0r1_sv = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_hanging_patch_q1/solve/M1_EXP5R1_PATCH_EQ_Q1_MANIFEST.json"
    for mp in (g0r1_dc, g0r1_sv):
        b = json.loads(mp.read_text(encoding="utf-8"))
        tr.validate_g0_manifest(b, b["files"], b["jobs"][0], mp)
    # Confirm G0 R1 cb_obstacle_v1.txt is <= 8192 bytes (keeps original atomic base64 path) while P0 V2 is > 8192 bytes (uses -UploadFile)
    assert (g0r1_dc.parent / "cb_obstacle_v1.txt").stat().st_size <= 8192
    assert (P0V2_DIR / "dc/cb_obstacle_v1.txt").stat().st_size > 8192
    # Confirm live controller files remain completely unmodified relative to V10R2 before_* hashes
    csum = json.loads((CAND_V2_DIR / "CANDIDATE_SUMMARY.json").read_text(encoding="utf-8"))
    for cf in csum["changed_files"]:
        before_key = [k for k in cf if k.startswith("before_live_")][0]
        assert _sha256_upper(REPO_ROOT / cf["target"]) == cf[before_key], f"Live {cf['target']} unexpectedly modified"
    for rel, exp_sha in csum["unchanged_live_files"].items():
        assert _sha256_upper(REPO_ROOT / rel) == exp_sha, f"Unchanged live {rel} unexpectedly modified"
