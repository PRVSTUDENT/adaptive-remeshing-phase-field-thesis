# -*- coding: utf-8 -*-
"""Offline unit tests verifying N3_EARLY_R1_DC_EXT preparation, prefix parity, and manifest admission."""

import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
HPC_DIR = REPO_ROOT / "scripts" / "hpc"
PKG312 = REPO_ROOT / "models" / "pandey_kumar_mode1" / "312_method_c_case3_n2_n3_hpc"
if str(HPC_DIR) not in sys.path:
    sys.path.insert(0, str(HPC_DIR))

import mode1_execution_gate as gate  # noqa: E402

SRC_INP = PKG312 / "n3_early_r1_dc_qual" / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp"
EXT_DIR = PKG312 / "n3_early_r1_dc_ext"
EXT_INP = EXT_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_EXT.inp"
EXT_UEL = EXT_DIR / "f42_mixed_uel_v3_r2_incr_u.for"
MANIFEST = EXT_DIR / "M1_MC_C3_N3_EARLY_R1_DC_EXT_AUTHORIZATION.json"
PREP_AUDIT = (
    REPO_ROOT
    / "results"
    / "validation"
    / "evidence_stage_n3_1427503_dc_qual_solve"
    / "n3_early_r1_dc_ext_preparation_audit.json"
)


