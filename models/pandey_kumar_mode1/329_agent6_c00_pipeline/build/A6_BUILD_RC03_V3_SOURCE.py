# -*- coding: utf-8 -*-
"""A6_BUILD_RC03_V3_SOURCE.py

Deterministically builds the RC-03 hardened experimental UEL

    restart_variant_rc03/f42_mixed_uel_restart_aware_rc03_v3.for

from the FROZEN production baseline

    models/pandey_kumar_mode1/325_c22_restart_investigation/
        prospective_prep/f42_mixed_uel.for   sha256 CE8D5EDC...

The frozen file is opened READ-ONLY.  The builder performs exactly the
following splices (all of them inside the two frozen regions that the A6
review has already authorised: frozen lines 88-156 = the UEXTERNALDB LOP
dispatch, and frozen line 249 = the KSTEP==1 SVARS load gate), plus pure
insertions (a header block, extra declarations, the RC-03 UEL lifecycle
guard, and the lifecycle helper subroutines appended after UMAT).

Every generated Fortran line is validated for fixed-form rules:
  * no tabs
  * column 6 blank or a continuation digit
  * statement field non-empty
  * <= 72 columns (Abaqus .for portability)
Segments 1..9 of A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1 are produced by this
same script.

Usage:  python A6_BUILD_RC03_V3_SOURCE.py [--check]
"""
from __future__ import print_function

import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(HERE, ".."))
REPO = os.path.abspath(os.path.join(PKG, "..", "..", ".."))

FROZEN_REL = "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/f42_mixed_uel.for"
FROZEN_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
OUT_REL = "models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03/f42_mixed_uel_restart_aware_rc03_v3.for"

# ----------------------------------------------------------------------
# 1. header block (inserted immediately before SUBROUTINE UEXTERNALDB)
# ----------------------------------------------------------------------
HDR = """C ======================================================================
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
C RC-03 HARDENING (lifecycle and provenance only; no constitutive change)
C  RC03-A explicit authenticated execution mode.  Every process must find
C         the ASCII descriptor cb_exec_mode_v2.txt in GETOUTDIR that
C         declares exactly one of FRESH or RESTART plus the job name, the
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
C         mechanism (RL_FAIL + RL_ARMED -> UEL CALL XIT, or XIT directly).
C  RC03-E the snapshot contains ONLY SV_*_COMMITTED (never trial state
C         and never SVARS), is written only after an actually accepted
C         increment of step 1, binds step, increment and both times,
C         records every physical element identity 1..NREC and its element
C         type mask and mesh digest, is re-read and re-validated before
C         publication, and is published by a finalised self-digested
C         ASCII receipt manifest written LAST.
C  RC03-F the restoration directory is resolved explicitly (GETOUTDIR when
C         pred_dir=SAME, otherwise the declared predecessor directory) and
C         the resolved receipt and snapshot paths must equal the paths the
C         receipt itself declares.  GETOUTDIR is never assumed to identify
C         the predecessor directory.
C  RC03-G the sequential-unformatted record marker size is measured at
C         run time and bound into the snapshot and into the receipt.
C
C NOT changed: constitutive equations, PROPS semantics, E_GC, E_L0,
C   tolerances, irreversibility logic, SVARS write layout, UMAT companion
C   output contract, element numbering convention and the frozen
C   KSTEP==1 SVARS load path for FRESH analyses.
C   LRESTART is NOT used as a restart indicator (the Abaqus 2024 header
C   defines it as "whether restart file is being written in this
C   increment").
C ======================================================================
"""

# ----------------------------------------------------------------------
# 2. extra declarations inserted into UEXTERNALDB (DC1), UEL (DC2) and the
#    helpers (DC3 differs by routine: only the blocks the routine needs)
# ----------------------------------------------------------------------
DECL_RLC = """C ---- A6 RC-03 lifecycle COMMON ---------------------------------------
      INTEGER RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1        RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      COMMON /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,
     1       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
      DOUBLE PRECISION RL_WT1, RL_WT2
      COMMON /CB_RLC_T/ RL_WT1, RL_WT2
"""

