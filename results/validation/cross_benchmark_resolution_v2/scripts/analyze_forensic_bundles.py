# -*- coding: utf-8 -*-
"""Run Task C1-A, C2-A, C4-A/B forensic analysis and ablation on local ODB bundles."""
import gzip
import json
import math
from pathlib import Path
import sys
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[4]
SCRATCH = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\c68035a0-28a0-48d2-8d91-20afbb6718b2\scratch\extracted_bundles")
DIR_290 = REPO_ROOT / "models" / "pandey_kumar_mode1" / "290_method_c_case3"
if str(DIR_290) not in sys.path:
    sys.path.insert(0, str(DIR_290))

from case3_single_job_orchestrator import inverse_isoparametric_quad, point_in_triangle, quad_nodal_shape_functions


def load_bundle(name: str) -> dict:
    with gzip.open(SCRATCH / name, "rb") as gz:
        return json.loads(gz.read().decode("utf-8"))


def eval_mech_q4_t3_response(nodes, quads, tris, u_by_nid, d_elem_by_eid, E=210.0, nu=0.3, k_res=1e-7):
    """Exact replica of JTYPE=2/4 mechanical stiffness & degraded elastic strain energy (plane strain)."""
    c11_0 = E * (1.0 - nu) / ((1.0 + nu) * (1.0 - 2.0 * nu))
    c12_0 = E * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    c33_0 = E / (2.0 * (1.0 + nu))
    xg = [-0.577350269189626, 0.577350269189626, 0.577350269189626, -0.577350269189626]
    yg = [-0.577350269189626, -0.577350269189626, 0.577350269189626, 0.577350269189626]
    total_ee = 0.0
    rf2_top = 0.0
    top_nids = {nid for nid, (x, y) in nodes.items() if abs(y - 1.0) < 1e-7}

    for eid, conn in quads.items():
        dval = d_elem_by_eid[eid]
        deg = (1.0 - dval) ** 2 + k_res
        D = deg * np.array([[c11_0, c12_0, 0.0], [c12_0, c11_0, 0.0], [0.0, 0.0, c33_0]])
        coords = [nodes[n] for n in conn]
        u_el = np.array([u_by_nid[n][k] for n in conn for k in (0, 1)], dtype=float)
        f_int = np.zeros(8)
        for xi, eta in zip(xg, yg):
            dN = np.array([
                [-0.25 * (1 - eta), 0.25 * (1 - eta), 0.25 * (1 + eta), -0.25 * (1 + eta)],
                [-0.25 * (1 - xi), -0.25 * (1 + xi), 0.25 * (1 + xi), 0.25 * (1 - xi)],
            ])
            J = dN @ np.array(coords)
            detJ = J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0]
            invJ = np.array([[J[1, 1], -J[0, 1]], [-J[1, 0], J[0, 0]]]) / detJ
            dNxy = invJ @ dN
            B = np.zeros((3, 8))
            for i in range(4):
                B[0, 2 * i] = dNxy[0, i]
                B[1, 2 * i + 1] = dNxy[1, i]
                B[2, 2 * i] = dNxy[1, i]
                B[2, 2 * i + 1] = dNxy[0, i]
            eps = B @ u_el
            sig = D @ eps
            total_ee += detJ * 0.5 * float(eps @ sig)
            f_int += detJ * (B.T @ sig)
        for i, n in enumerate(conn):
            if n in top_nids:
                rf2_top += f_int[2 * i + 1]

    for eid, conn in tris.items():
        dval = d_elem_by_eid[eid]
        deg = (1.0 - dval) ** 2 + k_res
        D = deg * np.array([[c11_0, c12_0, 0.0], [c12_0, c11_0, 0.0], [0.0, 0.0, c33_0]])
        coords = [nodes[n] for n in conn]
        u_el = np.array([u_by_nid[n][k] for n in conn for k in (0, 1)], dtype=float)
        dN = np.array([[1.0, 0.0, -1.0], [0.0, 1.0, -1.0]])
        J = dN @ np.array(coords)
        detJ = J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0]
        cjac = 0.5 * detJ
        invJ = np.array([[J[1, 1], -J[0, 1]], [-J[1, 0], J[0, 0]]]) / detJ
        dNxy = invJ @ dN
        B = np.zeros((3, 6))
        for i in range(3):
            B[0, 2 * i] = dNxy[0, i]
            B[1, 2 * i + 1] = dNxy[1, i]
            B[2, 2 * i] = dNxy[1, i]
            B[2, 2 * i + 1] = dNxy[0, i]
        eps = B @ u_el
        sig = D @ eps
        total_ee += cjac * 0.5 * float(eps @ sig)
        f_int = cjac * (B.T @ sig)
        for i, n in enumerate(conn):
            if n in top_nids:
                rf2_top += f_int[2 * i + 1]

    return rf2_top, total_ee


