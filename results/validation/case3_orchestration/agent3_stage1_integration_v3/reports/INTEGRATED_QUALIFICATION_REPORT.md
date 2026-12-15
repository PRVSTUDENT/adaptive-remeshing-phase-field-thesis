# RC03 V4 STAGE-1 INTEGRATED QUALIFICATION REPORT (V3)

- Operation: `A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V3`
- Accountable lead: AGENT 3 (final executable interface) / scientific package: AGENT 6
- Review basis: `HND-C22R-ORCH56-20261215-001` (ORCH56-INT-01..08, I01..I12)
- Status: **OFFLINE QUALIFICATION PASS — UNSUBMITTED, NOT DEPLOYED, 0 PBS AUTHORIZED, 0 PBS CONSUMED**

## 1. Canonical controller-facing launch manifest

- Manifest: `manifest/STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V1.json`
- Manifest SHA-256: `6F8A16DA483B886FC6EF132B75C4DAA92CB1830DBD5BEDA8A6F5CE07262CA344`
- Derived from Agent 6 immutable scientific manifest V2 `models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_STAGE1_CLOSURE_V2/A6_S1V2_STAGE1_MANIFEST_V2.json` SHA-256 `4DCD3DBDA87019DBF8DB01CCF02ED5785F5DDD1F4A337B0C250C84E2A62E493E` (referenced by digest only; never modified)
- Adapter `mode1-rc03v4-stage1-qualification-v1` / technical stage `RC03_V4_STAGE1_HOLD_DATACHECK` / contract `RC03_V4_STAGE1_EXACT_BINDING_V1`
- campaign `C3_C07_HOLD_GATE_QUALIFICATION_V1`, execution operation `A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4`, preparation provenance `A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V3`
- Flat identities: uel `92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F`, anchor `05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA`, launched `64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E`, source-model `684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366`, mesh `A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97`
- nphys 16335, schema A6CBSTATE_v2, marker_bytes integer 4, max_submissions 1, automatic_retry false, external_predecessor_required false
- required_files (ordered) = ['cb_exec_mode_v3.txt', 'cb_exec_mode_v3.sha256', 'cb_attempt_auth_v1.txt', 'cb_attempt_auth_v1.sha256'] (equals scientific required_files_four)
- Staging layout: the manifest and the four `files{}` names must be placed in ONE directory under `models/pandey_kumar_mode1/`; every staged digest must match `staged/STAGED_FILE_HASH_INVENTORY_V1.json` before prepare.

## 2. Exact offline PBS script and datacheck proof

- Staged PBS: `staged/submit_M1_RC03V4_S1_HOLD_DC.pbs` SHA-256 `AAAA42AB98C9DCEAFA9297BEF507BF9FB6B9B6E4B5B23A97384A7481250C15A2`
- Pinned Abaqus invocation argv: `abaqus job=c3_c07q_a1_s1_hold_dc input=PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp user=f42_mixed_uel_restart_aware_rc03_v4.for cpus=1 memory=16 gb datacheck interactive`
- The `datacheck` argument is an explicit positional token; the controller refuses any PBS whose single Abaqus invocation differs from the pinned argv (missing/incorrect datacheck, `datacheck=OFF`, `oldjob=`, `restart`, source-deck input, wrong source, cpus!=1, memory!=16 gb, second invocation).
- Substitution resistance: the PBS bytes are hash-pinned in `manifest.files`; a different PBS changes the manifest digest and therefore the reservation and authorization binding. `Submit-Mode1Batch.ps1` only qsubs the manifest-bound PBS and requires an ISSUED trust-root authorization bound to the exact manifest bytes and reservation, which only `gate.reserve()` issues after `validate_stage1_manifest()` verified the PBS.

## 3. Minimal controller correction

- 3 of 4 V2 candidate controller hashes preserved byte-unchanged (`mode1_execution_gate.py` D13E766A, `preflight_package49_authorization.py` 4F50C89F, `Submit-Mode1Batch.ps1` 3A66B214).
- `rc03v4_stage1_trust_root.py` corrected 8E820D33 -> A114B44B85D97B0D9C9348014A0604F4711D1A622D307ECE730C362F8D9C2DE4 (minimal isolated correction required by failed integrated tests I05/I07 and ORCH56-INT-06/INT-08; diff `controller_candidate/CORRECTION_TRUST_ROOT_V2_TO_V3.diff`).
- Pre-correction defect demonstration: 10/10 defect probes were accepted by the unmodified V2 candidate (see `evidence/pre_correction_integrated_failures.json`).

## 4. Integrated acceptance tests I01-I12

