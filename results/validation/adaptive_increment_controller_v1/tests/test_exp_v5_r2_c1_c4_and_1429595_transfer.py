#!/usr/bin/env python3
"""Offline verification of Case 1 V7 & Case 4 V4 (EXP_V5_R2) packages, candidate, Stage-2 roundtrip,
and REAL_1429595_CASE2_FIX13_TRANSFER_REPORT_20261217.json consistency (0 live edits, 0 PBS)."""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import py_compile
import subprocess

REPO_ROOT = Path(__file__).resolve().parents[4]
CTRL_DIR = REPO_ROOT / "results/validation/adaptive_increment_controller_v1"
CAND_DIR = CTRL_DIR / "controller_exp_v5_r2_c1_c4_dc_candidate"
SUMMARY_PATH = CAND_DIR / "CANDIDATE_SUMMARY.json"
TRANSFER_REPORT_PATH = CTRL_DIR / "REAL_1429595_CASE2_FIX13_TRANSFER_REPORT_20261217.json"
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"

EXP_V5_R2_UEL = "f42_mixed_uel_committed_obstacle_exp_v5_r2.for"
EXP_V5_R2_SHA = "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35"
EXP_V5_R2_ANCHOR = "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111"
FROZEN_UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"


def _sha_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_surgical_c1_c4_deck_diff_and_r2_uel() -> None:
    pairs = [
        (
            PKG_BASE / "P0_case1_c00_exp5_r1_donor_v6_entryq/dc/PK_C1_C00_EXP5R1_DONOR_V6.inp",
            PKG_BASE / "P0_case1_c00_exp5_r2_donor_v7_entryq/dc/PK_C1_C00_EXP5R2_DONOR_V7.inp",
            PKG_BASE / "P0_case1_c00_exp5_r2_donor_v7_entryq/solve/PK_C1_C00_EXP5R2_DONOR_V7.inp",
        ),
        (
            PKG_BASE / "P2_case4_exp5_r1_seven_hole_v3_entryq/dc/PK_C4_EXP5R1_SEVENHOLE_DONOR_V3.inp",
            PKG_BASE / "P2_case4_exp5_r2_seven_hole_v4_entryq/dc/PK_C4_EXP5R2_SEVENHOLE_DONOR_V4.inp",
            PKG_BASE / "P2_case4_exp5_r2_seven_hole_v4_entryq/solve/PK_C4_EXP5R2_SEVENHOLE_DONOR_V4.inp",
        ),
    ]
    for src_p, dc_p, sv_p in pairs:
        assert _sha_upper(dc_p) == _sha_upper(sv_p)
        diff = [
            ln for ln in difflib.unified_diff(src_p.read_text().splitlines(), dc_p.read_text().splitlines(), lineterm="", n=0)
            if ln.startswith(("+", "-")) and not ln.startswith(("+++", "---"))
        ]
        assert len(diff) == 6, diff
        txt = dc_p.read_text(encoding="utf-8")
        assert "*CONTROLS, PARAMETERS=LINE SEARCH\n4\n" in txt
        assert "0.0027" in txt and "210." in txt


