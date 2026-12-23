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
C ======================================================================
C A6 V4 -- RC03 V4 CALLBACK / PUBLICATION / CONTROLLER-BINDING CLOSURE
C   NOT PRODUCTION.  NOT AUTHORISED FOR ANY SOLVER RUN (0 PBS).
C   supersedes: restart_variant_rc03/
C               f42_mixed_uel_restart_aware_rc03_v3.for
C               sha256 735722C8238E6904D14685A68C498A4C37AC5279734D9536
C                      DC92D161E84B03B1 (preserved unchanged)
C   operation :
C     A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4
C   review    : HND-C22R-ORCH51-20261215-001
C               ORCH51-A6-03, -05, -06, -07, -11
C   V4 changes (lifecycle and publication ONLY; NO constitutive change,
C   NO PROPS change, NO SVARS layout change, NO UMAT contract change,
C   NO threshold change):
C   RC03-V4-1 the LOP=0 initialisation callback is a FIRST PRODUCT of
C     process.  A duplicate LOP=0 sets RL_FAIL=56 and arms the abort and
C     does NOT call IZERO_STATE, does NOT reset RL_STAGE / RL_NREC /
C     RL_MAXIDX / RL_WSTEP / RL_WINC / RL_SNAPDONE, does not re-open the
C     energy CSV and does not re-authenticate the mode.
C   RC03-V4-2 the four energy arrays have a committed image
C     (SV_E_FRAC_C, SV_E_ELAS_C, SV_PSI_F_C, SV_PSI_E_C).  LOP=1 resets
C     the trial image from the committed image, LOP=2 commits it, and
C     the terminal snapshot writes the committed image only, so no
C     rejected increment can reach the published checkpoint.
C   RC03-V4-3 the execution-mode descriptor is v3
C     (cb_exec_mode_v3.txt + cb_exec_mode_v3.sha256) with the mandatory
C     controller bindings, cross-checked field by field against the
C     attempt-local authorisation cb_attempt_auth_v1.txt (+ .sha256),
C     and the snapshot and receipt are bound by full-file SHA-256.
C   RC03-V4-4 the receipt is written to cb_hold_receipt_v2.manifest.tmp,
C     authenticated, copied to the final name and authenticated again;
C     publication refuses if a receipt is already present.
C   RC03-V4-5 the unsigned 64-bit digests are printed with Z16.16.
C ======================================================================
C ======================================================================
C A6 EXP_V1 -- RC03 OPERATIVE DAMAGE OBSTACLE EXPERIMENTAL VARIANT
C   NOT PRODUCTION.  NOT AUTHORISED FOR ANY SOLVER RUN (0 PBS).
C   identity : RC03_OPERATIVE_DAMAGE_OBSTACLE_EXP_V1
C   derived from a SEPARATE COPY of
C              restart_variant_rc03_v4/
C              f42_mixed_uel_restart_aware_rc03_v4.for
C              sha256 92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E
C                      D5AF45CBE2F34F (preserved byte-exactly)
C              which itself derives from the frozen production UEL
C              f42_mixed_uel.for
C              sha256 CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4
C                      A8297469A83ACDD6 (preserved byte-exactly)
C   operation: METHOD_C_SHARED_OPERATIVE_IRREVERSIBILITY_EXPERIMENTAL_
C              CLOSURE_V1
C   review   : HND-C22R-ORCH57-20261215-001
C              ORCH57-F01, -F03, -F04, -F05, -F06, -F07, -F11
C
C   NO CONSTITUTIVE CHANGE.  NO PROPS CHANGE.  NO SVARS LAYOUT CHANGE.
C   NO UMAT CONTRACT CHANGE.  NO REGISTERED THRESHOLD CHANGE.  The
C   damage-driven phase equilibrium operator of the frozen formulation is
C   retained bit-for-bit; what is ADDED is an operative constraint on the
C   actual nodal phase unknowns and the committed-state payload that
C   carries it.
C
C   EXP_V1 CHANGES (all declared, all lifecycle / ABI):
C   EXP1  PERSISTENT GLOBALLY INDEXED NODAL DAMAGE OBSTACLE
C         D_LB_N(1..NNODE) lower obstacle and D_UB_N(1..NNODE) upper
C         bound (registered damage bound 1).  Loaded, authenticated and
C         digest-bound from cb_obstacle_v1.txt (+ .sha256) in GETOUTDIR.
C         Stored separately from the per-element diagnostics SVARS.
C   EXP2  CANONICAL GLOBAL PHASE-NODE IDENTITY
C         explicit local-to-global connectivity for Q4 (4 nodes) and T3
C         (3 nodes) carried by the obstacle artifact, bound to the
C         descriptor mesh_sha256 and to this source content anchor.
C   EXP3  CONSISTENT RESIDUAL / TANGENT TREATMENT
C         active (equality, exact row/column elimination) and
C         inactive/transition (C0-continuous semismooth quadratic
C         obstacle term) regimes, see IENFORCE.
C   EXP4  ACCEPTED-INCREMENT-ONLY COMMITMENT
C         the obstacle is updated only at an authenticated accepted
C         increment: D_lb_new = max(D_lb_committed, d_accepted).  Rejected
C         trials, cutbacks, repeated callbacks and repeated element
C         evaluations cannot increase committed damage or history.
C   EXP5  FAIL-CLOSED ADMISSIBILITY AND COVERAGE AUDIT
C         at every accepted increment the SOLVED nodal phase is audited
C         against both the lower obstacle and the upper bound 1 before
C         anything is committed; incomplete nodal coverage, incomplete
C         element coverage, inconsistent duplicate nodal contributions,
C         non-finite values and any violation above the declared
C         enforcement budget terminate the job.  There is NO silent
C         fallback to an unconstrained phase solve and no post-solve
C         clipping of diagnostics.
C   EXP6  NEW COMMITTED-STATE PAYLOAD
C         snapshot schema A6CBSTATE_v3 and receipt A6HOLD_RECEIPT v3
C         carry the committed nodal phase, the persistent obstacle, the
C         bound vector, the committed active set and the connectivity,
C         in addition to every v2 field.  v2 payloads are REFUSED.
C   EXP7  SHARED IRREVERSIBILITY ERROR BUDGET
C         one total budget <= 1.0e-7 split (declared, see the design
C         record): projection 4.0e-8, operative enforcement 3.0e-8,
C         serialization 1.0e-8, numerical evaluation 2.0e-8.
C         ENF_TOL = 3.0e-8 is the hard operative-enforcement gate.
C
C   The r5 penalty mechanism (f42_experimental_irreversible_uel.for,
C   sha256 E72E00D3...) is NOT adopted.  Its fitted mechanism is
C   replaced: see the source authentication record and IENFORCE.
C ======================================================================
      SUBROUTINE UEXTERNALDB(LOP,LRESTART,TIME,DTIME,KSTEP,KINC)
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER(N_CAPACITY=150000)
      PARAMETER(N_NODE_CAP=200000)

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
C ---- A6 V4 committed energy image ------------------------------------
      DOUBLE PRECISION SV_E_FRAC_C(N_CAPACITY)
      DOUBLE PRECISION SV_E_ELAS_C(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_F_C(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_E_C(N_CAPACITY)
      COMMON /CB_STATE_COMMIT/ SV_E_FRAC_C, SV_E_ELAS_C,
     1                        SV_PSI_F_C, SV_PSI_E_C
C ---- EXP_V1 persistent globally indexed nodal damage obstacle --------

      DOUBLE PRECISION D_LB_N(N_NODE_CAP), D_UB_N(N_NODE_CAP),
     1                 DN_C(N_NODE_CAP), DN_T(N_NODE_CAP),
     2                 REAC_N(N_NODE_CAP)
      COMMON /CB_OBS_D/ D_LB_N, D_UB_N, DN_C, DN_T, REAC_N
      INTEGER ACT_L(N_NODE_CAP), ACT_U(N_NODE_CAP),
     1        NCOV(N_NODE_CAP), NACC(N_NODE_CAP)
      COMMON /CB_OBS_I/ ACT_L, ACT_U, NCOV, NACC
      INTEGER CONN(N_CAPACITY,4), NNODE_E(N_CAPACITY),
     1        JTYPE_E(N_CAPACITY), EEVAL(N_CAPACITY)
      COMMON /CB_OBS_C/ CONN, NNODE_E, JTYPE_E, EEVAL
      DOUBLE PRECISION UN_E(N_CAPACITY,4), RF_E(N_CAPACITY,4)
      COMMON /CB_OBS_E/ UN_E, RF_E
      INTEGER OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM, OB_NSEEN,
     1        OB_NSEEN_E, OB_ATTEMPT
      COMMON /CB_OBS_F/ OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM,
     1        OB_NSEEN, OB_NSEEN_E, OB_ATTEMPT
      INTEGER*8 OB_DIG, OB_CONNDIG, OB_ARTDIG
      COMMON /CB_OBS_H/ OB_DIG, OB_CONNDIG, OB_ARTDIG
      DOUBLE PRECISION OB_VIO(4)
      COMMON /CB_OBS_V/ OB_VIO

C ======================================================================
C A6 RC-03 LIFECYCLE DISPATCH (replaces the frozen LOP=0/1/2/3 dispatch)
C stage 0  = not initialised
C stage 1  = authenticated FRESH lifecycle
C stage 2  = authenticated RESTORED lifecycle (RESTART mode)
C stage 3  = restoration in progress
C stage 10 = RESTART declared, awaiting a completed restoration
C ======================================================================
      IF (LOP .EQ. 0) THEN
C     V4-RC03-V4-1: the initialisation callback is a FIRST PRODUCT of
C     the process.  RL_MODEOK is set (to 1 or -1) by the first
C     IAUTH_MODE call, which only LOP=0 and LOP=4 can reach.  A second
C     LOP=0 in the same process is contradictory: it must not zero the
C     committed or trial state, must not reset the lifecycle counters
C     and the write bookkeeping, must not re-open the energy CSV and
C     must not re-authenticate the mode.
        IF (RL_MODEOK .NE. 0) THEN
          IF (RL_FAIL .EQ. 0) RL_FAIL = 56
          RL_ARMED = 1
          WRITE(7,*) 'A6-FATAL: duplicate initialisation callback ',
     1      'LOP=0 in an already initialised process, fail=', RL_FAIL,
     2      ' stage=', RL_STAGE
          RETURN
        ENDIF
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
          IF (IRCPT_PRESENT(0) .NE. 0) THEN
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
          IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) THEN
            RL_FAIL = 50
            RL_ARMED = 1
            RETURN
          ENDIF
          CSV_FULL_PATH = OUTDIR_STR(1:L_OUTDIR) //
     1                    '/uel_energy_balance.csv'
          OPEN(UNIT=105, FILE=TRIM(CSV_FULL_PATH),
     1         STATUS='UNKNOWN', ACTION='WRITE')
          WRITE(105, 10) 'Step,Increment,TotalTime,StepTime,' //
     1                   'E_elastic_kNmm,E_fracture_kNmm,E_total_kNmm'
C         EXP_V1: load and authenticate the persistent nodal obstacle.
          CALL ILOAD_OBSTACLE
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
C           V4-RC03-V4-2: the trial energy image is reset from the
C           accepted committed image at the start of every increment, so
C           a rejected increment can never leave a value behind.
            SV_E_FRAC(I) = SV_E_FRAC_C(I)
            SV_E_ELAS(I) = SV_E_ELAS_C(I)
            SV_PSI_F(I)  = SV_PSI_F_C(I)
            SV_PSI_E(I)  = SV_PSI_E_C(I)
          ENDDO
C         EXP_V1: reset the trial nodal image from the committed image.
C         The persistent lower obstacle is NOT rolled back.
          CALL ITRIAL_RESET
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
C         EXP_V5 Defect-B fix: audit and commit nodal obstacle BEFORE
C         mutating element committed state so any audit failure fails closed.
          CALL ICOMMIT_NODES(KSTEP, KINC)
          IF (RL_FAIL .NE. 0 .OR. RL_ARMED .NE. 0) RETURN
          DO I=1, N_CAPACITY
            SV_PHASE_COMMITTED(I) = SV_PHASE_TRIAL(I)
            DO KPT=1, 4
              SV_H_COMMITTED(I, KPT) = SV_H_TRIAL(I, KPT)
            ENDDO
C           V4-RC03-V4-2: the energy image is committed at exactly the
C           same accepted-increment boundary.
            SV_E_FRAC_C(I) = SV_E_FRAC(I)
            SV_E_ELAS_C(I) = SV_E_ELAS(I)
            SV_PSI_F_C(I)  = SV_PSI_F(I)
            SV_PSI_E_C(I)  = SV_PSI_E(I)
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
      PARAMETER(N_NODE_CAP=200000)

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
      DOUBLE PRECISION ULX(4), RLX(4), ALX(4,4)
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
      INTEGER RL_HINIT(N_CAPACITY)
      COMMON /CB_EXP5_INIT/ RL_HINIT
C ---- A6 RC-03 execution-mode / snapshot COMMON ----------------------
      INTEGER RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB,
     1        RL_NEVAL, RL_LASTK, RL_SBYTES
      COMMON /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD,
     1        RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
      CHARACTER*64 RL_JOB, RL_PRED
      CHARACTER*512 RL_PREDDIR
      COMMON /CB_RLC_C/ RL_JOB, RL_PRED, RL_PREDDIR
C ---- EXP_V1 persistent globally indexed nodal damage obstacle --------

      DOUBLE PRECISION D_LB_N(N_NODE_CAP), D_UB_N(N_NODE_CAP),
     1                 DN_C(N_NODE_CAP), DN_T(N_NODE_CAP),
     2                 REAC_N(N_NODE_CAP)
      COMMON /CB_OBS_D/ D_LB_N, D_UB_N, DN_C, DN_T, REAC_N
      INTEGER ACT_L(N_NODE_CAP), ACT_U(N_NODE_CAP),
     1        NCOV(N_NODE_CAP), NACC(N_NODE_CAP)
      COMMON /CB_OBS_I/ ACT_L, ACT_U, NCOV, NACC
      INTEGER CONN(N_CAPACITY,4), NNODE_E(N_CAPACITY),
     1        JTYPE_E(N_CAPACITY), EEVAL(N_CAPACITY)
      COMMON /CB_OBS_C/ CONN, NNODE_E, JTYPE_E, EEVAL
      DOUBLE PRECISION UN_E(N_CAPACITY,4), RF_E(N_CAPACITY,4)
      COMMON /CB_OBS_E/ UN_E, RF_E
      INTEGER OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM, OB_NSEEN,
     1        OB_NSEEN_E, OB_ATTEMPT
      COMMON /CB_OBS_F/ OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM,
     1        OB_NSEEN, OB_NSEEN_E, OB_ATTEMPT
      INTEGER*8 OB_DIG, OB_CONNDIG, OB_ARTDIG
      COMMON /CB_OBS_H/ OB_DIG, OB_CONNDIG, OB_ARTDIG
      DOUBLE PRECISION OB_VIO(4)
      COMMON /CB_OBS_V/ OB_VIO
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
C     EXP_V1: NO constitutively active phase evaluation is permitted
C     without an authenticated persistent nodal obstacle.  There is NO
C     silent fallback to the unconstrained phase solve.
      IF (JTYPE .EQ. 1 .OR. JTYPE .EQ. 3) THEN
        IF (OB_ACTIVE .NE. 1 .OR. OB_LOADED .NE. 1) THEN
          WRITE(7,*) 'A6-FATAL: EXP_V1 phase evaluation without an ',
     1      'authenticated nodal obstacle, JELEM=', JELEM
          CALL XIT
        ENDIF
      ENDIF
C     V4-RC03-V4-3: the mesh element count carried by the model
C     definition must equal the count bound in the descriptor.
      IF (RL_NPHYSD .GT. 0) THEN
        IF (N_PHYS .NE. RL_NPHYSD) THEN
          WRITE(7,*) 'A6-FATAL: physical element count mismatch ',
     1      'PROPS(6)=', N_PHYS, ' descriptor nphys=', RL_NPHYSD
          CALL XIT
        ENDIF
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
C     EXP_V5 Defect-C fix: initial SVARS history load gated per phase
C     element call (RL_HINIT==0), independent of JTYPE 2/4 call order.
      IF (RL_STAGE .EQ. 1 .AND. KSTEP .EQ. 1 .AND.
     1    KINC .LE. 1 .AND. RL_HINIT(PHYSIDX) .EQ. 0) THEN
        IF (JTYPE .EQ. 1) THEN
          DO KPT=1, 4
            SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(8+KPT)
            SV_H_TRIAL(PHYSIDX, KPT)     = SVARS(8+KPT)
          ENDDO
          RL_HINIT(PHYSIDX) = 1
        ELSE IF (JTYPE .EQ. 3) THEN
          DO KPT=1, 3
            SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(6+KPT)
            SV_H_TRIAL(PHYSIDX, KPT)     = SVARS(6+KPT)
          ENDDO
          RL_HINIT(PHYSIDX) = 1
        ENDIF
      ENDIF
C     Element-type ledger: recorded AFTER validation so that the check
C     always sees the restored (unmodified) record.
      RL_ETYPE(PHYSIDX) = IOR(RL_ETYPE(PHYSIDX), 2**(JTYPE-1))
      RL_LASTK = KSTEP


C     EXP_V1: the initial SVARS history load is in the one-time
C     RL_SEEN==0 block at the top of UEL (EXP18-HISTORY-LOAD-ONCE).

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

          HIST = SV_H_COMMITTED(PHYSIDX, KPT)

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

C       EXP_V1 operative nodal damage obstacle: exact active-set
C       elimination (active regime) / semismooth obstacle term
C       (inactive and transition regimes).  See IENFORCE.
        DO I=1, 4
          ULX(I) = U(I)
          RLX(I) = RHS(I,1)
        ENDDO
        DO I=1, 4
          DO J=1, 4
            ALX(I,J) = AMATRX(I,J)
          ENDDO
        ENDDO
        CALL IENFORCE(PHYSIDX, 4, ULX, RLX, ALX, KSTEP, KINC)
        DO I=1, 4
          RHS(I,1) = RLX(I)
        ENDDO
        DO I=1, 4
          DO J=1, 4
            AMATRX(I,J) = ALX(I,J)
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

        D_VAL = SV_PHASE_COMMITTED(PHYSIDX)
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

          HIST = SV_H_COMMITTED(PHYSIDX, KPT)
          IF (POS_M .GT. HIST) THEN
            HIST = POS_M
          ENDIF
          SV_H_TRIAL(PHYSIDX, KPT) = HIST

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

        HIST = SV_H_COMMITTED(PHYSIDX, 1)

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

C       EXP_V1 operative nodal damage obstacle (triangle).
        DO I=1, 3
          ULX(I) = U(I)
          RLX(I) = RHS(I,1)
        ENDDO
        DO I=1, 3
          DO J=1, 3
            ALX(I,J) = AMATRX(I,J)
          ENDDO
        ENDDO
        CALL IENFORCE(PHYSIDX, 3, ULX, RLX, ALX, KSTEP, KINC)
        DO I=1, 3
          RHS(I,1) = RLX(I)
        ENDDO
        DO I=1, 3
          DO J=1, 3
            AMATRX(I,J) = ALX(I,J)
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

        D_VAL = SV_PHASE_COMMITTED(PHYSIDX)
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

        HIST = SV_H_COMMITTED(PHYSIDX, 1)
        IF (POS_M .GT. HIST) THEN
          HIST = POS_M
        ENDIF
        SV_H_TRIAL(PHYSIDX, 1) = HIST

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
      PARAMETER (N_NODE_CAP=200000)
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
      DOUBLE PRECISION SV_E_FRAC_C(N_CAPACITY)
      DOUBLE PRECISION SV_E_ELAS_C(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_F_C(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_E_C(N_CAPACITY)
      COMMON /CB_STATE_COMMIT/ SV_E_FRAC_C, SV_E_ELAS_C,
     1                        SV_PSI_F_C, SV_PSI_E_C
C ---- EXP_V1 persistent globally indexed nodal damage obstacle --------

      DOUBLE PRECISION D_LB_N(N_NODE_CAP), D_UB_N(N_NODE_CAP),
     1                 DN_C(N_NODE_CAP), DN_T(N_NODE_CAP),
     2                 REAC_N(N_NODE_CAP)
      COMMON /CB_OBS_D/ D_LB_N, D_UB_N, DN_C, DN_T, REAC_N
      INTEGER ACT_L(N_NODE_CAP), ACT_U(N_NODE_CAP),
     1        NCOV(N_NODE_CAP), NACC(N_NODE_CAP)
      COMMON /CB_OBS_I/ ACT_L, ACT_U, NCOV, NACC
      INTEGER CONN(N_CAPACITY,4), NNODE_E(N_CAPACITY),
     1        JTYPE_E(N_CAPACITY), EEVAL(N_CAPACITY)
      COMMON /CB_OBS_C/ CONN, NNODE_E, JTYPE_E, EEVAL
      DOUBLE PRECISION UN_E(N_CAPACITY,4), RF_E(N_CAPACITY,4)
      COMMON /CB_OBS_E/ UN_E, RF_E
      INTEGER OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM, OB_NSEEN,
     1        OB_NSEEN_E, OB_ATTEMPT
      COMMON /CB_OBS_F/ OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM,
     1        OB_NSEEN, OB_NSEEN_E, OB_ATTEMPT
      INTEGER*8 OB_DIG, OB_CONNDIG, OB_ARTDIG
      COMMON /CB_OBS_H/ OB_DIG, OB_CONNDIG, OB_ARTDIG
      DOUBLE PRECISION OB_VIO(4)
      COMMON /CB_OBS_V/ OB_VIO
      INTEGER RL_SEEN(N_CAPACITY), RL_ETYPE(N_CAPACITY)
      COMMON /CB_RLC_I4/ RL_SEEN, RL_ETYPE
      INTEGER*8 RL_CDIG(N_CAPACITY), RL_CDIG_R(N_CAPACITY)
      COMMON /CB_RLC_I8/ RL_CDIG, RL_CDIG_R
      INTEGER RL_HINIT(N_CAPACITY)
      COMMON /CB_EXP5_INIT/ RL_HINIT
      INTEGER I, KPT
      DO I=1, N_CAPACITY
        SV_PHASE_COMMITTED(I) = 0.D0
        SV_PHASE_TRIAL(I)     = 0.D0
        SV_E_FRAC(I)          = 0.D0
        SV_E_ELAS(I)          = 0.D0
        SV_PSI_F(I)           = 0.D0
        SV_PSI_E(I)           = 0.D0
        SV_E_FRAC_C(I)        = 0.D0
        SV_E_ELAS_C(I)        = 0.D0
        SV_PSI_F_C(I)         = 0.D0
        SV_PSI_E_C(I)         = 0.D0
        DO KPT=1, 4
          SV_H_COMMITTED(I, KPT) = 0.D0
          SV_H_TRIAL(I, KPT)     = 0.D0
        ENDDO
        RL_SEEN(I)   = 0
        RL_ETYPE(I)  = 0
        RL_CDIG(I)   = 0
        RL_CDIG_R(I) = 0
        RL_HINIT(I)  = 0
      ENDDO
C     EXP_V1: deterministic initialisation of the obstacle state.
      DO I=1, N_NODE_CAP
        D_LB_N(I) = 0.D0
        D_UB_N(I) = 1.D0
        DN_C(I)   = 0.D0
        DN_T(I)   = 0.D0
        REAC_N(I) = 0.D0
        ACT_L(I)  = 0
        ACT_U(I)  = 0
        NCOV(I)   = 0
        NACC(I)   = 0
      ENDDO
      DO I=1, N_CAPACITY
        EEVAL(I)   = 0
        NNODE_E(I) = 0
        JTYPE_E(I) = 0
        CONN(I,1)  = 0
        CONN(I,2)  = 0
        CONN(I,3)  = 0
        CONN(I,4)  = 0
        DO KPT=1, 4
          UN_E(I, KPT) = 0.D0
          RF_E(I, KPT) = 0.D0
        ENDDO
      ENDDO
      OB_LOADED  = 0
      OB_ACTIVE  = 0
      OB_NNODE   = 0
      OB_NELEM   = 0
      OB_NSEEN   = 0
      OB_NSEEN_E = 0
      OB_ATTEMPT = 0
      OB_DIG     = 0
      OB_CONNDIG = 0
      OB_ARTDIG  = 0
      OB_VIO(1)  = 0.D0
      OB_VIO(2)  = 0.D0
      OB_VIO(3)  = 0.D0
      OB_VIO(4)  = 0.D0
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
      IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) THEN
        RL_MRKB = -1
        RETURN
      ENDIF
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
      LOGICAL LEXIST
      CHARACTER*512 OUTDIR_STR, FNAME
      IRCPT_PRESENT = -1
      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) RETURN
      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) //
     1        '/cb_hold_receipt_v3.manifest'
      LEXIST = .FALSE.
      IOS = -1
      INQUIRE(FILE=TRIM(FNAME), EXIST=LEXIST, IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IRCPT_PRESENT = -1
        RETURN
      ENDIF
      IF (LEXIST) THEN
        IRCPT_PRESENT = 1
      ELSE
        IRCPT_PRESENT = 0
      ENDIF
      RETURN
      END

      SUBROUTINE IAUTH_MODE
C     RC03-A / RC03-V4-3: authenticate the declared execution mode AND
C     every mandatory controller binding of the attempt.
C     Positional ASCII descriptor cb_exec_mode_v3.txt in GETOUTDIR,
C     bound to its own full-file digest file cb_exec_mode_v3.sha256:
C      1  A6EXECMODE v3
C      2  mode=FRESH | RESTART
C      3  job=<job name>
C      4  pred=<predecessor job name> | NONE
C      5  nphys=<physical element count>
C      6  pred_dir=SAME | NONE | <absolute predecessor directory>
C      7  campaign=<campaign identity>
C      8  operation=<operation identity>
C      9  uel_sha256=<64 upper-case hex>
C     10  uel_anchor_sha256=<64 upper-case hex>
C     11  deck_sha256=<64 upper-case hex>
C     12  mesh_sha256=<64 upper-case hex>
C     13  pred_reservation=<reservation id> | NONE
C     14  hold_step=<int>
C     15  hold_inc=<int>
C     16  snapshot_sha256=<64 upper-case hex> | NONE
C     17  receipt_sha256=<64 upper-case hex> | NONE
C     18  schema=A6CBSTATE_v2
C     19  marker_bytes=<int>
C     20  attempt=<attempt identity>
C     21  auth_sha256=<64 upper-case hex>
C     22  auth_digest_file=cb_attempt_auth_v1.sha256
C     Then the attempt-local authorisation cb_attempt_auth_v1.txt and
C     its own digest cb_attempt_auth_v1.sha256.
C     Failure codes: 51 missing/malformed/contradictory descriptor,
C     58 record-marker probe failed, 64 descriptor digest mismatch,
C     65 the descriptor does not name this UEL build, 66 marker_bytes
C     binding mismatch, 67 schema mismatch, 68 authorisation digest
C     mismatch, 69 authorisation binding mismatch.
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
C     ---- descriptor bindings -------------------------------------
      CHARACTER*64 D_CAMP, D_OPER, D_UEL, D_ANCH, D_DECK, D_MESH
      CHARACTER*64 D_RSV, D_SNAP, D_RCPT, D_SCHE, D_ATT, D_AUTH
      CHARACTER*64 D_ADIG
      COMMON /CB_RLCD/ D_CAMP, D_OPER, D_UEL, D_ANCH, D_DECK,
     1                 D_MESH, D_RSV, D_SNAP, D_RCPT, D_SCHE,
     2                 D_ATT, D_AUTH, D_ADIG
      INTEGER D_HSTEP, D_HINC, D_MRKB, D_BINDOK
      COMMON /CB_RLCD_I/ D_HSTEP, D_HINC, D_MRKB, D_BINDOK
C     V4-RC03-V4-3: the anchor is the SHA-256 of THIS source file with
C     the 64 hex digits assigned to A6_UEL_ANCHOR below replaced by 64
C     zeros.  It is therefore a content hash of the compiled source
C     and cannot be satisfied by any other build.
      CHARACTER*64 A6_UEL_ANCHOR
      INTEGER IOS, L_OUTDIR, IERR, ICHECK_HEX
      LOGICAL LEXIST
      CHARACTER*512 OUTDIR_STR, FNAME, SNAME, LINE
      CHARACTER*64 MV, HEX
      CALL IA6_ANCHOR(A6_UEL_ANCHOR)
      IF (RL_MODEOK .NE. 0) RETURN
      RL_MODEOK = -1
      D_BINDOK = 0
      D_CAMP = ' '
      D_OPER = ' '
      D_UEL  = ' '
      D_ANCH = ' '
      D_DECK = ' '
      D_MESH = ' '
      D_RSV  = ' '
      D_SNAP = ' '
      D_RCPT = ' '
      D_SCHE = ' '
      D_ATT  = ' '
      D_AUTH = ' '
      D_ADIG = ' '
      D_HSTEP = 0
      D_HINC  = 0
      D_MRKB  = 0
      CALL PROBE_MARKER
      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) THEN
        RL_MODE  = 3
        RL_FAIL  = 50
        RL_ARMED = 1
        WRITE(7,*) 'A6-FATAL: invalid GETOUTDIR length=', L_OUTDIR
        RETURN
      ENDIF
      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_exec_mode_v3.txt'
      LEXIST = .FALSE.
      INQUIRE(FILE=TRIM(FNAME), EXIST=LEXIST)
      IF (.NOT. LEXIST) THEN
        RL_MODE  = 3
        RL_FAIL  = 51
        RL_ARMED = 1
        WRITE(7,*) 'A6-MODE: descriptor missing (INQUIRE=.FALSE.)'
        WRITE(7,*) 'A6-MODE: resolved descriptor path=', TRIM(FNAME)
        RETURN
      ENDIF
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
      IF (TRIM(LINE) .NE. 'A6EXECMODE v3') GO TO 800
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
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:9) .NE. 'campaign=') GO TO 800
      D_CAMP = TRIM(ADJUSTL(LINE(10:512)))
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:10) .NE. 'operation=') GO TO 800
      D_OPER = TRIM(ADJUSTL(LINE(11:512)))
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:11) .NE. 'uel_sha256=') GO TO 800
      D_UEL = TRIM(ADJUSTL(LINE(12:512)))
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:18) .NE. 'uel_anchor_sha256=') GO TO 800
      D_ANCH = TRIM(ADJUSTL(LINE(19:512)))
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:12) .NE. 'deck_sha256=') GO TO 800
      D_DECK = TRIM(ADJUSTL(LINE(13:512)))
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:12) .NE. 'mesh_sha256=') GO TO 800
      D_MESH = TRIM(ADJUSTL(LINE(13:512)))
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:17) .NE. 'pred_reservation=') GO TO 800
      D_RSV = TRIM(ADJUSTL(LINE(18:512)))
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:10) .NE. 'hold_step=') GO TO 800
      READ(LINE(11:512), *, IOSTAT=IOS) D_HSTEP
      IF (IOS .NE. 0) GO TO 800
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:9) .NE. 'hold_inc=') GO TO 800
      READ(LINE(10:512), *, IOSTAT=IOS) D_HINC
      IF (IOS .NE. 0) GO TO 800
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:16) .NE. 'snapshot_sha256=') GO TO 800
      D_SNAP = TRIM(ADJUSTL(LINE(17:512)))
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:15) .NE. 'receipt_sha256=') GO TO 800
      D_RCPT = TRIM(ADJUSTL(LINE(16:512)))
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:7) .NE. 'schema=') GO TO 800
      D_SCHE = TRIM(ADJUSTL(LINE(8:512)))
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:13) .NE. 'marker_bytes=') GO TO 800
      READ(LINE(14:512), *, IOSTAT=IOS) D_MRKB
      IF (IOS .NE. 0) GO TO 800
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:8) .NE. 'attempt=') GO TO 800
      D_ATT = TRIM(ADJUSTL(LINE(9:512)))
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:12) .NE. 'auth_sha256=') GO TO 800
      D_AUTH = TRIM(ADJUSTL(LINE(13:512)))
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 800
      IF (LINE(1:17) .NE. 'auth_digest_file=') GO TO 800
      D_ADIG = TRIM(ADJUSTL(LINE(18:512)))
      CLOSE(94)
