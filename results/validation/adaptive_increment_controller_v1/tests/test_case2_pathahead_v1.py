import math
import sys
from pathlib import Path

V1 = Path(__file__).resolve().parents[1]
if str(V1) not in sys.path:
    sys.path.insert(0, str(V1))

import path_ahead_gate as pag


def _grid(n: int, x0: float = 0.0, x1: float = 1.0, y0: float = 0.0, y1: float = 1.0):
    nodes = {}
    nid = 0
    for j in range(n + 1):
        for i in range(n + 1):
            nid += 1
            nodes[nid] = (x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * j / n)
    quads = {}
    eid = 0
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i + 1
            eid += 1
            quads[eid] = [a, a + 1, a + n + 2, a + n + 1]
    return {"nodes": nodes, "quads": quads, "tris": {}}


def _nearest(nodes, x, y):
    return min(nodes, key=lambda n: math.hypot(nodes[n][0] - x, nodes[n][1] - y))


def test_coarse_mesh_triggers_gate():
    m = _grid(10)
    tip = _nearest(m["nodes"], 0.5, 0.5)
    d = {n: 0.0 for n in m["nodes"]}
    d[tip] = 0.7
    g = pag.evaluate_path_ahead_gate(m["nodes"], m["quads"], m["tris"], d, l0_mm=0.0075)
    assert g["trigger"] is True
    assert g["boundary_trigger"] is True
    assert g["refined_zone_elem_count"] == 0


def test_fine_mesh_no_trigger():
    m = _grid(500)
    tip = _nearest(m["nodes"], 0.5, 0.5)
    d = {n: 0.0 for n in m["nodes"]}
    d[tip] = 0.7
    g = pag.evaluate_path_ahead_gate(m["nodes"], m["quads"], m["tris"], d, l0_mm=0.0075)
    assert g["trigger"] is False
    assert g["boundary_trigger"] is False
    assert g["lookahead_h_trigger"] is False


def test_bc_collar_exclusion_disables_gate():
    m = _grid(10)
    tip = _nearest(m["nodes"], 0.5, 0.5)
    d = {n: 0.0 for n in m["nodes"]}
    d[tip] = 0.7
    g = pag.evaluate_path_ahead_gate(
        m["nodes"], m["quads"], m["tris"], d, l0_mm=0.0075,
        bc_nodes=set(m["nodes"]), exclude_bc_rings=1,
    )
    assert g["trigger"] is False
    assert g["coarse_elem_count"] == 0
    assert g["bc_collar_elems_excluded"] > 0


def test_marking_zz_and_damage_categories():
    m = _grid(10)
    zz = {e: 1.0 / (1 + e) for e in m["quads"]}
    mk = pag.select_refinement_marking(
        m["nodes"], m["quads"], m["tris"], {e: 0.0 for e in m["quads"]},
        tip_xy=(0.5, 0.5), l0_mm=0.0075, zz_err=zz, apply_zz=True, zz_top_frac=0.05,
    )
    assert len(mk["one_level_eids"]) >= 20
    mk2 = pag.select_refinement_marking(
        m["nodes"], m["quads"], m["tris"], {e: 0.35 for e in m["quads"]},
        tip_xy=(0.5, 0.5), l0_mm=0.0075, apply_zz=False,
    )
    assert len(mk2["damage_mark_eids"]) == len(m["quads"])


def test_annulus_activates_near_hole():
    m = _grid(500)
    tip = _nearest(m["nodes"], 0.55, 0.65)
    d = {n: 0.0 for n in m["nodes"]}
    d[tip] = 0.7
    g = pag.evaluate_path_ahead_gate(m["nodes"], m["quads"], m["tris"], d, l0_mm=0.0075)
    assert g["annulus_active"] is True
    assert g["annulus_trigger"] is False
