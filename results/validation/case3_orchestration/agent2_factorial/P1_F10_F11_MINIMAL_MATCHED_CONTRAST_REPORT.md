# P1_F10_F11_MINIMAL_MATCHED_CONTRAST_PREPARATION_V2 — Agent 2 report

Operation: `P1_F10_F11_MINIMAL_MATCHED_CONTRAST_PREPARATION_V2` (priority P1, parallel_assignment_dispatch AGENT_02)
Review: `HND-C22R-ORCH44-20261215-001` — addresses findings ORCH44-A2-01..05 and completion_checks_for_next_handoffs.agent2
Scope: offline only — **0 PBS, 0 datachecks, 0 solves, 0 SSH, 0 Abaqus, no PAD/HPC**. Read-only on all other agents' files. New files only (this report + the proposal JSON); no commit, no PAD publication.
Machine-readable companion: `P1_F10_F11_MINIMAL_MATCHED_CONTRAST_PROPOSAL.json`
(38,324 B, sha256 `44E1D6FCE1051F45DB297964BAB04591A121285C05EA111A68924B2CA155753D`).

Authorization status: ORCH44 decision_A grants **nothing** here — `new_pbs_authorization = NONE_REQUESTED_NONE_GRANTED`, `F10_datacheck = NOT_AUTHORIZED`, `F10_forward_solve = NOT_AUTHORIZED`. Everything below is a **preparation-only proposal, not an authorization**.

---

## 1. Verified identities (rehashed on disk this operation)

| Artefact | Bytes | SHA-256 | Matches record |
|---|---:|---|---|
| F10 deck `models/pandey_kumar_mode1/326_case3_factorial_p1/f10_PK_METHOD_C_CASE3_P1_F10.inp` | 9,719,599 | `5BDD4AF7B652AEC88628086ECA33FE1A23CBE0807D9A51A22D2D22FE3EC2876E` | yes (recorded 5BDD4AF7…) |
| F11 deck `models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11/PK_METHOD_C_CASE3_P1_F11.inp` | 9,719,599 | `13750172C8C811D71170B68AB70EF5EC72CC2B3F869F01EE4A6D5EB6D5A60B18` | yes (recorded 13750172…) |
| F11 phys `…/prep_p1_f11/PK_METHOD_C_CASE3_P1_F11_PHYS.inp` | 1,565,239 | `CB5DA6CBE74A6E3E2402DA22BF16543EFFE9ED89441C7DDE6140ABE28E0CA7E7` | yes |
| F11 fields NPZ `…/prep_p1_f11/P1_F11_transferred_fields.npz` | 3,487,846 | `7454BC0F8770890520A702CDD54D41E6C3CAB4865E333CCAFFC079192EC547EA` | yes |
| F10 fields NPZ `…/326_case3_factorial_p1/f10_transferred_fields.npz` | 1,495,702 | `5AE0635A543B37DC58F98E97F2B5B570D8A6D9C9B0A504A893417F6A8E70C779` | yes |
| Donor NPZ `results/validation/case3_c22_parallel_investigation/case3_cycle21_authenticated_donor.npz` | 962,641 | `B48854FAE664B81FB9FC1EB9FA867BAFF310C546DE0F9609AB60244B06F40EE6` | yes |
| Frozen UEL (3 copies: 290/, prep_p1_f11/, prep_p1_f11/final_runtime_v2/) | 29,722 | `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` | yes (all identical) |
| Orchestrator `models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py` | 105,124 | `18491F569BEC8DCB488816622FBB6886666533548DE06A2A4A957C2F6F414DC1` | yes |
| F00 deck `results/validation/case3_c22_parallel_investigation/PK_METHOD_C_CASE3_CYCLE22.inp` | 11,574,064 | `705430A514ACD7C0AA7D5FBC50B35C39323B4941F7D5B17885B25DF4FA2D911E` | unchanged |
| F01 deck `models/pandey_kumar_mode1/326_case3_factorial_p1/f01_PK_METHOD_C_CASE3_P1_F01.inp` | 11,574,064 | `3692B9A516613C508B6E7572EBFECB2A0E9533871056DC9F090EB2063BC6C2CD` | unchanged |

## 2. F10 vs F11: exact differing records

Both decks: **154,455 LF-split lines** (154,454 text lines + trailing empty token), 9,719,599 bytes. `*INITIAL CONDITIONS, TYPE=SOLUTION` keyword at 0-based line **88,248**; card block = lines **88,249–154,365** (66,117 lines = 22,039 cards × 3 lines × 18 values + element id).

