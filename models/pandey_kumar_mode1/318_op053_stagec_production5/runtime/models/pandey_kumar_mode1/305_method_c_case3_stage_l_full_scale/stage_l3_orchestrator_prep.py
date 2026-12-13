# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/305_method_c_case3_stage_l_full_scale/stage_l3_orchestrator_prep.py
=============================================================================================
Stage L3 (Offline, 0 solves): Isolated integrated multi-cycle adaptive orchestrator
building blocks combining all qualified Phase 1, Phase 2, Package 297 R2, Package 304
and Package 305 mechanisms without modifying legacy 290/cost_analysis scripts:
  - Authentic accepted-state identity tracking (step/inc/u2/rf2/lpf/hash, no nominal targets);
  - Cumulative physical peak RF2 preservation across accepted cycles (zero/near-zero safe);
  - Graph-based connected-crack severance detector (notch root -> far boundary on d >= thresh);
  - Genuine remeshing vs unchanged-mesh reuse detector (exact mesh topology SHA-256);
  - Governed cycle stopping decision combining force drop + connected-crack + valid remesh checks.
"""

from __future__ import division, print_function

import collections
import hashlib
import math


def compute_mesh_topology_sha256(nodes, quads, tris):
    """Deterministic SHA-256 fingerprint of physical mesh coordinates and connectivity."""
    h = hashlib.sha256()
    for nid in sorted(nodes.keys()):
        x, y = nodes[nid]
        h.update(("N:%d:%.10f:%.10f\n" % (int(nid), float(x), float(y))).encode("utf-8"))
    for eid in sorted(quads.keys()):
        h.update(("Q:%d:%s\n" % (int(eid), ",".join(str(int(n)) for n in quads[eid]))).encode("utf-8"))
    for eid in sorted(tris.keys()):
        h.update(("T:%d:%s\n" % (int(eid), ",".join(str(int(n)) for n in tris[eid]))).encode("utf-8"))
    return h.hexdigest().upper()


def classify_mesh_change(donor_mesh_sha256, receiver_mesh_sha256):
    """Distinguish genuine remeshing from unchanged mesh reuse."""
    if not donor_mesh_sha256 or not receiver_mesh_sha256:
        raise ValueError("Missing mesh SHA-256 for remesh classification")
    if donor_mesh_sha256 == receiver_mesh_sha256:
        return "UNCHANGED_MESH_REUSE"
    return "GENUINE_REMESH"


def evaluate_graph_connected_crack(
    nodes, quads, tris, d_by_nid,
    damage_thresh=0.90,
    notch_root_xy=(10.0, 70.0),
    notch_seed_radius_mm=1.5,
    far_boundary_x_mm=65.0,
    far_boundary_tol_mm=0.75,
):
    """
    Build the physical element adjacency graph restricted to damaged nodes (d >= damage_thresh)
    and check whether a continuous connected crack path exists from the initial notch root
    region to the far specimen boundary (x >= far_boundary_x_mm - far_boundary_tol_mm).
    """
    damaged_nodes = {int(n) for n, v in d_by_nid.items() if math.isfinite(float(v)) and float(v) >= damage_thresh}
    if not damaged_nodes:
        return {
            "damage_thresh": damage_thresh,
            "n_damaged_nodes": 0,
            "seed_nodes_count": 0,
            "connected_component_size": 0,
            "max_connected_x_mm": float(notch_root_xy[0]),
            "reaches_far_boundary": False,
        }

    adj = collections.defaultdict(set)
    for elem_map in (quads, tris):
        for conn in elem_map.values():
            d_in = [int(n) for n in conn if int(n) in damaged_nodes]
            if len(d_in) >= 2:
                for i in range(len(d_in)):
                    for j in range(i + 1, len(d_in)):
                        a, b = d_in[i], d_in[j]
                        adj[a].add(b)
                        adj[b].add(a)

    nx0, ny0 = float(notch_root_xy[0]), float(notch_root_xy[1])
    seeds = [
        n for n in damaged_nodes
        if math.hypot(float(nodes[n][0]) - nx0, float(nodes[n][1]) - ny0) <= notch_seed_radius_mm
    ]
    visited = set(seeds)
    q = collections.deque(seeds)
    while q:
        u = q.popleft()
        for w in adj.get(u, ()):
            if w not in visited:
                visited.add(w)
                q.append(w)

    max_x = max((float(nodes[n][0]) for n in visited), default=nx0)
    reaches_far = bool(visited) and (max_x >= far_boundary_x_mm - far_boundary_tol_mm)
    return {
        "damage_thresh": damage_thresh,
        "n_damaged_nodes": len(damaged_nodes),
        "seed_nodes_count": len(seeds),
        "connected_component_size": len(visited),
        "max_connected_x_mm": float(max_x),
        "reaches_far_boundary": bool(reaches_far),
    }


class IntegratedCase3CycleTracker(object):
    """
    Stateful multi-cycle tracker enforcing:
      - Actual accepted-state provenance (never nominal targets);
      - Cumulative physical peak RF2 across accepted cycles (never reset per cycle);
      - Strict rejection of missing / non-finite terminal displacement or reaction force;
      - Governed severance stopping requiring BOTH force drop below threshold AND
        graph-connected far-boundary crack evidence (or explicit fracture-completion check).
    """

    def __init__(self, severance_rf_ratio=0.05):
        self.severance_rf_ratio = float(severance_rf_ratio)
        self.cumulative_peak_rf2_kN = None
        self.cycles = []

    def record_cycle_and_evaluate_stop(
        self,
        cycle_idx,
        accepted_step,
        accepted_inc,
        actual_terminal_u2_mm,
        actual_terminal_rf2_kN,
        cycle_peak_rf2_kN,
        mesh_sha256,
        connected_crack_report,
        solver_completed=True,
        prev_mesh_sha256=None,
    ):
        for label, val in (
            ("actual_terminal_u2_mm", actual_terminal_u2_mm),
            ("actual_terminal_rf2_kN", actual_terminal_rf2_kN),
            ("cycle_peak_rf2_kN", cycle_peak_rf2_kN),
        ):
            if val is None or not math.isfinite(float(val)):
                raise ValueError("Invalid non-finite or missing %s at Cycle %d: %r" % (label, cycle_idx, val))

        u2_t = float(actual_terminal_u2_mm)
        rf2_t = float(actual_terminal_rf2_kN)
        pk_c = float(cycle_peak_rf2_kN)

        if not solver_completed:
            return {
                "cycle_idx": int(cycle_idx),
                "decision": "STOP_SOLVER_INCOMPLETE_DIAGNOSTIC",
                "should_stop": True,
                "reason": "Solver did not complete cleanly; do not misclassify as physical severance.",
                "cumulative_peak_rf2_kN": self.cumulative_peak_rf2_kN,
            }

        if self.cumulative_peak_rf2_kN is None or pk_c > self.cumulative_peak_rf2_kN:
            self.cumulative_peak_rf2_kN = pk_c
        if rf2_t > self.cumulative_peak_rf2_kN:
            self.cumulative_peak_rf2_kN = rf2_t

        mesh_event = "INITIAL_COARSE_CYCLE" if prev_mesh_sha256 is None else classify_mesh_change(prev_mesh_sha256, mesh_sha256)
        rf_ratio = (rf2_t / self.cumulative_peak_rf2_kN) if self.cumulative_peak_rf2_kN > 0.0 else 0.0
        force_below_thresh = (rf_ratio <= self.severance_rf_ratio)
        crack_connected_far = bool(connected_crack_report.get("reaches_far_boundary", False))

        if force_below_thresh and crack_connected_far:
            decision = "STOP_PHYSICAL_SEVERANCE_VERIFIED"
            should_stop = True
            reason = (
                "Terminal RF2=%.6f kN is %.2f%% of cumulative peak %.6f kN (<= %.1f%%) "
                "AND graph-connected crack reaches far boundary (x=%.2f mm)."
                % (rf2_t, 100.0 * rf_ratio, self.cumulative_peak_rf2_kN, 100.0 * self.severance_rf_ratio,
                   connected_crack_report["max_connected_x_mm"])
            )
        elif force_below_thresh and not crack_connected_far:
            decision = "CONTINUE_LOW_FORCE_LIGAMENT_INTACT"
            should_stop = False
            reason = (
                "Terminal RF2=%.6f kN is below %.1f%% of cumulative peak %.6f kN, "
                "but connected crack has NOT reached far boundary (max_x=%.2f mm); continue without premature termination."
                % (rf2_t, 100.0 * self.severance_rf_ratio, self.cumulative_peak_rf2_kN,
                   connected_crack_report["max_connected_x_mm"])
            )
        else:
            decision = "CONTINUE_ACTIVE_PROPAGATION"
            should_stop = False
            reason = "Active load-bearing ligament (RF2=%.6f kN = %.2f%% of cumulative peak %.6f kN)." % (
                rf2_t, 100.0 * rf_ratio, self.cumulative_peak_rf2_kN
            )

        rec = {
            "cycle_idx": int(cycle_idx),
            "accepted_step": int(accepted_step),
            "accepted_inc": int(accepted_inc),
            "actual_terminal_u2_mm": u2_t,
            "actual_terminal_rf2_kN": rf2_t,
            "cycle_peak_rf2_kN": pk_c,
            "cumulative_peak_rf2_kN": self.cumulative_peak_rf2_kN,
            "rf2_ratio_to_cumulative_peak": rf_ratio,
            "mesh_sha256": mesh_sha256,
            "mesh_event": mesh_event,
            "connected_crack": connected_crack_report,
            "decision": decision,
            "should_stop": should_stop,
            "reason": reason,
        }
        self.cycles.append(rec)
        return rec
