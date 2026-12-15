# DEPLOYMENT AND ROLLBACK PROPOSAL — RC03 V4 STAGE-1 ISOLATED CONTROLLER V2

- Operation: `A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V2`
- Agent: `AGENT 3 (existing controller owner)`
- Review basis: `HND-C22R-ORCH55-20261215-001` (W05/W06; finding ORCH55-A6-09/10)
- Status: **OFFLINE QUALIFICATION COMPLETE — DEPLOYMENT NOT PERFORMED; independent review approval requested for the exact bytes below.**
- New PBS authorized/consumed: **0**. No SSH, qsub, Abaqus, scheduler query, commit or PAD publish.

## 1. Exact files proposed for deployment

The exact candidate files live only under
`results/validation/case3_orchestration/agent3_stage1_controller_v2/deployable/`.
`scripts/hpc/` and `.agents/` are untouched (hash-verified before and after the qualification run).

| Status | Target path | Production SHA-256 (before) | Candidate SHA-256 (after) | Bytes |
|---|---|---|---:|---:|
| MODIFIED | `scripts/hpc/mode1_execution_gate.py` | `A859659AA37671B79C69D5EB6A185BABA8D02424BE56F4C455290A72CC2530E8` | `D13E766A6BA05F32FB776648D565C5EE2CA803F777D778B0DE3C5807F1277B47` | 106176 |
| MODIFIED | `scripts/hpc/preflight_package49_authorization.py` | `53763DC70FF575758137770CEB63943FC9E06E6235B879044A7E5E6E6988476F` | `4F50C89F80BC6EA8D6B73919EB5F6A684DD9AE848FB858BECD5A4AC95FFC97FF` | 65213 |
| MODIFIED | `scripts/hpc/Submit-Mode1Batch.ps1` | `73982C55697B8F5D1C04B540A2B4AAB6F958578FC8AFDDACBBBA64D391BD5063` | `3A66B214688267D016FFB3C4B2FFD912C17DC2059EA996BEFE88E74CED97272E` | 27080 |
| NEW_FILE | `scripts/hpc/rc03v4_stage1_trust_root.py` | — | `8E820D3305C5E05FE2C38EB181E6E176EF3502442798694FFFF463AECCAD167E` | 63955 |

- Exact unified diff: `deployable/DEPLOYMENT.diff`, SHA-256 `87131472CBEF6B87A13B4940D7CDED7AEDF370D62693A1550841F180FF2EE4C7`.
- Machine-readable manifest: `deployable/DEPLOYABLE_FILES.json`.
- Deployment receipt template: `deployable/DEPLOYMENT_RECEIPT_TEMPLATE.json`.
- Unchanged: `scripts/hpc/Invoke-Mode1Execution.ps1`, `scripts/hpc/Invoke-Mode1Engine.ps1`,
  `scripts/hpc/case3_standalone_solve_binding.py`, `.agents/qsub-safety-gate.ps1`,
  `scripts/hpc/notify_mode1_submitted.sh`, frozen production UEL `CE8D5EDC…`, RC03 V4 source `92D1A3EC…`,
  hold-only deck `64450983…`, source C07 deck `68489522…`, accepted V3 `735722C8…`.

Deployment = byte copy of the four candidate files onto the target paths, then re-hash verification against the table above. Nothing else changes. Rollback = restore the three production baseline files byte-exactly and delete the new `scripts/hpc/rc03v4_stage1_trust_root.py`.

## 2. What the deployed revision enforces

1. `mode1_execution_gate.py`: adds adapter `mode1-rc03v4-stage1-qualification-v1` / technical stage `RC03_V4_STAGE1_HOLD_DATACHECK`; exact manifest/resource/source/deck/mesh/acceptance validation; preflight proof binding; `reserve()` issues the single once-only trust-root authorization inside the existing locked ledger transaction; `dependency_error()` refuses prior issued/consumed/ambiguous attempts. All existing adapter paths and `case3_standalone_solve_pin` logic are unchanged.
2. `preflight_package49_authorization.py`: admits only the new adapter through a fail-closed exact-pinned branch; verifies staged files, exact resource envelope, four-file contract inventory, acceptance criteria, no predecessor, exact PBS directives (`#PBS -q entry_imfdfkmq`, `select=1:ncpus=1:mem=16gb`, `walltime=00:30:00`, `#PBS -r n`); emits `RC03V4_STAGE1_READY` with binding block bound to the manifest; existing adapter branches unchanged.
3. `Submit-Mode1Batch.ps1`: mirrors the exact stage-1 opt-in predicate fail-closed; before qsub calls `scripts/hpc/rc03v4_stage1_trust_root.py --emit-contract-files` and atomically stages `cb_exec_mode_v3.txt`, `cb_exec_mode_v3.sha256`, `cb_attempt_auth_v1.txt`, `cb_attempt_auth_v1.sha256` into GETOUTDIR only for an ISSUED record bound to the exact manifest bytes and reservation. Existing standalone SOLVE and Case 3 branches unchanged.
4. `rc03v4_stage1_trust_root.py`: implements the ten-binding trust-root contract, T0–T5 validator, once-only issue/consume/ambiguous transaction state machine and controller contract-file emission. Ledger state is stored in a new section `rc03v4_stage1_trust_root` of the existing canonical `project_coordination/MODE1_EXECUTION_LEDGER.json`; no competing canonical ledger file is created.

## 3. Preconditions that remain before any execution

1. Independent review and approval of the exact bytes/diff above (this proposal).
2. Agent 6 corrected versioned stage-1 manifest carrying the exact fields in `fixtures/STAGE1_MANIFEST_EXPECTED_BINDINGS_V2.json` (launched deck `64450983…`, source deck `68489522…`, instantiated canonical mesh `A53C80B5…`, reconciled measurable acceptance criteria) and its exact SHA-256 published in the release package.
3. Separate independent execution-release decision bound to the exact corrected manifest, controller revision and authorization identities.
4. Live preflight on the real cluster and single serial HOLD datacheck (1 CPU / 16 GB / 00:30:00 / queue `entry_imfdfkmq`, no retries) only after items 1–3.

## 4. Rollback procedure

Preconditions: no stage-1 submission was reserved/launched with the deployed revision, or if accounting exists preserve all ledgers/receipts and roll back source files only; never delete or rewrite accounting state.

1. Read `deployable/DEPLOYABLE_FILES.json`; verify every `baseline_sha256` and `deployable_sha256` against current repository bytes.
2. Restore `scripts/hpc/mode1_execution_gate.py` to `A859659AA37671B79C69D5EB6A185BABA8D02424BE56F4C455290A72CC2530E8`.
3. Restore `scripts/hpc/preflight_package49_authorization.py` to `53763DC70FF575758137770CEB63943FC9E06E6235B879044A7E5E6E6988476F`.
4. Restore `scripts/hpc/Submit-Mode1Batch.ps1` to `73982C55697B8F5D1C04B540A2B4AAB6F958578FC8AFDDACBBBA64D391BD5063`.
5. Delete `scripts/hpc/rc03v4_stage1_trust_root.py` (new file).
6. Re-hash the three restored files and confirm exact equality with the baseline SHA-256 values; record a rollback receipt. No production ledger changes are needed for a pre-execution rollback.
