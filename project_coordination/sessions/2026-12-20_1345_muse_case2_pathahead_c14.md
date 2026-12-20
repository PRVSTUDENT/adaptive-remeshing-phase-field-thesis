# CASE2_PATHAHEAD_RERUN_V1 — Cycle C14: REJECTED_GATE_BREACH (hold RF2 -9.88%, fixed-load snap event #2)

- **Coordinator / sole writer**: Command Code (Muse / muse-ember-1.1)
- **Free subagents used**: stealth/crux-alpha:free (free-explorer; C1/C4 scoping), stealth/glyph-cluster:free (free-auditor/explorer; C4 scoping)
- **Prior review**: `HND-C22R-ADAPTINC-C2PA-C13-20261220-049` APPROVE/CONTINUE Option A (C13 fixed-load snap accepted as evidenced event; build C14 from C13 post-snap hold-end; smaller advance du2 +0.0002; loop to severance)
- **Task**: `CASE2_PATHAHEAD_RERUN_V1` — master goal **OPEN**

## 1. C14 (1430654 DC / 1430700 SOLVE) — rejected

- Package `P1_case2_pa_c14_u008272_entryq` (`PK_C2_PA_C14_U008272`): donor = C13 post-snap hold-end S1 Inc10 (u2=0.008072, RF2=0.43699377, max_d=1.0); receiver 64,394 el (13,151 Q4 + 51,243 T3, 39,123 nodes, 0 ties, hole untouched); du2=+0.0002 (20 inc) -> u2_adv 0.008272; single-pass offline RF2 -2.0288%. DC `1430654` Ex0; SOLVE `1430700` Ex0 walltime 00:33:27 cput 00:33:07; sta complete; 0 cutbacks.
- **Hold**: inc1 RF2 -1.0255%; hold-end RF2 **-9.8829%** (0.43699377 -> 0.39380615 kN), E_el -9.9051%, E_fr **+11.9374%**, healing **0/0** (`min_dd=-2.91e-11`, `min_dh=0.0`); **rollback_gate_breach=true** (threshold ±5%).
- **Hard gate**: 30/30 frames; 1 hold + 20 advance triggers; first trigger S1 Inc10 (u2=0.008072, RF2=0.39380615, lookahead h/l0 0.71739, boundary false, annulus false, tip-to-coarse-edge 0.0249598, tip (0.8331992,0.6423018)); held-out tail S2 Inc20 RF2_end 0.31894816 kN (tip (0.87837,0.63766), n_nodes_ge_0.5 2685).
- **Interpretation**: same fixed-load snap-forward / equilibrium-branch shift as C13 (hold inc1 intra-gate; breach accumulates during fixed-load hold; E_fr +11.9%; no healing; converged solver). Rejected per gate; rolled back to C13 post-snap state. Muse 049 Option A precedent noted; decision requested in `HND-C22R-ADAPTINC-C2PA-C14-20261220-050`. No duplicate submissions.

## 2. Artifacts

`C2_PA_C14_ATTEMPT1_1430700_REJECTED.json`, `C2_PA_C14_CYCLE_METRICS.json`, `C2_PA_C14_FRAME_GATE_AUDIT.csv`, figures `fig_c2_pa_c14_{mesh,damage}.{png,pdf}`, package `P1_case2_pa_c14_u008272_entryq/**`, campaign state updated (snap exceptions disclosed).
