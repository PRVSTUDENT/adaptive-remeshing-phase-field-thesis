"""Offline cross-benchmark regression tests for Method C (Cases 1, 2, and 4).

Zero PBS jobs, zero production code modifications, zero unreviewed deployments.
Uses authentic F1720 Case 4 coarse ODB donor (frame 178) plus authentic benchmark
meshes across Cases 1, 2, and 4, and explicitly labels manufactured fixtures.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
GATE_DIR = REPO_ROOT / "results" / "validation" / "shared_acceptance_gate_v2"

for _p in (str(REPO_ROOT), str(HERE), str(GATE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import shared_benchmark_adapters as sba  # noqa: E402
import level1_c06_workflow_adapter as l1  # noqa: E402
import level2_shared_corrected_adapter as l2  # noqa: E402
import acceptance_gate_fixtures_v2 as fx  # noqa: E402


# Authentic mesh and donor paths
CASE1_COARSE_INP = REPO_ROOT / "models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_COARSE_PHYS.inp"
CASE1_ADAPT_INP = REPO_ROOT / "models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_ADAPTIVE_PHYS.inp"

CASE2_COARSE_INP = REPO_ROOT / "models/pandey_kumar_mode1/292_method_c_case2/PK_METHOD_C_CASE2_COARSE_PHYS.inp"
CASE2_ADAPT_INP = REPO_ROOT / "models/pandey_kumar_mode1/292_method_c_case2/PK_METHOD_C_CASE2_ADAPTIVE_PHYS.inp"
CASE2_F1753_AUDIT = REPO_ROOT / "results/validation/f1753_case2_continuation_audit.json"

CASE4_COARSE_INP = REPO_ROOT / "models/pandey_kumar_mode1/213_f1720_coarse_coupled/PK_F1720_COARSE_COUPLED.inp"
CASE4_ADAPT_F1720_INP = REPO_ROOT / "models/pandey_kumar_mode1/214_f1720_adapted_mesh/PK_F1720_ADAPTED_PHYS.inp"
CASE4_ADAPT_F1763_INP = REPO_ROOT / "models/pandey_kumar_mode1/236_f1763_case4_pilot/PK_F1728_CASE_4_ADAPT_PHYS.inp"
CASE4_AUTH_DONOR_JSON = HERE / "case4_f1720_coarse_donor_frame178.json"


def _manufactured_mode1_donor(mesh, spec, notch_x=0.58):
    """Manufactured smooth displacement/damage/history fixture (clearly synthetic)."""
    nodes = mesh["nodes"]
    u_nodal = {}
    d_nodal = {}
    for nid, (x, y) in nodes.items():
        jump = 0.0005 if (spec.slit_a0 > 0 and x <= spec.slit_a0 and y >= (spec.slit_y or 0.5)) else 0.0
        u_nodal[nid] = (-0.0012 * x, 0.0050 * y + jump)
        dist = ((max(0.0, x - notch_x)) ** 2 + ((y - 0.50) * 6.0) ** 2) ** 0.5
        if spec.slit_a0 > 0 and x <= notch_x and abs(y - 0.50) <= 0.035:
            d_val = 0.98
        else:
            d_val = max(0.0, min(0.98, 0.85 * pow(2.71828, -45.0 * dist * dist)))
        d_nodal[nid] = d_val

    gp_h = {}
    for eid, conn in mesh["quads"].items():
        d_mean = sum(d_nodal[n] for n in conn) / 4.0
        for gp in range(1, 5):
            gp_h[(eid, gp)] = 0.25 * d_mean
    for eid, conn in mesh["tris"].items():
        d_mean = sum(d_nodal[n] for n in conn) / 3.0
        gp_h[(eid, 1)] = 0.25 * d_mean
    return u_nodal, d_nodal, gp_h


class TestCrossBenchmarkRegressionV1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c1_coarse = sba.load_physical_mesh(CASE1_COARSE_INP)
        cls.c1_adapt = sba.load_physical_mesh(CASE1_ADAPT_INP)
        cls.c2_coarse = sba.load_physical_mesh(CASE2_COARSE_INP)
        cls.c2_adapt = sba.load_physical_mesh(CASE2_ADAPT_INP)
        cls.c4_adapt_1720 = sba.load_physical_mesh(CASE4_ADAPT_F1720_INP)
        cls.c4_adapt_1763 = sba.load_physical_mesh(CASE4_ADAPT_F1763_INP)
        cls.c4_auth_donor = sba.load_case4_authentic_donor(CASE4_AUTH_DONOR_JSON, CASE4_COARSE_INP)
        cls.f1753_audit = json.loads(CASE2_F1753_AUDIT.read_text(encoding="utf-8"))

    def test_authentic_mesh_and_five_hole_topology_alignment(self):
        self.assertEqual(len(self.c1_coarse["nodes"]), 2988)
        self.assertEqual(len(self.c1_adapt["nodes"]), 5426)
        self.assertEqual(len(self.c2_coarse["nodes"]), 3010)
        self.assertEqual(len(self.c2_adapt["nodes"]), 9892)

        # Case 4 3-layer Layer-1 extraction matches authentic ODB physical nodes (2,844 phys + 1 RP = 2,845)
        c4_mesh = self.c4_auth_donor["mesh"]
        self.assertEqual(c4_mesh["source_kind"], "three_layer_layer1_u1_u3")
        self.assertEqual(len(c4_mesh["nodes"]), 2844)
        self.assertEqual(len(self.c4_auth_donor["u_nodal"]), 2844)
        self.assertEqual(len(c4_mesh["quads"]), 2663)
        self.assertEqual(len(c4_mesh["tris"]), 84)
        self.assertEqual(self.c4_auth_donor["provenance"], "AUTHENTIC_ODB_EXTRACTED")

        c4_spec = sba.CASE4_SPEC
        self.assertIsNone(c4_spec.fixed_cycle_cap)
        self.assertEqual(len(c4_spec.holes), 5)
        self.assertAlmostEqual(c4_spec.ligaments[0].width_mm, 0.033114, places=5)

    def test_case3_slit_defaults_misclassify_small_plate_whereas_adapter_fixes(self):
        # Identify duplicated or seam nodes along x <= 0.5, y = 0.5 on Case 1 coarse mesh
        du, dd, dh = _manufactured_mode1_donor(self.c1_coarse, sba.CASE1_SPEC)
        # Assign opposite upper/lower flank displacement along slit boundary elements
        for eid, conn in self.c1_coarse["quads"].items():
            cy = sum(self.c1_coarse["nodes"][n][1] for n in conn) / 4.0
            cx = sum(self.c1_coarse["nodes"][n][0] for n in conn) / 4.0
            if cx <= 0.45 and cy < 0.50:
                for n in conn:
                    if abs(self.c1_coarse["nodes"][n][1] - 0.50) < 1e-6:
                        du[n] = (0.0, 0.0)
        unadapted = l1.run_level1_transfer_cycle(
            sba.CASE1_SPEC, self.c1_coarse, du, dd, dh, self.c1_adapt, use_case3_defaults_for_diag=True
        )
        adapted = l1.run_level1_transfer_cycle(
            sba.CASE1_SPEC, self.c1_coarse, du, dd, dh, self.c1_adapt, use_case3_defaults_for_diag=False
        )
        self.assertEqual(adapted["adapter_params"], {"slit_y": 0.5, "slit_a0": 0.5, "bin_size": 0.05})
        self.assertEqual(unadapted["adapter_params"], {"slit_y": 70.0, "slit_a0": 10.0, "bin_size": 2.5})
        self.assertTrue(adapted["gp_coverage_complete"])

    def test_level1_case1_transfer_continuation_bounds_and_severance(self):
        du, dd, dh = _manufactured_mode1_donor(self.c1_coarse, sba.CASE1_SPEC, notch_x=0.65)
        xfer = l1.run_level1_transfer_cycle(
            sba.CASE1_SPEC, self.c1_coarse, du, dd, dh, self.c1_adapt
        )
        self.assertEqual(xfer["selected_driver"], "CONSTRUCTED_DAMAGE_ENVELOPE")
        self.assertEqual(xfer["receiver_gp_count"], 5266 * 4 + 120)
        self.assertTrue(xfer["gp_coverage_complete"])
        self.assertTrue(xfer["h_nonnegative"])

        # Synthetic severance along y=0.50 across x=[0.5, 1.0]
        elems = sba.all_physical_elements(self.c1_adapt)
        nodes = self.c1_adapt["nodes"]
        elem_d = {
            eid: (0.98 if any(abs(nodes[n][1] - 0.5) <= 0.025 and nodes[n][0] >= 0.49 for n in conn) else 0.0)
            for eid, conn in elems.items()
        }
        rf_rec = {"terminal_rf2_kN": 0.47837, "rf_valid": True, "rf_provenance": {"source": "case1_c4_hold"}}
        cont = l1.evaluate_level1_cycle_continuation(
            sba.CASE1_SPEC,
            solver_verdict="COMPLETED",
            accepted_beyond_donor=True,
            tip_history=[(0.50, 0.50), (0.74, 0.50), (1.00, 0.4857)],
            u_progress_mm=0.0012,
            donor_rf_kN=0.5000,
            hold_rf_record=rf_rec,
            raw_bounds_and_irrev={"d_min": -0.0112, "d_max": 1.002208, "min_delta_d": -0.0001},
            elem_damage_after=elem_d,
            mesh=self.c1_adapt,
        )
        self.assertTrue(cont["force_continuity_ok"])
        self.assertEqual(cont["state_machine_classification"], "FRACTURE_COMPLETION_CANDIDATE")
        self.assertTrue(cont["completion_info"]["complete_fracture_topology_met"])
        self.assertTrue(cont["strict_1e7_defect_detected"])

        # Mid-campaign (pre-severance) returns COMPLETED_WITH_QUALIFIED_ADVANCEMENT
        cont_mid = l1.evaluate_level1_cycle_continuation(
            sba.CASE1_SPEC,
            solver_verdict="COMPLETED",
            accepted_beyond_donor=True,
            tip_history=[(0.50, 0.50), (0.74, 0.50)],
            u_progress_mm=0.0012,
            donor_rf_kN=0.5000,
            hold_rf_record=rf_rec,
        )
        self.assertEqual(cont_mid["state_machine_classification"], "COMPLETED_WITH_QUALIFIED_ADVANCEMENT")

    def test_level1_case2_off_axis_hole_healing_and_inc252_parity(self):
        du, dd, dh = _manufactured_mode1_donor(self.c2_coarse, sba.CASE2_SPEC, notch_x=0.60)
        xfer = l1.run_level1_transfer_cycle(
            sba.CASE2_SPEC, self.c2_coarse, du, dd, dh, self.c2_adapt
        )
        self.assertEqual(xfer["selected_driver"], "CONSTRUCTED_DAMAGE_ENVELOPE")
        self.assertEqual(xfer["receiver_gp_count"], 9590 * 4 + 286)
        self.assertTrue(xfer["gp_coverage_complete"])
        self.assertTrue(xfer["h_nonnegative"])

        # F1753 authentic inc252 parity FAIL / null RF blocks continuation advancement
        min_dd = float(self.f1753_audit["gates"]["GATE_G3_STRICT_DAMAGE_IRREVERSIBILITY"]["global_min_delta_d"])
        self.assertLess(min_dd, -0.001)
        inc252_null_rec = {"terminal_rf2_kN": None, "rf_valid": False}
        cont_fail = l1.evaluate_level1_cycle_continuation(
            sba.CASE2_SPEC,
            solver_verdict="INCOMPLETE",
            accepted_beyond_donor=False,
            tip_history=[(0.50, 0.50), (0.60, 0.56)],
            u_progress_mm=0.0,
            donor_rf_kN=0.55,
            hold_rf_record=inc252_null_rec,
            raw_bounds_and_irrev={"d_min": 0.0, "d_max": 1.0019138, "min_delta_d": min_dd},
        )
        self.assertFalse(cont_fail["force_continuity_ok"])
        self.assertFalse(cont_fail["may_advance_cycle"])
        self.assertTrue(cont_fail["strict_1e7_defect_detected"])

    def test_level1_case4_authentic_donor_transfer_and_multi_ligament_topology(self):
        auth = self.c4_auth_donor
        # Transfer authentic F1720 coarse ODB donor onto both authentic adapted five-hole meshes
        for target_name, target_mesh in (
            ("F1720_ADAPTED", self.c4_adapt_1720),
            ("F1763_ADAPTED", self.c4_adapt_1763),
        ):
            with self.subTest(target=target_name):
                xfer = l1.run_level1_transfer_cycle(
                    sba.CASE4_SPEC,
                    auth["mesh"],
                    auth["u_nodal"],
                    auth["d_nodal"],
                    auth["gp_h"],
                    target_mesh,
                    raw_gp_d=auth["gp_d"],
                )
                self.assertEqual(xfer["adapter_params"], {"slit_y": 0.5, "slit_a0": -1.0, "bin_size": 0.05})
                self.assertEqual(xfer["selected_driver"], "CONSTRUCTED_DAMAGE_ENVELOPE")
                # Explicitly observe GP-to-node mean smoothing dropped nodal max < 0.5 vs raw GP 0.5252 >= 0.5
                self.assertGreaterEqual(xfer["raw_signal_d_max"], 0.525)
                self.assertLess(xfer["nodal_projected_d_max"], 0.5)
                self.assertTrue(xfer["gp_coverage_complete"])
                self.assertTrue(xfer["h_nonnegative"])
                self.assertGreaterEqual(xfer["receiver_d_min"], -1.0e-12)
                self.assertLessEqual(xfer["receiver_d_max"], 1.0 + 1.0e-12)

        # Authentic Case 4 donor already has 40 temporal GP violations (min_dd = -6.4395e-5)
        rf_rec = {"terminal_rf2_kN": auth["terminal_rf2_kN"], "rf_valid": True, "rf_provenance": {"source": "authentic_odb"}}
        cont = l1.evaluate_level1_cycle_continuation(
            sba.CASE4_SPEC,
            solver_verdict="COMPLETED",
            accepted_beyond_donor=True,
            tip_history=[(0.65, 0.53), (0.68, 0.52)],
            u_progress_mm=0.0006,
            donor_rf_kN=auth["terminal_rf2_kN"],
            hold_rf_record=rf_rec,
            raw_bounds_and_irrev={
                "d_min": auth["raw_d_min"],
                "d_max": auth["raw_d_max"],
                "min_delta_d": auth["raw_temporal_min_delta_d"],
            },
        )
        self.assertTrue(cont["strict_1e7_defect_detected"])

        # Multi-ligament topology: breaking only primary h3-h4 ligament != complete severance
        elems = sba.all_physical_elements(self.c4_adapt_1720)
        cents = sba.element_centroids(self.c4_adapt_1720)
        partial_elem_d = {
            eid: (0.98 if (0.58 <= cents[eid][0] <= 0.72 and 0.48 <= cents[eid][1] <= 0.57) else 0.0)
            for eid in elems
        }
        partial_comp = sba.evaluate_benchmark_completion(sba.CASE4_SPEC, self.c4_adapt_1720, partial_elem_d)
        self.assertTrue(partial_comp["ligament_status"]["h3-h4"]["broken"])
        self.assertFalse(partial_comp["all_ligaments_broken"])
        self.assertFalse(partial_comp["complete_fracture_topology_met"])

        # Breaking all 4 inter-hole ligaments achieves connected coalescence (no 5-cycle cap assumed)
        full_elem_d = {
            eid: (0.98 if (0.38 <= cents[eid][1] <= 0.58) else 0.0)
            for eid in elems
        }
        full_comp = sba.evaluate_benchmark_completion(sba.CASE4_SPEC, self.c4_adapt_1720, full_elem_d)
        self.assertEqual(full_comp["broken_ligament_count"], 4)
        self.assertTrue(full_comp["all_ligaments_broken"])
        self.assertTrue(full_comp["complete_fracture_topology_met"])

        causal_cycles = l1.evaluate_case4_causal_cycle_requirement(
            [["h3-h4"], ["h3-h4"], ["h4-h5"], ["h2-h3"], ["h2-h3"], ["h1-h2"]]
        )
        self.assertFalse(causal_cycles["arbitrarily_capped_at_5"])
        self.assertEqual(causal_cycles["cycles_to_full_coalescence"], 6)
        self.assertTrue(causal_cycles["all_ligaments_coalesced"])

    def test_level2_conservative_parent_lb_all_three_cases(self):
        # 1. Independently renumbered nonmatching CAE meshes fail closed in 312 parent-LB (proving FIX-13 need)
        du1, dd1, _ = _manufactured_mode1_donor(self.c1_coarse, sba.CASE1_SPEC)
        with self.assertRaises(RuntimeError):
            l2.run_level2_conservative_parent_lb(sba.CASE1_SPEC, self.c1_coarse, dd1, self.c1_adapt)

        # 2. Donor-space hierarchical child refinement (FIX-13) succeeds with 0 undercuts across Cases 1, 2, 4
        c1_hier = sba.build_hierarchical_child_patch_mesh(
            self.c1_coarse, {eid for eid, c in sba.element_centroids(self.c1_coarse).items() if c[0] >= 0.45 and 0.4 <= c[1] <= 0.6}
        )
        res1 = l2.run_level2_conservative_parent_lb(sba.CASE1_SPEC, self.c1_coarse, dd1, c1_hier)
        self.assertGreaterEqual(res1["lb_min"], 0.0)
        self.assertLessEqual(res1["lb_max"], 1.0)
        self.assertEqual(res1["audit"].get("undercut_violations", 0), 0)

        du2, dd2, _ = _manufactured_mode1_donor(self.c2_coarse, sba.CASE2_SPEC)
        c2_hier = sba.build_hierarchical_child_patch_mesh(
            self.c2_coarse, {eid for eid, c in sba.element_centroids(self.c2_coarse).items() if c[0] >= 0.45 and 0.4 <= c[1] <= 0.75}
        )
        res2 = l2.run_level2_conservative_parent_lb(sba.CASE2_SPEC, self.c2_coarse, dd2, c2_hier)
        self.assertGreaterEqual(res2["lb_min"], 0.0)
        self.assertLessEqual(res2["lb_max"], 1.0)
        self.assertEqual(res2["audit"].get("undercut_violations", 0), 0)

        auth = self.c4_auth_donor
        c4_hier = sba.build_hierarchical_child_patch_mesh(
            auth["mesh"], {eid for eid, c in sba.element_centroids(auth["mesh"]).items() if 0.5 <= c[0] <= 0.8 and 0.42 <= c[1] <= 0.62}
        )
        res4 = l2.run_level2_conservative_parent_lb(sba.CASE4_SPEC, auth["mesh"], auth["d_nodal"], c4_hier)
        self.assertGreaterEqual(res4["lb_min"], 0.0)
        self.assertLessEqual(res4["lb_max"], 1.0)
        self.assertEqual(res4["audit"].get("undercut_violations", 0), 0)

    def test_level2_gate_v2_historical_reject_and_orch61_dependency_block(self):
        # Case 1 historical F1770/1425354 -> REJECT under Shared Gate V2
        c1_hist = fx.baseline_record()
        c1_hist["case_id"] = "CASE_1_HISTORICAL_F1770"
        c1_hist["damage_field"]["bounds"] = {"d_min": -0.0112, "d_max": 1.002208}
        c1_hist["damage_field"]["pointwise"] = None
        c1_hist["continuum_certification"]["status"] = "MISSING"
        c1_hist["history_provenance"]["classification"] = "TRIAL_PROXY"
        c1_hist["history_provenance"]["trial_proxy"] = True
        c1_hist["history_provenance"]["native_restart_verified"] = False
        c1_hist["energy"] = None
        r1 = l2.evaluate_level2_gate_and_dependencies(sba.CASE1_SPEC, c1_hist)
        self.assertEqual(r1["shared_gate_v2"]["verdict"], "REJECT")
        self.assertEqual(r1["operative_dependency"]["status"], "DEPENDENCY_BLOCKED")
        self.assertFalse(r1["operative_dependency"]["execution_permitted"])

        # Case 2 historical F1753 (1805 healing violations hidden by global_max) -> REJECT
        c2_hist = fx.baseline_record()
        c2_hist["case_id"] = "CASE_2_HISTORICAL_F1753"
        c2_hist["damage_field"]["bounds"] = {"d_min": 0.0, "d_max": 1.0019138}
        c2_hist["damage_field"]["global_max"] = {"donor": 0.99, "terminal": 1.0019138}
        c2_hist["damage_field"]["pointwise"]["min_delta_d"] = -0.0010639429092407227
        r2 = l2.evaluate_level2_gate_and_dependencies(sba.CASE2_SPEC, c2_hist)
        self.assertEqual(r2["shared_gate_v2"]["verdict"], "REJECT")
        c2_cats = {i["category"] for i in r2["shared_gate_v2"]["issues"]}
        self.assertIn("LOCAL_HEALING_DETECTED", c2_cats)
        self.assertIn("DAMAGE_BOUND_VIOLATION", c2_cats)

        # Case 4 authentic F1720 donor (-6.4395e-5, TRIAL_PROXY) -> REJECT, and DEF-04 active!
        auth = self.c4_auth_donor
        c4_hist = fx.baseline_record()
        c4_hist["case_id"] = "CASE_4_F1720_COARSE_FRAME178"
        c4_hist["damage_field"]["bounds"] = {"d_min": auth["raw_d_min"], "d_max": auth["raw_d_max"]}
        c4_hist["damage_field"]["pointwise"]["min_delta_d"] = auth["raw_temporal_min_delta_d"]
        c4_hist["history_provenance"]["classification"] = "TRIAL_PROXY"
        c4_hist["history_provenance"]["trial_proxy"] = True
        r4 = l2.evaluate_level2_gate_and_dependencies(sba.CASE4_SPEC, c4_hist)
        self.assertEqual(r4["shared_gate_v2"]["verdict"], "REJECT")
        self.assertTrue(r4["case4_requires_f1721_merge"])
        self.assertLess(r4["donor_space_prolongation"]["q4_max_abs_err"], 1.0e-14)
        self.assertLess(r4["donor_space_prolongation"]["t3_max_abs_err"], 1.0e-14)
        self.assertGreaterEqual(r4["cycle_job_plan"]["required_solve_launches"], 2)


if __name__ == "__main__":
    unittest.main()
