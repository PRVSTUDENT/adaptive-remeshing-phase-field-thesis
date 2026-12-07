# -*- coding: utf-8 -*-
"""
Unit & Hardening Tests for Package 299 (Case 3 Defect Resolution R2) — Stage D + Integrity.
Verifies mandatory existence & SHA-256 preservation of all protected sources (never skips
when a file is missing), Package 298 R1 preservation, and fixes for P2-EXTRACT-01..03,
P2-STOP-01..03, P2-MESH-01, and Phase 4A *NODE PRINT U3 extraction.
"""

import json
import os
import sys

import pytest

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG298_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "298_method_c_case3_defect_resolution_r1")
PKG299_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "299_method_c_case3_defect_resolution_r2")
if PKG299_DIR not in sys.path:
    sys.path.insert(0, PKG299_DIR)

from case3_defect_resolution_r2 import (  # noqa: E402
    Case3DefectResolutionOrchestratorR2,
    FROZEN_UEL_SHA256,
    UNIT_METADATA,
    classify_mesh_transition,
    compute_sha256,
    extract_rf_u_from_dat,
    parse_node_print_u3_from_dat,
    parse_sta_file,
    verify_ligament_connectivity,
)


def test_mandatory_protected_files_exist_and_unchanged():
    """Failure if any protected source is missing or modified (no silent skipping)."""
    protected_hashes = {
        "models/pandey_kumar_mode1/290_method_c_case3/f42_mixed_uel.for": FROZEN_UEL_SHA256,
        "models/pandey_kumar_mode1/f42_mixed_uel.for": "D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114",
        "scripts/state_transfer/isoparametric_gp_transfer.py": "6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1",
        "models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py": "9DDE7BB884DF2D822F675BB763A498DF9597F86E37A04366C081D5608FA7AA7D",
        "models/computational_cost_analysis/case3/method_c/case3_single_job_orchestrator.py": "8B995373ACFE7796A369D3C6C35477E11D609ABD4A3B46BC744EF531E5186341",
        "models/pandey_kumar_mode1/297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2/case3_stage_c_orchestrator_patched_r2.py": "A92B4AA85FE6E491774586FBF6C2854B91DDC8C1F67FF20AF5481484B0ED5FA5",
        "models/pandey_kumar_mode1/298_method_c_case3_defect_resolution_r1/case3_defect_resolution_orchestrator.py": "BABB8178097AD378786144F2A62182BEB416872120CDB075AE7D2BCD0C2CF5D4",
        "models/pandey_kumar_mode1/298_method_c_case3_defect_resolution_r1/PACKAGE_MANIFEST.json": "D4D2F65209ECCA7FC456166BB0F926C0ECA184CDEC566E9497C95847C8F3B9F1",
        "models/pandey_kumar_mode1/299_method_c_case3_defect_resolution_r2/f42_mixed_uel.for": FROZEN_UEL_SHA256,
    }
    for rel, expected_sha in protected_hashes.items():
        full = os.path.join(REPO_ROOT, rel)
        assert os.path.isfile(full), "Mandatory protected file is missing: %s" % rel
        assert compute_sha256(full) == expected_sha, "Hash mismatch for %s" % rel

    p171_r12_dir = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "171_c6_package171_r12_c3_0_adaptive_reequilibration")
    assert os.path.isdir(p171_r12_dir), "Package 171 R12 directory missing"
    p171_uel = os.path.join(p171_r12_dir, "f42_mixed_uel.for")
    assert os.path.isfile(p171_uel), "Package 171 R12 UEL missing"
    assert compute_sha256(p171_uel) == FROZEN_UEL_SHA256


