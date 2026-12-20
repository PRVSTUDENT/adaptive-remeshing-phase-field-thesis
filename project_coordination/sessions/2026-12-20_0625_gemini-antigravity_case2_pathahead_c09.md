# CASE2_PATHAHEAD_RERUN_V1 — Cycle C09 Finalization (Hole-Rim Breach)

- **Coordinator / sole writer**: Gemini Helium (High)
- **Task**: `CASE2_PATHAHEAD_RERUN_V1` (branch `exp/method-c-adaptive-increment-controller-v1-r3`)
- **Goal**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` — **OPEN**
- **Prior review reconciled**: `HND-C22R-ADAPTINC-C2PA-C08R2-20261220-044` — **APPROVE / CONTINUE**
- **New HPC submissions this entry**: 0 (C09 jobs `1430618` DC and `1430619` SOLVE were submitted & harvested in prior turn; cumulative PBS 200).

## Cycle C09 (`P1_case2_pa_c09_u006632_entryq`, `PK_C2_PA_C09_U006632`)

- **Donor**: C08_R2 accepted cutoff S2 Inc 17 (`1430611.mmaster02`, `u2=0.006332 mm`, `RF2=0.4943971 kN`, `max_d=1.0`, tip `(0.590961, 0.535703)`, tip-to-hole-rim `0.0286443 mm <= 4*l0` → hole annulus active).
- **Receiver**: **47,097 el** (`12,235 Q4 + 34,862 T3`, `29,989` nodes, `0` hanging ties, hole untouched `min_node_r=0.0999999687 mm`).
- **Controls**: Step-1 widened window `120,120,140,200,150,4,100,10` retained (`LINE SEARCH=0`, tolerances unchanged); Step-1 Inc-1 converged in `80` iters; `0` cutbacks across all `40` increments (`10` hold + `30` advance).
- **Abaqus**: `1430618.mmaster02` DC Ex0 (`00:00:29`, cput `00:00:22`) → **`1430619.mmaster02` SOLVE Ex0 `00:29:10`** (cput `00:28:46`, sta complete).
- **Hold continuity**: inc1 RF2 `−0.3733%`; **hold-end RF2 `−3.5660%`** (gate ±5% PASS), E_el `−3.6356%`, E_fr `+9.6976%`, **healing d/h `0/0`** (`min_dd=-5.82e-11`, `min_dh=0.0`), rollback gate PASS.
- **Path-ahead gate audit** (40/40 frames): `0` hard-gate triggers; accepted cutoff **S2 Inc 30** (`u2=0.006632 mm`, `RF2=0.44953894 kN`, `max_d=1.0`, tip `(0.6059606, 0.5602195)`, **tip-to-hole-rim `0.0000 mm` — primary crack breached circular hole rim!**); `tip_to_coarse_edge_mm=0.0577947 mm`, max lookahead `h/l0=0.38452 <= 0.50`, min tip-edge `0.046397 mm`. `0` held-out tail frames.
- **Severance status**: `severed_5pct_peak=False` (cutoff `RF2=0.44954 kN` vs campaign peak `0.595291 kN`, 5% threshold `0.02976 kN`).
- **Diagnostic speed-up**: Replaced the $O(N^2)$ `front_coarse_intact` loop in `path_ahead_gate.py` with an exact $O(N)$ spatial hash grid (mathematically identical results; `finalize_c2_pa_cycle.py` dropped from >600 s timeout to 77 s on 47k elements).
- **Figures**: `fig_c2_pa_c09_{mesh,damage}.{png,pdf}` visually inspected — clean conformal hole annulus, narrow curved crack breaching bottom-left hole rim, slight intact stress/damage halo on right rim.
- **Metrics**: `C2_PA_C09_CYCLE_METRICS.json`, `C2_PA_C09_FRAME_GATE_AUDIT.csv`, `C2_PA_V1_CAMPAIGN_STATE.json`.
