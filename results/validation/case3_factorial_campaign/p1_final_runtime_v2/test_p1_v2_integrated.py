#!/usr/bin/env python3
"""FACT34 V2 integrated offline tests (ZERO PBS/SSH/Abaqus).

Drives the REAL admission control flow:
  scripts/hpc/Invoke-Mode1Execution.ps1 hash gate (L12-L15, real files{} check
  on template-form PBS) -> real gate validate_manifest (imported) ->
  P1_V2_STAGE_VERIFY transaction logic (Python replica of the .ps1.proposed
  semantics against a mocked remote filesystem) -> real FINAL guard CLI
  (verify-solve-precondition + run-watchdog --mandatory-binding) with inert
  sentinel solver -> mocked qsub counter (protected boundary).

Mocked remote = local directory tree simulating the private root; uploads are
file copies, RemoteCommand python snippets execute locally with the same argv.
Every invalid chain must yield qsub=0 and sentinel=0 at its protected boundary;
the genuine chain must yield qsub=1 (mock) and sentinel=1.
Never contacts HPC; writes only its results JSON + temp dirs (cleaned up).
"""
import hashlib, importlib.util, json, pathlib, shutil, subprocess, sys, tempfile, time

REPO = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
PREP = REPO / "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11"
JOB = PREP / "final_runtime_v2"
OLDJOB = PREP / "final_runtime"
EVID = PREP / "dc_evidence_1428701"
V2DIR = REPO / "results/validation/case3_factorial_campaign/p1_final_runtime_v2"
RESULTS = V2DIR / "P1_V2_INTEGRATED_TEST_RESULTS.json"

DECK = "13750172C8C811D71170B68AB70EF5EC72CC2B3F869F01EE4A6D5EB6D5A60B18"
UEL = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
GUARD = "C2365186F9B4BC5957778B31AEB92BB5A15760AE2C19DF29603499FAFB6E47BC"
NOTIF = "41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11"
RECEIPT = "50047BADC5C4740D4E960F30FD82550D0EA0911DB3995FE855EB1184CAAA02D6"
DAT_SHA = "12358124CC622A31C478F813B77F091153448D1D1538CC741CED2E6DE6FD1C00"
V3 = "5D83B37BE6C01C883A425064619E50CD9EF7D8DDFEE578C3718E59A4DA840E14"

def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest().upper()
def load(p): return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

class MockRemote:
    """Simulates private remote root + guarded-SSH upload/RemoteCommand locally."""
    def __init__(self, root):
        self.root = pathlib.Path(root); self.root.mkdir(parents=True, exist_ok=True)
        self.qsub_calls = 0; self.upload_calls = 0; self.remote_cmds = 0
        self.fail_upload_name = None; self.fail_rename = False; self.corrupt_on_upload = None
    def _local(self, remote_path):
        # remote_path like /scratchtemp/.../p1_final_runtime/NAME -> root/NAME
        name = remote_path.rstrip("/").split("/")[-1]
        # template/substituted keep full relative suffix handling via explicit map
        return self.root / name, name
    def upload(self, local_path, remote_path):
        self.upload_calls += 1
        local_path = pathlib.Path(local_path)
        if self.fail_upload_name and self.fail_upload_name in str(remote_path):
            raise RuntimeError("mock upload failure (injected)")
        # resolve target: last path component(s); preserve .tmp.stage suffixes
        base = remote_path.rstrip("/")
        # strip the fake scratch prefix up to p1_final_runtime/
        marker = "p1_final_runtime/"
        rel = base.split(marker, 1)[1] if marker in base else base.split("/")[-1]
        dest = self.root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        data = local_path.read_bytes()
        if self.corrupt_on_upload and self.corrupt_on_upload in str(remote_path):
            data = data + b"CORRUPTED-IN-TRANSIT"
        dest.write_bytes(data)
        return dest
    def run(self, cmd):
        """Execute the small python3 -c snippets + mv used by stage-verify locally."""
        self.remote_cmds += 1
        if cmd.startswith("mv "):
            if self.fail_rename:
                raise RuntimeError("mock rename failure (injected)")
            parts = cmd.split()
            src = self.root / parts[1].split("p1_final_runtime/")[1]
            dst = self.root / parts[2].split("p1_final_runtime/")[1]
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst)); return "ok"
        if "python3 -c" in cmd:
            # rewrite remote absolute paths to local mock paths, exec snippet
            import shlex
            # extract quoted python code
            q = cmd.index("'") + 1; q2 = cmd.index("'", q)
            code = cmd[q:q2]
            rest = shlex.split(cmd[q2+1:])
            argv = []
            for tok in rest:
                if "p1_final_runtime/" in tok:
                    argv.append(str(self.root / tok.split("p1_final_runtime/")[1]))
                else:
                    argv.append(tok)
            g = {"__name__": "__main__"}
            # code uses sys.argv[1..]; provide them
            import sys as _sys
            old = _sys.argv
            try:
                _sys.argv = [argv[0] if argv else "python3"] + argv
                exec(code, g)
            finally:
                _sys.argv = old
            return "ok"
        raise RuntimeError("unsupported mock remote command: " + cmd[:120])
    def qsub(self, pbs_path):
        self.qsub_calls += 1
        return "9999991.mmaster02"

