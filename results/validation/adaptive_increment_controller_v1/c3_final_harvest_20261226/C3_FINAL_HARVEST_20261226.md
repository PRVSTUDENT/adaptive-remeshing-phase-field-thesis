# Case 3 final harvest â€” Variant B continuation 1431555 and fixed BAND8 1431457

## Variant B continuation 1431555
- PBS `1431555.mmaster02` `PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R2`: **F, Exit 0**, queue longq, walltime **03:04:37** (11077 s), cput 03:02:06, mem 29,950,652 kb, mnode053/0; **not severed**.
- Status `STOPPED_COVERAGE_GUARD_LIMIT` â€” `COVERAGE_GUARD_MAX_HALVINGS_8_PRESERVE_FOR_REVIEW` at cycle 7 (9 coverage-guard rejections h0â€“h8; damage outside refined persisted 7 nodes max d 0.2043 + 16 coarse ahead max h 0.2423 + tip boundary 1.987*l0).
- Accepted cycles total history: **6** (c1â€“c6; this continuation accepted c5 and c6); rejected total 24 (this continuation 17).
- Final accepted c6 `cycle06_att04_h3_r2` **ACCEPTED_DOCUMENTED_SNAP** (hold jump -5.1551%, healing 0/0, RF2 falling): u2 **0.071380951 mm**, RF2 **3.9014177 kN**, **82.0387%** of endpoint peak 4.7555836 kN (**80.0812%** of solver peak 4.8718279 kN). Complete fracture RF2<=5%: **NO**.
- Peak retained: solver increment **4.8718279 kN** at u2 0.067725638 mm cycle 3 Step2 inc6; endpoint **4.7555836 kN** at u2 0.067865326 mm cycle 3.
- Guard: c5 3 halvings then coarse-ahead-only -> enlarge level1 (rejected) -> enlarge level2 (accepted, 0 coarse ahead/0 outside/0 coarse boundary 5.764*l0, elems 16252); c6 3 halvings then accepted documented snap at 17620 elems; c7 9 halvings stop. Accepted outside damage 0; healing 0/0; no strict snap exception; documented snapshot accept c6 only.
- Elements: donor 6,954; accepted c1â€“c6 = 7,252, 7,757, 9,185, 10,755, 16,252, 17,620; final c6 **17,620** (11944 Q4 + 5676 T3, 15000 nodes); c7 rejected mesh 19,139.
- Cost incl rejected: PBS walltime 11077 s; continuation cycles5â€“7 new attempts: total **11071.922 s** (pre 4550.195 s, solver 6192.923 s, post 328.658 s; rejected 9977.404 s); recorded history totals incl inherited c1â€“c4: 16826.224 s.
- Crack path: notch tip (10,70) to final tip **(18.218,69.453)**; central hole **not reached** (no central-hole arrival/re-nucleation), all 3 holes untouched; damaged components d>=0.5: 1; tip-to-central-hole-rim distance 15.976 mm. Minimum principal path issue: `No central-hole arrival/re-nucleation on Variant B; crack remains notch-tip initiated at x~18.14,y~69.53; all holes untouched.`

## Fixed Case 3 BAND8 1431457
- PBS `1431457.mmaster02` `PK_NORM_R3_CASE3_BAND8_EQ`: **F, Exit 0**, queue longq, walltime **45:56:14** (165374 s), cput 45:54:09, mem 7,194,420 kb, mnode003/0; STA completed.
- Peak **4.820729 kN** at u2 **0.07055151 mm**; terminal u2 **0.345606 mm**, RF2 **0.0030734671 kN** = **0.06376%** of peak; **complete fracture reached (severed)**.
- Mesh: **152,876 CPE4 elements / 153,675 nodes**. Final images and full RF-u curve from (0,0) (1184 points incl origin; 1183 DAT rows).
- Crack path: notch tip (10,70) -> central hole upper-left rim (~35.75,60.74, ~94Â°) -> traverses central hole -> re-nucleates lower-right rim (~46.3,47) -> right boundary exit **(65.0,43.9)**; separate lower-pin-hole damage cluster (57 elems d>=0.5); upper pin hole intact. Details in `C3_FIXED_1431457_FINAL_HARVEST_20261226.json`.

## Artifacts
- Variant B RF-u: `C3_V21DISC6L0_FINAL_RF_u_from_zero_20261226.csv`; fixed RF-u: `C3_FIXED_1431457_FINAL_RF_u_FROM_ZERO_20261226.csv`; overlay: `C3_FINAL_RF_u_OVERLAY_20261226.png`
- Variant B final images: `C3_V21DISC6L0_FINAL_cycle06_mesh_only.png`, `C3_V21DISC6L0_FINAL_cycle06_damage_only.png`
- Fixed final images: `C3_FIXED_1431457_FINAL_mesh_only.png`, `C3_FIXED_1431457_FINAL_damage_only.png`
- JSON reports: `C3_V21DISC6L0_FINAL_HARVEST_20261226.json`, `C3_FIXED_1431457_FINAL_HARVEST_20261226.json`

## Case 1 guard-fixed continuation submission
- PBS **1431562.mmaster02** PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX submitted **R mediumq** (64 GB / 36 h, mnode005/1) at 2026-12-26 12:01:10 local after duplicate check (only 1431472 active) and datacheck PASS_BOTH; resume c16 u2 0.006525 mm / RF2 0.70139545 kN / 6393 elements. Receipt: C1_GUARD_CYCLE16_SUBMISSION_20261226.json; preflight proof committed in package. Case2 fixed 1431472 untouched.

