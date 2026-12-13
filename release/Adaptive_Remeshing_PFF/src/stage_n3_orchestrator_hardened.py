# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/307_method_c_case3_stage_n_full_scale/stage_n3_orchestrator_hardened.py
=================================================================================================
Pure-offline Stage M3/N3 hardening closing the four remaining findings from
HND-METHODC-CASE3-STAGEM-LOCAL-20261208-001:
  - M3-PROVENANCE-02: Removes unsafe True defaults on solver_completed & scientific_gates_passed;
    enforces 64-hex SHA-256 syntax + optional on-disk file hash authentication + strict allowlist
    of supported authentic damage representations;
  - M3-PEAK-01: Updates cumulative_peak_rf2_kN ONLY AFTER scientific_gates_passed is verified True
    (invalid cycles never contaminate cumulative peak; recorded separately as diagnostic);
  - M3-MESH-02: Documents explicit geometric equivalence tolerance (1e-6 mm) alongside raw SHA-256,
    element-type counts, min GP detJ, and local h/l0 distribution;
  - M3-CONNECTIVITY-03: Validates that every degree-1 boundary component is a valid 2-regular
    closed manifold loop (rejecting nonmanifold vertices of degree != 2 or open boundary chains)
    and labels threshold connectivity explicitly as a topological diagnostic rather than proof of
    literal geometric separation.
