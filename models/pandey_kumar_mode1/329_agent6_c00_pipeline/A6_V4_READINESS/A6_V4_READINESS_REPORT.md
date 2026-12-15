# A6 RC-03 V4 — NATIVE QUALIFICATION READINESS CLOSURE

Operation: `A6_RC03_V4_NATIVE_QUALIFICATION_READINESS_CLOSURE_V1`
Review consumed: `HND-C22R-ORCH53-20261215-001` (iteration 53, APPROVE, action CONTINUE)
Executor: AGENT_06   Date: 2026-12-15
Boundary: **OFFLINE ONLY** — 0 PBS, 0 datachecks, 0 native jobs, 0 retries, 0 deployments,
0 production UEL changes, 0 additional PAD consumers, **0 commits**, no SSH, no solver or
controller execution, **PAD not called**.

All new artefacts are under `A6_V4_READINESS/`. No existing V4 record, no stage manifest, no
`scripts/hpc` file and neither the V4 source nor the frozen production UEL was modified.

---

## Outcome

| # | Required work | Result | Evidence |
|---|---|---|---|
| 1 | Recompute every reviewed identity | **PASS** — 28/28 manifest entries and all preserved V3/production hashes reconcile | `A6_V4_READINESS_ARTIFACT_IDENTITY_RECOMPUTATION_V1.json` |
| 2 | Confirm both diffs contain only declared changes | **PASS** — both diffs reproduced byte-for-byte from disk; every removed line classified to a declared subroutine; all 54 removed frozen lines lie inside the authorised regions; no frozen constitutive literal lost | `A6_V4_READINESS_SOURCE_DIFF_VERIFICATION_V1.json` |
| 3 | Independently replay the offline suite | **PASS** — 13 tests, **12 PASS, 0 FAIL, 1 DECLARED**, identical to the frozen record | `A6_V4_READINESS_OFFLINE_REPLAY_RECEIPT_V1.json`, `..._REPLAY_RESULTS_V1.json`, `A6_V4_READINESS_REPLAY_FROZEN_DIFF_V1.json` |
| 4 | Single controller-side trust-root contract | **PASS** — 10 mandatory bindings + T0–T5 checks + ledger schema | `A6_V4_READINESS_CONTROLLER_TRUST_ROOT_CONTRACT_V1.json` |
| 5 | Offline negative tests | **PASS** — 19 cases (2 accept, 17 refuse), **0 failed** | `A6_V4_READINESS_NEGATIVE_TEST_MATRIX_V1.json` |
| 6 | Committed-state ABI inventory, tri + quad | **PASS** — complete for JTYPE 1/2/3/4 | `A6_V4_READINESS_COMMITTED_STATE_ABI_INVENTORY_V1.json` |
| 7 | Map the 11 native questions | **PASS** — earliest stage + logged observable + exact AC + fail-closed disposition each | `A6_V4_READINESS_NATIVE_QUESTION_STAGE_MAP_V1.json` |
| 8 | Publication / forward-activation gate | **PASS** | `A6_V4_READINESS_GATES_FALLBACK_AND_IDENTITY_VERIFICATION_V1.json` |
| 9 | No silent fallback to fresh / trial / stale / missing history | **PASS** (8 anchored checks) | same record |
| 10 | One identity across stages, no cycle branch | **PASS** | same record + item 2 record |
| 11 | Stage-1 authorization request | **PREPARED — UNSUBMITTED** | `A6_V4_READINESS_STAGE1_AUTHORIZATION_REQUEST_V1.json` |
| 12 | Preserve the V4 source freeze | **PASS** — nothing modified, no V5 | `A6_V4_READINESS_FREEZE_PRESERVATION_V1.json` |

---

## 1. Identity reconciliation

Every identity in `A6_V4/A6_RC03_V4_ARTIFACT_MANIFEST.json` was recomputed from disk: **28/28
sha256 and byte lengths match**, and all six preserved identities match, including the frozen
production UEL `CE8D5EDC…` (29,722 B).

A full recursive scan of the 483 `f42_mixed_uel*` `.for`/`.f90` files under `models/` finds
**286** byte-identical `CE8D5EDC` copies and **exactly one** copy each of `92D1A3EC` (V4),
`735722C8` (V3) and `C1364CE1` (V1) — no experimental identity has been deployed anywhere.

## 2. Source-diff verification

