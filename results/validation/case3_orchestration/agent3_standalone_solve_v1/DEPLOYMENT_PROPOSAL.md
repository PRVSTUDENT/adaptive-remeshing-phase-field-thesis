# DEPLOYMENT PROPOSAL — Case 3 Standalone SOLVE External-Predecessor Qualification

- **Operation**: `CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_BINDING_V1` (P0)
- **Agent**: AGENT 3 (execution controller / runtime specialist)
- **Independent review context**: `HND-C22R-C07RECON-20261215-001` (iteration 42), finding `ORCH42-03`,
  `answers_to_open_clarifications.clarification_1_manifest_adapter_and_binding_route.required_agent3_correction`
- **Status**: OFFLINE QUALIFICATION COMPLETE — **deployment approval requested**. Production NOT modified.
- **New PBS authorized/consumed**: 0. **No SSH, no qsub, no Abaqus, no commit, no PAD publish.**

The exact corrected files live only under
`results/validation/case3_orchestration/agent3_standalone_solve_v1/deployable/` as byte-exact
deployables. `scripts/hpc/` is untouched (hash-verified before/after the qualification run).

## 1. Exact files proposed for deployment

| Status | Target path | Production SHA-256 (before) | Deployable SHA-256 (after) | Bytes |
|---|---|---|---|---:|
| MODIFIED | `scripts/hpc/mode1_execution_gate.py` | `C7387DFFCBE3924DCCCAD3DB760AA2E181D28B39349EB2299FA45E4FB3637825` | `68EF15DE3AA826315E616581E54362AE06C5176CB05A6ACE076B5B57397C126B` | 67709 |
| MODIFIED | `scripts/hpc/preflight_package49_authorization.py` | `ADC8F2B22D72C881B357A3389397D6E3FB5A2415EB455E4490CA949C6FAB0EB3` | `A037507231792B2CBB6E329017E75396D84C475CCABAC7580ECA91CAFA573E1E` | 29438 |
| MODIFIED | `scripts/hpc/Submit-Mode1Batch.ps1` | `90BDB2492F577B5F07658717AEB80879916DD4097AE7EC42A2D339691C8B9144` | `AB83B009969560E407795DB35CA534AF826B4F5CE955F54CE807CF9B26A070D5` | 14728 |
| NEW FILE | `scripts/hpc/case3_standalone_solve_binding.py` | — | `EB53EE401EA659962DF4A1B61CAD1AE370B79C5CA9B7F55581BFFD7A883483E4` | 18901 |

- Exact unified diff: `deployable/DEPLOYMENT.diff` (SHA-256 `5341C9AD8EF54533CD93CB79F41A98A04F83F96EADCCBFA3E0F28D3E4AC14B04`)
- Machine-readable manifest: `deployable/DEPLOYABLE_FILES.json`
- `scripts/hpc/Invoke-Mode1Execution.ps1`, `Invoke-Mode1Engine.ps1`, `.agents/qsub-safety-gate.ps1`,
  `.agents/scripts/Invoke-GuardedSsh.ps1` are **unchanged** (no diff needed).

Deployment = byte copy of the four deployable files onto the target paths, then re-hash verification
against the table above. Nothing else changes. Rollback = restore the three production SHA-256 files
and delete the new file.

## 2. Semantic contract introduced (explicit opt-in, exact-pinned)

A manifest activates the standalone Case 3 SOLVE route **only** by carrying
`standalone_solve_contract = "CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1"` plus
`standalone_solve_contract_key = "C07"` and matching **every** pinned field below. Any manifest
without these fields is handled exactly as before (generic v2 route unchanged). Any manifest that
carries the marker but mismatches any pinned field is rejected fail-closed (it can never fall back
to the generic `depends_on=[]` route).

### Pinned C07 contract (identical in gate, preflight, PBS verifier)

```
adapter                                      mode1-qualified-batch-v2
job_count                                   1     (job_kind SOLVE, depends_on [])
external_predecessor_required               true
external_predecessor_pbs_job_id             1428732.mmaster02
external_predecessor_reservation            RES-C3PROSP-C07-DC-325
external_predecessor_executed_manifest      C0AAB3F7   (full C0AAB3F73293472AF58837F0DB59BC65A2D5473F2899C3C2858B064488731D0D)
external_predecessor_compliance_classification  TECHNICAL_PASS_WITH_DISCLOSED_PRE_R2_NONCOMPLIANCE
external_predecessor_receipt_file           C3_PROSP_C07_DC_RECEIPT.json
external_predecessor_receipt_sha256         3E5B6BF8D2C50909592920A3DEA697C28CBB2D96922CE1F9E729D7FF8AC59724
input_sha256                                684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366
uel_sha256                                  CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6
authorization_correlation_id                HND-C22R-C07B45K-20261215-001  (exact Decision A identity)
authorization_review_sha256                 75F913236CA25BC9354A4EBA6B75524117A657CB7BD02E2F25C6528F633921EC
allowance_id                                C07_FORWARD_SOLVE_CONDITIONAL_HND-C22R-C07B45K-20261215-001
allowance_max_submissions                   1
max_submissions                             1 ; automatic_retry false
```

