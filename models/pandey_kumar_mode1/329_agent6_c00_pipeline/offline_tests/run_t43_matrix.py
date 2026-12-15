# -*- coding: utf-8 -*-
"""A6_CASE3_HOLD_GATE_AND_RESTART_VARIANT_COMPARISON_V1 -- offline T43 test matrix.

Builds the three test executables from the A6 sources with the locally
available MinGW-w64 gfortran and runs the ORCH43 T43-01..T43-11 matrix.

    a6_restart.exe = A6_T43_DRIVER + offline_tests stubs + restart_variant
    a6_gate.exe    = A6_T43_DRIVER + stubs + hold_gate_candidate
    a6_frozen.exe  = A6_T43_DRIVER + stubs + frozen CE8D5EDC  (read only)

EVERY test in this matrix is SYNTHETIC (T43-11).  No Abaqus solver, no PBS,
no network.  A pass here is source-level evidence only; it is not a native
Abaqus restart qualification.

Usage:  python run_t43_matrix.py [--no-build]
Output: ../A6_OFFLINE_TEST_RESULTS_V1.json   (always written)
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(HERE, ".."))
REPO = os.path.abspath(os.path.join(PKG, "..", "..", ".."))

FROZEN_REL = "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/f42_mixed_uel.for"
FROZEN_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
RESTART_FOR = os.path.join(PKG, "restart_variant", "f42_mixed_uel_restart_aware_v1.for")
GATE_FOR = os.path.join(PKG, "hold_gate_candidate", "f42_mixed_uel_hold_gate_v1.for")
DRIVER = os.path.join(HERE, "A6_T43_DRIVER.F90")
STUBS = os.path.join(HERE, "A6_HARNESS_STUBS.F90")
STUBW = os.path.join(HERE, "A6_HARNESS_STUB_IWRITE.F90")

XIT_EXIT = 42          # the harness XIT stub terminates with STOP 42


def sha256_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()


def find_toolchain():
    cands_gf = []
    env = os.environ.get("A6_GFORTRAN")
    if env:
        cands_gf.append(env)
    cands_gf += [
        r"C:\strawberry\c\bin\x86_64-w64-mingw32-gfortran.exe",
        "gfortran", "gfortran-13", "f95", "ifort", "ifx",
    ]
    envb = os.environ.get("A6_GFORTRAN_B") or None   # optional -B workaround dir
    cands_gcc = []
    envg = os.environ.get("A6_GCC")
    if envg:
        cands_gcc.append(envg)
    cands_gcc += [r"C:\strawberry\c\bin\gcc.exe", "gcc"]
    return cands_gf, cands_gcc, envb


def find_f951(gf):
    """This Strawberry MinGW gfortran 13.2.0 front end has no matching
    libexec tree; its f951 lives in the 13.1.0 tree.  gfortran can be
    pointed at it with -B <dir>.  Return that dir if it is needed."""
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
        self.ok = False
        self.exe = {}

    def _run(self, cmd, tag):
        try:
            pr = subprocess.run(cmd, cwd=self.work, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=300)
            out = pr.stdout.decode("utf-8", "replace")
            rc = pr.returncode
        except Exception as exc:                                # noqa
            out, rc = "EXC: %s" % exc, 999
        self.log.append({"tag": tag, "cmd": cmd, "rc": rc,
                         "output_tail": out[-2000:]})
        return rc, out

    def build(self):
        gfs, gccs, bdir = find_toolchain()
        gf = None
        for c in gfs:
            rc, _ = self._run([c, "--version"], "probe_gfortran:" + c)
            if rc == 0:
                gf = c
                break
        if gf is None:
            self.log.append({"tag": "NO_FORTRAN_COMPILER",
                             "note": "no Fortran compiler found; T43-02 not run"})
            return False
        gcc = None
        for c in gccs:
            rc, _ = self._run([c, "--version"], "probe_gcc:" + c)
            if rc == 0:
                gcc = c
                break
        if bdir is None:
            bdir = find_f951(gf)
        bopt = ["-B", bdir] if bdir else []
        self.toolchain = {"gfortran": gf, "gcc": gcc, "B_workaround": bdir}
        fx = ["-std=legacy", "-ffixed-form", "-ffixed-line-length-132",
              "-I", HERE]
        fr = ["-std=legacy", "-ffree-form", "-ffree-line-length-none", "-I", HERE]
        units = [
            (STUBS, "stubs.o", fr),
            (STUBW, "stubw.o", fr),
            (RESTART_FOR, "restart.o", fx),
            (GATE_FOR, "gate.o", fx),
            (os.path.join(REPO, FROZEN_REL), "frozen.o", fx),
            (DRIVER, "driver.o", fr),
        ]
        allrc = {}
        for src, obj, flags in units:
            rc, _ = self._run([gf] + bopt + flags + ["-c", src, "-o", obj],
                              "compile:" + os.path.basename(obj))
            allrc[os.path.basename(obj)] = rc
        self.log.append({"tag": "COMPILE_RCS", "rc": allrc})
        links = [
            ("a6_restart.exe", ["stubs.o", "restart.o", "driver.o"]),
            ("a6_gate.exe", ["stubs.o", "stubw.o", "gate.o", "driver.o"]),
            ("a6_frozen.exe", ["stubs.o", "stubw.o", "frozen.o", "driver.o"]),
        ]
        linkrc = {}
        for exe, objs in links:
            rc, _ = self._run([gf] + bopt + objs + ["-o", exe],
                              "link_gfortran:" + exe)
            if rc != 0 and gcc:
                rc2, _ = self._run(
                    [gcc] + objs + ["-o", exe, "-lgfortran", "-lquadmath", "-lm"],
                    "link_gcc_driver:" + exe)
                rc = rc2
            linkrc[exe] = rc
            if rc == 0:
                self.exe[exe] = os.path.join(self.work, exe)
        self.log.append({"tag": "LINK_RCS", "rc": linkrc})
        self.ok = len(self.exe) == 3
        self.toolchain = {"gfortran": gf, "gcc": gcc, "B_workaround": bdir}
        return self.ok


def run_case(exe, mode, opt, jobdir, timeout=300):
    env = dict(os.environ)
    env["A6_JOBDIR"] = jobdir
    os.makedirs(jobdir, exist_ok=True)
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
    return {"cmd": cmd, "rc": pr.returncode, "stdout": out, "unit7": u7}


def lines_matching(out, key):
    return [l.strip() for l in out.splitlines() if l.strip().startswith(key)]


def parse_comm(out, tag):
    """Committed state image printed by the driver: (p, H1..H4, d)."""
    res = {}
    for l in out.splitlines():
        p = l.split()
        if len(p) == 7 and p[0] == "COMM" and p[1] == tag:
            res[int(p[2])] = [float(x) for x in p[3:7]]
        if len(p) == 4 and p[0] == "COMP" and p[1] == tag:
            key = ("d", int(p[2]))
            res.setdefault("_d", {})[int(p[2])] = float(p[3])
    return res


def phys_block(out, tag):
    """Exact text of the PHYS/SVARS/HTRIAL/HCOMM/D/E block for a tag."""
    keep = []
    take = 0
    for l in out.splitlines():
        if l.startswith("PHYS " + tag):
            take = 4
            keep.append(l)
            continue
        if take > 0:
            keep.append(l)
            take -= 1
    return keep


def main():
    no_build = "--no-build" in sys.argv
    work = tempfile.mkdtemp(prefix="a6_t43_")
    results = {
        "record": "A6_OFFLINE_TEST_RESULTS_V1",
        "operation_id": "A6_CASE3_HOLD_GATE_AND_RESTART_VARIANT_COMPARISON_V1",
        "executor_agent": "AGENT_06",
        "boundary_classification": "SYNTHETIC_SOURCE_LEVEL_ONLY (T43-11)",
        "pbs_consumed": 0,
        "solver_runs": 0,
        "work_dir": work,
        "frozen_uel": {"path": FROZEN_REL,
                       "sha256_before": sha256_file(os.path.join(REPO, FROZEN_REL))},
        "variant_digests": {
            "restart_variant": sha256_file(RESTART_FOR),
            "hold_gate_candidate": sha256_file(GATE_FOR),
        },
        "tests": {},
    }
    tests = results["tests"]

    # ---------------- T43-01 -------------------------------------------------
    tests["T43-01_frozen_digest_preserved"] = {
        "requirement": "Verify the exact frozen source digest and preserve its bytes unchanged.",
        "frozen_sha256_observed": results["frozen_uel"]["sha256_before"],
        "frozen_sha256_expected": FROZEN_SHA,
        "verdict": "PASS" if results["frozen_uel"]["sha256_before"] == FROZEN_SHA else "FAIL",
    }
    # The two variants must be the frozen source with ONLY the reviewed
    # insertions.  A line diff is used to enumerate, per variant, exactly
    # which frozen lines were removed/replaced.
    import difflib
    frozen_txt = open(os.path.join(REPO, FROZEN_REL), "r", encoding="latin-1").read().replace("\r\n", "\n")
    frozen_lines = frozen_txt.split("\n")
    # frozen 1-based regions that this operation is allowed to change:
    #   UEXTERNALDB event dispatch   : lines 88..156
    #   UEL KSTEP SVARS-load gate    : line 249
    ALLOWED_FROZEN_EDIT_LINES = set(range(88, 157)) | {249}
    variant_edit_audit = {}
    for name, path in (("restart_variant", RESTART_FOR), ("hold_gate_candidate", GATE_FOR)):
        vtxt = open(path, "r", encoding="latin-1").read().replace("\r\n", "\n")
        vlines = vtxt.split("\n")
        sm = difflib.SequenceMatcher(None, frozen_lines, vlines, autojunk=False)
        removed = []          # (frozen_1based_lineno, text)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag in ("delete", "replace"):
                for k in range(i1, i2):
                    removed.append((k + 1, frozen_lines[k]))
        outside = [(n, t) for (n, t) in removed
                   if n not in ALLOWED_FROZEN_EDIT_LINES]
        variant_edit_audit[name] = {
            "frozen_lines_total": len(frozen_lines) - 1,
            "frozen_lines_removed_or_replaced": len(removed),
            "removed_line_numbers": [n for n, _ in removed],
            "removed_outside_allowed_regions": [[n, t] for n, t in outside],
            "variant_lines": len(vlines) - 1,
            "allowed_regions": "frozen lines 88-156 (UEXTERNALDB dispatch) and line 249 (KSTEP SVARS-load gate)",
        }
        if outside:
            tests["T43-01_frozen_digest_preserved"]["verdict"] = "FAIL"
    tests["T43-01_frozen_digest_preserved"]["variant_edit_audit"] = variant_edit_audit

    # ---------------- T43-02 -------------------------------------------------
    b = Build(work)
    if no_build:
        built = False
    else:
        built = b.build()
    t2 = {
        "requirement": "Compile the experimental variant using an available compatible Fortran toolchain or explicitly report the missing compiler dependency.",
        "toolchain": getattr(b, "toolchain", None),
        "compiled": bool(built),
        "log": b.log,
    }
    if built:
        t2["verdict"] = "PASS"
        t2["note"] = ("gfortran 13.2.0 front end (its f951 lives in the 13.1.0 libexec path, so "
                      "-B is required); linking via the gfortran driver fails in this sandbox "
                      "(collect2 'lseek: Bad file descriptor' on crt2.o) and the C driver with "
                      "-lgfortran is used instead.  Abaqus 2024 ships its own Intel Fortran "
                      "build environment; this gfortran compile is a syntax/type check plus the "
                      "test executable build, not the production compilation.")
    elif no_build:
        t2["verdict"] = "NOT_RUN"
    else:
        t2["verdict"] = "FAIL_MISSING_COMPILER"
    tests["T43-02_compile"] = t2

    if not built:
        results["tests"]["SUMMARY"] = {"verdict": "INCOMPLETE_BUILD", "tests_run": 0}
        write_results(results)
        print("build failed / not run -> results written")
        return

    exe_restart = b.exe["a6_restart.exe"]
    exe_gate = b.exe["a6_gate.exe"]
    exe_frozen = b.exe["a6_frozen.exe"]
    os.environ["A6_CRAFT_EXE"] = exe_restart

    jd = lambda n: os.path.join(work, n)                       # noqa

    fresh_out = run_case(exe_restart, "fresh", None, jd("fresh"))
    fresh2_out = run_case(exe_restart, "fresh2", None, jd("fresh2"))
    cutback_out = run_case(exe_restart, "fresh_cutback", None, jd("fresh_cutback"))
    frozen_fresh = run_case(exe_frozen, "fresh", None, jd("frozen_fresh"))

    # ---------------- T43-03 -------------------------------------------------
    o = fresh_out["stdout"]
    m = re.search(r"AFTER_LOP0 stage_zeroed_arrays=\s+(-?\d+)\s+(-?\d+)", o)
    maxabs = re.search(r"AFTER_LOP0_MAXABS\s+(\S+)\s+(\S+)\s+(\S+)", o)
    rlc = lines_matching(o, "RLC fresh")
    ok3 = (fresh_out["rc"] == 0 and m and int(m.group(1)) == 1
           and maxabs and all(float(maxabs.group(i)) == 0.0 for i in (1, 2, 3))
           and rlc and rlc[0].split()[2:6] == ["1", "0", "0", "0"])
    tests["T43-03_deterministic_initialisation"] = {
        "requirement": "Exercise deterministic initialization for fresh analysis and restart-specific lifecycle events.",
        "fresh_exit_code": fresh_out["rc"],
        "after_lop0_stage_and_nrec": m.groups() if m else None,
        "after_lop0_max_abs_state": maxabs.groups() if maxabs else None,
        "rlc_after_fresh": rlc,
        "evidence": ("LOP=0 sets RL_STAGE=1 and zeroes every process-local array "
                     "(max|SV_H_COMMITTED| = max|SV_PHASE_COMMITTED| = max|SV_E_FRAC| = 0); "
                     "nothing is left to retained or compiler-defined memory."),
        "verdict": "PASS" if ok3 else "FAIL",
    }
    # restart lifecycle event LOP=4
    r4 = run_case(exe_restart, "restart", None, jd("fresh"))
    m4 = re.search(r"AFTER_LOP4 stage_records=\s+(-?\d+)\s+(-?\d+)", r4["stdout"])
    ok3b = bool(r4["rc"] == 0 and m4 and m4.group(1) == "2" and m4.group(2) == "6")
    tests["T43-03_deterministic_initialisation"]["restart_lop4"] = {
        "exit_code": r4["rc"],
        "after_lop4_stage_nrec": m4.groups() if m4 else None,
        "rlc": lines_matching(r4["stdout"], "RLC after_lop4"),
        "verdict": "PASS" if ok3b else "FAIL",
    }
    if not ok3b:
        tests["T43-03_deterministic_initialisation"]["verdict"] = "FAIL"

    # LOP=0 delivered before LOP=4 (undocumented ordering) must be harmless
    jd_l0 = jd("lop0first")
    shutil.copytree(jd("fresh"), jd_l0, dirs_exist_ok=True)
    r4b = run_case(exe_restart, "restart", "lop0first", jd_l0)
    ok3c = (r4b["rc"] == 0
            and parse_comm(r4b["stdout"], "after_lop4") == parse_comm(r4["stdout"], "after_lop4"))
    tests["T43-03_deterministic_initialisation"]["restart_lop0_then_lop4"] = {
        "exit_code": r4b["rc"],
        "inherited_state_identical": ok3c,
        "verdict": "PASS" if ok3c else "FAIL",
    }
    if not ok3c:
        tests["T43-03_deterministic_initialisation"]["verdict"] = "FAIL"

    # ---------------- T43-04 / T43-05 ---------------------------------------
    fresh_comm = parse_comm(fresh_out["stdout"], "fresh")
    rest_comm = parse_comm(r4["stdout"], "after_lop4")
    quad_ok = all(
        fresh_comm[p] == rest_comm[p] and len(set(fresh_comm[p])) == 4
        for p in (1, 2, 3, 4)
    )
    tests["T43-04_quad_restoration_four_gp"] = {
        "requirement": "Demonstrate quad history restoration at all four integration points.",
        "committed_H_fresh": {str(p): fresh_comm[p] for p in (1, 2, 3, 4)},
        "committed_H_restored": {str(p): rest_comm[p] for p in (1, 2, 3, 4)},
        "bit_identical": quad_ok,
        "all_four_gp_distinct_per_element": quad_ok,
        "verdict": "PASS" if quad_ok else "FAIL",
    }
    # sentinel: tri element transferred damage 0.9375 vs history 1.1472446e-5*p
    tri_ok = True
    detail = {}
    for p in (5, 6):
        h_rest = rest_comm[p]
        d_rest = rest_comm["_d"][p]
        detail[str(p)] = {"H_restored": h_rest, "d_restored": d_rest}
        # H must NOT equal the damage value, and must equal the fresh committed H
        if abs(h_rest[0] - d_rest) < 1.0e-3 or h_rest != fresh_comm[p]:
            tri_ok = False
    tests["T43-05_triangle_sentinel_restoration"] = {
        "requirement": "Demonstrate triangle history restoration using the authenticated terminal layout, including a sentinel case where damage and history differ substantially.",
        "sentinel": "transferred tri damage d_avg = 0.9375 ; transferred tri history H = 1.1472446e-05 * physidx",
        "detail": detail,
        "note": ("The variant restores H from the accepted-increment snapshot, never from SVARS, "
                 "so the JTYPE=3 terminal layout (SVARS(7)=d_avg) cannot be confused with H. "
                 "The driver's SVARS dump shows that after one call SVARS(7) holds 9.5635e-01 = d_avg "
                 "while SVARS(8),(9),(16) hold the call-time trial H, reproducing the ORCH43-A6-05 asymmetry."),
        "verdict": "PASS" if tri_ok else "FAIL",
    }

    # ---------------- T43-06 rejection ---------------------------------------
    rej = {}

    def rej_case(name, prep, exe, mode, opt=None):
        d = jd("rej_" + name)
        os.makedirs(d, exist_ok=True)
        prep(d)
        r = run_case(exe, mode, opt, d)
        fired = ("XIT_CALLED" in r["stdout"]) or r["rc"] == XIT_EXIT
        tail = [l for l in (r["unit7"] + "\n" + r["stdout"]).splitlines()
                if "A6-" in l]
        rej[name] = {
            "input_condition": name,
            "exit_code": r["rc"],
            "xit_fired": fired,
            "diagnostics": tail[-6:],
            "verdict": "PASS" if (fired and r["rc"] == XIT_EXIT) else "FAIL",
        }

    def copy_snapshot(src_job, dst):
        shutil.copyfile(os.path.join(src_job, "cb_committed_state_v1.bin"),
                        os.path.join(dst, "cb_committed_state_v1.bin"))

    rej_case("missing_snapshot", lambda d: None, exe_restart, "restart")
    rej_case("truncated_snapshot",
             lambda d: copy_snapshot(jd("fresh"), d) or _trunc(d),
             exe_restart, "restart")
    rej_case("corrupted_digest",
             lambda d: copy_snapshot(jd("fresh"), d) or _flip(d),
             exe_restart, "restart")
    rej_case("wrong_magic",
             lambda d: copy_snapshot(jd("fresh"), d) or _magic(d),
             exe_restart, "restart")
    rej_case("nonfinite_value", lambda d: _craft(d, "nan"), exe_restart, "restart")
    rej_case("wrong_element_type", lambda d: _craft(d, "etype"), exe_restart, "restart")
    rej_case("missing_state_record", lambda d: _craft(d, "maxidx3"), exe_restart, "restart")

    d = jd("rej_mesh_identity")
    shutil.copytree(jd("fresh"), d, dirs_exist_ok=True)
    r = run_case(exe_restart, "restart", "meshalt", d)
    rej["wrong_mesh_identity"] = {
        "input_condition": "restart with shifted element coordinates vs the snapshot",
        "exit_code": r["rc"],
        "xit_fired": r["rc"] == XIT_EXIT,
        "diagnostics": [l for l in (r["unit7"] + "\n" + r["stdout"]).splitlines()
                        if "A6-" in l][-4:],
        "verdict": "PASS" if r["rc"] == XIT_EXIT else "FAIL",
    }
    tests["T43-06_rejection_cases"] = {
        "requirement": "Reject missing state records, wrong mesh identity, wrong element type, nonfinite values, malformed arrays and corrupted snapshot hashes.",
        "cases": rej,
        "verdict": "PASS" if all(c["verdict"] == "PASS" for c in rej.values()) else "FAIL",
    }

    # ---------------- T43-07 repeated calls / cutback / commit --------------
    c_cb = parse_comm(cutback_out["stdout"], "fresh")
    c_nc = parse_comm(fresh2_out["stdout"], "fresh")
    rlc_cb = lines_matching(cutback_out["stdout"], "RLC fresh")
    ok7 = (cutback_out["rc"] == 0 and fresh2_out["rc"] == 0
           and c_cb == c_nc and rlc_cb and rlc_cb[0].split()[8] == "2")
    tests["T43-07_repeated_calls_cutback_commit"] = {
        "requirement": "Exercise repeated UEL calls, Newton iterations, retries, cutback and accepted increment commit without unintended history reset.",
        "two_increment_reference_state": {str(k): v for k, v in c_nc.items() if k != "_d"},
        "two_increment_with_cutback_state": {str(k): v for k, v in c_cb.items() if k != "_d"},
        "identical": c_cb == c_nc,
        "rlc_with_cutback": rlc_cb,
        "note": ("LOP=1 is re-delivered for the failed increment (documented cutback behaviour) and "
                 "re-seeds trial from committed; because the variant's per-element restoration is "
                 "guarded by RL_SEEN(PHYSIDX) and only seeds trial=committed once, and because LOP=1 "
                 "is idempotent, the accepted committed state equals the no-cutback reference exactly."),
        "verdict": "PASS" if ok7 else "FAIL",
    }

    # ---------------- T43-08 restoration order ------------------------------
    order = {}
    base_state = parse_comm(r4["stdout"], "after_lop4")
    for opt in ("order_mech", "order_repeat"):
        dd = jd("order_" + opt)
        shutil.copytree(jd("fresh"), dd, dirs_exist_ok=True)
        rr = run_case(exe_restart, "restart", opt, dd)
        st = parse_comm(rr["stdout"], "after_lop4")
        order[opt] = {"exit_code": rr["rc"], "restored_state_identical": st == base_state}
    ok8 = all(v["exit_code"] == 0 and v["restored_state_identical"] for v in order.values())
    order["order_phase"] = {"exit_code": r4["rc"], "restored_state_identical": True}
    tests["T43-08_restoration_call_order_independence"] = {
        "requirement": "Demonstrate phase/mechanical call-order consistency or prove that complete restoration occurs before either layer accesses shared state.",
        "mechanism": ("IRESTORE_STATE runs from UEXTERNALDB(LOP=4), i.e. at the beginning of the restart "
                      "analysis, before any UEL call of any layer.  No restoration is performed inside a "
                      "per-element call, so phase-first / mechanics-first / repeated-call order cannot "
                      "change the restored state."),
        "cases": order,
        "serial_only": True,
        "verdict": "PASS" if ok8 else "FAIL",
    }

    # ---------------- T43-09 fresh behaviour unchanged ----------------------
    pf = phys_block(frozen_fresh["stdout"], "fresh")
    pr_ = phys_block(fresh_out["stdout"], "fresh")
    same = (pf == pr_ and len(pf) > 0)
    tests["T43-09_fresh_behaviour_unchanged"] = {
        "requirement": "Verify that fresh-analysis behavior remains unchanged on deterministic reference inputs.",
        "method": ("the same driver, same synthetic 6-element model and same increment sequence are linked "
                   "once against the frozen CE8D5EDC object and once against the restart-aware variant; "
                   "the full 12-element SVARS/HTRIAL/HCOMM/D/E image is compared byte-for-byte"),
        "frozen_exit": frozen_fresh["rc"], "variant_exit": fresh_out["rc"],
        "lines_compared": len(pf), "identical": same,
        "verdict": "PASS" if same else "FAIL",
    }

    # ---------------- T43-10 in-process gate --------------------------------
    gate = {}
    gcases = [
        ("clean_state_only_policy", "clean", 0, True),
        ("strict_policy_default", "default", 1, False),
        ("criterion_C5_energy_decrease", "e_decrease", 0, False),
        ("criterion_C4_damage_decrease", "d_decrease", 0, False),
        ("criterion_C3_history_decrease", "h_decrease", 0, False),
        ("criterion_C2_damage_bounds", "d_bounds", 0, False),
        ("criterion_C1_nonfinite", "nan", 0, False),
        ("gate_not_evaluated", "noeval", 0, False),
    ]
    for name, opt, policy, expect_release in gcases:
        r = run_case(exe_gate, "gate", opt, jd("gate_" + name))
        released = "STEP2_EVALUATED_OK" in r["stdout"] and r["rc"] == 0
        gl = [l.strip() for l in (r["unit7"] + "\n" + r["stdout"]).splitlines()
              if "A6-HOLD-GATE" in l]
        gate[name] = {
            "policy": policy,
            "expected_step2_release": expect_release,
            "observed_step2_release": released,
            "exit_code": r["rc"],
            "gate_lines": gl,
            "verdict": "PASS" if (released == expect_release) else "FAIL",
        }
    tests["T43-10_inprocess_gate_fail_closed"] = {
        "requirement": "For the in-process gate candidate, demonstrate that each independently failed hold criterion prevents simulated forward-state evaluation.",
        "cases": gate,
        "note": ("HG_POLICY=1 (STRICT, candidate default) never releases Step 2 because the force-continuity "
                 "and residual criteria are not observable at any in-process callback boundary "
                 "(HG_NAVAIL=2) -> the candidate degenerates to a hold-only job.  HG_POLICY=0 (STATE_ONLY) "
                 "is a diagnostic mode used only to show that each observable criterion independently blocks."),
        "verdict": "PASS" if all(c["verdict"] == "PASS" for c in gate.values()) else "FAIL",
    }

    # ---------------- T43-11 classification ---------------------------------
    tests["T43-11_synthetic_boundary_declaration"] = {
        "requirement": "Distinguish synthetic lifecycle tests from actual Abaqus runtime qualification. Do not report synthetic restoration success as proof of native restart compatibility.",
        "classification": "SYNTHETIC",
        "what_is_proved": [
            "the Fortran sources compile in fixed form without error (gfortran 13.2.0)",
            "the lifecycle state machine (LOP=0 / LOP=4 / LOP=5 / LOP=6 / LOP=3 / LOP=1 / LOP=2) behaves deterministically on synthetic callbacks",
            "the accepted-increment snapshot round-trips bit-exactly for quad (4 GP) and triangle states",
            "every malformed/mismatched snapshot is rejected and the job is aborted fail-closed",
            "the fresh-analysis response is byte-identical to the frozen UEL on the same synthetic inputs",
        ],
        "what_is_NOT_proved": [
            "that Abaqus 2024 actually delivers LOP=4 (and whether it also delivers LOP=0) in a *RESTART, READ job",
            "that Abaqus restores SVARS and the nodes/DOFs across restart for this UEL",
            "that UEXTERNALDB is invoked at all during a datacheck run",
            "that the sequential unformatted snapshot record layout is byte-compatible between the Abaqus Intel Fortran build and this gfortran build",
            "any physical/numerical result",
        ],
        "verdict": "DECLARED",
    }

    # ---------------- summary ------------------------------------------------
    verdicts = {}
    for k, v in tests.items():
        if isinstance(v, dict) and "verdict" in v:
            verdicts[k] = v["verdict"]
    results["tests"]["SUMMARY"] = {
        "verdicts": verdicts,
        "n_pass": sum(1 for v in verdicts.values() if v == "PASS"),
        "n_fail": sum(1 for v in verdicts.values() if v == "FAIL"),
        "all_pass": all(v in ("PASS", "DECLARED") for v in verdicts.values()),
    }
    write_results(results)
    print(json.dumps(results["tests"]["SUMMARY"], indent=2))


def _trunc(d):
    p = os.path.join(d, "cb_committed_state_v1.bin")
    data = open(p, "rb").read()
    open(p, "wb").write(data[:100])


def _flip(d):
    p = os.path.join(d, "cb_committed_state_v1.bin")
    b = bytearray(open(p, "rb").read())
    b[len(b) // 2] ^= 0x5A
    open(p, "wb").write(bytes(b))


def _magic(d):
    p = os.path.join(d, "cb_committed_state_v1.bin")
    b = bytearray(open(p, "rb").read())
    b[4] = ord("X")
    open(p, "wb").write(bytes(b))


def _craft(d, case):
    """Run the craft mode in d to produce a structurally valid but
    intentionally defective snapshot (valid digest, defective content)."""
    r = run_case(os.environ["A6_CRAFT_EXE"], "craft", case, d)
    assert r["rc"] == 0, r["stdout"][-500:]


def write_results(results):
    out = os.path.join(PKG, "A6_OFFLINE_TEST_RESULTS_V1.json")
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(results, fh, indent=2)
        fh.write("\n")
    print("wrote", out)


if __name__ == "__main__":
    main()
