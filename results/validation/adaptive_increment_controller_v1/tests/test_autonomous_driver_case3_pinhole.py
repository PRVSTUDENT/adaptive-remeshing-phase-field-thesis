#!/usr/bin/env python3
"""Offline tests for Case 3 pin-hole BC autonomous driver parameterization."""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

THIS_DIR = Path(__file__).resolve().parent
BASE_DIR = THIS_DIR.parent
REPO_ROOT = BASE_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
for _p in (str(REPO_ROOT), str(BASE_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adaptive_increment_controller as aic  # noqa: E402
import autonomous_driver_v1 as core  # noqa: E402
import autonomous_driver_abaqus as ab  # noqa: E402


class TestAutonomousDriverCase3Pinhole(unittest.TestCase):
    def test_01_legacy_case3_stays_blocked_but_case3_v1_allowed_in_real_mode(self) -> None:
        cfg_old = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs/case3.json")
        cfg_v1 = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs/case3_v1.json")
        self.assertEqual(cfg_v1["case_id"], "case3")
        self.assertEqual(cfg_v1["l0_mm"], 0.285)
        self.assertEqual(cfg_v1["material"]["gc_kn_mm"], 0.00228)
        self.assertEqual(cfg_v1["geometry"]["bc_mode"], "pin_hole_pull")
        self.assertTrue(cfg_v1["geometry"]["fix_bottom_u1_all"])
        self.assertEqual(cfg_v1["geometry"]["rp_coords_mm"], [20.0, 100.0])
        self.assertEqual(cfg_v1["geometry"]["slit_thickness_mm"], 0.4)
        with tempfile.TemporaryDirectory(prefix="autodrv_c3_gate_") as td:
            tdp = Path(td)
            with self.assertRaises(ValueError) as ctx:
                core.AutonomousDriver(cfg_old, tdp / "old", core.DryRunBackend(cfg_old), mode="real")
            self.assertIn("REAL_EXECUTION_BLOCKED:case3", str(ctx.exception))
            drv = core.AutonomousDriver(cfg_v1, tdp / "v1", core.DryRunBackend(cfg_v1), mode="real")
            self.assertEqual(drv.case_id, "case3")
            self.assertEqual(drv.mode, "real")

    def test_02_case3_bundle_manifest_all_present(self) -> None:
        cfg = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs/case3_v1.json")
        bm = ab.bundle_source_manifest(cfg, repo_root=REPO_ROOT)
        self.assertTrue(bm["all_present"], msg=f"missing: {bm['missing']}")
        rels = {e["rel"] for e in bm["files"]}
        self.assertIn(cfg["coarse_donor"]["deck_rel"], rels)
        self.assertIn("results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v1.json", rels)

    def test_03_case3_prepare_cycle_attempt_pinhole_bc_and_three_holes_intact(self) -> None:
        cfg = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs/case3_v1.json")
        inp = REPO_ROOT / cfg["coarse_donor"]["deck_rel"]
        m = ab._parse_mesh_for_cfg(inp, cfg)
        nodes, quads, tris = m["nodes"], m["quads"], m["tris"]
        self.assertEqual(len(nodes), 4812)
        self.assertEqual(len(quads) + len(tris), 4671)
        self.assertEqual(len(m["n_bottom"]), 16)
        self.assertEqual(len(m["n_top"]), 16)

        mm = aic.MeshModel(
            nodes=nodes, quads=quads, tris=tris,
            n_top=set(m["n_top"]), n_bottom=set(m["n_bottom"]), n_pin=set(m["n_pin"]),
            elem_levels={e: 0 for e in list(quads) + list(tris)},
            parent_map={}, hanging_ties=[], slit_y=70.0, slit_a0=10.0,
        )
        # Synthetic notch-tip damage around (10, 70) + tensile vertical displacement
        u_disp = {n: (0.0, 0.044735 * (xy[1] / 120.0)) for n, xy in nodes.items()}
        d_node = {
            n: (0.35 if ((xy[0] - 10.0) ** 2 + (xy[1] - 70.0) ** 2) <= 2.5 ** 2 else 0.0)
            for n, xy in nodes.items()
        }
        d_elem = {
            e: sum(d_node[n] for n in conn) / float(len(conn))
            for e, conn in list(quads.items()) + list(tris.items())
        }
        gp_h = {}
        for eid in quads:
            for gp in (1, 2, 3, 4):
                gp_h[(eid, gp)] = 0.001 * d_elem[eid]
        for eid in tris:
            gp_h[(eid, 1)] = 0.001 * d_elem[eid]

        donor_st = aic.CommittedState(
            ext_step=589, remesh_cycle=0, u_ext_mm=0.044735,
            u_disp=u_disp, d_node=d_node, d_elem=d_elem, gp_h=gp_h,
            d_lb=dict(d_node), d_ub={n: 1.0 for n in nodes},
            rf2_kN=3.5, rf2_top_kN=3.5, rf2_bot_kN=-3.5,
            e_elastic_kNmm=0.08, e_fracture_kNmm=0.001,
            mesh=mm, cumulative_internal_incs=589, cumulative_internal_iters=0, cumulative_internal_cutbacks=0,
        )
        donor_meta = {
            "source_job_id": "AUTOC3_C00_COARSE", "attempt_id": "coarse_donor",
            "causal_prefix_step": 1, "causal_prefix_inc": 589, "causal_prefix_t": 0.589,
            "u2_mm": 0.044735, "dat_rp_rf2_kN": 3.5, "donor_max_d": 0.35,
            "donor_e_elastic_kNmm": 0.08, "donor_e_fracture_kNmm": 0.001,
            "elems": len(quads) + len(tris), "q4": len(quads), "t3": len(tris), "n_nodes": len(nodes),
        }
        backend = ab.AbaqusBackend(cfg, repo_root=REPO_ROOT)
        backend._states["coarse_donor"] = donor_st
        backend._metas["coarse_donor"] = donor_meta

        with tempfile.TemporaryDirectory(prefix="autodrv_c3_prep_") as td:
            run_dir = Path(td)
            req = {
                "cycle": 1, "attempt_index": 1, "halving_level": 0,
                "advance_mm": 0.025, "target_u2_mm": 0.069735,
                "attempt_id": "cycle01_att01_h0",
                "donor_state": {"attempt_id": "coarse_donor", "u2_mm": 0.044735, "rf2_kN": 3.5},
                "base_donor_state": {"attempt_id": "coarse_donor", "u2_mm": 0.044735, "rf2_kN": 3.5},
            }
            prep = backend.prepare_cycle_attempt(cfg, run_dir, req)
            pm = prep["prep_meta"]
            self.assertTrue(pm["conformity"]["conforming_q4_t3"])
            self.assertEqual(pm["conformity"]["hanging_ties"], 0)
            self.assertEqual(len(pm["hole_checks"]), 3)
            self.assertTrue(all(h["untouched"] for h in pm["hole_checks"]))
            self.assertGreater(pm["receiver"]["elems"], 4671)
            self.assertEqual(pm["deck_stats"]["rp_coords_mm"], [20.0, 100.0])
            self.assertTrue(pm["deck_stats"]["fix_bottom_u1_all"])

            deck_txt = (prep["attempt_dir"] / prep["deck_name"]).read_text(encoding="utf-8")
            self.assertIn("999999, 2.0000000000e+01, 1.0000000000e+02", deck_txt)
            self.assertIn("N_BOTTOM, 1, 1, 0.0\nN_BOTTOM, 2, 2, 0.0", deck_txt)
            self.assertIn("N_TOP, 1, 1, 0.0", deck_txt)
            self.assertIn("0.2850, 0.002280, 210.0", deck_txt)
            # Contract files generated
            for fn in ("cb_obstacle_v1.txt", "cb_attempt_auth_v1.txt", "cb_exec_mode_v3.txt"):
                self.assertTrue((prep["attempt_dir"] / fn).is_file(), msg=f"missing {fn}")

    def test_04_case3_package_matches_active_profiles(self) -> None:
        import hashlib, importlib.util, json, tarfile
        pkg_dir = REPO_ROOT / "models/pandey_kumar_mode1/336_autonomous_driver_v1/P3_case3_singlejob_v1_entryq"
        manifest_path = pkg_dir / "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V1_MANIFEST.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        summary = json.loads((pkg_dir / "BUILD_SUMMARY.json").read_text(encoding="utf-8"))
        with tarfile.open(pkg_dir / "AUTODRV_C3_BUNDLE.tar.gz", "r:gz") as tf:
            names = set(tf.getnames())
            self.assertIn("results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v1.json", names)
            self.assertIn("models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_c00_exp5_r2_donor_v1_entryq/solve/PK_C3_C00_EXP5R2_DONOR_V1.inp", names)
        files = {}
        for name, expected in manifest["files"].items():
            actual = hashlib.sha256((pkg_dir / name).read_bytes()).hexdigest().lower()
            self.assertEqual(actual, expected.lower(), msg=name)
            files[name] = actual
        for mod_name, rel_p in (("tr_c3", "scripts/hpc/autonomous_driver_trust_root.py"),
                                ("pf_c3", "scripts/hpc/preflight_package49_authorization.py")):
            spec = importlib.util.spec_from_file_location(mod_name, REPO_ROOT / rel_p)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if mod_name == "tr_c3":
                self.assertTrue(mod.validate_adapter_manifest(manifest, files, manifest["jobs"][0], manifest_path))
                prof = mod.PROFILES["AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V1"]
                self.assertEqual(prof["manifest_sha256"], hashlib.sha256(manifest_path.read_bytes()).hexdigest().upper())
                self.assertEqual(prof["bundle_sha256"], summary["bundle_sha256"].upper())
            else:
                pf_prof = mod.AUTODRV_PROFILES["AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V1"]
                self.assertEqual(pf_prof["manifest_sha"], hashlib.sha256(manifest_path.read_bytes()).hexdigest().upper())
                self.assertEqual(pf_prof["bundle_sha"], summary["bundle_sha256"].upper())


if __name__ == "__main__":
    unittest.main()
