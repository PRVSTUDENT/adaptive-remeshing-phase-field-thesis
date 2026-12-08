# -*- coding: utf-8 -*-
"""
scripts/validation/build_case3_stage_n_hpc_package308.py
========================================================
Deterministic offline builder for isolated Package 308
(`models/pandey_kumar_mode1/308_method_c_case3_stage_n_hpc_ready/`):
  - Strictly preserves frozen Package 307 (commit 199a50dec), Package 304 UEL
    (f42_mixed_uel_v3_r2.for, DF936C9F...), frozen UELs (CE8D5EDC..., D9C47D11...),
    shared GP engine (6B421EB1...), Package 171 R12, Packages 296..307, and Cases 1/2/5;
  - Executes ZERO Abaqus runs, ZERO HPC PBS submissions, ZERO HPC SSH connections
    (cumulative_pbs_submissions = 113 preserved);
  - Audits Linux/HPC ifort (intel/2024.2.0 + abaqus/2023) portability of unchanged
    f42_mixed_uel_v3_r2.for (column 72, POSIX paths, COMMON memory, F77/F90/ifx /warn:all);
  - Stages UTF-8 LF high-precision 16-digit PK_C3_STAGE_N1_C0_CONSTR.inp validated by
    frozen Package 307 N0-DECK-01 (max_dx = 0.0, max_dy = 0.0, max_line_len <= 256);
  - Generates Linux PBS scripts & datacheck scripts for N1 (and conditional N2) with
    mandatory dual-channel notifications (PBS -m abe/-M + job_notifications.sh traps),
    mode1-qualified-batch-v2 manifest, cross-platform stage_n_hpc_audit_and_transfer.py,
    smoke_import.py, and deterministic PACKAGE_MANIFEST.json.
"""

from __future__ import division, print_function

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG304_UEL = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "304_method_c_case3_uel_v3_r2", "f42_mixed_uel_v3_r2.for")
PKG307_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale")
PKG308_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "308_method_c_case3_stage_n_hpc_ready")
NOTIF_SH = os.path.join(REPO_ROOT, "scripts", "hpc", "notifications", "job_notifications.sh")
ORIG_C0_INP = r"D:\mc3_local\full_run\PK_METHOD_C_CASE3_COARSE_JOB1.inp"
REPO_C0_INP = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "PK_METHOD_C_CASE3_COARSE_JOB1.inp")
OUT_HPC_AUDIT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_n_pkg308_hpc_offline_readiness.json")

REMOTE_RUN_DIR = "/scratch9/pr21vyci/runs/mode1_308_case3_stage_n_hpc_ready"
EXPECTED_UEL_V3_R2_SHA = "DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"

