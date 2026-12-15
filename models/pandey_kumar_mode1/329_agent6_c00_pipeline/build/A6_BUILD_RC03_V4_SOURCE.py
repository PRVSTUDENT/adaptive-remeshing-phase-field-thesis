# -*- coding: utf-8 -*-
"""A6_BUILD_RC03_V4_SOURCE.py

Deterministic builder of the RC-03 V4 experimental UEL identity.

    input   : restart_variant_rc03/f42_mixed_uel_restart_aware_rc03_v3.for
              sha256 735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1
    output  : restart_variant_rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for

Operation: A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4
Review   : HND-C22R-ORCH51-20261215-001
           ORCH51-A6-03 / -05 / -06 / -07 / -11

The V3 file is READ ONLY and is never modified.  Every patch below is an
exact textual substitution that is asserted to match exactly once.

Run:  python A6_BUILD_RC03_V4_SOURCE.py [--check]
      --check  rebuild in memory and compare with the file on disk
"""
from __future__ import print_function

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(HERE, ".."))
V3_FOR = os.path.join(PKG, "restart_variant_rc03",
                      "f42_mixed_uel_restart_aware_rc03_v3.for")
V3_SHA = "735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1"
V4_DIR = os.path.join(PKG, "restart_variant_rc03_v4")
V4_FOR = os.path.join(V4_DIR, "f42_mixed_uel_restart_aware_rc03_v4.for")
ANCHOR_ZERO = "0" * 64


def sha256_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()


def sha256_text(t):
    return hashlib.sha256(t.encode("latin-1")).hexdigest().upper()


# ----------------------------------------------------------------------
# new Fortran text
# ----------------------------------------------------------------------
BANNER = """C ======================================================================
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
"""

# ---- UEXTERNALDB: committed energy image declarations ----------------
DECL_EXT_OLD = """      COMMON /CB_RLC_C/ RL_JOB, RL_PRED, RL_PREDDIR

C ======================================================================
C A6 RC-03 LIFECYCLE DISPATCH"""
DECL_EXT_NEW = """      COMMON /CB_RLC_C/ RL_JOB, RL_PRED, RL_PREDDIR
C ---- A6 V4 committed energy image ------------------------------------
      DOUBLE PRECISION SV_E_FRAC_C(N_CAPACITY)
      DOUBLE PRECISION SV_E_ELAS_C(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_F_C(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_E_C(N_CAPACITY)
      COMMON /CB_STATE_COMMIT/ SV_E_FRAC_C, SV_E_ELAS_C,
     1                        SV_PSI_F_C, SV_PSI_E_C

C ======================================================================
C A6 RC-03 LIFECYCLE DISPATCH"""

# ---- LOP=0 duplicate guard -------------------------------------------
LOP0_OLD = """      IF (LOP .EQ. 0) THEN
        CALL IZERO_STATE
        RL_STAGE    = 0
"""
LOP0_NEW = """      IF (LOP .EQ. 0) THEN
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
"""

# ---- LOP=1 trial energy reset ----------------------------------------
LOP1_OLD = """        ELSE IF (RL_STAGE .EQ. 1 .OR. RL_STAGE .EQ. 2) THEN
          DO I=1, N_CAPACITY
            SV_PHASE_TRIAL(I) = SV_PHASE_COMMITTED(I)
            DO KPT=1, 4
              SV_H_TRIAL(I, KPT) = SV_H_COMMITTED(I, KPT)
            ENDDO
          ENDDO
"""
LOP1_NEW = """        ELSE IF (RL_STAGE .EQ. 1 .OR. RL_STAGE .EQ. 2) THEN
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
"""

# ---- LOP=2 accepted-increment commit ---------------------------------
LOP2_OLD = """          DO I=1, N_CAPACITY
            SV_PHASE_COMMITTED(I) = SV_PHASE_TRIAL(I)
            DO KPT=1, 4
              SV_H_COMMITTED(I, KPT) = SV_H_TRIAL(I, KPT)
            ENDDO
          ENDDO
"""
LOP2_NEW = """          DO I=1, N_CAPACITY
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
"""

