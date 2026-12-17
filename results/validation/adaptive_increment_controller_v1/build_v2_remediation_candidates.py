#!/usr/bin/env python3
"""Build isolated V2 remediation packages (P1 C2 V2, P2 C4 V2, G0 Restart V2, P0 C1 V5)
and an isolated 3-file Stage-1 DATACHECK controller candidate (0 live edits).

Offline only until independent bridge APPROVE:
- Registers only the 4 Stage-1 _DC contracts in the controller candidate.
- Builds and hash-binds all 4 offline Stage-2 SOLVE packages for the DC-then-SOLVE chain plan.
"""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import py_compile
import shutil
import subprocess
import sys
from typing import Any, Dict, List

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
CAND_DIR = THIS_DIR / "controller_v2_remediation_stage1_candidate"

LIVE_TRUST = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
LIVE_PREFLIGHT = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"
LIVE_GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"

# Import shared helpers from build_entryq_reroute_candidate.py (avoid duplicating PBS/contract logic)
_REROUTE_SPEC = importlib.util.spec_from_file_location(
    "build_entryq_reroute_candidate", THIS_DIR / "build_entryq_reroute_candidate.py"
)
_REROUTE = importlib.util.module_from_spec(_REROUTE_SPEC)
assert _REROUTE_SPEC.loader is not None
_REROUTE_SPEC.loader.exec_module(_REROUTE)

sha256_lower = _REROUTE.sha256_lower
sha256_upper = _REROUTE.sha256_upper
write_lf = _REROUTE.write_lf
write_contract_pair = _REROUTE.write_contract_pair
build_auth_txt = _REROUTE.build_auth_txt
build_exec_mode_txt = _REROUTE.build_exec_mode_txt
build_pbs = _REROUTE.build_pbs
replace_exact = _REROUTE.replace_exact
EXP_V5_R1_UEL = _REROUTE.EXP_V5_R1_UEL
EXP_V5_R1_UEL_SHA = _REROUTE.EXP_V5_R1_UEL_SHA
EXP_V5_R1_ANCHOR_SHA = _REROUTE.EXP_V5_R1_ANCHOR_SHA


def transform_c2_or_c4_v2_deck(src_text: str, old_label: str, new_label: str) -> str:
    txt = replace_exact(
        src_text,
        f"** Job Label: {old_label}\n",
        f"** Job Label: {new_label}\n",
        f"{new_label} comment label",
    )
    txt = replace_exact(
        txt,
        f"EXP_V5_R1 Method C {old_label}\n",
        f"EXP_V5_R1 Method C {new_label}\n",
        f"{new_label} heading",
    )
    old_step2 = (
        "*STEP, NAME=Step-2, NLGEOM=NO, INC=5000\n"
        "*STATIC, RIKS\n"
        "0.002, 1.0, 1.0e-14, 0.02, 1.0\n"
    )
    new_step2 = (
        "*STEP, NAME=Step-2, NLGEOM=NO, INC=5000\n"
        "*STATIC\n"
        "0.002, 1.0, 1.0e-10, 0.005\n"
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION\n"
        "20, 20, 25, 35, 30, 4, 50, 10\n"
        "*CONTROLS, PARAMETERS=LINE SEARCH\n"
        "4\n"
    )
    return replace_exact(txt, old_step2, new_step2, f"{new_label} monotonic Step-2")


def transform_g0_restart_v2_deck(src_text: str) -> str:
    txt = replace_exact(
        src_text,
        "EXP_V5_R1 Restart Continuation PK_EXP5R1_PATCH_RESTART_V1 from STEP=1, INC=1\n",
        "EXP_V5_R1 Restart Continuation PK_EXP5R1_PATCH_RESTART_V2 from STEP=1, INC=1\n",
        "G0 Restart V2 heading",
    )
    return replace_exact(
        txt,
        "*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, MISESAVG, EVOL, SDV\n",
        "*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESAVG, EVOL, SDV\n",
        "G0 Restart V2 remove MISESERI",
    )


