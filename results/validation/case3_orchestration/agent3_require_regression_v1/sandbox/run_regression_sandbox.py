"""OFFLINE isolated sandbox for the ORCH50 require()-contract correction (Agent 3).

Guarantees:
  * production files are only READ (hashes verified before AND after),
  * the candidate module is never copied over scripts/hpc/*,
  * the two legacy Package 312 tests are run unmodified against (a) the DEPLOYED
    production preflight module and (b) the CANDIDATE module, in two separate
    child interpreters, using a sys.modules redirect (no file mutation),
  * standalone SOLVE C07/B45K pin predicates and the PBS contract verifier are
    compared between DEPLOYED and CANDIDATE for positive AND negative manifests,
  * no PBS/SSH/scheduler/Abaqus/bridge interaction of any kind.

Usage:
  python run_regression_sandbox.py                 # full sandbox, writes JSON
  python run_regression_sandbox.py --phase run-tests --module candidate
"""
from __future__ import print_function

import hashlib
import importlib.util
import io
import json
import os
import pathlib
import py_compile
import subprocess
import sys
import time
import unittest

HERE = pathlib.Path(__file__).resolve().parent
CAND_DIR = HERE.parent
ROOT = HERE.parents[4]
DEPLOYED_PREFLIGHT = ROOT / "scripts" / "hpc" / "preflight_package49_authorization.py"
DEPLOYED_GATE = ROOT / "scripts" / "hpc" / "mode1_execution_gate.py"
CANDIDATE = CAND_DIR / "candidate" / "preflight_package49_authorization.py"
TEST_MODULE = ROOT / "tests" / "unit" / "test_case3_package312_n2_n3_hpc.py"

DEPLOYED_PREFLIGHT_SHA = "53763DC70FF575758137770CEB63943FC9E06E6235B879044A7E5E6E6988476F"
DEPLOYED_GATE_SHA = "A859659AA37671B79C69D5EB6A185BABA8D02424BE56F4C455290A72CC2530E8"
CANDIDATE_SHA = "DD2A732F4AFE449E7851E543D38A4B906AF42BCF27FFE0EB44B7700178BCAA45"

TARGET_TESTS = [
    "TestPackage312R1MethodCCase3N2N3.test_r2_datacheck_bootstrap_and_end_to_end_mocked_gate",
    "TestPackage312R1MethodCCase3N2N3.test_preflight_detects_missing_runtime_manifest_and_guard",
]

V1_FIX = ROOT / "results/validation/case3_orchestration/agent3_standalone_solve_v1/fixtures"
V3_FIX = ROOT / "results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/fixtures"
C07_MANIFEST = V1_FIX / "C3_PROSP_C07_STANDALONE_SOLVE_AUTHORIZATION.json"
C07_PBS = V1_FIX / "submit_C3_PROSP_C07_SOLVE.pbs"
B45K_MANIFEST = V3_FIX / "C3_B45K_RIKS_SOLVE_STANDALONE_V3_AUTHORIZATION.json"
B45K_PBS = V3_FIX / "submit_C3_B45K_RIKS_SOLVE.pbs"

