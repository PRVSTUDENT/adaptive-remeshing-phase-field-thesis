# Overnight HPC jobs — HND-021 second shift (2026-12-17, coordinator `deepseek-v4.1-flash`)

All submissions through `scripts/hpc/Invoke-Mode1Execution.ps1` with the guarded SSH wrapper and once-only accounting. Queue `entryq` (routes to `shortq`, <=12 h). Frozen UEL `CE8D5EDC...` untouched; Method C UEL `f42_mixed_uel_committed_obstacle_exp_v5_r2.for` = `3DCE168B...E35`.

## Submitted jobs (independent, no local monitoring required)

### 1. Case 2 post-hole continuation C08 (u2 0.0073 -> 0.0120, 1000 increments dt=0.001)
- Package: `models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c08_exp5_r2_r125_nols_u0073_entryq/`
- DC: **1429958.mmaster02** Exit 0 (25 s) — receipt `project_coordination/p1_c2_c08_r125_nols_stage1_terminal_receipt.json` (receipt_sha256 `B07D649D...`).
- SOLVE: **1429959.mmaster02** submitted (walltime 8 h, 1 CPU, 16 GB; run dir `/scratchtemp/pr21vyci/runs/mode1_c2_c08_r125_nols_u0073_entryq_solve`).
- Recipe: donor 1429956 terminal (u2=0.0073, max_d=1.0, tip arrested at hole rim), same 1.25^3 conforming Q4+T3 mesh (box x 0.50-0.635, y 0.45-0.60; 3310 el; 0 hanging ties; hole untouched), Step-1 Hold 0.0073 (NOLS-hold declared protocol), Step-2 Advance to u2=0.012 (1000 incs, du~4.7e-6/inc, LINE SEARCH=0). Target: re-nucleation / severance past the hole.
- Harvest after completion:
  ```
  python results/validation/adaptive_increment_controller_v1/harvest_c2_nols_cycle.py --pbs-id 1429959.mmaster02 --job PK_C2_C08_R125_NOLS_U0073_EQ --run-dir /scratchtemp/pr21vyci/runs/mode1_c2_c08_r125_nols_u0073_entryq_solve --ev-dir scratchpad/c2_nols_ev/ev_1429959 --pkg-solve-dir models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c08_exp5_r2_r125_nols_u0073_entryq/solve --out-json scratchpad/c2_nols_ev/ev_1429959_harvest_summary.json
  ```
  then append a `cycle 8` entry to `compute_c2_r125_cycle_metrics.py` (ev_dir `scratchpad/c2_nols_ev/ev_1429959`, inp `.../PK_C2_C08_R125_NOLS_U0073.inp`) and re-run it.

### 2. Case 4 Seven-Hole V7C cosine donor crossing max_d >= 0.50 (u2_hold 0.00650, dt 0.0005 -> 2000 increments)
- Package: `models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r2_seven_hole_v7c_entryq/`
- DC: **1429961.mmaster02** Exit 0 (26 s) — receipt `project_coordination/p2_c4_v7c_cosine_stage1_terminal_receipt.json` (receipt_sha256 `42062A98...`).
- SOLVE: **1429962.mmaster02** submitted (walltime 4 h, 1 CPU, 16 GB; run dir `/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v7c_entryq_solve`).
- Deck: V6 smooth C2 cosine amplitude `RAMP_HOLD_C4_V7C_COSINE` unchanged in shape; `*BOUNDARY` magnitude 0.006350 -> 0.006500 mm; `*STATIC` dt 0.001 -> 0.0005 (finer near-peak increments); identical mesh (2688 nodes / 2566 elem), UEL `3DCE168B...`, gates unchanged. Target: donor crossing `max_d >= 0.50` (V6 terminal 0.49566).
- Harvest + audit after completion:
  ```
  python results/validation/adaptive_increment_controller_v1/harvest_c2_nols_cycle.py --pbs-id 1429962.mmaster02 --job PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_EQ --run-dir /scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v7c_entryq_solve --ev-dir scratchpad/c2_nols_ev/ev_1429962 --pkg-solve-dir models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r2_seven_hole_v7c_entryq/solve --out-json scratchpad/c2_nols_ev/ev_1429962_harvest_summary.json
  ```
  then run the six-gate audit (same call as `audit_1429890_c4_v6.py`, with
  `ev_dir=scratchpad/c2_nols_ev/ev_1429962`, `inp=.../PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C.inp`,
  `obs=.../cb_obstacle_v1.txt`, `qstat=ev/qstat_xf_job.json`, `expected_step=1, expected_step_time=1.0, expected_u2_mm=0.00650, require_step2=False`, output `G_CKPT_AUDIT_1429962_C4_V7C_COSINE_HOLD.json`).

