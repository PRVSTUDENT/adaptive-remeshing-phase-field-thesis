! =====================================================================
! A6_T43_DRIVER.F90 -- deterministic offline test driver for the A6
! operation A6_CASE3_HOLD_GATE_AND_RESTART_VARIANT_COMPARISON_V1.
!
! It links against ONE of
!   * the frozen production UEL  CE8D5EDC  (read-only, used for T43-09)
!   * restart_variant/f42_mixed_uel_restart_aware_v1.for
!   * hold_gate_candidate/f42_mixed_uel_hold_gate_v1.for
! and calls UEXTERNALDB / UEL with synthetic but internally consistent
! inputs.  THIS IS A SYNTHETIC BOUNDARY (T43-11): it exercises the
! source-level lifecycle logic only and is NOT a native Abaqus restart
! qualification.
!
! Synthetic model (6 physical elements, N_PHYS = 6):
!   jtype 1 (quad phase): jelem 1..4   -> physidx 1..4  ndofel 4
!   jtype 3 (tri  phase): jelem 5..6   -> physidx 5..6  ndofel 3
!   jtype 2 (quad mech) : jelem 7..10  -> physidx 1..4  ndofel 8
!   jtype 4 (tri  mech) : jelem 11..12 -> physidx 5..6  ndofel 6
! =====================================================================

program a6_t43_driver
  implicit none
  integer, parameter :: ncap = 150000
  integer, parameter :: nel  = 12

  ! ---- mirror of the frozen UEL state container --------------------
  double precision :: SV_PHASE_COMMITTED(ncap), SV_PHASE_TRIAL(ncap)
  double precision :: SV_H_COMMITTED(ncap,4), SV_H_TRIAL(ncap,4)
  double precision :: SV_E_FRAC(ncap), SV_E_ELAS(ncap)
  double precision :: SV_PSI_F(ncap), SV_PSI_E(ncap)
  common /CB_STATE_TRANS/ SV_PHASE_COMMITTED, SV_PHASE_TRIAL, &
       SV_H_COMMITTED, SV_H_TRIAL, SV_E_FRAC, SV_E_ELAS, &
       SV_PSI_F, SV_PSI_E

  ! ---- mirror of the restart-variant lifecycle block ---------------
  integer :: RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX, &
       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
  common /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX, &
       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
  double precision :: RL_WT1, RL_WT2
  common /CB_RLC_T/ RL_WT1, RL_WT2
  integer :: RL_SEEN(ncap), RL_ETYPE(ncap)
  common /CB_RLC_I4/ RL_SEEN, RL_ETYPE
  integer(8) :: RL_CDIG(ncap), RL_CDIG_R(ncap)
  common /CB_RLC_I8/ RL_CDIG, RL_CDIG_R

  ! ---- mirror of the hold-gate block -------------------------------
  integer :: HG_DECIDED, HG_STATUS, HG_ARMED, HG_NACC, HG_MAXIDX, &
       HG_NAVAIL, HG_POLICY, HG_NDEC, HG_NFAIL
  common /CB_GATE/ HG_DECIDED, HG_STATUS, HG_ARMED, HG_NACC, &
       HG_MAXIDX, HG_NAVAIL, HG_POLICY, HG_NDEC, HG_NFAIL
  double precision :: HG_ETOT, HG_ETOTP, HG_EJMP, HG_XTOL, HG_DTOL
  common /CB_GATE_T/ HG_ETOT, HG_ETOTP, HG_EJMP, HG_XTOL, HG_DTOL
  integer :: HG_PSEEN(ncap), HG_CSTAT(ncap)
  common /CB_GATE_I4/ HG_PSEEN, HG_CSTAT
  double precision :: HG_HINIT(ncap,4), HG_HPREV(ncap,4)
  common /CB_GATE_H/ HG_HINIT, HG_HPREV
  double precision :: HG_DINIT(ncap), HG_DPREV(ncap)
  common /CB_GATE_D/ HG_DINIT, HG_DPREV

  ! ---- synthetic model tables --------------------------------------
  integer, parameter :: nphys = 6
  integer :: jt(nel), je(nel), pi(nel), nd(nel), nn(nel)
  double precision :: sv(18,nel)
  double precision :: dbase(nel)
  double precision :: mesh_shift
  double precision :: time_g(2)

  character(len=64) :: mode, opt

  data jt / 1, 1, 1, 1, 3, 3, 2, 2, 2, 2, 4, 4 /
  data je / 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 /
  data pi / 1, 2, 3, 4, 5, 6, 1, 2, 3, 4, 5, 6 /
  data nd / 4, 4, 4, 4, 3, 3, 8, 8, 8, 8, 6, 6 /
  data nn / 4, 4, 4, 4, 3, 3, 4, 4, 4, 4, 3, 3 /

  mesh_shift = 0.0d0
  sv = 0.0d0
  time_g = (/ 0.0d0, 0.0d0 /)

  ! Abaqus unit 7 is the .msg file; in the harness it is redirected to a
  ! known log file so that every WRITE(7,*) diagnostic can be inspected.
  open(unit=7, file='a6_unit7.log', status='replace')

  if (command_argument_count() < 1) then
     write(*,'(A)') 'usage: a6_t43_driver <mode> [opt]'
     stop 2
  end if
  call get_command_argument(1, mode)
  opt = 'none'
  if (command_argument_count() >= 2) call get_command_argument(2, opt)

  select case (trim(mode))
  case ('fresh')
     call run_fresh(1, 0)
  case ('fresh2')
     call run_fresh(2, 0)
  case ('fresh_cutback')
     call run_fresh(2, 1)
  case ('restart')
     call run_restart(trim(opt))
  case ('craft')
     call run_craft(trim(opt))
  case ('gate')
     call run_gate(trim(opt))
  case default
     write(*,'(A)') 'A6-DRIVER unknown mode: '//trim(mode)
     stop 3
  end select

  write(*,'(A)') 'A6-DRIVER COMPLETED '//trim(mode)//' '//trim(opt)
  stop 0

