# QUALIFICATION REPORT — Case 3 Standalone SOLVE External-Predecessor Binding

- **Operation**: `CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_BINDING_V1` (P0)
- **Agent**: AGENT 3 · **Review**: `HND-C22R-C07RECON-20261215-001` (iter 42), `ORCH42-03`
- **Result JSON**: `CASE3_STANDALONE_SOLVE_QUALIFICATION_RESULT.json`
  (SHA-256 `A3A83FFF42D2CC49B7A289BF8AA8911D26D473D4C2CFEB9E001A6BB96A73E16A`)
- **Outcome**: **ALL 223 CHECKS PASS**; production scripts + ledgers byte-identical before/after;
  **0 PBS, 0 SSH, 0 solver, no deployment, no commit, no PAD publish**.

## 1. What was qualified

The complete real controller path for the C07 standalone forward SOLVE was exercised offline against
mock external boundaries only:

`Invoke-Mode1Execution.ps1` (REAL) → technical preflight (`preflight_package49_authorization.py`,
DEPLOYABLE corrected, uploaded through the mock guarded-SSH boundary and run verbatim in a WSL2
chroot with PATH shims for qstat/module/ifort/sendmail/curl) → `Invoke-Mode1Engine.ps1` (REAL) →
`mode1_execution_gate.py --prepare/--status/--command64` (DEPLOYABLE corrected, isolated ledger
ROOT) → `.agents/qsub-safety-gate.ps1` (REAL byte copy) → `Submit-Mode1Batch.ps1` (DEPLOYABLE
corrected) → remote commands (mock guarded SSH + `remote_fs.py` in WSL2 chroot) → compute-node
simulation running the STAGED `submit_C3_PROSP_C07_SOLVE.pbs` body verbatim with an inert `abaqus`
sentinel shim and the REAL deployable `case3_standalone_solve_binding.py` verifier reading the REAL
producer-deployed `M1_MC_C3_SOLVE_BINDING.json` bytes.

Mocked boundaries (only): `.agents/scripts/Invoke-GuardedSsh.ps1` (mock), scheduler qstat/qsub shims,
module/ifort/sendmail/curl shims, abaqus sentinel shim, WSL2 chroot mock FS. Production ledgers were
never used as roots; every sandbox starts from isolated copies seeded only with the reconciled
consumed C07 DATACHECK named-job entry copied from the production ledger.

## 2. Test matrix (all cases executed)

Legend: `qsub` = counted mock submissions; `solver` = abaqus sentinel invocations.

### Positive chain
| Case | rc | qsub | solver | reserve | allowance | solve named | binding<qsub | review<qsub |
|---|---:|---:|---:|---:|---:|---:|---|---|
| `P1_happy_path` | 0 | 1 | 1 | 1 | 1 | 1 | YES (idx 3 < 4) | YES (idx 2 < 4) |
| `P2_happy_second_invoke_no_duplicate` | 0 | 1 (total after 2nd invoke = 1) | 1 | 1 | 1 | 1 | YES | YES |

Genuine order observed in `P1` (`state/state.json` cmds): upload(preflight) → preflight cmd →
notification helper cmd → **review deploy cmd (idx 2)** → **binding deploy cmd (idx 3)** →
**qsub cmd (idx 4, mock returned 9999991.mmaster02)** → receipt/notify cmd. The reservation audit
event carries `reservation_id = RES-M1C3-N2-<manifest[:12]>-C3_PROSP_C07_SOLVE`,
`allowance_id = C07_FORWARD_SOLVE_CONDITIONAL_HND-C22R-C07B45K-20261215-001` and
`authorization_correlation_id = HND-C22R-C07B45K-20261215-001`; ledger `allowances[allowance_id]`
count = 1; named job `CASE3_PROSPECTIVE_VALIDATION::C3_PROSP_C07::SOLVE` count = 1; predecessor
named job count stays 1; exactly 1 submission receipt.

