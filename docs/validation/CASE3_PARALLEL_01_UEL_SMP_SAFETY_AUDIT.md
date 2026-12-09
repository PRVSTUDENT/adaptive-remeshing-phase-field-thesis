# `CASE3-PARALLEL-01`: Isolated Thread/Process Safety Audit of Case 3 Coupled UEL (`f42_mixed_uel_v3_r2.for`)

**Date**: 2026-12-09
**Audited Source**: `models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for` (`DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E`, preserved **unmodified** as the 1-CPU serial reference anchor)
**Status**: `CASE3-PARALLEL-01` **OPEN** (serial 1-CPU remains mandatory until an isolated candidate UEL passes SMP race elimination & serial-equivalence qualification across Cases 1/2/3/5)

---

## 1. Directly Verified Concurrency Hazards in `f42_mixed_uel_v3_r2.for`

Direct source inspection of `f42_mixed_uel_v3_r2.for` establishes why `cpus > 1` (SMP multi-threading) and `mp_mode=MPI` are currently **unsafe** for the coupled constrained UEL:

1. **Sweep Reset & Accumulation Race (`L682–L706`, `L1510–L1513`)**:
   - During every equilibrium iteration, concurrent worker threads executing `UEL` inspect and increment shared scalar `SWEEP_SEQ` (`CB_U5_V3`), reset `SWEEP_EL_CNT = 0`, zero `SWEEP_R_D(1:N_U5_ACTIVE)` and `SWEEP_PHI(1:N_U5_ACTIVE)`, and simultaneously perform non-atomic read-modify-write updates `SWEEP_R_D(SLOT_A) = SWEEP_R_D(SLOT_A) + R_D(IA)` across shared vertex slots `SLOT_A = SV_ELEM_SLOTS(PHYSIDX, IA)`.
   - **Impact**: Concurrent threads corrupt residual sweep sums (`SWEEP_R_D`), drop partial updates, or zero active sibling contributions mid-sweep.
2. **Global Initialization & Max Reduction Races (`L1609–L1611`, `JTYPE=11/13` init & `MAX_HT_ATTEMPT`)**:
   - `N_EL_INIT_CNT`, `N_U5_INIT_CNT`, `N_EL_ACTIVE`, `N_U5_ACTIVE`, and `MAX_HT_ATTEMPT` live in shared `COMMON /CB_U5_V3/` and are updated unsynchronized inside `UEL`.
3. **Trial/Committed State & File I/O Separation (`UEXTERNALDB`)**:
   - `UEXTERNALDB` (`LOP=0, 1, 2, 3`) executes CSV opens/writes (`UNIT=105, 106, 107`), `DUMP_V3_SNAPSHOT` (`UNIT=108`), and rollback/commit barriers (`SV_H_COMMITTED`, `SV_NODE_LB_COMMITTED`). In Abaqus SMP, `UEXTERNALDB` runs outside element loops; however, shared `COMMON` state must have zero cross-thread races during `UEL` and `UMAT`.
4. **Multi-Rank Distributed MPI (`mp_mode=MPI`) Disqualification**:
   - `COMMON /CB_STATE_TRANS/` and `COMMON /CB_U5_V3/` reside in rank-local process address space. Partitioned `JTYPE=11/13`, `JTYPE=5`, and `UMAT` elements on different MPI ranks do not share `SV_ELEM_SLOTS`, `SWEEP_R_D`, or `SV_PHASE_TRIAL`, causing `UEXTERNALDB(LOP=2)` uninitialized-element failures and split complementarity sweeps.

---

## 2. Architecture for an Isolated SMP-Safe Candidate (`4, 8, 16, 32, 64` CPUs)

Without touching the frozen 1-CPU serial reference `f42_mixed_uel_v3_r2.for`, an isolated SMP candidate should enforce **single-rank shared-memory threads (`mp_mode=THREADS`)** and apply four targeted invariants:

1. **Deterministic Thread-Disjoint Sweep Accumulators (Zero Atomic Floating-Point Drift)**:
   - Replace in-loop `SWEEP_R_D(SLOT_A)` shared accumulation with thread-disjoint element arrays `SV_EL_R_D_TRIAL(N_CAPACITY, 4)` indexed strictly by `PHYSIDX` (no inter-thread contention) and perform deterministic `PHYSIDX = 1..N_EL_ACTIVE` order reduction inside `UEXTERNALDB(LOP=2)`. Remove mid-iteration `SWEEP_SEQ` zeroing from `UEL` (reset in `UEXTERNALDB(LOP=1)`/`LOP=2` + use iteration stamp safely).
2. **Critical Sections for Initialization Only**:
   - Protect `N_EL_INIT_CNT`, `N_U5_INIT_CNT`, `N_EL_ACTIVE`, `N_U5_ACTIVE`, and global tolerance assignment with `!$OMP CRITICAL (CB_U5_INIT)` (executed only at Step 1 Inc 1 initial call).
3. **Deterministic Per-Element `H` Max Reduction**:
   - Store element-local `SV_EL_MAX_HT(PHYSIDX)` in `UEL` rather than racing on scalar `MAX_HT_ATTEMPT`, reducing over `1..N_EL_ACTIVE` in `UEXTERNALDB(LOP=2)`.
4. **Qualification Protocol Before Multi-CPU Production**:
   - Verify license capacity (`license4.imfd.tu-freiberg.de` token scaling for `16/32/64` CPUs — note Abaqus tokens scale non-linearly with `cpus`, e.g., check `abaqus licensing -r` token consumption on `300` available tokens!),
   - Run Stage-A `N1`/`N2`/Case-1/2/3/5 small-step and full-step `1`-CPU vs `8/16/32/64`-CPU parity tests verifying machine-level agreement in `RF2`, `u2`, `d`, `H`, active set, energies, and residuals before authorizing multicore specimen simulations.
