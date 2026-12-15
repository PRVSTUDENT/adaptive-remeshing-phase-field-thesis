! =====================================================================
! A6 offline harness: link-time placeholder used ONLY for the
! executables that do NOT contain the restart-aware variant
! (a6_gate.exe and a6_frozen.exe).  The driver references
! IWRITE_SNAPSHOT in its 'craft' mode, which is meaningless without the
! restart-aware variant, so a hard-stop placeholder is supplied instead
! of the real routine.
! =====================================================================

subroutine iwrite_snapshot
  implicit none
  write(6,'(A)') 'A6-HARNESS: IWRITE_SNAPSHOT placeholder (no variant)'
  call flush(6)
  stop 43
end subroutine iwrite_snapshot
