#!/usr/bin/env python3
"""Offline verification of Case 2 V3 & Case 1 V6 NOLS DC+SOLVE packages and candidate."""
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
CAND_DIR = CTRL_DIR / "controller_hold_eq_nols_candidate"
SUMMARY_PATH = CAND_DIR / "CANDIDATE_SUMMARY.json"
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"

EXP_V5_R1_UEL = "f42_mixed_uel_committed_obstacle_exp_v5_r1.for"
EXP_V5_R1_SHA = "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120"


def _sha_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_surgical_deck_diff_line_search_removed_only() -> None:
    pairs = [
        (
            PKG_BASE / "P1_case2_c00_exp5_r1_donor_v3_entryq/dc/PK_C2_C00_EXP5R1_DONOR_V3.inp",
            PKG_BASE / "P1_case2_c00_exp5_r1_donor_v3_nols_entryq/dc/PK_C2_C00_EXP5R1_DONOR_V3_NOLS.inp",
            PKG_BASE / "P1_case2_c00_exp5_r1_donor_v3_nols_entryq/solve/PK_C2_C00_EXP5R1_DONOR_V3_NOLS.inp",
        ),
        (
            PKG_BASE / "P0_case1_c00_exp5_r1_donor_v6_entryq/dc/PK_C1_C00_EXP5R1_DONOR_V6.inp",
            PKG_BASE / "P0_case1_c00_exp5_r1_donor_v6_nols_entryq/dc/PK_C1_C00_EXP5R1_DONOR_V6_NOLS.inp",
            PKG_BASE / "P0_case1_c00_exp5_r1_donor_v6_nols_entryq/solve/PK_C1_C00_EXP5R1_DONOR_V6_NOLS.inp",
        ),
    ]
    for src_p, dc_p, solve_p in pairs:
        assert _sha_upper(dc_p) == _sha_upper(solve_p)
        src_lines = src_p.read_text(encoding="utf-8").splitlines()
        dst_lines = dc_p.read_text(encoding="utf-8").splitlines()
        diff = [
            l for l in difflib.unified_diff(src_lines, dst_lines, lineterm="", n=0)
            if l.startswith(("+", "-")) and not l.startswith(("+++", "---"))
        ]
        # Exactly 4 removed lines (label, heading, *CONTROLS LINE SEARCH, 4) and 2 added lines (new label, heading)
        removed = [l[1:] for l in diff if l.startswith("-")]
        added = [l[1:] for l in diff if l.startswith("+")]
        assert len(removed) == 4, removed
        assert "*CONTROLS, PARAMETERS=LINE SEARCH" in removed
        assert "4" in removed
        assert len(added) == 2, added
        assert all("_NOLS" in a for a in added)
        assert "*CONTROLS, PARAMETERS=TIME INCREMENTATION" in dst_lines
        assert "20, 20, 25, 35, 30, 4, 50, 10" in dst_lines
        assert "LINE SEARCH" not in dc_p.read_text(encoding="utf-8").upper()


def test_package_hashes_contracts_and_candidate_integrity() -> None:
    s = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    assert s["live_controller_modified"] is False
    assert s["new_pbs_submitted"] == 0
    assert s["queue"] == "entryq"
    assert s["uel_preserved"]["sha256"] == EXP_V5_R1_SHA

    # Live controller untouched vs recorded baseline
    for name, info in s["candidate_files"].items():
        live_p = REPO_ROOT / info["live_relpath"]
        cand_p = REPO_ROOT / info["candidate_relpath"]
        assert _sha_upper(live_p) == info["live_before_sha256"], f"Live {name} changed unexpectedly"
        assert _sha_upper(cand_p) == info["candidate_after_sha256"]
        if name.endswith(".py"):
            py_compile.compile(str(cand_p), doraise=True)
        else:
            subprocess.run(
                [
                    "powershell", "-NoProfile", "-Command",
                    f"$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('{cand_p}',[ref]$t,[ref]$e);if($e.Count -ne 0){{exit 1}}"
                ],
                check=True,
            )

    cand_trust = _load_mod("cand_nols_trust", CAND_DIR / "exp_v5_g0_patch_trust_root.py")
    cand_pre = _load_mod("cand_nols_pre", CAND_DIR / "preflight_package49_authorization.py")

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
            assert man["files"][EXP_V5_R1_UEL].upper() == EXP_V5_R1_SHA
            pbs_txt = (pkg_dir / rec["pbs"]).read_text(encoding="utf-8")
            assert "#PBS -q entryq\n" in pbs_txt
            assert f"#PBS -l walltime=0{rec['walltime_hours']}:00:00\n" in pbs_txt
            assert rec["contract_id"] == man["g0_qualification_contract"]

        # Verify Stage-1 DC passes candidate trust_root validation + preflight binding
        dc_mpath = REPO_ROOT / dc["manifest_rel"]
        dc_batch = json.loads(dc_mpath.read_text(encoding="utf-8"))
        prof = cand_trust.validate_g0_manifest(dc_batch, dc_batch["files"], dc_batch["jobs"][0], dc_mpath)
        assert prof["stage"] == 1
        assert prof["job"] == dc["job_id"]
        pin = cand_pre.G0_EXP5_PREFLIGHT_PROFILES[dc["contract_id"]]
        assert pin["manifest_sha"] == dc["manifest_sha256"]
        assert pin["pbs_sha"] == dc["pbs_sha256"]
        assert pin["uel_sha"] == EXP_V5_R1_SHA
        assert pin["queue"] == "entryq"
        assert pin["walltime_hours"] == 1

        # Verify Stage-2 SOLVE remains UNREGISTERED in Stage-1 candidate
        assert sv["contract_id"] not in cand_trust.G0_PROFILES
        assert sv["contract_id"] not in cand_pre.G0_EXP5_PREFLIGHT_PROFILES


def test_offline_nols_stage2_promotion_roundtrip(tmp_path: Path) -> None:
    s1 = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    s2_mod = _load_mod("build_hold_eq_nols_stage2_candidate", CTRL_DIR / "build_hold_eq_nols_stage2_candidate.py")

    fake_root = tmp_path / "coord"
    (fake_root / "project_coordination").mkdir(parents=True, exist_ok=True)
    for ch in s1["dc_then_solve_chain_plan"]:
        dc = ch["stage1_dc"]
        _, rel, _ = s2_mod.META_MAP[ch["key"]]
        rp = fake_root / rel
        rp.write_text(json.dumps({
            "contract_id": dc["contract_id"],
            "pbs_job_id": "1499999.mmaster02",
            "exit_status": 0,
            "datacheck_complete": True,
            "receipt_sha256": "A" * 64,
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
    s2_trust = _load_mod("cand_nols_s2_trust", out_dir / "exp_v5_g0_patch_trust_root.py")
    s2_pre = _load_mod("cand_nols_s2_pre", out_dir / "preflight_package49_authorization.py")
    for sv in s2_sum["stage2_solve_packages"]:
        mpath = REPO_ROOT / sv["manifest_rel"]
        mbatch = json.loads(mpath.read_text(encoding="utf-8"))
        prof = s2_trust.validate_g0_manifest(mbatch, mbatch["files"], mbatch["jobs"][0], mpath)
        assert prof["stage"] == 2 and prof["job"] == sv["job_id"]
        assert s2_pre.G0_EXP5_PREFLIGHT_PROFILES[sv["contract_id"]]["manifest_sha"] == sv["manifest_sha256"]
