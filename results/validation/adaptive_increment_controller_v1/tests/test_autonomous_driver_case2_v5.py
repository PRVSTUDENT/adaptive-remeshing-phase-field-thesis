#!/usr/bin/env python3
"""Tests for the Case 2 autonomous driver V5 corridor fix, config and package."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tarfile
import types
import unittest

THIS_DIR = Path(__file__).resolve().parent
BASE_DIR = THIS_DIR.parent
REPO_ROOT = BASE_DIR.parents[2]
for _p in (str(REPO_ROOT), str(BASE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import autonomous_driver_v1 as core  # noqa: E402
import autonomous_driver_abaqus as ab  # noqa: E402

V5_DIR = REPO_ROOT / "models/pandey_kumar_mode1/336_autonomous_driver_v1/P1_case2_singlejob_v5_entryq"
TRUST_PATH = REPO_ROOT / "scripts/hpc/autonomous_driver_trust_root.py"
PREFLIGHT_PATH = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sha_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


class TestAutonomousDriverCase2V5(unittest.TestCase):
    def test_01_config_matches_v4_with_unchanged_gates(self) -> None:
        v4 = json.loads((BASE_DIR / "autonomous_driver_configs/case2_v4.json").read_text(encoding="utf-8"))
        v5 = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs/case2_v5.json")
        v5_disk = json.loads((BASE_DIR / "autonomous_driver_configs/case2_v5.json").read_text(encoding="utf-8"))
        self.assertEqual(v5["case_id"], "case2")
        self.assertEqual(v5["cycle"]["max_cycles"], 40)
        self.assertEqual(v5["cycle"]["u2_advance_mm"], 0.0003)
        self.assertEqual(v5["cycle"]["hold_gate_pct"], 5.0)
        self.assertEqual(v5["cycle"]["max_halvings"], 3)
        self.assertEqual(v5["cycle"]["severance"]["rf2_fraction_of_peak"], 0.05)
        self.assertEqual(v5_disk["cycle"]["refinement"], v4["cycle"]["refinement"])
        self.assertEqual(v5["material"], v4["material"])
        self.assertEqual(v5["geometry"], v4["geometry"])
        self.assertGreaterEqual(0.005468 + 40 * 0.0003, 0.0125)

    def test_02_corridor_y_band_independent_of_dmax_node_jump(self) -> None:
        cfg = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs/case2_v5.json")

        mesh = types.SimpleNamespace(
            nodes={1: (0.45, 0.45), 2: (0.55, 0.45), 3: (0.55, 0.55), 4: (0.45, 0.55),
                   5: (0.75, 0.65), 6: (0.65, 0.60)},
            quads={1: [1, 2, 3, 4], 2: [2, 5, 6, 3]},
            tris={},
        )
        # Same damaged-node band; only which node has max d changes.
        d_a = {1: 0.40, 2: 0.50, 3: 0.50, 4: 0.40, 5: 0.60, 6: 0.60}
        d_b = {1: 0.40, 2: 0.50, 3: 0.50, 4: 0.40, 5: 1.00, 6: 0.60}
        st_a = types.SimpleNamespace(mesh=mesh, d_node=d_a)
        st_b = types.SimpleNamespace(mesh=mesh, d_node=d_b)
        eids_a, info_a = ab.select_cavity_eids(st_a, st_a, cfg, cycle=16)
        eids_b, info_b = ab.select_cavity_eids(st_a, st_b, cfg, cycle=17)
        self.assertEqual(info_a["corridor_bounds_mm"]["y_lo"], info_b["corridor_bounds_mm"]["y_lo"])
        self.assertEqual(info_a["corridor_bounds_mm"]["y_hi"], info_b["corridor_bounds_mm"]["y_hi"])
        self.assertEqual(eids_a, eids_b)

    def test_03_bundle_and_manifest_and_active_profiles_match(self) -> None:
        cfg = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs/case2_v5.json")
        m = ab.bundle_source_manifest(cfg, REPO_ROOT)
        self.assertTrue(m["all_present"], msg=m["missing"])
        rel = "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v5.json"
        self.assertIn(rel, [e["rel"] for e in m["files"]])
        bundle = V5_DIR / "AUTODRV_C2_BUNDLE.tar.gz"
        with tarfile.open(bundle, "r:gz") as tf:
            names = set(tf.getnames())
            self.assertIn(rel, names)
            self.assertEqual(tf.extractfile(rel).read(), (REPO_ROOT / rel).read_bytes())

        manifest_path = V5_DIR / "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V5_MANIFEST.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        summary = json.loads((V5_DIR / "BUILD_SUMMARY.json").read_text(encoding="utf-8"))
        files = {}
        for name, expected in manifest["files"].items():
            actual = _sha_upper(V5_DIR / name)
            self.assertEqual(actual.lower(), expected.lower(), msg=name)
            files[name] = actual.lower()
        job = manifest["jobs"][0]
        tr = _load_module("autonomous_driver_trust_root_v5_test", TRUST_PATH)
        self.assertEqual(tr.CONTRACT_ID, "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V5")
        self.assertEqual(manifest["g0_qualification_contract"], tr.CONTRACT_ID)
        self.assertEqual(tr.PROFILE["job"], "PK_AUTODRV_C2_SINGLEJOB_EQ_V5")
        self.assertEqual(tr.PROFILE["manifest_sha256"], _sha_upper(manifest_path))
        self.assertEqual(tr.PROFILE["pbs_sha256"], summary["pbs_sha256"].upper())
        self.assertEqual(tr.PROFILE["bundle_sha256"], summary["bundle_sha256"].upper())
        self.assertEqual(tr.PROFILE["command_sha256"], summary["command_sha256"].upper())
        self.assertTrue(tr.validate_adapter_manifest(manifest, files, job, manifest_path))
        pbs_text = (V5_DIR / job["pbs"]).read_text(encoding="utf-8")
        self.assertIn("--config", pbs_text)
        self.assertIn("case2_v5.json", pbs_text)

        pf = _load_module("preflight_package49_auth_v5_test", PREFLIGHT_PATH)
        self.assertEqual(pf.AUTODRV_CONTRACT_ID, "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V5")
        self.assertEqual(pf.AUTODRV_PROFILE["job"], "PK_AUTODRV_C2_SINGLEJOB_EQ_V5")
        self.assertEqual(manifest["remote_run_dir"], pf.AUTODRV_PROFILE["run_dir"])
        self.assertEqual(_sha_upper(manifest_path), pf.AUTODRV_PROFILE["manifest_sha"])
        self.assertEqual(summary["pbs_sha256"].upper(), pf.AUTODRV_PROFILE["pbs_sha"])
        self.assertEqual(summary["bundle_sha256"].upper(), pf.AUTODRV_PROFILE["bundle_sha"])
        self.assertEqual(summary["command_sha256"].upper(), pf.AUTODRV_PROFILE["command_sha"])
        src = PREFLIGHT_PATH.read_text(encoding="utf-8")
        self.assertIn("'--config', ad_profile['config_filename']", src)
        self.assertIn("AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V5", src)
        self.assertEqual(pf.AUTODRV_PROFILES[pf.AUTODRV_CONTRACT_ID]["config_filename"], "case2_v5.json")


if __name__ == "__main__":
    unittest.main()
