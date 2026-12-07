#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Reconciled offline verification suite for the GAP-F1640-10 Option R1
implementation record and reconciled proposal invariants (GAP-GAP10-PROP-01..03).

Verifies:
1. All 12 non-controller referenced sources (packages 294/295, frozen UEL CE8D5EDC,
   F1640 opdef, Invoke-ChatGPTBridge.ps1, Invoke-Mode1Execution.ps1, public PEM, etc.)
   remain bitwise untouched.
2. The 3 implemented controller scripts + registered F1642 opdef match their pinned
   post-implementation SHAs.
3. Shipped review_dispatcher.packet() reproduces the exact reconciled compact byte
   counts (F1640: 21,560 B; F1642: 20,817 B), fingerprints, and GAP-GAP10-PROP-01..03
   closures across MD, JSON, and code.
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


def test_01_r1_implementation_boundaries_and_pinned_hashes():
    assert PROPOSAL_JSON.is_file() and PROPOSAL_MD.is_file()
    prop = json.loads(PROPOSAL_JSON.read_text(encoding="utf-8"))

    assert prop["status"] == "IMPLEMENTED_ON_BRANCH_OFFLINE_VALIDATED_PENDING_REVIEW"
    assert prop["applied"] is True
    assert prop["controller_files_modified"] == 3
    assert prop["opdef_files_registered"] == 1
    assert prop["f1640_opdef_modified"] is False
    assert prop["package_294_modified"] is False
    assert prop["package_295_modified"] is False
    assert prop["frozen_uel_modified"] is False
    assert prop["shared_engines_modified"] is False
    assert prop["datachecks_executed"] == 0
    assert prop["solver_runs_executed"] == 0
    assert prop["pbs_submissions"] == 0
    assert prop["receipts_fabricated"] == 0
    assert prop["tampermonkey_v1_6_0_installed_by_user"] is False
    assert prop["master_goal_status"] == "OPEN"

    assert len(prop["pre_implementation_baseline_sources"]) == 15
    for rel, expected_sha in prop["pinned_unmodified_non_controller_sources"].items():
        fpath = REPO_ROOT / rel
        assert fpath.is_file(), f"Missing unmodified source: {rel}"
        assert _sha256_upper(fpath) == expected_sha, f"Unmodified source changed: {rel}"

    for rel, expected_sha in prop["post_implementation_modified_and_new_sources"].items():
        fpath = REPO_ROOT / rel
        assert fpath.is_file(), f"Missing implemented source: {rel}"
        assert _sha256_upper(fpath) == expected_sha, f"Implemented source hash mismatch: {rel}"


def test_02_shipped_compact_packets_reconcile_gap_prop_02_and_03():
    prop = json.loads(PROPOSAL_JSON.read_text(encoding="utf-8"))
    meas = prop["empirical_measurements"]

    pkt_f1640 = packet(REPO_ROOT, "method_c_c5_c6_f1640_hpc_datacheck_and_single_job")
    assert pkt_f1640["evidence_mode"] == "HASH_MANIFEST_POINTER_V2"
    assert pkt_f1640["evidence"] == {}
    assert len(pkt_f1640["hashes"]) == meas["f1640_source_count"] == 27
    assert len(canonical(pkt_f1640)) == meas["f1640_compact_canonical_bytes"] == 21560
    assert pkt_f1640["fingerprint"] == meas["f1640_shipped_compact_fingerprint"]
    assert "pinned_commit_sha" not in pkt_f1640

    pkt_f1642 = packet(REPO_ROOT, "method_c_c5_c6_f1642_hpc_datacheck_and_single_job")
    assert pkt_f1642["evidence_mode"] == "HASH_MANIFEST_POINTER_V2"
    assert pkt_f1642["evidence"] == {}
    assert len(pkt_f1642["hashes"]) == meas["f1642_source_count"] == 24
    assert len(canonical(pkt_f1642)) == meas["f1642_compact_canonical_bytes"] == 20817
    assert pkt_f1642["fingerprint"] == meas["f1642_shipped_compact_fingerprint"]
    assert pkt_f1642["pinned_commit_sha"] == meas["f1642_pinned_commit_sha"] == "305428180b222903c517edd15fb80d228c9360a3"


def test_03_proposal_markdown_reconciles_gap_prop_01_02_03():
    md = PROPOSAL_MD.read_text(encoding="utf-8")
    for required in (
        "3688",
        "29722",
        "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
        "21,560",
        "970.5x",
        "20,817",
        "GAP-GAP10-PROP-02",
        "GAP-GAP10-PROP-03",
        "HASH_MANIFEST_POINTER_V2",
        "timeout=360",
        "TimeoutMinutes = 25",
        "MISSING_BRIDGE_DOM_PROVENANCE",
        "MODEL_PROVENANCE_CONFLICT",
        "Rollback Statement",
    ):
        assert required in md, f"Missing reconciled proposal token: {required}"
    assert "3513" not in md
    assert "github_blob_url" not in md