### Pre-submission negatives — **0 submissions, 0 solver, 0 solve named consumption**
| Case | rc | qsub | solver | observed fail-closed reason |
|---|---:|---:|---:|---|
| `N01_staged_receipt_missing` | 1 | 0 | 0 | preflight: `Missing staged file: C3_PROSP_C07_DC_RECEIPT.json` |
| `N02_staged_deck_tamper` | 1 | 0 | 0 | preflight: `Staged hash mismatch: PK_METHOD_C_CASE3_CYCLE7.inp` |
| `N03_staged_uel_tamper` | 1 | 0 | 0 | preflight: `Staged hash mismatch: f42_mixed_uel.for` |
| `N04_wrong_predecessor_pbs_job_id` | 1 | 0 | 0 | preflight: `Standalone SOLVE external predecessor PBS job id mismatch` |
| `N05_wrong_predecessor_reservation` | 1 | 0 | 0 | preflight: `... reservation mismatch` |
| `N06_wrong_predecessor_executed_manifest` | 1 | 0 | 0 | preflight: `... executed-manifest identity mismatch` |
| `N07_wrong_receipt_hash_in_manifest` | 1 | 0 | 0 | preflight: `... receipt hash mismatch` |
| `N08_staged_receipt_tamper` | 1 | 0 | 0 | preflight: `Staged hash mismatch: C3_PROSP_C07_DC_RECEIPT.json` |
| `N09_wrong_authorization_correlation` | 1 | 0 | 0 | preflight: `Standalone SOLVE Decision A correlation identity mismatch` |
| `N10_decision_review_bytes_tampered` | 1 | 0 | 0 | gate `--prepare`: `Decision A authenticated review record bytes differ from the pinned record` |
| `N11_decision_review_absent` | 1 | 0 | 0 | gate `--prepare`: `Decision A authenticated review record missing` |
| `N12_consumed_allowance` | 0 | 0 | 0 | `SCIENTIFIC_DEPENDENCY: ... one-shot allowance already consumed` |
| `N13_ambiguous_prior_submission_receipt` | 0 | 0 | 0 | prepare imported prior receipt → `NO_NEW_JOB_READY` |
| `N14_predecessor_ledger_entry_missing` | 0 | 0 | 0 | `SCIENTIFIC_DEPENDENCY: ... Consumed predecessor named-job identity missing or count != 1` |
| `N15_scientific_review_metric_fail` | 0 | 0 | 0 | `SCIENTIFIC_DEPENDENCY: ... Failed quantitative criterion: datacheck_error_count` |
| `N16_scientific_review_fail` | 0 | 0 | 0 | `SCIENTIFIC_DEPENDENCY: ... Predecessor scientific review has not passed` |
| `N17_manifest_activation_marker_without_contract` | 1 | 0 | 0 | preflight: `Unknown standalone SOLVE contract` |

### Post-submission launch failures — **1 submission, 0 solver** (the launch path fails closed)
| Case | qsub | solver | verifier rejection (sample) |
|---|---:|---:|---|
| `L01_missing_binding` | 1 | 0 | PBS staging aborts: `cp: cannot stat ... M1_MC_C3_SOLVE_BINDING.json` (exit before solver) |
| `L02_binding_tamper_solve_reservation_id` | 1 | 0 | `binding solve_reservation_id is not the engine-issued reservation for this manifest/job` |
| `L03_binding_tamper_manifest_sha256` | 1 | 0 | `binding manifest_sha256 does not match the staged manifest bytes` |
| `L04_binding_tamper_job_id` | 1 | 0 | `binding job_id does not match the manifest job` |
| `L05_binding_tamper_inp_sha256` | 1 | 0 | `binding inp_sha256 mismatch` |
| `L06_binding_tamper_uel_sha256` | 1 | 0 | `binding uel_sha256 mismatch` |
| `L07_binding_tamper_external_predecessor_pbs_job_id` | 1 | 0 | `binding external_predecessor_pbs_job_id mismatch` |
| `L08_binding_tamper_external_predecessor_reservation` | 1 | 0 | `binding external_predecessor_reservation mismatch` |
| `L09_binding_tamper_external_predecessor_receipt_sha256` | 1 | 0 | `binding external_predecessor_receipt_sha256 mismatch` |
| `L10_binding_tamper_expected_scientific_review_sha256` | 1 | 0 | `scientific review bytes differ from the binding expected_scientific_review_sha256` |
| `L11_binding_tamper_authorization_correlation_id` | 1 | 0 | `binding authorization_correlation_id mismatch` |
| `L12_binding_tamper_allowance_id` | 1 | 0 | `binding allowance_id mismatch` |
| `L13_binding_tamper_standalone_contract` | 1 | 0 | `binding standalone_contract mismatch` |
| `L14_binding_missing_field_job_id` | 1 | 0 | `binding job_id does not match the manifest job` |
| `L15_attempt_deck_tamper` | 1 | 0 | `attempt input hash differs from the pinned immutable deck` (+ manifest files pin) |
| `L16_attempt_uel_tamper` | 1 | 0 | `attempt UEL is not the frozen CE8D5EDC UEL` (+ pins) |
| `L17_receipt_tamper_at_launch` | 1 | 0 | `accepted predecessor receipt bytes differ from the pinned receipt` |
| `L18_review_tamper_at_launch` | 1 | 0 | `scientific review bytes differ from the binding expected_scientific_review_sha256` |
| `L19_review_missing_at_launch` | 1 | 0 | PBS staging aborts: `cp: cannot stat ... C3_STANDALONE_SOLVE_REVIEW.json` |
| `L20_manifest_tamper_at_launch` | 1 | 0 | `binding manifest_sha256 does not match the staged manifest bytes` (+ reservation/review reasons) |

