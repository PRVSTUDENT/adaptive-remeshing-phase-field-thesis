# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/298_method_c_case3_defect_resolution_r1/case3_defect_resolution_orchestrator.py
========================================================================================================
Isolated Case 3 Defect-Resolution Package (R1) — Phase 1 & Phase 2 Core + Configurable Experimental Modes.

Preserves unmodified:
- Frozen UEL CE8D5EDC... / D9C47D11...
- Shared isoparametric GP transfer engine 6B421EB1...
- Legacy orchestrators 290_method_c_case3 (9DDE7BB8...) & computational_cost_analysis (8B995373...)
- Historical Packages 296 & 297
- Case 1, Case 2, Case 5 orchestrators

Implements Phase 1 & Phase 2 corrections:
1. Extract actual terminal u2, terminal RF2, step1 RF2, and chronological peak RF2 from the same
   authentic last converged donor frame (ODB primary, independently validated .dat/.sta fallback).
2. Remove hardcoded coarse_u2_mm / step1_rf2 assumptions; increase BC serialization precision to %.10f.
3. Fallback selection strictly on field availability/validity, never on terminal_rf2 <= 0.0; handle
   exact 0.0 and physically valid negative signed RF2 cleanly.
4. Preserve chronological RIKS path including displacement reversals and cumulative global peak_rf2.
5. Fail closed on missing, inconsistent, or non-finite donor displacement / reaction-force values.
6. Preserve exact donor step, frame, increment, step_time, displacement, RF2, and source provenance.
7. Governed stopping logic with crack-connectivity / boundary-reaching validation, temporary-low-force
   protection, failed-job rejection, and reused-mesh detection.