- **HEAD (lines 0–88,247, pre-SOLUTION)**: byte-identical, sha256 `657056E797A129EC2670CC4C517436EDE98C0065BFFD9EF86861D8D2B907AFB9` (F10 = F11).
- **TAIL (lines 154,366–154,454, `*EQUATION`…`*END STEP`)**: byte-identical, sha256 `E25DD4920B9B5901AF9167E24EA05455C76EBC5610144C8B719845B6E3E8B44C` (F10 = F11).
- **Line diff**: 63,230 differing lines total, **0 outside** the SOLUTION block, 63,230 inside (card line positions 1/2/3: 22,022 / 22,037 / 19,171). Reproduces `semantic_diff_F11_vs_F10.txt` (which quoted 154,454 via `splitlines()`).
- **Token diff (22,039 cards × 18 values)**:
  - non-h slots (0-based 0–3, 12–14, 16, 17): maxabs diff **0.0**, 0 elements differ;
  - quad cards with any h difference: **21,608 / 21,609**; tri cards: **429 / 430**;
  - h slots (0-based): quad `[4..11, 15]`; tri `[4..8, 15]`; quad changes 167,170 / 194,481 slots; tri 2,574 / 2,580;
  - maxabs delta: quad **621.8372**, tri **202.16581**;
  - element-id order identical (1..22039 contiguous).
- **Anchors**: F11 deck h vs NPZ `h_B1_vals` maxabs **4.3945e-05**; F10 deck h vs NPZ `h_B0_vals` maxabs **4.3945e-05** (deck `%14.7e` print precision, H_max ≈ 1373). F11 and F10 NPZs carry identical `keys`, `h_B0_vals`, `h_B1_vals` arrays (86,866 keys = 21,609×4 + 430×1).

**Conclusion**: F10 and F11 differ **only** in the GP-history H tokens of the SOLUTION cards — the intended factor B values (B0 production convex-clamp vs B1 parent-max) on an otherwise byte-identical deck frame.

## 3. Identical definitions confirmed (covered by HEAD/TAIL identity)

- **Geometry**: HEAD identical; 22,081 mesh nodes + RP node 999999 (20.0, 100.0); node coords vs F11 PHYS maxabs **0.0**; PHASE_QUAD 21609 (U1, ids 1–21609) and PHASE_TRI 430 (U3, ids 21610–22039) connectivity equals F11 PHYS; DISP (U2/U4) and companion CPE4/CPE3 (`umatelem`) blocks reuse the same connectivity with id offsets (22040–43648, 43649–44078, 44079–65687, 65688–66117); `All_elem`, `umatelem`, `N_LOWER_HOLE`, `N_UPPER_HOLE`, `N_RP` sets identical.
- **Loading/controls**: TAIL identical — Step-1-Hold `*STATIC 1.0,1.0,1.0E-08,1.0` INC=100, BCs `N_LOWER_HOLE DOF1-2=0`, `N_UPPER_HOLE DOF1=0`, `N_RP DOF1=0`, `N_RP DOF2=0.2718` with `*AMPLITUDE CONST_HOLD (0,1,1,1)`; Step-2-Advance `*STATIC, RIKS 0.002,1.0,1.0E-14,0.05,1.0`, `OP=MOD N_RP DOF2=0.2818`; 17 `*EQUATION` blocks identical.
- **UEL**: 4 `*USER ELEMENT` blocks (VARIABLES=18, PROPERTIES=6, data lines `3` for U1/U3 and `1, 2` for U2/U4); four `*UEL PROPERTY` blocks identical (`0.2850, 0.002280, 210.0, 0.30, 1.0e-07, 22039.0`); `*SOLID SECTION` 1.0; `*USER MATERIAL CONSTANTS=3` (210.0, 0.30, 22039.0); `*DEPVAR 20`. External UEL pinned at `CE8D5EDC…` in both cells.
- **State initialization semantics**: same `*INITIAL CONDITIONS, TYPE=SOLUTION` keyword, 22,039 cards, same element ordering, same 18-value layout (quad `[d,d,d,d,h×4,h×4,d,d,deg,h1,0,0]`; tri `[d,d,d,0,h×5,0,0,0,d,d,deg,h1,0,0]`), non-h tokens bit-identical. Frozen UEL consumes exactly SVARS(9..12) on quad JTYPE=1 and SVARS(7..9) (uses SVARS(7)) on tri JTYPE=3; the differing slots are precisely those h slots.
- **Solver-output definitions**: TAIL identical — Step-1 `*OUTPUT, FIELD, FREQUENCY=1` (N_RP U,RF; N_LOWER_HOLE RF; all U; `umatelem` S/MISESERI/MISESAVG/EVOL/SDV), `*NODE PRINT, FREQ=1, NSET=N_RP` U2,RF2; Step-2 `*OUTPUT, FIELD, FREQUENCY=5` with the same set and same NODE PRINT.

