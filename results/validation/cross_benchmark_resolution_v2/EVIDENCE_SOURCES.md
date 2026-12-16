# Evidence Sources & Verification Manifest (`cross_benchmark_resolution_v2`)

## 1. Preserved Baselines & Constraints
- **Case 3 B45K RIKS**: `1429182.mmaster02` actively RUNNING (`R`, `walltime=01:56:07`, `cput=01:48:45`, `cpupercent=97` at `2026-12-16 11:50`). Untouched.
- **RC03 V4 R3 Stage-1 DC**: `1429183.mmaster02` (`Exit_status=0`). Preserved.
- **Frozen Production UEL**: `models/pandey_kumar_mode1/327_c3_b45k_riks_prep/f42_mixed_uel.for` (`CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`). Untouched.
- **Preserved `EXP_V4`**: `models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v4.for` (`69C6F15BE9C9D6DD13BC79AD3C0C8A90BBFC74660897EFE4863EDD8E8C1655B4`). Untouched.
- **Protected Artifacts**: Job `1424916`, Method A `F1852`, `H15`, `HOLD_AT_V3`, registered tolerances (`1e-7` bounds & no-healing, `±5%` continuity, `1e-7 kN*mm` energy balance, `1e-7 kN` shared gate mech limit vs `1e-10 kN` earlier Case 3 offline solver reference), internal-reference-only policy. Five-hole diagnostic (`B4F87114...`) explicitly separated from thesis Case 4 seven-hole (`PK_F1726_SEVEN_HOLE_COARSE_PHYS.inp`, `3496327F...`).

## 2. Core Implementation, Reference & Controller Candidate Artifacts (`CBV2-G0-R1`)
| Component | Path | SHA-256 (Upper Raw Bytes) |
| --- | --- | --- |
| `EXP_V5` Shared UEL | `models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v5.for` | `457CBAA00A8D8FC8465A9A8ADA605F69DF410280DA2F9369FC7AB52B565A3E6D` |
| `EXP_V5` Embedded Anchor | `IA6_ANCHOR` inside `f42_mixed_uel_committed_obstacle_exp_v5.for` | `71DCF4ADAD5A6AC3741A7A3845F27B050FBC5D6F3AEDA7164C314E3F76B6B96B` |
| Resolved Acceptance Gate V2 | `results/validation/cross_benchmark_resolution_v2/shared_acceptance_gate_v2_resolved.py` | `982E27E490EF6FD34B373A47B0445DB570ED85252DCA34CD402D3ECF618BA4B9` |
| `G0-R09` Mesh & MPC Examples | `results/validation/cross_benchmark_resolution_v2/G0_R09_MESH_INVENTORY_EXAMPLES.json` | `F79CB89C8B7B6DD581A0807D3035CAC6A7EB53FB2B03ADA67A067F44B71FCFB9` |
| Conforming 2:1 Refiner (`FIX-13`) | `results/validation/cross_benchmark_resolution_v2/donor_space_refiner_v2.py` | `FB4BA34B045D5867B0B76E27D8E9C79CDD8C4DB1CC5EAE04387763AD5C89AF10` |
| Shared Deck & Package Builder V2 | `results/validation/cross_benchmark_resolution_v2/shared_deck_and_pkg_builder_v2.py` | `F4516E7589C41FDF7C4DC18085FBA1EAAFAE1466CF8B8D3E5F505373FEEA776D` |
| `G0` Analytical Reference Script | `results/validation/cross_benchmark_resolution_v2/g0_patch_reference.py` | `E6AD789C3F39F6FDCA5A64D29AA13ADF7D145A1759C9568D974E0796D9E296F3` |
| `G0` Analytical Reference Data | `results/validation/cross_benchmark_resolution_v2/g0_patch_reference.json` | `852AA252BB50E905CEC927BF5BACDFFB4CC55E6E0DA38C1C23599A1B44B9D338` |
| `G0` Measurement Contract JSON | `results/validation/cross_benchmark_resolution_v2/G0_MEASUREMENT_AND_ACCEPTANCE_CONTRACT.json` | `7D2653EEBCB4F9A0CEDF760180AFE54495C87AB8E8192F6859E109FCDEE7DB59` |
| `G0` Measurement Contract MD | `results/validation/cross_benchmark_resolution_v2/G0_MEASUREMENT_AND_ACCEPTANCE_CONTRACT.md` | `CBBC66E46CEBC40F320118F3659B99DC0C2B8DAF62FCAFF0786EB1013C2E5F69` |
| Deep ODB Forensics Report | `results/validation/cross_benchmark_resolution_v2/c1_c2_c4_deep_forensics_report.json` | `3BA505D85D548B260AD05D013090FCDF6B0E6CFDB1DD9E8138D6711E68D475BF` |
| `G0` Candidate Summary | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/CANDIDATE_SUMMARY.json` | `DD5E6135DCD2AE539D3FE5A7FD2D2F74A884C8A517842A4F61B88C7309BE4658` |
| `G0` Candidate Trust Root (Isolated) | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/exp_v5_g0_patch_trust_root.py` | `37ACD34CA1856774EC4C7CA43DABA7A421B9EB0F98F51EFA0FE524136725B888` |
| `G0` Candidate Gate (Isolated) | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/mode1_execution_gate.py` | `EC243300B0D75A09BCAF71094EF284E4818EADB0B408048E1E37333FC080E32B` |
| `G0` Candidate Preflight (Isolated) | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/preflight_package49_authorization.py` | `41DCCFD7768663A9F5C46964D777E8F954137410BE2EAA502CA1EBD54FAE0C85` |
| `G0` Candidate PS1 Wrapper (Isolated) | `results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/Submit-Mode1Batch.ps1` | `1BE821A7013DD7C46D998A3776AAD14A2546DA3683664C678273E289E7EE33B7` |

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
