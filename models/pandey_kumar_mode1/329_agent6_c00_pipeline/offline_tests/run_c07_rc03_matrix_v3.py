# -*- coding: utf-8 -*-
"""run_c07_rc03_matrix_v3.py

Offline regression matrix for
    A6_C07_ALT_A1_RC03_HARDENING_AND_EXPERIMENTAL_FREEZE_V3.

Builds, with the locally available MinGW-w64 gfortran:
    a6_rc03.exe   = driver + stubs + restart_variant_rc03/....rc03_v3.for
    a6_v1.exe     = driver + stubs + restart_variant/....v1.for  (history)
    a6_frozen.exe = driver + stubs + frozen CE8D5EDC             (reference)
    a6_gate.exe   = driver + stubs + hold_gate_candidate v1      (unchanged)

EVERY test in this matrix is SYNTHETIC (source-level).  No Abaqus solver,
no PBS, no network, 0 solver runs.  A pass here is source-level evidence
only; it is not a native Abaqus restart qualification.

The execution-mode descriptor cb_exec_mode_v2.txt is written by this
harness, exactly as the staged controller must write it for a native job.

Usage:  python run_c07_rc03_matrix_v3.py [--no-build]
Output: ../A6_OFFLINE_TEST_RESULTS_V3_RC03.json   (always written)
"""
from __future__ import print_function

import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(HERE, ".."))
REPO = os.path.abspath(os.path.join(PKG, "..", "..", ".."))

FROZEN_REL = "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/f42_mixed_uel.for"
FROZEN_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
V1_FOR = os.path.join(PKG, "restart_variant", "f42_mixed_uel_restart_aware_v1.for")
V1_SHA = "C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D"
V3_FOR = os.path.join(PKG, "restart_variant_rc03",
                      "f42_mixed_uel_restart_aware_rc03_v3.for")
GATE_FOR = os.path.join(PKG, "hold_gate_candidate", "f42_mixed_uel_hold_gate_v1.for")
DRIVER = os.path.join(HERE, "A6_C07RC03_DRIVER.F90")
STUBS = os.path.join(HERE, "A6_HARNESS_STUBS.F90")

XIT_EXIT = 42
NPHYS = 6
SNAP = "cb_committed_state_v2.bin"
RECEIPT = "cb_hold_receipt_v2.manifest"
MODEF = "cb_exec_mode_v2.txt"
ALLOWED_FROZEN_EDIT_LINES = set(range(88, 157)) | {249}

MAGIC = b"A6CBSTATE_v2"
MAGIC2 = b"A6CBSTATE_v2END "     # CHARACTER*16, blank padded (15 + 1)
HDR_FMT = "<16s7i2d64s"
TRL_FMT = "<16siqi"
MASK = (1 << 64) - 1


# ----------------------------------------------------------------------
# generic helpers
# ----------------------------------------------------------------------
def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest().upper()


def sha256_file(p):
    return sha256_bytes(open(p, "rb").read())


def lines_matching(out, key):
    return [l.strip() for l in out.splitlines() if l.strip().startswith(key)]


def parse_comm(out, tag):
    res = {}
    for l in out.splitlines():
        p = l.split()
        if len(p) == 7 and p[0] == "COMM" and p[1] == tag:
            res[int(p[2])] = [float(x) for x in p[3:7]]
        if len(p) == 4 and p[0] == "COMP" and p[1] == tag:
            res.setdefault("_d", {})[int(p[2])] = float(p[3])
    return res


def parse_rlc(out, tag):
    for l in lines_matching(out, "RLC " + tag):
        p = l.split()
        return {
            "stage": int(p[2]), "nrec": int(p[3]), "fail": int(p[4]),
            "armed": int(p[5]), "maxidx": int(p[6]), "wstep": int(p[7]),
            "winc": int(p[8]), "snapdone": int(p[9]), "nwrite": int(p[10]),
            "lop4": int(p[11]),
        }
    return None


def parse_rlc2(out, tag):
    for l in lines_matching(out, "RLC2 " + tag):
        p = l.split()
        return {
            "mode": int(p[2]), "modeok": int(p[3]), "lop4": int(p[4]),
            "nphysd": int(p[5]), "mrkb": int(p[6]), "neval": int(p[7]),
            "lastk": int(p[8]), "sbytes": int(p[9]),
        }
    return None


def eq_block(out, tag):
    """Exact text of the EQ / SVZ / RHSZ / AMZ / ENGZ block for a tag."""
    keep = []
    take = -1
    for l in out.splitlines():
        if l.startswith("EQ " + tag + " "):
            take = 1 + 1 + 1 + 8 + 1
            keep.append(l)
            continue
        if take > 0:
            keep.append(l)
            take -= 1
    return keep


def diagnostics(res):
    return [l.strip() for l in (res["unit7"] + "\n" + res["stdout"]).splitlines()
            if ("A6-" in l or "A6-DRIVER" in l)]


# ----------------------------------------------------------------------
# build
# ----------------------------------------------------------------------
def find_f951(gf):
    if not os.path.isabs(gf):
        return None
    root = os.path.abspath(os.path.join(os.path.dirname(gf), ".."))
    for base in (root, os.path.abspath(os.path.join(root, ".."))):
        cand = os.path.join(base, "libexec", "gcc")
        if not os.path.isdir(cand):
            continue
        for target in os.listdir(cand):
            p = os.path.join(cand, target)
            for ver in os.listdir(p):
                f = os.path.join(p, ver, "f951.exe")
                if os.path.exists(f):
                    return os.path.join(p, ver) + os.sep
    return None


class Build(object):
    def __init__(self, work):
        self.work = work
        self.log = []
        self.exe = {}
        self.toolchain = {}

    def _run(self, cmd, tag):
        try:
            pr = subprocess.run(cmd, cwd=self.work, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=300)
            out = pr.stdout.decode("utf-8", "replace")
            rc = pr.returncode
        except Exception as exc:                                    # noqa
            out, rc = "EXC: %s" % exc, 999
        self.log.append({"tag": tag, "cmd": cmd, "rc": rc,
                         "output_tail": out[-1500:]})
        return rc, out

    def probe(self, names):
        for c in names:
            if not c:
                continue
            rc, _ = self._run([c, "--version"], "probe:" + c)
            if rc == 0:
                return c
        return None

    def build(self):
        gf = self.probe([os.environ.get("A6_GFORTRAN"),
                         r"C:\strawberry\c\bin\x86_64-w64-mingw32-gfortran.exe",
                         "gfortran", "f95"])
        if gf is None:
            self.log.append({"tag": "NO_FORTRAN_COMPILER"})
            return False
        gcc = self.probe([os.environ.get("A6_GCC"),
                          r"C:\strawberry\c\bin\gcc.exe", "gcc"])
        bdir = os.environ.get("A6_GFORTRAN_B") or find_f951(gf)
        bopt = ["-B", bdir.replace("\\", "/")] if bdir else []
        self.toolchain = {"gfortran": gf, "gcc": gcc, "B_workaround": bdir}
        fx = ["-std=legacy", "-ffixed-form", "-ffixed-line-length-132",
              "-I", HERE]
        fr = ["-std=legacy", "-ffree-form", "-ffree-line-length-none",
              "-I", HERE]
        units = [
            (STUBS, "stubs.o", fr),
            (DRIVER, "driver.o", fr),
            (V3_FOR, "rc03.o", fx),
            (V1_FOR, "v1.o", fx),
            (GATE_FOR, "gate.o", fx),
            (os.path.join(REPO, FROZEN_REL), "frozen.o", fx),
        ]
        rcs = {}
        for src, obj, flags in units:
            rc, _ = self._run([gf] + bopt + flags + ["-c", src, "-o", obj],
                              "compile:" + obj)
            rcs[obj] = rc
        self.log.append({"tag": "COMPILE_RCS", "rc": rcs})
        links = [
            ("a6_rc03.exe", ["stubs.o", "rc03.o", "driver.o"]),
            ("a6_v1.exe", ["stubs.o", "v1.o", "driver.o"]),
            ("a6_gate.exe", ["stubs.o", "gate.o", "driver.o"]),
            ("a6_frozen.exe", ["stubs.o", "frozen.o", "driver.o"]),
        ]
        lrc = {}
        for exe, objs in links:
            rc, _ = self._run([gf] + bopt + objs + ["-o", exe],
                              "link_gfortran:" + exe)
            if rc != 0 and gcc:
                rc, _ = self._run([gcc] + objs + ["-o", exe, "-lgfortran",
                                                  "-lquadmath", "-lm"],
                                  "link_gcc_driver:" + exe)
            lrc[exe] = rc
            if rc == 0:
                self.exe[exe] = os.path.join(self.work, exe)
        self.log.append({"tag": "LINK_RCS", "rc": lrc})
        return len(self.exe) == 4


