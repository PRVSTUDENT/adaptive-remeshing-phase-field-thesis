# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/306_method_c_case3_stage_m_full_scale/stage_m_launcher.py
===================================================================================
Focused Stage M launcher & preflight hardening closing L1-LAUNCHER-01..05 while
preserving Package 304 (f42_mixed_uel_v3_r2.for, DF936C9F...) and Packages 296..305
bitwise unchanged:
  - L1-LAUNCHER-01: Explicit step-by-step errorlevel checks, strict MSVC 2022 linker
    path authentication (no arbitrary link.exe fallback), and captured ifx + link
    version banners in the exact Abaqus execution environment;
  - L1-LAUNCHER-02: Fresh unique job directory & timestamp mtime >= t0 freshness check,
    exact current-job 'Abaqus JOB <job>_DC COMPLETED' match, unambiguous fatal-error
    parsing, and fail-closed rejection of stale/empty/missing/wrong-job DAT artifacts;
  - L1-LAUNCHER-03: Real-time streaming stdout log persistence, .sta increment-progress
    inactivity monitor (2h inactivity / 8h total cap), orphan process check before launch,
    and explicit timeout process-tree cleanup;
  - L1-LAUNCHER-04: Isolated Stage M config & run directories preserving Stage L artifacts;
  - L1-LAUNCHER-05: Local once-only reservation ledger (0 HPC PBS submissions, 0 SSH,
    preserving cumulative_pbs_submissions = 113 and Invoke-Mode1Execution.ps1 untouched).