C     ---- structural and cross-field consistency ------------------
      IF (LEN(TRIM(D_CAMP)) .LT. 1) GO TO 800
      IF (LEN(TRIM(D_OPER)) .LT. 1) GO TO 800
      IF (LEN(TRIM(D_ATT))  .LT. 1) GO TO 800
      IF (ICHECK_HEX(D_UEL)  .NE. 1) GO TO 800
      IF (ICHECK_HEX(D_ANCH) .NE. 1) GO TO 800
      IF (ICHECK_HEX(D_DECK) .NE. 1) GO TO 800
      IF (ICHECK_HEX(D_MESH) .NE. 1) GO TO 800
      IF (ICHECK_HEX(D_AUTH) .NE. 1) GO TO 800
      IF (D_ADIG .NE. 'cb_attempt_auth_v1.sha256') GO TO 800
      IF (RL_MODE .EQ. 1) THEN
        IF (RL_PRED .NE. 'NONE') GO TO 800
        IF (RL_PREDDIR .NE. 'NONE') GO TO 800
        IF (D_RSV .NE. 'NONE') GO TO 800
        IF (D_HSTEP .NE. 0 .OR. D_HINC .NE. 0) GO TO 800
        IF (D_SNAP .NE. 'NONE') GO TO 800
        IF (D_RCPT .NE. 'NONE') GO TO 800
      ELSE
        IF (RL_PRED .EQ. 'NONE') GO TO 800
        IF (LEN(TRIM(RL_PRED)) .LT. 1) GO TO 800
        IF (LEN(TRIM(RL_PREDDIR)) .LT. 1) GO TO 800
        IF (D_RSV .EQ. 'NONE') GO TO 800
        IF (D_HSTEP .LT. 1 .OR. D_HINC .LT. 1) GO TO 800
        IF (ICHECK_HEX(D_SNAP) .NE. 1) GO TO 800
        IF (ICHECK_HEX(D_RCPT) .NE. 1) GO TO 800
      ENDIF
C     ---- snapshot schema identity --------------------------------
      IF (D_SCHE .NE. 'A6CBSTATE_v3') THEN
        RL_MODE  = 3
        RL_FAIL  = 67
        RL_ARMED = 1
        WRITE(7,*) 'A6-MODE: snapshot schema identity not supported:',
     1             TRIM(D_SCHE)
        RETURN
      ENDIF
