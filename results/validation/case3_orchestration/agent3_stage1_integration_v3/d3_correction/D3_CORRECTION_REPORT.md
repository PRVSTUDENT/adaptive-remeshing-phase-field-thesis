# D3 CORRECTION REPORT

Operation: `A6_RC03_V4_RECEIPT_PRESENCE_NATIVE_ABORT_CORRECTION_V1`
(ORCH61 Decision D3, owners Agent 6 + Agent 3)

Parent source: `models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for`
sha256 `92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F` (115132 bytes, re-hashed here)

Corrected descendant: `d3_correction/f42_mixed_uel_restart_aware_rc03_v4_d3.for`
sha256 `3544A467BDDDED4B06CD3701DADB22EF8E20AC97AFE0E2F809D5D959ECA19B28` (118306 bytes)

Single candidate variant. No PBS submission, no deployment, no cluster
modification. Frozen production UEL `CE8D5EDC…`, EXP_V1 parent `AB5267E1…` and
job 1424916 are untouched.

---

## 1. The defect

Job 1429020 aborted after 18 s in `IRCPT_PRESENT <- UEXTERNALDB`. The probe
existed to refuse a FRESH job that would overwrite an accepted hold state, but
it established "no receipt" by *opening* the receipt:

```fortran
      OPEN(UNIT=94, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ',
     1     IOSTAT=IOS)
      IF (IOS .EQ. 0) THEN
        IRCPT_PRESENT = 1
        CLOSE(94)
      ENDIF
```

The stage-2 receipt is contractually absent at stage 1 (AC1-4), and the Intel
runtime aborted the process (`forrtl: severe (29)`, signal 6) instead of
returning a non-zero `IOS`. A fail-open probe inside a fail-closed trust root.

A local control on this machine (MinGW gfortran 13.2.0) shows the same `OPEN`
returns `IOS = 2` rather than aborting, which is consistent with the forensics'
open sub-question: the abort is a property of the Abaqus/ifort runtime, not of
the Fortran statement. That is exactly why the correction removes the
`OPEN` instead of relying on `IOSTAT`.

## 2. The correction (9 edits, one logical change plus its guards)

| id | site | change |
|---|---|---|
| D3-C01 | `IRCPT_PRESENT` | `OPEN(STATUS='OLD')` replaced by `INQUIRE(FILE=…, EXIST=LEX, IOSTAT=IOS)`; the classification is factored into the pure function `IRCPT_CLASSIFY(LEX, IOS)` returning **0 = ABSENT**, **1 = PRESENT**, **2 = ERROR_OR_INDETERMINATE**. A non-zero `IOS` always wins over a stale `LEX`. |
| D3-C02 | caller 1, `UEXTERNALDB` LOP=0 FRESH branch | three explicit outcomes plus a defensive `ELSE`. Only `0` sets `RL_STAGE = 1`. `1` keeps code 52. `2` sets the new code **59**. |
| D3-C03 | caller 2, `IWRITE_SNAPSHOT` publication guard | three explicit outcomes plus a defensive `ELSE`. Only `0` may publish. `1` keeps code 57. `2` sets the new code **60**. |
| D3-C04/C05 | local declarations | `INTEGER IRCPT_ST` in `UEXTERNALDB` and `IWRITE_SNAPSHOT`. |
| D3-C06/C07 | `IREAD_RECEIPT` | `INQUIRE` before the `OPEN`; inquiry error -> **30**, absent -> **31** (unchanged meaning), unopenable -> 31. |
| D3-C08/C09 | `IREAD_SNAPSHOT` | `INQUIRE` before the `OPEN`; inquiry error -> **10**, absent -> **11** (unchanged meaning), unopenable -> 11. |

No dummy receipt or snapshot is created. Execution-mode authentication
(`IAUTH_MODE`, `IAUTH_SCAN`, descriptor and attempt-authorisation digests) is
neither removed nor bypassed: every modified path still runs only after it
succeeds.

### Callers updated

`IRCPT_PRESENT` has exactly two executable call sites, and both were updated.
The parent used the `EQ.1`-only pattern at both; the descendant uses a
three-way decision at both. Verified statically (`test_R9_*`) and dynamically
(init path `R1`, publication path `R5`/`R6`).

### Related presence checks audited

