# A6_C07_ALT_A1_RC03_HARDENING_AND_EXPERIMENTAL_FREEZE_V3

Operation `A6_C07_ALT_A1_RC03_HARDENING_AND_EXPERIMENTAL_FREEZE_V3` -- AGENT_06 -- 2026-12-15 -- review `HND-C22R-ORCH48-20261215-001`.

**Boundary: offline only. 0 PBS, 0 solver runs, no staging, no commit, no production edit.**
The frozen production identity `CE8D5EDC...` is byte-preserved and not substituted anywhere; the
superseded `C1364CE1...` source is byte-preserved and must not run.

## 1. New experimental identity

| item | value |
|---|---|
| file | `models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03/f42_mixed_uel_restart_aware_rc03_v3.for` |
| sha256 | `735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1` |
| bytes / lines | 84019 / 2385 |
| supersedes | `restart_variant/f42_mixed_uel_restart_aware_v1.for` sha `C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D` (unchanged) |
| complete diff vs frozen | `A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_RC03_V3_V1.diff` sha `BB0295815E9AF2297F8093945DB6B5B7451DE3B49B598BBFCE30287499F16CC3` (63485 bytes, 1666 diff-hunk lines) |
| frozen lines changed | 54, all inside frozen lines 88-156 and line 249 (0 outside) |
| builder | `build/A6_BUILD_RC03_V3_SOURCE.py` (deterministic, re-runnable with `--check`) |

## 2. RC-03 fixes (ORCH48-A6-03)

| id | fix |
|---|---|
| RC03-A | IAUTH_MODE authenticates the positional ASCII descriptor cb_exec_mode_v2.txt in GETOUTDIR (magic 'A6EXECMODE v2', mode=FRESH|RESTART, job=<name>, pred=<name>|NONE, nphys=<n>, pred_dir=SAME|NONE|<abs>). Any missing, malformed or contradictory descriptor leaves the lifecycle unauthenticated, sets RL_FAIL=51 and arms the UEL-side abort. FRESH and RESTART are mutually exclusive in the UEL guard (stage 1 <-> mode 1, stage 2 <-> mode 2); a contradiction terminates. |
| RC03-B | in RESTART mode LOP=0 no longer selects the fresh lifecycle: it sets stage 10 (awaiting restoration) and initialises nothing. Only a fully validated LOP=4 restoration moves the lifecycle to stage 2. The UEL guard rejects every stage other than 1 or 2, so stage 3 (restoring) and stage 10 (awaiting) are hard stops; LOP=1/2/5 before restoration set RL_FAIL and arm the abort. |
| RC03-C | two independent closures. (1) RESTART-declared jobs can never reach the fresh lifecycle (RC03-B). (2) A FRESH-declared job whose first constitutively active UEL evaluation occurs in a step other than step 1 is terminated (the only step of a *RESTART, READ input is Step 2), and a FRESH-declared job refuses to run when an accepted hold receipt manifest is already present in the working directory. Demonstrated before/after against the superseded C1364CE1 source. |
| RC03-D | single fail-closed mechanism: IRESTORE_STATE sets RL_FAIL to a distinct code and arms RL_ARMED; the first constitutively active UEL evaluation then calls XIT (XIT is deliberately NOT called from UEXTERNALDB, per the Abaqus reference). The first recorded failure code is never overwritten by a later event. |
| RC03-E | snapshot v2: header (magic/version/NREC/MAXIDX/step/inc/measured marker size/declared nphys/step+total time/hold job), H(4 GP), d, E_frac, E_elas, psi_f, psi_e, explicit element-identity record 1..NREC, element-type masks, per-element mesh digest, and a trailer (A6CBSTATE_v2END, NREC, 64-bit value digest, evaluated count). Only SV_*_COMMITTED are written. Publication is gated on: accepted increment present (step/inc >= 1), complete coverage (MAXIDX == declared nphys), every physical element actually evaluated (non-zero mesh digest), exact full-file byte accounting, and a full re-read + re-validation of the payload. The finalised, self-digested ASCII receipt manifest cb_hold_receipt_v2.manifest is written LAST and is the publication token; a torn payload or a torn receipt is refused. |
| RC03-F | the restoration directory is resolved explicitly: GETOUTDIR when the descriptor declares pred_dir=SAME, otherwise the declared absolute pred_dir. The resolved receipt and snapshot paths are logged, and IRCPT_CROSS requires the receipt's declared dir and snapshot_path to equal the resolved paths exactly. A predecessor pair that has been moved without republishing its declared location is refused (code 39). |
| RC03-G | PROBE_MARKER writes a known 32-byte sequential-unformatted record and measures the resulting file size, so the record-marker size (4 or 8 bytes) is measured rather than assumed. The measured value is bound into the snapshot header and into the receipt (marker_bytes) and is re-measured by the consumer; a mismatch is refused (codes 28 and 61). |
| RC03-H | the receipt binds hold_job (oldjob identity), nrec/nphys_decl (16335), step (must be 1), inc, step_time, total_time, file_bytes, marker_bytes, the 64-bit value digest, the producing directory and the full snapshot path, plus a manifest self-digest over all of those lines and the ENDOFRECEIPT sentinel. The consumer re-derives the digest from the payload it actually read and cross-checks every field; the mode descriptor supplies the expected oldjob name (pred=). |

