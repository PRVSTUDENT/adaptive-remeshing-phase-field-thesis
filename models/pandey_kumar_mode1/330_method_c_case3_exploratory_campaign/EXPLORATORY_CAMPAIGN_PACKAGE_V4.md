# Case 3 Exploratory Campaign — Shared-Engine Integration V4

**Operation:** `CASE3_EXPLORATORY_SHARED_ENGINE_INTEGRATION_V4`
**Authority:** validated independent review `HND-CASE3-EXPLORATORY-CAMPAIGN-V3-20261215-001`
(decision `REJECT` for the V3 execution release; action `CONTINUE`)
**Owner:** AGENT_05
**PBS consumed:** 0 — offline integration and test verification only
**Master goal:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` OPEN

## 1. What changed

The V3 exploratory subclass (`case3_exploratory_orchestrator.py`, commit
`11e45f7ef`) is preserved byte-for-byte as historical evidence. It is **not**
the executable entrypoint any more: the V3 independent review found that it
inherited the legacy 290 `execute()` loop and hence never ran its corrected
helpers (EXP-V3-F01..F08).

The new executable entrypoint is
`case3_exploratory_shared_engine_adapter.py`, a thin **composition** adapter
around the existing Agent 5 shared campaign engine
(`328_agent5_case3_e2e_campaign/campaign_engine.py`):

- no inheritance from `Case3SingleJobOrchestrator`;
- `adapter.execute()` raises `LegacyExecuteUnavailable`;
- all control flow, phase accounting, ledger, checkpoint promotion and gates
  come from `campaign_engine.Case3CampaignOrchestrator`;
- the shared operative-irreversibility dependency (Agent 1/6, ORCH57 contract
  and Agent 6 experimental source identity) is an explicit dependency whose
  three native gates default to `DEPENDENCY_BLOCKED`;
- C06 donor authentication reads the original local terminal artifacts and
  verifies them against the solve-receipt SHA-256 values;
- no numerical operator is copied or re-implemented in directory 330;
- the unregistered `energy_residual < 0.1` acceptance condition is absent.

## 2. C06 start configuration and accounting

- Starting donor: job `1428721.mmaster02` (C06), Step-2 terminal increment 269.
- Local terminal artifacts authenticated (`V4_C06_DONOR_AUTHENTICATION.json`):
  `.sta`, `.msg`, `.dat`, exec record and stdout match the receipt hashes;
  `.sta` ends with `THE ANALYSIS HAS COMPLETED SUCCESSFULLY`.
- ODB is remote only and is explicitly marked
  `REMOTE_ONLY_NOT_AUTHENTICATED_LOCALLY`; history remains `TRIAL_PROXY`.
- Architecture: `SEPARATE_HOLD_AND_AUTHENTICATED_RESTART_V1`, datachecks not
  separately required (2 SOLVE launches per adaptive cycle:
  `HOLD_SOLVE` + `FORWARD_SOLVE`).
- Proposed launch ceiling: 10. With 2 launches/cycle the budget allows at most
  5 complete adaptive cycles (C07..C11), so the 10-additional-cycle target
  stops before C16. This is accounting only, not an authorization.
- Registered acceptance definitions are unchanged: force continuity ±5 %,
  1e-7 damage no-healing tolerance, shared energy acceptance, feasibility
  1e-7.

## 3. Native dependency status

`adapter.dependency_classification()` reports `DEPENDENCY_BLOCKED` with three
machine-readable categories (see `V4_DEPENDENCY_BLOCKED_CLASSIFICATION.json`):

1. `OPERATIVE_DAMAGE_OBSTACLE_NOT_QUALIFIED`
2. `COMMITTED_HISTORY_PROVENANCE_NOT_QUALIFIED`
3. `ENFORCEABLE_HOLD_INTERFACE_NOT_QUALIFIED`

The shared contract and Agent 6 source identity are authenticated; offline
IRR tests never substitute for native qualification. Physical execution is
refused by the shared engine with zero submissions and zero cycle callbacks.

## 4. V4 integration test matrix

Command: `python -m pytest -q test_v4_shared_engine_integration.py`
Result: `13 passed, 8 subtests passed` (`V4_TEST_LOG.txt`, `V4_TEST_MATRIX.json`).
V4-T02, T03, T04, T05, T06, T07, T08 and T09 exercise the actual shared
campaign engine `run()` pathway through the adapter; the helper-only
arithmetic control is explicitly classified `HELPER_ONLY` (V4-T12).

- V4-T01 legacy execute unreachable.
- V4-T02 three consecutive synthetic adaptive cycles, shared engine loop.
- V4-T03 failed transfer audit blocks promotion and later execution.
- V4-T04 failed hold acceptance gives zero forward execution calls.
- V4-T05 extraction exception / invalid terminal receipt preserves accepted donor.
- V4-T06 launch accounting stops at the 10-launch ceiling; 11th rejected.
- V4-T07 missing/nonfinite/unauthenticated evidence rejected.
- V4-T08 local healing > 1e-7 rejected with unchanged global maximum.
- V4-T09 C06 additional-cycle semantics and budget-limited stop before C16.
- V4-T10 explicit `DEPENDENCY_BLOCKED`; zero submissions.
- V4-T11 immutable UEL/deck/contract/C06 receipt identities unchanged.
- V4-T12 pathway vs helper-only distinction verified.

## 5. Preserved artifacts and next review condition

`EXPLORATORY_CAMPAIGN_MANIFEST_V4.json` records exact SHA-256 identities for
the adapter, test matrix/log, shared engine/backend/dependency gate, shared
contract, Agent 6 source, frozen UEL `CE8D5EDC…`, C06 receipt, and the
preserved V3 files. No production deployment, remote staging, PBS submission,
threshold change or retry occurred.

Per the V3 review, a new independent review is requested only when the
actual shared-engine integration evidence, authenticated C06 evidence (ODB),
or materially changed dependency qualification justifies it. The native
Agent 1/6 interfaces remain the explicit blocker for physical continuation.
