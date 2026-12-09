# -*- coding: utf-8 -*-
"""Memory-safe chronological 420-increment scientific audit & causal donor extractor for N0_RES (1426939.mmaster02)."""

import csv
import json
import math
import os
import sys
import time
import numpy as np

AUDIT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AUDIT_ROOT)
sys.path.insert(0, os.path.join(AUDIT_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "src"))

import hpc_controller as hc

RUN_DIR = "/scratchtemp/pr21vyci/runs/mode1_312_case3_n0_resolved_donor/attempts/n2_solve_1426939.mmaster02"
JOB_PREFIX = "PK_C3_N0_RES_DONOR"
INP_PATH = os.path.join(RUN_DIR, JOB_PREFIX + ".inp")
STA_PATH = os.path.join(RUN_DIR, JOB_PREFIX + ".sta")
FIL_PATH = os.path.join(RUN_DIR, JOB_PREFIX + ".fil")
ENG_PATH = os.path.join(RUN_DIR, "uel_energy_balance.csv")
SNAP_PATH = os.path.join(RUN_DIR, "uel_rollback_snapshots.csv")

L0 = 0.2850
PROPS_MAT = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
H_FINE_LIM = 0.55 * L0  # 0.15675 mm (core_h_max = 0.1364 mm)


def iter_lop2_commit_blocks(snap_path):
    """Stream uel_rollback_snapshots.csv yielding one LOP2_COMMIT block at a time (O(1) memory)."""
    with open(snap_path, "r", encoding="utf-8", buffering=4 * 1024 * 1024) as sf:
        hdr_line = sf.readline().strip()
        hdr = [h.strip() for h in hdr_line.split(",")]
        i_ev = hdr.index("Event")
        i_st = hdr.index("Step")
        i_in = hdr.index("Increment")
        i_kd = hdr.index("Kind")
        i_x1 = hdr.index("Idx1")
        i_x2 = hdr.index("Idx2")
        i_v2 = hdr.index("Val2")
        i_v3 = hdr.index("Val3")
        i_v6 = hdr.index("Val6")

        cur_key = None
        d_comm = {}
        lb_comm = {}
        lam_comm = {}
        h_comm = {}
        dup_node = 0
        dup_gp = 0

        for line in sf:
            if not line.startswith("LOP2_COMMIT"):
                continue
            parts = line.split(",")
            if parts[i_ev].strip() != "LOP2_COMMIT":
                continue
            key = (int(parts[i_st]), int(parts[i_in]))
            if cur_key is not None and key != cur_key:
                yield cur_key, {
                    "d_comm": d_comm,
                    "lb_comm": lb_comm,
                    "lam_comm": lam_comm,
                    "h_comm": h_comm,
                    "dup_node": dup_node,
                    "dup_gp": dup_gp,
                }
                d_comm = {}
                lb_comm = {}
                lam_comm = {}
                h_comm = {}
                dup_node = 0
                dup_gp = 0
            cur_key = key
            kd = parts[i_kd].strip()
            if kd == "NODE":
                nid = int(parts[i_x2])
                if nid in d_comm:
                    dup_node += 1
                d_comm[nid] = float(parts[i_v2])
                lb_comm[nid] = float(parts[i_v3])
                lam_comm[nid] = float(parts[i_v6])
            elif kd == "GP":
                gk = (int(parts[i_x1]), int(parts[i_x2]))
                if gk in h_comm:
                    dup_gp += 1
                h_comm[gk] = float(parts[i_v2])

        if cur_key is not None:
            yield cur_key, {
                "d_comm": d_comm,
                "lb_comm": lb_comm,
                "lam_comm": lam_comm,
                "h_comm": h_comm,
                "dup_node": dup_node,
                "dup_gp": dup_gp,
            }


