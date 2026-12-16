#!/bin/bash
set -euo pipefail
cd /scratchtemp/pr21vyci/runs/mode1_fortran_check
if ! type module >/dev/null 2>&1; then source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true; fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023

cat > ABA_PARAM.INC << 'EOF'
      IMPLICIT REAL*8 (A-H,O-Z)
EOF

cat > test_driver.f << 'EOF'
      PROGRAM TEST_DRV
      INTEGER IRCPT_PRESENT, RES
      RES = IRCPT_PRESENT(0)
      WRITE(*,*) 'IRCPT_PRESENT_RES=', RES
      IF (RES .NE. 0) STOP 2
      STOP
      END

      SUBROUTINE GETOUTDIR(OUTDIR, LENOUTDIR)
      CHARACTER*(*) OUTDIR
      INTEGER LENOUTDIR
      OUTDIR = '/scratchtemp/pr21vyci/runs/mode1_fortran_check/'//
     1         'empty_dir'
      LENOUTDIR = LEN_TRIM(OUTDIR)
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

mkdir -p /scratchtemp/pr21vyci/runs/mode1_fortran_check/empty_dir
rm -rf /scratchtemp/pr21vyci/runs/mode1_fortran_check/empty_dir/*

echo "=== Compile & Probe RC03_V4_R1 ==="
ifort -fPIC -O2 -I. -o test_r1 test_driver.f f42_mixed_uel_restart_aware_rc03_v4_r1.for
./test_r1

echo "=== Compile & Probe EXP_V2 ==="
ifort -fPIC -O2 -I. -o test_exp2 test_driver.f f42_mixed_uel_committed_obstacle_exp_v2.for
./test_exp2

echo "=== Abaqus compile test RC03_V4_R1 ==="
rm -f f42_mixed_uel_restart_aware_rc03_v4_r1.o libstandardU.so standardU.so
/cluster/application/abaqus/2023/Commands/abaqus make library=f42_mixed_uel_restart_aware_rc03_v4_r1.for
echo "=== Abaqus compile test EXP_V2 ==="
rm -f f42_mixed_uel_committed_obstacle_exp_v2.o libstandardU.so standardU.so
/cluster/application/abaqus/2023/Commands/abaqus make library=f42_mixed_uel_committed_obstacle_exp_v2.for
echo "FORTRAN_COMPILE_AND_PROBE_OK"