contains

  ! ------------------------------------------------------------------
  subroutine get_coords(ie, coords)
    integer, intent(in) :: ie
    double precision, intent(out) :: coords(2,4)
    double precision :: x0, y0, s
    integer :: k
    coords = 0.0d0
    s = mesh_shift
    x0 = 2.0d0 * dble(pi(ie)) + s
    y0 = 0.0d0 + s
    if (jt(ie) == 1 .or. jt(ie) == 2) then
       coords(1,1) = x0
       coords(2,1) = y0
       coords(1,2) = x0 + 1.0d0
       coords(2,2) = y0
       coords(1,3) = x0 + 1.0d0
       coords(2,3) = y0 + 1.0d0
       coords(1,4) = x0
       coords(2,4) = y0 + 1.0d0
    else
       coords(1,1) = x0
       coords(2,1) = y0
       coords(1,2) = x0 + 1.0d0
       coords(2,2) = y0
       coords(1,3) = x0
       coords(2,3) = y0 + 1.0d0
    end if
    return
  end subroutine get_coords

  ! ------------------------------------------------------------------
  subroutine set_transferred_svars(ie)
    ! mirrors the C07 *INITIAL CONDITIONS, TYPE=SOLUTION convention:
    !  quad cols 1-4 d, 5-8 h_gp, 9-12 h_gp, 13-14 d_avg, 15 g(d),
    !       16 h_pt1, 17-18 0
    !  tri  cols 1-3 d, 4 0, 5-9 h1, 10-12 0, 13-14 d_avg, 15 g(d),
    !       16 h1, 17-18 0
    integer, intent(in) :: ie
    integer :: k, p
    double precision :: d0, h4(4)
    p = pi(ie)
    if (jt(ie) == 1) then
       d0 = 8.9388208d-04 * dble(p)
       do k = 1, 4
          h4(k) = 1.0d-6 * dble(10*p + k)
       end do
       do k = 1, 4
          sv(k, ie) = d0
       end do
       do k = 1, 4
          sv(4+k, ie) = h4(k)
          sv(8+k, ie) = h4(k)
       end do
       sv(13, ie) = d0
       sv(14, ie) = d0
       sv(15, ie) = (1.0d0 - d0)**2 + 1.0d-7
       sv(16, ie) = h4(1)
       sv(17:18, ie) = 0.0d0
       dbase(ie) = d0
    else if (jt(ie) == 3) then
       ! SENTINEL: damage 0.9375 vs history 1.1472446e-05 differ by 5 orders
       d0 = 0.9375d0
       h4(1) = 1.1472446d-05 * dble(p)
       sv(1:3, ie) = d0
       sv(4, ie) = 0.0d0
       sv(5, ie) = h4(1)
       sv(6, ie) = h4(1)
       sv(7, ie) = h4(1)
       sv(8, ie) = h4(1)
       sv(9, ie) = h4(1)
       sv(10:12, ie) = 0.0d0
       sv(13, ie) = d0
       sv(14, ie) = d0
       sv(15, ie) = (1.0d0 - d0)**2 + 1.0d-7
       sv(16, ie) = h4(1)
       sv(17:18, ie) = 0.0d0
       dbase(ie) = d0
    end if
    return
  end subroutine set_transferred_svars

  ! ------------------------------------------------------------------
  subroutine call_uel(ie, kstep, kinc, ascale)
    integer, intent(in) :: ie, kstep, kinc
    double precision, intent(in) :: ascale
    double precision :: rhs(8,1), amatrx(8,8), energy(8)
    double precision :: props(6), coords(2,4)
    double precision :: u(8), du(8), v(8), a(8)
    double precision :: params(1), adlmag(1,1), ddlmag(1,1)
    double precision :: predef(2,1,4), pnewdt, period, dtime, time(2)
    integer :: jdltyp(1,1), lflags(1), jprops(1)
    integer :: nrhs, nsvars, nprops, mcr, mlvarx, npredef, ndload
    integer :: mdload, njprop, jtype, ndofel, nnnode, k

    nrhs = 1
    nsvars = 18
    nprops = 6
    mcr = 2
    mlvarx = 8
    npredef = 1
    ndload = 0
    mdload = 1
    njprop = 1
    period = 1.0d0
    dtime = 0.01d0
    time(1) = time_g(1)
    time(2) = time_g(2)
    jtype = jt(ie)
    ndofel = nd(ie)
    nnnode = nn(ie)
    props(1) = 0.2850d0
    props(2) = 0.002280d0
    props(3) = 210.0d0
    props(4) = 0.30d0
    props(5) = 1.0d-7
    props(6) = dble(nphys)
    call get_coords(ie, coords)
    u = 0.0d0
    du = 0.0d0
    v = 0.0d0
    a = 0.0d0
    if (jtype == 1 .or. jtype == 3) then
       do k = 1, nnnode
          u(k) = dbase(ie) * (1.0d0 + 0.02d0 * dble(k-1)) &
               + 1.0d-4 * ascale
       end do
    else
       do k = 1, nnnode
          u(2*k-1) = 1.0d-4 * dble(k-1) * ascale
          u(2*k)   = 1.0d-3 * dble(k-1) * ascale + 1.0d-4
       end do
    end if
    pnewdt = 1.0d0
    params = 0.0d0
    adlmag = 0.0d0
    ddlmag = 0.0d0
    predef = 0.0d0
    jdltyp = 0
    lflags = 0
    jprops = 0
    rhs = 0.0d0
    amatrx = 0.0d0
    energy = 0.0d0

    call uel(rhs, amatrx, sv(:,ie), energy, ndofel, nrhs, nsvars, &
         props, nprops, coords, mcr, nnnode, u, du, v, a, jtype, &
         time, dtime, kstep, kinc, je(ie), params, ndload, jdltyp, &
         adlmag, predef, npredef, lflags, mlvarx, ddlmag, mdload, &
         pnewdt, jprops, njprop, period)
    return
  end subroutine call_uel

  ! ------------------------------------------------------------------
  subroutine call_ext(lop, lrestart, kstep, kinc)
    integer, intent(in) :: lop, lrestart, kstep, kinc
    double precision :: time(2), dtime
    time(1) = time_g(1)
    time(2) = time_g(2)
    dtime = 0.01d0
    call uexternaldb(lop, lrestart, time, dtime, kstep, kinc)
    return
  end subroutine call_ext

  ! ------------------------------------------------------------------
  subroutine call_all_elements(kstep, kinc, ascale, order)
    integer, intent(in) :: kstep, kinc
    double precision, intent(in) :: ascale
    character(len=*), intent(in) :: order
    integer :: ie
    if (trim(order) == 'phase') then
       do ie = 1, 6
          call call_uel(ie, kstep, kinc, ascale)
       end do
       do ie = 7, 12
          call call_uel(ie, kstep, kinc, ascale)
       end do
    else
       do ie = 7, 12
          call call_uel(ie, kstep, kinc, ascale)
       end do
       do ie = 1, 6
          call call_uel(ie, kstep, kinc, ascale)
       end do
    end if
    if (trim(order) == 'repeat') then
       do ie = 1, 12
          call call_uel(ie, kstep, kinc, ascale)
       end do
    end if
    return
  end subroutine call_all_elements

  ! ------------------------------------------------------------------
  subroutine dump_phys(tag)
    character(len=*), intent(in) :: tag
    integer :: ie, k
    do ie = 1, nel
       write(*,'(A,1X,A,1X,5(I0,1X))') 'PHYS', trim(tag), ie, jt(ie), &
            je(ie), pi(ie), nd(ie)
       write(*,'(A,18(1X,ES24.16))') ' SVARS', (sv(k,ie), k=1,18)
       write(*,'(A,4(1X,ES24.16))') ' HTRIAL', (SV_H_TRIAL(pi(ie),k),k=1,4)
       write(*,'(A,4(1X,ES24.16))') ' HCOMM', (SV_H_COMMITTED(pi(ie),k),k=1,4)
       write(*,'(A,3(1X,ES24.16))') ' D/E', SV_PHASE_COMMITTED(pi(ie)), &
            SV_E_FRAC(pi(ie)), SV_E_ELAS(pi(ie))
    end do
    return
  end subroutine dump_phys

  ! ------------------------------------------------------------------
  subroutine dump_rlc(tag)
    character(len=*), intent(in) :: tag
    write(*,'(A,1X,A,1X,9(I0,1X))') 'RLC', trim(tag), RL_STAGE, &
         RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX, RL_WSTEP, RL_WINC, &
         RL_SNAPDONE, RL_NWRITE
    write(*,'(A,1X,A,1X,2(1X,ES24.16))') 'RLCT', trim(tag), RL_WT1, RL_WT2
    return
  end subroutine dump_rlc

  ! ------------------------------------------------------------------
  subroutine dump_committed_state(tag)
    ! exact numeric image of the accepted COMMITTED state only
    character(len=*), intent(in) :: tag
    integer :: p, k
    do p = 1, nphys
       write(*,'(A,1X,A,1X,I0,4(1X,ES24.16))') 'COMM', trim(tag), p, &
            (SV_H_COMMITTED(p,k), k=1,4)
       write(*,'(A,1X,A,1X,I0,1X,ES24.16)') 'COMP', trim(tag), p, &
            SV_PHASE_COMMITTED(p)
    end do
    return
  end subroutine dump_committed_state

  ! ------------------------------------------------------------------
  subroutine run_fresh(ninc, docutback)
    integer, intent(in) :: ninc, docutback
    integer :: inc, ie
    sv = 0.0d0
    do ie = 1, 6
       call set_transferred_svars(ie)
    end do
    dbase(7:12) = dbase(1:6)

    call call_ext(0, 0, 0, 0)
    write(*,'(A,1X,I0,1X,I0)') 'AFTER_LOP0 stage_zeroed_arrays=', &
         RL_STAGE, RL_NREC
    ! explicit deterministic-initialisation evidence
    write(*,'(A,3(1X,ES24.16))') ' AFTER_LOP0_MAXABS', &
         maxval(abs(SV_H_COMMITTED(1:ncap,1))), &
         maxval(abs(SV_PHASE_COMMITTED(1:ncap))), &
         maxval(abs(SV_E_FRAC(1:ncap)))

    do inc = 1, ninc
       time_g(1) = dble(inc) * 0.1d0
       time_g(2) = time_g(1)
       ! LRESTART=1 is passed deliberately: a NON-restart job that requests
       ! *RESTART, WRITE receives LRESTART=1 (Abaqus reference: "an analysis
       ! restart file is being written for this increment").  Neither the
       ! frozen UEL nor the variants branch on it.
       call call_ext(1, 1, 1, inc)
       call call_all_elements(1, inc, dble(inc), 'phase')
       if (docutback == 1 .and. inc == 2) then
          ! simulated cutback: LOP=1 re-delivered (documented behaviour)
          call call_ext(1, 1, 1, inc)
          call call_all_elements(1, inc, dble(inc), 'phase')
       end if
       call call_ext(2, 1, 1, inc)
    end do
    call call_ext(6, 0, 1, ninc)
    call dump_rlc('fresh')
    call dump_phys('fresh')
    call dump_committed_state('fresh')
    call call_ext(3, 0, 1, ninc)
    return
  end subroutine run_fresh

  ! ------------------------------------------------------------------
  subroutine run_restart(order)
    character(len=*), intent(in) :: order
    character(len=32) :: ord
    integer :: ie
    sv = 0.0d0
    ord = 'phase'
    select case (trim(order))
    case ('lop0first')
       call call_ext(0, 0, 0, 0)
       write(*,'(A,1X,I0)') 'LOP0_THEN_LOP4 stage=', RL_STAGE
       ord = 'phase'
    case ('meshalt')
       mesh_shift = 0.5d0
       ord = 'phase'
    case ('order_mech')
       ord = 'mech'
    case ('order_repeat')
       ord = 'repeat'
    case default
       ord = 'phase'
    end select

    call call_ext(4, 0, 0, 0)
    write(*,'(A,1X,I0,1X,I0)') 'AFTER_LOP4 stage_records=', &
         RL_STAGE, RL_NREC
    call dump_rlc('after_lop4')
    call dump_committed_state('after_lop4')

    time_g(1) = 0.2d0
    time_g(2) = 0.2d0
    call call_ext(1, 1, 2, 1)
    write(*,'(A,1X,A)') 'PRE_ORDER', trim(ord)
    call call_all_elements(2, 1, 1.0d0, trim(ord))
    call dump_rlc('after_step2')
    call dump_committed_state('after_step2')
    call dump_phys('after_step2')
    return
  end subroutine run_restart

  ! ------------------------------------------------------------------
  subroutine run_craft(optcase)
    character(len=*), intent(in) :: optcase
    integer :: ie
    double precision :: nanv
    sv = 0.0d0
    do ie = 1, 6
       call set_transferred_svars(ie)
    end do
    dbase(7:12) = dbase(1:6)
    call call_ext(0, 0, 0, 0)
    time_g(1) = 0.1d0
    time_g(2) = 0.1d0
    call call_ext(1, 0, 1, 1)
    call call_all_elements(1, 1, 1.0d0, 'phase')
    call call_ext(2, 0, 1, 1)
    select case (trim(optcase))
    case ('nan')
       nanv = 0.0d0
       nanv = nanv / nanv
       SV_H_COMMITTED(2, 1) = nanv
    case ('etype')
       RL_ETYPE(5) = 3
    case ('maxidx3')
       RL_MAXIDX = 3
    case ('valid')
       continue
    case default
       write(*,'(A)') 'unknown craft case'
       stop 4
    end select
    call iwrite_snapshot()
    call dump_rlc('craft')
    write(*,'(A,1X,A,1X,I0)') 'CRAFT', trim(optcase), RL_FAIL
    return
  end subroutine run_craft

  ! ------------------------------------------------------------------
  subroutine run_gate(optcase)
    character(len=*), intent(in) :: optcase
    integer :: inc, ie
    double precision :: nanv
    sv = 0.0d0
    do ie = 1, 6
       call set_transferred_svars(ie)
    end do
    dbase(7:12) = dbase(1:6)
    call call_ext(0, 0, 0, 0)
    if (trim(optcase) /= 'strict' .and. trim(optcase) /= 'default') then
       HG_POLICY = 0
    end if
    write(*,'(A,1X,I0)') 'GATE_POLICY', HG_POLICY

    do inc = 1, 2
       time_g(1) = dble(inc) * 0.1d0
       time_g(2) = time_g(1)
       call call_ext(1, 0, 1, inc)
       call call_all_elements(1, inc, dble(inc), 'phase')
       call call_ext(2, 0, 1, inc)
    end do

    select case (trim(optcase))
    case ('e_decrease')
       do ie = 1, 6
          SV_E_FRAC(ie) = SV_E_FRAC(ie) * 0.1d0
          SV_E_ELAS(ie) = SV_E_ELAS(ie) * 0.1d0
       end do
    case ('d_decrease')
       SV_PHASE_COMMITTED(1) = HG_DINIT(1) * 0.5d0
    case ('h_decrease')
       SV_H_COMMITTED(2, 1) = HG_HINIT(2, 1) * 0.5d0
    case ('d_bounds')
       SV_PHASE_COMMITTED(1) = 1.1d0
    case ('nan')
       nanv = 0.0d0
       nanv = nanv / nanv
       SV_PHASE_COMMITTED(3) = nanv
    case ('noeval')
       continue
    case default
       continue
    end select

    if (trim(optcase) /= 'noeval') then
       call call_ext(6, 0, 1, 2)
    end if
    write(*,'(A,5(1X,I0))') 'GATE_RESULT', HG_STATUS, HG_ARMED, &
         HG_POLICY, HG_NAVAIL, HG_NACC
    write(*,'(A,1X,ES24.16)') 'GATE_DEJMP', HG_EJMP

    ! ---- simulated Step-2 mechanical evaluation ---------------------
    if (trim(optcase) /= 'noeval') call call_ext(5, 0, 2, 0)
    call call_ext(1, 0, 2, 1)
    call call_uel(8, 2, 1, 2.0d0)
    write(*,'(A)') 'STEP2_EVALUATED_OK'
    return
  end subroutine run_gate

end program a6_t43_driver
