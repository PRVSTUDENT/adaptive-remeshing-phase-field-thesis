C ======================================================================
C User Subroutines UEL, UMAT & UEXTERNALDB for Abaqus
C Staggered Transactional Phase-Field Fracture Formulation
C Revision: f42_mixed_uel_energy_qualified_v2.for
C 4-Element Support: Quad (JTYPE 1,2) + Triangle (JTYPE 3,4)
C Corrected Undegraded Driving Energy + Transactional State
C Energy Instrumentation: Elastic Strain Energy & Fracture Surface Energy
C
C Elements:
C   JTYPE = 1: 4-Node Quad Phase Element (Active DOF 3, NDOFEL = 4)
C   JTYPE = 2: 4-Node Quad Mech Element  (Active DOFs 1, 2, NDOFEL = 8)
C   JTYPE = 3: 3-Node Tri Phase Element  (Active DOF 3, NDOFEL = 3)
C   JTYPE = 4: 3-Node Tri Mech Element   (Active DOFs 1, 2, NDOFEL = 6)
C
C Property ABI:
C   PROPS(1) = E_L0   (Phase-field length scale, mm)
C   PROPS(2) = E_GC   (Critical fracture energy release rate, kN/mm)
C   PROPS(3) = E_MOD  (Young's modulus, kN/mm^2)
C   PROPS(4) = E_NU   (Poisson's ratio)
C   PROPS(5) = E_K    (Residual stiffness parameter, e.g. 1.0e-7)
C   PROPS(6) = N_PHYS (Number of finite elements / physical elements)
C
C Visualizer UMAT Property ABI:
C   PROPS(1) = E_MOD
C   PROPS(2) = E_NU
C   PROPS(3) = N_PHYS
C
C State Variable Mapping:
C   Phase Elements (JTYPE 1, 3):
C     SVARS(1..4)   = Gauss-point phase-field d
C     SVARS(5..8)   = Gauss-point history field H
C     SVARS(9..12)  = Gauss-point history field H (committed/trial)
C     SVARS(13..14) = Average element phase-field d_avg
C     SVARS(15)     = Degraded stiffness factor g(d) = (1-d)^2 + k
C     SVARS(16)     = Element history field H_pt1
C     SVARS(17)     = Integrated element fracture energy E_frac (kN*mm)
C     SVARS(18)     = Element fracture energy density psi_f (kN/mm^2)
C     ENERGY(7)     = Integrated element fracture energy E_frac (kN*mm)
C
C   Mechanical Elements (JTYPE 2, 4):
C     SVARS(1..4)   = Gauss-point strain epsilon_11
C     SVARS(5..8)   = Gauss-point stress sigma_11
C     SVARS(9..10)  = Phase-field d and degradation factor g(d)
C     SVARS(11..12) = Strain / stress tracking
C     SVARS(13)     = Element history field H_pt1
C     SVARS(14..15) = Phase-field d and degradation factor g(d)
C     SVARS(16)     = Element history field H_pt1
C     SVARS(17)     = Integrated element strain energy E_elas (kN*mm)
C     SVARS(18)     = Element strain energy density psi_e (kN/mm^2)
C     ENERGY(2)     = Integrated element strain energy E_elas (kN*mm) -> ALLSE
C
C   Visualizer UMAT (Companion Elements):
C     STATEV(1)     = Phase-field d
C     STATEV(2)     = History field H
C     STATEV(14)    = Phase-field d
C     STATEV(15)    = Degradation factor g(d)
C     STATEV(16)    = History field H
C     STATEV(17)    = Integrated element fracture energy E_frac (kN*mm)
C     STATEV(18)    = Integrated element strain energy E_elas (kN*mm)
C     STATEV(19)    = Fracture energy density psi_f (kN/mm^2)
C     STATEV(20)    = Strain energy density psi_e (kN/mm^2)
C ======================================================================
C ======================================================================
C A6 EXPERIMENTAL VARIANT -- RC-03 HARDENED RESTART-AWARE UEL
C NOT PRODUCTION.  NOT AUTHORISED FOR ANY SOLVER RUN (0 PBS).
C   file     : f42_mixed_uel_restart_aware_rc03_v3.for
C   base     : frozen production UEL f42_mixed_uel.for
C              sha256 CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4
C                      A8297469A83ACDD6 (read-only, never modified)
C   supersedes: restart_variant/f42_mixed_uel_restart_aware_v1.for
C              sha256 C1364CE13774221C85C4C002BA00B335E35045FD8515F157
C                      EA4E46A8EC03B39D (preserved unchanged as history)
C   operation: A6_C07_ALT_A1_RC03_HARDENING_AND_EXPERIMENTAL_FREEZE_V3
C   review   : HND-C22R-ORCH48-20261215-001
C              ORCH48-A6-03 (RC-03), ORCH48-A6-04, ORCH48-A6-05,
C              ORCH48-A6-06, ORCH48-A6-07
C
C RC-03 HARDENING (lifecycle and provenance only; no constitutive
C change)
C  RC03-A explicit authenticated execution mode. Every process must find
C         the ASCII descriptor cb_exec_mode_v2.txt in GETOUTDIR that
C         declares exactly one of FRESH or RESTART plus the job name,
C         the
C         predecessor job name and the physical element count.  Without
C         it no UEL evaluation is permitted and the job terminates.
C  RC03-B in RESTART mode every constitutively active UEL evaluation is
C         prohibited until restoration has completed successfully.  In
C         restart mode LOP=0 does NOT select the fresh lifecycle; it
C         leaves the lifecycle at stage 10 (awaiting restoration) and
C         only a fully validated LOP=4 restoration reaches stage 2.
C  RC03-C in FRESH mode the first constitutively active UEL evaluation
C         must occur in step 1.  A fresh-declared job whose first
C         evaluated step is step 2 - the unavoidable shape of a
C         *RESTART, READ input - is terminated deterministically.
C  RC03-D missing, invalid, stale, incomplete or incompatible restart
C         state terminates deterministically through one fail-closed
C         mechanism (RL_FAIL + RL_ARMED -> UEL CALL XIT, or XIT
C         directly).
C  RC03-E the snapshot contains ONLY SV_*_COMMITTED (never trial state
C         and never SVARS), is written only after an actually accepted
C         increment of step 1, binds step, increment and both times,
C         records every physical element identity 1..NREC and its
C         element
C         type mask and mesh digest, is re-read and re-validated before
C         publication, and is published by a finalised self-digested
C         ASCII receipt manifest written LAST.
C  RC03-F the restoration directory is resolved explicitly (GETOUTDIR
C  when
C         pred_dir=SAME, otherwise the declared predecessor directory)
C         and
C         the resolved receipt and snapshot paths must equal the paths
C         the
C         receipt itself declares. GETOUTDIR is never assumed to
C         identify
C         the predecessor directory.
C  RC03-G the sequential-unformatted record marker size is measured at
C         run time and bound into the snapshot and into the receipt.
C
C NOT changed: constitutive equations, PROPS semantics, E_GC, E_L0,
C   tolerances, irreversibility logic, SVARS write layout, UMAT
C   companion
C   output contract, element numbering convention and the frozen
C   KSTEP==1 SVARS load path for FRESH analyses.
C   LRESTART is NOT used as a restart indicator (the Abaqus 2024 header
C   defines it as "whether restart file is being written in this
C   increment").
C ======================================================================
      SUBROUTINE UEXTERNALDB(LOP,LRESTART,TIME,DTIME,KSTEP,KINC)
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER(N_CAPACITY=150000)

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

      INTEGER LOP, LRESTART, KSTEP, KINC, I, KPT, N_ACTIVE
      DOUBLE PRECISION TIME(2), DTIME
      DOUBLE PRECISION TOT_E_ELAS, TOT_E_FRAC, TOT_E_INT
      LOGICAL OP_EXISTS
      CHARACTER*512 OUTDIR_STR, CSV_FULL_PATH
      INTEGER L_OUTDIR
C ---- A6 RC-03 lifecycle COMMON ---------------------------------------
      INTEGER RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1        RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      COMMON /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      DOUBLE PRECISION RL_WT1, RL_WT2
      COMMON /CB_RLC_T/ RL_WT1, RL_WT2
C ---- A6 RC-03 execution-mode / snapshot COMMON ----------------------
      INTEGER RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB,
     1        RL_NEVAL, RL_LASTK, RL_SBYTES
      COMMON /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD,
     1        RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
      CHARACTER*64 RL_JOB, RL_PRED
      CHARACTER*512 RL_PREDDIR
      COMMON /CB_RLC_C/ RL_JOB, RL_PRED, RL_PREDDIR

C ======================================================================
C A6 RC-03 LIFECYCLE DISPATCH (replaces the frozen LOP=0/1/2/3 dispatch)
C stage 0  = not initialised
C stage 1  = authenticated FRESH lifecycle
C stage 2  = authenticated RESTORED lifecycle (RESTART mode)
C stage 3  = restoration in progress
C stage 10 = RESTART declared, awaiting a completed restoration
C ======================================================================
      IF (LOP .EQ. 0) THEN
        CALL IZERO_STATE
        RL_STAGE    = 0
        RL_NREC     = 0
        RL_MAXIDX   = 0
        RL_WSTEP    = 0
        RL_WINC     = 0
        RL_WT1      = 0.D0
        RL_WT2      = 0.D0
        RL_SNAPSTEP = 1
        RL_SNAPDONE = 0
        CALL IAUTH_MODE
        IF (RL_MODEOK .NE. 1) THEN
          RL_STAGE = 0
          WRITE(7,*) 'A6-FATAL: RC-03 execution mode not authenticated'
        ELSE IF (RL_MODE .EQ. 1) THEN
C         authenticated FRESH analysis
          IF (IRCPT_PRESENT(0) .EQ. 1) THEN
            RL_FAIL  = 52
            RL_ARMED = 1
            RL_STAGE = 0
            WRITE(7,*) 'A6-FATAL: FRESH declared but a hold receipt ',
     1                 'manifest is present in the working directory'
          ELSE
            RL_STAGE = 1
          ENDIF
        ELSE
C         authenticated RESTART analysis: LOP=0 must NOT select the
C         fresh lifecycle.  Stage 10 prohibits every UEL evaluation.
          RL_STAGE = 10
          WRITE(7,*) 'A6-MODE: RESTART declared; LOP=0 does not ',
     1               'initialise state; awaiting LOP=4 restoration'
        ENDIF
        IF (RL_STAGE .EQ. 1) THEN
C         Frozen CSV convention for a fresh analysis (unchanged).
          CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
          CSV_FULL_PATH = OUTDIR_STR(1:L_OUTDIR) //
     1                    '/uel_energy_balance.csv'
          OPEN(UNIT=105, FILE=TRIM(CSV_FULL_PATH),
     1         STATUS='UNKNOWN', ACTION='WRITE')
          WRITE(105, 10) 'Step,Increment,TotalTime,StepTime,' //
     1                   'E_elastic_kNmm,E_fracture_kNmm,E_total_kNmm'
        ENDIF

      ELSE IF (LOP .EQ. 4) THEN
C     RC03-B: the restart-analysis-begins event.
        IF (RL_FAIL .NE. 0 .OR. RL_ARMED .NE. 0) THEN
          WRITE(7,*) 'A6-FATAL: LOP=4 after a recorded lifecycle ',
     1               'failure, code=', RL_FAIL
        ELSE IF (RL_LOP4 .GE. 1) THEN
          RL_FAIL  = 55
          RL_ARMED = 1
          WRITE(7,*) 'A6-FATAL: duplicate LOP=4 restart-begin event'
        ELSE
          RL_LOP4     = 1
          CALL IZERO_STATE
          RL_STAGE    = 3
          RL_NREC     = 0
          RL_MAXIDX   = 0
          RL_SNAPDONE = 1
          CALL IAUTH_MODE
          IF (RL_MODEOK .NE. 1) THEN
            WRITE(7,*) 'A6-FATAL: RC-03 execution mode not ',
     1                 'authenticated at LOP=4'
          ELSE IF (RL_MODE .NE. 2) THEN
            RL_FAIL  = 53
            RL_ARMED = 1
            WRITE(7,*) 'A6-FATAL: LOP=4 delivered by a FRESH-declared ',
     1                 'job; the declared mode contradicts the event'
          ELSE
            CALL IRESTORE_STATE
            IF (RL_FAIL .EQ. 0 .AND. RL_STAGE .EQ. 2) THEN
C             A separate diagnostics file so that the predecessor and
C             the continuation are never interleaved.
              INQUIRE(UNIT=105, OPENED=OP_EXISTS)
              IF (OP_EXISTS) CLOSE(105)
              CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
              CSV_FULL_PATH = OUTDIR_STR(1:L_OUTDIR) //
     1                        '/uel_energy_balance_restart.csv'
              OPEN(UNIT=105, FILE=TRIM(CSV_FULL_PATH),
     1             STATUS='UNKNOWN', ACTION='WRITE')
              WRITE(105, 10) 'Step,Increment,TotalTime,StepTime,' //
     1                       'E_elastic_kNmm,E_fracture_kNmm,' //
     2                       'E_total_kNmm'
              TOT_E_ELAS = 0.D0
              TOT_E_FRAC = 0.D0
              DO I=1, N_CAPACITY
                TOT_E_ELAS = TOT_E_ELAS + SV_E_ELAS(I)
                TOT_E_FRAC = TOT_E_FRAC + SV_E_FRAC(I)
              ENDDO
              TOT_E_INT = TOT_E_ELAS + TOT_E_FRAC
              WRITE(105, 30) RL_STAGE, RL_NREC, RL_FAIL, RL_WT1, RL_WT2,
     1                       TOT_E_ELAS, TOT_E_FRAC, TOT_E_INT
            ENDIF
          ENDIF
        ENDIF

      ELSE IF (LOP .EQ. 1) THEN
C     Start of increment / retry / cutback.
        IF (RL_MODEOK .NE. 1 .OR. RL_FAIL .NE. 0 .OR.
     1      RL_ARMED .NE. 0) THEN
          IF (RL_FAIL .EQ. 0) RL_FAIL = 71
          RL_ARMED = 1
          WRITE(7,*) 'A6-FATAL: LOP=1 with an unusable lifecycle, ',
     1               'stage=', RL_STAGE, ' mode=', RL_MODE
        ELSE IF (RL_STAGE .EQ. 1 .OR. RL_STAGE .EQ. 2) THEN
          DO I=1, N_CAPACITY
            SV_PHASE_TRIAL(I) = SV_PHASE_COMMITTED(I)
            DO KPT=1, 4
              SV_H_TRIAL(I, KPT) = SV_H_COMMITTED(I, KPT)
            ENDDO
          ENDDO
        ELSE
          RL_FAIL  = 71
          RL_ARMED = 1
          WRITE(7,*) 'A6-FATAL: LOP=1 before a completed lifecycle, ',
     1               'stage=', RL_STAGE
        ENDIF

      ELSE IF (LOP .EQ. 2) THEN
C     End of accepted increment: frozen commit + frozen CSV row.
        IF (RL_FAIL .NE. 0 .OR. RL_ARMED .NE. 0) THEN
          WRITE(7,*) 'A6-FATAL: LOP=2 after a recorded lifecycle ',
     1               'failure, code=', RL_FAIL
        ELSE IF (RL_STAGE .NE. 1 .AND. RL_STAGE .NE. 2) THEN
          RL_FAIL  = 72
          RL_ARMED = 1
          WRITE(7,*) 'A6-FATAL: LOP=2 outside a valid lifecycle, ',
     1               'stage=', RL_STAGE
        ELSE
          DO I=1, N_CAPACITY
            SV_PHASE_COMMITTED(I) = SV_PHASE_TRIAL(I)
            DO KPT=1, 4
              SV_H_COMMITTED(I, KPT) = SV_H_TRIAL(I, KPT)
            ENDDO
          ENDDO
          RL_WSTEP = KSTEP
          RL_WINC  = KINC
          RL_WT1   = TIME(1)
          RL_WT2   = TIME(2)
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
            IF (RL_STAGE .EQ. 2) THEN
              CSV_FULL_PATH = OUTDIR_STR(1:L_OUTDIR) //
     1                        '/uel_energy_balance_restart.csv'
            ELSE
              CSV_FULL_PATH = OUTDIR_STR(1:L_OUTDIR) //
     1                        '/uel_energy_balance.csv'
            ENDIF
            OPEN(UNIT=105, FILE=TRIM(CSV_FULL_PATH),
     1           STATUS='UNKNOWN', POSITION='APPEND', ACTION='WRITE')
          ENDIF
          WRITE(105, 20) KSTEP, KINC, TIME(2), TIME(1),
     1                   TOT_E_ELAS, TOT_E_FRAC, TOT_E_INT
          CALL FLUSH(105)
        ENDIF

      ELSE IF (LOP .EQ. 5) THEN
C     Start of step.
        IF (RL_FAIL .EQ. 0 .AND. RL_ARMED .EQ. 0) THEN
          IF (RL_STAGE .EQ. 1) THEN
            CONTINUE
          ELSE IF (RL_STAGE .EQ. 2) THEN
            IF (RL_NREC .LT. 1) THEN
              RL_FAIL  = 73
              RL_ARMED = 1
            ELSE IF (RL_NPHYSD .GT. 0 .AND.
     1               RL_NREC .NE. RL_NPHYSD) THEN
              RL_FAIL  = 73
              RL_ARMED = 1
            ENDIF
          ELSE
            RL_FAIL  = 74
            RL_ARMED = 1
          ENDIF
        ENDIF

      ELSE IF (LOP .EQ. 6) THEN
C     RC03-E: end of step - publish the accepted terminal hold state.
        IF (RL_STAGE .EQ. 1 .AND. KSTEP .EQ. RL_SNAPSTEP .AND.
     1      RL_FAIL .EQ. 0 .AND. RL_ARMED .EQ. 0) THEN
          CALL IWRITE_SNAPSHOT
        ELSE IF (RL_STAGE .EQ. 2) THEN
          WRITE(7,*) 'A6-SNAPSHOT: refused in a restored lifecycle; ',
     1               'the predecessor snapshot is preserved'
        ELSE
          WRITE(7,*) 'A6-SNAPSHOT: no snapshot at LOP=6, stage=',
     1               RL_STAGE, ' kstep=', KSTEP
        ENDIF

      ELSE IF (LOP .EQ. 3) THEN
C     End of analysis: last-chance snapshot + close diagnostics.
        IF (RL_STAGE .EQ. 1 .AND. KSTEP .EQ. RL_SNAPSTEP .AND.
     1      RL_SNAPDONE .EQ. 0 .AND. RL_FAIL .EQ. 0 .AND.
     2      RL_ARMED .EQ. 0) THEN
          CALL IWRITE_SNAPSHOT
        ENDIF
        INQUIRE(UNIT=105, OPENED=OP_EXISTS)
        IF (OP_EXISTS) CLOSE(105)
      ENDIF

   10 FORMAT(A)
   20 FORMAT(I4,',',I6,',',E16.8,',',E16.8,',',E16.8,',',E16.8,',',
     1       E16.8)
   30 FORMAT('RESTORE_HEADER stage=',I4,' records=',I8,' fail=',I4,
     1       ' t_step=',E16.8,' t_total=',E16.8,' E_elas=',E16.8,
     2       ' E_frac=',E16.8,' E_tot=',E16.8)

      RETURN
      END

C ======================================================================
C User Subroutine UEL: Transactional 4-Element Phase-Field Formulation
C ======================================================================
      SUBROUTINE UEL(RHS,AMATRX,SVARS,ENERGY,NDOFEL,NRHS,NSVARS,
     1     PROPS,NPROPS,COORDS,MCRD,NNODE,U,DU,V,A,JTYPE,TIME,DTIME,
     2     KSTEP,KINC,JELEM,PARAMS,NDLOAD,JDLTYP,ADLMAG,PREDEF,
     3     NPREDF,LFLAGS,MLVARX,DDLMAG,MDLOAD,PNEWDT,JPROPS,NJPROP,
     4     PERIOD)
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER(ZERO=0.D0,ONE=1.D0,TWO=2.D0,THREE=3.D0,FOUR=4.D0,
     1 HALF=0.5D0,SIX=6.D0,N_CAPACITY=150000)

      DIMENSION RHS(MLVARX,1),AMATRX(NDOFEL,NDOFEL),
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

      DOUBLE PRECISION W4(4), XG4(4), YG4(4)
      DOUBLE PRECISION W3(3), XG3(3), YG3(3)
      DOUBLE PRECISION B(3,8), B_PHASE(2,4), B_TRI(3,6), B_PHTRI(2,3)
      DOUBLE PRECISION D_ELAS(3,3), STRESS(3), STRAIN(3)
      DOUBLE PRECISION N_VEC(4), N_TRI(3), D_N(2,4), D_NTRI(2,3)
      DOUBLE PRECISION BDB

      INTEGER I, J, K, L, KPT, PHYSIDX, N_PHYS
      DOUBLE PRECISION XI, ETA, WT, CJAC, DETJ, JAC(2,2), INVJ(2,2)
      DOUBLE PRECISION D_AVG, DEG, HIST
      DOUBLE PRECISION E_MOD, E_NU, E_L0, E_GC, E_K, D_VAL
      DOUBLE PRECISION E11, E22, E12, TR_E, E_POS, POS_M
      DOUBLE PRECISION C11_0, C12_0, C22_0, C33_0
      DOUBLE PRECISION C11_MECH, C12_MECH, C22_MECH, C33_MECH
      DOUBLE PRECISION F_INT(8)
      DOUBLE PRECISION D_PT, GRAD_D(2), GRAD_D_SQ, PSI_F_PT
      DOUBLE PRECISION E_FRAC_ELEM, VOL_ELEM, PSI_E_PT, E_ELAS_ELEM
C ---- A6 RC-03 lifecycle COMMON ---------------------------------------
      INTEGER RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1        RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      COMMON /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      DOUBLE PRECISION RL_WT1, RL_WT2
      COMMON /CB_RLC_T/ RL_WT1, RL_WT2
      INTEGER RL_SEEN(N_CAPACITY), RL_ETYPE(N_CAPACITY)
      COMMON /CB_RLC_I4/ RL_SEEN, RL_ETYPE
      INTEGER*8 RL_CDIG(N_CAPACITY), RL_CDIG_R(N_CAPACITY)
      COMMON /CB_RLC_I8/ RL_CDIG, RL_CDIG_R
C ---- A6 RC-03 execution-mode / snapshot COMMON ----------------------
      INTEGER RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB,
     1        RL_NEVAL, RL_LASTK, RL_SBYTES
      COMMON /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD,
     1        RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
      CHARACTER*64 RL_JOB, RL_PRED
      CHARACTER*512 RL_PREDDIR
      COMMON /CB_RLC_C/ RL_JOB, RL_PRED, RL_PREDDIR
C ---- A6 RC-03 local element-digest state ---------------------------
      INTEGER II, JJ
      INTEGER*8 IH, IMIX8, IB
      DOUBLE PRECISION DV
      EQUIVALENCE (DV, IB)

      E_L0   = PROPS(1)
      E_GC   = PROPS(2)
      E_MOD  = PROPS(3)
      E_NU   = PROPS(4)
      E_K    = PROPS(5)
      N_PHYS = INT(PROPS(6))

      DO I=1, NDOFEL
        RHS(I,1) = ZERO
        DO J=1, NDOFEL
          AMATRX(I,J) = ZERO
        ENDDO
      ENDDO

      DO I=1, 8
        ENERGY(I) = ZERO
      ENDDO

      IF (JTYPE .EQ. 1) THEN
        PHYSIDX = JELEM
      ELSE IF (JTYPE .EQ. 2) THEN
        PHYSIDX = JELEM - N_PHYS
      ELSE IF (JTYPE .EQ. 3) THEN
        PHYSIDX = JELEM
      ELSE IF (JTYPE .EQ. 4) THEN
        PHYSIDX = JELEM - N_PHYS
      ELSE
        PHYSIDX = JELEM
      ENDIF

      IF (PHYSIDX .LT. 1 .OR. PHYSIDX .GT. N_CAPACITY) THEN
        WRITE(7,*) 'ERROR: PHYSIDX out of bounds:', PHYSIDX,
     1    ' JELEM=', JELEM, ' JTYPE=', JTYPE, ' N_PHYS=', N_PHYS
        CALL XIT
      ENDIF
C ======================================================================
C A6 RC-03 LIFECYCLE GUARD.  No constitutively active evaluation of any
C layer is permitted unless this process holds an authenticated
C lifecycle
C whose restoration (restart mode) has completed successfully.
C ======================================================================
      IF (RL_FAIL .NE. 0 .OR. RL_ARMED .NE. 0) THEN
        WRITE(7,*) 'A6-FATAL: UEL entered after a recorded lifecycle ',
     1    'failure, code=', RL_FAIL, ' stage=', RL_STAGE,
     2    ' JELEM=', JELEM
        CALL XIT
      ENDIF
      IF (RL_STAGE .NE. 1 .AND. RL_STAGE .NE. 2) THEN
        WRITE(7,*) 'A6-FATAL: UEL entered before restoration ',
     1    'completed, stage=', RL_STAGE, ' mode=', RL_MODE,
     2    ' JELEM=', JELEM
        CALL XIT
      ENDIF
      IF (RL_MODEOK .NE. 1) THEN
        WRITE(7,*) 'A6-FATAL: UEL entered without an authenticated ',
     1    'execution mode, JELEM=', JELEM
        CALL XIT
      ENDIF
      IF (RL_STAGE .EQ. 1 .AND. RL_MODE .NE. 1) THEN
        WRITE(7,*) 'A6-FATAL: mode/stage contradiction, FRESH stage ',
     1    'with mode=', RL_MODE, ' JELEM=', JELEM
        CALL XIT
      ENDIF
      IF (RL_STAGE .EQ. 2 .AND. RL_MODE .NE. 2) THEN
        WRITE(7,*) 'A6-FATAL: mode/stage contradiction, RESTORED ',
     1    'stage with mode=', RL_MODE, ' JELEM=', JELEM
        CALL XIT
      ENDIF
      IF (RL_STAGE .EQ. 1 .AND. RL_MAXIDX .EQ. 0 .AND.
     1    KSTEP .NE. 1) THEN
        WRITE(7,*) 'A6-FATAL: FRESH-declared job first evaluated at ',
     1    'KSTEP=', KSTEP, ' JELEM=', JELEM
        CALL XIT
      ENDIF
      IF (PHYSIDX .GT. RL_MAXIDX) RL_MAXIDX = PHYSIDX
      IF (RL_SEEN(PHYSIDX) .EQ. 0) THEN
C       ONE-TIME per-physical-element epilogue.  It is NOT repeated on
C       Newton iterations, retries, cutbacks or accepted commits because
C       RL_SEEN(PHYSIDX) is set at the end of this block.
        IH = 0
        IH = IMIX8(IH, INT(777,8))
        DO II=1, NNODE
          DO JJ=1, MCRD
            DV = COORDS(JJ, II)
            IH = IMIX8(IH, IB)
          ENDDO
        ENDDO
        IH = IMIX8(IH, INT(NNODE,8))
        IH = IMIX8(IH, INT(MCRD,8))
        RL_CDIG(PHYSIDX) = IH
        IF (RL_STAGE .EQ. 2) THEN
          IF (PHYSIDX .GT. RL_NREC) THEN
            WRITE(7,*) 'A6-FATAL: missing state record, PHYSIDX=',
     1        PHYSIDX, ' RL_NREC=', RL_NREC
            CALL XIT
          ENDIF
          IF (RL_CDIG_R(PHYSIDX) .NE. IH) THEN
            WRITE(7,*) 'A6-FATAL: mesh identity mismatch, PHYSIDX=',
     1        PHYSIDX
            CALL XIT
          ENDIF
          IF (JTYPE .LE. 2) THEN
            IF (RL_ETYPE(PHYSIDX) .LT. 1 .OR.
     1          RL_ETYPE(PHYSIDX) .GT. 3) THEN
              WRITE(7,*) 'A6-FATAL: quad/record type mismatch, PHYS',
     1          PHYSIDX, ' etype=', RL_ETYPE(PHYSIDX)
              CALL XIT
            ENDIF
          ELSE
            IF (RL_ETYPE(PHYSIDX) .LT. 4 .OR.
     1          RL_ETYPE(PHYSIDX) .GT. 12) THEN
              WRITE(7,*) 'A6-FATAL: tri/record type mismatch, PHYS',
     1          PHYSIDX, ' etype=', RL_ETYPE(PHYSIDX)
              CALL XIT
            ENDIF
          ENDIF
C         Seed the trial state from the restored accepted state, ONCE.
          DO KPT=1, 4
            SV_H_TRIAL(PHYSIDX, KPT) = SV_H_COMMITTED(PHYSIDX, KPT)
          ENDDO
          SV_PHASE_TRIAL(PHYSIDX) = SV_PHASE_COMMITTED(PHYSIDX)
        ENDIF
        RL_SEEN(PHYSIDX) = 1
      ENDIF
C     Element-type ledger: recorded AFTER validation so that the check
C     always sees the restored (unmodified) record.
      RL_ETYPE(PHYSIDX) = IOR(RL_ETYPE(PHYSIDX), 2**(JTYPE-1))
      RL_LASTK = KSTEP


      IF (JTYPE .EQ. 1 .OR. JTYPE .EQ. 3) THEN
        IF (RL_STAGE .EQ. 1 .AND. KSTEP .EQ. 1 .AND.
     1      KINC .LE. 1) THEN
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

          HIST = SV_H_TRIAL(PHYSIDX, KPT)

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

C         Gauss-point phase-field and gradient computation for energy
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

        D_VAL = SV_PHASE_TRIAL(PHYSIDX)
        DEG   = (ONE - D_VAL)**2 + E_K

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
            DO J=1, 3
              F_INT(I) = F_INT(I) + CJAC * B(J,I)*STRESS(J)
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

C         REPAIRED UNDEGRADED DRIVING ENERGY COMPUTATION:
          POS_M = HALF*C12_0*(E_POS**2) +
     1            C33_0*(E11**2 + E22**2 + TWO*(E12**2))

          HIST = SV_H_TRIAL(PHYSIDX, KPT)
          IF (POS_M .GT. HIST) THEN
            HIST = POS_M
            SV_H_TRIAL(PHYSIDX, KPT) = POS_M
          ENDIF

C         Degraded elastic strain energy density at Gauss point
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

C ----------------------------------------------------------------------
C JTYPE = 3: 3-Node Triangular Phase-Field Element (DOF 3)
C ----------------------------------------------------------------------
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

        HIST = SV_H_TRIAL(PHYSIDX, 1)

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

        SVARS(1) = D_AVG
        SVARS(2) = HIST

        DO I=1, 3
          DO J=1, 3
            RHS(I,1) = RHS(I,1) - AMATRX(I,J)*U(J)
          ENDDO
        ENDDO

C       Triangular element phase-field energy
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
        SV_E_FRAC(PHYSIDX) = E_FRAC_ELEM
        SV_PSI_F(PHYSIDX)  = PSI_F_PT

        SVARS(7)  = D_AVG
        SVARS(8)  = HIST
        SVARS(9)  = HIST
        SVARS(13) = D_AVG
        SVARS(14) = D_AVG
        SVARS(15) = (ONE - D_AVG)**2 + E_K
        SVARS(16) = HIST
        IF (NSVARS .GE. 17) SVARS(17) = E_FRAC_ELEM
        IF (NSVARS .GE. 18) SVARS(18) = PSI_F_PT

C ----------------------------------------------------------------------
C JTYPE = 4: 3-Node Triangular Mechanical Element (DOFs 1, 2)
C ----------------------------------------------------------------------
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

        DO I=1, 6
          F_INT(I) = ZERO
        ENDDO

        KPT = 1
        XI  = XG3(KPT)
        ETA = YG3(KPT)
        WT  = W3(KPT)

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

        CJAC = DETJ * WT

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
          DO J=1, 3
            F_INT(I) = F_INT(I) + CJAC * B_TRI(J,I)*STRESS(J)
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

C       REPAIRED UNDEGRADED DRIVING ENERGY COMPUTATION:
        POS_M = HALF*C12_0*(E_POS**2) +
     1          C33_0*(E11**2 + E22**2 + TWO*(E12**2))

        HIST = SV_H_TRIAL(PHYSIDX, 1)
        IF (POS_M .GT. HIST) THEN
          HIST = POS_M
          SV_H_TRIAL(PHYSIDX, 1) = POS_M
        ENDIF

C       Triangular mechanical element elastic strain energy
        PSI_E_PT = HALF * (STRESS(1)*STRAIN(1) +
     1                     STRESS(2)*STRAIN(2) +
     2                     STRESS(3)*STRAIN(3))
        E_ELAS_ELEM = CJAC * PSI_E_PT
        VOL_ELEM    = CJAC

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

C ======================================================================
C A6 RC-03 lifecycle helpers (inserted after the frozen UMAT)
C ======================================================================
      INTEGER*8 FUNCTION IMIX8(H, IV)
C     Overflow-free 64-bit mixing step (xor + rotate-left 13).
      INTEGER*8 H, IV, IX
      IX = IEOR(H, IV)
      IX = IOR(ISHFT(IX, 13), ISHFT(IX, -51))
      IMIX8 = IX
      RETURN
      END

      INTEGER*8 FUNCTION IHASH_STR(H, S)
C     Hash the significant characters of S into H.
      INTEGER*8 H, IMIX8
      CHARACTER*(*) S
      INTEGER K, N
      N = LEN(S)
   10 IF (N .GT. 0) THEN
        IF (S(N:N) .EQ. ' ') THEN
          N = N - 1
          GO TO 10
        ENDIF
      ENDIF
      DO K=1, N
        H = IMIX8(H, INT(ICHAR(S(K:K)),8))
      ENDDO
      IHASH_STR = H
      RETURN
      END

      SUBROUTINE IZERO_STATE
C     RC03: deterministic initialisation of EVERY process-local state
C     array.  Nothing is left to retained or compiler-defined memory.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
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
      INTEGER RL_SEEN(N_CAPACITY), RL_ETYPE(N_CAPACITY)
      COMMON /CB_RLC_I4/ RL_SEEN, RL_ETYPE
      INTEGER*8 RL_CDIG(N_CAPACITY), RL_CDIG_R(N_CAPACITY)
      COMMON /CB_RLC_I8/ RL_CDIG, RL_CDIG_R
      INTEGER I, KPT
      DO I=1, N_CAPACITY
        SV_PHASE_COMMITTED(I) = 0.D0
        SV_PHASE_TRIAL(I)     = 0.D0
        SV_E_FRAC(I)          = 0.D0
        SV_E_ELAS(I)          = 0.D0
        SV_PSI_F(I)           = 0.D0
        SV_PSI_E(I)           = 0.D0
        DO KPT=1, 4
          SV_H_COMMITTED(I, KPT) = 0.D0
          SV_H_TRIAL(I, KPT)     = 0.D0
        ENDDO
        RL_SEEN(I)   = 0
        RL_ETYPE(I)  = 0
        RL_CDIG(I)   = 0
        RL_CDIG_R(I) = 0
      ENDDO
      RETURN
      END

      SUBROUTINE PROBE_MARKER
C     RC03-G: measure the sequential-unformatted record marker size of
C     the ACTIVE Fortran build instead of assuming 4 bytes.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
      INTEGER RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB,
     1        RL_NEVAL, RL_LASTK, RL_SBYTES
      COMMON /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD,
     1        RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
      INTEGER RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1        RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      COMMON /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      INTEGER IOS, NSZ, K, L_OUTDIR
      INTEGER*8 I8V(4)
      CHARACTER*512 OUTDIR_STR, FNAME
      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/a6_marker_probe.tmp'
      DO K=1, 4
        I8V(K) = INT(K,8)
      ENDDO
      OPEN(UNIT=95, FILE=TRIM(FNAME), FORM='UNFORMATTED',
     1     STATUS='REPLACE', ACTION='WRITE', IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        RL_MRKB = -1
        RETURN
      ENDIF
      WRITE(95) I8V
      CLOSE(95)
      INQUIRE(FILE=TRIM(FNAME), SIZE=NSZ, IOSTAT=IOS)
      OPEN(UNIT=95, FILE=TRIM(FNAME), STATUS='OLD', IOSTAT=IOS)
      IF (IOS .EQ. 0) CLOSE(95, STATUS='DELETE')
      IF (NSZ .EQ. 40) THEN
        RL_MRKB = 4
      ELSE IF (NSZ .EQ. 48) THEN
        RL_MRKB = 8
      ELSE
        RL_MRKB = -1
      ENDIF
      RETURN
      END

      INTEGER FUNCTION IRCPT_PRESENT(IDUMMY)
C     RC03-A: probe for an accepted-hold receipt manifest. Used to
C     REFUSE
C     a fresh-declared job that would otherwise overwrite accepted
C     state.
      INCLUDE 'ABA_PARAM.INC'
      INTEGER IDUMMY, IOS, L_OUTDIR
      CHARACTER*512 OUTDIR_STR, FNAME
      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) //
     1        '/cb_hold_receipt_v2.manifest'
      IRCPT_PRESENT = 0
      OPEN(UNIT=94, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ',
     1     IOSTAT=IOS)
      IF (IOS .EQ. 0) THEN
        IRCPT_PRESENT = 1
        CLOSE(94)
      ENDIF
      RETURN
      END

      SUBROUTINE IAUTH_MODE
C     RC03-A: authenticate the declared execution mode (FRESH /
C     RESTART).
C     Positional ASCII descriptor cb_exec_mode_v2.txt in GETOUTDIR:
C       1  A6EXECMODE v2
C       2  mode=FRESH | RESTART
C       3  job=<job name>
C       4  pred=<predecessor job name> | NONE
C       5  nphys=<physical element count>
C       6  pred_dir=SAME | NONE | <absolute predecessor directory>
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
      INTEGER RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB,
     1        RL_NEVAL, RL_LASTK, RL_SBYTES
      COMMON /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD,
     1        RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
      INTEGER RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1        RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      COMMON /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      CHARACTER*64 RL_JOB, RL_PRED
      CHARACTER*512 RL_PREDDIR
      COMMON /CB_RLC_C/ RL_JOB, RL_PRED, RL_PREDDIR
      INTEGER IOS, L_OUTDIR
      CHARACTER*512 OUTDIR_STR, FNAME, LINE
      CHARACTER*64 MV
      IF (RL_MODEOK .NE. 0) RETURN
      RL_MODEOK = -1
      CALL PROBE_MARKER
      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_exec_mode_v2.txt'
      OPEN(UNIT=94, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ',
     1     IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        RL_MODE  = 3
        RL_FAIL  = 51
        RL_ARMED = 1
        WRITE(7,*) 'A6-MODE: descriptor missing, IOSTAT=', IOS
        WRITE(7,*) 'A6-MODE: resolved descriptor path=', TRIM(FNAME)
        RETURN
      ENDIF
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (TRIM(LINE) .NE. 'A6EXECMODE v2') GO TO 800
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:5) .NE. 'mode=') GO TO 800
      MV = TRIM(ADJUSTL(LINE(6:512)))
      IF (MV .EQ. 'FRESH') THEN
        RL_MODE = 1
      ELSE IF (MV .EQ. 'RESTART') THEN
        RL_MODE = 2
      ELSE
        GO TO 800
      ENDIF
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:4) .NE. 'job=') GO TO 800
      RL_JOB = TRIM(ADJUSTL(LINE(5:512)))
      IF (LEN(TRIM(RL_JOB)) .LT. 1) GO TO 800
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:5) .NE. 'pred=') GO TO 800
      RL_PRED = TRIM(ADJUSTL(LINE(6:512)))
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:6) .NE. 'nphys=') GO TO 800
      READ(LINE(7:512), *, IOSTAT=IOS) RL_NPHYSD
      IF (IOS .NE. 0) GO TO 800
      IF (RL_NPHYSD .LT. 1) GO TO 800
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:9) .NE. 'pred_dir=') GO TO 800
      RL_PREDDIR = TRIM(ADJUSTL(LINE(10:512)))
      CLOSE(94)
      IF (RL_MODE .EQ. 1) THEN
        IF (RL_PRED .NE. 'NONE') GO TO 800
        IF (RL_PREDDIR .NE. 'NONE') GO TO 800
      ELSE
        IF (RL_PRED .EQ. 'NONE') GO TO 800
        IF (LEN(TRIM(RL_PRED)) .LT. 1) GO TO 800
        IF (LEN(TRIM(RL_PREDDIR)) .LT. 1) GO TO 800
      ENDIF
      IF (RL_MRKB .NE. 4 .AND. RL_MRKB .NE. 8) THEN
        RL_MODE  = 3
        RL_FAIL  = 58
        RL_ARMED = 1
        WRITE(7,*) 'A6-MODE: sequential-unformatted marker probe ',
     1             'failed; the build format is not usable'
        RETURN
      ENDIF
      RL_MODEOK = 1
      WRITE(7,*) 'A6-MODE: authenticated mode=', RL_MODE,
     1           ' job=', TRIM(RL_JOB), ' pred=', TRIM(RL_PRED),
     2           ' nphys=', RL_NPHYSD, ' mrk=', RL_MRKB
      WRITE(7,*) 'A6-MODE: pred_dir=', TRIM(RL_PREDDIR)
      WRITE(7,*) 'A6-MODE: resolved descriptor path=', TRIM(FNAME)
      RETURN
  800 CONTINUE
      IF (IOS .EQ. 0) CLOSE(94)
      RL_MODE  = 3
      RL_FAIL  = 51
      RL_ARMED = 1
      WRITE(7,*) 'A6-MODE: descriptor malformed or contradictory'
      WRITE(7,*) 'A6-MODE: resolved descriptor path=', TRIM(FNAME)
      RETURN
      END