def gp_mean_by_elem(fields):
    d_sum = {}
    d_cnt = {}
    h_sum = {}
    for eid, dv, hv in zip(fields["gp_eids"], fields["gp_sdv1"], fields["gp_sdv2"]):
        d_sum[eid] = d_sum.get(eid, 0.0) + dv
        h_sum[eid] = h_sum.get(eid, 0.0) + hv
        d_cnt[eid] = d_cnt.get(eid, 0) + 1
    return ({e: d_sum[e] / d_cnt[e] for e in d_sum},
            {e: h_sum[e] / d_cnt[e] for e in h_sum})


def eval_field_at_pts(d_nodes, d_quads, d_tris, elem_vals, pts, slit_y=0.5, slit_a0=0.5):
    """Nearest-centroid/point-in-element transfer helper preserving slit flank."""
    # Map element value to nodal avg cleanly for diagnostic interpolation comparison
    out = []
    # Build elem centroids
    all_e = list(d_quads.items()) + list(d_tris.items())
    for rx, ry in pts:
        best_v = 0.0
        best_cd = 1e9
        best_dist = 1e9
        for eid, conn in all_e:
            cy = sum(d_nodes[n][1] for n in conn) / len(conn)
            if rx <= slit_a0 + 1e-5:
                if (ry >= slit_y - 1e-7) != (cy >= slit_y - 1e-7):
                    continue
            verts = [d_nodes[n] for n in conn]
            xs = [v[0] for v in verts]; ys = [v[1] for v in verts]
            if not (min(xs) - 0.05 <= rx <= max(xs) + 0.05 and min(ys) - 0.05 <= ry <= max(ys) + 0.05):
                continue
            if len(conn) == 4:
                xi, eta, conv = inverse_isoparametric_quad(verts, rx, ry)
                cd = max(0.0, abs(xi) - 1.0, abs(eta) - 1.0) if conv else 1e6
            else:
                _, _, _, cd = point_in_triangle(verts, rx, ry)
            cx = sum(xs) / len(xs)
            d2 = (rx - cx) ** 2 + (ry - cy) ** 2
            if cd < best_cd - 1e-9 or (abs(cd - best_cd) <= 1e-9 and d2 < best_dist):
                best_cd = cd
                best_dist = d2
                best_v = elem_vals[eid]
                if cd <= 1e-6:
                    break
        out.append(best_v)
    return out


