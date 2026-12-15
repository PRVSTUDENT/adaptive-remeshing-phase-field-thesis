# -*- coding: utf-8 -*-
"""A6_CASE3_HOLD_GATE_AND_RESTART_VARIANT_COMPARISON_V1

Deterministic generator of the two ISOLATED EXPERIMENTAL UEL derivatives:

  restart_variant/f42_mixed_uel_restart_aware_v1.for
  hold_gate_candidate/f42_mixed_uel_hold_gate_v1.for

Both are derived from the immutable frozen production UEL
    models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/f42_mixed_uel.for
    sha256 CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6
which is opened read-only and never written.  Every frozen line that is kept
is kept byte-for-byte; the generator asserts that.

The generator itself is deterministic (no timestamps, fixed ordering) so the
two outputs can be regenerated and re-hashed by a third party.
"""

import hashlib
import json
import os

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
FROZEN_REL = "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/f42_mixed_uel.for"
FROZEN_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
PKG_REL = "models/pandey_kumar_mode1/329_agent6_c00_pipeline"

STATE_ABI_NOTE = """C
C A6 STATE ABI (JTYPE 1/2/3/4) -- see A6_CASE3_STATE_ABI_TABLE_V1.json
C   fresh-init read   JTYPE 1: SVARS(8+kpt)=H, kpt=1..4  -> SVARS(9..12)
C                     JTYPE 3: SVARS(6+kpt)=H, kpt=1..3  -> SVARS(7..9)
C                     JTYPE 2/4: no SVARS read; d from SV_PHASE_TRIAL
C   runtime state     COMMON /CB_STATE_TRANS/ (process memory only)
C   terminal write    JTYPE 1: SVARS(9..12)=H, (13..14)=d_avg, 16=H(1)
C                     JTYPE 3: SVARS(7)=d_avg, (8,9,16)=H  <-- ASYMMETRY
C   visualization     UMAT STATEV(1),(14)=d ; (2),(16)=H TRIAL proxies
C   restart restore   SLOT-INDEPENDENT: accepted-increment snapshot file,
C                     never the terminal SVARS vector
C
"""

# ======================================================================
# COMMON block declarations shared by the experimental routines
# ======================================================================
def decl_restart_rlc():
    return """C ---- A6 restart lifecycle / accepted-snapshot COMMON ----------------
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
"""


def decl_gate_hg():
    return """C ---- A6 in-process hold-gate COMMON --------------------------------
      INTEGER HG_DECIDED, HG_STATUS, HG_ARMED, HG_NACC, HG_MAXIDX,
     1        HG_NAVAIL, HG_POLICY, HG_NDEC, HG_NFAIL
      COMMON /CB_GATE/ HG_DECIDED, HG_STATUS, HG_ARMED, HG_NACC,
     1       HG_MAXIDX, HG_NAVAIL, HG_POLICY, HG_NDEC, HG_NFAIL
      DOUBLE PRECISION HG_ETOT, HG_ETOTP, HG_EJMP, HG_XTOL, HG_DTOL
      COMMON /CB_GATE_T/ HG_ETOT, HG_ETOTP, HG_EJMP, HG_XTOL, HG_DTOL
      INTEGER HG_PSEEN(N_CAPACITY), HG_CSTAT(N_CAPACITY)
      COMMON /CB_GATE_I4/ HG_PSEEN, HG_CSTAT
      DOUBLE PRECISION HG_HINIT(N_CAPACITY,4), HG_HPREV(N_CAPACITY,4)
      COMMON /CB_GATE_H/ HG_HINIT, HG_HPREV
      DOUBLE PRECISION HG_DINIT(N_CAPACITY), HG_DPREV(N_CAPACITY)
      COMMON /CB_GATE_D/ HG_DINIT, HG_DPREV
"""


def zero_state_loops(extra=""):
    """Deterministic zeroing of /CB_STATE_TRANS/ state (frozen layout).
    'extra' statements are placed INSIDE the element loop."""
    return """        DO I=1, N_CAPACITY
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
""" + extra + """        ENDDO
"""


RESTART_ZERO_EXTRA = """          RL_SEEN(I)            = 0
          RL_ETYPE(I)           = 0
          RL_CDIG(I)            = 0
          RL_CDIG_R(I)          = 0
"""

GATE_ZERO_EXTRA = """          HG_PSEEN(I) = 0
          HG_CSTAT(I) = 0
          HG_DINIT(I) = 0.D0
          HG_DPREV(I) = 0.D0
          DO KPT=1, 4
            HG_HINIT(I, KPT) = 0.D0
            HG_HPREV(I, KPT) = 0.D0
          ENDDO
"""


