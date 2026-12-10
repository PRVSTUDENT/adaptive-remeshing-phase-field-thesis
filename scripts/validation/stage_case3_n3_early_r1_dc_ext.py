# -*- coding: utf-8 -*-
"""
Zero-PBS Stage Preparation for Case 3 Extended Monotonic *STATIC Continuation
(N3_EARLY_R1_DC_EXTENDED_CONTINUATION):
  - Takes byte-exact qualified prefix PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp (46C39C5F...)
    and appends monotonic Step-3-Continue (incremental RP2: 5.0e-4 -> 5.5e-3 mm,
    physical U2: 0.045636140991636376 -> 0.050636140991636376 mm, +0.005 mm,
    initial dt = 0.02 -> 0.0001 mm physical, max dt = 0.04 -> 0.0002 mm physical).
  - Preserves frozen INCR_U UEL (244B5A2C...) bitwise, UNSYMM=YES, *CONTROLS (8,12),
    PDAS constraints, history updates, and rollback checks.
  - Builds 2-job manifest M1_MC_C3_N3_EARLY_R1_DC_EXT_AUTHORIZATION.json
    (1 CPU, 16 GB, DC 1h + SOLVE 8h, 7200s watchdog, automatic_retry=false,
    cum 135 -> 137) with submission_authorized=false and runs validate_manifest().
"""

from __future__ import division, print_function

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import hashlib
import json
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

SRC_INP = PKG312_DIR / "n3_early_r1_dc_qual" / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp"
EXPECTED_SRC_INP_SHA256 = "46C39C5F215718E598E6BDFE7D82A5117DC26BC4EF280FF433D350D9D5383504"
UEL_SRC = PKG312_DIR / "src" / "f42_mixed_uel_v3_r2_incr_u.for"
EXPECTED_UEL_SHA256 = "244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696"

EXT_DIR = PKG312_DIR / "n3_early_r1_dc_ext"
EXT_INP_NAME = "PK_C3_N3_EARLY_R1_INCR_U_DC_EXT.inp"
REMOTE_RUN_DIR = "/scratchtemp/pr21vyci/runs/mode1_312_case3_n3_early_r1_dc_ext"
PREP_AUDIT_PATH = (
    REPO_ROOT
    / "results"
    / "validation"
    / "evidence_stage_n3_1427503_dc_qual_solve"
    / "n3_early_r1_dc_ext_preparation_audit.json"
)

STEP3_BLOCK = """*STEP, NAME=Step-3-Continue, NLGEOM=NO, INC=450, UNSYMM=YES
*STATIC
0.02, 1.0, 1.0E-08, 0.04
*CONTROLS, PARAMETERS=TIME INCREMENTATION
8, 12
*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT
1.0E-08, 1.0E-08
*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION
1.0E-08, 1.0E-08, , , 1.0E-08, 1.0E-08, 1.0E-08, 1.0E-08
*BOUNDARY
N_LOWER_HOLE, 1, 2, 0.0
N_UPPER_HOLE, 1, 1, 0.0
N_RP, 1, 1, 0.0
N_RP, 2, 2, 5.500000000000000e-03
*FILE FORMAT, ASCII
*NODE FILE, FREQUENCY=1
U, RF
*OUTPUT, FIELD, FREQUENCY=1
*NODE OUTPUT
U, UR, RF, RM
*ELEMENT OUTPUT, ELSET=umatelem
S, MISESERI, MISESAVG, EVOL, SDV
*NODE PRINT, FREQ=1, NSET=N_RP
U1, U2, RF1, RF2
*END STEP
"""


