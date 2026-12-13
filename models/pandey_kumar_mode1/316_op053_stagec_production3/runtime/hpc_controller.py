# -*- coding: utf-8 -*-
"""
hpc_controller.py (Package 312 R1)
==================================
Compute Cluster 2019 (mlogin01.cluster / mmaster02) HPC artifact builder,
frozen-residual scientific evaluator (REV312-B01..B08), fail-closed watchdog/
datacheck receipt integration (REV312-B06), authentic F1852 marking visualizer
(REV312-B10), and gated sequential multi-cycle controller (REV312-B07).

Design invariants:
  - Zero unauthorized PBS submissions; live N3-N5 progression disabled until
    independent N2 scientific acceptance.
  - Operator execution entrypoint routes exclusively through
    scripts/hpc/Invoke-Mode1Execution.ps1 (adapter mode1-case3-methodc-v1)
    on verified /scratchtemp/pr21vyci/runs/mode1_312_case3_n2_n3_hpc.
  - Combined Step-1-Hold + Step-2-Advance N2 solve is explicitly classified as
    BOUNDED_DIAGNOSTIC_COMBINED_SOLVE_WITH_RETROSPECTIVE_SCIENTIFIC_GATE:
    any Step-1-Hold failure renders Step-2-Advance rejected and ineligible as an
    N3 donor.
"""

from __future__ import division, print_function

import csv
import hashlib
import importlib.util
import json
import math
import os
import shutil
import sys

