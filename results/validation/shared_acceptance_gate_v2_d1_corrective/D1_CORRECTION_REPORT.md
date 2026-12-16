# D1 Corrective Alternative - Authenticated Shared Acceptance Gate

- Operation: D1 isolated authenticated corrective alternative (ORCH61)
- Authority: `project_coordination/async_multi_agent/ORCH61_VALIDATED_REVIEW_OUTCOME_20261216.json`
- ORCH61 disposition of the original V2: **REJECT** - "Acceptance-gate V2 does not authenticate evidence or recompute all registered numerical quantities. Integration as submitted is rejected."
- Corrective alternative: **approved as one isolated operation**
- New PBS submissions: 0
- Deployment: NOT authorized; isolated proposal only
- Registered thresholds: UNCHANGED (1e-7 damage, 5% force/energy, 1e-7 energy balance)

## Intended

A shared acceptance gate that cannot PASS on unverified evidence: every numerical quantity it
accepts must either be recomputed from primary inputs or authenticated against a referenced
artifact, and every acceptance must be bound to an exact donor/receiver/mesh/source/step/increment
identity.

## Implemented

`results/validation/shared_acceptance_gate_v2_d1_corrective/shared_acceptance_gate_v2_authenticated.py`

Adds, on top of the V2 contract:

| ID | False-acceptance path in V2 | Corrective property |
|---|---|---|
| F1 | Hashes only format-checked (`field_sha256`, `certifier_sha256`, `committed_checkpoint_sha256`, `provenance_evidence_sha256`, `energy.evidence_sha256`) | Each claimed hash is rehashed from its referenced artifact and must match; a hash with no artifact is rejected (`UNAUTHENTICATED_EVIDENCE` / `EVIDENCE_HASH_MISMATCH`) |
| F2 | `force.delta_pct` trusted; `receiver_step1_rf2_kN` validated but unused; energy deltas and balance residual trusted | `delta_pct = 100*(receiver-donor)/donor` recomputed (`FORCE_DELTA_INCONSISTENT`); continuity uses the recomputed value; energy component deltas recomputed when absolute values are supplied; balance residual recomputed from terms when supplied |
| F3 | No donor/receiver/mesh/source/step/increment binding | Mandatory `identity` block with required keys; donor-field hash must agree across sections (`IDENTITY_MISMATCH`) |
| F4 | `min_delta_d` accepted with an integer `n_pairs` and a claimed coverage of 1.0, no per-pair evidence | Per-pair evidence mandatory; minimum recomputed; count and claimed minimum cross-checked (`POINTWISE_SUMMARY_MISMATCH`); healing still detected at the registered 1e-7 |

## Observed

- `python -m pytest results\validation\shared_acceptance_gate_v2_d1_corrective\test_authenticated_gate.py` -> **11 passed** (Python 3.13.5, pytest 9.1.1).
- The original 18 V2 fixtures, mapped onto the authenticated schema without changing their intended magnitudes, still produce their original expected verdicts.
- Each of F1-F4 has a dedicated negative test that V2 would have accepted.

## Why it matters

ORCH61's rejection was specifically that V2 could PASS on evidence it never verified. A
well-formed fabricated hash, a plausible-but-false `delta_pct`, a record reused across states, or
a summary minimum with no per-pair data were all sufficient for PASS in V2. The corrective gate
removes each of those acceptance routes while keeping the registered tolerances untouched.

## Investigated

- Direct inspection of `shared_acceptance_gate_v2.py` (309 lines), its spec, its 18 fixtures and
  its tests.
- Each claimed-hash field was traced to whether any artifact was ever opened: none was.
- `receiver_step1_rf2_kN` was found validated but never used in any decision.

## What improved

- Evidence authentication, derived-quantity recomputation and identity binding now exist in the
  same shared operator family, with no per-case algorithm.
- The corrective gate is fail-closed: any missing artifact, mismatched hash, inconsistent summary
  or absent identity produces REJECT.

## What remains unresolved

- **Not implemented:** a trusted-notary signature scheme. This gate proves internal consistency
  and reproducibility from referenced artifacts; it does not establish who produced them.
  A signed provenance layer remains OPEN.
- Committed-history provenance is still accepted on declared fields
  (`classification`, `trial_proxy`, `native_restart_verified`) plus hash authentication; the
  native-export evidence for those declarations remains unavailable in the 290 lineage.
- No production integration: the Case 1/Case 2 orchestrators still contain the historical
  `terminal_d_max >= donor_d_max - 1e-4` check and their historical results are preserved.
- No native execution was performed or authorized.
