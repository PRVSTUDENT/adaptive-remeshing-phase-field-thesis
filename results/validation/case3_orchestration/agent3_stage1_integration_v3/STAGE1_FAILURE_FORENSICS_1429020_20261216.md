# STAGE-1 FAILURE FORENSICS - PBS 1429020.mmaster02

Read-only forensics of the failed RC03 V4 stage-1 HOLD datacheck. No PBS submission, no
retry, no qdel/qmove, no remote modification. Every artefact preserved. Jobs 1424916, H15,
HOLD_AT_V3 and F1852 were not touched.

Job identity: `c3_c07q_a1_s1_hold_dc`, queue `normal_imfdfkmq`, exec_host `mnode098/1`,
stime `Wed Dec 16 02:44:01`, obittime `02:44:26`, Exit_status 1, walltime `00:00:18`,
mem `491636kb`.

---

## Intended

The controller launch manifest
(`STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V2.json`, sha256
`D13321FFDC47724E5715760B10DF168F45CD31ACAE2AAD89786075E64D17F049`) declares ONE stage-1
job of kind `DATACHECK`, single rank, 1 cpu, 16 GB, `entry_imfdfkmq` queue:

```
abaqus job=c3_c07q_a1_s1_hold_dc input=PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp
       user=f42_mixed_uel_restart_aware_rc03_v4.for cpus=1 memory=16 gb
       datacheck interactive
```

The stated purpose is "native compile/link and datacheck behaviour for the pinned hold-only
deck and pinned RC03 V4 source; no solve, no restart, no accepted-increment or snapshot
claim". The manifest's own `status` is
`PROPOSAL_ONLY__UNSUBMITTED__NOT_AUTHORIZED__NOT_DEPLOYED__ZERO_PBS_AUTHORIZED`, and
`external_predecessor_required` is `false` - i.e. the run directory is contractually
expected to contain no predecessor receipt or snapshot.

Acceptance is AC1-1..AC1-5 of the Agent 6 stage acceptance contract V2, quoted verbatim in
the manifest `acceptance_criteria`.

## Implemented

The launched user subroutine is `f42_mixed_uel_restart_aware_rc03_v4.for`, 115132 bytes,
sha256 `92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F`. The deployed
copy on the cluster hashes to the same value, and so does
`models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03_v4/`
`f42_mixed_uel_restart_aware_rc03_v4.for`. Deployed bytes = declared bytes.

The unit-94 sites in that source (line numbers of the deployed/repo copy):

| line | statement | FILE= expression |
|---|---|---|
| 1476 | `IRCPT_PRESENT` | `TRIM(GETOUTDIR)//'/cb_hold_receipt_v2.manifest'`, `STATUS='OLD'`, `IOSTAT=IOS` |
| 1573 | `IAUTH_MODE` | `TRIM(GETOUTDIR)//'/cb_exec_mode_v3.txt'`, `IOSTAT=IOS` |
| 1862 | `IAUTH_SCAN` | `TRIM(OUTDIR_STR)//'/cb_attempt_auth_v1.txt'`, `IOSTAT=IOS` |
| 2355 | `IWRITE_RECEIPT` | `TRIM(RECF)`, `STATUS='REPLACE'` (writer, LOP=6 only) |
| 2433 | `IREAD_RECEIPT` | `TRIM(RECF)`, `STATUS='OLD'`, `IOSTAT=IOS` |
| 2960 | `IRESTORE_STATE` | `RECF = TRIM(RSTDIR)//'/cb_hold_receipt_v2.manifest'` |

`IRCPT_PRESENT` (lines 1464-1483) is a pure presence probe:

```
      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_hold_receipt_v2.manifest'
      IRCPT_PRESENT = 0
      OPEN(UNIT=94, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ', IOSTAT=IOS)
      IF (IOS .EQ. 0) THEN
        IRCPT_PRESENT = 1
        CLOSE(94)
      ENDIF
      RETURN
```

It is called from exactly two places: `UEXTERNALDB` LOP=0 after a successful `IAUTH_MODE`
(line 249, guarding the FRESH lifecycle), and `IWRITE_SNAPSHOT` (line 2145, refusing to
overwrite an existing publication token).

