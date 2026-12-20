# CASE2_PATHAHEAD_RERUN_V1 — Cycle C13 attempt 1: REJECTED_GATE_BREACH (hold RF2 -9.51%, fixed-load snap event)

- **Coordinator / sole writer**: Command Code (Muse / muse-ember-1.1)
- **Free subagents used**: stealth/crux-alpha:free (free-explorer), stealth/glyph-cluster:free (free-auditor)
- **Task**: `CASE2_PATHAHEAD_RERUN_V1` — master goal **OPEN**
- **Prior review**: `HND-C22R-ADAPTINC-C2PA-C12-20261220-048` APPROVE/CONTINUE: continue cycles from C12 cutoff with smaller advance (hold near gate).

## 1. C13 attempt 1 (1430650 DC / 1430651 SOLVE) — rejected

- Package `P1_case2_pa_c13_u008472_entryq` (`PK_C2_PA_C13_U008472`): donor C12 accepted cutoff S2 Inc3 (u2=0.008072, RF2=0.48291966, max_d=1.0, tip (0.7877433,0.6425602)); receiver 61,075 el (13,154 Q4 + 47,921 T3, 37,463 nodes, 0 ties, hole untouched); du2=+0.0004 (40 inc) -> u2_adv 0.008472; single-pass offline RF2 -1.928%. DC `1430650` Ex0 00:00:35; SOLVE `1430651` Ex0 walltime 00:51:34 cput 00:51:03; sta complete; 0 cutbacks.
- **Hold**: inc1 RF2 -0.9621%; hold-end RF2 **-9.5100%** vs donor (0.48291966 -> 0.43699377 kN), E_el -9.5561%, E_fr **+14.5106%**, healing d/h **0/0** (`min_dd=-4.66e-10`, `min_dh=0.0`); **rollback_gate_breach = true** (threshold ±5%).
- **Hard gate**: 50/50 frames audited; 3 hold triggers + 40 advance triggers; first trigger Step-1 Inc8 (u2=0.008072, RF2=0.44600021, lookahead h/l0 0.57473, boundary false, annulus false, tip-to-coarse-edge 0.0268072, tip (0.80648,0.6411512)).
- **Tip trajectory**: donor (0.7877433,0.6425602) -> S1 Inc8 (0.80648,0.6411512) -> S2 Inc40 (0.9043785,0.6383278), n_nodes_ge_0.5 2602; advance tail RF2_end 0.27635918 kN at u2=0.008472 (held-out).
- **Classification**: evidence supports a genuine fixed-load crack extension / equilibrium-branch shift revealed by the refined receiver during fixed-load hold (tip +0.019 mm at constant u2, E_fr +14.5%, no healing, converged solver), i.e. a snap-type event rather than a transfer/healing defect. Per rollback-on-gate-breach protocol: reject cycle, roll back to accepted C12 state (donor S2 Inc3), preserve all evidence; retry lineage records the protocol-prescribed halved advance (+0.0002) but notes hold is fixed-load and independent of Step-2 advance (identical receiver mesh/transfer -> deterministic repeat expected). No retry submitted pending Muse decision (HND-C22R-ADAPTINC-C2PA-C13-20261220-049).
- **Artifacts**: `C2_PA_C13_ATTEMPT1_1430651_REJECTED.json`, `C2_PA_C13_CYCLE_METRICS.json`, `C2_PA_C13_FRAME_GATE_AUDIT.csv`, figures `fig_c2_pa_c13_{mesh,damage}.{png,pdf}`, package `P1_case2_pa_c13_u008472_entryq/**`, campaign state updated.

## 2. Next

Publish C13 rejection/snap-event handoff `HND-C22R-ADAPTINC-C2PA-C13-20261220-049` to Muse; execute the next instruction (bounded halved-advance retry vs snap-event acceptance/re-strategy). Master goal remains **OPEN**.