# ---- IZERO_STATE ------------------------------------------------------
IZERO_DECL_OLD = """      DOUBLE PRECISION SV_PSI_E(N_CAPACITY)
      COMMON /CB_STATE_TRANS/ SV_PHASE_COMMITTED, SV_PHASE_TRIAL,
     1                        SV_H_COMMITTED, SV_H_TRIAL,
     2                        SV_E_FRAC, SV_E_ELAS,
     3                        SV_PSI_F, SV_PSI_E
      INTEGER RL_SEEN(N_CAPACITY), RL_ETYPE(N_CAPACITY)
"""
IZERO_DECL_NEW = """      DOUBLE PRECISION SV_PSI_E(N_CAPACITY)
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
      INTEGER RL_SEEN(N_CAPACITY), RL_ETYPE(N_CAPACITY)
"""
IZERO_LOOP_OLD = """        SV_PSI_F(I)           = 0.D0
        SV_PSI_E(I)           = 0.D0
"""
IZERO_LOOP_NEW = """        SV_PSI_F(I)           = 0.D0
        SV_PSI_E(I)           = 0.D0
        SV_E_FRAC_C(I)        = 0.D0
        SV_E_ELAS_C(I)        = 0.D0
        SV_PSI_F_C(I)         = 0.D0
        SV_PSI_E_C(I)         = 0.D0
"""

# ---- IWRITE_SNAPSHOT --------------------------------------------------
IWSN_DECL_OLD = """      INTEGER I, KPT, MAXI, IOS, L_OUTDIR, NSZ, NEVAL, NEXP, IERR
"""
IWSN_DECL_NEW = """      DOUBLE PRECISION SV_E_FRAC_C(N_CAPACITY)
      DOUBLE PRECISION SV_E_ELAS_C(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_F_C(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_E_C(N_CAPACITY)
      COMMON /CB_STATE_COMMIT/ SV_E_FRAC_C, SV_E_ELAS_C,
     1                        SV_PSI_F_C, SV_PSI_E_C
      INTEGER I, KPT, MAXI, IOS, L_OUTDIR, NSZ, NEVAL, NEXP, IERR
"""
IWSN_SNAP_OLD = """      IF (RL_SNAPDONE .NE. 0) THEN
        WRITE(7,*) 'A6-SNAPSHOT: already published; refusing rewrite'
        RETURN
      ENDIF
"""
IWSN_SNAP_NEW = """      IF (RL_SNAPDONE .NE. 0) THEN
        WRITE(7,*) 'A6-SNAPSHOT: already published; refusing rewrite'
        RETURN
      ENDIF
C     V4-RC03-V4-4: the receipt manifest is the publication token.  A
C     receipt already present in this directory means the terminal
C     checkpoint of this directory is already owned: refuse.
      IF (IRCPT_PRESENT(0) .EQ. 1) THEN
        RL_FAIL  = 57
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: a receipt manifest is already ',
     1    'present; refusing to overwrite the publication token'
        RETURN
      ENDIF
"""
IWSN_DIG_OLD = """      DO I=1, MAXI
        DV = SV_E_FRAC(I)
        IH = IMIX8(IH, IB)
        DV = SV_E_ELAS(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_F(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_E(I)
        IH = IMIX8(IH, IB)
      ENDDO
"""
IWSN_DIG_NEW = """      DO I=1, MAXI
        DV = SV_E_FRAC_C(I)
        IH = IMIX8(IH, IB)
        DV = SV_E_ELAS_C(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_F_C(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_E_C(I)
        IH = IMIX8(IH, IB)
      ENDDO
"""
IWSN_WR_OLD = """      WRITE(93) (SV_E_FRAC(I), I=1,MAXI)
      WRITE(93) (SV_E_ELAS(I), I=1,MAXI)
      WRITE(93) (SV_PSI_F(I), I=1,MAXI)
      WRITE(93) (SV_PSI_E(I), I=1,MAXI)
"""
IWSN_WR_NEW = """      WRITE(93) (SV_E_FRAC_C(I), I=1,MAXI)
      WRITE(93) (SV_E_ELAS_C(I), I=1,MAXI)
      WRITE(93) (SV_PSI_F_C(I), I=1,MAXI)
      WRITE(93) (SV_PSI_E_C(I), I=1,MAXI)
"""
IWSN_PUB_OLD = """      RECF = TRIM(OUTDIR_STR(1:L_OUTDIR)) //
     1       '/cb_hold_receipt_v2.manifest'
      CALL IWRITE_RECEIPT(RECF, IH, MAXI, NSZ)
      IF (RL_FAIL .NE. 0) RETURN
      RL_SNAPDONE = 1
"""
IWSN_PUB_NEW = """      RECF = TRIM(OUTDIR_STR(1:L_OUTDIR)) //
     1       '/cb_hold_receipt_v2.manifest'
      RECT = TRIM(RECF) // '.tmp'
C     V4-RC03-V4-4: the receipt is published through a temporary name.
C     The token only reaches its final name after it has been written,
C     closed and re-authenticated, and it is re-authenticated again at
C     the final name before RL_SNAPDONE is latched.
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
"""
IWSN_CHAR_OLD = """      CHARACTER*512 OUTDIR_STR, FNAME, SNAPF, RECF
"""
IWSN_CHAR_NEW = """      CHARACTER*512 OUTDIR_STR, FNAME, SNAPF, RECF, RECT
"""