"""

from __future__ import division, print_function

import collections
import hashlib
import importlib.util
import math
import os
import re
import sys

PKG307_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(PKG307_DIR, "..", "..", ".."))
PKG306_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "306_method_c_case3_stage_m_full_scale")

ALLOWED_AUTHENTIC_DAMAGE_REPS = frozenset([
    "AUTHENTIC_SOLVER_NATIVE_FIL_U3",
    "AUTHENTIC_SOLVER_NATIVE_DAT_NODE_PRINT_U3",
    "AUTHENTIC_SOLVER_NATIVE_UEL_SNAPSHOT_D",
])
SHA256_HEX_RE = re.compile(r"^[0-9A-F]{64}$")


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# SUPERVISOR V2: bundled sibling (was REPO_ROOT-relative PKG306_DIR).
m3 = _load("pkg307_pkg306_m3", os.path.join(PKG307_DIR, "stage_m3_orchestrator_fixed.py"))


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def audit_mesh_identity_and_quality_m3(nodes, quads, tris, raw_inp_sha256, l0_mm=0.285, coord_decimals=6):
    """
    M3-MESH-02: Compute canonical physical mesh fingerprint with explicit tolerance metadata
    alongside raw SHA-256, element-type counts, min GP detJ, and local h/l0 distribution.
    """
    canon_sha = m3.compute_canonical_physical_mesh_sha256(nodes, quads, tris, coord_decimals=coord_decimals)
    hs = []
    min_detj = float("inf")
    for conn in quads.values():
        pts = [nodes[int(n)] for n in conn]
        # Shoelace area & edge lengths
        area = 0.5 * abs(sum(pts[i][0] * pts[(i + 1) % 4][1] - pts[(i + 1) % 4][0] * pts[i][1] for i in range(4)))
        if area <= 0.0:
            raise ValueError("Non-positive Q4 area detected")
        min_detj = min(min_detj, area / 4.0)
        hs.append(math.sqrt(area))
    for conn in tris.values():
        pts = [nodes[int(n)] for n in conn]
        area = 0.5 * abs((pts[1][0] - pts[0][0]) * (pts[2][1] - pts[0][1]) - (pts[2][0] - pts[0][0]) * (pts[1][1] - pts[0][1]))
        if area <= 0.0:
            raise ValueError("Non-positive T3 area detected")
        min_detj = min(min_detj, 2.0 * area)
        hs.append(math.sqrt(2.0 * area))
    return {
        "canonical_mesh_sha256": canon_sha,
        "canonical_coord_tolerance_mm": float(10.0 ** (-coord_decimals)),
        "raw_inp_sha256": str(raw_inp_sha256),
        "n_quads": len(quads),
        "n_tris": len(tris),
        "n_phys_elements": len(quads) + len(tris),
        "min_detj_est": float(min_detj) if hs else 0.0,
        "h_over_l0_min": float(min(hs) / l0_mm) if hs else 0.0,
        "h_over_l0_median": float(sorted(hs)[len(hs) // 2] / l0_mm) if hs else 0.0,
        "h_over_l0_max": float(max(hs) / l0_mm) if hs else 0.0,
        "qualification_note": "Canonical fingerprint inequality alone does not certify adaptive refinement quality; inspect h/l0, detJ, and element counts jointly.",
    }


def extract_and_validate_manifold_boundary_loops(nodes, quads, tris):
    """
    M3-CONNECTIVITY-03: Validate that every degree-1 boundary component is a valid
    2-regular closed manifold loop (every boundary vertex has boundary degree == 2).
    Rejects nonmanifold pinch vertices or open/broken boundary chains!
    """
    edge_counts = collections.Counter(m3._iter_perimeter_edges(quads, tris))
    nonmanifold_edges = [e for e, c in edge_counts.items() if c > 2]
    if nonmanifold_edges:
        raise ValueError("M3-CONNECTIVITY-03 nonmanifold interior edge shared by >2 elements: %r" % (nonmanifold_edges[:3],))
    b_edges = [e for e, c in edge_counts.items() if c == 1]
    b_adj = collections.defaultdict(set)
    for a, b in b_edges:
        b_adj[a].add(b)
        b_adj[b].add(a)
    bad_deg = {n: len(nbrs) for n, nbrs in b_adj.items() if len(nbrs) != 2}
    if bad_deg:
        raise ValueError("M3-CONNECTIVITY-03 malformed/nonmanifold boundary vertices (degree != 2): %r" % (list(bad_deg.items())[:5],))
    return m3.extract_topological_boundary_loops(nodes, quads, tris)


def evaluate_hardened_topological_crack(
    nodes, quads, tris, d_by_nid,
    bound_step, bound_increment, bound_state_sha256,
    damage_representation,
    damage_thresh=0.90,
    notch_root_xy=(10.0, 70.0),
    notch_seed_radius_mm=1.5,
):
    if damage_representation not in ALLOWED_AUTHENTIC_DAMAGE_REPS:
        raise ValueError("M3-PROVENANCE-02 unsupported damage_representation %r; allowed=%r" % (
            damage_representation, sorted(ALLOWED_AUTHENTIC_DAMAGE_REPS)
        ))
    if not SHA256_HEX_RE.match(str(bound_state_sha256)):
        raise ValueError("M3-PROVENANCE-02 invalid 64-hex uppercase SHA-256: %r" % (bound_state_sha256,))
    # Validate manifold closed boundary loops first (M3-CONNECTIVITY-03)
    extract_and_validate_manifold_boundary_loops(nodes, quads, tris)
    rep = m3.evaluate_topological_connected_crack(
        nodes, quads, tris, d_by_nid,
        bound_step=bound_step,
        bound_increment=bound_increment,
        bound_state_sha256=bound_state_sha256,
        damage_representation=damage_representation,
        damage_thresh=damage_thresh,
        notch_root_xy=notch_root_xy,
        notch_seed_radius_mm=notch_seed_radius_mm,
    )
    rep["manifold_boundary_loops_verified"] = True
    rep["diagnostic_qualification"] = "Threshold-based perimeter-edge topological diagnostic (d >= %.2f); not a literal geometric separation proof." % damage_thresh
    return rep


class HardenedCase3CycleTracker(object):
    """
    M3-PROVENANCE-02 & M3-PEAK-01 compliant tracker:
      - Requires explicit solver_completed and scientific_gates_passed arguments (NO unsafe True defaults);
      - Validates 64-hex SHA-256 syntax (and optional on-disk state artifact hash);
      - Uses strict allowlist ALLOWED_AUTHENTIC_DAMAGE_REPS;
      - Updates cumulative_peak_rf2_kN ONLY AFTER scientific_gates_passed is True so invalid
        cycles can NEVER contaminate the tensile peak reference used in future stopping checks!
    """

    def __init__(self, severance_rf_ratio=0.05):
        self.severance_rf_ratio = float(severance_rf_ratio)
        self.cumulative_peak_rf2_kN = None
        self.accepted_cycles = []
        self.diagnostic_rejected_cycles = []

    def record_cycle_and_evaluate_stop(
        self,
        *,
        cycle_idx,
        accepted_step,
        accepted_inc,
        terminal_state_sha256,
        actual_terminal_u2_mm,
        actual_terminal_rf2_kN,
        cycle_peak_rf2_kN,
        canonical_mesh_sha256,
        raw_mesh_sha256,
        connected_crack_report,
        solver_completed,
        scientific_gates_passed,
        terminal_state_artifact_path=None,
        prev_canonical_mesh_sha256=None,
    ):
        if not isinstance(solver_completed, bool) or not isinstance(scientific_gates_passed, bool):
            raise ValueError("M3-PROVENANCE-02: solver_completed and scientific_gates_passed must be explicit booleans")
        for label, val in (
            ("actual_terminal_u2_mm", actual_terminal_u2_mm),
            ("actual_terminal_rf2_kN", actual_terminal_rf2_kN),
            ("cycle_peak_rf2_kN", cycle_peak_rf2_kN),
        ):
            if val is None or not math.isfinite(float(val)):
                raise ValueError("Invalid non-finite or missing %s at Cycle %d: %r" % (label, cycle_idx, val))

        if not SHA256_HEX_RE.match(str(terminal_state_sha256)):
            raise ValueError("M3-PROVENANCE-02: terminal_state_sha256 must be valid 64-hex uppercase SHA-256")
        if terminal_state_artifact_path is not None:
            if not os.path.isfile(terminal_state_artifact_path):
                raise ValueError("M3-PROVENANCE-02: missing terminal_state_artifact_path: %s" % terminal_state_artifact_path)
            actual_h = _sha256_file(terminal_state_artifact_path)
            if actual_h != str(terminal_state_sha256):
                raise ValueError("M3-PROVENANCE-02: on-disk artifact hash %s != declared %s" % (actual_h, terminal_state_sha256))

        u2_t = float(actual_terminal_u2_mm)
        rf2_t = float(actual_terminal_rf2_kN)
        pk_c = float(cycle_peak_rf2_kN)

        if not solver_completed:
            rec = {
                "cycle_idx": int(cycle_idx),
                "decision": "STOP_SOLVER_INCOMPLETE_DIAGNOSTIC",
                "should_stop": True,
                "diagnostic_unaccepted_peak_rf2_kN": pk_c,
                "cumulative_peak_rf2_kN": self.cumulative_peak_rf2_kN,
            }
            self.diagnostic_rejected_cycles.append(rec)
            return rec

        # M3-PEAK-01: Check scientific_gates_passed BEFORE updating cumulative_peak_rf2_kN!
        if not scientific_gates_passed:
            rec = {
                "cycle_idx": int(cycle_idx),
                "decision": "HOLD_SCIENTIFIC_GATE_FAILED",
                "should_stop": True,
                "diagnostic_unaccepted_peak_rf2_kN": pk_c,
                "cumulative_peak_rf2_kN": self.cumulative_peak_rf2_kN,
                "reason": "Scientific gate failed; cumulative tensile peak NOT updated (M3-PEAK-01).",
            }
            self.diagnostic_rejected_cycles.append(rec)
            return rec

        # M3-PROVENANCE-02: Strict current-frame binding & representation allowlist
        if not isinstance(connected_crack_report, dict):
            raise ValueError("M3-PROVENANCE-02: Missing current-frame connected_crack_report")
        if (
            connected_crack_report.get("bound_step") != int(accepted_step)
            or connected_crack_report.get("bound_increment") != int(accepted_inc)
            or connected_crack_report.get("bound_state_sha256") != str(terminal_state_sha256)
        ):
            raise ValueError("M3-PROVENANCE-02: connected_crack_report provenance mismatch vs current terminal state")
        if connected_crack_report.get("damage_representation") not in ALLOWED_AUTHENTIC_DAMAGE_REPS:
            raise ValueError("M3-PROVENANCE-02: damage_representation not in strict allowlist: %r" % (
                connected_crack_report.get("damage_representation"),
            ))

        # Only now (after scientific acceptance!) update cumulative tensile peak
        cand_peak = max(pk_c, rf2_t)
        if self.cumulative_peak_rf2_kN is None:
            if cand_peak <= 0.0:
                raise ValueError("L3-STOP-FORCE-01: Missing or nonpositive valid tensile peak reference: %r" % cand_peak)
            self.cumulative_peak_rf2_kN = cand_peak
        elif cand_peak > self.cumulative_peak_rf2_kN:
            self.cumulative_peak_rf2_kN = cand_peak

        mesh_event = (
            "INITIAL_COARSE_CYCLE"
            if prev_canonical_mesh_sha256 is None
            else m3.classify_mesh_change_canonical(prev_canonical_mesh_sha256, canonical_mesh_sha256)
        )
        abs_rf_ratio = abs(rf2_t) / self.cumulative_peak_rf2_kN
        low_force_mag = (abs_rf_ratio <= self.severance_rf_ratio)
        substantial_compressive = (rf2_t < 0.0) and (abs_rf_ratio > self.severance_rf_ratio)
        crack_severed = bool(connected_crack_report.get("reaches_true_right_boundary", False))

        if substantial_compressive:
            decision = "CONTINUE_COMPRESSIVE_FORCE_NOT_SEVERED"
            should_stop = False
        elif low_force_mag and crack_severed:
            decision = "STOP_PHYSICAL_SEVERANCE_VERIFIED"
            should_stop = True
        elif low_force_mag and not crack_severed:
            decision = "CONTINUE_LOW_FORCE_LIGAMENT_INTACT"
            should_stop = False
        else:
            decision = "CONTINUE_ACTIVE_PROPAGATION"
            should_stop = False

        rec = {
            "cycle_idx": int(cycle_idx),
            "accepted_step": int(accepted_step),
            "accepted_inc": int(accepted_inc),
            "terminal_state_sha256": str(terminal_state_sha256),
            "actual_terminal_u2_mm": u2_t,
            "actual_terminal_rf2_kN": rf2_t,
            "cycle_peak_rf2_kN": pk_c,
            "cumulative_peak_rf2_kN": self.cumulative_peak_rf2_kN,
            "abs_rf2_ratio_to_cumulative_peak": abs_rf_ratio,
            "canonical_mesh_sha256": canonical_mesh_sha256,
            "raw_mesh_sha256": raw_mesh_sha256,
            "mesh_event": mesh_event,
            "connected_crack": connected_crack_report,
            "decision": decision,
            "should_stop": should_stop,
        }
        self.accepted_cycles.append(rec)
        return rec
