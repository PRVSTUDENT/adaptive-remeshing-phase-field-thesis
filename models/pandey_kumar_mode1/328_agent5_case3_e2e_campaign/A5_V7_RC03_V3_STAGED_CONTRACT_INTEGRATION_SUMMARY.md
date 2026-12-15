# Agent 5 v7 — RC-03 v3 staged contract integration (offline, 0 PBS)

Operation: **A5_CASE3_RC03_V3_STAGED_CONTRACT_INTEGRATION_V7**
Authorization: independent review **HND-C22R-ORCH51-20261215-001**
(finding ORCH51-A5-01 `BOUNDED_OFFLINE_INTEGRATION_APPROVED`).

Boundary: **OFFLINE ONLY** — 0 PBS launches, no SSH, no solver, no staging, no
deployment, no production controller edits (`scripts/hpc` untouched), no
bridge/PAD calls, no automatic retry, no commit. Frozen production UEL
`CE8D5EDC…` untouched; superseded `C1364CE1…` byte-preserved (must-not-run).
`physical_release_authorized = false` in every record emitted by the backend.

## 1. What changed (extend v6; no parallel framework)

Modified: `staged_phase_machine.py`, `case3_backend.py`, `test_staged_backend_v6.py`.
Not modified: `campaign_engine.py`, `state_abi.py`, `test_state_abi_and_backend.py`,
`test_campaign_orchestrator_offline.py`, all `scripts/hpc`, all Agent 6 files.

### 1.1 Experimental identity supersession (C1364CE1 → 735722C8)

* `EXPERIMENTAL_RESTART_UEL_SHA256 = 735722C8…` (Agent 6 RC-03 v3,
  `restart_variant_rc03/f42_mixed_uel_restart_aware_rc03_v3.for`, 84019 B, 2385 L).
* `SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256 = C1364CE1…` registered as
  `SUPERSEDED_HISTORY__BYTE_PRESERVED__MUST_NOT_RUN` with `superseded_by 735722C8`.
* `EXPERIMENTAL_IDENTITY_REGISTRY` (explicit versioned supersession) +
  `classify_experimental_identity` / `require_current_experimental_identity`:
  * superseded C1364CE1 → `SUPERSEDED_EXPERIMENTAL_IDENTITY_MUST_NOT_RUN` (fail closed);
  * frozen CE8D5EDC → `MISMATCHED_EXPERIMENTAL_UEL` (not admissible on the experimental route);
  * unknown/changed bytes → `UNSUPERSEDED_IDENTITY_CHANGE_REQUIRES_VERSIONED_SUPERSESSION`
    (an explicit versioned supersession record is required — changed bytes are never
    silently accepted);
  * `SNAPSHOT_CAPABLE_UFEL_IDENTITIES = (735722C8,)` only.
* `verify_experimental_restart_uel_identity` refuses superseded bytes explicitly,
  refuses changed bytes with the versioned-supersession requirement, and checks the
  RC-03 v3 source contract (descriptor magic, snapshot v2 filenames/magics/trailer,
  receipt manifest magic + `ENDOFRECEIPT`, `A6-MODE`/`A6-RESTORE`/`A6-SNAPSHOT` lines,
  `CALL XIT` fail-closed abort, IMIX8, LRESTART-not-an-indicator).

### 1.2 Execution-mode descriptor `cb_exec_mode_v2.txt` (RC-03 REQ)

* `MODE_DESCRIPTOR_FILENAME`, `MODE_DESCRIPTOR_MAGIC = "A6EXECMODE v2"`,
  positional 6-line parser `parse_exec_mode_descriptor_text` mirroring `IAUTH_MODE`:
  `A6EXECMODE v2` / `mode=FRESH|RESTART` / `job=` / `pred=` / `nphys=` / `pred_dir=`.
* FRESH requires `pred=NONE` and `pred_dir=NONE`; RESTART requires a non-empty
  predecessor and `pred_dir=SAME` or an absolute path (contradictions → fail closed).
* `read_exec_mode_descriptor_file` (missing ⇒ `MODE_DESCRIPTOR_MISSING`),
  `validate_exec_mode_descriptor_file` (stage/job/pred/pred_dir/nphys/mode mismatches
  ⇒ `MODE_DESCRIPTOR_CONTRADICTORY`), `build_exec_mode_descriptor_text` /
  `write_exec_mode_descriptor_file`.
* Stage mapping: S1 `HOLD_DATACHECK` = FRESH, S2 `HOLD_SOLVE` = FRESH,
  S3 `FORWARD_RESTART_DATACHECK` = RESTART, S4 `FORWARD_RESTART_SOLVE` = RESTART,
  `pred = c3_c07q_a1_s2_hold_solve`, `nphys = 16335` for C07 (fixture-scaled offline).
