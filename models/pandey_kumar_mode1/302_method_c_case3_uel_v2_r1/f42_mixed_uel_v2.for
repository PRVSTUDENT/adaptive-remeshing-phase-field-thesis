C ======================================================================
C User Subroutines UEL, UMAT & UEXTERNALDB for Abaqus
C Isolated Package 302: Constrained Transactional Phase-Field Variant
C Revision: f42_mixed_uel_v2.for (302_method_c_case3_uel_v2_r1)
C 5-Element Support:
C   JTYPE = 1: 4-Node Quad Phase Element (Active DOF 3, NDOFEL = 4)
C   JTYPE = 2: 4-Node Quad Mech Element  (Active DOFs 1, 2, NDOFEL = 8)
C   JTYPE = 3: 3-Node Tri Phase Element  (Active DOF 3, NDOFEL = 3)
C   JTYPE = 4: 3-Node Tri Mech Element   (Active DOFs 1, 2, NDOFEL = 6)
C   JTYPE = 5: 1-Node Box Complementarity Constraint (DOFs 3,4, NDOFEL=2)
C
C Mathematical KKT Convention (JTYPE = 5):
C   r_d + lambda = 0,  lambda = lambda_U - lambda_L
C   Phi(d, lambda) = c * (Proj_[LB, UB](d + lambda/c) - d) = 0
C   Equivalent to:
C     LB <= d <= UB, lambda_L >= 0, lambda_U >= 0,
C     lambda_L*(d - LB) = 0, lambda_U*(UB - d) = 0,
C   with nonsingular equal-bound branch (|UB - LB| <= 1e-14):
C     Phi = c * (LB - d), AMATRX(2,1) = -c, AMATRX(2,2) = 0,
C     det([[k_d, 1], [-c, 0]]) = +c > 0.
C
C Preserves frozen 6-property ABI as disabled baseline mode:
C   PROPS(1)=E_L0, PROPS(2)=E_GC, PROPS(3)=E_MOD, PROPS(4)=E_NU,
C   PROPS(5)=E_K, PROPS(6)=N_PHYS
C Optional constrained mode (JTYPE 1..4): PROPS(7) = CONSTR_MODE (1.0)
C Optional U5 constraint ABI (JTYPE 5):
C   PROPS(7)=1.0, PROPS(8)=U5_OFFSET, PROPS(9)=PEN_C (>0)
C ======================================================================
      SUBROUTINE UEXTERNALDB(LOP,LRESTART,TIME,DTIME,KSTEP,KINC)
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER(N_CAPACITY=150000, FEAS_GUARD=1.D-5)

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
      DOUBLE PRECISION MAX_HT_ATTEMPT
      INTEGER SV_U5_INIT(N_CAPACITY)
      INTEGER SV_EL_INIT(N_CAPACITY)
      INTEGER SV_NODE_BRANCH(N_CAPACITY)
      INTEGER N_U5_ACTIVE, N_EL_ACTIVE, CONSTR_FLAG_GLOBAL
      INTEGER ATTEMPT_COUNT_INC, LAST_KSTEP, LAST_KINC
      INTEGER ROLLBACK_EVENTS, TRIAL_H_MODE

      COMMON /CB_U5_CONSTR/ SV_NODE_LB_COMMITTED, SV_NODE_UB_COMMITTED,
     1                      SV_NODE_D_COMMITTED, SV_NODE_D_TRIAL,
     2                      SV_NODE_LAM_COMMITTED, SV_NODE_LAM_TRIAL,
     3                      SV_NODE_PHI_TRIAL, SV_NODE_NID,
     4                      SV_NODE_XY, MAX_HT_ATTEMPT,
     5                      SV_U5_INIT, SV_EL_INIT, SV_NODE_BRANCH,
     6                      N_U5_ACTIVE, N_EL_ACTIVE,
     7                      CONSTR_FLAG_GLOBAL, ATTEMPT_COUNT_INC,
     8                      LAST_KSTEP, LAST_KINC, ROLLBACK_EVENTS,
     9                      TRIAL_H_MODE

      INTEGER LOP, LRESTART, KSTEP, KINC, I, KPT
      INTEGER CNT_AL, CNT_AU, CNT_FREE, CNT_EQ, N_FAIL_GATE
      DOUBLE PRECISION TIME(2), DTIME
      DOUBLE PRECISION TOT_E_ELAS, TOT_E_FRAC, TOT_E_INT
      DOUBLE PRECISION MIN_D, MAX_D, MIN_SL, MIN_SU, MAX_PHI
      DOUBLE PRECISION MIN_LAM, MAX_LAM, MAX_HT, MAX_HC, MIN_DD
      DOUBLE PRECISION D_VAL, LB_VAL, UB_VAL, LAM_VAL, PHI_VAL, DD_VAL
      DOUBLE PRECISION SL_VAL, SU_VAL, MIN_D_TR, MAX_D_TR, MIN_DD_TR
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
          SV_U5_INIT(I)            = 0
          SV_EL_INIT(I)            = 0
          SV_NODE_BRANCH(I)        = 0
          DO KPT=1, 4
            SV_H_COMMITTED(I, KPT) = 0.D0
            SV_H_TRIAL(I, KPT)     = 0.D0
          ENDDO
        ENDDO

        N_U5_ACTIVE        = 0
        N_EL_ACTIVE        = 0
        CONSTR_FLAG_GLOBAL = 0
        ATTEMPT_COUNT_INC  = 0
        LAST_KSTEP         = 0
        LAST_KINC          = 0
        ROLLBACK_EVENTS    = 0
        MAX_HT_ATTEMPT     = 0.D0
        TRIAL_H_MODE       = 0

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
          IF (CONSTR_FLAG_GLOBAL .EQ. 1 .OR. N_U5_ACTIVE .GT. 0) THEN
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
            IF (N_U5_ACTIVE .EQ. 0) THEN
              MIN_D_TR  = 0.D0
              MAX_D_TR  = 0.D0
              MIN_DD_TR = 0.D0
            ENDIF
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
          ENDIF
        ELSE
          LAST_KSTEP        = KSTEP
          LAST_KINC         = KINC
          ATTEMPT_COUNT_INC = 1
        ENDIF

        MAX_HT_ATTEMPT = 0.D0
        DO I=1, N_CAPACITY
          SV_PHASE_TRIAL(I)    = SV_PHASE_COMMITTED(I)
          SV_NODE_D_TRIAL(I)   = SV_NODE_D_COMMITTED(I)
          SV_NODE_LAM_TRIAL(I) = SV_NODE_LAM_COMMITTED(I)
          DO KPT=1, 4
            SV_H_TRIAL(I, KPT) = SV_H_COMMITTED(I, KPT)
            IF (SV_H_COMMITTED(I, KPT) .GT. MAX_HT_ATTEMPT) THEN
              MAX_HT_ATTEMPT = SV_H_COMMITTED(I, KPT)
            ENDIF
          ENDDO
        ENDDO

        IF ((CONSTR_FLAG_GLOBAL .EQ. 1 .OR. N_U5_ACTIVE .GT. 0)
     1      .AND. ATTEMPT_COUNT_INC .GT. 1 .AND. KINC .GE. 1) THEN
          MIN_DD_TR = 0.D0
          MIN_D_TR  = 0.D0
          MAX_D_TR  = 0.D0
          IF (N_U5_ACTIVE .GT. 0) THEN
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
          ENDIF
          INQUIRE(UNIT=107, OPENED=OP_RB)
          IF (OP_RB) THEN
            WRITE(107, 30) 'LOP1_RESTORED_FROM_COMMITTED', KSTEP,
     1        KINC, ATTEMPT_COUNT_INC, ROLLBACK_EVENTS,
     2        MIN_D_TR, MAX_D_TR, MAX_HT_ATTEMPT, MIN_DD_TR
            CALL FLUSH(107)
          ENDIF
        ENDIF

      ELSE IF (LOP .EQ. 2) THEN
        IF (N_U5_ACTIVE .GT. 0 .AND. KINC .GE. 1) THEN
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
          MIN_LAM     =  1.D30
          MAX_LAM     = -1.D30
          MIN_DD      =  1.D30

          DO I=1, N_U5_ACTIVE
            IF (SV_U5_INIT(I) .NE. 1) THEN
              WRITE(7,*) 'ERROR: Uninitialized U5 slot at LOP=2:', I
              CALL XIT
            ENDIF
            D_VAL   = SV_NODE_D_TRIAL(I)
            LB_VAL  = SV_NODE_LB_COMMITTED(I)
            UB_VAL  = SV_NODE_UB_COMMITTED(I)
            LAM_VAL = SV_NODE_LAM_TRIAL(I)
            PHI_VAL = SV_NODE_PHI_TRIAL(I)

            IF (.NOT. (D_VAL .EQ. D_VAL .AND. LAM_VAL .EQ. LAM_VAL
     1          .AND. PHI_VAL .EQ. PHI_VAL)) THEN
              N_FAIL_GATE = N_FAIL_GATE + 1
            ELSE
              SL_VAL = D_VAL - LB_VAL
              SU_VAL = UB_VAL - D_VAL
              IF (SL_VAL .LT. -FEAS_GUARD .OR.
     1            SU_VAL .LT. -FEAS_GUARD .OR.
     2            ABS(PHI_VAL) .GT. 1.D-4) THEN
                N_FAIL_GATE = N_FAIL_GATE + 1
              ENDIF
              IF (D_VAL .LT. MIN_D) MIN_D = D_VAL
              IF (D_VAL .GT. MAX_D) MAX_D = D_VAL
              IF (SL_VAL .LT. MIN_SL) MIN_SL = SL_VAL
              IF (SU_VAL .LT. MIN_SU) MIN_SU = SU_VAL
              IF (ABS(PHI_VAL) .GT. MAX_PHI) MAX_PHI = ABS(PHI_VAL)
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
            WRITE(107, 30) 'LOP2_REJECT_ABORT', KSTEP, KINC,
     1        ATTEMPT_COUNT_INC, ROLLBACK_EVENTS, MIN_D, MAX_D,
     2        MAX_HT_ATTEMPT, MIN_SL
            CALL FLUSH(107)
            WRITE(7,*) 'ERROR: U5 commit gate failed at Step/Inc:',
     1        KSTEP, KINC, ' N_FAIL=', N_FAIL_GATE,
     2        ' min_sl=', MIN_SL, ' min_su=', MIN_SU,
     3        ' max_phi=', MAX_PHI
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

        IF (N_U5_ACTIVE .GT. 0 .AND. KINC .GE. 1) THEN
          DO I=1, N_U5_ACTIVE
            D_VAL  = SV_NODE_D_TRIAL(I)
            LB_VAL = SV_NODE_LB_COMMITTED(I)
            UB_VAL = SV_NODE_UB_COMMITTED(I)
            IF (D_VAL .GT. LB_VAL) THEN
              IF (D_VAL .LE. UB_VAL) THEN
                SV_NODE_LB_COMMITTED(I) = D_VAL
              ELSE
                SV_NODE_LB_COMMITTED(I) = UB_VAL
              ENDIF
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
     2        'MinSlackL,MinSlackU,MaxPhiAbs,MinLam,MaxLam,' //
     3        'MaxHistTrial,MaxHistCommitted,MinDeltaDCommitted,' //
     4        'AttemptCount,RollbackCount'
          ENDIF
          WRITE(106, 25) KSTEP, KINC, TIME(2), CNT_AL, CNT_AU,
     1      CNT_FREE, CNT_EQ, MIN_D, MAX_D, MIN_SL, MIN_SU, MAX_PHI,
     2      MIN_LAM, MAX_LAM, MAX_HT, MAX_HC, MIN_DD,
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
     3         I6,',',I6)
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
C User Subroutine UEL: Transactional 5-Element Phase-Field Formulation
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
      DOUBLE PRECISION MAX_HT_ATTEMPT
      INTEGER SV_U5_INIT(N_CAPACITY)
      INTEGER SV_EL_INIT(N_CAPACITY)
      INTEGER SV_NODE_BRANCH(N_CAPACITY)
      INTEGER N_U5_ACTIVE, N_EL_ACTIVE, CONSTR_FLAG_GLOBAL
      INTEGER ATTEMPT_COUNT_INC, LAST_KSTEP, LAST_KINC
      INTEGER ROLLBACK_EVENTS, TRIAL_H_MODE

      COMMON /CB_U5_CONSTR/ SV_NODE_LB_COMMITTED, SV_NODE_UB_COMMITTED,
     1                      SV_NODE_D_COMMITTED, SV_NODE_D_TRIAL,
     2                      SV_NODE_LAM_COMMITTED, SV_NODE_LAM_TRIAL,
     3                      SV_NODE_PHI_TRIAL, SV_NODE_NID,
     4                      SV_NODE_XY, MAX_HT_ATTEMPT,
     5                      SV_U5_INIT, SV_EL_INIT, SV_NODE_BRANCH,
     6                      N_U5_ACTIVE, N_EL_ACTIVE,
     7                      CONSTR_FLAG_GLOBAL, ATTEMPT_COUNT_INC,
     8                      LAST_KSTEP, LAST_KINC, ROLLBACK_EVENTS,
     9                      TRIAL_H_MODE

      DOUBLE PRECISION W4(4), XG4(4), YG4(4)
      DOUBLE PRECISION W3(3), XG3(3), YG3(3)
      DOUBLE PRECISION B(3,8), B_PHASE(2,4), B_TRI(3,6), B_PHTRI(2,3)
      DOUBLE PRECISION D_ELAS(3,3), STRESS(3), STRAIN(3)
      DOUBLE PRECISION N_VEC(4), N_TRI(3), D_N(2,4), D_NTRI(2,3)
      DOUBLE PRECISION BDB

      INTEGER I, J, K, L, KPT, KRHS, PHYSIDX, N_PHYS
      INTEGER CONSTR_MODE, U5_OFFSET, BRANCH
      LOGICAL IS_MUTABLE
      DOUBLE PRECISION XI, ETA, WT, CJAC, DETJ, JAC(2,2), INVJ(2,2)
      DOUBLE PRECISION D_AVG, DEG, HIST, H_BASE
      DOUBLE PRECISION E_MOD, E_NU, E_L0, E_GC, E_K, D_VAL
      DOUBLE PRECISION E11, E22, E12, TR_E, E_POS, POS_M
      DOUBLE PRECISION C11_0, C12_0, C22_0, C33_0
      DOUBLE PRECISION C11_MECH, C12_MECH, C22_MECH, C33_MECH
      DOUBLE PRECISION F_INT(8)
      DOUBLE PRECISION D_PT, GRAD_D(2), GRAD_D_SQ, PSI_F_PT
      DOUBLE PRECISION E_FRAC_ELEM, VOL_ELEM, PSI_E_PT, E_ELAS_ELEM
      DOUBLE PRECISION PEN_C, D_CUR, LAM_CUR, LB_CUR, UB_CUR
      DOUBLE PRECISION Z_VAL, PHI_VAL, LB_0, UB_0, LAM_0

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

      IF (NPROPS .GE. 7 .AND. PROPS(7) .GT. 0.5D0) THEN
        CONSTR_MODE = 1
        CONSTR_FLAG_GLOBAL = 1
      ELSE
        CONSTR_MODE = 0
      ENDIF

      IS_MUTABLE = .TRUE.
      IF (KINC .EQ. 0) IS_MUTABLE = .FALSE.
      IF (LFLAGS(3) .NE. 1 .AND. LFLAGS(3) .NE. 5) THEN
        IS_MUTABLE = .FALSE.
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

      IF (JTYPE .EQ. 1 .OR. JTYPE .EQ. 3) THEN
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
        WRITE(7,*) 'ERROR: Unsupported JTYPE in f42_mixed_uel_v2:',
     1    JTYPE, ' JELEM=', JELEM
        CALL XIT
      ENDIF

      IF (PHYSIDX .LT. 1 .OR. PHYSIDX .GT. N_CAPACITY) THEN
        WRITE(7,*) 'ERROR: PHYSIDX out of bounds:', PHYSIDX,
     1    ' JELEM=', JELEM, ' JTYPE=', JTYPE, ' N_PHYS=', N_PHYS
        CALL XIT
      ENDIF

      IF (JTYPE .EQ. 1 .OR. JTYPE .EQ. 3) THEN
        IF (CONSTR_MODE .EQ. 0) THEN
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
        ELSE
          IF (SV_EL_INIT(PHYSIDX) .EQ. 0) THEN
            IF (KSTEP .NE. 1 .OR. KINC .GT. 1) THEN
              WRITE(7,*) 'ERROR: Late JTYPE 1/3 init:', PHYSIDX,
     1          KSTEP, KINC
              CALL XIT
            ENDIF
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
            SV_EL_INIT(PHYSIDX) = 1
            IF (PHYSIDX .GT. N_EL_ACTIVE) N_EL_ACTIVE = PHYSIDX
          ENDIF
        ENDIF
      ENDIF

