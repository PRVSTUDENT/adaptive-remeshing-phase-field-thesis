# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/306_method_c_case3_stage_m_full_scale/stage_m3_orchestrator_fixed.py
==============================================================================================
Stage M3 (Offline, 0 solves): Corrected isolated multi-cycle orchestrator module
closing ALL FIVE Stage L3 regressions identified in HND-METHODC-CASE3-STAGEL-LOCAL-20261208-001:
  - L3-CONNECTIVITY-01: True perimeter-edge adjacency ONLY (NO Q4 diagonal edges);
  - L3-CONNECTIVITY-02: Topological degree-1 boundary loop extraction & two-ligament
    hole-aware severance check (notch->hole + hole->true right boundary, without
    inventing edges across the void, and exact true right boundary association);
  - L3-MESH-IDENTITY-01: Canonical geometric/topological physical mesh equivalence
    invariant to node/element renumbering and cyclic vertex ordering (kept separate
    from raw file SHA-256);
  - L3-STOP-FORCE-01: Oriented tensile convention + |RF2| magnitude check against
    governed 5% cumulative tensile peak (rejects large negative compressive RF2 and
    nonpositive peak references);
  - L3-STOP-PROVENANCE-01: Strict binding of connected-crack report, terminal force,
    displacement, mesh, damage representation, and scientific gate status to the exact
    authenticated current terminal (step, increment, state_sha256).