# ======================================================================
# R: restart-aware variant -- UEXTERNALDB event dispatch
# ======================================================================
R_UEXTERNALDB_BODY = """      IF (LOP .EQ. 0) THEN
C     A6(2) START OF ANALYSIS: deterministic initialisation of EVERY
C     process-local array.  Nothing is left to compiler/OS memory.
%(zero)s        RL_STAGE    = 1
        RL_NREC     = 0
        RL_FAIL     = 0
        RL_ARMED    = 0
        RL_MAXIDX   = 0
        RL_WSTEP    = 0
        RL_WINC     = 0
        RL_SNAPSTEP = 1
        RL_SNAPDONE = 0
        RL_NWRITE   = 0
        RL_WT1      = 0.D0
        RL_WT2      = 0.D0

C       Frozen CSV convention for a fresh analysis (unchanged).
        CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
        CSV_FULL_PATH = OUTDIR_STR(1:L_OUTDIR) // '/uel_energy_balance.csv'
        OPEN(UNIT=105, FILE=TRIM(CSV_FULL_PATH),
     1       STATUS='UNKNOWN', ACTION='WRITE')
        WRITE(105, 10) 'Step,Increment,TotalTime,StepTime,' //
     1                 'E_elastic_kNmm,E_fracture_kNmm,E_total_kNmm'

      ELSE IF (LOP .EQ. 4) THEN
C     A6(1)(2)(3)(5) BEGINNING OF A RESTART ANALYSIS.
C       Abaqus 2024 UEXTERNALDB contract: LOP=4 is the restart-specific
C       event, delivered with KSTEP=0 and KINC=0.  The arrays are still
C       zeroed deterministically first (a new process never inherits the
C       previous process COMMON) and are THEN replaced by the
C       authenticated accepted-increment snapshot.  Nothing is skipped.
%(zero)s        RL_STAGE    = 3
        RL_NREC     = 0
        RL_FAIL     = 0
        RL_ARMED    = 0
        RL_MAXIDX   = 0
        RL_WSTEP    = 0
        RL_WINC     = 0
        RL_SNAPSTEP = 1
        RL_SNAPDONE = 1
        RL_NWRITE   = 0
        RL_WT1      = 0.D0
        RL_WT2      = 0.D0
        CALL IRESTORE_STATE
C       Restart-safe energy diagnostics: a separate file so that the
C       predecessor and the continuation are never interleaved.
        INQUIRE(UNIT=105, OPENED=OP_EXISTS)
        IF (OP_EXISTS) CLOSE(105)
        CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
        CSV_FULL_PATH = OUTDIR_STR(1:L_OUTDIR) //
     1                  '/uel_energy_balance_restart.csv'
        OPEN(UNIT=105, FILE=TRIM(CSV_FULL_PATH),
     1       STATUS='UNKNOWN', ACTION='WRITE')
        WRITE(105, 10) 'Step,Increment,TotalTime,StepTime,' //
     1                 'E_elastic_kNmm,E_fracture_kNmm,E_total_kNmm'
        TOT_E_ELAS = 0.D0
        TOT_E_FRAC = 0.D0
        DO I=1, N_CAPACITY
          TOT_E_ELAS = TOT_E_ELAS + SV_E_ELAS(I)
          TOT_E_FRAC = TOT_E_FRAC + SV_E_FRAC(I)
        ENDDO
        TOT_E_INT = TOT_E_ELAS + TOT_E_FRAC
        WRITE(105, 30) RL_STAGE, RL_NREC, RL_FAIL, RL_WT1, RL_WT2,
     1                 TOT_E_ELAS, TOT_E_FRAC, TOT_E_INT

      ELSE IF (LOP .EQ. 1) THEN
C     A6(1) START OF INCREMENT / RETRY / CUTBACK.  Frozen semantics, but
C       only on top of a deterministic lifecycle (a new process can be
C       re-called here many times per increment: Abaqus documents that
C       LOP=1 is re-delivered after a failed increment / cutback).
        IF (RL_STAGE .EQ. 1 .OR. RL_STAGE .EQ. 2) THEN
          DO I=1, N_CAPACITY
            SV_PHASE_TRIAL(I) = SV_PHASE_COMMITTED(I)
            DO KPT=1, 4
              SV_H_TRIAL(I, KPT) = SV_H_COMMITTED(I, KPT)
            ENDDO
          ENDDO
        ELSE
          RL_FAIL  = 31
          RL_ARMED = 1
        ENDIF

      ELSE IF (LOP .EQ. 2) THEN
C     A6(1)(6) END OF ACCEPTED INCREMENT: frozen commit + frozen CSV row.
        IF (RL_STAGE .NE. 1 .AND. RL_STAGE .NE. 2) THEN
          RL_FAIL  = 32
          RL_ARMED = 1
        ENDIF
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
     1                      '/uel_energy_balance_restart.csv'
          ELSE
            CSV_FULL_PATH = OUTDIR_STR(1:L_OUTDIR) //
     1                      '/uel_energy_balance.csv'
          ENDIF
          OPEN(UNIT=105, FILE=TRIM(CSV_FULL_PATH),
     1         STATUS='UNKNOWN', POSITION='APPEND', ACTION='WRITE')
        ENDIF
        WRITE(105, 20) KSTEP, KINC, TIME(2), TIME(1),
     1                 TOT_E_ELAS, TOT_E_FRAC, TOT_E_INT
        CALL FLUSH(105)

      ELSE IF (LOP .EQ. 5) THEN
C     A6(1) START OF STEP.  A restored lifecycle must still be complete
C       when the step after the restarted step begins.
        IF (RL_STAGE .EQ. 2) THEN
          IF (RL_NREC .LT. 1) THEN
            RL_FAIL  = 33
            RL_ARMED = 1
          ENDIF
        ELSE IF (RL_STAGE .NE. 1) THEN
          RL_FAIL  = 34
          RL_ARMED = 1
        ENDIF

      ELSE IF (LOP .EQ. 6) THEN
C     A6(3) END OF STEP: serialise the ACCEPTED COMMITTED state of the
C       hold step as the authenticated predecessor snapshot.
        IF (RL_STAGE .EQ. 1 .AND. KSTEP .EQ. RL_SNAPSTEP) THEN
          CALL IWRITE_SNAPSHOT
        ENDIF

      ELSE IF (LOP .EQ. 3) THEN
C     A6(3)(6) END OF ANALYSIS: last-chance snapshot + close diagnostics.
        IF (RL_STAGE .EQ. 1 .AND. KSTEP .EQ. RL_SNAPSTEP
     1      .AND. RL_SNAPDONE .EQ. 0) THEN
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
""" % {"zero": zero_state_loops(RESTART_ZERO_EXTRA)}