C ----------------------------------------------------------------------
C JTYPE = 1: 4-Node Quadrilateral Phase-Field Element (DOF 3)
C ----------------------------------------------------------------------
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
        IF (IS_MUTABLE .OR. CONSTR_MODE .EQ. 0) THEN
          SV_PHASE_TRIAL(PHYSIDX) = D_AVG
        ENDIF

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
          IF (DETJ .LE. ZERO) THEN
            WRITE(7,*) 'ERROR: Non-positive Jacobian in JTYPE 1:',
     1        JELEM, DETJ
            CALL XIT
          ENDIF

          CJAC = DETJ * WT

          INVJ(1,1) =  JAC(2,2) / DETJ
          INVJ(1,2) = -JAC(1,2) / DETJ
          INVJ(2,1) = -JAC(2,1) / DETJ
          INVJ(2,2) =  JAC(1,1) / DETJ

          DO I=1, 4
            B_PHASE(1,I) = INVJ(1,1)*D_N(1,I) + INVJ(1,2)*D_N(2,I)
            B_PHASE(2,I) = INVJ(2,1)*D_N(1,I) + INVJ(2,2)*D_N(2,I)
          ENDDO

          IF (IS_MUTABLE .OR. CONSTR_MODE .EQ. 0) THEN
            HIST = SV_H_TRIAL(PHYSIDX, KPT)
          ELSE
            HIST = SV_H_COMMITTED(PHYSIDX, KPT)
          ENDIF

          DO I=1, 4
            DO J=1, 4
              BDB = B_PHASE(1,I)*B_PHASE(1,J) +
     1              B_PHASE(2,I)*B_PHASE(2,J)
              AMATRX(I,J) = AMATRX(I,J) + CJAC * (
     1          (E_GC*E_L0)*BDB +
     2          (E_GC/E_L0 + TWO*HIST)*N_VEC(I)*N_VEC(J)
     3        )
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
          PSI_F_PT  = E_GC * (HALF * (D_PT**2) / E_L0 +
     1                        HALF * E_L0 * GRAD_D_SQ)
          E_FRAC_ELEM = E_FRAC_ELEM + CJAC * PSI_F_PT
          VOL_ELEM    = VOL_ELEM + CJAC

          IF (IS_MUTABLE .OR. CONSTR_MODE .EQ. 0) THEN
            SVARS(KPT)   = D_PT
            SVARS(4+KPT) = HIST
          ENDIF
        ENDDO

        DO I=1, 4
          DO J=1, 4
            RHS(I,1) = RHS(I,1) - AMATRX(I,J)*U(J)
          ENDDO
        ENDDO

        ENERGY(7) = E_FRAC_ELEM
        IF (IS_MUTABLE .OR. CONSTR_MODE .EQ. 0) THEN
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
        ENDIF

