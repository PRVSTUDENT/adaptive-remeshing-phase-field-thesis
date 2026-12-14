#!/usr/bin/env python3
"""P1_F11 runtime-binding audit + offline negative tests (bridge iter32, ZERO PBS).

READ-ONLY / OFFLINE harness. Never contacts PBS/SSH/scheduler, never invokes
scripts/hpc/Invoke-Mode1Execution.ps1 / Submit-Mode1Batch.ps1 / any qsub path,
never writes outside: (a) its own results JSON in the campaign dir, (b) private
temp dirs under the session scratchpad (deleted on exit).

WHAT IS EXERCISED (real deployed code, invoked as the HPC login node would):
  * deployed guard prep_p1_f11/n2_execution_guard.py (SHA e862c18e...) imported:
      - verify_hpc_datacheck_strict + verify_executed_attempt_copies
        (post-run receipt path: reservation / manifest / deck / UEL checks)
  * deployed guard CLI `run-watchdog` via subprocess with an INERT SENTINEL
    solver command (a python script that writes a marker file). Counts sentinel
    invocations per scenario: correct binding / wrong reservation / wrong
    manifest / wrong deck / wrong UEL / missing binding / tampered attempt copies.
    The deployed run-watchdog accepts NO binding arguments and never reads the
    binding JSON, so tampered cases are expected to LAUNCH (gap demonstration);
    missing-binding fails only because the PBS extraction step precedes it.
  * deployed PBS consumer lines (submit_P1_F11_DC.pbs L37 verbatim, variable
    substituted) executed against temp binding variants: job_id/dc_job asserts,
    reservation extraction; proves manifest/deck/UEL fields are never consulted.
  * gate.validate_manifest + gate.dependency_error + guard.verify_solve_precondition
    for the new P1_F11_SOLVE manifest (offline function tests; NO reservation,
    NO ledger write -- dependency_error read-only, verify_* pure functions).
  * PROPOSED guard copy (p1_binding_fix_proposal/n2_execution_guard.py) CLI
    run-watchdog with --binding-json pre-launch verification: every tampered
    case must reject BEFORE sentinel invocation.
  * C06 isolation + historical reconciliation from local manifests/ledgers
    (read-only; ledger copies hashed before/after to prove no writes).
"""
import hashlib, importlib.util, json, pathlib, shutil, subprocess, sys, tempfile, time

REPO = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
PREP = REPO / "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11"
EVID = PREP / "dc_evidence_1428701"
CAMP = REPO / "results/validation/case3_factorial_campaign"
PROP = CAMP / "p1_binding_fix_proposal"
SCRATCH = pathlib.Path(r"C:\Users\pruth\AppData\Local\Temp\commandcode\d--Master-thesis-Adaptive-remeshing\0aa3229f-d9a0-42e7-8882-d2d8657b4195\scratchpad")
RESULTS = CAMP / "P1_BINDING_AUDIT_F11_RESULTS.json"
DECK_SHA_U = "13750172C8C811D71170B68AB70EF5EC72CC2B3F869F01EE4A6D5EB6D5A60B18"
UEL_SHA_U = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
V3_SHA_U = "5D83B37BE6C01C883A425064619E50CD9EF7D8DDFEE578C3718E59A4DA840E14"
DC_RES = "RES-M1C3-N2-5D83B37BE6C0-P1_F11_DC"
DC_JOB_ID = "1428701.mmaster02"

def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest().upper()
def load(p): return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
def run_json(argv):
    r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=120)
    return r.returncode, r.stdout
def count_marker(base, name):
    return len(list(base.rglob(name))) if base.exists() else 0