def analyze_case1(c1: dict, topos: dict) -> dict:
    don = c1["donor_1429164"]
    rec = c1["recv_1429176"]
    d_nodes = {int(k): tuple(v) for k, v in don["nodes"].items()}
    d_quads = {int(k): v for k, v in topos["c1_don"]["quads"].items()}
    d_tris = {int(k): v for k, v in topos["c1_don"]["tris"].items()}
    r_nodes = {int(k): tuple(v) for k, v in rec["nodes"].items()}
    r_quads = {int(k): v for k, v in topos["c1_rec"]["quads"].items()}
    r_tris = {int(k): v for k, v in topos["c1_rec"]["tris"].items()}

    d_fr80 = don["fr80_fields"]
    r_hold = rec["hold_fr1_fields"]
    r_fwd1 = rec["fwd_fr1_fields"]
    r_last = rec["fwd_last_fields"]

    d_u = {int(k): tuple(v) for k, v in d_fr80["u_nodes"].items()}
    r_u = {int(k): tuple(v) for k, v in r_hold["u_nodes"].items()}
    d_elem_don, h_elem_don = gp_mean_by_elem(d_fr80)
    d_elem_rec, h_elem_rec = gp_mean_by_elem(r_hold)

    # Compute exact RF2 & Elastic Energy on donor and receiver, plus controlled ablation!
    don_rf2, don_ee = eval_mech_q4_t3_response(d_nodes, d_quads, d_tris, d_u, d_elem_don)
    rec_rf2, rec_ee = eval_mech_q4_t3_response(r_nodes, r_quads, r_tris, r_u, d_elem_rec)

    # Ablation A: map donor element damage d_elem_don onto receiver mesh while keeping receiver U = r_u
    r_all_elems = list(r_quads.items()) + list(r_tris.items())
    r_centroids = [(sum(r_nodes[n][0] for n in c) / len(c), sum(r_nodes[n][1] for n in c) / len(c)) for _, c in r_all_elems]
    d_mapped_vals = eval_field_at_pts(d_nodes, d_quads, d_tris, d_elem_don, r_centroids)
    d_elem_mapped_on_rec = {eid: v for (eid, _), v in zip(r_all_elems, d_mapped_vals)}
    abl_rf2_donor_d, abl_ee_donor_d = eval_mech_q4_t3_response(r_nodes, r_quads, r_tris, r_u, d_elem_mapped_on_rec)

    # Ablation B: transfer donor displacement u_don -> receiver mesh, keep receiver solved damage d_elem_rec
    # Build nodal donor u on receiver nodes cleanly
    from case3_single_job_orchestrator import transfer_nodal_fields
    d_mesh_dict = {"nodes": d_nodes, "quads": d_quads, "tris": d_tris}
    r_mesh_dict = {"nodes": r_nodes, "quads": r_quads, "tris": r_tris}
    u_mapped_to_rec, _ = transfer_nodal_fields(
        d_mesh_dict, d_u, {n: 0.0 for n in d_nodes}, r_mesh_dict,
        slit_y=0.5, slit_a0=0.5, bin_size=0.05
    )
    # Remove any RP node mapping artifacts if 999999/top
    for n in r_nodes:
        if n not in u_mapped_to_rec:
            u_mapped_to_rec[n] = (0.0, 0.0)
    u_diff = [math.hypot(r_u[n][0] - u_mapped_to_rec[n][0], r_u[n][1] - u_mapped_to_rec[n][1]) for n in r_nodes if n in u_mapped_to_rec and abs(r_nodes[n][0]) <= 1.0]
    abl_rf2_donor_u_rec_d, abl_ee_donor_u_rec_d = eval_mech_q4_t3_response(r_nodes, r_quads, r_tris, u_mapped_to_rec, d_elem_rec)
    abl_rf2_both_donor, abl_ee_both_donor = eval_mech_q4_t3_response(r_nodes, r_quads, r_tris, u_mapped_to_rec, d_elem_mapped_on_rec)

    # Damage summary near crack tip x in [0.5, 0.7], y in [0.45, 0.55]
    tip_d_don = [d_elem_don[e] for e, c in list(d_quads.items()) + list(d_tris.items())
                 if 0.49 <= sum(d_nodes[n][0] for n in c)/len(c) <= 0.72 and 0.47 <= sum(d_nodes[n][1] for n in c)/len(c) <= 0.53]
    tip_d_rec = [d_elem_rec[e] for e, c in r_all_elems
                 if 0.49 <= sum(r_nodes[n][0] for n in c)/len(c) <= 0.72 and 0.47 <= sum(r_nodes[n][1] for n in c)/len(c) <= 0.53]

    return {
        "donor_1429164_fr80": {
            "odb_rf2_kN": d_fr80["rf2_rp"],
            "recomputed_rf2_kN": don_rf2,
            "recomputed_ee_kNmm": don_ee,
            "ueb_exact": don["ueb_fr80"],
            "d_min": min(d_fr80["gp_sdv1"]),
            "d_max": max(d_fr80["gp_sdv1"]),
            "h_max": max(d_fr80["gp_sdv2"]),
            "first_healing": don["scan"]["first_healing"],
        },
        "recv_1429176_hold_fr1": {
            "odb_rf2_kN": r_hold["rf2_rp"],
            "recomputed_rf2_kN": rec_rf2,
            "recomputed_ee_kNmm": rec_ee,
            "ueb": rec["scan"]["history"][1]["ueb"] if len(rec["scan"]["history"]) > 1 else None,
            "d_min": min(r_hold["gp_sdv1"]),
            "d_max": max(r_hold["gp_sdv1"]),
            "h_max": max(r_hold["gp_sdv2"]),
            "force_jump_pct": 100.0 * (r_hold["rf2_rp"] - d_fr80["rf2_rp"]) / d_fr80["rf2_rp"],
        },
        "ablation_force_elastic_decomposition": {
            "u_rec_d_rec_rf2_kN": rec_rf2,
            "u_rec_d_rec_ee_kNmm": rec_ee,
            "u_rec_d_donor_rf2_kN": abl_rf2_donor_d,
            "u_rec_d_donor_ee_kNmm": abl_ee_donor_d,
            "u_donor_d_rec_rf2_kN": abl_rf2_donor_u_rec_d,
            "u_donor_d_rec_ee_kNmm": abl_ee_donor_u_rec_d,
            "u_donor_d_donor_rf2_kN": abl_rf2_both_donor,
            "u_donor_d_donor_ee_kNmm": abl_ee_both_donor,
            "max_nodal_u_diff_mm": max(u_diff),
            "rms_nodal_u_diff_mm": math.sqrt(sum(v * v for v in u_diff) / len(u_diff)),
        },
        "recv_1429176_fwd_first_healing": rec["scan"]["first_healing"],
        "recv_1429176_terminal": {
            "u2_mm": r_last["u2_rp"],
            "rf2_kN": r_last["rf2_rp"],
            "d_max": max(r_last["gp_sdv1"]),
            "d_min": min(r_last["gp_sdv1"]),
        },
    }


