# Case 4 (Seven-Hole) first remesh cycle from V7C donor — PREPARATION AND ADMISSIBILITY ASSESSMENT (2026-12-17)

**Trigger**: HND-023 (APPROVE / CONTINUE) — "In parallel prepare Case 4 first remesh cycle from V7C donor state, documenting G2/G6 donor fails and why they do/don't block transfer."
**Status**: ASSESSMENT + REQUIRED PREPARATION ONLY. No receiver mesh built, no package, no PBS. Honest gap.

## V7C donor state (1429962.mmaster02, Exit 0, 00:29:05)
- Mesh: 2688 nodes, 2566 elements (2465 Q4 + 101 T3), 7 holes; frozen EXP_V5_R2 UEL 3DCE168B.
- Terminal checkpoint: Step 1 (single step), inc 2000, t=1.0, `u2_hold=0.006500 mm`, `rf2=0.557348 kN`, `max_dn_c=1.0`, `x_tip(d>=0.5)=0.774 mm` (crack propagated past the hole row); hold 201 increments with dt=0.0005 (finer near-peak).
- Provenance: `G_CKPT_AUDIT_1429962_C4_V7C_COSINE_HOLD.json` (schema P0_CASE1_DONOR_V4_SIX_GATE_AUDIT_V2).

## Donor gate status and admissibility for transfer
| Gate | Result | Does it block a remesh transfer? |
|---|---|---|
| G1 newly committed mechanical equilibrium | **PASS** (max free-dof residual 4.18e-8 kN; global RF2 sum −1.60e-8 kN) | **Precondition satisfied** (donor is in mechanical equilibrium). |
| G2 committed phase KKT stationarity | **FAIL** (`max_phase_kkt_residual = 5.9579e-6 kN*mm` vs tolerance 1e-6; 2358 lower-active, 1 upper-active; 0 sign violations) | **Not a provenance blocker, but a quality caveat**: the committed phase state is not a strict KKT point (~6x tolerance). A transfer/re-equilibration hold starting from it may show residual-driven evolution; must be watched under the ±5 % RF2 hold gate (ROLLBACK-ON-GATE-BREACH). Whether it is a hard precondition is a review decision, not assumed here. |
| G3 100 % accepted increments, irreversibility, bounds | **PASS** (100 % accepted; 0 healing; bounds pass) | **Precondition satisfied** (history is monotone; snapshot valid). |
| G4 authenticated 64-bit snapshot provenance | **PASS** (snapshot/receipt digest + obstacle conn/artifact digests match) | **Precondition satisfied** (authenticated donor state; required for any transfer). |
| G5 causal damage trigger & incomplete fracture | **PASS** (`max_dn_c=1.0 >= 0.50`, trigger satisfied; `x_tip=0.774`) | **Trigger satisfied** — this is the gate V6 failed (0.4957) and the reason V7C was created. |
| G6 explicit incremental energy accounting | **FAIL overall**: ramp incremental `3.784e-5` and cumulative `−2.516e-4` kN·mm exceed 1e-7; **hold incremental 2.90e-10 / cumulative −1.84e-9 PASS**; fixed-stiffness diagnostic identity 1.98e-10 | **Not a state-field provenance failure; does not block transfer of (u,d,H)**, but the ramp's incremental `SV_E_ELAS/SV_E_FRAC` accounting drifted (consistent with a large snap during the ramp: RF2 fell from V6 0.8038 to 0.5573 kJ at u2 0.0065). Use the hold (PASS) region's energy accounting and do not claim ramp energy consistency. |

**Assessment summary**: G1/G3/G4/G5 pass, so the V7C snapshot is an authenticated, mechanically equilibrated, causal-trigger-satisfied donor. G2 (KKT residual 6x tolerance) and G6 ramp (incremental/cumulative energy split drift) are quality failures that do not forbid field transfer but imply the donor is a slightly-off-equilibrium, post-snap state. Under ROLLBACK-ON-GATE-BREACH the first re-equilibration hold MUST pass ±5 % RF2 or be rejected; if it fails, rollback/halve per protocol and/or choose a pre-peak causal cutoff.

## Preparation steps still needed for the first Case 4 remesh cycle (not done)
1. Causal donor cutoff: decide whether to transfer from V7C terminal (post-snap, max_d 1.0) or from a pre-peak/early-trigger cutoff (max_d 0.30-0.50) in the 1429962 history; early trigger is consistent with Case 1/Case 2 proven recipe and avoids the post-snap transfer risk.
2. Conforming 0-tie receiver mesh for the 7-hole geometry: the Case 2 `build_ratio_cavity_mesh` needs a hole-free simple rectangular cavity box (the Case 4 domain has 7 holes; a box must avoid enclosing them and preserve hole-interior protection `min_node_radius >= r - 1e-7`); also circle-boundary detection / arc snapback (`snapmod.apply_arc_snapback_on_ref_out`) and slit flank handling for any slot/notch in Case 4 must be verified. Not yet built/tested.
3. Transfer operator: current `cgr.transfer_donor_state_to_conforming_mesh` (with the HND-022 flank-aware fix) + hole checks; verify Case 4 offline transfer checks (`bc2.run_offline_checks`-equivalent / `osh.RealMixedReeqBackend` single-pass and coupled) before any package.
4. Hold re-equilibration at donor u2 with RF2 continuity gate ±5 % (ROLLBACK-ON-GATE-BREACH), per-cycle metrics, DC-once -> SOLVE-on-Exit-0.
