# Method C pinned Newton bounded synthetic qualification

Status: FAILED / INCOMPLETE; not qualified for physical Stage A/B, Stage C, Abaqus or PBS. Goal remains OPEN.

Review HND-METHODC-CASE3-PINNED-NEWTON-SOFTWARE-20261211-001 was supplied by the user, not dispatcher-attested. It authorized six sequential synthetic suite executions, maximum 600 cumulative seconds; it did not authorize PBS or a physical attempt. Historical two unconfirmed invocations are retained as consumed; no counters reset.

Synthetic suite accounting:
- Suite 1: exit 0, 3.961 s; exact command, stdout, stderr, times and test-time source hashes in results/validation/pinned_newton_software_qualification_20261211/suite01.json.
- Suite 2: exit 0, 1.915 s; exact command, stdout, stderr, times and test-time source hashes in results/validation/pinned_newton_software_qualification_20261211/suite02.json.
- Suite 3: exit 0, 2.518 s; exact command, stdout, stderr, times and test-time source hashes in results/validation/pinned_newton_software_qualification_20261211/suite03.json.
- Suite 4: exit 1, 5.606 s; exact command, stdout, stderr, times and test-time source hashes in results/validation/pinned_newton_software_qualification_20261211/suite04.json.
- Suite 5: exit 1, 7.320 s; exact command, stdout, stderr, times and test-time source hashes in results/validation/pinned_newton_software_qualification_20261211/suite05.json.
- Suite 6: exit 1, 6.970 s; exact command, stdout, stderr, times and test-time source hashes in results/validation/pinned_newton_software_qualification_20261211/suite06.json.

Total suite wall time: 28.290 seconds. Six of six invocations consumed; no further suite is authorized by this review.

Results: suite 1: 26 passed; suite 2: 27 passed including real synthetic Q4/T3 assembly; suite 3: five Linux watchdog and review-binding tests passed; suite 4: 48 passed, two failed; suite 5: 77 passed, two failed, four skipped; suite 6: 78 passed, two failed, four platform skips and eight subtests passed. The two failures are existing Abaqus adapter fixture resource-expansion checks: checked-in is_method_c_demo permits 16 CPUs and 32 GB for this fixture. The Python-specific binding was narrowed to the exact proposed resources without changing Abaqus behavior. Existing failures were not hidden or relabelled.

Mathematical checks include lower/upper and near-switch projection cases and actual Q4/T3 history-switch tests. Diagnostic records branch signature hashes, signed selected-product samples, analytical errors and required nonzero block coverage. Direction generation and full physical branch coverage still require independent review; absence of coverage returns inconclusive. The watchdog synthetic tests do not establish all requested failure paths or remote closure.

Production physical Case 3 assemblies, Stage C iterations, coupled solves, Abaqus runs and PBS submissions during this operation: zero. PBS cumulative count 138, maximum 142, four proposed remaining. Physical Stage A/B attempt remains consumed. No PBS ID was created.

Frozen UEL, original residual definitions, H15 history floor and acceptance tolerances were preserved. Sentinel remains active. Runtime checkout, remote preflight byte identity, interpreter/third-party dynamic dependency closure and end-to-end notification delivery remain unverified. No execution-release review or explicit Stage A/B re-authorization has been obtained.

Proposed future command, only after independent matching execution release and full qualification: powershell -NoProfile -ExecutionPolicy Bypass -File scripts/hpc/Invoke-Mode1Execution.ps1 with the final exact reviewed manifest. Adapter mode1-python-coupled-newton-v1; 1 CPU, 16 GB, four-hour scheduler ceiling, single rank, OPENBLAS_NUM_THREADS=1, OMP_NUM_THREADS=1. Numerical limits: 600 s, 200 assemblies, 500 phase iterations, batch 128, zero Stage C and coupled Newton solves.

Source SHA-256 (working candidate; immutable Git commit recorded separately):
- `scripts/validation/coupled_newton_derivative_verification.py`: `cc10f082915b9ae78ec39a15c80b47618827f8235e064d3b93655aebe017a09d`
- `scripts/validation/diagnose_1427568_consistent_coupled_newton.py`: `acbcaf6bae4fdf61c322398953a5b361bffec83031b6976b25e12b902788ad1b`
- `tests/unit/test_1427568_consistent_newton_regression.py`: `c55a1ced1141105e619370fcb6f0e71eaffa192a45b46b9e27e01fb6986edfc7`
- `tests/unit/test_mode1_python_newton_safety.py`: `eef3b43149140fc9f70d30e00dae1fe4c9af1613b1c93f90d524079f59a8f373`
- `scripts/hpc/mode1_execution_gate.py`: `c6a0ec3a58e78dbdf06abefca82dd8222c189cef1875c27608da2abe5ccd71d0`
- `models/pandey_kumar_mode1/313_method_c_case3_python_coupled_newton_hpc/run_coupled_newton.py`: `b8f9c23a8d01b5d57d610427b67c91d86d17c60432d9af87618948518b59796c`

Next operation: independent review of these failures, bounded additional test allowance if justified, complete synthetic failure paths and deterministic branch coverage, authenticate exact deployed remote preflight and dependency closure, then review the final commit/manifest with explicit re-authorization. Do not remove the sentinel under the existing software-only review. Do not submit while any gate remains incomplete.
