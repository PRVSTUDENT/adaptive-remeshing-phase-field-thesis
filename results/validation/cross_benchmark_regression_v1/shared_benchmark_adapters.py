"""Shared thin geometry/topology adapters for Cases 1, 2, and 4 (five-hole).

No per-benchmark numerical algorithms or acceptance rules live here.
This module provides:
  - BenchmarkGeometrySpec definitions for Case 1, Case 2, and Case 4;
  - Layer-1 physical mesh loading compatible with both *_PHYS.inp and 3-layer .inp decks;
  - Geometry-aware seed/hole/boundary and Case 4 multi-ligament completion topology
    delegating graph checks to 325/fracture_completion_detector.py;
  - Normalized cross-mesh/authentic-donor loading helpers.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import importlib
import json
import math
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
DIR_290 = REPO_ROOT / "models" / "pandey_kumar_mode1" / "290_method_c_case3"
DIR_325 = REPO_ROOT / "models" / "pandey_kumar_mode1" / "325_c22_restart_investigation"

for _p in (str(REPO_ROOT), str(DIR_290), str(DIR_325)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def import_case3_orchestrator():
    return importlib.import_module("case3_single_job_orchestrator")


def import_completion_detector_module():
    return importlib.import_module("fracture_completion_detector")


@dataclass(frozen=True)
class HoleSpec:
    hole_id: str
    cx: float
    cy: float
    radius: float


@dataclass(frozen=True)
class LigamentSpec:
    ligament_id: str
    left_hole_id: str
    right_hole_id: str
    width_mm: float


@dataclass(frozen=True)
class BenchmarkGeometrySpec:
    case_id: str
    title: str
    domain_width_mm: float
    domain_height_mm: float
    slit_y: Optional[float]
    slit_a0: float
    bin_size: float
    notch_root: Optional[Tuple[float, float]]
    rp_coords: Tuple[float, float]
    pin_coords: Tuple[float, float]
    holes: Tuple[HoleSpec, ...] = ()
    ligaments: Tuple[LigamentSpec, ...] = ()
    default_u2_start_mm: float = 0.0050
    default_u2_target_mm: float = 0.0100
    fixed_cycle_cap: Optional[int] = None
    notes: str = ""


CASE1_SPEC = BenchmarkGeometrySpec(
    case_id="Case 1",
    title="Pandey & Kumar Sec 4.1 edge-notched square plate (1x1 mm)",
    domain_width_mm=1.0,
    domain_height_mm=1.0,
    slit_y=0.5,
    slit_a0=0.5,
    bin_size=0.05,
    notch_root=(0.5, 0.5),
    rp_coords=(0.5, 1.0),
    pin_coords=(0.0, 0.0),
    holes=(),
    ligaments=(),
    default_u2_start_mm=0.0050,
    default_u2_target_mm=0.0100,
    fixed_cycle_cap=None,
    notes="Straight Mode-I crack from x=0.5, y=0.5 toward right edge x=1.0.",
)

CASE2_SPEC = BenchmarkGeometrySpec(
    case_id="Case 2",
    title="Pandey & Kumar Case 2 edge-notched plate with off-axis hole (0.65,0.65)",
    domain_width_mm=1.0,
    domain_height_mm=1.0,
    slit_y=0.5,
    slit_a0=0.5,
    bin_size=0.05,
    notch_root=(0.5, 0.5),
    rp_coords=(0.5, 1.0),
    pin_coords=(0.0, 0.0),
    holes=(HoleSpec("off_axis_hole", 0.65, 0.65, 0.10),),
    ligaments=(),
    default_u2_start_mm=0.0050,
    default_u2_target_mm=0.0100,
    fixed_cycle_cap=None,
    notes="Crack deflects around or intersects off-axis hole before reaching x=1.0.",
)

CASE4_SPEC = BenchmarkGeometrySpec(
    case_id="Case 4",
    title="Pandey & Kumar Sec 4.5 five-hole asymmetric plate (1x1 mm, 4 ligaments)",
    domain_width_mm=1.0,
    domain_height_mm=1.0,
    slit_y=0.5,
    slit_a0=-1.0,  # No edge slit: disables Case 3 upper/lower flank split across y=slit_y.
    bin_size=0.05,
    notch_root=None,
    rp_coords=(0.5, 1.0),
    pin_coords=(0.0, 0.0),
    holes=(
        HoleSpec("h1", 0.00, 0.50, 0.100),
        HoleSpec("h2", 0.35, 0.45, 0.100),
        HoleSpec("h3", 0.60, 0.55, 0.050),
        HoleSpec("h4", 0.75, 0.50, 0.075),
        HoleSpec("h5", 1.00, 0.45, 0.075),
    ),
    ligaments=(
        LigamentSpec("h3-h4", "h3", "h4", 0.033114),
        LigamentSpec("h4-h5", "h4", "h5", 0.104951),
        LigamentSpec("h2-h3", "h2", "h3", 0.119258),
        LigamentSpec("h1-h2", "h1", "h2", 0.153553),
    ),
    default_u2_start_mm=0.0050,
    default_u2_target_mm=0.0100,
    fixed_cycle_cap=None,  # Explicit: causal cycle count only; never cap Case 4 at 5 cycles.
    notes="Five holes forming four asymmetric ligaments; h3-h4 (33.1 um) initiates first.",
)

BENCHMARK_SPECS: Dict[str, BenchmarkGeometrySpec] = {
    "Case 1": CASE1_SPEC,
    "Case 2": CASE2_SPEC,
    "Case 4": CASE4_SPEC,
}


def get_benchmark_spec(case_id: str) -> BenchmarkGeometrySpec:
    if case_id not in BENCHMARK_SPECS:
        raise ValueError("Unsupported benchmark case_id: %r" % (case_id,))
    return BENCHMARK_SPECS[case_id]


def _parse_first_layer_three_layer_inp(inp_path: Path) -> Dict[str, Any]:
    """Extract only Layer-1 physical elements (U1/U3) from a 3-layer Abaqus deck."""
    nodes: Dict[int, Tuple[float, float]] = {}
    quads: Dict[int, List[int]] = {}
    tris: Dict[int, List[int]] = {}
    mode: Optional[str] = None
    elem_type: Optional[str] = None
    used_nodes: Set[int] = set()

    with inp_path.open("r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("**"):
                continue
            upper = line.upper()
            if upper.startswith("*"):
                if upper.startswith("*NODE") and not upper.startswith("*NODE OUTPUT") and not upper.startswith("*NODE PRINT"):
                    mode = "NODE"
                    elem_type = None
                elif upper.startswith("*ELEMENT"):
                    mode = "ELEMENT"
                    elem_type = ""
                    for part in upper.split(","):
                        p = part.strip()
                        if p.startswith("TYPE="):
                            elem_type = p.split("=", 1)[1].strip()
                            break
                else:
                    mode = None
                    elem_type = None
                continue

            parts = [p.strip() for p in line.split(",") if p.strip()]
            if mode == "NODE" and len(parts) >= 3:
                nid = int(parts[0])
                nodes[nid] = (float(parts[1]), float(parts[2]))
            elif mode == "ELEMENT" and elem_type in ("U1", "U3"):
                eid = int(parts[0])
                conn = [int(x) for x in parts[1:]]
                if elem_type == "U1" and len(conn) == 4:
                    quads[eid] = conn
                    used_nodes.update(conn)
                elif elem_type == "U3" and len(conn) == 3:
                    tris[eid] = conn
                    used_nodes.update(conn)

    phys_nodes = {nid: coords for nid, coords in nodes.items() if nid in used_nodes}
    return {"nodes": phys_nodes, "quads": quads, "tris": tris}


def load_physical_mesh(inp_path: Path) -> Dict[str, Any]:
    """Load physical 2D mesh via 290 parser (or Layer-1 extractor for 3-layer decks)."""
    path = Path(inp_path)
    text_head = path.read_text(encoding="utf-8", errors="replace")
    upper = text_head.upper()
    is_three_layer = ("TYPE=U1" in upper and "TYPE=U2" in upper and "TYPE=CPE4" in upper)
    if is_three_layer:
        mesh = _parse_first_layer_three_layer_inp(path)
        source_kind = "three_layer_layer1_u1_u3"
    else:
        o = import_case3_orchestrator()
        mesh = o.parse_physical_inp(str(path), renumber=False)
        used = {nid for conn in list(mesh["quads"].values()) + list(mesh["tris"].values()) for nid in conn}
        mesh = {
            "nodes": {nid: coords for nid, coords in mesh["nodes"].items() if nid in used},
            "quads": mesh["quads"],
            "tris": mesh["tris"],
        }
        source_kind = "290_parse_physical_inp"
    mesh["source_kind"] = source_kind
    return mesh


def all_physical_elements(mesh: Dict[str, Any]) -> Dict[int, Tuple[int, ...]]:
    elements: Dict[int, Tuple[int, ...]] = {}
    for eid, conn in mesh["quads"].items():
        elements[int(eid)] = tuple(int(n) for n in conn)
    for eid, conn in mesh["tris"].items():
        elements[int(eid)] = tuple(int(n) for n in conn)
    return elements


def element_centroids(mesh: Dict[str, Any]) -> Dict[int, Tuple[float, float]]:
    nodes = mesh["nodes"]
    out: Dict[int, Tuple[float, float]] = {}
    for eid, conn in all_physical_elements(mesh).items():
        xs = [nodes[n][0] for n in conn]
        ys = [nodes[n][1] for n in conn]
        out[eid] = (sum(xs) / len(xs), sum(ys) / len(ys))
    return out


def gp_damage_to_nodal(mesh: Dict[str, Any], gp_d: Dict[Tuple[int, int], float]) -> Dict[int, float]:
    """Project element Gauss-point damage onto nodes (clamp-free raw weighted mean)."""
    acc: Dict[int, List[float]] = {int(nid): [] for nid in mesh["nodes"]}
    per_elem: Dict[int, List[float]] = {}
    for (eid, _gp), val in gp_d.items():
        per_elem.setdefault(int(eid), []).append(float(val))
    for eid, conn in all_physical_elements(mesh).items():
        vals = per_elem.get(eid)
        if not vals:
            continue
        elem_mean = sum(vals) / len(vals)
        for nid in conn:
            acc[nid].append(elem_mean)
    return {
        nid: (sum(vals) / len(vals) if vals else 0.0)
        for nid, vals in acc.items()
    }


def nodal_to_element_max(mesh: Dict[str, Any], d_by_nid: Dict[int, float]) -> Dict[int, float]:
    out: Dict[int, float] = {}
    for eid, conn in all_physical_elements(mesh).items():
        out[eid] = max(float(d_by_nid.get(nid, 0.0)) for nid in conn)
    return out


def load_case4_authentic_donor(donor_json_path: Path, donor_inp_path: Path) -> Dict[str, Any]:
    """Load authentic F1720 coarse ODB donor aligned with its Layer-1 physical mesh."""
    payload = json.loads(Path(donor_json_path).read_text(encoding="utf-8"))
    mesh = load_physical_mesh(donor_inp_path)
    gp_d = {(int(k.split("_")[0]), int(k.split("_")[1])): float(v) for k, v in payload["gp_d"].items()}
    gp_h = {(int(k.split("_")[0]), int(k.split("_")[1])): float(v) for k, v in payload["gp_h"].items()}
    u_nodal = {
        int(k): (float(v[0]), float(v[1]))
        for k, v in payload["u_nodal"].items()
        if int(k) in mesh["nodes"]
    }
    d_nodal = gp_damage_to_nodal(mesh, gp_d)
    return {
        "provenance": "AUTHENTIC_ODB_EXTRACTED",
        "source_record": payload["record"],
        "odb_path": payload["odb_path"],
        "mesh": mesh,
        "u_nodal": u_nodal,
        "d_nodal": d_nodal,
        "d_nodal_note": "Element-mean projection of authentic ODB gp_d (raw values, unclipped).",
        "gp_d": gp_d,
        "gp_h": gp_h,
        "miseseri_by_eid": {int(k): float(v) for k, v in payload["gp_miseseri"].items()},
        "terminal_u2_mm": float(payload["terminal_u2_mm"]),
        "terminal_rf2_kN": float(payload["terminal_rf2_kN"]),
        "force_balance_residual_kN": float(payload["force_balance_residual_kN"]),
        "raw_d_min": float(payload["d_min"]),
        "raw_d_max": float(payload["d_max"]),
        "raw_temporal_min_delta_d": float(payload["temporal_prev_to_last_min_delta_d"]),
        "raw_temporal_violations_gt_1e7": int(payload["temporal_violations_gt_1e7"]),
    }


def build_topology_sets(spec: BenchmarkGeometrySpec, mesh: Dict[str, Any], tol: float = 0.025) -> Dict[str, Any]:
    """Construct geometry-aware seed, hole, and far-boundary element sets."""
    nodes = mesh["nodes"]
    elements = all_physical_elements(mesh)
    hole_rings: Dict[str, Set[int]] = {h.hole_id: set() for h in spec.holes}
    seed_elems: Set[int] = set()
    far_boundary_elems: Set[int] = set()

    for eid, conn in elements.items():
        pts = [nodes[n] for n in conn]
        if spec.notch_root is not None:
            nx0, ny0 = spec.notch_root
            if any(x <= nx0 + 1e-6 and abs(y - ny0) <= tol for x, y in pts):
                seed_elems.add(eid)
        if any(x >= spec.domain_width_mm - 1e-3 for x, _y in pts):
            far_boundary_elems.add(eid)
        for h in spec.holes:
            if any(abs(math.hypot(x - h.cx, y - h.cy) - h.radius) <= tol for x, y in pts):
                hole_rings[h.hole_id].add(eid)

    if spec.case_id == "Case 4":
        seed_elems = set(hole_rings.get("h1", set()))
        far_boundary_elems = far_boundary_elems | set(hole_rings.get("h5", set()))

    combined_hole_elems: Set[int] = set()
    for hid, es in hole_rings.items():
        if hid not in ("h1", "h5"):
            combined_hole_elems.update(es)

    return {
        "elements": elements,
        "coords": nodes,
        "seed_elems": seed_elems,
        "hole_elems": combined_hole_elems,
        "hole_rings": hole_rings,
        "far_boundary_elems": far_boundary_elems,
    }


def evaluate_benchmark_completion(
    spec: BenchmarkGeometrySpec,
    mesh: Dict[str, Any],
    elem_damage: Dict[int, float],
    damage_threshold: float = 0.95,
) -> Dict[str, Any]:
    """Evaluate geometry-aware severance and Case 4 multi-ligament coalescence."""
    fcd = import_completion_detector_module()
    topo = build_topology_sets(spec, mesh)
    elements_dict = topo["elements"]
    eid_order = sorted(elements_dict.keys())
    eid_to_idx = {eid: idx for idx, eid in enumerate(eid_order)}
    elem_list = [elements_dict[eid] for eid in eid_order]
    damage_list = [float(elem_damage.get(eid, 0.0)) for eid in eid_order]

    def _remap(s: Set[int]) -> Set[int]:
        return {eid_to_idx[eid] for eid in s if eid in eid_to_idx}

    hole_arg = _remap(topo["hole_elems"]) if topo["hole_elems"] else _remap(topo["far_boundary_elems"])
    global_sep = bool(
        fcd.FractureCompletionDetector.separation_topology(
            elem_list,
            topo["coords"],
            damage_list,
            _remap(topo["seed_elems"]),
            hole_arg,
            _remap(topo["far_boundary_elems"]),
            damage_threshold,
        )
    )
    ligament_status: Dict[str, Any] = {}
    broken_ligaments: List[str] = []
    for lig in spec.ligaments:
        left_set = _remap(topo["hole_rings"].get(lig.left_hole_id, set()))
        right_set = _remap(topo["hole_rings"].get(lig.right_hole_id, set()))
        broken = bool(
            fcd.FractureCompletionDetector.separation_topology(
                elem_list,
                topo["coords"],
                damage_list,
                left_set,
                right_set,
                right_set,
                damage_threshold,
            )
        )
        ligament_status[lig.ligament_id] = {
            "width_mm": lig.width_mm,
            "broken": broken,
        }
        if broken:
            broken_ligaments.append(lig.ligament_id)

    n_lig = len(spec.ligaments)
    all_ligaments_broken = (len(broken_ligaments) == n_lig) if n_lig > 0 else global_sep
    return {
        "case_id": spec.case_id,
        "global_separation": global_sep,
        "ligament_status": ligament_status,
        "broken_ligament_count": len(broken_ligaments),
        "total_ligament_count": n_lig,
        "all_ligaments_broken": all_ligaments_broken,
        "complete_fracture_topology_met": global_sep and all_ligaments_broken,
    }


def build_hierarchical_child_patch_mesh(
    donor_mesh: Dict[str, Any],
    refine_quad_eids: Set[int],
    refine_tri_eids: Optional[Set[int]] = None,
) -> Dict[str, Any]:
    """Construct a donor-space-preserving 1-to-4 Q4/T3 hierarchical refinement mesh.

    Keeps original donor node IDs at donor corners and creates fresh node IDs for
    edge midpoints and quad centroids so transfer_conservative_parent_lb can
    trace all descendants back to immutable donor parents (FIX-13 check).
    """
    refine_tris = refine_tri_eids or set()
    nodes = dict(donor_mesh["nodes"])
    next_nid = max(nodes.keys()) + 1
    edge_mid: Dict[Tuple[int, int], int] = {}

    def _get_mid(a: int, b: int) -> int:
        nonlocal next_nid
        key = (a, b) if a < b else (b, a)
        if key not in edge_mid:
            xa, ya = nodes[a]
            xb, yb = nodes[b]
            nodes[next_nid] = (0.5 * (xa + xb), 0.5 * (ya + yb))
            edge_mid[key] = next_nid
            next_nid += 1
        return edge_mid[key]

    new_quads: Dict[int, List[int]] = {}
    new_tris: Dict[int, List[int]] = {}
    next_eid = max([0] + list(donor_mesh["quads"].keys()) + list(donor_mesh["tris"].keys())) + 1

    for eid, conn in donor_mesh["quads"].items():
        if eid not in refine_quad_eids:
            new_quads[eid] = list(conn)
            continue
        n1, n2, n3, n4 = conn
        m12 = _get_mid(n1, n2)
        m23 = _get_mid(n2, n3)
        m34 = _get_mid(n3, n4)
        m41 = _get_mid(n4, n1)
        xc = 0.25 * sum(nodes[n][0] for n in conn)
        yc = 0.25 * sum(nodes[n][1] for n in conn)
        mc = next_nid
        nodes[mc] = (xc, yc)
        next_nid += 1
        for child in ([n1, m12, mc, m41], [m12, n2, m23, mc], [mc, m23, n3, m34], [m41, mc, m34, n4]):
            new_quads[next_eid] = child
            next_eid += 1

    for eid, conn in donor_mesh["tris"].items():
        if eid not in refine_tris:
            new_tris[eid] = list(conn)
            continue
        n1, n2, n3 = conn
        m12 = _get_mid(n1, n2)
        m23 = _get_mid(n2, n3)
        m31 = _get_mid(n3, n1)
        for child in ([n1, m12, m31], [m12, n2, m23], [m31, m23, n3], [m12, m23, m31]):
            new_tris[next_eid] = child
            next_eid += 1

    return {"nodes": nodes, "quads": new_quads, "tris": new_tris, "source_kind": "hierarchical_q4_t3"}