## 4. Effective-history operator comparability (F10 vs F11)

**Verdict: single-variable in the intended B operator, comparable** — with one declared caveat.

- Provenance: `generate_f01_f10_inputs.py` (sha256 `C405F631…`) L205–207 assembled an independent orchestrator replica of F11 on PHYS `CB5DA6CB…` with `recip_h = NPZ h_B1_vals` and reproduced the shipped F11 deck **byte-identically** (`13750172…`). L213–219 assembled F10 with the **same** `assemble_coupled_deck` call, same PHYS/`recip_d`/`recip_u`, same controls (`cycle_idx=22`, donor u2 0.27179256, target 0.2818), replacing only `recip_h` by the NPZ `h_B0_vals` verbatim.
- B1 = `factorial_offline.transfer_gp_B1` (parent-max); prior audit reproduced F11 `h_B1_vals` exactly (maxabs 0.0). B0 = orchestrator `transfer_gp_history(limiter_mode='convex_clamp')` output recorded in the F11 NPZ; independent reproduction agrees to ≤2.5e-04 on 3/86,866 GPs (locator tie-break).
- Input contrast measured from the NPZ: B1 > B0 at 85.86% of quad keys and 99.53% of tri keys (85.93% overall); 12,228 keys equal; 1 key lower (−1.84e-05); max Δ +621.84; quad H-sum ratio B0/B1 = 0.8215; tri H-sum ratio 0.6613; tri B0/B1 ratio min 0.2594 / median 0.9207 / max 1.1003; **10/430 tri keys have B0 = B1/3** (the deployed B0 tri-host defect; includes the global tri peak 303.25 → 101.08, 28.07% of tri B1 mass).
- **Caveat**: the contrast is a **production-operator contrast** (B0 as deployed vs B1 parent-max), not limiter-only; the tri-host defect is part of B0 and must be reported with the mandatory quad/tri split.

## 5. Actual F11 numerical execution status — classification

**`F11_DATACHECK_PASSED_SOLVE_NOT_RUN`. F11 has NO completed (or submitted) solve as far as canonical records show.**

- Datacheck **1428701.mmaster02 `P1_F11_DC`**: HPC_JOB_LEDGER.csv row (`SUBMITTED`, classification `STANDING_MODE1_V2_ACCEPTED_ONCE`, verification hash `13750172…`), reservation `RES-M1C3-N2-5D83B37BE6C0-P1_F11_DC`, manifest V3 `5D83B37B…`. Harvested evidence `…/prep_p1_f11/dc_evidence_1428701/`: `.dat` = `ANALYSIS DATACHECK COMPLETE / WITH 12 WARNING MESSAGES` (0 ERROR lines), `.msg` clean, stdout `Abaqus JOB P1_F11_DC COMPLETED`, exec record rc=0, wall 16.0057 s, 0 accepted increments; receipt `50047BAD…` pins deck `13750172…`, UEL `CE8D5EDC…`. Warnings: 6 distorted elements, `*ELEMENT OUTPUT` unsupported on UEL sets (×8), RIKS without NLGEOM, DOF1 inactive on RP (×2).
- **Solve search**: `HPC_JOB_LEDGER.csv` (852 data rows, max id **1428732**) contains only `1428701 P1_F11_DC` for this campaign — no `P1_F11_SOLVE`, no P1_F10/P1_F01 row. `MODE1_EXECUTION_LEDGER.json` has only `CASE3_FACTORIAL_P1_F11::P1_F11::DATACHECK` (count 1) and no solve group; the V2 solve manifest sha `C0FA67C6…` appears in no ledger. `MODE1_BATCH_SUBMISSIONS.json` mentions only `P1_F11_DC`. No F11 solve receipt, exec record, ODB/STA or attempt directory exists in the repo — only solve manifests/PBS templates.
- Current F11 solve manifest `…/prep_p1_f11/final_runtime_v2/P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json` (13,201 B, sha `C0FA67C607577104EF401C67A2ED943BC05B2C8BB726CB256498C7BC8D27B1F0`): `submission_authorized=false`, `datacheck_authorized=false`, `solve_authorized=false`; supersedes `B0E0B33F…`; requires a **fresh Decision A**; `runtime_binding.producer` is a **proposed, not deployed** insert. Pins PBS template `BD25E6CC…` (placeholder form); the substituted PBS on disk is `1F0C13CA…` with `EXPECTED_SOLVE_MANIFEST_SHA256=C0FA67C6…`.

