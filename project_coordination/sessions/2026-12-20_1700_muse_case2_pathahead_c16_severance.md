# CASE2_PATHAHEAD_RERUN_V1 — Cycle C16: snap exception #4 + FULL SEVERANCE (RF2_end 0.000362 kN = 0.061% peak)

- **Coordinator / sole writer**: Command Code (Muse / muse-ember-1.1)
- **Prior review**: `HND-C22R-ADAPTINC-C2PA-C15-20261220-051` APPROVE/CONTINUE snap exception #3 + standing snap-exception protocol; C16 from C15 post-snap hold-end, du2 +0.0006
- **Task**: `CASE2_PATHAHEAD_RERUN_V1` — master goal **OPEN**

## Cycle C16 (1430706 DC / 1430707 SOLVE) — snap exception #4 documented; FULL SEVERANCE observed

- Package `P1_case2_pa_c16_u008672_entryq` (`PK_C2_PA_C16_U008672`): donor C15 post-snap hold-end S1 Inc10 (u2=0.008072, RF2=0.35362714, max_d=1.0); receiver 70,113 el (13,313 Q4 + 56,800 T3, 42,068 nodes, 0 ties, hole untouched); du2=+0.0006 (60 inc) -> u2_adv 0.008672; single-pass offline RF2 -2.206%. DC `1430706` Ex0; SOLVE `1430707` Ex0 walltime 01:12:02 cput 01:11:22; sta complete; 0 cutbacks.
- **Hold (snap exception #4, standing protocol)**: inc1 RF2 -1.1094%; hold-end RF2 **-10.8749%** (0.35362714 -> 0.31517041 kN), E_el -10.9394%, E_fr **+8.842%**, healing **0/0** (`min_dd=0.0`, `min_dh=0.0`); rollback gate breach documented under Muse 051 standing snap-exception protocol (healing 0, converged, E_fr rise).
- **Hard gate**: 70/70 frames; 2 hold + 60 advance triggers; first trigger S1 Inc9 (u2=0.008072, RF2=0.3190371, lookahead h/l0 0.80985, boundary false, annulus false, tip (0.873735,0.640217), tip-to-coarse-edge 0.0262639); 61 held-out tail frames.
- **Advance end / SEVERANCE**: S2 Inc60 u2=0.008672, **RF2_end 0.00036237 kN** (0.0609% of campaign peak 0.59529123 kN; severance threshold <=0.02976456 kN), max_d 1.0, tip (1.0, 0.670000) at the right edge, n_nodes_ge_0.5 = 3616, E_el 1.57e-6 kNmm, E_fr 1.8708e-3 kNmm. Crack traversed the remaining ligament to the right edge — **full severance**.
- **Artifacts**: `C2_PA_C16_SNAP_EXCEPTION_1430707.json`, `C2_PA_C16_CYCLE_METRICS.json`, `C2_PA_C16_FRAME_GATE_AUDIT.csv`, figures `fig_c2_pa_c16_{mesh,damage}.{png,pdf}`, package `P1_case2_pa_c16_u008672_entryq/**`, campaign state updated (snap exception #4 + severance_observed).
- **Next**: handoff `HND-C22R-ADAPTINC-C2PA-C16-20261220-052` for Muse confirmation of Case 2 severance; then immediately begin Case 1 + Case 4 path-ahead (disjoint folders, free read-only subagents, guarded scripts) per queued owner task. Master goal remains **OPEN**.
