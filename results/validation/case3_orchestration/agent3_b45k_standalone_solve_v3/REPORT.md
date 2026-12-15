# B45K STANDALONE SOLVE PIN AND DEPLOYMENT CLOSURE V3 — QUALIFICATION REPORT

- Operation: `B45K_STANDALONE_SOLVE_PIN_AND_DEPLOYMENT_CLOSURE_V3`
- Agent: AGENT 3; review basis: `HND-C22R-ORCH45-20261215-001` (decision INSUFFICIENT_EVIDENCE)
- Mode: OFFLINE ONLY — 0 PBS, 0 SSH, no solver, no production deployment, no commit, no PAD
- Overall result: **PASS** (563 checks, 0 failed)

## Updated pin registry

`CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1` with explicit keys `C07` (preserved) and `B45K` (new).

| Field | B45K pinned value |
|---|---|
| `adapter` | `mode1-qualified-batch-v2` |
| `allowance_id` | `B45K_FORWARD_SOLVE_CONDITIONAL_HND-C22R-B45KOUT-20261215-001` |
| `allowance_max_submissions` | `1` |
| `authorization_correlation_id` | `HND-C22R-B45KOUT-20261215-001` |
| `authorization_grant_value` | `GRANT` |
| `authorization_operation_id` | `B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V1` |
| `authorization_review_relpath` | `project_coordination/bridge_thesis_review/HND-C22R-B45KOUT-20261215-001.validated-response.json` |
| `authorization_review_sha256` | `A03C67306FFE0614568B9CA1F5F6119CADDC623787FD9FED036AD1BE558017FB` |
| `authorization_schema` | `B45K_SINGLE_EXECUTION_OUTCOME_REVIEW_V1` |
| `authorization_status_value` | `CONDITIONAL_EXACT_SINGLE_JOB_RELEASE` |
| `campaign_id` | `CASE3_FIXED_MESH_RIKS_REFERENCE` |
| `continuation_authorization_correlation_id` | `HND-C22R-C07B45K-20261215-001` |
| `continuation_authorization_review_relpath` | `project_coordination/bridge_thesis_review/HND-C22R-C07B45K-20261215-001.validated-response.json` |
| `continuation_authorization_review_sha256` | `75F913236CA25BC9354A4EBA6B75524117A657CB7BD02E2F25C6528F633921EC` |
| `continuation_authorization_status_value` | `CONTINUATION_OF_PREVIOUS_SINGLE_JOB_RELEASE_NOT_ADDITIONAL_AUTHORIZATION` |
| `cpus` | `1` |
| `external_predecessor_attempt_dir` | `/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/attempts/c3b45k_riks_dc_1428728.mmaster02` |
| `external_predecessor_compliance_classification` | `TECHNICAL_DATACHECK_PASS_ATTEMPT_LOCAL_IDENTITY_CONSISTENT_ARTIFACT_HASH_CLOSURE_COMPLETE_BOUND_V2` |
| `external_predecessor_controller_reservation` | `RES-M1C3-N2-7FC4768112A3-C3_B45K_RIKS_DC` |
| `external_predecessor_executed_manifest_field_form` | `FULL_SHA256` |
| `external_predecessor_executed_manifest_prefix` | `7FC47681` |
| `external_predecessor_executed_manifest_sha256` | `7FC4768112A3E2B900DF96770D475225D26B5888422024848523AAF3B022B016` |
| `external_predecessor_pbs_job_id` | `1428728.mmaster02` |
| `external_predecessor_reservation` | `RES-C3B45K-RIKS-DC-B3E249` |
| `input_sha256` | `B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9` |
| `job_id` | `C3_B45K_RIKS_SOLVE` |
| `job_kind` | `SOLVE` |
| `job_notifications_sha256` | `41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11` |
| `memory_gb_max` | `16` |
| `n2_execution_guard_sha256` | `E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21` |
| `operation_id` | `B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V1` |
| `pbs_file` | `submit_C3_B45K_RIKS_SOLVE.pbs` |
| `pbs_guard_reservation_id` | `RES-C3B45K-RIKS-SOLVE-B3E249` |
| `pbs_job_name` | `C3_B45K_RIKS_SOLVE` |
| `predecessor_attempt_verification_file` | `DC_ATTEMPT_LOCAL_VERIFICATION.json` |
| `predecessor_attempt_verification_sha256` | `1AF7C7F879DE983FA684C8FB389AA4A859BEA743B18FDD0896CDBBDAE850D338` |
| `predecessor_command_sha256` | `cad9f054c272dc7ca47a77c8e611daab5e1d0c8cb5e6a738087ccba6fc70fc62` |
| `predecessor_dat_sha256` | `F45E42BB8B8C2CF6F5942E135C1DDF3F42080ED072E3B898C590DE7DAA286B3B` |
| `predecessor_energy_sha256` | `378271BB8AB1CB377980B1642752C1E04833B85E86471066B022F7A23ADE7AD5` |
| `predecessor_exec_record_sha256` | `3E10653666100876FC955BE0407EDA39BE2F282C025F4C58D8E5B98C694A06D3` |
| `predecessor_executed_pbs_sha256` | `299FB71B60557518994FE6B064B76B6190C726D4FBC76379AC9918C398E3D38B` |
| `predecessor_job_id` | `C3_B45K_RIKS_DC` |
| `predecessor_msg_sha256` | `D4EE1B7DE2C543CDEBCF11777F30FB7B46DA0E828E7C075F18E1362929FABB0F` |
| `predecessor_named_job_identity` | `CASE3_FIXED_MESH_RIKS_REFERENCE::C3_B45K_RIKS::DATACHECK` |
| `predecessor_outcome_file` | `DC_OUTCOME.json` |
| `predecessor_outcome_sha256` | `27F3999575E618B0754D67EBD881835437B8A82C71F7E43CCAAEB8F799AF802C` |
| `predecessor_receipt_file` | `B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json` |
| `predecessor_receipt_sha256` | `4D204188DA6FF44F1A7EDC0AE11C9542CFE2336AE5D8F9C9C6A40BB6A8FADA4E` |
| `predecessor_schema` | `B45K_ATTEMPT_LOCAL_RAW_HASH_CLOSURE_V1` |
| `predecessor_stdout_sha256` | `8EC02E44B6A8FE3B69DF900FE079AC92162AFEFABF21BFDD4BC882F33EE8B349` |
| `predecessor_submission_receipt_file` | `DC_SUBMISSION_RECEIPT.json` |
| `predecessor_submission_receipt_sha256` | `A2BD7553AC337C1FA5EBFB20731CEBE265B4DD773895A91AEBC953792E576997` |
| `remote_run_dir` | `/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1` |
| `uel_sha256` | `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` |
| `verifier_file` | `case3_standalone_solve_binding.py` |
| `verifier_sha256` | `D0F757A85F1666C2CD9EF0FE7CFF3EEDD5F5D722288440FEC2CF561B6A8C77D0` |
| `walltime_hours_max` | `8` |