def analyze_case2(c2: dict) -> dict:
    don = c2["donor_1429165"]
    rec = c2["recv_1429179"]
    return {
        "donor_1429165_fr47": {
            "rf2_kN": don["fr47_fields"]["rf2_rp"],
            "u2_mm": don["fr47_fields"]["u2_rp"],
            "d_min": min(don["fr47_fields"]["gp_sdv1"]),
            "d_max": max(don["fr47_fields"]["gp_sdv1"]),
            "h_max": max(don["fr47_fields"]["gp_sdv2"]),
            "ueb_exact": don["ueb_fr47"],
            "first_healing": don["scan"]["first_healing"],
            "n_frames_scanned": len(don["scan"]["history"]),
            "terminal_scanned_frame": don["scan"]["history"][-1],
            "total_frames_with_healing": sum(1 for r in don["scan"]["history"] if r["n_viol_1e7"] > 0),
        },
        "recv_1429179": {
            "hold_rf2_kN": rec["hold_fr1_fields"]["rf2_rp"],
            "hold_d_max": max(rec["hold_fr1_fields"]["gp_sdv1"]),
            "hold_h_max": max(rec["hold_fr1_fields"]["gp_sdv2"]),
            "hold_ueb": rec["scan"]["history"][1]["ueb"] if len(rec["scan"]["history"]) > 1 else None,
            "first_healing": rec["scan"]["first_healing"],
            "terminal_rf2_kN": rec["fwd_last_fields"]["rf2_rp"],
            "terminal_u2_mm": rec["fwd_last_fields"]["u2_rp"],
            "terminal_d_max": max(rec["fwd_last_fields"]["gp_sdv1"]),
        },
    }


