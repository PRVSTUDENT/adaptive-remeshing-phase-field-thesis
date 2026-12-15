# Donor-Space-Preserving Local Hierarchical Refinement with Exact Prolongation

**Status:** PROPOSED SUCCESSOR STRATEGY — requires independent scientific review.
**Authorization:** No new mesh alternatives or certification rounds are executed
under the exhausted ORCH57 allowance. Zero PBS; analytical/property check only.
**Evidence basis:** `IRR_T10_STRONGER_CERTIFICATION_COMPARISON.json`,
`IRR_T11_REPEATED_TRANSFER_DISTORTION.json`,
`PROLONGATION_EXACTNESS_CHECK_V1.json`.

## 1. Motivation from IRR-T10 / IRR-T11

IRR-T10 showed that no tested nonmatching receiver mesh is physically qualified:
the fixed receiver retained ~96.8% unresolved area, the wake-refinement
candidate ~65.4% unresolved with ~33.1% certified failure, and the
donor-retained identity control was 100% certified. IRR-T11 showed accumulating
artificial fracture-energy inflation across remesh/transfer cycles
(0.674 -> 1.698 -> 3.503 kN*mm; 125 -> 330 -> 625 mm2 area-weighted inflation).
The failure is not a projection tolerance issue alone: independent regeneration
of the crack wake creates a representation mismatch. The successor strategy is
therefore to refine only inside the donor approximation space so that the
accepted donor field belongs to (or is exactly prolonged into) the receiver
space, while local refinement adds resolution where the next causal event needs
it.

## 2. Core proposal

Given accepted donor mesh M_k and field (u_k, d_k, H_k), construct M_{k+1} by:

1. selecting causal refinement cells from donor-accepted quantities only;
2. applying a local hierarchical subdivision of parent Q4/T3 cells whose child
   geometry and basis are constructed by **isoparametric (Q4) or affine (T3)
   refinement** of the parent cell;
3. carrying donor nodal values and integration-point history into children by
   exact prolongation (Q4/T3) or a declared conservative representation where
   exact GP correspondence is unavailable;
4. closing the mesh conformingly via a graded 2:1 closure or hanging-node
   constraints;
5. re-equilibrating at the same load and committing only after the shared
   acceptance gate.

The accepted donor field is preserved **by construction** in every unrefined
parent cell, and inside a refined parent by exact restriction/prolongation of
its polynomial field space.

## 3. Element compatibility and exact prolongation

### 3.1 Q4 parent-child isoparametric compatibility

Parent reference coordinates (xi, eta) in [-1,1]^2, shape
`N_i = 1/4 (1 + xi_i xi)(1 + eta_i eta)`. Physical map and damage are bilinear:
`x(xi,eta) = sum N_i X_i`, `d(xi,eta) = sum N_i d_i`. Subdividing each
reference direction into halves maps a child reference coordinate affinely to
the parent reference: `xi = a + b xi_c`, `eta = c + d eta_c`. The composition of
a bilinear map with an axis-aligned affine coordinate change is bilinear in the
child coordinates, and child corner values are its nodal values; hence the
child bilinear interpolant equals the parent field identically. The offline
property check found max absolute error **2.22e-16** over 800 samples per child
on a distorted physical Q4. Child physical geometry is isoparametric with the
same bilinear map (child corner coordinates are parent-map images), so the
physical Jacobian remains consistent. Splitting a Q4 into triangles is **not**
exact (`max_abs_error = 0.4` in the property fixture, because the bilinear xy
cross term is outside the T3 linear space); Q4 children must stay Q4.

### 3.2 T3 affine subdivision

On a T3 parent with barycentric coordinates (lambda1, lambda2, lambda3), the
field `d = sum lambda_i d_i` is linear and the physical map is affine.
Midpoint subdivision into four child triangles uses affine child-to-parent
barycentric maps; the restriction of a linear function is linear on each child
and is exactly reproduced by child nodal interpolation. The property check
found max error **2.22e-16** over 800 samples per child. Child geometry is
affine and conforming along shared edges.

### 3.3 Mixed interfaces and conforming closure

- **Hanging nodes:** local refinement of one element creates hanging nodes on
  shared coarse edges. Prefer 2:1 graded refinement with a conforming closure
  layer (quarter-point/transition split patterns for Q4; edge-bisected T3
  closure) to keep the mesh a standard conforming FE mesh. Where a hanging
  node remains, enforce constraints for both displacement and phase fields with
  Abaqus `*EQUATION`/`*MPC`: fine-edge value equals the coarse-edge linear
  interpolation; for Q4 edges the coarse trace is linear in the edge parameter,
  so the constraint is exact. Apply the same constraint transfer to phase-field
  lower bounds/obstacle values and verify no double-counting of energy.
- **T3/Q4 interfaces:** preserve element type across the interface by
  construction (Q4 parents produce Q4 children; T3 parents produce T3
  children). Do not use Q4-to-T3 splitting to force conformity; if a mixed
  mesh is inherited from the donor, keep its original element types and refine
  each parent in its own space.

## 4. Exact damage and displacement prolongation

