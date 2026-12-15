! =====================================================================
! A6 offline harness stubs for the Abaqus utility routines used by the
! frozen CE8D5EDC UEL and by the two A6 experimental variants.
!
! These stubs are NOT Abaqus.  They exist so that the experimental
! sources can be compiled and exercised deterministically offline
! (T43-02, T43-03..T43-10).  They are clearly labelled synthetic
! boundaries (T43-11): success here proves source-level logic only and is
! NOT evidence of native Abaqus restart compatibility.
! =====================================================================

subroutine getoutdir(outdir, len)
  implicit none
  character*(*) outdir
  integer len
  character*512 dirb
  integer i
  dirb = ' '
  call getenv('A6_JOBDIR', dirb)
  len = 0
  do i = 1, 512
     if (dirb(i:i) /= ' ') len = i
  end do
  if (len == 0) then
     dirb = '.'
     len = 1
  end if
  outdir = ' '
  outdir(1:len) = dirb(1:len)
  return
end subroutine getoutdir

subroutine xit
  implicit none
  write(6,'(A)') 'A6-HARNESS: XIT_CALLED'
  call flush(6)
  stop 42
end subroutine xit
