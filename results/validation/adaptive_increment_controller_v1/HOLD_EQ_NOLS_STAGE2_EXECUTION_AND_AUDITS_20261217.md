# Hold-Equilibrated Line-Search-Off (`NOLS`) Chain Execution & Native `G_CKPT_01..06` Audits (`1429585`/`1429587`/`1429588`/`1429589`, 2026-12-17)

- **Branch**: `exp/method-c-adaptive-increment-controller-v1-r3`
- **Authorizing Bridge Review**: `HND-C22R-ADAPTINC-ENTRYQ-20261217-012` (`APPROVE / CONTINUE`, validated `FE99454FD3395A3292D6853AFAB92B6F0BCFF3D19CD2D49B08E22538D4F28A07`)
- **Deployment Receipts**:
  - Stage-1 DC deploy (`81F7C95DFE7BB5E41C5C6539187E22814855E733F1386D67EDD3EAF86C55857A`)
  - Stage-2 SOLVE deploy (`9687EDBA86152E2ECC25EA6CC428D586FD486767DEC57E660C5A2C5E1110E9C6`)
- **Summary JSON**: `results/validation/adaptive_increment_controller_v1/HOLD_EQ_NOLS_STAGE2_EXECUTION_AND_AUDITS_20261217.json` (`1FAB3F079D8262D6DCEA6C2226964319813580F399FD7CA541A3AA9BB2B48943`)
- **Model Used**: `Gemini 4 Hydrogen (High)`
- **Cluster Active/Queued Jobs**: `0` (`0` retries; protected jobs untouched)
- **Master Goal Status**: `OPEN` (`master_goal_complete=false`)

## 1. Same-Day DC -> SOLVE Chain Execution Outcomes (`shortq`, via `Invoke-Mode1Execution.ps1`)

### Stage-1 DATACHECKs (`2/2 PASS`, Sealed Receipts Authenticated)
- **`PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC` (`1429585.mmaster02`, `mnode001/4`, `shortq`)**: `walltime=00:00:24`, `cput=00:00:17`, `281372kb`, **`Exit_status=0` PASS** -> sealed `project_coordination/p1_c2_v3_nols_eq_stage1_terminal_receipt.json` (`E83DE664...`, canonical `4E67FEFF...`).
- **`PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC` (`1429587.mmaster02`, `mnode004/3`, `shortq`)**: `walltime=00:00:26`, `cput=00:00:20`, `270172kb`, **`Exit_status=0` PASS** -> sealed `project_coordination/p0_c1_v6_nols_eq_stage1_terminal_receipt.json` (`AC0C15C7...`, canonical `0E4F7155...`).

### Stage-2 SOLVEs (`0/2` Completed — Both Aborted Earlier Than `LINE SEARCH=4` Baselines)
Both passed fail-closed `-VerifyOnly` (`datachecks=PASS`) bound to `1429585`/`1429587` and executed once on `shortq`:

| Package | PBS ID | Node | Walltime | CPU Time | Mem | Terminal State | Accepted Incs | Baseline (`LINE SEARCH=4`) Comparison |
|---|---|---|---|---|---|---|---|---|
| `PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ` | `1429588.mmaster02` | `mnode001/4` | `00:02:04` | `00:01:51` | `0.53 GB` | `F`, `Exit_status=1` | `101` (`t=0.202`, `u2=0.005006 mm`, `RF2=0.543725 kN`) | `1429500` reached **`455`** (`t=0.90675`, `u2=0.006950 mm`) |
| `PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ` | `1429589.mmaster02` | `mnode004/3` | `00:05:59` | `00:05:25` | `1.22 GB` | `F`, `Exit_status=1` | `426` (`t=0.851`, `u2=0.008348 mm`, `RF2=1.035714 kN`) | `1429499` reached **`453`** (`t=0.90600`, `u2=0.008600 mm`) |

## 2. Native Unmodified `G_CKPT_01..06` Audit Outcomes (`0/2` Qualified)

