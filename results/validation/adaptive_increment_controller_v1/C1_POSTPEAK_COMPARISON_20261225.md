# Case 1 POSTPEAK diagnostic comparison (job 1431513, Exit 0)

## 1. Resume
- `resume_from_accepted_cycle = 11`, donor `cycle11_att01_h0`:
  u2 = 0.005775 mm, RF2 = 0.750846 kN, max_d = 0.616436.
- Original incremental peak cycle 12: u2 = 0.005850 mm, RF2 = 0.753083 kN. Resumed before peak? **True**.

## 2. Changed settings vs original `case1_v16`
- Load advance: base 7.5e-5 mm unchanged; `early_intervention` (max_d >= 0.20, scale 0.5) halves the next advance to **3.75e-5 mm** from resume (donor max_d 0.6164 >= 0.20).
- Damage trigger: early intervention trigger max_d >= 0.20 (donor causal cutoff trigger remains 0.30; max_d already saturated 1.0 from cycle 13).
- Rollback/hold: `snap_exception.enabled` false; `rollback.halve_on_step1_hold_breach` true; `resume_after_terminal_snap` false; `restart_last_accepted_on_resume` false; `allow_config_change_on_resume` true; `resume_from_accepted_cycle` 11; hold gate 5.0% unchanged; max halvings 3 unchanged; severance 5% peak unchanged; healing-zero unchanged.
- Other: max_cycles 40->120; iteration_cap 90->270; wall_budget_sec 39600->122400; `rf_tail_extension` added (target 0.05% peak, advance 3.75e-5 mm, 100 incs, settle 0.45).
- Disc radius: **unchanged R = 4*l0**; donor deck sha256 `8DB817EE...B551` unchanged; geometry/refinement identical. Settings are generic driver policy (same early-intervention family as Case 2 R3), not Case-1-specific tuning; only the resume index (11), cycle/wall budgets and tail target are run-level choices.

## 3. Steps, snaps, healing, elements, time
- Accepted new cycles: 11 (cycles 12-22); total accepted CYCLE_ATTEMPT rows in history 22 (c1..c22, including 11 inherited prefix rows c1..c11).
- Rejected new attempts: 4 (cycle 23, h0..h3, all `RF2_HOLD_JUMP_-6.1204PCT_OUTSIDE_PM5PCT`; end RF2 0.003632 kN = 0.482% peak; advances 3.75e-5, 1.875e-5, 9.375e-6, 4.6875e-6 mm). Accepted snap-exception count: 0. Physical snap events: 1 (Step-1 hold invariant under halving -> STOPPED_PHYSICAL_SNAP_EVENT).
- d/h healing counts (new accepted+rejected): 0 / 0.
- Final accepted element count: **13550** (Q4 6994, T3 6556, nodes 10410); final rejected attempt mesh 15362 elements.
- Solver wall time new attempts total 11486.9 s (accepted 6605.6 s, rejected 4881.4 s); driver wall total 12535.5 s; PBS walltime 03:29:05 (12545 s), CPUT 03:24:54, Exit 0.

| accepted new cycle | attempt_id | u2 mm | RF2 kN | % peak | advance mm | elems | max_d | hold jump % | d/h heal |
|---|---|---|---|---|---|---|---|---|---|
| 12 | cycle12_att01_h1_r2 | 0.005812 | 0.75330486 | 100.000 | 3.75e-05 | 4307 | 0.692 | -0.0228 | 0/0 |
| 13 | cycle13_att01_h0_r2 | 0.005850 | 0.72563302 | 96.327 | 3.75e-05 | 4441 | 1.000 | -0.0455 | 0/0 |
| 14 | cycle14_att01_h0_r2 | 0.005888 | 0.67597238 | 89.734 | 3.75e-05 | 5068 | 1.000 | -0.6763 | 0/0 |
| 15 | cycle15_att01_h0_r2 | 0.005925 | 0.62646776 | 83.163 | 3.75e-05 | 6367 | 1.000 | -1.2510 | 0/0 |
| 16 | cycle16_att01_h0_r2 | 0.005962 | 0.57184969 | 75.912 | 3.75e-05 | 7261 | 1.000 | -0.6836 | 0/0 |
| 17 | cycle17_att01_h0_r2 | 0.006000 | 0.51778555 | 68.735 | 3.75e-05 | 8212 | 1.000 | -1.2036 | 0/0 |
| 18 | cycle18_att01_h0_r2 | 0.006038 | 0.46378488 | 61.567 | 3.75e-05 | 9366 | 1.000 | -1.0469 | 0/0 |
| 19 | cycle19_att01_h0_r2 | 0.006075 | 0.41238801 | 54.744 | 3.75e-05 | 10239 | 1.000 | -1.2219 | 0/0 |
| 20 | cycle20_att01_h0_r2 | 0.006112 | 0.35965433 | 47.743 | 3.75e-05 | 11069 | 1.000 | -1.6846 | 0/0 |
| 21 | cycle21_att01_h0_r2 | 0.006150 | 0.27903259 | 37.041 | 3.75e-05 | 12016 | 1.000 | -2.3424 | 0/0 |
| 22 | cycle22_att01_h0_r2 | 0.006188 | 0.19475532 | 25.854 | 3.75e-05 | 13550 | 1.000 | -3.0374 | 0/0 |