## 6. F00→F01 preserved as confounded / noncausal

Kept explicitly as **CONFOUNDED** (ORCH44-A2-01/A2-04): F00 (consumed, Hold RF2 0.036443 kN, −92.03% vs donor) → F01 changes h-tokens only, but the 611 tri tokens change by a uniform **×3** (ht/3 → ht) because B0's tri branch averages a single-GP dict with missing GP2/GP3 defaulting to 0 — a B0 operator defect fix, not the limiter distinction. Hence `EB_at_A0 = Y01 − Y00` must **not** be cited as limiter causal evidence, and a nominally complete 2×2 is **not** a balanced factorial design. No F00/F01 file was touched or re-run here.

## 7. Finite minimal experiment proposal

**Minimum additional factorial cell**: F10 (A1B0), already manifest-ready.
**Minimum remaining matched-pair execution = THREE launches** (estimate only, NOT an authorization; assuming no additional qualification job):

| # | Job id | Cell | Kind | Deck SHA-256 | UEL SHA-256 | Precondition | Envelope |
|---|---|---|---|---|---|---|---|
| 1 | `P1_F11_SOLVE` | F11 (A1B1) | forward solve | `13750172…` | `CE8D5EDC…` | DC PASS 1428701 / receipt `50047BAD…` | 1 CPU, 16 GB, ≤2 h, `entry_imfdfkmq`, serial, 1 submission, 0 retries |
| 2 | `P1_F10_DC` | F10 (A1B0) | datacheck | `5BDD4AF7…` | `CE8D5EDC…` | none beyond its own fresh Decision A | same envelope (DC wall ~16–23 s observed for peers) |
| 3 | `P1_F10_SOLVE` | F10 (A1B0) | forward solve | `5BDD4AF7…` | `CE8D5EDC…` | `P1_F10_DC` PASS on identical hashes | same envelope |

- `P1_F11_SOLVE`: manifest-ready (V2, `C0FA67C6…`), `submission_authorized=false` → fresh Decision A + deployed guarded binding producer required.
- `P1_F10_DC` / `P1_F10_SOLVE`: **no Decision-A manifest, PBS script or staging exists** for F10 yet — only the deck + NPZ. An envelope must be prepared by a separately authorized step.
- **Not included / not proposed**: F01 (1 DC + 1 solve; would complete the nominal 2×2 but `EB_at_A0` is confounded; optional only under a separate Decision A), F01b (defect-free limiter-only estimand), F10b/F11b (T-balanced arm, not justified), any expanded full-factorial campaign.

## 8. Expected discriminating numerical result (pre-registered)

Primary endpoint: **Step-1-Hold terminal RF2 at matched u2 = 0.2718 mm**; gate = donor 0.4573776 kN ±5% → **[0.434509, 0.480247] kN** (half-width 0.0459 kN; unchanged). Reference: Y00 = 0.036443 kN (deficit 0.4209 kN). Estimand: `EB_at_A1 = Y11 − Y10`. Directional expectation from inputs: B1 ≥ B0 on 85.9% of GP slots and higher H-sum (+21.7% quad, +51.2% tri) → under the frozen UEL's `(E_GC/E_L0 + 2·HIST)·N⊗N` coupling, expected sign **EB_at_A1 ≥ 0**.

| Y10 = F10 (A1B0) | Y11 = F11 (A1B1) | EB_at_A1 | Leading interpretation |
|---|---|---|---|
| collapsed (≈0.036–0.10 kN) | **inside gate** | large positive ≈ +0.33…+0.44 kN (7–10× gate half-width) | History operator B sufficient to flip the hold outcome at A1; B0 representation reproduces collapse. Does not by itself prove the limiter effect. |
| inside gate | inside gate | ≤ gate half-width (~0.046 kN), non-discriminating | Neither operator collapses on remeshed geometry; F00 collapse is an A0-configuration or shared-mechanism property; `EA_at_B0 = Y10 − Y00` large positive. |
| collapsed | collapsed | small vs 0.42 kN collapse depth | Neither factor alone explains collapse → shared/operator-independent mechanism; no causal attribution to B. |
| inside gate | collapsed | large negative | Falsifies the monotone-history-stiffening expectation; report as falsification. |