"""

from __future__ import print_function, division

import argparse
import hashlib
import json
import math
import os
import re
import shutil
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
LOAD_DROP_COMPLETION_RATIO = 0.05
PLATE_WIDTH_MM = 65.0
NOTCH_X_MM = 10.0
NOTCH_Y_MM = 70.0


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
    """Formats boundary-condition displacement with full sub-nanometer precision."""
    v = _require_finite_float(val, "bc_u2", "boundary serialization")
    return "%.10f" % v


def parse_sta_file(sta_path):
    """Parses Abaqus .sta file to extract converged increments (including RIKS) and cutback status."""
    if not os.path.isfile(sta_path):
        raise FileNotFoundError("Missing .sta file: %s" % sta_path)
    converged = []
    cutback_hit = False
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
                    is_unconverged = "U" in att_str
                    att = int(att_str.replace("U", ""))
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
                    if not is_unconverged:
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
                cutback_hit = True
    return {
        "increments": converged,
        "total_converged_increments": len(converged),
        "terminal_converged": converged[-1] if converged else None,
        "cutback_floor_reached": cutback_hit,
    }


def extract_rf_u_from_dat(dat_path, sta_path=None, rp_node=999999):
    """
    Independently validated chronological .dat parser for RP U2 and RF2.
    Handles *STATIC and *STATIC, RIKS (including displacement reversals),
    filters unconverged 1.000E-35 dummy cutback summaries, and cross-checks
    against .sta converged increments when available.
    """
    if not os.path.isfile(dat_path):
        raise FileNotFoundError("Missing .dat file: %s" % dat_path)

    sta_converged_keys = None
    sta_info = None
    if sta_path and os.path.isfile(sta_path):
        sta_info = parse_sta_file(sta_path)
        sta_converged_keys = set((item["step"], item["increment"]) for item in sta_info["increments"])

    step_re = re.compile(r"\bS\s+T\s+E\s+P\s+(\d+)\b")
    inc_re = re.compile(r"\bINCREMENT\s+(\d+)\s+SUMMARY\b")
    static_time_re = re.compile(r"TIME INCREMENT COMPLETED\s+([0-9E.+\-]+),\s*FRACTION OF STEP COMPLETED\s+([0-9E.+\-]+)")
    riks_lpf_re = re.compile(r"CURRENT LOAD PROPORTIONALITY FACTOR\s+([0-9E.+\-]+)")
    riks_arc_re = re.compile(r"TOTAL ARC LENGTH\s+([0-9E.+\-]+),\s*INCREMENT OF ARC LENGTH\s+([0-9E.+\-]+)")
    table_header_re = re.compile(r"^\s*NODE\s+FOOT-\s+(.*)$")

    records = []
    cur_step = None
    cur_inc = None
    cur_dt = None
    cur_step_time = None
    cur_lpf = None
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
                cur_lpf = None
                cur_is_riks = False
                in_rp_table = False
                continue

            m_inc = inc_re.search(line)
            if m_inc:
                cur_inc = int(m_inc.group(1))
                cur_dt = None
                cur_step_time = None
                cur_lpf = None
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
                cur_lpf = float(m_lpf.group(1))
                cur_step_time = cur_lpf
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
                        col_map = {}
                        for idx_c, cname in enumerate(cur_cols):
                            col_map[cname] = float(vals[idx_c])
                        if "U2" in col_map and "RF2" in col_map and cur_step is not None and cur_inc is not None:
                            u2 = col_map["U2"]
                            rf2 = col_map["RF2"]
                            is_dummy_cutback = (cur_dt is not None and cur_dt <= 1.0e-30)
                            if not is_dummy_cutback:
                                if sta_converged_keys is None or (cur_step, cur_inc) in sta_converged_keys:
                                    records.append({
                                        "step_number": cur_step,
                                        "step_name": "Step-%d" % cur_step,
                                        "increment": cur_inc,
                                        "step_time": cur_step_time,
                                        "dt": cur_dt,
                                        "is_riks": cur_is_riks,
                                        "u2_mm": _require_finite_float(u2, "u2_mm", dat_path),
                                        "rf2_kN": _require_finite_float(rf2, "rf2_kN", dat_path),
                                    })
                    in_rp_table = False
                elif parts and parts[0] in ("MAXIMUM", "MINIMUM"):
                    in_rp_table = False

    if not records:
        raise ValueError("Fail-closed: No valid converged RP (node %d) records found in %s." % (rp_node, dat_path))

    last = records[-1]
    step1_recs = [r for r in records if r["step_number"] == 1]
    peak_rec = max(records, key=lambda r: r["rf2_kN"])
    return {
        "source_dat": os.path.abspath(dat_path),
        "source_dat_sha256": compute_sha256(dat_path),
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
            "source_dat_sha256": compute_sha256(dat_path),
            "source_sta": os.path.abspath(sta_path) if sta_path and os.path.isfile(sta_path) else None,
            "step_number": last["step_number"],
            "step_name": last["step_name"],
            "increment": last["increment"],
            "step_time": last["step_time"],
            "rf_node": rp_node,
            "rf_component": "RF2",
            "cutback_terminated": bool(sta_info["cutback_floor_reached"]) if sta_info else False,
        },
    }


def _import_290():
    """Imports unmodified legacy 290 orchestrator utilities for mesh parsing and tip/band geometry."""
    import importlib.util
    prev = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        mod_path = os.path.join(LEGACY_290_DIR, "case3_single_job_orchestrator.py")
        spec = importlib.util.spec_from_file_location("legacy_case3_290_orch", mod_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = prev


def _import_297():
    """Imports unmodified Package 297 R2 orchestrator for validated GP transfer."""
    import importlib.util
    prev = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        mod_path = os.path.join(R2_297_DIR, "case3_stage_c_orchestrator_patched_r2.py")
        spec = importlib.util.spec_from_file_location("r2_case3_297_orch", mod_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = prev


def extract_state_from_odb(odb_path, out_json_path, ref_y=None, rp_node=999999):
    """
    Extracts nodal displacements, nodal damage, GP history, chronological RP U2/RF2,
    terminal_u2, terminal_rf2, peak_rf2, step1_rf2, and full provenance from an Abaqus ODB.
    """
    if not ABAQUS_AVAILABLE:
        raise RuntimeError("odbAccess not available; must be executed under abaqus python.")
    if not os.path.isfile(odb_path):
        raise FileNotFoundError("ODB not found: %s" % odb_path)

    legacy = _import_290()
    sta_path = os.path.splitext(odb_path)[0] + ".sta"
    sta_info = parse_sta_file(sta_path) if os.path.isfile(sta_path) else None
    sta_converged_incs = None
    if sta_info is not None:
        sta_converged_incs = {}
        for item in sta_info["increments"]:
            sta_converged_incs.setdefault(item["step"], set()).add(item["increment"])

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
                if sta_converged_incs is not None and s_idx in sta_converged_incs:
                    if inc not in sta_converged_incs[s_idx]:
                        # Skip unconverged cutback dummy frame if .sta confirms it did not converge;
                        # note that if frame repeats converged inc, its values match, but excluding
                        # unconverged inc numbers keeps strict .sta parity.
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
            raise RuntimeError("No converged increments (inc >= 1) found in ODB: %s" % odb_path)

        u_fo = last_converged_frame.fieldOutputs["U"] if "U" in last_converged_frame.fieldOutputs else None
        rf_fo = last_converged_frame.fieldOutputs["RF"] if "RF" in last_converged_frame.fieldOutputs else None
        if u_fo is None or rf_fo is None:
            raise RuntimeError("Missing U or RF fieldOutput in terminal converged frame of %s" % odb_path)

        u_nodal = {}
        d_from_u = {}
        has_u3 = "U3" in u_fo.componentLabels
        for val in u_fo.values:
            nid = int(val.nodeLabel)
            u_data = val.data
            if has_u3 and len(u_data) >= 3:
                u_nodal[nid] = [float(u_data[0]), float(u_data[1])]
                d_from_u[nid] = float(u_data[2])
            elif len(u_data) >= 2:
                u_nodal[nid] = [float(u_data[0]), float(u_data[1])]
            else:
                u_nodal[nid] = [float(u_data[0]), 0.0]

        if rp_node not in u_nodal:
            raise ValueError("Fail-closed: RP node %d missing from U in terminal frame of %s" % (rp_node, odb_path))
        terminal_u2 = _require_finite_float(u_nodal[rp_node][1], "terminal_u2", odb_path)

        rf_by_node = {}
        for val in rf_fo.values:
            nid = int(val.nodeLabel)
            rf_by_node[nid] = [float(val.data[0]), float(val.data[1])] if len(val.data) >= 2 else [float(val.data[0]), 0.0]
        if rp_node not in rf_by_node:
            raise ValueError("Fail-closed: RP node %d missing from RF in terminal frame of %s" % (rp_node, odb_path))
        terminal_rf2 = _require_finite_float(rf_by_node[rp_node][1], "terminal_rf2", odb_path)

        lower_hole_rf2_sum = sum(v[1] for nid, v in rf_by_node.items() if nid != rp_node)

        rf_hist_vals = [r["rf2_kN"] for r in chronological_history if r["rf2_kN"] is not None]
        if not rf_hist_vals:
            raise ValueError("Fail-closed: No valid RF2 values in chronological ODB history for %s" % odb_path)
        peak_rec = max((r for r in chronological_history if r["rf2_kN"] is not None), key=lambda r: r["rf2_kN"])
        peak_rf2 = _require_finite_float(peak_rec["rf2_kN"], "peak_rf2", odb_path)
        u2_at_peak_rf2 = peak_rec["u2_mm"]

        sdv1_fo = last_converged_frame.fieldOutputs["SDV1"] if "SDV1" in last_converged_frame.fieldOutputs else None
        sdv2_fo = last_converged_frame.fieldOutputs["SDV2"] if "SDV2" in last_converged_frame.fieldOutputs else None

        inst = list(odb.rootAssembly.instances.values())[0] if odb.rootAssembly.instances else None
        num_elems = len(inst.elements) if inst else 0
        num_phys = num_elems // 3 if (num_elems > 0 and num_elems % 3 == 0) else num_elems

        d_gp = {}
        h_gp = {}
        if sdv1_fo is not None:
            for val in sdv1_fo.values:
                eid = int(val.elementLabel)
                phys_eid = (eid - 1) % num_phys + 1 if num_phys > 0 else eid
                d_gp["%d_%d" % (phys_eid, int(val.integrationPoint))] = float(val.data)
        if sdv2_fo is not None:
            for val in sdv2_fo.values:
                eid = int(val.elementLabel)
                phys_eid = (eid - 1) % num_phys + 1 if num_phys > 0 else eid
                h_gp["%d_%d" % (phys_eid, int(val.integrationPoint))] = float(val.data)

        d_nodal = {}
        d_representation = "NONE"
        if d_from_u and max(d_from_u.values()) > 0.0:
            d_nodal = d_from_u
            d_representation = "NODAL_U3"
        elif d_gp and inst:
            d_representation = "SDV1_ELEMENT_AVERAGE_RECONSTRUCTED"
            node_elem_d = {}
            for elem in inst.elements:
                phys_eid = (int(elem.label) - 1) % num_phys + 1 if num_phys > 0 else int(elem.label)
                gp_d_vals = [d_gp.get("%d_%d" % (phys_eid, g), 0.0) for g in range(1, 5) if "%d_%d" % (phys_eid, g) in d_gp]
                if gp_d_vals:
                    elem_avg = sum(gp_d_vals) / float(len(gp_d_vals))
                    for n in elem.connectivity:
                        node_elem_d.setdefault(int(n), []).append(elem_avg)
            for nid in u_nodal.keys():
                if nid in node_elem_d and node_elem_d[nid]:
                    d_nodal[nid] = max(0.0, min(1.0, sum(node_elem_d[nid]) / float(len(node_elem_d[nid]))))
                else:
                    d_nodal[nid] = 0.0

        max_d = max(d_nodal.values()) if d_nodal else (max(d_gp.values()) if d_gp else 0.0)
        max_h = max(h_gp.values()) if h_gp else 0.0

        tip_x = NOTCH_X_MM
        tip_y = NOTCH_Y_MM
        if inst:
            node_coords = {int(node.label): (float(node.coordinates[0]), float(node.coordinates[1])) for node in inst.nodes}
            tip_x, tip_y = legacy.extract_robust_crack_tip(
                d_nodal, node_coords, notch_x=NOTCH_X_MM, notch_y=NOTCH_Y_MM, ref_y=ref_y
            )

        term_inc = int(getattr(last_converged_frame, "incrementNumber", last_converged_frame_idx))
        out_data = {
            "source_odb": os.path.abspath(odb_path),
            "source_odb_sha256": compute_sha256(odb_path),
            "step_name": last_converged_step.name,
            "step_number": int(last_converged_step_num),
            "frame_idx": int(last_converged_frame_idx),
            "increment": term_inc,
            "step_time": float(last_converged_frame.frameValue),
            "num_nodes": len(u_nodal),
            "max_damage": float(max_d),
            "max_history_MPa": float(max_h),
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
            "d_units": "dimensionless",
            "u_units": "mm",
            "rf_units": "kN",
            "h_units": "MPa (kN/mm^2)",
            "chronological_history": chronological_history,
            "donor_provenance": {
                "extraction_method": "ODB_FIELD_OUTPUT",
                "source_odb": os.path.abspath(odb_path),
                "source_odb_sha256": compute_sha256(odb_path),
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
            "d_nodal": d_nodal,
            "h_gp": h_gp,
        }

        with open(out_json_path, "w", encoding="utf-8") as f:
            json.dump(out_data, f, indent=2)
        return out_data
    finally:
        odb.close()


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
):
    """
    Assembles 3-layer coupled re-equilibration deck with Phase UEL, Disp UEL, companion elements,
    and high-precision (%.10f) hold/advance boundary conditions.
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
        out.write("** METHOD C CASE 3: ADAPTIVE RE-EQUILIBRATION & ADVANCE DECK (CYCLE %d)\n" % cycle_idx)
        out.write("** Benchmark: Pandey & Kumar (2025) Section 4.3 (Pins & Hole)\n")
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

        out.write("*AMPLITUDE, NAME=CONST_HOLD\n")
        out.write("0.0, 1.0, 1.0, 1.0\n")

        out.write("*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=100\n")
        out.write("*STATIC\n1.0, 1.0, 1.0E-08, 1.0\n")
        out.write("*BOUNDARY\n")
        out.write("N_LOWER_HOLE, 1, 2, 0.0\n")
        out.write("N_UPPER_HOLE, 1, 1, 0.0\n")
        out.write("N_RP, 1, 1, 0.0\n")
        out.write("*BOUNDARY, AMPLITUDE=CONST_HOLD\n")
        out.write("N_RP, 2, 2, %s\n" % _format_bc_u2(donor_u2_f))
        out.write("*OUTPUT, FIELD, FREQUENCY=1\n")
        out.write("*NODE OUTPUT, NSET=N_RP\nU, RF\n")
        out.write("*NODE OUTPUT, NSET=N_LOWER_HOLE\nRF\n")
        out.write("*NODE OUTPUT\nU\n")
        out.write("*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, MISESAVG, EVOL, SDV\n")
        out.write("*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2\n")
        out.write("*END STEP\n")

        out.write("*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=5000\n")
        if step2_solver_mode.upper() == "STATIC":
            out.write("*STATIC\n0.002, 1.0, 1.0E-14, 0.005\n")
        elif step2_solver_mode.upper() == "RIKS":
            out.write("*STATIC, RIKS\n0.002, 1.0, 1.0E-14, 0.05, 1.0\n")
        else:
            raise ValueError("Unsupported step2_solver_mode: %r" % (step2_solver_mode,))
        out.write("*BOUNDARY, OP=MOD\n")
        out.write("N_RP, 2, 2, %s\n" % _format_bc_u2(target_u2_f))
        out.write("*OUTPUT, FIELD, FREQUENCY=5\n")
        out.write("*NODE OUTPUT, NSET=N_RP\nU, RF\n")
        out.write("*NODE OUTPUT, NSET=N_LOWER_HOLE\nRF\n")
        out.write("*NODE OUTPUT\nU\n")
        out.write("*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, MISESAVG, EVOL, SDV\n")
        out.write("*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2\n")
        out.write("*END STEP\n")


