#!/usr/bin/env python3
"""Compute verdicts from the raw qualification cases and write the final result
JSON and report for the B45K standalone SOLVE deployment closure V3."""
import hashlib
import importlib.util
import json
import pathlib
import time

REPO = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
QDIR = REPO / "results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3"
RAW = QDIR / "evidence/qualification_raw_cases.json"
DEPLM = QDIR / "deployable/DEPLOYABLE_FILES.json"
FIXID = QDIR / "fixtures/FIXTURE_IDENTITIES.json"
HANDOFF = QDIR / "B45K_PIN_CONTRACT_FOR_AGENT4.json"
RESULT = QDIR / "CASE3_B45K_STANDALONE_SOLVE_V3_QUALIFICATION_RESULT.json"
REPORT = QDIR / "REPORT.md"
ALLOWANCE_ID = "B45K_FORWARD_SOLVE_CONDITIONAL_HND-C22R-B45KOUT-20261215-001"
CORRELATION = "HND-C22R-B45KOUT-20261215-001"
CONTINUATION = "HND-C22R-C07B45K-20261215-001"
CONTROLLER_RES = "RES-M1C3-N2-7FC4768112A3-C3_B45K_RIKS_DC"
PRED_IDENT = "CASE3_FIXED_MESH_RIKS_REFERENCE::C3_B45K_RIKS::DATACHECK"
SOLVE_IDENT = "CASE3_FIXED_MESH_RIKS_REFERENCE::C3_B45K_RIKS::SOLVE"
ACTUAL_V3 = REPO / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V3.json"

COMMANDS = [
    "python results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/tests/build_fixture.py",
    "python results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/tests/build_deployment_artifacts.py",
    "python results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/tests/test_b45k_standalone_solve_v3.py static",
    "python results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/tests/test_b45k_standalone_solve_v3.py positive",
    "python results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/tests/test_b45k_standalone_solve_v3.py N01_wrong_predecessor_pbs_job_id,N02_wrong_compute_reservation,N03_wrong_controller_reservation,N04_wrong_receipt_hash,N05_wrong_outcome_hash,N06_wrong_verification_hash,N07_wrong_submission_receipt_hash,N08_wrong_executed_manifest,N09_staged_closure_tampered,N10_staged_outcome_tampered,N11_staged_verifier_tampered",
    "python results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/tests/test_b45k_standalone_solve_v3.py N12_decision_primary_review_tampered,N13_decision_continuation_review_tampered,N14_wrong_authorization_correlation,N15_wrong_authorization_review_sha,N16_wrong_continuation_correlation,N17_wrong_continuation_review_sha,N18_consumed_allowance,N19_ambiguous_prior_submission_receipt,N20_mismatched_operation_identity,N21_mismatched_job_id,N22_mismatched_campaign_id",
    "python results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/tests/test_b45k_standalone_solve_v3.py N23_cross_operation_remote_run_dir,N24_manifest_activation_marker_without_contract,N25_pbs_without_verifier_invocation,N26_verifier_missing_from_manifest_files,N27_predecessor_ledger_entry_missing,N28_predecessor_submission_receipt_missing,N29_scientific_review_metric_fail,N30_scientific_review_fail,N31_resource_cpus_mismatch,N32_resource_memory_mismatch,N33_resource_walltime_mismatch,N34_retry_true,N35_prelaunch_fail_second_invoke_no_retry",
    "python results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/tests/test_b45k_standalone_solve_v3.py L01_missing_binding,L02_binding_tamper_solve_reservation_id,L03_binding_tamper_manifest_sha256,L04_binding_tamper_job_id,L05_binding_tamper_inp_sha256,L06_binding_tamper_uel_sha256,L07_binding_tamper_external_predecessor_pbs_job_id,L08_binding_tamper_external_predecessor_reservation,L09_binding_tamper_controller_reservation,L10_binding_tamper_external_predecessor_receipt_sha256",
    "python results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/tests/test_b45k_standalone_solve_v3.py L11_binding_tamper_external_predecessor_outcome_sha256,L12_binding_tamper_expected_scientific_review_sha256,L13_binding_tamper_authorization_correlation_id,L14_binding_tamper_allowance_id,L15_binding_tamper_standalone_contract,L16_binding_missing_field_job_id,L17_attempt_inp_tamper,L18_attempt_uel_tamper,L19_attempt_verifier_tamper,L20_raw_closure_tamper_at_launch",
    "python results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/tests/test_b45k_standalone_solve_v3.py L21_outcome_tamper_at_launch,L22_verification_tamper_at_launch,L23_submission_receipt_tamper_at_launch,L24_review_tamper_at_launch,L25_review_missing_at_launch,L26_manifest_tamper_at_launch,L27_foreign_binding_overwrite_independent_operation,L28_foreign_review_overwrite_independent_operation,L29_foreign_manifest_overwrite_independent_operation,L30_failed_launch_second_invoke_no_retry",
    "python results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/tests/test_b45k_standalone_solve_v3.py regression",
    "python results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/tests/finalize_qualification.py",
]


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest().upper()


