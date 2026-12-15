# -*- coding: utf-8 -*-
"""IRR-T10 two-phase bounded stronger certification (same rigorous bounds as
irr_certify, but work is allocated breadth-first over the whole domain).

Phase 1 gives every intersection polygon up to `phase1_soft_cap` leaves, so the
whole material domain is examined.  Phase 2 spends the remaining registered
budget on deepening the subdivision, cycling through the polygons.

The work-allocation parameters (phase1_soft_cap, phase2_chunk, permutation seed)
do not weaken any bound and do not change the registered limits
(IRR_T10_REGISTERED_CERTIFICATION_LIMITS.json), which are enforced exactly:
max_leaves_per_pair, max_total_leaves_per_case, max_subdivision_depth and the
wall-clock limit.
"""

import os
import sys
import time
from collections import OrderedDict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import irr_common as C  # noqa: E402
import irr_certify as IC  # noqa: E402
import c07_v5_transfer_core as core  # noqa: E402

TOL = IC.TOL
FP_MARGIN = IC.FP_MARGIN
PAIR_ORDER_SEED = 20261215


def certify_case(rec_mesh, d_rec_dict, don_mesh, d_don_dict, limits, label,
                 verbose=True, also_v5_method=False, phase1_soft_cap=8,
                 phase2_chunk=32, max_pairs=None):
    t0 = time.time()
    cases = core.build_intersection_cases(rec_mesh, don_mesh, d_don_dict, bin_size=1.0,
                                          verbose=verbose)
    rarr = cases["receiver_mesh_arrays"]
    darr = cases["donor_mesh_arrays"]
    d_rec = [float(d_rec_dict[n]) for n in rarr["nids"]]
    d_don = [float(d_don_dict[n]) for n in darr["nids"]]
    rX = rarr["X"]; rY = rarr["Y"]
    dX = darr["X"]; dY = darr["Y"]
    rq = rarr["qconn"]; rt = rarr["tconn"]
    dq = darr["qconn"]; dt = darr["tconn"]

    n_pairs = len(cases["case_poly"])
    if max_pairs is not None:
        n_pairs = min(n_pairs, max_pairs)

    rec_cache = {}
    don_cache = {}

    def rec_elem(kind, idx):
        key = (kind, idx)
        e = rec_cache.get(key)
        if e is None:
            conn = rq[idx] if kind == 0 else rt[idx]
            e = IC.make_elem(kind, [(float(rX[k]), float(rY[k])) for k in conn],
                             [d_rec[int(k)] for k in conn])
            rec_cache[key] = e
        return e

    def don_elem(kind, idx):
        key = (kind, idx)
        e = don_cache.get(key)
        if e is None:
            conn = dq[idx] if kind == 0 else dt[idx]
            e = IC.make_elem(kind, [(float(dX[k]), float(dY[k])) for k in conn],
                             [d_don[int(k)] for k in conn])
            don_cache[key] = e
        return e

    max_depth = int(limits["max_subdivision_depth"])
    max_leaves_pair = int(limits["max_leaves_per_pair"])
    max_total_leaves = int(limits["max_total_leaves_per_case"])
    wall_limit = float(limits["max_wall_clock_seconds_per_case"])

    area_pass = np.zeros(n_pairs)
    area_fail = np.zeros(n_pairs)
    area_unres = np.zeros(n_pairs)
    min_lower = np.full(n_pairs, np.nan)
    min_sample = np.full(n_pairs, np.nan)
    n_leaves = np.zeros(n_pairs, dtype=np.int64)
    cls = np.full(n_pairs, 2, dtype=np.int8)
    witness_list = []
    counter = {"leaves": 0, "fail_witness": 0, "cells": 0, "skipped": 0}

    states = []
    for pid in range(n_pairs):
        poly = [(float(v[0]), float(v[1])) for v in cases["case_poly"][pid]]
        A = float(cases["case_area"][pid])
        rkind = int(cases["case_rkind"][pid]); ridx = int(cases["case_ridx"][pid])
        dkind = int(cases["case_dkind"][pid]); didx = int(cases["case_didx"][pid])
        R = rec_elem(rkind, ridx)
        D = don_elem(dkind, didx)
        st = {"pid": pid, "A": A, "rkind": rkind, "dkind": dkind, "R": R, "D": D,
              "DELTA": None, "stack": [], "leaves": 0, "best_low": float("inf"),
              "worst": float("inf"), "done": False}
        if not R.ok or not D.ok:
            area_unres[pid] = A
            counter["skipped"] += 1
            st["done"] = True
            states.append(st)
            continue
        rconn = rq[ridx] if rkind == 0 else rt[ridx]
        dconn = dq[didx] if dkind == 0 else dt[didx]
        same = (rkind == dkind) and len(rconn) == len(dconn) \
            and all(int(rconn[k]) == int(dconn[k]) for k in range(len(rconn)))
        if same:
            DELTA = IC.make_elem(rkind, [(float(rX[k]), float(rY[k])) for k in rconn],
                                 [d_rec[int(k)] - d_don[int(k)] for k in rconn])
            if not DELTA.ok:
                area_unres[pid] = A
                counter["skipped"] += 1
                st["done"] = True
                states.append(st)
                continue
            st["DELTA"] = DELTA
        if rkind == 1 and dkind == 1:
            vals = []
            bad = False
            for v in poly:
                if st["DELTA"] is not None:
                    dv = st["DELTA"].value(v[0], v[1])
                else:
                    rv = R.value(v[0], v[1]); dvv = D.value(v[0], v[1])
                    dv = None if (rv is None or dvv is None) else rv - dvv
                if dv is None:
                    bad = True
                    break
                vals.append(dv)
            st["leaves"] = 1
            counter["leaves"] += 1
            counter["cells"] += 1
            if bad:
                area_unres[pid] = A
                counter["skipped"] += 1
            else:
                m = min(vals)
                min_sample[pid] = m
                min_lower[pid] = m
                if m < -TOL - FP_MARGIN:
                    area_fail[pid] = A
                    counter["fail_witness"] += 1
                else:
                    area_pass[pid] = A
            st["done"] = True
            states.append(st)
            continue
        st["stack"] = [(poly, 0)]
        states.append(st)

    def pump(st, cap):
        if st["done"] or not st["stack"]:
            return 0
        used = 0
        stack = st["stack"]
        DELTA = st["DELTA"]
        R = st["R"]
        D = st["D"]
        pid = st["pid"]
        while stack and used < cap and st["leaves"] < max_leaves_pair:
            if counter["leaves"] >= max_total_leaves or (time.time() - t0) > wall_limit:
                return used
            cell, depth = stack.pop()
            n = len(cell)
            cx = sum(v[0] for v in cell) / n
            cy = sum(v[1] for v in cell) / n
            xmin = min(v[0] for v in cell); xmax = max(v[0] for v in cell)
            ymin = min(v[1] for v in cell); ymax = max(v[1] for v in cell)
            r2 = 0.0
            for v in cell:
                t = (v[0] - cx) ** 2 + (v[1] - cy) ** 2
                if t > r2:
                    r2 = t
            r = r2 ** 0.5
            st["leaves"] += 1
            counter["leaves"] += 1
            counter["cells"] += 1
            used += 1
            if DELTA is not None:
                dcv = DELTA.value(cx, cy)
            else:
                rv = R.value(cx, cy)
                if rv is None:
                    dcv = None
                else:
                    dvv = D.value(cx, cy)
                    dcv = None if dvv is None else rv - dvv
            ac = abs(IC.poly_area(cell))
            if dcv is None:
                area_unres[pid] += ac
                continue
            if dcv < st["worst"]:
                st["worst"] = dcv
            if dcv < -TOL - FP_MARGIN:
                counter["fail_witness"] += 1
                if len(witness_list) < 4000:
                    witness_list.append({"pair": pid, "x": cx, "y": cy, "delta": dcv,
                                         "depth": depth})
                area_fail[pid] += ac
                continue
            if DELTA is not None:
                L = DELTA.grad_bound(cell, r)
            else:
                gr = R.grad_bound(cell, r)
                gd = D.grad_bound(cell, r)
                L = None if (gr is None or gd is None) else gr + gd
            if L is None:
                area_unres[pid] += ac
                continue
            low = dcv - L * r - FP_MARGIN
            if low < st["best_low"]:
                st["best_low"] = low
            if low >= -TOL:
                area_pass[pid] += ac
                continue
            if depth >= max_depth:
                area_unres[pid] += ac
                continue
            kids = IC.split_cell(cell, cx, cy, xmax - xmin, ymax - ymin)
            if len(kids) != 2:
                area_unres[pid] += ac
                continue
            stack.append((kids[0], depth + 1))
            stack.append((kids[1], depth + 1))
        return used

    # ---- phase 1: breadth-first over the whole domain --------------------
    for st in states:
        if st["done"]:
            continue
        pump(st, phase1_soft_cap)
    phase1_leaves = counter["leaves"]
    phase1_done = sum(1 for st in states if not st["stack"])

    # ---- phase 2: deepen with the remaining registered budget ------------
    rng = np.random.RandomState(PAIR_ORDER_SEED)
    order = rng.permutation(n_pairs)
    stopped_by = "completed"
    round_no = 0
    while True:
        if counter["leaves"] >= max_total_leaves:
            stopped_by = "total_leaves_limit"
            break
        if (time.time() - t0) > wall_limit:
            stopped_by = "wall_clock_limit"
            break
        progressed = 0
        for pid in order:
            st = states[int(pid)]
            if st["done"] or not st["stack"]:
                continue
            u = pump(st, phase2_chunk)
            progressed += u
            if counter["leaves"] >= max_total_leaves or (time.time() - t0) > wall_limit:
                break
        round_no += 1
        if progressed == 0:
            break
        if round_no > 400:
            stopped_by = "phase_round_limit"
            break

    for st in states:
        pid = st["pid"]
        if st["stack"]:
            for cell, _ in st["stack"]:
                area_unres[pid] += abs(IC.poly_area(cell))
        n_leaves[pid] = st["leaves"]
        if st["worst"] < float("inf"):
            min_sample[pid] = st["worst"]
        if st["best_low"] < float("inf"):
            min_lower[pid] = st["best_low"]
        if area_fail[pid] > 0.0:
            cls[pid] = 1
        elif area_pass[pid] > 0.0 and area_unres[pid] <= 1e-14:
            cls[pid] = 0
        else:
            cls[pid] = 2

    areas = cases["case_area"][:n_pairs]
    elapsed = time.time() - t0
    tot = float(areas.sum())
    summary = OrderedDict([
        ("label", label),
        ("n_pairs", int(n_pairs)),
        ("total_intersection_area_mm2", tot),
        ("area_CERTIFIED_PASS_mm2", float(area_pass.sum())),
        ("area_CERTIFIED_FAIL_mm2", float(area_fail.sum())),
        ("area_UNRESOLVED_mm2", float(area_unres.sum())),
        ("area_pass_fraction", float(area_pass.sum() / tot) if tot else None),
        ("area_fail_fraction", float(area_fail.sum() / tot) if tot else None),
        ("area_unresolved_fraction", float(area_unres.sum() / tot) if tot else None),
        ("pairs_CERTIFIED_PASS", int((cls == 0).sum())),
        ("pairs_CERTIFIED_FAIL", int((cls == 1).sum())),
        ("pairs_UNRESOLVED", int((cls == 2).sum())),
        ("pairs_examined_phase1", int(n_pairs - sum(1 for st in states
                                                    if st["leaves"] == 0))),
        ("pairs_fully_resolved_phase1", int(phase1_done)),
        ("phase1_leaves", int(phase1_leaves)),
        ("phase2_leaves", int(counter["leaves"] - phase1_leaves)),
        ("phase1_soft_leaf_cap", int(phase1_soft_cap)),
        ("phase2_chunk", int(phase2_chunk)),
        ("pair_order_seed", int(PAIR_ORDER_SEED)),
        ("min_sample_delta_overall",
         float(np.nanmin(min_sample)) if np.any(np.isfinite(min_sample)) else None),
        ("min_lower_bound_overall",
         float(np.nanmin(min_lower)) if np.any(np.isfinite(min_lower)) else None),
        ("total_leaves", int(counter["leaves"])),
        ("cells_verified", int(counter["cells"])),
        ("max_leaves_single_pair", int(n_leaves.max()) if n_pairs else 0),
        ("mean_leaves_per_pair", float(n_leaves.mean()) if n_pairs else 0.0),
        ("stopped_by", stopped_by),
        ("phase2_rounds", int(round_no)),
        ("n_pairs_skipped_no_inverse_map", int(counter["skipped"])),
        ("n_fail_witnesses_recorded", int(counter["fail_witness"])),
        ("runtime_s", float(elapsed)),
        ("area_accounting_residual_mm2",
         float(tot - (area_pass.sum() + area_fail.sum() + area_unres.sum()))),
        ("certified_for_physical_acceptance",
         bool(float(area_fail.sum()) <= 1e-12 and float(area_unres.sum()) <= 1e-12
              and stopped_by == "completed")),
    ])
    type_names = {(0, 0): "Q4-Q4", (0, 1): "Q4-T3", (1, 0): "T3-Q4", (1, 1): "T3-T3"}
    by_type = OrderedDict()
    for (rk, dk), nm in type_names.items():
        m = (cases["case_rkind"][:n_pairs] == rk) & (cases["case_dkind"][:n_pairs] == dk)
        if not m.any():
            continue
        by_type[nm] = OrderedDict([
            ("pairs", int(m.sum())),
            ("area_mm2", float(areas[m].sum())),
            ("pass_area_mm2", float(area_pass[m].sum())),
            ("fail_area_mm2", float(area_fail[m].sum())),
            ("unresolved_area_mm2", float(area_unres[m].sum())),
            ("min_sample_delta",
             float(np.nanmin(min_sample[m])) if np.any(np.isfinite(min_sample[m])) else None),
        ])
    summary["by_type_pair"] = by_type

    v5_summary = None
    if also_v5_method:
        d_rec_arr = np.array(d_rec, dtype=float)
        d_don_arr = np.array(d_don, dtype=float)
        _cls, _ms, _lb, v5s = core.classify_pairs(cases, d_rec_arr, d_don_arr)
        v5_summary = OrderedDict([
            ("method", "V5 element-level first-order Lipschitz bound (core.classify_pairs, "
                       "re-run on the same field)"),
            ("by_class", v5s["by_class"]),
            ("min_sample_delta_overall", v5s["min_sample_delta_overall"]),
            ("min_lower_bound_overall", v5s["min_lower_bound_overall"]),
        ])
    summary["v5_method_reference"] = v5_summary

    pairdata = {
        "case_area": areas,
        "area_pass": area_pass[:n_pairs],
        "area_fail": area_fail[:n_pairs],
        "area_unres": area_unres[:n_pairs],
        "cls": cls[:n_pairs],
        "min_sample": min_sample[:n_pairs],
        "min_lower": min_lower[:n_pairs],
        "n_leaves": n_leaves[:n_pairs],
        "case_rkind": cases["case_rkind"][:n_pairs],
        "case_dkind": cases["case_dkind"][:n_pairs],
        "case_centroid": np.array([np.mean(np.asarray(p, dtype=float), axis=0)
                                   for p in cases["case_poly"][:n_pairs]]),
    }
    return summary, witness_list, pairdata