Both reviewed diff artefacts are **reproducible byte-for-byte** from the on-disk sources
(`difflib.unified_diff` over the `splitlines()` view, `lineterm=''`).

* frozen → V4: 54 lines removed, 2367 added. Removed lines own to `UEXTERNALDB` (53) and `UEL`
  (1). **0 removed lines outside the authorised frozen regions** (frozen lines 88–156 and 249).
* V3 → V4: 35 lines removed, 870 added. Removed lines own to `IAUTH_MODE` (15),
  `IWRITE_SNAPSHOT` (11), `IREAD_SNAPSHOT` (8), `IRESTORE_STATE` (1) — restart
  authentication, committed-energy image and publication. **0 undeclared units touched.**
* Every double-precision literal in the frozen constitutive body survives in V4 (0 missing).

**Explicitly recorded, non-blocking:** the V4 header retains two V3-era *comment* lines
(`file : f42_mixed_uel_restart_aware_rc03_v3.for`, line 66; `operation: …FREEZE_V3`, line 73).
Comments only — they cannot affect compilation, numerics or identity, and the operative identity
is the compiled content anchor (self-enforced, code 65) plus the controller-recorded `.for`
sha256. **Not modified** (a cosmetic edit would create a new identity for zero benefit).

## 3. Offline regression replay

* Command: `python replay_v4_offline_matrix_v1.py` (cwd `A6_V4_READINESS`), Python 3.13.5,
  wall 77.2 s, return code 0.
* The reviewed matrix `run_c07_rc03_matrix_v4.py` (sha `72A620E2…`, verified unchanged) was used
  **unpatched** except for its single file write, which was intercepted and redirected into
  `A6_V4_READINESS`. The frozen record `A6_V4/A6_OFFLINE_TEST_RESULTS_V4_RC03.json` was
  byte-identical **before and after** (`87B840B8…`).
* Toolchain: MinGW-W64 gfortran/gcc 13.2.0 (`C:\strawberry\c\bin\x86_64-w64-mingw32-gfortran.exe`,
  `gcc.exe`), with the recorded `-B` workaround. All seven objects compile rc 0; the gfortran
  driver link fails with `crt2.o: lseek: Bad file descriptor` and the gcc driver link succeeds
  rc 0 — the same as the frozen run.
* Result: **T01–T12 PASS, T13 DECLARED, 0 FAIL**, identical to the frozen record.

Compared structurally with the frozen record after normalising temp-directory and date tokens,
**4 values differ, all one class**: the published receipt sha256 (and the `manifest_digest` in
the log). Root cause: `IWRITE_RECEIPT` writes `dir=<GETOUTDIR>` and
`snapshot_path=<GETOUTDIR>/…` (V4 lines 2385–2386), and `GETOUTDIR` is the per-run temp
directory. The snapshot is path-free binary so its sha256 reproduces
(`400DE279…`); the receipt is path-dependent **by design** (`IRCPT_CROSS` requires the resolved
directory to equal the declared directory, code 39). Consequence recorded in the trust-root
contract: `receipt_sha256` for a native stage must be taken from the actual predecessor run and
must never be pre-computed from an offline fixture (`13F4DF0B…` is a fixture value).

## 4–5. Controller trust root and negative tests

**Trust root** = the controller's own once-only authorization ledger, digested and handed to the
validator **out-of-band**. Every contract file, digest, snapshot and receipt is untrusted input.
Checks T0 (ledger), T1 (structural self-consistency, mirroring UEL codes 64/68/69), T2 (reviewed
identity binding), T3 (ledger membership, issued authorisation bytes, bindings equality,
consumed), T4 (stage dependency gate), T5 (predecessor evidence, mirroring UEL codes 31–40/70).

19 executable offline cases, **0 failed**:

* **P01/P02** accepted: stage-1 FRESH and stage-3 RESTART with genuine issued bundles.
* **N06** — a bundle whose four contract files are fully self-consistent
  (`bundle_is_internally_self_consistent = true`) is **refused**: the `auth_id` was never issued
  by the controller. **N07** — a genuinely issued `auth_id` reused with rewritten authorisation
  bytes is refused. These two are exactly the ORCH53-A6-03 residual.