C ======================================================================
C A6 RC-03 accepted-terminal-state snapshot (v2, sequential unformatted)
C   rec  1  header  : A6CBSTATE_v2, 2, NREC, MAXIDX, STEP, INC, MRK,
C                     NPHYSD, T_STEP, T_TOTAL, HOLD_JOB
C   rec  2  H       : ((SV_H_COMMITTED(I,KPT), I=1,NREC), KPT=1,4)
C   rec  3  d       : (SV_PHASE_COMMITTED(I), I=1,NREC)
C   rec  4  E_frac  : (SV_E_FRAC(I), I=1,NREC)
C   rec  5  E_elas  : (SV_E_ELAS(I), I=1,NREC)
C   rec  6  psi_f   : (SV_PSI_F(I), I=1,NREC)
C   rec  7  psi_e   : (SV_PSI_E(I), I=1,NREC)
C   rec  8  element identity  : (I, I=1,NREC)
C   rec  9  element type mask : (RL_ETYPE(I), I=1,NREC)
C   rec 10  mesh digest       : (RL_CDIG(I), I=1,NREC)
C   rec 11  trailer : A6CBSTATE_v2END, NREC, DIGEST, NEVAL
C   expected file bytes = 156 + 88*NREC + 22*MRK
C ======================================================================
      SUBROUTINE IWRITE_SNAPSHOT
