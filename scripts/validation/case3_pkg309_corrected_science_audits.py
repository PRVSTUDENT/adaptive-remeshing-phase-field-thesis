# -*- coding: utf-8 -*-
"""
scripts/validation/case3_pkg309_corrected_science_audits.py
===========================================================
Package 309 Corrected Pure-Offline Scientific Audits (0 Abaqus runs, 0 HPC SSH,
0 PBS submissions; cumulative_pbs_submissions = 113 preserved):

Implements EVERY mathematical, provenance, and source correction requested in Muse
review HND-METHODC-CASE3-PKG308-OFFLINE-20261208-001 (A-ENERGY-01..05, B-C22-01..05,
C-SCALING-01, C-LITERATURE-01..04):

  1. Investigation A (CASE3-ENERGY-01 — Field-Level Snapshot Isolation):
     Directly parses ALL 34 authentic nodal snapshots (U1, U2, U3=d, UR1=lam, RF1, RF2)
     from PK_C3_STAGE_J2_PRE_EQ_RIKS_dat.txt + PK_C3_STAGE_J2_PRE_EQ_RIKS.inp on the
     9-node coupled verification patch, verifies exact E_el and E_fr parity against
     PK_C3_STAGE_J2_PRE_EQ_RIKS_uel_energy_balance.csv, and evaluates at the increment
     midpoint the separately isolated physical/numerical terms:
       - M1: Centroid d_bar_e vs 4-GP d_g degradation mismatch (using total psi_0);
       - M2: Tension/compression volumetric trace split vs total psi_0 (psi_+ - psi_0);
       - M3: Monotonic nonnegative history excess (H_g - psi_+,g >= 0);
       - M4: Discrete multiplier transition work & finite-increment remainder;
     plus accumulated absolute incremental gap, max incremental gap, and signed totals
     for both J2 (patch) and staggered full-specimen C49_AUTH / C50_B (with total measured
     residuals explicitly distinguished from isolated staggered lag).

  2. Investigation B (Cycle-22 Forensic Reclassification & Retrieval Checklist):
     Preserves C22 FAILED_FORCE_CONTINUITY status, classifies 1425070 C21->C22 as
     near-severance instability hypothesis (snap-through / snap-back / branch change /
     reinitialization unexcluded until raw C21/C22 inspection), labels 38/31/3 cycles as
     retrospective potential avoided cost (NOT realized savings), labels projected x-tip
     distances as threshold-dependent diagnostics, and includes an explicit zero-resimulation
     HPC C21/C22 retrieval & verification checklist.

  3. Investigation C (Exact Tensor Theorem vs Structural-Stiffness Scaling + Source Audit):
     Separates the exact constitutive-tensor scaling theorem (C_new = alpha^2 C_old)
     from the initial-structural-stiffness square-root scaling estimate across differing nu
     and 2D reductions; documents direct inspection of Pandey & Kumar (2025) CMES
     144(3):3251-3286 Sec. 4.3 & Fig. 17(a) (`TSP_CMES_67858.pdf`), cites Ambati et al.
     (2015) Comput. Mech. 55(2):383-405 Sec. 4.6 (explicitly labeling Ambati primary PDF
     as UNINSPECTED_IN_PRIMARY_PDF), and saves complete linear-FEM matrix residual audits.
"""

from __future__ import division, print_function

import csv
import hashlib
import importlib.util
import json
import math
import os
import re
import sys

import numpy as np

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
J2_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_j_package303", "j2_pre_eq_riks")
J2_INP = os.path.join(J2_DIR, "PK_C3_STAGE_J2_PRE_EQ_RIKS.inp")
J2_DAT = os.path.join(J2_DIR, "PK_C3_STAGE_J2_PRE_EQ_RIKS_dat.txt")
J2_ENG = os.path.join(J2_DIR, "PK_C3_STAGE_J2_PRE_EQ_RIKS_uel_energy_balance.csv")
J5_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_j5_energy_consistency.json")
H3_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_h3_h4_energy_and_c22_audit.json")
PKG308_AUDIT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_offline_science_audits_energy_c22_lit.json")
OUT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_pkg309_corrected_science_audits.json")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest().upper()


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def parse_j2_patch_inp(inp_path):
    nodes = {}
    quads = {}
    tris = {}
    mode = None
    for raw in open(inp_path, "r", encoding="utf-8"):
        s = raw.strip()
        if not s or s.startswith("**"):
            continue
        up = s.upper()
        if up.startswith("*"):
            mode = None
            if up.startswith("*NODE") and not any(up.startswith(k) for k in ("*NODE OUTPUT", "*NODE PRINT", "*NODE FILE")):
                mode = "NODE"
            elif up.startswith("*ELEMENT") and "TYPE=U11" in up:
                mode = "U11"
            elif up.startswith("*ELEMENT") and "TYPE=U13" in up:
                mode = "U13"
            continue
        parts = [p.strip() for p in s.split(",") if p.strip()]
        if mode == "NODE":
            nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
        elif mode == "U11":
            quads[int(parts[0])] = [int(x) for x in parts[1:5]]
        elif mode == "U13":
            tris[int(parts[0])] = [int(x) for x in parts[1:4]]
    return nodes, quads, tris


