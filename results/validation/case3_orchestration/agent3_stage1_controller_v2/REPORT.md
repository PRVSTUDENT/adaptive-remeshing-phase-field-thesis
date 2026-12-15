# RC03 V4 STAGE-1 ISOLATED CONTROLLER REVISION V2 — QUALIFICATION REPORT

- Operation: `A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V2`
- Agent: `AGENT 3 (existing controller owner)`
- Independent review authorization: `HND-C22R-ORCH55-20261215-001`
- Scope: **OFFLINE ONLY** — 0 PBS submissions, 0 datachecks, 0 SSH, 0 scheduler queries, 0 native Abaqus jobs, 0 automatic retries, 0 production deployments, 0 production UEL changes, 0 canonical ledger writes, 1 isolated controller integration package.
- Overall result: **PASS** — 39/39 offline cases passed (19/19 readiness matrix + 20/20 mandatory controller tests), 0 failed.

## 1. Isolated controller revision (W05 / W06)

Directory: `results/validation/case3_orchestration/agent3_stage1_controller_v2/`
Production `scripts/hpc/` and `.agents/` are byte-identical and untouched.

| Candidate file | Target | Status | SHA-256 |
|---|---|---|---:|
| `deployable/mode1_execution_gate.py` | `scripts/hpc/mode1_execution_gate.py` | MODIFIED | `D13E766A6BA05F32FB776648D565C5EE2CA803F777D778B0DE3C5807F1277B47` |
| `deployable/preflight_package49_authorization.py` | `scripts/hpc/preflight_package49_authorization.py` | MODIFIED | `4F50C89F80BC6EA8D6B73919EB5F6A684DD9AE848FB858BECD5A4AC95FFC97FF` |
| `deployable/Submit-Mode1Batch.ps1` | `scripts/hpc/Submit-Mode1Batch.ps1` | MODIFIED | `3A66B214688267D016FFB3C4B2FFD912C17DC2059EA996BEFE88E74CED97272E` |
| `deployable/rc03v4_stage1_trust_root.py` | `scripts/hpc/rc03v4_stage1_trust_root.py` | NEW_FILE | `8E820D3305C5E05FE2C38EB181E6E176EF3502442798694FFFF463AECCAD167E` |

Production baselines: gate `A859659A…`, preflight `53763DC7…`, Submit `73982C55…`.
Diff SHA-256: `87131472CBEF6B87A13B4940D7CDED7AEDF370D62693A1550841F180FF2EE4C7`.

### Adapter semantics (minimum experimental qualification adapter)

New adapter `mode1-rc03v4-stage1-qualification-v1` and technical stage `RC03_V4_STAGE1_HOLD_DATACHECK`, opt-in marker `stage1_qualification_contract = RC03_V4_STAGE1_EXACT_BINDING_V1`. It admits **only**:
- stage `1` (`HOLD_DATACHECK`), job `c3_c07q_a1_s1_hold_dc`;
- campaign `C3_C07_HOLD_GATE_QUALIFICATION_V1`, operation `A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4`;
- source `92D1A3EC…`, content anchor `05301E72…`;
- launched hold-only deck `64450983…` (source C07 deck `68489522…` is lineage only and refused as launch input);
- canonical C07 receiver mesh inventory `A53C80B5…` (placeholders refused);
- `nphys=16335`, `schema=A6CBSTATE_v2`, `marker_bytes=4`;
- exact resources 1 CPU, 16 GB, 00:30:00, queue `entry_imfdfkmq`, single-rank serial, MPI/SMP false, max 1 submission, no retries;
- FRESH stage with no predecessor requirement/dependency; four contract files controller-written only; nonempty acceptance criteria and exact four-file contract inventory.

Any manifest carrying RC03 V4 stage-1 markers without the isolated adapter is refused fail-closed; the production gate is unchanged and still refuses this package. Existing routes are unchanged.

### Trust-root and reservation binding implementation

