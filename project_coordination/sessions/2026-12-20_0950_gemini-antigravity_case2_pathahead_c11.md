# CASE2_PATHAHEAD_RERUN_V1 — Cycle C11 (Far-Side Re-Initiation & Hard-Gate Trigger)

- **Coordinator / sole writer**: Gemini Helium (High)
- **Task**: `CASE2_PATHAHEAD_RERUN_V1` (branch `exp/method-c-adaptive-increment-controller-v1-r3`)
- **Goal**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` — **OPEN**
- **Prior review reconciled**: `HND-C22R-ADAPTINC-C2PA-C10-20261220-046` — **APPROVE / CONTINUE**
- **New HPC submissions this entry**: 2 (`1430626` DC, `1430627` SOLVE; cumulative PBS 204).

## Cycle C11 (`P1_case2_pa_c11_u009132_entryq`, `PK_C2_PA_C11_U009132`)

- **Donor**: C10 accepted cutoff S2 Inc 50 (`1430624.mmaster02`, `u2=0.007132 mm`, `RF2=0.47634696 kN`, `max_d=1.0`, rim `0.0`).
- **Receiver**: **55,311 el** (`13,061 Q4 + 42,250 T3`, `34,530` nodes, `0` hanging ties, hole untouched `min_node_r=0.0999999687 mm`).
- **Controls**: Step-1 widened window `120,120,140,200,150,4,100,10` retained (`LINE SEARCH=0`, tolerances unchanged); Inc-1 `40` iters; `0` cutbacks across all `90` increments (`10` hold + `80` advance).
- **Abaqus**: `1430626.mmaster02` DC Ex0 → **`1430627.mmaster02` SOLVE Ex0 `01:05:15`** (cput `01:04:21`, sta complete).
- **Hold continuity**: inc1 RF2 `−0.0358%`; **hold-end RF2 `−0.1147%`**, E_el `−0.0840%`, E_fr `+0.2281%`, **healing d/h `0/0`** (`min_dd=-9.31e-10`, `min_dh=0.0`), rollback gate PASS.
- **Path-ahead gate audit** (90/90 frames): **first trigger S2 Inc 36** (`u2=0.008032 mm`, `RF2=0.51645098 kN`, `max_d=1.0`, tip `(0.7659989, 0.6434495)` on far right side of hole, `tip-hole-rim=0.0161837 mm`, `lookahead_h_trigger=true` `h/l0=0.59092 > 0.50`, `boundary_trigger=false`, `annulus_trigger=false`, `tip-to-coarse-edge=0.0275014 mm`). Accepted cutoff **S2 Inc 36**; `44` tail frames (inc37–80) held-out (held-out tip `(0.8776, 0.6385)`, `RF2=0.34691 kN`). Accepted chain never exits refined zone (`min_tip_edge_margin=0.0275014 mm`).
- **Severance status**: `severed_5pct_peak=False` (campaign peak `0.595291 kN`, 5% threshold `0.02976 kN`).
- **Figures**: `fig_c2_pa_c11_{mesh,damage}.{png,pdf}`. Metrics: `C2_PA_C11_CYCLE_METRICS.json`, `C2_PA_C11_FRAME_GATE_AUDIT.csv`, `C2_PA_V1_CAMPAIGN_STATE.json`.
