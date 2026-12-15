# -*- coding: utf-8 -*-
"""run_c07_rc03_matrix_v4.py

Offline regression matrix for
    A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4.

Builds, with the locally available MinGW-w64 gfortran:
    a6_v4.exe     = V4 driver + stubs + restart_variant_rc03_v4/..._v4.for
    a6_v3.exe     = V4 driver + stubs + restart_variant_rc03/..._v3.for
                    (accepted predecessor, byte-preserved, READ ONLY)
    a6_frozen.exe = V4 driver + stubs + frozen CE8D5EDC   (reference)
    a6_gate.exe   = V4 driver + stubs + hold_gate_candidate v1
    a6_sha.exe    = SHA-256 probe + the V4 object

EVERY test in this matrix is SYNTHETIC (source-level).  No Abaqus solver,
no PBS, no network, 0 solver runs.  A pass here is source-level evidence
only; it is not a native Abaqus restart qualification.

The controller contract files cb_exec_mode_v3.txt, cb_exec_mode_v3.sha256,
cb_attempt_auth_v1.txt and cb_attempt_auth_v1.sha256 are written by this
harness, exactly as the staged controller must write them for a native job.

Usage:  python run_c07_rc03_matrix_v4.py [--no-build] [-v]
Output: ../A6_V4/A6_OFFLINE_TEST_RESULTS_V4_RC03.json (always written)
"""
from __future__ import print_function

import difflib
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(HERE, ".."))
REPO = os.path.abspath(os.path.join(PKG, "..", "..", ".."))

FROZEN_REL = ("models/pandey_kumar_mode1/325_c22_restart_investigation/"
              "prospective_prep/f42_mixed_uel.for")
FROZEN_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
V1_FOR = os.path.join(PKG, "restart_variant", "f42_mixed_uel_restart_aware_v1.for")
V1_SHA = "C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D"
V3_FOR = os.path.join(PKG, "restart_variant_rc03",
                      "f42_mixed_uel_restart_aware_rc03_v3.for")
V3_SHA = "735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1"
V4_FOR = os.path.join(PKG, "restart_variant_rc03_v4",
                      "f42_mixed_uel_restart_aware_rc03_v4.for")
GATE_FOR = os.path.join(PKG, "hold_gate_candidate", "f42_mixed_uel_hold_gate_v1.for")
DRIVER = os.path.join(HERE, "A6_C07RC03_V4_DRIVER.F90")
SHAPROBE = os.path.join(HERE, "A6_SHA_PROBE.F90")
STUBS = os.path.join(HERE, "A6_HARNESS_STUBS.F90")

XIT_EXIT = 42
NPHYS = 6
SNAP = "cb_committed_state_v2.bin"
RECEIPT = "cb_hold_receipt_v2.manifest"
DESC = "cb_exec_mode_v3.txt"
DESC_SHA = "cb_exec_mode_v3.sha256"
AUTH = "cb_attempt_auth_v1.txt"
AUTH_SHA = "cb_attempt_auth_v1.sha256"
ALLOWED_FROZEN_EDIT_LINES = set(range(88, 157)) | {249}

CAMP = "C3_C07_HOLD_GATE_QUALIFICATION_V1"
OPER = "A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4"
DECK_SHA = "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366"
MESH_SHA = "AB" * 32
ATTEMPT = "A6Q-V4-ATTEMPT-0001"
AUTH_ID = "A6Q-V4-AUTHORIZATION-0001"

MAGIC = b"A6CBSTATE_v2"
MAGIC2 = b"A6CBSTATE_v2END "
HDR_FMT = "<16s7i2d64s"
TRL_FMT = "<16siqi"
MASK = (1 << 64) - 1


# ----------------------------------------------------------------------
def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest().upper()


def sha256_file(p):
    return sha256_bytes(open(p, "rb").read())


def lines_matching(out, key):
    return [l.strip() for l in out.splitlines() if l.strip().startswith(key)]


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


def parse_fail_code(res):
    """First recorded lifecycle failure code observed in unit 7."""
    txt = res["unit7"] + "\n" + res["stdout"]
    m = re.search(r"recorded lifecycle failure, code=\s*(-?\d+)", txt)
    if m:
        return int(m.group(1))
    m = re.search(r"fail=\s*(-?\d+)", txt)
    if m:
        return int(m.group(1))
    return None


def eq_block(out, tag):
    keep, take = [], -1
    for l in out.splitlines():
        if l.startswith("EQ " + tag + " "):
            take = 11
            keep.append(l)
            continue
        if take > 0:
            keep.append(l)
            take -= 1
    return keep


def diagnostics(res):
    return [l.strip() for l in (res["unit7"] + "\n" + res["stdout"]).splitlines()
            if ("A6-" in l or "A6-DRIVER" in l)]


def anchor_of(path):
    t = open(path, "rb").read().decode("latin-1")
    m = re.search(r"A6_UEL_ANCHOR = '([0-9A-F]{32})'\(\)", t)
    return None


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
                                stderr=subprocess.STDOUT, timeout=400)
            out = pr.stdout.decode("utf-8", "replace")
            rc = pr.returncode
        except Exception as exc:                                     # noqa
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
            (V4_FOR, "v4.o", fx),
            (V3_FOR, "v3.o", fx),
            (GATE_FOR, "gate.o", fx),
            (os.path.join(REPO, FROZEN_REL), "frozen.o", fx),
        ]
        if os.path.exists(SHAPROBE):
            units.append((SHAPROBE, "shaprobe.o", fr))
        rcs = {}
        for src, obj, flags in units:
            rc, _ = self._run([gf] + bopt + flags + ["-c", src, "-o", obj],
                              "compile:" + obj)
            rcs[obj] = rc
        self.log.append({"tag": "COMPILE_RCS", "rc": rcs})
        links = [
            ("a6_v4.exe", ["stubs.o", "v4.o", "driver.o"]),
            ("a6_v3.exe", ["stubs.o", "v3.o", "driver.o"]),
            ("a6_gate.exe", ["stubs.o", "gate.o", "driver.o"]),
            ("a6_frozen.exe", ["stubs.o", "frozen.o", "driver.o"]),
        ]
        if os.path.exists(SHAPROBE):
            links.append(("a6_sha.exe", ["shaprobe.o", "v4.o", "stubs.o"]))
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
        return len(self.exe) == len(links)


# ----------------------------------------------------------------------
# controller contract files (descriptor v3 + attempt authorisation)
# ----------------------------------------------------------------------
def _desc_lines(c):
    keys = ["magic", "mode", "job", "pred", "nphys", "pred_dir",
            "campaign", "operation", "uel_sha256", "uel_anchor_sha256",
            "deck_sha256", "mesh_sha256", "pred_reservation",
            "hold_step", "hold_inc", "snapshot_sha256",
            "receipt_sha256", "schema", "marker_bytes", "attempt",
            "auth_sha256", "auth_digest_file"]
    out = []
    for k in keys:
        v = c[k]
        if k == "magic":
            out.append(v)
        elif k == "auth_sha256":
            out.append("auth_sha256=%s" % (v if v else "0" * 64))
        else:
            out.append("%s=%s" % (k, v))
    return out


def _auth_lines(c):
    keys = ["auth_id", "attempt", "campaign", "operation", "job",
            "pred", "pred_reservation", "uel_sha256",
            "uel_anchor_sha256", "deck_sha256", "mesh_sha256",
            "hold_step", "hold_inc", "snapshot_sha256",
            "receipt_sha256", "schema", "mode"]
    out = ["A6ATTEMPTAUTH v1"]
    for k in keys:
        out.append("%s=%s" % (k, c[k]))
    out.append("ENDOFAUTH")
    return out


