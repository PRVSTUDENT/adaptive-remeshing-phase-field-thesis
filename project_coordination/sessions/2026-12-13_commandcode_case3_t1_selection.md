# Case 3 Force Continuity — T1 Donor Selection (2026-12-13)

Directive: METHOD C — CASE 3 FORCE CONTINUITY RESOLUTION. Strict 1e-10 phase
criterion parked. Targets: mech ≤1e-10 (target 1e-12), phase stationarity
≤1e-6, feasibility ≤1e-7, fixed-load force continuity ±5%, history
preservation, no healing, energy consistency, then propagation.
Preserve H15/Jacobian/predictor/Newton/transfer fixes + frozen UEL/path.
B7 BLOCKED, OP053 FROZEN, V3.6 HOLD untouched. PBS cap removed per
B0758A7F; per-operation authorization still mandatory. 0 PBS executed here.

## Primary evidence (verified in-repo)

- **Cycle 1 jump −11.3283%**: HPC 1425070 RF2 4.241979 → 3.761434 kN;
  local full-run replica −11.31% (4.242 → 3.7622 kN). Recorded
  `UNPROVEN_HYPOTHESIS_ONLY` (discretization/stiffness relaxation vs
  transfer error) in `case3_stage_c_c48_c49_tri_gp_package_r2_audit.json`.
- **Cycle 21→22 collapse −92.0322%**: same mesh 26,611 el, donor terminal
  RF2 0.457378 → receiver hold 0.036443 kN (terminal 0.001665), donor
  U2=0.271793 mm (`case3_pkg309_corrected_science_audits.json` +
  `case3_offline_science_audits_energy_c22_lit.json`). C22/C23+ post-severance
  cycles 23–60 are redundant continuation (candidate termination C22);
  historical FAIL gates preserved verbatim.
- **290 lineage (earliest authentic transfer)**: donor Step-1 state
  (`donor_case3_step1_state.json` SHA D2EB2B60…, Step-1 frame10 t=1.0,
  4,813 nodes, 4,671 phys el, RF2 3.9288 kN @ U2=0.05, max-d 0.4691) →
  receiver refined mesh 23,126 el (`PK_METHOD_C_CASE3_CYCLE1_PHYS.inp`
  SHA 25661F0E…). Transfer receipt fidelity recorded (deck-SVAR max-d
  0.4466 vs nodal 0.4691 — a concrete transfer-loss candidate).
  NOTE: 290 framework summary numbers (−1.33%) are DRY_RUN_PREFLIGHT
  simulated placeholders — do NOT cite as measurements. Primary −11.33%
  comes from executed HPC/local runs above.
- **312/DC-EXT lineage**: inc15 donor (U2 0.04625080946092959, RF2
  3.0633873228 kN) → inc16 coupled-block plateau (mech ~6e-15 at fixed
  phase, coupled ~1e-8 mechanical lag). This is the strict-convergence
  fingerprint; under NEW criteria (phase ≤1e-6) its phase blocks already
  pass — the open question there is force/forward behavior, not phase tol.

## T1 donor selection (smallest controlled experiment)

**Primary T1 donor: 290 Step-1 state on its OWN coarse mesh (4,671 el).**
Rationale: (a) earliest authentic donor with complete fields locally
(u_nodal/d_nodal 4,813; h_gp/d_gp 18,297 = quad-GP counts to verify);
(b) identical-mesh reconstruction on coarse mesh isolates solver/init/
branch stability from transfer error — exactly the §6 discriminator;
(c) pre-peak, pre-severance (max-d 0.469, ligament intact) so force
continuity ±5% is a meaningful pass/fail (unlike C22 near-critical);
(d) smallest mesh = cheapest controlled test.
T1 protocol: 3× identical-state residual evaluations (mech/phase/proj/
combined per `classify_coupled_residual`, normalization stated); fixed-load
equilibrium recovery at U2=0.05 under NEW targets; record RF2 (target
3.9288±5%), Δd healing min, ΔH preservation, energy/external-work terms.
**Branch interpretation:** T1 fail → solver/init/branch (fix before T2);
T1 pass → proceed T2 (same donor → refined 23,126-el receiver, F1852,
transfer, hold RF vs 3.9288±5%). C21→C22 investigated separately as
near-critical instability candidate (do NOT use as T1 donor; do NOT
constrain RF to mask physical severance).
Secondary (later): 312 inc15 donor for forward-step (T3) discrimination
under new criteria.

## Execution boundary
No PBS/Abaqus run by this selection. Next step via mandatory bridge
publisher (`Invoke-ChatGPTBridge.ps1`): submit T1 package for exact
authorization (local Python coupled evaluation vs Abaqus hold-step deck,
limits, stop rules). Master OPEN.
