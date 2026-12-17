#!/usr/bin/env python3
"""Build hold-equilibrated donor packages (Case 1 V6, Case 2 V3, Case 4 V3)
and an isolated 3-file Stage-1 DATACHECK controller candidate (0 live edits, 0 PBS).

Offline calibrated hold targets (RealStaggeredCase1Backend exact EXP_V5_R1 physics):
  - Case 1 V6 (u2_hold = 0.008600 mm): 23 staggered iters, max_d = 0.66748, RF2 = 1.056165 kN, mech=5.33e-15, kkt=1.58e-8
  - Case 2 V3 (u2_hold = 0.006950 mm): 16 staggered iters, max_d = 0.58602, RF2 = 0.711614 kN, mech=3.00e-15, kkt=6.87e-9
  - Case 4 V3 (u2_hold = 0.006520 mm): 35 staggered iters, max_d = 0.50730, RF2 = 0.825830 kN, mech=3.33e-15, kkt=1.06e-8

All three decks use:
  - Step-1 only (clean Exit_status=0 donor qualification, zero aborted Step-2 frames)
  - Piecewise ramp (0.0 -> 0.20 -> 0.90) + constant-u2 hold plateau (0.90 -> 1.00)
    matching audit_p0_c1_donor_v4_six_gates.py t_hold_start=0.90
  - *NODE PRINT, FREQ=1, NSET=N_PHYS guaranteeing exact DAT U1/U2/U3 at checkpoint increment
  - *CONTROLS (TIME INCREMENTATION + LINE SEARCH 4)
  - Unchanged mesh, material, EXP_V5_R1 UEL (40D3803C...), obstacle files, tolerances.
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
from typing import Any, Dict, List

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
CAND_DIR = THIS_DIR / "controller_hold_eq_stage1_candidate"

LIVE_TRUST = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
LIVE_PREFLIGHT = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"
LIVE_GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"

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


def _replace_steps_with_hold_step1(
    src_text: str,
    old_label: str,
    new_label: str,
    amp_name: str,
    u2_hold_mm: float,
    u2_knee_mm: float,
    dt_step: float,
    dt_min: float,
    max_inc: int,
) -> str:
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
    # Strip existing *AMPLITUDE (if present) and everything from first *STEP to EOF
    cut_marker = "*AMPLITUDE,"
    idx_amp = txt.find(cut_marker)
    idx_step = txt.find("*STEP, NAME=Step-1")
    assert idx_step > 0, f"Missing *STEP, NAME=Step-1 in {old_label}"
    cut_idx = idx_amp if (idx_amp > 0 and idx_amp < idx_step) else idx_step
    prefix = txt[:cut_idx]

    knee_frac = u2_knee_mm / u2_hold_mm
    tail = (
        f"*AMPLITUDE, NAME={amp_name}\n"
        f"0.0, 0.0, 0.20, {knee_frac:.16f}, 0.90, 1.0, 1.0, 1.0\n"
        f"*STEP, NAME=Step-1, NLGEOM=NO, INC={max_inc}\n"
        f"*STATIC\n"
        f"{dt_step}, 1.0, {dt_min:.1e}, {dt_step}\n"
        f"*CONTROLS, PARAMETERS=TIME INCREMENTATION\n"
        f"20, 20, 25, 35, 30, 4, 50, 10\n"
        f"*CONTROLS, PARAMETERS=LINE SEARCH\n"
        f"4\n"
        f"*BOUNDARY\n"
        f"N_BOTTOM, 2, 2, 0.0\n"
        f"N_PIN, 1, 1, 0.0\n"
        f"N_TOP, 1, 1, 0.0\n"
        f"*BOUNDARY, AMPLITUDE={amp_name}\n"
        f"N_RP, 2, 2, {u2_hold_mm:.6f}\n"
        f"*RESTART, WRITE, FREQUENCY=10\n"
        f"*OUTPUT, FIELD, FREQUENCY=1\n"
        f"*NODE OUTPUT, NSET=N_PHYS\n"
        f"U\n"
        f"*NODE OUTPUT, NSET=N_RP\n"
        f"U, RF\n"
        f"*NODE OUTPUT, NSET=N_BOTTOM\n"
        f"RF\n"
        f"*ELEMENT OUTPUT, ELSET=umatelem\n"
        f"MISESERI, MISESAVG, S, EVOL, SDV\n"
        f"*NODE PRINT, FREQ=1, NSET=N_RP\n"
        f"U2, RF2\n"
        f"*NODE PRINT, FREQ=1, NSET=N_PHYS\n"
        f"U1, U2, U3\n"
        f"*END STEP\n"
    )
    return prefix + tail


PACKAGE_SPECS: List[Dict[str, Any]] = [
    {
        "key": "P0_CASE1_V6_HOLD",
        "calibration_note": (
            "Calibrated offline via RealStaggeredCase1Backend: u2_hold=0.008600 mm converges in 23 staggered iters "
            "(max_d=0.66748 in [0.50,0.99), RF2=1.056165 kN pre-peak, mech=5.33e-15 kN, kkt=1.58e-8 kN*mm). "
            "Step-1 only ramp (0->0.0050->0.008600) + 50-inc constant-u2 hold (t=0.90..1.00, dt=0.002) + N_PHYS FREQ=1."
        ),
        "u2_hold_mm": 0.008600,
        "u2_knee_mm": 0.005000,
        "dt_step": 0.002,
        "hold_increments": 50,
        "expected_max_d_offline": 0.66748,
        "expected_rf2_kN_offline": 1.056165,
        "src_dc_dir": PKG_BASE / "P0_case1_c00_exp5_r1_donor_v5_entryq/dc",
        "src_dc_manifest": "M1_P0_C1_C00_EXP5R1_DONOR_V5_EQ_DC_MANIFEST.json",
        "src_dc_deck": "PK_C1_C00_EXP5R1_DONOR_V5.inp",
        "src_solve_dir": PKG_BASE / "P0_case1_c00_exp5_r1_donor_v5_entryq/solve",
        "src_solve_manifest": "M1_P0_C1_C00_EXP5R1_DONOR_V5_EQ_MANIFEST.json",
        "dst_root": PKG_BASE / "P0_case1_c00_exp5_r1_donor_v6_entryq",
        "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V6.inp",
        "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V6",
        "transform": lambda s: _replace_steps_with_hold_step1(
            s, "PK_C1_C00_EXP5R1_DONOR_V5", "PK_C1_C00_EXP5R1_DONOR_V6",
            "RAMP_HOLD_C1_V6", 0.008600, 0.005000, 0.002, 1.0e-11, 4000,
        ),
        "mode": "FRESH",
        "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
        "d_lb_digest": "EFBF2E29EC1089B9",
        "conn_digest": "BC3A71AE5B72C41A",
        "nphys": 2906,
        "nnode": 2988,
        "dc": {
            "trust_const": "P0_C1_R1_V6_ENTRYQ_DC_CONTRACT_ID",
            "contract_id": "EXP_V5_R1_P0_C1_C00_V6_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_name": "M1_P0_C1_C00_EXP5R1_DONOR_V6_EQ_DC_MANIFEST.json",
            "batch_name": "M1_P0_C1_C00_EXP5R1_DONOR_V6_EQ_DC",
            "operation_id": "P0_C1_C00_EXP5R1_DONOR_V6_EQ_DC",
            "job_id": "PK_C1_C00_EXP5R1_DONOR_V6_EQ_DC",
            "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V6_EQ_DC.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_entryq_dc",
            "attempt_id": "P0-C1-C00-EXP5R1-V6-EQ-DC-0001",
            "auth_id": "P0-C1-C00-EXP5R1-V6-EQ-DC-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V6-EQ-DC-0001",
            "attempt_prefix": "pk_c1_c00_exp5r1_donor_v6_eq_dc_",
            "walltime_hours": 1,
            "ssh_guard_var": "$isP0C1V6EqDcUpload",
        },
        "solve": {
            "contract_id": "EXP_V5_R1_P0_C1_C00_V6_ENTRYQ_SOLVE_EXACT_BINDING_V1",
            "manifest_name": "M1_P0_C1_C00_EXP5R1_DONOR_V6_EQ_MANIFEST.json",
            "batch_name": "M1_P0_C1_C00_EXP5R1_DONOR_V6_EQ",
            "operation_id": "P0_C1_C00_EXP5R1_DONOR_V6_EQ_SOLVE",
            "job_id": "PK_C1_C00_EXP5R1_DONOR_V6_EQ",
            "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V6_EQ.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_entryq_solve",
            "attempt_id": "P0-C1-C00-EXP5R1-V6-EQ-SOLVE-0001",
            "auth_id": "P0-C1-C00-EXP5R1-V6-EQ-SOLVE-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V6-EQ-SOLVE-0001",
            "attempt_prefix": "pk_c1_c00_exp5r1_donor_v6_eq_",
            "walltime_hours": 2,
            "stage_kind": "DONOR_SOLVE",
        },
    },
    {
        "key": "P1_CASE2_V3_HOLD",
        "calibration_note": (
            "Calibrated offline via RealStaggeredCase1Backend: u2_hold=0.006950 mm converges in 16 staggered iters "
            "(max_d=0.58602 in [0.50,0.99), RF2=0.711614 kN pre-peak, mech=3.00e-15 kN, kkt=6.87e-9 kN*mm). "
            "Step-1 only ramp (0->0.0050->0.006950) + 50-inc constant-u2 hold (t=0.90..1.00, dt=0.002) + N_PHYS FREQ=1."
        ),
        "u2_hold_mm": 0.006950,
        "u2_knee_mm": 0.005000,
        "dt_step": 0.002,
        "hold_increments": 50,
        "expected_max_d_offline": 0.58602,
        "expected_rf2_kN_offline": 0.711614,
        "src_dc_dir": PKG_BASE / "P1_case2_c00_exp5_r1_donor_v2_entryq/dc",
        "src_dc_manifest": "M1_PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC_MANIFEST.json",
        "src_dc_deck": "PK_C2_C00_EXP5R1_DONOR_V2.inp",
        "src_solve_dir": PKG_BASE / "P1_case2_c00_exp5_r1_donor_v2_entryq/solve",
        "src_solve_manifest": "M1_PK_C2_C00_EXP5R1_DONOR_V2_EQ_MANIFEST.json",
        "dst_root": PKG_BASE / "P1_case2_c00_exp5_r1_donor_v3_entryq",
        "deck_filename": "PK_C2_C00_EXP5R1_DONOR_V3.inp",
        "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR_V3",
        "transform": lambda s: _replace_steps_with_hold_step1(
            s, "PK_C2_C00_EXP5R1_DONOR_V2", "PK_C2_C00_EXP5R1_DONOR_V3",
            "RAMP_HOLD_C2_V3", 0.006950, 0.005000, 0.002, 1.0e-11, 4000,
        ),
        "mode": "FRESH",
        "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
        "d_lb_digest": "D6FD6D2EFB65F3D1",
        "conn_digest": "28FF100BA7A75518",
        "nphys": 2906,
        "nnode": 3010,
        "dc": {
            "trust_const": "LANE_B_P1_CASE2_V3_ENTRYQ_DC_CONTRACT_ID",
            "contract_id": "PK_C2_C00_EXP5R1_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC_MANIFEST.json",
            "batch_name": "M1_PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC",
            "operation_id": "CROSSBENCH_EXP_V5_R1_P1_CASE2_V3_EQ_DC",
            "job_id": "PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC",
            "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_entryq_dc",
            "attempt_id": "pk_c2_c00_exp5r1_donor_v3_eq_dc-0001",
            "auth_id": "PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC-0001",
            "attempt_prefix": "pk_c2_c00_exp5r1_donor_v3_eq_dc_",
            "walltime_hours": 1,
            "ssh_guard_var": "$isLaneBC2V3EqDcUpload",
        },
        "solve": {
            "contract_id": "PK_C2_C00_EXP5R1_DONOR_V3_ENTRYQ_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C2_C00_EXP5R1_DONOR_V3_EQ_MANIFEST.json",
            "batch_name": "M1_PK_C2_C00_EXP5R1_DONOR_V3_EQ",
            "operation_id": "CROSSBENCH_EXP_V5_R1_P1_CASE2_V3_EQ_SOLVE",
            "job_id": "PK_C2_C00_EXP5R1_DONOR_V3_EQ",
            "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_V3_EQ.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_entryq_solve",
            "attempt_id": "pk_c2_c00_exp5r1_donor_v3_eq-0001",
            "auth_id": "PK_C2_C00_EXP5R1_DONOR_V3_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_V3_EQ-0001",
            "attempt_prefix": "pk_c2_c00_exp5r1_donor_v3_eq_",
            "walltime_hours": 2,
            "stage_kind": "DONOR_SOLVE",
        },
    },
    {
        "key": "P2_CASE4_V3_HOLD",
        "calibration_note": (
            "Calibrated offline via RealStaggeredCase1Backend: u2_hold=0.006520 mm converges in 35 staggered iters "
            "(max_d=0.50730 in [0.50,0.99), RF2=0.825830 kN pre-snapback, mech=3.33e-15 kN, kkt=1.06e-8 kN*mm; "
            "snapback occurs by 0.006580 mm). Step-1 only ramp (0->0.0050->0.006520) + 100-inc constant-u2 hold "
            "(t=0.90..1.00, dt=0.001) + N_PHYS FREQ=1."
        ),
        "u2_hold_mm": 0.006520,
        "u2_knee_mm": 0.005000,
        "dt_step": 0.001,
        "hold_increments": 100,
        "expected_max_d_offline": 0.50730,
        "expected_rf2_kN_offline": 0.825830,
        "src_dc_dir": PKG_BASE / "P2_case4_exp5_r1_seven_hole_v2_entryq/dc",
        "src_dc_manifest": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC_MANIFEST.json",
        "src_dc_deck": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2.inp",
        "src_solve_dir": PKG_BASE / "P2_case4_exp5_r1_seven_hole_v2_entryq/solve",
        "src_solve_manifest": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_MANIFEST.json",
        "dst_root": PKG_BASE / "P2_case4_exp5_r1_seven_hole_v3_entryq",
        "deck_filename": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3.inp",
        "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR_V3",
        "transform": lambda s: _replace_steps_with_hold_step1(
            s, "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2", "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3",
            "RAMP_HOLD_C4_V3", 0.006520, 0.005000, 0.001, 1.0e-11, 6000,
        ),
        "mode": "FRESH",
        "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
        "d_lb_digest": "FFFFFFBC7BFFFFFF",
        "conn_digest": "2045CD942DCF9FB5",
        "nphys": 2566,
        "nnode": 2688,
        "dc": {
            "trust_const": "LANE_B_P2_CASE4_7HOLE_V3_ENTRYQ_DC_CONTRACT_ID",
            "contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC_MANIFEST.json",
            "batch_name": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC",
            "operation_id": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE_V3_EQ_DC",
            "job_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC",
            "pbs": "submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_dc",
            "attempt_id": "pk_c4_exp5r1_sevenhole_donor_v3_eq_dc-0001",
            "auth_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC-0001",
            "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_v3_eq_dc_",
            "walltime_hours": 1,
            "ssh_guard_var": "$isLaneBC4V3EqDcUpload",
        },
        "solve": {
            "contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_MANIFEST.json",
            "batch_name": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ",
            "operation_id": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE_V3_EQ_SOLVE",
            "job_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ",
            "pbs": "submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_solve",
            "attempt_id": "pk_c4_exp5r1_sevenhole_donor_v3_eq-0001",
            "auth_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ-0001",
            "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_v3_eq_",
            "walltime_hours": 4,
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
    campaign_id = str(src_man["campaign_id"]).replace("V5", "V6").replace("V2", "V3")
    if "HOLD" not in campaign_id:
        campaign_id = campaign_id + "_HOLD_EQ"

    spec = {
        "mode": pair["mode"],
        "oldjob": None,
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

    man = json.loads(json.dumps(src_man))
    for stale_k in ("reuses_authenticated_stage1_dc", "supersedes_pre_qsub_aborted_v3_solve", "supersedes_failed_dc_job", "supersedes_stalled_normal_imfdfkmq_job"):
        man.pop(stale_k, None)
    man_path = dst_dir / sub["manifest_name"]
    man_rel_win = man_path.relative_to(REPO_ROOT).as_posix().replace("/", "\\")
    man["campaign_id"] = campaign_id
    man["batch_name"] = sub["batch_name"]
    man["operation_id"] = sub["operation_id"]
    man["g0_qualification_contract"] = sub["contract_id"]
    man["stage_job_name"] = sub["job_id"]
    man["remote_run_dir"] = sub["run_dir"]
    man["launched_deck_sha256"] = deck_sha_low.upper()
    man["attempt_id"] = sub["attempt_id"]
    man["auth_id"] = sub["auth_id"]
    man["reservation_id"] = sub["reservation_id"]
    man["remediation_note"] = pair["calibration_note"]
    man["hold_equilibration_design"] = {
        "u2_hold_mm": pair["u2_hold_mm"],
        "u2_knee_mm": pair["u2_knee_mm"],
        "dt_step": pair["dt_step"],
        "t_hold_start": 0.90,
        "hold_increments": pair["hold_increments"],
        "dat_n_phys_freq": 1,
        "step1_only": True,
        "expected_max_d_offline": pair["expected_max_d_offline"],
        "expected_rf2_kN_offline": pair["expected_rf2_kN_offline"],
        "calibration_note": pair["calibration_note"],
    }
    if is_dc:
        man["execution_authorization_status"] = "ISOLATED_HOLD_EQ_STAGE1_DC_CANDIDATE_PENDING_BRIDGE_REVIEW"
    else:
        assert predecessor_dc_meta is not None
        man["execution_authorization_status"] = "NON_EXECUTABLE_OFFLINE_HOLD_EQ_STAGE2_SOLVE_PENDING_DC_AND_REVIEW"
        man["predecessor_dc_job_id"] = predecessor_dc_meta["job_id"]
        man["predecessor_dc_manifest_sha256"] = predecessor_dc_meta["manifest_sha256"].lower()
    if "controller_entrypoint" in man:
        man["controller_entrypoint"] = (
            f"powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 -ManifestPath {man_rel_win}"
        )
    man["contract_summary"]["contract_files"] = {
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
    man["files"] = files_map

    dc_dat_name = f"{pair['dc']['job_id']}.dat"
    job_entry = man["jobs"][0]
    job_entry["id"] = sub["job_id"]
    job_entry["input"] = pair["deck_filename"]
    job_entry["datacheck"] = dc_dat_name
    job_entry["pbs"] = sub["pbs"]
    job_entry["command"] = cmd
    job_entry["command_sha256"] = cmd_sha
    job_entry["walltime_hours"] = int(sub["walltime_hours"])
    job_entry["queue"] = "entryq"
    job_entry["purpose"] = f"[{pair['key']}] {pair['calibration_note']}"

    write_lf(man_path, json.dumps(man, indent=2) + "\n")
    return {
        "key": pair["key"],
        "stage": 1 if is_dc else 2,
        "stage_kind": man["stage_kind"],
        "technical_stage": man["technical_stage"],
        "campaign_id": campaign_id,
        "trust_const": sub.get("trust_const"),
        "contract_id": sub["contract_id"],
        "job_id": sub["job_id"],
        "operation_id": sub["operation_id"],
        "attempt_id": sub["attempt_id"],
        "auth_id": sub["auth_id"],
        "reservation_id": sub["reservation_id"],
        "attempt_prefix": sub["attempt_prefix"],
        "run_dir": sub["run_dir"],
        "pbs": sub["pbs"],
        "pbs_sha256": pbs_sha_low.upper(),
        "command": job_entry["command"],
        "cb_exec_mode_sha256": exec_sha_low.upper(),
        "cb_attempt_auth_sha256": auth_sha_low.upper(),
        "deck_filename": pair["deck_filename"],
        "deck_sha256_upper": deck_sha_low.upper(),
        "deck_heading": pair["deck_heading"],
        "mesh_sha256": pair["mesh_sha256"],
        "d_lb_digest": pair["d_lb_digest"],
        "conn_digest": pair["conn_digest"],
        "nphys": pair["nphys"],
        "nnode": pair["nnode"],
        "walltime_hours": sub["walltime_hours"],
        "obst_txt_sha256": sha256_upper(dst_dir / "cb_obstacle_v1.txt"),
        "manifest_rel": man_path.relative_to(REPO_ROOT).as_posix(),
        "manifest_sha256": sha256_upper(man_path),
        "ssh_guard_var": sub.get("ssh_guard_var"),
        "u2_hold_mm": pair["u2_hold_mm"],
        "hold_increments": pair["hold_increments"],
    }


def patch_trust_root(src: str, dc_records: List[Dict[str, Any]]) -> str:
    const_adds = "".join(f'{r["trust_const"]} = "{r["contract_id"]}"\n' for r in dc_records)
    s = replace_exact(
        src,
        'P0_C1_R1_V5_ENTRYQ_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_SOLVE_EXACT_BINDING_V1"\n',
        'P0_C1_R1_V5_ENTRYQ_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_SOLVE_EXACT_BINDING_V1"\n' + const_adds,
        "trust_root Hold-Eq Stage-1 DC constants",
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
        entries.append(f"    {r['trust_const']}: {json.dumps(obj, indent=12)},")
    anchor = '            "predecessor_contract_id": "EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_DC_EXACT_BINDING_V1",\n            "abaqus_mode_flag": "interactive"\n},\n}'
    repl = '            "predecessor_contract_id": "EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_DC_EXACT_BINDING_V1",\n            "abaqus_mode_flag": "interactive"\n},\n' + "\n".join(entries) + "\n}"
    return replace_exact(s, anchor, repl, "trust_root G0_PROFILES Hold-Eq Stage-1 DC")


def patch_preflight(src: str, dc_records: List[Dict[str, Any]]) -> str:
    anchor = "    'EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_SOLVE_EXACT_BINDING_V1': {\"stage\": 2, \"job_kind\": \"SOLVE\", \"job\": \"PK_C1_C00_EXP5R1_DONOR_V5_EQ\", \"run_dir\": \"/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v5_entryq_solve\", \"uel_file\": \"f42_mixed_uel_committed_obstacle_exp_v5_r1.for\", \"uel_sha\": \"40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120\", \"manifest_sha\": \"E997F46F387284DA78A4616878268AFB97776764D1FA38E3D3A2E56D5F38CDBA\", \"pbs_sha\": \"E56A55B735A42E6ACCD45D341A23EF4302BF6AA247723149CDE154094774483D\", \"queue\": \"entryq\", \"walltime_hours\": 2, \"dc_contract_id\": \"EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_DC_EXACT_BINDING_V1\", \"dc_reservation_id\": \"RES-M1P0-C1-C00-EXP5R1-V5-EQ-DC-0001\", \"dc_job\": \"PK_C1_C00_EXP5R1_DONOR_V5_EQ_DC\", \"dc_run_dir\": \"/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v5_entryq_dc\", \"dc_manifest_sha\": \"4ED2F024882AF24C43331C03A15AD1335F62399F6B24B946F60983C5446593A3\", \"dc_attempt_prefix\": \"pk_c1_c00_exp5r1_donor_v5_eq_dc_\", \"deck_heading\": \"EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V5\"},\n}"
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
    return replace_exact(src, anchor, repl, "preflight Hold-Eq Stage-1 DC contracts")


def patch_guarded_ssh(src: str, dc_records: List[Dict[str, Any]]) -> str:
    anchor = "    $isP0C1V5EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v5_entryq_solve/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|PK_C1_C00_EXP5R1_DONOR_V5\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C1_C00_EXP5R1_DONOR_V5_EQ\\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V5_EQ_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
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
    s = replace_exact(src, anchor, anchor + "\n" + "\n".join(add_lines), "Invoke-GuardedSsh Hold-Eq DC regexes")
    cond_old = " -or $isP0C1V5EqSolveUpload)"
    cond_new = " -or $isP0C1V5EqSolveUpload -or " + " -or ".join(var_names) + ")"
    return replace_exact(s, cond_old, cond_new, "Invoke-GuardedSsh Hold-Eq DC boolean check")


def main() -> int:
    CAND_DIR.mkdir(parents=True, exist_ok=True)
    patches_dir = CAND_DIR / "patches"
    patches_dir.mkdir(parents=True, exist_ok=True)

    dc_records: List[Dict[str, Any]] = []
    chain_plan: List[Dict[str, Any]] = []
    for pair in PACKAGE_SPECS:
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
        "schema": "METHOD_C_HOLD_EQUILIBRATED_DONOR_STAGE1_CANDIDATE_V1",
        "prior_review_handoff": "HND-C22R-ADAPTINC-ENTRYQ-20261217-008",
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
    for c in chain_plan:
        print(
            f"CHAIN {c['key']}: DC={c['stage1_dc']['job_id']} ({c['stage1_dc']['manifest_sha256'][:12]}) "
            f"SOLVE={c['offline_stage2_solve']['job_id']} ({c['offline_stage2_solve']['manifest_sha256'][:12]}) "
            f"u2_hold={c['stage1_dc']['u2_hold_mm']:.6f} hold_incs={c['stage1_dc']['hold_increments']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
