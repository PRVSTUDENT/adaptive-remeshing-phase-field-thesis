#!/usr/bin/env python3
"""Build Case 4 Seven-Hole V7C donor package (HND-021 overnight job 3).

Cloned from V6 cosine (P2_case4_exp5_r2_seven_hole_v6_cosine_entryq) with:
  - u2_hold 0.006350 -> 0.006500 mm (target: donor crossing max_d >= 0.50; V6 terminal 0.49566)
  - Step-1 *STATIC dt 0.001 -> 0.0005 (finer near-peak increments; 2000 increments, INC=6000 unchanged)
  - same frozen EXP_V5_R2 UEL 3DCE168B..., same mesh (2688 nodes / 2466 elems), same gates/tolerances.
Usage: python build_c4_v7c_donor_package.py [--deploy-dc] [--deploy-solve]
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict

THIS_DIR = Path(__file__).resolve().parent
ROOT = THIS_DIR.parents[2]
for _p in (str(ROOT), str(THIS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_c2_c01_conforming_package as bc1  # noqa: E402

PKG_BASE = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
SRC = PKG_BASE / "P2_case4_exp5_r2_seven_hole_v6_cosine_entryq"
DST = PKG_BASE / "P2_case4_exp5_r2_seven_hole_v7c_entryq"
RECS_PATH = DST / "V7C_PACKAGE_RECORDS.json"

DECK = "PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C.inp"
DC_JOB = "PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_EQ_DC"
SV_JOB = "PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_EQ"
DC_MAN = f"M1_{DC_JOB}_MANIFEST.json"
SV_MAN = f"M1_{SV_JOB}_MANIFEST.json"
DC_PBS = f"submit_{DC_JOB}.pbs"
SV_PBS = f"submit_{SV_JOB}.pbs"
RUN_DC = "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v7c_entryq_dc"
RUN_SV = "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v7c_entryq_solve"
CAMPAIGN = "CROSSBENCH_EXP_V5_R2_P2_CASE4_7HOLE_HOLD_EQ_V7C"
DC_CONTRACT = "PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_ENTRYQ_DC_EXACT_BINDING_V1"
SV_CONTRACT = "PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_ENTRYQ_EXACT_BINDING_V1"
DC_TRUST = "LANE_B_P2_CASE4_7HOLE_V7C_DC_CONTRACT_ID"
SV_TRUST = "LANE_B_P2_CASE4_7HOLE_V7C_SOLVE_CONTRACT_ID"
DC_SSH = "$isLaneBC4V7CDcUpload"
SV_SSH = "$isLaneBC4V7CSolveUpload"
HEADING = "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C"
V6_DECK_SHA_UP = "7626FEC2F8CD14C56D111D520530575D65E2DB9D96E3983E6ED89C79E27234C7"

# ordered (longest / most specific first)
GLOBAL_REPS = [
    ("PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC", DC_JOB),
    ("PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ", SV_JOB),
    ("PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE.inp", DECK),
    ("PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE", "PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C"),
    ("PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_ENTRYQ_DC_EXACT_BINDING_V1", DC_CONTRACT),
    ("PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_ENTRYQ_EXACT_BINDING_V1", SV_CONTRACT),
    ("pk_c4_exp5r2_sevenhole_donor_v6_eq_dc_", "pk_c4_exp5r2_sevenhole_donor_v7c_eq_dc_"),
    ("pk_c4_exp5r2_sevenhole_donor_v6_eq_", "pk_c4_exp5r2_sevenhole_donor_v7c_eq_"),
    ("pk_c4_exp5r2_sevenhole_donor_v6_eq_dc-", "pk_c4_exp5r2_sevenhole_donor_v7c_eq_dc-"),
    ("pk_c4_exp5r2_sevenhole_donor_v6_eq-", "pk_c4_exp5r2_sevenhole_donor_v7c_eq-"),
    ("pk_c4_exp5r2_sevenhole_v6_eq_dc_", "pk_c4_exp5r2_sevenhole_v7c_eq_dc_"),
    ("pk_c4_exp5r2_sevenhole_v6_eq_", "pk_c4_exp5r2_sevenhole_v7c_eq_"),
    ("pk_c4_exp5r2_sevenhole_v6_eq_dc-", "pk_c4_exp5r2_sevenhole_v7c_eq_dc-"),
    ("pk_c4_exp5r2_sevenhole_v6_eq-", "pk_c4_exp5r2_sevenhole_v7c_eq-"),
    ("mode1_c4_exp5r2_sevenhole_v6_entryq_dc", "mode1_c4_exp5r2_sevenhole_v7c_entryq_dc"),
    ("mode1_c4_exp5r2_sevenhole_v6_entryq_solve", "mode1_c4_exp5r2_sevenhole_v7c_entryq_solve"),
    ("CROSSBENCH_EXP_V5_R2_P2_CASE4_7HOLE_HOLD_EQ_V6_COSINE", CAMPAIGN),
    ("CROSSBENCH_EXP_V5_R2_P2_CASE4_V6_EQ_DC", "CROSSBENCH_EXP_V5_R2_P2_CASE4_V7C_EQ_DC"),
    ("CROSSBENCH_EXP_V5_R2_P2_CASE4_V6_EQ_SOLVE", "CROSSBENCH_EXP_V5_R2_P2_CASE4_V7C_EQ_SOLVE"),
    ("RAMP_HOLD_C4_V6_COSINE", "RAMP_HOLD_C4_V7C_COSINE"),
    ("LANE_B_P2_CASE4_7HOLE_V6_COSINE_DC_CONTRACT_ID", DC_TRUST),
    ("LANE_B_P2_CASE4_7HOLE_V6_COSINE_SOLVE_CONTRACT_ID", SV_TRUST),
    ("isLaneBC4V6CosineDcUpload", "isLaneBC4V7CDcUpload"),
    ("isLaneBC4V6CosineSolveUpload", "isLaneBC4V7CSolveUpload"),
]


def _xform(text: str, deck_sha_low: str) -> str:
    for a, b in GLOBAL_REPS:
        text = text.replace(a, b)
    text = text.replace(V6_DECK_SHA_UP, deck_sha_low.upper())
    text = text.replace(V6_DECK_SHA_UP.lower(), deck_sha_low.lower())
    return text


def _sha_low(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().lower()


def _sha_up(p: Path) -> str:
    return _sha_low(p).upper()


def _write(p: Path, txt: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(txt.replace("\r\n", "\n").encode("utf-8"))


def build_package() -> Dict[str, Any]:
    v6_dc_man = json.loads((SRC / "dc" / "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC_MANIFEST.json").read_text(encoding="utf-8"))
    v6_sv_man = json.loads((SRC / "solve" / "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_MANIFEST.json").read_text(encoding="utf-8"))
    mesh_sha = v6_dc_man["canonical_mesh_sha256"]
    d_lb_digest = v6_dc_man["contract_summary"]["d_lb_digest"]
    conn_digest = v6_dc_man["contract_summary"]["conn_digest"]

    # --- deck ---
    v6_txt = (SRC / "solve" / "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE.inp").read_text(encoding="utf-8").replace("\r\n", "\n")
    v7c_txt = v6_txt
    reps = [
        ("** Job Label: PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE (OFFLINE CANDIDATE)",
         "** Job Label: PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C (HND-021 OVERNIGHT)"),
        ("EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE", HEADING),
        ("RAMP_HOLD_C4_V6_COSINE", "RAMP_HOLD_C4_V7C_COSINE"),
        ("N_RP, 2, 2, 0.006350", "N_RP, 2, 2, 0.006500"),
        ("0.001, 1.0, 1.0e-11, 0.001", "0.0005, 1.0, 1.0e-11, 0.0005"),
    ]
    for a, b in reps:
        c = v7c_txt.count(a)
        if c < 1:
            print("WARNING deck pattern not found:", a[:70])
        v7c_txt = v7c_txt.replace(a, b)
    for d in (DST / "dc", DST / "solve"):
        d.mkdir(parents=True, exist_ok=True)
        _write(d / DECK, v7c_txt)
    deck_low = _sha_low(DST / "dc" / DECK)
    deck_up = deck_low.upper()

    # --- copy shared files ---
    for fn in ("f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "job_notifications.sh", "n2_execution_guard.py",
               "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256",
               "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256",
               "cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256",
               "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC.pbs" if False else "job_notifications.sh"):
        src_p = SRC / "dc" / fn
        if src_p.is_file():
            shutil.copyfile(src_p, DST / "dc" / fn)
            shutil.copyfile(src_p, DST / "solve" / fn)
    # auth / exec / pbs texts are transformed from V6 (contain job identities + deck sha)
    for stage in ("dc", "solve"):
        import re as _re
        auth_txt = (SRC / stage / "cb_attempt_auth_v1.txt").read_text(encoding="utf-8").replace("\r\n", "\n")
        _write(DST / stage / "cb_attempt_auth_v1.txt", _xform(auth_txt, deck_low))
        auth_sha_low_new = _sha_low(DST / stage / "cb_attempt_auth_v1.txt")
        _write(DST / stage / "cb_attempt_auth_v1.sha256", auth_sha_low_new + "\n")
        exec_txt = (SRC / stage / "cb_exec_mode_v3.txt").read_text(encoding="utf-8").replace("\r\n", "\n")
        exec_new = _xform(exec_txt, deck_low)
        exec_new, n_sub = _re.subn(r"auth_sha256=[0-9A-Fa-f]{64}", f"auth_sha256={auth_sha_low_new.upper()}", exec_new)
        assert n_sub == 1, f"auth_sha256 substitution count={n_sub}"
        _write(DST / stage / "cb_exec_mode_v3.txt", exec_new)
        _write(DST / stage / "cb_exec_mode_v3.sha256", _sha_low(DST / stage / "cb_exec_mode_v3.txt") + "\n")
    for stage, pbs_name in (("dc", "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC.pbs"),
                            ("solve", "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ.pbs")):
        txt = (SRC / stage / pbs_name).read_text(encoding="utf-8").replace("\r\n", "\n")
        _write(DST / stage / (DC_PBS if stage == "dc" else SV_PBS), _xform(txt, deck_low))

    tracked_dc = [DECK, "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "job_notifications.sh", "n2_execution_guard.py",
                  DC_PBS, "cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256", "cb_attempt_auth_v1.txt",
                  "cb_attempt_auth_v1.sha256", "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256"]
    tracked_sv = [DECK, "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "job_notifications.sh", "n2_execution_guard.py",
                  SV_PBS, "cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256", "cb_attempt_auth_v1.txt",
                  "cb_attempt_auth_v1.sha256", "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256"]

    recs: Dict[str, Any] = {}
    dc_man_path = DST / "dc" / DC_MAN
    for stage, is_dc, man_path_out, tracked, contract, trust, run_dir, job, pbs, man_name in (
        ("dc", True, DST / "dc" / DC_MAN, tracked_dc, DC_CONTRACT, DC_TRUST, RUN_DC, DC_JOB, DC_PBS, DC_MAN),
        ("solve", False, DST / "solve" / SV_MAN, tracked_sv, SV_CONTRACT, SV_TRUST, RUN_SV, SV_JOB, SV_PBS, SV_MAN),
    ):
        st_dir = DST / stage
        files_map = {fn: _sha_low(st_dir / fn) for fn in tracked}
        src_man = v6_dc_man if is_dc else v6_sv_man
        man_txt = _xform(json.dumps(src_man), deck_low)
        man = json.loads(man_txt)
        cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entryq {run_dir}/{pbs}"'
        cmd_sha = hashlib.sha256(cmd.encode("utf-8")).hexdigest().lower()
        man["campaign_id"] = CAMPAIGN
        man["batch_name"] = (DC_JOB if is_dc else SV_JOB).replace("PK_", "M1_")
        man["g0_qualification_contract"] = contract
        man["stage_job_name"] = job
        man["stage_kind"] = "HOLD_DATACHECK" if is_dc else "DONOR_SOLVE"
        man["remote_run_dir"] = run_dir
        man["controller_entrypoint"] = (
            f"powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 "
            f"-ManifestPath {man_path_out.relative_to(ROOT).as_posix().replace('/', chr(92))}"
        )
        man["purpose"] = ("HND-021 overnight Case 4 Seven-Hole V7C donor: V6 C2 cosine ramp with u2_hold 0.006500 mm "
                          "and dt 0.0005 (finer near-peak increments) to cross max_d >= 0.50; unchanged UEL 3DCE168B.")
        man["launched_deck_sha256"] = deck_up
        man["deck_stats"]["inp_sha256"] = deck_low
        man["files"] = files_map
        man["contract_summary"]["contract_files"] = {
            k: files_map[k] for k in ("cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256",
                                      "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256",
                                      "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256")
        }
        man["jobs"][0]["id"] = job
        man["jobs"][0]["datacheck"] = f"{DC_JOB}.dat"
        man["jobs"][0]["input"] = DECK
        man["jobs"][0]["pbs"] = pbs
        man["jobs"][0]["command"] = cmd
        man["jobs"][0]["command_sha256"] = cmd_sha
        man["jobs"][0]["purpose"] = man["purpose"]
        if not is_dc:
            man["predecessor_dc_job_id"] = DC_JOB
            man["predecessor_dc_manifest_sha256"] = _sha_low(dc_man_path)
        _write(man_path_out, json.dumps(man, indent=2) + "\n")
        if is_dc:
            # dc manifest now exists; proceed to solve manifest afterwards in the same loop order
            pass
        recs[stage] = {
            "trust_const": trust,
            "contract_id": contract,
            "manifest_rel": man_path_out.relative_to(ROOT).as_posix(),
            "manifest_sha256": _sha_up(man_path_out),
            "technical_stage": "C1-2",
            "campaign_id": CAMPAIGN,
            "stage_kind": "HOLD_DATACHECK" if is_dc else "DONOR_SOLVE",
            "job_id": job,
            "operation_id": man["operation_id"],
            "attempt_id": man["attempt_id"],
            "auth_id": man["auth_id"],
            "reservation_id": man["reservation_id"],
            "run_dir": run_dir,
            "pbs": pbs,
            "pbs_sha256": _sha_up(st_dir / pbs),
            "command": cmd,
            "cb_exec_mode_sha256": _sha_up(st_dir / "cb_exec_mode_v3.txt"),
            "cb_attempt_auth_sha256": _sha_up(st_dir / "cb_attempt_auth_v1.txt"),
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": bc1.EXP_V5_R2_UEL_SHA,
            "uel_anchor_sha256": bc1.EXP_V5_R2_ANCHOR_SHA,
            "deck_filename": DECK,
            "deck_sha256_upper": deck_up,
            "deck_heading": HEADING,
            "mesh_sha256": mesh_sha,
            "d_lb_digest": d_lb_digest,
            "conn_digest": conn_digest,
            "nphys": 2566,
            "nnode": 2688,
            "walltime_hours": 1 if is_dc else 4,
            "attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v7c_eq_dc_" if is_dc else "pk_c4_exp5r2_sevenhole_donor_v7c_eq_",
            "ssh_guard_var": DC_SSH if is_dc else SV_SSH,
            "obst_txt_sha256": _sha_up(st_dir / "cb_obstacle_v1.txt"),
        }
    # NOTE: solve manifest written after dc manifest? Our loop order is dc then solve, so dc_man_path exists when solve is processed.
    RECS_PATH.write_text(json.dumps(recs, indent=2) + "\n", encoding="utf-8")
    print("BUILT V7C:", json.dumps({"deck_sha": deck_up, "dc_manifest": recs["dc"]["manifest_sha256"],
                                    "solve_manifest": recs["solve"]["manifest_sha256"]}))
    return recs


def main() -> int:
    recs = build_package()
    if "--deploy-dc" in sys.argv[1:]:
        h = bc1.deploy_stage_live(recs["dc"], is_stage2=False)
        print("DEPLOYED V7C DC:", json.dumps(h))
    if "--deploy-solve" in sys.argv[1:]:
        h = bc1.deploy_stage_live(recs["solve"], is_stage2=True, dc_rec=recs["dc"])
        print("DEPLOYED V7C SOLVE:", json.dumps(h))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
