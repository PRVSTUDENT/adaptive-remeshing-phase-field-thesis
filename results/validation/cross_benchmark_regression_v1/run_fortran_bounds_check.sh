#!/bin/bash
set -euo pipefail
cd /scratchtemp/pr21vyci/runs/mode1_fortran_check
if ! type module >/dev/null 2>&1; then source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true; fi
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp}"
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023

cat > test_bounds.f << 'EOF'
      PROGRAM TEST_BOUNDS
      INTEGER IRCPT_PRESENT, RES, IOS
      CHARACTER*32 CASE_ID
      CASE_ID = 'absent'
      OPEN(UNIT=88, FILE='probe_case.txt', STATUS='OLD',
     1     ACTION='READ', IOSTAT=IOS)
      IF (IOS .EQ. 0) THEN
        READ(88,'(A)') CASE_ID
        CLOSE(88)
      ENDIF
      RES = IRCPT_PRESENT(0)
      WRITE(*,*) 'CASE=', TRIM(CASE_ID), ' RES=', RES
      END

      SUBROUTINE GETOUTDIR(OUTDIR, LENOUTDIR)
      CHARACTER*(*) OUTDIR
      INTEGER LENOUTDIR, IOS, L_VAL
      CHARACTER*600 D
      OPEN(UNIT=89, FILE='probe_bounds.txt', STATUS='OLD',
     1     ACTION='READ', IOSTAT=IOS)
      IF (IOS .EQ. 0) THEN
        READ(89,*) L_VAL
        READ(89,'(A)') D
        CLOSE(89)
      ELSE
        L_VAL = 0
        D = ' '
      ENDIF
      OUTDIR = D
      LENOUTDIR = L_VAL
      RETURN
      END

      SUBROUTINE GETJOBNAME(JNAME, LENJ)
      CHARACTER*(*) JNAME
      INTEGER LENJ
      JNAME = 'test_probe'
      LENJ = 10
      RETURN
      END

      SUBROUTINE XIT
      WRITE(*,*) 'CALLED_XIT'
      STOP 9
      END
EOF

ifort -fPIC -O2 -check bounds -warn all -traceback -I. -o test_r3_bounds test_bounds.f f42_mixed_uel_restart_aware_rc03_v4_r3.for
ifort -fPIC -O2 -check bounds -warn all -traceback -I. -o test_exp4_bounds test_bounds.f f42_mixed_uel_committed_obstacle_exp_v4.for

run_bounds() {
  local label="$1"
  local bin="$2"
  local rcpt="$3"
  echo "=== BOUNDS $label ==="
  rm -rf bounds_dir
  mkdir -p bounds_dir
  local bdir="/scratchtemp/pr21vyci/runs/mode1_fortran_check/bounds_dir"
  local blen=${#bdir}
  printf 'absent\n' > probe_case.txt
  printf '%d\n%s\n' "$blen" "$bdir" > probe_bounds.txt
  "${bin}"

  touch "${bdir}/${rcpt}"
  printf 'present\n' > probe_case.txt
  printf '%d\n%s\n' "$blen" "$bdir" > probe_bounds.txt
  "${bin}"

  printf 'neg_len\n' > probe_case.txt
  printf '%d\n%s\n' "-5" "$bdir" > probe_bounds.txt
  "${bin}"

  printf 'zero_len\n' > probe_case.txt
  printf '%d\n%s\n' "0" "$bdir" > probe_bounds.txt
  "${bin}"

  local s480
  s480=$(python3 -c 'import os; d="/scratchtemp/pr21vyci/runs/mode1_fortran_check/bounds_dir"; print(d + "/" + "a"*(480 - len(d) - 1))')
  printf 'max_valid_480\n' > probe_case.txt
  printf '%d\n%s\n' "480" "$s480" > probe_bounds.txt
  "${bin}"

  local s481
  s481=$(python3 -c 'import os; d="/scratchtemp/pr21vyci/runs/mode1_fortran_check/bounds_dir"; print(d + "/" + "b"*(481 - len(d) - 1))')
  printf 'oversize_481\n' > probe_case.txt
  printf '%d\n%s\n' "481" "$s481" > probe_bounds.txt
  "${bin}"

  local s550
  s550=$(python3 -c 'import os; d="/scratchtemp/pr21vyci/runs/mode1_fortran_check/bounds_dir"; print(d + "/" + "c"*(550 - len(d) - 1))')
  printf 'oversize_550\n' > probe_case.txt
  printf '%d\n%s\n' "550" "$s550" > probe_bounds.txt
  "${bin}"
}

run_bounds "RC03_V4_R3" "./test_r3_bounds" "cb_hold_receipt_v2.manifest"
run_bounds "EXP_V4" "./test_exp4_bounds" "cb_hold_receipt_v3.manifest"
echo "CHECK_BOUNDS_SUITE_OK"
