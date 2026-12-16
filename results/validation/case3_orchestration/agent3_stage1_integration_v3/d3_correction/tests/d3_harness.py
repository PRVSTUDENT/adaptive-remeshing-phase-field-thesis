# -*- coding: utf-8 -*-
"""d3_harness.py

Shared build/run machinery for the ORCH61 D3 correction regressions.

Builds, with the locally available MinGW-w64 gfortran 13.2.0:

  a6_d3_cand.exe  the corrected RC03 V4 descendant under test
  a6_d3_inj.exe   a TEST-ONLY fault-injection copy of the same source in
                  which the single INQUIRE status of IRCPT_PRESENT is
                  forced to a non-zero value, used ONLY to exercise the
                  ERROR_OR_INDETERMINATE branch of the callers (no
                  filesystem condition available on this platform makes
                  gfortran's INQUIRE return a non-zero IOSTAT)

plus A6_D3_UNIT_DRIVER.F90 and A6_HARNESS_STUBS.F90.

EVERY test is SYNTHETIC (source-level).  No Abaqus solver, no PBS, no
network, 0 solver runs.
"""
from __future__ import print_function

import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
D3 = os.path.abspath(os.path.join(HERE, ".."))
REPO = os.path.abspath(os.path.join(D3, "..", "..", "..", "..", ".."))
OFFLINE = os.path.join(REPO, "models", "pandey_kumar_mode1",
                      "329_agent6_c00_pipeline", "offline_tests")
PARENT_REL = ("models/pandey_kumar_mode1/329_agent6_c00_pipeline/"
              "restart_variant_rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for")
PARENT = os.path.join(REPO, PARENT_REL)
PARENT_SHA = ("92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF"
              "45CBE2F34F")
CAND = os.path.join(D3, "f42_mixed_uel_restart_aware_rc03_v4_d3.for")
DRIVER = os.path.join(HERE, "A6_D3_UNIT_DRIVER.F90")
STUBS = os.path.join(OFFLINE, "A6_HARNESS_STUBS.F90")
ABA = os.path.join(OFFLINE, "ABA_PARAM.INC")
WORK = os.path.join(D3, "_work", "harness")
JOBS = os.path.join(WORK, "jobs")

GF = (os.environ.get("A6_GFORTRAN")
      or r"C:\strawberry\c\bin\x86_64-w64-mingw32-gfortran.exe")
GCC = os.environ.get("A6_GCC") or r"C:\strawberry\c\bin\gcc.exe"
BDIR = os.environ.get("A6_GFORTRAN_B") or (
    r"C:/strawberry/c/libexec/gcc/x86_64-w64-mingw32/13.1.0/")

ANCHOR_RE = re.compile(r"A6_UEL_ANCHOR = '([0-9A-F]{32})'//\n"
                       r"\s+1\s+'([0-9A-F]{32})'")


def sha256_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()


def anchor_of(path):
    t = open(path, "rb").read().decode("latin-1")
    m = ANCHOR_RE.search(t)
    if not m:
        return None
    d = m.group(1) + m.group(2)
    z = "0" * 32
    chk = t.replace(d[:32] + "'//\n     1                '" + d[32:],
                    z + "'//\n     1                '" + z)
    return hashlib.sha256(chk.encode("latin-1")).hexdigest().upper()


def _run(cmd, cwd=None):
    pr = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, timeout=600)
    return pr.returncode, pr.stdout.decode("utf-8", "replace")


def make_injected(path):
    """TEST-ONLY: force the IRCPT_PRESENT inquiry status to a non-zero value."""
    t = open(CAND, "rb").read().decode("latin-1")
    old = ("      INQUIRE(FILE=TRIM(FNAME), EXIST=LEX, IOSTAT=IOS)\n"
           "      IRCPT_PRESENT = IRCPT_CLASSIFY(LEX, IOS)\n")
    new = ("C     TEST-ONLY FAULT INJECTION (never shipped):\n"
           "      IOS = 29\n"
           "      LEX = .FALSE.\n"
           "      IRCPT_PRESENT = IRCPT_CLASSIFY(LEX, IOS)\n")
    assert t.count(old) == 1, "injection site not unique"
    t2 = t.replace(old, new)
    assert t2 != t
    open(path, "wb").write(t2.encode("latin-1"))
    return path