def write_contract(d, mode, job, pred="NONE", nphys=NPHYS, pred_dir="NONE",
                   campaign=CAMP, operation=OPER, uel_sha=None,
                   anchor=None, deck_sha=DECK_SHA, mesh_sha=MESH_SHA,
                   pred_reservation="NONE", hold_step=0, hold_inc=0,
                   snapshot_sha256="NONE", receipt_sha256="NONE",
                   schema="A6CBSTATE_v2", marker_bytes=4,
                   attempt=ATTEMPT, auth_id=AUTH_ID, tamper=None):
    """Write the four controller contract files."""
    os.makedirs(d, exist_ok=True)
    c = {
        "magic": "A6EXECMODE v3", "mode": mode, "job": job, "pred": pred,
        "nphys": nphys, "pred_dir": pred_dir, "campaign": campaign,
        "operation": operation, "uel_sha256": uel_sha,
        "uel_anchor_sha256": anchor, "deck_sha256": deck_sha,
        "mesh_sha256": mesh_sha, "pred_reservation": pred_reservation,
        "hold_step": hold_step, "hold_inc": hold_inc,
        "snapshot_sha256": snapshot_sha256, "receipt_sha256": receipt_sha256,
        "schema": schema, "marker_bytes": marker_bytes, "attempt": attempt,
        "auth_id": auth_id, "auth_sha256": None, "auth_digest_file": AUTH_SHA,
    }
    st = {"c": dict(c), "desc": None, "auth": None, "flags": {}}
    if tamper is not None:
        tamper(st)
    c = st["c"]
    al = st["auth"] if st["auth"] is not None else _auth_lines(c)
    ab = ("\n".join(al) + "\n").encode("ascii")
    adig = sha256_bytes(ab)
    c2 = dict(c)
    c2["auth_sha256"] = adig
    dl = st["desc"] if st["desc"] is not None else _desc_lines(c2)
    dl = [("auth_sha256=%s" % adig) if l.startswith("auth_sha256=") else l
          for l in dl]
    st["c"] = c2
    db = ("\n".join(dl) + "\n").encode("ascii")
    flags = st["flags"]
    if not flags.get("no_desc"):
        open(os.path.join(d, DESC), "wb").write(db)
    if not flags.get("no_desc_sha"):
        h = flags.get("desc_sha_value", sha256_bytes(db))
        open(os.path.join(d, DESC_SHA), "wb").write((h + "\n").encode("ascii"))
    if not flags.get("no_auth"):
        open(os.path.join(d, AUTH), "wb").write(ab)
    if not flags.get("no_auth_sha"):
        h = flags.get("auth_sha_value", sha256_bytes(ab))
        open(os.path.join(d, AUTH_SHA), "wb").write((h + "\n").encode("ascii"))
    st["descriptor_bytes"] = db
    st["descriptor_sha"] = sha256_bytes(db)
    st["auth_sha"] = adig
    return st


def write_v2(d, mode, job, pred="NONE", pred_dir="NONE", nphys=NPHYS):
    """Legacy v2 descriptor: only for running the accepted V3 source."""
    os.makedirs(d, exist_ok=True)
    txt = ("A6EXECMODE v2\nmode=%s\njob=%s\npred=%s\nnphys=%d\n"
           "pred_dir=%s\n" % (mode, job, pred, nphys, pred_dir))
    open(os.path.join(d, "cb_exec_mode_v2.txt"), "wb").write(
        txt.encode("ascii"))
    return txt


def run_job(exe, mode, opt, jobdir, timeout=400):
    os.makedirs(jobdir, exist_ok=True)
    env = dict(os.environ)
    env["A6_JOBDIR"] = jobdir
    cmd = [exe, mode]
    if opt:
        cmd.append(opt)
    try:
        pr = subprocess.run(cmd, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, cwd=jobdir, env=env,
                            timeout=timeout)
        out = pr.stdout.decode("utf-8", "replace")
        rc = pr.returncode
    except Exception as exc:                                         # noqa
        out, rc = "EXC: %s" % exc, 999
    u7 = ""
    p7 = os.path.join(jobdir, "a6_unit7.log")
    if os.path.exists(p7):
        u7 = open(p7, "r", encoding="utf-8", errors="replace").read()
    return {"cmd": cmd, "rc": rc, "stdout": out, "unit7": u7, "dir": jobdir}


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
    recs, i = [], 0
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
    open(path, "wb").write(snap_bytes(recs, mrk))


def rcpt_digest(lines):
    h = 0
    for l in lines:
        for ch in l.rstrip():
            h = imix8(h, ord(ch))
    return h


def rcpt_edit(path, key, newvalue):
    lines = open(path, "r", encoding="ascii").read().split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    out = []
    for l in lines:
        out.append(key + "=" + newvalue if l.startswith(key + "=") else l)
    body = [l for l in out if not l.startswith("manifest_digest=")
            and l.rstrip() != "ENDOFRECEIPT"]
    h = rcpt_digest(body)
    final = []
    for l in out:
        if l.startswith("manifest_digest="):
            final.append("manifest_digest=%20d" % signed64(h))
        else:
            final.append(l)
    open(path, "w", encoding="ascii", newline="\n").write("\n".join(final) + "\n")
    return h


class R(object):
    def __init__(self):
        self.tests = {}

    def add(self, name, verdict, **kw):
        d = {"verdict": verdict}
        d.update(kw)
        self.tests[name] = d
        if "-v" in sys.argv:
            print(name, verdict, json.dumps(kw)[:300])


def write_results(R_, path):
    counts = {"PASS": 0, "FAIL": 0, "DECLARED": 0, "NOT_RUN": 0}
    for k, v in R_.tests.items():
        counts[v["verdict"]] = counts.get(v["verdict"], 0) + 1
    R_.tests["SUMMARY"] = {
        "verdict": "PASS" if counts["FAIL"] == 0 else "FAIL",
        "n_tests": len([k for k in R_.tests if k != "SUMMARY"]),
        "counts": counts,
    }
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(R_.tests, fh, indent=1, sort_keys=True)
    print("SUMMARY", json.dumps(R_.tests["SUMMARY"], sort_keys=True))
    return counts


