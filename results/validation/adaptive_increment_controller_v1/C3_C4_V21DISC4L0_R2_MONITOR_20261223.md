# C3/C4 R2 monitoring + hotspot audit (23 Dec 2026)

- **1431249 (C2 R3):** deleted while queued; qstat shows finished / not reusable.
- **1431217 (C3 R2, mediumq 64 GB / 36 h):** running; last accepted **cycle 14**, RF2 `1.1092473 kN` = `27.3674%` of peak, elems `26,412`, hold -0.0%, no new hold breach. Cycle 14 mesh/damage image harvested: `case3_real_v21disc4l0_r2/figures/cycle_mesh_damage/cycle_14_cycle14_att01_h0_mesh_damage.png`.
- **1431218 (C4 R2, mediumq 64 GB / 36 h):** running; last accepted **cycle 20**, RF2 `0.27112612 kN` = `37.3984%` of peak, elems `19,107`, hold -0.1448%, no new hold breach. Cycle 20 mesh/damage image harvested: `case4_real_v21disc4l0_r2/figures/cycle_mesh_damage/cycle_20_cycle20_att01_h0_r1_mesh_damage.png`.
- **1431255 (C2 R4, mediumq 64 GB / 36 h):** queued (`Q`), server running-job limit; explicit checkpoint-resume from accepted C2 cycle 18 with multi-hotspot d>=0.30 disc+guard refinement.
- **1431227 (shortq helper):** untouched queued.

## Secondary-hotspot audit

Audit JSON: `C3_C4_R2_SECONDARY_HOTSPOT_MONITOR_20261223.json` (mesh-connected d>=0.3 hotspots; 4*l0 discs; element h/l0 = sqrt(area)/l0).

- **C3 cycle 14:** 1 mesh-connected damage hotspot (5,298 nodes); 17,662 elements in 4*l0 discs; median h/l0 0.2604; 28 elements >0.5 l0 (1.6%), all near central-hole upper rim x≈35-38 mm, y≈61 mm, active crack/tip region; no separated secondary coarse hotspot. Continue monitoring; no checkpoint-resume interruption.
- **C4 cycle 20:** 6 damage hotspots. Primary and secondary damage-bearing elements are refined: hotspot h_max/l0 0.486, 0.495, 0.476, 0.465, 0.899, 1.346; 0 elements containing a d>=0.3 node exceed 0.5 l0 (coarse elements in the 4*l0 fringe are outside damage-bearing elements). No C2-style coarse secondary damage; continue monitoring; no checkpoint-resume interruption.
- Latest mesh/damage composite: `C3_C4_R2_LATEST_MESH_DAMAGE_20261223.png` (left C3 cycle 14, right C4 cycle 20).
