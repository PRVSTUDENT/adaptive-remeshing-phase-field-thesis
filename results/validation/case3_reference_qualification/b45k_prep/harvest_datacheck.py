"""Harvest + classify B45K datacheck 1428728 outcome (read-only; run after the job finishes).

Corrective revision A4_B45K_HARVEST_EXTRACT_CORRECTION_V1 (offline code correction; 0 PBS;
NEVER resubmit B45K 1428728 -- this script only reads scheduler/attempt files).

Corrected defects
-----------------
(1) The sha256sum output is now PARSED and COMPARED with EXPECT for the STAGED copies
    (run dir) AND the ATTEMPT-LOCAL executed copies (attempts/<attempt>/); job_state and
    Exit_status are parsed and ASSERTED (job_state == F, Exit_status == 0); the
    matched-line lists are no longer capped at [:12]; PASS/FAIL is computed in code
    (evaluate_verdict -> booleans) instead of living in a free-text string.

Usage:  python harvest_datacheck.py             # harvest over the guarded SSH wrapper
        python harvest_datacheck.py --self-check # offline parser/verdict checks, no SSH
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

try:
    ROOT = pathlib.Path(__file__).resolve().parents[4]
except IndexError:  # copied out of the repository layout
    ROOT = pathlib.Path(__file__).resolve().parent

RUN = "/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1"
PBS_JOB_ID = "1428728.mmaster02"
ATTEMPT_ID = "c3b45k_riks_dc_1428728.mmaster02"
ATTEMPT_DIR = f"{RUN}/attempts/{ATTEMPT_ID}"
WRAPPER = ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"

EXPECT = {
    "PK_C3_B45K_RIKS.inp": "B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9",
    "f42_mixed_uel.for": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
}
JOB_STATE_EXPECTED = "F"
EXIT_STATUS_EXPECTED = 0

ATTEMPT_FILES = ("C3_B45K_RIKS_DC.dat", "C3_B45K_RIKS_DC.msg",
                 "C3_B45K_RIKS_DC_stdout.log", "C3_B45K_RIKS_DC_exec_record.json")
SCAN_PATTERN = r"DATACHECK COMPLETE|ERROR|WARNING|RIKS|Exit"
ERROR_PATTERN = re.compile(r"\*\*\*ERROR|^\s*ERROR:|terminated from a user subroutine", re.I | re.M)
ERROR_COUNT_PATTERNS = (
    re.compile(r"WITH\s+(\d+)\s+FATAL\s+ERROR", re.I),
    re.compile(r"WITH\s+(\d+)\s+ERROR\s+MESSAGES", re.I),
    re.compile(r"(\d+)\s+FATAL\s+ERRORS", re.I),
)


def remote(cmd):
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        str(WRAPPER), "-RemoteCommand", cmd],
                       capture_output=True, text=True, timeout=180)
    return r.stdout + r.stderr


# --------------------------------------------------------------------------- parsing
def parse_sha256sum(text):
    """Parse `sha256sum` output -> {path: UPPERCASE 64-hex digest}.

    Handles GNU text mode ("HEX  path"), GNU binary mode ("HEX *path"), BSD form
    ("SHA256 (path) = hex"); error lines ("sha256sum: path: No such file...") are ignored
    so a missing file simply never appears (fail-closed in compare_hashes).
    """
    out = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"^SHA256\s*\((.+)\)\s*=\s*([0-9a-fA-F]{64})$", line)
        if m:
            out[m.group(1).strip()] = m.group(2).upper()
            continue
        parts = line.split(None, 1)
        if len(parts) != 2 or not re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            continue
        path = parts[1].strip()
        if path.startswith("*"):
            path = path[1:]
        out[path] = parts[0].upper()
    return out


def parse_qstat_fields(text):
    """Parse `qstat -xf` 'key = value' lines (job_state, Exit_status, resources_used...)."""
    fields = {}
    for line in text.splitlines():
        m = re.match(r"\s*([A-Za-z_][\w.]*)\s*=\s*(.*?)\s*$", line)
        if m:
            fields[m.group(1)] = m.group(2)
    return fields


def parse_job_id(text):
    m = re.search(r"Job Id:\s*(\S+)", text)
    return m.group(1).strip() if m else None


def _by_basename(hashes):
    # sha256sum paths are absolute remote paths; EXPECT is keyed by file name.
    # Collisions (same basename twice) are impossible for the two distinct staged names.
    return {path.rsplit("/", 1)[-1]: digest for path, digest in hashes.items()}


def compare_hashes(actual, expected):
    """Compare {path: digest} against {name: digest}; returns structured per-file result."""
    actual_by_name = _by_basename(actual)
    files = {}
    for name, exp in expected.items():
        act = actual_by_name.get(name)
        files[name] = {"expected": exp.upper(), "actual": act,
                       "match": act is not None and act == exp.upper()}
    return {"all_match": bool(files) and all(v["match"] for v in files.values()),
            "files": files,
            "unexpected_files": sorted(set(actual_by_name) - set(expected))}


def scan_lines(body, pattern=SCAN_PATTERN):
    """All matching lines (stripped). Deliberately UNCAPPED -- no [:12] truncation."""
    rx = re.compile(pattern, re.I)
    return [line.strip() for line in body.splitlines() if rx.search(line)]


def positive_error_counts(text):
    hits = []
    for rx in ERROR_COUNT_PATTERNS:
        for m in rx.finditer(text or ""):
            if int(m.group(1)) > 0:
                hits.append(m.group(0))
    return hits


# --------------------------------------------------------------------------- assertions / verdict
def assert_scheduler_outcome(qstat_fields):
    """Hard assertion: PBS job_state must be F and Exit_status must be 0."""
    js = qstat_fields.get("job_state")
    es = qstat_fields.get("Exit_status")
    assert js == JOB_STATE_EXPECTED, f"job_state={js!r} != {JOB_STATE_EXPECTED!r}"
    assert es is not None and str(es).strip() == str(EXIT_STATUS_EXPECTED), \
        f"Exit_status={es!r} != {EXIT_STATUS_EXPECTED}"
    return {"job_state": js, "Exit_status": int(str(es).strip())}


def evaluate_verdict(evidence):
    """Compute PASS/FAIL in code from booleans over the harvested evidence."""
    q = evidence.get("qstat_fields") or {}
    checks = {}
    checks["pbs_job_id_matches"] = evidence.get("qstat_job_id") == evidence.get("pbs_job_id")
    checks["job_state_present"] = "job_state" in q
    checks["job_state_F"] = q.get("job_state") == JOB_STATE_EXPECTED
    checks["exit_status_present"] = "Exit_status" in q
    try:
        checks["exit_status_zero"] = int(str(q.get("Exit_status", "")).strip()) == EXIT_STATUS_EXPECTED
    except ValueError:
        checks["exit_status_zero"] = False
    for label in ("staged", "attempt"):
        hashes = evidence.get(label + "_hashes") or {}
        checks[label + "_hashes_all_match"] = bool(hashes.get("all_match"))

    dat = evidence.get("dat_text") or ""
    msg = evidence.get("msg_text") or ""
    stdout = evidence.get("stdout_text") or ""
    checks["dat_present"] = bool(dat.strip())
    checks["datacheck_complete"] = bool(re.search(r"ANALYSIS\s+DATACHECK\s+COMPLETE", dat, re.I))
    checks["riks_step2_accepted"] = bool(re.search(r"^\s*\*STATIC\s*,\s*RIKS", dat, re.M | re.I))
    checks["dat_no_error_lines"] = (not ERROR_PATTERN.search(dat)) and not positive_error_counts(dat)
    checks["msg_no_error_lines"] = (not ERROR_PATTERN.search(msg)) and not positive_error_counts(msg)
    checks["stdout_job_completed"] = bool(re.search(r"Abaqus\s+JOB\s+\S+\s+COMPLETED", stdout))

    failures = [name for name, ok in checks.items() if not ok]
    return {"verdict": "PASS" if not failures else "FAIL",
            "checks": checks,
            "failures": failures}


# --------------------------------------------------------------------------- harvest
def harvest():
    q_text = remote(f"qstat -xf {PBS_JOB_ID}")
    q_fields = parse_qstat_fields(q_text)
    staged_text = remote(f"sha256sum -- {RUN}/PK_C3_B45K_RIKS.inp {RUN}/f42_mixed_uel.for")
    attempt_text = remote(f"sha256sum -- {ATTEMPT_DIR}/PK_C3_B45K_RIKS.inp {ATTEMPT_DIR}/f42_mixed_uel.for")
    bodies = {fname: remote(f"cat -- {ATTEMPT_DIR}/{fname}") for fname in ATTEMPT_FILES}

    evidence = {
        "pbs_job_id": PBS_JOB_ID,
        "qstat_job_id": parse_job_id(q_text),
        "qstat_fields": q_fields,
        "staged_hashes": compare_hashes(parse_sha256sum(staged_text), EXPECT),
        "attempt_hashes": compare_hashes(parse_sha256sum(attempt_text), EXPECT),
        "dat_text": bodies["C3_B45K_RIKS_DC.dat"],
        "msg_text": bodies["C3_B45K_RIKS_DC.msg"],
        "stdout_text": bodies["C3_B45K_RIKS_DC_stdout.log"],
    }

    try:
        scheduler_assertion = assert_scheduler_outcome(q_fields)
    except AssertionError as exc:
        scheduler_assertion = {"error": str(exc)}

    out = {
        "harvest": "A4_B45K_HARVEST_EXTRACT_CORRECTION_V1",
        "pbs_job_id": PBS_JOB_ID,
        "attempt_id": ATTEMPT_ID,
        "run_dir": RUN,
        "pbs_resubmitted": False,
        "qstat_excerpt": [l.strip() for l in q_text.splitlines()
                          if any(k in l for k in ("Job Id", "job_state", "Exit_status", "resources_used"))],
        "qstat_fields": q_fields,
        "scheduler_assertion": scheduler_assertion,
        "attempts_ls": remote(f"ls -la -- {RUN}/attempts/").splitlines(),
        "attempt_ls": remote(f"ls -la -- {ATTEMPT_DIR}/").splitlines(),
        "staged_sha256sum_raw": staged_text.splitlines(),
        "attempt_sha256sum_raw": attempt_text.splitlines(),
        "staged_hashes": evidence["staged_hashes"],
        "attempt_hashes": evidence["attempt_hashes"],
        "expect": EXPECT,
        "verdict": evaluate_verdict(evidence),
    }
    for fname, body in bodies.items():
        matched = scan_lines(body)
        out[fname] = {"chars": len(body), "n_matched": len(matched), "matched_lines": matched}
    return out


# --------------------------------------------------------------------------- self-check
def _self_check():
    sha_text = ("b3e2494ad4953ac9f0c2a9dfbdb09cd77bab1cb80f123b0dab74de215ee632c9"
                "  /scratchtemp/x/PK_C3_B45K_RIKS.inp\n"
                "ce8d5edcd2911dcb018bb15275271f874e7ea62b8fb48cf4a8297469a83acdd6"
                "  /scratchtemp/x/f42_mixed_uel.for\n"
                "sha256sum: /scratchtemp/x/missing.dat: No such file or directory\n")
    parsed = parse_sha256sum(sha_text)
    assert parsed["/scratchtemp/x/PK_C3_B45K_RIKS.inp"] == EXPECT["PK_C3_B45K_RIKS.inp"]
    ok = compare_hashes(parsed, EXPECT)
    assert ok["all_match"], ok
    bad = dict(parsed)
    bad["/scratchtemp/x/f42_mixed_uel.for"] = "0" * 64
    bad_cmp = compare_hashes(bad, EXPECT)
    assert not bad_cmp["all_match"] and not bad_cmp["files"]["f42_mixed_uel.for"]["match"]
    # binary-mode marker parsed, basename still matched
    bin_cmp = compare_hashes(parse_sha256sum(f"{EXPECT['PK_C3_B45K_RIKS.inp']} *PK_C3_B45K_RIKS.inp"), EXPECT)
    assert bin_cmp["files"]["PK_C3_B45K_RIKS.inp"]["match"] and not bin_cmp["all_match"]

    q = parse_qstat_fields(" Job Id: 1428728.mmaster02\n job_state = F\n Exit_status = 0\n"
                           " resources_used.walltime = 00:00:23\n")
    assert q["job_state"] == "F" and q["Exit_status"] == "0" and q["resources_used.walltime"] == "00:00:23"
    assert assert_scheduler_outcome(q) == {"job_state": "F", "Exit_status": 0}
    raised = False
    try:
        assert_scheduler_outcome({"job_state": "R", "Exit_status": "0"})
    except AssertionError:
        raised = True
    assert raised, "non-F job_state must be asserted against"

    body = "\n".join(["***WARNING: THE *ELEMENT OUTPUT OPTION IS NOT SUPPORTED FOR USER ELEMENTS"] * 30)
    assert len(scan_lines(body)) == 30, "match cap [:12] must be gone"

    good = {
        "pbs_job_id": PBS_JOB_ID, "qstat_job_id": PBS_JOB_ID,
        "qstat_fields": {"job_state": "F", "Exit_status": "0"},
        "staged_hashes": ok, "attempt_hashes": ok,
        "dat_text": ("***WARNING: THE NLGEOM FLAG SHOULD BE ACTIVATED FOR THE RIKS STEP.\n"
                     "*STATIC, RIKS\nANALYSIS DATACHECK COMPLETE\n"),
        "msg_text": "",
        "stdout_text": "Abaqus JOB C3_B45K_RIKS_DC COMPLETED\n",
    }
    v = evaluate_verdict(good)
    assert v["verdict"] == "PASS", v
    mutations = [
        ("job_state_F", dict(good, qstat_fields={"job_state": "R", "Exit_status": "0"})),
        ("exit_status_zero", dict(good, qstat_fields={"job_state": "F", "Exit_status": "1"})),
        ("staged_hashes_all_match", dict(good, staged_hashes=bad_cmp)),
        ("attempt_hashes_all_match", dict(good, attempt_hashes=bad_cmp)),
        ("datacheck_complete", dict(good, dat_text="*STATIC, RIKS\n")),
        ("riks_step2_accepted", dict(good, dat_text="ANALYSIS DATACHECK COMPLETE\n")),
        ("dat_no_error_lines", dict(good, dat_text="***ERROR: bad\nANALYSIS DATACHECK COMPLETE\n")),
        ("msg_no_error_lines", dict(good, msg_text="ERROR: terminated from a user subroutine\n")),
        ("stdout_job_completed", dict(good, stdout_text="Abaqus JOB C3_B45K_RIKS_DC ABORTED\n")),
    ]
    for expected_failure, ev in mutations:
        mv = evaluate_verdict(ev)
        assert mv["verdict"] == "FAIL" and expected_failure in mv["failures"], (expected_failure, mv)
    return True


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--self-check" in argv:
        _self_check()
        print("harvest_datacheck self-check: PASS")
        return 0
    out = harvest()
    out_path = ROOT / "results/validation/case3_reference_qualification/b45k_prep/DC_HARVEST_RAW.json"
    out_path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
    print(f"wrote {out_path}")
    return 0 if out["verdict"]["verdict"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