The file is **not a staged input**. It is the stage-2 publication token, written by
`IWRITE_RECEIPT` only at LOP=6 after an accepted increment. For stage 1 the contract
requires it to be ABSENT (AC1-4).

## Observed

First authoritative fatal error, from the PBS log
(`submit_M1_RC03V4_S1_HOLD_DC.log`) - the `forrtl` line directly after `Run standard`:

```
forrtl: No such file or directory
forrtl: severe (29): file not found, unit 94,
        file /scratchtemp/pr21vyci/runs/mode1_a6_v4_stage1/cb_hold_receipt_v2.manifest
... *** ABAQUS/standard rank 0 terminated by signal 6
... *** ERROR CATEGORY:  ELEMENT LOOP
Abaqus Error: Abaqus/Standard Analysis exited with an error
```

This is the first and only fatal error. Preceding stages all succeeded:

- Identity: `Identity OK UEL=92d1a3ec... INP=64450983...`
- Compile: ifort 2021.13.0, remarks only (no errors), 02:44:06-02:44:15
- Link: GNU ld 2.30-128.el8_10, clean
- Input processor: 02:44:15-02:44:17, `End Analysis Input File Processor`
- `Begin Abaqus/Standard Datacheck`, `Begin Abaqus/Standard Analysis`, 02:44:17

The `.msg` journal records a fully successful mode authentication and then nothing but the
crash:

```
 A6-MODE: authenticated mode= 1  job=c3_c07q_a1_s1_hold_dc pred=NONE
  nphys= 16335  mrk= 4
 A6-MODE: uel=92D1A3EC...F34F  anchor=05301E72...15BA
 A6-MODE: campaign=C3_C07_HOLD_GATE_QUALIFICATION_V1 attempt=A6Q-V4-ATTEMPT-0001
 A6-MODE: resolved descriptor path=
 /scratchtemp/pr21vyci/runs/mode1_a6_v4_stage1/cb_exec_mode_v3.txt
```

There is no `A6-FATAL` line anywhere in `.msg` or `.dat` (grep count 0), and no
`A6-SNAPSHOT:` line. The `.dat` ends with a clean `END OF USER INPUT PROCESSING` and a
problem-size block (49005 elements, 16365 nodes) plus a job-time summary - no error.

The exception file `c3_c07q_a1_s1_hold_dc.00.677367.exception` callstack pinpoints the
frame:

```
libc abort <- for__issue_diagnostic <- for__io_return <- for_open
  <- libstandardU ircpt_present <- libstandardU uexternaldb
  <- libABQSMAStaCore openfs <- std_main
```

`openfs.f:196` is where Abaqus calls UEXTERNALDB. Procedure TYPE 0, Context `ELEMENT LOOP`,
Phase `std`, Abaqus 2023 6.23-1.

Run-directory inspection (`ls -la`, read-only) confirms the absence of
`cb_hold_receipt_v2.manifest`, `cb_hold_receipt_v2.manifest.tmp`,
`cb_committed_state_v2.bin` and `cb_committed_state_v2.bin.tmp`. Present: the deck, the V4
`.for`, the PBS script, `job_notifications.sh`, `notify_mode1_submitted.sh`,
`preflight_package49_authorization.py`, the launch manifest V2, and the four contract files
`cb_exec_mode_v3.txt/.sha256`, `cb_attempt_auth_v1.txt/.sha256`.

Deployed contract files and deck match the reservation record exactly:

| file | deployed sha256 | recorded |
|---|---|---|
| cb_exec_mode_v3.txt | `0F94D7B0...70BB` | `0F94D7B0...70BB` |
| cb_exec_mode_v3.sha256 | `5D18E290...6F6A` | `5D18E290...6F6A` |
| cb_attempt_auth_v1.txt | `9346B43F...D546` | `9346B43F...D546` |
| cb_attempt_auth_v1.sha256 | `7921D16D...1140` | `7921D16D...1140` |
| PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp | `64450983...0E20` | `64450983...0E20` |

Compile-log line numbers agree with the deployed source (probe_marker 1422, uel 467,
umat 1270, iwrite_snapshot 2067, iread_snapshot 2553), confirming that the compiled
translation unit is the declared one.

## Why it matters

