#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit and regression tests for the Method C transfer, irreversibility, and cross-cycle energy audit."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "validation"))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import audit_method_c_transfer_irreversibility_energy as audit_mod  # noqa: E402
from scripts.state_transfer.isoparametric_gp_transfer import (  # noqa: E402
    transfer_isoparametric_gp_history,
)


def test_parse_inp_with_ic_handles_set_names_uel_props_and_18_svars(tmp_path: Path) -> None:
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
        "*UEL PROPERTY, ELSET=PHASE_QUAD",
        "0.2850, 0.002700, 210.0, 0.30, 1.0e-07, 2.0",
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
    assert parsed["uel_props"]["gc"] == pytest.approx(0.0027, rel=1e-12)
    assert parsed["uel_props"]["l0"] == pytest.approx(0.285, rel=1e-12)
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
    d_vals, h_vals, c_dists, meta = audit_mod.eval_donor_d_and_h_at_points_with_audit(
        donor_mesh, d_nodal, h_gp, pts, slit_y=70.0, slit_a0=10.0, bin_size=0.5
    )
    assert np.all(c_dists <= 1e-10)
    assert meta["contained_count"] == 2
    assert meta["uncontained_count"] == 0
    assert meta["unmatched_count"] == 0
    assert meta["coverage_pct"] == pytest.approx(100.0)
    assert d_vals[0] == pytest.approx(0.5, abs=1e-10)
    assert h_vals[0] == pytest.approx(6.0, abs=1e-10)
    assert d_vals[1] == pytest.approx(0.05, abs=1e-10)
    assert h_vals[1] == pytest.approx(0.0, abs=1e-10)


def test_eval_donor_completeness_fails_closed_on_missing_fields() -> None:
    donor_mesh = {
        "nodes": {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0)},
        "quads": {1: [1, 2, 3, 4]},
        "tris": {},
    }
    # Missing nodal d for node 4
    with pytest.raises(KeyError, match="Incomplete or invalid donor fields"):
        audit_mod.eval_donor_d_and_h_at_points_with_audit(
            donor_mesh,
            {1: 0.1, 2: 0.2, 3: 0.3},
            {"1_1": 1.0, "1_2": 1.0, "1_3": 1.0, "1_4": 1.0},
            [(0.5, 0.5)],
            strict_completeness=True,
        )
    # Missing GP H for (1, 4)
    with pytest.raises(KeyError, match="Incomplete or invalid donor fields"):
        audit_mod.eval_donor_d_and_h_at_points_with_audit(
            donor_mesh,
            {1: 0.1, 2: 0.2, 3: 0.3, 4: 0.4},
            {"1_1": 1.0, "1_2": 1.0, "1_3": 1.0},
            [(0.5, 0.5)],
            strict_completeness=True,
        )
    # Non-strict mode exposes missing counts explicitly instead of hiding them
    _, _, _, meta = audit_mod.eval_donor_d_and_h_at_points_with_audit(
        donor_mesh,
        {1: 0.1, 2: 0.2, 3: 0.3},
        {"1_1": 1.0, "1_2": 1.0, "1_3": 1.0},
        [(0.5, 0.5)],
        strict_completeness=False,
    )
    assert meta["completeness"]["complete"] is False
    assert meta["completeness"]["missing_nodal_d_count"] == 1
    assert meta["completeness"]["missing_quad_gp_h_count"] == 1
    assert meta["missing_donor_d_lookups"] == 1
    assert meta["missing_donor_h_lookups"] == 1


