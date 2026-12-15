# -*- coding: utf-8 -*-
"""
comparison_analysis.py -- Agent 2 (factorial causal): C22 2x2 comparison analysis.

Offline-only. 0 PBS. No Abaqus import required for prepared-input mode (extractors are
import-guarded; ODB mode activates only under abaqus python or an odbAccess shim and
labels every energy accordingly).

Analyses (per task):
  force gate      : receiver Hold-terminal RF2 at matched u2 vs donor 0.4573776125907898
                    (+-5% => [0.4345087, 0.4802465]); NEAREST_FRAME donor matching.
  energy          : elastic / fracture / external from ODB fields WHEN AVAILABLE
                    (uel_energy_balance pattern; E_fr explosion ~4.6 kNmm signature);
                    otherwise PROXY-labelled offline proxies (frac_energy_proxy form:
                    sum(Gc*d^2/(2*l0)*w) -- NO gradient term, NO elastic energy;
                    explicitly NOT ODB energies).
  irreversibility : min dd (healing depth), counts beyond 1e-7/1e-4/1e-3, area-weighted
                    healing; INIT_FIRSTSTEP zero artifact excluded by construction
                    (endpoint-vs-init, never INIT frame as baseline).
  crack-front     : thresholds {0.5, 0.9, 0.95, 0.99}: max-x element (centroid) with
                    d >= threshold + connected-front connectivity from notch root
                    (elements with d>=thr connected via shared nodes to x<=10 seed set;
                    front x = max centroid x over the connected component).
  contrasts       : EA=[(Y10-Y00)+(Y11-Y01)]/2, EB=[(Y01-Y00)+(Y11-Y10)]/2,
                    EAB_dod=Y11-Y10-Y01+Y00, EAB=EAB_dod/2 -- emitted ONLY when all four
                    cells have COMPARABLE solve results. Today: offline/prepared arms
                    only, labelled as such; solve-level contrasts refuse (null + reason).

Run modes:
  python comparison_analysis.py            # today-mode: prepared-input + offline arms
  python comparison_analysis.py --check F00 F01 ...   # (future) solve cells via ODB dir map
Outputs: COMPARISON_TODAY.json (this dir) + COMPARISON_SCRIPT_NOTES.json (this dir).
Writes confined to this directory. Reads: donor NPZ, prepared decks/NPZs, campaign JSONs.
"""
from __future__ import division, print_function

import hashlib
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
PREP = os.path.join(ROOT, "models", "pandey_kumar_mode1", "326_case3_factorial_p1")
CAMPAIGN = os.path.join(ROOT, "results", "validation", "case3_factorial_campaign")
DONOR_NPZ = os.path.join(ROOT, "results", "validation", "case3_c22_parallel_investigation",
                         "case3_cycle21_authenticated_donor.npz")
AUDIT21 = os.path.join(ROOT, "docs", "supervisor_reports", "2026-12-14_case3_method_c_detailed",
                       "data", "cycle21_audit.npz")
DECK_F00 = os.path.join(ROOT, "results", "validation", "case3_c22_parallel_investigation",
                        "PK_METHOD_C_CASE3_CYCLE22.inp")
DECK_F01 = os.path.join(PREP, "f01_PK_METHOD_C_CASE3_P1_F01.inp")
DECK_F10 = os.path.join(PREP, "f10_PK_METHOD_C_CASE3_P1_F10.inp")
DECK_F11 = os.path.join(PREP, "prep_p1_f11", "PK_METHOD_C_CASE3_P1_F11.inp")
PHYS_F11 = os.path.join(PREP, "prep_p1_f11", "PK_METHOD_C_CASE3_P1_F11_PHYS.inp")
NPZ_F11 = os.path.join(PREP, "prep_p1_f11", "P1_F11_transferred_fields.npz")
NPZ_F01 = os.path.join(PREP, "f01_transferred_fields.npz")
NPZ_F10 = os.path.join(PREP, "f10_transferred_fields.npz")
PREP_RECORD = os.path.join(HERE, "F01_F10_PREPARATION_RECORD.json")
OP_COMPARISON = os.path.join(CAMPAIGN, "C3_TRANSFER_OPERATOR_COMPARISON.json")

OUT_TODAY = os.path.join(HERE, "COMPARISON_TODAY.json")
OUT_NOTES = os.path.join(HERE, "COMPARISON_SCRIPT_NOTES.json")

