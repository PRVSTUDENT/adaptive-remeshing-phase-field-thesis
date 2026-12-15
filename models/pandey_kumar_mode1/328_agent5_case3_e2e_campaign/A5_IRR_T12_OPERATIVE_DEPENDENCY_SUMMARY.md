# Agent 5 — IRR-T12 operative-irreversibility dependency integration (offline)

**Operation:** `METHOD_C_SHARED_OPERATIVE_IRREVERSIBILITY_EXPERIMENTAL_CLOSURE_V1`
**Authority:** `HND-C22R-ORCH57-20261215-001`
**Owner:** AGENT_05 (shared campaign engine consumer)
**PBS:** 0 — offline only; physical execution blocked

## 1. What was added

The Agent 5 shared campaign engine now consumes the finalized shared
operative-irreversibility interface as an explicit dependency. The numerical
enforcement operator is **not** re-implemented: the gate only authenticates
the Agent 1/6 contract and Agent 6 source identity and evaluates the
qualification status.

- `operative_irreversibility_dependency.py` (new): authenticates
  `SHARED_CONTRACT_FINAL_METHOD_C_OPERATIVE_IRREVERSIBILITY_V1.json`
  (SHA-256 `13D2B998…`) and the Agent 6 experimental source
  (SHA-256 `AB5267E1…`, content anchor `9A9188B3…`), and evaluates three
  required native gates:
  - `operative_damage_obstacle` → `OPERATIVE_DAMAGE_OBSTACLE_NOT_QUALIFIED`
  - `committed_history_provenance` → `COMMITTED_HISTORY_PROVENANCE_NOT_QUALIFIED`
  - `enforceable_hold_interface` → `ENFORCEABLE_HOLD_INTERFACE_NOT_QUALIFIED`
- Only an authenticated record with `status=QUALIFIED`,
  `evidence_class=NATIVE_ABACUS` and a hash-bound existing evidence file can
  satisfy a gate; offline/IRR synthetic results can never qualify physical
  execution.
- `campaign_engine.py`: `operative_dependency_for_env()`; refusal in
  `Case3CampaignOrchestrator.run()` (state `TERMINATED_GATE_FAILED`, zero
  cycle callbacks) and `submit_once()` (raises
  `OperativeIrreversibilityDependencyError` before any reservation).
- `case3_backend.py`: refusal in `prepare_cycle`, `prepare_phase_slot`,
  `submit`, `prepare_staged_hold_stages`, `prepare_forward_stage` and
  `submit_staged_stage`.
- Existing synthetic test envelopes explicitly declare
  `offline_synthetic: True` so the historical count remains 153 synthetic
  regression tests without weakening production refusal.

## 2. Verification

`TEST_LOG_v8_IRR_T12.txt`: `159 passed in 9.81s`
(153 pre-existing + 6 new IRR-T12 tests in
`test_irr_t12_operative_dependency_refusal.py`).

Evidence record: `A5_IRR_T12_OPERATIVE_DEPENDENCY_RESULT.json`
(dependency classification `DEPENDENCY_BLOCKED`; all three gates unqualified;
zero PBS; `physical_execution_authorized=false`).

## 3. Related V4 package

The exploratory campaign consolidation directed by
`HND-CASE3-EXPLORATORY-CAMPAIGN-V3-20261215-001` is in directory 330:
`case3_exploratory_shared_engine_adapter.py`, `test_v4_shared_engine_integration.py`
(13 passed, 8 subtests), `EXPLORATORY_CAMPAIGN_MANIFEST_V4.json`, and
`V4_TEST_MATRIX.json`. The V3 files (commit `11e45f7ef`) remain preserved as
historical evidence.