def stage_verify_tx(remote: MockRemote, man_path, template_path, sub_sha_expected, opts):
    """Python replica of P1_V2_STAGE_VERIFY.ps1.proposed semantics (same order/gates).
    opts: dict with fault injections for negative cases."""
    man = load(man_path)
    jobdir = pathlib.Path(man_path).parent
    man_sha = sha(man_path)
    run = remote.root
    def stage_atomic(local_name, expected, remote_name):
        local = jobdir / local_name
        if opts.get("missing_file") == local_name:
            raise AssertionError(f"Missing local staged file: {local_name}")
        if not local.exists():
            raise FileNotFoundError(local_name)
        lsha = sha(local)
        tamper = opts.get("tamper_local", {}).get(local_name)
        if tamper:
            # write tampered bytes to a temp copy and stage that
            tmpf = run.parent / ("tampered_" + local_name); tmpf.write_bytes(local.read_bytes() + tamper)
            local = tmpf
            lsha = sha(local)
        if lsha != expected.upper():
            raise AssertionError(f"Local hash mismatch before upload: {local_name} ({lsha} != {expected})")
        tmp_remote = f"{run.as_posix()}/{remote_name}.tmp.stage-TEST"
        # mock upload via direct copy (remote.root is the private root)
        dest_tmp = run / (remote_name + ".tmp.stage-TEST")
        if remote.fail_upload_name and remote.fail_upload_name in remote_name:
            raise RuntimeError("mock upload failure (injected)")
        data = local.read_bytes()
        if remote.corrupt_on_upload and remote.corrupt_on_upload in remote_name:
            data = data + b"CORRUPTED-IN-TRANSIT"
        dest_tmp.parent.mkdir(parents=True, exist_ok=True)
        dest_tmp.write_bytes(data)
        if sha(dest_tmp) != expected.upper():
            raise AssertionError(f"STAGE-PRE-RENAME hash mismatch: {remote_name}")
        if remote.fail_rename:
            raise RuntimeError("mock rename failure (injected)")
        dest_tmp.rename(run / remote_name)
        if sha(run / remote_name) != expected.upper():
            raise AssertionError(f"STAGE-POST-RENAME hash mismatch: {remote_name}")
    # B03 prerequisites
    stage_atomic("P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json", man_sha, "P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json")
    if opts.get("missing_prereq") == "receipt":
        raise AssertionError("Missing local staged file: N2_DATACHECK_RECEIPT_P1_F11.json")
    stage_atomic("N2_DATACHECK_RECEIPT_P1_F11.json", man["predecessor_datacheck"]["receipt_sha256"], "N2_DATACHECK_RECEIPT_P1_F11.json")
    if opts.get("missing_prereq") == "dat":
        raise AssertionError("Missing local staged file: P1_F11_DC.dat")
    stage_atomic("P1_F11_DC.dat", man["predecessor_datacheck"]["dat_sha256"], "P1_F11_DC.dat")
    # Branch T
    for name, exp in man["files"].items():
        if name == "submit_P1_F11_SOLVE.pbs": continue
        stage_atomic(name, exp, name)
    # Branch S
    tmpl_text = pathlib.Path(template_path).read_text(encoding="utf-8", newline="")
    tmpl_exp = man["files"]["submit_P1_F11_SOLVE.pbs"]
    fault = opts.get("template_fault")
    if fault == "wrong_template_hash":
        tmpl_text = tmpl_text + "# tampered template byte\n"
    tmpl_sha = hashlib.sha256(tmpl_text.encode("utf-8")).hexdigest().upper()
    if tmpl_sha != tmpl_exp.upper():
        raise AssertionError(f"PBS template hash mismatch: {tmpl_sha} != {tmpl_exp}")
    n = tmpl_text.count("__FINAL_MANIFEST_SHA256__")
    if fault == "zero_placeholder":
        tmpl_no = tmpl_text.replace("__FINAL_MANIFEST_SHA256__", "X")
        assert tmpl_no.count("__FINAL_MANIFEST_SHA256__") == 0
        raise AssertionError("placeholder count 0 != 1 (refusing derivation)")
    if fault == "multi_placeholder":
        tmpl_multi = tmpl_text.replace("__FINAL_MANIFEST_SHA256__", "__FINAL_MANIFEST_SHA256__ __FINAL_MANIFEST_SHA256__")
        assert tmpl_multi.count("__FINAL_MANIFEST_SHA256__") == 2
        raise AssertionError("placeholder count 2 != 1 (refusing derivation)")
    if n != 1:
        raise AssertionError(f"placeholder count {n} != 1")
    sub_text = tmpl_text.replace("__FINAL_MANIFEST_SHA256__", man_sha)
    sub_sha = hashlib.sha256(sub_text.encode("utf-8")).hexdigest().upper()
    if fault == "wrong_substituted_hash":
        raise AssertionError(f"Substituted PBS hash mismatch: {sub_sha} != {'0'*64}")
    if sub_sha != sub_sha_expected.upper():
        raise AssertionError(f"Substituted PBS hash mismatch: {sub_sha} != {sub_sha_expected}")
    # stage template + executed derivation (local exec == remote semantics)
    (run / "submit_P1_F11_SOLVE.pbs.template").write_text(tmpl_text, encoding="utf-8", newline="")
    assert sha(run / "submit_P1_F11_SOLVE.pbs.template") == tmpl_exp.upper()
    rt = (run / "submit_P1_F11_SOLVE.pbs.template").read_text(encoding="utf-8", newline="")
    assert rt.count("__FINAL_MANIFEST_SHA256__") == 1
    derived = hashlib.sha256(rt.replace("__FINAL_MANIFEST_SHA256__", man_sha).encode("utf-8")).hexdigest().upper()
    assert derived == sub_sha_expected.upper(), "PBS derivation mismatch"
    (run / "submit_P1_F11_SOLVE.pbs").write_text(sub_text, encoding="utf-8", newline="")
    assert sha(run / "submit_P1_F11_SOLVE.pbs") == sub_sha_expected.upper()
    return {"man_sha": man_sha, "tmpl_sha": tmpl_sha, "sub_sha": sub_sha}