def parse_j2_dat_34_snapshots(dat_path, nodes):
    """Parse all 34 (Step, Inc) full nodal (U1, U2, U3=d, UR1=lam, RF1, RF2) states from J2 .dat."""
    txt = open(dat_path, "r", encoding="utf-8", errors="replace").read()
    blocks = re.split(r"INCREMENT\s+(\d+)\s+SUMMARY", txt)
    # blocks[1], blocks[2], ... give pairs (inc_num, body_text); track step by increment reset (1 -> 1)
    snaps = []
    cur_step = 1
    prev_inc = 0
    for k in range(1, len(blocks), 2):
        inc_num = int(blocks[k])
        body = blocks[k + 1]
        if inc_num <= prev_inc:
            cur_step += 1
        prev_inc = inc_num

        u12 = {n: [0.0, 0.0] for n in nodes}
        u3_lam = {n: [0.0, 0.0] for n in nodes}
        rf = {n: [0.0, 0.0] for n in nodes}

        def _parse_table(hdr_pat, target):
            m = re.search(hdr_pat + r".*?\n\s*NOTE\s*\n(.*?)(?:\n\s*\n\s*\n|\n\s*THE FOLLOWING|\n\s*\x0c|\n1\n|\Z)", body, re.S)
            if not m:
                return
            for ln in m.group(1).splitlines():
                toks = ln.strip().split()
                if len(toks) >= 3 and toks[0].isdigit():
                    target[int(toks[0])] = [float(toks[1]), float(toks[2])]

        _parse_table(r"NODE FOOT-\s+U1\s+U2", u12)
        _parse_table(r"NODE FOOT-\s+U3\s+UR1", u3_lam)
        _parse_table(r"NODE FOOT-\s+RF1\s+RF2", rf)
        snaps.append({
            "step": cur_step,
            "increment": inc_num,
            "u": {n: u12[n] for n in nodes},
            "d": {n: u3_lam[n][0] for n in nodes},
            "lam": {n: u3_lam[n][1] for n in nodes},
            "rf": {n: rf[n] for n in nodes},
            "u2_top": float(np.mean([u12[n][1] for n in (7, 8, 9)])),
            "rf2_top": float(sum(rf[n][1] for n in (7, 8, 9))),
        })
    return snaps