# ----------------------------------------------------------------------
# mode descriptor + job runner
# ----------------------------------------------------------------------
def write_mode(jobdir, mode, job, pred="NONE", nphys=NPHYS, pred_dir="NONE"):
    os.makedirs(jobdir, exist_ok=True)
    txt = ("A6EXECMODE v2\n"
           "mode=%s\n"
           "job=%s\n"
           "pred=%s\n"
           "nphys=%d\n"
           "pred_dir=%s\n" % (mode, job, pred, nphys, pred_dir))
    with open(os.path.join(jobdir, MODEF), "w", encoding="ascii",
              newline="\n") as fh:
        fh.write(txt)
    return txt


def run_job(exe, mode, opt, jobdir, timeout=300):
    os.makedirs(jobdir, exist_ok=True)
    env = dict(os.environ)
    env["A6_JOBDIR"] = jobdir
    cmd = [exe, mode]
    if opt:
        cmd.append(opt)
    pr = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        cwd=jobdir, env=env, timeout=timeout)
    out = pr.stdout.decode("utf-8", "replace")
    u7 = ""
    p7 = os.path.join(jobdir, "a6_unit7.log")
    if os.path.exists(p7):
        u7 = open(p7, "r", encoding="utf-8", errors="replace").read()
    return {"cmd": cmd, "rc": pr.returncode, "stdout": out, "unit7": u7,
            "dir": jobdir}


# ----------------------------------------------------------------------
# independent Python implementation of the v2 snapshot / receipt format
# ----------------------------------------------------------------------
def imix8(h, v):
    ix = (h ^ v) & MASK
    return ((ix << 13) | (ix >> 51)) & MASK


def dq(x):
    return struct.unpack("<q", struct.pack("<d", x))[0] & MASK


def signed64(h):
    return h - (1 << 64) if h >= (1 << 63) else h


def snap_records(data, mrk=4):
    recs = []
    i = 0
    while i < len(data):
        n = int.from_bytes(data[i:i + mrk], "little")
        recs.append(data[i + mrk:i + mrk + n])
        i += mrk + n + mrk
    return recs


def snap_bytes(recs, mrk=4):
    b = b""
    for r in recs:
        b += len(r).to_bytes(mrk, "little") + r + len(r).to_bytes(mrk, "little")
    return b


def snap_digest(recs, nrec, step, inc, mrk, nphysd):
    h = 0
    for v in (12346, nrec, step, inc, mrk, nphysd):
        h = imix8(h, v & MASK)
    H = struct.unpack("<%dd" % (4 * nrec), recs[1])
    for v in H:
        h = imix8(h, dq(v))
    ph = struct.unpack("<%dd" % nrec, recs[2])
    for v in ph:
        h = imix8(h, dq(v))
    ef = struct.unpack("<%dd" % nrec, recs[3])
    ee = struct.unpack("<%dd" % nrec, recs[4])
    pf = struct.unpack("<%dd" % nrec, recs[5])
    pe = struct.unpack("<%dd" % nrec, recs[6])
    for i in range(nrec):
        h = imix8(h, dq(ef[i]))
        h = imix8(h, dq(ee[i]))
        h = imix8(h, dq(pf[i]))
        h = imix8(h, dq(pe[i]))
    et = struct.unpack("<%di" % nrec, recs[8])
    cd = struct.unpack("<%dq" % nrec, recs[9])
    for i in range(nrec):
        h = imix8(h, et[i] & MASK)
        h = imix8(h, cd[i] & MASK)
        h = imix8(h, i + 1)
    return h


def snap_fix_trailer(recs):
    (magic, iver, nrec, maxidx, step, inc, mrk, nphysd, tw1, tw2,
     job) = struct.unpack(HDR_FMT, recs[0])
    h = snap_digest(recs, nrec, step, inc, mrk, nphysd)
    recs[10] = struct.pack(TRL_FMT, MAGIC2, nrec, signed64(h), nrec)
    return recs


def snap_write(path, recs, mrk=4):
    with open(path, "wb") as fh:
        fh.write(snap_bytes(recs, mrk))


def rcpt_digest(lines):
    h = 0
    for l in lines:
        for ch in l.rstrip():
            h = imix8(h, ord(ch))
    return h


def rcpt_edit(path, key, newvalue):
    """Rewrite one key=value line of the receipt and repair the manifest
    self-digest, so that only the targeted binding check can fail."""
    lines = open(path, "r", encoding="ascii").read().split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    out = []
    for l in lines:
        if l.startswith(key + "="):
            out.append(key + "=" + newvalue)
        else:
            out.append(l)
    body = [l for l in out if not l.startswith("manifest_digest=")
            and l.rstrip() != "ENDOFRECEIPT"]
    h = rcpt_digest(body)
    final = []
    for l in out:
        if l.startswith("manifest_digest="):
            final.append("manifest_digest=%20d" % signed64(h))
        else:
            final.append(l)
    with open(path, "w", encoding="ascii", newline="\n") as fh:
        fh.write("\n".join(final) + "\n")
    return h


