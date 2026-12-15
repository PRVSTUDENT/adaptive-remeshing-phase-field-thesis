# C07_COMMON_COORDINATE_IRREVERSIBILITY_AND_LOCAL_HISTORY_CLOSURE_V3 — Agent 1 report

**Operation ID** `C07_COMMON_COORDINATE_IRREVERSIBILITY_AND_LOCAL_HISTORY_CLOSURE_V3` (P0, from
`HND-C22R-ORCH46-20261215-001`, findings ORCH46-A1-04..12, `next_targeted_transfer_operation`,
`hold_architecture_decision`, `parallel_assignment_dispatch[AGENT_01]`).
**Executor** AGENT_1 · **PBS this operation 0** · offline only · no SSH / Abaqus / production edit / commit / PAD.
**Immutable inputs untouched and verified at the recorded digests**

| artefact | SHA-256 |
|---|---|
| C06 terminal donor state `C06_terminal_state.json` | `F89A7FA1DFC25F9387017617FCD6EDD02495E08B086044D26F9A499A3FF67FBE` |
| immutable C07 receiver deck `PK_METHOD_C_CASE3_CYCLE7.inp` | `684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366` |
| C07 PHYS mesh `PK_METHOD_C_CASE3_CYCLE7_PHYS.inp` | `0BE1B66C77EA92E0A6707DA0BF8880A5F3F01F88069893051032781105ADD64F` |
| frozen UEL `f42_mixed_uel.for` | `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` |
| orchestrator `290_method_c_case3/case3_single_job_orchestrator.py` | `18491F569BEC8DCB488816622FBB6886666533548DE06A2A4A957C2F6F414DC1` |

The instrumented transfer re-implementation in this operation regenerates all **49 005 lines** of the
immutable deck's `*INITIAL CONDITIONS, TYPE=SOLUTION` block **byte-identically**
(`C07_COMMON_COORDINATE_FE_DAMAGE_AUDIT.json → ic_regeneration_byte_identical = true`), which authenticates
that the audited operator is exactly the accepted C06→C07 transfer.

## Deliverables (new files, old ones preserved)

| file | SHA-256 |
|---|---|
| `C07_CANONICAL_REGISTERED_ACCEPTANCE_DEFINITIONS.json` | `888B99A31B73C73FE360C789D7CE3011FD5BC0E743F667CA65B5BD01147260FD` |
| `C07_COMMON_COORDINATE_FE_DAMAGE_AUDIT.json` | `4E69F907B7AC61B06AE95265A4DB6FFEEBF8360B59D291E112348E0AAE17AC92` |
| `C07_GP_HISTORY_PROJECTION_DECOMPOSITION.json` | `7592B4EDFA090E8F1E00814610AFEC23A09C660200A06A093015ED268ABB2799` |
| `C07_GP_HISTORY_PROJECTION_DECOMPOSITION.csv.gz` (64 149 rows, per-point table) | `1462648F0B63FABB5A605FD148E127A33CC61ED950CE8A09C55CC85F8B92B02C` |
| `C07_GP_HISTORY_SERIALIZED_BOUNDARY_CHECK.json` | `BC5DAC9CA8B169A8634988959556BF557FE490C62F46CB6C7B23887E8B9800A5` |
| `C07_TRIANGLE_16256_LOCAL_MAPPING_AUDIT.json` | `2CDE3F0FF56D977F4D9BBE297B255FE770D3C22383CA2DBDD656024D2BE367D8` |
| `C07_HOLD_OBSERVABLES_FOR_AGENT6.json` | `372A37C5729AA9BFDAF02BFC821DF04C4C352F1635912D3DB92A3D6C382D4C20` |
| `C07_V3_VERDICT_RECORD.json` | `EFBB590405E5DEB5A057AD2A63C5DAA21A7CD32A3F26246B54CCA17CACC070DC` |
| `C07_CORRECTED_CANDIDATE_16256/PK_METHOD_C_CASE3_CYCLE7_E16256H_CANDIDATE.inp` | `C43DFCFBB3C6BAA05F5F029321DFC7678EBDBD55CDAA0499A6276E1F2DF31535` |
| `verification/c07_common_coordinate_irreversibility_audit_v3.py` | `F1A3BFB6355BF5EA5094121B628F5F40148A0C1995F55507FC5A113BC8A2A935` |
| `verification/c07_history_serialized_boundary_check.py` | `D488B45AE94BC78587CF01BEB84363C5FDD7B79BDBF054D73663E645C071EC7E` |