def transform_c1_v5_deck(src_text: str) -> str:
    txt = replace_exact(
        src_text,
        "** Job Label: PK_C1_C00_EXP5R1_DONOR_V3\n",
        "** Job Label: PK_C1_C00_EXP5R1_DONOR_V5\n",
        "C1 V5 label",
    )
    txt = replace_exact(
        txt,
        "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3\n",
        "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V5\n",
        "C1 V5 heading",
    )
    txt = replace_exact(
        txt,
        "*STEP, NAME=Step-1, NLGEOM=NO, INC=2000\n*STATIC\n0.002, 1.0, 1.0e-9, 0.002\n",
        "*STEP, NAME=Step-1, NLGEOM=NO, INC=4000\n*STATIC\n0.002, 1.0, 1.0e-11, 0.002\n"
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION\n20, 20, 25, 35, 30, 4, 50, 10\n"
        "*CONTROLS, PARAMETERS=LINE SEARCH\n4\n",
        "C1 V5 Step-1 controls",
    )
    txt = replace_exact(
        txt,
        "*STEP, NAME=Step-2, NLGEOM=NO, INC=5000\n*STATIC\n0.004, 1.0, 1.0e-9, 0.004\n",
        "*STEP, NAME=Step-2, NLGEOM=NO, INC=5000\n*STATIC\n0.004, 1.0, 1.0e-11, 0.004\n"
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION\n20, 20, 25, 35, 30, 4, 50, 10\n"
        "*CONTROLS, PARAMETERS=LINE SEARCH\n4\n",
        "C1 V5 Step-2 controls",
    )
    return txt


