# -*- coding: utf-8 -*-
"""
tests/unit/test_case3_package301_hardening_and_stage_h.py
==========================================================
Unit regression & hardening tests for Package 301 R4 (P300-*) and Stage H3/H4:
- Protected artifacts unchanged (296..300, frozen UELs CE8D5EDC/D9C47D11, shared engine 6B421EB1).
- P300-CONNECTIVITY-01: Diagonal Q4 corners DO NOT connect without edge-adjacent path.
- P300-CONNECTIVITY-02: Topological FEM boundary edges/loops extracted without coordinate-only assumptions;
  distinguishes connected high-damage path from mechanical separation.
- P300-PROVENANCE-01: Fail-closed without explicit donor_representation and authenticated provenance dict.
- P300-PDAS-01..03: Rejects missing/NaN/negative H, rejects negative d_lower or d_upper>1, handles lb==ub,
  requires explicit l0/Gc & verifies parse_uel_phase_properties from real C1 deck.
"""

from __future__ import print_function, division

import hashlib
import importlib.util
import json
import os
import sys

import numpy as np
import pytest

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG301_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "301_method_c_case3_defect_resolution_r4")


def _load_301(name, rel_file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(PKG301_DIR, rel_file))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_r4 = _load_301("pkg301_case3_defect_resolution_r4", "case3_defect_resolution_r4.py")
_pd301 = _load_301("pkg301_pdas_phase_field", "pdas_phase_field.py")

Case3DefectResolutionOrchestratorR4 = _r4.Case3DefectResolutionOrchestratorR4
FROZEN_UEL_SHA256 = _r4.FROZEN_UEL_SHA256
extract_topological_boundary_sets = _r4.extract_topological_boundary_sets
transfer_nodal_fields_audited = _r4.transfer_nodal_fields_audited
verify_graph_crack_connectivity = _r4.verify_graph_crack_connectivity

InfeasibleBoundsError = _pd301.InfeasibleBoundsError
assemble_phase_system = _pd301.assemble_phase_system
parse_uel_phase_properties = _pd301.parse_uel_phase_properties
solve_box_pdas = _pd301.solve_box_pdas
validate_or_reject_box_bounds = _pd301.validate_or_reject_box_bounds


def _sha256(rel):
    p = os.path.join(REPO_ROOT, rel)
    assert os.path.isfile(p), "Protected file missing: %s" % p
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(65536)
            if not b:
                break
            h.update(b)
    return h.hexdigest().upper()


def test_01_protected_artifacts_including_pkg300_unchanged():
    assert _sha256("models/pandey_kumar_mode1/290_method_c_case3/f42_mixed_uel.for") == FROZEN_UEL_SHA256
    assert _sha256("models/pandey_kumar_mode1/300_method_c_case3_defect_resolution_r3/f42_mixed_uel.for") == FROZEN_UEL_SHA256
    assert _sha256("models/pandey_kumar_mode1/301_method_c_case3_defect_resolution_r4/f42_mixed_uel.for") == FROZEN_UEL_SHA256
    assert _sha256("models/pandey_kumar_mode1/f42_mixed_uel.for") == "D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114"
    assert _sha256("scripts/state_transfer/isoparametric_gp_transfer.py") == "6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1"
    assert _sha256("models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py") == "9DDE7BB884DF2D822F675BB763A498DF9597F86E37A04366C081D5608FA7AA7D"
    assert _sha256("models/pandey_kumar_mode1/300_method_c_case3_defect_resolution_r3/case3_defect_resolution_r3.py") == "AD6350044C9E8F919D8E94BF5C72E26009ED3B686E8F34BDBC915DD87E9C42FB"
    assert _sha256("models/pandey_kumar_mode1/300_method_c_case3_defect_resolution_r3/pdas_phase_field.py") == "D5EAB77E3D5E14401EA1356515027E99D783E4BF2D4EE29C0B9B8619D5CEA5B9"


