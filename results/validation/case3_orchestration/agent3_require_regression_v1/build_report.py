"""Assemble REPORT.json + REPORT.md for the ORCH50 require()-contract correction (OFFLINE)."""
import hashlib
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]

CANDIDATE = HERE / "candidate" / "preflight_package49_authorization.py"
DIFF = HERE / "DEPLOYED_VS_CANDIDATE.diff"
SANDBOX_JSON = HERE / "sandbox" / "SANDBOX_RESULT.json"
DEPLOYED = ROOT / "scripts" / "hpc" / "preflight_package49_authorization.py"
GATE = ROOT / "scripts" / "hpc" / "mode1_execution_gate.py"


def sha256(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest().upper()


def main():
    sb = json.loads(SANDBOX_JSON.read_text(encoding="utf-8"))
    cand_sha = sha256(CANDIDATE)
    diff_sha = sha256(DIFF)
    dep_sha = sha256(DEPLOYED)
    gate_sha = sha256(GATE)
    prod_after = sb["production_after"]

    report = {
        "artifact": "agent3_require_regression_v1",
        "author": "Agent 3",
        "authorization": {
            "review_id": "HND-C22R-ORCH50-20261215-001",
            "decision": "E_CONTROLLER_REGRESSION = APPROVE_ISOLATED_OFFLINE_CORRECTION_PREPARATION_ONLY",
            "scope": "prepare a separately versioned minimal correction; NOT deploy; do not change active B45K execution artifacts",
        },
        "mode": {
            "offline_only": True,
            "pbs_submissions": 0,
            "ssh_calls": 0,
            "scheduler_commands": 0,
            "abaqus_invocations": 0,
            "bridge_or_pad_interaction": False,
            "committed": False,
        },
        "root_cause": {
            "file": "scripts/hpc/preflight_package49_authorization.py",
            "deployed_sha256": dep_sha,
            "deployed_commit": "8a06d3edb9db9b7a973e87ca8d5bc3839bc0c09d",
            "description": (
                "ORCH49's v3 standalone SOLVE controller introduced a SECOND module-level "
                "'def require(ok, reason)' (deployed line 146-148) that raises ValueError. "
                "It rebinds the module-global name 'require' and therefore shadows the original "
                "'def require(condition, message)' (line 15-17) that raises RuntimeError. "
                "Every preflight contract failure (all 136 call sites) consequently raises "
                "ValueError instead of the RuntimeError contract that Python 3.0 preflight "
                "consumers and the Package 312 tests were built against. Fail-closed behaviour "
                "is unchanged (the same condition still raises); only the exception TYPE regressed."
            ),
            "shadowed_definition": {"line": 15, "signature": "require(condition, message)", "raises": "RuntimeError"},
            "shadowing_definition": {"line": 146, "signature": "require(ok, reason)", "raises": "ValueError"},
            "failing_tests": [
                {
                    "test": "tests/unit/test_case3_package312_n2_n3_hpc.py::TestPackage312R1MethodCCase3N2N3::test_r2_datacheck_bootstrap_and_end_to_end_mocked_gate",
                    "assertion": "line 840 assertRaisesRegex(RuntimeError, 'exclusivity')",
                    "deployed_actual": "ValueError: Case 3 single-job scheduler exclusivity violated: active PBS job present",
                },
                {
                    "test": "tests/unit/test_case3_package312_n2_n3_hpc.py::TestPackage312R1MethodCCase3N2N3::test_preflight_detects_missing_runtime_manifest_and_guard",
                    "assertion": "lines 1676/1681/1688 assertRaisesRegex(RuntimeError, 'Missing staged runtime dependency' | 'Staged manifest hash mismatch')",
                    "deployed_actual": "ValueError: Missing staged runtime dependency (manifest): M1_MC_C3_N2_RES_R2_AUTHORIZATION.json",
                },
            ],
        },
        "candidate": {
            "path": "results/validation/case3_orchestration/agent3_require_regression_v1/candidate/preflight_package49_authorization.py",
            "sha256": cand_sha,
            "bytes": CANDIDATE.stat().st_size,
            "deployed_sha256": dep_sha,
            "line_ending": "CRLF preserved",
            "deployed": False,
            "changes": [
                "HUNK 1 (comment only): documents on the single surviving require() that all preflight contract failures raise RuntimeError.",
                "HUNK 2 (the correction): deletes the shadowing duplicate 'def require(ok, reason)' that raised ValueError. No other line removed.",
                "HUNK 3 (docstring only): case3_standalone_solve_pin docstring ValueError -> RuntimeError.",
            ],
            "semantic_invariants_preserved": [
                "CASE3_STANDALONE_SOLVE_PINS pin dictionary byte-identical to scripts/hpc/mode1_execution_gate.py (asserted in sandbox).",
                "CASE3_STANDALONE_SOLVE_CONTRACT / _VERIFIER_FILE / _VERIFIER_SHA256 constants identical to gate (asserted).",
                "No check, threshold, condition, ordering, authorization or allow-list value changed.",
                "Every require() failure condition and message string is byte-identical to the deployed module; only the exception class moves ValueError -> RuntimeError.",
                "ValueError is still raised for malformed execution metadata / JSON decoding (separate, untouched raise sites).",
            ],
        },
        "diff": {
            "path": "results/validation/case3_orchestration/agent3_require_regression_v1/DEPLOYED_VS_CANDIDATE.diff",
            "sha256": diff_sha,
            "hunks": 3,
            "added_lines": 7,
            "removed_lines": 5,
        },
        "sandbox": {
            "runner": "results/validation/case3_orchestration/agent3_require_regression_v1/sandbox/run_regression_sandbox.py",
            "result_json": "results/validation/case3_orchestration/agent3_require_regression_v1/sandbox/SANDBOX_RESULT.json",
            "result_sha256": sha256(SANDBOX_JSON),
            "isolation_method": (
                "Candidate module loaded into a child interpreter via importlib and installed in "
                "sys.modules under 'scripts.hpc.preflight_package49_authorization' (redirect). "
                "No production file was copied over or edited; external calls mocked at the "
                "qstat/subprocess/run_shell/shutil.which boundaries exactly as the legacy test does."
            ),
            "all_ok": sb["all_ok"],
            "verdict": sb["verdict"],
            "legacy_tests_deployed_module": {
                "tests_run": sb["legacy_tests_deployed_module"]["payload"]["tests_run"],
                "errors": sb["legacy_tests_deployed_module"]["payload"]["errors"],
                "failures": sb["legacy_tests_deployed_module"]["payload"]["failures"],
                "ok": sb["legacy_tests_deployed_module"]["payload"]["ok"],
                "problems": sb["legacy_tests_deployed_module"]["payload"]["problems"],
            },
            "legacy_tests_candidate_module": {
                "tests_run": sb["legacy_tests_candidate_module"]["payload"]["tests_run"],
                "errors": sb["legacy_tests_candidate_module"]["payload"]["errors"],
                "failures": sb["legacy_tests_candidate_module"]["payload"]["failures"],
                "ok": sb["legacy_tests_candidate_module"]["payload"]["ok"],
                "redirect": sb["legacy_tests_candidate_module"]["payload"]["redirect"],
            },
            "smoke": sb["smoke"],
            "standalone_predicate_parity": {
                "positives": {k: {kk: vv for kk, vv in v.items() if kk != "pin_keys"}
                              for k, v in sb["standalone_predicate_parity"]["positives"].items()},
                "negatives_summary": sb["standalone_predicate_parity"]["negatives_summary"],
                "generic_not_activated": sb["standalone_predicate_parity"]["generic_not_activated"],
            },
            "pbs_contract_parity": sb["pbs_contract_parity"],
        },
        "dependency_check_value_error": {
            "method": (
                "repo-wide grep for 'except ValueError' / 'assertRaises(ValueError)' / "
                "'assertRaisesRegex(ValueError' and intersection with every file that references "
                "scripts/hpc/preflight_package49_authorization.py"
            ),
            "consumers_of_preflight_require": [],
            "finding": (
                "NO code in the repository catches or asserts ValueError from the second "
                "preflight require(). Every consumer of preflight either catches broad Exception, "
                "lets the exception propagate to the standalone __main__ JSON wrapper "
                "(which catches Exception), or calls preflight via subprocess and parses the "
                "printed JSON. Therefore restoring RuntimeError cannot break any caller."
            ),
            "files_reviewed": [
                "results/validation/case3_factorial_campaign/test_p1_dc_gate_mock.py",
                "results/validation/case3_factorial_campaign/ce8d_runtime_test.py",
                "results/validation/case3_factorial_campaign/p1_final_runtime_v2/test_p1_v2_realPS_integrated.py",
                "results/validation/case3_factorial_campaign/r2_extended/r2_offline_regression.py",
                "results/validation/case3_orchestration/agent3_runtime/test_real_ps_runtime_qual.py",
                "results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/tests/test_b45k_standalone_solve_v3.py",
                "results/validation/case3_orchestration/agent3_standalone_solve_v1/tests/test_standalone_solve_qual.py",
                "tests/unit/test_case3_package312_n2_n3_hpc.py",
                "scripts/validation/evaluate_mode1_turn123_dispatch_gate_audit.py",
                "scripts/validation/inspect_preflight_p49.py",
                "scripts/validation/build_r3_qualification.py",
            ],
            "v3_harness_compatibility": (
                "The v3 qualification harness probes case3_standalone_solve_pin/standalone_solve_pin "
                "inside 'except Exception' and pin sweeps inside 'except Exception as exc' "
                "(test_b45k_standalone_solve_v3.py lines 960, 965, 1054), so the ValueError -> "
                "RuntimeError transition is transparent to it. The only ValueError handlers in that "
                "file (lines 535, 540) are int() parses, unrelated to require()."
            ),
            "docstring_note": (
                "The deployed case3_standalone_solve_pin docstring claimed 'Raises ValueError', which "
                "was the only in-file hint of an intended ValueError contract; the candidate docstring "
                "is corrected to 'Raises RuntimeError'. The legacy Package 312 tests are the binding "
                "contract for this module and require RuntimeError."
            ),
        },
        "deployment_prerequisites": [
            "NOT DEPLOYED. Deployment requires a NEW independent review/approval; this artifact is a proposal only.",
            "Because only preflight_package49_authorization.py is corrected, the deployment set is a single file: scripts/hpc/preflight_package49_authorization.py 53763DC7... -> " + cand_sha + ".",
            "The login-node standalone upload of preflight_package49_authorization.py must be redone (base64/gzip transport already used by ORCH49); the remote copy is NOT changed by this task.",
            "scripts/hpc/mode1_execution_gate.py (A859659A...) and scripts/hpc/Submit-Mode1Batch.ps1 (73982C55...) are unchanged by this correction.",
            "Note for the deploying reviewer: results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/deployable/DEPLOYABLE_FILES.json records the pre-ORCH49 production baseline (ADC8F2B2... for preflight), not the currently deployed 53763DC7..., so the v3 q45_13 static hash assertion will report a production_sha mismatch against the post-ORCH49 tree regardless of this correction.",
            "No evidence regeneration is required or permitted here: active B45K execution artifacts (remote run dir, PBS scripts, manifests, ledger, submission receipts) are untouched and must not be regenerated.",
            "After deployment, re-run tests/unit/test_case3_package312_n2_n3_hpc.py to confirm the 2 legacy tests pass, and re-run the v3 static qualification harness.",
        ],
        "risks": [
            {"risk": "Exception type change for external/undiscovered consumers of preflight require() that catch ValueError specifically.",
             "likelihood": "low", "mitigation": "Repo-wide grep found no such consumer; standalone __main__ wrapper catches Exception; fail-closed behaviour is unchanged (same condition raises, same message)."},
            {"risk": "The v3 controller may have been authored expecting ValueError inside preflight for standalone SOLVE paths.",
             "likelihood": "low", "mitigation": "Gate's own require() still raises ValueError (untouched); v3 harness catches broad Exception; message strings are byte-identical so any message-based log/audit comparison still matches."},
            {"risk": "Candidate re-introduces two behavioural branches if a future agent appends another require().",
             "likelihood": "medium", "mitigation": "HUNK 1 comment documents the single-require invariant; sandbox asserts 'def require(' count == 1."},
            {"risk": "Deployment of the candidate while a B45K SOLVE job (1428866.mmaster02) is active could confuse the controller identity audit.",
             "likelihood": "medium", "mitigation": "Deployment is explicitly out of scope; requires new independent approval and should be scheduled outside active B45K execution."},
        ],
        "production_byte_unchanged": {
            "asserted": sb["production_byte_unchanged"] and sb["verdict"]["production_byte_unchanged"],
            "hashes_before": sb["production_before"],
            "hashes_after": prod_after,
            "git_status_porcelain_for_touched_paths": "empty (no modification of scripts/hpc/preflight_package49_authorization.py, scripts/hpc/mode1_execution_gate.py, scripts/hpc/Submit-Mode1Batch.ps1, scripts/hpc/case3_standalone_solve_binding.py)",
            "deployed_preflight_sha256_recomputed": dep_sha,
            "deployed_gate_sha256_recomputed": gate_sha,
        },
        "files_added_under_new_directory": [
            "build_candidate.py",
            "build_report.py",
            "candidate/preflight_package49_authorization.py",
            "DEPLOYED_VS_CANDIDATE.diff",
            "CANDIDATE_HASHES.json",
            "sandbox/run_regression_sandbox.py",
            "sandbox/SANDBOX_RESULT.json",
            "REPORT.json",
            "REPORT.md",
        ],
    }
    (HERE / "REPORT.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("report written; candidate", cand_sha, "diff", diff_sha, "all_ok", sb["all_ok"])


if __name__ == "__main__":
    main()
