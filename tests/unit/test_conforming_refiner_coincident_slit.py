"""Regression fixtures for coincident zero-thickness slit flank T-junction check."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
V1 = ROOT / "results" / "validation" / "adaptive_increment_controller_v1"
if str(V1) not in sys.path:
    sys.path.insert(0, str(V1))
import conforming_green_refiner as cgr


def _two_sided_slit_mesh(shared_left_endpoint: bool):
    # Plate y in [0.495, 0.505], slit at y=0.5 x in [0, 0.01].
    # Upper side: one coarse quad with slit edge (1,2) x=0..0.01.
    # Lower side: two finer quads with mid node 12 at x=0.005.
    nodes = {
        1: (0.0, 0.5), 2: (0.01, 0.5), 3: (0.01, 0.505), 4: (0.0, 0.505),
        11: (0.0, 0.5), 12: (0.005, 0.5), 13: (0.01, 0.5),
        15: (0.0, 0.495), 16: (0.005, 0.495), 17: (0.01, 0.495),
    }
    left_slit = 1 if shared_left_endpoint else 11
    quads = {
        1: [1, 2, 3, 4],
        2: [15, 16, 12, left_slit],
        3: [16, 17, 13, 12],
    }
    return nodes, quads, {}


def test_coincident_opposite_slit_flank_not_false_tjunction():
    nodes, quads, tris = _two_sided_slit_mesh(shared_left_endpoint=False)
    cert = cgr.verify_mesh_strictly_conforming(
        nodes, quads, tris, plate_bounds=(0.0, 0.01, 0.495, 0.505),
        slit_y=0.5, slit_a0=0.01, slit_thickness=0.0,
    )
    assert cert["conforming_q4_t3"] is True
    assert cert["t_junctions"] == 0


def test_shared_endpoint_hanging_vertex_still_flagged():
    nodes, quads, tris = _two_sided_slit_mesh(shared_left_endpoint=True)
    try:
        cgr.verify_mesh_strictly_conforming(
            nodes, quads, tris, plate_bounds=(0.0, 0.01, 0.495, 0.505),
            slit_y=0.5, slit_a0=0.01, slit_thickness=0.0,
        )
    except ValueError as exc:
        assert "T-junction vertices on degree-1 edges" in str(exc)
    else:
        raise AssertionError("Expected genuine shared-endpoint hanging vertex to be flagged")