Secondary endpoints: hold/advance accepted increments, terminal RF2/U2/LPF, cutbacks, UEL energy balance from ODB fields (`E_fr` explosion ~4.6 kNmm = pre-registered FAIL signature; else label PROXY), within-cell healing and crack-front metrics (d ≥ 0.5/0.9/0.95/0.99), mandatory quad/tri split, tri-host defect accounting (10/430 keys, both ht and ht/3). Completeness: the contrast is complete and stops once both Y10 and Y11 exist as qualified solves with receipts (or one is formally INVALID/INCOMPLETE_DIAGNOSTIC). Gate outcomes gate interpretation only.

## 9. Stop conditions

1. Any deck/UEL hash mismatch vs pinned identities → cell INVALID, do not launch.
2. Datacheck FAIL (any ERROR / rc ≠ 0) → invalid, do not launch solve; no substitution from another cell's DC.
3. Solver failure / cutback exhaustion / DOF3 divergence / time limit → `INCOMPLETE_DIAGNOSTIC`, never physical evidence; stop.
4. Once the three launches have terminal states + receipts → finite experiment COMPLETE; stop (no F01/F01b/F10b/F11b without a new approved operation + Decision A).
5. F11 gate fail → still complete the pair (contrast is Y11 − Y10 regardless of gate); then stop.
6. No re-runs, no retries, max 1 submission per job.
7. No launch without a fresh Decision-A envelope (this proposal is not an authorization).
8. Any fail-closed staging/guard/precondition mismatch → stop; do not bypass or re-stage ad hoc.

## 10. What remains unqualified / limitations

- **No authorization**: F10 DC and F10 solve are NOT_AUTHORIZED; F11 solve needs a fresh Decision A; new PBS = 0.
- **F11 solve route not deployed end-to-end**: V2 guarded binding producer is proposed, not deployed; depends on the Agent-3 production-controller correction (ORCH44-A4-09); PBS template/substituted hash convention needs deployment-step verification.
- **F10 envelope absent**: no manifest/PBS/staging for F10.
- **No P1 solve has ever run**: per-solve walltime unvalidated; guarded ODB extraction path (energies, SDV1 healing, crack front) unexercised.
- **Effective-history comparability** rests on UEL source reading + deck parse + datacheck, not a runtime trace; the tri SVARS(7)=D_AVG re-read question at KSTEP=1/KINC=1 is unresolved offline (shared by all cells, not a between-cell confound).
- **Donor state is TRIAL-PROXY** (C21 Step-2-Advance inc7 frame i=2; SDV2 terminal frame, element-mean == SDV16_mean), never committed history.
- **F10 B0 array** is NPZ verbatim (3/86,866 GPs differ 1e-4…2.5e-4 from independent reproduction; deck print precision ~4.4e-5 maxabs); the deck bytes (`5BDD4AF7…`) are authoritative.
- **EB_at_A1 is a production-operator contrast**, not limiter-only (B0 tri-host defect at 10/430 tri GP slots, 28.07% of tri B1 mass, incl. global tri peak).
- **F00→F01 remains confounded**; full clean EA/EB/EAB not interpretable from the nominal 4 cells.
- Contrasts are single unreplicated cells: descriptive only, no inference.

## 11. Files, hashes

New files written by this operation (nothing else modified):

- `results/validation/case3_orchestration/agent2_factorial/P1_F10_F11_MINIMAL_MATCHED_CONTRAST_PROPOSAL.json` — 38,324 B, sha256 `44E1D6FCE1051F45DB297964BAB04591A121285C05EA111A68924B2CA155753D` (JSON parsed and validated; 18 top-level sections).
- `results/validation/case3_orchestration/agent2_factorial/P1_F10_F11_MINIMAL_MATCHED_CONTRAST_REPORT.md` — this file (its own sha256 is reported in the operation hand-back).

Prior agent2 records (rehashed, unchanged): `F00_COMPARABILITY_AUDIT.json` `BD443023…`, `FACTORIAL_DEFINITIONS.json` `8B51F1A9…`, `F01_F10_PREPARATION_RECORD.json` `3128C0DD…`, `EFFECTIVE_HISTORY_COMPARABILITY_AUDIT.json` `17B9D7FF…`, `P1_FACTORIAL_EFFECTIVE_HISTORY_COMPARABILITY_ADDENDUM.json` `4C4E55ED…`, `COMPARISON_TODAY.json` `BE895678…`, `generate_f01_f10_inputs.py` `C405F631…`, `semantic_diff_F11_vs_F10.txt` `095107A2…`, `semantic_diff_F00_vs_F01.txt` `935DC8F0…`.

PBS consumed by this operation: **0**. Commit: none. PAD publication: none.