C ----------------------------------------------------------------------
C JTYPE = 2: 4-Node Quadrilateral Mechanical Element (DOFs 1, 2)
C ----------------------------------------------------------------------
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

        IF (IS_MUTABLE .OR. CONSTR_MODE .EQ. 0) THEN
          D_VAL = SV_PHASE_TRIAL(PHYSIDX)
        ELSE
          D_VAL = SV_PHASE_COMMITTED(PHYSIDX)
        ENDIF
        DEG = (ONE - D_VAL)**2 + E_K

        C11_0 = E_MOD*(ONE - E_NU)/((ONE + E_NU)*(ONE - TWO*E_NU))
        C12_0 = E_MOD*E_NU/((ONE + E_NU)*(ONE - TWO*E_NU))
        C22_0 = C11_0
        C33_0 = E_MOD/(TWO*(ONE + E_NU))

        C11_MECH = C11_0 * DEG
        C12_MECH = C12_0 * DEG
        C22_MECH = C22_0 * DEG
        C33_MECH = C33_0 * DEG

        D_ELAS(1,1) = C11_MECH
        D_ELAS(1,2) = C12_MECH
        D_ELAS(1,3) = ZERO
        D_ELAS(2,1) = C12_MECH
        D_ELAS(2,2) = C22_MECH
        D_ELAS(2,3) = ZERO
        D_ELAS(3,1) = ZERO
        D_ELAS(3,2) = ZERO
        D_ELAS(3,3) = C33_MECH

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
          IF (DETJ .LE. ZERO) THEN
            WRITE(7,*) 'ERROR: Non-positive Jacobian in JTYPE 2:',
     1        JELEM, DETJ
            CALL XIT
          ENDIF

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

          IF (CONSTR_MODE .EQ. 0) THEN
            HIST = SV_H_TRIAL(PHYSIDX, KPT)
            IF (POS_M .GT. HIST) THEN
              HIST = POS_M
              SV_H_TRIAL(PHYSIDX, KPT) = POS_M
            ENDIF
          ELSE IF (IS_MUTABLE) THEN
            H_BASE = SV_H_COMMITTED(PHYSIDX, KPT)
            IF (POS_M .GT. H_BASE) THEN
              HIST = POS_M
            ELSE
              HIST = H_BASE
            ENDIF
            SV_H_TRIAL(PHYSIDX, KPT) = HIST
            IF (HIST .GT. MAX_HT_ATTEMPT) MAX_HT_ATTEMPT = HIST
          ENDIF

          PSI_E_PT = HALF * (STRESS(1)*STRAIN(1) +
     1                       STRESS(2)*STRAIN(2) +
     2                       STRESS(3)*STRAIN(3))
          E_ELAS_ELEM = E_ELAS_ELEM + CJAC * PSI_E_PT
          VOL_ELEM    = VOL_ELEM + CJAC

          IF (IS_MUTABLE .OR. CONSTR_MODE .EQ. 0) THEN
            SVARS(KPT)   = STRAIN(1)
            SVARS(4+KPT) = STRESS(1)
          ENDIF
        ENDDO

        DO I=1, 8
          RHS(I,1) = -F_INT(I)
        ENDDO

        ENERGY(2) = E_ELAS_ELEM
        IF (IS_MUTABLE .OR. CONSTR_MODE .EQ. 0) THEN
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
        ENDIF