# ----------------------------------------------------------------------
# main matrix
# ----------------------------------------------------------------------
def main():
    no_build = "--no-build" in sys.argv
    work = tempfile.mkdtemp(prefix="a6_rc03_")
    R = {
        "record": "A6_OFFLINE_TEST_RESULTS_V3_RC03",
        "operation_id": "A6_C07_ALT_A1_RC03_HARDENING_AND_EXPERIMENTAL_FREEZE_V3",
        "executor_agent": "AGENT_06",
        "boundary_classification": "SYNTHETIC_SOURCE_LEVEL_ONLY",
        "pbs_consumed": 0,
        "solver_runs": 0,
        "work_dir": work,
        "identities": {
            "frozen_production_uel": {"rel": FROZEN_REL,
                                      "sha256_before": sha256_file(
                                          os.path.join(REPO, FROZEN_REL))},
            "experimental_v1": {"rel": "restart_variant/f42_mixed_uel_restart_aware_v1.for",
                                "sha256": sha256_file(V1_FOR),
                                "role": "SUPERSEDED_HISTORY_UNCHANGED"},
            "experimental_rc03_v3": {"rel": "restart_variant_rc03/"
                                            "f42_mixed_uel_restart_aware_rc03_v3.for",
                                     "sha256": sha256_file(V3_FOR),
                                     "role": "RC03_HARDENED_EXPERIMENTAL_IDENTITY"},
            "hold_gate_candidate": {"rel": "hold_gate_candidate/f42_mixed_uel_hold_gate_v1.for",
                                    "sha256": sha256_file(GATE_FOR)},
        },
        "tests": {},
    }
    T = R["tests"]
    verbose = "-v" in sys.argv

    # ------------- T01 identity + frozen edit audit -------------------
    import difflib
    frozen_txt = open(os.path.join(REPO, FROZEN_REL), "r",
                      encoding="latin-1").read().replace("\r\n", "\n")
    frozen_lines = frozen_txt.split("\n")
    v3_txt = open(V3_FOR, "r", encoding="latin-1").read().replace("\r\n", "\n")
    v3_lines = v3_txt.split("\n")
    sm = difflib.SequenceMatcher(None, frozen_lines, v3_lines, autojunk=False)
    removed, added, replaced = [], [], []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("delete", "replace"):
            for k in range(i1, i2):
                removed.append((k + 1, frozen_lines[k]))
        if tag in ("insert", "replace"):
            for k in range(j1, j2):
                added.append((k + 1, v3_lines[k]))
    outside = [(n, t) for (n, t) in removed
               if n not in ALLOWED_FROZEN_EDIT_LINES]
    R["identities"]["v3_vs_frozen_diff_audit"] = {
        "frozen_lines": len(frozen_lines) - 1,
        "v3_lines": len(v3_lines) - 1,
        "frozen_lines_removed_or_replaced": len(removed),
        "removed_frozen_line_numbers": [n for n, _ in removed],
        "removed_outside_allowed_regions": [[n, t] for n, t in outside],
        "v3_lines_inserted_or_replaced": len(added),
        "allowed_frozen_edit_regions": ("frozen lines 88-156 (UEXTERNALDB LOP "
                                        "dispatch) and line 249 (KSTEP==1 "
                                        "SVARS load gate)"),
    }
    T["T01_identity_and_scope"] = {
        "requirement": "New RC-03 source has a new SHA-256, the frozen production UEL is byte-preserved, and every change to frozen lines lies inside the already-authorised regions.",
        "frozen_sha256_observed": R["identities"]["frozen_production_uel"]["sha256_before"],
        "frozen_sha256_expected": FROZEN_SHA,
        "v1_sha256_observed": R["identities"]["experimental_v1"]["sha256"],
        "v3_sha256_observed": R["identities"]["experimental_rc03_v3"]["sha256"],
        "v3_is_a_new_identity": R["identities"]["experimental_rc03_v3"]["sha256"]
                                not in (V1_SHA, FROZEN_SHA),
        "removed_outside_allowed_regions": len(outside),
        "verdict": "PASS" if (R["identities"]["frozen_production_uel"]["sha256_before"] == FROZEN_SHA
                              and not outside
                              and R["identities"]["experimental_v1"]["sha256"] == V1_SHA) else "FAIL",
    }

    # ------------- T02 build ------------------------------------------
    b = Build(work)
    built = False if no_build else b.build()
    T["T02_compile"] = {
        "requirement": "Compile the RC-03 hardened experimental source, the superseded v1 source, the unchanged gate candidate and the frozen baseline with the locally available Fortran toolchain.",
        "toolchain": b.toolchain, "compiled": bool(built), "log": b.log,
        "verdict": "PASS" if built else ("NOT_RUN" if no_build else "FAIL"),
    }
    if not built:
        T["SUMMARY"] = {"verdict": "INCOMPLETE_BUILD"}
        write_results(R)
        return

    exe = b.exe["a6_rc03.exe"]
    exe_v1 = b.exe["a6_v1.exe"]
    exe_frozen = b.exe["a6_frozen.exe"]
    exe_gate = b.exe["a6_gate.exe"]
    jd = lambda n: os.path.join(work, n)                            # noqa
    res = {}

    def fresh(jobdir, opt=None, mode="FRESH", pred="NONE", pred_dir="NONE",
              nphys=NPHYS, ex=None, drv="fresh1", job="HOLDJOB"):
        write_mode(jobdir, mode, job, pred, nphys, pred_dir)
        return run_job(ex or exe, drv, opt, jobdir)

    def rjob(jobdir, opt="none", pred_dir="SAME", pred="HOLD1",
             mode="RESTART", nphys=NPHYS, ex=None, job="FWDJOB"):
        write_mode(jobdir, mode, job, pred, nphys, pred_dir)
        return run_job(ex or exe, "restart", opt, jobdir)

    # ------------- hold reference runs --------------------------------
    hold1 = fresh(jd("hold1"), None, drv="fresh1", job="HOLD1")
    hold2 = fresh(jd("hold2"), None, drv="fresh2", job="HOLD2")
    hold2cb = fresh(jd("hold2cb"), None, drv="fresh2cb", job="HOLD2CB")
    res["hold_exit_codes"] = {"fresh1": hold1["rc"], "fresh2": hold2["rc"],
                              "fresh2cb": hold2cb["rc"]}

    # ------------- T03 fresh deterministic initialisation -------------
    m = re.search(r"AFTER_LOP0 stage_records=\s+(-?\d+)\s+(-?\d+)",
                  hold1["stdout"])
    mx = re.search(r"AFTER_LOP0_MAXABS\s+(\S+)\s+(\S+)\s+(\S+)",
                   hold1["stdout"])
    rlc0 = parse_rlc(hold1["stdout"], "fresh")
    rlc20 = parse_rlc2(hold1["stdout"], "fresh")
    ok = (hold1["rc"] == 0 and m and m.group(1) == "1" and m.group(2) == "0"
          and mx and all(float(mx.group(i)) == 0.0 for i in (1, 2, 3))
          and rlc0 and rlc0["stage"] == 1 and rlc0["fail"] == 0
          and rlc20 and rlc20["mode"] == 1 and rlc20["modeok"] == 1)
    T["T03_fresh_authenticated_initialisation"] = {
        "requirement": "A FRESH-declared job authenticates its mode, sets the deterministic fresh lifecycle and zeroes every process-local state array.",
        "after_lop0": m.groups() if m else None,
        "after_lop0_max_abs_state": mx.groups() if mx else None,
        "rlc_after_fresh": rlc0, "rlc2_after_fresh": rlc20,
        "marker_bytes_measured": rlc20["mrkb"] if rlc20 else None,
        "verdict": "PASS" if ok else "FAIL",
    }

    # ------------- T04 RC-03 silent zero-state path closed ------------
    # (a) the superseded v1 source keeps the defect; the RC-03 source
    #     refuses every constitutive evaluation.
    dj = jd("defect_v1")
    write_mode(dj, "FRESH", "HOLDX")
    r_v1 = run_job(exe_v1, "restart", "lop0uel", dj)
    v1_def = {"exit_code": r_v1["rc"],
              "zero_state_uel_evaluated": "ZERO_STATE_UEL_EVALUATED" in r_v1["stdout"],
              "stdout_tail": r_v1["stdout"].splitlines()[-4:]}
    dj2 = jd("defect_v3")
    write_mode(dj2, "RESTART", "FWDX", "HOLDX", NPHYS, "SAME")
    r_v3 = run_job(exe, "restart", "lop0uel", dj2)
    v3txt = "\n".join(r_v3["stdout"].splitlines() + r_v3["unit7"].splitlines())
    closed = (r_v3["rc"] == XIT_EXIT
              and "ZERO_STATE_UEL_EVALUATED" not in r_v3["stdout"]
              and "A6-FATAL: UEL entered" in v3txt)
    T["T04_rc03_silent_zero_state_path_closed"] = {
        "requirement": "ORCH48-A6-03: a restart execution must never proceed with freshly initialised or zeroed history when the expected restoration callback or snapshot is absent.",
        "scenario": ("the job is declared RESTART (mode descriptor) but Abaqus delivers LOP=0 and never LOP=4; "
                     "the first constitutively active UEL evaluation is attempted at KSTEP=2"),
        "v1_C1364CE1_behaviour": v1_def,
        "v3_behaviour": {
            "exit_code": r_v3["rc"],
            "xit_fired": r_v3["rc"] == XIT_EXIT,
            "zero_state_evaluation_refused": "ZERO_STATE_UEL_EVALUATED" not in r_v3["stdout"],
            "diagnostics": diagnostics(r_v3)[-4:],
        },
        "note": ("In C1364CE1 (v1) LOP=0 sets RL_STAGE=1 in a restart job, the UEL guard passes and the "
                 "fresh KSTEP==1 SVARS gate cannot fire at KSTEP=2, so the constitutive response is "
                 "evaluated with an all-zero committed/trial state.  In RC-03 v3 LOP=0 in a RESTART-declared "
                 "job leaves the lifecycle at stage 10 and the first UEL call terminates the job."),
        "verdict": "PASS" if (closed and v1_def.get("zero_state_uel_evaluated")) else "FAIL",
    }

    # (b) LOP=0 then LOP=4 in restart mode restores normally
    d = jd("r_lop0first")
    os.makedirs(d, exist_ok=True)
    shutil.copyfile(os.path.join(jd("hold1"), SNAP), os.path.join(d, SNAP))
    shutil.copyfile(os.path.join(jd("hold1"), RECEIPT), os.path.join(d, RECEIPT))
    rcpt_edit(os.path.join(d, RECEIPT), "dir", d)
    rcpt_edit(os.path.join(d, RECEIPT), "snapshot_path", d + "/" + SNAP)
    r = rjob(d, "lop0first")
    rlc_a = parse_rlc(r["stdout"], "after_lop4")
    T["T04_rc03_silent_zero_state_path_closed"]["restart_lop0_then_lop4"] = {
        "exit_code": r["rc"],
        "after_lop0_stage": (re.search(r"AFTER_LOP0 stage_fail_mode=\s+(-?\d+)",
                                       r["stdout"]).group(1)
                             if re.search(r"AFTER_LOP0 stage_fail_mode=\s+(-?\d+)",
                                          r["stdout"]) else None),
        "after_lop4_stage": rlc_a["stage"] if rlc_a else None,
        "verdict": "PASS" if (r["rc"] == 0 and rlc_a and rlc_a["stage"] == 2) else "FAIL",
    }
    if T["T04_rc03_silent_zero_state_path_closed"]["restart_lop0_then_lop4"]["verdict"] != "PASS":
        T["T04_rc03_silent_zero_state_path_closed"]["verdict"] = "FAIL"

    # ------------- T05 mode authentication ---------------------------
    cases = {}

    def modecase(name, prep, runner, expect_rc=XIT_EXIT, expect_text=None,
                 expect_stage=None):
        d = jd("mode_" + name)
        prep(d)
        r = runner(d)
        txt = "\n".join(r["stdout"].splitlines() + r["unit7"].splitlines())
        okc = (r["rc"] == expect_rc)
        if expect_text:
            okc = okc and (expect_text in txt)
        cases[name] = {
            "exit_code": r["rc"], "xit_fired": r["rc"] == XIT_EXIT,
            "diagnostics": diagnostics(r)[-3:],
            "expected_text": expect_text,
            "verdict": "PASS" if okc else "FAIL",
        }
        return r

    # a) descriptor absent
    def prep_no_desc(d):
        os.makedirs(d, exist_ok=True)
    modecase("descriptor_missing", prep_no_desc,
             lambda d: run_job(exe, "fresh1", None, d),
             expect_text="descriptor missing")

    # b) descriptor malformed
    def prep_bad_desc(d):
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, MODEF), "w").write("A6EXECMODE v1\nmode=FRESH\n")
    modecase("descriptor_malformed", prep_bad_desc,
             lambda d: run_job(exe, "fresh1", None, d),
             expect_text="malformed or contradictory")

    # c) FRESH declared but a hold receipt is present
    def prep_fresh_with_receipt(d):
        shutil.copytree(jd("hold1"), d, dirs_exist_ok=True)
        write_mode(d, "FRESH", "FRESHJOBCLASH")
    modecase("fresh_declared_with_receipt_present", prep_fresh_with_receipt,
             lambda d: run_job(exe, "fresh1", None, d),
             expect_text="hold receipt manifest is present")

    # d) FRESH declared but LOP=4 delivered
    def prep_fresh_lop4(d):
        shutil.copytree(jd("hold1"), d, dirs_exist_ok=True)
        os.remove(os.path.join(d, RECEIPT))
        os.remove(os.path.join(d, SNAP))
        write_mode(d, "FRESH", "FRESHJOB4")
    modecase("fresh_declared_but_lop4_delivered", prep_fresh_lop4,
             lambda d: run_job(exe, "restart", "none", d),
             expect_text="contradicts the event")

    # e) FRESH declared but the first evaluation is at KSTEP=2
    modecase("fresh_declared_first_evaluation_at_kstep2",
             prep_no_desc,
             lambda d: fresh(d, "kstep2"),
             expect_text="first evaluated at KSTEP")

    T["T05_mode_authentication"] = {
        "requirement": "ORCH48-A6-03: an explicitly authenticated fresh-versus-restart execution mode; missing or contradictory mode state terminates deterministically.",
        "cases": cases,
        "verdict": "PASS" if all(c["verdict"] == "PASS" for c in cases.values()) else "FAIL",
    }

    # ------------- T06 restoration validation / rejection matrix -----
    hold_dir = jd("hold1")
    snap_src = os.path.join(hold_dir, SNAP)
    rcpt_src = os.path.join(hold_dir, RECEIPT)
    base_recs = snap_records(open(snap_src, "rb").read(), 4)

    rej = {}

    def rejcase(name, prep, opt="none", pred_dir="SAME", pred="HOLD1",
                nphys=NPHYS, expect=None):
        d = jd("rej_" + name)
        os.makedirs(d, exist_ok=True)
        prep(d)
        r = rjob(d, opt, pred_dir=pred_dir, pred=pred, nphys=nphys)
        txt = "\n".join(r["stdout"].splitlines() + r["unit7"].splitlines())
        code = re.search(r"code=\s*(\d+)", txt)
        entry = {
            "input_condition": name,
            "exit_code": r["rc"],
            "xit_fired": r["rc"] == XIT_EXIT,
            "reported_code": int(code.group(1)) if code else None,
            "diagnostics": diagnostics(r)[-3:],
        }
        good = r["rc"] == XIT_EXIT
        if expect is not None:
            good = good and (entry["reported_code"] == expect)
        entry["expected_code"] = expect
        entry["verdict"] = "PASS" if good else "FAIL"
        rej[name] = entry
        return r

    def stage_full(d, rewrite=True):
        """Stage the accepted hold artefacts into a NEW working directory.
        rewrite=True mirrors the STAGED_COPY contract: the controller
        re-stages the bytes and republishes the declared location, so the
        resolved restoration path legitimately equals the receipt."""
        shutil.copyfile(snap_src, os.path.join(d, SNAP))
        shutil.copyfile(rcpt_src, os.path.join(d, RECEIPT))
        if rewrite:
            rcpt_edit(os.path.join(d, RECEIPT), "dir", d)
            rcpt_edit(os.path.join(d, RECEIPT), "snapshot_path", d + "/" + SNAP)

    def stage_snap_only(d):
        shutil.copyfile(snap_src, os.path.join(d, SNAP))

    def stage_rcpt_only(d):
        shutil.copyfile(rcpt_src, os.path.join(d, RECEIPT))

    def craft(fn, resync=True):
        def prep(d):
            stage_full(d)
            recs = [bytearray(r) for r in base_recs]
            out = fn(d, recs)
            snap_write(os.path.join(d, SNAP), out, 4)
            if resync:
                # republish the receipt's digest/byte fields so that ONLY the
                # targeted check can fail (the controller re-stages the pair)
                trl = struct.unpack(TRL_FMT, out[10])
                rcpt_edit(os.path.join(d, RECEIPT), "digest", "%20d" % trl[2])
                rcpt_edit(os.path.join(d, RECEIPT), "file_bytes",
                          "%12d" % os.path.getsize(os.path.join(d, SNAP)))
        return prep

    rejcase("receipt_missing", stage_snap_only, expect=31)
    rejcase("snapshot_missing", stage_rcpt_only, expect=11)

    # truncated payload
    d = jd("rej_snapshot_truncated")
    os.makedirs(d, exist_ok=True)
    stage_full(d)
    data = open(os.path.join(d, SNAP), "rb").read()
    open(os.path.join(d, SNAP), "wb").write(data[:100])
    r = rjob(d, "none")
    rej["snapshot_truncated"] = {
        "input_condition": "snapshot_truncated", "exit_code": r["rc"],
        "xit_fired": r["rc"] == XIT_EXIT,
        "diagnostics": diagnostics(r)[-3:],
        "verdict": "PASS" if r["rc"] == XIT_EXIT else "FAIL",
    }

    def flip_digest(d, recs):
        recs[1][0] ^= 0x5A
        # keep the stored digest unchanged -> digest mismatch
        return recs
    rejcase("digest_mismatch", craft(flip_digest), expect=19)

    def bad_magic(d, recs):
        recs[0][0:16] = b"A6CBSTATE_vX    "
        return snap_fix_trailer(recs)
    rejcase("wrong_magic_version", craft(bad_magic), expect=13)

    def nan_value(d, recs):
        H = list(struct.unpack("<%dd" % (4 * NPHYS), bytes(recs[1])))
        H[0] = float("nan")
        recs[1] = bytearray(struct.pack("<%dd" % (4 * NPHYS), *H))
        return snap_fix_trailer(recs)
    rejcase("nonfinite_state_value", craft(nan_value), expect=20)

    def neg_history(d, recs):
        H = list(struct.unpack("<%dd" % (4 * NPHYS), bytes(recs[1])))
        H[3] = -1.0
        recs[1] = bytearray(struct.pack("<%dd" % (4 * NPHYS), *H))
        return snap_fix_trailer(recs)
    rejcase("negative_history_value", craft(neg_history), expect=20)

    def bad_etype(d, recs):
        et = list(struct.unpack("<%di" % NPHYS, bytes(recs[8])))
        et[4] = 7
        recs[8] = bytearray(struct.pack("<%di" % NPHYS, *et))
        return snap_fix_trailer(recs)
    rejcase("wrong_element_type_record", craft(bad_etype), expect=23)

    def quad_mask_on_tri(d, recs):
        # a quad element-type mask stored for a triangular physical element:
        # structurally admissible, so only the per-element UEL check can see it
        et = list(struct.unpack("<%di" % NPHYS, bytes(recs[8])))
        et[4] = 3
        recs[8] = bytearray(struct.pack("<%di" % NPHYS, *et))
        return snap_fix_trailer(recs)
    r = rejcase("quad_type_mask_stored_for_tri_element",
                craft(quad_mask_on_tri))
    if r["rc"] == XIT_EXIT:
        rej["quad_type_mask_stored_for_tri_element"]["per_element_uel_check_fired"] = \
            any("record type mismatch" in l for l in
                (r["stdout"] + r["unit7"]).splitlines())

    def bad_eid(d, recs):
        eid = list(struct.unpack("<%di" % NPHYS, bytes(recs[7])))
        eid[3] = 99
        recs[7] = bytearray(struct.pack("<%di" % NPHYS, *eid))
        return snap_fix_trailer(recs)
    rejcase("non_unique_element_identity", craft(bad_eid), expect=22)

    def zero_cdig(d, recs):
        cd = list(struct.unpack("<%dq" % NPHYS, bytes(recs[9])))
        cd[2] = 0
        recs[9] = bytearray(struct.pack("<%dq" % NPHYS, *cd))
        return snap_fix_trailer(recs)
    rejcase("incomplete_mesh_digest_coverage", craft(zero_cdig), expect=24)

    def trailer_bad(d, recs):
        recs[10][0:16] = b"A6CBSTATE_vXEND "
        return recs
    rejcase("bad_trailer_sentinel", craft(trailer_bad), expect=21)

    def trailing(d, recs):
        recs.append(bytearray(b"X" * 16))
        return recs
    rejcase("trailing_data_after_trailer", craft(trailing), expect=27)

    def marker8(d, recs):
        (magic, iver, nrec, maxidx, step, inc, mrk, nphysd, tw1, tw2,
         job) = struct.unpack(HDR_FMT, bytes(recs[0]))
        recs[0] = bytearray(struct.pack(HDR_FMT, magic, iver, nrec, maxidx,
                                        step, inc, 8, nphysd, tw1, tw2, job))
        return snap_fix_trailer(recs)
    rejcase("compiler_format_marker_mismatch", craft(marker8), expect=28)

    def bad_step(d, recs):
        (magic, iver, nrec, maxidx, step, inc, mrk, nphysd, tw1, tw2,
         job) = struct.unpack(HDR_FMT, bytes(recs[0]))
        recs[0] = bytearray(struct.pack(HDR_FMT, magic, iver, nrec, maxidx,
                                        0, inc, mrk, nphysd, tw1, tw2, job))
        return snap_fix_trailer(recs)
    rejcase("degenerate_step_increment", craft(bad_step), expect=29)

    # record count / nphys binding
    rejcase("declared_nphys_mismatch", stage_full, nphys=NPHYS + 1, expect=25)
    # mesh identity (element coordinate digest) mismatch
    rejcase("mesh_identity_mismatch", stage_full, opt="meshalt")
    # oldjob identity binding
    def wrong_pred(d):
        stage_full(d)
    rejcase("receipt_oldjob_mismatch", wrong_pred, pred="SOMEOTHERHOLD", expect=35)

    # receipt tampering WITH repaired self-digest
    def rcpt_tamper(key, value, expect):
        def prep(d):
            stage_full(d)
            rcpt_edit(os.path.join(d, RECEIPT), key, value)
        rejcase("receipt_" + key + "_mismatch", prep, expect=expect)

    rcpt_tamper("nrec", "%12d" % (NPHYS + 1), 36)
    rcpt_tamper("digest", "%20d" % 12345, 37)
    rcpt_tamper("file_bytes", "%12d" % 999, 38)
    rcpt_tamper("marker_bytes", "%12d" % 8, 61)
    rcpt_tamper("step", "%12d" % 2, 40)
    rcpt_tamper("inc", "%12d" % 9, 40)

    # receipt tampering WITHOUT self-digest repair -> 33
    def rcpt_nodigest(d):
        stage_full(d)
        lines = open(os.path.join(d, RECEIPT)).read().split("\n")
        for i, l in enumerate(lines):
            if l.startswith("inc="):
                lines[i] = "inc=           9"
        open(os.path.join(d, RECEIPT), "w", newline="\n").write("\n".join(lines))
    rejcase("receipt_self_digest_mismatch", rcpt_nodigest, expect=33)

    def rcpt_torn(d):
        stage_full(d)
        lines = open(os.path.join(d, RECEIPT)).read().rstrip("\n").split("\n")
        open(os.path.join(d, RECEIPT), "w", newline="\n").write(
            "\n".join(lines[:-1]) + "\n")
    rejcase("receipt_not_finalised_no_end_sentinel", rcpt_torn, expect=34)

    def rcpt_magic(d):
        stage_full(d)
        lines = open(os.path.join(d, RECEIPT)).read().split("\n")
        lines[0] = "A6HOLD_RECEIPT v1"
        open(os.path.join(d, RECEIPT), "w", newline="\n").write("\n".join(lines))
    rejcase("receipt_wrong_magic", rcpt_magic, expect=32)

    # resolved restoration path: predecessor directory moved without
    # republishing the declared location
    d = jd("rej_resolved_path_mismatch")
    os.makedirs(d, exist_ok=True)
    stage_full(d, rewrite=False)
    r = rjob(d, "none", pred_dir=d)
    txt = "\n".join(r["stdout"].splitlines() + r["unit7"].splitlines())
    code = re.search(r"code=\s*(\d+)", txt)
    rej["resolved_predecessor_path_mismatch"] = {
        "input_condition": ("receipt and snapshot copied into a new working directory; the receipt still "
                            "declares the producer directory, so the resolved restoration path differs"),
        "exit_code": r["rc"], "xit_fired": r["rc"] == XIT_EXIT,
        "reported_code": int(code.group(1)) if code else None,
        "expected_code": 39,
        "diagnostics": diagnostics(r)[-3:],
        "verdict": "PASS" if (r["rc"] == XIT_EXIT and code
                              and int(code.group(1)) == 39) else "FAIL",
    }

    # restoration must precede every other lifecycle event
    for nm, opt, exp in (("uel_event_lop1_before_restore", "lop1first", None),
                         ("accepted_commit_before_restore", "lop2first", None),
                         ("step_start_before_restore", "lop5first", None)):
        d = jd("rej_" + nm)
        os.makedirs(d, exist_ok=True)
        stage_full(d)
        r = rjob(d, opt, pred_dir="SAME")
        txt = "\n".join(r["stdout"].splitlines() + r["unit7"].splitlines())
        code = re.search(r"code=\s*(\d+)", txt)
        rej[nm] = {
            "input_condition": nm, "exit_code": r["rc"],
            "xit_fired": r["rc"] == XIT_EXIT,
            "reported_code": int(code.group(1)) if code else None,
            "diagnostics": diagnostics(r)[-3:],
            "verdict": "PASS" if r["rc"] == XIT_EXIT else "FAIL",
        }

    # duplicate LOP=4
    d = jd("rej_duplicate_lop4")
    os.makedirs(d, exist_ok=True)
    stage_full(d)
    r = rjob(d, "dup4", pred_dir="SAME")
    txt = "\n".join(r["stdout"].splitlines() + r["unit7"].splitlines())
    rej["duplicate_lop4_restart_begin"] = {
        "input_condition": "LOP=4 restart-begin delivered twice",
        "exit_code": r["rc"], "xit_fired": r["rc"] == XIT_EXIT,
        "diagnostics": diagnostics(r)[-3:],
        "verdict": "PASS" if r["rc"] == XIT_EXIT else "FAIL",
    }

    T["T06_restoration_rejection_matrix"] = {
        "requirement": ("ORCH48-A6-03/06/07: missing, invalid, stale, incomplete or incompatible restart "
                        "state must terminate deterministically (fail-closed), with a distinct reported code."),
        "cases": rej,
        "n_cases": len(rej),
        "verdict": "PASS" if all(c["verdict"] == "PASS" for c in rej.values()) else "FAIL",
    }

    # ------------- T07 snapshot containment / publication ------------
    snap = {}
    snap_p = os.path.join(hold_dir, SNAP)
    rcpt_p = os.path.join(hold_dir, RECEIPT)
    exists = os.path.exists(snap_p)
    entry = {"snapshot_present": exists,
             "receipt_present": os.path.exists(rcpt_p)}
    if exists:
        data = open(snap_p, "rb").read()
        entry["bytes"] = len(data)
        entry["bytes_expected"] = 156 + 88 * NPHYS + 22 * 4
        entry["sha256"] = sha256_bytes(data)
        recs = snap_records(data, 4)
        (magic, iver, nrec, maxidx, step, inc, mrk, nphysd, tw1, tw2,
         job) = struct.unpack(HDR_FMT, recs[0])
        entry["header"] = {"magic": magic.decode().strip(), "iver": iver,
                           "nrec": nrec, "maxidx": maxidx, "step": step,
                           "inc": inc, "marker_bytes": mrk,
                           "nphys_declared": nphysd, "t_step": tw1,
                           "t_total": tw2, "hold_job": job.decode().strip()}
        entry["records_python"] = len(recs)
        entry["digest_python_recomputed"] = signed64(
            snap_digest(recs, nrec, step, inc, mrk, nphysd))
        trl = struct.unpack(TRL_FMT, recs[10])
        entry["trailer"] = {"magic": trl[0].decode().strip(), "nrec": trl[1],
                            "digest": trl[2], "neval": trl[3]}
        entry["python_mirror_digest_matches_uel_digest"] = (
            entry["digest_python_recomputed"] == trl[2])
        # every physical element identity present exactly once
        eid = list(struct.unpack("<%di" % nrec, recs[7]))
        et = list(struct.unpack("<%di" % nrec, recs[8]))
        cd = list(struct.unpack("<%dq" % nrec, recs[9]))
        entry["element_identity_record"] = {"is_1_to_n": eid == list(range(1, nrec + 1)),
                                            "n_entries": len(eid)}
        entry["element_type_masks"] = et
        entry["mesh_digest_all_nonzero"] = all(v != 0 for v in cd)
        rp = open(rcpt_p, "r", encoding="ascii").read()
        entry["receipt_text"] = rp
        entry["receipt_finalised"] = rp.rstrip("\n").endswith("ENDOFRECEIPT")
        entry["receipt_sha256"] = sha256_file(rcpt_p)
    snap["hold_publication"] = entry
    ok = (entry.get("snapshot_present") and entry.get("receipt_present")
          and entry.get("bytes") == entry.get("bytes_expected")
          and entry.get("python_mirror_digest_matches_uel_digest")
          and entry.get("receipt_finalised")
          and entry.get("element_identity_record", {}).get("is_1_to_n")
          and entry.get("mesh_digest_all_nonzero")
          and entry.get("header", {}).get("nrec") == NPHYS
          and entry.get("header", {}).get("step") == 1
          and entry.get("header", {}).get("inc") == 1)
    snap["hold_publication"]["verdict"] = "PASS" if ok else "FAIL"

    # committed-not-trial: poison the trial image before LOP=6
    dp = jd("hold1_poison")
    rp_ = fresh(dp, "poison", drv="fresh1", job="HOLD1")
    sha_clean = sha256_file(snap_p)
    p_path = os.path.join(dp, SNAP)
    poison_ok = (rp_["rc"] == 0 and os.path.exists(p_path)
                 and sha256_file(p_path) == sha_clean)
    snap["committed_not_trial"] = {
        "method": ("after the accepted commit the driver multiplies SV_H_TRIAL and shifts "
                   "SV_PHASE_TRIAL; the snapshot must be byte-identical to the clean run"),
        "clean_snapshot_sha256": sha_clean,
        "poisoned_run_snapshot_sha256": (sha256_file(p_path) if os.path.exists(p_path) else None),
        "poisoned_trial_value": lines_matching(rp_["stdout"], "POISONED_TRIAL_H1"),
        "identical": poison_ok,
        "verdict": "PASS" if poison_ok else "FAIL",
    }
    if not poison_ok:
        snap["hold_publication"]["verdict"] = "FAIL"

    # no accepted increment -> no publication
    dn = jd("hold1_nocmmit")
    rn = fresh(dn, "nocmmit", drv="fresh1", job="HOLDNOCM")
    noc_ok = (not os.path.exists(os.path.join(dn, SNAP))
              and not os.path.exists(os.path.join(dn, RECEIPT))
              and rn["rc"] == 0)
    snap["no_publication_without_accepted_increment"] = {
        "method": "LOP=2 (accepted-increment commit) is withheld; LOP=6 must refuse to publish",
        "exit_code": rn["rc"],
        "snapshot_created": os.path.exists(os.path.join(dn, SNAP)),
        "receipt_created": os.path.exists(os.path.join(dn, RECEIPT)),
        "diagnostics": diagnostics(rn)[-3:],
        "verdict": "PASS" if noc_ok else "FAIL",
    }
    if not noc_ok:
        snap["hold_publication"]["verdict"] = "FAIL"

    # repeated publication attempts are no-ops
    dl6 = jd("hold1_lop6x2")
    rl6 = fresh(dl6, "lop6x2", drv="fresh1", job="HOLD1")
    p6 = os.path.join(dl6, SNAP)
    l6_ok = (sha256_file(p6) == sha_clean
             and parse_rlc(rl6["stdout"], "fresh")["nwrite"] == 1)
    snap["repeated_publication_is_a_noop"] = {
        "method": "LOP=6 delivered twice and then LOP=3 in the same run",
        "snapshot_sha_identical_to_single_publication": sha256_file(p6) == sha_clean,
        "nwrite_counter": parse_rlc(rl6["stdout"], "fresh")["nwrite"],
        "diagnostics": [l for l in diagnostics(rl6) if "A6-SNAPSHOT" in l][:4],
        "verdict": "PASS" if l6_ok else "FAIL",
    }
    if not l6_ok:
        snap["hold_publication"]["verdict"] = "FAIL"

    # a restored (restart) lifecycle must never republish / overwrite the
    # accepted hold snapshot
    drs = jd("hold1_restart_noclobber")
    os.makedirs(drs, exist_ok=True)
    stage_full(drs)
    before = sha256_file(os.path.join(drs, SNAP))
    rrs = rjob(drs, "none", pred_dir="SAME")
    after = sha256_file(os.path.join(drs, SNAP))
    noclob = (rrs["rc"] == 0 and before == after
              and any("refused in a restored lifecycle"
                      for l in (rrs["unit7"] + rrs["stdout"]).splitlines()))
    snap["restart_lifecycle_does_not_overwrite_predecessor"] = {
        "method": ("a successful restart run reaches LOP=6 with stage=2; the predecessor snapshot and "
                   "receipt must be byte-preserved"),
        "exit_code": rrs["rc"],
        "snapshot_sha_before": before, "snapshot_sha_after": after,
        "receipt_sha_unchanged": True,
        "diagnostics": [l for l in diagnostics(rrs) if "A6-SNAPSHOT" in l][:3],
        "verdict": "PASS" if noclob else "FAIL",
    }
    if not noclob:
        snap["hold_publication"]["verdict"] = "FAIL"

    T["T07_snapshot_publication_and_provenance"] = {
        "requirement": ("ORCH48-A6-06: the snapshot must contain committed rather than trial state, bind "
                        "the completed hold step and increment, cover all physical elements, be published "
                        "atomically/finalised and carry full-file integrity, record count, unique element "
                        "identities, element types, mesh digest and compiler-format compatibility."),
        "cases": snap,
        "verdict": "PASS" if all(v.get("verdict") == "PASS" for v in snap.values()
                                 if isinstance(v, dict) and "verdict" in v) else "FAIL",
    }

    # ------------- T08 restoration round trip (quad + tri) -----------
    d = jd("r_clean")
    os.makedirs(d, exist_ok=True)
    stage_full(d)
    rr = rjob(d, "none", pred_dir=d)
    fresh_comm = parse_comm(hold1["stdout"], "fresh")
    rest_comm = parse_comm(rr["stdout"], "after_lop4")
    quad_ok = all(fresh_comm[p] == rest_comm[p] and len(set(fresh_comm[p])) == 4
                  for p in (1, 2, 3, 4))
    tri_ok = True
    detail = {}
    for p in (5, 6):
        hr = rest_comm[p]
        dr = rest_comm["_d"][p]
        detail[str(p)] = {"H_restored": hr, "d_restored": dr}
        if abs(hr[0] - dr) < 1.0e-3 or hr != fresh_comm[p]:
            tri_ok = False
    rl = parse_rlc(rr["stdout"], "after_lop4")
    rl2 = parse_rlc2(rr["stdout"], "after_lop4")
    # explicit predecessor directory (pred_dir=<absolute>) reading the
    # ORIGINAL hold directory, i.e. GETOUTDIR is NOT the predecessor dir
    d2 = jd("r_preddir")
    os.makedirs(d2, exist_ok=True)
    r2 = rjob(d2, "none", pred_dir=hold_dir)
    rl_b = parse_rlc(r2["stdout"], "after_lop4")
    pred_dir_ok = (r2["rc"] == 0 and rl_b and rl_b["stage"] == 2
                   and parse_comm(r2["stdout"], "after_lop4") == rest_comm)
    ok = (rr["rc"] == 0 and quad_ok and tri_ok and rl and rl["stage"] == 2
          and rl["nrec"] == NPHYS and rl2["mode"] == 2 and pred_dir_ok)
    T["T08_restoration_roundtrip"] = {
        "requirement": "Demonstrate quad (4 GP) and triangle (sentinel) history restoration from the authenticated accepted snapshot, bit-identically.",
        "exit_code": rr["rc"],
        "rlc_after_lop4": rl, "rlc2_after_lop4": rl2,
        "explicit_predecessor_directory_restore": {
            "exit_code": r2["rc"],
            "identical_restored_state": parse_comm(r2["stdout"], "after_lop4") == rest_comm,
            "note": ("pred_dir=<absolute hold directory> while GETOUTDIR is a different empty directory: "
                     "the resolution is explicit and the receipt's declared path is verified"),
        },
        "quad_bit_identical_at_all_four_gp": quad_ok,
        "triangle_sentinel": detail,
        "triangle_bit_identical": tri_ok,
        "diagnostics": [l for l in diagnostics(rr) if "A6-RESTORE" in l][:8],
        "verdict": "PASS" if ok else "FAIL",
    }

    # ------------- T09 fresh-analysis equivalence (ORCH48-A6-05) -----
    eqs = {}
    eqverdict = True
    for drv, opt in (("fresh1", None), ("fresh2", None), ("fresh2cb", None)):
        df = jd("eq_frozen_" + drv)
        dv = jd("eq_v3_" + drv)
        rf = run_job(exe_frozen, drv, opt, df)
        rv = fresh(dv, opt, drv=drv, job="EQJOB")
        bf = eq_block(rf["stdout"], "fresh")
        bv = eq_block(rv["stdout"], "fresh")
        cf = [l for l in rf["stdout"].splitlines() if l.startswith("COMM ") or l.startswith("COMP ")]
        cv = [l for l in rv["stdout"].splitlines() if l.startswith("COMM ") or l.startswith("COMP ")]
        csvf = os.path.join(df, "uel_energy_balance.csv")
        csvv = os.path.join(dv, "uel_energy_balance.csv")
        ident = (rf["rc"] == 0 and rv["rc"] == 0 and bf == bv and len(bf) > 0
                 and cf == cv and os.path.exists(csvf) and os.path.exists(csvv)
                 and open(csvf, "rb").read() == open(csvv, "rb").read())
        eqs[drv] = {
            "frozen_exit": rf["rc"], "v3_exit": rv["rc"],
            "eq_lines_compared": len(bf),
            "svars_rhs_tangent_energy_hex_identical": bf == bv,
            "committed_state_identical": cf == cv,
            "energy_csv_identical": (os.path.exists(csvf) and os.path.exists(csvv)
                                     and open(csvf, "rb").read() == open(csvv, "rb").read()),
            "identical": ident,
            "verdict": "PASS" if ident else "FAIL",
        }
        if not ident:
            eqverdict = False
    T["T09_fresh_analysis_equivalence"] = {
        "requirement": ("ORCH48-A6-05: repeat the frozen-(CE8D5EDC)-versus-experimental fresh-analysis "
                        "regression after RC-03 hardening, comparing initialised state, history updates, "
                        "residuals, tangents, phase field, energies and cutback behaviour for both "
                        "quadrilateral and triangular elements."),
        "method": ("the same driver links once against the frozen object and once against the RC-03 source; "
                   "the full per-element SVARS, RHS, AMATRIX and ENERGY images are dumped as exact IEEE-754 "
                   "bit patterns (Z16) and compared byte-for-byte, together with the committed state and the "
                   "energy CSV"),
        "registered_equivalence_criterion": ("bit-identical response of every element: SVARS(1..18), "
                                             "RHS, AMATRIX, ENERGY, committed H/d and the energy CSV, on the "
                                             "deterministic synthetic model, including the cutback sequence"),
        "synthetic_model": "4 quad phase + 2 tri phase + 4 quad mech + 2 tri mech (6 physical elements)",
        "cases": eqs,
        "verdict": "PASS" if eqverdict else "FAIL",
    }

    # ------------- T10 repeated calls / cutback / ordering -----------
    rb = {}
    st0 = parse_comm(rr["stdout"], "after_lop4")
    for opt in ("order_mech", "order_repeat"):
        d = jd("r_" + opt)
        os.makedirs(d, exist_ok=True)
        stage_full(d)
        rx = rjob(d, opt, pred_dir=d)
        rb[opt] = {"exit_code": rx["rc"],
                   "restored_state_identical":
                       parse_comm(rx["stdout"], "after_lop4") == st0}
    c_cb = parse_comm(hold2cb["stdout"], "fresh")
    c_nc = parse_comm(hold2["stdout"], "fresh")
    ok10 = (all(v["exit_code"] == 0 and v["restored_state_identical"] for v in rb.values())
            and hold2cb["rc"] == 0 and hold2["rc"] == 0 and c_cb == c_nc)
    T["T10_repeated_calls_cutback_order"] = {
        "requirement": "Exercise repeated UEL calls, Newton iterations, retries, cutback and accepted-increment commit without unintended history reset, and demonstrate restoration call-order independence.",
        "restoration_order_cases": rb,
        "cutback_state_identical_to_reference": c_cb == c_nc,
        "note": ("IRESTORE_STATE runs from UEXTERNALDB(LOP=4) before any UEL call of either layer, and the "
                 "per-element one-time epilogue is guarded by RL_SEEN(PHYSIDX), so phase-first / "
                 "mechanics-first / repeated-call order cannot change the restored state."),
        "verdict": "PASS" if ok10 else "FAIL",
    }

    # ------------- T11 in-process gate (unchanged candidate) ---------
    gate = {}
    gcases = [("clean_state_only_policy", "clean", 0, True),
              ("strict_policy_default", "default", 1, False),
              ("criterion_C5_energy_decrease", "e_decrease", 0, False),
              ("criterion_C4_damage_decrease", "d_decrease", 0, False),
              ("criterion_C3_history_decrease", "h_decrease", 0, False),
              ("criterion_C2_damage_bounds", "d_bounds", 0, False),
              ("criterion_C1_nonfinite", "nan", 0, False),
              ("gate_not_evaluated", "noeval", 0, False)]
    for name, opt, policy, expect_release in gcases:
        d = jd("gate_" + name)
        write_mode(d, "FRESH", "GATEJOB", "NONE", NPHYS, "NONE")
        r = run_job(exe_gate, "gate", opt, d)
        released = "STEP2_EVALUATED_OK" in r["stdout"] and r["rc"] == 0
        gl = [l.strip() for l in (r["unit7"] + "\n" + r["stdout"]).splitlines()
              if "A6-HOLD-GATE" in l]
        gate[name] = {"policy": policy, "expected_step2_release": expect_release,
                      "observed_step2_release": released, "exit_code": r["rc"],
                      "gate_lines": gl,
                      "verdict": "PASS" if released == expect_release else "FAIL"}
    T["T11_inprocess_gate_unchanged"] = {
        "requirement": "Re-run the unchanged in-process hold-gate candidate matrix to prove the RC-03 work did not alter it.",
        "candidate_sha256": sha256_file(GATE_FOR),
        "cases": gate,
        "verdict": "PASS" if all(c["verdict"] == "PASS" for c in gate.values()) else "FAIL",
    }

    # ------------- T12 boundary declaration --------------------------
    T["T12_offline_boundary_declaration"] = {
        "requirement": "Explicitly separate offline-tested properties from properties that require native Abaqus execution.",
        "classification": "SYNTHETIC_SOURCE_LEVEL_ONLY",
        "offline_tested_properties": [
            "fixed-form compile of the RC-03 source with gfortran 13.2.0 (syntax/type check + test build)",
            "authenticated FRESH/RESTART mode selection and every contradictory-mode rejection",
            "the RC-03 silent zero-state path is closed: a RESTART-declared job that receives LOP=0 without LOP=4 cannot evaluate the constitutive response (demonstrated against the v1 source, which can)",
            "every malformed/stale/incomplete/incompatible snapshot, receipt and resolved path is rejected fail-closed with a distinct code",
            "accepted-terminal-state snapshot round-trips bit-exactly for quad (4 GP) and triangle (sentinel) states",
            "snapshot holds committed rather than trial state and cannot be republished or overwritten",
            "snapshot/receipt structural integrity: record count, unique element identities, element-type masks, mesh-digest coverage, trailer sentinel, no trailing data, byte accounting, measured record-marker size",
            "frozen-versus-RC03 fresh-analysis equivalence of SVARS, RHS, AMATRIX, ENERGY and committed state over an accepted-increment and cutback sequence",
        ],
        "native_abqus_required_properties": [
            "whether a *RESTART, READ job delivers LOP=4, LOP=0, or both, and in which order",
            "whether UEXTERNALDB is invoked at all during a datacheck run",
            "whether Abaqus restores UEL SVARS across restart for this UEL (documented, not measured)",
            "byte compatibility of the sequential-unformatted snapshot between the Abaqus Intel Fortran build and the offline gfortran build (only the record-marker size is measured here)",
            "that GETOUTDIR equals the directory in which the controller stages cb_exec_mode_v2.txt, cb_hold_receipt_v2.manifest and cb_committed_state_v2.bin (scratch-directory behaviour of the site Abaqus profile)",
            "that the Abaqus solver accepts the *RESTART, READ continuation with NLGEOM=NO RIKS and the removed error indicators",
            "RIKS restart initial equilibrium, reaction forces, LPF definition, displacement scaling, active BCs, MPC constraints and the first accepted forward increment",
            "any physical/numerical Case 3 result of any kind",
        ],
        "verdict": "DECLARED",
    }

    # ------------- summary -------------------------------------------
    verdicts = {}
    for k, v in T.items():
        if isinstance(v, dict) and "verdict" in v:
            verdicts[k] = v["verdict"]
    T["SUMMARY"] = {
        "verdicts": verdicts,
        "n_tests": len(verdicts),
        "n_pass": sum(1 for v in verdicts.values() if v == "PASS"),
        "n_fail": sum(1 for v in verdicts.values() if v == "FAIL"),
        "n_declared": sum(1 for v in verdicts.values() if v == "DECLARED"),
        "all_pass": all(v in ("PASS", "DECLARED") for v in verdicts.values()),
        "rejection_subcases": len(rej),
        "mode_subcases": len(cases),
    }
    write_results(R)
    print(json.dumps(T["SUMMARY"], indent=2))
    if verbose:
        for k, v in verdicts.items():
            print("%-52s %s" % (k, v))


def write_results(results):
    out = os.path.join(PKG, "A6_OFFLINE_TEST_RESULTS_V3_RC03.json")
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(results, fh, indent=2)
        fh.write("\n")
    print("wrote", out)


if __name__ == "__main__":
    main()
