# Session report — C3 factorial campaign F0–F4 + bridge iter27/28 + P1 preparation

- **Agent:** command-code (`muse-ember-1.1`) · **Start HEAD:** `3d8a21919` · **Publication commit:** `955618620` · **Master:** OPEN

## Campaign deliverables (all in results/validation/case3_factorial_campaign/, committed+pushed 955618620)
F0_EVIDENCE_INVENTORY.json · C3_FACTORIAL_DESIGN.json · C3_FACTORIAL_RESULTS.csv ·
C3_TRANSFER_OPERATOR_COMPARISON.json · C3_COMMITTED_HISTORY_PROVENANCE.json ·
C3_C22_CAUSAL_ISOLATION.json · C3_FACTORIAL_EXECUTION_PROPOSAL.json ·
C3_REFERENCE_B_RIKS_PROPOSAL.json · C3_FACTORIAL_SUMMARY.md · factorial_offline.py
Key results: A0B0 identity exact; mesh factor drives healing/history-loss; B1 parent-max cuts
peak H-loss (4.14→3.34) at ~3× bulk overshoot; archived arm degenerate (reconstruction-only);
LPF 1.00=criterion vs 1.001=current printed; committed H absent in 290 lineage.

## Bridge iter27 (HND-C22R-FACT-20261214-001)
Validated INSUFFICIENT_EVIDENCE/DIAGNOSE/OPEN: publication gap (artifacts uncommitted at reviewed
commit) correctly identified; Decision A deferred; zero-PBS publication directed. Executed:
selective commit 955618620 (18 files, dirty tree + Agent-1 files preserved), pushed, pinned URL HTTP 200 verified.

## Bridge iter28 (HND-C22R-FACT28-20261214-001)
Validated **APPROVE/CONTINUE/OPEN**: all 9 hashes independently verified by reviewer; P1_F11_C22_CHANGED_MESH_PARENTMAX
selected as sole next cell; authorization restricted to preparation + ONE datacheck (no forward solve),
after donor-hash correction. Response archived (SHA B4ECDCC8...).

## P1 preparation outcome (0 PBS — datacheck BLOCKED at preflight, correctly stopped)
- Donor hash corrected: true C21 donor NPZ SHA256 B48854FA...40EE6 (64ch); 70ch string was
  transposed/inserted tail. Append-only P1_DONOR_HASH_CORRECTION.json; original preserved.
- Fresh causal receiver: 22,039 elems (21,609 CPE4+430 CPE3), min detJ 1.081e-03, maxAR 5.42,
  donor-only tip (37.68,61.63), no future seeding. Deck 13750172... via orchestrator assembly,
  B1 parent-max, frozen CE8D5EDC, C22 step blocks; coverage 86,866/86,866 GPs (100%, fallback 0);
  H amplification ratio 1.0 exactly (0 GPs above donor max); d in [1.46e-07, 1.0] (orchestrator bound disclosed).
- Manifest P1_F11_MANIFEST.json ready; files staged remotely with verified hashes; named job UNCONSUMED.
- **Blocker:** Invoke-Mode1Execution.ps1 preflight requires pre-existing input-bound P1_F11_DC.dat
  (generic adapter cannot bootstrap first datacheck; case3-methodc bootstrap pinned to DF93/244B UELs,
  incompatible with frozen CE8D). Historical 325 DCs entered outside ledger gate. Per instruction:
  STOP, 0 PBS, no direct qsub, no retry. Receipt P1_DATACHECK_RECEIPT.json (pbs_job_id null).
  Resume condition: a CE8D-compatible datacheck bootstrap path in the qualified entrypoint
  (adapter extension) under fresh review, OR reviewer-directed alternative entrypoint ruling.

## Governance
0 new PBS this session; HOLD_AT_V3/CE8D5EDC/thresholds preserved; Agent-1 lane untouched;
master OPEN (G1/G2 partial via C02/C03, G5/G6/G7/G9 open). Next: fresh bridge handoff reporting
P1-prepared + datacheck-blocker for reviewer ruling (entrypoint bootstrap vs alternate cell).

## Addendum — V2 session: iter29 ruling + CE8D runtime reconciliation (zero PBS)
Iter29 (HND-C22R-FACT29): INSUFFICIENT_EVIDENCE/DIAGNOSE/OPEN - root cause corroborated but R2
preflight-only insufficient (engine gate also adapter-restricted); 4 bootstrap artifacts absent
at reviewed commit deb126cf (created after it). Directed P1_CE8D_RUNTIME_RECONCILIATION_V1.
Executed (ce8d_runtime_test.py, real gate functions, 10/10):
- Artifact hashes recomputed (P1_BOOTSTRAP_RESOLUTION fa21a740..., MOCK_RESULTS 3306d1a5...
  [stale f8d84477 quote superseded], test script dcb14454..., V2 manifest 6078235b...).
- C05 route PROVEN committed-code-impossible: DCs C02/C03/C05/C04 entered OUTSIDE ledger gate
  (zero hits in MODE1_EXECUTION_LEDGER/BATCH_SUBMISSIONS; 325-local reservations); SOLVEs gate-qualified
  post-DC. Invoke uploads committed preflight verbatim, no adapter normalization; git blobs unchanged.
- Both layers reject generic-v2 BOOTSTRAP_READY (preflight :40/:231->:245; gate prepare :481/:487/:492);
  SOLVE without PASS+receipt rejected under both adapters; BOOTSTRAP_READY never authorizes SOLVE.
- Verdict: NO working existing route via Invoke-Mode1Execution.ps1. Narrowest fix spec (proposal-only):
  job-scoped bootstrap predicate at preflight:231 + gate:487 ONLY, dependency_error unchanged;
  R1/R3 rejected. Resume: reviewer ruling -> land L1+L2 -> re-run tests (a flips, b/c still reject)
  -> stage -> exactly one entrypoint DC with V2 manifest. Full record CE8D_RUNTIME_RECONCILIATION.json.