For every child node `j`: `u_child,j = u_parent(x_child,j)`,
`d_child,j = d_parent(x_child,j)` using the parent element's shape functions.
For unrefined cells, values and connectivity are copied byte/bit-exactly.
Lower-bound obstacle values are prolonged with the same parent polynomial and,
if needed, lifted conservatively (`child_lb >= prolonged_donor`) with a
certified nonnegative margin allocated inside the shared 1e-7 budget. This
preserves the crack wake exactly in the donor approximation space and removes
the projection error that dominated IRR-T10.

## 5. Committed integration-point history transfer and energy quadrature

- **History representation:** the donor history is an integration-point field,
  not a nodal polynomial. Two acceptable constructions are proposed:
  1. **Nested quadrature mapping:** each child integrates at points obtained by
     splitting the parent quadrature rule (e.g. 2x2 Gauss parent -> 4x4/child
     compatible rule) so child GP locations map directly to parent reference
     coordinates; for history, evaluate a declared conservative parent-GP
     reconstruction (parent-extrema lower bound or piecewise parent-cell
     constant on the mapped preimage) and record the reconstruction class.
  2. **Parent-cell history container:** carry parent GP values as the
     authoritative committed container and integrate children by parent-mapped
     quadrature weights until the next accepted commit, explicitly labelling
     reconstructed history.
- **Quadrature consistency:** for affine/parallelogram parent cells, the child
  isoparametric map is affine and standard Gauss rules reproduce the parent
  polynomial energy exactly at sufficient order; for distorted Q4 the inverse
  map is rational, so quadrature order and energy consistency must be checked
  against a high-order reference and any energy delta reported, not silently
  accepted. The acceptance gate's 1e-7 balance residual and registered energy
  continuity check apply unchanged.
- **Provenance:** history is AUTHENTIC_COMMITTED only when the parent accepted
  checkpoint and mapped quadrature provenance are authenticated; otherwise it
  is explicitly marked reconstructed/TRIAL_PROXY and rejected by the shared
  acceptance gate.

## 6. Compatibility with Abaqus native refinement capabilities

Abaqus/Standard does not expose general in-solve dynamic h-refinement of a UEL
mesh with arbitrary user state transfer. The strategy is therefore executed
between solver jobs: an offline deterministic mesh/deck generator produces the
refined mesh and `*INITIAL CONDITIONS`/state records, and Abaqus handles the
resulting conforming mesh with `*EQUATION`/`*MPC` constraints where needed.
The solver remains serial-only for the frozen UEL. Native `*RESTART` is not
assumed to carry the experimental obstacle payload until separately qualified;
the committed-state snapshot/receipt contract (Agent 6 v3/RC03) is the
provenance interface. No production deployment is implied.

## 7. Preservation of donor crack wake and causal marking

- **Wake preservation:** because refinement is inside the donor parent space,
  all donor wake element fields and history transfer exactly on unrefined and
  refined Q4/T3 parents; no independent remeshing of the wake is performed.
- **Causal marking:** markers are computed only from the accepted donor state
  at the donor cutoff: accepted damage `d` at GP/nodes, history `H`, MISESERI
  or gradient/error indicators, and the accepted crack-tip/ligament locations.
  No later frame, historical damage contour, or manually seeded future crack
  corridor is used. Refinement zones expand only as the accepted wake/front
  grows.
- **Mesh growth control:** allow at most a bounded number of hierarchical
  refinement levels per cycle (initially one level, 2:1 graded closure), track
  element count, minimum Jacobian, aspect ratio and DOF count, and permit
  coarsening only where donor history/damage is below a declared threshold and
  never in the accepted wake. Reject cycles whose mesh-quality or growth budget
  is exceeded.

## 8. Reusability across Cases 1, 2, 3 and 4

The same parent-child templates, prolongation operators, history container and
acceptance-gate schema apply to all cases:
- Case 1 (single notch): one active wake/tip hierarchy.
- Case 2 (off-axis hole): wake plus secondary nucleation/deflection hierarchy.
- Case 3 (hole/ligaments): multiple interacting lobes with hole avoidance.
- Case 4 (five-hole multi-ligament): multiple simultaneous fronts/ligaments
  and coalescence, represented as a union of causal marked zones in the same
  hierarchy; no per-case numerical algorithm.

No case-specific transfer or refinement operator is introduced.

## 9. Required qualification plan (proposed; not executed)

1. Offline property tests: exact prolongation Q4/T3 (already demonstrated to
   ~2.22e-16), hanging-node constraint consistency (patch test for u and d),
   quadrature/energy consistency on distorted Q4 and affine T3, repeated
   hierarchical cycles (mesh growth and wake preservation).
2. Manufactured donor-space transfer fixtures including wake elements with
   reference GP history and damaged cracks, checked against the shared
   acceptance gate V2 (1e-7 pointwise tolerance, no healing, bounds, complete
   continuum certification, authenticated committed history).
3. Single bounded two-cycle offline comparison against the exhausted fixed-mesh
   baseline **only after** independent scientific review and a new bounded
   authorization; the ORCH57 allowance is exhausted and is not reused.
4. Native qualification of obstacle/restart/holding interfaces remains a
   separate dependency before any physical campaign execution.