---

## Item 1 — Canonical registered damage / history acceptance definitions: **PASS (retrieved, nothing invented)**

Retrieved by repository search; each source carries its SHA-256 in
`C07_CANONICAL_REGISTERED_ACCEPTANCE_DEFINITIONS.json`.

**1a. Dimensionless damage irreversibility threshold — `1e-7`, dimensionless (d ∈ [0,1]).**
Comparison `delta_d = d_receiver(x) − d_donor(x) ≥ −1e-7` at identical physical coordinates; violation
`delta_d < −1e-7`. Registered implementations:

* `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/hpc_controller.py`
  (sha `3AF896D4…`) `FROZEN_ACC['common_point_healing_max'] = 1.0e-7` (L83), `['damage_feasibility_tolerance'] = 1.0e-7`
  (L82), gate `L627`.
* `models/pandey_kumar_mode1/305_method_c_case3_stage_l_full_scale/stage_l_full_scale.py` (sha `757A68BD…`)
  `audit_common_point_transfer_irreversibility(..., tol=1.0e-7, wake_threshold=0.05)` L1277-1407 and
  `_eval_fe_field_at_points` L1182-1274. This function defines the **registered sample sets** used in item 2:
  (1) all donor phase nodes, (2) all receiver phase nodes, (3) all receiver Gauss points (Q4 2×2, T3 1-pt
  centroid), (4) 3×3 interior samples (ξ,η ∈ {−0.6,0,0.6}) of every receiver element with max nodal d > 0.05,
  plus 4 barycentric samples per such triangle.
* `scripts/validation/audit_n1_res_1427007_streaming.py` (sha `7EC574B8…`) `common_point_no_healing_vs_donor`
  L201-214, and `scripts/validation/audit_n2_res_g01_to_g05_presolve.py` (sha `862ACAA5…`) L376
  (`common_point_no_healing_tolerance = 1e-7`).

**1b. History projection / bounds criteria (no numeric threshold registered).**

* Non-negativity `H ≥ 0` MPa (H is the UEL driving history, mJ/mm³ = kN/mm² = MPa; frozen UEL
  `f42_mixed_uel.for` L335-347 uses `TWO*HIST` as the phase driving term; `transfer_gp_history` applies
  `max(0,·)`).
* Projection mechanism = `convex_clamp`: `H_limited = max(0, min(max_k H_k, max(min_k H_k, H_raw)))` inside the
  containing donor element's Gauss-point range; **operator property, not a numeric threshold** (violation
  counters are "0 below donor min", "0 above donor max").
* The T3 receiver operator is the arithmetic mean of the containing donor element's GP values (always inside the
  range).

**1c. Separate dimensional history tolerance — `−1e-12` MPa.**
`min over receiver Gauss points of (H_committed(t) − H_committed(t−1)) ≥ −1e-12`; this is the **intra-job**
history monotonicity invariant (`hpc_controller.py` L621; `audit_n1_res_1427007` L403-406;
`docs/validation/METHOD_C_CASE3_PKG312_N2_N3_READINESS_REPORT.md`). It is **not** a cross-mesh transfer or
projection tolerance.