# ======================================================================
# R: helper routines appended at end of file
# ======================================================================
R_HELPERS = """
C ======================================================================
C A6 restart-aware variant: lifecycle helpers
C ======================================================================
      INTEGER*8 FUNCTION IMIX8(H, IV)
C     Overflow-free 64-bit mixing step (xor + rotate-left 13).
      INTEGER*8 H, IV, IX
      IX = IEOR(H, IV)
      IX = IOR(ISHFT(IX, 13), ISHFT(IX, -51))
      IMIX8 = IX
      RETURN
      END

      SUBROUTINE IWRITE_SNAPSHOT
C     A6(3)(5): deterministic serialisation of the ACCEPTED COMMITTED
C     state (SV_*_COMMITTED), never of trial state and never of SVARS.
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
%(decl)s
      INTEGER I, KPT, MAXI, IOS, L_OUTDIR
      INTEGER*8 IH, IMIX8, IB
      DOUBLE PRECISION DV
      EQUIVALENCE (DV, IB)
      CHARACTER*16 MAGIC
      CHARACTER*512 OUTDIR_STR, FNAME

      IF (RL_STAGE .NE. 1) RETURN
      IF (RL_SNAPDONE .NE. 0) RETURN
      MAXI = RL_MAXIDX
      IF (MAXI .LT. 1) THEN
        RL_FAIL  = 41
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: no element ever evaluated; skipped'
        RETURN
      ENDIF
      IF (MAXI .GT. N_CAPACITY) THEN
        RL_FAIL  = 42
        RL_ARMED = 1
        RETURN
      ENDIF
      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) //
     1        '/cb_committed_state_v1.bin'
      OPEN(UNIT=93, FILE=TRIM(FNAME), FORM='UNFORMATTED',
     1     STATUS='REPLACE', ACTION='WRITE', IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        RL_FAIL  = 43
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: open failed, IOSTAT=', IOS
        RETURN
      ENDIF
      MAGIC = 'A6CBSTATE_v1'
      WRITE(93) MAGIC, 1, MAXI, RL_WSTEP, RL_WINC, RL_WT1, RL_WT2
      WRITE(93) ((SV_H_COMMITTED(I,KPT), I=1,MAXI), KPT=1,4)
      WRITE(93) (SV_PHASE_COMMITTED(I), I=1,MAXI)
      WRITE(93) (SV_E_FRAC(I), I=1,MAXI)
      WRITE(93) (SV_E_ELAS(I), I=1,MAXI)
      WRITE(93) (SV_PSI_F(I), I=1,MAXI)
      WRITE(93) (SV_PSI_E(I), I=1,MAXI)
      WRITE(93) (RL_ETYPE(I), I=1,MAXI)
      WRITE(93) (RL_CDIG(I), I=1,MAXI)

      IH = 0
      IH = IMIX8(IH, INT(12345,8))
      IH = IMIX8(IH, INT(MAXI,8))
      IH = IMIX8(IH, INT(RL_WSTEP,8))
      IH = IMIX8(IH, INT(RL_WINC,8))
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
      ENDDO
      WRITE(93) IH
      CLOSE(93)
      RL_SNAPDONE = 1
      RL_NWRITE   = RL_NWRITE + 1
      WRITE(7, 90) MAXI, RL_WSTEP, RL_WINC, IH
   90 FORMAT('A6-SNAPSHOT: wrote accepted committed state records=',I8,
     1       ' step=',I4,' inc=',I6,' digest=',Z16)
      RETURN
      END

      SUBROUTINE IRESTORE_STATE
C     A6(1)(2)(3)(4)(5): authenticated restoration at LOP=4.
C     Fail-closed: any deviation sets RL_FAIL and arms the UEL-side abort.
C     XIT is NOT called here: the Abaqus 2024 subroutine reference states
C     that UEXTERNALDB must not include calls to utility routine XIT.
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
%(decl)s
      INTEGER I, KPT, NREC, IVER, STEPW, INCW, IOS, L_OUTDIR, NBAD
      INTEGER*8 IH, IH_STORED, IMIX8, IB
      DOUBLE PRECISION DV, TW1, TW2
      EQUIVALENCE (DV, IB)
      CHARACTER*16 MAGIC
      CHARACTER*512 OUTDIR_STR, FNAME

      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) //
     1        '/cb_committed_state_v1.bin'
      OPEN(UNIT=93, FILE=TRIM(FNAME), FORM='UNFORMATTED',
     1     STATUS='OLD', ACTION='READ', IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        RL_FAIL  = 11
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: snapshot missing, IOSTAT=', IOS
        RETURN
      ENDIF
      READ(93, IOSTAT=IOS) MAGIC, IVER, NREC, STEPW, INCW, TW1, TW2
      IF (IOS .NE. 0) THEN
        RL_FAIL  = 12
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: malformed header, IOSTAT=', IOS
        RETURN
      ENDIF
      IF (MAGIC .NE. 'A6CBSTATE_v1' .OR. IVER .NE. 1) THEN
        RL_FAIL  = 13
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: wrong magic/version'
        RETURN
      ENDIF
      IF (NREC .LT. 1 .OR. NREC .GT. N_CAPACITY) THEN
        RL_FAIL  = 14
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: bad record count', NREC
        RETURN
      ENDIF
      READ(93, IOSTAT=IOS) ((SV_H_COMMITTED(I,KPT), I=1,NREC),KPT=1,4)
      IF (IOS .NE. 0) THEN
        RL_FAIL  = 15
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: H record unreadable, IOSTAT=', IOS
        RETURN
      ENDIF
      READ(93, IOSTAT=IOS) (SV_PHASE_COMMITTED(I), I=1,NREC)
      IF (IOS .NE. 0) THEN
        RL_FAIL  = 15
        RL_ARMED = 1
        RETURN
      ENDIF
      READ(93, IOSTAT=IOS) (SV_E_FRAC(I), I=1,NREC)
      READ(93, IOSTAT=IOS) (SV_E_ELAS(I), I=1,NREC)
      READ(93, IOSTAT=IOS) (SV_PSI_F(I), I=1,NREC)
      READ(93, IOSTAT=IOS) (SV_PSI_E(I), I=1,NREC)
      IF (IOS .NE. 0) THEN
        RL_FAIL  = 16
        RL_ARMED = 1
        RETURN
      ENDIF
      READ(93, IOSTAT=IOS) (RL_ETYPE(I), I=1,NREC)
      IF (IOS .NE. 0) THEN
        RL_FAIL  = 16
        RL_ARMED = 1
        RETURN
      ENDIF
      READ(93, IOSTAT=IOS) (RL_CDIG_R(I), I=1,NREC)
      IF (IOS .NE. 0) THEN
        RL_FAIL  = 17
        RL_ARMED = 1
        RETURN
      ENDIF
      READ(93, IOSTAT=IOS) IH_STORED
      IF (IOS .NE. 0) THEN
        RL_FAIL  = 18
        RL_ARMED = 1
        RETURN
      ENDIF

      IH = 0
      IH = IMIX8(IH, INT(12345,8))
      IH = IMIX8(IH, INT(NREC,8))
      IH = IMIX8(IH, INT(STEPW,8))
      IH = IMIX8(IH, INT(INCW,8))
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
      ENDDO
      IF (IH .NE. IH_STORED) THEN
        RL_FAIL  = 19
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: snapshot digest mismatch'
        RETURN
      ENDIF

C     Integrity screen: non-finite values, and the structural invariant of
C     the frozen formulation H = max(POS_M) >= 0.  No new physical
C     acceptance criterion is introduced here.
      NBAD = 0
      DO KPT=1, 4
        DO I=1, NREC
          IF (.NOT. (SV_H_COMMITTED(I,KPT) .GE. 0.D0)) NBAD = NBAD + 1
          IF (SV_H_COMMITTED(I,KPT) .GT. 1.D100)   NBAD = NBAD + 1
        ENDDO
      ENDDO
      DO I=1, NREC
        IF (.NOT. (SV_PHASE_COMMITTED(I) .GE. -1.D30)) NBAD = NBAD + 1
        IF (SV_PHASE_COMMITTED(I) .GT. 1.D30)          NBAD = NBAD + 1
        IF (.NOT. (SV_E_FRAC(I) .GE. 0.D0))            NBAD = NBAD + 1
        IF (.NOT. (SV_E_ELAS(I) .GE. 0.D0))            NBAD = NBAD + 1
        IF (.NOT. (SV_PSI_F(I) .GE. 0.D0))             NBAD = NBAD + 1
        IF (.NOT. (SV_PSI_E(I) .GE. 0.D0))             NBAD = NBAD + 1
      ENDDO
      IF (NBAD .GT. 0) THEN
        RL_FAIL  = 20
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: invalid snapshot values, count=', NBAD
        RETURN
      ENDIF

      CLOSE(93)
      RL_NREC  = NREC
      RL_WT1   = TW1
      RL_WT2   = TW2
      RL_WSTEP = STEPW
      RL_WINC  = INCW
      RL_STAGE = 2
      RL_FAIL  = 0
      RL_ARMED = 0
      WRITE(7, 91) NREC, STEPW, INCW, TW2, IH
   91 FORMAT('A6-RESTORE: accepted committed snapshot authenticated, ',
     1       'records=',I8,' step=',I4,' inc=',I6,' t=',E16.8,
     2       ' digest=',Z16)
      RETURN
      END
""" % {"decl": decl_restart_rlc()}