PACKAGE_PAIRS: List[Dict[str, Any]] = [
    {
        "key": "P1_CASE2_V2",
        "campaign_note": "Replace post-peak *STATIC, RIKS Step 2 (1429451 Inc 2 DOF-3 LPF=-2.83e-5 divergence) with monotonic *STATIC + Newton time incrementation/line search controls; Step 1 u2=0.0050 unchanged.",
        "src_dc_dir": PKG_BASE / "P1_case2_c00_exp5_r1_donor_entryq/dc",
        "src_dc_manifest": "M1_PK_C2_C00_EXP5R1_DONOR_EQ_DC_MANIFEST.json",
        "src_dc_deck": "PK_C2_C00_EXP5R1_DONOR.inp",
        "src_solve_dir": PKG_BASE / "P1_case2_c00_exp5_r1_donor_entryq/solve",
        "src_solve_manifest": "M1_PK_C2_C00_EXP5R1_DONOR_EQ_MANIFEST.json",
        "dst_root": PKG_BASE / "P1_case2_c00_exp5_r1_donor_v2_entryq",
        "deck_filename": "PK_C2_C00_EXP5R1_DONOR_V2.inp",
        "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR_V2",
        "transform": lambda s: transform_c2_or_c4_v2_deck(s, "PK_C2_C00_EXP5R1_DONOR", "PK_C2_C00_EXP5R1_DONOR_V2"),
        "mode": "FRESH",
        "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
        "d_lb_digest": "D6FD6D2EFB65F3D1",
        "conn_digest": "28FF100BA7A75518",
        "nphys": 2906,
        "nnode": 3010,
        "dc": {
            "trust_const": "LANE_B_P1_CASE2_V2_ENTRYQ_DC_CONTRACT_ID",
            "contract_id": "PK_C2_C00_EXP5R1_DONOR_V2_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC_MANIFEST.json",
            "batch_name": "M1_PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC",
            "operation_id": "CROSSBENCH_EXP_V5_R1_P1_CASE2_V2_EQ_DC",
            "job_id": "PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC",
            "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v2_entryq_dc",
            "attempt_id": "pk_c2_c00_exp5r1_donor_v2_eq_dc-0001",
            "auth_id": "PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC-0001",
            "attempt_prefix": "pk_c2_c00_exp5r1_donor_v2_eq_dc_",
            "walltime_hours": 1,
            "ssh_guard_var": "$isLaneBC2V2EqDcUpload",
        },
        "solve": {
            "contract_id": "PK_C2_C00_EXP5R1_DONOR_V2_ENTRYQ_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C2_C00_EXP5R1_DONOR_V2_EQ_MANIFEST.json",
            "batch_name": "M1_PK_C2_C00_EXP5R1_DONOR_V2_EQ",
            "operation_id": "CROSSBENCH_EXP_V5_R1_P1_CASE2_V2_EQ_SOLVE",
            "job_id": "PK_C2_C00_EXP5R1_DONOR_V2_EQ",
            "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_V2_EQ.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v2_entryq_solve",
            "attempt_id": "pk_c2_c00_exp5r1_donor_v2_eq-0001",
            "auth_id": "PK_C2_C00_EXP5R1_DONOR_V2_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_V2_EQ-0001",
            "attempt_prefix": "pk_c2_c00_exp5r1_donor_v2_eq_",
            "walltime_hours": 4,
            "stage_kind": "DONOR_SOLVE",
        },
    },
    {
        "key": "P2_CASE4_V2",
        "campaign_note": "Replace post-peak *STATIC, RIKS Step 2 (1429453 Inc 2 DOF-3 LPF=-8.68e-5 divergence) with monotonic *STATIC + Newton time incrementation/line search controls; Step 1 u2=0.0050 unchanged.",
        "src_dc_dir": PKG_BASE / "P2_case4_exp5_r1_seven_hole_entryq/dc",
        "src_dc_manifest": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC_MANIFEST.json",
        "src_dc_deck": "PK_C4_EXP5R1_SEVENHOLE_DONOR.inp",
        "src_solve_dir": PKG_BASE / "P2_case4_exp5_r1_seven_hole_entryq/solve",
        "src_solve_manifest": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_MANIFEST.json",
        "dst_root": PKG_BASE / "P2_case4_exp5_r1_seven_hole_v2_entryq",
        "deck_filename": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2.inp",
        "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR_V2",
        "transform": lambda s: transform_c2_or_c4_v2_deck(s, "PK_C4_EXP5R1_SEVENHOLE_DONOR", "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2"),
        "mode": "FRESH",
        "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
        "d_lb_digest": "FFFFFFBC7BFFFFFF",
        "conn_digest": "2045CD942DCF9FB5",
        "nphys": 2566,
        "nnode": 2688,
        "dc": {
            "trust_const": "LANE_B_P2_CASE4_7HOLE_V2_ENTRYQ_DC_CONTRACT_ID",
            "contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC_MANIFEST.json",
            "batch_name": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC",
            "operation_id": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE_V2_EQ_DC",
            "job_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC",
            "pbs": "submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v2_entryq_dc",
            "attempt_id": "pk_c4_exp5r1_sevenhole_donor_v2_eq_dc-0001",
            "auth_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC-0001",
            "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_v2_eq_dc_",
            "walltime_hours": 1,
            "ssh_guard_var": "$isLaneBC4V2EqDcUpload",
        },
        "solve": {
            "contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_ENTRYQ_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_MANIFEST.json",
            "batch_name": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ",
            "operation_id": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE_V2_EQ_SOLVE",
            "job_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ",
            "pbs": "submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v2_entryq_solve",
            "attempt_id": "pk_c4_exp5r1_sevenhole_donor_v2_eq-0001",
            "auth_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ-0001",
            "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_v2_eq_",
            "walltime_hours": 4,
            "stage_kind": "DONOR_SOLVE",
        },
    },
    {
        "key": "G0_RESTART_V2",
        "campaign_note": "Remove disallowed MISESERI error-indicator token from *ELEMENT OUTPUT inside *RESTART, READ step (1429447 fatal Abaqus error); preserve 1429277 predecessor hashes identically.",
        "src_dc_dir": PKG_BASE / "G0_exp5_r1_restart_parity_v1_entryq/dc",
        "src_dc_manifest": "M1_PK_EXP5R1_PATCH_RESTART_V1_EQ_DC_MANIFEST.json",
        "src_dc_deck": "PK_EXP5R1_PATCH_RESTART_V1.inp",
        "src_solve_dir": PKG_BASE / "G0_exp5_r1_restart_parity_v1_entryq/solve",
        "src_solve_manifest": "M1_PK_EXP5R1_PATCH_RESTART_V1_EQ_MANIFEST.json",
        "dst_root": PKG_BASE / "G0_exp5_r1_restart_parity_v2_entryq",
        "deck_filename": "PK_EXP5R1_PATCH_RESTART_V2.inp",
        "deck_heading": "EXP_V5_R1 Restart Continuation PK_EXP5R1_PATCH_RESTART_V2 from STEP=1, INC=1",
        "transform": transform_g0_restart_v2_deck,
        "mode": "RESTART",
        "oldjob": "PK_EXP5R1_PATCH_EQ_Q1",
        "mesh_sha256": "8209275C8D95D4AD1A07F2B7855C634521598823AA14E312480764BE45CD2D09",
        "d_lb_digest": "D0BA01339D6B8AED",
        "conn_digest": "AD3E4D5B94200FEB",
        "nphys": 10,
        "nnode": 18,
        "dc": {
            "trust_const": "LANE_B_G0_RESTART_V2_ENTRYQ_DC_CONTRACT_ID",
            "contract_id": "PK_EXP5R1_PATCH_RESTART_V2_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_EXP5R1_PATCH_RESTART_V2_EQ_DC_MANIFEST.json",
            "batch_name": "M1_PK_EXP5R1_PATCH_RESTART_V2_EQ_DC",
            "operation_id": "NB_RESTART_QUAL_G0_EXP5R1_V2_EQ_DC",
            "job_id": "PK_EXP5R1_PATCH_RESTART_V2_EQ_DC",
            "pbs": "submit_PK_EXP5R1_PATCH_RESTART_V2_EQ_DC.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v2_entryq_dc",
            "attempt_id": "pk_exp5r1_patch_restart_v2_eq_dc-0001",
            "auth_id": "PK_EXP5R1_PATCH_RESTART_V2_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_EXP5R1_PATCH_RESTART_V2_EQ_DC-0001",
            "attempt_prefix": "pk_exp5r1_patch_restart_v2_eq_dc_",
            "walltime_hours": 1,
            "ssh_guard_var": "$isLaneBRestartV2EqDcUpload",
        },
        "solve": {
            "contract_id": "PK_EXP5R1_PATCH_RESTART_V2_ENTRYQ_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_EXP5R1_PATCH_RESTART_V2_EQ_MANIFEST.json",
            "batch_name": "M1_PK_EXP5R1_PATCH_RESTART_V2_EQ",
            "operation_id": "NB_RESTART_QUAL_G0_EXP5R1_V2_EQ_SOLVE",
            "job_id": "PK_EXP5R1_PATCH_RESTART_V2_EQ",
            "pbs": "submit_PK_EXP5R1_PATCH_RESTART_V2_EQ.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v2_entryq_solve",
            "attempt_id": "pk_exp5r1_patch_restart_v2_eq-0001",
            "auth_id": "PK_EXP5R1_PATCH_RESTART_V2_EQ-AUTH-0001",
            "reservation_id": "RES-PK_EXP5R1_PATCH_RESTART_V2_EQ-0001",
            "attempt_prefix": "pk_exp5r1_patch_restart_v2_eq_",
            "walltime_hours": 1,
            "stage_kind": "PATCH_SOLVE",
        },
    },
    {
        "key": "P0_CASE1_V5",
        "campaign_note": "Add Abaqus *CONTROLS (TIME INCREMENTATION 20,20,25,35,30,4,50,10; LINE SEARCH 4) and dt_min=1e-11 addressing 1429446 Inc 401 5-iter premature divergence abort at U2=0.0083000 mm (LARGEST SCALED RESIDUAL FORCE 49.4 AT NODE 350 DOF 3); mesh/material/RAMP_HOLD_C1_DONOR/0.008850/tolerances/EXP_V5_R1 unchanged.",
        "src_dc_dir": PKG_BASE / "P0_case1_c00_exp5_r1_donor_v3/dc",
        "src_dc_manifest": "M1_P0_C1_C00_EXP5R1_DONOR_V3_DC_MANIFEST.json",
        "src_dc_deck": "PK_C1_C00_EXP5R1_DONOR_V3.inp",
        "src_solve_dir": PKG_BASE / "P0_case1_c00_exp5_r1_donor_v4_entryq/solve",
        "src_solve_manifest": "M1_P0_C1_C00_EXP5R1_DONOR_V4_EQ_MANIFEST.json",
        "dst_root": PKG_BASE / "P0_case1_c00_exp5_r1_donor_v5_entryq",
        "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V5.inp",
        "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V5",
        "transform": transform_c1_v5_deck,
        "mode": "FRESH",
        "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
        "d_lb_digest": "EFBF2E29EC1089B9",
        "conn_digest": "BC3A71AE5B72C41A",
        "nphys": 2906,
        "nnode": 2988,
        "dc": {
            "trust_const": "P0_C1_R1_V5_ENTRYQ_DC_CONTRACT_ID",
            "contract_id": "EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_name": "M1_P0_C1_C00_EXP5R1_DONOR_V5_EQ_DC_MANIFEST.json",
            "batch_name": "M1_P0_C1_C00_EXP5R1_DONOR_V5_EQ_DC",
            "operation_id": "P0_C1_C00_EXP5R1_DONOR_V5_EQ_DC",
            "job_id": "PK_C1_C00_EXP5R1_DONOR_V5_EQ_DC",
            "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V5_EQ_DC.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v5_entryq_dc",
            "attempt_id": "P0-C1-C00-EXP5R1-V5-EQ-DC-0001",
            "auth_id": "P0-C1-C00-EXP5R1-V5-EQ-DC-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V5-EQ-DC-0001",
            "attempt_prefix": "pk_c1_c00_exp5r1_donor_v5_eq_dc_",
            "walltime_hours": 1,
            "ssh_guard_var": "$isP0C1V5EqDcUpload",
        },
        "solve": {
            "contract_id": "EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_SOLVE_EXACT_BINDING_V1",
            "manifest_name": "M1_P0_C1_C00_EXP5R1_DONOR_V5_EQ_MANIFEST.json",
            "batch_name": "M1_P0_C1_C00_EXP5R1_DONOR_V5_EQ",
            "operation_id": "P0_C1_C00_EXP5R1_DONOR_V5_EQ_SOLVE",
            "job_id": "PK_C1_C00_EXP5R1_DONOR_V5_EQ",
            "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V5_EQ.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v5_entryq_solve",
            "attempt_id": "P0-C1-C00-EXP5R1-V5-EQ-SOLVE-0001",
            "auth_id": "P0-C1-C00-EXP5R1-V5-EQ-SOLVE-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V5-EQ-SOLVE-0001",
            "attempt_prefix": "pk_c1_c00_exp5r1_donor_v5_eq_",
            "walltime_hours": 2,
            "stage_kind": "DONOR_SOLVE",
        },
    },
]


