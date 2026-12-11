# Consolidated independent review — DRAFT (NOT published)

## 11 December Codex checkpoint — unqualified candidate

The source below is **uncommitted and not qualified**. The previously consumed
Stage A/B attempt has not been re-authorized. This checkpoint supersedes any
older readiness implication in this draft; it is not an execution manifest.

- Projection helper now returns signed directional values, with exact lower
  switch `max(0, dd + dl) - dd` and upper switch `min(0, dd + dl) - dd`.
  The diagnostic continues to compare the finite difference against the actual
  assembled Jacobian as well as the projection directional value. The missing
  `h_study` assignment has been supplied. H15 and Stage C code remain present.
- One observed targeted pytest run returned **17 passed, 1 failed in 0.74 s**:
  the test classified `z == upper` as an upper-bound point rather than a switch.
  Its input was changed to `z > upper`, but the corrected suite has **not**
  been rerun. An earlier pytest invocation in this session emitted no output;
  its completion and test consumption are unverified. The prior 9-test run is
  recorded in `METHOD_C_CASE3_1427568_SOFTWARE_PREFLIGHT_DISPOSITION.md`.
  Subsequent session transcripts show both runs in the separate two-run review
  allowance were used (9 passed at 21:27:34 UTC and 11 passed at 21:27:58 UTC,
  10 December). Codex performed today's two invocations without a confirmed
  remaining allowance: this is an accounting error, not authorization for any
  further test or numerical run. Request independent reconciliation and a
  bounded new software-test allowance before running the corrected suite.
- Python syntax parsing and `git diff --check` passed; these do not establish
  numerical correctness. A new small-Q4 actual-assembler test and near-history
  switch test are written but unexecuted.
- All eight named immutable inputs match the existing local candidate manifest;
  original INP `49AF2689…`, UEL `244B5A2C…`, donor `23BF5B62…`. This does not
  establish remote staging or the complete dynamic dependency closure.
- The parent launcher is a candidate with a separate child-process watchdog,
  per-job attempt directory, before/after hashes and terminal record. Its
  sentinel remains active; watchdog, failure paths and pinned-checkout adapter
  integration are **not verified**. A candidate adapter change checks the
  detached checkout and commit while retaining the existing staged-runtime
  branch; regression tests and third-party Python dependency authentication
  remain outstanding. The proposed scratch package directory is absent on HPC.
- Guarded read-only SSH reached the cluster; the existing project checkout was
  at `b2bc66a003285bc51daab14e0e19dbf6a397f316`, not the intended source commit.
  A guarded fetch of the candidate timed out at 60 seconds; subsequent read-only
  `git cat-file -t` reported that candidate object absent. Do not blindly retry
  an ambiguous fetch. No detached checkout was created. No PBS job was submitted.
- **Review binding unresolved:** `mode1_execution_gate.prepare()` checks the
  Python environment and dependency hashes, while `dependency_error()` returns
  immediately for a job with no predecessor. The candidate Python job has no
  predecessor, so these checks alone do not authenticate the independent
  Stage A/B re-authorization. The sentinel remains in place. Before any
  submission, explicitly bind the final experiment and once-only scope to a
  verified, matching review through the existing review dispatcher or a
  separately reviewed fail-closed equivalent. A transport `OK` or a reviewer
  label is insufficient.
- **Preflight deployment unresolved:** the controller uploads the local
  preflight script to a job directory only for `/scratchtemp/...`; the current
  candidate points at `/scratch9/...` and would use the pre-existing remote
  script. Do not infer the remote script is the reviewed revision. Reconcile
  the exact deployment and hash before technical preflight.
- The requested DeepSeek read-only analysis returned `ECONNREFUSED`; no findings
  were obtained. Two PAD.RobotV3 processes exist under the same bridge designer;
  whether both consume the bridge is unresolved. The computer-use node_repl
  helper is unavailable, so no publication or duplicate dispatch was attempted.

Candidate working-tree SHA-256 values, not yet commit-pinned:

| Artifact | SHA-256 |
|---|---|
| `scripts/validation/coupled_newton_derivative_verification.py` | `326C05C38CD59A580A228352CA43FA3BF621745970415D7073D6909BC4D5983C` |
| `scripts/validation/diagnose_1427568_consistent_coupled_newton.py` | `CFAB958F0BE2200680A7FFBB7D7BFC63376815AB6E669CA9C1E5C74235DD48DC` |
| `tests/unit/test_1427568_consistent_newton_regression.py` | `4DF665C3BDE12965FC94E39D7D477A78182C3F3A51A5489A4752B2DFE266AD7F` |
| `models/pandey_kumar_mode1/313_method_c_case3_python_coupled_newton_hpc/run_coupled_newton.py` | `56D0822FB8247F6851AE0C42351BA352D3C8664E9AF4F5B3CF4C6C1F7540A792` |
| `models/pandey_kumar_mode1/313_method_c_case3_python_coupled_newton_hpc/submit_python_coupled_newton.pbs` | `859A51C19C6F0B442A5C4EFC864292B81A55167F1103E46CB76E7F5220C1FC07` |
| `scripts/hpc/mode1_execution_gate.py` | `21E3DC34174F6E22F5808D85CFC44375A8ECE4835AAC1A37D9AAC68183851728` |
| `scripts/hpc/preflight_package49_authorization.py` | `FE4FFDC25685862FD65B11AFCD2C737C7D1F7544171BEF830DFCA7FF279265CF` |

