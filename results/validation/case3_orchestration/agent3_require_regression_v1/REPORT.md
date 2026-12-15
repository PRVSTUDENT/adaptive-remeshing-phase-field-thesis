# Agent 3 — ORCH50 `require()` exception-contract regression: minimal correction candidate (NOT DEPLOYED)

Authorization: **HND-C22R-ORCH50-20261215-001**, decision `E_CONTROLLER_REGRESSION = APPROVE_ISOLATED_OFFLINE_CORRECTION_PREPARATION_ONLY`
("Agent 3 may prepare a separately versioned minimal correction for the duplicate `require()` exception-contract
regression, but shall not deploy it or change active B45K execution artifacts").

Execution envelope actually used: **OFFLINE only — 0 PBS submissions, 0 SSH calls, 0 scheduler commands,
0 Abaqus invocations, no bridge/PAD interaction, no commit.** All external boundaries were mocked exactly as the
legacy unit tests do (`subprocess.run` / `subprocess.call` / `run_shell` / `shutil.which`).

---

## 1. Root cause (confirmed)

Deployed ORCH49 v3 controller file `scripts/hpc/preflight_package49_authorization.py`
(commit `8a06d3edb9db9b7a973e87ca8d5bc3839bc0c09d`, SHA-256
`53763DC70FF575758137770CEB63943FC9E06E6235B879044A7E5E6E6988476F`) contains **two** module-level `require` definitions:

| line | definition | raises |
|---|---|---|
| 15 | `def require(condition, message)` | `RuntimeError` |
| 146 | `def require(ok, reason)` | `ValueError` |

The second definition rebinds the module-global name, so **all 136 `require(...)` call sites in `check()` and in
the standalone/pin/PBS verifiers now raise `ValueError`**. Fail-closed behaviour is unchanged (the same condition
still raises, with the same message string); only the exception **type** regressed.

Consequence — the two legacy Package 312 tests fail:

| test (`tests/unit/test_case3_package312_n2_n3_hpc.py`) | assertion | observed with deployed module |
|---|---|---|
| `test_r2_datacheck_bootstrap_and_end_to_end_mocked_gate` | L840 `assertRaisesRegex(RuntimeError, "exclusivity")` | `ValueError: Case 3 single-job scheduler exclusivity violated: active PBS job present` (raised at deployed line 148 via line 414) |
| `test_preflight_detects_missing_runtime_manifest_and_guard` | L1676/1681/1688 `assertRaisesRegex(RuntimeError, ...)` | `ValueError: Missing staged runtime dependency (manifest): M1_MC_C3_N2_RES_R2_AUTHORIZATION.json` (raised at deployed line 148 via line 442) |

Verified by re-running both tests, unmodified, against the deployed module in an isolated child interpreter
(`sandbox/SANDBOX_RESULT.json` → `legacy_tests_deployed_module`): 2 errors, both terminating in
`preflight_package49_authorization.py:148 raise ValueError(reason)`.

## 2. Minimal correction candidate

`candidate/preflight_package49_authorization.py`
SHA-256 **`DD2A732F4AFE449E7851E543D38A4B906AF42BCF27FFE0EB44B7700178BCAA45`** (57 629 bytes, CRLF preserved,
byte-faithful to the deployed file outside the three hunks below).

Unified diff: `DEPLOYED_VS_CANDIDATE.diff`, SHA-256
**`F4CBF704238B5FC39543992ED78D585D592F8CBF41AFDB269FC42E61E23797B0`** (3 hunks, +7 / −5 lines):

1. **comment** on the surviving `require(condition, message)` stating that it is the sole definition and that all
   preflight contract failures raise `RuntimeError` (ValueError reserved for malformed metadata / JSON decoding);
2. **the correction** — delete the shadowing duplicate `def require(ok, reason): … raise ValueError(reason)`;
3. **docstring only** — `case3_standalone_solve_pin` docstring `Raises ValueError` → `Raises RuntimeError`.

Nothing else changes: no check, threshold, condition, ordering, allow-list, pin value, or message string is touched.

## 3. Isolated sandbox evidence

Runner `sandbox/run_regression_sandbox.py`, raw result `sandbox/SANDBOX_RESULT.json`, `all_ok = true`.
Isolation method: the candidate is loaded into a **child interpreter** via `importlib` and installed in
`sys.modules` under `scripts.hpc.preflight_package49_authorization` (redirect). Nothing is copied over `scripts/hpc`,
and the deployed file is only read. Production hashes are captured before and after the run and compared.

| check | result |
|---|---|
| `py_compile` of candidate | PASS |
| candidate import, `def require(` count | 1 (single definition) |
| `candidate.require(False, "probe")` | `RuntimeError: probe` |
| `CASE3_STANDALONE_SOLVE_PINS == gate.CASE3_STANDALONE_SOLVE_PINS` | True (identical dict) |
| contract/verifier constants identical to gate | True |
| legacy tests vs **deployed** module | 2 tests, 2 errors (`ValueError`) — root cause reproduced |
| legacy tests vs **candidate** module | 2 tests, **0 errors, 0 failures, PASS** |
| C07 standalone pin predicate (fixture manifest) | candidate == deployed == gate, key `C07` |
| B45K standalone pin predicate (fixture manifest) | candidate == deployed == gate, key `B45K` |
| generic manifest (no opt-in) | candidate == deployed == gate → `(None, None)`, no raise |
| fail-closed sweep (25 tampered fields + partial opt-in) | 26/26 still raise, **messages byte-identical**, type transitions `ValueError → RuntimeError` ×25 (+ partial opt-in) |
| `verify_standalone_pbs_contract` on C07 (`submit_C3_PROSP_C07_SOLVE.pbs`, indices 55/59) | positive identical; negative (verifier line removed) still raises `RuntimeError` with the identical message |
| `verify_standalone_pbs_contract` on B45K (`submit_C3_B45K_RIKS_SOLVE.pbs`, indices 68/73) | positive identical; negative still raises `RuntimeError` with the identical message |
| production bytes unchanged (before == after) | True |

The positive preflight path (`pre.check(payload)` returning `passed=True` on the fully staged `M1_MC_C3_N2_RES_R2`
package) is exercised inside `test_preflight_detects_missing_runtime_manifest_and_guard` step 1 and passes with the
candidate. Compile-probe artefacts (`_pyc_probe/`, `__pycache__/`) were deleted after the run; the recorded
`py_compile` verdict remains truthful.

## 4. Does anything depend on the `ValueError` from the second `require()`?

**No.** Repo-wide grep for `except ValueError` / `assertRaises(ValueError)` / `assertRaisesRegex(ValueError` was
intersected with every file that references `scripts/hpc/preflight_package49_authorization.py` (list in
`REPORT.json → dependency_check_value_error.files_reviewed`). No file catches or asserts `ValueError` coming from
preflight `require()`. All preflight consumers either catch broad `Exception`, let the standalone `__main__` wrapper
(catches `Exception`) print `{"passed": false, "reason": ...}`, or invoke preflight via subprocess and parse that JSON.

The v3 qualification harness (`agent3_b45k_standalone_solve_v3/tests/test_b45k_standalone_solve_v3.py`) probes the pin
predicates inside `except Exception` (lines 960, 965) and the tamper sweep inside `except Exception as exc` (line 1054),
so the type change is transparent to it; its only `ValueError` handlers (lines 535, 540) are `int()` parses.

Note: `scripts/hpc/mode1_execution_gate.py` has its own `require(ok, reason)` raising `ValueError` (line 167-169) —
**untouched** by this correction. `ValueError` inside preflight remains for malformed execution metadata / JSON decode.

## 5. Deployment prerequisites (all OUT OF SCOPE here — nothing deployed)

- Deployment requires a **new independent review/approval**; this directory is a proposal only.
- Deployment set would be a single file: `scripts/hpc/preflight_package49_authorization.py`
  `53763DC7…` → `DD2A732F…`. `mode1_execution_gate.py` (`A859659A…`) and `Submit-Mode1Batch.ps1` (`73982C55…`) are unchanged.
- The login-node standalone upload (base64/gzip transport used by ORCH49) would have to be redone; the remote copy is not touched here.
- Scheduling: prefer deployment outside an active B45K execution window (remote B45K SOLVE `1428866.mmaster02`).
- Reviewer note: `agent3_b45k_standalone_solve_v3/deployable/DEPLOYABLE_FILES.json` records the **pre-ORCH49** production
  baseline (`ADC8F2B2…` for preflight), so the v3 static `q45_13` hash assertion reports a `production_sha` mismatch against
  the current post-ORCH49 tree regardless of this correction.
- Post-deployment: re-run `tests/unit/test_case3_package312_n2_n3_hpc.py` (expect the 2 legacy tests green) and the v3 static qualification harness.

## 6. Risks

| risk | likelihood | mitigation |
|---|---|---|
| Undiscovered consumer catching `ValueError` from preflight `require()` | low | Repo-wide grep found none; `__main__` wrapper catches `Exception`; fail-closed unchanged, messages byte-identical |
| v3 code expected `ValueError` for standalone paths | low | Gate `require()` still raises `ValueError`; v3 harness catches broad `Exception`; message strings identical |
| A future agent appends a third `require()` | medium | Hunk-1 comment records the single-definition invariant; sandbox asserts `def require(` count == 1 |
| Deploying during active B45K execution confuses controller identity audit | medium | Deployment explicitly out of scope; requires new approval; schedule outside active B45K window |

## 7. Production byte-unchanged confirmation

| file | SHA-256 (before and after) |
|---|---|
| `scripts/hpc/preflight_package49_authorization.py` | `53763DC70FF575758137770CEB63943FC9E06E6235B879044A7E5E6E6988476F` (unchanged, = ORCH49 deployed) |
| `scripts/hpc/mode1_execution_gate.py` | `A859659AA37671B79C69D5EB6A185BABA8D02424BE56F4C455290A72CC2530E8` (unchanged) |
| `scripts/hpc/Submit-Mode1Batch.ps1` | `73982C55697B8F5D1C04B540A2B4AAB6F958578FC8AFDDACBBBA64D391BD5063` (unchanged) |
| `scripts/hpc/case3_standalone_solve_binding.py` | `D0F757A85F1666C2CD9EF0FE7CFF3EEDD5F5D722288440FEC2CF561B6A8C77D0` (unchanged) |

`git status --porcelain` for those four paths is empty; `git diff HEAD` for them is empty. The only new path is the
untracked directory `results/validation/case3_orchestration/agent3_require_regression_v1/`. Nothing was committed.
