# Bounded Native Execution Proposal — Method C Corrected Workflow (Task 6)

**Status:** `PROPOSAL_ONLY_NOT_AUTHORIZED_FOR_SUBMISSION` (`0` PBS jobs submitted; execution controller `scripts/hpc/Invoke-Mode1Execution.ps1`, `automatic_retry=false`).  
**Execution Order:** `Gate G0 (ORCH61 + IRR-T12 + FIX-13)` -> `P0 Case 1` -> `P1 Case 2` -> `Gate G0-DEF04` -> `P2 Case 4 (Five-Hole)` in parallel with Case 3 `C07` forensics.

## 1. Blocking Prerequisites Before Any Submission

1. **`BLK-01 (IRR-T12 & ORCH61)`**: `328/operative_irreversibility_dependency.py` currently fails closed (`DEPENDENCY_BLOCKED`) until native Case 3 Stage-A/B verification qualifies `EXP_V1` (`AB5267E1...`) and `RC03_V4` (`92D1A3EC...`, hold DC `1429020` queued) under `ORCH61`.
2. **`BLK-02 (FIX-13 Hierarchical 2:1 Generator)`**: Offline regression confirmed independently numbered nonmatching CAE meshes fail closed in `312/transfer_conservative_parent_lb`. A verified Q4/T3 donor-space hierarchical generator (preserving circular hole boundaries for Cases 2 & 4) is required to satisfy `R03` continuum certification.
3. **`BLK-03 (Case 1 / Case 2 Full-Field Donors)`**: Dec `1425354`/`1425355` binaries were purged; local full-field donor binaries for Case 1 (`1423604` cluster) and Case 2 (`1423271`/`1425097` cluster) must be retrieved read-only or regenerated cleanly at `C00`.
4. **`BLK-04 (DEF-04 Mandatory for Case 4)`**: Neither `EXP_V1` nor `RC03_V4` merges `F1721` (`2ECEB8B3...`) `SV_H_COMMITTED` / `SV_PHASE_COMMITTED` element-loop reads yet; submitting Case 4 without `DEF-04` resolution risks repeating F1720's cutback stall at `uy=0.0056645 mm`.

> [!WARNING]
> Frozen UEL `CE8D5EDC...` is **NOT** proposed for Level 2 validation because we already confirmed it fails `R01`/`R02`/`R04`/`R08`/`R10` under Shared Gate V2. Never weaken `1e-7` irreversibility/bounds or `+-5%` force/energy thresholds to obtain a pass.

## 2. Phase 1 Minimum Native Validation Batch (One Transition First)

Only after `BLK-01..03` (and `BLK-04` for Case 4) are cleared:

| Priority | Benchmark | Proposed Job Slots (`max_submissions`) | Authenticated Inputs / SHA-256 | Resources | Hard Stopping Conditions | Expected Scientific Output |
|---|---|---|---|---|---|---|
| **P0** | **Case 1** | `MC_CB_C1_C00_DONOR_REGEN`, `MC_CB_C1_T1_HOLD_DC`, `MC_CB_C1_T1_HOLD_SOLVE`, `MC_CB_C1_T1_FWD_DC`, `MC_CB_C1_T1_FWD_SOLVE` (`max=5`) | `PK_METHOD_C_CASE1_COARSE_PHYS.inp` (`BE2B4CF2...`), ref `PK_XBENCH_C1_DONOR_U0058.inp` (`80C65612...`), qualified L2 UEL + `FIX-13` deck | `1 CPU`, `16 GB`, `04:00:00`, `normal_imfdfkmq` | Any Shared Gate V2 `REJECT` (`d_min<-1e-7`, `d_max>1+1e-7`, `min_dd<-1e-7`, `|dRF|>5%`, `|dE|>5%`, `res>1e-7`), missing Hold RF, failed restart | First native proof of `1e-7` bounds + pointwise & continuum irreversibility + energy balance + `AUTHENTIC_COMMITTED` restart on Mode-I straight crack |
| **P1** | **Case 2** | `MC_CB_C2_C00_AND_INC252_PARITY`, `MC_CB_C2_T1_HOLD_DC`, `MC_CB_C2_T1_HOLD_SOLVE`, `MC_CB_C2_T1_FWD_DC`, `MC_CB_C2_T1_FWD_SOLVE` (`max=5`) | `PK_METHOD_C_CASE2_COARSE_PHYS.inp` (`8E3919F4...`), `PK_METHOD_C_CASE2_ADAPTIVE_PHYS.inp` (`381481D5...`), ref `PK_F1728_CASE_2_PROD.inp` (`805AF9D8...`) | `1 CPU`, `16 GB`, `06:00:00`, `normal_imfdfkmq` | Any GP decrease `> 1e-7` (eliminating 1805 wake-healing pattern), `inc252` restart parity fail (`>0.01%`), or Shared Gate V2 `REJECT` | Proves elimination of 1805 wake healing violations & closes `inc252` restart parity gap on off-axis hole |
| **P2** | **Case 4** | `MC_CB_C4_BARRIER_COMMITTED_SMOKE`, `MC_CB_C4_T1_HOLD_DC`, `MC_CB_C4_T1_HOLD_SOLVE`, `MC_CB_C4_T1_FWD_DC`, `MC_CB_C4_T1_FWD_SOLVE` (`max=5`) | `PK_F1720_COARSE_COUPLED.inp` (`874DEFF7...`) + authentic donor `case4_f1720_coarse_donor_frame178.json` (`B5B318A6...`) -> `FIX-13` / `PK_F1720_ADAPTED_PHYS.inp` (`42CAD151...`), qualified UEL + **DEF-04 merge** | `1 CPU`, `16 GB`, `08:00:00`, `normal_imfdfkmq` | Hard pre-submit block if `DEF-04` unmerged or P0/P1 failed; immediate stop on `uy=0.0056645` cutback stall or Gate V2 `REJECT` | First adaptive remesh + forward continuation from authentic Case 4 coarse donor past `uy=0.00580 mm` across primary `h3-h4` ligament |

## 3. Phase 2 Extension Rule (Complete Fracture & Reference Agreement)

- Phase 2 (multi-cycle complete fracture + full-fracture fixed references, including replacing failed Case 2 ref `1425097` and Case 4 fixed five-hole reference) is **strictly blocked** behind clean **Phase 1 Shared Gate V2 PASS** for each benchmark.
- **Case 4 Cycle Budget:** Phase 2 for Case 4 must run causally across all four ligaments (`h3-h4`, `h4-h5`, `h2-h3`, `h1-h2`) using `evaluate_case4_causal_cycle_requirement` — **zero arbitrary 5-cycle truncation**.