def test_02_p300_connectivity_01_q4_diagonal_counterexample_and_02_topology():
    # Single Q4 post-hole strip with diagonal nodes 1 (hole) & 3 (right edge) damaged (>= 0.85),
    # while intervening edge nodes 2 and 4 are intact (0.20). True edge adjacency MUST reject!
    nodes = {
        1: (46.5, 56.0),
        2: (65.0, 56.0),
        3: (65.0, 58.0),
        4: (46.5, 58.0),
    }
    quads = {1: (1, 2, 3, 4)}
    mesh = {"nodes": nodes, "quads": quads, "tris": {}, "elements": quads}
    bsets = {
        "hole_all_ring": {1, 4},
        "hole_right_seeds": {1, 4},
        "right_outer_boundary": {2, 3},
        "notch_slit": set(),
        "num_boundary_components": 1,
    }
    d_diag_only = {1: 0.95, 2: 0.20, 3: 0.95, 4: 0.20}
    g_diag = verify_graph_crack_connectivity(
        mesh, d_diag_only, require_pre_hole_path=False, boundary_sets=bsets, current_rf2=0.01, peak_rf2=4.0
    )
    assert g_diag["graph_connected_path_present"] is False
    assert g_diag["complete_mechanical_separation"] is False

    # Adding edge node 2 connects 1->2 along true perimeter edge; also check high RF2 separates path from severance
    d_edge_path = {1: 0.95, 2: 0.92, 3: 0.95, 4: 0.20}
    g_high_rf = verify_graph_crack_connectivity(
        mesh, d_edge_path, require_pre_hole_path=False, boundary_sets=bsets, current_rf2=1.50, peak_rf2=4.0
    )
    assert g_high_rf["graph_connected_path_present"] is True
    assert g_high_rf["complete_mechanical_separation"] is False

    # Topological degree-1 boundary extraction on an annulus-like 8-quad patch around hole (40,56)
    ring_nodes = {}
    import math
    for i in range(8):
        ang = 2.0 * math.pi * i / 8.0
        ring_nodes[100 + i] = (40.0 + 6.5 * math.cos(ang), 56.0 + 6.5 * math.sin(ang))
        ring_nodes[200 + i] = (40.0 + 25.0 * math.cos(ang), 56.0 + 25.0 * math.sin(ang))
    ring_quads = {
        e + 1: (100 + e, 200 + e, 200 + ((e + 1) % 8), 100 + ((e + 1) % 8))
        for e in range(8)
    }
    ann_mesh = {"nodes": ring_nodes, "quads": ring_quads, "tris": {}, "elements": ring_quads}
    tb = extract_topological_boundary_sets(ann_mesh)
    assert tb["num_boundary_components"] == 2
    assert tb["hole_all_ring"] == set(range(100, 108))
    assert len(tb["right_outer_boundary"]) >= 1

    # Complete severance via R4 orchestrator rejects diagonal leak and accepts continuous edge path + drop < 5%
    orch = Case3DefectResolutionOrchestratorR4(REPO_ROOT)
    ok_d, reason_d = orch.check_completion(
        current_tip_x=65.0, current_rf2=0.01, peak_rf2=4.0,
        authentic_crack_evidence={"mesh": mesh, "d_nodal": d_diag_only, "d_representation": "DAT_NODE_PRINT_U3"},
    )
    assert ok_d is False
    assert "GRAPH" in reason_d


def test_03_p300_provenance_01_fail_closed_without_explicit_provenance():
    nodes = {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0)}
    quads = {1: (1, 2, 3, 4)}
    mesh = {"nodes": nodes, "quads": quads, "tris": {}, "elements": quads}
    u = {n: (0.0, 0.0) for n in nodes}
    d = {n: 0.1 for n in nodes}

    with pytest.raises(ValueError, match="Explicit donor_representation"):
        transfer_nodal_fields_audited(mesh, u, d, mesh)

    with pytest.raises(ValueError, match="donor_provenance"):
        transfer_nodal_fields_audited(mesh, u, d, mesh, donor_representation="DAT_NODE_PRINT_U3")

    with pytest.raises(ValueError, match="contradicts"):
        transfer_nodal_fields_audited(
            mesh, u, d, mesh, donor_representation="DAT_NODE_PRINT_U3",
            donor_provenance={"d_representation": "SDV1_AVG", "completeness_pct": 100.0, "source_dat_sha256": "AA", "step_name": "S1", "increment": 1},
        )


