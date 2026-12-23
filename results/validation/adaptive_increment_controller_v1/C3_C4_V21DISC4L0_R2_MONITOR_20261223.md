# C3/C4 R2 monitoring + hotspot audit (23 Dec 2026)

- **1431249 (C2 R3):** deleted while queued; finished / not reusable.
- **1431217 (C3 R2, mediumq 64 GB / 36 h):** stopped by owner decision after cycle15 central-hole audit found a coarse damage path (last accepted cycle16); replaced by C3 R3 `1431259.mmaster02` (queued mediumq) with explicit checkpoint-resume from accepted cycle 16 + multi-hotspot refinement. Audit: `C3_V21DISC4L0_R2_CYCLE15_HOLE_AUDIT_20261223.png/.json` — N/tip-ahead sector contains 25 damage-bearing elements >0.5 l0 (max 2.39 l0), hole ring coarse in all directions (149 elements >0.5 l0 total, undamaged peripheral sectors coarse). Offline multi-hotspot receiver preview: `C3_V21DISC4L0_R3_MULTIHOTSPOT_PREVIEW_20261223.png/.json` — h guard PASS, h_max 0.14216 mm = 0.499 l0, elems 26,412→27,560, hotspot query PASS.
- **1431218 (C4 R2, mediumq 64 GB / 36 h):** running; last accepted **cycle 21**, RF2 `0.27227364 kN` = `37.5567%` of peak, `19,236` elems, hold -0.0706%, no hold breach. Latest mesh/damage image: `case4_real_v21disc4l0_r2/figures/cycle_mesh_damage/cycle_21_cycle21_att01_h0_r1_mesh_damage.png`.
- **1431255 (C2 R4, mediumq 64 GB / 36 h):** queued (`Q`), server running-job limit; explicit checkpoint-resume from accepted C2 cycle 18 with multi-hotspot d>=0.30 disc+guard refinement.
- **1431227 (shortq helper):** untouched queued.

## Secondary-hotspot audit

Audit JSON: `C3_C4_R2_SECONDARY_HOTSPOT_MONITOR_20261223.json` (mesh-connected d>=0.3 hotspots; 4*l0 discs; element h/l0 = sqrt(area)/l0).

- **C3 cycle 15:** 1 mesh-connected damage hotspot (5,298 nodes); 17,662 elements in 4*l0 discs; median h/l0 0.2604; 28 elements >0.5 l0 (1.6%); 25 damage-bearing elements (max node d>=0.3) >0.5 l0, located near central-hole upper rim x≈34.9-38.4 mm, y≈61 mm (active crack/tip region). No separated secondary coarse hotspot. Continue monitoring.
- **C4 cycle 21:** 6 damage hotspots. Primary and secondary damage-bearing elements are refined: 0 elements with a d>=0.3 node exceed 0.5 l0. Hotspot 4/5 (secondary clusters) have 14/15 fringe elements >0.5 l0 within 4*l0 discs but none are damage-bearing (h_max/l0 0.899/1.242); no C2-style coarse secondary damage. Continue monitoring.
- Latest mesh/damage composite: `C3_C4_R2_LATEST_MESH_DAMAGE_20261223.png` (left C3 cycle 15, right C4 cycle 21).

Hourly harvest cadence requested: refresh latest C3/C4 snapshots/images, hotspot audit, commit/push, and report commit-pinned link.