**1d. No numeric MPa tolerance is registered for the receiver-minus-donor history transfer difference.**
Therefore the dimensionless `1e-7` must not be reused as an MPa tolerance and no MPa threshold was invented.
The other `1e-7`/`1e-12` occurrences (kN residuals, kN·mm stationarity, mm MPC error, `hold_u2_err_max_mm`) are
different fields/units and are listed separately in the definitions file. The legacy `stage_c2_2` value
`HEALING_TOLERANCE = 1e-6` (sha `6BE704C9…`) is flagged as a legacy stage specification, not the current gate.

---

## Item 2 — Common-coordinate receiver-vs-donor FE damage audit: **COMPLETED — registered gate FAILS (honest)**

Exact comparison definition (identical to the registered function): continuous FE fields
`d_receiver(x)` (sum of **actual receiver shape functions** × receiver nodal damage) and `d_donor(x)`
(containing donor element of the C06 FE mesh at the **same** physical coordinate, exact Q4 inverse isoparametric
mapping / T3 barycentric, registered `_eval_fe_field_at_points` semantics); `delta_d = d_receiver − d_donor`;
violation `delta_d < −1e-7`. Element-mean/pointwise mixes are **not** used as acceptance quantities.
All 187 770 sample points of the registered sets (251 919 including the informational M8 set) are in-domain
(0 out-of-domain, 0 mapping fallbacks).

| registered sample set | n | min delta_d | violations | worst point (x, y) mm |
|---|---|---|---|---|
| M1 donor phase nodes | 15 084 | **−0.0814870** | 5 257 | 12.9605, 70.1119 (donor node 13297; d_donor 0.9144) |
| M2 receiver phase nodes | 16 364 | −1.238e−10 | **0** | — |
| M3 receiver Q4 Gauss points | 63 752 | −0.0401918 | 21 616 (33.9 %) | 14.1506, 69.5490 (elem 14422 gp 4) |
| M4 receiver T3 integration points | 397 | −0.0154966 | 133 (33.5 %) | 32.9247, 65.2462 (elem 16270) |
| M5 wake interior, quads (3×3) | 75 222 | −0.0794217 | 27 818 | 12.9584, 70.1123 (elem 14017, centre) |
| M6 wake interior, tris (4 bary) | 616 | −0.0154966 | 227 | elem 16270 |
| M7 receiver element centroids | 16 335 | −0.0794217 | 5 472 | 12.9584, 70.1123 (elem 14017) |
| **M1–M7 overall (registered gate)** | — | **−0.0814870** | **60 523** | gate tol 1e−7 → **FAIL** |
| M8 strict-serialized element-mean at GPs (informational, ORCH46-A1-05 diagnostic) | 64 149 | −0.1199835 | 31 452 | — |

Separated by element type: **quads** 21 616 / 63 752 Gauss points violate (max violation magnitude 0.04019,
affected Gauss area 2 155.68 mm² of the 7 240.71 mm² meshed area); **tris** 133 / 397 integration points
(max 0.01550, 28.05 mm²).

Crack-wake localization (M3 quad Gauss points, by geometric region / damage level):

| region | n | min delta_d | violations |
|---|---|---|---|
| R1 x ≤ a₀ = 10 mm (notch/slit plane) | 14 096 | −0.01431 | 3 520 |
| R2 within 3 mm of the notch root (10,70) | 3 261 | −0.03492 | 1 130 |
| R3 crack corridor \|y−70\| ≤ 5 mm, x ≤ 45 mm | 32 281 | **−0.04019** | 11 903 |
| R4 elsewhere | 14 114 | −0.01811 | 5 063 |
| L1 wake core d ≥ 0.5 | 7 387 | −0.04019 | 5 072 |
| L2 damage band 0.05 ≤ d < 0.5 | 25 298 | −0.01431 | 7 057 |
| L3 intact d < 0.05 | 31 067 | −0.00328 | 9 487 |