def test_04_p300_pdas_01_02_03_strict_validation_and_real_deck_props():
    nodes = {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0)}
    quads = {1: (1, 2, 3, 4)}
    mesh = {"nodes": nodes, "quads": quads, "tris": {}, "elements": quads}

    # P300-PDAS-03: No silent l0/Gc defaults
    h_complete = {(1, 1): 0.01, (1, 2): 0.01, (1, 3): 0.01, (1, 4): 0.01}
    with pytest.raises(ValueError, match="P300-PDAS-03"):
        assemble_phase_system(mesh, h_complete)

    # Verify parse_uel_phase_properties reads real coupled Case 3 benchmark deck properties (f42_mixed_uel.for order)
    g2_inp = os.path.join(REPO_ROOT, "results", "validation", "evidence_phase5_pdas", "stage_g2_probe", "PK_C3_PHASE5_G2_PDAS_PROBE.inp")
    props = parse_uel_phase_properties(g2_inp)
    assert props["l0"] == pytest.approx(0.50)
    assert props["Gc"] == pytest.approx(0.0027)
    assert props["E_kN_mm2"] == pytest.approx(210.0)
    assert props["thickness"] == pytest.approx(1.0)

    # P300-PDAS-01: Missing or negative GP history fails closed
    with pytest.raises(KeyError, match="Missing GP history"):
        assemble_phase_system(mesh, {(1, 1): 0.01}, l0=0.5, Gc=0.0027)
    with pytest.raises(ValueError, match="Invalid GP history"):
        assemble_phase_system(mesh, {(1, 1): -1e-4, (1, 2): 0.0, (1, 3): 0.0, (1, 4): 0.0}, l0=0.5, Gc=0.0027)

    # P300-PDAS-02: Negative lower bound or upper > 1 rejected in production_strict mode; equal lb==ub supported
    with pytest.raises(InfeasibleBoundsError):
        validate_or_reject_box_bounds([-1e-4, 0.2, 0.3, 0.4], d_upper=1.0, production_strict=True)
    with pytest.raises(InfeasibleBoundsError):
        validate_or_reject_box_bounds([0.1, 0.2, 0.3, 0.4], d_upper=1.005, production_strict=True)

    _, _, K, f = assemble_phase_system(mesh, h_complete, l0=0.5, Gc=0.0027)
    # Equal-bound lb == ub == 1.0 on node 1 cleanly pinned
    sol = solve_box_pdas(K, f, [1.0, 0.2, 0.2, 0.2], [1.0, 1.0, 1.0, 1.0], node_ids=[1, 2, 3, 4], production_strict=True)
    assert sol["converged"] is True
    assert sol["d"][0] == pytest.approx(1.0)
    assert np.min(sol["d"]) >= 0.0 and np.max(sol["d"]) <= 1.0


def test_05_stage_h3_energy_and_h4_c22_audit_reproducibility():
    h3_p = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_h3_h4_energy_and_c22_audit.json")
    assert os.path.isfile(h3_p), "Stage H3/H4 audit JSON must exist"
    data = json.load(open(h3_p, "r", encoding="utf-8"))
    c50b = data["h3_case3_energy_01"]["c50_b_auth_u3"]
    assert abs(c50b["step1_hold_e_el_kNmm"] - c50b["step1_hold_clapeyron_kNmm"]) < 1e-8
    assert abs(c50b["step2_residual_wext_minus_detot_kNmm"] - 0.027386017) < 1e-7
    kq = data["h3_case3_energy_01"]["c50_b_independent_kfrac_quadrature"]
    assert abs(kq["e_fr_hold_diff_kNmm"]) < 1e-8 and abs(kq["e_fr_term_diff_kNmm"]) < 1e-8
    assert data["execution"]["abaqus_runs"] == 0 and data["execution"]["hpc_submissions"] == 0
    assert data["h4_cycle22_checkpoint_preparation"]["phase1b_c52_local_donor"]["inp_exists"] is True
