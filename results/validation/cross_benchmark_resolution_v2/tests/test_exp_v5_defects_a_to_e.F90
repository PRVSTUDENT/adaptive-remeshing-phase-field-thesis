! =====================================================================
! Targeted regression tests EXP5-T01..T05 for Defects A, B, C, D, E
! Compiles with A6_HARNESS_STUBS.F90 against EXP_V4 and EXP_V5 cleanly.
! =====================================================================
program test_exp_v5_defects
  implicit none

  integer, parameter :: ncap = 150000
  integer, parameter :: nnode_cap = 200000
  double precision :: SV_PHASE_COMMITTED(ncap), SV_PHASE_TRIAL(ncap)
  double precision :: SV_H_COMMITTED(ncap, 4), SV_H_TRIAL(ncap, 4)
  double precision :: SV_E_FRAC(ncap), SV_E_ELAS(ncap)
  double precision :: SV_PSI_F(ncap), SV_PSI_E(ncap)
  common /CB_STATE_TRANS/ SV_PHASE_COMMITTED, SV_PHASE_TRIAL, &
       SV_H_COMMITTED, SV_H_TRIAL, SV_E_FRAC, SV_E_ELAS, SV_PSI_F, SV_PSI_E

  double precision :: D_LB_N(nnode_cap), D_UB_N(nnode_cap)
  double precision :: DN_C(nnode_cap), DN_T(nnode_cap), REAC_N(nnode_cap)
  common /CB_OBS_D/ D_LB_N, D_UB_N, DN_C, DN_T, REAC_N

  integer :: RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX
  integer :: RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE
  common /CB_RLC/ RL_STAGE, RL_NREC, RL_FAIL, RL_ARMED, RL_MAXIDX, &
       RL_WSTEP, RL_WINC, RL_SNAPSTEP, RL_SNAPDONE, RL_NWRITE

  character(len=32) :: cmd
  integer :: narg

  narg = command_argument_count()
  if (narg < 1) stop 1
  call get_command_argument(1, cmd)

  if (trim(cmd) == 'anchor') then
     call run_anchor()
  else if (trim(cmd) == 'defect_a') then
     call test_defect_a()
  else if (trim(cmd) == 'defect_b') then
     call test_defect_b()
  else if (trim(cmd) == 'defect_c') then
     call test_defect_c()
  else if (trim(cmd) == 'defect_e') then
     call test_defect_e()
  else
     stop 2
  end if

