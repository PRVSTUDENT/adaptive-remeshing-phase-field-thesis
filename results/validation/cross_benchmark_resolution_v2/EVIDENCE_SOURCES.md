# Evidence Sources & Verification Manifest (`cross_benchmark_resolution_v2`)

## 1. Preserved Baselines & Constraints
- **Case 3 B45K RIKS**: `1429182.mmaster02` actively RUNNING (`R`, `walltime=01:24:00`, `cput=01:17:47` at `2026-12-16 11:16`). Untouched.
- **RC03 V4 R3 Stage-1 DC**: `1429183.mmaster02` (`Exit_status=0`). Preserved.
- **Frozen Production UEL**: `models/pandey_kumar_mode1/327_c3_b45k_riks_prep/f42_mixed_uel.for` (`CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`). Untouched.
- **Preserved `EXP_V4`**: `models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v4.for` (`69C6F15BE9C9D6DD13BC79AD3C0C8A90BBFC74660897EFE4863EDD8E8C1655B4`). Untouched.
- **Protected Artifacts**: Job `1424916`, Method A `F1852`, `H15`, `HOLD_AT_V3`, registered tolerances (`1e-7` bounds & no-healing, `±5%` continuity, `1e-7 kN*mm` energy balance), internal-reference-only policy.

## 2. Core Implementation, Reference & Controller Candidate Artifacts
| Component | Path | SHA-256 (Upper Raw Bytes) |
| --- | --- | --- |
| `EXP_V5` Shared UEL | `models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v5.for` | `457CBAA00A8D8FC8465A9A8ADA605F69DF410280DA2F9369FC7AB52B565A3E6D` |
| `EXP_V5` Embedded Anchor | `IA6_ANCHOR` inside `f42_mixed_uel_committed_obstacle_exp_v5.for` | `71DCF4ADAD5A6AC3741A7A3845F27B050FBC5D6F3AEDA7164C314E3F76B6B96B` |
| Resolved Acceptance Gate V2 | `results/validation/cross_benchmark_resolution_v2/shared_acceptance_gate_v2_resolved.py` | `18DB1E5CED282484E22F5C64D601DFE5BE48D722850C892B8B38394CDA19D799` |
| Conforming 2:1 Refiner (`FIX-13`) | `results/validation/cross_benchmark_resolution_v2/donor_space_refiner_v2.py` | `FF1880DA6EBC4E66D931B4E1DCDE8225109F08CF4893405626D30F8C8B0EEBE6` |
| Shared Deck & Package Builder V2 | `results/validation/cross_benchmark_resolution_v2/shared_deck_and_pkg_builder_v2.py` | `2EF22A3F13645FC71940C39E8D99B8314A3D0F47C0BB3D6C5D80AAFDB7849601` |
| `G0` Analytical Reference Script | `results/validation/cross_benchmark_resolution_v2/g0_patch_reference.py` | `E6895C03997555B0C076DC262DBAD79788AECFC6E79D453AA3AD706E7DF71970` |
| `G0` Analytical Reference Data | `results/validation/cross_benchmark_resolution_v2/g0_patch_reference.json` | `09EDD01529360A26C5E3B99ACD212769A932F089EEC91BCB5BA4F1A05C6FEEE5` |
| Deep ODB Forensics Report | `results/validation/cross_benchmark_resolution_v2/c1_c2_c4_deep_forensics_report.json` | `3BA505D85D548B260AD05D013090FCDF6B0E6CFDB1DD9E8138D6711E68D475BF` |
| `G0` Candidate Trust Root (Isolated) | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/exp_v5_g0_patch_trust_root.py` | `ED0A11A39F1D7958C32E668BE6F9E548DE91F821D14812C218B60F353503F09F` |
| `G0` Candidate Gate (Isolated) | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/mode1_execution_gate.py` | `5B95A5DF39E9EFB3E58F41646C0D8CC1C563AA7C5EBD75EA231FC47FBCD2111F` |
| `G0` Candidate Preflight (Isolated) | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/preflight_package49_authorization.py` | `8321AB0161ABAB8B9FBA8E53EF1C2E60D0D0C32368190E9C28964473CA5B76ED` |
| `G0` Candidate PS1 Wrapper (Isolated) | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/Submit-Mode1Batch.ps1` | `C74AB1522F0D7D675F2E83B9C50A6455159A930369C3B0C3F723573016E9A1C6` |

## 3. Publication & Review Figures (`results/validation/cross_benchmark_resolution_v2/figures/`)
| Figure | Scope | SHA-256 (Upper Raw Bytes) |
| --- | --- | --- |
| `fig01_c1_slit_defect_and_ablation.png` | Case 1 welded slit (`1429176` vs `1429164`), 2x2 ablation, `FIX-13` zero-weld zoom | `750D252AF5CB5AB8B24FB470565057512FDAD88ECE17C9BE9E7E6DE909FD0015` |
| `fig02_c1_c2_c4_fix13_meshes.png` | Full-res Cases 1, 2, and 4 donor vs conforming 2:1 `FIX-13` zoom (`100%` continuum certified) | `13D3F28E1C028748F164BF3F5354861354004E9BA00A921439F083B6ABF6B521` |
| `fig02_c1_c2_c4_fix13_meshes_review.png` | Compact (`384 KB`) inspection copy of `fig02` for review transport | `A102A2B21B886915FEC34AFC2846EC78307B3BE4EA6C415902E30288591AE9E4` |
| `fig03_c2_healing_history_and_map.png` | Case 2 `1429165`/`1429179` R-u curve, chronological healing (`y=10^0` baseline note), terminal map | `357727A6CE666D0955BD4BBDEC58805D6E68650CC453854A30A98A3FF941EF14` |
| `fig04_c4_ligaments_372_vs_373.png` | Full-res Case 4 `1429163` Fr211/Fr372 damage, `h1-h2` tearing (`eid 642`/`NODE 10789`), Fr124 healing | `4D7A506971122C1C9221F6612C95951BFB5BC4F862F59F865F12B93C50FC30B7` |
| `fig04_c4_ligaments_372_vs_373_review.png` | Compact (`128 KB`) inspection copy of `fig04` for review transport | `7E6EA71C7211150FC35272DF690B6353C80F93B01550E6A9B5FDC7E280855939` |

## 4. Extracted Heavy ODB Bundles (Stored Locally Outside Git)
Stored in conversation scratch `extracted_bundles/`: `case1_bundle.json.gz`, `case2_bundle.json.gz`, `case4_bundle.json.gz`, `umatelem_topos.json.gz` (never committed; excluded per repository size rules).