| site | verdict |
|---|---|
| `IAUTH_MODE` descriptor `OPEN(STATUS='OLD', IOSTAT=IOS)` | **required input**: a missing descriptor is a legitimate hard refusal (code 51), and the run directory always carries it; left unchanged |
| `IAUTH_SCAN` authorisation `OPEN(STATUS='OLD', IOSTAT=IOS)` | same class, required input, unchanged |
| `IREAD_HEXFILE`, `ICOPY_TEXT` | required inputs on already-validated paths, unchanged |
| `PROBE_MARKER` `OPEN(UNIT=95, STATUS='OLD', IOSTAT=IOS)` | opens a file the routine itself created; guarded by `IF (IOS .EQ. 0)`, unchanged |
| `ISHA256_FILE` | already `INQUIRE(SIZE=, IOSTAT=)` first; unchanged |
| `IWRITE_SNAPSHOT` byte accounting, `IREAD_SNAPSHOT` byte accounting | `INQUIRE(SIZE=)` on a missing file yields `IOS=0, SIZE=-1` here, which the existing size check rejects; unchanged |
| `IREAD_RECEIPT` / `IREAD_SNAPSHOT` | **the two optional-in-principle but required-in-practice predecessor inputs; corrected** |

No numerical code, PROPS, SVARS layout, threshold or constitutive expression
was touched. The only non-comment, non-guard change is the probe itself and the
anchor constant.

## 3. Hashes

| | sha256 |
|---|---|
| parent source | `92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F` |
| **descendant source** | **`3544A467BDDDED4B06CD3701DADB22EF8E20AC97AFE0E2F809D5D959ECA19B28`** |
| parent content anchor | `05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA` |
| **descendant content anchor** | **`DF956F9DD65643F559FB1FCD156CD73E0F993EB690848691DBF28F2C022B3A8D`** |

The anchor rule is `SHA-256` of the source with the 64 declared anchor digits
replaced by `'0'*64`. It was cross-checked against the controller's own
implementation (`controller_candidate/rc03v4_stage1_trust_root.py::anchor_of`),
which reproduces `05301E72…` for the parent and `None` for the descendant
because the descendant no longer contains the old anchor literal - the
controller must be re-bound (section 6).

## 4. Exact diff

`D3_SOURCE_DIFF_92D1A3EC_TO_D3.diff` (deterministic unified diff, n=2) and the
independent native `fc /n` comparison in `_work/fc_native.txt` agree.

11 hunks: 101 lines added, 15 removed, +3174 bytes. The 15 removed lines are
exactly: the two `EQ.1` caller tests, the 4 original probe comment lines, the
6 original probe body lines, the 2 anchor literal lines, and one more `EQ.1`
caller line. Nothing else in the file changed.

## 5. Regressions (offline, pytest 9.1.1 / Python 3.13.5 / gfortran 13.2.0)

`28 passed, 0 failed` - `regressions/D3_REGRESSION_EVIDENCE.json`,
`regressions/pytest_d3_verbose.log`.

| ORCH61 item | tests | result |
|---|---|---|
| missing receipt, authenticated FRESH | `R1_missing_receipt_fresh_mode`, `R1_missing_receipt_probe_is_absent`, `R1_probe_no_longer_opens_the_receipt` | PASS |
| existing valid receipt, FRESH | `R2_valid_receipt_refused_in_fresh_mode` (code 52, receipt unmodified), `R2_valid_receipt_probe_is_present` | PASS |
| existing malformed receipt, FRESH | `R3_malformed_receipt_refused_in_fresh_mode`, `R3_malformed_receipt_probe_is_present` | PASS |
| inquiry error / indeterminate | `R4_classify_truth_table` (6 combinations), `R4_indeterminate_refuses_initialisation` (code 59), `R4_indeterminate_is_not_treated_as_present` | PASS |
| publication, token already present | `R5_publication_refused_when_token_present` (code 57, no snapshot, no `.tmp`) | PASS |
| publication, existence not established | `R6_publication_refused_when_indeterminate` (code 60), `R6_publication_guard_order` | PASS |
| restart refuses invalid/missing predecessor evidence | `R7_restart_pair_missing` (31), `R7_restart_receipt_missing_snapshot_present` (31), `R7_restart_snapshot_missing_receipt_present` (11), `R7_restart_snapshot_inquire_refuses_missing`, `R7_restart_invalid_receipt`, `R7_restart_never_reaches_stage2_without_evidence` | PASS |
| contractually absent files stay absent | `R8_datacheck_style_directory_stays_clean`, `R8_end_of_step_does_not_publish_in_datacheck` (44), `R8_no_dummy_receipt_is_created` | PASS |
| complete caller coverage | `R9_every_ircpt_present_caller_tests_all_three_states`, `R9_no_eq1_only_pattern`, `R9_both_callers_dynamically_reachable` | PASS |
| existing RC03 V4 suite retained | `R10_retained_v4_suite`, `R10_parent_source_unchanged`, `R10_candidate_anchor_self_consistent` | PASS |

