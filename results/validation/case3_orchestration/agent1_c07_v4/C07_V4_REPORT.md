# C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4 — Agent 1 report

**Operation** `C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4` (offline only, 0 PBS, no SSH/Abaqus/datacheck/solve/commit).

## Immutable inputs (verified unchanged)

| artifact | SHA-256 | match |
|---|---|---|
| C06 terminal state JSON | `F89A7FA1DFC25F9387017617FCD6EDD02495E08B086044D26F9A499A3FF67FBE` | True |
| immutable C07 deck | `684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366` | True |
| C07 PHYS mesh | `0BE1B66C77EA92E0A6707DA0BF8880A5F3F01F88069893051032781105ADD64F` | True |
| frozen UEL | `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` | True |
| orchestrator 290 | `18491F569BEC8DCB488816622FBB6886666533548DE06A2A4A957C2F6F414DC1` | True |
| v3 candidate C43DFCFB... | `C43DFCFBB3C6BAA05F5F029321DFC7678EBDBD55CDAA0499A6276E1F2DF31535` | True |

## Headline results

* Baseline registered audit fails: M1 min -0.08148702 (5257 viol), M3 min -0.04019175 (21615 viol), M4 min -0.01549658 (133 viol), M5 min -0.0794217, M6 min -0.01549658, M7 min -0.0794217; M2 passes (min -1.24e-10, 0 viol).
* Constrained projection (min-max nodal inflation, LP) achieves **0 violations on M1..M7** (min delta -6.55e-11) and on dense5 (-8.95032e-11/0 viol) and dense9 (-9.75547e-11/0 viol).
* Artificial inflation (honest): max nodal +0.109384; 8 nodes >0.10, 198 >0.05, 900 >0.01, 12317 raised; area-weighted total 1.473840 mm^2; fracture functional 0.117911 -> 0.124307 kN*mm (+5.425% of baseline, +5.175% of recorded donor terminal E_fracture).
* Continuum qualification: 21x21 local refinement of critical elements still dips to -0.00137 (V4_Linf) -> finite-sample certification only; exact continuum-wide 1e-7 is NOT established.
* Triangle 16256: authenticated same-material-side H = 84.183139801025 MPa (donor quad 11937); aligned rule changes exactly 1/397 triangles.
* Frozen UEL caveat: cold start reads only H (quads SVARS 9..12; triangles SVARS 7,8,9 consumed at KPT=1=SVARS 7); damage SVARS are overwritten -> candidate is solver-behaviour-equivalent to the v3 triangle-corrected candidate.
* New candidate deck (PREPARED_ONLY, no datacheck/solve): `results/validation/case3_orchestration/agent1_c07_v4/C07_V4_CANDIDATE/PK_METHOD_C_CASE3_CYCLE7_V4_CONSTRAINED_CANDIDATE.inp` SHA-256 `FA1C119DB647D75FE90DE84558E77836DC4B7B964022D4E9FDDCE1455A747DC0`.

## Deliverable files (this operation)

See `C07_V4_ARTIFACT_MANIFEST.json` for the complete path/SHA-256 list.
