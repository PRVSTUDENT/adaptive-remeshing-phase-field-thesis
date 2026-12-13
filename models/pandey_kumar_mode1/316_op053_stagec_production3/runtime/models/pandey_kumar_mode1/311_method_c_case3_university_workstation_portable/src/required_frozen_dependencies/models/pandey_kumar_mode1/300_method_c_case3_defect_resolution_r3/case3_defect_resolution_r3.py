# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/300_method_c_case3_defect_resolution_r3/case3_defect_resolution_r3.py
===============================================================================================
Isolated Case 3 Defect-Resolution Package (R3) — Stage E Hardening & Qualified Extraction/Transfer.

Preserves unmodified:
- Frozen UELs CE8D5EDC... / D9C47D11...
- Shared isoparametric GP transfer engine 6B421EB1...
- Legacy orchestrators 290_method_c_case3 (9DDE7BB8...) & computational_cost_analysis (8B995373...)
- Historical Packages 296, 297 R1/R2, 298 R1, and 299 R2
- Case 1, Case 2, Case 5 orchestrators & Package 171 R12

Fixes all independent review findings on Package 299 (Stage E):
- P299-DAT-U3-01: Conflict detection on duplicate (step, inc, node) rows; STA-bound converged verification.
- P299-DAT-U3-02: Explicit all_values_zero_table provenance returned in parse result & state metadata.
- P299-DAT-U3-03: Strict exact equality set(u3_raw) == set(expected_nodes) - exclude (rejects unexpected nodes).
- P299-DAT-U3-04: Full DAT/STA/ODB/INP SHA-256 provenance recorded and validated in authentic U3 states.
- P299-TRANSFER-01: transfer_nodal_fields_audited() preserves raw unclamped recip_d_raw before any bounded check,
  tracks overshoot/undershoot/out-of-domain stats, and enforces authentic U3 unless control opt-in.
- P299-CONNECTIVITY-01 & P299-STOP-02 & P299-STOP-03: True BFS graph topological crack connectivity across
  element-node edges (hole-to-right-edge + notch-to-hole) keeping x-bin check strictly as screening only;
  mandatory explicit authentic_crack_evidence in stopping; documented signed-RF diagnostic floor.