def build(force=False):
    """Compile and link the harness executables; returns a build record."""
    os.makedirs(WORK, exist_ok=True)
    inj_src = os.path.join(WORK, "f42_rc03_v4_d3_INJECTED.for")
    make_injected(inj_src)
    exes = {}
    log = []
    bopt = ["-B", BDIR] if BDIR else []
    fx = ["-std=legacy", "-ffixed-form", "-ffixed-line-length-132",
          "-I", OFFLINE]
    fr = ["-std=legacy", "-ffree-form", "-ffree-line-length-none",
          "-I", OFFLINE]
    for tag, src, flags in (("stubs", STUBS, fr), ("driver", DRIVER, fr),
                            ("cand", CAND, fx), ("inj", inj_src, fx)):
        obj = os.path.join(WORK, tag + ".o")
        rc, out = _run([GF] + bopt + flags + ["-c", src, "-o", obj])
        log.append({"compile": tag, "rc": rc, "tail": out[-800:]})
        if rc != 0:
            return {"ok": False, "log": log}
    for exe, objs in (("a6_d3_cand.exe", ["stubs.o", "cand.o", "driver.o"]),
                      ("a6_d3_inj.exe", ["stubs.o", "inj.o", "driver.o"])):
        exe_p = os.path.join(WORK, exe)
        objs_p = [os.path.join(WORK, o) for o in objs]
        rc, out = _run([GCC] + objs_p + ["-o", exe_p, "-lgfortran",
                                        "-lquadmath", "-lm"])
        log.append({"link": exe, "rc": rc, "tail": out[-800:]})
        if rc == 0:
            exes[exe] = exe_p
    return {"ok": len(exes) == 2, "exes": exes, "log": log,
            "injected_source": inj_src}


def run(exe, args, jobdir):
    os.makedirs(jobdir, exist_ok=True)
    env = dict(os.environ)
    env["A6_JOBDIR"] = jobdir
    pr = subprocess.run([exe] + list(args), cwd=jobdir, env=env,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        timeout=300)
    u7 = ""
    p7 = os.path.join(jobdir, "a6_unit7.log")
    if os.path.exists(p7):
        u7 = open(p7, "r", encoding="utf-8", errors="replace").read()
    return {"cmd": [exe] + list(args), "rc": pr.returncode,
            "out": pr.stdout.decode("utf-8", "replace"), "unit7": u7,
            "dir": jobdir}


def rlc(out, tag):
    for l in out.splitlines():
        if l.startswith("D3 RLC " + tag + " "):
            p = l.split()
            keys = ["stage", "fail", "armed", "mode", "modeok", "snapdone",
                    "nwrite", "lop4", "wstep", "winc", "maxidx", "nrec"]
            return dict(zip(keys, [int(x) for x in p[3:3 + len(keys)]]))
    return None


def value(out, tag):
    for l in out.splitlines():
        if l.startswith("D3 IRCPT " + tag + " "):
            return int(l.split()[-1].split("=")[-1])
    return None


def unit94_opened(out, tag):
    for l in out.splitlines():
        if l.startswith("D3 UNIT94 " + tag + " "):
            return l.split("=")[-1].strip() == "T"
    return None


def classify_table(out):
    rows = []
    for l in out.splitlines():
        m = re.match(r"D3 CLASSIFY lex=\s*(\w+)\s+ios=(-?\d+)\s+->\s+(-?\d+)", l)
        if m:
            rows.append({"lex": m.group(1) == "T", "ios": int(m.group(2)),
                         "result": int(m.group(3))})
    return rows


# ----------------------------------------------------------------------
# controller contract files, written by the RETAINED, UNMODIFIED writer of
# run_c07_rc03_matrix_v4.py (write_contract), so the descriptor and the
# attempt authorisation have exactly the shape a native controller must
# produce.
# ----------------------------------------------------------------------
_RET = None
CAMP = "C3_C07_HOLD_GATE_QUALIFICATION_V1"
OPER = "A6_RC03_V4_RECEIPT_PRESENCE_NATIVE_ABORT_CORRECTION_V1"
ATTEMPT = "A6Q-D3-ATTEMPT-0001"
AUTH_ID = "A6Q-D3-AUTHORIZATION-0001"
DECK_SHA = "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366"


def retained():
    global _RET
    if _RET is None:
        import importlib.util
        sys.path.insert(0, OFFLINE)
        spec = importlib.util.spec_from_file_location(
            "retained_v4_matrix", os.path.join(OFFLINE,
                                               "run_c07_rc03_matrix_v4.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _RET = mod
    return _RET


def contract(d, mode="FRESH", job="D3JOB", pred="NONE", pred_dir="NONE",
             pred_reservation="NONE", hold_step=0, hold_inc=0,
             snapshot_sha256="NONE", receipt_sha256="NONE", nphys=6):
    m = retained()
    return m.write_contract(
        d, mode, job, pred=pred, nphys=nphys, pred_dir=pred_dir,
        campaign=CAMP, operation=OPER, uel_sha=sha256_file(CAND),
        anchor=anchor_of(CAND), deck_sha=DECK_SHA, mesh_sha="AB" * 32,
        pred_reservation=pred_reservation, hold_step=hold_step,
        hold_inc=hold_inc, snapshot_sha256=snapshot_sha256,
        receipt_sha256=receipt_sha256, attempt=ATTEMPT, auth_id=AUTH_ID)