# ---- IREAD_SNAPSHOT ---------------------------------------------------
IRSN_DECL_OLD = """      CHARACTER*512 FNAME
      INTEGER IERR
      INTEGER IEID(N_CAPACITY)
"""
IRSN_DECL_NEW = """      DOUBLE PRECISION SV_E_FRAC_C(N_CAPACITY)
      DOUBLE PRECISION SV_E_ELAS_C(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_F_C(N_CAPACITY)
      DOUBLE PRECISION SV_PSI_E_C(N_CAPACITY)
      COMMON /CB_STATE_COMMIT/ SV_E_FRAC_C, SV_E_ELAS_C,
     1                        SV_PSI_F_C, SV_PSI_E_C
      CHARACTER*512 FNAME
      INTEGER IERR
      INTEGER IEID(N_CAPACITY)
"""
IRSN_READ_OLD = """      READ(93, IOSTAT=IOS) (SV_E_FRAC(I), I=1,NREC)
      READ(93, IOSTAT=IOS) (SV_E_ELAS(I), I=1,NREC)
      READ(93, IOSTAT=IOS) (SV_PSI_F(I), I=1,NREC)
      READ(93, IOSTAT=IOS) (SV_PSI_E(I), I=1,NREC)
      IF (IOS .NE. 0) THEN
        IERR = 16
        GO TO 900
      ENDIF
"""
IRSN_READ_NEW = """      READ(93, IOSTAT=IOS) (SV_E_FRAC_C(I), I=1,NREC)
      READ(93, IOSTAT=IOS) (SV_E_ELAS_C(I), I=1,NREC)
      READ(93, IOSTAT=IOS) (SV_PSI_F_C(I), I=1,NREC)
      READ(93, IOSTAT=IOS) (SV_PSI_E_C(I), I=1,NREC)
      IF (IOS .NE. 0) THEN
        IERR = 16
        GO TO 900
      ENDIF
"""
IRSN_DIG_OLD = """      DO I=1, NREC
        DV = SV_E_FRAC(I)
        IH = IMIX8(IH, IB)
        DV = SV_E_ELAS(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_F(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_E(I)
        IH = IMIX8(IH, IB)
      ENDDO
"""
IRSN_DIG_NEW = """      DO I=1, NREC
        DV = SV_E_FRAC_C(I)
        IH = IMIX8(IH, IB)
        DV = SV_E_ELAS_C(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_F_C(I)
        IH = IMIX8(IH, IB)
        DV = SV_PSI_E_C(I)
        IH = IMIX8(IH, IB)
      ENDDO
"""
IRSN_SEED_OLD = """      RL_NREC   = NREC
      RL_WSTEP  = STEPW
"""
IRSN_SEED_NEW = """C     V4-RC03-V4-2: a validated restore seeds the trial energy image
C     from the accepted committed image.
      DO I=1, NREC
        SV_E_FRAC(I) = SV_E_FRAC_C(I)
        SV_E_ELAS(I) = SV_E_ELAS_C(I)
        SV_PSI_F(I)  = SV_PSI_F_C(I)
        SV_PSI_E(I)  = SV_PSI_E_C(I)
      ENDDO
      RL_NREC   = NREC
      RL_WSTEP  = STEPW
"""