**Interpretation (no threshold relaxed).** M2 passes to 1.2e−10 because the receiver nodal damage *is* the donor
FE field evaluated at the receiver nodes (transferred consistency, ORCH46-A1-04). Away from the nodes the
receiver bilinear interpolant is not the donor field: the largest undershoots sit in the crack corridor and in
the wake core (worst −0.0402 at a receiver Gauss point, −0.0815 at a donor node). This is the genuine
cross-mesh interpolation error of a fresh C06→C07 mesh (unlike the earlier adaptive cycles whose new nodes lay
on parent edges, where Q4 interpolation is exact along the edge). The registered `1e-7` common-coordinate FE
gate therefore **fails** for this transition; a mesh-objective irreversibility criterion or a dedicated
scientific decision is required from review — this report does not convert the failure into an exception.

Serialization (ORCH46-A1-15): the deck's `%14.7e` element-mean damage differs from the reconstructed value by at
most **4.997e−9**, i.e. ~20× below the 1e−7 tolerance → damage verdicts are unaffected by deck rounding
(margin > 5e−9). The deck does **not** serialize per-node damage (only the element-mean `d_avg` in SVARS 1-4,
13, 14; the phase UEL re-derives d from the nodal DOF and at `KSTEP=1,KINC≤1` reads only the H SVARS 9..12),
so the nodal FE field is the authenticated transfer output that generates the stored element means.

---

## Item 3 — History projection decomposition: **COMPLETED (TRIAL_PROXY preserved)**

64 149 receiver Gauss-point history values (63 752 Q4 + 397 T3). Operator = accepted `convex_clamp`.

| reconstruction region | n | limiter active | max reduction | point-differences > 1e−7 | raw above donor max |
|---|---|---|---|---|---|
| INTERPOLATION (inside donor GP convex hull) | 20 419 | **0** | 5.4e−20 (round-off) | 0 | 0 |
| EXTRAPOLATION (outside donor GP convex hull) | 42 852 | **17 074** | **39.798 MPa** | 6 460 reduced / 6 551 raised | 8 344 |
| TRI_MEAN_OPERATOR (receiver quad GP mapped to a donor triangle) | 878 | 0 | 0 | 0 | 0 |

Clamp reasons: to donor element max 8 344 (all reductions, sum 1 019.69 MPa, max 39.798 MPa), to donor element
min 8 730 (all raises), not active 47 074, **unmapped 1** (element 16256).

* **The largest reductions occur exactly where the raw reconstruction exceeds the containing donor element
  maximum.** Top-1000 reduction points: 1 000/1 000 `CLAMPED_TO_DONOR_ELEMENT_MAX`, 1 000/1 000 in the
  extrapolation region, 0 in the interpolation region. Worst point: element 14877 GP 4 at (12.5585, 69.8004),
  raw 112.872 MPa → clamped to the donor element max 73.074 MPa (Δ = −39.798 MPa).
* All 25 largest reductions are one-sided anti-overshoot clamps of a bilinear GP-shape **extrapolation** beyond
  the containing donor element's own Gauss-point range. Inside the convex hull the weights are non-negative and
  sum to one, so `H_raw` is already inside `[min_k H_k, max_k H_k]` and the limiter never fires.
* **Both fields preserved**: the per-point table (`.csv.gz`) carries `h_raw`, `h_limited`, `h_stored`,
  `donor_gp_min/max`, the clamp reason, the region and the minimum GP weight for every point.
* Raw recomputation cross-check: max |recomputed − recorded `h_raw`| = **2.84e−14 MPa** over 63 271
  weight-based points.
* Area-weight self-check: the Q4 Gauss-point weights sum to 7 240.710663 mm² = the meshed plate area
  (`weight_selfcheck` in the damage-audit JSON).
* **Applied criteria on the parsed stored values**: non-negativity `H ≥ 0` holds at 64 148/64 149 points
  (stored min 0.0, max 229.89977 MPa); the single stored `0.0` is the unmapped element 16256 (item 4).
  Exact-value containment in the containing donor element GP range: 0 violations (0 below min, 0 above max).
  Stored-text containment: 2 431 below / 2 249 above the exact donor range, but all within one formatting ULP
  (max excess 5.0e−6 MPa; only 44/72 exceed 1e−7) → quantisation, not out-of-range history.