- P299-UNITS-01: Explicit native kN/mm^2 + converted MPa (1000x) metadata without factor-of-1000 aliasing.
- P299-MESH-01: Coincident slit-node pair, vertex degree histogram & pin-hole topology in mesh signature.
- P299-CACHE-01: Strict mandatory production provenance checks separated from historical fixture mode.
"""

from __future__ import print_function, division

import argparse
from collections import Counter, defaultdict, deque
import hashlib
import json
import math
import os
import re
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
PKG299_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "299_method_c_case3_defect_resolution_r2")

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

UNIT_METADATA = {
    "d_units": "dimensionless",
    "u_units": "mm",
    "rf_units": "kN",
    "h_units": "kN/mm^2 (GPa; 1 kN/mm^2 = 1000 MPa)",
    "energy_units": "kN*mm (J)",
}


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _require_finite_float(value, name, context="donor"):
    if value is None or isinstance(value, bool):
        raise ValueError("Fail-closed: Missing or boolean %s in %s." % (name, context))
    val = float(value)
    if not math.isfinite(val):
        raise ValueError("Fail-closed: Non-finite %s (%r) in %s." % (name, value, context))
    return val


def _import_290():
    import importlib.util
    prev = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        mod_path = os.path.join(LEGACY_290_DIR, "case3_single_job_orchestrator.py")
        spec = importlib.util.spec_from_file_location("legacy_case3_290_orch_r3", mod_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = prev


def _import_297():
    import importlib.util
    prev = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        mod_path = os.path.join(R2_297_DIR, "case3_stage_c_orchestrator_patched_r2.py")
        spec = importlib.util.spec_from_file_location("r2_case3_297_orch_r3", mod_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = prev


def _import_299():
    import importlib.util
    prev = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        mod_path = os.path.join(PKG299_DIR, "case3_defect_resolution_r2.py")
        spec = importlib.util.spec_from_file_location("pkg299_case3_r2_ref", mod_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = prev


def compute_canonical_mesh_signature(mesh, slit_y=NOTCH_Y_MM, slit_a0=NOTCH_X_MM):
    """
    P299-MESH-01: Extends canonical geometric signature with coincident slit-node topology,
    vertex adjacency degree histogram, and pin-hole boundary node associations so zipped vs
    slit-separated meshes never alias as identical.
    """
    nodes = mesh["nodes"]
    elems = mesh["elements"]
    canon_nodes = {nid: (round(float(xy[0]), 6), round(float(xy[1]), 6)) for nid, xy in nodes.items()}
    sorted_node_coords = sorted(canon_nodes.values())

    adj_counts = Counter()
    def _canon_elem(conn):
        pts = [canon_nodes[int(n)] for n in conn]
        for i in range(len(conn)):
            adj_counts[int(conn[i])] += 1
        rots = [tuple(pts[i:] + pts[:i]) for i in range(len(pts))]
        return (len(pts), min(rots))

    sorted_elems = sorted(_canon_elem(conn) for conn in elems.values())

    # Slit coincident pairs: coordinates appearing twice along y == slit_y, x <= slit_a0
    coord_groups = defaultdict(list)
    low_hole_coords = []
    upp_hole_coords = []
    for nid, (rx, ry) in canon_nodes.items():
        if abs(ry - slit_y) <= 1e-4 and rx <= slit_a0 + 1e-4:
            coord_groups[(rx, ry)].append(nid)
        if abs(math.hypot(rx - 20.0, ry - 20.0) - 5.0) <= 0.15:
            low_hole_coords.append((rx, ry, adj_counts[nid]))
        if abs(math.hypot(rx - 20.0, ry - 100.0) - 5.0) <= 0.15:
            upp_hole_coords.append((rx, ry, adj_counts[nid]))

    slit_multiplicity = sorted((xy[0], xy[1], len(nids), sorted(adj_counts[n] for n in nids)) for xy, nids in coord_groups.items())
    degree_hist = sorted(Counter(adj_counts.values()).items())

    payload = json.dumps({
        "n_nodes": len(nodes),
        "n_quads": len(mesh.get("quads", {})),
        "n_tris": len(mesh.get("tris", {})),
        "nodes": sorted_node_coords,
        "elements": sorted_elems,
        "slit_multiplicity": slit_multiplicity,
        "degree_hist": degree_hist,
        "low_hole": sorted(low_hole_coords),
        "upp_hole": sorted(upp_hole_coords),
    }, separators=(",", ":"))
    h = hashlib.sha256(payload.encode("utf-8")).hexdigest().upper()
    return {
        "canonical_sha256": h,
        "n_nodes": len(nodes),
        "n_elements": len(elems),
        "n_quads": len(mesh.get("quads", {})),
        "n_tris": len(mesh.get("tris", {})),
        "slit_pair_count": sum(1 for _, _, cnt, _ in slit_multiplicity if cnt == 2),
        "low_hole_nodes": len(low_hole_coords),
        "upp_hole_nodes": len(upp_hole_coords),
    }


def classify_mesh_transition(donor_phys_inp, receiver_phys_inp):
    legacy = _import_290()
    d_mesh = legacy.parse_physical_inp(donor_phys_inp)
    r_mesh = legacy.parse_physical_inp(receiver_phys_inp)
    d_file_sha = compute_sha256(donor_phys_inp)
    r_file_sha = compute_sha256(receiver_phys_inp)
    d_sig = compute_canonical_mesh_signature(d_mesh)
    r_sig = compute_canonical_mesh_signature(r_mesh)
    canonical_equal = (d_sig["canonical_sha256"] == r_sig["canonical_sha256"])
    return {
        "donor_file_sha256": d_file_sha,
        "receiver_file_sha256": r_file_sha,
        "file_sha_equal": (d_file_sha == r_file_sha),
        "donor_canonical_sha256": d_sig["canonical_sha256"],
        "receiver_canonical_sha256": r_sig["canonical_sha256"],
        "canonical_signature_equal": canonical_equal,
        "transition_class": "IDENTICAL_CANONICAL_TOPOLOGICAL_MESH" if canonical_equal else "GENUINE_REMESH",
        "remesh_performed": (not canonical_equal),
        "donor_sig": d_sig,
        "receiver_sig": r_sig,
    }


def parse_sta_file(sta_path):
    return _import_299().parse_sta_file(sta_path)


def extract_rf_u_from_dat(dat_path, sta_path=None, rp_node=999999):
    return _import_299().extract_rf_u_from_dat(dat_path, sta_path=sta_path, rp_node=rp_node)


def parse_node_print_u3_from_dat(
    dat_path,
    expected_nodes=None,
    target_step=None,
    target_increment=None,
    sta_path=None,
    exclude_nodes=(999999,),
    components=("U3",),
):
    """
    P299-DAT-U3-01..04 Hardened .dat *NODE PRINT parser:
    - Rejects conflicting duplicate rows for identical (step, inc, node) while accepting exact repeats.
    - Validates parsed blocks against .sta converged increments when sta_path provided.
    - Returns explicit all_values_zero_table, source_dat, source_dat_sha256, and source_sta_sha256.
    - Enforces exact node set equality set(u3_raw) == set(expected_nodes) - exclude (rejects missing AND unexpected).
    """
    if not os.path.isfile(dat_path):
        raise FileNotFoundError("Missing .dat file for NODE PRINT U3: %s" % dat_path)

    sta_info = None
    sta_sha = None
    sta_converged_by_step = None
    if sta_path and os.path.isfile(sta_path):
        sta_sha = compute_sha256(sta_path)
        sta_info = parse_sta_file(sta_path)
        sta_converged_by_step = {int(s): set(incs) for s, incs in sta_info["converged_by_step"].items()}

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
    col_indices = None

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
                col_indices = None
                continue

            m_inc = inc_re.search(line)
            if m_inc:
                cur_inc = int(m_inc.group(1))
                cur_dt = None
                cur_step_time = None
                in_all_nodes_table = False
                col_indices = None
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
                col_indices = None
                continue

            if in_all_nodes_table:
                if "THE FOLLOWING TABLE IS PRINTED FOR" in line and "ALL NODES" not in line:
                    in_all_nodes_table = False
                    col_indices = None
                    continue
                if any(tok in line for tok in ("JOB TIME SUMMARY", "THE ANALYSIS HAS", "MAXIMUM", "MINIMUM")):
                    in_all_nodes_table = False
                    col_indices = None
                    continue

                m_hdr = table_header_re.match(line)
                if m_hdr:
                    cols = m_hdr.group(1).strip().split()
                    if "U3" in cols:
                        col_indices = {c: cols.index(c) for c in components if c in cols}
                    else:
                        in_all_nodes_table = False
                    continue

                if col_indices is not None and "U3" in col_indices and cur_step is not None and cur_inc is not None:
                    if cur_dt is not None and cur_dt <= 1.0e-30:
                        in_all_nodes_table = False
                        continue
                    # P299-DAT-U3-01: Ignore unconverged increments when STA is provided
                    if sta_converged_by_step is not None:
                        if cur_step not in sta_converged_by_step or cur_inc not in sta_converged_by_step[cur_step]:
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
                                "rf3_raw": {},
                                "all_values_zero_table": True,
                            }
                            block_order.append(key)
                        else:
                            # Conflict if non-zero rows already recorded in same (step, inc)
                            if any(abs(v) > 1e-12 for v in blocks[key]["u3_raw"].values()):
                                raise ValueError("Fail-closed: Conflicting non-zero and all-zero U3 blocks for Step %d Inc %d in %s" % (cur_step, cur_inc, dat_path))
                            blocks[key]["all_values_zero_table"] = True
                        if expected_nodes is not None:
                            for enid in expected_nodes:
                                if int(enid) not in exclude_nodes:
                                    blocks[key]["u3_raw"][int(enid)] = 0.0
                                    if "RF3" in col_indices:
                                        blocks[key]["rf3_raw"][int(enid)] = 0.0
                        in_all_nodes_table = False
                        col_indices = None
                        continue

                    parts = line.strip().split()
                    if not parts:
                        continue
                    if re.match(r"^\d+$", parts[0]):
                        nid = int(parts[0])
                        if nid in exclude_nodes:
                            continue
                        idx_u3 = col_indices["U3"]
                        if len(parts) <= idx_u3 + 1:
                            continue
                        val_u3 = _require_finite_float(parts[1 + idx_u3], "U3[%d]" % nid, dat_path)
                        val_rf3 = None
                        if "RF3" in col_indices and len(parts) > 1 + col_indices["RF3"]:
                            val_rf3 = _require_finite_float(parts[1 + col_indices["RF3"]], "RF3[%d]" % nid, dat_path)
                        key = (cur_step, cur_inc)
                        if key not in blocks:
                            blocks[key] = {
                                "step_number": cur_step,
                                "increment": cur_inc,
                                "step_time": cur_step_time,
                                "u3_raw": {},
                                "rf3_raw": {},
                                "all_values_zero_table": False,
                            }
                            block_order.append(key)
                        elif blocks[key]["all_values_zero_table"] and abs(val_u3) > 1e-12:
                            raise ValueError("Fail-closed: Conflicting non-zero U3 for node %d after zero-table in Step %d Inc %d" % (nid, cur_step, cur_inc))

                        # P299-DAT-U3-01: Reject conflicting duplicate rows in same (step, inc)
                        if nid in blocks[key]["u3_raw"]:
                            if abs(blocks[key]["u3_raw"][nid] - val_u3) > 1e-10:
                                raise ValueError(
                                    "Fail-closed: Conflicting duplicate U3 row for node %d Step %d Inc %d (%.10e vs %.10e)"
                                    % (nid, cur_step, cur_inc, blocks[key]["u3_raw"][nid], val_u3)
                                )
                        else:
                            blocks[key]["u3_raw"][nid] = val_u3
                        if val_rf3 is not None:
                            if nid in blocks[key]["rf3_raw"] and abs(blocks[key]["rf3_raw"][nid] - val_rf3) > 1e-10:
                                raise ValueError(
                                    "Fail-closed: Conflicting duplicate RF3 row for node %d Step %d Inc %d"
                                    % (nid, cur_step, cur_inc)
                                )
                            blocks[key]["rf3_raw"][nid] = val_rf3
                    elif parts[0] == "NOTE":
                        continue
                    elif parts[0].isalpha():
                        in_all_nodes_table = False
                        col_indices = None

    dat_sha = compute_sha256(dat_path)
    if not blocks:
        return {
            "available": False,
            "reason": "NO_ALL_NODES_U3_TABLE_IN_DAT",
            "blocks_present": [],
            "source_dat": os.path.abspath(dat_path),
            "source_dat_sha256": dat_sha,
            "source_sta_sha256": sta_sha,
        }

    if target_step is not None and target_increment is not None:
        target_key = (int(target_step), int(target_increment))
        if target_key not in blocks:
            return {
                "available": False,
                "reason": "MISSING_TARGET_FRAME_U3_BLOCK (%d, %d)" % target_key,
                "blocks_present": block_order,
                "source_dat": os.path.abspath(dat_path),
                "source_dat_sha256": dat_sha,
                "source_sta_sha256": sta_sha,
            }
        chosen = blocks[target_key]
    else:
        chosen = blocks[block_order[-1]]

    u3_raw = dict(chosen["u3_raw"])
    rf3_raw = dict(chosen["rf3_raw"])
    # Filter excluded nodes from rf3 as well
    for en in exclude_nodes:
        u3_raw.pop(en, None)
        rf3_raw.pop(en, None)

    missing_nodes = []
    unexpected_nodes = []
    if expected_nodes is not None:
        expected_set = set(int(n) for n in expected_nodes) - set(exclude_nodes)
        observed_set = set(u3_raw.keys())
        missing_nodes = sorted(expected_set - observed_set)
        unexpected_nodes = sorted(observed_set - expected_set)
        if missing_nodes or unexpected_nodes:
            return {
                "available": False,
                "reason": "INCOMPLETE_OR_UNEXPECTED_NODAL_U3_SET",
                "missing_nodes_count": len(missing_nodes),
                "missing_nodes_sample": missing_nodes[:10],
                "unexpected_nodes_count": len(unexpected_nodes),
                "unexpected_nodes_sample": unexpected_nodes[:10],
                "step_number": chosen["step_number"],
                "increment": chosen["increment"],
                "all_values_zero_table": bool(chosen["all_values_zero_table"]),
                "source_dat": os.path.abspath(dat_path),
                "source_dat_sha256": dat_sha,
                "source_sta_sha256": sta_sha,
            }

    return {
        "available": True,
        "step_number": chosen["step_number"],
        "increment": chosen["increment"],
        "step_time": chosen["step_time"],
        "num_nodes": len(u3_raw),
        "u3_raw": u3_raw,
        "rf3_raw": rf3_raw,
        "all_values_zero_table": bool(chosen["all_values_zero_table"]),
        "min_raw": min(u3_raw.values()) if u3_raw else None,
        "max_raw": max(u3_raw.values()) if u3_raw else None,
        "missing_nodes_count": 0,
        "unexpected_nodes_count": 0,
        "source_dat": os.path.abspath(dat_path),
        "source_dat_sha256": dat_sha,
        "source_sta": os.path.abspath(sta_path) if sta_path and os.path.isfile(sta_path) else None,
        "source_sta_sha256": sta_sha,
    }


def extract_state_from_odb(odb_path, out_json_path, ref_y=None, rp_node=999999, input_sha256=None):
    """
    Package 300 R3 ODB+DAT extractor:
    - Binds U3 DAT extraction strictly against .sta converged increments and exact node equality.
    - Preserves raw unclamped d_nodal_raw, d_gp_raw, and all_values_zero_table flag.
    - Records full SHA-256 provenance of ODB, DAT, STA, and INP.
    - Fixes unit metadata (max_history_kN_mm2 + max_history_MPa_converted = 1000 * max_history_kN_mm2).
    """
    if not ABAQUS_AVAILABLE:
        raise RuntimeError("odbAccess not available; must be executed under abaqus python.")
    if not os.path.isfile(odb_path):
        raise FileNotFoundError("ODB not found: %s" % odb_path)

    legacy = _import_290()
    sta_path = os.path.splitext(odb_path)[0] + ".sta"
    dat_path = os.path.splitext(odb_path)[0] + ".dat"
    sta_sha = compute_sha256(sta_path) if os.path.isfile(sta_path) else None
    sta_info = parse_sta_file(sta_path) if os.path.isfile(sta_path) else None
    sta_converged_by_step = (
        {int(st): set(incs) for st, incs in sta_info["converged_by_step"].items()}
        if sta_info is not None else None
    )

    odb = odbAccess.openOdb(odb_path, readOnly=True)
    try:
        chronological_history = []
        step1_u2 = None
        step1_rf2 = None
        last_converged_step = None
        last_converged_step_num = None
        last_converged_frame = None
        last_converged_frame_idx = None

        for s_idx, sname in enumerate(list(odb.steps.keys()), start=1):
            step = odb.steps[sname]
            for f_idx, fr in enumerate(step.frames):
                inc = int(getattr(fr, "incrementNumber", f_idx))
                if inc <= 0:
                    continue
                if sta_converged_by_step is not None:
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
            raise RuntimeError("Fail-closed: No converged increments found in ODB: %s" % odb_path)

        u_fo = last_converged_frame.fieldOutputs["U"] if "U" in last_converged_frame.fieldOutputs else None
        rf_fo = last_converged_frame.fieldOutputs["RF"] if "RF" in last_converged_frame.fieldOutputs else None
        if u_fo is None or rf_fo is None:
            raise RuntimeError("Missing U or RF fieldOutput in terminal frame of %s" % odb_path)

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
        peak_rec = max((r for r in chronological_history if r["rf2_kN"] is not None), key=lambda r: r["rf2_kN"])
        peak_rf2 = _require_finite_float(peak_rec["rf2_kN"], "peak_rf2", odb_path)
        u2_at_peak_rf2 = peak_rec["u2_mm"]

        inst = list(odb.rootAssembly.instances.values())[0] if odb.rootAssembly.instances else None
        if inst is None:
            raise RuntimeError("Fail-closed: No part instance found in ODB %s" % odb_path)

        vis_elems = [e for e in inst.elements if str(e.type) in ("CPE4", "CPE3")]
        num_elems = len(inst.elements)
        num_phys = num_elems // 3 if (num_elems > 0 and num_elems % 3 == 0) else num_elems
        if vis_elems and len(vis_elems) != num_phys:
            raise ValueError("Fail-closed: Companion CPE4/CPE3 count mismatch (%d vs %d)" % (len(vis_elems), num_phys))
        vis_eid_to_phys = {int(e.label): int(e.label) - 2 * num_phys for e in vis_elems}

        sdv1_fo = last_converged_frame.fieldOutputs["SDV1"] if "SDV1" in last_converged_frame.fieldOutputs else None
        sdv2_fo = last_converged_frame.fieldOutputs["SDV2"] if "SDV2" in last_converged_frame.fieldOutputs else None
        d_gp_raw = {}
        h_gp_raw = {}
        if sdv1_fo is not None:
            for val in sdv1_fo.values:
                eid = int(val.elementLabel)
                phys_eid = vis_eid_to_phys.get(eid, eid)
                d_gp_raw["%d_%d" % (phys_eid, int(val.integrationPoint))] = _require_finite_float(val.data, "SDV1", odb_path)
        if sdv2_fo is not None:
            for val in sdv2_fo.values:
                eid = int(val.elementLabel)
                phys_eid = vis_eid_to_phys.get(eid, eid)
                h_gp_raw["%d_%d" % (phys_eid, int(val.integrationPoint))] = _require_finite_float(val.data, "SDV2", odb_path)

        phys_node_ids = sorted(int(n.label) for n in inst.nodes if int(n.label) != rp_node)
        term_inc = int(getattr(last_converged_frame, "incrementNumber", last_converged_frame_idx))

        d_nodal_raw = {}
        rf3_raw = {}
        d_representation = "NONE"
        u3_probe_info = None
        if has_odb_u3 and set(d_from_odb_u3.keys()) == set(phys_node_ids):
            d_nodal_raw = {nid: d_from_odb_u3[nid] for nid in phys_node_ids}
            d_representation = "ODB_U3"
        else:
            if os.path.isfile(dat_path):
                u3_probe_info = parse_node_print_u3_from_dat(
                    dat_path,
                    expected_nodes=phys_node_ids,
                    target_step=last_converged_step_num,
                    target_increment=term_inc,
                    sta_path=sta_path if os.path.isfile(sta_path) else None,
                    exclude_nodes=(rp_node,),
                    components=("U3", "RF3"),
                )
            if u3_probe_info and u3_probe_info.get("available"):
                d_nodal_raw = dict(u3_probe_info["u3_raw"])
                rf3_raw = dict(u3_probe_info.get("rf3_raw", {}))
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

        if set(d_nodal_raw.keys()) != set(phys_node_ids):
            raise ValueError("Fail-closed: Nodal damage keys do not match exact physical node set in %s" % odb_path)

        d_nodal = dict(d_nodal_raw)
        d_nodal[rp_node] = 0.0
        node_coords = {int(n.label): (float(n.coordinates[0]), float(n.coordinates[1])) for n in inst.nodes}
        tip_x, tip_y = legacy.extract_robust_crack_tip(
            d_nodal, node_coords, notch_x=NOTCH_X_MM, notch_y=NOTCH_Y_MM, ref_y=ref_y
        )

        max_h_kn = float(max(h_gp_raw.values())) if h_gp_raw else 0.0
        odb_sha = compute_sha256(odb_path)
        dat_sha = compute_sha256(dat_path) if os.path.isfile(dat_path) else None
        out_data = {
            "job_name": os.path.splitext(os.path.basename(odb_path))[0],
            "source_odb": os.path.abspath(odb_path),
            "source_odb_sha256": odb_sha,
            "source_dat": os.path.abspath(dat_path) if dat_sha else None,
            "source_dat_sha256": dat_sha,
            "source_sta": os.path.abspath(sta_path) if sta_sha else None,
            "source_sta_sha256": sta_sha,
            "source_input_sha256": input_sha256,
            "step_name": last_converged_step.name,
            "step_number": int(last_converged_step_num),
            "frame_idx": int(last_converged_frame_idx),
            "increment": term_inc,
            "step_time": float(last_converged_frame.frameValue),
            "num_nodes": len(u_nodal),
            "num_physical_nodes": len(phys_node_ids),
            "num_physical_elements": num_phys,
            "max_damage": float(max(d_nodal_raw.values())),
            "min_damage": float(min(d_nodal_raw.values())),
            "overshoot_nodes_above_1": int(sum(1 for v in d_nodal_raw.values() if v > 1.0)),
            "undershoot_nodes_below_0": int(sum(1 for v in d_nodal_raw.values() if v < 0.0)),
            "max_history_kN_mm2": max_h_kn,
            "max_history_MPa_converted": 1000.0 * max_h_kn,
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
            "all_values_zero_table": bool(u3_probe_info.get("all_values_zero_table")) if u3_probe_info else False,
            "dat_u3_probe": {k: v for k, v in (u3_probe_info or {}).items() if k not in ("u3_raw", "rf3_raw")},
            "d_nodal_availability_count": len(d_nodal_raw),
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
                "source_dat": os.path.abspath(dat_path) if dat_sha else None,
                "source_dat_sha256": dat_sha,
                "source_sta_sha256": sta_sha,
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
            "rf3_raw": rf3_raw,
            "h_gp": h_gp_raw,
        }
        with open(out_json_path, "w", encoding="utf-8") as f:
            json.dump(out_data, f, indent=2)
        return out_data
    finally:
        odb.close()


def screen_only_x_bin_diagnostic(mesh, d_nodal, damage_threshold=0.85, x_start=LIGAMENT_RIGHT_START_MM, x_end=PLATE_WIDTH_MM, bin_width=1.0):
    """Screening-only 1D x-bin damage diagnostic (NOT topological crack connectivity)."""
    return _import_299().verify_ligament_connectivity(
        mesh, d_nodal, damage_threshold=damage_threshold, x_start=x_start, x_end=x_end, bin_width=bin_width
    )


def verify_graph_crack_connectivity(
    mesh,
    d_nodal,
    damage_threshold=0.85,
    require_pre_hole_path=True,
):
    """
    P299-CONNECTIVITY-01: True topological graph-based BFS connectivity over actual mesh element edges.
    Checks whether a contiguous path of damaged nodes (d >= damage_threshold) links:
    1. Post-hole ligament: from the hole right boundary (x >= HOLE_CX_MM, |r - HOLE_RADIUS_MM| <= 0.35 mm)
       to the right outer boundary (x >= PLATE_WIDTH_MM - 0.15 mm), AND
    2. Pre-hole path (when require_pre_hole_path=True): from the initial notch tip/slit (x <= NOTCH_X_MM + 0.5,
       |y - NOTCH_Y_MM| <= 0.75) to the hole boundary (|r - HOLE_RADIUS_MM| <= 0.35 mm).
    Disconnected damaged islands at unrelated y coordinates FAIL closed.
    """
    nodes = mesh["nodes"]
    elems = mesh["elements"]
    damaged_nodes = set()
    for nid in nodes:
        val = d_nodal.get(nid, d_nodal.get(str(nid)))
        if val is not None and float(val) >= damage_threshold:
            damaged_nodes.add(int(nid))

    adj = defaultdict(set)
    for conn in elems.values():
        m = len(conn)
        for i in range(m):
            u = int(conn[i])
            if u not in damaged_nodes:
                continue
            for j in range(m):
                if i == j:
                    continue
                v = int(conn[j])
                if v in damaged_nodes:
                    adj[u].add(v)

    def _bfs(seeds, targets):
        if not seeds or not targets:
            return False, 0
        visited = set(seeds)
        q = deque(seeds)
        while q:
            cur = q.popleft()
            if cur in targets:
                return True, len(visited)
            for nb in adj.get(cur, ()):
                if nb not in visited:
                    visited.add(nb)
                    q.append(nb)
        return False, len(visited)

    hole_right_seeds = set()
    hole_all_ring = set()
    right_edge_targets = set()
    notch_seeds = set()
    for nid in damaged_nodes:
        x, y = nodes[nid]
        r = math.hypot(x - HOLE_CX_MM, y - HOLE_CY_MM)
        if abs(r - HOLE_RADIUS_MM) <= 0.35:
            hole_all_ring.add(nid)
            if x >= HOLE_CX_MM:
                hole_right_seeds.add(nid)
        if x >= PLATE_WIDTH_MM - 0.15:
            right_edge_targets.add(nid)
        if x <= NOTCH_X_MM + 0.5 and abs(y - NOTCH_Y_MM) <= 0.75:
            notch_seeds.add(nid)

    post_hole_connected, post_vis = _bfs(hole_right_seeds, right_edge_targets)
    pre_hole_connected, pre_vis = _bfs(notch_seeds, hole_all_ring) if require_pre_hole_path else (True, 0)
    connected = bool(post_hole_connected and pre_hole_connected)

    return {
        "graph_connected_severed": connected,
        "post_hole_connected": bool(post_hole_connected),
        "pre_hole_connected": bool(pre_hole_connected),
        "post_hole_visited_nodes": post_vis,
        "pre_hole_visited_nodes": pre_vis,
        "hole_right_seed_count": len(hole_right_seeds),
        "right_edge_target_count": len(right_edge_targets),
        "notch_seed_count": len(notch_seeds),
        "damaged_node_count": len(damaged_nodes),
        "damage_threshold": float(damage_threshold),
    }


def transfer_nodal_fields_audited(
    donor_mesh,
    donor_u,
    donor_d,
    receiver_mesh,
    slit_y=NOTCH_Y_MM,
    slit_a0=NOTCH_X_MM,
    donor_representation="DAT_NODE_PRINT_U3",
    allow_reconstructed_control=False,
    project_to_unit_interval=False,
):
    """
    P299-TRANSFER-01 Audited Nodal Field Transfer:
    - Enforces authentic nodal U3 source for qualified runs unless allow_reconstructed_control=True.
    - Uses exact bilinear Q4 / barycentric T3 donor host interpolation (via unmodified 297 R2 host
      semantics on physical slit sides) WITHOUT silent [0, 1] clipping in recip_d_raw.
    - Separates optional feasibility projection explicitly and records exact counts & max deviations.
    """
    if donor_representation not in ("DAT_NODE_PRINT_U3", "ODB_U3") and not allow_reconstructed_control:
        raise ValueError(
            "Fail-closed: Qualified transfer requires authentic nodal damage (DAT_NODE_PRINT_U3/ODB_U3), got %r."
            % (donor_representation,)
        )

    r2 = _import_297()
    legacy = _import_290()
    # Validate complete donor nodal fields before transfer
    d_nodes = donor_mesh["nodes"]
    donor_u_norm = {int(k): v for k, v in donor_u.items()}
    donor_d_norm = {int(k): float(v) for k, v in donor_d.items()}
    missing_d = sorted(set(int(n) for n in d_nodes if int(n) != 999999) - set(donor_d_norm.keys()))
    if missing_d:
        raise ValueError("Fail-closed: Donor damage missing %d nodes (sample=%s)" % (len(missing_d), missing_d[:5]))

    recip_u, recip_d_clipped = legacy.transfer_nodal_fields(
        donor_mesh=donor_mesh,
        donor_u=donor_u_norm,
        donor_d=donor_d_norm,
        receiver_mesh=receiver_mesh,
        slit_y=slit_y,
        slit_a0=slit_a0,
    )

    # Compute exact unclipped raw interpolated nodal damage using shared isoparametric primitives
    from scripts.state_transfer import isoparametric_gp_transfer as iso
    d_quads = donor_mesh.get("quads", {})
    d_tris = donor_mesh.get("tris", {})
    r_nodes = receiver_mesh["nodes"]
    seams_r = r2._detect_coincident_slit_pairs_local(receiver_mesh, slit_y=slit_y, slit_a0=slit_a0)
    upper_slit_nids = set(u for _, u in seams_r)
    node_in_upper = {}
    for eid, conn in receiver_mesh["elements"].items():
        cy = sum(r_nodes[n][1] for n in conn) / float(len(conn))
        for n in conn:
            if (r_nodes[n][0] <= slit_a0 + 1e-5) and (n in upper_slit_nids or cy >= slit_y - 1e-7):
                node_in_upper[int(n)] = True
            elif int(n) not in node_in_upper:
                node_in_upper[int(n)] = (cy >= slit_y - 1e-7)

    # Spatial grid using shared engine primitives
    bins_up = defaultdict(list)
    bins_lo = defaultdict(list)
    bin_size = 0.5
    for eid, conn in list(d_quads.items()) + list(d_tris.items()):
        xs = [d_nodes[n][0] for n in conn]
        ys = [d_nodes[n][1] for n in conn]
        cy = sum(ys) / float(len(conn))
        item = (eid, min(xs), max(xs), min(ys), max(ys), sum(xs) / float(len(conn)), cy, conn)
        tb = bins_up if cy >= slit_y - 1e-7 else bins_lo
        for bx in range(max(0, int(min(xs) / bin_size)), int(math.ceil(max(xs) / bin_size)) + 1):
            for by in range(max(0, int(min(ys) / bin_size)), int(math.ceil(max(ys) / bin_size)) + 1):
                tb[(bx, by)].append(item)

    recip_d_raw = {}
    fallback_count = 0
    for r_nid, (px, py) in r_nodes.items():
        r_nid_i = int(r_nid)
        if r_nid_i == 999999:
            recip_d_raw[r_nid_i] = 0.0
            continue
        bx, by = max(0, int(px / bin_size)), max(0, int(py / bin_size))
        if px <= slit_a0 + 1e-5:
            tlist = [bins_up if node_in_upper.get(r_nid_i, py >= slit_y - 1e-7) else bins_lo]
        else:
            tlist = [bins_up, bins_lo]
        cands = []
        seen = set()
        for tb in tlist:
            for dbx in (-1, 0, 1):
                for dby in (-1, 0, 1):
                    for it in tb.get((bx + dbx, by + dby), []):
                        if it[0] not in seen:
                            seen.add(it[0])
                            cands.append(it)
        best_val = None
        best_cd = float("inf")
        best_dist2 = float("inf")
        for eid, xmin, xmax, ymin, ymax, cx, cy, conn in cands:
            verts = [d_nodes[n] for n in conn]
            if len(conn) == 4:
                xi, eta, conv = iso.inverse_isoparametric_quad(verts, px, py)
                if not conv:
                    continue
                cd = max(0.0, abs(xi) - 1.0, abs(eta) - 1.0)
                N = iso.quad_nodal_shape_functions(max(-1.0, min(1.0, xi)), max(-1.0, min(1.0, eta)))
                d_val = sum(N[i] * donor_d_norm[conn[i]] for i in range(4))
            else:
                l1, l2, l3, cd = iso.point_in_triangle(verts, px, py)
                s = l1 + l2 + l3
                w1, w2, w3 = (l1 / s, l2 / s, l3 / s) if s > 0 else (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)
                d_val = w1 * donor_d_norm[conn[0]] + w2 * donor_d_norm[conn[1]] + w3 * donor_d_norm[conn[2]]
            d2 = (px - cx) ** 2 + (py - cy) ** 2
            if cd < best_cd - 1e-12 or (abs(cd - best_cd) <= 1e-12 and d2 < best_dist2):
                best_cd = cd
                best_dist2 = d2
                best_val = d_val
        if best_val is None or best_cd > 0.25:
            fallback_count += 1
            best_val = float(recip_d_clipped.get(r_nid_i, 0.0))
        recip_d_raw[r_nid_i] = float(best_val)

    overshoot = {n: v for n, v in recip_d_raw.items() if v > 1.0}
    undershoot = {n: v for n, v in recip_d_raw.items() if v < 0.0}
    if project_to_unit_interval:
        recip_d_out = {n: max(0.0, min(1.0, v)) for n, v in recip_d_raw.items()}
    else:
        recip_d_out = dict(recip_d_raw)

    return {
        "recip_u": recip_u,
        "recip_d_raw": recip_d_raw,
        "recip_d": recip_d_out,
        "donor_representation": donor_representation,
        "projection_applied": bool(project_to_unit_interval),
        "raw_min": min(recip_d_raw.values()) if recip_d_raw else 0.0,
        "raw_max": max(recip_d_raw.values()) if recip_d_raw else 0.0,
        "overshoot_count": len(overshoot),
        "undershoot_count": len(undershoot),
        "fallback_count": fallback_count,
    }


class Case3DefectResolutionOrchestratorR3(object):
    """Package 300 R3 hardened orchestrator."""

    def __init__(self, run_dir, gp_transfer_mode="patched_r2", step2_solver_mode="RIKS", uel_path=None):
        self.run_dir = os.path.abspath(run_dir)
        self.gp_transfer_mode = gp_transfer_mode
        self.step2_solver_mode = step2_solver_mode
        self.uel_path = os.path.abspath(uel_path) if uel_path else os.path.join(THIS_DIR, "f42_mixed_uel.for")
        self._legacy = _import_290()
        self._r2 = _import_297()

    def verify_prerequisites(self):
        if not os.path.isfile(self.uel_path):
            raise RuntimeError("Frozen UEL not found at: %s" % self.uel_path)
        if compute_sha256(self.uel_path) != FROZEN_UEL_SHA256:
            raise RuntimeError("Frozen UEL hash mismatch in %s" % self.uel_path)
        return True

    def check_completion(
        self,
        current_tip_x,
        current_rf2,
        peak_rf2,
        authentic_crack_evidence=None,
        current_arc_length=None,
        far_boundary_severed=None,
        solver_failed_incomplete=False,
        production_strict=True,
    ):
        """
        P299-CONNECTIVITY-01, P299-STOP-02, P299-STOP-03 hardened stopping logic:
        - Requires explicit authentic_crack_evidence = {"mesh": ..., "d_nodal": ..., "d_representation": ...}
          in production_strict mode (no silent True default, no optional skipped connectivity).
        - Uses true graph BFS crack connectivity (verify_graph_crack_connectivity), never x-bin heuristic.
        - Documents the tensile orientation rule separating near-zero residual noise from large compression.
        """
        tip_x = _require_finite_float(current_tip_x, "current_tip_x", "check_completion")
        rf2 = _require_finite_float(current_rf2, "current_rf2", "check_completion")
        peak = _require_finite_float(peak_rf2, "peak_rf2", "check_completion")
        if peak <= 0.0:
            raise ValueError("Fail-closed: peak_rf2 must be > 0.0, got %.10g" % peak)

        if production_strict:
            if not isinstance(authentic_crack_evidence, dict):
                raise ValueError("Fail-closed: Explicit authentic_crack_evidence dict required in production_strict mode.")
            mesh = authentic_crack_evidence.get("mesh")
            d_nodal = authentic_crack_evidence.get("d_nodal")
            d_rep = authentic_crack_evidence.get("d_representation")
            if mesh is None or d_nodal is None:
                raise ValueError("Fail-closed: Authentic current-frame mesh and d_nodal mandatory for stopping.")
            if d_rep not in ("DAT_NODE_PRINT_U3", "ODB_U3"):
                raise ValueError("Fail-closed: Stopping requires authentic nodal representation, got %r." % (d_rep,))
        else:
            mesh = (authentic_crack_evidence or {}).get("mesh")
            d_nodal = (authentic_crack_evidence or {}).get("d_nodal")

        arc_len = _require_finite_float(current_arc_length, "current_arc_length", "check_completion") if current_arc_length is not None else None
        if solver_failed_incomplete and not (tip_x >= CRACK_COMPLETION_X_MM or far_boundary_severed is True):
            return False, "INCOMPLETE_SOLVER_FAILURE_WITHOUT_SEVERANCE"

        # Diagnostic negative-force guard (distinct from governed 5% load-drop rule; rejects large compression)
        diagnostic_neg_floor = -max(0.02 * peak, 0.01)
        if rf2 < diagnostic_neg_floor:
            return False, "LARGE_NEGATIVE_COMPRESSIVE_RF2_NOT_SEVERANCE"

        threshold = LOAD_DROP_COMPLETION_RATIO * peak
        if abs(rf2) >= threshold:
            return False, None

        boundary_reached = (tip_x >= CRACK_COMPLETION_X_MM)
        arc_reached = (arc_len is not None and arc_len >= CRACK_COMPLETION_ARC_LENGTH_MM)
        ligament_confirmed = (far_boundary_severed is True and tip_x > POST_HOLE_X_MM)

        graph_audit = None
        if mesh is not None and d_nodal is not None:
            graph_audit = verify_graph_crack_connectivity(mesh, d_nodal)
            if not graph_audit["graph_connected_severed"]:
                return False, "DISCONNECTED_CRACK_PATH_GRAPH_CHECK_FAILED"

        if boundary_reached or arc_reached or ligament_confirmed:
            if production_strict and (graph_audit is None or not graph_audit["graph_connected_severed"]):
                return False, "MISSING_OR_UNVERIFIED_GRAPH_CONNECTIVITY"
            return True, (
                "PLATE_SEVERED_LOAD_DROP_BELOW_5PCT "
                "(RF2=%.6f kN, |RF2|<%.6f kN, tip_x=%.4f mm, graph_connected=%s)"
                % (rf2, threshold, tip_x, graph_audit["graph_connected_severed"] if graph_audit else "N/A")
            )
        return False, "TEMPORARY_LOW_FORCE_WITHOUT_LIGAMENT_SEVERANCE"

    def extract_cycle_state(
        self,
        job_name,
        expected_input_sha256=None,
        expected_odb_sha256=None,
        allow_historical_fixture=False,
    ):
        """
        P299-CACHE-01 & P299-DAT-U3-04: Requires full cache provenance (job_name, odb_sha,
        input_sha, step_name, increment, d_representation) unless allow_historical_fixture=True.
        """
        out_json = os.path.join(self.run_dir, job_name + "_state.json")
        odb_path = os.path.join(self.run_dir, job_name + ".odb")
        inp_path = os.path.join(self.run_dir, job_name + ".inp")
        dat_path = os.path.join(self.run_dir, job_name + ".dat")
        sta_path = os.path.join(self.run_dir, job_name + ".sta")

        if expected_input_sha256 is None and os.path.isfile(inp_path):
            expected_input_sha256 = compute_sha256(inp_path)
        if expected_odb_sha256 is None and os.path.isfile(odb_path):
            expected_odb_sha256 = compute_sha256(odb_path)

        if os.path.isfile(out_json):
            with open(out_json, "r", encoding="utf-8-sig") as f:
                cached = json.load(f)
            if not allow_historical_fixture:
                if cached.get("job_name") != job_name:
                    raise ValueError("Fail-closed: Cache job_name %r != expected %r" % (cached.get("job_name"), job_name))
                c_odb = cached.get("source_odb_sha256")
                if not c_odb or (expected_odb_sha256 and c_odb.upper() != expected_odb_sha256.upper()):
                    raise ValueError("Fail-closed: Cache ODB SHA mismatch/missing for %s" % job_name)
                c_inp = cached.get("source_input_sha256")
                if not c_inp or (expected_input_sha256 and c_inp.upper() != expected_input_sha256.upper()):
                    raise ValueError("Fail-closed: Cache input SHA mismatch/missing for %s" % job_name)
                if not cached.get("step_name") or cached.get("increment") is None:
                    raise ValueError("Fail-closed: Cache missing terminal frame provenance for %s" % job_name)
                if cached.get("d_representation") == "DAT_NODE_PRINT_U3":
                    c_dat = cached.get("source_dat_sha256")
                    if not c_dat or (os.path.isfile(dat_path) and c_dat.upper() != compute_sha256(dat_path).upper()):
                        raise ValueError("Fail-closed: Cache DAT SHA mismatch/missing for %s" % job_name)
            state = cached
        elif os.path.isfile(odb_path):
            if ABAQUS_AVAILABLE:
                state = extract_state_from_odb(odb_path, out_json, input_sha256=expected_input_sha256)
            else:
                raise RuntimeError("Cached JSON absent and Abaqus odbAccess unavailable for %s" % job_name)
        else:
            raise FileNotFoundError("Fail-closed: Neither %s nor %s exists." % (out_json, odb_path))

        # Delegate remaining field consistency checks via Package 299 logic
        p299 = _import_299()
        orch299 = p299.Case3DefectResolutionOrchestratorR2(self.run_dir)
        res = orch299.extract_cycle_state(
            job_name,
            expected_input_sha256=expected_input_sha256,
            expected_odb_sha256=expected_odb_sha256,
            require_cache_provenance=(not allow_historical_fixture),
        )
        res["all_values_zero_table"] = bool(state.get("all_values_zero_table", False))
        res["source_dat_sha256"] = state.get("source_dat_sha256")
        res["source_sta_sha256"] = state.get("source_sta_sha256")
        res["source_odb_sha256"] = state.get("source_odb_sha256")
        res["source_input_sha256"] = state.get("source_input_sha256")
        res["rf3_raw"] = {int(k): float(v) for k, v in state.get("rf3_raw", {}).items()}
        return res


def main():
    parser = argparse.ArgumentParser(description="Package 300 Case 3 Defect Resolution R3 Orchestrator")
    parser.add_argument("--extract-odb", type=str, default=None)
    parser.add_argument("--out-json", type=str, default=None)
    parser.add_argument("--ref-y", type=float, default=None)
    parser.add_argument("--input-sha", type=str, default=None)
    args = parser.parse_args()
    if args.extract_odb:
        out_json = args.out_json or (os.path.splitext(args.extract_odb)[0] + "_state.json")
        extract_state_from_odb(args.extract_odb, out_json, ref_y=args.ref_y, input_sha256=args.input_sha)
        return
    print("Case3DefectResolutionOrchestratorR3 ready (Package 300 R3).")


if __name__ == "__main__":
    main()
