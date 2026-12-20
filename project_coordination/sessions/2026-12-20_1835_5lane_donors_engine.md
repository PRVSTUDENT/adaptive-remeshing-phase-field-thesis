# 2026-12-20 18:35 — 5-lane path-ahead engine + Case 1 / Case 4 donors

Models used: coordinator Command Code; free read-only subagents not used this turn. Muse independent review remains external via PAD.

## Engine
- Generalized gate `_engine/pa_gate.py` verified exact baseline parity vs Case-2 original gate on C16 donor state (0 key mismatches, 23/23).
- Generalized common `_engine/pa_common.py` supports profiles Case 1 (no hole, l0=0.0075), Case 2 (single hole), Case 4 (7 holes, l0=0.0080), multi-hole annulus gate/marking, and improved hooks (oriented band, graded h, sector annulus).
- Donor builder `_engine/pa_donor_build.py`; registration `_engine/pa_register.py`; refresh `_engine/pa_refresh.py`; cycle builder `_engine/pa_cycle_build.py`.

## Donor failures / fixes
- Case 1 donor D0 (`P0_case1_pa_d0_exp5_r2_v8h05_entryq`) DC job 1430717 failed Exit1: the V8 offline-prep deck contained an invalid `*UEL PROPERTY` block (PROPS(6)=1 instead of nphys=3367 and wrong property order). Evidence preserved.
- Case 1 D0R2 (`P0_case1_pa_d0r2_exp5_r2_v8h05_entryq`, `PK_C1_PA_D0R2_V8H05`) rebuilt with the validated sdb EXP_V5_R2 deck writer + Case-1 cosine ramp (0→0.0086 mm, t=0.90 hold). DC 1430720 PASS/sealed. SOLVE staged next.
- Case 4 D0 (`P2_case4_pa_d0_exp5_r2_holes2l0_entryq`, `PK_C4_PA_D0_HOLES2L0`): V7C coarse + all-7-hole annulus band ±2*l0 damage-agnostic refinement to h<=0.4*l0 -> 23,362 el (19,285 Q4 + 4,077 T3; conformity OK; all 7 hole interiors untouched). DC 1430718 PASS/sealed; SOLVE 1430719 running.
- Profile clone fixes: stage_kind + walltime_hours patched in trust-root/preflight entries; guard PS1 syntax validated.

## Lanes
Five disjoint lane folders under `results/validation/pathahead_lanes/` (A1/A2/B1/B2/B3; one writer). Baseline lanes use exact Case-2 recipe; improved lanes enable oriented band/graded h/90-deg sector annulus/ZZ top-1%, with wake-coarsening and fewer-T3 closures explicitly recorded as NOT implemented (disabled) rather than claimed.