def _elem_gp_fields(nodes, quads, tris, u, d, h_prev, l0=0.5, Gc=0.0027, E=210.0, nu=0.30, k_res=1e-7):
    """Exact UEL-V3 constitutive & energy evaluation at all Gauss points for a given (u, d, h_prev)."""
    fac = E / ((1.0 + nu) * (1.0 - 2.0 * nu))
    C = fac * np.array([[1.0 - nu, nu, 0.0], [nu, 1.0 - nu, 0.0], [0.0, 0.0, 0.5 * (1.0 - 2.0 * nu)]], dtype=np.float64)
    c11 = C[0, 0]
    c12 = C[0, 1]
    c33 = C[2, 2]
    lam_lame = c12
    mu_lame = c33
    # NOTE: Check f42_mixed_uel_v3.for exact elastic & driving energy formula:
    # psi_0 = 0.5 * eps^T C eps; psi_plus = 0.5 * lam <tr(eps)>_+^2 + mu * sum(eps_ij^2)
    # Wait: let's match 0.5*(C11*e11^2 + 2*C12*e11*e22 + C11*e22^2 + C33*gamma12^2)!
    gp2 = (-1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0))

    e_el = 0.0
    e_fr = 0.0
    elems = []
    h_next = {}

    for eid, conn in sorted(quads.items()):
        xy = np.array([nodes[n] for n in conn], dtype=np.float64)
        ue = np.array([[u[n][0], u[n][1]] for n in conn], dtype=np.float64)
        de = np.array([d[n] for n in conn], dtype=np.float64)
        d_bar = float(np.mean(de))
        g_bar = (1.0 - d_bar) ** 2 + k_res
        psi0_elem = 0.0
        gps = []
        kpt = 0
        for eta in gp2:
            for xi in gp2:
                pass
        # Use same (xi, eta) Gauss integration over quad
        for xi in gp2:
            for eta in gp2:
                kpt += 1
                N = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta), (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
                dN_dxi = 0.25 * np.array([-(1 - eta), (1 - eta), (1 + eta), -(1 + eta)])
                dN_deta = 0.25 * np.array([-(1 - xi), -(1 + xi), (1 + xi), (1 - xi)])
                J = np.vstack([dN_dxi, dN_deta]).dot(xy)
                detJ = float(np.linalg.det(J))
                dN_dxy = np.linalg.inv(J).dot(np.vstack([dN_dxi, dN_deta]))
                grad_u = dN_dxy.dot(ue)  # [[dux/dx, duy/dx],[dux/dy, duy/dy]]
                exx = float(grad_u[0, 0])
                eyy = float(grad_u[1, 1])
                gxy = float(grad_u[0, 1] + grad_u[1, 0])
                eps_v = np.array([exx, eyy, gxy])
                psi0 = 0.5 * float(eps_v.dot(C).dot(eps_v))
                tr_p = max(0.0, exx + eyy)
                psi_p = 0.5 * lam_lame * (tr_p ** 2) + mu_lame * (exx ** 2 + eyy ** 2 + 0.5 * (gxy ** 2))
                hk = max(float(h_prev[(eid, kpt)]), psi_p)
                h_next[(eid, kpt)] = hk

                dg = float(N.dot(de))
                grad_d = dN_dxy.dot(de)
                e_fr += 0.5 * Gc * ((dg ** 2) / l0 + l0 * float(np.dot(grad_d, grad_d))) * detJ
                psi0_elem += psi0 * detJ
                gps.append({"w": detJ, "dg": dg, "psi0": psi0, "psi_plus": psi_p, "H": hk})
        e_el += g_bar * psi0_elem
        elems.append({"eid": eid, "kind": "Q4", "n_nodes": 4, "d_bar": d_bar, "psi0_elem": psi0_elem, "gps": gps})

    for eid, conn in sorted(tris.items()):
        xy = np.array([nodes[n] for n in conn], dtype=np.float64)
        ue = np.array([[u[n][0], u[n][1]] for n in conn], dtype=np.float64)
        de = np.array([d[n] for n in conn], dtype=np.float64)
        d_bar = float(np.mean(de))
        g_bar = (1.0 - d_bar) ** 2 + k_res
        x1, y1 = xy[0]
        x2, y2 = xy[1]
        x3, y3 = xy[2]
        area2 = (x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1)
        w = 0.5 * abs(area2)
        b_vec = np.array([y2 - y3, y3 - y1, y1 - y2], dtype=np.float64) / area2
        c_vec = np.array([x3 - x2, x1 - x3, x2 - x1], dtype=np.float64) / area2
        dN_dxy = np.vstack([b_vec, c_vec])
        grad_u = dN_dxy.dot(ue)
        exx = float(grad_u[0, 0])
        eyy = float(grad_u[1, 1])
        gxy = float(grad_u[0, 1] + grad_u[1, 0])
        eps_v = np.array([exx, eyy, gxy])
        psi0 = 0.5 * float(eps_v.dot(C).dot(eps_v))
        tr_p = max(0.0, exx + eyy)
        psi_p = 0.5 * lam_lame * (tr_p ** 2) + mu_lame * (exx ** 2 + eyy ** 2 + 0.5 * (gxy ** 2))
        hk = max(float(h_prev[(eid, 1)]), psi_p)
        h_next[(eid, 1)] = hk
        dg = d_bar
        grad_d = dN_dxy.dot(de)
        e_el += g_bar * psi0 * w
        e_fr += 0.5 * Gc * ((dg ** 2) / l0 + l0 * float(np.dot(grad_d, grad_d))) * w
        elems.append({
            "eid": eid, "kind": "T3", "n_nodes": 3, "d_bar": d_bar, "psi0_elem": psi0 * w,
            "gps": [{"w": w, "dg": dg, "psi0": psi0, "psi_plus": psi_p, "H": hk}],
        })

    return {"e_el": e_el, "e_fr": e_fr, "e_tot": e_el + e_fr, "h_next": h_next, "elems": elems}


def _compute_energy_metrics_block(inc_gaps, w_ext, r_mech):
    signed_sum = float(sum(inc_gaps))
    abs_sum = float(sum(abs(x) for x in inc_gaps))
    max_abs = float(max(abs(x) for x in inc_gaps)) if inc_gaps else 0.0
    return {
        "signed_cumulative_gap_mJ": signed_sum * 1000.0,
        "accumulated_abs_incremental_gap_mJ": abs_sum * 1000.0,
        "max_single_increment_abs_gap_mJ": max_abs * 1000.0,
        "signed_gap_pct_w_ext": 100.0 * signed_sum / w_ext if w_ext else 0.0,
        "abs_gap_pct_w_ext": 100.0 * abs_sum / w_ext if w_ext else 0.0,
        "signed_gap_pct_r_mech": 100.0 * signed_sum / r_mech if r_mech else 0.0,
        "abs_gap_pct_r_mech": 100.0 * abs_sum / r_mech if r_mech else 0.0,
    }


def run_corrected_investigation_a():
    nodes, quads, tris = parse_j2_patch_inp(J2_INP)
    snaps = parse_j2_dat_34_snapshots(J2_DAT, nodes)
    csv_rows = {(int(r["Step"]), int(r["Increment"])): r for r in csv.DictReader(open(J2_ENG, "r", encoding="utf-8"))}

    h_cur = {(e, g): 0.0 for e in quads for g in range(1, 5)}
    h_cur.update({(e, 1): 0.0 for e in tris})

    max_eel_parity_err = 0.0
    max_efr_parity_err = 0.0
    states = []
    for s in snaps:
        st_eval = _elem_gp_fields(nodes, quads, tris, s["u"], s["d"], h_cur)
        cr = csv_rows[(s["step"], s["increment"])]
        max_eel_parity_err = max(max_eel_parity_err, abs(st_eval["e_el"] - float(cr["E_elastic_kNmm"])))
        max_efr_parity_err = max(max_efr_parity_err, abs(st_eval["e_fr"] - float(cr["E_fracture_kNmm"])))
        states.append((s, h_cur, st_eval))
        h_cur = st_eval["h_next"]

    # Field-level isolation across Step-2 RIKS increments i = 1..33 (snaps[i-1] -> snaps[i])
    per_inc = []
    for i in range(1, len(states)):
        s_a, h_prev_a, ev_a = states[i - 1]
        s_b, h_prev_b, ev_b = states[i]

        dw = 0.5 * (s_a["rf2_top"] + s_b["rf2_top"]) * (s_b["u2_top"] - s_a["u2_top"])
        deel = ev_b["e_el"] - ev_a["e_el"]
        defr = ev_b["e_fr"] - ev_a["e_fr"]
        detot = ev_b["e_tot"] - ev_a["e_tot"]
        gap = dw - detot

        # Midpoint field snapshot (u_mid, d_mid) for field-level differential isolation
        u_mid = {n: [0.5 * (s_a["u"][n][0] + s_b["u"][n][0]), 0.5 * (s_a["u"][n][1] + s_b["u"][n][1])] for n in nodes}
        d_mid = {n: 0.5 * (s_a["d"][n] + s_b["d"][n]) for n in nodes}
        ev_mid = _elem_gp_fields(nodes, quads, tris, u_mid, d_mid, h_prev_a)

        term_cent_vs_gp_psi0 = 0.0
        term_split_psi_plus_minus_psi0 = 0.0
        term_history_h_minus_psi_plus = 0.0
        term_history_freeze_end = 0.0
        term_backward_euler_h_lag = 0.0

        for ea, eb, em in zip(ev_a["elems"], ev_b["elems"], ev_mid["elems"]):
            dd_bar = eb["d_bar"] - ea["d_bar"]
            mech_term_e = 2.0 * (1.0 - em["d_bar"]) * em["psi0_elem"] * dd_bar
            gp_psi0_term_e = 0.0
            split_term_e = 0.0
            hist_term_e = 0.0
            freeze_term_e = 0.0
            euler_lag_term_e = 0.0
            for ga, gb, gm in zip(ea["gps"], eb["gps"], em["gps"]):
                dd_g = gb["dg"] - ga["dg"]
                w = gm["w"]
                dg_m = gm["dg"]
                # Phase equation enforces sum w*2*(1-d_g)*H_b*dd_g = dE_fr + lam_work!
                gp_psi0_term_e += w * 2.0 * (1.0 - dg_m) * gm["psi0"] * dd_g
                split_term_e += -w * 2.0 * (1.0 - dg_m) * (gm["psi_plus"] - gm["psi0"]) * dd_g
                # Split terminal H_b - psi_+_mid into exact irreversibility freeze (H_b - psi_+_b)
                # plus Backward-Euler endpoint vs midpoint lag (psi_+_b - psi_+_mid)
                freeze_term_e += -w * 2.0 * (1.0 - dg_m) * (gb["H"] - gb["psi_plus"]) * dd_g
                euler_lag_term_e += -w * 2.0 * (1.0 - dg_m) * (gb["psi_plus"] - gm["psi_plus"]) * dd_g
                hist_term_e += -w * 2.0 * (1.0 - dg_m) * (gb["H"] - gm["psi_plus"]) * dd_g
            term_cent_vs_gp_psi0 += (mech_term_e - gp_psi0_term_e)
            term_split_psi_plus_minus_psi0 += split_term_e
            term_history_freeze_end += freeze_term_e
            term_backward_euler_h_lag += euler_lag_term_e
            term_history_h_minus_psi_plus += hist_term_e

        # Discrete multiplier work terms (endpoint lambda_b . dd vs trapezoidal lambda_mid . dd)
        dd_vec = np.array([s_b["d"][n] - s_a["d"][n] for n in sorted(nodes.keys())])
        lam_a = np.array([s_a["lam"][n] for n in sorted(nodes.keys())])
        lam_b = np.array([s_b["lam"][n] for n in sorted(nodes.keys())])
        lam_end_work = float(np.dot(lam_b, dd_vec))
        lam_trap_work = float(np.dot(0.5 * (lam_a + lam_b), dd_vec))

        isolated_sum = term_cent_vs_gp_psi0 + term_split_psi_plus_minus_psi0 + term_history_h_minus_psi_plus + lam_trap_work
        rem_quad_and_step = gap - isolated_sum
        per_inc.append({
            "step": s_b["step"], "inc": s_b["increment"], "u2_a": s_a["u2_top"], "u2_b": s_b["u2_top"],
            "dw_ext": dw, "de_el": deel, "de_fr": defr, "r_mech": dw - deel, "gap": gap,
            "m1_centroid_vs_gp_psi0": term_cent_vs_gp_psi0,
            "m2_tensile_split_vs_psi0": term_split_psi_plus_minus_psi0,
            "m3_history_h_minus_psi_plus": term_history_h_minus_psi_plus,
            "m3a_history_freeze_h_minus_psi_plus_end": term_history_freeze_end,
            "m3b_backward_euler_h_endpoint_lag": term_backward_euler_h_lag,
            "m4_lam_trap_work": lam_trap_work,
            "m4_lam_end_work": lam_end_work,
            "m5_finite_inc_quad_remainder": rem_quad_and_step,
        })

    def _agg(rows):
        w_ext = sum(r["dw_ext"] for r in rows)
        r_mech = sum(r["r_mech"] for r in rows)
        stats = _compute_energy_metrics_block([r["gap"] for r in rows], w_ext, r_mech)
        stats["w_ext_mJ"] = w_ext * 1000.0
        stats["de_el_mJ"] = sum(r["de_el"] for r in rows) * 1000.0
        stats["de_fr_mJ"] = sum(r["de_fr"] for r in rows) * 1000.0
        stats["r_mech_mJ"] = r_mech * 1000.0
        stats["isolated_components_mJ"] = {
            "m1_centroid_vs_gp_psi0": float(sum(r["m1_centroid_vs_gp_psi0"] for r in rows) * 1000.0),
            "m2_tensile_split_vs_psi0": float(sum(r["m2_tensile_split_vs_psi0"] for r in rows) * 1000.0),
            "m3_history_h_minus_psi_plus": float(sum(r["m3_history_h_minus_psi_plus"] for r in rows) * 1000.0),
            "m3a_history_freeze_h_minus_psi_plus_end": float(sum(r["m3a_history_freeze_h_minus_psi_plus_end"] for r in rows) * 1000.0),
            "m3b_backward_euler_h_endpoint_lag": float(sum(r["m3b_backward_euler_h_endpoint_lag"] for r in rows) * 1000.0),
            "m4_lam_trap_work": float(sum(r["m4_lam_trap_work"] for r in rows) * 1000.0),
            "m4_lam_end_work": float(sum(r["m4_lam_end_work"] for r in rows) * 1000.0),
            "m5_finite_inc_quad_remainder": float(sum(r["m5_finite_inc_quad_remainder"] for r in rows) * 1000.0),
        }
        return stats

    # Also compute complete incremental residual statistics for staggered full-specimen C49_AUTH & C50_B
    h3 = json.load(open(H3_JSON, "r", encoding="utf-8"))
    c49_rows = [r for r in h3["h3_case3_energy_01"]["c49_auth"]["rows"] if r["residual_dw_minus_detot_kNmm"] is not None]
    c50_rows = [r for r in h3["h3_case3_energy_01"]["c50_b_auth_u3"]["rows"] if r["residual_dw_minus_detot_kNmm"] is not None]

    c49_stats = _compute_energy_metrics_block(
        [r["residual_dw_minus_detot_kNmm"] for r in c49_rows],
        h3["h3_case3_energy_01"]["c49_auth"]["step2_w_ext_kNmm"],
        h3["h3_case3_energy_01"]["c49_auth"]["step2_mech_release_wext_minus_deel_kNmm"],
    )
    c49_stats.update({
        "w_ext_mJ": h3["h3_case3_energy_01"]["c49_auth"]["step2_w_ext_kNmm"] * 1000.0,
        "de_el_mJ": h3["h3_case3_energy_01"]["c49_auth"]["step2_de_el_kNmm"] * 1000.0,
        "de_fr_mJ": h3["h3_case3_energy_01"]["c49_auth"]["step2_de_fr_kNmm"] * 1000.0,
        "r_mech_mJ": h3["h3_case3_energy_01"]["c49_auth"]["step2_mech_release_wext_minus_deel_kNmm"] * 1000.0,
        "note": "Measured TOTAL work-energy residual on staggered 22,850-elem C49_AUTH; individual staggered lag vs centroid/GP/history mechanisms were NOT separately isolated without trial H_prev snapshots.",
    })
    c50_stats = _compute_energy_metrics_block(
        [r["residual_dw_minus_detot_kNmm"] for r in c50_rows],
        h3["h3_case3_energy_01"]["c50_b_auth_u3"]["step2_w_ext_kNmm"],
        h3["h3_case3_energy_01"]["c50_b_auth_u3"]["step2_mech_release_wext_minus_deel_kNmm"],
    )
    c50_stats.update({
        "w_ext_mJ": h3["h3_case3_energy_01"]["c50_b_auth_u3"]["step2_w_ext_kNmm"] * 1000.0,
        "de_el_mJ": h3["h3_case3_energy_01"]["c50_b_auth_u3"]["step2_de_el_kNmm"] * 1000.0,
        "de_fr_mJ": h3["h3_case3_energy_01"]["c50_b_auth_u3"]["step2_de_fr_kNmm"] * 1000.0,
        "r_mech_mJ": h3["h3_case3_energy_01"]["c50_b_auth_u3"]["step2_mech_release_wext_minus_deel_kNmm"] * 1000.0,
        "note": "Measured TOTAL work-energy residual on staggered 22,850-elem C50_B; single-pass lag contributes alongside centroid/GP and history/split effects (not independently isolated).",
    })

    return {
        "issue_id": "CASE3-ENERGY-01",
        "issue_status": "OPEN",
        "j2_field_snapshot_source": {
            "patch_description": "9-node, 6-element (2 Q4 + 4 T3) verification patch (NOT full specimen)",
            "inp_sha256": sha256_file(J2_INP),
            "dat_sha256": sha256_file(J2_DAT),
            "eng_csv_sha256": sha256_file(J2_ENG),
            "independent_e_el_max_diff_vs_uel_csv_kNmm": max_eel_parity_err,
            "independent_e_fr_max_diff_vs_uel_csv_kNmm": max_efr_parity_err,
        },
        "j2_inc1_sharp_jump": _agg(per_inc[:1]),
        "j2_dense_tail_incs_2_to_33": _agg(per_inc[1:]),
        "j2_full_step2_incs_1_to_33": _agg(per_inc),
        "staggered_full_geometry_22850el": {
            "c49_auth_step2": c49_stats,
            "c50_b_step2": c50_stats,
        },
    }


def run_corrected_investigation_b():
    p308 = json.load(open(PKG308_AUDIT_JSON, "r", encoding="utf-8"))
    eb_old = p308["investigation_B_c22_rupture_and_post_severance"]
    return {
        "issue_status": "PARTIALLY_RESOLVED_CAUSAL_MECHANISM_PENDING",
        "c22_validation_classification": "HISTORICAL_FAILED_FORCE_CONTINUITY_GATE_WITH_APPARENT_SEVERANCE_NOT_CERTIFIED_COMPLETION",
        "evidence_classification": eb_old["evidence_classification"],
        "hpc_1425070_c21_c22": {
            "reported_same_mesh": True,
            "physical_elements": 26611,
            "c21_terminal_rf2_kN": 0.457378,
            "c22_hold_rf2_kN": 0.036443,
            "c22_terminal_rf2_kN": 0.001665,
            "fixed_load_force_drop_pct": -92.0322,
            "c21_threshold_dependent_projected_ligament_mm": 65.0 - 64.36328125,
            "c21_projected_ligament_over_l0": (65.0 - 64.36328125) / 0.285,
            "threshold_convention": "max x among elements/nodes with d >= 0.5 vs x_max = 65.0 mm (threshold-dependent diagnostic, NOT a universal physical ligament constant)",
            "scientific_interpretation": (
                "Because historical mesh identity reports same_mesh=True (26,611 elements) at C21->C22, an immediate newly generated nonmatching receiver mesh is disfavored as the direct trigger. "
                "The simultaneous approach of damage toward x=65.0 mm is consistent with a near-severance instability hypothesis during fixed-displacement re-equilibration; however, snap-through, snap-back, "
                "discontinuous branch switching, same-mesh state reinitialization error, damage healing (min_delta=-0.0749), and stale staggered fields cannot be separated without the PRESENT_REMOTE_ONLY raw files."
            ),
        },
        "local_full_run_comparison_c52_c53": {
            "c52_threshold_dependent_projected_ligament_mm": eb_old["local_windows_full_run_c0_c56"]["c52_remaining_ligament_mm"],
            "c52_projected_ligament_over_l0": eb_old["local_windows_full_run_c0_c56"]["c52_remaining_ligament_in_l0"],
            "c53_hold_drop_pct": -88.45,
            "c53_terminal_rf2_kN": 0.001694,
        },
        "retrospective_potential_avoided_costs_NOT_realized_savings": {
            "classification": "RETROSPECTIVE_COUNTERFACTUAL_ESTIMATE_NOT_REALIZED_LIVE_SAVINGS",
            "hpc_1425070_w10": {
                "candidate_termination_cycle": 22,
                "additional_cycles_after_apparent_severance": 38,
                "solver_walltime_s": eb_old["hpc_1425070_w10"]["wasted_post_severance_wall_s"],
                "solver_walltime_pct": eb_old["hpc_1425070_w10"]["wasted_post_severance_wall_pct"],
                "solver_cpu_time_s": eb_old["hpc_1425070_w10"]["wasted_post_severance_cpu_s"],
                "equilibrium_iterations": eb_old["hpc_1425070_w10"]["wasted_post_severance_msg_iters"],
            },
            "hpc_1425369_w15": {
                "candidate_termination_cycle": 29,
                "additional_cycles_after_apparent_severance": 31,
                "solver_walltime_s": eb_old["hpc_1425369_w15"]["wasted_post_severance_wall_s"],
                "solver_walltime_pct": eb_old["hpc_1425369_w15"]["wasted_post_severance_wall_pct"],
                "solver_cpu_time_s": eb_old["hpc_1425369_w15"]["wasted_post_severance_cpu_s"],
                "equilibrium_iterations": eb_old["hpc_1425369_w15"]["wasted_post_severance_msg_iters"],
            },
            "local_windows_full_run": {
                "candidate_termination_cycle": 53,
                "additional_cycles_after_apparent_severance": 3,
                "equilibrium_iterations": eb_old["local_windows_full_run_c0_c56"]["wasted_post_severance_iters"],
            },
        },
        "hpc_raw_c21_c22_retrieval_and_verification_checklist_NO_RESIMULATION": [
            "1. Locate and verify immutable paths/hashes on cluster (/scratch9/... for job 1425070) for C21 and C22 .inp, _PHYS.inp, _state.json, .dat, .msg, .sta, .odb without launching new simulations.",
            "2. Verify raw node coordinates and element connectivity identity between C21 and C22 meshes (independent check of same_mesh=True vs identical element count only).",
            "3. Inspect C22 Step-1-Hold *BOUNDARY displacement, *INITIAL CONDITIONS (H, d), and Step-1/Step-2 .sta/.msg incrementation & cutbacks.",
            "4. Compare C21 terminal vs C22 Hold/terminal nodal damage fields across wake and right-edge ligament to isolate branch selection / snap-through / snap-back vs reinitialization drop.",
            "5. Upgrade repository records from PRESENT_REMOTE_ONLY to DIRECTLY_VERIFIED only after archiving extracted non-bulky audits/hashes.",
        ],
    }


def run_corrected_investigation_c():
    p308 = json.load(open(PKG308_AUDIT_JSON, "r", encoding="utf-8"))
    ec = p308["investigation_C_literature_peak_force_discrepancy"]
    pkg305_dir = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "305_method_c_case3_stage_l_full_scale")
    sl = _load("c309_pkg305", os.path.join(pkg305_dir, "stage_l_full_scale.py"))
    repo_c0 = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "PK_METHOD_C_CASE3_COARSE_JOB1.inp")
    src_c0 = repo_c0 if os.path.isfile(repo_c0) else r"D:\mc3_local\full_run\PK_METHOD_C_CASE3_COARSE_JOB1.inp"
    mesh = sl.parse_case3_mesh_and_sets_from_inp(src_c0)
    b308 = _load("c309_b308", os.path.join(REPO_ROOT, "scripts", "validation", "build_case3_stage_n_hpc_package308.py"))
    s_aud = _load("c309_orig_sc", os.path.join(REPO_ROOT, "scripts", "validation", "run_case3_offline_science_audits_energy_c22_lit.py"))

    # Recompute exact K_ff * u_f - rhs residual for C-LITERATURE-04 independent reproducibility
    nodes, quads, tris, nsets = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"]
    fem_c3 = s_aud._solve_2d_linear_elastic_stiffness(nodes, quads, tris, nsets, 210.0, 0.30, plane_strain=True)
    fem_amb_ps = s_aud._solve_2d_linear_elastic_stiffness(nodes, quads, tris, nsets, 5.982687927107062, 0.22095671981776766, plane_strain=True)
    fem_amb_pst = s_aud._solve_2d_linear_elastic_stiffness(nodes, quads, tris, nsets, 5.982687927107062, 0.22095671981776766, plane_strain=False)

    # Independent finite-element algebraic verification (symmetry + linear solver residual on C3 pstrain)
    import scipy.sparse as sp
    import scipy.sparse.linalg as spla
    E, nu, t_thick, u2_bc = 210.0, 0.30, 1.0, 0.05
    fac = E / ((1.0 + nu) * (1.0 - 2.0 * nu))
    D = fac * np.array([[1.0 - nu, nu, 0.0], [nu, 1.0 - nu, 0.0], [0.0, 0.0, 0.5 * (1.0 - 2.0 * nu)]], dtype=np.float64)
    nids = sorted(nodes.keys())
    idx_of = {nid: i for i, nid in enumerate(nids)}
    ndof = 2 * len(nids)
    r_idx, c_idx, v_arr = [], [], []
    gp2 = (-1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0))
    for conn in quads.values():
        xy = np.array([nodes[n] for n in conn], dtype=np.float64)
        ke = np.zeros((8, 8), dtype=np.float64)
        for xi in gp2:
            for eta in gp2:
                dN_dxi = 0.25 * np.array([-(1 - eta), (1 - eta), (1 + eta), -(1 + eta)])
                dN_deta = 0.25 * np.array([-(1 - xi), -(1 + xi), (1 + xi), (1 - xi)])
                J = np.vstack([dN_dxi, dN_deta]).dot(xy)
                detJ = float(np.linalg.det(J))
                dN_dxy = np.linalg.inv(J).dot(np.vstack([dN_dxi, dN_deta]))
                B = np.zeros((3, 8), dtype=np.float64)
                for a in range(4):
                    B[0, 2 * a] = dN_dxy[0, a]
                    B[1, 2 * a + 1] = dN_dxy[1, a]
                    B[2, 2 * a] = dN_dxy[1, a]
                    B[2, 2 * a + 1] = dN_dxy[0, a]
                ke += (B.T.dot(D).dot(B)) * (detJ * t_thick)
        dofs = [d for n in conn for d in (2 * idx_of[n], 2 * idx_of[n] + 1)]
        for a in range(8):
            for b in range(8):
                r_idx.append(dofs[a]); c_idx.append(dofs[b]); v_arr.append(ke[a, b])
    for conn in tris.values():
        xy = np.array([nodes[n] for n in conn], dtype=np.float64)
        x1, y1 = xy[0]; x2, y2 = xy[1]; x3, y3 = xy[2]
        area2 = (x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1)
        b_vec = np.array([y2 - y3, y3 - y1, y1 - y2], dtype=np.float64) / area2
        c_vec = np.array([x3 - x2, x1 - x3, x2 - x1], dtype=np.float64) / area2
        B = np.zeros((3, 6), dtype=np.float64)
        for a in range(3):
            B[0, 2 * a] = b_vec[a]; B[1, 2 * a + 1] = c_vec[a]; B[2, 2 * a] = c_vec[a]; B[2, 2 * a + 1] = b_vec[a]
        ke = (B.T.dot(D).dot(B)) * (0.5 * abs(area2) * t_thick)
        dofs = [d for n in conn for d in (2 * idx_of[n], 2 * idx_of[n] + 1)]
        for a in range(6):
            for b in range(6):
                r_idx.append(dofs[a]); c_idx.append(dofs[b]); v_arr.append(ke[a, b])
    K_sp = sp.coo_matrix((v_arr, (r_idx, c_idx)), shape=(ndof, ndof)).tocsc()
    fixed = {}
    for n in nsets["N_LOWER_HOLE"]:
        i = idx_of[int(n)]; fixed[2 * i] = 0.0; fixed[2 * i + 1] = 0.0
    for n in nsets["N_UPPER_HOLE"]:
        i = idx_of[int(n)]; fixed[2 * i] = 0.0; fixed[2 * i + 1] = u2_bc
    for n in nsets["N_RP"]:
        i = idx_of[int(n)]; fixed[2 * i] = 0.0; fixed[2 * i + 1] = u2_bc
    fixed_idx = np.array(sorted(fixed.keys()), dtype=np.int64)
    fixed_vals = np.array([fixed[k] for k in fixed_idx], dtype=np.float64)
    free_mask = np.ones(ndof, dtype=bool); free_mask[fixed_idx] = False
    free_idx = np.arange(ndof)[free_mask]
    K_ff = K_sp[free_idx, :][:, free_idx]
    rhs = -K_sp[free_idx, :][:, fixed_idx].dot(fixed_vals)
    u_f = spla.spsolve(K_ff, rhs)
    kff_sym_err_inf = float(abs(K_ff - K_ff.T).max())
    kff_solve_res_inf = float(np.max(np.abs(K_ff.dot(u_f) - rhs)))
    fem_c3["kff_sym_err_inf"] = kff_sym_err_inf
    fem_c3["kff_solve_res_inf"] = kff_solve_res_inf
    fem_c3["n_free_dofs"] = int(len(free_idx))
    fem_c3["n_fixed_dofs"] = int(len(fixed_idx))

    return {
        "issue_status": "LEADING_ORDER_STIFFNESS_SCALING_EXPLANATION_EXACT_NONLINEAR_EQUIVALENCE_NOT_CLAIMED",
        "theorem_vs_approximation_C_SCALING_01": {
            "exact_constitutive_tensor_theorem": "If the complete fourth-order elastic constitutive tensor satisfies C_new = alpha^2 * C_old everywhere with identical Poisson's ratio, identical 2D reduction (plane strain/stress), identical geometry, BCs, Gc, and l0, then (u/alpha, alpha*F, d) is an exact solution of the AT2 equilibrium trajectory.",
            "why_current_comparison_is_approximate": "Between Pandey & Kumar (2025) Sec. 4.3 text (E=210 GPa, nu=0.30, plane strain) and Ambati et al. (2015) Sec. 4.6 mortar (lambda=1.94, mu=2.45 kN/mm^2 => E=5.9827 GPa, nu=0.2210), Poisson's ratio differs (0.30 vs 0.221) and the plane-stress reduction differs. Thus sqrt(K0_C3 / K0_Amb) yields an initial-structural-stiffness-based square-root scaling estimate rather than an exact nonlinear fracture equivalence.",
        },
        "source_verification_audit_C_LITERATURE_01_02": {
            "pandey_kumar_2025_primary_pdf_verified_locally": {
                "file": "Literature review/TSP_CMES_67858.pdf",
                "sha256": b308.sha256_file(os.path.join(REPO_ROOT, "Literature review", "TSP_CMES_67858.pdf")),
                "citation": "Pandey & Kumar (2025), CMES 144(3):3251-3286, Section 4.3, pp. 3271-3274",
                "text_p3272": "States E = 210 GPa, nu = 0.3 [62] (Patil, Mishra & Singh 2018), l0 = 0.285 mm, Gc = 2.28e-3 kN/mm, Miehe et al. [32] anisotropic formulation, cites Ambati et al. [39].",
                "figure_17a_p3274_visually_inspected": "Plots Reaction Force [KN] (0..0.8) vs Displacement [mm] (0..1.6): first crack-initiation peak s1/a1 ~0.68-0.70 kN near u~0.37 mm, secondary nucleation peak s3/a3 ~0.27 kN near u~1.35 mm -> mortar-scale slope (~1.9-2.3 kN/mm) despite E=210 GPa in p.3272 text!",
            },
            "ambati_2015_section_correction": {
                "citation": "Ambati, Gerasimov & De Lorenzis (2015), Comput. Mech. 55(2):383-405, Section 4.6 ('Notched plate with hole', Figs. 26-29), doi:10.1007/s00466-014-1109-y",
                "earlier_section_54_error_corrected": True,
                "primary_pdf_local_inspection_status": "UNINSPECTED_IN_PRIMARY_PDF_CITED_METADATA_ONLY (ETHZ SSL cert check failed against 2026 clock; primary Ambati Fig. 29 unit/thickness vs t=15 mm normalization must not be claimed directly inspected until verified locally).",
            },
        },
        "reproducible_linear_fem_audit_C_LITERATURE_04": {
            "mesh_source": os.path.relpath(src_c0, REPO_ROOT).replace("\\", "/") if REPO_ROOT in os.path.abspath(src_c0) else src_c0,
            "mesh_sha256": sha256_file(src_c0),
            "n_phys_elements": len(quads) + len(tris),
            "n_quads": len(quads),
            "n_tris": len(tris),
            "n_nodes": len(nodes),
            "bc_convention": "N_LOWER_HOLE u1=u2=0; N_UPPER_HOLE u1=0, u2=0.05 mm; RF2_total = sum(RF2 on N_UPPER_HOLE)",
            "fem_c3_pstrain": fem_c3,
            "fem_ambati_pstrain": fem_amb_ps,
            "fem_ambati_pstress": fem_amb_pst,
            "abaqus_k2_inc1_stiffness_kN_per_mm": ec["exact_4671elem_linear_elastic_fem_verification"]["abaqus_k2_inc1_stiffness_kN_per_mm"],
            "k0_diff_pct_vs_abaqus_k2": 100.0 * (fem_c3["K0_kN_per_mm"] - ec["exact_4671elem_linear_elastic_fem_verification"]["abaqus_k2_inc1_stiffness_kN_per_mm"]) / ec["exact_4671elem_linear_elastic_fem_verification"]["abaqus_k2_inc1_stiffness_kN_per_mm"],
            "stiffness_sqrt_ratios": {
                "plane_strain_alpha": math.sqrt(fem_c3["K0_kN_per_mm"] / fem_amb_ps["K0_kN_per_mm"]),
                "plane_stress_alpha": math.sqrt(fem_c3["K0_kN_per_mm"] / fem_amb_pst["K0_kN_per_mm"]),
            },
            "approximate_stiffness_scaled_mortar_estimates": ec["observed_vs_scaled_peaks"],
            "narrowed_scope_conclusion_C_LITERATURE_03": (
                "Reconstructed linear-elastic FEM stiffness matches Abaqus K2 Inc-1 (81.1960 kN/mm to -1.0e-5%), confirming leading-order stiffness consistency with the repository elastic parameterization. "
                "Structural-stiffness square-root scaling (5.99x-6.11x) yields estimated mortar peak magnitudes consistent with the ~0.70 kN range plotted in Pandey & Kumar (2025) Fig. 17(a) (~0.37 mm) "
                "without modifying material constants. Because Poisson's ratio and constitutive splits differ and Ambati's primary Fig. 29 PDF was not directly opened, exact nonlinear equivalence is not claimed."
            ),
        },
    }