def main():
    t0 = time.time()
    print("[N0_RES AUDIT v2] Parsing mesh, STA, energy, and FIL...", flush=True)
    mesh = hc.sl.parse_case3_mesh_and_sets_from_inp(INP_PATH)
    nodes, quads, tris, nsets = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"]
    all_nids = sorted(nodes.keys())
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    phase_set = set(phase_nids)
    expected_gp_keys = set((e, g) for e in quads for g in range(1, 5)) | set((e, 1) for e in tris)
    sorted_gp_keys = sorted(expected_gp_keys)
    rp_nid = int(nsets["N_RP"][0])
    ub1 = {n: 1.0 for n in phase_nids}

    coarse_ctrs = []
    for dct in (quads, tris):
        for eid, conn in dct.items():
            pts = [nodes[n] for n in conn]
            h_e = max(
                math.hypot(pts[(i + 1) % len(pts)][0] - pts[i][0], pts[(i + 1) % len(pts)][1] - pts[i][1])
                for i in range(len(pts))
            )
            if h_e > H_FINE_LIM:
                coarse_ctrs.append((sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)))
    coarse_arr = np.array(coarse_ctrs, dtype=np.float64)

    sta_info = hc.v3r2.parse_authoritative_sta_rows(STA_PATH)
    accepted_sta = sta_info["rows"]
    expected_keys = [(int(r["step"]), int(r["increment"])) for r in accepted_sta]
    eng_rows = hc.v3r2.parse_energy_csv_strict(ENG_PATH)
    fil_incs = hc.sl.parse_ascii_fil_nodal_u_rf(FIL_PATH)
    fil_by_key = {(int(x["step"]), int(x["increment"])): x for x in fil_incs if x.get("step") is not None}
    del fil_incs

    print(
        f"[N0_RES AUDIT v2] Loaded {len(accepted_sta)} STA rows, {len(fil_by_key)} FIL incs in {time.time()-t0:.1f}s. Streaming LOP2_COMMIT blocks...",
        flush=True,
    )

    h_prev = {gk: 0.0 for gk in expected_gp_keys}
    lb_cur = {n: 0.0 for n in phase_nids}
    d_prev = {n: 0.0 for n in phase_nids}
    prev_u2 = 0.0
    prev_rf2 = 0.0
    prev_etot = 0.0
    w_ext_signed_cum = 0.0
    w_ext_abs_cum = 0.0
    sum_abs_gaps = 0.0
    max_abs_gap = 0.0

    worst_res = {
        "max_free_mech_residual_kN": 0.0,
        "max_dirichlet_rf_residual_kN": 0.0,
        "rp_coupling_residual_kN": 0.0,
        "mpc_kinematic_err_mm": 0.0,
        "stationarity_inf_kNmm": 0.0,
        "phi_inf_kNmm": 0.0,
        "feasibility_violation": 0.0,
    }
    max_fil_comm_d_diff = 0.0
    max_fil_comm_lam_diff = 0.0
    max_lb_rec_diff = 0.0
    min_hist_dh_all = 0.0
    min_raw_d_all = 1.0
    max_raw_d_all = 0.0
    hist_undershoot_count = 0
    hist_overshoot_count = 0

    rows_out = []
    seen_commit_keys = []
    all_res_ok = True
    all_cov_ok = True
    all_irrev_ok = True
    all_hist_ok = True
    total_dups = 0

    selected_ckpt = None
    selected_state = None
    last_valid_state = None

    commit_gen = iter_lop2_commit_blocks(SNAP_PATH)
    idx = 0
    for key, snap_r in commit_gen:
        idx += 1
        seen_commit_keys.append(key)
        total_dups += snap_r["dup_node"] + snap_r["dup_gp"]
        fil_r = fil_by_key.pop(key)
        eng_r = eng_rows[key]

        u_by_nid = {n: [float(fil_r["U"][n][0]), float(fil_r["U"][n][1])] for n in nodes}
        d_by_nid = {n: float(fil_r["U"][n][2]) for n in phase_nids}
        lam_by_nid = {n: float(fil_r["U"][n][3]) for n in phase_nids}
        rf_by_nid = {
            n: (float(fil_r["RF"][n][0]), float(fil_r["RF"][n][1])) if n in fil_r["RF"] else (0.0, 0.0)
            for n in nodes
        }

        cov_ok = (
            snap_r["dup_node"] == 0
            and snap_r["dup_gp"] == 0
            and set(snap_r["d_comm"].keys()) == phase_set
            and set(snap_r["h_comm"].keys()) == expected_gp_keys
        )
        if not cov_ok:
            all_cov_ok = False

        aud = hc.sl.audit_full_geometry_case3_increment(
            nodes, quads, tris, nsets, PROPS_MAT, u_by_nid, rf_by_nid, d_by_nid, lam_by_nid,
            h_prev, lb_cur, ub1, d_prev_by_nid=d_prev, pen_c=1.0,
        )
        for rk in worst_res:
            worst_res[rk] = max(worst_res[rk], float(aud[rk]))
        res_ok = (
            float(aud["max_free_mech_residual_kN"]) <= 1e-7
            and float(aud["max_dirichlet_rf_residual_kN"]) <= 1e-7
            and float(aud["rp_coupling_residual_kN"]) <= 1e-7
            and float(aud["mpc_kinematic_err_mm"]) <= 1e-12
            and float(aud["stationarity_inf_kNmm"]) <= 1e-6
            and float(aud["phi_inf_kNmm"]) <= 1e-6
            and float(aud["feasibility_violation"]) <= 1e-7
        )
        if not res_ok:
            all_res_ok = False

        # FIL vs LOP2_COMMIT parity
        max_fil_comm_d_diff = max(
            max_fil_comm_d_diff, max(abs(d_by_nid[n] - snap_r["d_comm"][n]) for n in phase_nids)
        )
        max_fil_comm_lam_diff = max(
            max_fil_comm_lam_diff, max(abs(lam_by_nid[n] - snap_r["lam_comm"][n]) for n in phase_nids)
        )
        max_lb_rec_diff = max(
            max_lb_rec_diff, max(abs(aud["next_lb_by_nid"][n] - snap_r["lb_comm"][n]) for n in phase_nids)
        )

        min_dh = min(snap_r["h_comm"][gk] - h_prev[gk] for gk in expected_gp_keys)
        min_hist_dh_all = min(min_hist_dh_all, min_dh)
        if min_dh < -1e-12:
            all_hist_ok = False
        min_dd = min(d_by_nid[n] - d_prev[n] for n in phase_nids)
        if min_dd < -1e-7:
            all_irrev_ok = False

        raw_min_d = float(min(d_by_nid.values()))
        raw_max_d = float(max(d_by_nid.values()))
        min_raw_d_all = min(min_raw_d_all, raw_min_d)
        max_raw_d_all = max(max_raw_d_all, raw_max_d)
        if raw_min_d < 0.0:
            hist_undershoot_count += 1
        if raw_max_d > 1.0:
            hist_overshoot_count += 1
        exact_bounds = (raw_min_d >= 0.0 and raw_max_d <= 1.0)

        u2 = float(u_by_nid[rp_nid][1])
        rf2 = float(rf_by_nid[rp_nid][1])
        ee = float(eng_r["e_elastic_kNmm"])
        ef = float(eng_r["e_fracture_kNmm"])
        et = float(eng_r["e_total_kNmm"])

        dw = 0.5 * (prev_rf2 + rf2) * (u2 - prev_u2)
        de = et - prev_etot
        gap = dw - de
        w_ext_signed_cum += dw
        w_ext_abs_cum += abs(dw)
        sum_abs_gaps += abs(gap)
        max_abs_gap = max(max_abs_gap, abs(gap))

        front = hc._connected_damage_front(nodes, quads, tris, d_by_nid, thresh=0.5)
        d05_pts = [nodes[n] for n in phase_nids if d_by_nid[n] >= 0.5]
        if d05_pts:
            tp = np.array(d05_pts, dtype=np.float64)
            buf_mm = float(np.min(np.sqrt(np.sum((tp[:, None, :] - coarse_arr[None, :, :]) ** 2, axis=2))))
        else:
            buf_mm = 999.0

        rec = {
            "step": key[0],
            "increment": key[1],
            "u2_rp_mm": u2,
            "rf2_rp_kN": rf2,
            "e_elas_kNmm": ee,
            "e_frac_kNmm": ef,
            "e_total_kNmm": et,
            "dw_ext_signed_kNmm": dw,
            "w_ext_signed_cum_kNmm": w_ext_signed_cum,
            "signed_gap_kNmm": gap,
            "cum_signed_gap_kNmm": w_ext_signed_cum - et,
            "raw_min_d": raw_min_d,
            "raw_max_d": raw_max_d,
            "exact_bounds": exact_bounds,
            "d_ge_05_nodes": len(d05_pts),
            "conn_elems": front["connected_elem_count"],
            "tip_x_mm": front["connected_tip_x_mm"] if front["connected_tip_x_mm"] is not None else 10.0,
            "tip_y_mm": front["connected_tip_y_mm"] if front["connected_tip_y_mm"] is not None else 70.0,
            "buffer_to_coarse_mm": buf_mm,
            "res_ok": res_ok,
            "cov_ok": cov_ok,
            "max_free_mech_kN": float(aud["max_free_mech_residual_kN"]),
            "stationarity_kNmm": float(aud["stationarity_inf_kNmm"]),
            "phi_inf_kNmm": float(aud["phi_inf_kNmm"]),
            "feas_viol": float(aud["feasibility_violation"]),
        }
        rows_out.append(rec)

        if (
            selected_ckpt is None
            and exact_bounds and res_ok and cov_ok
            and raw_max_d >= 0.99
            and rec["tip_x_mm"] >= 11.2
            and rec["conn_elems"] >= 20
            and 1.0 <= buf_mm <= 2.0
        ):
            selected_ckpt = dict(rec)
            selected_state = {
                "key": key,
                "u": np.array([u_by_nid[n] for n in all_nids], dtype=np.float64),
                "d": np.array([d_by_nid[n] for n in phase_nids], dtype=np.float64),
                "lb": np.array([aud["next_lb_by_nid"][n] for n in phase_nids], dtype=np.float64),
                "lam": np.array([lam_by_nid[n] for n in phase_nids], dtype=np.float64),
                "h": np.array([snap_r["h_comm"][gk] for gk in sorted_gp_keys], dtype=np.float64),
                "u2": u2, "rf2": rf2, "ee": ee, "ef": ef,
            }
            print(
                f"[N0_RES AUDIT v2] >>> FIRST CAUSAL REMESH TRIGGER at {key}: u2={u2:.6f} mm, RF2={rf2:.6f} kN, tip_x={rec['tip_x_mm']:.3f} mm, buffer={buf_mm:.3f} mm, conn_elems={rec['conn_elems']}",
                flush=True,
            )

        if exact_bounds and res_ok and cov_ok and raw_max_d >= 0.5 and buf_mm >= 1.0:
            last_valid_state = (
                dict(rec),
                {
                    "key": key,
                    "u": np.array([u_by_nid[n] for n in all_nids], dtype=np.float64),
                    "d": np.array([d_by_nid[n] for n in phase_nids], dtype=np.float64),
                    "lb": np.array([aud["next_lb_by_nid"][n] for n in phase_nids], dtype=np.float64),
                    "lam": np.array([lam_by_nid[n] for n in phase_nids], dtype=np.float64),
                    "h": np.array([snap_r["h_comm"][gk] for gk in sorted_gp_keys], dtype=np.float64),
                    "u2": u2, "rf2": rf2, "ee": ee, "ef": ef,
                },
            )

        if idx % 50 == 0 or idx == len(expected_keys):
            print(
                f"[N0_RES AUDIT v2] Inc {idx}/{len(expected_keys)} {key}: u2={u2:.5f} RF2={rf2:.4f} d_max={raw_max_d:.4f} tip_x={rec['tip_x_mm']:.3f} buf={buf_mm:.3f} ({time.time()-t0:.1f}s)",
                flush=True,
            )

        prev_u2, prev_rf2, prev_etot = u2, rf2, et
        h_prev = snap_r["h_comm"]
        lb_cur = aud["next_lb_by_nid"]
        d_prev = d_by_nid

    exact_key_match = (seen_commit_keys == expected_keys)
    if not exact_key_match:
        all_cov_ok = False

    if selected_ckpt is None and last_valid_state is not None:
        selected_ckpt, selected_state = last_valid_state
        selected_ckpt["selection_mode"] = "FALLBACK_LAST_VALID_BUFFER_GE_1MM"
    elif selected_ckpt is not None:
        selected_ckpt["selection_mode"] = "FIRST_CAUSAL_PROACTIVE_TRIGGER_BUFFER_1_TO_2MM"

    csv_p = os.path.join(AUDIT_ROOT, "n0_res_1426939_chronological_audit.csv")
    with open(csv_p, "w", newline="", encoding="utf-8") as cf:
        w = csv.DictWriter(cf, fieldnames=list(rows_out[0].keys()))
        w.writeheader()
        w.writerows(rows_out)

    npz_p = os.path.join(AUDIT_ROOT, "PK_C3_N0_RES_DONOR_causal_checkpoint_state.npz")
    if selected_state is not None:
        np.savez_compressed(
            npz_p,
            all_nids=np.array(all_nids, dtype=np.int64),
            phase_nids=np.array(phase_nids, dtype=np.int64),
            gp_eids=np.array([k[0] for k in sorted_gp_keys], dtype=np.int64),
            gp_kpts=np.array([k[1] for k in sorted_gp_keys], dtype=np.int64),
            u_term=selected_state["u"],
            d_term=selected_state["d"],
            lb_term=selected_state["lb"],
            lam_term=selected_state["lam"],
            h_term=selected_state["h"],
            terminal_step=np.array(selected_state["key"][0], dtype=np.int64),
            terminal_increment=np.array(selected_state["key"][1], dtype=np.int64),
            terminal_u2_mm=np.array(selected_state["u2"], dtype=np.float64),
            terminal_rf2_kN=np.array(selected_state["rf2"], dtype=np.float64),
        )

    peak_rec = max(rows_out, key=lambda r: r["rf2_rp_kN"])
    term_rec = rows_out[-1]
    summary = {
        "schema": "PKG312_N0_RES_1426939_CHRONOLOGICAL_AUDIT_V2_STREAMING",
        "pbs_job_id": "1426939.mmaster02",
        "sta_completed_successfully": bool(sta_info.get("completed_successfully")),
        "accepted_increments": len(rows_out),
        "exact_commit_key_coverage": exact_key_match,
        "duplicate_commit_records": total_dups,
        "all_residuals_ok": all_res_ok,
        "all_coverage_ok": all_cov_ok,
        "all_irrev_ok": all_irrev_ok,
        "all_hist_monotonic_ok": all_hist_ok,
        "worst_case_residuals": worst_res,
        "fil_vs_commit_parity": {
            "max_fil_vs_committed_d_diff": max_fil_comm_d_diff,
            "max_fil_vs_committed_lam_diff": max_fil_comm_lam_diff,
            "max_lb_recurrence_diff": max_lb_rec_diff,
            "min_committed_h_increment": min_hist_dh_all,
            "historical_min_raw_d": min_raw_d_all,
            "historical_max_raw_d": max_raw_d_all,
            "historical_undershoot_increments": hist_undershoot_count,
            "historical_overshoot_increments": hist_overshoot_count,
        },
        "peak_record": peak_rec,
        "terminal_record": term_rec,
        "selected_causal_donor_checkpoint": selected_ckpt,
        "energy_audit_CASE3_ENERGY_01": {
            "status": "OPEN",
            "cum_signed_w_ext_kNmm": w_ext_signed_cum,
            "cum_abs_w_ext_kNmm": w_ext_abs_cum,
            "terminal_e_elas_kNmm": term_rec["e_elas_kNmm"],
            "terminal_e_frac_kNmm": term_rec["e_frac_kNmm"],
            "terminal_e_total_kNmm": term_rec["e_total_kNmm"],
            "terminal_signed_gap_kNmm": w_ext_signed_cum - term_rec["e_total_kNmm"],
            "sum_abs_inc_gaps_kNmm": sum_abs_gaps,
            "max_abs_inc_gap_kNmm": max_abs_gap,
            "abs_gap_over_abs_work_pct": (100.0 * sum_abs_gaps / w_ext_abs_cum) if w_ext_abs_cum > 0 else 0.0,
        },
        "audit_runtime_seconds": round(time.time() - t0, 2),
    }
    json_p = os.path.join(AUDIT_ROOT, "n0_res_1426939_scientific_audit.json")
    with open(json_p, "w", encoding="utf-8") as jf:
        json.dump(summary, jf, indent=2)
    print(
        "[N0_RES AUDIT v2] DONE!",
        json.dumps(
            {
                "accepted_increments": summary["accepted_increments"],
                "exact_commit_key_coverage": exact_key_match,
                "all_residuals_ok": all_res_ok,
                "all_coverage_ok": all_cov_ok,
                "selected_ckpt": selected_ckpt,
                "runtime_s": summary["audit_runtime_seconds"],
            },
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
