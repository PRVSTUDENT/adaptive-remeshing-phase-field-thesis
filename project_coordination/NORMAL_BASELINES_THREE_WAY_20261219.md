# Normal vs Method A vs Method C — Three-Way Comparison (19 December 2026)

Generated from `NORMAL_BASELINES_THREE_WAY_20261219.json` (`normal_baseline_three_way_compare.py`).
Error metrics versus Normal are granted **only** when both workflows are declared `complete` over their common monotonic displacement interval (no extrapolation).

- **Model (this session):** Antigravity (Gemini) — harvested `1430217` (Method A C3), verified `1430218` (Method A C4), extracted ODB damage topology for `1430218` and `1430217`, built/tested/submitted Method A C3 `168 h` `longq` resubmission (`DC 1430270` -> `SOLVE 1430273`), and generated this comparison.
- **Prior credits:** Benchmark packages authored earlier by Codex GPT-6 (exact variant not exposed); prior harvests/extractions by `commandcode-deepseek-v4.1-flash`.
- **Master goal (`METHOD_C_NORMAL_BASELINE_RESOLUTION_V1`):** **OPEN**.

## Three-Way Summary Table

| Case | Workflow | Status | Peak RF2 (kN) @ u2 (mm) | Terminal RF2 (kN) @ u2 (mm) | Terminal / Peak | Physical Elements | Single-Solve Wall |
|---|---|---|---:|---:|---:|---:|---:|
| 1 | Normal R3 (`1430160`) | **complete, severed** | `0.79323279` @ `0.0062445714` | `0.0019597322` @ `0.009734` | `0.25%` | `30,056` | `20,137.5 s` (`05:35:41` PBS) |
| 1 | Method A R3 (`1430211`) | **complete, severed** | `0.81833535` @ `0.006512` | `0.0039016826` @ `0.009734` | `0.48%` | `20,193` | `12,191 s` (`03:23:11` PBS) |
| 1 | Method C R2 (`donor+C01–C08`) | **complete, severed** | `1.0329588` @ `0.008434` | `0.012029663` @ `0.009734` | `1.16%` | `2,906 → 6,897` | total cost MISSING (`3,126 s` PBS partial) |
| 2 | Normal R3 12 h (`1429992`) | wall-limited, not severed (superseded) | `0.54471624` @ `0.0051608363` | `0.44907182` @ `0.0055291159` | `82.4%` | `50,024` | `42,911 s` (`11:55:11` PBS) |
| 2 | Normal R3 36 h (`1430228`) | **RUNNING** (`mediumq`, ~11h10m / 36h) | — | — | — | `50,024` | in progress |
| 2 | Method A R3 (`1430215`) | **complete, severed** | `0.60830435` @ `0.0059081429` | `0.00073713403` @ `0.012` | `0.12%` | `17,280` | `6,149 s` (`01:42:29` PBS) |
| 2 | Method C R2 (`donor+C01–C08`) | complete, **C06 gate breach** | `0.63983094` @ `0.0061` | `0.023199412` @ `0.012` | `3.6%` (post-breach) | `2,906 → 3,310` | total cost MISSING |
| 3 | Normal R3 36 h (`1430156`) | **RUNNING** (`mediumq`, ~18h49m / 36h) | prior 12h partial (`1429990`): `4.2319109` @ `0.054704788` | prior partial: `3.7366782` | `88.3%` (partial) | `220,566` | in progress |
| 3 | Method A R3 12 h (`1430217`) | wall-limited (`Exit 247`), not severed (superseded) | `4.7236657` @ `0.067481301` | `0.87690961` @ `0.2150519` | `18.56%` | `45,009` | `42,908.8 s` (`11:55:12` PBS) |
| 3 | Method A R3 168 h (`1430273`) | **QUEUED** (`longq`, 168h; DC `1430270` F/0) | — | — | — | `45,009` | queued |
| 3 | Method C R2 (`C01–C06L`; `C07` failed) | **incomplete, unsevered** (arrested near hole) | `C06L 1430240`: `5.3685537` @ `0.0869221` (`C04`: `3.9832`) | `0.87114154` @ `0.300` | `20.59%` of benchmark peak | `4,671 → 17,288` | total cost MISSING |
| 4 | Normal R3 36 h (`1430043`) | **RUNNING** (`mediumq`, ~19h23m / 36h) | prior 12h partial (`1429968`): `0.74059965` @ `0.0058325145` | prior partial: `0.64994805` | `87.8%` (partial) | `155,054` | in progress |
| 4 | Method A R3 (`1430218`) | **complete, severed** | `0.72589966` @ `0.0057239563` | `0.0012048268` @ `0.0125` | `0.166%` | `15,411` | `18,921.8 s` (`05:15:29` PBS) |
| 4 | Method C R2 (`donor+C01–C06` causal) | **complete, severed** (causal branch) | `0.74828066` @ `0.0056496543` | `0.0019040848` @ `0.0125` | `0.25%` | `2,566 → 8,201` | total cost MISSING (`6,258 s` PBS DC+SOLVE incl. rollback) |

## Quantitative Error Metrics vs Normal Reference