| ID | Result | Integration class | Test |
|---|---|---|---|
| I01 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | Candidate controller validator accepts the final controller-facing manifest derived from Agent 6 scientific package |
| I02 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | Offline prepare/preflight-proof/reservation/four contract files on the same manifest bytes with a disposable ledger |
| I03 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | Descriptor/authorization values match source, anchor, launched deck, mesh, campaign, operation, attempt and reservation |
| I04 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH_WITH_MOCKED_TRANSPORT | Candidate PowerShell path with mocked remote transport cannot become a mechanical solve |
| I05 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | Reject missing/incorrect datacheck mode, source-deck substitution, wrong source, wrong mesh, conflicting nested bindings, missing contract files and unauthorized resources |
| I06 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | Reject duplicate/consumed/stale/ambiguous transactions and contract-file regeneration under a different manifest |
| I07 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | Reject marker_bytes other than the integer 4; preserve native code 66 behaviour |
| I08 | PASS | OFFLINE_CLASSIFIER_SYNTHETIC_EVIDENCE | Three stage-1 callback outcomes without authenticating an unobserved callback |
| I09 | PASS | META_RE_RUN_SUMMARISED_BY_M_AND_MX_CASES | Re-run 20 mandatory controller tests and 19-case readiness matrix (distinguish integrated paths from retained unit fixtures) |
| I10 | PASS | HASH_AND_ISOLATION_VERIFICATION | Baseline/candidate/immutable hashes and live-ledger digest unchanged; all mutation fixtures are independent copies |
| I11 | PASS | OFFLINE_ISOLATED_SIMULATION | Byte-exact deployment and rollback in an isolated filesystem preserving B45K/C07 accounting and controller behaviour |
| I12 | PASS | OFFLINE_GUARD_AND_SNAPSHOT_VERIFICATION | No test reaches real SSH/qsub/Abaqus/deployment/ledger mutation |

## 5. Re-run: 20 mandatory controller tests

| ID | Result | Integration class | Test |
|---|---|---|---|
| M01 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | Correctly bound authorized stage-1 manifest accepted end-to-end |
| M02 | PASS | GENUINE_INTEGRATED_MANIFEST_WITH_UNIT_BUNDLE | Unauthorized RC03 V4 fixture refused |
| M03 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | Original source-model deck substituted for hold-only launched deck refused |
| M04 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | One-byte launched-deck modification refused |
| M05 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | Uninstantiated mesh hash placeholder refused |
| M06 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | Wrong canonical mesh identity refused |
| M07 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | Wrong experimental UEL source hash refused |
| M08 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | Wrong content anchor refused |
| M09 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH_WITH_UNIT_BUNDLE | Copied or stale authorization refused |
| M10 | PASS | RETAINED_UNIT_FIXTURE | Self-consistent but unauthorized bundle refused by external trust root |
| M11 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | Consumed reservation refused |
| M12 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH_WITH_UNIT_BUNDLE | Ambiguous prior submission transaction cannot be automatically replayed |
| M13 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | Duplicate submission attempt refused |
| M14 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH_WITH_UNIT_BUNDLE | Stage 2/3/4 substituted for stage 1 refused |
| M15 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | Unauthorized CPU count, memory, queue or walltime refused |
| M16 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH_WITH_UNIT_BUNDLE | Missing required acceptance-contract artifacts refused |
| M17 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH_WITH_UNIT_BUNDLE | Unexpected predecessor requirement or invalid predecessor identity refused |
| M18 | PASS | RETAINED_UNIT_FIXTURE | Offline fixture receipt cannot satisfy a native predecessor receipt requirement |
| M19 | PASS | GENUINE_INTEGRATED_PARITY_CHECK | Existing qualified production paths retain previous verified behavior |
| M20 | PASS | GENUINE_INTEGRATED_EXECUTION_PATH | No offline test invokes live PBS submission or modifies canonical production ledgers |

## 6. Re-run: 19-case readiness matrix

| ID | Result | Integration class | Test |
|---|---|---|---|
| MX-01 | PASS | RETAINED_UNIT_FIXTURE | P01 stage1 fresh accepted (19-case readiness matrix) |
| MX-02 | PASS | RETAINED_UNIT_FIXTURE | N01 copied stage-1 authorization reused in stage 3 |
| MX-03 | PASS | RETAINED_UNIT_FIXTURE | N02 stale predecessor receipt |
| MX-04 | PASS | RETAINED_UNIT_FIXTURE | N03 V3 UEL source substituted |
| MX-05 | PASS | RETAINED_UNIT_FIXTURE | N03b wrong content anchor |
| MX-06 | PASS | RETAINED_UNIT_FIXTURE | N04 wrong predecessor job identity |
| MX-07 | PASS | RETAINED_UNIT_FIXTURE | N04b wrong predecessor reservation |
| MX-08 | PASS | RETAINED_UNIT_FIXTURE | N05 incomplete publication no receipt |
| MX-09 | PASS | RETAINED_UNIT_FIXTURE | N05b torn predecessor receipt |
| MX-10 | PASS | RETAINED_UNIT_FIXTURE | N06 self-consistent unauthorized bundle refused |
| MX-11 | PASS | RETAINED_UNIT_FIXTURE | N07 ledger auth_id with rewritten authorisation |
| MX-12 | PASS | RETAINED_UNIT_FIXTURE | N08 premature forward stage without hold pass |
| MX-13 | PASS | RETAINED_UNIT_FIXTURE | N09 tampered controller ledger |
| MX-14 | PASS | RETAINED_UNIT_FIXTURE | N10 descriptor edited after digest |
| MX-15 | PASS | RETAINED_UNIT_FIXTURE | N11 fresh stage with predecessor bindings |
| MX-16 | PASS | RETAINED_UNIT_FIXTURE | N12 placeholder mesh identity AB32 |
| MX-17 | PASS | RETAINED_UNIT_FIXTURE | N13 source deck instead of launched hold deck |
| MX-18 | PASS | RETAINED_UNIT_FIXTURE | N14 replayed consumed authorization |
| MX-19 | PASS | RETAINED_UNIT_FIXTURE | P02 stage3 restart accepted with genuine bundle |

