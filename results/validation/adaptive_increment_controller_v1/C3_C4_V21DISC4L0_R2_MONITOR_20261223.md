# C3/C4 R2 monitoring + hotspot audit (23 Dec 2026)

- **1431249 (C2 R3):** deleted while queued; finished / not reusable.
- **1431217 (C3 R2, mediumq 64 GB / 36 h):** stopped by owner decision after cycle15 central-hole audit found a coarse damage path (last accepted cycle16); replaced by C3 R3 **`1431259.mmaster02`**, now **running mediumq**, checkpoint-resume from accepted cycle 16 + multi-hotspot refinement; latest accepted cycles 17 and 18 (RF2 1.2390785 kN = 30.5706% peak at c18), cycle19 running. Audit: `C3_V21DISC4L0_R2_CYCLE15_HOLE_AUDIT_20261223.png/.json` — N/tip-ahead sector contains 25 damage-bearing elements >0.5 l0 (max 2.39 l0), hole ring coarse in all directions (149 elements >0.5 l0 total, undamaged peripheral sectors coarse). Offline multi-hotspot receiver preview: `C3_V21DISC4L0_R3_MULTIHOTSPOT_PREVIEW_20261223.png/.json` — h guard PASS, h_max 0.14216 mm = 0.499 l0, elems 26,412→27,560, hotspot query PASS.
- **1431218 (C4 R2, mediumq 64 GB / 36 h):** ended PBS **F, Exit_status −20** during cycle 31; **not severed**. Last accepted **cycle 30**: RF2 `0.044232233 kN` = `6.1013%` of peak (`peak 0.72496766 kN`, −2.111% vs Normal PASS, −0.016% vs Method A PASS), `22,750` elems, hold `-1.2721%`, healing 0/0, snap_exception false; threshold `0.036248 kN` (5% peak), margin `+0.007984 kN` above threshold. Full terminal/cost harvest: `C4_V21DISC4L0_R2_HARVEST_20261223.json/.md`.
- **1431255 (C2 R4, mediumq 64 GB / 36 h):** ended STOPPED_PHYSICAL_SNAP_EVENT (PBS F Exit0) at accepted cycle 18; cycle19 h1/h2/h3 all SOLVER_FAILED NONZERO_EXIT from 211 distorted slivers after multi-hotspot refinement. Failure harvest: `C2_V21DISC4L0_R4_FAILURE_HARVEST_20261223.json/.md`. Replaced by C2 R5 **`1431298.mmaster02`** running mediumq 64GB/36h: checkpoint-resume cycle18, same multi-hotspot discs/guards and gates, relaxed constrained distortion repair + guard halo 0.5*l0 (local h guard PASS, 3 elems <10deg, min angle 7.9deg).
- **1431227 (shortq helper):** untouched queued.

## Secondary-hotspot audit

Audit JSON: `C3_C4_R2_SECONDARY_HOTSPOT_MONITOR_20261223.json` (mesh-connected d>=0.3 hotspots; 4*l0 discs; element h/l0 = sqrt(area)/l0).

- **C3 cycle 15:** 1 mesh-connected damage hotspot (5,298 nodes); 17,662 elements in 4*l0 discs; median h/l0 0.2604; 28 elements >0.5 l0 (1.6%); 25 damage-bearing elements (max node d>=0.3) >0.5 l0, located near central-hole upper rim x≈34.9-38.4 mm, y≈61 mm (active crack/tip region). No separated secondary coarse hotspot. Continue monitoring.
- **C4 cycle 30:** 6 damage hotspots; all primary and secondary damage-bearing elements are refined: **0 elements with a d>=0.3 node exceed 0.5 l0**. Hotspot h_max/l0 are 0.4607, 0.4864, 0.4953, 0.4760, 0.4848, 0.4646; all six hotspots have 0 elements >0.5 l0 in their 4*l0 discs. No secondary coarse damage; continue monitoring.
- Latest mesh/damage composite: `C3_C4_R2_LATEST_MESH_DAMAGE_20261223.png` (left C3 cycle 15, right C4 cycle 30).

Hourly harvest cadence requested: refresh latest C3/C4 snapshots/images, hotspot audit, commit/push, and report commit-pinned link.
