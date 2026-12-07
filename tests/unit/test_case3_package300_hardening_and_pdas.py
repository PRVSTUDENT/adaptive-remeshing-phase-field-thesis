# -*- coding: utf-8 -*-
"""
Unit & Stage E/G1 Hardening Tests for Package 300 R3:
- Mandatory existence & SHA-256 preservation of protected artifacts incl. Packages 296..299.
- Stage E fixes: P299-DAT-U3-01..04, P299-CONNECTIVITY-01, P299-STOP-02..03, P299-TRANSFER-01,
  P299-UNITS-01, P299-MESH-01, P299-CACHE-01.
- Stage G1 PDAS + K_d/f_d assembly & KKT verification against independent scipy QP solver across
  unconstrained, lower-active, upper-active, mixed lower+upper active, and infeasible bounds.
"""

import json
import math
import os
import sys

import numpy as np
import pytest
from scipy.optimize import lsq_linear

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG300_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "300_method_c_case3_defect_resolution_r3")
if PKG300_DIR not in sys.path:
    sys.path.insert(0, PKG300_DIR)

from case3_defect_resolution_r3 import (  # noqa: E402
    Case3DefectResolutionOrchestratorR3,
    FROZEN_UEL_SHA256,
    classify_mesh_transition,
    compute_canonical_mesh_signature,
    compute_sha256,
    parse_node_print_u3_from_dat,
    screen_only_x_bin_diagnostic,
    transfer_nodal_fields_audited,
    verify_graph_crack_connectivity,
)
from pdas_phase_field import (  # noqa: E402
    InfeasibleBoundsError,
    assemble_phase_system,
    project_donor_bounds_explicitly,
    solve_box_pdas,
)


def test_mandatory_protected_files_including_298_299_unchanged():
    protected = {
        "models/pandey_kumar_mode1/290_method_c_case3/f42_mixed_uel.for": FROZEN_UEL_SHA256,
        "models/pandey_kumar_mode1/f42_mixed_uel.for": "D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114",
        "scripts/state_transfer/isoparametric_gp_transfer.py": "6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1",
        "models/pandey_kumar_mode1/296_method_c_case3_stage_c_c48_c49_tri_gp_fix_r1/case3_stage_c_orchestrator_patched.py": "B958587D0FAF17198A8F57427DAB04B751209BE75E00E226B310895416EFA801",
        "models/pandey_kumar_mode1/297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2/case3_stage_c_orchestrator_patched_r2.py": "A92B4AA85FE6E491774586FBF6C2854B91DDC8C1F67FF20AF5481484B0ED5FA5",
        "models/pandey_kumar_mode1/298_method_c_case3_defect_resolution_r1/case3_defect_resolution_orchestrator.py": "BABB8178097AD378786144F2A62182BEB416872120CDB075AE7D2BCD0C2CF5D4",
        "models/pandey_kumar_mode1/299_method_c_case3_defect_resolution_r2/case3_defect_resolution_r2.py": "9F24872E32DB75D512586A3C2BF0C09C70D5A656F3C2E8E0D61A1D5F7908E040",
        "models/pandey_kumar_mode1/299_method_c_case3_defect_resolution_r2/PACKAGE_MANIFEST.json": "01A812E47DDD61CF8E0889113FA0346CD4ED643F0D3816E8F5067DBB89CFEBF6",
        "models/pandey_kumar_mode1/300_method_c_case3_defect_resolution_r3/f42_mixed_uel.for": FROZEN_UEL_SHA256,
    }
    for rel, sha in protected.items():
        full = os.path.join(REPO_ROOT, rel)
        assert os.path.isfile(full), "Missing protected file: %s" % rel
        assert compute_sha256(full) == sha, "Modified protected file: %s" % rel