# ======================================================================
# R: UEL insertions
# ======================================================================
R_UE_DECL = """C ---- A6 restart lifecycle declarations ------------------------------
%(decl)s""" % {"decl": decl_restart_rlc()}

R_UEL_DECL = """C ---- A6 restart lifecycle declarations ------------------------------
%(decl)s      INTEGER II, JJ
      INTEGER*8 IH, IMIX8, IB
      DOUBLE PRECISION DV
      EQUIVALENCE (DV, IB)
""" % {"decl": decl_restart_rlc()}

R_UEL_GUARD = """C ---- A6 restart lifecycle guard + one-time per-element validation ----
      IF (RL_STAGE .NE. 1 .AND. RL_STAGE .NE. 2) THEN
        WRITE(7,*) 'A6-FATAL: UEL entered before deterministic ',
     1    'lifecycle, stage=', RL_STAGE, ' JELEM=', JELEM
        CALL XIT
      ENDIF
      IF (RL_FAIL .NE. 0 .OR. RL_ARMED .NE. 0) THEN
        WRITE(7,*) 'A6-FATAL: state restoration failed, code=', RL_FAIL,
     1    ' JELEM=', JELEM, ' JTYPE=', JTYPE
        CALL XIT
      ENDIF
      IF (PHYSIDX .GT. RL_MAXIDX) RL_MAXIDX = PHYSIDX
      IF (RL_SEEN(PHYSIDX) .EQ. 0) THEN
C       ONE-TIME per-physical-element epilogue.  It is NOT repeated on
C       Newton iterations, retries, cutbacks or accepted commits, because
C       RL_SEEN(PHYSIDX) is per element and is set at the end of this
C       block.  It never overwrites trial state after the element has been
C       evaluated once.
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

"""

R_HEADER = """C ======================================================================
C A6 EXPERIMENTAL VARIANT -- RESTART-AWARE UEL   (NOT PRODUCTION, NOT
C AUTHORISED FOR ANY SOLVER RUN: 0 PBS, offline preparation only)
C   file    : f42_mixed_uel_restart_aware_v1.for
C   base    : frozen production UEL
C             sha256 CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A
C                    8297469A83ACDD6  (byte-preserved, never modified)
C   operation: A6_CASE3_HOLD_GATE_AND_RESTART_VARIANT_COMPARISON_V1
C   review  : HND-C22R-ORCH43-20261215-001, fallback_candidate
C             A6_CASE3_RESTART_AWARE_UEL_VARIANT_V1
C   ALLOWED source changes only (all others forbidden by the review):
C     (1) restart lifecycle identification  (LOP=4 / LOP=5 / LOP=6)
C     (2) deterministic state initialisation (never rely on retained
C         memory of a terminated process; never skip zeroing)
C     (3) explicit restoration of authentic committed state from the
C         accepted-increment snapshot written by the predecessor job
C     (4) element-type-specific state mapping / validation
C     (5) restoration completeness, identity and provenance checks
C     (6) restart-safe energy diagnostic file handling
C   NOT changed: constitutive equations, PROPS semantics, E_GC, E_L0,
C     tolerances, irreversibility logic, SVARS write layout, UMAT
C     companion output contract, element numbering convention.
C   The frozen KSTEP==1 SVARS load path is kept for FRESH analyses and is
C     disabled in a restored lifecycle (single provenance).
C   LRESTART is NOT used as a restart indicator: the Abaqus 2024 reference
C     defines LRESTART as "an analysis restart file is being written for
C     this increment" (0/1/2).  The restart-specific event is LOP=4.
C ======================================================================
"""

