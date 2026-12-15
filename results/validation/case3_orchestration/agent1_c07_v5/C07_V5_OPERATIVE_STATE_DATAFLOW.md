# C07 V5 operative-state source audit and data-flow map

Sources (SHA-256): frozen UEL `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`, RC-03 V4 experimental `92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F`, orchestrator `18491F569BEC8DCB488816622FBB6886666533548DE06A2A4A957C2F6F414DC1`.

```mermaid
flowchart TD
  C06[(C06 accepted terminal ODB state: u_nodal, d_nodal, h_gp)] -->|extract_state_from_odb| JSON[C06_terminal_state.json F89A]
  JSON -->|transfer_nodal_fields: d_rec(node)=d_don_FE(x_node), clamp[0,1]| DN[Nodal receiver damage]
  JSON -->|transfer_gp_history: convex_clamp| RH[Receiver GP history H]
  DN -->|element mean d_avg + deg| IC[*INITIAL CONDITIONS, TYPE=SOLUTION: 18 SVARS/elem]
  RH -->|H slots| IC
  IC -->|Abaqus cold start KSTEP=1,KINC<=1| UEL_F[Frozen UEL CE8D5EDC]
  IC -.->|damage SVARS overwritten, NOT read| DIAG[Diagnostic SVARS d/deg only]
  UEL_F -->|reads ONLY H: quad SVARS 9..12, tri SVARS 7,8,9| PHASE[Phase residual/tangent K(H), F(H)]
  PHASE -->|solve nodal phase DOF U=d| SOLVED[Operative damage field d_operative(x)]
  SOLVED -->|SV_H_TRIAL as STATEV(2) via companion UMAT| JSON_NEXT[Next transferred history TRIAL_PROXY]
  OBST[Damage obstacle lower bound] -.->|NO PATH in frozen UEL / RC03 V4| PHASE
  UEL_F -->|overwrites SVARS(1..4,13,14,15)| DIAG
```

## Key line-pinned findings

- frozen UEL L249: `IF (KSTEP .EQ. 1 .AND. KINC .LE. 1) THEN`
- frozen UEL L252: `SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(8+KPT)`
- frozen UEL L257: `SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(6+KPT)`
- frozen UEL L281: `D_AVG = 0.25D0 * (U(1) + U(2) + U(3) + U(4))`
- frozen UEL L335: `HIST = SV_H_TRIAL(PHYSIDX, KPT)`
- frozen UEL L342: `1          (E_GC*E_L0)*BDB +`
- frozen UEL L346: `RHS(I,1) = RHS(I,1) + CJAC * TWO * HIST * N_VEC(I)`
- frozen UEL L368: `RHS(I,1) = RHS(I,1) - AMATRX(I,J)*U(J)`
- frozen UEL L623: `HIST = SV_H_TRIAL(PHYSIDX, 1)`
- frozen UEL L634: `RHS(I,1) = RHS(I,1) + CJAC * TWO * HIST * N_TRI(I)`
- frozen UEL L362: `SVARS(KPT)   = D_PT`
- frozen UEL L663: `SVARS(8)  = HIST`
- frozen UEL L894: `IF (NSTATV .GE. 2)  STATEV(2)  = SV_H_TRIAL(PHYSIDX, KPT_IDX)`

SVARS READ occurrences in frozen UEL: 8 (all cold-start H reads).

Operative obstacle: **ABSENT** in frozen UEL and RC-03 V4; experimental r5 mechanism is not integrated and experimental r22 loads `SV_D_LOWER` without using it.

