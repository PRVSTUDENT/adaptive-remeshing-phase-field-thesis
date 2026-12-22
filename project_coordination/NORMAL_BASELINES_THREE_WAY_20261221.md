# Normal vs Method A vs Method C — Three-Way Comparison (21 December 2026)

Supersedes `NORMAL_BASELINES_THREE_WAY_20261219.md` (historical; preserved).
Machine-readable twin: `NORMAL_BASELINES_THREE_WAY_20261221.json`.

**Model (this table):** commandcode-deepseek-v4.1-flash (coordinator, sole writer).
Prior artifacts: 1430273 harvest/confirmation and its figure were produced by the
supervisor takeover commit `f9e1dfade`; harvest script labels vary per run and are
stated in each source file. Read-only audits in this session: Glyph Cluster and
Crux-alpha. **Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1`: OPEN.**

Severance rule used throughout: terminal RF2 <= 5% of peak RF2. All curves start at
(0, 0). Peak/terminal values come from `normal_baseline_dat_curve.py` over accepted
increments cross-checked against STA, and are reproducible from the committed CSVs.

## Summary table

| Case | Workflow (PBS) | Status | Peak RF2 kN @ u2 mm | Terminal RF2 kN @ u2 mm | Term/peak | Phys. elements | Path / topology (SDV1>=0.5) | Single-solve wall | Rejected/DC/transfer cost |
|---|---|---|---:|---:|---:|---:|---|---:|---|
| 1 | Normal R3 `1430160` | complete, severed | 0.79323279 @ 0.0062445714 | 0.0019597322 @ 0.009734 | 0.247% | 30,056 | 1 component, 2,101 el, outer/notch loop | 20,137.5 s | MISSING (not recorded) |
| 1 | Method A R3 `1430211` | complete, severed | 0.81833535 @ 0.006512 | 0.0039016826 @ 0.009734 | 0.477% | 20,193 | 1 component, 934 el, outer/notch loop | 12,191 s | MISSING (DC/timing not harvested) |
| 1 | Method C R2 (donor + C01-C08) | complete, severed | 1.0329588 @ 0.008434 | 0.012029663 @ 0.009734 | 1.16% | 2,906 -> 6,897 | per source topology file | total MISSING | MISSING |
| 2 | Normal R3 36 h `1430228` | complete-with-truncation (Exit 247, watchdog at 35:55:12), severed by rule | 0.54471624 @ 0.0051608363 | 0.0023476205 @ 0.008301737 | 0.431% | 50,024 | 2 components, 1,581 el; geometry not inferred | 35:55:12 | MISSING (not recorded) |
| 2 | Method A R3 `1430215` | complete, severed | 0.60830435 @ 0.0059081429 | 0.00073713403 @ 0.012 | 0.121% | 17,280 | 2 components, notch -> hole | 6,149 s | MISSING |
| 2 | Method C R2 (donor + C01-C08) | C06 gate breach (+/-5% hold RF2); post-breach 3.6% not gate-qualified | 0.63983094 @ 0.0061 | 0.023199412 @ 0.012 | 3.6% | 2,906 -> 3,310 | per source topology file | total MISSING | MISSING |
| 3 | Normal R3 (36 h benchmark abandoned) | NO completed normal run: `1430156` user-stopped at 29 h 09 m; partial peak only | 4.2319109 @ 0.054704788 (partial) | 1.9303782 @ 0.054870985 (partial) | 45.6% of partial peak | 220,566 | not extracted for abandoned run | 29 h 09 m before stop | n/a (abandoned) |
| 3 | Method A R3 168 h `1430273` | **complete, severed** (Exit 0, 09:50:29) | 4.7236657 @ 0.067481301 | 0.0010805383 @ 0.271923 | **0.0229%** | 45,009 | path MISSING: ODB not retrieved (text harvest only) | 35,425.6 s | MISSING (DC `1430270` ran; timing not in harvest) |
| 3 | Method A R3 12 h `1430217` | superseded, wall-limited (Exit 247) | 4.7236657 @ 0.067481301 | 0.87690961 @ 0.2150519 | 18.56% | 45,009 | 2 components, 1,682 el, notch/pin-hole | 42,908.8 s | MISSING |
| 3 | Method C R2 (C01-C06L; C07 failed) | incomplete, unsevered (arrest near hole) | 5.3685537 @ 0.0869221 (C06L) | 0.87114154 @ 0.300 | 20.59% of benchmark peak | 4,671 -> 17,288 | per source topology file | total MISSING | MISSING |
| 4 | Normal R3 36 h `1430043` | truncated at 36 h wall (Exit 247, 35:55:12); 4.605% is at truncation, not full softening | 0.74059965 @ 0.0058325145 | 0.034107752 @ 0.0072864936 | 4.605% | 155,054 | 6 components, 3,089 el; geometry not inferred | 35:55:12 | MISSING |
| 4 | Normal R3 168 h `1430588` | **complete, severed** (Exit 0, 32:38:42) | 0.74059965 @ 0.0058325145 | 0.00081367231 @ 0.010105413 | **0.1099%** | 155,054 | not extracted (ODB retrieval pending) | 32:38:42 | MISSING |
| 4 | Method A R3 `1430218` | **complete, severed** (Exit 0, 05:15:29) | 0.72589966 @ 0.0057239563 | 0.0012048268 @ 0.0125 | **0.166%** | 15,411 | full chain: left edge -> H1 -> H5 -> H3 -> H4 -> H2 -> right edge; 1,392 el, 6 components; H6/H7 untouched | 18,921.8 s | MISSING (rejected attempts not itemised) |
| 4 | Method C R2 (donor + C01-C06 causal) | complete, severed (causal branch) | 0.74828066 @ 0.0056496543 | 0.0019040848 @ 0.0125 | 0.25% | 2,566 -> 8,201 | per source topology file | total MISSING (6,258 s DC+SOLVE incl. rollback) | partial |

## Comparisons that are computable today

| Case | Comparison | Peak error | Normalized L2 | Common interval | Solve-only cost ratio | Basis |
|---|---|---:|---:|---|---:|---|
| 1 | Method A vs Normal | +3.16% | 41.73% | [0, 0.009734] mm | 0.605 | both complete and severed |
| 3 | Method A 168 h vs Method A 12 h | 0.00% (same peak) | n/a | [0, 0.2150519] mm | 35,425.6 / 42,908.8 = 0.826 | longq completes what the 12 h wall-limited run could not: 18.56% -> 0.0229%, Exit 247 -> Exit 0 |
| 3 | Method A 168 h vs Normal partial | +11.62% | not computable | partial only | not computable | Normal benchmark abandoned |
| 4 | Method A vs Method C (internal diagnostic) | +3.08% | 21.25% | [0, 0.0125] mm | not computable | both complete and severed |
| 2, 3 | Method A vs Normal | not computable | not computable | — | — | Case 2 normal is truncated; Case 3 normal abandoned |
| 4 | Method A vs Normal | **-1.98%** (0.725900 vs 0.740600 kN) | pending computation | [0, 0.010105] mm | 18,921.8 / 117,522 = 0.161 | both complete and severed |

## Mandatory disclosures

1. **Case 2 watchdog truncation:** `1430228` is a 36 h PBS kill (Exit 247) at 35:55:12, not a converged completion. Its 0.431% terminal value is a truncation value and must not be read as a measured failure load. `1429992` (12 h, superseded) is preserved.
2. **Case 3 benchmark abandoned:** the normal 36 h run `1430156` was user-stopped at 29 h 09 m per the approved review; there is no completed normal Case 3 curve. Method A `1430273` is the Case 3 reference, with the 12 h `1430217` preserved as a superseded wall-limited run. No case 3 benchmark work is revived here and no coarsening is applied.
3. **Case 4 normal is now complete:** `1430043` was truncated at 36 h (4.605% at truncation), and the authoritative 168 h run `1430588` completed **Exit 0 in 32 h 38 m 42 s**, terminal **0.00081367 kN = 0.110% of peak**, i.e. severed. Its ODB damage topology is still pending retrieval.
4. **Cost including rejected attempts is largely MISSING:** single-solve walltimes exclude remesh generation (Method A F1852 pre-analysis) and remesh/state transfer/offline checks (Method C); rejected-attempt and datacheck timings are not itemised in the harvests. The only case-level ratio quoted is Case 1 solve-only 0.605.
5. **Crack path caveat:** thresholded element-mean `SDV1 >= 0.5` extent is corroborating geometry, not a geometric crack tip or standalone severance proof. Case 3 Method A has no extracted topology (ODB not retrieved); Case 2 and Case 4 normal have topology counts but no inferred geometric path.
6. **Mesh/geometry disclosure:** Method A F1852 polygons differ from Method C coarse polygons by up to 0.09607284 mm (Case 3) and 0.0009607338 mm (Case 4); Case 1 agrees within 1e-7 mm. UEL is `EXP_V5_R3` (`0F864933...`) for Normal and Method A; Method C uses `EXP_V5_R2` (`3DCE168B...`).
7. **Provenance and review:** 1430273 terminal harvest and figure were produced by supervisor takeover `f9e1dfade`; 1430218 and 1430228 confirmations by this lane (`df883ec5c`, `359762c36`). Independent bridge reviews completed: `HND-NORM-C2ACCEPT-QDEL-20261220-001` and `HND-NORM-MAC4-CONFIRM-20261220-001`, both APPROVE/CONTINUE, master OPEN. Notification delivery: login-node PASS, compute-node UNRESOLVED.
8. **No new PBS:** no submission was made for this table; `1430588` continues untouched, `1430587` remains cancelled and is never harvested.
