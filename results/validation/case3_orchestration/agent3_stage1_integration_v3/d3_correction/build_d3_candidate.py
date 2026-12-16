# -*- coding: utf-8 -*-
"""build_d3_candidate.py

Builds the ONE isolated RC03 V4 descendant of ORCH61 D3
    A6_RC03_V4_RECEIPT_PRESENCE_NATIVE_ABORT_CORRECTION_V1

from the authenticated parent
    models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03_v4/
        f42_mixed_uel_restart_aware_rc03_v4.for
    sha256 92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F

Every edit is an exact, asserted, single-occurrence string replacement, so
the diff against the parent is exactly the correction and nothing else.
The A6_UEL_ANCHOR constant is regenerated from the corrected bytes by the
documented rule (SHA-256 of the source with the 64 hex digits replaced by
'0'*64).

Usage:  python build_d3_candidate.py
Writes: f42_mixed_uel_restart_aware_rc03_v4_d3.for  (next to this script)
        D3_BUILD_RECORD.json
"""
from __future__ import print_function

import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
PARENT_REL = ("models/pandey_kumar_mode1/329_agent6_c00_pipeline/"
              "restart_variant_rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for")
PARENT = os.path.join(REPO, PARENT_REL)
PARENT_SHA = ("92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF"
              "45CBE2F34F")
OUT_NAME = "f42_mixed_uel_restart_aware_rc03_v4_d3.for"

ANCHOR_OLD = ("05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA")


def sha256_text(t):
    return hashlib.sha256(t.encode("latin-1")).hexdigest().upper()


ANCHOR_RE = re.compile(r"A6_UEL_ANCHOR = '([0-9A-F]{32})'//\n"
                       r"\s+1\s+'([0-9A-F]{32})'")


def anchor_of(text):
    """The documented anchor rule: zero the 64 declared anchor digits."""
    z = "0" * 32
    m = ANCHOR_RE.search(text)
    assert m is not None
    digits = m.group(1) + m.group(2)
    old = digits[:32] + "'//\n     1                '" + digits[32:]
    assert text.count(old) == 1
    return sha256_text(text.replace(old, z + "'//\n     1                '" + z))


EDITS = []


def edit(tag, old, new):
    EDITS.append((tag, old, new))


# ----------------------------------------------------------------------
# E1  IRCPT_PRESENT: OPEN(STATUS='OLD') -> explicit INQUIRE + 3 states
# ----------------------------------------------------------------------
edit("D3-C01-IRCPT-PRESENT-INQUIRE",
     """      INTEGER FUNCTION IRCPT_PRESENT(IDUMMY)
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
""",
     """      INTEGER FUNCTION IRCPT_PRESENT(IDUMMY)
C     RC03-A / D3: inquire for an accepted-hold receipt manifest.
C     D3-C01: this used to be an OPEN(...,STATUS='OLD') of a file that
C     is contractually ABSENT at stage 1.  The runtime aborted the whole
C     analysis although IOSTAT was supplied (job 1429020, forrtl
C     severe (29), unit 94).  The probe is now an explicit INQUIRE and
C     has THREE distinct outcomes:
C       0 = ABSENT          positively established to not exist
C       1 = PRESENT         positively established to exist
C       2 = ERROR_OR_INDETERMINATE  existence could not be established
C     Only 0 may permit FRESH initialisation or a new publication.
      INCLUDE 'ABA_PARAM.INC'
      INTEGER IDUMMY, IOS, L_OUTDIR
      LOGICAL LEX
      CHARACTER*512 OUTDIR_STR, FNAME
      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)
      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) //
     1        '/cb_hold_receipt_v2.manifest'
      LEX = .FALSE.
      IOS = 0
      INQUIRE(FILE=TRIM(FNAME), EXIST=LEX, IOSTAT=IOS)
      IRCPT_PRESENT = IRCPT_CLASSIFY(LEX, IOS)
      RETURN
      END

      INTEGER FUNCTION IRCPT_CLASSIFY(LEX, IOS)
C     D3-C01: the single decision point of the receipt-presence probe,
C     kept separate so that every outcome - including an inquiry error
C     - is exercised by the offline regression harness.
      LOGICAL LEX
      INTEGER IOS
      IF (IOS .NE. 0) THEN
        IRCPT_CLASSIFY = 2
      ELSE IF (LEX) THEN
        IRCPT_CLASSIFY = 1
      ELSE
        IRCPT_CLASSIFY = 0
      ENDIF
      RETURN
      END
""")