* Backend: each RC-03 stage writes/validates its descriptor into the offline stage
  directory, stages the descriptor byte-identically into the manifest `files` map,
  binds `mode_descriptor_sha256` in the manifest, the forward authorization
  (`mode_descriptor_sha256`, `exec_mode=RESTART`), the restart linkage
  (`oldjob_job_name` = descriptor `pred=`), the hold gate and the gate receipt
  (`rc03_mode_descriptor_sha256`). Missing/malformed/contradictory descriptor makes
  the lifecycle unauthenticated → gate fails closed (`FAIL` receipt, no forward stage).

### 1.3 Snapshot v2 + receipt v2 publication contract

* `SNAPSHOT_FILENAME = cb_committed_state_v2.bin`, `SNAPSHOT_MAGIC = A6CBSTATE_v2`,
  `SNAPSHOT_VERSION = 2`, `SNAPSHOT_TRAILER_MAGIC = A6CBSTATE_v2END`, 11 records,
  `snapshot_v2_expected_bytes = 156 + 88*NREC + 22*marker_bytes`.
* `snapshot_v2_digest_model` mirrors the v3 source digest exactly (seed `12346`,
  `MAXI, WSTEP, WINC, MRK, NPHYSD`, H KPT-major, d, per-element energy/psi, per-element
  `(ETYPE, CDIG, element identity I=1..NREC)`).
* `write_committed_state_snapshot_file` / `parse_committed_state_snapshot_file`
  implement the v2 layout and the `IREAD_SNAPSHOT` checks: header/trailer sentinels,
  `NREC == MAXIDX == NPHYSD`, measured record-marker fingerprint (4/8 bytes), unique
  element identities `1..NREC`, element-type masks `{1,2,3,4,8,12}`, non-zero mesh
  digest for every physical element, `NEVAL == NREC`, no trailing data, exact byte
  accounting, non-finite/domain screens, value digest. A v1 snapshot is refused.
* `cb_hold_receipt_v2.manifest`: `build_hold_receipt_v2_lines` /
  `write_hold_receipt_v2_manifest` / `parse_hold_receipt_v2_manifest_file` mirror
  `IWRITE_RECEIPT` / `IREAD_RECEIPT` (magic `A6HOLD_RECEIPT v2`, `hold_job`, `nrec`,
  `nphys_decl`, `step`, `inc`, `step_time`, `total_time`, `file_bytes`, `marker_bytes`,
  `digest`, `dir`, `snapshot_path`, `wrote_at_lop=6`, self-digested `manifest_digest`
  with `IHASH_STR`, final `ENDOFRECEIPT`). A torn / unfinalised / trailing-data /
  tampered receipt is refused.
* `snapshot_v2_identity_from_files` verifies the pair, cross-checks every bound field
  and the resolved `dir`/`snapshot_path`, and binds **BOTH external sha256 values**
  (`file_sha256`/`snapshot_sha256` and `hold_receipt_manifest_sha256`);
  `validate_snapshot_v2_binding` enforces the controller pins. `validate_restart_snapshot`
  requires the v2 fields and rejects v1/superseded producers.

### 1.4 Agent 6 V3 ALT-A1 stage manifest pins

* `RC03_STAGE_MANIFEST_PINS` (four manifests: shas/bytes/job/mode/pred/walltime/
  required descriptor lines), `RC03_STAGE_MANIFEST_INDEX_SHA256 = 7FE3A0B6…`,
  `RC03_FREEZE_RECORD_SHA256 = 9043A8F3…`, `RC03_SOURCE_DIFF_SHA256 = BB029581…`,
  `RC03_REGISTERED_C07_DECK_SHA256 = 68489522…`.
* `verify_rc03_stage_manifest_package(repo_root)` verifies the index, all four
  manifests, the freeze record, source diff and (if present) the Agent 1 C07 deck;
  checks UEL pin 735722C8, 1 CPU / 16 GB / walltimes 00:30, 04:00, 00:30, 06:00 /
  0 retries / 0 PBS / no production replacement / exact required descriptor content.
  Any byte change raises `REGISTERED_MANIFEST_PIN_MISMATCH` and demands an explicit
  versioned supersession record.

### 1.5 Authorization records

* `build_hold_acceptance_receipt` / `build_forward_authorization` / stage receipts /
  staged-cycle record all carry `physical_release_authorized = false` and
  `production_uel_replacement_authorized = false`; validation refuses any record
  claiming otherwise. `RC03_EXPERIMENTAL_CONTRACT` records the contract with
  `pbs_authorized = 0`, `physical_release_authorized = false`.

## 2. Explicit test updates (old → new; documented)

`test_staged_backend_v6.py` was updated **explicitly** for the supersession:

