"""Targeted regression tests B45KV4-T01 through B45KV4-T10 against coordinated candidates."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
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
        cls.b45k = cls.summary["b45k_v5"]

    def _build_shadow_root(self, tmp: Path, include_review: bool = True, mutate_review=None) -> tuple[Path, object, object]:
        # Copy minimal tree needed by candidate controller without touching live ledger
        bdir = tmp / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep"
        bdir.mkdir(parents=True, exist_ok=True)
        src_bdir = REPO_ROOT / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep"
        for fn in (
            "PK_C3_B45K_RIKS.inp",
            "f42_mixed_uel.for",
            "job_notifications.sh",
            "n2_execution_guard.py",
            "case3_standalone_solve_binding_v4.py",
            "case3_standalone_solve_binding.py",
            "B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json",
            "DC_OUTCOME.json",
            "DC_ATTEMPT_LOCAL_VERIFICATION.json",
            "DC_SUBMISSION_RECEIPT.json",
            "submit_C3_B45K_RIKS_SOLVE_V5.pbs",
            "submit_C3_B45K_RIKS_SOLVE_V4.pbs",
            "submit_C3_B45K_RIKS_SOLVE.pbs",
            "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V3.json",
            "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V4.json",
            "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json",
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
            REPO_ROOT / "project_coordination/standalone_solve_fixtures/B45K_V5_STANDALONE_SOLVE_SCIENTIFIC_REVIEW.json",
            coord / "standalone_solve_fixtures/B45K_V5_STANDALONE_SOLVE_SCIENTIFIC_REVIEW.json",
        )
        # Preserve original historical reviews needed for C07 / legacy B45K checks (T08)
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
                "correlation_id": "HND-C22R-B45KV5-20261216-001",
                "decision": "APPROVE",
                "execution_authorization": {
                    "operation_id": "B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY",
                    "authorization_type": "CONDITIONAL_SINGLE_EXECUTION",
                    "manifest_sha256": self.b45k["manifest_sha256"],
                    "pbs_sha256": self.b45k["pbs_sha256"],
                    "verifier_sha256": self.b45k["verifier_sha256"],
                    "max_new_pbs_submissions": 1,
                    "automatic_retries": 0,
                },
            }
            if mutate_review is not None:
                mutate_review(inner)
            wrapper = {
                "bridge_handoff_id": "HND-C22R-B45KV5-20261216-001",
                "status": "OK",
                "response": "```json\n" + json.dumps(inner, indent=2) + "\n```",
            }
            (coord / "bridge_thesis_review/HND-C22R-B45KV5-20261216-001.validated-response.json").write_text(
                json.dumps(wrapper, indent=2), encoding="utf-8"
            )

        gate = load_module_from(hpc / "mode1_execution_gate.py", f"gate_b45k_{abs(hash(str(tmp)))}")
        gate.ROOT = tmp
        ver = load_module_from(bdir / "case3_standalone_solve_binding_v4.py", f"ver_b45k_{abs(hash(str(tmp)))}")
        return tmp, gate, ver

    def _fake_preflight_proof(self, tmp: Path, gate) -> dict:
        v5_man = tmp / self.b45k["manifest_path"]
        batch, key, files = gate.validate_manifest(v5_man, root=tmp)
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

    def test_t01_t03_t04_t07_v5_passes_gate_reserve_and_verifier(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp, gate, ver = self._build_shadow_root(Path(td), include_review=True)
            v5_man = tmp / self.b45k["manifest_path"]
            batch, key, files = gate.validate_manifest(v5_man, root=tmp)
            self.assertEqual(key.upper(), self.b45k["manifest_sha256"])
            proof = self._fake_preflight_proof(tmp, gate)
            prepared_key = gate.prepare({"manifest_path": str(v5_man), "preflight": proof}, root=tmp)
            self.assertEqual(prepared_key, key)
            cmd = batch["jobs"][0]["command"]
            res_id = gate.reserve(cmd, root=tmp)
            self.assertTrue(res_id.startswith("RES-M1C3-N2-"))

            # T07 & T04: Simulate controller-deployed M1_MC_C3_SOLVE_BINDING.json and run PBS verifier V4
            bdir = v5_man.parent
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
                "authorization_correlation_id": "HND-C22R-B45KV5-20261216-001",
                "allowance_id": self.b45k["allowance_id"],
            }
            bind_p = bdir / "M1_MC_C3_SOLVE_BINDING.json"
            bind_p.write_text(json.dumps(bind_obj), encoding="utf-8")
            res = ver.verify(
                str(bdir), str(v5_man), str(bind_p),
                str(bdir / "PK_C3_B45K_RIKS.inp"), str(bdir / "f42_mixed_uel.for"),
                str(tmp / self.b45k["scientific_review_path"]),
                str(bdir / "B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json"),
                str(bdir / "DC_OUTCOME.json"),
                str(bdir / "DC_ATTEMPT_LOCAL_VERIFICATION.json"),
                str(bdir / "DC_SUBMISSION_RECEIPT.json"),
            )
            self.assertTrue(res["ok"], res["reasons"])
            self.assertEqual(res["verifier_sha256"], self.b45k["verifier_sha256"])

            # T06: Duplicate V4 reservation refuses while historical V3 accounting stays intact
            with self.assertRaises(ValueError):
                gate.reserve(cmd, root=tmp)
            led = json.loads((tmp / "project_coordination/MODE1_EXECUTION_LEDGER.json").read_text(encoding="utf-8"))
            self.assertEqual(led["allowances"]["B45K_FORWARD_SOLVE_CONDITIONAL_HND-C22R-B45KOUT-20261215-001"]["count"], 1)
            self.assertEqual(led["allowances"][self.b45k["allowance_id"]]["count"], 1)

    def test_t02_consumed_v3_cannot_authorize_v3_or_v4(self) -> None:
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
            # And V4 review missing fails closed too
            with tempfile.TemporaryDirectory() as td2:
                tmp2, gate2, _ = self._build_shadow_root(Path(td2), include_review=False)
                with self.assertRaises(ValueError):
                    gate2.validate_manifest(tmp2 / self.b45k["manifest_path"], root=tmp2)

    def test_t05_t07_tampered_inputs_and_predecessor_refused(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp, gate, _ = self._build_shadow_root(Path(td), include_review=True)
            bdir = tmp / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep"
            # Tamper verifier bytes -> validate_manifest must fail hash pin
            (bdir / "case3_standalone_solve_binding_v4.py").write_text("# tampered\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                gate.validate_manifest(bdir / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json", root=tmp)

        with tempfile.TemporaryDirectory() as td2:
            tmp2, gate2, _ = self._build_shadow_root(Path(td2), include_review=True)
            bdir2 = tmp2 / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep"
            # Tamper historical verification correlation -> dependency_error must fail
            vpath = bdir2 / "DC_ATTEMPT_LOCAL_VERIFICATION.json"
            vobj = json.loads(vpath.read_text(encoding="utf-8"))
            vobj["correlation"] = "WRONG_CORR"
            vpath.write_text(json.dumps(vobj), encoding="utf-8")
            with self.assertRaises(ValueError):
                gate2._verify_b45k_predecessor_evidence(
                    bdir2 / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json",
                    gate2.CASE3_STANDALONE_SOLVE_PINS["B45K_V4"],
                    json.loads((bdir2 / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json").read_text())["jobs"][0],
                )

    def test_t08_c07_and_original_verifier_unchanged(self) -> None:
        self.assertEqual(
            sha256_upper(REPO_ROOT / "results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/deployable/case3_standalone_solve_binding.py"),
            "D0F757A85F1666C2CD9EF0FE7CFF3EEDD5F5D722288440FEC2CF561B6A8C77D0",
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
        self.assertIn("case3_standalone_solve_binding_v4.py", pbs_txt)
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


if __name__ == "__main__":
    unittest.main()
