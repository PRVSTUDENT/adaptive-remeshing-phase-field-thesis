# Case 1 guard-fixed autodrive 1431562 final harvest

- PBS `1431562.mmaster02` `PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX`: **F, Exit 0**, mediumq, walltime **03:14:01** (qstat 11641 s; reported elapsed 11638 s), cput 03:10:31.
- Stopped **cycle 25** `STOPPED_COVERAGE_GUARD_LIMIT` (`COVERAGE_GUARD_MAX_HALVINGS_10_PRESERVE_FOR_REVIEW`); last accepted **cycle 24** `cycle24_att03_h1_r5`.
- Final `u2=0.007125 mm`, `RF2=0.44558794 kN` = **58.1901%** of gate peak; complete fracture **NO** (threshold 0.038287 kN).
- Solver-increment peak **0.77496236 kN** at `u2=0.0060690843 mm`; gate endpoint peak **0.76574477 kN** at 0.005925 mm; fixed 1430160 peak **0.79323279 kN** at 0.0062445714 mm. Solver peak delta vs fixed **-0.01827043 kN (-2.3033%)**; gate delta -0.02748802 kN (-3.4653%).
- Accepted cycles total history 24 (8 new c17-c24); rejected 27 (all new c17-c25). Guard: c17-c24 each 1 halving + 1 enlargement (level 1), accepted at h1/enlarge1; c25 11 halvings h0-h10 stop. 8 enlargements total; 19 halving-policy rejections. Job ran pre-combined-rejection guard patch.
- Healing 0/0 all rows; no snap exception/documented snap accept.
- Elements accepted max/final **13,450** (4,990 Q4 + 8,460 T3, 9,358 nodes).
- Cost: continuation cycles17-25 **11630.334 s** incl rejected **9295.241 s** (solver rejected 8431.588 s); earlier diagnostic history pre-c17 **3582.728 s**; recorded history total **15213.062 s**.
- RF-u CSV: `C1_V21DISC4L0_FINAL_RF_u_FROM_ZERO_20261226.csv`; overlay: `C1_FINAL_RF_u_OVERLAY_20261226.png`; mesh: `C1_FINAL_cycle24_mesh_only.png`; damage: `C1_FINAL_cycle24_damage_only.png`. Thesis Case 1 result not replaced.
