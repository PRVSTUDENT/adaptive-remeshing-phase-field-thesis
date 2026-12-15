# Controller compatibility analysis (Agent 5 v2 closure)

Scope: can an automated multi-cycle campaign run through the existing controller without weakening it? Offline only, 0 PBS.

## What the existing controller enforces

- `scripts/hpc/mode1_execution_gate.py`: every named batch is validated with `max_submissions` 1–2, per-job `max_submissions==1`, bound input/purpose, reservation binding and once-only accounting in `project_coordination/MODE1_EXECUTION_LEDGER.json`.
- `scripts/hpc/Invoke-Mode1Execution.ps1`: sole qualified entrypoint; technical preflight, notification readiness, no direct `qsub`.
- `hpc_controller.Case3SequentialCampaignController` (312): `prepare_next_cycle_from_accepted_donor` authenticates predecessor audit, donor hashes, tracker gates (no-healing, residuals, bounds, hold force) and PBS budget; `LIVE_N3_N5_ENABLED = False` blocks cycles ≥ 2.

## Submission-count implication (important for the envelope)

Each accepted adaptive cycle = **DATACHECK + SOLVE** (2 PBS) on the frontier mesh, plus any re-equilibration job. A fresh C00 start needs at least an initial analysis job, and fixed-load re-equilibration may add a job per cycle. Therefore an 8-cycle envelope at 16 PBS is only exactly sufficient if every cycle uses exactly DC+SOLVE with no re-equilibration job. If re-equilibration requires its own submission, the cap must be raised (e.g. 24) or cycles reduced (e.g. 5). This is declared, not silently assumed; the envelope is `PROPOSED_NOT_AUTHORIZED`.

## Minimum compatible change (if the final review authorizes execution)

1. Envelope-scoped reservation set: each cycle's DC/SOLVE consumes from the finite envelope recorded in the ledger, without a per-job bridge round-trip.
2. A per-cycle manifest generator that emits DC and SOLVE manifests with the frozen adapter (`mode1-qualified-batch-v2`) and unique job names `C3-A5-<campaign>-C<NN>-DC|SOLVE`.
3. Explicit enabling of continuation only for cycles inside the authenticated envelope (a scoped flag), never flipping global `LIVE_N3_N5_ENABLED` production-wide.

No gate is weakened or bypassed; `Invoke-Mode1Execution.ps1` remains the only submission route.
