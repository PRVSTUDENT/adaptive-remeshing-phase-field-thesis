"""Level 1 regression adapter reusing the exact Case 3 C01-C06 workflow.

Strictly delegates numerical transfer, causal F1852 selection, continuation
classification, RF recovery/continuity, and completion topology to the shared
Case 3 modules without copying or inventing benchmark-specific algorithms.
"""
from __future__ import annotations

from pathlib import Path
import importlib
import sys
from typing import Any, Dict, Iterable, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
DIR_290 = REPO_ROOT / "models" / "pandey_kumar_mode1" / "290_method_c_case3"
DIR_325 = REPO_ROOT / "models" / "pandey_kumar_mode1" / "325_c22_restart_investigation"

for _p in (str(REPO_ROOT), str(HERE), str(DIR_290), str(DIR_325)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import shared_benchmark_adapters as sba  # noqa: E402
from scripts.remeshing import generalized_2d_adaptive_framework_driver_selection_f1852 as f1852  # noqa: E402


def run_level1_transfer_cycle(
    spec: sba.BenchmarkGeometrySpec,
    donor_mesh: Dict[str, Any],
    donor_u: Dict[int, Tuple[float, float]],
    donor_d: Dict[int, float],
    donor_gp_h: Dict[Tuple[int, int], float],
    receiver_mesh: Dict[str, Any],
    raw_gp_d: Optional[Dict[Tuple[int, int], float]] = None,
    native_gate: Optional[Dict[str, Any]] = None,
    use_case3_defaults_for_diag: bool = False,
) -> Dict[str, Any]:
    """Execute Level 1 (C01-C06) state transfer and F1852 causal driver selection."""
    orch = sba.import_case3_orchestrator()
    slit_y = 70.0 if use_case3_defaults_for_diag else (spec.slit_y if spec.slit_y is not None else 0.5)
    slit_a0 = 10.0 if use_case3_defaults_for_diag else spec.slit_a0
    bin_size = 2.5 if use_case3_defaults_for_diag else spec.bin_size

    recv_u, recv_d = orch.transfer_nodal_fields(
        donor_mesh,
        donor_u,
        donor_d,
        receiver_mesh,
        slit_y=slit_y,
        slit_a0=slit_a0,
        bin_size=bin_size,
    )
    recv_gp_h = orch.transfer_gp_history(
        donor_mesh,
        donor_gp_h,
        receiver_mesh,
        limiter_mode="convex_clamp",
        slit_y=slit_y,
        slit_a0=slit_a0,
        bin_size=bin_size,
    )

    nodal_vals = list(donor_d.values())
    signal_vals = list(raw_gp_d.values()) if raw_gp_d else nodal_vals
    n_ge_core = sum(1 for v in signal_vals if float(v) >= f1852.D_CORE)
    signal = {
        "max_damage": max(signal_vals) if signal_vals else 0.0,
        "fraction_ge_core": (float(n_ge_core) / len(signal_vals)) if signal_vals else 0.0,
        "d_core": f1852.D_CORE,
    }
    selected_driver = f1852.select_driver(signal, native_gate or {"accepted": False})

    expected_gps = len(receiver_mesh["quads"]) * 4 + len(receiver_mesh["tris"])
    h_vals = list(recv_gp_h.values())
    rd_vals = list(recv_d.values())

    return {
        "case_id": spec.case_id,
        "adapter_params": {"slit_y": slit_y, "slit_a0": slit_a0, "bin_size": bin_size},
        "selected_driver": selected_driver,
        "raw_signal_d_max": signal["max_damage"],
        "nodal_projected_d_max": max(nodal_vals) if nodal_vals else None,
        "receiver_node_count": len(recv_u),
        "receiver_d_min": min(rd_vals) if rd_vals else None,
        "receiver_d_max": max(rd_vals) if rd_vals else None,
        "receiver_gp_count": len(recv_gp_h),
        "expected_gp_count": expected_gps,
        "gp_coverage_complete": len(recv_gp_h) == expected_gps,
        "h_min": min(h_vals) if h_vals else None,
        "h_nonnegative": (min(h_vals) >= 0.0) if h_vals else False,
        "recv_u": recv_u,
        "recv_d": recv_d,
        "recv_gp_h": recv_gp_h,
    }


def evaluate_level1_cycle_continuation(
    spec: sba.BenchmarkGeometrySpec,
    solver_verdict: str,
    accepted_beyond_donor: bool,
    tip_history: List[Tuple[float, float]],
    u_progress_mm: float,
    donor_rf_kN: Optional[float],
    hold_rf_record: Dict[str, Any],
    raw_bounds_and_irrev: Optional[Dict[str, float]] = None,
    elem_damage_after: Optional[Dict[int, float]] = None,
    mesh: Optional[Dict[str, Any]] = None,
    recent_states: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Run Level 1 RF pipeline, continuation state machine, arc tracker, and completion check."""
    orch = sba.import_case3_orchestrator()
    csm = importlib.import_module("continuation_state_machine")
    rfp = importlib.import_module("rf_pipeline")

    rf_status, rf_detail = rfp.validate_rf_record(hold_rf_record)
    rf_provenance_ok = (rf_status == "VALID")
    hold_rf_kN = hold_rf_record.get("terminal_rf2_kN")
    cont_ok, cont_delta_pct = rfp.force_continuity_ok(rf_status, donor_rf_kN, hold_rf_kN, tol_frac=0.05)

    notch_root = spec.notch_root if spec.notch_root is not None else (0.0, 0.5)
    arc_len = orch.compute_cumulative_crack_arc_length(tip_history, notch_root=notch_root)
    arc_progress = arc_len > 0.0

    # Level 1 cannot self-certify raw bounds or pointwise irreversibility under CE8D.
    strict_irrev_gap = False
    if raw_bounds_and_irrev is not None:
        d_min = raw_bounds_and_irrev.get("d_min", 0.0)
        d_max = raw_bounds_and_irrev.get("d_max", 0.0)
        min_dd = raw_bounds_and_irrev.get("min_delta_d", 0.0)
        strict_irrev_gap = (d_min < -1.0e-7) or (d_max > 1.0 + 1.0e-7) or (min_dd < -1.0e-7)

    completion_info = None
    completion_candidate = False
    if mesh is not None and elem_damage_after is not None:
        completion_info = sba.evaluate_benchmark_completion(spec, mesh, elem_damage_after, damage_threshold=0.95)
        completion_candidate = bool(completion_info["complete_fracture_topology_met"])

    transfer_gate_ok = bool(cont_ok)
    sm_classification, sm_may_advance, sm_reason = csm.classify_cycle(
        solver_verdict=solver_verdict,
        accepted_beyond_donor=accepted_beyond_donor,
        arc_progress=arc_progress,
        u_progress_mm=u_progress_mm,
        transfer_gate_ok=transfer_gate_ok,
        rf_provenance_ok=rf_provenance_ok,
        resource_limited=False,
        completion_candidate=completion_candidate,
    )
    may_remesh = csm.may_remesh_at_same_state(recent_states or [])

    return {
        "case_id": spec.case_id,
        "rf_status": rf_status,
        "rf_detail": rf_detail,
        "force_continuity_ok": cont_ok,
        "force_delta_pct": cont_delta_pct,
        "cumulative_arc_length_mm": arc_len,
        "state_machine_classification": sm_classification,
        "may_advance_cycle": sm_may_advance,
        "state_machine_reason": sm_reason,
        "may_remesh_at_same_state": may_remesh,
        "completion_info": completion_info,
        "strict_1e7_defect_detected": strict_irrev_gap,
        "level1_limitations": [
            "Frozen CE8D solves without operative damage obstacle or strict 1e-7 pointwise certification.",
            "No thermodynamic energy balance gate or native restart COMMON serialization.",
            "Case 4 trial-coupling convergence barrier at uy~0.00566 mm remains unresolved under CE8D.",
        ],
    }


def evaluate_case4_causal_cycle_requirement(ligaments_broken_per_cycle: List[List[str]]) -> Dict[str, Any]:
    """Determine Case 4 adaptive cycles causally rather than imposing an arbitrary 5-cycle cap."""
    required_lids = {lig.ligament_id for lig in sba.CASE4_SPEC.ligaments}
    seen: set = set()
    cycles_to_coalescence = 0
    for cycle_idx, newly_broken in enumerate(ligaments_broken_per_cycle, start=1):
        seen.update(newly_broken)
        cycles_to_coalescence = cycle_idx
        if required_lids.issubset(seen):
            break
    return {
        "case_id": "Case 4",
        "fixed_cycle_cap": sba.CASE4_SPEC.fixed_cycle_cap,
        "arbitrarily_capped_at_5": False,
        "cycles_evaluated": len(ligaments_broken_per_cycle),
        "cycles_to_full_coalescence": cycles_to_coalescence if required_lids.issubset(seen) else None,
        "missing_ligaments": sorted(required_lids - seen),
        "all_ligaments_coalesced": required_lids.issubset(seen),
    }
