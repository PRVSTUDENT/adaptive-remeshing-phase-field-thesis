#!/usr/bin/env python3
"""Offline regression suite for non-executable P0 Case 1 C00 EXP_V5_R1 package & isolated V10 candidate."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
V2_RES = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
P0_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor"
CAND_DIR = V2_RES / "controller_p0_case1_candidate"
LIVE_TR = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_p0_deck_and_canonical_geometry_hygiene():
    inp_dc = P0_DIR / "dc/PK_C1_C00_EXP5R1_DONOR.inp"
    inp_sv = P0_DIR / "solve/PK_C1_C00_EXP5R1_DONOR.inp"
    assert inp_dc.read_bytes() == inp_sv.read_bytes()
    txt = inp_dc.read_text(encoding="utf-8")
    assert "UR3" not in txt and "U, UR" not in txt
    assert "N_RP, 1, 1" not in txt
    assert "*NSET, NSET=N_PHYS, GENERATE\n1, 2988, 1" in txt
    assert txt.count("*NODE PRINT, FREQ=5, NSET=N_PHYS\nU1, U2, U3") == 2
    assert txt.count("*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2") == 2
    assert txt.count("*OUTPUT, FIELD, FREQUENCY=1") == 2
    # Canonical Case 1 straight-notch material params (l0=0.0075, Gc=0.0027, E=210, nu=0.30, k=1e-7, nphys=2906)
    assert "0.0075, 0.002700, 210.0, 0.30, 1.0e-07, 2906.0" in txt


def test_live_controller_still_rejects_non_executable_p0_draft():
    live_tr = _load_mod("live_tr_p0check", LIVE_TR)
    dc_m = P0_DIR / "dc/M1_P0_C1_C00_EXP5R1_DONOR_DC_MANIFEST.json"
    batch = json.loads(dc_m.read_text(encoding="utf-8"))
    with pytest.raises(ValueError, match="Unknown or missing EXP_V5 G0 contract"):
        live_tr.validate_g0_manifest(batch, batch["files"], batch["jobs"][0], dc_m)


def test_isolated_v10_candidate_validates_p0_dc_and_solve_and_rejects_foreign_receipt():
    cand_tr = _load_mod("cand_tr_v10", CAND_DIR / "exp_v5_g0_patch_trust_root.py")
    cand_pf = _load_mod("cand_pf_v10", CAND_DIR / "preflight_package49_authorization.py")

    dc_m = P0_DIR / "dc/M1_P0_C1_C00_EXP5R1_DONOR_DC_MANIFEST.json"
    sv_m = P0_DIR / "solve/M1_P0_C1_C00_EXP5R1_DONOR_MANIFEST.json"
    dc_b = json.loads(dc_m.read_text(encoding="utf-8"))
    sv_b = json.loads(sv_m.read_text(encoding="utf-8"))

    prof_dc = cand_tr.validate_g0_manifest(dc_b, dc_b["files"], dc_b["jobs"][0], dc_m)
    prof_sv = cand_tr.validate_g0_manifest(sv_b, sv_b["files"], sv_b["jobs"][0], sv_m)
    assert prof_dc["job"] == "PK_C1_C00_EXP5R1_DONOR_DC" and prof_dc["walltime_hours"] == 1
    assert prof_sv["job"] == "PK_C1_C00_EXP5R1_DONOR" and prof_sv["walltime_hours"] == 2

    # Cross-profile consistency with preflight_package49_authorization.py
    for cid in ("EXP_V5_R1_P0_C1_C00_DC_EXACT_BINDING_V1", "EXP_V5_R1_P0_C1_C00_SOLVE_EXACT_BINDING_V1"):
        p_tr = cand_tr.G0_PROFILES[cid]
        p_pf = cand_pf.G0_EXP5_PREFLIGHT_PROFILES[cid]
        assert p_tr["job"] == p_pf["job"]
        assert p_tr["run_dir"] == p_pf["run_dir"]
        assert p_tr["manifest_sha256"] == p_pf["manifest_sha"]
        assert p_tr["pbs_sha256"] == p_pf["pbs_sha"]
        assert p_tr["uel_sha256"] == p_pf["uel_sha"]

    # Historical G0 R1 1429275 receipt MUST NOT unlock P0 Case 1 Stage-2 SOLVE!
    g0_rcpt = json.loads((REPO_ROOT / "project_coordination/g0_stage1_terminal_receipt.json").read_text(encoding="utf-8"))
    fake_ledger = {"g0_exp5_reservations": {}, "g0_exp5_stage1_dc": {"PK_C1_C00_EXP5R1_DONOR_DC": g0_rcpt}}
    with pytest.raises(ValueError, match="contract_id mismatch"):
        cand_tr.assert_g0_dependency_ready(sv_b, fake_ledger)


def test_isolated_v10_guarded_ssh_ast_and_allowlist():
    ssh_ps1 = CAND_DIR / "Invoke-GuardedSsh.ps1"
    r = subprocess.run(
        [
            "powershell", "-NoProfile", "-Command",
            f"$errs=$null; [System.Management.Automation.Language.Parser]::ParseFile('{ssh_ps1}',[ref]$null,[ref]$errs)|Out-Null; exit $errs.Count",
        ],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
    )
    assert r.returncode == 0, f"PS1 AST errors: {r.stderr}"
    txt = ssh_ps1.read_text(encoding="utf-8")
    assert "mode1_c1_c00_exp5r1_donor_dc" in txt
    assert "mode1_c1_c00_exp5r1_donor_solve" in txt
    assert r"PK_C1_C00_EXP5R1_DONOR\.inp" in txt


def test_v2_g0_audit_reproducible_and_source_manifest_complete():
    ev_dir = V2_RES / "native_g0_r1_1429277_solve_evidence"
    sm = json.loads((ev_dir / "G0_R1_1429277_SOURCE_MANIFEST.json").read_text(encoding="utf-8"))
    assert len(sm["files"]) == 12
    for rel, meta in sm["files"].items():
        p = REPO_ROOT / rel
        assert p.is_file(), f"Missing source manifest file: {rel}"
        assert p.stat().st_size == meta["bytes"]
    aud = json.loads((ev_dir / "G0_R1_1429277_NATIVE_AUDIT.json").read_text(encoding="utf-8"))
    assert aud["scheduler_terminal"]["msg_commit_audit_count"] == 56
    assert aud["group_1_step1_kinc1_degraded_stiffness"]["inside_uel_consistent_1pct_band"] is True
    assert aud["group_1_step1_kinc1_degraded_stiffness"]["inside_historical_gp_1pct_band"] is False
    assert aud["group_3_hanging_node_mpc_residuals"]["all_six_equations_full_precision_1e_12_pass"] == "UNVERIFIED"
    assert aud["group_5_committed_history_and_snapshot_provenance"]["snapshot_imix8_digest_independently_recomputed"] is True
    assert aud["group_6_separate_residuals_and_incremental_energy_accounting"]["genuine_incremental_and_cumulative_work_energy_balance"]["step2_inc2_to_inc55_continuation_window"]["pass_incremental_1e-7"] is True
