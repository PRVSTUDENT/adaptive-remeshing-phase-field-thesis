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