| Gate | `1429588` (Case 2 V3 NOLS, Inc 101) | `1429589` (Case 1 V6 NOLS, Inc 426) |
|---|---|---|
| **Overall** | **`FAIL`** | **`FAIL`** |
| `G_CKPT_01` (Mech. Eq., tol `<=1e-7 kN`) | `FAIL`: `2.2146e-4 kN`, `glob_rf2=-1.022e-4 kN` | `FAIL`: `2.3357e-4 kN`, `glob_rf2=-6.426e-5 kN` |
| `G_CKPT_02` (Phase KKT, tol `<=1e-6 kN*mm`) | **`PASS`**: `1.7276e-7 kN*mm`, `0` sign viols, `act_lo=0` | **`PASS`**: `7.1393e-7 kN*mm`, `0` sign viols, `act_lo=0` |
| `G_CKPT_03` (100% Irreversibility & Coverage) | `FAIL`: `0` DAT/ODB healing viols, `sta=101` vs `odb=102` | `FAIL`: `0` DAT/ODB healing viols, `sta=426` vs `odb=427` |
| `G_CKPT_04` (Snapshot Provenance) | `FAIL` (`t=0.202 != 1.0`): `dat_u3=4.406e-9`, `odb_sdv2=6.987e-9` | `FAIL` (`t=0.851 != 1.0`): `dat_u3=4.920e-9`, `odb_sdv2=1.098e-8` |
| `G_CKPT_05` (Causal Damage `>=0.50`) | `FAIL`: `max_d=0.241245` (stopped at ramp knee) | **`PASS`**: `max_d=0.598249`, `x_tip=0.500 mm` |
| `G_CKPT_06` (Energy Accounting) | `FAIL`: `ramp_inc=3.154e-8`, `hold_cnt=0` | `FAIL`: `ramp_inc=1.010e-6`, `hold_cnt=0` |
| Audit JSON SHA-256 | `D491160E...8C20` | `F63372DF...26A8` |

## 3. Scientific Conclusion: Pure Line-Search Removal Falsified & Exact `EXP_V5_R1` Active-Set Bottleneck Proven

1. **Pure line-search removal (`NOLS`) is cleanly FALSIFIED as a standalone fix**:
   - Both `1429588` (`Inc 102`, `t=0.202`, right after the ramp knee) and `1429589` (`Inc 427`, `t=0.851`) entered exact **un-damped period-2 limit cycles** across Regime (B) penalty nodes (`0` line-search evaluations):
     - **`1429588` (Iter 19–20)**: `NODE 635 DOF 3` oscillated `+7.185e-7 <-> -7.185e-7` (`R = 144`, `|R / du3| = 2.004e8 = 2*RHO_L`), alternating with `NODE 1025 DOF 3` (`R = 58.8`).
     - **`1429589` (Iter 20–21)**: `NODE 372 DOF 3` oscillated `+9.135e-6 <-> -9.138e-6` (`R = 3655`, `|R / du3| = 4.000e8 = 4*RHO_L`), alternating with `NODE 1064 DOF 3` (`R = 207`).
2. **Comparison proves WHY both mechanisms fail without an active-set update**:
   - Per `f42_mixed_uel_committed_obstacle_exp_v5_r1.for` (lines 4166, 4282–4286), `ACT_L(nid)` updates **ONLY inside `ICOMMIT_NODES` at increment commit**, never between Newton iterations inside an increment (`RHO_L = 1.0D8`, `REL_TOL = 1.0D-13`). That is why `active_lower_nodes = 0` in all runs (`1429499`–`1429501`, `1429588`–`1429589`).
   - Any node with `ACT_L(nid)=0` unloading across `u = d_lb` experiences a `~10^{11}` slope discontinuity (`~1e-3` -> `2e8..4e8`). Without line search (`1429588`/`1429589`), full-step Newton period-2 cycles during ramp; WITH `LINE SEARCH=4` (`1429499`/`1429500`), line search damps the ramp cycles (`Inc 453`/`455`) until multiple bulk nodes unload together at `u2=const` hold, collapsing `LINE SEARCH SCALE FACTOR = 1.000E-04` on `RHO_L * 1e-9` spikes (`|du3| ~ 1e-11..1.5e-8`, already `1000x` below displacement tolerance!).
3. **Recommended Next Bounded Step (Pending Independent Bridge Review)**:
   - Because the deck-only `NOLS` hypothesis is falsified by `1429588`/`1429589`, an isolated **`EXP_V5_R2` UEL active-set/penalty refinement** (e.g., PDAS / in-increment active-set latching or smooth C1 obstacle onset, preserving frozen `CE8D5EDC`, `Gc, l0, E, nu, k`, and `A6` snapshot/receipt ABI) — verified **offline first** against the exact Case 2 `t=0.202` and Case 1 hold `t=0.906` multi-node chatter states and qualified on G0 Patch before touching Case 1/2 — is now scientifically warranted.