def _write_min_state_json(path, **overrides):
    data = {
        "job_name": "TEST_JOB",
        "step_name": "Step-2",
        "step_number": 2,
        "increment": 5,
        "step_time": 0.5,
        "source_odb_sha256": "AAAA1111",
        "source_input_sha256": "BBBB2222",
        "terminal_u2": 0.1234567890,
        "terminal_rf2": 2.5,
        "peak_rf2": 3.0,
        "tip_x": 35.0,
        "tip_y": 60.0,
        "u_nodal": {"1": [0.0, 0.0], "999999": [0.0, 0.1234567890]},
        "d_nodal": {"1": 0.25, "999999": 0.0},
        "d_nodal_raw": {"1": 0.25},
        "h_gp": {"1_1": 1.25},
        "donor_provenance": {"source_odb_sha256": "AAAA1111"},
    }
    data.update(overrides)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)


def test_p2_extract_01_rejects_stale_or_mismatched_cache(tmp_path):
    orch = Case3DefectResolutionOrchestratorR2(str(tmp_path))
    inp = tmp_path / "TEST_JOB.inp"
    odb = tmp_path / "TEST_JOB.odb"
    st = tmp_path / "TEST_JOB_state.json"
    inp.write_text("*HEADING\nDummy\n", encoding="utf-8")
    odb.write_bytes(b"FAKE_ODB_CONTENT")
    inp_sha = compute_sha256(str(inp))
    odb_sha = compute_sha256(str(odb))

    # Mismatched ODB hash must fail closed
    _write_min_state_json(str(st), source_odb_sha256="DEADBEEF", source_input_sha256=inp_sha)
    with pytest.raises(ValueError, match="ODB hash"):
        orch.extract_cycle_state("TEST_JOB")

    # Mismatched input hash must fail closed
    _write_min_state_json(str(st), source_odb_sha256=odb_sha, source_input_sha256="DEADBEEF")
    with pytest.raises(ValueError, match="input hash"):
        orch.extract_cycle_state("TEST_JOB")

    # Mismatched job name must fail closed
    _write_min_state_json(str(st), job_name="OTHER_JOB", source_odb_sha256=odb_sha, source_input_sha256=inp_sha)
    with pytest.raises(ValueError, match="job_name"):
        orch.extract_cycle_state("TEST_JOB")

    # Valid matching cache succeeds
    _write_min_state_json(str(st), source_odb_sha256=odb_sha, source_input_sha256=inp_sha)
    res = orch.extract_cycle_state("TEST_JOB")
    assert abs(res["terminal_u2"] - 0.1234567890) < 1e-12
    assert res["unit_metadata"]["h_units"] == UNIT_METADATA["h_units"]


def test_p2_extract_02_rejects_u2_inconsistency_and_dat_frame_mismatch(tmp_path):
    orch = Case3DefectResolutionOrchestratorR2(str(tmp_path))
    st = tmp_path / "JOB_X_state.json"

    # Disagreement between scalar terminal_u2 and u_nodal[999999][1]
    _write_min_state_json(
        str(st),
        job_name="JOB_X",
        terminal_u2=0.1000,
        u_nodal={"1": [0.0, 0.0], "999999": [0.0, 0.2500]},
    )
    with pytest.raises(ValueError, match="Inconsistent terminal_u2"):
        orch.extract_cycle_state("JOB_X")

    # RIKS displacement reversal: DAT has Step 2 Inc 3 matching same u2=0.1000, but state says Step 2 Inc 2
    dat = tmp_path / "JOB_X.dat"
    sta = tmp_path / "JOB_X.sta"
    sta.write_text(
        " SUMMARY OF JOB INFORMATION:\n"
        "   2     1   1     0     2     2              0.100      0.1000              R\n"
        "   2     2   1     0     2     2              0.200      0.1000              R\n"
        "   2     3   1     0     2     2              0.300      0.1000              R\n",
        encoding="utf-8",
    )
    dat.write_text(
        " S T E P   2  R I K S\n"
        " INCREMENT   1 SUMMARY\n CURRENT LOAD PROPORTIONALITY FACTOR  0.100\n"
        " THE FOLLOWING TABLE IS PRINTED FOR NODES BELONGING TO NODE SET N_RP\n"
        " NODE FOOT- U2 RF2\n 999999 0.0800 3.0\n"
        " INCREMENT   2 SUMMARY\n CURRENT LOAD PROPORTIONALITY FACTOR  0.200\n"
        " THE FOLLOWING TABLE IS PRINTED FOR NODES BELONGING TO NODE SET N_RP\n"
        " NODE FOOT- U2 RF2\n 999999 0.1200 2.5\n"
        " INCREMENT   3 SUMMARY\n CURRENT LOAD PROPORTIONALITY FACTOR  0.300\n"
        " THE FOLLOWING TABLE IS PRINTED FOR NODES BELONGING TO NODE SET N_RP\n"
        " NODE FOOT- U2 RF2\n 999999 0.1000 1.2\n",
        encoding="utf-8",
    )
    _write_min_state_json(
        str(st),
        job_name="JOB_X",
        step_number=2,
        increment=2,
        step_time=0.200,
        terminal_u2=0.1000,
        terminal_rf2=None,
        u_nodal={"1": [0.0, 0.0], "999999": [0.0, 0.1000]},
    )
    with pytest.raises(ValueError, match="Frame increment mismatch"):
        orch.extract_cycle_state("JOB_X")


