# Method C Case 3 (Job 1427568) — Same-Target Coupled-Block Equilibrium Diagnostic

Status: **FAILED_WITHIN_REVIEWED_LIMITS** (outer sweep limit 200 reached; coupled residual not below 1e-12)
Agent: claude (takeover session `2026-12-10_claude_1427568_coupled_block`)
Reviewed authorization: `HND-METHODC-CASE3-1427568-BATCH-20261210-001` future_session_plan (user-resumed 2026-12-10)
Additional PBS: **0** (cumulative preserved at **138**)
Frozen UEL and production deck: **unchanged** (hash-verified at start and preserved)

## 1. Scope and reviewed limits

One LOCAL same-target coupled-block diagnostic at the original failed increment-16 target
U2 = 0.04625080951092959 mm (donor increment 15: 0.04625080946092959 mm; Δ = 5e-11 mm),
using the accepted original-projection batch-release phase solver. Reviewed limits:
1 diagnostic attempt, ≤200 outer sweeps, ≤500 inner working-set iterations per sweep,
≤10000 total inner iterations, release batch ≤128, 1800 s wall cap, 0 additional PBS.
No tolerance relaxation, no load-target change, no remeshing, no production restart.

## 2. Input authentication (all verified locally by byte hash)

| Artifact | SHA-256 | Status |
|---|---|---|
| R1 input deck `PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1.inp` | `49AF2689...6D7FBC` | MATCH |
| Frozen UEL `f42_mixed_uel_v3_r2_incr_u.for` | `244B5A2C...ED696` | MATCH |
| Increment-15 donor `dc_ext_r1_step3_terminal_state_prebound.npz` | `23BF5B62...B3D3D0` | MATCH |
| Accepted batch-release matrix/base/gradient/lower/upper identities | `71FE5154.../D4D08D25.../5F0C8460.../D4D08D25.../E69FCB7E...` | REPRODUCED EXACTLY |

## 3. Algorithm

Each outer sweep s:
1. Mechanical solve: one free-block Newton step at the current phase field with trial
   driving history `h_s = max(h_committed_15, psi(u_s))` (committed increment-15 history
   and nodal lower bounds immutable; no trial-history accumulation between sweeps).
2. Mechanical residual check (gate 1e-12 on the mechanical-only residual of the
   displacement system).
3. Reassemble the displacement-dependent phase quadratic (K/base/g0 may change between
   sweeps; fixed within the inner solve) and run the accepted batched working-set
   original-projection solver (release trigger 1e-14, violation threshold 1e-12,
   batch ≤128, deterministic node-label tie-break, 43 near-equality DOFs permanently
   excluded).
4. Reassemble the complete coupled residual; record mechanical, phase-stationarity and
   phase-projection components.
5. Stop on coupled residual < 1e-12 (with phase blocks < 1e-12), any identity,
   feasibility, phase-solver, nonfinite, cycle, arithmetic, stagnation or limit failure.

Preflight reproduction gate: the first phase quadratic (donor committed history) must
reproduce the accepted batch-release result. **Passed**: 28 inner iterations,
matrix/base/gradient/lower/upper identities byte-exact,
final original projection 9.82705347832396e-13, reassembled stationarity
8.250627930167007e-18 — matching the archived accepted diagnostic exactly.

## 4. Result

| Quantity | Value |
|---|---|
| Status | `FAIL_OUTER_SWEEP_LIMIT` |
| Outer sweeps executed | 200 (limit) |
| Total inner iterations used | 1396 (of 10000 budget; 13.9%) |
| Wall time | 659.7 s (of 1800 s cap; 36.7%) |
| Mechanical-only residual at each phase entry | 5.7e-15 … 7.1e-15 (always < 1e-12) |
| Complete coupled residual (mechanical block after phase update) | 6.78e-09 (sweep 1) → 1.97e-08 (sweep 200), slow monotone drift |
| Phase stationarity (reassembled) | ≤ 2.1e-17 at every sweep |
| Phase projection (original UEL) | ≤ 1.00e-12 at every sweep (9.83e-13 sweep 1; 9.97e-13 sweep 200) |
| Trial-history increase minimum (monotonicity) | ≥ 0.0 at every sweep (no committed-history or trial-history decrease) |
| Damage irreversibility | no nodal damage decrease observed across sweeps (minimum relative change ~1e-7 scale, positive) |
| Coupled residual below 1e-12 | **NOT ACHIEVED** |
| Full seven-residual candidate audit | **NOT RUN** (no converged candidate; audit gate only fires on pass) |
| Physical energy / external-work audit | **NOT RUN** (no converged candidate) |
| Physical candidate exported | **NO** — diagnostic arrays only |
| Forward crack propagation | **NOT ESTABLISHED** |

