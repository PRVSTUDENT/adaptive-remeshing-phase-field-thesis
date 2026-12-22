from pathlib import Path
import sys
import pytest

V1 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V1))
import build_broad_refined_donors_20261221 as bb
import transfer_gap_tg06_posm_candidate as cand

DECK = Path(__file__).resolve().parents[4] / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_broad_refined_donor_v21/PK_C2_BROAD_RFD_D0.inp"


def test_slit_tip_lower_side_override_resolves_host():
    nodes, quads, tris, _ = bb.parse_donor_deck(DECK)
    allm = {**quads, **tris}
    bu, bbu, bl, bbl = cand._build_flank_spatial_index(nodes, allm, 0.5, 0.01)
    eid, conn, xi, eta, cdist, fallback = cand._locate_host_donor_element(
        3195, 1, 0.5, 0.5, [3265], nodes, bu, bbu, bl, bbl, set(),
        0.5, 0.5, 0.01, 1e-5, 0.25, side_override="L",
    )
    assert eid in allm and len(conn) in (3, 4)
    assert cdist <= 1e-5