# ----------------------------------------------------------------------
# E2  caller 1: UEXTERNALDB LOP=0, FRESH branch
# ----------------------------------------------------------------------
edit("D3-C02-CALLER-INIT",
     """        ELSE IF (RL_MODE .EQ. 1) THEN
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
""",
     """        ELSE IF (RL_MODE .EQ. 1) THEN
C         authenticated FRESH analysis
C         D3-C02: three outcomes.  ONLY positively established absence
C         may enter the FRESH lifecycle; PRESENT and
C         ERROR_OR_INDETERMINATE are both refusal conditions.
          IRCPT_ST = IRCPT_PRESENT(0)
          IF (IRCPT_ST .EQ. 0) THEN
            RL_STAGE = 1
          ELSE IF (IRCPT_ST .EQ. 1) THEN
            RL_FAIL  = 52
            RL_ARMED = 1
            RL_STAGE = 0
            WRITE(7,*) 'A6-FATAL: FRESH declared but a hold receipt ',
     1                 'manifest is present in the working directory'
          ELSE IF (IRCPT_ST .EQ. 2) THEN
            RL_FAIL  = 59
            RL_ARMED = 1
            RL_STAGE = 0
            WRITE(7,*) 'A6-FATAL: FRESH declared but the hold receipt ',
     1                 'presence inquiry is indeterminate; refusing ',
     2                 'initialisation'
          ELSE
            RL_FAIL  = 59
            RL_ARMED = 1
            RL_STAGE = 0
            WRITE(7,*) 'A6-FATAL: receipt presence undefined; ',
     1                 'refusing initialisation'
          ENDIF
""")

# ----------------------------------------------------------------------
# E3  caller 2: IWRITE_SNAPSHOT publication guard
# ----------------------------------------------------------------------
edit("D3-C03-CALLER-PUBLISH",
     """C     V4-RC03-V4-4: the receipt manifest is the publication token.  A
C     receipt already present in this directory means the terminal
C     checkpoint of this directory is already owned: refuse.
      IF (IRCPT_PRESENT(0) .EQ. 1) THEN
        RL_FAIL  = 57
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: a receipt manifest is already ',
     1    'present; refusing to overwrite the publication token'
        RETURN
      ENDIF
""",
     """C     V4-RC03-V4-4: the receipt manifest is the publication token.  A
C     receipt already present in this directory means the terminal
C     checkpoint of this directory is already owned: refuse.
C     D3-C03: three outcomes.  ONLY positively established absence may
C     permit a new publication; PRESENT and ERROR_OR_INDETERMINATE are
C     both refusal conditions.
      IRCPT_ST = IRCPT_PRESENT(0)
      IF (IRCPT_ST .EQ. 0) THEN
C       positively established absence: publication may proceed
        CONTINUE
      ELSE IF (IRCPT_ST .EQ. 1) THEN
        RL_FAIL  = 57
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: a receipt manifest is already ',
     1    'present; refusing to overwrite the publication token'
        RETURN
      ELSE IF (IRCPT_ST .EQ. 2) THEN
        RL_FAIL  = 60
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: receipt presence is indeterminate; ',
     1    'refusing to publish a new token'
        RETURN
      ELSE
        RL_FAIL  = 60
        RL_ARMED = 1
        WRITE(7,*) 'A6-SNAPSHOT: receipt presence undefined; ',
     1    'refusing to publish a new token'
        RETURN
      ENDIF
""")

# ----------------------------------------------------------------------
# E4  local declarations of the two callers
# ----------------------------------------------------------------------
edit("D3-C04-DECL-UEXTERNALDB",
     """      INTEGER LOP, LRESTART, KSTEP, KINC, I, KPT, N_ACTIVE
""",
     """      INTEGER LOP, LRESTART, KSTEP, KINC, I, KPT, N_ACTIVE
      INTEGER IRCPT_ST
""")

edit("D3-C05-DECL-IWRITE-SNAPSHOT",
     """      INTEGER I, KPT, MAXI, IOS, L_OUTDIR, NSZ, NEVAL, NEXP, IERR
""",
     """      INTEGER I, KPT, MAXI, IOS, L_OUTDIR, NSZ, NEVAL, NEXP, IERR
      INTEGER IRCPT_ST
""")

# ----------------------------------------------------------------------
# E6  IREAD_RECEIPT: required predecessor receipt must refuse cleanly
# ----------------------------------------------------------------------
edit("D3-C06-IREAD-RECEIPT-INQUIRE",
     """      CHARACTER*512 LINE
      INTEGER IOS
      INTEGER*8 IH, IHASH_STR
""",
     """      CHARACTER*512 LINE
      INTEGER IOS
      LOGICAL LEX
      INTEGER*8 IH, IHASH_STR
""")