# ---- UEL: nphys binding ----------------------------------------------
UEL_GUARD_OLD = """      IF (RL_STAGE .EQ. 1 .AND. RL_MAXIDX .EQ. 0 .AND.
     1    KSTEP .NE. 1) THEN
        WRITE(7,*) 'A6-FATAL: FRESH-declared job first evaluated at ',
     1    'KSTEP=', KSTEP, ' JELEM=', JELEM
        CALL XIT
      ENDIF
"""
UEL_GUARD_NEW = """      IF (RL_STAGE .EQ. 1 .AND. RL_MAXIDX .EQ. 0 .AND.
     1    KSTEP .NE. 1) THEN
        WRITE(7,*) 'A6-FATAL: FRESH-declared job first evaluated at ',
     1    'KSTEP=', KSTEP, ' JELEM=', JELEM
        CALL XIT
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
"""

# ---- digest formats --------------------------------------------------
ZFMT_OLD = """   90 FORMAT('A6-SNAPSHOT: wrote accepted committed state records=',I8,
     1       ' step=',I4,' inc=',I6,' digest=',Z16)
"""
ZFMT_NEW = """   90 FORMAT('A6-SNAPSHOT: wrote accepted committed state records=',I8,
     1       ' step=',I4,' inc=',I6,' digest=',Z16.16)
"""
ZFMT2_OLD = """   91 FORMAT('A6-RESTORE: accepted committed snapshot authenticated, ',
     1       'records=',I8,' step=',I4,' inc=',I6,' t=',E16.8,
     2       ' digest=',Z16)
"""
ZFMT2_NEW = """   91 FORMAT('A6-RESTORE: accepted committed snapshot authenticated, ',
     1       'records=',I8,' step=',I4,' inc=',I6,' t=',E16.8,
     2       ' digest=',Z16.16)
"""

# ---- IAUTH_MODE replacement ------------------------------------------
IAUTH_OLD_START = "      SUBROUTINE IAUTH_MODE\n"
IAUTH_OLD_END = """C ======================================================================
C A6 RC-03 accepted-terminal-state snapshot (v2, sequential unformatted)
"""

IAUTH_NEW = """      SUBROUTINE IAUTH_MODE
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
      CHARACTER*512 OUTDIR_STR, FNAME, SNAME, LINE
      CHARACTER*64 MV, HEX
      A6_UEL_ANCHOR = '@@A32@@'//
     1                '@@B32@@'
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
      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_exec_mode_v3.txt'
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
      IF (D_SCHE .NE. 'A6CBSTATE_v2') THEN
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
      IERR = 0
      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_attempt_auth_v1.txt'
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
      HEX = ' '
      IERR = 0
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
      CHARACTER*512 LINE
      INTEGER IOS, IV
      IERR = 0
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
      READ(97,'(A)',IOSTAT=IOS) LINE
      IF (IOS .EQ. 0) THEN
        WRITE(98,'(A)') TRIM(LINE)
        GO TO 10
      ENDIF
      CLOSE(97)
      CLOSE(98)
      OPEN(UNIT=97, FILE=TRIM(SRC), STATUS='OLD', ACTION='READ',
     1     IOSTAT=IV)
      IF (IV .EQ. 0) CLOSE(97, STATUS='DELETE')
      RETURN
      END

"""

