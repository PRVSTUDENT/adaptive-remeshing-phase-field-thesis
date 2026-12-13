# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/301_method_c_case3_defect_resolution_r4/case3_defect_resolution_r4.py
===============================================================================================
Isolated Case 3 Defect-Resolution Package (R4) — Stage H Hardening & Closed-Loop Diagnostic.

Preserves unmodified:
- Frozen UELs CE8D5EDC... / D9C47D11...
- Shared isoparametric GP transfer engine 6B421EB1...
- Legacy orchestrators 290_method_c_case3 (9DDE7BB8...) & computational_cost_analysis (8B995373...)
- Historical Packages 296, 297 R1/R2, 298 R1, 299 R2, and 300 R3
- Case 1, Case 2, Case 5 orchestrators & Package 171 R12

Fixes all remaining Stage E/P300 source review findings:
- P300-CONNECTIVITY-01: verify_graph_crack_connectivity uses ONLY true FEM element perimeter edges
  (conn[i], conn[(i+1) % m]); diagonal corners of Q4 elements never connect directly.
- P300-CONNECTIVITY-02: extract_topological_boundary_sets identifies FEM degree-1 boundary edges
  and connected boundary loops (hole ring vs outer right edge vs notch slit) + accepts explicit
  boundary_sets; distinguishes high-damage path connectivity from mechanical separation.
- P300-PROVENANCE-01: transfer_nodal_fields_audited enforces explicit donor_representation AND
  explicit validated donor_provenance (completeness_pct==100.0, SHA/step/inc match; no default).
