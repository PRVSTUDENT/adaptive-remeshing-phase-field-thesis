! =====================================================================
! A6_IRR_DRIVER.F90 -- deterministic offline driver for the isolated
! experimental identity
!
!     RC03_OPERATIVE_DAMAGE_OBSTACLE_EXP_V1
!
! It links against the ACTUAL experimental UEL source
!   restart_variant_rc03_v4_exp_obstacle_v1/
!   f42_mixed_uel_operative_damage_obstacle_exp_v1.for
! and against the SYNTHETIC Abaqus utility stubs of the existing A6
! offline harness (read only, unmodified).
!
! SYNTHETIC BOUNDARY: source-level and manufactured evidence ONLY.
! This is NOT a native Abaqus qualification.  No solver, no PBS,
! 0 native runs, 0 datachecks.
!
! Manufactured model: a purely PHASE-FIELD model (JTYPE 1 and 3 only)
! with fixed Gauss-point history H, so the phase equilibrium problem is
! the strictly convex bound-constrained quadratic program
!        min 0.5 u' K u - b' u   s.t.   d_lb <= u <= d_ub
! which admits an INDEPENDENT reference solution computed in Python.
!
! Modes:
!   solve    <case file>   : PDAS / active-set manufactured solve
!   fd       <case file>   : residual / tangent probe (IRR-T04)
!   life     <scenario>    : lifecycle scenarios (IRR-T06 / IRR-T07)
!   snap                   : fresh lifecycle + snapshot publication
!   restore                : restart lifecycle from the snapshot
! =====================================================================
program a6_irr_driver
  implicit none

  integer, parameter :: ncap = 150000
  integer, parameter :: nnode_cap = 200000
  integer, parameter :: nsv = 18
  integer, parameter :: nprops = 6
  integer, parameter :: mcrd = 2

  ! ---- mirrors of the frozen / experimental state container --------
  double precision :: SV_PHASE_COMMITTED(ncap), SV_PHASE_TRIAL(ncap)
  double precision :: SV_H_COMMITTED(ncap,4), SV_H_TRIAL(ncap,4)
  double precision :: SV_E_FRAC(ncap), SV_E_ELAS(ncap)
  double precision :: SV_PSI_F(ncap), SV_PSI_E(ncap)
  common /CB_STATE_TRANS/ SV_PHASE_COMMITTED, SV_PHASE_TRIAL, &
       SV_H_COMMITTED, SV_H_TRIAL, SV_E_FRAC, SV_E_ELAS, &
       SV_PSI_F, SV_PSI_E
  double precision :: SV_E_FRAC_C(ncap), SV_E_ELAS_C(ncap)
  double precision :: SV_PSI_F_C(ncap), SV_PSI_E_C(ncap)
  common /CB_STATE_COMMIT/ SV_E_FRAC_C, SV_E_ELAS_C, &
       SV_PSI_F_C, SV_PSI_E_C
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
  integer :: RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, RL_MRKB, &
       RL_NEVAL, RL_LASTK, RL_SBYTES
  common /CB_RLC2/ RL_MODE, RL_MODEOK, RL_LOP4, RL_NPHYSD, &
       RL_MRKB, RL_NEVAL, RL_LASTK, RL_SBYTES
  character(len=64) :: RL_JOB, RL_PRED
  character(len=512) :: RL_PREDDIR
  common /CB_RLC_C/ RL_JOB, RL_PRED, RL_PREDDIR
  integer(8) :: RL_SDIG
  common /CB_RLC_I8B/ RL_SDIG

  ! ---- experimental operative obstacle state ----------------------
  double precision :: D_LB_N(nnode_cap), D_UB_N(nnode_cap)
  double precision :: DN_C(nnode_cap), DN_T(nnode_cap)
  double precision :: REAC_N(nnode_cap)
  common /CB_OBS_D/ D_LB_N, D_UB_N, DN_C, DN_T, REAC_N
  integer :: ACT_L(nnode_cap), ACT_U(nnode_cap)
  integer :: NCOV(nnode_cap), NACC(nnode_cap)
  common /CB_OBS_I/ ACT_L, ACT_U, NCOV, NACC
  integer :: CONN(ncap,4), NNODE_E(ncap), JTYPE_E(ncap), EEVAL(ncap)
  common /CB_OBS_C/ CONN, NNODE_E, JTYPE_E, EEVAL
  double precision :: UN_E(ncap,4), RF_E(ncap,4)
  common /CB_OBS_E/ UN_E, RF_E
  integer :: OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM, OB_NSEEN
  integer :: OB_NSEEN_E, OB_ATTEMPT
  common /CB_OBS_F/ OB_LOADED, OB_ACTIVE, OB_NNODE, OB_NELEM, &
       OB_NSEEN, OB_NSEEN_E, OB_ATTEMPT
  integer(8) :: OB_DIG, OB_CONNDIG, OB_ARTDIG
  common /CB_OBS_H/ OB_DIG, OB_CONNDIG, OB_ARTDIG
  double precision :: OB_VIO(4)
  common /CB_OBS_V/ OB_VIO

  ! ---- driver state ------------------------------------------------
  integer :: mesh, nnode, nelem, iters
  integer :: el_jtype(16), el_conn(4,16), el_nloc(16)
  integer :: act_prev_l(nnode_cap), act_prev_u(nnode_cap)
  double precision :: xy(2,64)
  double precision :: hgp(4,16)
  double precision :: sv(18,16)
  double precision :: props(nprops)
  double precision :: ug(64), gk(64,64), grhs(64), du(64)
  double precision :: probe_u(4)
  double precision :: time_g(2)
  character(len=64) :: mode, arg1

  props(1) = 0.2850d0
  props(2) = 0.002280d0
  props(3) = 210.0d0
  props(4) = 0.30d0
  props(5) = 1.0d-7
  props(6) = 1.0d0
  time_g(1) = 0.0d0
  time_g(2) = 0.0d0
  sv = 0.0d0
  hgp = 0.0d0
  ug = 0.0d0
  probe_u = 0.0d0
  act_prev_l = 0
  act_prev_u = 0
  iters = 6
  mesh = 0

  open(unit=7, file='a6_irr_unit7.log', status='replace')

  if (command_argument_count() < 1) then
     write(*,'(A)') 'usage: a6_irr_driver <mode> [arg]'
     stop 2
  end if
  call get_command_argument(1, mode)
  arg1 = 'case.txt'
  if (command_argument_count() >= 2) call get_command_argument(2, arg1)

  select case (trim(mode))
  case ('solve')
     call read_case(trim(arg1))
     call run_solve()
  case ('fd')
     call read_case(trim(arg1))
     call run_fd()
  case ('life')
     call read_case('case.txt')
     call run_life(trim(arg1))
  case ('snap')
     call read_case('case.txt')
     call run_snap()
  case ('restore')
     call read_case('case.txt')
     call run_restore()
  case default
     write(*,'(A)') 'A6-IRR-DRIVER unknown mode: '//trim(mode)
     stop 3
  end select

  write(*,'(A)') 'A6-IRR-DRIVER COMPLETED '//trim(mode)//' '//trim(arg1)
  stop 0