edit("D3-C07-IREAD-RECEIPT-GUARD",
     """      OPEN(UNIT=94, FILE=TRIM(RECF), STATUS='OLD', ACTION='READ',
     1     IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 31
        RETURN
      ENDIF
""",
     """C     D3-C06: inquire before opening.  A missing required predecessor
C     receipt is a controlled refusal (31), never a runtime abort.
      LEX = .FALSE.
      IOS = 0
      INQUIRE(FILE=TRIM(RECF), EXIST=LEX, IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 30
        RETURN
      ENDIF
      IF (.NOT. LEX) THEN
        IERR = 31
        RETURN
      ENDIF
      OPEN(UNIT=94, FILE=TRIM(RECF), STATUS='OLD', ACTION='READ',
     1     IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 31
        RETURN
      ENDIF
""")

# ----------------------------------------------------------------------
# E8  IREAD_SNAPSHOT: same guard for the required predecessor snapshot
# ----------------------------------------------------------------------
edit("D3-C08-IREAD-SNAPSHOT-GUARD",
     """      OPEN(UNIT=93, FILE=TRIM(FNAME), FORM='UNFORMATTED',
     1     STATUS='OLD', ACTION='READ', IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 11
        RETURN
      ENDIF
""",
     """C     D3-C08: inquire before opening.  A missing required predecessor
C     snapshot is a controlled refusal (11), never a runtime abort.
      LEX = .FALSE.
      IOS = 0
      INQUIRE(FILE=TRIM(FNAME), EXIST=LEX, IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 10
        RETURN
      ENDIF
      IF (.NOT. LEX) THEN
        IERR = 11
        RETURN
      ENDIF
      OPEN(UNIT=93, FILE=TRIM(FNAME), FORM='UNFORMATTED',
     1     STATUS='OLD', ACTION='READ', IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 11
        RETURN
      ENDIF
""")

edit("D3-C09-DECL-IREAD-SNAPSHOT",
     """      INTEGER IOS, NREC, IVER, STEPW, INCW, MRK, NPHYSD, MAXI2
""",
     """      INTEGER IOS, NREC, IVER, STEPW, INCW, MRK, NPHYSD, MAXI2
      LOGICAL LEX
""")


# ----------------------------------------------------------------------
def main():
    raw = open(PARENT, "rb").read()
    parent_sha = hashlib.sha256(raw).hexdigest().upper()
    if parent_sha != PARENT_SHA:
        raise SystemExit("PARENT MISMATCH: %s" % parent_sha)
    text = raw.decode("latin-1")
    parent_anchor = anchor_of(text)
    if parent_anchor != ANCHOR_OLD:
        raise SystemExit("PARENT ANCHOR MISMATCH: %s" % parent_anchor)
    applied = []
    for tag, old, new in EDITS:
        n = text.count(old)
        if n != 1:
            raise SystemExit("EDIT %s matched %d times (must be 1)" % (tag, n))
        for ln in new.split("\n"):
            body = ln.rstrip()
            if len(body) > 72 and not body.lstrip().startswith("C"):
                raise SystemExit("EDIT %s: code line over 72 columns: %r"
                                 % (tag, body))
        text = text.replace(old, new)
        applied.append(tag)

    text = text.replace(ANCHOR_OLD[:32] + "'//\n     1                '"
                        + ANCHOR_OLD[32:],
                        "0" * 32 + "'//\n     1                '" + "0" * 32)
    anchor_new = sha256_text(text)
    text = text.replace("0" * 32 + "'//\n     1                '" + "0" * 32,
                        anchor_new[:32] + "'//\n     1                '"
                        + anchor_new[32:])
    if anchor_of(text) != anchor_new:
        raise SystemExit("ANCHOR NOT SELF-CONSISTENT")
    if anchor_new == ANCHOR_OLD:
        raise SystemExit("ANCHOR UNCHANGED: the correction did not move it")

    out = os.path.join(HERE, OUT_NAME)
    with open(out, "wb") as fh:
        fh.write(text.encode("latin-1"))
    cand_sha = hashlib.sha256(text.encode("latin-1")).hexdigest().upper()
    rec = {
        "operation_id":
            "A6_RC03_V4_RECEIPT_PRESENCE_NATIVE_ABORT_CORRECTION_V1",
        "parent_source": PARENT_REL, "parent_sha256": parent_sha,
        "candidate_source": os.path.basename(out),
        "candidate_sha256": cand_sha,
        "candidate_bytes": len(text.encode("latin-1")),
        "parent_bytes": len(raw),
        "edits_applied": applied,
        "n_edits": len(applied),
        "anchor_old": ANCHOR_OLD, "anchor_new": anchor_new,
        "anchor_rule": "SHA-256 of the source bytes with the 64 hex digits of "
                       "A6_UEL_ANCHOR replaced by '0'*64",
        "deployment_authorized": False,
    }
    with open(os.path.join(HERE, "D3_BUILD_RECORD.json"), "w",
              encoding="utf-8", newline="\n") as fh:
        json.dump(rec, fh, indent=1, sort_keys=True)
    print(json.dumps(rec, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
