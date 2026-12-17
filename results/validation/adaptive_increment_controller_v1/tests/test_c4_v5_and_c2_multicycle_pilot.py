#!/usr/bin/env python3
"""Offline verification of HND-018 deliverables:
  1. Case 4 Seven-Hole V5 pre-peak packages (u2_hold=0.006350 mm, EXP_V5_R2 3DCE168B).
  2. Case 2 Cycle-1 early-load nonmatching receiver packages (PK_C2_C01_EXP5R2_EARLY_U0055_EQ{_DC,}).
  3. Isolated 3-file Stage-1 DC controller candidate (0 live edits, 0 new PBS).
  4. REAL_1429623_CASE1_FIX13_TRANSFER_REPORT_20261217.json invariants.
  5. CASE2_INTEGRATED_MULTICYCLE_PILOT_REPORT_20261217.json Track A & Track B invariants.
"""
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
CAND_DIR = CTRL_DIR / "controller_exp_v5_r2_c4_v5_and_c2_c01_dc_candidate"
SUMMARY_PATH = CAND_DIR / "CANDIDATE_SUMMARY.json"
C1_REP_PATH = CTRL_DIR / "REAL_1429623_CASE1_FIX13_TRANSFER_REPORT_20261217.json"
C2_REP_PATH = CTRL_DIR / "CASE2_INTEGRATED_MULTICYCLE_PILOT_REPORT_20261217.json"
C4_SUM_PATH = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r2_seven_hole_v5_entryq/PACKAGE_BUILD_SUMMARY.json"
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


def test_c4_v5_prepeak_surgical_diff_and_packages() -> None:
    v4_inp = PKG_BASE / "P2_case4_exp5_r2_seven_hole_v4_entryq/dc/PK_C4_EXP5R2_SEVENHOLE_DONOR_V4.inp"
    v5_dc_inp = PKG_BASE / "P2_case4_exp5_r2_seven_hole_v5_entryq/dc/PK_C4_EXP5R2_SEVENHOLE_DONOR_V5.inp"
    v5_sv_inp = PKG_BASE / "P2_case4_exp5_r2_seven_hole_v5_entryq/solve/PK_C4_EXP5R2_SEVENHOLE_DONOR_V5.inp"
    assert _sha_upper(v5_dc_inp) == _sha_upper(v5_sv_inp)
    diff = [
        ln for ln in difflib.unified_diff(v4_inp.read_text().splitlines(), v5_dc_inp.read_text().splitlines(), lineterm="", n=0)
        if ln.startswith(("+", "-")) and not ln.startswith(("+++", "---"))
    ]
    assert len(diff) == 12, diff
    txt = v5_dc_inp.read_text(encoding="utf-8")
    assert "N_RP, 2, 2, 0.006350" in txt
    assert "0.006520" not in txt
    assert "*CONTROLS, PARAMETERS=LINE SEARCH\n4\n" in txt

    c4_sum = json.loads(C4_SUM_PATH.read_text(encoding="utf-8"))
    assert c4_sum["frozen_uel_sha256"] == FROZEN_UEL_SHA
    assert c4_sum["exp_v5_r2_uel_sha256"] == EXP_V5_R2_SHA
    assert c4_sum["stage1_dc"]["u2_hold_mm"] == 0.00635
    assert c4_sum["stage1_dc"]["hold_increments"] == 100


def test_c4_v5_and_c2_c01_stage1_dc_candidate() -> None:
    s = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    assert s["live_controller_modified"] is False
    assert s["new_pbs_submitted"] == 0
    assert s["queue"] == "entryq"
    assert s["uel_r2_reused"]["sha256"] == EXP_V5_R2_SHA
    assert s["uel_r2_reused"]["frozen_uel_preserved_sha256"] == FROZEN_UEL_SHA

    for name, info in s["candidate_files"].items():
        live_p = REPO_ROOT / info["live_relpath"]
        cand_p = REPO_ROOT / info["candidate_relpath"]
        assert _sha_upper(live_p) == info["live_before_sha256"], f"Live {name} mutated"
        assert _sha_upper(cand_p) == info["candidate_after_sha256"]
        assert "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5" not in live_p.read_text(encoding="utf-8")
        assert "PK_C2_C01_EXP5R2_EARLY_U0055" not in live_p.read_text(encoding="utf-8")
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

    cand_trust = _load_mod("cand_c4v5_c2c01_trust", CAND_DIR / "exp_v5_g0_patch_trust_root.py")
    cand_pre = _load_mod("cand_c4v5_c2c01_pre", CAND_DIR / "preflight_package49_authorization.py")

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

    # Check C2 C01 deck uses monotonic *STATIC Step-2 (NEVER RIKS) + CONST_HOLD + LINE SEARCH=4
    c2_c01_inp = PKG_BASE / "P1_case2_c01_exp5_r2_early_u0055_entryq/dc/PK_C2_C01_EXP5R2_EARLY_U0055.inp"
    c2_txt = c2_c01_inp.read_text(encoding="utf-8")
    assert "*INITIAL CONDITIONS, TYPE=SOLUTION" in c2_txt
    assert "*STEP, NAME=Step-1-Hold" in c2_txt
    assert "*STEP, NAME=Step-2-Advance" in c2_txt
    assert "*STATIC, RIKS" not in c2_txt
    assert "*CONTROLS, PARAMETERS=LINE SEARCH\n4\n" in c2_txt