C     ---- compiler record-marker format ---------------------------
      IF (RL_MRKB .NE. 4 .AND. RL_MRKB .NE. 8) THEN
        RL_MODE  = 3
        RL_FAIL  = 58
        RL_ARMED = 1
        WRITE(7,*) 'A6-MODE: sequential-unformatted marker probe ',
     1             'failed; the build format is not usable'
        RETURN
      ENDIF
      IF (D_MRKB .NE. RL_MRKB) THEN
        RL_MODE  = 3
        RL_FAIL  = 66
        RL_ARMED = 1
        WRITE(7,*) 'A6-MODE: marker_bytes binding mismatch, declared=',
     1             D_MRKB, ' measured=', RL_MRKB
        RETURN
      ENDIF
C     ---- the descriptor must name THIS build ---------------------
      IF (D_ANCH .NE. A6_UEL_ANCHOR) THEN
        RL_MODE  = 3
        RL_FAIL  = 65
        RL_ARMED = 1
        WRITE(7,*) 'A6-MODE: descriptor does not name this UEL build'
        RETURN
      ENDIF
C     ---- descriptor full-file digest -----------------------------
      CALL ISHA256_FILE(TRIM(FNAME), HEX, IERR)
      IF (IERR .NE. 0) THEN
        RL_MODE  = 3
        RL_FAIL  = 64
        RL_ARMED = 1
        WRITE(7,*) 'A6-MODE: descriptor could not be hashed, IERR=',
     1             IERR
        RETURN
      ENDIF
      SNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_exec_mode_v3.sha256'
      CALL IREAD_HEXFILE(TRIM(SNAME), MV, IERR)
      IF (IERR .NE. 0) THEN
        RL_MODE  = 3
        RL_FAIL  = 64
        RL_ARMED = 1
        WRITE(7,*) 'A6-MODE: descriptor digest file unusable, IERR=',
     1             IERR, ' path=', TRIM(SNAME)
        RETURN
      ENDIF
      IF (MV .NE. HEX) THEN
        RL_MODE  = 3
        RL_FAIL  = 64
        RL_ARMED = 1
        WRITE(7,*) 'A6-MODE: descriptor digest mismatch, declared=',
     1             TRIM(MV), ' actual=', TRIM(HEX)
        RETURN
      ENDIF
C     ---- attempt-local controller authorisation -------------------
      SNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_attempt_auth_v1.txt'
      CALL ISHA256_FILE(TRIM(SNAME), HEX, IERR)
      IF (IERR .NE. 0) THEN
        RL_MODE  = 3
        RL_FAIL  = 68
        RL_ARMED = 1
        WRITE(7,*) 'A6-MODE: attempt authorisation missing, IERR=',
     1             IERR
        RETURN
      ENDIF
      IF (HEX .NE. D_AUTH) THEN
        RL_MODE  = 3
        RL_FAIL  = 68
        RL_ARMED = 1
        WRITE(7,*) 'A6-MODE: attempt authorisation digest mismatch'
        RETURN
      ENDIF
      SNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) //
     1        '/cb_attempt_auth_v1.sha256'
      CALL IREAD_HEXFILE(TRIM(SNAME), MV, IERR)
      IF (IERR .NE. 0 .OR. MV .NE. HEX) THEN
        RL_MODE  = 3
        RL_FAIL  = 68
        RL_ARMED = 1
        WRITE(7,*) 'A6-MODE: attempt authorisation digest file ',
     1             'unusable, IERR=', IERR
        RETURN
      ENDIF
C     ---- authorisation bindings must agree with the descriptor ---
      CALL IAUTH_SCAN(OUTDIR_STR, L_OUTDIR, IERR)
      IF (IERR .NE. 0) THEN
        RL_MODE  = 3
        RL_FAIL  = 69
        RL_ARMED = 1
        WRITE(7,*) 'A6-MODE: attempt authorisation does not bind the ',
     1             'declared descriptor, IERR=', IERR
        RETURN
      ENDIF
      D_BINDOK = 1
      RL_MODEOK = 1
      WRITE(7,*) 'A6-MODE: authenticated mode=', RL_MODE,
     1           ' job=', TRIM(RL_JOB), ' pred=', TRIM(RL_PRED),
     2           ' nphys=', RL_NPHYSD, ' mrk=', RL_MRKB
      WRITE(7,*) 'A6-MODE: uel=', TRIM(D_UEL), ' anchor=', TRIM(D_ANCH)
      WRITE(7,*) 'A6-MODE: campaign=', TRIM(D_CAMP), ' attempt=',
     1           TRIM(D_ATT)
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

      SUBROUTINE IAUTH_SCAN(OUTDIR_STR, L_OUTDIR, IERR)
