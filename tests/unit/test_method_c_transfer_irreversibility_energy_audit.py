#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for the Method C transfer, irreversibility, and cross-cycle energy audit."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "validation"))

import audit_method_c_transfer_irreversibility_energy as audit_mod  # noqa: E402


def test_parse_inp_with_ic_handles_set_names_and_18_svars(tmp_path: Path) -> None:
    inp = tmp_path / "sample.inp"
    vals_q = [float(i + 1) * 0.01 for i in range(18)]
    vals_t = [float(i + 1) * 0.02 for i in range(18)]
    content = "\n".join([
        "*NODE",
        "1, 0.0, 0.0",
        "2, 1.0, 0.0",
        "3, 1.0, 1.0",
        "4, 0.0, 1.0",
        "5, 2.0, 0.0",
        "999999, 0.0, 1.0",
        "*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD",
        "1, 1, 2, 3, 4",
        "*ELEMENT, TYPE=U2, ELSET=DISP_QUAD",
        "101, 1, 2, 3, 4",
        "*ELEMENT, TYPE=U3, ELSET=PHASE_TRI",
        "2, 2, 5, 3",
        "*ELEMENT, TYPE=CPE4, ELSET=UMATELEM",
        "201, 1, 2, 3, 4",
        "*INITIAL CONDITIONS, TYPE=SOLUTION",
        "umatelem, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0",
        " 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0",
        " 0.0, 0.0, 0.0, 0.0",
        "       1, " + ", ".join(f"{v:.7e}" for v in vals_q[:7]),
        "   " + ", ".join(f"{v:.7e}" for v in vals_q[7:15]),
        "   " + ", ".join(f"{v:.7e}" for v in vals_q[15:18]),
        "       2, " + ", ".join(f"{v:.7e}" for v in vals_t[:7]),
        "   " + ", ".join(f"{v:.7e}" for v in vals_t[7:15]),
        "   " + ", ".join(f"{v:.7e}" for v in vals_t[15:18]),
    ])
    inp.write_text(content, encoding="utf-8")

    parsed = audit_mod.parse_inp_with_ic(inp)
    assert set(parsed["nodes"].keys()) == {1, 2, 3, 4, 5}
    assert parsed["quads"] == {1: [1, 2, 3, 4]}
    assert parsed["tris"] == {2: [2, 5, 3]}
    assert len(parsed["ic_svars"][1]) == 18
    assert len(parsed["ic_svars"][2]) == 18
    assert parsed["ic_svars"][1][12] == pytest.approx(vals_q[12], rel=1e-6)
    assert parsed["ic_svars"][2][6] == pytest.approx(vals_t[6], rel=1e-6)


def test_eval_donor_d_and_h_at_points_exact_slit_and_quad() -> None:
    donor_mesh = {
        "nodes": {
            1: (0.0, 70.0), 2: (10.0, 70.0), 3: (10.0, 72.0), 4: (0.0, 72.0),
            5: (0.0, 68.0), 6: (10.0, 68.0), 7: (10.0, 70.0), 8: (0.0, 70.0),
        },
        "quads": {1: [1, 2, 3, 4], 2: [5, 6, 7, 8]},
        "tris": {},
    }
    d_nodal = {1: 0.8, 2: 0.8, 3: 0.2, 4: 0.2, 5: 0.0, 6: 0.0, 7: 0.1, 8: 0.1}
    h_gp = {
        "1_1": 10.0, "1_2": 10.0, "1_3": 2.0, "1_4": 2.0,
        "2_1": 0.0, "2_2": 0.0, "2_3": 0.0, "2_4": 0.0,
    }
    pts = [(5.0, 71.0), (5.0, 69.0)]
    d_vals, h_vals, c_dists = audit_mod.eval_donor_d_and_h_at_points(
        donor_mesh, d_nodal, h_gp, pts, slit_y=70.0, slit_a0=10.0, bin_size=0.5
    )
    assert np.all(c_dists <= 1e-10)
    assert d_vals[0] == pytest.approx(0.5, abs=1e-10)
    assert h_vals[0] == pytest.approx(6.0, abs=1e-10)
    assert d_vals[1] == pytest.approx(0.05, abs=1e-10)
    assert h_vals[1] == pytest.approx(0.0, abs=1e-10)


def test_slit_guarded_nearest_map_respects_slit_flanks() -> None:
    d_cx = np.array([0.25, 0.25])
    d_cy = np.array([0.505, 0.495])
    d_val = np.array([0.9, 0.1])
    r_cx = np.array([0.25, 0.25])
    r_cy = np.array([0.501, 0.499])

    mapped, dists = audit_mod.slit_guarded_nearest_map(
        d_cx, d_cy, d_val, r_cx, r_cy, slit_y=0.5, slit_a0=0.5
    )
    assert mapped[0] == pytest.approx(0.9)
    assert mapped[1] == pytest.approx(0.1)
    assert np.all(dists < 0.01)


def test_committed_audit_json_invariants() -> None:
    out_json = REPO_ROOT / "results" / "validation" / "method_c_transfer_irreversibility_energy_audit.json"
    assert out_json.exists()
    data = json.loads(out_json.read_text(encoding="utf-8"))

    assert data["uel_sha256_case3_frozen"] == "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
    assert data["uel_sha256_root"] == "D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114"

    # Early Case 3 5-job lineage
    j15 = data["case3_early_5job_energy_and_ic_audit"]["transitions"]
    assert len(j15) == 5
    for tr in j15:
        assert tr["seeded_element_damage_vs_donor_at_same_coords"]["uncontained_centroids_count"] == 0
        assert tr["seeded_gp_history_vs_donor_at_same_coords"]["mae_active_mpa"] == 0.0
        assert tr["step1_energy_continuity"]["within_cycle_step2_e_frac_monotone"] is True
    assert j15[-1]["transition"] == "JOB4 (1424780) -> JOB5 (1424783)"
    assert j15[-1]["step1_energy_continuity"]["within_5pct_band_e_frac"] is False
    assert j15[-1]["step1_energy_continuity"]["delta_e_frac_pct"] == pytest.approx(-6.7542, abs=1e-3)

    # Case 4 C0->C1 Step-1 Hold global d_max drop
    c4_tr0 = data["cases125_regen_odb_audit"]["case4_repo_case5"]["mc_cross_cycle_step1_hold_and_transfer"][0]
    assert c4_tr0["transition"] == "C0 -> C1"
    assert c4_tr0["global_d_max_step1_gate_pass"] is False
    assert c4_tr0["global_d_max_step1_delta"] < -1e-4

    # Phase 1b C48..C52 GP H strict monotonicity vs nodal d wake drops
    p1b = data["case3_phase1b_c48_to_c52_audit"]["transitions"]
    assert len(p1b) == 4
    for tr in p1b:
        assert tr["cycle_net_gp_h_vs_mapped_donor"]["count_h_drop_gt_1e2_mpa"] == 0
        assert tr["cycle_net_nodal_d_vs_mapped_donor"]["min_delta"] < -0.10

    # 1425070 identical-mesh C21->C22 & C22->C60 reductions
    c1425070 = data["case3_hpc_1425070_odb_audit"]["cycle_transitions"]
    c21_22 = [t for t in c1425070 if t["transition"] == "C21 -> C22"][0]
    c22_60 = [t for t in c1425070 if t["transition"] == "C22 -> C60"][0]
    assert c21_22["same_mesh"] is True and c21_22["min_delta"] == pytest.approx(-0.0749, abs=1e-4)
    assert c22_60["same_mesh"] is True and c22_60["min_delta"] == pytest.approx(-0.1814, abs=1e-4)