def test_c1_c4_packages_candidate_and_stage2_roundtrip(tmp_path: Path) -> None:
    s = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    assert s["live_controller_modified"] is False
    assert s["new_pbs_submitted"] == 0
    assert s["queue"] == "entryq"
    assert s["uel_r2_reused"]["sha256"] == EXP_V5_R2_SHA
    assert s["uel_r2_reused"]["frozen_uel_preserved_sha256"] == FROZEN_UEL_SHA

    for name, info in s["candidate_files"].items():
        live_p = REPO_ROOT / info["live_relpath"]
        cand_p = REPO_ROOT / info["candidate_relpath"]
        assert _sha_upper(live_p) == info["live_before_sha256"], f"Live {name} changed"
        assert _sha_upper(cand_p) == info["candidate_after_sha256"]
        assert "PK_C1_C00_EXP5R2_DONOR_V7" not in live_p.read_text(encoding="utf-8")
        assert "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4" not in live_p.read_text(encoding="utf-8")
        if name.endswith(".py"):
            py_compile.compile(str(cand_p), doraise=True)
        else:
            subprocess.run(
                [
                    "powershell", "-NoProfile", "-Command",
                    f"$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('{cand_p}',[ref]$t,[ref]$e);if($e.Count -ne 0){{exit 1}}",
                ],
                stdin=subprocess.DEVNULL, capture_output=True, check=True,
            )

    cand_trust = _load_mod("cand_c1c4_trust", CAND_DIR / "exp_v5_g0_patch_trust_root.py")
    cand_pre = _load_mod("cand_c1c4_pre", CAND_DIR / "preflight_package49_authorization.py")

    for ch in s["dc_then_solve_chain_plan"]:
        dc = ch["stage1_dc"]
        sv = ch["offline_stage2_solve"]
        for rec in (dc, sv):
            mpath = REPO_ROOT / rec["manifest_rel"]
            assert _sha_upper(mpath) == rec["manifest_sha256"]
            man = json.loads(mpath.read_text(encoding="utf-8"))
            pkg_dir = mpath.parent
            for fname, hex_low in man["files"].items():
                assert _sha_upper(pkg_dir / fname).lower() == hex_low, fname
            assert man["files"][EXP_V5_R2_UEL].upper() == EXP_V5_R2_SHA
            assert f"uel_anchor={EXP_V5_R2_ANCHOR}\n" in (pkg_dir / "cb_obstacle_v1.txt").read_text(encoding="ascii")
            pbs_txt = (pkg_dir / rec["pbs"]).read_text(encoding="utf-8")
            assert "#PBS -q entryq\n" in pbs_txt
            assert f"#PBS -l walltime=0{rec['walltime_hours']}:00:00\n" in pbs_txt
            assert f'user="{EXP_V5_R2_UEL}"' in pbs_txt

        dc_mpath = REPO_ROOT / dc["manifest_rel"]
        dc_batch = json.loads(dc_mpath.read_text(encoding="utf-8"))
        prof = cand_trust.validate_g0_manifest(dc_batch, dc_batch["files"], dc_batch["jobs"][0], dc_mpath)
        assert prof["stage"] == 1 and prof["job"] == dc["job_id"]
        pin = cand_pre.G0_EXP5_PREFLIGHT_PROFILES[dc["contract_id"]]
        assert pin["uel_sha"] == EXP_V5_R2_SHA and pin["manifest_sha"] == dc["manifest_sha256"]
        assert sv["contract_id"] not in cand_trust.G0_PROFILES
        assert sv["contract_id"] not in cand_pre.G0_EXP5_PREFLIGHT_PROFILES

    # Offline Stage-2 promoter roundtrip
    s2_mod = _load_mod("build_exp_v5_r2_c1_c4_stage2_candidate", CTRL_DIR / "build_exp_v5_r2_c1_c4_stage2_candidate.py")
    fake_root = tmp_path / "coord"
    (fake_root / "project_coordination").mkdir(parents=True, exist_ok=True)
    for ch in s["dc_then_solve_chain_plan"]:
        dc = ch["stage1_dc"]
        rp = fake_root / s2_mod.META_MAP[ch["key"]]
        rp.write_text(json.dumps({
            "contract_id": dc["contract_id"],
            "pbs_job_id": "1499997.mmaster02",
            "exit_status": 0,
            "datacheck_complete": True,
            "receipt_sha256": "C" * 64,
        }), encoding="utf-8")

    records = s2_mod.build_records(fake_root)
    out_dir = tmp_path / "s2_cand"
    s2_sum = s2_mod.build_stage2_from_sources(
        (CAND_DIR / "exp_v5_g0_patch_trust_root.py").read_text(encoding="utf-8"),
        (CAND_DIR / "preflight_package49_authorization.py").read_text(encoding="utf-8"),
        (CAND_DIR / "Invoke-GuardedSsh.ps1").read_text(encoding="utf-8"),
        records,
        out_dir,
    )
    assert len(s2_sum["stage2_solve_packages"]) == 2
    s2_trust = _load_mod("cand_c1c4_s2_trust", out_dir / "exp_v5_g0_patch_trust_root.py")
    s2_pre = _load_mod("cand_c1c4_s2_pre", out_dir / "preflight_package49_authorization.py")
    for sv in s2_sum["stage2_solve_packages"]:
        mpath = REPO_ROOT / sv["manifest_rel"]
        mbatch = json.loads(mpath.read_text(encoding="utf-8"))
        prof2 = s2_trust.validate_g0_manifest(mbatch, mbatch["files"], mbatch["jobs"][0], mpath)
        assert prof2["stage"] == 2 and prof2["job"] == sv["job_id"]
        assert s2_pre.G0_EXP5_PREFLIGHT_PROFILES[sv["contract_id"]]["manifest_sha"] == sv["manifest_sha256"]


def test_real_1429595_fix13_transfer_report_invariants() -> None:
    rep = json.loads(TRANSFER_REPORT_PATH.read_text(encoding="utf-8"))
    assert rep["donor_metadata"]["source_job_id"] == "1429595.mmaster02"
    assert rep["fix13_receiver_mesh"]["continuum_certification_status"] == "CERTIFIED"
    assert rep["fix13_receiver_mesh"]["certified_area_fraction"] == 1.0
    assert rep["hole_geometry_check"]["min_receiver_node_radius_to_hole_center_mm"] >= 0.099
    assert rep["hole_geometry_check"]["marked_parents_within_r012_of_hole"] == 29
    c_sp = rep["variant_reequilibration_comparison"]["C_gap_tg06_fixed_plus_posm_lift"]["single_pass_fixed_h_reeq"]
    c_st = rep["variant_reequilibration_comparison"]["C_gap_tg06_fixed_plus_posm_lift"]["full_staggered_coupled_reeq"]
    assert c_sp["converged"] is True
    assert c_sp["pre_reeq_posm_violation_count"] == 0
    assert c_sp["d_healing_violations_gt_1e7"] == 0 and c_sp["h_healing_violations_gt_1e7"] == 0
    assert c_st["d_healing_violations_gt_1e7"] == 0 and c_st["h_healing_violations_gt_1e7"] == 0
    fig_rel = rep.get("figure_relpath")
    assert fig_rel and (REPO_ROOT / fig_rel).is_file()
    assert _sha_upper(REPO_ROOT / fig_rel) == rep["figure_sha256"]