`rc03v4_stage1_trust_root.py` implements the ten-binding contract from `A6_V4_READINESS_CONTROLLER_TRUST_ROOT_CONTRACT_V1` against the **existing canonical ledger file** `project_coordination/MODE1_EXECUTION_LEDGER.json`, adding one section `rc03v4_stage1_trust_root` (no competing ledger):
- `TrustRootLedger` issue/receipt records with sorted-compact-JSON `{records, receipts}` digest supplied out-of-band (T0);
- T1 four-file structural self-consistency; T2 exact identity binding; T3 ledger membership/authorisation bytes/attempt/stage/manifest/bindings/consumed; T4 dependency gate; T5 predecessor evidence + explicit offline-fixture-receipt refusal;
- `issue_stage1_authorization()` is called inside the existing `locked()` ledger transaction of `gate.reserve()` so reservation, named-job consumption, `SUBMISSION_RESERVED` audit event and trust-root issuance commit together or not at all;
- fixed single once-only stage-1 attempt `A6Q-V4-ATTEMPT-0001` / authorization `A6Q-V4-AUTHORIZATION-0001` bound to live manifest SHA-256 and reservation `RES-M1C3-N2-<manifest[:12]UPPER>-c3_c07q_a1_s1_hold_dc`;
- explicit transaction state machine (`AUTHORIZATION_ISSUED` → `SUBMISSION_PENDING` → `LAUNCH_COMMITTED_CONSUMED` or `AMBIGUOUS`) rejecting consumed reservations, duplicate attempts and ambiguous prior submission replay;
- `emit_contract_files()` (CLI used by candidate `Submit-Mode1Batch.ps1`) emits the four deterministic controller contract files only for an ISSUED record bound to the exact live manifest bytes and reservation, and refuses consumed/ambiguous/mismatched states.

### Expected manifest structure dependency (Agent 6)

Agent 6's corrected versioned stage-1 manifest is not yet available in this workspace at test time. The exact expected controller manifest binding fields and the documented historical A6 schema aliases are published in
`fixtures/STAGE1_MANIFEST_EXPECTED_BINDINGS_V2.json` (SHA-256 in `ARTIFACT_MANIFEST.json`).
No corrected-manifest hash is fabricated or pinned: the controller binds to the live manifest file digest at prepare/reserve time and records it in the trust-root issue record. Offline tests use a clearly labelled synthetic manifest (`SYNTHETIC_RC03_V4_STAGE1_CONTRACT_FIXTURE_V2`) with the real immutable hold-only deck and real RC03 V4 source bytes.

## 2. Executed tests (W07 / W08)

Command:
`python results/validation/case3_orchestration/agent3_stage1_controller_v2/tests/run_qualification_v2.py`
Exit code: `0`. Result file: `QUALIFICATION_RESULT.json` (verdict `PASS`), raw evidence: `evidence/qualification_raw_cases.json`.

Counts: total **39** cases = 19-case readiness matrix (2 ACCEPT / 17 REFUSE) + 20 mandatory controller tests; failed **0**.

Mandatory tests (all expected outcomes achieved; full detail in `QUALIFICATION_RESULT.json`):
- M01 correctly bound authorized stage-1 fixture accepted by isolated verifier — PASS (full gate validate → prepare → status → reserve → contract emission → staged-package verify).
- M02 unauthorized RC03 V4 fixture refused — PASS.
- M03 source-model deck substituted for hold-only launched deck refused — PASS.
- M04 one-byte launched-deck modification refused — PASS.
- M05 uninstantiated mesh hash refused — PASS.
- M06 wrong canonical mesh identity refused — PASS.
- M07 wrong experimental UEL source hash refused — PASS.
- M08 wrong content anchor refused — PASS.
- M09 copied or stale authorization refused — PASS.
- M10 self-consistent but unauthorized bundle refused by external trust root — PASS.
- M11 consumed reservation refused — PASS.
- M12 ambiguous prior submission transaction cannot be automatically replayed — PASS.
- M13 duplicate submission attempt refused — PASS.
- M14 stage 2/3/4 substituted for stage 1 refused — PASS.
- M15 unauthorized CPU/memory/queue/walltime refused — PASS.
- M16 missing required acceptance-contract artifacts refused — PASS.
- M17 unexpected predecessor requirement or invalid predecessor identity refused — PASS.
- M18 offline fixture receipt cannot satisfy native predecessor receipt requirement — PASS.
- M19 existing qualified production paths retain previous verified behavior — PASS.
- M20 no offline test invokes live PBS submission or modifies canonical production ledgers — PASS.

