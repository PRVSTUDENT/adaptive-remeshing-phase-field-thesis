#!/usr/bin/env python3
"""Build HND-020 Approved Follow-up Execution Packages:
1. Case 4 Seven-Hole V6 Smooth C2 Cosine Donor (P2_case4_exp5_r2_seven_hole_v6_cosine_entryq)
2. Case 2 Cycle-1 (1.25x Conforming T3 Cavity, 0.005501->0.005650 mm) (P1_case2_c01_exp5_r2_r125_u0055_entryq)
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import sys
from typing import Any, Dict, List, Set

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
for _p in (str(REPO_ROOT), str(THIS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_c2_c01_conforming_package as bc1  # noqa: E402
import conforming_green_refiner as cgr  # noqa: E402
import isolated_case2_integrated_multicycle_pilot as pilot  # noqa: E402
import offline_ratio_sweep_2_15_125 as r2s  # noqa: E402
import offline_solver_harness as osh  # noqa: E402


def _sha256_lower(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().lower()


def _sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def _write_lf(p: Path, txt: str) -> None:
    p.write_bytes(txt.replace("\r\n", "\n").encode("utf-8"))


def build_c4_v6_cosine_packages() -> Dict[str, Any]:
    v5_root = PKG_BASE / "P2_case4_exp5_r2_seven_hole_v5_entryq"
    v6_root = PKG_BASE / "P2_case4_exp5_r2_seven_hole_v6_cosine_entryq"
    src_dc = v5_root / "dc"
    src_sv = v5_root / "solve"
    dst_dc = v6_root / "dc"
    dst_sv = v6_root / "solve"
    dst_dc.mkdir(parents=True, exist_ok=True)
    dst_sv.mkdir(parents=True, exist_ok=True)

    inp_dc = dst_dc / "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE.inp"
    assert inp_dc.is_file(), f"Missing {inp_dc}"
    inp_sv = dst_sv / "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE.inp"
    shutil.copyfile(inp_dc, inp_sv)
    deck_sha_low = _sha256_lower(inp_dc)
    deck_sha_up = deck_sha_low.upper()

    for fn in (
        "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
        "job_notifications.sh",
        "n2_execution_guard.py",
        "cb_obstacle_v1.txt",
        "cb_obstacle_v1.sha256",
    ):
        shutil.copyfile(src_dc / fn, dst_dc / fn)
        shutil.copyfile(src_sv / fn, dst_sv / fn)

    v5_dc_man = json.loads((src_dc / "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC_MANIFEST.json").read_text(encoding="utf-8"))
    v5_sv_man = json.loads((src_sv / "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_MANIFEST.json").read_text(encoding="utf-8"))

    mesh_sha = v5_dc_man["canonical_mesh_sha256"]
    d_lb_digest = v5_dc_man["contract_summary"]["d_lb_digest"]
    conn_digest = v5_dc_man["contract_summary"]["conn_digest"]
    campaign_id = "CROSSBENCH_EXP_V5_R2_P2_CASE4_7HOLE_HOLD_EQ_V6_COSINE"
    hypothesis = (
        "HND-020 approved Case 4 Seven-Hole V6 smooth C2 cosine-blended ramp "
        "(0 -> 0.006350 mm at t=0.90, hold 0.90..1.0) eliminating G_CKPT_06 knee/hold spikes (< 1e-7 kN*mm offline) "
        "using unchanged EXP_V5_R2 UEL 3DCE168B... and frozen gate thresholds."
    )

    specs = {
        "dc": {
            "trust_const": "LANE_B_P2_CASE4_7HOLE_V6_COSINE_DC_CONTRACT_ID",
            "contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC_MANIFEST.json",
            "batch_name": "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC",
            "operation_id": "CROSSBENCH_EXP_V5_R2_P2_CASE4_V6_EQ_DC",
            "job_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC",
            "pbs": "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v6_entryq_dc",
            "attempt_id": "pk_c4_exp5r2_sevenhole_v6_eq_dc-0001",
            "auth_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC-0001",
            "attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v6_eq_dc_",
            "walltime_hours": 1,
            "technical_stage": "C1-2",
            "stage_kind": "HOLD_DATACHECK",
            "ssh_guard_var": "$isLaneBC4V6CosineDcUpload",
        },
        "solve": {
            "trust_const": "LANE_B_P2_CASE4_7HOLE_V6_COSINE_SOLVE_CONTRACT_ID",
            "contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_ENTRYQ_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_MANIFEST.json",
            "batch_name": "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ",
            "operation_id": "CROSSBENCH_EXP_V5_R2_P2_CASE4_V6_EQ_SOLVE",
            "job_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ",
            "pbs": "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v6_entryq_solve",
            "attempt_id": "pk_c4_exp5r2_sevenhole_v6_eq-0001",
            "auth_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ-0001",
            "attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v6_eq_",
            "walltime_hours": 4,
            "technical_stage": "C1-2",
            "stage_kind": "DONOR_SOLVE",
            "ssh_guard_var": "$isLaneBC4V6CosineSolveUpload",
        },
    }

    recs: Dict[str, Any] = {}
    for stage in ("dc", "solve"):
        is_dc = stage == "dc"
        dst_dir = dst_dc if is_dc else dst_sv
        sub = specs[stage]
        auth_txt = (
            f"A6ATTEMPTAUTH v1\nauth_id={sub['auth_id']}\nattempt={sub['attempt_id']}\n"
            f"campaign={campaign_id}\noperation={sub['operation_id']}\njob={sub['job_id']}\n"
            f"pred=NONE\npred_reservation=NONE\nuel_sha256={bc1.EXP_V5_R2_UEL_SHA}\n"
            f"uel_anchor_sha256={bc1.EXP_V5_R2_ANCHOR_SHA}\ndeck_sha256={deck_sha_up}\n"
            f"mesh_sha256={mesh_sha}\nhold_step=0\nhold_inc=0\nsnapshot_sha256=NONE\n"
            f"receipt_sha256=NONE\nschema=A6CBSTATE_v3\nmode=FRESH\nENDOFAUTH\n"
        )
        _write_lf(dst_dir / "cb_attempt_auth_v1.txt", auth_txt)
        auth_sha_low = _sha256_lower(dst_dir / "cb_attempt_auth_v1.txt")
        _write_lf(dst_dir / "cb_attempt_auth_v1.sha256", auth_sha_low + "\n")

        exec_txt = (
            f"A6EXECMODE v3\nmode=FRESH\njob={sub['job_id']}\npred=NONE\nnphys=2566\npred_dir=NONE\n"
            f"campaign={campaign_id}\noperation={sub['operation_id']}\nuel_sha256={bc1.EXP_V5_R2_UEL_SHA}\n"
            f"uel_anchor_sha256={bc1.EXP_V5_R2_ANCHOR_SHA}\ndeck_sha256={deck_sha_up}\nmesh_sha256={mesh_sha}\n"
            f"pred_reservation=NONE\nhold_step=0\nhold_inc=0\nsnapshot_sha256=NONE\nreceipt_sha256=NONE\n"
            f"schema=A6CBSTATE_v3\nmarker_bytes=4\nattempt={sub['attempt_id']}\n"
            f"auth_sha256={auth_sha_low.upper()}\nauth_digest_file=cb_attempt_auth_v1.sha256\n"
        )
        _write_lf(dst_dir / "cb_exec_mode_v3.txt", exec_txt)
        _write_lf(dst_dir / "cb_exec_mode_v3.sha256", _sha256_lower(dst_dir / "cb_exec_mode_v3.txt") + "\n")

        src_pbs = (src_dc / "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC.pbs" if is_dc else src_sv / "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ.pbs").read_text(encoding="utf-8")
        pbs_txt = (
            src_pbs
            .replace("PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC", specs["dc"]["job_id"])
            .replace("PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ", specs["solve"]["job_id"])
            .replace("pk_c4_exp5r2_sevenhole_donor_v5_eq_dc_", specs["dc"]["attempt_prefix"])
            .replace("pk_c4_exp5r2_sevenhole_donor_v5_eq_", specs["solve"]["attempt_prefix"])
            .replace("mode1_c4_exp5r2_sevenhole_v5_entryq_dc", "mode1_c4_exp5r2_sevenhole_v6_entryq_dc")
            .replace("mode1_c4_exp5r2_sevenhole_v5_entryq_solve", "mode1_c4_exp5r2_sevenhole_v6_entryq_solve")
            .replace("PK_C4_EXP5R2_SEVENHOLE_DONOR_V5.inp", "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE.inp")
            .replace("F528B89A2964E8A787F29EE7BA5BDB55E4D2871B07A089EAC92E58A04742E778", deck_sha_up)
        )
        _write_lf(dst_dir / sub["pbs"], pbs_txt)

        tracked = [
            "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE.inp",
            "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "job_notifications.sh",
            "n2_execution_guard.py",
            sub["pbs"],
            "cb_exec_mode_v3.txt",
            "cb_exec_mode_v3.sha256",
            "cb_attempt_auth_v1.txt",
            "cb_attempt_auth_v1.sha256",
            "cb_obstacle_v1.txt",
            "cb_obstacle_v1.sha256",
        ]
        files_map = {fn: _sha256_lower(dst_dir / fn) for fn in tracked}
        man = json.loads(json.dumps(v5_dc_man if is_dc else v5_sv_man))
        man_path = dst_dir / sub["manifest_name"]
        man_rel_win = man_path.relative_to(REPO_ROOT).as_posix().replace("/", "\\")
        cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entryq {sub["run_dir"]}/{sub["pbs"]}"'
        cmd_sha = hashlib.sha256(cmd.encode("utf-8")).hexdigest().lower()

        man["campaign_id"] = campaign_id
        man["batch_name"] = sub["batch_name"]
        man["operation_id"] = sub["operation_id"]
        man["g0_qualification_contract"] = sub["contract_id"]
        man["stage_job_name"] = sub["job_id"]
        man["stage_kind"] = sub["stage_kind"]
        man["remote_run_dir"] = sub["run_dir"]
        man["controller_entrypoint"] = f"powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 -ManifestPath {man_rel_win}"
        man["purpose"] = hypothesis
        man["launched_deck_sha256"] = deck_sha_up
        man["attempt_id"] = sub["attempt_id"]
        man["auth_id"] = sub["auth_id"]
        man["reservation_id"] = sub["reservation_id"]
        man["deck_stats"]["inp_sha256"] = deck_sha_low
        man["contract_summary"]["contract_files"] = {
            k: files_map[k]
            for k in ("cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256", "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256", "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256")
        }
        man["files"] = files_map
        man["jobs"][0]["id"] = sub["job_id"]
        man["jobs"][0]["datacheck"] = f"{specs['dc']['job_id']}.dat"
        man["jobs"][0]["input"] = "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE.inp"
        man["jobs"][0]["pbs"] = sub["pbs"]
        man["jobs"][0]["command"] = cmd
        man["jobs"][0]["command_sha256"] = cmd_sha
        man["jobs"][0]["purpose"] = hypothesis
        if not is_dc:
            man["predecessor_dc_job_id"] = specs["dc"]["job_id"]
            man["predecessor_dc_manifest_sha256"] = _sha256_lower(dst_dc / specs["dc"]["manifest_name"])
        _write_lf(man_path, json.dumps(man, indent=2) + "\n")

        recs[stage] = {
            **sub,
            "campaign_id": campaign_id,
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": bc1.EXP_V5_R2_UEL_SHA,
            "uel_anchor_sha256": bc1.EXP_V5_R2_ANCHOR_SHA,
            "deck_filename": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE.inp",
            "deck_sha256_upper": deck_sha_up,
            "deck_heading": "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE",
            "manifest_rel": str(man_path.relative_to(REPO_ROOT).as_posix()),
            "manifest_sha256": _sha256_upper(man_path),
            "pbs_sha256": _sha256_upper(dst_dir / sub["pbs"]),
            "command": cmd,
            "cb_exec_mode_sha256": _sha256_upper(dst_dir / "cb_exec_mode_v3.txt"),
            "cb_attempt_auth_sha256": _sha256_upper(dst_dir / "cb_attempt_auth_v1.txt"),
            "obst_txt_sha256": _sha256_upper(dst_dir / "cb_obstacle_v1.txt"),
            "mesh_sha256": mesh_sha,
            "d_lb_digest": d_lb_digest,
            "conn_digest": conn_digest,
            "nphys": 2566,
            "nnode": 2688,
        }
    return recs


def build_c2_c01_r125_packages(nols_step2: bool = False) -> Dict[str, Any]:
    donor_state, donor_meta = pilot.load_causal_1429595_inc190(
        pilot.C2_V4_SOLVE_DIR / "PK_C2_C00_EXP5R2_DONOR_V4.inp", pilot.EV_1429595_DIR
    )
    m0 = donor_state.mesh
    cav_eids: Set[int] = set()
    for eid, conn in list(m0.quads.items()) + list(m0.tris.items()):
        cx = sum(m0.nodes[n][0] for n in conn) / len(conn)
        cy = sum(m0.nodes[n][1] for n in conn) / len(conn)
        if 0.50 <= cx <= 0.58 and 0.45 <= cy <= 0.55:
            cav_eids.add(eid)

    ref_cav = r2s.build_ratio_cavity_mesh(donor_state, cav_eids, ratio=1.25)
    assert ref_cav["conformity"]["conforming_q4_t3"]
    assert ref_cav["conformity"]["hanging_ties"] == 0
    circles = r2s.hsm.detect_circular_hole_boundaries(ref_cav["nodes"], ref_cav["quads"], ref_cav["tris"], slit_y=0.50, slit_a0=0.50)
    hole_checks = []
    for c in circles:
        min_r = min((v[0] - c["cx"]) ** 2 + (v[1] - c["cy"]) ** 2 for v in ref_cav["nodes"].values()) ** 0.5
        hole_checks.append({
            "cx": c["cx"], "cy": c["cy"], "r": c["r"],
            "min_node_radius_mm": min_r, "hole_interior_untouched": min_r >= c["r"] - 1.0e-7,
        })
    assert hole_checks and all(h["hole_interior_untouched"] for h in hole_checks)
    ref_cav["green_q4_split_count"] = 0
    ref_cav["green_t3_split_count"] = int(ref_cav["n_cav_tris"])
    ref_cav["hole_checks"] = hole_checks

    tr_state, tr_mech = cgr.transfer_donor_state_to_conforming_mesh(donor_state, ref_cav)
    tr_state.remesh_cycle = 1

    # Quick offline SP verification
    sp_res = osh.RealMixedReeqBackend().solve_fixed_load_reequilibration(tr_state.clone())
    if nols_step2:
        pkg_dir = "P1_case2_c01_exp5_r2_r125_nols_u0055_entryq"
        job_base = "PK_C2_C01_R125_NOLS_U0055"
        run_base = "/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_nols_u0055"
        dc_t = "LANE_B_P1_CASE2_C01_R125_NOLS_U0055_DC_CONTRACT_ID"
        sv_t = "LANE_B_P1_CASE2_C01_R125_NOLS_U0055_SOLVE_CONTRACT_ID"
        dc_s = "$isLaneBC2C01R125NolsDcUpload"
        sv_s = "$isLaneBC2C01R125NolsSolveUpload"
    else:
        pkg_dir = "P1_case2_c01_exp5_r2_r125_u0055_entryq"
        job_base = "PK_C2_C01_R125_U0055"
        run_base = "/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_u0055"
        dc_t = "LANE_B_P1_CASE2_C01_R125_U0055_DC_CONTRACT_ID"
        sv_t = "LANE_B_P1_CASE2_C01_R125_U0055_SOLVE_CONTRACT_ID"
        dc_s = "$isLaneBC2C01R125DcUpload"
        sv_s = "$isLaneBC2C01R125SolveUpload"
    meta = bc1.build_conforming_cycle_packages(
        pkg_dir_name=pkg_dir,
        deck_name=f"{job_base}.inp",
        job_base=job_base,
        campaign_id=f"CROSSBENCH_EXP_V5_R2_P1_{job_base}",
        run_dir_base=run_base,
        dc_contract_id=f"{job_base}_EQ_DC_EXACT_BINDING_V1",
        solve_contract_id=f"{job_base}_EQ_EXACT_BINDING_V1",
        dc_trust_const=dc_t,
        solve_trust_const=sv_t,
        dc_ssh_var=dc_s,
        solve_ssh_var=sv_s,
        tr_state=tr_state,
        ref_meta=ref_cav,
        tr_mech=tr_mech,
        donor_meta=donor_meta,
        u2_adv=0.005650,
        step2_dt=0.025,
        step2_print_freq=1,
        step2_line_search=False,
        step2_extrapolation="NO",
        walltime_solve_h=2,
        hypothesis=(
            "HND-020 Case 2 Cycle-1 with 1.25x conforming T3 tip cavity (0 hanging ties, 2983 el) from 1429595 Inc 190 "
            "(u2=0.005501 mm, max_d=0.3045 -> ZZ-proxy trigger): Step-1 Hold at 0.005501 mm then smaller Step-2 "
            "Advance (du2=+0.000149 -> 0.005650 mm, explicit *CONTROLS LINE SEARCH=0 NOLS fixing 1429891 Step-2 inheritance stall)."
        ),
    )
    summary = {
        "schema": "C2_C01_R125_CONFORMING_PACKAGE_SUMMARY_V1",
        "ratio": 1.25,
        "conformity": ref_cav["conformity"],
        "offline_sp_rf2_jump_pct": 100.0 * (sp_res.rf2_top_kN - donor_state.rf2_top_kN) / donor_state.rf2_top_kN,
        "offline_sp_max_d": float(max(sp_res.d_node.values())),
        "packages": meta,
    }
    (PKG_BASE / pkg_dir / "PACKAGE_BUILD_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return meta


def main() -> int:
    deploy_dc = "--deploy-dc" in sys.argv[1:]
    deploy_r125_nols = "--deploy-r125-nols" in sys.argv[1:]
    if deploy_r125_nols:
        c2_nols = build_c2_c01_r125_packages(nols_step2=True)
        print("C2_C01_R125_NOLS:", c2_nols["dc"]["manifest_sha256"], c2_nols["solve"]["manifest_sha256"])
        h = bc1.deploy_stage_live(c2_nols["dc"], is_stage2=False)
        print("DEPLOYED C2_C01_R125_NOLS_DC:", json.dumps(h))
        return 0
    c4_recs = build_c4_v6_cosine_packages()
    c2_recs = build_c2_c01_r125_packages(nols_step2=False)
    print("C4_V6_PACKAGES:", c4_recs["dc"]["manifest_sha256"], c4_recs["solve"]["manifest_sha256"])
    print("C2_C01_R125_PACKAGES:", c2_recs["dc"]["manifest_sha256"], c2_recs["solve"]["manifest_sha256"])
    if deploy_dc:
        h1 = bc1.deploy_stage_live(c4_recs["dc"], is_stage2=False)
        h2 = bc1.deploy_stage_live(c2_recs["dc"], is_stage2=False)
        print("DEPLOYED C4_V6_DC:", json.dumps(h1))
        print("DEPLOYED C2_C01_R125_DC:", json.dumps(h2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
