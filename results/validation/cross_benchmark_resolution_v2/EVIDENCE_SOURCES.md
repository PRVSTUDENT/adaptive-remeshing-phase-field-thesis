# Evidence Sources & Verification Manifest (`cross_benchmark_resolution_v2`)

## 1. Preserved Baselines & Constraints
- **Case 3 B45K RIKS**: `1429182.mmaster02` actively RUNNING (`R`, `walltime=02:34:15`, `cput=02:25:39`, `cpupercent=97` at `2026-12-16`). Untouched.
- **RC03 V4 R3 Stage-1 DC**: `1429183.mmaster02` (`Exit_status=0`). Preserved.
- **Frozen Production UEL**: `models/pandey_kumar_mode1/327_c3_b45k_riks_prep/f42_mixed_uel.for` (`CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`). Untouched.
- **Preserved `EXP_V4`**: `models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v4.for` (`69C6F15BE9C9D6DD13BC79AD3C0C8A90BBFC74660897EFE4863EDD8E8C1655B4`). Untouched.
- **Protected Artifacts**: Job `1424916`, Method A `F1852`, `H15`, `HOLD_AT_V3`, registered tolerances (`1e-7` bounds & no-healing, `±5%` continuity, `1e-7 kN*mm` energy balance, `1e-7 kN` shared gate mech limit vs `1e-10 kN` earlier Case 3 offline solver reference), internal-reference-only policy. Five-hole diagnostic (`B4F87114...`) explicitly separated from thesis Case 4 seven-hole (`PK_F1726_SEVEN_HOLE_COARSE_PHYS.inp`, `3496327F...`).

