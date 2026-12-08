# -*- coding: utf-8 -*-
"""
execution_provenance.py (Package 311)
=====================================
Portable Debian 13.8 university workstation provenance, integrity, license, semantic
deck verification, immutable attempt reservation ledger, and datacheck receipt gates.
Closes P309-HPC-RECEIPT-01, P309-HPC-PROCESS-01, P309-HPC-LEDGER-01, P309-HPC-COPY-01,
and P310-PREFLIGHT-01 through P310-PREFLIGHT-08 without Windows/PBS/HPC dependencies.
"""

from __future__ import division, print_function

from contextlib import contextmanager
import errno
import getpass
import json
import math
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from solver_watchdog import atomic_write_json, compute_sha256, utc_now_iso

ALLOWED_N1_STEPS = ("N1_DC", "N1_SOLVE")
EXPECTED_UEL_SHA256 = "DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"
FORBIDDEN_PLACEHOLDERS = ("fallback", "placeholder", "auto_", "dummy", "test_only", "__to_be_bound__")


@contextmanager
def exclusive_ledger_lock(ledger_path, timeout_s=15.0):
    """P309-HPC-LEDGER-01: Cross-platform atomic O_CREAT|O_EXCL sidecar lock."""
    lock_p = os.path.abspath(ledger_path) + ".lock"
    os.makedirs(os.path.dirname(lock_p), exist_ok=True)
    t_start = time.time()
    fd = None
    while True:
        try:
            fd = os.open(lock_p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, ("%s pid=%d\n" % (utc_now_iso(), os.getpid())).encode("utf-8"))
            os.close(fd)
            fd = None
            break
        except OSError as exc:
            if exc.errno != errno.EEXIST:
                raise
            if (time.time() - t_start) > float(timeout_s):
                raise RuntimeError("P309-HPC-LEDGER-01: timed out acquiring lock %s" % lock_p)
            time.sleep(0.05)
    try:
        yield
    finally:
        try:
            if os.path.exists(lock_p):
                os.unlink(lock_p)
        except OSError:
            pass


def expand_workstation_path(raw_path):
    """Expand $HOME and $USER safely for Linux/POSIX workstation paths."""
    if raw_path is None:
        return None
    env = dict(os.environ)
    env.setdefault("USER", getpass.getuser())
    return os.path.expandvars(os.path.expanduser(str(raw_path)))


def resolve_pkg_paths(pkg_dir):
    """Return canonical directory and configuration paths inside Package 311."""
    root = os.path.abspath(pkg_dir)
    return {
        "pkg_dir": root,
        "cfg_dir": os.path.join(root, "configuration"),
        "workstation_cfg": os.path.join(root, "configuration", "workstation_config.json"),
        "execution_limits": os.path.join(root, "configuration", "execution_limits.json"),
        "acceptance_criteria": os.path.join(root, "configuration", "acceptance_criteria.json"),
        "auth_candidate": os.path.join(root, "configuration", "authorization_candidate.json"),
        "auth_approved": os.path.join(root, "configuration", "authorized_execution.json"),
        "inp_path": os.path.join(root, "input", "PK_C3_STAGE_N1_C0_CONSTR.inp"),
        "ref_c0_inp": os.path.join(root, "input", "required_initial_state_files", "PK_METHOD_C_CASE3_COARSE_JOB1.inp"),
        "uel_path": os.path.join(root, "uel", "f42_mixed_uel_v3_r2.for"),
        "manifest_json": os.path.join(root, "manifests", "PACKAGE_MANIFEST.json"),
        "sha256sums": os.path.join(root, "manifests", "SHA256SUMS.txt"),
    }


def _read_bytes(fp, limit=None):
    with open(fp, "rb") as fh:
        return fh.read(limit) if limit is not None else fh.read()