| Test | Change | Why |
|---|---|---|
| `test_experimental_restart_uel_identity_and_source_contract` | expected sha `C1364CE1…` → `735722C8…`; check ids updated to v3 contract patterns; qualification status `CONDITIONAL…` → `EXPERIMENTAL_CANDIDATE…`; added superseded-source assertion | identity superseded (Agent 6 V3 freeze) |
| `test_agent6_v2_stage_packages_agree_with_staged_identities` | V2 packages now asserted to pin C1364CE1 (superseded, must-not-run); added full V3 ALT-A1 package assertions (735722C8 in all four, index 7FE3A0B6, descriptor lines, 1 CPU / 16 GB / walltimes, 0 retries) | V2 package rejected; V3 selected |
| `test_digest_tamper_rejected` | flip offset updated from v1 header (48 B) to v2 header (124 B payload / 132 B record) | snapshot layout v2 |
| `snapshot_identity()` helper | added v2 fields: `snapshot_contract_version`, `nphys_decl`, `marker_bytes`, `hold_job`, `snapshot_sha256`, `hold_receipt_manifest_sha256` | both external sha256 values + token binding mandatory |
| `test_corrupted_snapshot_identity_rejected` | `version: 2` (was invalid) replaced by `version: 1` / `version: 3` / v1 magic; added marker/nphys/manifest-sha cases | v2 is current; v1 belongs to superseded C1364CE1 |
| `test_missing_committed_history_rejected` | now also removes `hold_receipt_manifest_sha256`, `marker_bytes`, `hold_job` | v2 required fields |
| `StagedFixture` | writes the v2 snapshot (marker 4, hold_job = stage-2 job name, nphys 2) **and** the finalised receipt-v2 manifest; cfg pins both external sha256 values, `expected_hold_job_name`, `expected_marker_bytes` | gate now requires the snapshot-v2/receipt-v2 pair and both shas |
| `test_incorrect_oldjob_refused_at_forward_preparation` | rebuilt authorization now carries the issued `mode_descriptor_sha256` | RC-03 authorization must bind the descriptor |

## 3. New tests (25)

* `TestRC03IdentitySupersessionAndPins` — superseded identity classification/refusal,
  frozen-route refusal, explicit-versioned-supersession requirement, backend rejection
  of superseded and changed source bytes, manifest/authorization superseded guards,
  V3 manifest package pin verification + silent-byte-change rejection (manifest, index
  and missing-file cases), `physical_release_authorized=false` everywhere, contract record.
* `TestRC03ModeDescriptorContract` — FRESH/RESTART stage mapping, exact descriptor build
  for all four Agent 6 stages, missing/malformed/contradictory descriptor fail-closed
  matrices (magic, mode, job, nphys, line count, trailing data, FRESH-with-pred,
  FRESH-with-pred_dir, RESTART-without-pred, RESTART-relative-pred_dir, stage/job/pred/
  pred_dir/nphys mismatches), backend contract helper.
* `TestRC03SnapshotV2Contract` — v2 layout roundtrip + byte formula, marker-8 roundtrip
  and fingerprint refusal, trailer/trailing/truncation fail-closed, element-identity /
  zero mesh-digest / element-type / nphys checks, receipt-v2 manifest roundtrip and
  torn/unfinalised/tampered/trailing/wrong-magic/missing refusals, pair identity with
  both external sha256 bindings and mismatch refusals, pair cross-checks.
* `TestRC03StagedBackendContract` — four stage descriptors written/bound in manifests
  and authorizations, gate fail-closed for missing/contradictory/malformed hold
  descriptor, gate fail-closed for controller sha mismatch (snapshot and receipt),
  tampered/missing receipt manifest, tampered staged descriptor manifest hash, full
  cycle keeps `physical_release_authorized=false` and binds both external shas.

## 4. Test result

`python -m pytest -v` → **153 passed, 0 failed, 0 skipped** (`TEST_LOG_v7.txt`).
(Baseline v6: 128 passed.)

## 5. Files

Modified/created in this directory only: `staged_phase_machine.py`, `case3_backend.py`,
`test_staged_backend_v6.py`, `TEST_LOG_v7.txt`, this summary and
`A5_V7_RC03_V3_STAGED_CONTRACT_INTEGRATION_V1.json`.

## 6. Blockers (unchanged, recorded not claimed satisfied)

* `ORCH48-C07-01` Agent 1 common-coordinate irreversibility closure (independent gate).
* `A6-C07-RC-04` controller staging of `cb_exec_mode_v2.txt`,
  `cb_hold_receipt_v2.manifest`, `cb_committed_state_v2.bin` and recording all
  sha256 values before any launch.
* `A6-C07-RC-05` identical Abaqus release / precision / compiler environment (same-build
  stage-4 digest check is the definitive test).
* Native Abaqus unknowns (LOP sequence, GETOUTDIR staging location, datacheck UEL
  invocation) and `no-execution-authorization` (0 new PBS launches; each stage needs a
  separate finite once-only authorization bound to its manifest sha256).
* No physical Case 3 result is claimed or produced.