The coupled residual is dominated entirely by the **mechanical block**:
after each accepted phase update the reassembled mechanical residual settles at
~7e-9 and drifts to ~2e-8 over 200 sweeps, while the phase stationarity and
projection blocks satisfy the 1e-12 threshold at every sweep. The mechanical-only
system at a fixed phase field is solved to machine precision (~6e-15) at each
sweep entry. The alternating (block) structure therefore does not reduce the
mechanical lag: each sweep applies one linear mechanical correction followed by a
phase update, and the residual response to the phase update is ~7e-9 — roughly
three orders of magnitude above the 1e-12 coupled threshold.

## 5. Interpretation (hypothesis, not established cause)

The accepted phase-only result removed the phase KKT obstruction for the frozen
quadratic. This bounded coupled diagnostic shows the remaining increment-16
obstruction is in the **mechanical-phase coupled balance**, not in the phase
subproblem. Candidate hypotheses to be reviewed:

- H1 (leading): the production Abaqus Step-3 minimum-increment failure was a
  coupled-mechanical-block equilibration problem at this increment (residual
  plateau ~1e-8 vs the production commit tolerance stationarity 1e-6 / feasibility
  1e-7 recorded in PROPS(11)); the 5e-11 mm displacement increment makes the
  mechanical update at the phase-fixed system essentially a null move, so the
  coupled iteration stalls instead of converging.
- H2: the block-alternating structure (one mechanical Newton step per sweep)
  is too weak; a full coupled Newton with the Kdu/Kud off-diagonal blocks and
  multiple inner mechanical iterations per sweep may be required to reach 1e-12.
- H3: the displacement-locked trial history `max(h0, psi(u))` plus immutable
  increment-15 history bounds freezes the driving-energy floor; the coupled
  state may be a genuinely stiff limit-cycle at this increment rather than
  convergent, in which case a reviewed load-path change (not a tolerance
  change) is the only resolution.

No conclusion among H1–H3 is established by this diagnostic alone; each requires
a separately reviewed hypothesis test. This report is a **bounded negative
result** preserved per the reviewed failure policy (no automatic retry).

## 6. Numerical uncertainty and measurable result

- Uncertainty: whether the increment-16 coupled block admits a solution below the
  original 1e-12 threshold at all under the immutable increment-15 committed
  history, or whether the increment itself is beyond the solvable limit of the
  frozen production formulation at this load path.
- Measurable result achieved: (a) exact first-sweep reproduction of the accepted
  phase-only result; (b) machine-precision mechanical solve at fixed phase
  (5.7e-15…7.1e-15); (c) phase blocks below 1e-12 at all 200 sweeps; (d)
  coupled residual plateau 6.78e-09 → 1.97e-08, quantifying the mechanical
  obstruction; (e) zero PBS, zero frozen-artifact mutation.

## 7. Evidence artifacts (this commit)

| File | SHA-256 |
|---|---|
| `scripts/validation/diagnose_1427568_coupled_block.py` | `FEB19015E97109C8048AB2B4DD7032C9EE8DB3FF01175B5F99E9254449C289D1` |
| `results/validation/evidence_stage_n3_1427568_dc_ext_r1_solve/increment16_1427568_coupled_block.json` | `0B6EE7E19A4544E2840F453DB678A4C0697AFE3779A63C28580C587973C8E6DA` |
| `results/validation/evidence_stage_n3_1427568_dc_ext_r1_solve/fig_1427568_coupled_block.png` | `A4110440A5A6405FF2CA1C75E35D3BAFD10A03087D12850C44D88977CC7EE40F` |

The figure plots the coupled/phase/mechanical residual convergence over the 200
outer sweeps against the 1e-12 threshold and the final damage distribution.
The diagnostic-only arrays (if exported) are nonphysical and must never be used
as a continuation checkpoint.

## 8. Master-goal status

All master criteria remain unmet: no verified fixed-load re-equilibration at
increment 16, no committed restart, no forward crack growth, no multiple-cycle
remesh/transfer evidence at this increment, no physical energy audit of a new
candidate. Master goal **OPEN**. The next operation requires independent
scientific review of this bounded negative result; the diagnostic is not
retried automatically.
