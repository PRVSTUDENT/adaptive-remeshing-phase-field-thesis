"""Level 2 regression adapter composing shared gate V2, parent-LB, and ORCH61 deps.

Strictly delegates checks to:
  - results/validation/shared_acceptance_gate_v2/shared_acceptance_gate_v2.py
  - models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/conformal_f1852_remesher.py
    (with explicit eval_fn from 305_method_c_case3_stage_l_full_scale/stage_l_full_scale.py)
  - models/pandey_kumar_mode1/328_agent5_case3_e2e_campaign/operative_irreversibility_dependency.py
  - models/pandey_kumar_mode1/328_agent5_case3_e2e_campaign/campaign_engine.py
  - results/validation/donor_space_hierarchical_refinement_v1/prolongation_exactness_check.py

Respects ORCH61 dependencies: physical execution MUST remain DEPENDENCY_BLOCKED.
"""
from __future__ import annotations

from pathlib import Path
import importlib
import sys
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
DIR_GATE = REPO_ROOT / "results" / "validation" / "shared_acceptance_gate_v2"
DIR_312_SRC = REPO_ROOT / "models" / "pandey_kumar_mode1" / "312_method_c_case3_n2_n3_hpc" / "src"
DIR_305 = REPO_ROOT / "models" / "pandey_kumar_mode1" / "305_method_c_case3_stage_l_full_scale"
DIR_328 = REPO_ROOT / "models" / "pandey_kumar_mode1" / "328_agent5_case3_e2e_campaign"
DIR_DONOR_SPACE = REPO_ROOT / "results" / "validation" / "donor_space_hierarchical_refinement_v1"

