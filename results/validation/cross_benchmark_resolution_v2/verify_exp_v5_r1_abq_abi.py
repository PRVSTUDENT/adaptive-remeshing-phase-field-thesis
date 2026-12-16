#!/usr/bin/env python3
"""Verify EXP_V5_R1 (40D3803C...) on cluster under exact Abaqus 2023 ifort flags + libifcoremt.so.5.

Applies the exact minimal patch to the already-staged EXP_V5 (457CBAA0...) inside a
temporary /tmp directory on the login node, asserts bit-exact SHA-256 equality with
local EXP_V5_R1 (40D3803C...), runs ifort -check bounds + exact Abaqus 2023 compile
flags, and executes UEXTERNALDB(0) + ICOPY_TEXT + IREAD_SNAPSHOT EOF check under
LD_PRELOAD=/cluster/application/abaqus/2023/linux_a64/code/bin/libifcoremt.so.5.
"""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
DC_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_hanging_patch_q1/dc"
GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
EXPECTED_R1_SHA = "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120"
EXPECTED_R1_ANCHOR = "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F"


def main() -> int:
    contracts = {}
    for fn in [
        "cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256",
        "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256",
        "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256",
    ]:
        contracts[fn] = (DC_DIR / fn).read_text(encoding="ascii")

    remote_script = f'''
import hashlib, json, os, shutil, subprocess, tempfile

contracts = {json.dumps(contracts)}
src_v5 = "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/f42_mixed_uel_committed_obstacle_exp_v5.for"
t = tempfile.mkdtemp(prefix="g0r1_abi_")
try:
    raw = open(src_v5, "rb").read()
    assert hashlib.sha256(raw).hexdigest().upper() == "457CBAA00A8D8FC8465A9A8ADA605F69DF410280DA2F9369FC7AB52B565A3E6D"
    nl = "\\r\\n" if b"\\r\\n" in raw else "\\n"
    txt = raw.decode("latin-1")

    old_copy = (
        "   10 CONTINUE" + nl +
        "      READ(97,'(A)',IOSTAT=IOS) LINE" + nl +
        "      IF (IOS .EQ. 0) THEN" + nl +
        "        WRITE(98,'(A)') TRIM(LINE)" + nl +
        "        GO TO 10" + nl +
        "      ENDIF" + nl +
        "      CLOSE(97)" + nl +
        "      CLOSE(98)" + nl +
        "      OPEN(UNIT=97, FILE=TRIM(SRC), STATUS='OLD', ACTION='READ'," + nl +
        "     1     IOSTAT=IV)" + nl +
        "      IF (IV .EQ. 0) CLOSE(97, STATUS='DELETE')" + nl +
        "      RETURN" + nl +
        "      END"
    )
    new_copy = (
        "   10 CONTINUE" + nl +
        "      READ(97,'(A)',END=20,ERR=25,IOSTAT=IOS) LINE" + nl +
        "      IF (IOS .EQ. 0) THEN" + nl +
        "        WRITE(98,'(A)') TRIM(LINE)" + nl +
        "        GO TO 10" + nl +
        "      ENDIF" + nl +
        "   20 CONTINUE" + nl +
        "      CLOSE(97)" + nl +
        "      CLOSE(98)" + nl +
        "      OPEN(UNIT=97, FILE=TRIM(SRC), STATUS='OLD', ACTION='READ'," + nl +
        "     1     IOSTAT=IV)" + nl +
        "      IF (IV .EQ. 0) CLOSE(97, STATUS='DELETE')" + nl +
        "      RETURN" + nl +
        "   25 CONTINUE" + nl +
        "      IERR = 3" + nl +
        "      CLOSE(97)" + nl +
        "      CLOSE(98)" + nl +
        "      RETURN" + nl +
        "      END"
    )
    assert txt.count(old_copy) == 1
    txt = txt.replace(old_copy, new_copy, 1)

    old_snap = (
        "C     No trailing data is permitted after the trailer record." + nl +
        "      READ(93, IOSTAT=IOS) MAGIC" + nl +
        "      IF (IOS .EQ. 0) THEN" + nl +
        "        IERR = 27" + nl +
        "        GO TO 900" + nl +
        "      ENDIF"
    )
    new_snap = (
        "C     No trailing data is permitted after the trailer record." + nl +
        "      READ(93, END=3217, ERR=3216, IOSTAT=IOS) MAGIC" + nl +
        " 3216 CONTINUE" + nl +
        "      IERR = 27" + nl +
        "      GO TO 900" + nl +
        " 3217 CONTINUE"
    )
    assert txt.count(old_snap) == 1
    txt = txt.replace(old_snap, new_snap, 1)

    old_open = (
        "      OPEN(UNIT=92, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ'," + nl +
        "     1     IOSTAT=IOS)" + nl +
        "      IF (IOS .NE. 0) THEN" + nl +
        "        RL_FAIL = 101" + nl +
        "        RL_ARMED = 1" + nl +
        "        WRITE(7,*) 'A6-OBSTACLE: artifact missing, IOSTAT=', IOS" + nl +
        "        WRITE(7,*) 'A6-OBSTACLE: resolved path=', TRIM(FNAME)" + nl +
        "        RETURN" + nl +
        "      ENDIF" + nl +
        "C     ---- full-file digest of the artifact ----------------------------" + nl +
        "      CALL ISHA256_FILE(TRIM(FNAME), ART, IERR)" + nl +
        "      IF (IERR .NE. 0) THEN" + nl +
        "        RL_FAIL = 102" + nl +
        "        RL_ARMED = 1" + nl +
        "        WRITE(7,*) 'A6-OBSTACLE: artifact could not be hashed, IERR='," + nl +
        "     1    IERR" + nl +
        "        GO TO 970" + nl +
        "      ENDIF" + nl +
        "      CALL IUPPER(ART)" + nl +
        "      CALL IREAD_HEXFILE(TRIM(SNAME), HEX, IERR)" + nl +
        "      IF (IERR .NE. 0) THEN" + nl +
        "        RL_FAIL = 102" + nl +
        "        RL_ARMED = 1" + nl +
        "        WRITE(7,*) 'A6-OBSTACLE: digest file unusable, IERR=', IERR" + nl +
        "        WRITE(7,*) 'A6-OBSTACLE: resolved digest path=', TRIM(SNAME)" + nl +
        "        GO TO 970" + nl +
        "      ENDIF" + nl +
        "      IF (HEX .NE. ART) THEN" + nl +
        "        RL_FAIL = 102" + nl +
        "        RL_ARMED = 1" + nl +
        "        WRITE(7,*) 'A6-OBSTACLE: artifact digest mismatch, declared='," + nl +
        "     1    TRIM(HEX), ' actual=', TRIM(ART)" + nl +
        "        GO TO 970" + nl +
        "      ENDIF"
    )
    new_open = (
        "C     ---- full-file digest of the artifact BEFORE opening unit 92 -----" + nl +
        "      CALL ISHA256_FILE(TRIM(FNAME), ART, IERR)" + nl +
        "      IF (IERR .NE. 0) THEN" + nl +
        "        RL_FAIL = 102" + nl +
        "        RL_ARMED = 1" + nl +
        "        WRITE(7,*) 'A6-OBSTACLE: artifact could not be hashed, IERR='," + nl +
        "     1    IERR" + nl +
        "        RETURN" + nl +
        "      ENDIF" + nl +
        "      CALL IUPPER(ART)" + nl +
        "      CALL IREAD_HEXFILE(TRIM(SNAME), HEX, IERR)" + nl +
        "      IF (IERR .NE. 0) THEN" + nl +
        "        RL_FAIL = 102" + nl +
        "        RL_ARMED = 1" + nl +
        "        WRITE(7,*) 'A6-OBSTACLE: digest file unusable, IERR=', IERR" + nl +
        "        WRITE(7,*) 'A6-OBSTACLE: resolved digest path=', TRIM(SNAME)" + nl +
        "        RETURN" + nl +
        "      ENDIF" + nl +
        "      IF (HEX .NE. ART) THEN" + nl +
        "        RL_FAIL = 102" + nl +
        "        RL_ARMED = 1" + nl +
        "        WRITE(7,*) 'A6-OBSTACLE: artifact digest mismatch, declared='," + nl +
        "     1    TRIM(HEX), ' actual=', TRIM(ART)" + nl +
        "        RETURN" + nl +
        "      ENDIF" + nl +
        "      OPEN(UNIT=92, FILE=TRIM(FNAME), STATUS='OLD', ACTION='READ'," + nl +
        "     1     IOSTAT=IOS)" + nl +
        "      IF (IOS .NE. 0) THEN" + nl +
        "        RL_FAIL = 101" + nl +
        "        RL_ARMED = 1" + nl +
        "        WRITE(7,*) 'A6-OBSTACLE: artifact missing, IOSTAT=', IOS" + nl +
        "        WRITE(7,*) 'A6-OBSTACLE: resolved path=', TRIM(FNAME)" + nl +
        "        RETURN" + nl +
        "      ENDIF"
    )
    assert txt.count(old_open) == 1
    txt = txt.replace(old_open, new_open, 1)

    old_eof = (
        "      IF (TRIM(LINE) .NE. 'ENDOFOBSTACLE') GO TO 950" + nl +
        "      READ(92,'(A)',IOSTAT=IOS) LINE" + nl +
        "      IF (IOS .EQ. 0) GO TO 950"
    )
    new_eof = (
        "      IF (TRIM(LINE) .NE. 'ENDOFOBSTACLE') GO TO 950" + nl +
        "      READ(92,'(A)',END=4679,ERR=950,IOSTAT=IOS) LINE" + nl +
        "      GO TO 950" + nl +
        " 4679 CONTINUE"
    )
    assert txt.count(old_eof) == 1
    txt = txt.replace(old_eof, new_eof, 1)

    old_anc = (
        "      OUT = '71DCF4ADAD5A6AC3741A7A3845F27B05'//" + nl +
        "     1      '0FBC5D6F3AEDA7164C314E3F76B6B96B'"
    )
    new_anc = (
        "      OUT = '{EXPECTED_R1_ANCHOR[:32]}'//" + nl +
        "     1      '{EXPECTED_R1_ANCHOR[32:]}'"
    )
    assert txt.count(old_anc) == 1
    txt = txt.replace(old_anc, new_anc, 1)
    r1_bytes = txt.encode("latin-1")
    r1_sha = hashlib.sha256(r1_bytes).hexdigest().upper()
    assert r1_sha == "{EXPECTED_R1_SHA}", f"SHA mismatch: {{r1_sha}}"

    r1_path = os.path.join(t, "f42_mixed_uel_committed_obstacle_exp_v5_r1.for")
    open(r1_path, "wb").write(r1_bytes)
    for fn, content in contracts.items():
        open(os.path.join(t, fn), "wb").write(content.encode("ascii"))
    open(os.path.join(t, "ABA_PARAM.INC"), "w").write("      IMPLICIT REAL*8(A-H,O-Z)\\n")
    open(os.path.join(t, "src_copy.txt"), "w").write("line1\\nline2\\n")
    open(os.path.join(t, "drv.f90"), "w").write(
        "program p\\n"
        "  character(len=512) :: d, s1, s2\\n"
        "  double precision :: t2(2), dt\\n"
        "  integer :: ierr, rl_stage, rl_nrec, rl_fail, rl_armed, rl_maxidx\\n"
        "  integer :: rl_wstep, rl_winc, rl_snapstep, rl_snapdone, rl_nwrite\\n"
        "  common /cb_rlc/ rl_stage, rl_nrec, rl_fail, rl_armed, rl_maxidx, &\\n"
        "                  rl_wstep, rl_winc, rl_snapstep, rl_snapdone, rl_nwrite\\n"
        "  common /ct/ d\\n"
        f"  d = '{{t}}'\\n"
        "  t2 = 0.d0; dt = 0.d0\\n"
        "  open(unit=7, status='scratch')\\n"
        "  call uexternaldb(0, 0, t2, dt, 0, 0)\\n"
        "  print *, 'AFTER_UEXT0 RL_FAIL=', rl_fail, ' RL_ARMED=', rl_armed\\n"
        "  s1 = trim(d)//'/src_copy.txt'\\n"
        "  s2 = trim(d)//'/dst_copy.txt'\\n"
        "  call icopy_text(trim(s1), trim(s2), ierr)\\n"
        "  print *, 'AFTER_ICOPY_TEXT IERR=', ierr\\n"
        "  rewind(7)\\n"
        "  do\\n"
        "    read(7, '(A)', end=99) s1\\n"
        "    print '(A)', trim(s1)\\n"
        "  end do\\n"
        "99 print *, 'EXP_V5_R1_ABQ_LIBIFCOREMT_PASS'\\n"
        "end program p\\n"
        "subroutine getoutdir(o, l)\\n"
        "  character(len=*) :: o\\n"
        "  integer :: l\\n"
        "  character(len=512) :: d\\n"
        "  common /ct/ d\\n"
        "  o = d; l = len_trim(d)\\n"
        "end subroutine getoutdir\\n"
        "subroutine xit\\n"
        "  print *, 'XIT_CALLED'\\n"
        "  call exit(99)\\n"
        "end subroutine xit\\n"
    )
    abq_bin = "/cluster/application/abaqus/2023/linux_a64/code/bin"
    flags = "-diag-disable=10448 -g -traceback -fpp -fPIC -extend_source -DABQ_LNX86_64 -DABQ_FORTRAN -auto -pc64 -align array64byte -prec-div -prec-sqrt -fp-model precise -fimf-arch-consistency=true -mP2OPT_hpo_vec_divbyzero=F -no-fma -fp-speculation=safe -fprotect-parens -fstack-protector-strong -reentrancy threaded -msse3 -axcore-avx2,avx -WB"
    cmd = (
        "module load gcc/11.4.0 intel/2024.2.0 >/dev/null 2>&1; "
        f"ifort {{flags}} -I{{t}} -c {{r1_path}} -o {{t}}/uel.o && "
        f"ifort -diag-disable=10448 -g -traceback -check bounds -I{{t}} -c {{r1_path}} -o {{t}}/uel_chk.o && "
        f"ifort -diag-disable=10448 -g -traceback -threads -shared-intel -o {{t}}/p {{t}}/drv.f90 {{t}}/uel.o && "
        f"LD_PRELOAD={{abq_bin}}/libifcoremt.so.5 {{t}}/p"
    )
    r = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    res = {{
        "r1_sha256_verified": r1_sha,
        "returncode": r.returncode,
        "dst_copy_exists": os.path.isfile(os.path.join(t, "dst_copy.txt")),
        "dst_copy_text": open(os.path.join(t, "dst_copy.txt")).read() if os.path.isfile(os.path.join(t, "dst_copy.txt")) else None,
        "src_copy_deleted": not os.path.exists(os.path.join(t, "src_copy.txt")),
        "stdout": r.stdout,
        "stderr": r.stderr,
    }}
    print("BEGIN_ABI_PROOF")
    print(json.dumps(res))
    print("END_ABI_PROOF")
finally:
    shutil.rmtree(t, ignore_errors=True)
'''
    b64 = base64.b64encode(remote_script.encode("utf-8")).decode("ascii")
    remote_cmd = f"python3 -c 'import base64; exec(base64.b64decode(\\\"{b64}\\\"))'"
    r = subprocess.run(
        [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(GUARDED_SSH), "-RemoteCommand", remote_cmd,
        ],
        capture_output=True, text=True,
    )
    out = r.stdout + "\n" + r.stderr
    s_idx = out.find("BEGIN_ABI_PROOF")
    e_idx = out.find("END_ABI_PROOF")
    if s_idx < 0 or e_idx < 0:
        print(out)
        raise SystemExit(1)
    payload_str = out[s_idx + len("BEGIN_ABI_PROOF") : e_idx].strip()
    proof = json.loads(payload_str)
    out_json = HERE / "G0_R1_ABQ_LIBIFCOREMT_ABI_PROOF.json"
    out_json.write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")
    print("WROTE:", out_json)
    print("RC:", proof["returncode"])
    print("R1_SHA:", proof["r1_sha256_verified"])
    print("DST_COPY:", proof["dst_copy_exists"], "SRC_DEL:", proof["src_copy_deleted"])
    print("STDOUT:\n" + proof["stdout"])
    assert proof["r1_sha256_verified"] == EXPECTED_R1_SHA
    assert proof["returncode"] == 0
    assert "AFTER_UEXT0 RL_FAIL=           0  RL_ARMED=           0" in proof["stdout"]
    assert "A6-EXP_V1: obstacle authenticated, nnode=      18 nelem=      10" in proof["stdout"]
    assert "AFTER_ICOPY_TEXT IERR=           0" in proof["stdout"]
    assert "EXP_V5_R1_ABQ_LIBIFCOREMT_PASS" in proof["stdout"]
    assert proof["dst_copy_exists"] is True and proof["src_copy_deleted"] is True
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