def sha256_upper(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def main():
    assert sha256_upper(SRC_INP) == EXPECTED_SRC_INP_SHA256, "Qualified 1427503 INP SHA-256 mismatch"
    assert sha256_upper(UEL_SRC) == EXPECTED_UEL_SHA256, "Frozen INCR_U UEL SHA-256 mismatch"

    EXT_DIR.mkdir(parents=True, exist_ok=True)
    src_bytes = SRC_INP.read_bytes()
    eol = b"\r\n" if src_bytes.endswith(b"\r\n") else b"\n"
    suffix_bytes = STEP3_BLOCK.replace("\r\n", "\n").replace("\n", eol.decode("ascii")).encode("ascii")
    if not src_bytes.endswith((b"\n", b"\r\n")):
        ext_bytes = src_bytes + eol + suffix_bytes
    else:
        ext_bytes = src_bytes + suffix_bytes

    dst_inp = EXT_DIR / EXT_INP_NAME
    dst_inp.write_bytes(ext_bytes)
    assert dst_inp.read_bytes()[: len(src_bytes)] == src_bytes, "Qualified Step-1/Step-2 prefix modified!"

    hpc = ctrl.write_n2_hpc_bundle(
        str(EXT_DIR),
        remote_run_dir=REMOTE_RUN_DIR,
        dc_job_id="M1_MC_C3_N3_EARLY_R1_DC_EXT_DC",
        solve_job_id="M1_MC_C3_N3_EARLY_R1_DC_EXT",
        inp_name=EXT_INP_NAME,
        uel_src_path=str(UEL_SRC),
        adapter="mode1-case3-methodc-incr-u-v1",
        hypothesis=(
            "Extended monotonic *STATIC production continuation on unchanged N3_EARLY_R1 mesh "
            "(appended Step-3-Continue: incremental RP2 = 0.0005 -> 0.0055 mm, physical U2 = "
            "0.045636140991636376 -> 0.050636140991636376 mm, initial physical dt = 0.0001 mm) "
            "using frozen INCR_U UEL 244B5A2C... after reproducing qualified 1427503 Hold+Step2 prefix, "
            "to advance fracture growth and detect the authentic chronological F1852 Cycle-4 remesh trigger."
        ),
        dc_job_stem="PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_DC",
        solve_job_stem="PK_C3_N3_EARLY_R1_INCR_U_DC_EXT",
        manifest_filename="M1_MC_C3_N3_EARLY_R1_DC_EXT_AUTHORIZATION.json",
        historical_cumulative_pbs_submissions=135,
        solve_walltime_hours=8,
        acceptance_text=(
            "2-job Case 3 extended continuation sequence (1 CPU, 16 GB, DC 1h + SOLVE 8h, 7200s watchdog, "
            "automatic_retry=false, cum 135 -> 137): DC completes Exit 0 with 0 errors and authenticated "
            "N2_DATACHECK_RECEIPT.json; dependent SOLVE reproduces 1427503 Hold and Step-2 Inc 11 terminal "
            "checkpoint (RF2=3.045975 kN, E_total=0.08384583 kNmm, tip=14.533787 mm within 0.1%/1e-10), "
            "completes Step-3-Continue with 0 Abaqus errors, 0 LOP2 rejections, 0 rollback leaks, "
            "free_mech<=1e-10 kN, mpc=0.0, stat<=1e-7 kNmm, phi<=1e-7, no healing <-1e-7, monotone GP H, "
            "and chronological F1852 evaluation at every accepted state. Resource note: unmodified "
            "mode1_execution_gate.py caps memory_gb<=16 GB for mode1-case3-methodc-incr-u-v1; 16 GB provides "
            ">18x headroom over measured 1427503 PBS peak memory (878,976 KB = 0.84 GB)."
        ),
        dc_purpose="Case 3 N3_EARLY_R1_DC_EXT DATACHECK_BOOTSTRAP (1 CPU, 16 GB, 1 h)",
        solve_purpose="Case 3 N3_EARLY_R1_DC_EXT Step-3 +0.005 mm monotonic *STATIC SOLVE (1 CPU, 16 GB, 8 h, 7200s watchdog)",
    )
    man = hpc["manifest"]
    man["batch_name"] = "M1_MC_C3_N3_EARLY_R1_DC_EXT_BATCH"
    man["submission_authorized"] = False
    man["datacheck_authorized"] = False
    man["solve_authorized"] = False
    man["candidate_gate_status"] = "PENDING_BRIDGE_ADMISSION_REVIEW"
    man["memory_reconciliation_note"] = (
        "Unmodified scripts/hpc/mode1_execution_gate.py enforces 1 <= memory_gb <= 16 for "
        "mode1-case3-methodc-incr-u-v1; 16 GB gives 18.6x headroom over measured 1427503 PBS RSS (0.84 GB)."
    )

    man_path = EXT_DIR / "M1_MC_C3_N3_EARLY_R1_DC_EXT_AUTHORIZATION.json"
    man_path.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")

    # Validate locally using unmodified gate.validate_manifest()
    _, man_sha_lower, file_hashes = gate.validate_manifest(str(man_path), root=REPO_ROOT)

    prep_audit = {
        "schema": "CASE3_N3_EARLY_R1_DC_EXT_PREP_V1",
        "prefix_source_inp": str(SRC_INP.relative_to(REPO_ROOT)).replace("\\", "/"),
        "prefix_source_inp_sha256": EXPECTED_SRC_INP_SHA256,
        "prefix_bytes_exact_match": True,
        "prefix_bytes_length": len(src_bytes),
        "extended_inp": str(dst_inp.relative_to(REPO_ROOT)).replace("\\", "/"),
        "extended_inp_sha256": sha256_upper(dst_inp),
        "uel_source": str(UEL_SRC.relative_to(REPO_ROOT)).replace("\\", "/"),
        "uel_sha256": EXPECTED_UEL_SHA256,
        "manifest_path": str(man_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "manifest_sha256": man_sha_lower.upper(),
        "step3_spec": {
            "name": "Step-3-Continue",
            "procedure": "STATIC",
            "nlgeom": "NO",
            "unsymm": "YES",
            "controls_time_inc": [8, 12],
            "controls_field": 1.0e-8,
            "start_rp2_incr_mm": 0.0005,
            "end_rp2_incr_mm": 0.0055,
            "delta_u2_mm": 0.005,
            "start_physical_u2_mm": 0.045636140991636376,
            "target_physical_u2_mm": 0.050636140991636376,
            "initial_dt_normalized": 0.02,
            "initial_physical_du2_mm": 0.0001,
            "min_dt_normalized": 1.0e-8,
            "max_dt_normalized": 0.04,
            "max_physical_du2_mm": 0.0002,
        },
        "file_hashes_lower": file_hashes,
        "gate_validate_manifest_pass": True,
        "pbs_submissions_consumed": 0,
    }
    PREP_AUDIT_PATH.write_text(json.dumps(prep_audit, indent=2) + "\n", encoding="utf-8")
    print("STAGE_DC_EXT_OK")
    print(json.dumps({
        "manifest_sha256": man_sha_lower.upper(),
        "extended_inp_sha256": prep_audit["extended_inp_sha256"],
        "uel_sha256": EXPECTED_UEL_SHA256,
        "prefix_bytes_exact_match": True,
    }, indent=2))


if __name__ == "__main__":
    main()
