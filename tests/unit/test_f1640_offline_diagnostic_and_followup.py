#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests verifying F1640 (1426465.mmaster02) offline diagnostic, non-executable
follow-up definition, and GAP-F1640-EXEC-01 .csv.gz local-audit reproducibility.
ZERO PBS submissions, ZERO solver runs, ZERO edits to frozen UEL or package 294.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.validation.audit_c5_c6_transfer_conservation_and_stationarity import (
    FROZEN_UEL_CE8_SHA256,
    sha256_file,
)


def test_01_diagnostic_json_and_pinned_sources_integrity():
    diag_path = REPO_ROOT / "results/validation/method_c_f1640_offline_diagnostic_and_followup_definition.json"
    md_path = REPO_ROOT / "docs/validation/METHOD_C_F1640_OFFLINE_DIAGNOSTIC_AND_FOLLOWUP_DEFINITION.md"
    assert diag_path.is_file() and md_path.is_file()
    diag = json.loads(diag_path.read_text(encoding="utf-8"))

    scope = diag["scope_and_non_executable_status"]
    assert scope["offline_diagnostic_and_non_executable_definition_only"] is True
    assert scope["executable_package_created"] is False
    assert scope["pbs_submissions"] == 0
    assert scope["solver_runs"] == 0
    assert scope["datachecks_executed"] == 0
    assert scope["frozen_uel_modified"] is False
    assert scope["shared_engines_modified"] is False
    assert scope["dispatcher_receipts_fabricated"] == 0

    for name, meta in diag["pinned_sources"].items():
        fp = REPO_ROOT / meta["path"]
        assert fp.is_file(), f"Missing pinned source {name}: {fp}"
        assert sha256_file(fp) == meta["sha256"], f"SHA mismatch for {name}"
    assert diag["pinned_sources"]["frozen_uel"]["sha256"] == FROZEN_UEL_CE8_SHA256


def test_02_1426465_onset_milestones_and_c5_softening():
    diag = json.loads(
        (REPO_ROOT / "results/validation/method_c_f1640_offline_diagnostic_and_followup_definition.json").read_text(encoding="utf-8")
    )
    m = diag["diagnostic_1426465_onset_and_regimes"]["milestones"]
    assert m["min_delta_u_and_delta_h"]["outer"] == 18
    assert m["min_delta_d"]["outer"] == 21
    assert m["rf2_leaves_2pct_band"]["outer"] == 36
    assert m["d_max_exceeds_085"]["outer"] == 51
    assert m["d_ge_090_nucleates"]["outer"] == 56
    assert m["d_max_exceeds_095"]["outer"] == 60
    assert m["rf2_falls_below_016_kN"]["outer"] == 63
    assert m["rf2_falls_below_013_kN"]["outer"] == 94
    assert m["stage2_switch"]["outer"] == 103
    assert m["e_tot_leaves_2pct_band"]["outer"] == 114
    assert m["outer_140_final"]["outer"] == 140

    # Verify C5 CP01 -> CP02 post-peak softening discovery
    soft = diag["donor_cp01_baseline_verified"]["c5_cp01_to_cp02_softening_regime_verified"]
    assert soft["post_peak_softening_confirmed_on_c5"] is True
    assert soft["tangent_stiffness_dRF2_duy_kN_per_mm"] < -200.0

    # Strict healing discipline preserved
    heal = diag["diagnostic_1426465_onset_and_regimes"]["gap_f1640_exec_02_healing_and_iterate_analysis"]
    assert heal["strict_all_140_raw_healing_gate_passed"] is False
    assert heal["outer_140_final_d_minus_d0_passed"] is True
    assert len(heal["transient_raw_undershoots_below_minus_1e6"]) == 4


def test_03_gap_f1640_exec_01_local_audit_reproducible_from_committed_gz(tmp_path: Path):
    cmd = [
        sys.executable,
        str(REPO_ROOT / "scripts/validation/audit_f1640_hpc_results.py"),
        "local-audit",
        "--raw-extract-json",
        str(REPO_ROOT / "runs/hpc/mode1_f1640_c6_cp02_held_load_r1/evidence/1426465.mmaster02/f1640_1426465_raw_extract.json"),
        "--snapshots-csv",
        str(REPO_ROOT / "runs/hpc/mode1_f1640_c6_cp02_held_load_r1/evidence/1426465.mmaster02/f1640_1426465_snapshots.csv.gz"),
        "--preflight-json",
        str(REPO_ROOT / "models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1_evidence/F1640_TECHNICAL_PREFLIGHT_PROOF.json"),
        "--qstat-txt",
        str(REPO_ROOT / "runs/hpc/mode1_f1640_c6_cp02_held_load_r1/evidence/1426465.mmaster02/qstat_fx_1426465.txt"),
        "--out-eval-json",
        str(tmp_path / "eval.json"),
        "--out-report-md",
        str(tmp_path / "report.md"),
        "--out-fig-dir",
        str(tmp_path / "figs"),
    ]
    res = subprocess.run(cmd, cwd=str(REPO_ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert res.returncode == 0, res.stderr
    assert (tmp_path / "eval.json").is_file()
    assert (tmp_path / "report.md").is_file()
    for fname in (
        "fig_f1640_1426465_outer1_140_trajectory.png",
        "fig_f1640_1426465_damage_evolution_panels.png",
        "fig_f1640_1426465_corridor_zoom_before_after.png",
    ):
        assert (tmp_path / "figs" / fname).is_file()