# ---- IRESTORE_STATE additions ----------------------------------------
IRS_DECL_OLD = """      INTEGER IERR, L_OUTDIR
      CHARACTER*512 OUTDIR_STR, RSTDIR, RECF, SNAPF
"""
IRS_DECL_NEW = """      CHARACTER*64 D_CAMP, D_OPER, D_UEL, D_ANCH, D_DECK, D_MESH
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
"""
IRS_BODY_OLD = """      CALL IRCPT_CROSS(RSTDIR, SNAPF, IERR)
      IF (IERR .NE. 0) THEN
        RL_FAIL  = IERR
        RL_ARMED = 1
        WRITE(7,*) 'A6-RESTORE: receipt/snapshot binding failed, ',
     1             'code=', IERR
        RETURN
      ENDIF
      RL_STAGE = 2
"""
IRS_BODY_NEW = """      CALL IRCPT_CROSS(RSTDIR, SNAPF, IERR)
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
"""

# ---- SHA-256 block appended at the end of the file --------------------
SHA_BLOCK = open(os.path.join(HERE, "A6_RC03_V4_SHA256_BLOCK.for"),
                 "r", encoding="latin-1").read()

PATCHES = [
    ("V4-BANNER", "insert the V4 identity banner", None, None),
    ("V4-C1", "UEXTERNALDB: committed energy image declarations",
     DECL_EXT_OLD, DECL_EXT_NEW),
    ("V4-C2", "LOP=0 duplicate initialisation guard", LOP0_OLD, LOP0_NEW),
    ("V4-C3", "LOP=1 trial energy reset from committed", LOP1_OLD, LOP1_NEW),
    ("V4-C4", "LOP=2 energy commit", LOP2_OLD, LOP2_NEW),
    ("V4-C5", "IZERO_STATE committed energy declarations + zeroing",
     IZERO_DECL_OLD, IZERO_DECL_NEW),
    ("V4-C6", "IZERO_STATE committed energy zeroing", IZERO_LOOP_OLD,
     IZERO_LOOP_NEW),
    ("V4-C7", "IWRITE_SNAPSHOT committed energy declarations",
     IWSN_DECL_OLD, IWSN_DECL_NEW),
    ("V4-C8", "IWRITE_SNAPSHOT refuse when a receipt is present",
     IWSN_SNAP_OLD, IWSN_SNAP_NEW),
    ("V4-C9", "IWRITE_SNAPSHOT digest over committed energy",
     IWSN_DIG_OLD, IWSN_DIG_NEW),
    ("V4-C10", "IWRITE_SNAPSHOT write committed energy", IWSN_WR_OLD,
     IWSN_WR_NEW),
    ("V4-C11", "IWRITE_SNAPSHOT temporary receipt publication",
     IWSN_PUB_OLD, IWSN_PUB_NEW),
    ("V4-C12", "IWRITE_SNAPSHOT declare RECT", IWSN_CHAR_OLD, IWSN_CHAR_NEW),
    ("V4-C13", "IREAD_SNAPSHOT committed energy declarations",
     IRSN_DECL_OLD, IRSN_DECL_NEW),
    ("V4-C14", "IREAD_SNAPSHOT read committed energy", IRSN_READ_OLD,
     IRSN_READ_NEW),
    ("V4-C15", "IREAD_SNAPSHOT digest over committed energy",
     IRSN_DIG_OLD, IRSN_DIG_NEW),
    ("V4-C16", "IREAD_SNAPSHOT seed trial energy from committed",
     IRSN_SEED_OLD, IRSN_SEED_NEW),
    ("V4-C17", "UEL physical element count binding to descriptor",
     UEL_GUARD_OLD, UEL_GUARD_NEW),
    ("V4-C18", "unsigned 64-bit digest field width (writer)",
     ZFMT_OLD, ZFMT_NEW),
    ("V4-C19", "unsigned 64-bit digest field width (restore)", ZFMT2_OLD,
     ZFMT2_NEW),
    ("V4-C20", "IRESTORE_STATE binding declarations", IRS_DECL_OLD,
     IRS_DECL_NEW),
    ("V4-C21", "IRESTORE_STATE full-file hash and hold increment binding",
     IRS_BODY_OLD, IRS_BODY_NEW),
]