C ----------------------------------------------------------------------
C JTYPE = 3: 3-Node Triangular Phase-Field Element (DOF 3)
C ----------------------------------------------------------------------
      ELSE IF (JTYPE .EQ. 3) THEN
        XG3(1) = 0.333333333333333D0
        YG3(1) = 0.333333333333333D0
        W3(1)  = 0.5D0

        D_AVG = (U(1) + U(2) + U(3)) / THREE
        IF (IS_MUTABLE .OR. CONSTR_MODE .EQ. 0) THEN
          SV_PHASE_TRIAL(PHYSIDX) = D_AVG
        ENDIF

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
        IF (DETJ .LE. ZERO) THEN
          WRITE(7,*) 'ERROR: Non-positive Jacobian in JTYPE 3:',
     1      JELEM, DETJ
          CALL XIT
        ENDIF

        CJAC = DETJ * WT

        INVJ(1,1) =  JAC(2,2) / DETJ
        INVJ(1,2) = -JAC(1,2) / DETJ
        INVJ(2,1) = -JAC(2,1) / DETJ
        INVJ(2,2) =  JAC(1,1) / DETJ

        DO I=1, 3
          B_PHTRI(1,I) = INVJ(1,1)*D_NTRI(1,I) + INVJ(1,2)*D_NTRI(2,I)
          B_PHTRI(2,I) = INVJ(2,1)*D_NTRI(1,I) + INVJ(2,2)*D_NTRI(2,I)
        ENDDO

        IF (IS_MUTABLE .OR. CONSTR_MODE .EQ. 0) THEN
          HIST = SV_H_TRIAL(PHYSIDX, 1)
        ELSE
          HIST = SV_H_COMMITTED(PHYSIDX, 1)
        ENDIF

        DO I=1, 3
          DO J=1, 3
            BDB = B_PHTRI(1,I)*B_PHTRI(1,J) +
     1            B_PHTRI(2,I)*B_PHTRI(2,J)
            AMATRX(I,J) = AMATRX(I,J) + CJAC * (
     1        (E_GC*E_L0)*BDB +
     2        (E_GC/E_L0 + TWO*HIST)*N_TRI(I)*N_TRI(J)
     3      )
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
        PSI_F_PT  = E_GC * (HALF * (D_PT**2) / E_L0 +
     1                      HALF * E_L0 * GRAD_D_SQ)
        E_FRAC_ELEM = CJAC * PSI_F_PT
        VOL_ELEM    = CJAC

        ENERGY(7) = E_FRAC_ELEM
        IF (IS_MUTABLE .OR. CONSTR_MODE .EQ. 0) THEN
          SV_E_FRAC(PHYSIDX) = E_FRAC_ELEM
          IF (VOL_ELEM .GT. ZERO) THEN
            SV_PSI_F(PHYSIDX) = E_FRAC_ELEM / VOL_ELEM
          ELSE
            SV_PSI_F(PHYSIDX) = ZERO
          ENDIF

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
          IF (NSVARS .GE. 18) SVARS(18) = SV_PSI_F(PHYSIDX)
        ENDIF

