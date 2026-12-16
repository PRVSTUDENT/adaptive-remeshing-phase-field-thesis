#!/usr/bin/env python3
"""Isolated experimental Method C adaptive increment controller with transactional rollback.

Preserves unchanged EXP_V5_R1 (40D3803C), FIX-13 (donor_space_refiner_v2.py), F1852,
and all registered project tolerances. Offline development & regression only.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import time
from typing import Any, Callable, Dict, List, Optional, Protocol, Sequence, Tuple

THIS_DIR = Path(__file__).resolve().parent
V2_DIR = THIS_DIR.parent / "cross_benchmark_resolution_v2"
if str(V2_DIR) not in sys.path:
    sys.path.insert(0, str(V2_DIR))

import donor_space_refiner_v2 as refiner  # noqa: E402


# ---- Registered Immutable Project Acceptance Thresholds ----
TOL_MECH_KN = 1.0e-7
TOL_GLOBAL_RF_KN = 1.0e-7
TOL_KKT_KNMM = 1.0e-6
TOL_DAMAGE_BOUND = 1.0e-7
TOL_IRREV = 1.0e-7
TOL_HIST_MONOTONE = -1.0e-12
TOL_ENERGY_BALANCE_KNMM = 1.0e-7
TOL_FORCE_CONTINUITY_PCT = 5.0
TOL_ENERGY_CONTINUITY_PCT = 5.0
F1852_DAMAGE_TRIGGER_MAX_D = 0.50

NATIVE_ROLLBACK_STATUS = "UNQUALIFIED_PENDING_EXP5R1_RC03_NATIVE_RESTART_PARITY"
# Authoritative independently reviewed native restart evidence allowlist (EMPTY until EXP_V5_R1 restart parity is approved)
AUTHORITATIVE_NATIVE_RESTART_ALLOWLIST: Dict[str, Dict[str, str]] = {}


def _float_bits_hex(v: float) -> str:
    """Serialize IEEE-754 double bit pattern exactly without collapsing -0.0 and +0.0."""
    fv = float(v)
    if not math.isfinite(fv):
        return f"NONFINITE:{fv!r}"
    return struct.pack(">d", fv).hex()


def expected_gp_keys(mesh: "MeshModel") -> set[Tuple[int, int]]:
    """Return the exact active Gauss-point keyset (4 per Q4, 1 per T3)."""
    keys = {(int(eid), g) for eid in mesh.quads for g in (1, 2, 3, 4)}
    keys.update((int(eid), 1) for eid in mesh.tris)
    return keys


@dataclass
class MeshModel:
    """Conforming mixed Q4/T3 mesh topology and refinement metadata."""

    nodes: Dict[int, Tuple[float, float]]
    quads: Dict[int, List[int]]
    tris: Dict[int, List[int]]
    n_top: set[int]
    n_bottom: set[int]
    n_pin: set[int]
    elem_levels: Dict[int, int] = field(default_factory=dict)
    parent_map: Dict[int, Tuple[int, str, int]] = field(default_factory=dict)
    hanging_ties: List[Tuple[Any, ...]] = field(default_factory=list)
    slit_y: Optional[float] = 0.5
    slit_a0: Optional[float] = 0.5

    def __post_init__(self) -> None:
        if not self.elem_levels:
            for eid in list(self.quads) + list(self.tris):
                self.elem_levels[eid] = 0

    def clone(self) -> "MeshModel":
        return MeshModel(
            nodes={k: (float(v[0]), float(v[1])) for k, v in self.nodes.items()},
            quads={k: list(v) for k, v in self.quads.items()},
            tris={k: list(v) for k, v in self.tris.items()},
            n_top=set(self.n_top),
            n_bottom=set(self.n_bottom),
            n_pin=set(self.n_pin),
            elem_levels={int(k): int(v) for k, v in self.elem_levels.items()},
            parent_map={int(k): (int(v[0]), str(v[1]), int(v[2])) for k, v in self.parent_map.items()},
            hanging_ties=[tuple(t) for t in self.hanging_ties],
            slit_y=self.slit_y,
            slit_a0=self.slit_a0,
        )

    def n_active_gp(self) -> int:
        return 4 * len(self.quads) + len(self.tris)

    def max_level(self) -> int:
        return max(self.elem_levels.values(), default=0)


@dataclass
class CommittedState:
    """Authoritative committed state at external advance k; isolated from failed trial mutations."""

    ext_step: int
    remesh_cycle: int
    u_ext_mm: float
    u_disp: Dict[int, Tuple[float, float]]
    d_node: Dict[int, float]
    d_elem: Dict[int, float]
    gp_h: Dict[Tuple[int, int], float]
    d_lb: Dict[int, float]
    d_ub: Dict[int, float]
    rf2_kN: float
    rf2_top_kN: float
    rf2_bot_kN: float
    e_elastic_kNmm: float
    e_fracture_kNmm: float
    mesh: MeshModel
    cumulative_internal_incs: int = 0
    cumulative_internal_iters: int = 0
    cumulative_internal_cutbacks: int = 0

    def clone(self) -> "CommittedState":
        return CommittedState(
            ext_step=int(self.ext_step),
            remesh_cycle=int(self.remesh_cycle),
            u_ext_mm=float(self.u_ext_mm),
            u_disp={int(k): (float(v[0]), float(v[1])) for k, v in self.u_disp.items()},
            d_node={int(k): float(v) for k, v in self.d_node.items()},
            d_elem={int(k): float(v) for k, v in self.d_elem.items()},
            gp_h={(int(e), int(g)): float(v) for (e, g), v in self.gp_h.items()},
            d_lb={int(k): float(v) for k, v in self.d_lb.items()},
            d_ub={int(k): float(v) for k, v in self.d_ub.items()},
            rf2_kN=float(self.rf2_kN),
            rf2_top_kN=float(self.rf2_top_kN),
            rf2_bot_kN=float(self.rf2_bot_kN),
            e_elastic_kNmm=float(self.e_elastic_kNmm),
            e_fracture_kNmm=float(self.e_fracture_kNmm),
            mesh=self.mesh.clone(),
            cumulative_internal_incs=int(self.cumulative_internal_incs),
            cumulative_internal_iters=int(self.cumulative_internal_iters),
            cumulative_internal_cutbacks=int(self.cumulative_internal_cutbacks),
        )

    def validate_state_integrity(self) -> None:
        """Fail closed unless all node, element, GP, constraint, and scalar keysets/values are valid."""
        node_keys = set(self.mesh.nodes)
        quad_keys = set(self.mesh.quads)
        tri_keys = set(self.mesh.tris)
        if quad_keys & tri_keys:
            raise ValueError("OVERLAPPING_QUAD_TRI_ELEM_IDS")
        elem_keys = quad_keys | tri_keys
        if not node_keys or not elem_keys:
            raise ValueError("EMPTY_MESH_STATE")
        if set(self.u_disp) != node_keys or set(self.d_node) != node_keys:
            raise ValueError("INVALID_NODAL_FIELD_KEYSET")
        if set(self.d_lb) != node_keys or set(self.d_ub) != node_keys:
            raise ValueError("INVALID_OBSTACLE_KEYSET")
        if set(self.d_elem) != elem_keys:
            raise ValueError("INVALID_ELEM_FIELD_KEYSET")
        if set(self.gp_h) != expected_gp_keys(self.mesh):
            raise ValueError("INVALID_GP_HISTORY_KEYSET")
        for n in (set(self.mesh.n_top) | set(self.mesh.n_bottom) | set(self.mesh.n_pin)):
            if n not in node_keys:
                raise ValueError(f"INVALID_BOUNDARY_NODE_{n}")
        for tie in self.mesh.hanging_ties:
            if len(tie) not in (3, 4):
                raise ValueError(f"MALFORMED_HANGING_TIE:{tie!r}")
            for ref_n in (tie[0], tie[1], tie[2]):
                if int(ref_n) not in node_keys:
                    raise ValueError(f"HANGING_TIE_UNKNOWN_NODE:{ref_n}")
            if len(tie) == 4:
                dofs = list(tie[3])
                if not dofs or any(int(d) not in (1, 2, 3) for d in dofs):
                    raise ValueError(f"MALFORMED_HANGING_TIE_DOFS:{dofs!r}")
        for nid in node_keys:
            x, y = self.mesh.nodes[nid]
            u1, u2 = self.u_disp[nid]
            if not (
                math.isfinite(x) and math.isfinite(y)
                and math.isfinite(u1) and math.isfinite(u2)
                and math.isfinite(self.d_node[nid])
                and math.isfinite(self.d_lb[nid]) and math.isfinite(self.d_ub[nid])
            ):
                raise ValueError(f"NONFINITE_NODAL_VALUE_{nid}")
            if self.d_lb[nid] < -TOL_DAMAGE_BOUND or self.d_ub[nid] > 1.0 + TOL_DAMAGE_BOUND:
                raise ValueError(f"OBSTACLE_OUT_OF_UNIT_BOUNDS_{nid}")
            if self.d_lb[nid] > self.d_ub[nid] + TOL_DAMAGE_BOUND:
                raise ValueError(f"OBSTACLE_INVERSION_{nid}")
        for eid in elem_keys:
            if not math.isfinite(self.d_elem[eid]):
                raise ValueError(f"NONFINITE_ELEM_VALUE_{eid}")
        for k, hv in self.gp_h.items():
            if not math.isfinite(hv):
                raise ValueError(f"NONFINITE_GP_HISTORY_{k}")
        for sv in (self.u_ext_mm, self.rf2_kN, self.rf2_top_kN, self.rf2_bot_kN, self.e_elastic_kNmm, self.e_fracture_kNmm):
            if not math.isfinite(sv):
                raise ValueError("NONFINITE_STATE_SCALAR")

    def fingerprint(self) -> str:
        """Canonical validated physical-state SHA-256 digest over geometry, topology, MPCs, exact keysets, and IEEE-754 bits."""
        self.validate_state_integrity()
        h = hashlib.sha256()
        meta = [
            self.ext_step,
            self.remesh_cycle,
            _float_bits_hex(self.u_ext_mm),
            _float_bits_hex(self.rf2_kN),
            _float_bits_hex(self.rf2_top_kN),
            _float_bits_hex(self.rf2_bot_kN),
            _float_bits_hex(self.e_elastic_kNmm),
            _float_bits_hex(self.e_fracture_kNmm),
            self.cumulative_internal_incs,
            self.cumulative_internal_iters,
            self.cumulative_internal_cutbacks,
            sorted(int(x) for x in self.mesh.n_top),
            sorted(int(x) for x in self.mesh.n_bottom),
            sorted(int(x) for x in self.mesh.n_pin),
            None if self.mesh.slit_y is None else _float_bits_hex(self.mesh.slit_y),
            None if self.mesh.slit_a0 is None else _float_bits_hex(self.mesh.slit_a0),
            [(eid, self.mesh.quads[eid]) for eid in sorted(self.mesh.quads)],
            [(eid, self.mesh.tris[eid]) for eid in sorted(self.mesh.tris)],
            [(eid, self.mesh.elem_levels.get(eid, 0)) for eid in sorted(self.mesh.elem_levels)],
            [(int(k), [int(v[0]), str(v[1]), int(v[2])]) for k, v in sorted(self.mesh.parent_map.items())],
            [
                [int(t[0]), int(t[1]), int(t[2]), [int(d) for d in t[3]], "EXPLICIT4"] if len(t) == 4
                else [int(t[0]), int(t[1]), int(t[2]), [1, 2, 3], "IMPLICIT3"]
                for t in self.mesh.hanging_ties
            ],
        ]
        h.update(json.dumps(meta, separators=(",", ":")).encode("utf-8"))
        for nid in sorted(self.mesh.nodes):
            x, y = self.mesh.nodes[nid]
            u1, u2 = self.u_disp[nid]
            row = (
                f"{nid}:{_float_bits_hex(x)}:{_float_bits_hex(y)}:"
                f"{_float_bits_hex(u1)}:{_float_bits_hex(u2)}:"
                f"{_float_bits_hex(self.d_node[nid])}:{_float_bits_hex(self.d_lb[nid])}:{_float_bits_hex(self.d_ub[nid])};"
            )
            h.update(row.encode("utf-8"))
        for eid in sorted(list(self.mesh.quads) + list(self.mesh.tris)):
            h.update(f"E{eid}:{_float_bits_hex(self.d_elem[eid])};".encode("utf-8"))
        for (eid, gp) in sorted(self.gp_h):
            h.update(f"H{eid}.{gp}:{_float_bits_hex(self.gp_h[(eid, gp)])};".encode("utf-8"))
        return h.hexdigest().upper()


@dataclass
class TrialStepResult:
    """Output returned by a solver backend for either load advancement or fixed-load re-equilibration."""

    converged: bool
    u_ext_mm: float
    u_disp: Dict[int, Tuple[float, float]]
    d_node: Dict[int, float]
    d_elem: Dict[int, float]
    gp_h: Dict[Tuple[int, int], float]
    rf2_kN: float
    rf2_top_kN: float
    rf2_bot_kN: float
    e_elastic_kNmm: float
    e_fracture_kNmm: float
    mech_free_res_kN: float
    phase_kkt_res_kNmm: float
    internal_increments: int
    internal_iters: int
    internal_cutbacks: int
    max_internal_iters_per_inc: Optional[int] = None
    failure_reason: Optional[str] = None
    substep_records: List[Dict[str, Any]] = field(default_factory=list)
    attempted_substep_count: Optional[int] = None
    failure_diagnostics: Optional[Dict[str, Any]] = None

    def resolved_max_iters_per_inc(self) -> int:
        if self.max_internal_iters_per_inc is not None:
            return int(self.max_internal_iters_per_inc)
        if int(self.internal_increments) <= 1:
            return int(self.internal_iters)
        return int(math.ceil(int(self.internal_iters) / int(self.internal_increments)))


class SolverBackend(Protocol):
    def solve_load_advance(self, committed_copy: CommittedState, u_next_mm: float) -> TrialStepResult:
        ...

    def solve_fixed_load_reequilibration(self, transferred_copy: CommittedState) -> TrialStepResult:
        ...


@dataclass
class ControllerConfig:
    """Proposed experimental controller settings (not validated universal parameters)."""

    mode: str = "CONVERGENCE_ADAPTIVE"  # "UNIFORM" or "CONVERGENCE_ADAPTIVE"
    du_init: float = 5.0e-5
    du_min: float = 1.0e-6
    du_max: float = 2.0e-4
    grow_factor: float = 1.25
    shrink_factor: float = 0.5
    cutback_factor: float = 0.5
    easy_iters_max: int = 4
    tight_iters_min: int = 8
    easy_dd_max: float = 0.05
    tight_dd_min: float = 0.12
    easy_streak_required: int = 3
    max_external_steps: int = 500
    max_consecutive_rejections: int = 20
    allow_cutback_on_uniform: bool = False
    remesh_enabled: bool = True
    max_remesh_cycles: int = 3
    remesh_trigger_max_d: float = F1852_DAMAGE_TRIGGER_MAX_D
    remesh_d_thresh: float = 0.15
    remesh_h_frac_thresh: float = 0.10
    remesh_halo_rings: int = 1
    allowed_max_level: int = 2
    rollback_on_rejected_remesh: bool = True
    max_remesh_rejections: Optional[int] = None
    stop_on_max_d: Optional[float] = None
    require_native_rollback: bool = False
    native_parity_certificate: Optional[Dict[str, Any]] = None
    expected_uel_sha256: Optional[str] = None
    expected_inp_sha256: Optional[str] = None
    expected_donor_sha256: Optional[str] = None

    def validate(self) -> None:
        nums = (
            self.du_init, self.du_min, self.du_max,
            self.grow_factor, self.shrink_factor, self.cutback_factor,
            self.easy_dd_max, self.tight_dd_min,
            self.remesh_trigger_max_d, self.remesh_d_thresh, self.remesh_h_frac_thresh,
        )
        if not all(math.isfinite(float(x)) for x in nums):
            raise ValueError("NONFINITE_CONTROLLER_CONFIG")
        if self.du_min <= 0.0 or self.du_init < self.du_min - 1e-15 or self.du_max < self.du_init - 1e-15:
            raise ValueError("INVALID_STEP_BOUNDS_CONFIG")
        if not (0.0 < self.shrink_factor < 1.0) or not (0.0 < self.cutback_factor < 1.0) or self.grow_factor < 1.0:
            raise ValueError("INVALID_ADAPTATION_FACTORS_CONFIG")
        if self.easy_streak_required < 1 or self.max_external_steps < 1 or self.max_consecutive_rejections < 1:
            raise ValueError("INVALID_DISCRETE_LIMITS_CONFIG")


def _is_sha256_hex(s: Any) -> bool:
    return isinstance(s, str) and len(s) == 64 and all(c in "0123456789abcdefABCDEF" for c in s)


def check_restart_certificate_integrity(
    parity_certificate: Optional[Dict[str, Any]],
    expected_uel_sha256: Optional[str] = None,
    expected_inp_sha256: Optional[str] = None,
    expected_donor_sha256: Optional[str] = None,
) -> Tuple[bool, str]:
    """File/hash format integrity helper only (NOT independent scientific restart authentication)."""
    if not isinstance(parity_certificate, dict):
        return False, f"NATIVE_ROLLBACK_UNQUALIFIED: {NATIVE_ROLLBACK_STATUS}"
    if parity_certificate.get("rc03_review_decision") != "APPROVE":
        return False, f"NATIVE_ROLLBACK_UNQUALIFIED: MISSING_RC03_APPROVE ({NATIVE_ROLLBACK_STATUS})"
    if parity_certificate.get("native_restart_verified") is not True or parity_certificate.get("restart_parity") != "PASS":
        return False, f"NATIVE_ROLLBACK_UNQUALIFIED: RESTART_PARITY_NOT_PASS ({NATIVE_ROLLBACK_STATUS})"
    ev_sha = parity_certificate.get("evidence_sha256")
    ev_path_raw = parity_certificate.get("evidence_path")
    uel_sha = parity_certificate.get("uel_sha256")
    inp_sha = parity_certificate.get("inp_sha256")
    donor_sha = parity_certificate.get("donor_sha256")
    if not (_is_sha256_hex(ev_sha) and _is_sha256_hex(uel_sha) and _is_sha256_hex(inp_sha) and _is_sha256_hex(donor_sha)):
        return False, f"NATIVE_ROLLBACK_UNQUALIFIED: INVALID_PROVENANCE_SHA256 ({NATIVE_ROLLBACK_STATUS})"
    if expected_uel_sha256 and str(uel_sha).upper() != expected_uel_sha256.upper():
        return False, "NATIVE_ROLLBACK_UNQUALIFIED: UEL_SHA256_MISMATCH"
    if expected_inp_sha256 and str(inp_sha).upper() != expected_inp_sha256.upper():
        return False, "NATIVE_ROLLBACK_UNQUALIFIED: INP_SHA256_MISMATCH"
    if expected_donor_sha256 and str(donor_sha).upper() != expected_donor_sha256.upper():
        return False, "NATIVE_ROLLBACK_UNQUALIFIED: DONOR_SHA256_MISMATCH"
    if not isinstance(ev_path_raw, str) or not ev_path_raw:
        return False, "NATIVE_ROLLBACK_UNQUALIFIED: MISSING_EVIDENCE_PATH"
    ev_path = Path(ev_path_raw)
    if not ev_path.is_file():
        return False, "NATIVE_ROLLBACK_UNQUALIFIED: EVIDENCE_FILE_NOT_FOUND"
    actual_sha = hashlib.sha256(ev_path.read_bytes()).hexdigest().upper()
    if actual_sha != str(ev_sha).upper():
        return False, "NATIVE_ROLLBACK_UNQUALIFIED: EVIDENCE_SHA256_MISMATCH"
    return True, "FILE_INTEGRITY_OK_NOT_SCIENTIFIC_AUTH"


def verify_native_rollback_qualification(
    require_native_rollback: bool,
    parity_certificate: Optional[Dict[str, Any]],
    expected_uel_sha256: Optional[str] = None,
    expected_inp_sha256: Optional[str] = None,
    expected_donor_sha256: Optional[str] = None,
) -> Tuple[bool, str]:
    """Unconditionally fail-closed native restart qualification check (closes R1-GAP-02)."""
    if not require_native_rollback:
        return True, f"PYTHON_TRANSACTIONAL_ROLLBACK_ACTIVE__NATIVE_STATUS={NATIVE_ROLLBACK_STATUS}"
    if not AUTHORITATIVE_NATIVE_RESTART_ALLOWLIST:
        return False, f"NATIVE_ROLLBACK_UNQUALIFIED: AUTHORITATIVE_ALLOWLIST_EMPTY ({NATIVE_ROLLBACK_STATUS})"
    ok_fmt, msg_fmt = check_restart_certificate_integrity(
        parity_certificate,
        expected_uel_sha256=expected_uel_sha256,
        expected_inp_sha256=expected_inp_sha256,
        expected_donor_sha256=expected_donor_sha256,
    )
    if not ok_fmt or not isinstance(parity_certificate, dict):
        return False, msg_fmt
    if not (expected_uel_sha256 and expected_inp_sha256 and expected_donor_sha256):
        return False, "NATIVE_ROLLBACK_UNQUALIFIED: MANDATORY_AUTHORITATIVE_PINS_REQUIRED"
    handoff_id = str(parity_certificate.get("review_handoff_id", ""))
    entry = AUTHORITATIVE_NATIVE_RESTART_ALLOWLIST.get(handoff_id)
    if not isinstance(entry, dict):
        return False, "NATIVE_ROLLBACK_UNQUALIFIED: UNRECOGNIZED_REVIEW_HANDOFF_ID"
    if (
        entry.get("uel_sha256", "").upper() != expected_uel_sha256.upper()
        or entry.get("inp_sha256", "").upper() != expected_inp_sha256.upper()
        or entry.get("donor_sha256", "").upper() != expected_donor_sha256.upper()
        or entry.get("evidence_sha256", "").upper() != str(parity_certificate.get("evidence_sha256", "")).upper()
    ):
        return False, "NATIVE_ROLLBACK_UNQUALIFIED: AUTHORITATIVE_ALLOWLIST_MISMATCH"
    try:
        ev_doc = json.loads(Path(str(parity_certificate["evidence_path"])).read_text(encoding="utf-8"))
    except Exception:
        return False, "NATIVE_ROLLBACK_UNQUALIFIED: EVIDENCE_JSON_UNREADABLE"
    if ev_doc.get("restart_parity") != "PASS" or ev_doc.get("decision") != "APPROVE":
        return False, "NATIVE_ROLLBACK_UNQUALIFIED: EVIDENCE_CONTENT_NOT_APPROVED_PASS"
    return True, "AUTHENTICATED_NATIVE_RESTART_PARITY_VERIFIED"


def _all_trial_values_finite(trial: TrialStepResult, node_ids: Sequence[int], elem_ids: Sequence[int]) -> Tuple[bool, Optional[str]]:
    scalars = (
        trial.u_ext_mm,
        trial.rf2_kN,
        trial.rf2_top_kN,
        trial.rf2_bot_kN,
        trial.e_elastic_kNmm,
        trial.e_fracture_kNmm,
        trial.mech_free_res_kN,
        trial.phase_kkt_res_kNmm,
    )
    if not all(math.isfinite(float(x)) for x in scalars):
        return False, "NONFINITE_SCALAR"
    if set(trial.d_node) != set(node_ids) or set(trial.u_disp) != set(node_ids):
        return False, "INCOMPLETE_NODE_SET"
    if set(trial.d_elem) != set(elem_ids):
        return False, "INCOMPLETE_ELEM_SET"
    for nid in node_ids:
        u1, u2 = trial.u_disp[nid]
        if not (math.isfinite(u1) and math.isfinite(u2) and math.isfinite(trial.d_node[nid])):
            return False, f"NONFINITE_NODE_{nid}"
    for eid in elem_ids:
        if not math.isfinite(trial.d_elem[eid]):
            return False, f"NONFINITE_ELEM_{eid}"
    for key, val in trial.gp_h.items():
        if not math.isfinite(val):
            return False, f"NONFINITE_GP_{key}"
    return True, None


def _check_damage_bounds_and_obstacle(
    d_node: Dict[int, float],
    d_lb: Dict[int, float],
    d_ub: Dict[int, float],
) -> Tuple[List[str], Dict[str, float]]:
    reasons: List[str] = []
    min_d = min(d_node.values())
    max_d = max(d_node.values())
    min_lb_slack = min(d_node[n] - d_lb[n] for n in d_node)
    max_ub_excess = max(d_node[n] - d_ub[n] for n in d_node)
    lb_ub_bad = any(
        (not math.isfinite(d_lb[n])) or (not math.isfinite(d_ub[n]))
        or d_lb[n] < -TOL_DAMAGE_BOUND or d_ub[n] > 1.0 + TOL_DAMAGE_BOUND or d_lb[n] > d_ub[n] + TOL_DAMAGE_BOUND
        for n in d_node
    )
    if lb_ub_bad:
        reasons.append("INVALID_OBSTACLE_BOUNDS")
    if min_d < -TOL_DAMAGE_BOUND or max_d > 1.0 + TOL_DAMAGE_BOUND:
        reasons.append(f"DAMAGE_BOUNDS_VIOLATED:[{min_d:.3e},{max_d:.3e}]")
    if min_lb_slack < -TOL_IRREV or max_ub_excess > TOL_DAMAGE_BOUND:
        reasons.append(f"OBSTACLE_VIOLATED:min_lb_slack={min_lb_slack:.3e},max_ub_excess={max_ub_excess:.3e}")
    return reasons, {
        "d_min": float(min_d),
        "d_max": float(max_d),
        "min_lb_slack": float(min_lb_slack),
        "max_ub_excess": float(max_ub_excess),
    }


def check_load_advance_admissibility(
    prev: CommittedState,
    trial: TrialStepResult,
    u_requested_mm: Optional[float] = None,
    u_target_mm: Optional[float] = None,
) -> Tuple[bool, Dict[str, Any], List[str]]:
    """Evaluate convergence, endpoint, equilibrium, bounds, pointwise irreversibility, history, and work-energy.

    Force/energy continuity (+/-5%) is NOT enforced across nonzero external displacement increments.
    """
    reasons: List[str] = []
    if not trial.converged:
        reasons.append(trial.failure_reason or "SOLVER_DID_NOT_CONVERGE")
        return False, {}, reasons

    nids = sorted(prev.mesh.nodes)
    eids = sorted(list(prev.mesh.quads) + list(prev.mesh.tris))
    ok_fin, fin_err = _all_trial_values_finite(trial, nids, eids)
    if not ok_fin:
        reasons.append(str(fin_err))
        return False, {}, reasons

    if set(trial.gp_h) != expected_gp_keys(prev.mesh) or set(trial.gp_h) != set(prev.gp_h):
        reasons.append("GP_KEYSET_MISMATCH")
        return False, {}, reasons

    if trial.u_ext_mm <= prev.u_ext_mm + 1.0e-15:
        reasons.append(f"NON_ADVANCING_LOAD:prev={prev.u_ext_mm:.9f},trial={trial.u_ext_mm:.9f}")
    if u_requested_mm is not None and abs(trial.u_ext_mm - u_requested_mm) > 1.0e-12:
        reasons.append(f"LOAD_ENDPOINT_MISMATCH:requested={u_requested_mm:.9f},trial={trial.u_ext_mm:.9f}")
    if u_target_mm is not None and trial.u_ext_mm > u_target_mm + 1.0e-12:
        reasons.append(f"LOAD_TARGET_OVERSHOOT:target={u_target_mm:.9f},trial={trial.u_ext_mm:.9f}")

    if trial.mech_free_res_kN < 0.0:
        reasons.append(f"NEGATIVE_MECH_RESIDUAL:{trial.mech_free_res_kN:.3e}")
    elif trial.mech_free_res_kN > TOL_MECH_KN:
        reasons.append(f"MECH_RESIDUAL_EXCEEDED:{trial.mech_free_res_kN:.3e}>{TOL_MECH_KN:.1e}")
    rf_balance = abs(trial.rf2_top_kN + trial.rf2_bot_kN)
    if rf_balance > TOL_GLOBAL_RF_KN:
        reasons.append(f"GLOBAL_RF_BALANCE_EXCEEDED:{rf_balance:.3e}>{TOL_GLOBAL_RF_KN:.1e}")
    if trial.phase_kkt_res_kNmm < 0.0:
        reasons.append(f"NEGATIVE_PHASE_KKT:{trial.phase_kkt_res_kNmm:.3e}")
    elif trial.phase_kkt_res_kNmm > TOL_KKT_KNMM:
        reasons.append(f"PHASE_KKT_EXCEEDED:{trial.phase_kkt_res_kNmm:.3e}>{TOL_KKT_KNMM:.1e}")

    b_reasons, b_metrics = _check_damage_bounds_and_obstacle(trial.d_node, prev.d_lb, prev.d_ub)
    reasons.extend(b_reasons)

    # Pointwise irreversibility (never global max damage alone)
    min_dd = min(trial.d_node[n] - prev.d_node[n] for n in nids)
    max_dd = max(trial.d_node[n] - prev.d_node[n] for n in nids)
    n_heal_d = sum(1 for n in nids if (trial.d_node[n] - prev.d_node[n]) < -TOL_IRREV)
    if min_dd < -TOL_IRREV:
        reasons.append(f"DAMAGE_HEALING:min_dd={min_dd:.3e},nodes={n_heal_d}")

    min_dH = min(trial.gp_h[k] - prev.gp_h[k] for k in prev.gp_h)
    n_heal_H = sum(1 for k in prev.gp_h if (trial.gp_h[k] - prev.gp_h[k]) < TOL_HIST_MONOTONE)
    if min_dH < TOL_HIST_MONOTONE:
        reasons.append(f"HISTORY_DECREASE:min_dH={min_dH:.3e},gps={n_heal_H}")

    du = trial.u_ext_mm - prev.u_ext_mm
    dw_ext_outer = 0.5 * (prev.rf2_kN + trial.rf2_kN) * du
    subrecs = list(trial.substep_records or [])
    has_pass_markers = any(("in_final_accepted_pass" in r or "pass_completed" in r) for r in subrecs)
    discarded_subs = 0
    if subrecs:
        if has_pass_markers:
            accepted_subs = [r for r in subrecs if r.get("in_final_accepted_pass") is True and r.get("accepted") is True]
            discarded_subs = len(subrecs) - len(accepted_subs)
        else:
            accepted_subs = [r for r in subrecs if r.get("accepted") is True]
            discarded_subs = len(subrecs) - len(accepted_subs)
        if not accepted_subs:
            reasons.append("INVALID_CHRONOLOGICAL_SUBSTEP_PATH:EMPTY_ACCEPTED_PASS")
            dw_ext_internal = float("nan")
            dw_ext = dw_ext_outer
        else:
            path_valid = True
            dw_ext_internal = 0.0
            u_a, f_a = float(prev.u_ext_mm), float(prev.rf2_kN)
            for sr in accepted_subs:
                if sr.get("u_mm") is None or sr.get("rf2_kN") is None:
                    path_valid = False
                    break
                u_b, f_b = float(sr["u_mm"]), float(sr["rf2_kN"])
                if not (math.isfinite(u_b) and math.isfinite(f_b)) or u_b < u_a - 1.0e-15:
                    path_valid = False
                    break
                dw_ext_internal += 0.5 * (f_a + f_b) * (u_b - u_a)
                u_a, f_a = u_b, f_b
            if (not path_valid) or abs(u_a - float(trial.u_ext_mm)) > 1.0e-12:
                reasons.append("INVALID_CHRONOLOGICAL_SUBSTEP_PATH:NONMONOTONIC_OR_ENDPOINT_MISMATCH")
                dw_ext = dw_ext_outer
            else:
                dw_ext = dw_ext_internal
    else:
        dw_ext_internal = dw_ext_outer
        dw_ext = dw_ext_outer
    e_prev = prev.e_elastic_kNmm + prev.e_fracture_kNmm
    e_curr = trial.e_elastic_kNmm + trial.e_fracture_kNmm
    energy_signed = (e_curr - e_prev) - dw_ext
    energy_err = abs(energy_signed)
    if (not math.isfinite(energy_err)) or energy_err > TOL_ENERGY_BALANCE_KNMM:
        reasons.append(f"ENERGY_BALANCE_EXCEEDED:{energy_err:.3e}>{TOL_ENERGY_BALANCE_KNMM:.1e}")

    metrics = {
        **b_metrics,
        "du_mm": float(du),
        "rf2_kN": float(trial.rf2_kN),
        "rf_global_balance_kN": float(rf_balance),
        "mech_free_res_kN": float(trial.mech_free_res_kN),
        "phase_kkt_res_kNmm": float(trial.phase_kkt_res_kNmm),
        "trial_obstacle_kkt_source": "PRE_TRIAL_COMMITTED_D_LB",
        "min_dd_pointwise": float(min_dd),
        "max_dd_pointwise": float(max_dd),
        "healing_nodes": int(n_heal_d),
        "min_dH_pointwise": float(min_dH),
        "healing_gps": int(n_heal_H),
        "dW_ext_kNmm": float(dw_ext),
        "dW_ext_outer_trapezoid_kNmm": float(dw_ext_outer),
        "dW_ext_internal_chronological_kNmm": float(dw_ext_internal),
        "work_quadrature_diff_kNmm": float(dw_ext_internal - dw_ext_outer) if math.isfinite(dw_ext_internal) else None,
        "discarded_substep_count": int(discarded_subs),
        "dE_el_kNmm": float(trial.e_elastic_kNmm - prev.e_elastic_kNmm),
        "dE_frac_kNmm": float(trial.e_fracture_kNmm - prev.e_fracture_kNmm),
        "dE_tot_kNmm": float(e_curr - e_prev),
        "energy_balance_signed_kNmm": float(energy_signed),
        "energy_balance_err_kNmm": float(energy_err),
        "internal_increments": int(trial.internal_increments),
        "attempted_substep_count": int(trial.attempted_substep_count if trial.attempted_substep_count is not None else trial.internal_increments),
        "internal_iters": int(trial.internal_iters),
        "max_internal_iters_per_inc": int(trial.resolved_max_iters_per_inc()),
        "internal_cutbacks": int(trial.internal_cutbacks),
    }
    return len(reasons) == 0, metrics, reasons


def check_matched_load_remesh_admissibility(
    donor: CommittedState,
    transferred_state: CommittedState,
    re_eq: TrialStepResult,
    cert_report: Dict[str, Any],
) -> Tuple[bool, Dict[str, Any], List[str]]:
    """Enforce registered +/-5% force/energy continuity, equilibrium, continuum cert & irreversibility at held load."""
    reasons: List[str] = []
    area_frac_raw = cert_report.get("certified_area_fraction", 0.0)
    try:
        area_frac = float(area_frac_raw)
    except (TypeError, ValueError):
        area_frac = float("nan")
    if (
        cert_report.get("status") != "CERTIFIED"
        or (not math.isfinite(area_frac))
        or abs(area_frac - 1.0) > 1e-12
    ):
        reasons.append(f"CONTINUUM_CERT_FAILED:{cert_report.get('status')}:{area_frac_raw}")
    if not re_eq.converged:
        reasons.append(re_eq.failure_reason or "RE_EQUILIBRATION_DID_NOT_CONVERGE")
        return False, {"continuum_cert": cert_report}, reasons

    nids = sorted(transferred_state.mesh.nodes)
    eids = sorted(list(transferred_state.mesh.quads) + list(transferred_state.mesh.tris))
    ok_fin, fin_err = _all_trial_values_finite(re_eq, nids, eids)
    if not ok_fin:
        reasons.append(str(fin_err))
        return False, {"continuum_cert": cert_report}, reasons

    if set(re_eq.gp_h) != expected_gp_keys(transferred_state.mesh) or set(re_eq.gp_h) != set(transferred_state.gp_h):
        reasons.append("REEQ_GP_KEYSET_MISMATCH")
        return False, {"continuum_cert": cert_report}, reasons

    if abs(re_eq.u_ext_mm - donor.u_ext_mm) > 1.0e-12:
        reasons.append(f"MATCHED_LOAD_DRIFT:donor={donor.u_ext_mm:.9f},re_eq={re_eq.u_ext_mm:.9f}")

    if re_eq.mech_free_res_kN < 0.0:
        reasons.append(f"REEQ_NEGATIVE_MECH_RESIDUAL:{re_eq.mech_free_res_kN:.3e}")
    elif re_eq.mech_free_res_kN > TOL_MECH_KN:
        reasons.append(f"REEQ_MECH_RESIDUAL_EXCEEDED:{re_eq.mech_free_res_kN:.3e}")
    rf_balance = abs(re_eq.rf2_top_kN + re_eq.rf2_bot_kN)
    if rf_balance > TOL_GLOBAL_RF_KN:
        reasons.append(f"REEQ_GLOBAL_RF_EXCEEDED:{rf_balance:.3e}")
    if re_eq.phase_kkt_res_kNmm < 0.0:
        reasons.append(f"REEQ_NEGATIVE_PHASE_KKT:{re_eq.phase_kkt_res_kNmm:.3e}")
    elif re_eq.phase_kkt_res_kNmm > TOL_KKT_KNMM:
        reasons.append(f"REEQ_PHASE_KKT_EXCEEDED:{re_eq.phase_kkt_res_kNmm:.3e}")

    b_reasons, b_metrics = _check_damage_bounds_and_obstacle(re_eq.d_node, transferred_state.d_lb, transferred_state.d_ub)
    reasons.extend(b_reasons)

    # Pointwise cross-mesh & re-equilibration irreversibility against prolonged lower obstacle & history
    min_dd_vs_prolonged = min(re_eq.d_node[n] - transferred_state.d_node[n] for n in nids)
    if min_dd_vs_prolonged < -TOL_IRREV:
        reasons.append(f"REEQ_CROSS_MESH_HEALING:min_dd={min_dd_vs_prolonged:.3e}")
    min_dH = min(re_eq.gp_h[k] - transferred_state.gp_h[k] for k in transferred_state.gp_h)
    if min_dH < TOL_HIST_MONOTONE:
        reasons.append(f"REEQ_HISTORY_DECREASE:min_dH={min_dH:.3e}")

    # Matched-load force continuity <= 5%
    if abs(donor.rf2_kN) <= 1.0e-12:
        reasons.append("DONOR_RF2_ZERO_FOR_CONTINUITY")
        force_pct = float("inf")
    else:
        force_pct = (re_eq.rf2_kN - donor.rf2_kN) / donor.rf2_kN * 100.0
        if abs(force_pct) > TOL_FORCE_CONTINUITY_PCT:
            reasons.append(f"FORCE_CONTINUITY_EXCEEDED:{force_pct:+.4f}%_gt_{TOL_FORCE_CONTINUITY_PCT}%")

    # Matched-load energy continuity <= 5% (with fail-closed near-zero donor criterion GAP-07)
    if abs(donor.e_elastic_kNmm) <= 1.0e-12:
        el_abs = abs(re_eq.e_elastic_kNmm - donor.e_elastic_kNmm)
        el_pct = 0.0 if el_abs <= TOL_ENERGY_BALANCE_KNMM else float("inf")
        if el_abs > TOL_ENERGY_BALANCE_KNMM:
            reasons.append(f"NEAR_ZERO_ELASTIC_ENERGY_JUMP:{el_abs:.3e}>{TOL_ENERGY_BALANCE_KNMM:.1e}")
    else:
        el_pct = (re_eq.e_elastic_kNmm - donor.e_elastic_kNmm) / donor.e_elastic_kNmm * 100.0
        if abs(el_pct) > TOL_ENERGY_CONTINUITY_PCT:
            reasons.append(f"ELASTIC_ENERGY_CONTINUITY_EXCEEDED:{el_pct:+.4f}%")

    if abs(donor.e_fracture_kNmm) <= 1.0e-12:
        fr_abs = abs(re_eq.e_fracture_kNmm - donor.e_fracture_kNmm)
        fr_pct = 0.0 if fr_abs <= TOL_ENERGY_BALANCE_KNMM else float("inf")
        if fr_abs > TOL_ENERGY_BALANCE_KNMM:
            reasons.append(f"NEAR_ZERO_FRACTURE_ENERGY_JUMP:{fr_abs:.3e}>{TOL_ENERGY_BALANCE_KNMM:.1e}")
    else:
        fr_pct = (re_eq.e_fracture_kNmm - donor.e_fracture_kNmm) / donor.e_fracture_kNmm * 100.0
        if abs(fr_pct) > TOL_ENERGY_CONTINUITY_PCT:
            reasons.append(f"FRACTURE_ENERGY_CONTINUITY_EXCEEDED:{fr_pct:+.4f}%")

    metrics = {
        **b_metrics,
        "continuum_cert": cert_report,
        "donor_rf2_kN": float(donor.rf2_kN),
        "re_eq_rf2_kN": float(re_eq.rf2_kN),
        "force_continuity_pct": float(force_pct),
        "elastic_energy_continuity_pct": float(el_pct),
        "fracture_energy_continuity_pct": float(fr_pct),
        "mech_free_res_kN": float(re_eq.mech_free_res_kN),
        "phase_kkt_res_kNmm": float(re_eq.phase_kkt_res_kNmm),
        "min_dd_vs_prolonged": float(min_dd_vs_prolonged),
        "min_dH_vs_prolonged": float(min_dH),
    }
    return len(reasons) == 0, metrics, reasons


def evaluate_causal_refinement_and_transfer(
    committed: CommittedState,
    cfg: ControllerConfig,
) -> Tuple[bool, Optional[Tuple[CommittedState, Dict[str, Any], List[int]]], str]:
    """Evaluate causal damage-driven FIX-13 remesh strictly from accepted committed state."""
    if not cfg.remesh_enabled or committed.remesh_cycle >= cfg.max_remesh_cycles:
        return False, None, "REMESH_DISABLED_OR_CAP_REACHED"
    max_d = max(committed.d_node.values())
    if max_d < cfg.remesh_trigger_max_d:
        return False, None, f"MAX_D_BELOW_F1852_TRIGGER:{max_d:.4f}<{cfg.remesh_trigger_max_d}"

    marked = refiner.select_causal_refinement_eids(
        committed.mesh.nodes,
        committed.mesh.quads,
        committed.mesh.tris,
        committed.d_node,
        gp_h_by_elem=committed.gp_h,
        d_thresh=cfg.remesh_d_thresh,
        h_frac_thresh=cfg.remesh_h_frac_thresh,
        halo_rings=cfg.remesh_halo_rings,
        allowed_max_level=cfg.allowed_max_level,
        elem_levels=committed.mesh.elem_levels,
    )
    if not marked:
        return False, None, "NO_ELIGIBLE_CAUSAL_ELEMENTS_BELOW_MAX_LEVEL"

    ref_out = refiner.refine_donor_space_conforming_2to1(
        committed.mesh.nodes,
        committed.mesh.quads,
        committed.mesh.tris,
        marked,
        committed.d_node,
        committed.u_disp,
        committed.d_lb,
        committed.gp_h,
        top_nids=committed.mesh.n_top,
        bottom_nids=committed.mesh.n_bottom,
        pin_nids=committed.mesh.n_pin,
        elem_levels=committed.mesh.elem_levels,
        slit_y=committed.mesh.slit_y,
        slit_a0=committed.mesh.slit_a0 if committed.mesh.slit_a0 is not None else 0.5,
    )
    cert = refiner.certify_hierarchical_continuum_preservation(
        committed.mesh.nodes,
        committed.mesh.quads,
        committed.mesh.tris,
        committed.d_node,
        ref_out,
        tol=TOL_IRREV,
    )

    r_nodes = ref_out["nodes"]
    new_mesh = MeshModel(
        nodes=r_nodes,
        quads=ref_out["quads"],
        tris=ref_out["tris"],
        n_top=set(ref_out["top_nids"]),
        n_bottom=set(ref_out["bottom_nids"]),
        n_pin=set(ref_out["pin_nids"]),
        elem_levels=ref_out["elem_levels"],
        parent_map=ref_out["parent_map"],
        hanging_ties=[tuple(t) for t in ref_out.get("hanging_ties", [])],
        slit_y=committed.mesh.slit_y,
        slit_a0=committed.mesh.slit_a0,
    )
    new_eids = sorted(list(new_mesh.quads) + list(new_mesh.tris))
    r_d = ref_out["d_by_nid"]
    r_d_elem = {
        eid: float(sum(r_d[n] for n in (new_mesh.quads[eid] if eid in new_mesh.quads else new_mesh.tris[eid]))
                   / (4.0 if eid in new_mesh.quads else 3.0))
        for eid in new_eids
    }
    transferred = CommittedState(
        ext_step=committed.ext_step,
        remesh_cycle=committed.remesh_cycle + 1,
        u_ext_mm=committed.u_ext_mm,
        u_disp=ref_out["u_by_nid"],
        d_node=r_d,
        d_elem=r_d_elem,
        gp_h=ref_out["gp_h_by_elem"],
        d_lb=ref_out["lb_by_nid"],
        d_ub={nid: 1.0 for nid in r_nodes},
        rf2_kN=committed.rf2_kN,
        rf2_top_kN=committed.rf2_top_kN,
        rf2_bot_kN=committed.rf2_bot_kN,
        e_elastic_kNmm=committed.e_elastic_kNmm,
        e_fracture_kNmm=committed.e_fracture_kNmm,
        mesh=new_mesh,
        cumulative_internal_incs=committed.cumulative_internal_incs,
        cumulative_internal_iters=committed.cumulative_internal_iters,
        cumulative_internal_cutbacks=committed.cumulative_internal_cutbacks,
    )
    return True, (transferred, cert, sorted(marked)), "CAUSAL_FIX13_TRANSFER_PREPARED"


class AdaptiveIncrementController:
    """Isolated convergence-controlled external stepping & conditional FIX-13 remesh orchestrator."""

    def __init__(self, config: ControllerConfig) -> None:
        self.cfg = config

    def _propose_du(self, du_curr: float, u_rem: float) -> float:
        if u_rem <= self.cfg.du_min + 1.0e-15:
            return min(du_curr, u_rem)
        du = min(du_curr, u_rem, self.cfg.du_max)
        rem_after = u_rem - du
        if abs(rem_after) <= 1.0e-12:
            return u_rem
        # Avoid leaving a tiny sub-minimum tail when two balanced steps can finish >= du_min
        if 1.0e-12 < rem_after < (self.cfg.du_min - 1.0e-12) and u_rem >= 2.0 * self.cfg.du_min - 1.0e-12:
            du = max(self.cfg.du_min, 0.5 * u_rem)
        return du

    def _adapt_du_after_accept(self, du_used: float, trial: TrialStepResult, max_dd: float, easy_streak: int) -> Tuple[float, int]:
        if self.cfg.mode != "CONVERGENCE_ADAPTIVE":
            return du_used, 0
        max_iters = trial.resolved_max_iters_per_inc()
        is_difficult = (
            trial.internal_cutbacks > 0
            or max_iters > self.cfg.tight_iters_min
            or max_dd > self.cfg.tight_dd_min
        )
        if is_difficult:
            du_next = max(self.cfg.du_min, du_used * self.cfg.shrink_factor)
            return du_next, 0
        is_easy = (
            trial.internal_cutbacks == 0
            and max_iters <= self.cfg.easy_iters_max
            and max_dd <= self.cfg.easy_dd_max
        )
        if is_easy:
            easy_streak += 1
            if easy_streak >= self.cfg.easy_streak_required:
                return min(self.cfg.du_max, du_used * self.cfg.grow_factor), 0
            return du_used, easy_streak
        return du_used, 0

    def _commit_trial(self, prev: CommittedState, trial: TrialStepResult) -> CommittedState:
        return CommittedState(
            ext_step=prev.ext_step + 1,
            remesh_cycle=prev.remesh_cycle,
            u_ext_mm=float(trial.u_ext_mm),
            u_disp={int(k): (float(v[0]), float(v[1])) for k, v in trial.u_disp.items()},
            d_node={int(k): float(v) for k, v in trial.d_node.items()},
            d_elem={int(k): float(v) for k, v in trial.d_elem.items()},
            gp_h={(int(e), int(g)): float(v) for (e, g), v in trial.gp_h.items()},
            d_lb={n: max(prev.d_lb[n], float(trial.d_node[n])) for n in prev.mesh.nodes},
            d_ub=dict(prev.d_ub),
            rf2_kN=float(trial.rf2_kN),
            rf2_top_kN=float(trial.rf2_top_kN),
            rf2_bot_kN=float(trial.rf2_bot_kN),
            e_elastic_kNmm=float(trial.e_elastic_kNmm),
            e_fracture_kNmm=float(trial.e_fracture_kNmm),
            mesh=prev.mesh.clone(),
            cumulative_internal_incs=prev.cumulative_internal_incs + int(trial.internal_increments),
            cumulative_internal_iters=prev.cumulative_internal_iters + int(trial.internal_iters),
            cumulative_internal_cutbacks=prev.cumulative_internal_cutbacks + int(trial.internal_cutbacks),
        )

    def run(
        self,
        initial_state: CommittedState,
        u_target_mm: float,
        solver: SolverBackend,
    ) -> Dict[str, Any]:
        """Run transactional external adaptive loop until u_target_mm or fail-closed stop."""
        t_wall0 = time.perf_counter()
        t_cpu0 = time.process_time()
        self.cfg.validate()
        initial_state.validate_state_integrity()
        if (not math.isfinite(float(u_target_mm))) or float(u_target_mm) <= initial_state.u_ext_mm + 1.0e-12:
            raise ValueError(f"INVALID_TARGET_U2:{u_target_mm!r}<=start:{initial_state.u_ext_mm!r}")

        ok_nat, nat_msg = verify_native_rollback_qualification(
            self.cfg.require_native_rollback,
            self.cfg.native_parity_certificate,
            expected_uel_sha256=self.cfg.expected_uel_sha256,
            expected_inp_sha256=self.cfg.expected_inp_sha256,
            expected_donor_sha256=self.cfg.expected_donor_sha256,
        )
        if not ok_nat:
            return {
                "status": "NATIVE_ROLLBACK_UNQUALIFIED",
                "native_rollback_verdict": nat_msg,
                "committed_state_sha256": initial_state.fingerprint(),
                "committed_state": initial_state,
                "external_advances_accepted": 0,
                "rejected_load_trials": 0,
                "remesh_cycles_accepted": 0,
                "remesh_cycles_rejected": 0,
                "attempted_load_trials": 0,
                "attempted_remesh_transitions": 0,
                "attempted_internal_increments": 0,
                "attempted_internal_iters": 0,
                "attempted_internal_cutbacks": 0,
                "wall_time_s": time.perf_counter() - t_wall0,
                "cpu_time_s": time.process_time() - t_cpu0,
                "rollback_events": [],
                "history": [],
            }

        committed = initial_state.clone()
        du_curr = min(self.cfg.du_init, self.cfg.du_max)
        easy_streak = 0
        consecutive_rejections = 0
        history: List[Dict[str, Any]] = []
        rollback_events: List[Dict[str, Any]] = []
        rejected_diagnostics: List[Dict[str, Any]] = []
        remesh_required_unresolved = False
        rejected_load_trials = 0
        remesh_accepted = 0
        remesh_rejected = 0
        attempted_load_trials = 0
        attempted_remesh_transitions = 0
        attempted_internal_incs = 0
        attempted_internal_iters = 0
        attempted_internal_cutbacks = 0
        status = "RUNNING"

        while committed.u_ext_mm < u_target_mm - 1.0e-12:
            if len(history) >= self.cfg.max_external_steps:
                status = "MAX_EXTERNAL_STEPS_EXHAUSTED"
                break
            u_rem = u_target_mm - committed.u_ext_mm
            du_try = self._propose_du(du_curr, u_rem)
            if du_try < self.cfg.du_min - 1.0e-12 and u_rem >= self.cfg.du_min - 1.0e-12:
                status = "MIN_INCREMENT_EXHAUSTED"
                break

            u_next = committed.u_ext_mm + du_try
            pre_hash = committed.fingerprint()
            attempted_load_trials += 1
            trial: Optional[TrialStepResult] = None
            load_exc: Optional[str] = None
            try:
                trial = solver.solve_load_advance(committed.clone(), u_next)
                inc_att = int(trial.attempted_substep_count if trial.attempted_substep_count is not None else trial.internal_increments)
                attempted_internal_incs += max(0, inc_att)
                attempted_internal_iters += max(0, int(trial.internal_iters))
                attempted_internal_cutbacks += max(0, int(trial.internal_cutbacks))
                admissible, metrics, reasons = check_load_advance_admissibility(
                    committed, trial, u_requested_mm=u_next, u_target_mm=u_target_mm
                )
            except Exception as exc:
                load_exc = f"LOAD_SOLVER_EXCEPTION:{type(exc).__name__}:{exc}"
                admissible, metrics, reasons = False, {}, [load_exc]
            post_trial_hash = committed.fingerprint()
            assert post_trial_hash == pre_hash, "Committed state mutated during trial!"

            if not admissible:
                rejected_load_trials += 1
                consecutive_rejections += 1
                diag_entry: Dict[str, Any] = {
                    "kind": "LOAD_TRIAL_REJECTED",
                    "at_ext_step": committed.ext_step,
                    "u_from_mm": committed.u_ext_mm,
                    "u_attempted_mm": u_next,
                    "du_attempted_mm": du_try,
                    "reasons": reasons,
                    "metrics": metrics,
                    "solver_exception": load_exc,
                }
                if trial is not None:
                    diag_entry["trial_summary"] = {
                        "converged": trial.converged,
                        "rf2_kN": trial.rf2_kN if math.isfinite(trial.rf2_kN) else None,
                        "e_elastic_kNmm": trial.e_elastic_kNmm if math.isfinite(trial.e_elastic_kNmm) else None,
                        "e_fracture_kNmm": trial.e_fracture_kNmm if math.isfinite(trial.e_fracture_kNmm) else None,
                        "mech_free_res_kN": trial.mech_free_res_kN if math.isfinite(trial.mech_free_res_kN) else None,
                        "phase_kkt_res_kNmm": trial.phase_kkt_res_kNmm if math.isfinite(trial.phase_kkt_res_kNmm) else None,
                        "d_max": max(trial.d_node.values()) if trial.d_node else None,
                        "d_min": min(trial.d_node.values()) if trial.d_node else None,
                        "internal_increments": trial.internal_increments,
                        "attempted_substep_count": trial.attempted_substep_count,
                        "internal_iters": trial.internal_iters,
                        "internal_cutbacks": trial.internal_cutbacks,
                        "substep_records": trial.substep_records,
                        "failure_diagnostics": trial.failure_diagnostics,
                    }
                rejected_diagnostics.append(diag_entry)
                rollback_events.append({
                    "event_type": "LOAD_TRIAL_ROLLED_BACK",
                    "at_ext_step": committed.ext_step,
                    "u_from_mm": committed.u_ext_mm,
                    "u_attempted_mm": u_next,
                    "du_attempted_mm": du_try,
                    "reasons": reasons,
                    "pre_sha256": pre_hash,
                    "post_rollback_sha256": post_trial_hash,
                    "bit_exact_rollback": pre_hash == post_trial_hash,
                })
                history.append({
                    "kind": "LOAD_ADVANCE_REJECTED",
                    "u_from_mm": committed.u_ext_mm,
                    "u_attempted_mm": u_next,
                    "du_mm": du_try,
                    "reasons": reasons,
                    "metrics": metrics,
                })
                if self.cfg.mode != "CONVERGENCE_ADAPTIVE" and not self.cfg.allow_cutback_on_uniform:
                    status = "UNIFORM_ADVANCE_REJECTED"
                    break
                if consecutive_rejections >= self.cfg.max_consecutive_rejections:
                    status = "MAX_CONSECUTIVE_REJECTIONS_EXHAUSTED"
                    break
                du_next = du_try * self.cfg.cutback_factor
                if du_next < self.cfg.du_min - 1.0e-15:
                    status = "MIN_INCREMENT_EXHAUSTED"
                    break
                du_curr = du_next
                easy_streak = 0
                continue

            # Accept and commit load advance
            consecutive_rejections = 0
            committed = self._commit_trial(committed, trial)
            commit_hash = committed.fingerprint()
            history.append({
                "kind": "LOAD_ADVANCE_ACCEPTED",
                "ext_step": committed.ext_step,
                "u_ext_mm": committed.u_ext_mm,
                "du_mm": du_try,
                "committed_sha256": commit_hash,
                "metrics": metrics,
            })
            du_curr, easy_streak = self._adapt_du_after_accept(du_try, trial, metrics["max_dd_pointwise"], easy_streak)
            if self.cfg.stop_on_max_d is not None and max(committed.d_node.values()) >= self.cfg.stop_on_max_d:
                status = "CAUSAL_TRIGGER_REACHED"
                break

            # Decoupled remeshing evaluated & prepared inside full transaction guard (R1-GAP-06 explicit status)
            if self.cfg.max_remesh_rejections is not None and remesh_rejected >= self.cfg.max_remesh_rejections:
                max_d_now = max(committed.d_node.values())
                if self.cfg.remesh_enabled and remesh_accepted < self.cfg.max_remesh_cycles and max_d_now >= self.cfg.remesh_trigger_max_d:
                    remesh_required_unresolved = True
                    history.append({
                        "kind": "REMESH_DEFERRED_SAME_MESH_POLICY",
                        "ext_step": committed.ext_step,
                        "u_ext_mm": committed.u_ext_mm,
                        "max_d": max_d_now,
                        "classification": "REMESH_REQUIRED_BUT_UNRESOLVED",
                        "remesh_rejections_reached": remesh_rejected,
                    })
                continue
            pre_remesh_hash = committed.fingerprint()
            want_remesh = False
            prep = None
            remesh_note = ""
            prep_exc: Optional[str] = None
            try:
                want_remesh, prep, remesh_note = evaluate_causal_refinement_and_transfer(committed.clone(), self.cfg)
            except Exception as exc:
                prep_exc = f"REMESH_PREP_EXCEPTION:{type(exc).__name__}:{exc}"
            post_prep_hash = committed.fingerprint()
            assert post_prep_hash == pre_remesh_hash, "Pre-remesh committed state mutated during preparation!"

            if prep_exc is not None:
                attempted_remesh_transitions += 1
                remesh_rejected += 1
                rollback_events.append({
                    "event_type": "REMESH_ROLLED_BACK",
                    "at_ext_step": committed.ext_step,
                    "u_ext_mm": committed.u_ext_mm,
                    "reasons": [prep_exc],
                    "pre_sha256": pre_remesh_hash,
                    "post_rollback_sha256": post_prep_hash,
                    "bit_exact_rollback": pre_remesh_hash == post_prep_hash,
                })
                history.append({
                    "kind": "REMESH_AND_REEQ_REJECTED",
                    "u_ext_mm": committed.u_ext_mm,
                    "reasons": [prep_exc],
                    "note": "Exception isolated in remesh preparation transaction",
                })
                if not self.cfg.rollback_on_rejected_remesh:
                    status = "REMESH_GATE_FAILED"
                    break
                continue

            if want_remesh and prep is not None:
                attempted_remesh_transitions += 1
                transferred_state, cert_report, marked_eids = prep
                try:
                    re_eq = solver.solve_fixed_load_reequilibration(transferred_state.clone())
                    inc_rm_att = int(re_eq.attempted_substep_count if re_eq.attempted_substep_count is not None else re_eq.internal_increments)
                    attempted_internal_incs += max(0, inc_rm_att)
                    attempted_internal_iters += max(0, int(re_eq.internal_iters))
                    attempted_internal_cutbacks += max(0, int(re_eq.internal_cutbacks))
                    rm_ok, rm_metrics, rm_reasons = check_matched_load_remesh_admissibility(
                        committed, transferred_state, re_eq, cert_report
                    )
                except Exception as exc:
                    re_eq = None
                    rm_ok, rm_metrics, rm_reasons = False, {}, [f"REEQ_SOLVER_EXCEPTION:{type(exc).__name__}:{exc}"]
                post_rm_check_hash = committed.fingerprint()
                assert post_rm_check_hash == pre_remesh_hash, "Pre-remesh committed state mutated!"
                if rm_ok and re_eq is not None:
                    remesh_accepted += 1
                    committed = CommittedState(
                        ext_step=committed.ext_step,
                        remesh_cycle=transferred_state.remesh_cycle,
                        u_ext_mm=committed.u_ext_mm,
                        u_disp={int(k): (float(v[0]), float(v[1])) for k, v in re_eq.u_disp.items()},
                        d_node={int(k): float(v) for k, v in re_eq.d_node.items()},
                        d_elem={int(k): float(v) for k, v in re_eq.d_elem.items()},
                        gp_h={(int(e), int(g)): float(v) for (e, g), v in re_eq.gp_h.items()},
                        d_lb={n: max(transferred_state.d_lb[n], float(re_eq.d_node[n])) for n in transferred_state.mesh.nodes},
                        d_ub=dict(transferred_state.d_ub),
                        rf2_kN=float(re_eq.rf2_kN),
                        rf2_top_kN=float(re_eq.rf2_top_kN),
                        rf2_bot_kN=float(re_eq.rf2_bot_kN),
                        e_elastic_kNmm=float(re_eq.e_elastic_kNmm),
                        e_fracture_kNmm=float(re_eq.e_fracture_kNmm),
                        mesh=transferred_state.mesh.clone(),
                        cumulative_internal_incs=committed.cumulative_internal_incs + int(re_eq.internal_increments),
                        cumulative_internal_iters=committed.cumulative_internal_iters + int(re_eq.internal_iters),
                        cumulative_internal_cutbacks=committed.cumulative_internal_cutbacks + int(re_eq.internal_cutbacks),
                    )
                    history.append({
                        "kind": "REMESH_AND_REEQ_ACCEPTED",
                        "remesh_cycle": committed.remesh_cycle,
                        "u_ext_mm": committed.u_ext_mm,
                        "marked_eids_count": len(marked_eids),
                        "n_nodes": len(committed.mesh.nodes),
                        "n_elems": len(committed.mesh.quads) + len(committed.mesh.tris),
                        "committed_sha256": committed.fingerprint(),
                        "metrics": rm_metrics,
                    })
                else:
                    remesh_rejected += 1
                    remesh_required_unresolved = True
                    rm_diag: Dict[str, Any] = {
                        "kind": "REMESH_AND_REEQ_REJECTED",
                        "at_ext_step": committed.ext_step,
                        "remesh_cycle_attempted": transferred_state.remesh_cycle,
                        "u_ext_mm": committed.u_ext_mm,
                        "donor_sha256": pre_remesh_hash,
                        "transferred_sha256": transferred_state.fingerprint(),
                        "marked_eids": marked_eids,
                        "cert_report": cert_report,
                        "reasons": rm_reasons,
                        "metrics": rm_metrics,
                    }
                    if re_eq is not None:
                        rm_diag["reeq_summary"] = {
                            "converged": re_eq.converged,
                            "rf2_kN": re_eq.rf2_kN if math.isfinite(re_eq.rf2_kN) else None,
                            "e_elastic_kNmm": re_eq.e_elastic_kNmm if math.isfinite(re_eq.e_elastic_kNmm) else None,
                            "e_fracture_kNmm": re_eq.e_fracture_kNmm if math.isfinite(re_eq.e_fracture_kNmm) else None,
                            "mech_free_res_kN": re_eq.mech_free_res_kN if math.isfinite(re_eq.mech_free_res_kN) else None,
                            "phase_kkt_res_kNmm": re_eq.phase_kkt_res_kNmm if math.isfinite(re_eq.phase_kkt_res_kNmm) else None,
                            "d_max": max(re_eq.d_node.values()) if re_eq.d_node else None,
                            "internal_iters": re_eq.internal_iters,
                            "failure_diagnostics": re_eq.failure_diagnostics,
                        }
                    rejected_diagnostics.append(rm_diag)
                    rollback_events.append({
                        "event_type": "REMESH_ROLLED_BACK",
                        "at_ext_step": committed.ext_step,
                        "u_ext_mm": committed.u_ext_mm,
                        "reasons": rm_reasons,
                        "pre_sha256": pre_remesh_hash,
                        "post_rollback_sha256": post_rm_check_hash,
                        "bit_exact_rollback": pre_remesh_hash == post_rm_check_hash,
                    })
                    history.append({
                        "kind": "REMESH_AND_REEQ_REJECTED",
                        "u_ext_mm": committed.u_ext_mm,
                        "reasons": rm_reasons,
                        "metrics": rm_metrics,
                        "classification": "REMESH_REQUIRED_BUT_UNRESOLVED",
                        "note": remesh_note,
                    })
                    if not self.cfg.rollback_on_rejected_remesh:
                        status = "REMESH_GATE_FAILED"
                        break

        if status == "RUNNING":
            status = "COMPLETED"
        return {
            "status": status,
            "native_rollback_verdict": nat_msg,
            "mode": self.cfg.mode,
            "u_start_mm": initial_state.u_ext_mm,
            "u_target_mm": u_target_mm,
            "u_final_mm": committed.u_ext_mm,
            "external_advances_accepted": committed.ext_step - initial_state.ext_step,
            "rejected_load_trials": rejected_load_trials,
            "remesh_cycles_accepted": remesh_accepted,
            "remesh_cycles_rejected": remesh_rejected,
            "cumulative_internal_increments": committed.cumulative_internal_incs - initial_state.cumulative_internal_incs,
            "cumulative_internal_iters": committed.cumulative_internal_iters - initial_state.cumulative_internal_iters,
            "cumulative_internal_cutbacks": committed.cumulative_internal_cutbacks - initial_state.cumulative_internal_cutbacks,
            "attempted_load_trials": attempted_load_trials,
            "attempted_remesh_transitions": attempted_remesh_transitions,
            "attempted_internal_increments": attempted_internal_incs,
            "attempted_internal_iters": attempted_internal_iters,
            "attempted_internal_cutbacks": attempted_internal_cutbacks,
            "wall_time_s": time.perf_counter() - t_wall0,
            "cpu_time_s": time.process_time() - t_cpu0,
            "final_n_nodes": len(committed.mesh.nodes),
            "final_n_elems": len(committed.mesh.quads) + len(committed.mesh.tris),
            "remesh_required_but_unresolved": remesh_required_unresolved,
            "committed_state_sha256": committed.fingerprint(),
            "rollback_events": rollback_events,
            "rejected_diagnostics": rejected_diagnostics,
            "history": history,
            "committed_state": committed,
        }