C     RC03-E: publish the ACCEPTED COMMITTED terminal state of the hold
C     step.  Only SV_*_COMMITTED are written - never trial state and
C     never SVARS.  The payload is re-read and re-validated BEFORE the
C     receipt manifest is written.
C     PUBLICATION CONTRACT (atomic without a rename primitive): the
C     finalised, self-digested ASCII receipt manifest written LAST is
C     the
C     publication token.  A consumer accepts the pair only when the
C     payload passes the header/trailer sentinel, value digest,
C     full-file
C     byte accounting, element-identity and mesh-digest checks AND the
C     receipt is present, self-digest-consistent,
C     ENDOFRECEIPT-terminated
C     and bound to that exact payload, job, step, increment and path.
C     A process killed during the payload write leaves no receipt and
C     the
C     pair is refused; a process killed during the receipt write leaves
C     a
C     torn receipt that is refused.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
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
      INTEGER RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB,
     1        RL_NEVAL, RL_LASTK, RL_SBYTES
      COMMON /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD,
     1        RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
      INTEGER RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1        RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      COMMON /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      DOUBLE PRECISION RL_WT1, RL_WT2
      COMMON /CB_RLC_T/ RL_WT1, RL_WT2
      INTEGER RL_SEEN(N_CAPACITY), RL_ETYPE(N_CAPACITY)
      COMMON /CB_RLC_I4/ RL_SEEN, RL_ETYPE
      INTEGER*8 RL_CDIG(N_CAPACITY), RL_CDIG_R(N_CAPACITY)
      COMMON /CB_RLC_I8/ RL_CDIG, RL_CDIG_R
      CHARACTER*64 RL_JOB, RL_PRED
      CHARACTER*512 RL_PREDDIR
      COMMON /CB_RLC_C/ RL_JOB, RL_PRED, RL_PREDDIR
      INTEGER*8 RL_SDIG
      COMMON /CB_RLC_I8B/ RL_SDIG
      INTEGER I, KPT, MAXI, IOS, L_OUTDIR, NSZ, NEVAL, NEXP, IERR
      INTEGER*8 IH, IMIX8, IB
      DOUBLE PRECISION DV
      EQUIVALENCE (DV, IB)
      CHARACTER*16 MAGIC, MAGIC2
      CHARACTER*512 OUTDIR_STR, FNAME, SNAPF, RECF

      IF (RL_STAGE .NE. 1) RETURN
      IF (RL_MODE .NE. 1) THEN
        WRITE(7,*) 'A6-SNAPSHOT: not a FRESH lifecycle; no snapshot'
        RETURN
      ENDIF
      IF (RL_SNAPDONE .NE. 0) THEN
        WRITE(7,*) 'A6-SNAPSHOT: already published; refusing rewrite'
        RETURN
      ENDIF
      IF (RL_WSTEP .LT. 1 .OR. RL_WINC .LT. 1) THEN
        RL_FAIL  = 44
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: no accepted increment; refused'
        RETURN
      ENDIF
      MAXI = RL_MAXIDX
      IF (MAXI .LT. 1) THEN
        RL_FAIL  = 41
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: no element ever evaluated; refused'
        RETURN
      ENDIF
      IF (MAXI .GT. N_CAPACITY) THEN
        RL_FAIL  = 42
        RL_ARMED = 1
        RETURN
      ENDIF
      IF (RL_NPHYSD .GT. 0) THEN
        IF (MAXI .NE. RL_NPHYSD) THEN
          RL_FAIL  = 45
          RL_ARMED = 1
          WRITE(7,*) 'A6-SNAPSHOT: incomplete element coverage, ',
     1      'maxidx=', MAXI, ' declared_nphys=', RL_NPHYSD
          RETURN
        ENDIF
      ENDIF
      NEVAL = 0
      DO I=1, MAXI
        IF (RL_CDIG(I) .NE. 0) NEVAL = NEVAL + 1
      ENDDO
      IF (NEVAL .NE. MAXI) THEN
        RL_FAIL  = 46
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: unevaluated physical elements, ',
     1    'evaluated=', NEVAL, ' maxidx=', MAXI
        RETURN
      ENDIF

