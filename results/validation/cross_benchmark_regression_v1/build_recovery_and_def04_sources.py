"""Generate isolated recovery & DEF-04 sources and B45K V4 / RC03 R1 manifests.

Preserves all immutable/frozen sources (CE8D5EDC, RC03 V4 92D1A3EC, EXP_V1 AB5267E1,
F1721 2ECEB8B3, and submit_C3_B45K_RIKS_SOLVE.pbs V3) untouched.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

REPO_ROOT = Path(__file__).resolve().parents[3]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def patch_inquire_before_old_open(text: str, receipt_name: str) -> tuple[str, int]:
    """Guard every OPEN(..., STATUS='OLD', ...) with INQUIRE(..., EXIST=LEXIST).

    Prevents Abaqus/ifort for_open forrtl severe (29) aborts on missing files.
    """
    patches = [
        # 1. IRCPT_PRESENT (tri-state INQUIRE(..., EXIST=LEXIST, IOSTAT=IOS); validate L_OUTDIR BEFORE substring!)
        (
            "      INTEGER IDUMMY, IOS, L_OUTDIR\n"
            "      CHARACTER*512 OUTDIR_STR, FNAME\n"
            "      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)\n"
            "      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) //\n"
            f"     1        '/{receipt_name}'\n"
            "      IRCPT_PRESENT = 0\n"
            "      OPEN(UNIT=94, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ',\n"
            "     1     IOSTAT=IOS)\n"
            "      IF (IOS .EQ. 0) THEN\n"
            "        IRCPT_PRESENT = 1\n"
            "        CLOSE(94)\n"
            "      ENDIF\n",
            "      INTEGER IDUMMY, IOS, L_OUTDIR\n"
            "      LOGICAL LEXIST\n"
            "      CHARACTER*512 OUTDIR_STR, FNAME\n"
            "      IRCPT_PRESENT = -1\n"
            "      CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)\n"
            "      IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) RETURN\n"
            "      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) //\n"
            f"     1        '/{receipt_name}'\n"
            "      LEXIST = .FALSE.\n"
            "      IOS = -1\n"
            "      INQUIRE(FILE=TRIM(FNAME), EXIST=LEXIST, IOSTAT=IOS)\n"
            "      IF (IOS .NE. 0) THEN\n"
            "        IRCPT_PRESENT = -1\n"
            "        RETURN\n"
            "      ENDIF\n"
            "      IF (LEXIST) THEN\n"
            "        IRCPT_PRESENT = 1\n"
            "      ELSE\n"
            "        IRCPT_PRESENT = 0\n"
            "      ENDIF\n",
        ),
        # 1b. Both IRCPT_PRESENT callers must require confirmed absence (.EQ. 0 -> fail closed on .NE. 0)
        (
            "          IF (IRCPT_PRESENT(0) .EQ. 1) THEN\n"
            "            RL_FAIL  = 52",
            "          IF (IRCPT_PRESENT(0) .NE. 0) THEN\n"
            "            RL_FAIL  = 52",
        ),
        (
            "      IF (IRCPT_PRESENT(0) .EQ. 1) THEN\n"
            "        RL_FAIL  = 57",
            "      IF (IRCPT_PRESENT(0) .NE. 0) THEN\n"
            "        RL_FAIL  = 57",
        ),
        # 2. IAUTH_MODE (cb_exec_mode_v3.txt)
        (
            "      INTEGER IOS, L_OUTDIR, IERR, ICHECK_HEX\n"
            "      CHARACTER*512 OUTDIR_STR, FNAME, SNAME, LINE",
            "      INTEGER IOS, L_OUTDIR, IERR, ICHECK_HEX\n"
            "      LOGICAL LEXIST\n"
            "      CHARACTER*512 OUTDIR_STR, FNAME, SNAME, LINE",
        ),
        (
            "      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_exec_mode_v3.txt'\n"
            "      OPEN(UNIT=94, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ',\n"
            "     1     IOSTAT=IOS)",
            "      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_exec_mode_v3.txt'\n"
            "      LEXIST = .FALSE.\n"
            "      INQUIRE(FILE=TRIM(FNAME), EXIST=LEXIST)\n"
            "      IF (.NOT. LEXIST) THEN\n"
            "        RL_MODE  = 3\n"
            "        RL_FAIL  = 51\n"
            "        RL_ARMED = 1\n"
            "        WRITE(7,*) 'A6-MODE: descriptor missing (INQUIRE=.FALSE.)'\n"
            "        WRITE(7,*) 'A6-MODE: resolved descriptor path=', TRIM(FNAME)\n"
            "        RETURN\n"
            "      ENDIF\n"
            "      OPEN(UNIT=94, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ',\n"
            "     1     IOSTAT=IOS)",
        ),
        # 3. IAUTH_SCAN (cb_attempt_auth_v1.txt)
        (
            "      INTEGER IOS, ICHECK_HEX\n"
            "      IERR = 0\n"
            "      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_attempt_auth_v1.txt'\n"
            "      OPEN(UNIT=94, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ',\n"
            "     1     IOSTAT=IOS)\n",
            "      INTEGER IOS, ICHECK_HEX\n"
            "      LOGICAL LEXIST\n"
            "      IERR = 0\n"
            "      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_attempt_auth_v1.txt'\n"
            "      LEXIST = .FALSE.\n"
            "      INQUIRE(FILE=TRIM(FNAME), EXIST=LEXIST)\n"
            "      IF (.NOT. LEXIST) THEN\n"
            "        IERR = 1\n"
            "        RETURN\n"
            "      ENDIF\n"
            "      OPEN(UNIT=94, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ',\n"
            "     1     IOSTAT=IOS)\n",
        ),
        # 4. IREAD_RECEIPT
        (
            "      CHARACTER*512 LINE\n"
            "      INTEGER IOS\n"
            "      INTEGER*8 IH, IHASH_STR\n",
            "      CHARACTER*512 LINE\n"
            "      INTEGER IOS\n"
            "      LOGICAL LEXIST\n"
            "      INTEGER*8 IH, IHASH_STR\n",
        ),
        (
            "      OPEN(UNIT=94, FILE=TRIM(RECF), STATUS='OLD', ACTION='READ',\n"
            "     1     IOSTAT=IOS)\n"
            "      IF (IOS .NE. 0) THEN\n"
            "        IERR = 31\n",
            "      LEXIST = .FALSE.\n"
            "      INQUIRE(FILE=TRIM(RECF), EXIST=LEXIST)\n"
            "      IF (.NOT. LEXIST) THEN\n"
            "        IERR = 31\n"
            "        RETURN\n"
            "      ENDIF\n"
            "      OPEN(UNIT=94, FILE=TRIM(RECF), STATUS='OLD', ACTION='READ',\n"
            "     1     IOSTAT=IOS)\n"
            "      IF (IOS .NE. 0) THEN\n"
            "        IERR = 31\n",
        ),
        # 5. IRESTORE_STATE
        (
            "      CHARACTER*16 MAGIC, MAGIC2\n"
            "      CHARACTER*64 HJOBD\n"
            "      IERR = 0\n"
            "      OPEN(UNIT=93, FILE=TRIM(FNAME), FORM='UNFORMATTED',\n"
            "     1     STATUS='OLD', ACTION='READ', IOSTAT=IOS)\n",
            "      CHARACTER*16 MAGIC, MAGIC2\n"
            "      CHARACTER*64 HJOBD\n"
            "      LOGICAL LEXIST\n"
            "      IERR = 0\n"
            "      LEXIST = .FALSE.\n"
            "      INQUIRE(FILE=TRIM(FNAME), EXIST=LEXIST)\n"
            "      IF (.NOT. LEXIST) THEN\n"
            "        IERR = 11\n"
            "        RETURN\n"
            "      ENDIF\n"
            "      OPEN(UNIT=93, FILE=TRIM(FNAME), FORM='UNFORMATTED',\n"
            "     1     STATUS='OLD', ACTION='READ', IOSTAT=IOS)\n",
        ),
    ]
    count = 0
    for old, new in patches:
        assert old in text, f"Missing patch target: {old[:60]!r}"
        text = text.replace(old, new, 1)
        count += 1
    return text, count


def recompute_and_embed_anchor(text: str) -> tuple[str, str]:
    """Recompute anchor = SHA256(source with 64-hex-char anchor literal replaced by '0'*64)."""
    pat = re.compile(
        r"((?:A6_UEL_ANCHOR|OUT)\s*=\s*')([0-9A-Fa-f]{32})('//\s*\n\s*1\s*')([0-9A-Fa-f]{32})(')",
        re.MULTILINE,
    )
    m = pat.search(text)
    if not m:
        raise RuntimeError("Could not locate A6_UEL_ANCHOR / IA6_ANCHOR literal in source")
    zeroed = pat.sub(r"\g<1>" + ("0" * 32) + r"\g<3>" + ("0" * 32) + r"\g<5>", text)
    if len(zeroed) != len(text):
        raise RuntimeError("Zeroed anchor text length mismatch")
    anchor = sha256_bytes(zeroed.encode("utf-8"))
    updated = pat.sub(r"\g<1>" + anchor[:32] + r"\g<3>" + anchor[32:] + r"\g<5>", text)
    return updated, anchor


def build_rc03_v4_r3() -> dict:
    src_path = REPO_ROOT / "models/pandey_kumar_mode1/333_rc03v4_stage1_hold_dc_v2/f42_mixed_uel_restart_aware_rc03_v4.for"
    out_path = REPO_ROOT / "models/pandey_kumar_mode1/333_rc03v4_stage1_hold_dc_v2/f42_mixed_uel_restart_aware_rc03_v4_r3.for"
    text = src_path.read_text(encoding="utf-8")
    text, count = patch_inquire_before_old_open(text, "cb_hold_receipt_v2.manifest")
    old_hex = (
        "      INTEGER IOS\n"
        "      HEX = ' '\n"
        "      IERR = 0\n"
        "      OPEN(UNIT=97, FILE=TRIM(F), STATUS='OLD', ACTION='READ',\n"
        "     1     IOSTAT=IOS)\n"
    )
    new_hex = (
        "      INTEGER IOS\n"
        "      LOGICAL LEXIST\n"
        "      HEX = ' '\n"
        "      IERR = 0\n"
        "      LEXIST = .FALSE.\n"
        "      INQUIRE(FILE=TRIM(F), EXIST=LEXIST)\n"
        "      IF (.NOT. LEXIST) THEN\n"
        "        IERR = 1\n"
        "        RETURN\n"
        "      ENDIF\n"
        "      OPEN(UNIT=97, FILE=TRIM(F), STATUS='OLD', ACTION='READ',\n"
        "     1     IOSTAT=IOS)\n"
    )
    assert old_hex in text
    text = text.replace(old_hex, new_hex, 1)
    count += 1

    text, anchor = recompute_and_embed_anchor(text)
    out_path.write_bytes(text.encode("utf-8"))
    out_sha = sha256_file(out_path)
    return {
        "rc03_v4_r3_path": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "patches_applied": count,
        "anchor_sha256": anchor,
        "uel_sha256": out_sha,
        "bytes": out_path.stat().st_size,
    }


def build_exp_v4_committed_obstacle() -> dict:
    src_path = (
        REPO_ROOT
        / "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_IRR_EXP_OBSTACLE_V1"
        / "restart_variant_rc03_v4_exp_obstacle_v1/f42_mixed_uel_operative_damage_obstacle_exp_v1.for"
    )
    out_dir = REPO_ROOT / "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "f42_mixed_uel_committed_obstacle_exp_v4.for"

    text = src_path.read_text(encoding="utf-8")
    text, count = patch_inquire_before_old_open(text, "cb_hold_receipt_v3.manifest")
    old_hex = (
        "      INTEGER IOS\n"
        "      HEX = ' '\n"
        "      IERR = 0\n"
        "      OPEN(UNIT=97, FILE=TRIM(F), STATUS='OLD', ACTION='READ',\n"
        "     1     IOSTAT=IOS)\n"
    )
    new_hex = (
        "      INTEGER IOS\n"
        "      LOGICAL LEXIST\n"
        "      HEX = ' '\n"
        "      IERR = 0\n"
        "      LEXIST = .FALSE.\n"
        "      INQUIRE(FILE=TRIM(F), EXIST=LEXIST)\n"
        "      IF (.NOT. LEXIST) THEN\n"
        "        IERR = 1\n"
        "        RETURN\n"
        "      ENDIF\n"
        "      OPEN(UNIT=97, FILE=TRIM(F), STATUS='OLD', ACTION='READ',\n"
        "     1     IOSTAT=IOS)\n"
    )
    assert old_hex in text
    text = text.replace(old_hex, new_hex, 1)
    count += 1

    # Guard IOB_LOAD (/cb_obstacle_v1.txt) with INQUIRE before STATUS='OLD'
    old_ob = (
        "      OPEN(UNIT=92, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ',\n"
        "     1     IOSTAT=IOS)\n"
    )
    new_ob = (
        "      IF (.NOT. LEXIST) THEN\n"  # placeholder replaced below cleanly
    )
    # Locate exact IOB_LOAD declarations
    ob_decl_old = (
        "      CHARACTER*512 OUTDIR_STR, FNAME, SNAME, LINE\n"
        "      CHARACTER*64 HEX, ANCH, MSHA, DDG, CDG, ART, ANCHOR\n"
    )
    ob_decl_new = (
        "      LOGICAL LEXIST\n"
        "      CHARACTER*512 OUTDIR_STR, FNAME, SNAME, LINE\n"
        "      CHARACTER*64 HEX, ANCH, MSHA, DDG, CDG, ART, ANCHOR\n"
    )
    assert ob_decl_old in text
    text = text.replace(ob_decl_old, ob_decl_new, 1)
    old_ob_open = (
        "      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_obstacle_v1.txt'\n"
        "      SNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_obstacle_v1.sha256'\n"
        "      OPEN(UNIT=92, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ',\n"
        "     1     IOSTAT=IOS)\n"
    )
    new_ob_open = (
        "      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_obstacle_v1.txt'\n"
        "      SNAME = TRIM(OUTDIR_STR(1:L_OUTDIR)) // '/cb_obstacle_v1.sha256'\n"
        "      LEXIST = .FALSE.\n"
        "      INQUIRE(FILE=TRIM(FNAME), EXIST=LEXIST)\n"
        "      IF (.NOT. LEXIST) THEN\n"
        "        RL_FAIL = 101\n"
        "        RL_ARMED = 1\n"
        "        WRITE(7,*) 'A6-OBSTACLE: artifact missing (INQUIRE=.FALSE.)'\n"
        "        WRITE(7,*) 'A6-OBSTACLE: resolved path=', TRIM(FNAME)\n"
        "        RETURN\n"
        "      ENDIF\n"
        "      OPEN(UNIT=92, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ',\n"
        "     1     IOSTAT=IOS)\n"
    )
    assert old_ob_open in text
    text = text.replace(old_ob_open, new_ob_open, 1)
    count += 1

    # Merge DEF-04 (F1721 committed-state staggered coupling element-loop reads)
    def04_replacements = [
        ("HIST = SV_H_TRIAL(PHYSIDX, KPT)", "HIST = SV_H_COMMITTED(PHYSIDX, KPT)"),
        ("D_VAL = SV_PHASE_TRIAL(PHYSIDX)", "D_VAL = SV_PHASE_COMMITTED(PHYSIDX)"),
        ("HIST = SV_H_TRIAL(PHYSIDX, 1)", "HIST = SV_H_COMMITTED(PHYSIDX, 1)"),
    ]
    def04_count = 0
    for old_s, new_s in def04_replacements:
        n_occ = text.count(old_s)
        assert n_occ >= 1, f"Missing DEF-04 site: {old_s}"
        text = text.replace(old_s, new_s)
        def04_count += n_occ
    assert def04_count == 6, f"Expected 6 DEF-04 read sites (4 JTYPE + 2 driving energy comparisons), got {def04_count}"

    text, anchor = recompute_and_embed_anchor(text)
    out_path.write_bytes(text.encode("utf-8"))
    out_sha = sha256_file(out_path)
    return {
        "exp_v2_path": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "inquire_patches": count,
        "def04_committed_reads_converted": def04_count,
        "anchor_sha256": anchor,
        "uel_sha256": out_sha,
        "bytes": out_path.stat().st_size,
    }


def build_b45k_v4_recovery(rc03_info: dict) -> dict:
    b45k_dir = REPO_ROOT / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep"
    pbs_v3 = b45k_dir / "submit_C3_B45K_RIKS_SOLVE.pbs"
    pbs_v4 = b45k_dir / "submit_C3_B45K_RIKS_SOLVE_V4.pbs"
    man_v3 = b45k_dir / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V3.json"
    man_v4 = b45k_dir / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V4.json"

    pbs_txt = pbs_v3.read_text(encoding="utf-8")
    pbs_txt = pbs_txt.replace(
        '--sta-path "${ATTEMPT_DIR}/C3_B45K_RIKS_SOLVE.sta"',
        '--sta-path "${STAGE_DIR}/C3_B45K_RIKS_SOLVE.sta"',
    )
    pbs_txt = pbs_txt.replace(
        'MANIFEST_NAME="C3_B45K_RIKS_SOLVE_AUTHORIZATION_V3.json"',
        'MANIFEST_NAME="C3_B45K_RIKS_SOLVE_AUTHORIZATION_V4.json"',
    )
    pbs_txt = pbs_txt.replace(
        "#PBS -N C3_B45K_RIKS_SOLVE",
        "#PBS -N C3_B45K_RIKS_SOLVE_V4",
    )
    pbs_txt = pbs_txt.replace(
        "#PBS -o /scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/submit_C3_B45K_RIKS_SOLVE.log",
        "#PBS -o /scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/submit_C3_B45K_RIKS_SOLVE_V4.log",
    )
    pbs_txt = pbs_txt.replace(
        'JOB_NAME="C3_B45K_RIKS_SOLVE"',
        'JOB_NAME="C3_B45K_RIKS_SOLVE_V4"',
    )
    pbs_txt = pbs_txt.replace(
        'GUARD_RESERVATION_ID="RES-C3B45K-RIKS-SOLVE-B3E249"',
        'GUARD_RESERVATION_ID="RES-C3B45K-RIKS-SOLVE-V4-B3E249"',
    )
    pbs_txt = pbs_txt.replace(
        'ATTEMPT_ID="c3b45k_riks_solve_${PBS_JOBID:-manual}"',
        'ATTEMPT_ID="c3b45k_riks_solve_v4_${PBS_JOBID:-manual}"',
    )
    pbs_v4.write_bytes(pbs_txt.encode("utf-8"))
    pbs_v4_sha = sha256_file(pbs_v4).lower()

    man = json.loads(man_v3.read_text(encoding="utf-8"))
    man["batch_name"] = "M1_C3_B45K_RIKS_SOLVE_BATCH_V4"
    man["operation_id"] = "B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY"
    man["variant_id"] = "C3_B45K_RIKS_V4"
    man["predecessor_failure_forensics"] = "results/validation/case3_orchestration/agent4_b45k/B45K_1428866_FAILURE_FORENSICS_20261216.json"
    del man["files"]["submit_C3_B45K_RIKS_SOLVE.pbs"]
    man["files"]["submit_C3_B45K_RIKS_SOLVE_V4.pbs"] = pbs_v4_sha
    cmd = 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/submit_C3_B45K_RIKS_SOLVE_V4.pbs"'
    man["jobs"][0]["id"] = "C3_B45K_RIKS_SOLVE_V4"
    man["jobs"][0]["pbs"] = "submit_C3_B45K_RIKS_SOLVE_V4.pbs"
    man["jobs"][0]["pbs_guard_reservation_id"] = "RES-C3B45K-RIKS-SOLVE-V4-B3E249"
    man["jobs"][0]["command"] = cmd
    man["jobs"][0]["command_sha256"] = hashlib.sha256(" ".join(cmd.strip().split()).encode("utf-8")).hexdigest().lower()
    man["jobs"][0]["purpose"] = (
        "Corrective V4 rerun of B45K fixed-mesh (45,009 el) forward RIKS solve after 1428866.mmaster02 Exit 247 "
        "watchdog STA-path mismatch (--sta-path now points to ${STAGE_DIR}/C3_B45K_RIKS_SOLVE.sta); "
        "1 CPU, 16 GB, 8 h, 0 retries, frozen CE8D5EDC and deck B3E2494A."
    )
    man["submission_authorized"] = False
    man["manifest_revision"] = "V4"
    man["activation"] = (
        "Corrective V4 technical recovery after 1428866.mmaster02 Exit 247 consumed V3 (remaining historical allowance = 0). "
        "Reuses accepted predecessor datacheck 1428728.mmaster02 and corrects watchdog --sta-path to ${STAGE_DIR}/C3_B45K_RIKS_SOLVE.sta. "
        "Pending fresh unique B45K V4 release and explicit controller pin updates in mode1_execution_gate.py, Submit-Mode1Batch.ps1, and case3_standalone_solve_binding.py."
    )
    man["jobs"][0]["verifier_files"] = ["case3_standalone_solve_binding.py", "submit_C3_B45K_RIKS_SOLVE_V4.pbs"]
    man["historical_v3_failure_record"] = "1428866.mmaster02 (Exit 247, 7211s, --sta-path ATTEMPT_DIR vs STAGE_DIR mismatch, consumed V3 allowance)"
    man["pending_fresh_release_correlation_id"] = "HND-C22R-B45KV4-20261216-001"
    man.pop("review_correlation_id", None)
    man.pop("continuation_review_correlation_id", None)
    man.pop("reconciliation_review_correlation_id", None)
    man["corrective_release_status"] = "PENDING_B45KV4_SINGLE_JOB_RELEASE"
    man_v4.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")

    # Build RC03 V4 R3 PBS and V5 manifest (preserving R1, R2 and V3, V4 untouched)
    s1_dir = REPO_ROOT / "results/validation/case3_orchestration/agent3_stage1_integration_v3"
    s1_pbs_old = s1_dir / "staged/submit_M1_RC03V4_S1_HOLD_DC.pbs"
    s1_pbs_new = s1_dir / "staged/submit_M1_RC03V4_S1_HOLD_DC_R3.pbs"
    s1_man_old = s1_dir / "manifest/STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V1.json"
    s1_man_new = s1_dir / "manifest/STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V5.json"

    r3_sha_lower = rc03_info["uel_sha256"].lower()
    r3_sha_upper = rc03_info["uel_sha256"].upper()
    r3_anch_upper = rc03_info["anchor_sha256"].upper()
    old_rc03_sha_upper = "92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F"
    old_rc03_anch_upper = "05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA"

    spbs_txt = s1_pbs_old.read_text(encoding="utf-8")
    spbs_txt = spbs_txt.replace("submit_M1_RC03V4_S1_HOLD_DC.log", "submit_M1_RC03V4_S1_HOLD_DC_R3.log")
    spbs_txt = spbs_txt.replace("c3_c07q_a1_s1_hold_dc", "c3_c07q_a1_s1_hold_dc_r3")
    spbs_txt = spbs_txt.replace("f42_mixed_uel_restart_aware_rc03_v4.for", "f42_mixed_uel_restart_aware_rc03_v4_r3.for")
    spbs_txt = spbs_txt.replace(old_rc03_sha_upper.lower(), r3_sha_lower)
    s1_pbs_new.write_bytes(spbs_txt.encode("utf-8"))
    s1_pbs_new_sha = sha256_file(s1_pbs_new).lower()

    sman_txt = s1_man_old.read_text(encoding="utf-8")
    sman_txt = sman_txt.replace("c3_c07q_a1_s1_hold_dc", "c3_c07q_a1_s1_hold_dc_r3")
    sman_txt = sman_txt.replace("submit_M1_RC03V4_S1_HOLD_DC.pbs", "submit_M1_RC03V4_S1_HOLD_DC_R3.pbs")
    sman_txt = sman_txt.replace("f42_mixed_uel_restart_aware_rc03_v4.for", "f42_mixed_uel_restart_aware_rc03_v4_r3.for")
    sman_txt = sman_txt.replace(old_rc03_sha_upper, r3_sha_upper)
    sman_txt = sman_txt.replace(old_rc03_anch_upper, r3_anch_upper)
    sman = json.loads(sman_txt)
    sman["batch_name"] = "MODE1_RC03V4_R3_STAGE1_HOLD_DC_V5"
    sman["operation_id"] = "A6_RC03_V4_R3_TRISTATE_STAGE1_DC"
    sman["predecessor_failure_forensics"] = "results/validation/case3_orchestration/agent3_stage1_integration_v3/STAGE1_FAILURE_FORENSICS_1429020_20261216.json"
    sman["experimental_identity"]["path"] = rc03_info["rc03_v4_r3_path"]
    sman["experimental_identity"]["bytes"] = rc03_info["bytes"]
    sman["experimental_identity"]["status"] = "CORRECTIVE_CANDIDATE_R3__ORDERED_LOUTDIR_TRISTATE_INQUIRE__PENDING_RC03R3_RELEASE"
    sman["experimental_identity"]["supersedes_failed_1429020_r1_and_r2"] = {
        "v4_sha256": old_rc03_sha_upper,
        "failed_pbs_job_id": "1429020.mmaster02",
        "r1_sha256": "A9C7E30062440FB850424EC667CBAFA3AA5BBAB53A12F03B8D478D6C33CB3184",
        "r2_sha256": "A2C12D7C6A65A5BCF60AC2A9636B3E2E79077147CAD13CB9032BF54D0254A10C",
        "r3_fix": "Validates L_OUTDIR bounds before OUTDIR_STR(1:L_OUTDIR) substring slice + tri-state INQUIRE(IOSTAT=IOS) + no OPEN in IRCPT_PRESENT; callers require .EQ. 0.",
    }
    sman["input_identity"]["hold_uel"]["path"] = rc03_info["rc03_v4_r3_path"]
    sman["input_identity"]["hold_uel"]["bytes"] = rc03_info["bytes"]
    sman["files"] = {
        "PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp": sman["files"]["PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp"],
        "f42_mixed_uel_restart_aware_rc03_v4_r3.for": r3_sha_lower,
        "submit_M1_RC03V4_S1_HOLD_DC_R3.pbs": s1_pbs_new_sha,
        "job_notifications.sh": sha256_file(REPO_ROOT / "scripts/hpc/notifications/job_notifications.sh").lower(),
    }
    s1_cmd = 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_a6_v4_stage1/submit_M1_RC03V4_S1_HOLD_DC_R3.pbs"'
    sman["jobs"][0]["id"] = "c3_c07q_a1_s1_hold_dc_r3"
    sman["jobs"][0]["user_subroutine"] = "f42_mixed_uel_restart_aware_rc03_v4_r3.for"
    sman["jobs"][0]["uel_sha256"] = r3_sha_lower
    sman["jobs"][0]["pbs"] = "submit_M1_RC03V4_S1_HOLD_DC_R3.pbs"
    sman["jobs"][0]["command"] = s1_cmd
    sman["jobs"][0]["command_sha256"] = hashlib.sha256(" ".join(s1_cmd.strip().split()).encode("utf-8")).hexdigest().lower()
    sman["status"] = "PROPOSAL_ONLY__PENDING_RC03R3_SINGLE_JOB_RELEASE"
    s1_man_new.write_text(json.dumps(sman, indent=2) + "\n", encoding="utf-8")

    return {
        "b45k_pbs_v4_sha256": sha256_file(pbs_v4),
        "b45k_manifest_v4_sha256": sha256_file(man_v4),
        "rc03_pbs_r3_sha256": sha256_file(s1_pbs_new),
        "rc03_manifest_v5_sha256": sha256_file(s1_man_new),
    }


if __name__ == "__main__":
    rc03_info = build_rc03_v4_r3()
    exp_v4_info = build_exp_v4_committed_obstacle()
    b45k_s1_info = build_b45k_v4_recovery(rc03_info)
    print(json.dumps({"rc03_v4_r3": rc03_info, "exp_v4": exp_v4_info, "manifests": b45k_s1_info}, indent=2))
