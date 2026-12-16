# Capability and Gap Inventory — Method C Experimental Adaptive Increment Controller (V1)

Grounded directly in repository source inspection on branch `exp/method-c-adaptive-increment-controller-v1` (base `e546f45f4`).

| Component | Source & Lines | Current Capability | Identified Gap for Experimental Controller |
| :--- | :--- | :--- | :--- |
| Cycle checkpoint & pointer isolation | `328_agent5_case3_e2e_campaign/campaign_engine.py:580-680,1279-1284` | Atomic `CAMPAIGN_STATE.json`, `ACCEPTED_DONOR.json`, separate `CYCLE_XX_CANDIDATE/REJECTED.json`, `PROMOTED_CYCLE.json` marker | Only coarse remesh-cycle level; `Case3CampaignOrchestrator.run` terminates immediately (`TERMINATED_GATE_FAILED`) on rejection instead of external step rollback + subdivision |
| Within-run UEL rollback & commit | `334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v5_r1.for:427-513,4115-4299` | `LOP=1` + `ITRIAL_RESET` restores trial arrays from committed arrays; `ICOMMIT_NODES` audits bounds/coverage before commit | Internal to one continuous Abaqus job; no external adaptive advance loop |
| Cross-run UEL snapshot / restart | `f42_mixed_uel_committed_obstacle_exp_v5_r1.for:374-425,2500-2720,3020-3450` | `IWRITE_SNAPSHOT` writes 64-bit `cb_committed_state_v3.bin` + receipt; `IREAD_SNAPSHOT` / `IRESTORE_STATE` reads `RL_MODE=2` | **UNQUALIFIED** natively: `G0 R1` (`1429277`) has `restart_parity = UNVERIFIED`; `RC03 V4 R3` Stage-2 unexecuted; `P0` `1429337` queued; snapshot tied to Step-1 LOP=6 |
| Sparse mixed residuals, KKT, energy | `cross_benchmark_resolution_v2/audit_p0_c1_donor_v4_six_gates.py:164-375,422-1190` | Sparse Q4/T3 mech residual (`<= 1e-7 kN`), global RF2, phase KKT (`<= 1e-6 kN*mm`), DAT rounding `UNVERIFIED/FAIL`, inc+cum energy (`<= 1e-7 kN*mm`) | Post-hoc analyzer; not integrated into an online/external closed-loop step controller |
| Causal 2:1 refinement & certification | `cross_benchmark_resolution_v2/donor_space_refiner_v2.py:67-634` | Accepted-state causal marking, 2:1 conforming `Q4->4Q4`/`T3->4T3`, slit flank isolation, `*EQUATION` ties, 100% difference-space certification | Stateless refiner helper; requires transactional controller and fixed-load re-equilibration wrapper |
| Cross-mesh acceptance gate | `cross_benchmark_resolution_v2/shared_acceptance_gate_v2_resolved.py:523-950` | Enforces `[-1e-7, 1+1e-7]`, irreversibility `>= -1e-7`, 100% continuum cert, `±5%` force/energy continuity | Designed for hold transitions; needs explicit separation between load advances ($\Delta u > 0$, no `±5%` force check) and matched-load remeshes ($\Delta u = 0$, `±5%` force/energy mandatory) |

## Explicit Native Checkpoint Restoration Verdict

- **Verdict**: `UNQUALIFIED_PENDING_EXP5R1_RC03_NATIVE_RESTART_PARITY`
- **Action**: Offline transactional rollback uses deep-copied immutable Python `CommittedState` objects verified by bit-exact `float.hex()` SHA-256 digests. Requests asserting native cross-run rollback without an authenticated parity certificate fail closed (`NATIVE_ROLLBACK_UNQUALIFIED`).
