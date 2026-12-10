# Method C Case 3 job 1427568 — consistent coupled Newton: software-preflight disposition

- Prior review: `HND-METHODC-CASE3-1427568-CONSISTENT-COUPLED-NEWTON-RERUN-20261210-001` (decision=REJECT)
- Correction-batch commit: `d951dc844bd7e80083f5b32b8797825c5bfe1142`
- Corrected script SHA-256: `4961BE30E5E9D40D02E01BF2FD9419215F9F5BAE80409ECB8D617B5B3FDB1997`
- Preserved EXCEPTION evidence SHA-256: `AC19C405385F296750D820624B508A6D1CD8DDE515AB125DA7B02AF4A25182F0`
- Execution limits consumed: 1 correction batch, 1 test-suite run (9 tests, 0.004 s), 0 full Case 3 executions, 0 PBS (cum 138).

## Finding-by-finding disposition

| ID | Reviewer finding (abridged) | Correction applied | Test | Status |
|----|------------------------------|--------------------|------|--------|
| R01 | `F, Jcur = assemble_c(...)` unpacks 5 returns into 2 | `F, Jcur, _, _, _ = assemble_c(...)` | `test_five_value_unpack` / `test_two_value_unpack_raises` | FIXED |
| R02 | accepted successor pre-registered into `seen_states` → false recurrence | register current state at processing start (`seen_states.add(sig)`); removed both successor pre-registrations | `test_three_distinct_accepted_iterations_proceed`, `test_genuine_cycle_detected`, `test_no_successor_pre_registration_remains` | FIXED |
| R03 | zero-blocking-step recovery falls through into backtracking | `continue` after merit-accepted zero-step recovery | `test_accepted_recovery_continue_prevents_backtracking_fallthrough` | FIXED |
| R04 | aggregate branch counts (not identities); identically-zero phase direction | `full_sig` now returns per-Gauss-point history active/switching + constitutive trace-sign masks as deterministic bytes; replaced zero direction with nonzero `phase_unit_free_direction` | `test_corrected_patterns_present` (source guard); direction non-zero by construction | FIXED |
| R05 | Armijo used squared inf-norm, no descent check | compute `slope = F @ (Jcur @ p)`; reject non-descent (`slope >= 0` or non-finite) as `FAIL_COUPLED_LINEAR_SOLVE`; Armijo uses `slope` | `test_non_descent_rejected`, `test_descent_accepted` | FIXED |
| R06 | external-work `evidence_complete` could be true from endpoint data only | `path_integrated_established = False`; `evidence_complete = False`; promotion requires it → `COUPLED_RESIDUAL_PASS_AUDIT_INCOMPLETE` | `test_corrected_patterns_present` (source guard) | FIXED |
| R07 | `save()` would overwrite preserved EXCEPTION evidence; stale manifest hash | output paths renamed `..._r2.json` / `..._r2_DIAGNOSTIC_ONLY.npz`; preserved EXCEPTION JSON byte-identical | `test_corrected_patterns_present` (source guard) | FIXED |
| R08 | direct assembly bypasses budget guard; exception paths drop traceback; plotting assumes `F_combined_inf` | `budget_guard` on both Stage-B direct assemblies; `traceback.format_exc()` persisted; plotting filters on `F_combined_inf` | `test_corrected_patterns_present` (source guard) | FIXED |
| R09 | committed ACTIVE_TASK/ACTIVE_SESSION stale (predecessor task) | reconciled to `METHOD-C-CASE3-1427568-CONSISTENT-NEWTON-SOFTWARE-PREFLIGHT-20261210`; prior task/session preserved | coordination JSON re-verified | FIXED |
| R10 | signed damage summary vs clipped donor, not raw donor | `signed_damage_change_vs_raw_donor` (raw `z['d']`) + `signed_damage_change_vs_clipped_donor` (bound-relative) | `test_corrected_patterns_present` (source guard) | FIXED |

## Unchanged immutable inputs (re-verified)

- production deck `49AF2689484329082A5E3569782D2814B3A89AA6A6BA73661DE39A864A6D7FBC`
- frozen UEL `244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696`
- increment-15 donor `23BF5B62656EC4CE794F3688585594EDFD61643FC930E6C5147CB7397AB3D3D0`
- target `0.04625080951092959 mm`, projection penalty 1, bounds [lb,1], 43 fixed DOFs, thresholds 1e-12 / 1e-6 / 1e-7 — all unchanged.

## Scope limits honored

Zero full Case 3 diagnostic executions, zero coupled linear solves, zero residual assembly calls, zero PBS submissions, cumulative 138 preserved. No restart from diagnostic arrays. No production restart or forward-propagation claim.