* Also refused: copied stage-1 authorisation used at stage 3 (N01), stale predecessor receipt
  (N02), V3 source substituted / wrong anchor (N03, N03b), wrong predecessor job (N04), wrong
  reservation (N04b), incomplete publication (N05), torn receipt (N05b), premature forward stage
  without a hold PASS (N08), tampered ledger (N09), descriptor edited after digest (N10), FRESH
  stage carrying predecessor bindings (N11), placeholder mesh identity `'AB'*32` (N12), source
  C07 deck sha instead of the launched deck (N13), replayed consumed authorisation (N14).

**Controller gap recorded (blocking, not fixed here):** `scripts/hpc/mode1_execution_gate.py`
(sha `A859659A…`, read-only) admits only the frozen `CE8D5EDC` UEL and the case-3 pins
`df936c9f` / `244b5a2c`; its adapter list and `technical_stage` enumeration contain **no entry
for the V4 identity or this campaign**. The qualified controller therefore **cannot launch this
package today**. Extending it is a precondition of any launch and is requested, not performed.

## 6. Committed-state ABI

Complete for `JTYPE 1/2/3/4`. Highlights:

* Nodal DOF: quad phase `NDOFEL=4` (DOF 3), quad mech `NDOFEL=8` (interleaved `u_x,u_y`),
  tri phase `NDOFEL=3`, tri mech `NDOFEL=6`.
* Integration-point ordering: 2×2 Gauss for quads (KPT 1–4, natural coordinates recorded);
  single centroid point with weight 0.5 for triangles (KPT = 1).
* Phase field: per-Gauss-point `D_PT` in the phase layer, **element-average** `D_AVG` as the
  coupling variable into the mechanical layers.
* History: `SV_H_TRIAL/COMMITTED(PHYSIDX,1..4)` monotone max of the **undegraded** driving
  energy `POS_M`; triangles use slot 1 only.
* Energy: `ENERGY(7)/SV_E_FRAC/SV_PSI_F` (fracture) and `ENERGY(2)/SV_E_ELAS/SV_PSI_E` (elastic);
  committed image `SV_*_C` is a **V4 addition** (defect V4-DEFECT-02).
* Units system: mm, kN, kN/mm², kN·mm, kN/mm, dimensionless; `STATEV(19)/(20)` densities.
* Committed-vs-trial provenance is explicit: `LOP=1` resets trial from committed (lines 338–350),
  `LOP=2` commits (lines 369–380), `IWRITE_SNAPSHOT` writes **only** committed arrays — 0 trial
  and 0 `SVARS` references inside the writer — and never in a restored lifecycle.
* On-disk snapshot: 11 records, byte accounting verified numerically —
  `NSZ = 156 + 88·MAXI + 22·marker` (`244 + 88·MAXI` at mrk = 4), i.e. **1,437,724 B** at
  MAXI = 16335, mrk = 4 (1,437,812 B at mrk = 8).
* Three **frozen** ABI quirks recorded and unchanged by V4: the `KSTEP==1,KINC<=1` SVARS load
  gate for triangles seeds `SV_H(1)` from `SVARS(7)` which the tri phase element writes as
  `D_AVG`; triangles leave several SVARS slots unassigned; `d` is an element-average coupling
  variable.
* **Receiver-mesh accounting check:** the reviewed inventory's layer counts
  (CPE4 15938 + CPE3 397 + U1 15938 + U2 15938 + U3 397 + U4 397 = **49,005** = 3·16335) do not
  reconcile with its own record rule (two layers per physical index → **32,670** element ids).
  If the three-layer reading is right, `RL_MAXIDX` would exceed `nphys` and the FRESH publication
  would refuse with code 45. This is **not** a V4 source defect (the `PHYSIDX` mapping is the
  frozen production convention); it is answered natively and for free by the stage-1 datacheck,
  and is carried into the authorization request as a measurable criterion.

## 7. Eleven native questions

Each of Q1–Q11 now has a single **earliest applicable stage**, the exact log lines / files to
harvest, an exact measurable acceptance criterion, and a fail-closed disposition:
Q1→S3, Q2→S1, Q3→S4, Q4→S1, Q5→S1, Q6→S3, Q7→S2, Q8→S4, Q9→S2, Q10→S1, Q11→none (never
claimed). Two supplementary measurements (nphys/PROPS(6) coverage, live `uel=`/`anchor=`
values) are recorded inside AC1-2/AC2-8 rather than as extra questions.

## 8–10. Gate, fallback and identity