The Decision A record pinned by `authorization_review_sha256` is
`project_coordination/bridge_thesis_review/HND-C22R-C07B45K-20261215-001.validated-response.json`;
the gate re-opens the exact bytes, parses the inner response and requires
`correlation_id`, `decision == APPROVE`, `task_id`, `goal_id`, `decision_A.C07_forward_solve == GRANT`
and `decision_A.C07_forward_solve_status == CONDITIONAL_RELEASE_NOT_YET_EXECUTABLE`.

### Where the contract is enforced (all four layers consistently)

1. **`mode1_execution_gate.py`**
   - `case3_standalone_solve_pin(batch)` — exact opt-in predicate, fail-closed on partial/mismatch.
   - `validate_manifest` — pinned input/UEL hashes, accepted predecessor receipt file + SHA-256 in
     `files{}`, scientific dependency fields, and `verify_decision_a_record`.
   - `prepare` — requires the standalone preflight datacheck record
     `status=EXTERNAL_PREDECESSOR_ACCEPTED` with pinned DAT/receipt hashes and receipt PBS/reservation identity.
   - `verify_standalone_external_predecessor` + `dependency_error` — **replaces the
     `depends_on=[]` early-exit** for this predicate: accepted predecessor receipt bytes/identities,
     reconciled consumed predecessor identity in the named-job ledger, fresh solve named identity,
     unconsumed one-shot allowance, and full scientific review evidence (manifest-bound, predecessor-bound,
     quantitative thresholds, state checks, evidence hashes and reopened local evidence bytes).
   - `reserve` — records the one-shot allowance consumption (`allowances[allowance_id]`) and binds
     `allowance_id` + `authorization_correlation_id` into the `SUBMISSION_RESERVED` audit event.
2. **`preflight_package49_authorization.py`** — for the standalone job, verifies the **staged** accepted
   predecessor receipt bytes/identities against the pinned values and emits
   `status=EXTERNAL_PREDECESSOR_ACCEPTED` (no local datacheck of the external predecessor is re-run).
3. **`Submit-Mode1Batch.ps1`** — mirrors the exact opt-in predicate before any reservation/deployment;
   extends the outer binding gate with `$standalonePred`; deploys the scientific review evidence
   (`C3_STANDALONE_SOLVE_REVIEW.json`) and the uniquely bound `M1_MC_C3_SOLVE_BINDING.json`
   (with `job_id`, `solve_reservation_id`, manifest/deck/UEL pins, predecessor PBS/reservation/receipt
   pins, `expected_scientific_review_sha256`, `authorization_correlation_id`, `allowance_id`)
   atomically **before qsub**.
4. **`case3_standalone_solve_binding.py`** (new PBS-side verifier) — invoked by the PBS launch path
   before the solver; fails closed (exit 89) on missing/stale/unrelated/modified binding, manifest,
   deck, UEL, receipt, review or one-shot allowance evidence. Contains its own exact pin table.

## 3. Unchanged by design

Frozen UEL `CE8D5EDC…`, all registered thresholds, protected job `1424916` (not queried/touched),
serial-only UEL execution, no automatic retries, no direct qsub, existing specialized Case 3 two-job
route, generic v2 route, P1 F11 route, and existing ledger records are all preserved. The standalone
route keeps the generic v2 scheduler capacity rule (`active_job_count < 4`) so a live protected job
cannot block the compliant C07 SOLVE; once-only is enforced by manifest/named-job/allowance/ledger.

## 4. Conditions that still require human/coordinator action before production use

1. Independent deployment approval for the exact bytes above (this proposal).
2. Real scientific review evidence JSON for the C07 SOLVE (the qualification used a clearly-labelled
   synthetic fixture; the real review must bind the final manifest hash, the accepted predecessor
   receipt hash, thresholds and evidence files).
3. Final C07 SOLVE manifest (same pinned contract fields, real `dependency_review_path`, exact
   staged `files{}` hashes) and real staging of the package to the production RUN dir.
4. Live preflight on the real cluster (qstat/queue/notifications), real SSH transport and PBS run.
5. Agent 4 exact B45K predecessor contract (not pinned here; registry intentionally contains only C07).
