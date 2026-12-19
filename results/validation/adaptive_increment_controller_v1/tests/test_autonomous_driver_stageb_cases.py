#!/usr/bin/env python3
"""Tests for Stage B Case 1 and Case 4 single-job autonomous driver V1 packages."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tarfile
import unittest

THIS_DIR = Path(__file__).resolve().parent
BASE_DIR = THIS_DIR.parent
REPO_ROOT = BASE_DIR.parents[2]
for _p in (str(REPO_ROOT), str(BASE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import autonomous_driver_v1 as core  # noqa: E402
import autonomous_driver_abaqus as ab  # noqa: E402

TRUST_PATH = REPO_ROOT / "scripts/hpc/autonomous_driver_trust_root.py"
PREFLIGHT_PATH = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"

CASES = {
    "case1": {
        "config": "case1_v2.json",
        "pkg": "P0_case1_singlejob_v2_entryq",
        "manifest": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V2_MANIFEST.json",
        "contract": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V2",
        "bundle": "AUTODRV_C1_BUNDLE.tar.gz",
        "recorded_final_u2": 0.009734,
        "allow_refinement_upgrade": True,
    },
    "case4": {
        "config": "case4_v2.json",
        "pkg": "P2_case4_singlejob_v2_entryq",
        "manifest": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V2_MANIFEST.json",
        "contract": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V2",
        "bundle": "AUTODRV_C4_BUNDLE.tar.gz",
        "recorded_final_u2": 0.0125,
        "allow_refinement_upgrade": False,
    },
}


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sha_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


class TestAutonomousDriverStageBCases(unittest.TestCase):
    def test_00_coarse_cutoff_selection_from_dat(self) -> None:
        cfg = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs/case4_v2.json")
        dat_incs = {
            (1, 1): {"phys": {1: [0.0, 0.0, 0.10]}},
            (1, 2): {"phys": {1: [0.0, 0.0, 0.35]}},
            (1, 3): {"phys": {1: [0.0, 0.0, 0.50]}},
        }
        self.assertEqual(ab.select_coarse_cutoff_from_dat(dat_incs, cfg), (1, 2))

    def test_00b_protocol_rollback_donor_inc_halving(self) -> None:
        donor = {"attempt_id": "cycle07_att01_h0", "state_loader": {"kind": "terminal", "step": 2, "inc": 100}}
        self.assertIsNone(ab.compute_rollback_donor_inc(donor, 0))
        self.assertEqual(ab.compute_rollback_donor_inc(donor, 1), (2, 50))
        self.assertEqual(ab.compute_rollback_donor_inc(donor, 2), (2, 25))
        self.assertEqual(ab.compute_rollback_donor_inc(donor, 3), (2, 12))
        coarse = {"attempt_id": "coarse_donor", "state_loader": {"kind": "coarse_cutoff", "step": 1, "inc": 285}}
        self.assertIsNone(ab.compute_rollback_donor_inc(coarse, 1))

    def test_00c_slit_safe_red_green_on_case1_coarse_mesh(self) -> None:
        import adaptive_increment_controller as aic
        import audit_p0_c1_donor_v4_six_gates as sixg
        cfg = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs/case1_v2.json")
        m = sixg.parse_case1_inp_mesh(REPO_ROOT / cfg["coarse_donor"]["deck_rel"])
        nodes, quads, tris = m["nodes"], m["quads"], m["tris"]
        mm = aic.MeshModel(
            nodes=nodes, quads=quads, tris=tris,
            n_top=set(m["n_top"]), n_bottom=set(m["n_bottom"]), n_pin=set(m["n_pin"]),
            elem_levels={e: 0 for e in list(quads) + list(tris)},
            parent_map={}, hanging_ties=[], slit_y=0.5, slit_a0=0.5,
        )
        # Non-trivial displacement/damage field around notch tip (0.5, 0.5)
        u_disp = {n: (0.0, 0.007 * xy[1]) for n, xy in nodes.items()}
        d_node = {n: (0.6 if (abs(xy[0] - 0.5) < 0.05 and abs(xy[1] - 0.5) < 0.04) else 0.0) for n, xy in nodes.items()}
        d_elem = {e: sum(d_node[n] for n in conn) / len(conn) for e, conn in list(quads.items()) + list(tris.items())}
        st = aic.CommittedState(
            ext_step=1, remesh_cycle=0, u_ext_mm=0.007, u_disp=u_disp, d_node=d_node, d_elem=d_elem,
            gp_h={}, d_lb=dict(d_node), d_ub={n: 1.0 for n in nodes},
            rf2_kN=0.9, rf2_top_kN=0.9, rf2_bot_kN=-0.9, e_elastic_kNmm=0.003, e_fracture_kNmm=0.0001,
            mesh=mm, cumulative_internal_incs=1, cumulative_internal_iters=0, cumulative_internal_cutbacks=0,
        )
        ref_out, info = ab.build_red_green_receiver(st, cfg, cycle=1)
        self.assertTrue(ref_out["conformity"]["conforming_q4_t3"])
        self.assertEqual(ref_out["conformity"]["hanging_ties"], 0)
        self.assertGreater(info["marked_eids_count"], 0)
        self.assertGreater(len(ref_out["quads"]) + len(ref_out["tris"]), len(quads) + len(tris))

    def test_01_configs_are_minimal_advancement_extensions(self) -> None:
        for case, spec in CASES.items():
            base = json.loads((BASE_DIR / f"autonomous_driver_configs/{case}.json").read_text(encoding="utf-8"))
            v1 = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs" / spec["config"])
            v1_disk = json.loads((BASE_DIR / "autonomous_driver_configs" / spec["config"]).read_text(encoding="utf-8"))
            self.assertEqual(v1["case_id"], case)
            self.assertEqual(v1["cycle"]["max_cycles"], 30)
            self.assertEqual(v1_disk["cycle"]["u2_advance_mm"], base["cycle"]["u2_advance_mm"])
            self.assertEqual(v1["cycle"]["hold_gate_pct"], 5.0)
            self.assertEqual(v1["cycle"]["max_halvings"], 3)
            self.assertEqual(v1["cycle"]["severance"]["rf2_fraction_of_peak"], 0.05)
            self.assertEqual(v1["material"], base["material"])
            self.assertEqual(v1["geometry"], base["geometry"])
            self.assertEqual(v1["coarse_donor"], base["coarse_donor"])
            if not spec.get("allow_refinement_upgrade"):
                self.assertEqual(v1_disk["cycle"]["refinement"], base["cycle"]["refinement"])
            else:
                self.assertEqual(v1_disk["cycle"]["refinement"]["strategy"], "red_green_current")
            donor_u2 = float(base["coarse_donor"]["causal_cutoff"]["expected_from_recorded"]["u2_mm"])
            projected_end = donor_u2 + 30 * float(base["cycle"]["u2_advance_mm"])
            self.assertGreaterEqual(projected_end, spec["recorded_final_u2"])

    def test_02_bundles_contain_configs_and_packages_match_active_profiles(self) -> None:
        tr = _load_module("autonomous_driver_trust_root_stageb_test", TRUST_PATH)
        pf = _load_module("preflight_package49_auth_stageb_test", PREFLIGHT_PATH)
        for case, spec in CASES.items():
            cfg = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs" / spec["config"])
            bm = ab.bundle_source_manifest(cfg, REPO_ROOT)
            self.assertTrue(bm["all_present"], msg=f"{case}: {bm['missing']}")
            rel = f"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/{spec['config']}"
            self.assertIn(rel, [e["rel"] for e in bm["files"]])
            pkg_dir = REPO_ROOT / "models/pandey_kumar_mode1/336_autonomous_driver_v1" / spec["pkg"]
            with tarfile.open(pkg_dir / spec["bundle"], "r:gz") as tf:
                self.assertIn(rel, set(tf.getnames()))
                self.assertEqual(tf.extractfile(rel).read(), (REPO_ROOT / rel).read_bytes())
            manifest_path = pkg_dir / spec["manifest"]
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            summary = json.loads((pkg_dir / "BUILD_SUMMARY.json").read_text(encoding="utf-8"))
            files = {}
            for name, expected in manifest["files"].items():
                actual = _sha_upper(pkg_dir / name)
                self.assertEqual(actual.lower(), expected.lower(), msg=f"{case}:{name}")
                files[name] = actual.lower()
            job = manifest["jobs"][0]
            self.assertTrue(tr.validate_adapter_manifest(manifest, files, job, manifest_path))
            prof = tr.PROFILES[spec["contract"]]
            self.assertEqual(prof["job"], job["id"])
            self.assertEqual(prof["manifest_sha256"], _sha_upper(manifest_path))
            self.assertEqual(prof["pbs_sha256"], summary["pbs_sha256"].upper())
            self.assertEqual(prof["bundle_sha256"], summary["bundle_sha256"].upper())
            self.assertEqual(prof["command_sha256"], summary["command_sha256"].upper())
            pf_prof = pf.AUTODRV_PROFILES[spec["contract"]]
            self.assertEqual(pf_prof["job"], job["id"])
            self.assertEqual(pf_prof["manifest_sha"], _sha_upper(manifest_path))
            self.assertEqual(pf_prof["pbs_sha"], summary["pbs_sha256"].upper())
            self.assertEqual(pf_prof["bundle_sha"], summary["bundle_sha256"].upper())
            self.assertEqual(pf_prof["command_sha"], summary["command_sha256"].upper())
            self.assertEqual(pf_prof["config_filename"], spec["config"])
            pbs_text = (pkg_dir / job["pbs"]).read_text(encoding="utf-8")
            self.assertIn("--config", pbs_text)
            self.assertIn(spec["config"], pbs_text)


if __name__ == "__main__":
    unittest.main()
