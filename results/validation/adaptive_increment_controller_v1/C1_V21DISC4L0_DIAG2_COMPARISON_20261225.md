# Case 1 V21DISC4L0 DIAG2 fewer-transfer comparison (job 1431535.mmaster02)

## Resume & actual settings used
- resume accepted cycle 11: u2 0.005775 mm, RF2 0.750846 kN, max_d 0.616436; before original peak = True; resume_epoch 3.
- config snapshot content matches case1_v19.json (no diff); remesh interval 0.00015 mm; accepted cycle advances = [0.00015]; early_intervention enabled = False; late_stage enabled = False.
- generic Step-2 max increment option: requested 1.875e-05 mm; base Step-2 increments 8 -> effective 21 (table bound 1.8646599e-05 mm); actual Step-2 increment counts for accepted cycles {'cycle12_att01_h0_r3': 21, 'cycle13_att01_h0_r3': 21, 'cycle14_att01_h0_r3': 21, 'cycle15_att01_h0_r3': 21, 'cycle16_att01_h0_r3': 21, 'cycle17_att01_h0_r3': 21, 'cycle18_att01_h0_r3': 21, 'cycle19_att01_h0_r3': 21, 'cycle20_att01_h0_r3': 21, 'cycle21_att01_h0_r3': 21}; actual max Step-2 increment over all 14 new attempts = 1.85908e-05 mm (<= 1.875e-5 mm; all accepted intervals contained 21 solver increments >= 8).
- snap_exception enabled = True (original Case 1 policy: rf2 < 40% peak, healing 0, |E_fr hold jump| <= 10%, RF2 falling); hold gate +/-5.0%, max halvings 3, canonical severance 0.05 of peak unchanged.
- disc radius R=4*l0 unchanged; donor deck sha256 8DB817EE320BFA9B99A4F969007A628BBD2F7F9FAC6F1CE1FBCBA25B34C8B551; geometry, BCs, material, pinned UEL, refinement rule and h/path guards unchanged from case1_v16. Only authorized DIAG2 settings differ (advance 1.5e-4, Step-2 max increment option, early/late overrides disabled, resume c11, caps/tail target).

## Accepted/rejected cycles, guard triggers, snaps, healing, elements, time
- full history accepted total 21 (prefix c1-c11 inherited + new c12-c21); NEW accepted = 10 (c12..c21), NEW rejected = 4 (all cycle 22 h0-h3), total new attempts/remesh-transfer events = 14; from cycle 11 events = accepted 10, rejected 4, total 14.
- status STOPPED_PHYSICAL_SNAP_EVENT / GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW; severance achieved False.
- snap_exception applied count = 0; snaps accepted = 0 (no accepted snap exception; rejected c22 attempts hold jump -5.0682%, gate breach). d-healing / h-healing = 0 / 0.
- guard-triggered early remeshes performed = 0; path-ahead guard rejections = 0; h-guard extra-refinement attempts = 10: ['cycle15_att01_h0_r3', 'cycle16_att01_h0_r3', 'cycle18_att01_h0_r3', 'cycle19_att01_h0_r3', 'cycle20_att01_h0_r3', 'cycle21_att01_h0_r3', 'cycle22_att01_h0_r3', 'cycle22_att02_h1_r3', 'cycle22_att03_h2_r3', 'cycle22_att04_h3_r3'].
- **Guard-policy deviation:** No automatic early-remesh-on-guard action was implemented/performed: every accepted cycle used the planned 1.50e-4 mm interval. Independent snapshot audit shows damage outside refined (h>l0/2) elements at cycles 15,17,18,19,20,21 (max d 0.162 at c15 rising to 0.532 at c21) and tip-to-nearest-coarse-element-centroid distance below 2*l0 at cycle20 (0.81 l0) and cycle21 (1.04 l0). Those requested safety conditions were not converted into earlier remeshes. The driver's existing h-guard instead refined the scheduled remesh further (required extra levels at c15,c16,c18,c19,c20,c21 and all c22 attempts) while keeping the interval; path-ahead guard did not reject any attempt; rejected c22 retries used rollback-halved intervals 7.50e-5/3.75e-5/1.875e-5 after the hold-gate breach, not guard-triggered early remeshes.
- snapshot guard conditions (all 10 new accepted snapshots): damage outside refined (h>l0/2) nodes at cycles ['cycle15_att01_h0_r3', 'cycle17_att01_h0_r3', 'cycle18_att01_h0_r3', 'cycle19_att01_h0_r3', 'cycle20_att01_h0_r3', 'cycle21_att01_h0_r3']; tip within 2*l0 of nearest coarse element centroid at cycles ['cycle20_att01_h0_r3', 'cycle21_att01_h0_r3']; secondary separated hotspot cycles (d>=0.30 connected components >1) = [] (multi_hotspot refinement disabled, same as case1_v16).
- final accepted cycle21_att01_h0_r3: 10924 elems (Q4 5138, T3 5786, nodes 8169); rejected c22 h0 mesh had 12267 elems.
- new solver time total 3604.9 s (accepted 2449.1 s, rejected 1155.8 s); driver wall 3982.7 s; procedure PBS walltime 01:06:30 (3990 s), CPUT 01:05:14, Exit 0.

