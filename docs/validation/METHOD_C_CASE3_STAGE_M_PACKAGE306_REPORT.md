# Method C Case 3 — Stage M Package 306 Report (M0 Hardened Launcher Live-Verified, M1 Datacheck Caught U5 `%14.7e` Coord Precision & Blocked Solve, M2 Held, M3 Five `L3-*` Regressions Fixed)

## 1. Executive Summary & Governance Accounting

Stage M was authorized by `HND-METHODC-CASE3-STAGEL-LOCAL-20261208-001` (`APPROVE_BOUNDED_STAGE_M`, max 2 local datachecks, max 2 sequential 1-CPU solves, `automatic_retry=false`, 0 HPC PBS submissions, 0 SSH connections, `cumulative_pbs_submissions = 113` preserved).

| Sub-stage | Classification | Local DCs | Local Solves | Key Outcome |
|---|---|---:|---:|---|
| **M0** | `PASS_LIVE_VERIFIED` | `0` | `0` | Built isolated Package 306 (`stage_m_launcher.py`, `PROSPECTIVE_ACCEPTANCE_CRITERIA.json` with real UTC timestamp reconciling `L0-TIME-01`), closing `L1-LAUNCHER-01..05`. Live Abaqus 2024 execution verified: FlexNet license checkout (`5` tokens), `ifx 2026.0.0` compilation, MSVC `14.44.35207 link.exe` linking of `standardU.dll` (resolving Stage L), `pre.exe` (`0.80s` CPU, `14,154` elements, `19,249` variables, `0` errors), `standard.exe` Datacheck (`0.20s` CPU), and fail-closed `L1-LAUNCHER-02` gate blocking solve launch (`0` solves wasted). |
| **M1** | `FAIL_DATACHECK_NO_RETRY` | `1` | `0` | `PK_C3_STAGE_M1_C0_CONSTR_DC` exited cleanly inside `standard.exe` Datacheck with `ERROR: U5 coord mismatch JELEM: 14014` (`f42_mixed_uel_v3_r2.for` L1595 `> 1e-6 mm`) because Package 305 serialized `*INITIAL CONDITIONS, TYPE=SOLUTION` `SVARS(5..6)` with `%14.7e`, truncating Node 1 `y = 101.913414 mm` to `1.0191341e+02` (`4.0e-6 mm` error). Strictly honored `M1_datachecks_max=1` and `automatic_retry=false`: `0` solves launched, evidence preserved, and fixed permanently via 16-digit `write_case3_full_scale_v3_r2_deck_hp()` (`%.15e`, verified `<= 1e-12 mm` and `<= 256` chars/line across all 4,812 Case 3 U5 nodes). |
| **M2** | `NOT_EXECUTED` | `0` | `0` | Strictly held unexecuted; `1/2` DC & `2/2` solves preserved unspent as historical Stage M accounting. |
| **M3** | `PASS_OFFLINE_CORRECTED` | `0` | `0` | Implemented `stage_m3_orchestrator_fixed.py` closing ALL FIVE `L3-*` regressions (`L3-CONNECTIVITY-01..02`, `L3-MESH-IDENTITY-01`, `L3-STOP-FORCE-01`, `L3-STOP-PROVENANCE-01`), verified with all 7 required regression tests. |

## 2. Protected Sources Preserved Bitwise Unchanged

- Frozen UEL `290/f42_mixed_uel.for`: `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`
- Capacity UEL `f42_mixed_uel.for`: `D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114`
- Shared GP engine `isoparametric_gp_transfer.py`: `6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1`
- Historical Package 303 `f42_mixed_uel_v3.for`: `D594E41B565FE189D196FF1B11BB6B58961A652EF43AB46B20133586C7B18018`
- Qualified Package 304 `f42_mixed_uel_v3_r2.for`: `DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E` (unchanged; zero Fortran modifications needed).
- Stage L failure artifacts (`D:\mc3_local\stage_l\l1_c0_constr\`) preserved untouched.

## 3. Exact Root Cause & Verified 16-Digit Fix for Stage N1

In `PK_C3_STAGE_M1_C0_CONSTR.inp`:
- `*NODE`: `1, 24.6193981000, 101.9134140000`
- `*INITIAL CONDITIONS, TYPE=SOLUTION` (Package 305 `%14.7e`): `14014` wrote `1.0191341e+02` -> `|101.913414 - 101.91341| = 4.0e-6 mm > 1.0e-6 mm` (`f42_mixed_uel_v3_r2.for` L1595).
- Fixed in `stage_m_launcher.py::write_case3_full_scale_v3_r2_deck_hp()` (`%.15e` for both `*NODE` and `*INITIAL CONDITIONS, TYPE=SOLUTION`, keeping every line `<= 256` chars) and guarded by `validate_serialized_u5_coord_precision()` (`<= 1e-12 mm` across all 4,812 U5 nodes). Verified in pytest: legacy M1 deck raises `U5 coord precision violation`, new HP deck passes with `max_dx, max_dy <= 1e-12 mm`!

## 4. Proposed Bounded Stage N

Authorize **Stage N** (`max 2` local DCs + `max 2` sequential 1-CPU solves, `0` HPC, `0` SSH, `automatic_retry=false`):
- **N1 (`PK_C3_STAGE_N1_C0_CONSTR`, 1 DC + 1 solve)**: Execute the 16-digit HP serialized 4,671-element constrained coarse donor (`write_case3_full_scale_v3_r2_deck_hp` + `validate_serialized_u5_coord_precision`, unchanged Package 304 UEL `DF936C9F...`, live-verified Package 306 launcher).
- **N2 (Conditional on N1 PASS & admissible causal receiver mapping, 1 DC + 1 solve)**: Execute the first clipping-free constrained Case 3 `C0_CONSTR -> C1_CONSTR` remesh-transfer-hold-RIKS transition (`PK_C3_STAGE_N2_C1_CONSTR`).