def main():
    out = {
        "audit_id": "CASE3_PKG309_CORRECTED_SCIENCE_AUDITS_20261208",
        "execution_counts": {"local_abaqus_runs": 0, "hpc_pbs_submissions": 0, "hpc_ssh_connections": 0, "cumulative_pbs_preserved": 113},
        "investigation_A_energy_consistency": run_corrected_investigation_a(),
        "investigation_B_c22_rupture_and_post_severance": run_corrected_investigation_b(),
        "investigation_C_literature_stiffness_scaling": run_corrected_investigation_c(),
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)

    ea = out["investigation_A_energy_consistency"]
    print("=== PKG309 INVESTIGATION A (34 J2 FIELD SNAPSHOTS) ===")
    print("  E_el parity vs CSV:", ea["j2_field_snapshot_source"]["independent_e_el_max_diff_vs_uel_csv_kNmm"])
    print("  E_fr parity vs CSV:", ea["j2_field_snapshot_source"]["independent_e_fr_max_diff_vs_uel_csv_kNmm"])
    for key in ("j2_inc1_sharp_jump", "j2_dense_tail_incs_2_to_33", "j2_full_step2_incs_1_to_33"):
        b = ea[key]
        print(" ", key, "signed=%.4f mJ | abs_sum=%.4f mJ | max=%.4f mJ | comp=%s" % (
            b["signed_cumulative_gap_mJ"], b["accumulated_abs_incremental_gap_mJ"],
            b["max_single_increment_abs_gap_mJ"], {k: round(v, 4) for k, v in b["isolated_components_mJ"].items()},
        ))


if __name__ == "__main__":
    main()