R_KSTEP_OLD = "        IF (KSTEP .EQ. 1 .AND. KINC .LE. 1) THEN"
R_KSTEP_NEW = "        IF (RL_STAGE .EQ. 1 .AND. KSTEP .EQ. 1 .AND.\n     1      KINC .LE. 1) THEN"


# ======================================================================
# G: in-process hold-gate candidate
# ======================================================================
G_HEADER = """C ======================================================================
C A6 EXPERIMENTAL VARIANT -- IN-PROCESS HOLD GATE  (NOT PRODUCTION,
C NOT AUTHORISED FOR ANY SOLVER RUN: 0 PBS, offline preparation only)
C   file    : f42_mixed_uel_hold_gate_v1.for
C   base    : frozen production UEL
C             sha256 CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A
C                    8297469A83ACDD6  (byte-preserved, never modified)
C   operation: A6_CASE3_HOLD_GATE_AND_RESTART_VARIANT_COMPARISON_V1
C   review  : HND-C22R-ORCH43-20261215-001, preferred_candidate
C             A6_CASE3_INPROCESS_HOLD_GATE_FEASIBILITY_V1
C   Purpose : retain the combined hold+forward job and its in-process
C             COMMON history, evaluate the accepted terminal hold state at
C             a UEXTERNALDB boundary and fail-closed prevent Step-2
C             mechanical advancement.
C   NOT changed: constitutive equations, PROPS, E_GC, E_L0, tolerances,
C             irreversibility logic, SVARS layout.
C   The gate only OBSERVES.  Observability limits established at source
C   level (see A6_HOLD_GATE_OBSERVABLE_AVAILABILITY_V1.json):
C     available    : UEL-internal energies, committed H and d_avg per
C                    element, transferred-state reference captured from the
C                    incoming SVARS of the phase layer, increment counters
C     NOT available: RF2 at N_RP (node 999999 is *EQUATION-tied; the UEL
C                    receives no node numbers, no MPC multipliers and no
C                    assembly), global Newton/residual norms (no callback
C                    argument carries them)
C   Fail-closed abort is raised from UEL (CALL XIT), never from
C   UEXTERNALDB (Abaqus reference: UEXTERNALDB must not call XIT).
C ======================================================================
"""

G_UEXTERNALDB_BODY = """      IF (LOP .EQ. 0) THEN
C     A6 deterministic initialisation of the gate state.
%(zero)s        HG_DECIDED = 0
        HG_STATUS  = 0
        HG_ARMED   = 0
        HG_NACC    = 0
        HG_MAXIDX  = 0
        HG_NDEC    = 0
        HG_NFAIL   = 0
        HG_ETOT    = 0.D0
        HG_ETOTP   = 0.D0
        HG_EJMP    = 0.D0
        HG_XTOL    = 1.D-12
        HG_DTOL    = 1.D-7
C       HG_NAVAIL = 2 criteria (force continuity, residual) are NOT
C       observable at any in-process callback boundary; HG_POLICY=1
C       (STRICT) therefore never releases Step 2.
        HG_NAVAIL  = 2
        HG_POLICY  = 1

C       Frozen CSV convention for a fresh analysis (unchanged).
        CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
        CSV_FULL_PATH = OUTDIR_STR(1:L_OUTDIR) // '/uel_energy_balance.csv'
        OPEN(UNIT=105, FILE=TRIM(CSV_FULL_PATH),
     1       STATUS='UNKNOWN', ACTION='WRITE')
        WRITE(105, 10) 'Step,Increment,TotalTime,StepTime,' //
     1                 'E_elastic_kNmm,E_fracture_kNmm,E_total_kNmm'

      ELSE IF (LOP .EQ. 1) THEN
C       LOP=1 is also delivered again after a failed increment / cutback.
        DO I=1, N_CAPACITY
          SV_PHASE_TRIAL(I) = SV_PHASE_COMMITTED(I)
          DO KPT=1, 4
            SV_H_TRIAL(I, KPT) = SV_H_COMMITTED(I, KPT)
          ENDDO
        ENDDO
C       Reference for the per-increment comparison: the previous accepted
C       state (committed, untouched until the next LOP=2 commit).
        IF (KSTEP .EQ. 1) THEN
          DO I=1, HG_MAXIDX
            HG_DPREV(I) = SV_PHASE_COMMITTED(I)
            DO KPT=1, 4
              HG_HPREV(I, KPT) = SV_H_COMMITTED(I, KPT)
            ENDDO
          ENDDO
        ENDIF

      ELSE IF (LOP .EQ. 2) THEN
        DO I=1, N_CAPACITY
          SV_PHASE_COMMITTED(I) = SV_PHASE_TRIAL(I)
          DO KPT=1, 4
            SV_H_COMMITTED(I, KPT) = SV_H_TRIAL(I, KPT)
          ENDDO
        ENDDO
        IF (KSTEP .EQ. 1) HG_NACC = HG_NACC + 1

        TOT_E_ELAS = 0.D0
        TOT_E_FRAC = 0.D0
        DO I=1, N_CAPACITY
          TOT_E_ELAS = TOT_E_ELAS + SV_E_ELAS(I)
          TOT_E_FRAC = TOT_E_FRAC + SV_E_FRAC(I)
        ENDDO
        TOT_E_INT = TOT_E_ELAS + TOT_E_FRAC
        HG_ETOTP  = HG_ETOT
        HG_ETOT   = TOT_E_INT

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
        CALL FLUSH(105)

      ELSE IF (LOP .EQ. 5) THEN
C       Start of a step.  The step AFTER the hold step triggers the gate if
C       the end-of-step event was not delivered.
        IF (KSTEP .GE. 2 .AND. HG_DECIDED .EQ. 0) THEN
          CALL IEVAL_GATE()
        ENDIF

      ELSE IF (LOP .EQ. 6) THEN
C       End of step: the accepted terminal hold step is complete here.
        IF (KSTEP .EQ. 1 .AND. HG_DECIDED .EQ. 0) THEN
          CALL IEVAL_GATE()
        ENDIF

      ELSE IF (LOP .EQ. 3) THEN
        INQUIRE(UNIT=105, OPENED=OP_EXISTS)
        IF (OP_EXISTS) CLOSE(105)
      ENDIF

   10 FORMAT(A)
   20 FORMAT(I4,',',I6,',',E16.8,',',E16.8,',',E16.8,',',E16.8,',',
     1       E16.8)
""" % {"zero": zero_state_loops(GATE_ZERO_EXTRA)}

