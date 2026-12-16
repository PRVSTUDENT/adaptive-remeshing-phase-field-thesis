# Evidence Sources & Verification Manifest (`cross_benchmark_resolution_v2`)

## 1. Preserved Baselines & Constraints
- **Case 3 B45K RIKS**: `1429182.mmaster02` actively RUNNING (`R`, `mnode098`, `00:53:55` walltime at latest check). Untouched.
- **RC03 V4 R3 Stage-1 DC**: `1429183.mmaster02` (`Exit_status=0`). Preserved.
- **Frozen Production UEL**: `models/pandey_kumar_mode1/327_c3_b45k_riks_prep/f42_mixed_uel.for` (`CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`). Untouched.
- **Preserved `EXP_V4`**: `models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v4.for` (`69C6F15BE9C9D6DD13BC79AD3C0C8A90BBFC74660897EFE4863EDD8E8C1655B4`). Untouched.
- **Protected Artifacts**: Job `1424916`, Method A `F1852`, `H15`, `HOLD_AT_V3`, registered tolerances (`1e-7` bounds & no-healing, `±5%` continuity, `1e-7 kN*mm` energy balance), internal-reference-only policy.

## 2. Core Implementation & Forensics Artifacts
| Component | Path | SHA-256 (Upper) |
| --- | --- | --- |
| `EXP_V5` Shared UEL | `models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v5.for` | `457CBAA00A8D8FC8465A9A8ADA605F69DF410280DA2F9369FC7AB52B565A3E6D` |
| `EXP_V5` Embedded Anchor | `IA6_ANCHOR` inside `f42_mixed_uel_committed_obstacle_exp_v5.for` | `71DCF4ADAD5A6AC3741A7A3845F27B050FBC5D6F3AEDA7164C314E3F76B6B96B` |
| Resolved Acceptance Gate V2 | `results/validation/cross_benchmark_resolution_v2/shared_acceptance_gate_v2_resolved.py` | `C4931481BF61D63DF63A78E6DCF8381BB1302FF528DEA4A15E9993E7517582EA` |
| Conforming 2:1 Refiner (`FIX-13`) | `results/validation/cross_benchmark_resolution_v2/donor_space_refiner_v2.py` | `D2BB3B02B625802C768D9C3578E27908E4FD88934C08FA28846C3E06EAF0DD16` |
| Shared Deck & Package Builder V2 | `results/validation/cross_benchmark_resolution_v2/shared_deck_and_pkg_builder_v2.py` | `26D5983628AF6E8891963204A3C066DBF243CE7A93446276BF6959093DBB18AC` |
| Deep ODB Forensics Report | `results/validation/cross_benchmark_resolution_v2/c1_c2_c4_deep_forensics_report.json` | `3BA505D85D548B260AD05D013090FCDF6B0E6CFDB1DD9E8138D6711E68D475BF` |

## 3. Publication Figures (`results/validation/cross_benchmark_resolution_v2/figures/`)
| Figure | Scope | SHA-256 (Upper) |
| --- | --- | --- |
| `fig01_c1_slit_defect_and_ablation.png` | Case 1 welded slit (`1429176` vs `1429164`), 2x2 ablation, `FIX-13` zero-weld zoom | `750D252AF5CB5AB8B24FB470565057512FDAD88ECE17C9BE9E7E6DE909FD0015` |
| `fig02_c1_c2_c4_fix13_meshes.png` | Cases 1, 2, and 4 donor vs conforming 2:1 `FIX-13` zoom (`100%` continuum certified) | `13D3F28E1C028748F164BF3F5354861354004E9BA00A921439F083B6ABF6B521` |
| `fig03_c2_healing_history_and_map.png` | Case 2 `1429165`/`1429179` R-u curve, chronological healing, terminal damage map | `BA55A43625A28F015403D23FFA89186B0D48C1AA850E1214621A60AE730004D6` |
| `fig04_c4_ligaments_372_vs_373.png` | Case 4 `1429163` Fr211/Fr372 damage, `h1-h2` tearing (`eid 642`/`NODE 10789`), Fr124 healing onset | `4D7A506971122C1C9221F6612C95951BFB5BC4F862F59F865F12B93C50FC30B7` |

## 4. Extracted Heavy ODB Bundles (Stored Locally Outside Git)
Stored in conversation scratch `extracted_bundles/`: `case1_bundle.json.gz`, `case2_bundle.json.gz`, `case4_bundle.json.gz`, `umatelem_topos.json.gz` (never committed; excluded per repository size rules).