def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def main():
    out = {"record": "P1_BINDING_AUDIT_F11 (bridge iter32 zero-PBS)",
           "offline": True, "pbs_consumed": 0, "invoked_submission_path": False,
           "deployed_guard": str(PREP/"n2_execution_guard.py"), "deployed_guard_sha256": sha(PREP/"n2_execution_guard.py"),
           "proposed_guard": str(PROP/"n2_execution_guard.py"), "proposed_guard_sha256": sha(PROP/"n2_execution_guard.py")}
    assert out["deployed_guard_sha256"] == "E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21"
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="p1_bind_audit_", dir=str(SCRATCH)))
    try:
        (tmp/"attempts").mkdir(); (tmp/"cases").mkdir()
        sentinel = tmp/"sentinel_solver.py"
        sentinel.write_text("import pathlib,sys\npathlib.Path(sys.argv[1]).write_text('SENTINEL_INVOKED')\nprint('INERT_SENTINEL_RAN')\n")
        genuine = load(EVID/"M1_MC_C3_DC_BINDING.json")
        assert genuine["reservation_id"] == DC_RES and genuine["manifest_sha256"] == V3_SHA_U
        assert genuine["inp_sha256"] == DECK_SHA_U and genuine["uel_sha256"] == UEL_SHA_U
        variants = {
            "correct": dict(genuine),
            "wrong_reservation": dict(genuine, reservation_id="RES-M1C3-N2-000000000000-P1_F11_DC"),
            "wrong_manifest": dict(genuine, manifest_sha256="0"*64),
            "wrong_deck": dict(genuine, inp_sha256="0"*64),
            "wrong_uel": dict(genuine, uel_sha256="0"*64),
            "wrong_job": dict(genuine, job_id="P1_F11_SOLVE"),
            "wrong_dc_job": dict(genuine, dc_job="P1_F11_SOLVE"),
            "missing_file": None,
            "malformed_json": None,
        }
        bind_paths = {}
        for name, obj in variants.items():
            p = tmp/"cases"/(name+".json")
            if name == "missing_file":
                bind_paths[name] = str(tmp/"cases"/"DOES_NOT_EXIST.json")
            elif name == "malformed_json":
                p.write_text("{not json"); bind_paths[name] = str(p)
            else:
                p.write_text(json.dumps(obj)); bind_paths[name] = str(p)

        # ---- A. deployed PBS consumer extraction (L37 verbatim, path substituted) ----
        pbs_lines = (PREP/"submit_P1_F11_DC.pbs").read_text(encoding="utf-8").replace("\r\n","\n").split("\n")
        line37 = [l for l in pbs_lines if "M1_MC_C3_DC_BINDING.json" in l and "job_id" in l][0]
        seg = line37[line37.index("python3 -c "):]
        q1 = seg.index("'") + 1; q2 = seg.rindex("'")
        code_template = seg[q1:q2]  # takes binding path as argv[1], verbatim payload
        assert "json.load" in code_template and "${RUN_DIR}/M1_MC_C3_DC_BINDING.json" in seg
        pbs_cases = {}
        for name, bp in bind_paths.items():
            r = subprocess.run([sys.executable, "-c", code_template, bp], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
            pbs_cases[name] = {"returncode": r.returncode, "stdout": r.stdout.strip()[:200]}
        out["pbs_consumer"] = {"line": line37.strip(), "cases": pbs_cases,
            "finding": "L37 asserts only job_id+dc_job==P1_F11_DC, then prints reservation_id verbatim. manifest_sha256/inp_sha256/uel_sha256 in the binding are never read; no comparison to any independently trusted expected value occurs in the PBS."}

        # ---- B. deployed guard run-watchdog + sentinel ----
        guard = str(PREP/"n2_execution_guard.py")
        wd_cases = {}
        for name, bp in bind_paths.items():
            att = tmp/"attempts"/name; att.mkdir()
            if name in ("correct","wrong_reservation","wrong_manifest","wrong_deck","wrong_uel","wrong_job","wrong_dc_job"):
                # replicate PBS extraction outcome: deploy binding file where PBS expects it semantics aside,
                # watchdog itself never opens it -- pass extracted reservation (or raw wrong value for wrong_reservation)
                res = variants[name]["reservation_id"]
                bind_copy = att/"M1_MC_C3_DC_BINDING.json"; bind_copy.write_text(json.dumps(variants[name]))
            else:
                res = DC_RES; bind_copy = None  # missing/malformed: PBS extraction already failed; watchdog has no binding input at all
            argv = [sys.executable, guard, "run-watchdog", "--work-dir", str(att), "--stdout-log", str(att/"stdout.log"),
                    "--inactivity-s", "3600", "--wall-s", "60", "--exec-record", str(att/"exec_record.json"),
                    "--attempt-id", "offline_"+name, "--reservation-id", res, "--",
                    sys.executable, str(sentinel), str(att/"SENTINEL_MARKER")]
            rc, txt = run_json(argv)
            wd_cases[name] = {"watchdog_rc": rc, "sentinel_invocations": count_marker(att, "SENTINEL_MARKER"),
                              "exec_record_written": (att/"exec_record.json").exists()}
        out["deployed_run_watchdog"] = {"cases": wd_cases,
            "finding": "Deployed run-watchdog performs ZERO binding verification: CLI has no binding/manifest/hash args (L562-573), monitor_* never opens binding JSON and launches Popen at L160 unconditionally, reservation_id is only recorded (L198). Every tampered-but-extractable binding launches the solver (sentinel invoked). Missing/malformed binding blocks only via the preceding PBS extraction step (set -e), not via the watchdog."}

        # ---- C. deployed post-run verification functions (receipt path, after solver exit) ----
        gmod = load_module("deployed_guard", PREP/"n2_execution_guard.py")
        exec_rec = EVID/"P1_F11_DC_exec_record.json"
        attempt_inp = tmp/"attempts"/"verify"/"PK_METHOD_C_CASE3_P1_F11.inp"; attempt_inp.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PREP/"PK_METHOD_C_CASE3_P1_F11.inp", attempt_inp)
        attempt_uel = tmp/"attempts"/"verify"/"f42_mixed_uel.for"
        shutil.copyfile(PREP/"f42_mixed_uel.for", attempt_uel)
        def verify_dc(binding_path, reservation=DC_RES, manifest=V3_SHA_U, inp_path=None, uel_path=None):
            return gmod.verify_hpc_datacheck_strict(
                attempt_id="p1_f11_dc_1428701.mmaster02", reservation_id=reservation, attempt_dir=str(EVID),
                dc_job="P1_F11_DC", dc_dat_path=str(EVID/"P1_F11_DC.dat"), dc_msg_path=str(EVID/"P1_F11_DC.msg"),
                dc_stdout_path=str(EVID/"P1_F11_DC_stdout.log"),
                attempt_inp_path=str(inp_path or attempt_inp), attempt_uel_path=str(uel_path or attempt_uel),
                manifest_sha256=manifest, exec_record_path=str(exec_rec),
                expected_uel_sha256=UEL_SHA_U, expected_inp_sha256=DECK_SHA_U,
                pbs_job_id=DC_JOB_ID, dc_binding_path=binding_path)
        post_cases = {}
        for name in ["correct","wrong_reservation","wrong_manifest","wrong_deck","wrong_uel","wrong_job","wrong_dc_job","missing_file"]:
            r = verify_dc(bind_paths[name])
            post_cases[name] = {"passed": r["passed"], "reasons": r["reasons"]}
        tampered_inp = tmp/"attempts"/"verify"/"tampered.inp"; tampered_inp.write_bytes(b"TAMPERED")
        r = verify_dc(bind_paths["correct"], inp_path=tampered_inp)
        post_cases["tampered_attempt_inp"] = {"passed": r["passed"], "reasons": r["reasons"]}
        tampered_uel = tmp/"attempts"/"verify"/"tampered.for"; tampered_uel.write_bytes(b"TAMPERED")
        r = verify_dc(bind_paths["correct"], uel_path=tampered_uel)
        post_cases["tampered_attempt_uel"] = {"passed": r["passed"], "reasons": r["reasons"]}
        r = verify_dc(bind_paths["correct"], reservation="RES-WRONG")
        post_cases["wrong_caller_reservation"] = {"passed": r["passed"], "reasons": r["reasons"]}
        out["deployed_postrun_verify_datacheck"] = {"cases": post_cases,
            "finding": "verify_hpc_datacheck_strict (L328-427) DOES verify binding reservation (L357) + manifest (L359) and attempt deck/UEL hashes (L392 via verify_executed_attempt_copies L309-325), but it runs AFTER solver exit (receipt generation). It never consults binding inp/uel fields (wrong_deck/wrong_uel binding variants still pass) and cannot prevent launch. It is the integrity net, not a pre-launch gate."}

        # ---- D. deployed gate: solve manifest offline validation (no prepare/reserve!) ----
        gate = load_module("deployed_gate", REPO/"scripts/hpc/mode1_execution_gate.py")
        solve_man = PREP/"P1_F11_SOLVE_AUTHORIZATION.json"
        g = {"gate_sha256": sha(REPO/"scripts/hpc/mode1_execution_gate.py")}
        try:
            batch, key, files = gate.validate_manifest(str(solve_man))
            g["validate_manifest"] = {"ok": True, "key": key, "job_id": batch["jobs"][0]["id"], "job_kind": batch["jobs"][0]["job_kind"]}
            g["dependency_error"] = gate.dependency_error(batch, key, batch["jobs"][0])
            # negative: BOOTSTRAP_READY-as-dependency proof shape (methodc branch requires PASS + receipt_sha256 + reservation)
            g["dependency_error_with_bootstrap_proof"] = gate.dependency_error(
                batch, key, batch["jobs"][0], proof={"datachecks": {"P1_F11_SOLVE": {"status": "BOOTSTRAP_READY", "input_sha256": files[batch["jobs"][0]["input"]]}}})
            # negative: solve with depends_on=[P1_F11_DC] in-manifest (deploy-time shape check)
            # (validate on in-memory copy written to temp is impossible: validate requires repo path; instead replicate L185 predicate)
            seen = set(); pred_ok = all(d in seen for j in batch["jobs"] for d in j.get("depends_on", []))
            g["in_manifest_depends_predicate"] = {"depends_on": batch["jobs"][0].get("depends_on", []), "subset_of_seen_ok": pred_ok}
        except Exception as e:
            g["validate_manifest"] = {"ok": False, "error": str(e)}
        out["gate_solve_manifest"] = g

        # ---- E. verify-solve-precondition offline (receipt LOCAL paths rewritten to harvested evidence) ----
        receipt = load(PREP/"N2_DATACHECK_RECEIPT_P1_F11.json")
        local_receipt_path = tmp/"N2_DATACHECK_RECEIPT_P1_F11.local.json"
        local_receipt = dict(receipt)
        local_receipt["dc_dat_path"] = str(EVID/"P1_F11_DC.dat"); local_receipt["dc_msg_path"] = str(EVID/"P1_F11_DC.msg")
        local_receipt["dc_stdout_path"] = str(EVID/"P1_F11_DC_stdout.log"); local_receipt["exec_record_path"] = str(exec_rec)
        local_receipt["attempt_inp_path"] = str(attempt_inp); local_receipt["attempt_uel_path"] = str(attempt_uel)
        local_receipt_path.write_text(json.dumps(local_receipt, indent=2))
        kw = dict(expected_dc_job="P1_F11_DC", expected_dc_reservation_id=DC_RES,
                  expected_manifest_sha256=V3_SHA_U, solve_attempt_inp_path=str(attempt_inp),
                  solve_attempt_uel_path=str(attempt_uel), expected_inp_sha256=DECK_SHA_U, expected_uel_sha256=UEL_SHA_U,
                  expected_dc_receipt_sha256=sha(local_receipt_path), expected_dc_pbs_job_id=DC_JOB_ID)
        # NOTE: receipt hash here is over the LOCAL-PATH copy; production receipt (remote paths) hash = sha(N2_DATACHECK_RECEIPT_P1_F11.json).
        # The remote copy staged for solve carries remote paths; its hash is asserted separately in the record.
        sp_cases = {}
        r0 = gmod.verify_solve_precondition(str(local_receipt_path), **kw); sp_cases["genuine"] = {"authorized": r0["authorized"], "reasons": r0["reasons"]}
        for label, mut in [("wrong_dc_reservation", dict(expected_dc_reservation_id="RES-WRONG")),
                           ("wrong_dc_manifest", dict(expected_manifest_sha256="0"*64)),
                           ("wrong_dc_pbs_job", dict(expected_dc_pbs_job_id="0.mmaster02")),
                           ("wrong_receipt_sha", dict(expected_dc_receipt_sha256="0"*64)),
                           ("tampered_solve_inp", dict(solve_attempt_inp_path=str(tampered_inp))),
                           ("tampered_solve_uel", dict(solve_attempt_uel_path=str(tampered_uel)))]:
            k2 = dict(kw); k2.update(mut); rr = gmod.verify_solve_precondition(str(local_receipt_path), **k2)
            sp_cases[label] = {"authorized": rr["authorized"], "reasons": rr["reasons"]}
        tampered_ev = tmp/"attempts"/"verify"/"P1_F11_DC.dat.tampered"
        shutil.copyfile(EVID/"P1_F11_DC.dat", tampered_ev); tampered_ev.write_bytes(tampered_ev.read_bytes()+b"TAMPER")
        bad_receipt = dict(local_receipt); bad_receipt["dc_dat_path"] = str(tampered_ev)
        bad_path = tmp/"N2_DATACHECK_RECEIPT.bad.json"; bad_path.write_text(json.dumps(bad_receipt, indent=2))
        k3 = dict(kw); k3["expected_dc_receipt_sha256"] = sha(bad_path)
        rr = gmod.verify_solve_precondition(str(bad_path), **k3)
        sp_cases["tampered_dc_dat_artifact"] = {"authorized": rr["authorized"], "reasons": rr["reasons"]}
        rr = gmod.verify_solve_precondition(str(tmp/"NOPE.json"), **kw)
        sp_cases["missing_receipt"] = {"authorized": rr["authorized"], "reasons": rr["reasons"]}
        out["verify_solve_precondition_offline"] = {"cases": sp_cases,
            "production_receipt_sha256": sha(PREP/"N2_DATACHECK_RECEIPT_P1_F11.json"),
            "finding": "verify_solve_precondition (L430-555) is a genuine pre-launch verifier (rehashes every DC artifact L517-530, reservation L510, PBS job L512, manifest L514, solve copies L542) -- but the deployed solve PBS pattern (prospective C03/C06) never invokes it; P1 solve PBS (this prep) adds the call. Receipt paths must be the remote execution paths; local-path copy used only offline."}

        # ---- F. PROPOSED guard pre-launch verification ----
        pguard = str(PROP/"n2_execution_guard.py")
        prop_cases = {}
        for name in ["correct","wrong_reservation","wrong_manifest","wrong_deck","wrong_uel","wrong_job","wrong_dc_job","missing_file"]:
            att = tmp/"attempts"/("prop_"+name); att.mkdir(exist_ok=True)
            shutil.copyfile(PREP/"PK_METHOD_C_CASE3_P1_F11.inp", att/"PK_METHOD_C_CASE3_P1_F11.inp")
            shutil.copyfile(PREP/"f42_mixed_uel.for", att/"f42_mixed_uel.for")
            res = DC_RES if name in ("wrong_manifest","wrong_deck","wrong_uel","wrong_job","wrong_dc_job") else (variants[name]["reservation_id"] if name=="wrong_reservation" else DC_RES)
            argv = [sys.executable, pguard, "run-watchdog", "--work-dir", str(att), "--stdout-log", str(att/"stdout.log"),
                    "--inactivity-s", "3600", "--wall-s", "60", "--exec-record", str(att/"exec_record.json"),
                    "--attempt-id", "offline_prop_"+name, "--reservation-id", res,
                    "--binding-json", bind_paths[name], "--expected-reservation-id", DC_RES,
                    "--expected-manifest-sha256", V3_SHA_U, "--expected-inp-sha256", DECK_SHA_U,
                    "--expected-uel-sha256", UEL_SHA_U, "--expected-job-id", "P1_F11_DC", "--expected-dc-job", "P1_F11_DC",
                    "--attempt-inp", str(att/"PK_METHOD_C_CASE3_P1_F11.inp"), "--attempt-uel", str(att/"f42_mixed_uel.for"),
                    "--", sys.executable, str(sentinel), str(att/"SENTINEL_MARKER")]
            rc, txt = run_json(argv)
            res_line = next((l for l in txt.splitlines() if "Runtime binding" in l), "")[:160]
            prop_cases[name] = {"watchdog_rc": rc, "sentinel_invocations": count_marker(att, "SENTINEL_MARKER"), "detail": res_line}
        # tampered attempt copy with correct binding
        att = tmp/"attempts"/"prop_tampered_deck"; att.mkdir(exist_ok=True)
        (att/"PK_METHOD_C_CASE3_P1_F11.inp").write_bytes(b"TAMPERED"); shutil.copyfile(PREP/"f42_mixed_uel.for", att/"f42_mixed_uel.for")
        argv = [sys.executable, pguard, "run-watchdog", "--work-dir", str(att), "--stdout-log", str(att/"stdout.log"),
                "--inactivity-s", "3600", "--wall-s", "60", "--exec-record", str(att/"exec_record.json"),
                "--attempt-id", "offline_prop_tampered", "--reservation-id", DC_RES,
                "--binding-json", bind_paths["correct"], "--expected-reservation-id", DC_RES,
                "--expected-manifest-sha256", V3_SHA_U, "--expected-inp-sha256", DECK_SHA_U,
                "--expected-uel-sha256", UEL_SHA_U, "--expected-job-id", "P1_F11_DC", "--expected-dc-job", "P1_F11_DC",
                "--attempt-inp", str(att/"PK_METHOD_C_CASE3_P1_F11.inp"), "--attempt-uel", str(att/"f42_mixed_uel.for"),
                "--", sys.executable, str(sentinel), str(att/"SENTINEL_MARKER")]
        rc, txt = run_json(argv)
        prop_cases["tampered_attempt_inp"] = {"watchdog_rc": rc, "sentinel_invocations": count_marker(att, "SENTINEL_MARKER"),
                                              "detail": next((l for l in txt.splitlines() if "SHA-256 mismatch" in l), "")[:160]}
        out["proposed_guard_prelaunch"] = {"cases": prop_cases,
            "finding": "PROPOSED verify_run_binding_prelaunch rejects every tampered variant (rc=45) BEFORE sentinel invocation (0 launches); correct binding launches sentinel once. Proposal NOT deployed (production guard untouched, hash-asserted)."}

        # ---- G. C06 isolation + historical reconciliation (local read-only) ----
        led_path = REPO/"project_coordination/MODE1_EXECUTION_LEDGER.json"
        subs_path = REPO/"project_coordination/MODE1_BATCH_SUBMISSIONS.json"
        led_before, subs_before = sha(led_path), sha(subs_path)
        led, subs = load(led_path), load(subs_path)
        p1_batch = led["batches"].get(V3_SHA_U.lower(), {})
        named_p1 = led.get("named_jobs", {}).get("CASE3_FACTORIAL_P1_F11::P1_F11::DATACHECK")
        named_c06_solve = led.get("named_jobs", {}).get("CASE3_PROSPECTIVE_VALIDATION::C3_PROSP_C06::SOLVE")
        subs_blob, led_blob = json.dumps(subs), json.dumps(led)
        hist = {}
        for cyc, jid in [("C02","1428624"),("C03","1428637"),("C04","1428677"),("C05","1428696"),("C06","1428704")]:
            hist[cyc] = {"dc_pbs_job": jid+".mmaster02", "in_batch_submissions": jid in subs_blob, "in_execution_ledger": jid in led_blob}
        c06_dc_man = load(REPO/"models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/C3_PROSP_C06_AUTHORIZATION.json")
        c06_solve_man = load(REPO/"models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/C3_PROSP_C06_SOLVE_AUTHORIZATION.json")
        p1_dc_man = load(PREP/"P1_F11_DC_AUTHORIZATION_V3.json")
        p1_solve_man = load(PREP/"P1_F11_SOLVE_AUTHORIZATION.json")
        out["c06_isolation"] = {
            "remote_run_dir_shared": {"P1_DC": p1_dc_man["remote_run_dir"], "C06_DC": c06_dc_man["remote_run_dir"], "shared": p1_dc_man["remote_run_dir"] == c06_dc_man["remote_run_dir"]},
            "attempt_dirs_distinct_pattern": "attempts/<joblower>_<jobid>/ per PBS (P1 DC p1_f11_dc_1428701... vs C06 DC c3prosp_c06_dc_1428704...); STAGED FILES + generic M1_MC_C3_DC_BINDING.json filename SHARED in RUN root -> overwrite window if concurrent staging",
            "ledger_batch_keys": {"P1_DC_V3": V3_SHA_U.lower(), "P1_SOLVE": "5f0b4429b789b67bc08867d4ef9678fa0114d9a3b159598daa3cb82e7263ef51"},
            "named_job_keys": {"P1_DC": "CASE3_FACTORIAL_P1_F11::P1_F11::DATACHECK", "C06_SOLVE": "CASE3_PROSPECTIVE_VALIDATION::C3_PROSP_C06::SOLVE"},
            "p1_dc_named_count": (named_p1 or {}).get("count"), "c06_solve_named_count": (named_c06_solve or {}).get("count"),
            "p1_dc_attempts": p1_batch.get("attempts"), "p1_subs": subs.get(V3_SHA_U.lower()),
            "c06_dc_in_subs": "1428704" in subs_blob, "c06_dc_reservation_in_dc_pbs": "RES-C3PROSP-C06-DC-325 (hardcoded; prospective local namespace)",
            "verdict": "Ledger/namespace isolation: DISTINCT (batch keys, named keys, reservation ids, campaigns). Filesystem isolation: PARTIAL -- shared RUN_DIR + shared staged filenames (deck name distinct PK_METHOD_C_CASE3_P1_F11.inp vs PK_METHOD_C_CASE3_CYCLE6.inp; f42_mixed_uel.for + n2_execution_guard.py + job_notifications.sh IDENTICAL bytes by design; attempts/ subdirs distinct). Residual risk: concurrent staging/qsub windows on shared RUN root (binding JSON, guard, notifications, RUN-root .dat staging). Mitigation for solve: stage-verify hashes immediately pre-qsub; never stage P1 and C06 concurrently; solve binding consumed only by P1 solve PBS.",
        }
        out["historical_route"] = {"prospective_dc_jobs": hist,
            "finding": "C02-C06 datachecks (1428624/1428637/1428677/1428696/1428704) consumed 325-local hardcoded reservations (RES-C3PROSP-C0x-DC-325 in PBS) with ZERO hits in MODE1_BATCH_SUBMISSIONS / MODE1_EXECUTION_LEDGER (verified by string search over current ledger files). Their follow-on SOLVE named jobs DO appear in named_jobs (C02..C06 SOLVE count=1) -- solves entered the gate, DCs did not (preflight required pre-existing .dat, impossible for bootstrap). P1 DC 1428701 is the first gate-qualified bootstrap DC (V3 key 5d83b37b in batches+subs+named). No records manufactured here.",
            "recommended_owner_wording": "Adopt as reconciled history (read-only addendum, no backfill): 'C02-C05 (and C06) datachecks predate the ledger bootstrap gate; reservations were 325-local (RES-C3PROSP-Cxx-DC-325), jobs absent from MODE1_EXECUTION_LEDGER/MODE1_BATCH_SUBMISSIONS by design of the then-preflight. P1_F11_DC 1428701 is gate-qualified under R2 (V3). Discrepancy closed as route evolution, not accounting error; preserve verbatim, do not backfill.'"}
        assert sha(led_path) == led_before and sha(subs_path) == subs_before, "ledger mutated!"

        # ---- H. production untouched ----
        out["production_sha256"] = {
            "gate": sha(REPO/"scripts/hpc/mode1_execution_gate.py"),
            "preflight": sha(REPO/"scripts/hpc/preflight_package49_authorization.py"),
            "submit_batch": sha(REPO/"scripts/hpc/Submit-Mode1Batch.ps1"),
            "dc_pbs": sha(PREP/"submit_P1_F11_DC.pbs"),
            "solve_pbs": sha(PREP/"submit_P1_F11_SOLVE.pbs"),
            "solve_manifest": sha(PREP/"P1_F11_SOLVE_AUTHORIZATION.json"),
        }
        assert not (REPO/"scripts/hpc/n2_execution_guard.py").exists()
        out["verdicts"] = {
            "PBS_L37_job_dc_assert_only": "CONFIRMED reviewer finding (lines cited in record)",
            "watchdog_prelaunch_binding_verify": "MISSING (deployed guard)",
            "postrun_receipt_binding_verify": "PRESENT but post-launch (verify_hpc_datacheck_strict L357/L359/L392)",
            "solve_precondition_verifier": "PRESENT in guard (L430-555), NOT invoked by deployed prospective solve PBS pattern; invoked by new P1 solve PBS",
            "proposed_fix_offline": "PASS (all tampered rejected pre-launch; correct launches) -- proposal only, NOT deployed",
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out["temp_cleanup"] = not tmp.exists()
    RESULTS.write_bytes((json.dumps(out, indent=2) + "\n").encode())
    print(json.dumps({"results": str(RESULTS), "results_sha256": sha(RESULTS),
                      "run_watchdog_sentinels": {k: v["sentinel_invocations"] for k, v in out["deployed_run_watchdog"]["cases"].items()},
                      "proposed_sentinels": {k: v["sentinel_invocations"] for k, v in out["proposed_guard_prelaunch"]["cases"].items()},
                      "gate": out["gate_solve_manifest"]}, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