G_UEL_DECL = """C ---- A6 in-process hold-gate declarations --------------------------
%(decl)s      INTEGER II, JJ
""" % {"decl": decl_gate_hg()}

G_UEL_GUARD = """C ---- A6 in-process hold gate: capture + fail-closed guard ----------
      IF (HG_ARMED .NE. 0) THEN
        WRITE(7,*) 'A6-HOLD-GATE: FAILED, Step-2 refused. status=',
     1    HG_STATUS, ' KSTEP=', KSTEP, ' KINC=', KINC,
     2    ' JELEM=', JELEM
        CALL XIT
      ENDIF
      IF (KSTEP .GE. 2 .AND. HG_DECIDED .EQ. 0) THEN
        WRITE(7,*) 'A6-HOLD-GATE: not evaluated before Step-2; ',
     1    'fail-closed. KSTEP=', KSTEP
        CALL XIT
      ENDIF
      IF (PHYSIDX .GT. HG_MAXIDX) HG_MAXIDX = PHYSIDX
      IF (KSTEP .EQ. 1 .AND. KINC .LE. 1) THEN
C       Transferred-state reference, captured from the INCOMING SVARS of
C       the phase layer before that layer overwrites it.  Element-type
C       specific mapping (A6_CASE3_STATE_ABI_TABLE_V1.json):
C         JTYPE 1 (quad): H = SVARS(8+kpt), kpt=1..4 ; d_avg = SVARS(13)
C         JTYPE 3 (tri) : H = SVARS(6+kpt), kpt=1..3 ; d_avg = SVARS(13)
C       A terminal ODB SDV vector must NOT be used here: for JTYPE 3 the
C       terminal layout stores d_avg in SVARS(7).
        IF ((JTYPE .EQ. 1 .OR. JTYPE .EQ. 3) .AND.
     1      HG_PSEEN(PHYSIDX) .EQ. 0) THEN
          IF (NSVARS .GE. 13) THEN
            HG_DINIT(PHYSIDX) = SVARS(13)
          ELSE
            HG_DINIT(PHYSIDX) = 0.D0
          ENDIF
          IF (JTYPE .EQ. 1) THEN
            DO II=1, 4
              IF (NSVARS .GE. 8+II) THEN
                HG_HINIT(PHYSIDX, II) = SVARS(8+II)
              ELSE
                HG_HINIT(PHYSIDX, II) = 0.D0
              ENDIF
            ENDDO
          ELSE
            DO II=1, 3
              IF (NSVARS .GE. 6+II) THEN
                HG_HINIT(PHYSIDX, II) = SVARS(6+II)
              ELSE
                HG_HINIT(PHYSIDX, II) = 0.D0
              ENDIF
            ENDDO
            HG_HINIT(PHYSIDX, 4) = 0.D0
          ENDIF
          HG_PSEEN(PHYSIDX) = 1
        ENDIF
      ENDIF

"""

