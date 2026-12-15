#!/usr/bin/env python
"""Independent replay of the frozen V4 offline regression matrix.

The reviewed matrix script (offline_tests/run_c07_rc03_matrix_v4.py, sha256
72A620E297EFE127C8728785E275EF867F4BD4B06790935F69CBEE9794BD9B51) is used
byte-for-byte and unpatched.  Its only forbidden side effect is that its own
``write_results`` writes the frozen record
``A6_V4/A6_OFFLINE_TEST_RESULTS_V4_RC03.json``, which this operation is not
allowed to modify.  This wrapper therefore monkey-patches the single module
global ``write_results`` to redirect BOTH of the script's write calls into
A6_V4_READINESS/ and runs the untouched ``main()``.

No other behaviour is changed: same source files, same driver, same toolchain
discovery, same 13-test matrix, same temp working directory.
"""
import hashlib
import io
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(HERE, os.pardir))
TESTS = os.path.join(PKG, "offline_tests")
MATRIX = os.path.join(TESTS, "run_c07_rc03_matrix_v4.py")
EXPECTED_MATRIX_SHA = ("72A620E297EFE127C8728785E275EF867F4BD4B06790935F69"
                       "CBEE9794BD9B51")
FROZEN_RECORD = os.path.join(PKG, "A6_V4", "A6_OFFLINE_TEST_RESULTS_V4_RC03.json")
EXPECTED_RECORD_SHA = ("87B840B852DC687DD8B199E3065AF210F0E87B54B44B6DE75"
                       "2F9222F5CA0BAAA")
OUT = os.path.join(HERE, "A6_V4_READINESS_OFFLINE_REPLAY_RESULTS_V1.json")
LOG = os.path.join(HERE, "A6_V4_READINESS_OFFLINE_REPLAY_LOG_V1.txt")


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def main():
    record = {
        "record": "A6_V4_READINESS_OFFLINE_REPLAY_V1",
        "operation_id": "A6_RC03_V4_NATIVE_QUALIFICATION_READINESS_CLOSURE_V1",
        "executor_agent": "AGENT_06",
        "matrix_script": "offline_tests/run_c07_rc03_matrix_v4.py",
        "matrix_script_sha256": sha256_file(MATRIX),
        "matrix_script_sha256_expected": EXPECTED_MATRIX_SHA,
        "matrix_script_unmodified": sha256_file(MATRIX) == EXPECTED_MATRIX_SHA,
        "frozen_record_sha256_before": sha256_file(FROZEN_RECORD),
        "write_redirection": (
            "module-global write_results monkey-patched to write "
            "A6_V4_READINESS_OFFLINE_REPLAY_RESULTS_V1.json; the frozen "
            "A6_V4/A6_OFFLINE_TEST_RESULTS_V4_RC03.json is never opened for write"
        ),
        "command": [sys.executable, "replay_v4_offline_matrix_v1.py"],
        "cwd": HERE,
        "python_version": sys.version.split()[0],
        "python_executable": sys.executable,
    }
    if record["matrix_script_sha256"] != EXPECTED_MATRIX_SHA:
        record["verdict"] = "FAIL"
        record["reason"] = "matrix script identity mismatch - replay refused"
        with open(OUT, "w", encoding="utf-8", newline="\n") as f:
            json.dump(record, f, indent=1, sort_keys=True)
        return 2

    sys.path.insert(0, TESTS)
    import importlib.util
    spec = importlib.util.spec_from_file_location("a6_v4_matrix", MATRIX)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    redirected = []

    def patched_write_results(R_, path):
        redirected.append(path)
        return mod._a6_orig_write_results(R_, OUT)

    mod._a6_orig_write_results = mod.write_results
    mod.write_results = patched_write_results

    buf = io.StringIO()
    t0 = time.time()
    rc = 0
    err = None
    try:
        old = sys.stdout
        sys.stdout = buf
        try:
            mod.main()
        finally:
            sys.stdout = old
    except SystemExit as e:
        rc = int(e.code or 0)
    except Exception:
        rc = 1
        err = traceback.format_exc()
    dt = time.time() - t0

    out_txt = buf.getvalue()
    with open(LOG, "w", encoding="utf-8", newline="\n") as f:
        f.write(out_txt)
        if err:
            f.write("\n--- TRACEBACK ---\n" + err)

    record.update({
        "return_code": rc,
        "wall_seconds": round(dt, 2),
        "stdout_captured_chars": len(out_txt),
        "stdout_log": os.path.basename(LOG),
        "stdout_log_sha256": sha256_file(LOG),
        "write_calls_intercepted": len(redirected),
        "write_paths_requested_by_matrix": redirected,
        "frozen_record_sha256_after": sha256_file(FROZEN_RECORD),
        "frozen_record_unmodified": sha256_file(FROZEN_RECORD) == EXPECTED_RECORD_SHA,
        "exception": err,
        "replay_results_path": os.path.basename(OUT),
        "replay_results_sha256": sha256_file(OUT) if os.path.exists(OUT) else None,
    })
    with open(OUT, "r", encoding="utf-8") as f:
        rep = json.load(f)
    record["replay_summary"] = rep.get("SUMMARY")
    record["replay_test_verdicts"] = {
        k: v.get("verdict") for k, v in sorted(rep.items()) if k != "SUMMARY"
    }
    record["verdict"] = (
        "PASS" if (rc == 0 and record["frozen_record_unmodified"]
                   and rep.get("SUMMARY", {}).get("verdict") == "PASS")
        else "FAIL")
    dest = os.path.join(HERE, "A6_V4_READINESS_OFFLINE_REPLAY_RECEIPT_V1.json")
    with open(dest, "w", encoding="utf-8", newline="\n") as f:
        json.dump(record, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps(record["replay_summary"], sort_keys=True))
    print("verdict", record["verdict"], "rc", rc, "wall", dt)
    return 0 if record["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
