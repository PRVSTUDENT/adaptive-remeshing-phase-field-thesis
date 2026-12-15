# Controller compatibility analysis (Agent 5 v2/v3 closure)

Scope: can an automated multi-cycle campaign run through the existing controller without weakening it? Offline only, 0 PBS.

## What the existing controller enforces

- `scripts/hpc/mode1_execution_gate.py`: every named batch is validated with `max_submissions` 1–2, per-job `max_submissions==1`, bound input/purpose, reservation binding and once-only accounting in `project_coordination/MODE1_EXECUTION_LEDGER.json`.
- `scripts/hpc/Invoke-Mode1Execution.ps1`: sole qualified entrypoint; technical preflight, notification readiness, no direct `qsub`.
- `hpc_controller.Case3SequentialCampaignController` (312): `prepare_next_cycle_from_accepted_donor` authenticates predecessor audit, donor hashes, tracker gates (no-healing, residuals, bounds, hold force) and PBS budget; `LIVE_N3_N5_ENABLED = False` blocks cycles ≥ 2.

## Submission-count implication (ORCH42-09 corrected phase model)

The earlier v2 note ("each accepted adaptive cycle = DATACHECK + SOLVE (2 PBS)") is **retracted**: it silently assumed a combined deck and did not enforce mandatory hold acceptance before forward advancement. The campaign engine now derives the per-cycle job plan from the declared architecture (`campaign_engine.derive_cycle_job_plan`):

- **SEPARATE_HOLD_AND_AUTHENTICATED_RESTART_V1 (preferred, admissible default)**:
  `HOLD_DC? -> HOLD_SOLVE -> hold acceptance gate -> FORWARD_DC? -> FORWARD_SOLVE`.
  Every adaptive cycle therefore requires **at least 2 numerical SOLVE launches** (`HOLD_SOLVE`, `FORWARD_SOLVE`) plus any **explicitly declared** datacheck slots (`HOLD_DC`, `FORWARD_DC`).
  Derived 8-cycle scenarios: 16 PBS (no additional datacheck), 24 PBS (hold datacheck only), 32 PBS (both phase datachecks). These are conditional accounting scenarios, **not authorizations**; C00 initialization jobs are additional if separately required.
- **COMBINED_DECK_SINGLE_SOLVE**: one solve per cycle is admissible **only** with an explicit qualified `combined_hold_enforcement` predicate (`qualified=true`, `enforces_hold_acceptance_before_step2=true`, `mechanism_id`, `qualified_by`, authenticated `evidence_sha256`). No such mechanism is currently established, so the engine fails closed with `COMBINED_HOLD_ENFORCEMENT_NOT_QUALIFIED`.
- **Provisional 18-PBS envelope**: invalidated as a qualified envelope. It assumed two launches per cycle through the combined deck without mandatory pre-Step-2 hold enforcement.

Every SOLVE submission now carries fail-closed preconditions: exact Decision A authorization identity matching the envelope `authorization_sha256`, an authenticated external-predecessor binding (preferred `mode1-qualified-batch-v2` standalone SOLVE contract, `depends_on=[]`, once-only, no retry) and, for the forward phase, authenticated hold acceptance evidence. A failing hold gate blocks every forward slot. The envelope validator rejects any cap below the derived required jobs.

## Minimum compatible change (if the final review authorizes execution)

1. Envelope-scoped reservation set: each cycle's derived phase slots consume from the finite envelope recorded in the ledger, without a per-job bridge round-trip.
2. A per-cycle manifest generator that emits one manifest per derived phase slot with the frozen adapter (`mode1-qualified-batch-v2`) and unique job names `C3-A5-<campaign>-C<NN>-<SLOT>` (`HOLD_DC`, `HOLD_SOLVE`, `FORWARD_DC`, `FORWARD_SOLVE`).
3. Agent 3's scoped standalone SOLVE external-predecessor binding correction must be deployed before any forward/standalone SOLVE can pass the live controller gate.
4. Explicit enabling of continuation only for cycles inside the authenticated envelope (a scoped flag), never flipping global `LIVE_N3_N5_ENABLED` production-wide.

No gate is weakened or bypassed; `Invoke-Mode1Execution.ps1` remains the only submission route.