The retained, unmodified RC03 V4 matrix (`run_c07_rc03_matrix_v4.py`) was
executed against the descendant with only the source path redirected:
**13 tests, 12 PASS + 1 DECLARED, 0 FAIL** - identical to the same-session
control on the unmodified parent (`regressions/D3_RETAINED_V4_SUITE_RESULTS.json`,
`_work/baseline_parent/…`).

`ERROR_OR_INDETERMINATE` is exercised through `IRCPT_CLASSIFY` directly plus a
fault-injected build. No filesystem condition available on this platform makes
`INQUIRE` return a non-zero `IOSTAT` (nine malformed-path classes were probed
and all returned `IOS=0`), so the caller branches for state 2 are reached with a
test-only injection that forces `IOS=29`; that injection is never shipped
(`_work/harness/f42_rc03_v4_d3_INJECTED.for`, generated at test time).

## 6. Controller trust bindings - PROPOSAL ONLY

`D3_CONTROLLER_TRUST_BINDING_PROPOSAL.json`. The controller pins the old
identity in at least five files (`rc03v4_stage1_trust_root.py` L44/45,
`preflight_package49_authorization.py` L43/44, `Submit-Mode1Batch.ps1`
L37/40/44, the PBS identity check L38, and the launch/scientific manifests), so
the trust root **must** be re-bound to `3544A467…` / `DF956F9D…` before any
release. Nothing was applied.

## 7. Stage 1 release PROPOSAL (not submitted)

Exactly one native stage-1 datacheck, `HOLD_ONLY_DATACHECK`, 1 CPU, 16 GB,
30 min, 0 retries, preserved input
`64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E`, with
AC1-1..AC1-5 assessed independently in `D3_CORRECTION_RECORD.json`
(`stage1_release_proposal.acceptance_criteria`).

| ID | independent assessment |
|---|---|
| AC1-1 datacheck completes cleanly | **READY_TO_TEST.** Offline, LOP=0 completes with `RL_STAGE=1`, `RL_FAIL=0` and no `A6-FATAL` (`R8`), and the runtime no longer aborts. Native completion is NOT established. |
| AC1-2 UEXTERNALDB journal lines | **READY_TO_TEST.** Authentication logic is untouched; the same `A6-MODE:` lines are produced (`R1`). |
| AC1-3 ordered LOP list recorded | **PARTIAL.** The source still emits no explicit ordered-LOP line; `R8` shows LOP=0 is the only callback in a datacheck. |
| AC1-4 no snapshot/receipt, no `.tmp` | **PASS offline.** `R8_datacheck_style_directory_stays_clean`. |
| AC1-5 controller stage receipt | **NOT_READY.** Requires the re-bound controller (section 6). |

## 8. NOT_TESTED natively

1. No Abaqus solver, no datacheck, no PBS submission was executed. The Intel/Abaqus runtime behaviour that caused the abort is **not reproduced**; the correction removes the construct rather than proving the runtime fixed.
2. `INQUIRE` semantics were validated on Windows/MinGW gfortran 13.2.0, **not** on the Abaqus 2023 + ifort 2021.13.0 Linux runtime.
3. The `ERROR_OR_INDETERMINATE` branch of the callers is reached by fault injection, not by a real inquiry error.
4. Compilation was verified with gfortran (`-std=legacy -ffixed-form -ffixed-line-length-132`); **ifort strict conformance of the new `INQUIRE`/`IRCPT_CLASSIFY` code is not verified**.
5. The 16335-element C07 receiver mesh is not exercised (the offline model has 6 physical elements).
6. Restart continuity, accepted-increment commitment and post-hold admissibility remain outside a datacheck by contract.
7. The controller re-binding (section 6) is a proposal; the controller was neither modified nor re-qualified.
8. `IWRITE_SNAPSHOT` code 57/60 remain defence-in-depth: a single-process offline test cannot reach them in a real concurrent-writer race, only by a forced publication attempt.
9. Sequential-unformatted record-marker width remains the provisional 4 bytes (`code 66` is fail-closed).
