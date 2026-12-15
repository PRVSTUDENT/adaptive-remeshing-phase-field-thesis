#!/usr/bin/env python3
"""Compute verdicts from the raw qualification cases and write the result JSON,
qualification report and deployment proposal."""
import hashlib
import json
import pathlib
import time

REPO = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
QDIR = REPO / "results/validation/case3_orchestration/agent3_standalone_solve_v1"
RAW = QDIR / "evidence/qualification_raw_cases.json"
DEPLM = QDIR / "deployable/DEPLOYABLE_FILES.json"
FIXID = QDIR / "fixtures/FIXTURE_IDENTITIES.json"
RESULT = QDIR / "CASE3_STANDALONE_SOLVE_QUALIFICATION_RESULT.json"
CORRELATION = "HND-C22R-C07B45K-20261215-001"
ALLOWANCE_ID = "C07_FORWARD_SOLVE_CONDITIONAL_HND-C22R-C07B45K-20261215-001"
PRED_IDENT = "CASE3_PROSPECTIVE_VALIDATION::C3_PROSP_C07::DATACHECK"
SOLVE_IDENT = "CASE3_PROSPECTIVE_VALIDATION::C3_PROSP_C07::SOLVE"


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest().upper()


def loadj(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8-sig"))


COMMANDS = [
    "python results/validation/case3_orchestration/agent3_standalone_solve_v1/tests/build_fixture.py",
    "python results/validation/case3_orchestration/agent3_standalone_solve_v1/tests/build_deployment_artifacts.py",
    "python results/validation/case3_orchestration/agent3_standalone_solve_v1/tests/test_standalone_solve_qual.py static",
    "python results/validation/case3_orchestration/agent3_standalone_solve_v1/tests/test_standalone_solve_qual.py positive --only P1_happy_path",
    "python results/validation/case3_orchestration/agent3_standalone_solve_v1/tests/test_standalone_solve_qual.py positive --only P2_happy_second_invoke_no_duplicate",
    "python results/validation/case3_orchestration/agent3_standalone_solve_v1/tests/test_standalone_solve_qual.py presub1",
    "python results/validation/case3_orchestration/agent3_standalone_solve_v1/tests/test_standalone_solve_qual.py presub2",
    "python results/validation/case3_orchestration/agent3_standalone_solve_v1/tests/test_standalone_solve_qual.py presub2 --only N10_decision_review_bytes_tampered",
    "python results/validation/case3_orchestration/agent3_standalone_solve_v1/tests/test_standalone_solve_qual.py late1",
    "python results/validation/case3_orchestration/agent3_standalone_solve_v1/tests/test_standalone_solve_qual.py late2",
]


def main():
    raw = loadj(RAW)
    cases = raw["cases"]
    static = raw.get("static_checks") or {}
    depl = loadj(DEPLM)
    fixid = loadj(FIXID)
    manifest_sha_upper = fixid["manifest_sha256"].upper()
    expected_res = "RES-M1C3-N2-%s-C3_PROSP_C07_SOLVE" % manifest_sha_upper[:12]
    checks = []

    def chk(cid, expect, got, ok):
        checks.append({"id": cid, "expect": expect, "got": got, "pass": bool(ok)})

    def out(c):
        return c.get("stdout_tail") or ""

    # ---- static ----
    chk("static_all_ok", "all static contract checks pass", static.get("all_ok"), static.get("all_ok") is True)
    chk("static_pins_consistent", "gate==preflight==binding pins",
        static.get("pin_consistency", {}).get("ok"), static.get("pin_consistency", {}).get("ok") is True)
    chk("static_generic_v2_not_activated", "arbitrary generic v2 manifest does not activate predicate",
        static.get("generic_v2_manifest_not_activated", {}).get("ok"),
        static.get("generic_v2_manifest_not_activated", {}).get("ok") is True)
    chk("static_opt_in_wrong_fields_fail_closed", "opt-in marker with any wrong pin fails closed",
        static.get("opt_in_wrong_fields_fail_closed", {}).get("ok"),
        static.get("opt_in_wrong_fields_fail_closed", {}).get("ok") is True)

    # ---- positive ----
    for label in ["P1_happy_path", "P2_happy_second_invoke_no_duplicate"]:
        c = cases.get(label)
        if not c or "counts" not in c:
            chk(label + "_ran", "case present", False, False)
            continue
        n = c["counts"]
        o = c.get("order") or {}
        chk(label + "_rc0", "rc==0", n.get("rc"), n.get("rc") == 0)
        chk(label + "_qsub1", "qsub_mock==1", n.get("qsub_mock"), n.get("qsub_mock") == 1)
        chk(label + "_solver1", "solver_sentinel==1", n.get("solver_sentinel"), n.get("solver_sentinel") == 1)
        chk(label + "_reserve1", "reserve==1", n.get("reserve"), n.get("reserve") == 1)
        chk(label + "_receipts1", "receipts==1", n.get("receipts"), n.get("receipts") == 1)
        chk(label + "_allowance1", "allowance consumed==1", n.get("allowance_consumed"), n.get("allowance_consumed") == 1)
        chk(label + "_solve_named1", "solve named job consumed==1", n.get("solve_named_consumed"), n.get("solve_named_consumed") == 1)
        chk(label + "_predecessor_named_preserved", "accepted predecessor named count stays 1",
            (c.get("ledger_named_jobs") or {}).get(PRED_IDENT),
            (c.get("ledger_named_jobs") or {}).get(PRED_IDENT) == 1)
        chk(label + "_binding_before_qsub", "M1_MC_C3_SOLVE_BINDING.json deployed before qsub",
            o.get("binding_before_qsub"), o.get("binding_before_qsub") is True)
        chk(label + "_review_before_qsub", "scientific review deployed before qsub",
            o.get("review_before_qsub"), o.get("review_before_qsub") is True)
        chk(label + "_binding_index_lt_qsub", "deploy cmd index < qsub cmd index",
            [o.get("binding_deploy_index"), o.get("qsub_index")],
            o.get("binding_deploy_index") is not None and o.get("qsub_index") is not None
            and o["binding_deploy_index"] < o["qsub_index"])
        audits = n.get("reserve_audits") or []
        chk(label + "_reservation_pattern", "engine reservation pattern " + expected_res,
            [a.get("reservation_id") for a in audits],
            len(audits) == 1 and audits[0].get("reservation_id") == expected_res)
        chk(label + "_allowance_audit_binding",
            "reservation audit binds allowance_id + Decision A correlation",
            audits[0] if audits else None,
            bool(audits) and audits[0].get("allowance_id") == ALLOWANCE_ID
            and audits[0].get("authorization_correlation_id") == CORRELATION)
        if label == "P2_happy_second_invoke_no_duplicate":
            sec = c.get("second_invoke") or {}
            chk(label + "_second_qsub_total1", "2nd invoke total qsub==1", sec.get("qsub_mock_total"),
                sec.get("qsub_mock_total") == 1)
            chk(label + "_second_reserve_total1", "2nd invoke total reserves==1", sec.get("reserve_total"),
                sec.get("reserve_total") == 1)
            chk(label + "_second_receipts_total1", "2nd invoke total receipts==1", sec.get("receipts_total"),
                sec.get("receipts_total") == 1)
            chk(label + "_second_no_new_allowance", "2nd invoke allowance consumed stays 1",
                sec.get("allowance_consumed"), sec.get("allowance_consumed") == 1)

    # ---- pre-submission negatives: 0 submissions, 0 solver ----
    for label, c in sorted(cases.items()):
        if not label.startswith("N"):
            continue
        n = c.get("counts") or {}
        o = out(c)
        chk(label + "_qsub0", "qsub_mock==0", n.get("qsub_mock"), n.get("qsub_mock") == 0)
        chk(label + "_solver0", "solver_sentinel==0", n.get("solver_sentinel"), (n.get("solver_sentinel") or 0) == 0)
        chk(label + "_solve_named0", "solve named job never consumed", n.get("solve_named_consumed"),
            (n.get("solve_named_consumed") or 0) == 0)
        blocked = (n.get("rc") != 0) or ("NO_NEW_JOB_READY" in o) or ("SCIENTIFIC_DEPENDENCY" in o)
        chk(label + "_fail_closed_signal", "pre-submission fail-closed signal present", blocked, blocked)

    # ---- post-submission launch failures: 1 submission, 0 solver ----
    for label, c in sorted(cases.items()):
        if not label.startswith("L"):
            continue
        n = c.get("counts") or {}
        sim = c.get("sim") or {}
        chk(label + "_qsub1", "qsub_mock==1", n.get("qsub_mock"), n.get("qsub_mock") == 1)
        chk(label + "_solver0", "solver_sentinel==0", n.get("solver_sentinel"), (n.get("solver_sentinel") or 0) == 0)
        chk(label + "_solver_files0", "no SENTINEL_MARKER files", sim.get("solver_files"),
            (sim.get("solver_files") or 0) == 0)
        chk(label + "_reserve1", "reserve==1", n.get("reserve"), n.get("reserve") == 1)
        chk(label + "_allowance1", "allowance consumed==1", n.get("allowance_consumed"),
            n.get("allowance_consumed") == 1)
        chk(label + "_solve_named1", "solve named job consumed==1", n.get("solve_named_consumed"),
            n.get("solve_named_consumed") == 1)

    chk("production_unchanged", "production scripts + ledgers byte-identical before/after",
        raw.get("production_unchanged"), raw.get("production_unchanged") is True)

    all_pass = all(x["pass"] for x in checks)
    failed = [x for x in checks if not x["pass"]]

    result = {
        "record": "CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_BINDING_V1_QUALIFICATION_RESULT",
        "operation_id": "CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_BINDING_V1",
        "priority": "P0",
        "agent": "AGENT 3 (execution controller/runtime specialist)",
        "review_context": {
            "correlation_id": "HND-C22R-C07RECON-20261215-001",
            "iteration": 42,
            "finding": "ORCH42-03",
            "clarification": "clarification_1_manifest_adapter_and_binding_route",
            "decision_A_identity_for_C07": CORRELATION,
        },
        "mode": "OFFLINE ONLY: 0 new PBS, 0 SSH, no Abaqus, no PBS/qsub, no production deployment, no commit",
        "new_pbs_consumed": 0,
        "ssh_contacted": False,
        "production_deployment": False,
        "production_committed": False,
        "pad_published": False,
        "all_checks_pass": all_pass,
        "failed_checks": failed,
        "check_count": len(checks),
        "expectation_checks": checks,
        "deployable_files": depl["managed_files"],
        "deployment_diff": {"file": "deployable/DEPLOYMENT.diff", "sha256": depl["diff_sha256"]},
        "fixture_identities": fixid,
        "static_checks": static,
        "cases_summary": {
            label: {
                "counts": c.get("counts"),
                "binding_before_qsub": (c.get("order") or {}).get("binding_before_qsub"),
                "review_before_qsub": (c.get("order") or {}).get("review_before_qsub"),
                "binding_deploy_index": (c.get("order") or {}).get("binding_deploy_index"),
                "qsub_index": (c.get("order") or {}).get("qsub_index"),
                "sim_blocked_tag": (c.get("sim") or {}).get("blocked_tag"),
                "sim_rc": (c.get("sim") or {}).get("rc"),
                "second_invoke": {k: (c.get("second_invoke") or {}).get(k) for k in
                                  ("rc", "qsub_mock_total", "reserve_total", "receipts_total",
                                   "solve_named_consumed", "allowance_consumed")} if c.get("second_invoke") else None,
                "case_seconds": c.get("case_seconds"),
            } for label, c in sorted(cases.items())
        },
        "exact_commands": COMMANDS,
        "raw_cases_file": "evidence/qualification_raw_cases.json",
        "raw_cases_sha256": sha(RAW),
        "production_hashes": raw.get("production_before"),
        "production_after_hashes": raw.get("production_after"),
        "production_unchanged": raw.get("production_unchanged"),
        "sandbox_base": raw.get("sandbox_base"),
        "harness": {
            "script": "tests/test_standalone_solve_qual.py",
            "script_sha256": sha(QDIR / "tests/test_standalone_solve_qual.py"),
            "fixture_builder": "tests/build_fixture.py",
            "fixture_builder_sha256": sha(QDIR / "tests/build_fixture.py"),
            "deployment_builder": "tests/build_deployment_artifacts.py",
            "deployment_builder_sha256": sha(QDIR / "tests/build_deployment_artifacts.py"),
            "mock_files": {str(p.relative_to(QDIR)).replace("\\", "/"): sha(p)
                           for p in sorted((QDIR / "mock").iterdir()) if p.is_file()},
        },
        "remaining_live_only_limitations": [
            "Real scheduler/PBS transport (qsub/qstat/queue routing) never contacted (0 PBS); login-node preflight qualified only against PATH shims.",
            "Real compute-node execution unverified: Abaqus/UEL environment, module loads, license attribution, walltime and notification delivery qualified only through the WSL2 chroot mock with an inert abaqus sentinel.",
            "Production deployment NOT performed: scripts/hpc is byte-identical (hash-verified). Deployment requires independent review approval and exact deployment of the 4 files in deployable/DEPLOYMENT.diff followed by re-hash.",
            "The production scientific review evidence (dependency_review_path) for the C07 SOLVE does not exist yet; the fixture review is explicitly synthetic. Agent 1/coordinator must author a real PASS review bound to the exact final manifest hash before production use.",
            "The fixture manifest is a controller-qualification fixture (qualification_fixture=true), not a submission manifest. The real C07 SOLVE manifest must be finalized with the real review path, exact staged files{} hashes and then pass the same gate.",
            "Production ledger allowance consumption (allowances map) is implemented and qualified only on isolated sandbox ledger copies; it has never been written to project_coordination/MODE1_EXECUTION_LEDGER.json.",
            "Decision A review record is pinned by exact path and SHA-256 at commit 04b2ad4be (75F91323...); any future committed change to that archive file will fail closed until re-pinned.",
            "B45K standalone predecessor contract is NOT pinned in this delivery (Agent 4 must supply the exact B45K receipt/predecessor/reservation/allowance identity); the pin registry intentionally contains only C07.",
            "Protected job 1424916 was not queried or touched; live occupancy interplay is unverified. The standalone contract keeps the generic v2 capacity rule (active_job_count<4) rather than Case-3 two-job exclusivity, deliberately, so a live protected job cannot block the compliant C07 SOLVE.",
            "The offline mock preserves WSL2 chroot semantics; real SSH transport and the production PS 5.1 child-hop quoting were not exercised on a live connection (the new binding/review deploy commands are base64/py single-quote transport and contain no embedded double quotes).",
        ],
        "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    RESULT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"result": str(RESULT), "result_sha256": sha(RESULT),
                      "all_checks_pass": all_pass, "checks": len(checks),
                      "failed": failed}, indent=2))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
