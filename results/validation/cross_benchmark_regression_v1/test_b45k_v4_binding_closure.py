"""Targeted regression tests B45KV4-T01..T10 + B45KV6 BLOCK-01..03 / GAP-04..05 negative tests."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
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


def sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


class TestB45KV4BindingClosure(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summary = json.loads((CAND_DIR / "COORDINATED_BINDING_CLOSURE_SUMMARY.json").read_text(encoding="utf-8"))
        cls.b45k = cls.summary["b45k_v6"]

    def _build_shadow_root(
        self,
        tmp: Path,
        include_review: bool = True,
        mutate_review=None,
        mutate_outer=None,
        bare_inner: bool = False,
    ) -> tuple[Path, object, object]:
        bdir = tmp / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep"
        bdir.mkdir(parents=True, exist_ok=True)
        src_bdir = REPO_ROOT / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep"
        for fn in (
            "PK_C3_B45K_RIKS.inp",
            "f42_mixed_uel.for",
            "job_notifications.sh",
            "n2_execution_guard.py",
            "case3_standalone_solve_binding_v5.py",
            "case3_standalone_solve_binding_v4.py",
            "case3_standalone_solve_binding.py",
            "B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json",
            "DC_OUTCOME.json",
            "DC_ATTEMPT_LOCAL_VERIFICATION.json",
            "DC_SUBMISSION_RECEIPT.json",
            "submit_C3_B45K_RIKS_SOLVE_V6.pbs",
            "submit_C3_B45K_RIKS_SOLVE_V5.pbs",
            "submit_C3_B45K_RIKS_SOLVE_V4.pbs",
            "submit_C3_B45K_RIKS_SOLVE.pbs",
            "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V3.json",
            "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V4.json",
            "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json",
            "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json",
        ):
            shutil.copy2(src_bdir / fn, bdir / fn)

        hpc = tmp / "scripts/hpc"
        hpc.mkdir(parents=True, exist_ok=True)
        for fn in ("mode1_execution_gate.py", "rc03v4_stage1_trust_root.py", "preflight_package49_authorization.py", "Submit-Mode1Batch.ps1"):
            shutil.copy2(CAND_DIR / fn, hpc / fn)

        coord = tmp / "project_coordination"
        (coord / "standalone_solve_fixtures").mkdir(parents=True, exist_ok=True)
        (coord / "bridge_thesis_review").mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / "project_coordination/MODE1_EXECUTION_LEDGER.json", coord / "MODE1_EXECUTION_LEDGER.json")
        shutil.copy2(REPO_ROOT / "project_coordination/MODE1_BATCH_SUBMISSIONS.json", coord / "MODE1_BATCH_SUBMISSIONS.json")
        shutil.copy2(
            REPO_ROOT / "project_coordination/standalone_solve_fixtures/B45K_V6_STANDALONE_SOLVE_SCIENTIFIC_REVIEW.json",
            coord / "standalone_solve_fixtures/B45K_V6_STANDALONE_SOLVE_SCIENTIFIC_REVIEW.json",
        )
        for rev_fn in (
            "HND-C22R-B45KOUT-20261215-001.validated-response.json",
            "HND-C22R-C07B45K-20261215-001.validated-response.json",
        ):
            rp = REPO_ROOT / "project_coordination/bridge_thesis_review" / rev_fn
            if rp.is_file():
                shutil.copy2(rp, coord / "bridge_thesis_review" / rev_fn)

        if include_review:
            inner = {
                "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
                "correlation_id": "HND-C22R-B45KV6-20261216-001",
                "task_id": "METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1",
                "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
                "master_goal_status": "OPEN",
                "decision": "APPROVE",
                "execution_authorization": {
                    "operation_id": "B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY",
                    "manifest_sha256": self.b45k["manifest_sha256"],
                    "pbs_sha256": self.b45k["pbs_sha256"],
                    "verifier_sha256": self.b45k["verifier_sha256"],
                    "max_new_pbs_submissions": 1,
                    "automatic_retries": 0,
                },
            }
            if mutate_review is not None:
                mutate_review(inner)
            rev_file = coord / "bridge_thesis_review/HND-C22R-B45KV6-20261216-001.validated-response.json"
            if bare_inner:
                rev_file.write_text(json.dumps(inner, indent=2), encoding="utf-8")
            else:
                wrapper = {
                    "bridge_handoff_id": "HND-C22R-B45KV6-20261216-001",
                    "status": "OK",
                    "copied_at": "2026-12-16T08:40:00Z",
                    "response": "```json\n" + json.dumps(inner, indent=2) + "\n```",
                }
                if mutate_outer is not None:
                    mutate_outer(wrapper)
                rev_file.write_text(json.dumps(wrapper, indent=2), encoding="utf-8")

        gate = load_module_from(hpc / "mode1_execution_gate.py", f"gate_b45k_{abs(hash(str(tmp)))}")
        gate.ROOT = tmp
        ver = load_module_from(bdir / "case3_standalone_solve_binding_v5.py", f"ver_b45k_{abs(hash(str(tmp)))}")
        return tmp, gate, ver

    def _fake_preflight_proof(self, tmp: Path, gate) -> dict:
        v6_man = tmp / self.b45k["manifest_path"]
        batch, key, files = gate.validate_manifest(v6_man, root=tmp)
        from datetime import datetime, timezone
        return {
            "active_job_count": 0,
            "adapter_contract": "mode1-qualified-batch-v2",
            "passed": True,
            "pbs_email_verified": True,
            "telegram_verified": True,
            "candidate_manifest_sha256": key,
            "batch_spec_sha256": gate.digest(json.dumps(batch, sort_keys=True, separators=(",", ":")).encode()),
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "file_hashes": files,
            "datachecks": {
                "C3_B45K_RIKS_SOLVE_V4": {
                    "status": "EXTERNAL_PREDECESSOR_ACCEPTED",
                    "external_predecessor": True,
                    "input_sha256": files["PK_C3_B45K_RIKS.inp"],
                    "dat_sha256": "f45e42bb8b8c2cf6f5942e135c1ddf3f42080ed072e3b898c590de7daa286b3b",
                    "receipt_sha256": "4D204188DA6FF44F1A7EDC0AE11C9542CFE2336AE5D8F9C9C6A40BB6A8FADA4E",
                    "receipt_reservation_id": "RES-C3B45K-RIKS-DC-B3E249",
                    "receipt_pbs_job_id": "1428728.mmaster02",
                }
            },
        }

    def test_t01_t03_t04_t07_v6_passes_gate_reserve_and_verifier(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp, gate, ver = self._build_shadow_root(Path(td), include_review=True)
            v6_man = tmp / self.b45k["manifest_path"]
            batch, key, _ = gate.validate_manifest(v6_man, root=tmp)
            self.assertEqual(key.upper(), self.b45k["manifest_sha256"])
            proof = self._fake_preflight_proof(tmp, gate)
            prepared_key = gate.prepare({"manifest_path": str(v6_man), "preflight": proof}, root=tmp)
            self.assertEqual(prepared_key, key)
            cmd = batch["jobs"][0]["command"]
            res_id = gate.reserve(cmd, root=tmp)
            self.assertTrue(res_id.startswith("RES-M1C3-N2-"))

            bdir = v6_man.parent
            bind_obj = {
                "standalone_contract": "CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1",
                "job_id": "C3_B45K_RIKS_SOLVE_V4",
                "solve_reservation_id": res_id,
                "manifest_sha256": self.b45k["manifest_sha256"],
                "inp_sha256": "B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9",
                "uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
                "external_predecessor_pbs_job_id": "1428728.mmaster02",
                "external_predecessor_reservation": "RES-C3B45K-RIKS-DC-B3E249",
                "external_predecessor_controller_reservation": "RES-M1C3-N2-7FC4768112A3-C3_B45K_RIKS_DC",
                "external_predecessor_executed_manifest": "7FC47681",
                "external_predecessor_receipt_sha256": "4D204188DA6FF44F1A7EDC0AE11C9542CFE2336AE5D8F9C9C6A40BB6A8FADA4E",
                "external_predecessor_outcome_sha256": "27F3999575E618B0754D67EBD881835437B8A82C71F7E43CCAAEB8F799AF802C",
                "external_predecessor_attempt_verification_sha256": "1AF7C7F879DE983FA684C8FB389AA4A859BEA743B18FDD0896CDBBDAE850D338",
                "external_predecessor_submission_receipt_sha256": "A2BD7553AC337C1FA5EBFB20731CEBE265B4DD773895A91AEBC953792E576997",
                "expected_scientific_review_sha256": self.b45k["scientific_review_sha256"],
                "authorization_correlation_id": "HND-C22R-B45KV6-20261216-001",
                "allowance_id": self.b45k["allowance_id"],
            }
            bind_p = bdir / "M1_MC_C3_SOLVE_BINDING.json"
            bind_p.write_text(json.dumps(bind_obj), encoding="utf-8")
            res = ver.verify(
                str(bdir), str(v6_man), str(bind_p),
                str(bdir / "PK_C3_B45K_RIKS.inp"), str(bdir / "f42_mixed_uel.for"),
                str(tmp / self.b45k["scientific_review_path"]),
                str(bdir / "B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json"),
                str(bdir / "DC_OUTCOME.json"),
                str(bdir / "DC_ATTEMPT_LOCAL_VERIFICATION.json"),
                str(bdir / "DC_SUBMISSION_RECEIPT.json"),
            )
            self.assertTrue(res["ok"], res["reasons"])
            self.assertEqual(res["verifier_sha256"], self.b45k["verifier_sha256"])

            # Duplicate allowance consumption must fail while historical V3 remains intact
            with self.assertRaises(ValueError):
                gate.reserve(cmd, root=tmp)
            led = json.loads((tmp / "project_coordination/MODE1_EXECUTION_LEDGER.json").read_text(encoding="utf-8"))
            self.assertEqual(led["allowances"]["B45K_FORWARD_SOLVE_CONDITIONAL_HND-C22R-B45KOUT-20261215-001"]["count"], 1)
            self.assertEqual(led["allowances"][self.b45k["allowance_id"]]["count"], 1)

    def test_block01_mandatory_exact_hashes_and_no_aliases(self) -> None:
        bad_cases = [
            ("missing_pbs", lambda r: r["execution_authorization"].pop("pbs_sha256")),
            ("empty_pbs", lambda r: r["execution_authorization"].__setitem__("pbs_sha256", "")),
            ("wrong_pbs", lambda r: r["execution_authorization"].__setitem__("pbs_sha256", "0" * 64)),
            ("short_pbs", lambda r: r["execution_authorization"].__setitem__("pbs_sha256", "ABCD")),
            ("missing_verifier", lambda r: r["execution_authorization"].pop("verifier_sha256")),
            ("empty_verifier", lambda r: r["execution_authorization"].__setitem__("verifier_sha256", "")),
            ("wrong_verifier", lambda r: r["execution_authorization"].__setitem__("verifier_sha256", "1" * 64)),
            ("missing_manifest", lambda r: r["execution_authorization"].pop("manifest_sha256")),
            ("empty_manifest", lambda r: r["execution_authorization"].__setitem__("manifest_sha256", "")),
            ("wrong_manifest", lambda r: r["execution_authorization"].__setitem__("manifest_sha256", "2" * 64)),
            (
                "alias_only_approved_manifest_sha256",
                lambda r: (
                    r["execution_authorization"].__setitem__("approved_manifest_sha256", r["execution_authorization"].pop("manifest_sha256"))
                ),
            ),
            ("bool_max_subs", lambda r: r["execution_authorization"].__setitem__("max_new_pbs_submissions", True)),
            ("nonzero_retries", lambda r: r["execution_authorization"].__setitem__("automatic_retries", 1)),
        ]
        for label, mut in bad_cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as td:
                tmp, gate, _ = self._build_shadow_root(Path(td), include_review=True, mutate_review=mut)
                with self.assertRaises(ValueError, msg=f"{label} should have failed"):
                    gate.validate_manifest(tmp / self.b45k["manifest_path"], root=tmp)

    def test_block02_outer_transport_wrapper_provenance(self) -> None:
        outer_cases = [
            ("missing_status", lambda w: w.pop("status")),
            ("error_status", lambda w: w.__setitem__("status", "ERROR")),
            ("wrong_handoff_id", lambda w: w.__setitem__("bridge_handoff_id", "HND-C22R-B45KV5-20261216-001")),
            ("missing_copied_at", lambda w: w.pop("copied_at")),
            ("stale_copied_at", lambda w: w.__setitem__("copied_at", "2025-12-01T00:00:00Z")),
            ("naive_copied_at", lambda w: w.__setitem__("copied_at", "2026-12-16T08:40:00")),
        ]
        for label, mut in outer_cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as td:
                tmp, gate, _ = self._build_shadow_root(Path(td), include_review=True, mutate_outer=mut)
                with self.assertRaises(ValueError, msg=f"{label} should have failed"):
                    gate.validate_manifest(tmp / self.b45k["manifest_path"], root=tmp)

        with self.subTest(case="bare_inner_json"), tempfile.TemporaryDirectory() as td:
            tmp, gate, _ = self._build_shadow_root(Path(td), include_review=True, bare_inner=True)
            with self.assertRaises(ValueError):
                gate.validate_manifest(tmp / self.b45k["manifest_path"], root=tmp)

        with self.subTest(case="synthetic_flag_rejected"), tempfile.TemporaryDirectory() as td:
            tmp, gate, _ = self._build_shadow_root(
                Path(td), include_review=True, mutate_review=lambda r: r.__setitem__("synthetic_test", True)
            )
            with self.assertRaises(ValueError):
                gate.validate_manifest(tmp / self.b45k["manifest_path"], root=tmp)

    def test_block03_alternate_manifest_substitution_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp, gate, _ = self._build_shadow_root(Path(td), include_review=True)
            bdir = tmp / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep"
            alt_man = bdir / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_ALT.json"
            shutil.copy2(bdir / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json", alt_man)
            # Even when canonical V6 manifest on disk matches approval, validating an alternate path must fail
            with self.assertRaises(ValueError):
                gate.validate_manifest(alt_man, root=tmp)
            # Direct verify_decision_a_record call without manifest_path must fail closed
            batch = json.loads((bdir / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json").read_text(encoding="utf-8"))
            with self.assertRaises(ValueError):
                gate.verify_decision_a_record(batch, gate.CASE3_STANDALONE_SOLVE_PINS["B45K_V6"], root=tmp)

    def test_gap05_v6_scientific_review_provenance_clarified(self) -> None:
        rev6 = json.loads((REPO_ROOT / self.b45k["scientific_review_path"]).read_text(encoding="utf-8"))
        self.assertEqual(rev6["batch_manifest_sha256"], self.b45k["manifest_sha256_lower"])
        self.assertEqual(rev6["authorization_correlation_id"], "HND-C22R-B45KV6-20261216-001")
        self.assertEqual(rev6["predecessor_verification_correlation_id"], "HND-C22R-B45KOUT-20261215-001")
        trace = rev6["field_level_source_trace"]
        self.assertIn("C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json", trace["batch_manifest_sha256"])
        self.assertIn("HND-C22R-B45KV6-20261216-001", trace["authorization_correlation_id"])
        self.assertNotEqual(sha256_upper(REPO_ROOT / "project_coordination/standalone_solve_fixtures/B45K_V5_STANDALONE_SOLVE_SCIENTIFIC_REVIEW.json"), "0" * 64)

    def test_t02_consumed_v3_cannot_authorize_v3_or_v6(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp, gate, _ = self._build_shadow_root(Path(td), include_review=True)
            v3_man = tmp / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V3.json"
            batch, key, files = gate.validate_manifest(v3_man, root=tmp)
            err = gate.dependency_error(batch, key, batch["jobs"][0], root=tmp, proof={
                "datachecks": {"C3_B45K_RIKS_SOLVE": {
                    "status": "EXTERNAL_PREDECESSOR_ACCEPTED", "external_predecessor": True,
                    "input_sha256": files["PK_C3_B45K_RIKS.inp"],
                    "dat_sha256": "f45e42bb8b8c2cf6f5942e135c1ddf3f42080ed072e3b898c590de7daa286b3b",
                    "receipt_sha256": "4D204188DA6FF44F1A7EDC0AE11C9542CFE2336AE5D8F9C9C6A40BB6A8FADA4E",
                    "receipt_reservation_id": "RES-C3B45K-RIKS-DC-B3E249",
                    "receipt_pbs_job_id": "1428728.mmaster02",
                }}, "file_hashes": files
            })
            self.assertIsNotNone(err)
            self.assertIn("already consumed", err.lower())
            with tempfile.TemporaryDirectory() as td2:
                tmp2, gate2, _ = self._build_shadow_root(Path(td2), include_review=False)
                with self.assertRaises(ValueError):
                    gate2.validate_manifest(tmp2 / self.b45k["manifest_path"], root=tmp2)

    def test_t05_t07_tampered_inputs_and_predecessor_refused(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp, gate, _ = self._build_shadow_root(Path(td), include_review=True)
            bdir = tmp / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep"
            (bdir / "case3_standalone_solve_binding_v5.py").write_text("# tampered\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                gate.validate_manifest(bdir / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json", root=tmp)

        with tempfile.TemporaryDirectory() as td2:
            tmp2, gate2, _ = self._build_shadow_root(Path(td2), include_review=True)
            bdir2 = tmp2 / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep"
            vpath = bdir2 / "DC_ATTEMPT_LOCAL_VERIFICATION.json"
            vobj = json.loads(vpath.read_text(encoding="utf-8"))
            vobj["correlation"] = "WRONG_CORR"
            vpath.write_text(json.dumps(vobj), encoding="utf-8")
            with self.assertRaises(ValueError):
                gate2._verify_b45k_predecessor_evidence(
                    bdir2 / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json",
                    gate2.CASE3_STANDALONE_SOLVE_PINS["B45K_V6"],
                    json.loads((bdir2 / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json").read_text())["jobs"][0],
                )

    def test_t08_c07_and_historical_artifacts_unchanged(self) -> None:
        self.assertEqual(
            sha256_upper(REPO_ROOT / "results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/deployable/case3_standalone_solve_binding.py"),
            "D0F757A85F1666C2CD9EF0FE7CFF3EEDD5F5D722288440FEC2CF561B6A8C77D0",
        )
        self.assertEqual(
            sha256_upper(REPO_ROOT / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json"),
            "BAFB7A2504692AF1452932FFC407767334F249274264878D4F912ACA8D98E660",
        )
        self.assertEqual(
            sha256_upper(REPO_ROOT / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/submit_C3_B45K_RIKS_SOLVE_V5.pbs"),
            "94E303067A44E1BA0A311F100BD781725D8405107B87E79CB7F2370F97FA3B3D",
        )
        gate_cand = load_module_from(CAND_DIR / "mode1_execution_gate.py", "gate_c07_check")
        self.assertEqual(gate_cand.CASE3_STANDALONE_SOLVE_PINS["C07"]["verifier_file"], "case3_standalone_solve_binding.py")
        self.assertEqual(gate_cand.CASE3_STANDALONE_SOLVE_PINS["C07"]["verifier_sha256"], "D0F757A85F1666C2CD9EF0FE7CFF3EEDD5F5D722288440FEC2CF561B6A8C77D0")
        self.assertEqual(gate_cand.CASE3_STANDALONE_SOLVE_PINS["B45K"]["pbs_file"], "submit_C3_B45K_RIKS_SOLVE.pbs")

    def test_t09_pbs_workdir_and_sta_path_consistent(self) -> None:
        pbs_txt = (REPO_ROOT / self.b45k["pbs_path"]).read_text(encoding="utf-8")
        self.assertIn("--work-dir \"${STAGE_DIR}\"", pbs_txt)
        self.assertIn("--sta-path \"${STAGE_DIR}/C3_B45K_RIKS_SOLVE.sta\"", pbs_txt)
        self.assertIn("#PBS -N C3_B45K_RIKS_SOLVE_V4", pbs_txt)
        self.assertIn("case3_standalone_solve_binding_v5.py", pbs_txt)
        self.assertNotIn("--sta-path \"${ATTEMPT_DIR}/", pbs_txt)

    def test_t10_actual_1428866_sta_replay(self) -> None:
        sta_path = REPO_ROOT / "results/validation/case3_orchestration/agent4_b45k/1428866_C3_B45K_RIKS_SOLVE.sta"
        self.assertTrue(sta_path.is_file())
        accepted = set()
        last_step_inc = None
        for line in sta_path.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = line.split()
            if len(parts) >= 9 and parts[0].isdigit() and parts[1].isdigit() and not parts[2].endswith("U"):
                accepted.add((int(parts[0]), int(parts[1])))
                last_step_inc = (int(parts[0]), int(parts[1]))
        self.assertEqual(len(accepted), 534)
        self.assertEqual(last_step_inc, (2, 472))

    def test_t11_preflight_line841_accepts_historical_predecessor_correlation(self) -> None:
        pf = load_module_from(CAND_DIR / "preflight_package49_authorization.py", "pf_b45k_v6_check")
        pin = pf.CASE3_STANDALONE_SOLVE_PINS["B45K_V6"]
        self.assertEqual(pin["predecessor_verification_correlation_id"], "HND-C22R-B45KOUT-20261215-001")
        pf_txt = (CAND_DIR / "preflight_package49_authorization.py").read_text(encoding="utf-8")
        self.assertIn("standalone_pin.get('predecessor_verification_correlation_id', standalone_pin['authorization_correlation_id'])", pf_txt)
        vobj = json.loads(
            (REPO_ROOT / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/DC_ATTEMPT_LOCAL_VERIFICATION.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            str(vobj.get("correlation") or ""),
            pin.get("predecessor_verification_correlation_id", pin["authorization_correlation_id"]),
        )


if __name__ == "__main__":
    unittest.main()