New contract files: `cb_exec_mode_v2.txt` (written by the controller into GETOUTDIR),
`cb_committed_state_v2.bin` (accepted terminal payload) and `cb_hold_receipt_v2.manifest`
(finalised self-digested publication token).

### The silent zero-state path, before and after

Scenario: the job is declared RESTART but Abaqus delivers `LOP=0` and never `LOP=4`; the first
constitutive evaluation is attempted at `KSTEP=2`.

- `C1364CE1` (superseded): `LOP=0` sets `RL_STAGE=1`, the UEL guard passes, the fresh `KSTEP==1`
  SVARS gate cannot fire at step 2 -> the constitutive response **is evaluated with an all-zero**
  **committed and trial state** (observed: `ZERO_STATE_UEL_EVALUATED`, exit 0).
- RC-03 v3: `LOP=0` in a RESTART-declared job leaves the lifecycle at stage 10; the first UEL call
  terminates the job (`A6-FATAL: UEL entered after a recorded lifecycle failure, code=71`, exit 42).

## 3. Snapshot / restart-file contracts (ORCH48-A6-06 / A6-07)

- **committed, not trial**: only `SV_*_COMMITTED` is written; poisoning the trial image after the
  accepted commit leaves the snapshot byte-identical.
- **step + increment binding**: publication is refused unless an increment was actually accepted;
  `step`, `inc`, `step_time`, `total_time` are written into the header and the receipt and cross-checked.
- **all 16335 physical elements**: `MAXIDX == declared nphys`, every element must carry a non-zero
  mesh digest (i.e. it was evaluated), and the element-identity record must be exactly `1..NREC`.
- **atomic publication**: payload re-read and re-validated first; the finalised, self-digested,
  `ENDOFRECEIPT`-terminated receipt manifest is written last and is the publication token. Fortran 77
  has no portable rename primitive, so publication is token-based; this limitation is documented and
  the controller must additionally bind the external sha256 of both files.
- **integrity**: header/trailer sentinels, value digest over every number and identity, no trailing data,
  exact byte accounting `156 + 88*NREC + 22*marker_bytes`, measured record-marker fingerprint,
  non-finite screen, `H >= 0` screen.
- **resolved restoration path**: `pred_dir=SAME` uses GETOUTDIR, otherwise the declared absolute
  predecessor directory; the resolved receipt and snapshot paths must equal the paths the receipt
  declares. GETOUTDIR is never assumed to identify the predecessor directory.
- **oldjob / mesh / source / environment**: receipt `hold_job` must equal the descriptor `pred=`;
  per-element mesh digest re-derived at the first forward call; manifests pin the UEL, diff, deck and
  mode-descriptor hashes and the same Abaqus release/compiler environment.

## 4. Fresh-analysis equivalence (ORCH48-A6-05)

