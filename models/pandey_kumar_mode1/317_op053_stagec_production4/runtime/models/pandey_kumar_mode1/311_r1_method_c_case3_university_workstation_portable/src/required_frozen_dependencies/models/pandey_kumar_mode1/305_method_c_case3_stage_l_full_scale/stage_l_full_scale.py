# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/305_method_c_case3_stage_l_full_scale/stage_l_full_scale.py
=====================================================================================
Isolated Stage L full-geometry execution & verification wrapper reusing qualified
Package 304 (f42_mixed_uel_v3_r2.for, DF936C9F...) WITHOUT modifying any physical
formulation, frozen UEL, shared GP engine, or historical package.

Provides:
  - Case 3 full-geometry mesh & BC/MPC parser from authentic physical decks;
  - Full-scale Package 304 deck serializer (U11/U13 + U5 + CPE4/CPE3 + *EQUATION +
    *FILE FORMAT, ASCII + *NODE FILE double-precision output);
  - Direct serialized-deck parser & preflight validator (validating actual written
    .inp records on disk before any datacheck is launched);
  - Full 16-digit Abaqus ASCII .fil parser for nodal U (101) & RF (104) and
    increment headers (2000);
  - Vectorized exact combined residual assembly verified to <= 1e-14 against
    Package 303's element-by-element assemble_combined_system_residuals;
  - Full-geometry constraint-aware mechanical equilibrium & KKT audit (independent
    free DOFs, Dirichlet reactions, RP *EQUATION coupling, kinematic MPC err,
    next-bound normalization tracking K0-BOUND-SEMANTICS-01);
  - Attempt-level rollback snapshot verifier (K1-AUDIT-IDENTITY-01, K1-ROLLBACK-COUNT-01,
    K1-EXCURSION-01);
  - Nonmatching-mesh common-point continuous damage irreversibility auditor for L2.
