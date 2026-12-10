# -*- coding: utf-8 -*-
"""
Stage Option A (existing sanctioned two-job mode1-case3-methodc-incr-u-v1 pathway)
for Case 3 (1427382) displacement-controlled equivalence qualification under:
  models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n3_early_r1_dc_qual/
Copies already-approved PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp (46C39C5F...) and
frozen f42_mixed_uel_v3_r2_incr_u.for (244B5A2C...) identically, builds the 2-job
DATACHECK_BOOTSTRAP + SOLVE bundle with submission_authorized=false (0 PBS consumed),
and verifies local validate_manifest() admission pass.
"""

from __future__ import division, print_function

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import hashlib
import json
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PKG312_DIR = REPO_ROOT / "models" / "pandey_kumar_mode1" / "312_method_c_case3_n2_n3_hpc"
PKG312_SRC = PKG312_DIR / "src"
HPC_DIR = REPO_ROOT / "scripts" / "hpc"

for p in (str(REPO_ROOT), str(PKG312_SRC), str(HPC_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import hpc_controller as ctrl  # noqa: E402
import mode1_execution_gate as gate  # noqa: E402

SRC_INP = (
    REPO_ROOT
    / "results"
    / "validation"
    / "evidence_stage_n3_1427382_dc_qual_prep"
    / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp"
)
EXPECTED_INP_SHA256 = "46C39C5F215718E598E6BDFE7D82A5117DC26BC4EF280FF433D350D9D5383504"
UEL_SRC = PKG312_DIR / "n3_early_r1_adaptive" / "f42_mixed_uel_v3_r2_incr_u.for"
EXPECTED_UEL_SHA256 = "244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696"
PKG_DIR = PKG312_DIR / "n3_early_r1_dc_qual"
REMOTE_RUN_DIR = "/scratchtemp/pr21vyci/runs/mode1_312_case3_n3_early_r1_dc_qual"


def sha256_upper(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def main():
    assert sha256_upper(SRC_INP) == EXPECTED_INP_SHA256, "Approved DC_QUAL INP SHA-256 mismatch"
    assert sha256_upper(UEL_SRC) == EXPECTED_UEL_SHA256, "Frozen INCR_U UEL SHA-256 mismatch"

    PKG_DIR.mkdir(parents=True, exist_ok=True)
    dst_inp = PKG_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp"
    shutil.copy2(SRC_INP, dst_inp)
    assert sha256_upper(dst_inp) == EXPECTED_INP_SHA256, "Staged INP copy SHA-256 mismatch"

    hpc = ctrl.write_n2_hpc_bundle(
        str(PKG_DIR),
        remote_run_dir=REMOTE_RUN_DIR,
        dc_job_id="M1_MC_C3_N3_EARLY_R1_DC_QUAL_DC",
        solve_job_id="M1_MC_C3_N3_EARLY_R1_DC_QUAL",
        inp_name="PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp",
        uel_src_path=str(UEL_SRC),
        adapter="mode1-case3-methodc-incr-u-v1",
        hypothesis=(
            "Production equivalence qualification of isolated 3-line monotonic *STATIC displacement control "
            "(incremental RP2 = 0 -> +0.0005 mm; physical U2 = 0.045136140991636375 -> 0.045636140991636376 mm) "
            "using unchanged N3_EARLY_R1 Hold initial state and frozen INCR_U UEL f42_mixed_uel_v3_r2_incr_u.for, "
            "compared against Hold and all five verified offline damped monolithic equilibria."
        ),
        dc_job_stem="PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_DC",
        solve_job_stem="PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL",
        manifest_filename="M1_MC_C3_N3_EARLY_R1_DC_QUAL_AUTHORIZATION.json",
        historical_cumulative_pbs_submissions=133,
        solve_walltime_hours=4,
        acceptance_text=(
            "Option A sanctioned 2-job Case 3 qualification (1 CPU, 16 GB, automatic_retry=false, max 2 PBS): "
            "DC job completes with 0 errors and authenticated N2_DATACHECK_RECEIPT.json; dependent SOLVE reaches "
            "Step-2 t=1.0 (physical U2=0.045636140991636376 mm) with 0 LOP2 rejections, Hold parity <=0.1% RF2/E_tot, "
            "7-residual audit pass, no healing <-1e-7, endpoint |dRF2|<=0.5% vs 3.046039 kN, |dE_tot|<=0.5% vs "
            "0.08384576 kNmm, max|dd|<=0.02, |dtip|<=0.1026 mm, positive tip advance."
        ),
        dc_purpose="Case 3 N3_EARLY_R1_DC_QUAL Option-A DATACHECK_BOOTSTRAP (1 CPU, 16 GB, 1 h)",
        solve_purpose="Case 3 N3_EARLY_R1_DC_QUAL Hold + monotonic *STATIC RP2=+0.0005 mm SOLVE (1 CPU, 16 GB, 4 h)",
    )
    man = hpc["manifest"]
    man["batch_name"] = "M1_MC_C3_N3_EARLY_R1_DC_QUAL_BATCH"
    man["user_option_a_authorized"] = True
    man["submission_authorized"] = False
    man["datacheck_authorized"] = False
    man["solve_authorized"] = False
    man["candidate_gate_status"] = "PENDING_REVISED_2JOB_BRIDGE_AUTHORIZATION"

    manifest_path = Path(hpc["manifest_path"])
    manifest_path.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8", newline="\n")

    # Validate manifest strictly through unchanged mode1_execution_gate.py
    validated_batch, manifest_sha, files_map = gate.validate_manifest(manifest_path, root=REPO_ROOT)
    assert len(validated_batch["jobs"]) == 2
    assert validated_batch["jobs"][0]["job_kind"] == "DATACHECK_BOOTSTRAP"
    assert validated_batch["jobs"][1]["job_kind"] == "SOLVE"
    assert validated_batch["jobs"][1]["depends_on"] == [validated_batch["jobs"][0]["id"]]

    print("STAGE_OPT_A_OK")
    print("MANIFEST_PATH=", manifest_path.relative_to(REPO_ROOT).as_posix())
    print("MANIFEST_SHA256=", manifest_sha.upper())
    print("STAGED_INP_SHA256=", files_map["PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp"].upper())
    print("STAGED_UEL_SHA256=", files_map["f42_mixed_uel_v3_r2_incr_u.for"].upper())


if __name__ == "__main__":
    main()
