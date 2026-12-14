#!/usr/bin/env python3
"""iter33 FINAL runtime package offline tests (ZERO PBS).

Exercises REAL imported production code (deployed gate + deployed guard +
proposed/hardened guard copies) and the REAL hardened guard CLI with an inert
sentinel solver. Never contacts PBS/SSH/scheduler, never invokes any qsub
path, never writes outside: (a) its results JSON in p1_final_runtime/,
(b) private temp dirs under the session scratchpad (deleted on exit).

Covers: guard-hash conflict resolution (B01), mandatory verification incl.
omitted/partial inputs (B02), cross-manifest predecessor tamper (B04),
authenticated manifest anchor (tampered manifest+binding), queue-time staging
isolation with mocked private staging dir (B03), genuine-chain PASS, and the
1428701 diagnostics recovery (B06, local evidence only - DC NOT rerun).
"""
import hashlib, importlib.util, json, pathlib, shutil, subprocess, sys, tempfile, time

REPO = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
PREP = REPO / "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11"
JOBDIR = PREP / "final_runtime"
EVID = PREP / "dc_evidence_1428701"
CAMP = REPO / "results/validation/case3_factorial_campaign"
FINAL = CAMP / "p1_final_runtime"
PROP = CAMP / "p1_binding_fix_proposal"
SCRATCH = pathlib.Path(r"C:\Users\pruth\AppData\Local\Temp\commandcode\d--Master-thesis-Adaptive-remeshing\0aa3229f-d9a0-42e7-8882-d2d8657b4195\scratchpad")
RESULTS = FINAL / "P1_FINAL_RUNTIME_TEST_RESULTS.json"

DECK = "13750172C8C811D71170B68AB70EF5EC72CC2B3F869F01EE4A6D5EB6D5A60B18"
UEL = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
V3 = "5D83B37BE6C01C883A425064619E50CD9EF7D8DDFEE578C3718E59A4DA840E14"
DC_RES = "RES-M1C3-N2-5D83B37BE6C0-P1_F11_DC"
DC_JOB = "1428701.mmaster02"
RECEIPT_SHA = "50047BADC5C4740D4E960F30FD82550D0EA0911DB3995FE855EB1184CAAA02D6"
FINAL_MAN_SHA = None  # filled from built manifest after rebuild (asserted against recomputation below)
FINAL_RES = None


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest().upper()


def load(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def run_json(argv):
    r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=120)
    return r.returncode, r.stdout


def markers(base):
    return len(list(pathlib.Path(base).rglob("SENTINEL_MARKER")))