## Not submitted (honest gap)
- **Job 3b — normal refined baseline Cases 1 and 4 with cosine ramp (to severance or RF2 < 5% peak, <=12 h shortq)**: NOT SUBMITTED tonight. The available normal area-refined decks (`models/computational_cost_analysis/case1/normal/PK_COST_CASE1_NORMAL.inp` 13.2 MB, `case5/normal/PK_COST_CASE5_NORMAL.inp` 69.7 MB, older `f42_mixed_uel.for`) are large single-file decks whose element connectivity and loading blocks would need a dedicated cosine-ramp re-authoring + manifest/qualification pass; this could not be completed safely inside the remaining window. Retained as the next bounded task.

## Preserved failures / superseded candidates
- `PK_C4_EXP5R2_SEVENHOLE_DONOR_V7_EQ_DC` **1429960.mmaster02 Exit 1** (27 s): Abaqus datacheck aborted from the UEL with `A6-MODE: attempt authorisation digest mismatch` (the cloned `cb_exec_mode_v3.txt` still declared the V6 `auth_sha256`). Package `P2_case4_exp5_r2_seven_hole_v7_entryq` preserved (not corrected in place).
- V7B candidate (`P2_case4_exp5_r2_seven_hole_v7b_entryq`, built with corrected auth digest) was never submitted: its upload was rejected by the guarded SSH allowlist because the V7B builder still referenced the shared `..._v7_entryq_dc` run directory. Superseded by V7C (distinct paths).
- V7C = V7B + distinct `..._v7c_entryq_{dc,solve}` paths; DC 1429961 Exit 0 proves the auth-digest correction.

## Active jobs at handoff time (no local monitoring needed)
- 1429959.mmaster02 (Case 2 C08 SOLVE, entryq -> shortq, <=8 h)
- 1429962.mmaster02 (Case 4 V7C SOLVE, entryq -> shortq, <=4 h)


## Case 1 multi-cycle loop (HND-021 item A) — BLOCKED, no HPC submitted

The Case 2 conforming ratio-cavity transfer operator cannot yet be applied to the Case 1 donor (1429623) because the Case 1 mesh has **duplicated slit-flank nodes** (25 duplicate coordinates at y=0.50, x 0..0.48) and `pilot._interpolate_nodal_state_nonmatching` picks the wrong flank's displacement at coincident coordinates. Observed on the planned C01 cutoff (1429623 Step-1 Inc 288, u2=0.006934, nodal max_d=0.3748): receiver node 85 at (0,0.5) receives the upper-flank u instead of its own; element 12 at the notch mouth mixes upper and lower flank u -> spurious opening; POS_M reaches 31.76; consistent-H sum 2010.5 vs 81.05 for the validated FIX-13 receiver; single-pass re-equilibration snaps max_d to 1.0 (+812..+2006 % E_fr) at every cutoff tested (inc 288/330/380/430/470/500). The validated FIX-13 receiver gives sensible numbers (SP rf2 -1.22 %, E_fr +3.3 %) but carries 36 hanging ties and is rejected by the 0-hanging-tie conforming builder.

Full record: `results/validation/adaptive_increment_controller_v1/CASE1_LOOP_BLOCKER_20261217.json`.
Offline-built (unsubmitted) candidate: `models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c01_exp5_r2_r125_nols_u00693_entryq/` (NOT deployed).
Resume condition: flank-aware interpolation for duplicated slit nodes (or a 0-tie conforming closure of FIX-13), verify POS_M outliers gone / SP E_fr small, then rebuild and submit DC->SOLVE.


