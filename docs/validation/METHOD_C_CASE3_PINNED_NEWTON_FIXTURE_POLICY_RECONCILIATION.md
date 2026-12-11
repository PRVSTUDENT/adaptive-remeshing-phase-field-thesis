# Method C — Legacy Fixture-Policy Reconciliation (Review Gap G01)

Review: `HND-METHODC-CASE3-PINNED-NEWTON-QUALIFICATION-20261211-002`
Decision: `APPROVE` — scope `TARGETED_FINAL_SOFTWARE_QUALIFICATION_AND_PINNED_RUNTIME_PREPARATION_ONLY`
Gap: `G01` — `TARGETED_FIXTURE_CORRECTION`

## What was failing and why

Two resource tests in `tests/unit/test_mode1_execution_gate.py` were failing
(`test_memory_expansion_denied`, `test_mpi_resource_expansion_denied`). The
fixture batch `METHOD_C_STAGE_C1_1_AUTHORIZATION.json` carries
`batch_name = "MODE1_METHOD_C_STAGE_C1_1"`, so the execution gate routes it to
the **Method C demo policy** in `scripts/hpc/mode1_execution_gate.py`
(`is_method_c_demo` branch):

- CPUs allowed: `{1, 8, 16}`
- memory allowed: `1 .. 48` GB
- walltime allowed: `1 .. 72` h

The two legacy tests asserted rejection at `cpus = 16` and `memory_gb = 32`,
which are **inside** the demo policy, so `prepare()` correctly raised no
`ValueError` and the tests failed.

## Root-cause classification

The independent review established, by comparison with the pre-adapter commit
`f6b08fffb8954f17ac28cc75cdb095ba76432bd0`, that this is a **pre-existing
inconsistency between the legacy Method C fixture and its historical resource
policy**, not a regression introduced by the Python coupled-Newton adapter.
The production resource gate itself is correct and was **not** modified.

## What was changed (fixture reconciliation, not regression suppression)

In `tests/unit/test_mode1_execution_gate.py`:

1. `test_mpi_resource_expansion_denied` — negative fixture corrected from
   `cpus = 16` (inside demo) to `cpus = 17` (first value exceeding the demo
   16-CPU SMP ceiling).
2. `test_memory_expansion_denied` — negative fixture corrected from
   `memory_gb = 32` (inside demo) to `memory_gb = 49` (first value exceeding
   the demo 48 GB ceiling).
3. `test_demo_resource_maximum_allowed` (new) — positive legacy-demo coverage:
   `16` CPUs / `48` GB / `72` h / `16-cpu shared-memory SMP` is accepted.
4. `test_nondemo_cpu_expansion_denied`, `test_nondemo_memory_expansion_denied`,
   `test_nondemo_serial_limits_allowed` (new) — generic non-demo
   (`MODE1_BASELINE_SERIAL`) one-CPU / 16 GB policy: `cpus = 2` and
   `memory_gb = 17` are rejected; `cpus = 1` / `memory_gb = 16` is accepted.

In `tests/unit/test_mode1_python_newton_safety.py`:

5. Python-adapter exact-allocation rejection extended from `cpus` only to the
   full reviewed allocation — `cpus = 8`, `memory_gb = 32`, `walltime_hours = 8`,
   and `execution = 'shared-memory SMP'` are each rejected against the exact
   reviewed allocation `{1 CPU, 16 GB, 4 h, single-rank serial}`.

No change was made to the production resource gate in
`scripts/hpc/mode1_execution_gate.py`.

## Result

- `tests/unit/test_mode1_execution_gate.py`: **31/31 pass** (was 2 failures).
- `tests/unit/test_mode1_python_newton_safety.py`: 2 passed, 10 subtests passed
  (4 Linux-only watchdog tests skipped on Windows as expected).

## Original failure evidence (preserved)

- Before: `test_memory_expansion_denied` — `AssertionError: ValueError not raised`
  at `tests/unit/test_mode1_execution_gate.py:61` (`memory_gb=32`).
- Before: `test_mpi_resource_expansion_denied` — same class of failure
  (`cpus=16`), confirmed by the review's two-failure record.