def _sha256_upper(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def test_dc_ext_prefix_and_frozen_uel_parity():
    src_bytes = SRC_INP.read_bytes()
    ext_bytes = EXT_INP.read_bytes()
    assert _sha256_upper(SRC_INP) == "46C39C5F215718E598E6BDFE7D82A5117DC26BC4EF280FF433D350D9D5383504"
    assert _sha256_upper(EXT_UEL) == "244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696"
    assert ext_bytes[: len(src_bytes)] == src_bytes
    suffix = ext_bytes[len(src_bytes) :].decode("ascii")
    assert "*STEP, NAME=Step-3-Continue, NLGEOM=NO, INC=450, UNSYMM=YES" in suffix
    assert "0.02, 1.0, 1.0E-08, 0.04" in suffix
    assert "N_RP, 2, 2, 5.500000000000000e-03" in suffix


def test_dc_ext_manifest_admission_and_audit():
    batch, man_sha, _ = gate.validate_manifest(str(MANIFEST), root=REPO_ROOT)
    assert batch["adapter"] == "mode1-case3-methodc-incr-u-v1"
    assert batch["automatic_retry"] is False
    assert batch["max_submissions"] == 2
    assert batch["submission_authorized"] is False
    assert batch["jobs"][0]["job_kind"] == "DATACHECK_BOOTSTRAP"
    assert batch["jobs"][1]["job_kind"] == "SOLVE"
    assert batch["jobs"][1]["walltime_hours"] == 8
    audit = json.loads(PREP_AUDIT.read_text(encoding="utf-8"))
    assert audit["manifest_sha256"] == man_sha.upper()
    assert audit["prefix_bytes_exact_match"] is True
    assert audit["pbs_submissions_consumed"] == 0


def test_dc_ext_r1_fix_preserves_1427563_and_removes_duplicate_file_format():
    r1_dir = EXT_DIR / "r1"
    r1_inp = r1_dir / "PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1.inp"
    r1_man = r1_dir / "M1_MC_C3_N3_EARLY_R1_DC_EXT_R1_AUTHORIZATION.json"
    fail_dir = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427563_dc_ext_dc_fail"
    diag = json.loads((fail_dir / "dc_ext_1427563_failure_diagnosis.json").read_text(encoding="utf-8"))
    assert diag["pbs_job_id"] == "1427563.mmaster02"
    assert diag["pbs_metrics"]["exit_status"] == 1
    assert diag["root_cause"]["defect_type"] == "DUPLICATE_STEP_LEVEL_FILE_FORMAT_ASCII"

    src_bytes = SRC_INP.read_bytes()
    r1_bytes = r1_inp.read_bytes()
    assert r1_bytes[: len(src_bytes)] == src_bytes
    suffix = r1_bytes[len(src_bytes) :].decode("ascii")
    assert "*FILE FORMAT" not in suffix
    assert "*NODE FILE, FREQUENCY=1" in suffix
    assert "N_RP, 2, 2, 5.500000000000000e-03" in suffix

    full_r1_lines = r1_bytes.decode("ascii").splitlines()
    file_fmt = [ln for ln in full_r1_lines if ln.strip().upper().startswith("*FILE FORMAT")]
    assert len(file_fmt) == 1

    batch, man_sha, _ = gate.validate_manifest(str(r1_man), root=REPO_ROOT)
    assert batch["max_submissions"] == 2
    assert batch["automatic_retry"] is False
    assert batch["submission_authorized"] is False
    assert batch["jobs"][0]["id"] == "M1_MC_C3_N3_EARLY_R1_DC_EXT_R1_DC"
    assert batch["jobs"][1]["id"] == "M1_MC_C3_N3_EARLY_R1_DC_EXT_R1"
    r1_audit = json.loads((fail_dir / "n3_early_r1_dc_ext_r1_preparation_audit.json").read_text(encoding="utf-8"))
    assert r1_audit["manifest_sha256"] == man_sha.upper()
    assert r1_audit["lines_removed_vs_1427563_inp"] == 1
    whole_proof = json.loads((fail_dir / "r1_whole_file_single_deletion_proof.json").read_text(encoding="utf-8"))
    assert whole_proof["exact_single_substitution_match"] is True
    assert whole_proof["deleted_bytes"] == 20


def test_dc_ext_r1_datacheck_1427567_pass_and_trigger_compat():
    pass_dir = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427567_dc_ext_r1_dc_pass"
    receipt = json.loads((pass_dir / "N2_DATACHECK_RECEIPT.json").read_text(encoding="utf-8"))
    assert receipt["passed"] is True
    assert receipt["dc_rc"] == 0
    assert receipt["pbs_job_id"] == "1427567.mmaster02"
    assert receipt["inp_sha256"] == "49AF2689484329082A5E3569782D2814B3A89AA6A6BA73661DE39A864A6D7FBC"
    assert receipt["uel_sha256"] == "244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696"
    assert receipt["license_corroboration"]["corroborating_attribution_pass"] is True
    assert _sha256_upper(pass_dir / "PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1_DC_dat.txt") == receipt["dat_sha256"]
    assert _sha256_upper(pass_dir / "PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1_DC_msg.txt") == receipt["msg_sha256"]
    assert _sha256_upper(pass_dir / "PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1_DC_stdout.txt") == receipt["stdout_sha256"]
    assert _sha256_upper(pass_dir / "PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1_DC_exec_record.json") == receipt["exec_record_sha256"]

    compat_path = (
        REPO_ROOT
        / "results"
        / "validation"
        / "evidence_stage_n3_1427503_dc_qual_solve"
        / "n3_early_r1_dc_ext_r1_trigger_compatibility_audit.json"
    )
    compat = json.loads(compat_path.read_text(encoding="utf-8"))
    assert compat["frozen_trigger_spec_unchanged"] is True
    assert compat["pre_step3_prefix_bytes_identical"] is True
    assert compat["chronological_trigger_enforcement_protocol"]["online_stop_in_abaqus"] is False


def test_dc_ext_prospective_trigger_spec_frozen():
    spec_path = (
        REPO_ROOT
        / "results"
        / "validation"
        / "evidence_stage_n3_1427503_dc_qual_solve"
        / "n3_early_r1_dc_ext_f1852_trigger_spec.json"
    )
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    assert spec["frozen_before_solve_release"] is True
    assert spec["chronological_trigger_rule"]["trigger_logic"] == "TRIGGER_CYCLE4 = C1 OR C2 OR C3"
    assert spec["baseline_step2_terminal"]["source_job"] == "1427503.mmaster02 Step-2 Inc 11"
    assert spec["baseline_step2_terminal"]["marked_no_halo_count"] == 4