## Results after completion (2026-12-17 ~22:00 CET)
- **1429959.mmaster02 (Case 2 C08) Exit 0, walltime 00:26:36**: Step-1 Hold 10 inc RF2 −0.03% vs donor; Step-2 1000 inc to u2=0.0120; RF2 peaks 0.54056 at inc 271 then collapses to 0.02320 kN (−95.3%); two d>=0.5 clusters (53 nodes original crack to hole rim; 36 nodes from far hole rim (0.75,0.65) to right edge x=1.0) -> re-nucleation past hole + severance; healing 0. Harvested: `scratchpad/c2_nols_ev/ev_1429959`; metrics in `C2_R125_NOLS_CYCLE_METRICS.json` (C08_R125_NOLS_POSTHOLE).
- **1429962.mmaster02 (Case 4 V7C) Exit 0, walltime 00:29:05**: six-gate audit `G_CKPT_AUDIT_1429962_C4_V7C_COSINE_HOLD.json`: G1 PASS 4.18e-8; G2 FAIL 5.958e-6; G3 PASS; G4 PASS; **G5 PASS max_d 1.0 (x_tip 0.774)**; G6 FAIL (ramp inc 3.784e-5, cum −2.516e-4; hold inc 2.90e-10, cum 1.84e-9 PASS). Harvested: `scratchpad/c2_nols_ev/ev_1429962`.
- **Case 1 C01 (1429966 DC / 1429967 SOLVE Exit 0, 3:33)**: after flank-aware interpolation fix; metrics `C1_C01_CYCLE_METRICS.json`; hold RF2 −0.232% gate PASS.
- New protocol (owner-approved 21:57 CET): `project_coordination/PROTOCOL_ROLLBACK_ON_GATE_BREACH_20261217.md` — every re-equilibration hold must pass ±5% RF2 continuity vs donor or be REJECTED (rollback + halve load, record REJECTED_GATE_BREACH).

## 2026-12-18 Continuation (Gemini 4 Hydrogen (High), branch `exp/method-c-adaptive-increment-controller-v1-r3`)
- **Case 1 C06 (`u2 0.008434 -> 0.008734`, conforming Q4+T3 box `0.535-0.555/0.485-0.515`, 6735 el = 2797 Q4 + 3938 T3, 0 ties)**:
  - DC: **1429994.mmaster02** Exit 0 (`00:00:24` wall, `00:00:13` cput, `mnode012/10`) — receipt `project_coordination/p0_c1_c06_r125_nols_stage1_terminal_receipt.json` (`receipt_sha256 D79FCCE3...`).
  - SOLVE: **1429995.mmaster02** Exit 0 (`00:05:55` wall, `00:05:45` cput, `mnode012/10`): harvested `scratchpad/c2_nols_ev/ev_1429995`; metrics `C1_C06_CYCLE_METRICS.json`: hold RF2 `-0.4562 %`, E_el `-0.4658 %`, E_fr `+5.9966 %`, heal 0, max_d `0.7815 -> 0.8285 -> 1.0`, RF2_end `0.871036 kN`, tip `(0.60858, 0.50192)` (`1345` nodes `d>=0.5`), **gate PASS**.
- **Case 1 C07 (`u2 0.008734 -> 0.009134`, conforming Q4+T3 ahead-of-tip box `0.62-0.70/0.46-0.54`, 6780 el = 2778 Q4 + 4002 T3, 0 ties, 80 incs)**:
  - DC: **1429996.mmaster02** Exit 0 (`00:00:17` wall, `00:00:13` cput, `mnode012/10`) — receipt `project_coordination/p0_c1_c07_r125_nols_stage1_terminal_receipt.json` (`receipt_sha256 DCAD9A3C...`).
  - SOLVE: **1429997.mmaster02** Exit 0 (`00:07:46` wall, `00:07:32` cput, `mnode021/8`): harvested `scratchpad/c2_nols_ev/ev_1429997`; metrics `C1_C07_CYCLE_METRICS.json`: hold RF2 `-1.3927 %`, E_el `-1.3465 %`, E_fr `+4.5999 %`, heal 0, max_d `1.0 -> 1.0`, RF2_end `0.655295 kN`, tip `(0.73398, 0.49892)` (`1364` nodes `d>=0.5`), **gate PASS**.
- **Case 1 C08 (`u2 0.009134 -> 0.009734`, conforming Q4+T3 ahead-of-tip box `0.76-0.94/0.46-0.54`, 6897 el = 2727 Q4 + 4170 T3, 0 ties, 120 incs)**:
  - DC: **1429998.mmaster02** Exit 0 (`00:00:18` wall, `00:00:13` cput, `mnode012/10`) — receipt `project_coordination/p0_c1_c08_r125_nols_stage1_terminal_receipt.json` (`receipt_sha256 E1F5AD2D...`).
  - SOLVE: **1429999.mmaster02** Exit 0 (`00:09:28` wall, `00:09:13` cput, `mnode012/10`): harvested `scratchpad/c2_nols_ev/ev_1429999`; metrics `C1_C08_CYCLE_METRICS.json`: hold RF2 `-4.0777 %`, E_el `-4.2020 %`, E_fr `+5.7838 %`, heal 0, max_d `1.0 -> 1.0`, **RF2_end `0.012030 kN` (`1.16%` of C05 peak `1.0330 kN`, `-98.8%` drop)**, **tip `(1.0000, 0.5000)` (`1416` nodes `d>=0.5`) -> FULL SEVERANCE**, **gate PASS**.
