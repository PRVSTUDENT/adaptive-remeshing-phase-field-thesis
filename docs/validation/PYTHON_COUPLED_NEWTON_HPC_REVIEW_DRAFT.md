# Consolidated independent review — DRAFT (NOT published)

Status: **DRAFT / NOT SENT**. To be finalized and dispatched through the guarded bridge
publisher only after Aider's branch-aware derivative-verification repair completes and the
Python package is frozen with real hashes. No numerical execution is authorized by this draft.

## Scope of review

1. **Adapter `mode1-python-coupled-newton-v1`** — additive branch in `scripts/hpc/mode1_execution_gate.py`
   and `scripts/hpc/preflight_package49_authorization.py`. Existing Abaqus adapters are byte-for-byte
   preserved in behaviour (frozen-UEL and `.dat` datacheck requirements intact — proven by a negative
   regression test). The Python branch adds, without disabling:
   - `hypothesis`, staged `.py` `python_entrypoint`, `python_package` source-hash map, `dependency_files ⊆ python_package`;
   - optional structured `runtime_source_hashes` + `runtime_root` tree verification;
   - Python environment gate (`PYTHON_ENV_PASS`: NumPy/SciPy/Matplotlib import under `python/gcc/11.4.0/3.11.7`);
   - unchanged generic resource bounds (1 CPU, ≤16 GB, ≤8 h, single-rank serial, `entry_imfdfkmq`).

2. **PBS template + candidate manifest** (`models/pandey_kumar_mode1/313_method_c_case3_python_coupled_newton_hpc/`):
   1 CPU / 16 GB / 4 h walltime ceiling, single-rank, `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`,
   guarded dual-channel notification. 4 h is a scheduler ceiling, not an authorization to lift the solver caps.

3. **Numerical execution qualification** — the coupled-Newton experiment must preserve the frozen iteration caps
   (≤100 Newton iterations, ≤200 coupled linear solves, ≤1000 backtracks, ≤2000 residual/Jacobian assembly calls,
   ≤500 phase-preflight iterations, release batch 128), the immutable inputs (donor `.npz`, production `.inp`,
   frozen UEL `.for`), and the diagnostic-array ≠ physical-restart boundary.

## Evidence

- HPC Python probe: NumPy 2.4.4, SciPy 1.17.1, Matplotlib 3.10.9 (module `python/gcc/11.4.0/3.11.7`).
- Synthetic adapter test `scripts/hpc/test_mode1_python_adapter_synthetic.py`: positive / negatives /
  abaqus-regression all PASS (offline, no submission).

## Residual blockers before any submission

1. Aider's derivative-verification repair must complete; the solver/assembler must be re-frozen with new hashes.
2. The consumed Stage A/B attempt requires re-authorization (matching independent review `decision=APPROVE`).
3. Candidate manifest must be finalized with real `files` / `immutable_inputs` / `runtime_source_hashes` after staging.
4. `qualified_pbs_submissions` currently 0; no submission until the matching review + technical gates pass.
5. **Execution-model decision (new)**: the solver loads a dynamic orchestrator lineage
   (307/297/306/305 Method-C stage orchestrators + donor states + meshes) at import time via
   `importlib.util.spec_from_file_location`. A self-contained staged tarball cannot bound this
   dependency; the review must choose between (a) staging the full lineage (unbounded scope) or
   (b) executing from the pinned git checkout at `/home/pr21vyci/projects/adaptive-remeshing` with
   commit + immutable-input hash verification (matches existing Python post-processing practice).

## Review decisions required

- APPROVE the additive adapter as technically safe and non-regressive to Abaqus paths.
- APPROVE (or bound) the specific numerical experiment once the frozen package + hashes are supplied.
- Explicit walltime/iteration-bound statement: the 4 h ceiling does NOT relax the solver's iteration caps.