C ----------------------------------------------------------------------
C JTYPE = 4: 3-Node Triangular Mechanical Element (DOFs 1, 2)
C ----------------------------------------------------------------------
      ELSE IF (JTYPE .EQ. 4) THEN
        XG3(1) = 0.333333333333333D0
        YG3(1) = 0.333333333333333D0
        W3(1)  = 0.5D0

        IF (IS_MUTABLE .OR. CONSTR_MODE .EQ. 0) THEN
          D_VAL = SV_PHASE_TRIAL(PHYSIDX)
        ELSE
          D_VAL = SV_PHASE_COMMITTED(PHYSIDX)
        ENDIF
        DEG = (ONE - D_VAL)**2 + E_K

        C11_0 = E_MOD*(ONE - E_NU)/((ONE + E_NU)*(ONE - TWO*E_NU))
        C12_0 = E_MOD*E_NU/((ONE + E_NU)*(ONE - TWO*E_NU))
        C22_0 = C11_0
        C33_0 = E_MOD/(TWO*(ONE + E_NU))

        C11_MECH = C11_0 * DEG
        C12_MECH = C12_0 * DEG
        C22_MECH = C22_0 * DEG
        C33_MECH = C33_0 * DEG

        D_ELAS(1,1) = C11_MECH
        D_ELAS(1,2) = C12_MECH
        D_ELAS(1,3) = ZERO
        D_ELAS(2,1) = C12_MECH
        D_ELAS(2,2) = C22_MECH
        D_ELAS(2,3) = ZERO
        D_ELAS(3,1) = ZERO
        D_ELAS(3,2) = ZERO
        D_ELAS(3,3) = C33_MECH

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
        IF (DETJ .LE. ZERO) THEN
          WRITE(7,*) 'ERROR: Non-positive Jacobian in JTYPE 4:',
     1      JELEM, DETJ
          CALL XIT
        ENDIF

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

        IF (CONSTR_MODE .EQ. 0) THEN
          HIST = SV_H_TRIAL(PHYSIDX, 1)
          IF (POS_M .GT. HIST) THEN
            HIST = POS_M
            SV_H_TRIAL(PHYSIDX, 1) = POS_M
          ENDIF
        ELSE IF (IS_MUTABLE) THEN
          H_BASE = SV_H_COMMITTED(PHYSIDX, 1)
          IF (POS_M .GT. H_BASE) THEN
            HIST = POS_M
          ELSE
            HIST = H_BASE
          ENDIF
          SV_H_TRIAL(PHYSIDX, 1) = HIST
          IF (HIST .GT. MAX_HT_ATTEMPT) MAX_HT_ATTEMPT = HIST
        ENDIF

        PSI_E_PT = HALF * (STRESS(1)*STRAIN(1) +
     1                     STRESS(2)*STRAIN(2) +
     2                     STRESS(3)*STRAIN(3))
        E_ELAS_ELEM = CJAC * PSI_E_PT
        VOL_ELEM    = CJAC

        DO I=1, 6
          RHS(I,1) = -F_INT(I)
        ENDDO

        ENERGY(2) = E_ELAS_ELEM
        IF (IS_MUTABLE .OR. CONSTR_MODE .EQ. 0) THEN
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
        ENDIF