### Integration-class distinction (I09)

- `GENUINE_INTEGRATED_EXECUTION_PATH`: 17 case(s) (I01, I02, I03, I05, I06, I07, M01, M03, M04, M05, M06, M07, M08, M11, M13, M15, M20)
- `GENUINE_INTEGRATED_EXECUTION_PATH_WITH_MOCKED_TRANSPORT`: 1 case(s) (I04)
- `GENUINE_INTEGRATED_EXECUTION_PATH_WITH_UNIT_BUNDLE`: 5 case(s) (M09, M12, M14, M16, M17)
- `GENUINE_INTEGRATED_MANIFEST_WITH_UNIT_BUNDLE`: 1 case(s) (M02)
- `GENUINE_INTEGRATED_PARITY_CHECK`: 1 case(s) (M19)
- `HASH_AND_ISOLATION_VERIFICATION`: 1 case(s) (I10)
- `META_RE_RUN_SUMMARISED_BY_M_AND_MX_CASES`: 1 case(s) (I09)
- `OFFLINE_CLASSIFIER_SYNTHETIC_EVIDENCE`: 1 case(s) (I08)
- `OFFLINE_GUARD_AND_SNAPSHOT_VERIFICATION`: 1 case(s) (I12)
- `OFFLINE_ISOLATED_SIMULATION`: 1 case(s) (I11)
- `RETAINED_UNIT_FIXTURE`: 21 case(s) (M10, M18, MX-01, MX-02, MX-03, MX-04, MX-05, MX-06, MX-07, MX-08, MX-09, MX-10, MX-11, MX-12, MX-13, MX-14, MX-15, MX-16, MX-17, MX-18, MX-19)

## 7. Existing regression tests

- `pytest_p1_f11_solve_binding_contract`: returncode 0 (expected zero exit: True)
- `pytest_named_job_once_only`: returncode 0 (expected zero exit: True)
- `pytest_package312_controller_subset`: returncode 0 (expected zero exit: True)
- `preexisting_stale_r2_datacheck_test_on_unchanged_production`: returncode 1 (expected zero exit: False)
- `preexisting_stale_preflight_missing_manifest_test_on_unchanged_production`: returncode 1 (expected zero exit: False)

The two pre-existing unrelated package312 regression failures remain unchanged on the untouched production baseline (production `preflight_package49_authorization.require()` raises `ValueError` while the old tests expect `RuntimeError`). They are documented, not introduced here.

## 8. Preservation and offline constraints

- 0 PBS submissions, 0 SSH, 0 scheduler queries, 0 Abaqus jobs, 0 retries, 0 production deployments, 0 canonical ledger writes. A Python audit hook refused forbidden executables and socket connections during the whole run.
- All immutable inputs (RC03 V4 source 92D1A3EC, hold-only deck 64450983, source-model deck 68489522, frozen UEL CE8D5EDC, accepted V3 735722C8, canonical mesh A53C80B5), Agent 6 package, V2 controller package, production scripts and live ledgers are byte-unchanged before and after (evidence I10/M20).
- All mutation fixtures are independent temporary copies (INT-07); no hardlink is used for any writable fixture.

## 9. Deployment, rollback and release record

- `controller_candidate/DEPLOYMENT.diff`, `controller_candidate/DEPLOYMENT_AND_ROLLBACK_V1.json`, `controller_candidate/DEPLOYMENT_RECEIPT_TEMPLATE.json`
- `reports/PROPOSED_SINGLE_SUBMISSION_RELEASE_RECORD_V1.json` (proposed only; zero PBS authorized and consumed)
- Byte-exact deployment and rollback verified in an isolated filesystem (I11) preserving B45K/C07 accounting and controller behaviour.

## 10. Counts and verdict

- Total cases: 51; passed: 51; failed: 0
- Verdict: **PASS**

## 11. Remaining blockers (not resolved offline)

- Independent combined deployment-and-stage1 release decision is still required (ORCH56 withholds production deployment and native execution).
- Native record-marker width is not measured: marker_bytes=4 remains a reviewer-approved provisional stage-1 parameter (UEL code 66 is fail-closed).
- Datacheck cannot establish accepted-increment commitment, final hold snapshot publication, post-hold physical admissibility or restart continuity (stage 2-4).
- Live cluster preflight, staged-file verification on scratch and the single authorized HOLD datacheck have not been executed (0 PBS).
- The ORCH56-NUM-01 donor-force identity question remains open before any stage-2 physical acceptance.

