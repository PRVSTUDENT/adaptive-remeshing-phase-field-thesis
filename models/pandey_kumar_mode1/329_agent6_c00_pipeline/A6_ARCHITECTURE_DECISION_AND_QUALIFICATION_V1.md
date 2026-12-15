# A6 — Architecture decision and minimum qualification experiment

`A6_CASE3_HOLD_GATE_AND_RESTART_VARIANT_COMPARISON_V1` · AGENT 06 · 0 PBS · no solver run
Machine-readable record: `A6_ARCHITECTURE_DECISION_AND_QUALIFICATION_V1.json`

## Decision

**Adopt the separate-hold-job + authenticated-restart architecture (the review's
`fallback_candidate`), staged as 2 + 2 launches.** The preferred in-process hold gate
(`A6_CASE3_INPROCESS_HOLD_GATE_FEASIBILITY_V1`) was **built and tested** and is rejected as the
*governing* gate.

## Why the in-process gate cannot govern

| registered criterion | in-process availability | source-level reason |
|---|---|---|
| C1 finite state | YES | COMMON `SV_*_COMMITTED` |
| C2 bounds | YES | same |
| C3 history irreversibility vs transferred | YES | compare committed H with the state captured from the phase layer's incoming SVARS at KSTEP=1/KINC=1 |
| C4 damage irreversibility vs transferred | YES | same, via SVARS(13) |
| C5 energy continuity | PARTIAL | UEL-internal `SV_E_ELAS` + `SV_E_FRAC` only, not Abaqus ALLSE/ALLWK |
| **C6 RF2 ±5 % at N_RP** | **NO** | `UEXTERNALDB(LOP,LRESTART,TIME,DTIME,KSTEP,KINC)` has no force argument; `N_RP = {999999}` is tied to nodes 812..827 by 16 `*EQUATION` constraints, so RF2 is a Lagrange multiplier; the UEL has no node numbers and cannot assemble; the registered donor window is an external authenticated constant that must not live in source |
| **C7 residual** | **NO** | no user-subroutine argument carries any residual or convergence measure |

The candidate is a real, compiling, fail-closed implementation (`hold_gate_candidate/f42_mixed_uel_hold_gate_v1.for`,
sha256 `EC8A4B03…B9DD6`): it evaluates C1–C5, aborts Step 2 through `CALL XIT` from the UEL
(`UEXTERNALDB` must not call XIT, per the Abaqus reference) and blocks all seven independently
failed cases (offline `T43-10`). But with the candidate's own strict policy (`HG_POLICY=1`,
`HG_NAVAIL=2`) it can never *release* Step 2 — it degenerates into a hold-only job. The architecture
selection rule ("prefer the smallest approach that genuinely enforces hold acceptance") therefore
selects the fallback.

## What is admissible

* Hold-only job with the **frozen** UEL (`CE8D5EDC`) on the derived deck
  `hold_only_deck/PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp` (sha256 `64450983…D0E20E`):
  no UEL change, all seven criteria evaluable on the *completed* job (`*NODE PRINT U2,RF2` at N_RP,
  SDV, EVOL, the UEXTERNALDB CSV), and the restart file set written by `*RESTART, WRITE, FREQUENCY=1`.
* Only then a restart continuation with the new experimental UEL
  (`restart_variant/f42_mixed_uel_restart_aware_v1.for`, sha256 `C1364CE1…03B39D`), which restores the
  accepted committed state from the predecessor's snapshot file at `LOP=4`, validates identity /
  element type / completeness / digest and fails closed otherwise.

## Minimum subsequent numerical qualification experiment

| # | job | kind | UEL | expected | stop condition |
|---|---|---|---|---|---|
| 1 | `c3_c07q_hold_dc` | datacheck | frozen `CE8D5EDC` | succeeds, same warning set as the registered C07 datacheck minus the Step-2 RIKS/NLGEOM warning | any error or new warning |
| 2 | `c3_c07q_hold_solve` | solve | frozen `CE8D5EDC` | Step-1-Hold converges; terminal RF2 ∈ [0.4345087322112503, 0.4802464932203293]; no healing beyond 1e-7; bounds; energy finite/monotone; `.res/.mdl/.stt/.prt` present | any failed registered criterion, non-convergence, missing restart file set → **do not proceed** |
| 3 | `c3_c07q_fwd_dc` | datacheck with `oldjob=` | experimental variant | clean datacheck; `.msg` shows `A6-RESTORE: … records= 16335 …`; **answers whether LOP=0 precedes LOP=4 and whether UEXTERNALDB runs in a datacheck** | any `A6-FATAL:`, XIT, wrong record count or wrong mesh digest |
| 4 | `c3_c07q_fwd_solve` | RIKS solve with `oldjob=` | experimental variant | Step-2 starts from the accepted hold state with H restored element-by-element | any `A6-FATAL`, any restore failure, H mismatch in the first Step-2 increment |

Proposed finite envelope: **4 submissions** (2 datachecks, 2 solves), 1 node, `cpus=1`, serial
only, walltime to be bounded against the recorded walltime of jobs 1428732 / 1428721 before
submission. No campaign allowance is requested: with this architecture a cycle costs 4 launches, and
ORCH43-A6-11 forbids quoting an 18- or 36-launch envelope before this single-cycle experiment
passes. **Nothing was submitted; new_pbs_authorized_by_this_record = false.**

## Completion checklist

1. corrected restart lifecycle audit — `A6_RESTART_LIFECYCLE_AUDIT_V2.{json,md}` ✔
2. deterministic hold-only deck + diff + hashes + verified `*RESTART, WRITE` semantics — `hold_only_deck/` ✔
3. isolated in-process gate candidate + exact observability limit — `hold_gate_candidate/`, `A6_HOLD_GATE_OBSERVABLE_AVAILABILITY_V1.json` ✔
4. quad/triangle init / terminal / restart ABI — `A6_CASE3_STATE_ABI_TABLE_V1.json` ✔
5. offline test results with source identities and declared synthetic boundaries — `A6_OFFLINE_TEST_RESULTS_V1.json` ✔
6. comparative architecture decision — this file ✔
7. minimum qualification experiment with immutable identities, expected results, stop conditions, finite PBS request — above ✔
8. no campaign allowance requested ✔