def test_real_1429623_case1_fix13_transfer_report_invariants() -> None:
    rep = json.loads(C1_REP_PATH.read_text(encoding="utf-8"))
    assert rep["donor_metadata"]["source_job_id"] == "1429623.mmaster02"
    assert rep["fix13_receiver_mesh"]["continuum_certification_status"] == "CERTIFIED"
    assert rep["fix13_receiver_mesh"]["certified_area_fraction"] == 1.0
    c_sp = rep["variant_reequilibration_comparison"]["C_gap_tg06_fixed_plus_posm_lift"]["single_pass_fixed_h_reeq"]
    c_st = rep["variant_reequilibration_comparison"]["C_gap_tg06_fixed_plus_posm_lift"]["full_staggered_coupled_reeq"]
    assert c_sp["admissible"] is True and c_sp["pre_reeq_posm_violation_count"] == 0
    assert c_sp["d_healing_violations_gt_1e7"] == 0 and c_sp["h_healing_violations_gt_1e7"] == 0
    assert c_st["d_healing_violations_gt_1e7"] == 0 and c_st["h_healing_violations_gt_1e7"] == 0
    fig_p = REPO_ROOT / rep["figure_relpath"]
    assert fig_p.is_file() and _sha_upper(fig_p) == rep["figure_sha256"]


def test_case2_integrated_multicycle_pilot_report_invariants() -> None:
    rep = json.loads(C2_REP_PATH.read_text(encoding="utf-8"))
    assert rep["live_controller_modified"] is False
    assert rep["new_pbs_submitted"] == 0
    tr_a = rep["track_a_1429595_inc190_causal_cycle1"]
    assert tr_a["donor_meta"]["causal_prefix_inc"] == 190
    assert tr_a["donor_meta"]["donor_max_d"] < 0.50
    assert tr_a["driver_branch"] == "RECOVERED_STRESS_FALLBACK_OFFLINE_ZZ_PROXY"
    assert tr_a["continuum_cert_status"] == "CERTIFIED"
    assert tr_a["arc_snapback"]["snapped_node_count"] == 31
    assert tr_a["arc_snapback"]["rejected_jacobian_count"] == 0
    assert tr_a["arc_snapback"]["circle_checks"][0]["hole_interior_untouched"] is True
    assert tr_a["coupled"]["converged"] is True
    assert tr_a["coupled"]["max_d"] >= 0.50
    assert tr_a["coupled"]["d_healing_viol"] == 0 and tr_a["coupled"]["h_healing_viol"] == 0

    tb = rep["track_b_offline_multicycle_forward_propagation"]
    assert len(tb["cycles"]) == 2
    c1, c2 = tb["cycles"]
    assert c1["crossover_0p50_occurred"] is True
    assert c1["driver_branch_before"] == "RECOVERED_STRESS_FALLBACK_OFFLINE_ZZ_PROXY"
    assert c1["driver_branch_after"] == "DAMAGE_ENVELOPE"
    assert c2["driver_branch_before"] == "DAMAGE_ENVELOPE"
    assert c2["coupled"]["admissible"] is True
    assert abs(c2["coupled"]["rf2_pct_vs_donor"]) < 0.25
    assert tb["final_state_summary"]["max_d"] == 1.0
    assert tb["final_state_summary"]["tip"]["dist_to_hole_rim_mm"] < 0.10

    fig_p = REPO_ROOT / rep["figure"]["relpath"]
    assert fig_p.is_file() and _sha_upper(fig_p) == rep["figure"]["sha256"]
