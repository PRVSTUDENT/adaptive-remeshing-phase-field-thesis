# Standalone Python coupled-Newton HPC package (adapter `mode1-python-coupled-newton-v1`)

Preparation-stage package for the standalone Python coupled-Newton HPC experiment.
**Not yet submitted.** Frozen and qualified only after Aider's branch-aware
derivative-verification repair completes and the package is re-authorized by a
matching independent review.

## Files

| file | role |
|------|------|
| `submit_python_coupled_newton.pbs` | PBS script (1 CPU, 16 GB, 4 h ceiling, single-rank, OPENBLAS/OMP=1, guarded dual-channel notify) |
| `run_coupled_newton.py` | thin remote entrypoint (stub — replaced at freeze by Aider's solver closure) |
| `job_notifications.sh` | canonical dual-channel notification helper (copied from `scripts/hpc/notifications/`) |
| `METHOD_C_PYTHON_COUPLED_NEWTON_AUTHORIZATION.json` | candidate manifest (adapter contract; hashes real for the three files above) |

## Adapter contract (enforced by `scripts/hpc/mode1_execution_gate.py` + `preflight_package49_authorization.py`)

* `adapter = mode1-python-coupled-newton-v1`, `scientific_scope = MODE1`, `technical_stage = PYTHON_COUPLED_NEWTON`.
* Requires `hypothesis`, a staged `.py` `python_entrypoint`, a non-empty `python_package` source-hash map,
  `job_notifications.sh`, and each job `input == entrypoint` with `dependency_files ⊆ python_package`.
* Optional structured transitive tree via `runtime_source_hashes` + `runtime_root` (verified on scratch).
* Resource gate: `cpus == 1`, `1 ≤ memory_gb ≤ 16`, `1 ≤ walltime_hours ≤ 8`, `execution == single-rank serial`,
  `queue == entry_imfdfkmq` (unchanged generic bounds — no relaxation).
* Datacheck replaced by a Python environment check (`PYTHON_ENV_PASS`): NumPy/SciPy/Matplotlib must import
  on the login node under `module load python/gcc/11.4.0/3.11.7` (probe: 2.4.4 / 1.17.1 / 3.10.9).
* **Abaqus adapters are untouched**: the frozen-UEL / datacheck paths are unchanged; the Python branch is
  additive and does not disable any existing requirement.

## Blocking finding (dynamic orchestrator lineage)

Import-resolution verification on the staged tree shows the solver is **not a bounded Python
package**: `state_transfer_and_deck.py` loads at import time, via `importlib.util.spec_from_file_location`,
a chain of production orchestrators (`307_…/stage_n_preflight_and_transfer.py`,
`307_…/stage_n3_orchestrator_hardened.py`, `297_…/case3_stage_c_orchestrator_patched_r2.py`), which in
turn pull `306_…/stage_m3_orchestrator_fixed.py`, `305_…/stage_l_full_scale.py`, and their donor states
and meshes — i.e. the full Method-C stage lineage (L→M→N→C→N2/N3). A self-contained staged tarball
cannot faithfully reproduce this without staging a large, unbounded portion of the repo tree.

`runtime_source_hashes` therefore covers only the **statically + directly-dynamically reachable**
22-module closure. The full dependency is repo-resident.

**Recommendation (for review):** execute the solver from the pinned git checkout at
`/home/pr21vyci/projects/adaptive-remeshing` (commit SHA + immutable-input hashes verified), as the
existing Python post-processing jobs do, rather than a staged self-contained tarball. This is a
scoping decision the independent review must confirm.

## Self-containment / directory layout on scratch

```
/scratch9/pr21vyci/runs/mode1_python_coupled_newton/
├── run_coupled_newton.py        # flat entrypoint (input)
├── job_notifications.sh
├── submit_python_coupled_newton.pbs
├── runtime/                     # transitive solver tree (frozen after Aider)
│   ├── scripts/validation/…     #   covered by runtime_source_hashes
│   └── <top-level modules>.py   #   state_transfer_and_deck, hpc_controller, …
└── <immutable inputs>           # donor .npz, production .inp, frozen UEL .for, evidence JSONs
```

The PBS sets `PYTHONPATH=${RUN_DIR}/runtime` and runs `python3 ${RUN_DIR}/run_coupled_newton.py`.
Immutable inputs are read from `${RUN_DIR}` by basename.

## Freeze procedure (after Aider completes)

1. Freeze Aider's final diagnostic/assembler closure; copy the transitive solver tree into `runtime/`.
2. Stage immutable inputs (donor `.npz`, production `.inp`, frozen UEL `.for`, evidence JSONs) flat in the run dir.
3. Recompute `files`, `python_package`, and `runtime_source_hashes` in the manifest.
4. Re-run `scripts/hpc/test_mode1_python_adapter_synthetic.py` (offline) to re-confirm the gate.
5. Dispatch exactly one guarded independent review; only a matching `decision=APPROVE` authorizes submission.
6. Submit through `scripts/hpc/Invoke-Mode1Execution.ps1 -ManifestPath …` (no free-form `qsub`).

The 4 h walltime is a **scheduler ceiling, not authorization to lift the solver's iteration/assembly/
backtracking caps** (currently ≤100 Newton iterations, ≤200 coupled linear solves, ≤1000 backtracks,
≤2000 assembly calls, ≤500 phase-preflight iterations, release batch 128 — see the frozen diagnostic's `LIM`).