* **Explicit discrepancy**: the `%14.7e` deck text quantises H to a half-ULP of up to ~5e−6 MPa at 229.9 MPa,
  which is **5×10⁶ times larger** than the registered −1e−12 MPa monotonicity tolerance. Any future
  stored-text monotonicity test would need a precision-preserving format (e.g. `ES24.16`) and a separate bounded
  release. Reported explicitly, not ignored.
* No numeric MPa transfer tolerance exists to fail (item 1d); the raw-difference distribution is reported as a
  quantified operator effect and TRIAL_PROXY provenance is retained.

---

## Item 4 — Triangle 16256 local mapping audit: **RESOLVED (defect explained; donor value recovered; minimal candidate prepared)**

**Why the history locator reports an unmapped point while element-centroid mapping covers everything.**
Element 16256 = T3 nodes 16099 (10.5017, 69.9744), 15112 (10.5746, 69.9811), 15052 (10.5307, 70.0415);
centroid = T3 integration point **(10.5356598, 69.9990031)** mm; stored `d_avg = 0.98767064`, stored history 0.0.

* The orchestrator's **triangle history branch** (`transfer_gp_history`, L713-728) chooses the donor half-mesh
  from `gpy` alone: `target_bins = bins_u if gpy >= SLIT_Y else bins_l` — no `slit_a0` test. Donor half-mesh:
  5 681 upper (centroid y ≥ 70 − 1e−7) / 9 353 lower.
* The point lies at **x = 10.5357 mm > a₀ = 10 mm**, i.e. beyond the initial notch tip where the material is
  continuous; the triangle also **straddles y = 70** (two nodes below, one above). With `gpy = 69.999003 < 70`
  the locator searched only the lower half-mesh.
* The one donor element that contains the point is **QUAD 11937** (nodes 13929, 13975, 14033, 12458;
  x 10.5317–10.6749, y 69.9530–70.1394; centroid y = **70.02884 ≥ 70**) → classified UPPER and therefore
  excluded. No lower-half donor element contains it: the nearest (quad 12494) has `y_max = 69.974297`, i.e.
  **0.024706 mm below** the point, so its bbox pre-filter fails as well. Result `best_eid = None` → `H = 0.0`.
* The **element-centroid damage mapping** searches the all-element donor bins (both sides) → complete coverage
  (0/16 335 unmapped); the nodal and Q4-Gauss-point history paths use the slit-aware rule (`single side only
  when x ≤ a₀ + 1e−5`) → also complete. The discrepancy ORCH46-A1-13 is therefore a **locator-rule
  inconsistency in the triangle history branch only**.