import numpy as np

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PKG312_DIR = os.path.abspath(os.path.join(SRC_DIR, ".."))
REPO_ROOT = os.path.abspath(os.path.join(PKG312_DIR, "..", "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from conformal_f1852_remesher import evaluate_f1852_marking
from state_transfer_and_deck import (
    EXPECTED_N1_INP_SHA256,
    EXPECTED_N1_NPZ_SHA256,
    EXPECTED_UEL_V3_R2_SHA256,
    build_receiver_cycle_package,
    compute_sha256,
)


def _load_mod(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sn = _load_mod(
    "pkg312_ctrl_sn",
    os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale", "stage_n_preflight_and_transfer.py"),
)
n3 = _load_mod(
    "pkg312_ctrl_n3",
    os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale", "stage_n3_orchestrator_hardened.py"),
)
sl = sn.sl
v3r2 = sl.v3r2

REMOTE_RUN_DIR_DEFAULT = "/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_n3_hpc"
FROZEN_ACC = {
    "phase_stationarity_inf_max_kNmm": 1.0e-6,
    "projection_residual_inf_max_kNmm": 1.0e-6,
    "mechanical_free_dof_inf_max_kN": 1.0e-7,
    "mechanical_dirichlet_rf_inf_max_kN": 1.0e-7,
    "mechanical_rp_coupling_abs_max_kN": 1.0e-7,
    "mpc_kinematic_error_max_mm": 1.0e-12,
    "damage_feasibility_tolerance": 1.0e-7,
    "common_point_healing_max": 1.0e-7,
    "hold_force_rel_pct_max": 5.0,
    "hold_u2_err_max_mm": 1.0e-6,
}


def _connected_damage_front(nodes, quads, tris, d_by_nid, thresh=0.5, notch_x=10.0, notch_y=70.0):
    """Compute notch-connected d >= thresh element cluster, connected tip_x, and max radius."""
    all_elems = {}
    all_elems.update(quads)
    all_elems.update(tris)
    node_to_elems = {}
    active_elems = set()
    seed_elems = set()
    for eid, conn in all_elems.items():
        if max(float(d_by_nid[n]) for n in conn) >= thresh:
            active_elems.add(eid)
            for n in conn:
                node_to_elems.setdefault(n, set()).add(eid)
                x, y = nodes[n]
                if x <= notch_x + 0.35 and abs(y - notch_y) <= 0.60 and float(d_by_nid[n]) >= thresh:
                    seed_elems.add(eid)

    connected = set()
    queue = sorted(seed_elems)
    while queue:
        cur = queue.pop(0)
        if cur in connected:
            continue
        connected.add(cur)
        for n in all_elems[cur]:
            for nb in node_to_elems.get(n, ()):
                if nb in active_elems and nb not in connected:
                    queue.append(nb)

    conn_nodes = sorted(set(n for eid in connected for n in all_elems[eid] if float(d_by_nid[n]) >= thresh))
    if not conn_nodes:
        return {
            "connected_elements": sorted(connected),
            "connected_elem_count": 0,
            "connected_node_count": 0,
            "connected_tip_x_mm": None,
            "connected_tip_y_mm": None,
            "connected_max_radial_mm": 0.0,
        }
    tip_nid = max(conn_nodes, key=lambda n: (nodes[n][0], -abs(nodes[n][1] - notch_y)))
    max_rad = max(math.hypot(nodes[n][0] - notch_x, nodes[n][1] - notch_y) for n in conn_nodes)
    return {
        "connected_elements": sorted(connected),
        "connected_elem_count": len(connected),
        "connected_node_count": len(conn_nodes),
        "connected_tip_x_mm": float(nodes[tip_nid][0]),
        "connected_tip_y_mm": float(nodes[tip_nid][1]),
        "connected_max_radial_mm": float(max_rad),
    }


def _load_initial_transferred_state(
    recv_inp_path,
    transferred_state_npz_path,
    phase_nids,
    expected_gp_keys,
    all_nids=None,
    require_incr_u_baselines=False,
):
    """Load and validate immutable transferred state arrays to initialize Hold audit."""
    if transferred_state_npz_path is None:
        base = recv_inp_path[:-4] if recv_inp_path.lower().endswith(".inp") else recv_inp_path
        candidate = base + "_transferred_state.npz"
        if os.path.isfile(candidate):
            transferred_state_npz_path = candidate

    if not transferred_state_npz_path or not os.path.isfile(transferred_state_npz_path):
        raise ValueError("Missing mandatory transferred state NPZ (%r) for initial Hold state" % transferred_state_npz_path)

    z = np.load(transferred_state_npz_path)
    p_nids = [int(n) for n in z["phase_nids"]]
    if len(p_nids) != len(set(p_nids)):
        raise ValueError("Duplicate phase_nids in transferred state NPZ")
    if set(p_nids) != set(phase_nids):
        raise ValueError("Transferred state phase_nids mismatch vs receiver deck")
    if len(z["lb_mapped"]) != len(p_nids):
        raise ValueError("lb_mapped length mismatch vs phase_nids")
    lb_mapped = {}
    for n, v in zip(p_nids, z["lb_mapped"]):
        fv = float(v)
        if not math.isfinite(fv) or fv < 0.0 or fv > 1.0:
            raise ValueError("Invalid/non-finite lb_mapped for node %d: %r" % (n, v))
        lb_mapped[n] = fv

    gp_pairs = [(int(e), int(k)) for e, k in zip(z["gp_eids"], z["gp_kpts"])]
    if len(gp_pairs) != len(set(gp_pairs)):
        raise ValueError("Duplicate GP keys in transferred state NPZ")
    if set(gp_pairs) != expected_gp_keys:
        raise ValueError("Transferred state GP keys mismatch vs receiver deck (%d != %d)" % (len(gp_pairs), len(expected_gp_keys)))
    if len(z["h_mapped"]) != len(gp_pairs):
        raise ValueError("h_mapped length mismatch vs GP keys")
    h_mapped = {}
    for gk, hv in zip(gp_pairs, z["h_mapped"]):
        fh = float(hv)
        if not math.isfinite(fh) or fh < 0.0:
            raise ValueError("Invalid/non-finite h_mapped at GP %s: %r" % (gk, hv))
        h_mapped[gk] = fh

    u_mapped = {}
    if "u_mapped" in z.files and "all_nids" in z.files:
        a_nids = [int(x) for x in z["all_nids"]]
        if len(a_nids) != len(set(a_nids)):
            raise ValueError("Duplicate all_nids in transferred state NPZ")
        if len(z["u_mapped"]) != len(a_nids):
            raise ValueError("u_mapped length mismatch vs all_nids")
        for n, uv in zip(a_nids, z["u_mapped"]):
            u1, u2 = float(uv[0]), float(uv[1])
            if not (math.isfinite(u1) and math.isfinite(u2)):
                raise ValueError("Non-finite u_mapped for node %d" % n)
            u_mapped[n] = (u1, u2)
    elif require_incr_u_baselines:
        raise ValueError("Missing mandatory all_nids/u_mapped baseline in transferred state NPZ for INCR_U_MODE")

    if require_incr_u_baselines and all_nids is not None:
        if set(u_mapped.keys()) != set(int(n) for n in all_nids):
            raise ValueError(
                "Incomplete u_mapped baseline coverage for INCR_U_MODE (%d != %d)"
                % (len(u_mapped), len(all_nids))
            )

    d_base = {}
    d_key = "d_base" if "d_base" in z.files else ("d_mapped" if "d_mapped" in z.files else None)
    if d_key is not None:
        d_arr = z[d_key]
        if len(d_arr) != len(p_nids):
            raise ValueError("%s length mismatch vs phase_nids" % d_key)
        for n, dv in zip(p_nids, d_arr):
            fd = float(dv)
            if not math.isfinite(fd) or fd < 0.0 or fd > 1.0:
                raise ValueError("Invalid/non-finite %s for node %d: %r" % (d_key, n, dv))
            d_base[n] = fd
    elif require_incr_u_baselines:
        raise ValueError("Missing mandatory d_base/d_mapped baseline in transferred state NPZ for INCR_U_MODE")

    lam_base = {}
    lam_key = "lam_base" if "lam_base" in z.files else ("lam_init" if "lam_init" in z.files else None)
    if lam_key is not None:
        lam_arr = z[lam_key]
        if len(lam_arr) != len(p_nids):
            raise ValueError("%s length mismatch vs phase_nids" % lam_key)
        for n, lv in zip(p_nids, lam_arr):
            fl = float(lv)
            if not math.isfinite(fl):
                raise ValueError("Non-finite %s for node %d: %r" % (lam_key, n, lv))
            lam_base[n] = fl
    elif require_incr_u_baselines:
        raise ValueError("Missing mandatory lam_base/lam_init baseline in transferred state NPZ for INCR_U_MODE")

    if require_incr_u_baselines:
        if set(d_base.keys()) != set(phase_nids):
            raise ValueError("Incomplete d_base coverage for INCR_U_MODE")
        if set(lam_base.keys()) != set(phase_nids):
            raise ValueError("Incomplete lam_base coverage for INCR_U_MODE")

    return h_mapped, lb_mapped, u_mapped, d_base, lam_base


def _parse_inp_step_schedule(recv_inp_path):
    """Detect and strictly validate ordered *STEP, NAME=... headers (2-step Hold/Advance or R4 4-step)."""
    import re
    step_names = []
    incr_u_mode = False
    try:
        with open(recv_inp_path, "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                s = line.strip()
                su = s.upper()
                if su.startswith("*USER ELEMENT") and ("TYPE=U11" in su or "TYPE=U13" in su) and "PROPERTIES=8" in su:
                    incr_u_mode = True
                elif su.startswith("*STEP"):
                    m = re.search(r"NAME\s*=\s*([^,\s]+)", s, re.I)
                    step_names.append(m.group(1).strip().upper() if m else ("STEP-%d" % (len(step_names) + 1)))
    except OSError:
        return {
            "schedule_valid": False,
            "schedule_error": "Unable to read receiver input deck: %s" % recv_inp_path,
            "step_names": [],
            "expected_step_order": [],
            "allowed_steps": set(),
            "preload_steps": set(),
            "hold_step": 1,
            "adv_step": 2,
            "incr_u_mode": False,
            "schedule_mode": "INVALID_UNREADABLE",
        }

    expected_4 = ["STEP-1-PRELOAD", "STEP-2-HOLD-RIKS", "STEP-3-HOLD-EXACT", "STEP-4-ADVANCE"]
    if step_names == expected_4:
        return {
            "schedule_valid": True,
            "schedule_error": None,
            "step_names": step_names,
            "expected_step_order": [1, 2, 3, 4],
            "allowed_steps": {1, 2, 3, 4},
            "preload_steps": {1, 2},
            "hold_step": 3,
            "adv_step": 4,
            "incr_u_mode": incr_u_mode,
            "schedule_mode": "R4_4STEP_PRELOAD_RIKS_HOLDEXACT_ADVANCE",
        }
    if len(step_names) == 0 or step_names in (
        ["STEP-1-HOLD", "STEP-2-ADVANCE"],
        ["STEP-1-HOLD", "STEP-2-ADVANCE-RIKS"],
    ):
        return {
            "schedule_valid": True,
            "schedule_error": None,
            "step_names": step_names,
            "expected_step_order": [1, 2],
            "allowed_steps": set(),
            "preload_steps": set(),
            "hold_step": 1,
            "adv_step": 2,
            "incr_u_mode": incr_u_mode,
            "schedule_mode": "GENUINE_INCR_U_2STEP_HOLD_ADVANCE" if incr_u_mode else "LEGACY_2STEP_HOLD_ADVANCE",
        }
    return {
        "schedule_valid": False,
        "schedule_error": "Invalid or misordered *STEP schedule: %r" % (step_names,),
        "step_names": step_names,
        "expected_step_order": [],
        "allowed_steps": set(),
        "preload_steps": set(),
        "hold_step": 1,
        "adv_step": 2,
        "incr_u_mode": incr_u_mode,
        "schedule_mode": "INVALID_STEP_SCHEDULE",
    }


def evaluate_hold_and_continuation_results(
    recv_inp_path,
    run_dir,
    job_prefix,
    donor_u2_mm,
    donor_rf2_kN,
    donor_e_elas_kNmm,
    donor_e_frac_kNmm,
    mapped_e_elas_kNmm,
    mapped_e_frac_kNmm,
    target_delta_u2_mm=0.01,
    transferred_state_npz_path=None,
    acc_thresholds=None,
    independent_donor_review_approved=False,
):
    """
    Fail-closed frozen scientific evaluation of combined N2 Step-1-Hold + Step-2-Advance:
      - Requires STA successful completion & exact unique FIL + energy + LOP2_COMMIT records;
      - Runs frozen sl.audit_full_geometry_case3_increment at EVERY accepted increment;
      - Enforces exact nodal (phase_nids) and GP coverage, finite values, duplicate rejection,
        history monotonicity (dH >= -1e-12), chronological + Hold/Advance raw [0,1] bounds,
        and mapped-vs-Hold/Advance irreversibility (<= 1e-7);
      - Enforces notch-connected spatial crack-front propagation at Advance terminal state;
      - Explicitly marks Advance rejected and donor-ineligible whenever Step-1-Hold fails;
      - Computes complete chronological CASE3-ENERGY-01 (OPEN) signed energy decomposition.
    """
    acc = dict(FROZEN_ACC)
    if acc_thresholds:
        acc.update(acc_thresholds)

    mesh = sl.parse_case3_mesh_and_sets_from_inp(recv_inp_path)
    nodes, quads, tris, nsets = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"]
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    phase_set = set(phase_nids)
    expected_gp_keys = set((e, g) for e in quads for g in range(1, 5)) | set((e, 1) for e in tris)
    props_mat = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)

    sta_p = os.path.join(run_dir, job_prefix + ".sta")
    fil_p = os.path.join(run_dir, job_prefix + ".fil")
    eng_p = os.path.join(run_dir, "uel_energy_balance.csv")
    snap_p = os.path.join(run_dir, "uel_rollback_snapshots.csv")

    reasons = []
    sched = _parse_inp_step_schedule(recv_inp_path)
    if not sched.get("schedule_valid"):
        return {
            "passed": False,
            "diagnostic_numerical_passed": False,
            "hold_gate_passed": False,
            "eligible_for_next_donor": False,
            "schedule_mode": sched.get("schedule_mode"),
            "reasons": reasons + [sched.get("schedule_error") or "Invalid *STEP schedule"],
        }
    incr_u_mode = bool(sched.get("incr_u_mode"))
    try:
        h_init, lb_mapped, u_mapped, d_base, lam_base = _load_initial_transferred_state(
            recv_inp_path,
            transferred_state_npz_path,
            phase_nids,
            expected_gp_keys,
            all_nids=list(nodes.keys()),
            require_incr_u_baselines=incr_u_mode,
        )
    except Exception as exc:
        return {
            "passed": False,
            "diagnostic_numerical_passed": False,
            "hold_gate_passed": False,
            "eligible_for_next_donor": False,
            "reasons": [str(exc)],
        }

    sta_info = v3r2.parse_authoritative_sta_rows(sta_p)
    accepted_sta = sta_info["rows"]
    if not sta_info.get("completed_successfully"):
        reasons.append("Analysis .sta missing 'THE ANALYSIS HAS COMPLETED SUCCESSFULLY'")
    if not accepted_sta:
        return {"passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": reasons + ["Empty accepted STA increments"]}

    eng_rows = v3r2.parse_energy_csv_strict(eng_p)
    fil_incs = sl.parse_ascii_fil_nodal_u_rf(fil_p)
    fil_by_key = {}
    for inc in fil_incs:
        if inc.get("step") is None:
            continue
        k = (int(inc["step"]), int(inc["increment"]))
        if k in fil_by_key:
            return {"passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": ["L0-FIL-01 duplicate (step, increment) %s in ASCII .fil" % (k,)]}
        fil_by_key[k] = inc

    snap_commits_by_key = {}
    if not os.path.isfile(snap_p):
        return {"passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": ["Missing uel_rollback_snapshots.csv"]}
    with open(snap_p, "r", encoding="utf-8") as sf:
        for row in csv.DictReader(sf):
            if row["Event"].strip() != "LOP2_COMMIT":
                continue
            key = (int(row["Step"]), int(row["Increment"]))
            blk = snap_commits_by_key.setdefault(key, {"d_comm": {}, "lb_comm": {}, "lam_comm": {}, "h_comm": {}})
            kind = row["Kind"].strip()
            if kind == "NODE":
                nid = int(row["Idx2"])
                if nid in blk["d_comm"]:
                    return {"passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": ["Duplicate LOP2_COMMIT NODE record (%s, nid=%d)" % (key, nid)]}
                d_v, lb_v, lam_v = float(row["Val2"]), float(row["Val3"]), float(row["Val6"])
                if not (math.isfinite(d_v) and math.isfinite(lb_v) and math.isfinite(lam_v)):
                    return {"passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": ["Non-finite LOP2_COMMIT NODE value (%s, nid=%d)" % (key, nid)]}
                blk["d_comm"][nid] = d_v
                blk["lb_comm"][nid] = lb_v
                blk["lam_comm"][nid] = lam_v
            elif kind == "GP":
                gk = (int(row["Idx1"]), int(row["Idx2"]))
                if gk in blk["h_comm"]:
                    return {"passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": ["Duplicate LOP2_COMMIT GP record (%s, gp=%s)" % (key, gk)]}
                h_v = float(row["Val2"])
                if not math.isfinite(h_v):
                    return {"passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": ["Non-finite LOP2_COMMIT GP value (%s, gp=%s)" % (key, gk)]}
                blk["h_comm"][gk] = h_v

    rp_nid = int(nsets["N_RP"][0])
    lower_set = set(int(x) for x in nsets["N_LOWER_HOLE"])
    upper_set = set(int(x) for x in nsets["N_UPPER_HOLE"])
    ub1 = {n: 1.0 for n in phase_nids}

    h_prev = dict(h_init)
    lb_cur = dict(lb_mapped)
    d_prev = dict(d_base) if incr_u_mode else dict(lb_mapped)

    allowed_steps = sched["allowed_steps"] or set(sched["expected_step_order"])
    expected_step_order = sched["expected_step_order"]
    preload_steps = sched["preload_steps"]
    hold_step = sched["hold_step"]
    adv_step = sched["adv_step"]

    preload_rows = []
    rows_by_step = {s: [] for s in expected_step_order}
    hold_rows = []
    adv_rows = []
    all_rows = []
    preload_residuals_ok = True
    preload_coverage_ok = True
    preload_bounds_ok = True
    preload_irrev_ok = True
    preload_u2_ok = True
    hold_residuals_ok = True
    adv_residuals_ok = True
    hold_coverage_ok = True
    adv_coverage_ok = True
    hold_bounds_ok = True
    adv_bounds_ok = True
    hold_irrev_ok = True
    adv_irrev_ok = True
    hist_monotonic_ok = True

    hold_u2_constant_ok = True
    adv_u2_chronology_ok = True
    step_order_ok = True
    preload_inc_energy_gaps = []
    hold_inc_energy_gaps = []
    adv_inc_energy_gaps = []
    preload_cum_gap = 0.0
    hold_cum_gap = 0.0
    adv_cum_gap = 0.0
    prev_key = None
    prev_step = None
    if preload_steps:
        prev_e_elas_for_step = 0.0
        prev_e_frac_for_step = float(mapped_e_frac_kNmm)
        prev_u2_for_step = 0.0
        prev_rf2_for_step = 0.0
    else:
        prev_e_elas_for_step = float(mapped_e_elas_kNmm)
        prev_e_frac_for_step = float(mapped_e_frac_kNmm)
        prev_u2_for_step = float(donor_u2_mm)
        prev_rf2_for_step = float(donor_rf2_kN)

    for sta_r in accepted_sta:
        key = (int(sta_r["step"]), int(sta_r["increment"]))
        if key[0] not in allowed_steps:
            return {"passed": False, "diagnostic_numerical_passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": reasons + ["Unexpected analysis step %d at %s" % (key[0], key)]}
        if prev_key is not None and key <= prev_key:
            return {"passed": False, "diagnostic_numerical_passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": reasons + ["Out-of-order or duplicate STA increment %s after %s" % (key, prev_key)]}
        if prev_step is not None and key[0] < prev_step:
            return {"passed": False, "diagnostic_numerical_passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": reasons + ["Chronological step regression %d after %d" % (key[0], prev_step)]}
        prev_key = key
        fil_r = fil_by_key.get(key)
        eng_r = eng_rows.get(key)
        snap_r = snap_commits_by_key.get(key)
        if not (fil_r and eng_r and snap_r):
            reasons.append("Missing FIL/energy/LOP2_COMMIT record for accepted increment %s" % (key,))
            if key[0] in preload_steps:
                preload_coverage_ok = False
            elif key[0] == hold_step:
                hold_coverage_ok = False
            else:
                adv_coverage_ok = False
            continue

        # Build complete U/RF/d/lam dicts from .fil with non-finite guards
        u_by_nid, rf_by_nid, d_by_nid, lam_by_nid = {}, {}, {}, {}
        for nid in nodes:
            if nid not in fil_r["U"] or len(fil_r["U"][nid]) < 2:
                reasons.append("Missing FIL U record for node %d at %s" % (nid, key))
                return {"passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": reasons}
            uv = fil_r["U"][nid]
            u1, u2 = float(uv[0]), float(uv[1])
            if not (math.isfinite(u1) and math.isfinite(u2)):
                reasons.append("Non-finite U at node %d (%s)" % (nid, key))
                return {"passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": reasons}
            if incr_u_mode:
                if nid not in u_mapped:
                    reasons.append("Missing immutable u_mapped baseline for node %d in INCR_U_MODE" % nid)
                    return {"passed": False, "diagnostic_numerical_passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": reasons}
                u1 += u_mapped[nid][0]
                u2 += u_mapped[nid][1]
            u_by_nid[nid] = [u1, u2]
            if nid in phase_set:
                if len(uv) < 4:
                    reasons.append("Missing d/lam in FIL U record for phase node %d at %s" % (nid, key))
                    return {"passed": False, "diagnostic_numerical_passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": reasons}
                dv, lv = float(uv[2]), float(uv[3])
                if not (math.isfinite(dv) and math.isfinite(lv)):
                    reasons.append("Non-finite d/lam at phase node %d (%s)" % (nid, key))
                    return {"passed": False, "diagnostic_numerical_passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": reasons}
                if incr_u_mode:
                    if nid not in d_base or nid not in lam_base:
                        reasons.append("Missing immutable d_base/lam_base for phase node %d in INCR_U_MODE" % nid)
                        return {"passed": False, "diagnostic_numerical_passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": reasons}
                    dv = d_base[nid] + dv
                    lv = lam_base[nid] + lv
                d_by_nid[nid] = dv
                lam_by_nid[nid] = lv
            if nid in fil_r["RF"]:
                rf1, rf2 = float(fil_r["RF"][nid][0]), float(fil_r["RF"][nid][1])
                if not (math.isfinite(rf1) and math.isfinite(rf2)):
                    reasons.append("Non-finite RF at node %d (%s)" % (nid, key))
                    return {"passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": reasons}
                rf_by_nid[nid] = (rf1, rf2)
            else:
                if nid == rp_nid or nid in lower_set or nid in upper_set:
                    reasons.append("Missing constrained RF at node %d (%s)" % (nid, key))
                    return {"passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": reasons}
                rf_by_nid[nid] = (0.0, 0.0)

        # Coverage + commit parity check
        cov_ok = (
            set(snap_r["d_comm"].keys()) == phase_set
            and set(snap_r["lb_comm"].keys()) == phase_set
            and set(snap_r["lam_comm"].keys()) == phase_set
            and set(snap_r["h_comm"].keys()) == expected_gp_keys
        )
        if not cov_ok:
            reasons.append("Incomplete LOP2_COMMIT coverage at %s (nodes=%d/%d, gp=%d/%d)" % (
                key, len(snap_r["d_comm"]), len(phase_set), len(snap_r["h_comm"]), len(expected_gp_keys)
            ))
            if key[0] in preload_steps:
                preload_coverage_ok = False
            elif key[0] == hold_step:
                hold_coverage_ok = False
            else:
                adv_coverage_ok = False
            continue

        # Run frozen full-geometry mechanical & phase residual audit
        aud = sl.audit_full_geometry_case3_increment(
            nodes, quads, tris, nsets, props_mat, u_by_nid, rf_by_nid, d_by_nid, lam_by_nid,
            h_prev, lb_cur, ub1, d_prev_by_nid=d_prev, pen_c=1.0,
            stat_tol=acc["phase_stationarity_inf_max_kNmm"],
            phi_tol=acc["projection_residual_inf_max_kNmm"],
            feas_tol=acc["damage_feasibility_tolerance"],
            mech_tol=acc["mechanical_free_dof_inf_max_kN"],
        )

        inc_res_ok = (
            float(aud["max_free_mech_residual_kN"]) <= acc["mechanical_free_dof_inf_max_kN"]
            and float(aud["max_dirichlet_rf_residual_kN"]) <= acc["mechanical_dirichlet_rf_inf_max_kN"]
            and float(aud["rp_coupling_residual_kN"]) <= acc["mechanical_rp_coupling_abs_max_kN"]
            and float(aud["mpc_kinematic_err_mm"]) <= acc["mpc_kinematic_error_max_mm"]
            and float(aud["stationarity_inf_kNmm"]) <= acc["phase_stationarity_inf_max_kNmm"]
            and float(aud["phi_inf_kNmm"]) <= acc["projection_residual_inf_max_kNmm"]
            and float(aud["feasibility_violation"]) <= acc["damage_feasibility_tolerance"]
        )
        max_fil_snap_d = max(abs(d_by_nid[n] - snap_r["d_comm"][n]) for n in phase_nids)
        max_fil_snap_lam = max(abs(lam_by_nid[n] - snap_r["lam_comm"][n]) for n in phase_nids)
        if max(max_fil_snap_d, max_fil_snap_lam) > 1.0e-6:
            reasons.append("FIL vs LOP2_COMMIT parity > 1e-6 at %s (d=%.3e, lam=%.3e)" % (key, max_fil_snap_d, max_fil_snap_lam))
            inc_res_ok = False
        if not inc_res_ok:
            reasons.append("Residual threshold exceeded at %s (mech=%.3e, dir=%.3e, rp=%.3e, mpc=%.3e, rd=%.3e, phi=%.3e, feas=%.3e)" % (
                key, aud["max_free_mech_residual_kN"], aud["max_dirichlet_rf_residual_kN"],
                aud["rp_coupling_residual_kN"], aud["mpc_kinematic_err_mm"],
                aud["stationarity_inf_kNmm"], aud["phi_inf_kNmm"], aud["feasibility_violation"],
            ))
            if key[0] in preload_steps:
                preload_residuals_ok = False
            elif key[0] == hold_step:
                hold_residuals_ok = False
            else:
                adv_residuals_ok = False

        # Chronological H monotonicity & mapped irreversibility
        min_dh = min(snap_r["h_comm"][gk] - h_prev[gk] for gk in expected_gp_keys)
        if min_dh < -1.0e-12:
            reasons.append("Negative committed GP history increment at %s (min_dh=%.3e)" % (key, min_dh))
            hist_monotonic_ok = False

        min_d_vs_mapped = min(d_by_nid[n] - lb_mapped[n] for n in phase_nids)
        min_dd_prev = min(d_by_nid[n] - d_prev[n] for n in phase_nids)
        if min_d_vs_mapped < -acc["common_point_healing_max"] or min_dd_prev < -acc["common_point_healing_max"]:
            reasons.append("Damage healing violation at %s (vs_mapped=%.3e, vs_prev=%.3e)" % (key, min_d_vs_mapped, min_dd_prev))
            if key[0] in preload_steps:
                preload_irrev_ok = False
            elif key[0] == hold_step:
                hold_irrev_ok = False
            else:
                adv_irrev_ok = False

        raw_min_d = float(min(d_by_nid.values()))
        raw_max_d = float(max(d_by_nid.values()))
        bounds_ok = (raw_min_d >= 0.0) and (raw_max_d <= 1.0)
        if not bounds_ok:
            reasons.append("Exact raw [0,1] violation at %s (min=%.3e, max=%.12f)" % (key, raw_min_d, raw_max_d))
            if key[0] in preload_steps:
                preload_bounds_ok = False
            elif key[0] == hold_step:
                hold_bounds_ok = False
            else:
                adv_bounds_ok = False

        u2_rp = float(u_by_nid[rp_nid][1])
        rf2_rp = float(rf_by_nid[rp_nid][1])
        ee_cur = float(eng_r["e_elastic_kNmm"])
        ef_cur = float(eng_r["e_fracture_kNmm"])
        et_cur = float(eng_r["e_total_kNmm"])
        if not (math.isfinite(ee_cur) and math.isfinite(ef_cur) and math.isfinite(et_cur)):
            return {"passed": False, "diagnostic_numerical_passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": reasons + ["Non-finite energy CSV value at %s" % (key,)]}
        if key[0] in preload_steps and not (-1.0e-6 <= u2_rp <= float(donor_u2_mm) + 0.015):
            reasons.append("Preload/Hold-RIKS u2 out of bounded range at %s (u2=%.9f)" % (key, u2_rp))
            preload_u2_ok = False
        if key[0] == hold_step and abs(u2_rp - float(donor_u2_mm)) > acc["hold_u2_err_max_mm"]:
            reasons.append("Hold prescribed u2 excursion at %s (u2=%.9f != %.9f)" % (key, u2_rp, float(donor_u2_mm)))
            hold_u2_constant_ok = False
        if key[0] == adv_step and u2_rp < float(donor_u2_mm) - 1.0e-6:
            reasons.append("Advance displacement below Hold baseline at %s (u2=%.9f < %.9f)" % (key, u2_rp, float(donor_u2_mm)))
            adv_u2_chronology_ok = False
        if prev_step is not None and prev_step != key[0]:
            if key[0] == hold_step and preload_rows:
                prev_u2_for_step = preload_rows[-1]["u2_rp_mm"]
                prev_rf2_for_step = preload_rows[-1]["rf2_rp_kN"]
                prev_e_elas_for_step = preload_rows[-1]["e_elas_kNmm"]
                prev_e_frac_for_step = preload_rows[-1]["e_frac_kNmm"]
            elif key[0] == adv_step and hold_rows:
                prev_u2_for_step = hold_rows[-1]["u2_rp_mm"]
                prev_rf2_for_step = hold_rows[-1]["rf2_rp_kN"]
                prev_e_elas_for_step = hold_rows[-1]["e_elas_kNmm"]
                prev_e_frac_for_step = hold_rows[-1]["e_frac_kNmm"]

        de_elas_i = ee_cur - prev_e_elas_for_step
        de_frac_i = ef_cur - prev_e_frac_for_step
        dw_i = 0.5 * (prev_rf2_for_step + rf2_rp) * (u2_rp - prev_u2_for_step)
        de_tot_i = de_elas_i + de_frac_i
        gap_i = dw_i - de_tot_i
        if key[0] in preload_steps:
            preload_cum_gap += gap_i
            cum_g = preload_cum_gap
        elif key[0] == hold_step:
            hold_cum_gap += gap_i
            cum_g = hold_cum_gap
        else:
            adv_cum_gap += gap_i
            cum_g = adv_cum_gap
        inc_eng_rec = {
            "step": key[0],
            "increment": key[1],
            "u2_rp_mm": float(u2_rp),
            "rf2_rp_kN": float(rf2_rp),
            "dw_ext_signed_kNmm": float(dw_i),
            "dw_ext_abs_kNmm": float(abs(dw_i)),
            "de_elas_kNmm": float(de_elas_i),
            "de_frac_kNmm": float(de_frac_i),
            "de_total_kNmm": float(de_tot_i),
            "signed_gap_kNmm": float(gap_i),
            "abs_gap_kNmm": float(abs(gap_i)),
            "cum_signed_gap_kNmm": float(cum_g),
        }
        if key[0] in preload_steps:
            preload_inc_energy_gaps.append(inc_eng_rec)
        elif key[0] == hold_step:
            hold_inc_energy_gaps.append(inc_eng_rec)
        else:
            adv_inc_energy_gaps.append(inc_eng_rec)

        prev_step = key[0]
        prev_u2_for_step, prev_rf2_for_step = u2_rp, rf2_rp
        prev_e_elas_for_step, prev_e_frac_for_step = ee_cur, ef_cur

        rec = {
            "step": key[0],
            "increment": key[1],
            "u2_rp_mm": u2_rp,
            "rf2_rp_kN": rf2_rp,
            "e_elas_kNmm": ee_cur,
            "e_frac_kNmm": ef_cur,
            "raw_min_d": raw_min_d,
            "raw_max_d": raw_max_d,
            "max_free_mech_residual_kN": float(aud["max_free_mech_residual_kN"]),
            "max_dirichlet_rf_residual_kN": float(aud["max_dirichlet_rf_residual_kN"]),
            "rp_coupling_residual_kN": float(aud["rp_coupling_residual_kN"]),
            "mpc_kinematic_err_mm": float(aud["mpc_kinematic_err_mm"]),
            "stationarity_inf_kNmm": float(aud["stationarity_inf_kNmm"]),
            "phi_inf_kNmm": float(aud["phi_inf_kNmm"]),
            "feasibility_violation": float(aud["feasibility_violation"]),
            "d_by_nid": d_by_nid,
        }
        all_rows.append(rec)
        if key[0] in rows_by_step:
            rows_by_step[key[0]].append(rec)
        if key[0] in preload_steps:
            preload_rows.append(rec)
        elif key[0] == hold_step:
            hold_rows.append(rec)
        elif key[0] == adv_step:
            adv_rows.append(rec)

        # Advance state from committed solver state
        h_prev = dict(snap_r["h_comm"])
        lb_cur = dict(aud["next_lb_by_nid"])
        d_prev = d_by_nid

    missing_steps = [s for s in expected_step_order if not rows_by_step.get(s)]
    if missing_steps:
        return {"passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": reasons + ["Missing accepted increments for declared step(s): %s" % missing_steps]}
    if not hold_rows:
        return {"passed": False, "hold_gate_passed": False, "eligible_for_next_donor": False, "reasons": reasons + ["Missing Hold step (%d) accepted increments" % hold_step]}

    step1_end_ok = True
    step2_end_ok = True
    if preload_steps:
        s1_end = rows_by_step[1][-1]
        s2_end = rows_by_step[2][-1]
        if not (-1.0e-6 <= s1_end["u2_rp_mm"] <= float(donor_u2_mm) + 1.0e-4):
            reasons.append("Step-1 preload terminal u2=%.8f outside [0, %.8f] mm" % (s1_end["u2_rp_mm"], float(donor_u2_mm)))
            step1_end_ok = False
        if abs(s2_end["u2_rp_mm"] - float(donor_u2_mm)) > 5.0e-3:
            reasons.append("Step-2 Hold-RIKS terminal u2=%.8f failed to approach donor_u2=%.8f mm" % (s2_end["u2_rp_mm"], float(donor_u2_mm)))
            step2_end_ok = False

    hold_end = hold_rows[-1]
    hold_force_diff_kN = hold_end["rf2_rp_kN"] - float(donor_rf2_kN)
    hold_force_diff_pct = (hold_force_diff_kN / float(donor_rf2_kN)) * 100.0 if donor_rf2_kN != 0 else 0.0
    hold_u2_err_mm = abs(hold_end["u2_rp_mm"] - float(donor_u2_mm))
    preload_gate_ok = (
        True if not preload_steps
        else (preload_residuals_ok and preload_coverage_ok and preload_bounds_ok and preload_irrev_ok and preload_u2_ok and step1_end_ok and step2_end_ok)
    )
    hold_gate_pass = (
        abs(hold_force_diff_pct) <= acc["hold_force_rel_pct_max"]
        and hold_u2_err_mm <= acc["hold_u2_err_max_mm"]
        and hold_u2_constant_ok
        and preload_gate_ok
        and hold_residuals_ok
        and hold_coverage_ok
        and hold_bounds_ok
        and hold_irrev_ok
        and hist_monotonic_ok
    )

    if not adv_rows:
        reasons.append("Missing Advance step (%d) accepted increments" % adv_step)

    term = adv_rows[-1] if adv_rows else all_rows[-1]
    terminal_is_step2_final = bool(adv_rows) and (all_rows[-1] is adv_rows[-1]) and (all_rows[-1]["step"] == adv_step)
    max_u2_adv = max(r["u2_rp_mm"] for r in adv_rows) if adv_rows else term["u2_rp_mm"]
    target_u2 = float(donor_u2_mm) + float(target_delta_u2_mm)
    adv_terminal_u2_ok = (
        bool(adv_rows)
        and terminal_is_step2_final
        and adv_u2_chronology_ok
        and bool(sta_info.get("completed_successfully"))
        and (abs(term["u2_rp_mm"] - target_u2) <= 1.0e-4)
    )
    if adv_rows and not (abs(term["u2_rp_mm"] - target_u2) <= 1.0e-4):
        reasons.append("Advance terminal u2=%.8f outside symmetric [%.8f +/- 1e-4] mm" % (term["u2_rp_mm"], target_u2))

    hold_front = _connected_damage_front(nodes, quads, tris, hold_end["d_by_nid"], thresh=0.5)
    term_front = _connected_damage_front(nodes, quads, tris, term["d_by_nid"], thresh=0.5)
    new_conn_elems = sorted(set(term_front["connected_elements"]) - set(hold_front["connected_elements"]))
    delta_tip_x = (
        (term_front["connected_tip_x_mm"] - hold_front["connected_tip_x_mm"])
        if (term_front["connected_tip_x_mm"] is not None and hold_front["connected_tip_x_mm"] is not None)
        else 0.0
    )
    delta_rad = term_front["connected_max_radial_mm"] - hold_front["connected_max_radial_mm"]
    spatial_growth_ok = (len(new_conn_elems) > 0) and ((delta_tip_x > 1.0e-4) or (delta_rad > 1.0e-3))
    if not spatial_growth_ok:
        reasons.append("No connected spatial crack-front propagation beyond Hold state (new_elems=%d, dtip_x=%.4e mm, drad=%.4e mm)" % (len(new_conn_elems), delta_tip_x, delta_rad))

    if not hold_gate_pass:
        reasons.append("Step-1-Hold failed; combined solve is diagnostic only and Step-2-Advance is rejected/ineligible as next donor")

    adv_gate_pass = (
        hold_gate_pass
        and adv_terminal_u2_ok
        and spatial_growth_ok
        and adv_residuals_ok
        and adv_coverage_ok
        and adv_bounds_ok
        and adv_irrev_ok
        and hist_monotonic_ok
        and bool(sta_info.get("completed_successfully"))
    )

    adv_w_ext_signed = sum(x["dw_ext_signed_kNmm"] for x in adv_inc_energy_gaps)
    adv_w_ext_abs = sum(x["dw_ext_abs_kNmm"] for x in adv_inc_energy_gaps)
    adv_sum_abs_gaps = sum(x["abs_gap_kNmm"] for x in adv_inc_energy_gaps)
    adv_max_abs_gap = max((x["abs_gap_kNmm"] for x in adv_inc_energy_gaps), default=0.0)
    adv_de_elas = term["e_elas_kNmm"] - hold_end["e_elas_kNmm"]
    adv_de_frac = term["e_frac_kNmm"] - hold_end["e_frac_kNmm"]
    adv_signed_gap = adv_w_ext_signed - (adv_de_elas + adv_de_frac)

    preload_w_ext_signed = sum(x["dw_ext_signed_kNmm"] for x in preload_inc_energy_gaps)
    preload_w_ext_abs = sum(x["dw_ext_abs_kNmm"] for x in preload_inc_energy_gaps)
    preload_sum_abs_gaps = sum(x["abs_gap_kNmm"] for x in preload_inc_energy_gaps)
    preload_max_abs_gap = max((x["abs_gap_kNmm"] for x in preload_inc_energy_gaps), default=0.0)
    hold_ref_elas = preload_rows[-1]["e_elas_kNmm"] if preload_rows else float(mapped_e_elas_kNmm)
    hold_ref_frac = preload_rows[-1]["e_frac_kNmm"] if preload_rows else float(mapped_e_frac_kNmm)

    hold_w_ext_signed = sum(x["dw_ext_signed_kNmm"] for x in hold_inc_energy_gaps)
    hold_w_ext_abs = sum(x["dw_ext_abs_kNmm"] for x in hold_inc_energy_gaps)
    hold_de_elas = hold_end["e_elas_kNmm"] - hold_ref_elas
    hold_de_frac = hold_end["e_frac_kNmm"] - hold_ref_frac
    hold_signed_gap = hold_w_ext_signed - (hold_de_elas + hold_de_frac)
    preload_s1_incs = [x for x in preload_inc_energy_gaps if x["step"] == 1]
    preload_s2_incs = [x for x in preload_inc_energy_gaps if x["step"] == 2]
    s1_w = sum(x["dw_ext_signed_kNmm"] for x in preload_s1_incs)
    s2_w = sum(x["dw_ext_signed_kNmm"] for x in preload_s2_incs)
    s1_ee_end = rows_by_step[1][-1]["e_elas_kNmm"] if rows_by_step.get(1) else 0.0
    s1_ef_end = rows_by_step[1][-1]["e_frac_kNmm"] if rows_by_step.get(1) else float(mapped_e_frac_kNmm)
    s2_ee_end = rows_by_step[2][-1]["e_elas_kNmm"] if rows_by_step.get(2) else s1_ee_end
    s2_ef_end = rows_by_step[2][-1]["e_frac_kNmm"] if rows_by_step.get(2) else s1_ef_end
    mech_reinit_de_elas = (-float(mapped_e_elas_kNmm)) if preload_steps else 0.0
    map_de_total = (float(mapped_e_elas_kNmm) + float(mapped_e_frac_kNmm)) - (float(donor_e_elas_kNmm) + float(donor_e_frac_kNmm))
    chain_reconstructed_term = (
        float(donor_e_elas_kNmm) + float(donor_e_frac_kNmm)
        + map_de_total
        + mech_reinit_de_elas
        + (preload_w_ext_signed - sum(x["signed_gap_kNmm"] for x in preload_inc_energy_gaps))
        + (hold_w_ext_signed - hold_signed_gap)
        + (adv_w_ext_signed - adv_signed_gap)
    )
    chain_closure_err = chain_reconstructed_term - (term["e_elas_kNmm"] + term["e_frac_kNmm"])

    def _strip_d(r):
        return {k: v for k, v in r.items() if k != "d_by_nid"}

    donor_authorized = bool(adv_gate_pass and independent_donor_review_approved)

    return {
        "schedule_mode": sched["schedule_mode"],
        "execution_boundary_classification": "BOUNDED_DIAGNOSTIC_COMBINED_SOLVE_WITH_RETROSPECTIVE_SCIENTIFIC_GATE",
        "passed": bool(adv_gate_pass),
        "diagnostic_numerical_passed": bool(adv_gate_pass),
        "eligible_for_next_donor": donor_authorized,
        "donor_authorization_status": "AUTHORIZED" if donor_authorized else "PENDING_INDEPENDENT_REVIEW_OF_N2_AND_ENERGY",
        "advance_rejected_by_hold_gate": bool(not hold_gate_pass),
        "sta_completed_successfully": bool(sta_info.get("completed_successfully")),
        "terminal_is_step2_final": bool(terminal_is_step2_final),
        "hold_gate_passed": bool(hold_gate_pass),
        "hold_u2_constant_ok": bool(hold_u2_constant_ok),
        "hold_residuals_ok": bool(hold_residuals_ok),
        "hold_coverage_ok": bool(hold_coverage_ok),
        "hold_bounds_ok": bool(hold_bounds_ok),
        "hold_irrev_ok": bool(hold_irrev_ok),
        "adv_endpoint_passed": bool(adv_terminal_u2_ok),
        "adv_u2_chronology_ok": bool(adv_u2_chronology_ok),
        "spatial_growth_passed": bool(spatial_growth_ok),
        "adv_residuals_ok": bool(adv_residuals_ok),
        "adv_coverage_ok": bool(adv_coverage_ok),
        "adv_bounds_ok": bool(adv_bounds_ok),
        "adv_irrev_ok": bool(adv_irrev_ok),
        "hist_monotonic_ok": bool(hist_monotonic_ok),
        "hold_terminal": _strip_d(hold_end),
        "hold_force_diff_kN": float(hold_force_diff_kN),
        "hold_force_diff_pct": float(hold_force_diff_pct),
        "hold_u2_err_mm": float(hold_u2_err_mm),
        "continuation_terminal": _strip_d(term),
        "max_u2_reached_mm": float(max_u2_adv),
        "terminal_u2_rp_mm": float(term["u2_rp_mm"]),
        "spatial_crack_front": {
            "hold_connected_tip_x_mm": hold_front["connected_tip_x_mm"],
            "terminal_connected_tip_x_mm": term_front["connected_tip_x_mm"],
            "delta_connected_tip_x_mm": float(delta_tip_x),
            "delta_connected_radial_mm": float(delta_rad),
            "hold_connected_elem_count": hold_front["connected_elem_count"],
            "terminal_connected_elem_count": term_front["connected_elem_count"],
            "new_connected_d_ge_05_elems_count": len(new_conn_elems),
        },
        "energy_assessment": {
            "CASE3_ENERGY_01": "OPEN",
            "requires_independent_review": True,
        },
        "energy_audit_CASE3_ENERGY_01": {
            "status": "OPEN",
            "mechanical_reinitialization_mode": (
                "AUTHENTIC_U_MAPPED_PLUS_DELTA_U" if incr_u_mode
                else ("ZERO_DISPLACEMENT_RELOAD_FROM_U0" if preload_steps else "DIRECT_FIXED_DISPLACEMENT")
            ),
            "mapping_phase": {
                "donor_e_elas_kNmm": float(donor_e_elas_kNmm),
                "donor_e_frac_kNmm": float(donor_e_frac_kNmm),
                "mapped_e_elas_kNmm": float(mapped_e_elas_kNmm),
                "mapped_e_frac_kNmm": float(mapped_e_frac_kNmm),
                "delta_e_elas_kNmm": float(mapped_e_elas_kNmm) - float(donor_e_elas_kNmm),
                "delta_e_frac_kNmm": float(mapped_e_frac_kNmm) - float(donor_e_frac_kNmm),
                "delta_e_total_kNmm": float(map_de_total),
            },
            "mechanical_reinitialization_phase": {
                "classification": "ZERO_RESET_OF_MAPPED_ELASTIC_ENERGY" if preload_steps else "PRESERVED_MAPPED_ELASTIC_STATE",
                "delta_e_elas_kNmm": float(mech_reinit_de_elas),
                "delta_e_frac_kNmm": 0.0,
                "delta_e_total_kNmm": float(mech_reinit_de_elas),
            },
            "preload_step1_phase": {
                "signed_w_ext_kNmm": float(s1_w),
                "delta_e_elas_kNmm": float(s1_ee_end - 0.0) if preload_steps else 0.0,
                "delta_e_frac_kNmm": float(s1_ef_end - float(mapped_e_frac_kNmm)) if preload_steps else 0.0,
                "sum_abs_inc_gaps_kNmm": float(sum(x["abs_gap_kNmm"] for x in preload_s1_incs)),
            },
            "preload_step2_riks_phase": {
                "signed_w_ext_kNmm": float(s2_w) if preload_steps else 0.0,
                "delta_e_elas_kNmm": float(s2_ee_end - s1_ee_end) if preload_steps else 0.0,
                "delta_e_frac_kNmm": float(s2_ef_end - s1_ef_end) if preload_steps else 0.0,
                "sum_abs_inc_gaps_kNmm": float(sum(x["abs_gap_kNmm"] for x in preload_s2_incs)) if preload_steps else 0.0,
            },
            "hold_phase": {
                "hold_signed_w_ext_kNmm": float(hold_w_ext_signed),
                "hold_abs_w_ext_kNmm": float(hold_w_ext_abs),
                "hold_delta_e_elas_kNmm": float(hold_de_elas),
                "hold_delta_e_frac_kNmm": float(hold_de_frac),
                "hold_delta_e_total_kNmm": float(hold_de_elas + hold_de_frac),
                "hold_signed_gap_kNmm": float(hold_signed_gap),
                "hold_sum_abs_inc_gaps_kNmm": float(sum(x["abs_gap_kNmm"] for x in hold_inc_energy_gaps)),
                "hold_max_abs_inc_gap_kNmm": max((x["abs_gap_kNmm"] for x in hold_inc_energy_gaps), default=0.0),
                "increments": hold_inc_energy_gaps,
            },
            "advance_phase": {
                "advance_signed_w_ext_kNmm": float(adv_w_ext_signed),
                "advance_abs_w_ext_kNmm": float(adv_w_ext_abs),
                "advance_delta_e_elas_kNmm": float(adv_de_elas),
                "advance_delta_e_frac_kNmm": float(adv_de_frac),
                "advance_delta_e_total_kNmm": float(adv_de_elas + adv_de_frac),
                "advance_signed_gap_kNmm": float(adv_signed_gap),
                "advance_sum_abs_inc_gaps_kNmm": float(adv_sum_abs_gaps),
                "advance_max_abs_inc_gap_kNmm": float(adv_max_abs_gap),
                "advance_abs_gap_over_abs_work_pct": float((adv_sum_abs_gaps / adv_w_ext_abs) * 100.0) if adv_w_ext_abs > 0 else 0.0,
                "increments": adv_inc_energy_gaps,
            },
            "continuous_chain_ledger": {
                "donor_total_energy_kNmm": float(donor_e_elas_kNmm) + float(donor_e_frac_kNmm),
                "terminal_total_energy_kNmm": float(term["e_elas_kNmm"] + term["e_frac_kNmm"]),
                "reconstructed_terminal_total_energy_kNmm": float(chain_reconstructed_term),
                "chain_closure_error_kNmm": float(chain_closure_err),
            },
            "schedule_mode": sched["schedule_mode"],
            "step_names": sched["step_names"],
            "hold_increments": hold_inc_energy_gaps,
            "preload_increments": preload_inc_energy_gaps,
            "advance_increments": adv_inc_energy_gaps,
        },
        "reasons": reasons,
    }


def write_n2_hpc_bundle(
    n2_pkg_dir,
    remote_run_dir=REMOTE_RUN_DIR_DEFAULT,
    dc_job_id="M1_MC_C3_STAGE_N2_DC",
    solve_job_id="M1_MC_C3_STAGE_N2_SOLVE",
    inp_name="PK_C3_STAGE_N2_C1_CONSTR.inp",
    uel_src_path=None,
    adapter="mode1-case3-methodc-v1",
    hypothesis=None,
    dc_job_stem=None,
    solve_job_stem=None,
    manifest_filename="M1_MC_C3_STAGE_N2_AUTHORIZATION.json",
    historical_cumulative_pbs_submissions=116,
    solve_walltime_hours=8,
    acceptance_text=None,
    dc_purpose=None,
    solve_purpose=None,
):
    """
    Generate Compute Cluster 2019 PBS scripts with n2_execution_guard.py watchdog &
    authenticated datacheck binding, plus manifest configured for exclusive routing
    through scripts/hpc/Invoke-Mode1Execution.ps1. (0 PBS submissions executed.)
    """
    os.makedirs(n2_pkg_dir, exist_ok=True)
    uel_src = uel_src_path or os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "304_method_c_case3_uel_v3_r2", "f42_mixed_uel_v3_r2.for")
    uel_name = os.path.basename(uel_src)
    uel_dst = os.path.join(n2_pkg_dir, uel_name)
    if os.path.abspath(uel_src) != os.path.abspath(uel_dst):
        shutil.copy2(uel_src, uel_dst)

    notif_src = os.path.join(REPO_ROOT, "scripts", "hpc", "notifications", "job_notifications.sh")
    notif_dst = os.path.join(n2_pkg_dir, "job_notifications.sh")
    shutil.copy2(notif_src, notif_dst)

    guard_src = os.path.join(SRC_DIR, "n2_execution_guard.py")
    guard_dst = os.path.join(n2_pkg_dir, "n2_execution_guard.py")
    shutil.copy2(guard_src, guard_dst)

    inp_path = os.path.join(n2_pkg_dir, inp_name)
    if not os.path.isfile(inp_path):
        raise FileNotFoundError("Missing N2 receiver deck %s; run build_receiver_cycle_package first" % inp_path)
    inp_sha = compute_sha256(inp_path)
    uel_sha = compute_sha256(uel_dst)

    pbs_dc_name = "submit_%s.pbs" % dc_job_id
    pbs_solve_name = "submit_%s.pbs" % solve_job_id
    dc_job_stem = dc_job_stem or "PK_C3_STAGE_N2_C1_CONSTR_DC"
    solve_job_stem = solve_job_stem or "PK_C3_STAGE_N2_C1_CONSTR"

    dc_script = """#!/bin/bash
#PBS -N {dc_job_id}
#PBS -l select=1:ncpus=1:mem=16gb
#PBS -l walltime=01:00:00
#PBS -q entry_imfdfkmq
#PBS -j oe
#PBS -r n
#PBS -o {remote_run_dir}/pbs_{dc_job_id}.log
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de

set -euo pipefail
RUN_DIR="{remote_run_dir}"
mkdir -p "${{RUN_DIR}}/attempts"
cd "${{RUN_DIR}}"
if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi

export JOB_NAME="{dc_job_id}"
export NOTIFICATION_CONFIG="${{NOTIFICATION_CONFIG:-${{HOME}}/.config/adaptive-remeshing/notifications.env}}"
source "${{RUN_DIR}}/job_notifications.sh"
notification_load_config
notification_install_terminal_trap
notify_start

if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
module load python/gcc/11.4.0/3.11.7
command -v ifort

ATTEMPT_ID="n2_dc_${{PBS_JOBID:-manual}}"
RES_ID="$(python3 -c 'import json; d=json.load(open("M1_MC_C3_DC_BINDING.json")); v=d.get("reservation_id","").strip(); assert v, "Empty DC reservation_id"; print(v)')"
if [[ -z "${{RES_ID}}" ]]; then echo "Missing mandatory DC reservation_id"; exit 71; fi
if [[ -n "${{MC3_N2_DC_RESERVATION_ID:-}}" && "${{MC3_N2_DC_RESERVATION_ID}}" != "${{RES_ID}}" ]]; then
    echo "Discrepancy between MC3_N2_DC_RESERVATION_ID and authoritative M1_MC_C3_DC_BINDING.json"
    exit 72
fi
ATTEMPT_DIR="${{RUN_DIR}}/attempts/${{ATTEMPT_ID}}"
mkdir -p "${{ATTEMPT_DIR}}"
cp -p "${{RUN_DIR}}/{inp_name}" "${{ATTEMPT_DIR}}/{inp_name}"
cp -p "${{RUN_DIR}}/{uel_name}" "${{ATTEMPT_DIR}}/{uel_name}"

python3 - <<'PYEOF'
import hashlib, json
assert hashlib.sha256(open("{inp_name}", "rb").read()).hexdigest().upper() == "{inp_sha}"
assert hashlib.sha256(open("{uel_name}", "rb").read()).hexdigest().upper() == "{uel_sha}"
PYEOF

MANIFEST_SHA="$(python3 -c 'import hashlib; print(hashlib.sha256(open("{manifest_filename}","rb").read()).hexdigest().upper())')"

cd "${{ATTEMPT_DIR}}"
python3 "${{RUN_DIR}}/n2_execution_guard.py" run-watchdog \
  --work-dir "${{ATTEMPT_DIR}}" \
  --stdout-log "${{ATTEMPT_DIR}}/{dc_job_stem}_stdout.log" \
  --no-sta-watchdog \
  --wall-s 3300 \
  --exec-record "${{ATTEMPT_DIR}}/{dc_job_stem}_exec_record.json" \
  --attempt-id "${{ATTEMPT_ID}}" \
  --reservation-id "${{RES_ID}}" \
  -- abaqus job={dc_job_stem} input="{inp_name}" user="{uel_name}" cpus=1 memory="16 gb" datacheck interactive

python3 "${{RUN_DIR}}/n2_execution_guard.py" verify-datacheck \
  --attempt-id "${{ATTEMPT_ID}}" \
  --reservation-id "${{RES_ID}}" \
  --attempt-dir "${{ATTEMPT_DIR}}" \
  --dc-job "{dc_job_stem}" \
  --dc-dat "${{ATTEMPT_DIR}}/{dc_job_stem}.dat" \
  --dc-msg "${{ATTEMPT_DIR}}/{dc_job_stem}.msg" \
  --dc-stdout "${{ATTEMPT_DIR}}/{dc_job_stem}_stdout.log" \
  --attempt-inp "${{ATTEMPT_DIR}}/{inp_name}" \
  --attempt-uel "${{ATTEMPT_DIR}}/{uel_name}" \
  --manifest-sha256 "${{MANIFEST_SHA}}" \
  --exec-record "${{ATTEMPT_DIR}}/{dc_job_stem}_exec_record.json" \
  --expected-inp-sha256 "{inp_sha}" \
  --expected-uel-sha256 "{uel_sha}" \
  --pbs-job-id "${{PBS_JOBID:-}}" \
  --binding-json "${{RUN_DIR}}/M1_MC_C3_DC_BINDING.json" \
  --receipt-out "${{RUN_DIR}}/N2_DATACHECK_RECEIPT.json"

cp -p "${{ATTEMPT_DIR}}/{dc_job_stem}.dat" "${{RUN_DIR}}/{dc_job_stem}.dat"
cp -p "${{ATTEMPT_DIR}}/{dc_job_stem}.msg" "${{RUN_DIR}}/{dc_job_stem}.msg"
echo "N2_DATACHECK_COMPLETE"
""".format(
        dc_job_id=dc_job_id,
        dc_job_stem=dc_job_stem,
        remote_run_dir=remote_run_dir,
        inp_name=inp_name,
        inp_sha=inp_sha,
        uel_name=uel_name,
        uel_sha=uel_sha,
        manifest_filename=manifest_filename,
    )

    solve_script = """#!/bin/bash
#PBS -N {solve_job_id}
#PBS -l select=1:ncpus=1:mem=16gb
#PBS -l walltime={solve_walltime_hms}
#PBS -q entry_imfdfkmq
#PBS -j oe
#PBS -r n
#PBS -o {remote_run_dir}/pbs_{solve_job_id}.log
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de

set -euo pipefail
RUN_DIR="{remote_run_dir}"
mkdir -p "${{RUN_DIR}}/attempts"
cd "${{RUN_DIR}}"
if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi

export JOB_NAME="{solve_job_id}"
export NOTIFICATION_CONFIG="${{NOTIFICATION_CONFIG:-${{HOME}}/.config/adaptive-remeshing/notifications.env}}"
source "${{RUN_DIR}}/job_notifications.sh"
notification_load_config
notification_install_terminal_trap
notify_start

if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
module load python/gcc/11.4.0/3.11.7
command -v ifort

ATTEMPT_ID="n2_solve_${{PBS_JOBID:-manual}}"
SOLVE_RES_ID="$(python3 -c 'import json; d=json.load(open("M1_MC_C3_SOLVE_BINDING.json")); v=d.get("solve_reservation_id","").strip(); assert v, "Empty solve_reservation_id"; print(v)')"
DC_RES_ID="$(python3 -c 'import json; d=json.load(open("M1_MC_C3_SOLVE_BINDING.json")); v=d.get("expected_dc_reservation_id","").strip(); assert v, "Empty expected_dc_reservation_id"; print(v)')"
if [[ -n "${{MC3_N2_SOLVE_RESERVATION_ID:-}}" && "${{MC3_N2_SOLVE_RESERVATION_ID}}" != "${{SOLVE_RES_ID}}" ]]; then
    echo "Discrepancy between MC3_N2_SOLVE_RESERVATION_ID and authoritative M1_MC_C3_SOLVE_BINDING.json"
    exit 72
fi
if [[ -n "${{MC3_N2_DC_RESERVATION_ID:-}}" && "${{MC3_N2_DC_RESERVATION_ID}}" != "${{DC_RES_ID}}" ]]; then
    echo "Discrepancy between MC3_N2_DC_RESERVATION_ID and authoritative M1_MC_C3_SOLVE_BINDING.json"
    exit 72
fi
ATTEMPT_DIR="${{RUN_DIR}}/attempts/${{ATTEMPT_ID}}"
mkdir -p "${{ATTEMPT_DIR}}"
cp -p "${{RUN_DIR}}/{inp_name}" "${{ATTEMPT_DIR}}/{inp_name}"
cp -p "${{RUN_DIR}}/{uel_name}" "${{ATTEMPT_DIR}}/{uel_name}"

MANIFEST_SHA="$(python3 -c 'import hashlib; print(hashlib.sha256(open("{manifest_filename}","rb").read()).hexdigest().upper())')"

# Precondition: reopen and rehash ALL N2 datacheck receipt artifacts + mandatory binding
python3 "${{RUN_DIR}}/n2_execution_guard.py" verify-solve-precondition \
  --receipt-path "${{RUN_DIR}}/N2_DATACHECK_RECEIPT.json" \
  --expected-dc-job "{dc_job_stem}" \
  --expected-dc-reservation-id "${{DC_RES_ID}}" \
  --solve-binding-json "${{RUN_DIR}}/M1_MC_C3_SOLVE_BINDING.json" \
  --scientific-review-json "${{RUN_DIR}}/N2_DC_SCIENTIFIC_REVIEW.json" \
  --expected-manifest-sha256 "${{MANIFEST_SHA}}" \
  --solve-attempt-inp "${{ATTEMPT_DIR}}/{inp_name}" \
  --solve-attempt-uel "${{ATTEMPT_DIR}}/{uel_name}" \
  --expected-inp-sha256 "{inp_sha}" \
  --expected-uel-sha256 "{uel_sha}"

# Combined Step-1-Hold + Step-2-Advance bounded diagnostic solve under 7200s accepted-increment watchdog
cd "${{ATTEMPT_DIR}}"
python3 "${{RUN_DIR}}/n2_execution_guard.py" run-watchdog \
  --work-dir "${{ATTEMPT_DIR}}" \
  --stdout-log "${{ATTEMPT_DIR}}/{solve_job_stem}_stdout.log" \
  --sta-path "${{ATTEMPT_DIR}}/{solve_job_stem}.sta" \
  --inactivity-s 7200 \
  --wall-s {solve_wall_s} \
  --exec-record "${{ATTEMPT_DIR}}/{solve_job_stem}_exec_record.json" \
  --attempt-id "${{ATTEMPT_ID}}" \
  --reservation-id "${{SOLVE_RES_ID}}" \
  -- abaqus job={solve_job_stem} input="{inp_name}" user="{uel_name}" cpus=1 memory="16 gb" interactive
echo "N2_SOLVE_FINISHED"
""".format(
        solve_job_id=solve_job_id,
        solve_job_stem=solve_job_stem,
        dc_job_stem=dc_job_stem,
        remote_run_dir=remote_run_dir,
        inp_name=inp_name,
        inp_sha=inp_sha,
        uel_name=uel_name,
        uel_sha=uel_sha,
        manifest_filename=manifest_filename,
        solve_walltime_hms="%02d:00:00" % int(solve_walltime_hours),
        solve_wall_s=int(solve_walltime_hours) * 3600 - 300,
    )

    pbs_dc_path = os.path.join(n2_pkg_dir, pbs_dc_name)
    pbs_solve_path = os.path.join(n2_pkg_dir, pbs_solve_name)
    with open(pbs_dc_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(dc_script)
    with open(pbs_solve_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(solve_script)

    def _cmd_and_sha(pbs_file):
        remote_cmd = "qsub -q entry_imfdfkmq %s/%s" % (remote_run_dir, pbs_file)
        full_cmd = 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "%s"' % remote_cmd
        cmd_sha = hashlib.sha256(full_cmd.encode("utf-8")).hexdigest().lower()
        return full_cmd, cmd_sha

    dc_cmd, dc_cmd_sha = _cmd_and_sha(pbs_dc_name)
    sl_cmd, sl_cmd_sha = _cmd_and_sha(pbs_solve_name)

    files_map = {}
    for fn in (inp_name, uel_name, "job_notifications.sh", "n2_execution_guard.py", pbs_dc_name, pbs_solve_name):
        files_map[fn] = compute_sha256(os.path.join(n2_pkg_dir, fn)).lower()

    manifest = {
        "batch_name": "M1_MC_C3_STAGE_N2_C1_CONSTR_BATCH",
        "adapter": adapter,
        "execution_entrypoint": "scripts/hpc/Invoke-Mode1Execution.ps1",
        "scientific_scope": "MODE1",
        "technical_stage": "CASE3_METHOD_C_N2",
        "execution_boundary_classification": "BOUNDED_DIAGNOSTIC_COMBINED_SOLVE_WITH_RETROSPECTIVE_SCIENTIFIC_GATE",
        "automatic_retry": False,
        "max_submissions": 2,
        "remote_run_dir": remote_run_dir,
        "historical_cumulative_pbs_submissions": int(historical_cumulative_pbs_submissions),
        "dependency_review_path": "project_coordination/N2_DC_SCIENTIFIC_REVIEW.json",
        "dependency_thresholds": {
            "datacheck_errors": 0,
            "uel_sha256_verified": 1,
        },
        "required_state_checks": [
            "datacheck_completed_banner",
            "license_attribution_verified",
            "n2_datacheck_receipt_hashed",
        ],
        "acceptance": acceptance_text or "R4 4-step RIKS-stabilized schedule (Step-1-Preload 0->0.04, Step-2-Hold-RIKS 0.04->0.05753527, Step-3-Hold-Exact @ 0.05753526875958086 mm, Step-4-Advance +0.01 mm -> 0.06753526875958085 mm): Step-3-Hold-Exact |Delta RF2| <= 5.0% vs N1 (4.178104169212716 kN) at u2=0.05753526875958086 mm, all frozen residuals across Steps 1..4 (mech/dir/rp<=1e-7, mpc<=1e-12, stat/phi<=1e-6), exact raw [0,1] bounds everywhere, mapped irreversibility <= 1e-7, full LOP2_COMMIT nodal/GP coverage, Step-4-Advance u2=0.06753526875958085 mm with notch-connected spatial crack growth; Advance rejected if Hold fails.",
        "files": files_map,
        "jobs": [
            {
                "id": dc_job_id,
                "job_kind": "DATACHECK_BOOTSTRAP",
                "purpose": dc_purpose or "Stage N2 R4 4-step RIKS-stabilized conformal receiver datacheck on Compute Cluster 2019",
                "input": inp_name,
                "user_subroutine": uel_name,
                "pbs": pbs_dc_name,
                "datacheck": dc_job_stem + ".dat",
                "cpus": 1,
                "memory_gb": 16,
                "walltime_hours": 1,
                "queue": "entry_imfdfkmq",
                "execution": "single-rank serial",
                "max_submissions": 1,
                "depends_on": [],
                "command": dc_cmd,
                "command_sha256": dc_cmd_sha,
            },
            {
                "id": solve_job_id,
                "job_kind": "SOLVE",
                "purpose": solve_purpose or "Stage N2 bounded solve with retrospective scientific gate",
                "depends_on": [dc_job_id],
                "input": inp_name,
                "user_subroutine": uel_name,
                "pbs": pbs_solve_name,
                "datacheck": dc_job_stem + ".dat",
                "cpus": 1,
                "memory_gb": 16,
                "walltime_hours": int(solve_walltime_hours),
                "queue": "entry_imfdfkmq",
                "execution": "single-rank serial",
                "max_submissions": 1,
                "command": sl_cmd,
                "command_sha256": sl_cmd_sha,
            },
        ],
    }
    if hypothesis:
        manifest["hypothesis"] = hypothesis

    manifest_path = os.path.join(n2_pkg_dir, manifest_filename)
    with open(manifest_path, "w", encoding="utf-8", newline="\n") as mf:
        json.dump(manifest, mf, indent=2)
    return {
        "manifest_path": manifest_path,
        "manifest_sha256": compute_sha256(manifest_path),
        "pbs_dc_path": pbs_dc_path,
        "pbs_solve_path": pbs_solve_path,
        "manifest": manifest,
    }


class Case3SequentialCampaignController(object):
    """
    Gated multi-cycle adaptive controller for future N3 -> N4 -> N5 progression.
    Live N3-N5 progression is DISABLED in Package 312 R1 pending verified N2
    scientific acceptance; even when explicitly enabled later, every cycle
    requires an authenticated prior scientific PASS audit receipt, matching donor
    hashes, remaining submission budget, and HardenedCase3CycleTracker approval.
    """

    LIVE_N3_N5_ENABLED = False

    def __init__(self, campaign_root, max_cycles=4, delta_u2_mm=0.01, max_pbs_budget=8, remote_run_root=REMOTE_RUN_DIR_DEFAULT):
        self.campaign_root = os.path.abspath(campaign_root)
        self.max_cycles = int(max_cycles)
        self.delta_u2_mm = float(delta_u2_mm)
        self.max_pbs_budget = int(max_pbs_budget)
        self.pbs_submissions_planned_or_used = 0
        self.remote_run_root = remote_run_root
        self.n3_to_n5_live_enabled = False
        self.tracker = n3.HardenedCase3CycleTracker(severance_rf_ratio=0.05)
        self.cycle_records = []

    def prepare_next_cycle_from_accepted_donor(
        self,
        cycle_idx,
        donor_inp_path,
        donor_npz_path,
        predecessor_audit_json_path=None,
        donor_e_elas_kNmm=None,
        donor_e_frac_kNmm=None,
        enable_live_n3_n5=False,
    ):
        if cycle_idx >= 2 and not (self.LIVE_N3_N5_ENABLED and self.n3_to_n5_live_enabled and enable_live_n3_n5):
            return {"stopped": True, "reason": "LIVE_N3_N5_DISABLED_PENDING_N2_ACCEPTANCE"}
        if cycle_idx > self.max_cycles:
            return {"stopped": True, "reason": "CYCLE_CAP_REACHED (%d)" % self.max_cycles}
        if self.pbs_submissions_planned_or_used + 2 > self.max_pbs_budget:
            return {"stopped": True, "reason": "PBS_BUDGET_EXCEEDED (%d/%d)" % (self.pbs_submissions_planned_or_used, self.max_pbs_budget)}

        if not predecessor_audit_json_path or not os.path.isfile(predecessor_audit_json_path):
            return {"stopped": True, "reason": "MISSING_PREDECESSOR_SCIENTIFIC_AUDIT"}
        with open(predecessor_audit_json_path, "r", encoding="utf-8") as af:
            pred = json.load(af)
        if not (pred.get("passed") is True and pred.get("eligible_for_next_donor") is True and pred.get("hold_gate_passed") is True):
            return {"stopped": True, "reason": "PREDECESSOR_SCIENTIFIC_AUDIT_NOT_PASSED"}

        exp_inp_sha = pred.get("terminal_inp_sha256")
        exp_npz_sha = pred.get("terminal_npz_sha256")
        if exp_inp_sha and compute_sha256(donor_inp_path) != str(exp_inp_sha).upper():
            return {"stopped": True, "reason": "DONOR_INP_SHA256_MISMATCH"}
        if exp_npz_sha and compute_sha256(donor_npz_path) != str(exp_npz_sha).upper():
            return {"stopped": True, "reason": "DONOR_NPZ_SHA256_MISMATCH"}

        cont = pred.get("continuation_terminal") or {}
        track_res = self.tracker.record_cycle(
            cycle_idx=cycle_idx - 1,
            rf2_kN=float(cont.get("rf2_rp_kN", 0.0)),
            u2_mm=float(cont.get("u2_rp_mm", 0.0)),
            hold_rel_diff_pct=abs(float(pred.get("hold_force_diff_pct", 0.0))),
            residuals_ok=bool(pred.get("hold_residuals_ok") and pred.get("adv_residuals_ok")),
            bounds_ok=bool(pred.get("hold_bounds_ok") and pred.get("adv_bounds_ok")),
            no_healing_ok=bool(pred.get("hold_irrev_ok") and pred.get("adv_irrev_ok")),
            hist_ok=bool(pred.get("hist_monotonic_ok")),
            completed_ok=bool(pred.get("sta_completed_successfully")),
        )
        if track_res.get("should_stop"):
            return {"stopped": True, "reason": "TRACKER_STOP: %s" % track_res.get("stop_reason")}

        job_name = "PK_C3_STAGE_N%d_C%d_CONSTR" % (cycle_idx + 1, cycle_idx)
        cycle_dir = os.path.join(self.campaign_root, "cycle_%d_%s" % (cycle_idx, job_name.lower()))
        pkg = build_receiver_cycle_package(
            donor_inp_path=donor_inp_path,
            donor_npz_path=donor_npz_path,
            out_dir=cycle_dir,
            job_name=job_name,
            donor_e_elas_kNmm=donor_e_elas_kNmm,
            donor_e_frac_kNmm=donor_e_frac_kNmm,
            delta_u2_mm=self.delta_u2_mm,
        )
        hpc = write_n2_hpc_bundle(
            cycle_dir,
            remote_run_dir="%s/cycle_%d" % (self.remote_run_root, cycle_idx),
            dc_job_id="M1_MC_C3_N%d_DC" % (cycle_idx + 1),
            solve_job_id="M1_MC_C3_N%d_SOLVE" % (cycle_idx + 1),
            inp_name=job_name + ".inp",
        )
        self.pbs_submissions_planned_or_used += 2
        rec = {
            "cycle_idx": int(cycle_idx),
            "job_name": job_name,
            "cycle_dir": cycle_dir,
            "inp_sha256": pkg["receiver_deck_N0_DECK_01"]["validation"]["inp_sha256"],
            "manifest_path": hpc["manifest_path"],
            "manifest_sha256": hpc["manifest_sha256"],
            "n_phys_elements": pkg["f1852_causal_remeshing"]["receiver_mesh_audit_M3_MESH_02"]["n_phys_elements"],
            "common_point_min_diff": pkg["state_transfer_verification"]["transfer_manifest"]["common_point_sampled_audit_L0_COMMONPOINT_01_03"]["overall_min_diff_all_sets"],
        }
        self.cycle_records.append(rec)
        return {"stopped": False, "prepared_cycle": rec, "package": pkg, "hpc": hpc}


def generate_n1_to_n2_figures(
    donor_inp_path,
    donor_npz_path,
    recv_audit_json_path,
    recv_state_npz_path,
    recv_inp_path,
    out_fig_dir,
):
    """Generate publication-quality mesh/damage comparison and authentic F1852 marking + GP H figures."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch

    os.makedirs(out_fig_dir, exist_ok=True)
    dm = sl.parse_case3_mesh_and_sets_from_inp(donor_inp_path)
    rm = sl.parse_case3_mesh_and_sets_from_inp(recv_inp_path)
    d_npz = np.load(donor_npz_path)
    r_npz = np.load(recv_state_npz_path)
    with open(recv_audit_json_path, "r", encoding="utf-8") as af:
        audit = json.load(af)

    d_map = {int(n): float(v) for n, v in zip(d_npz["phase_nids"], d_npz["d_term"])}
    r_lb = {int(n): float(v) for n, v in zip(r_npz["phase_nids"], r_npz["lb_mapped"])}

    def _polys_vals(mesh_d, val_map):
        elems = list(mesh_d["quads"].values()) + list(mesh_d["tris"].values())
        polys = [[mesh_d["nodes"][n] for n in c] for c in elems]
        vals = [float(np.mean([val_map.get(n, 0.0) for n in c])) for c in elems]
        return polys, np.array(vals, dtype=np.float64)

    # Figure 1: Full & Zoomed N1 Donor vs N2 Receiver Mesh Comparison
    fig1 = os.path.join(out_fig_dir, "fig_n1_to_n2_mesh_refinement_comparison.png")
    fig, axes = plt.subplots(2, 2, figsize=(11.0, 9.6), dpi=300)
    d_polys, d_vals = _polys_vals(dm, d_map)
    r_polys, r_vals = _polys_vals(rm, r_lb)

    for ax, polys, vals, title, xlim, ylim in (
        (axes[0, 0], d_polys, d_vals, "N1 Donor Mesh (4,671 elems; Full Plate)", (0, 65), (0, 120)),
        (axes[0, 1], r_polys, r_vals, "N2 Conformal F1852 Receiver (6,360 elems; Full Plate)", (0, 65), (0, 120)),
        (axes[1, 0], d_polys, d_vals, "N1 Donor Zoom Near Crack Tip (12.32, 69.75 mm)", (8.0, 16.0), (66.5, 73.5)),
        (axes[1, 1], r_polys, r_vals, "N2 Receiver Mapped Lower Bound (core h <= 0.112 mm < l0/2)", (8.0, 16.0), (66.5, 73.5)),
    ):
        pc = PolyCollection(polys, array=vals, cmap="inferno", edgecolors="#222222", linewidths=0.25 if xlim[1] < 20 else 0.12)
        pc.set_clim(0.0, 1.0)
        ax.add_collection(pc)
        ax.set_xlim(*xlim)
        ax.set_ylim(*ylim)
        ax.set_aspect("equal")
        ax.set_title(title, fontsize=10.5)
        ax.set_xlabel("x [mm]")
        ax.set_ylabel("y [mm]")
        fig.colorbar(pc, ax=ax, fraction=0.046, pad=0.04, label="Phase field / mapped lb")
    fig.suptitle("Case 3 Stage N1 -> N2 Causal F1852 Conformal Mesh Refinement", fontsize=12.5, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.97])
    fig.savefig(fig1, dpi=300)
    plt.close(fig)

    # Figure 2: Authoritative F1852 Seed/Marked Elements + Transferred GP History H (REV312-B10)
    fig2 = os.path.join(out_fig_dir, "fig_n2_f1852_marking_and_gp_transfer.png")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 5.0), dpi=300)

    seed_set = set(int(x) for x in audit["f1852_causal_remeshing"]["seed_core_elements_ge_05"])
    f1852_eval = evaluate_f1852_marking(dm["nodes"], dm["quads"], dm["tris"], d_map, l0_mm=0.285, h_bg_mm=2.0)
    marked_set = set(int(x) for x in f1852_eval["marked_elements"])
    assert len(seed_set) == 55 and set(int(x) for x in f1852_eval["seed_core_elements_ge_05"]) == seed_set
    assert len(marked_set) == int(audit["f1852_causal_remeshing"]["pass1_marked_elements_count"])

    d_elems = list(dm["quads"].items()) + list(dm["tris"].items())
    mark_vals = []
    n_seed, n_seed_marked, n_buf, n_unm = 0, 0, 0, 0
    for eid, _ in d_elems:
        if eid in seed_set:
            mark_vals.append(2.0)
            n_seed += 1
            if eid in marked_set:
                n_seed_marked += 1
        elif eid in marked_set:
            mark_vals.append(1.0)
            n_buf += 1
        else:
            mark_vals.append(0.0)
            n_unm += 1

    discrete_cmap = ListedColormap(["#dfe5ec", "#2b8cbe", "#fdae61"])
    pc1 = PolyCollection(
        [[dm["nodes"][n] for n in c] for _, c in d_elems],
        array=np.array(mark_vals, dtype=np.float64),
        cmap=discrete_cmap,
        edgecolors="#333333",
        linewidths=0.25,
    )
    pc1.set_clim(-0.5, 2.5)
    ax1.add_collection(pc1)
    ax1.set_xlim(7.5, 16.5)
    ax1.set_ylim(66.5, 73.5)
    ax1.set_aspect("equal")
    ax1.set_title("F1852 Pass-1 Marking: %d Marked (%d Seeds + %d Buffer)" % (len(marked_set), n_seed_marked, n_buf), fontsize=9.8)
    ax1.set_xlabel("x [mm]")
    ax1.set_ylabel("y [mm]")
    ax1.legend(
        handles=[
            Patch(facecolor="#fdae61", edgecolor="#333333", label="Seed d>=0.5 (%d: %d marked + %d fine)" % (n_seed, n_seed_marked, n_seed - n_seed_marked)),
            Patch(facecolor="#2b8cbe", edgecolor="#333333", label="Marked Buffer Not Seed (%d)" % n_buf),
            Patch(facecolor="#dfe5ec", edgecolor="#333333", label="Unmarked Not Seed (%d)" % n_unm),
        ],
        loc="lower right",
        fontsize=7.8,
        framealpha=0.95,
    )

    # Receiver GP history H_mapped per element mean
    h_by_e = {}
    for eid, hv in zip(r_npz["gp_eids"], r_npz["h_mapped"]):
        h_by_e.setdefault(int(eid), []).append(float(hv))
    r_elems = list(rm["quads"].items()) + list(rm["tris"].items())
    h_polys = [[rm["nodes"][n] for n in c] for _, c in r_elems]
    h_vals = np.array([np.mean(h_by_e[eid]) for eid, _ in r_elems], dtype=np.float64)
    pc2 = PolyCollection(h_polys, array=h_vals, cmap="plasma", edgecolors="none")
    ax2.add_collection(pc2)
    ax2.set_xlim(7.5, 16.5)
    ax2.set_ylim(66.5, 73.5)
    ax2.set_aspect("equal")
    ax2.set_title("Transferred GP History H (22,392 GPs, 100% cov)", fontsize=10.0)
    ax2.set_xlabel("x [mm]")
    ax2.set_ylabel("y [mm]")
    fig.colorbar(pc2, ax=ax2, fraction=0.046, pad=0.04, label="H [kN/mm^2]")
    fig.tight_layout()
    fig.savefig(fig2, dpi=300)
    plt.close(fig)

    return {
        "mesh_comparison_png": {"path": fig1, "sha256": compute_sha256(fig1)},
        "f1852_and_gp_transfer_png": {"path": fig2, "sha256": compute_sha256(fig2)},
    }
