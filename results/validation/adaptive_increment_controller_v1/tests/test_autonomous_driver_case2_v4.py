#!/usr/bin/env python3
"""Tests for the Case 2 autonomous driver V4 severance-continuation config and package."""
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

V4_DIR = REPO_ROOT / "models/pandey_kumar_mode1/336_autonomous_driver_v1/P1_case2_singlejob_v4_entryq"
TRUST_PATH = REPO_ROOT / "scripts/hpc/autonomous_driver_trust_root.py"
PREFLIGHT_PATH = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sha_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


class TestAutonomousDriverCase2V4(unittest.TestCase):
    def test_01_config_is_minimal_v4_extension_with_unchanged_gates(self) -> None:
        base = json.loads((BASE_DIR / "autonomous_driver_configs/case2.json").read_text(encoding="utf-8"))
        v4 = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs/case2_v4.json")
        v4_disk = json.loads((BASE_DIR / "autonomous_driver_configs/case2_v4.json").read_text(encoding="utf-8"))
        self.assertEqual(v4["case_id"], "case2")
        self.assertEqual(v4["cycle"]["max_cycles"], 40)
        self.assertEqual(v4["cycle"]["u2_advance_mm"], 0.0003)
        self.assertEqual(v4["cycle"]["hold_gate_pct"], 5.0)
        self.assertEqual(v4["cycle"]["max_halvings"], 3)
        self.assertEqual(v4["cycle"]["severance"]["rf2_fraction_of_peak"], 0.05)
        self.assertEqual(v4["material"], base["material"])
        self.assertEqual(v4["geometry"], base["geometry"])
        self.assertEqual(v4["coarse_donor"], base["coarse_donor"])
        self.assertEqual(v4_disk["cycle"]["refinement"], base["cycle"]["refinement"])
        self.assertEqual(v4_disk["cycle"]["step2_num_increments"], base["cycle"]["step2_num_increments"])
        # Projected end load at all-accepted cycles (Stage A donor cutoff u2=0.005468 mm).
        projected_end = 0.005468 + 40 * 0.0003
        self.assertGreaterEqual(projected_end, 0.0125)

    def test_02_bundle_manifest_includes_v4_config_and_archive_matches(self) -> None:
        cfg = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs/case2_v4.json")
        m = ab.bundle_source_manifest(cfg, REPO_ROOT)
        self.assertTrue(m["all_present"], msg=m["missing"])
        rel = "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v4.json"
        self.assertIn(rel, [e["rel"] for e in m["files"]])
        bundle = V4_DIR / "AUTODRV_C2_BUNDLE.tar.gz"
        with tarfile.open(bundle, "r:gz") as tf:
            names = set(tf.getnames())
            self.assertIn(rel, names)
            data = tf.extractfile(rel).read()
        self.assertEqual(data, (REPO_ROOT / rel).read_bytes())

    def test_03_manifest_files_and_trust_root_profile_match(self) -> None:
        manifest_path = V4_DIR / "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V4_MANIFEST.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        summary = json.loads((V4_DIR / "BUILD_SUMMARY.json").read_text(encoding="utf-8"))
        files = {}
        for name, expected in manifest["files"].items():
            actual = _sha_upper(V4_DIR / name)
            self.assertEqual(actual.lower(), expected.lower(), msg=name)
            files[name] = actual.lower()
        job = manifest["jobs"][0]
        tr = _load_module("autonomous_driver_trust_root_v4_test", TRUST_PATH)
        self.assertEqual(tr.CONTRACT_ID, "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V4")
        self.assertEqual(manifest["g0_qualification_contract"], tr.CONTRACT_ID)
        self.assertEqual(tr.PROFILE["job"], "PK_AUTODRV_C2_SINGLEJOB_EQ_V4")
        self.assertEqual(tr.PROFILE["manifest_sha256"], _sha_upper(manifest_path))
        self.assertEqual(tr.PROFILE["pbs_sha256"], summary["pbs_sha256"].upper())
        self.assertEqual(tr.PROFILE["bundle_sha256"], summary["bundle_sha256"].upper())
        self.assertEqual(tr.PROFILE["command_sha256"], summary["command_sha256"].upper())
        self.assertTrue(tr.validate_adapter_manifest(manifest, files, job, manifest_path))
        pbs_text = (V4_DIR / manifest["jobs"][0]["pbs"]).read_text(encoding="utf-8")
        self.assertIn("--config", pbs_text)
        self.assertIn("case2_v4.json", pbs_text)
        self.assertIn("--mode real", pbs_text)
        self.assertIn("--resume", pbs_text)

    def test_04_preflight_profile_and_pbs_directives_registered_for_v4(self) -> None:
        pf = _load_module("preflight_package49_auth_v4_test", PREFLIGHT_PATH)
        manifest_path = V4_DIR / "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V4_MANIFEST.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        summary = json.loads((V4_DIR / "BUILD_SUMMARY.json").read_text(encoding="utf-8"))
        self.assertEqual(pf.AUTODRV_CONTRACT_ID, "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V4")
        self.assertEqual(pf.AUTODRV_PROFILE["job"], "PK_AUTODRV_C2_SINGLEJOB_EQ_V4")
        self.assertEqual(manifest["remote_run_dir"], pf.AUTODRV_PROFILE["run_dir"])
        self.assertEqual(_sha_upper(manifest_path), pf.AUTODRV_PROFILE["manifest_sha"])
        self.assertEqual(summary["pbs_sha256"].upper(), pf.AUTODRV_PROFILE["pbs_sha"])
        self.assertEqual(summary["bundle_sha256"].upper(), pf.AUTODRV_PROFILE["bundle_sha"])
        self.assertEqual(summary["command_sha256"].upper(), pf.AUTODRV_PROFILE["command_sha"])
        src = PREFLIGHT_PATH.read_text(encoding="utf-8")
        self.assertIn("'--config', 'case2_v4.json'", src)
        self.assertIn("AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V4", src)


if __name__ == "__main__":
    unittest.main()