def build_stage_dir(pair: Dict[str, Any], is_dc: bool, predecessor_dc_meta: Dict[str, Any] | None = None) -> Dict[str, Any]:
    sub = pair["dc"] if is_dc else pair["solve"]
    src_dir: Path = pair["src_dc_dir"] if is_dc else pair["src_solve_dir"]
    src_man_name = pair["src_dc_manifest"] if is_dc else pair["src_solve_manifest"]
    dst_dir: Path = pair["dst_root"] / ("dc" if is_dc else "solve")
    dst_dir.mkdir(parents=True, exist_ok=True)

    for fn in (EXP_V5_R1_UEL, "job_notifications.sh", "n2_execution_guard.py", "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256"):
        shutil.copyfile(src_dir / fn, dst_dir / fn)
        assert sha256_lower(src_dir / fn) == sha256_lower(dst_dir / fn)

    src_deck_text = (pair["src_dc_dir"] / pair["src_dc_deck"]).read_text(encoding="utf-8").replace("\r\n", "\n")
    new_deck_text = pair["transform"](src_deck_text)
    write_lf(dst_dir / pair["deck_filename"], new_deck_text)
    deck_sha_low = sha256_lower(dst_dir / pair["deck_filename"])

    src_man = json.loads((src_dir / src_man_name).read_text(encoding="utf-8"))
    campaign_id = str(src_man["campaign_id"]).replace("V3", "V5").replace("V4", "V5") if pair["key"] == "P0_CASE1_V5" else str(src_man["campaign_id"])

    spec = {
        "mode": pair["mode"],
        "oldjob": pair.get("oldjob"),
        "stage": 1 if is_dc else 2,
        "job_kind": "DATACHECK" if is_dc else "SOLVE",
        "job_id": sub["job_id"],
        "operation_id": sub["operation_id"],
        "contract_id": sub["contract_id"],
        "attempt_id": sub["attempt_id"],
        "auth_id": sub["auth_id"],
        "reservation_id": sub["reservation_id"],
        "attempt_prefix": sub["attempt_prefix"],
        "run_dir": sub["run_dir"],
        "pbs": sub["pbs"],
        "walltime_hours": sub["walltime_hours"],
        "deck_filename": pair["deck_filename"],
        "deck_sha256": deck_sha_low,
        "nphys": pair["nphys"],
        "nnode": pair["nnode"],
        "mesh_sha256": pair["mesh_sha256"],
    }

    auth_txt = build_auth_txt(spec, campaign_id)
    auth_sha_low, auth_sha_sig = write_contract_pair(dst_dir, "cb_attempt_auth_v1", auth_txt)
    exec_txt = build_exec_mode_txt(spec, campaign_id, auth_sha_low.upper())
    exec_sha_low, exec_sha_sig = write_contract_pair(dst_dir, "cb_exec_mode_v3", exec_txt)

    pbs_path = dst_dir / sub["pbs"]
    write_lf(pbs_path, build_pbs(spec))
    pbs_sha_low = sha256_lower(pbs_path)

    files_map = {
        pair["deck_filename"]: deck_sha_low,
        EXP_V5_R1_UEL: sha256_lower(dst_dir / EXP_V5_R1_UEL),
        "job_notifications.sh": sha256_lower(dst_dir / "job_notifications.sh"),
        "n2_execution_guard.py": sha256_lower(dst_dir / "n2_execution_guard.py"),
        sub["pbs"]: pbs_sha_low,
        "cb_exec_mode_v3.txt": exec_sha_low,
        "cb_exec_mode_v3.sha256": exec_sha_sig,
        "cb_attempt_auth_v1.txt": auth_sha_low,
        "cb_attempt_auth_v1.sha256": auth_sha_sig,
        "cb_obstacle_v1.txt": sha256_lower(dst_dir / "cb_obstacle_v1.txt"),
        "cb_obstacle_v1.sha256": sha256_lower(dst_dir / "cb_obstacle_v1.sha256"),
    }

    cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entryq {sub["run_dir"]}/{sub["pbs"]}"'
    cmd_sha = hashlib.sha256(cmd.encode("utf-8")).hexdigest().lower()

    dst_man = json.loads(json.dumps(src_man))
    for stale_k in ("reuses_authenticated_stage1_dc", "supersedes_pre_qsub_aborted_v3_solve", "supersedes_failed_dc_job", "supersedes_stalled_normal_imfdfkmq_job"):
        dst_man.pop(stale_k, None)
    man_path = dst_dir / sub["manifest_name"]
    man_rel = man_path.relative_to(REPO_ROOT).as_posix().replace("/", "\\")
    dst_man["campaign_id"] = campaign_id
    dst_man["batch_name"] = sub["batch_name"]
    dst_man["operation_id"] = sub["operation_id"]
    dst_man["g0_qualification_contract"] = sub["contract_id"]
    dst_man["stage_job_name"] = sub["job_id"]
    dst_man["remote_run_dir"] = sub["run_dir"]
    dst_man["launched_deck_sha256"] = deck_sha_low.upper()
    dst_man["attempt_id"] = sub["attempt_id"]
    dst_man["auth_id"] = sub["auth_id"]
    dst_man["reservation_id"] = sub["reservation_id"]
    dst_man["remediation_note"] = pair["campaign_note"]
    if is_dc:
        dst_man["execution_authorization_status"] = "ISOLATED_V2_STAGE1_DC_CANDIDATE_PENDING_BRIDGE_REVIEW"
    else:
        assert predecessor_dc_meta is not None
        dst_man["execution_authorization_status"] = "NON_EXECUTABLE_OFFLINE_STAGE2_SOLVE_PENDING_DC_AND_REVIEW"
        dst_man["predecessor_dc_job_id"] = predecessor_dc_meta["job_id"]
        dst_man["predecessor_dc_manifest_sha256"] = predecessor_dc_meta["manifest_sha256"].lower()
    if "controller_entrypoint" in dst_man:
        dst_man["controller_entrypoint"] = (
            f"powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 -ManifestPath {man_rel}"
        )
    dst_man["contract_summary"]["contract_files"] = {
        k: files_map[k]
        for k in (
            "cb_exec_mode_v3.txt",
            "cb_exec_mode_v3.sha256",
            "cb_attempt_auth_v1.txt",
            "cb_attempt_auth_v1.sha256",
            "cb_obstacle_v1.txt",
            "cb_obstacle_v1.sha256",
        )
    }
    dst_man["files"] = files_map

    dc_dat_name = f"{pair['dc']['job_id']}.dat"
    j0 = dst_man["jobs"][0]
    j0["id"] = sub["job_id"]
    j0["input"] = pair["deck_filename"]
    j0["datacheck"] = dc_dat_name
    j0["pbs"] = sub["pbs"]
    j0["command"] = cmd
    j0["command_sha256"] = cmd_sha
    j0["walltime_hours"] = int(sub["walltime_hours"])
    j0["queue"] = "entryq"
    j0["purpose"] = f"[{pair['key']}] {pair['campaign_note']}"

    write_lf(man_path, json.dumps(dst_man, indent=2) + "\n")
    man_sha_up = sha256_upper(man_path)

    return {
        "key": pair["key"],
        "stage": 1 if is_dc else 2,
        "campaign_id": campaign_id,
        "technical_stage": str(dst_man["technical_stage"]),
        "stage_kind": str(dst_man["stage_kind"]),
        "job_id": sub["job_id"],
        "job_kind": "DATACHECK" if is_dc else "SOLVE",
        "operation_id": sub["operation_id"],
        "contract_id": sub["contract_id"],
        "trust_const": sub.get("trust_const"),
        "attempt_id": sub["attempt_id"],
        "auth_id": sub["auth_id"],
        "reservation_id": sub["reservation_id"],
        "attempt_prefix": sub["attempt_prefix"],
        "run_dir": sub["run_dir"],
        "manifest_rel": man_path.relative_to(REPO_ROOT).as_posix(),
        "manifest_sha256": man_sha_up,
        "pbs": sub["pbs"],
        "pbs_sha256": pbs_sha_low.upper(),
        "command": cmd,
        "command_sha256": cmd_sha,
        "cb_exec_mode_sha256": exec_sha_low.upper(),
        "cb_attempt_auth_sha256": auth_sha_low.upper(),
        "obst_txt_sha256": files_map["cb_obstacle_v1.txt"].upper(),
        "deck_filename": pair["deck_filename"],
        "deck_sha256_upper": deck_sha_low.upper(),
        "deck_heading": pair["deck_heading"],
        "oldjob": pair.get("oldjob"),
        "mesh_sha256": pair["mesh_sha256"],
        "d_lb_digest": pair["d_lb_digest"],
        "conn_digest": pair["conn_digest"],
        "nphys": pair["nphys"],
        "nnode": pair["nnode"],
        "walltime_hours": sub["walltime_hours"],
        "ssh_guard_var": sub.get("ssh_guard_var"),
    }


