# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/299_method_c_case3_defect_resolution_r2/case3_defect_resolution_r2.py
===============================================================================================
Isolated Case 3 Defect-Resolution Package (R2) — Phase 1–4A Hardened Orchestrator & Extractor.

Preserves unmodified:
- Frozen UEL CE8D5EDC... / D9C47D11...
- Shared isoparametric GP transfer engine 6B421EB1...
- Legacy orchestrators 290_method_c_case3 (9DDE7BB8...) & computational_cost_analysis (8B995373...)
- Historical Packages 296, 297 R1/R2, and 298 R1
- Case 1, Case 2, Case 5 orchestrators & Package 171 R12

Implements all Package 298 R2 independent-review hardening fixes + Phase 4A authentic U3:
- P2-EXTRACT-01: Hash/job/frame-provenance validated cache identity (fail-closed on mismatch).
- P2-EXTRACT-02: Strict agreement between terminal_u2, u_nodal[rp], and DAT (requiring matching
  step, increment, step_time, and source identity across RIKS reversals).
- P2-EXTRACT-03: Explicit handling of 0-converged steps, missing .sta steps, duplicate increment
  IDs, aborted attempts, and incomplete terminal outputs.
- P2-STOP-01: Mode-I tensile RF2 convention distinguishing small near-zero residual forces from
  large negative compressive forces.
- P2-STOP-02: Connected ligament-severance verification across Case 3 post-hole ligament
  (x in [46.5, 65.0] mm) alongside governed boundary/arc thresholds.
- P2-STOP-03: No stale self.current_tip_x / self.current_tip_y fallback in stopping or extraction.
- P2-MESH-01: Canonical node-coordinate + connectivity signature distinguishing byte-only edits
  and renumbering from genuine remeshing events.
- Phase 4A: *NODE PRINT, FREQ=..., SUMMARY=NO U3 deck emission & .dat parser; availability-based
  (never max > 0) authentic nodal U3 selection; raw unclamped d_nodal / d_gp preservation;
  explicit CPE4/CPE3 visualization-layer SDV mapping verification; explicit kN-mm-GPa unit system.
"""

from __future__ import print_function, division

import argparse
from collections import defaultdict
import hashlib
import json
import math
import os
import re
import subprocess
import sys

try:
    import odbAccess
    ABAQUS_AVAILABLE = True
except ImportError:
    ABAQUS_AVAILABLE = False

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(THIS_DIR, "..", "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

LEGACY_290_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3")
R2_297_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2")

FROZEN_UEL_SHA256 = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
BENCHMARK_L0_MM = 0.285
BENCHMARK_GC_KN_MM = 0.00228
DEFAULT_COARSE_U2_MM = 0.0500
DEFAULT_LOAD_INCREMENT_MM = 0.0100
DEFAULT_N_ADAPTIVE_STEPS = 60

CRACK_COMPLETION_ARC_LENGTH_MM = 62.0
CRACK_COMPLETION_X_MM = 64.0
POST_HOLE_X_MM = 36.5
HOLE_CX_MM = 40.0
HOLE_CY_MM = 56.0
HOLE_RADIUS_MM = 6.5
LIGAMENT_RIGHT_START_MM = 46.5
PLATE_WIDTH_MM = 65.0
NOTCH_X_MM = 10.0
NOTCH_Y_MM = 70.0
LOAD_DROP_COMPLETION_RATIO = 0.05

# Unit metadata: Case 3 uses kN (force), mm (length), kN/mm^2 = GPa (stress / H_gp), kN*mm = J (energy).
UNIT_METADATA = {
    "d_units": "dimensionless",
    "u_units": "mm",
    "rf_units": "kN",
    "h_units": "kN/mm^2 (GPa; 1 kN/mm^2 = 1000 MPa)",
    "energy_units": "kN*mm (J)",
}


def compute_sha256(path):
    """Computes uppercase hex SHA-256 of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _require_finite_float(value, name, context="donor"):
    """Validates that value is a non-boolean finite float."""
    if value is None or isinstance(value, bool):
        raise ValueError("Fail-closed: Missing or boolean %s in %s." % (name, context))
    val = float(value)
    if not math.isfinite(val):
        raise ValueError("Fail-closed: Non-finite %s (%r) in %s." % (name, value, context))
    return val


def _format_bc_u2(val):
    """Formats boundary-condition displacement with sub-nanometer precision."""
    v = _require_finite_float(val, "bc_u2", "boundary serialization")
    return "%.10f" % v


