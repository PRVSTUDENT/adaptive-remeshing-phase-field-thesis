# C3/C4 R2 monitoring + hotspot audit (23 Dec 2026)

- **1431249 (C2 R3):** deleted while queued; finished / not reusable.
- **1431217 (C3 R2, mediumq 64 GB / 36 h):** stopped by owner decision after cycle15 central-hole audit found a coarse damage path (last accepted cycle16); replaced by C3 R3 **`1431259.mmaster02`**, running mediumq, checkpoint-resume from accepted cycle 16 + multi-hotspot refinement; latest accepted **cycle 21** (`cycle21_att01_h0_r1`), RF2 `1.3357685 kN` = `32.9561%` peak, `27,831` elems, hold 0.0%, healing 0/0; cycle22 running. Audit: C3 c21 still has 25 damage-bearing elements >0.5 l0 near central-hole upper rim (hole-clearance-excluded rim region), max 2.39 l0; no separated secondary coarse hotspot. Audit JSON `C3_V21DISC4L0_R2_CYCLE15_HOLE_AUDIT_20261223.json/.png`; latest composite `C3_C4_R2_LATEST_MESH_DAMAGE_20261223.png`.
- **1431218 (C4 R2, mediumq 64 GB / 36 h):** ended PBS **F, Exit_status −20** during cycle 31; **not severed**. Last accepted **cycle 30**: RF2 `0.044232233 kN` = `6.1013%` of peak (`peak 0.72496766 kN`, −2.111% vs Normal PASS, −0.016% vs Method A PASS), `22,750` elems, hold `-1.2721%`, healing 0/0, snap_exception false; threshold `0.036248 kN` (5% peak), margin `+0.007984 kN` above threshold. Full terminal/cost harvest: `C4_V21DISC4L0_R2_HARVEST_20261223.json/.md`. R3 `1431299` failed immediately with `ROLLBACK_U2_HOLD_BELOW_ACCEPTED_DONOR` from rounded u2 reconstruction; fixed donor reconstruction to use precise `target_u2_mm`; C4 R4 **`1431301.mmaster02`** submitted mediumq (resume cycle 30, multi-hotspot).
- **1431255 / 1431298 (C2 R4/R5):** R4 failed cycle19 with 211 slivers; R5 (repair acceptance + 0.5*l0 halo) still failed cycle19 h1-h3 SOLVER_FAILED NONZERO_EXIT at Step1 inc1 with 26 distorted elements (13,913 elems, 200 iterations/10 cutbacks); both terminal at accepted cycle18. Evidence `case2_real_v21disc4l0_r4/` and `case2_real_v21disc4l0_r5/`; C2 handoff to Muse.
- **1431227 (shortq helper):** untouched queued.

## Secondary-hotspot audit

Audit JSON: `C3_C4_R2_SECONDARY_HOTSPOT_MONITOR_20261223.json` (mesh-connected d>=0.3 hotspots; 4*l0 discs; element h/l0 = sqrt(area)/l0).

- **C3 cycle 15:** 1 mesh-connected damage hotspot (5,298 nodes); 17,662 elements in 4*l0 discs; median h/l0 0.2604; 28 elements >0.5 l0 (1.6%); 25 damage-bearing elements (max node d>=0.3) >0.5 l0, located near central-hole upper rim x≈34.9-38.4 mm, y≈61 mm (active crack/tip region). No separated secondary coarse hotspot. Continue monitoring.
- **C4 cycle 30:** 6 damage hotspots; all primary and secondary damage-bearing elements are refined: **0 elements with a d>=0.3 node exceed 0.5 l0**. Hotspot h_max/l0 are 0.4607, 0.4864, 0.4953, 0.4760, 0.4848, 0.4646; all six hotspots have 0 elements >0.5 l0 in their 4*l0 discs. No secondary coarse damage; continue monitoring.
- Latest mesh/damage composite: `C3_C4_R2_LATEST_MESH_DAMAGE_20261223.png` (left C3 cycle 15, right C4 cycle 30).

Hourly harvest cadence requested: refresh latest C3/C4 snapshots/images, hotspot audit, commit/push, and report commit-pinned link.