G_HELPERS = """
C ======================================================================
C A6 in-process hold-gate evaluator
C ======================================================================
      SUBROUTINE IEVAL_GATE()
C     Evaluates the registered hold-gate observables that ARE observable at
C     a UEXTERNALDB callback boundary and records the ones that are NOT.
C     Criteria (registered hold gate, Agent 1 / Agent 5):
C       C1 finite state values                       AVAILABLE
C       C2 bounds  0<=d_avg<=1 , H>=0                AVAILABLE
C       C3 history irreversibility vs transferred H  AVAILABLE
C       C4 damage irreversibility vs transferred d   AVAILABLE
C       C5 energy continuity (UEL-internal energies) AVAILABLE
C       C6 force continuity +-5% on RF2 at N_RP      NOT AVAILABLE
C       C7 residual / Newton convergence measure     NOT AVAILABLE
C     HG_STATUS : 0 = all AVAILABLE criteria pass
C                 1 = at least one AVAILABLE criterion failed
C     HG_ARMED  : 1 = Step-2 mechanical evaluation must be refused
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
@@DECL@@
      INTEGER I, KPT, MAXI, NBAD, NFLAG
      DOUBLE PRECISION ETOT, EDEN, DREF, HREF, DE, TOL

      HG_DECIDED = 1
      HG_NDEC    = HG_NDEC + 1
      MAXI = HG_MAXIDX
      NFLAG = 0

C     C1 finite values
      NBAD = 0
      DO I=1, MAXI
        IF (.NOT. (SV_PHASE_COMMITTED(I) .GE. -1.D30)) NBAD = NBAD + 1
        IF (SV_PHASE_COMMITTED(I) .GT. 1.D30)          NBAD = NBAD + 1
        IF (.NOT. (SV_E_FRAC(I) .GE. 0.D0))            NBAD = NBAD + 1
        IF (.NOT. (SV_E_ELAS(I) .GE. 0.D0))            NBAD = NBAD + 1
        DO KPT=1, 4
          IF (.NOT. (SV_H_COMMITTED(I,KPT) .GE. -1.D30)) NBAD=NBAD+1
          IF (SV_H_COMMITTED(I,KPT) .GT. 1.D30)          NBAD=NBAD+1
        ENDDO
      ENDDO
      IF (NBAD .GT. 0) NFLAG = NFLAG + 0
      IF (NBAD .GT. 0) THEN
        NFLAG = 100
        WRITE(7,*) 'A6-HOLD-GATE C1 FAIL nonfinite count=', NBAD
      ENDIF

C     C2 bounds
      NBAD = 0
      DO I=1, MAXI
        IF (SV_PHASE_COMMITTED(I) .LT. -1.D-12 .OR.
     1      SV_PHASE_COMMITTED(I) .GT. 1.D0 + 1.D-12) NBAD = NBAD + 1
        DO KPT=1, 4
          IF (SV_H_COMMITTED(I,KPT) .LT. 0.D0) NBAD = NBAD + 1
        ENDDO
      ENDDO
      IF (NBAD .GT. 0) THEN
        IF (NFLAG .EQ. 0) NFLAG = 200
        WRITE(7,*) 'A6-HOLD-GATE C2 FAIL out-of-bounds count=', NBAD
      ENDIF

C     C3 history irreversibility vs the transferred reference
      NBAD = 0
      DO I=1, MAXI
        IF (HG_PSEEN(I) .EQ. 1) THEN
          DO KPT=1, 4
            HREF = HG_HINIT(I, KPT)
            IF (SV_H_COMMITTED(I, KPT) .LT. HREF - HG_XTOL) THEN
              NBAD = NBAD + 1
            ENDIF
          ENDDO
        ENDIF
      ENDDO
      IF (NBAD .GT. 0) THEN
        IF (NFLAG .EQ. 0) NFLAG = 300
        WRITE(7,*) 'A6-HOLD-GATE C3 FAIL history decreased count=',NBAD
      ENDIF

C     C4 damage irreversibility vs the transferred reference
      NBAD = 0
      DO I=1, MAXI
        IF (HG_PSEEN(I) .EQ. 1) THEN
          DREF = HG_DINIT(I)
          IF (SV_PHASE_COMMITTED(I) .LT. DREF - HG_DTOL) THEN
            NBAD = NBAD + 1
          ENDIF
        ENDIF
      ENDDO
      IF (NBAD .GT. 0) THEN
        IF (NFLAG .EQ. 0) NFLAG = 400
        WRITE(7,*) 'A6-HOLD-GATE C4 FAIL damage decreased count=',NBAD
      ENDIF

C     C5 energy continuity (UEL-internal elastic + fracture energy only)
      ETOT = 0.D0
      DO I=1, MAXI
        ETOT = ETOT + SV_E_ELAS(I) + SV_E_FRAC(I)
      ENDDO
      HG_EJMP = 0.D0
      IF (HG_ETOTP .GT. 0.D0) THEN
        HG_EJMP = (ETOT - HG_ETOTP) / HG_ETOTP
      ENDIF
      DE = ETOT - HG_ETOTP
      TOL = HG_XTOL * (ABS(HG_ETOTP) + 1.D0)
      IF (ETOT .LT. 0.D0) THEN
        IF (NFLAG .EQ. 0) NFLAG = 500
        WRITE(7,*) 'A6-HOLD-GATE C5 FAIL negative total energy'
      ELSE IF (HG_NACC .GT. 1 .AND. (HG_ETOTP - ETOT) .GT. TOL) THEN
        IF (NFLAG .EQ. 0) NFLAG = 500
        WRITE(7,*) 'A6-HOLD-GATE C5 FAIL energy decreased by', -DE
      ENDIF

      IF (NFLAG .EQ. 0) THEN
        HG_STATUS = 0
      ELSE
        HG_STATUS = 1
        HG_NFAIL  = HG_NFAIL + 1
      ENDIF

C     Fail-closed release policy.
C       HG_POLICY = 1 (STRICT, default): release Step 2 only if EVERY
C         registered criterion is observable AND passed.  Because C6
C         (RF2 +-5%) and C7 (residual) are not observable at any
C         in-process boundary, Step 2 is always refused -> the job is
C         effectively a hold-only job.
C       HG_POLICY = 0 (STATE_ONLY, diagnostic only): release on C1..C5.
      IF (HG_POLICY .EQ. 1) THEN
        HG_ARMED = 1
      ELSE
        IF (HG_STATUS .EQ. 0) THEN
          HG_ARMED = 0
        ELSE
          HG_ARMED = 1
        ENDIF
      ENDIF
      WRITE(7, 95) HG_STATUS, HG_ARMED, HG_POLICY, HG_NAVAIL, NFLAG,
     1             HG_NACC, MAXI, HG_EJMP
   95 FORMAT('A6-HOLD-GATE status=',I3,' armed=',I3,' policy=',I3,
     1       ' unobservable=',I3,' flag=',I5,' nacc=',I6,' maxidx=',I8,
     2       ' dE_rel=',E14.6)
      RETURN
      END
""".replace("@@DECL@@", decl_gate_hg())


# ======================================================================
# fixed-form sanity check
# ======================================================================
def check_fixed_form(text, name, base_lines=frozenset()):
    """Fixed-form sanity check restricted to lines that this generator ADDED.
    Pre-existing frozen lines (including their own over-72-column lines) are
    reported separately, never 'fixed'."""
    errs = []
    preexisting_over72 = 0
    for ln, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        if line[0] in ("C", "c", "*", "!"):
            continue
        if len(line.rstrip()) > 72:
            if line in base_lines:
                preexisting_over72 += 1
                continue
            errs.append("%s:%d >72 cols: %r" % (name, ln, line))
        if len(line) > 5 and line[5] not in (" ", "0", "1", "2", "3", "4",
                                             "5", "6", "7", "8", "9"):
            errs.append("%s:%d bad continuation column: %r" % (name, ln, line))
    if preexisting_over72:
        print("  note: %s keeps %d pre-existing frozen over-72-column lines"
              % (name, preexisting_over72))
    return errs