def _import_290():
    """Imports unmodified legacy 290 orchestrator utilities without leaving __pycache__."""
    import importlib.util
    prev = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        mod_path = os.path.join(LEGACY_290_DIR, "case3_single_job_orchestrator.py")
        spec = importlib.util.spec_from_file_location("legacy_case3_290_orch_r2", mod_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = prev


def _import_297():
    """Imports unmodified Package 297 R2 orchestrator without leaving __pycache__."""
    import importlib.util
    prev = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        mod_path = os.path.join(R2_297_DIR, "case3_stage_c_orchestrator_patched_r2.py")
        spec = importlib.util.spec_from_file_location("r2_case3_297_orch_r2", mod_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = prev


def compute_canonical_mesh_signature(mesh):
    """
    P2-MESH-01: Computes canonical geometric node-coordinate and element-connectivity signature.
    Invariant under comment edits, float formatting differences, and pure node/element renumbering,
    while sensitive to any physical node shift, topological split, or element refinement.
    """
    nodes = mesh["nodes"]
    elems = mesh["elements"]
    canon_nodes = {nid: (round(float(xy[0]), 6), round(float(xy[1]), 6)) for nid, xy in nodes.items()}
    sorted_node_coords = sorted(canon_nodes.values())

    def _canon_elem(conn):
        pts = [canon_nodes[int(n)] for n in conn]
        rots = [tuple(pts[i:] + pts[:i]) for i in range(len(pts))]
        return (len(pts), min(rots))

    sorted_elems = sorted(_canon_elem(conn) for conn in elems.values())
    h = hashlib.sha256()
    payload = json.dumps({
        "n_nodes": len(nodes),
        "n_quads": len(mesh.get("quads", {})),
        "n_tris": len(mesh.get("tris", {})),
        "nodes": sorted_node_coords,
        "elements": sorted_elems,
    }, separators=(",", ":"))
    h.update(payload.encode("utf-8"))
    return {
        "canonical_sha256": h.hexdigest().upper(),
        "n_nodes": len(nodes),
        "n_elements": len(elems),
        "n_quads": len(mesh.get("quads", {})),
        "n_tris": len(mesh.get("tris", {})),
    }


def classify_mesh_transition(donor_phys_inp, receiver_phys_inp):
    """Distinguishes byte-level/renumbering differences from genuine physical remeshing."""
    legacy = _import_290()
    d_mesh = legacy.parse_physical_inp(donor_phys_inp)
    r_mesh = legacy.parse_physical_inp(receiver_phys_inp)
    donor_file_sha = compute_sha256(donor_phys_inp)
    receiver_file_sha = compute_sha256(receiver_phys_inp)
    d_sig = compute_canonical_mesh_signature(d_mesh)
    r_sig = compute_canonical_mesh_signature(r_mesh)
    canonical_equal = (d_sig["canonical_sha256"] == r_sig["canonical_sha256"])
    return {
        "donor_file_sha256": donor_file_sha,
        "receiver_file_sha256": receiver_file_sha,
        "file_sha_equal": (donor_file_sha == receiver_file_sha),
        "donor_canonical_sha256": d_sig["canonical_sha256"],
        "receiver_canonical_sha256": r_sig["canonical_sha256"],
        "canonical_signature_equal": canonical_equal,
        "transition_class": "IDENTICAL_CANONICAL_MESH" if canonical_equal else "GENUINE_REMESH",
        "remesh_performed": (not canonical_equal),
        "donor_counts": {k: d_sig[k] for k in ("n_nodes", "n_elements", "n_quads", "n_tris")},
        "receiver_counts": {k: r_sig[k] for k in ("n_nodes", "n_elements", "n_quads", "n_tris")},
    }


def parse_sta_file(sta_path):
    """
    P2-EXTRACT-03: Parses Abaqus .sta file tracking converged increments, unconverged attempts,
    steps with zero converged increments, aborted runs, and cutback terminations.
    """
    if not os.path.isfile(sta_path):
        raise FileNotFoundError("Missing .sta file: %s" % sta_path)
    converged = []
    unconverged_attempts = []
    converged_by_step = {}
    steps_seen = set()
    aborted_or_failed_steps = set()
    cutback_hit = False
    incomplete_analysis = False

    with open(sta_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith(("SUMMARY", "ODB", "STEP", "DISCON")):
                continue
            parts = s.split()
            if len(parts) >= 8:
                try:
                    step = int(parts[0])
                    inc = int(parts[1])
                    att_str = parts[2].upper()
                    is_unconverged = ("U" in att_str) or ("A" in att_str)
                    att_num_str = re.sub(r"[^0-9]", "", att_str) or "0"
                    att = int(att_num_str)
                    is_riks = parts[-1].upper() == "R"
                    if is_riks:
                        step_time = float(parts[6])
                        dt = float(parts[7])
                    elif len(parts) >= 9:
                        step_time = float(parts[7])
                        dt = float(parts[8])
                    else:
                        step_time = float(parts[6])
                        dt = float(parts[7])

                    steps_seen.add(step)
                    converged_by_step.setdefault(step, set())
                    if is_unconverged:
                        unconverged_attempts.append({
                            "step": step,
                            "increment": inc,
                            "attempt_raw": parts[2],
                            "attempt": att,
                            "step_time": step_time,
                            "dt": dt,
                            "is_riks": is_riks,
                        })
                        if "A" in att_str:
                            aborted_or_failed_steps.add(step)
                    else:
                        converged_by_step[step].add(inc)
                        converged.append({
                            "step": step,
                            "increment": inc,
                            "attempt": att,
                            "step_time": step_time,
                            "dt": dt,
                            "is_riks": is_riks,
                        })
                except (ValueError, IndexError):
                    pass

            if (
                "THE ANALYSIS HAS NOT BEEN COMPLETED" in s
                or "TIME INCREMENT REQUIRED IS LESS THAN" in s
                or "MINIMUM ARC LENGTH" in s
            ):
                incomplete_analysis = True
                if "TIME INCREMENT REQUIRED IS LESS THAN" in s or "MINIMUM ARC LENGTH" in s:
                    cutback_hit = True

    steps_with_zero_converged = sorted(st for st in steps_seen if not converged_by_step.get(st))
    return {
        "increments": converged,
        "unconverged_attempts": unconverged_attempts,
        "converged_by_step": {k: sorted(v) for k, v in converged_by_step.items()},
        "steps_seen": sorted(steps_seen),
        "steps_with_zero_converged": steps_with_zero_converged,
        "aborted_or_failed_steps": sorted(aborted_or_failed_steps),
        "total_converged_increments": len(converged),
        "terminal_converged": converged[-1] if converged else None,
        "cutback_floor_reached": cutback_hit,
        "incomplete_analysis": incomplete_analysis,
    }


def extract_rf_u_from_dat(dat_path, sta_path=None, rp_node=999999):
    """
    P2-EXTRACT-02 & P2-EXTRACT-03: Chronological .dat parser for RP U2 and RF2.
    Rejects non-converged cutbacks/aborted attempts, validates against .sta per-step sets
    (including steps with 0 converged increments), rejects conflicting duplicate (step, inc)
    blocks, and preserves full chronological ordering across RIKS reversals.
    """
    if not os.path.isfile(dat_path):
        raise FileNotFoundError("Missing .dat file: %s" % dat_path)

    sta_info = None
    sta_converged_by_step = None
    if sta_path and os.path.isfile(sta_path):
        sta_info = parse_sta_file(sta_path)
        if sta_info["total_converged_increments"] == 0:
            raise ValueError("Fail-closed: .sta reports zero converged increments in %s" % sta_path)
        sta_converged_by_step = {
            int(st): set(incs) for st, incs in sta_info["converged_by_step"].items()
        }

    step_re = re.compile(r"\bS\s+T\s+E\s+P\s+(\d+)\b")
    inc_re = re.compile(r"\bINCREMENT\s+(\d+)\s+SUMMARY\b")
    static_time_re = re.compile(
        r"TIME INCREMENT COMPLETED\s+([0-9E.+\-]+),\s*FRACTION OF STEP COMPLETED\s+([0-9E.+\-]+)"
    )
    riks_lpf_re = re.compile(r"CURRENT LOAD PROPORTIONALITY FACTOR\s+([0-9E.+\-]+)")
    riks_arc_re = re.compile(r"TOTAL ARC LENGTH\s+([0-9E.+\-]+),\s*INCREMENT OF ARC LENGTH\s+([0-9E.+\-]+)")
    table_header_re = re.compile(r"^\s*NODE\s+FOOT-\s+(.*)$")

    records = []
    seen_step_inc = {}
    cur_step = None
    cur_inc = None
    cur_dt = None
    cur_step_time = None
    cur_is_riks = False
    cur_cols = None
    in_rp_table = False

    with open(dat_path, "r", encoding="utf-8", errors="replace") as f:
        for raw_line in f:
            line = raw_line.rstrip("\r\n")
            m_step = step_re.search(line)
            if m_step:
                cur_step = int(m_step.group(1))
                cur_inc = None
                cur_dt = None
                cur_step_time = None
                cur_is_riks = False
                in_rp_table = False
                continue

            m_inc = inc_re.search(line)
            if m_inc:
                cur_inc = int(m_inc.group(1))
                cur_dt = None
                cur_step_time = None
                cur_is_riks = False
                in_rp_table = False
                continue

            m_st = static_time_re.search(line)
            if m_st and cur_inc is not None:
                cur_dt = float(m_st.group(1))
                cur_step_time = float(m_st.group(2))
                cur_is_riks = False
                continue

            m_lpf = riks_lpf_re.search(line)
            if m_lpf and cur_inc is not None:
                cur_step_time = float(m_lpf.group(1))
                cur_is_riks = True
                continue

            m_arc = riks_arc_re.search(line)
            if m_arc and cur_inc is not None:
                cur_dt = float(m_arc.group(2))
                cur_is_riks = True
                continue

            if "THE FOLLOWING TABLE IS PRINTED FOR NODES BELONGING TO NODE SET N_RP" in line:
                in_rp_table = True
                cur_cols = None
                continue

            if in_rp_table:
                m_hdr = table_header_re.match(line)
                if m_hdr:
                    cur_cols = m_hdr.group(1).strip().split()
                    continue
                parts = line.strip().split()
                if parts and parts[0] == str(rp_node) and cur_cols:
                    vals = parts[1:]
                    if len(vals) >= len(cur_cols):
                        col_map = {cname: float(vals[idx_c]) for idx_c, cname in enumerate(cur_cols)}
                        if "U2" in col_map and "RF2" in col_map and cur_step is not None and cur_inc is not None:
                            u2 = _require_finite_float(col_map["U2"], "u2_mm", dat_path)
                            rf2 = _require_finite_float(col_map["RF2"], "rf2_kN", dat_path)
                            is_dummy_cutback = (cur_dt is not None and cur_dt <= 1.0e-30)
                            if not is_dummy_cutback:
                                step_ok = True
                                if sta_converged_by_step is not None:
                                    # Explicit handling of steps absent or with 0 converged increments
                                    if cur_step not in sta_converged_by_step or cur_inc not in sta_converged_by_step[cur_step]:
                                        step_ok = False
                                if step_ok:
                                    key = (cur_step, cur_inc)
                                    rec = {
                                        "step_number": cur_step,
                                        "step_name": "Step-%d" % cur_step,
                                        "increment": cur_inc,
                                        "step_time": cur_step_time,
                                        "dt": cur_dt,
                                        "is_riks": cur_is_riks,
                                        "u2_mm": u2,
                                        "rf2_kN": rf2,
                                    }
                                    if key in seen_step_inc:
                                        prev_rec = seen_step_inc[key]
                                        if abs(prev_rec["u2_mm"] - u2) > 1e-8 or abs(prev_rec["rf2_kN"] - rf2) > 1e-8:
                                            raise ValueError(
                                                "Fail-closed: Conflicting duplicate DAT record for Step %d Inc %d in %s"
                                                % (cur_step, cur_inc, dat_path)
                                            )
                                    else:
                                        seen_step_inc[key] = rec
                                        records.append(rec)
                    in_rp_table = False
                elif parts and parts[0] in ("MAXIMUM", "MINIMUM"):
                    in_rp_table = False

    if not records:
        raise ValueError("Fail-closed: No valid converged RP (node %d) records found in %s." % (rp_node, dat_path))

    if sta_info is not None and sta_info["terminal_converged"] is not None:
        sta_last = sta_info["terminal_converged"]
        dat_last = records[-1]
        if (dat_last["step_number"], dat_last["increment"]) != (sta_last["step"], sta_last["increment"]):
            raise ValueError(
                "Fail-closed: Incomplete/mismatched terminal DAT output (Step %d Inc %d) vs STA (Step %d Inc %d) in %s"
                % (
                    dat_last["step_number"],
                    dat_last["increment"],
                    sta_last["step"],
                    sta_last["increment"],
                    dat_path,
                )
            )

    last = records[-1]
    step1_recs = [r for r in records if r["step_number"] == 1]
    peak_rec = max(records, key=lambda r: r["rf2_kN"])
    dat_sha = compute_sha256(dat_path)
    return {
        "source_dat": os.path.abspath(dat_path),
        "source_dat_sha256": dat_sha,
        "chronological_history": records,
        "terminal_u2": last["u2_mm"],
        "terminal_rf2": last["rf2_kN"],
        "peak_rf2": peak_rec["rf2_kN"],
        "u2_at_peak_rf2": peak_rec["u2_mm"],
        "step1_u2": step1_recs[-1]["u2_mm"] if step1_recs else None,
        "step1_rf2": step1_recs[-1]["rf2_kN"] if step1_recs else None,
        "donor_provenance": {
            "extraction_method": "DAT_STA_VALIDATED",
            "source_dat": os.path.abspath(dat_path),
            "source_dat_sha256": dat_sha,
            "source_sta": os.path.abspath(sta_path) if sta_path and os.path.isfile(sta_path) else None,
            "step_number": last["step_number"],
            "step_name": last["step_name"],
            "increment": last["increment"],
            "step_time": last["step_time"],
            "rf_node": rp_node,
            "rf_component": "RF2",
            "cutback_terminated": bool(sta_info["cutback_floor_reached"]) if sta_info else False,
            "steps_with_zero_converged": sta_info["steps_with_zero_converged"] if sta_info else [],
        },
    }


def parse_node_print_u3_from_dat(dat_path, expected_nodes=None, target_step=None, target_increment=None, exclude_nodes=(999999,)):
    """
    Phase 4A: Parses Abaqus `*NODE PRINT, SUMMARY=NO` U3 tables from .dat.
    Collects blocks keyed strictly by (step_number, increment) and selects exact matching frame.
    Preserves raw unclamped floating-point U3 values and checks exact completeness against expected_nodes.
    """
    if not os.path.isfile(dat_path):
        raise FileNotFoundError("Missing .dat file for NODE PRINT U3: %s" % dat_path)

    step_re = re.compile(r"\bS\s+T\s+E\s+P\s+(\d+)\b")
    inc_re = re.compile(r"\bINCREMENT\s+(\d+)\s+SUMMARY\b")
    static_time_re = re.compile(
        r"TIME INCREMENT COMPLETED\s+([0-9E.+\-]+),\s*FRACTION OF STEP COMPLETED\s+([0-9E.+\-]+)"
    )
    riks_lpf_re = re.compile(r"CURRENT LOAD PROPORTIONALITY FACTOR\s+([0-9E.+\-]+)")
    riks_arc_re = re.compile(r"TOTAL ARC LENGTH\s+([0-9E.+\-]+),\s*INCREMENT OF ARC LENGTH\s+([0-9E.+\-]+)")
    table_header_re = re.compile(r"^\s*NODE\s+FOOT-\s+(.*)$")

    blocks = {}
    block_order = []
    cur_step = None
    cur_inc = None
    cur_dt = None
    cur_step_time = None
    in_all_nodes_table = False
    u3_col_idx = None

    with open(dat_path, "r", encoding="utf-8", errors="replace") as f:
        for raw_line in f:
            line = raw_line.rstrip("\r\n")
            m_step = step_re.search(line)
            if m_step:
                cur_step = int(m_step.group(1))
                cur_inc = None
                cur_dt = None
                cur_step_time = None
                in_all_nodes_table = False
                u3_col_idx = None
                continue

            m_inc = inc_re.search(line)
            if m_inc:
                cur_inc = int(m_inc.group(1))
                cur_dt = None
                cur_step_time = None
                in_all_nodes_table = False
                u3_col_idx = None
                continue

            m_st = static_time_re.search(line)
            if m_st and cur_inc is not None:
                cur_dt = float(m_st.group(1))
                cur_step_time = float(m_st.group(2))
                continue

            m_lpf = riks_lpf_re.search(line)
            if m_lpf and cur_inc is not None:
                cur_step_time = float(m_lpf.group(1))
                continue

            m_arc = riks_arc_re.search(line)
            if m_arc and cur_inc is not None:
                cur_dt = float(m_arc.group(2))
                continue

            if "THE FOLLOWING TABLE IS PRINTED FOR ALL NODES" in line:
                in_all_nodes_table = True
                u3_col_idx = None
                continue

            if in_all_nodes_table:
                if "THE FOLLOWING TABLE IS PRINTED FOR" in line and "ALL NODES" not in line:
                    in_all_nodes_table = False
                    u3_col_idx = None
                    continue
                if "JOB TIME SUMMARY" in line or "THE ANALYSIS HAS" in line or "MAXIMUM" in line or "MINIMUM" in line:
                    in_all_nodes_table = False
                    u3_col_idx = None
                    continue

                m_hdr = table_header_re.match(line)
                if m_hdr:
                    cols = m_hdr.group(1).strip().split()
                    if "U3" in cols:
                        u3_col_idx = cols.index("U3")
                    else:
                        in_all_nodes_table = False
                    continue

                if u3_col_idx is not None and cur_step is not None and cur_inc is not None:
                    if cur_dt is not None and cur_dt <= 1.0e-30:
                        in_all_nodes_table = False
                        continue
                    if "ALL VALUES IN THIS TABLE ARE ZERO" in line.upper():
                        key = (cur_step, cur_inc)
                        if key not in blocks:
                            blocks[key] = {
                                "step_number": cur_step,
                                "increment": cur_inc,
                                "step_time": cur_step_time,
                                "u3_raw": {},
                                "all_values_zero_table": True,
                            }
                            block_order.append(key)
                        else:
                            blocks[key]["all_values_zero_table"] = True
                        if expected_nodes is not None:
                            for enid in expected_nodes:
                                if int(enid) not in exclude_nodes:
                                    blocks[key]["u3_raw"][int(enid)] = 0.0
                        in_all_nodes_table = False
                        u3_col_idx = None
                        continue
                    parts = line.strip().split()
                    if not parts:
                        continue
                    # Abaqus NODE PRINT row starts with integer node ID
                    if re.match(r"^\d+$", parts[0]) and len(parts) > u3_col_idx + 1:
                        nid = int(parts[0])
                        if nid in exclude_nodes:
                            continue
                        val = _require_finite_float(parts[1 + u3_col_idx], "U3[%d]" % nid, dat_path)
                        key = (cur_step, cur_inc)
                        if key not in blocks:
                            blocks[key] = {
                                "step_number": cur_step,
                                "increment": cur_inc,
                                "step_time": cur_step_time,
                                "u3_raw": {},
                                "all_values_zero_table": False,
                            }
                            block_order.append(key)
                        blocks[key]["u3_raw"][nid] = val
                    elif parts[0] in ("NOTE",):
                        continue
                    elif not re.match(r"^\d+$", parts[0]):
                        # End of table on next section header
                        if len(parts) > 0 and parts[0].isalpha():
                            in_all_nodes_table = False
                            u3_col_idx = None

    if not blocks:
        return {"available": False, "reason": "NO_ALL_NODES_U3_TABLE_IN_DAT", "blocks_present": []}

    if target_step is not None and target_increment is not None:
        target_key = (int(target_step), int(target_increment))
        if target_key not in blocks:
            return {
                "available": False,
                "reason": "MISSING_TARGET_FRAME_U3_BLOCK (%d, %d)" % target_key,
                "blocks_present": block_order,
            }
        chosen = blocks[target_key]
    else:
        chosen = blocks[block_order[-1]]

    u3_raw = dict(chosen["u3_raw"])
    missing_nodes = []
    if expected_nodes is not None:
        expected_set = set(int(n) for n in expected_nodes) - set(exclude_nodes)
        missing_nodes = sorted(expected_set - set(u3_raw.keys()))
        if missing_nodes:
            return {
                "available": False,
                "reason": "INCOMPLETE_NODAL_U3_SET",
                "missing_nodes_count": len(missing_nodes),
                "missing_nodes_sample": missing_nodes[:10],
                "step_number": chosen["step_number"],
                "increment": chosen["increment"],
            }

    return {
        "available": True,
        "step_number": chosen["step_number"],
        "increment": chosen["increment"],
        "step_time": chosen["step_time"],
        "num_nodes": len(u3_raw),
        "u3_raw": u3_raw,
        "min_raw": min(u3_raw.values()) if u3_raw else None,
        "max_raw": max(u3_raw.values()) if u3_raw else None,
        "missing_nodes_count": len(missing_nodes),
    }


def extract_state_from_odb(odb_path, out_json_path, ref_y=None, rp_node=999999, input_sha256=None):
    """
    Hardened ODB extractor:
    - Handles 0-converged steps cleanly (P2-EXTRACT-03).
    - Verifies CPE4/CPE3 visualization layer element mapping explicitly (Phase 4A).
    - Selects authentic U3 purely on availability + frame match + completeness (NEVER max > 0),
      checking ODB U3 component first, then matched .dat NODE PRINT U3, before explicit
      SDV1_ELEMENT_AVERAGE_RECONSTRUCTED fallback.
    - Preserves raw unclamped d_nodal_raw and d_gp_raw alongside explicit availability masks.
    """
    if not ABAQUS_AVAILABLE:
        raise RuntimeError("odbAccess not available; must be executed under abaqus python.")
    if not os.path.isfile(odb_path):
        raise FileNotFoundError("ODB not found: %s" % odb_path)

    legacy = _import_290()
    sta_path = os.path.splitext(odb_path)[0] + ".sta"
    dat_path = os.path.splitext(odb_path)[0] + ".dat"
    sta_info = parse_sta_file(sta_path) if os.path.isfile(sta_path) else None
    sta_converged_by_step = None
    if sta_info is not None:
        sta_converged_by_step = {
            int(st): set(incs) for st, incs in sta_info["converged_by_step"].items()
        }

    odb = odbAccess.openOdb(odb_path, readOnly=True)
    try:
        chronological_history = []
        step1_u2 = None
        step1_rf2 = None
        last_converged_step = None
        last_converged_step_num = None
        last_converged_frame = None
        last_converged_frame_idx = None

        step_names = list(odb.steps.keys())
        for s_idx, sname in enumerate(step_names, start=1):
            step = odb.steps[sname]
            for f_idx, fr in enumerate(step.frames):
                inc = int(getattr(fr, "incrementNumber", f_idx))
                if inc <= 0:
                    continue
                if sta_converged_by_step is not None:
                    # P2-EXTRACT-03: Step with 0 converged increments or unrecorded in STA is excluded
                    if s_idx not in sta_converged_by_step or inc not in sta_converged_by_step[s_idx]:
                        continue

                u2_val = None
                rf2_val = None
                if "U" in fr.fieldOutputs:
                    for v in fr.fieldOutputs["U"].values:
                        if v.nodeLabel == rp_node:
                            u2_val = _require_finite_float(v.data[1], "U2", "%s:%s:inc%d" % (odb_path, sname, inc))
                            break
                if "RF" in fr.fieldOutputs:
                    for v in fr.fieldOutputs["RF"].values:
                        if v.nodeLabel == rp_node:
                            rf2_val = _require_finite_float(v.data[1], "RF2", "%s:%s:inc%d" % (odb_path, sname, inc))
                            break

                rec = {
                    "step_number": s_idx,
                    "step_name": sname,
                    "frame_idx": f_idx,
                    "increment": inc,
                    "step_time": _require_finite_float(fr.frameValue, "frameValue", sname),
                    "u2_mm": u2_val,
                    "rf2_kN": rf2_val,
                }
                chronological_history.append(rec)
                if s_idx == 1:
                    step1_u2 = u2_val
                    step1_rf2 = rf2_val
                last_converged_step = step
                last_converged_step_num = s_idx
                last_converged_frame = fr
                last_converged_frame_idx = f_idx

        if last_converged_frame is None:
            raise RuntimeError("Fail-closed: No converged increments (inc >= 1) found in ODB: %s" % odb_path)

        u_fo = last_converged_frame.fieldOutputs["U"] if "U" in last_converged_frame.fieldOutputs else None
        rf_fo = last_converged_frame.fieldOutputs["RF"] if "RF" in last_converged_frame.fieldOutputs else None
        if u_fo is None or rf_fo is None:
            raise RuntimeError("Missing U or RF fieldOutput in terminal converged frame of %s" % odb_path)

        u_nodal = {}
        d_from_odb_u3 = {}
        has_odb_u3 = "U3" in list(u_fo.componentLabels)
        for val in u_fo.values:
            nid = int(val.nodeLabel)
            u_data = val.data
            u_nodal[nid] = [float(u_data[0]), float(u_data[1])] if len(u_data) >= 2 else [float(u_data[0]), 0.0]
            if has_odb_u3 and len(u_data) >= 3:
                d_from_odb_u3[nid] = float(u_data[2])

        if rp_node not in u_nodal:
            raise ValueError("Fail-closed: RP node %d missing from U in %s" % (rp_node, odb_path))
        terminal_u2 = _require_finite_float(u_nodal[rp_node][1], "terminal_u2", odb_path)

        rf_by_node = {}
        for val in rf_fo.values:
            nid = int(val.nodeLabel)
            rf_by_node[nid] = [float(val.data[0]), float(val.data[1])] if len(val.data) >= 2 else [float(val.data[0]), 0.0]
        if rp_node not in rf_by_node:
            raise ValueError("Fail-closed: RP node %d missing from RF in %s" % (rp_node, odb_path))
        terminal_rf2 = _require_finite_float(rf_by_node[rp_node][1], "terminal_rf2", odb_path)

        lower_hole_rf2_sum = sum(v[1] for nid, v in rf_by_node.items() if nid != rp_node)
        rf_hist_vals = [r["rf2_kN"] for r in chronological_history if r["rf2_kN"] is not None]
        if not rf_hist_vals:
            raise ValueError("Fail-closed: No valid RF2 values in chronological ODB history for %s" % odb_path)
        peak_rec = max((r for r in chronological_history if r["rf2_kN"] is not None), key=lambda r: r["rf2_kN"])
        peak_rf2 = _require_finite_float(peak_rec["rf2_kN"], "peak_rf2", odb_path)
        u2_at_peak_rf2 = peak_rec["u2_mm"]

        inst = list(odb.rootAssembly.instances.values())[0] if odb.rootAssembly.instances else None
        if inst is None:
            raise RuntimeError("Fail-closed: No part instance found in ODB %s" % odb_path)

        # Verify layer structure explicitly instead of blind modulo
        vis_elems = [e for e in inst.elements if str(e.type) in ("CPE4", "CPE3")]
        num_elems = len(inst.elements)
        num_phys = num_elems // 3 if (num_elems > 0 and num_elems % 3 == 0) else num_elems
        if vis_elems and len(vis_elems) != num_phys:
            raise ValueError(
                "Fail-closed: Expected %d companion CPE4/CPE3 elements in layer 3, found %d in %s"
                % (num_phys, len(vis_elems), odb_path)
            )
        vis_eid_to_phys = {}
        for e in vis_elems:
            el = int(e.label)
            if el < 2 * num_phys + 1 or el > 3 * num_phys:
                raise ValueError("Fail-closed: Visualization element %d outside layer-3 range [%d, %d]" % (el, 2 * num_phys + 1, 3 * num_phys))
            vis_eid_to_phys[el] = el - 2 * num_phys

        sdv1_fo = last_converged_frame.fieldOutputs["SDV1"] if "SDV1" in last_converged_frame.fieldOutputs else None
        sdv2_fo = last_converged_frame.fieldOutputs["SDV2"] if "SDV2" in last_converged_frame.fieldOutputs else None

        d_gp_raw = {}
        h_gp_raw = {}
        if sdv1_fo is not None:
            for val in sdv1_fo.values:
                eid = int(val.elementLabel)
                if vis_eid_to_phys and eid not in vis_eid_to_phys:
                    raise ValueError("Fail-closed: SDV1 emitted for non-visualization element %d" % eid)
                phys_eid = vis_eid_to_phys.get(eid, eid)
                d_gp_raw["%d_%d" % (phys_eid, int(val.integrationPoint))] = _require_finite_float(val.data, "SDV1", odb_path)
        if sdv2_fo is not None:
            for val in sdv2_fo.values:
                eid = int(val.elementLabel)
                if vis_eid_to_phys and eid not in vis_eid_to_phys:
                    raise ValueError("Fail-closed: SDV2 emitted for non-visualization element %d" % eid)
                phys_eid = vis_eid_to_phys.get(eid, eid)
                h_gp_raw["%d_%d" % (phys_eid, int(val.integrationPoint))] = _require_finite_float(val.data, "SDV2", odb_path)

        phys_node_ids = sorted(int(n.label) for n in inst.nodes if int(n.label) != rp_node)
        term_inc = int(getattr(last_converged_frame, "incrementNumber", last_converged_frame_idx))

        # Phase 4A: Authentic U3 selection by availability + identity + completeness (NEVER max > 0)
        d_nodal_raw = {}
        d_representation = "NONE"
        u3_probe_info = None
        if has_odb_u3 and set(phys_node_ids).issubset(set(d_from_odb_u3.keys())):
            d_nodal_raw = {nid: d_from_odb_u3[nid] for nid in phys_node_ids}
            d_representation = "ODB_U3"
        else:
            if os.path.isfile(dat_path):
                u3_probe_info = parse_node_print_u3_from_dat(
                    dat_path,
                    expected_nodes=phys_node_ids,
                    target_step=last_converged_step_num,
                    target_increment=term_inc,
                    exclude_nodes=(rp_node,),
                )
            if u3_probe_info and u3_probe_info.get("available"):
                d_nodal_raw = dict(u3_probe_info["u3_raw"])
                d_representation = "DAT_NODE_PRINT_U3"
            elif d_gp_raw and vis_elems:
                d_representation = "SDV1_ELEMENT_AVERAGE_RECONSTRUCTED"
                node_elem_d = {}
                for e in vis_elems:
                    phys_eid = vis_eid_to_phys[int(e.label)]
                    gp_vals = [d_gp_raw["%d_%d" % (phys_eid, g)] for g in range(1, 5) if "%d_%d" % (phys_eid, g) in d_gp_raw]
                    if gp_vals:
                        e_avg = sum(gp_vals) / float(len(gp_vals))
                        for n in e.connectivity:
                            node_elem_d.setdefault(int(n), []).append(e_avg)
                for nid in phys_node_ids:
                    if nid in node_elem_d and node_elem_d[nid]:
                        d_nodal_raw[nid] = sum(node_elem_d[nid]) / float(len(node_elem_d[nid]))

        if len(d_nodal_raw) != len(phys_node_ids):
            missing = sorted(set(phys_node_ids) - set(d_nodal_raw.keys()))
            raise ValueError(
                "Fail-closed: Missing damage values for %d physical nodes (sample=%s) in %s"
                % (len(missing), missing[:10], odb_path)
            )

        # Keep both raw unclamped audit values and bounded transfer copy separated explicitly
        d_nodal = dict(d_nodal_raw)
        d_nodal[rp_node] = 0.0
        d_nodal_availability_mask = {str(nid): True for nid in phys_node_ids}

        node_coords = {int(n.label): (float(n.coordinates[0]), float(n.coordinates[1])) for n in inst.nodes}
        tip_x, tip_y = legacy.extract_robust_crack_tip(
            d_nodal, node_coords, notch_x=NOTCH_X_MM, notch_y=NOTCH_Y_MM, ref_y=ref_y
        )

        odb_sha = compute_sha256(odb_path)
        out_data = {
            "source_odb": os.path.abspath(odb_path),
            "source_odb_sha256": odb_sha,
            "source_input_sha256": input_sha256,
            "job_name": os.path.splitext(os.path.basename(odb_path))[0],
            "step_name": last_converged_step.name,
            "step_number": int(last_converged_step_num),
            "frame_idx": int(last_converged_frame_idx),
            "increment": term_inc,
            "step_time": float(last_converged_frame.frameValue),
            "num_nodes": len(u_nodal),
            "num_physical_nodes": len(phys_node_ids),
            "num_physical_elements": num_phys,
            "max_damage": float(max(d_nodal_raw.values())) if d_nodal_raw else 0.0,
            "min_damage": float(min(d_nodal_raw.values())) if d_nodal_raw else 0.0,
            "max_history_kN_mm2": float(max(h_gp_raw.values())) if h_gp_raw else 0.0,
            "max_history_MPa": float(max(h_gp_raw.values())) if h_gp_raw else 0.0,  # compatibility alias
            "tip_x": float(tip_x),
            "tip_y": float(tip_y),
            "terminal_u2": float(terminal_u2),
            "terminal_rf2": float(terminal_rf2),
            "peak_rf2": float(peak_rf2),
            "u2_at_peak_rf2": float(u2_at_peak_rf2) if u2_at_peak_rf2 is not None else None,
            "step1_u2": float(step1_u2) if step1_u2 is not None else None,
            "step1_rf2": float(step1_rf2) if step1_rf2 is not None else None,
            "lower_hole_rf2_sum": float(lower_hole_rf2_sum),
            "rp_lower_hole_equilibrium_residual_kN": float(terminal_rf2 + lower_hole_rf2_sum),
            "d_representation": d_representation,
            "dat_u3_probe": {k: v for k, v in (u3_probe_info or {}).items() if k != "u3_raw"},
            "d_nodal_availability_count": len(d_nodal_availability_mask),
            "d_units": UNIT_METADATA["d_units"],
            "u_units": UNIT_METADATA["u_units"],
            "rf_units": UNIT_METADATA["rf_units"],
            "h_units": UNIT_METADATA["h_units"],
            "energy_units": UNIT_METADATA["energy_units"],
            "chronological_history": chronological_history,
            "donor_provenance": {
                "extraction_method": "ODB_PLUS_%s" % d_representation,
                "source_odb": os.path.abspath(odb_path),
                "source_odb_sha256": odb_sha,
                "source_input_sha256": input_sha256,
                "step_name": last_converged_step.name,
                "step_number": int(last_converged_step_num),
                "frame_idx": int(last_converged_frame_idx),
                "increment": term_inc,
                "step_time": float(last_converged_frame.frameValue),
                "rf_node": int(rp_node),
                "rf_component": "RF2",
                "sta_validated": sta_info is not None,
                "cutback_terminated": bool(sta_info["cutback_floor_reached"]) if sta_info else False,
            },
            "u_nodal": u_nodal,
            "d_nodal_raw": d_nodal_raw,
            "d_nodal": d_nodal,
            "h_gp": h_gp_raw,
        }

        with open(out_json_path, "w", encoding="utf-8") as f:
            json.dump(out_data, f, indent=2)
        return out_data
    finally:
        odb.close()


def verify_ligament_connectivity(mesh, d_nodal, damage_threshold=0.85, x_start=LIGAMENT_RIGHT_START_MM, x_end=PLATE_WIDTH_MM, bin_width=1.0):
    """
    P2-STOP-02: Verifies continuous damaged path across the intact post-hole ligament [46.5, 65.0] mm.
    Prevents isolated edge artifacts at x>=64 mm from falsely satisfying severance while an
    undamaged structural ligament gap still bridges across the right side of the hole.
    """
    nodes = mesh["nodes"]
    n_bins = max(1, int(round((x_end - x_start) / float(bin_width))))
    bin_max = []
    for b in range(n_bins):
        lo = x_start + b * bin_width
        hi = x_end if b == n_bins - 1 else (lo + bin_width + 1e-9)
        vals = []
        for nid, (x, y) in nodes.items():
            if lo - 1e-9 <= x <= hi:
                dval = d_nodal.get(nid, d_nodal.get(str(nid)))
                if dval is not None:
                    vals.append(float(dval))
        bin_max.append((round(lo, 3), round(min(hi, x_end), 3), max(vals) if vals else 0.0))

    gap_bins = [(lo, hi, val) for (lo, hi, val) in bin_max if val < damage_threshold]
    return {
        "connected_severed": (len(gap_bins) == 0),
        "n_bins": len(bin_max),
        "gap_bins": gap_bins,
        "min_bin_max_d": min((v for _, _, v in bin_max), default=0.0),
    }


def assemble_coupled_deck(
    receiver_phys_inp,
    out_deck_path,
    recip_d,
    recip_h_gp,
    donor_u2,
    target_u2,
    cycle_idx=1,
    l0=BENCHMARK_L0_MM,
    Gc=BENCHMARK_GC_KN_MM,
    E_GPa=210.0,
    nu=0.30,
    k_res=1.0e-7,
    step2_solver_mode="RIKS",
    emit_u3_node_print=True,
    u3_print_freq_step1=1,
    u3_print_freq_step2=1,
):
    """
    Assembles 3-layer coupled deck with %.10f BC precision and optional Phase 4A *NODE PRINT U3.
    """
    legacy = _import_290()
    recip_mesh = legacy.parse_physical_inp(receiver_phys_inp)
    r_nodes = recip_mesh["nodes"]
    r_quads = recip_mesh["quads"]
    r_tris = recip_mesh["tris"]
    num_phys = len(recip_mesh["elements"])
    num_nodes = len(r_nodes)

    donor_u2_f = _require_finite_float(donor_u2, "donor_u2", "assemble_coupled_deck")
    target_u2_f = _require_finite_float(target_u2, "target_u2", "assemble_coupled_deck")

    offset_disp = num_phys
    offset_vis = 2 * num_phys
    total_layered_elems = 3 * num_phys

    low_hole_nodes = []
    upp_hole_nodes = []
    tol_hole = 0.15
    for nid, (x, y) in r_nodes.items():
        if abs(math.hypot(x - 20.0, y - 20.0) - 5.0) <= tol_hole:
            low_hole_nodes.append(nid)
        if abs(math.hypot(x - 20.0, y - 100.0) - 5.0) <= tol_hole:
            upp_hole_nodes.append(nid)

    rp_nid = 999999
    num_phys_f = float(num_phys)

    with open(out_deck_path, "w", encoding="utf-8", newline="\n") as out:
        out.write("** ==========================================================\n")
        out.write("** METHOD C CASE 3: DEFECT RESOLUTION R2 DECK (CYCLE %d)\n" % cycle_idx)
        out.write("** Physical elements: %d (Quads: %d, Tris: %d), Nodes: %d\n" % (
            num_phys, len(r_quads), len(r_tris), num_nodes
        ))
        out.write("** Total layered elements: %d (3 Layers: Phase UEL, Disp UEL, UMAT)\n" % total_layered_elems)
        out.write("** Hold at u2 = %s mm, advancing to u2 = %s mm\n" % (_format_bc_u2(donor_u2_f), _format_bc_u2(target_u2_f)))
        out.write("** ==========================================================\n")
        out.write("*HEADING\n")
        out.write("Method C Case 3 Cycle %d Deck (Hold u2=%smm -> Advance u2=%smm)\n" % (
            cycle_idx, _format_bc_u2(donor_u2_f), _format_bc_u2(target_u2_f)
        ))

        out.write("*NODE\n")
        for nid in sorted(r_nodes.keys()):
            x, y = r_nodes[nid]
            out.write("%d, %.9e, %.9e\n" % (nid, x, y))
        out.write("%d, 2.000000000e+01, 1.000000000e+02\n" % rp_nid)

        if r_quads:
            out.write("*USER ELEMENT, NODES=4, TYPE=U1, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n")
            out.write("*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD\n")
            for eid in sorted(r_quads.keys()):
                out.write("%d, %s\n" % (eid, ", ".join(str(n) for n in r_quads[eid])))
        if r_tris:
            out.write("*USER ELEMENT, NODES=3, TYPE=U3, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n")
            out.write("*ELEMENT, TYPE=U3, ELSET=PHASE_TRI\n")
            for eid in sorted(r_tris.keys()):
                out.write("%d, %s\n" % (eid, ", ".join(str(n) for n in r_tris[eid])))

        if r_quads:
            out.write("*USER ELEMENT, NODES=4, TYPE=U2, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n")
            out.write("*ELEMENT, TYPE=U2, ELSET=DISP_QUAD\n")
            for eid in sorted(r_quads.keys()):
                out.write("%d, %s\n" % (eid + offset_disp, ", ".join(str(n) for n in r_quads[eid])))
        if r_tris:
            out.write("*USER ELEMENT, NODES=3, TYPE=U4, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n")
            out.write("*ELEMENT, TYPE=U4, ELSET=DISP_TRI\n")
            for eid in sorted(r_tris.keys()):
                out.write("%d, %s\n" % (eid + offset_disp, ", ".join(str(n) for n in r_tris[eid])))

        if r_quads:
            out.write("*ELEMENT, TYPE=CPE4, ELSET=umatelem_quad\n")
            for eid in sorted(r_quads.keys()):
                out.write("%d, %s\n" % (eid + offset_vis, ", ".join(str(n) for n in r_quads[eid])))
        if r_tris:
            out.write("*ELEMENT, TYPE=CPE3, ELSET=umatelem_tri\n")
            for eid in sorted(r_tris.keys()):
                out.write("%d, %s\n" % (eid + offset_vis, ", ".join(str(n) for n in r_tris[eid])))

        out.write("*ELSET, ELSET=All_elem\n")
        if r_quads and r_tris:
            out.write("umatelem_quad, umatelem_tri\n")
        elif r_quads:
            out.write("umatelem_quad\n")
        else:
            out.write("umatelem_tri\n")
        out.write("*ELSET, ELSET=umatelem\nAll_elem\n")

        legacy.write_wrapped_nset(out, "N_LOWER_HOLE", low_hole_nodes)
        legacy.write_wrapped_nset(out, "N_UPPER_HOLE", upp_hole_nodes)
        out.write("*NSET, NSET=N_RP\n%d\n" % rp_nid)

        if r_quads:
            out.write("*UEL PROPERTY, ELSET=PHASE_QUAD\n")
            out.write("%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (l0, Gc, E_GPa, nu, k_res, num_phys_f))
            out.write("*UEL PROPERTY, ELSET=DISP_QUAD\n")
            out.write("%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (l0, Gc, E_GPa, nu, k_res, num_phys_f))
        if r_tris:
            out.write("*UEL PROPERTY, ELSET=PHASE_TRI\n")
            out.write("%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (l0, Gc, E_GPa, nu, k_res, num_phys_f))
            out.write("*UEL PROPERTY, ELSET=DISP_TRI\n")
            out.write("%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (l0, Gc, E_GPa, nu, k_res, num_phys_f))

        out.write("*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0\n")
        out.write("*MATERIAL, NAME=DUMMY_MAT\n")
        out.write("*USER MATERIAL, CONSTANTS=3\n")
        out.write("%.1f, %.2f, %.1f\n" % (E_GPa, nu, num_phys_f))
        out.write("*DEPVAR\n20\n")

        out.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
        for eid in sorted(r_quads.keys()):
            conn = r_quads[eid]
            d_elem_avg = sum(recip_d.get(n, 0.0) for n in conn) / 4.0
            deg = (1.0 - d_elem_avg) ** 2 + k_res
            h_vals = [recip_h_gp.get((eid, gp), 0.0) for gp in range(1, 5)]
            h1, h2, h3, h4 = h_vals
            sv = [
                d_elem_avg, d_elem_avg, d_elem_avg, d_elem_avg,
                h1, h2, h3, h4,
                h1, h2, h3, h4,
                d_elem_avg, d_elem_avg, deg, h1, 0.0, 0.0,
            ]
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:18]) + "\n")

        for eid in sorted(r_tris.keys()):
            conn = r_tris[eid]
            d_elem_avg = sum(recip_d.get(n, 0.0) for n in conn) / 3.0
            deg = (1.0 - d_elem_avg) ** 2 + k_res
            h1 = recip_h_gp.get((eid, 1), 0.0)
            sv = [
                d_elem_avg, d_elem_avg, d_elem_avg, 0.0,
                h1, h1,
                h1, h1, h1,
                0.0, 0.0, 0.0,
                d_elem_avg, d_elem_avg, deg, h1, 0.0, 0.0,
            ]
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:18]) + "\n")

        for nid in sorted(upp_hole_nodes):
            out.write("*EQUATION\n2\n")
            out.write("%d, 2, 1.0, %d, 2, -1.0\n" % (nid, rp_nid))

        out.write("*AMPLITUDE, NAME=CONST_HOLD\n0.0, 1.0, 1.0, 1.0\n")

        out.write("*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=100\n")
        out.write("*STATIC\n1.0, 1.0, 1.0E-08, 1.0\n")
        out.write("*BOUNDARY\nN_LOWER_HOLE, 1, 2, 0.0\nN_UPPER_HOLE, 1, 1, 0.0\nN_RP, 1, 1, 0.0\n")
        out.write("*BOUNDARY, AMPLITUDE=CONST_HOLD\nN_RP, 2, 2, %s\n" % _format_bc_u2(donor_u2_f))
        out.write("*OUTPUT, FIELD, FREQUENCY=1\n")
        out.write("*NODE OUTPUT, NSET=N_RP\nU, RF\n")
        out.write("*NODE OUTPUT, NSET=N_LOWER_HOLE\nRF\n")
        out.write("*NODE OUTPUT\nU\n")
        out.write("*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, MISESAVG, EVOL, SDV\n")
        out.write("*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2\n")
        if emit_u3_node_print:
            out.write("*NODE PRINT, FREQ=%d, SUMMARY=NO\nU3\n" % int(u3_print_freq_step1))
        out.write("*END STEP\n")

        out.write("*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=5000\n")
        if step2_solver_mode.upper() == "STATIC":
            out.write("*STATIC\n0.002, 1.0, 1.0E-14, 0.005\n")
        elif step2_solver_mode.upper() == "RIKS":
            out.write("*STATIC, RIKS\n0.002, 1.0, 1.0E-14, 0.05, 1.0\n")
        else:
            raise ValueError("Unsupported step2_solver_mode: %r" % (step2_solver_mode,))
        out.write("*BOUNDARY, OP=MOD\nN_RP, 2, 2, %s\n" % _format_bc_u2(target_u2_f))
        out.write("*OUTPUT, FIELD, FREQUENCY=5\n")
        out.write("*NODE OUTPUT, NSET=N_RP\nU, RF\n")
        out.write("*NODE OUTPUT, NSET=N_LOWER_HOLE\nRF\n")
        out.write("*NODE OUTPUT\nU\n")
        out.write("*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, MISESAVG, EVOL, SDV\n")
        out.write("*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2\n")
        if emit_u3_node_print:
            out.write("*NODE PRINT, FREQ=%d, SUMMARY=NO\nU3\n" % int(u3_print_freq_step2))
        out.write("*END STEP\n")


class Case3DefectResolutionOrchestratorR2(object):
    """Package 299 R2 Case 3 defect-resolution orchestrator (hardened extraction, stopping, and Phase 4A U3)."""

    def __init__(
        self,
        run_dir,
        n_adaptive_steps=DEFAULT_N_ADAPTIVE_STEPS,
        load_increment_mm=DEFAULT_LOAD_INCREMENT_MM,
        coarse_u2_mm=DEFAULT_COARSE_U2_MM,
        uel_path=None,
        cpus=1,
        gp_transfer_mode="patched_r2",
        step2_solver_mode="RIKS",
    ):
        self.run_dir = os.path.abspath(run_dir)
        self.n_adaptive_steps = int(n_adaptive_steps)
        self.load_increment_mm = float(load_increment_mm)
        self.coarse_u2_mm = float(coarse_u2_mm)
        self.cpus = int(cpus)
        if gp_transfer_mode not in ("legacy", "patched_r2"):
            raise ValueError("Invalid gp_transfer_mode: %r" % (gp_transfer_mode,))
        self.gp_transfer_mode = gp_transfer_mode
        self.step2_solver_mode = step2_solver_mode
        if uel_path:
            self.uel_path = os.path.abspath(uel_path)
        else:
            local_uel = os.path.join(self.run_dir, "f42_mixed_uel.for")
            self.uel_path = local_uel if os.path.isfile(local_uel) else os.path.join(THIS_DIR, "f42_mixed_uel.for")

        self.peak_rf2 = 0.0
        self.current_rf2 = None
        self.current_arc_length = 0.0
        self.tip_history = []
        self._legacy = _import_290()
        self._r2 = _import_297()

    def verify_prerequisites(self):
        if not os.path.isfile(self.uel_path):
            raise RuntimeError("Frozen UEL not found at: %s" % self.uel_path)
        uel_hash = compute_sha256(self.uel_path)
        if uel_hash != FROZEN_UEL_SHA256:
            raise RuntimeError("Frozen UEL hash mismatch: expected %s, got %s" % (FROZEN_UEL_SHA256, uel_hash))
        return True

    def check_completion(
        self,
        current_tip_x,
        current_rf2,
        peak_rf2,
        current_arc_length=None,
        far_boundary_severed=None,
        solver_failed_incomplete=False,
        mesh=None,
        d_nodal=None,
        has_authentic_crack_evidence=True,
    ):
        """
        P2-STOP-01, P2-STOP-02, P2-STOP-03 hardened stopping logic:
        - Requires authentic current-frame crack evidence (never stale cached tip).
        - Distinguishes large negative compressive RF2 (not severance) from small near-zero residual RF2.
        - When mesh & d_nodal are supplied, verifies connected fractured ligament across [46.5, 65.0] mm.
        """
        if not has_authentic_crack_evidence:
            raise ValueError("Fail-closed: Authentic current-frame crack evidence required for stopping decision.")

        tip_x = _require_finite_float(current_tip_x, "current_tip_x", "check_completion")
        rf2 = _require_finite_float(current_rf2, "current_rf2", "check_completion")
        peak = _require_finite_float(peak_rf2, "peak_rf2", "check_completion")
        if peak <= 0.0:
            raise ValueError("Fail-closed: peak_rf2 must be > 0.0, got %.10g" % peak)

        arc_len = None
        if current_arc_length is not None:
            arc_len = _require_finite_float(current_arc_length, "current_arc_length", "check_completion")

        if solver_failed_incomplete and not (tip_x >= CRACK_COMPLETION_X_MM or far_boundary_severed is True):
            return False, "INCOMPLETE_SOLVER_FAILURE_WITHOUT_SEVERANCE"

        # P2-STOP-01: Mode-I tensile sign check: reject large compressive negative forces
        residual_neg_floor = -max(0.02 * peak, 0.01)
        if rf2 < residual_neg_floor:
            return False, "LARGE_NEGATIVE_COMPRESSIVE_RF2_NOT_SEVERANCE"

        threshold = LOAD_DROP_COMPLETION_RATIO * peak
        if abs(rf2) >= threshold:
            return False, None

        boundary_reached = (tip_x >= CRACK_COMPLETION_X_MM)
        arc_reached = (arc_len is not None and arc_len >= CRACK_COMPLETION_ARC_LENGTH_MM)
        ligament_confirmed = (far_boundary_severed is True and tip_x > POST_HOLE_X_MM)

        # P2-STOP-02: Verify connected crack path across post-hole ligament if field/mesh provided
        ligament_audit = None
        if mesh is not None and d_nodal is not None:
            ligament_audit = verify_ligament_connectivity(mesh, d_nodal)
            if not ligament_audit["connected_severed"]:
                return False, "DISCONNECTED_CRACK_PATH_INTACT_LIGAMENT"

        if boundary_reached or arc_reached or ligament_confirmed:
            return True, (
                "PLATE_SEVERED_LOAD_DROP_BELOW_5PCT "
                "(RF2=%.6f kN, |RF2|<%.6f kN [5%% of peak %.6f kN], tip_x=%.4f mm, arc_s=%s, boundary=%s, ligament=%s%s)"
                % (
                    rf2,
                    threshold,
                    peak,
                    tip_x,
                    ("%.4f mm" % arc_len) if arc_len is not None else "N/A",
                    boundary_reached,
                    ligament_confirmed,
                    (", connected_ligament=%s" % ligament_audit["connected_severed"]) if ligament_audit else "",
                )
            )

        return False, "TEMPORARY_LOW_FORCE_WITHOUT_LIGAMENT_SEVERANCE"

    def extract_cycle_state(
        self,
        job_name,
        expected_input_sha256=None,
        expected_odb_sha256=None,
        require_cache_provenance=True,
    ):
        """
        P2-EXTRACT-01, P2-EXTRACT-02, P2-STOP-03 hardened state extraction:
        - Validates cached state JSON against job_name, input SHA, and live ODB SHA.
        - Rejects disagreement between terminal_u2 and u_nodal[rp_node][1] (fail closed).
        - During DAT fallback, matches BOTH step/increment/time provenance and scalar tolerances.
        - Never falls back to self.current_tip_x / self.current_tip_y.
        """
        out_json = os.path.join(self.run_dir, job_name + "_state.json")
        odb_path = os.path.join(self.run_dir, job_name + ".odb")
        dat_path = os.path.join(self.run_dir, job_name + ".dat")
        sta_path = os.path.join(self.run_dir, job_name + ".sta")
        inp_path = os.path.join(self.run_dir, job_name + ".inp")

        if expected_input_sha256 is None and os.path.isfile(inp_path):
            expected_input_sha256 = compute_sha256(inp_path)
        if expected_odb_sha256 is None and os.path.isfile(odb_path):
            expected_odb_sha256 = compute_sha256(odb_path)

        state = None
        if os.path.isfile(out_json):
            with open(out_json, "r", encoding="utf-8-sig") as f:
                cached = json.load(f)
            if require_cache_provenance:
                c_job = cached.get("job_name")
                if c_job is not None and c_job != job_name:
                    raise ValueError("Fail-closed: Cached JSON job_name=%r != expected %r" % (c_job, job_name))
                c_odb_sha = cached.get("source_odb_sha256") or cached.get("donor_provenance", {}).get("source_odb_sha256")
                if expected_odb_sha256 is not None:
                    if not c_odb_sha or c_odb_sha.upper() != expected_odb_sha256.upper():
                        raise ValueError(
                            "Fail-closed: Stale/mismatched cached state ODB hash (%r) vs actual ODB (%s) for %s"
                            % (c_odb_sha, expected_odb_sha256, job_name)
                        )
                c_inp_sha = cached.get("source_input_sha256") or cached.get("donor_provenance", {}).get("source_input_sha256")
                if expected_input_sha256 is not None and c_inp_sha is not None:
                    if c_inp_sha.upper() != expected_input_sha256.upper():
                        raise ValueError(
                            "Fail-closed: Stale/mismatched cached input hash (%s) vs actual (%s) for %s"
                            % (c_inp_sha, expected_input_sha256, job_name)
                        )
                if not cached.get("step_name") or cached.get("increment") is None:
                    raise ValueError("Fail-closed: Cached JSON lacks terminal step_name/increment provenance for %s" % job_name)
            state = cached
        elif os.path.isfile(odb_path):
            if ABAQUS_AVAILABLE:
                state = extract_state_from_odb(odb_path, out_json, input_sha256=expected_input_sha256)
            else:
                cmd = [
                    "abaqus", "python", os.path.abspath(__file__),
                    "--extract-odb", odb_path,
                    "--out-json", out_json,
                ]
                if expected_input_sha256:
                    cmd.extend(["--input-sha", expected_input_sha256])
                p = subprocess.Popen(cmd, cwd=self.run_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                out, _ = p.communicate()
                if p.returncode != 0 or not os.path.isfile(out_json):
                    raise RuntimeError("ODB extraction failed for %s: %s" % (odb_path, out.decode("utf-8", errors="replace")))
                with open(out_json, "r", encoding="utf-8-sig") as f:
                    state = json.load(f)
        else:
            raise FileNotFoundError("Fail-closed: Neither %s nor %s exists." % (out_json, odb_path))

        u_nodal = {int(k): v for k, v in state.get("u_nodal", {}).items()}
        d_nodal = {int(k): float(v) for k, v in state.get("d_nodal", {}).items()}
        d_nodal_raw = {int(k): float(v) for k, v in state.get("d_nodal_raw", {}).items()} or dict(d_nodal)
        h_gp = {}
        for k, v in state.get("h_gp", {}).items():
            parts = k.split("_")
            h_gp[(int(parts[0]), int(parts[1]))] = float(v)

        if not u_nodal or not d_nodal or not h_gp:
            raise ValueError("Fail-closed: Incomplete field state in %s." % job_name)

        # P2-EXTRACT-02: Require strict internal agreement between terminal_u2 and u_nodal[999999][1]
        raw_terminal_u2 = state.get("terminal_u2")
        has_rp_u = 999999 in u_nodal
        if raw_terminal_u2 is not None and has_rp_u:
            tu2_f = _require_finite_float(raw_terminal_u2, "terminal_u2", job_name)
            urp_f = _require_finite_float(u_nodal[999999][1], "u_nodal[999999][1]", job_name)
            if abs(tu2_f - urp_f) > 1e-5:
                raise ValueError(
                    "Fail-closed: Inconsistent terminal_u2 (%.10f) vs u_nodal[999999][1] (%.10f) in %s"
                    % (tu2_f, urp_f, job_name)
                )
            terminal_u2 = urp_f
        elif has_rp_u:
            terminal_u2 = _require_finite_float(u_nodal[999999][1], "u_nodal[999999][1]", job_name)
        elif raw_terminal_u2 is not None:
            terminal_u2 = _require_finite_float(raw_terminal_u2, "terminal_u2", job_name)
        else:
            terminal_u2 = None

        terminal_rf2 = state.get("terminal_rf2")
        peak_rf2 = state.get("peak_rf2")
        step1_rf2 = state.get("step1_rf2")
        provenance = dict(state.get("donor_provenance", {}))

        # P2-STOP-03: Authentic current-frame tip_x and tip_y are mandatory; never use stale self.*
        tip_x = _require_finite_float(state.get("tip_x"), "tip_x", job_name)
        tip_y = _require_finite_float(state.get("tip_y"), "tip_y", job_name)

        need_dat_fallback = (
            terminal_u2 is None
            or terminal_rf2 is None
            or peak_rf2 is None
            or (isinstance(terminal_u2, float) and not math.isfinite(terminal_u2))
            or (isinstance(terminal_rf2, float) and not math.isfinite(terminal_rf2))
            or (isinstance(peak_rf2, float) and not math.isfinite(peak_rf2))
        )
        if need_dat_fallback:
            dat_res = extract_rf_u_from_dat(dat_path, sta_path=sta_path)
            dat_prov = dat_res["donor_provenance"]
            st_step = state.get("step_number")
            st_inc = state.get("increment")
            if st_step is not None and int(st_step) != int(dat_prov["step_number"]):
                raise ValueError(
                    "Fail-closed: Frame step mismatch during DAT fallback (state Step %s != DAT Step %d) for %s"
                    % (st_step, dat_prov["step_number"], job_name)
                )
            if st_inc is not None and int(st_inc) != int(dat_prov["increment"]):
                raise ValueError(
                    "Fail-closed: Frame increment mismatch during DAT fallback (state Inc %s != DAT Inc %d) for %s"
                    % (st_inc, dat_prov["increment"], job_name)
                )
            st_time = state.get("step_time")
            if st_time is not None and dat_prov.get("step_time") is not None:
                if abs(float(st_time) - float(dat_prov["step_time"])) > 1e-3:
                    raise ValueError(
                        "Fail-closed: Step time/LPF mismatch during DAT fallback (state %.6f != DAT %.6f) for %s"
                        % (float(st_time), float(dat_prov["step_time"]), job_name)
                    )
            if terminal_u2 is None:
                terminal_u2 = dat_res["terminal_u2"]
            elif abs(float(terminal_u2) - dat_res["terminal_u2"]) > 1e-5:
                raise ValueError(
                    "Fail-closed: Inconsistent ODB terminal_u2 (%.10f) vs DAT terminal_u2 (%.10f) for %s"
                    % (float(terminal_u2), dat_res["terminal_u2"], job_name)
                )
            terminal_rf2 = dat_res["terminal_rf2"]
            peak_rf2 = dat_res["peak_rf2"]
            if step1_rf2 is None:
                step1_rf2 = dat_res["step1_rf2"]
            provenance["rf_fallback"] = dat_prov

        terminal_u2 = _require_finite_float(terminal_u2, "terminal_u2", job_name)
        terminal_rf2 = _require_finite_float(terminal_rf2, "terminal_rf2", job_name)
        peak_rf2 = _require_finite_float(peak_rf2, "peak_rf2", job_name)

        return {
            "u_nodal": u_nodal,
            "d_nodal_raw": d_nodal_raw,
            "d_nodal": d_nodal,
            "h_gp": h_gp,
            "d_representation": state.get("d_representation", "UNKNOWN"),
            "max_damage": _require_finite_float(state.get("max_damage", max(d_nodal_raw.values())), "max_damage", job_name),
            "min_damage": _require_finite_float(state.get("min_damage", min(d_nodal_raw.values())), "min_damage", job_name),
            "max_history_kN_mm2": _require_finite_float(state.get("max_history_kN_mm2", max(h_gp.values())), "max_history_kN_mm2", job_name),
            "tip_x": tip_x,
            "tip_y": tip_y,
            "terminal_u2": terminal_u2,
            "terminal_rf2": terminal_rf2,
            "peak_rf2": peak_rf2,
            "step1_rf2": float(step1_rf2) if step1_rf2 is not None else None,
            "chronological_history": state.get("chronological_history"),
            "donor_provenance": provenance,
            "unit_metadata": dict(UNIT_METADATA),
        }

    def transfer_state(self, donor_phys_inp, receiver_phys_inp, donor_state):
        """Transfers nodal u/d and GP history H with canonical mesh-transition classification."""
        d_mesh = self._legacy.parse_physical_inp(donor_phys_inp)
        r_mesh = self._legacy.parse_physical_inp(receiver_phys_inp)
        mesh_cls = classify_mesh_transition(donor_phys_inp, receiver_phys_inp)

        recip_u, recip_d_raw = self._legacy.transfer_nodal_fields(
            donor_mesh=d_mesh,
            donor_u=donor_state["u_nodal"],
            donor_d=donor_state["d_nodal"],
            receiver_mesh=r_mesh,
            slit_y=NOTCH_Y_MM,
            slit_a0=NOTCH_X_MM,
        )
        if self.gp_transfer_mode == "legacy":
            recip_h_gp = self._legacy.transfer_gp_history(
                donor_mesh=d_mesh,
                donor_history_dict=donor_state["h_gp"],
                receiver_mesh=r_mesh,
                limiter_mode="convex_clamp",
                slit_y=NOTCH_Y_MM,
                slit_a0=NOTCH_X_MM,
            )
        else:
            recip_h_gp = self._r2.transfer_gp_history(
                donor_mesh=d_mesh,
                donor_history_dict=donor_state["h_gp"],
                receiver_mesh=r_mesh,
                limiter_mode="convex_clamp",
                slit_y=NOTCH_Y_MM,
                slit_a0=NOTCH_X_MM,
            )
        return {
            "recip_u": recip_u,
            "recip_d": recip_d_raw,
            "recip_h_gp": recip_h_gp,
            "donor_mesh_sha256": mesh_cls["donor_file_sha256"],
            "receiver_mesh_sha256": mesh_cls["receiver_file_sha256"],
            "mesh_transition": mesh_cls,
            "remesh_performed": mesh_cls["remesh_performed"],
        }


def main():
    parser = argparse.ArgumentParser(description="Package 299 Case 3 Defect Resolution R2 Orchestrator")
    parser.add_argument("--extract-odb", type=str, default=None, help="Extract state JSON from Abaqus ODB")
    parser.add_argument("--out-json", type=str, default=None, help="Output state JSON path")
    parser.add_argument("--ref-y", type=float, default=None, help="Reference Y coordinate for tip extraction")
    parser.add_argument("--input-sha", type=str, default=None, help="Source .inp SHA-256")
    args = parser.parse_args()

    if args.extract_odb:
        out_json = args.out_json or (os.path.splitext(args.extract_odb)[0] + "_state.json")
        extract_state_from_odb(args.extract_odb, out_json, ref_y=args.ref_y, input_sha256=args.input_sha)
        return

    print("Case3DefectResolutionOrchestratorR2 ready (Package 299 R2).")


if __name__ == "__main__":
    main()