DECL_I4I8 = """      INTEGER RL_SEEN(N_CAPACITY), RL_ETYPE(N_CAPACITY)
      COMMON /CB_RLC_I4/ RL_SEEN, RL_ETYPE
      INTEGER*8 RL_CDIG(N_CAPACITY), RL_CDIG_R(N_CAPACITY)
      COMMON /CB_RLC_I8/ RL_CDIG, RL_CDIG_R
"""

DECL_RLC2 = """C ---- A6 RC-03 execution-mode / snapshot COMMON ----------------------
      INTEGER RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB,
     1        RL_NEVAL, RL_LASTK, RL_SBYTES
      COMMON /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD,
     1        RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
"""

DECL_RLC_C = """      CHARACTER*64 RL_JOB, RL_PRED
      CHARACTER*512 RL_PREDDIR
      COMMON /CB_RLC_C/ RL_JOB, RL_PRED, RL_PREDDIR
"""

DECL_LOCAL = """C ---- A6 RC-03 local element-digest state ---------------------------
      INTEGER II, JJ
      INTEGER*8 IH, IMIX8, IB
      DOUBLE PRECISION DV
      EQUIVALENCE (DV, IB)
"""

# ----------------------------------------------------------------------
# 3. RC-03 lifecycle dispatch replacing frozen lines 88-156
# ----------------------------------------------------------------------
DISPATCH = """C ======================================================================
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
"""

# ----------------------------------------------------------------------
# 4. RC-03 UEL lifecycle guard (inserted after the PHYSIDX bounds check)
# ----------------------------------------------------------------------
UELGUARD = """C ======================================================================
C A6 RC-03 LIFECYCLE GUARD.  No constitutively active evaluation of any
C layer is permitted unless this process holds an authenticated lifecycle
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

"""

# ----------------------------------------------------------------------
# 5. helper subroutines appended after the frozen UMAT
# ----------------------------------------------------------------------
HELPERS = """C ======================================================================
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
C     RC03-A: probe for an accepted-hold receipt manifest.  Used to REFUSE
C     a fresh-declared job that would otherwise overwrite accepted state.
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
C     RC03-A: authenticate the declared execution mode (FRESH / RESTART).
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
C     finalised, self-digested ASCII receipt manifest written LAST is the
C     publication token.  A consumer accepts the pair only when the
C     payload passes the header/trailer sentinel, value digest, full-file
C     byte accounting, element-identity and mesh-digest checks AND the
C     receipt is present, self-digest-consistent, ENDOFRECEIPT-terminated
C     and bound to that exact payload, job, step, increment and path.
C     A process killed during the payload write leaves no receipt and the
C     pair is refused; a process killed during the receipt write leaves a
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
C     snapshot payload.  Fills the state arrays with the validated image.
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
C     RC03-F: bind the receipt manifest to the snapshot actually read and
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
"""

# ----------------------------------------------------------------------
# 6. splice engine
# ----------------------------------------------------------------------
ANCHOR_DECL_UEXTLDB = "      INTEGER L_OUTDIR\n"
ANCHOR_UEL_DECL = "      DOUBLE PRECISION E_FRAC_ELEM, VOL_ELEM, PSI_E_PT, E_ELAS_ELEM\n"
ANCHOR_KSTEP_GATE = "        IF (KSTEP .EQ. 1 .AND. KINC .LE. 1) THEN\n"
ANCHOR_BOUNDS_ENDIF = ("     1    ' JELEM=', JELEM, ' JTYPE=', JTYPE, "
                       "' N_PHYS=', N_PHYS\n        CALL XIT\n      ENDIF\n")
