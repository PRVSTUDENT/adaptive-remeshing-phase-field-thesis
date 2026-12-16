#!/bin/bash
set -euo pipefail
cd /scratchtemp/pr21vyci/runs/mode1_fortran_check
if ! type module >/dev/null 2>&1; then source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true; fi
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp}"
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023

cat > ABA_PARAM.INC << 'EOF'
      IMPLICIT REAL*8 (A-H,O-Z)
EOF

cat > test_tristate.f << 'EOF'
      PROGRAM TEST_TRISTATE
      INTEGER IRCPT_PRESENT, RES, IOS
      CHARACTER*256 MODE_F
      MODE_F = 'absent'
      OPEN(UNIT=88, FILE='probe_target.txt', STATUS='OLD',
     1     ACTION='READ', IOSTAT=IOS)
      IF (IOS .EQ. 0) THEN
        READ(88,'(A)') MODE_F
        CLOSE(88)
      ENDIF
      RES = IRCPT_PRESENT(0)
      WRITE(*,*) 'MODE=', TRIM(MODE_F), ' RES=', RES
      END

      SUBROUTINE GETOUTDIR(OUTDIR, LENOUTDIR)
      CHARACTER*(*) OUTDIR
      INTEGER LENOUTDIR, IOS
      CHARACTER*600 D
      D = '/scratchtemp/pr21vyci/runs/mode1_fortran_check/'//
     1    'empty_dir'
      OPEN(UNIT=89, FILE='probe_dir.txt', STATUS='OLD',
     1     ACTION='READ', IOSTAT=IOS)
      IF (IOS .EQ. 0) THEN
        READ(89,'(A)') D
        CLOSE(89)
      ENDIF
      IF (TRIM(D) .EQ. '__EMPTY__') THEN
        OUTDIR = ' '
        LENOUTDIR = 0
      ELSE
        OUTDIR = D
        LENOUTDIR = LEN_TRIM(OUTDIR)
      ENDIF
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

rm -rf empty_dir blocked_dir
mkdir -p empty_dir blocked_dir

run_suite() {
  local label="$1"
  local bin="$2"
  local rcpt="$3"
  echo "=== $label ==="
  rm -f empty_dir/*
  chmod 700 blocked_dir
  rm -rf blocked_dir/*

  printf '/scratchtemp/pr21vyci/runs/mode1_fortran_check/empty_dir\n' > probe_dir.txt
  printf 'absent\n' > probe_target.txt
  "${bin}"

  printf 'present\n' > probe_target.txt
  touch "empty_dir/${rcpt}"
  "${bin}"

  printf 'indeterminate_empty_outdir\n' > probe_target.txt
  printf '__EMPTY__\n' > probe_dir.txt
  "${bin}"

  printf 'indeterminate_long_outdir\n' > probe_target.txt
  printf '/scratchtemp/pr21vyci/runs/%0460d\n' 0 > probe_dir.txt
  "${bin}"
  chmod 700 blocked_dir
}

ifort -fPIC -O2 -I. -o test_r3 test_tristate.f f42_mixed_uel_restart_aware_rc03_v4_r3.for
run_suite "RC03_V4_R3" "./test_r3" "cb_hold_receipt_v2.manifest"

ifort -fPIC -O2 -I. -o test_exp4 test_tristate.f f42_mixed_uel_committed_obstacle_exp_v4.for
run_suite "EXP_V4" "./test_exp4" "cb_hold_receipt_v3.manifest"

rm -f *-std.o *.o libstandardU* standardU*
/cluster/application/abaqus/2023/Commands/abaqus make library=f42_mixed_uel_restart_aware_rc03_v4_r3.for
rm -f *-std.o *.o libstandardU* standardU*
/cluster/application/abaqus/2023/Commands/abaqus make library=f42_mixed_uel_committed_obstacle_exp_v4.for
echo "TRISTATE_AND_ABAQUS_MAKE_OK"