## Peak & terminal
- **Diagnostic solver-increment peak: 0.77496236 kN at u2 0.00606908 mm** (cycle 13, step 2 increment 11; 2 accepted remesh/transfer events from c11, 2 all attempts). vs fixed 0.79323279 kN: -2.3033%; vs original 0.75308335 kN: +2.9053%; vs half-advance 0.75330486 kN: +2.8750%.
- Driver gate / accepted-endpoint peak: 0.76574477 kN at u2 0.005925 mm (cycle 12, 1 accepted events from c11); vs fixed -3.4653%.
- Terminal accepted: attempt cycle21_att01_h0_r3, u2 0.007275 mm, RF2 0.45831187 kN = 59.1399% of solver-increment peak (59.8518% of driver gate peak); complete fracture = False (NOT severed).
- Rejected c22 h0 reached endpoint RF2 0.38831960 kN = 50.1082% solver peak / 50.7114% gate peak at u2 0.007425, but was rejected (RF2_HOLD_JUMP -5.0682% outside +/-5%; snap exception not eligible because endpoint/hold RF2 is above 40% peak).
- References: fixed terminal 0.00195973 kN (0.2471% peak) at u2 0.009734; original c21 0.00387053 kN (0.5140%) at u2 0.006450 (severed); half-advance c22 0.19475532 kN (25.8535%) at u2 0.006188 (not severed).

## Force-fraction displacements and remesh/transfer event counts (events: accepted/all-attempts from c11)
| curve | 75% | 50% | 25% | 10% | 5% |
|---|---|---|---|---|---|
| fixed | 0.007831 | 0.008432 | 0.008600 | 0.008600 | 0.008600 |
| original | 0.006115 | 0.006319 | 0.006418 | 0.006437 | 0.006444 |
| half-advance | 0.005967 | 0.006100 | not reached | not reached | not reached |
| diagnostic (increment) | 0.006975 | not reached | not reached | not reached | not reached |
| diagnostic events | 8/8 | - | - | - | - |
- diagnostic 75% crossing occurred in cycle 19 (step 2, inc 18); 50/25/10/5% were not reached before the run stopped at 59.14% solver peak.
- endpoint-curve 75% displacement = 0.006974.

## Every Step-1 hold jump and cumulative transfer-associated force change
|cycle|attempt|accepted|advance_mm|donor RF2 kN|Step-1 hold-end RF2 kN|Δhold kN|hold jump %|cum accepted Δhold kN|cum % of c11 RF2|
|---|---|---|---|---|---|---|---|---|---|
|12|cycle12_att01_h0_r3|True|0.00015|0.75084616|0.75067520|-0.00017096|-0.0228|-0.00017096|-0.0228|
|13|cycle13_att01_h0_r3|True|0.00015|0.76574477|0.76349973|-0.00224504|-0.2932|-0.00241600|-0.3218|
|14|cycle14_att01_h0_r3|True|0.00015|0.76392102|0.75411395|-0.00980707|-1.2838|-0.01222307|-1.6279|
|15|cycle15_att01_h0_r3|True|0.00015|0.74985734|0.73953661|-0.01032073|-1.3764|-0.02254380|-3.0025|
|16|cycle16_att01_h0_r3|True|0.00015|0.72885424|0.71617465|-0.01267959|-1.7397|-0.03522339|-4.6912|
|17|cycle17_att01_h0_r3|True|0.00015|0.70139545|0.68833432|-0.01306113|-1.8622|-0.04828452|-6.4307|
|18|cycle18_att01_h0_r3|True|0.00015|0.66760360|0.65143201|-0.01617159|-2.4223|-0.06445611|-8.5845|
|19|cycle19_att01_h0_r3|True|0.00015|0.62472857|0.60549134|-0.01923723|-3.0793|-0.08369334|-11.1465|
|20|cycle20_att01_h0_r3|True|0.00015|0.57397978|0.55433306|-0.01964672|-3.4229|-0.10334006|-13.7631|
|21|cycle21_att01_h0_r3|True|0.00015|0.51952171|0.49872050|-0.02080121|-4.0039|-0.12414127|-16.5335|
|22|cycle22_att01_h0_r3|False|0.00015|0.45831187|0.43508367|-0.02322820|-5.0682|||
|22|cycle22_att02_h1_r3|False|7.5e-05|0.45831187|0.43508367|-0.02322820|-5.0682|||
|22|cycle22_att03_h2_r3|False|3.75e-05|0.45831187|0.43508367|-0.02322820|-5.0682|||
|22|cycle22_att04_h3_r3|False|1.875e-05|0.45831187|0.43508367|-0.02322820|-5.0682|||