class Case3DefectResolutionOrchestrator(object):
    """
    Isolated Case 3 defect-resolution orchestrator (Package 298 R1).
    Supports Phase 1+2 corrections and configurable single-variable experimental modes.
    """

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
        self.current_tip_x = NOTCH_X_MM
        self.current_tip_y = NOTCH_Y_MM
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
    ):
        """
        Governed severance stopping logic (retains exact 5% peak load-drop threshold).
        Requires:
        - Finite current_tip_x, current_rf2, and peak_rf2 (fails closed otherwise).
        - Authentic load drop (peak_rf2 > 0 and current_rf2 < 0.05 * peak_rf2).
        - Authentic boundary-reaching or ligament-severance evidence:
          (current_tip_x >= 64.0 OR current_arc_length >= 62.0 OR (far_boundary_severed is True and current_tip_x > 36.5)).
        - Rejects temporary low force without ligament severance and failed incomplete solver jobs.
        """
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

        threshold = LOAD_DROP_COMPLETION_RATIO * peak
        if rf2 >= threshold:
            return False, None

        boundary_reached = (tip_x >= CRACK_COMPLETION_X_MM)
        arc_reached = (arc_len is not None and arc_len >= CRACK_COMPLETION_ARC_LENGTH_MM)
        ligament_confirmed = (far_boundary_severed is True and tip_x > POST_HOLE_X_MM)

        if boundary_reached or arc_reached or ligament_confirmed:
            return True, (
                "PLATE_SEVERED_LOAD_DROP_BELOW_5PCT "
                "(RF2=%.6f kN < %.6f kN [5%% of peak %.6f kN], tip_x=%.4f mm, arc_s=%s, boundary=%s, ligament=%s)"
                % (
                    rf2,
                    threshold,
                    peak,
                    tip_x,
                    ("%.4f mm" % arc_len) if arc_len is not None else "N/A",
                    boundary_reached,
                    ligament_confirmed,
                )
            )

        return False, "TEMPORARY_LOW_FORCE_WITHOUT_LIGAMENT_SEVERANCE"

    def extract_cycle_state(self, job_name):
        """
        Extracts terminal state from ODB/state JSON/validated .dat+.sta.
        Never uses self.current_rf2 or self.coarse_u2_mm as stale fallbacks.
        Fallback selection depends strictly on field availability/validity, never rf2 <= 0.
        """
        out_json = os.path.join(self.run_dir, job_name + "_state.json")
        odb_path = os.path.join(self.run_dir, job_name + ".odb")
        dat_path = os.path.join(self.run_dir, job_name + ".dat")
        sta_path = os.path.join(self.run_dir, job_name + ".sta")

        state = None
        if os.path.isfile(out_json):
            with open(out_json, "r", encoding="utf-8-sig") as f:
                state = json.load(f)
        elif os.path.isfile(odb_path):
            if ABAQUS_AVAILABLE:
                state = extract_state_from_odb(odb_path, out_json, ref_y=self.current_tip_y)
            else:
                cmd = [
                    "abaqus", "python", os.path.abspath(__file__),
                    "--extract-odb", odb_path,
                    "--out-json", out_json,
                    "--ref-y", repr(self.current_tip_y),
                ]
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
        h_gp = {}
        for k, v in state.get("h_gp", {}).items():
            parts = k.split("_")
            h_gp[(int(parts[0]), int(parts[1]))] = float(v)

        if not u_nodal or not d_nodal or not h_gp:
            raise ValueError("Fail-closed: Incomplete field state in %s." % job_name)

        terminal_u2 = state.get("terminal_u2")
        if terminal_u2 is None and 999999 in u_nodal:
            terminal_u2 = u_nodal[999999][1]
        # Prefer full precision from u_nodal[999999] if state['terminal_u2'] was rounded
        if 999999 in u_nodal:
            u_rp = _require_finite_float(u_nodal[999999][1], "u_nodal[999999][1]", job_name)
            if terminal_u2 is None or abs(float(terminal_u2) - u_rp) < 1e-5:
                terminal_u2 = u_rp

        terminal_rf2 = state.get("terminal_rf2")
        peak_rf2 = state.get("peak_rf2")
        step1_rf2 = state.get("step1_rf2")
        provenance = dict(state.get("donor_provenance", {}))

        # Validate ODB-extracted terminal_u2, terminal_rf2, peak_rf2; fall back to .dat ONLY if missing/invalid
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
            if terminal_u2 is None or (isinstance(terminal_u2, float) and not math.isfinite(terminal_u2)):
                terminal_u2 = dat_res["terminal_u2"]
            else:
                # Reject inconsistent ODB vs DAT displacement
                _require_finite_float(terminal_u2, "terminal_u2", job_name)
                if abs(float(terminal_u2) - dat_res["terminal_u2"]) > 1e-5:
                    raise ValueError(
                        "Fail-closed: Inconsistent ODB terminal_u2 (%.10f) vs DAT terminal_u2 (%.10f) for %s"
                        % (float(terminal_u2), dat_res["terminal_u2"], job_name)
                    )
            terminal_rf2 = dat_res["terminal_rf2"]
            peak_rf2 = dat_res["peak_rf2"]
            if step1_rf2 is None:
                step1_rf2 = dat_res["step1_rf2"]
            provenance["rf_fallback"] = dat_res["donor_provenance"]
            provenance["step_name"] = state.get("step_name", dat_res["donor_provenance"]["step_name"])
            provenance["increment"] = state.get("increment", dat_res["donor_provenance"]["increment"])

        terminal_u2 = _require_finite_float(terminal_u2, "terminal_u2", job_name)
        terminal_rf2 = _require_finite_float(terminal_rf2, "terminal_rf2", job_name)
        peak_rf2 = _require_finite_float(peak_rf2, "peak_rf2", job_name)

        return {
            "u_nodal": u_nodal,
            "d_nodal": d_nodal,
            "h_gp": h_gp,
            "max_damage": _require_finite_float(state.get("max_damage", max(d_nodal.values())), "max_damage", job_name),
            "max_history_MPa": _require_finite_float(state.get("max_history_MPa", max(h_gp.values())), "max_history_MPa", job_name),
            "tip_x": _require_finite_float(state.get("tip_x", self.current_tip_x), "tip_x", job_name),
            "tip_y": _require_finite_float(state.get("tip_y", self.current_tip_y), "tip_y", job_name),
            "terminal_u2": terminal_u2,
            "terminal_rf2": terminal_rf2,
            "peak_rf2": peak_rf2,
            "step1_rf2": float(step1_rf2) if step1_rf2 is not None else None,
            "chronological_history": state.get("chronological_history"),
            "donor_provenance": provenance,
        }

    def transfer_state(self, donor_phys_inp, receiver_phys_inp, donor_state):
        """Transfers nodal u/d and GP history H using configured operator mode."""
        d_mesh = self._legacy.parse_physical_inp(donor_phys_inp)
        r_mesh = self._legacy.parse_physical_inp(receiver_phys_inp)
        donor_sha = compute_sha256(donor_phys_inp)
        receiver_sha = compute_sha256(receiver_phys_inp)
        remesh_performed = (donor_sha != receiver_sha) or (len(d_mesh["elements"]) != len(r_mesh["elements"]))

        recip_u, recip_d = self._legacy.transfer_nodal_fields(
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
            "recip_d": recip_d,
            "recip_h_gp": recip_h_gp,
            "donor_mesh_sha256": donor_sha,
            "receiver_mesh_sha256": receiver_sha,
            "remesh_performed": remesh_performed,
        }


def main():
    parser = argparse.ArgumentParser(description="Package 298 Case 3 Defect Resolution Orchestrator")
    parser.add_argument("--extract-odb", type=str, default=None, help="Extract state JSON from Abaqus ODB")
    parser.add_argument("--out-json", type=str, default=None, help="Output state JSON path")
    parser.add_argument("--ref-y", type=float, default=None, help="Reference Y coordinate for tip extraction")
    args = parser.parse_args()

    if args.extract_odb:
        out_json = args.out_json or (os.path.splitext(args.extract_odb)[0] + "_state.json")
        extract_state_from_odb(args.extract_odb, out_json, ref_y=args.ref_y)
        return

    print("Case3DefectResolutionOrchestrator ready (Package 298 R1).")


if __name__ == "__main__":
    main()