"""

from __future__ import division, print_function

import collections
import hashlib
import math


def _iter_perimeter_edges(quads, tris):
    """Yield undirected perimeter edges (min(a,b), max(a,b)) ONLY — strictly no Q4 diagonals."""
    for conn in quads.values():
        n0, n1, n2, n3 = [int(x) for x in conn]
        for a, b in ((n0, n1), (n1, n2), (n2, n3), (n3, n0)):
            yield (a, b) if a < b else (b, a)
    for conn in tris.values():
        n0, n1, n2 = [int(x) for x in conn]
        for a, b in ((n0, n1), (n1, n2), (n2, n0)):
            yield (a, b) if a < b else (b, a)


def compute_canonical_physical_mesh_sha256(nodes, quads, tris, coord_decimals=6):
    """
    L3-MESH-IDENTITY-01: Canonical physical mesh fingerprint invariant to node ID
    renumbering, element ID renumbering, and cyclic/reversed element vertex ordering,
    while preserving element types, vertex coordinates, and coincident-node slit/flank
    topological separation (via node-valence/incident-element signatures).
    """
    def _qxy(nid):
        x, y = nodes[int(nid)]
        return (round(float(x), coord_decimals), round(float(y), coord_decimals))

    # Build incident-element centroid signature per node ID so distinct coincident-coordinate
    # flank nodes remain topologically distinguishable even under arbitrary renumbering.
    node_inc = collections.defaultdict(list)
    for etype, emap in (("Q4", quads), ("T3", tris)):
        for conn in emap.values():
            pts = [_qxy(n) for n in conn]
            cx = round(sum(p[0] for p in pts) / float(len(pts)), coord_decimals)
            cy = round(sum(p[1] for p in pts) / float(len(pts)), coord_decimals)
            for n in conn:
                node_inc[int(n)].append((etype, cx, cy))

    node_sig = {}
    for nid, inc in node_inc.items():
        node_sig[nid] = (_qxy(nid), tuple(sorted(inc)))

    # Canonicalize each element by cyclic/reversed order of its node signatures
    elem_sigs = []
    for etype, emap in (("Q4", quads), ("T3", tris)):
        for conn in emap.values():
            ring = [node_sig[int(n)] for n in conn]
            k = len(ring)
            rots = [tuple(ring[i:] + ring[:i]) for i in range(k)]
            rev = list(reversed(ring))
            rots.extend(tuple(rev[i:] + rev[:i]) for i in range(k))
            elem_sigs.append((etype, min(rots)))

    elem_sigs.sort()
    h = hashlib.sha256()
    for es in elem_sigs:
        h.update((repr(es) + "\n").encode("utf-8"))
    return h.hexdigest().upper()


def classify_mesh_change_canonical(donor_canonical_sha256, receiver_canonical_sha256):
    """L3-MESH-IDENTITY-01: Distinguish genuine physical remeshing from renumbered/reused mesh."""
    if not donor_canonical_sha256 or not receiver_canonical_sha256:
        raise ValueError("Missing canonical physical mesh SHA-256")
    if donor_canonical_sha256 == receiver_canonical_sha256:
        return "UNCHANGED_MESH_REUSE"
    return "GENUINE_REMESH"


def extract_topological_boundary_loops(nodes, quads, tris):
    """
    L3-CONNECTIVITY-02: Extract all degree-1 topological boundary edges and decompose
    them into connected boundary loops, distinguishing the outer specimen boundary
    (largest bounding-box span) from internal hole boundary loops.
    """
    edge_counts = collections.Counter(_iter_perimeter_edges(quads, tris))
    b_edges = [e for e, c in edge_counts.items() if c == 1]
    b_adj = collections.defaultdict(set)
    for a, b in b_edges:
        b_adj[a].add(b)
        b_adj[b].add(a)

    visited = set()
    loops = []
    for start in sorted(b_adj.keys()):
        if start in visited:
            continue
        comp = set()
        q = collections.deque([start])
        visited.add(start)
        while q:
            u = q.popleft()
            comp.add(u)
            for w in b_adj[u]:
                if w not in visited:
                    visited.add(w)
                    q.append(w)
        xs = [float(nodes[n][0]) for n in comp]
        ys = [float(nodes[n][1]) for n in comp]
        span = (max(xs) - min(xs)) + (max(ys) - min(ys))
        loops.append({
            "nodes": comp,
            "xmin": min(xs),
            "xmax": max(xs),
            "ymin": min(ys),
            "ymax": max(ys),
            "span": span,
        })

    if not loops:
        return {"outer_loop": set(), "hole_loops": [], "right_boundary_nodes": set(), "outer_xmax_mm": 0.0}

    loops.sort(key=lambda l: l["span"], reverse=True)
    outer = loops[0]
    hole_loops = [l["nodes"] for l in loops[1:]]
    right_tol = 1.0e-3
    right_nodes = {n for n in outer["nodes"] if abs(float(nodes[n][0]) - outer["xmax"]) <= right_tol}
    return {
        "outer_loop": outer["nodes"],
        "hole_loops": hole_loops,
        "right_boundary_nodes": right_nodes,
        "outer_xmax_mm": float(outer["xmax"]),
    }


def evaluate_topological_connected_crack(
    nodes,
    quads,
    tris,
    d_by_nid,
    bound_step,
    bound_increment,
    bound_state_sha256,
    damage_representation="AUTHENTIC_SOLVER_NATIVE_FIL_U3",
    damage_thresh=0.90,
    notch_root_xy=(10.0, 70.0),
    notch_seed_radius_mm=1.5,
):
    """
    L3-CONNECTIVITY-01 & L3-CONNECTIVITY-02 & L3-STOP-PROVENANCE-01:
      - Uses true perimeter-edge adjacency ONLY (strictly NO Q4 diagonal connections);
      - Extracts exact outer right boundary and internal hole boundary loops from mesh topology;
      - Checks BOTH:
          (a) direct single-ligament crack (notch root -> true right boundary), AND
          (b) two-ligament hole-aware severance (notch root -> hole loop AND same hole loop -> true right boundary);
      - Binds report directly to (bound_step, bound_increment, bound_state_sha256, damage_representation).
    """
    damaged_nodes = {int(n) for n, v in d_by_nid.items() if math.isfinite(float(v)) and float(v) >= damage_thresh}
    topo = extract_topological_boundary_loops(nodes, quads, tris)
    right_nodes = topo["right_boundary_nodes"]
    hole_loops = topo["hole_loops"]

    # Build perimeter-edge-only damaged adjacency graph
    adj = collections.defaultdict(set)
    for a, b in _iter_perimeter_edges(quads, tris):
        if a in damaged_nodes and b in damaged_nodes:
            adj[a].add(b)
            adj[b].add(a)

    def _bfs(seed_set):
        vis = set(seed_set)
        q = collections.deque(seed_set)
        while q:
            u = q.popleft()
            for w in adj.get(u, ()):
                if w not in vis:
                    vis.add(w)
                    q.append(w)
        return vis

    nx0, ny0 = float(notch_root_xy[0]), float(notch_root_xy[1])
    notch_seeds = {
        n for n in damaged_nodes
        if math.hypot(float(nodes[n][0]) - nx0, float(nodes[n][1]) - ny0) <= notch_seed_radius_mm
    }
    comp_from_notch = _bfs(notch_seeds)
    direct_reaches_right = bool(comp_from_notch & right_nodes)

    # Check two-ligament hole-aware severance without creating void edges
    pre_hole_severed_loops = []
    post_hole_severed_loops = []
    two_ligament_severed = False
    for idx_h, hloop in enumerate(hole_loops):
        notch_hits_hole = bool(comp_from_notch & hloop)
        if notch_hits_hole:
            pre_hole_severed_loops.append(idx_h)
        hole_damaged_seeds = damaged_nodes & hloop
        comp_from_hole = _bfs(hole_damaged_seeds)
        hole_hits_right = bool(comp_from_hole & right_nodes)
        if hole_hits_right:
            post_hole_severed_loops.append(idx_h)
        if notch_hits_hole and hole_hits_right:
            two_ligament_severed = True

    all_connected_nodes = set(comp_from_notch)
    for idx_h in pre_hole_severed_loops:
        all_connected_nodes |= _bfs(damaged_nodes & hole_loops[idx_h])
    max_x = max((float(nodes[n][0]) for n in all_connected_nodes), default=nx0)

    return {
        "bound_step": int(bound_step),
        "bound_increment": int(bound_increment),
        "bound_state_sha256": str(bound_state_sha256),
        "damage_representation": str(damage_representation),
        "adjacency_mode": "PERIMETER_EDGES_ONLY_NO_Q4_DIAGONALS",
        "damage_thresh": float(damage_thresh),
        "n_damaged_nodes": len(damaged_nodes),
        "notch_seed_count": len(notch_seeds),
        "n_internal_hole_loops": len(hole_loops),
        "outer_right_boundary_x_mm": topo["outer_xmax_mm"],
        "direct_notch_to_right_boundary": bool(direct_reaches_right),
        "pre_hole_ligament_severed": len(pre_hole_severed_loops) > 0,
        "post_hole_ligament_severed": len(post_hole_severed_loops) > 0,
        "two_ligament_hole_severance": bool(two_ligament_severed),
        "reaches_true_right_boundary": bool(direct_reaches_right or two_ligament_severed),
        "max_connected_x_mm": float(max_x),
    }


class QualifiedCase3CycleTracker(object):
    """
    L3-STOP-FORCE-01 & L3-STOP-PROVENANCE-01 compliant multi-cycle tracker:
      - Oriented tensile convention (tensile RF2 > 0);
      - Uses |RF2| / cumulative_tensile_peak_rf2 <= 0.05 (rejects large negative
        compressive RF2 as non-severed compressive response);
      - Rejects missing/nonpositive tensile peak references;
      - Binds connected_crack_report to exact (accepted_step, accepted_inc, terminal_state_sha256)
        and requires authentic damage representation + scientific_gates_passed.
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
        terminal_state_sha256,
        actual_terminal_u2_mm,
        actual_terminal_rf2_kN,
        cycle_peak_rf2_kN,
        canonical_mesh_sha256,
        raw_mesh_sha256,
        connected_crack_report,
        solver_completed=True,
        scientific_gates_passed=True,
        prev_canonical_mesh_sha256=None,
    ):
        for label, val in (
            ("actual_terminal_u2_mm", actual_terminal_u2_mm),
            ("actual_terminal_rf2_kN", actual_terminal_rf2_kN),
            ("cycle_peak_rf2_kN", cycle_peak_rf2_kN),
        ):
            if val is None or not math.isfinite(float(val)):
                raise ValueError("Invalid non-finite or missing %s at Cycle %d: %r" % (label, cycle_idx, val))
        if not terminal_state_sha256 or not isinstance(terminal_state_sha256, str):
            raise ValueError("L3-STOP-PROVENANCE-01: Missing authenticated terminal_state_sha256")

        u2_t = float(actual_terminal_u2_mm)
        rf2_t = float(actual_terminal_rf2_kN)
        pk_c = float(cycle_peak_rf2_kN)

        if not solver_completed:
            return {
                "cycle_idx": int(cycle_idx),
                "decision": "STOP_SOLVER_INCOMPLETE_DIAGNOSTIC",
                "should_stop": True,
                "reason": "Solver did not complete cleanly; never misclassify as physical severance.",
                "cumulative_peak_rf2_kN": self.cumulative_peak_rf2_kN,
            }

        # L3-STOP-PROVENANCE-01: Verify exact current-frame provenance binding
        if not isinstance(connected_crack_report, dict):
            raise ValueError("L3-STOP-PROVENANCE-01: Missing current-frame connected_crack_report")
        if (
            connected_crack_report.get("bound_step") != int(accepted_step)
            or connected_crack_report.get("bound_increment") != int(accepted_inc)
            or connected_crack_report.get("bound_state_sha256") != str(terminal_state_sha256)
        ):
            raise ValueError(
                "L3-STOP-PROVENANCE-01: connected_crack_report provenance mismatch vs current terminal state "
                "(report=%s/%s/%s vs state=%d/%d/%s)"
                % (
                    connected_crack_report.get("bound_step"),
                    connected_crack_report.get("bound_increment"),
                    connected_crack_report.get("bound_state_sha256"),
                    int(accepted_step), int(accepted_inc), str(terminal_state_sha256),
                )
            )
        if not str(connected_crack_report.get("damage_representation", "")).startswith("AUTHENTIC_"):
            raise ValueError("L3-STOP-PROVENANCE-01: Non-authentic damage representation: %r" % (connected_crack_report.get("damage_representation"),))

        # Update cumulative positive tensile peak reference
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
            else classify_mesh_change_canonical(prev_canonical_mesh_sha256, canonical_mesh_sha256)
        )

        # L3-STOP-FORCE-01: Magnitude-based low-force criterion under oriented tensile convention
        abs_rf_ratio = abs(rf2_t) / self.cumulative_peak_rf2_kN
        signed_rf_ratio = rf2_t / self.cumulative_peak_rf2_kN
        low_force_magnitude = (abs_rf_ratio <= self.severance_rf_ratio)
        substantial_compressive = (rf2_t < 0.0) and (abs_rf_ratio > self.severance_rf_ratio)
        crack_severed = bool(connected_crack_report.get("reaches_true_right_boundary", False))

        if not scientific_gates_passed:
            decision = "HOLD_SCIENTIFIC_GATE_FAILED"
            should_stop = True
            reason = "Solver completed but one or more scientific acceptance gates failed; do not certify physical severance."
        elif substantial_compressive:
            decision = "CONTINUE_COMPRESSIVE_FORCE_NOT_SEVERED"
            should_stop = False
            reason = (
                "Large negative compressive reaction force RF2=%.6f kN (|RF2|/peak=%.2f%% > %.1f%%) "
                "is rejected as fracture completion under L3-STOP-FORCE-01."
                % (rf2_t, 100.0 * abs_rf_ratio, 100.0 * self.severance_rf_ratio)
            )
        elif low_force_magnitude and crack_severed:
            decision = "STOP_PHYSICAL_SEVERANCE_VERIFIED"
            should_stop = True
            reason = (
                "|RF2|=%.6f kN is %.2f%% of cumulative tensile peak %.6f kN (<= %.1f%%) "
                "AND authenticated topological crack reaches true right boundary (direct=%s, two_lig=%s)."
                % (abs(rf2_t), 100.0 * abs_rf_ratio, self.cumulative_peak_rf2_kN, 100.0 * self.severance_rf_ratio,
                   connected_crack_report["direct_notch_to_right_boundary"],
                   connected_crack_report["two_ligament_hole_severance"])
            )
        elif low_force_magnitude and not crack_severed:
            decision = "CONTINUE_LOW_FORCE_LIGAMENT_INTACT"
            should_stop = False
            reason = (
                "|RF2|=%.6f kN <= %.1f%% of cumulative peak, but topological crack has NOT reached true right boundary."
                % (abs(rf2_t), 100.0 * self.severance_rf_ratio)
            )
        else:
            decision = "CONTINUE_ACTIVE_PROPAGATION"
            should_stop = False
            reason = "Active tensile ligament (|RF2|=%.6f kN = %.2f%% of cumulative peak %.6f kN)." % (
                abs(rf2_t), 100.0 * abs_rf_ratio, self.cumulative_peak_rf2_kN
            )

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
            "signed_rf2_ratio_to_cumulative_peak": signed_rf_ratio,
            "canonical_mesh_sha256": canonical_mesh_sha256,
            "raw_mesh_sha256": raw_mesh_sha256,
            "mesh_event": mesh_event,
            "connected_crack": connected_crack_report,
            "scientific_gates_passed": bool(scientific_gates_passed),
            "decision": decision,
            "should_stop": should_stop,
            "reason": reason,
        }
        self.cycles.append(rec)
        return rec