ANCHOR_UEXTERNALDB = "      SUBROUTINE UEXTERNALDB(LOP,LRESTART,TIME,DTIME,KSTEP,KINC)\n"
ANCHOR_LOP0 = "      IF (LOP .EQ. 0) THEN\n"
ANCHOR_RET = "\n      RETURN\n      END\n"
ANCHOR_FILE_END = "      RETURN\n      END\n"


def fail(msg):
    sys.stderr.write("A6-BUILD-RC03 FAILED: %s\n" % msg)
    sys.exit(1)


def wrap_comments(text, width=72):
    """Deterministically fold 'C' comment lines wider than `width` columns.
    Only comment lines are folded; statements are never touched."""
    out = []
    for line in text.split("\n"):
        if line[:1] != "C" or len(line) <= width:
            out.append(line)
            continue
        body = line[1:]
        k = 0
        while k < len(body) and body[k] == " ":
            k += 1
        indent = body[:k]
        words = [w for w in body[k:].split(" ") if w]
        cur = indent
        for w in words:
            if len(cur) + len(w) + 1 > width and cur.strip():
                out.append("C" + cur.rstrip())
                cur = indent
            cur = cur + w + " "
        out.append("C" + cur.rstrip())
    return "\n".join(out)


def validate_fixed_form(text, tag):
    for n, line in enumerate(text.split("\n"), 1):
        if "\t" in line:
            fail("%s line %d contains a TAB" % (tag, n))
        if len(line) > 72 and line[:1] != "C":
            fail("%s line %d is %d columns (>72): %r"
                 % (tag, n, len(line), line))
        if line[:1] == "C" or line[:1] == "*":
            continue
        if line.strip() == "":
            continue
        if line[5:6] not in (" ", "1", "2", "3", "4", "5", "6", "7", "8", "9"):
            fail("%s line %d has an illegal column 6: %r"
                 % (tag, n, line))
        if line[6:].strip() == "":
            fail("%s line %d has an empty statement field: %r"
                 % (tag, n, line))
    # a continuation line may not be the first statement line
    prev_cont = False
    for n, line in enumerate(text.split("\n"), 1):
        if line[:1] == "C" or line.strip() == "":
            prev_cont = False
            continue
        cont = line[5:6] != " "
        if cont and not prev_cont:
            fail("%s line %d is an orphan continuation: %r"
                 % (tag, n, line))
        prev_cont = True