## Largest drops
- fixed largest consecutive printed row: drop 0.01951823 kN (2.461% peak), u2 0.008600->0.008600 (Δu2 0)
- original accepted endpoint: drop 0.21413114 kN (28.434% peak), u2 0.006412->0.006450 (Δu2 3.75e-05)
- half-advance accepted endpoint: drop 0.08427727 kN (11.188% peak), u2 0.006150->0.006188 (Δu2 3.75e-05)
- diagnostic accepted full-increment: drop 0.00355544 kN (0.459% peak), u2 0.007125->0.007125 (Δu2 0)
- diagnostic accepted endpoint: drop 0.06120984 kN (7.994% peak), u2 0.007125->0.007275 (Δu2 0.00015)
- rejected cycle22_att01_h0_r3 (advance 0.00015): donor 0.45831187 -> end 0.38831960 kN, drop 0.06999227 kN (9.032% solver peak); reasons ['RF2_HOLD_JUMP_-5.0682PCT_OUTSIDE_PM5PCT']
- rejected cycle22_att02_h1_r3 (advance 7.5e-05): donor 0.45831187 -> end 0.41153686 kN, drop 0.04677501 kN (6.036% solver peak); reasons ['RF2_HOLD_JUMP_-5.0682PCT_OUTSIDE_PM5PCT']
- rejected cycle22_att03_h2_r3 (advance 3.75e-05): donor 0.45831187 -> end 0.41707024 kN, drop 0.04124163 kN (5.322% solver peak); reasons ['RF2_HOLD_JUMP_-5.0682PCT_OUTSIDE_PM5PCT']
- rejected cycle22_att04_h3_r3 (advance 1.875e-05): donor 0.45831187 -> end 0.41625635 kN, drop 0.04205552 kN (5.427% solver peak); reasons ['RF2_HOLD_JUMP_-5.0682PCT_OUTSIDE_PM5PCT']

## Curve area/work and energy-balance residual (diagnostic 1 definitions)
- full area from (0,0), kN*mm: fixed 0.004128; original 0.002606; half-advance 0.002463; diagnostic endpoint 0.003248; diagnostic per-increment curve 0.003250; donor preload 0.001662.
- common u2 [0, 0.006188] mm: fixed 0.002562; original 0.002514; half-advance 0.002463; diagnostic endpoint 0.002557; ratios diagnostic/fixed 0.9980, diagnostic/original 1.0170, diagnostic/half-advance 1.0382.
- energy residual definition: W_ext = trapezoid of RF2(u2) from (0,0) using exact coarse-donor Step-1 inc0-99 + accepted cycle endpoints; residual = W_ext - (E_el+E_fr) at accepted state (same as diagnostic 1).
- energy residual %W: diagnostic c12 gate-peak endpoint 0.0767% (RF2 0.765745, u2 0.005925); c13 endpoint containing solver peak 0.4684% (RF2 0.763921, u2 0.006075); terminal 11.6797% at u2 0.007275.
- reference residuals: original peak 0.0907%, terminal 20.6046%; half-advance peak 0.0728%, terminal 8.8554%; fixed peak 0.1180% (Step-1 inc220), terminal 5.6068% (Step-2 inc500).

## Artifacts
- RF-u CSV: results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_DIAG2_RF_u_20261225.csv (sha256 F7564F4C4CD1807AA57841E35BC4E592EF6EB2CCE1945EAD154E1AEBB9C42829)
- transfer events CSV: results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_DIAG2_transfer_events_20261225.csv (sha256 F1005E20B80B1F922157FC314E90C1B61881C4508F41E07DFF5FEF54318A2B97)
- overlay PNG: results/validation/adaptive_increment_controller_v1/figures/C1_DIAG2_RF_u_OVERLAY_20261225.png (sha256 48620C2EAEE350C101D5E9C984F35891E1F3D59F97B2060B36BF8568828D09D2)
- final mesh-only PNG: results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C1_DIAG2/C1_DIAG2_final_c21_mesh_only.png
- final damage-only PNG (inferno, d=0-1, colour bar label "Phase-field damage, d"): results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C1_DIAG2/C1_DIAG2_final_c21_damage_only.png
- evidence dir: results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v21disc4l0_diag2

## Assessment
- Fewer transfers clearly **improved peak and early post-peak matching** versus both original incremental and half-advance diagnostic 1: solver-increment peak 0.77496236 kN is -2.303% vs fixed vs original -5.06% and half-advance -5.03%; the 75% crossing moved to u2 0.006975 vs original 0.006115 and half-advance 0.005967; common-u2 area ratio diagnostic/fixed = 0.9980 (vs original 0.9813, half 0.9613).
- However the run **did not complete fracture**: it stopped at accepted cycle 21 (u2 0.007275, RF2 0.45831187 kN, 59.14% solver peak / 59.85% gate peak) after all four cycle-22 attempts were rejected by an identical -5.0682% Step-1 hold jump outside the +/-5% gate while above the 40% snap-exception eligibility; energy residual rose to 11.68% W. Snapshot guard audit also shows damage outside refined elements from c15 and tip within 2*l0 of a coarse element centroid at c20/c21, with no early-remesh action taken.
- Therefore fewer transfers is strongly favoured for peak and early post-peak matching, but a clean full Case 1 run is **NOT yet justified** until the cycle-22 hold-gate stop and late-stage refined-coverage/guard behavior are resolved without weakening any gate. Thesis Case 1 result is not replaced.