C     ---- value digest over the ACCEPTED COMMITTED image only --------
      IH = 0
      IH = IMIX8(IH, INT(12346,8))
      IH = IMIX8(IH, INT(MAXI,8))
      IH = IMIX8(IH, INT(RL_WSTEP,8))
      IH = IMIX8(IH, INT(RL_WINC,8))
      IH = IMIX8(IH, INT(RL_MRKB,8))
      IH = IMIX8(IH, INT(RL_NPHYSD,8))
      DO KPT=1, 4
        DO I=1, MAXI
          DV = SV_H_COMMITTED(I, KPT)
          IH = IMIX8(IH, IB)
        ENDDO
      ENDDO
      DO I=1, MAXI
        DV = SV_PHASE_COMMITTED(I)
        IH = IMIX8(IH, IB)
      ENDDO
      DO I=1, MAXI
        DV = SV_E_FRAC(I)
        IH = IMIX8(IH, IB)
        DV = SV_E_ELAS(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_F(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_E(I)
        IH = IMIX8(IH, IB)
      ENDDO
      DO I=1, MAXI
        IH = IMIX8(IH, INT(RL_ETYPE(I),8))
        IH = IMIX8(IH, RL_CDIG(I))
        IH = IMIX8(IH, INT(I,8))
      ENDDO

      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      SNAPF = TRIM(OUTDIR_STR(1:L_OUTDIR)) //
     1        '/cb_committed_state_v2.bin'
      FNAME = TRIM(SNAPF)
      MAGIC  = 'A6CBSTATE_v2'
      MAGIC2 = 'A6CBSTATE_v2END'
      OPEN(UNIT=93, FILE=TRIM(FNAME), FORM='UNFORMATTED',
     1     STATUS='REPLACE', ACTION='WRITE', IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        RL_FAIL  = 43
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: open failed, IOSTAT=', IOS
        RETURN
      ENDIF
      WRITE(93) MAGIC, 2, MAXI, MAXI, RL_WSTEP, RL_WINC, RL_MRKB,
     1          RL_NPHYSD, RL_WT1, RL_WT2, RL_JOB
      WRITE(93) ((SV_H_COMMITTED(I,KPT), I=1,MAXI), KPT=1,4)
      WRITE(93) (SV_PHASE_COMMITTED(I), I=1,MAXI)
      WRITE(93) (SV_E_FRAC(I), I=1,MAXI)
      WRITE(93) (SV_E_ELAS(I), I=1,MAXI)
      WRITE(93) (SV_PSI_F(I), I=1,MAXI)
      WRITE(93) (SV_PSI_E(I), I=1,MAXI)
      WRITE(93) (I, I=1,MAXI)
      WRITE(93) (RL_ETYPE(I), I=1,MAXI)
      WRITE(93) (RL_CDIG(I), I=1,MAXI)
      WRITE(93) MAGIC2, MAXI, IH, NEVAL
      CLOSE(93)

C     ---- full-file byte accounting ---------------------------------
      INQUIRE(FILE=TRIM(FNAME), SIZE=NSZ, IOSTAT=IOS)
      NEXP = 156 + 88*MAXI + 22*RL_MRKB
      IF (IOS .NE. 0) GO TO 810
      IF (NSZ .NE. NEXP) GO TO 810
C     ---- re-read and re-validate the payload BEFORE publication ---
      CALL IREAD_SNAPSHOT(FNAME, IERR)
      IF (IERR .NE. 0) THEN
        RL_FAIL  = 49
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: payload re-validation failed, code=',
     1    IERR
        RETURN
      ENDIF
      RECF = TRIM(OUTDIR_STR(1:L_OUTDIR)) //
     1       '/cb_hold_receipt_v2.manifest'
      CALL IWRITE_RECEIPT(RECF, IH, MAXI, NSZ)
      IF (RL_FAIL .NE. 0) RETURN
      RL_SNAPDONE = 1
      RL_NWRITE   = RL_NWRITE + 1
      RL_SDIG     = IH
      RL_SBYTES   = NSZ
      RL_NEVAL    = NEVAL
      WRITE(7, 90) MAXI, RL_WSTEP, RL_WINC, IH
   90 FORMAT('A6-SNAPSHOT: wrote accepted committed state records=',I8,
     1       ' step=',I4,' inc=',I6,' digest=',Z16)
      WRITE(7, 91) NSZ, RL_MRKB
   91 FORMAT('A6-SNAPSHOT: published bytes=',I12,' marker_bytes=',I4)
      RETURN
  810 CONTINUE
      RL_FAIL  = 47
      RL_ARMED = 1
      WRITE(7,*) 'A6-SNAPSHOT: byte size mismatch, size=', NSZ,
     1    ' expected=', NEXP
      RETURN
      END

      SUBROUTINE IRCPT_LINE(IOU, S, IH)
      INTEGER IOU
      CHARACTER*(*) S
      INTEGER*8 IH, IHASH_STR
      WRITE(IOU,'(A)') TRIM(S)
      IH = IHASH_STR(IH, S)
      RETURN
      END

      SUBROUTINE IWRITE_RECEIPT(RECF, IDIG, MAXI, NBYTES)
C     RC03-E: the immutable, finalised, self-digested ASCII receipt
C     manifest.  Written LAST and only after the payload has been
C     re-read and re-validated, so it is the publication token.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
      INTEGER RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1        RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      COMMON /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      DOUBLE PRECISION RL_WT1, RL_WT2
      COMMON /CB_RLC_T/ RL_WT1, RL_WT2
      INTEGER RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB,
     1        RL_NEVAL, RL_LASTK, RL_SBYTES
      COMMON /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD,
     1        RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
      CHARACTER*64 RL_JOB, RL_PRED
      CHARACTER*512 RL_PREDDIR
      COMMON /CB_RLC_C/ RL_JOB, RL_PRED, RL_PREDDIR
      INTEGER*8 IDIG, IH
      INTEGER MAXI, NBYTES
      CHARACTER*512 RECF, OUTDIR_STR, SNAPF
      CHARACTER*200 VT
      INTEGER IOS, L_OUTDIR
      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      SNAPF = TRIM(OUTDIR_STR(1:L_OUTDIR)) //
     1        '/cb_committed_state_v2.bin'
      OPEN(UNIT=94, FILE=TRIM(RECF), STATUS='REPLACE',
     1     ACTION='WRITE', IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        RL_FAIL  = 48
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: receipt open failed, IOSTAT=', IOS
        RETURN
      ENDIF
      IH = 0
      CALL IRCPT_LINE(94, 'A6HOLD_RECEIPT v2', IH)
      CALL IRCPT_LINE(94, 'snapshot=cb_committed_state_v2.bin', IH)
      CALL IRCPT_LINE(94, 'hold_job=' // TRIM(RL_JOB), IH)
      WRITE(VT,'(A,I12)') 'nrec=', MAXI
      CALL IRCPT_LINE(94, VT, IH)
      WRITE(VT,'(A,I12)') 'nphys_decl=', RL_NPHYSD
      CALL IRCPT_LINE(94, VT, IH)
      WRITE(VT,'(A,I12)') 'step=', RL_WSTEP
      CALL IRCPT_LINE(94, VT, IH)
      WRITE(VT,'(A,I12)') 'inc=', RL_WINC
      CALL IRCPT_LINE(94, VT, IH)
      WRITE(VT,'(A,ES24.16)') 'step_time=', RL_WT1
      CALL IRCPT_LINE(94, VT, IH)
      WRITE(VT,'(A,ES24.16)') 'total_time=', RL_WT2
      CALL IRCPT_LINE(94, VT, IH)
      WRITE(VT,'(A,I12)') 'file_bytes=', NBYTES
      CALL IRCPT_LINE(94, VT, IH)
      WRITE(VT,'(A,I12)') 'marker_bytes=', RL_MRKB
      CALL IRCPT_LINE(94, VT, IH)
      WRITE(VT,'(A,I20)') 'digest=', IDIG
      CALL IRCPT_LINE(94, VT, IH)
      CALL IRCPT_LINE(94, 'dir=' // TRIM(OUTDIR_STR(1:L_OUTDIR)), IH)
      CALL IRCPT_LINE(94, 'snapshot_path=' // TRIM(SNAPF), IH)
      WRITE(VT,'(A,I12)') 'wrote_at_lop=', 6
      CALL IRCPT_LINE(94, VT, IH)
      WRITE(VT,'(A,I20)') 'manifest_digest=', IH
      WRITE(94,'(A)') TRIM(VT)
      WRITE(94,'(A)') 'ENDOFRECEIPT'
      CLOSE(94)
      WRITE(7,*) 'A6-SNAPSHOT: receipt manifest published, digest=',
     1           IH
      RETURN
      END

      SUBROUTINE IREAD_RECEIPT(RECF, IERR)
C     RC03-F: read and authenticate the immutable hold receipt manifest.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
      CHARACTER*512 RECF
      INTEGER IERR
      INTEGER RC_NREC, RC_NPHYS, RC_STEP, RC_INC, RC_BYTES, RC_MRK,
     1        RC_LOP
      DOUBLE PRECISION RC_T1, RC_T2
      INTEGER*8 RC_DIG, RC_MDIG
      CHARACTER*64 RC_JOB
      CHARACTER*512 RC_DIR, RC_PATH
      COMMON /CB_RCPT/ RC_NREC, RC_NPHYS, RC_STEP, RC_INC, RC_BYTES,
     1                 RC_MRK, RC_LOP
      COMMON /CB_RCPT_T/ RC_T1, RC_T2
      COMMON /CB_RCPT_I8/ RC_DIG, RC_MDIG
      COMMON /CB_RCPT_C/ RC_JOB, RC_DIR, RC_PATH
      CHARACTER*512 LINE
      INTEGER IOS
      INTEGER*8 IH, IHASH_STR
      IERR = 0
      RC_NREC  = 0
      RC_NPHYS = 0
      RC_STEP  = 0
      RC_INC   = 0
      RC_BYTES = 0
      RC_MRK   = 0
      RC_LOP   = 0
      RC_T1    = 0.D0
      RC_T2    = 0.D0
      RC_DIG   = 0
      RC_MDIG  = 0
      RC_JOB   = ' '
      RC_DIR   = ' '
      RC_PATH  = ' '
      OPEN(UNIT=94, FILE=TRIM(RECF), STATUS='OLD', ACTION='READ',
     1     IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 31
        RETURN
      ENDIF
      IH = 0
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (TRIM(LINE) .NE. 'A6HOLD_RECEIPT v2') GO TO 900
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:9) .NE. 'snapshot=') GO TO 900
      IF (TRIM(ADJUSTL(LINE(10:512))) .NE.
     1    'cb_committed_state_v2.bin') GO TO 900
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:9) .NE. 'hold_job=') GO TO 900
      RC_JOB = TRIM(ADJUSTL(LINE(10:512)))
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:5) .NE. 'nrec=') GO TO 900
      READ(LINE(6:512), *, IOSTAT=IOS) RC_NREC
      IF (IOS .NE. 0) GO TO 900
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:11) .NE. 'nphys_decl=') GO TO 900
      READ(LINE(12:512), *, IOSTAT=IOS) RC_NPHYS
      IF (IOS .NE. 0) GO TO 900
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:5) .NE. 'step=') GO TO 900
      READ(LINE(6:512), *, IOSTAT=IOS) RC_STEP
      IF (IOS .NE. 0) GO TO 900
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:4) .NE. 'inc=') GO TO 900
      READ(LINE(5:512), *, IOSTAT=IOS) RC_INC
      IF (IOS .NE. 0) GO TO 900
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:10) .NE. 'step_time=') GO TO 900
      READ(LINE(11:512), *, IOSTAT=IOS) RC_T1
      IF (IOS .NE. 0) GO TO 900
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:11) .NE. 'total_time=') GO TO 900
      READ(LINE(12:512), *, IOSTAT=IOS) RC_T2
      IF (IOS .NE. 0) GO TO 900
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:11) .NE. 'file_bytes=') GO TO 900
      READ(LINE(12:512), *, IOSTAT=IOS) RC_BYTES
      IF (IOS .NE. 0) GO TO 900
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:13) .NE. 'marker_bytes=') GO TO 900
      READ(LINE(14:512), *, IOSTAT=IOS) RC_MRK
      IF (IOS .NE. 0) GO TO 900
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:7) .NE. 'digest=') GO TO 900
      READ(LINE(8:512), *, IOSTAT=IOS) RC_DIG
      IF (IOS .NE. 0) GO TO 900
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:4) .NE. 'dir=') GO TO 900
      RC_DIR = TRIM(ADJUSTL(LINE(5:512)))
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:14) .NE. 'snapshot_path=') GO TO 900
      RC_PATH = TRIM(ADJUSTL(LINE(15:512)))
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:13) .NE. 'wrote_at_lop=') GO TO 900
      READ(LINE(14:512), *, IOSTAT=IOS) RC_LOP
      IF (IOS .NE. 0) GO TO 900
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:16) .NE. 'manifest_digest=') GO TO 900
      READ(LINE(17:512), *, IOSTAT=IOS) RC_MDIG
      IF (IOS .NE. 0) GO TO 900
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) THEN
        IERR = 34
        GO TO 910
      ENDIF
      IF (TRIM(LINE) .NE. 'ENDOFRECEIPT') THEN
        IERR = 34
        GO TO 910
      ENDIF
      IF (RC_MDIG .NE. IH) THEN
        IERR = 33
        GO TO 910
      ENDIF
      CLOSE(94)
      RETURN
  900 CONTINUE
      IERR = 32
      GO TO 910
  910 CONTINUE
      CLOSE(94)
      RETURN
      END

      SUBROUTINE IREAD_SNAPSHOT(FNAME, IERR)