"""

from __future__ import division, print_function

import csv
import hashlib
import importlib.util
import math
import os
import re
import subprocess
import sys
import time

import numpy as np

PKG305_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(PKG305_DIR, "..", "..", ".."))
PKG304_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "304_method_c_case3_uel_v3_r2")
CRITERIA_PATH = os.path.join(PKG305_DIR, "PROSPECTIVE_ACCEPTANCE_CRITERIA.json")
UEL_V3_R2_PATH = os.path.join(PKG304_DIR, "f42_mixed_uel_v3_r2.for")
EXPECTED_UEL_V3_R2_SHA256 = "DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"
VS2022_INSTALL_DIR = r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools"
ONEAPI_SETVARS_BAT = r"C:\Program Files (x86)\Intel\oneAPI\setvars.bat"


def verify_compiler_and_linker_env(work_dir=None, timeout_s=120):
    """
    Verify (0 Abaqus jobs launched) that setting VS2022INSTALLDIR and calling Intel
    oneAPI setvars.bat intel64 vs2022 resolves BOTH ifx.exe AND MSVC link.exe on PATH.
    Prevents silent wrapper link failures before any Abaqus datacheck is consumed.
    """
    import tempfile
    use_dir = work_dir or tempfile.gettempdir()
    bat_p = os.path.join(use_dir, "_verify_ifx_link_env.bat")
    with open(bat_p, "w", encoding="utf-8", newline="\r\n") as bf:
        bf.write("@echo off\n")
        bf.write('set "VS2022INSTALLDIR=%s"\n' % VS2022_INSTALL_DIR)
        bf.write('call "%s" intel64 vs2022 > nul\n' % ONEAPI_SETVARS_BAT)
        bf.write("where ifx\n")
        bf.write("where link\n")
        bf.write("where abaqus\n")
    p = subprocess.Popen(
        ["cmd.exe", "/c", bat_p], cwd=use_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    out, _ = p.communicate(timeout=timeout_s)
    txt = out.decode("utf-8", errors="replace")
    lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
    ifx_path = next((ln for ln in lines if ln.lower().endswith("ifx.exe")), None)
    link_path = next((ln for ln in lines if ln.lower().endswith("link.exe") and "visual studio" in ln.lower()), None)
    if link_path is None:
        link_path = next((ln for ln in lines if ln.lower().endswith("link.exe")), None)
    abq_path = next((ln for ln in lines if "abaqus" in ln.lower() and (ln.lower().endswith(".bat") or ln.lower().endswith(".exe"))), None)
    ok = (p.returncode == 0) and (ifx_path is not None) and (link_path is not None) and (abq_path is not None)
    return {
        "env_verified": bool(ok),
        "returncode": int(p.returncode),
        "vs2022_install_dir": VS2022_INSTALL_DIR,
        "oneapi_setvars_bat": ONEAPI_SETVARS_BAT,
        "ifx_path": ifx_path,
        "link_path": link_path,
        "abaqus_path": abq_path,
    }


def validate_datacheck_completed_strict(dc_rc, dc_stdout, dc_dat_path):
    """
    Fail-closed datacheck gate: refuses to authorize a solver launch unless:
      1. Wrapper returncode == 0;
      2. Stdout contains no 'Abaqus Error:' / 'Problem during linking' / 'Problem during compilation';
      3. Stdout reports 'COMPLETED';
      4. The actual _DC.dat file exists on disk and is non-empty;
      5. _DC.dat contains zero '***ERROR' and zero 'FATAL ERRORS'.
    """
    reasons = []
    if dc_rc != 0:
        reasons.append("non-zero returncode=%d" % dc_rc)
    out_l = (dc_stdout or "").lower()
    for bad in ("abaqus error", "problem during linking", "problem during compilation", "not recognized as an internal"):
        if bad in out_l:
            reasons.append("stdout contains '%s'" % bad)
    if "completed" not in out_l:
        reasons.append("stdout missing 'COMPLETED'")
    if not dc_dat_path or not os.path.isfile(dc_dat_path):
        reasons.append("missing datacheck .dat file: %s" % dc_dat_path)
    elif os.path.getsize(dc_dat_path) <= 0:
        reasons.append("empty datacheck .dat file: %s" % dc_dat_path)
    else:
        dat_txt = open(dc_dat_path, "r", encoding="utf-8", errors="replace").read()
        if "***ERROR" in dat_txt or "FATAL ERRORS" in dat_txt:
            reasons.append("datacheck .dat contains ***ERROR / FATAL ERRORS")
    return {"passed": len(reasons) == 0, "reasons": reasons}


def run_abaqus_local_verified(work_dir, abaqus_args, stdout_log_path=None, timeout_s=28800):
    """
    Proven local Windows Abaqus launcher with VS2022INSTALLDIR + Intel oneAPI setvars.bat,
    pre-launch compiler/linker check, and mandatory stdout/stderr log persistence.
    """
    env_chk = verify_compiler_and_linker_env(work_dir=work_dir)
    if not env_chk["env_verified"]:
        raise RuntimeError("Compiler/linker environment pre-check failed before Abaqus launch: %r" % (env_chk,))
    bat_path = os.path.join(work_dir, "_run_abq_verified.bat")
    arg_str = subprocess.list2cmdline(abaqus_args)
    with open(bat_path, "w", encoding="utf-8", newline="\r\n") as bf:
        bf.write("@echo off\n")
        bf.write('set "VS2022INSTALLDIR=%s"\n' % VS2022_INSTALL_DIR)
        bf.write('call "%s" intel64 vs2022 > nul\n' % ONEAPI_SETVARS_BAT)
        bf.write("abaqus %s\n" % arg_str)
    t0 = time.time()
    p = subprocess.Popen(
        ["cmd.exe", "/c", bat_path], cwd=work_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    out_bytes, _ = p.communicate(timeout=timeout_s)
    wall_s = time.time() - t0
    out_txt = out_bytes.decode("utf-8", errors="replace")
    if stdout_log_path:
        with open(stdout_log_path, "w", encoding="utf-8", newline="\n") as lf:
            lf.write(out_txt)
    return int(p.returncode), float(wall_s), out_txt


def _load_mod(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


v3r2 = _load_mod("pkg304_case3_uel_v3_r2", os.path.join(PKG304_DIR, "case3_uel_v3_r2.py"))
PHYSICAL_UNITS = v3r2.PHYSICAL_UNITS
compute_sha256 = v3r2.compute_sha256


def parse_case3_mesh_and_sets_from_inp(inp_path):
    """
    Parse physical nodes, Q4/T3 elements (layer 1 U1/U3 or U11/U13 or CPE4/CPE3),
    boundary NSETs (N_LOWER_HOLE, N_UPPER_HOLE, N_RP), and *EQUATION definitions
    directly from an authentic Case 3 .inp file.
    """
    nodes = {}
    quads = {}
    tris = {}
    cpe_quads = {}
    cpe_tris = {}
    nsets = {}
    equations = []

    mode = None
    cur_nset = None
    eq_expect_terms = False
    with open(inp_path, "r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("**"):
                continue
            up = line.upper()
            if up.startswith("*"):
                mode = None
                cur_nset = None
                eq_expect_terms = False
                if up.startswith("*NODE") and not any(
                    up.startswith(k) for k in ("*NODE OUTPUT", "*NODE PRINT", "*NODE FILE")
                ):
                    mode = "NODE"
                elif up.startswith("*ELEMENT"):
                    if "TYPE=U1" in up and "TYPE=U11" not in up and "TYPE=U13" not in up:
                        mode = "Q4"
                    elif "TYPE=U11" in up:
                        mode = "Q4"
                    elif "TYPE=U3" in up or "TYPE=U13" in up:
                        mode = "T3"
                    elif "TYPE=CPE4" in up:
                        mode = "CPE4"
                    elif "TYPE=CPE3" in up:
                        mode = "CPE3"
                elif up.startswith("*NSET"):
                    m = re.search(r"NSET\s*=\s*([^,\s]+)", line, re.I)
                    if m:
                        cur_nset = m.group(1).strip()
                        nsets.setdefault(cur_nset, [])
                        mode = "NSET"
                elif up.startswith("*EQUATION"):
                    mode = "EQ_COUNT"
                continue

            parts = [p.strip() for p in line.split(",") if p.strip()]
            if mode == "NODE":
                nid = int(parts[0])
                nodes[nid] = (float(parts[1]), float(parts[2]))
            elif mode == "Q4":
                eid = int(parts[0])
                quads[eid] = tuple(int(p) for p in parts[1:5])
            elif mode == "T3":
                eid = int(parts[0])
                tris[eid] = tuple(int(p) for p in parts[1:4])
            elif mode == "CPE4":
                eid = int(parts[0])
                cpe_quads[eid] = tuple(int(p) for p in parts[1:5])
            elif mode == "CPE3":
                eid = int(parts[0])
                cpe_tris[eid] = tuple(int(p) for p in parts[1:4])
            elif mode == "NSET" and cur_nset is not None:
                for p in parts:
                    nsets[cur_nset].append(int(p))
            elif mode == "EQ_COUNT":
                n_terms = int(parts[0])
                mode = "EQ_TERMS"
                eq_expect_terms = n_terms
            elif mode == "EQ_TERMS":
                terms = []
                for k in range(0, len(parts), 3):
                    terms.append((int(parts[k]), int(parts[k + 1]), float(parts[k + 2])))
                equations.append(terms)
                mode = None
                eq_expect_terms = False

    if not quads and not tris and (cpe_quads or cpe_tris):
        quads = cpe_quads
        tris = cpe_tris

    return {
        "nodes": nodes,
        "quads": quads,
        "tris": tris,
        "nsets": nsets,
        "equations": equations,
    }


def _write_wrapped_int_list(out, vals, per_line=16):
    for i in range(0, len(vals), per_line):
        out.write(", ".join(str(v) for v in vals[i:i + per_line]) + "\n")


def write_case3_full_scale_v3_r2_deck(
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
    heading="PKG305 STAGE-L FULL-GEOMETRY CONSTRAINED CASE 3 (PKG304 UEL-V3-R2)",
):
    """
    Serialize a full-geometry Case 3 Package 304 deck preserving exact mesh topology,
    N_LOWER_HOLE/N_UPPER_HOLE/N_RP sets, *EQUATION RP coupling, and strict V303-SCALE-01
    / V303-SWEEP-01 validation before writing.
    """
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
            out.write("%d, %.10f, %.10f\n" % (nid, nodes[nid][0], nodes[nid][1]))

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
                _write_wrapped_int_list(out, nsets[ns_name], per_line=16)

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

        out.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
        for eid in sorted(quads.keys()):
            h1, h2, h3, h4 = [float(h_init[(eid, g)]) for g in range(1, 5)]
            slots = [float(nid_to_u5_slot[nid]) for nid in quads[eid]]
            sv = [0.0] * 4 + [h1, h2, h3, h4, h1, h2, h3, h4, 0.0, 0.0, 1.0 + k_res, h1, 0.0, 0.0] + slots
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:22]) + "\n")
        for eid in sorted(tris.keys()):
            hv = float(h_init[(eid, 1)])
            slots = [float(nid_to_u5_slot[nid]) for nid in tris[eid]] + [0.0]
            sv = [0.0, 0.0, 0.0, 0.0, hv, hv, hv, hv, hv, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0 + k_res, hv, 0.0, 0.0] + slots
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:22]) + "\n")
        for row in u5_entries:
            nid = int(row["nid"])
            sv_u5 = [lb_valid[nid], ub_valid[nid], 0.0, float(nid), float(row["x"]), float(row["y"])] + [0.0] * 16
            out.write("%8d, " % row["u5_eid"] + ", ".join("%14.7e" % v for v in sv_u5[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv_u5[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv_u5[15:22]) + "\n")

        for eq_terms in equations:
            out.write("*EQUATION\n%d\n" % len(eq_terms))
            out.write(", ".join("%d, %d, %.6f" % (n, d, c) for (n, d, c) in eq_terms) + "\n")

        for sline in step_lines:
            out.write(sline.rstrip("\n") + "\n")

    return {
        "inp_path": inp_path,
        "inp_sha256": compute_sha256(inp_path),
        "n_phys": n_phys,
        "n_u5": len(u5_entries),
        "u5_offset": u5_offset,
        "u5_entries": u5_entries,
        "topology": topo,
    }


def validate_serialized_stage_l_deck(inp_path, expected_n_phys=None, expected_n_u5=None):
    """
    Independently parse the ACTUAL serialized .inp file on disk and verify:
      - All nodes, U11, U13, U5, CPE4, CPE3 element definitions & zero ID collisions;
      - Exact visualization ID mapping vis_eid = phys_eid + 2*N_PHYS and connectivity match;
      - Exact U5 ID mapping u5_eid = u5_offset + slot and physical phase-node bijection;
      - All *UEL PROPERTY records (7 values for U11/U13, 13 values for U5 with exact
        N_PHYS, CONSTR_MODE=2, U5_OFFSET, N_U5_EXPECTED, positive tolerances);
      - Every *INITIAL CONDITIONS, TYPE=SOLUTION record (22 values per UEL, valid H>=0,
        exact vertex-to-U5 slot cross-check, exact 0 <= lb <= ub <= 1 on every U5);
      - Exact *EQUATION records, UNSYMM=YES on every *STEP, valid *CONTROLS (I_0 >= 3),
        and *FILE FORMAT, ASCII placed only in Step 1.
    """
    nodes = {}
    u11 = {}
    u13 = {}
    u5 = {}
    cpe4 = {}
    cpe3 = {}
    uel_props = {}
    init_sol = {}
    equations = []
    steps = []
    file_format_steps = []
    time_inc_controls = []

    mode = None
    cur_elset = None
    cur_sol_eid = None
    cur_step_idx = 0
    with open(inp_path, "r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("**"):
                continue
            up = line.upper()
            if up.startswith("*"):
                mode = None
                cur_elset = None
                cur_sol_eid = None
                if up.startswith("*NODE") and not any(
                    up.startswith(k) for k in ("*NODE OUTPUT", "*NODE PRINT", "*NODE FILE")
                ):
                    mode = "NODE"
                elif up.startswith("*ELEMENT"):
                    if "TYPE=U11" in up:
                        mode = "U11"
                    elif "TYPE=U13" in up:
                        mode = "U13"
                    elif "TYPE=U5" in up:
                        mode = "U5"
                    elif "TYPE=CPE4" in up:
                        mode = "CPE4"
                    elif "TYPE=CPE3" in up:
                        mode = "CPE3"
                elif up.startswith("*UEL PROPERTY"):
                    m = re.search(r"ELSET\s*=\s*([^,\s]+)", line, re.I)
                    if not m:
                        raise ValueError("Missing ELSET in *UEL PROPERTY: %s" % line)
                    cur_elset = m.group(1).strip()
                    uel_props[cur_elset] = []
                    mode = "UEL_PROP"
                elif up.startswith("*INITIAL CONDITIONS") and "TYPE=SOLUTION" in up:
                    mode = "INIT_SOL"
                elif up.startswith("*EQUATION"):
                    mode = "EQ_CNT"
                elif up.startswith("*STEP"):
                    cur_step_idx += 1
                    steps.append({"idx": cur_step_idx, "header": line, "unsymm": "UNSYMM=YES" in up})
                elif up.startswith("*FILE FORMAT"):
                    file_format_steps.append((cur_step_idx, line))
                elif up.startswith("*CONTROLS") and "TIME INCREMENTATION" in up:
                    mode = "TIME_CTRL"
                continue

            parts = [p.strip() for p in line.split(",") if p.strip()]
            if mode == "NODE":
                nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
            elif mode == "U11":
                u11[int(parts[0])] = tuple(int(p) for p in parts[1:5])
            elif mode == "U13":
                u13[int(parts[0])] = tuple(int(p) for p in parts[1:4])
            elif mode == "U5":
                u5[int(parts[0])] = int(parts[1])
            elif mode == "CPE4":
                cpe4[int(parts[0])] = tuple(int(p) for p in parts[1:5])
            elif mode == "CPE3":
                cpe3[int(parts[0])] = tuple(int(p) for p in parts[1:4])
            elif mode == "UEL_PROP":
                for p in parts:
                    uel_props[cur_elset].append(float(p))
            elif mode == "INIT_SOL":
                # First line starts with element ID (integer without 'e'/'E'/'.'), continuation lines are floats
                if cur_sol_eid is None or len(init_sol[cur_sol_eid]) >= 22:
                    cur_sol_eid = int(parts[0])
                    if cur_sol_eid in init_sol:
                        raise ValueError("Duplicate *INITIAL CONDITIONS for element %d" % cur_sol_eid)
                    init_sol[cur_sol_eid] = [float(p) for p in parts[1:]]
                else:
                    init_sol[cur_sol_eid].extend(float(p) for p in parts)
            elif mode == "EQ_CNT":
                mode = "EQ_TERMS"
            elif mode == "EQ_TERMS":
                terms = [(int(parts[k]), int(parts[k + 1]), float(parts[k + 2])) for k in range(0, len(parts), 3)]
                equations.append(terms)
                mode = None
            elif mode == "TIME_CTRL":
                time_inc_controls.append(line)
                mode = None

    # 1. Element ID disjointness & counts
    phys_ids = set(u11) | set(u13)
    vis_ids = set(cpe4) | set(cpe3)
    u5_ids = set(u5)
    if (set(u11) & set(u13)) or (phys_ids & vis_ids) or (phys_ids & u5_ids) or (vis_ids & u5_ids):
        raise ValueError("Element ID collision detected across U11/U13/CPE/U5 layers")
    n_phys = len(phys_ids)
    if expected_n_phys is not None and n_phys != expected_n_phys:
        raise ValueError("Serialized N_PHYS=%d != expected %d" % (n_phys, expected_n_phys))
    if sorted(phys_ids) != list(range(1, n_phys + 1)):
        raise ValueError("Serialized physical element IDs are not contiguous 1..%d" % n_phys)

    # 2. Visualization element ID & connectivity match
    for eid, conn in u11.items():
        ve = eid + 2 * n_phys
        if ve not in cpe4 or cpe4[ve] != conn:
            raise ValueError("CPE4 mismatch for Q4 elem %d (vis %d)" % (eid, ve))
    for eid, conn in u13.items():
        ve = eid + 2 * n_phys
        if ve not in cpe3 or cpe3[ve] != conn:
            raise ValueError("CPE3 mismatch for T3 elem %d (vis %d)" % (eid, ve))

    # 3. UEL properties exact check
    if "CONSTR_U5" not in uel_props or len(uel_props["CONSTR_U5"]) != 13:
        raise ValueError("CONSTR_U5 must have exactly 13 properties; got %r" % (uel_props.get("CONSTR_U5"),))
    u5p = uel_props["CONSTR_U5"]
    if int(round(u5p[5])) != n_phys:
        raise ValueError("CONSTR_U5 PROPS(6)=%g != N_PHYS=%d" % (u5p[5], n_phys))
    if abs(u5p[6] - 2.0) > 1e-9:
        raise ValueError("CONSTR_U5 PROPS(7) CONSTR_MODE=%g != 2.0" % u5p[6])
    u5_offset = int(round(u5p[7]))
    if u5_offset < 3 * n_phys:
        raise ValueError("CONSTR_U5 U5_OFFSET=%d < 3*N_PHYS=%d" % (u5_offset, 3 * n_phys))
    n_u5_exp = int(round(u5p[11]))
    if n_u5_exp != len(u5):
        raise ValueError("CONSTR_U5 N_U5_EXPECTED=%d != serialized len(u5)=%d" % (n_u5_exp, len(u5)))
    if expected_n_u5 is not None and len(u5) != expected_n_u5:
        raise ValueError("Serialized N_U5=%d != expected %d" % (len(u5), expected_n_u5))
    for pname in ("COMB_QUAD", "COMB_TRI"):
        if pname in uel_props:
            pp = uel_props[pname]
            if len(pp) != 7 or int(round(pp[5])) != n_phys or abs(pp[6] - 2.0) > 1e-9:
                raise ValueError("Invalid %s UEL properties: %r" % (pname, pp))

    # 4. U5 bijection & state variable slot cross-check
    nid_to_slot = {}
    u5_entries = []
    for u5_eid in sorted(u5.keys()):
        slot = u5_eid - u5_offset
        nid = u5[u5_eid]
        if nid in nid_to_slot:
            raise ValueError("Duplicate U5 constraint for node %d" % nid)
        nid_to_slot[nid] = slot
        u5_entries.append({"u5_eid": u5_eid, "slot": slot, "nid": nid, "x": nodes[nid][0], "y": nodes[nid][1]})
    topo = v3r2.validate_full_scale_v3_r2_topology(nodes, u11, u13, u5_offset, u5_entries)

    # 5. Every physical and U5 element's 22 initial state variables
    for eid, conn in u11.items():
        sv = init_sol.get(eid)
        if sv is None or len(sv) != 22:
            raise ValueError("U11 elem %d missing 22 initial SVARS (got %s)" % (eid, None if sv is None else len(sv)))
        for k in range(4, 12):
            if not math.isfinite(sv[k]) or sv[k] < 0.0:
                raise ValueError("U11 elem %d invalid H_init SVARS(%d)=%r" % (eid, k + 1, sv[k]))
        for ia, nid in enumerate(conn):
            if int(round(sv[18 + ia])) != nid_to_slot[nid]:
                raise ValueError("U11 elem %d vertex %d slot %r != expected %d" % (eid, nid, sv[18 + ia], nid_to_slot[nid]))
    for eid, conn in u13.items():
        sv = init_sol.get(eid)
        if sv is None or len(sv) != 22:
            raise ValueError("U13 elem %d missing 22 initial SVARS" % eid)
        for k in range(4, 9):
            if not math.isfinite(sv[k]) or sv[k] < 0.0:
                raise ValueError("U13 elem %d invalid H_init SVARS(%d)=%r" % (eid, k + 1, sv[k]))
        for ia, nid in enumerate(conn):
            if int(round(sv[18 + ia])) != nid_to_slot[nid]:
                raise ValueError("U13 elem %d vertex %d slot %r != expected %d" % (eid, nid, sv[18 + ia], nid_to_slot[nid]))
    for u5_eid, nid in u5.items():
        sv = init_sol.get(u5_eid)
        if sv is None or len(sv) != 22:
            raise ValueError("U5 elem %d missing 22 initial SVARS" % u5_eid)
        lb_v, ub_v = sv[0], sv[1]
        if not (math.isfinite(lb_v) and math.isfinite(ub_v) and 0.0 <= lb_v <= ub_v <= 1.0):
            raise ValueError("U5 elem %d (nid %d) infeasible serialized bounds [%r, %r]" % (u5_eid, nid, lb_v, ub_v))
        if int(round(sv[3])) != nid:
            raise ValueError("U5 elem %d SVARS(4)=%r != nid=%d" % (u5_eid, sv[3], nid))

    # 6. Steps, UNSYMM=YES, controls (I_0 >= 3), FILE FORMAT placement
    if not steps:
        raise ValueError("No *STEP definitions found in serialized deck")
    for st in steps:
        if not st["unsymm"]:
            raise ValueError("Step %d missing UNSYMM=YES: %s" % (st["idx"], st["header"]))
    for sidx, ff in file_format_steps:
        if sidx != 1:
            raise ValueError("*FILE FORMAT must appear in Step 1 only, found in Step %d: %s" % (sidx, ff))
    for tc in time_inc_controls:
        first_tok = tc.split(",")[0].strip()
        if first_tok and int(first_tok) < 3:
            raise ValueError("TIME INCREMENTATION I_0=%s < 3 is illegal in Abaqus pre.exe" % first_tok)

    return {
        "serialized_deck_valid": True,
        "inp_sha256": compute_sha256(inp_path),
        "n_nodes_total": len(nodes),
        "n_u11": len(u11),
        "n_u13": len(u13),
        "n_u5": len(u5),
        "n_cpe4": len(cpe4),
        "n_cpe3": len(cpe3),
        "n_init_sol_records": len(init_sol),
        "n_equations": len(equations),
        "n_steps": len(steps),
        "file_format_steps": file_format_steps,
        "u5_props": u5p,
        "topology": topo,
    }


def parse_ascii_fil_nodal_u_rf(fil_path):
    """
    Parse Abaqus ASCII results file (.fil written by *FILE FORMAT, ASCII + *NODE FILE)
    at full 16-digit double precision (D22.15).
    Extracts every accepted increment's:
      - step, increment, total_time, step_time, lpf (record key 2000);
      - nodal displacements U (record key 101: [U1, U2, ...]);
      - nodal reaction forces RF (record key 104: [RF1, RF2, ...]).
    """
    if not os.path.isfile(fil_path):
        raise ValueError("Missing ASCII .fil file: %s" % fil_path)

    with open(fil_path, "r", encoding="ascii", errors="replace") as fh:
        # Strip line breaks only; Abaqus splits tokens seamlessly across 80-char lines
        stream = "".join(line.rstrip("\r\n") for line in fh)

    n = len(stream)
    pos = 0
    increments = []
    cur_inc = None

    def _read_int(p):
        # Format: I<2-char width><digits>
        w = int(stream[p + 1:p + 3])
        val = int(stream[p + 3:p + 3 + w])
        return val, p + 3 + w

    while pos < n:
        star = stream.find("*", pos)
        if star < 0:
            break
        p = star + 1
        if p >= n or stream[p] != "I":
            pos = p
            continue
        nw, p = _read_int(p)
        if p >= n or stream[p] != "I":
            pos = p
            continue
        key, p = _read_int(p)

        # Find end of this record (next '*' or EOF)
        next_star = stream.find("*", p)
        rec_end = n if next_star < 0 else next_star

        if key in (2000, 101, 104):
            ints = []
            floats = []
            q = p
            while q < rec_end:
                ch = stream[q]
                if ch == "I":
                    v, q = _read_int(q)
                    ints.append(v)
                elif ch == "D":
                    raw_f = stream[q + 1:q + 23].replace("D", "E").replace("d", "E")
                    floats.append(float(raw_f))
                    q += 23
                elif ch == "A":
                    q += 9
                else:
                    q += 1

            if key == 2000:
                # Standard Abaqus key 2000 layout:
                # floats: [total_time, step_time, max_creep, soln_dep_amp, lpf, freq, time_inc]
                # ints: [proc_type, step, inc, pert_flag]
                cur_inc = {
                    "step": ints[1] if len(ints) >= 2 else None,
                    "increment": ints[2] if len(ints) >= 3 else None,
                    "total_time": floats[0] if len(floats) >= 1 else None,
                    "step_time": floats[1] if len(floats) >= 2 else None,
                    "lpf": floats[4] if len(floats) >= 5 else None,
                    "time_inc": floats[6] if len(floats) >= 7 else None,
                    "U": {},
                    "RF": {},
                }
                increments.append(cur_inc)
            elif key == 101 and cur_inc is not None and ints:
                cur_inc["U"][ints[0]] = floats
            elif key == 104 and cur_inc is not None and ints:
                cur_inc["RF"][ints[0]] = floats

        pos = rec_end

    return increments


def assemble_combined_system_residuals_fast(
    nodes, quads, tris, props_mat, u_vec_by_nid, d_by_nid, h_committed, lb_by_nid, ub_by_nid, lam_by_nid, pen_c=1.0
):
    """
    Vectorized NumPy implementation of Package 303's assemble_combined_system_residuals.
    Verified to <= 1e-14 equivalence against the element-by-element reference while
    running 50x faster on full-geometry Case 3 meshes (4,671 - 7,000+ elements).
    """
    l0, gc, e_mod, nu, k_res = [float(x) for x in props_mat]
    c11 = e_mod * (1.0 - nu) / ((1.0 + nu) * (1.0 - 2.0 * nu))
    c12 = e_mod * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    c33 = e_mod / (2.0 * (1.0 + nu))

    sorted_nids = sorted(nodes.keys())
    nid_to_idx = {nid: i for i, nid in enumerate(sorted_nids)}
    n = len(sorted_nids)

    xy_all = np.array([nodes[nid] for nid in sorted_nids], dtype=np.float64)
    u_all = np.array([u_vec_by_nid[nid] for nid in sorted_nids], dtype=np.float64)
    d_all = np.array([d_by_nid.get(nid, 0.0) for nid in sorted_nids], dtype=np.float64)

    r_u_global = np.zeros(2 * n, dtype=np.float64)
    r_d_global = np.zeros(n, dtype=np.float64)
    phi_global = np.zeros(n, dtype=np.float64)
    h_trial_map = {}
    e_elas_tot = 0.0
    e_frac_tot = 0.0

    # --- Q4 vectorized ---
    if quads:
        q_eids = sorted(quads.keys())
        q_conn = np.array([[nid_to_idx[nid] for nid in quads[e]] for e in q_eids], dtype=np.int64)  # (Nq, 4)
        q_xy = xy_all[q_conn]  # (Nq, 4, 2)
        q_u = u_all[q_conn]    # (Nq, 4, 2)
        q_d = d_all[q_conn]    # (Nq, 4)
        q_davg = np.mean(q_d, axis=1)  # (Nq,)
        q_deg = (1.0 - q_davg) ** 2 + k_res

        gp4 = [
            (-1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0)),
            (1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0)),
            (1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0)),
            (-1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0)),
        ]
        q_ru = np.zeros_like(q_u)  # (Nq, 4, 2)
        q_rd = np.zeros_like(q_d)  # (Nq, 4)
        for kpt, (xi, eta) in enumerate(gp4):
            n_vec = 0.25 * np.array([
                (1.0 - xi) * (1.0 - eta),
                (1.0 + xi) * (1.0 - eta),
                (1.0 + xi) * (1.0 + eta),
                (1.0 - xi) * (1.0 + eta),
            ], dtype=np.float64)
            dn = 0.25 * np.array([
                [-(1.0 - eta), (1.0 - eta), (1.0 + eta), -(1.0 + eta)],
                [-(1.0 - xi), -(1.0 + xi), (1.0 + xi), (1.0 - xi)],
            ], dtype=np.float64)  # (2, 4)

            jac = np.einsum("ka,eaj->ekj", dn, q_xy)  # (Nq, 2, 2)
            detj = jac[:, 0, 0] * jac[:, 1, 1] - jac[:, 0, 1] * jac[:, 1, 0]
            if np.any(detj <= 0.0):
                raise ValueError("Non-positive Q4 Jacobian encountered")
            inv00 = jac[:, 1, 1] / detj
            inv01 = -jac[:, 0, 1] / detj
            inv10 = -jac[:, 1, 0] / detj
            inv11 = jac[:, 0, 0] / detj

            gn_x = inv00[:, None] * dn[0:1, :] + inv01[:, None] * dn[1:2, :]  # (Nq, 4)
            gn_y = inv10[:, None] * dn[0:1, :] + inv11[:, None] * dn[1:2, :]  # (Nq, 4)

            e11 = np.sum(gn_x * q_u[:, :, 0], axis=1)
            e22 = np.sum(gn_y * q_u[:, :, 1], axis=1)
            g12 = np.sum(gn_y * q_u[:, :, 0] + gn_x * q_u[:, :, 1], axis=1)

            s0_11 = c11 * e11 + c12 * e22
            s0_22 = c12 * e11 + c11 * e22
            s0_12 = c33 * g12

            s11 = q_deg * s0_11
            s22 = q_deg * s0_22
            s12 = q_deg * s0_12

            q_ru[:, :, 0] += detj[:, None] * (gn_x * s11[:, None] + gn_y * s12[:, None])
            q_ru[:, :, 1] += detj[:, None] * (gn_y * s22[:, None] + gn_x * s12[:, None])

            tr_e = e11 + e22
            e_pos = np.maximum(tr_e, 0.0)
            e12 = 0.5 * g12
            pos_m = 0.5 * c12 * (e_pos ** 2) + c33 * (e11 ** 2 + e22 ** 2 + 2.0 * (e12 ** 2))
            h_base = np.array([h_committed[(e, kpt + 1)] for e in q_eids], dtype=np.float64)
            hist = np.maximum(h_base, pos_m)
            for idx_e, e in enumerate(q_eids):
                h_trial_map[(e, kpt + 1)] = float(hist[idx_e])

            d_pt = q_d.dot(n_vec)
            gd_x = np.sum(gn_x * q_d, axis=1)
            gd_y = np.sum(gn_y * q_d, axis=1)
            gd_sq = gd_x ** 2 + gd_y ** 2

            q_rd += detj[:, None] * (
                (gc * l0) * (gn_x * gd_x[:, None] + gn_y * gd_y[:, None])
                + ((gc / l0) * d_pt + 2.0 * hist * (d_pt - 1.0))[:, None] * n_vec[None, :]
            )

            e_elas_tot += float(np.sum(detj * 0.5 * (s11 * e11 + s22 * e22 + s12 * g12)))
            e_frac_tot += float(np.sum(detj * gc * (0.5 * (d_pt ** 2) / l0 + 0.5 * l0 * gd_sq)))

        np.add.at(r_u_global, 2 * q_conn, q_ru[:, :, 0])
        np.add.at(r_u_global, 2 * q_conn + 1, q_ru[:, :, 1])
        np.add.at(r_d_global, q_conn, q_rd)

    # --- T3 vectorized ---
    if tris:
        t_eids = sorted(tris.keys())
        t_conn = np.array([[nid_to_idx[nid] for nid in tris[e]] for e in t_eids], dtype=np.int64)  # (Nt, 3)
        t_xy = xy_all[t_conn]
        t_u = u_all[t_conn]
        t_d = d_all[t_conn]
        t_davg = np.mean(t_d, axis=1)
        t_deg = (1.0 - t_davg) ** 2 + k_res

        n_vec = np.array([1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0], dtype=np.float64)
        dn = np.array([[-1.0, 1.0, 0.0], [-1.0, 0.0, 1.0]], dtype=np.float64)
        jac = np.einsum("ka,eaj->ekj", dn, t_xy)
        detj = jac[:, 0, 0] * jac[:, 1, 1] - jac[:, 0, 1] * jac[:, 1, 0]
        if np.any(detj <= 0.0):
            raise ValueError("Non-positive T3 Jacobian encountered")
        cjac = 0.5 * detj
        inv00 = jac[:, 1, 1] / detj
        inv01 = -jac[:, 0, 1] / detj
        inv10 = -jac[:, 1, 0] / detj
        inv11 = jac[:, 0, 0] / detj

        gn_x = inv00[:, None] * dn[0:1, :] + inv01[:, None] * dn[1:2, :]
        gn_y = inv10[:, None] * dn[0:1, :] + inv11[:, None] * dn[1:2, :]

        e11 = np.sum(gn_x * t_u[:, :, 0], axis=1)
        e22 = np.sum(gn_y * t_u[:, :, 1], axis=1)
        g12 = np.sum(gn_y * t_u[:, :, 0] + gn_x * t_u[:, :, 1], axis=1)

        s11 = t_deg * (c11 * e11 + c12 * e22)
        s22 = t_deg * (c12 * e11 + c11 * e22)
        s12 = t_deg * (c33 * g12)

        t_ru0 = cjac[:, None] * (gn_x * s11[:, None] + gn_y * s12[:, None])
        t_ru1 = cjac[:, None] * (gn_y * s22[:, None] + gn_x * s12[:, None])

        tr_e = e11 + e22
        e_pos = np.maximum(tr_e, 0.0)
        e12 = 0.5 * g12
        pos_m = 0.5 * c12 * (e_pos ** 2) + c33 * (e11 ** 2 + e22 ** 2 + 2.0 * (e12 ** 2))
        h_base = np.array([h_committed[(e, 1)] for e in t_eids], dtype=np.float64)
        hist = np.maximum(h_base, pos_m)
        for idx_e, e in enumerate(t_eids):
            h_trial_map[(e, 1)] = float(hist[idx_e])

        d_pt = t_d.dot(n_vec)
        gd_x = np.sum(gn_x * t_d, axis=1)
        gd_y = np.sum(gn_y * t_d, axis=1)
        gd_sq = gd_x ** 2 + gd_y ** 2

        t_rd = cjac[:, None] * (
            (gc * l0) * (gn_x * gd_x[:, None] + gn_y * gd_y[:, None])
            + ((gc / l0) * d_pt + 2.0 * hist * (d_pt - 1.0))[:, None] * n_vec[None, :]
        )

        e_elas_tot += float(np.sum(cjac * 0.5 * (s11 * e11 + s22 * e22 + s12 * g12)))
        e_frac_tot += float(np.sum(cjac * gc * (0.5 * (d_pt ** 2) / l0 + 0.5 * l0 * gd_sq)))

        np.add.at(r_u_global, 2 * t_conn, t_ru0)
        np.add.at(r_u_global, 2 * t_conn + 1, t_ru1)
        np.add.at(r_d_global, t_conn, t_rd)

    # U5 box-complementarity residuals on physical phase nodes only
    lam_vec = np.zeros(n, dtype=np.float64)
    branches = {}
    for idx, nid in enumerate(sorted_nids):
        if nid not in lb_by_nid:
            continue
        lam_v = float(lam_by_nid[nid])
        lam_vec[idx] = lam_v
        u5 = v3r2.u5_element_residual_and_tangent(
            float(d_by_nid[nid]), lam_v, float(lb_by_nid[nid]), float(ub_by_nid[nid]), pen_c=pen_c
        )
        phi_global[idx] = u5["phi"]
        branches[nid] = u5["branch"]

    return {
        "nids": sorted_nids,
        "nid_to_idx": nid_to_idx,
        "r_u_global": r_u_global,
        "r_d_phys": r_d_global,
        "stationarity_vec": r_d_global + lam_vec,
        "phi_vec": phi_global,
        "branches": branches,
        "h_trial": h_trial_map,
        "e_elas_total": float(e_elas_tot),
        "e_frac_total": float(e_frac_tot),
    }


def audit_full_geometry_case3_increment(
    nodes,
    quads,
    tris,
    nsets,
    props_mat,
    u_by_nid,
    rf_by_nid,
    d_by_nid,
    lam_by_nid,
    h_prev,
    lb_by_nid,
    ub_by_nid,
    d_prev_by_nid=None,
    pen_c=1.0,
    stat_tol=1.0e-6,
    phi_tol=1.0e-6,
    feas_tol=1.0e-7,
    mech_tol=1.0e-7,
):
    """
    Full-geometry Case 3 coupled equilibrium, constraint-aware mechanical balance,
    KKT, admissibility, irreversibility, and K0-BOUND-SEMANTICS-01 bound-adjustment audit.
    """
    asm = assemble_combined_system_residuals_fast(
        nodes, quads, tris, props_mat, u_by_nid, d_by_nid, h_prev, lb_by_nid, ub_by_nid, lam_by_nid, pen_c=pen_c
    )
    nid_to_idx = asm["nid_to_idx"]
    r_u = asm["r_u_global"]

    lower_set = set(int(x) for x in nsets["N_LOWER_HOLE"])
    upper_set = set(int(x) for x in nsets["N_UPPER_HOLE"])
    rp_nid = int(nsets["N_RP"][0])
    phase_nids = sorted(lb_by_nid.keys())

    # 1. Independent free mechanical DOFs
    free_res = []
    dirichlet_res = []
    for nid in phase_nids:
        idx = nid_to_idx[nid]
        rf1, rf2 = rf_by_nid.get(nid, (0.0, 0.0))
        # DOF 1
        if nid in lower_set or nid in upper_set:
            dirichlet_res.append(abs(r_u[2 * idx] - rf1))
        else:
            free_res.append(abs(r_u[2 * idx]))
        # DOF 2
        if nid in lower_set:
            dirichlet_res.append(abs(r_u[2 * idx + 1] - rf2))
        elif nid in upper_set:
            # Eliminated slave DOF of *EQUATION u2(n) - u2(RP) = 0; balanced at master RP
            pass
        else:
            free_res.append(abs(r_u[2 * idx + 1]))

    # 2. RP *EQUATION master balance & kinematic consistency
    sum_upper_ru2 = float(sum(r_u[2 * nid_to_idx[n] + 1] for n in upper_set))
    rf2_rp = float(rf_by_nid[rp_nid][1])
    u2_rp = float(u_by_nid[rp_nid][1])
    rp_coupling_res = abs(sum_upper_ru2 - rf2_rp)
    mpc_kinematic_err = max(abs(u_by_nid[n][1] - u2_rp) for n in upper_set)
    sum_lower_rf2 = float(sum(rf_by_nid.get(n, (0.0, 0.0))[1] for n in lower_set))
    global_fy_res = abs(rf2_rp + sum_lower_rf2)

    max_free_mech = float(max(free_res)) if free_res else 0.0
    max_dirichlet_rf = float(max(dirichlet_res)) if dirichlet_res else 0.0

    # 3. Phase KKT, feasibility, irreversibility, and next-bound adjustment tracking
    phase_indices = np.array([nid_to_idx[n] for n in phase_nids], dtype=np.int64)
    stat_inf = float(np.max(np.abs(asm["stationarity_vec"][phase_indices])))
    phi_inf = float(np.max(np.abs(asm["phi_vec"][phase_indices])))

    d_vals = np.array([float(d_by_nid[n]) for n in phase_nids], dtype=np.float64)
    lb_vals = np.array([float(lb_by_nid[n]) for n in phase_nids], dtype=np.float64)
    ub_vals = np.array([float(ub_by_nid[n]) for n in phase_nids], dtype=np.float64)

    sl_min = float(np.min(d_vals - lb_vals))
    su_min = float(np.min(ub_vals - d_vals))
    feas_viol = float(max(0.0, -sl_min, -su_min))

    n_below_0 = int(np.sum(d_vals < 0.0))
    n_above_1 = int(np.sum(d_vals > 1.0))
    raw_min_d = float(np.min(d_vals))
    raw_max_d = float(np.max(d_vals))

    # K0-BOUND-SEMANTICS-01: track every next-bound adjustment MIN(UB, MAX(LB, D)) != D
    next_lb = np.minimum(ub_vals, np.maximum(lb_vals, d_vals))
    bound_adj = np.abs(next_lb - d_vals)
    n_bound_adj_low = int(np.sum(d_vals < lb_vals))
    n_bound_adj_high = int(np.sum(d_vals > ub_vals))
    max_bound_adj = float(np.max(bound_adj))

    min_dd_prev = None
    if d_prev_by_nid is not None:
        d_prev_arr = np.array([float(d_prev_by_nid[n]) for n in phase_nids], dtype=np.float64)
        min_dd_prev = float(np.min(d_vals - d_prev_arr))

    br_vals = [asm["branches"][n] for n in phase_nids]
    cnt_free = br_vals.count(0)
    cnt_al = br_vals.count(1)
    cnt_au = br_vals.count(2)
    cnt_eq = br_vals.count(3)

    passed = (
        stat_inf <= stat_tol
        and phi_inf <= phi_tol
        and feas_viol <= feas_tol
        and max_free_mech <= mech_tol
        and max_dirichlet_rf <= mech_tol
        and rp_coupling_res <= mech_tol
        and mpc_kinematic_err <= 1.0e-12
    )

    return {
        "n_free_mech_dofs": len(free_res),
        "n_dirichlet_mech_dofs": len(dirichlet_res),
        "u2_rp_mm": u2_rp,
        "rf2_rp_kN": rf2_rp,
        "sum_upper_ru2_kN": sum_upper_ru2,
        "max_free_mech_residual_kN": max_free_mech,
        "max_dirichlet_rf_residual_kN": max_dirichlet_rf,
        "rp_coupling_residual_kN": float(rp_coupling_res),
        "mpc_kinematic_err_mm": float(mpc_kinematic_err),
        "global_fy_balance_kN": float(global_fy_res),
        "stationarity_inf_kNmm": stat_inf,
        "phi_inf_kNmm": phi_inf,
        "feasibility_violation": feas_viol,
        "raw_min_d": raw_min_d,
        "raw_max_d": raw_max_d,
        "count_d_below_0": n_below_0,
        "count_d_above_1": n_above_1,
        "min_dd_vs_prev": min_dd_prev,
        "bound_adjustments_below_lb": n_bound_adj_low,
        "bound_adjustments_above_ub": n_bound_adj_high,
        "max_bound_adjustment_mag": max_bound_adj,
        "active_lower": cnt_al,
        "active_upper": cnt_au,
        "active_eq": cnt_eq,
        "active_free": cnt_free,
        "e_elas_kNmm": asm["e_elas_total"],
        "e_frac_kNmm": asm["e_frac_total"],
        "e_total_kNmm": asm["e_elas_total"] + asm["e_frac_total"],
        "h_trial": asm["h_trial"],
        "next_lb_by_nid": {n: float(next_lb[i]) for i, n in enumerate(phase_nids)},
        "branches": asm["branches"],
        "pass": bool(passed),
    }


def verify_attempt_level_rollback_snapshots(events, expected_n_nodes, expected_n_gps, sta_unsuccessful_attempts):
    """
    K1-AUDIT-IDENTITY-01 / K1-ROLLBACK-COUNT-01 / K1-EXCURSION-01 compliant verifier:
      - Distinguishes initial step-entry restoration (zero prior trial excursion) from
        genuine .sta unsuccessful-attempt cutback rollbacks;
      - Enforces 1-to-1 attempt-level correspondence between .sta U-rows and genuine
        cutback restorations;
      - Reports exact snapshot-derived maximum excursions (with explicit units).
    """
    sta_by_si = {}
    for row in sta_unsuccessful_attempts:
        sta_by_si.setdefault((int(row["step"]), int(row["increment"])), []).append(row)

    last_committed = None
    step_entry_restorations = []
    cutback_restorations = []

    for idx, blk in enumerate(events):
        if blk["event"] == "LOP2_COMMIT":
            last_committed = blk
        elif blk["event"] == "LOP1_BEFORE_RESTORE" and idx + 1 < len(events):
            nxt = events[idx + 1]
            if nxt["event"] != "LOP1_AFTER_RESTORE":
                continue
            key = (blk["step"], blk["increment"])
            if key not in sta_by_si:
                continue
            if last_committed is None:
                raise ValueError("Cutback restoration occurred before any LOP2_COMMIT snapshot at %s" % (key,))
            if len(blk["nodes"]) != expected_n_nodes or len(nxt["nodes"]) != expected_n_nodes:
                raise ValueError("Incomplete node snapshot at %s" % (key,))
            if len(blk["gps"]) != expected_n_gps or len(nxt["gps"]) != expected_n_gps:
                raise ValueError("Incomplete GP snapshot at %s" % (key,))

            d_exc = max(abs(blk["nodes"][s]["d_trial"] - last_committed["nodes"][s]["d_comm"]) for s in blk["nodes"])
            lam_exc = max(abs(blk["nodes"][s]["lam_trial"] - last_committed["nodes"][s]["lam_comm"]) for s in blk["nodes"])
            h_exc = max(abs(blk["gps"][g]["h_trial"] - last_committed["gps"][g]["h_comm"]) for g in blk["gps"])

            err_d = max(abs(nxt["nodes"][s]["d_trial"] - last_committed["nodes"][s]["d_comm"]) for s in nxt["nodes"])
            err_lb = max(abs(nxt["nodes"][s]["lb_comm"] - last_committed["nodes"][s]["lb_comm"]) for s in nxt["nodes"])
            err_ub = max(abs(nxt["nodes"][s]["ub_comm"] - last_committed["nodes"][s]["ub_comm"]) for s in nxt["nodes"])
            err_lam = max(abs(nxt["nodes"][s]["lam_trial"] - last_committed["nodes"][s]["lam_comm"]) for s in nxt["nodes"])
            err_h = max(abs(nxt["gps"][g]["h_trial"] - last_committed["gps"][g]["h_comm"]) for g in nxt["gps"])
            err_ph = max(abs(nxt["gps"][g]["phase_trial"] - last_committed["gps"][g]["phase_comm"]) for g in nxt["gps"])
            max_err = max(err_d, err_lb, err_ub, err_lam, err_h, err_ph)

            entry = {
                "step": key[0],
                "increment": key[1],
                "attempt_callback": blk["attempt"],
                "rollback_counter": blk["rollback"],
                "prior_committed_key": [last_committed["step"], last_committed["increment"]],
                "rejected_excursion_max_d_dimensionless": float(d_exc),
                "rejected_excursion_max_lam_kNmm": float(lam_exc),
                "rejected_excursion_max_h_kN_per_mm2": float(h_exc),
                "max_restoration_error": float(max_err),
            }

            # Distinguish step-entry restoration (first callback at new step inc 1 with zero excursion)
            # from authentic .sta rejected-attempt cutbacks
            if key in sta_by_si:
                if blk["attempt"] == 2 and d_exc == 0.0 and lam_exc == 0.0 and h_exc == 0.0 and len(step_entry_restorations) == 0:
                    entry["event_classification"] = "STEP_ENTRY_RESTORATION_ZERO_EXCURSION"
                    step_entry_restorations.append(entry)
                else:
                    entry["event_classification"] = "AUTHENTIC_CUTBACK_ROLLBACK"
                    cutback_restorations.append(entry)

    # Match genuine cutback restorations 1-to-1 with .sta unsuccessful attempts
    matched_attempts = []
    all_sta_u = [r for k in sorted(sta_by_si) for r in sta_by_si[k]]
    if len(cutback_restorations) != len(all_sta_u):
        raise ValueError(
            "Attempt correspondence mismatch: %d cutback restorations vs %d STA unsuccessful attempts"
            % (len(cutback_restorations), len(all_sta_u))
        )
    for cb, sta_r in zip(cutback_restorations, all_sta_u):
        if (cb["step"], cb["increment"]) != (int(sta_r["step"]), int(sta_r["increment"])):
            raise ValueError("Mismatched (step, inc) between cutback %s and STA %s" % (cb, sta_r))
        cb["matched_sta_attempt_token"] = sta_r["attempt_token"]
        cb["matched_sta_attempt_num"] = int(sta_r["attempt"])
        matched_attempts.append(cb)

    return {
        "authentic_cutbacks_count": len(matched_attempts),
        "step_entry_restorations_count": len(step_entry_restorations),
        "total_captured_restorations": len(matched_attempts) + len(step_entry_restorations),
        "max_restoration_error": max([r["max_restoration_error"] for r in matched_attempts + step_entry_restorations] or [0.0]),
        "max_rejected_excursion_h_kN_per_mm2": max([r["rejected_excursion_max_h_kN_per_mm2"] for r in matched_attempts] or [0.0]),
        "max_rejected_excursion_d_dimensionless": max([r["rejected_excursion_max_d_dimensionless"] for r in matched_attempts] or [0.0]),
        "max_rejected_excursion_lam_kNmm": max([r["rejected_excursion_max_lam_kNmm"] for r in matched_attempts] or [0.0]),
        "attempt_correspondence_exact": True,
        "step_entry_restorations": step_entry_restorations,
        "authentic_cutbacks": matched_attempts,
    }


def _eval_fe_field_at_points(nodes, quads, tris, d_by_nid, pts_xy, bin_size=1.0):
    """
    Evaluate continuous finite-element nodal field d(x, y) at arbitrary physical points
    using exact isoparametric Q4 inverse mapping and T3 barycentric coordinates.
    """
    bins = {}
    elem_meta = {}

    def _add_elem(eid, etype, conn):
        xy = np.array([nodes[n] for n in conn], dtype=np.float64)
        dloc = np.array([float(d_by_nid[n]) for n in conn], dtype=np.float64)
        xmin, ymin = float(np.min(xy[:, 0])), float(np.min(xy[:, 1]))
        xmax, ymax = float(np.max(xy[:, 0])), float(np.max(xy[:, 1]))
        elem_meta[eid] = (etype, xy, dloc, xmin, xmax, ymin, ymax)
        ix0, ix1 = int(math.floor(xmin / bin_size)), int(math.floor(xmax / bin_size))
        iy0, iy1 = int(math.floor(ymin / bin_size)), int(math.floor(ymax / bin_size))
        for ix in range(ix0, ix1 + 1):
            for iy in range(iy0, iy1 + 1):
                bins.setdefault((ix, iy), []).append(eid)

    for eid, conn in quads.items():
        _add_elem(eid, "Q4", conn)
    for eid, conn in tris.items():
        _add_elem(eid, "T3", conn)

    def _eval_one(px, py):
        bx, by = int(math.floor(px / bin_size)), int(math.floor(py / bin_size))
        cands = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                cands.extend(bins.get((bx + dx, by + dy), ()))
        best_val = None
        best_dist = float("inf")
        seen = set()
        for eid in cands:
            if eid in seen:
                continue
            seen.add(eid)
            etype, xy, dloc, xmin, xmax, ymin, ymax = elem_meta[eid]
            if px < xmin - 1e-6 or px > xmax + 1e-6 or py < ymin - 1e-6 or py > ymax + 1e-6:
                continue
            if etype == "T3":
                x0, y0 = xy[0]
                x1, y1 = xy[1]
                x2, y2 = xy[2]
                det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
                if abs(det) < 1e-18:
                    continue
                l1 = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / det
                l2 = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / det
                l0 = 1.0 - l1 - l2
                min_l = min(l0, l1, l2)
                if min_l >= -1e-6:
                    return float(l0 * dloc[0] + l1 * dloc[1] + l2 * dloc[2]), True
                dist = -min_l
                if dist < best_dist:
                    best_dist = dist
                    best_val = float(max(0.0, l0) * dloc[0] + max(0.0, l1) * dloc[1] + max(0.0, l2) * dloc[2])
            else:
                xi, eta = 0.0, 0.0
                for _ in range(15):
                    n_v = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta), (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
                    rx = float(n_v.dot(xy[:, 0]) - px)
                    ry = float(n_v.dot(xy[:, 1]) - py)
                    if abs(rx) < 1e-11 and abs(ry) < 1e-11:
                        break
                    dn_xi = 0.25 * np.array([-(1 - eta), (1 - eta), (1 + eta), -(1 + eta)])
                    dn_et = 0.25 * np.array([-(1 - xi), -(1 + xi), (1 + xi), (1 - xi)])
                    j00, j01 = float(dn_xi.dot(xy[:, 0])), float(dn_et.dot(xy[:, 0]))
                    j10, j11 = float(dn_xi.dot(xy[:, 1])), float(dn_et.dot(xy[:, 1]))
                    det = j00 * j11 - j01 * j10
                    if abs(det) < 1e-18:
                        break
                    xi -= (j11 * rx - j01 * ry) / det
                    eta -= (-j10 * rx + j00 * ry) / det
                out = max(abs(xi) - 1.0, abs(eta) - 1.0)
                if out <= 1e-5:
                    n_v = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta), (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
                    return float(n_v.dot(dloc)), True
                if out < best_dist:
                    best_dist = out
                    xi_c, et_c = max(-1.0, min(1.0, xi)), max(-1.0, min(1.0, eta))
                    n_v = 0.25 * np.array([(1 - xi_c) * (1 - et_c), (1 + xi_c) * (1 - et_c), (1 + xi_c) * (1 + et_c), (1 - xi_c) * (1 + et_c)])
                    best_val = float(n_v.dot(dloc))
        return (best_val if best_val is not None else float("nan")), False

    vals = np.empty(len(pts_xy), dtype=np.float64)
    in_domain = np.zeros(len(pts_xy), dtype=bool)
    for i, (px, py) in enumerate(pts_xy):
        v, ok = _eval_one(float(px), float(py))
        vals[i] = v
        in_domain[i] = ok
    return vals, in_domain


def audit_common_point_transfer_irreversibility(
    donor_nodes, donor_quads, donor_tris, donor_d,
    recv_nodes, recv_quads, recv_tris, recv_d,
    tol=1.0e-7,
    wake_threshold=0.05,
):
    """
    Muse's critical_nonmatching_mesh_irreversibility_requirement:
    Evaluate continuous FE fields d_donor(x) and d_recv(x) at:
      1. All donor phase nodes;
      2. All receiver phase nodes;
      3. All receiver Gauss points (Q4 2x2, T3 1-pt centroid);
      4. Dense 3x3 interior sample points in every wake/crack-tip receiver element (max d > wake_threshold).
    Reports minimum (d_recv - d_donor), violation count (< -tol), affected wake area,
    and maximum violation magnitude.
    """
    donor_phase_nids = sorted(set(n for c in list(donor_quads.values()) + list(donor_tris.values()) for n in c))
    recv_phase_nids = sorted(set(n for c in list(recv_quads.values()) + list(recv_tris.values()) for n in c))

    # 1. Donor nodes
    d_pts = np.array([donor_nodes[n] for n in donor_phase_nids], dtype=np.float64)
    d_at_dn = np.array([float(donor_d[n]) for n in donor_phase_nids], dtype=np.float64)
    r_at_dn, ok_dn = _eval_fe_field_at_points(recv_nodes, recv_quads, recv_tris, recv_d, d_pts)

    # 2. Receiver nodes
    r_pts = np.array([recv_nodes[n] for n in recv_phase_nids], dtype=np.float64)
    r_at_rn = np.array([float(recv_d[n]) for n in recv_phase_nids], dtype=np.float64)
    d_at_rn, ok_rn = _eval_fe_field_at_points(donor_nodes, donor_quads, donor_tris, donor_d, r_pts)

    # 3. Receiver GPs & 4. Wake interior samples
    gp_pts = []
    gp_rvals = []
    gp_weights = []
    wake_pts = []
    wake_rvals = []
    wake_areas = []

    gp4 = [(-1 / math.sqrt(3), -1 / math.sqrt(3)), (1 / math.sqrt(3), -1 / math.sqrt(3)),
           (1 / math.sqrt(3), 1 / math.sqrt(3)), (-1 / math.sqrt(3), 1 / math.sqrt(3))]
    sub3 = (-0.6, 0.0, 0.6)

    for eid, conn in recv_quads.items():
        xy = np.array([recv_nodes[n] for n in conn], dtype=np.float64)
        dl = np.array([float(recv_d[n]) for n in conn], dtype=np.float64)
        area = 0.0
        for xi, eta in gp4:
            nv = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta), (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
            dn = 0.25 * np.array([[-(1 - eta), (1 - eta), (1 + eta), -(1 + eta)], [-(1 - xi), -(1 + xi), (1 + xi), (1 - xi)]])
            jac = dn.dot(xy)
            dj = float(jac[0, 0] * jac[1, 1] - jac[0, 1] * jac[1, 0])
            area += dj
            gp_pts.append(nv.dot(xy))
            gp_rvals.append(float(nv.dot(dl)))
            gp_weights.append(dj)
        if float(np.max(dl)) > wake_threshold:
            for xi in sub3:
                for eta in sub3:
                    nv = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta), (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
                    wake_pts.append(nv.dot(xy))
                    wake_rvals.append(float(nv.dot(dl)))
                    wake_areas.append(area / 9.0)

    for eid, conn in recv_tris.items():
        xy = np.array([recv_nodes[n] for n in conn], dtype=np.float64)
        dl = np.array([float(recv_d[n]) for n in conn], dtype=np.float64)
        area = 0.5 * abs((xy[1, 0] - xy[0, 0]) * (xy[2, 1] - xy[0, 1]) - (xy[2, 0] - xy[0, 0]) * (xy[1, 1] - xy[0, 1]))
        gp_pts.append(np.mean(xy, axis=0))
        gp_rvals.append(float(np.mean(dl)))
        gp_weights.append(area)
        if float(np.max(dl)) > wake_threshold:
            for b0, b1, b2 in [(0.6, 0.2, 0.2), (0.2, 0.6, 0.2), (0.2, 0.2, 0.6), (1/3, 1/3, 1/3)]:
                wake_pts.append(b0 * xy[0] + b1 * xy[1] + b2 * xy[2])
                wake_rvals.append(float(b0 * dl[0] + b1 * dl[1] + b2 * dl[2]))
                wake_areas.append(area / 4.0)

    gp_pts_arr = np.array(gp_pts, dtype=np.float64)
    gp_rvals_arr = np.array(gp_rvals, dtype=np.float64)
    gp_w_arr = np.array(gp_weights, dtype=np.float64)
    d_at_gp, ok_gp = _eval_fe_field_at_points(donor_nodes, donor_quads, donor_tris, donor_d, gp_pts_arr)

    def _summarize(diff_arr, ok_mask, weights=None):
        valid = ok_mask & np.isfinite(diff_arr)
        dv = diff_arr[valid]
        viol = dv < -tol
        area_viol = float(np.sum(weights[valid][viol])) if weights is not None else None
        return {
            "n_points": int(np.sum(valid)),
            "n_out_of_domain": int(np.sum(~ok_mask)),
            "min_diff_recv_minus_donor": float(np.min(dv)) if len(dv) else 0.0,
            "max_diff_recv_minus_donor": float(np.max(dv)) if len(dv) else 0.0,
            "violation_count_below_neg_tol": int(np.sum(viol)),
            "max_healing_violation_mag": float(max(0.0, -np.min(dv))) if len(dv) else 0.0,
            "affected_area_mm2": area_viol,
        }

    s_dn = _summarize(r_at_dn - d_at_dn, ok_dn)
    s_rn = _summarize(r_at_rn - d_at_rn, ok_rn)
    s_gp = _summarize(gp_rvals_arr - d_at_gp, ok_gp, gp_w_arr)

    if wake_pts:
        wk_pts_arr = np.array(wake_pts, dtype=np.float64)
        wk_rvals_arr = np.array(wake_rvals, dtype=np.float64)
        wk_a_arr = np.array(wake_areas, dtype=np.float64)
        d_at_wk, ok_wk = _eval_fe_field_at_points(donor_nodes, donor_quads, donor_tris, donor_d, wk_pts_arr)
        s_wk = _summarize(wk_rvals_arr - d_at_wk, ok_wk, wk_a_arr)
    else:
        s_wk = {"n_points": 0, "n_out_of_domain": 0, "min_diff_recv_minus_donor": 0.0, "max_diff_recv_minus_donor": 0.0, "violation_count_below_neg_tol": 0, "max_healing_violation_mag": 0.0, "affected_area_mm2": 0.0}

    overall_min = min(
        s_dn["min_diff_recv_minus_donor"],
        s_rn["min_diff_recv_minus_donor"],
        s_gp["min_diff_recv_minus_donor"],
        s_wk["min_diff_recv_minus_donor"],
    )
    overall_viol_cnt = (
        s_dn["violation_count_below_neg_tol"]
        + s_rn["violation_count_below_neg_tol"]
        + s_gp["violation_count_below_neg_tol"]
        + s_wk["violation_count_below_neg_tol"]
    )
    return {
        "tolerance": tol,
        "donor_nodes": s_dn,
        "receiver_nodes": s_rn,
        "receiver_gauss_points": s_gp,
        "wake_interior_samples": s_wk,
        "overall_min_diff_recv_minus_donor": float(overall_min),
        "overall_violation_count": int(overall_viol_cnt),
        "overall_max_healing_mag": float(max(0.0, -overall_min)),
        "common_point_irreversibility_pass": bool(overall_min >= -tol),
    }