| Case | Comparison | Peak Error vs Normal | Normalized L2 Error | Common Monotonic Interval | Solve-Only Cost Ratio | Status / Gate Basis |
|---|---|---:|---:|---|---:|---|
| 1 | Method A vs Normal | **`+3.16%`** | **`41.73%`** | `[0.0, 0.009734] mm` | **`0.605`** (single solve only) | Both complete & severed |
| 1 | Method C vs Normal | **`+30.22%`** | **`54.44%`** | `[0.0, 0.009734] mm` | MISSING | Both complete & severed |
| 2 | Method A / C vs Normal | not computable | not computable | pending `1430228` (36h) | — | Normal 12h wall-limited; Method C carries C06 gate breach |
| 3 | Method A / C vs Normal | not computable | not computable | pending `1430156` (36h) & `1430273` (168h) | — | Normal 36h running; Method A 12h wall-limited; Method C unsevered |
| 4 | Method A / C vs Normal | not computable | not computable | pending `1430043` (36h) | — | Normal 36h running |

### Internal Diagnostic (Not a Normal-Reference Validation)
- **Case 4 Method C causal branch vs Method A (`1430218`)** (`NORMAL_BASELINES_CASE4_METHODA_VS_METHODC_DIAG_20261219.json`, both complete & severed over `[0.0, 0.0125] mm`): Peak difference **`+3.08%`** (`0.748281` vs `0.725900 kN`), normalized L2 **`21.25%`**. Recorded strictly as an internal mutual diagnostic pending Normal Case 4 36 h (`1430043`) completion.

## Verified ODB Damage Topology Summary (`SDV1 >= 0.5`, shared-edge adjacency)

Consolidated in `NORMAL_BASELINES_DAMAGE_TOPOLOGY_20261219.json`:

| Run | Status | Saved Frame | ODB SHA-256 (prefix) | Visual Elems | Damaged Elems | Components | Boundary Contact Summary |
|---|---|---|---|---:|---:|---:|---|
| Normal C1 (`1430160`) | complete, severed | Step-2 Fr 25 Inc 500 | `36CC37D8...` | `30,056` | `2,101` | `1` | 31 nodes on outer/notch loop |
| Method A C1 (`1430211`) | complete, severed | Step-2 Fr 25 Inc 500 | `2A26DAF4...` | `20,193` | `934` | `1` | 18 nodes on outer/notch loop |
| Method A C2 (`1430215`) | complete, severed | Step-2 Fr 25 Inc 500 | `CD64257A...` | `17,280` | `1,500` | `2` | Notch loop (20, 4) & hole boundary (10, 9): spans notch to hole |
| Method A C3 (`1430217`) | wall-limited (`18.56%`) | Step-2 Fr 51 Inc 1020 | `058A70E8...` | `45,009` | `1,682` | `2` | Comp 0 (1,193 el) bridges notch (3) to central hole (4); Comp 1 (489 el) around lower pin hole (160) |
| Method A C4 (`1430218`) | complete, severed | Step-2 Fr 103 Inc 2043 | `E1C8D709...` | `15,411` | `1,392` | `6` | Complete through-plate chain: outer edge → Hole 1 → Hole 5 → Hole 3 → Hole 4 → Hole 2 → outer edge (lower Holes 6 & 7 untouched) |

## Mandatory Disclosures

1. **UEL formulation disclosure:** Normal benchmarks and Method A reruns use `EXP_V5_R3` (`0F8649330769C1BE515F52684CDD27E36EA668CB244DAB68810298C7ABB24E4A`), a capacity-only revision (`N_CAPACITY=400000`) of `EXP_V5_R2` plus two user-approved source-anchor literal lines; 50-matched-state R2/R3 parity passed (`NORMAL_BASELINES_R3_REGRESSION_1429964.json`). Method C uses `EXP_V5_R2` (`3DCE168B...`). Frozen `CE8D5EDC...` is untouched.
2. **Case 2 Method C C06 force-continuity gate breach:** Cycle C06 jumped `-12.14%` in hold RF2, exceeding the declared `±5%` gate; post-breach severance (`3.6%`) is **not** gate-qualified.
3. **Case 3 Pandey–Kumar paper-peak reproduction remains UNVERIFIED:** Neither fixed-mesh Normal, Method A, nor Method C validates the published paper peak; normalization/thickness and formulation comparability remain unresolved.
4. **Method A F1852 polygon geometry differences:** Unchanged F1852 adapted meshes for Cases 2, 3, and 4 differ from the Method C coarse polygons by up to `0.0009999871`, `0.09607284`, and `0.0009607338 mm` (vertex-to-boundary maxima). Case 1 agrees within `<1e-7 mm`.
5. **Total workflow cost ratios remain MISSING:** Single-solve walltimes exclude F1852 pre-analysis/remesh generation (Method A) and remesh, state-transfer, offline checks, and unattributed donor/preparation overhead (Method C). The Case 1 `0.605` ratio is **single-solve only**.
6. **Superseded wall-limited runs preserved:** Case 2 Normal 12 h (`1429992`, superseded by 36 h `1430228`) and Method A Case 3 12 h (`1430217`, superseded by 168 h `longq` `1430273`) remain preserved as evidence.
7. **Damage topology limits:** Thresholded element-average `SDV1 >= 0.5` extent is corroborating geometry, not a geometric crack tip or standalone proof of structural severance.
8. **Notification delivery:** Login-node Telegram/email preflight passed; compute-node outbound delivery remains `UNRESOLVED`.
9. **Bridge review status:** No guarded bridge review was dispatched in this session; this checkpoint is **not** independently reviewed. Master goal remains **OPEN**.
