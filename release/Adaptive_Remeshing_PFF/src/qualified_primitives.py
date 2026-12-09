"""Selected unchanged scientific primitives; source hashes are recorded below.

scripts/remeshing/generalized_2d_adaptive_framework_damage_envelope_f1849.py sha256=694e7ababd739e6f5cbca5597cb39ada500116895b8c4a21ca470b64f9247096
scripts/remeshing/generalized_2d_adaptive_framework_driver_selection_f1852.py sha256=42217dab0b8c3b7eff9c8bf46fd75b7e99f06e436d9841846df36c46e618a30a
models/pandey_kumar_mode1/306_method_c_case3_stage_m_full_scale/stage_m3_orchestrator_fixed.py sha256=5b0c02d36486e78d9de74cadbf2eaf939cb02eb917e24477ee4e4fcfb2e34e25
models/pandey_kumar_mode1/307_method_c_case3_stage_n_full_scale/stage_n3_orchestrator_hardened.py sha256=20ece3641865f4d9e1435f466f652b85e78f72b71df9b95bac799135517b4f8d
"""

import collections

import math

from types import SimpleNamespace

D_CORE = .5

def analytical_damage_sizing(d, l0, h_bg, core_factor=2.5, process_factor=1.2,
                                 d_core=0.5, d_proc=0.1, d_noise=0.01):
        """
        Physical phase-field sizing law derived from the 1D exponential damage profile:
        - d >= d_core (0.50): dense refinement to crack core h <= l0 / core_factor
        - d_proc <= d < d_core: process zone transition h in [h_core, h_proc]
        - d_noise <= d < d_proc: transition from h_proc to far-field background h_bg
        - d < d_noise: unrefined background h_bg
        """
        h_core = l0 / float(core_factor)
        h_proc = l0 / float(process_factor)
        if d >= d_core:
            return h_core
        elif d >= d_proc:
            frac = (d - d_proc) / (d_core - d_proc)
            return h_proc - frac * (h_proc - h_core)
        elif d >= d_noise:
            frac = (d - d_noise) / (d_proc - d_noise)
            return h_bg - frac * (h_bg - h_proc)
        else:
            return h_bg

def select_driver(signal,native_gate,d_core=D_CORE):
    m=float(signal['max_damage']);frac=float(signal['fraction_ge_core'])
    # Preserve measured phase-field overshoot; selection only tests the lower core threshold.
    if math.isnan(m) or math.isinf(m) or m<0 or not 0<=frac<=1:
        raise ValueError('Invalid measured damage strength')
    if abs(float(signal['d_core'])-d_core)>1e-12:
        raise ValueError('Damage measurement threshold differs from selection threshold')
    if m>=d_core:return 'CONSTRUCTED_DAMAGE_ENVELOPE'
    if not native_gate.get('accepted',False):
        raise ValueError('BLOCKED: weak damage and native signal absent or anomalous')
    return 'NATIVE_ABAQUS_STRESS_RECOVERY_ERROR'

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

m3 = SimpleNamespace(_iter_perimeter_edges=_iter_perimeter_edges, extract_topological_boundary_loops=extract_topological_boundary_loops)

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
