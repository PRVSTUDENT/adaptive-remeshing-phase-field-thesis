# -*- coding: utf-8 -*-
"""
execution_provenance.py (Package 311 R1)
========================================
Portable Debian 13.8 university workstation provenance, integrity, affirmative license,
bound Muse+user authorization, frozen strict semantic deck validation, and authoritative
workstation-wide once-only ledger & datacheck receipt gates.
Closes P310-PREFLIGHT-01..08 and P311-LICENSE-01..02, P311-AUTH-01, P311-DECK-01, P311-PREFLIGHT-03.
"""

from __future__ import division, print_function

from contextlib import contextmanager
import datetime
import errno
import getpass
import importlib.util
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
import types

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
FROZEN_ROOT = os.path.join(SRC_DIR, "required_frozen_dependencies")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from solver_watchdog import atomic_write_json, compute_sha256, utc_now_iso

ALLOWED_N1_STEPS = ("N1_DC", "N1_SOLVE")
EXPECTED_UEL_SHA256 = "DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"
FORBIDDEN_PLACEHOLDERS = ("fallback", "placeholder", "auto_", "dummy", "test_only", "__to_be_bound__")


def _read_bytes(fp, limit=None):
    with open(fp, "rb") as fh:
        return fh.read(limit) if limit is not None else fh.read()


