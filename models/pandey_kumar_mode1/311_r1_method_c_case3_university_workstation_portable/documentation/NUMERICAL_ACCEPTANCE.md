# Numerical Acceptance Criteria (Stage N1 Frozen Stage N Contract)

All thresholds match `configuration/acceptance_criteria.json` (copied bitwise from frozen Stage N Package 307):

- **Model**: 4,671 physical elements (4,542 U11 Q4 + 129 U13 T3), 4,813 nodes (`N_RP` master + 4,812 U5 constrained nodes), 18,297 Gauss points, preserved UEL `f42_mixed_uel_v3_r2.for` (`DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E`).
- **Loading Schedule**: Step-1 STATIC `0.05 mm` -> Step-2 RIKS stopping target `0.0575 mm`.
- **N1-ENDPOINT-01**: Abaqus `THE ANALYSIS HAS COMPLETED SUCCESSFULLY`, zero Step-2 max-increment exhaustion (`n_step2 < 250`), and documented RIKS attainment `u2 >= 0.0575 - 1e-4 mm`.
- **Coupled Increment Residuals**:
  - Phase stationarity inf-norm `<= 1e-6 kN mm`
  - U5 complementarity `phi` inf-norm `<= 1e-6 kN mm`
  - Mechanical free-DOF / Dirichlet RF / RP coupling residuals `<= 1e-7 kN`
  - `*EQUATION` MPC kinematic error `<= 1e-12 mm`
- **N1-RAW-BOUNDS-01**: General N1 coupled pass allows solver feasibility tolerance `1e-7`, whereas **N2 eligibility requires exact raw terminal damage `0.0 <= d <= 1.0`** without silent clipping or normalization.
- **Stop Boundary**: No N2 remeshing/transfer runs occur on the workstation until Muse reviews `results/N1_INDEPENDENT_REVIEW_HANDOFF.json` and approves conditional N2 (`configuration/N2_CONDITIONAL_REQUIREMENTS.json`).