Allowance identity derivation: `<KEY>_FORWARD_SOLVE_CONDITIONAL_<granting Decision A correlation>` -> `B45K_FORWARD_SOLVE_CONDITIONAL_HND-C22R-B45KOUT-20261215-001` (max 1, consumed 0).

## Deployable files

| Target | Status | Baseline SHA-256 | Replacement SHA-256 | Bytes |
|---|---|---|---|---:|
| `scripts/hpc/mode1_execution_gate.py` | MODIFIED | `C7387DFFCBE3924DCCCAD3DB760AA2E181D28B39349EB2299FA45E4FB3637825` | `A859659AA37671B79C69D5EB6A185BABA8D02424BE56F4C455290A72CC2530E8` | 101939 |
| `scripts/hpc/preflight_package49_authorization.py` | MODIFIED | `ADC8F2B22D72C881B357A3389397D6E3FB5A2415EB455E4490CA949C6FAB0EB3` | `53763DC70FF575758137770CEB63943FC9E06E6235B879044A7E5E6E6988476F` | 57298 |
| `scripts/hpc/Submit-Mode1Batch.ps1` | MODIFIED | `90BDB2492F577B5F07658717AEB80879916DD4097AE7EC42A2D339691C8B9144` | `73982C55697B8F5D1C04B540A2B4AAB6F958578FC8AFDDACBBBA64D391BD5063` | 21188 |
| `scripts/hpc/case3_standalone_solve_binding.py` | NEW_FILE | `—` | `D0F757A85F1666C2CD9EF0FE7CFF3EEDD5F5D722288440FEC2CF561B6A8C77D0` | 41550 |