def patch_trust_root(src: str, dc_records: List[Dict[str, Any]]) -> str:
    const_adds = "\n".join(f'{r["trust_const"]} = "{r["contract_id"]}"' for r in dc_records)
    s = replace_exact(
        src,
        'LANE_B_P2_CASE4_7HOLE_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_EXACT_BINDING_V1"',
        'LANE_B_P2_CASE4_7HOLE_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_EXACT_BINDING_V1"\n' + const_adds,
        "trust_root V2 Stage-1 DC constants",
    )
    entries = []
    for r in dc_records:
        obj = {
            "contract_id": r["contract_id"],
            "manifest_sha256": r["manifest_sha256"],
            "technical_stage": r["technical_stage"],
            "campaign_id": r["campaign_id"],
            "stage": 1,
            "stage_kind": r["stage_kind"],
            "job": r["job_id"],
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": r["operation_id"],
            "attempt_id": r["attempt_id"],
            "auth_id": r["auth_id"],
            "reservation_id": r["reservation_id"],
            "run_dir": r["run_dir"],
            "pbs": r["pbs"],
            "pbs_sha256": r["pbs_sha256"],
            "command": r["command"],
            "cb_exec_mode_sha256": r["cb_exec_mode_sha256"],
            "cb_attempt_auth_sha256": r["cb_attempt_auth_sha256"],
            "uel_filename": EXP_V5_R1_UEL,
            "uel_sha256": EXP_V5_R1_UEL_SHA,
            "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
            "deck_filename": r["deck_filename"],
            "deck_sha256": r["deck_sha256_upper"],
            "deck_heading": r["deck_heading"],
            "mesh_sha256": r["mesh_sha256"],
            "d_lb_digest": r["d_lb_digest"],
            "conn_digest": r["conn_digest"],
            "nphys": r["nphys"],
            "nnode": r["nnode"],
            "walltime_hours": r["walltime_hours"],
            "queue": "entryq",
            "obst_txt_sha256": r["obst_txt_sha256"],
            "attempt_prefix": r["attempt_prefix"],
            "abaqus_mode_flag": "datacheck",
        }
        if r.get("oldjob"):
            obj["oldjob"] = r["oldjob"]
        entries.append(f"    {r['trust_const']}: {json.dumps(obj, indent=12)},")
    anchor = '            "predecessor_contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_DC_EXACT_BINDING_V1",\n            "abaqus_mode_flag": "interactive"\n    },\n}'
    repl = '            "predecessor_contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_DC_EXACT_BINDING_V1",\n            "abaqus_mode_flag": "interactive"\n    },\n' + "\n".join(entries) + "\n}"
    return replace_exact(s, anchor, repl, "trust_root G0_PROFILES V2 Stage-1 DC")