Criterion applied: **bit-identical element response**. The same driver links once against frozen
`CE8D5EDC` and once against RC-03; every element's `SVARS(1..18)`, `RHS`, `AMATRIX` and `ENERGY` are
compared as exact IEEE-754 bit patterns, plus the committed `H`/`d` image and the energy CSV, over
`fresh1`, `fresh2` and `fresh2cb` (cutback) on quad and tri elements.

| case | lines compared | identical |
|---|---|---|
| fresh1 | 145 | True |
| fresh2 | 145 | True |
| fresh2cb | 145 | True |

Discrepancies: **none**.

## 5. Regression test results (zero unexplained failures)

`offline_tests/run_c07_rc03_matrix_v3.py` -> `A6_OFFLINE_TEST_RESULTS_V3_RC03.json` (sha `C123B6CBFBB29DA136B79F106401721641D735B588F83F8CC409C23DBAB5D189`).

| test | verdict |
|---|---|
| T01_identity_and_scope | PASS |
| T02_compile | PASS |
| T03_fresh_authenticated_initialisation | PASS |
| T04_rc03_silent_zero_state_path_closed | PASS |
| T05_mode_authentication | PASS |
| T06_restoration_rejection_matrix | PASS |
| T07_snapshot_publication_and_provenance | PASS |
| T08_restoration_roundtrip | PASS |
| T09_fresh_analysis_equivalence | PASS |
| T10_repeated_calls_cutback_order | PASS |
| T11_inprocess_gate_unchanged | PASS |
| T12_offline_boundary_declaration | DECLARED |

- 12 tests, 11 PASS, 0 FAIL, 1 DECLARED; 32 rejection subcases, 5 mode subcases.
- the previous T43 matrix was replayed unchanged -> `A6_OFFLINE_TEST_RESULTS_V1_REPLAY.json`: 10 PASS / 0 FAIL / 1 DECLARED.
- toolchain: gfortran 13.2.0 (MinGW-w64) front end; the four executables were linked with the C driver.

## 6. Indicator provenance and RIKS audit (ORCH48-A6-09 / A6-10)

See `A6_INDICATOR_PROVENANCE_AND_RIKS_RESTART_AUDIT_V3.json` (sha `906647E1CD6D500472DBB6848A807FDEBFDC6D7700E03858179F0C0CF59E50BF`).

- F1852 damage-envelope driver preserved; detector OBSERVATION_ONLY; no crack-corridor seeding.
- `MISESERI`/`MISESAVG` removed from the restart `*ELEMENT OUTPUT` (fatal in a restart analysis) and
  retained in the hold-only deck; no unqualified indicator substituted.
- **LPF is the load proportionality factor, not the cumulative arc length**; `lambda = 0` at the
  restarted accepted hold equilibrium; `OP=MOD` modifies only `N_RP` u2; the 16 `*EQUATION` MPCs and
  `N_RP` are restored model data; the first accepted forward increment must start from the hold state.

## 7. Regenerated four-stage ALT-A1 manifests (all four, same RC-03 identity)

Index `A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1/ALT_A1_V3_MANIFEST_INDEX.json` sha `7FE3A0B689B2B1B19D1B07FEFC788F64459103D7418B3C4BDCFF76B3021407C5`.

| stage | job | walltime | UEL sha256 | manifest sha256 |
|---|---|---|---|---|
| 1 HOLD_DATACHECK | `c3_c07q_a1_s1_hold_dc` | 00:30:00 | `735722C8238E6904` | `FB4E9AF4F6C6BEDE` |
| 2 HOLD_SOLVE | `c3_c07q_a1_s2_hold_solve` | 04:00:00 | `735722C8238E6904` | `C022C8CFC27F491F` |
| 3 FORWARD_RESTART_DATACHECK | `c3_c07q_a1_s3_fwd_dc` | 00:30:00 | `735722C8238E6904` | `3DE3FBC44DF11890` |
| 4 FORWARD_RESTART_SOLVE | `c3_c07q_a1_s4_fwd_solve` | 06:00:00 | `735722C8238E6904` | `565C003E68DE5C45` |

