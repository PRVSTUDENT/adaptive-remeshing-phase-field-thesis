! =====================================================================
! A6_D3_UNIT_DRIVER.F90
!
! Offline driver for ORCH61 D3
!   A6_RC03_V4_RECEIPT_PRESENCE_NATIVE_ABORT_CORRECTION_V1
!
! Links the CORRECTED RC03 V4 descendant (or, for the baseline control,
! the unmodified parent 92D1A3EC) plus A6_HARNESS_STUBS.F90.
!
! SYNTHETIC BOUNDARY: source-level lifecycle logic only.  NOT a native
! Abaqus datacheck.  No solver, no PBS, 0 solver runs.
!
! The COMMON block declarations below are copied verbatim from the
! candidate source so that the harness and the UEL agree field by field.
!
! Modes (argv):
!   classify               truth table of IRCPT_CLASSIFY(LEX, IOS)
!   present <tag>          IRCPT_PRESENT(0) in $A6_JOBDIR + unit 94 state
!   seq <lop[,lop...]>     deliver the LOP sequence, dump state after each
!   populate               a complete accepted increment (LOP 0,1,2) then
!                          LOP=6, i.e. a real snapshot + receipt
!   publish                force a publication attempt, dump the verdict
! =====================================================================
program a6_d3_driver
  implicit none
  character(len=256) :: mode, arg
  integer :: nargs

  nargs = command_argument_count()
  if (nargs < 1) then
     write(*,'(A)') 'A6-D3 usage: driver <classify|present|seq|publish> [arg]'
     stop 2
  end if
  ! unit 7 is the UEL diagnostic channel; keep it in its own file so the
  ! A6-FATAL text can be inspected
  open(unit=7, file='a6_unit7.log', status='replace')
  call get_command_argument(1, mode)
  arg = ' '
  if (nargs >= 2) call get_command_argument(2, arg)

  select case (trim(mode))
  case ('classify')
     call do_classify()
  case ('present')
     call do_present(trim(arg))
  case ('seq')
     call do_seq(trim(arg))
  case ('populate')
     call do_populate()
  case ('publish')
     call do_publish()
  case default
     write(*,'(A)') 'A6-D3 unknown mode: '//trim(mode)
     stop 3
  end select
  write(*,'(A)') 'A6-D3 COMPLETED'
  stop 0
end program a6_d3_driver

! ----------------------------------------------------------------------
subroutine do_classify()
  implicit none
  integer :: ios, k, lex_i, v
  integer :: ircpt_classify
  logical :: lex
  do k = 1, 3
     do lex_i = 0, 1
        lex = (lex_i == 1)
        if (k == 1) ios = 0
        if (k == 2) ios = -1
        if (k == 3) ios = 29
        v = ircpt_classify(lex, ios)
        write(*,'(A,L2,A,I0,A,I0)') 'D3 CLASSIFY lex=', lex, ' ios=', ios, ' -> ', v
     end do
  end do
end subroutine do_classify

! ----------------------------------------------------------------------
subroutine do_present(tag)
  implicit none
  character(len=*) :: tag
  integer :: ircpt_present, v, ios
  logical :: lopen
  inquire(unit=94, opened=lopen, iostat=ios)
  v = ircpt_present(0)
  write(*,'(A,A,A,I0)') 'D3 IRCPT ', tag, ' value=', v
  write(*,'(A,A,A,L2)') 'D3 UNIT94 ', tag, ' opened=', lopen
end subroutine do_present