| rejected new attempt | attempt_id | advance mm | u2 end mm | RF2 end kN | hold jump % | rejection |
|---|---|---|---|---|---|---|
| 23 | cycle23_att01_h0_r2 (h0) | 3.75e-05 | 0.006225 | 0.00363247 | -6.1204 | RF2_HOLD_JUMP_-6.1204PCT_OUTSIDE_PM5PCT |
| 23 | cycle23_att02_h1_r2 (h1) | 1.875e-05 | 0.006206 | 0.00366887 | -6.1204 | RF2_HOLD_JUMP_-6.1204PCT_OUTSIDE_PM5PCT |
| 23 | cycle23_att03_h2_r2 (h2) | 9.375e-06 | 0.006197 | 0.00370708 | -6.1204 | RF2_HOLD_JUMP_-6.1204PCT_OUTSIDE_PM5PCT |
| 23 | cycle23_att04_h3_r2 (h3) | 4.687e-06 | 0.006192 | 0.00371594 | -6.1204 | RF2_HOLD_JUMP_-6.1204PCT_OUTSIDE_PM5PCT |


## 4. Peak
- Diagnostic: **RF2 = 0.75330486 kN at u2 = 0.005812 mm** (cycle 12).
- Original incremental: 0.75308335 kN at 0.005850 mm -> diagnostic +0.0294% (+0.00022151 kN).
- Fixed mesh: 0.79323279 kN at 0.0062445714 mm -> diagnostic is -5.034% (94.966% of fixed peak).

## 5. Terminal
- Accepted terminal (cycle 22, cycle22_att01_h0_r2): u2 = 0.006188 mm, RF2 = 0.19475532 kN = **25.8535% of peak**. Complete fracture reached? **No** (`severance_achieved=false`; canonical 5% threshold not reached). Rejected cycle23 h0 endpoint reached RF2 0.003632 kN (0.482% peak) at u2 0.006225 but was rejected on hold gate.

## 6. Post-peak comparison (displacement at % of each curve's peak)
| curve | 75% u2 (mm) | 50% u2 (mm) | 25% u2 (mm) | 10% u2 (mm) | 5% u2 (mm) | full area from (0,0) (kN*mm) |
|---|---|---|---|---|---|---|
| fixed (1430160) | 0.007831 | 0.008432 | 0.008600 | 0.008600 | 0.008600 | 0.004128 |
| original incremental (1431138) | 0.006115 | 0.006319 | 0.006418 | 0.006437 | 0.006444 | 0.002606 |
| diagnostic (1431513, accepted) | 0.005967 | 0.006100 | not reached | not reached | not reached | 0.002463 |

- Fixed 25/10/5% crossings occur during the Step-1 zero-u2 hold plateau at u2=0.0086 mm (inc450..500); 50% and 75% crossings precede it on the descending branch.
- Diagnostic indicative crossings using rejected c23 h0 endpoint (not accepted): 25% 0.006188761447492526, 10% 0.006210932212943252, 5% 0.006218322468093495 mm.
- Common-u2 area up to 0.006188 mm: diagnostic 0.002463, original 0.002514, fixed 0.002562 kN*mm; diagnostic/fixed = 0.9613, original/fixed = 0.9813, diagnostic/original = 0.9796.
- Largest drops: fixed consecutive printed row 0.019518 kN (2.46% peak) at constant u2=0.0086 mm, with hold-plateau total 0.325670 kN (41.06% peak) across 51 printed states; original accepted 0.214131 kN (28.43% peak, c20->c21); diagnostic accepted 0.084277 kN (11.19% peak, c21->c22); diagnostic rejected c23 h0 donor->end 0.191123 kN (25.37% peak).
- Energy residual (exact donor curve): diagnostic peak 0.073% W, accepted terminal 8.855% W, rejected c23 h0 estimate 18.905% W; original peak 0.091% W, terminal 20.605% W; fixed receiver-formula peak +0.118% W, terminal +5.607% W.

## 7-8. Artifacts
- Overlay: `results/validation/adaptive_increment_controller_v1/figures/C1_POSTPEAK_RF_u_OVERLAY_20261225.png` (sha256 FB1D8F21B4CAF0D524AF5F2A9CAA623F27533C4BEBF97D477A7FC611CAC715F6)
- Final mesh-only: `results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C1_POSTPEAK/C1_POSTPEAK_final_c22_mesh_only.png` (sha256 25C6C7A134734A11F35DF3E22D1E9EA435340481CD60F266090CAE52793C31DC)
- Final damage-only: `results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C1_POSTPEAK/C1_POSTPEAK_final_c22_damage_only.png` (sha256 9899C10994AA6588DA13672368194F7700DF453D3AF105FBE47CAC0D993CCBA5)
- RF-u CSV from (0,0): `results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_POSTPEAK_RF_u_20261225.csv` (sha256 8BD54BBB77C62171C7AFBAD03D16B873B2DE869E28E4C01A43DCF152CB21B723)

## 10. Assessment
- Peak matching vs original: **slightly improved** (+0.0295%), vs fixed: **still ~5.03% below**.
- Post-peak matching: **worsened / clearly mismatched**. At 75% and 50% peak the diagnostic falls at smaller u2 than original incremental and far earlier than fixed; the accepted curve ends at 25.85% peak with no complete fracture, and strict rollback stops at the invariant Step-1 hold snap.
- A clean full Case 1 run from the initial coarse/disc mesh using the same generic settings is **not justified** by this evidence: it would only repeat the same deterministic pre-peak path (with early intervention active from cycle 1 since donor max_d=0.3003 >= 0.20) and encounter the same class of Step-1 hold snap; the matching defect (peak ~5% low and premature loss of load capacity vs fixed) remains unresolved. No new PBS job was submitted; thesis results are not replaced.
