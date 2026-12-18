# Normal vs Method A vs Method C — partial comparison, 18 December 2026

Generated from `NORMAL_BASELINES_THREE_WAY_20261218_PARTIAL.json` by
`normal_baseline_three_way_compare.py`. Error metrics are granted only to
workflows declared `complete`; the tool computes them over the common monotonic
displacement interval with no extrapolation.

Model: commandcode-deepseek-v4.1-flash executed this comparison. The benchmark
packages were authored earlier by Codex GPT-6.

## Rows

| Case | Workflow | Status | Peak RF2 kN @ u2 mm | Terminal RF2 kN @ u2 mm | Terminal/peak | Physical elements | Wall |
|---|---|---|---:|---:|---:|---:|---:|
| 1 | Normal R3 (1430160) | complete, severed | 0.79323279 @ 0.0062445714 | 0.0019597322 @ 0.009734 | 0.25% | 30,056 | 20,137 s |
| 1 | Method A R3 (1430211) | complete, severed | 0.81833535 @ 0.006512 | 0.0039016826 @ 0.009734 | 0.48% | 20,193 | 12,191 s |
| 1 | Method C R2 donor+C01–C08 | complete | 1.0329588 @ 0.008434 | 0.012029663 @ 0.009734 | 1.16% | 2,906→4,929 | cost MISSING |
| 2 | Normal R3 (1429992) | wall-limited, not severed | 0.54471624 @ 0.0051608363 | 0.44907182 @ 0.0055291159 | 82.4% | 50,024 | 42,911 s |
| 2 | Normal R3 36 h (1430228) | RUNNING | — | — | — | 50,024 | — |
| 2 | Method A R3 (1430215) | complete, severed | 0.60830435 @ 0.0059081429 | 0.00073713403 @ 0.012 | 0.12% | 17,280 | 6,149 s |
| 2 | Method C R2 donor+C01–C08 | complete, C06 gate breach | 0.63983094 @ 0.0061 | 0.023199412 @ 0.012 | 3.6% | 3,310 | cost MISSING |
| 3 | Normal R3 36 h (1430156) | RUNNING | prior 12 h partial 4.2319109 @ 0.054704788 | prior partial 3.7366782 | 88.3% | 220,566 | — |
| 3 | Method A R3 (1430217) | RUNNING | — | — | — | 45,009 | — |
| 3 | Method C R2 | MISSING | — | — | — | — | — |
| 4 | Normal R3 36 h (1430043) | RUNNING | prior 12 h partial 0.74059965 @ 0.0058325145 | prior partial 0.64994805 | 87.8% | 155,054 | — |
| 4 | Method A R3 (1430218) | RUNNING | — | — | — | 15,411 | — |
| 4 | Method C R2 causal branch | complete causal path | 0.74828066 @ 0.0056496543 | 0.0019040848 @ 0.0125 | 0.25% | varies; cost includes abandoned work | — |

## Computed errors versus normal

| Case | Comparison | Peak error | Normalized L2 | Common interval | Cost ratio (solve only) |
|---|---|---:|---:|---|---:|
| 1 | Method A vs normal | **+3.16%** | **41.73%** | 0.0–0.009734 mm | **0.605** |
| 1 | Method C vs normal | **+30.22%** | **54.44%** | 0.0–0.009734 mm | cost MISSING |
| 2 | Method A vs normal | not computable | not computable | normal is wall-limited; strict comparator refuses a non-complete reference | — |
| 2 | Method C vs normal | not computable | not computable | normal is wall-limited; Method C also carries the C06 breach | — |
| 3, 4 | all | not computable | not computable | normal and Method A have no terminal result yet | — |

Case 1 is the only case with two complete workflows on both sides. Method A
reproduces the normal peak to +3.16% but still departs 41.73% in normalized
curve shape; Method C departs far more on both counts (+30.22% peak). The 0.605
cost ratio is **single-solve only** (12,191 s vs 20,137 s) and excludes the
construction of the F1852 adapted mesh, so it must not be read as a total
workflow cost ratio.

## Case 1 damage topology (normal, complete)

Final saved frame is Step-2 frame 25, increment 500 — the same increment as the
last accepted state. Element-average SDV1 >= 0.5 with shared-edge adjacency:
**2,101 damaged elements in one connected component** (2,145 nodes), maximum
element-average damage 1.0. The component shares **31 nodes with the 5.0 mm
outer/notch loop**, so the damage band is rooted at the initial notch.

Damage JSON `7CD1223D...`, contacts JSON `ED26969E...`, ODB `36CC37D8...`.

This is corroborating geometry only. Case 1 severance rests primarily on the
reaction falling to 0.25% of peak.

## Method A Case 2 damage topology (complete)

Same frame convention: Step-2 frame 25, increment 500. Element-average
SDV1 >= 0.5 with shared-edge adjacency gives **1,500 damaged elements in two
thresholded components** (max element-average damage 1.0). Both components
touch the notch loop (20 and 4 shared nodes) **and** the circular hole boundary
(10 and 9 shared nodes), so the damage path spans **notch to hole**. The split
into two components is a thresholding outcome, not evidence of a physical gap.

ODB `CD64257A...` (399,918,192 bytes), damage JSON `D0380342...`, contacts JSON
`ECD3135A...`.

Severance for Method A Case 2 rests primarily on the reaction falling to 0.12%
of peak. Consolidated record: `NORMAL_BASELINES_DAMAGE_TOPOLOGY_20261218.json`.

## Disclosures that must travel with this table

1. **Case 2 Method C C06 force-continuity gate breach.** The cycle-to-cycle
   reaction jump exceeded the declared gate, so post-breach severance is not
   gate-qualified. Its 3.6% terminal/peak ratio cannot be presented as a
   validated severance.
2. **Case 3 Pandey–Kumar paper-peak reproduction remains unverified.** Neither
   the fixed-mesh normal result nor Method C validates the published peak;
   figure normalization/thickness and formulation comparability are unresolved.
   Stiffness scaling must not be equated to validation.
3. **Polygon differences.** Method A Cases 2/3/4 use unchanged F1852 adapted
   meshes whose boundaries differ from the Method C polygons by up to
   0.0009999871 / 0.09607284 / 0.0009607330 mm (vertex-to-boundary). These are
   not exact geometric matches.
4. **UEL disclosure.** Normal and Method A use EXP_V5_R3 `0F864933...`, which is
   capacity-only relative to R2 plus two authorized source-anchor literals;
   R2/R3 50-state parity passed. Method C is R2. Formulation is identical.
5. **Cost ratios are absent.** No complete accounting exists for remesh,
   transfer, rejected attempts or abandoned branches. The wall seconds shown are
   single-solve figures and must not be presented as total workflow cost.
6. **Case 2 normal is superseded.** The 12 h wall-limited run 1429992 is retained
   as evidence but the identical-deck 36 h run 1430228 is the current attempt.
7. **Damage extraction limits.** Thresholded element-average SDV1 extent is not a
   geometric crack tip. Node contact with a boundary loop is not proof of a
   connected crack from the notch or of structural severance.
