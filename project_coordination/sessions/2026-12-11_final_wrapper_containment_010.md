# Session report — operation 010 final targeted wrapper correction (claude)

Date: 2026-12-11 (~17:0x UTC+01:00). Master goal OPEN. Authorized by
`HND-METHODC-CASE3-WRAPPER-CORRECTION-RESULT-20261211-001` (APPROVE /
`ACCEPT_SYNTHETIC_QUALIFICATION_PROGRESS_AND_ONE_FINAL_TARGETED_WRAPPER_CORRECTION_ONLY`).

## F01 — RESOLVED (authenticated, mandatory, complete manifest binding)
- `ManifestBinding` is now **mandatory** in production (`-RequireManifestBinding`): an empty binding
  is rejected (`MANIFEST_BINDING_INVALID:EMPTY_BINDING`), and a partial binding missing any required
  field is rejected (`MANIFEST_BINDING_INVALID:MISSING_FIELD:…`).
- Argument arrays are compared **element-by-element** (no delimiter concatenation).
- The binding covers operation identity, source commit, executable, ordered arguments, workspace,
  working directory, python executable, review handoff identity, environment, immutable inputs,
  witness paths, timeout, expected status, evidence/manifest paths, output/reservation paths, and
  expiry.
- The manifest entry point resolves the manifest from the authenticated operation definition,
  rejects a differing caller-supplied manifest, and verifies the manifest SHA-256 against the
  dispatcher manifest key.

## F03 — RESOLVED (strict evidence authentication)
- The evidence JSON path is now containment-checked against the authorized output directory
  (`EVIDENCE_PATH_OUTSIDE_OUTPUT`), and the manifest path remains contained
  (`EVIDENCE_MANIFEST_OUTSIDE_OUTPUT`).
- `immutable_inputs_unchanged_final` must be an actual JSON boolean `true`: missing
  (`DIAGNOSTIC_IMMUTABLE_FINAL_MISSING`), non-boolean (`DIAGNOSTIC_IMMUTABLE_FINAL_NOT_BOOL`), or
  false are all nonpassing. The permissive boolean cast was removed.

## F02 — OPEN (fail-closed, not resolved)
A kill-on-close Windows Job Object was added to `scripts/validation/Invoke-BoundedAgyProcess.ps1`
behind the opt-in `-EnableContainment` switch. However, `SetInformationJobObject` with
`JobObjectBasicLimitInformation` and `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` (0x2000) returns
`ERROR_INVALID_PARAMETER` (87) in this environment, so the containment cannot be established. The
helper **fails closed** (`CONTAINMENT_JOB_CONFIGURE_FAILED` / `CONTAINMENT_ASSIGN_FAILED`) and
prevents production child execution when containment is requested, which preserves safety but does
not resolve the containment requirement. F02 therefore remains OPEN and physical release remains
prohibited on F02.

## Test results
- **suite_1** `tests/unit/test_mode1_local_stageab.ps1`: **PASS — 28 synthetic checks**, exit 0, 44 s
  (includes empty/partial/complete-binding F01 cases and evidence-path / strict-boolean F03 cases).
- **suite_2** `tests/unit/test_mode1_abrupt_parent_containment.ps1`: **FAIL** — containment cannot be
  established (child launch prevented by fail-closed containment error), so the abrupt-parent
  termination cleanup could not be demonstrated.

## Source identities (post-correction)
- `scripts/validation/Invoke-Mode1LocalStageAB.ps1` — `466e2fa1c5f57f2df6f75fa1679f93ee4a0135000f212a2b07216b98261f88cf`
- `scripts/validation/Invoke-BoundedAgyProcess.ps1` — `0607213d66b28978b1017e7101780e82f377edbed4855a0d23031ede4afd7b92`
- `tests/unit/test_mode1_local_stageab.ps1` — `004077013799da182df2272937158810f3d1d1336c6b3bb69963088c785ede3e`
- `tests/unit/test_mode1_abrupt_parent_containment.ps1` — `e5baaebc98c47805c3361e0ff5660861f8d46881f4f3321abb9cafe99971d6bf`

Protected numerical solver / frozen UEL / immutable inputs / thresholds unchanged. HPC sentinel
active; cumulative PBS 138/142; zero physical/Abaqus/PBS.

## Next
Request a consolidated independent review of F01/F03 closure, the F02 OPEN (fail-closed) status,
and the remaining conditions for the separately authenticated physical Stage A/B release.