def test_p299_dat_u3_01_to_04_hardened_parser_and_cache(tmp_path):
    sta = tmp_path / "run.sta"
    sta.write_text(
        " SUMMARY OF JOB INFORMATION:\n"
        "   1     1   1     0     2     2  1.00       1.00       1.000\n",
        encoding="utf-8",
    )
    # 1. Exact zero banner returns all_values_zero_table=True and DAT SHA-256 provenance
    dat_z = tmp_path / "z.dat"
    dat_z.write_text(
        " S T E P   1\n INCREMENT   1 SUMMARY\n TIME INCREMENT COMPLETED 1.0, FRACTION OF STEP COMPLETED 1.0\n"
        " THE FOLLOWING TABLE IS PRINTED FOR ALL NODES\n NODE FOOT- U3\n ALL VALUES IN THIS TABLE ARE ZERO\n",
        encoding="utf-8",
    )
    rz = parse_node_print_u3_from_dat(str(dat_z), expected_nodes=[1, 2], target_step=1, target_increment=1, sta_path=str(sta))
    assert rz["available"] is True
    assert rz["all_values_zero_table"] is True
    assert rz["source_dat_sha256"] == compute_sha256(str(dat_z))
    assert rz["source_sta_sha256"] == compute_sha256(str(sta))

    # 2. Unexpected extra node rejected (exact equality)
    dat_extra = tmp_path / "extra.dat"
    dat_extra.write_text(
        " S T E P   1\n INCREMENT   1 SUMMARY\n TIME INCREMENT COMPLETED 1.0, FRACTION OF STEP COMPLETED 1.0\n"
        " THE FOLLOWING TABLE IS PRINTED FOR ALL NODES\n NODE FOOT- U3\n"
        "   1 0.1\n   2 0.2\n   3 0.3\n",
        encoding="utf-8",
    )
    r_ex = parse_node_print_u3_from_dat(str(dat_extra), expected_nodes=[1, 2], target_step=1, target_increment=1, sta_path=str(sta))
    assert r_ex["available"] is False
    assert r_ex["unexpected_nodes_count"] == 1

    # 3. Conflicting duplicate row for same (step, inc, node) raises ValueError
    dat_dup = tmp_path / "dup.dat"
    dat_dup.write_text(
        " S T E P   1\n INCREMENT   1 SUMMARY\n TIME INCREMENT COMPLETED 1.0, FRACTION OF STEP COMPLETED 1.0\n"
        " THE FOLLOWING TABLE IS PRINTED FOR ALL NODES\n NODE FOOT- U3\n"
        "   1 0.1\n   2 0.2\n"
        " THE FOLLOWING TABLE IS PRINTED FOR ALL NODES\n NODE FOOT- U3\n"
        "   1 0.1\n   2 0.5\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Conflicting duplicate U3 row"):
        parse_node_print_u3_from_dat(str(dat_dup), expected_nodes=[1, 2], target_step=1, target_increment=1, sta_path=str(sta))

    # 4. Production cache rejects missing DAT SHA when d_representation == DAT_NODE_PRINT_U3
    orch = Case3DefectResolutionOrchestratorR3(str(tmp_path))
    inp = tmp_path / "CJOB.inp"
    odb = tmp_path / "CJOB.odb"
    st = tmp_path / "CJOB_state.json"
    inp.write_text("*HEADING\nX\n", encoding="utf-8")
    odb.write_bytes(b"ODB")
    st.write_text(json.dumps({
        "job_name": "CJOB",
        "source_odb_sha256": compute_sha256(str(odb)),
        "source_input_sha256": compute_sha256(str(inp)),
        "step_name": "Step-1",
        "increment": 1,
        "d_representation": "DAT_NODE_PRINT_U3",
        "terminal_u2": 0.1,
        "terminal_rf2": 1.0,
        "peak_rf2": 1.0,
        "tip_x": 20.0,
        "tip_y": 70.0,
        "u_nodal": {"1": [0.0, 0.0], "999999": [0.0, 0.1]},
        "d_nodal": {"1": 0.0, "999999": 0.0},
        "h_gp": {"1_1": 0.0},
    }), encoding="utf-8")
    with pytest.raises(ValueError, match="Cache DAT SHA mismatch/missing"):
        orch.extract_cycle_state("CJOB")