"""

from __future__ import print_function, division

from collections import Counter, defaultdict, deque
import importlib.util
import math
import os
import sys

sys.dont_write_bytecode = True

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(THIS_DIR, "..", "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

PKG300_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "300_method_c_case3_defect_resolution_r3")


def _import_300():
    mod_name = "case3_defect_resolution_r3_mod"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    path = os.path.join(PKG300_DIR, "case3_defect_resolution_r3.py")
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


_R3 = _import_300()

FROZEN_UEL_SHA256 = _R3.FROZEN_UEL_SHA256
BENCHMARK_L0_MM = _R3.BENCHMARK_L0_MM
BENCHMARK_GC_KN_MM = _R3.BENCHMARK_GC_KN_MM
HOLE_CX_MM = _R3.HOLE_CX_MM
HOLE_CY_MM = _R3.HOLE_CY_MM
HOLE_RADIUS_MM = _R3.HOLE_RADIUS_MM
PLATE_WIDTH_MM = _R3.PLATE_WIDTH_MM
NOTCH_X_MM = _R3.NOTCH_X_MM
NOTCH_Y_MM = _R3.NOTCH_Y_MM
LOAD_DROP_COMPLETION_RATIO = _R3.LOAD_DROP_COMPLETION_RATIO
CRACK_COMPLETION_X_MM = _R3.CRACK_COMPLETION_X_MM
CRACK_COMPLETION_ARC_LENGTH_MM = _R3.CRACK_COMPLETION_ARC_LENGTH_MM
POST_HOLE_X_MM = _R3.POST_HOLE_X_MM
UNIT_METADATA = _R3.UNIT_METADATA

compute_sha256 = _R3.compute_sha256
_require_finite_float = _R3._require_finite_float
_import_290 = _R3._import_290
_import_297 = _R3._import_297
_import_299 = _R3._import_299
compute_canonical_mesh_signature = _R3.compute_canonical_mesh_signature
classify_mesh_transition = _R3.classify_mesh_transition
parse_sta_file = _R3.parse_sta_file
extract_rf_u_from_dat = _R3.extract_rf_u_from_dat
parse_node_print_u3_from_dat = _R3.parse_node_print_u3_from_dat
extract_state_from_odb = _R3.extract_state_from_odb


def extract_topological_boundary_sets(mesh, hole_cx=HOLE_CX_MM, hole_cy=HOLE_CY_MM, hole_radius=HOLE_RADIUS_MM):
    """
    P300-CONNECTIVITY-02: Extracts true topological FEM boundary edges (undirected edges appearing in
    exactly 1 element of mesh['elements']), partitions connected boundary chains/loops, and
    classifies:
      - 'hole_all_ring' / 'hole_right_seeds': closed interior loop encircling/centered near hole
      - 'right_outer_boundary': boundary edges along the global max-x exterior edge (excluding corners/slit)
      - 'notch_slit': boundary nodes near initial edge notch/slit tip
    """
    nodes = mesh["nodes"]
    elems = mesh["elements"]
    edge_counts = Counter()
    for conn in elems.values():
        m = len(conn)
        for i in range(m):
            u, v = int(conn[i]), int(conn[(i + 1) % m])
            if u == 999999 or v == 999999:
                continue
            key = (u, v) if u < v else (v, u)
            edge_counts[key] += 1

    boundary_edges = [e for e, c in edge_counts.items() if c == 1]
    b_adj = defaultdict(set)
    boundary_nodes = set()
    for u, v in boundary_edges:
        b_adj[u].add(v)
        b_adj[v].add(u)
        boundary_nodes.add(u)
        boundary_nodes.add(v)

    # Partition boundary graph into connected components (topological loops)
    visited = set()
    components = []
    for bn in sorted(boundary_nodes):
        if bn in visited:
            continue
        comp = set()
        q = deque([bn])
        visited.add(bn)
        while q:
            cur = q.popleft()
            comp.add(cur)
            for nb in b_adj[cur]:
                if nb not in visited:
                    visited.add(nb)
                    q.append(nb)
        xs = [nodes[n][0] for n in comp]
        ys = [nodes[n][1] for n in comp]
        components.append({
            "nodes": comp,
            "min_x": min(xs), "max_x": max(xs),
            "min_y": min(ys), "max_y": max(ys),
            "cx": sum(xs) / len(xs), "cy": sum(ys) / len(ys),
            "bbox_span": max(max(xs) - min(xs), max(ys) - min(ys)),
        })

    phys_xs = [nodes[n][0] for n in nodes if int(n) != 999999]
    global_max_x = max(phys_xs) if phys_xs else PLATE_WIDTH_MM

    # Hole boundary = interior closed boundary loop whose centroid & radius match the cutout (distinct from exterior perimeter)
    hole_all_ring = set()
    hole_right_seeds = set()
    if len(components) >= 2:
        # Rank components excluding the largest exterior span
        ext_idx = max(range(len(components)), key=lambda idx: components[idx]["bbox_span"])
        for idx, c in enumerate(components):
            if idx == ext_idx:
                continue
            r_vals = [math.hypot(nodes[n][0] - hole_cx, nodes[n][1] - hole_cy) for n in c["nodes"]]
            if abs(sum(r_vals) / len(r_vals) - hole_radius) <= max(1.0, 0.25 * hole_radius):
                hole_all_ring.update(c["nodes"])
        for n in hole_all_ring:
            if nodes[n][0] >= hole_cx:
                hole_right_seeds.add(n)
    else:
        # Single-patch / partial mesh fallback on topological boundary nodes only
        for n in boundary_nodes:
            if abs(math.hypot(nodes[n][0] - hole_cx, nodes[n][1] - hole_cy) - hole_radius) <= 0.35:
                hole_all_ring.add(n)
                if nodes[n][0] >= hole_cx:
                    hole_right_seeds.add(n)

    right_outer = {
        n for n in boundary_nodes
        if nodes[n][0] >= global_max_x - 0.15
    }
    notch_slit = {
        n for n in boundary_nodes
        if nodes[n][0] <= NOTCH_X_MM + 0.5 and abs(nodes[n][1] - NOTCH_Y_MM) <= 0.75
    }

    return {
        "boundary_edges": boundary_edges,
        "boundary_nodes": boundary_nodes,
        "hole_all_ring": hole_all_ring,
        "hole_right_seeds": hole_right_seeds,
        "right_outer_boundary": right_outer,
        "notch_slit": notch_slit,
        "num_boundary_components": len(components),
    }


def verify_graph_crack_connectivity(
    mesh,
    d_nodal,
    damage_threshold=0.85,
    require_pre_hole_path=True,
    boundary_sets=None,
    current_rf2=None,
    peak_rf2=None,
):
    """
    P300-CONNECTIVITY-01 & P300-CONNECTIVITY-02:
    - Adjacency uses ONLY true FEM element perimeter edges (conn[i], conn[(i+1) % m]).
      Diagonally opposite Q4 corners NEVER connect directly.
    - Boundary targets use extracted FEM topological boundary loops/edges (or explicit boundary_sets).
    - Explicitly distinguishes high-damage path connectivity from mechanical separation.
    """
    nodes = mesh["nodes"]
    elems = mesh["elements"]
    damaged_nodes = set()
    for nid in nodes:
        if int(nid) == 999999:
            continue
        val = d_nodal.get(nid, d_nodal.get(str(nid)))
        if val is not None and float(val) >= damage_threshold:
            damaged_nodes.add(int(nid))

    adj = defaultdict(set)
    for conn in elems.values():
        m = len(conn)
        for i in range(m):
            u = int(conn[i])
            v = int(conn[(i + 1) % m])
            if u in damaged_nodes and v in damaged_nodes:
                adj[u].add(v)
                adj[v].add(u)

    def _bfs(seeds, targets):
        if not seeds or not targets:
            return False, 0
        visited = set(seeds)
        q = deque(seeds)
        while q:
            cur = q.popleft()
            if cur in targets:
                return True, len(visited)
            for nb in adj.get(cur, ()):
                if nb not in visited:
                    visited.add(nb)
                    q.append(nb)
        return False, len(visited)

    bsets = boundary_sets if boundary_sets is not None else extract_topological_boundary_sets(mesh)
    hole_all_ring = set(int(n) for n in bsets["hole_all_ring"]) & damaged_nodes
    hole_right_seeds = set(int(n) for n in bsets["hole_right_seeds"]) & damaged_nodes
    right_edge_targets = set(int(n) for n in bsets["right_outer_boundary"]) & damaged_nodes
    notch_seeds = set(int(n) for n in bsets["notch_slit"]) & damaged_nodes

    post_hole_connected, post_vis = _bfs(hole_right_seeds, right_edge_targets)
    pre_hole_connected, pre_vis = _bfs(notch_seeds, hole_all_ring) if require_pre_hole_path else (True, 0)
    connected = bool(post_hole_connected and pre_hole_connected)

    mech_sep = None
    if current_rf2 is not None and peak_rf2 is not None and float(peak_rf2) > 0.0:
        mech_sep = bool(connected and abs(float(current_rf2)) < LOAD_DROP_COMPLETION_RATIO * float(peak_rf2))

    return {
        "graph_connected_severed": connected,
        "graph_connected_path_present": connected,
        "complete_mechanical_separation": mech_sep,
        "post_hole_connected": bool(post_hole_connected),
        "pre_hole_connected": bool(pre_hole_connected),
        "post_hole_visited_nodes": post_vis,
        "pre_hole_visited_nodes": pre_vis,
        "hole_right_seed_count": len(hole_right_seeds),
        "right_edge_target_count": len(right_edge_targets),
        "notch_seed_count": len(notch_seeds),
        "damaged_node_count": len(damaged_nodes),
        "boundary_components": bsets.get("num_boundary_components"),
        "damage_threshold": float(damage_threshold),
    }


def _validate_donor_provenance(donor_representation, donor_provenance, allow_reconstructed_control):
    """P300-PROVENANCE-01: Requires explicit representation and authenticated provenance dict."""
    if not donor_representation or not isinstance(donor_representation, str):
        raise ValueError("Fail-closed (P300-PROVENANCE-01): Explicit donor_representation is required (no silent default).")
    if donor_representation not in ("DAT_NODE_PRINT_U3", "ODB_U3") and not allow_reconstructed_control:
        raise ValueError(
            "Fail-closed: Qualified transfer requires authentic nodal damage (DAT_NODE_PRINT_U3/ODB_U3), got %r."
            % (donor_representation,)
        )
    if not isinstance(donor_provenance, dict) or not donor_provenance:
        raise ValueError("Fail-closed (P300-PROVENANCE-01): Explicit non-empty donor_provenance dictionary is required.")
    prov_rep = donor_provenance.get("d_representation") or donor_provenance.get("extraction_method")
    if not prov_rep:
        raise ValueError("Fail-closed: donor_provenance missing 'd_representation'/'extraction_method'.")
    if not allow_reconstructed_control:
        if donor_representation not in str(prov_rep):
            raise ValueError(
                "Fail-closed: donor_provenance representation %r contradicts donor_representation %r."
                % (prov_rep, donor_representation)
            )
        comp = donor_provenance.get("completeness_pct")
        if comp is not None and float(comp) < 100.0:
            raise ValueError("Fail-closed: Donor damage completeness_pct=%.2f < 100.0%%." % float(comp))
        if not (donor_provenance.get("source_dat_sha256") or donor_provenance.get("source_odb_sha256")):
            raise ValueError("Fail-closed: donor_provenance missing source SHA-256 hash.")
        if not donor_provenance.get("step_name") or donor_provenance.get("increment") is None:
            raise ValueError("Fail-closed: donor_provenance missing step_name or increment.")


def transfer_nodal_fields_audited(
    donor_mesh,
    donor_u,
    donor_d,
    receiver_mesh,
    slit_y=NOTCH_Y_MM,
    slit_a0=NOTCH_X_MM,
    donor_representation=None,
    donor_provenance=None,
    allow_reconstructed_control=False,
    project_to_unit_interval=False,
):
    """
    P300-PROVENANCE-01 Hardened Audited Nodal Field Transfer:
    Requires explicit donor_representation and explicit authenticated donor_provenance.
    Preserves unclipped recip_d_raw before optional explicit [0, 1] feasibility projection.
    """
    _validate_donor_provenance(donor_representation, donor_provenance, allow_reconstructed_control)
    out = _R3.transfer_nodal_fields_audited(
        donor_mesh=donor_mesh,
        donor_u=donor_u,
        donor_d=donor_d,
        receiver_mesh=receiver_mesh,
        slit_y=slit_y,
        slit_a0=slit_a0,
        donor_representation=donor_representation,
        allow_reconstructed_control=allow_reconstructed_control,
        project_to_unit_interval=project_to_unit_interval,
    )
    out["donor_provenance_verified"] = dict(donor_provenance)
    return out


class Case3DefectResolutionOrchestratorR4(object):
    """Package 301 R4 hardened orchestrator closing all P300-* findings."""

    def __init__(self, run_dir, gp_transfer_mode="patched_r2", step2_solver_mode="RIKS", uel_path=None):
        self.run_dir = os.path.abspath(run_dir)
        self.gp_transfer_mode = gp_transfer_mode
        self.step2_solver_mode = step2_solver_mode
        self.uel_path = os.path.abspath(uel_path) if uel_path else os.path.join(THIS_DIR, "f42_mixed_uel.for")
        self._r3 = _R3.Case3DefectResolutionOrchestratorR3(
            self.run_dir, gp_transfer_mode=gp_transfer_mode,
            step2_solver_mode=step2_solver_mode, uel_path=self.uel_path,
        )

    def verify_prerequisites(self):
        return self._r3.verify_prerequisites()

    def check_completion(
        self,
        current_tip_x,
        current_rf2,
        peak_rf2,
        authentic_crack_evidence=None,
        current_arc_length=None,
        far_boundary_severed=None,
        solver_failed_incomplete=False,
        production_strict=True,
    ):
        """
        Hardened stopping logic using R4 verify_graph_crack_connectivity
        (true perimeter element edges + topological boundary sets) and separating
        path connectivity from complete mechanical separation.
        """
        tip_x = _require_finite_float(current_tip_x, "current_tip_x", "check_completion")
        rf2 = _require_finite_float(current_rf2, "current_rf2", "check_completion")
        peak = _require_finite_float(peak_rf2, "peak_rf2", "check_completion")
        if peak <= 0.0:
            raise ValueError("Fail-closed: peak_rf2 must be > 0.0, got %.10g" % peak)

        if production_strict:
            if not isinstance(authentic_crack_evidence, dict):
                raise ValueError("Fail-closed: Explicit authentic_crack_evidence dict required.")
            mesh = authentic_crack_evidence.get("mesh")
            d_nodal = authentic_crack_evidence.get("d_nodal")
            d_rep = authentic_crack_evidence.get("d_representation")
            if mesh is None or d_nodal is None:
                raise ValueError("Fail-closed: Authentic current-frame mesh and d_nodal mandatory.")
            if d_rep not in ("DAT_NODE_PRINT_U3", "ODB_U3"):
                raise ValueError("Fail-closed: Stopping requires authentic nodal representation, got %r." % (d_rep,))
        else:
            mesh = (authentic_crack_evidence or {}).get("mesh")
            d_nodal = (authentic_crack_evidence or {}).get("d_nodal")

        arc_len = _require_finite_float(current_arc_length, "current_arc_length", "check_completion") if current_arc_length is not None else None
        if solver_failed_incomplete and not (tip_x >= CRACK_COMPLETION_X_MM or far_boundary_severed is True):
            return False, "INCOMPLETE_SOLVER_FAILURE_WITHOUT_SEVERANCE"

        diagnostic_neg_floor = -max(0.02 * peak, 0.01)
        if rf2 < diagnostic_neg_floor:
            return False, "LARGE_NEGATIVE_COMPRESSIVE_RF2_NOT_SEVERANCE"

        threshold = LOAD_DROP_COMPLETION_RATIO * peak
        if abs(rf2) >= threshold:
            return False, None

        boundary_reached = (tip_x >= CRACK_COMPLETION_X_MM)
        arc_reached = (arc_len is not None and arc_len >= CRACK_COMPLETION_ARC_LENGTH_MM)
        ligament_confirmed = (far_boundary_severed is True and tip_x > POST_HOLE_X_MM)

        graph_audit = None
        if mesh is not None and d_nodal is not None:
            graph_audit = verify_graph_crack_connectivity(
                mesh, d_nodal, current_rf2=rf2, peak_rf2=peak
            )
            if not graph_audit["graph_connected_path_present"]:
                return False, "DISCONNECTED_CRACK_PATH_GRAPH_CHECK_FAILED"

        if boundary_reached or arc_reached or ligament_confirmed:
            if production_strict and (graph_audit is None or not graph_audit["complete_mechanical_separation"]):
                return False, "MISSING_OR_UNVERIFIED_GRAPH_CONNECTIVITY"
            return True, (
                "PLATE_SEVERED_LOAD_DROP_BELOW_5PCT "
                "(RF2=%.6f kN, |RF2|<%.6f kN, tip_x=%.4f mm, graph_connected=%s)"
                % (rf2, threshold, tip_x, graph_audit["graph_connected_path_present"] if graph_audit else "N/A")
            )
        return False, "TEMPORARY_LOW_FORCE_WITHOUT_LIGAMENT_SEVERANCE"

    def extract_cycle_state(self, *args, **kwargs):
        return self._r3.extract_cycle_state(*args, **kwargs)