* **Authenticated same-material-side reconstruction** (accepted T3 operator = mean of the containing donor
  element's GP history values, then `max(0,·)`): donor 11937 GP values
  [64.26981, 184.01311, 49.00307, 39.44657] MPa → **H = 84.18313980102539 MPa**, inside
  [39.44657, 184.01311] MPa (bounded ✓), non-negative ✓. (For transparency: a hypothetical Q4 GP-shape operator
  at the same point would be an extrapolation with min weight −0.374 and give 39.45 MPa after clamping; the
  accepted T3 operator is the mean. The difference is an operator sensitivity, disclosed in the JSON.)
* Damage at the same coordinate maps correctly: `d_receiver = 0.9876706`, `d_donor = 0.9889897`,
  `delta_d = −0.0013190` (part of the item-2 common-coordinate result).
* **Minimality**: re-applying the *aligned* rule (same as nodal / Q4-GP: single side only for x ≤ a₀ + 1e−5)
  to all 397 receiver triangles changes **exactly 1** history value — element 16256 (0.0 → 84.1831 MPa). The
  defect is strictly local.
* Stored `H = 0.0` at an element whose damage is 0.9877 is **not acceptable** (the phase equilibrium during
  Step-1-Hold is driven by `TWO*HIST`, so the element would relax its damage): genuine initialization defect.

**Corrected candidate (prepared only — no datacheck, no execution, no authorization claimed)**
`C07_CORRECTED_CANDIDATE_16256/PK_METHOD_C_CASE3_CYCLE7_E16256H_CANDIDATE.inp`,
SHA-256 `C43DFCFBB3C6BAA05F5F029321DFC7678EBDBD55CDAA0499A6276E1F2DF31535`, 7 163 492 bytes (same size),
**3 lines changed** (IC lines 114186-114188), **6 SVAR values** changed: element 16256 T3 history slots
SVARS(5..9) and SVARS(16) `0.0 → 8.4183140e+01`. The formatter reproduces every untouched original line
exactly; the immutable deck and its consumed datacheck (1428732) are preserved untouched.

---

## Item 5 — Hold observables for Agent 6: **DELIVERED** (`C07_HOLD_OBSERVABLES_FOR_AGENT6.json`)

Donor reference (C06, job 1428721.mmaster02, Step-2 inc 269, frame 54, LPF 1.00, "THE ANALYSIS HAS COMPLETED
SUCCESSFULLY", 269 accepted increments / 29 cutbacks, donor state sha `F89A7FA1…`):
u₂ = 0.11001029 mm (DAT) / 0.11001 (state extract); **RF2 = 1.7557352 kN** (terminal DAT);
C06 Step-1-Hold terminal RF2 = 1.8783151 kN; C05 terminal RF2 = 1.9194119 kN (accepted C06 continuity
deviation −2.1411 %); energies `E_elastic 0.09657447`, `E_fracture 0.12359148`, `E_total 0.22016595` kN·mm;
`max_damage 1.0`, `max_history 229.899765 MPa`, crack tip (32.224945, 65.763954) mm; counts 15 085 u / 15 085 d
/ 59 071 h.

Mandatory hold observables (O1–O8), each with the registered constant, source SHA and pass definition:

1. **O1 force continuity** — `FROZEN_ACC['hold_force_rel_pct_max'] = 5.0`;
   `rel_pct = 100·(RF2_hold_C07 − RF2_donor)/RF2_donor`, PASS iff |rel_pct| ≤ 5.
   Primary reference (accepted C06 convention: receiver hold vs donor terminal at the same prescribed u₂):
   **1.7557352 kN → band [1.66794844, 1.84352196] kN** (±0.08778676 kN). Secondary reference (C06's own hold,
   1.8783151 kN) → band [1.78439935, 1.97223086] kN. Expected hold value ≈ 1.7557 kN.
2. **O2 displacement** — |u₂(N_RP) − 0.1100| ≤ 1.0e−6 mm.
3. **O3 energy continuity** — NOT a frozen numeric gate (FROZEN_ACC has none; `CASE3_ENERGY_01` is OPEN /
   observational). Report `E_elastic, E_fracture, E_total` from `uel_energy_balance.csv` with
   `delta_pct = 100(E_hold − E_donor_terminal)/E_donor_terminal`; donor references above; ±5 % band on E_total
   only as an evidence form ([0.20915765, 0.23117425] kN·mm).
4. **O4 damage at hold** — committed-d monotonicity (d_hold − d_initial ≥ −1e−7) and common-coordinate FE
   damage vs the C06 donor terminal state at the registered sample sets ≥ −1e−7; bounds d ∈ [0,1];
   feasibility ≤ 1e−7. Expected: d_min ≥ 3.056193e−8, d_max ≤ 1.0.
5. **O5 history at hold** — H ≥ 0; intra-job `min(H(t) − H(t−1)) ≥ −1e−12 MPa`; expected terminal
   H_min ≥ 1.116e−11 MPa, H_max ≤ 229.899765 MPa; with the precision warning (deck text ULP 5e−6 MPa ≫ 1e−12)
   and the TRIAL_PROXY label.
6. **O6 residuals/completion** — the 7 frozen residuals (stationarity/φ ≤ 1e−6 kN·mm; free/Dirichlet/RP ≤ 1e−7
   kN; MPC ≤ 1e−12 mm; feasibility ≤ 1e−7) plus STA completion, no `*ERROR`, increments/cutbacks.
7. **O7 coverage** — 100 % commit and GP coverage (16 335 elements, 63 752 + 397 GPs, 16 364 phase nodes).
8. **O8 pre-advancement enforcement** — a failed actual hold must block forward advancement; the immutable
   combined C07 deck has no enforcement point (`C07_HOLD_GATE_FEASIBILITY.json`); Agent 6 owns the architecture.

No competing restart controller was developed here.

---

## Item 6 — Verdicts (immutable deck and corrected candidate)

| classification | verdict |
|---|---|
| Item 1 canonical definitions | **PASS** (retrieved with source SHA-256; no threshold invented or relaxed) |
| Item 2 common-coordinate FE damage audit | **COMPLETED — registered 1e−7 gate FAILS**: min Δ_d = −0.0814870 (donor nodes), −0.0401918 (quad Gauss points), −0.0154966 (tri points), 60 523 violations; nodal transfer consistency passes (0 violations, min −1.2e−10) |
| Item 3 history decomposition | **COMPLETED** — limiter active only in the extrapolation region (17 074/42 852); interpolation region 0; largest reductions all clamped to the donor element max; TRIAL_PROXY retained; stored-text precision discrepancy reported |
| Item 4 triangle 16256 | **RESOLVED** — locator-rule defect (tri history branch halves the donor mesh at y = 70 without the a₀ test); authenticated same-side H = 84.18313980102539 MPa from donor quad 11937; defect is exactly 1 element; minimal candidate prepared |
| Item 5 Agent 6 hold observables | **DELIVERED** |
| **Immutable C07 deck `68489522…`** | **NOT ADMISSIBLE AS-IS — `IMMUTABLE_DECK_HISTORY_INITIALIZATION_FAIL_LOCAL_DEFECT_CONFIRMED`**: stored `H = 0.0 MPa` at element 16256 (d_avg 0.98767064) where the authenticated donor value is 84.1831 MPa; no byte-preserving explanation can qualify it. The damage field also fails the registered common-coordinate 1e−7 gate (non-local, operator-level) |
| **Corrected candidate `C43DFCFB…`** | **PREPARED ONLY — not qualified**: 3 lines / 6 SVAR values changed, immutable deck and its consumed datacheck 1428732 preserved; requires independent review, a datacheck of the changed deck and a separate bounded release (0 PBS in this operation) |

## Remaining blockers and next step

1. **Local history initialization defect in the immutable C07 deck** (element 16256): needs a bounded Decision-A
   release to datacheck and use the corrected candidate; nothing is executed or authorised here.
2. **Full-field damage irreversibility is not satisfiable at 1e−7 by the accepted bilinear transfer** for this
   fresh cross-mesh (min −0.0402 at Gaussian points, −0.0815 at donor nodes). The reviewer must either register a
   mesh-objective irreversibility criterion, accept a documented operator-equivalence statement (which is not
   the current registered contract), or change the transfer operator. Reported as FAIL, not as an exception.
3. **TRIAL_PROXY history provenance** remains; the convex-clamp range result and the byte-identical IC
   regeneration do not promote it. Needs Agents 5/6 on the frozen state ABI.
4. **Deck text precision** (5e−6 MPa ULP vs the registered −1e−12 MPa monotonicity tolerance) blocks any
   stored-text monotonicity verdict; a precision-preserving format would require a separate release.
5. **Hold architecture / pre-advancement enforcement** remains with Agent 6; observables and donor references
   are supplied.