def patch_preflight(src: str, dc_records: List[Dict[str, Any]]) -> str:
    anchor = "    'PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_EXACT_BINDING_V1': {\"stage\": 2, \"job_kind\": \"SOLVE\", \"job\": \"PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ\", \"run_dir\": \"/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_solve\", \"uel_file\": \"f42_mixed_uel_committed_obstacle_exp_v5_r1.for\", \"uel_sha\": \"40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120\", \"manifest_sha\": \"AC6A6DF441501F0F411C73E31E1935426E85247B76BCD1D9FBE25B1148601D47\", \"pbs_sha\": \"19A5766886FA4C758B03B358833255D536A6E8D21A8F38C83925A16A7C8907F2\", \"queue\": \"entryq\", \"walltime_hours\": 4, \"dc_contract_id\": \"PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_DC_EXACT_BINDING_V1\", \"dc_reservation_id\": \"RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC-0001\", \"dc_job\": \"PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC\", \"dc_run_dir\": \"/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_dc\", \"dc_manifest_sha\": \"5A973A37318992D4F69EF79D14AF45EB7587A038A784D3DA76DE4188B2827335\", \"dc_attempt_prefix\": \"pk_c4_exp5r1_sevenhole_donor_eq_dc_\", \"deck_heading\": \"EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR\"},\n}"
    entries = []
    for r in dc_records:
        obj = {
            "stage": 1,
            "job_kind": "DATACHECK",
            "job": r["job_id"],
            "run_dir": r["run_dir"],
            "uel_file": EXP_V5_R1_UEL,
            "uel_sha": EXP_V5_R1_UEL_SHA,
            "manifest_sha": r["manifest_sha256"],
            "pbs_sha": r["pbs_sha256"],
            "queue": "entryq",
            "walltime_hours": r["walltime_hours"],
        }
        entries.append(f"    '{r['contract_id']}': {json.dumps(obj)},")
    repl = anchor[:-1] + "\n".join(entries) + "\n}"
    return replace_exact(src, anchor, repl, "preflight V2 Stage-1 DC contracts")


