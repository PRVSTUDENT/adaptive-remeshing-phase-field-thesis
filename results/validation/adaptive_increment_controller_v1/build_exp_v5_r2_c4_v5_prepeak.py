#!/usr/bin/env python3
"""Build isolated EXP_V5_R2 Case 4 Seven-Hole V5 pre-peak donor DC + SOLVE packages.

Per HND-017 review calibration against 1429624.mmaster02 (V4, true peak Inc 852 at
u2=0.00641577 mm, RF2=0.807447 kN, max_d crossed 0.50 at Inc 840 u2=0.006390 mm),
Case 4 V5 lowers u2_hold from 0.006520 mm to 0.006350 mm (0.0658 mm^-3 = 0.066 um
safely below peak) with knee u2=0.005000 mm at t=0.20, ramp t=0.20..0.90, and 100
constant-u2 hold increments t=0.90..1.00 (dt=0.001, INC=6000, LINE SEARCH=4).

Reuses verified EXP_V5_R2 UEL (3DCE168B..., anchor 22520AA4...) and V4 mesh/obstacle
contract (mesh_sha256 E5100FA0..., nphys=2566, nnode=2688, d_lb_digest FFFFFFBC7BFFFFFF,
conn_digest 2045CD942DCF9FB5) with 0 live controller edits and 0 PBS submissions.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
from typing import Any, Dict

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"

SRC_ROOT = PKG_BASE / "P2_case4_exp5_r2_seven_hole_v4_entryq"
DST_ROOT = PKG_BASE / "P2_case4_exp5_r2_seven_hole_v5_entryq"

EXP_V5_R2_UEL = "f42_mixed_uel_committed_obstacle_exp_v5_r2.for"
EXP_V5_R2_UEL_SHA = "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35"
EXP_V5_R2_ANCHOR_SHA = "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111"
FROZEN_UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"

_R2P_SPEC = importlib.util.spec_from_file_location("build_exp_v5_r2_c2_pilot", THIS_DIR / "build_exp_v5_r2_c2_pilot.py")
_R2P = importlib.util.module_from_spec(_R2P_SPEC)
assert _R2P_SPEC.loader is not None
_R2P_SPEC.loader.exec_module(_R2P)

sha256_lower = _R2P.sha256_lower
sha256_upper = _R2P.sha256_upper
write_lf = _R2P.write_lf
write_contract_pair = _R2P.write_contract_pair
replace_exact = _R2P.replace_exact
build_r2_auth_txt = _R2P.build_r2_auth_txt
build_r2_exec_mode_txt = _R2P.build_r2_exec_mode_txt
build_r2_pbs = _R2P.build_r2_pbs

U2_HOLD_MM = 0.006350
U2_KNEE_MM = 0.005000
KNEE_RATIO = U2_KNEE_MM / U2_HOLD_MM  # 0.7874015748031497

CASE4_V5_SPEC: Dict[str, Any] = {
    "key": "P2_CASE4_V5_R2_HOLD",
    "campaign_id": "CROSSBENCH_EXP_V5_R2_P2_CASE4_7HOLE_HOLD_EQ_V5",
    "hypothesis": (
        "Pre-peak calibration on Case 4 Seven-Hole EXP_V5_R2: lower u2_hold from 0.006520 mm (post-peak RF2=0.5571 kN "
        "in 1429624 vs true peak Inc 852 u2=0.00641577 mm, RF2=0.8074 kN) to u2_hold=0.006350 mm with 100 hold incs "
        "(dt=0.001, LINE SEARCH=4) to capture a pre-peak equilibrated Seven-Hole donor."
    ),
    "u2_hold_mm": U2_HOLD_MM,
    "u2_knee_mm": U2_KNEE_MM,
    "hold_increments": 100,
    "src_label": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4",
    "new_label": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5",
    "deck_filename": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5.inp",
    "deck_heading": "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V5",
    "mode": "FRESH",
    "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
    "d_lb_digest": "FFFFFFBC7BFFFFFF",
    "conn_digest": "2045CD942DCF9FB5",
    "nphys": 2566,
    "nnode": 2688,
    "dc": {
        "trust_const": "LANE_B_P2_CASE4_7HOLE_V5_R2_ENTRYQ_DC_CONTRACT_ID",
        "contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_ENTRYQ_DC_EXACT_BINDING_V1",
        "manifest_name": "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC_MANIFEST.json",
        "batch_name": "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC",
        "operation_id": "CROSSBENCH_EXP_V5_R2_P2_CASE4_V5_EQ_DC",
        "job_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC",
        "pbs": "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC.pbs",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v5_entryq_dc",
        "attempt_id": "pk_c4_exp5r2_sevenhole_v5_eq_dc-0001",
        "auth_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC-AUTH-0001",
        "reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC-0001",
        "attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v5_eq_dc_",
        "walltime_hours": 1,
        "ssh_guard_var": "$isLaneBC4V5R2EqDcUpload",
    },
    "solve": {
        "trust_const": "LANE_B_P2_CASE4_7HOLE_V5_R2_ENTRYQ_SOLVE_CONTRACT_ID",
        "contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_ENTRYQ_EXACT_BINDING_V1",
        "manifest_name": "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_MANIFEST.json",
        "batch_name": "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ",
        "operation_id": "CROSSBENCH_EXP_V5_R2_P2_CASE4_V5_EQ_SOLVE",
        "job_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ",
        "pbs": "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ.pbs",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v5_entryq_solve",
        "attempt_id": "pk_c4_exp5r2_sevenhole_v5_eq-0001",
        "auth_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ-AUTH-0001",
        "reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ-0001",
        "attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v5_eq_",
        "walltime_hours": 4,
        "stage_kind": "DONOR_SOLVE",
        "ssh_guard_var": "$isLaneBC4V5R2EqSolveUpload",
    },
}


def build_v5_deck_from_v4(v4_text: str) -> str:
    txt = replace_exact(
        v4_text,
        f"** Job Label: {CASE4_V5_SPEC['src_label']}\n",
        f"** Job Label: {CASE4_V5_SPEC['new_label']}\n",
        "C4 V5 job label",
    )
    txt = replace_exact(
        txt,
        f"EXP_V5_R2 Method C {CASE4_V5_SPEC['src_label']}\n",
        f"EXP_V5_R2 Method C {CASE4_V5_SPEC['new_label']}\n",
        "C4 V5 heading",
    )
    txt = replace_exact(
        txt,
        "*AMPLITUDE, NAME=RAMP_HOLD_C4_V3\n0.0, 0.0, 0.20, 0.7668711656441718, 0.90, 1.0, 1.0, 1.0\n",
        f"*AMPLITUDE, NAME=RAMP_HOLD_C4_V5\n0.0, 0.0, 0.20, {KNEE_RATIO:.16f}, 0.90, 1.0, 1.0, 1.0\n",
        "C4 V5 amplitude",
    )
    txt = replace_exact(
        txt,
        "*BOUNDARY, AMPLITUDE=RAMP_HOLD_C4_V3\nN_RP, 2, 2, 0.006520\n",
        f"*BOUNDARY, AMPLITUDE=RAMP_HOLD_C4_V5\nN_RP, 2, 2, {U2_HOLD_MM:.6f}\n",
        "C4 V5 RP displacement",
    )
    return txt


def build_stage(is_dc: bool, predecessor_dc_meta: Dict[str, Any] | None = None) -> Dict[str, Any]:
    sub = CASE4_V5_SPEC["dc"] if is_dc else CASE4_V5_SPEC["solve"]
    src_dir = SRC_ROOT / ("dc" if is_dc else "solve")
    dst_dir = DST_ROOT / ("dc" if is_dc else "solve")
    dst_dir.mkdir(parents=True, exist_ok=True)

    for fn in ("job_notifications.sh", "n2_execution_guard.py", EXP_V5_R2_UEL, "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256"):
        shutil.copyfile(src_dir / fn, dst_dir / fn)
        assert sha256_lower(src_dir / fn) == sha256_lower(dst_dir / fn)
    assert sha256_upper(dst_dir / EXP_V5_R2_UEL) == EXP_V5_R2_UEL_SHA

    v4_deck = (src_dir / "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4.inp").read_text(encoding="utf-8").replace("\r\n", "\n")
    v5_deck = build_v5_deck_from_v4(v4_deck)
    write_lf(dst_dir / CASE4_V5_SPEC["deck_filename"], v5_deck)
    deck_sha_low = sha256_lower(dst_dir / CASE4_V5_SPEC["deck_filename"])

    spec = {
        "mode": CASE4_V5_SPEC["mode"],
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
        "deck_filename": CASE4_V5_SPEC["deck_filename"],
        "deck_sha256": deck_sha_low,
        "nphys": CASE4_V5_SPEC["nphys"],
        "nnode": CASE4_V5_SPEC["nnode"],
        "mesh_sha256": CASE4_V5_SPEC["mesh_sha256"],
    }

    auth_txt = build_r2_auth_txt(spec, CASE4_V5_SPEC["campaign_id"], EXP_V5_R2_UEL_SHA, EXP_V5_R2_ANCHOR_SHA)
    auth_sha_low, auth_sha_sig = write_contract_pair(dst_dir, "cb_attempt_auth_v1", auth_txt)
    exec_txt = build_r2_exec_mode_txt(spec, CASE4_V5_SPEC["campaign_id"], auth_sha_low.upper(), EXP_V5_R2_UEL_SHA, EXP_V5_R2_ANCHOR_SHA)
    exec_sha_low, exec_sha_sig = write_contract_pair(dst_dir, "cb_exec_mode_v3", exec_txt)

    pbs_path = dst_dir / sub["pbs"]
    write_lf(pbs_path, build_r2_pbs(spec, EXP_V5_R2_UEL, EXP_V5_R2_UEL_SHA))
    pbs_sha_low = sha256_lower(pbs_path)

    obst_low = sha256_lower(dst_dir / "cb_obstacle_v1.txt")
    obst_sig_low = sha256_lower(dst_dir / "cb_obstacle_v1.sha256")
    files_map = {
        CASE4_V5_SPEC["deck_filename"]: deck_sha_low,
        EXP_V5_R2_UEL: EXP_V5_R2_UEL_SHA.lower(),
        "job_notifications.sh": sha256_lower(dst_dir / "job_notifications.sh"),
        "n2_execution_guard.py": sha256_lower(dst_dir / "n2_execution_guard.py"),
        sub["pbs"]: pbs_sha_low,
        "cb_exec_mode_v3.txt": exec_sha_low,
        "cb_exec_mode_v3.sha256": exec_sha_sig,
        "cb_attempt_auth_v1.txt": auth_sha_low,
        "cb_attempt_auth_v1.sha256": auth_sha_sig,
        "cb_obstacle_v1.txt": obst_low,
        "cb_obstacle_v1.sha256": obst_sig_low,
    }

    src_man_name = (
        "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC_MANIFEST.json"
        if is_dc
        else "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_MANIFEST.json"
    )
    man = json.loads((src_dir / src_man_name).read_text(encoding="utf-8"))
    cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entryq {sub["run_dir"]}/{sub["pbs"]}"'
    cmd_sha = hashlib.sha256(cmd.encode("utf-8")).hexdigest().lower()

    man_path = dst_dir / sub["manifest_name"]
    man_rel_win = man_path.relative_to(REPO_ROOT).as_posix().replace("/", "\\")
    man["campaign_id"] = CASE4_V5_SPEC["campaign_id"]
    man["batch_name"] = sub["batch_name"]
    man["operation_id"] = sub["operation_id"]
    man["g0_qualification_contract"] = sub["contract_id"]
    man["stage_job_name"] = sub["job_id"]
    man["remote_run_dir"] = sub["run_dir"]
    man["uel_sha256"] = EXP_V5_R2_UEL_SHA
    man["uel_content_anchor_sha256"] = EXP_V5_R2_ANCHOR_SHA
    man["launched_deck_sha256"] = deck_sha_low.upper()
    man["attempt_id"] = sub["attempt_id"]
    man["auth_id"] = sub["auth_id"]
    man["reservation_id"] = sub["reservation_id"]
    man["purpose"] = CASE4_V5_SPEC["hypothesis"]
    man["remediation_note"] = CASE4_V5_SPEC["hypothesis"]
    man["hold_equilibration_design"] = {
        "u2_hold_mm": U2_HOLD_MM,
        "u2_knee_mm": U2_KNEE_MM,
        "knee_ratio": KNEE_RATIO,
        "dt_step": 0.001,
        "t_hold_start": 0.90,
        "hold_increments": 100,
        "dat_n_phys_freq": 1,
        "step1_only": True,
        "reference_v4_job_1429624_peak": {
            "inc": 852,
            "u2_mm": 0.0064157714,
            "rf2_kN": 0.80744692,
            "max_u3_over_0p50_inc": 840,
            "max_u3_over_0p50_u2_mm": 0.0063900571,
        },
        "pre_peak_margin_mm": round(0.0064157714 - U2_HOLD_MM, 7),
    }
    if "deck_stats" in man and isinstance(man["deck_stats"], dict):
        man["deck_stats"]["inp_sha256"] = deck_sha_low
    if is_dc:
        man["execution_authorization_status"] = "ISOLATED_EXP_V5_R2_STAGE1_DC_CANDIDATE_PENDING_BRIDGE_REVIEW"
    else:
        assert predecessor_dc_meta is not None
        man["execution_authorization_status"] = "NON_EXECUTABLE_OFFLINE_EXP_V5_R2_STAGE2_SOLVE_PENDING_DC_PASS"
        man["predecessor_dc_job_id"] = predecessor_dc_meta["job_id"]
        man["predecessor_dc_manifest_sha256"] = predecessor_dc_meta["manifest_sha256"].lower()
    if "controller_entrypoint" in man:
        man["controller_entrypoint"] = (
            f"powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 -ManifestPath {man_rel_win}"
        )
    man["contract_summary"]["contract_files"] = {
        k: files_map[k]
        for k in (
            "cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256",
            "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256",
            "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256",
        )
    }
    man["files"] = files_map

    job_entry = man["jobs"][0]
    job_entry["id"] = sub["job_id"]
    job_entry["input"] = CASE4_V5_SPEC["deck_filename"]
    job_entry["user_subroutine"] = EXP_V5_R2_UEL
    job_entry["datacheck"] = f"{CASE4_V5_SPEC['dc']['job_id']}.dat"
    job_entry["pbs"] = sub["pbs"]
    job_entry["command"] = cmd
    job_entry["command_sha256"] = cmd_sha
    job_entry["walltime_hours"] = int(sub["walltime_hours"])
    job_entry["queue"] = "entryq"
    job_entry["purpose"] = f"[{CASE4_V5_SPEC['key']}] {CASE4_V5_SPEC['hypothesis']}"

    write_lf(man_path, json.dumps(man, indent=2) + "\n")
    return {
        "key": CASE4_V5_SPEC["key"],
        "stage": 1 if is_dc else 2,
        "stage_kind": man["stage_kind"],
        "technical_stage": man["technical_stage"],
        "campaign_id": CASE4_V5_SPEC["campaign_id"],
        "trust_const": sub["trust_const"],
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
        "uel_filename": EXP_V5_R2_UEL,
        "uel_sha256": EXP_V5_R2_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R2_ANCHOR_SHA,
        "deck_filename": CASE4_V5_SPEC["deck_filename"],
        "deck_sha256_upper": deck_sha_low.upper(),
        "deck_heading": CASE4_V5_SPEC["deck_heading"],
        "mesh_sha256": CASE4_V5_SPEC["mesh_sha256"],
        "d_lb_digest": CASE4_V5_SPEC["d_lb_digest"],
        "conn_digest": CASE4_V5_SPEC["conn_digest"],
        "nphys": CASE4_V5_SPEC["nphys"],
        "nnode": CASE4_V5_SPEC["nnode"],
        "walltime_hours": sub["walltime_hours"],
        "obst_txt_sha256": obst_low.upper(),
        "manifest_rel": man_path.relative_to(REPO_ROOT).as_posix(),
        "manifest_sha256": sha256_upper(man_path),
        "ssh_guard_var": sub["ssh_guard_var"],
        "u2_hold_mm": U2_HOLD_MM,
        "hold_increments": 100,
    }


def main() -> int:
    dc_meta = build_stage(is_dc=True)
    solve_meta = build_stage(is_dc=False, predecessor_dc_meta=dc_meta)
    summary = {
        "schema": "METHOD_C_EXP_V5_R2_CASE4_V5_PREPEAK_PACKAGES_V1",
        "frozen_uel_sha256": FROZEN_UEL_SHA,
        "exp_v5_r2_uel_sha256": EXP_V5_R2_UEL_SHA,
        "stage1_dc": dc_meta,
        "offline_stage2_solve": solve_meta,
    }
    out = DST_ROOT / "PACKAGE_BUILD_SUMMARY.json"
    write_lf(out, json.dumps(summary, indent=2) + "\n")
    print(f"CASE4_V5_DC={dc_meta['job_id']} ({dc_meta['manifest_sha256'][:12]}) deck={dc_meta['deck_sha256_upper'][:12]}")
    print(f"CASE4_V5_SOLVE={solve_meta['job_id']} ({solve_meta['manifest_sha256'][:12]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