* Publication and forward activation are separated by four separate manifests with four distinct
  sha256 values, none authorizing anything, each requiring a fresh once-only ledger issue bound
  to its own manifest (T3) and each predecessor's recorded PASS receipt (T4) — demonstrably
  refused by N08. The UEL adds an independent barrier: a restored lifecycle never publishes.
* No silent fallback: RESTART at `LOP=0` assigns `RL_STAGE=10` and does **not** call
  `IZERO_STATE`; the UEL guard has six refusal branches; the writer references 0 trial/0 `SVARS`
  executable lines; codes 52/57/11–27/31–40/70 refuse stale, torn, mismatched or missing
  predecessor artefacts; history enters only via the frozen SVARS gate (fresh) or the
  authenticated restored snapshot (restart); the only `DATA` statements in the file are the
  SHA-256 round constants and hex table — no `BLOCK DATA`, no state initialiser; `IZERO_STATE`
  touches no latch.
* One identity: all four manifests declare `92D1A3EC…` and anchor `05301E72…`; zero cycle or
  campaign tokens in executable numerical code (the three `campaign=` occurrences are the
  descriptor authentication of code 69); the only step/increment-conditioned statements are the
  frozen SVARS gate, the publication guard and the `LOP=2` bookkeeping.

## 11. Stage-1 authorization request — **UNSUBMITTED**

`A6_V4_READINESS_STAGE1_AUTHORIZATION_REQUEST_V1.json` requests **one** finite once-only
authorization for **stage 1 only** (`c3_c07q_a1_s1_hold_dc`, HOLD datacheck, manifest
`92C1B359…`): 1 CPU serial, no MPI, 16 GB, walltime 00:30:00, queue `entry_imfdfkmq`, only
through `scripts/hpc/Invoke-Mode1Execution.ps1`. It contains the exact package hashes, the
resource limits, seven prerequisites (PRE-1…PRE-7) with honest satisfied/not-satisfied status,
and AC1-1…AC1-5 instantiated with exact measurable values plus five supplementary measurements.
`submitted: false`, `pbs_authorized_by_this_record: 0`.

**Stage 1 is the earliest necessary stage** because it needs no predecessor state, is the
cheapest, and answers Q2/Q4/Q5/Q10 plus the mesh accounting check that every later stage depends
on. Requesting any later stage now would request an authorization that cannot yet state its own
predecessor identity.

## Findings that must be resolved before a launch

| id | severity | finding | resolution |
|---|---|---|---|
| V4-R-MC-01 | MATERIAL | `descriptor deck_sha256` = `68489522…` (source C07 deck) but all four launch lines use the hold-only deck `64450983…` (model data byte-identical; model region sha `4AC5FE36…`) | controller binds the **launched** bytes `64450983…`; enforced by N13 |
| V4-R-MC-02 | MATERIAL | `mesh_sha256` is an uninstantiated placeholder `<canonical mesh inventory sha256>` in every manifest; the offline matrix used synthetic `'AB'*32` | controller instantiates `A53C80B5…`; enforced by N12; the real binding is untested offline (ORCH53-A6-07 gap) |
| V4-R-MC-03 | DOCUMENTARY | records say "five contract files" but list **four** (AC1-5, AC3-6, P5, Q5, prohibitions) | the receipt records the four contract files + two staged files; the request fixes the set explicitly |
| V4-R-MC-04 | DOCUMENTARY | two V3-era comment lines in the V4 header | **not modified**; recorded |
| mesh accounting | OPEN | layer counts 49,005 vs record rule 32,670 | answered natively by stage 1 (S1) |

## Blockers

1. **Controller adapter** — the qualified controller cannot admit the V4 identity (PRE-2).
2. **Trust-root ledger** — specified and offline-tested, not implemented in `scripts/hpc` (PRE-3).
3. **No launch is authorized.** Stage 1 needs a fresh finite once-only decision.
4. **ORCH48-C07-01 (Agent 1)** still blocks any *physical* release; it does not block this
   software-qualification datacheck, which produces no physical result (Q11).

## What this package is not

It is not native evidence. Every test here is offline and synthetic (6-element fixture).
It does not establish native callback ordering, restoration, full-scale indexing safety,
mechanical equivalence or physical admissibility. It creates **no** PBS consumption, **no**
datacheck, **no** deployment, **no** ledger write, **no** commit, and calls **no** PAD consumer.

## Self-hash rule

The sha256 of every deliverable is reported in `A6_V4_READINESS_ARTIFACT_MANIFEST_V1.json`;
any change requires a new record.
