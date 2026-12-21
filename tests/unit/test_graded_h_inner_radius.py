"""Regression: optional graded_h_inner_l0 extends h<=l0/2 refined extent; default 4.0 unchanged."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
V1 = ROOT / "results" / "validation" / "adaptive_increment_controller_v1"
ENG = ROOT / "results" / "validation" / "pathahead_lanes" / "_engine"
for p in (str(V1), str(ENG)):
    if p not in sys.path:
        sys.path.insert(0, p)
import pa_gate as pag


def _one_quad_at_radius(radius_l0=4.5, h_l0=0.8, l0=0.0075):
    tipx, tipy = 0.5, 0.5
    cx = tipx + radius_l0 * l0
    cy = tipy
    h = h_l0 * l0
    nodes = {
        1: (cx - 0.5 * h, cy - 0.5 * h),
        2: (cx + 0.5 * h, cy - 0.5 * h),
        3: (cx + 0.5 * h, cy + 0.5 * h),
        4: (cx - 0.5 * h, cy + 0.5 * h),
    }
    quads = {1: [1, 2, 3, 4]}
    return nodes, quads


def _marked(inner):
    nodes, quads = _one_quad_at_radius()
    mk = pag.select_refinement_marking(
        nodes, quads, {}, {1: 0.0}, tip_xy=(0.5, 0.5), l0_mm=0.0075,
        graded_h=True, graded_h_inner_l0=inner, apply_zz=False,
    )
    return set(mk["target_required_eids"])


def test_default_inner_radius_leaves_4p5_ring_unmarked():
    assert 1 not in _marked(4.0)


def test_enlarged_inner_radius_refines_4p5_ring():
    assert 1 in _marked(5.0)
