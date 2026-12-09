# Known Limitations & Capability Classification (`Adaptive_Remeshing_PFF`)

| Capability | Status | Evidence & Scope Boundary |
| --- | --- | --- |
| **Method A Offline Pre-Refinement (Cases 1, 2, 3, 5)** | **VALIDATED** | Accepted F1852 shared driver (`max_d >= 0.5` damage envelope, native Abaqus `MISESERI` fallback below 0.5). |
| **Case 1 Historical Method C Cost Comparison** | **VALIDATED** | Serial 1-CPU HPC comparison (`1425061` adaptive vs `1425082` normal): `3.83x` wall speedup (`1,044.6 s` vs `3,997.0 s`), `71.56%` peak element reduction (`8,548` vs `30,056`), 100% inter-cycle `<= 5%` force gates. |
| **Case 3 Constrained PDAS Serial Donor (`N1`)** | **VALIDATED** | Frozen Package 304 UEL `f42_mixed_uel_v3_r2.for` (`DF936C9F...`), `234` accepted increments, `0` unsuccessful STA attempts, exact terminal raw `[0,1]` bounds and residual gates (`<= 1e-14 kN`). |
| **Case 3 Incremental-DOF (`INCR_U`) State Transfer** | **EXPERIMENTAL / IN QUALIFICATION** | Isolated `f42_mixed_uel_v3_r2_incr_u.for` (`244B5A2C...`) eliminates artificial `U=0` unloading/reloading; same-mesh Control A (`1426917`) and causally resolved-donor adaptive transitions are under active validation. |
| **Coarse-to-Fine Mesh-Jump Discontinuity** | **DOCUMENTED PHENOMENON** | Refining an under-resolved donor (`h_perp > l0`) lowers Bourdin numerical toughening `1 + h/(2 l0)` and causes an irreversible `-12%` reaction-force jump; production Method C requires an adequately resolved causal donor (`h <= l0/2` around the initial notch) to satisfy `<= 5%` force continuity natively. |
| **Advancing-Step Discrete Energy Balance (`CASE3-ENERGY-01`)** | **OPEN** | Chronological signed and absolute work-energy residuals are audited separately across mapping, fixed-load Hold, and RIKS Advance; not yet declared closed. |
| **Shared-Memory / Multicore Execution (`CASE3-PARALLEL-01`)** | **OPEN (SERIAL ONLY)** | Current Fortran UELs store state in shared `COMMON` blocks; **strictly 1-CPU serial execution** (`cpus=1`) is qualified until thread/process-safe state isolation and serial-vs-parallel parity are proven. |