! ----------------------------------------------------------------------
subroutine do_seq(list)
  implicit none
  character(len=*) :: list
  integer :: i, j, n, lop, kstep, kinc, ios
  character(len=16) :: tok
  character(len=2) :: tag
  double precision :: time(2), dtime

  n = 0
  do i = 1, len_trim(list)
     if (list(i:i) == ',') n = n + 1
  end do
  n = n + 1
  j = 1
  do i = 1, n
     tok = ' '
     call next_token(list, j, tok)
     read(tok, '(I8)', iostat=ios) lop
     if (ios /= 0) then
        write(*,'(A)') 'A6-D3 bad lop token: '//trim(tok)
        stop 4
     end if
     kstep = 1
     kinc = 1
     if (lop == 0 .or. lop == 4) then
        kstep = 0
        kinc = 0
     end if
     time(1) = 0.1d0 * dble(i)
     time(2) = time(1)
     dtime = 0.01d0
     call uexternaldb(lop, 0, time, dtime, kstep, kinc)
     write(tag, '(I2.2)') lop
     call dump_state('lop'//tag)
  end do
end subroutine do_seq

subroutine next_token(list, j, tok)
  implicit none
  character(len=*) :: list, tok
  integer :: j
  integer :: k
  tok = ' '
  k = 0
  do while (j <= len_trim(list))
     if (list(j:j) == ',') then
        j = j + 1
        exit
     end if
     k = k + 1
     if (k <= len(tok)) tok(k:k) = list(j:j)
     j = j + 1
  end do
end subroutine next_token

! ----------------------------------------------------------------------
subroutine do_populate()
  ! one complete accepted increment (LOP 0 -> 1 -> UEL -> 2) followed by
  ! the end-of-step publication (LOP=6).  Produces a REAL snapshot and
  ! receipt through the candidate's own writer.
  implicit none
  integer :: ie, kstep, kinc
  double precision :: time(2), dtime
  kstep = 1
  kinc = 1
  time(1) = 0.1d0
  time(2) = 0.1d0
  dtime = 0.01d0
  call uexternaldb(0, 0, time, dtime, 0, 0)
  call dump_state('pop_lop0')
  call uexternaldb(1, 0, time, dtime, kstep, kinc)
  do ie = 1, 12
     call eval_element(ie, kstep, kinc)
  end do
  call uexternaldb(2, 0, time, dtime, kstep, kinc)
  call dump_state('pop_lop2')
  call uexternaldb(6, 0, time, dtime, kstep, kinc)
  call dump_state('pop_lop6')
end subroutine do_populate

subroutine eval_element(ie, kstep, kinc)
  ! minimal but type-correct UEL call for the synthetic 12-element model
  implicit none
  integer, intent(in) :: ie, kstep, kinc
  integer :: jtype, ndofel, nnnode, phys, k
  double precision :: rhs(8,1), amatrx(8,8), svars(18), energy(8)
  double precision :: props(6), coords(2,4), u(8), du(8), v(8), a(8)
  double precision :: time(2), dtime, params(1), adlmag(1,1), ddlmag(1,1)
  double precision :: predef(2,1,4), pnewdt, period
  integer :: jdltyp(1,1), lflags(1), jprops(1)
  integer :: jelem, nphys
  nphys = 6
  if (ie <= 4) then
     jtype = 1; ndofel = 4; nnnode = 4; phys = ie
  else if (ie <= 6) then
     jtype = 3; ndofel = 3; nnnode = 3; phys = ie
  else if (ie <= 10) then
     jtype = 2; ndofel = 8; nnnode = 4; phys = ie - 6
  else
     jtype = 4; ndofel = 6; nnnode = 3; phys = ie - 6
  end if
  jelem = ie
  coords = 0.0d0
  do k = 1, nnnode
     coords(1, k) = dble(k - 1)
     coords(2, k) = 0.0d0
  end do
  if (jtype == 1 .or. jtype == 2) then
     coords(1,1) = 0.d0; coords(2,1) = 0.d0
     coords(1,2) = 1.d0; coords(2,2) = 0.d0
     coords(1,3) = 1.d0; coords(2,3) = 1.d0
     coords(1,4) = 0.d0; coords(2,4) = 1.d0
  else
     coords(1,1) = 0.d0; coords(2,1) = 0.d0
     coords(1,2) = 1.d0; coords(2,2) = 0.d0
     coords(1,3) = 0.d0; coords(2,3) = 1.d0
  end if
  props(1) = 0.2850d0
  props(2) = 0.002280d0
  props(3) = 210.0d0
  props(4) = 0.30d0
  props(5) = 1.0d-7
  props(6) = dble(nphys)
  time(1) = 0.1d0
  time(2) = 0.1d0
  dtime = 0.01d0
  u = 0.0d0
  du = 0.0d0
  v = 0.0d0
  a = 0.0d0
  do k = 1, nnnode
     if (jtype == 1 .or. jtype == 3) then
        u(k) = 0.01d0 * dble(k)
     else
        u(2*k-1) = 1.0d-4 * dble(k - 1)
        u(2*k)   = 1.0d-3 * dble(k - 1) + 1.0d-4
     end if
  end do
  pnewdt = 1.0d0
  params = 0.0d0
  adlmag = 0.0d0
  ddlmag = 0.0d0
  predef = 0.0d0
  jdltyp = 0
  lflags = 0
  jprops = 0
  period = 1.0d0
  rhs = 0.0d0
  amatrx = 0.0d0
  energy = 0.0d0
  svars = 0.0d0
  call uel(rhs, amatrx, svars, energy, ndofel, 1, 18, props, 6, &
       coords, 2, nnnode, u, du, v, a, jtype, time, dtime, kstep, kinc, &
       jelem, params, 0, jdltyp, adlmag, predef, 1, lflags, 8, ddlmag, &
       1, pnewdt, jprops, 1, period)
end subroutine eval_element

! ----------------------------------------------------------------------
subroutine do_publish()
  implicit none
  integer :: RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX, &
       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
  common /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX, &
       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
  integer :: RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB, &
       RL_NEVAL, RL_LASTK, RL_SBYTES
  common /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, &
       RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
  ! a publication-capable lifecycle, no accepted increment yet: the
  ! receipt-presence guard is reached first
  RL_STAGE = 1
  RL_MODE = 1
  RL_MODEOK = 1
  RL_SNAPDONE = 0
  RL_FAIL = 0
  RL_ARMED = 0
  call iwrite_snapshot
  call dump_state('publish')
end subroutine do_publish

! ----------------------------------------------------------------------
subroutine dump_state(tag)
  implicit none
  character(len=*) :: tag
  integer :: RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX, &
       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
  common /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX, &
       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
  integer :: RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB, &
       RL_NEVAL, RL_LASTK, RL_SBYTES
  common /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, &
       RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
  write(*,'(A,1X,A,1X,12(I0,1X))') 'D3 RLC', trim(tag), RL_STAGE, &
       RL_FAIL, RL_ARMED, RL_MODE, RL_MODEOK, RL_SNAPDONE, RL_NWRITE, &
       RL_LOP4, RL_WSTEP, RL_WINC, RL_MAXIDX, RL_NREC
end subroutine dump_state