Every launch-failure case additionally verified: `reserve==1`, `allowance_consumed==1`,
`solve named consumed==1`, and **zero** `SENTINEL_MARKER` files.

### Static contract checks (pure Python on the deployable modules)
- Pin tables identical across gate / preflight / PBS verifier: PASS.
- Arbitrary generic v2 manifest (all opt-in fields stripped) does NOT activate the standalone
  predicate (`(None, None)` in gate and preflight) and still validates through the generic route: PASS.
- Opt-in marker with any wrong pin (predecessor PBS id, correlation, input hash, receipt hash,
  unknown contract, missing contract key) fails closed: PASS (all six).
- Exact fixture manifest validates through the corrected gate: PASS.
- Frozen UEL constant unchanged: PASS.

## 3. Exact commands executed

```
python .../tests/build_fixture.py
python .../tests/build_deployment_artifacts.py
python .../tests/test_standalone_solve_qual.py static
python .../tests/test_standalone_solve_qual.py positive --only P1_happy_path
python .../tests/test_standalone_solve_qual.py positive --only P2_happy_second_invoke_no_duplicate
python .../tests/test_standalone_solve_qual.py presub1
python .../tests/test_standalone_solve_qual.py presub2
python .../tests/test_standalone_solve_qual.py presub2 --only N10_decision_review_bytes_tampered   # re-run after making tamper byte-distinct
python .../tests/test_standalone_solve_qual.py late1
python .../tests/test_standalone_solve_qual.py late2
python .../tests/finalize_qualification.py
```
Raw per-case evidence (stdout tails, ledger summaries, order indices): `evidence/qualification_raw_cases.json`.

## 4. Fixture identities (qualification input, NOT a production manifest)

- Fixture manifest `fixtures/C3_PROSP_C07_STANDALONE_SOLVE_AUTHORIZATION.json`:
  SHA-256 `73f1a1b3072cee2d3c06cbb43c16594015d2ddd1aea29eef8fcca9ae5c223578`
- Fixture review `fixtures/C3_PROSP_C07_SOLVE_SCIENTIFIC_REVIEW.json`:
  SHA-256 `216798fd4e9667a3d6850a5ce688d963347db5acd757417076833df7f0b6fdaf` (explicitly labelled synthetic)
- Physical inputs are byte copies of the real repository artifacts: deck `68489522…`, UEL `CE8D5EDC…`,
  guard `E862C18E…`, notifications `41A1D403…`, accepted predecessor receipt `3E5B6BF8…`,
  Decision A record `75F91323…`.
- Candidate action: 1 CPU / 16 GB / 2 h / `entry_imfdfkmq` / single-rank serial / `max_submissions=1` /
  `automatic_retry=false`.

## 5. Remaining live-only limitations

See `CASE3_STANDALONE_SOLVE_QUALIFICATION_RESULT.json → remaining_live_only_limitations`. In short:
real scheduler/PBS transport, real compute-node Abaqus/UEL execution, real SSH transport, production
deployment, the real C07 SOLVE scientific review evidence, the real finalized manifest/staging,
production ledger allowance write, any future re-pin of the Decision A archive file, and the B45K
predecessor contract all remain outside this offline delivery.
