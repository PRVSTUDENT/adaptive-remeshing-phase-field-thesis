# CASE2_PATHAHEAD_RERUN_V1 — Cycle C10 (Post-Hole Reloading)

- **Coordinator / sole writer**: Gemini Helium (High)
- **Task**: `CASE2_PATHAHEAD_RERUN_V1` (branch `exp/method-c-adaptive-increment-controller-v1-r3`)
- **Goal**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` — **OPEN**
- **Prior review reconciled**: `HND-C22R-ADAPTINC-C2PA-C09-20261220-045` — **APPROVE / CONTINUE**
- **New HPC submissions this entry**: 2 (`1430623` DC, `1430624` SOLVE; cumulative PBS 202).

## Cycle C10 (`P1_case2_pa_c10_u007132_entryq`, `PK_C2_PA_C10_U007132`)

- **Donor**: C09 accepted cutoff S2 Inc 30 (`1430619.mmaster02`, `u2=0.006632 mm`, `RF2=0.44953894 kN`, `max_d=1.0`, tip `(0.6059606, 0.5602195)`, `tip_to_hole_rim_mm=0.0`).
- **Receiver**: **51,425 el** (`12,552 Q4 + 38,873 T3`, `32,321` nodes, `0` hanging ties, hole untouched `min_node_r=0.0999999687 mm`). Causal marking: `lookahead=0, damage=0, annulus=26, zz_one_level=626`.
- **Offline check**: single-pass RF2 `−0.0416%`, E_el `−0.0345%`, E_fr `+0.0755%`, healing `0`.
- **Controls**: Step-1 widened window `120,120,140,200,150,4,100,10` retained (`LINE SEARCH=0`, tolerances unchanged); Inc-1 converged in `59` iters; `0` cutbacks across all `60` increments (`10` hold + `50` advance).
- **Abaqus**: `1430623.mmaster02` DC Ex0 → **`1430624.mmaster02` SOLVE Ex0 `00:37:25`** (cput `00:36:47`, sta complete).
- **Hold continuity**: inc1 RF2 `−0.0324%`; **hold-end RF2 `−0.0892%`**, E_el `−0.0626%`, E_fr `+0.1485%`, **healing d/h `0/0`** (`min_dd=-1.46e-11`, `min_dh=0.0`), rollback gate PASS.
- **Path-ahead gate audit** (60/60 frames): `0` triggers; accepted cutoff **S2 Inc 50** (`u2=0.007132 mm`, `RF2=0.47634696 kN`, `max_d=1.0`, tip `(0.6059606, 0.5602195)`, `tip_to_hole_rim_mm=0.0`), `min_tip_edge_margin=0.0577947 mm`, `max_h_over_l0=0.36978 <= 0.50`, `0` held-out tail frames.
- **Physical behavior**: post-hole reloading (`RF2: 0.44954 -> 0.47635 kN`) with visibly intensifying stress/damage halo on the far (right) rim of the hole (`x ~ 0.75, y ~ 0.65`); secondary crack has not yet reached `d >= 0.50`.
- **Severance status**: `severed_5pct_peak=False` (campaign peak `0.595291 kN`, 5% threshold `0.02976 kN`).
- **Hidden-window hardening**: patched `wait_job.py`, `stage_and_submit_cycle.py`, `seal_c2_cycle_dc.py`, and `harvest_c2_nols_cycle.py` with `-WindowStyle Hidden` + `CREATE_NO_WINDOW`.
- **Figures**: `fig_c2_pa_c10_{mesh,damage}.{png,pdf}`. Metrics: `C2_PA_C10_CYCLE_METRICS.json`, `C2_PA_C10_FRAME_GATE_AUDIT.csv`, `C2_PA_V1_CAMPAIGN_STATE.json`.