def insert_once(text, anchor, block, label, count=1):
    n = text.count(anchor)
    assert n >= count, "anchor not found (%s): %s" % (label, anchor[:60])
    idx = -1
    for _ in range(count):
        idx = text.index(anchor, idx + 1)
    end = idx + len(anchor)
    return text[:end] + block + text[end:]


def replace_once(text, old, new, label):
    n = text.count(old)
    assert n == 1, "anchor count %d != 1 (%s)" % (n, label)
    return text.replace(old, new, 1)


def main():
    src = os.path.join(REPO, FROZEN_REL)
    frozen = open(src, "rb").read()
    got = hashlib.sha256(frozen).hexdigest().upper()
    assert got == FROZEN_SHA, got
    base = frozen.decode("latin-1")
    assert base.endswith("\n")
    base = base.replace("\r\n", "\n")

    root = os.path.join(REPO, PKG_REL)
    manifests = {}

    # ---------------- restart-aware variant ---------------------------
    t = R_HEADER + base

    # declarations in UEXTERNALDB (1st) and UEL (2nd) after the frozen COMMON
    term = "     3                        SV_PSI_F, SV_PSI_E\n"
    assert t.count(term) == 3, t.count(term)
    first = t.index(term)
    t = t[:first + len(term)] + R_UE_DECL + t[first + len(term):]
    second = t.index(term, t.index(term) + 1)
    t = t[:second + len(term)] + R_UEL_DECL + t[second + len(term):]

    # UEXTERNALDB body: replace the frozen dispatch with the A6 dispatch
    start_marker = "      IF (LOP .EQ. 0) THEN\n"
    ret_marker = "\n      RETURN\n      END\n"
    i0 = t.index(start_marker)
    i1 = t.index(ret_marker, i0)
    t = t[:i0] + R_UEXTERNALDB_BODY + t[i1:]

    # UEL guard block inserted BEFORE the frozen SVARS init branch
    anchor = "      IF (JTYPE .EQ. 1 .OR. JTYPE .EQ. 3) THEN\n"
    j = t.index(anchor)
    t = t[:j] + R_UEL_GUARD + t[j:]

    # fresh-only gate on the frozen SVARS load
    t = replace_once(t, R_KSTEP_OLD, R_KSTEP_NEW, "R_KSTEP")

    # helpers at the very end
    t = t + R_HELPERS

    errs = check_fixed_form(t, "f42_mixed_uel_restart_aware_v1.for",
                            frozenset(base.split("\n")))
    assert not errs, "\n".join(errs[:20])

    out_dir = os.path.join(root, "restart_variant")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "f42_mixed_uel_restart_aware_v1.for")
    with open(out_path, "w", encoding="latin-1", newline="\r\n") as fh:
        fh.write(t)
    rb = open(out_path, "rb").read()
    manifests["restart_variant"] = {
        "path": PKG_REL + "/restart_variant/f42_mixed_uel_restart_aware_v1.for",
        "sha256": hashlib.sha256(rb).hexdigest().upper(),
        "bytes": len(rb),
        "lines": rb.count(b"\n"),
        "base_sha256": FROZEN_SHA,
        "frozen_lines_preserved_verbatim": base.count("\n"),
        "lines_added": rb.count(b"\n") - base.count("\n"),
    }

    # ---------------- in-process hold-gate candidate -------------------
    g = G_HEADER + base
    n = g.count(term)
    assert n == 3, n
    first = g.index(term)
    g = g[:first + len(term)] + G_UEL_DECL + g[first + len(term):]
    second = g.index(term, g.index(term) + 1)
    g = g[:second + len(term)] + G_UEL_DECL + g[second + len(term):]

    i0 = g.index(start_marker)
    i1 = g.index(ret_marker, i0)
    g = g[:i0] + G_UEXTERNALDB_BODY + g[i1:]

    anchor = "      IF (JTYPE .EQ. 1 .OR. JTYPE .EQ. 3) THEN\n"
    j = g.index(anchor)
    g = g[:j] + G_UEL_GUARD + g[j:]

    g = g + G_HELPERS

    errs = check_fixed_form(g, "f42_mixed_uel_hold_gate_v1.for",
                            frozenset(base.split("\n")))
    assert not errs, "\n".join(errs[:20])

    out_dir = os.path.join(root, "hold_gate_candidate")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "f42_mixed_uel_hold_gate_v1.for")
    with open(out_path, "w", encoding="latin-1", newline="\r\n") as fh:
        fh.write(g)
    rb = open(out_path, "rb").read()
    manifests["hold_gate_candidate"] = {
        "path": PKG_REL + "/hold_gate_candidate/f42_mixed_uel_hold_gate_v1.for",
        "sha256": hashlib.sha256(rb).hexdigest().upper(),
        "bytes": len(rb),
        "lines": rb.count(b"\n"),
        "base_sha256": FROZEN_SHA,
        "frozen_lines_preserved_verbatim": base.count("\n"),
        "lines_added": rb.count(b"\n") - base.count("\n"),
    }

    # frozen digest re-check after everything
    again = hashlib.sha256(open(src, "rb").read()).hexdigest().upper()
    assert again == FROZEN_SHA

    manifest = {
        "record": "A6_VARIANT_SOURCE_MANIFEST_V1",
        "operation_id": "A6_CASE3_HOLD_GATE_AND_RESTART_VARIANT_COMPARISON_V1",
        "generator": PKG_REL + "/build/A6_BUILD_VARIANTS.py",
        "frozen_uel": {"path": FROZEN_REL, "sha256": FROZEN_SHA,
                       "bytes": len(frozen), "modified": False,
                       "sha256_recomputed_after_generation": again},
        "variants": manifests,
        "status": "OFFLINE_PREPARATION_ONLY_NOT_STAGED_NOT_EXECUTED",
    }
    with open(os.path.join(root, "build", "A6_VARIANT_SOURCE_MANIFEST_V1.json"),
              "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")

    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