Proposed allocation remains one CPU, 16 GB, four hours, single rank, with
OpenBLAS/OMP threads each set to one. The proposed Stage A/B limits are 600 s,
200 assemblies, 500 phase-preflight iterations, batch 128, zero Stage C
iterations and zero coupled Newton solves. The exact final controller command,
reviewed manifest, runtime commit and watchdog evidence are **MISSING**.
Independent review must explicitly re-authorize the consumed Stage A/B attempt
after the corrected callable tests and execution package pass their gates.

Status: **DRAFT / NOT SENT**. Finalized and dispatched through the guarded bridge publisher
only after Aider's branch-aware derivative-verification repair is committed (final SHA) and the
consumed Stage A/B attempt is explicitly re-authorized. No numerical execution is authorized here.

## Selected execution model: pinned Git checkout (not a staged tarball)

The coupled-Newton solver is **not a bounded Python package**. `state_transfer_and_deck.py` loads,
at import time via `importlib.util.spec_from_file_location`, a dynamic orchestrator lineage
(307/297/306/305 Method-C stage orchestrators + donor states + meshes). A self-contained staged
tarball cannot bound this dependency.

**Decision (pending review confirmation):** execute from the HPC git checkout at
`/home/pr21vyci/projects/adaptive-remeshing`, pinned to an exact immutable commit SHA (preferably an
isolated detached worktree), with every dynamic dependency and non-Git input authenticated by SHA-256.
This matches the existing Python post-processing practice. No further effort is spent on a tarball.

## Scope of review

1. **Adapter `mode1-python-coupled-newton-v1`** — additive branch in `scripts/hpc/mode1_execution_gate.py`
   and `scripts/hpc/preflight_package49_authorization.py`. Existing Abaqus adapters are preserved in
   behaviour (frozen-UEL and `.dat` datacheck requirements intact — proven by a negative regression
   test). The Python branch adds, without disabling:
   - `hypothesis`, staged `.py` `python_entrypoint` (placeholder sentinel rejected);
   - `immutable_inputs` and `runtime_source_hashes` maps verified against canonical SHA-256;
   - Python environment gate (`PYTHON_ENV_PASS`: NumPy/SciPy/Matplotlib under `python/gcc/11.4.0/3.11.7`);
   - unchanged generic resource bounds (1 CPU, ≤16 GB, ≤8 h, single-rank serial, `entry_imfdfkmq`).

2. **PBS template + candidate manifest** (`models/pandey_kumar_mode1/313_method_c_case3_python_coupled_newton_hpc/`):
   1 CPU / 16 GB / 4 h walltime ceiling, single-rank, `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`,
   guarded dual-channel notification. 4 h is a scheduler ceiling, not an authorization to lift the solver caps.

3. **Numerical execution qualification** — the coupled-Newton experiment must preserve the frozen iteration caps
   (≤100 Newton iterations, ≤200 coupled linear solves, ≤1000 backtracks, ≤2000 residual/Jacobian assembly calls,
   ≤500 phase-preflight iterations, release batch 128), the immutable inputs (donor `.npz`, production `.inp`,
   frozen UEL `.for`), `RUN_STAGE_AB_ONLY`, and the diagnostic-array ≠ physical-restart boundary.

## Evidence

- HPC Python probe: NumPy 2.4.4, SciPy 1.17.1, Matplotlib 3.10.9 (module `python/gcc/11.4.0/3.11.7`).
- Synthetic adapter test `scripts/hpc/test_mode1_python_adapter_synthetic.py`: positive / placeholder /
  missing+modified immutable input / missing+incorrect runtime hash / missing hypothesis / Abaqus regression
  — all PASS (offline, no submission).
- Immutable inputs SHA-256 verified against registered values: donor npz `23BF…`, INP `49AF…`,
  frozen UEL `244B…`, review response `A7BE…`.
- Aider pending corrections (uncommitted, working tree): `diagnose_1427568_consistent_coupled_newton.py`
  (+105 lines) and `test_1427568_consistent_newton_regression.py` (+142 lines). Diff verified to leave the
  frozen UEL hash, production-deck hash, H15 floor (`hq0`/`ht0`), walltime/iteration/backtracking limits,
  tolerances, and `RUN_STAGE_AB_ONLY` unchanged.

## Residual blockers before any submission

1. Aider's derivative-verification repair is **uncommitted** (working tree, mtime 06:50 CET); it must be
   committed (final SHA) before any pin/review.
2. The consumed Stage A/B attempt requires explicit re-authorization (matching independent review `decision=APPROVE`).
3. Pin the exact commit on HPC (detached worktree) and authenticate dynamic dependencies + non-Git inputs.
4. `qualified_pbs_submissions` currently 0; no submission until the matching review + technical gates pass.

## Review decisions required

- APPROVE the additive adapter as technically safe and non-regressive to Abaqus paths.
- APPROVE (or bound) the specific numerical experiment once the frozen commit + hashes are supplied.
- Explicit walltime/iteration-bound statement: the 4 h ceiling does NOT relax the solver's iteration caps.
- Explicit re-authorization of the consumed Stage A/B attempt.