def build():
    frozen_path = os.path.join(REPO, FROZEN_REL)
    raw = open(frozen_path, "rb").read()
    sha = hashlib.sha256(raw).hexdigest().upper()
    if sha != FROZEN_SHA:
        fail("frozen baseline digest %s != %s" % (sha, FROZEN_SHA))
    text = raw.decode("latin-1")
    crlf = "\r\n" in text
    norm = text.replace("\r\n", "\n")

    for tag, blk in (("HDR", HDR), ("DISPATCH", DISPATCH), ("UELGUARD", UELGUARD),
                     ("HELPERS", HELPERS), ("DECL_RLC", DECL_RLC),
                     ("DECL_I4I8", DECL_I4I8), ("DECL_RLC2", DECL_RLC2),
                     ("DECL_RLC_C", DECL_RLC_C), ("DECL_LOCAL", DECL_LOCAL)):
        validate_fixed_form(wrap_comments(blk), tag)
    HDR_ = wrap_comments(HDR)
    DISPATCH_ = wrap_comments(DISPATCH)
    UELGUARD_ = wrap_comments(UELGUARD)
    HELPERS_ = wrap_comments(HELPERS)
    DECL_RLC_ = wrap_comments(DECL_RLC)
    DECL_I4I8_ = wrap_comments(DECL_I4I8)
    DECL_RLC2_ = wrap_comments(DECL_RLC2)
    DECL_RLC_C_ = wrap_comments(DECL_RLC_C)
    DECL_LOCAL_ = wrap_comments(DECL_LOCAL)
    DECL_UEXTLDB = DECL_RLC_ + DECL_RLC2_ + DECL_RLC_C_
    DECL_UEL = DECL_RLC_ + DECL_I4I8_ + DECL_RLC2_ + DECL_RLC_C_ + DECL_LOCAL_
    validate_fixed_form(DECL_UEXTLDB, "DECL_UEXTLDB")
    validate_fixed_form(DECL_UEL, "DECL_UEL")

    if norm.count(ANCHOR_UEXTERNALDB) != 1:
        fail("UEXTERNALDB anchor not unique")
    if norm.count(ANCHOR_DECL_UEXTLDB) != 1:
        fail("UEXTERNALDB declaration anchor not unique")
    if norm.count(ANCHOR_UEL_DECL) != 1:
        fail("UEL declaration anchor not unique")
    if norm.count(ANCHOR_KSTEP_GATE) != 1:
        fail("KSTEP==1 gate anchor not unique")
    if norm.count(ANCHOR_BOUNDS_ENDIF) != 1:
        fail("PHYSIDX bounds-check anchor not unique")

    # (1) header block before SUBROUTINE UEXTERNALDB
    norm = norm.replace(ANCHOR_UEXTERNALDB, HDR_ + ANCHOR_UEXTERNALDB, 1)

    # (2) extra declarations into UEXTERNALDB
    norm = norm.replace(ANCHOR_DECL_UEXTLDB,
                        ANCHOR_DECL_UEXTLDB + DECL_UEXTLDB, 1)

    # (3) replace the frozen LOP dispatch (frozen lines 88-156)
    i0 = norm.index(ANCHOR_LOP0)
    i1 = norm.index(ANCHOR_RET, i0)
    norm = norm[:i0] + DISPATCH_ + norm[i1:]

    # (4) extra declarations into UEL
    norm = norm.replace(ANCHOR_UEL_DECL,
                        ANCHOR_UEL_DECL + DECL_UEL, 1)

    # (5) RC-03 UEL guard after the PHYSIDX bounds check
    norm = norm.replace(ANCHOR_BOUNDS_ENDIF, ANCHOR_BOUNDS_ENDIF + UELGUARD_, 1)

    # (6) frozen line 249: SVARS load gate is restricted to the FRESH path
    norm = norm.replace(
        ANCHOR_KSTEP_GATE,
        "        IF (RL_STAGE .EQ. 1 .AND. KSTEP .EQ. 1 .AND.\n"
        "     1      KINC .LE. 1) THEN\n", 1)

    # (7) append the RC-03 helpers at the very end of the file
    if not norm.endswith("\n"):
        fail("frozen file does not end with a newline")
    norm = norm + "\n" + HELPERS_

    # (8) whole-file fixed-form validation of the assembled source
    validate_fixed_form(norm, "ASSEMBLED")

    out = norm.replace("\n", "\r\n") if crlf else norm
    return out, crlf


def main():
    out, crlf = build()
    outp = os.path.join(REPO, OUT_REL)
    if "--check" in sys.argv:
        if not os.path.exists(outp):
            fail("--check: %s does not exist" % OUT_REL)
        cur = open(outp, "rb").read()
        if cur != out.encode("latin-1"):
            fail("--check: %s differs from the deterministic build" % OUT_REL)
        print("A6-BUILD-RC03: --check OK %s" % OUT_REL)
        return
    d = os.path.dirname(outp)
    if not os.path.isdir(d):
        os.makedirs(d)
    with open(outp, "wb") as fh:
        fh.write(out.encode("latin-1"))
    raw = out.encode("latin-1")
    print("A6-BUILD-RC03: wrote %s" % OUT_REL)
    print("  bytes   : %d" % len(raw))
    print("  lines   : %d" % out.count("\n"))
    print("  crlf    : %s" % crlf)
    print("  sha256  : %s" % hashlib.sha256(raw).hexdigest().upper())


if __name__ == "__main__":
    main()