# Opt-in wrong-field sweep, copied verbatim from the v3 qualification harness
# (agent3_b45k_standalone_solve_v3/tests/test_b45k_standalone_solve_v3.py).
SWEEP_FIELDS = [
    ("external_predecessor_pbs_job_id", "1428729.mmaster02"),
    ("external_predecessor_reservation", "RES-X"),
    ("external_predecessor_controller_reservation", "RES-M1C3-N2-X"),
    ("external_predecessor_executed_manifest", "0" * 64),
    ("external_predecessor_compliance_classification", "OTHER"),
    ("external_predecessor_receipt_file", "OTHER.json"),
    ("external_predecessor_receipt_sha256", "0" * 64),
    ("external_predecessor_outcome_file", "OTHER.json"),
    ("external_predecessor_outcome_sha256", "0" * 64),
    ("external_predecessor_attempt_verification_file", "OTHER.json"),
    ("external_predecessor_attempt_verification_sha256", "0" * 64),
    ("external_predecessor_submission_receipt_file", "OTHER.json"),
    ("external_predecessor_submission_receipt_sha256", "0" * 64),
    ("authorization_correlation_id", "HND-OTHER"),
    ("authorization_review_sha256", "0" * 64),
    ("continuation_review_correlation_id", "HND-OTHER"),
    ("continuation_authorization_review_sha256", "0" * 64),
    ("allowance_id", "OTHER-ALLOWANCE"),
    ("input_sha256", "0" * 64),
    ("uel_sha256", "0" * 64),
    ("operation_id", "OTHER"),
    ("campaign_id", "OTHER"),
    ("remote_run_dir", "/scratchtemp/pr21vyci/runs/other"),
    ("standalone_solve_contract_key", "B45K_UNKNOWN"),
    ("standalone_solve_contract", "CASE3_UNKNOWN_V9"),
]


