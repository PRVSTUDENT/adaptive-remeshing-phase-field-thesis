"""Named-job once-only accounting must survive manifest-hash edits.

Regression for the V1/V2 overrun: once-only was keyed by manifest SHA, so
editing a manifest re-qualified already-consumed DC/SOLVE jobs. The durable
identity is (campaign, variant, kind) with kind normalization.
"""
import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "hpc"))
import mode1_execution_gate as gate


def _batch():
    return {
        "batch_name": "M1_C22V3_P20_BATCH",
        "campaign_id": "CASE3_C22_V3_MATCHED_INCREMENT_DIAGNOSTIC",
        "jobs": [
            {"id": "M1_C22V3_P20_DC", "job_kind": "DATACHECK_BOOTSTRAP"},
            {"id": "M1_C22V3_P20", "job_kind": "SOLVE"},
        ],
    }


def test_fresh_v3_identities_not_consumed():
    data = {"batches": {}}
    named = gate.named_job_ledger(data, ROOT)
    for job in _batch()["jobs"]:
        ident = gate.named_job_identity(_batch(), job)
        assert ident not in named


def test_consumed_identity_blocks_under_hash_and_kind_mutation():
    data = {"batches": {}}
    named = gate.named_job_ledger(data, ROOT)
    batch = _batch()
    ident = gate.named_job_identity(batch, batch["jobs"][1])
    named[ident] = {"count": 1, "job_ids": ["M1_C22V3_P20"], "manifest_keys": ["OLDHASH"], "events": []}
    data["named_jobs_backfilled"] = True
    # Same job, mutated manifest (simulating hash edit) and relabeled kind.
    mutated_batch = copy.deepcopy(batch)
    mutated_batch["batch_name"] = "M1_C22V3_P20_BATCH_EDITED"
    mutated_job = {"id": "M1_C22V3_P20", "job_kind": "SOLVE"}
    # Campaign id is stable across edits -> identity must still collide.
    assert gate.named_job_identity(mutated_batch, mutated_job) == ident
    dc_job = {"id": "M1_C22V3_P20_DC", "job_kind": "DATACHECK"}
    assert gate.named_job_identity(batch, dc_job) == gate.named_job_identity(
        batch, {"id": "M1_C22V3_P20_DC", "job_kind": "DATACHECK_BOOTSTRAP"}
    )


def test_backfill_preserves_history_without_reset():
    data = gate.read_ledger(ROOT)
    before = copy.deepcopy(data.get("batches", {}))
    named = gate.named_job_ledger(data, ROOT)
    # Historical batches untouched by backfill.
    assert data.get("batches", {}) == before
    # At least the V2 F111 solve is recorded as consumed under some identity.
    hits = [k for k, v in named.items() if "M1_C22_V2_F111" in v.get("job_ids", [])]
    assert hits, "V2 F111 consumption must be backfilled, not erased"
    assert all(named[h]["count"] >= 1 for h in hits)