C ----------------------------------------------------------------------
C JTYPE = 5: Single-Node Complementarity Constraint Element (DOFs 3, 4)
C ----------------------------------------------------------------------
      ELSE IF (JTYPE .EQ. 5) THEN
        IF (NNODE .NE. 1 .OR. NDOFEL .NE. 2 .OR. NSVARS .LT. 10) THEN
          WRITE(7,*) 'ERROR: JTYPE=5 ABI mismatch NNODE/NDOFEL/NSVARS:',
     1      NNODE, NDOFEL, NSVARS
          CALL XIT
        ENDIF
        PEN_C = PROPS(9)
        IF (PEN_C .LE. ZERO) THEN
          WRITE(7,*) 'ERROR: JTYPE=5 PEN_C <= 0:', PEN_C
          CALL XIT
        ENDIF

        IF (SV_U5_INIT(PHYSIDX) .EQ. 0) THEN
          IF (KSTEP .NE. 1 .OR. KINC .GT. 1) THEN
            WRITE(7,*) 'ERROR: Late U5 initialization:', PHYSIDX,
     1        KSTEP, KINC
            CALL XIT
          ENDIF
          LB_0  = SVARS(1)
          UB_0  = SVARS(2)
          LAM_0 = SVARS(3)
          IF (.NOT. (LB_0 .EQ. LB_0 .AND. UB_0 .EQ. UB_0
     1        .AND. LAM_0 .EQ. LAM_0)) THEN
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
            WRITE(7,*) 'ERROR: U5 coord mismatch at JELEM:', JELEM,
     1        ' COORDS=', COORDS(1,1), COORDS(2,1),
     2        ' SVARS=', SVARS(5), SVARS(6)
            CALL XIT
          ENDIF
          SV_NODE_LB_COMMITTED(PHYSIDX)  = LB_0
          SV_NODE_UB_COMMITTED(PHYSIDX)  = UB_0
          SV_NODE_D_COMMITTED(PHYSIDX)   = ZERO
          SV_NODE_D_TRIAL(PHYSIDX)       = ZERO
          SV_NODE_LAM_COMMITTED(PHYSIDX) = LAM_0
          SV_NODE_LAM_TRIAL(PHYSIDX)     = LAM_0
          SV_NODE_NID(PHYSIDX)           = SVARS(4)
          SV_NODE_XY(PHYSIDX, 1)         = COORDS(1, 1)
          SV_NODE_XY(PHYSIDX, 2)         = COORDS(2, 1)
          SV_U5_INIT(PHYSIDX)            = 1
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
        D_CUR   = U(1)
        LAM_CUR = U(2)
        Z_VAL   = D_CUR + LAM_CUR / PEN_C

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

      IF (NPROPS .GE. 3 .AND. PROPS(3) .GT. 0.D0) THEN
        NPHYS_VAL = INT(PROPS(3))
      ELSE
        NPHYS_VAL = 71320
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
