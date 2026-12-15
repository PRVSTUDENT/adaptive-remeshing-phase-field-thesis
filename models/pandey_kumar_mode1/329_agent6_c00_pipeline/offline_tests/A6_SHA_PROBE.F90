! =====================================================================
! A6_SHA_PROBE.F90 -- offline probe for the ISHA256_FILE implementation
! of operation A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4.
! Links against the V4 object file and prints the SHA-256 of one file.
! SYNTHETIC BOUNDARY: toolchain test of a helper routine, no solver.
! =====================================================================
program a6_sha_probe
  implicit none
  character(len=512) :: fn
  character(len=64) :: hex
  integer :: ierr
  if (command_argument_count() < 1) then
     write(*,'(A)') 'usage: a6_sha_probe <file>'
     stop 2
  end if
  call get_command_argument(1, fn)
  call isha256_file(trim(fn), hex, ierr)
  write(*,'(A,1X,I0)') 'SHA_IERR', ierr
  write(*,'(A)') trim(hex)
  stop 0
end program a6_sha_probe
