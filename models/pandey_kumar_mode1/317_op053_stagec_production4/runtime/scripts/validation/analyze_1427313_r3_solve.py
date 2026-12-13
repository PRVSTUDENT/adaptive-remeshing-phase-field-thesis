# -*- coding: utf-8 -*-
"""Complete scientific & gate audit of live M1_MC_C3_N2_RES_R3_SOLVE (1427313.mmaster02) vs N1_CTRL (1427145)."""

from __future__ import division, print_function

import csv
import hashlib
import json
import math
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

PKG312_SRC = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "src"
)
if PKG312_SRC not in sys.path:
    sys.path.insert(0, PKG312_SRC)

import state_transfer_and_deck as std  # noqa: E402
from scripts.validation import probe_case3_stage_n2_physics as pr  # noqa: E402
from scripts.validation import generate_1427139_forensics_and_figure as gf  # noqa: E402
from scripts.validation import resolve_qa04_1427145_trajectory as qa04  # noqa: E402

EV313 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427313_n2_res_r3_solve")
EV145 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427145_n1_ctrl_solve_pass")
R3_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "n2_res_r3_adaptive")
R3_INP = os.path.join(R3_DIR, "PK_C3_N2_RES_R3_INCR_U.inp")
R3_TRANS_NPZ = os.path.join(R3_DIR, "PK_C3_N2_RES_R3_INCR_U_transferred_state.npz")
R3_EQ_NPZ = os.path.join(R3_DIR, "PK_C3_N2_RES_R3_damped_equilibrium_state.npz")
R3_AUDIT_JSON = os.path.join(R3_DIR, "n2_res_r3_preparation_audit.json")
N1_INP = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "n1_res_adaptive", "PK_C3_N1_RES_INCR_U.inp")
N1_NPZ = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427007_n1_res_solve", "PK_C3_N1_RES_INCR_U_causal_checkpoint_state_r1.npz")
PRESOLVE_JSON = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "n2_res_adaptive", "n2_res_g01_to_g05_presolve_audit.json")
FIG_OUT = os.path.join(REPO_ROOT, "results", "figures", "method_c_case3_n2_res", "fig_n2_res_r3_1427313_live_and_ctrl_compare.png")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def elem_sqrt_area(nodes, conn):
    pts = [nodes[n] for n in conn]
    x = [p[0] for p in pts]
    y = [p[1] for p in pts]
    area = 0.5 * abs(sum(x[i] * y[(i + 1) % len(pts)] - x[(i + 1) % len(pts)] * y[i] for i in range(len(pts))))
    return math.sqrt(area)


def connected_elem_front_set(nodes, quads, tris, d_elem_by_eid, thresh=0.5, notch_x=10.0, notch_y=70.0):
    all_elems = {}
    all_elems.update(quads)
    all_elems.update(tris)
    node_to_elems = {}
    active = set()
    seeds = set()
    for eid, conn in all_elems.items():
        if float(d_elem_by_eid[eid]) >= thresh:
            active.add(eid)
            for n in conn:
                node_to_elems.setdefault(n, set()).add(eid)
                x, y = nodes[n]
                if x <= notch_x + 0.35 and abs(y - notch_y) <= 0.60:
                    seeds.add(eid)
    conn_set = set()
    q = sorted(seeds)
    while q:
        cur = q.pop(0)
        if cur in conn_set:
            continue
        conn_set.add(cur)
        for n in all_elems[cur]:
            for nb in node_to_elems.get(n, ()):
                if nb in active and nb not in conn_set:
                    q.append(nb)
    if not conn_set:
        return {"connected_elements": [], "connected_elem_count": 0, "tip_x_mm": None, "tip_y_mm": None}
    best_e = max(conn_set, key=lambda e: max(nodes[n][0] for n in all_elems[e]))
    tip_n = max(all_elems[best_e], key=lambda n: nodes[n][0])
    return {
        "connected_elements": sorted(conn_set),
        "connected_elem_count": len(conn_set),
        "tip_x_mm": float(nodes[tip_n][0]),
        "tip_y_mm": float(nodes[tip_n][1]),
    }


