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
        "config": "case1_v1.json",
        "pkg": "P0_case1_singlejob_v1_entryq",
        "manifest": "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V1_MANIFEST.json",
        "contract": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V1",
        "bundle": "AUTODRV_C1_BUNDLE.tar.gz",
        "recorded_final_u2": 0.009734,
    },
    "case4": {
        "config": "case4_v1.json",
        "pkg": "P2_case4_singlejob_v1_entryq",
        "manifest": "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V1_MANIFEST.json",
        "contract": "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V1",
        "bundle": "AUTODRV_C4_BUNDLE.tar.gz",
        "recorded_final_u2": 0.0125,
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
            self.assertEqual(v1_disk["cycle"]["refinement"], base["cycle"]["refinement"])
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