This is a **fail-open in the presence probe of a fail-closed trust root**. The probe exists
specifically to refuse a FRESH job that would overwrite an accepted hold state. It aborts
the whole Abaqus analysis instead of returning `IRCPT_PRESENT = 0` when the (correctly)
absent file cannot be opened. The stage-1 datacheck can therefore never pass on a clean
directory, which is exactly the condition the contract mandates (`external_predecessor_required: false`,
AC1-4 requires absence). Zero retries are authorized, so one stage-1 PBS allowance
(`remaining_stage1_allowance: 0` after ORCH59) was consumed by a defect that is
independent of the scientific model.

## Investigated

1. **First fatal error.** Established from the PBS log and corroborated by the exception
   callstack and `.msg`. Single fatal event; nothing earlier.
2. **Unit 94 / `cb_hold_receipt_v2.manifest` expectation.** Located the `OPEN(UNIT=94, ...)`
   in `IRCPT_PRESENT` at line 1476 of the deployed source (verified on the cluster with
   `sed -n '1464,1483p'` of the deployed copy). `FILE=` is
   `TRIM(GETOUTDIR)//'/cb_hold_receipt_v2.manifest'`. The file is a stage-2 output, not a
   staged input: the staging inventory
   (`STAGED_FILE_HASH_INVENTORY_V1.json`) lists only the deck, the `.for`, the PBS script
   and `job_notifications.sh`, and explicitly excludes only the four controller-written
   contract files. The acceptance contract lists `cb_hold_receipt_v2.manifest (stage-2 publication)`.
   Nothing copies it into the run dir for stage 1; it must be absent.
3. **Path resolution.** `GETOUTDIR` resolved correctly - the descriptor was found at
   `/scratchtemp/pr21vyci/runs/mode1_a6_v4_stage1/cb_exec_mode_v3.txt` (IAUTH_MODE opened
   `UNIT=94` on it successfully at line 1573 and read all 22 fields). The same
   `OUTDIR_STR` is used to build the receipt name, and that name is the path Abaqus reports
   in the `forrtl` message. So the path is right; only the open of the absent file is wrong.
4. **Contract files.** All four present and digest-identical to the reservation record;
   descriptor authenticates (mode=1 FRESH, pred=NONE, nphys=16335, mrk=4).
5. **Source identity.** Deployed `.for` hash equals the declared V4 identity on disk, on
   the cluster and in the local staged copies under `332_...` and `333_...`.
6. **Absence of publication artefacts.** `ls` of the run dir - no receipt, no snapshot, no
   `.tmp` forms.
7. **Repository-wide searches** for `cb_hold_receipt_v2` (findstr over `models/`) show the
   name is the stage-2 publication token throughout the contract records
   (`A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json`,
   `A6_S1I3_ACCEPTANCE_AND_OBSERVABILITY_HANDOFF_V1.json`,
   `A6_V4_READINESS_CONTROLLER_TRUST_ROOT_CONTRACT_V1.json`), and that
   `A6_S1V2_PREFLIGHT_EXPECTATIONS_V1.json` PF-22 expects "no cb_committed_state_v2.bin,
   no cb_hold_receipt_v2.manifest, no *.tmp".

## AC1-1 .. AC1-5