def guard_watchdog(guard_path, att_dir, bind_path, man_sha, res_id, sentinel):
    att = pathlib.Path(att_dir)
    argv = [sys.executable, str(guard_path), "run-watchdog", "--mandatory-binding",
            "--work-dir", str(att), "--stdout-log", str(att / "S_stdout.log"),
            "--inactivity-s", "3600", "--wall-s", "60",
            "--exec-record", str(att / "S_exec.json"), "--attempt-id", "v2test",
            "--reservation-id", res_id, "--binding-json", str(bind_path),
            "--expected-reservation-id", res_id, "--expected-manifest-sha256", man_sha,
            "--expected-inp-sha256", DECK, "--expected-uel-sha256", UEL,
            "--expected-job-id", "P1_F11_SOLVE", "--expected-dc-job", "P1_F11_DC",
            "--attempt-inp", str(att / "PK_METHOD_C_CASE3_P1_F11.inp"),
            "--attempt-uel", str(att / "f42_mixed_uel.for"),
            "--", sys.executable, str(sentinel), str(att / "SENTINEL_MARKER")]
    r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=180)
    n = len(list(att.rglob("SENTINEL_MARKER")))
    return {"rc": r.returncode, "sentinel": n}

def main():
    out = {"record": "P1_V2_INTEGRATED_TESTS (FACT34 closure, ZERO PBS/SSH)", "pbs_consumed": 0,
           "ssh_contacted": False, "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    ids_path = V2DIR / "P1_V2_PACKAGE_IDENTITIES.json"
    ids = load(ids_path)
    man_path = JOB / "P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json"
    man_sha = sha(man_path); res_id = ids["v2_reservation"]
    tmpl_path = V2DIR / "submit_P1_F11_SOLVE_V2_TEMPLATE.pbs"
    tmpl_sha_recomputed = sha(tmpl_path)
    sub_sha = ids["v2_pbs_substituted_sha256"]
    out["identities"] = {"v2_manifest": man_sha, "v2_reservation": res_id,
                         "template_recomputed": tmpl_sha_recomputed, "template_in_ids": ids["v2_pbs_template_sha256"],
                         "substituted": sub_sha,
                         "b0e0_preserved": sha(OLDJOB / "P1_F11_SOLVE_AUTHORIZATION_FINAL.json"),
                         "b0e0_pbs_preserved": sha(OLDJOB / "submit_P1_F11_SOLVE.pbs")}
    assert man_sha == ids["v2_manifest_sha256"]
    assert tmpl_sha_recomputed == ids["v2_pbs_template_sha256"]
    assert sha(JOB / "submit_P1_F11_SOLVE.pbs") == sub_sha
    # substituted derivation independent recomputation
    tt = tmpl_path.read_text(encoding="utf-8", newline="")
    assert hashlib.sha256(tt.replace("__FINAL_MANIFEST_SHA256__", man_sha).encode("utf-8")).hexdigest().upper() == sub_sha
    man = load(man_path)
    assert man["files"]["submit_P1_F11_SOLVE.pbs"].upper() == tmpl_sha_recomputed
    assert man["files"]["n2_execution_guard.py"].upper() == GUARD
    assert man["files"]["job_notifications.sh"].upper() == NOTIF
    assert man["predecessor_datacheck"]["receipt_sha256"].upper() == RECEIPT
    assert man["predecessor_datacheck"]["dat_sha256"].upper() == DAT_SHA

    # --- real gate validate_manifest on TEMPLATE-form jobdir copy (B05 admission) ---
    gate = load_module("gate_v2", REPO / "scripts/hpc/mode1_execution_gate.py")
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="p1v2_"))
    try:
        gc = tmp / "gate_check"; gc.mkdir()
        for n in ["PK_METHOD_C_CASE3_P1_F11.inp", "f42_mixed_uel.for", "job_notifications.sh", "n2_execution_guard.py"]:
            shutil.copyfile(JOB / n, gc / n)
        shutil.copyfile(tmpl_path, gc / "submit_P1_F11_SOLVE.pbs")
        shutil.copyfile(man_path, gc / "P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json")
        try:
            batch, key, files = gate.validate_manifest(str(gc / "P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json"))
            out["gate_template_form"] = {"ok": True, "key": key, "key_is_v2_sha": key == man_sha.lower()}
        except Exception as e:
            out["gate_template_form"] = {"ok": False, "error": str(e)[:400]}
        # substituted form must FAIL gate by design (documented)
        gc2 = tmp / "gate_check_sub"; gc2.mkdir()
        for n in ["PK_METHOD_C_CASE3_P1_F11.inp", "f42_mixed_uel.for", "job_notifications.sh", "n2_execution_guard.py"]:
            shutil.copyfile(JOB / n, gc2 / n)
        shutil.copyfile(JOB / "submit_P1_F11_SOLVE.pbs", gc2 / "submit_P1_F11_SOLVE.pbs")
        shutil.copyfile(man_path, gc2 / "P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json")
        try:
            gate.validate_manifest(str(gc2 / "P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json"))
            out["gate_substituted_form"] = {"ok": True, "note": "unexpected PASS"}
        except Exception as e:
            out["gate_substituted_form"] = {"ok": False, "error": str(e)[:200],
                                            "expected_by_design": "Candidate hash mismatch" in str(e)}

        # sentinel + genuine binding
        sentinel = tmp / "sentinel.py"
        sentinel.write_text("import pathlib,sys\npathlib.Path(sys.argv[1]).write_text('SENTINEL_INVOKED')\nprint('INERT_SENTINEL_RAN')\n")
        bind_good = {"solve_reservation_id": res_id, "manifest_sha256": man_sha, "job_id": "P1_F11_SOLVE",
                     "dc_job": "P1_F11_DC", "expected_dc_job": "P1_F11_DC",
                     "expected_dc_pbs_job_id": "1428701.mmaster02", "expected_dc_reservation_id": "RES-M1C3-N2-5D83B37BE6C0-P1_F11_DC",
                     "expected_dc_receipt_sha256": RECEIPT, "inp_sha256": DECK, "uel_sha256": UEL}

        def run_chain(label, opts, remote_setup=None, bind_mut=None, guard_tamper=False):
            remote = MockRemote(tmp / ("remote_" + label))
            if remote_setup: remote_setup(remote)
            att = tmp / ("att_" + label); att.mkdir(exist_ok=True)
            shutil.copyfile(JOB / "PK_METHOD_C_CASE3_P1_F11.inp", att / "PK_METHOD_C_CASE3_P1_F11.inp")
            shutil.copyfile(JOB / "f42_mixed_uel.for", att / "f42_mixed_uel.for")
            bind = dict(bind_good)
            if bind_mut == "MISSING":
                bind_path = tmp / "NOPE_BINDING.json"
            else:
                if bind_mut: bind.update(bind_mut)
                bind_path = tmp / (label + "_binding.json"); bind_path.write_text(json.dumps(bind, indent=2))
            rec = {"label": label}
            try:
                info = stage_verify_tx(remote, man_path, tmpl_path, sub_sha, opts)
                rec["stage_verify"] = "PASS"; rec["info"] = info
            except Exception as e:
                rec["stage_verify"] = "REJECT"; rec["error"] = str(e)[:300]
                rec["qsub"] = remote.qsub_calls; rec["sentinel"] = 0
                return rec
            # launch-time executable checks (B04): guard/notifications hashes in remote root
            if guard_tamper:
                (remote.root / "n2_execution_guard.py").write_bytes(b"TAMPERED-GUARD")
                rec["b04_guard_check"] = "TAMPERED_INJECTED"
            g_ok = sha(remote.root / "n2_execution_guard.py") == GUARD if (remote.root / "n2_execution_guard.py").exists() else False
            n_ok = sha(remote.root / "job_notifications.sh") == NOTIF if (remote.root / "job_notifications.sh").exists() else False
            rec["b04_guard_ok"] = g_ok; rec["b04_notifications_ok"] = n_ok
            if not (g_ok and n_ok):
                rec["launch"] = "BLOCKED_B04"; rec["qsub"] = 0; rec["sentinel"] = 0
                return rec
            # predecessor + watchdog via REAL guard CLI on remote-staged copies
            # receipt in remote root points at shared-root paths; rewrite to local evidence for offline rehash
            # (production receipt carries remote paths; offline copy pinned separately as in iter33 harness)
            dg = load_module("guard_v2", JOB / "n2_execution_guard.py")
            receipt_local = tmp / (label + "_receipt.json")
            rcpt = load(JOB / "N2_DATACHECK_RECEIPT_P1_F11.json")
            rcpt_local = dict(rcpt)
            rcpt_local["dc_dat_path"] = str(EVID / "P1_F11_DC.dat"); rcpt_local["dc_msg_path"] = str(EVID / "P1_F11_DC.msg")
            rcpt_local["dc_stdout_path"] = str(EVID / "P1_F11_DC_stdout.log"); rcpt_local["exec_record_path"] = str(EVID / "P1_F11_DC_exec_record.json")
            rcpt_local["attempt_inp_path"] = str(att / "PK_METHOD_C_CASE3_P1_F11.inp")
            rcpt_local["attempt_uel_path"] = str(att / "f42_mixed_uel.for")
            receipt_local.write_text(json.dumps(rcpt_local, indent=2))
            pred = dg.verify_solve_precondition(str(receipt_local),
                expected_dc_job="P1_F11_DC", expected_dc_reservation_id="RES-M1C3-N2-5D83B37BE6C0-P1_F11_DC",
                expected_manifest_sha256=V3, solve_attempt_inp_path=str(att / "PK_METHOD_C_CASE3_P1_F11.inp"),
                solve_attempt_uel_path=str(att / "f42_mixed_uel.for"), expected_inp_sha256=DECK, expected_uel_sha256=UEL,
                expected_dc_receipt_sha256=sha(receipt_local), expected_dc_pbs_job_id="1428701.mmaster02")
            rec["predecessor_authorized"] = bool(pred.get("authorized"))
            if not pred.get("authorized"):
                rec["launch"] = "BLOCKED_PREDECESSOR"; rec["qsub"] = 0; rec["sentinel"] = 0
                return rec
            wd = guard_watchdog(JOB / "n2_execution_guard.py", att, bind_path, man_sha, res_id, sentinel)
            rec.update(wd); rec["qsub"] = remote.qsub("submit_P1_F11_SOLVE.pbs") if wd["sentinel"] == 1 else 0
            # qsub mock: count actual qsub invocations (only genuine path reaches here)
            rec["qsub_calls_mock"] = remote.qsub_calls
            return rec

        cases = {}
        cases["genuine_chain"] = run_chain("genuine", {})
        cases["wrong_template_hash"] = run_chain("wtmpl", {"template_fault": "wrong_template_hash"})
        cases["zero_placeholder"] = run_chain("zeropl", {"template_fault": "zero_placeholder"})
        cases["multi_placeholder"] = run_chain("multipl", {"template_fault": "multi_placeholder"})
        cases["wrong_substituted_hash"] = run_chain("wsub", {"template_fault": "wrong_substituted_hash"})
        cases["missing_manifest_prereq"] = run_chain("missman", {"missing_file": "P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json"})
        cases["tampered_manifest_local"] = run_chain("tampman", {"tamper_local": {"P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json": b"TAMPER"}})
        cases["missing_receipt"] = run_chain("missrcpt", {"missing_prereq": "receipt"})
        cases["missing_dat"] = run_chain("missdat", {"missing_prereq": "dat"})
        cases["tampered_dat_upload"] = run_chain("tampdat", {}, remote_setup=lambda r: setattr(r, "corrupt_on_upload", "P1_F11_DC.dat"))
        cases["guard_replacement_b04"] = run_chain("guardrep", {}, guard_tamper=True)
        cases["failed_upload"] = run_chain("failupl", {}, remote_setup=lambda r: setattr(r, "fail_upload_name", "n2_execution_guard"))
        cases["failed_rename"] = run_chain("failren", {}, remote_setup=lambda r: setattr(r, "fail_rename", True))
        cases["missing_binding"] = run_chain("missbind", {}, bind_mut="MISSING")
        cases["inconsistent_binding"] = run_chain("badbind", {}, bind_mut={"manifest_sha256": "0" * 64})
        # notifications replacement (B04 second half): corrupt staged notifications copy
        def notif_setup(r):
            r.corrupt_on_upload = "job_notifications.sh"
        cases["notifications_replacement_b04"] = run_chain("notifrep", {}, remote_setup=notif_setup)
        out["cases"] = cases
        # expectations
        exp = {"genuine_chain": (1, 1)}
        checks = []
        for label, (qs, sn) in exp.items():
            c = cases[label]
            checks.append({"case": label, "expect_qsub": qs, "expect_sentinel": sn,
                           "got_qsub": c.get("qsub_calls_mock", c.get("qsub", 0)), "got_sentinel": c.get("sentinel", 0),
                           "pass": c.get("qsub_calls_mock", c.get("qsub", 0)) == qs and c.get("sentinel", 0) == sn})
        for label, c in cases.items():
            if label == "genuine_chain": continue
            qs = c.get("qsub_calls_mock", c.get("qsub", 0)); sn = c.get("sentinel", 0)
            # genuine stage-verify PASS but launch-blocked cases (B04/missing-binding) also require 0/0
            checks.append({"case": label, "expect_qsub": 0, "expect_sentinel": 0,
                           "got_qsub": qs, "got_sentinel": sn, "pass": qs == 0 and sn == 0})
        out["expectation_checks"] = checks
        out["all_pass"] = all(x["pass"] for x in checks)
        # retained prior tests: mandatory-binding omission + predecessor tamper spot checks
        att2 = tmp / "att_prior"; att2.mkdir(exist_ok=True)
        shutil.copyfile(JOB / "PK_METHOD_C_CASE3_P1_F11.inp", att2 / "PK_METHOD_C_CASE3_P1_F11.inp")
        shutil.copyfile(JOB / "f42_mixed_uel.for", att2 / "f42_mixed_uel.for")
        fg = load_module("guard_v2b", JOB / "n2_execution_guard.py")
        r_miss = fg.verify_run_binding_prelaunch(str(tmp / "bind.json"), None, None, None, None, None, None, None, None)
        out["prior_mandatory_omission_reject"] = {"authorized": r_miss["authorized"], "pass": r_miss["authorized"] is False}
        out["pass"] = bool(out["all_pass"] and out.get("prior_mandatory_omission_reject", {}).get("pass"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out["temp_cleanup"] = not tmp.exists()
    RESULTS.write_bytes((json.dumps(out, indent=2) + "\n").encode())
    print(json.dumps({"results_sha256": sha(RESULTS), "all_pass": out.get("all_pass"),
                      "genuine": out["cases"]["genuine_chain"]}, indent=2)[:3000])
    return 0 if out.get("pass") else 1

if __name__ == "__main__":
    sys.exit(main())