## 2. Core Implementation, Reference & Controller Candidate Artifacts (`CBV2-G0-R5`)
| Component | Path | SHA-256 (Upper Raw Bytes) |
| --- | --- | --- |
| `EXP_V5` Shared UEL | `models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v5.for` | `457CBAA00A8D8FC8465A9A8ADA605F69DF410280DA2F9369FC7AB52B565A3E6D` |
| `EXP_V5` Embedded Anchor | `IA6_ANCHOR` inside `f42_mixed_uel_committed_obstacle_exp_v5.for` | `71DCF4ADAD5A6AC3741A7A3845F27B050FBC5D6F3AEDA7164C314E3F76B6B96B` |
| Resolved Acceptance Gate V2 (`G0-R09A` finite check) | `results/validation/cross_benchmark_resolution_v2/shared_acceptance_gate_v2_resolved.py` | `B8271E034C5DE9378A83B504EFE55DF6875B0FBC3BD6829B004E825AE34D7E88` |
| `G0-R09` Mesh & MPC Examples | `results/validation/cross_benchmark_resolution_v2/G0_R09_MESH_INVENTORY_EXAMPLES.json` | `F79CB89C8B7B6DD581A0807D3035CAC6A7EB53FB2B03ADA67A067F44B71FCFB9` |
| Conforming 2:1 Refiner (`FIX-13`) | `results/validation/cross_benchmark_resolution_v2/donor_space_refiner_v2.py` | `FB4BA34B045D5867B0B76E27D8E9C79CDD8C4DB1CC5EAE04387763AD5C89AF10` |
| Shared Deck & Package Builder V2 (`G0` DC `verify-datacheck`) | `results/validation/cross_benchmark_resolution_v2/shared_deck_and_pkg_builder_v2.py` | `A531E07805112181908A50EF4518291E32796591CDE623217236201EE9D0F8E0` |
| `G0` Analytical Reference Script | `results/validation/cross_benchmark_resolution_v2/g0_patch_reference.py` | `E6AD789C3F39F6FDCA5A64D29AA13ADF7D145A1759C9568D974E0796D9E296F3` |
| `G0` Analytical Reference Data | `results/validation/cross_benchmark_resolution_v2/g0_patch_reference.json` | `852AA252BB50E905CEC927BF5BACDFFB4CC55E6E0DA38C1C23599A1B44B9D338` |
| `G0` Measurement Contract JSON (`G0-N01` interp note) | `results/validation/cross_benchmark_resolution_v2/G0_MEASUREMENT_AND_ACCEPTANCE_CONTRACT.json` | `4B76DFA945F76CF54404735A98F23443EC51C6503B6A7830A700E8B8C4977D57` |
| `G0` Measurement Contract MD (`G0-N01` interp note) | `results/validation/cross_benchmark_resolution_v2/G0_MEASUREMENT_AND_ACCEPTANCE_CONTRACT.md` | `0AEE57C4BEF4E578F06F66A475C6EE583E8F8C6BE49F4202C99C0F787CF3B863` |
| `G0-R10A` Offline Producer-Consumer Proof | `results/validation/cross_benchmark_resolution_v2/G0_R10A_PRODUCER_CONSUMER_PROOF.json` | `91A1709A32065157FA1455E9444AF3A75246BBE2D800BA4F3BB0EC19049E0A63` |
| `G0-R11/R12` Production Preflight Integration Proof | `results/validation/cross_benchmark_resolution_v2/G0_R11_R12_PREFLIGHT_INTEGRATION_PROOF.json` | `EFEFAB0EB9EB143AD3CCD0E79AAA171D46D25E86CE97189483790401AB0820A1` |
| `G0-R14` Guarded Transport & Entrypoint Proof | `results/validation/cross_benchmark_resolution_v2/G0_R14_GUARDED_TRANSPORT_PROOF.json` | `97612F2AABC8120E133F59EED63E2960EB838D7EE43BB382C48296649AEB2669` |
| Deep ODB Forensics Report | `results/validation/cross_benchmark_resolution_v2/c1_c2_c4_deep_forensics_report.json` | `3BA505D85D548B260AD05D013090FCDF6B0E6CFDB1DD9E8138D6711E68D475BF` |
| `G0` Stage-1 DC PBS Script | `models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_hanging_patch_q1/dc/submit_PK_EXP5_PATCH_EQ_Q1_DC.pbs` | `9E9C22B31F111CE2A8CB44A0E995040F7A7B2E235C97A3535F25F5F7E45E4FE8` |
| `G0` Stage-1 DC Manifest | `models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_hanging_patch_q1/dc/M1_EXP5_PATCH_EQ_Q1_DC_MANIFEST.json` | `D4A766C47148297480F04C0D837EF163426C9313A1B1AD8BEBE47976005DCFA0` |
| `G0` Stage-2 SOLVE Manifest | `models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_hanging_patch_q1/solve/M1_EXP5_PATCH_EQ_Q1_MANIFEST.json` | `F63F3EA5FDDEB1F075A74E771E204951D4AE5B54E61B5EAEE1620241FCB89DDD` |
| `G0` Candidate Summary (`V7`, 6-file scope) | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/CANDIDATE_SUMMARY.json` | `BB21A0131C961D5DDFAE3FE287E76938BABE1A1C6BF2B763A862E3483E271A0A` |
| `G0` Candidate Trust Root (Isolated) | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/exp_v5_g0_patch_trust_root.py` | `A0B312408B35101F7B6F7A6A8A36EEB87E560B3581E1C052117D1C864DAEDED8` |
| `G0` Candidate Gate (Isolated) | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/mode1_execution_gate.py` | `AE1CE79047AE807E208BEDC7FAA6E31B6C0349374E3AA5DE402734607276E756` |
| `G0` Candidate Preflight (Isolated) | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/preflight_package49_authorization.py` | `6792A8A10C7FAB76713171381F00DFB547AB7EBB8F870E5889EBB52B97B62FE6` |
| `G0` Candidate PS1 Wrapper (Isolated) | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/Submit-Mode1Batch.ps1` | `CFC378BA40C4610888694AE39169F3E97A349BB07F353E221F04DC3A0BF301AE` |
| `G0` Candidate Entrypoint (Isolated) | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/Invoke-Mode1Execution.ps1` | `E82F5850CA6FF545C273516D0C741E7DBA4EE497C4C3B51AAA65735B458EDDA7` |
| `G0` Candidate Guarded SSH (Isolated) | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/Invoke-GuardedSsh.ps1` | `E0C509361BD36278A4A05CC83050D5C659862A24EF5F6238657F6F37F427EBC5` |

## 3. Publication & Review Figures (`results/validation/cross_benchmark_resolution_v2/figures/`)
| Figure | Scope | SHA-256 (Upper Raw Bytes) |
| --- | --- | --- |
| `fig01_c1_slit_defect_and_ablation.png` | Case 1 welded slit (`1429176` vs `1429164`), 2x2 ablation, `FIX-13` zero-weld zoom | `750D252AF5CB5AB8B24FB470565057512FDAD88ECE17C9BE9E7E6DE909FD0015` |
| `fig02_c1_c2_c4_fix13_meshes.png` | Full-res Cases 1, 2, Five-Hole Diagnostic (`not 7-hole`) donor vs `FIX-13` zoom (`100%` certified) | `F1C99069278125E24217A61D95C39CCCFDDB8622053AA1DB60CEAC54AE3BF0F1` |
| `fig02_c1_c2_c4_fix13_meshes_review.png` | Compact inspection copy of `fig02` (`Five-Hole Diagnostic Specimen (not 7-hole)`) | `D295CF269D4726545C191DFB3B59B6A5960CA078694F85BB8BCEB3FFBAF807C7` |
| `fig03_c2_healing_history_and_map.png` | Case 2 `1429165`/`1429179` R-u curve, chronological healing (`y=10^0` baseline note), terminal map | `357727A6CE666D0955BD4BBDEC58805D6E68650CC453854A30A98A3FF941EF14` |
| `fig04_c4_ligaments_372_vs_373.png` | Full-res Five-Hole Diagnostic `1429163` Fr211/Fr372 damage, `h1-h2` tearing, Fr124 healing | `4D7A506971122C1C9221F6612C95951BFB5BC4F862F59F865F12B93C50FC30B7` |
| `fig04_c4_ligaments_372_vs_373_review.png` | Compact (`128 KB`) inspection copy of `fig04` for review transport | `7E6EA71C7211150FC35272DF690B6353C80F93B01550E6A9B5FDC7E280855939` |

## 4. Extracted Heavy ODB Bundles (Stored Locally Outside Git)
Stored in conversation scratch `extracted_bundles/`: `case1_bundle.json.gz`, `case2_bundle.json.gz`, `case4_bundle.json.gz`, `umatelem_topos.json.gz` (never committed; excluded per repository size rules).