def sha256_file(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest().upper()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def production_snapshot():
    out = {}
    for p in (DEPLOYED_PREFLIGHT, DEPLOYED_GATE,
              ROOT / "scripts/hpc/Submit-Mode1Batch.ps1",
              ROOT / "scripts/hpc/case3_standalone_solve_binding.py"):
        out[str(p.relative_to(ROOT)).replace("\\", "/")] = sha256_file(p) if p.is_file() else None
    return out


# --------------------------------------------------------------------------- #
# phase: run-tests (child interpreter, one module variant per process)
# --------------------------------------------------------------------------- #
def phase_run_tests(module_variant):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    redirect = None
    if module_variant == "candidate":
        import scripts  # noqa: F401
        import scripts.hpc  # noqa: F401
        cand = load_module("scripts.hpc.preflight_package49_authorization", CANDIDATE)
        scripts.hpc.preflight_package49_authorization = cand
        redirect = {
            "module": cand.__name__,
            "file": cand.__file__,
            "sha256": sha256_file(CANDIDATE),
        }
    test_mod = load_module("pkg312_legacy_test_mod", TEST_MODULE)
    suite = unittest.TestLoader().loadTestsFromNames(TARGET_TESTS, module=test_mod)
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    cases = []
    for kind, entries in (("failure", result.failures), ("error", result.errors)):
        for test, tb in entries:
            cases.append({"kind": kind, "test": str(test), "trace": tb.strip().splitlines()[-1]})
    payload = {
        "module_variant": module_variant,
        "redirect": redirect,
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "ok": result.wasSuccessful(),
        "problems": cases,
        "verbose_log": stream.getvalue(),
    }
    print("SANDBOX_CHILD_JSON=" + json.dumps(payload))
    return 0


# --------------------------------------------------------------------------- #
# static / parity checks (parent process)
# --------------------------------------------------------------------------- #
def check_smoke_compile_import():
    out = {}
    tmp_pyc = HERE / "_pyc_probe"
    tmp_pyc.mkdir(exist_ok=True)
    try:
        compiled = py_compile.compile(str(CANDIDATE), cfile=str(tmp_pyc / "cand.pyc"),
                                      doraise=True)
        out["py_compile"] = {"ok": True, "cfile": str(compiled)}
    except Exception as exc:  # noqa: BLE001
        out["py_compile"] = {"ok": False, "error": repr(exc)}
    cand = load_module("cand_preflight_probe", CANDIDATE)
    prod = load_module("prod_preflight_probe", DEPLOYED_PREFLIGHT)
    gate = load_module("prod_gate_probe", DEPLOYED_GATE)
    src = CANDIDATE.read_text(encoding="utf-8")
    out["import"] = {
        "ok": True,
        "def_require_count": src.count("def require("),
        "require_signature": "%s%s" % (cand.require.__code__.co_varnames[:2],
                                       cand.require.__code__.co_argcount),
        "raise_runtimeerror_on_false": None,
        "case3_pins_dict_identical_to_gate": cand.CASE3_STANDALONE_SOLVE_PINS == gate.CASE3_STANDALONE_SOLVE_PINS,
        "case3_contract_const_identical_to_gate": (
            cand.CASE3_STANDALONE_SOLVE_CONTRACT == gate.CASE3_STANDALONE_SOLVE_CONTRACT
            and cand.CASE3_STANDALONE_SOLVE_VERIFIER_SHA256 == gate.CASE3_STANDALONE_SOLVE_VERIFIER_SHA256
            and cand.CASE3_STANDALONE_SOLVE_VERIFIER_FILE == gate.CASE3_STANDALONE_SOLVE_VERIFIER_FILE),
    }
    try:
        cand.require(False, "probe")
        out["import"]["raise_runtimeerror_on_false"] = "NO RAISE"
    except Exception as exc:  # noqa: BLE001
        out["import"]["raise_runtimeerror_on_false"] = type(exc).__name__ + ": " + str(exc)
    try:
        cand.require(True, "probe")
        out["import"]["require_true_noop"] = True
    except Exception as exc:  # noqa: BLE001
        out["import"]["require_true_noop"] = "RAISED " + repr(exc)
    # every `require(` call inside the module resolves to the single definition
    out["import"]["require_call_sites"] = src.count("require(") - src.count("def require(")
    out["import"]["error_contract"] = (
        "RuntimeError" if out["import"]["raise_runtimeerror_on_false"].startswith("RuntimeError") else "MISMATCH")
    return out


def _probe_pin(mod, manifest):
    try:
        key, pin = mod.case3_standalone_solve_pin(manifest)
        return {"outcome": "OK", "key": key, "pin_keys": sorted(pin) if pin else None}
    except Exception as exc:  # noqa: BLE001
        return {"outcome": "RAISED", "type": type(exc).__name__, "message": str(exc)}


def _loadj(path):
    with pathlib.Path(path).open(encoding="utf-8-sig") as fh:
        return json.load(fh)


def check_standalone_predicate_parity():
    cand = sys.modules["cand_preflight_probe"]
    prod = sys.modules["prod_preflight_probe"]
    gate = sys.modules["prod_gate_probe"]
    verifier_sha = prod.CASE3_STANDALONE_SOLVE_VERIFIER_SHA256.lower()
    results = {}

    manifests = {}
    for tag, path in (("C07", C07_MANIFEST), ("B45K", B45K_MANIFEST)):
        man = _loadj(path)
        man.setdefault("files", {})["case3_standalone_solve_binding.py"] = verifier_sha
        manifests[tag] = man

    positives = {}
    for tag, man in manifests.items():
        p = _probe_pin(prod, man)
        c = _probe_pin(cand, man)
        g = _probe_pin(gate, man)
        positives[tag] = {
            "deployed": p, "candidate": c, "gate": g,
            "identical_to_deployed": p == c,
            "identical_to_gate": c == g,
            "activated_expected_key": c.get("key") == tag,
        }
    results["positives"] = positives

    negatives = {}
    mismatched = []
    type_transitions = {}
    base = manifests["B45K"]
    for field, value in SWEEP_FIELDS:
        man = json.loads(json.dumps(base))
        man[field] = value
        p = _probe_pin(prod, man)
        c = _probe_pin(cand, man)
        same_message = (p.get("outcome") == c.get("outcome") == "RAISED"
                        and p.get("message") == c.get("message"))
        pair = "%s->%s" % (p.get("type"), c.get("type"))
        type_transitions[pair] = type_transitions.get(pair, 0) + 1
        negatives["B45K/" + field] = {
            "deployed_type": p.get("type"), "candidate_type": c.get("type"),
            "message": c.get("message"), "same_message": same_message,
            "still_fail_closed": c.get("outcome") == "RAISED",
        }
        if not same_message:
            mismatched.append("B45K/" + field)
    # partial opt-in (historical B45K V2 marker) must stay fail-closed
    partial = json.loads(json.dumps(base))
    partial["standalone_solve_contract"] = "CASE3_UNKNOWN_V9"
    p = _probe_pin(prod, partial)
    c = _probe_pin(cand, partial)
    negatives["B45K/partial_opt_in_contract_marker"] = {
        "deployed_type": p.get("type"), "candidate_type": c.get("type"),
        "message": c.get("message"),
        "same_message": p.get("message") == c.get("message"),
        "still_fail_closed": c.get("outcome") == "RAISED",
    }
    # generic (no opt-in) manifest must NOT activate -> (None, None), no raise
    generic = json.loads(json.dumps(base))
    for k in list(generic):
        if k.startswith(("external_predecessor_", "standalone_")):
            generic.pop(k)
    pg, cg, gg = _probe_pin(prod, generic), _probe_pin(cand, generic), _probe_pin(gate, generic)
    results["generic_not_activated"] = {
        "deployed": pg, "candidate": cg, "gate": gg,
        "ok": cg == pg == gg and cg.get("outcome") == "OK" and cg.get("key") is None,
    }
    results["negatives_summary"] = {
        "cases": len(negatives),
        "all_fail_closed": all(v["still_fail_closed"] for v in negatives.values()),
        "all_messages_identical_to_deployed": not mismatched,
        "message_mismatches": mismatched,
        "type_transitions": type_transitions,
    }
    results["negatives"] = negatives
    return results


def check_pbs_contract_parity():
    cand = sys.modules["cand_preflight_probe"]
    prod = sys.modules["prod_preflight_probe"]
    verifier_sha = prod.CASE3_STANDALONE_SOLVE_VERIFIER_SHA256.lower()
    out = {}
    for tag, mpath, pbs in (("C07", C07_MANIFEST, C07_PBS), ("B45K", B45K_MANIFEST, B45K_PBS)):
        man = _loadj(mpath)
        man.setdefault("files", {})["case3_standalone_solve_binding.py"] = verifier_sha
        try:
            key, pin = prod.case3_standalone_solve_pin(man)
        except Exception as exc:  # noqa: BLE001
            out[tag] = {"ok": False, "error": "pin: " + repr(exc)}
            continue
        text = pathlib.Path(pbs).read_text(encoding="utf-8")
        entry = {"pin_key": key}
        for name, mod in (("deployed", prod), ("candidate", cand)):
            try:
                idx = mod.verify_standalone_pbs_contract(text, pin)
                entry[name] = {"ok": True, "indices": list(idx)}
            except Exception as exc:  # noqa: BLE001
                entry[name] = {"ok": False, "type": type(exc).__name__, "message": str(exc)}
        # negative: strip the fail-closed verifier invocation line
        stripped = "\n".join(ln for ln in text.splitlines()
                             if not (pin["verifier_file"] in ln and "python3" in ln))
        negs = {}
        for name, mod in (("deployed", prod), ("candidate", cand)):
            try:
                mod.verify_standalone_pbs_contract(stripped, pin)
                negs[name] = {"raised": False}
            except Exception as exc:  # noqa: BLE001
                negs[name] = {"raised": True, "type": type(exc).__name__, "message": str(exc)}
        entry["negative_verifier_removed"] = negs
        entry["positive_same"] = (entry["deployed"].get("ok") is True
                                  and entry["deployed"] == entry["candidate"])
        entry["negative_same_message"] = (
            negs["deployed"].get("message") == negs["candidate"].get("message")
            and negs["candidate"].get("raised") is True
            and negs["candidate"].get("type") == "RuntimeError")
        out[tag] = entry
    return out


def run_child(module_variant):
    proc = subprocess.run(
        [sys.executable, str(pathlib.Path(__file__).resolve()),
         "--phase", "run-tests", "--module", module_variant],
        cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        universal_newlines=True, timeout=900,
    )
    payload = None
    for line in proc.stdout.splitlines():
        if line.startswith("SANDBOX_CHILD_JSON="):
            payload = json.loads(line.split("=", 1)[1])
    return {
        "returncode": proc.returncode,
        "payload": payload,
        "stderr_tail": proc.stderr[-2000:],
    }


def main():
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    before = production_snapshot()
    out = {
        "sandbox": "agent3_require_regression_v1 / OFFLINE only (0 PBS, no SSH, no scheduler, no Abaqus, no bridge)",
        "started_utc": started,
        "production_before": before,
        "hashes": {
            "deployed_preflight_sha256": sha256_file(DEPLOYED_PREFLIGHT),
            "deployed_gate_sha256": sha256_file(DEPLOYED_GATE),
            "candidate_sha256": sha256_file(CANDIDATE),
        },
        "hash_expectations": {
            "deployed_preflight_matches_orch49": sha256_file(DEPLOYED_PREFLIGHT) == DEPLOYED_PREFLIGHT_SHA,
            "deployed_gate_matches_orch49": sha256_file(DEPLOYED_GATE) == DEPLOYED_GATE_SHA,
            "candidate_matches_build": sha256_file(CANDIDATE) == CANDIDATE_SHA,
        },
    }
    out["smoke"] = check_smoke_compile_import()
    out["standalone_predicate_parity"] = check_standalone_predicate_parity()
    out["pbs_contract_parity"] = check_pbs_contract_parity()
    out["legacy_tests_deployed_module"] = run_child("production")
    out["legacy_tests_candidate_module"] = run_child("candidate")
    after = production_snapshot()
    out["production_after"] = after
    out["production_byte_unchanged"] = (before == after)
    out["deployed_preflight_still_orch49_sha"] = sha256_file(DEPLOYED_PREFLIGHT) == DEPLOYED_PREFLIGHT_SHA

    dep = out["legacy_tests_deployed_module"]["payload"] or {}
    cand = out["legacy_tests_candidate_module"]["payload"] or {}
    out["verdict"] = {
        "deployed_legacy_tests_fail_as_reported": (
            dep.get("ok") is False
            and dep.get("tests_run") == 2
            and len(dep.get("problems", [])) == 2
            and all("ValueError" in str(p.get("trace", "")) for p in dep.get("problems", []))),
        "candidate_legacy_tests_pass": (cand.get("ok") is True and cand.get("tests_run") == 2),
        "smoke_ok": (out["smoke"]["py_compile"]["ok"]
                     and out["smoke"]["import"]["def_require_count"] == 1
                     and out["smoke"]["import"]["error_contract"] == "RuntimeError"
                     and out["smoke"]["import"]["case3_pins_dict_identical_to_gate"]
                     and out["smoke"]["import"]["case3_contract_const_identical_to_gate"]),
        "standalone_positives_identical": all(
            v["identical_to_deployed"] and v["identical_to_gate"] and v["activated_expected_key"]
            for v in out["standalone_predicate_parity"]["positives"].values()),
        "standalone_negatives_fail_closed_and_message_identical": (
            out["standalone_predicate_parity"]["negatives_summary"]["all_fail_closed"]
            and out["standalone_predicate_parity"]["negatives_summary"]["all_messages_identical_to_deployed"]),
        "generic_not_activated_ok": out["standalone_predicate_parity"]["generic_not_activated"]["ok"],
        "pbs_contract_parity_ok": all(
            v.get("positive_same") and v.get("negative_same_message")
            for v in out["pbs_contract_parity"].values()),
        "production_byte_unchanged": out["production_byte_unchanged"],
        "deployed_preflight_still_orch49_sha": out["deployed_preflight_still_orch49_sha"],
    }
    out["all_ok"] = all(out["verdict"].values())
    out["finished_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    (HERE / "SANDBOX_RESULT.json").write_text(
        json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(out["verdict"], indent=2, sort_keys=True))
    print("ALL_OK", out["all_ok"])
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    if "--phase" in sys.argv:
        idx = sys.argv.index("--phase")
        phase = sys.argv[idx + 1]
        if phase == "run-tests":
            variant = sys.argv[sys.argv.index("--module") + 1]
            sys.exit(phase_run_tests(variant))
        raise SystemExit("unknown phase: " + phase)
    sys.exit(main())
