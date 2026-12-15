# Agent 5 v6 — Staged Case 3 backend integration (offline, 0 PBS)

Operation: **A5_CASE3_STAGED_BACKEND_INTEGRATION_V6 (P1)**
Basis: `project_coordination/bridge_thesis_review/HND-C22R-ORCH47-20261215-001.validated-response.json`
(decision APPROVE; findings ORCH47-A5-04 *REQUIRED_INTEGRATION*, ORCH47-A5-03, ORCH47-A6-01..06).

Offline only: 0 PBS, no SSH, no solver, no production-script/HPC edits, no commit, no PAD.
Agent 6 / Agent 3 files read-only. `campaign_engine.py` and `state_abi.py` unchanged.

## 1. What was integrated

`case3_backend.py` (modified) + `staged_phase_machine.py` (new) now implement the staged
workflow as a **fail-closed phase state machine**:

```
HOLD_DATACHECK  ->  HOLD_SOLVE  ->  TERMINAL_HOLD_GATE  ->  FORWARD_RESTART_DATACHECK  ->  FORWARD_RESTART_SOLVE
   frozen CE8D5EDC     frozen CE8D5EDC     accepted hold receipt      experimental C1364CE1      experimental C1364CE1
```

* **Explicit transitions** (`StagedCycleMachine`): legal-transition table plus a predecessor
  rule. A stage may be *prepared* once its predecessors exist, but may never be **submitted
  or accepted** before every predecessor stage is `ACCEPTED`.
* **Hold acceptance gate**: `evaluate_terminal_hold_gate()` grades the completed hold
  (registered `campaign_engine.evaluate_hold_acceptance` gates), authenticates the hold
  manifest, parses and verifies the committed-state snapshot, and only then issues a
  self-hashed `A5_HOLD_ACCEPTANCE_RECEIPT_V1`.
* **Refusal to launch forward without an accepted receipt**: `authorize_forward_stage()`
  and `prepare_forward_stage()` refuse any forward stage without a valid authorization;
  `build_forward_authorization()` raises if the receipt `gate_status != PASS`; every
  forward PBS stage also re-checks `machine.forward_authorized_state()`.
* **Oldjob / restart linkage**: `oldjob_pbs_job_id` must equal the staged machine's recorded
  hold **SOLVE** job id (never the hold DATACHECK job); the linkage pins the
  predecessor receipt hash, the hold-acceptance receipt hash, the `.res/.mdl/.stt/.prt`
  hashes **and** the snapshot sha256 (Agent 6 A6-C07-RC-04).
* **Experimental identity**: forward manifests pin `C1364CE1` as
  `experimental_uel_sha256` with `uel_identity_class = EXPERIMENTAL_NOT_PRODUCTION` and
  `production_uel_replacement_authorized = false`; `frozen_uel_sha256` stays `CE8D5EDC`.
  The hold stages keep the frozen production identity (unchanged behaviour).
* **Per-stage receipts**: `A5_STAGED_STAGE_RECEIPT_V1` (self-hashed), `A5_STAGED_CYCLE_RECORD_V1`,
  all recording `pbs_authorized = 0`, `pbs_consumed = 0`.
* **Deterministic inputs**: `build_forward_restart_deck()` derives the forward-restart input
  from the committed C07 deck (Agent 6 `forward_restart_deck_spec`: `*HEADING` + title +
  `*RESTART, READ, STEP=1` + the Step-2 block verbatim minus `MISESERI/MISESAVG`, CRLF kept).

## 2. Fail-closed test matrix (all new tests pass)

| Requested case | Represented by |
|---|---|
| missing committed history | `MISSING_COMMITTED_HISTORY` — no snapshot, incomplete snapshot identity, `record_count = 0`, missing restart-file set, missing snapshot sha256 in the linkage |
| incorrect oldjob | `INCORRECT_OLDJOB` — other job, hold DATACHECK job, empty/UNKNOWN, receipt-binding mismatch, tampered authorization |
| corrupted snapshots | `CORRUPTED_SNAPSHOT` — truncated file, wrong magic, wrong version, record-count mismatch, tampered payload (digest mismatch), non-finite / out-of-range d, H < 0 |
| stale or failed hold receipts | `STALE_HOLD_RECEIPT` (age, future, superseded/replayed, other cycle, forward-input binding) and `FAILED_HOLD_RECEIPT` (gate FAIL, unresolved gate issues, synthetic predecessor, tampered self-hash, wrong hold UEL identity, non-production evidence class) |
| mismatched experimental UEL hashes | `MISMATCHED_EXPERIMENTAL_UEL` — tampered candidate `.for` bytes, authorization pinning the frozen UEL, snapshot producer not snapshot-capable, snapshot produced by a different identity without established compatibility |
| invalid restart increments | `INVALID_RESTART_INCREMENT` — `*RESTART, READ, STEP=0/2`, hold terminal step/increment < 1, non-integer, snapshot step/increment mismatch, forward `INC` cap too small, first forward increment ≠ hold terminal + 1 |
| ambiguous submission receipts | `AMBIGUOUS_SUBMISSION_RECEIPT` — no / empty / `UNKNOWN` PBS id, non-dict runner output, wrong stage tag; the attempt is consumed and never resubmitted |
| duplicate execution attempts | `DUPLICATE_EXECUTION_ATTEMPT` — second submit of a stage, second `record_attempt`, second authorization for the same stage/cycle, second binding of a hold receipt |