def main():
    raw_odb = os.path.join(EV313, "n2_res_r3_1427313_odb_extract.json")
    with open(raw_odb, "r", encoding="utf-8") as fh:
        odb_data = json.load(fh)
    node_labels = [int(n) for n in odb_data["node_labels"]]
    nid_to_pos = {n: i for i, n in enumerate(node_labels)}

    mesh = std.sl.parse_case3_mesh_and_sets_from_inp(R3_INP)
    nodes, quads, tris, nsets = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"]
    mod = pr.build_sparse_model(nodes, quads, tris, nsets, pr.PROPS_MAT)
    all_nids = mod["all_nids"]
    nid_to_idx = mod["nid_to_idx"]
    phase_nids = mod["phase_nids"]
    p_idx = np.array([nid_to_idx[n] for n in phase_nids], dtype=np.int64)
    l0_mm = float(pr.PROPS_MAT[0])

    all_elems = {}
    all_elems.update(quads)
    all_elems.update(tris)
    h_by_eid = {eid: elem_sqrt_area(nodes, conn) for eid, conn in all_elems.items()}

    with open(PRESOLVE_JSON, "r", encoding="utf-8") as fh:
        pres = json.load(fh)
    g2 = pres["g02_and_g05_geometric_lineage_and_halo"]
    s586 = set(int(x) for x in g2["causal_r3mm_halo_newly_refined_eids"])
    s1173 = set(int(x) for x in g2["n1_res_halo_descendant_eids"])

    # Equilibrium init + transferred state
    z_tr = np.load(R3_TRANS_NPZ)
    z_eq = np.load(R3_EQ_NPZ)
    u_eq_map = {int(n): (float(xy[0]), float(xy[1])) for n, xy in zip(z_tr["all_nids"], z_tr["u_mapped"])}
    u2_hold = float(u_eq_map[int(nsets["N_RP"][0])][1])
    d_eq_map = {int(n): float(v) for n, v in zip(z_eq["phase_nids"], z_eq["d_eq"])}
    d_eq_vec = np.array([d_eq_map.get(n, 0.0) for n in all_nids], dtype=np.float64)
    lb_donor_map = {int(n): float(v) for n, v in zip(z_eq["phase_nids"], z_eq["lb_mapped_donor"])}

    # Parse STA, DAT (first 213 accepted only!), EB, U5, CR
    sta_map = qa04.parse_sta_accepted(os.path.join(EV313, "PK_C3_N2_RES_R3_INCR_U_sta.txt"))
    eb_rows = list(csv.DictReader(open(os.path.join(EV313, "uel_energy_balance.csv"), "r", encoding="utf-8")))
    u5_rows = list(csv.DictReader(open(os.path.join(EV313, "uel_u5_state_audit.csv"), "r", encoding="utf-8")))
    cr_rows = list(csv.DictReader(open(os.path.join(EV313, "uel_commit_rollback_audit.csv"), "r", encoding="utf-8")))
    assert len(sta_map) == 213 and len(eb_rows) == 213 and len(u5_rows) == 213

    dat_text = open(os.path.join(EV313, "PK_C3_N2_RES_R3_INCR_U_dat.txt"), "r", encoding="utf-8", errors="replace").read()
    dat_matches = re.findall(
        r"INCREMENT\s+(\d+)\s+SUMMARY.*?NODE FOOT-\s+U1\s+U2\s+RF1\s+RF2.*?\n\s*999999\s+([-\d.E+]+)\s+([-\d.E+]+)",
        dat_text, re.S,
    )
    # Trim trailing rejected Inc 213 DAT print
    dat_accepted = dat_matches[:213]

    traj = []
    w_ext_cum = 0.0
    e_tot_hold = float(eb_rows[0]["E_total_kNmm"])
    for k in range(213):
        step = int(eb_rows[k]["Step"])
        inc = int(eb_rows[k]["Increment"])
        srec = sta_map[(step, inc)]
        assert int(dat_accepted[k][0]) == inc
        u2_inc = float(dat_accepted[k][1])
        rf2 = float(dat_accepted[k][2])
        u2_tot = u2_hold + u2_inc
        du2 = 0.0 if k == 0 else (u2_tot - traj[-1]["u2_total_mm"])
        dw_ext = 0.0 if k == 0 else 0.5 * (rf2 + traj[-1]["rf2_kN"]) * du2
        w_ext_cum += dw_ext
        e_el = float(eb_rows[k]["E_elastic_kNmm"])
        e_fr = float(eb_rows[k]["E_fracture_kNmm"])
        e_tot = float(eb_rows[k]["E_total_kNmm"])
        lpf_exact = (u2_inc / 0.025) if step == 2 else None
        if step == 1:
            branch = "STEP1_HOLD"
        elif srec["solver_dlpf_from_sta"] < 0.0:
            branch = "RIKS_SNAPBACK_UNLOADING"
        else:
            branch = "RIKS_RELOADING_OR_FORWARD"
        traj.append({
            "seq": k + 1, "step": step, "inc": inc, "att": srec["att"], "equil_iters": srec["equil_iters"],
            "chronological_branch": branch,
            "solver_lpf_from_sta": srec["solver_lpf_from_sta"],
            "solver_dlpf_from_sta": srec["solver_dlpf_from_sta"],
            "lpf_exact_from_u2_inc": lpf_exact,
            "uel_step_time": float(eb_rows[k]["StepTime"]),
            "uel_total_time": float(eb_rows[k]["TotalTime"]),
            "u2_inc_mm": u2_inc, "u2_total_mm": u2_tot, "rf2_kN": rf2,
            "dw_ext_step2_kNmm": dw_ext, "w_ext_step2_cum_kNmm": w_ext_cum,
            "e_elastic_kNmm": e_el, "e_fracture_kNmm": e_fr, "e_total_kNmm": e_tot,
            "delta_e_total_since_hold_kNmm": e_tot - e_tot_hold,
            "signed_energy_defect_kNmm": w_ext_cum - (e_tot - e_tot_hold),
            "max_assembled_rd_abs": float(u5_rows[k]["MaxAssembledRdAbs"]),
            "max_phi_abs": float(u5_rows[k]["MaxPhiAbs"]),
            "min_slack_l": float(u5_rows[k]["MinSlackL"]),
            "min_slack_u": float(u5_rows[k]["MinSlackU"]),
            "min_d": float(u5_rows[k]["MinD"]),
            "max_d": float(u5_rows[k]["MaxD"]),
            "max_hist_trial": float(u5_rows[k]["MaxHistTrial"]),
            "max_hist_committed": float(u5_rows[k]["MaxHistCommitted"]),
            "min_delta_d_committed": float(u5_rows[k]["MinDeltaDCommitted"]),
        })

    csv_path = os.path.join(EV313, "n2_res_r3_1427313_trajectory.csv")
    with open(csv_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(traj[0].keys()))
        w.writeheader()
        w.writerows(traj)

    # Free DOFs for Hold residual verification
    fixed_u_dofs = set()
    for sname_bc in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in nsets[sname_bc]:
            idx = nid_to_idx[n]
            fixed_u_dofs.add(2 * idx)
            fixed_u_dofs.add(2 * idx + 1)
    free_u_dofs = np.array([k for k in range(2 * len(all_nids)) if k not in fixed_u_dofs], dtype=np.int64)

    ordered_keys = sorted(
        odb_data["key_fields"].keys(),
        key=lambda x: (0 if x.startswith("Step-1") else 1, odb_data["key_fields"][x]["inc"]),
    )
    hold_sdv = odb_data["key_fields"]["Step-1-Hold_inc_1"]
    hold_dmean_by_eid = {int(e): float(v) for e, v in zip(hold_sdv["eids"], hold_sdv["d_mean"])}
    hold_dmax_by_eid = {int(e): float(v) for e, v in zip(hold_sdv["eids"], hold_sdv["d_max"])}
    prev_dmean_by_eid = dict(hold_dmean_by_eid)
    prev_hmax_by_eid = {int(e): float(v) for e, v in zip(hold_sdv["eids"], hold_sdv["h_max"])}

    npz_payload = {
        "node_labels": np.array(node_labels, dtype=np.int64),
        "elem_labels": np.array(hold_sdv["eids"], dtype=np.int64),
    }
    key_audits = []
    for kf in ordered_keys:
        blk = odb_data["key_fields"][kf]
        u_arr_odb = np.array(blk["u"], dtype=np.float64)
        eids_sdv = [int(e) for e in blk["eids"]]
        dmean_by_eid = {e: float(v) for e, v in zip(eids_sdv, blk["d_mean"])}
        dmax_by_eid = {e: float(v) for e, v in zip(eids_sdv, blk["d_max"])}
        hmax_by_eid = {e: float(v) for e, v in zip(eids_sdv, blk["h_max"])}

        u_tot = np.zeros((len(all_nids), 2), dtype=np.float64)
        for i, n in enumerate(all_nids):
            ux0, uy0 = u_eq_map[n]
            dux, duy = u_arr_odb[nid_to_pos[n]]
            u_tot[i, 0] = ux0 + dux
            u_tot[i, 1] = uy0 + duy

        hold_free_mech_kN = None
        if kf == "Step-1-Hold_inc_1":
            _, _, R_u, _, _ = gf._assemble_monolithic(
                mod, u_tot, d_eq_vec, np.zeros_like(d_eq_vec), np.zeros_like(d_eq_vec),
                np.zeros((len(mod["q_eids"]), 4)), np.zeros((len(mod["t_eids"]),)),
                free_u_dofs, p_idx, include_kdu=False,
            )
            hold_free_mech_kN = float(np.max(np.abs(R_u[free_u_dofs])))

        fr05 = connected_elem_front_set(nodes, quads, tris, dmax_by_eid, thresh=0.5)
        fr09 = connected_elem_front_set(nodes, quads, tris, dmax_by_eid, thresh=0.9)
        c05_set = set(fr05["connected_elements"])
        c09_set = set(fr09["connected_elements"])
        new_elems_05 = [e for e in c05_set if hold_dmax_by_eid[e] < 0.5]
        new_h_ratios = [h_by_eid[e] / l0_mm for e in new_elems_05]

        step_id = 1 if kf.startswith("Step-1") else 2
        row = next(r for r in traj if r["step"] == step_id and r["inc"] == int(blk["inc"]))
        odb_frec = next(f for f in odb_data["steps"]["Step-1-Hold" if step_id == 1 else "Step-2-Advance"] if f["inc"] == int(blk["inc"]))

        key_audits.append({
            "key": kf, "step": step_id, "inc": int(blk["inc"]),
            "odb_frame_value_steptime": float(blk["odb_frame_value_steptime"]),
            "solver_lpf_from_sta": row["solver_lpf_from_sta"],
            "lpf_exact_from_u2_inc": row["lpf_exact_from_u2_inc"],
            "chronological_branch": row["chronological_branch"],
            "u2_inc_mm": row["u2_inc_mm"], "u2_total_mm": row["u2_total_mm"], "rf2_kN": row["rf2_kN"],
            "e_elastic_kNmm": row["e_elastic_kNmm"], "e_fracture_kNmm": row["e_fracture_kNmm"],
            "e_total_kNmm": row["e_total_kNmm"], "w_ext_step2_cum_kNmm": row["w_ext_step2_cum_kNmm"],
            "signed_energy_defect_kNmm": row["signed_energy_defect_kNmm"],
            "sdv1_gp_min_d": odb_frec["sdv1_min"], "sdv1_gp_max_d": odb_frec["sdv1_max"],
            "sdv1_gp_count_ge_05": odb_frec["sdv1_ge_05"], "sdv1_gp_count_ge_09": odb_frec["sdv1_ge_09"],
            "connected_tip_0p5_x_mm": fr05["tip_x_mm"], "connected_tip_0p5_y_mm": fr05["tip_y_mm"],
            "connected_elems_0p5": fr05["connected_elem_count"],
            "connected_0p5_intersection_with_586": len(c05_set & s586),
            "connected_0p5_intersection_with_1173": len(c05_set & s1173),
            "connected_tip_0p9_x_mm": fr09["tip_x_mm"], "connected_tip_0p9_y_mm": fr09["tip_y_mm"],
            "connected_elems_0p9": fr09["connected_elem_count"],
            "connected_0p9_intersection_with_586": len(c09_set & s586),
            "newly_broken_elems_0p5_h_over_l0_min": min(new_h_ratios) if new_h_ratios else None,
            "newly_broken_elems_0p5_h_over_l0_max": max(new_h_ratios) if new_h_ratios else None,
            "min_elem_dmean_vs_hold": min(dmean_by_eid[e] - hold_dmean_by_eid[e] for e in eids_sdv),
            "min_elem_dmax_vs_hold": min(dmax_by_eid[e] - hold_dmax_by_eid[e] for e in eids_sdv),
            "min_elem_dmean_vs_prev_keyframe": min(dmean_by_eid[e] - prev_dmean_by_eid[e] for e in eids_sdv),
            "min_elem_hmax_vs_prev_keyframe": min(hmax_by_eid[e] - prev_hmax_by_eid[e] for e in eids_sdv),
            "hold_free_mech_residual_kN": hold_free_mech_kN,
        })
        prev_dmean_by_eid = dmean_by_eid
        prev_hmax_by_eid = hmax_by_eid
        safe_k = kf.replace("-", "_")
        npz_payload[f"{safe_k}__u_inc"] = u_arr_odb.astype(np.float64)
        npz_payload[f"{safe_k}__lam_inc"] = np.array(blk["lam_inc"], dtype=np.float64)
        npz_payload[f"{safe_k}__sdv1_dmean"] = np.array(blk["d_mean"], dtype=np.float64)
        npz_payload[f"{safe_k}__sdv1_dmax"] = np.array(blk["d_max"], dtype=np.float64)

    npz_out = os.path.join(EV313, "n2_res_r3_1427313_key_frames.npz")
    np.savez_compressed(npz_out, **npz_payload)

    # Node 1001610 diagnosis
    n1001610_xy = list(nodes[1001610]) if 1001610 in nodes else None
    n1001610_deq = d_eq_map.get(1001610)
    n1001610_lb = lb_donor_map.get(1001610)

    # Compare vs N1_CTRL 1427145 along matched u2 window
    ctrl_rows = list(csv.DictReader(open(os.path.join(EV145, "n1_ctrl_1427145_trajectory.csv"), "r", encoding="utf-8")))
    with open(R3_AUDIT_JSON, "r", encoding="utf-8") as fh:
        r3_prep = json.load(fh)

    commits = [r for r in cr_rows if r["Event"].strip() == "LOP2_COMMIT"]
    rollbacks = [r for r in cr_rows if r["Event"].strip() == "LOP1_ROLLBACK_BEFORE_RESTORE"]
    hold_kf = key_audits[0]
    fin_kf = key_audits[-1]
    donor_rf2 = 3.446433099921937

    summary = {
        "schema": "PKG312_1427313_N2_RES_R3_LIVE_AUDIT_V1",
        "pbs_job_id": "1427313.mmaster02",
        "reservation_id": "RES-M1C3-N2-C4B53486FD30-M1_MC_C3_N2_RES_R3_SOLVE",
        "exit_status": 1,
        "termination_classification": "PARTIAL_RUN_INC_213_6U_NODE_1001610_DIVERGENCE_AFTER_213_ACCEPTED_INCS",
        "cput": "00:19:00",
        "walltime": "00:19:28",
        "mem_kb": 4872840,
        "accepted_increments_total": 213,
        "step1_hold_increments": 1,
        "step1_hold_iters": 1,
        "step2_advance_increments": 212,
        "lop2_commit_events": len(commits),
        "lop2_commit_coverage_pct": 100.0 * len(commits) / 213.0,
        "rollback_restore_events": len(rollbacks),
        "hold_gate": {
            "passed": (3.274111 <= hold_kf["rf2_kN"] <= 3.618755) and (hold_kf["hold_free_mech_residual_kN"] < 1e-9),
            "rf2_kN": hold_kf["rf2_kN"],
            "donor_rf2_kN": donor_rf2,
            "diff_vs_donor_pct": 100.0 * (hold_kf["rf2_kN"] - donor_rf2) / donor_rf2,
            "diff_vs_offline_eq_kN": hold_kf["rf2_kN"] - r3_prep["case3_energy_01_accounting"]["offline_equilibrium_r3_init"]["rf2_kN"],
            "hold_free_mech_residual_kN": hold_kf["hold_free_mech_residual_kN"],
            "e_elastic_kNmm": hold_kf["e_elastic_kNmm"],
            "e_fracture_kNmm": hold_kf["e_fracture_kNmm"],
            "e_total_kNmm": hold_kf["e_total_kNmm"],
            "connected_tip_0p5_x_mm": hold_kf["connected_tip_0p5_x_mm"],
            "connected_tip_0p5_y_mm": hold_kf["connected_tip_0p5_y_mm"],
            "connected_elems_0p5": hold_kf["connected_elems_0p5"],
            "connected_0p5_intersection_with_586": hold_kf["connected_0p5_intersection_with_586"],
        },
        "advance_gate": {
            "terminal_accepted_inc": 212,
            "terminal_u2_total_mm": fin_kf["u2_total_mm"],
            "terminal_rf2_kN": fin_kf["rf2_kN"],
            "terminal_solver_lpf_from_sta": fin_kf["solver_lpf_from_sta"],
            "terminal_lpf_exact_from_u2_inc": fin_kf["lpf_exact_from_u2_inc"],
            "terminal_uel_step_time": fin_kf["odb_frame_value_steptime"],
            "connected_tip_0p5_growth_past_live_hold_mm": fin_kf["connected_tip_0p5_x_mm"] - hold_kf["connected_tip_0p5_x_mm"],
            "connected_tip_0p9_growth_past_live_hold_mm": fin_kf["connected_tip_0p9_x_mm"] - hold_kf["connected_tip_0p9_x_mm"],
            "terminal_connected_0p5_intersection_with_586": fin_kf["connected_0p5_intersection_with_586"],
            "terminal_connected_0p9_intersection_with_586": fin_kf["connected_0p9_intersection_with_586"],
            "terminal_connected_0p5_intersection_with_1173": fin_kf["connected_0p5_intersection_with_1173"],
            "newly_broken_elems_0p5_h_over_l0_range": [fin_kf["newly_broken_elems_0p5_h_over_l0_min"], fin_kf["newly_broken_elems_0p5_h_over_l0_max"]],
            "causal_halo_penetration_gate_passed": (
                (fin_kf["connected_tip_0p5_x_mm"] - hold_kf["connected_tip_0p5_x_mm"]) > 0.1
                and fin_kf["connected_0p5_intersection_with_586"] > 0
            ),
            "full_schedule_lpf_1p0_completed": False,
        },
        "max_across_213_accepted_incs": {
            "max_assembled_rd_abs": max(r["max_assembled_rd_abs"] for r in traj),
            "max_phi_abs": max(r["max_phi_abs"] for r in traj),
            "min_slack_l": min(r["min_slack_l"] for r in traj),
            "min_slack_u": min(r["min_slack_u"] for r in traj),
            "min_d": min(r["min_d"] for r in traj),
            "max_d": max(r["max_d"] for r in traj),
            "min_delta_d_committed": min(r["min_delta_d_committed"] for r in traj),
        },
        "case3_energy_01_live_chain": {
            "step2_cumulative_w_ext_kNmm": traj[-1]["w_ext_step2_cum_kNmm"],
            "step2_delta_e_total_kNmm": traj[-1]["delta_e_total_since_hold_kNmm"],
            "step2_signed_energy_defect_kNmm": traj[-1]["signed_energy_defect_kNmm"],
        },
        "inc_213_failure_diagnosis": {
            "failing_step": 2, "failing_inc": 213, "failing_attempt": "6U",
            "failing_node": 1001610, "node_1001610_xy_mm": n1001610_xy,
            "node_1001610_d_eq_init": n1001610_deq, "node_1001610_lb_donor": n1001610_lb,
            "msg_largest_scaled_residual_dof3": 1.289e-8,
            "msg_largest_scaled_residual_dof4_moment": -2.227e-6,
            "mechanism": "Tight PDAS active-set alternation / arc-length stalling (dLPF ~ 1e-9..7.99e-7) at node 1001610 DOF 3/4 near LPF=0.197 after penetrating the 586-element newly refined halo",
        },
        "key_frame_audits": key_audits,
        "key_frames_npz_sha256": sha256_file(npz_out),
        "trajectory_csv_sha256": sha256_file(csv_path),
    }

    audit_path = os.path.join(EV313, "n2_res_r3_1427313_scientific_audit.json")
    with open(audit_path, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)

    os.remove(raw_odb)

    # 2x2 publication-quality comparison figure (QA04/QA05/QA06 compliant!)
    os.makedirs(os.path.dirname(FIG_OUT), exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(15.5, 11.0), dpi=220)

    # Panel A: Parametric RIKS RF2 vs u2 (R3 1427313 vs N1_CTRL 1427145)
    c_u2 = [float(r["u2_total_mm"]) for r in ctrl_rows]
    c_rf = [float(r["rf2_kN"]) for r in ctrl_rows]
    r_u2 = [r["u2_total_mm"] for r in traj]
    r_rf = [r["rf2_kN"] for r in traj]
    axes[0, 0].plot(c_u2, c_rf, "-b", lw=1.6, alpha=0.85, label="N1_CTRL 1427145 (234 incs, STA LPF=1.02)")
    axes[0, 0].plot(r_u2, r_rf, "-r", lw=2.0, label="N2_RES_R3 1427313 (213 incs, Inc212 STA LPF=0.197)")
    axes[0, 0].plot(r_u2[0], r_rf[0], "go", ms=7, label=f"Live R3 Hold (1 it, RF2={r_rf[0]:.3f} kN)")
    axes[0, 0].plot(c_u2[0], c_rf[0], "ko", ms=6, label=f"Donor/N1 Hold (RF2={c_rf[0]:.3f} kN)")
    axes[0, 0].set_title("Parametric Load-Displacement (N2_RES_R3 vs N1_CTRL)")
    axes[0, 0].set_xlabel("Total top-hole displacement u2 [mm]")
    axes[0, 0].set_ylabel("Reaction force RF2 [kN]")
    axes[0, 0].grid(True, alpha=0.3)
    axes[0, 0].legend(fontsize=8.0, loc="best")

    # Panel B: Energy comparison vs u2_total (or vs accepted seq / fracture energy vs u2)
    axes[0, 1].plot(c_u2, [float(r["e_fracture_kNmm"]) for r in ctrl_rows], "--b", lw=1.6, label="N1_CTRL E_fracture [kNmm]")
    axes[0, 1].plot(r_u2, [r["e_fracture_kNmm"] for r in traj], "-r", lw=2.0, label="N2_RES_R3 E_fracture [kNmm]")
    axes[0, 1].plot(c_u2, [float(r["e_total_kNmm"]) for r in ctrl_rows], ":b", lw=1.4, label="N1_CTRL E_total [kNmm]")
    axes[0, 1].plot(r_u2, [r["e_total_kNmm"] for r in traj], "-k", lw=1.6, label="N2_RES_R3 E_total [kNmm]")
    axes[0, 1].set_title("CASE3-ENERGY-01 Comparison (Refined Halo Softening vs Coarse CTRL)")
    axes[0, 1].set_xlabel("Total top-hole displacement u2 [mm]")
    axes[0, 1].set_ylabel("Energy [kNmm]")
    axes[0, 1].grid(True, alpha=0.3)
    axes[0, 1].legend(fontsize=8.0, loc="best")

    # Panel C: N2_RES_R3 Live Hold Inc 1 SDV1 + 586 causal halo outline
    xlim_m, ylim_m = (9.0, 21.0), (65.0, 74.5)
    pc_hold = gf._poly_collection_from_mesh(
        nodes, quads, tris, xlim_m, ylim_m,
        lambda eid, _c: hold_dmean_by_eid[eid], cmap="inferno", norm=plt.Normalize(0.0, 1.0), edge_lw=0.10,
    )
    axes[1, 0].add_collection(pc_hold)
    # Outline 586 causal newly refined elements in cyan
    halo_pc = gf._poly_collection_from_mesh(
        nodes, {e: quads[e] for e in quads if e in s586}, {e: tris[e] for e in tris if e in s586},
        xlim_m, ylim_m, lambda _e, _c: "none", cmap=None, edge_lw=0.35,
    )
    halo_pc.set_edgecolor("cyan")
    halo_pc.set_alpha(0.35)
    axes[1, 0].add_collection(halo_pc)
    axes[1, 0].plot(hold_kf["connected_tip_0p5_x_mm"], hold_kf["connected_tip_0p5_y_mm"], "wo", ms=6, mec="k",
                    label=f"Live R3 Hold tip ({hold_kf['connected_tip_0p5_x_mm']:.2f}, {hold_kf['connected_tip_0p5_y_mm']:.2f}), halo586=0")
    axes[1, 0].set_xlim(*xlim_m)
    axes[1, 0].set_ylim(*ylim_m)
    axes[1, 0].set_aspect("equal")
    axes[1, 0].set_title("R3 Step-1-Hold Inc 1 (1 it) + 586-Elem Causal Halo (Cyan)")
    axes[1, 0].set_xlabel("x [mm]")
    axes[1, 0].set_ylabel("y [mm]")
    axes[1, 0].legend(fontsize=7.8, loc="lower left")

    # Panel D: N2_RES_R3 Inc 212 SDV1 showing full penetration into 586 halo + node 1001610
    fin_dmean_by_eid = {int(e): float(v) for e, v in zip(odb_data["key_fields"]["Step-2-Advance_inc_212"]["eids"], odb_data["key_fields"]["Step-2-Advance_inc_212"]["d_mean"])}
    pc_fin = gf._poly_collection_from_mesh(
        nodes, quads, tris, xlim_m, ylim_m,
        lambda eid, _c: fin_dmean_by_eid[eid], cmap="inferno", norm=plt.Normalize(0.0, 1.0), edge_lw=0.10,
    )
    axes[1, 1].add_collection(pc_fin)
    axes[1, 1].plot(hold_kf["connected_tip_0p5_x_mm"], hold_kf["connected_tip_0p5_y_mm"], "wo", ms=5, mec="k", label="Live R3 Hold tip")
    axes[1, 1].plot(fin_kf["connected_tip_0p5_x_mm"], fin_kf["connected_tip_0p5_y_mm"], "c*", ms=10, mec="k",
                    label=f"Inc 212 tip ({fin_kf['connected_tip_0p5_x_mm']:.2f}, {fin_kf['connected_tip_0p5_y_mm']:.2f}), 586-hit={fin_kf['connected_0p5_intersection_with_586']}")
    if n1001610_xy is not None:
        axes[1, 1].plot(n1001610_xy[0], n1001610_xy[1], "g^", ms=7, mec="w", label=f"Inc213 Node 1001610 ({n1001610_xy[0]:.2f}, {n1001610_xy[1]:.2f})")
    axes[1, 1].set_xlim(*xlim_m)
    axes[1, 1].set_ylim(*ylim_m)
    axes[1, 1].set_aspect("equal")
    axes[1, 1].set_title("R3 Step-2-Advance Inc 212: Forward Growth Into Causal Halo")
    axes[1, 1].set_xlabel("x [mm]")
    axes[1, 1].set_ylabel("y [mm]")
    axes[1, 1].legend(fontsize=7.3, loc="lower left")
    fig.colorbar(pc_fin, ax=axes[1, 1], fraction=0.046, pad=0.04, label="Element mean SDV1 d")

    fig.tight_layout()
    fig.savefig(FIG_OUT, dpi=220)
    plt.close(fig)
    print("R3_AUDIT_OK", audit_path, sha256_file(audit_path))
    print("HOLD RF2:", hold_kf["rf2_kN"], "diff%:", summary["hold_gate"]["diff_vs_donor_pct"], "free_mech:", hold_kf["hold_free_mech_residual_kN"])
    print("TIP d>=0.5:", hold_kf["connected_tip_0p5_x_mm"], "->", fin_kf["connected_tip_0p5_x_mm"],
          "growth:", summary["advance_gate"]["connected_tip_0p5_growth_past_live_hold_mm"],
          "halo586:", hold_kf["connected_0p5_intersection_with_586"], "->", fin_kf["connected_0p5_intersection_with_586"],
          "halo1173:", fin_kf["connected_0p5_intersection_with_1173"],
          "h/l0:", summary["advance_gate"]["newly_broken_elems_0p5_h_over_l0_range"])
    print("NODE 1001610:", n1001610_xy, "d_eq:", n1001610_deq, "lb:", n1001610_lb)
    print("W_ext:", traj[-1]["w_ext_step2_cum_kNmm"], "dE_tot:", traj[-1]["delta_e_total_since_hold_kNmm"], "defect:", traj[-1]["signed_energy_defect_kNmm"])
    print("FIG_OK", FIG_OUT, sha256_file(FIG_OUT))


if __name__ == "__main__":
    main()