def test_p299_connectivity_01_disconnected_island_counterexample(tmp_path):
    """
    Alternating high-damage islands at unrelated y coordinates MUST pass the old 1D x-bin check
    and MUST FAIL true graph BFS connectivity; connected path MUST PASS both.
    """
    # Build two disjoint horizontal chains on y=45 (even x bins) and y=65 (odd x bins) + intact gap in middle
    nodes = {}
    elems = {}
    nid = 1
    eid = 1
    # Top pre-hole strip connecting notch (10,70) to hole left boundary (33.5, 56) -> actually straight to (33.5, 56) via y=60
    pre_pts = [(10.0, 70.0), (20.0, 65.0), (33.6, 56.0)]
    for x, y in pre_pts:
        nodes[nid] = (x, y)
        nid += 1
    elems[eid] = (1, 2, 3)
    eid += 1

    # Alternating y islands across post-hole region [46.5, 65.0] every 1 mm with NO shared damaged element edges
    island_d = {1: 0.99, 2: 0.99, 3: 0.99}
    x_vals = [46.5 + 1.0 * k for k in range(20)]  # 46.5 .. 65.5 -> cap last at 65.0
    x_vals[-1] = 65.0
    prev_gap = None
    for idx, x in enumerate(x_vals):
        y_hi = 55.0 if (idx % 2 == 0) else 45.0
        n_a = nid; nodes[n_a] = (x, y_hi); island_d[n_a] = 0.95; nid += 1
        n_b = nid; nodes[n_b] = (x, y_hi + 0.5); island_d[n_b] = 0.95; nid += 1
        n_gap = nid; nodes[n_gap] = (x, 50.0); island_d[n_gap] = 0.05; nid += 1
        # Each damaged island shares elements ONLY with undamaged node n_gap (d=0.05), never with another x-island!
        elems[eid] = (n_a, n_b, n_gap); eid += 1
        if prev_gap is not None:
            elems[eid] = (prev_gap, n_gap, n_b); eid += 1  # only gap nodes bridge across x, wait: keep n_b only at same idx!
            elems[eid - 1] = (prev_gap, n_gap, n_gap)
        prev_gap = n_gap

    mesh_island = {"nodes": nodes, "elements": elems}
    bin_res = screen_only_x_bin_diagnostic(mesh_island, island_d)
    assert bin_res["connected_severed"] is True, "Counterexample should pass weak 1D x-bin screen"

    graph_res = verify_graph_crack_connectivity(mesh_island, island_d)
    assert graph_res["graph_connected_severed"] is False, "True graph connectivity MUST reject disconnected alternating y islands!"

    orch = Case3DefectResolutionOrchestratorR3(str(tmp_path))
    # Production strict check rejects missing authentic_crack_evidence and rejects disconnected island counterexample
    with pytest.raises(ValueError, match="Explicit authentic_crack_evidence"):
        orch.check_completion(current_tip_x=65.0, current_rf2=0.01, peak_rf2=4.0, production_strict=True)
    stop, reason = orch.check_completion(
        current_tip_x=65.0,
        current_rf2=0.01,
        peak_rf2=4.0,
        authentic_crack_evidence={"mesh": mesh_island, "d_nodal": island_d, "d_representation": "DAT_NODE_PRINT_U3"},
        far_boundary_severed=True,
        production_strict=True,
    )
    assert stop is False and reason == "DISCONNECTED_CRACK_PATH_GRAPH_CHECK_FAILED"

    # Now connect the post-hole nodes at y=52 continuously from actual hole edge (45.12, 52.0) across to 65.0
    conn_nodes = dict(nodes)
    conn_d = dict(island_d)
    conn_elems = dict(elems)
    x_conn = [40.0 + math.sqrt(6.5 ** 2 - 4.0 ** 2)] + x_vals
    line_nids = []
    for k, x in enumerate(x_conn):
        nn = nid + k
        conn_nodes[nn] = (x, 52.0)
        conn_d[nn] = 0.96
        line_nids.append(nn)
    for k in range(len(line_nids) - 1):
        conn_elems[eid + k] = (line_nids[k], line_nids[k + 1], line_nids[k])
    mesh_conn = {"nodes": conn_nodes, "elements": conn_elems}
    stop_ok, msg_ok = orch.check_completion(
        current_tip_x=65.0,
        current_rf2=0.01,
        peak_rf2=4.0,
        authentic_crack_evidence={"mesh": mesh_conn, "d_nodal": conn_d, "d_representation": "DAT_NODE_PRINT_U3"},
        far_boundary_severed=True,
        production_strict=True,
    )
    assert stop_ok is True and "graph_connected=True" in msg_ok


