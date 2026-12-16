"""Targeted regression tests RC03R2-T01 through RC03R2-T12 against RC03 V4 R3 & coordinated candidates."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
CAND_DIR = HERE / "controller_closure_candidate"


def load_module_from(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256_upper(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


class TestRC03R3BindingClosure(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summary = json.loads((CAND_DIR / "COORDINATED_BINDING_CLOSURE_SUMMARY.json").read_text(encoding="utf-8"))
        cls.rc03 = cls.summary["rc03_v4_r3"]

    def _build_shadow_root(self, tmp: Path) -> tuple[Path, object, object]:
        rdir = tmp / "models/pandey_kumar_mode1/333_rc03v4_stage1_hold_dc_v2"
        rdir.mkdir(parents=True, exist_ok=True)
        src_rdir = REPO_ROOT / "models/pandey_kumar_mode1/333_rc03v4_stage1_hold_dc_v2"
        for fn in (
            "PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp",
            "f42_mixed_uel_restart_aware_rc03_v4.for",
            "f42_mixed_uel_restart_aware_rc03_v4_r3.for",
            "job_notifications.sh",
            "submit_M1_RC03V4_S1_HOLD_DC.pbs",
            "submit_M1_RC03V4_S1_HOLD_DC_R3.pbs",
            "STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V5.json",
        ):
            shutil.copy2(src_rdir / fn, rdir / fn)

        hpc = tmp / "scripts/hpc"
        hpc.mkdir(parents=True, exist_ok=True)
        for fn in ("mode1_execution_gate.py", "rc03v4_stage1_trust_root.py", "preflight_package49_authorization.py", "Submit-Mode1Batch.ps1"):
            shutil.copy2(CAND_DIR / fn, hpc / fn)

        coord = tmp / "project_coordination"
        coord.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / "project_coordination/MODE1_EXECUTION_LEDGER.json", coord / "MODE1_EXECUTION_LEDGER.json")
        shutil.copy2(REPO_ROOT / "project_coordination/MODE1_BATCH_SUBMISSIONS.json", coord / "MODE1_BATCH_SUBMISSIONS.json")

        gate = load_module_from(hpc / "mode1_execution_gate.py", f"gate_rc03_{abs(hash(str(tmp)))}")
        gate.ROOT = tmp
        return tmp, gate, gate.rc03v4

    def test_t01_to_t05_fortran_bounds_ordering_and_reproducible_anchor(self) -> None:
        r3_path = REPO_ROOT / "models/pandey_kumar_mode1/333_rc03v4_stage1_hold_dc_v2/f42_mixed_uel_restart_aware_rc03_v4_r3.for"
        raw = r3_path.read_bytes()
        text = raw.decode("utf-8")
        self.assertEqual(sha256_upper(raw), self.rc03["uel_sha256"])

        # Recompute content anchor independently
        pat = re.compile(r"(A6_UEL_ANCHOR\s*=\s*')([0-9A-Fa-f]{32})('//\s*\n\s*1\s*')([0-9A-Fa-f]{32})(')", re.MULTILINE)
        zeroed = pat.sub(r"\g<1>" + ("0" * 32) + r"\g<3>" + ("0" * 32) + r"\g<5>", text)
        self.assertEqual(sha256_upper(zeroed.encode("utf-8")), self.rc03["uel_anchor_sha256"])

        # T01-T04: Verify IRCPT_PRESENT orders GETOUTDIR + L_OUTDIR guard BEFORE FNAME slice, uses INQUIRE, and callers refuse .NE. 0
        m = re.search(r"INTEGER FUNCTION IRCPT_PRESENT\([^)]*\)(.*?)\n      END\b", text, re.DOTALL)
        self.assertIsNotNone(m)
        body = m.group(1)
        idx_init = body.index("IRCPT_PRESENT = -1")
        idx_get = body.index("CALL GETOUTDIR(OUTDIR_STR, L_OUTDIR)")
        idx_guard = body.index("IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) RETURN")
        idx_slice = body.index("OUTDIR_STR(1:L_OUTDIR)")
        idx_inq = body.index("INQUIRE(FILE=TRIM(FNAME), EXIST=LEXIST, IOSTAT=IOS)")
        self.assertLess(idx_init, idx_get)
        self.assertLess(idx_get, idx_guard)
        self.assertLess(idx_guard, idx_slice)
        self.assertLess(idx_slice, idx_inq)
        self.assertNotIn("OPEN(", body)
        self.assertEqual(text.count("IF (IRCPT_PRESENT(0) .NE. 0) THEN"), 2)

        # Verify EXP_V4 has the identical ordered guard & tri-state probe
        exp4 = (REPO_ROOT / "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v4.for").read_text(encoding="utf-8")
        self.assertIn("IF (L_OUTDIR .LE. 0 .OR. L_OUTDIR .GT. 480) RETURN\n      FNAME = TRIM(OUTDIR_STR(1:L_OUTDIR))", exp4)

    def test_t06_t08_t09_t12_r3_contract_closure_and_once_only(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp, gate, tr = self._build_shadow_root(Path(td))
            man_path = tmp / self.rc03["manifest_path"]
            batch, key, files = gate.validate_manifest(man_path, root=tmp)
            self.assertEqual(key.upper(), self.rc03["manifest_sha256"])

            from datetime import datetime, timezone
            proof = {
                "active_job_count": 0,
                "adapter_contract": tr.RC03V4_STAGE1_ADAPTER,
                "passed": True,
                "pbs_email_verified": True,
                "telegram_verified": True,
                "candidate_manifest_sha256": key,
                "batch_spec_sha256": gate.digest(json.dumps(batch, sort_keys=True, separators=(",", ":")).encode()),
                "checked_at": datetime.now(timezone.utc).isoformat(),
                "file_hashes": files,
                "rc03v4_stage1_binding": tr.stage1_preflight_binding_expected(self.rc03["contract_id"]),
                "datachecks": {
                    self.rc03["job_id"]: {
                        "status": "RC03V4_STAGE1_READY",
                        "job_kind": "DATACHECK",
                        "input_sha256": files["PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp"],
                        "dat_sha256": None,
                        "rc03v4_stage1_binding": tr.stage1_preflight_binding_expected(self.rc03["contract_id"]),
                    }
                },
            }
            gate.prepare({"manifest_path": str(man_path), "preflight": proof}, root=tmp)
            res_id = gate.reserve(batch["jobs"][0]["command"], root=tmp)

            # T06: emit_contract_files + verify_stage1_staged_package pass with out-of-band ledger digest
            emit_dir = tmp / "emit_stage"
            emitted = tr.emit_contract_files(man_path, res_id, emit_dir, tmp)
            self.assertTrue(emitted["ok"])
            self.assertEqual(emitted["auth_id"], "A6Q-V4-AUTHORIZATION-R3-0001")
            for fn in tr.CONTRACT_FILES:
                shutil.copy2(emit_dir / fn, man_path.parent / fn)
            led_data = json.loads((tmp / "project_coordination/MODE1_EXECUTION_LEDGER.json").read_text(encoding="utf-8"))
            t_ledger = tr.TrustRootLedger.from_gate_ledger_data(led_data, create=False)
            oob = t_ledger.digest()
            ok, reasons = tr.verify_stage1_staged_package(
                man_path, man_path.parent,
                ledger_section=led_data[tr.TRUST_ROOT_SECTION_KEY],
                out_of_band_digest=oob, claimed_digest=oob,
            )
            self.assertTrue(ok, reasons)

            # T08: Historical A6Q-V4-AUTHORIZATION-0001 record & txn are completely preserved
            ids = [r["auth_id"] for r in led_data[tr.TRUST_ROOT_SECTION_KEY]["records"]]
            self.assertIn("A6Q-V4-AUTHORIZATION-0001", ids)
            self.assertIn("A6Q-V4-AUTHORIZATION-R3-0001", ids)

            # T09: Second corrective reservation fails closed
            with self.assertRaises(ValueError):
                gate.reserve(batch["jobs"][0]["command"], root=tmp)

    def test_t07_consumed_original_1429020_cannot_resubmit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp, gate, tr = self._build_shadow_root(Path(td))
            led = json.loads((tmp / "project_coordination/MODE1_EXECUTION_LEDGER.json").read_text(encoding="utf-8"))
            # Even with original V1 attempt contract, assert_no_prior_stage1_attempt blocks re-issuance
            orig_batch = {"stage1_qualification_contract": tr.RC03V4_STAGE1_CONTRACT_ID}
            with self.assertRaises(ValueError):
                tr.assert_no_prior_stage1_attempt(led, batch=orig_batch)

    def test_t10_physical_solve_restart_and_stages_2_to_4_refused(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp, _, tr = self._build_shadow_root(Path(td))
            bad_pbs = (tmp / self.rc03["pbs_path"]).read_text(encoding="utf-8").replace("datacheck interactive", "interactive")
            profile = tr.resolve_stage1_profile(self.rc03["contract_id"])
            with self.assertRaises(ValueError):
                tr.verify_stage1_pbs_contract(bad_pbs, profile=profile)
            led = json.loads((tmp / "project_coordination/MODE1_EXECUTION_LEDGER.json").read_text(encoding="utf-8"))
            t_ledger = tr.TrustRootLedger.from_gate_ledger_data(led, create=False)
            oob = t_ledger.digest()
            for stage in (2, 3, 4):
                bundle = tr.make_bundle(stage, "A6Q-V4-ATTEMPT-R3-0001", "A6Q-V4-AUTHORIZATION-R3-0001")
                ok, reasons = tr.validate_bundle(bundle, t_ledger, oob, oob, allowed_stages=(1,))
                self.assertFalse(ok)
                self.assertTrue(any("stage %d" % stage in r for r in reasons), reasons)

    def test_t11_preflight_parity_and_protected_routes_intact(self) -> None:
        pf = load_module_from(CAND_DIR / "preflight_package49_authorization.py", "pf_rc03_check")
        gate = load_module_from(CAND_DIR / "mode1_execution_gate.py", "gate_rc03_check")
        self.assertEqual(pf.CASE3_STANDALONE_SOLVE_PINS["C07"]["verifier_sha256"], "D0F757A85F1666C2CD9EF0FE7CFF3EEDD5F5D722288440FEC2CF561B6A8C77D0")
        self.assertEqual(pf.RC03V4_R3_UEL_SHA, self.rc03["uel_sha256"])
        self.assertEqual(gate.FROZEN_UEL.upper(), "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6")
        man_dir = (REPO_ROOT / self.rc03["manifest_path"]).parent
        man = json.loads((REPO_ROOT / self.rc03["manifest_path"]).read_text(encoding="utf-8"))
        for fname, digest in man["files"].items():
            fp = man_dir / fname
            self.assertTrue(fp.is_file(), f"Missing controller-facing staged file: {fp}")
            self.assertEqual(hashlib.sha256(fp.read_bytes()).hexdigest().lower(), digest.lower())


if __name__ == "__main__":
    unittest.main()
