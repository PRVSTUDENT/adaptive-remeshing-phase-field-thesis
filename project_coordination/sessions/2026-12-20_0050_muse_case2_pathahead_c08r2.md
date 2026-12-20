# CASE2_PATHAHEAD_RERUN_V1 — C08 attempt-1 rejection + Cycle C08_R2 (widened Step-1 controls)

- **Coordinator / sole writer**: Command Code (Muse / muse-ember-1.1), sole writer
- **Free subagents used (read-only audits)**: free-explorer `stealth/crux-alpha:free` (C08_R2 gate/controls/u2/monotonic/STA audit), free-auditor `stealth/glyph-cluster:free` (C08_R2 figures + gate-rule audit)
- **Task**: `CASE2_PATHAHEAD_RERUN_V1` (branch `exp/method-c-adaptive-increment-controller-v1-r3`)
- **Goal**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` — **OPEN**
- **Prior review reconciled**: `HND-C22R-ADAPTINC-C2PA-C08A1-20261219-043` — **APPROVE / CONTINUE** (`OK chars=1546`): "C08 hold spike at iter60, widen controls approved ... Run C08_R2 widened controls only, then continue cycles, images+handoff, short output. Report models. Master OPEN."
- **New HPC submissions this entry**: 2 (`1430610` DC, `1430611` SOLVE); cumulative PBS 198.

## 1. C08 attempt-1 (preserved rejection)

`P1_case2_pa_c08_u006462_entryq`: DC 1430601 Ex0; SOLVE 1430605 Exit 1 (00:22:20) Step-1 hold Inc-1 aborted after 10 identical cutbacks × 60 iters. Residual descended to 7.153e-6 (iter 59) then a single-node active-set spike 84.4 at iter 60 tripped the I_0/I_R=60 divergence check. Root cause: solver-control defect (same class as Case 3 C07-A1). Evidence preserved in `C2_PA_C08_ATTEMPT1_1430605_REJECTED.json`, `C2_PA_C08_ATTEMPT1_1430605_ITERATIONS.csv`, and preserved driver copies `hpc_result_C08_attempt1_1430605.json` / `driver_C08_attempt1_1430605.txt` in scratchpad.

## 2. C08_R2 (widened controls) — same mesh/transfer/UEL, ONLY Step-1 controls changed

- Package: `P1_case2_pa_c08r2_u006462_entryq`, job base `PK_C2_PA_C08R2_U006462`.
- Donor: **C07 accepted cutoff Step 2 Inc 22** (1430590: u2=0.006162 mm, RF2=0.51950898 kN, max_d=1.0, tip (0.57318,0.52103)).
- Receiver: identical to C08 attempt-1: **32,742 el** (10,760 Q4 + 21,982 T3, 22,035 nodes, 0 ties, hole untouched, min node radius 0.09999997).
- Distinct correction: ONLY Step-1 `*CONTROLS, PARAMETERS=TIME INCREMENTATION` widened `60, 60, 70, 80, 75, 4, 100, 10` → **`120, 120, 140, 200, 150, 4, 100, 10`** (I_0=120, I_R=120, I_P=140, I_C=200, I_L=150; I_G/I_S/I_A unchanged; tolerances and LINE SEARCH=0 unchanged; Step-2 controls unchanged `20, 20, 25, 35, 30, 4, 50, 10`). Frozen UEL `3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35`.
- Registration: `register_c2_pa_cycle.py --cycle 8 --u-tag 006462 --variant R2` added C08R2 entries to guarded upload allowlist, preflight profiles, and trust root (VALIDATED_OK). `build_c2_pa_v1_cycle_package.py` gained `--variant` + `--step1-controls` (narrowly scoped).
- Abaqus: **1430610 DC Exit 0** (20 s solver wall; receipt verified) → **1430611 SOLVE Exit 0**, walltime 00:20:00, cput 00:19:42, sta "THE ANALYSIS HAS COMPLETED SUCCESSFULLY", **0 cutbacks** (every row ATT=1); Step-1 Inc-1 converged in **93 iterations** (previously aborted at 60) and the hold completed 10 increments.
- Hold: RF2 transfer inc1 −0.2725%; **hold-end RF2 −2.6098%** (gate ±5% PASS), E_el −2.5813%, E_fr +9.4577%, **healing d/h 0/0** (`min_dd=-2.91e-11`, `min_dh=0.0`), rollback gate not breached.
- Hard gate (checked every increment; 40 frames audited): 0 hold triggers; **first trigger Step 2 Inc 17** (u2=0.006332 mm, RF2=0.4943971 kN, max_d=1.0, tip (0.590961,0.535703), tip-to-coarse-edge 0.0345509 mm, lookahead h/l0 0.46859, boundary false, lookahead-h false, **annulus true**, tip-to-hole-rim 0.0286443 mm ≤ 4*l0=0.03). 14 trigger frames (S2 inc17–30). Accepted cutoff = **S2 Inc 17**; 13 tail frames (inc18–30) held-out; accepted chain (27 frames) never exits refined zone (min tip-edge 0.0345509, max h/l0 0.46859 ≤ 0.5).
- Advance: u2 0.006162 → 0.006462 mm (30 increments, monotonic, dt=0.033333); RF2_end 0.476994 kN; max_d_end 1.0; campaign peak unchanged 0.595291 kN; severed_5pct_peak=False (cutoff RF2 0.4944 kN). Held-out tail shows the tip at (0.5908,0.5694) reaching the hole rim at S2 Inc30 (not used in next donor).
- Figures: `figures/fig_c2_pa_c08_{mesh,damage}.{png,pdf}` (mesh-only B/W edges; authentic ODB GP SDV1 contour). Metrics: `C2_PA_C08_CYCLE_METRICS.json`; `C2_PA_C08_FRAME_GATE_AUDIT.csv`; `C2_PA_V1_CAMPAIGN_STATE.json` updated.

## 3. Free subagent audit

- `stealth/crux-alpha:free` (free-explorer): all gates PASS (hold RF2 −2.6098%, healing 0/0, Exit 0, STA complete, 0 cutbacks); donor = C07 S2 Inc22; Step-1 card literal `120, 120, 140, 200, 150, 4, 100, 10`, Step-2 `20, 20, 25, 35, 30, 4, 50, 10`; endpoint raw-dat tie U2=6.462e-3 RF2=0.47699417; notes: 11 non-fatal Abaqus warnings (not audited), E_el metrics (ALLSE ODB series) differs slightly from UEL CSV series while E_fr ties exactly; donor discrete vs .dat RF2 differ by ~0.013% and .dat is used consistently.
- `stealth/glyph-cluster:free` (free-auditor): PNGs PASS (mesh-only no field colour; damage localised narrow band at tip reaching hole rim; hole preserved); frame audit 40 rows, 14 triggers (all S2 inc17–30), accepted 27 frames max h/l0 0.46859, min tip-edge 0.0345509; `path_ahead_gate.py` has no hard-coded corridor/path (only physical geometry + thresholds); no discrepancy vs metrics JSON.

## 4. Handoff 044 reconciled

- `HND-C22R-ADAPTINC-C2PA-C08R2-20261220-044` published via guarded `Invoke-ChatGPTBridge.ps1` (PAD, 40 s response) -> **APPROVE / CONTINUE** (`raw_response.txt`, 1537 chars; canonical rules/policy hashes matched; commit-pinned evidence `06d76001d`, images listed in manifest). Instruction: "Continue cycles overnight, checkpoint, images+handoff, short output, hidden shells. Report models. Master OPEN."
- Next: Cycle C09 — donor C08_R2 accepted cutoff S2 Inc17 (u2=0.006332, RF2=0.4943971, max_d=1.0, tip (0.590961,0.535703), tip-to-hole-rim 0.028644 → hole-annulus refinement active), du2=+0.0003 to 0.006632, 30 inc, Step-1 widened window retained (120,120,140,200,150,4,100,10; tolerances unchanged). Master goal remains **OPEN**.
