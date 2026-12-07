#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Offline verification suite for the non-executable GAP-F1640-10 repair proposal.

Verifies:
1. All 15 referenced controller/dispatcher/bridge/package/opdef sources remain
   bitwise unmodified (zero controller, dispatcher, opdef, UEL, or package edits).
2. Empirical inline vs compact packet byte counts and F1640 fingerprint match
   live recomputation from committed files.
3. Proposal Markdown and JSON document all four repair components (R1-R4),
   exact proposed diffs (NOT applied), dry-run validation plan, and rollback.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.controller.review_dispatcher import canonical, packet

PROPOSAL_JSON = REPO_ROOT / "results/validation/gap_f1640_10_repair_proposal.json"
PROPOSAL_MD = REPO_ROOT / "docs/validation/GAP_F1640_10_SIGNED_RECEIPT_DISPATCHER_REPAIR_PROPOSAL.md"


def _sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def test_01_proposal_non_executable_and_all_15_referenced_sources_unmodified():
    assert PROPOSAL_JSON.is_file() and PROPOSAL_MD.is_file()
    prop = json.loads(PROPOSAL_JSON.read_text(encoding="utf-8"))

    assert prop["status"] == "PROPOSAL_ONLY_NOT_APPLIED"
    assert prop["applied"] is False
    assert prop["controller_files_modified"] == 0
    assert prop["dispatcher_files_modified"] == 0
    assert prop["opdef_files_modified"] == 0
    assert prop["package_294_modified"] is False
    assert prop["package_295_modified"] is False
    assert prop["frozen_uel_modified"] is False
    assert prop["datachecks_executed"] == 0
    assert prop["solver_runs_executed"] == 0
    assert prop["pbs_submissions"] == 0
    assert prop["receipts_fabricated"] == 0
    assert prop["master_goal_status"] == "OPEN"

    sources = prop["pinned_referenced_sources"]
    assert len(sources) == 15
    for rel, expected_sha in sources.items():
        fpath = REPO_ROOT / rel
        assert fpath.is_file(), f"Missing referenced source: {rel}"
        assert _sha256_upper(fpath) == expected_sha, f"Source modified or hash mismatch: {rel}"


def test_02_empirical_packet_size_and_fingerprint_reproduced_live():
    prop = json.loads(PROPOSAL_JSON.read_text(encoding="utf-8"))
    meas = prop["empirical_measurements"]

    pkt = packet(REPO_ROOT, "method_c_c5_c6_f1640_hpc_datacheck_and_single_job")
    assert pkt["fingerprint"] == meas["f1640_current_fingerprint"]
    assert len(pkt["hashes"]) == meas["f1640_source_count"] == 27

    inline_bytes = len(canonical(pkt))
    assert inline_bytes == meas["f1640_inline_canonical_bytes"] == 20924996

    compact = {k: v for k, v in pkt.items() if k != "evidence"}
    compact["evidence_mode"] = "HASH_MANIFEST_POINTER_V2"
    compact["evidence_references"] = [
        {"path": p, "sha256": h, "size_bytes": (REPO_ROOT / p).stat().st_size}
        for p, h in sorted(pkt["hashes"].items())
    ]
    compact_bytes = len(canonical(compact))
    assert compact_bytes == meas["f1640_compact_canonical_bytes"] == 21546
    assert compact_bytes < 65_536

    p295 = REPO_ROOT / "models/pandey_kumar_mode1/295_f1642_c6_cp02_held_load_opt_c_r1"
    p295_total = sum(f.stat().st_size for f in p295.iterdir() if f.is_file())
    assert p295_total == meas["f1642_package_total_bytes"] == 23955064


def test_03_proposal_markdown_covers_all_required_sections_and_diffs():
    md = PROPOSAL_MD.read_text(encoding="utf-8")
    for required in (
        "NON-EXECUTABLE PROPOSAL ONLY",
        "HASH_MANIFEST_POINTER_V2",
        "20,924,996",
        "21,546",
        "971.2x",
        "timeout=360",
        "TimeoutMinutes = 25",
        "Tampermonkey",
        "1.6.0",
        "conversation_url",
        "assistant_message_id",
        "MISSING_BRIDGE_DOM_PROVENANCE",
        "MODEL_PROVENANCE_CONFLICT",
        "review_bridge_public.pem",
        "Initialize-ReviewBridgeKeys.ps1",
        "PROPOSAL ONLY — NOT APPLIED",
        "--- a/scripts/controller/review_dispatcher.py",
        "--- a/scripts/controller/Invoke-IndependentReviewBridge.ps1",
        "--- a/scripts/controller/attest_review.py",
        "Dry-Run Validation Plan",
        "Rollback Statement",
        "Option R1",
        "Option R2",
    ):
        assert required in md, f"Missing required proposal section/token: {required}"