| ID | Criterion (abridged) | Classification | Evidence |
|---|---|---|---|
| AC1-1 | Datacheck completes; `.dat`/`.msg` free of error and of `A6-FATAL`; compile/link clean | **FAIL** | Datacheck did NOT complete: `forrtl: severe (29)` then signal 6, `ERROR CATEGORY: ELEMENT LOOP`, `Abaqus/Analysis exited with errors`. Compile/link were clean and no `A6-FATAL` line exists, but the completion requirement is violated. |
| AC1-2 | If UEXTERNALDB invoked, journal has the `A6-MODE: authenticated ...` line, binding lines and `resolved descriptor path=...` | **PASS** (authentication itself) | All required lines present in `.msg`: `authenticated mode= 1 job= c3_c07q_a1_s1_hold_dc pred= NONE nphys= 16335 mrk= 4`; `uel=92D1A3EC...F34F anchor=05301E72...15BA`; `campaign=C3_C07_HOLD_GATE_QUALIFICATION_V1 attempt=A6Q-V4-ATTEMPT-0001`; `resolved descriptor path= /scratchtemp/pr21vyci/runs/mode1_a6_v4_stage1/cb_exec_mode_v3.txt`. UEXTERNALDB was invoked (callstack frame 6). The criterion concerns the journal content and is satisfied; the job still failed afterwards. |
| AC1-3 | Log/receipt records whether UEXTERNALDB was invoked and the ordered LOP list (LOP in {0,1,3}), or the literal token `UEXTERNALDB_NOT_INVOKED_IN_DATACHECK` | **NOT_REACHED** | UEXTERNALDB was invoked at LOP=0 only; no LOP=1 or LOP=3 event occurred before the abort. The source writes no explicit LOP list line, so the ordered LOP list is not recorded anywhere. The `UEXTERNALDB_NOT_INVOKED_IN_DATACHECK` token is inapplicable (it WAS invoked). No controller stage receipt exists because the job died. |
| AC1-4 | NO snapshot and NO receipt from a datacheck; `cb_committed_state_v2.bin`, `cb_hold_receipt_v2.manifest` and their `.tmp` forms absent | **PASS** (observed state) | `ls -la` of the run dir: all four are absent. No `A6-SNAPSHOT:` line in `.msg`. Note the irony: this criterion is met, and the probe that aborted was trying to confirm precisely this absence. |
| AC1-5 | Controller records in the stage receipt the sha256 of the FOUR contract files, the TWO staged files and the Abaqus release/precision/compiler identification | **NOT_REACHED** | No stage receipt was produced (the job aborted before any controller post-processing). The underlying values are independently verifiable in this forensics (four contract digests, `.for`=92D1A3EC..., `.inp`=64450983..., Abaqus 2023 build 2022_09_28-20.11.55 183150, ifort 2021.13.0), but the criterion requires them recorded in the receipt, which does not exist. |

AC1-1 is the only FAIL. AC1-2 and AC1-4 are satisfied in the artefacts that exist. AC1-3
and AC1-5 are NOT_REACHED - they are not marked failed because execution never got far
enough to produce their evidence.

## Exact failure mechanism

**Status: (d) something else - a fail-open defect in the presence probe `IRCPT_PRESENT` of
the experimental UEL, triggered by the contractually-required absence of the stage-2
receipt token.**

Evidence-backed chain:

1. The run dir contains no `cb_hold_receipt_v2.manifest` - correct by contract for stage 1
   (AC1-4, `external_predecessor_required: false`).
2. `UEXTERNALDB` LOP=0 ran `IAUTH_MODE`, which authenticated successfully (descriptor and
   authorisation present, digests matching the reservation record).
3. With `RL_MODE = 1` (FRESH) it called `IRCPT_PRESENT(0)` to check for a pre-existing
   publication token.
4. `IRCPT_PRESENT` built `TRIM(GETOUTDIR)//'/cb_hold_receipt_v2.manifest'` and executed
   `OPEN(UNIT=94, ..., STATUS='OLD', ACTION='READ', IOSTAT=IOS)`.
5. The file does not exist, and the Intel runtime aborted the process
   (`forrtl: severe (29): file not found` -> `abort` -> signal 6) rather than returning a
   non-zero `IOS`.
6. Because the process aborted, the `IF (IOS .EQ. 0)` guard never ran, `IRCPT_PRESENT`
   never returned 0, and the FRESH lifecycle never advanced to `RL_STAGE = 1`. No UEL
   evaluation happened - consistent with the manifest `nphys` not being reached.

Not (a): the file is not a missing staged input - it is supposed to be absent, and every
staged input that IS required is present and digest-verified.
Not (b): the path is correct; `GETOUTDIR` resolved the same directory that successfully
served `cb_exec_mode_v3.txt` and `cb_attempt_auth_v1.txt`.
Not (c): the controller contract was honoured - the four contract files are present with
exactly the reserved digests.

