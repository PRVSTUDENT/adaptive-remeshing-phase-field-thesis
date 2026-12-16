# -*- coding: utf-8 -*-
"""Build f42_mixed_uel_committed_obstacle_exp_v5.for cleanly from EXP_V4 and verify Defects A..E."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

REPO_ROOT = Path(__file__).resolve().parents[4]
DIR_334 = REPO_ROOT / "models" / "pandey_kumar_mode1" / "334_crossbench_committed_obstacle_v1"
EXP_V4 = DIR_334 / "f42_mixed_uel_committed_obstacle_exp_v4.for"
EXP_V5 = DIR_334 / "f42_mixed_uel_committed_obstacle_exp_v5.for"
EXPECTED_V4_SHA = "69C6F15BE9C9D6DD13BC79AD3C0C8A90BBFC74660897EFE4863EDD8E8C1655B4"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def recompute_and_embed_anchor(text: str) -> tuple[str, str]:
    m = re.search(r"OUT = '([0-9A-F]{32})'//\n     1      '([0-9A-F]{32})'", text)
    if not m:
        raise RuntimeError("Could not locate IA6_ANCHOR literal")
    pat = m.group(1) + "'//\n     1      '" + m.group(2)
    z = "0" * 32 + "'//\n     1      '" + "0" * 32
    if text.count(pat) != 1:
        raise RuntimeError("Expected single IA6_ANCHOR occurrence")
    zeroed = text.replace(pat, z)
    anchor = sha256_bytes(zeroed.encode("latin-1"))
    new_pat = anchor[:32] + "'//\n     1      '" + anchor[32:]
    final_text = text.replace(pat, new_pat)
    # Verify round-trip
    m2 = re.search(r"OUT = '([0-9A-F]{32})'//\n     1      '([0-9A-F]{32})'", final_text)
    assert m2 and (m2.group(1) + m2.group(2)) == anchor
    rechk = sha256_bytes(
        final_text.replace(anchor[:32] + "'//\n     1      '" + anchor[32:], z).encode("latin-1")
    )
    assert rechk == anchor
    return final_text, anchor


def replace_exact(text: str, old: str, new: str, count: int = 1, label: str = "") -> str:
    n = text.count(old)
    if n != count:
        raise RuntimeError(f"Expected {count} match(es) for {label}, found {n}")
    return text.replace(old, new, count) if count == 1 else text.replace(old, new)


def build_exp_v5() -> dict:
    raw = EXP_V4.read_bytes()
    v4_sha = sha256_bytes(raw)
    if v4_sha != EXPECTED_V4_SHA:
        raise RuntimeError(f"EXP_V4 sha mismatch: {v4_sha} != {EXPECTED_V4_SHA}")

    text = raw.decode("latin-1").replace("\r\n", "\n")

    # 1. Fix Defect B: atomic LOP=2 commit (run ICOMMIT_NODES BEFORE mutating SV_*_COMMITTED)
    old_lop2 = (
        "        ELSE\n"
        "          DO I=1, N_CAPACITY\n"
        "            SV_PHASE_COMMITTED(I) = SV_PHASE_TRIAL(I)\n"
        "            DO KPT=1, 4\n"
        "              SV_H_COMMITTED(I, KPT) = SV_H_TRIAL(I, KPT)\n"
        "            ENDDO\n"
        "C           V4-RC03-V4-2: the energy image is committed at exactly the\n"
        "C           same accepted-increment boundary.\n"
        "            SV_E_FRAC_C(I) = SV_E_FRAC(I)\n"
        "            SV_E_ELAS_C(I) = SV_E_ELAS(I)\n"
        "            SV_PSI_F_C(I)  = SV_PSI_F(I)\n"
        "            SV_PSI_E_C(I)  = SV_PSI_E(I)\n"
        "          ENDDO\n"
        "C         EXP_V1: audit the solved nodal admissibility and the\n"
        "C         complete accepted nodal coverage, then commit the nodal\n"
        "C         obstacle.  Nothing is committed unless the whole audit passes.\n"
        "          CALL ICOMMIT_NODES(KSTEP, KINC)\n"
        "          IF (RL_FAIL .NE. 0 .OR. RL_ARMED .NE. 0) RETURN\n"
    )
    new_lop2 = (
        "        ELSE\n"
        "C         EXP_V5 Defect-B fix: audit and commit nodal obstacle BEFORE\n"
        "C         mutating element committed state so any audit failure fails closed.\n"
        "          CALL ICOMMIT_NODES(KSTEP, KINC)\n"
        "          IF (RL_FAIL .NE. 0 .OR. RL_ARMED .NE. 0) RETURN\n"
        "          DO I=1, N_CAPACITY\n"
        "            SV_PHASE_COMMITTED(I) = SV_PHASE_TRIAL(I)\n"
        "            DO KPT=1, 4\n"
        "              SV_H_COMMITTED(I, KPT) = SV_H_TRIAL(I, KPT)\n"
        "            ENDDO\n"
        "C           V4-RC03-V4-2: the energy image is committed at exactly the\n"
        "C           same accepted-increment boundary.\n"
        "            SV_E_FRAC_C(I) = SV_E_FRAC(I)\n"
        "            SV_E_ELAS_C(I) = SV_E_ELAS(I)\n"
        "            SV_PSI_F_C(I)  = SV_PSI_F(I)\n"
        "            SV_PSI_E_C(I)  = SV_PSI_E(I)\n"
        "          ENDDO\n"
    )
    text = replace_exact(text, old_lop2, new_lop2, 1, "LOP=2 atomic commit")

    # 2. Fix Defect C: separate RL_HINIT(N_CAPACITY) for SVARS load so JTYPE=2/4 before 1/3 cannot skip it
    # Add CB_EXP5_INIT common to UEL and IZERO_STATE
    old_uel_common = (
        "      INTEGER*8 RL_CDIG(N_CAPACITY), RL_CDIG_R(N_CAPACITY)\n"
        "      COMMON /CB_RLC_I8/ RL_CDIG, RL_CDIG_R\n"
        "C ---- A6 RC-03 execution-mode / snapshot COMMON ----------------------"
    )
    new_uel_common = (
        "      INTEGER*8 RL_CDIG(N_CAPACITY), RL_CDIG_R(N_CAPACITY)\n"
        "      COMMON /CB_RLC_I8/ RL_CDIG, RL_CDIG_R\n"
        "      INTEGER RL_HINIT(N_CAPACITY)\n"
        "      COMMON /CB_EXP5_INIT/ RL_HINIT\n"
        "C ---- A6 RC-03 execution-mode / snapshot COMMON ----------------------"
    )
    text = replace_exact(text, old_uel_common, new_uel_common, 1, "UEL CB_EXP5_INIT decl")

    old_izero_common = (
        "      INTEGER*8 RL_CDIG(N_CAPACITY), RL_CDIG_R(N_CAPACITY)\n"
        "      COMMON /CB_RLC_I8/ RL_CDIG, RL_CDIG_R\n"
        "      INTEGER I, KPT"
    )
    new_izero_common = (
        "      INTEGER*8 RL_CDIG(N_CAPACITY), RL_CDIG_R(N_CAPACITY)\n"
        "      COMMON /CB_RLC_I8/ RL_CDIG, RL_CDIG_R\n"
        "      INTEGER RL_HINIT(N_CAPACITY)\n"
        "      COMMON /CB_EXP5_INIT/ RL_HINIT\n"
        "      INTEGER I, KPT"
    )
    text = replace_exact(text, old_izero_common, new_izero_common, 1, "IZERO CB_EXP5_INIT decl")

    old_izero_loop = (
        "        RL_CDIG(I)   = 0\n"
        "        RL_CDIG_R(I) = 0\n"
        "      ENDDO"
    )
    new_izero_loop = (
        "        RL_CDIG(I)   = 0\n"
        "        RL_CDIG_R(I) = 0\n"
        "        RL_HINIT(I)  = 0\n"
        "      ENDDO"
    )
    text = replace_exact(text, old_izero_loop, new_izero_loop, 1, "IZERO RL_HINIT clear")

    old_seen_load = (
        "        IF (RL_STAGE .EQ. 1 .AND. KSTEP .EQ. 1 .AND.\n"
        "     1      KINC .LE. 1) THEN\n"
        "          IF (JTYPE .EQ. 1) THEN\n"
        "            DO KPT=1, 4\n"
        "              SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(8+KPT)\n"
        "              SV_H_TRIAL(PHYSIDX, KPT)     = SVARS(8+KPT)\n"
        "            ENDDO\n"
        "          ELSE IF (JTYPE .EQ. 3) THEN\n"
        "            DO KPT=1, 3\n"
        "              SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(6+KPT)\n"
        "              SV_H_TRIAL(PHYSIDX, KPT)     = SVARS(6+KPT)\n"
        "            ENDDO\n"
        "          ENDIF\n"
        "        ENDIF\n"
        "        RL_SEEN(PHYSIDX) = 1\n"
        "      ENDIF"
    )
    new_seen_load = (
        "        RL_SEEN(PHYSIDX) = 1\n"
        "      ENDIF\n"
        "C     EXP_V5 Defect-C fix: initial SVARS history load gated per phase\n"
        "C     element call (RL_HINIT==0), independent of JTYPE 2/4 call order.\n"
        "      IF (RL_STAGE .EQ. 1 .AND. KSTEP .EQ. 1 .AND.\n"
        "     1    KINC .LE. 1 .AND. RL_HINIT(PHYSIDX) .EQ. 0) THEN\n"
        "        IF (JTYPE .EQ. 1) THEN\n"
        "          DO KPT=1, 4\n"
        "            SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(8+KPT)\n"
        "            SV_H_TRIAL(PHYSIDX, KPT)     = SVARS(8+KPT)\n"
        "          ENDDO\n"
        "          RL_HINIT(PHYSIDX) = 1\n"
        "        ELSE IF (JTYPE .EQ. 3) THEN\n"
        "          DO KPT=1, 3\n"
        "            SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(6+KPT)\n"
        "            SV_H_TRIAL(PHYSIDX, KPT)     = SVARS(6+KPT)\n"
        "          ENDDO\n"
        "          RL_HINIT(PHYSIDX) = 1\n"
        "        ENDIF\n"
        "      ENDIF"
    )
    text = replace_exact(text, old_seen_load, new_seen_load, 1, "EXP18 SVARS load decoupled from RL_SEEN")

    # 3. Fix Defect A: unconditional SV_H_TRIAL = HIST in JTYPE=2 and JTYPE=4
    old_q4_h = (
        "          HIST = SV_H_COMMITTED(PHYSIDX, KPT)\n"
        "          IF (POS_M .GT. HIST) THEN\n"
        "            HIST = POS_M\n"
        "            SV_H_TRIAL(PHYSIDX, KPT) = POS_M\n"
        "          ENDIF"
    )
    new_q4_h = (
        "          HIST = SV_H_COMMITTED(PHYSIDX, KPT)\n"
        "          IF (POS_M .GT. HIST) THEN\n"
        "            HIST = POS_M\n"
        "          ENDIF\n"
        "          SV_H_TRIAL(PHYSIDX, KPT) = HIST"
    )
    text = replace_exact(text, old_q4_h, new_q4_h, 1, "JTYPE=2 unconditional SV_H_TRIAL")

    old_t3_h = (
        "        HIST = SV_H_COMMITTED(PHYSIDX, 1)\n"
        "        IF (POS_M .GT. HIST) THEN\n"
        "          HIST = POS_M\n"
        "          SV_H_TRIAL(PHYSIDX, 1) = POS_M\n"
        "        ENDIF"
    )
    new_t3_h = (
        "        HIST = SV_H_COMMITTED(PHYSIDX, 1)\n"
        "        IF (POS_M .GT. HIST) THEN\n"
        "          HIST = POS_M\n"
        "        ENDIF\n"
        "        SV_H_TRIAL(PHYSIDX, 1) = HIST"
    )
    text = replace_exact(text, old_t3_h, new_t3_h, 1, "JTYPE=4 unconditional SV_H_TRIAL")

    # 4. Fix Defect E + roundoff deadzone in ILOAD_OBSTACLE & ICOMMIT_NODES:
    # Seed DN_C, DN_T and SV_PHASE_COMMITTED/TRIAL from authenticated D_LB_N when RL_STAGE .NE. 2 (FRESH / state transfer).
    old_iload_common = (
        "      INTEGER RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,\n"
        "     1        RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE\n"
        "      COMMON /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX,\n"
        "     1       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE"
    )
    # Verify target occurs uniquely inside ILOAD_OBSTACLE vs others - add CB_STATE_TRANS in ILOAD_OBSTACLE specifically
    old_iload_hdr = (
        "      CHARACTER*16 CH2, CH3\n"
        "      INTEGER*8 IH2, IH3, IMIX8, IB\n"
        "      DOUBLE PRECISION DV, VLB, VUB\n"
        "      EQUIVALENCE (DV, IB)"
    )
    new_iload_hdr = (
        "      DOUBLE PRECISION SV_PHASE_COMMITTED(N_CAPACITY)\n"
        "      DOUBLE PRECISION SV_PHASE_TRIAL(N_CAPACITY)\n"
        "      DOUBLE PRECISION SV_H_COMMITTED(N_CAPACITY,4)\n"
        "      DOUBLE PRECISION SV_H_TRIAL(N_CAPACITY,4)\n"
        "      DOUBLE PRECISION SV_E_FRAC(N_CAPACITY)\n"
        "      DOUBLE PRECISION SV_E_ELAS(N_CAPACITY)\n"
        "      DOUBLE PRECISION SV_PSI_F(N_CAPACITY)\n"
        "      DOUBLE PRECISION SV_PSI_E(N_CAPACITY)\n"
        "      COMMON /CB_STATE_TRANS/ SV_PHASE_COMMITTED, SV_PHASE_TRIAL,\n"
        "     1                        SV_H_COMMITTED, SV_H_TRIAL,\n"
        "     2                        SV_E_FRAC, SV_E_ELAS,\n"
        "     3                        SV_PSI_F, SV_PSI_E\n"
        "      CHARACTER*16 CH2, CH3\n"
        "      INTEGER*8 IH2, IH3, IMIX8, IB\n"
        "      DOUBLE PRECISION DV, VLB, VUB, D_SUM\n"
        "      EQUIVALENCE (DV, IB)"
    )
    text = replace_exact(text, old_iload_hdr, new_iload_hdr, 1, "ILOAD_OBSTACLE CB_STATE_TRANS")

    old_iload_vars = ""
    new_iload_vars = ""

    old_iload_finish = (
        "      OB_LOADED = 1\n"
        "      OB_ACTIVE = 1\n"
        "      OB_NSEEN = 0\n"
        "      OB_NSEEN_E = 0\n"
        "      OB_ATTEMPT = 1\n"
        "      DO K=1, N_CAPACITY\n"
        "        EEVAL(K) = 0\n"
        "      ENDDO\n"
        "      CLOSE(92)"
    )
    new_iload_finish = (
        "      OB_LOADED = 1\n"
        "      OB_ACTIVE = 1\n"
        "      OB_NSEEN = 0\n"
        "      OB_NSEEN_E = 0\n"
        "      OB_ATTEMPT = 1\n"
        "      DO K=1, N_CAPACITY\n"
        "        EEVAL(K) = 0\n"
        "      ENDDO\n"
        "C     EXP_V5 Defect-E fix: in FRESH/transfer mode (RL_STAGE .NE. 2),\n"
        "C     initialize DN_C/DN_T and SV_PHASE_COMMITTED/TRIAL from D_LB_N\n"
        "C     (zero for fresh C00; transferred d for receiver Hold).\n"
        "      IF (RL_STAGE .NE. 2) THEN\n"
        "        DO I=1, OB_NNODE\n"
        "          DN_C(I) = D_LB_N(I)\n"
        "          DN_T(I) = D_LB_N(I)\n"
        "        ENDDO\n"
        "        DO K=1, OB_NELEM\n"
        "          D_SUM = 0.D0\n"
        "          DO I=1, NNODE_E(K)\n"
        "            D_SUM = D_SUM + D_LB_N(CONN(K, I))\n"
        "          ENDDO\n"
        "          SV_PHASE_COMMITTED(K) = D_SUM / DBLE(NNODE_E(K))\n"
        "          SV_PHASE_TRIAL(K)     = SV_PHASE_COMMITTED(K)\n"
        "        ENDDO\n"
        "      ENDIF\n"
        "      CLOSE(92)"
    )
    text = replace_exact(text, old_iload_finish, new_iload_finish, 1, "ILOAD_OBSTACLE phase seed")

    # Tiny deadzone for ACT_L matching REL_TOL = 1.0D-13
    old_actl = "          IF (CLO .GT. 0.D0) ACT_L(I) = 1"
    new_actl = "          IF (CLO .GT. REL_TOL) ACT_L(I) = 1"
    text = replace_exact(text, old_actl, new_actl, 1, "ACT_L deadzone")

    # 5. Fix Defect D: GETOUTDIR length guards at remaining sites + ICOPY_TEXT INQUIRE + NBADN fix
    old_nbadn = (
        "        IF (D_LB_N(I) .LT. 0.D0 .OR. D_LB_N(I) .GT. 1.D0) NBADN = 1\n"
        "        IF (D_UB_N(I) .LT. 0.D0 .OR. D_UB_N(I) .GT. 1.D0) NBADN = 1"
    )
    new_nbadn = (
        "        IF (D_LB_N(I) .LT. 0.D0 .OR. D_LB_N(I) .GT. 1.D0) NBADN = NBADN + 1\n"
        "        IF (D_UB_N(I) .LT. 0.D0 .OR. D_UB_N(I) .GT. 1.D0) NBADN = NBADN + 1"
    )
    text = replace_exact(text, old_nbadn, new_nbadn, 1, "IREAD_SNAPSHOT NBADN counter")

    old_icopy_full = (
        "      SUBROUTINE ICOPY_TEXT(SRC, DST, IERR)\n"
        "C     RC03-V4-4: line-by-line ASCII copy used to move a fully validated\n"
        "C     temporary receipt to its final publication name.  The source is\n"
        "C     deleted on success.\n"
        "      INCLUDE 'ABA_PARAM.INC'\n"
        "      CHARACTER*(*) SRC, DST\n"
        "      INTEGER IERR\n"
        "      CHARACTER*512 LINE\n"
        "      INTEGER IOS, IV\n"
        "      IERR = 0\n"
        "      OPEN(UNIT=97, FILE=TRIM(SRC), STATUS='OLD', ACTION='READ',\n"
        "     1     IOSTAT=IOS)"
    )
    new_icopy_full = (
        "      SUBROUTINE ICOPY_TEXT(SRC, DST, IERR)\n"
        "C     RC03-V4-4: line-by-line ASCII copy used to move a fully validated\n"
        "C     temporary receipt to its final publication name.  The source is\n"
        "C     deleted on success.\n"
        "      INCLUDE 'ABA_PARAM.INC'\n"
        "      CHARACTER*(*) SRC, DST\n"
        "      INTEGER IERR\n"
        "      LOGICAL LEXIST\n"
        "      CHARACTER*512 LINE\n"
        "      INTEGER IOS, IV\n"
        "      IERR = 0\n"
        "      LEXIST = .FALSE.\n"
        "      INQUIRE(FILE=TRIM(SRC), EXIST=LEXIST)\n"
        "      IF (.NOT. LEXIST) THEN\n"
        "        IERR = 1\n"
        "        RETURN\n"
        "      ENDIF\n"
        "      OPEN(UNIT=97, FILE=TRIM(SRC), STATUS='OLD', ACTION='READ',\n"
        "     1     IOSTAT=IOS)"
    )
    text = replace_exact(text, old_icopy_full, new_icopy_full, 1, "ICOPY_TEXT INQUIRE")

    old_g_ob = (
        "      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)\n"
        "      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_obstacle_v1.txt'\n"
        "      SNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_obstacle_v1.sha256'"
    )
    new_g_ob = (
        "      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)\n"
        "      IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) THEN\n"
        "        RL_FAIL = 101\n"
        "        RL_ARMED = 1\n"
        "        WRITE(7,*) 'A6-OBSTACLE: invalid GETOUTDIR length=', L_OUTDIR\n"
        "        RETURN\n"
        "      ENDIF\n"
        "      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_obstacle_v1.txt'\n"
        "      SNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_obstacle_v1.sha256'"
    )
    text = replace_exact(text, old_g_ob, new_g_ob, 1, "ILOAD_OBSTACLE GETOUTDIR guard")

    old_g_auth = (
        "      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)\n"
        "      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_exec_mode_v3.txt'"
    )
    new_g_auth = (
        "      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)\n"
        "      IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) THEN\n"
        "        RL_MODE  = 3\n"
        "        RL_FAIL  = 50\n"
        "        RL_ARMED = 1\n"
        "        WRITE(7,*) 'A6-FATAL: invalid GETOUTDIR length=', L_OUTDIR\n"
        "        RETURN\n"
        "      ENDIF\n"
        "      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_exec_mode_v3.txt'"
    )
    text = replace_exact(text, old_g_auth, new_g_auth, 1, "IAUTH_MODE GETOUTDIR guard")

    old_g_wsnap = (
        "      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)\n"
        "      SNAPF = TRIM(OUTDIR_STR(1:L_OUTDIR)) //\n"
        "     1        '/cb_committed_state_v3.bin'"
    )
    new_g_wsnap = (
        "      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)\n"
        "      IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) THEN\n"
        "        RL_FAIL = 58\n"
        "        RL_ARMED = 1\n"
        "        RETURN\n"
        "      ENDIF\n"
        "      SNAPF = TRIM(OUTDIR_STR(1:L_OUTDIR)) //\n"
        "     1        '/cb_committed_state_v3.bin'"
    )
    text = replace_exact(text, old_g_wsnap, new_g_wsnap, 2, "IWRITE_SNAPSHOT/RECEIPT GETOUTDIR guard")

    old_g_rstate = (
        "      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)\n"
        "      IF (TRIM(RL_PREDDIR) .EQ. 'SAME') THEN\n"
        "        RSTDIR = TRIM(OUTDIR_STR(1:L_OUTDIR))"
    )
    new_g_rstate = (
        "      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)\n"
        "      IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) THEN\n"
        "        RL_FAIL = 51\n"
        "        RL_ARMED = 1\n"
        "        RETURN\n"
        "      ENDIF\n"
        "      IF (TRIM(RL_PREDDIR) .EQ. 'SAME') THEN\n"
        "        RSTDIR = TRIM(OUTDIR_STR(1:L_OUTDIR))"
    )
    text = replace_exact(text, old_g_rstate, new_g_rstate, 1, "IRESTORE_STATE GETOUTDIR guard")

    old_g_probe = (
        "      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)\n"
        "      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/a6_marker_probe.tmp'"
    )
    new_g_probe = (
        "      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)\n"
        "      IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) THEN\n"
        "        RL_MRKB = -1\n"
        "        RETURN\n"
        "      ENDIF\n"
        "      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/a6_marker_probe.tmp'"
    )
    text = replace_exact(text, old_g_probe, new_g_probe, 1, "PROBE_MARKER GETOUTDIR guard")

    old_g_uext_csv = (
        "        IF (RL_STAGE .EQ. 1) THEN\n"
        "C         Frozen CSV convention for a fresh analysis (unchanged).\n"
        "          CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)\n"
        "          CSV_FULL_PATH = OUTDIR_STR(1:L_OUTDIR) //\n"
        "     1                    '/uel_energy_balance.csv'"
    )
    new_g_uext_csv = (
        "        IF (RL_STAGE .EQ. 1) THEN\n"
        "C         Frozen CSV convention for a fresh analysis (unchanged).\n"
        "          CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)\n"
        "          IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) THEN\n"
        "            RL_FAIL = 50\n"
        "            RL_ARMED = 1\n"
        "            RETURN\n"
        "          ENDIF\n"
        "          CSV_FULL_PATH = OUTDIR_STR(1:L_OUTDIR) //\n"
        "     1                    '/uel_energy_balance.csv'"
    )
    text = replace_exact(text, old_g_uext_csv, new_g_uext_csv, 1, "UEXTERNALDB LOP=0 CSV guard")

    text, anchor = recompute_and_embed_anchor(text)
    EXP_V5.write_bytes(text.encode("latin-1"))
    v5_sha = sha256_bytes(EXP_V5.read_bytes())
    info = {
        "exp_v4_sha256": v4_sha,
        "exp_v5_path": str(EXP_V5.relative_to(REPO_ROOT)).replace("\\", "/"),
        "exp_v5_sha256": v5_sha,
        "exp_v5_anchor": anchor,
        "exp_v5_bytes": EXP_V5.stat().st_size,
        "exp_v4_preserved_unchanged": (sha256_bytes(EXP_V4.read_bytes()) == EXPECTED_V4_SHA),
    }
    print(json.dumps(info, indent=2))
    return info


if __name__ == "__main__":
    build_exp_v5()