- **Case 4 (Seven-Hole) C01 (`u2 0.005650 -> 0.006050`, conforming Red-Green Q4+T3 from V7C donor `1429962` inc=733, 3686 el = 3208 Q4 + 478 T3, 0 ties, 7/7 holes untouched, l0=0.0080 mm, 40 incs)**:
  - DC: **1430000.mmaster02** Exit 0 (`00:00:17` wall, `00:00:13` cput, `mnode012/10`) — receipt `project_coordination/p2_c4_c01_conf_u00565_stage1_terminal_receipt.json` (`receipt_sha256 71E26E7C...`).
  - SOLVE: **1430001.mmaster02** Exit 0 (`00:02:55` wall, `00:02:45` cput, `mnode012/10`): harvested `scratchpad/c2_nols_ev/ev_1430001`; metrics `C4_C01_CYCLE_METRICS.json`: hold RF2 `-2.7094 %`, E_el `-2.7067 %`, E_fr `+18.3940 %`, heal 0, 7/7 holes untouched, max_d `0.3001 -> 0.3609 -> 0.4880`, RF2_end `0.763440 kN`, max-d loc `(0.7462, 0.5809)` (Hole 6 right rim), **gate PASS**.
- **Case 4 (Seven-Hole) C02 (`u2 0.005850 -> 0.006200`, conforming Red-Green Q4+T3 from C01 causal prefix `1430001` inc=20, 5622 el = 4155 Q4 + 1467 T3, 0 ties, 7/7 holes untouched, l0=0.0080 mm, 70 incs)**:
  - DC: **1430002.mmaster02** Exit 0 (`00:00:19` wall, `00:00:13` cput, `mnode012/10`) — receipt `project_coordination/p2_c4_c02_conf_u00585_stage1_terminal_receipt.json` (`receipt_sha256 6114A8B9...`).
  - SOLVE: **1430003.mmaster02** Exit 0 (`00:06:19` wall, `00:06:05` cput, `mnode012/10`): harvested `scratchpad/c2_nols_ev/ev_1430003`; metrics `C4_C02_CYCLE_METRICS.json`: hold RF2 `-1.3894 %`, E_el `-1.3831 %`, E_fr `+11.8755 %`, heal 0, 7/7 holes untouched, max_d `0.4112 -> 0.4928 -> 1.0`, RF2_end `0.512933 kN`, tip `(0.7679, 0.5571)` (`183` nodes `d>=0.5`, bridging Hole 6-Hole 7), **gate PASS**.
- **Case 4 (Seven-Hole) C03 (`u2 0.006100 -> 0.007100`, conforming Red-Green Q4+T3 from C02 causal prefix `1430003` Step-2 Inc-50, 6623 el = 4374 Q4 + 2249 T3, 0 ties, 7/7 holes untouched, l0=0.0080 mm, 200 incs)**:
  - DC: **1430007.mmaster02** Exit 0 — receipt `project_coordination/p2_c4_c03_conf_u00610_stage1_terminal_receipt.json` (`receipt_sha256 A88A6C49...`).
  - SOLVE: **1430008.mmaster02** Exit 0 (`00:14:42` wall, `00:14:18` cput): harvested `scratchpad/c2_nols_ev/ev_1430008`; metrics `C4_C03_CYCLE_METRICS.json`: hold RF2 `-1.5295 %`, E_el `-1.3915 %`, E_fr `+3.3058 %`, heal 0, 7/7 holes untouched, RF2_end `0.256905 kN` (`33.65%` of C01 peak), tip `(1.0000, 0.5000)` (`347` nodes `d>=0.5`; right side severed Hole 7->`x=1.0`, left side Hole 4->Hole 2 and outer `x=0..0.05` broken, leaving Hole 1–Hole 2 ligament), **gate PASS**.