def patch_guarded_ssh(src: str, dc_records: List[Dict[str, Any]]) -> str:
    anchor = "    $isLaneBC4EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_solve/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|PK_C4_EXP5R1_SEVENHOLE_DONOR\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ\\.pbs|M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
    add_lines = []
    var_names = []
    for r in dc_records:
        v = r["ssh_guard_var"]
        var_names.append(v)
        inp_esc = r["deck_filename"].replace(".", "\\.")
        pbs_esc = r["pbs"].replace(".", "\\.")
        man_esc = Path(r["manifest_rel"]).name.replace(".", "\\.")
        add_lines.append(
            f"    {v} = ($RemotePath -match '^{r['run_dir']}/(?:preflight_package49_authorization\\.py|{inp_esc}|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|{pbs_esc}|{man_esc}|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
        )
    s = replace_exact(src, anchor, anchor + "\n" + "\n".join(add_lines), "Invoke-GuardedSsh V2 DC regexes")
    cond_old = " -or $isLaneBC4EqSolveUpload)"
    cond_new = " -or $isLaneBC4EqSolveUpload -or " + " -or ".join(var_names) + ")"
    return replace_exact(s, cond_old, cond_new, "Invoke-GuardedSsh V2 DC boolean check")


def main() -> int:
    CAND_DIR.mkdir(parents=True, exist_ok=True)
    patches_dir = CAND_DIR / "patches"
    patches_dir.mkdir(parents=True, exist_ok=True)

    dc_records: List[Dict[str, Any]] = []
    chain_plan: List[Dict[str, Any]] = []
    for pair in PACKAGE_PAIRS:
        dc_meta = build_stage_dir(pair, is_dc=True)
        solve_meta = build_stage_dir(pair, is_dc=False, predecessor_dc_meta=dc_meta)
        dc_records.append(dc_meta)
        chain_plan.append({"key": pair["key"], "stage1_dc": dc_meta, "offline_stage2_solve": solve_meta})

    live_specs = [
        ("exp_v5_g0_patch_trust_root.py", LIVE_TRUST, lambda s: patch_trust_root(s, dc_records)),
        ("preflight_package49_authorization.py", LIVE_PREFLIGHT, lambda s: patch_preflight(s, dc_records)),
        ("Invoke-GuardedSsh.ps1", LIVE_GUARDED_SSH, lambda s: patch_guarded_ssh(s, dc_records)),
    ]

    cand_files = {}
    for name, live_p, xform in live_specs:
        before_txt = live_p.read_text(encoding="utf-8").replace("\r\n", "\n")
        after_txt = xform(before_txt)
        cand_p = CAND_DIR / name
        write_lf(cand_p, after_txt)
        patch_txt = "".join(
            difflib.unified_diff(
                before_txt.splitlines(keepends=True),
                after_txt.splitlines(keepends=True),
                fromfile=f"a/{live_p.relative_to(REPO_ROOT).as_posix()}",
                tofile=f"b/{live_p.relative_to(REPO_ROOT).as_posix()}",
            )
        )
        patch_p = patches_dir / f"{name}.patch"
        write_lf(patch_p, patch_txt)
        if name.endswith(".py"):
            py_compile.compile(str(cand_p), doraise=True)
        else:
            r = subprocess.run(
                [
                    "powershell", "-NoProfile", "-Command",
                    f"$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('{cand_p}',[ref]$t,[ref]$e);if($e.Count -ne 0){{exit 1}}"
                ],
                check=True,
            )
            assert r.returncode == 0
        cand_files[name] = {
            "live_relpath": live_p.relative_to(REPO_ROOT).as_posix(),
            "live_before_sha256": sha256_upper(live_p),
            "candidate_relpath": cand_p.relative_to(REPO_ROOT).as_posix(),
            "candidate_after_sha256": sha256_upper(cand_p),
            "patch_relpath": patch_p.relative_to(REPO_ROOT).as_posix(),
            "patch_sha256": sha256_upper(patch_p),
        }

    summary = {
        "schema": "METHOD_C_V2_REMEDIATION_STAGE1_CANDIDATE_V1",
        "prior_review_handoff": "HND-C22R-ADAPTINC-ENTRYQ-20261217-004",
        "live_controller_modified": False,
        "new_pbs_submitted": 0,
        "queue": "entryq",
        "route_target": "shortq (12h max)",
        "uel_preserved": {"filename": EXP_V5_R1_UEL, "sha256": EXP_V5_R1_UEL_SHA, "anchor_sha256": EXP_V5_R1_ANCHOR_SHA},
        "candidate_files": cand_files,
        "stage1_dc_contracts_registered": dc_records,
        "dc_then_solve_chain_plan": chain_plan,
        "offline_stage2_unregistered_until_dc_pass_and_stage2_review": [c["offline_stage2_solve"]["job_id"] for c in chain_plan],
    }
    sum_p = CAND_DIR / "CANDIDATE_SUMMARY.json"
    write_lf(sum_p, json.dumps(summary, indent=2) + "\n")
    print(f"CANDIDATE_SUMMARY_SHA256={sha256_upper(sum_p)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
