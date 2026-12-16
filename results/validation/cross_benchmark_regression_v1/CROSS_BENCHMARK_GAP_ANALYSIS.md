# Cross-Benchmark Gap Analysis — Case 3 Fixes vs Historical Cases 1, 2, and 4

**Authority:** `CROSS_BENCHMARK_AUDIT_MATRIX.md`, `SHARED_REGRESSION_REQUIREMENTS_V1.json`, `CASE3_C01_C06_CHRONOLOGICAL_FIX_REGISTER.json`.  
**PBS jobs / retries / production edits:** `0 / 0 / false`.

## 1. Key Source Audit Findings

1. **Legacy `291`/`292` Defects Verified in Source**:
   - `models/pandey_kumar_mode1/291_method_c_case1/case1_single_job_orchestrator.py` (`:312-385`) and `292_method_c_case2/case2_single_job_orchestrator.py` (`:310-385`) use nearest-GP/nearest-node transfer without nodal displacement (`u1, u2`) transfer or isoparametric `convex_clamp`.
   - `291` (`:972, :981`) and `292` (`:956-965`) use scalar global-max `zero_healing_pass` (`terminal_d_max >= donor_d_max - 1e-4`), which masked `1805` local GP healing violations in Case 2 (`min_delta_d = -0.0010639429`).
2. **Level 1 (`290` C01-C06 Lineage) Geometry Trap & Capabilities**:
   - `models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py` provides binned inverse-Q4/T3 `transfer_nodal_fields` and `transfer_gp_history(..., limiter_mode="convex_clamp")`, Step-1 Hold + Step-2 RIKS, and couples cleanly with `325` `continuation_state_machine.py`, `rf_pipeline.py`, `n2_execution_guard.py`, and `F1852` `select_driver`.
   - **Geometry-adapter requirement:** `transfer_nodal_fields` and `transfer_gp_history` default to `slit_y=70.0, slit_a0=10.0, bin_size=2.5` (Case 3 `65x120 mm` plate). Calling them directly on `1x1 mm` Case 1/2/4 plates misclassifies every node (`x <= 1.0 <= 10.0`, `y < 70.0`) into the lower slit flank!
3. **Level 2 (`312`/`328`/`329`/`333`/Gate V2) Source Findings**:
   - `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/conformal_f1852_remesher.py:749` imports non-existent `306_method_c_case3_full_geom/stage_l_full_geometry_transfer.py` if `eval_fn=None`; callers MUST supply `eval_fn=sl._eval_fe_field_at_points` from `305_method_c_case3_stage_l_full_scale/stage_l_full_scale.py`.
   - **Critical Defect DEF-04 (Case 4 Blocker):** Both `f42_mixed_uel_restart_aware_rc03_v4.for` (`92D1A3EC`, lines `766/839/1054/1111`) and `f42_mixed_uel_operative_damage_obstacle_exp_v1.for` (`AB5267E1`, lines `901/996/1211/1288`) still read `SV_H_TRIAL` and `SV_PHASE_TRIAL` in element loops instead of `SV_H_COMMITTED` / `SV_PHASE_COMMITTED` (`f1721_proposed_staggered_coupling_uel.for`, `2ECEB8B3`).
   - Physical execution under `328/operative_irreversibility_dependency.py` refuses fail-closed as `DEPENDENCY_BLOCKED`.

## 2. Summary Disposition Matrix (R01–R12 × Cases 1, 2, 4)

Allowed dispositions: `ALREADY_PRESENT`, `ABSENT`, `APPLICABLE_NOT_INTEGRATED`, `APPLICABLE_NOT_QUALIFIED`, `REQUIRES_GEOMETRY_ADAPTER`, `CANNOT_RESOLVE_ORIGINAL_DEFECT`.