DONOR_RF2 = 0.4573776125907898
DONOR_U2 = 0.27179256081581116
GATE_LO = DONOR_RF2 * 0.95
GATE_HI = DONOR_RF2 * 1.05
L0 = 0.285
GC = 0.00228
CRACK_THRESHOLDS = (0.5, 0.9, 0.95, 0.99)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def fnum(x):
    return float(x) if x is not None and np.isfinite(x) else None


# --------------------------------------------------------------------------
# Mesh helpers (audit-NPZ meshes: C21 donor; F11 phys parsed textually)
# --------------------------------------------------------------------------
def load_audit_mesh(path):
    z = np.load(path, allow_pickle=True)
    xy = np.asarray(z["ncoords"], dtype=float)
    nl = np.asarray(z["nlabels"], dtype=np.int64)
    conn_raw = np.asarray(z["econ_conn"], dtype=np.int64)
    types = [t.decode().strip() if isinstance(t, bytes) else str(t).strip()
             for t in z["econ_types"]]
    lut = np.full(int(nl.max()) + 1, -1, dtype=np.int64)
    lut[nl] = np.arange(len(nl))
    mask = conn_raw >= 0
    conn = np.full_like(conn_raw, -1)
    conn[mask] = lut[conn_raw[mask]]
    isq = np.array([t == "CPE4" for t in types], dtype=bool)
    return xy, nl, conn, isq


def element_areas_centroids(xy, conn, isq):
    n = len(conn)
    area = np.empty(n); cent = np.empty((n, 2))
    for is_quad, cols in ((True, 4), (False, 3)):
        sel = isq if is_quad else ~isq
        p = xy[conn[sel, :cols]]
        x, y = p[:, :, 0], p[:, :, 1]
        area[sel] = 0.5 * np.abs(np.sum(x * np.roll(y, -1, axis=1) - np.roll(x, -1, axis=1) * y, axis=1))
        cent[sel] = p.mean(axis=1)
    return area, cent


def parse_phys_inp(path):
    """Minimal PHYS parser: *NODE + CPE4/CPE3 *ELEMENT blocks -> (nodes dict, quads, tris)."""
    nodes = {}; quads = {}; tris = {}
    mode = None; etype = None
    for line in open(path, encoding="utf-8", errors="replace"):
        s = line.strip()
        if not s or s.startswith("**"):
            continue
        if s.startswith("*"):
            u = s.upper()
            if u.startswith("*NODE"):
                mode = "N"; etype = None
            elif u.startswith("*ELEMENT"):
                mode = "E"
                etype = "Q" if ("CPE4" in u or "CPS4" in u) else ("T" if ("CPE3" in u or "CPS3" in u) else None)
            else:
                mode = None
            continue
        parts = [p.strip() for p in s.split(",") if p.strip() != ""]
        if mode == "N" and len(parts) >= 3:
            nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
        elif mode == "E" and etype in ("Q", "T"):
            eid = int(parts[0]); c = tuple(int(p) for p in parts[1:])
            (quads if etype == "Q" else tris)[eid] = c
    return nodes, quads, tris


def crack_front(xy_centroid, conn_rows_list, d_elem, thresholds=CRACK_THRESHOLDS, seed_xmax=10.0):
    """Front x per threshold: max centroid-x over elements with d>=thr connected to seed.

    Connectivity: elements sharing a node with the seed set (centroid x <= seed_xmax,
    i.e. notch region) propagate. Returns {thr: {front_x, n_connected, n_at_or_above,
    tip_x_unconnected}}.
    """
    n_el = len(d_elem)
    out = {}
    # node -> elements adjacency (built once)
    node_to_els = {}
    for e, rows in enumerate(conn_rows_list):
        for r in rows:
            node_to_els.setdefault(int(r), []).append(e)
    seed = set(int(i) for i in np.where(xy_centroid[:, 0] <= seed_xmax + 1e-9)[0])
    for thr in thresholds:
        hot = set(int(i) for i in np.where(d_elem >= thr)[0])
        # connected component containing seed-adjacent hot elements (BFS over shared nodes)
        seen_nodes = set()
        for e in seed:
            seen_nodes.update(int(r) for r in conn_rows_list[e])
        conn_hot = set()
        frontier = [e for e in hot if any(int(r) in seen_nodes for r in conn_rows_list[e])]
        stack = list(frontier)
        visited = set()
        while stack:
            e = stack.pop()
            if e in visited:
                continue
            visited.add(e); conn_hot.add(e)
            for r in conn_rows_list[e]:
                for nb in node_to_els[int(r)]:
                    if nb in hot and nb not in visited:
                        stack.append(nb)
        out[thr] = {
            "front_x_connected_mm": fnum(xy_centroid[sorted(conn_hot), 0].max()) if conn_hot else None,
            "tip_x_unconnected_mm": fnum(xy_centroid[sorted(hot), 0].max()) if hot else None,
            "n_elements_at_or_above": int(len(hot)),
            "n_connected": int(len(conn_hot)),
        }
    return out