Also asserted: `FORWARD_WITHOUT_ACCEPTED_HOLD_RECEIPT`, `RESTART_COMPATIBILITY_UNESTABLISHED`,
`COMBINED_IN_PROCESS_GATE_NOT_GOVERNING`, restore-contract evidence (`A6-RESTORE:` line required
in the forward SOLVE log; `A6-FATAL` refused), no silent downgrade to `TRIAL_PROXY`.

**Test results (local, offline): 128 passed / 0 failed**
* `test_state_abi_and_backend.py` + `test_campaign_orchestrator_offline.py`: **71 passed** (existing regressions, unchanged)
* `test_staged_backend_v6.py`: **57 passed** (new)
* Log: `TEST_LOG_v6.txt`

## 3. Architecture feasibility aligned with Agent 6 / ORCH47

* Separated **hold → acceptance gate → authenticated restart** is the preferred route
  (`architecture_decision_record()`), matching Agent 6 candidate B and ORCH47's review summary.
* The **combined in-process gate is not governing** — `COMBINED_DECK_SINGLE_SOLVE` and the
  `COMBINED` phase are refused outright by the staged machine and the authorized forward path.
* **Frozen `CE8D5EDC` restart compatibility is not assumed.** The snapshot producer identity is
  *derived* from the authenticated hold manifest, so the ORCH47 four-launch package
  (frozen hold + experimental restart) fails closed at the gate with
  `MISMATCHED_EXPERIMENTAL_UEL` — reproducing Agent 6 v2 finding **A6-C07-RC-01**
  (0 of 11 required state items available from the frozen hold) without any code change.
* The isolated alternative the review asked for is supported as a second configuration,
  `STAGED_EXPERIMENTAL_HOLD_AND_RESTART_V1` (= Agent 6 **ALT-A1**): the same candidate identity
  runs the hold step, so producer and consumer are the same reviewed build. It is
  explicitly marked `EXPERIMENTAL_NOT_PRODUCTION`, `physical_release_authorized: false`.
* A cross-identity snapshot is accepted **only** with an authenticated
  `restart_compatibility` record of status `ESTABLISHED` carrying an evidence hash;
  inferring compatibility from unchanged constitutive equations is rejected.
* Agent 6 v2 cross-checks reproduced byte for byte:
  * forward-restart input `818103B3CBC9FA436AB1656C34011CB607D68D267EDC1EA27C9CDDE2F174D224` (474 B, 20 lines, pinned by STAGE3/STAGE4 of both v2 packages),
  * hold-only deck `64450983…` (Agent 6 final, `FREQUENCY=1`) and `7CB9E80D…` (Agent 6 proposal preview, `FREQUENCY=0`).
* Every hold receipt and forward authorization carries the **open release preconditions**
  (PRECOND-1..5, A6-C07-RC-03/04/05/07, ORCH47-C07-01) and never claims them satisfied.
* A forward datacheck without the `A6-RESTORE` line is recorded as the evidence boundary
  `UEXTERNALDB_NOT_INVOKED_IN_DATACHECK` and is never treated as restoration evidence
  (A6-C07-RC-07); the forward SOLVE log remains the only restoration evidence.

## 4. Files

New (all under `models/pandey_kumar_mode1/328_agent5_case3_e2e_campaign/`):
* `staged_phase_machine.py` — `6C336F987859F25BF0AC520872F173FE9651FCA8501BAED02DADF71EE8C5B953`
* `test_staged_backend_v6.py` — `BC77F865C4F660AFE634DC2827FDE5E5D82982C97B7F73A01344B7F3CC0414FE`
* `TEST_LOG_v6.txt` — `2CE10F1C7A114B2ED676036F60B7A0F598AB270295A51E38287B1C389EFB0504`
* `A5_V6_STAGED_BACKEND_INTEGRATION_V1.json` — evidence record (hashes, categories, blockers)
* `A5_V6_STAGED_BACKEND_INTEGRATION_SUMMARY.md` — this file

Modified: `case3_backend.py` — `17797FC4FDDF6A88E70E0E78B7755CFD658A6AAC1CD6DE70A0077D2EA121C45A`

Not modified: `campaign_engine.py` (`D074B6D4…`), `state_abi.py` (`2CB6D031…`), existing tests,
all Agent 6 / Agent 3 files, `scripts/hpc/*`, the frozen UEL `CE8D5EDC`, the C07 decks.

## 5. Blockers and next step

Execution remains impossible and unauthorized (0 PBS). Blocking findings kept open:
A6-C07-RC-01 (ORCH47-A6-05, frozen hold cannot produce the committed snapshot),
A6-C07-RC-03 (silent zero-committed-state path), A6-C07-RC-04 (snapshot not in the restart
file set), A6-C07-RC-05 (ABI/release identity), A6-C07-RC-07 (datacheck ≠ restoration
evidence), ORCH47-C07-01 (Agent 1 common-coordinate closure), ORCH47-A6-03/04/06 (native
Abaqus restart semantics unverified).

Next step: independent review of (a) this staged backend + fail-closed matrix,
(b) Agent 6 v2 A6-C07-RC-01 incompatibility proof, (c) the ALT-A1 single-identity package and
PRECOND-1..5. Only then consider a bounded four-launch execution request.
