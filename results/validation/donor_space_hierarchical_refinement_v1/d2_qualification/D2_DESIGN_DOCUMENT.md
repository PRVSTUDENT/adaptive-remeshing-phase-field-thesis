# D2 Design Qualification - Donor-Space-Preserving Hierarchical Refinement

- Operation: `METHOD_C_DONOR_SPACE_HIERARCHICAL_DESIGN_QUALIFICATION_V1` (ORCH61 Decision D2)
- Authority: `project_coordination/async_multi_agent/ORCH61_VALIDATED_REVIEW_OUTCOME_20261216.json`
- Disposition: **APPROVE** for bounded offline design and manufactured property qualification
- Limits honoured: 1 design operation, <=2 manufactured cycles per fixture, **0 physical receiver mesh candidates**, 0 additional ORCH57 certification rounds, **0 PBS**, coarsening **disabled**
- Frozen UEL `CE8D5EDC...`, EXP_V1 parent `AB5267E1...` and job 1424916 untouched

## Measured results (executed, not asserted)

`python -m pytest d2_qualification/test_d2_manufactured_fixtures.py -q` -> **9 passed**.

| Fixture | Measured |
|---|---|
| Distorted valid Q4 parent, exact child mappings | max abs error **2.220e-16**, positive Jacobian at all GPs |
| T3 affine subdivision | max abs error **2.220e-16** |
| Two consecutive refinement cycles | cycle 1 **2.220e-16**, cycle 2 **2.220e-16** |
| History reconstruction bias (parent GPs 0.20/0.55/0.61/0.90) | mean **0.565000**, max **0.900000**, gap **0.335000** |
| Distorted-Q4 quadrature, 2x2 vs 6x6 | **2.353532e-01** vs **1.192508e+00**, relative difference **8.026e-01** |

The quadrature number is the important negative result: on a distorted Q4 the 2x2
Gauss rule underestimates the quadratic energy functional by ~80% relative to a
6x6 reference. Exact nodal prolongation therefore does **not** imply exact energy
transfer. This is reported as a limitation, not corrected by tuning.

## Resolution of the ORCH61 D2 findings

### D2-F01 - history is not exactly preserved by exact nodal prolongation
Accepted. Primary fields (u, d) are prolonged exactly because they are nodal
polynomials. Committed history is an **integration-point** field with no exact
nodal representation. The implementation therefore labels every history value
with a declared reconstruction class (`RECONSTRUCTED_MEAN_NONCONSERVATIVE`,
`RECONSTRUCTED_MAX_CONSERVATIVE`, `RECONSTRUCTED_MIN_LOWER_BOUND`) and never
reports it as exact.

### D2-F02 - child quadrature locations do not coincide with parent Gauss points
Accepted and implemented. `child_gauss_points_q4()` maps child GPs into the
parent reference frame through the same affine child map, so every child GP has a
declared parent reference location. Where that location is not a parent GP, the
value is reconstructed by the declared policy, with its limitations recorded.

### D2-F03 - parent min/max are not exact history; quantify the bias
Quantified, not described. For the fixture distribution the maximum policy
overstates the mean by **0.335000** and the mean policy understates the maximum
by the same amount. The maximum policy prevents healing but injects artificial
driving force; the mean policy is unbiased but can heal. Neither is called exact.

### D2-F04 - a 2:1 hierarchy does not automatically give a conforming all-Q4 mesh
Accepted. The existing Package 312 operator
(`scripts/.../conformal_f1852_remesher.py::refine_mesh_conformal_once`) is
closed-conforming by construction (zero hanging nodes; Q4 red split, 2-quad
split, centroid T3 transitions; T3 1/2/3-edge splits) and validates manifold
boundary loops. Mixed Q4/T3 interfaces are handled by refining each parent in its
own space (fixture 3), never by Q4->T3 conversion. Hanging-node closure remains a
supported alternative with the explicit constraints below.

### D2-F05 - hanging constraints and obstacle enforcement are one system
Accepted. `constrained_system_feasible()` now checks all three conditions
together: the slave's own bound, that the slave value **equals** the master
combination, and that no master violates its bound. `projected_lb_under_constraints()`
propagates bounds to a fixed point so a slave lower bound cannot be enforced
independently of the masters that carry it. The first version of this reference
operator checked only master bounds and was found insufficient by its own
fixture; that defect and its correction are recorded rather than hidden.

### D2-F06 - coarsening disabled
Honoured: `coarsening_authorized=false`. No coarsening operator is implemented in
this qualification, and a small-damage threshold is explicitly not treated as
proof that the donor space, history or energy are preserved.

### D2-F07 - exact preservation of an inadmissible donor is not admissibility
Accepted. Fixture 8 refuses a donor that overshoots the registered upper bound
(1.2) and refuses a donor showing healing. Prolongation preserves defects as
faithfully as valid fields, so admissibility must be checked on the donor
*before* prolongation, and historical overshoot, healing and TRIAL_PROXY history
remain blockers.

### D2-F08 - donor boundary geometry takes precedence over CAD projection
Accepted as a design rule. Child geometry is generated only as parent-map images
(fixture 1 uses the distorted parent map directly). There is no CAD re-projection
in this qualification; projecting new nodes onto CAD boundaries is a separate
geometry-relocation operation requiring separate transfer analysis.

## Proposed error-budget allocation (within the registered 1e-7)

| Source | Allocated | Basis |
|---|---|---|
| Primary-field prolongation roundoff | 1e-14 | measured 2.22e-16 with margin |
| History reconstruction (declared class) | reported, **not** silently charged | bias is policy-dependent and must be declared |
| Quadrature difference | reported separately | measured up to ~80% of a quadratic functional on distorted Q4 |
| Hanging/obstacle constraint consistency | 0 (exact tie) | constrained system must be satisfied, not approximated |

The history and quadrature contributions are deliberately **not** absorbed into
the 1e-7 budget by assumption; they are declared and must be justified per cycle
in any future physical proposal.

## What remains unresolved

- No physical receiver mesh was generated (not authorized; 0 permitted).
- History reconstruction is a declared approximation, not exact.
- Quadrature energy error on distorted Q4 is large and not yet bounded by a
  certified rule.
- Committed-history provenance remains TRIAL_PROXY in the 290 lineage.
- The reference operators are offline design code, not production, and are not
  integrated into any orchestrator.
