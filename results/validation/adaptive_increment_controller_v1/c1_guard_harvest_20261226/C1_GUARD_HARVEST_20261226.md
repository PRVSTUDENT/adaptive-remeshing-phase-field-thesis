# Case 1 DIAG2 coverage-guard job 1431540 harvest

- Job `PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2_GUARD` (`1431540.mmaster02`): Exit 0, walltime 22:47 (1367 s), cput 22:00; PBS F.
- Final status: **STOPPED_COVERAGE_GUARD_LIMIT** (`COVERAGE_GUARD_MAX_HALVINGS_10_PRESERVE_FOR_REVIEW`); complete fracture/severance: **NO**; thesis Case 1 result not replaced.
- Accepted cycles in history: 1–16 (0 new accepted cycles this continuation); final accepted c16: u2 0.006525 mm, RF2 **0.70139545 kN**, **91.5965%** of gate peak 0.76574477 kN and **90.5070%** of diagnostic solver-increment peak 0.77496236 kN.
- Peak: solver-increment **0.77496236 kN** at u2 0.00606908 mm (diag2 c13, unchanged); gate peak 0.76574477 kN at c12. vs fixed 0.79323279 kN: -2.3033%; vs original 0.75308335: +2.9053%; vs diag1 0.75330486: +2.8750%; vs diag2: 0.0000%.
- Guard rejections/halvings: **11** all `REJECTED_COVERAGE_GUARD`, halving levels 0–10; stopped at `max_coverage_halvings=10`; reasons: {'COVERAGE_DAMAGE_OUTSIDE_REFINED_4_NODES_MAXD_0.1842': 1, 'COVERAGE_COARSE_ELEMENT_AHEAD_4L0_29_ELEMS_MAXH_0.006251MM': 1, 'COVERAGE_TIP_WITHIN_2L0_COARSE_BOUNDARY_0.014030MM_1.871L0': 1, 'COVERAGE_COARSE_ELEMENT_AHEAD_4L0_6_ELEMS_MAXH_0.004915MM': 1, 'COVERAGE_COARSE_ELEMENT_AHEAD_4L0_2_ELEMS_MAXH_0.004915MM': 9}.
- Outside-refined damage: first c17 rejection had 4 nodes outside refined (max d 0.1842), 29 coarse elements within 4*l0 ahead (max h 0.006251 mm > l0/2 0.00375), tip-to-coarse boundary 1.871 l0; final h10 rejection had 0 outside-refined nodes, 2 coarse ahead elements (max h 0.004915 mm), tip boundary 3.069 l0.
- Healing: d/h = 0/0 accepted and rejected; snaps applied = 0; rejected attempts snap ineligible (`BREACH_NOT_HOLD_JUMP_ONLY`).
- Elements: final accepted c16 **6,393** (3,921 Q4, 2,472 T3, 5,295 nodes); rejected c17 mesh 7,069 elements; accepted history range 4,040–6,393.
- Cost: this job's 11 c17 rejections total cycle 1362.0 s (preprocess 74.4 s, Abaqus solve 1208.6 s, postprocess 78.9 s); PBS walltime 22:47, cput 22:00; recorded-history totals include donor 988.1 s and accepted cycles (driver 4944.7 s total).
- Comparison table: C1_GUARD_COMPARISON_20261226.csv; overlay: C1_GUARD_RF_u_OVERLAY_20261226.png; final mesh-only: C1_GUARD_final_c16_mesh_only.png; damage-only: C1_GUARD_final_c16_damage_only.png.
