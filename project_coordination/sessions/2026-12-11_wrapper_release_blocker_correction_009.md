# Session report — operation 009 wrapper release-blocker correction (claude)

Date: 2026-12-11 (~16:4x UTC+01:00). Master goal OPEN. Authorized by
`HND-METHODC-CASE3-SYNTHETIC-RESULT-RELEASE-BLOCKERS-20261211-001` (APPROVE /
`SYNTHETIC_RESULT_ACCEPTANCE_AND_BOUNDED_OFFLINE_WRAPPER_CORRECTION_ONLY`).

## Scope
One bounded offline wrapper-only correction: close F01 and F03; address F02 within the allowance.
No numerical/physical/Abaqus/PBS. Primary files only:
`scripts/validation/Invoke-Mode1LocalStageAB.ps1` and `tests/unit/test_mode1_local_stageab.ps1`.

## Changes (F01 + F03)

- **F03 (mandatory evidence-manifest authentication)** — removed the branch that treated an empty
  `EvidenceManifestPath` as a successful check. The wrapper now requires a non-empty manifest path
  that resolves inside the authorized output directory and a valid `evidence_json_sha256` that is
  independently recomputed and compared. New reject reasons: `EVIDENCE_MANIFEST_PATH_EMPTY`,
  `EVIDENCE_MANIFEST_OUTSIDE_OUTPUT`, plus existing `EVIDENCE_MANIFEST_MISSING` /
  `EVIDENCE_HASH_MISMATCH`.
- **F01 (authenticated manifest-to-parameter binding)** — the manifest entry point now resolves the
  manifest from the authenticated operation definition (not a caller path), rejects a
  caller-supplied alternative manifest that differs, verifies the manifest raw-byte SHA-256 equals
  the authenticated dispatcher manifest key, and passes a `ManifestBinding` to the core function.
  The core enforces that every execution-critical parameter (executable, arguments, working
  directory, source commit, output/reservation paths, attempt identity, workspace, timeout, expiry,
  expected status, evidence paths, environment, immutable inputs) equals the authenticated manifest,
  rejecting any substitution with `MANIFEST_BINDING_MISMATCH`.

## Test result
`tests/unit/test_mode1_local_stageab.ps1` passed: **22 synthetic wrapper checks** (18 prior + 1 F01
binding negative + 3 F03 negatives), exit 0, 35 s. Accounting: 1 of 3 suite invocations consumed,
35 s of 300 s; suites 2 and 3 not consumed (F02 containment not implemented; shared helper
unchanged).

## Source identities (post-correction)
- `scripts/validation/Invoke-Mode1LocalStageAB.ps1` — `cfa80dfdb4b504dc1e8e82e094500dbda0d4f05539f083269113bde0c706f5bc`
- `tests/unit/test_mode1_local_stageab.ps1` — `3f21c270f713ad574cbea2aac98fb21b4799b5d1c546c08a52f7aa56d376f532`
- `scripts/validation/Invoke-BoundedAgyProcess.ps1` — unchanged `23eb7118aa93e969e4a1b74e324212fafcbae317d41c0d6d4bb9ef1ff0158761`
- `scripts/controller/review_dispatcher.py` — unchanged `05e54e4b77959fdd4900a267e22785474ec4fd2a0446034cee712afc60453f66`

Protected numerical solver / frozen UEL / immutable inputs / thresholds unchanged (only the two
primary files modified). HPC sentinel active; cumulative PBS 138/142; zero physical/Abaqus/PBS.

## F02 disposition — OPEN (preserved, not closed)
F02 (abrupt-parent-termination containment) is **not** closed by this batch. Robust containment
requires a kill-on-close Windows Job Object in the shared `Invoke-BoundedAgyProcess.ps1`, which is a
separate change to shared infrastructure and was not performed under the single-implementation-batch
limit. Physical release therefore remains **prohibited** on F02. This is documented as the exact
unresolved production requirement.

## Next
Request a consolidated independent review of F01/F03 closure, the F02 OPEN disposition, and
readiness for the separately authenticated physical Stage A/B release.
