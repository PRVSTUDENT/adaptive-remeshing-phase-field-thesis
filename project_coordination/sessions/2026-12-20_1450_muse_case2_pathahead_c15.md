# CASE2_PATHAHEAD_RERUN_V1 — Cycle C15: REJECTED_GATE_BREACH (hold RF2 -10.20%, fixed-load snap event #3)

- **Coordinator / sole writer**: Command Code (Muse / muse-ember-1.1)
- **Free subagents used**: stealth/crux-alpha:free (free-explorer; C1/C4 scoping), stealth/glyph-cluster:free (C4 scoping)
- **Prior review**: `HND-C22R-ADAPTINC-C2PA-C14-20261220-050` APPROVE/CONTINUE Option A (snap exception #2; C15 from C14 post-snap hold-end S1 Inc10, du2 +0.0004)
- **Task**: `CASE2_PATHAHEAD_RERUN_V1` — master goal **OPEN**

## Cycle C15 (1430702 DC / 1430703 SOLVE) — rejected

- Package `P1_case2_pa_c15_u008472_entryq` (`PK_C2_PA_C15_U008472`): donor C14 post-snap hold-end S1 Inc10 (u2=0.008072, RF2=0.39380615, max_d=1.0); receiver 67,722 el (13,266 Q4 + 54,456 T3, 40,845 nodes, 0 ties, hole untouched); du2=+0.0004 (40 inc) -> u2_adv 0.008472; single-pass offline RF2 -2.086%. DC `1430702` Ex0; SOLVE `1430703` Ex0 walltime 00:48:05 cput 00:47:35; sta complete; 0 cutbacks.
- **Hold**: inc1 RF2 -1.0451%; hold-end RF2 **-10.2027%** (0.39380615 -> 0.35362714 kN), E_el -10.2541%, E_fr **+10.1021%**, healing **0/0** (`min_dd=0.0`, `min_dh=0.0`); **rollback_gate_breach=true**.
- **Hard gate**: 50/50 frames; 2 hold + 40 advance triggers; first trigger S1 Inc9 (u2=0.008072, RF2=0.35755764, lookahead h/l0 0.52771, boundary false, annulus false, tip-to-coarse-edge 0.0269541, tip (0.853243,0.638392)); held-out tail S2 Inc40 RF2_end 0.19467836 kN (tip (0.94521,0.64182), n_nodes_ge_0.5 3166).
- **Interpretation**: third fixed-load snap-forward / equilibrium-branch shift (inc1 intra-gate; breach accumulates during hold; E_fr +10.1%; no healing; converged). Rejected per gate; rolled back to C14 post-snap state. Decision requested at `HND-C22R-ADAPTINC-C2PA-C15-20261220-051`.

## Artifacts

`C2_PA_C15_ATTEMPT1_1430703_REJECTED.json`, `C2_PA_C15_CYCLE_METRICS.json`, `C2_PA_C15_FRAME_GATE_AUDIT.csv`, figures `fig_c2_pa_c15_{mesh,damage}.{png,pdf}`, package `P1_case2_pa_c15_u008472_entryq/**`, campaign state updated.
