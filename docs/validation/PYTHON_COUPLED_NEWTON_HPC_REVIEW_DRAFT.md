# Consolidated independent review — DRAFT (NOT published)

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