for _p in (str(REPO_ROOT), str(HERE), str(DIR_GATE), str(DIR_312_SRC), str(DIR_305), str(DIR_328), str(DIR_DONOR_SPACE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import shared_benchmark_adapters as sba  # noqa: E402
import shared_acceptance_gate_v2 as gate_v2  # noqa: E402
import conformal_f1852_remesher as cr  # noqa: E402
import stage_l_full_scale as sl  # noqa: E402
import operative_irreversibility_dependency as irr_dep  # noqa: E402
import campaign_engine as ce  # noqa: E402
import prolongation_exactness_check as pec  # noqa: E402


EXP_V1_UEL = (
    REPO_ROOT
    / "models"
    / "pandey_kumar_mode1"
    / "329_agent6_c00_pipeline"
    / "A6_IRR_EXP_OBSTACLE_V1"
    / "restart_variant_rc03_v4_exp_obstacle_v1"
    / "f42_mixed_uel_operative_damage_obstacle_exp_v1.for"
)
RC03_V4_UEL = (
    REPO_ROOT
    / "models"
    / "pandey_kumar_mode1"
    / "333_rc03v4_stage1_hold_dc_v2"
    / "f42_mixed_uel_restart_aware_rc03_v4.for"
)
F1721_UEL = (
    REPO_ROOT
    / "models"
    / "pandey_kumar_mode1"
    / "214_f1720_adapted_mesh"
    / "f1721_proposed_staggered_coupling_uel.for"
)


def audit_experimental_uel_committed_coupling() -> Dict[str, Any]:
    """Verify DEF-04 directly on disk: whether experimental UELs read SV_*_COMMITTED."""
    results: Dict[str, Any] = {}
    for label, path in (
        ("EXP_V1", EXP_V1_UEL),
        ("RC03_V4", RC03_V4_UEL),
        ("F1721_PROPOSED", F1721_UEL),
    ):
        txt = path.read_text(encoding="utf-8", errors="replace")
        has_trial_read = ("SV_H_TRIAL" in txt) or ("SV_PHASE_TRIAL" in txt)
        uses_committed_h = ("SV_H_COMMITTED" in txt and not has_trial_read)
        results[label] = {
            "path": str(path.relative_to(REPO_ROOT)).replace("\\", "/"),
            "exists": path.exists(),
            "reads_trial_arrays": has_trial_read,
            "pure_committed_coupling": uses_committed_h,
            "contains_sv_h_committed": "SV_H_COMMITTED" in txt,
            "contains_sv_phase_committed": "SV_PHASE_COMMITTED" in txt,
        }
    return {
        "def04_unmerged_committed_coupling_in_level2_uels": (
            results["EXP_V1"]["reads_trial_arrays"] or results["RC03_V4"]["reads_trial_arrays"]
        ),
        "details": results,
    }


def run_level2_conservative_parent_lb(
    spec: sba.BenchmarkGeometrySpec,
    donor_mesh: Dict[str, Any],
    donor_d_by_nid: Dict[int, float],
    recv_mesh: Dict[str, Any],
    tol: float = 1.0e-11,
) -> Dict[str, Any]:
    """Execute 312 transfer_conservative_parent_lb supplying explicit 305 eval_fn."""
    eval_fn = lambda n, q, t, d, pts: sl._eval_fe_field_at_points(
        n, q, t, d, pts, bin_size=spec.bin_size
    )
    lb_by_nid, audit = cr.transfer_conservative_parent_lb(
        donor_mesh["nodes"],
        donor_mesh["quads"],
        donor_mesh["tris"],
        donor_d_by_nid,
        recv_mesh["nodes"],
        recv_mesh["quads"],
        recv_mesh["tris"],
        eval_fn=eval_fn,
        tol=tol,
        return_audit=True,
    )
    lb_vals = list(lb_by_nid.values())
    return {
        "case_id": spec.case_id,
        "lb_by_nid": lb_by_nid,
        "lb_min": min(lb_vals) if lb_vals else None,
        "lb_max": max(lb_vals) if lb_vals else None,
        "audit": audit,
    }


def evaluate_level2_gate_and_dependencies(
    spec: sba.BenchmarkGeometrySpec,
    gate_record: Dict[str, Any],
    architecture: str = ce.HOLD_ARCH_SEPARATE,
) -> Dict[str, Any]:
    """Run Shared Acceptance Gate V2, Agent 5 IRR-T12 dependency check, and cycle job planning."""
    gate_result = gate_v2.evaluate_shared_acceptance_gate_v2(gate_record)
    dep_result = irr_dep.evaluate_operative_irreversibility_dependency(repo_root=REPO_ROOT)
    dep_status = "UNBLOCKED" if dep_result["qualified"] else "DEPENDENCY_BLOCKED"
    blocker_cats = [iss["category"] for iss in dep_result["issues"]]
    try:
        irr_dep.require_operative_irreversibility_dependency(repo_root=REPO_ROOT)
    except irr_dep.OperativeIrreversibilityDependencyError as exc:
        dep_status = "DEPENDENCY_BLOCKED"
        dep_err_msg = str(exc)
    else:
        dep_err_msg = ""

    job_plan = ce.derive_cycle_job_plan(
        architecture=architecture,
        hold_datacheck_required=True,
        forward_restart_datacheck_required=True,
    )
    prolongation_q4 = pec.check_q4(trials=50)
    prolongation_t3 = pec.check_t3(trials=50)
    def04_audit = audit_experimental_uel_committed_coupling()

    return {
        "case_id": spec.case_id,
        "shared_gate_v2": gate_result,
        "operative_dependency": {
            "status": dep_status,
            "execution_permitted": bool(dep_result["qualified"]),
            "blocker_categories": blocker_cats,
            "n_blockers": len(dep_result["issues"]),
            "refusal_message": dep_err_msg,
        },
        "cycle_job_plan": job_plan,
        "donor_space_prolongation": {
            "q4_max_abs_err": prolongation_q4["max_abs_error"],
            "t3_max_abs_err": prolongation_t3["max_abs_error"],
        },
        "def04_uel_coupling_audit": def04_audit,
        "case4_requires_f1721_merge": (
            spec.case_id == "Case 4" and def04_audit["def04_unmerged_committed_coupling_in_level2_uels"]
        ),
    }
