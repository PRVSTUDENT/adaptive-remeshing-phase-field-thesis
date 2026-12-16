# Case 3 C01–C06 Chronological Fix Register & Implementation Recovery

**Record:** `CASE3_C01_C06_CHRONOLOGICAL_FIX_REGISTER_V1`  
**C07 Classification:** **NOT successfully propagated** (`1428732` datacheck only; `1429020` stage-1 hold DC queued `Q`; forward continuation dependency-blocked).  
**Frozen Production UEL (C01–C06):** `models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/f42_mixed_uel.for` (`CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`).

## 1. Authenticated C02–C06 Propagation Sequence (Case 3)

| Cycle | DC Job | Solve Job | Mesh Class | Deck SHA-256 | Hold Continuity (%) | Step-2 Accepted Incs | Terminal $u_2$ (mm) | Terminal $RF_2$ (kN) |
|---|---|---|---|---|---:|---:|---:|---:|
| C02 | `1428624` | `1428628` | `HISTORICAL_REUSE` | `D524F2BF...` | -0.314 (corrob.) | 483 | 0.070009 | 3.028735 |
| C03 | `1428637` | `1428658` | `HISTORICAL_REUSE` | `F564F4A3...` | -1.149 | 444 | 0.080011 | 2.665843 |
| C04 | `1428677` | `1428684` | `HISTORICAL_REUSE` | `722FCD40...` | -1.831 | 515 | 0.090004 | 2.186143 |
| C05 | `1428696` | `1428697` | `FRESH_CAE` | `586E4BF2...` | -1.473 | 186 | 0.100040 | 1.919412 |
| C06 | `1428704` | `1428721` | `FRESH_CAE` | `CD943A43...` | -2.141 | 269 | 0.110010 | 1.755735 |

## 2. Four-Tier Implementation Classification

### A. Exercised During Accepted Case 3 C01–C06 Propagation
1. **FIX-01 (`isoparametric_gp_transfer.py` `6B421EB1...` / `290` `18491F56...`)**: Binned slit-isolated nodal `(u, d)` and `convex_clamp` isoparametric GP `H` transfer. *Geometry adapter required*: `slit_y`, `slit_a0`, `bin_size` must match 1x1 mm Cases 1/2 (`0.5, 0.5, 0.05`) and slitless 5-hole Case 4 (`slit_a0=-1.0, bin_size=0.05`).
2. **FIX-02 (`generate_case3_adaptive_corridor_mesh.py` `D9E5687B...` / `290`)**: Wake-preserving corridor bounds, `extract_robust_crack_tip`, and cumulative crack arc length.
3. **FIX-03 (`290` + `continuation_state_machine.py` `5BEE4372...`)**: Two-step Step-1-Hold (`*STATIC` at donor $u_2$) + Step-2-Advance (`*STATIC, RIKS`).
4. **FIX-04 (`F1852` `42217DAB...` / `F1849` `694E7ABA...`)**: Causal `DAMAGE_ENVELOPE` ($\max d \ge 0.5$) vs audited `MISESERI` driver selection from donor cutoff only.
5. **FIX-05 (`n2_execution_guard.py` `E862C18E...`)**: Unique-accepted-`.sta` 7200s watchdog, PGID kill escalation, and hash-bound DC/SOLVE receipts.
6. **FIX-06 (`continuation_state_machine.py` `5BEE4372...` / `rf_pipeline.py` `CBFED648...`)**: Completion classification (`COMPLETED_WITH_QUALIFIED_ADVANCEMENT`), freeze-creep guard, validity-triggered RF DAT recovery.
7. **FIX-07 (`PROSPECTIVE_C05/C06_GENERATION_RECORD.json`)**: Fresh CAE corridor generation from C04/C05 donor tips.

### B. Verified Through Offline Tests Only
- **FIX-08 (`297_r2` `A92B4AA8...`)**: Fail-closed donor history validation & triangle GP host guard.
- **FIX-09 (`312` `conformal_f1852_remesher.py` `F0344076...` / `state_transfer_and_deck.py` `B83338FE...`)**: Transition-centroid guard, `transfer_conservative_parent_lb`, `load_verified_donor_state`.
- **FIX-10 (`fracture_completion_detector.py` `410E2AA6...`)**: Edge-adjacency separation topology, missing-RF safety, atomic rollback (kept disabled by default).
- **FIX-11 (`328` `campaign_engine.py` `987BA34B...`, `case3_backend.py` `BD5AE450...`, `operative_irreversibility_dependency.py` `5F03E8DA...`, `330` V4 adapter `C5A7FB19...`)**: Shared campaign engine + IRR-T12 dependency gate (159 + 13 tests).
- **FIX-12 (`shared_acceptance_gate_v2.py` `C0DAD9ED...`)**: Fail-closed `1e-7` bounds & pointwise irreversibility + continuum/history/energy gate (4/18 subtests).
- **FIX-13 (`prolongation_exactness_check.py` `10F723AF...`)**: Donor-space Q4/T3 hierarchical refinement proposal (`2.22e-16` exactness vs `0.4` Q4->T3 split error).

### C. Experimental Improvements Awaiting Native Qualification
- **FIX-14 (`333` `f42_mixed_uel_restart_aware_rc03_v4.for` `92D1A3EC...`)**: Native `*RESTART` & committed snapshot v2 serialization (stage-1 DC `1429020` still `Q`).
- **FIX-15 (`329` `f42_mixed_uel_operative_damage_obstacle_exp_v1.for` `AB5267E1...`, anchor `9A9188B3...`)**: Operative nodal lower/upper obstacle (`IENFORCE`), `D_LB<=D_UB` clamp, v3 snapshot, T3 `SVARS(7)` fix (11/11 offline gfortran IRR tests pass; zero native runs).
- **FIX-16 (`214` `f1721_proposed_staggered_coupling_uel.for` `2ECEB8B3...`)**: Reads `SV_H_COMMITTED` / `SV_PHASE_COMMITTED` across element layers; proven on Case 4 F1722 (`1422895`, 157 incs, 0 cutbacks, $d_{\max}=0.5425$), **NOT yet merged** into `CE8D`, `RC03_V4`, or `EXP_V1`.

### D. Remaining Unresolved Numerical Defects
1. **DEF-01**: C07 forward propagation unexecuted; operative obstacle, committed history, and enforceable hold remain natively unqualified.
2. **DEF-02**: Frozen `CE8D` solves unconstrained Helmholtz ($d<0$, $d>1$, wake healing) and exports `TRIAL_PROXY` UMAT history.
3. **DEF-03**: Nonmatching receivers fail continuum certification (`IRR-T10`: 65–97% unresolved) and accumulate energy distortion (`IRR-T11`: 0.674→3.503 kN·mm).
4. **DEF-04**: `RC03_V4` (`92D1A3EC`) and `EXP_V1` (`AB5267E1`) still read `SV_H_TRIAL` / `SV_PHASE_TRIAL` inside element routines (verified directly in source).
5. **DEF-05**: Fixed-mesh severance references incomplete/missing (`Case 2` `1425097` failed; `Case 3` `1428866` queued; `Case 4` terminal missing).
