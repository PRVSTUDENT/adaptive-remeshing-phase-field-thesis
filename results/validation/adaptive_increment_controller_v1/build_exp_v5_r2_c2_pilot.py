#!/usr/bin/env python3
"""Build isolated EXP_V5_R2 C1-Regime-B obstacle UEL, Case 2 V4 pilot DC+SOLVE packages,
and isolated 4-file Stage-1 DC controller candidate (0 live edits, 0 new PBS).

Changes relative to EXP_V5_R1 (40D3803C...):
  - Surgical Fortran change strictly inside IENFORCE (C1 quadratic-linear Regime (B)
    transition on 0 < C_V < EPS_REG with EPS_REG = 1.0D-7 and consistent tangent DP_V)
    plus recomputed self-anchoring IA6_ANCHOR digest.
  - Preserves UEXTERNALDB, UEL, frozen UEL (CE8D5EDC...), Gc/l0/E/nu/k, monotone D_LB_N,
    ICOMMIT_NODES, and A6CBSTATE_v3 snapshot binary ABI unchanged.
  - Surgical Case 2 V4 deck derived from V3 keeping *CONTROLS PARAMETERS=LINE SEARCH / 4
    so the EXP_V5_R2 obstacle solver fix is isolated cleanly against V3/R1 (1429500).
"""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import py_compile
import re
import shutil
import subprocess
import tempfile
from typing import Any, Dict, List

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
CAND_DIR = THIS_DIR / "controller_exp_v5_r2_c2_dc_candidate"

SRC_R1_FOR = PKG_BASE / "P0_case1_c00_exp5_r1_donor_v6_entryq/solve/f42_mixed_uel_committed_obstacle_exp_v5_r1.for"
EXP_V5_R1_UEL = "f42_mixed_uel_committed_obstacle_exp_v5_r1.for"
EXP_V5_R1_UEL_SHA = "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120"
EXP_V5_R1_ANCHOR_SHA = "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F"
FROZEN_UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"

EXP_V5_R2_UEL = "f42_mixed_uel_committed_obstacle_exp_v5_r2.for"

LIVE_SUBMIT = REPO_ROOT / "scripts/hpc/Submit-Mode1Batch.ps1"
LIVE_TRUST = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
LIVE_PREFLIGHT = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"
LIVE_GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"

_R_SPEC = importlib.util.spec_from_file_location("build_entryq_reroute_candidate", THIS_DIR / "build_entryq_reroute_candidate.py")
_R = importlib.util.module_from_spec(_R_SPEC)
assert _R_SPEC.loader is not None
_R_SPEC.loader.exec_module(_R)

sha256_lower = _R.sha256_lower
sha256_upper = _R.sha256_upper
write_lf = _R.write_lf
write_contract_pair = _R.write_contract_pair
replace_exact = _R.replace_exact


CASE2_V4_SPEC: Dict[str, Any] = {
    "key": "P1_CASE2_V4_R2_HOLD",
    "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_HOLD_EQ_V4",
    "hypothesis": (
        "Replace discontinuous penalty in IENFORCE regime (B) of EXP_V5_R1 with C1 "
        "quadratic-linear transition (EPS_REG=1.0D-7, consistent tangent DP_V/DP_U) in EXP_V5_R2 "
        "while preserving V3 Case 2 geometry/mesh/ramp/hold/LINE SEARCH=4 (which passed G_CKPT_02=7.62e-8 "
        "& G_CKPT_05=0.5813 at Inc 455 before R1 chatter at Inc 456) to eliminate period-2 chatter "
        "and complete all 50 hold increments."
    ),
    "u2_hold_mm": 0.006950,
    "u2_knee_mm": 0.005000,
    "dt_step": 0.002,
    "hold_increments": 50,
    "src_dc_dir": PKG_BASE / "P1_case2_c00_exp5_r1_donor_v3_entryq/dc",
    "src_dc_manifest": "M1_PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC_MANIFEST.json",
    "src_dc_deck": "PK_C2_C00_EXP5R1_DONOR_V3.inp",
    "src_solve_dir": PKG_BASE / "P1_case2_c00_exp5_r1_donor_v3_entryq/solve",
    "src_solve_manifest": "M1_PK_C2_C00_EXP5R1_DONOR_V3_EQ_MANIFEST.json",
    "dst_root": PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq",
    "deck_filename": "PK_C2_C00_EXP5R2_DONOR_V4.inp",
    "deck_heading": "EXP_V5_R2 Method C PK_C2_C00_EXP5R2_DONOR_V4",
    "mode": "FRESH",
    "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
    "d_lb_digest": "D6FD6D2EFB65F3D1",
    "conn_digest": "28FF100BA7A75518",
    "nphys": 2906,
    "nnode": 3010,
    "dc": {
        "trust_const": "LANE_B_P1_CASE2_V4_R2_ENTRYQ_DC_CONTRACT_ID",
        "contract_id": "PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1",
        "manifest_name": "M1_PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC_MANIFEST.json",
        "batch_name": "M1_PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC",
        "operation_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_V4_EQ_DC",
        "job_id": "PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC",
        "pbs": "submit_PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC.pbs",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r2_donor_v4_entryq_dc",
        "attempt_id": "pk_c2_c00_exp5r2_donor_v4_eq_dc-0001",
        "auth_id": "PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC-AUTH-0001",
        "reservation_id": "RES-PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC-0001",
        "attempt_prefix": "pk_c2_c00_exp5r2_donor_v4_eq_dc_",
        "walltime_hours": 1,
        "ssh_guard_var": "$isLaneBC2V4R2EqDcUpload",
    },
    "solve": {
        "trust_const": "LANE_B_P1_CASE2_V4_R2_ENTRYQ_SOLVE_CONTRACT_ID",
        "contract_id": "PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_EXACT_BINDING_V1",
        "manifest_name": "M1_PK_C2_C00_EXP5R2_DONOR_V4_EQ_MANIFEST.json",
        "batch_name": "M1_PK_C2_C00_EXP5R2_DONOR_V4_EQ",
        "operation_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_V4_EQ_SOLVE",
        "job_id": "PK_C2_C00_EXP5R2_DONOR_V4_EQ",
        "pbs": "submit_PK_C2_C00_EXP5R2_DONOR_V4_EQ.pbs",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r2_donor_v4_entryq_solve",
        "attempt_id": "pk_c2_c00_exp5r2_donor_v4_eq-0001",
        "auth_id": "PK_C2_C00_EXP5R2_DONOR_V4_EQ-AUTH-0001",
        "reservation_id": "RES-PK_C2_C00_EXP5R2_DONOR_V4_EQ-0001",
        "attempt_prefix": "pk_c2_c00_exp5r2_donor_v4_eq_",
        "walltime_hours": 2,
        "stage_kind": "DONOR_SOLVE",
        "ssh_guard_var": "$isLaneBC2V4R2EqSolveUpload",
    },
}


