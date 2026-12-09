C ======================================================================
C User Subroutines UEL, UMAT & UEXTERNALDB for Abaqus
C Isolated Package 303: Same-State Combined Q4/T3 + U5 Box-Complementarity
C Revision: f42_mixed_uel_v3.for (303_method_c_case3_uel_v3_r1)
C
C Supported Element Types:
C   Disabled Baseline Mode (CONSTR_MODE = 0, NPROPS = 6 or PROPS(7)<=0.5):
C     JTYPE = 1: 4-Node Quad Phase Element (DOF 3, NDOFEL = 4)
C     JTYPE = 2: 4-Node Quad Mech Element  (DOFs 1, 2, NDOFEL = 8)
C     JTYPE = 3: 3-Node Tri Phase Element  (DOF 3, NDOFEL = 3)
C     JTYPE = 4: 3-Node Tri Mech Element   (DOFs 1, 2, NDOFEL = 6)
C   Enabled Same-State Coupled Mode (CONSTR_MODE = 2, PROPS(7) > 1.5):
C     JTYPE = 11: 4-Node Combined Q4 Element (DOFs 1,2,3, NDOFEL = 12)
C     JTYPE = 13: 3-Node Combined T3 Element (DOFs 1,2,3, NDOFEL = 9)
C     JTYPE = 5 : 1-Node Signed-Multiplier Box Constraint (DOFs 3,4, NDOFEL=2)
C
C Coupling Consistency Fix (V302-COUPLING-01):
C   JTYPE=11/13 evaluates u_trial, d_avg(d_trial), POS_M(u_trial),
C   H_trial = MAX(H_committed, POS_M), mechanical residual R_u, phase residual
C   R_d, and full exact 4-block coupled tangent [K_uu, K_ud; K_du, K_dd]
C   simultaneously at the SAME trial state (u_trial, d_trial), eliminating
C   stale-history 1-iteration staggered exits.
C
C Global Assembled Commit Audit (V302-COMMIT-01..03, V302-FINITE-01):
C   At UEXTERNALDB(LOP=2), verifies every initialized slot is finite
C   (neither NaN nor +/-Inf), satisfies LB - FEAS <= d <= 1 + FEAS, and
C   satisfies assembled global ||(K_d*d - f_d + lam)_node||_inf <= STAT_TOL
C   and ||Phi||_inf <= STAT_TOL before committing LB or H_committed.
C ======================================================================
C Isolated Package 312 REV312-R4-G01 Candidate: Incremental-DOF State Init
C Derived cleanly from frozen Package 304 f42_mixed_uel_v3_r2.for (which remains untouched).
C Supports INCR_U_MODE (JTYPE=11/13 PROPS(8)=1.0, JTYPE=5 PROPS(14)=1.0) so total
C strain/damage/multiplier reconstruct U_LOC = U_BASE + U_ABAQUS, preserving exact
C donor equilibrium at t=0 without zero-displacement unloading/reloading.
C ======================================================================
      LOGICAL FUNCTION IS_FINITE_DP(X)
      DOUBLE PRECISION X
      IS_FINITE_DP = .FALSE.
      IF (X .EQ. X) THEN
        IF ((X - X) .EQ. 0.D0) THEN
          IF (ABS(X) .LT. 1.D300) IS_FINITE_DP = .TRUE.
        ENDIF
      ENDIF
      RETURN
      END

      SUBROUTINE UEXTERNALDB(LOP,LRESTART,TIME,DTIME,KSTEP,KINC)
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER(N_CAPACITY=150000, FEAS_GUARD=1.D-8)

      DOUBLE PRECISION SV_PHASE_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_PHASE_TRIAL(N_CAPACITY)
      DOUBLE PRECISION SV_H_COMMITTED(N_CAPACITY,4)
      DOUBLE PRECISION SV_H_TRIAL(N_CAPACITY,4)
      DOUBLE PRECISION SV_E_FRAC(N_CAPACITY)
      DOUBLE PRECISION SV_E_ELAS(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_F(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_E(N_CAPACITY)

      COMMON /CB_STATE_TRANS/ SV_PHASE_COMMITTED, SV_PHASE_TRIAL,
     1                        SV_H_COMMITTED, SV_H_TRIAL,
     2                        SV_E_FRAC, SV_E_ELAS,
     3                        SV_PSI_F, SV_PSI_E

      DOUBLE PRECISION SV_NODE_LB_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_UB_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_D_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_D_TRIAL(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_LAM_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_LAM_TRIAL(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_PHI_TRIAL(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_NID(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_XY(N_CAPACITY,2)
      DOUBLE PRECISION SWEEP_R_D(N_CAPACITY)
      DOUBLE PRECISION SWEEP_PHI(N_CAPACITY)
      DOUBLE PRECISION MAX_HT_ATTEMPT, COMMIT_STAT_TOL, COMMIT_FEAS_TOL
      INTEGER SV_U5_INIT(N_CAPACITY)
      INTEGER SV_EL_INIT(N_CAPACITY)
      INTEGER SV_NODE_BRANCH(N_CAPACITY)
      INTEGER SV_ELEM_SLOTS(N_CAPACITY,4)
      INTEGER SV_ELEM_NNODE(N_CAPACITY)
      INTEGER SV_EL_SWEEP_MARK(N_CAPACITY)
      INTEGER SV_U5_SWEEP_MARK(N_CAPACITY)
      INTEGER N_U5_ACTIVE, N_EL_ACTIVE, CONSTR_FLAG_GLOBAL
      INTEGER ATTEMPT_COUNT_INC, LAST_KSTEP, LAST_KINC
      INTEGER ROLLBACK_EVENTS, SWEEP_EL_CNT, SWEEP_SEQ
      INTEGER N_PHYS_EXPECTED, N_U5_EXPECTED, N_EL_INIT_CNT
      INTEGER N_U5_INIT_CNT, SNAPSHOT_FLAG

      COMMON /CB_U5_V3/ SV_NODE_LB_COMMITTED, SV_NODE_UB_COMMITTED,
     1                  SV_NODE_D_COMMITTED, SV_NODE_D_TRIAL,
     2                  SV_NODE_LAM_COMMITTED, SV_NODE_LAM_TRIAL,
     3                  SV_NODE_PHI_TRIAL, SV_NODE_NID, SV_NODE_XY,
     4                  SWEEP_R_D, SWEEP_PHI,
     5                  MAX_HT_ATTEMPT, COMMIT_STAT_TOL,
     6                  COMMIT_FEAS_TOL,
     7                  SV_U5_INIT, SV_EL_INIT, SV_NODE_BRANCH,
     8                  SV_ELEM_SLOTS, SV_ELEM_NNODE,
     9                  SV_EL_SWEEP_MARK, SV_U5_SWEEP_MARK,
     A                  N_U5_ACTIVE, N_EL_ACTIVE, CONSTR_FLAG_GLOBAL,
     B                  ATTEMPT_COUNT_INC, LAST_KSTEP, LAST_KINC,
     C                  ROLLBACK_EVENTS, SWEEP_EL_CNT, SWEEP_SEQ,
     D                  N_PHYS_EXPECTED, N_U5_EXPECTED, N_EL_INIT_CNT,
     E                  N_U5_INIT_CNT, SNAPSHOT_FLAG

      DOUBLE PRECISION SV_U_BASE(N_CAPACITY, 8)
      DOUBLE PRECISION SV_D_BASE(N_CAPACITY, 4)
      DOUBLE PRECISION SV_NODE_D_BASE(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_LAM_BASE(N_CAPACITY)
      COMMON /CB_INCR_U_V3/ SV_U_BASE, SV_D_BASE,
     1                      SV_NODE_D_BASE, SV_NODE_LAM_BASE

      LOGICAL IS_FINITE_DP
      INTEGER LOP, LRESTART, KSTEP, KINC, I, KPT, N_EXP_UELS
      INTEGER N_EL_EXP, N_U5_EXP
      INTEGER CNT_AL, CNT_AU, CNT_FREE, CNT_EQ, N_FAIL_GATE
      DOUBLE PRECISION TIME(2), DTIME
      DOUBLE PRECISION TOT_E_ELAS, TOT_E_FRAC, TOT_E_INT
      DOUBLE PRECISION MIN_D, MAX_D, MIN_SL, MIN_SU, MAX_PHI, MAX_RD
      DOUBLE PRECISION MIN_LAM, MAX_LAM, MAX_HT, MAX_HC, MIN_DD
      DOUBLE PRECISION D_VAL, LB_VAL, UB_VAL, LAM_VAL, PHI_VAL, RD_VAL
      DOUBLE PRECISION DD_VAL, SL_VAL, SU_VAL, MIN_D_TR, MAX_D_TR
      DOUBLE PRECISION MIN_DD_TR, S_TOL, F_TOL
      LOGICAL OP_EXISTS, OP_U5, OP_RB
      CHARACTER*512 OUTDIR_STR, CSV_FULL_PATH, U5_CSV_PATH, RB_CSV_PATH
      INTEGER L_OUTDIR

      IF (LOP .EQ. 0) THEN
        DO I=1, N_CAPACITY
          SV_PHASE_COMMITTED(I)    = 0.D0
          SV_PHASE_TRIAL(I)        = 0.D0
          SV_E_FRAC(I)             = 0.D0
          SV_E_ELAS(I)             = 0.D0
          SV_PSI_F(I)              = 0.D0
          SV_PSI_E(I)              = 0.D0
          SV_NODE_LB_COMMITTED(I)  = 0.D0
          SV_NODE_UB_COMMITTED(I)  = 1.D0
          SV_NODE_D_COMMITTED(I)   = 0.D0
          SV_NODE_D_TRIAL(I)       = 0.D0
          SV_NODE_LAM_COMMITTED(I) = 0.D0
          SV_NODE_LAM_TRIAL(I)     = 0.D0
          SV_NODE_PHI_TRIAL(I)     = 0.D0
          SV_NODE_NID(I)           = 0.D0
          SV_NODE_XY(I, 1)         = 0.D0
          SV_NODE_XY(I, 2)         = 0.D0
          SWEEP_R_D(I)             = 0.D0
          SWEEP_PHI(I)             = 0.D0
          SV_U5_INIT(I)            = 0
          SV_EL_INIT(I)            = 0
          SV_NODE_BRANCH(I)        = 0
          SV_ELEM_NNODE(I)         = 0
          SV_EL_SWEEP_MARK(I)      = 0
          SV_U5_SWEEP_MARK(I)      = 0
          DO KPT=1, 4
            SV_H_COMMITTED(I, KPT) = 0.D0
            SV_H_TRIAL(I, KPT)     = 0.D0
            SV_ELEM_SLOTS(I, KPT)  = 0
            SV_D_BASE(I, KPT)      = 0.D0
          ENDDO
          DO KPT=1, 8
            SV_U_BASE(I, KPT)      = 0.D0
          ENDDO
          SV_NODE_D_BASE(I)        = 0.D0
          SV_NODE_LAM_BASE(I)      = 0.D0
        ENDDO

        N_U5_ACTIVE        = 0
        N_EL_ACTIVE        = 0
        CONSTR_FLAG_GLOBAL = 0
        ATTEMPT_COUNT_INC  = 0
        LAST_KSTEP         = 0
        LAST_KINC          = 0
        ROLLBACK_EVENTS    = 0
        MAX_HT_ATTEMPT     = 0.D0
        COMMIT_STAT_TOL    = 1.D-7
        COMMIT_FEAS_TOL    = 1.D-9
        SWEEP_EL_CNT       = 0
        SWEEP_SEQ          = 1
        N_PHYS_EXPECTED    = 0
        N_U5_EXPECTED      = 0
        N_EL_INIT_CNT      = 0
        N_U5_INIT_CNT      = 0
        SNAPSHOT_FLAG      = 0

        CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
        CSV_FULL_PATH = OUTDIR_STR(1:L_OUTDIR) //
     1                  '/uel_energy_balance.csv'
        OPEN(UNIT=105, FILE=TRIM(CSV_FULL_PATH),
     1       STATUS='UNKNOWN', ACTION='WRITE')
        WRITE(105, 10) 'Step,Increment,TotalTime,StepTime,' //
     1                 'E_elastic_kNmm,E_fracture_kNmm,E_total_kNmm'
 10     FORMAT(A)

      ELSE IF (LOP .EQ. 1) THEN
        IF (KSTEP .EQ. LAST_KSTEP .AND. KINC .EQ. LAST_KINC
     1      .AND. KINC .GE. 1) THEN
          ROLLBACK_EVENTS   = ROLLBACK_EVENTS + 1
          ATTEMPT_COUNT_INC = ATTEMPT_COUNT_INC + 1
          IF (CONSTR_FLAG_GLOBAL .EQ. 2 .AND. N_U5_ACTIVE .GT. 0) THEN
            MIN_D_TR  =  1.D30
            MAX_D_TR  = -1.D30
            MIN_DD_TR =  1.D30
            DO I=1, N_U5_ACTIVE
              IF (SV_U5_INIT(I) .EQ. 1) THEN
                D_VAL = SV_NODE_D_TRIAL(I)
                IF (D_VAL .LT. MIN_D_TR) MIN_D_TR = D_VAL
                IF (D_VAL .GT. MAX_D_TR) MAX_D_TR = D_VAL
                DD_VAL = D_VAL - SV_NODE_LB_COMMITTED(I)
                IF (DD_VAL .LT. MIN_DD_TR) MIN_DD_TR = DD_VAL
              ENDIF
            ENDDO
            INQUIRE(UNIT=107, OPENED=OP_RB)
            IF (.NOT. OP_RB) THEN
              CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
              RB_CSV_PATH = OUTDIR_STR(1:L_OUTDIR) //
     1                      '/uel_commit_rollback_audit.csv'
              OPEN(UNIT=107, FILE=TRIM(RB_CSV_PATH),
     1             STATUS='UNKNOWN', ACTION='WRITE')
              WRITE(107, 10) 'Event,Step,Increment,Attempt,' //
     1          'RollbackCount,MinDTrial,MaxDTrial,MaxHTrial,' //
     2          'MinDeltaDFromLB'
            ENDIF
            WRITE(107, 30) 'LOP1_ROLLBACK_BEFORE_RESTORE', KSTEP,
     1        KINC, ATTEMPT_COUNT_INC, ROLLBACK_EVENTS,
     2        MIN_D_TR, MAX_D_TR, MAX_HT_ATTEMPT, MIN_DD_TR
            CALL FLUSH(107)
            IF (SNAPSHOT_FLAG .EQ. 1) THEN
              CALL DUMP_V3_SNAPSHOT('LOP1_BEFORE_RESTORE', KSTEP, KINC,
     1          ATTEMPT_COUNT_INC, ROLLBACK_EVENTS)
            ENDIF
          ENDIF
        ELSE
          LAST_KSTEP        = KSTEP
          LAST_KINC         = KINC
          ATTEMPT_COUNT_INC = 1
        ENDIF

        MAX_HT_ATTEMPT   = 0.D0
        SWEEP_EL_CNT     = 0
        SWEEP_SEQ        = SWEEP_SEQ + 1
        DO I=1, N_CAPACITY
          SV_PHASE_TRIAL(I)    = SV_PHASE_COMMITTED(I)
          SV_NODE_D_TRIAL(I)   = SV_NODE_D_COMMITTED(I)
          SV_NODE_LAM_TRIAL(I) = SV_NODE_LAM_COMMITTED(I)
          SWEEP_R_D(I)         = 0.D0
          SWEEP_PHI(I)         = 0.D0
          DO KPT=1, 4
            SV_H_TRIAL(I, KPT) = SV_H_COMMITTED(I, KPT)
            IF (SV_H_COMMITTED(I, KPT) .GT. MAX_HT_ATTEMPT) THEN
              MAX_HT_ATTEMPT = SV_H_COMMITTED(I, KPT)
            ENDIF
          ENDDO
        ENDDO

        IF (CONSTR_FLAG_GLOBAL .EQ. 2 .AND. N_U5_ACTIVE .GT. 0
     1      .AND. ATTEMPT_COUNT_INC .GT. 1 .AND. KINC .GE. 1) THEN
          MIN_D_TR  =  1.D30
          MAX_D_TR  = -1.D30
          MIN_DD_TR =  1.D30
          DO I=1, N_U5_ACTIVE
            IF (SV_U5_INIT(I) .EQ. 1) THEN
              D_VAL = SV_NODE_D_TRIAL(I)
              IF (D_VAL .LT. MIN_D_TR) MIN_D_TR = D_VAL
              IF (D_VAL .GT. MAX_D_TR) MAX_D_TR = D_VAL
              DD_VAL = D_VAL - SV_NODE_LB_COMMITTED(I)
              IF (DD_VAL .LT. MIN_DD_TR) MIN_DD_TR = DD_VAL
            ENDIF
          ENDDO
          INQUIRE(UNIT=107, OPENED=OP_RB)
          IF (OP_RB) THEN
            WRITE(107, 30) 'LOP1_RESTORED_FROM_COMMITTED', KSTEP,
     1        KINC, ATTEMPT_COUNT_INC, ROLLBACK_EVENTS,
     2        MIN_D_TR, MAX_D_TR, MAX_HT_ATTEMPT, MIN_DD_TR
            CALL FLUSH(107)
          ENDIF
          IF (SNAPSHOT_FLAG .EQ. 1) THEN
            CALL DUMP_V3_SNAPSHOT('LOP1_AFTER_RESTORE', KSTEP, KINC,
     1        ATTEMPT_COUNT_INC, ROLLBACK_EVENTS)
          ENDIF
        ENDIF

      ELSE IF (LOP .EQ. 2) THEN
        IF (CONSTR_FLAG_GLOBAL .EQ. 2 .AND. N_U5_ACTIVE .GT. 0
     1      .AND. KINC .GE. 1) THEN
          S_TOL = COMMIT_STAT_TOL
          IF (S_TOL .LE. 0.D0) S_TOL = 1.D-7
          F_TOL = COMMIT_FEAS_TOL
          IF (F_TOL .LE. 0.D0) F_TOL = 1.D-9
          CNT_AL      = 0
          CNT_AU      = 0
          CNT_FREE    = 0
          CNT_EQ      = 0
          N_FAIL_GATE = 0
          MIN_D       =  1.D30
          MAX_D       = -1.D30
          MIN_SL      =  1.D30
          MIN_SU      =  1.D30
          MAX_PHI     =  0.D0
          MAX_RD      =  0.D0
          MIN_LAM     =  1.D30
          MAX_LAM     = -1.D30
          MIN_DD      =  1.D30

C         V303-SWEEP-01: Verify exact deck-expected element & U5 counts
          N_EL_EXP = N_EL_ACTIVE
          IF (N_PHYS_EXPECTED .GT. 0) N_EL_EXP = N_PHYS_EXPECTED
          N_U5_EXP = N_U5_ACTIVE
          IF (N_U5_EXPECTED .GT. 0) N_U5_EXP = N_U5_EXPECTED
          N_EXP_UELS = N_EL_EXP + N_U5_EXP
          IF (N_EL_INIT_CNT .NE. N_EL_EXP .OR.
     1        N_U5_INIT_CNT .NE. N_U5_EXP .OR.
     2        SWEEP_EL_CNT  .NE. N_EXP_UELS) THEN
            N_FAIL_GATE = N_FAIL_GATE + 1
          ENDIF
          DO I=1, N_EL_EXP
            IF (SV_EL_INIT(I) .NE. 1) THEN
              WRITE(7,*) 'ERROR: Uninitialized phys elem at LOP=2:', I
              CALL XIT
            ENDIF
          ENDDO

          DO I=1, N_U5_EXP
            IF (SV_U5_INIT(I) .NE. 1) THEN
              WRITE(7,*) 'ERROR: Uninitialized U5 slot at LOP=2:', I
              CALL XIT
            ENDIF
            D_VAL   = SV_NODE_D_TRIAL(I)
            LB_VAL  = SV_NODE_LB_COMMITTED(I)
            UB_VAL  = SV_NODE_UB_COMMITTED(I)
            LAM_VAL = SV_NODE_LAM_TRIAL(I)
            PHI_VAL = SWEEP_PHI(I)
            RD_VAL  = SWEEP_R_D(I)

            IF (.NOT. (IS_FINITE_DP(D_VAL) .AND. IS_FINITE_DP(LAM_VAL)
     1          .AND. IS_FINITE_DP(PHI_VAL)
     2          .AND. IS_FINITE_DP(RD_VAL))) THEN
              N_FAIL_GATE = N_FAIL_GATE + 1
            ELSE
              SL_VAL = D_VAL - LB_VAL
              SU_VAL = UB_VAL - D_VAL
C             V303-COMMIT-02: Separate dimensionless F_TOL from S_TOL
              IF (SL_VAL .LT. -F_TOL .OR.
     1            SU_VAL .LT. -F_TOL .OR.
     2            ABS(PHI_VAL) .GT. S_TOL .OR.
     3            ABS(RD_VAL) .GT. S_TOL) THEN
                N_FAIL_GATE = N_FAIL_GATE + 1
              ENDIF
              IF (D_VAL .LT. MIN_D) MIN_D = D_VAL
              IF (D_VAL .GT. MAX_D) MAX_D = D_VAL
              IF (SL_VAL .LT. MIN_SL) MIN_SL = SL_VAL
              IF (SU_VAL .LT. MIN_SU) MIN_SU = SU_VAL
              IF (ABS(PHI_VAL) .GT. MAX_PHI) MAX_PHI = ABS(PHI_VAL)
              IF (ABS(RD_VAL)  .GT. MAX_RD)  MAX_RD  = ABS(RD_VAL)
              IF (LAM_VAL .LT. MIN_LAM) MIN_LAM = LAM_VAL
              IF (LAM_VAL .GT. MAX_LAM) MAX_LAM = LAM_VAL
              DD_VAL = D_VAL - SV_NODE_D_COMMITTED(I)
              IF (DD_VAL .LT. MIN_DD) MIN_DD = DD_VAL
            ENDIF

            IF (SV_NODE_BRANCH(I) .EQ. 1) THEN
              CNT_AL = CNT_AL + 1
            ELSE IF (SV_NODE_BRANCH(I) .EQ. 2) THEN
              CNT_AU = CNT_AU + 1
            ELSE IF (SV_NODE_BRANCH(I) .EQ. 3) THEN
              CNT_EQ = CNT_EQ + 1
            ELSE
              CNT_FREE = CNT_FREE + 1
            ENDIF
          ENDDO

          IF (N_FAIL_GATE .GT. 0) THEN
            INQUIRE(UNIT=107, OPENED=OP_RB)
            IF (.NOT. OP_RB) THEN
              CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
              RB_CSV_PATH = OUTDIR_STR(1:L_OUTDIR) //
     1                      '/uel_commit_rollback_audit.csv'
              OPEN(UNIT=107, FILE=TRIM(RB_CSV_PATH),
     1             STATUS='UNKNOWN', ACTION='WRITE')
              WRITE(107, 10) 'Event,Step,Increment,Attempt,' //
     1          'RollbackCount,MinDTrial,MaxDTrial,MaxHTrial,' //
     2          'MinDeltaDFromLB'
            ENDIF
            WRITE(107, 30) 'LOP2_REJECT_COUPLED_GATE', KSTEP, KINC,
     1        ATTEMPT_COUNT_INC, ROLLBACK_EVENTS, MIN_D, MAX_D,
     2        MAX_HT_ATTEMPT, MIN_SL
            CALL FLUSH(107)
            WRITE(7,*) 'ERROR: V3 coupled commit gate failed Step/Inc:',
     1        KSTEP, KINC, ' N_FAIL=', N_FAIL_GATE,
     2        ' sweep_el=', SWEEP_EL_CNT, '/', N_EXP_UELS,
     3        ' min_sl=', MIN_SL, ' min_su=', MIN_SU,
     4        ' max_phi=', MAX_PHI, ' max_rd=', MAX_RD
            CALL XIT
          ENDIF
        ENDIF

        MAX_HT = 0.D0
        MAX_HC = 0.D0
        DO I=1, N_CAPACITY
          SV_PHASE_COMMITTED(I) = SV_PHASE_TRIAL(I)
          DO KPT=1, 4
            IF (SV_H_TRIAL(I, KPT) .GT. MAX_HT) THEN
              MAX_HT = SV_H_TRIAL(I, KPT)
            ENDIF
            SV_H_COMMITTED(I, KPT) = SV_H_TRIAL(I, KPT)
            IF (SV_H_COMMITTED(I, KPT) .GT. MAX_HC) THEN
              MAX_HC = SV_H_COMMITTED(I, KPT)
            ENDIF
          ENDDO
        ENDDO

        IF (CONSTR_FLAG_GLOBAL .EQ. 2 .AND. N_U5_ACTIVE .GT. 0
     1      .AND. KINC .GE. 1) THEN
          DO I=1, N_U5_EXP
            D_VAL  = SV_NODE_D_TRIAL(I)
            LB_VAL = SV_NODE_LB_COMMITTED(I)
            UB_VAL = SV_NODE_UB_COMMITTED(I)
C           V303-COMMIT-03: Preserve raw D_COMMITTED without clipping;
C           bound next LB <= UB so finite-precision tolerance cannot
C           create infeasible lb > ub on the subsequent increment.
            IF (D_VAL .GT. LB_VAL) THEN
              IF (D_VAL .LE. UB_VAL) THEN
                SV_NODE_LB_COMMITTED(I) = D_VAL
              ELSE
                SV_NODE_LB_COMMITTED(I) = UB_VAL
              ENDIF
            ENDIF
            IF (SV_NODE_LB_COMMITTED(I) .GT. UB_VAL) THEN
              WRITE(7,*) 'ERROR: Infeasible committed LB > UB:', I
              CALL XIT
            ENDIF
            SV_NODE_D_COMMITTED(I)   = D_VAL
            SV_NODE_LAM_COMMITTED(I) = SV_NODE_LAM_TRIAL(I)
          ENDDO

          INQUIRE(UNIT=106, OPENED=OP_U5)
          IF (.NOT. OP_U5) THEN
            CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
            U5_CSV_PATH = OUTDIR_STR(1:L_OUTDIR) //
     1                    '/uel_u5_state_audit.csv'
            OPEN(UNIT=106, FILE=TRIM(U5_CSV_PATH),
     1           STATUS='UNKNOWN', ACTION='WRITE')
            WRITE(106, 10) 'Step,Increment,TotalTime,ActiveLower,' //
     1        'ActiveUpper,FreeCount,EqBoundCount,MinD,MaxD,' //
     2        'MinSlackL,MinSlackU,MaxPhiAbs,MaxAssembledRdAbs,' //
     3        'MinLam,MaxLam,MaxHistTrial,MaxHistCommitted,' //
     4        'MinDeltaDCommitted,AttemptCount,RollbackCount'
          ENDIF
          WRITE(106, 25) KSTEP, KINC, TIME(2), CNT_AL, CNT_AU,
     1      CNT_FREE, CNT_EQ, MIN_D, MAX_D, MIN_SL, MIN_SU, MAX_PHI,
     2      MAX_RD, MIN_LAM, MAX_LAM, MAX_HT, MAX_HC, MIN_DD,
     3      ATTEMPT_COUNT_INC, ROLLBACK_EVENTS
          CALL FLUSH(106)

          INQUIRE(UNIT=107, OPENED=OP_RB)
          IF (.NOT. OP_RB) THEN
            CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
            RB_CSV_PATH = OUTDIR_STR(1:L_OUTDIR) //
     1                    '/uel_commit_rollback_audit.csv'
            OPEN(UNIT=107, FILE=TRIM(RB_CSV_PATH),
     1           STATUS='UNKNOWN', ACTION='WRITE')
            WRITE(107, 10) 'Event,Step,Increment,Attempt,' //
     1        'RollbackCount,MinDTrial,MaxDTrial,MaxHTrial,' //
     2        'MinDeltaDFromLB'
          ENDIF
          WRITE(107, 30) 'LOP2_COMMIT', KSTEP, KINC,
     1      ATTEMPT_COUNT_INC, ROLLBACK_EVENTS, MIN_D, MAX_D,
     2      MAX_HT_ATTEMPT, MIN_SL
          CALL FLUSH(107)
          IF (SNAPSHOT_FLAG .EQ. 1) THEN
            CALL DUMP_V3_SNAPSHOT('LOP2_COMMIT', KSTEP, KINC,
     1        ATTEMPT_COUNT_INC, ROLLBACK_EVENTS)
          ENDIF
        ENDIF

        TOT_E_ELAS = 0.D0
        TOT_E_FRAC = 0.D0
        DO I=1, N_CAPACITY
          TOT_E_ELAS = TOT_E_ELAS + SV_E_ELAS(I)
          TOT_E_FRAC = TOT_E_FRAC + SV_E_FRAC(I)
        ENDDO
        TOT_E_INT = TOT_E_ELAS + TOT_E_FRAC

        INQUIRE(UNIT=105, OPENED=OP_EXISTS)
        IF (.NOT. OP_EXISTS) THEN
          CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
          CSV_FULL_PATH = OUTDIR_STR(1:L_OUTDIR) //
     1                    '/uel_energy_balance.csv'
          OPEN(UNIT=105, FILE=TRIM(CSV_FULL_PATH),
     1         STATUS='UNKNOWN', POSITION='APPEND', ACTION='WRITE')
        ENDIF
        WRITE(105, 20) KSTEP, KINC, TIME(2), TIME(1),
     1                 TOT_E_ELAS, TOT_E_FRAC, TOT_E_INT
 20     FORMAT(I4,',',I6,',',E16.8,',',E16.8,',',E16.8,',',
     1         E16.8,',',E16.8)
 25     FORMAT(I4,',',I6,',',E16.8,',',I6,',',I6,',',I6,',',I6,',',
     1         E16.8,',',E16.8,',',E16.8,',',E16.8,',',E16.8,',',
     2         E16.8,',',E16.8,',',E16.8,',',E16.8,',',E16.8,',',
     3         E16.8,',',I6,',',I6)
 30     FORMAT(A,',',I4,',',I6,',',I6,',',I6,',',E16.8,',',E16.8,
     1         ',',E16.8,',',E16.8)
        CALL FLUSH(105)

      ELSE IF (LOP .EQ. 3) THEN
        INQUIRE(UNIT=105, OPENED=OP_EXISTS)
        IF (OP_EXISTS) CLOSE(105)
        INQUIRE(UNIT=106, OPENED=OP_U5)
        IF (OP_U5) CLOSE(106)
        INQUIRE(UNIT=107, OPENED=OP_RB)
        IF (OP_RB) CLOSE(107)
      ENDIF

      RETURN
      END

C ======================================================================
C User Subroutine UEL: Baseline + Same-State Combined Q4/T3 + U5 Box-KKT
C ======================================================================
      SUBROUTINE UEL(RHS,AMATRX,SVARS,ENERGY,NDOFEL,NRHS,NSVARS,
     1     PROPS,NPROPS,COORDS,MCRD,NNODE,U,DU,V,A,JTYPE,TIME,DTIME,
     2     KSTEP,KINC,JELEM,PARAMS,NDLOAD,JDLTYP,ADLMAG,PREDEF,
     3     NPREDF,LFLAGS,MLVARX,DDLMAG,MDLOAD,PNEWDT,JPROPS,NJPROP,
     4     PERIOD)
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER(ZERO=0.D0,ONE=1.D0,TWO=2.D0,THREE=3.D0,FOUR=4.D0,
     1 HALF=0.5D0,SIX=6.D0,N_CAPACITY=150000)

      DIMENSION RHS(MLVARX,NRHS),AMATRX(NDOFEL,NDOFEL),
     1     SVARS(NSVARS),ENERGY(8),PROPS(NPROPS),
     2     COORDS(MCRD,NNODE),U(NDOFEL),DU(NDOFEL),V(NDOFEL),
     3     A(NDOFEL),TIME(2),PARAMS(*),JDLTYP(MDLOAD,*),
     4     ADLMAG(MDLOAD,*),PREDEF(2,NPREDF,NNODE),
     5     LFLAGS(*),DDLMAG(MDLOAD,*),JPROPS(*)

      DOUBLE PRECISION SV_PHASE_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_PHASE_TRIAL(N_CAPACITY)
      DOUBLE PRECISION SV_H_COMMITTED(N_CAPACITY,4)
      DOUBLE PRECISION SV_H_TRIAL(N_CAPACITY,4)
      DOUBLE PRECISION SV_E_FRAC(N_CAPACITY)
      DOUBLE PRECISION SV_E_ELAS(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_F(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_E(N_CAPACITY)

      COMMON /CB_STATE_TRANS/ SV_PHASE_COMMITTED, SV_PHASE_TRIAL,
     1                        SV_H_COMMITTED, SV_H_TRIAL,
     2                        SV_E_FRAC, SV_E_ELAS,
     3                        SV_PSI_F, SV_PSI_E

      DOUBLE PRECISION SV_NODE_LB_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_UB_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_D_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_D_TRIAL(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_LAM_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_LAM_TRIAL(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_PHI_TRIAL(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_NID(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_XY(N_CAPACITY,2)
      DOUBLE PRECISION SWEEP_R_D(N_CAPACITY)
      DOUBLE PRECISION SWEEP_PHI(N_CAPACITY)
      DOUBLE PRECISION MAX_HT_ATTEMPT, COMMIT_STAT_TOL, COMMIT_FEAS_TOL
      INTEGER SV_U5_INIT(N_CAPACITY)
      INTEGER SV_EL_INIT(N_CAPACITY)
      INTEGER SV_NODE_BRANCH(N_CAPACITY)
      INTEGER SV_ELEM_SLOTS(N_CAPACITY,4)
      INTEGER SV_ELEM_NNODE(N_CAPACITY)
      INTEGER SV_EL_SWEEP_MARK(N_CAPACITY)
      INTEGER SV_U5_SWEEP_MARK(N_CAPACITY)
      INTEGER N_U5_ACTIVE, N_EL_ACTIVE, CONSTR_FLAG_GLOBAL
      INTEGER ATTEMPT_COUNT_INC, LAST_KSTEP, LAST_KINC
      INTEGER ROLLBACK_EVENTS, SWEEP_EL_CNT, SWEEP_SEQ
      INTEGER N_PHYS_EXPECTED, N_U5_EXPECTED, N_EL_INIT_CNT
      INTEGER N_U5_INIT_CNT, SNAPSHOT_FLAG

      COMMON /CB_U5_V3/ SV_NODE_LB_COMMITTED, SV_NODE_UB_COMMITTED,
     1                  SV_NODE_D_COMMITTED, SV_NODE_D_TRIAL,
     2                  SV_NODE_LAM_COMMITTED, SV_NODE_LAM_TRIAL,
     3                  SV_NODE_PHI_TRIAL, SV_NODE_NID, SV_NODE_XY,
     4                  SWEEP_R_D, SWEEP_PHI,
     5                  MAX_HT_ATTEMPT, COMMIT_STAT_TOL,
     6                  COMMIT_FEAS_TOL,
     7                  SV_U5_INIT, SV_EL_INIT, SV_NODE_BRANCH,
     8                  SV_ELEM_SLOTS, SV_ELEM_NNODE,
     9                  SV_EL_SWEEP_MARK, SV_U5_SWEEP_MARK,
     A                  N_U5_ACTIVE, N_EL_ACTIVE, CONSTR_FLAG_GLOBAL,
     B                  ATTEMPT_COUNT_INC, LAST_KSTEP, LAST_KINC,
     C                  ROLLBACK_EVENTS, SWEEP_EL_CNT, SWEEP_SEQ,
     D                  N_PHYS_EXPECTED, N_U5_EXPECTED, N_EL_INIT_CNT,
     E                  N_U5_INIT_CNT, SNAPSHOT_FLAG

      DOUBLE PRECISION SV_U_BASE(N_CAPACITY, 8)
      DOUBLE PRECISION SV_D_BASE(N_CAPACITY, 4)
      DOUBLE PRECISION SV_NODE_D_BASE(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_LAM_BASE(N_CAPACITY)
      COMMON /CB_INCR_U_V3/ SV_U_BASE, SV_D_BASE,
     1                      SV_NODE_D_BASE, SV_NODE_LAM_BASE

      LOGICAL IS_FINITE_DP
      INTEGER INCR_U_MODE
      DOUBLE PRECISION W4(4), XG4(4), YG4(4)
      DOUBLE PRECISION W3(3), XG3(3), YG3(3)
      DOUBLE PRECISION B(3,8), B_PHASE(2,4), B_TRI(3,6), B_PHTRI(2,3)
      DOUBLE PRECISION D_ELAS(3,3), STRESS(3), STRESS_0(3), STRAIN(3)
      DOUBLE PRECISION N_VEC(4), N_TRI(3), D_N(2,4), D_NTRI(2,3)
      DOUBLE PRECISION BDB
      DOUBLE PRECISION U_LOC(8), D_LOC(4), R_U(8), R_D(4)
      DOUBLE PRECISION K_UU(8,8), K_UD(8,4), K_DU(4,8), K_DD(4,4)
      DOUBLE PRECISION F0_GP(8), S_POS(3), DPOS_DU(8)
      INTEGER MAP_U(8), MAP_D(4)

      INTEGER I, J, K, L, IA, IB, KPT, KRHS, PHYSIDX, N_PHYS, NGPT
      INTEGER CONSTR_MODE, U5_OFFSET, BRANCH, SLOT_A, NM_NODE
      LOGICAL IS_MUTABLE, IS_INIT_CALL, IS_HIST_ACT
      DOUBLE PRECISION XI, ETA, WT, CJAC, DETJ, JAC(2,2), INVJ(2,2)
      DOUBLE PRECISION D_AVG, DEG, D_DEG_DD, HIST, H_BASE
      DOUBLE PRECISION E_MOD, E_NU, E_L0, E_GC, E_K, D_VAL
      DOUBLE PRECISION E11, E22, E12, TR_E, E_POS, POS_M
      DOUBLE PRECISION C11_0, C12_0, C22_0, C33_0
      DOUBLE PRECISION C11_MECH, C12_MECH, C22_MECH, C33_MECH
      DOUBLE PRECISION F_INT(8)
      DOUBLE PRECISION D_PT, GRAD_D(2), GRAD_D_SQ, PSI_F_PT
      DOUBLE PRECISION E_FRAC_ELEM, VOL_ELEM, PSI_E_PT, E_ELAS_ELEM
      DOUBLE PRECISION PEN_C, D_CUR, LAM_CUR, LB_CUR, UB_CUR
      DOUBLE PRECISION Z_VAL, PHI_VAL, LB_0, UB_0, LAM_0, D_BASE_0
      DOUBLE PRECISION BTX, BTY

      IF (NPROPS .LT. 6) THEN
        WRITE(7,*) 'ERROR: NPROPS < 6:', NPROPS, ' JELEM=', JELEM
        CALL XIT
      ENDIF

      E_L0   = PROPS(1)
      E_GC   = PROPS(2)
      E_MOD  = PROPS(3)
      E_NU   = PROPS(4)
      E_K    = PROPS(5)
      N_PHYS = INT(PROPS(6))

C     V302-PROPS-01: Strictly nested NPROPS bounds check
      CONSTR_MODE = 0
      IF (NPROPS .GE. 7) THEN
        IF (PROPS(7) .GT. 1.5D0) THEN
          CONSTR_MODE = 2
        ELSE IF (PROPS(7) .GT. 0.5D0) THEN
          WRITE(7,*) 'ERROR: Package 303 rejects legacy layered mode 1'
          CALL XIT
        ENDIF
      ENDIF

C     V302-NONMUTATING-01: Strict separation of init vs mutable eq calls
      IS_INIT_CALL = .FALSE.
      IF (KSTEP .EQ. 1 .AND. KINC .LE. 1) THEN
        IF (LFLAGS(3) .EQ. 1 .OR. LFLAGS(3) .EQ. 2 .OR.
     1      LFLAGS(3) .EQ. 4 .OR. LFLAGS(3) .EQ. 5) THEN
          IS_INIT_CALL = .TRUE.
        ENDIF
      ENDIF

      IS_MUTABLE = .FALSE.
      IF (KINC .GE. 1 .AND. LFLAGS(3) .EQ. 1) THEN
        IS_MUTABLE = .TRUE.
      ENDIF

      IF (CONSTR_MODE .EQ. 2 .AND. (IS_INIT_CALL .OR. IS_MUTABLE)) THEN
        CONSTR_FLAG_GLOBAL = 2
      ENDIF

      DO KRHS=1, NRHS
        DO I=1, NDOFEL
          RHS(I, KRHS) = ZERO
        ENDDO
      ENDDO

      DO I=1, NDOFEL
        DO J=1, NDOFEL
          AMATRX(I,J) = ZERO
        ENDDO
      ENDDO

      DO I=1, 8
        ENERGY(I) = ZERO
      ENDDO

      IF (JTYPE .EQ. 1 .OR. JTYPE .EQ. 3 .OR.
     1    JTYPE .EQ. 11 .OR. JTYPE .EQ. 13) THEN
        PHYSIDX = JELEM
      ELSE IF (JTYPE .EQ. 2 .OR. JTYPE .EQ. 4) THEN
        PHYSIDX = JELEM - N_PHYS
      ELSE IF (JTYPE .EQ. 5) THEN
        IF (NPROPS .LT. 9) THEN
          WRITE(7,*) 'ERROR: JTYPE=5 requires NPROPS >= 9:', NPROPS
          CALL XIT
        ENDIF
        U5_OFFSET = INT(PROPS(8))
        IF (U5_OFFSET .LT. 2*N_PHYS) THEN
          WRITE(7,*) 'ERROR: U5_OFFSET < 2*N_PHYS:', U5_OFFSET, N_PHYS
          CALL XIT
        ENDIF
        PHYSIDX = JELEM - U5_OFFSET
      ELSE
        WRITE(7,*) 'ERROR: Unsupported JTYPE in f42_mixed_uel_v3:',
     1    JTYPE, ' JELEM=', JELEM
        CALL XIT
      ENDIF

      IF (PHYSIDX .LT. 1 .OR. PHYSIDX .GT. N_CAPACITY) THEN
        WRITE(7,*) 'ERROR: PHYSIDX out of bounds:', PHYSIDX,
     1    ' JELEM=', JELEM, ' JTYPE=', JTYPE
        CALL XIT
      ENDIF

      IF (CONSTR_MODE .EQ. 2 .AND. IS_MUTABLE) THEN
        IF (JTYPE .EQ. 11 .OR. JTYPE .EQ. 13) THEN
          IF (SV_EL_SWEEP_MARK(PHYSIDX) .EQ. SWEEP_SEQ) THEN
            SWEEP_SEQ    = SWEEP_SEQ + 1
            SWEEP_EL_CNT = 0
            DO I=1, N_U5_ACTIVE
              SWEEP_R_D(I) = ZERO
              SWEEP_PHI(I) = ZERO
            ENDDO
          ENDIF
          SV_EL_SWEEP_MARK(PHYSIDX) = SWEEP_SEQ
          SWEEP_EL_CNT              = SWEEP_EL_CNT + 1
        ELSE IF (JTYPE .EQ. 5) THEN
          IF (SV_U5_SWEEP_MARK(PHYSIDX) .EQ. SWEEP_SEQ) THEN
            SWEEP_SEQ    = SWEEP_SEQ + 1
            SWEEP_EL_CNT = 0
            DO I=1, N_U5_ACTIVE
              SWEEP_R_D(I) = ZERO
              SWEEP_PHI(I) = ZERO
            ENDDO
          ENDIF
          SV_U5_SWEEP_MARK(PHYSIDX) = SWEEP_SEQ
          SWEEP_EL_CNT              = SWEEP_EL_CNT + 1
        ENDIF
      ENDIF

C ======================================================================
C DISABLED BASELINE MODE (CONSTR_MODE = 0, JTYPE = 1..4)
C ======================================================================
      IF (JTYPE .GE. 1 .AND. JTYPE .LE. 4) THEN
        IF (CONSTR_MODE .NE. 0) THEN
          WRITE(7,*) 'ERROR: JTYPE 1..4 disabled when CONSTR_MODE=2:',
     1      JTYPE
          CALL XIT
        ENDIF
        IF (JTYPE .EQ. 1 .OR. JTYPE .EQ. 3) THEN
          IF (KSTEP .EQ. 1 .AND. KINC .LE. 1) THEN
            IF (JTYPE .EQ. 1) THEN
              DO KPT=1, 4
                SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(8+KPT)
                SV_H_TRIAL(PHYSIDX, KPT)     = SVARS(8+KPT)
              ENDDO
            ELSE
              DO KPT=1, 3
                SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(6+KPT)
                SV_H_TRIAL(PHYSIDX, KPT)     = SVARS(6+KPT)
              ENDDO
            ENDIF
          ENDIF
        ENDIF
      ENDIF

      IF (JTYPE .EQ. 1) THEN
        XG4(1) = -0.577350269189626D0
        YG4(1) = -0.577350269189626D0
        W4(1)  =  1.0D0
        XG4(2) =  0.577350269189626D0
        YG4(2) = -0.577350269189626D0
        W4(2)  =  1.0D0
        XG4(3) =  0.577350269189626D0
        YG4(3) =  0.577350269189626D0
        W4(3)  =  1.0D0
        XG4(4) = -0.577350269189626D0
        YG4(4) =  0.577350269189626D0
        W4(4)  =  1.0D0

        D_AVG = 0.25D0 * (U(1) + U(2) + U(3) + U(4))
        SV_PHASE_TRIAL(PHYSIDX) = D_AVG
        E_FRAC_ELEM = ZERO
        VOL_ELEM    = ZERO

        DO KPT=1, 4
          XI  = XG4(KPT)
          ETA = YG4(KPT)
          WT  = W4(KPT)
          N_VEC(1) = 0.25D0*(ONE - XI)*(ONE - ETA)
          N_VEC(2) = 0.25D0*(ONE + XI)*(ONE - ETA)
          N_VEC(3) = 0.25D0*(ONE + XI)*(ONE + ETA)
          N_VEC(4) = 0.25D0*(ONE - XI)*(ONE + ETA)
          D_N(1,1) = -0.25D0*(ONE - ETA)
          D_N(1,2) =  0.25D0*(ONE - ETA)
          D_N(1,3) =  0.25D0*(ONE + ETA)
          D_N(1,4) = -0.25D0*(ONE + ETA)
          D_N(2,1) = -0.25D0*(ONE - XI)
          D_N(2,2) = -0.25D0*(ONE + XI)
          D_N(2,3) =  0.25D0*(ONE + XI)
          D_N(2,4) =  0.25D0*(ONE - XI)

          DO I=1, 2
            DO J=1, 2
              JAC(I,J) = ZERO
              DO K=1, 4
                JAC(I,J) = JAC(I,J) + D_N(I,K)*COORDS(J,K)
              ENDDO
            ENDDO
          ENDDO
          DETJ = JAC(1,1)*JAC(2,2) - JAC(1,2)*JAC(2,1)
          IF (DETJ .LE. ZERO) CALL XIT
          CJAC = DETJ * WT
          INVJ(1,1) =  JAC(2,2) / DETJ
          INVJ(1,2) = -JAC(1,2) / DETJ
          INVJ(2,1) = -JAC(2,1) / DETJ
          INVJ(2,2) =  JAC(1,1) / DETJ

          DO I=1, 4
            B_PHASE(1,I) = INVJ(1,1)*D_N(1,I) + INVJ(1,2)*D_N(2,I)
            B_PHASE(2,I) = INVJ(2,1)*D_N(1,I) + INVJ(2,2)*D_N(2,I)
          ENDDO
          HIST = SV_H_TRIAL(PHYSIDX, KPT)

          DO I=1, 4
            DO J=1, 4
              BDB = B_PHASE(1,I)*B_PHASE(1,J) +
     1              B_PHASE(2,I)*B_PHASE(2,J)
              AMATRX(I,J) = AMATRX(I,J) + CJAC * (
     1          (E_GC*E_L0)*BDB +
     2          (E_GC/E_L0 + TWO*HIST)*N_VEC(I)*N_VEC(J))
            ENDDO
            RHS(I,1) = RHS(I,1) + CJAC * TWO * HIST * N_VEC(I)
          ENDDO

          D_PT = N_VEC(1)*U(1) + N_VEC(2)*U(2) +
     1           N_VEC(3)*U(3) + N_VEC(4)*U(4)
          GRAD_D(1) = B_PHASE(1,1)*U(1) + B_PHASE(1,2)*U(2) +
     1                B_PHASE(1,3)*U(3) + B_PHASE(1,4)*U(4)
          GRAD_D(2) = B_PHASE(2,1)*U(1) + B_PHASE(2,2)*U(2) +
     1                B_PHASE(2,3)*U(3) + B_PHASE(2,4)*U(4)
          GRAD_D_SQ = GRAD_D(1)**2 + GRAD_D(2)**2
          PSI_F_PT  = E_GC * (HALF*(D_PT**2)/E_L0 + HALF*E_L0*GRAD_D_SQ)
          E_FRAC_ELEM = E_FRAC_ELEM + CJAC * PSI_F_PT
          VOL_ELEM    = VOL_ELEM + CJAC
          SVARS(KPT)   = D_PT
          SVARS(4+KPT) = HIST
        ENDDO

        DO I=1, 4
          DO J=1, 4
            RHS(I,1) = RHS(I,1) - AMATRX(I,J)*U(J)
          ENDDO
        ENDDO

        ENERGY(7) = E_FRAC_ELEM
        SV_E_FRAC(PHYSIDX) = E_FRAC_ELEM
        IF (VOL_ELEM .GT. ZERO) THEN
          SV_PSI_F(PHYSIDX) = E_FRAC_ELEM / VOL_ELEM
        ELSE
          SV_PSI_F(PHYSIDX) = ZERO
        ENDIF
        SVARS(9)  = SV_H_TRIAL(PHYSIDX, 1)
        SVARS(10) = SV_H_TRIAL(PHYSIDX, 2)
        SVARS(11) = SV_H_TRIAL(PHYSIDX, 3)
        SVARS(12) = SV_H_TRIAL(PHYSIDX, 4)
        SVARS(13) = D_AVG
        SVARS(14) = D_AVG
        SVARS(15) = (ONE - D_AVG)**2 + E_K
        SVARS(16) = SV_H_TRIAL(PHYSIDX, 1)
        IF (NSVARS .GE. 17) SVARS(17) = E_FRAC_ELEM
        IF (NSVARS .GE. 18) SVARS(18) = SV_PSI_F(PHYSIDX)

      ELSE IF (JTYPE .EQ. 2) THEN
        XG4(1) = -0.577350269189626D0
        YG4(1) = -0.577350269189626D0
        W4(1)  =  1.0D0
        XG4(2) =  0.577350269189626D0
        YG4(2) = -0.577350269189626D0
        W4(2)  =  1.0D0
        XG4(3) =  0.577350269189626D0
        YG4(3) =  0.577350269189626D0
        W4(3)  =  1.0D0
        XG4(4) = -0.577350269189626D0
        YG4(4) =  0.577350269189626D0
        W4(4)  =  1.0D0

        D_VAL = SV_PHASE_TRIAL(PHYSIDX)
        DEG   = (ONE - D_VAL)**2 + E_K
        C11_0 = E_MOD*(ONE - E_NU)/((ONE + E_NU)*(ONE - TWO*E_NU))
        C12_0 = E_MOD*E_NU/((ONE + E_NU)*(ONE - TWO*E_NU))
        C22_0 = C11_0
        C33_0 = E_MOD/(TWO*(ONE + E_NU))
        D_ELAS(1,1) = C11_0 * DEG
        D_ELAS(1,2) = C12_0 * DEG
        D_ELAS(1,3) = ZERO
        D_ELAS(2,1) = C12_0 * DEG
        D_ELAS(2,2) = C22_0 * DEG
        D_ELAS(2,3) = ZERO
        D_ELAS(3,1) = ZERO
        D_ELAS(3,2) = ZERO
        D_ELAS(3,3) = C33_0 * DEG

        DO I=1, 8
          F_INT(I) = ZERO
        ENDDO
        E_ELAS_ELEM = ZERO
        VOL_ELEM    = ZERO

        DO KPT=1, 4
          XI  = XG4(KPT)
          ETA = YG4(KPT)
          WT  = W4(KPT)
          D_N(1,1) = -0.25D0*(ONE - ETA)
          D_N(1,2) =  0.25D0*(ONE - ETA)
          D_N(1,3) =  0.25D0*(ONE + ETA)
          D_N(1,4) = -0.25D0*(ONE + ETA)
          D_N(2,1) = -0.25D0*(ONE - XI)
          D_N(2,2) = -0.25D0*(ONE + XI)
          D_N(2,3) =  0.25D0*(ONE + XI)
          D_N(2,4) =  0.25D0*(ONE - XI)

          DO I=1, 2
            DO J=1, 2
              JAC(I,J) = ZERO
              DO K=1, 4
                JAC(I,J) = JAC(I,J) + D_N(I,K)*COORDS(J,K)
              ENDDO
            ENDDO
          ENDDO
          DETJ = JAC(1,1)*JAC(2,2) - JAC(1,2)*JAC(2,1)
          IF (DETJ .LE. ZERO) CALL XIT
          CJAC = DETJ * WT
          INVJ(1,1) =  JAC(2,2) / DETJ
          INVJ(1,2) = -JAC(1,2) / DETJ
          INVJ(2,1) = -JAC(2,1) / DETJ
          INVJ(2,2) =  JAC(1,1) / DETJ

          DO I=1, 4
            B(1, 2*I-1) = INVJ(1,1)*D_N(1,I) + INVJ(1,2)*D_N(2,I)
            B(1, 2*I)   = ZERO
            B(2, 2*I-1) = ZERO
            B(2, 2*I)   = INVJ(2,1)*D_N(1,I) + INVJ(2,2)*D_N(2,I)
            B(3, 2*I-1) = INVJ(2,1)*D_N(1,I) + INVJ(2,2)*D_N(2,I)
            B(3, 2*I)   = INVJ(1,1)*D_N(1,I) + INVJ(1,2)*D_N(2,I)
          ENDDO

          DO I=1, 3
            STRAIN(I) = ZERO
            DO J=1, 8
              STRAIN(I) = STRAIN(I) + B(I,J)*U(J)
            ENDDO
          ENDDO
          DO I=1, 3
            STRESS(I) = ZERO
            DO J=1, 3
              STRESS(I) = STRESS(I) + D_ELAS(I,J)*STRAIN(J)
            ENDDO
          ENDDO
          DO I=1, 8
            DO K=1, 3
              F_INT(I) = F_INT(I) + CJAC * B(K,I)*STRESS(K)
            ENDDO
            DO J=1, 8
              DO K=1, 3
                DO L=1, 3
                  AMATRX(I,J) = AMATRX(I,J) +
     1              CJAC * B(K,I)*D_ELAS(K,L)*B(L,J)
                ENDDO
              ENDDO
            ENDDO
          ENDDO

          E11 = STRAIN(1)
          E22 = STRAIN(2)
          E12 = HALF * STRAIN(3)
          TR_E = E11 + E22
          IF (TR_E .GT. ZERO) THEN
            E_POS = TR_E
          ELSE
            E_POS = ZERO
          ENDIF
          POS_M = HALF*C12_0*(E_POS**2) +
     1            C33_0*(E11**2 + E22**2 + TWO*(E12**2))
          HIST = SV_H_TRIAL(PHYSIDX, KPT)
          IF (POS_M .GT. HIST) THEN
            HIST = POS_M
            SV_H_TRIAL(PHYSIDX, KPT) = POS_M
          ENDIF
          PSI_E_PT = HALF * (STRESS(1)*STRAIN(1) +
     1                       STRESS(2)*STRAIN(2) +
     2                       STRESS(3)*STRAIN(3))
          E_ELAS_ELEM = E_ELAS_ELEM + CJAC * PSI_E_PT
          VOL_ELEM    = VOL_ELEM + CJAC
          SVARS(KPT)   = STRAIN(1)
          SVARS(4+KPT) = STRESS(1)
        ENDDO

        DO I=1, 8
          RHS(I,1) = -F_INT(I)
        ENDDO
        ENERGY(2) = E_ELAS_ELEM
        SV_E_ELAS(PHYSIDX) = E_ELAS_ELEM
        IF (VOL_ELEM .GT. ZERO) THEN
          SV_PSI_E(PHYSIDX) = E_ELAS_ELEM / VOL_ELEM
        ELSE
          SV_PSI_E(PHYSIDX) = ZERO
        ENDIF
        SVARS(9)  = D_VAL
        SVARS(10) = DEG
        SVARS(11) = SVARS(1)
        SVARS(12) = SVARS(5)
        SVARS(13) = SV_H_TRIAL(PHYSIDX, 1)
        SVARS(14) = D_VAL
        SVARS(15) = DEG
        SVARS(16) = SV_H_TRIAL(PHYSIDX, 1)
        IF (NSVARS .GE. 17) SVARS(17) = E_ELAS_ELEM
        IF (NSVARS .GE. 18) SVARS(18) = SV_PSI_E(PHYSIDX)

      ELSE IF (JTYPE .EQ. 3) THEN
        XG3(1) = 0.333333333333333D0
        YG3(1) = 0.333333333333333D0
        W3(1)  = 0.5D0
        D_AVG = (U(1) + U(2) + U(3)) / THREE
        SV_PHASE_TRIAL(PHYSIDX) = D_AVG
        KPT = 1
        XI  = XG3(KPT)
        ETA = YG3(KPT)
        WT  = W3(KPT)
        N_TRI(1) = XI
        N_TRI(2) = ETA
        N_TRI(3) = ONE - XI - ETA
        D_NTRI(1,1) =  ONE
        D_NTRI(1,2) =  ZERO
        D_NTRI(1,3) = -ONE
        D_NTRI(2,1) =  ZERO
        D_NTRI(2,2) =  ONE
        D_NTRI(2,3) = -ONE
        DO I=1, 2
          DO J=1, 2
            JAC(I,J) = ZERO
            DO K=1, 3
              JAC(I,J) = JAC(I,J) + D_NTRI(I,K)*COORDS(J,K)
            ENDDO
          ENDDO
        ENDDO
        DETJ = JAC(1,1)*JAC(2,2) - JAC(1,2)*JAC(2,1)
        IF (DETJ .LE. ZERO) CALL XIT
        CJAC = DETJ * WT
        INVJ(1,1) =  JAC(2,2) / DETJ
        INVJ(1,2) = -JAC(1,2) / DETJ
        INVJ(2,1) = -JAC(2,1) / DETJ
        INVJ(2,2) =  JAC(1,1) / DETJ
        DO I=1, 3
          B_PHTRI(1,I) = INVJ(1,1)*D_NTRI(1,I) + INVJ(1,2)*D_NTRI(2,I)
          B_PHTRI(2,I) = INVJ(2,1)*D_NTRI(1,I) + INVJ(2,2)*D_NTRI(2,I)
        ENDDO
        HIST = SV_H_TRIAL(PHYSIDX, 1)
        DO I=1, 3
          DO J=1, 3
            BDB = B_PHTRI(1,I)*B_PHTRI(1,J) +
     1            B_PHTRI(2,I)*B_PHTRI(2,J)
            AMATRX(I,J) = AMATRX(I,J) + CJAC * (
     1        (E_GC*E_L0)*BDB +
     2        (E_GC/E_L0 + TWO*HIST)*N_TRI(I)*N_TRI(J))
          ENDDO
          RHS(I,1) = RHS(I,1) + CJAC * TWO * HIST * N_TRI(I)
        ENDDO
        DO I=1, 3
          DO J=1, 3
            RHS(I,1) = RHS(I,1) - AMATRX(I,J)*U(J)
          ENDDO
        ENDDO
        D_PT = N_TRI(1)*U(1) + N_TRI(2)*U(2) + N_TRI(3)*U(3)
        GRAD_D(1) = B_PHTRI(1,1)*U(1) + B_PHTRI(1,2)*U(2) +
     1              B_PHTRI(1,3)*U(3)
        GRAD_D(2) = B_PHTRI(2,1)*U(1) + B_PHTRI(2,2)*U(2) +
     1              B_PHTRI(2,3)*U(3)
        GRAD_D_SQ = GRAD_D(1)**2 + GRAD_D(2)**2
        PSI_F_PT  = E_GC * (HALF*(D_PT**2)/E_L0 + HALF*E_L0*GRAD_D_SQ)
        E_FRAC_ELEM = CJAC * PSI_F_PT
        ENERGY(7) = E_FRAC_ELEM
        SV_E_FRAC(PHYSIDX) = E_FRAC_ELEM
        SV_PSI_F(PHYSIDX)  = PSI_F_PT
        SVARS(1)  = D_PT
        SVARS(2)  = D_PT
        SVARS(3)  = D_PT
        SVARS(5)  = SV_H_TRIAL(PHYSIDX, 1)
        SVARS(7)  = SV_H_TRIAL(PHYSIDX, 1)
        SVARS(8)  = SV_H_TRIAL(PHYSIDX, 2)
        SVARS(9)  = SV_H_TRIAL(PHYSIDX, 3)
        SVARS(13) = D_AVG
        SVARS(14) = D_AVG
        SVARS(15) = (ONE - D_AVG)**2 + E_K
        SVARS(16) = SV_H_TRIAL(PHYSIDX, 1)
        IF (NSVARS .GE. 17) SVARS(17) = E_FRAC_ELEM
        IF (NSVARS .GE. 18) SVARS(18) = PSI_F_PT

      ELSE IF (JTYPE .EQ. 4) THEN
        XG3(1) = 0.333333333333333D0
        YG3(1) = 0.333333333333333D0
        W3(1)  = 0.5D0
        D_VAL = SV_PHASE_TRIAL(PHYSIDX)
        DEG   = (ONE - D_VAL)**2 + E_K
        C11_0 = E_MOD*(ONE - E_NU)/((ONE + E_NU)*(ONE - TWO*E_NU))
        C12_0 = E_MOD*E_NU/((ONE + E_NU)*(ONE - TWO*E_NU))
        C22_0 = C11_0
        C33_0 = E_MOD/(TWO*(ONE + E_NU))
        D_ELAS(1,1) = C11_0 * DEG
        D_ELAS(1,2) = C12_0 * DEG
        D_ELAS(1,3) = ZERO
        D_ELAS(2,1) = C12_0 * DEG
        D_ELAS(2,2) = C22_0 * DEG
        D_ELAS(2,3) = ZERO
        D_ELAS(3,1) = ZERO
        D_ELAS(3,2) = ZERO
        D_ELAS(3,3) = C33_0 * DEG
        D_NTRI(1,1) =  ONE
        D_NTRI(1,2) =  ZERO
        D_NTRI(1,3) = -ONE
        D_NTRI(2,1) =  ZERO
        D_NTRI(2,2) =  ONE
        D_NTRI(2,3) = -ONE
        DO I=1, 2
          DO J=1, 2
            JAC(I,J) = ZERO
            DO K=1, 3
              JAC(I,J) = JAC(I,J) + D_NTRI(I,K)*COORDS(J,K)
            ENDDO
          ENDDO
        ENDDO
        DETJ = JAC(1,1)*JAC(2,2) - JAC(1,2)*JAC(2,1)
        IF (DETJ .LE. ZERO) CALL XIT
        CJAC = DETJ * W3(1)
        INVJ(1,1) =  JAC(2,2) / DETJ
        INVJ(1,2) = -JAC(1,2) / DETJ
        INVJ(2,1) = -JAC(2,1) / DETJ
        INVJ(2,2) =  JAC(1,1) / DETJ
        DO I=1, 3
          B_TRI(1, 2*I-1) = INVJ(1,1)*D_NTRI(1,I) +
     1                      INVJ(1,2)*D_NTRI(2,I)
          B_TRI(1, 2*I)   = ZERO
          B_TRI(2, 2*I-1) = ZERO
          B_TRI(2, 2*I)   = INVJ(2,1)*D_NTRI(1,I) +
     1                      INVJ(2,2)*D_NTRI(2,I)
          B_TRI(3, 2*I-1) = INVJ(2,1)*D_NTRI(1,I) +
     1                      INVJ(2,2)*D_NTRI(2,I)
          B_TRI(3, 2*I)   = INVJ(1,1)*D_NTRI(1,I) +
     1                      INVJ(1,2)*D_NTRI(2,I)
        ENDDO
        DO I=1, 3
          STRAIN(I) = ZERO
          DO J=1, 6
            STRAIN(I) = STRAIN(I) + B_TRI(I,J)*U(J)
          ENDDO
        ENDDO
        DO I=1, 3
          STRESS(I) = ZERO
          DO J=1, 3
            STRESS(I) = STRESS(I) + D_ELAS(I,J)*STRAIN(J)
          ENDDO
        ENDDO
        DO I=1, 6
          F_INT(I) = ZERO
          DO K=1, 3
            F_INT(I) = F_INT(I) + CJAC * B_TRI(K,I)*STRESS(K)
          ENDDO
          DO J=1, 6
            DO K=1, 3
              DO L=1, 3
                AMATRX(I,J) = AMATRX(I,J) +
     1            CJAC * B_TRI(K,I)*D_ELAS(K,L)*B_TRI(L,J)
              ENDDO
            ENDDO
          ENDDO
        ENDDO
        E11 = STRAIN(1)
        E22 = STRAIN(2)
        E12 = HALF * STRAIN(3)
        TR_E = E11 + E22
        IF (TR_E .GT. ZERO) THEN
          E_POS = TR_E
        ELSE
          E_POS = ZERO
        ENDIF
        POS_M = HALF*C12_0*(E_POS**2) +
     1          C33_0*(E11**2 + E22**2 + TWO*(E12**2))
        HIST = SV_H_TRIAL(PHYSIDX, 1)
        IF (POS_M .GT. HIST) THEN
          HIST = POS_M
          SV_H_TRIAL(PHYSIDX, 1) = POS_M
        ENDIF
        PSI_E_PT = HALF * (STRESS(1)*STRAIN(1) +
     1                     STRESS(2)*STRAIN(2) +
     2                     STRESS(3)*STRAIN(3))
        E_ELAS_ELEM = CJAC * PSI_E_PT
        DO I=1, 6
          RHS(I,1) = -F_INT(I)
        ENDDO
        ENERGY(2) = E_ELAS_ELEM
        SV_E_ELAS(PHYSIDX) = E_ELAS_ELEM
        SV_PSI_E(PHYSIDX)  = PSI_E_PT
        SVARS(1)  = STRAIN(1)
        SVARS(4)  = STRESS(1)
        SVARS(9)  = D_VAL
        SVARS(10) = DEG
        SVARS(11) = SVARS(1)
        SVARS(12) = SVARS(4)
        SVARS(13) = SV_H_TRIAL(PHYSIDX, 1)
        SVARS(14) = D_VAL
        SVARS(15) = DEG
        SVARS(16) = SV_H_TRIAL(PHYSIDX, 1)
        IF (NSVARS .GE. 17) SVARS(17) = E_ELAS_ELEM
        IF (NSVARS .GE. 18) SVARS(18) = PSI_E_PT

C ======================================================================
C SAME-STATE COMBINED COUPLED ELEMENTS (JTYPE = 11 Q4, JTYPE = 13 T3)
C ======================================================================
      ELSE IF (JTYPE .EQ. 11 .OR. JTYPE .EQ. 13) THEN
        IF (CONSTR_MODE .NE. 2) THEN
          WRITE(7,*) 'ERROR: Combined element requires PROPS(7)=2.0'
          CALL XIT
        ENDIF
        IF (JTYPE .EQ. 11) THEN
          NM_NODE = 4
          NGPT    = 4
          IF (NNODE .NE. 4 .OR. NDOFEL .NE. 12 .OR. NSVARS .LT. 22) THEN
            WRITE(7,*) 'ERROR: JTYPE=11 ABI mismatch:',
     1        NNODE, NDOFEL, NSVARS
            CALL XIT
          ENDIF
        ELSE
          NM_NODE = 3
          NGPT    = 1
          IF (NNODE .NE. 3 .OR. NDOFEL .NE. 9 .OR. NSVARS .LT. 22) THEN
            WRITE(7,*) 'ERROR: JTYPE=13 ABI mismatch:',
     1        NNODE, NDOFEL, NSVARS
            CALL XIT
          ENDIF
        ENDIF

C       One-time initialization of H_committed and topological node slots
        IF (SV_EL_INIT(PHYSIDX) .EQ. 0) THEN
          IF (.NOT. IS_INIT_CALL) THEN
            WRITE(7,*) 'ERROR: Late init on JTYPE=', JTYPE, PHYSIDX
            CALL XIT
          ENDIF
          DO KPT=1, NGPT
            IF (JTYPE .EQ. 11) THEN
              H_BASE = SVARS(8 + KPT)
            ELSE
              H_BASE = SVARS(6 + KPT)
            ENDIF
            IF (.NOT. IS_FINITE_DP(H_BASE) .OR. H_BASE .LT. ZERO) THEN
              WRITE(7,*) 'ERROR: Invalid init H:', PHYSIDX, KPT, H_BASE
              CALL XIT
            ENDIF
            SV_H_COMMITTED(PHYSIDX, KPT) = H_BASE
            SV_H_TRIAL(PHYSIDX, KPT)     = H_BASE
          ENDDO
          SV_ELEM_NNODE(PHYSIDX) = NM_NODE
          DO IA=1, NM_NODE
            SLOT_A = NINT(SVARS(18 + IA))
            IF (SLOT_A .LT. 1 .OR. SLOT_A .GT. N_CAPACITY) THEN
              WRITE(7,*) 'ERROR: Invalid SVARS vertex slot:',
     1          PHYSIDX, IA, SLOT_A
              CALL XIT
            ENDIF
            SV_ELEM_SLOTS(PHYSIDX, IA) = SLOT_A
          ENDDO
          SV_EL_INIT(PHYSIDX) = 1
          N_EL_INIT_CNT       = N_EL_INIT_CNT + 1
          IF (N_PHYS_EXPECTED .EQ. 0) N_PHYS_EXPECTED = N_PHYS
          IF (PHYSIDX .GT. N_EL_ACTIVE) N_EL_ACTIVE = PHYSIDX
          IF (NPROPS .GE. 8 .AND. PROPS(8) .GT. 0.5D0) THEN
            IF (NSVARS .LT. 34) THEN
              WRITE(7,*) 'ERROR: INCR_U JTYPE=11/13 requires NSVARS>=34'
              CALL XIT
            ENDIF
            DO IA=1, 2*NM_NODE
              IF (.NOT. IS_FINITE_DP(SVARS(22 + IA))) THEN
                WRITE(7,*) 'ERROR: Non-finite U_BASE:', PHYSIDX, IA
                CALL XIT
              ENDIF
              SV_U_BASE(PHYSIDX, IA) = SVARS(22 + IA)
            ENDDO
            DO IA=1, NM_NODE
              IF (.NOT. IS_FINITE_DP(SVARS(30 + IA)) .OR.
     1            SVARS(30 + IA) .LT. ZERO .OR.
     2            SVARS(30 + IA) .GT. ONE) THEN
                WRITE(7,*) 'ERROR: Invalid D_BASE:', PHYSIDX, IA
                CALL XIT
              ENDIF
              SV_D_BASE(PHYSIDX, IA) = SVARS(30 + IA)
            ENDDO
          ENDIF
        ENDIF

        INCR_U_MODE = 0
        IF (NPROPS .GE. 8 .AND. PROPS(8) .GT. 0.5D0) INCR_U_MODE = 1
        DO IA=1, NM_NODE
          MAP_U(2*IA - 1) = 3*IA - 2
          MAP_U(2*IA)     = 3*IA - 1
          MAP_D(IA)       = 3*IA
          IF (INCR_U_MODE .EQ. 1) THEN
            U_LOC(2*IA - 1) = SV_U_BASE(PHYSIDX, 2*IA - 1) + U(3*IA - 2)
            U_LOC(2*IA)     = SV_U_BASE(PHYSIDX, 2*IA)     + U(3*IA - 1)
            D_LOC(IA)       = SV_D_BASE(PHYSIDX, IA)       + U(3*IA)
          ELSE
            U_LOC(2*IA - 1) = U(3*IA - 2)
            U_LOC(2*IA)     = U(3*IA - 1)
            D_LOC(IA)       = U(3*IA)
          ENDIF
          IF (.NOT. (IS_FINITE_DP(U_LOC(2*IA - 1)) .AND.
     1        IS_FINITE_DP(U_LOC(2*IA)) .AND.
     2        IS_FINITE_DP(D_LOC(IA)))) THEN
            WRITE(7,*) 'ERROR: Non-finite nodal U in JTYPE=',
     1        JTYPE, ' PHYSIDX=', PHYSIDX
            CALL XIT
          ENDIF
        ENDDO

        D_AVG = ZERO
        DO IA=1, NM_NODE
          D_AVG = D_AVG + D_LOC(IA)
        ENDDO
        D_AVG    = D_AVG / DBLE(NM_NODE)
        DEG      = (ONE - D_AVG)**2 + E_K
        D_DEG_DD = -TWO * (ONE - D_AVG) / DBLE(NM_NODE)

        IF (IS_MUTABLE) SV_PHASE_TRIAL(PHYSIDX) = D_AVG

        C11_0 = E_MOD*(ONE - E_NU)/((ONE + E_NU)*(ONE - TWO*E_NU))
        C12_0 = E_MOD*E_NU/((ONE + E_NU)*(ONE - TWO*E_NU))
        C22_0 = C11_0
        C33_0 = E_MOD/(TWO*(ONE + E_NU))

        DO I=1, 2*NM_NODE
          R_U(I) = ZERO
          DO J=1, 2*NM_NODE
            K_UU(I,J) = ZERO
          ENDDO
          DO IB=1, NM_NODE
            K_UD(I,IB) = ZERO
          ENDDO
        ENDDO
        DO IA=1, NM_NODE
          R_D(IA) = ZERO
          DO J=1, 2*NM_NODE
            K_DU(IA,J) = ZERO
          ENDDO
          DO IB=1, NM_NODE
            K_DD(IA,IB) = ZERO
          ENDDO
        ENDDO

        E_ELAS_ELEM = ZERO
        E_FRAC_ELEM = ZERO
        VOL_ELEM    = ZERO

        IF (JTYPE .EQ. 11) THEN
          XG4(1) = -0.577350269189626D0
          YG4(1) = -0.577350269189626D0
          W4(1)  =  1.0D0
          XG4(2) =  0.577350269189626D0
          YG4(2) = -0.577350269189626D0
          W4(2)  =  1.0D0
          XG4(3) =  0.577350269189626D0
          YG4(3) =  0.577350269189626D0
          W4(3)  =  1.0D0
          XG4(4) = -0.577350269189626D0
          YG4(4) =  0.577350269189626D0
          W4(4)  =  1.0D0
        ELSE
          XG3(1) = 0.333333333333333D0
          YG3(1) = 0.333333333333333D0
          W3(1)  = 0.5D0
        ENDIF

        DO KPT=1, NGPT
          IF (JTYPE .EQ. 11) THEN
            XI  = XG4(KPT)
            ETA = YG4(KPT)
            WT  = W4(KPT)
            N_VEC(1) = 0.25D0*(ONE - XI)*(ONE - ETA)
            N_VEC(2) = 0.25D0*(ONE + XI)*(ONE - ETA)
            N_VEC(3) = 0.25D0*(ONE + XI)*(ONE + ETA)
            N_VEC(4) = 0.25D0*(ONE - XI)*(ONE + ETA)
            D_N(1,1) = -0.25D0*(ONE - ETA)
            D_N(1,2) =  0.25D0*(ONE - ETA)
            D_N(1,3) =  0.25D0*(ONE + ETA)
            D_N(1,4) = -0.25D0*(ONE + ETA)
            D_N(2,1) = -0.25D0*(ONE - XI)
            D_N(2,2) = -0.25D0*(ONE + XI)
            D_N(2,3) =  0.25D0*(ONE + XI)
            D_N(2,4) =  0.25D0*(ONE - XI)
          ELSE
            XI  = XG3(1)
            ETA = YG3(1)
            WT  = W3(1)
            N_VEC(1) = XI
            N_VEC(2) = ETA
            N_VEC(3) = ONE - XI - ETA
            D_N(1,1) =  ONE
            D_N(1,2) =  ZERO
            D_N(1,3) = -ONE
            D_N(2,1) =  ZERO
            D_N(2,2) =  ONE
            D_N(2,3) = -ONE
          ENDIF

          DO I=1, 2
            DO J=1, 2
              JAC(I,J) = ZERO
              DO K=1, NM_NODE
                JAC(I,J) = JAC(I,J) + D_N(I,K)*COORDS(J,K)
              ENDDO
            ENDDO
          ENDDO
          DETJ = JAC(1,1)*JAC(2,2) - JAC(1,2)*JAC(2,1)
          IF (DETJ .LE. ZERO) THEN
            WRITE(7,*) 'ERROR: Non-positive Jacobian JTYPE=',
     1        JTYPE, JELEM, DETJ
            CALL XIT
          ENDIF
          CJAC = DETJ * WT
          INVJ(1,1) =  JAC(2,2) / DETJ
          INVJ(1,2) = -JAC(1,2) / DETJ
          INVJ(2,1) = -JAC(2,1) / DETJ
          INVJ(2,2) =  JAC(1,1) / DETJ

          DO I=1, NM_NODE
            BTX = INVJ(1,1)*D_N(1,I) + INVJ(1,2)*D_N(2,I)
            BTY = INVJ(2,1)*D_N(1,I) + INVJ(2,2)*D_N(2,I)
            B_PHASE(1, I) = BTX
            B_PHASE(2, I) = BTY
            B(1, 2*I-1)   = BTX
            B(1, 2*I)     = ZERO
            B(2, 2*I-1)   = ZERO
            B(2, 2*I)     = BTY
            B(3, 2*I-1)   = BTY
            B(3, 2*I)     = BTX
          ENDDO

          DO I=1, 3
            STRAIN(I) = ZERO
            DO J=1, 2*NM_NODE
              STRAIN(I) = STRAIN(I) + B(I,J)*U_LOC(J)
            ENDDO
          ENDDO

          STRESS_0(1) = C11_0*STRAIN(1) + C12_0*STRAIN(2)
          STRESS_0(2) = C12_0*STRAIN(1) + C22_0*STRAIN(2)
          STRESS_0(3) = C33_0*STRAIN(3)
          DO I=1, 3
            STRESS(I) = DEG * STRESS_0(I)
          ENDDO

          DO I=1, 2*NM_NODE
            F0_GP(I) = CJAC * (B(1,I)*STRESS_0(1) + B(2,I)*STRESS_0(2) +
     1                         B(3,I)*STRESS_0(3))
            R_U(I)   = R_U(I) + DEG * F0_GP(I)
            DO IB=1, NM_NODE
              K_UD(I, IB) = K_UD(I, IB) + D_DEG_DD * F0_GP(I)
            ENDDO
            DO J=1, 2*NM_NODE
              K_UU(I,J) = K_UU(I,J) + CJAC * DEG * (
     1          B(1,I)*(C11_0*B(1,J) + C12_0*B(2,J)) +
     2          B(2,I)*(C12_0*B(1,J) + C22_0*B(2,J)) +
     3          B(3,I)*(C33_0*B(3,J)))
            ENDDO
          ENDDO

          E11  = STRAIN(1)
          E22  = STRAIN(2)
          E12  = HALF * STRAIN(3)
          TR_E = E11 + E22
          IF (TR_E .GT. ZERO) THEN
            E_POS = TR_E
          ELSE
            E_POS = ZERO
          ENDIF
          POS_M = HALF*C12_0*(E_POS**2) +
     1            C33_0*(E11**2 + E22**2 + TWO*(E12**2))

          H_BASE = SV_H_COMMITTED(PHYSIDX, KPT)
          IF (POS_M .GT. H_BASE) THEN
            HIST        = POS_M
            IS_HIST_ACT = .TRUE.
          ELSE
            HIST        = H_BASE
            IS_HIST_ACT = .FALSE.
          ENDIF

          IF (IS_MUTABLE) THEN
            SV_H_TRIAL(PHYSIDX, KPT) = HIST
            IF (HIST .GT. MAX_HT_ATTEMPT) MAX_HT_ATTEMPT = HIST
          ENDIF

          D_PT      = ZERO
          GRAD_D(1) = ZERO
          GRAD_D(2) = ZERO
          DO IA=1, NM_NODE
            D_PT      = D_PT + N_VEC(IA)*D_LOC(IA)
            GRAD_D(1) = GRAD_D(1) + B_PHASE(1,IA)*D_LOC(IA)
            GRAD_D(2) = GRAD_D(2) + B_PHASE(2,IA)*D_LOC(IA)
          ENDDO
          GRAD_D_SQ = GRAD_D(1)**2 + GRAD_D(2)**2

          DO IA=1, NM_NODE
            R_D(IA) = R_D(IA) + CJAC * (
     1        (E_GC*E_L0)*(B_PHASE(1,IA)*GRAD_D(1) +
     2                     B_PHASE(2,IA)*GRAD_D(2)) +
     3        (E_GC/E_L0)*D_PT*N_VEC(IA) +
     4        TWO*HIST*(D_PT - ONE)*N_VEC(IA))
            DO IB=1, NM_NODE
              BDB = B_PHASE(1,IA)*B_PHASE(1,IB) +
     1              B_PHASE(2,IA)*B_PHASE(2,IB)
              K_DD(IA,IB) = K_DD(IA,IB) + CJAC * (
     1          (E_GC*E_L0)*BDB +
     2          (E_GC/E_L0 + TWO*HIST)*N_VEC(IA)*N_VEC(IB))
            ENDDO
          ENDDO

          IF (IS_HIST_ACT) THEN
            S_POS(1) = C12_0*E_POS + TWO*C33_0*E11
            S_POS(2) = C12_0*E_POS + TWO*C33_0*E22
            S_POS(3) = C33_0*STRAIN(3)
            DO J=1, 2*NM_NODE
              DPOS_DU(J) = B(1,J)*S_POS(1) + B(2,J)*S_POS(2) +
     1                     B(3,J)*S_POS(3)
            ENDDO
            DO IA=1, NM_NODE
              DO J=1, 2*NM_NODE
                K_DU(IA, J) = K_DU(IA, J) +
     1            CJAC * TWO * (D_PT - ONE) * N_VEC(IA) * DPOS_DU(J)
              ENDDO
            ENDDO
          ENDIF

          PSI_E_PT    = HALF * (STRESS(1)*STRAIN(1) +
     1                          STRESS(2)*STRAIN(2) +
     2                          STRESS(3)*STRAIN(3))
          PSI_F_PT    = E_GC * (HALF*(D_PT**2)/E_L0 +
     1                          HALF*E_L0*GRAD_D_SQ)
          E_ELAS_ELEM = E_ELAS_ELEM + CJAC * PSI_E_PT
          E_FRAC_ELEM = E_FRAC_ELEM + CJAC * PSI_F_PT
          VOL_ELEM    = VOL_ELEM + CJAC

          IF (IS_MUTABLE) THEN
            SVARS(KPT)     = D_PT
            SVARS(4 + KPT) = HIST
          ENDIF
        ENDDO

        DO I=1, 2*NM_NODE
          RHS(MAP_U(I), 1) = -R_U(I)
          DO J=1, 2*NM_NODE
            AMATRX(MAP_U(I), MAP_U(J)) = K_UU(I,J)
          ENDDO
          DO IB=1, NM_NODE
            AMATRX(MAP_U(I), MAP_D(IB)) = K_UD(I,IB)
          ENDDO
        ENDDO
        DO IA=1, NM_NODE
          RHS(MAP_D(IA), 1) = -R_D(IA)
          DO J=1, 2*NM_NODE
            AMATRX(MAP_D(IA), MAP_U(J)) = K_DU(IA,J)
          ENDDO
          DO IB=1, NM_NODE
            AMATRX(MAP_D(IA), MAP_D(IB)) = K_DD(IA,IB)
          ENDDO
          IF (IS_MUTABLE) THEN
            SLOT_A = SV_ELEM_SLOTS(PHYSIDX, IA)
            SWEEP_R_D(SLOT_A) = SWEEP_R_D(SLOT_A) + R_D(IA)
          ENDIF
        ENDDO

        ENERGY(2) = E_ELAS_ELEM
        ENERGY(7) = E_FRAC_ELEM
        IF (IS_MUTABLE) THEN
          SV_E_ELAS(PHYSIDX) = E_ELAS_ELEM
          SV_E_FRAC(PHYSIDX) = E_FRAC_ELEM
          IF (VOL_ELEM .GT. ZERO) THEN
            SV_PSI_E(PHYSIDX) = E_ELAS_ELEM / VOL_ELEM
            SV_PSI_F(PHYSIDX) = E_FRAC_ELEM / VOL_ELEM
          ELSE
            SV_PSI_E(PHYSIDX) = ZERO
            SV_PSI_F(PHYSIDX) = ZERO
          ENDIF
          SVARS(13) = D_AVG
          SVARS(14) = D_AVG
          SVARS(15) = DEG
          SVARS(16) = SV_H_TRIAL(PHYSIDX, 1)
          SVARS(17) = E_FRAC_ELEM
          SVARS(18) = E_ELAS_ELEM
        ENDIF

C ======================================================================
C JTYPE = 5: Single-Node Complementarity Constraint Element (DOFs 3, 4)
C ======================================================================
      ELSE IF (JTYPE .EQ. 5) THEN
        IF (CONSTR_MODE .NE. 2) THEN
          WRITE(7,*) 'ERROR: JTYPE=5 requires CONSTR_MODE=2'
          CALL XIT
        ENDIF
        IF (NNODE .NE. 1 .OR. NDOFEL .NE. 2 .OR. NSVARS .LT. 10) THEN
          WRITE(7,*) 'ERROR: JTYPE=5 ABI mismatch:',
     1      NNODE, NDOFEL, NSVARS
          CALL XIT
        ENDIF
        PEN_C = PROPS(9)
        IF (.NOT. IS_FINITE_DP(PEN_C) .OR. PEN_C .LE. ZERO) THEN
          WRITE(7,*) 'ERROR: Invalid JTYPE=5 PEN_C:', PEN_C
          CALL XIT
        ENDIF
        IF (NPROPS .GE. 10) THEN
          IF (PROPS(10) .GT. ZERO .AND. IS_FINITE_DP(PROPS(10))) THEN
            COMMIT_STAT_TOL = PROPS(10)
          ENDIF
        ENDIF
        IF (NPROPS .GE. 11) THEN
          IF (PROPS(11) .GT. ZERO .AND. IS_FINITE_DP(PROPS(11))) THEN
            COMMIT_FEAS_TOL = PROPS(11)
          ENDIF
        ENDIF
        IF (NPROPS .GE. 12) THEN
          IF (PROPS(12) .GT. 0.5D0 .AND. IS_FINITE_DP(PROPS(12))) THEN
            N_U5_EXPECTED = NINT(PROPS(12))
          ENDIF
        ENDIF
        IF (NPROPS .GE. 13) THEN
          IF (PROPS(13) .GT. 0.5D0 .AND. IS_FINITE_DP(PROPS(13))) THEN
            SNAPSHOT_FLAG = 1
          ENDIF
        ENDIF

        IF (SV_U5_INIT(PHYSIDX) .EQ. 0) THEN
          IF (.NOT. IS_INIT_CALL) THEN
            WRITE(7,*) 'ERROR: Late U5 initialization:', PHYSIDX,
     1        KSTEP, KINC
            CALL XIT
          ENDIF
          LB_0  = SVARS(1)
          UB_0  = SVARS(2)
          LAM_0 = SVARS(3)
          IF (.NOT. (IS_FINITE_DP(LB_0) .AND. IS_FINITE_DP(UB_0)
     1        .AND. IS_FINITE_DP(LAM_0))) THEN
            WRITE(7,*) 'ERROR: Non-finite U5 IC:', PHYSIDX
            CALL XIT
          ENDIF
          IF (LB_0 .LT. ZERO .OR. UB_0 .GT. ONE .OR.
     1        LB_0 .GT. UB_0) THEN
            WRITE(7,*) 'ERROR: Infeasible U5 IC bounds:', PHYSIDX,
     1        LB_0, UB_0
            CALL XIT
          ENDIF
          IF (ABS(COORDS(1,1) - SVARS(5)) .GT. 1.D-6 .OR.
     1        ABS(COORDS(2,1) - SVARS(6)) .GT. 1.D-6) THEN
            WRITE(7,*) 'ERROR: U5 coord mismatch JELEM:', JELEM
            CALL XIT
          ENDIF
          SV_NODE_LB_COMMITTED(PHYSIDX)  = LB_0
          SV_NODE_UB_COMMITTED(PHYSIDX)  = UB_0
          IF (NPROPS .GE. 14 .AND. PROPS(14) .GT. 0.5D0) THEN
            IF (NSVARS .LT. 34) THEN
              WRITE(7,*) 'ERROR: U5 INCR_U_MODE requires NSVARS>=34:',
     1          NSVARS, PHYSIDX
              CALL XIT
            ENDIF
            D_BASE_0 = SVARS(7)
            IF (.NOT. IS_FINITE_DP(D_BASE_0)) THEN
              WRITE(7,*) 'ERROR: Non-finite U5 D_BASE_0:', PHYSIDX
              CALL XIT
            ENDIF
            IF (D_BASE_0 .LT. ZERO .OR. D_BASE_0 .GT. ONE) THEN
              WRITE(7,*) 'ERROR: Out-of-bounds U5 D_BASE_0:', PHYSIDX,
     1          D_BASE_0
              CALL XIT
            ENDIF
            SV_NODE_D_BASE(PHYSIDX)      = D_BASE_0
            SV_NODE_LAM_BASE(PHYSIDX)    = LAM_0
            SV_NODE_D_COMMITTED(PHYSIDX) = D_BASE_0
            SV_NODE_D_TRIAL(PHYSIDX)     = D_BASE_0
          ELSE
            SV_NODE_D_BASE(PHYSIDX)      = ZERO
            SV_NODE_LAM_BASE(PHYSIDX)    = ZERO
            SV_NODE_D_COMMITTED(PHYSIDX) = ZERO
            SV_NODE_D_TRIAL(PHYSIDX)     = ZERO
          ENDIF
          SV_NODE_LAM_COMMITTED(PHYSIDX) = LAM_0
          SV_NODE_LAM_TRIAL(PHYSIDX)     = LAM_0
          SV_NODE_NID(PHYSIDX)           = SVARS(4)
          SV_NODE_XY(PHYSIDX, 1)         = COORDS(1, 1)
          SV_NODE_XY(PHYSIDX, 2)         = COORDS(2, 1)
          SV_U5_INIT(PHYSIDX)            = 1
          N_U5_INIT_CNT                  = N_U5_INIT_CNT + 1
          IF (PHYSIDX .GT. N_U5_ACTIVE) N_U5_ACTIVE = PHYSIDX
        ELSE
          IF (ABS(COORDS(1,1) - SV_NODE_XY(PHYSIDX, 1)) .GT. 1.D-8 .OR.
     1        ABS(COORDS(2,1) - SV_NODE_XY(PHYSIDX, 2)) .GT. 1.D-8) THEN
            WRITE(7,*) 'ERROR: U5 slot collision JELEM:', JELEM
            CALL XIT
          ENDIF
        ENDIF

        LB_CUR  = SV_NODE_LB_COMMITTED(PHYSIDX)
        UB_CUR  = SV_NODE_UB_COMMITTED(PHYSIDX)
        IF (NPROPS .GE. 14 .AND. PROPS(14) .GT. 0.5D0) THEN
          D_CUR   = SV_NODE_D_BASE(PHYSIDX)   + U(1)
          LAM_CUR = SV_NODE_LAM_BASE(PHYSIDX) + U(2)
        ELSE
          D_CUR   = U(1)
          LAM_CUR = U(2)
        ENDIF
        IF (.NOT. (IS_FINITE_DP(D_CUR) .AND.
     1      IS_FINITE_DP(LAM_CUR))) THEN
          WRITE(7,*) 'ERROR: Non-finite nodal U in U5:', PHYSIDX
          CALL XIT
        ENDIF
        Z_VAL = D_CUR + LAM_CUR / PEN_C

        IF (ABS(UB_CUR - LB_CUR) .LE. 1.D-14) THEN
          BRANCH      = 3
          PHI_VAL     = PEN_C * (LB_CUR - D_CUR)
          AMATRX(2,1) = -PEN_C
          AMATRX(2,2) = ZERO
        ELSE IF (Z_VAL .LT. LB_CUR) THEN
          BRANCH      = 1
          PHI_VAL     = PEN_C * (LB_CUR - D_CUR)
          AMATRX(2,1) = -PEN_C
          AMATRX(2,2) = ZERO
        ELSE IF (Z_VAL .GT. UB_CUR) THEN
          BRANCH      = 2
          PHI_VAL     = PEN_C * (UB_CUR - D_CUR)
          AMATRX(2,1) = -PEN_C
          AMATRX(2,2) = ZERO
        ELSE
          BRANCH      = 0
          PHI_VAL     = LAM_CUR
          AMATRX(2,1) = ZERO
          AMATRX(2,2) = ONE
        ENDIF

        AMATRX(1,1) = ZERO
        AMATRX(1,2) = ONE
        RHS(1, 1)   = -LAM_CUR
        RHS(2, 1)   = -PHI_VAL

        IF (IS_MUTABLE) THEN
          SV_NODE_D_TRIAL(PHYSIDX)   = D_CUR
          SV_NODE_LAM_TRIAL(PHYSIDX) = LAM_CUR
          SV_NODE_PHI_TRIAL(PHYSIDX) = PHI_VAL
          SV_NODE_BRANCH(PHYSIDX)    = BRANCH
          SWEEP_R_D(PHYSIDX)         = SWEEP_R_D(PHYSIDX) + LAM_CUR
          SWEEP_PHI(PHYSIDX)         = PHI_VAL
          SVARS(7)  = LB_CUR
          SVARS(8)  = D_CUR
          SVARS(9)  = LAM_CUR
          SVARS(10) = DBLE(BRANCH)
        ENDIF
      ENDIF

      RETURN
      END

C ======================================================================
C Verified Companion Visualizer UMAT with Common Block State Transfer
C ======================================================================
      SUBROUTINE UMAT(STRESS,STATEV,DDSDDE,SSE,SPD,SCD,
     1 RPL,DDSDDT,DRPLDE,DRPLDT,
     2 STRAN,DSTRAN,TIME,DTIME,TEMP,DTEMP,PREDEF,DPRED,CMNAME,
     3 NDI,NSHR,NTENS,NSTATV,PROPS,NPROPS,COORDS,DROT,PNEWDT,
     4 CELENT,DFGRD0,DFGRD1,NOEL,NPT,LAYER,KSPT,KSTEP,KINC)
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER(N_CAPACITY=150000)
      CHARACTER*80 CMNAME
      DIMENSION STRESS(NTENS),STATEV(NSTATV),DDSDDE(NTENS,NTENS),
     1 STRAN(NTENS),DSTRAN(NTENS),TIME(2),PREDEF(1),DPRED(1),
     2 PROPS(NPROPS),COORDS(3),DROT(3,3),DFGRD0(3,3),DFGRD1(3,3)

      DOUBLE PRECISION SV_PHASE_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_PHASE_TRIAL(N_CAPACITY)
      DOUBLE PRECISION SV_H_COMMITTED(N_CAPACITY,4)
      DOUBLE PRECISION SV_H_TRIAL(N_CAPACITY,4)
      DOUBLE PRECISION SV_E_FRAC(N_CAPACITY)
      DOUBLE PRECISION SV_E_ELAS(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_F(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_E(N_CAPACITY)

      COMMON /CB_STATE_TRANS/ SV_PHASE_COMMITTED, SV_PHASE_TRIAL,
     1                        SV_H_COMMITTED, SV_H_TRIAL,
     2                        SV_E_FRAC, SV_E_ELAS,
     3                        SV_PSI_F, SV_PSI_E

      INTEGER I, J, NPHYS_VAL, PHYSIDX, KPT_IDX

      NPHYS_VAL = 71320
      IF (NPROPS .GE. 3) THEN
        IF (PROPS(3) .GT. 0.D0) NPHYS_VAL = INT(PROPS(3))
      ENDIF

      PHYSIDX = NOEL - 2 * NPHYS_VAL
      IF (PHYSIDX .LE. 0) PHYSIDX = NOEL

      DO I=1, NTENS
        STRESS(I) = 0.D0
        DO J=1, NTENS
          DDSDDE(I,J) = 0.D0
        ENDDO
        DDSDDE(I,I) = 1.D-11
      ENDDO

      SSE = 0.D0
      SPD = 0.D0
      SCD = 0.D0

      IF (PHYSIDX .LE. N_CAPACITY .AND. PHYSIDX .GT. 0) THEN
        KPT_IDX = NPT
        IF (KPT_IDX .GT. 4) KPT_IDX = 4
        IF (KPT_IDX .LT. 1) KPT_IDX = 1

        IF (NSTATV .GE. 1)  STATEV(1)  = SV_PHASE_TRIAL(PHYSIDX)
        IF (NSTATV .GE. 2)  STATEV(2)  = SV_H_TRIAL(PHYSIDX, KPT_IDX)
        IF (NSTATV .GE. 14) STATEV(14) = SV_PHASE_TRIAL(PHYSIDX)
        IF (NSTATV .GE. 15) THEN
          STATEV(15) = (1.D0 - SV_PHASE_TRIAL(PHYSIDX))**2 + 1.D-7
        ENDIF
        IF (NSTATV .GE. 16) STATEV(16) = SV_H_TRIAL(PHYSIDX, KPT_IDX)
        IF (NSTATV .GE. 17) STATEV(17) = SV_E_FRAC(PHYSIDX)
        IF (NSTATV .GE. 18) STATEV(18) = SV_E_ELAS(PHYSIDX)
        IF (NSTATV .GE. 19) STATEV(19) = SV_PSI_F(PHYSIDX)
        IF (NSTATV .GE. 20) STATEV(20) = SV_PSI_E(PHYSIDX)
      ENDIF

      RETURN
      END


C ======================================================================
C V303-ROLLBACK-AUDIT-01: Lossless Full-Array Snapshot Emitter
C ======================================================================
      SUBROUTINE DUMP_V3_SNAPSHOT(EV_TAG,KSTEP,KINC,ATT_CNT,RB_CNT)
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER(N_CAPACITY=150000)
      CHARACTER*(*) EV_TAG
      INTEGER KSTEP, KINC, ATT_CNT, RB_CNT

      DOUBLE PRECISION SV_PHASE_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_PHASE_TRIAL(N_CAPACITY)
      DOUBLE PRECISION SV_H_COMMITTED(N_CAPACITY,4)
      DOUBLE PRECISION SV_H_TRIAL(N_CAPACITY,4)
      DOUBLE PRECISION SV_E_FRAC(N_CAPACITY)
      DOUBLE PRECISION SV_E_ELAS(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_F(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_E(N_CAPACITY)
      COMMON /CB_STATE_TRANS/ SV_PHASE_COMMITTED, SV_PHASE_TRIAL,
     1                        SV_H_COMMITTED, SV_H_TRIAL,
     2                        SV_E_FRAC, SV_E_ELAS,
     3                        SV_PSI_F, SV_PSI_E

      DOUBLE PRECISION SV_NODE_LB_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_UB_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_D_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_D_TRIAL(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_LAM_COMMITTED(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_LAM_TRIAL(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_PHI_TRIAL(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_NID(N_CAPACITY)
      DOUBLE PRECISION SV_NODE_XY(N_CAPACITY,2)
      DOUBLE PRECISION SWEEP_R_D(N_CAPACITY)
      DOUBLE PRECISION SWEEP_PHI(N_CAPACITY)
      DOUBLE PRECISION MAX_HT_ATTEMPT, COMMIT_STAT_TOL, COMMIT_FEAS_TOL
      INTEGER SV_U5_INIT(N_CAPACITY)
      INTEGER SV_EL_INIT(N_CAPACITY)
      INTEGER SV_NODE_BRANCH(N_CAPACITY)
      INTEGER SV_ELEM_SLOTS(N_CAPACITY,4)
      INTEGER SV_ELEM_NNODE(N_CAPACITY)
      INTEGER SV_EL_SWEEP_MARK(N_CAPACITY)
      INTEGER SV_U5_SWEEP_MARK(N_CAPACITY)
      INTEGER N_U5_ACTIVE, N_EL_ACTIVE, CONSTR_FLAG_GLOBAL
      INTEGER ATTEMPT_COUNT_INC, LAST_KSTEP, LAST_KINC
      INTEGER ROLLBACK_EVENTS, SWEEP_EL_CNT, SWEEP_SEQ
      INTEGER N_PHYS_EXPECTED, N_U5_EXPECTED, N_EL_INIT_CNT
      INTEGER N_U5_INIT_CNT, SNAPSHOT_FLAG

      COMMON /CB_U5_V3/ SV_NODE_LB_COMMITTED, SV_NODE_UB_COMMITTED,
     1                  SV_NODE_D_COMMITTED, SV_NODE_D_TRIAL,
     2                  SV_NODE_LAM_COMMITTED, SV_NODE_LAM_TRIAL,
     3                  SV_NODE_PHI_TRIAL, SV_NODE_NID, SV_NODE_XY,
     4                  SWEEP_R_D, SWEEP_PHI,
     5                  MAX_HT_ATTEMPT, COMMIT_STAT_TOL,
     6                  COMMIT_FEAS_TOL,
     7                  SV_U5_INIT, SV_EL_INIT, SV_NODE_BRANCH,
     8                  SV_ELEM_SLOTS, SV_ELEM_NNODE,
     9                  SV_EL_SWEEP_MARK, SV_U5_SWEEP_MARK,
     A                  N_U5_ACTIVE, N_EL_ACTIVE, CONSTR_FLAG_GLOBAL,
     B                  ATTEMPT_COUNT_INC, LAST_KSTEP, LAST_KINC,
     C                  ROLLBACK_EVENTS, SWEEP_EL_CNT, SWEEP_SEQ,
     D                  N_PHYS_EXPECTED, N_U5_EXPECTED, N_EL_INIT_CNT,
     E                  N_U5_INIT_CNT, SNAPSHOT_FLAG

      INTEGER I, KPT, NGPT, L_OUTDIR, N_U5_LIM, N_EL_LIM
      LOGICAL OP_SN
      CHARACTER*512 OUTDIR_STR, SN_PATH

      INQUIRE(UNIT=108, OPENED=OP_SN)
      IF (.NOT. OP_SN) THEN
        CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
        SN_PATH = OUTDIR_STR(1:L_OUTDIR) //
     1            '/uel_rollback_snapshots.csv'
        OPEN(UNIT=108, FILE=TRIM(SN_PATH),
     1       STATUS='UNKNOWN', ACTION='WRITE')
        WRITE(108, '(A)') 'Event,Step,Increment,Attempt,Rollback,' //
     1    'Kind,Idx1,Idx2,Val1,Val2,Val3,Val4,Val5,Val6'
      ENDIF

      N_U5_LIM = N_U5_ACTIVE
      IF (N_U5_EXPECTED .GT. N_U5_LIM) N_U5_LIM = N_U5_EXPECTED
      DO I=1, N_U5_LIM
        IF (SV_U5_INIT(I) .EQ. 1) THEN
          WRITE(108, 110) TRIM(EV_TAG), KSTEP, KINC, ATT_CNT, RB_CNT,
     1      'NODE', I, NINT(SV_NODE_NID(I)),
     2      SV_NODE_D_TRIAL(I), SV_NODE_D_COMMITTED(I),
     3      SV_NODE_LB_COMMITTED(I), SV_NODE_UB_COMMITTED(I),
     4      SV_NODE_LAM_TRIAL(I), SV_NODE_LAM_COMMITTED(I)
        ENDIF
      ENDDO

      N_EL_LIM = N_EL_ACTIVE
      IF (N_PHYS_EXPECTED .GT. N_EL_LIM) N_EL_LIM = N_PHYS_EXPECTED
      DO I=1, N_EL_LIM
        IF (SV_EL_INIT(I) .EQ. 1) THEN
          IF (SV_ELEM_NNODE(I) .EQ. 4) THEN
            NGPT = 4
          ELSE
            NGPT = 1
          ENDIF
          DO KPT=1, NGPT
            WRITE(108, 110) TRIM(EV_TAG), KSTEP, KINC, ATT_CNT, RB_CNT,
     1        'GP', I, KPT,
     2        SV_H_TRIAL(I, KPT), SV_H_COMMITTED(I, KPT),
     3        SV_PHASE_TRIAL(I), SV_PHASE_COMMITTED(I),
     4        0.0D0, 0.0D0
          ENDDO
        ENDIF
      ENDDO
      CALL FLUSH(108)

 110  FORMAT(A,',',I4,',',I6,',',I4,',',I6,',',A,',',I7,',',I7,
     1       6(',',ES24.16E3))
      RETURN
      END