19-case readiness matrix (`M19-P01…M19-N14`, adapted to the candidate trust-root implementation): 2 expected ACCEPT and 17 expected REFUSE, all PASS.

Existing regression tests run as subprocesses (`run_qualification_v2.py` → `QUALIFICATION_RESULT.json:regression_tests`):
- `python -m pytest -q tests/unit/test_p1_f11_solve_binding_contract.py` → exit `0`.
- `python -m pytest -q tests/unit/test_named_job_once_only.py` → exit `0`.
- `python -m pytest -q tests/unit/test_case3_package312_n2_n3_hpc.py -k "n2_hpc_bundle_and_mode1_execution_gate_contracts or n2_execution_guard_negative_controls_and_watchdog"` → exit `0`.
- Two pre-existing stale assertions in `test_case3_package312_n2_n3_hpc.py` (`r2_datacheck_bootstrap_and_end_to_end_mocked_gate`, `preflight_detects_missing_runtime_manifest_and_guard`) fail on the **unchanged production baseline** because production `preflight_package49_authorization.require()` raises `ValueError` while those old tests expect `RuntimeError`; recorded as unrelated pre-existing failures, not new regressions.

Preservation snapshot (before == after for the whole run):
- production `scripts/hpc/mode1_execution_gate.py`, `preflight_package49_authorization.py`, `Submit-Mode1Batch.ps1`, `Invoke-Mode1Execution.ps1`, `case3_standalone_solve_binding.py`, `.agents/qsub-safety-gate.ps1` unchanged and equal to pinned identities;
- frozen production UEL `CE8D5EDC…` path unchanged (checked), RC03 V4 source `92D1A3EC…` unchanged, hold-only deck `64450983…` unchanged, source C07 deck `68489522…` unchanged, V3 `735722C8…` unchanged;
- canonical ledgers `MODE1_EXECUTION_LEDGER.json` (`B427B399…`), `MODE1_BATCH_SUBMISSIONS.json` (`0033BA6D…`), `HPC_JOB_LEDGER.csv` (`90904085…`) byte-unchanged during this operation;
- protected job 1424916 not queried, touched or submitted; no qsub/ssh/scheduler/Abaqus invocation.

## 3. Deployment and rollback

See `DEPLOYMENT_PROPOSAL.md` and `deployable/DEPLOYABLE_FILES.json`, `deployable/DEPLOYMENT.diff`, `deployable/DEPLOYMENT_RECEIPT_TEMPLATE.json`. Production was NOT modified; deployment requires separate independent review approval of the exact candidate hashes above.

## 4. Remaining blockers

See `REMAINING_BLOCKERS.md`.

## 5. Integrity note (transparent record)

During harness development an early fixture implementation used OS hardlinks to stage the immutable hold-only deck inside the temporary negative-test sandbox; one negative case (`M03`) wrote through that link and transiently overwrote `models/pandey_kumar_mode1/329_agent6_c00_pipeline/hold_only_deck/PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp`. The file was immediately restored byte-exactly from git and re-hashed to `64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E`. The fixture builder now always uses copies, never hardlinks. The final qualification run (recorded in `QUALIFICATION_RESULT.json`) confirms every production/immutable identity in `EXPECTED_PRODUCTION` and all three canonical ledgers were byte-identical before and after the run (M19/M20 PASS).