def test_p299_mesh_01_slit_topology_and_transfer_01_raw_unclamped():
    # Two meshes identical geometrically except one has duplicate coincident slit node vs single zipped node
    nodes_zipped = {1: (0.0, 70.0), 2: (10.0, 70.0), 3: (0.0, 75.0), 4: (0.0, 65.0)}
    elems_zipped = {1: (1, 2, 3), 2: (1, 4, 2)}
    mesh_zipped = {"nodes": nodes_zipped, "elements": elems_zipped, "quads": {}, "tris": elems_zipped}

    nodes_split = {1: (0.0, 70.0), 10: (0.0, 70.0), 2: (10.0, 70.0), 3: (0.0, 75.0), 4: (0.0, 65.0)}
    elems_split = {1: (1, 2, 3), 2: (10, 4, 2)}
    mesh_split = {"nodes": nodes_split, "elements": elems_split, "quads": {}, "tris": elems_split}

    s_z = compute_canonical_mesh_signature(mesh_zipped)
    s_s = compute_canonical_mesh_signature(mesh_split)
    assert s_z["canonical_sha256"] != s_s["canonical_sha256"]
    assert s_z["slit_pair_count"] == 0 and s_s["slit_pair_count"] == 1

    # Audited nodal transfer rejects reconstructed SDV1 in strict mode, and preserves raw >1/<0 unclipped
    with pytest.raises(ValueError, match="requires authentic nodal damage"):
        transfer_nodal_fields_audited(
            mesh_split, {n: [0.0, 0.0] for n in nodes_split}, {n: 0.5 for n in nodes_split},
            mesh_split, donor_representation="SDV1_ELEMENT_AVERAGE_RECONSTRUCTED",
        )
    res_raw = transfer_nodal_fields_audited(
        mesh_split,
        {n: [0.0, 0.0] for n in nodes_split},
        {1: -0.002, 10: 1.008, 2: 0.9, 3: 0.1, 4: 0.1},
        mesh_split,
        donor_representation="DAT_NODE_PRINT_U3",
        project_to_unit_interval=False,
    )
    assert res_raw["raw_min"] == pytest.approx(-0.002)
    assert res_raw["raw_max"] == pytest.approx(1.008)
    assert res_raw["overshoot_count"] == 1 and res_raw["undershoot_count"] == 1


def _mixed_patch_mesh():
    nodes = {
        1: (0.0, 0.0), 2: (2.0, 0.0), 3: (4.0, 0.0),
        4: (0.0, 1.0), 5: (2.0, 1.0), 6: (4.0, 1.0),
        7: (0.0, 2.0), 8: (2.0, 2.0), 9: (4.0, 2.0),
    }
    quads = {1: (1, 2, 5, 4), 2: (4, 5, 8, 7)}
    tris = {3: (2, 3, 6), 4: (2, 6, 5), 5: (5, 6, 9), 6: (5, 9, 8)}
    return {"nodes": nodes, "quads": quads, "tris": tris, "elements": {**quads, **tris}}


def _qp_reference(K_d, f_d, lb, ub):
    Kd_dense = K_d.toarray()
    L = np.linalg.cholesky(Kd_dense)
    rhs = np.linalg.solve(L, f_d)
    res = lsq_linear(L.T, rhs, bounds=(lb, ub), tol=1e-14)
    assert res.success, res.message
    return res.x