def test_p2_extract_03_sta_and_dat_edge_cases(tmp_path):
    # Case A: Step 2 has zero converged increments (1U, 1A) -> rejected for DAT Step 2 / detected in STA
    sta = tmp_path / "ABORTED.sta"
    dat = tmp_path / "ABORTED.dat"
    sta.write_text(
        " SUMMARY OF JOB INFORMATION:\n"
        "   1     1   1     0     2     2  1.00       1.00       1.000\n"
        "   2     1  1U     0     5     5  0.00       0.00       0.002\n"
        "   2     1  2A     0     5     5  0.00       0.00       0.001\n"
        " THE ANALYSIS HAS NOT BEEN COMPLETED\n",
        encoding="utf-8",
    )
    st_parsed = parse_sta_file(str(sta))
    assert st_parsed["steps_with_zero_converged"] == [2]
    assert st_parsed["aborted_or_failed_steps"] == [2]
    assert st_parsed["incomplete_analysis"] is True

    # DAT has duplicate conflicting records for Step 1 Inc 1 -> fail closed
    dat.write_text(
        " S T E P   1  S T A T I C\n"
        " INCREMENT   1 SUMMARY\n"
        " TIME INCREMENT COMPLETED  1.000E+00, FRACTION OF STEP COMPLETED  1.000E+00\n"
        " THE FOLLOWING TABLE IS PRINTED FOR NODES BELONGING TO NODE SET N_RP\n"
        " NODE FOOT- U2 RF2\n 999999 0.050 4.000\n"
        " INCREMENT   1 SUMMARY\n"
        " TIME INCREMENT COMPLETED  1.000E+00, FRACTION OF STEP COMPLETED  1.000E+00\n"
        " THE FOLLOWING TABLE IS PRINTED FOR NODES BELONGING TO NODE SET N_RP\n"
        " NODE FOOT- U2 RF2\n 999999 0.050 3.500\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Conflicting duplicate DAT record"):
        extract_rf_u_from_dat(str(dat), sta_path=str(sta))

    # Zero converged increments overall -> fail closed
    sta_zero = tmp_path / "ZERO.sta"
    sta_zero.write_text(
        " SUMMARY OF JOB INFORMATION:\n"
        "   1     1  1U     0     5     5  0.00       0.00       0.001\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="zero converged increments"):
        extract_rf_u_from_dat(str(dat), sta_path=str(sta_zero))


def test_p2_stop_01_02_03_signed_rf_connectivity_and_stale_tip(tmp_path):
    orch = Case3DefectResolutionOrchestratorR2(str(tmp_path))

    # P2-STOP-01: Large negative compressive RF2 must NOT trigger severance
    stop, reason = orch.check_completion(current_tip_x=65.0, current_rf2=-1.5, peak_rf2=4.0, current_arc_length=65.0, far_boundary_severed=True)
    assert stop is False
    assert reason == "LARGE_NEGATIVE_COMPRESSIVE_RF2_NOT_SEVERANCE"

    # Small near-zero negative numerical residual (-1e-4 kN) at severed plate triggers completion
    stop, reason = orch.check_completion(current_tip_x=65.0, current_rf2=-1e-4, peak_rf2=4.0, current_arc_length=65.0, far_boundary_severed=True)
    assert stop is True
    assert "PLATE_SEVERED_LOAD_DROP_BELOW_5PCT" in reason

    # P2-STOP-03: Missing/unauthentic crack evidence fails closed
    with pytest.raises(ValueError, match="Authentic current-frame"):
        orch.check_completion(current_tip_x=65.0, current_rf2=0.0, peak_rf2=4.0, has_authentic_crack_evidence=False)

    # P2-STOP-02: Disconnected ligament gap across x in [46.5, 65.0] rejects stopping even if tip_x=64.8
    synth_mesh = {
        "nodes": {
            1: (47.0, 52.0), 2: (50.0, 52.0), 3: (54.0, 52.0),  # bin 54 intact!
            4: (58.0, 52.0), 5: (64.8, 52.0),
        }
    }
    disconn_d = {1: 0.99, 2: 0.99, 3: 0.10, 4: 0.99, 5: 0.99}
    assert verify_ligament_connectivity(synth_mesh, disconn_d)["connected_severed"] is False
    stop, reason = orch.check_completion(
        current_tip_x=64.8, current_rf2=0.01, peak_rf2=4.0, far_boundary_severed=True,
        mesh=synth_mesh, d_nodal=disconn_d,
    )
    assert stop is False
    assert reason == "DISCONNECTED_CRACK_PATH_INTACT_LIGAMENT"

    # Connected ligament path with all x in [46.5, 65.0] fractured -> stops cleanly
    dense_nodes = {i + 1: (46.6 + 0.9 * i, 52.0) for i in range(21)}
    conn_mesh = {"nodes": dense_nodes}
    conn_d = {nid: 0.98 for nid in dense_nodes}
    assert verify_ligament_connectivity(conn_mesh, conn_d)["connected_severed"] is True
    stop, _ = orch.check_completion(
        current_tip_x=65.0, current_rf2=0.0016, peak_rf2=4.0, far_boundary_severed=True,
        mesh=conn_mesh, d_nodal=conn_d,
    )
    assert stop is True


def test_p2_mesh_01_canonical_mesh_vs_file_sha(tmp_path):
    m1 = tmp_path / "mesh1.inp"
    m2 = tmp_path / "mesh2_renumbered.inp"
    m3 = tmp_path / "mesh3_refined.inp"

    m1.write_text(
        "*NODE\n1, 0.0, 0.0\n2, 1.0, 0.0\n3, 1.0, 1.0\n4, 0.0, 1.0\n"
        "*ELEMENT, TYPE=CPE4\n1, 1, 2, 3, 4\n",
        encoding="utf-8",
    )
    # Same geometry/topology, shifted node/element IDs and extra comments
    m2.write_text(
        "** Comment change only + node/elem renumbering\n"
        "*NODE\n10, 1.0, 0.0\n20, 0.0, 0.0\n30, 0.0, 1.0\n40, 1.0, 1.0\n"
        "*ELEMENT, TYPE=CPE4\n55, 20, 10, 40, 30\n",
        encoding="utf-8",
    )
    # Genuinely different discretization (split into 2 tris)
    m3.write_text(
        "*NODE\n1, 0.0, 0.0\n2, 1.0, 0.0\n3, 1.0, 1.0\n4, 0.0, 1.0\n"
        "*ELEMENT, TYPE=CPE3\n1, 1, 2, 3\n2, 1, 3, 4\n",
        encoding="utf-8",
    )

    c12 = classify_mesh_transition(str(m1), str(m2))
    assert c12["file_sha_equal"] is False
    assert c12["canonical_signature_equal"] is True
    assert c12["transition_class"] == "IDENTICAL_CANONICAL_MESH"
    assert c12["remesh_performed"] is False

    c13 = classify_mesh_transition(str(m1), str(m3))
    assert c13["canonical_signature_equal"] is False
    assert c13["transition_class"] == "GENUINE_REMESH"
    assert c13["remesh_performed"] is True


def test_phase4a_dat_node_print_u3_all_zero_and_raw_unclamped(tmp_path):
    dat = tmp_path / "probe.dat"
    dat.write_text(
        " S T E P   1  S T A T I C\n"
        " INCREMENT   1 SUMMARY\n"
        " TIME INCREMENT COMPLETED  1.00, FRACTION OF STEP COMPLETED  1.00\n"
        "   THE FOLLOWING TABLE IS PRINTED FOR ALL NODES\n"
        "       NODE FOOT-  U3\n            NOTE\n"
        "         1      0.0000000E+00\n"
        "         2      0.0000000E+00\n"
        " S T E P   2  S T A T I C\n"
        " INCREMENT   1 SUMMARY\n"
        " TIME INCREMENT COMPLETED  1.00, FRACTION OF STEP COMPLETED  1.00\n"
        "   THE FOLLOWING TABLE IS PRINTED FOR ALL NODES\n"
        "       NODE FOOT-  U3\n            NOTE\n"
        "         1     -2.5000000E-06\n"
        "         2      1.0042000E+00\n",
        encoding="utf-8",
    )
    # Step 1 Inc 1 is all zero -> must still be selected as available=True (NO max > 0 bug!)
    r1 = parse_node_print_u3_from_dat(str(dat), expected_nodes=[1, 2], target_step=1, target_increment=1)
    assert r1["available"] is True
    assert r1["max_raw"] == 0.0

    # Step 2 Inc 1 preserves unclamped raw negative & overshoot values
    r2 = parse_node_print_u3_from_dat(str(dat), expected_nodes=[1, 2], target_step=2, target_increment=1)
    assert r2["available"] is True
    assert r2["u3_raw"][1] == pytest.approx(-2.5e-6)
    assert r2["u3_raw"][2] == pytest.approx(1.0042)

    # Missing expected node fails completeness check
    r_miss = parse_node_print_u3_from_dat(str(dat), expected_nodes=[1, 2, 3], target_step=2, target_increment=1)
    assert r_miss["available"] is False
    assert r_miss["reason"] == "INCOMPLETE_NODAL_U3_SET"

    # Abaqus explicit zero-table banner ("ALL VALUES IN THIS TABLE ARE ZERO")
    dat_zero_banner = tmp_path / "probe_zero_banner.dat"
    dat_zero_banner.write_text(
        " S T E P   1  S T A T I C\n"
        " INCREMENT   1 SUMMARY\n"
        " TIME INCREMENT COMPLETED  1.00, FRACTION OF STEP COMPLETED  1.00\n"
        "   THE FOLLOWING TABLE IS PRINTED FOR ALL NODES\n"
        "       NODE FOOT-  U3\n            NOTE\n"
        "  ALL VALUES IN THIS TABLE ARE ZERO\n",
        encoding="utf-8",
    )
    rz = parse_node_print_u3_from_dat(str(dat_zero_banner), expected_nodes=[1, 2, 3], target_step=1, target_increment=1)
    assert rz["available"] is True
    assert rz["u3_raw"] == {1: 0.0, 2: 0.0, 3: 0.0}
    assert rz["max_raw"] == 0.0