# ----------------------------------------------------------------------
def main():
    no_build = "--no-build" in sys.argv
    work = tempfile.mkdtemp(prefix="a6_v4_")
    R_ = R()
    v4_sha = sha256_file(V4_FOR) if os.path.exists(V4_FOR) else None
    v3_sha = sha256_file(V3_FOR)
    v1_sha = sha256_file(V1_FOR)
    frozen_sha = sha256_file(os.path.join(REPO, FROZEN_REL))
    anchor = None
    if v4_sha:
        t = open(V4_FOR, "rb").read().decode("latin-1")
        m = re.search(r"A6_UEL_ANCHOR = '([0-9A-F]{32})'//\n"
                      r"\s+1\s+'([0-9A-F]{32})'", t)
        anchor = (m.group(1) + m.group(2)) if m else None

    # ================= T01 identity and scope ==========================
    import diffutil
    audit = diffutil.diff_audit(
        open(os.path.join(REPO, FROZEN_REL), "rb").read().decode("latin-1"),
        open(V4_FOR, "rb").read().decode("latin-1"))
    v3v4 = diffutil.diff_audit(
        open(V3_FOR, "rb").read().decode("latin-1"),
        open(V4_FOR, "rb").read().decode("latin-1"))
    anchor_recomputed = None
    if anchor:
        raw = open(V4_FOR, "rb").read().decode("latin-1")
        z = "0" * 32
        chk = raw.replace(anchor[:32] + "'//\n     1                '"
                          + anchor[32:],
                          z + "'//\n     1                '" + z)
        anchor_recomputed = sha256_bytes(chk.encode("latin-1"))
    t01 = {
        "requirement": "V4 is a NEW immutable identity; the frozen production "
                       "UEL, the accepted V3 and the superseded V1 are byte-"
                       "preserved; every change to a frozen line lies inside "
                       "the already-authorised regions.",
        "frozen_sha256": frozen_sha, "frozen_expected": FROZEN_SHA,
        "v3_sha256": v3_sha, "v3_expected": V3_SHA,
        "v1_sha256": v1_sha, "v1_expected": V1_SHA,
        "v4_sha256": v4_sha,
        "v4_bytes": os.path.getsize(V4_FOR) if v4_sha else None,
        "v4_is_new_identity": v4_sha not in (FROZEN_SHA, V3_SHA, V1_SHA),
        "v4_anchor_sha256": anchor,
        "v4_anchor_recomputed": anchor_recomputed,
        "anchor_rule": "SHA-256 of the V4 source bytes with the 64 hex digits "
                       "of the A6_UEL_ANCHOR assignment replaced by '0'*64",
        "anchor_self_consistent": bool(anchor and anchor == anchor_recomputed),
        "frozen_vs_v4_diff": audit,
        "v3_vs_v4_diff": {"lines_removed": v3v4["removed_count"],
                          "lines_added": v3v4["added_count"],
                          "removed_lines": v3v4["removed"]},
    }
    ok = (frozen_sha == FROZEN_SHA and v3_sha == V3_SHA and v1_sha == V1_SHA
          and t01["v4_is_new_identity"] and t01["anchor_self_consistent"]
          and audit["removed_outside_allowed_regions"] == 0)
    R_.add("T01_identity_and_scope", "PASS" if ok else "FAIL", **t01)

    # ================= T02 compile =====================================
    b = Build(work)
    built = False if no_build else b.build()
    R_.add("T02_compile", "PASS" if built else ("NOT_RUN" if no_build else "FAIL"),
           requirement="Compile the V4 source, the accepted V3 source, the "
                       "unchanged gate candidate and the frozen baseline with "
                       "the local toolchain, with the V4 driver.",
           toolchain=b.toolchain, compiled=bool(built), log=b.log)
    if not built:
        write_results(R_, os.path.join(PKG, "A6_V4",
                                       "A6_OFFLINE_TEST_RESULTS_V4_RC03.json"))
        return
    exe = b.exe["a6_v4.exe"]
    exe_v3 = b.exe["a6_v3.exe"]
    exe_frozen = b.exe["a6_frozen.exe"]
    exe_gate = b.exe["a6_gate.exe"]
    exe_sha = b.exe.get("a6_sha.exe")
    jd = lambda n: os.path.join(work, n)                              # noqa

    # ================= T03 SHA-256 engine =============================
    sub = []
    files = [os.path.join(REPO, FROZEN_REL), V3_FOR, V4_FOR, DRIVER,
             os.path.join(PKG, "A6_C07_ALT_A1_RC03_EXPERIMENTAL_FREEZE_V3.json")]
    for n in (0, 1, 55, 56, 63, 64, 65, 129, 1024):
        p = os.path.join(work, "sha_blob_%d.bin" % n)
        open(p, "wb").write(bytes((i * 37 + 11) % 256 for i in range(n)))
        files.append(p)
    if exe_sha:
        for p in files:
            exp = sha256_file(p)
            r = subprocess.run([exe_sha, p], stdout=subprocess.PIPE)
            got = r.stdout.decode().strip().splitlines()[-1].strip()
            sub.append({"file": os.path.basename(p), "match": got == exp})
    ok = bool(sub) and all(s["match"] for s in sub)
    R_.add("T03_sha256_engine", "PASS" if ok else "FAIL",
           requirement="The Fortran full-file SHA-256 used to bind the "
                       "descriptor, the authorisation, the snapshot and the "
                       "receipt agrees with SHA-256 for every length class "
                       "(0, 1, 55, 56, 63, 64, 65, 129, 1024) and on the real "
                       "artefacts.",
           subcases=sub, n_subcases=len(sub))

    # ================= T04 fresh contract + init ======================
    d = jd("hold_v4")
    c = write_contract(d, "FRESH", "HOLDV4", nphys=NPHYS, uel_sha=v4_sha,
                       anchor=anchor, mesh_sha=MESH_SHA)
    r = run_job(exe, "fresh2", None, d)
    rlc = parse_rlc(r["stdout"], "fresh")
    rlc2 = parse_rlc2(r["stdout"], "fresh")
    snap_ok = os.path.exists(os.path.join(d, SNAP))
    rcpt_ok = os.path.exists(os.path.join(d, RECEIPT))
    tmp_left = os.path.exists(os.path.join(d, RECEIPT + ".tmp"))
    ok = (r["rc"] == 0 and rlc and rlc["stage"] == 1 and rlc["fail"] == 0
          and rlc["nwrite"] == 1 and rlc["snapdone"] == 1 and rlc2
          and rlc2["mode"] == 1 and rlc2["modeok"] == 1 and snap_ok
          and rcpt_ok and not tmp_left)
    R_.add("T04_fresh_contract_and_initialisation",
           "PASS" if ok else "FAIL",
           requirement="A FRESH-declared job with the full v3 descriptor and "
                       "attempt authorisation authenticates, initialises, "
                       "publishes one accepted terminal snapshot and receipt, "
                       "and leaves no temporary receipt behind.",
           exit_code=r["rc"], rlc=rlc, rlc2=rlc2,
           snapshot_present=snap_ok, receipt_present=rcpt_ok,
           tmp_receipt_left=tmp_left,
           snapshot_sha256=sha256_file(os.path.join(d, SNAP)) if snap_ok else None,
           receipt_sha256=sha256_file(os.path.join(d, RECEIPT)) if rcpt_ok else None,
           diagnostics=diagnostics(r)[:20])

    hold_dir = d
    hold_snap_sha = sha256_file(os.path.join(d, SNAP))
    hold_rcpt_sha = sha256_file(os.path.join(d, RECEIPT))
    recs = snap_records(open(os.path.join(d, SNAP), "rb").read())
    hdr = struct.unpack(HDR_FMT, recs[0])

    # ================= T05 descriptor acceptance / rejection ==========
    T = {}

    def fresh_contract(d, **kw):
        kw.setdefault("uel_sha", v4_sha)
        kw.setdefault("anchor", anchor)
        kw.setdefault("mesh_sha", MESH_SHA)
        job = kw.pop("job", "FRESHJ")
        return write_contract(d, "FRESH", job, **kw)

    def restart_contract(d, pred_dir_source=None, **kw):
        kw.setdefault("uel_sha", v4_sha)
        kw.setdefault("anchor", anchor)
        kw.setdefault("mesh_sha", MESH_SHA)
        kw.setdefault("pred", "HOLDV4")
        if pred_dir_source is None:
            src = d if os.path.exists(os.path.join(d, RECEIPT)) else hold_dir
        else:
            src = pred_dir_source
        kw.setdefault("snapshot_sha256",
                      sha256_file(os.path.join(src, SNAP))
                      if os.path.exists(os.path.join(src, SNAP)) else "A" * 64)
        kw.setdefault("receipt_sha256",
                      sha256_file(os.path.join(src, RECEIPT))
                      if os.path.exists(os.path.join(src, RECEIPT)) else "B" * 64)
        kw.setdefault("hold_step", 1)
        kw.setdefault("hold_inc", 2)
        kw.setdefault("pred_reservation", "RSV-0001")
        kw.setdefault("pred_dir", "SAME")
        job = kw.pop("job", "FWDJ")
        return write_contract(d, "RESTART", job, **kw)

    def copy_pair(dd):
        """Copy the published pair into dd and REPUBLISH its declared
        location (the receipt binds dir= and snapshot_path= to the
        directory it was produced in; moving a pair without republishing
        is refused with code 39 by design)."""
        os.makedirs(dd, exist_ok=True)
        for f in (SNAP, RECEIPT):
            open(os.path.join(dd, f), "wb").write(
                open(os.path.join(hold_dir, f), "rb").read())
        rcpt_edit(os.path.join(dd, RECEIPT), "dir", dd)
        rcpt_edit(os.path.join(dd, RECEIPT), "snapshot_path",
                  dd + "/" + SNAP)

    def restart_pair_contract(dd, **kw):
        copy_pair(dd)
        return restart_contract(dd, **kw)

    def case(name, expect_code, mode, opt, prep, ex=None):
        dd = jd("t05_" + name)
        prep(dd)
        rr = run_job(ex or exe, mode, opt, dd)
        code = parse_fail_code(rr)
        good = (rr["rc"] == XIT_EXIT and code == expect_code)
        T[name] = {"expect_code": expect_code, "exit_code": rr["rc"],
                   "observed_code": code, "ok": good,
                   "diagnostics": diagnostics(rr)[:6]}
        return good

    def prep_accept_restart(dd):
        copy_pair(dd)
        restart_contract(dd)

    def rej_decl(**kw):
        def f(dd):
            fresh_contract(dd, **kw)
        return f

    # accept cases
    dd = jd("t05_accept_fresh")
    fresh_contract(dd)
    rr = run_job(exe, "fresh1", None, dd)
    T["accept_fresh_full_contract"] = {
        "exit_code": rr["rc"], "ok": rr["rc"] == 0,
        "snapshot_published": os.path.exists(os.path.join(dd, SNAP)),
        "diagnostics": diagnostics(rr)[:4]}
    dd = jd("t05_accept_restart")
    prep_accept_restart(dd)
    rr = run_job(exe, "restart", "nouel", dd)
    rlc = parse_rlc(rr["stdout"], "after_lop4")
    T["accept_restart_full_contract"] = {
        "exit_code": rr["rc"], "ok": rr["rc"] == 0 and rlc and rlc["stage"] == 2
        and rlc["fail"] == 0, "rlc_after_lop4": rlc,
        "diagnostics": diagnostics(rr)[:4]}

    # ---- malformed / contradictory descriptor (51)
    case("desc_missing", 51, "fresh1", None,
         lambda dd: os.makedirs(dd, exist_ok=True))

    def prep_v2_only(dd):
        fresh_contract(dd)
        os.remove(os.path.join(dd, DESC))
        open(os.path.join(dd, DESC), "wb").write(
            b"A6EXECMODE v2\nmode=FRESH\njob=F\npred=NONE\n"
            b"nphys=6\npred_dir=NONE\n")

    case("desc_magic_v2_only", 51, "fresh1", None, prep_v2_only)

    def prep_truncated(dd):
        fresh_contract(dd)
        open(os.path.join(dd, DESC), "wb").write(
            b"A6EXECMODE v3\nmode=FRESH\njob=\n")

    case("desc_truncated", 51, "fresh1", None, prep_truncated)
    case("desc_fresh_with_pred", 51, "fresh1", None,
         rej_decl(pred="HOLDV4"))
    case("desc_fresh_with_hold_step", 51, "fresh1", None,
         rej_decl(hold_step=1))
    case("desc_fresh_with_snapshot_sha", 51, "fresh1", None,
         rej_decl(snapshot_sha256="A" * 64))
    case("desc_restart_without_pred", 51, "restart", "none",
         lambda dd: restart_contract(dd, pred="NONE"))
    case("desc_restart_hold_step_zero", 51, "restart", "none",
         lambda dd: restart_contract(dd, hold_step=0))
    case("desc_restart_reservation_none", 51, "restart", "none",
         lambda dd: restart_contract(dd, pred_reservation="NONE"))
    case("desc_hex_malformed", 51, "fresh1", None,
         rej_decl(deck_sha="ZZ" * 32))
    # ---- descriptor digest (64)
    case("desc_sha_file_missing", 64, "fresh1", None,
         lambda dd: fresh_contract(dd, tamper=_flag("no_desc_sha")))
    case("desc_sha_file_wrong", 64, "fresh1", None,
         lambda dd: fresh_contract(dd,
                                   tamper=_flag("desc_sha_value", "B" * 64)))

    def prep_desc_edited(dd):
        fresh_contract(dd)
        p = os.path.join(dd, DESC)
        b = open(p, "rb").read().replace(b"job=FRESHJ", b"job=FRESHK")
        open(p, "wb").write(b)

    case("desc_edited_after_digest", 64, "fresh1", None, prep_desc_edited)
    # ---- UEL build identity (65)
    case("desc_anchor_wrong", 65, "fresh1", None,
         rej_decl(anchor="C" * 64))
    # ---- record marker (66)
    case("desc_marker_bytes_8", 66, "fresh1", None, rej_decl(marker_bytes=8))
    # ---- schema (67)
    case("desc_schema_v3", 67, "fresh1", None,
         rej_decl(schema="A6CBSTATE_v3"))
    # ---- authorisation digest (68)
    case("auth_missing", 68, "fresh1", None,
         lambda dd: fresh_contract(dd, tamper=_flag("no_auth")))
    case("auth_sha_file_missing", 68, "fresh1", None,
         lambda dd: fresh_contract(dd, tamper=_flag("no_auth_sha")))
    case("auth_sha_file_wrong", 68, "fresh1", None,
         lambda dd: fresh_contract(dd,
                                   tamper=_flag("auth_sha_value", "D" * 64)))

    def prep_auth_edited(dd):
        fresh_contract(dd)
        p = os.path.join(dd, AUTH)
        b = open(p, "rb").read().replace(
            b"auth_id=" + AUTH_ID.encode(),
            b"auth_id=A6Q-V4-AUTHORIZATION-9999")
        open(p, "wb").write(b)

    case("auth_edited_after_digest", 68, "fresh1", None, prep_auth_edited)
    # ---- authorisation binding (69)
    case("auth_binding_job_mismatch", 69, "fresh1", None,
         rej_decl(tamper=_auth_override(job="OTHERJOB")))
    case("auth_binding_attempt_mismatch", 69, "fresh1", None,
         rej_decl(tamper=_auth_override(attempt="A6Q-V4-ATTEMPT-9999")))
    case("auth_binding_mode_mismatch", 69, "fresh1", None,
         rej_decl(tamper=_auth_override(mode="FRESHH")))
    case("auth_no_end_sentinel", 69, "fresh1", None,
         rej_decl(tamper=_auth_drop_last()))
    # ---- snapshot / receipt byte bindings (70)
    case("restart_snapshot_hash_mismatch", 70, "restart", "none",
         lambda dd: restart_pair_contract(dd, snapshot_sha256="E" * 64))
    case("restart_receipt_hash_mismatch", 70, "restart", "none",
         lambda dd: restart_pair_contract(dd, receipt_sha256="F" * 64))
    case("restart_hold_inc_mismatch", 70, "restart", "none",
         lambda dd: restart_pair_contract(dd, hold_inc=7))
    case("restart_hold_step_mismatch", 70, "restart", "none",
         lambda dd: restart_pair_contract(dd, hold_step=2))

    # ---- predecessor pair integrity (unchanged V3 codes)
    def prep_corrupt_snap(dd):
        copy_pair(dd)
        restart_contract(dd)
        p = os.path.join(dd, SNAP)
        b = bytearray(open(p, "rb").read())
        b[-60] ^= 0xFF
        open(p, "wb").write(bytes(b))
        restart_contract(dd)

    case("restart_snapshot_corrupt", 19, "restart", "none", prep_corrupt_snap)

    def prep_no_pair(dd):
        os.makedirs(dd, exist_ok=True)
        restart_contract(dd)

    case("restart_pair_missing", 31, "restart", "none", prep_no_pair)
    ok5 = all(v.get("ok", True) for v in T.values())
    R_.add("T05_descriptor_authentication_and_controller_binding",
           "PASS" if ok5 else "FAIL",
           requirement="ORCH51-A6-05: the v3 descriptor plus the attempt-local "
                       "controller authorisation accept exactly the full "
                       "contract and reject every copied, modified, stale, "
                       "incomplete or unauthorised variant with a distinct "
                       "fail-closed code before any constitutive evaluation.",
           subcases=T, n_subcases=len(T),
           n_failed=len([1 for v in T.values() if not v.get("ok", True)]),
           uel_sha256_enforcement={
               "uel_anchor_sha256": "UEL-ENFORCED (content hash of the "
                                    "compiled source, code 65)",
               "uel_sha256": "CONTROLLER-ENFORCED: the UEL cannot read its own "
                             "source file, so the exact .for sha256 is "
                             "recorded by the controller in the authenticated "
                             "execution receipt and cross-checked by the "
                             "manifests; see T13 declared boundary"})

    # ================= T06 callback-sequence matrix ===================
    seq = {}

    def run_seq(name, mode, opt, contract, ex=None, prep=None):
        dd = jd("t06_" + name)
        os.makedirs(dd, exist_ok=True)
        if prep:
            prep(dd)
        contract(dd)
        rr = run_job(ex or exe, mode, opt, dd)
        seq[name] = {"exit_code": rr["rc"], "fail_code": parse_fail_code(rr),
                     "stdout": rr["stdout"], "unit7": rr["unit7"], "dir": dd}
        return rr

    def snap_pair(dd):
        os.makedirs(dd, exist_ok=True)
        for f in (SNAP, RECEIPT):
            open(os.path.join(dd, f), "wb").write(
                open(os.path.join(hold_dir, f), "rb").read())
        rcpt_edit(os.path.join(dd, RECEIPT), "dir", dd)
        rcpt_edit(os.path.join(dd, RECEIPT), "snapshot_path",
                  dd + "/" + SNAP)

    # S1: LOP=0 then LOP=4 (RESTART)
    rr = run_seq("s1_lop0_then_lop4", "restart", "lop0first",
                 lambda dd: restart_contract(dd), prep=snap_pair)
    s = seq["s1_lop0_then_lop4"]
    c0 = parse_rlc(rr["stdout"], "after_lop0")
    c4 = parse_rlc(rr["stdout"], "after_lop4")
    s["ok"] = (rr["rc"] == 0 and c0 and c0["stage"] == 10 and c0["fail"] == 0
               and c4 and c4["stage"] == 2 and c4["fail"] == 0
               and c4["lop4"] == 1)
    s["after_lop0"] = c0
    s["after_lop4"] = c4
    s["note"] = ("LOP=0 in RESTART mode initialises nothing and sets stage 10; "
                 "the UEL guard would refuse any evaluation before LOP=4; "
                 "exactly one authenticated restoration at LOP=4 (RL_LOP4=1).")

    # S2: LOP=4 without LOP=0
    rr = run_seq("s2_lop4_without_lop0", "restart", "nouel",
                 lambda dd: restart_contract(dd), prep=snap_pair)
    s = seq["s2_lop4_without_lop0"]
    c4 = parse_rlc(rr["stdout"], "after_lop4")
    s["ok"] = (rr["rc"] == 0 and c4 and c4["stage"] == 2 and c4["fail"] == 0
               and c4["lop4"] == 1 and c4["nrec"] == NPHYS)
    s["after_lop4"] = c4

    # S3: LOP=4 then LOP=0
    rr = run_seq("s3_lop4_then_lop0", "restart", "lop4_then_lop0",
                 lambda dd: restart_contract(dd), prep=snap_pair)
    s = seq["s3_lop4_then_lop0"]
    c4 = parse_rlc(rr["stdout"], "after_lop4")
    c0 = parse_rlc(rr["stdout"], "after_lop4_lop0")
    s["ok"] = (rr["rc"] == XIT_EXIT and c4 and c4["stage"] == 2
               and c0 and c0["fail"] == 56 and c0["armed"] == 1
               and "UEL_EVALUATED_AFTER_LOP4_LOP0" not in rr["stdout"])
    s["after_lop4"] = c4
    s["after_lop4_lop0"] = c0
    s["note"] = ("the second initialisation callback is refused with code 56, "
                 "the restored state is NOT zeroed, and the first constitutive "
                 "evaluation is refused by the UEL guard.")

    # S4: repeated LOP=0 in RESTART mode
    rr = run_seq("s4_repeated_lop0_restart", "restart", "lop0x2",
                 lambda dd: restart_contract(dd), prep=snap_pair)
    s = seq["s4_repeated_lop0_restart"]
    c00 = parse_rlc(rr["stdout"], "after_lop0x2")
    c4 = parse_rlc(rr["stdout"], "after_lop4")
    s["ok"] = (rr["rc"] == XIT_EXIT and c00 and c00["fail"] == 56
               and c00["armed"] == 1 and c4 and c4["stage"] != 2
               and c4["fail"] == 56)
    s["after_lop0x2"] = c00
    s["after_lop4"] = c4
    s["note"] = ("a repeated LOP=0 latches code 56; the following LOP=4 cannot "
                 "restore because a failure is already recorded.")

    # S5: duplicate LOP=4
    rr = run_seq("s5_duplicate_lop4", "restart", "dup4",
                 lambda dd: restart_contract(dd), prep=snap_pair)
    s = seq["s5_duplicate_lop4"]
    c4 = parse_rlc(rr["stdout"], "after_dup4")
    s["ok"] = (rr["rc"] == XIT_EXIT and c4 and c4["fail"] == 55
               and c4["armed"] == 1)
    s["after_dup4"] = c4

    # S6: LOP=1 before restoration
    rr = run_seq("s6_lop1_before_restoration", "restart", "lop1first",
                 lambda dd: restart_contract(dd), prep=snap_pair)
    s = seq["s6_lop1_before_restoration"]
    s["ok"] = (rr["rc"] == XIT_EXIT and parse_fail_code(rr) == 71)
    s["note"] = "LOP=1 before any initialisation is refused with code 71."

    # S7: recorded lifecycle failure then another LOP=0
    def prep_bad_pair(dd):
        os.makedirs(dd, exist_ok=True)
        # a receipt that is present but not authentic (truncated)
        open(os.path.join(dd, RECEIPT), "wb").write(b"A6HOLD_RECEIPT v2\n")
        open(os.path.join(dd, SNAP), "wb").write(b"\0" * 16)

    rr = run_seq("s7_failure_then_lop0", "restart", "fail_then_lop0",
                 lambda dd: restart_contract(dd), prep=prep_bad_pair)
    s = seq["s7_failure_then_lop0"]
    cf = parse_rlc(rr["stdout"], "after_lop4")
    cl = parse_rlc(rr["stdout"], "after_fail_lop0")
    s["ok"] = (rr["rc"] == XIT_EXIT and cf and cf["fail"] == 32
               and cl and cl["fail"] == 32 and cl["armed"] == 1
               and "UEL_EVALUATED_AFTER_FAILURE_LATCH" not in rr["stdout"])
    s["after_lop4"] = cf
    s["after_fail_lop0"] = cl
    s["note"] = ("the first failure code (32, torn receipt) survives a further "
                 "initialisation callback and the UEL refuses to evaluate.")

    # S8: repeated LOP=0 in a FRESH lifecycle after an accepted increment
    def fresh_contract_hold(dd):
        write_contract(dd, "FRESH", "FRESHJ", uel_sha=v4_sha, anchor=anchor,
                       mesh_sha=MESH_SHA)

    rr = run_seq("s8_repeated_lop0_fresh", "freshseq", "lop0x2",
                 fresh_contract_hold)
    s = seq["s8_repeated_lop0_fresh"]
    pre = parse_rlc(rr["stdout"], "fs_pre_dup0")
    post = parse_rlc(rr["stdout"], "fs_post_dup0")
    pre_h = float(re.search(r"PRE_DUP0_H\s+(\S+)", rr["stdout"]).group(1))
    post_h = float(re.search(r"POST_DUP0_H\s+(\S+)", rr["stdout"]).group(1))
    s["ok"] = (rr["rc"] == XIT_EXIT and pre and post and post["fail"] == 56
               and post["armed"] == 1 and pre["wstep"] == 1
               and post["wstep"] == 1 and pre["winc"] == 1
               and post["winc"] == 1 and abs(pre_h - post_h) < 1e-30
               and pre_h > 0.0
               and "UEL_EVALUATED_AFTER_DUP0" not in rr["stdout"])
    s["pre_dup0"] = pre
    s["post_dup0"] = post
    s["committed_H_before"] = pre_h
    s["committed_H_after"] = post_h
    s["note"] = ("the second LOP=0 does not zero the committed state and does "
                 "not reset the write-step / increment bookkeeping.")

    # V3 comparison for the three closure cases
    cmp3 = {}
    for nm, opt in (("s3_lop4_then_lop0", "lop4_then_lop0"),
                    ("s4_repeated_lop0_restart", "lop0x2"),
                    ("s8_repeated_lop0_fresh", "lop0x2")):
        dd = jd("t06_v3_" + nm)
        os.makedirs(dd, exist_ok=True)
        if nm.startswith("s8"):
            fresh_contract_hold(dd)
            write_v2(dd, "FRESH", "FRESHJ")
            rr3 = run_job(exe_v3, "freshseq", opt, dd)
            got_eval = "UEL_EVALUATED_AFTER_DUP0" in rr3["stdout"]
            cmp3[nm] = {"v3_rc": rr3["rc"],
                        "v3_evaluates_after_duplicate_init": got_eval}
        else:
            snap_pair(dd)
            restart_contract(dd)
            write_v2(dd, "RESTART", "FWDJ", pred="HOLDV4", pred_dir="SAME")
            rr3 = run_job(exe_v3, "restart", opt, dd)
            txt = rr3["stdout"]
            cmp3[nm] = {
                "v3_rc": rr3["rc"],
                "v3_silently_accepts_sequence": not any(
                    "A6-FATAL" in l for l in txt.splitlines()),
                "v3_evaluates": ("UEL_EVALUATED_AFTER" in txt),
            }
    ok6 = all(v.get("ok") for v in seq.values())
    R_.add("T06_callback_sequence_acceptance_matrix",
           "PASS" if ok6 else "FAIL",
           requirement="ORCH51-A6-03: every supported native callback sequence "
                       "preserves exactly one authenticated restoration; every "
                       "unsupported or contradictory sequence terminates "
                       "before constitutive evaluation; no callback erases a "
                       "recorded failure or silently restores fresh zero "
                       "state.",
           subcases={k: {kk: vv for kk, vv in v.items()
                         if kk not in ("stdout", "unit7")}
                     for k, v in seq.items()},
           n_subcases=len(seq),
           n_failed=len([1 for v in seq.values() if not v.get("ok")]),
           superseded_v3_behaviour_on_the_same_sequences=cmp3)

    # ================= T07 failure-latch persistence ==================
    latch = {}

    def latch_case(name, expect_code, mode, opt, prep):
        dd = jd("t07_" + name)
        os.makedirs(dd, exist_ok=True)
        prep(dd)
        rr = run_job(exe, mode, opt, dd)
        code = parse_fail_code(rr)
        u7 = rr["unit7"]
        # every later callback must keep the first code
        latch[name] = {
            "exit_code": rr["rc"], "first_code": code,
            "expect_code": expect_code,
            "ok": (rr["rc"] == XIT_EXIT and code == expect_code),
            "unit7_tail": [l for l in u7.splitlines() if "A6-" in l][-4:]}
        return latch[name]

    latch_case("missing_descriptor", 51, "fresh1", None,
               lambda dd: None)
    latch_case("descriptor_digest_mismatch", 64, "fresh1", None,
               lambda dd: write_contract(dd, "FRESH", "F", uel_sha=v4_sha,
                                         anchor=anchor,
                                         tamper=_flag("desc_sha_value",
                                                      "1" * 64)))
    latch_case("anchor_mismatch", 65, "fresh1", None,
               lambda dd: write_contract(dd, "FRESH", "F", uel_sha=v4_sha,
                                         anchor="9" * 64))
    latch_case("auth_digest_mismatch", 68, "fresh1", None,
               lambda dd: write_contract(dd, "FRESH", "F", uel_sha=v4_sha,
                                         anchor=anchor,
                                         tamper=_flag("auth_sha_value",
                                                      "2" * 64)))
    latch_case("restore_failure_latched", 32, "restart", "fail_then_lop0",
               lambda dd: (
                   open(os.path.join(dd, RECEIPT), "wb").write(b"x\n"),
                   open(os.path.join(dd, SNAP), "wb").write(b"y"),
                   restart_contract(dd)))
    latch_case("lop1_first", 71, "restart", "lop1first",
               lambda dd: restart_contract(dd))
    latch_case("lop2_first", 72, "restart", "lop2first",
               lambda dd: restart_contract(dd))
    latch_case("lop5_first", 74, "restart", "lop5first",
               lambda dd: restart_contract(dd))
    latch_case("restart_after_failure", 56, "restart", "lop0x2",
               lambda dd: (snap_pair(dd), restart_contract(dd)))
    latch_case("lop4_only_bad_pair", 32, "restart", "none",
               lambda dd: (
                   open(os.path.join(dd, RECEIPT), "wb").write(b"x\n"),
                   restart_contract(dd)))
    # static proof that IZERO_STATE / IAUTH_MODE never clear the latch
    src = open(V4_FOR, "rb").read().decode("latin-1")

    def body(name, nxt):
        i = src.find(name)
        j = src.find(nxt, i)
        return src[i:j]

    iz = body("      SUBROUTINE IZERO_STATE\n", "      SUBROUTINE PROBE_MARKER")
    ia = body("      SUBROUTINE IAUTH_MODE\n", "      SUBROUTINE IAUTH_SCAN")
    lat = ["RL_FAIL", "RL_ARMED", "RL_LOP4", "RL_MODEOK"]
    static = {
        "IZERO_STATE_assigns": {v: bool(re.search(v + r"\s*=", iz)) for v in lat},
        "IAUTH_MODE_assigns_fail_armed_only_in_fail_branches": {
            "RL_FAIL_assignments": len(re.findall(r"RL_FAIL\s*=", ia)),
            "RL_ARMED_assignments": len(re.findall(r"RL_ARMED\s*=", ia)),
            "prior_guard": "IF (RL_MODEOK .NE. 0) RETURN" in ia,
        },
        "common_blocks_never_reinitialised": (
            "BLOCK DATA" not in src and "DATA RL_FAIL" not in src),
        "latch_variables": lat,
    }
    ok7 = (all(v["ok"] for v in latch.values())
           and not any(static["IZERO_STATE_assigns"].values())
           and static["IAUTH_MODE_assigns_fail_armed_only_in_fail_branches"][
               "prior_guard"])
    R_.add("T07_failure_latch_persistence",
           "PASS" if ok7 else "FAIL",
           requirement="Proof that RL_FAIL, RL_ARMED, RL_LOP4 and RL_MODEOK "
                       "persist across every entry path, that the first "
                       "recorded failure code is never overwritten, that "
                       "IZERO_STATE and IAUTH_MODE never clear the latch, and "
                       "that the lifecycle COMMON is zero at process start.",
           subcases=latch, n_subcases=len(latch),
           n_failed=len([1 for v in latch.values() if not v["ok"]]),
           static_audit=static,
           entry_paths_covered=[
               "LOP=0 first (fresh / restart)", "LOP=4 first (restart)",
               "LOP=1 first", "LOP=2 first", "LOP=5 first",
               "missing descriptor", "descriptor digest mismatch",
               "anchor mismatch", "authorisation digest mismatch",
               "corrupt predecessor receipt", "restore failure then LOP=0",
               "repeated LOP=0"])

    # ================= T08 committed-state inventory ==================
    inv = {}
    raw = open(os.path.join(hold_dir, SNAP), "rb").read()
    recs = snap_records(raw)
    (mg, iver, nrec, maxidx, step, inc, mrk, nphysd, t1, t2,
     hjob) = struct.unpack(HDR_FMT, recs[0])
    eid = struct.unpack("<%di" % nrec, recs[7])
    etype = struct.unpack("<%di" % nrec, recs[8])
    cdig = struct.unpack("<%dq" % nrec, recs[9])
    dvals = struct.unpack("<%dd" % nrec, recs[2])
    Hv = struct.unpack("<%dd" % (4 * nrec), recs[1])
    ef = struct.unpack("<%dd" % nrec, recs[3])
    ee = struct.unpack("<%dd" % nrec, recs[4])
    pf = struct.unpack("<%dd" % nrec, recs[5])
    pe = struct.unpack("<%dd" % nrec, recs[6])
    import math
    finite = all(math.isfinite(x) for x in list(Hv) + list(dvals) + list(ef)
                 + list(ee) + list(pf) + list(pe))
    exp_bytes = 156 + 88 * nrec + 22 * mrk
    inv["snapshot"] = {
        "magic": mg.decode("ascii", "replace"), "version": iver,
        "nrec": nrec, "maxidx": maxidx, "step": step, "inc": inc,
        "marker_bytes": mrk, "nphys_declared": nphysd,
        "t_step": t1, "t_total": t2, "hold_job": hjob.decode("ascii").strip(),
        "bytes": len(raw), "bytes_expected": exp_bytes,
        "identity_record_exact_1_to_n": list(eid) == list(range(1, nrec + 1)),
        "type_masks": sorted(set(etype)),
        "type_mask_consistent": all(m in (3, 12) for m in etype),
        "mesh_digests_all_nonzero": all(c != 0 for c in cdig),
        "all_finite": finite,
        "H_nonnegative": all(x >= 0.0 for x in Hv),
        "d_bounds": all(-1e-12 <= x <= 1.0 + 1e-12 for x in dvals),
        "energy_nonnegative": all(x >= 0.0 for x in list(ef) + list(ee)
                                  + list(pf) + list(pe)),
        "digest_self_consistent": snap_digest(recs, nrec, step, inc, mrk,
                                              nphysd) == struct.unpack(
            TRL_FMT, recs[10])[2] & MASK,
    }
    inv["publication"] = {
        "receipt_present": os.path.exists(os.path.join(hold_dir, RECEIPT)),
        "receipt_sha256": sha256_file(os.path.join(hold_dir, RECEIPT)),
        "snapshot_sha256": hold_snap_sha,
    }
    # committed-vs-trial and rejected-increment evidence
    d1 = jd("t08_reject")
    write_contract(d1, "FRESH", "FRESHJ", uel_sha=v4_sha, anchor=anchor,
                   mesh_sha=MESH_SHA)
    rj = run_job(exe, "freshseq", "reject_energy", d1)
    d2 = jd("t08_reject_v3")
    write_contract(d2, "FRESH", "FRESHJ", uel_sha=v4_sha, anchor=anchor,
                   mesh_sha=MESH_SHA)
    write_v2(d2, "FRESH", "FRESHJ")
    rj3 = run_job(exe_v3, "freshseq", "reject_energy", d2)

    def snap_energy(p):
        rc = snap_records(open(p, "rb").read())
        nr = struct.unpack(HDR_FMT, rc[0])[2]
        ef = struct.unpack("<%dd" % nr, rc[3])
        ee = struct.unpack("<%dd" % nr, rc[4])
        return nr, ef, ee

    e_v4 = snap_energy(os.path.join(d1, SNAP)) if os.path.exists(
        os.path.join(d1, SNAP)) else None
    e_v3 = snap_energy(os.path.join(d2, SNAP)) if os.path.exists(
        os.path.join(d2, SNAP)) else None
    inc1 = re.search(r"REJECTED_E12\s+(\S+)", rj["stdout"])
    comm_inc1 = None
    for l in rj["stdout"].splitlines():
        p = l.split()
        if len(p) == 7 and p[0] == "COME" and p[1] == "fs_inc1" and p[2] == "6":
            comm_inc1 = float(p[3])
    inv["rejected_increment_energy_commit"] = {
        "scenario": "inc1 accepted (all elements) -> inc2 evaluated with "
                    "ascale=3 and REJECTED (no LOP=2) -> inc2 retried with "
                    "ascale=2 and ACCEPTED while element 12 (physical 6) is "
                    "not re-evaluated -> LOP=6 publishes",
        "rejected_inc2_E_FRAC_phys6": float(inc1.group(1)) if inc1 else None,
        "accepted_inc1_committed_E_FRAC_phys6": comm_inc1,
        "v4_published_E_FRAC_phys6": e_v4[1][5] if e_v4 else None,
        "v3_published_E_FRAC_phys6": e_v3[1][5] if e_v3 else None,
        "v4_published_matches_accepted_not_rejected": bool(
            e_v4 and comm_inc1 is not None
            and abs(e_v4[1][5] - comm_inc1) < 1e-18
            and inc1 and abs(e_v4[1][5] - float(inc1.group(1))) > 1e-12),
        "v3_published_is_rejected_value": bool(
            e_v3 and inc1 and abs(e_v3[1][5] - float(inc1.group(1))) < 1e-18),
    }
    inv["trial_state_reset_at_lop1"] = {
        "mechanism": "LOP=1 copies the committed image into the trial image "
                     "for d, H and the four energy arrays; LOP=2 commits.",
        "evidence": "rejected increment then accepted retry: the published "
                    "committed energy of the non-re-evaluated element equals "
                    "the last accepted commit, not the rejected value",
    }
    inv["c07_receiver_mesh"] = {
        "nphys_expected": 16335,
        "offline_model_nphys": NPHYS,
        "note": "NREC = RL_MAXIDX = 16335 applies to the present C07 receiver "
                "mesh (PHASE_QUAD 1..15938 / PHASE_TRI 15939..16335). A "
                "changed mesh requires a regenerated inventory and "
                "regenerated manifests; see "
                "A6_RC03_V4_COMMITTED_STATE_INVENTORY_AND_PROVENANCE.json",
    }
    ok8 = (inv["snapshot"]["identity_record_exact_1_to_n"]
           and inv["snapshot"]["type_mask_consistent"]
           and inv["snapshot"]["mesh_digests_all_nonzero"]
           and inv["snapshot"]["all_finite"]
           and inv["snapshot"]["H_nonnegative"]
           and inv["snapshot"]["energy_nonnegative"]
           and inv["snapshot"]["digest_self_consistent"]
           and inv["snapshot"]["bytes"] == inv["snapshot"]["bytes_expected"]
           and inv["rejected_increment_energy_commit"][
               "v4_published_matches_accepted_not_rejected"])
    R_.add("T08_committed_state_inventory_and_provenance",
           "PASS" if ok8 else "FAIL",
           requirement="ORCH51-A6-07: the published terminal checkpoint covers "
                       "every physical element exactly once, carries finite "
                       "admissible values and consistent type masks, and "
                       "contains no value produced by a rejected increment.",
           **inv)

    # ================= T09 publication and crash consistency ==========
    pub = {}
    pub["publication_sha_pair"] = {
        "snapshot_sha256": hold_snap_sha, "receipt_sha256": hold_rcpt_sha,
        "tmp_receipt_left": os.path.exists(os.path.join(hold_dir,
                                                        RECEIPT + ".tmp"))}

    def restart_case(name, prep, expect_code, pred_dir="SAME"):
        dd = jd("t09_" + name)
        os.makedirs(dd, exist_ok=True)
        for f in (SNAP, RECEIPT):
            open(os.path.join(dd, f), "wb").write(
                open(os.path.join(hold_dir, f), "rb").read())
        rcpt_edit(os.path.join(dd, RECEIPT), "dir", dd)
        rcpt_edit(os.path.join(dd, RECEIPT), "snapshot_path", dd + "/" + SNAP)
        prep(dd)
        # the descriptor always declares the byte hashes of the actual
        # (possibly damaged) files, so the failure is attributable
        restart_contract(dd, snapshot_sha256=sha256_file(
            os.path.join(dd, SNAP)) if os.path.exists(os.path.join(dd, SNAP))
            else "A" * 64,
            receipt_sha256=sha256_file(
                os.path.join(dd, RECEIPT)) if os.path.exists(
                    os.path.join(dd, RECEIPT)) else "B" * 64)
        rr = run_job(exe, "restart", "none", dd)
        code = parse_fail_code(rr)
        expect = expect_code if isinstance(expect_code, (set, tuple)) \
            else {expect_code}
        pub[name] = {"exit_code": rr["rc"], "observed_code": code,
                     "accept_codes": sorted(expect),
                     "ok": rr["rc"] == XIT_EXIT and code in expect,
                     "diagnostics": diagnostics(rr)[:5]}
        return pub[name]

    def _chop(dd, name, keep):
        q = os.path.join(dd, name)
        data = open(q, "rb").read()
        open(q, "wb").write(data[:keep(len(data))])

    def prep_snap_half(dd):
        _chop(dd, SNAP, lambda n: n // 2)

    def prep_snap_last(dd):
        _chop(dd, SNAP, lambda n: n - 1)

    def prep_rcpt_torn(dd):
        q = os.path.join(dd, RECEIPT)
        lines = open(q, "rb").read().split(b"\n")
        if lines and lines[-1] == b"":
            lines = lines[:-1]
        open(q, "wb").write(b"".join(x + b"\n" for x in lines[:-1]))

    def prep_rcpt_half(dd):
        _chop(dd, RECEIPT, lambda n: 120)

    def prep_rcpt_job(dd):
        rcpt_edit(os.path.join(dd, RECEIPT), "hold_job", "OTHERHOLD")

    def prep_rcpt_inc(dd):
        rcpt_edit(os.path.join(dd, RECEIPT), "inc", "99")

    def prep_drop_snap(dd):
        os.remove(os.path.join(dd, SNAP))

    def prep_drop_rcpt(dd):
        os.remove(os.path.join(dd, RECEIPT))

    restart_case("payload_truncated_half", prep_snap_half,
                 {12, 15, 16, 17, 18, 21, 26})
    restart_case("payload_truncated_last_byte", prep_snap_last,
                 {12, 18, 26, 27})
    restart_case("payload_missing_receipt_only", prep_drop_snap, 11)
    restart_case("receipt_torn_no_end", prep_rcpt_torn, 34)
    restart_case("receipt_truncated_half", prep_rcpt_half, 32)
    restart_case("receipt_stale_other_job", prep_rcpt_job, 35)
    restart_case("receipt_digest_tamper", prep_rcpt_inc, 40)
    restart_case("snapshot_missing_receipt_only", prep_drop_rcpt, 31)

    # mismatched pair: snapshot from hold, receipt from another publication
    def prep_mismatch(dd):
        os.remove(os.path.join(dd, RECEIPT))
        # a second, different but self-consistent publication
        d2 = jd("t09_alt_hold")
        write_contract(d2, "FRESH", "HOLDV4", uel_sha=v4_sha, anchor=anchor,
                       mesh_sha=MESH_SHA)
        run_job(exe, "fresh1", None, d2)
        open(os.path.join(dd, RECEIPT), "wb").write(
            open(os.path.join(d2, RECEIPT), "rb").read())
        rcpt_edit(os.path.join(dd, RECEIPT), "dir", dd)
        rcpt_edit(os.path.join(dd, RECEIPT), "snapshot_path", dd + "/" + SNAP)

    restart_case("pair_mismatch_different_hold", prep_mismatch, 37)

    # a leftover .tmp receipt is not a publication token
    dd = jd("t09_tmp_only")
    os.makedirs(dd, exist_ok=True)
    open(os.path.join(dd, RECEIPT + ".tmp"), "wb").write(
        open(os.path.join(hold_dir, RECEIPT), "rb").read())
    open(os.path.join(dd, SNAP), "wb").write(
        open(os.path.join(hold_dir, SNAP), "rb").read())
    restart_contract(dd, snapshot_sha256=sha256_file(
        os.path.join(dd, SNAP)), receipt_sha256=sha256_file(
            os.path.join(dd, RECEIPT + ".tmp")))
    rr = run_job(exe, "restart", "none", dd)
    pub["tmp_receipt_is_not_a_token"] = {
        "exit_code": rr["rc"], "observed_code": parse_fail_code(rr),
        "expect_code": 31, "ok": rr["rc"] == XIT_EXIT
        and parse_fail_code(rr) == 31}

    # publication refused when a receipt is already present (defence in depth)
    pub["receipt_present_at_publication_time"] = {
        "code": 57, "reachable_dynamically": False,
        "note": "a FRESH job refuses at LOP=0 (code 52) before it can reach "
                "the writer, so IWRITE_SNAPSHOT code 57 is a defence-in-depth "
                "check against a concurrent writer; covered by static audit "
                "only (DECLARED, not a passed test)"}
    ok9 = all(v.get("ok", True) for v in pub.values())
    R_.add("T09_snapshot_receipt_publication_and_crash_consistency",
           "PASS" if ok9 else "FAIL",
           requirement="ORCH51-A6-06: no incomplete, torn, stale, mismatched or "
                       "partially published snapshot or receipt is accepted as "
                       "the terminal committed-state checkpoint.",
           subcases=pub, n_subcases=len(pub))

    # ================= T10 equivalence and rollback ===================
    def comm_lines(out):
        return [l.strip() for l in out.splitlines()
                if l.strip().startswith("COMM ")
                or l.strip().startswith("COMP ")]

    def run_fresh_pair(drv, opt=None):
        da = jd("t10_v4_%s_%s" % (drv, opt or "plain"))
        db = jd("t10_frozen_%s_%s" % (drv, opt or "plain"))
        write_contract(da, "FRESH", "FRESHJ", uel_sha=v4_sha, anchor=anchor,
                       mesh_sha=MESH_SHA)
        # the frozen baseline does not read the descriptor
        ra = run_job(exe, drv, opt, da)
        rb = run_job(exe_frozen, drv, opt, db)
        return ra, rb, da, db

    eq = {}
    for drv in ("fresh1", "fresh2", "fresh2cb"):
        ra, rb, da, db = run_fresh_pair(drv)
        ea = eq_block(ra["stdout"], "fresh")
        eb = eq_block(rb["stdout"], "fresh")
        eq[drv] = {
            "v4_exit": ra["rc"], "frozen_exit": rb["rc"],
            "eq_lines_v4": len(ea), "eq_lines_frozen": len(eb),
            "identical": ea == eb and len(ea) > 0,
            "committed_state_identical": comm_lines(
                ra["stdout"]) == comm_lines(rb["stdout"]),
            "committed_lines_compared": len(comm_lines(ra["stdout"])),
        }
    # published snapshot of the V4 fresh2 run must equal the V3 run
    d4 = jd("t10_snap_v4")
    d3 = jd("t10_snap_v3")
    write_contract(d4, "FRESH", "HOLDV4", uel_sha=v4_sha, anchor=anchor,
                   mesh_sha=MESH_SHA)
    write_v2(d3, "FRESH", "HOLDV4")
    r4 = run_job(exe, "fresh2", None, d4)
    r3 = run_job(exe_v3, "fresh2", None, d3)
    eq["published_snapshot_v4_equals_v3"] = {
        "v4_rc": r4["rc"], "v3_rc": r3["rc"],
        "v4_snapshot_sha256": sha256_file(os.path.join(d4, SNAP)),
        "v3_snapshot_sha256": sha256_file(os.path.join(d3, SNAP)),
        "identical": sha256_file(os.path.join(d4, SNAP))
        == sha256_file(os.path.join(d3, SNAP))}
    # rollback: rejected increment must leave the committed image untouched
    rb_ = rj  # reject_energy run of T08
    com_rej = {}
    for tag in ("fs_inc1", "fs_rejected", "fs_inc2"):
        com_rej[tag] = [l.strip().replace(tag, "T")
                        for l in rb_["stdout"].splitlines()
                        if l.strip().startswith("COMM " + tag)
                        or l.strip().startswith("COMP " + tag)]
    eq["rejected_increment_rollback"] = {
        "committed_at_inc1_equals_committed_at_rejected": (
            com_rej["fs_inc1"] == com_rej["fs_rejected"]),
        "committed_changed_after_accepted_inc2": (
            com_rej["fs_inc1"] != com_rej["fs_inc2"]),
        "note": "LOP=2 is the only commit event; the rejected increment never "
                "calls LOP=2 so the committed image is unchanged"}
    # poison test: the published snapshot must be independent of the trial image
    dp = jd("t10_poison")
    write_contract(dp, "FRESH", "HOLDV4", uel_sha=v4_sha, anchor=anchor,
                   mesh_sha=MESH_SHA)
    rp = run_job(exe, "fresh2", "poison", dp)
    eq["snapshot_uses_committed_not_trial"] = {
        "exit": rp["rc"],
        "poisoned_snapshot_sha256": sha256_file(os.path.join(dp, SNAP)),
        "clean_snapshot_sha256": hold_snap_sha,
        "identical_to_clean": sha256_file(os.path.join(dp, SNAP)) == hold_snap_sha,
        "caveat": "the clean reference is the fresh2 publication of T04 "
                  "(same driver sequence)"
        if True else ""}
    ok10 = (all(eq[k]["identical"] for k in ("fresh1", "fresh2", "fresh2cb"))
            and eq["published_snapshot_v4_equals_v3"]["identical"]
            and eq["rejected_increment_rollback"][
                "committed_at_inc1_equals_committed_at_rejected"]
            and eq["rejected_increment_rollback"][
                "committed_changed_after_accepted_inc2"])
    R_.add("T10_equivalence_and_rollback_regression",
           "PASS" if ok10 else "FAIL",
           requirement="Bitwise preservation of the frozen constitutive "
                       "response (quad and tri, nonzero SVARS transfer, "
                       "evolving history, accepted increments, rejected "
                       "increment rollback) and equality of the published "
                       "terminal snapshot with the accepted V3 publication.",
           subcases=eq)

    # ================= T11 round-trip restoration =====================
    dd = jd("t11_roundtrip")
    os.makedirs(dd, exist_ok=True)
    for f in (SNAP, RECEIPT):
        open(os.path.join(dd, f), "wb").write(
            open(os.path.join(hold_dir, f), "rb").read())
    rcpt_edit(os.path.join(dd, RECEIPT), "dir", dd)
    rcpt_edit(os.path.join(dd, RECEIPT), "snapshot_path", dd + "/" + SNAP)
    restart_contract(dd)
    rr = run_job(exe, "restart", "none", dd)
    r4 = parse_rlc(rr["stdout"], "after_lop4")
    s2 = parse_rlc(rr["stdout"], "after_step2")
    ok11 = (rr["rc"] == 0 and r4 and r4["stage"] == 2 and r4["fail"] == 0
            and r4["nrec"] == NPHYS and s2 and s2["fail"] == 0)
    R_.add("T11_restoration_roundtrip", "PASS" if ok11 else "FAIL",
           requirement="A pair published by the V4 source restores bit-exactly "
                       "through the full v3 contract and evaluates the first "
                       "restarted increment without a lifecycle failure.",
           exit_code=rr["rc"], after_lop4=r4, after_step2=s2,
           restored_committed_state=lines_matching(rr["stdout"],
                                                   "COMM after_lop4")[:6],
           restored_digest=parse_rlc(rr["stdout"], "after_lop4"),
           diagnostics=diagnostics(rr)[:8])

    # ================= T12 in-process gate unchanged ==================
    gate = {}
    for case_ in ("strict", "e_decrease"):
        ddg = jd("t12_gate_" + case_)
        write_contract(ddg, "FRESH", "GATEJ", uel_sha=v4_sha, anchor=anchor,
                       mesh_sha=MESH_SHA)
        rg = run_job(exe_gate, "gate", case_, ddg)
        gate[case_] = {"exit_code": rg["rc"],
                       "gate_result": lines_matching(rg["stdout"], "GATE_RESULT")}
    ok12 = all(v["exit_code"] in (0, XIT_EXIT) and v["gate_result"]
               for v in gate.values())
    R_.add("T12_hold_gate_candidate_unchanged", "PASS" if ok12 else "FAIL",
           requirement="The unchanged hold-gate candidate still links and runs "
                       "against the V4 driver; the V4 change set does not "
                       "reach the gate candidate.",
           subcases=gate)

    # ================= T13 boundary declaration =======================
    R_.add("T13_offline_boundary_declaration", "DECLARED",
           requirement="Everything in this matrix is a SYNTHETIC source-level "
                       "test. No Abaqus solver, no PBS, no staging, no "
                       "deployment, 0 solver runs.",
           declared=[
               "no native Abaqus run was performed",
               "the descriptor uel_sha256 field (the exact .for sha256) is "
               "CONTROLLER-ENFORCED; the UEL enforces uel_anchor_sha256, a "
               "content hash of the compiled source",
               "the deck_sha256 / mesh_sha256 / pred_reservation / campaign / "
               "operation fields are CONTROLLER-ENFORCED identities; the UEL "
               "cross-checks them between the descriptor and the attempt "
               "authorisation only",
               "a fully self-consistent forged descriptor+authorisation bundle "
               "would satisfy the UEL consistency checks: authorisation is a "
               "controller property (authenticated execution receipt, "
               "once-only launch accounting, directory control), not a "
               "cryptographic signature inside the UEL",
               "IWRITE_SNAPSHOT code 57 (receipt already present at "
               "publication time) is a defence-in-depth check that a "
               "single-process offline test cannot reach",
               "the offline model has 6 physical elements; the C07 scale "
               "16335 is bound in the manifests and the inventory record, not "
               "exercised here",
           ],
           pbs_consumed=0, solver_runs=0)

    write_results(R_, os.path.join(PKG, "A6_V4",
                                   "A6_OFFLINE_TEST_RESULTS_V4_RC03.json"))
    print("work", work)


# ----------------------------------------------------------------------
# small tamper helpers used by T05
# ----------------------------------------------------------------------
def _flag(key, value=True):
    def f(st):
        st["flags"][key] = value
    return f


def _auth_override(**kw):
    """Mutate ONLY the attempt-authorisation file; the descriptor keeps its
    declared values, and the descriptor's auth_sha256 is repaired so that the
    failure surfaces at the authorisation BINDING check (code 69)."""
    def f(st):
        c = dict(st["c"])
        st["desc"] = _desc_lines(c)
        c2 = dict(c)
        c2.update(kw)
        st["auth"] = _auth_lines(c2)
    return f


def _auth_drop_last():
    def f(st):
        c = dict(st["c"])
        st["desc"] = _desc_lines(c)
        out = _auth_lines(c)
        st["auth"] = out[:-1]
    return f


if __name__ == "__main__":
    main()