- **Case 4 (Seven-Hole) C04 Attempt 1 — PRESERVED FAILURE (`REJECTED_STEP1_HOLD_CONV_FAIL`) (`u2 0.006900 -> 0.007900`, conforming Red-Green Q4+T3 from C03 causal prefix `1430008` Step-2 Inc-160, 7510 el = 4468 Q4 + 3042 T3, 0 ties, 7/7 holes untouched, l0=0.0080 mm)**:
  - DC: **1430015.mmaster02** Exit 0 — receipt `project_coordination/p2_c4_c04_conf_u00690_stage1_terminal_receipt.json` (`receipt_sha256 7319D4C5...`).
  - SOLVE: **1430016.mmaster02** **Exit 1** (`00:02:47` wall, `00:02:43` cput): Step-1 Hold failed to converge in 10 cutbacks (`dt=0.1 -> 3.815e-7`, 210 solver iterations); active-set jump on iteration 15–16 at Hole 1–Hole 2 ligament (`node 3139` `(0.2391, 0.5923)` residual `3.350e4`), consistent with offline `coupled_80iter = -48.77%` snap proximity. Harvested `scratchpad/c2_nols_ev/ev_1430016`; preserved for rollback diagnosis (`C4_C04_ATTEMPT1_1430016_REJECTED.json`).
- **Case 4 (Seven-Hole) C04B Rollback Attempt 2 (`u2 0.006800 -> 0.007900`, conforming Red-Green Q4+T3 from C03 causal prefix `1430008` Step-2 Inc-140, 7526 el = 4471 Q4 + 3055 T3, 0 ties, 7/7 holes untouched, l0=0.0080 mm, 220 incs)**:
  - DC: **1430151.mmaster02** Exit 0 — receipt `project_coordination/p2_c4_c04b_conf_u00680_stage1_terminal_receipt.json` (`receipt_sha256 F54BD1FC...`).
  - SOLVE: **1430152.mmaster02** Exit 0 (`00:11:04` wall, `00:10:35` cput): harvested `scratchpad/c2_nols_ev/ev_1430152`; metrics `C4_C04B_CYCLE_METRICS.json`: hold RF2 `-0.8510 %`, E_el `-0.8413 %`, E_fr `+0.5772 %`, heal 0, 7/7 holes untouched, RF2_end `0.154768 kN` (`20.27%` of C01 peak; left outer `x=0..0.05` severed, only Hole 1–Hole 2 ligament intact), `394` nodes `d>=0.5`, **gate PASS**.
- **Case 4 (Seven-Hole) C05 (`u2 0.007700 -> 0.009200`, conforming Red-Green Q4+T3 from C04B causal prefix `1430152` Step-2 Inc-180, 8201 el = 4549 Q4 + 3652 T3, 0 ties, 7/7 holes untouched, l0=0.0080 mm, 300 incs)**:
  - DC: **1430157.mmaster02** Exit 0 — receipt `project_coordination/p2_c4_c05_conf_u00770_stage1_terminal_receipt.json` (`receipt_sha256 9187D5B6...`).
  - SOLVE: **1430158.mmaster02** Exit 0 (`00:21:01` wall, `00:20:14` cput): harvested `scratchpad/c2_nols_ev/ev_1430158`; metrics `C4_C05_CYCLE_METRICS.json`: hold RF2 `-0.3209 %`, E_el `-0.2924 %`, E_fr `+0.1078 %`, heal 0, 7/7 holes untouched, RF2_end `0.075423 kN` (`9.88%` of C01 peak; crack propagated from Hole 2 toward Hole 1 upper rim leaving ~0.03 mm final ligament), `454` nodes `d>=0.5`, **gate PASS**.
- **Case 4 (Seven-Hole) C06 Same-Mesh Final Continuation (`u2 0.009200 -> 0.012500`, validated C05 8201-el conforming Q4+T3 receiver, 0 ties, 7/7 holes untouched, l0=0.0080 mm, 330 incs)**:
  - Package `models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_c06_exp5_r2_conf_u00920_entryq/` **BUILT & STAGED** (`SP -0.069%`, `10-stag -0.201%`, `coupled_80iter -0.207%`, `heal 0`; further RG 8595-el mesh rejected `-8.53% / -16.70%`).
  - Submission **BLOCKED** at `Invoke-Mode1Execution.ps1` by active 4-job user limit (`1429992`, `1430043`, `1430156`, `1430160` running `PK_NORM_R*`); ready to submit DC->SOLVE as soon as 1 cluster slot frees.