- Diff SHA-256: `4CE9CFFEB1525AC3E1F7DC532738439F2D282E232B4A394F1F1208B0CAC5695D`
- Handoff contract for Agent 4: `B45K_PIN_CONTRACT_FOR_AGENT4.json` SHA-256 `9F4FD7857CB43F0F06138F5AE68143313942BC5DD49C374407F6C16F89DF2938`

## Q45 targeted qualification

| ID | Status | Evidence checks |
|---|---|---|
| Q45-01 | PASS | 1 |
| Q45-02 | PASS | 2 |
| Q45-03 | PASS | 4 |
| Q45-04 | PASS | 2 |
| Q45-05 | PASS | 56 |
| Q45-06 | PASS | 77 |
| Q45-07 | PASS | 77 |
| Q45-08 | PASS | 224 |
| Q45-09 | PASS | 69 |
| Q45-10 | PASS | 25 |
| Q45-11 | PASS | 18 |
| Q45-12 | PASS | 5 |
| Q45-13 | PASS | 2 |

## Key results

- Positive chain uses the ACTUAL final B45K V3 manifest (`C1473DC70A94608352F3CCE50D0A88A0E836D266E24AD5244DCB883C2FFD5213`) and ACTUAL final PBS; reservation derived dynamically from the manifest digest (`RES-M1C3-N2-C1473DC70A94-C3_B45K_RIKS_SOLVE`).
- 71 cases executed across positive, pre-submission negative, post-submission launch-failure and regression groups.
- Production `scripts/hpc`, ledgers and v1 deliverable unchanged: True.
- Full check list is in `CASE3_B45K_STANDALONE_SOLVE_V3_QUALIFICATION_RESULT.json`; raw case traces in `evidence/qualification_raw_cases.json`.

## Blockers / next required action

- Real scheduler/PBS transport (qsub/qstat/queue routing) never contacted (0 PBS); HTTP/boundary shims only.
- Real compute-node Abaqus/UEL environment, module loads, licence attribution and walltime qualified only in the WSL2 chroot with an inert abaqus sentinel.
- Production deployment NOT performed: scripts/hpc byte-identical (hash-verified). Deployment requires independent review approval and exact byte copy per deployable/DEPLOYABLE_FILES.json; then re-hash and archive the deployment receipt.
- The genuine B45K scientific review record at dependency_review_path is NOT yet created; the qualification used an explicitly labelled synthetic review fixture bound to the exact manifest hash. Agent 4/coordinator must author the real review record with the schema in B45K_PIN_CONTRACT_FOR_AGENT4.json before production preflight/submission.
- Agent 4 final V3 manifest (C1473DC70A94608352F3CCE50D0A88A0E836D266E24AD5244DCB883C2FFD5213) is aligned field-for-field with this published pin. Any later change to Agent 3 pin values, verifier hash or the PBS launch contract requires a versioned re-freeze by Agent 4.
- Live VerifyOnly preflight on the real cluster and the single existing B45K forward-solve allowance remain to be executed only after independent deployment approval and all original conditions pass.
- Protected job 1424916 was not queried or touched.
- Existing C07 standalone pin remains registered and statically validated with the updated verifier hash; full C07 physical execution is outside this B45K closure and remains conditional.