**Unresolved sub-question:** the deployed source passes `IOSTAT=IOS` on that `OPEN`, which
in a conforming Intel Fortran runtime should return a non-zero `IOS` instead of aborting.
The observed abort in `for__io_return`/`for_open` therefore indicates either a
runtime/library interaction specific to this Abaqus 2023 + ifort 2021.13.0 build (e.g. the
Abaqus runtime's own IO error handling promoting the condition to a fatal diagnostic) or
an `IOSTAT` handling behaviour of that build. This forensics proves WHAT aborted and WHERE;
it does not prove the precise reason `IOSTAT` did not suppress the diagnostic. That needs a
reproducer outside the HPC (no new PBS submissions were made).

## UEL identity and status

| | sha256 | notes |
|---|---|---|
| Deployed / declared V4 | `92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F` | 115132 bytes, `restart_variant_rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for` |
| Frozen production UEL | `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` | 29722 bytes, `325_c22_restart_investigation/prospective_prep/f42_mixed_uel.for` (re-hashed locally, unchanged) |
| EXP_V1 output | `AB5267E10D46B7BB35705BF78BA1D6149C68EEBB69D465E79B75C52D4D523832` | `A6_IRR_EXP_OBSTACLE_V1/restart_variant_rc03_v4_exp_obstacle_v1/f42_mixed_uel_operative_damage_obstacle_exp_v1.for` |

The deployed identity is **RC03 V4 base experimental, NOT EXP_V1**. Per
`A6_IRR_EXP_OBSTACLE_V1_SOURCE_IDENTITY.json`, `base_experimental_source.sha256` is exactly
`92D1A3EC...`; the EXP_V1 build applies 30 patches (EXP0..EXP34, including
`EXP16-RCPT-PRESENT`) to produce `AB5267E10D...`. The deployed source still contains the
un-patched v2 receipt literals (`/cb_hold_receipt_v2.manifest` at lines 1474, 2268, 2960),
whereas the EXP_V1 output uses `/cb_hold_receipt_v3.manifest` at lines 1713, 2598, 3541.

`experimental_identity.status` in the launch manifest:
`EXPERIMENTAL_CANDIDATE__OFFLINE_TESTED__NOT_QUALIFIED_FOR_EXECUTION`.
`identity_role`: `RC03_V4_EXPERIMENTAL_IDENTITY__SINGLE_IDENTITY_FOR_ALL_FOUR_STAGES__UNCHANGED`.
The frozen production UEL was not substituted and was not modified.

## What remains unresolved

1. Why the Intel runtime aborted despite `IOSTAT=IOS` on the `OPEN(UNIT=94, ...)`. A local
   reproducer (absent file + `STATUS='OLD'` + `IOSTAT`) under the same ifort would settle it;
   none was run remotely, and no further PBS work was done.
2. Whether ABAQUS/Standard's own IO layer (frame `libstandardU`, `openfs.f:196`) intercepts
   and promotes Fortran IO errors before returning to the user `IOSTAT` - the callstack shows
   `for__io_return` directly under `for_open`, with `ircpt_present` as the user frame above,
   which is consistent with the abort originating inside the runtime during the open.
3. Whether `IRCPT_PRESENT` is exercised by any offline test that covers the absent-file case.
   Repository-wide searches for `ircpt_present` / `IRCPT_PRESENT` in the tracked text
   returned no matches outside the `.for` sources themselves (the grep tool does not index
   these `.for` files - verified by a negative control - so findstr was used instead).
4. The stage-1 PBS allowance is exhausted (`remaining_stage1_allowance: 0`); any re-run would
   need a new authorisation and is explicitly out of scope here.
5. AC1-3 and AC1-5 cannot be evaluated without a completed run and a controller stage
   receipt.

## Artefacts preserved (read-only)

Remote `/scratchtemp/pr21vyci/runs/mode1_a6_v4_stage1/`: `c3_c07q_a1_s1_hold_dc.{msg,dat,log,prt,env,com,023,cax,mdl,odb,res,sim,stt}`,
`c3_c07q_a1_s1_hold_dc.00.677367.exception`, `submit_M1_RC03V4_S1_HOLD_DC.log/.pbs`,
`f42_mixed_uel_restart_aware_rc03_v4.for`, `PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp`,
`STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V2.json`, the four `cb_*` contract files,
`job_notifications.sh`, `notify_mode1_submitted.sh`, `preflight_package49_authorization.py`.
Nothing was deleted, moved or rewritten.