def build():
    src = open(V3_FOR, "rb").read().decode("latin-1")
    assert sha256_text(src) == V3_SHA, "V3 source digest mismatch"
    txt = src

    # banner
    anchor = ("C   LRESTART is NOT used as a restart indicator (the Abaqus 2024 header\n"
              "C   defines it as \"whether restart file is being written in this\n"
              "C   increment\").\n"
              "C ======================================================================\n"
              "      SUBROUTINE UEXTERNALDB(LOP,LRESTART,TIME,DTIME,KSTEP,KINC)\n")
    assert txt.count(anchor) == 1, "banner anchor"
    txt = txt.replace(anchor, anchor.split("      SUBROUTINE")[0] + BANNER +
                      "      SUBROUTINE UEXTERNALDB(LOP,LRESTART,TIME,DTIME,"
                      "KSTEP,KINC)\n")

    for tag, desc, old, new in PATCHES:
        if old is None:
            continue
        n = txt.count(old)
        assert n == 1, "patch %s matched %d times" % (tag, n)
        txt = txt.replace(old, new)

    # IAUTH_MODE replacement
    i0 = txt.find(IAUTH_OLD_START)
    assert i0 > 0 and txt.count(IAUTH_OLD_START) == 1, "IAUTH_MODE start"
    i1 = txt.find(IAUTH_OLD_END, i0)
    assert i1 > 0, "IAUTH_MODE end"
    txt = txt[:i0] + IAUTH_NEW + txt[i1:]

    # SHA-256 block at the end
    assert txt.endswith("      END\n"), "unexpected file tail"
    txt = txt + SHA_BLOCK

    # anchor: hash of the text with the 64 anchor hex digits held at zeros
    z32 = "0" * 32
    assert txt.count("@@A32@@") == 1 and txt.count("@@B32@@") == 1
    txt = txt.replace("@@A32@@", z32).replace("@@B32@@", z32)
    a0 = sha256_text(txt)
    final = txt.replace(z32 + "'//\n     1                '" + z32,
                        a0[:32] + "'//\n     1                '" + a0[32:])
    assert final != txt, "anchor substitution"
    chk = final.replace(a0[:32] + "'//\n     1                '" + a0[32:],
                        z32 + "'//\n     1                '" + z32)
    assert sha256_text(chk) == a0, "anchor is not self-consistent"
    return final, a0


def main():
    final, anchor = build()
    os.makedirs(V4_DIR, exist_ok=True)
    if "--check" in sys.argv:
        cur = open(V4_FOR, "rb").read().decode("latin-1")
        ok = cur == final
        print("CHECK", "IDENTICAL" if ok else "DIFFERS")
        print("anchor", anchor)
        print("sha256", sha256_text(final))
        sys.exit(0 if ok else 1)
    with open(V4_FOR, "w", encoding="latin-1", newline="\n") as fh:
        fh.write(final)
    ident = {
        "builder": "A6_BUILD_RC03_V4_SOURCE.py",
        "base_v3": {"path": "restart_variant_rc03/"
                            "f42_mixed_uel_restart_aware_rc03_v3.for",
                    "sha256": V3_SHA},
        "output": {"path": "restart_variant_rc03_v4/"
                           "f42_mixed_uel_restart_aware_rc03_v4.for",
                   "sha256": sha256_text(final),
                   "bytes": len(final.encode("latin-1")),
                   "lines": final.count("\n")},
        "uel_anchor_sha256": anchor,
        "anchor_rule": ("SHA-256 of the V4 source bytes with the 64 hex digits "
                        "assigned to A6_UEL_ANCHOR replaced by 64 '0' "
                        "characters"),
        "patch_count": len([p for p in PATCHES if p[2] is not None]) + 2,
        "patch_ids": [p[0] for p in PATCHES] + ["V4-C22", "V4-C23"],
    }
    print(json.dumps(ident, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