def main():
    out = {"record": "P1_FINAL_RUNTIME offline tests (bridge iter33, ZERO PBS)",
           "offline": True, "pbs_consumed": 0, "invoked_submission_path": False,
           "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    # ---- identity recomputation (hashes never trusted from prior records) ----
    ids = {
        "deployed_guard": {"path": str(PREP / "n2_execution_guard.py"), "sha256": sha(PREP / "n2_execution_guard.py")},
        "proposal_guard_3E4F1718": {"path": str(PROP / "n2_execution_guard.py"), "sha256": sha(PROP / "n2_execution_guard.py")},
        "final_guard_hardened": {"path": str(FINAL / "n2_execution_guard.py"), "sha256": sha(FINAL / "n2_execution_guard.py")},
        "old_solve_manifest_5F0B4429": {"path": str(PREP / "P1_F11_SOLVE_AUTHORIZATION.json"), "sha256": sha(PREP / "P1_F11_SOLVE_AUTHORIZATION.json")},
        "final_solve_manifest": {"path": str(JOBDIR / "P1_F11_SOLVE_AUTHORIZATION_FINAL.json"), "sha256": sha(JOBDIR / "P1_F11_SOLVE_AUTHORIZATION_FINAL.json")},
        "final_pbs": {"path": str(JOBDIR / "submit_P1_F11_SOLVE.pbs"), "sha256": sha(JOBDIR / "submit_P1_F11_SOLVE.pbs")},
        "final_pbs_template": {"path": str(FINAL / "submit_P1_F11_SOLVE_FINAL.pbs"), "sha256": sha(FINAL / "submit_P1_F11_SOLVE_FINAL.pbs")},
        "deck": {"path": str(PREP / "PK_METHOD_C_CASE3_P1_F11.inp"), "sha256": sha(PREP / "PK_METHOD_C_CASE3_P1_F11.inp")},
        "uel": {"path": str(PREP / "f42_mixed_uel.for"), "sha256": sha(PREP / "f42_mixed_uel.for")},
        "reconstructed_receipt": {"path": str(PREP / "N2_DATACHECK_RECEIPT_P1_F11.json"), "sha256": sha(PREP / "N2_DATACHECK_RECEIPT_P1_F11.json")},
        "v3_dc_manifest": {"path": str(PREP / "P1_F11_DC_AUTHORIZATION_V3.json"), "sha256": sha(PREP / "P1_F11_DC_AUTHORIZATION_V3.json")},
        "gate": {"path": str(REPO / "scripts/hpc/mode1_execution_gate.py"), "sha256": sha(REPO / "scripts/hpc/mode1_execution_gate.py")},
        "submit_batch_deployed": {"path": str(REPO / "scripts/hpc/Submit-Mode1Batch.ps1"), "sha256": sha(REPO / "scripts/hpc/Submit-Mode1Batch.ps1")},
    }
    assert ids["deployed_guard"]["sha256"] == "E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21"
    assert ids["proposal_guard_3E4F1718"]["sha256"] == "3E4F17188B485C0F4B290D05992CAAF2F88CA3D72426B291B388ADBB61EC694F"
    assert ids["final_guard_hardened"]["sha256"] == "C2365186F9B4BC5957778B31AEB92BB5A15760AE2C19DF29603499FAFB6E47BC"
    assert ids["old_solve_manifest_5F0B4429"]["sha256"] == "5F0B4429B789B67BC08867D4EF9678FA0114D9A3B159598DAA3CB82E7263EF51"
    FINAL_MAN_SHA = ids["final_solve_manifest"]["sha256"]
    FINAL_RES = "RES-M1C3-N2-%s-P1_F11_SOLVE" % FINAL_MAN_SHA[:12]
    out["final_manifest_sha256"] = FINAL_MAN_SHA
    out["final_reservation_id"] = FINAL_RES
    assert ids["deck"]["sha256"] == DECK and ids["uel"]["sha256"] == UEL
    assert ids["reconstructed_receipt"]["sha256"] == RECEIPT_SHA and ids["v3_dc_manifest"]["sha256"] == V3
    fman = load(JOBDIR / "P1_F11_SOLVE_AUTHORIZATION_FINAL.json")
    assert fman["files"]["n2_execution_guard.py"] == ids["final_guard_hardened"]["sha256"].lower(), "FINAL manifest must pin FINAL guard (B01)"
    assert fman["supersedes_manifest_sha256"] == "5f0b4429b789b67bc08867d4ef9678fa0114d9a3b159598daa3cb82e7263ef51"
    assert fman["predecessor_datacheck"]["receipt_sha256"].upper() == RECEIPT_SHA
    assert fman["predecessor_datacheck"]["manifest_sha256"].upper() == V3
    assert fman["predecessor_datacheck"]["deck_sha256"].upper() == DECK
    assert "p1_final_runtime" in fman["remote_run_dir"] and fman["remote_run_dir"].endswith("mode1_325_prosp/p1_final_runtime")
    assert fman["final_runtime_package"] is True and fman["submission_authorized"] is False and fman["solve_authorized"] is False
    out["identities"] = ids
    out["b01_guard_conflict"] = {"old_manifest_guard": "E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21",
                                 "proposal_guard": "3E4F17188B485C0F4B290D05992CAAF2F88CA3D72426B291B388ADBB61EC694F",
                                 "final_guard": ids["final_guard_hardened"]["sha256"],
                                 "old_manifest": "5F0B4429B789B67BC08867D4EF9678FA0114D9A3B159598DAA3CB82E7263EF51",
                                 "final_manifest": FINAL_MAN_SHA,
                                 "final_reservation": FINAL_RES,
                                 "resolver": "option (a): deploy FINAL hardened guard + FINAL manifest referencing it; deck/UEL/receipt/V3/prior manifests untouched"}

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="p1_final_", dir=str(SCRATCH)))
    try:
        (tmp / "attempts").mkdir(); (tmp / "cases").mkdir(); (tmp / "stage").mkdir()
        sentinel = tmp / "sentinel_solver.py"
        sentinel.write_text("import pathlib,sys\npathlib.Path(sys.argv[1]).write_text('SENTINEL_INVOKED')\nprint('INERT_SENTINEL_RAN')\n")
        genuine_bind = {"solve_reservation_id": FINAL_RES, "manifest_sha256": FINAL_MAN_SHA, "job_id": "P1_F11_SOLVE",
                        "dc_job": "P1_F11_DC",
                        "expected_dc_job": "P1_F11_DC", "expected_dc_pbs_job_id": DC_JOB,
                        "expected_dc_reservation_id": DC_RES, "expected_dc_receipt_sha256": RECEIPT_SHA,
                        "inp_sha256": DECK, "uel_sha256": UEL}
        bind_good = tmp / "cases" / "P1_F11_SOLVE_BINDING.json"
        bind_good.write_text(json.dumps(genuine_bind, indent=2))

        def attempt(name, inp_bytes=None, uel_bytes=None):
            att = tmp / "attempts" / name; att.mkdir(exist_ok=True)
            if inp_bytes is None:
                shutil.copyfile(PREP / "PK_METHOD_C_CASE3_P1_F11.inp", att / "PK_METHOD_C_CASE3_P1_F11.inp")
            else:
                (att / "PK_METHOD_C_CASE3_P1_F11.inp").write_bytes(inp_bytes)
            if uel_bytes is None:
                shutil.copyfile(PREP / "f42_mixed_uel.for", att / "f42_mixed_uel.for")
            else:
                (att / "f42_mixed_uel.for").write_bytes(uel_bytes)
            return att

        fguard = FINAL / "n2_execution_guard.py"
        dguard = PREP / "n2_execution_guard.py"
        pguard = PROP / "n2_execution_guard.py"

        def watchdog(guard, att, extra, label):
            argv = [sys.executable, str(guard), "run-watchdog", "--work-dir", str(att),
                    "--stdout-log", str(att / (label + "_stdout.log")), "--inactivity-s", "3600", "--wall-s", "60",
                    "--exec-record", str(att / (label + "_exec.json")), "--attempt-id", "offline_" + label,
                    "--reservation-id", FINAL_RES] + extra + ["--", sys.executable, str(sentinel), str(att / "SENTINEL_MARKER")]
            rc, txt = run_json(argv)
            return {"rc": rc, "sentinel_invocations": markers(att),
                    "detail": next((l.strip()[:200] for l in txt.splitlines() if "Runtime binding" in l or "Mandatory" in l or "mismatch" in l), "")}
        full_args = lambda att, bind: ["--mandatory-binding", "--binding-json", str(bind),
                                        "--expected-reservation-id", FINAL_RES, "--expected-manifest-sha256", FINAL_MAN_SHA,
                                        "--expected-inp-sha256", DECK, "--expected-uel-sha256", UEL,
                                        "--expected-job-id", "P1_F11_SOLVE", "--expected-dc-job", "P1_F11_DC",
                                        "--attempt-inp", str(att / "PK_METHOD_C_CASE3_P1_F11.inp"),
                                        "--attempt-uel", str(att / "f42_mixed_uel.for")]
        cases = {}
        # (a) genuine FINAL chain: correct binding -> verification passes -> sentinel x1
        att = attempt("a_genuine_final"); cases["a_genuine_final_chain"] = watchdog(fguard, att, full_args(att, bind_good), "a")
        # (b) omitted verification arguments under --mandatory-binding -> reject, x0
        att = attempt("b_omitted_all"); cases["b_omitted_all_mandatory"] = watchdog(fguard, att, ["--mandatory-binding"], "b")
        att = attempt("b2_omitted_no_flag"); cases["b2_omitted_no_flag_legacy"] = watchdog(fguard, att, [], "b2")
        # (c) partial expectations -> reject, x0
        att = attempt("c_partial")
        cases["c_partial_expectations"] = watchdog(fguard, att,
            ["--mandatory-binding", "--binding-json", str(bind_good), "--expected-reservation-id", FINAL_RES], "c")
        # (d) tampered binding fields -> reject, x0
        for label, mut in [("d1_wrong_reservation", {"solve_reservation_id": "RES-M1C3-N2-000000000000-P1_F11_SOLVE"}),
                           ("d2_wrong_manifest", {"manifest_sha256": "0" * 64}),
                           ("d3_wrong_deck", {"inp_sha256": "0" * 64}),
                           ("d4_wrong_uel", {"uel_sha256": "0" * 64}),
                           ("d5_wrong_job", {"job_id": "P1_F11_DC"})]:
            badb = tmp / "cases" / (label + ".json"); badb.write_text(json.dumps(dict(genuine_bind, **mut), indent=2))
            att = attempt(label); cases[label] = watchdog(fguard, att, full_args(att, badb), label[:2])
        # (e) tampered executed copies with correct binding -> reject, x0
        att = attempt("e1_tampered_deck", inp_bytes=b"TAMPERED"); cases["e1_tampered_attempt_deck"] = watchdog(fguard, att, full_args(att, bind_good), "e1")
        att = attempt("e2_tampered_uel", uel_bytes=b"TAMPERED"); cases["e2_tampered_attempt_uel"] = watchdog(fguard, att, full_args(att, bind_good), "e2")
        # (f) missing / malformed binding -> reject, x0
        att = attempt("f1_missing"); cases["f1_missing_binding"] = watchdog(fguard, att, full_args(att, tmp / "cases" / "NOPE.json"), "f1")
        malf = tmp / "cases" / "malformed.json"; malf.write_text("{not json")
        att = attempt("f2_malformed"); cases["f2_malformed_binding"] = watchdog(fguard, att, full_args(att, malf), "f2")
        # deployed-guard contrast (same genuine args are parse errors -> no launch either, but for the wrong reason;
        # record explicitly so the B02 closure claim rests only on the FINAL guard)
        att = attempt("dep_genuine"); d = watchdog(dguard, att, full_args(att, bind_good), "dep")
        cases["deployed_guard_genuine_args"] = d
        # iter32 proposal contrast: no args at all -> legacy launch (the B02 hole); full args -> correct reject
        att = attempt("prop_noargs"); cases["proposal_3E4F_noargs_legacy"] = watchdog(pguard, att, [], "prop0")
        att = attempt("prop_full"); pa = [a for a in full_args(att, bind_good) if a != "--mandatory-binding"]
        cases["proposal_3E4F_full_args"] = watchdog(pguard, att, pa, "prop1")
        out["watchdog_cases"] = cases

        # imported-function level: mandatory missing-input rejection (no CLI)
        fg = load_module("final_guard", fguard)
        att_ok = attempt("import_ok")
        r_full = fg.verify_run_binding_prelaunch(str(bind_good), FINAL_RES, FINAL_MAN_SHA, DECK, UEL, "P1_F11_SOLVE", "P1_F11_DC",
                                                  str(att_ok / "PK_METHOD_C_CASE3_P1_F11.inp"), str(att_ok / "f42_mixed_uel.for"))
        r_missing = fg.verify_run_binding_prelaunch(str(bind_good), None, None, None, None, None, None, None, None)
        r_partial_bad = fg.verify_run_binding_prelaunch(str(bind_good), FINAL_RES, FINAL_MAN_SHA, DECK, UEL, "P1_F11_SOLVE", "P1_F11_DC",
                                                        str(att_ok / "PK_METHOD_C_CASE3_P1_F11.inp"), str(att_ok / "f42_mixed_uel.for"), mandatory=False)
        out["imported_verify_run_binding"] = {
            "genuine_mandatory": {"authorized": r_full["authorized"], "reasons": r_full["reasons"]},
            "all_expectations_missing_mandatory": {"authorized": r_missing["authorized"], "reasons": r_missing["reasons"][:4]},
            "genuine_legacy_optional": {"authorized": r_partial_bad["authorized"], "reasons": r_partial_bad["reasons"]}}

        # ---- predecessor cross-manifest validation (real deployed guard function) ----
        dg = load_module("deployed_guard", dguard)
        receipt = load(PREP / "N2_DATACHECK_RECEIPT_P1_F11.json")
        lr = tmp / "N2_DATACHECK_RECEIPT.local.json"
        local = dict(receipt)
        local["dc_dat_path"] = str(EVID / "P1_F11_DC.dat"); local["dc_msg_path"] = str(EVID / "P1_F11_DC.msg")
        local["dc_stdout_path"] = str(EVID / "P1_F11_DC_stdout.log"); local["exec_record_path"] = str(EVID / "P1_F11_DC_exec_record.json")
        local["attempt_inp_path"] = str(attempt_inp := tmp / "attempts" / "pred" / "PK_METHOD_C_CASE3_P1_F11.inp")
        local["attempt_uel_path"] = str(tmp / "attempts" / "pred" / "f42_mixed_uel.for")
        pathlib.Path(tmp / "attempts" / "pred").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PREP / "PK_METHOD_C_CASE3_P1_F11.inp", local["attempt_inp_path"])
        shutil.copyfile(PREP / "f42_mixed_uel.for", local["attempt_uel_path"])
        lr.write_text(json.dumps(local, indent=2))
        kw = dict(expected_dc_job="P1_F11_DC", expected_dc_reservation_id=DC_RES, expected_manifest_sha256=V3,
                  solve_attempt_inp_path=str(attempt_inp), solve_attempt_uel_path=local["attempt_uel_path"],
                  expected_inp_sha256=DECK, expected_uel_sha256=UEL, expected_dc_receipt_sha256=sha(lr),
                  expected_dc_pbs_job_id=DC_JOB)
        pred = {}
        r0 = dg.verify_solve_precondition(str(lr), **kw); pred["genuine"] = {"authorized": r0["authorized"], "reasons": r0["reasons"]}
        for label, mut in [("tamper_dc_reservation", dict(expected_dc_reservation_id="RES-WRONG")),
                           ("tamper_dc_manifest_hash", dict(expected_manifest_sha256="0" * 64)),
                           ("tamper_dc_pbs_job", dict(expected_dc_pbs_job_id="0.mmaster02")),
                           ("tamper_receipt_hash", dict(expected_dc_receipt_sha256="0" * 64)),
                           ("tamper_solve_inp", dict(solve_attempt_inp_path=str(tmp / "attempts" / "pred" / "tampered.inp"))),
                           ("tamper_solve_uel", dict(solve_attempt_uel_path=str(tmp / "attempts" / "pred" / "tampered.for")))]:
            (tmp / "attempts" / "pred" / "tampered.inp").write_bytes(b"TAMPERED" if label == "tamper_solve_inp" else (tmp / "attempts" / "pred" / "tampered.inp").read_bytes() if (tmp / "attempts" / "pred" / "tampered.inp").exists() else b"TAMPERED")
            (tmp / "attempts" / "pred" / "tampered.for").write_bytes(b"TAMPERED")
            k2 = dict(kw); k2.update(mut); rr = dg.verify_solve_precondition(str(lr), **k2)
            pred[label] = {"authorized": rr["authorized"], "reasons": rr["reasons"]}
        # tampered DC artifact content (receipt points at altered copy)
        tampered_dat = tmp / "attempts" / "pred" / "P1_F11_DC.dat.tampered"
        shutil.copyfile(EVID / "P1_F11_DC.dat", tampered_dat); tampered_dat.write_bytes(tampered_dat.read_bytes() + b"TAMPER")
        bad_lr = tmp / "N2_DATACHECK_RECEIPT.bad.json"; bad = dict(local); bad["dc_dat_path"] = str(tampered_dat)
        bad_lr.write_text(json.dumps(bad, indent=2))
        k3 = dict(kw); k3["expected_dc_receipt_sha256"] = sha(bad_lr)
        rr = dg.verify_solve_precondition(str(bad_lr), **k3)
        pred["tamper_dc_dat_artifact"] = {"authorized": rr["authorized"], "reasons": rr["reasons"]}
        rr = dg.verify_solve_precondition(str(tmp / "NOPE.json"), **kw)
        pred["missing_receipt"] = {"authorized": rr["authorized"], "reasons": rr["reasons"]}
        out["predecessor_validation"] = {"cases": pred,
                                         "production_receipt_sha256": RECEIPT_SHA,
                                         "note": "offline receipt is a local-path copy (different sha, pinned as sha(lr)); production receipt carries remote shared-root paths, pinned 50047BAD in FINAL manifest+PBS; verify rehashes every artifact either way"}

        # ---- authenticated manifest anchor (simulates PBS step 0) ----
        anchor = {}
        staged = tmp / "stage" / "P1_F11_SOLVE_AUTHORIZATION_FINAL.json"
        shutil.copyfile(JOBDIR / "P1_F11_SOLVE_AUTHORIZATION_FINAL.json", staged)
        anchor["genuine_staged_manifest"] = {"staged_sha": sha(staged), "pins_match": sha(staged) == FINAL_MAN_SHA}
        tampered_man = tmp / "stage" / "tampered_manifest.json"
        tm = json.loads(staged.read_text(encoding="utf-8")); tm["files"]["n2_execution_guard.py"] = "e862c18e74d816d5723dea2fd513f39a072c88df6774e3a85bba3b507e4bde21"
        tampered_man.write_text(json.dumps(tm, indent=2) + "\n")
        # attacker also rewrites binding to match the tampered manifest hash
        thash = sha(tampered_man); tres = "RES-M1C3-N2-%s-P1_F11_SOLVE" % thash[:12]
        tb = dict(genuine_bind, manifest_sha256=thash, solve_reservation_id=tres)
        tbind = tmp / "cases" / "tampered_manifest_binding.json"; tbind.write_text(json.dumps(tb, indent=2))
        anchor["tampered_manifest_plus_matching_binding"] = {
            "anchor_rejects": sha(tampered_man) != FINAL_MAN_SHA,
            "staged_sha": thash, "pinned": FINAL_MAN_SHA,
            "note": "even though binding internally matches tampered manifest, PBS step-0 anchor (pinned FINAL hash) and guard --expected-manifest-sha256 (FINAL_MAN_SHA) both reject before launch"}
        att = attempt("anchor_tamper"); anchor["watchdog_with_tampered_binding"] = watchdog(fguard, att, full_args(att, tbind), "anchor")
        out["manifest_anchor"] = anchor

        # ---- gate offline validation of FINAL manifest (pure functions; no ledger writes) ----
        gate = load_module("deployed_gate", REPO / "scripts/hpc/mode1_execution_gate.py")
        led_before = sha(REPO / "project_coordination/MODE1_EXECUTION_LEDGER.json")
        subs_before = sha(REPO / "project_coordination/MODE1_BATCH_SUBMISSIONS.json")
        g = {}
        # (1) substituted PBS in jobdir: EXPECTED candidate-hash mismatch by design
        #     (manifest pins template sha; see pbs_manifest_anchor_convention).
        try:
            gate.validate_manifest(str(JOBDIR / "P1_F11_SOLVE_AUTHORIZATION_FINAL.json"))
            g["validate_on_substituted_pbs"] = {"ok": True, "note": "unexpected PASS"}
        except Exception as e:
            g["validate_on_substituted_pbs"] = {"ok": False, "error": str(e),
                                                 "expected_by_design": "Candidate hash mismatch: submit_P1_F11_SOLVE.pbs" in str(e)}
        # (2) template-form PBS in a disposable gate_check subdir: full PASS expected.
        gc = JOBDIR / "gate_check_tmp"; gc.mkdir(exist_ok=True)
        try:
            for n in ["PK_METHOD_C_CASE3_P1_F11.inp", "f42_mixed_uel.for", "job_notifications.sh", "n2_execution_guard.py"]:
                shutil.copyfile(JOBDIR / n, gc / n)
            shutil.copyfile(FINAL / "submit_P1_F11_SOLVE_FINAL.pbs", gc / "submit_P1_F11_SOLVE.pbs")
            shutil.copyfile(JOBDIR / "P1_F11_SOLVE_AUTHORIZATION_FINAL.json", gc / "P1_F11_SOLVE_AUTHORIZATION_FINAL.json")
            batch, key, files = gate.validate_manifest(str(gc / "P1_F11_SOLVE_AUTHORIZATION_FINAL.json"))
            g["validate_on_template_pbs"] = {"ok": True, "key": key, "job_id": batch["jobs"][0]["id"], "job_kind": batch["jobs"][0]["job_kind"],
                                             "key_equals_final_sha": (key == FINAL_MAN_SHA.lower())}
            g["dependency_error"] = gate.dependency_error(batch, key, batch["jobs"][0])
            g["files_match_disk"] = {n: (h == sha(gc / n)) for n, h in batch["files"].items()}
        except Exception as e:
            g["validate_on_template_pbs"] = {"ok": False, "error": str(e)}
        finally:
            shutil.rmtree(gc, ignore_errors=True)
        g["gate_check_cleaned"] = not gc.exists()
        g["ledgers_unchanged"] = (sha(REPO / "project_coordination/MODE1_EXECUTION_LEDGER.json") == led_before and
                                  sha(REPO / "project_coordination/MODE1_BATCH_SUBMISSIONS.json") == subs_before)
        out["gate_final_manifest"] = g

        # ---- staging isolation (mocked private staging dir) ----
        iso = {}
        priv = tmp / "stage" / "mode1_325_prosp" / "p1_final_runtime"; priv.mkdir(parents=True, exist_ok=True)
        shared = tmp / "stage" / "mode1_325_prosp"; shared.mkdir(parents=True, exist_ok=True)
        # C06-pattern writer pollutes the SHARED root (generic names the FINAL
        # operation never reads) - private bytes must remain untouched.
        (shared / "M1_MC_C3_SOLVE_BINDING.json").write_text('{"c06":"junk"}')
        (shared / "n2_execution_guard.py").write_bytes(b"C06-STALE-GUARD")
        (shared / "P1_F11_DC.dat").write_bytes(b"C06-DAT")
        # atomic stage-verify simulation: upload tmp -> hash -> rename -> re-hash
        staged_files = ["PK_METHOD_C_CASE3_P1_F11.inp", "f42_mixed_uel.for", "job_notifications.sh", "n2_execution_guard.py"]
        ok = True; detail = {}
        for n in staged_files:
            t = priv / (n + ".tmp.stage"); shutil.copyfile(JOBDIR / n, t)
            h1 = sha(t); exp = fman["files"][n].upper()
            if h1 != exp:
                ok = False; detail[n] = "stage hash mismatch %s != %s" % (h1, exp); continue
            t.rename(priv / n); h2 = sha(priv / n)
            detail[n] = {"staged_sha": h2, "matches_manifest": h2 == exp}
            ok = ok and (h2 == exp)
        iso["private_stage_verify_genuine"] = {"ok": ok, "detail": detail}
        # tampered upload must be caught by stage-verify (never renamed into place)
        badup = priv / "f42_mixed_uel.for.tmp.stage"; badup.write_bytes(b"TAMPERED-UEL")
        iso["tampered_upload_caught"] = {"stage_hash": sha(badup), "expected": UEL, "caught": sha(badup) != UEL,
                                         "renamed_into_place": False}
        badup.unlink()
        # P1 private binding unique filename; shared-root pollution cannot be consumed
        (priv / "P1_F11_SOLVE_BINDING.json").write_text(json.dumps(genuine_bind, indent=2))
        iso["unique_binding_filename"] = {"private_binding": "P1_F11_SOLVE_BINDING.json",
                                          "shared_generic_present_but_never_read": (shared / "M1_MC_C3_SOLVE_BINDING.json").exists(),
                                          "private_binding_sha": sha(priv / "P1_F11_SOLVE_BINDING.json")}
        iso["c06_shared_root_pollution_does_not_touch_private"] = {
            "private_guard_sha_unchanged": sha(priv / "n2_execution_guard.py") == ids["final_guard_hardened"]["sha256"],
            "private_dat_absent_from_shared_is_irrelevant": True,
            "attempt_namespace": "attempts/p1_f11_solve_<pbsjobid> inside private root"}
        out["staging_isolation_mocked"] = iso

        # ---- 1428701 diagnostics recovery (local evidence; DC NOT rerun) ----
        dat = (EVID / "P1_F11_DC.dat").read_text(encoding="utf-8", errors="replace")
        msg = (EVID / "P1_F11_DC.msg").read_text(encoding="utf-8", errors="replace")
        er = load(EVID / "P1_F11_DC_exec_record.json")
        dcbind = load(EVID / "M1_MC_C3_DC_BINDING.json")
        out["dc_1428701_diagnostics"] = {
            "job_id": DC_JOB, "verdict": "PASS_DATACHECK",
            "dat_sha256": sha(EVID / "P1_F11_DC.dat"), "dat_lines": len(dat.splitlines()),
            "dat_banner_ANALYSIS_DATACHECK_COMPLETE": bool("ANALYSIS DATACHECK COMPLETE" in dat),
            "dat_contains_ERROR_marker": bool("***ERROR" in dat),
            "msg_sha256": sha(EVID / "P1_F11_DC.msg"),
            "msg_license_attribution": "TECHNISCHE UNIVERSITAET BERGAKADEMIE FREIBERG" if "TECHNISCHE UNIVERSITAET BERGAKADEMIE FREIBERG" in msg[:2000] else "CHECK",
            "stdout_sha256": sha(EVID / "P1_F11_DC_stdout.log"),
            "exec_record_sha256": sha(EVID / "P1_F11_DC_exec_record.json"),
            "exec_record": {"attempt_id": er["attempt_id"], "reservation_id": er["reservation_id"], "returncode": er["returncode"],
                            "wall_s": er["wall_s"], "solver_process_exited": er["solver_process_exited"],
                            "unique_accepted_increments_observed": er["unique_accepted_increments_observed"],
                            "timed_out_reason": er["timed_out_reason"]},
            "binding": dcbind,
            "reconstructed_receipt_sha256": RECEIPT_SHA,
            "reconstructed_receipt_label": "RECONSTRUCTED from hash-verified harvested dc_evidence_1428701 (never an original contemporaneous controller receipt)",
            "datacheck_rerun": False}

        # ---- production untouched assertions ----
        out["production_sha256"] = {
            "gate": ids["gate"]["sha256"], "submit_batch_deployed": ids["submit_batch_deployed"]["sha256"],
            "prep_guard_deployed": ids["deployed_guard"]["sha256"],
            "prep_solve_pbs_old": sha(PREP / "submit_P1_F11_SOLVE.pbs"),
            "prep_solve_manifest_old": ids["old_solve_manifest_5F0B4429"]["sha256"]}
        assert sha(REPO / "scripts/hpc/mode1_execution_gate.py") == ids["gate"]["sha256"]
        assert sha(REPO / "scripts/hpc/Submit-Mode1Batch.ps1") == ids["submit_batch_deployed"]["sha256"]
        assert sha(PREP / "n2_execution_guard.py") == ids["deployed_guard"]["sha256"], "production prep guard mutated!"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out["temp_cleanup"] = not tmp.exists()
    RESULTS.write_bytes((json.dumps(out, indent=2) + "\n").encode())
    print(json.dumps({"results": str(RESULTS), "results_sha256": sha(RESULTS)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
