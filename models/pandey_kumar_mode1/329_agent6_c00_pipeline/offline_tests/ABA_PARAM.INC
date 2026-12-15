C     A6 OFFLINE HARNESS STUB of the Abaqus 'ABA_PARAM.INC' include file.
C     The real Abaqus file supplies the implicit typing and machine
C     constants used by user subroutines.  This stub reproduces the
C     documented implicit rule so that any undeclared variable in the
C     experimental sources is caught by the compiler instead of being
C     silently accepted.  It is NOT a copy of the Abaqus file and is only
C     used to build the offline test executables.
      implicit real*8(a-h,o-z)
      parameter (nprecd=2)