def test_stage_g1_pdas_all_5_regimes_and_kkt_parity_with_scipy_qp():
    mesh = _mixed_patch_mesh()
    # Nonuniform H generating values spanning [0, >1] unconstrained
    h_gp = {}
    for eid in (1, 2):
        for g in range(1, 5):
            h_gp[(eid, g)] = 0.001 if eid == 1 else 0.025
    for eid in (3, 4, 5, 6):
        h_gp[(eid, 1)] = 0.002 if eid in (3, 4) else 0.080

    nids, _, K_d, f_d = assemble_phase_system(mesh, h_gp, l0=0.5, Gc=0.0027)
    n = len(nids)
    # 1. Verify symmetry positive definiteness
    Kd_dense = K_d.toarray()
    assert np.allclose(Kd_dense, Kd_dense.T, atol=1e-14)
    assert np.all(np.linalg.eigvalsh(Kd_dense) > 0.0)

    # 2. Unconstrained feasible regime (lb=0.0, ub=10.0)
    r_unc = solve_box_pdas(K_d, f_d, d_lower=np.zeros(n), d_upper=10.0, node_ids=nids)
    assert r_unc["converged"] is True
    assert r_unc["active_lower_count"] == 0 and r_unc["active_upper_count"] == 0
    assert r_unc["free_res_inf"] < 1e-13

    # 3. Lower-active regime (lb = 0.65 on left nodes forces A_L > 0, ub = 10.0)
    lb_low = np.full(n, 0.65)
    r_low = solve_box_pdas(K_d, f_d, d_lower=lb_low, d_upper=10.0, node_ids=nids)
    ref_low = _qp_reference(K_d, f_d, lb_low, np.full(n, 10.0))
    assert r_low["converged"] is True and r_low["active_lower_count"] > 0 and r_low["active_upper_count"] == 0
    assert np.max(np.abs(r_low["d"] - ref_low)) < 1e-8
    assert r_low["primal_violation_inf"] < 1e-12 and r_low["stationarity_inf"] < 1e-11
    assert r_low["dual_lower_violation_inf"] < 1e-12 and r_low["comp_lower_inf"] < 1e-12

    # 4. Upper-active regime (lb=0.0, ub=1.0 while high H on nodes 6,8,9 wants d > 1)
    r_upp = solve_box_pdas(K_d, f_d, d_lower=np.zeros(n), d_upper=1.0, node_ids=nids)
    ref_upp = _qp_reference(K_d, f_d, np.zeros(n), np.ones(n))
    assert r_upp["converged"] is True and r_upp["active_lower_count"] == 0 and r_upp["active_upper_count"] > 0
    assert np.max(np.abs(r_upp["d"] - ref_upp)) < 1e-8

    # 5. Mixed lower + upper active simultaneously
    lb_mix = np.array([0.85, 0.85, 0.85, 0.60, 0.60, 0.10, 0.20, 0.20, 0.20])
    r_mix = solve_box_pdas(K_d, f_d, d_lower=lb_mix, d_upper=1.0, node_ids=nids)
    ref_mix = _qp_reference(K_d, f_d, lb_mix, np.ones(n))
    assert r_mix["converged"] is True
    assert r_mix["active_lower_count"] > 0 and r_mix["active_upper_count"] > 0 and r_mix["free_count"] > 0
    assert np.max(np.abs(r_mix["d"] - ref_mix)) < 1e-8
    assert r_mix["primal_violation_inf"] < 1e-12
    assert r_mix["dual_lower_violation_inf"] < 1e-12
    assert r_mix["dual_upper_violation_inf"] < 1e-12
    assert r_mix["comp_lower_inf"] < 1e-12
    assert r_mix["comp_upper_inf"] < 1e-12
    assert r_mix["stationarity_inf"] < 1e-12

    # 6. Infeasible bounds (raw donor overshoot 1.0097944 > 1.0) FAIL CLOSED before PDAS
    lb_bad = np.copy(lb_mix)
    lb_bad[8] = 1.0097944
    with pytest.raises(InfeasibleBoundsError, match="Infeasible phase-field box bounds"):
        solve_box_pdas(K_d, f_d, d_lower=lb_bad, d_upper=1.0, node_ids=nids)
    proj = project_donor_bounds_explicitly(lb_bad, d_upper=1.0)
    assert proj["overshoot_count"] == 1 and proj["raw_max"] == pytest.approx(1.0097944)
    assert proj["max_projection_shift"] == pytest.approx(0.0097944)