def test_eval_donor_unmatched_fails_closed_and_tracks_fallback() -> None:
    empty_mesh = {"nodes": {}, "quads": {}, "tris": {}}
    with pytest.raises(ValueError, match="Unmatched query point"):
        audit_mod.eval_donor_d_and_h_at_points_with_audit(
            empty_mesh, {}, {}, [(0.5, 0.5)], fail_on_unmatched=True
        )

    # Query point outside donor quad triggers fallback, reports uncontained_count=1 and coverage=0%
    donor_mesh = {
        "nodes": {1: (0.0, 70.0), 2: (1.0, 70.0), 3: (1.0, 71.0), 4: (0.0, 71.0)},
        "quads": {1: [1, 2, 3, 4]},
        "tris": {},
    }
    d_nodal = {1: 0.2, 2: 0.8, 3: 0.8, 4: 0.2}
    h_gp = {"1_1": 1.0, "1_2": 3.0, "1_3": 3.0, "1_4": 1.0}
    d_val, h_val, cd, meta = audit_mod.eval_donor_d_and_h_at_points_with_audit(
        donor_mesh, d_nodal, h_gp, [(1.05, 70.5)], slit_y=70.0, slit_a0=0.5, bin_size=0.35
    )
    assert meta["fallback_total_count"] == 1
    assert meta["uncontained_count"] == 1
    assert meta["contained_count"] == 0
    assert meta["coverage_pct"] == pytest.approx(0.0)
    assert cd[0] > 1e-5
    assert d_val[0] == pytest.approx(0.8, abs=1e-10)
    assert h_val[0] == pytest.approx(3.0, abs=1e-10)


def test_eval_vs_production_operators_synthetic_boundary_slit_tri_and_fallback() -> None:
    # Build synthetic donor mesh with two quads across slit (y=70) plus one donor triangle on upper flank
    donor_mesh = {
        "nodes": {
            1: (0.0, 70.0), 2: (1.0, 70.0), 3: (1.0, 71.0), 4: (0.0, 71.0),   # upper quad 1
            5: (1.0, 70.0), 6: (2.0, 70.0), 7: (2.0, 71.0),                   # upper tri 2: [5,6,7] -> actually [2,6,3] or [5,6,7]
            8: (0.0, 69.0), 9: (1.0, 69.0), 10: (1.0, 70.0), 11: (0.0, 70.0), # lower quad 3
        },
        "quads": {1: [1, 2, 3, 4], 3: [8, 9, 10, 11]},
        "tris": {2: [2, 6, 3]},
    }
    d_nodal = {1: 0.9, 2: 0.8, 3: 0.4, 4: 0.5, 5: 0.0, 6: 0.2, 7: 0.0, 8: 0.0, 9: 0.0, 10: 0.1, 11: 0.1}
    h_gp = {
        "1_1": 10.0, "1_2": 12.0, "1_3": 4.0, "1_4": 6.0,
        "2_1": 9.0,
        "3_1": 0.0, "3_2": 0.0, "3_3": 0.5, "3_4": 0.5,
    }
    h_norm = {tuple(map(int, k.split("_"))): v for k, v in h_gp.items()}

    # Receiver mesh: quad in upper quad (slit boundary), quad in donor tri (exposed c3_orch H1/3),
    # tri in upper quad (exposed c3_orch unweighted mean), quad in lower quad (slit isolation),
    # and quad slightly outside x=2.02 (exposed c3_orch GP bbox filter -> 0.0)
    recv_mesh = {
        "nodes": {
            101: (0.1, 70.0001), 102: (0.9, 70.0001), 103: (0.9, 70.9), 104: (0.1, 70.9),
            105: (1.1, 70.1), 106: (1.4, 70.1), 107: (1.2, 70.4), 108: (1.05, 70.4),
            109: (0.1, 69.1), 110: (0.9, 69.1), 111: (0.9, 69.9999), 112: (0.1, 69.9999),
            113: (0.1, 70.1), 114: (0.8, 70.1), 115: (0.2, 70.8),
        },
        "quads": {
            11: [101, 102, 103, 104],  # inside donor quad 1 (upper slit flank)
            12: [105, 106, 107, 108],  # inside donor tri 2
            13: [109, 110, 111, 112],  # inside donor quad 3 (lower slit flank)
        },
        "tris": {
            14: [113, 114, 115],       # receiver tri inside donor quad 1
        },
    }

    dummy_u = {k: (0.0, 0.0) for k in d_nodal}
    _, prod_d = audit_mod.c3_orch.transfer_nodal_fields(
        donor_mesh, dummy_u, d_nodal, recv_mesh, slit_y=70.0, slit_a0=0.5, bin_size=2.5
    )
    iso_h = transfer_isoparametric_gp_history(
        donor_mesh, h_norm, recv_mesh, limiter_mode="convex_clamp", slit_y=70.0, slit_a0=0.5, bin_size=2.5
    )["transferred_history_dict"]
    orch_h = audit_mod.c3_orch.transfer_gp_history(
        donor_mesh, h_gp, recv_mesh, slit_y=70.0, slit_a0=0.5, bin_size=2.5
    )

    nids = sorted(recv_mesh["nodes"].keys())
    eval_d, _, _ = audit_mod.eval_donor_d_and_h_at_points(
        donor_mesh, d_nodal, h_gp, [recv_mesh["nodes"][n] for n in nids], slit_y=70.0, slit_a0=0.5, bin_size=0.35
    )
    for i, nid in enumerate(nids):
        assert eval_d[i] == pytest.approx(prod_d[nid], abs=1e-12)

    # Compare GP H on quad-in-quad (11, 13), quad-in-tri (12), and tri-in-quad (14)
    gp_pts = []
    iso_vals = []
    orch_vals = []
    for eid in sorted(recv_mesh["quads"]):
        coords = [recv_mesh["nodes"][n] for n in recv_mesh["quads"][eid]]
        for gi, (xi, eta) in enumerate(audit_mod.c3_orch.QUAD_GP_LOCAL, start=1):
            N = audit_mod.c3_orch.quad_nodal_shape_functions(xi, eta)
            gp_pts.append((sum(N[k] * coords[k][0] for k in range(4)), sum(N[k] * coords[k][1] for k in range(4))))
            iso_vals.append(iso_h[(eid, gi)])
            orch_vals.append(orch_h[(eid, gi)])
    for eid in sorted(recv_mesh["tris"]):
        coords = [recv_mesh["nodes"][n] for n in recv_mesh["tris"][eid]]
        gp_pts.append(audit_mod.elem_centroid(coords))
        iso_vals.append(iso_h[(eid, 1)])
        orch_vals.append(orch_h[(eid, 1)])

    _, eval_h, _ = audit_mod.eval_donor_d_and_h_at_points(
        donor_mesh, d_nodal, h_gp, gp_pts, slit_y=70.0, slit_a0=0.5, bin_size=0.35
    )
    # Matches isoparametric_gp_transfer.py across all 13 GPs!
    assert np.max(np.abs(eval_h - np.asarray(iso_vals))) < 1e-12
    # Documented c3_orch.transfer_gp_history discrepancies:
    # GPs 4..7 (elem 12 inside donor tri 2): eval=9.0 vs orch=3.0 (range(1,4) missing GPs 2,3 -> H1/3)
    assert eval_h[4] == pytest.approx(9.0)
    assert orch_vals[4] == pytest.approx(3.0)
    # GP 12 (receiver tri 14 inside donor quad 1): orch uses unweighted 4-GP mean (8.0) vs bilinear eval
    assert orch_vals[12] == pytest.approx(8.0)
    assert abs(eval_h[12] - 8.0) > 0.1


