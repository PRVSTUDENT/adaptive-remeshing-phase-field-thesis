# Session report — METHOD-C-CASE3-MINIMAL-LOCAL-EXECUTION-BINDING-20261211-006 (claude)

Review: `HND-METHODC-CASE3-LOCAL-STAGEAB-RELEASE-20261211-006` (decision `INSUFFICIENT_EVIDENCE`,
`authorized_next_preparation_operation` = this operation). Lease active; Codex is coordinator.
No suite executed, no physical model, no Abaqus, no PBS, no git commit/push.

## Deliverables (exact paths)

- `scripts/validation/Invoke-Mode1LocalStageAB.ps1` — minimal fail-closed local execution wrapper.
- `tests/unit/test_mode1_local_stageab.ps1` — focused synthetic wrapper verification (plain
  PowerShell, matching the `test_agy_watchdog.ps1` convention; no Pester, no numerical imports).
- `project_coordination/sessions/2026-12-11_local_binding_006_accounting.json` — updated
  (implementation recorded; `suite_invocations: []`, `test_process_wall_seconds: 0`).

No release-manifest file was written: the physical Stage A/B run is NOT authorized by review 006,
and a manifest on disk could be misread as a release. The manifest schema is documented in the
wrapper header and implemented by `Invoke-Mode1LocalStageABFromManifest`.

## Wrapper design

`Invoke-Mode1LocalStageAB` (dot-sourceable function + optional `-ReleaseManifestPath` CLI). Gate order:

1. **Authorization (fail closed).** Calls the existing authenticated dispatcher verification
   `scripts/controller/review_dispatcher.py --check-review` (i.e. `approved_review`: recomputed
   packet, pinned `commit_sha`, Ed25519 receipt verified against the workspace
   `configs/controller/review_bridge_public.pem`, decision==APPROVE). PAD-only/user-paste output is
   NOT treated as dispatcher attestation. Optional `AuthorizationExpiryUtc` checked first.
2. **Identity binding.** Dispatcher-authenticated operation definition `commit_sha` must match the
   declared `SourceCommit`; optional `ReviewHandoffId` cross-checked against the dispatcher state
   `correlation_id`.
3. **Durable once-only reservation.** `<ReservationDir>/<AttemptId>.reservation.json` created with
   `FileMode.CreateNew` (exclusive); preexisting/consumed attempts rejected. Written through the
   exclusive handle, updated to a TERMINAL/FAILED state at the end.
4. **Exclusive output directory.** Created with `New-Item` only if absent; guarded against the
   coordination area/repo root; created before any child launch.
5. **Before-launch authentication.** `ImmutableBindings` (exact SHA-256) and `WitnessPaths`
   (before-hash) authenticated before the child starts; re-authenticated after the child.
6. **Bounded child.** `scripts/validation/Invoke-BoundedAgyProcess.ps1` (reused, unmodified;
   `MODE1_OUTPUT_DIR` set via the process environment and restored). Timeout uses the helper's
   `taskkill /T /F` tree termination.
7. **Terminal classification (never authenticates PASS on):** nonzero exit, timeout/termination,
   launch exception, mutated input/source, missing/malformed evidence, nonpassing scientific status,
   `immutable_inputs_unchanged_final == false`, missing evidence manifest, evidence-hash mismatch.
   Success evidence JSON `status` must equal `ExpectedScientificStatus`
   (`STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW`).
8. **Terminal evidence** `terminal_evidence.json` records exit code, elapsed, stop reason,
   before/after authentication rows, scientific status, `pbs_job_id: null`,
   `hpc_sentinel_preserved: true`, `additional_pbs_submissions: 0`. No PBS identity is ever fabricated.

## Mandatory synthetic checks covered (tests/unit/test_mode1_local_stageab.ps1)

1 missing / mismatched / not-approved authorization → reject (missing → `AUTHORIZATION_MISSING_OR_STALE`,
   REJECT receipt → `AUTHORIZATION_NOT_APPROVED`, mismatched operation → `AUTHORIZATION_UNTRUSTED`);
2 expired authorization → `AUTHORIZATION_EXPIRED`; 3 pre-existing reservation / output dir → reject;
4 valid attempt creates exclusive output dir + durable reservation before child (child verifies the
   dir already exists); 5 timeout terminates owned process and synthetic descendant; 6 launch
   interruption preserves failure evidence and never authenticates; 7 immutable mismatch / witness
   mutation → no success; 8 nonzero / missing / malformed / hash-mismatch → no PASS; 9 exit 0 with
   nonpassing status → `EVIDENCE_STATUS_NONPASSING`; 10 terminal evidence fields asserted.

The authorization gate is exercised with a throwaway test-local Ed25519 keypair and a genuinely
signed receipt produced through the real dispatcher `packet/canonical` in a scratch workspace — the
wrapper still runs the full signature/fingerprint verification. This is a synthetic fixture, not a
bypass; the real bridge public key is never read.

## Unresolved risks (report, not readiness claims)

- **No dispatcher-attested receipt exists for the physical release.** The wrapper fails closed with
  `AUTHORIZATION_*` until Codex registers the operation definition and obtains a signed
  `approved_review` receipt for the future local Stage A/B release.
- **Hard parent kill orphaning.** `Invoke-BoundedAgyProcess` kills the child tree on timeout and
  cooperative/exception paths; an abrupt `taskkill /F` of the wrapper process itself could orphan the
  child. Mitigations: durable reservation (once-only semantics regardless), the diagnostic's own
  `_hard_watchdog` (writes `FAIL_EXECUTION_LIMIT` and `os._exit(3)` at the wall deadline). A Windows
  Job Object would close this fully but is out of the minimal scope.
- **Exact child invocation / sys.path.** The wrapper is generic over `FilePath`+`ArgumentList`; the
  precise `python -m ...` vs script invocation and `scripts/__init__.py` namespace resolution remain
  part of Codex's dependency-manifest reconciliation (review step 2) and the release manifest.
- **Not executed.** Per the operation directive, no suite was run by the implementing agent; the
  tests are correct-by-review but must be executed by Codex on the final inspected source.

## Test invocation (reserved for Codex; do not run here)

```
powershell -NoProfile -ExecutionPolicy Bypass -File tests/unit/test_mode1_local_stageab.ps1
```

Expected: `PASS: 18 synthetic wrapper checks passed (...)`, exit 0, well under the 120 s single-suite
limit. The wrapper is not run as a CLI here; production release uses
`Invoke-Mode1LocalStageABFromManifest -ReleaseManifestPath <release>.json` only after a
dispatcher-attested release.