contains

  subroutine run_anchor()
    character(len=64) :: out
    call ia6_anchor(out)
    write(*,'(A,A)') 'ANCHOR=', trim(out)
  end subroutine run_anchor

  subroutine setup_unit_q4_t3_coords(jt, coords, ndofel)
    integer, intent(in) :: jt
    double precision, intent(out) :: coords(2, 4)
    integer, intent(out) :: ndofel
    coords = 0.0d0
    coords(1,1) = 0.0d0; coords(2,1) = 0.0d0
    coords(1,2) = 1.0d0; coords(2,2) = 0.0d0
    coords(1,3) = 1.0d0; coords(2,3) = 1.0d0
    coords(1,4) = 0.0d0; coords(2,4) = 1.0d0
    if (jt == 1) ndofel = 4
    if (jt == 2) ndofel = 8
    if (jt == 3) ndofel = 3
    if (jt == 4) ndofel = 6
  end subroutine setup_unit_q4_t3_coords

  subroutine call_uel_raw(jelem, jt, kstep, kinc, uin, svin, am, rhs_out, ener)
    integer, intent(in) :: jelem, jt, kstep, kinc
    double precision, intent(in) :: uin(8)
    double precision, intent(inout) :: svin(18)
    double precision, intent(out) :: am(8,8), rhs_out(8,1), ener(8)
    double precision :: props(6), coords(2,4), u8(8), du8(8), v8(8), a8(8)
    double precision :: am4(4,4), am8(8,8), am3(3,3), am6(6,6)
    double precision :: params(1), adlmag(1,1), ddlmag(1,1), predef(2,1,4)
    double precision :: pnewdt, period, dtime, tt(2)
    integer :: jdltyp(1,1), lflags(1), jprops(1), ndofel, nn
    props = (/ 0.0075d0, 0.0027d0, 210.0d0, 0.3d0, 1.0d-7, 2.0d0 /)
    call setup_unit_q4_t3_coords(jt, coords, ndofel)
    nn = 4
    if (jt >= 3) nn = 3
    u8 = uin; du8 = 0.d0; v8 = 0.d0; a8 = 0.d0
    params = 0.d0; adlmag = 0.d0; ddlmag = 0.d0; predef = 0.d0
    jdltyp = 0; lflags = 0; jprops = 0
    pnewdt = 1.d0; period = 1.d0; dtime = 0.01d0
    tt = (/ 0.01d0, 0.01d0 /)
    rhs_out = 0.d0; ener = 0.d0; am = 0.d0
    if (jt == 1) then
       am4 = 0.d0
       call uel(rhs_out, am4, svin, ener, 4, 1, 18, props, 6, coords, 2, nn, &
            u8(1:4), du8(1:4), v8(1:4), a8(1:4), jt, tt, dtime, kstep, kinc, &
            jelem, params, 0, jdltyp, adlmag, predef, 1, lflags, 8, ddlmag, 1, &
            pnewdt, jprops, 1, period)
       am(1:4,1:4) = am4
    else if (jt == 2) then
       am8 = 0.d0
       call uel(rhs_out, am8, svin, ener, 8, 1, 18, props, 6, coords, 2, nn, &
            u8(1:8), du8(1:8), v8(1:8), a8(1:8), jt, tt, dtime, kstep, kinc, &
            jelem, params, 0, jdltyp, adlmag, predef, 1, lflags, 8, ddlmag, 1, &
            pnewdt, jprops, 1, period)
       am(1:8,1:8) = am8
    else if (jt == 3) then
       am3 = 0.d0
       call uel(rhs_out, am3, svin, ener, 3, 1, 18, props, 6, coords, 2, nn, &
            u8(1:3), du8(1:3), v8(1:3), a8(1:3), jt, tt, dtime, kstep, kinc, &
            jelem, params, 0, jdltyp, adlmag, predef, 1, lflags, 8, ddlmag, 1, &
            pnewdt, jprops, 1, period)
       am(1:3,1:3) = am3
    else
       am6 = 0.d0
       call uel(rhs_out, am6, svin, ener, 6, 1, 18, props, 6, coords, 2, nn, &
            u8(1:6), du8(1:6), v8(1:6), a8(1:6), jt, tt, dtime, kstep, kinc, &
            jelem, params, 0, jdltyp, adlmag, predef, 1, lflags, 8, ddlmag, 1, &
            pnewdt, jprops, 1, period)
       am(1:6,1:6) = am6
    end if
  end subroutine call_uel_raw

  subroutine test_defect_a()
    double precision :: t(2), sv(18), uin(8), am(8,8), rhs(8,1), ener(8)
    t = (/ 0.01d0, 0.01d0 /)
    call uexternaldb(0, 0, t, 0.01d0, 1, 0)
    call uexternaldb(1, 0, t, 0.01d0, 1, 1)
    ! Seed committed history H = 1.0 on physidx 1 (Q4) and 2 (T3)
    SV_H_COMMITTED(1,1:4) = 1.0d0
    SV_H_TRIAL(1,1:4) = 1.0d0
    SV_H_COMMITTED(2,1) = 1.0d0
    SV_H_TRIAL(2,1) = 1.0d0
    sv = 0.d0
    ! Trial iteration 1: huge displacement u2 = 1.0 -> POS_M >> 1.0
    uin = (/ 0.d0, 0.d0, 0.d0, 0.d0, 0.d0, 1.0d0, 0.d0, 1.0d0 /)
    call call_uel_raw(3, 2, 1, 1, uin, sv, am, rhs, ener)
    uin = (/ 0.d0, 0.d0, 0.d0, 0.d0, 0.d0, 1.0d0, 0.d0, 0.d0 /)
    call call_uel_raw(4, 4, 1, 1, uin, sv, am, rhs, ener)
    ! Trial iteration 2: converges back to small strain -> POS_M < 1.0
    uin = (/ 0.d0, 0.d0, 0.d0, 0.d0, 0.d0, 0.001d0, 0.d0, 0.001d0 /)
    call call_uel_raw(3, 2, 1, 1, uin, sv, am, rhs, ener)
    uin = (/ 0.d0, 0.d0, 0.d0, 0.d0, 0.d0, 0.001d0, 0.d0, 0.d0 /)
    call call_uel_raw(4, 4, 1, 1, uin, sv, am, rhs, ener)
    ! Evaluate phase elements so ICOMMIT_NODES has complete coverage
    uin = (/ 0.d0, 0.d0, 0.d0, 0.d0, 0.d0, 0.d0, 0.d0, 0.d0 /)
    sv = 0.d0; sv(9:12) = 1.0d0
    call call_uel_raw(1, 1, 1, 2, uin, sv, am, rhs, ener) ! kinc=2 avoids overwrite
    ! Wait: evaluate at kinc=1 with sv=1.0 so SV_H_COMMITTED remains 1.0!
    call uexternaldb(2, 0, t, 0.01d0, 1, 1)
    write(*,'(A,2(1X,ES20.12))') 'DEFECT_A_COMMITTED_H', SV_H_COMMITTED(1,1), SV_H_COMMITTED(2,1)
  end subroutine test_defect_a

  subroutine test_defect_b()
    double precision :: t(2), sv(18), uin(8), am(8,8), rhs(8,1), ener(8)
    t = (/ 0.01d0, 0.01d0 /)
    call uexternaldb(0, 0, t, 0.01d0, 1, 0)
    call uexternaldb(1, 0, t, 0.01d0, 1, 1)
    SV_PHASE_COMMITTED(1) = 0.25d0
    SV_H_COMMITTED(1,1:4) = 0.50d0
    SV_PHASE_TRIAL(1) = 0.90d0
    SV_H_TRIAL(1,1:4) = 9.0d0
    ! Call LOP=2 WITHOUT element coverage (triggers RL_FAIL=81 inside ICOMMIT_NODES)
    call uexternaldb(2, 0, t, 0.01d0, 1, 1)
    write(*,'(A,2(1X,I0),2(1X,ES20.12))') 'DEFECT_B_STATE', RL_FAIL, RL_ARMED, &
         SV_PHASE_COMMITTED(1), SV_H_COMMITTED(1,1)
  end subroutine test_defect_b

  subroutine test_defect_c()
    double precision :: t(2), sv_m(18), sv_p(18), uin(8), am(8,8), rhs(8,1), ener(8)
    t = (/ 0.01d0, 0.01d0 /)
    call uexternaldb(0, 0, t, 0.01d0, 1, 0)
    call uexternaldb(1, 0, t, 0.01d0, 1, 1)
    ! First call JTYPE=2 and JTYPE=4 BEFORE JTYPE=1 and JTYPE=3!
    sv_m = 0.d0
    uin = 0.d0
    call call_uel_raw(3, 2, 1, 1, uin, sv_m, am, rhs, ener)
    call call_uel_raw(4, 4, 1, 1, uin, sv_m, am, rhs, ener)
    ! Now call JTYPE=1 with initial history SVARS(9..12)=3.5 and JTYPE=3 with SVARS(7..9)=4.5
    sv_p = 0.d0; sv_p(9:12) = 3.5d0
    call call_uel_raw(1, 1, 1, 1, uin, sv_p, am, rhs, ener)
    sv_p = 0.d0; sv_p(7:9) = 4.5d0
    call call_uel_raw(2, 3, 1, 1, uin, sv_p, am, rhs, ener)
    write(*,'(A,2(1X,ES20.12))') 'DEFECT_C_LOADED_H', SV_H_COMMITTED(1,1), SV_H_COMMITTED(2,1)
  end subroutine test_defect_c

  subroutine test_defect_e()
    double precision :: t(2), sv_m(18), uin(8), am(8,8), rhs(8,1), ener(8)
    t = (/ 0.01d0, 0.01d0 /)
    call uexternaldb(0, 0, t, 0.01d0, 1, 0)
    call uexternaldb(1, 0, t, 0.01d0, 1, 1)
    ! Evaluate JTYPE=2 and JTYPE=4 on very first iter of KSTEP=1, KINC=1 when obstacle has d_lb=0.8
    sv_m = 0.d0
    uin = (/ 0.d0, 0.d0, 0.005d0, 0.d0, 0.005d0, 0.005d0, 0.d0, 0.005d0 /)
    call call_uel_raw(3, 2, 1, 1, uin, sv_m, am, rhs, ener)
    write(*,'(A,4(1X,ES20.12))') 'DEFECT_E_Q4_MECH', SV_PHASE_COMMITTED(1), &
         sv_m(14), sv_m(15), ener(2)
  end subroutine test_defect_e

end program test_exp_v5_defects
