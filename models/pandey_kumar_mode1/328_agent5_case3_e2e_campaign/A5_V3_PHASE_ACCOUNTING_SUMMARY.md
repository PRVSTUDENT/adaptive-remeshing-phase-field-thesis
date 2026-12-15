# Agent 5 v3 phase accounting and hold-gate wiring summary (offline, 0 PBS)

Operation: `A5_E2E_REAL_PIPELINE_WIRING_V3` (priority P1)
Review: `HND-C22R-C07RECON-20261215-001`, finding ORCH42-09 and clarification 2
Scope: offline only, 0 PBS, no SSH, no solver launch, no production script/HPC changes, no commit, no PAD publication.

## Findings addressed

| Requirement | Implementation | Behavioral evidence |
|---|---|---|
| Derive campaign budget from admissible hold/forward architecture, not fixed 2/cycle | `derive_cycle_job_plan`, `derive_campaign_accounting`, `CampaignEnvelope.cycle_job_plan`, `CampaignEnvelope.required_jobs`; envelope validates caps against derived required jobs | `TestPhaseAccounting` (5 tests), `TestEnvelope.test_phase_accounting_fields_required_and_uel_bound` |
| Separate hold-only + authenticated restart = at least 2 solve launches + required datachecks | Separate plan always emits `HOLD_SOLVE` and `FORWARD_SOLVE`; `HOLD_DC`/`FORWARD_DC` are explicit-boolean optional slots | `test_separate_plan_two_or_more_solves_and_datacheck_variants`, `test_datacheck_requirements_must_be_explicit_booleans` |
| Combined deck requires qualified enforcement predicate | `combined_hold_enforcement_qualified` requires `qualified`, `enforces_hold_acceptance_before_step2`, mechanism/authority identity and authenticated evidence hash; envelope and plan fail closed | `test_combined_deck_requires_qualified_enforcement_predicate`, `test_combined_envelope_requires_qualified_predicate` |
| Mandatory hold acceptance before forward | `evaluate_hold_acceptance` + `_backend_cycle` gate: failing hold returns blocking issues and submits no forward slot | `test_failing_hold_gate_blocks_forward` (6 failure modes), `test_forward_solve_preconditions_require_hold_evidence` |
| External-predecessor binding + Decision A identity preconditions | `evaluate_solve_preconditions` called by `submit_once` and `_backend_cycle`; missing/malformed binding or Decision A identity blocks SOLVE | `test_missing_external_predecessor_blocks_solve`, `test_missing_or_mismatched_decision_a_blocks_solve` |
| Consumed allowance blocks; no automatic retries | Phase-aware ledger budget (`hold_solves`, `forward_solves`, `datachecks`, total); ambiguous submission stays ABANDONED and consumes allowance | `test_consumed_allowance_blocks_solve`, `test_no_automatic_retries_on_hold_failure`, `test_ambiguous_hold_submission_is_not_retried` |
| Correct envelope/accounting documentation; do not claim 18 PBS authorized | Updated `CAMPAIGN_ENVELOPE_V1.json`, `FINITE_EXECUTION_ENVELOPE_PROPOSAL.json`, `CONTROLLER_COMPATIBILITY_ANALYSIS.md`; new `PHASE_JOB_ACCOUNTING_MODEL_V1.json` | all accounting records mark `authorized_pbs = 0` and invalidate the 18-PBS assumption |

## Key design decisions

1. **Phase is explicit in the ledger.** Every job carries `phase` (`HOLD`, `FORWARD`, `COMBINED`) and `kind` (`DATACHECK`, `SOLVE`). Budget checks count `hold_solves` and `forward_solves` separately; a solve without a registered phase fails closed.
2. **Envelope must cover the derived requirement.** `CampaignEnvelope` rejects caps smaller than the derived per-cycle plan x `max_cycles`, and rejects combined architecture without a qualified predicate or with allocated hold-only solves.
3. **Hold acceptance is a real gate, not a retrospective audit.** `HOLD_SOLVE` harvest is evaluated by `evaluate_hold_acceptance` before any `FORWARD_DC`/`FORWARD_SOLVE` slot is even considered; forward SOLVE preconditions additionally require authenticated hold acceptance evidence.
4. **Every SOLVE is fail-closed on external predecessor + Decision A identity.** The contract follows clarification 1 (`mode1-qualified-batch-v2`, one SOLVE job, `depends_on=[]`, authenticated receipt/input/UEL hashes, `max_submissions=1`, `retry=false`) and rejects stale/unknown/placeholder values. This is an engine precondition model only; Agent 3's production controller correction is still required.
5. **No retries and no capacity release on ambiguity.** Ambiguous submissions remain `ABANDONED` and consume budget until authenticated reconciliation; terminal gate failure never resubmits.
6. **Accounting never authorizes PBS.** `derive_campaign_accounting` returns `authorized_pbs: 0`; all proposal JSON keeps the zero/placeholder authorization binding.

## Verification

`python -m unittest models.pandey_kumar_mode1.328_agent5_case3_e2e_campaign.test_campaign_orchestrator_offline -v` -> **45 tests OK** (see `TEST_LOG_v3.txt`). Tests are SYNTHETIC with mocked scheduler/Abaqus boundaries; they are software-behavior evidence, not physical numerical validation.

## Declared limitations / blockers (unchanged)

- No PBS consumed, no execution performed, no production controller deployment authorized.
- `frozen CE8D5EDC` restart semantics and exact datacheck requirements per phase remain to be established by Agent 6 / Agent 3; the envelope flags are explicit inputs, not claims.
- Agent 3 must still deliver the narrowly scoped standalone SOLVE external-predecessor binding qualification in the production controller.
- C00 deck candidate authentication caveat (329 `C00_AUTHENTICATION.json`) and `LIVE_N3_N5_ENABLED=False` remain execution blockers.
- Master goal remains OPEN.