C     RC03-V4-3: cross-check the attempt-local controller authorisation
C     cb_attempt_auth_v1.txt against the declared descriptor bindings.
C     Every line must match the descriptor field it binds.
      INCLUDE 'ABA_PARAM.INC'
      CHARACTER*512 OUTDIR_STR
      INTEGER L_OUTDIR, IERR
      INTEGER RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1        RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      COMMON /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      CHARACTER*64 RL_JOB, RL_PRED
      CHARACTER*512 RL_PREDDIR
      COMMON /CB_RLC_C/ RL_JOB, RL_PRED, RL_PREDDIR
      CHARACTER*64 D_CAMP, D_OPER, D_UEL, D_ANCH, D_DECK, D_MESH
      CHARACTER*64 D_RSV, D_SNAP, D_RCPT, D_SCHE, D_ATT, D_AUTH
      CHARACTER*64 D_ADIG
      COMMON /CB_RLCD/ D_CAMP, D_OPER, D_UEL, D_ANCH, D_DECK,
     1                 D_MESH, D_RSV, D_SNAP, D_RCPT, D_SCHE,
     2                 D_ATT, D_AUTH, D_ADIG
      INTEGER D_HSTEP, D_HINC, D_MRKB, D_BINDOK
      COMMON /CB_RLCD_I/ D_HSTEP, D_HINC, D_MRKB, D_BINDOK
      INTEGER RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB,
     1        RL_NEVAL, RL_LASTK, RL_SBYTES
      COMMON /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD,
     1        RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
      CHARACTER*512 FNAME, LINE
      CHARACTER*64 IT
      INTEGER IOS, ICHECK_HEX
      LOGICAL LEXIST
      IERR = 0
      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_attempt_auth_v1.txt'
      LEXIST = .FALSE.
      INQUIRE(FILE=TRIM(FNAME), EXIST=LEXIST)
      IF (.NOT. LEXIST) THEN
        IERR = 1
        RETURN
      ENDIF
      OPEN(UNIT=94, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ',
     1     IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 1
        RETURN
      ENDIF
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(LINE) .NE. 'A6ATTEMPTAUTH v1') GO TO 890
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (LINE(1:8) .NE. 'auth_id=') GO TO 890
      IF (LEN(TRIM(LINE(9:512))) .LT. 1) GO TO 890
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(ADJUSTL(LINE)) .NE. 'attempt='//TRIM(D_ATT)) GO TO 890
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(ADJUSTL(LINE)) .NE. 'campaign='//TRIM(D_CAMP)) GO TO 890
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(ADJUSTL(LINE)) .NE. 'operation='//TRIM(D_OPER)) GO TO 890
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(ADJUSTL(LINE)) .NE. 'job='//TRIM(RL_JOB)) GO TO 890
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(ADJUSTL(LINE)) .NE. 'pred='//TRIM(RL_PRED)) GO TO 890
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(ADJUSTL(LINE)) .NE. 'pred_reservation='//TRIM(D_RSV))
     1  GO TO 890
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(ADJUSTL(LINE)) .NE. 'uel_sha256='//TRIM(D_UEL))
     1  GO TO 890
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(ADJUSTL(LINE)) .NE.
     1    'uel_anchor_sha256='//TRIM(D_ANCH)) GO TO 890
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(ADJUSTL(LINE)) .NE. 'deck_sha256='//TRIM(D_DECK))
     1  GO TO 890
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(ADJUSTL(LINE)) .NE. 'mesh_sha256='//TRIM(D_MESH))
     1  GO TO 890
      CALL IFMTINT(D_HSTEP, IT)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(ADJUSTL(LINE)) .NE. 'hold_step='//TRIM(IT)) GO TO 890
      CALL IFMTINT(D_HINC, IT)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(ADJUSTL(LINE)) .NE. 'hold_inc='//TRIM(IT)) GO TO 890
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(ADJUSTL(LINE)) .NE. 'snapshot_sha256='//TRIM(D_SNAP))
     1  GO TO 890
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(ADJUSTL(LINE)) .NE. 'receipt_sha256='//TRIM(D_RCPT))
     1  GO TO 890
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(ADJUSTL(LINE)) .NE. 'schema='//TRIM(D_SCHE))
     1  GO TO 890
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (RL_MODE .EQ. 1) THEN
        IF (TRIM(ADJUSTL(LINE)) .NE. 'mode=FRESH') GO TO 890
      ELSE
        IF (TRIM(ADJUSTL(LINE)) .NE. 'mode=RESTART') GO TO 890
      ENDIF
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 890
      IF (TRIM(LINE) .NE. 'ENDOFAUTH') GO TO 890
      CLOSE(94)
      IERR = 0
      RETURN
  890 CONTINUE
      CLOSE(94)
      IERR = 2
      RETURN
      END

      SUBROUTINE IFMTINT(N, S)
      INTEGER N
      CHARACTER*(*) S
      CHARACTER*24 T
      WRITE(T,'(I24)') N
      S = TRIM(ADJUSTL(T))
      RETURN
      END

      SUBROUTINE IUPPER(S)
      CHARACTER*(*) S
      INTEGER I, IC
      DO I=1,LEN(S)
        IC = ICHAR(S(I:I))
        IF (IC .GE. 97 .AND. IC .LE. 122) S(I:I) = CHAR(IC-32)
      ENDDO
      RETURN
      END

      INTEGER FUNCTION ICHECK_HEX(S)
      CHARACTER*(*) S
      INTEGER I, N, IC
      ICHECK_HEX = 0
      N = LEN(TRIM(S))
      IF (N .NE. 64) RETURN
      DO I=1,N
        IC = ICHAR(S(I:I))
        IF (IC .GE. 48 .AND. IC .LE. 57) GO TO 10
        IF (IC .GE. 65 .AND. IC .LE. 70) GO TO 10
        RETURN
   10   CONTINUE
      ENDDO
      ICHECK_HEX = 1
      RETURN
      END

      SUBROUTINE IREAD_HEXFILE(F, HEX, IERR)
      CHARACTER*(*) F
      CHARACTER*64 HEX
      INTEGER IERR
      CHARACTER*512 LINE
      INTEGER IOS
      LOGICAL LEXIST
      HEX = ' '
      IERR = 0
      LEXIST = .FALSE.
      INQUIRE(FILE=TRIM(F), EXIST=LEXIST)
      IF (.NOT. LEXIST) THEN
        IERR = 1
        RETURN
      ENDIF
      OPEN(UNIT=97, FILE=TRIM(F), STATUS='OLD', ACTION='READ',
     1     IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 1
        RETURN
      ENDIF
      READ(97,'(A)',IOSTAT=IOS) LINE
      CLOSE(97)
      IF (IOS .NE. 0) THEN
        IERR = 2
        RETURN
      ENDIF
      IF (LEN(TRIM(ADJUSTL(LINE))) .NE. 64) THEN
        IERR = 3
        RETURN
      ENDIF
      HEX = TRIM(ADJUSTL(LINE))
      CALL IUPPER(HEX)
      RETURN
      END

      SUBROUTINE ICOPY_TEXT(SRC, DST, IERR)
C     RC03-V4-4: line-by-line ASCII copy used to move a fully validated
C     temporary receipt to its final publication name.  The source is
C     deleted on success.
      INCLUDE 'ABA_PARAM.INC'
      CHARACTER*(*) SRC, DST
      INTEGER IERR
      LOGICAL LEXIST
      CHARACTER*512 LINE
      INTEGER IOS, IV
      IERR = 0
      LEXIST = .FALSE.
      INQUIRE(FILE=TRIM(SRC), EXIST=LEXIST)
      IF (.NOT. LEXIST) THEN
        IERR = 1
        RETURN
      ENDIF
      OPEN(UNIT=97, FILE=TRIM(SRC), STATUS='OLD', ACTION='READ',
     1     IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 1
        RETURN
      ENDIF
      OPEN(UNIT=98, FILE=TRIM(DST), STATUS='REPLACE', ACTION='WRITE',
     1     IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 2
        CLOSE(97)
        RETURN
      ENDIF
   10 CONTINUE
      READ(97,'(A)',END=20,ERR=25,IOSTAT=IOS) LINE
      IF (IOS .EQ. 0) THEN
        WRITE(98,'(A)') TRIM(LINE)
        GO TO 10
      ENDIF
   20 CONTINUE
      CLOSE(97)
      CLOSE(98)
      OPEN(UNIT=97, FILE=TRIM(SRC), STATUS='OLD', ACTION='READ',
     1     IOSTAT=IV)
      IF (IV .EQ. 0) CLOSE(97, STATUS='DELETE')
      RETURN
   25 CONTINUE
      IERR = 3
      CLOSE(97)
      CLOSE(98)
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
C ======================================================================
C A6 EXP_V1 accepted-terminal-state snapshot (v3, sequential unformatted)
C   rec  1  header  : A6CBSTATE_v3, 3, NNODE, NREC, MAXIDX, STEP, INC,
C                     MRK, NPHYSD, T_STEP, T_TOTAL, HOLD_JOB,
C                     OBSTACLE_DIGEST, CONNECTIVITY_DIGEST,
C                     OBSTACLE_ARTIFACT_DIGEST
C   rec  2  H       : ((SV_H_COMMITTED(I,KPT), I=1,NREC), KPT=1,4)
C   rec  3  d       : (SV_PHASE_COMMITTED(I), I=1,NREC)
C   rec  4  E_frac  : (SV_E_FRAC_C(I), I=1,NREC)
C   rec  5  E_elas  : (SV_E_ELAS_C(I), I=1,NREC)
C   rec  6  psi_f   : (SV_PSI_F_C(I), I=1,NREC)
C   rec  7  psi_e   : (SV_PSI_E_C(I), I=1,NREC)
C   rec  8  element identity  : (I, I=1,NREC)
C   rec  9  element type mask : (RL_ETYPE(I), I=1,NREC)
C  rec 10  mesh digest       : (RL_CDIG(I), I=1,NREC)
C  rec 11  COMMITTED NODAL PHASE  : (DN_C(I), I=1,NNODE)
C  rec 12  PERSISTENT OBSTACLE    : (D_LB_N(I), I=1,NNODE)
C  rec 13  REGISTERED UPPER BOUND : (D_UB_N(I), I=1,NNODE)
C  rec 14  committed active set   : (ACT_L(I), I=1,NNODE)
C  rec 15  committed active set   : (ACT_U(I), I=1,NNODE)
C  rec 16  LOCAL-TO-GLOBAL CONNECTIVITY
C          : ((CONN(I,KPT), I=1,NREC), KPT=1,4)
C  rec 17  PHASE ELEMENT TYPE     : (JTYPE_E(I), I=1,NREC)
C  rec 18  trailer : A6CBSTATE_v3END, NREC, DIGEST, NEVAL, OB_DIG
C   expected file bytes = 192 + 108*NELEM + 32*NNODE + 36*MRK
C ======================================================================
      SUBROUTINE IWRITE_SNAPSHOT
C     RC03-E / EXP_V1: publish the ACCEPTED COMMITTED terminal state.
C     Only committed images are written - never trial state, never SVARS.
C     The payload is re-read and re-validated BEFORE the receipt manifest
C     is written.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
      PARAMETER (N_NODE_CAP=200000)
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
      DOUBLE PRECISION SV_E_FRAC_C(N_CAPACITY)
      DOUBLE PRECISION SV_E_ELAS_C(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_F_C(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_E_C(N_CAPACITY)
      COMMON /CB_STATE_COMMIT/ SV_E_FRAC_C, SV_E_ELAS_C,
     1                        SV_PSI_F_C, SV_PSI_E_C

      DOUBLE PRECISION D_LB_N(N_NODE_CAP), D_UB_N(N_NODE_CAP),
     1                 DN_C(N_NODE_CAP), DN_T(N_NODE_CAP),
     2                 REAC_N(N_NODE_CAP)
      COMMON /CB_OBS_D/ D_LB_N, D_UB_N, DN_C, DN_T, REAC_N
      INTEGER ACT_L(N_NODE_CAP), ACT_U(N_NODE_CAP),
     1        NCOV(N_NODE_CAP), NACC(N_NODE_CAP)
      COMMON /CB_OBS_I/ ACT_L, ACT_U, NCOV, NACC
      INTEGER CONN(N_CAPACITY,4), NNODE_E(N_CAPACITY),
     1        JTYPE_E(N_CAPACITY), EEVAL(N_CAPACITY)
      COMMON /CB_OBS_C/ CONN, NNODE_E, JTYPE_E, EEVAL
      DOUBLE PRECISION UN_E(N_CAPACITY,4), RF_E(N_CAPACITY,4)
      COMMON /CB_OBS_E/ UN_E, RF_E
      INTEGER OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM, OB_NSEEN,
     1        OB_NSEEN_E, OB_ATTEMPT
      COMMON /CB_OBS_F/ OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM,
     1        OB_NSEEN, OB_NSEEN_E, OB_ATTEMPT
      INTEGER*8 OB_DIG, OB_CONNDIG, OB_ARTDIG
      COMMON /CB_OBS_H/ OB_DIG, OB_CONNDIG, OB_ARTDIG
      DOUBLE PRECISION OB_VIO(4)
      COMMON /CB_OBS_V/ OB_VIO
      INTEGER I, KPT, MAXI, IOS, L_OUTDIR, NSZ, NEVAL, NEXP, IERR
      INTEGER*8 IH, IH2, IH3, IMIX8, IB
      DOUBLE PRECISION DV
      EQUIVALENCE (DV, IB)
      CHARACTER*16 MAGIC, MAGIC2
      CHARACTER*512 OUTDIR_STR, FNAME, SNAPF, RECF, RECT

      IF (RL_STAGE .NE. 1) RETURN
      IF (RL_MODE .NE. 1) THEN
        WRITE(7,*) 'A6-SNAPSHOT: not a FRESH lifecycle; no snapshot'
        RETURN
      ENDIF
      IF (RL_SNAPDONE .NE. 0) THEN
        WRITE(7,*) 'A6-SNAPSHOT: already published; refusing rewrite'
        RETURN
      ENDIF
      IF (IRCPT_PRESENT(0) .NE. 0) THEN
        RL_FAIL  = 57
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: a receipt manifest is already ',
     1    'present; refusing to overwrite the publication token'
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
C     ---- EXP_V1: the committed nodal payload must be complete -------
      IF (OB_ACTIVE .NE. 1 .OR. OB_LOADED .NE. 1) THEN
        RL_FAIL  = 91
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: no authenticated nodal obstacle to ',
     1    'publish'
        RETURN
      ENDIF
      IF (OB_NNODE .LT. 1) THEN
        RL_FAIL  = 91
        RL_ARMED = 1
        RETURN
      ENDIF
      IF (OB_NSEEN .NE. OB_NNODE .OR. OB_NSEEN_E .NE. OB_NELEM) THEN
        RL_FAIL  = 92
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: incomplete accepted nodal coverage, ',
     1    'nseen=', OB_NSEEN, ' nnode=', OB_NNODE, ' eseen=',
     2    OB_NSEEN_E, ' nelem=', OB_NELEM
        RETURN
      ENDIF
C     ---- canonical nodal payload digest ----------------------------
      IH2 = 0
      IH2 = IMIX8(IH2, INT(4321,8))
      IH2 = IMIX8(IH2, INT(OB_NNODE,8))
      IH2 = IMIX8(IH2, INT(OB_NELEM,8))
      DO I=1, OB_NNODE
        DV = DN_C(I)
        IH2 = IMIX8(IH2, IB)
        DV = D_LB_N(I)
        IH2 = IMIX8(IH2, IB)
        DV = D_UB_N(I)
        IH2 = IMIX8(IH2, IB)
        IH2 = IMIX8(IH2, INT(ACT_L(I),8))
        IH2 = IMIX8(IH2, INT(ACT_U(I),8))
        IH2 = IMIX8(IH2, INT(I,8))
      ENDDO
C     ---- connectivity digest --------------------------------------
      IH3 = 0
      IH3 = IMIX8(IH3, INT(7654,8))
      IH3 = IMIX8(IH3, INT(OB_NELEM,8))
      DO I=1, OB_NELEM
        IH3 = IMIX8(IH3, INT(JTYPE_E(I),8))
        IH3 = IMIX8(IH3, INT(NNODE_E(I),8))
        DO KPT=1, 4
          IH3 = IMIX8(IH3, INT(CONN(I,KPT),8))
        ENDDO
      ENDDO
C     ---- value digest over the ACCEPTED COMMITTED image only ------
      IH = 0
      IH = IMIX8(IH, INT(12347,8))
      IH = IMIX8(IH, INT(MAXI,8))
      IH = IMIX8(IH, INT(OB_NNODE,8))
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
        DV = SV_E_FRAC_C(I)
        IH = IMIX8(IH, IB)
        DV = SV_E_ELAS_C(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_F_C(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_E_C(I)
        IH = IMIX8(IH, IB)
      ENDDO
      DO I=1, MAXI
        IH = IMIX8(IH, INT(RL_ETYPE(I),8))
        IH = IMIX8(IH, RL_CDIG(I))
        IH = IMIX8(IH, INT(I,8))
        IH = IMIX8(IH, INT(JTYPE_E(I),8))
      ENDDO
      IH = IMIX8(IH, IH2)
      IH = IMIX8(IH, IH3)
      IH = IMIX8(IH, OB_ARTDIG)
      OB_DIG = IH2
      OB_CONNDIG = IH3

      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) THEN
        RL_FAIL = 58
        RL_ARMED = 1
        RETURN
      ENDIF
      SNAPF = TRIM(OUTDIR_STR(1:L_OUTDIR)) //
     1        '/cb_committed_state_v3.bin'
      FNAME = TRIM(SNAPF)
      MAGIC  = 'A6CBSTATE_v3'
      MAGIC2 = 'A6CBSTATE_v3END'
      OPEN(UNIT=93, FILE=TRIM(FNAME), FORM='UNFORMATTED',
     1     STATUS='REPLACE', ACTION='WRITE', IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        RL_FAIL  = 43
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: open failed, IOSTAT=', IOS
        RETURN
      ENDIF
      WRITE(93) MAGIC, 3, OB_NNODE, MAXI, MAXI, RL_WSTEP, RL_WINC,
     1          RL_MRKB, RL_NPHYSD, RL_WT1, RL_WT2, RL_JOB,
     2          IH2, IH3, OB_ARTDIG
      WRITE(93) ((SV_H_COMMITTED(I,KPT), I=1,MAXI), KPT=1,4)
      WRITE(93) (SV_PHASE_COMMITTED(I), I=1,MAXI)
      WRITE(93) (SV_E_FRAC_C(I), I=1,MAXI)
      WRITE(93) (SV_E_ELAS_C(I), I=1,MAXI)
      WRITE(93) (SV_PSI_F_C(I), I=1,MAXI)
      WRITE(93) (SV_PSI_E_C(I), I=1,MAXI)
      WRITE(93) (I, I=1,MAXI)
      WRITE(93) (RL_ETYPE(I), I=1,MAXI)
      WRITE(93) (RL_CDIG(I), I=1,MAXI)
      WRITE(93) (DN_C(I), I=1,OB_NNODE)
      WRITE(93) (D_LB_N(I), I=1,OB_NNODE)
      WRITE(93) (D_UB_N(I), I=1,OB_NNODE)
      WRITE(93) (ACT_L(I), I=1,OB_NNODE)
      WRITE(93) (ACT_U(I), I=1,OB_NNODE)
      WRITE(93) ((CONN(I,KPT), I=1,MAXI), KPT=1,4)
      WRITE(93) (JTYPE_E(I), I=1,MAXI)
      WRITE(93) MAGIC2, MAXI, IH, NEVAL, IH2
      CLOSE(93)

C     ---- full-file byte accounting ---------------------------------
      INQUIRE(FILE=TRIM(FNAME), SIZE=NSZ, IOSTAT=IOS)
      NEXP = 192 + 108*MAXI + 32*OB_NNODE + 36*RL_MRKB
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
     1       '/cb_hold_receipt_v3.manifest'
      RECT = TRIM(RECF) // '.tmp'
      CALL IWRITE_RECEIPT(RECT, IH, MAXI, NSZ)
      IF (RL_FAIL .NE. 0) RETURN
      CALL IREAD_RECEIPT(RECT, IERR)
      IF (IERR .NE. 0) THEN
        RL_FAIL  = 62
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: temporary receipt failed ',
     1    'self-authentication, code=', IERR
        RETURN
      ENDIF
      CALL ICOPY_TEXT(RECT, RECF, IERR)
      IF (IERR .NE. 0) THEN
        RL_FAIL  = 63
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: receipt publication copy failed, ',
     1    'code=', IERR
        RETURN
      ENDIF
      CALL IREAD_RECEIPT(RECF, IERR)
      IF (IERR .NE. 0) THEN
        RL_FAIL  = 63
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: final receipt failed ',
     1    're-authentication, code=', IERR
        RETURN
      ENDIF
      RL_SNAPDONE = 1
      RL_NWRITE   = RL_NWRITE + 1
      RL_SDIG     = IH
      RL_SBYTES   = NSZ
      RL_NEVAL    = NEVAL
      WRITE(7, 90) MAXI, RL_WSTEP, RL_WINC, IH
   90 FORMAT('A6-SNAPSHOT: wrote accepted committed state records=',I8,
     1       ' step=',I4,' inc=',I6,' digest=',Z16.16)
      WRITE(7, 91) NSZ, RL_MRKB, OB_NNODE, IH2
   91 FORMAT('A6-SNAPSHOT: published bytes=',I12,' marker_bytes=',I4,
     1       ' nnode=',I8,' obstacle_digest=',Z16.16)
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
C     EXP_V1 / RC03-E: the immutable, finalised, self-digested ASCII
C     receipt manifest, version 3.  It additionally binds the committed
C     nodal inventory size, the committed nodal obstacle digest and the
C     digest of the obstacle artifact the payload was built from.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
      PARAMETER (N_NODE_CAP=200000)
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

      DOUBLE PRECISION D_LB_N(N_NODE_CAP), D_UB_N(N_NODE_CAP),
     1                 DN_C(N_NODE_CAP), DN_T(N_NODE_CAP),
     2                 REAC_N(N_NODE_CAP)
      COMMON /CB_OBS_D/ D_LB_N, D_UB_N, DN_C, DN_T, REAC_N
      INTEGER ACT_L(N_NODE_CAP), ACT_U(N_NODE_CAP),
     1        NCOV(N_NODE_CAP), NACC(N_NODE_CAP)
      COMMON /CB_OBS_I/ ACT_L, ACT_U, NCOV, NACC
      INTEGER CONN(N_CAPACITY,4), NNODE_E(N_CAPACITY),
     1        JTYPE_E(N_CAPACITY), EEVAL(N_CAPACITY)
      COMMON /CB_OBS_C/ CONN, NNODE_E, JTYPE_E, EEVAL
      DOUBLE PRECISION UN_E(N_CAPACITY,4), RF_E(N_CAPACITY,4)
      COMMON /CB_OBS_E/ UN_E, RF_E
      INTEGER OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM, OB_NSEEN,
     1        OB_NSEEN_E, OB_ATTEMPT
      COMMON /CB_OBS_F/ OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM,
     1        OB_NSEEN, OB_NSEEN_E, OB_ATTEMPT
      INTEGER*8 OB_DIG, OB_CONNDIG, OB_ARTDIG
      COMMON /CB_OBS_H/ OB_DIG, OB_CONNDIG, OB_ARTDIG
      DOUBLE PRECISION OB_VIO(4)
      COMMON /CB_OBS_V/ OB_VIO
      INTEGER*8 IDIG, IH
      INTEGER MAXI, NBYTES
      CHARACTER*512 RECF, OUTDIR_STR, SNAPF
      CHARACTER*200 VT
      INTEGER IOS, L_OUTDIR
      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) THEN
        RL_FAIL = 58
        RL_ARMED = 1
        RETURN
      ENDIF
      SNAPF = TRIM(OUTDIR_STR(1:L_OUTDIR)) //
     1        '/cb_committed_state_v3.bin'
      OPEN(UNIT=94, FILE=TRIM(RECF), STATUS='REPLACE',
     1     ACTION='WRITE', IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        RL_FAIL  = 48
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: receipt open failed, IOSTAT=', IOS
        RETURN
      ENDIF
      IH = 0
      CALL IRCPT_LINE(94, 'A6HOLD_RECEIPT v3', IH)
      CALL IRCPT_LINE(94, 'snapshot=cb_committed_state_v3.bin', IH)
      CALL IRCPT_LINE(94, 'hold_job=' // TRIM(RL_JOB), IH)
      WRITE(VT,'(A,I12)') 'nrec=', MAXI
      CALL IRCPT_LINE(94, VT, IH)
      WRITE(VT,'(A,I12)') 'nnode=', OB_NNODE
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
      WRITE(VT,'(A,I20)') 'obstacle_digest=', OB_DIG
      CALL IRCPT_LINE(94, VT, IH)
      WRITE(VT,'(A,I20)') 'obstacle_artifact_digest=', OB_ARTDIG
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
C     EXP_V1 / RC03-F: read and authenticate the immutable hold receipt.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
      CHARACTER*512 RECF
      INTEGER IERR
      INTEGER RC_NREC, RC_NPHYS, RC_STEP, RC_INC, RC_BYTES, RC_MRK,
     1        RC_LOP, RC_NNODE
      DOUBLE PRECISION RC_T1, RC_T2
      INTEGER*8 RC_DIG, RC_MDIG, RC_OBSD, RC_OBSA
      CHARACTER*64 RC_JOB
      CHARACTER*512 RC_DIR, RC_PATH
      COMMON /CB_RCPT/ RC_NREC, RC_NPHYS, RC_STEP, RC_INC, RC_BYTES,
     1                 RC_MRK, RC_LOP, RC_NNODE
      COMMON /CB_RCPT_T/ RC_T1, RC_T2
      COMMON /CB_RCPT_I8/ RC_DIG, RC_MDIG, RC_OBSD, RC_OBSA
      COMMON /CB_RCPT_C/ RC_JOB, RC_DIR, RC_PATH
      CHARACTER*512 LINE
      INTEGER IOS
      LOGICAL LEXIST
      INTEGER*8 IH, IHASH_STR
      IERR = 0
      RC_NREC  = 0
      RC_NPHYS = 0
      RC_STEP  = 0
      RC_INC   = 0
      RC_BYTES = 0
      RC_MRK   = 0
      RC_LOP   = 0
      RC_NNODE = 0
      RC_T1    = 0.D0
      RC_T2    = 0.D0
      RC_DIG   = 0
      RC_MDIG  = 0
      RC_OBSD  = 0
      RC_OBSA  = 0
      RC_JOB   = ' '
      RC_DIR   = ' '
      RC_PATH  = ' '
      LEXIST = .FALSE.
      INQUIRE(FILE=TRIM(RECF), EXIST=LEXIST)
      IF (.NOT. LEXIST) THEN
        IERR = 31
        RETURN
      ENDIF
      OPEN(UNIT=94, FILE=TRIM(RECF), STATUS='OLD', ACTION='READ',
     1     IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 31
        RETURN
      ENDIF
      IH = 0
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (TRIM(LINE) .NE. 'A6HOLD_RECEIPT v3') GO TO 900
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:9) .NE. 'snapshot=') GO TO 900
      IF (TRIM(ADJUSTL(LINE(10:512))) .NE.
     1    'cb_committed_state_v3.bin') GO TO 900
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
      IF (LINE(1:6) .NE. 'nnode=') GO TO 900
      READ(LINE(7:512), *, IOSTAT=IOS) RC_NNODE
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
      IF (LINE(1:16) .NE. 'obstacle_digest=') GO TO 900
      READ(LINE(17:512), *, IOSTAT=IOS) RC_OBSD
      IF (IOS .NE. 0) GO TO 900
      IH = IHASH_STR(IH, LINE)
      READ(94,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 900
      IF (LINE(1:25) .NE. 'obstacle_artifact_digest=') GO TO 900
      READ(LINE(26:512), *, IOSTAT=IOS) RC_OBSA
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
C     EXP_V1: structural, identity, coverage, digest and value validation
C     of the A6CBSTATE_v3 payload, INCLUDING the committed nodal phase,
C     the persistent nodal damage obstacle, the registered upper bound,
C     the committed active set, the canonical local-to-global
C     connectivity and the phase element type.  Fills the state arrays
C     with the validated image.
C     Failure codes: 11 open, 12 header, 13 magic/version, 14 record
C     count, 15 H, 16 payload, 17 mesh digest record, 18 trailer,
C     19 value digest, 20 integrity, 21 trailer identity, 22 element
C     identity, 23 element type, 24 mesh digest, 25 declared count,
C     26 byte accounting, 27 trailing data, 28 marker, 29 step/inc,
C     30 nodal payload integrity, 41 node count, 42 nodal payload
C     read, 43 connectivity.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
      PARAMETER (N_NODE_CAP=200000)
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
      DOUBLE PRECISION SV_E_FRAC_C(N_CAPACITY)
      DOUBLE PRECISION SV_E_ELAS_C(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_F_C(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_E_C(N_CAPACITY)
      COMMON /CB_STATE_COMMIT/ SV_E_FRAC_C, SV_E_ELAS_C,
     1                        SV_PSI_F_C, SV_PSI_E_C

      DOUBLE PRECISION D_LB_N(N_NODE_CAP), D_UB_N(N_NODE_CAP),
     1                 DN_C(N_NODE_CAP), DN_T(N_NODE_CAP),
     2                 REAC_N(N_NODE_CAP)
      COMMON /CB_OBS_D/ D_LB_N, D_UB_N, DN_C, DN_T, REAC_N
      INTEGER ACT_L(N_NODE_CAP), ACT_U(N_NODE_CAP),
     1        NCOV(N_NODE_CAP), NACC(N_NODE_CAP)
      COMMON /CB_OBS_I/ ACT_L, ACT_U, NCOV, NACC
      INTEGER CONN(N_CAPACITY,4), NNODE_E(N_CAPACITY),
     1        JTYPE_E(N_CAPACITY), EEVAL(N_CAPACITY)
      COMMON /CB_OBS_C/ CONN, NNODE_E, JTYPE_E, EEVAL
      DOUBLE PRECISION UN_E(N_CAPACITY,4), RF_E(N_CAPACITY,4)
      COMMON /CB_OBS_E/ UN_E, RF_E
      INTEGER OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM, OB_NSEEN,
     1        OB_NSEEN_E, OB_ATTEMPT
      COMMON /CB_OBS_F/ OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM,
     1        OB_NSEEN, OB_NSEEN_E, OB_ATTEMPT
      INTEGER*8 OB_DIG, OB_CONNDIG, OB_ARTDIG
      COMMON /CB_OBS_H/ OB_DIG, OB_CONNDIG, OB_ARTDIG
      DOUBLE PRECISION OB_VIO(4)
      COMMON /CB_OBS_V/ OB_VIO
      CHARACTER*512 FNAME
      INTEGER IERR
      INTEGER IEID(N_CAPACITY)
      INTEGER IOS, NREC, IVER, STEPW, INCW, MRK, NPHYSD, MAXI2
      INTEGER I, KPT, NEXP, NSZ, NBAD, NEVAL, NNODE_R, NBADN
      INTEGER*8 IH, IH2, IH3, IH_STORED, IH2_STORED, IMIX8, IB
      INTEGER*8 IH3_STORED, IH2_NOW
      DOUBLE PRECISION DV, TW1, TW2
      EQUIVALENCE (DV, IB)
      CHARACTER*16 MAGIC, MAGIC2
      CHARACTER*64 HJOBD
      LOGICAL LEXIST
      IERR = 0
      LEXIST = .FALSE.
      INQUIRE(FILE=TRIM(FNAME), EXIST=LEXIST)
      IF (.NOT. LEXIST) THEN
        IERR = 11
        RETURN
      ENDIF
      OPEN(UNIT=93, FILE=TRIM(FNAME), FORM='UNFORMATTED',
     1     STATUS='OLD', ACTION='READ', IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 11
        RETURN
      ENDIF
      READ(93, IOSTAT=IOS) MAGIC, IVER, NNODE_R, NREC, MAXI2, STEPW,
     1     INCW, MRK, NPHYSD, TW1, TW2, HJOBD, IH2_STORED, IH3_STORED,
     2     OB_ARTDIG
      IF (IOS .NE. 0) THEN
        IERR = 12
        GO TO 900
      ENDIF
      IF (MAGIC .NE. 'A6CBSTATE_v3' .OR. IVER .NE. 3) THEN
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
      IF (NNODE_R .LT. 1 .OR. NNODE_R .GT. N_NODE_CAP) THEN
        IERR = 41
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
      READ(93, IOSTAT=IOS) (SV_E_FRAC_C(I), I=1,NREC)
      READ(93, IOSTAT=IOS) (SV_E_ELAS_C(I), I=1,NREC)
      READ(93, IOSTAT=IOS) (SV_PSI_F_C(I), I=1,NREC)
      READ(93, IOSTAT=IOS) (SV_PSI_E_C(I), I=1,NREC)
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
      READ(93, IOSTAT=IOS) (DN_C(I), I=1,NNODE_R)
      READ(93, IOSTAT=IOS) (D_LB_N(I), I=1,NNODE_R)
      READ(93, IOSTAT=IOS) (D_UB_N(I), I=1,NNODE_R)
      READ(93, IOSTAT=IOS) (ACT_L(I), I=1,NNODE_R)
      READ(93, IOSTAT=IOS) (ACT_U(I), I=1,NNODE_R)
      IF (IOS .NE. 0) THEN
        IERR = 42
        GO TO 900
      ENDIF
      READ(93, IOSTAT=IOS) ((CONN(I,KPT), I=1,NREC), KPT=1,4)
      IF (IOS .NE. 0) THEN
        IERR = 43
        GO TO 900
      ENDIF
      READ(93, IOSTAT=IOS) (JTYPE_E(I), I=1,NREC)
      IF (IOS .NE. 0) THEN
        IERR = 43
        GO TO 900
      ENDIF
      READ(93, IOSTAT=IOS) MAGIC2, MAXI2, IH_STORED, NEVAL, IH2
      IF (IOS .NE. 0) THEN
        IERR = 18
        GO TO 900
      ENDIF
      IF (MAGIC2 .NE. 'A6CBSTATE_v3END') THEN
        IERR = 21
        GO TO 900
      ENDIF
      IF (MAXI2 .NE. NREC) THEN
        IERR = 21
        GO TO 900
      ENDIF
C     No trailing data is permitted after the trailer record.
      READ(93, END=3217, ERR=3216, IOSTAT=IOS) MAGIC
 3216 CONTINUE
      IERR = 27
      GO TO 900
 3217 CONTINUE

C     ---- phase element type and node count ------------------------
      NBADN = 0
      DO I=1, NREC
        IF (JTYPE_E(I) .EQ. 1) THEN
          NNODE_E(I) = 4
        ELSE IF (JTYPE_E(I) .EQ. 3) THEN
          NNODE_E(I) = 3
        ELSE
          NNODE_E(I) = 0
          NBADN = NBADN + 1
        ENDIF
      ENDDO
      IF (NBADN .GT. 0) THEN
        IERR = 43
        GO TO 900
      ENDIF
C     ---- connectivity range --------------------------------------
      NBADN = 0
      DO I=1, NREC
        DO KPT=1, NNODE_E(I)
          IF (CONN(I,KPT) .LT. 1 .OR. CONN(I,KPT) .GT. NNODE_R) THEN
            NBADN = NBADN + 1
          ENDIF
        ENDDO
        IF (NNODE_E(I) .EQ. 3 .AND. CONN(I,4) .NE. 0) NBADN = NBADN + 1
      ENDDO
      IF (NBADN .GT. 0) THEN
        IERR = 43
        GO TO 900
      ENDIF

C     ---- canonical nodal payload digest --------------------------
      IH2_NOW = 0
      IH2_NOW = IMIX8(IH2_NOW, INT(4321,8))
      IH2_NOW = IMIX8(IH2_NOW, INT(NNODE_R,8))
      IH2_NOW = IMIX8(IH2_NOW, INT(NREC,8))
      DO I=1, NNODE_R
        DV = DN_C(I)
        IH2_NOW = IMIX8(IH2_NOW, IB)
        DV = D_LB_N(I)
        IH2_NOW = IMIX8(IH2_NOW, IB)
        DV = D_UB_N(I)
        IH2_NOW = IMIX8(IH2_NOW, IB)
        IH2_NOW = IMIX8(IH2_NOW, INT(ACT_L(I),8))
        IH2_NOW = IMIX8(IH2_NOW, INT(ACT_U(I),8))
        IH2_NOW = IMIX8(IH2_NOW, INT(I,8))
      ENDDO
      IF (IH2_NOW .NE. IH2_STORED) THEN
        IERR = 19
        GO TO 900
      ENDIF
      IF (IH2 .NE. IH2_STORED) THEN
        IERR = 19
        GO TO 900
      ENDIF
C     ---- connectivity digest -------------------------------------
      IH3 = 0
      IH3 = IMIX8(IH3, INT(7654,8))
      IH3 = IMIX8(IH3, INT(NREC,8))
      DO I=1, NREC
        IH3 = IMIX8(IH3, INT(JTYPE_E(I),8))
        IH3 = IMIX8(IH3, INT(NNODE_E(I),8))
        DO KPT=1, 4
          IH3 = IMIX8(IH3, INT(CONN(I,KPT),8))
        ENDDO
      ENDDO
      IF (IH3 .NE. IH3_STORED) THEN
        IERR = 19
        GO TO 900
      ENDIF

C     ---- value digest over the restored image --------------------
      IH = 0
      IH = IMIX8(IH, INT(12347,8))
      IH = IMIX8(IH, INT(NREC,8))
      IH = IMIX8(IH, INT(NNODE_R,8))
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
        DV = SV_E_FRAC_C(I)
        IH = IMIX8(IH, IB)
        DV = SV_E_ELAS_C(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_F_C(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_E_C(I)
        IH = IMIX8(IH, IB)
      ENDDO
      DO I=1, NREC
        IH = IMIX8(IH, INT(RL_ETYPE(I),8))
        IH = IMIX8(IH, RL_CDIG_R(I))
        IH = IMIX8(IH, INT(I,8))
        IH = IMIX8(IH, INT(JTYPE_E(I),8))
      ENDDO
      IH = IMIX8(IH, IH2_STORED)
      IH = IMIX8(IH, IH3_STORED)
      IH = IMIX8(IH, OB_ARTDIG)
      IF (IH .NE. IH_STORED) THEN
        IERR = 19
        GO TO 900
      ENDIF

C     ---- unique element identities, element types, mesh digest ---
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

C     ---- integrity screen: finite values, structural invariants,
C     registered damage bounds on the committed nodal payload ------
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
        IF (.NOT. (SV_E_FRAC_C(I) .GE. 0.D0)) NBAD = NBAD + 1
        IF (.NOT. (SV_E_ELAS_C(I) .GE. 0.D0)) NBAD = NBAD + 1
        IF (.NOT. (SV_PSI_F_C(I) .GE. 0.D0)) NBAD = NBAD + 1
        IF (.NOT. (SV_PSI_E_C(I) .GE. 0.D0)) NBAD = NBAD + 1
      ENDDO
      NBADN = 0
      DO I=1, NNODE_R
        IF (.NOT. (DN_C(I) .EQ. DN_C(I))) NBADN = NBADN + 1
        IF (.NOT. (D_LB_N(I) .EQ. D_LB_N(I))) NBADN = NBADN + 1
        IF (.NOT. (D_UB_N(I) .EQ. D_UB_N(I))) NBADN = NBADN + 1
        IF (D_LB_N(I) .LT. 0.D0 .OR. D_LB_N(I) .GT. 1.D0) NBADN = NBADN + 1
        IF (D_UB_N(I) .LT. 0.D0 .OR. D_UB_N(I) .GT. 1.D0) NBADN = NBADN + 1
        IF (D_LB_N(I) .GT. D_UB_N(I)) NBADN = NBADN + 1
        IF (DN_C(I) .LT. -1.D30 .OR. DN_C(I) .GT. 1.D30)
     1    NBADN = NBADN + 1
        IF (ACT_L(I) .NE. 0 .AND. ACT_L(I) .NE. 1) NBADN = NBADN + 1
        IF (ACT_U(I) .NE. 0 .AND. ACT_U(I) .NE. 1) NBADN = NBADN + 1
        IF (ACT_L(I) .EQ. 1 .AND. ACT_U(I) .EQ. 1) NBADN = NBADN + 1
      ENDDO
      IF (NBAD .GT. 0) THEN
        IERR = 20
        GO TO 900
      ENDIF
      IF (NBADN .GT. 0) THEN
        IERR = 30
        GO TO 900
      ENDIF
      CLOSE(93)

C     ---- full-file byte accounting -------------------------------
      INQUIRE(FILE=TRIM(FNAME), SIZE=NSZ, IOSTAT=IOS)
      NEXP = 192 + 108*NREC + 32*NNODE_R + 36*MRK
      IF (IOS .NE. 0) THEN
        IERR = 26
        RETURN
      ENDIF
      IF (NSZ .NE. NEXP) THEN
        IERR = 26
        RETURN
      ENDIF
C     ---- accepted restore: seed the trial images from the accepted
C     committed images --------------------------------------------
      DO I=1, NREC
        SV_E_FRAC(I) = SV_E_FRAC_C(I)
        SV_E_ELAS(I) = SV_E_ELAS_C(I)
        SV_PSI_F(I)  = SV_PSI_F_C(I)
        SV_PSI_E(I)  = SV_PSI_E_C(I)
      ENDDO
      OB_NNODE    = NNODE_R
      OB_NELEM    = NREC
      OB_DIG      = IH2_STORED
      OB_CONNDIG  = IH3_STORED
      OB_LOADED   = 1
      OB_ACTIVE   = 1
      OB_NSEEN    = 0
      OB_NSEEN_E  = 0
      OB_ATTEMPT  = 1
      DO I=1, NNODE_R
        DN_T(I)   = DN_C(I)
        NCOV(I)   = 0
        NACC(I)   = 0
        REAC_N(I) = 0.D0
      ENDDO
      DO I=1, NREC
        EEVAL(I) = 0
      ENDDO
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
C     RC03-F / EXP_V1: bind the receipt manifest to the snapshot actually
C     read, to the actually resolved restoration paths and to the
C     committed nodal payload.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
      PARAMETER (N_NODE_CAP=200000)
      CHARACTER*512 RSTDIR, SNAPF
      INTEGER IERR
      INTEGER RC_NREC, RC_NPHYS, RC_STEP, RC_INC, RC_BYTES, RC_MRK,
     1        RC_LOP, RC_NNODE
      DOUBLE PRECISION RC_T1, RC_T2
      INTEGER*8 RC_DIG, RC_MDIG, RC_OBSD, RC_OBSA
      CHARACTER*64 RC_JOB
      CHARACTER*512 RC_DIR, RC_PATH
      COMMON /CB_RCPT/ RC_NREC, RC_NPHYS, RC_STEP, RC_INC, RC_BYTES,
     1                 RC_MRK, RC_LOP, RC_NNODE
      COMMON /CB_RCPT_T/ RC_T1, RC_T2
      COMMON /CB_RCPT_I8/ RC_DIG, RC_MDIG, RC_OBSD, RC_OBSA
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

      DOUBLE PRECISION D_LB_N(N_NODE_CAP), D_UB_N(N_NODE_CAP),
     1                 DN_C(N_NODE_CAP), DN_T(N_NODE_CAP),
     2                 REAC_N(N_NODE_CAP)
      COMMON /CB_OBS_D/ D_LB_N, D_UB_N, DN_C, DN_T, REAC_N
      INTEGER ACT_L(N_NODE_CAP), ACT_U(N_NODE_CAP),
     1        NCOV(N_NODE_CAP), NACC(N_NODE_CAP)
      COMMON /CB_OBS_I/ ACT_L, ACT_U, NCOV, NACC
      INTEGER CONN(N_CAPACITY,4), NNODE_E(N_CAPACITY),
     1        JTYPE_E(N_CAPACITY), EEVAL(N_CAPACITY)
      COMMON /CB_OBS_C/ CONN, NNODE_E, JTYPE_E, EEVAL
      DOUBLE PRECISION UN_E(N_CAPACITY,4), RF_E(N_CAPACITY,4)
      COMMON /CB_OBS_E/ UN_E, RF_E
      INTEGER OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM, OB_NSEEN,
     1        OB_NSEEN_E, OB_ATTEMPT
      COMMON /CB_OBS_F/ OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM,
     1        OB_NSEEN, OB_NSEEN_E, OB_ATTEMPT
      INTEGER*8 OB_DIG, OB_CONNDIG, OB_ARTDIG
      COMMON /CB_OBS_H/ OB_DIG, OB_CONNDIG, OB_ARTDIG
      DOUBLE PRECISION OB_VIO(4)
      COMMON /CB_OBS_V/ OB_VIO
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
      IF (RC_NNODE .NE. OB_NNODE) THEN
        IERR = 42
        RETURN
      ENDIF
      IF (RC_OBSD .NE. OB_DIG) THEN
        IERR = 43
        RETURN
      ENDIF
      IF (RC_OBSA .NE. OB_ARTDIG) THEN
        IERR = 44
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
      CHARACTER*64 D_CAMP, D_OPER, D_UEL, D_ANCH, D_DECK, D_MESH
      CHARACTER*64 D_RSV, D_SNAP, D_RCPT, D_SCHE, D_ATT, D_AUTH
      CHARACTER*64 D_ADIG
      COMMON /CB_RLCD/ D_CAMP, D_OPER, D_UEL, D_ANCH, D_DECK,
     1                 D_MESH, D_RSV, D_SNAP, D_RCPT, D_SCHE,
     2                 D_ATT, D_AUTH, D_ADIG
      INTEGER D_HSTEP, D_HINC, D_MRKB, D_BINDOK
      COMMON /CB_RLCD_I/ D_HSTEP, D_HINC, D_MRKB, D_BINDOK
      INTEGER IERR, L_OUTDIR
      CHARACTER*512 OUTDIR_STR, RSTDIR, RECF, SNAPF
      CHARACTER*64 HEXS, HEXR

      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) THEN
        RL_FAIL = 51
        RL_ARMED = 1
        RETURN
      ENDIF
      IF (TRIM(RL_PREDDIR) .EQ. 'SAME') THEN
        RSTDIR = TRIM(OUTDIR_STR(1:L_OUTDIR))
      ELSE
        RSTDIR = TRIM(RL_PREDDIR)
      ENDIF
      RECF  = TRIM(RSTDIR) // '/cb_hold_receipt_v3.manifest'
      SNAPF = TRIM(RSTDIR) // '/cb_committed_state_v3.bin'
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
C     V4-RC03-V4-3: full-file byte hashes and the terminal accepted
C     hold step / increment are bound by the controller descriptor.
      CALL ISHA256_FILE(TRIM(SNAPF), HEXS, IERR)
      IF (IERR .NE. 0) THEN
        RL_FAIL  = 70
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: snapshot could not be hashed, IERR=',
     1             IERR
        RETURN
      ENDIF
      CALL IUPPER(HEXS)
      IF (HEXS .NE. TRIM(D_SNAP)) THEN
        RL_FAIL  = 70
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: snapshot byte hash differs from the ',
     1             'descriptor binding, actual=', TRIM(HEXS),
     2             ' declared=', TRIM(D_SNAP)
        RETURN
      ENDIF
      CALL ISHA256_FILE(TRIM(RECF), HEXR, IERR)
      IF (IERR .NE. 0) THEN
        RL_FAIL  = 70
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: receipt could not be hashed, IERR=',
     1             IERR
        RETURN
      ENDIF
      CALL IUPPER(HEXR)
      IF (HEXR .NE. TRIM(D_RCPT)) THEN
        RL_FAIL  = 70
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: receipt byte hash differs from the ',
     1             'descriptor binding, actual=', TRIM(HEXR),
     2             ' declared=', TRIM(D_RCPT)
        RETURN
      ENDIF
      IF (D_HSTEP .NE. RL_WSTEP .OR. D_HINC .NE. RL_WINC) THEN
        RL_FAIL  = 70
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: hold step/increment mismatch,',
     1    ' declared=', D_HSTEP, D_HINC, ' snapshot=', RL_WSTEP,
     2    RL_WINC
        RETURN
      ENDIF
      IF (D_BINDOK .NE. 1) THEN
        RL_FAIL  = 70
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: attempt bindings not authenticated'
        RETURN
      ENDIF
      RL_STAGE = 2
      RL_ARMED = 0
      WRITE(7, 91) RL_NREC, RL_WSTEP, RL_WINC, RL_WT2, RL_SDIG
   91 FORMAT('A6-RESTORE: accepted committed snapshot authenticated, ',
     1       'records=',I8,' step=',I4,' inc=',I6,' t=',E16.8,
     2       ' digest=',Z16.16)
      WRITE(7,*) 'A6-RESTORE: bound hold_job=', TRIM(RL_PRED),
     1           ' receipt=', TRIM(RECF)
      RETURN
      END
      INTEGER*8 FUNCTION IROTR32(V, N)
C     Rotate the low 32 bits of V right by N (1..31).
      INTEGER*8 V, MK
      INTEGER N
      MK = ISHFT(1_8, 32) - 1_8
      IROTR32 = IAND(IOR(ISHFT(V, -N), ISHFT(V, 32 - N)), MK)
      RETURN
      END
      INTEGER*8 FUNCTION ISHR32(V, N)
      INTEGER*8 V, MK
      INTEGER N
      MK = ISHFT(1_8, 32) - 1_8
      ISHR32 = IAND(ISHFT(V, -N), MK)
      RETURN
      END
      SUBROUTINE ISHA256_COMP(BUF, NWB, HH)
C     Compress NWB (64 or 128) bytes of BUF into the 8 state words HH.
      INTEGER*8 HH(8)
      INTEGER*1 BUF(*)
      INTEGER NWB
      INTEGER*8 A,B,C,D,E,F,G,HC,T1,T2
      INTEGER*8 S0,S1,CH,MJ,IV,MK,W(64),K(64)
      INTEGER*8 IROTR32, ISHR32
      INTEGER I, J, K0
      DATA K /
     1 1116352408_8, 1899447441_8, 3049323471_8, 3921009573_8,
     2 961987163_8, 1508970993_8, 2453635748_8, 2870763221_8,
     3 3624381080_8, 310598401_8, 607225278_8, 1426881987_8,
     4 1925078388_8, 2162078206_8, 2614888103_8, 3248222580_8,
     5 3835390401_8, 4022224774_8, 264347078_8, 604807628_8,
     6 770255983_8, 1249150122_8, 1555081692_8, 1996064986_8,
     7 2554220882_8, 2821834349_8, 2952996808_8, 3210313671_8,
     8 3336571891_8, 3584528711_8, 113926993_8, 338241895_8,
     9 666307205_8, 773529912_8, 1294757372_8, 1396182291_8,
     A 1695183700_8, 1986661051_8, 2177026350_8, 2456956037_8,
     B 2730485921_8, 2820302411_8, 3259730800_8, 3345764771_8,
     C 3516065817_8, 3600352804_8, 4094571909_8, 275423344_8,
     D 430227734_8, 506948616_8, 659060556_8, 883997877_8,
     E 958139571_8, 1322822218_8, 1537002063_8, 1747873779_8,
     F 1955562222_8, 2024104815_8, 2227730452_8, 2361852424_8,
     G 2428436474_8, 2756734187_8, 3204031479_8, 3329325298_8 /
      MK = ISHFT(1_8, 32) - 1_8
      DO K0=1,NWB,64
        DO I=1,16
          IV = 0
          DO J=1,4
            IV = IV * 256 + MOD(INT(BUF(K0-1+(I-1)*4+J), 8) + 256, 256)
          ENDDO
          W(I) = IV
        ENDDO
        DO I=17,64
          S0 = IEOR(IEOR(IROTR32(W(I-15),7), IROTR32(W(I-15),18)),
     1              ISHR32(W(I-15),3))
          S1 = IEOR(IEOR(IROTR32(W(I-2),17), IROTR32(W(I-2),19)),
     1              ISHR32(W(I-2),10))
          W(I) = IAND(W(I-16) + S0 + W(I-7) + S1, MK)
        ENDDO
        A = HH(1)
        B = HH(2)
        C = HH(3)
        D = HH(4)
        E = HH(5)
        F = HH(6)
        G = HH(7)
        HC = HH(8)
        DO I=1,64
          S1 = IEOR(IEOR(IROTR32(E,6), IROTR32(E,11)), IROTR32(E,25))
          CH = IAND(IEOR(IAND(E,F), IAND(IEOR(E,MK), G)), MK)
          T1 = IAND(HC + S1 + CH + K(I) + W(I), MK)
          S0 = IEOR(IEOR(IROTR32(A,2), IROTR32(A,13)), IROTR32(A,22))
          MJ = IAND(IEOR(IEOR(IAND(A,B), IAND(A,C)), IAND(B,C)), MK)
          T2 = IAND(S0 + MJ, MK)
          HC = G
          G = F
          F = E
          E = IAND(D + T1, MK)
          D = C
          C = B
          B = A
          A = IAND(T1 + T2, MK)
        ENDDO
        HH(1) = IAND(HH(1) + A, MK)
        HH(2) = IAND(HH(2) + B, MK)
        HH(3) = IAND(HH(3) + C, MK)
        HH(4) = IAND(HH(4) + D, MK)
        HH(5) = IAND(HH(5) + E, MK)
        HH(6) = IAND(HH(6) + F, MK)
        HH(7) = IAND(HH(7) + G, MK)
        HH(8) = IAND(HH(8) + HC, MK)
      ENDDO
      RETURN
      END
      SUBROUTINE ISHA256_FILE(FNAME, HEX, IERR)
C     SHA-256 over the EXACT bytes of FNAME.  HEX = 64 upper-case hex.
      INCLUDE 'ABA_PARAM.INC'
      CHARACTER*(*) FNAME
      CHARACTER*64 HEX
      INTEGER IERR
      INTEGER*8 HH(8), BITLEN
      INTEGER*1 BUF(128)
      INTEGER*1 B1
      INTEGER NSZ, IOS, NB, I, J, NW
      HEX = ' '
      IERR = 0
      INQUIRE(FILE=FNAME, SIZE=NSZ, IOSTAT=IOS)
      IF (IOS .NE. 0 .OR. NSZ .LT. 0) THEN
        IERR = 1
        RETURN
      ENDIF
      OPEN(UNIT=96, FILE=FNAME, ACCESS='STREAM', FORM='UNFORMATTED',
     1     STATUS='OLD', ACTION='READ', IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 2
        RETURN
      ENDIF
      HH(1) = 1779033703_8
      HH(2) = 3144134277_8
      HH(3) = 1013904242_8
      HH(4) = 2773480762_8
      HH(5) = 1359893119_8
      HH(6) = 2600822924_8
      HH(7) = 528734635_8
      HH(8) = 1541459225_8
      NB = NSZ
   10 CONTINUE
      IF (NB .GE. 64) THEN
        READ(96, IOSTAT=IOS) (BUF(I), I=1,64)
        IF (IOS .NE. 0) THEN
          IERR = 3
          CLOSE(96)
          RETURN
        ENDIF
        CALL ISHA256_COMP(BUF, 64, HH)
        NB = NB - 64
        GO TO 10
      ENDIF
      DO I=1,128
        BUF(I) = 0
      ENDDO
      DO I=1,NB
        READ(96, IOSTAT=IOS) B1
        BUF(I) = B1
      ENDDO
      BUF(NB+1) = -128
      NW = 64
      IF (NB .GE. 56) NW = 128
      BITLEN = INT(NSZ, 8) * 8_8
      DO I=1,8
        BUF(NW-8+I) = INT(IAND(ISHFT(BITLEN, -8*(8-I)), 255_8), 1)
      ENDDO
      CALL ISHA256_COMP(BUF, NW, HH)
      CLOSE(96)
      DO I=1,8
        CALL IHEX32(HH(I), HEX(8*(I-1)+1:8*I))
      ENDDO
      RETURN
      END
      SUBROUTINE IHEX32(V, HX)
      INTEGER*8 V
      CHARACTER*8 HX
      INTEGER I, J, IV
      CHARACTER*1 DIG(16)
      DATA DIG / '0','1','2','3','4','5','6','7','8','9',
     1           'A','B','C','D','E','F' /
      DO I=1,8
        J = 9 - I
        IV = INT(IAND(ISHFT(V, -4*(I-1)), 15_8), 4)
        HX(J:J) = DIG(IV+1)
      ENDDO
      RETURN
      END
      SUBROUTINE IENFORCE(PHYSIDX, NLOC, UL, RL, AL, KSTEP, KINC)
C     EXP_V1 OPERATIVE DAMAGE OBSTACLE -- element-level contribution of
C     ONE phase element (Q4: NLOC=4, T3: NLOC=3).
C
C     Regimes, per local node k with global node identity nid = CONN(PH,
C     k):
C
C     (A) ACTIVE  (ACT_L(nid)=1 or ACT_U(nid)=1)
C         the constraint is imposed as an EQUALITY by exact row/column
C         elimination:   u_nid = bound(nid)
C           residual row  R(nid) = bound(nid) - u(nid)
C           tangent  row  A(nid,:) = 0 , A(nid,nid) = 1
C           every FREE row i loses A(i,nid) and receives
C           R(i) -= A(i,nid) * ( bound(nid) - u(nid) )
C         No penalty term is added for an active node, so a shared node
C         can never be counted twice.  The eliminated system is the
C         consistent KKT system of the constrained phase equilibrium.
C     (B) INACTIVE / TRANSITION  (ACT_L(nid)=ACT_U(nid)=0)
C         the C0-continuous, semismooth quadratic obstacle term
C           R(k) += rho_l * max(0, d_lb - u) ; A(k,k) += rho_l*H(d_lb-u)
C           R(k) -= rho_u * max(0, u - d_ub) ; A(k,k) += rho_u*H(u-d_ub)
C         is the exact derivative pair of
C           0.5*rho_l*max(0,d_lb-u)**2 + 0.5*rho_u*max(0,u-d_ub)**2
C         and it is what makes the switch to the active set detectable
C         from the accepted iterate.
C
C     The frozen residual is recorded in RF_E(PHYSIDX,1..NLOC) BEFORE any
C     modification, and the nodal values seen by the element are recorded
C     in UN_E(PHYSIDX,1..NLOC), so the accepted-increment audit uses the
C     unconstrained residual and the exact nodal iterate.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
      PARAMETER (N_NODE_CAP=200000)

      DOUBLE PRECISION D_LB_N(N_NODE_CAP), D_UB_N(N_NODE_CAP),
     1                 DN_C(N_NODE_CAP), DN_T(N_NODE_CAP),
     2                 REAC_N(N_NODE_CAP)
      COMMON /CB_OBS_D/ D_LB_N, D_UB_N, DN_C, DN_T, REAC_N
      INTEGER ACT_L(N_NODE_CAP), ACT_U(N_NODE_CAP),
     1        NCOV(N_NODE_CAP), NACC(N_NODE_CAP)
      COMMON /CB_OBS_I/ ACT_L, ACT_U, NCOV, NACC
      INTEGER CONN(N_CAPACITY,4), NNODE_E(N_CAPACITY),
     1        JTYPE_E(N_CAPACITY), EEVAL(N_CAPACITY)
      COMMON /CB_OBS_C/ CONN, NNODE_E, JTYPE_E, EEVAL
      DOUBLE PRECISION UN_E(N_CAPACITY,4), RF_E(N_CAPACITY,4)
      COMMON /CB_OBS_E/ UN_E, RF_E
      INTEGER OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM, OB_NSEEN,
     1        OB_NSEEN_E, OB_ATTEMPT
      COMMON /CB_OBS_F/ OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM,
     1        OB_NSEEN, OB_NSEEN_E, OB_ATTEMPT
      INTEGER*8 OB_DIG, OB_CONNDIG, OB_ARTDIG
      COMMON /CB_OBS_H/ OB_DIG, OB_CONNDIG, OB_ARTDIG
      DOUBLE PRECISION OB_VIO(4)
      COMMON /CB_OBS_V/ OB_VIO
      DOUBLE PRECISION UL(4), RL(4), AL(4,4)
      INTEGER PHYSIDX, NLOC, KSTEP, KINC
      DOUBLE PRECISION RHO_L, RHO_U, EPS_REG, FIXV(4), C_V, C_U
      DOUBLE PRECISION P_V, DP_V, P_U, DP_U
      PARAMETER (RHO_L=1.0D8, RHO_U=1.0D8, EPS_REG=1.0D-7)
      INTEGER I, J, K, NID(4), CFIX(4)

      IF (OB_ACTIVE .NE. 1 .OR. OB_LOADED .NE. 1) THEN
        WRITE(7,*) 'A6-FATAL: EXP_V1 phase evaluation without an ',
     1    'authenticated nodal obstacle, phys=', PHYSIDX
        CALL XIT
      ENDIF
      IF (PHYSIDX .LT. 1 .OR. PHYSIDX .GT. OB_NELEM) THEN
        WRITE(7,*) 'A6-FATAL: EXP_V1 PHYSIDX outside the obstacle ',
     1    'mesh, phys=', PHYSIDX, ' nelem=', OB_NELEM
        CALL XIT
      ENDIF
      IF (NLOC .LT. 3 .OR. NLOC .GT. 4) THEN
        WRITE(7,*) 'A6-FATAL: EXP_V1 unsupported phase element local ',
     1    'node count=', NLOC, ' phys=', PHYSIDX
        CALL XIT
      ENDIF
      IF (NNODE_E(PHYSIDX) .NE. NLOC) THEN
        WRITE(7,*) 'A6-FATAL: EXP_V1 connectivity / element type ',
     1    'mismatch, phys=', PHYSIDX, ' artifact_nodes=',
     2    NNODE_E(PHYSIDX), ' element_nodes=', NLOC
        CALL XIT
      ENDIF
      DO I=1, NLOC
        NID(I) = CONN(PHYSIDX, I)
        IF (NID(I) .LT. 1 .OR. NID(I) .GT. OB_NNODE) THEN
          WRITE(7,*) 'A6-FATAL: EXP_V1 nodal identity out of range, ',
     1      'phys=', PHYSIDX, ' local=', I, ' nid=', NID(I)
          CALL XIT
        ENDIF
      ENDDO
      DO I=1, NLOC
        DO J=I+1, NLOC
          IF (NID(I) .EQ. NID(J)) THEN
            WRITE(7,*) 'A6-FATAL: EXP_V1 duplicated local node inside ',
     1        'one element, phys=', PHYSIDX, ' nid=', NID(I)
            CALL XIT
          ENDIF
        ENDDO
      ENDDO
C     ---- record the frozen residual and the trial nodal values ------
      DO I=1, NLOC
        RF_E(PHYSIDX, I) = RL(I)
        UN_E(PHYSIDX, I) = UL(I)
        IF (NCOV(NID(I)) .EQ. 0) THEN
          NCOV(NID(I)) = 1
          OB_NSEEN = OB_NSEEN + 1
        ENDIF
      ENDDO
      IF (EEVAL(PHYSIDX) .EQ. 0) THEN
        EEVAL(PHYSIDX) = 1
        OB_NSEEN_E = OB_NSEEN_E + 1
      ENDIF
C     ---- classify every local node -------------------------------
      DO I=1, NLOC
        CFIX(I) = 0
        FIXV(I) = 0.D0
        IF (ACT_L(NID(I)) .EQ. 1) THEN
          CFIX(I) = 1
          FIXV(I) = D_LB_N(NID(I))
        ELSE IF (ACT_U(NID(I)) .EQ. 1) THEN
          CFIX(I) = 1
          FIXV(I) = D_UB_N(NID(I))
        ENDIF
      ENDDO
C     ---- regime (B): C1 quadratic-linear transition obstacle --------
      DO I=1, NLOC
        IF (CFIX(I) .EQ. 0) THEN
          C_V = D_LB_N(NID(I)) - UL(I)
          IF (C_V .GT. 0.D0) THEN
            IF (C_V .LT. EPS_REG) THEN
              P_V  = 0.5D0*(RHO_L/EPS_REG)*C_V*C_V
              DP_V = (RHO_L/EPS_REG)*C_V
            ELSE
              P_V  = RHO_L*(C_V - 0.5D0*EPS_REG)
              DP_V = RHO_L
            ENDIF
            RL(I)   = RL(I) + P_V
            AL(I,I) = AL(I,I) + DP_V
          ENDIF
          C_U = UL(I) - D_UB_N(NID(I))
          IF (C_U .GT. 0.D0) THEN
            IF (C_U .LT. EPS_REG) THEN
              P_U  = 0.5D0*(RHO_U/EPS_REG)*C_U*C_U
              DP_U = (RHO_U/EPS_REG)*C_U
            ELSE
              P_U  = RHO_U*(C_U - 0.5D0*EPS_REG)
              DP_U = RHO_U
            ENDIF
            RL(I)   = RL(I) - P_U
            AL(I,I) = AL(I,I) + DP_U
          ENDIF
        ENDIF
      ENDDO
C     ---- regime (A): active equality by row / column elimination ---
      DO I=1, NLOC
        IF (CFIX(I) .EQ. 0) THEN
          DO K=1, NLOC
            IF (CFIX(K) .EQ. 1) THEN
              RL(I) = RL(I) - AL(I,K)*(FIXV(K) - UL(K))
            ENDIF
          ENDDO
        ENDIF
      ENDDO
      DO I=1, NLOC
        IF (CFIX(I) .EQ. 0) THEN
          DO K=1, NLOC
            IF (CFIX(K) .EQ. 1) AL(I,K) = 0.D0
          ENDDO
        ENDIF
      ENDDO
      DO K=1, NLOC
        IF (CFIX(K) .EQ. 1) THEN
          DO J=1, NLOC
            AL(K,J) = 0.D0
          ENDDO
          AL(K,K) = 1.D0
          RL(K) = FIXV(K) - UL(K)
        ENDIF
      ENDDO
      RETURN
      END

      SUBROUTINE ITRIAL_RESET
C     EXP_V1: at the start of EVERY increment, retry or cutback the trial
C     nodal image is reset from the committed accepted image and the
C     attempt-local coverage is cleared.  The persistent lower obstacle
C     D_LB_N and the committed active set are NEVER rolled back and NEVER
C     increased here.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
      PARAMETER (N_NODE_CAP=200000)

      DOUBLE PRECISION D_LB_N(N_NODE_CAP), D_UB_N(N_NODE_CAP),
     1                 DN_C(N_NODE_CAP), DN_T(N_NODE_CAP),
     2                 REAC_N(N_NODE_CAP)
      COMMON /CB_OBS_D/ D_LB_N, D_UB_N, DN_C, DN_T, REAC_N
      INTEGER ACT_L(N_NODE_CAP), ACT_U(N_NODE_CAP),
     1        NCOV(N_NODE_CAP), NACC(N_NODE_CAP)
      COMMON /CB_OBS_I/ ACT_L, ACT_U, NCOV, NACC
      INTEGER CONN(N_CAPACITY,4), NNODE_E(N_CAPACITY),
     1        JTYPE_E(N_CAPACITY), EEVAL(N_CAPACITY)
      COMMON /CB_OBS_C/ CONN, NNODE_E, JTYPE_E, EEVAL
      DOUBLE PRECISION UN_E(N_CAPACITY,4), RF_E(N_CAPACITY,4)
      COMMON /CB_OBS_E/ UN_E, RF_E
      INTEGER OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM, OB_NSEEN,
     1        OB_NSEEN_E, OB_ATTEMPT
      COMMON /CB_OBS_F/ OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM,
     1        OB_NSEEN, OB_NSEEN_E, OB_ATTEMPT
      INTEGER*8 OB_DIG, OB_CONNDIG, OB_ARTDIG
      COMMON /CB_OBS_H/ OB_DIG, OB_CONNDIG, OB_ARTDIG
      DOUBLE PRECISION OB_VIO(4)
      COMMON /CB_OBS_V/ OB_VIO
      INTEGER I, E
      IF (OB_ACTIVE .NE. 1) RETURN
      DO I=1, OB_NNODE
        DN_T(I) = DN_C(I)
        NCOV(I) = 0
        NACC(I) = 0
        REAC_N(I) = 0.D0
      ENDDO
      DO E=1, OB_NELEM
        EEVAL(E) = 0
      ENDDO
      OB_NSEEN = 0
      OB_NSEEN_E = 0
      OB_ATTEMPT = OB_ATTEMPT + 1
      RETURN
      END

      SUBROUTINE ICOMMIT_NODES(KSTEP, KINC)
C     EXP_V1: authenticated accepted-increment commitment of the nodal
C     phase state, the persistent obstacle and the active set.
C
C     ORDER (fail closed: nothing is written before the whole audit
C     passes):
C       1  complete accepted nodal coverage of the global node inventory
C       2  complete accepted element coverage of the physical element set
C       3  duplicate-consistent assembly of the accepted nodal phase; two
C          elements sharing a phase node must report the IDENTICAL nodal
C          value, otherwise the run is terminated (no inconsistent
C          duplicate contribution can enter the committed state)
C       4  finite-value and registered damage-bound audit of the SOLVED
C          nodal unknowns against the persistent lower obstacle and the
C          upper bound 1 (no clipping of diagnostics anywhere)
C       5  commit  DN_C := DN_T ;  D_LB := max(D_LB, DN_C)
C       6  active-set update from the accepted frozen residual
C
C     Failure codes: 80 operative bound violation, 81 incomplete nodal
C     coverage, 82 incomplete element coverage, 83 inconsistent duplicate
C     nodal contribution, 84 non-finite nodal phase, 90 obstacle absent.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
      PARAMETER (N_NODE_CAP=200000)

      DOUBLE PRECISION D_LB_N(N_NODE_CAP), D_UB_N(N_NODE_CAP),
     1                 DN_C(N_NODE_CAP), DN_T(N_NODE_CAP),
     2                 REAC_N(N_NODE_CAP)
      COMMON /CB_OBS_D/ D_LB_N, D_UB_N, DN_C, DN_T, REAC_N
      INTEGER ACT_L(N_NODE_CAP), ACT_U(N_NODE_CAP),
     1        NCOV(N_NODE_CAP), NACC(N_NODE_CAP)
      COMMON /CB_OBS_I/ ACT_L, ACT_U, NCOV, NACC
      INTEGER CONN(N_CAPACITY,4), NNODE_E(N_CAPACITY),
     1        JTYPE_E(N_CAPACITY), EEVAL(N_CAPACITY)
      COMMON /CB_OBS_C/ CONN, NNODE_E, JTYPE_E, EEVAL
      DOUBLE PRECISION UN_E(N_CAPACITY,4), RF_E(N_CAPACITY,4)
      COMMON /CB_OBS_E/ UN_E, RF_E
      INTEGER OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM, OB_NSEEN,
     1        OB_NSEEN_E, OB_ATTEMPT
      COMMON /CB_OBS_F/ OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM,
     1        OB_NSEEN, OB_NSEEN_E, OB_ATTEMPT
      INTEGER*8 OB_DIG, OB_CONNDIG, OB_ARTDIG
      COMMON /CB_OBS_H/ OB_DIG, OB_CONNDIG, OB_ARTDIG
      DOUBLE PRECISION OB_VIO(4)
      COMMON /CB_OBS_V/ OB_VIO
      INTEGER RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1        RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      COMMON /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      INTEGER KSTEP, KINC
      DOUBLE PRECISION ENF_TOL, REL_TOL
      PARAMETER (ENF_TOL=3.0D-8, REL_TOL=1.0D-13)
      DOUBLE PRECISION V1, V2, VMAXL, VMAXU, CLO, CHI
      INTEGER I, E, L, N, NL, NBAD, NMISS

      IF (OB_ACTIVE .NE. 1 .OR. OB_LOADED .NE. 1) THEN
        RL_FAIL = 90
        RL_ARMED = 1
        WRITE(7,*) 'A6-FATAL: EXP_V1 accepted increment without an ',
     1    'authenticated nodal obstacle'
        RETURN
      ENDIF
      IF (OB_NNODE .LT. 1 .OR. OB_NELEM .LT. 1) THEN
        RL_FAIL = 90
        RL_ARMED = 1
        WRITE(7,*) 'A6-FATAL: EXP_V1 empty obstacle inventory'
        RETURN
      ENDIF
C     ---- 1/2 complete accepted coverage ----------------------------
      IF (OB_NSEEN .NE. OB_NNODE) THEN
        RL_FAIL = 81
        RL_ARMED = 1
        WRITE(7,*) 'A6-FATAL: EXP_V1 incomplete accepted nodal ',
     1    'coverage, seen=', OB_NSEEN, ' nnode=', OB_NNODE
        RETURN
      ENDIF
      IF (OB_NSEEN_E .NE. OB_NELEM) THEN
        RL_FAIL = 82
        RL_ARMED = 1
        WRITE(7,*) 'A6-FATAL: EXP_V1 incomplete accepted element ',
     1    'coverage, seen=', OB_NSEEN_E, ' nelem=', OB_NELEM
        RETURN
      ENDIF
C     ---- 3 duplicate-consistent assembly --------------------------
      DO I=1, OB_NNODE
        NACC(I) = 0
        DN_T(I) = 0.D0
        REAC_N(I) = 0.D0
      ENDDO
      NBAD = 0
      DO E=1, OB_NELEM
        NL = NNODE_E(E)
        DO L=1, NL
          N = CONN(E,L)
          IF (NACC(N) .EQ. 0) THEN
            DN_T(N) = UN_E(E,L)
          ELSE
            IF (UN_E(E,L) .NE. DN_T(N)) NBAD = NBAD + 1
          ENDIF
          NACC(N) = NACC(N) + 1
          REAC_N(N) = REAC_N(N) + RF_E(E,L)
        ENDDO
      ENDDO
      IF (NBAD .GT. 0) THEN
        RL_FAIL = 83
        RL_ARMED = 1
        WRITE(7,*) 'A6-FATAL: EXP_V1 inconsistent duplicate nodal ',
     1    'contribution at shared phase nodes, count=', NBAD
        RETURN
      ENDIF
      NMISS = 0
      DO I=1, OB_NNODE
        IF (NACC(I) .LT. 1) NMISS = NMISS + 1
      ENDDO
      IF (NMISS .GT. 0) THEN
        RL_FAIL = 81
        RL_ARMED = 1
        WRITE(7,*) 'A6-FATAL: EXP_V1 nodes with no contributing ',
     1    'element, count=', NMISS
        RETURN
      ENDIF
C     ---- 4 finite-value and bound audit of the SOLVED unknowns ----
      VMAXL = 0.D0
      VMAXU = 0.D0
      NBAD = 0
      DO I=1, OB_NNODE
        IF (.NOT. (DN_T(I) .EQ. DN_T(I))) NBAD = NBAD + 1
        IF (.NOT. (D_LB_N(I) .EQ. D_LB_N(I))) NBAD = NBAD + 1
        IF (.NOT. (D_UB_N(I) .EQ. D_UB_N(I))) NBAD = NBAD + 1
        IF (D_LB_N(I) .GT. D_UB_N(I)) NBAD = NBAD + 1
        V1 = D_LB_N(I) - DN_T(I)
        V2 = DN_T(I) - D_UB_N(I)
        IF (V1 .GT. VMAXL) VMAXL = V1
        IF (V2 .GT. VMAXU) VMAXU = V2
      ENDDO
      IF (NBAD .GT. 0) THEN
        RL_FAIL = 84
        RL_ARMED = 1
        WRITE(7,*) 'A6-FATAL: EXP_V1 non-finite or inverted nodal ',
     1    'state, count=', NBAD
        RETURN
      ENDIF
      OB_VIO(1) = VMAXL
      OB_VIO(2) = VMAXU
      IF (VMAXL .GT. OB_VIO(3)) OB_VIO(3) = VMAXL
      IF (VMAXU .GT. OB_VIO(4)) OB_VIO(4) = VMAXU
      IF (VMAXL .GT. ENF_TOL .OR. VMAXU .GT. ENF_TOL) THEN
        RL_FAIL = 80
        RL_ARMED = 1
        WRITE(7,*) 'A6-FATAL: EXP_V1 operative bound violation at an ',
     1    'accepted increment, d_lb_violation=', VMAXL,
     2    ' d_ub_violation=', VMAXU, ' enforcement_tolerance=', ENF_TOL
        RETURN
      ENDIF
C     ---- 5 commit and monotone obstacle update --------------------
C     ---- 6 active-set update from the accepted frozen residual ----
      DO I=1, OB_NNODE
        CLO = D_LB_N(I) - DN_T(I)
        CHI = DN_T(I) - D_UB_N(I)
        DN_C(I) = DN_T(I)
        IF (DN_T(I) .GT. D_LB_N(I)) D_LB_N(I) = DN_T(I)
C       Keep the persistent obstacle a valid damage bound.  A solved
C       value accepted inside the 3e-8 enforcement budget can slightly
C       exceed 1.0; the raw value stays in DN_C (never clipped) but
C       the stored lower obstacle is capped at the registered upper
C       bound so D_LB_N <= D_UB_N is an invariant.
        IF (D_LB_N(I) .GT. D_UB_N(I)) D_LB_N(I) = D_UB_N(I)
        IF (ACT_L(I) .EQ. 1) THEN
          IF (REAC_N(I) .GT. REL_TOL) ACT_L(I) = 0
        ELSE
          IF (CLO .GT. REL_TOL) ACT_L(I) = 1
        ENDIF
        IF (ACT_U(I) .EQ. 1) THEN
          IF (REAC_N(I) .LT. (-REL_TOL)) ACT_U(I) = 0
        ELSE
          IF (CHI .GT. 0.D0) ACT_U(I) = 1
        ENDIF
        IF (ACT_L(I) .EQ. 1 .AND. ACT_U(I) .EQ. 1) ACT_U(I) = 0
      ENDDO
      WRITE(7, 900) KSTEP, KINC, OB_NNODE, OB_NELEM, VMAXL, VMAXU
  900 FORMAT('A6-EXP_V1: accepted increment committed, step=',I6,
     1       ' inc=',I8,' nnode=',I8,' nelem=',I8,
     2       ' d_lb_viol=',ES16.8,' d_ub_viol=',ES16.8)
      RETURN
      END

      SUBROUTINE ILOAD_OBSTACLE
C     EXP_V1: load and authenticate the persistent globally indexed nodal
C     damage obstacle artifact cb_obstacle_v1.txt together with its full
C     file digest cb_obstacle_v1.sha256, and bind it to THIS source
C     content anchor and to the descriptor mesh identity.
C
C     ARTIFACT v1 (canonical, ascending order required):
C       A6OBSTACLE v1
C       uel_anchor=<64 upper-case hex>
C       nphys=<physical element count>
C       nnode=<global phase node count>
C       mesh_sha256=<64 upper-case hex>
C       d_lb_digest=<16 hex>
C       conn_digest=<16 hex>
C       BEGIND_LB
C       <node_id> <d_lb> <d_ub>          x nnode, node_id = 1..nnode
C       ENDOFD_LB
C       BEGINCONN
C       <phys> <jtype> <nn> <n1> .. <nnn> x nelem, phys = 1..nelem
C       ENDOFCONN
C       ENDOFOBSTACLE
C
C     Every deviation is fail-closed.
C     Failure codes: 101 missing, 102 digest file, 103 malformed,
C     104 source anchor, 105 physical element count, 106 mesh identity,
C     107 node inventory size, 108 node inventory identity, 109 bound
C     range, 110 element identity, 111 node count per element type,
C     112 connectivity digest, 113 obstacle digest, 114 truncated.
      INCLUDE 'ABA_PARAM.INC'
      PARAMETER (N_CAPACITY=150000)
      PARAMETER (N_NODE_CAP=200000)

      DOUBLE PRECISION D_LB_N(N_NODE_CAP), D_UB_N(N_NODE_CAP),
     1                 DN_C(N_NODE_CAP), DN_T(N_NODE_CAP),
     2                 REAC_N(N_NODE_CAP)
      COMMON /CB_OBS_D/ D_LB_N, D_UB_N, DN_C, DN_T, REAC_N
      INTEGER ACT_L(N_NODE_CAP), ACT_U(N_NODE_CAP),
     1        NCOV(N_NODE_CAP), NACC(N_NODE_CAP)
      COMMON /CB_OBS_I/ ACT_L, ACT_U, NCOV, NACC
      INTEGER CONN(N_CAPACITY,4), NNODE_E(N_CAPACITY),
     1        JTYPE_E(N_CAPACITY), EEVAL(N_CAPACITY)
      COMMON /CB_OBS_C/ CONN, NNODE_E, JTYPE_E, EEVAL
      DOUBLE PRECISION UN_E(N_CAPACITY,4), RF_E(N_CAPACITY,4)
      COMMON /CB_OBS_E/ UN_E, RF_E
      INTEGER OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM, OB_NSEEN,
     1        OB_NSEEN_E, OB_ATTEMPT
      COMMON /CB_OBS_F/ OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM,
     1        OB_NSEEN, OB_NSEEN_E, OB_ATTEMPT
      INTEGER*8 OB_DIG, OB_CONNDIG, OB_ARTDIG
      COMMON /CB_OBS_H/ OB_DIG, OB_CONNDIG, OB_ARTDIG
      DOUBLE PRECISION OB_VIO(4)
      COMMON /CB_OBS_V/ OB_VIO
      INTEGER RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1        RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      COMMON /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      INTEGER RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB,
     1        RL_NEVAL, RL_LASTK, RL_SBYTES
      COMMON /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD,
     1        RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
      CHARACTER*64 D_CAMP, D_OPER, D_UEL, D_ANCH, D_DECK, D_MESH
      CHARACTER*64 D_RSV, D_SNAP, D_RCPT, D_SCHE, D_ATT, D_AUTH
      CHARACTER*64 D_ADIG
      COMMON /CB_RLCD/ D_CAMP, D_OPER, D_UEL, D_ANCH, D_DECK,
     1                 D_MESH, D_RSV, D_SNAP, D_RCPT, D_SCHE,
     2                 D_ATT, D_AUTH, D_ADIG
      INTEGER IOS, L_OUTDIR, I, K, IERR, NID, NID2, JT, NN, NN2
      INTEGER NP, NE, NBAD, NA, ICHECK_HEX
      LOGICAL LEXIST
      CHARACTER*512 OUTDIR_STR, FNAME, SNAME, LINE
      CHARACTER*64 HEX, ANCH, MSHA, DDG, CDG, ART, ANCHOR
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
      CHARACTER*16 CH2, CH3
      INTEGER*8 IH2, IH3, IMIX8, IB
      DOUBLE PRECISION DV, VLB, VUB, D_SUM
      EQUIVALENCE (DV, IB)

      OB_LOADED = 0
      OB_ACTIVE = 0
      OB_NNODE = 0
      OB_NELEM = 0
      OB_NSEEN = 0
      OB_NSEEN_E = 0
      OB_ATTEMPT = 0
      OB_DIG = 0
      OB_CONNDIG = 0
      OB_ARTDIG = 0
      OB_VIO(1) = 0.D0
      OB_VIO(2) = 0.D0
      OB_VIO(3) = 0.D0
      OB_VIO(4) = 0.D0

      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) THEN
        RL_FAIL = 101
        RL_ARMED = 1
        WRITE(7,*) 'A6-OBSTACLE: invalid GETOUTDIR length=', L_OUTDIR
        RETURN
      ENDIF
      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_obstacle_v1.txt'
      SNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_obstacle_v1.sha256'
      LEXIST = .FALSE.
      INQUIRE(FILE=TRIM(FNAME), EXIST=LEXIST)
      IF (.NOT. LEXIST) THEN
        RL_FAIL = 101
        RL_ARMED = 1
        WRITE(7,*) 'A6-OBSTACLE: artifact missing (INQUIRE=.FALSE.)'
        WRITE(7,*) 'A6-OBSTACLE: resolved path=', TRIM(FNAME)
        RETURN
      ENDIF
C     ---- full-file digest of the artifact BEFORE opening unit 92 -----
      CALL ISHA256_FILE(TRIM(FNAME), ART, IERR)
      IF (IERR .NE. 0) THEN
        RL_FAIL = 102
        RL_ARMED = 1
        WRITE(7,*) 'A6-OBSTACLE: artifact could not be hashed, IERR=',
     1    IERR
        RETURN
      ENDIF
      CALL IUPPER(ART)
      CALL IREAD_HEXFILE(TRIM(SNAME), HEX, IERR)
      IF (IERR .NE. 0) THEN
        RL_FAIL = 102
        RL_ARMED = 1
        WRITE(7,*) 'A6-OBSTACLE: digest file unusable, IERR=', IERR
        WRITE(7,*) 'A6-OBSTACLE: resolved digest path=', TRIM(SNAME)
        RETURN
      ENDIF
      IF (HEX .NE. ART) THEN
        RL_FAIL = 102
        RL_ARMED = 1
        WRITE(7,*) 'A6-OBSTACLE: artifact digest mismatch, declared=',
     1    TRIM(HEX), ' actual=', TRIM(ART)
        RETURN
      ENDIF
      OPEN(UNIT=92, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ',
     1     IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        RL_FAIL = 101
        RL_ARMED = 1
        WRITE(7,*) 'A6-OBSTACLE: artifact missing, IOSTAT=', IOS
        WRITE(7,*) 'A6-OBSTACLE: resolved path=', TRIM(FNAME)
        RETURN
      ENDIF
C     ---- header -----------------------------------------------------
      READ(92,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 960
      IF (TRIM(LINE) .NE. 'A6OBSTACLE v1') GO TO 950
      READ(92,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 960
      IF (LINE(1:11) .NE. 'uel_anchor=') GO TO 950
      ANCH = TRIM(ADJUSTL(LINE(12:512)))
      CALL IUPPER(ANCH)
      IF (ICHECK_HEX(ANCH) .NE. 1) GO TO 950
      READ(92,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 960
      IF (LINE(1:6) .NE. 'nphys=') GO TO 950
      READ(LINE(7:512), *, IOSTAT=IOS) NP
      IF (IOS .NE. 0) GO TO 950
      READ(92,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 960
      IF (LINE(1:6) .NE. 'nnode=') GO TO 950
      READ(LINE(7:512), *, IOSTAT=IOS) NE
      IF (IOS .NE. 0) GO TO 950
      READ(92,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 960
      IF (LINE(1:12) .NE. 'mesh_sha256=') GO TO 950
      MSHA = TRIM(ADJUSTL(LINE(13:512)))
      CALL IUPPER(MSHA)
      IF (ICHECK_HEX(MSHA) .NE. 1) GO TO 950
      READ(92,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 960
      IF (LINE(1:12) .NE. 'd_lb_digest=') GO TO 950
      DDG = TRIM(ADJUSTL(LINE(13:512)))
      CALL IUPPER(DDG)
      READ(92,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 960
      IF (LINE(1:12) .NE. 'conn_digest=') GO TO 950
      CDG = TRIM(ADJUSTL(LINE(13:512)))
      CALL IUPPER(CDG)
      READ(92,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 960
      IF (TRIM(LINE) .NE. 'BEGIND_LB') GO TO 950
C     ---- source identity and mesh binding ---------------------------
      CALL IA6_ANCHOR(ANCHOR)
      IF (ANCH .NE. TRIM(ANCHOR)) THEN
        RL_FAIL = 104
        RL_ARMED = 1
        WRITE(7,*) 'A6-OBSTACLE: artifact does not name this source ',
     1    'identity, declared=', TRIM(ANCH)
        GO TO 970
      ENDIF
      IF (RL_NPHYSD .GT. 0) THEN
        IF (NP .NE. RL_NPHYSD) THEN
          RL_FAIL = 105
          RL_ARMED = 1
          WRITE(7,*) 'A6-OBSTACLE: physical element count mismatch, ',
     1      'artifact=', NP, ' descriptor=', RL_NPHYSD
          GO TO 970
        ENDIF
      ENDIF
      IF (MSHA .NE. TRIM(D_MESH)) THEN
        RL_FAIL = 106
        RL_ARMED = 1
        WRITE(7,*) 'A6-OBSTACLE: mesh identity is not the descriptor ',
     1    'binding, artifact=', TRIM(MSHA), ' descriptor=',
     2    TRIM(D_MESH)
        GO TO 970
      ENDIF
      IF (NE .LT. 1 .OR. NE .GT. N_NODE_CAP) THEN
        RL_FAIL = 107
        RL_ARMED = 1
        WRITE(7,*) 'A6-OBSTACLE: node inventory size out of range, ',
     1    'nnode=', NE
        GO TO 970
      ENDIF
      IF (NP .LT. 1 .OR. NP .GT. N_CAPACITY) THEN
        RL_FAIL = 105
        RL_ARMED = 1
        WRITE(7,*) 'A6-OBSTACLE: element count out of range, nphys=',
     1    NP
        GO TO 970
      ENDIF
      OB_NNODE = NE
      OB_NELEM = NP
      DO I=1, N_NODE_CAP
        NACC(I) = 0
        ACT_L(I) = 0
        ACT_U(I) = 0
        NCOV(I) = 0
        DN_C(I) = 0.D0
        DN_T(I) = 0.D0
        REAC_N(I) = 0.D0
        D_LB_N(I) = 0.D0
        D_UB_N(I) = 1.D0
      ENDDO
      DO K=1, N_CAPACITY
        EEVAL(K) = 0
        NNODE_E(K) = 0
        JTYPE_E(K) = 0
        CONN(K,1) = 0
        CONN(K,2) = 0
        CONN(K,3) = 0
        CONN(K,4) = 0
      ENDDO
C     ---- canonical global node inventory ---------------------------
      IH2 = 0
      IH2 = IMIX8(IH2, INT(4321,8))
      IH2 = IMIX8(IH2, INT(OB_NNODE,8))
      DO I=1, OB_NNODE
        READ(92,'(A)',IOSTAT=IOS) LINE
        IF (IOS .NE. 0) GO TO 960
        READ(LINE, *, IOSTAT=IOS) NID, VLB, VUB
        IF (IOS .NE. 0) GO TO 950
        IF (NID .NE. I) THEN
          RL_FAIL = 108
          RL_ARMED = 1
          WRITE(7,*) 'A6-OBSTACLE: node inventory is not in canonical ',
     1      'ascending order, record=', I, ' declared nid=', NID
          GO TO 970
        ENDIF
        IF (VLB .LT. 0.D0 .OR. VLB .GT. 1.D0) THEN
          RL_FAIL = 109
          RL_ARMED = 1
          WRITE(7,*) 'A6-OBSTACLE: d_lb outside the registered damage ',
     1      'range, nid=', NID, ' d_lb=', VLB
          GO TO 970
        ENDIF
        IF (VUB .LT. 0.D0 .OR. VUB .GT. 1.D0) THEN
          RL_FAIL = 109
          RL_ARMED = 1
          WRITE(7,*) 'A6-OBSTACLE: d_ub outside the registered damage ',
     1      'range, nid=', NID, ' d_ub=', VUB
          GO TO 970
        ENDIF
        IF (VLB .GT. VUB) THEN
          RL_FAIL = 109
          RL_ARMED = 1
          WRITE(7,*) 'A6-OBSTACLE: inverted bound, nid=', NID,
     1      ' d_lb=', VLB, ' d_ub=', VUB
          GO TO 970
        ENDIF
        D_LB_N(NID) = VLB
        D_UB_N(NID) = VUB
        NACC(NID) = 1
        DV = VLB
        IH2 = IMIX8(IH2, IB)
        DV = VUB
        IH2 = IMIX8(IH2, IB)
        IH2 = IMIX8(IH2, INT(NID,8))
      ENDDO
      READ(92,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 960
      IF (TRIM(LINE) .NE. 'ENDOFD_LB') GO TO 950
      READ(92,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 960
      IF (TRIM(LINE) .NE. 'BEGINCONN') GO TO 950
C     ---- canonical local-to-global connectivity --------------------
      IH3 = 0
      IH3 = IMIX8(IH3, INT(7654,8))
      IH3 = IMIX8(IH3, INT(OB_NELEM,8))
      DO I=1, OB_NELEM
        READ(92,'(A)',IOSTAT=IOS) LINE
        IF (IOS .NE. 0) GO TO 960
        READ(LINE, *, IOSTAT=IOS) NID, JT, NN
        IF (IOS .NE. 0) GO TO 950
        IF (NID .NE. I) THEN
          RL_FAIL = 110
          RL_ARMED = 1
          WRITE(7,*) 'A6-OBSTACLE: element records are not in ',
     1      'canonical ascending order, record=', I, ' declared=',
     2      NID
          GO TO 970
        ENDIF
        IF (JT .NE. 1 .AND. JT .NE. 3) THEN
          RL_FAIL = 111
          RL_ARMED = 1
          WRITE(7,*) 'A6-OBSTACLE: unsupported phase element type, ',
     1      'phys=', NID, ' jtype=', JT
          GO TO 970
        ENDIF
        IF ((JT .EQ. 1 .AND. NN .NE. 4) .OR.
     1      (JT .EQ. 3 .AND. NN .NE. 3)) THEN
          RL_FAIL = 111
          RL_ARMED = 1
          WRITE(7,*) 'A6-OBSTACLE: node count does not match the ',
     1      'element type, phys=', NID, ' jtype=', JT, ' nn=', NN
          GO TO 970
        ENDIF
        IF (NN .EQ. 4) THEN
          READ(LINE, *, IOSTAT=IOS) NID2, JT, NN2, CONN(NID,1),
     1      CONN(NID,2), CONN(NID,3), CONN(NID,4)
        ELSE
          READ(LINE, *, IOSTAT=IOS) NID2, JT, NN2, CONN(NID,1),
     1      CONN(NID,2), CONN(NID,3)
          IF (IOS .EQ. 0) THEN
            CONN(NID,4) = 0
          ENDIF
        ENDIF
        IF (IOS .NE. 0) GO TO 950
        IF (NID2 .NE. NID .OR. NN2 .NE. NN) GO TO 950
        DO K=1, NN
          IF (CONN(NID,K) .LT. 1 .OR. CONN(NID,K) .GT. OB_NNODE) THEN
            RL_FAIL = 110
            RL_ARMED = 1
            WRITE(7,*) 'A6-OBSTACLE: connectivity node out of range, ',
     1        'phys=', NID, ' local=', K, ' nid=', CONN(NID,K)
            GO TO 970
          ENDIF
        ENDDO
        DO K=1, NN-1
          IF (CONN(NID,K+1) .EQ. 0) THEN
            RL_FAIL = 110
            RL_ARMED = 1
            GO TO 970
          ENDIF
        ENDDO
        JTYPE_E(NID) = JT
        NNODE_E(NID) = NN
        IH3 = IMIX8(IH3, INT(JT,8))
        IH3 = IMIX8(IH3, INT(NN,8))
        DO K=1, 4
          IH3 = IMIX8(IH3, INT(CONN(NID,K),8))
        ENDDO
      ENDDO
      READ(92,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 960
      IF (TRIM(LINE) .NE. 'ENDOFCONN') GO TO 950
      READ(92,'(A)',IOSTAT=IOS) LINE
      IF (IOS .NE. 0) GO TO 960
      IF (TRIM(LINE) .NE. 'ENDOFOBSTACLE') GO TO 950
      READ(92,'(A)',END=4679,ERR=950,IOSTAT=IOS) LINE
      GO TO 950
 4679 CONTINUE
C     ---- declared digests ------------------------------------------
      WRITE(CH2,'(Z16.16)') IH2
      WRITE(CH3,'(Z16.16)') IH3
      IF (TRIM(DDG) .NE. CH2) THEN
        RL_FAIL = 113
        RL_ARMED = 1
        WRITE(7,*) 'A6-OBSTACLE: obstacle digest mismatch, declared=',
     1    TRIM(DDG), ' computed=', CH2
        GO TO 970
      ENDIF
      IF (TRIM(CDG) .NE. CH3) THEN
        RL_FAIL = 112
        RL_ARMED = 1
        WRITE(7,*) 'A6-OBSTACLE: connectivity digest mismatch, ',
     1    'declared=', TRIM(CDG), ' computed=', CH3
        GO TO 970
      ENDIF
      NBAD = 0
      DO I=1, OB_NNODE
        IF (NACC(I) .EQ. 0) NBAD = NBAD + 1
      ENDDO
      IF (NBAD .GT. 0) THEN
        RL_FAIL = 108
        RL_ARMED = 1
        WRITE(7,*) 'A6-OBSTACLE: nodes without a bound record, count=',
     1    NBAD
        GO TO 970
      ENDIF
      OB_DIG = IH2
      OB_CONNDIG = IH3
C     ---- 64-bit binding of the artifact byte digest ------------------
C     Equivalent to IHASH_STR(0, ART): the trailing-blank-trimmed
C     characters of the 64-character SHA-256 string are mixed into a
C     zero seed with the same IMIX8 rule.  Computed inline so that the
C     binding does not depend on a cross-unit CHARACTER*(*) call.
      OB_ARTDIG = 0
      NA = 0
      DO I=64, 1, -1
        IF (ART(I:I) .NE. ' ') THEN
          NA = I
          GO TO 420
        ENDIF
      ENDDO
  420 CONTINUE
      DO I=1, NA
        OB_ARTDIG = IMIX8(OB_ARTDIG, INT(ICHAR(ART(I:I)),8))
      ENDDO
      OB_LOADED = 1
      OB_ACTIVE = 1
      OB_NSEEN = 0
      OB_NSEEN_E = 0
      OB_ATTEMPT = 1
      DO K=1, N_CAPACITY
        EEVAL(K) = 0
      ENDDO
C     EXP_V5 Defect-E fix: in FRESH/transfer mode (RL_STAGE .NE. 2),
C     initialize DN_C/DN_T and SV_PHASE_COMMITTED/TRIAL from D_LB_N
C     (zero for fresh C00; transferred d for receiver Hold).
      IF (RL_STAGE .NE. 2) THEN
        DO I=1, OB_NNODE
          DN_C(I) = D_LB_N(I)
          DN_T(I) = D_LB_N(I)
        ENDDO
        DO K=1, OB_NELEM
          D_SUM = 0.D0
          DO I=1, NNODE_E(K)
            D_SUM = D_SUM + D_LB_N(CONN(K, I))
          ENDDO
          SV_PHASE_COMMITTED(K) = D_SUM / DBLE(NNODE_E(K))
          SV_PHASE_TRIAL(K)     = SV_PHASE_COMMITTED(K)
        ENDDO
      ENDIF
      CLOSE(92)
      WRITE(7, 900) OB_NNODE, OB_NELEM, TRIM(ART)
  900 FORMAT('A6-EXP_V1: obstacle authenticated, nnode=',I8,
     1       ' nelem=',I8,' artifact_sha256=',A64)
      WRITE(7, 901) OB_DIG, OB_CONNDIG, OB_ARTDIG
  901 FORMAT('A6-EXP_V1: obstacle digests, d_lb=',I20,
     1       ' conn=',I20,' artifact=',I20)
      RETURN
  950 CONTINUE
      RL_FAIL = 103
      RL_ARMED = 1
      WRITE(7,*) 'A6-OBSTACLE: artifact malformed'
      GO TO 970
  960 CONTINUE
      RL_FAIL = 114
      RL_ARMED = 1
      WRITE(7,*) 'A6-OBSTACLE: artifact truncated'
      GO TO 970
  970 CONTINUE
      CLOSE(92)
      RETURN
      END


C ======================================================================
C A6 EXP_V1 content anchor of THIS source identity
C ======================================================================
      SUBROUTINE IA6_ANCHOR(OUT)
C     EXP_V1: the anchor is the SHA-256 of THIS source file with the 64
C     hex digits assigned below replaced by 64 '0' characters.  It is a
C     content hash of the compiled source and cannot be satisfied by any
C     other build (frozen CE8D5EDC, RC-03 V4 92D1A3EC or r5 E72E00D3).
      CHARACTER*64 OUT
      OUT = '22520AA46EF696D38076959E1EDDCB4A'//
     1      '6323CFADC55179C69F65E5B34624C111'
      RETURN
      END