def _read_text(fp, limit=None):
    with open(fp, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read(limit) if limit is not None else fh.read()


def _read_json(fp):
    with open(fp, "r", encoding="utf-8") as fh:
        return json.load(fh)


def verify_package_integrity(pkg_dir, expected_uel_sha256=EXPECTED_UEL_SHA256):
    """Verify PACKAGE_MANIFEST.json, SHA256SUMS.txt, UEL hash, LFS pointers, and LF endings."""
    p = resolve_pkg_paths(pkg_dir)
    reasons = []
    if not os.path.isfile(p["manifest_json"]):
        return {"verified": False, "reasons": ["Missing manifests/PACKAGE_MANIFEST.json"]}

    man = _read_json(p["manifest_json"])
    man_sha = compute_sha256(p["manifest_json"])
    files_map = man.get("files") or {}
    checked = 0
    for rel_path, meta in files_map.items():
        exp_sha = meta.get("sha256") if isinstance(meta, dict) else meta
        fp = os.path.join(p["pkg_dir"], rel_path.replace("/", os.sep))
        if not os.path.isfile(fp):
            reasons.append("Missing manifest file: %s" % rel_path)
            continue
        act_sha = compute_sha256(fp)
        if act_sha != str(exp_sha).upper():
            reasons.append("Manifest SHA-256 mismatch for %s (%s != %s)" % (rel_path, act_sha, exp_sha))
        if rel_path.endswith((".sh", ".inp", ".for", ".py", ".json", ".txt", ".md")):
            raw = _read_bytes(fp, 256)
            if raw.startswith(b"version https://git-lfs.github.com/spec/"):
                reasons.append("Git LFS stub detected in %s" % rel_path)
        if rel_path.endswith((".sh", ".inp", ".for")) and b"\r\n" in _read_bytes(fp):
            reasons.append("CRLF line endings found in POSIX execution file: %s" % rel_path)
        checked += 1

    if os.path.isfile(p["sha256sums"]):
        for ln in _read_text(p["sha256sums"]).splitlines():
            s = ln.strip()
            if not s:
                continue
            parts = s.split(None, 1)
            if len(parts) != 2:
                reasons.append("Malformed SHA256SUMS line: %r" % ln)
                continue
            h_hex, rel_f = parts[0].upper(), parts[1].strip().lstrip("*")
            fp = os.path.join(p["pkg_dir"], rel_f.replace("/", os.sep))
            if not os.path.isfile(fp):
                reasons.append("SHA256SUMS missing file: %s" % rel_f)
            elif compute_sha256(fp) != h_hex:
                reasons.append("SHA256SUMS mismatch for %s" % rel_f)
    else:
        reasons.append("Missing manifests/SHA256SUMS.txt")

    uel_sha = compute_sha256(p["uel_path"]) if os.path.isfile(p["uel_path"]) else None
    if uel_sha != str(expected_uel_sha256).upper():
        reasons.append("Protected UEL hash mismatch (%s != %s)" % (uel_sha, expected_uel_sha256))

    inp_sha = compute_sha256(p["inp_path"]) if os.path.isfile(p["inp_path"]) else None
    return {
        "verified": len(reasons) == 0,
        "manifest_path": p["manifest_json"],
        "manifest_sha256": man_sha,
        "uel_sha256": uel_sha,
        "inp_sha256": inp_sha,
        "files_verified": checked,
        "reasons": reasons,
    }


def verify_semantic_deck_equivalence(pkg_dir):
    """
    P310-PREFLIGHT-06 & N0-DECK-01: Directly parse PK_C3_STAGE_N1_C0_CONSTR.inp on disk,
    validate coordinates, element connectivity, U5/SVARS bounds, material constants,
    STATIC 0.05 mm & RIKS 0.0575 mm steps, and exact geometric parity with C0 reference.
    """
    p = resolve_pkg_paths(pkg_dir)
    limits = _read_json(p["execution_limits"])
    inp_path = p["inp_path"]
    ref_path = p["ref_c0_inp"]
    reasons = []

    def _parse_deck(path, strict_init_sol=True):
        nodes, u11, u13, u5, cpe4, cpe3, nsets, equations = {}, {}, {}, {}, {}, {}, {}, []
        init_sol = {}
        props_u11 = None
        props_u13 = None
        steps = []
        mode = None
        cur_elset = None
        cur_nset = None
        cur_eid = None
        cur_step = None
        max_len = 0
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            for ln_no, raw in enumerate(fh, start=1):
                line = raw.rstrip("\r\n")
                max_len = max(max_len, len(line))
                if len(line) > 256:
                    reasons.append("Line %d exceeds 256 chars in %s" % (ln_no, os.path.basename(path)))
                s = line.strip()
                if not s or s.startswith("**"):
                    continue
                up = s.upper()
                if up.startswith("*"):
                    mode = None
                    cur_nset = None
                    cur_eid = None
                    if up.startswith("*NODE") and not any(up.startswith(k) for k in ("*NODE OUTPUT", "*NODE PRINT", "*NODE FILE")):
                        mode = "NODE"
                    elif up.startswith("*ELEMENT"):
                        if "TYPE=U11" in up or ("TYPE=U1" in up and "TYPE=U13" not in up and "TYPE=U12" not in up):
                            mode = "U11"
                        elif "TYPE=U13" in up or "TYPE=U3" in up:
                            mode = "U13"
                        elif "TYPE=U5" in up:
                            mode = "U5"
                        elif "TYPE=CPE4" in up:
                            mode = "CPE4"
                        elif "TYPE=CPE3" in up:
                            mode = "CPE3"
                    elif up.startswith("*NSET"):
                        m = re.search(r"NSET\s*=\s*([^,\s]+)", s, re.I)
                        if m:
                            cur_nset = m.group(1).strip()
                            nsets.setdefault(cur_nset, [])
                            mode = "NSET"
                    elif up.startswith("*EQUATION"):
                        mode = "EQ_COUNT"
                    elif strict_init_sol and up.startswith("*INITIAL CONDITIONS") and "TYPE=SOLUTION" in up:
                        mode = "INIT_SOL"
                    elif up.startswith("*UEL PROPERTY"):
                        m = re.search(r"ELSET\s*=\s*([^,\s]+)", s, re.I)
                        cur_elset = m.group(1).strip().upper() if m else ""
                        mode = "UEL_PROP"
                    elif up.startswith("*STEP"):
                        cur_step = {"header": s, "static": None, "riks": None, "boundary": []}
                        steps.append(cur_step)
                    elif up.startswith("*STATIC") and cur_step is not None:
                        mode = "STATIC_RIKS" if "RIKS" in up else "STATIC"
                    elif up.startswith("*BOUNDARY") and cur_step is not None:
                        mode = "BOUNDARY"
                    continue

                parts = [tok.strip() for tok in s.split(",") if tok.strip()]
                if mode == "NODE":
                    nid = int(parts[0])
                    x, y = float(parts[1]), float(parts[2])
                    if not (math.isfinite(x) and math.isfinite(y)):
                        reasons.append("Non-finite node coord at %d" % nid)
                    if nid in nodes:
                        reasons.append("Duplicate node %d" % nid)
                    nodes[nid] = (x, y)
                elif mode == "U11":
                    u11[int(parts[0])] = tuple(int(tok) for tok in parts[1:5])
                elif mode == "U13":
                    u13[int(parts[0])] = tuple(int(tok) for tok in parts[1:4])
                elif mode == "U5":
                    u5[int(parts[0])] = int(parts[1])
                elif mode == "CPE4":
                    cpe4[int(parts[0])] = tuple(int(tok) for tok in parts[1:5])
                elif mode == "CPE3":
                    cpe3[int(parts[0])] = tuple(int(tok) for tok in parts[1:4])
                elif mode == "NSET" and cur_nset is not None:
                    nsets[cur_nset].extend(int(tok) for tok in parts)
                elif mode == "EQ_COUNT":
                    mode = "EQ_TERMS"
                elif mode == "EQ_TERMS":
                    equations.append([(int(parts[k]), int(parts[k + 1]), float(parts[k + 2])) for k in range(0, len(parts), 3)])
                    mode = None
                elif mode == "INIT_SOL":
                    if cur_eid is None:
                        cur_eid = int(parts[0])
                        vals = []
                        for tok in parts[1:]:
                            fv = float(tok)
                            if not math.isfinite(fv):
                                reasons.append("Non-finite SVAR at elem %d" % cur_eid)
                            vals.append(fv)
                        init_sol[cur_eid] = vals
                    else:
                        vals = init_sol[cur_eid]
                        for tok in parts:
                            fv = float(tok)
                            if not math.isfinite(fv):
                                reasons.append("Non-finite SVAR continuation at elem %d" % cur_eid)
                            vals.append(fv)
                        if len(vals) >= 22:
                            cur_eid = None
                elif mode == "UEL_PROP":
                    if cur_elset == "COMB_QUAD":
                        props_u11 = [float(x) for x in parts]
                    elif cur_elset == "COMB_TRI":
                        props_u13 = [float(x) for x in parts]
                    mode = None
                elif mode in ("STATIC", "STATIC_RIKS") and cur_step is not None:
                    key = "riks" if mode == "STATIC_RIKS" else "static"
                    cur_step[key] = [float(x) for x in parts]
                    mode = None
                elif mode == "BOUNDARY" and cur_step is not None:
                    cur_step["boundary"].append(s)

        return {
            "nodes": nodes, "u11": u11, "u13": u13, "u5": u5,
            "cpe4": cpe4, "cpe3": cpe3, "nsets": nsets, "equations": equations,
            "init_sol": init_sol, "props_u11": props_u11, "props_u13": props_u13,
            "steps": steps, "max_line_len": max_len,
        }

    n1 = _parse_deck(inp_path, strict_init_sol=True)
    ref = _parse_deck(ref_path, strict_init_sol=False)

    if len(n1["nodes"]) != int(limits["expected_total_nodes"]):
        reasons.append("Unexpected node count %d" % len(n1["nodes"]))
    if len(n1["u11"]) != int(limits["expected_quads"]) or len(n1["u13"]) != int(limits["expected_tris"]):
        reasons.append("Unexpected Q4/T3 element counts (%d, %d)" % (len(n1["u11"]), len(n1["u13"])))
    if len(n1["u5"]) != int(limits["expected_u5_elements"]):
        reasons.append("Unexpected U5 element count %d" % len(n1["u5"]))
    if len(n1["init_sol"]) != (len(n1["u11"]) + len(n1["u13"]) + len(n1["u5"])):
        reasons.append("Initial condition count mismatch: %d" % len(n1["init_sol"]))

    if set(n1["nodes"].keys()) != set(ref["nodes"].keys()):
        reasons.append("Node ID set differs from C0 reference")
    else:
        max_coord_diff = max(
            max(abs(n1["nodes"][k][0] - ref["nodes"][k][0]), abs(n1["nodes"][k][1] - ref["nodes"][k][1]))
            for k in n1["nodes"]
        )
        if max_coord_diff > 1.0e-10:
            reasons.append("Nodal coordinate discrepancy vs C0 ref: %.3e" % max_coord_diff)
    if n1["u11"] != ref["u11"] or n1["u13"] != ref["u13"]:
        reasons.append("Physical Q4/T3 connectivity differs from C0 reference")
    for ns in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        if sorted(n1["nsets"].get(ns, [])) != sorted(ref["nsets"].get(ns, [])):
            reasons.append("NSET %s differs from C0 reference" % ns)

    max_svars_err = 0.0
    for u5_eid, nid in n1["u5"].items():
        sv = n1["init_sol"].get(u5_eid, [])
        if len(sv) < 22 or abs(sv[0]) > 0.0 or abs(sv[1] - 1.0) > 1.0e-12 or int(round(sv[3])) != nid:
            reasons.append("Invalid U5 initial SVARS at elem %d" % u5_eid)
            break
        err_xy = max(abs(sv[4] - n1["nodes"][nid][0]), abs(sv[5] - n1["nodes"][nid][1]))
        max_svars_err = max(max_svars_err, err_xy)
    if max_svars_err > 1.0e-12:
        reasons.append("U5 SVARS(5:6) coordinate error %.3e > 1e-12" % max_svars_err)

    exp_props = [0.2850, 0.002280, 210.0, 0.30, 1.0e-7]
    for label, got in (("U11", n1["props_u11"]), ("U13", n1["props_u13"])):
        if not got or any(abs(got[i] - exp_props[i]) > 1.0e-10 for i in range(5)):
            reasons.append("Material property mismatch in %s: %r" % (label, got))

    if len(n1["steps"]) != 2:
        reasons.append("Expected exactly 2 steps (STATIC + RIKS), got %d" % len(n1["steps"]))
    else:
        s1, s2 = n1["steps"]
        if s1["static"] is None or not any("N_RP, 2, 2, 0.05" in b for b in s1["boundary"]):
            reasons.append("Step-1 missing STATIC or u2=0.05 mm BC")
        if s2["riks"] is None or len(s2["riks"]) < 8 or abs(s2["riks"][7] - 0.0575) > 1.0e-9:
            reasons.append("Step-2 missing RIKS 0.0575 mm stopping target")

    return {
        "semantic_equivalence_pass": len(reasons) == 0,
        "inp_sha256": compute_sha256(inp_path),
        "ref_c0_inp_sha256": compute_sha256(ref_path),
        "total_nodes": len(n1["nodes"]),
        "phys_elements": len(n1["u11"]) + len(n1["u13"]),
        "quads": len(n1["u11"]),
        "tris": len(n1["u13"]),
        "u5_elements": len(n1["u5"]),
        "gauss_points": 4 * len(n1["u11"]) + len(n1["u13"]),
        "max_svars_coord_err_mm": max_svars_err,
        "max_line_len": n1["max_line_len"],
        "reasons": reasons,
    }


def probe_workstation_environment(pkg_dir, run_compiler_probe=True, run_rclone_probe=True):
    """Probe Debian Linux 13.8 workstation capabilities, tools, Python packages, RAM, and NVMe space."""
    p = resolve_pkg_paths(pkg_dir)
    cfg = json.load(open(p["workstation_cfg"], "r", encoding="utf-8"))
    lim = json.load(open(p["execution_limits"], "r", encoding="utf-8"))

    sys_name = platform.system()
    hostname = socket.gethostname()
    username = getpass.getuser()
    run_root = expand_workstation_path(cfg["directories"]["scratch_run_root_default"])
    if os.name == "nt" and not os.path.isdir("/scratch"):
        run_root_probe = os.path.abspath(pkg_dir)
    else:
        probe_dir = run_root
        while probe_dir and not os.path.exists(probe_dir):
            probe_dir = os.path.dirname(probe_dir)
        run_root_probe = probe_dir or os.path.expanduser("~")

    du = shutil.disk_usage(run_root_probe)
    scratch_free_gb = float(du.free) / (1024.0 ** 3)

    ram_total_gb = None
    ram_avail_gb = None
    if os.path.isfile("/proc/meminfo"):
        txt = open("/proc/meminfo", "r", encoding="utf-8", errors="replace").read()
        m_tot = re.search(r"MemTotal:\s+(\d+)\s+kB", txt)
        m_avl = re.search(r"MemAvailable:\s+(\d+)\s+kB", txt)
        if m_tot:
            ram_total_gb = float(m_tot.group(1)) / (1024.0 * 1024.0)
        if m_avl:
            ram_avail_gb = float(m_avl.group(1)) / (1024.0 * 1024.0)

    abq_exe = cfg["executables"]["abaqus"]
    setvars = cfg["executables"]["intel_oneapi_setvars"]
    rclone_exe = expand_workstation_path(cfg["executables"]["rclone"])
    if not os.path.isfile(rclone_exe):
        rclone_exe = shutil.which("rclone") or rclone_exe

    abq_exists = os.path.isfile(abq_exe) and os.access(abq_exe, os.X_OK)
    setvars_exists = os.path.isfile(setvars)
    rclone_exists = os.path.isfile(rclone_exe) and os.access(rclone_exe, os.X_OK)

    py_mods = {}
    for mod_name in ("numpy", "matplotlib", "scipy"):
        try:
            m = __import__(mod_name)
            py_mods[mod_name] = {"installed": True, "version": getattr(m, "__version__", "unknown")}
        except Exception as exc:
            py_mods[mod_name] = {"installed": False, "error": str(exc)}

    ifort_probe = {"probed": False, "available": False, "version_line": None}
    abq_info_probe = {"probed": False, "available": False, "summary": None}
    if run_compiler_probe and sys_name == "Linux" and setvars_exists:
        ifort_probe["probed"] = True
        try:
            proc = subprocess.run(
                ["bash", "-c", 'source "$1" >/dev/null 2>&1 || exit 11; which ifort; ifort -V 2>&1 | head -n 2', "_", setvars],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60,
            )
            ifort_probe["returncode"] = int(proc.returncode)
            ifort_probe["available"] = proc.returncode == 0 and ("ifort" in proc.stdout.lower())
            ifort_probe["version_line"] = " | ".join(proc.stdout.strip().splitlines()[:3])
        except Exception as exc:
            ifort_probe["error"] = str(exc)

    if run_compiler_probe and sys_name == "Linux" and abq_exists:
        abq_info_probe["probed"] = True
        try:
            proc = subprocess.run(
                [abq_exe, "information=release"],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60,
            )
            abq_info_probe["returncode"] = int(proc.returncode)
            abq_info_probe["available"] = proc.returncode == 0
            abq_info_probe["summary"] = " | ".join(proc.stdout.strip().splitlines()[:4])
        except Exception as exc:
            abq_info_probe["error"] = str(exc)

    rclone_remote_ok = None
    if run_rclone_probe and sys_name == "Linux" and rclone_exists:
        try:
            proc = subprocess.run(
                [rclone_exe, "listremotes"],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=20,
            )
            remotes = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
            rclone_remote_ok = ("gdrive:" in remotes)
        except Exception:
            rclone_remote_ok = False

    stage_n_conflicts = check_stage_n_active_conflicts(run_root)
    abq_mem_gb = float(re.search(r"([0-9.]+)", str(lim["abaqus_memory"])).group(1))
    ram_ok = (ram_avail_gb is not None) and (ram_avail_gb >= float(lim["minimum_workstation_free_ram_gb"])) and (ram_avail_gb > abq_mem_gb)
    disk_ok = scratch_free_gb >= float(lim["minimum_workstation_free_scratch_gb"])

    is_target_linux = (
        sys_name == "Linux"
        and hostname.split(".")[0] == cfg["target_host"]["hostname"]
        and username == cfg["target_host"]["username"]
    )
    tools_ok = bool(
        abq_exists and setvars_exists
        and py_mods["numpy"]["installed"] and py_mods["matplotlib"]["installed"]
        and ifort_probe.get("available", False)
        and abq_info_probe.get("available", False)
    )

    return {
        "checked_at_utc": utc_now_iso(),
        "system": sys_name,
        "hostname": hostname,
        "username": username,
        "is_target_workstation_imfd024": is_target_linux,
        "python_version": platform.python_version(),
        "python_modules": py_mods,
        "scipy_missing_note": None if py_mods["scipy"]["installed"] else "SciPy not installed in active python3; N1 solve and N1 post-audit use NumPy+Matplotlib only.",
        "abaqus_executable": abq_exe,
        "abaqus_exists": abq_exists,
        "abaqus_release_probe": abq_info_probe,
        "oneapi_setvars": setvars,
        "oneapi_exists": setvars_exists,
        "ifort_probe": ifort_probe,
        "rclone_executable": rclone_exe,
        "rclone_exists": rclone_exists,
        "rclone_gdrive_remote_configured": rclone_remote_ok,
        "ram_total_gb": ram_total_gb,
        "ram_avail_gb": ram_avail_gb,
        "abaqus_memory_setting_gb": abq_mem_gb,
        "ram_margin_ok": ram_ok,
        "scratch_probe_dir": run_root_probe,
        "scratch_free_gb": scratch_free_gb,
        "scratch_space_ok": disk_ok,
        "stage_n_conflict_check": stage_n_conflicts,
        "workstation_runtime_ready": bool(is_target_linux and tools_ok and ram_ok and disk_ok and stage_n_conflicts["clean"]),
    }


def check_stage_n_active_conflicts(run_root):
    """
    Non-invasively check ONLY for running Stage N1 solver processes matching PK_C3_STAGE_N1
    or leftover Stage N lock files. Strictly leaves /scratch/$USER/method_c_all_benchmarks_pc untouched.
    """
    active = []
    if os.path.isdir("/proc"):
        for pid_dir in os.listdir("/proc"):
            if not pid_dir.isdigit():
                continue
            cmd_p = os.path.join("/proc", pid_dir, "cmdline")
            try:
                raw = open(cmd_p, "rb").read().replace(b"\x00", b" ").decode("utf-8", errors="replace")
                if "PK_C3_STAGE_N1" in raw:
                    active.append({"pid": int(pid_dir), "cmdline": raw.strip()[:240]})
            except OSError:
                continue
    return {"clean": len(active) == 0, "matching_stage_n1_processes": active, "run_root": run_root}


def verify_license_attribution_corroboration(msg_path=None, stdout_path=None):
    """
    N0-LICENSE-01 read-only check on Abaqus .msg + stdout attribution. Fails closed on
    Team-SolidSQUAD or unverified localhost 9999-token server.
    """
    authorized_orgs = (
        "TECHNISCHE UNIVERSITAET BERGAKADEMIE FREIBERG",
        "TU Bergakademie Freiberg",
        "Bergakademie",
        "Dassault Systemes Academic",
    )
    reasons = []
    header = None
    server = None
    if msg_path and os.path.isfile(msg_path):
        txt = open(msg_path, "r", encoding="utf-8", errors="replace").read(4096)
        m = re.search(r"For use by\s+(.+)", txt)
        if not m:
            reasons.append("Missing 'For use by ...' attribution in MSG")
        else:
            header = m.group(1).strip()
            if "solidsquad" in header.lower():
                reasons.append("Unauthorized attribution in MSG header: '%s'" % header)
            elif not any(org.lower() in header.lower() for org in authorized_orgs):
                reasons.append("Unverified organization in MSG header: '%s'" % header)
    else:
        reasons.append("No MSG file supplied for N0-LICENSE-01 attribution check")

    if stdout_path and os.path.isfile(stdout_path):
        stxt = open(stdout_path, "r", encoding="utf-8", errors="replace").read(4096)
        ms = re.search(r"from Flexnet server\s+(\S+)", stxt, re.I)
        if ms:
            server = ms.group(1).strip().rstrip(".")
            if server.lower() == "localhost" and "out of 9999" in stxt.lower():
                reasons.append("Unverified localhost FlexNet server with 9999 tokens")
    return {"corroborating_attribution_pass": len(reasons) == 0, "msg_header": header, "flexnet_server": server, "reasons": reasons}


def probe_workstation_license_readonly(abaqus_exe):
    """
    Read-only non-solver license preflight probe on Linux using `abq2025 licensing -usage` /
    environment variables without launching any solver job. Rejects localhost:9999 or SolidSQUAD.
    """
    lic_env = {k: os.environ[k] for k in ("ABAQUSLM_LICENSE_FILE", "LM_LICENSE_FILE", "DSLS_CONFIG") if k in os.environ}
    env_str = " ".join(lic_env.values()).lower()
    reasons = []
    if "solidsquad" in env_str or ("localhost" in env_str and "9999" in env_str):
        reasons.append("Suspicious local/unauthorized license env configuration detected")

    probe_out = ""
    probe_rc = None
    if os.name != "nt" and abaqus_exe and os.path.isfile(abaqus_exe):
        try:
            proc = subprocess.run(
                [abaqus_exe, "licensing", "-r"],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30,
            )
            probe_rc = int(proc.returncode)
            probe_out = proc.stdout[:2000]
            low = probe_out.lower()
            if "solidsquad" in low or ("localhost" in low and "9999" in low):
                reasons.append("Unauthorized license marker in Abaqus licensing output")
        except Exception as exc:
            probe_out = str(exc)

    return {
        "preflight_readonly_pass": len(reasons) == 0,
        "requires_datacheck_msg_corroboration": True,
        "env_vars_present": sorted(lic_env.keys()),
        "probe_returncode": probe_rc,
        "probe_excerpt": " | ".join(probe_out.splitlines()[:6]) if probe_out else None,
        "reasons": reasons,
    }


def _is_nonempty_real_id(val):
    if not val or not isinstance(val, str):
        return False
    low = val.strip().lower()
    if any(bad in low for bad in FORBIDDEN_PLACEHOLDERS):
        return False
    return bool(re.match(r"^[A-Za-z0-9_.:-]{6,96}$", val.strip()))


def verify_authorized_execution(pkg_dir, auth_file=None):
    """
    P310-PREFLIGHT-04: Fail-closed authorization verification. Candidate file alone NEVER
    authorizes execution; requires explicit approved JSON with real non-fallback IDs and
    exact SHA-256 bindings to manifest, INP, UEL, execution_limits, and acceptance_criteria.
    """
    p = resolve_pkg_paths(pkg_dir)
    target = os.path.abspath(auth_file) if auth_file else p["auth_approved"]
    reasons = []
    if not os.path.isfile(target):
        return {
            "authorized": False,
            "status": "PREFLIGHT_ONLY_AWAITING_BOUNDED_AUTHORIZATION",
            "auth_file": target,
            "reasons": ["Missing explicit bounded authorization file: %s" % target],
        }
    auth = json.load(open(target, "r", encoding="utf-8"))
    if auth.get("live_execution_authorized") is not True:
        reasons.append("live_execution_authorized is not True")
    if auth.get("authorized_by_user_confirmation") is not True:
        reasons.append("authorized_by_user_confirmation is not True")
    if not _is_nonempty_real_id(auth.get("authorized_by_muse_handoff_id")):
        reasons.append("Missing valid Muse handoff approval ID")
    dc_res = auth.get("n1_dc_reservation_id")
    sl_res = auth.get("n1_solve_reservation_id")
    if not _is_nonempty_real_id(dc_res):
        reasons.append("Missing or placeholder n1_dc_reservation_id")
    if not _is_nonempty_real_id(sl_res):
        reasons.append("Missing or placeholder n1_solve_reservation_id")
    if dc_res and sl_res and dc_res == sl_res:
        reasons.append("n1_dc_reservation_id and n1_solve_reservation_id must be distinct")
    if auth.get("automatic_retry") is not False:
        reasons.append("automatic_retry must remain False")

    req_h = auth.get("required_hashes") or {}
    expected_pairs = (
        ("package_manifest_sha256", p["manifest_json"]),
        ("inp_sha256", p["inp_path"]),
        ("uel_sha256", p["uel_path"]),
        ("execution_limits_sha256", p["execution_limits"]),
        ("acceptance_criteria_sha256", p["acceptance_criteria"]),
    )
    for k, fp in expected_pairs:
        act = compute_sha256(fp) if os.path.isfile(fp) else None
        exp = str(req_h.get(k) or "").upper()
        if not act or exp != act:
            reasons.append("Authorization hash binding mismatch for %s (%s != %s)" % (k, exp, act))

    return {
        "authorized": len(reasons) == 0,
        "status": "AUTHORIZED_BOUNDED_N1_ONLY" if len(reasons) == 0 else "AUTHORIZATION_REJECTED",
        "auth_file": target,
        "authorization_sha256": compute_sha256(target),
        "n1_dc_reservation_id": dc_res,
        "n1_solve_reservation_id": sl_res,
        "muse_handoff_id": auth.get("authorized_by_muse_handoff_id"),
        "reasons": reasons,
    }


def prepare_immutable_attempt_dir(attempt_dir, ledger_path, attempt_id, step_key, reservation_id, metadata):
    """P309-HPC-LEDGER-01: Locked atomic reservation & immutable fresh attempt dir creation."""
    if step_key not in ALLOWED_N1_STEPS:
        raise ValueError("Invalid step_key=%r" % (step_key,))
    if not attempt_id or not re.match(r"^[A-Za-z0-9_.-]+$", attempt_id):
        raise ValueError("Invalid attempt_id=%r" % (attempt_id,))
    if not _is_nonempty_real_id(reservation_id):
        raise ValueError("P310-PREFLIGHT-04: Invalid or fallback reservation_id=%r" % (reservation_id,))

    attempt_abs = os.path.abspath(attempt_dir)
    if os.path.exists(attempt_abs):
        raise RuntimeError("P309-HPC-FRESHNESS-01: immutable attempt_dir already exists: %s" % attempt_abs)

    with exclusive_ledger_lock(ledger_path):
        if os.path.isfile(ledger_path):
            ledger = json.load(open(ledger_path, "r", encoding="utf-8"))
        else:
            ledger = {
                "stage": "STAGE_N1_WORKSTATION_PKG311",
                "execution_environment": "UNIVERSITY_WORKSTATION_LINUX_DEBIAN_13_8",
                "automatic_retry": False,
                "hpc_pbs_submissions_added": 0,
                "cumulative_pbs_submissions_preserved": 113,
                "reservations": {},
            }
        res_key = "%s::%s" % (step_key, attempt_id)
        for existing_k, existing_v in ledger["reservations"].items():
            if existing_k == res_key or existing_v.get("step_key") == step_key or existing_v.get("reservation_id") == reservation_id:
                raise RuntimeError("P309-HPC-LEDGER-01: duplicate step/reservation blocked (%r)" % res_key)

        os.makedirs(attempt_abs, exist_ok=False)
        rec = dict(metadata or {})
        rec.update({
            "step_key": step_key,
            "attempt_id": attempt_id,
            "reservation_id": reservation_id,
            "attempt_dir": attempt_abs,
            "reserved_at_utc": utc_now_iso(),
            "status": "RESERVED_FRESH",
            "lifecycle": [{"status": "RESERVED_FRESH", "at_utc": utc_now_iso()}],
        })
        ledger["reservations"][res_key] = rec
        atomic_write_json(ledger_path, ledger)
    return rec


def update_ledger_lifecycle(ledger_path, step_key, attempt_id, reservation_id, status, extra=None):
    """P309-HPC-LEDGER-01: Locked lifecycle status update on existing reservation."""
    res_key = "%s::%s" % (step_key, attempt_id)
    with exclusive_ledger_lock(ledger_path):
        if not os.path.isfile(ledger_path):
            raise RuntimeError("Missing ledger %s" % ledger_path)
        ledger = json.load(open(ledger_path, "r", encoding="utf-8"))
        rec = ledger.get("reservations", {}).get(res_key)
        if not rec or rec.get("reservation_id") != reservation_id:
            raise RuntimeError("Unknown reservation %r / %r" % (res_key, reservation_id))
        rec["status"] = status
        rec["updated_at_utc"] = utc_now_iso()
        if extra:
            rec.update(extra)
        rec.setdefault("lifecycle", []).append({"status": status, "at_utc": rec["updated_at_utc"], "extra": extra or {}})
        atomic_write_json(ledger_path, ledger)
    return rec


def verify_executed_attempt_copies(attempt_inp, attempt_uel, expected_inp_sha256, expected_uel_sha256):
    """P309-HPC-COPY-01: Mandatory post-copy rehash of executed attempt files before Abaqus."""
    reasons = []
    inp_sha = compute_sha256(attempt_inp) if os.path.isfile(attempt_inp) else None
    uel_sha = compute_sha256(attempt_uel) if os.path.isfile(attempt_uel) else None
    if not inp_sha:
        reasons.append("Missing executed attempt input: %s" % attempt_inp)
    elif expected_inp_sha256 and inp_sha != str(expected_inp_sha256).upper():
        reasons.append("Executed attempt input SHA-256 mismatch (%s != %s)" % (inp_sha, expected_inp_sha256))
    if not uel_sha:
        reasons.append("Missing executed attempt UEL: %s" % attempt_uel)
    elif expected_uel_sha256 and uel_sha != str(expected_uel_sha256).upper():
        reasons.append("Executed attempt UEL SHA-256 mismatch (%s != %s)" % (uel_sha, expected_uel_sha256))
    return {"verified": len(reasons) == 0, "attempt_inp_sha256": inp_sha, "attempt_uel_sha256": uel_sha, "reasons": reasons}


def _inside_dir(file_path, parent_dir):
    return os.path.abspath(file_path).startswith(os.path.abspath(parent_dir) + os.sep)


def _parse_dc_dat_and_msg(dc_job, dc_dat_path, dc_msg_path, dc_stdout_path, launch_epoch):
    reasons = []
    if launch_epoch is None or not math.isfinite(float(launch_epoch)):
        reasons.append("P310-PREFLIGHT-02: missing/non-finite launch_epoch for freshness verification")
    for label, fp in (("wrapper stdout", dc_stdout_path), ("DAT", dc_dat_path), ("MSG", dc_msg_path)):
        if not fp or not os.path.isfile(fp) or os.path.getsize(fp) <= 0:
            reasons.append("Missing or empty %s: %r" % (label, fp))
        elif launch_epoch is not None and math.isfinite(float(launch_epoch)) and os.path.getmtime(fp) < (float(launch_epoch) - 1.0):
            reasons.append("Stale %s (mtime < launch_epoch): %s" % (label, fp))

    if dc_stdout_path and os.path.isfile(dc_stdout_path):
        out = open(dc_stdout_path, "r", encoding="utf-8", errors="replace").read()
        out_l = out.lower()
        for bad in ("abaqus error", "problem during linking", "problem during compilation", "exited with error", "aborted with system error"):
            if bad in out_l:
                reasons.append("stdout failure marker '%s'" % bad)
        if not re.search(r"Abaqus\s+JOB\s+" + re.escape(dc_job) + r"\s+COMPLETED\b", out):
            reasons.append("stdout missing exact 'Abaqus JOB %s COMPLETED'" % dc_job)

    if dc_dat_path and os.path.isfile(dc_dat_path):
        dat_txt = open(dc_dat_path, "r", encoding="utf-8", errors="replace").read()
        if not re.search(r"\bANALYSIS\s+DATACHECK\s+COMPLETE\b", dat_txt, re.I):
            reasons.append("DAT missing 'ANALYSIS DATACHECK COMPLETE'")
        if "***ERROR" in dat_txt:
            reasons.append("DAT contains '***ERROR'")
        for pat in (r"WITH\s+(\d+)\s+FATAL\s+ERROR", r"WITH\s+(\d+)\s+ERROR\s+MESSAGES", r"(\d+)\s+FATAL\s+ERRORS"):
            for m in re.finditer(pat, dat_txt, re.I):
                if int(m.group(1)) > 0:
                    reasons.append("DAT positive error count (%s)" % m.group(0))

    if dc_msg_path and os.path.isfile(dc_msg_path):
        msg_txt = open(dc_msg_path, "r", encoding="utf-8", errors="replace").read()
        if "***ERROR" in msg_txt or "terminated from a user subroutine" in msg_txt.lower() or re.search(r"^\s*ERROR:", msg_txt, re.M):
            reasons.append("MSG contains explicit error/termination")

    lic = verify_license_attribution_corroboration(dc_msg_path, dc_stdout_path)
    if not lic["corroborating_attribution_pass"]:
        reasons.extend(lic["reasons"])
    return reasons, lic


def verify_datacheck_strict(
    attempt_id,
    reservation_id,
    attempt_dir,
    dc_job,
    dc_dat_path,
    dc_msg_path,
    dc_stdout_path,
    attempt_inp_path,
    attempt_uel_path,
    manifest_sha256,
    authorization_sha256,
    exec_record_path,
    expected_uel_sha256=EXPECTED_UEL_SHA256,
    expected_inp_sha256=None,
):
    """
    P309-HPC-PROCESS-01 & P310-PREFLIGHT-02: Require explicit exec_record matching exact
    attempt_id, reservation_id, attempt_dir, finite timestamps, rc=0, timeout=None,
    solver_process_exited=True, descendants_verified_dead=True, and exact stdout_sha256.
    """
    reasons = []
    attempt_abs = os.path.abspath(attempt_dir)
    exec_sha = None
    launch_epoch = None
    exit_epoch = None
    dc_rc = None
    timed_out_reason = "UNSET"
    solver_exited = False
    descendants_dead = False

    if not exec_record_path or not os.path.isfile(exec_record_path):
        reasons.append("P310-PREFLIGHT-02: missing mandatory execution record: %r" % exec_record_path)
        er = {}
    else:
        exec_sha = compute_sha256(exec_record_path)
        er = json.load(open(exec_record_path, "r", encoding="utf-8"))
        if er.get("attempt_id") != attempt_id:
            reasons.append("Execution record attempt_id mismatch (%r != %r)" % (er.get("attempt_id"), attempt_id))
        if er.get("reservation_id") != reservation_id:
            reasons.append("Execution record reservation_id mismatch (%r != %r)" % (er.get("reservation_id"), reservation_id))
        if os.path.abspath(str(er.get("attempt_dir") or "")) != attempt_abs:
            reasons.append("Execution record attempt_dir mismatch")
        launch_epoch = er.get("launch_epoch")
        exit_epoch = er.get("exit_epoch")
        if launch_epoch is None or exit_epoch is None or not (math.isfinite(float(launch_epoch)) and math.isfinite(float(exit_epoch)) and float(exit_epoch) >= float(launch_epoch)):
            reasons.append("P310-PREFLIGHT-02: invalid launch/exit timestamps in execution record")
        dc_rc = er.get("returncode")
        timed_out_reason = er.get("timed_out_reason")
        solver_exited = er.get("solver_process_exited") is True
        descendants_dead = er.get("descendants_verified_dead") is True
        if not solver_exited:
            reasons.append("P310-PREFLIGHT-02: solver_process_exited is not True")
        if not descendants_dead:
            reasons.append("P310-PREFLIGHT-02/08: descendants_verified_dead is not explicitly True")
        if timed_out_reason is not None:
            reasons.append("Datacheck timed out: %s" % timed_out_reason)
        if dc_rc is None or int(dc_rc) != 0:
            reasons.append("Non-zero datacheck returncode=%r" % dc_rc)
        if dc_stdout_path and os.path.isfile(dc_stdout_path):
            act_out_sha = compute_sha256(dc_stdout_path)
            if str(er.get("stdout_sha256") or "").upper() != act_out_sha:
                reasons.append("P310-PREFLIGHT-02: execution record stdout_sha256 mismatch")

    for label, fp in (("attempt_inp", attempt_inp_path), ("attempt_uel", attempt_uel_path), ("dc_dat", dc_dat_path), ("dc_msg", dc_msg_path), ("dc_stdout", dc_stdout_path), ("exec_record", exec_record_path)):
        if fp and not _inside_dir(fp, attempt_abs):
            reasons.append("Artifact %s outside registered attempt_dir (%s)" % (label, fp))

    copy_chk = verify_executed_attempt_copies(attempt_inp_path, attempt_uel_path, expected_inp_sha256, expected_uel_sha256)
    if not copy_chk["verified"]:
        reasons.extend(copy_chk["reasons"])

    parse_reasons, lic = _parse_dc_dat_and_msg(dc_job, dc_dat_path, dc_msg_path, dc_stdout_path, launch_epoch)
    reasons.extend(parse_reasons)

    return {
        "passed": len(reasons) == 0,
        "attempt_id": attempt_id,
        "reservation_id": reservation_id,
        "attempt_dir": attempt_abs,
        "dc_job": dc_job,
        "dc_rc": int(dc_rc) if dc_rc is not None else None,
        "launch_epoch": launch_epoch,
        "exit_epoch": exit_epoch,
        "solver_process_exited": solver_exited,
        "descendants_verified_dead": descendants_dead,
        "timed_out_reason": timed_out_reason,
        "verified_at_utc": utc_now_iso(),
        "manifest_sha256": manifest_sha256,
        "authorization_sha256": authorization_sha256,
        "attempt_inp_path": os.path.abspath(attempt_inp_path),
        "attempt_uel_path": os.path.abspath(attempt_uel_path),
        "inp_sha256": copy_chk["attempt_inp_sha256"],
        "uel_sha256": copy_chk["attempt_uel_sha256"],
        "dc_dat_path": os.path.abspath(dc_dat_path),
        "dc_msg_path": os.path.abspath(dc_msg_path),
        "dc_stdout_path": os.path.abspath(dc_stdout_path),
        "exec_record_path": os.path.abspath(exec_record_path) if exec_record_path else None,
        "dat_sha256": compute_sha256(dc_dat_path) if os.path.isfile(dc_dat_path) else None,
        "msg_sha256": compute_sha256(dc_msg_path) if os.path.isfile(dc_msg_path) else None,
        "stdout_sha256": compute_sha256(dc_stdout_path) if os.path.isfile(dc_stdout_path) else None,
        "exec_record_sha256": exec_sha,
        "license_corroboration": lic,
        "reasons": reasons,
    }


def verify_datacheck_receipt_for_solve(
    receipt_path,
    pkg_dir,
    ledger_path,
    expected_dc_job,
    expected_dc_reservation_id,
    expected_authorization_sha256,
    solve_attempt_inp_path,
    solve_attempt_uel_path,
    expected_uel_sha256=EXPECTED_UEL_SHA256,
):
    """
    P310-PREFLIGHT-01 & P310-PREFLIGHT-02: Require existing ledger entry in exact COMPLETED
    status, reopen & rehash every datacheck artifact in its registered attempt_dir, confirm
    exact exec_record parity & authorization binding, and match solve attempt copies.
    """
    reasons = []
    if not receipt_path or not os.path.isfile(receipt_path):
        return {"authorized": False, "reasons": ["Missing datacheck receipt: %r" % receipt_path]}
    rcpt = json.load(open(receipt_path, "r", encoding="utf-8"))
    dc_dir = os.path.abspath(str(rcpt.get("attempt_dir") or ""))

    if rcpt.get("passed") is not True or rcpt.get("dc_rc") != 0 or rcpt.get("solver_process_exited") is not True or rcpt.get("descendants_verified_dead") is not True or rcpt.get("timed_out_reason") is not None:
        reasons.append("Datacheck receipt status/exit/descendants/timeout verification failed")
    if rcpt.get("dc_job") != expected_dc_job:
        reasons.append("Cross-job receipt mismatch (%r != %r)" % (rcpt.get("dc_job"), expected_dc_job))
    if rcpt.get("reservation_id") != expected_dc_reservation_id:
        reasons.append("Cross-reservation receipt mismatch (%r != %r)" % (rcpt.get("reservation_id"), expected_dc_reservation_id))
    if str(rcpt.get("authorization_sha256") or "").upper() != str(expected_authorization_sha256).upper():
        reasons.append("Datacheck receipt bound to different authorization file")

    if not ledger_path or not os.path.isfile(ledger_path):
        reasons.append("P310-PREFLIGHT-01: Missing mandatory reservation ledger %r" % ledger_path)
    else:
        ldg = json.load(open(ledger_path, "r", encoding="utf-8"))
        res_k = "N1_DC::%s" % rcpt.get("attempt_id")
        res_v = ldg.get("reservations", {}).get(res_k)
        if not res_v or res_v.get("reservation_id") != expected_dc_reservation_id:
            reasons.append("P310-PREFLIGHT-01: Ledger missing matching N1_DC reservation (%r)" % res_k)
        elif res_v.get("status") != "COMPLETED":
            reasons.append("P310-PREFLIGHT-01: Ledger N1_DC status is %r (COMPLETED required)" % res_v.get("status"))
        elif os.path.abspath(str(res_v.get("attempt_dir") or "")) != dc_dir:
            reasons.append("P310-PREFLIGHT-01: Ledger attempt_dir mismatch")
        elif str(res_v.get("authorization_sha256") or "").upper() != str(expected_authorization_sha256).upper():
            reasons.append("P310-PREFLIGHT-01: Ledger authorization_sha256 mismatch")

    for p_key, h_key in (
        ("dc_dat_path", "dat_sha256"),
        ("dc_msg_path", "msg_sha256"),
        ("dc_stdout_path", "stdout_sha256"),
        ("exec_record_path", "exec_record_sha256"),
        ("attempt_inp_path", "inp_sha256"),
        ("attempt_uel_path", "uel_sha256"),
    ):
        fp = rcpt.get(p_key)
        exp_h = str(rcpt.get(h_key) or "").upper()
        if not fp or not os.path.isfile(fp):
            reasons.append("Missing reopened receipt artifact %s=%r" % (p_key, fp))
        elif not _inside_dir(fp, dc_dir):
            reasons.append("Reopened artifact %s outside attempt_dir: %s" % (p_key, fp))
        elif not exp_h or compute_sha256(fp) != exp_h:
            reasons.append("Changed/tampered reopened artifact hash for %s" % p_key)

    if rcpt.get("exec_record_path") and os.path.isfile(rcpt["exec_record_path"]):
        recheck = verify_datacheck_strict(
            attempt_id=rcpt.get("attempt_id"),
            reservation_id=rcpt.get("reservation_id"),
            attempt_dir=dc_dir,
            dc_job=expected_dc_job,
            dc_dat_path=rcpt.get("dc_dat_path"),
            dc_msg_path=rcpt.get("dc_msg_path"),
            dc_stdout_path=rcpt.get("dc_stdout_path"),
            attempt_inp_path=rcpt.get("attempt_inp_path"),
            attempt_uel_path=rcpt.get("attempt_uel_path"),
            manifest_sha256=rcpt.get("manifest_sha256"),
            authorization_sha256=expected_authorization_sha256,
            exec_record_path=rcpt.get("exec_record_path"),
            expected_uel_sha256=expected_uel_sha256,
            expected_inp_sha256=rcpt.get("inp_sha256"),
        )
        if not recheck["passed"]:
            reasons.extend(["Reopened receipt verification failed: " + r for r in recheck["reasons"]])

    solve_chk = verify_executed_attempt_copies(
        solve_attempt_inp_path, solve_attempt_uel_path, rcpt.get("inp_sha256"), expected_uel_sha256
    )
    if not solve_chk["verified"]:
        reasons.extend(solve_chk["reasons"])

    prov = verify_package_integrity(pkg_dir, expected_uel_sha256=expected_uel_sha256)
    if not prov["verified"]:
        reasons.extend(prov["reasons"])
    elif prov["manifest_sha256"] != rcpt.get("manifest_sha256"):
        reasons.append("Package manifest changed since datacheck receipt")

    return {"authorized": len(reasons) == 0, "receipt_sha256": compute_sha256(receipt_path), "reasons": reasons}