def compute_ia6_anchor_sha(fortran_lf_text: str) -> str:
    """Compute EXP_V5 self-anchor digest (replace the two 32-hex literals inside IA6_ANCHOR with '0'*32)."""
    pat = re.compile(
        r"(      OUT = ')[0-9A-F]{32}('//\n     1      ')[0-9A-F]{32}(')"
    )
    m = pat.search(fortran_lf_text)
    assert m is not None, "IA6_ANCHOR literal block not found"
    zeroed = pat.sub(r"\g<1>" + ("0" * 32) + r"\g<2>" + ("0" * 32) + r"\g<3>", fortran_lf_text, count=1)
    return hashlib.sha256(zeroed.encode("utf-8")).hexdigest().upper()


def build_exp_v5_r2_fortran(r1_text: str) -> tuple[str, str]:
    txt = r1_text.replace("\r\n", "\n")

    old_decl = (
        "      DOUBLE PRECISION RHO_L, RHO_U, FIXV(4), C_V, C_U\n"
        "      PARAMETER (RHO_L=1.0D8, RHO_U=1.0D8)\n"
    )
    new_decl = (
        "      DOUBLE PRECISION RHO_L, RHO_U, EPS_REG, FIXV(4), C_V, C_U\n"
        "      DOUBLE PRECISION P_V, DP_V, P_U, DP_U\n"
        "      PARAMETER (RHO_L=1.0D8, RHO_U=1.0D8, EPS_REG=1.0D-7)\n"
    )
    txt = replace_exact(txt, old_decl, new_decl, "IENFORCE R2 declarations")

    old_reg_b = (
        "C     ---- regime (B): inactive / transition semismooth obstacle -----\n"
        "      DO I=1, NLOC\n"
        "        IF (CFIX(I) .EQ. 0) THEN\n"
        "          C_V = D_LB_N(NID(I)) - UL(I)\n"
        "          IF (C_V .GT. 0.D0) THEN\n"
        "            RL(I) = RL(I) + RHO_L*C_V\n"
        "            AL(I,I) = AL(I,I) + RHO_L\n"
        "          ENDIF\n"
        "          C_U = UL(I) - D_UB_N(NID(I))\n"
        "          IF (C_U .GT. 0.D0) THEN\n"
        "            RL(I) = RL(I) - RHO_U*C_U\n"
        "            AL(I,I) = AL(I,I) + RHO_U\n"
        "          ENDIF\n"
        "        ENDIF\n"
        "      ENDDO\n"
    )
    new_reg_b = (
        "C     ---- regime (B): C1 quadratic-linear transition obstacle --------\n"
        "      DO I=1, NLOC\n"
        "        IF (CFIX(I) .EQ. 0) THEN\n"
        "          C_V = D_LB_N(NID(I)) - UL(I)\n"
        "          IF (C_V .GT. 0.D0) THEN\n"
        "            IF (C_V .LT. EPS_REG) THEN\n"
        "              P_V  = 0.5D0*(RHO_L/EPS_REG)*C_V*C_V\n"
        "              DP_V = (RHO_L/EPS_REG)*C_V\n"
        "            ELSE\n"
        "              P_V  = RHO_L*(C_V - 0.5D0*EPS_REG)\n"
        "              DP_V = RHO_L\n"
        "            ENDIF\n"
        "            RL(I)   = RL(I) + P_V\n"
        "            AL(I,I) = AL(I,I) + DP_V\n"
        "          ENDIF\n"
        "          C_U = UL(I) - D_UB_N(NID(I))\n"
        "          IF (C_U .GT. 0.D0) THEN\n"
        "            IF (C_U .LT. EPS_REG) THEN\n"
        "              P_U  = 0.5D0*(RHO_U/EPS_REG)*C_U*C_U\n"
        "              DP_U = (RHO_U/EPS_REG)*C_U\n"
        "            ELSE\n"
        "              P_U  = RHO_U*(C_U - 0.5D0*EPS_REG)\n"
        "              DP_U = RHO_U\n"
        "            ENDIF\n"
        "            RL(I)   = RL(I) - P_U\n"
        "            AL(I,I) = AL(I,I) + DP_U\n"
        "          ENDIF\n"
        "        ENDIF\n"
        "      ENDDO\n"
    )
    txt = replace_exact(txt, old_reg_b, new_reg_b, "IENFORCE R2 regime (B) C1")

    # Enforce strict Fortran 77 <= 72 columns on all newly edited lines
    for block in (new_decl, new_reg_b):
        for ln in block.splitlines():
            if ln and ln[0] not in ("C", "c", "*", "!") and len(ln) > 72:
                raise AssertionError(f"Edited Fortran line exceeds col 72 ({len(ln)} chars): {ln!r}")

    anchor_sha = compute_ia6_anchor_sha(txt)
    old_anchor = (
        "      OUT = '4668DEFBD1526933F579FEDD738249AE'//\n"
        "     1      'CDB662019293216A3D0B80C79824702F'\n"
    )
    new_anchor = (
        f"      OUT = '{anchor_sha[:32]}'//\n"
        f"     1      '{anchor_sha[32:]}'\n"
    )
    txt = replace_exact(txt, old_anchor, new_anchor, "IA6_ANCHOR R2 literal update")
    assert compute_ia6_anchor_sha(txt) == anchor_sha
    return txt, anchor_sha