| Req | Requirement | Case 1 (L1 / L2) | Case 2 (L1 / L2) | Case 4 (Five-Hole) (L1 / L2) |
|---|---|---|---|---|
| `R01` | Damage bounds (`<=1e-7`) | `CANNOT_RESOLVE_ORIGINAL_DEFECT` / `APPLICABLE_NOT_QUALIFIED` | `CANNOT_RESOLVE_ORIGINAL_DEFECT` / `APPLICABLE_NOT_QUALIFIED` | `CANNOT_RESOLVE_ORIGINAL_DEFECT` / `APPLICABLE_NOT_QUALIFIED` |
| `R02` | Pointwise irreversibility (`1e-7`) | `ABSENT` / `APPLICABLE_NOT_QUALIFIED` | `CANNOT_RESOLVE_ORIGINAL_DEFECT` / `APPLICABLE_NOT_QUALIFIED` | `CANNOT_RESOLVE_ORIGINAL_DEFECT` / `APPLICABLE_NOT_QUALIFIED` |
| `R03` | Continuum cross-mesh (`100%`) | `CANNOT_RESOLVE_ORIGINAL_DEFECT` / `APPLICABLE_NOT_QUALIFIED` | `CANNOT_RESOLVE_ORIGINAL_DEFECT` / `APPLICABLE_NOT_QUALIFIED` | `CANNOT_RESOLVE_ORIGINAL_DEFECT` / `APPLICABLE_NOT_QUALIFIED` |
| `R04` | Committed history provenance | `CANNOT_RESOLVE_ORIGINAL_DEFECT` / `APPLICABLE_NOT_QUALIFIED` | `CANNOT_RESOLVE_ORIGINAL_DEFECT` / `APPLICABLE_NOT_QUALIFIED` | `CANNOT_RESOLVE_ORIGINAL_DEFECT` / `CANNOT_RESOLVE_ORIGINAL_DEFECT` (DEF-04) |
| `R05` | History transfer & parent-LB | `REQUIRES_GEOMETRY_ADAPTER` / `APPLICABLE_NOT_INTEGRATED` | `REQUIRES_GEOMETRY_ADAPTER` / `APPLICABLE_NOT_INTEGRATED` | `REQUIRES_GEOMETRY_ADAPTER` / `APPLICABLE_NOT_INTEGRATED` |
| `R06` | Displacement / BC consistency | `REQUIRES_GEOMETRY_ADAPTER` / `APPLICABLE_NOT_QUALIFIED` | `REQUIRES_GEOMETRY_ADAPTER` / `APPLICABLE_NOT_QUALIFIED` | `REQUIRES_GEOMETRY_ADAPTER` / `APPLICABLE_NOT_QUALIFIED` |
| `R07` | Fixed-load hold (`<=5%`) & RIKS | `ALREADY_PRESENT` / `APPLICABLE_NOT_QUALIFIED` | `ALREADY_PRESENT` / `APPLICABLE_NOT_QUALIFIED` | `REQUIRES_GEOMETRY_ADAPTER` / `CANNOT_RESOLVE_ORIGINAL_DEFECT` (DEF-04) |
| `R08` | Energy balance (`<=5%`, `1e-7`) | `ABSENT` / `APPLICABLE_NOT_QUALIFIED` | `ABSENT` / `APPLICABLE_NOT_QUALIFIED` | `ABSENT` / `APPLICABLE_NOT_QUALIFIED` |
| `R09` | Accepted inc & rollback | `APPLICABLE_NOT_INTEGRATED` / `APPLICABLE_NOT_QUALIFIED` | `APPLICABLE_NOT_INTEGRATED` / `APPLICABLE_NOT_QUALIFIED` | `APPLICABLE_NOT_INTEGRATED` / `CANNOT_RESOLVE_ORIGINAL_DEFECT` |
| `R10` | Restart serialization parity | `ABSENT` / `APPLICABLE_NOT_QUALIFIED` | `ABSENT` / `APPLICABLE_NOT_QUALIFIED` | `ABSENT` / `APPLICABLE_NOT_QUALIFIED` |
| `R11` | Causal donor-only marking | `ALREADY_PRESENT` / `APPLICABLE_NOT_QUALIFIED` | `ALREADY_PRESENT` / `APPLICABLE_NOT_QUALIFIED` | `REQUIRES_GEOMETRY_ADAPTER` / `APPLICABLE_NOT_QUALIFIED` |
| `R12` | Severance topology & reference | `REQUIRES_GEOMETRY_ADAPTER` / `APPLICABLE_NOT_INTEGRATED` | `REQUIRES_GEOMETRY_ADAPTER` / `APPLICABLE_NOT_INTEGRATED` | `CANNOT_RESOLVE_ORIGINAL_DEFECT` / `CANNOT_RESOLVE_ORIGINAL_DEFECT` |

## 3. Operational Conclusion for Tasks 3 & 4

- **What Level 1 (`290` + `325` + `F1852`) CAN fix for Cases 1/2/4 once given thin geometry/topology adapters:** binned inverse-Q4/T3 nodal displacement transfer, `convex_clamp` GP history transfer, slit/no-slit isolation, causal donor-only `select_driver`, Step-1 Hold + Step-2 RIKS + schema-v2 RF recovery, workflow continuation state machine, and graph-based severance/multi-ligament completion tracking (with uncapped causal cycles for Case 4).
- **What Level 1 CANNOT fix:** CE8D damage bounds overshoot/undershoot (`R01`), pointwise wake healing (`R02`), continuum cross-mesh certification (`R03`), thermodynamic energy gates (`R08`), native UEL restart serialization (`R10`), and Case 4's trial-coupling barrier (`DEF-04`). Those require Level 2 + native qualification + `F1721` merge.