C     RC03-E: structural, identity, coverage and value validation of the
C     snapshot payload. Fills the state arrays with the validated image.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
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
      INTEGER RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB,
     1        RL_NEVAL, RL_LASTK, RL_SBYTES
      COMMON /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD,
     1        RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
      INTEGER RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1        RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      COMMON /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      DOUBLE PRECISION RL_WT1, RL_WT2
      COMMON /CB_RLC_T/ RL_WT1, RL_WT2
      INTEGER RL_SEEN(N_CAPACITY), RL_ETYPE(N_CAPACITY)
      COMMON /CB_RLC_I4/ RL_SEEN, RL_ETYPE
      INTEGER*8 RL_CDIG(N_CAPACITY), RL_CDIG_R(N_CAPACITY)
      COMMON /CB_RLC_I8/ RL_CDIG, RL_CDIG_R
      INTEGER*8 RL_SDIG
      COMMON /CB_RLC_I8B/ RL_SDIG
      CHARACTER*512 FNAME
      INTEGER IERR
      INTEGER IEID(N_CAPACITY)
      INTEGER IOS, NREC, IVER, STEPW, INCW, MRK, NPHYSD, MAXI2
      INTEGER I, KPT, NEXP, NSZ, NBAD, NEVAL
      INTEGER*8 IH, IH_STORED, IMIX8, IB
      DOUBLE PRECISION DV, TW1, TW2
      EQUIVALENCE (DV, IB)
      CHARACTER*16 MAGIC, MAGIC2
      CHARACTER*64 HJOBD
      IERR = 0
      OPEN(UNIT=93, FILE=TRIM(FNAME), FORM='UNFORMATTED',
     1     STATUS='OLD', ACTION='READ', IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 11
        RETURN
      ENDIF
      READ(93, IOSTAT=IOS) MAGIC, IVER, NREC, MAXI2, STEPW, INCW,
     1     MRK, NPHYSD, TW1, TW2, HJOBD
      IF (IOS .NE. 0) THEN
        IERR = 12
        GO TO 900
      ENDIF
      IF (MAGIC .NE. 'A6CBSTATE_v2' .OR. IVER .NE. 2) THEN
        IERR = 13
        GO TO 900
      ENDIF
      IF (NREC .LT. 1 .OR. NREC .GT. N_CAPACITY) THEN
        IERR = 14
        GO TO 900
      ENDIF
      IF (NREC .NE. MAXI2) THEN
        IERR = 14
        GO TO 900
      ENDIF
      IF (RL_NPHYSD .GT. 0) THEN
        IF (NREC .NE. RL_NPHYSD) THEN
          IERR = 25
          GO TO 900
        ENDIF
      ENDIF
      IF (MRK .NE. RL_MRKB) THEN
        IERR = 28
        GO TO 900
      ENDIF
      IF (STEPW .LT. 1 .OR. INCW .LT. 1) THEN
        IERR = 29
        GO TO 900
      ENDIF
      READ(93, IOSTAT=IOS) ((SV_H_COMMITTED(I,KPT), I=1,NREC),
     1                      KPT=1,4)
      IF (IOS .NE. 0) THEN
        IERR = 15
        GO TO 900
      ENDIF
      READ(93, IOSTAT=IOS) (SV_PHASE_COMMITTED(I), I=1,NREC)
      IF (IOS .NE. 0) THEN
        IERR = 16
        GO TO 900
      ENDIF
      READ(93, IOSTAT=IOS) (SV_E_FRAC(I), I=1,NREC)
      READ(93, IOSTAT=IOS) (SV_E_ELAS(I), I=1,NREC)
      READ(93, IOSTAT=IOS) (SV_PSI_F(I), I=1,NREC)
      READ(93, IOSTAT=IOS) (SV_PSI_E(I), I=1,NREC)
      IF (IOS .NE. 0) THEN
        IERR = 16
        GO TO 900
      ENDIF
      READ(93, IOSTAT=IOS) (IEID(I), I=1,NREC)
      IF (IOS .NE. 0) THEN
        IERR = 16
        GO TO 900
      ENDIF
      READ(93, IOSTAT=IOS) (RL_ETYPE(I), I=1,NREC)
      IF (IOS .NE. 0) THEN
        IERR = 16
        GO TO 900
      ENDIF
      READ(93, IOSTAT=IOS) (RL_CDIG_R(I), I=1,NREC)
      IF (IOS .NE. 0) THEN
        IERR = 17
        GO TO 900
      ENDIF
      READ(93, IOSTAT=IOS) MAGIC2, MAXI2, IH_STORED, NEVAL
      IF (IOS .NE. 0) THEN
        IERR = 18
        GO TO 900
      ENDIF
      IF (MAGIC2 .NE. 'A6CBSTATE_v2END') THEN
        IERR = 21
        GO TO 900
      ENDIF
      IF (MAXI2 .NE. NREC) THEN
        IERR = 21
        GO TO 900
      ENDIF
C     No trailing data is permitted after the trailer record.
      READ(93, IOSTAT=IOS) MAGIC
      IF (IOS .EQ. 0) THEN
        IERR = 27
        GO TO 900
      ENDIF

C     ---- value digest over the restored image ----------------------
      IH = 0
      IH = IMIX8(IH, INT(12346,8))
      IH = IMIX8(IH, INT(NREC,8))
      IH = IMIX8(IH, INT(STEPW,8))
      IH = IMIX8(IH, INT(INCW,8))
      IH = IMIX8(IH, INT(MRK,8))
      IH = IMIX8(IH, INT(NPHYSD,8))
      DO KPT=1, 4
        DO I=1, NREC
          DV = SV_H_COMMITTED(I, KPT)
          IH = IMIX8(IH, IB)
        ENDDO
      ENDDO
      DO I=1, NREC
        DV = SV_PHASE_COMMITTED(I)
        IH = IMIX8(IH, IB)
      ENDDO
      DO I=1, NREC
        DV = SV_E_FRAC(I)
        IH = IMIX8(IH, IB)
        DV = SV_E_ELAS(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_F(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_E(I)
        IH = IMIX8(IH, IB)
      ENDDO
      DO I=1, NREC
        IH = IMIX8(IH, INT(RL_ETYPE(I),8))
        IH = IMIX8(IH, RL_CDIG_R(I))
        IH = IMIX8(IH, INT(I,8))
      ENDDO
      IF (IH .NE. IH_STORED) THEN
        IERR = 19
        GO TO 900
      ENDIF

C     ---- unique element identities, element types, mesh digest -----
      NBAD = 0
      DO I=1, NREC
        IF (IEID(I) .NE. I) NBAD = NBAD + 1
      ENDDO
      IF (NBAD .GT. 0) THEN
        IERR = 22
        GO TO 900
      ENDIF
      NBAD = 0
      DO I=1, NREC
        IF (RL_ETYPE(I) .NE. 1 .AND. RL_ETYPE(I) .NE. 2 .AND.
     1      RL_ETYPE(I) .NE. 3 .AND. RL_ETYPE(I) .NE. 4 .AND.
     2      RL_ETYPE(I) .NE. 8 .AND. RL_ETYPE(I) .NE. 12) THEN
          NBAD = NBAD + 1
        ENDIF
      ENDDO
      IF (NBAD .GT. 0) THEN
        IERR = 23
        GO TO 900
      ENDIF
      NBAD = 0
      DO I=1, NREC
        IF (RL_CDIG_R(I) .EQ. 0) NBAD = NBAD + 1
      ENDDO
      IF (NBAD .GT. 0) THEN
        IERR = 24
        GO TO 900
      ENDIF
      IF (NEVAL .NE. NREC) THEN
        IERR = 24
        GO TO 900
      ENDIF

C     ---- integrity screen: non-finite values and the structural -----
C     invariant H = max(POS_M) >= 0 of the frozen formulation.
      NBAD = 0
      DO KPT=1, 4
        DO I=1, NREC
          IF (.NOT. (SV_H_COMMITTED(I,KPT) .GE. 0.D0)) NBAD = NBAD+1
          IF (SV_H_COMMITTED(I,KPT) .GT. 1.D100) NBAD = NBAD + 1
        ENDDO
      ENDDO
      DO I=1, NREC
        IF (.NOT. (SV_PHASE_COMMITTED(I) .GE. -1.D30)) NBAD = NBAD+1
        IF (SV_PHASE_COMMITTED(I) .GT. 1.D30) NBAD = NBAD + 1
        IF (.NOT. (SV_E_FRAC(I) .GE. 0.D0)) NBAD = NBAD + 1
        IF (.NOT. (SV_E_ELAS(I) .GE. 0.D0)) NBAD = NBAD + 1
        IF (.NOT. (SV_PSI_F(I) .GE. 0.D0)) NBAD = NBAD + 1
        IF (.NOT. (SV_PSI_E(I) .GE. 0.D0)) NBAD = NBAD + 1
      ENDDO
      IF (NBAD .GT. 0) THEN
        IERR = 20
        GO TO 900
      ENDIF
      CLOSE(93)

C     ---- full-file byte accounting ---------------------------------
      INQUIRE(FILE=TRIM(FNAME), SIZE=NSZ, IOSTAT=IOS)
      NEXP = 156 + 88*NREC + 22*MRK
      IF (IOS .NE. 0) THEN
        IERR = 26
        RETURN
      ENDIF
      IF (NSZ .NE. NEXP) THEN
        IERR = 26
        RETURN
      ENDIF
      RL_NREC   = NREC
      RL_WSTEP  = STEPW
      RL_WINC   = INCW
      RL_WT1    = TW1
      RL_WT2    = TW2
      RL_SDIG   = IH
      RL_SBYTES = NSZ
      RL_NEVAL  = NEVAL
      RETURN
  900 CONTINUE
      CLOSE(93)
      RETURN
      END

      SUBROUTINE IRCPT_CROSS(RSTDIR, SNAPF, IERR)
C     RC03-F: bind the receipt manifest to the snapshot actually read
C     and
C     to the actually resolved restoration paths.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
      CHARACTER*512 RSTDIR, SNAPF
      INTEGER IERR
      INTEGER RC_NREC, RC_NPHYS, RC_STEP, RC_INC, RC_BYTES, RC_MRK,
     1        RC_LOP
      DOUBLE PRECISION RC_T1, RC_T2
      INTEGER*8 RC_DIG, RC_MDIG
      CHARACTER*64 RC_JOB
      CHARACTER*512 RC_DIR, RC_PATH
      COMMON /CB_RCPT/ RC_NREC, RC_NPHYS, RC_STEP, RC_INC, RC_BYTES,
     1                 RC_MRK, RC_LOP
      COMMON /CB_RCPT_T/ RC_T1, RC_T2
      COMMON /CB_RCPT_I8/ RC_DIG, RC_MDIG
      COMMON /CB_RCPT_C/ RC_JOB, RC_DIR, RC_PATH
      INTEGER RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB,
     1        RL_NEVAL, RL_LASTK, RL_SBYTES
      COMMON /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD,
     1        RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
      INTEGER RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1        RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      COMMON /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      DOUBLE PRECISION RL_WT1, RL_WT2
      COMMON /CB_RLC_T/ RL_WT1, RL_WT2
      CHARACTER*64 RL_JOB, RL_PRED
      CHARACTER*512 RL_PREDDIR
      COMMON /CB_RLC_C/ RL_JOB, RL_PRED, RL_PREDDIR
      INTEGER*8 RL_SDIG
      COMMON /CB_RLC_I8B/ RL_SDIG
      DOUBLE PRECISION TOL
      IERR = 0
      IF (TRIM(RC_JOB) .NE. TRIM(RL_PRED)) THEN
        IERR = 35
        RETURN
      ENDIF
      IF (RC_NREC .NE. RL_NREC) THEN
        IERR = 36
        RETURN
      ENDIF
      IF (RC_NPHYS .NE. RL_NREC) THEN
        IERR = 36
        RETURN
      ENDIF
      IF (RC_NPHYS .NE. RL_NPHYSD) THEN
        IERR = 36
        RETURN
      ENDIF
      IF (RC_DIG .NE. RL_SDIG) THEN
        IERR = 37
        RETURN
      ENDIF
      IF (RC_BYTES .NE. RL_SBYTES) THEN
        IERR = 38
        RETURN
      ENDIF
      IF (TRIM(RC_DIR) .NE. TRIM(RSTDIR)) THEN
        IERR = 39
        RETURN
      ENDIF
      IF (TRIM(RC_PATH) .NE. TRIM(SNAPF)) THEN
        IERR = 39
        RETURN
      ENDIF
      IF (RC_STEP .NE. RL_WSTEP) THEN
        IERR = 40
        RETURN
      ENDIF
      IF (RC_STEP .NE. 1) THEN
        IERR = 40
        RETURN
      ENDIF
      IF (RC_INC .NE. RL_WINC) THEN
        IERR = 40
        RETURN
      ENDIF
      TOL = 1.0D-12 * MAX(1.D0, ABS(RL_WT1))
      IF (ABS(RC_T1 - RL_WT1) .GT. TOL) THEN
        IERR = 40
        RETURN
      ENDIF
      TOL = 1.0D-12 * MAX(1.D0, ABS(RL_WT2))
      IF (ABS(RC_T2 - RL_WT2) .GT. TOL) THEN
        IERR = 40
        RETURN
      ENDIF
      IF (RC_MRK .NE. RL_MRKB) THEN
        IERR = 61
        RETURN
      ENDIF
      RETURN
      END

      SUBROUTINE IRESTORE_STATE
C     RC03-D/F: authenticated restoration at LOP=4.  Fail-closed: every
C     deviation sets RL_FAIL and arms the UEL-side abort.  XIT is NOT
C     called here (the Abaqus 2024 subroutine reference states that
C     UEXTERNALDB must not call XIT).
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
      INTEGER RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB,
     1        RL_NEVAL, RL_LASTK, RL_SBYTES
      COMMON /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD,
     1        RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
      INTEGER RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1        RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      COMMON /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      DOUBLE PRECISION RL_WT1, RL_WT2
      COMMON /CB_RLC_T/ RL_WT1, RL_WT2
      CHARACTER*64 RL_JOB, RL_PRED
      CHARACTER*512 RL_PREDDIR
      COMMON /CB_RLC_C/ RL_JOB, RL_PRED, RL_PREDDIR
      INTEGER*8 RL_SDIG
      COMMON /CB_RLC_I8B/ RL_SDIG
      INTEGER IERR, L_OUTDIR
      CHARACTER*512 OUTDIR_STR, RSTDIR, RECF, SNAPF

      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      IF (TRIM(RL_PREDDIR) .EQ. 'SAME') THEN
        RSTDIR = TRIM(OUTDIR_STR(1:L_OUTDIR))
      ELSE
        RSTDIR = TRIM(RL_PREDDIR)
      ENDIF
      RECF  = TRIM(RSTDIR) // '/cb_hold_receipt_v2.manifest'
      SNAPF = TRIM(RSTDIR) // '/cb_committed_state_v2.bin'
      WRITE(7,*) 'A6-RESTORE: getoutdir=', TRIM(OUTDIR_STR(1:L_OUTDIR))
      WRITE(7,*) 'A6-RESTORE: resolved dir=', TRIM(RSTDIR)
      WRITE(7,*) 'A6-RESTORE: resolved receipt=', TRIM(RECF)
      WRITE(7,*) 'A6-RESTORE: resolved snapshot=', TRIM(SNAPF)
      CALL IREAD_RECEIPT(RECF, IERR)
      IF (IERR .NE. 0) THEN
        RL_FAIL  = IERR
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: receipt authentication failed, ',
     1             'code=', IERR
        RETURN
      ENDIF
      CALL IREAD_SNAPSHOT(SNAPF, IERR)
      IF (IERR .NE. 0) THEN
        RL_FAIL  = IERR
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: snapshot validation failed, code=',
     1             IERR
        RETURN
      ENDIF
      CALL IRCPT_CROSS(RSTDIR, SNAPF, IERR)
      IF (IERR .NE. 0) THEN
        RL_FAIL  = IERR
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: receipt/snapshot binding failed, ',
     1             'code=', IERR
        RETURN
      ENDIF
      RL_STAGE = 2
      RL_ARMED = 0
      WRITE(7, 91) RL_NREC, RL_WSTEP, RL_WINC, RL_WT2, RL_SDIG
   91 FORMAT('A6-RESTORE: accepted committed snapshot authenticated, ',
     1       'records=',I8,' step=',I4,' inc=',I6,' t=',E16.8,
     2       ' digest=',Z16)
      WRITE(7,*) 'A6-RESTORE: bound hold_job=', TRIM(RL_PRED),
     1           ' receipt=', TRIM(RECF)
      RETURN
      END