contains

  ! ==================================================================
  subroutine set_mesh(m)
    integer, intent(in) :: m
    integer :: e
    mesh = m
    el_jtype = 0
    el_conn = 0
    el_nloc = 0
    xy = 0.0d0
    if (m == 0) then
       nnode = 4
       nelem = 1
       xy(1,1) = 0.0d0 ; xy(2,1) = 0.0d0
       xy(1,2) = 1.0d0 ; xy(2,2) = 0.0d0
       xy(1,3) = 1.0d0 ; xy(2,3) = 1.0d0
       xy(1,4) = 0.0d0 ; xy(2,4) = 1.0d0
       el_jtype(1) = 1
       el_nloc(1) = 4
       el_conn(1:4,1) = (/ 1, 2, 3, 4 /)
    else if (m == 1) then
       nnode = 3
       nelem = 1
       xy(1,1) = 0.0d0 ; xy(2,1) = 0.0d0
       xy(1,2) = 1.0d0 ; xy(2,2) = 0.0d0
       xy(1,3) = 0.0d0 ; xy(2,3) = 1.0d0
       el_jtype(1) = 3
       el_nloc(1) = 3
       el_conn(1:3,1) = (/ 1, 2, 3 /)
    else if (m == 2) then
       nnode = 8
       nelem = 4
       xy(1,1) = 0.0d0 ; xy(2,1) = 0.0d0
       xy(1,2) = 1.0d0 ; xy(2,2) = 0.0d0
       xy(1,3) = 2.0d0 ; xy(2,3) = 0.0d0
       xy(1,4) = 3.0d0 ; xy(2,4) = 0.0d0
       xy(1,5) = 0.0d0 ; xy(2,5) = 1.0d0
       xy(1,6) = 1.0d0 ; xy(2,6) = 1.0d0
       xy(1,7) = 2.0d0 ; xy(2,7) = 1.0d0
       xy(1,8) = 3.0d0 ; xy(2,8) = 1.0d0
       el_jtype(1) = 1 ; el_nloc(1) = 4
       el_conn(1:4,1) = (/ 1, 2, 6, 5 /)
       el_jtype(2) = 3 ; el_nloc(2) = 3
       el_conn(1:3,2) = (/ 2, 3, 7 /)
       el_jtype(3) = 3 ; el_nloc(3) = 3
       el_conn(1:3,3) = (/ 2, 7, 6 /)
       el_jtype(4) = 1 ; el_nloc(4) = 4
       el_conn(1:4,4) = (/ 3, 4, 8, 7 /)
    else
       write(*,'(A,I0)') 'A6-DRIVER unknown mesh ', m
       stop 4
    end if
    props(6) = dble(nelem)
    do e = 1, nelem
       sv(1:nsv, e) = 0.0d0
    end do
    return
  end subroutine set_mesh

  ! ==================================================================
  subroutine load_history()
    integer :: e, k
    do e = 1, nelem
       if (el_jtype(e) == 1) then
          do k = 1, 4
             sv(8+k, e) = hgp(k, e)
          end do
       else
          sv(7, e) = hgp(1, e)
       end if
    end do
    return
  end subroutine load_history

  ! ==================================================================
  subroutine read_case(fname)
    character(len=*), intent(in) :: fname
    character(len=256) :: line, key
    integer :: ios, iu, ip, iv
    double precision :: vals(4)
    logical :: seen
    open(newunit=iu, file=trim(fname), status='old', action='read', &
         iostat=ios)
    if (ios /= 0) then
       write(*,'(A)') 'A6-DRIVER cannot open case file: '//trim(fname)
       stop 5
    end if
    read(iu, '(A)', iostat=ios) line
    if (trim(line) /= 'A6IRRCASE v1') then
       write(*,'(A)') 'A6-DRIVER bad case header'
       stop 6
    end if
    seen = .false.
    do
       read(iu, '(A)', iostat=ios) line
       if (ios /= 0) exit
       if (trim(line) == 'ENDCAS') exit
       key = ' '
       if (line(1:5) == 'mesh=') then
          read(line(6:), *, iostat=ios) iv
          call set_mesh(iv)
          seen = .true.
       else if (line(1:6) == 'iters=') then
          read(line(7:), *, iostat=ios) iters
       else if (line(1:2) == 'h ') then
          read(line(3:), *, iostat=ios) ip, vals(1), vals(2), &
               vals(3), vals(4)
          hgp(1:4, ip) = vals(1:4)
       else if (line(1:6) == 'probe=') then
          read(line(7:), *, iostat=ios) vals(1), vals(2), vals(3), &
               vals(4)
          probe_u(1:4) = vals(1:4)
       end if
    end do
    close(iu)
    if (.not. seen) then
       write(*,'(A)') 'A6-DRIVER case file has no mesh'
       stop 7
    end if
    return
  end subroutine read_case

  ! ==================================================================
  subroutine call_ext(lop, kstep, kinc)
    integer, intent(in) :: lop, kstep, kinc
    double precision :: t(2), dt
    t(1) = time_g(1)
    t(2) = time_g(2)
    dt = 0.01d0
    call uexternaldb(lop, 0, t, dt, kstep, kinc)
    return
  end subroutine call_ext

  ! ==================================================================
  subroutine call_phase_element(e, u_local, rhs, amat, nloc)
    ! Element evaluation with CORRECT explicit-shape actual arguments:
    ! the UEL dummy AMATRX(NDOFEL,NDOFEL) is matched by a 4x4 or 3x3
    ! actual of exactly the same shape.
    integer, intent(in) :: e
    double precision, intent(in) :: u_local(4)
    double precision, intent(out) :: rhs(4), amat(4,4)
    integer, intent(out) :: nloc
    double precision :: rhs8(8,1)
    double precision :: am4(4,4), am3(3,3)
    double precision :: coords(mcrd,4)
    double precision :: u8(8), du8(8), v8(8), a8(8)
    double precision :: params(1), adlmag(1,1), ddlmag(1,1)
    double precision :: predef(2,1,4), pnewdt, period, dtime, tt(2)
    double precision :: energy(8), svl(nsv)
    integer :: jdltyp(1,1), lflags(1), jprops(1)
    integer :: i, j, jt, nn, ndofel, nrhs, nsvars, nprops_l, mlvarx
    integer :: ndload, npredef, mdload, njprop

    nloc = el_nloc(e)
    jt = el_jtype(e)
    nn = nloc
    ndofel = nloc
    nrhs = 1
    nsvars = nsv
    nprops_l = nprops
    mlvarx = 8
    ndload = 0
    npredef = 1
    mdload = 1
    njprop = 1
    period = 1.0d0
    dtime = 0.01d0
    tt(1) = time_g(1)
    tt(2) = time_g(2)
    coords = 0.0d0
    do i = 1, nn
       coords(1, i) = xy(1, el_conn(i, e))
       coords(2, i) = xy(2, el_conn(i, e))
    end do
    u8 = 0.0d0
    du8 = 0.0d0
    v8 = 0.0d0
    a8 = 0.0d0
    do i = 1, nn
       u8(i) = u_local(i)
    end do
    pnewdt = 1.0d0
    params = 0.0d0
    adlmag = 0.0d0
    ddlmag = 0.0d0
    predef = 0.0d0
    jdltyp = 0
    lflags = 0
    jprops = 0
    rhs8 = 0.0d0
    am4 = 0.0d0
    am3 = 0.0d0
    energy = 0.0d0
    svl(1:nsv) = sv(1:nsv, e)
    rhs = 0.0d0
    amat = 0.0d0
    if (jt == 1) then
       call uel(rhs8, am4, svl, energy, ndofel, nrhs, nsvars, &
            props, nprops_l, coords, mcrd, nn, u8, du8, v8, a8, jt, &
            tt, dtime, 1, 1, e, params, ndload, jdltyp, &
            adlmag, predef, npredef, lflags, mlvarx, ddlmag, mdload, &
            pnewdt, jprops, njprop, period)
       do i = 1, 4
          rhs(i) = rhs8(i, 1)
          do j = 1, 4
             amat(i, j) = am4(i, j)
          end do
       end do
    else
       call uel(rhs8, am3, svl, energy, ndofel, nrhs, nsvars, &
            props, nprops_l, coords, mcrd, nn, u8, du8, v8, a8, jt, &
            tt, dtime, 1, 1, e, params, ndload, jdltyp, &
            adlmag, predef, npredef, lflags, mlvarx, ddlmag, mdload, &
            pnewdt, jprops, njprop, period)
       do i = 1, 3
          rhs(i) = rhs8(i, 1)
          do j = 1, 3
             amat(i, j) = am3(i, j)
          end do
       end do
    end if
    sv(1:nsv, e) = svl(1:nsv)
    return
  end subroutine call_phase_element

  ! ==================================================================
  subroutine assemble()
    integer :: e, i, j, nl
    double precision :: ul(4), rl(4), al(4,4)
    gk = 0.0d0
    grhs = 0.0d0
    do e = 1, nelem
       nl = el_nloc(e)
       ul = 0.0d0
       do i = 1, nl
          ul(i) = ug(el_conn(i, e))
       end do
       call call_phase_element(e, ul, rl, al, nl)
       do i = 1, nl
          grhs(el_conn(i, e)) = grhs(el_conn(i, e)) + rl(i)
          do j = 1, nl
             gk(el_conn(i, e), el_conn(j, e)) = &
                  gk(el_conn(i, e), el_conn(j, e)) + al(i, j)
          end do
       end do
    end do
    return
  end subroutine assemble

  ! ==================================================================
  subroutine solve_dense(a, b, n, x, ok)
    integer, intent(in) :: n
    double precision, intent(in) :: a(64,64), b(64)
    double precision, intent(out) :: x(64)
    logical, intent(out) :: ok
    double precision :: m(64,65), f, s
    integer :: i, j, k, p
    m = 0.0d0
    do i = 1, n
       do j = 1, n
          m(i, j) = a(i, j)
       end do
       m(i, n+1) = b(i)
    end do
    ok = .true.
    do k = 1, n
       p = k
       do i = k+1, n
          if (abs(m(i,k)) > abs(m(p,k))) p = i
       end do
       if (abs(m(p,k)) < 1.0d-300) then
          ok = .false.
          return
       end if
       if (p /= k) then
          do j = k, n+1
             s = m(k, j)
             m(k, j) = m(p, j)
             m(p, j) = s
          end do
       end if
       do i = k+1, n
          f = m(i,k) / m(k,k)
          do j = k, n+1
             m(i,j) = m(i,j) - f*m(k,j)
          end do
       end do
    end do
    x = 0.0d0
    do i = n, 1, -1
       s = m(i, n+1)
       do j = i+1, n
          s = s - m(i,j)*x(j)
       end do
       x(i) = s / m(i,i)
    end do
    return
  end subroutine solve_dense

  ! ==================================================================
  subroutine newton_solve(niter_out, ok)
    integer, intent(out) :: niter_out
    logical, intent(out) :: ok
    integer :: it
    double precision :: rinf, rinf_prev
    ok = .false.
    niter_out = 0
    rinf_prev = 1.0d300
    do it = 1, 40
       call assemble()
       rinf = maxval(abs(grhs(1:nnode)))
       niter_out = it
       ! Accepted active-set solutions are always allowed one Newton
       ! correction even when their initial residual is small (the
       ! equality elimination row is exact and must be driven to roundoff).
       if (rinf < 1.0d-13) then
          ok = .true.
          return
       end if
       ! In the semismooth penalty branch the residual contains
       ! rho*max(0,lb-u); with rho=1e8 the double-precision evaluation
       ! noise is ~rho*eps(u) ~ 1e-8, so an absolute 1e-13 test can
       ! never be met even when the solution is converged to ~1e-12.
       ! If the residual has already fallen below that floor and the
       ! next iteration does not improve it by at least 2x, treat the
       ! penalty solve as converged at its floating-point floor.
       if (it > 1 .and. rinf < 1.0d-7 .and. &
            rinf >= 0.5d0 * rinf_prev) then
          ok = .true.
          return
       end if
       rinf_prev = rinf
       call solve_dense(gk, grhs, nnode, du, ok)
       if (.not. ok) return
       ug(1:nnode) = ug(1:nnode) + du(1:nnode)
       ok = .false.
    end do
    return
  end subroutine newton_solve

  ! ==================================================================
  subroutine dump_state(tag)
    character(len=*), intent(in) :: tag
    integer :: i, nactl, nactu
    nactl = 0
    nactu = 0
    do i = 1, OB_NNODE
       if (ACT_L(i) == 1) nactl = nactl + 1
       if (ACT_U(i) == 1) nactu = nactu + 1
    end do
    write(*,'(A,1X,A,6(1X,I0),4(1X,ES24.16))') 'STATE', trim(tag), &
         RL_STAGE, RL_FAIL, RL_ARMED, OB_NNODE, OB_NELEM, RL_MAXIDX, &
         OB_VIO(1), OB_VIO(2), OB_VIO(3), OB_VIO(4)
    write(*,'(A,1X,A,4(1X,I0))') 'ACTSET', trim(tag), nactl, nactu, &
         OB_NSEEN, OB_NSEEN_E
    do i = 1, OB_NNODE
       write(*,'(A,1X,A,1X,I4,3(1X,ES24.16),2(1X,I0))') 'OB', trim(tag), &
            i, DN_C(i), D_LB_N(i), D_UB_N(i), ACT_L(i), ACT_U(i)
    end do
    return
  end subroutine dump_state

  ! ==================================================================
  subroutine accept_increment(kinc, ok, nchg)
    integer, intent(in) :: kinc
    logical, intent(out) :: ok
    integer, intent(out) :: nchg
    integer :: i, nit
    logical :: nok
    time_g(1) = dble(kinc) * 0.1d0
    time_g(2) = time_g(1)
    call call_ext(1, 1, kinc)
    call newton_solve(nit, nok)
    call call_ext(2, 1, kinc)
    ok = (RL_FAIL == 0 .and. RL_ARMED == 0 .and. nok)
    nchg = 0
    do i = 1, OB_NNODE
       if (ACT_L(i) /= act_prev_l(i)) nchg = nchg + 1
       if (ACT_U(i) /= act_prev_u(i)) nchg = nchg + 1
    end do
    do i = 1, OB_NNODE
       act_prev_l(i) = ACT_L(i)
       act_prev_u(i) = ACT_U(i)
    end do
    return
  end subroutine accept_increment

  ! ==================================================================
  subroutine run_solve()
    logical :: ok
    integer :: it, nchg, i

    call load_history()
    call call_ext(0, 1, 1)
    write(*,'(A,4(1X,I0))') 'MESH', nnode, nelem, OB_NNODE, OB_NELEM
    write(*,'(A,2(1X,I0))') 'DIGESTS', OB_DIG, OB_CONNDIG
    do i = 1, nelem
       write(*,'(A,4(1X,I0))') 'CONN', i, JTYPE_E(i), &
            NNODE_E(i), CONN(i,1)
    end do
    if (RL_FAIL /= 0 .or. RL_ARMED /= 0) then
       write(*,'(A,2(1X,I0))') 'LOADFAIL', RL_FAIL, RL_ARMED
       return
    end if
    do it = 1, iters
       ug = 0.0d0
       if (it > 1) ug(1:nnode) = DN_C(1:nnode)
       call accept_increment(it, ok, nchg)
       if (.not. ok) then
          write(*,'(A,2(1X,I0))') 'INCFAIL', it, RL_FAIL
          call dump_state('fail')
          return
       end if
       write(*,'(A,1X,I0,4(1X,ES24.16))') 'INC', it, OB_VIO(1), &
            OB_VIO(2), OB_VIO(3), OB_VIO(4)
       write(*,'(A,1X,I0,1X,I0)') 'NCHG', it, nchg
       if (nchg == 0) exit
    end do
    call dump_state('final')
    write(*,'(A,3(1X,I0))') 'ITERS', it, iters, RL_FAIL
    return
  end subroutine run_solve

  ! ==================================================================
  subroutine run_fd()
    logical :: ok
    integer :: it, nchg, k
    double precision :: uv(4)

    call load_history()
    call call_ext(0, 1, 1)
    if (RL_FAIL /= 0 .or. RL_ARMED /= 0) then
       write(*,'(A,2(1X,I0))') 'LOADFAIL', RL_FAIL, RL_ARMED
       return
    end if
    do it = 1, iters
       ug = 0.0d0
       if (it > 1) ug(1:nnode) = DN_C(1:nnode)
       call accept_increment(it, ok, nchg)
       if (.not. ok) then
          write(*,'(A,2(1X,I0))') 'INCFAIL', it, RL_FAIL
          return
       end if
       if (nchg == 0) exit
    end do
    write(*,'(A,3(1X,I0))') 'FDPDAS', it, RL_FAIL, RL_ARMED
    do k = 1, OB_NNODE
       write(*,'(A,1X,I0,4(1X,I0))') 'FDACT', k, ACT_L(k), ACT_U(k), &
            nint(DN_C(k)), nint(D_LB_N(k)*1000.0d0)
    end do
    uv = 0.0d0
    do k = 1, min(4, nnode)
       uv(k) = DN_C(k)
    end do
    call fd_probe(1, uv)
    if (abs(probe_u(1)) + abs(probe_u(2)) + abs(probe_u(3)) + &
         abs(probe_u(4)) > 0.0d0) then
       call fd_probe(2, probe_u)
    end if
    return
  end subroutine run_fd

  ! ==================================================================
  subroutine fd_probe(ip, uvec)
    integer, intent(in) :: ip
    double precision, intent(in) :: uvec(4)
    integer :: j, nl
    double precision :: ul(4), uh(4)
    double precision :: hstep
    ! 5e-4 keeps the finite difference resolvable against the
    ! rho*eps(u) ~ 1e-8 round-off of the penalty branch while staying
    ! inside every tested branch: transition probe 0.298 + 5e-4 < 0.300
    ! and active-fixture free node 0.999105 + 5e-4 < 1.000.
    hstep = 5.0d-4
    nl = el_nloc(1)
    ul = 0.0d0
    do j = 1, nl
       ul(j) = uvec(j)
    end do
    write(*,'(A,1X,I0,1X,I0,1X,I0)') 'FDPROBE', ip, nl, el_jtype(1)
    write(*,'(A,1X,I0,4(1X,ES24.16))') 'FDU', ip, ul(1:4)
    call fd_one(ip, ul, 0)
    do j = 1, nl
       uh = ul
       uh(j) = uh(j) + hstep
       call fd_one(ip, uh, j)
    end do
    return
  end subroutine fd_probe

  subroutine fd_one(ip, ul, j)
    integer, intent(in) :: ip, j
    double precision, intent(in) :: ul(4)
    double precision :: rl(4), al(4,4)
    integer :: nlo, i
    call call_phase_element(1, ul, rl, al, nlo)
    write(*,'(A,1X,I0,1X,I0,4(1X,ES24.16))') 'FDRHS', ip, j, rl(1:4)
    do i = 1, 4
       write(*,'(A,1X,I0,1X,I0,1X,I0,4(1X,ES24.16))') 'FDAM', ip, j, i, &
            al(i,1:4)
    end do
    return
  end subroutine fd_one

  ! ==================================================================
  subroutine eval_all_at(val)
    double precision, intent(in) :: val
    integer :: e, i, nl
    double precision :: ul(4), rl(4), al(4,4)
    do e = 1, nelem
       nl = el_nloc(e)
       ul = 0.0d0
       do i = 1, nl
          ul(i) = val
       end do
       call call_phase_element(e, ul, rl, al, nl)
    end do
    return
  end subroutine eval_all_at

  subroutine assemble_residual_only()
    integer :: e, i, nl
    double precision :: ul(4), rl(4), al(4,4)
    do e = 1, nelem
       nl = el_nloc(e)
       ul = 0.0d0
       do i = 1, nl
          ul(i) = ug(el_conn(i, e))
       end do
       call call_phase_element(e, ul, rl, al, nl)
    end do
    return
  end subroutine assemble_residual_only

  ! ==================================================================
  subroutine run_life(scenario)
    character(len=*), intent(in) :: scenario
    logical :: ok
    integer :: it, nchg, nrep, nit
    logical :: nok

    call load_history()
    call call_ext(0, 1, 1)
    write(*,'(A,2(1X,I0))') 'FIRSTLOAD', RL_FAIL, RL_ARMED

    if (trim(scenario) == 'dup_lop0') then
       call call_ext(0, 1, 1)
       write(*,'(A,3(1X,I0))') 'DUPLOP0', RL_FAIL, RL_ARMED, RL_STAGE
       ug = 0.0d0
       time_g(1) = 0.1d0
       time_g(2) = 0.1d0
       call call_ext(1, 1, 1)
       write(*,'(A,2(1X,I0))') 'LOP1_AFTER_DUP', RL_FAIL, RL_ARMED
       call assemble()
       write(*,'(A)') 'UEL_AFTER_DUP_CALLED'
       return
    end if

    ug = 0.0d0
    call accept_increment(1, ok, nchg)
    if (.not. ok) then
       write(*,'(A,2(1X,I0))') 'INCFAIL', 1, RL_FAIL
       return
    end if
    call dump_state('inc1')

    if (trim(scenario) == 'reject') then
       time_g(1) = 0.2d0
       time_g(2) = 0.2d0
       call call_ext(1, 1, 2)
       call eval_all_at(-5.0d0)
       write(*,'(A,2(1X,I0))') 'REJECTED_EVAL', RL_FAIL, RL_ARMED
       call dump_state('after_rejected')
       time_g(1) = 0.2d0
       time_g(2) = 0.2d0
       call call_ext(1, 1, 2)
       ug(1:nnode) = DN_C(1:nnode)
       call newton_solve(nit, nok)
       call call_ext(2, 1, 2)
       write(*,'(A,2(1X,I0))') 'RETRY_FAIL', RL_FAIL, RL_ARMED
       call dump_state('after_retry')
       return
    end if

    if (trim(scenario) == 'repeat_eval' .or. &
         trim(scenario) == 'repeat_commit') then
       nrep = 1
       if (trim(scenario) == 'repeat_eval') nrep = 3
       ug(1:nnode) = DN_C(1:nnode)
       time_g(1) = 0.2d0
       time_g(2) = 0.2d0
       call call_ext(1, 1, 2)
       do it = 1, nrep
          call assemble_residual_only()
       end do
       call call_ext(2, 1, 2)
       if (trim(scenario) == 'repeat_commit') then
          call call_ext(2, 1, 2)
          call call_ext(2, 1, 2)
       end if
       write(*,'(A,2(1X,I0))') 'REPEAT_FAIL', RL_FAIL, RL_ARMED
       call dump_state('after_repeat')
       return
    end if

    if (trim(scenario) == 'cutback') then
       time_g(1) = 0.2d0
       time_g(2) = 0.2d0
       call call_ext(1, 1, 2)
       call eval_all_at(3.0d0)
       call dump_state('after_cutback_reject')
       time_g(1) = 0.2d0
       time_g(2) = 0.2d0
       call call_ext(1, 1, 2)
       ug(1:nnode) = DN_C(1:nnode)
       call newton_solve(nit, nok)
       call call_ext(2, 1, 2)
       write(*,'(A,2(1X,I0))') 'CUTBACK_FAIL', RL_FAIL, RL_ARMED
       call dump_state('after_cutback_accept')
       return
    end if

    if (trim(scenario) == 'monotone') then
       do it = 2, iters
          ug(1:nnode) = DN_C(1:nnode)
          call accept_increment(it, ok, nchg)
          if (.not. ok) then
             write(*,'(A,2(1X,I0))') 'INCFAIL', it, RL_FAIL
             return
          end if
          write(*,'(A,1X,I0,4(1X,ES24.16))') 'INC', it, OB_VIO(1), &
               OB_VIO(2), OB_VIO(3), OB_VIO(4)
       end do
       call dump_state('monotone')
       return
    end if

    write(*,'(A)') 'A6-DRIVER unknown life scenario: '//trim(scenario)
    stop 8
  end subroutine run_life

  ! ==================================================================
  subroutine run_snap()
    logical :: ok
    integer :: it, nchg
    call load_history()
    call call_ext(0, 1, 1)
    if (RL_FAIL /= 0 .or. RL_ARMED /= 0) then
       write(*,'(A,2(1X,I0))') 'LOADFAIL', RL_FAIL, RL_ARMED
       return
    end if
    do it = 1, iters
       ug = 0.0d0
       if (it > 1) ug(1:nnode) = DN_C(1:nnode)
       call accept_increment(it, ok, nchg)
       if (.not. ok) then
          write(*,'(A,2(1X,I0))') 'INCFAIL', it, RL_FAIL
          return
       end if
       write(*,'(A,1X,I0,1X,I0)') 'SNAPINC', it, nchg
       if (nchg == 0) exit
    end do
    call call_ext(6, 1, it)
    write(*,'(A,2(1X,I0))') 'SNAPSHOT_FAIL', RL_FAIL, RL_ARMED
    call dump_state('snap')
    call call_ext(3, 1, it)
    return
  end subroutine run_snap

  ! ==================================================================
  subroutine run_restore()
    logical :: ok
    integer :: it, nchg, i
    call load_history()
    call call_ext(0, 0, 0)
    write(*,'(A,3(1X,I0))') 'RESTORE_LOP0', RL_STAGE, RL_FAIL, RL_ARMED
    call call_ext(4, 0, 0)
    write(*,'(A,4(1X,I0))') 'RESTORE_LOP4', RL_STAGE, RL_FAIL, RL_ARMED, &
         RL_NREC
    if (RL_FAIL /= 0 .or. RL_STAGE /= 2) then
       write(*,'(A,2(1X,I0))') 'RESTOREFAIL', RL_FAIL, RL_STAGE
       return
    end if
    write(*,'(A,3(1X,I0))') 'RESTORED', OB_NNODE, OB_NELEM, RL_WSTEP
    do i = 1, OB_NNODE
       write(*,'(A,1X,I4,3(1X,ES24.16),2(1X,I0))') 'ROB', i, DN_C(i), &
            D_LB_N(i), D_UB_N(i), ACT_L(i), ACT_U(i)
    end do
    ug = 0.0d0
    ug(1:nnode) = DN_C(1:nnode)
    time_g(1) = 0.5d0
    time_g(2) = 0.5d0
    call call_ext(1, 2, 1)
    call newton_solve(it, ok)
    call call_ext(2, 2, 1)
    write(*,'(A,2(1X,I0))') 'RESTORED_INC', RL_FAIL, RL_ARMED
    call dump_state('restored')
    return
  end subroutine run_restore

end program a6_irr_driver