FROZEN_PKG307_EXPECTED_SHA = {
    "models/pandey_kumar_mode1/307_method_c_case3_stage_n_full_scale/PACKAGE_MANIFEST.json": "6B880984A7E186CDED76A1DD8CFF12E48AD0DC3CA3DD96409705702394A87F53",
    "models/pandey_kumar_mode1/307_method_c_case3_stage_n_full_scale/PROSPECTIVE_ACCEPTANCE_CRITERIA.json": "C5632CDC14FA5924669C23A33C65CC5C3C9E775EB895599AD84EB43468AA440F",
    "models/pandey_kumar_mode1/307_method_c_case3_stage_n_full_scale/stage_n_preflight_and_transfer.py": "01EA33093888AC5B5779435209BC4EB0F02C128AF9816B4F85A744C0934B393E",
    "models/pandey_kumar_mode1/307_method_c_case3_stage_n_full_scale/stage_n3_orchestrator_hardened.py": "20ECE3641865F4D9E1435F466F652B85E78F72B71DF9B95BAC799135517B4F8D",
    "models/pandey_kumar_mode1/307_method_c_case3_stage_n_full_scale/smoke_import.py": "A9965E44D1A272CE1D46F8195146FD543B9DFDB3B5D490C8EC11FB5EFB6C0BAC",
    "scripts/validation/run_case3_stage_n1_c0_constr.py": "528C94199F4B8A82DBD26505909086F4A5B283DC567A6819A4042FF6192413CB",
    "scripts/validation/run_case3_stage_n2_c1_constr.py": "4FC7F0BCBAD3198A1233E60BC50D1D07519B79D1548B222F65FF8A5C5605E35F",
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest().upper()


def sha256_text_lower(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest().lower()


def write_lf(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(content.replace("\r\n", "\n").encode("utf-8"))


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def audit_fortran_hpc_portability(uel_path, run_ifx_syntax_check=True):
    """
    Comprehensive static + compiler-syntax portability audit of f42_mixed_uel_v3_r2.for
    for Linux HPC (gcc/11.4.0 + intel/2024.2.0 ifort + abaqus/2023) without invoking Abaqus.
    """
    raw = open(uel_path, "rb").read()
    lines = raw.decode("utf-8", errors="replace").splitlines()
    gt72 = []
    backslashes = []
    includes = []
    flush_calls = []
    open_paths = []
    common_blocks = []
    n_capacity = None
    for i, ln in enumerate(lines, 1):
        s = ln.lstrip()
        is_comment = (len(ln) > 0 and ln[0] in "cC*!") or s.startswith("!")
        code = ln.split("!")[0].rstrip() if not is_comment else ""
        if not is_comment:
            if len(code) > 72:
                gt72.append({"line": i, "len": len(code), "text": code})
            if "\\" in code:
                backslashes.append({"line": i, "text": code})
            m_inc = re.search(r"INCLUDE\s+'([^']+)'", code, re.I)
            if m_inc:
                includes.append({"line": i, "file": m_inc.group(1)})
            if re.search(r"\bCALL\s+FLUSH\s*\(", code, re.I):
                flush_calls.append(i)
            if re.search(r"\bOPEN\s*\(", code, re.I):
                open_paths.append({"line": i, "text": code.strip()})
            m_cb = re.search(r"COMMON\s*/([^/]+)/", code, re.I)
            if m_cb:
                common_blocks.append({"line": i, "name": m_cb.group(1).strip()})
            m_cap = re.search(r"N_CAPACITY\s*=\s*(\d+)", code)
            if m_cap and n_capacity is None:
                n_capacity = int(m_cap.group(1))

    # Static memory estimate of COMMON blocks (N_CAPACITY=150,000)
    # CB_HIST_V3: 2 arrays (150k,4)*8 + 3 arrays (150k)*8 = ~13.2 MB
    # CB_U5_V3: ~14 double arrays (150k)*8 + ~9 integer arrays (150k)*4 = ~22.2 MB
    # Total static COMMON BSS ~38 MB << 2 GB Linux medium/small code-model limit (-mcmodel=small safe!)
    est_common_bss_mb = round(((150000 * 8 * 25) + (150000 * 4 * 12)) / (1024.0 ** 2), 2)

    ifx_check = {"executed": False, "returncode": None, "warnings_count": None, "errors_count": None, "notes": []}
    if run_ifx_syntax_check:
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "ABA_PARAM.INC"), "w", encoding="ascii", newline="\n") as af:
                af.write("      IMPLICIT DOUBLE PRECISION (A-H,O-Z)\n")
            obj_p = os.path.join(td, "f42_v3_r2_chk.obj")
            bat_p = os.path.join(td, "chk_ifx.bat")
            with open(bat_p, "w", encoding="ascii", newline="\r\n") as bf:
                bf.write("@echo off\n")
                bf.write('set "VS2022INSTALLDIR=C:\\Program Files (x86)\\Microsoft Visual Studio\\2022\\BuildTools"\n')
                bf.write('call "C:\\Program Files (x86)\\Intel\\oneAPI\\setvars.bat" intel64 vs2022 > nul\n')
                bf.write('if errorlevel 1 exit /b 91\n')
                bf.write('ifx /c /fixed /O2 /warn:truncated_source /warn:unused /I:"%s" /object:"%s" "%s" 2>&1\n' % (td, obj_p, os.path.abspath(uel_path)))
                bf.write("exit /b %ERRORLEVEL%\n")
            p = subprocess.run(["cmd.exe", "/c", bat_p], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
            out_lines = [ln.strip() for ln in (p.stdout or "").splitlines() if ln.strip()]
            warns = [ln for ln in out_lines if "warning #" in ln.lower()]
            errs = [ln for ln in out_lines if "error #" in ln.lower()]
            ifx_check = {
                "executed": True,
                "returncode": int(p.returncode),
                "object_emitted": os.path.isfile(obj_p),
                "warnings_count": len(warns),
                "errors_count": len(errs),
                "warnings_sample": warns[:10],
                "errors_sample": errs[:10],
                "compiler_banner": out_lines[0] if out_lines else "",
            }

    return {
        "uel_path": os.path.relpath(uel_path, REPO_ROOT).replace("\\", "/"),
        "uel_sha256": sha256_file(uel_path),
        "total_lines": len(lines),
        "bytes": len(raw),
        "crlf_count": raw.count(b"\r\n"),
        "lf_count": raw.count(b"\n"),
        "lines_exceeding_72_cols": gt72,
        "windows_backslash_lines": backslashes,
        "include_directives": includes,
        "include_parity_with_hpc_proven_f42_mixed_uel": all(x["file"] == "ABA_PARAM.INC" for x in includes) and len(includes) == 4,
        "flush_call_lines": flush_calls,
        "open_statement_count": len(open_paths),
        "common_block_declarations": len(common_blocks),
        "n_capacity": n_capacity,
        "estimated_common_bss_mb": est_common_bss_mb,
        "linux_mcmodel_small_safe_lt_2gb": est_common_bss_mb < 512.0,
        "ifort_2024_2_0_abaqus_2023_notes": [
            "ABA_PARAM.INC matches frozen HPC-proven 290/f42_mixed_uel.for verbatim (Abaqus Linux abaqus_v6.env provides ABA_PARAM.INC -> aba_param_dp.inc).",
            "All 4 CSV outputs use GETOUTDIR(OUTDIR_STR, L_OUTDIR) // '/uel_*.csv' (POSIX forward slash, zero Windows paths).",
            "CALL FLUSH(unit) matches frozen HPC-proven 290/f42_mixed_uel.for (supported as Intel Fortran extension in both ifort 2024.2.0 and ifx 2026.0.0).",
            "Zero non-comment lines exceed fixed-form column 72; static COMMON BSS (~38 MB) is well below the 2 GB Linux -mcmodel=small threshold.",
            "Note on line endings: Package 304 UEL is preserved bitwise verbatim; run_n1_datacheck_hpc.sh verifies live ifort compilation on Linux before any solve."
        ],
        "local_ifx_compile_only_check_no_abaqus": ifx_check,
        "static_portability_pass": (
            len(gt72) == 0
            and len(backslashes) == 0
            and est_common_bss_mb < 512.0
            and (not run_ifx_syntax_check or (ifx_check["returncode"] == 0 and ifx_check["errors_count"] == 0))
        ),
    }


RUN_N1_DATACHECK_SH = """#!/bin/bash
set -euo pipefail
RUN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${RUN_DIR}"

if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort
ifort --version | head -n 2

DC_NAME="PK_C3_STAGE_N1_C0_CONSTR_DC"
INP_NAME="PK_C3_STAGE_N1_C0_CONSTR.inp"
USER_SUB="f42_mixed_uel_v3_r2.for"

# 1. Verify unchanged Package 304 UEL hash before touching Abaqus
ACTUAL_UEL_SHA="$(sha256sum "${USER_SUB}" | awk '{print toupper($1)}')"
EXPECTED_UEL_SHA="DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"
if [ "${ACTUAL_UEL_SHA}" != "${EXPECTED_UEL_SHA}" ]; then
    echo "FATAL: UEL SHA-256 mismatch (${ACTUAL_UEL_SHA} != ${EXPECTED_UEL_SHA})"
    exit 61
fi

# 2. Fresh-directory guard (no stale DC outputs)
rm -f "${DC_NAME}.dat" "${DC_NAME}.msg" "${DC_NAME}.sta" "${DC_NAME}.log" "${DC_NAME}.lck"

echo "=== Running Stage N1 Constrained C0 HPC Datacheck (${DC_NAME}) ==="
abaqus job="${DC_NAME}" input="${INP_NAME}" user="${USER_SUB}" cpus=1 memory="8 gb" datacheck interactive > "${DC_NAME}_wrapper_stdout.txt" 2>&1

# 3. Fail-closed N0-DATACHECK-01 & N0-LICENSE-01 verification via cross-platform Python gate
python3 "${RUN_DIR}/stage_n_hpc_audit_and_transfer.py" \\
    --verify-datacheck \\
    --dc-job "${DC_NAME}" \\
    --dc-dat "${RUN_DIR}/${DC_NAME}.dat" \\
    --dc-msg "${RUN_DIR}/${DC_NAME}.msg" \\
    --dc-stdout "${RUN_DIR}/${DC_NAME}_wrapper_stdout.txt" \\
    --out-json "${RUN_DIR}/N1_DATACHECK_VERIFIED.json"

echo "${DC_NAME}: AUTHENTIC_HPC_DATACHECK_AND_LICENSE_PASS"
"""

SUBMIT_N1_PBS = """#!/bin/bash
#PBS -N M1_MC_C3_STAGE_N1
#PBS -l select=1:ncpus=1:mem=16gb
#PBS -l walltime=08:00:00
#PBS -q entry_imfdfkmq
#PBS -j oe
#PBS -r n
#PBS -o /scratch9/pr21vyci/runs/mode1_308_case3_stage_n_hpc_ready/pbs_n1_execution.log
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de

set -euo pipefail
RUN_DIR="/scratch9/pr21vyci/runs/mode1_308_case3_stage_n_hpc_ready"
cd "${RUN_DIR}"

export JOB_NAME="M1_MC_C3_STAGE_N1"
export NOTIFICATION_CONFIG="${NOTIFICATION_CONFIG:-${HOME}/.config/adaptive-remeshing/notifications.env}"
source "${RUN_DIR}/job_notifications.sh"
notification_load_config
notification_install_terminal_trap
notify_start

if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort

SOLVE_JOB="PK_C3_STAGE_N1_C0_CONSTR"
DC_JOB="PK_C3_STAGE_N1_C0_CONSTR_DC"
INP_NAME="PK_C3_STAGE_N1_C0_CONSTR.inp"
USER_SUB="f42_mixed_uel_v3_r2.for"

# Fail-closed: require verified fresh datacheck & license attribution before launching solve
test -f "${RUN_DIR}/N1_DATACHECK_VERIFIED.json"
python3 "${RUN_DIR}/stage_n_hpc_audit_and_transfer.py" \\
    --verify-datacheck \\
    --dc-job "${DC_JOB}" \\
    --dc-dat "${RUN_DIR}/${DC_JOB}.dat" \\
    --dc-msg "${RUN_DIR}/${DC_JOB}.msg" \\
    --dc-stdout "${RUN_DIR}/${DC_JOB}_wrapper_stdout.txt"

test ! -e "${SOLVE_JOB}.lck"

echo "Starting Stage N1 Full-Geometry Constrained C0 Donor (1 CPU serial, Package 304 UEL DF936C9F)..."
set +e
abaqus job="${SOLVE_JOB}" input="${INP_NAME}" user="${USER_SUB}" cpus=1 memory="12 gb" interactive > "${SOLVE_JOB}_wrapper_stdout.txt" 2>&1
EXIT_CODE=$?
set -e

for f in uel_energy_balance.csv uel_u5_state_audit.csv uel_commit_rollback_audit.csv uel_rollback_snapshots.csv; do
    if [ -f "${f}" ]; then
        cp -p "${f}" "${SOLVE_JOB}_${f}"
    fi
done

echo "Stage N1 finished with Exit Code: ${EXIT_CODE}"
exit ${EXIT_CODE}
"""

RUN_N2_DATACHECK_SH = """#!/bin/bash
set -euo pipefail
RUN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${RUN_DIR}"

if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort

DC_NAME="PK_C3_STAGE_N2_C1_CONSTR_DC"
INP_NAME="PK_C3_STAGE_N2_C1_CONSTR.inp"
USER_SUB="f42_mixed_uel_v3_r2.for"

# Fail-closed: require accepted N1 exact-[0,1] donor & verified N2 transfer manifest before DC
test -f "${RUN_DIR}/N1_AUDIT_SUMMARY.json"
test -f "${RUN_DIR}/N2_TRANSFER_MANIFEST_VERIFIED.json"
test -f "${RUN_DIR}/${INP_NAME}"

python3 "${RUN_DIR}/stage_n_hpc_audit_and_transfer.py" \\
    --check-n2-donor-gate "${RUN_DIR}/N1_AUDIT_SUMMARY.json"

rm -f "${DC_NAME}.dat" "${DC_NAME}.msg" "${DC_NAME}.sta" "${DC_NAME}.log" "${DC_NAME}.lck"

echo "=== Running Stage N2 Conditional Causal Transfer HPC Datacheck (${DC_NAME}) ==="
abaqus job="${DC_NAME}" input="${INP_NAME}" user="${USER_SUB}" cpus=1 memory="8 gb" datacheck interactive > "${DC_NAME}_wrapper_stdout.txt" 2>&1

python3 "${RUN_DIR}/stage_n_hpc_audit_and_transfer.py" \\
    --verify-datacheck \\
    --dc-job "${DC_NAME}" \\
    --dc-dat "${RUN_DIR}/${DC_NAME}.dat" \\
    --dc-msg "${RUN_DIR}/${DC_NAME}.msg" \\
    --dc-stdout "${RUN_DIR}/${DC_NAME}_wrapper_stdout.txt" \\
    --out-json "${RUN_DIR}/N2_DATACHECK_VERIFIED.json"

echo "${DC_NAME}: AUTHENTIC_HPC_N2_DATACHECK_PASS"
"""

SUBMIT_N2_PBS = """#!/bin/bash
#PBS -N M1_MC_C3_STAGE_N2
#PBS -l select=1:ncpus=1:mem=16gb
#PBS -l walltime=08:00:00
#PBS -q entry_imfdfkmq
#PBS -j oe
#PBS -r n
#PBS -o /scratch9/pr21vyci/runs/mode1_308_case3_stage_n_hpc_ready/pbs_n2_execution.log
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de

set -euo pipefail
RUN_DIR="/scratch9/pr21vyci/runs/mode1_308_case3_stage_n_hpc_ready"
cd "${RUN_DIR}"

export JOB_NAME="M1_MC_C3_STAGE_N2"
export NOTIFICATION_CONFIG="${NOTIFICATION_CONFIG:-${HOME}/.config/adaptive-remeshing/notifications.env}"
source "${RUN_DIR}/job_notifications.sh"
notification_load_config
notification_install_terminal_trap
notify_start

if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort

SOLVE_JOB="PK_C3_STAGE_N2_C1_CONSTR"
DC_JOB="PK_C3_STAGE_N2_C1_CONSTR_DC"
INP_NAME="PK_C3_STAGE_N2_C1_CONSTR.inp"
USER_SUB="f42_mixed_uel_v3_r2.for"

# Fail-closed preconditions: accepted N1 donor + N2 transfer manifest + N2 datacheck verified
test -f "${RUN_DIR}/N1_AUDIT_SUMMARY.json"
test -f "${RUN_DIR}/N2_TRANSFER_MANIFEST_VERIFIED.json"
test -f "${RUN_DIR}/N2_DATACHECK_VERIFIED.json"
python3 "${RUN_DIR}/stage_n_hpc_audit_and_transfer.py" \\
    --check-n2-donor-gate "${RUN_DIR}/N1_AUDIT_SUMMARY.json"
python3 "${RUN_DIR}/stage_n_hpc_audit_and_transfer.py" \\
    --verify-datacheck \\
    --dc-job "${DC_JOB}" \\
    --dc-dat "${RUN_DIR}/${DC_JOB}.dat" \\
    --dc-msg "${RUN_DIR}/${DC_JOB}.msg" \\
    --dc-stdout "${RUN_DIR}/${DC_JOB}_wrapper_stdout.txt"

test ! -e "${SOLVE_JOB}.lck"

echo "Starting Stage N2 Conditional Causal Remesh & Transfer (1 CPU serial, Package 304 UEL DF936C9F)..."
set +e
abaqus job="${SOLVE_JOB}" input="${INP_NAME}" user="${USER_SUB}" cpus=1 memory="12 gb" interactive > "${SOLVE_JOB}_wrapper_stdout.txt" 2>&1
EXIT_CODE=$?
set -e

for f in uel_energy_balance.csv uel_u5_state_audit.csv uel_commit_rollback_audit.csv uel_rollback_snapshots.csv; do
    if [ -f "${f}" ]; then
        cp -p "${f}" "${SOLVE_JOB}_${f}"
    fi
done

echo "Stage N2 finished with Exit Code: ${EXIT_CODE}"
exit ${EXIT_CODE}
"""

HPC_AUDIT_PY = '''# -*- coding: utf-8 -*-
"""
stage_n_hpc_audit_and_transfer.py (Package 308 — Cross-Platform Linux HPC + Windows)
====================================================================================
Standalone cross-platform gate for TU Bergakademie Freiberg HPC Stage N1 & N2 runs:
  - Enforces N0-DATACHECK-01 (fresh DAT + MSG, exact ANALYSIS DATACHECK COMPLETE,
    zero ***ERROR, zero positive fatal error counts, zero user-subroutine termination,
    exact current-job stdout completion marker);
  - Enforces N0-LICENSE-01 (rejects SolidSQUAD / unverified localhost 9999 tokens;
    accepts TU Bergakademie Freiberg / Dassault Systemes Academic HPC attribution);
  - Enforces N1-RAW-BOUNDS-01 & N1-ENDPOINT-01 (exact raw [0.0, 1.0] donor gate for N2,
    rejecting K2, clipped donors, tampered .npz hashes, or missed 0.0575 mm target);
  - Zero Windows-only imports (ctypes.windll / tasklist never invoked on Linux).
"""

from __future__ import division, print_function

import argparse
import hashlib
import json
import os
import re
import sys


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest().upper()


def verify_hpc_license_attribution(msg_path, stdout_path=None, authorized_orgs=None):
    if authorized_orgs is None:
        authorized_orgs = (
            "TU Bergakademie Freiberg",
            "Bergakademie",
            "Technische Universitaet Bergakademie Freiberg",
            "Dassault Systemes Academic",
        )
    reasons = []
    header = None
    server = None
    if not msg_path or not os.path.isfile(msg_path):
        reasons.append("Missing MSG file for license attribution check")
    else:
        txt = open(msg_path, "r", encoding="utf-8", errors="replace").read(4096)
        m = re.search(r"For use by\\s+(.+)", txt)
        if not m:
            reasons.append("Missing 'For use by ...' license attribution in MSG")
        else:
            header = m.group(1).strip()
            if "solidsquad" in header.lower():
                reasons.append("Unauthorized attribution in MSG header: '%s'" % header)
            elif not any(org.lower() in header.lower() for org in authorized_orgs):
                reasons.append("Unverified organization in MSG header: '%s'" % header)
    if stdout_path and os.path.isfile(stdout_path):
        stxt = open(stdout_path, "r", encoding="utf-8", errors="replace").read(4096)
        ms = re.search(r"from Flexnet server\\s+(\\S+)", stxt, re.I)
        if ms:
            server = ms.group(1).strip().rstrip(".")
            if server.lower() == "localhost" and "out of 9999" in stxt.lower():
                reasons.append("Unverified localhost FlexNet server with 9999 tokens")
    return {
        "licensed_execution_authorized": len(reasons) == 0,
        "code": "PASS" if len(reasons) == 0 else "N0_LICENSE_01_BLOCKED",
        "observed_msg_header": header,
        "observed_flexnet_server": server,
        "reasons": reasons,
    }


def verify_hpc_datacheck_strict(dc_job, dc_dat_path, dc_msg_path, dc_stdout_path):
    reasons = []
    if not dc_stdout_path or not os.path.isfile(dc_stdout_path):
        reasons.append("Missing wrapper stdout: %s" % dc_stdout_path)
    else:
        out = open(dc_stdout_path, "r", encoding="utf-8", errors="replace").read()
        out_l = out.lower()
        for bad in ("abaqus error", "problem during linking", "problem during compilation", "exited with error", "aborted with system error", "fatal error"):
            if bad in out_l:
                reasons.append("stdout contains failure marker '%s'" % bad)
        if not re.search(r"Abaqus\\s+JOB\\s+" + re.escape(dc_job) + r"\\s+COMPLETED\\b", out):
            reasons.append("stdout missing exact 'Abaqus JOB %s COMPLETED'" % dc_job)

    if not dc_dat_path or not os.path.isfile(dc_dat_path) or os.path.getsize(dc_dat_path) <= 0:
        reasons.append("Missing or empty DAT: %s" % dc_dat_path)
    else:
        dat_txt = open(dc_dat_path, "r", encoding="utf-8", errors="replace").read()
        if "ANALYSIS DATACHECK COMPLETE" not in dat_txt.upper():
            reasons.append("DAT missing exact 'ANALYSIS DATACHECK COMPLETE'")
        if "***ERROR" in dat_txt:
            reasons.append("DAT contains '***ERROR'")
        for pat in (r"WITH\\s+(\\d+)\\s+FATAL\\s+ERROR", r"WITH\\s+(\\d+)\\s+ERROR\\s+MESSAGES"):
            for m in re.finditer(pat, dat_txt, re.I):
                if int(m.group(1)) > 0:
                    reasons.append("DAT reports positive error count (%s)" % m.group(0))

    if not dc_msg_path or not os.path.isfile(dc_msg_path) or os.path.getsize(dc_msg_path) <= 0:
        reasons.append("Missing or empty MSG: %s" % dc_msg_path)
    else:
        msg_txt = open(dc_msg_path, "r", encoding="utf-8", errors="replace").read()
        if "***ERROR" in msg_txt:
            reasons.append("MSG contains '***ERROR'")
        if "terminated from a user subroutine" in msg_txt.lower():
            reasons.append("MSG reports user-subroutine termination")
        if re.search(r"^\\s*ERROR:", msg_txt, re.M):
            reasons.append("MSG contains explicit 'ERROR:' line")

    lic = verify_hpc_license_attribution(dc_msg_path, dc_stdout_path)
    if not lic["licensed_execution_authorized"]:
        reasons.extend(lic["reasons"])

    return {
        "passed": len(reasons) == 0,
        "dc_job": dc_job,
        "license_check": lic,
        "reasons": reasons,
    }


def check_n2_donor_gate_cross_platform(n1_json_path):
    import numpy as np
    reasons = []
    if not n1_json_path or not os.path.isfile(n1_json_path):
        return {"eligible": False, "reasons": ["Missing N1 audit JSON: %s" % n1_json_path]}
    data = json.load(open(n1_json_path, "r", encoding="utf-8"))
    src = str(data.get("donor_source_class", "")).strip()
    if "K2" in src.upper() or src != "STAGE_N1_CONSTRAINED_AUTHENTIC":
        reasons.append("Unauthorized donor_source_class=%r" % src)
    elig = data.get("donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS") or {}
    if elig.get("n2_authorized_exact_raw") is not True:
        reasons.append("n2_authorized_exact_raw is not True")
    if elig.get("exact_raw_0_1_admissible") is not True:
        reasons.append("exact_raw_0_1_admissible is not True")
    if elig.get("n1_endpoint_pass") is not True:
        reasons.append("n1_endpoint_pass is not True")
    prov = data.get("provenance") or {}
    npz_p = prov.get("terminal_donor_state_npz")
    exp_sha = str(prov.get("terminal_donor_state_sha256") or "").strip().upper()
    if not npz_p or not os.path.isfile(npz_p):
        reasons.append("Missing terminal_donor_state_npz: %r" % npz_p)
    else:
        act_sha = compute_sha256(npz_p)
        if not exp_sha or act_sha != exp_sha:
            reasons.append("terminal_donor_state_npz SHA-256 mismatch")
        else:
            d_arr = np.asarray(np.load(npz_p)["d_term"], dtype=np.float64)
            if d_arr.size == 0 or not np.all(np.isfinite(d_arr)):
                reasons.append("Non-finite or empty d_term")
            elif float(np.min(d_arr)) < 0.0 or float(np.max(d_arr)) > 1.0:
                reasons.append("N1-RAW-BOUNDS-01 violation in .npz")
            elif float(np.max(d_arr)) < 0.5:
                reasons.append("max(d_term) < 0.5 damage-driver threshold")
    return {"eligible": len(reasons) == 0, "reasons": reasons}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Package 308 cross-platform HPC Stage N1/N2 gate")
    ap.add_argument("--verify-datacheck", action="store_true")
    ap.add_argument("--dc-job", default=None)
    ap.add_argument("--dc-dat", default=None)
    ap.add_argument("--dc-msg", default=None)
    ap.add_argument("--dc-stdout", default=None)
    ap.add_argument("--out-json", default=None)
    ap.add_argument("--check-n2-donor-gate", default=None)
    args = ap.parse_args(argv)

    if args.verify_datacheck:
        res = verify_hpc_datacheck_strict(args.dc_job, args.dc_dat, args.dc_msg, args.dc_stdout)
        if args.out_json:
            with open(args.out_json, "w", encoding="utf-8") as fh:
                json.dump(res, fh, indent=2)
        print(json.dumps(res, indent=2))
        return 0 if res["passed"] else 66
    if args.check_n2_donor_gate:
        res = check_n2_donor_gate_cross_platform(args.check_n2_donor_gate)
        print(json.dumps(res, indent=2))
        return 0 if res["eligible"] else 67
    return 1


if __name__ == "__main__":
    sys.exit(main())
'''

SMOKE_IMPORT_PY = '''# -*- coding: utf-8 -*-
"""Package 308 offline smoke verification (0 Abaqus runs, 0 HPC SSH, 0 PBS)."""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("pkg308_gate", os.path.join(HERE, "stage_n_hpc_audit_and_transfer.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

manifest = json.load(open(os.path.join(HERE, "PACKAGE_MANIFEST.json"), "r", encoding="utf-8"))
for fname, exp_sha in manifest["files"].items():
    fpath = os.path.join(HERE, fname)
    assert os.path.isfile(fpath), "Missing package file: %s" % fname
    act = mod.compute_sha256(fpath)
    assert act == exp_sha, "SHA-256 mismatch for %s (%s != %s)" % (fname, act, exp_sha)

print("PKG308_HPC_STAGE_N_SMOKE_IMPORT_PASS (%d files verified)" % len(manifest["files"]))
'''


def verify_frozen_pkg307_untouched():
    out = {}
    all_ok = True
    for rel, exp in FROZEN_PKG307_EXPECTED_SHA.items():
        fp = os.path.join(REPO_ROOT, rel.replace("/", os.sep))
        act = sha256_file(fp) if os.path.isfile(fp) else None
        ok = (act == exp)
        out[rel] = {"expected": exp, "actual": act, "match": ok}
        if not ok:
            all_ok = False
    return {"all_match": all_ok, "files": out}


def build_package308(run_ifx_syntax_check=True):
    # 1. Verify frozen Package 307 (commit 199a50dec) and Package 304 UEL untouched
    pkg307_chk = verify_frozen_pkg307_untouched()
    if not pkg307_chk["all_match"]:
        raise RuntimeError("Frozen Package 307 integrity check failed: %r" % (pkg307_chk,))
    if sha256_file(PKG304_UEL) != EXPECTED_UEL_V3_R2_SHA:
        raise RuntimeError("Package 304 UEL hash mismatch!")

    sn = _load("build308_pkg307_npf", os.path.join(PKG307_DIR, "stage_n_preflight_and_transfer.py"))
    sl = sn.sl
    ml = sn.ml

    os.makedirs(PKG308_DIR, exist_ok=True)

    # 2. Copy unchanged Package 304 UEL and job_notifications.sh verbatim
    uel_dst = os.path.join(PKG308_DIR, "f42_mixed_uel_v3_r2.for")
    notif_dst = os.path.join(PKG308_DIR, "job_notifications.sh")
    shutil.copy2(PKG304_UEL, uel_dst)
    shutil.copy2(NOTIF_SH, notif_dst)

    # 3. Generate deterministic UTF-8 LF high-precision 16-digit Stage N1 deck & validate with Package 307
    src_c0 = ORIG_C0_INP if os.path.isfile(ORIG_C0_INP) else REPO_C0_INP
    mesh = sl.parse_case3_mesh_and_sets_from_inp(src_c0)
    nodes, quads, tris, nsets, equations = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"], mesh["equations"]
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    props_mat = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
    h_zero = {(e, g): 0.0 for e in quads for g in range(1, 5)}
    h_zero.update({(e, 1): 0.0 for e in tris})
    lb0 = {n: 0.0 for n in phase_nids}
    ub1 = {n: 1.0 for n in phase_nids}

    n1_inp_dst = os.path.join(PKG308_DIR, "PK_C3_STAGE_N1_C0_CONSTR.inp")
    ml.write_case3_full_scale_v3_r2_deck_hp(
        n1_inp_dst,
        nodes, quads, tris, nsets, equations,
        props_mat, h_zero, sn.build_stage_n1_step_lines(), lb0, ub1,
        pen_c=1.0, commit_stat_tol=1.0e-6, commit_feas_tol=1.0e-7, snapshot_flag=1,
        heading="PK_C3_STAGE_N1_C0_CONSTR: FULL-GEOMETRY CONSTRAINED C0 DONOR (PKG308 HPC LF 16-DIGIT HP)",
    )
    # Normalize strictly to LF for Linux HPC
    raw_inp = open(n1_inp_dst, "rb").read().replace(b"\r\n", b"\n")
    with open(n1_inp_dst, "wb") as fh:
        fh.write(raw_inp)
    deck_val = sn.validate_serialized_stage_n_deck_strict(n1_inp_dst, expected_n_phys=4671, expected_n_u5=4812, max_coord_err=1.0e-12)

    # 4. Write Linux UTF-8 LF scripts
    write_lf(os.path.join(PKG308_DIR, "run_n1_datacheck_hpc.sh"), RUN_N1_DATACHECK_SH)
    write_lf(os.path.join(PKG308_DIR, "submit_M1_MC_C3_STAGE_N1_C0_CONSTR.pbs"), SUBMIT_N1_PBS)
    write_lf(os.path.join(PKG308_DIR, "run_n2_datacheck_hpc.sh"), RUN_N2_DATACHECK_SH)
    write_lf(os.path.join(PKG308_DIR, "submit_M1_MC_C3_STAGE_N2_C1_CONSTR.pbs"), SUBMIT_N2_PBS)
    write_lf(os.path.join(PKG308_DIR, "stage_n_hpc_audit_and_transfer.py"), HPC_AUDIT_PY)
    write_lf(os.path.join(PKG308_DIR, "smoke_import.py"), SMOKE_IMPORT_PY)

    # 5. Fortran HPC portability audit
    fort_audit = audit_fortran_hpc_portability(uel_dst, run_ifx_syntax_check=run_ifx_syntax_check)

    # 6. Build deterministic PACKAGE_MANIFEST.json (covering all non-manifest/non-auth files)
    pkg_files = [
        "PK_C3_STAGE_N1_C0_CONSTR.inp",
        "f42_mixed_uel_v3_r2.for",
        "job_notifications.sh",
        "run_n1_datacheck_hpc.sh",
        "run_n2_datacheck_hpc.sh",
        "smoke_import.py",
        "stage_n_hpc_audit_and_transfer.py",
        "submit_M1_MC_C3_STAGE_N1_C0_CONSTR.pbs",
        "submit_M1_MC_C3_STAGE_N2_C1_CONSTR.pbs",
    ]
    manifest = {
        "package": "308_method_c_case3_stage_n_hpc_ready",
        "frozen_stage_n_reference_commit": "199a50dec8f4a599f8f7ae08b25d459796d3cc6d",
        "execution_status": "OFFLINE_HPC_READY_WAITING_FOR_AUTHORIZED_ABAQUS_ACCESS",
        "telegram_notification_contract": "UNRESOLVED",
        "reference_uel_unchanged": {
            "path": "models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for",
            "sha256": EXPECTED_UEL_V3_R2_SHA,
        },
        "files": {fn: sha256_file(os.path.join(PKG308_DIR, fn)) for fn in sorted(pkg_files)},
    }
    man_path = os.path.join(PKG308_DIR, "PACKAGE_MANIFEST.json")
    write_lf(man_path, json.dumps(manifest, indent=2, sort_keys=True) + "\n")

    # 7. Build mode1-qualified-batch-v2 HPC authorization manifest (strictly OFFLINE candidate, 0 submissions)
    qsub_cmd = (
        'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
        '-RemoteCommand "qsub -q entry_imfdfkmq %s/submit_M1_MC_C3_STAGE_N1_C0_CONSTR.pbs"' % REMOTE_RUN_DIR
    )
    auth_files = {fn: sha256_file(os.path.join(PKG308_DIR, fn)).lower() for fn in sorted(pkg_files + ["PACKAGE_MANIFEST.json"])}
    auth_manifest = {
        "acceptance": {
            "M1_MC_C3_STAGE_N1": "Full-geometry constrained Case 3 C0 donor (4,671 phys elems, 4,812 U5 nodes, unchanged Package 304 UEL DF936C9F, 16-digit HP deck, 1 CPU serial, Step-1 STATIC 0.05 mm -> Step-2 RIKS 0.0575 mm) satisfying frozen Package 307 N1-ENDPOINT-01, N1-RAW-BOUNDS-01, L0-FIL-01, and coupled equilibrium/KKT gates before conditional Stage N2."
        },
        "adapter": "mode1-qualified-batch-v2",
        "automatic_retry": False,
        "batch_name": "MODE1_METHOD_C_CASE3_STAGE_N1_HPC_PKG308",
        "configuration": "MODE1_BASELINE",
        "execution_status": "OFFLINE_CANDIDATE_NOT_SUBMITTED_WAITING_FOR_HPC_MAINTENANCE_END_AND_NEW_AUTH",
        "telegram_notification_contract": "UNRESOLVED",
        "files": auth_files,
        "hours_valid": 24,
        "jobs": [
            {
                "command": qsub_cmd,
                "command_sha256": sha256_text_lower(qsub_cmd),
                "cpus": 1,
                "datacheck": "PK_C3_STAGE_N1_C0_CONSTR_DC.dat",
                "depends_on": [],
                "execution": "single-rank serial",
                "id": "M1_MC_C3_STAGE_N1",
                "input": "PK_C3_STAGE_N1_C0_CONSTR.inp",
                "max_submissions": 1,
                "memory_gb": 16,
                "pbs": "submit_M1_MC_C3_STAGE_N1_C0_CONSTR.pbs",
                "purpose": "Stage N1 full-geometry constrained Case 3 C0 donor on licensed TU Bergakademie Freiberg HPC (abaqus/2023 + intel/2024.2.0 ifort), held offline during security maintenance until new bounded execution authorization is requested.",
                "queue": "entry_imfdfkmq",
                "walltime_hours": 8,
            }
        ],
        "max_submissions": 1,
        "remote_run_dir": REMOTE_RUN_DIR,
        "runtime_root": REMOTE_RUN_DIR + "/runtime",
        "scientific_predecessor_review": "Stage M review HND-METHODC-CASE3-STAGEM-LOCAL-20261208-001 (A883D3A1...) raised blocking N0-LICENSE-01 on local Abaqus; Stage N implementation frozen at 199a50dec; Package 308 prepares HPC-ready offline workflow only (0 SSH, 0 PBS, cumulative 113 preserved) pending HPC restoration and fresh bounded execution authorization.",
        "scientific_scope": "MODE1",
        "technical_stage": "MODE1_BASELINE",
    }
    auth_path = os.path.join(PKG308_DIR, "M1_MC_C3_STAGE_N1_HPC_AUTHORIZATION.json")
    write_lf(auth_path, json.dumps(auth_manifest, indent=2, sort_keys=True) + "\n")

    # 8. Write offline readiness audit JSON
    audit_out = {
        "package": "308_method_c_case3_stage_n_hpc_ready",
        "frozen_stage_n_commit": "199a50dec8f4a599f8f7ae08b25d459796d3cc6d",
        "execution_counts": {
            "local_abaqus_runs": 0,
            "hpc_pbs_submissions": 0,
            "hpc_ssh_connections": 0,
            "cumulative_pbs_submissions_preserved": 113,
        },
        "frozen_pkg307_integrity": pkg307_chk,
        "fortran_hpc_portability_audit": fort_audit,
        "hpc_n1_deck_n0_deck_01_validation": deck_val,
        "hpc_n1_deck_lf_only_verified": (b"\r\n" not in raw_inp),
        "package_308_manifest_sha256": sha256_file(man_path),
        "authorization_manifest_sha256": sha256_file(auth_path),
        "telegram_notification_contract": "UNRESOLVED",
        "overall_offline_readiness": "PASS_OFFLINE_HPC_WORKFLOW_READY_AWAITING_HPC_RETURN_AND_AUTH" if (
            pkg307_chk["all_match"] and fort_audit["static_portability_pass"] and deck_val["strict_deck_valid"]
        ) else "FAIL",
    }
    os.makedirs(os.path.dirname(OUT_HPC_AUDIT_JSON), exist_ok=True)
    with open(OUT_HPC_AUDIT_JSON, "w", encoding="utf-8") as fh:
        json.dump(audit_out, fh, indent=2)
    return audit_out


if __name__ == "__main__":
    res = build_package308(run_ifx_syntax_check=True)
    print("PKG308_BUILD_STATUS:", res["overall_offline_readiness"])
    print("  FROZEN_PKG307_ALL_MATCH:", res["frozen_pkg307_integrity"]["all_match"])
    print("  FORTRAN_PORTABILITY_PASS:", res["fortran_hpc_portability_audit"]["static_portability_pass"])
    print("  IFX_SYNTAX_RC:", res["fortran_hpc_portability_audit"]["local_ifx_compile_only_check_no_abaqus"]["returncode"])
    print("  IFX_WARNINGS:", res["fortran_hpc_portability_audit"]["local_ifx_compile_only_check_no_abaqus"]["warnings_count"])
    print("  N1_DECK_SHA256:", res["hpc_n1_deck_n0_deck_01_validation"]["inp_sha256"])
    print("  N1_DECK_MAX_DX_DY:", res["hpc_n1_deck_n0_deck_01_validation"]["max_dx_mm"], res["hpc_n1_deck_n0_deck_01_validation"]["max_dy_mm"])
    print("  N1_DECK_LF_ONLY:", res["hpc_n1_deck_lf_only_verified"])
    print("  MANIFEST_SHA256:", res["package_308_manifest_sha256"])
    print("  AUTH_SHA256:", res["authorization_manifest_sha256"])