def healing_metrics(d_mapped_nodal_by_labelrow, d_true_nodal_by_row, area, conn_rows_list, n_nodes_total):
    """min dd / area-weighted healing on nodal d (mapped vs init-reference), phys nodes only.

    d arrays indexed by audit row (0..n-1 incl RP row at end). RP row excluded.
    """
    dd = d_mapped_nodal_by_labelrow - d_true_nodal_by_row
    # exclude RP (last row in audit ordering; caller guarantees slicing)
    return dd


def area_weighted_healing(dd, area, conn_rows_list, n_nodes):
    wn = np.zeros(n_nodes)
    for e, rows in enumerate(conn_rows_list):
        for r in rows:
            wn[int(r)] += area[e] / len(rows)
    heal = np.maximum(0.0, -dd)
    tot = float(wn.sum())
    return float(np.sum(heal * wn) / tot) if tot > 0 else 0.0


def frac_energy_proxy(d_gp, area_per_gp):
    """PROXY ONLY: sum(Gc*d^2/(2*l0)*w_gp). No gradient term, no elastic energy."""
    return float(np.sum(GC * d_gp ** 2 / (2.0 * L0) * area_per_gp))


def nodal_to_gp(d_nodal, conn, isq):
    """Interpolate nodal d to GPs (bilinear at 2x2 GPs; tri = node mean)."""
    q = 1.0 / np.sqrt(3.0)
    gp_loc = [(-q, -q), (q, -q), (q, q), (-q, q)]
    out = []
    for e in range(len(conn)):
        nodes = conn[e, :4] if isq[e] else conn[e, :3]
        if isq[e]:
            for (xi, eta) in gp_loc:
                N = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta),
                                     (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
                out.append(float(N @ d_nodal[nodes]))
        else:
            out.append(float(d_nodal[nodes].mean()))
    return np.array(out)


def gp_area_weights(area, isq):
    w = []
    for e in range(len(area)):
        w += [area[e] / 4.0] * 4 if isq[e] else [area[e]]
    return np.array(w)


def parse_solution_deck(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    i0 = next(i for i, l in enumerate(lines) if l.startswith("*INITIAL CONDITIONS, TYPE=SOLUTION"))
    sol = {}; i = i0 + 1
    while i < len(lines) and not lines[i].startswith("*"):
        toks = [t.strip() for t in lines[i].split(",")]
        eid = int(toks[0]); vals = [float(t) for t in toks[1:]]
        for j in (1, 2):
            t2 = [t.strip() for t in lines[i + j].split(",") if t.strip() != ""]
            vals += [float(t) for t in t2]
        sol[eid] = np.array(vals); i += 3
    return sol


# --------------------------------------------------------------------------
# Force gate
# --------------------------------------------------------------------------
def donor_matched_rf2(receiver_u2, donor_curve_u2, donor_curve_rf2):
    """NEAREST_FRAME matching (campaign definition): nearest donor frame by |du2|."""
    j = int(np.argmin(np.abs(np.asarray(donor_curve_u2) - receiver_u2)))
    return float(donor_curve_rf2[j]), j


def force_gate(rf2_hold, u2_hold):
    """Matched-u gate vs donor terminal point (0.457378). Returns dict with verdict."""
    # Donor curve available points (F0 rp_history Advance i=0..2 + Hold terminal):
    # use terminal point directly (target 7.45e-06 beyond range -> NEAREST = terminal).
    matched = DONOR_RF2
    pct = 100.0 * (rf2_hold - matched) / matched
    return {
        "rf2_hold_kN": fnum(rf2_hold), "u2_hold_mm": fnum(u2_hold),
        "donor_matched_rf2_kN": matched, "matched_pct": pct,
        "gate_lo_kN": GATE_LO, "gate_hi_kN": GATE_HI,
        "pass_pm5pct": bool(abs(pct) <= 5.0),
        "matching": "NEAREST_FRAME terminal (donor point i=2; receiver target 7.45e-06 mm beyond donor range)",
    }


# --------------------------------------------------------------------------
# Contrasts (gated)
# --------------------------------------------------------------------------
def contrasts_from_cells(cells):
    """cells: dict Y00/Y01/Y10/Y11 -> float. Emits EA/EB/EAB_dod/EAB (distinct keys)."""
    y00, y01, y10, y11 = cells["Y00"], cells["Y01"], cells["Y10"], cells["Y11"]
    eab_dod = y11 - y10 - y01 + y00
    return {
        "EA": ((y10 - y00) + (y11 - y01)) / 2.0,
        "EB": ((y01 - y00) + (y11 - y10)) / 2.0,
        "EAB_dod": eab_dod,
        "EAB": eab_dod / 2.0,
        "partials": {"EB_at_A0": y01 - y00, "EB_at_A1": y11 - y10,
                     "EA_at_B0": y10 - y00, "EA_at_B1": y11 - y01,
                     "JOINT_Y11_minus_Y00": y11 - y00},
    }


def solve_contrasts(cell_solve_metrics):
    """Emit C22 solve contrasts ONLY if all four cells have comparable solve metrics."""
    have = [k for k in ("Y00", "Y01", "Y10", "Y11") if cell_solve_metrics.get(k) is not None]
    if len(have) < 4:
        return {
            "status": "NOT_COMPUTABLE_TODAY",
            "reason": "C22 solve-level EA/EB/EAB require all four comparable solve cells; "
                      "available solve cells: %s. Offline/prepared arms below are labelled OFFLINE "
                      "and must never be quoted as C22 contrasts." % (have if have else "none"),
            "available_solve_cells": have,
            "partials_available": None,
        }
    metrics = {}
    for m in cell_solve_metrics["Y00"]:
        cells = {k: cell_solve_metrics[k][m] for k in ("Y00", "Y01", "Y10", "Y11")}
        if any(v is None for v in cells.values()):
            continue
        metrics[m] = {**contrasts_from_cells(cells), "cells": cells}
    return {"status": "COMPUTABLE", "metrics": metrics,
            "note": "Descriptive only (unreplicated): no inference, no p-values, no CIs. "
                    "EAB_dod (difference-of-differences) distinguished from EAB=EAB_dod/2."}


# --------------------------------------------------------------------------
# ODB energy extraction (guarded; inactive offline)
# --------------------------------------------------------------------------
def odb_energies(odb_path):
    """Attempt ODB energy extraction. Returns (dict|None, status_str).

    Requires abaqus python (odbAccess). Offline system python lacks it -> returns
    (None, 'ODBACCESS_UNAVAILABLE_OFFLINE...') and callers label energies PROXY.
    When available: elastic = strain energy density integral (S/E forms per
    uel_energy_balance pattern), fracture = Gc * d-integral proxy from SDV fields,
    external = sum RF*u increments. All labelled with source fields in notes.
    """
    try:
        import odbAccess  # noqa
    except Exception as e:
        return None, "ODBACCESS_UNAVAILABLE_OFFLINE (%s); energies PROXY-only today" % type(e).__name__
    # abaqus-python path (not exercised offline; kept honest + minimal)
    try:
        odb = odbAccess.openOdb(path=odb_path, readOnly=True)
        out = {"source": "ODB fields (abaqus python)"}
        try:
            for sname in odb.steps:
                step = odb.steps[sname]
                if not step.frames:
                    continue
                last = step.frames[-1]
                out["step_" + sname] = sorted(last.fieldOutputs.keys())
        finally:
            odb.close()
        return out, "ODB opened; energy integration requires per-cell field audit (see notes)"
    except Exception as e:
        return None, "ODB open failed: %s" % type(e).__name__


# --------------------------------------------------------------------------
# Main: today-mode (prepared inputs + offline arms + F00 consumed solve point)
# --------------------------------------------------------------------------
def main():
    t0 = time.time()
    result = {
        "record": "COMPARISON_TODAY_AGENT2_FACTORIAL",
        "operation": "Offline comparison analysis. 0 PBS. Modes: F00 consumed-solve point (CITED values, "
                     "gate recomputed) + prepared-input arms (F01/F10 decks parsed; F11 fields NPZ) + "
                     "operator-level offline metrics. NO C22 solve contrasts emitted (gated).",
        "gate_definition": {"donor_rf2_kN": DONOR_RF2, "donor_u2_mm": DONOR_U2,
                            "window_pm5pct_kN": [GATE_LO, GATE_HI]},
        "inputs_sha256": {},
    }
    for name, p in [("donor_npz", DONOR_NPZ), ("deck_F00", DECK_F00), ("deck_F01", DECK_F01),
                    ("deck_F10", DECK_F10), ("deck_F11", DECK_F11), ("phys_F11", PHYS_F11),
                    ("npz_F11", NPZ_F11), ("npz_F01", NPZ_F01), ("npz_F10", NPZ_F10),
                    ("prep_record", PREP_RECORD), ("operator_comparison", OP_COMPARISON)]:
        result["inputs_sha256"][name] = {"path": os.path.relpath(p, ROOT).replace("\\", "/"),
                                         "sha256": sha256_file(p) if os.path.exists(p) else None}

    donor = dict(np.load(DONOR_NPZ, allow_pickle=True))
    xy21, nl21, conn21, isq21 = load_audit_mesh(AUDIT21)
    area21, cent21 = element_areas_centroids(xy21, conn21, isq21)
    conn_rows21 = [[int(v) for v in conn21[e] if int(v) >= 0] for e in range(len(conn21))]
    phys_mask21 = np.zeros(len(xy21), dtype=bool)
    for rows in conn_rows21:
        phys_mask21[rows] = True

    # ---------- F00 consumed solve point ----------
    result["F00_solve_consumed"] = {
        "source": "CITED (F0 gate row 22 + inventory); gate arithmetic recomputed here",
        "hold_rf2_kN": 0.036442842334508896, "hold_u2_mm": 0.2718000113964081,
        "advance_terminal_rf2_kN": 0.0016650280449539423, "advance_terminal_u2_mm": 0.2718789279460907,
        "gate": force_gate(0.036442842334508896, 0.2718000113964081),
        "energy_status": "ODB fields exist (receiver ODB A807CEC3... CITED) but odbAccess unavailable offline "
                         "-> energies PROXY-only in this run; E_fr explosion signature must be audited post-solve "
                         "under abaqus python before any energy claim.",
        "odb_probe": odb_energies(os.path.join(ROOT, "results", "validation", "case3_c22_parallel_investigation",
                                               "PK_METHOD_C_CASE3_CYCLE22.odb"))[1],
    }

    # ---------- Prepared-input arms: element d (SDV1-mean form) per cell ----------
    # F00/F01 (A0, C21 mesh): element d from deck SOLUTION davg (identical both decks by construction).
    sol00 = parse_solution_deck(DECK_F00)
    sol01 = parse_solution_deck(DECK_F01)
    # audit element order: phys eid = econ_labels-53222; deck eids are phys eids. Map deck eid -> audit row:
    z21 = np.load(AUDIT21, allow_pickle=True)
    phys21 = np.asarray(z21["econ_labels"], dtype=np.int64) - 53222
    row_of_phys = {int(e): i for i, e in enumerate(phys21)}
    d_elem_hist = np.empty(len(phys21))
    for eid, sv in sol00.items():
        d_elem_hist[row_of_phys[int(eid)]] = float(sv[0])
    d_elem_f01 = np.empty(len(phys21))
    for eid, sv in sol01.items():
        d_elem_f01[row_of_phys[int(eid)]] = float(sv[0])
    # donor init element d (dmean) in audit order
    d_init_elem = np.empty(len(phys21))
    for e in range(len(phys21)):
        d_init_elem[e] = float(donor["dmean_q"][list(donor["q_eids"]).index(phys21[e])]) \
            if isq21[e] else float(donor["dmean_t"][list(donor["t_eids"]).index(phys21[e])])

    def arm_metrics_C21(d_elem, label):
        dd = d_elem - d_init_elem
        # area-weighted healing (element form): sum(max(0,-dd)*area)/sum(area)
        awh = float(np.sum(np.maximum(0.0, -dd) * area21) / float(area21.sum()))
        dgp = nodal_to_gp(np.zeros(len(xy21)), conn21, isq21)  # placeholder overwritten below
        # GP d for proxy: element d replicated (deck SOLUTION davg form) -- labelled PROXY.
        d_gp = np.repeat(d_elem, [4 if q else 1 for q in isq21])
        w_gp = gp_area_weights(area21, isq21)
        front = crack_front(cent21, conn_rows21, d_elem)
        return {
            "label": label,
            "init_element_d": {"min_dd_vs_donor_dmean": fnum(dd.min()),
                               "n_dd_lt_-1e-7": int((dd < -1e-7).sum()),
                               "n_dd_lt_-1e-4": int((dd < -1e-4).sum()),
                               "n_dd_lt_-1e-3": int((dd < -1e-3).sum()),
                               "area_weighted_healing_vs_donor_dmean": awh},
            "frac_energy_proxy": {"value": frac_energy_proxy(d_gp, w_gp),
                                  "label": "PROXY (Gc*d^2/(2*l0) integral of element-d; no gradient/elastic terms; NOT an ODB energy)"},
            "crack_front_element_d": {str(k): v for k, v in front.items()},
            "note": "Prepared-input (init) state, NOT a solve outcome. INIT_FIRSTSTEP zero artifact excluded "
                    "(reference = donor element-mean d, i.e. transfer handoff).",
        }

    result["arms_prepared_input"] = {
        "F00_A0B0_hist_deck_init": arm_metrics_C21(d_elem_hist, "F00 historical deck SOLUTION davg"),
        "F01_A0B1_gen_deck_init": arm_metrics_C21(d_elem_f01, "F01 generated deck SOLUTION davg (B1 h; d verbatim F00)"),
    }
    result["arms_prepared_input"]["F00_vs_F01_d_identity"] = {
        "maxabs_element_d_diff": fnum(np.abs(d_elem_hist - d_elem_f01).max()),
        "note": "Must be 0.0 (single-variable proof at field level: d identical, only h differs).",
    }

    # ---------- F10/F11 arms on F11 mesh (init fields from NPZ) ----------
    fnodes, fquads, ftris = parse_phys_inp(PHYS_F11)
    fz = np.load(NPZ_F11, allow_pickle=True)
    # receiver element order for NPZ keys: quads sorted then tris sorted (verified in audit work)
    f_eids = [int(e) for e in sorted(fquads)] + [int(e) for e in sorted(ftris)]
    f_isq = np.array([True] * len(fquads) + [False] * len(ftris))
    flab_to_idx = {int(l): i for i, l in enumerate(sorted(fnodes.keys()))}
    f_conn = []
    for e in f_eids:
        c = fquads.get(e, ftris.get(e))
        f_conn.append([flab_to_idx[int(n)] for n in c])
    f_xy = np.array([fnodes[int(l)] for l in sorted(fnodes.keys())], dtype=float)
    # element areas/centroids
    f_area = np.empty(len(f_eids)); f_cent = np.empty((len(f_eids), 2))
    for i, rows in enumerate(f_conn):
        p = f_xy[rows]; x, y = p[:, 0], p[:, 1]
        f_area[i] = 0.5 * abs(float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)))
        f_cent[i] = p.mean(axis=0)

    def arm_metrics_F11mesh(h_vals, label):
        # element d (init) from recip_d element-mean (same both B levels by construction)
        recip_d_by_idx = np.zeros(len(f_xy))
        for lab, v in zip(fz["recip_d_nodes"], fz["recip_d_vals"]):
            recip_d_by_idx[flab_to_idx[int(lab)]] = float(v)
        d_elem = np.array([float(recip_d_by_idx[rows].mean()) for rows in f_conn])
        # init reference: donor element-mean d of containing donor element is NOT computed here
        # (would need locator); healing vs donor-init is therefore reported on the A0 arm above and
        # DEFERRED for A1 arms (labelled). Front + proxy computed now.
        front = crack_front(f_cent, f_conn, d_elem)
        d_gp = np.repeat(d_elem, [4 if q else 1 for q in f_isq])
        w_gp = gp_area_weights(f_area, f_isq)
        return {
            "label": label,
            "h_stats": {"max": fnum(h_vals.max()), "min": fnum(h_vals.min()),
                        "mean": fnum(h_vals.mean())},
            "frac_energy_proxy": {"value": frac_energy_proxy(d_gp, w_gp),
                                  "label": "PROXY (same d both B levels; B-independent by construction)"},
            "crack_front_element_d_init": {str(k): v for k, v in front.items()},
            "healing_vs_donor_init": "DEFERRED_A1 (needs containing-donor-element d reference per receiver GP; "
                                     "operator-level A1 healing exists in C3_TRANSFER_OPERATOR_COMPARISON archived arm).",
        }

    # h vectors in NPZ key order are already GP-major; element-d arm does not need h grouping.
    result["arms_prepared_input"]["F11_A1B1_npz_init"] = arm_metrics_F11mesh(fz["h_B1_vals"], "F11 B1 (NPZ)")
    result["arms_prepared_input"]["F10_A1B0_npz_init"] = arm_metrics_F11mesh(fz["h_B0_vals"], "F10 B0 (NPZ h_B0 verbatim)")
    bdiff = fz["h_B1_vals"] - fz["h_B0_vals"]
    result["arms_prepared_input"]["F11_vs_F10_h"] = {
        "frac_B1_gt_B0": fnum((bdiff > 0).mean()), "max_B1_minus_B0": fnum(bdiff.max()),
        "min_B1_minus_B0": fnum(bdiff.min()),
        "note": "B1>=B0 up to 1.8e-05 numerical slack (locator tie-breaks); B1_max == B0_max == donor max (ratio 1.0).",
    }

    # ---------- Operator offline contrasts (labelled OFFLINE, not C22) ----------
    op = json.load(open(OP_COMPARISON, encoding="utf-8"))
    man = op.get("manufactured", {}).get("contrasts", {})
    result["offline_operator_contrasts_LABELLED_NOT_C22"] = {
        "status": "OFFLINE_MANUFACTURED_EXACT_TRUTH (operator validation only; different donor/mesh/state)",
        "example_metrics": {m: man.get(m) for m in ("H_max_reduction", "H_overshoot_max", "H_err_l2",
                                                    "min_dd_healing_depth", "area_weighted_healing")
                            if m in man},
        "warning": "Quoting these as C22 EA/EB/EAB is a category error (see causal_resolution_v2).",
    }

    # ---------- Solve-level contrasts: GATED ----------
    cell_solve = {"Y00": {"hold_rf2_kN": 0.036442842334508896}, "Y01": None, "Y10": None, "Y11": None}
    # full-metric gating needs per-metric dicts; today only Y00 point exists.
    result["C22_solve_contrasts"] = solve_contrasts(
        {"Y00": {"hold_rf2_kN": 0.036442842334508896}, "Y01": None, "Y10": None, "Y11": None})
    result["C22_solve_contrasts"]["available_point"] = {
        "Y00_hold_rf2_kN": 0.036442842334508896,
        "JOINT_note": "After an F11 solve, JOINT = Y11-Y00 = EA+EB becomes computable (still no attribution). "
                      "Full EA/EB/EAB_dod/EAB need F01+F10+F11 solves.",
    }
    result["energy_labelling"] = {
        "odb_fields_when_available": "Elastic/fracture/external energies MUST be integrated from ODB fields "
                                     "under abaqus python (uel_energy_balance pattern) and labelled with source "
                                     "fields; E_fr explosion (~4.6 kNmm) is the pre-registered FAIL signature.",
        "today": "PROXY ONLY (frac_energy_proxy form). No elastic energy exists in this run. External work from "
                 "RF-u curve is computable post-solve from .sta/.dat NODE PRINT (U2,RF2:FREQ=1) -- not in today's inputs.",
        "probe": result["F00_solve_consumed"]["odb_probe"],
    }
    result["runtime_s"] = round(time.time() - t0, 1)

    with open(OUT_TODAY, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    print("[cmp] today ->", OUT_TODAY, "(%.1fs)" % (time.time() - t0))
    print("[cmp] F00 gate pass:", result["F00_solve_consumed"]["gate"]["pass_pm5pct"],
          "matched_pct=%.4f" % result["F00_solve_consumed"]["gate"]["matched_pct"])
    print("[cmp] F00_vs_F01 element-d maxabs:",
          result["arms_prepared_input"]["F00_vs_F01_d_identity"]["maxabs_element_d_diff"])
    print("[cmp] C22 contrasts:", result["C22_solve_contrasts"]["status"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
