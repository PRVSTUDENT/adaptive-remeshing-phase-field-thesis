# Method C Case 3 (`1427382` Lineage) Option-A Production Abaqus `*STATIC` Displacement-Control Qualification Report (`1427503.mmaster02`)

**Date:** 2026-12-10  
**Task:** `METHOD-C-CASE3-1427382-DC-OPT-A-20261210`  
**Master Goal:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`)  
**PBS Job:** `1427503.mmaster02` (`M1_MC_C3_N3_EARLY_R1_DC_QUAL`, submitted via `-q entry_imfdfkmq` and routed by scheduler to `queue = normal_imfdfkmq` per `qstat_1427503.txt`, Host `mnode099/2`, `ncpus = 1`, `mem = 16 gb`, `Exit_status = 0`, `cput = 00:01:32`, `walltime = 00:04:10`, `mem_used = 878,976 kb`, cumulative PBS submissions `134 -> 135`)  
**Datacheck Predecessor:** `1427495.mmaster02` (`N2_DATACHECK_RECEIPT.json` `0EAFA540...`; independent scientific release `HND-METHODC-CASE3-1427495-DC-RELEASE-20261210-001` `APPROVE / CONTINUE / OPEN`, `32DCF828...`)  

---

## 1. Executive Summary

Option-A serial production Abaqus `*STATIC` displacement-control qualification job **`1427503.mmaster02`** (`mode1-case3-methodc-incr-u-v1`, frozen `PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp` `46C39C5F...`, frozen `INCR_U` UEL `f42_mixed_uel_v3_r2_incr_u.for` `244B5A2C...`) completed with **`Exit_status = 0`**, **`0` error messages**, **`12` accepted increments (`Step-1-Hold` Inc 1 + `Step-2-Advance` Incs 1–11 reaching `StepTime = 1.00`, physical `U2 = 0.045636140991636376 mm`)**, **`1` automatic cutback** (at Step 2 Inc 3), **`58` total Abaqus equilibrium iterations**, **`79 s` Abaqus CPU / `81 s` Abaqus walltime**, and **passed `19 / 19` predeclared acceptance gates** (`ALL_PREDECLARED_GATES_PASS`).

Independent full-precision reconstruction pairing raw ASCII `D22.15` `.fil` (`PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.fil`) displacements (`U_total = U_hold + U_fil_incr`) with lossless `ES24.16E3` UEL snapshots (`uel_rollback_snapshots.csv`) across all `12` accepted increments (`508,920` GP-state checks) establishes:
- **Hold parity (`Step-1-Hold` Inc 1, `U2_total = 0.045136140991636375 mm`):** `RF2 = 3.036792050415206 kN` (`-1.01e-12 %` vs offline Hold reference), `E_total = 0.08230858190058982 kNmm` (`-3.37e-14 %`), `max |d_abq - d_hold| = 1.55e-15`, `tip_x = 14.359099375 mm` (`0.0 mm` diff).
- **Terminal parity (`Step-2-Advance` Inc 11, `t = 1.0`, `U2_total = 0.045636140991636376 mm`):** `RF2 = 3.0459752899302504 kN` (**`-0.00209%`** vs 5-substep reference `3.0460389793220974 kN`; gate `<= 0.5%`), `E_total = 0.08384583438342938 kNmm` (**`+0.000088%`** vs `0.08384576042925543 kNmm`; gate `<= 0.5%`), `max |d_abq - d_5step| = 5.527e-4` (**`36x` tighter** than `<= 0.02` gate), `rel_l2_d = 1.359e-4`, and connected `d >= 0.5` crack tip **`14.5337866375 mm`** (`0.0 mm` difference vs 5-substep reference; **`+0.1746872625 mm`** forward advance from Hold).
- **All-Increment 7-Residual, Rollback, and State Integrity:** Across all `12` accepted states, `max_free_mech_res = 1.264e-11 kN <= 1e-10`, `mpc_err = 0.0 mm`, `max_phase_stat = 4.386e-13 kNmm <= 1e-7`, `max_phi = 4.952e-15 <= 1e-7`, minimum step damage change `-4.952e-15 >= -1e-7` (zero healing), minimum cumulative Hold-to-Terminal damage change `-7.633e-17`, maximum GP history-law residual `3.553e-14`, minimum GP history increment `-4.441e-16`, `12/12` `LOP2_COMMIT` records, and `3/3` rollback checks passed (two exact Step-2 restorations at `0.0` difference and one Step-1 initialization restoration within `<= 7.11e-15` ASCII `.inp` serialization tolerance; Step 2 Inc 3 rejected trial `ΔH = 1.662` completely isolated).

This result qualifies the Abaqus `*STATIC` monotonic displacement-control solver path on `N3_EARLY_R1` against the offline equilibrated reference states, resolving the earlier Riks reversal (`1427382`) over the tested `+0.0005 mm` qualification interval (`+0.1747 mm` physical crack advance). Further continuation over the remaining tensile horizon and future adaptive remeshing cycles remain open under `master_goal_status = OPEN`.

---

## 2. Provenance & File Integrity

| Artifact | Path / Origin | SHA-256 (uppercase) |
| :--- | :--- | :--- |
| Input Deck (`SOLVE`) | `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n3_early_r1_dc_qual/PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp` | `46C39C5F215718E598E6BDFE7D82A5117DC26BC4EF280FF433D350D9D5383504` |
| Frozen `INCR_U` UEL | `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n3_early_r1_dc_qual/f42_mixed_uel_v3_r2_incr_u.for` | `244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696` |
| DC Release Review | `project_coordination/bridge_thesis_review/HND-METHODC-CASE3-1427495-DC-RELEASE-20261210-001.validated-response.txt` | `32DCF8285A015A19B1B4A27292D2EDFDDF1E51DD4515FB3D35C166B6B14A4773` |
| Guard `exec_record` | `results/validation/evidence_stage_n3_1427503_dc_qual_solve/PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_exec_record.json` | `D9860AF9A265DC411EBCD6BAA805966A9B01C2E8067E5DA5457BE3062CF9A323` |
| Abaqus `.sta` | `results/validation/evidence_stage_n3_1427503_dc_qual_solve/PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_sta.txt` | `DE9BF2F638A3CB3FF483F1C0DB5B2874B538A4F9C6C5630323BE8B72F4531D56` |
| Abaqus `.dat` | `results/validation/evidence_stage_n3_1427503_dc_qual_solve/PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_dat.txt` | `19B18F087F02D1D155DBCDB386E5891E5B857872441EA06A3BEB03E1DBF6042F` |
| Abaqus `.msg` | `results/validation/evidence_stage_n3_1427503_dc_qual_solve/PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_msg.txt` | `4C2ACA7CDB64DE84FDFB5181F7A1EB195E10970162A6420FA2369E02A9BCE50D` |
| UEL U5 Audit CSV | `results/validation/evidence_stage_n3_1427503_dc_qual_solve/uel_u5_state_audit.csv` | `2A0C04EA35372DCFE8F59972B8BDFD9D445ADE3EF1A01604522F13A4764928E1` |
| UEL Commit/Rollback CSV | `results/validation/evidence_stage_n3_1427503_dc_qual_solve/uel_commit_rollback_audit.csv` | `EAA43AC001EB0BC0A0BB98102C0F720BDE76B21ED83D308F687F24E90019CC3F` |
| UEL Energy CSV | `results/validation/evidence_stage_n3_1427503_dc_qual_solve/uel_energy_balance.csv` | `C4D7EBD91CFF692BBCA94C28A822C4CF1860DEC4DC4973465EBA90B497F53938` |
| Raw `.fil` (35 MB temp, SHA-verified) | `/scratchtemp/.../PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.fil` | `F684571BB8E822800D10D3E5364A1F599735716FB71060F085A37D15446D8714` |
| Raw Rollback Snapshots (194 MB temp, SHA-verified) | `/scratchtemp/.../uel_rollback_snapshots.csv` | `CF7054D57EC183A216035DF5954B77053F25ABEEF5E3BC67579A658E37F19689` |
| Extracted ODB Dump (17.6 MB temp, SHA-verified) | `odb_extracted_1427503.json` | `EA569C3EC49C76D89610522BAE75D84F0BC807492293970DE40B45BB55A1BDE7` |

*(Raw `.fil`, `.odb`, and `uel_rollback_snapshots.csv` remain excluded from Git; the full-precision audit results and compact states archive are committed in `results/validation/evidence_stage_n3_1427503_dc_qual_solve/production_1427503_scientific_audit.json`, `production_1427503_trajectory.csv`, and `production_1427503_states_compact.npz`.)*

---

## 3. Production Increment Trajectory, Cutback & Negative Eigenvalue Reconciliation

Abaqus `.sta` and `uel_rollback_snapshots.csv` record 12 accepted increments (note: `STA` gives Abaqus solver attempts; `UEL` gives internal UEL attempt counters recorded in `uel_commit_rollback_audit.csv`, which also increment on internal Step/Increment re-entry):

| Seq | Step-Inc (Attempts) | Step-2 `t` | `U2_total` (mm) | `RF2_recon` (kN) | Free Mech (kN) | Stat (kNmm) | `phi` | `E_total` (kNmm) | Connected Tip `x` (mm) |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1-1 (STA 1; UEL 2) | 0.0000 | 0.0451361410 | 3.03679205 | 1.65e-14 | 4.38e-17 | 6.18e-16 | 0.082308582 | 14.359099 |
| 2 | 2-1 (STA 1; UEL 2) | 0.2000 | 0.0452361410 | 3.04020884 | 1.55e-12 | 3.35e-14 | 6.18e-16 | 0.082614393 | 14.359099 |
| 3 | 2-2 (STA 1; UEL 1) | 0.4000 | 0.0453361410 | 3.04212987 | 1.37e-14 | 4.43e-17 | 2.08e-17 | 0.082921525 | 14.432523 |
| 4 | 2-3 (STA 1U->2; UEL 2) | 0.4500 | 0.0453611410 | 3.04202000 | 1.94e-12 | 3.13e-14 | 6.31e-16 | 0.082998753 | 14.432523 |
| 5 | 2-4 (STA 1; UEL 1) | 0.5000 | 0.0453861410 | 3.04055196 | 3.65e-12 | 4.04e-14 | 6.18e-16 | 0.083076990 | 14.500032 |
| 6 | 2-5 (STA 1; UEL 1) | 0.5500 | 0.0454111410 | 3.03882291 | 1.26e-11 | 4.39e-13 | 4.95e-15 | 0.083155540 | 14.500032 |
| 7 | 2-6 (STA 1; UEL 1) | 0.6000 | 0.0454361410 | 3.03886563 | 1.08e-12 | 6.31e-14 | 6.31e-16 | 0.083232749 | 14.500032 |
| 8 | 2-7 (STA 1; UEL 1) | 0.6500 | 0.0454611410 | 3.03940858 | 5.16e-14 | 2.49e-14 | 6.31e-16 | 0.083309592 | 14.500032 |
| 9 | 2-8 (STA 1; UEL 1) | 0.7000 | 0.0454861410 | 3.04017557 | 1.68e-12 | 8.23e-14 | 6.38e-16 | 0.083386290 | 14.500032 |
| 10 | 2-9 (STA 1; UEL 1) | 0.7750 | 0.0455236410 | 3.04150924 | 3.34e-13 | 1.86e-14 | 4.23e-16 | 0.083501209 | 14.533787 |
| 11 | 2-10 (STA 1; UEL 1) | 0.8875 | 0.0455798910 | 3.04370334 | 4.22e-13 | 2.19e-14 | 6.38e-16 | 0.083673501 | 14.533787 |
| 12 | 2-11 (STA 1; UEL 1) | 1.0000 | 0.0456361410 | 3.04597529 | 3.07e-14 | 5.57e-16 | 4.23e-16 | 0.083845834 | 14.533787 |

*(Generated directly from `production_1427503_trajectory.csv` and `.sta`.)*

**Cutback & Negative Eigenvalue Behavior:**  
At Step 2 Inc 3 Attempt 1 (`Δt = 0.2 -> t = 0.6`), the system matrix encountered negative eigenvalues and was cut back to `Δt = 0.05` (`Attempt 2` converged in `4` iterations at `t = 0.45`). Across `t = 0.45 -> 0.55` (`Incs 3–5`), the reaction force drops through a genuine local softening valley (`3.04213 -> 3.03882 kN`, during which the connected crack front jumps from `14.4325` to `14.5000 mm` at `t = 0.50` before advancing to `14.5338 mm` at `t = 0.775`), triggering a total of `9` Abaqus negative-eigenvalue warning messages across the analysis (`Inc 3 Att 1`, `Inc 6`, `Inc 7`). Crucially, fixed monotonic displacement control traverses this softening region cleanly (`3–5` iterations per increment after cutback) and resumes monotonic hardening from `t = 0.60` (`3.03887 kN`) to `t = 1.00` (`3.04598 kN`), avoiding the compression branch reversal seen under Riks arc-length control (`1427382`).

---

## 4. Quantitative Comparison vs Hold & Offline Reference States

| Target State (`t_step2`) | Abaqus State | Comparison Type | `RF2` Diff (%) | `E_total` Diff (%) | `max \|d_Abq - d_ref\|` | `rel L2(d)` | `tip_x` Diff (mm) |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| `Hold` (`0.0`) | `(1, 1)` | `DIRECT_EXACT_MATCHED_STEP_TIME` | `-1.01e-12 %` | `-3.37e-14 %` | `1.554e-15` | `3.40e-16` | `0.0` |
| `Substep 1` (`0.2`) | `(2, 1)` | `DIRECT_EXACT_MATCHED_STEP_TIME` | `+1.62e-09 %` | `-3.71e-11 %` | `5.009e-10` | `1.11e-10` | `0.0` |
| `Substep 2` (`0.4`) | `(2, 2)` | `DIRECT_EXACT_MATCHED_STEP_TIME` | `-9.79e-11 %` | `+2.64e-12 %` | `3.002e-11` | `6.90e-12` | `0.0` |
| `Substep 3` (`0.6`) | `(2, 6)` | `DIRECT_EXACT_MATCHED_STEP_TIME` | `-0.00558 %` | `+0.000183 %` | `1.537e-03` | `3.54e-04` | `0.0` |
| `Substep 4` (`0.8`) | *Bracket `(2,9)-(2,10)`* | `DIAGNOSTIC_LINEAR_INTERP_ONLY` | `-0.00163 %` | `+0.000082 %` | `4.292e-04` | `1.05e-04` | `0.0` |
| `Substep 5` (`1.0`) | `(2, 11)` | `DIRECT_EXACT_MATCHED_STEP_TIME` | **`-0.00209 %`** | **`+0.000088 %`** | **`5.527e-04`** | `1.36e-04` | **`0.0`** |
| `1-Step Damped` (`1.0`) | `(2, 11)` | `DIRECT_ENDPOINT_VS_1STEP` | `-0.03124 %` | `+0.001501 %` | `8.260e-03` | `1.98e-03` | `0.0` |

**Substep 4 (`t = 0.8`) Qualification:**  
Because of the single `Inc 3` cutback (`Δt = 0.2 -> 0.05` followed by `1.5x` ramp-up to `0.075` and `0.1125`), Abaqus accepted increments `(2, 9)` at `t = 0.775` (`RF2 = 3.041509 kN`) and `(2, 10)` at exact `t = 0.8875` (`u2_incr = 0.00044375 mm`, printed 3-sig-fig `0.888` in `.dat`; `RF2 = 3.043703 kN`), straddling `t = 0.8`. Both bracketing states bound `Substep 4` (`3.042046 kN`) with identical connected tip `14.533787 mm`, while linear interpolation at `t = 0.8` (weight `(0.8 - 0.775) / (0.8875 - 0.775) = 0.2222222222222222`) is strictly flagged `interpolation_is_diagnostic_only = true` and is **never** treated as an equilibrated state.

---

## 5. Rollback Integrity, State Coverage, and Energy Accounting

- **Rollback Immutability (`3 / 3` checks PASS):**  
  - Rollback 1 (`Step 1 Inc 1 Att 1->2`, pre-commit): `max |d_after - d_eq| = 5.55e-17`, `max |H_after - H_eq| = 7.11e-15` (initialization restoration within `16`-digit `.inp` ASCII serialization tolerance, rather than bitwise `0.0`).  
  - Rollback 2 (`Step 2 Inc 1 Att 1->2`, vs `LOP2_COMMIT (1,1)`): **`0.0` exact** across all nodal and GP fields.  
  - Rollback 3 (`Step 2 Inc 3 Att 1->2`, vs `LOP2_COMMIT (2,2)`): rejected trial GP history had a peak excursion of **`+1.662146`** relative to `(2, 2)`, and `LOP1_AFTER_RESTORE` confirmed **`0.0` exact** restoration across `hq_comm`, `ht_comm`, `h_trial`, `d_comm`, `lb_comm`, and `lam_comm`.
- **GP History & ODB Cross-Check:**  
  - Across all `12 x 42,410 = 508,920` GP-state evaluations paired with `D22.15` `.fil` displacements, `max |H_comm - max(H_prev, psi+(u_total))| = 3.553e-14`, `min ΔH = -4.441e-16`.  
  - Across all `12 x 13,496` `umatelem` elements in `.odb` (`offset +26,992`), `max |SDV1_odb - mean(d_nodal)| = 2.980e-8` (float32 ODB rounding), and `max |RF2_recon - RF2_odb| = 1.120e-7 kN`.
- **Work-Energy Consistency (`1e-3 kN*mm = 1 mJ`):**  
  From Hold to Terminal, cumulative signed RP work `W_ext = 0.00152044 kNmm` (`1.52044 mJ`), total internal energy increment `ΔE_total = 0.00153725 kNmm` (`1.53725 mJ`, composed of `ΔE_elastic = +0.96874 mJ` and `ΔE_fracture = +0.56851 mJ`), giving cumulative defect **`-1.681455e-5 kNmm = -0.016815 mJ`** (**`-1.0938%`** of `ΔE_total`), matching the `-1.098%` magnitude established offline under this hybrid non-variational phase-field / staggered discretization.

---

## 6. Visual Evidence Manifest

- [fig_1427503_production_state_terminal.png](file:///D:/Master%20thesis/Adaptive%20remeshing/results/figures/method_c_case3_n3_res/fig_1427503_production_state_terminal.png) (`49DA00F97B7F8D023E482E6D2ACBFF9DC24BE671C393FF2D8B39FA9A034CF770`) — full-resolution terminal `(2, 11)` element-mean damage with Hold & Terminal tips marked.
- [fig_1427503_production_damage_comparison.png](file:///D:/Master%20thesis/Adaptive%20remeshing/results/figures/method_c_case3_n3_res/fig_1427503_production_damage_comparison.png) (`A518532A16C51F56284E7B818C01C33008F94597C7BD09912287514996958813`) — matched-scale `Hold (1,1)` vs `Terminal (2,11)` vs `d_Abq - d_5step` (`max |Δd| = 5.527e-4`).
- [fig_1427503_production_vs_offline_curves.png](file:///D:/Master%20thesis/Adaptive%20remeshing/results/figures/method_c_case3_n3_res/fig_1427503_production_vs_offline_curves.png) (`592B7CC8BCFCE2E4E761F2C8A51FB1AD9DA277CFBE17B1881432749DDB2406D0`) — load-displacement & cumulative work-energy trajectories (`1427503` vs 5-substep vs 1-step).

---

## 7. Terminal `F1852` Evaluation, Horizon Reconciliation & Next Scientific Scope

1. **Terminal `F1852` Check on `1427503` Step-2 Inc 11 (`0` PBS, `evaluate_1427503_terminal_f1852_and_horizon.py`):** Under the unchanged `F1852` element measure `h_eq = sqrt(area)`, **`0` of `633`** active `d_max >= 0.5` core elements are marked (`all_core max h_eq/l0 = 0.3943 <= 0.50`; `18` newly connected-broken elements `max h_eq/l0 = 0.3925`), and only **`4`** peripheral outer-halo Q4 transition elements near `x ~ 15.49 mm` (`d_max in [0.1059, 0.1095]`, `> 0.95 mm` ahead of the connected tip `14.5338 mm`) exceed `h_tgt` (`causal_halo_radius_mm = 0.0`). Immediate Cycle-4 remeshing is therefore **not** yet indicated.
2. **Tensile Horizon & Next Stage (`N3_EARLY_R1_DC_EXTENDED_CONTINUATION`):** Original `N1_CTRL` (`1427145.mmaster02`) reached `U2 = 0.07240305 mm`. Advancing `+0.005 mm` past `1427503` Terminal (`U2 = 0.04563614 -> 0.05063614 mm`) stays strictly within `N1_CTRL` while monitoring `F1852` chronologically at every accepted increment to capture the authentic causal Cycle-4 trigger. Master goal remains `OPEN`; Option-A budget (`cum = 135`) is consumed and a fresh bounded manifest admission is required before any future PBS submission.
3. **Original 769-Element Halo List:** Remains classified `MISSING` (`halo_reconstructed_1427382.json` is explicitly labeled `RECONSTRUCTED_NOT_INDEPENDENTLY_AUTHENTICATED` and never substituted for the missing immutable set).