def compile_check_fortran(for_path: Path) -> None:
    gfortran = Path(r"C:\strawberry\c\bin\x86_64-w64-mingw32-gfortran.exe")
    libexec = Path(r"C:\strawberry\c\libexec\gcc\x86_64-w64-mingw32\13.1.0")
    if not gfortran.is_file():
        return
    with tempfile.TemporaryDirectory() as td:
        inc_dir = Path(td)
        (inc_dir / "ABA_PARAM.INC").write_text("      IMPLICIT REAL*8 (A-H,O-Z)\n", encoding="ascii")
        obj_out = inc_dir / "exp_v5_r2_compile_check.o"
        res = subprocess.run(
            [str(gfortran), f"-B{libexec}", f"-I{inc_dir}", "-ffixed-line-length-none", "-O2", "-c", str(for_path), "-o", str(obj_out)],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            raise RuntimeError(f"gfortran compile failed:\n{res.stderr}\n{res.stdout}")


def build_case2_v4_deck(src_v3_text: str) -> str:
    txt = replace_exact(
        src_v3_text,
        "** Abaqus Input Deck - EXP_V5_R1 (40D3803C) Shared Method C\n",
        "** Abaqus Input Deck - EXP_V5_R2 (C1 Regime B) Shared Method C\n",
        "V4 header comment",
    )
    txt = replace_exact(
        txt,
        "** Job Label: PK_C2_C00_EXP5R1_DONOR_V3\n",
        "** Job Label: PK_C2_C00_EXP5R2_DONOR_V4\n",
        "V4 job label",
    )
    txt = replace_exact(
        txt,
        "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR_V3\n",
        "EXP_V5_R2 Method C PK_C2_C00_EXP5R2_DONOR_V4\n",
        "V4 deck heading",
    )
    return txt


def build_r2_auth_txt(spec: Dict[str, Any], campaign_id: str, uel_sha_upper: str, anchor_sha_upper: str) -> str:
    lines = [
        "A6ATTEMPTAUTH v1",
        f"auth_id={spec['auth_id']}",
        f"attempt={spec['attempt_id']}",
        f"campaign={campaign_id}",
        f"operation={spec['operation_id']}",
        f"job={spec['job_id']}",
        "pred=NONE",
        "pred_reservation=NONE",
        f"uel_sha256={uel_sha_upper}",
        f"uel_anchor_sha256={anchor_sha_upper}",
        f"deck_sha256={spec['deck_sha256'].upper()}",
        f"mesh_sha256={spec['mesh_sha256']}",
        "hold_step=0",
        "hold_inc=0",
        "snapshot_sha256=NONE",
        "receipt_sha256=NONE",
        "schema=A6CBSTATE_v3",
        f"mode={spec['mode']}",
        "ENDOFAUTH",
        "",
    ]
    return "\n".join(lines)


def build_r2_exec_mode_txt(spec: Dict[str, Any], campaign_id: str, auth_sha_upper: str, uel_sha_upper: str, anchor_sha_upper: str) -> str:
    lines = [
        "A6EXECMODE v3",
        f"mode={spec['mode']}",
        f"job={spec['job_id']}",
        "pred=NONE",
        f"nphys={spec['nphys']}",
        "pred_dir=NONE",
        f"campaign={campaign_id}",
        f"operation={spec['operation_id']}",
        f"uel_sha256={uel_sha_upper}",
        f"uel_anchor_sha256={anchor_sha_upper}",
        f"deck_sha256={spec['deck_sha256'].upper()}",
        f"mesh_sha256={spec['mesh_sha256']}",
        "pred_reservation=NONE",
        "hold_step=0",
        "hold_inc=0",
        "snapshot_sha256=NONE",
        "receipt_sha256=NONE",
        "schema=A6CBSTATE_v3",
        "marker_bytes=4",
        f"attempt={spec['attempt_id']}",
        f"auth_sha256={auth_sha_upper}",
        "auth_digest_file=cb_attempt_auth_v1.sha256",
        "",
    ]
    return "\n".join(lines)


def build_r2_pbs(spec: Dict[str, Any], uel_filename: str, uel_sha_upper: str) -> str:
    job = spec["job_id"]
    run = spec["run_dir"]
    wall_h = int(spec["walltime_hours"])
    wall_str = f"{wall_h:02d}:00:00"
    wall_s = wall_h * 3600 - 300
    is_dc = spec["job_kind"] == "DATACHECK"
    inact_s = 1800 if is_dc else 7200
    deck = spec["deck_filename"]
    res_id = spec["reservation_id"]
    att_pfx = spec["attempt_prefix"]

    lines = [
        "#!/bin/bash",
        f"#PBS -N {job}",
        "#PBS -l select=1:ncpus=1:mem=16gb",
        f"#PBS -l walltime={wall_str}",
        "#PBS -q entryq",
        "#PBS -j oe",
        "#PBS -r n",
        f"#PBS -o {run}/{spec['pbs'].replace('.pbs', '.log')}",
        "#PBS -m abe",
        "#PBS -M pr21vyci@mailserver.tu-freiberg.de",
        "",
        "set -euo pipefail",
        f'RUN_DIR="{run}"',
        'mkdir -p "${RUN_DIR}/attempts"',
        'cd "${RUN_DIR}"',
        'if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi',
        f'export JOB_NAME="{job}"',
        'export NOTIFICATION_CONFIG="${NOTIFICATION_CONFIG:-${HOME}/.config/adaptive-remeshing/notifications.env}"',
        'source "${RUN_DIR}/job_notifications.sh"',
        "notification_load_config",
        "notification_install_terminal_trap",
        "notify_start",
        "if ! type module >/dev/null 2>&1; then",
        "    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true",
        "fi",
        "module purge",
        "module load gcc/11.4.0 intel/2024.2.0 abaqus/2023",
        "module load python/gcc/11.4.0/3.11.7",
        "command -v ifort",
        f'ATTEMPT_ID="{att_pfx}${{PBS_JOBID:-manual}}"',
        'ATTEMPT_DIR="${RUN_DIR}/attempts/${ATTEMPT_ID}"',
        'mkdir -p "${ATTEMPT_DIR}"',
        f'cp -p "${{RUN_DIR}}/{deck}" "${{ATTEMPT_DIR}}/{deck}"',
        f'cp -p "${{RUN_DIR}}/{uel_filename}" "${{ATTEMPT_DIR}}/{uel_filename}"',
        "for CF in cb_exec_mode_v3.txt cb_exec_mode_v3.sha256 cb_attempt_auth_v1.txt cb_attempt_auth_v1.sha256 cb_obstacle_v1.txt cb_obstacle_v1.sha256; do",
        '    cp -p "${RUN_DIR}/${CF}" "${ATTEMPT_DIR}/${CF}"',
        "done",
        'cd "${ATTEMPT_DIR}"',
    ]
    mode_flags = " datacheck interactive" if is_dc else " interactive"
    if is_dc:
        lines.extend([
            "WD_RC=0",
            f'python3 "${{RUN_DIR}}/n2_execution_guard.py" run-watchdog --work-dir "${{ATTEMPT_DIR}}" --stdout-log "${{ATTEMPT_DIR}}/{job}_stdout.log" --sta-path "${{ATTEMPT_DIR}}/{job}.sta" --inactivity-s {inact_s} --wall-s {wall_s} --exec-record "${{ATTEMPT_DIR}}/{job}_exec_record.json" --attempt-id "${{ATTEMPT_ID}}" --reservation-id "{res_id}" -- abaqus job={job} input="{deck}" user="{uel_filename}" cpus=1 memory="16 gb"{mode_flags} || WD_RC=$?',
            f'if [[ -f "${{ATTEMPT_DIR}}/{job}_exec_record.json" ]]; then cp -p "${{ATTEMPT_DIR}}/{job}_exec_record.json" "${{RUN_DIR}}/{job}_exec_record.json"; fi',
            f'if [[ -f "${{ATTEMPT_DIR}}/{job}.dat" ]]; then cp -p "${{ATTEMPT_DIR}}/{job}.dat" "${{RUN_DIR}}/{job}.dat"; fi',
            'if [[ ! -f "${RUN_DIR}/M1_G0_DC_BINDING.json" ]]; then echo "MISSING_M1_G0_DC_BINDING" >&2; exit 89; fi',
            'cp -p "${RUN_DIR}/M1_G0_DC_BINDING.json" "${ATTEMPT_DIR}/M1_G0_DC_BINDING.json"',
            'G0_MAN_SHA="$(python3 -c \'import json,sys; print(str(json.load(open(sys.argv[1],encoding="utf-8"))["manifest_sha256"]).upper())\' "${ATTEMPT_DIR}/M1_G0_DC_BINDING.json")"',
            "VD_RC=0",
            f'python3 "${{RUN_DIR}}/n2_execution_guard.py" verify-datacheck --attempt-id "${{ATTEMPT_ID}}" --reservation-id "{res_id}" --attempt-dir "${{ATTEMPT_DIR}}" --dc-job "{job}" --dc-dat "${{ATTEMPT_DIR}}/{job}.dat" --dc-msg "${{ATTEMPT_DIR}}/{job}.msg" --dc-stdout "${{ATTEMPT_DIR}}/{job}_stdout.log" --attempt-inp "${{ATTEMPT_DIR}}/{deck}" --attempt-uel "${{ATTEMPT_DIR}}/{uel_filename}" --manifest-sha256 "${{G0_MAN_SHA}}" --exec-record "${{ATTEMPT_DIR}}/{job}_exec_record.json" --expected-inp-sha256 "{spec["deck_sha256"].upper()}" --expected-uel-sha256 "{uel_sha_upper}" --pbs-job-id "${{PBS_JOBID:-manual}}" --binding-json "${{ATTEMPT_DIR}}/M1_G0_DC_BINDING.json" --receipt-out "${{ATTEMPT_DIR}}/G0_EXP5_DATACHECK_RECEIPT.json" || VD_RC=$?',
            'if [[ -f "${ATTEMPT_DIR}/G0_EXP5_DATACHECK_RECEIPT.json" ]]; then cp -p "${ATTEMPT_DIR}/G0_EXP5_DATACHECK_RECEIPT.json" "${RUN_DIR}/G0_EXP5_DATACHECK_RECEIPT.json"; fi',
            'if [[ "${WD_RC}" -ne 0 ]]; then exit "${WD_RC}"; fi',
            'if [[ "${VD_RC}" -ne 0 ]]; then exit "${VD_RC}"; fi',
        ])
    else:
        lines.append(
            f'python3 "${{RUN_DIR}}/n2_execution_guard.py" run-watchdog --work-dir "${{ATTEMPT_DIR}}" --stdout-log "${{ATTEMPT_DIR}}/{job}_stdout.log" --sta-path "${{ATTEMPT_DIR}}/{job}.sta" --inactivity-s {inact_s} --wall-s {wall_s} --exec-record "${{ATTEMPT_DIR}}/{job}_exec_record.json" --attempt-id "${{ATTEMPT_ID}}" --reservation-id "{res_id}" -- abaqus job={job} input="{deck}" user="{uel_filename}" cpus=1 memory="16 gb"{mode_flags}'
        )
    lines.append(f'echo "{job}_FINISHED"')
    lines.append("")
    return "\n".join(lines)


def build_stage_dir(
    spec_root: Dict[str, Any],
    r2_for_text: str,
    r2_anchor_sha: str,
    is_dc: bool,
    predecessor_dc_meta: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    sub = spec_root["dc"] if is_dc else spec_root["solve"]
    src_dir: Path = spec_root["src_dc_dir"] if is_dc else spec_root["src_solve_dir"]
    src_man_name = spec_root["src_dc_manifest"] if is_dc else spec_root["src_solve_manifest"]
    dst_dir: Path = spec_root["dst_root"] / ("dc" if is_dc else "solve")
    dst_dir.mkdir(parents=True, exist_ok=True)

    for fn in ("job_notifications.sh", "n2_execution_guard.py"):
        shutil.copyfile(src_dir / fn, dst_dir / fn)
        assert sha256_lower(src_dir / fn) == sha256_lower(dst_dir / fn)

    uel_path = dst_dir / EXP_V5_R2_UEL
    write_lf(uel_path, r2_for_text)
    uel_sha_low = sha256_lower(uel_path)
    uel_sha_up = uel_sha_low.upper()

    src_obst = (src_dir / "cb_obstacle_v1.txt").read_text(encoding="ascii").replace("\r\n", "\n")
    new_obst = replace_exact(
        src_obst,
        f"uel_anchor={EXP_V5_R1_ANCHOR_SHA}\n",
        f"uel_anchor={r2_anchor_sha}\n",
        "cb_obstacle_v1 R2 uel_anchor",
    )
    obst_low, obst_sig_low = write_contract_pair(dst_dir, "cb_obstacle_v1", new_obst)

    src_deck_text = (spec_root["src_dc_dir"] / spec_root["src_dc_deck"]).read_text(encoding="utf-8").replace("\r\n", "\n")
    new_deck_text = build_case2_v4_deck(src_deck_text)
    write_lf(dst_dir / spec_root["deck_filename"], new_deck_text)
    deck_sha_low = sha256_lower(dst_dir / spec_root["deck_filename"])

    src_man = json.loads((src_dir / src_man_name).read_text(encoding="utf-8"))
    campaign_id = spec_root["campaign_id"]

    spec = {
        "mode": spec_root["mode"],
        "stage": 1 if is_dc else 2,
        "job_kind": "DATACHECK" if is_dc else "SOLVE",
        "job_id": sub["job_id"],
        "operation_id": sub["operation_id"],
        "contract_id": sub["contract_id"],
        "attempt_id": sub["attempt_id"],
        "auth_id": sub["auth_id"],
        "reservation_id": sub["reservation_id"],
        "attempt_prefix": sub["attempt_prefix"],
        "run_dir": sub["run_dir"],
        "pbs": sub["pbs"],
        "walltime_hours": sub["walltime_hours"],
        "deck_filename": spec_root["deck_filename"],
        "deck_sha256": deck_sha_low,
        "nphys": spec_root["nphys"],
        "nnode": spec_root["nnode"],
        "mesh_sha256": spec_root["mesh_sha256"],
    }

    auth_txt = build_r2_auth_txt(spec, campaign_id, uel_sha_up, r2_anchor_sha)
    auth_sha_low, auth_sha_sig = write_contract_pair(dst_dir, "cb_attempt_auth_v1", auth_txt)
    exec_txt = build_r2_exec_mode_txt(spec, campaign_id, auth_sha_low.upper(), uel_sha_up, r2_anchor_sha)
    exec_sha_low, exec_sha_sig = write_contract_pair(dst_dir, "cb_exec_mode_v3", exec_txt)

    pbs_path = dst_dir / sub["pbs"]
    write_lf(pbs_path, build_r2_pbs(spec, EXP_V5_R2_UEL, uel_sha_up))
    pbs_sha_low = sha256_lower(pbs_path)

    files_map = {
        spec_root["deck_filename"]: deck_sha_low,
        EXP_V5_R2_UEL: uel_sha_low,
        "job_notifications.sh": sha256_lower(dst_dir / "job_notifications.sh"),
        "n2_execution_guard.py": sha256_lower(dst_dir / "n2_execution_guard.py"),
        sub["pbs"]: pbs_sha_low,
        "cb_exec_mode_v3.txt": exec_sha_low,
        "cb_exec_mode_v3.sha256": exec_sha_sig,
        "cb_attempt_auth_v1.txt": auth_sha_low,
        "cb_attempt_auth_v1.sha256": auth_sha_sig,
        "cb_obstacle_v1.txt": obst_low,
        "cb_obstacle_v1.sha256": obst_sig_low,
    }

    cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entryq {sub["run_dir"]}/{sub["pbs"]}"'
    cmd_sha = hashlib.sha256(cmd.encode("utf-8")).hexdigest().lower()

    man = json.loads(json.dumps(src_man))
    man_path = dst_dir / sub["manifest_name"]
    man_rel_win = man_path.relative_to(REPO_ROOT).as_posix().replace("/", "\\")
    man["campaign_id"] = campaign_id
    man["batch_name"] = sub["batch_name"]
    man["operation_id"] = sub["operation_id"]
    man["g0_qualification_contract"] = sub["contract_id"]
    man["stage_job_name"] = sub["job_id"]
    man["remote_run_dir"] = sub["run_dir"]
    man["uel_sha256"] = uel_sha_up
    man["uel_content_anchor_sha256"] = r2_anchor_sha
    man["launched_deck_sha256"] = deck_sha_low.upper()
    man["attempt_id"] = sub["attempt_id"]
    man["auth_id"] = sub["auth_id"]
    man["reservation_id"] = sub["reservation_id"]
    man["remediation_note"] = spec_root["hypothesis"]
    man["exp_v5_r2_design"] = {
        "base_uel": EXP_V5_R1_UEL,
        "base_uel_sha256": EXP_V5_R1_UEL_SHA,
        "new_uel": EXP_V5_R2_UEL,
        "new_uel_sha256": uel_sha_up,
        "new_uel_anchor_sha256": r2_anchor_sha,
        "frozen_uel_preserved_sha256": FROZEN_UEL_SHA,
        "regime_b_transition": "C1 quadratic-linear penalty onset on 0 < C_V < EPS_REG with EPS_REG=1.0D-7 and consistent tangent DP_V/DP_U",
        "source_deck": spec_root["src_dc_deck"],
        "source_deck_sha256": sha256_upper(spec_root["src_dc_dir"] / spec_root["src_dc_deck"]),
    }
    if is_dc:
        man["execution_authorization_status"] = "ISOLATED_EXP_V5_R2_STAGE1_DC_CANDIDATE_PENDING_BRIDGE_REVIEW"
    else:
        assert predecessor_dc_meta is not None
        man["execution_authorization_status"] = "NON_EXECUTABLE_OFFLINE_EXP_V5_R2_STAGE2_SOLVE_PENDING_DC_PASS"
        man["predecessor_dc_job_id"] = predecessor_dc_meta["job_id"]
        man["predecessor_dc_manifest_sha256"] = predecessor_dc_meta["manifest_sha256"].lower()
    if "controller_entrypoint" in man:
        man["controller_entrypoint"] = (
            f"powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 -ManifestPath {man_rel_win}"
        )
    man["contract_summary"]["contract_files"] = {k: files_map[k] for k in (
        "cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256",
        "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256",
        "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256",
    )}
    man["files"] = files_map

    job_entry = man["jobs"][0]
    job_entry["id"] = sub["job_id"]
    job_entry["input"] = spec_root["deck_filename"]
    job_entry["user_subroutine"] = EXP_V5_R2_UEL
    job_entry["datacheck"] = f"{spec_root['dc']['job_id']}.dat"
    job_entry["pbs"] = sub["pbs"]
    job_entry["command"] = cmd
    job_entry["command_sha256"] = cmd_sha
    job_entry["walltime_hours"] = int(sub["walltime_hours"])
    job_entry["queue"] = "entryq"
    job_entry["purpose"] = f"[{spec_root['key']}] {spec_root['hypothesis']}"

    write_lf(man_path, json.dumps(man, indent=2) + "\n")
    return {
        "key": spec_root["key"],
        "stage": 1 if is_dc else 2,
        "stage_kind": man["stage_kind"],
        "technical_stage": man["technical_stage"],
        "campaign_id": campaign_id,
        "trust_const": sub["trust_const"],
        "contract_id": sub["contract_id"],
        "job_id": sub["job_id"],
        "operation_id": sub["operation_id"],
        "attempt_id": sub["attempt_id"],
        "auth_id": sub["auth_id"],
        "reservation_id": sub["reservation_id"],
        "attempt_prefix": sub["attempt_prefix"],
        "run_dir": sub["run_dir"],
        "pbs": sub["pbs"],
        "pbs_sha256": pbs_sha_low.upper(),
        "command": job_entry["command"],
        "cb_exec_mode_sha256": exec_sha_low.upper(),
        "cb_attempt_auth_sha256": auth_sha_low.upper(),
        "uel_filename": EXP_V5_R2_UEL,
        "uel_sha256": uel_sha_up,
        "uel_anchor_sha256": r2_anchor_sha,
        "deck_filename": spec_root["deck_filename"],
        "deck_sha256_upper": deck_sha_low.upper(),
        "deck_heading": spec_root["deck_heading"],
        "mesh_sha256": spec_root["mesh_sha256"],
        "d_lb_digest": spec_root["d_lb_digest"],
        "conn_digest": spec_root["conn_digest"],
        "nphys": spec_root["nphys"],
        "nnode": spec_root["nnode"],
        "walltime_hours": sub["walltime_hours"],
        "obst_txt_sha256": obst_low.upper(),
        "manifest_rel": man_path.relative_to(REPO_ROOT).as_posix(),
        "manifest_sha256": sha256_upper(man_path),
        "ssh_guard_var": sub["ssh_guard_var"],
        "u2_hold_mm": spec_root["u2_hold_mm"],
        "hold_increments": spec_root["hold_increments"],
    }


def patch_submit_mode1_batch(src: str, r2_uel_sha_up: str) -> str:
    old_has = (
        "$hasExp5File=$batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5.for'] "
        "-or $batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5_r1.for'] "
        "-or (@($batch.files.PSObject.Properties | Where-Object { ([string]$_.Value).ToUpperInvariant() -in "
        "@('457CBAA00A8D8FC8465A9A8ADA605F69DF410280DA2F9369FC7AB52B565A3E6D',"
        "'40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120') }).Count -gt 0)\n"
    )
    new_has = (
        "$hasExp5File=$batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5.for'] "
        "-or $batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5_r1.for'] "
        f"-or $batch.files.PSObject.Properties['{EXP_V5_R2_UEL}'] "
        "-or (@($batch.files.PSObject.Properties | Where-Object { ([string]$_.Value).ToUpperInvariant() -in "
        "@('457CBAA00A8D8FC8465A9A8ADA605F69DF410280DA2F9369FC7AB52B565A3E6D',"
        "'40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120',"
        f"'{r2_uel_sha_up}') }}).Count -gt 0)\n"
    )
    s = replace_exact(src, old_has, new_has, "Submit-Mode1Batch hasExp5File R2")

    old_ok = " if($batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5_r1.for'] -and ([string]$batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5_r1.for'].Value).ToUpperInvariant() -ceq '40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120'){$g0Exp5Ok = $true}\n"
    new_ok = old_ok + f" if($batch.files.PSObject.Properties['{EXP_V5_R2_UEL}'] -and ([string]$batch.files.PSObject.Properties['{EXP_V5_R2_UEL}'].Value).ToUpperInvariant() -ceq '{r2_uel_sha_up}'){{$g0Exp5Ok = $true}}\n"
    return replace_exact(s, old_ok, new_ok, "Submit-Mode1Batch g0Exp5Ok R2")


def patch_trust_root(src: str, dc_rec: Dict[str, Any]) -> str:
    s = replace_exact(
        src,
        'P0_C1_R1_V6_NOLS_ENTRYQ_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_SOLVE_EXACT_BINDING_V1"\n',
        'P0_C1_R1_V6_NOLS_ENTRYQ_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_SOLVE_EXACT_BINDING_V1"\n'
        + f'{dc_rec["trust_const"]} = "{dc_rec["contract_id"]}"\n',
        "trust_root R2 Stage-1 DC constant",
    )
    s = replace_exact(
        s,
        'EXP_V5_R1_ANCHOR_SHA = "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F"\n',
        'EXP_V5_R1_ANCHOR_SHA = "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F"\n'
        + f'EXP_V5_R2_FILENAME = "{dc_rec["uel_filename"]}"\n'
        + f'EXP_V5_R2_UEL_SHA = "{dc_rec["uel_sha256"]}"\n'
        + f'EXP_V5_R2_ANCHOR_SHA = "{dc_rec["uel_anchor_sha256"]}"\n',
        "trust_root R2 UEL constants",
    )
    obj = {
        "contract_id": dc_rec["contract_id"],
        "manifest_sha256": dc_rec["manifest_sha256"],
        "technical_stage": dc_rec["technical_stage"],
        "campaign_id": dc_rec["campaign_id"],
        "stage": 1,
        "stage_kind": dc_rec["stage_kind"],
        "job": dc_rec["job_id"],
        "job_kind": "DATACHECK",
        "execution_mode": "DATACHECK",
        "operation": dc_rec["operation_id"],
        "attempt_id": dc_rec["attempt_id"],
        "auth_id": dc_rec["auth_id"],
        "reservation_id": dc_rec["reservation_id"],
        "run_dir": dc_rec["run_dir"],
        "pbs": dc_rec["pbs"],
        "pbs_sha256": dc_rec["pbs_sha256"],
        "command": dc_rec["command"],
        "cb_exec_mode_sha256": dc_rec["cb_exec_mode_sha256"],
        "cb_attempt_auth_sha256": dc_rec["cb_attempt_auth_sha256"],
        "uel_filename": dc_rec["uel_filename"],
        "uel_sha256": dc_rec["uel_sha256"],
        "uel_anchor_sha256": dc_rec["uel_anchor_sha256"],
        "deck_filename": dc_rec["deck_filename"],
        "deck_sha256": dc_rec["deck_sha256_upper"],
        "deck_heading": dc_rec["deck_heading"],
        "mesh_sha256": dc_rec["mesh_sha256"],
        "d_lb_digest": dc_rec["d_lb_digest"],
        "conn_digest": dc_rec["conn_digest"],
        "nphys": dc_rec["nphys"],
        "nnode": dc_rec["nnode"],
        "walltime_hours": dc_rec["walltime_hours"],
        "queue": "entryq",
        "obst_txt_sha256": dc_rec["obst_txt_sha256"],
        "attempt_prefix": dc_rec["attempt_prefix"],
        "abaqus_mode_flag": "datacheck",
    }
    entry = f"    {dc_rec['trust_const']}: {json.dumps(obj, indent=12)},"
    anchor = '            "predecessor_contract_id": "EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_DC_EXACT_BINDING_V1",\n            "abaqus_mode_flag": "interactive"\n},\n}'
    repl = '            "predecessor_contract_id": "EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_DC_EXACT_BINDING_V1",\n            "abaqus_mode_flag": "interactive"\n},\n' + entry + "\n}"
    return replace_exact(s, anchor, repl, "trust_root G0_PROFILES R2 Stage-1 DC")


def patch_preflight(src: str, dc_rec: Dict[str, Any]) -> str:
    anchor = '    \'EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_SOLVE_EXACT_BINDING_V1\': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_nols_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "24EA10A43B8290F129643E57D524476EBD2AD31195B19259E7FDED51989DE11E", "pbs_sha": "0ED23AF034F29115FB8E6A084EA00018C89698B6D1FC00854D27A27CE12D0983", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-M1P0-C1-C00-EXP5R1-V6-NOLS-EQ-DC-0001", "dc_job": "PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_nols_entryq_dc", "dc_manifest_sha": "42FCA802E2826AB65BD5D3E5BB3156BB0FAC09363D096848E192BCD08A3C85D2", "dc_attempt_prefix": "pk_c1_c00_exp5r1_donor_v6_nols_eq_dc_", "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V6_NOLS"},\n}'
    obj = {
        "stage": 1,
        "job_kind": "DATACHECK",
        "job": dc_rec["job_id"],
        "run_dir": dc_rec["run_dir"],
        "uel_file": dc_rec["uel_filename"],
        "uel_sha": dc_rec["uel_sha256"],
        "manifest_sha": dc_rec["manifest_sha256"],
        "pbs_sha": dc_rec["pbs_sha256"],
        "queue": "entryq",
        "walltime_hours": dc_rec["walltime_hours"],
    }
    entry = f"    '{dc_rec['contract_id']}': {json.dumps(obj)},"
    repl = anchor[:-1] + entry + "\n}"
    return replace_exact(src, anchor, repl, "preflight R2 Stage-1 DC contract")


def patch_guarded_ssh(src: str, dc_rec: Dict[str, Any]) -> str:
    anchor = "    $isP0C1V6NolsEqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_nols_entryq_solve/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|PK_C1_C00_EXP5R1_DONOR_V6_NOLS\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ\\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
    v = dc_rec["ssh_guard_var"]
    inp_esc = dc_rec["deck_filename"].replace(".", "\\.")
    uel_esc = dc_rec["uel_filename"].replace(".", "\\.")
    pbs_esc = dc_rec["pbs"].replace(".", "\\.")
    man_esc = Path(dc_rec["manifest_rel"]).name.replace(".", "\\.")
    add_line = (
        f"    {v} = ($RemotePath -match '^{dc_rec['run_dir']}/(?:preflight_package49_authorization\\.py|{inp_esc}|{uel_esc}|job_notifications\\.sh|n2_execution_guard\\.py|{pbs_esc}|{man_esc}|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
    )
    s = replace_exact(src, anchor, anchor + "\n" + add_line, "Invoke-GuardedSsh R2 DC regex")
    cond_old = " -or $isP0C1V6NolsEqSolveUpload)"
    cond_new = f" -or $isP0C1V6NolsEqSolveUpload -or {v})"
    return replace_exact(s, cond_old, cond_new, "Invoke-GuardedSsh R2 DC boolean check")


def main() -> int:
    assert SRC_R1_FOR.is_file()
    assert sha256_upper(SRC_R1_FOR) == EXP_V5_R1_UEL_SHA
    r1_text = SRC_R1_FOR.read_text(encoding="utf-8").replace("\r\n", "\n")
    r2_for_text, r2_anchor_sha = build_exp_v5_r2_fortran(r1_text)

    dc_meta = build_stage_dir(CASE2_V4_SPEC, r2_for_text, r2_anchor_sha, is_dc=True)
    solve_meta = build_stage_dir(CASE2_V4_SPEC, r2_for_text, r2_anchor_sha, is_dc=False, predecessor_dc_meta=dc_meta)

    r2_for_path = Path(CASE2_V4_SPEC["dst_root"]) / "dc" / EXP_V5_R2_UEL
    compile_check_fortran(r2_for_path)

    for_diff = "".join(
        difflib.unified_diff(
            r1_text.splitlines(keepends=True),
            r2_for_text.splitlines(keepends=True),
            fromfile=f"a/{EXP_V5_R1_UEL}",
            tofile=f"b/{EXP_V5_R2_UEL}",
        )
    )

    CAND_DIR.mkdir(parents=True, exist_ok=True)
    patches_dir = CAND_DIR / "patches"
    patches_dir.mkdir(parents=True, exist_ok=True)
    write_lf(patches_dir / "f42_exp_v5_r1_to_r2.patch", for_diff)

    live_specs = [
        ("Submit-Mode1Batch.ps1", LIVE_SUBMIT, lambda s: patch_submit_mode1_batch(s, dc_meta["uel_sha256"])),
        ("exp_v5_g0_patch_trust_root.py", LIVE_TRUST, lambda s: patch_trust_root(s, dc_meta)),
        ("preflight_package49_authorization.py", LIVE_PREFLIGHT, lambda s: patch_preflight(s, dc_meta)),
        ("Invoke-GuardedSsh.ps1", LIVE_GUARDED_SSH, lambda s: patch_guarded_ssh(s, dc_meta)),
    ]

    cand_files = {}
    for name, live_p, xform in live_specs:
        before_txt = live_p.read_text(encoding="utf-8").replace("\r\n", "\n")
        after_txt = xform(before_txt)
        cand_p = CAND_DIR / name
        write_lf(cand_p, after_txt)
        patch_txt = "".join(
            difflib.unified_diff(
                before_txt.splitlines(keepends=True),
                after_txt.splitlines(keepends=True),
                fromfile=f"a/{live_p.relative_to(REPO_ROOT).as_posix()}",
                tofile=f"b/{live_p.relative_to(REPO_ROOT).as_posix()}",
            )
        )
        patch_p = patches_dir / f"{name}.patch"
        write_lf(patch_p, patch_txt)
        if name.endswith(".py"):
            py_compile.compile(str(cand_p), doraise=True)
        else:
            subprocess.run(
                [
                    "powershell", "-NoProfile", "-Command",
                    f"$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('{cand_p}',[ref]$t,[ref]$e);if($e.Count -ne 0){{exit 1}}"
                ],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                check=True,
            )
        cand_files[name] = {
            "live_relpath": live_p.relative_to(REPO_ROOT).as_posix(),
            "live_before_sha256": sha256_upper(live_p),
            "candidate_relpath": cand_p.relative_to(REPO_ROOT).as_posix(),
            "candidate_after_sha256": sha256_upper(cand_p),
            "patch_relpath": patch_p.relative_to(REPO_ROOT).as_posix(),
            "patch_sha256": sha256_upper(patch_p),
        }

    summary = {
        "schema": "METHOD_C_EXP_V5_R2_CASE2_V4_STAGE1_CANDIDATE_V1",
        "prior_review_handoff": "HND-C22R-ADAPTINC-ENTRYQ-20261217-013",
        "live_controller_modified": False,
        "new_pbs_submitted": 0,
        "queue": "entryq",
        "route_target": "shortq (12h max)",
        "uel_r2": {
            "filename": EXP_V5_R2_UEL,
            "sha256": dc_meta["uel_sha256"],
            "anchor_sha256": r2_anchor_sha,
            "base_uel": EXP_V5_R1_UEL,
            "base_uel_sha256": EXP_V5_R1_UEL_SHA,
            "frozen_uel_preserved_sha256": FROZEN_UEL_SHA,
            "diff_patch_relpath": (patches_dir / "f42_exp_v5_r1_to_r2.patch").relative_to(REPO_ROOT).as_posix(),
            "diff_patch_sha256": sha256_upper(patches_dir / "f42_exp_v5_r1_to_r2.patch"),
        },
        "candidate_files": cand_files,
        "stage1_dc_contracts_registered": [dc_meta],
        "dc_then_solve_chain_plan": [
            {
                "key": CASE2_V4_SPEC["key"],
                "stage1_dc": dc_meta,
                "offline_stage2_solve": solve_meta,
            }
        ],
        "offline_stage2_unregistered_until_dc_pass_and_stage2_review": [solve_meta["job_id"]],
    }
    sum_p = CAND_DIR / "CANDIDATE_SUMMARY.json"
    write_lf(sum_p, json.dumps(summary, indent=2) + "\n")
    print(f"EXP_V5_R2_UEL_SHA256={dc_meta['uel_sha256']}")
    print(f"EXP_V5_R2_ANCHOR_SHA256={r2_anchor_sha}")
    print(f"DC={dc_meta['job_id']} ({dc_meta['manifest_sha256'][:12]})")
    print(f"SOLVE={solve_meta['job_id']} ({solve_meta['manifest_sha256'][:12]})")
    print(f"CANDIDATE_SUMMARY_SHA256={sha256_upper(sum_p)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