Resources: 1 CPU, <= 16 GB, 0 automatic retries, storage 5 GB is an **unqualified proposal**.

## 8. Offline-tested vs native-Abaqus-required

**Offline (source-level) tested:**
- fixed-form compile of the RC-03 source with gfortran 13.2.0 (syntax/type check + test build)
- authenticated FRESH/RESTART mode selection and every contradictory-mode rejection
- the RC-03 silent zero-state path is closed: a RESTART-declared job that receives LOP=0 without LOP=4 cannot evaluate the constitutive response (demonstrated against the v1 source, which can)
- every malformed/stale/incomplete/incompatible snapshot, receipt and resolved path is rejected fail-closed with a distinct code
- accepted-terminal-state snapshot round-trips bit-exactly for quad (4 GP) and triangle (sentinel) states
- snapshot holds committed rather than trial state and cannot be republished or overwritten
- snapshot/receipt structural integrity: record count, unique element identities, element-type masks, mesh-digest coverage, trailer sentinel, no trailing data, byte accounting, measured record-marker size
- frozen-versus-RC03 fresh-analysis equivalence of SVARS, RHS, AMATRIX, ENERGY and committed state over an accepted-increment and cutback sequence

**Requires native Abaqus execution:**
- whether a *RESTART, READ job delivers LOP=4, LOP=0, or both, and in which order
- whether UEXTERNALDB is invoked at all during a datacheck run
- whether Abaqus restores UEL SVARS across restart for this UEL (documented, not measured)
- byte compatibility of the sequential-unformatted snapshot between the Abaqus Intel Fortran build and the offline gfortran build (only the record-marker size is measured here)
- that GETOUTDIR equals the directory in which the controller stages cb_exec_mode_v2.txt, cb_hold_receipt_v2.manifest and cb_committed_state_v2.bin (scratch-directory behaviour of the site Abaqus profile)
- that the Abaqus solver accepts the *RESTART, READ continuation with NLGEOM=NO RIKS and the removed error indicators
- RIKS restart initial equilibrium, reaction forces, LPF definition, displacement scaling, active BCs, MPC constraints and the first accepted forward increment
- any physical/numerical Case 3 result of any kind

## 9. RC-01 is NOT physically resolved

ALT-A1 removes the snapshot producer/consumer mismatch **at architectural level only** (ORCH48-A6-02).
No snapshot durability, committed-state provenance, native restoration or physical Case 3 result is
established by these software tests, and the independent Agent 1 C07 blockers (ORCH48-C07-01) remain open.

## 10. Remaining blockers / next step

- **ORCH48-C07-01** (BLOCKING_INDEPENDENT_GATE): Agent 1 must still resolve common-coordinate damage irreversibility, serialized-state accuracy, triangle 16256 history assignment and donor-history provenance. RC-01 is closed at architectural level only and no physical C07 qualification may be released on the strength of these software tests.
- **A6-C07-RC-03** (CLOSED_AT_SOURCE_LEVEL__NATIVE_CONFIRMATION_OUTSTANDING): the new identity removes the silent zero-state path and fails closed on every unauthenticated or unvalidated restart state; a native stage-4 run is still required to confirm the production build behaves as the offline build does
- **A6-C07-RC-05** (OPEN_ABI_PRECONDITION): identical Abaqus release / precision / user-subroutine compiler environment required for hold and forward; the stage-4 digest check is the definitive same-build test
- **A6-C07-RC-04** (CONTROLLER_BINDING): the controller must stage cb_exec_mode_v2.txt, cb_hold_receipt_v2.manifest, cb_committed_state_v2.bin and the oldjob restart set, and record their sha256 values
- **no-execution-authorization** (OPEN): 0 new PBS launches are authorized; each stage needs a new finite once-only authorization bound to its manifest sha256

Next step: independent source and manifest review, then a new finite once-only authorization per stage.
The controller must write `cb_exec_mode_v2.txt` into GETOUTDIR for every stage and stage the receipt and
snapshot byte-identically; without the descriptor the RC-03 source refuses to evaluate anything.

