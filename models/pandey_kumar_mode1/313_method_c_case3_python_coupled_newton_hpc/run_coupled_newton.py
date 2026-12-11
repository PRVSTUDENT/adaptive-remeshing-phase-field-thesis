"""Standalone Python coupled-Newton HPC entrypoint (adapter mode1-python-coupled-newton-v1).

This is the thin remote entrypoint. It is intentionally a STUB at preparation time:
Aider owns the diagnostic/assembler, and the final self-contained package (the
transitive closure of the coupled-Newton solver, staged under ${RUN_DIR}/runtime and
covered by the manifest's ``runtime_source_hashes``) is frozen only after Aider's
branch-aware derivative-verification repair completes and is re-authorized.

Contract the frozen entrypoint must honour (enforced by the guarded adapter):
  * run single-rank, with OPENBLAS_NUM_THREADS=1 and OMP_NUM_THREADS=1 (set by the PBS);
  * read immutable inputs (donor .npz, production .inp, frozen UEL .for, evidence JSONs)
    from ${RUN_DIR} by their staged basenames;
  * import the solver tree from ${RUN_DIR}/runtime via PYTHONPATH;
  * respect the pre-declared numerical iteration/assembly/backtracking limits and the
    4 h walltime ceiling (the ceiling is NOT authorization to lift the iteration caps);
  * exit non-zero on any gate failure so the terminal trap reports FAILED.

The SHA-256 of this file is one of the immutable-input hashes bound in the manifest.
"""
import os
import sys

# The guarded adapter rejects any entrypoint that still carries this sentinel: it marks a
# preparation-time stub, not the frozen solver entrypoint. Removed only at freeze.
PLACEHOLDER_ENTRYPOINT_SENTINEL = True


def main() -> int:
    run_dir = os.environ.get('RUN_DIR') or os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(run_dir, 'runtime'))
    # Placeholder: the frozen solver entrypoint is injected here after Aider completes.
    raise SystemExit(2)


if __name__ == '__main__':
    raise SystemExit(main())
