# Gate G0 R1 Stage-2 SOLVE (`1429277.mmaster02`) — Reconciled 7-Group Native Audit (V2)

- **PBS Job ID**: `1429277.mmaster02` (`Exit_status = 0`, `walltime = 00:00:18`, `cput = 00:00:13`, `56` accepted increments, `0` cutbacks, `56/56` `.msg` commit-audit records parsed, `5` benign `.dat` warnings disclosed, `0` errors)
- **Source Manifest**: `G0_R1_1429277_SOURCE_MANIFEST.json` (`SHA-256 = F1B640AF78CF11C95F761461C7F9CA02B931FBEF4F08B373E4F539906156244B`)
- **Snapshot Binary**: `cb_committed_state_v3.bin` (`1992 B`, `SHA-256 = 441EE2AFF6BBBE2E70D97AB6FE61EA7C042CDFD5DDD5BF11298D90B433AFE26E`, Fortran `IMIX8` recomputed exact match = `True`, `max |SV_H_COMMITTED - ODB SDV2| = 1.997e-11`)
- **Manifest**: `cb_hold_receipt_v3.manifest` (`SHA-256 = 8FFB44CDCB7173156E37EEA65C1C298EDE6A75A9931EB719FD08EC313B3B912D`)

## Reconciled Seven Measurement Groups (`G0-R1-AUDIT-01`..`AUDIT-06`)

| Group | Quantity | Observed Native Value | Reference / Tolerance | Honest Classification |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Step-1 KINC=1 stiffness | `u2 = 0.002000000 mm`, `RF2 = 0.23779602 kN` | UEL-consistent `D_AVG` `0.23779602 kN` (`±1%` `[0.235418, 0.240174]`, err `+0.000002%`); Historical GP `0.24281211 kN` (`±1%` FAILED at `-2.066%` preserved); Uncracked `0.485744 kN` (`+104.27%`) | **PASS (UEL-consistent ±1%); Historical GP ±1% FAIL preserved; Defect E eliminated** |
| 2 | Separated nodal `U3`, bilinear GP `d`, overlay `SDV1` | 18/18 finite in `.dat`, `max |dat-odb U1,U2| = 2.689e-10 mm`, `max |dat-odb RF2| = 1.141e-08 kN`, `max |SDV1 - mean(U3)| = 2.857e-08`, `max |SDV1 - bilin| = 0.212883` | V3 separated output contract | **PASS (V3 contract reconciled)** |
| 3 | 6 hanging-node `*EQUATION` MPCs | **64-bit S1 `U3` (2/6 eqs): `0.000e+00 <= 1e-12`**; all `336/336` `.dat` evaluations within rigorous `1PE14.7` print-rounding bounds (`max ratio = 0.903`, raw `.dat` max `U1=7.00e-12, U2=5.00e-11, U3=5.00e-09`) | `<= 1e-12` (direct 64-bit only) | **PARTIALLY QUALIFIED (2/6 S1 64-bit PASS; remaining 4 mechanical eqs & S2 `UNVERIFIED` at `1e-12`)** |
| 4 | Bounds, obstacle & irreversibility | `U3 in [-7.768e-12, 0.948398]`, `0` healing violations (nodal / `SDV1` / bilinear GP), `56/56` `.msg` double-precision `max d_lb_viol = 7.768e-12, d_ub_viol = 0.000e+00` | `[-1e-7, 1+1e-7]`, `min dd >= -1e-7` | **PASS (56/56 `.msg` double-precision + `.dat`/`.odb`)** |
| 5 | Committed history & snapshot | `min dH = 0.000e+00` (`0` decreases), `1992 B` binary published, `IMIX8` recomputed match = `True`, `40-GP SV_H_COMMITTED vs ODB SDV2 = 1.997e-11` | Exact digest & 40-GP parity | **PASS (Reconciled & Independently Verified)** |
| 6 | Lagged vs post-commit residuals & incremental energy | Lagged mech `9.051e-09 kN <= 1e-7` (PASS; `>1e-10` offline ref); **Post-commit S1 mech `||K(d_1) u_1||_inf = 0.0589 kN`**; Phase KKT `1.187e-10` (64-bit S1 `6.94e-18 <= 1e-6` PASS); Elastic identity `1.40e-11`; **Incremental energy**: S2 Inc 1 transition `+2.137e-04` (**FAIL**, staggered drop `-1.791e-04`); **S2 Inc 2..55 max inc `2.246e-08`, cum `2.247e-08` (`<= 1e-7` PASS)** | Unchanged tolerances (`1e-7 kN`, `1e-6 kN*mm`, `1e-7 kN*mm`) | **Lagged mech & Phase KKT PASS; Post-commit coupled equilibrium & raw transition energy FAIL disclosed; S2 Inc 2..55 incremental/cumulative energy PASS** |
| 7 | Step-2 RIKS loading continuation | `55` increments, `0` cutbacks, `u2: 0.002012 -> 0.008023 mm`, `RF2: 0.011322 -> 0.045061 kN` | Patch continuation only | **ACCEPTED AS PATCH LOADING CONTINUATION ONLY** |

## Disclosed `.dat` Warnings (5 total, zero `UR3`, zero `N_RP` DOF-1, zero errors)
- `***WARNING: THE *ELEMENT OUTPUT OPTION IS NOT SUPPORTED FOR USER ELEMENTS`
- `***WARNING: THE *ELEMENT OUTPUT OPTION IS NOT SUPPORTED FOR USER ELEMENTS`
- `***WARNING: THE NLGEOM FLAG SHOULD BE ACTIVATED FOR THE RIKS STEP. OTHERWISE,`
- `***WARNING: THE *ELEMENT OUTPUT OPTION IS NOT SUPPORTED FOR USER ELEMENTS`
- `***WARNING: THE *ELEMENT OUTPUT OPTION IS NOT SUPPORTED FOR USER ELEMENTS`