def analyze_case4(c4: dict, topos: dict) -> dict:
    nodes = {int(k): tuple(v) for k, v in c4["nodes"].items()}
    quads = {int(k): v for k, v in topos["c4"]["quads"].items()}
    tris = {int(k): v for k, v in topos["c4"]["tris"].items()}
    all_e = dict(quads); all_e.update(tris)
    cent = {eid: (sum(nodes[n][0] for n in conn) / len(conn), sum(nodes[n][1] for n in conn) / len(conn))
            for eid, conn in all_e.items()}

    # Region stats across ligaments at frames 100, 211, 372, 373
    zones = {
        "h1_h2_ligament": lambda x, y: 0.10 <= x <= 0.25 and 0.35 <= y <= 0.60,
        "h2_h3_ligament": lambda x, y: 0.45 <= x <= 0.55 and 0.40 <= y <= 0.60,
        "h3_h4_ligament": lambda x, y: 0.65 <= x <= 0.675 and 0.45 <= y <= 0.60,
        "h4_h5_ligament": lambda x, y: 0.825 <= x <= 0.925 and 0.40 <= y <= 0.58,
    }
    frame_zone_stats = {}
    for fk in ("100", "211", "371", "372", "373"):
        fr = c4["frames"][fk]
        d_el, h_el = gp_mean_by_elem(fr)
        m_el = {}
        mc = {}
        for eid, mv in zip(fr["gp_eids"], fr["gp_mises"]):
            m_el[eid] = m_el.get(eid, 0.0) + mv
            mc[eid] = mc.get(eid, 0) + 1
        m_el = {e: m_el[e] / mc[e] for e in m_el}
        zres = {}
        for zn, pred in zones.items():
            eids = [e for e, (cx, cy) in cent.items() if pred(cx, cy)]
            zres[zn] = {
                "n_elems": len(eids),
                "d_max": max((d_el[e] for e in eids), default=0.0),
                "h_max": max((h_el[e] for e in eids), default=0.0),
                "mises_max": max((m_el[e] for e in eids), default=0.0),
            }
        frame_zone_stats[fk] = {
            "u2_rp": fr["u2_rp"],
            "rf2_rp": fr["rf2_rp"],
            "ueb": fr["ueb"],
            "zones": zres,
        }

    # Check delta 371->372 max d change location
    d371 = np.array(c4["frames"]["371"]["gp_sdv1"])
    d372 = np.array(c4["frames"]["372"]["gp_sdv1"])
    dd = d372 - d371
    idx_grow = int(np.argmax(dd))
    idx_heal = int(np.argmin(dd))
    e_grow = c4["frames"]["372"]["gp_eids"][idx_grow]
    e_heal = c4["frames"]["372"]["gp_eids"][idx_heal]

    return {
        "diff_372_373": c4["diff_372_373"],
        "first_healing_100_165": c4["first_healing_100_165"],
        "worst_healing_centroid": cent.get(c4["first_healing_100_165"]["worst_eid"]) if c4.get("first_healing_100_165") else None,
        "frame_zone_stats": frame_zone_stats,
        "inc_371_to_372_extremes": {
            "max_dd": float(dd[idx_grow]),
            "max_dd_eid": e_grow,
            "max_dd_xy": cent.get(e_grow),
            "min_dd": float(dd[idx_heal]),
            "min_dd_eid": e_heal,
            "min_dd_xy": cent.get(e_heal),
        },
        "ueb_tail_10": c4["ueb_tail_20"][-10:],
        "msg_markers_tail": c4["msg_markers_tail"][-20:],
    }


def main():
    c1 = load_bundle("case1_bundle.json.gz")
    c2 = load_bundle("case2_bundle.json.gz")
    c4 = load_bundle("case4_bundle.json.gz")
    topos = load_bundle("umatelem_topos.json.gz")
    report = {
        "case1_task_c1a": analyze_case1(c1, topos),
        "case2_task_c2a": analyze_case2(c2),
        "case4_task_c4ab": analyze_case4(c4, topos),
    }
    out_p = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2/c1_c2_c4_deep_forensics_report.json"
    out_p.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
