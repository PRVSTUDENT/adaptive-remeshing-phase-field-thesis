# C3/C4 R2 monitoring + hotspot audit (23 Dec 2026)

- **1431249 (C2 R3):** deleted while queued; finished / not reusable.
- **1431217 (C3 R2, mediumq 64 GB / 36 h):** stopped after cycle15 central-hole audit found a coarse damage path; replaced by C3 R3 **`1431259.mmaster02`** running mediumq, checkpoint-resume from accepted cycle16 + multi-hotspot; latest accepted **cycle 22** (`cycle22_att01_h0_r1`), RF2 `1.3678067 kN` = `33.7466%` peak, `27,831` elems, hold 0.0%, healing 0/0; cycle23 running. Audit c21: 25 damage-bearing elements >0.5 l0 near central-hole upper rim (hole-clearance-excluded), no separated secondary coarse hotspot.
- **1431218 (C4 R2, mediumq 64 GB / 36 h):** ended PBS **F, Exit_status −20** during cycle31; not severed in R2 (last accepted c30 6.1013% peak). **Cause:** external/scheduler termination during cycle31; driver log stopped after cycle31_attempt_start (13:18:31Z) with no solver/error event, checkpoint remained RUNNING/in_progress, PBS `.o/.e` files empty, `tracejob` unavailable; no recorded Abaqus failure. R3 `1431299` failed immediately `ROLLBACK_U2_HOLD_BELOW_ACCEPTED_DONOR` from rounded u2 reconstruction; fixed to precise `target_u2_mm`. **C4 R4 `1431301.mmaster02` COMPLETED_SEVERANCE**: cycle31 `cycle31_att01_h1_r3` accepted snap exception, terminal RF2 `0.026873496 kN` = **3.7069% peak** (threshold 0.036248 kN), hold −5.9347%, E_FR +0.849%, healing 0/0, 22,954 elems; peak `0.72496766 kN` (−2.111% Normal PASS / −0.016% MethodA PASS); total solver cost 30,054.959 s incl rejected.
- **1431255 / 1431298 / 1431312 (C2):** R4 1431255 failed cycle19 (211 distorted slivers); R5 1431298 failed cycle19 (26 distorted elements, 200 iterations); both terminal at accepted cycle18. Muse handoff `HND-AUTODRV-C2C3-MUSE-20261223-001` returned APPROVE/CONTINUE: **C2 R6 `1431312.mmaster02` running mediumq** checkpoint-resume accepted cycle16 with gradual multi-hotspot rings (core h≤0.5l0, ring1 ≤1.0l0, ring2 ≤2.0l0), sliver repair, step1/step2 line-search; local h guard PASS, 11,739 elems, 1 element <10°, min angle 7.9°.
- **1431227 (shortq helper):** untouched queued.

## Secondary-hotspot audit

Audit JSON: `C3_C4_R2_SECONDARY_HOTSPOT_MONITOR_20261223.json` (mesh-connected d>=0.3 hotspots; 4*l0 discs; element h/l0 = sqrt(area)/l0).

- **C3 cycle 15:** 1 mesh-connected damage hotspot (5,298 nodes); 17,662 elements in 4*l0 discs; median h/l0 0.2604; 28 elements >0.5 l0 (1.6%); 25 damage-bearing elements (max node d>=0.3) >0.5 l0, located near central-hole upper rim x≈34.9-38.4 mm, y≈61 mm (active crack/tip region). No separated secondary coarse hotspot. Continue monitoring.
- **C4 cycle 30:** 6 damage hotspots; all primary and secondary damage-bearing elements are refined: **0 elements with a d>=0.3 node exceed 0.5 l0**. Hotspot h_max/l0 are 0.4607, 0.4864, 0.4953, 0.4760, 0.4848, 0.4646; all six hotspots have 0 elements >0.5 l0 in their 4*l0 discs. No secondary coarse damage; continue monitoring.
- Latest mesh/damage composite: `C3_C4_R2_LATEST_MESH_DAMAGE_20261223.png` (left C3 cycle 15, right C4 cycle 30).

Hourly harvest cadence requested: refresh latest C3/C4 snapshots/images, hotspot audit, commit/push, and report commit-pinned link.