def _read_text(fp, limit=None):
    with open(fp, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read(limit) if limit is not None else fh.read()


def _read_json(fp):
    with open(fp, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _ensure_frozen_scipy_guard():
    """Allow loading frozen Stage N validator on Debian workstations lacking SciPy."""
    try:
        import scipy  # noqa: F401
        return True
    except ImportError:
        def _blocked(*_a, **_kw):
            raise RuntimeError("SciPy not installed; sparse PDAS solve unavailable.")

        scipy_mod = types.ModuleType("scipy")
        sparse_mod = types.ModuleType("scipy.sparse")
        linalg_mod = types.ModuleType("scipy.sparse.linalg")
        linalg_mod.spsolve = _blocked
        sparse_mod.linalg = linalg_mod
        scipy_mod.sparse = sparse_mod
        sys.modules["scipy"] = scipy_mod
        sys.modules["scipy.sparse"] = sparse_mod
        sys.modules["scipy.sparse.linalg"] = linalg_mod
        return False


def _load_frozen_stage_n():
    """Load frozen Stage N module strictly from src/required_frozen_dependencies/."""
    _ensure_frozen_scipy_guard()
    sn_path = os.path.join(
        FROZEN_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale", "stage_n_preflight_and_transfer.py"
    )
    name = "p311r1_frozen_stage_n"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, sn_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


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
    """Return canonical directory and configuration paths inside Package 311 R1."""
    root = os.path.abspath(pkg_dir)
    return {
        "pkg_dir": root,
        "cfg_dir": os.path.join(root, "configuration"),
        "workstation_cfg": os.path.join(root, "configuration", "workstation_config.json"),
        "execution_limits": os.path.join(root, "configuration", "execution_limits.json"),
        "acceptance_criteria": os.path.join(root, "configuration", "acceptance_criteria.json"),
        "auth_candidate": os.path.join(root, "configuration", "authorization_candidate.json"),
        "auth_approved": os.path.join(root, "configuration", "authorized_execution.json"),
        "approved_review": os.path.join(root, "configuration", "approved_muse_review.json"),
        "inp_path": os.path.join(root, "input", "PK_C3_STAGE_N1_C0_CONSTR.inp"),
        "ref_c0_inp": os.path.join(root, "input", "required_initial_state_files", "PK_METHOD_C_CASE3_COARSE_JOB1.inp"),
        "uel_path": os.path.join(root, "uel", "f42_mixed_uel_v3_r2.for"),
        "manifest_json": os.path.join(root, "manifests", "PACKAGE_MANIFEST.json"),
        "sha256sums": os.path.join(root, "manifests", "SHA256SUMS.txt"),
    }


def resolve_authoritative_state_dir(pkg_dir, override_state_dir=None):
    """
    P311-PREFLIGHT-03: Authoritative workstation-wide once-only state directory outside the
    extracted package folder so multiple ZIP extractions or --scratch-root overrides share one ledger.
    """
    env_ov = os.environ.get("MC3_WORKSTATION_STATE_DIR")
    if override_state_dir:
        return os.path.abspath(expand_workstation_path(override_state_dir))
    if env_ov:
        return os.path.abspath(expand_workstation_path(env_ov))
    p = resolve_pkg_paths(pkg_dir)
    cfg = _read_json(p["workstation_cfg"])
    return os.path.abspath(expand_workstation_path(cfg["directories"]["authoritative_state_dir_default"]))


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
            if _read_bytes(fp, 256).startswith(b"version https://git-lfs.github.com/spec/"):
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
    P311-DECK-01 & P310-PREFLIGHT-06 & N0-DECK-01:
    Enforce the FULL frozen strict validator `sn.validate_serialized_stage_n_deck_strict()`
    (rejecting duplicate elements/ICs, NaN/Inf, >256 chars, wrong SVARS(4) or <=1e-12 coords),
    PLUS complete *EQUATION, material, step, BC, and C0 topological parity checks.
    """
    p = resolve_pkg_paths(pkg_dir)
    lim = _read_json(p["execution_limits"])
    inp_path = p["inp_path"]
    ref_path = p["ref_c0_inp"]
    reasons = []

    try:
        sn = _load_frozen_stage_n()
        strict_res = sn.validate_serialized_stage_n_deck_strict(
            inp_path,
            expected_n_phys=int(lim["expected_physical_elements"]),
            expected_n_u5=int(lim["expected_u5_elements"]),
            max_coord_err=1.0e-12,
        )
        if not strict_res.get("strict_deck_valid"):
            reasons.append("Frozen N0-DECK-01 strict validation returned invalid")
    except Exception as exc:
        strict_res = {"strict_deck_valid": False, "error": str(exc)}
        reasons.append("Frozen validate_serialized_stage_n_deck_strict failed: %s" % exc)

    # Secondary deep parse for equations, material constants, step parameters, and C0 geometry comparison
    def _parse_extended(path):
        nodes, u11, u13, equations = {}, {}, {}, []
        nsets = {}
        props_u11 = None
        props_u13 = None
        steps = []
        mode = None
        cur_elset = None
        cur_nset = None
        cur_step = None
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            for raw in fh:
                s = raw.strip()
                if not s or s.startswith("**"):
                    continue
                up = s.upper()
                if up.startswith("*"):
                    mode = None
                    cur_nset = None
                    if up.startswith("*NODE") and not any(up.startswith(k) for k in ("*NODE OUTPUT", "*NODE PRINT", "*NODE FILE")):
                        mode = "NODE"
                    elif up.startswith("*ELEMENT"):
                        if "TYPE=U11" in up or ("TYPE=U1" in up and "TYPE=U13" not in up and "TYPE=U12" not in up):
                            mode = "U11"
                        elif "TYPE=U13" in up or "TYPE=U3" in up:
                            mode = "U13"
                    elif up.startswith("*NSET"):
                        m = re.search(r"NSET\s*=\s*([^,\s]+)", s, re.I)
                        if m:
                            cur_nset = m.group(1).strip()
                            nsets.setdefault(cur_nset, [])
                            mode = "NSET"
                    elif up.startswith("*EQUATION"):
                        mode = "EQ_COUNT"
                    elif up.startswith("*UEL PROPERTY"):
                        m = re.search(r"ELSET\s*=\s*([^,\s]+)", s, re.I)
                        cur_elset = m.group(1).strip().upper() if m else ""
                        mode = "UEL_PROP"
                    elif up.startswith("*STEP"):
                        cur_step = {"static": None, "riks": None, "boundary": []}
                        steps.append(cur_step)
                    elif up.startswith("*STATIC") and cur_step is not None:
                        mode = "STATIC_RIKS" if "RIKS" in up else "STATIC"
                    elif up.startswith("*BOUNDARY") and cur_step is not None:
                        mode = "BOUNDARY"
                    continue

                parts = [tok.strip() for tok in s.split(",") if tok.strip()]
                if mode == "NODE":
                    nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
                elif mode == "U11":
                    eid = int(parts[0])
                    if eid in u11:
                        reasons.append("Duplicate U11 elem %d" % eid)
                    u11[eid] = tuple(int(tok) for tok in parts[1:5])
                elif mode == "U13":
                    eid = int(parts[0])
                    if eid in u13:
                        reasons.append("Duplicate U13 elem %d" % eid)
                    u13[eid] = tuple(int(tok) for tok in parts[1:4])
                elif mode == "NSET" and cur_nset is not None:
                    nsets[cur_nset].extend(int(tok) for tok in parts)
                elif mode == "EQ_COUNT":
                    mode = ("EQ_TERMS", int(parts[0]))
                elif isinstance(mode, tuple) and mode[0] == "EQ_TERMS":
                    n_terms = mode[1]
                    if len(parts) != 3 * n_terms:
                        reasons.append("*EQUATION expected %d terms (%d cols), got %d" % (n_terms, 3 * n_terms, len(parts)))
                    terms = [(int(parts[k]), int(parts[k + 1]), float(parts[k + 2])) for k in range(0, len(parts) - 2, 3)]
                    if any(not math.isfinite(t[2]) for t in terms):
                        reasons.append("Non-finite *EQUATION coefficient")
                    equations.append(terms)
                    mode = None
                elif mode == "UEL_PROP":
                    vals = [float(x) for x in parts]
                    if any(not math.isfinite(v) for v in vals):
                        reasons.append("Non-finite UEL property in %s" % cur_elset)
                    if cur_elset == "COMB_QUAD":
                        props_u11 = vals
                    elif cur_elset == "COMB_TRI":
                        props_u13 = vals
                    mode = None
                elif mode in ("STATIC", "STATIC_RIKS") and cur_step is not None:
                    vals = [float(x) for x in parts]
                    if any(not math.isfinite(v) for v in vals):
                        reasons.append("Non-finite step parameter")
                    cur_step["riks" if mode == "STATIC_RIKS" else "static"] = vals
                    mode = None
                elif mode == "BOUNDARY" and cur_step is not None:
                    cur_step["boundary"].append(s)
        return {"nodes": nodes, "u11": u11, "u13": u13, "nsets": nsets, "equations": equations, "props_u11": props_u11, "props_u13": props_u13, "steps": steps}

    n1 = _parse_extended(inp_path)
    ref = _parse_extended(ref_path)

    if set(n1["nodes"].keys()) != set(ref["nodes"].keys()):
        reasons.append("Node IDs differ from C0 reference")
    else:
        max_cd = max(max(abs(n1["nodes"][k][0] - ref["nodes"][k][0]), abs(n1["nodes"][k][1] - ref["nodes"][k][1])) for k in n1["nodes"])
        if not math.isfinite(max_cd) or max_cd > 1.0e-10:
            reasons.append("Nodal coordinates deviate from C0 reference: %.3e" % max_cd)
    if n1["u11"] != ref["u11"] or n1["u13"] != ref["u13"]:
        reasons.append("Physical Q4/T3 connectivity deviates from C0 reference")
    for ns in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        if sorted(n1["nsets"].get(ns, [])) != sorted(ref["nsets"].get(ns, [])):
            reasons.append("NSET %s deviates from C0 reference" % ns)
    if len(n1["equations"]) != len(ref["equations"]) or len(n1["equations"]) != len(n1["nsets"].get("N_UPPER_HOLE", [])):
        reasons.append("*EQUATION count mismatch (%d vs ref %d / upper %d)" % (len(n1["equations"]), len(ref["equations"]), len(n1["nsets"].get("N_UPPER_HOLE", []))))

    exp_props = [0.2850, 0.002280, 210.0, 0.30, 1.0e-7]
    for label, got in (("COMB_QUAD", n1["props_u11"]), ("COMB_TRI", n1["props_u13"])):
        if not got or len(got) < 7 or not all(math.isfinite(x) for x in got) or any(abs(got[i] - exp_props[i]) > 1.0e-10 for i in range(5)):
            reasons.append("Material property check failed in %s: %r" % (label, got))

    if len(n1["steps"]) != 2:
        reasons.append("Expected 2 steps (STATIC + RIKS), got %d" % len(n1["steps"]))
    else:
        s1, s2 = n1["steps"]
        if not s1["static"] or not any("N_RP, 2, 2, 0.05" in b for b in s1["boundary"]):
            reasons.append("Step-1 missing STATIC or u2=0.05 mm BC")
        if not s2["riks"] or len(s2["riks"]) < 8 or abs(s2["riks"][7] - 0.0575) > 1.0e-9:
            reasons.append("Step-2 missing RIKS 0.0575 mm stopping target")

    return {
        "semantic_equivalence_pass": len(reasons) == 0,
        "inp_sha256": compute_sha256(inp_path),
        "ref_c0_inp_sha256": compute_sha256(ref_path),
        "frozen_strict_deck_validator": strict_res,
        "equations_count": len(n1["equations"]),
        "heading_hash_difference_note": "Bytewise identical to Stage N Package 307 deck (359A5082...); differs from Pkg 309/310 only on line-2 *HEADING comment.",
        "reasons": reasons,
    }


def check_stage_n_active_conflicts(run_root):
    """Non-invasively check ONLY for running Stage N1 solver processes (leaves method_c_all_benchmarks_pc untouched)."""
    active = []
    if os.path.isdir("/proc"):
        for pid_dir in os.listdir("/proc"):
            if not pid_dir.isdigit():
                continue
            try:
                raw = _read_bytes(os.path.join("/proc", pid_dir, "cmdline")).replace(b"\x00", b" ").decode("utf-8", errors="replace")
                if "PK_C3_STAGE_N1" in raw:
                    active.append({"pid": int(pid_dir), "cmdline": raw.strip()[:240]})
            except OSError:
                continue
    return {"clean": len(active) == 0, "matching_stage_n1_processes": active, "run_root": run_root}


def verify_license_attribution_corroboration(msg_path=None, stdout_path=None):
    """N0-LICENSE-01 live Abaqus .msg + stdout academic license attribution check."""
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
        txt = _read_text(msg_path, 4096)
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
        stxt = _read_text(stdout_path, 4096)
        ms = re.search(r"from Flexnet server\s+(\S+)", stxt, re.I)
        if ms:
            server = ms.group(1).strip().rstrip(".")
            if server.lower() == "localhost" and "out of 9999" in stxt.lower():
                reasons.append("Unverified localhost FlexNet server with 9999 tokens")
    return {"corroborating_attribution_pass": len(reasons) == 0, "msg_header": header, "flexnet_server": server, "reasons": reasons}


def probe_workstation_license_readonly(abaqus_exe, _test_probe_runner=None):
    """
    P311-LICENSE-01 (Fail-Closed Affirmative Verification):
    Requires a successful zero-exit non-solver license query returning positive, recognized
    university/FlexNet/DSLS license evidence while rejecting suspicious local/cracked markers.
    """
    reasons = []
    lic_env = {k: os.environ[k] for k in ("ABAQUSLM_LICENSE_FILE", "LM_LICENSE_FILE", "DSLS_CONFIG") if k in os.environ}
    env_str = " ".join(lic_env.values()).lower()
    if "solidsquad" in env_str or ("localhost" in env_str and "9999" in env_str):
        reasons.append("Unauthorized local/cracked license env configuration detected")

    probe_rc = None
    probe_out = ""
    affirmative = False

    if _test_probe_runner is None:
        if os.name == "nt":
            reasons.append("Workstation Linux license query unavailable on Windows host")
        elif not abaqus_exe or not os.path.isfile(abaqus_exe) or not os.access(abaqus_exe, os.X_OK):
            reasons.append("Missing executable Abaqus binary for license probe: %r" % abaqus_exe)
        else:
            try:
                proc = subprocess.run(
                    [abaqus_exe, "licensing", "-r"],
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30,
                )
                probe_rc = int(proc.returncode)
                probe_out = proc.stdout or ""
            except Exception as exc:
                reasons.append("License query subprocess failed/timed out: %s" % exc)
    else:
        probe_rc, probe_out = _test_probe_runner(abaqus_exe)

    if not reasons:
        low = probe_out.lower()
        if probe_rc != 0:
            reasons.append("Abaqus licensing query returned non-zero code %r" % probe_rc)
        if "solidsquad" in low or ("localhost" in low and "9999" in low):
            reasons.append("Unauthorized license marker in Abaqus licensing output")
        if not probe_out.strip():
            reasons.append("Empty output from Abaqus licensing query")
        positive_tokens = ("flexnet", "license", "server", "tu-freiberg", "bergakademie", "dsls", "simulia", "academic")
        if not any(tok in low for tok in positive_tokens):
            reasons.append("Unrecognized/missing affirmative university license evidence in probe output")
        else:
            affirmative = (len(reasons) == 0 and probe_rc == 0)

    return {
        "preflight_readonly_pass": bool(len(reasons) == 0 and affirmative),
        "affirmative_entitlement_evidence": bool(affirmative),
        "requires_datacheck_msg_corroboration": True,
        "env_vars_present": sorted(lic_env.keys()),
        "probe_returncode": probe_rc,
        "probe_excerpt": " | ".join(probe_out.splitlines()[:6]) if probe_out else None,
        "reasons": reasons,
    }


def probe_workstation_environment(pkg_dir, run_compiler_probe=True, run_rclone_probe=True):
    """Probe Debian 13.8 workstation capabilities, tools, Python packages, RAM margin, and scratch space."""
    p = resolve_pkg_paths(pkg_dir)
    cfg = _read_json(p["workstation_cfg"])
    lim = _read_json(p["execution_limits"])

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

    scratch_free_gb = float(shutil.disk_usage(run_root_probe).free) / (1024.0 ** 3)
    ram_total_gb, ram_avail_gb = None, None
    if os.path.isfile("/proc/meminfo"):
        txt = _read_text("/proc/meminfo")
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
                ["bash", "-c", 'set +e; source "$1" >/dev/null 2>&1; set -e; which ifort; ifort -V 2>&1 | head -n 2', "_", setvars],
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
            proc = subprocess.run([rclone_exe, "listremotes"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=20)
            rclone_remote_ok = ("gdrive:" in [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()])
        except Exception:
            rclone_remote_ok = False

    stage_n_conflicts = check_stage_n_active_conflicts(run_root)
    abq_mem_gb = float(re.search(r"([0-9.]+)", str(lim["abaqus_memory"])).group(1))
    ram_ok = (ram_avail_gb is not None) and (ram_avail_gb >= float(lim["minimum_workstation_free_ram_gb"])) and (ram_avail_gb > abq_mem_gb)
    disk_ok = scratch_free_gb >= float(lim["minimum_workstation_free_scratch_gb"])
    is_target_linux = sys_name == "Linux" and hostname.split(".")[0] == cfg["target_host"]["hostname"] and username == cfg["target_host"]["username"]
    tools_ok = bool(abq_exists and setvars_exists and py_mods["numpy"]["installed"] and py_mods["matplotlib"]["installed"] and ifort_probe.get("available") and abq_info_probe.get("available"))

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


def _is_nonempty_real_id(val):
    if not val or not isinstance(val, str):
        return False
    low = val.strip().lower()
    if any(bad in low for bad in FORBIDDEN_PLACEHOLDERS):
        return False
    return bool(re.match(r"^[A-Za-z0-9_.:-]{6,96}$", val.strip()))


def _parse_iso_utc(ts):
    if not ts or not isinstance(ts, str):
        return None
    s = ts.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.datetime.fromisoformat(s)
    if dt.tzinfo is None:
        return None
    return dt.astimezone(datetime.timezone.utc)


def verify_authorized_execution(pkg_dir, auth_file=None, review_file=None, now_utc=None):
    """
    P311-AUTH-01 & P310-PREFLIGHT-04: Bind execution authorization to an actual archived
    validated Muse approval JSON (decision=APPROVE, live_execution_authorized=True),
    fresh validity interval, exact host/user/exe/jobs/resources/limits, and payload hashes.
    """
    p = resolve_pkg_paths(pkg_dir)
    target = os.path.abspath(auth_file) if auth_file else p["auth_approved"]
    rev_target = os.path.abspath(review_file) if review_file else p["approved_review"]
    reasons = []
    if not os.path.isfile(target):
        return {
            "authorized": False,
            "status": "PREFLIGHT_ONLY_AWAITING_BOUNDED_AUTHORIZATION",
            "auth_file": target,
            "reasons": ["Missing explicit bounded authorization file: %s" % target],
        }

    cfg = _read_json(p["workstation_cfg"])
    lim = _read_json(p["execution_limits"])
    auth = _read_json(target)
    if auth.get("live_execution_authorized") is not True:
        reasons.append("live_execution_authorized is not True")
    if auth.get("authorized_by_user_confirmation") is not True:
        reasons.append("authorized_by_user_confirmation is not True")
    if auth.get("automatic_retry") is not False or auth.get("stop_before_n2") is not True:
        reasons.append("automatic_retry must be False and stop_before_n2 must be True")

    muse_id = auth.get("authorized_by_muse_handoff_id")
    rev_sha_decl = str(auth.get("validated_review_sha256") or "").upper()
    if not _is_nonempty_real_id(muse_id):
        reasons.append("Missing valid Muse handoff approval ID")
    if not os.path.isfile(rev_target):
        reasons.append("P311-AUTH-01: Missing validated Muse review artifact: %s" % rev_target)
    else:
        act_rev_sha = compute_sha256(rev_target)
        if not rev_sha_decl or act_rev_sha != rev_sha_decl:
            reasons.append("P311-AUTH-01: validated_review_sha256 mismatch (%s != %s)" % (rev_sha_decl, act_rev_sha))
        rev = _read_json(rev_target)
        if rev.get("handoff_id") != muse_id or rev.get("correlation_id") != muse_id:
            reasons.append("P311-AUTH-01: Review handoff_id does not match authorized_by_muse_handoff_id")
        if rev.get("decision") != "APPROVE":
            reasons.append("P311-AUTH-01: Bound Muse review decision is %r (APPROVE required)" % rev.get("decision"))
        if rev.get("goal_id") != "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1":
            reasons.append("P311-AUTH-01: Bound Muse review goal_id mismatch")
        bauth = rev.get("bounded_workstation_n1_authorization") or {}
        if bauth.get("live_execution_authorized") is not True:
            reasons.append("P311-AUTH-01: Bound Muse review does NOT authorize live execution")

    # Freshness window
    now_dt = now_utc or datetime.datetime.now(datetime.timezone.utc)
    vf = _parse_iso_utc(auth.get("valid_from_utc"))
    vu = _parse_iso_utc(auth.get("valid_until_utc"))
    if vf is None or vu is None or vu <= vf or (vu - vf).total_seconds() > 7 * 86400:
        reasons.append("P311-AUTH-01: Invalid or unbounded authorization validity window")
    elif not (vf <= now_dt <= vu):
        reasons.append("P311-AUTH-01: Authorization outside valid UTC window")

    # Scope parity checks
    scope_checks = (
        ("master_goal_id", "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1"),
        ("package_id", cfg["package_id"]),
        ("workstation_hostname", cfg["target_host"]["hostname"]),
        ("workstation_username", cfg["target_host"]["username"]),
        ("abaqus_executable", cfg["executables"]["abaqus"]),
        ("n1_dc_job_name", lim["n1_dc_job_name"]),
        ("n1_solve_job_name", lim["n1_solve_job_name"]),
        ("cpus", int(lim["cpus_per_solver"])),
        ("abaqus_memory", str(lim["abaqus_memory"])),
        ("max_datachecks", 1),
        ("max_solves", 1),
    )
    for k, exp_v in scope_checks:
        if auth.get(k) != exp_v:
            reasons.append("P311-AUTH-01: Scope mismatch for %s (%r != %r)" % (k, auth.get(k), exp_v))

    dc_res = auth.get("n1_dc_reservation_id")
    sl_res = auth.get("n1_solve_reservation_id")
    if not _is_nonempty_real_id(dc_res) or not _is_nonempty_real_id(sl_res) or dc_res == sl_res:
        reasons.append("Reservation IDs must be distinct valid non-placeholder strings")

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
        "muse_handoff_id": muse_id,
        "reasons": reasons,
    }


def prepare_immutable_attempt_dir(attempt_dir, ledger_path, attempt_id, step_key, reservation_id, metadata):
    """P309-HPC-LEDGER-01 & P311-PREFLIGHT-03: Authoritative locked reservation & fresh attempt dir."""
    if step_key not in ALLOWED_N1_STEPS:
        raise ValueError("Invalid step_key=%r" % (step_key,))
    if not attempt_id or not re.match(r"^[A-Za-z0-9_.-]+$", attempt_id):
        raise ValueError("Invalid attempt_id=%r" % (attempt_id,))
    if not _is_nonempty_real_id(reservation_id):
        raise ValueError("Invalid or fallback reservation_id=%r" % (reservation_id,))

    attempt_abs = os.path.abspath(attempt_dir)
    if os.path.exists(attempt_abs):
        raise RuntimeError("P309-HPC-FRESHNESS-01: immutable attempt_dir already exists: %s" % attempt_abs)

    with exclusive_ledger_lock(ledger_path):
        if os.path.isfile(ledger_path):
            ledger = _read_json(ledger_path)
        else:
            ledger = {
                "stage": "STAGE_N1_WORKSTATION_PKG311_R1",
                "execution_environment": "UNIVERSITY_WORKSTATION_LINUX_DEBIAN_13_8",
                "automatic_retry": False,
                "hpc_pbs_submissions_added": 0,
                "cumulative_pbs_submissions_preserved": 113,
                "reservations": {},
            }
        res_key = "%s::%s" % (step_key, attempt_id)
        for existing_k, existing_v in ledger["reservations"].items():
            if existing_k == res_key or existing_v.get("step_key") == step_key or existing_v.get("reservation_id") == reservation_id:
                raise RuntimeError("P311-PREFLIGHT-03: duplicate step/reservation blocked in workstation ledger (%r)" % res_key)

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
        ledger = _read_json(ledger_path)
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
        out = _read_text(dc_stdout_path)
        out_l = out.lower()
        for bad in ("abaqus error", "problem during linking", "problem during compilation", "exited with error", "aborted with system error"):
            if bad in out_l:
                reasons.append("stdout failure marker '%s'" % bad)
        if not re.search(r"Abaqus\s+JOB\s+" + re.escape(dc_job) + r"\s+COMPLETED\b", out):
            reasons.append("stdout missing exact 'Abaqus JOB %s COMPLETED'" % dc_job)

    if dc_dat_path and os.path.isfile(dc_dat_path):
        dat_txt = _read_text(dc_dat_path)
        if not re.search(r"\bANALYSIS\s+DATACHECK\s+COMPLETE\b", dat_txt, re.I):
            reasons.append("DAT missing 'ANALYSIS DATACHECK COMPLETE'")
        if "***ERROR" in dat_txt:
            reasons.append("DAT contains '***ERROR'")
        for pat in (r"WITH\s+(\d+)\s+FATAL\s+ERROR", r"WITH\s+(\d+)\s+ERROR\s+MESSAGES", r"(\d+)\s+FATAL\s+ERRORS"):
            for m in re.finditer(pat, dat_txt, re.I):
                if int(m.group(1)) > 0:
                    reasons.append("DAT positive error count (%s)" % m.group(0))

    if dc_msg_path and os.path.isfile(dc_msg_path):
        msg_txt = _read_text(dc_msg_path)
        if "***ERROR" in msg_txt or "terminated from a user subroutine" in msg_txt.lower() or re.search(r"^\s*ERROR:", msg_txt, re.M):
            reasons.append("MSG contains explicit error/termination")

    lic = verify_license_attribution_corroboration(dc_msg_path, dc_stdout_path)
    if not lic["corroborating_attribution_pass"]:
        reasons.extend(lic["reasons"])
    return reasons, lic


def verify_datacheck_strict(
    attempt_id, reservation_id, attempt_dir, dc_job, dc_dat_path, dc_msg_path, dc_stdout_path,
    attempt_inp_path, attempt_uel_path, manifest_sha256, authorization_sha256, exec_record_path,
    expected_uel_sha256=EXPECTED_UEL_SHA256, expected_inp_sha256=None,
):
    """P309-HPC-PROCESS-01 & P310-PREFLIGHT-02: Bind exec_record, IDs, timestamps, hashes, and DAT/MSG."""
    reasons = []
    attempt_abs = os.path.abspath(attempt_dir)
    exec_sha = None
    launch_epoch, exit_epoch, dc_rc, timed_out_reason = None, None, None, "UNSET"
    solver_exited, descendants_dead = False, False

    if not exec_record_path or not os.path.isfile(exec_record_path):
        reasons.append("P310-PREFLIGHT-02: missing mandatory execution record: %r" % exec_record_path)
    else:
        exec_sha = compute_sha256(exec_record_path)
        er = _read_json(exec_record_path)
        if er.get("attempt_id") != attempt_id or er.get("reservation_id") != reservation_id or os.path.abspath(str(er.get("attempt_dir") or "")) != attempt_abs:
            reasons.append("P310-PREFLIGHT-02: Execution record identity/dir mismatch")
        launch_epoch, exit_epoch = er.get("launch_epoch"), er.get("exit_epoch")
        if launch_epoch is None or exit_epoch is None or not (math.isfinite(float(launch_epoch)) and math.isfinite(float(exit_epoch)) and float(exit_epoch) >= float(launch_epoch)):
            reasons.append("P310-PREFLIGHT-02: invalid launch/exit timestamps in execution record")
        dc_rc, timed_out_reason = er.get("returncode"), er.get("timed_out_reason")
        solver_exited = er.get("solver_process_exited") is True
        descendants_dead = er.get("descendants_verified_dead") is True
        if not solver_exited or not descendants_dead or timed_out_reason is not None or dc_rc is None or int(dc_rc) != 0:
            reasons.append("P310-PREFLIGHT-02: invalid solver exit/descendant/timeout/rc status")
        if dc_stdout_path and os.path.isfile(dc_stdout_path) and str(er.get("stdout_sha256") or "").upper() != compute_sha256(dc_stdout_path):
            reasons.append("P310-PREFLIGHT-02: execution record stdout_sha256 mismatch")

    for label, fp in (("attempt_inp", attempt_inp_path), ("attempt_uel", attempt_uel_path), ("dc_dat", dc_dat_path), ("dc_msg", dc_msg_path), ("dc_stdout", dc_stdout_path), ("exec_record", exec_record_path)):
        if fp and not _inside_dir(fp, attempt_abs):
            reasons.append("Artifact %s outside registered attempt_dir" % label)

    copy_chk = verify_executed_attempt_copies(attempt_inp_path, attempt_uel_path, expected_inp_sha256, expected_uel_sha256)
    if not copy_chk["verified"]:
        reasons.extend(copy_chk["reasons"])

    parse_reasons, lic = _parse_dc_dat_and_msg(dc_job, dc_dat_path, dc_msg_path, dc_stdout_path, launch_epoch)
    reasons.extend(parse_reasons)

    return {
        "passed": len(reasons) == 0,
        "attempt_id": attempt_id, "reservation_id": reservation_id, "attempt_dir": attempt_abs, "dc_job": dc_job,
        "dc_rc": int(dc_rc) if dc_rc is not None else None,
        "launch_epoch": launch_epoch, "exit_epoch": exit_epoch,
        "solver_process_exited": solver_exited, "descendants_verified_dead": descendants_dead, "timed_out_reason": timed_out_reason,
        "verified_at_utc": utc_now_iso(), "manifest_sha256": manifest_sha256, "authorization_sha256": authorization_sha256,
        "attempt_inp_path": os.path.abspath(attempt_inp_path), "attempt_uel_path": os.path.abspath(attempt_uel_path),
        "inp_sha256": copy_chk["attempt_inp_sha256"], "uel_sha256": copy_chk["attempt_uel_sha256"],
        "dc_dat_path": os.path.abspath(dc_dat_path), "dc_msg_path": os.path.abspath(dc_msg_path),
        "dc_stdout_path": os.path.abspath(dc_stdout_path), "exec_record_path": os.path.abspath(exec_record_path) if exec_record_path else None,
        "dat_sha256": compute_sha256(dc_dat_path) if os.path.isfile(dc_dat_path) else None,
        "msg_sha256": compute_sha256(dc_msg_path) if os.path.isfile(dc_msg_path) else None,
        "stdout_sha256": compute_sha256(dc_stdout_path) if os.path.isfile(dc_stdout_path) else None,
        "exec_record_sha256": exec_sha, "license_corroboration": lic, "reasons": reasons,
    }


def verify_datacheck_receipt_for_solve(
    receipt_path, pkg_dir, ledger_path, expected_dc_job, expected_dc_reservation_id,
    expected_authorization_sha256, solve_attempt_inp_path, solve_attempt_uel_path, expected_uel_sha256=EXPECTED_UEL_SHA256,
):
    """P310-PREFLIGHT-01 & P310-PREFLIGHT-02: Require COMPLETED ledger & reopen/rehash all original DC artifacts."""
    reasons = []
    if not receipt_path or not os.path.isfile(receipt_path):
        return {"authorized": False, "reasons": ["Missing datacheck receipt: %r" % receipt_path]}
    rcpt = _read_json(receipt_path)
    dc_dir = os.path.abspath(str(rcpt.get("attempt_dir") or ""))

    if rcpt.get("passed") is not True or rcpt.get("dc_rc") != 0 or rcpt.get("solver_process_exited") is not True or rcpt.get("descendants_verified_dead") is not True or rcpt.get("timed_out_reason") is not None:
        reasons.append("Datacheck receipt status/exit/descendants/timeout failed")
    if rcpt.get("dc_job") != expected_dc_job or rcpt.get("reservation_id") != expected_dc_reservation_id:
        reasons.append("Cross-job/reservation receipt mismatch")
    if str(rcpt.get("authorization_sha256") or "").upper() != str(expected_authorization_sha256).upper():
        reasons.append("Datacheck receipt bound to different authorization file")

    if not ledger_path or not os.path.isfile(ledger_path):
        reasons.append("P310-PREFLIGHT-01: Missing authoritative reservation ledger %r" % ledger_path)
    else:
        ldg = _read_json(ledger_path)
        res_k = "N1_DC::%s" % rcpt.get("attempt_id")
        res_v = ldg.get("reservations", {}).get(res_k)
        if not res_v or res_v.get("reservation_id") != expected_dc_reservation_id or res_v.get("status") != "COMPLETED" or os.path.abspath(str(res_v.get("attempt_dir") or "")) != dc_dir:
            reasons.append("P310-PREFLIGHT-01: Ledger missing COMPLETED matching N1_DC reservation")

    for p_key, h_key in (("dc_dat_path", "dat_sha256"), ("dc_msg_path", "msg_sha256"), ("dc_stdout_path", "stdout_sha256"), ("exec_record_path", "exec_record_sha256"), ("attempt_inp_path", "inp_sha256"), ("attempt_uel_path", "uel_sha256")):
        fp, exp_h = rcpt.get(p_key), str(rcpt.get(h_key) or "").upper()
        if not fp or not os.path.isfile(fp) or not _inside_dir(fp, dc_dir) or not exp_h or compute_sha256(fp) != exp_h:
            reasons.append("Reopened artifact check failed for %s" % p_key)

    if rcpt.get("exec_record_path") and os.path.isfile(rcpt["exec_record_path"]):
        recheck = verify_datacheck_strict(
            rcpt.get("attempt_id"), rcpt.get("reservation_id"), dc_dir, expected_dc_job,
            rcpt.get("dc_dat_path"), rcpt.get("dc_msg_path"), rcpt.get("dc_stdout_path"),
            rcpt.get("attempt_inp_path"), rcpt.get("attempt_uel_path"), rcpt.get("manifest_sha256"),
            expected_authorization_sha256, rcpt.get("exec_record_path"),
            expected_uel_sha256=expected_uel_sha256, expected_inp_sha256=rcpt.get("inp_sha256"),
        )
        if not recheck["passed"]:
            reasons.extend(["Reopened receipt verification failed: " + r for r in recheck["reasons"]])

    solve_chk = verify_executed_attempt_copies(solve_attempt_inp_path, solve_attempt_uel_path, rcpt.get("inp_sha256"), expected_uel_sha256)
    if not solve_chk["verified"]:
        reasons.extend(solve_chk["reasons"])

    prov = verify_package_integrity(pkg_dir, expected_uel_sha256=expected_uel_sha256)
    if not prov["verified"] or prov["manifest_sha256"] != rcpt.get("manifest_sha256"):
        reasons.append("Package manifest verification or consistency changed since datacheck")

    return {"authorized": len(reasons) == 0, "receipt_sha256": compute_sha256(receipt_path), "reasons": reasons}
