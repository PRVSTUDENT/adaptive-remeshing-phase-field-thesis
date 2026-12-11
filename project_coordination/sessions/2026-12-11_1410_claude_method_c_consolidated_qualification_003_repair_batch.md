# Session report — Claude Code: consolidated qualification repair batch (review 003)

- Date (UTC): 2026-12-11 ~14:10
- Agent: `claude` (sole registered implementation owner)
- Task: `METHOD-C-CASE3-CONSOLIDATED-QUALIFICATION-20261211-003`
- Goal: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (master goal status: OPEN)
- Review: `HND-METHODC-CASE3-ALLOWANCE-RECONCILIATION-20261211-003`
  (decision=APPROVE, scope=CONSOLIDATED_BRANCH_VERIFICATION_SOFTWARE_QUALIFICATION_AND_ISOLATED_PINNED_RUNTIME_PREPARATION_ONLY, master OPEN)
- HEAD / starting commit: `421e95c02` (branch `agy/gap-f1640-10-r1-implementation`)

## Scope of this session

One consolidated implementation repair batch for R01-R03, the necessary R05
authorization-binding provenance gap, and R06 durable qualification accounting.
Strictly local/offline: no test suite executed (all six suite allowances reserved
for the final committed source after Codex handoff), no physical Case 3 data, no
solver / Abaqus / PBS, no SSH, no restaging or modification of the eight staged
immutable inputs. Sentinel, frozen physics and unrelated dirty paths untouched.

## R01/R02 — free-DOF branch-compatible directions + genuine negative controls

- Added pure helpers to `scripts/validation/coupled_newton_derivative_verification.py`:
  `is_uninformative_direction`, `first_order_compatible`, `fail_closed_fd_pass`.
- Added physics-aware helpers to `scripts/validation/generate_1427139_forensics_and_figure.py`
  (same classification conventions as `_assemble_monolithic`):
  `branch_and_direction_state`, `history_volumetric_signature`,
  `build_free_mech_directions`, `_first_order_ok`.
- `build_free_mech_directions` constructs deterministic candidates in the actual free
  mechanical DOF space (zero perturbation on prescribed DOFs, prescribed base values
  preserved), accepts a candidate only when informative, first-order compatible
  (`Dpsi_plus <= 0` at exact history equality, `Dtr_plus <= 0` at exact volumetric
  switches) AND actually signature-preserving at a small positive step. Genuine
  incompatible controls are directions verified to actually cross the selected branch
  (signature differs), never a mere reversal of the mandatory direction.
- `diagnose_1427568_consistent_coupled_newton.py` now uses the verified construction
  (`u_free_branch_compatible` mandatory + `u_switch_crossing_negative_control`
  negative control) instead of `unit(-uf0)` / `unit(uf0)`. The aggregate
  `directional_fd_pass` is fail-closed via `cdv.fail_closed_fd_pass`: it requires a
  branch-compatible free direction, complete block coverage, and no
  `negative_controls_authenticated`. A missing free direction yields
  `JACOBIAN_VERIFICATION_INCONCLUSIVE` (no threshold weakening). Immutable H15
  (`hq0`/`ht0`) remains the differentiation floor throughout.

## R03 — actual-assembler Q4/T3 regressions (restricted free map + nonzero prescribed BCs)

Added to `tests/unit/test_1427568_consistent_newton_regression.py`:
- `TestFirstOrderAndUninformative`, `TestFailClosedAggregate` (pure helpers).
- `TestFreeDOFBranchDirectionConstruction`: T3 restricted-free-map exact-history
  switch; Q4 strict active/inactive with nonzero prescribed displacement; T3 exact
  volumetric switch with a compatible one-sided direction and a verified crossing
  negative control; a counterexample where naive `-u_free` is informative but NOT
  branch-compatible at the volumetric switch; uninformative (`-u_free == 0`)
  candidate rejection with gradient fallback.
- `TestProjectionSwitchRestrictedFreeMap`: exact lower/upper projection switches and
  fixed damage through the actual assembler with a restricted mechanical free map.

## R05 — authorization-binding provenance gap

- `scripts/hpc/mode1_execution_gate.py::require_python_review` now requires
  dispatcher-verified provenance before the Stage A/B binding: `state.status ==
  'REVIEWED'`, `decision.reviewer == 'ChatGPT-independent-review'`, a well-formed
  `HND-…` correlation id, and (when declared) a manifest `review_correlation_id`
  match. This closes the "reviewer label / transport success / unverified decision
  dict" gap without weakening the existing dispatcher or manufacturing attestation.
- `tests/unit/test_mode1_python_newton_safety.py::TestReviewBinding` fixtures updated
  for the new provenance fields and extended with negative tests (wrong reviewer,
  wrong/mismatched correlation, non-REVIEWED status).
- `tests/unit/test_mode1_execution_gate.py::PythonAdapterManifestTests` adds isolated
  synthetic fixtures for the standalone-Python manifest negatives: placeholder
  sentinel, immutable-input hash mismatch, absent pinned checkout commit, missing
  runtime dependency.

## R06 — durable qualification accounting runner

New file
`models/pandey_kumar_mode1/313_method_c_case3_python_coupled_newton_hpc/qualification_runner.py`:
reserves each invocation and durably records it BEFORE launch, captures monotonic
elapsed time, unmasked child exit code, timeout/interrupt/launch-failure
classification, complete stdout/stderr artifact paths + SHA-256, git commit,
interpreter + dependency versions, pytest summary, and remaining allowance; enforces
6 suites / 600 s cumulative / 180 s per suite / 5400 s operation and fails closed on
any unreconciled prior invocation.

## Verification status

- Read-only syntax/logic review of all eight edited Python files was performed by
  inspection. A `python` AST-parse syntax check was attempted but **blocked by the
  harness permission** ("This Bash command contains multiple operations…"). It was
  not bypassed. Codex must run the bounded suites (which include the edited tests)
  before any conclusion.
- Zero test suites executed, zero solver/Abaqus/PBS, cumulative PBS unchanged at 138.
- The eight staged immutable inputs were not read, restaged or modified.

## Handoff

- Active lease left intact (`ACTIVE_SESSION.json` still `active=true`, owner claude).
- Accounting ledger updated (`2026-12-11_qualification_003_accounting.json`:
  `repair_batches_consumed=1`, `suite_invocations=[]`).
- Next exclusive owner (Codex) inspects and selectively commits the final source and
  runs the bounded suites under the six-suite allowance.