def loadj(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8-sig"))


def _case_labels():
    spec = importlib.util.spec_from_file_location("b45k_harness", str(QDIR / "tests/test_b45k_standalone_solve_v3.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.CASES)


def main():
    raw = loadj(RAW)
    cases = raw["cases"]
    static = raw.get("static_checks") or {}
    depl = loadj(DEPLM)
    fixid = loadj(FIXID)
    checks = []
    q45 = {("Q45-%02d" % i): [] for i in range(1, 14)}

    def chk(cid, expect, got, ok, q=None):
        if q:
            q45[q].append(cid)
        checks.append({"id": cid, "q45": q, "expect": expect, "got": got, "pass": bool(ok)})

    def out(c):
        return c.get("stdout_tail") or ""

    # ---------------- coverage / static ---------------- #
    expected_labels = _case_labels()
    missing = [l for l in expected_labels if l not in cases]
    chk("all_expected_cases_present", "all %d harness cases executed" % len(expected_labels),
        {"present": len([l for l in expected_labels if l in cases]), "missing": missing},
        not missing)
    chk("static_all_ok", "all static contract checks pass", static.get("all_ok"), static.get("all_ok") is True, "Q45-03")
    chk("q45_01_canonical_predecessor", "actual B45K predecessor receipt and raw-hash closure resolve to pinned deck/UEL",
        static.get("q45_01_canonical_predecessor", {}).get("ok"),
        static.get("q45_01_canonical_predecessor", {}).get("ok") is True, "Q45-01")
    chk("q45_02_decision_a_and_allowance", "Decision A chain + canonical unconsumed B45K allowance authenticated",
        static.get("q45_02_decision_a_and_allowance", {}).get("ok"),
        static.get("q45_02_decision_a_and_allowance", {}).get("ok") is True, "Q45-02")
    chk("q45_03_pin_registry", "explicit B45K+C07 registry; generic manifests cannot activate; PS pins match",
        static.get("pin_registry_q45_03", {}).get("ok"),
        static.get("pin_registry_q45_03", {}).get("ok") is True, "Q45-03")
    chk("q45_03b_wrong_fields_fail_closed", "opt-in manifest with any wrong pin field rejected fail-closed",
        static.get("q45_03b_opt_in_wrong_fields_fail_closed", {}).get("ok"),
        static.get("q45_03b_opt_in_wrong_fields_fail_closed", {}).get("ok") is True, "Q45-03")
    chk("generic_v2_not_activated", "generic v2 manifest does not activate standalone predicate",
        static.get("generic_v2_not_activated", {}).get("ok"),
        static.get("generic_v2_not_activated", {}).get("ok") is True, "Q45-03")
    chk("q45_04_actual_v3_manifest_gate", "actual final B45K V3 manifest passes corrected gate with pin B45K",
        static.get("q45_04_actual_v3_manifest_gate", {}).get("ok"),
        static.get("q45_04_actual_v3_manifest_gate", {}).get("ok") is True, "Q45-04")
    chk("q45_12_static_regression", "generic v2 / bootstrap / specialized Case3 / serial-only regression parity",
        static.get("q45_12_regression_existing_routes", {}).get("ok"),
        static.get("q45_12_regression_existing_routes", {}).get("ok") is True, "Q45-12")
    chk("q45_13_deployment_package", "baseline/replacement hashes, diff, rollback and receipt format complete",
        static.get("q45_13_deployment_package", {}).get("ok"),
        static.get("q45_13_deployment_package", {}).get("ok") is True, "Q45-13")

    # distinct operation isolation static (C07 vs B45K pins)
    gate_mod_spec = importlib.util.spec_from_file_location("g_final", str(QDIR / "deployable/mode1_execution_guard.py")) \
        if (QDIR / "deployable/mode1_execution_guard.py").exists() else \
        importlib.util.spec_from_file_location("g_final", str(QDIR / "deployable/mode1_execution_gate.py"))
    gate_mod = importlib.util.module_from_spec(gate_mod_spec)
    gate_mod_spec.loader.exec_module(gate_mod)
    c07 = gate_mod.CASE3_STANDALONE_SOLVE_PINS["C07"]
    b45k = gate_mod.CASE3_STANDALONE_SOLVE_PINS["B45K"]
    distinct_ok = (c07["pbs_file"] != b45k["pbs_file"]
                   and c07["predecessor_receipt_file"] != b45k["predecessor_receipt_file"]
                   and c07["external_predecessor_reservation"] != b45k["external_predecessor_reservation"]
                   and c07["allowance_id"] != b45k["allowance_id"]
                   and c07["authorization_correlation_id"] != b45k["authorization_correlation_id"])
    chk("q45_10_distinct_operation_identities", "C07 and B45K operations have distinct PBS/receipt/reservation/allowance pins",
        {"distinct": distinct_ok}, distinct_ok, "Q45-10")

    # ---------------- positive chain ---------------- #
    positive_labels = [l for l in expected_labels if l.startswith("P")]
    for label in positive_labels:
        c = cases.get(label) or {}
        n = c.get("counts") or {}
        o = c.get("order") or {}
        sim = c.get("sim") or {}
        if not n:
            chk(label + "_ran", "case present", False, False, "Q45-05")
            continue
        chk(label + "_rc0", "rc==0", n.get("rc"), n.get("rc") == 0, "Q45-05")
        chk(label + "_qsub1", "qsub_mock==1", n.get("qsub_mock"), n.get("qsub_mock") == 1, "Q45-05")
        chk(label + "_solver1", "inert solver sentinel==1", n.get("solver_sentinel"), n.get("solver_sentinel") == 1, "Q45-05")
        chk(label + "_reserve1", "reserve==1", n.get("reserve"), n.get("reserve") == 1, "Q45-05")
        chk(label + "_solve_receipts1", "one new solve PBS receipt", n.get("solve_receipts"), n.get("solve_receipts") == 1, "Q45-05")
        chk(label + "_allowance1", "allowance consumed==1", n.get("allowance_consumed"), n.get("allowance_consumed") == 1, "Q45-05")
        chk(label + "_solve_named1", "solve named job consumed==1", n.get("solve_named_consumed"), n.get("solve_named_consumed") == 1, "Q45-05")
        chk(label + "_pred_named_preserved", "accepted predecessor named count stays 1",
            (c.get("ledger_named_jobs") or {}).get(PRED_IDENT),
            (c.get("ledger_named_jobs") or {}).get(PRED_IDENT) == 1, "Q45-05")
        chk(label + "_binding_before_qsub", "binding deployed before qsub", o.get("binding_before_qsub"),
            o.get("binding_before_qsub") is True and o.get("binding_deploy_index") is not None
            and o.get("qsub_index") is not None and o["binding_deploy_index"] < o["qsub_index"], "Q45-05")
        chk(label + "_review_before_qsub", "scientific review deployed before qsub", o.get("review_before_qsub"),
            o.get("review_before_qsub") is True and o.get("review_deploy_index") is not None
            and o.get("review_deploy_index") < o.get("qsub_index"), "Q45-05")
        chk(label + "_verifier_verified", "PBS-side verifier verified binding before solver",
            sim.get("verifier_verified"), sim.get("verifier_verified") is True and sim.get("pbs_body_rc") == 0, "Q45-05")
        key = str(n.get("manifest_sha256") or "").upper()
        expected_res = "RES-M1C3-N2-%s-C3_B45K_RIKS_SOLVE" % key[:12]
        audits = n.get("reserve_audits") or []
        chk(label + "_dynamic_reservation", "reservation derived from actual manifest digest: " + expected_res,
            [a.get("reservation_id") for a in audits],
            len(audits) == 1 and audits[0].get("reservation_id") == expected_res, "Q45-05")
        chk(label + "_audit_binding",
            "reservation audit binds allowance + Decision A chain + predecessor controller reservation",
            audits[0] if audits else None,
            bool(audits) and audits[0].get("allowance_id") == ALLOWANCE_ID
            and audits[0].get("authorization_correlation_id") == CORRELATION
            and audits[0].get("continuation_authorization_correlation_id") == CONTINUATION
            and audits[0].get("predecessor_controller_reservation") == CONTROLLER_RES, "Q45-05")
        if label == "P1_actual_v3_happy_path":
            chk(label + "_actual_v3_manifest", "positive chain uses actual final V3 manifest bytes",
                n.get("manifest_sha256"), n.get("manifest_sha256") == sha(ACTUAL_V3).lower(), "Q45-04")
        if label == "P2_actual_v3_second_invoke_no_duplicate":
            sec = c.get("second_invoke") or {}
            chk(label + "_second_qsub_total1", "2nd invoke total qsub==1", sec.get("qsub_mock_total"),
                sec.get("qsub_mock_total") == 1, "Q45-05")
            chk(label + "_second_reserve_total1", "2nd invoke total reserves==1", sec.get("reserve_total"),
                sec.get("reserve_total") == 1, "Q45-05")
            chk(label + "_second_solve_receipts1", "2nd invoke solve receipts stays 1",
                sec.get("solve_receipts_total"), sec.get("solve_receipts_total") == 1, "Q45-05")
            chk(label + "_second_no_new_allowance", "2nd invoke allowance consumed stays 1",
                sec.get("allowance_consumed"), sec.get("allowance_consumed") == 1, "Q45-05")
    # hash dynamics across distinct manifests
    p_keys = {l: (cases.get(l, {}).get("counts") or {}).get("manifest_sha256") for l in
              ("P1_actual_v3_happy_path", "P3_fixture_manifest_hash_dynamics", "P4_variant_manifest_hash_dynamics")
              if l in cases}
    res_ids = {l: ((cases.get(l, {}).get("counts") or {}).get("reserve_audits") or [{}])[0].get("reservation_id")
               for l in p_keys}
    chk("manifest_hash_dynamics_distinct", "three distinct manifest digests each mint their own reservation",
        {"keys": p_keys, "reservations": res_ids},
        len(set(p_keys.values())) == len(p_keys) and len(set(res_ids.values())) == len(res_ids)
        and all(str(v or "").startswith("RES-M1C3-N2-%s-" % (str(k).upper()[:12])) for k, v in
                zip(p_keys.values(), res_ids.values())), "Q45-02")

    # ---------------- pre-submission negatives ---------------- #
    presub_labels = [l for l in expected_labels if l.startswith("N")]
    for label in presub_labels:
        c = cases.get(label) or {}
        n = c.get("counts") or {}
        if not n:
            chk(label + "_ran", "case present", False, False, "Q45-06")
            continue
        if label <= "N11_staged_verifier_tampered":
            q = "Q45-06"
        elif label <= "N22_mismatched_campaign_id":
            q = "Q45-07"
        elif label in ("N26_verifier_missing_from_manifest_files",
                       "N29_scientific_review_metric_fail", "N30_scientific_review_fail"):
            q = "Q45-09"
        elif label.startswith("N35"):
            q = "Q45-11"
        else:
            q = "Q45-08"
        chk(label + "_qsub0", "qsub_mock==0 (no simulated submission)", n.get("qsub_mock"), n.get("qsub_mock") == 0, q)
        chk(label + "_solver0", "solver_sentinel==0", n.get("solver_sentinel"), (n.get("solver_sentinel") or 0) == 0, q)
        chk(label + "_reserve0", "reserve==0 (no reservation consumed)", n.get("reserve"), n.get("reserve") == 0, q)
        if label == "N19_ambiguous_prior_submission_receipt":
            chk(label + "_ambiguous_prior_receipt", "pre-injected ambiguous prior receipt preserved, no new submission",
                {"solve_receipts": n.get("solve_receipts"), "qsub": n.get("qsub_mock"), "reserve": n.get("reserve")},
                n.get("solve_receipts") == 1 and n.get("qsub_mock") == 0 and n.get("reserve") == 0, q)
        else:
            chk(label + "_solve_receipts0", "no new solve receipt", n.get("solve_receipts"), n.get("solve_receipts") == 0, q)
        chk(label + "_solve_named0", "solve named job never consumed", n.get("solve_named_consumed"),
            (n.get("solve_named_consumed") or 0) == 0, q)
        if label == "N18_consumed_allowance":
            chk(label + "_preconsumed_allowance", "pre-injected consumed allowance preserved, still no submission",
                n.get("allowance_consumed"), n.get("allowance_consumed") == 1, q)
        else:
            chk(label + "_allowance0", "allowance not consumed", n.get("allowance_consumed"),
                (n.get("allowance_consumed") or 0) == 0, q)
        o = out(c)
        blocked = (n.get("rc") != 0) or ("NO_NEW_JOB_READY" in o) or ("SCIENTIFIC_DEPENDENCY" in o)
        chk(label + "_fail_closed_signal", "fail-closed signal before submission", blocked, blocked, q)
        if label == "N35_prelaunch_fail_second_invoke_no_retry":
            sec = c.get("second_invoke") or {}
            chk(label + "_second_no_retry", "second invoke still submits nothing",
                {k: sec.get(k) for k in ("qsub_mock_total", "reserve_total", "solve_receipts_total")},
                sec.get("qsub_mock_total") == 0 and sec.get("reserve_total") == 0
                and sec.get("solve_receipts_total") == 0, "Q45-11")
    # N25 special evidence checks
    n25 = " ".join(((cases.get("N25_pbs_without_verifier_invocation") or {}).get("stdout_tail") or "").split())
    phrase = "Standalone SOLVE PBS must invoke the fail-closed binding verifier before Abaqus"
    chk("N25_pbs_contract_rejection", "PBS without mandatory verifier invocation rejected by gate/preflight contract",
        phrase in n25, phrase in n25, "Q45-08")

    # ---------------- post-submission launch failures ---------------- #
    late_labels = [l for l in expected_labels if l.startswith("L")]
    for label in late_labels:
        c = cases.get(label) or {}
        n = c.get("counts") or {}
        sim = c.get("sim") or {}
        if not n:
            chk(label + "_ran", "case present", False, False, "Q45-08")
            continue
        if "foreign_" in label or "overwrite" in label:
            q = "Q45-10"
        elif label.startswith("L30"):
            q = "Q45-11"
        elif label in ("L17_attempt_inp_tamper", "L18_attempt_uel_tamper",
                       "L19_attempt_verifier_tamper", "L24_review_tamper_at_launch",
                       "L25_review_missing_at_launch", "L26_manifest_tamper_at_launch"):
            q = "Q45-09"
        else:
            q = "Q45-08"
        chk(label + "_qsub1", "qsub_mock==1", n.get("qsub_mock"), n.get("qsub_mock") == 1, q)
        chk(label + "_solver0", "solver_sentinel==0 (no inert solver launch)", n.get("solver_sentinel"),
            (n.get("solver_sentinel") or 0) == 0, q)
        chk(label + "_solver_files0", "no SENTINEL_MARKER files", sim.get("solver_files"),
            (sim.get("solver_files") or 0) == 0, q)
        chk(label + "_reserve1", "reserve==1", n.get("reserve"), n.get("reserve") == 1, q)
        chk(label + "_solve_receipts1", "solve receipt recorded once", n.get("solve_receipts"), n.get("solve_receipts") == 1, q)
        chk(label + "_allowance1", "allowance consumed==1", n.get("allowance_consumed"), n.get("allowance_consumed") == 1, q)
        chk(label + "_solve_named1", "solve named job consumed==1", n.get("solve_named_consumed"),
            n.get("solve_named_consumed") == 1, q)
        blocked = sim.get("pbs_body_rc") not in (0, None)
        chk(label + "_launch_blocked", "PBS launch failed closed before solver", 
            {"pbs_body_rc": sim.get("pbs_body_rc"), "blocked_tag": sim.get("blocked_tag"),
             "verifier_rejected": sim.get("verifier_rejected")},
            blocked and sim.get("verifier_verified") is not True, q)
        if label == "L30_failed_launch_second_invoke_no_retry":
            sec = c.get("second_invoke") or {}
            chk(label + "_second_no_retry", "failed launch produces no automatic/duplicate resubmission",
                {k: sec.get(k) for k in ("qsub_mock_total", "reserve_total", "solve_receipts_total")},
                sec.get("qsub_mock_total") == 1 and sec.get("reserve_total") == 1
                and sec.get("solve_receipts_total") == 1, "Q45-11")
            chk(label + "_second_no_new_job", "second invoke reports no ready job after failure",
                "NO_NEW_JOB_READY" in (sec.get("stdout_tail") or ""),
                "NO_NEW_JOB_READY" in (sec.get("stdout_tail") or ""), "Q45-11")

    # ---------------- regression sandbox cases ---------------- #
    r01 = cases.get("R01_bootstrap_datacheck_route_unchanged") or {}
    r01n = r01.get("counts") or {}
    r01_state = pathlib.Path(r01.get("sandbox", "")) / "state/state.json"
    r01_cmds = []
    if r01_state.is_file():
        r01_cmds = loadj(r01_state).get("cmds") or []
    chk("R01_bootstrap_rc0_qsub1", "bootstrap datacheck route still submits once without standalone activation",
        {"rc": r01n.get("rc"), "qsub": r01n.get("qsub_mock"), "reserve": r01n.get("reserve")},
        r01n.get("rc") == 0 and r01n.get("qsub_mock") == 1 and r01n.get("reserve") == 1, "Q45-12")
    chk("R01_bootstrap_dc_binding_deploy", "bootstrap datacheck still deploys M1_MC_C3_DC_BINDING.json only",
        {"has_dc_binding": any("M1_MC_C3_DC_BINDING.json" in c for c in r01_cmds),
         "has_standalone_review": any("C3_STANDALONE_SOLVE_REVIEW.json" in c for c in r01_cmds)},
        any("M1_MC_C3_DC_BINDING.json" in c for c in r01_cmds)
        and not any("C3_STANDALONE_SOLVE_REVIEW.json" in c for c in r01_cmds), "Q45-12")
    chk("R01_bootstrap_no_standalone_accounting", "bootstrap datacheck consumes no B45K solve allowance/named identity",
        {"allow": r01n.get("allowance_consumed"), "solve_named": r01n.get("solve_named_consumed")},
        (r01n.get("allowance_consumed") or 0) == 0 and (r01n.get("solve_named_consumed") or 0) == 0, "Q45-12")

    r02 = cases.get("R02_generic_v2_solve_not_activated_fails_generic_preflight") or {}
    r02n = r02.get("counts") or {}
    r02_state = pathlib.Path(r02.get("sandbox", "")) / "state/state.json"
    r02_cmds = []
    if r02_state.is_file():
        r02_cmds = loadj(r02_state).get("cmds") or []
    chk("R02_generic_v2_no_standalone_activation", "generic v2 SOLVE manifest is not activated by the standalone route",
        {"rc": r02n.get("rc"), "qsub": r02n.get("qsub_mock"), "reserve": r02n.get("reserve"),
         "has_standalone_deploy": any("C3_STANDALONE_SOLVE_REVIEW.json" in c or "M1_MC_C3_SOLVE_BINDING.json" in c
                                      for c in r02_cmds)},
        r02n.get("rc") != 0 and r02n.get("qsub_mock") == 0 and r02n.get("reserve") == 0
        and not any("C3_STANDALONE_SOLVE_REVIEW.json" in c or "M1_MC_C3_SOLVE_BINDING.json" in c
                    for c in r02_cmds), "Q45-12")

    chk("production_unchanged", "production scripts/hpc + ledgers + v1 deployable byte-identical before/after",
        raw.get("production_unchanged"), raw.get("production_unchanged") is True, "Q45-13")

    # ---------------- verdict ---------------- #
    all_pass = all(x["pass"] for x in checks)
    failed = [x for x in checks if not x["pass"]]

    q45_status = {}
    tests = {
        "Q45-01": "Actual B45K predecessor receipt and raw-hash closure resolve to pinned immutable deck and frozen UEL",
        "Q45-02": "Actual B45K Decision A and canonical allowance identity authenticated; dynamic manifest-hash reservations",
        "Q45-03": "B45K standalone SOLVE contract explicitly registered; generic unregistered SOLVE jobs cannot activate it",
        "Q45-04": "Actual final V3 manifest passes corrected gate and preflight including external-predecessor before empty-dependency exit",
        "Q45-05": "Real PowerShell chain demonstrates review deploy, binding deploy, guard, qsub, PBS verifier and inert solver in order",
        "Q45-06": "Wrong predecessor PBS / compute reservation / controller reservation / receipt hash each prevent submission",
        "Q45-07": "Wrong authorization, consumed allowance, ambiguous prior submission, mismatched operation identity prevent submission",
        "Q45-08": "Missing, stale, overwritten or tampered binding/evidence files prevent solver launch",
        "Q45-09": "Wrong manifest, input deck, UEL, verifier or scientific review digest prevents solver launch",
        "Q45-10": "Independent queued operations cannot overwrite or reuse each other's binding artifacts",
        "Q45-11": "Failed prelaunch verification produces clear terminal failure and no automatic retry",
        "Q45-12": "Existing bootstrap, generic v2 and specialized Case 3 routes + serial-only restriction behaviorally unchanged",
        "Q45-13": "Production replacements have deterministic full hashes, authenticated baseline hashes, bounded receipt format and rollback procedure",
    }
    for qid, test in tests.items():
        ids = q45[qid]
        passed = bool(ids) and all(next(x for x in checks if x["id"] == cid)["pass"] for cid in ids)
        q45_status[qid] = {"test": test, "status": "PASS" if passed else "FAIL",
                           "evidence_checks": ids}

    result = {
        "record": "CASE3_B45K_STANDALONE_SOLVE_V3_QUALIFICATION_RESULT",
        "operation_id": "B45K_STANDALONE_SOLVE_PIN_AND_DEPLOYMENT_CLOSURE_V3",
        "priority": "P0_IMMEDIATE_CRITICAL_PATH",
        "agent": "AGENT 3 (execution controller/runtime specialist)",
        "review_context": {
            "correlation_id": "HND-C22R-ORCH45-20261215-001",
            "decision": "INSUFFICIENT_EVIDENCE",
            "finding_addressed": "ORCH45-A3-02 (B45K pin extension) + targeted Q45-01..13",
            "next_b45k_contract": "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V3.json",
        },
        "mode": "OFFLINE ONLY: 0 new PBS, 0 SSH, no Abaqus, no PBS/qsub, no production deployment, no commit, no PAD",
        "new_pbs_consumed": 0,
        "ssh_contacted": False,
        "production_deployment": False,
        "production_committed": False,
        "pad_published": False,
        "all_checks_pass": all_pass,
        "failed_checks": failed,
        "check_count": len(checks),
        "checks": checks,
        "mandatory_targeted_qualification": q45_status,
        "deployable_files": depl["managed_files"],
        "deployable_diff": {"file": "deployable/DEPLOYMENT.diff", "sha256": depl["diff_sha256"]},
        "rollback": depl["rollback"],
        "deployment_receipt_format": depl["deployment_receipt_format"],
        "handoff_contract": {
            "path": "B45K_PIN_CONTRACT_FOR_AGENT4.json",
            "sha256": sha(HANDOFF),
        },
        "actual_b45k_v3_manifest": {
            "path": str(ACTUAL_V3.relative_to(REPO)).replace("\\", "/"),
            "sha256": sha(ACTUAL_V3),
            "bytes": ACTUAL_V3.stat().st_size,
            "validated_by_corrected_gate": static.get("q45_04_actual_v3_manifest_gate", {}).get("ok"),
            "used_in_positive_chain": True,
        },
        "pin_registry": {
            "contract": "CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1",
            "keys": sorted(gate_mod.CASE3_STANDALONE_SOLVE_PINS),
            "B45K": gate_mod.CASE3_STANDALONE_SOLVE_PINS["B45K"],
        },
        "fixture_identities": fixid,
        "static_checks": static,
        "case_count": len([l for l in expected_labels if l in cases]),
        "cases_summary": {
            label: {
                "counts": c.get("counts"),
                "manifest_source": c.get("manifest_source"),
                "binding_before_qsub": (c.get("order") or {}).get("binding_before_qsub"),
                "review_before_qsub": (c.get("order") or {}).get("review_before_qsub"),
                "sim": {k: (c.get("sim") or {}).get(k) for k in
                        ("sentinel", "solver_files", "rc", "pbs_body_rc", "verifier_verified",
                         "verifier_rejected", "blocked_tag")} if c.get("sim") else None,
                "second_invoke": {k: (c.get("second_invoke") or {}).get(k) for k in
                                  ("rc", "qsub_mock_total", "reserve_total", "solve_receipts_total",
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
            "script": "tests/test_b45k_standalone_solve_v3.py",
            "script_sha256": sha(QDIR / "tests/test_b45k_standalone_solve_v3.py"),
            "fixture_builder": "tests/build_fixture.py",
            "fixture_builder_sha256": sha(QDIR / "tests/build_fixture.py"),
            "deployment_builder": "tests/build_deployment_artifacts.py",
            "deployment_builder_sha256": sha(QDIR / "tests/build_deployment_artifacts.py"),
            "mock_files": {str(p.relative_to(QDIR)).replace("\\", "/"): sha(p)
                           for p in sorted((QDIR / "mock").iterdir()) if p.is_file()},
        },
        "remaining_live_only_limitations_and_blockers": [
            "Real scheduler/PBS transport (qsub/qstat/queue routing) never contacted (0 PBS); HTTP/boundary shims only.",
            "Real compute-node Abaqus/UEL environment, module loads, licence attribution and walltime qualified only in the WSL2 chroot with an inert abaqus sentinel.",
            "Production deployment NOT performed: scripts/hpc byte-identical (hash-verified). Deployment requires independent review approval and exact byte copy per deployable/DEPLOYABLE_FILES.json; then re-hash and archive the deployment receipt.",
            "The genuine B45K scientific review record at dependency_review_path is NOT yet created; the qualification used an explicitly labelled synthetic review fixture bound to the exact manifest hash. Agent 4/coordinator must author the real review record with the schema in B45K_PIN_CONTRACT_FOR_AGENT4.json before production preflight/submission.",
            "Agent 4 final V3 manifest (C1473DC70A94608352F3CCE50D0A88A0E836D266E24AD5244DCB883C2FFD5213) is aligned field-for-field with this published pin. Any later change to Agent 3 pin values, verifier hash or the PBS launch contract requires a versioned re-freeze by Agent 4.",
            "Live VerifyOnly preflight on the real cluster and the single existing B45K forward-solve allowance remain to be executed only after independent deployment approval and all original conditions pass.",
            "Protected job 1424916 was not queried or touched.",
            "Existing C07 standalone pin remains registered and statically validated with the updated verifier hash; full C07 physical execution is outside this B45K closure and remains conditional.",
        ],
        "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    RESULT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    # concise markdown report
    lines = []
    lines.append("# B45K STANDALONE SOLVE PIN AND DEPLOYMENT CLOSURE V3 — QUALIFICATION REPORT")
    lines.append("")
    lines.append("- Operation: `B45K_STANDALONE_SOLVE_PIN_AND_DEPLOYMENT_CLOSURE_V3`")
    lines.append("- Agent: AGENT 3; review basis: `HND-C22R-ORCH45-20261215-001` (decision INSUFFICIENT_EVIDENCE)")
    lines.append("- Mode: OFFLINE ONLY — 0 PBS, 0 SSH, no solver, no production deployment, no commit, no PAD")
    lines.append("- Overall result: **%s** (%d checks, %d failed)" % (
        "PASS" if all_pass else "FAIL", len(checks), len(failed)))
    lines.append("")
    lines.append("## Updated pin registry")
    lines.append("")
    lines.append("`CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1` with explicit keys `C07` (preserved) and `B45K` (new).")
    lines.append("")
    lines.append("| Field | B45K pinned value |")
    lines.append("|---|---|")
    for k in sorted(b45k):
        lines.append("| `%s` | `%s` |" % (k, b45k[k]))
    lines.append("")
    lines.append("Allowance identity derivation: `<KEY>_FORWARD_SOLVE_CONDITIONAL_<granting Decision A correlation>` -> `%s` (max 1, consumed 0)." % ALLOWANCE_ID)
    lines.append("")
    lines.append("## Deployable files")
    lines.append("")
    lines.append("| Target | Status | Baseline SHA-256 | Replacement SHA-256 | Bytes |")
    lines.append("|---|---|---|---|---:|")
    for e in depl["managed_files"]:
        lines.append("| `%s` | %s | `%s` | `%s` | %s |" % (
            e["target_path"], e["status"], e["baseline_sha256"] or "—", e["deployable_sha256"], e["deployable_bytes"]))
    lines.append("")
    lines.append("- Diff SHA-256: `%s`" % depl["diff_sha256"])
    lines.append("- Handoff contract for Agent 4: `B45K_PIN_CONTRACT_FOR_AGENT4.json` SHA-256 `%s`" % sha(HANDOFF))
    lines.append("")
    lines.append("## Q45 targeted qualification")
    lines.append("")
    lines.append("| ID | Status | Evidence checks |")
    lines.append("|---|---|---|")
    for qid in sorted(q45_status):
        lines.append("| %s | %s | %d |" % (qid, q45_status[qid]["status"], len(q45_status[qid]["evidence_checks"])))
    lines.append("")
    lines.append("## Key results")
    lines.append("")
    lines.append("- Positive chain uses the ACTUAL final B45K V3 manifest (`%s`) and ACTUAL final PBS; reservation derived dynamically from the manifest digest (`%s`)." % (
        sha(ACTUAL_V3), res_ids.get("P1_actual_v3_happy_path")))
    lines.append("- %d cases executed across positive, pre-submission negative, post-submission launch-failure and regression groups." % result["case_count"])
    lines.append("- Production `scripts/hpc`, ledgers and v1 deliverable unchanged: %s." % raw.get("production_unchanged"))
    lines.append("- Full check list is in `CASE3_B45K_STANDALONE_SOLVE_V3_QUALIFICATION_RESULT.json`; raw case traces in `evidence/qualification_raw_cases.json`.")
    lines.append("")
    lines.append("## Blockers / next required action")
    lines.append("")
    for lim in result["remaining_live_only_limitations_and_blockers"]:
        lines.append("- " + lim)
    lines.append("")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"result": str(RESULT), "result_sha256": sha(RESULT),
                      "all_checks_pass": all_pass, "checks": len(checks),
                      "failed": failed}, indent=2))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