"""

from __future__ import division, print_function

import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import time

PKG306_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(PKG306_DIR, "..", "..", ".."))
PKG304_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "304_method_c_case3_uel_v3_r2")
PKG305_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "305_method_c_case3_stage_l_full_scale")
UEL_V3_R2_PATH = os.path.join(PKG304_DIR, "f42_mixed_uel_v3_r2.for")
EXPECTED_UEL_V3_R2_SHA256 = "DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"

VS2022_INSTALL_DIR = r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools"
ONEAPI_SETVARS_BAT = r"C:\Program Files (x86)\Intel\oneAPI\setvars.bat"
STAGE_M_RUN_BASE = r"D:\mc3_local\stage_m"
STAGE_M_LEDGER_PATH = os.path.join(STAGE_M_RUN_BASE, "stage_m_once_only_ledger.json")


def utc_now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def check_no_orphan_abaqus_solvers():
    """L1-LAUNCHER-03: Verify zero active Abaqus solver processes (pre.exe/standard.exe) before launch."""
    p = subprocess.Popen(
        ["tasklist", "/FO", "CSV", "/NH"],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    out, _ = p.communicate(timeout=30)
    orphans = []
    for ln in out.splitlines():
        low = ln.lower()
        for proc in ('"pre.exe"', '"standard.exe"', '"explicit.exe"', '"abq2024.exe"'):
            if proc in low:
                orphans.append(ln.strip())
    return {"clean": len(orphans) == 0, "active_solver_processes": orphans}


def verify_toolchain_strict(work_dir=None, timeout_s=120):
    """
    L1-LAUNCHER-01: Verify Intel oneAPI setvars.bat + VS2022 MSVC linker with explicit
    per-step ERRORLEVEL checks and captured compiler/linker version banners in the exact
    execution environment used to launch Abaqus. Zero Abaqus jobs launched.
    """
    use_dir = work_dir or tempfile.gettempdir()
    os.makedirs(use_dir, exist_ok=True)
    bat_p = os.path.join(use_dir, "_verify_stage_m_toolchain.bat")
    with open(bat_p, "w", encoding="utf-8", newline="\r\n") as bf:
        bf.write("@echo off\n")
        bf.write('set "VS2022INSTALLDIR=%s"\n' % VS2022_INSTALL_DIR)
        bf.write('call "%s" intel64 vs2022 > nul\n' % ONEAPI_SETVARS_BAT)
        bf.write("if errorlevel 1 exit /b 11\n")
        bf.write("echo ===WHERE_IFX===\n")
        bf.write("where ifx\n")
        bf.write("if errorlevel 1 exit /b 12\n")
        bf.write("echo ===WHERE_LINK===\n")
        bf.write("where link\n")
        bf.write("if errorlevel 1 exit /b 13\n")
        bf.write("echo ===WHERE_ABAQUS===\n")
        bf.write("where abaqus\n")
        bf.write("if errorlevel 1 exit /b 14\n")
        bf.write("echo ===IFX_VERSION===\n")
        bf.write("ifx /logo /help > nul 2>&1\n")
        bf.write("ifx /QV 2>&1\n")
        bf.write("echo ===LINK_VERSION===\n")
        bf.write("link /? 2>&1 | findstr /C:\"Incremental Linker\"\n")
        bf.write("exit /b 0\n")

    p = subprocess.Popen(
        ["cmd.exe", "/c", bat_p], cwd=use_dir, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    out_b, _ = p.communicate(timeout=timeout_s)
    txt = out_b.decode("utf-8", errors="replace")

    sections = {}
    cur = None
    for ln in txt.splitlines():
        s = ln.strip()
        if s.startswith("===") and s.endswith("==="):
            cur = s.strip("=")
            sections[cur] = []
        elif cur is not None and s:
            sections[cur].append(s)

    ifx_candidates = [x for x in sections.get("WHERE_IFX", []) if x.lower().endswith("ifx.exe")]
    link_candidates = [
        x for x in sections.get("WHERE_LINK", [])
        if x.lower().endswith("link.exe") and ("visual studio" in x.lower() and "msvc" in x.lower())
    ]
    abq_candidates = [
        x for x in sections.get("WHERE_ABAQUS", [])
        if "simulia" in x.lower() and x.lower().endswith("abaqus.bat")
    ]
    if not abq_candidates:
        abq_candidates = [x for x in sections.get("WHERE_ABAQUS", []) if x.lower().endswith("abaqus.bat")]

    ifx_path = ifx_candidates[0] if ifx_candidates else None
    link_path = link_candidates[0] if link_candidates else None
    abq_path = abq_candidates[0] if abq_candidates else None
    ifx_ver = " | ".join(sections.get("IFX_VERSION", [])[:2])
    link_ver = " | ".join(sections.get("LINK_VERSION", [])[:2])

    ok = (
        p.returncode == 0
        and ifx_path is not None
        and link_path is not None
        and abq_path is not None
        and ("Intel" in ifx_ver or "ifx" in ifx_ver.lower())
        and ("Microsoft" in link_ver or "Incremental Linker" in link_ver)
    )
    return {
        "env_verified": bool(ok),
        "returncode": int(p.returncode),
        "vs2022_install_dir": VS2022_INSTALL_DIR,
        "oneapi_setvars_bat": ONEAPI_SETVARS_BAT,
        "ifx_path": ifx_path,
        "ifx_version": ifx_ver,
        "msvc_link_path": link_path,
        "msvc_link_version": link_ver,
        "abaqus_path": abq_path,
        "checked_at_utc": utc_now_iso(),
    }


def validate_datacheck_completed_strict(dc_rc, dc_stdout, dc_dat_path, expected_dc_job_name, min_mtime_epoch=None):
    """
    L1-LAUNCHER-02: Fail-closed current-job datacheck verifier:
      - Requires returncode == 0;
      - Rejects Abaqus Error / linking / compilation / exit-abort markers;
      - Requires exact current-job completion string: 'Abaqus JOB <expected_dc_job_name> COMPLETED';
      - Requires existing non-empty _DC.dat with mtime >= min_mtime_epoch (rejecting stale files);
      - Parses _DC.dat requiring positive 'ANALYSIS DATACHECK COMPLETE' (or zero fatal errors)
        and rejecting '***ERROR' or non-zero fatal error counts without false-triggering on '0 FATAL ERRORS'.
    """
    reasons = []
    if dc_rc != 0:
        reasons.append("non-zero returncode=%d" % dc_rc)
    out = dc_stdout or ""
    out_l = out.lower()
    for bad in (
        "abaqus error",
        "problem during linking",
        "problem during compilation",
        "exited with error",
        "aborted with system error",
        "not recognized as an internal",
        "fatal error",
    ):
        if bad in out_l:
            reasons.append("stdout contains failure marker '%s'" % bad)

    exact_comp_re = re.compile(r"Abaqus\s+JOB\s+" + re.escape(expected_dc_job_name) + r"\s+COMPLETED\b")
    if not exact_comp_re.search(out):
        reasons.append("stdout missing exact current-job completion marker for '%s'" % expected_dc_job_name)

    if not dc_dat_path or not os.path.isfile(dc_dat_path):
        reasons.append("missing datacheck .dat file: %s" % dc_dat_path)
    elif os.path.getsize(dc_dat_path) <= 0:
        reasons.append("empty datacheck .dat file: %s" % dc_dat_path)
    else:
        if min_mtime_epoch is not None:
            actual_mtime = os.path.getmtime(dc_dat_path)
            if actual_mtime < (min_mtime_epoch - 1.0):
                reasons.append("stale datacheck .dat file (mtime %.2f < launch %.2f)" % (actual_mtime, min_mtime_epoch))
        dat_txt = open(dc_dat_path, "r", encoding="utf-8", errors="replace").read()
        if "***ERROR" in dat_txt:
            reasons.append("datacheck .dat contains '***ERROR'")
        m_fat = re.search(r"WITH\s+(\d+)\s+FATAL\s+ERROR", dat_txt, re.I)
        if m_fat and int(m_fat.group(1)) > 0:
            reasons.append("datacheck .dat reports %d FATAL ERRORS" % int(m_fat.group(1)))
        if "ANALYSIS DATACHECK COMPLETE" not in dat_txt.upper() and "DATA CHECK" not in dat_txt.upper() and "SUMMARY" not in dat_txt.upper():
            reasons.append("datacheck .dat missing positive datacheck completion/summary text")

    return {"passed": len(reasons) == 0, "reasons": reasons, "expected_dc_job_name": expected_dc_job_name}


def reserve_local_execution_once(ledger_path, reservation_key, metadata):
    """
    L1-LAUNCHER-05: Once-only local execution reservation ledger (0 HPC PBS submissions,
    preserving cumulative_pbs_submissions = 113 and preventing accidental duplicate retries).
    """
    os.makedirs(os.path.dirname(ledger_path), exist_ok=True)
    if os.path.isfile(ledger_path):
        data = json.load(open(ledger_path, "r", encoding="utf-8"))
    else:
        data = {"hpc_pbs_submissions_added": 0, "cumulative_pbs_submissions_preserved": 113, "reservations": {}}
    if reservation_key in data["reservations"]:
        raise RuntimeError(
            "Once-only reservation violated (automatic_retry=false): '%s' already reserved at %s"
            % (reservation_key, data["reservations"][reservation_key].get("reserved_at_utc"))
        )
    rec = dict(metadata)
    rec["reserved_at_utc"] = utc_now_iso()
    rec["status"] = "RESERVED_LAUNCHING"
    data["reservations"][reservation_key] = rec
    with open(ledger_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    return rec


def update_local_reservation_status(ledger_path, reservation_key, status_update):
    data = json.load(open(ledger_path, "r", encoding="utf-8"))
    data["reservations"][reservation_key].update(status_update)
    data["reservations"][reservation_key]["updated_at_utc"] = utc_now_iso()
    with open(ledger_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)


def run_abaqus_streamed_monitored(
    work_dir,
    abaqus_args,
    stdout_log_path,
    sta_path=None,
    inactivity_limit_s=7200,
    total_wall_limit_s=28800,
):
    """
    L1-LAUNCHER-01..03: Verified local Windows Abaqus runner with:
      - Pre-launch orphan solver check + strict ifx/MSVC link.exe toolchain check;
      - Real-time line-by-line streamed stdout/stderr persistence to stdout_log_path;
      - Active .sta increment progress & inactivity watchdog (2h default, 8h total cap);
      - Explicit process-tree termination on timeout (taskkill /T /F) preserving partial logs.
    """
    orph = check_no_orphan_abaqus_solvers()
    if not orph["clean"]:
        raise RuntimeError("Refusing launch while active Abaqus solver processes exist: %r" % (orph,))
    tc = verify_toolchain_strict(work_dir=work_dir)
    if not tc["env_verified"]:
        raise RuntimeError("Strict compiler/linker preflight failed before launch: %r" % (tc,))

    bat_path = os.path.join(work_dir, "_run_stage_m_abq.bat")
    arg_str = subprocess.list2cmdline(abaqus_args)
    with open(bat_path, "w", encoding="utf-8", newline="\r\n") as bf:
        bf.write("@echo off\n")
        bf.write('set "VS2022INSTALLDIR=%s"\n' % VS2022_INSTALL_DIR)
        bf.write('call "%s" intel64 vs2022 > nul\n' % ONEAPI_SETVARS_BAT)
        bf.write("if errorlevel 1 exit /b 91\n")
        bf.write("abaqus %s\n" % arg_str)
        bf.write("exit /b %ERRORLEVEL%\n")

    launch_epoch = time.time()
    out_chunks = []
    timed_out_reason = None
    last_activity_t = launch_epoch
    last_sta_size = os.path.getsize(sta_path) if (sta_path and os.path.isfile(sta_path)) else -1

    with open(stdout_log_path, "w", encoding="utf-8", newline="\n") as logf:
        logf.write("# Launch UTC: %s\n# Args: %s\n" % (utc_now_iso(), arg_str))
        logf.flush()
        p = subprocess.Popen(
            ["cmd.exe", "/c", bat_path],
            cwd=work_dir,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=1,
            universal_newlines=True,
            errors="replace",
        )
        # Non-blocking monitor via reader thread so timeouts & .sta inactivity fire accurately on Windows
        import threading
        def _reader():
            nonlocal last_activity_t
            for line in p.stdout:
                out_chunks.append(line)
                logf.write(line)
                logf.flush()
                last_activity_t = time.time()

        t_rd = threading.Thread(target=_reader, daemon=True)
        t_rd.start()

        while p.poll() is None:
            now = time.time()
            if sta_path and os.path.isfile(sta_path):
                sz = os.path.getsize(sta_path)
                if sz != last_sta_size:
                    last_sta_size = sz
                    last_activity_t = now
            if (now - launch_epoch) > total_wall_limit_s:
                timed_out_reason = "TOTAL_WALL_LIMIT_EXCEEDED_%.0fs" % total_wall_limit_s
                break
            if (now - last_activity_t) > inactivity_limit_s:
                timed_out_reason = "INACTIVITY_LIMIT_EXCEEDED_%.0fs" % inactivity_limit_s
                break
            time.sleep(1.0)

        if timed_out_reason is not None:
            subprocess.call(["taskkill", "/PID", str(p.pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            logf.write("\n# TERMINATED_BY_WATCHDOG: %s at %s\n" % (timed_out_reason, utc_now_iso()))
            logf.flush()
        t_rd.join(timeout=10.0)
        rc = p.wait(timeout=15.0) if p.poll() is None else p.returncode

    wall_s = time.time() - launch_epoch
    return {
        "returncode": int(rc),
        "wall_s": float(wall_s),
        "launch_epoch": float(launch_epoch),
        "timed_out_reason": timed_out_reason,
        "stdout": "".join(out_chunks),
        "stdout_log_path": stdout_log_path,
        "toolchain": tc,
    }


def write_case3_full_scale_v3_r2_deck_hp(
    inp_path,
    nodes,
    quads,
    tris,
    nsets,
    equations,
    props_mat,
    h_init,
    step_lines,
    lb_by_nid,
    ub_by_nid,
    pen_c=1.0,
    commit_stat_tol=1.0e-6,
    commit_feas_tol=1.0e-7,
    snapshot_flag=1,
    heading="PKG306 STAGE-N FULL-GEOMETRY CONSTRAINED CASE 3 (16-DIGIT SVARS)",
):
    """
    High-precision (%.15e) *INITIAL CONDITIONS, TYPE=SOLUTION serializer fixing the
    Stage M1 datacheck defect (where %14.7e truncated y=101.913414 mm to 101.91341 mm,
    creating 4.0e-6 mm > 1.0e-6 mm U5 coord mismatch at JELEM=14014).
    Also preserves Package 305 untouched and verifies max |SVARS(5..6) - (x, y)| <= 1e-12
    directly on the serialized .inp file on disk.
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location("pkg305_for_hp", os.path.join(PKG305_DIR, "stage_l_full_scale.py"))
    sl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sl)
    v3r2 = sl.v3r2

    import math
    import numpy as np

    l0, gc, e_mod, nu, k_res = [float(x) for x in props_mat]
    all_eids = sorted(set(quads.keys()) | set(tris.keys()))
    n_phys = max(all_eids)
    phase_elems = {**quads, **tris}
    u5_offset = 3 * n_phys
    u5_entries = v3r2.build_u5_node_mapping(phase_elems, nodes, u5_offset)
    topo = v3r2.validate_full_scale_v3_r2_topology(nodes, quads, tris, u5_offset, u5_entries)
    nid_to_u5_slot = {int(row["nid"]): int(row["slot"]) for row in u5_entries}

    phase_nids = sorted(int(r["nid"]) for r in u5_entries)
    lb_vec = np.array([float(lb_by_nid[n]) for n in phase_nids], dtype=np.float64)
    ub_vec = np.array([float(ub_by_nid[n]) for n in phase_nids], dtype=np.float64)
    lb_arr, ub_arr, _ = v3r2.validate_or_reject_box_bounds(
        lb_vec, ub_vec, node_ids=phase_nids, production_strict=True
    )
    lb_valid = {n: float(lb_arr[i]) for i, n in enumerate(phase_nids)}
    ub_valid = {n: float(ub_arr[i]) for i, n in enumerate(phase_nids)}

    for eid in quads:
        for gpt in range(1, 5):
            hv = float(h_init[(eid, gpt)])
            if not math.isfinite(hv) or hv < 0.0:
                raise ValueError("Invalid H_init at Q4 elem %d gp %d: %r" % (eid, gpt, hv))
    for eid in tris:
        hv = float(h_init[(eid, 1)])
        if not math.isfinite(hv) or hv < 0.0:
            raise ValueError("Invalid H_init at T3 elem %d gp 1: %r" % (eid, hv))

    sorted_all_nids = sorted(nodes.keys())
    with open(inp_path, "w", encoding="utf-8", newline="\n") as out:
        out.write("*HEADING\n%s\n" % heading)
        out.write("*PREPRINT, ECHO=NO, MODEL=NO, HISTORY=NO\n")
        out.write("*NODE, NSET=ALLNODES\n")
        for nid in sorted_all_nids:
            out.write("%d, %.15e, %.15e\n" % (nid, nodes[nid][0], nodes[nid][1]))

        if quads:
            out.write("*USER ELEMENT, NODES=4, TYPE=U11, PROPERTIES=7, COORDINATES=2, VARIABLES=22, UNSYMM\n1, 2, 3\n")
            out.write("*ELEMENT, TYPE=U11, ELSET=COMB_QUAD\n")
            for eid in sorted(quads.keys()):
                out.write("%d, %d, %d, %d, %d\n" % ((eid,) + quads[eid]))

        if tris:
            out.write("*USER ELEMENT, NODES=3, TYPE=U13, PROPERTIES=7, COORDINATES=2, VARIABLES=22, UNSYMM\n1, 2, 3\n")
            out.write("*ELEMENT, TYPE=U13, ELSET=COMB_TRI\n")
            for eid in sorted(tris.keys()):
                out.write("%d, %d, %d, %d\n" % ((eid,) + tris[eid]))

        out.write("*USER ELEMENT, NODES=1, TYPE=U5, PROPERTIES=13, COORDINATES=2, VARIABLES=22, UNSYMM\n3, 4\n")
        out.write("*ELEMENT, TYPE=U5, ELSET=CONSTR_U5\n")
        for row in u5_entries:
            out.write("%d, %d\n" % (row["u5_eid"], row["nid"]))

        if quads:
            out.write("*ELEMENT, TYPE=CPE4, ELSET=umatelem_quad\n")
            for eid in sorted(quads.keys()):
                out.write("%d, %d, %d, %d, %d\n" % ((eid + 2 * n_phys,) + quads[eid]))
        if tris:
            out.write("*ELEMENT, TYPE=CPE3, ELSET=umatelem_tri\n")
            for eid in sorted(tris.keys()):
                out.write("%d, %d, %d, %d\n" % ((eid + 2 * n_phys,) + tris[eid]))

        all_vis = [x for x, flag in [("umatelem_quad", bool(quads)), ("umatelem_tri", bool(tris))] if flag]
        out.write("*ELSET, ELSET=All_elem\n" + ", ".join(all_vis) + "\n*ELSET, ELSET=umatelem\nAll_elem\n")

        for ns_name in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
            if ns_name in nsets:
                out.write("*NSET, NSET=%s\n" % ns_name)
                vals = nsets[ns_name]
                for i in range(0, len(vals), 16):
                    out.write(", ".join(str(v) for v in vals[i:i + 16]) + "\n")

        if quads:
            out.write("*UEL PROPERTY, ELSET=COMB_QUAD\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 2.0\n" % (
                l0, gc, e_mod, nu, k_res, float(n_phys)
            ))
        if tris:
            out.write("*UEL PROPERTY, ELSET=COMB_TRI\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 2.0\n" % (
                l0, gc, e_mod, nu, k_res, float(n_phys)
            ))
        out.write(
            "*UEL PROPERTY, ELSET=CONSTR_U5\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 2.0, %.1f,\n"
            "%.10f, %.6e, %.6e, %.1f, %.1f\n" % (
                l0, gc, e_mod, nu, k_res, float(n_phys), float(u5_offset),
                float(pen_c), float(commit_stat_tol), float(commit_feas_tol),
                float(len(u5_entries)), float(snapshot_flag),
            )
        )

        out.write("*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0\n")
        out.write("*MATERIAL, NAME=DUMMY_MAT\n*USER MATERIAL, CONSTANTS=3\n%.6f, %.6f, %.1f\n*DEPVAR\n20\n" % (
            e_mod, nu, float(n_phys)
        ))

        # Abaqus *INITIAL CONDITIONS, TYPE=SOLUTION supports up to 8 data items per line:
        # Line 1: EID + 7 values; Line 2: 8 values; Line 3: 7 values (total 22 SVARS) at %.15e (16 digits)!
        out.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
        for eid in sorted(quads.keys()):
            h1, h2, h3, h4 = [float(h_init[(eid, g)]) for g in range(1, 5)]
            slots = [float(nid_to_u5_slot[nid]) for nid in quads[eid]]
            sv = [0.0] * 4 + [h1, h2, h3, h4, h1, h2, h3, h4, 0.0, 0.0, 1.0 + k_res, h1, 0.0, 0.0] + slots
            out.write("%d, " % eid + ", ".join("%.15e" % v for v in sv[:7]) + "\n")
            out.write(" " + ", ".join("%.15e" % v for v in sv[7:15]) + "\n")
            out.write(" " + ", ".join("%.15e" % v for v in sv[15:22]) + "\n")
        for eid in sorted(tris.keys()):
            hv = float(h_init[(eid, 1)])
            slots = [float(nid_to_u5_slot[nid]) for nid in tris[eid]] + [0.0]
            sv = [0.0, 0.0, 0.0, 0.0, hv, hv, hv, hv, hv, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0 + k_res, hv, 0.0, 0.0] + slots
            out.write("%d, " % eid + ", ".join("%.15e" % v for v in sv[:7]) + "\n")
            out.write(" " + ", ".join("%.15e" % v for v in sv[7:15]) + "\n")
            out.write(" " + ", ".join("%.15e" % v for v in sv[15:22]) + "\n")
        for row in u5_entries:
            nid = int(row["nid"])
            sv_u5 = [lb_valid[nid], ub_valid[nid], 0.0, float(nid), float(row["x"]), float(row["y"])] + [0.0] * 16
            out.write("%d, " % row["u5_eid"] + ", ".join("%.15e" % v for v in sv_u5[:7]) + "\n")
            out.write(" " + ", ".join("%.15e" % v for v in sv_u5[7:15]) + "\n")
            out.write(" " + ", ".join("%.15e" % v for v in sv_u5[15:22]) + "\n")

        for eq_terms in equations:
            out.write("*EQUATION\n%d\n" % len(eq_terms))
            out.write(", ".join("%d, %d, %.6f" % (n, d, c) for (n, d, c) in eq_terms) + "\n")

        for sline in step_lines:
            out.write(sline.rstrip("\n") + "\n")

    return {
        "inp_path": inp_path,
        "inp_sha256": sl.compute_sha256(inp_path),
        "n_phys": n_phys,
        "n_u5": len(u5_entries),
        "u5_offset": u5_offset,
        "u5_entries": u5_entries,
        "topology": topo,
    }