def test_compute_excursion_stats_active_numerator_excludes_inactive_points() -> None:
    prev_arr = np.array([0.80, 0.50, 0.008, 0.005], dtype=np.float64)
    next_arr = np.array([0.80, 0.50, 0.004, 0.001], dtype=np.float64)
    st = audit_mod.compute_excursion_stats(prev_arr, next_arr, active_thresh=0.01)

    assert st["n_points"] == 4
    assert st["n_active_ge_0p01"] == 2
    assert st["count_lt_neg1e3"] == 0
    assert st["pct_active_lt_neg1e3"] == pytest.approx(0.0)
    assert st["count_lt_neg1e4"] == 0
    assert st["pct_active_lt_neg1e4"] == pytest.approx(0.0)
    assert st["all_count_lt_neg1e3"] == 2
    assert st["inactive_count_lt_neg1e3"] == 2
    assert st["pct_all_lt_neg1e3"] == pytest.approx(50.0)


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


def test_committed_v1_preserved_and_v2_audit_invariants() -> None:
    v1_json = REPO_ROOT / "results" / "validation" / "method_c_transfer_irreversibility_energy_audit.json"
    v2_json = REPO_ROOT / "results" / "validation" / "method_c_transfer_irreversibility_energy_audit_v2.json"
    assert v1_json.exists()
    assert v2_json.exists()

    data = json.loads(v2_json.read_text(encoding="utf-8"))
    assert data["uel_sha256_case3_frozen"] == "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
    assert data["uel_sha256_root"] == "D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114"

    # Early Case 3 5-job lineage: unrounded H stats, coverage, Gc provenance, CSV endpoint checks
    j15 = data["case3_early_5job_energy_and_ic_audit"]["transitions"]
    assert len(j15) == 5
    for tr in j15:
        assert tr["seeded_element_damage_vs_donor_at_same_coords"]["uncontained_centroids_count"] == 0
        gp = tr["seeded_gp_history_vs_donor_at_same_coords"]
        assert gp["uncontained_gps_count"] == 0
        assert gp["unmatched_gps_count"] == 0
        assert gp["gp_coverage_pct"] == pytest.approx(100.0)
        assert gp["max_abs_delta_h_mpa"] < 1e-6
        assert gp["mae_active_mpa"] < 1e-9
        assert tr["csv_and_dat_endpoint_checks"]["recv_step1_energy_csv_row_count"] == 1
        assert tr["csv_and_dat_endpoint_checks"]["recv_step1_energy_csv_first_eq_last"] is True
        assert tr["csv_and_dat_endpoint_checks"]["recv_step1_energy_csv_step_time"] == pytest.approx(1.0)
        assert tr["step1_energy_continuity"]["within_cycle_step2_e_frac_monotone"] is True

    # JOB4 -> JOB5 Gc change and Gamma increase (+10.42%)
    j45 = j15[-1]
    assert j45["transition"] == "JOB4 (1424780) -> JOB5 (1424783)"
    assert j45["donor_gc_kn_per_mm"] == pytest.approx(0.0027)
    assert j45["recv_gc_kn_per_mm"] == pytest.approx(0.00228)
    assert j45["gc_changed_between_donor_and_recv"] is True
    assert j45["step1_energy_continuity"]["delta_e_frac_pct"] == pytest.approx(-6.7542, abs=1e-3)
    assert j45["step1_energy_continuity"]["delta_gamma_pct"] == pytest.approx(10.4226, abs=1e-2)
    assert j45["step1_energy_continuity"]["descriptive_within_5pct_e_frac"] is False

    # Case 4 C0->C1 Step-1 Hold global d_max drop
    c4_tr0 = data["cases125_regen_odb_audit"]["case4_repo_case5"]["mc_cross_cycle_step1_hold_and_transfer"][0]
    assert c4_tr0["transition"] == "C0 -> C1"
    assert c4_tr0["global_d_max_step1_gate_pass"] is False
    assert c4_tr0["global_d_max_step1_delta"] < -1e-4

    # Phase 1b C48..C52 GP H measured lower bound (no strict monotonicity claim) & active-mask nodal drops
    p1b = data["case3_phase1b_c48_to_c52_audit"]["transitions"]
    assert len(p1b) == 4
    for tr in p1b:
        gh = tr["cycle_net_gp_h_vs_mapped_donor"]
        assert gh["strict_monotonicity_claimed"] is False
        assert gh["min_delta_h_mpa"] < 0.0
        assert gh["min_delta_h_mpa"] >= -1e-5
        assert gh["count_h_drop_gt_1e2_mpa"] == 0
        nd = tr["cycle_net_nodal_d_vs_mapped_donor"]
        assert nd["min_delta"] < -0.10
        assert nd["inactive_count_lt_neg1e3"] > 0

    # Operator equivalence section present
    op = data["operator_equivalence_audit"]
    assert op["job3_to_job4_representative_sample"]["nodal_d_vs_c3_orch_transfer_nodal_fields"]["max_abs_diff"] < 1e-11
    assert op["job3_to_job4_representative_sample"]["gp_h_vs_isoparametric_gp_transfer"]["max_abs_diff_mpa"] < 1e-9
    assert op["job3_to_job4_representative_sample"]["gp_h_vs_c3_orch_transfer_gp_history"]["count_gt_1e12"] > 0

    # 1425070 identical-mesh C21->C22 & C22->C60 reductions
    c1425070 = data["case3_hpc_1425070_odb_audit"]["cycle_transitions"]
    c21_22 = [t for t in c1425070 if t["transition"] == "C21 -> C22"][0]
    c22_60 = [t for t in c1425070 if t["transition"] == "C22 -> C60"][0]
    assert c21_22["same_mesh"] is True and c21_22["min_delta"] == pytest.approx(-0.0749, abs=1e-4)
    assert c22_60["same_mesh"] is True and c22_60["min_delta"] == pytest.approx(-0.1814, abs=1e-4)