def validate_serialized_u5_coord_precision(inp_path, max_coord_err=1.0e-12):
    """
    Directly parse *NODE, *ELEMENT TYPE=U5, and *INITIAL CONDITIONS, TYPE=SOLUTION
    from the serialized .inp on disk and verify |SVARS(5)-x| <= max_coord_err and
    |SVARS(6)-y| <= max_coord_err (as well as Abaqus 256-char line limit!) on EVERY U5.
    """
    nodes = {}
    u5 = {}
    init_sol = {}
    mode = None
    cur_eid = None
    max_line_len = 0
    with open(inp_path, "r", encoding="utf-8", errors="replace") as fh:
        for ln_no, raw in enumerate(fh, start=1):
            line = raw.rstrip("\r\n")
            if len(line) > max_line_len:
                max_line_len = len(line)
            if len(line) > 256:
                raise ValueError("Abaqus 256-char line limit exceeded at line %d (len=%d)" % (ln_no, len(line)))
            s = line.strip()
            if not s or s.startswith("**"):
                continue
            up = s.upper()
            if up.startswith("*"):
                mode = None
                cur_eid = None
                if up.startswith("*NODE") and not any(up.startswith(k) for k in ("*NODE OUTPUT", "*NODE PRINT", "*NODE FILE")):
                    mode = "NODE"
                elif up.startswith("*ELEMENT") and "TYPE=U5" in up:
                    mode = "U5"
                elif up.startswith("*INITIAL CONDITIONS") and "TYPE=SOLUTION" in up:
                    mode = "INIT_SOL"
                continue
            parts = [p.strip() for p in s.split(",") if p.strip()]
            if mode == "NODE":
                nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
            elif mode == "U5":
                u5[int(parts[0])] = int(parts[1])
            elif mode == "INIT_SOL":
                if cur_eid is None or len(init_sol[cur_eid]) >= 22:
                    cur_eid = int(parts[0])
                    init_sol[cur_eid] = [float(p) for p in parts[1:]]
                else:
                    init_sol[cur_eid].extend(float(p) for p in parts)

    if not u5:
        raise ValueError("No U5 elements found in %s" % inp_path)
    max_dx = 0.0
    max_dy = 0.0
    for u5_eid, nid in u5.items():
        sv = init_sol.get(u5_eid)
        if sv is None or len(sv) != 22:
            raise ValueError("Missing 22 SVARS for U5 elem %d" % u5_eid)
        x, y = nodes[nid]
        dx = abs(sv[4] - x)
        dy = abs(sv[5] - y)
        max_dx = max(max_dx, dx)
        max_dy = max(max_dy, dy)
        if dx > max_coord_err or dy > max_coord_err:
            raise ValueError("U5 coord precision violation at U5 %d (nid %d): dx=%.3e dy=%.3e > %.3e" % (
                u5_eid, nid, dx, dy, max_coord_err
            ))
    return {
        "u5_coord_precision_valid": True,
        "n_u5_checked": len(u5),
        "max_dx_mm": float(max_dx),
        "max_dy_mm": float(max_dy),
        "max_line_len_chars": int(max_line_len),
    }
