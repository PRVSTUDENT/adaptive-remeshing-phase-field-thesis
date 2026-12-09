# -*- coding: utf-8 -*-
"""Postprocess 1427145 (N1_CTRL_SOLVE) ODB/CSV evidence and 1427194 (N2_RES_R3_DC) audit."""

from __future__ import division, print_function

import csv
import hashlib
import json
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


EV145 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427145_n1_ctrl_solve_pass")
EV194 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427194_n2_res_r3_dc_pass")
N1_CTRL_INP = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc",
    "n1_res_ctrl_same_mesh", "PK_C3_N1_CTRL_INCR_U.inp"
)
DONOR_NPZ = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc",
    "n1_res_ctrl_same_mesh", "PK_C3_N1_CTRL_INCR_U_transferred_state.npz"
)
R3_AUDIT_JSON = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc",
    "n2_res_r3_adaptive", "n2_res_r3_preparation_audit.json"
)
FIG_OUT = os.path.join(
    REPO_ROOT, "results", "figures", "method_c_case3_n2_res",
    "fig_n1_ctrl_1427145_trajectory_and_r3_dc_ready.png"
)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def connected_elem_front(nodes, quads, tris, d_elem_by_eid, thresh=0.5, notch_x=10.0, notch_y=70.0):
    """Notch-connected d >= thresh element cluster from element-wise SDV1 values."""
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
        return {"connected_elem_count": 0, "tip_x_mm": None, "tip_y_mm": None}
    best_e = max(conn_set, key=lambda e: max(nodes[n][0] for n in all_elems[e]))
    tip_n = max(all_elems[best_e], key=lambda n: nodes[n][0])
    return {
        "connected_elem_count": len(conn_set),
        "tip_x_mm": float(nodes[tip_n][0]),
        "tip_y_mm": float(nodes[tip_n][1]),
    }


def audit_dat_warnings(dat_path):
    lines = open(dat_path, "r", encoding="utf-8", errors="replace").readlines()
    warnings, errors, distorted = [], [], []
    total_banner = None
    in_dist = False
    for idx, line in enumerate(lines, 1):
        s = line.strip()
        if "***WARNING:" in line:
            warnings.append({"line": idx, "text": s})
            in_dist = "elements are distorted" in line
        elif in_dist:
            if s.startswith("*STEP"):
                in_dist = False
            elif s and s[0].isdigit():
                parts = s.split()
                if len(parts) >= 3:
                    distorted.append({"elem": int(parts[0]), "angle_deg": float(parts[1]), "adjusted": parts[2]})
        if "***ERROR:" in line:
            errors.append({"line": idx, "text": s})
        m = re.search(r"WITH\s+(\d+)\s+WARNING MESSAGES ON THE DAT FILE", line)
        if m:
            total_banner = int(m.group(1))
    cats = {"distorted_elements": 0, "uel_element_output": 0, "riks_nlgeom": 0, "inactive_rp_dof": 0, "other": 0}
    for w in warnings:
        t = w["text"]
        if "elements are distorted" in t:
            cats["distorted_elements"] += 1
        elif "*ELEMENT OUTPUT OPTION IS NOT SUPPORTED" in t:
            cats["uel_element_output"] += 1
        elif "NLGEOM FLAG SHOULD BE ACTIVATED" in t:
            cats["riks_nlgeom"] += 1
        elif "DEGREE OF FREEDOM 1 IS NOT ACTIVE ON NODE 999999" in t:
            cats["inactive_rp_dof"] += 1
        else:
            cats["other"] += 1
    return {
        "banner_warning_count": total_banner,
        "enumerated_warning_count": len(warnings),
        "error_count": len(errors),
        "categories": cats,
        "distorted_elements": distorted,
    }


def main():
    raw_odb_json = os.path.join(EV145, "n1_ctrl_1427145_odb_summary.json")
    raw_sdv_json = os.path.join(EV145, "n1_ctrl_1427145_sdv_key_frames.json")
    with open(raw_odb_json, "r", encoding="utf-8") as fh:
        odb_data = json.load(fh)
    with open(raw_sdv_json, "r", encoding="utf-8") as fh:
        sdv_data = json.load(fh)

    node_labels = [int(n) for n in odb_data["node_labels"]]
    nid_to_pos = {n: i for i, n in enumerate(node_labels)}

    mesh = std.sl.parse_case3_mesh_and_sets_from_inp(N1_CTRL_INP)
    nodes, quads, tris, nsets = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"]
    mod = pr.build_sparse_model(nodes, quads, tris, nsets, pr.PROPS_MAT)
    all_nids = mod["all_nids"]
    nid_to_idx = mod["nid_to_idx"]
    phase_nids = mod["phase_nids"]
    p_idx = np.array([nid_to_idx[n] for n in phase_nids], dtype=np.int64)
    dz = np.load(DONOR_NPZ)
    u_donor_tot = {int(n): (float(xy[0]), float(xy[1])) for n, xy in zip(dz["all_nids"], dz["u_mapped"])}
    u2_hold = float(u_donor_tot[int(nsets["N_RP"][0])][1])
    d_donor = {int(n): float(v) for n, v in zip(dz["phase_nids"], dz["d_base"])}
    d_donor_vec = np.array([d_donor.get(n, 0.0) for n in all_nids], dtype=np.float64)

    dat_text = open(os.path.join(EV145, "PK_C3_N1_CTRL_INCR_U_dat.txt"), "r", encoding="utf-8", errors="replace").read()
    dat_matches = re.findall(
        r"INCREMENT\s+(\d+)\s+SUMMARY.*?NODE FOOT-\s+U1\s+U2\s+RF1\s+RF2.*?\n\s*999999\s+([-\d.E+]+)\s+([-\d.E+]+)",
        dat_text,
        re.S,
    )
    eb_rows = list(csv.DictReader(open(os.path.join(EV145, "uel_energy_balance.csv"), "r", encoding="utf-8")))
    u5_rows = list(csv.DictReader(open(os.path.join(EV145, "uel_u5_state_audit.csv"), "r", encoding="utf-8")))
    cr_rows = list(csv.DictReader(open(os.path.join(EV145, "uel_commit_rollback_audit.csv"), "r", encoding="utf-8")))
    assert len(dat_matches) == 234 and len(eb_rows) == 234 and len(u5_rows) == 234

    traj = []
    for k in range(234):
        step_num = int(eb_rows[k]["Step"])
        inc_num = int(eb_rows[k]["Increment"])
        assert int(dat_matches[k][0]) == inc_num
        u2_inc = float(dat_matches[k][1])
        rf2_kN = float(dat_matches[k][2])
        traj.append({
            "seq": k + 1,
            "step": step_num,
            "inc": inc_num,
            "u2_inc_mm": u2_inc,
            "u2_total_mm": u2_hold + u2_inc,
            "rf2_kN": rf2_kN,
            "e_elastic_kNmm": float(eb_rows[k]["E_elastic_kNmm"]),
            "e_fracture_kNmm": float(eb_rows[k]["E_fracture_kNmm"]),
            "e_total_kNmm": float(eb_rows[k]["E_total_kNmm"]),
            "max_assembled_rd_abs": float(u5_rows[k]["MaxAssembledRdAbs"]),
            "max_phi_abs": float(u5_rows[k]["MaxPhiAbs"]),
            "min_slack_l": float(u5_rows[k]["MinSlackL"]),
            "min_slack_u": float(u5_rows[k]["MinSlackU"]),
            "min_d": float(u5_rows[k]["MinD"]),
            "max_d": float(u5_rows[k]["MaxD"]),
            "max_hist_committed": float(u5_rows[k]["MaxHistCommitted"]),
            "min_delta_d_committed": float(u5_rows[k]["MinDeltaDCommitted"]),
        })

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
    key_audits = []
    hold_sdv = sdv_data["Step-1-Hold_inc_1"]
    hold_dmean_by_eid = {int(e): float(v) for e, v in zip(hold_sdv["eids"], hold_sdv["d_mean"])}
    hold_dmax_by_eid = {int(e): float(v) for e, v in zip(hold_sdv["eids"], hold_sdv["d_max"])}
    prev_dmean_by_eid = dict(hold_dmean_by_eid)
    npz_payload = {
        "node_labels": np.array(node_labels, dtype=np.int64),
        "elem_labels": np.array(hold_sdv["eids"], dtype=np.int64),
    }

    for kf in ordered_keys:
        blk = odb_data["key_fields"][kf]
        sdv = sdv_data[kf]
        u_arr_odb = np.array(blk["u"], dtype=np.float64)
        eids_sdv = [int(e) for e in sdv["eids"]]
        dmean_by_eid = {e: float(v) for e, v in zip(eids_sdv, sdv["d_mean"])}
        dmax_by_eid = {e: float(v) for e, v in zip(eids_sdv, sdv["d_max"])}

        # Map element-wise SDV1 mean to nodal array via area/simple average for visualization + residual check at Hold
        u_tot = np.zeros((len(all_nids), 2), dtype=np.float64)
        for i, n in enumerate(all_nids):
            ux0, uy0 = u_donor_tot[n]
            dux, duy = u_arr_odb[nid_to_pos[n]]
            u_tot[i, 0] = ux0 + dux
            u_tot[i, 1] = uy0 + duy

        max_free_mech_kN = None
        if kf == "Step-1-Hold_inc_1":
            _, _, R_u, _, _ = gf._assemble_monolithic(
                mod, u_tot, d_donor_vec, np.zeros_like(d_donor_vec), np.zeros_like(d_donor_vec),
                np.zeros((len(mod["q_eids"]), 4)), np.zeros((len(mod["t_eids"]),)),
                free_u_dofs, p_idx, include_kdu=False,
            )
            max_free_mech_kN = float(np.max(np.abs(R_u[free_u_dofs])))

        fr05 = connected_elem_front(nodes, quads, tris, dmax_by_eid, thresh=0.5)
        fr09 = connected_elem_front(nodes, quads, tris, dmax_by_eid, thresh=0.9)
        min_dmean_vs_hold = min(dmean_by_eid[e] - hold_dmean_by_eid[e] for e in eids_sdv)
        min_dmax_vs_hold = min(dmax_by_eid[e] - hold_dmax_by_eid[e] for e in eids_sdv)
        min_dmean_vs_prev = min(dmean_by_eid[e] - prev_dmean_by_eid[e] for e in eids_sdv)
        prev_dmean_by_eid = dmean_by_eid

        step_id = 1 if kf.startswith("Step-1") else 2
        row = next(r for r in traj if r["step"] == step_id and r["inc"] == int(blk["inc"]))
        key_audits.append({
            "key": kf,
            "step": step_id,
            "inc": int(blk["inc"]),
            "odb_frame_value_steptime": float(blk["frameValue"]) if step_id == 2 else 1.0,
            "lpf_exact_from_u2_inc": (row["u2_inc_mm"] / 0.025) if step_id == 2 else None,
            "u2_inc_mm": row["u2_inc_mm"],
            "u2_total_mm": row["u2_total_mm"],
            "rf2_kN": row["rf2_kN"],
            "e_elastic_kNmm": row["e_elastic_kNmm"],
            "e_fracture_kNmm": row["e_fracture_kNmm"],
            "e_total_kNmm": row["e_total_kNmm"],
            "sdv1_gp_min_d": float(sdv["gp_min_d"]),
            "sdv1_gp_max_d": float(sdv["gp_max_d"]),
            "sdv1_gp_count_ge_05": int(sdv["gp_count_ge_05"]),
            "sdv1_gp_count_ge_09": int(sdv["gp_count_ge_09"]),
            "connected_tip_0p5_x_mm": fr05["tip_x_mm"],
            "connected_tip_0p5_y_mm": fr05["tip_y_mm"],
            "connected_elems_0p5": fr05["connected_elem_count"],
            "connected_tip_0p9_x_mm": fr09["tip_x_mm"],
            "connected_tip_0p9_y_mm": fr09["tip_y_mm"],
            "connected_elems_0p9": fr09["connected_elem_count"],
            "min_elem_dmean_vs_hold": float(min_dmean_vs_hold),
            "min_elem_dmax_vs_hold": float(min_dmax_vs_hold),
            "min_elem_dmean_vs_prev_keyframe": float(min_dmean_vs_prev),
            "hold_free_mech_residual_kN": max_free_mech_kN,
        })
        safe_k = kf.replace("-", "_")
        npz_payload[f"{safe_k}__u_inc"] = u_arr_odb.astype(np.float64)
        npz_payload[f"{safe_k}__lam_inc"] = np.array(blk["d"], dtype=np.float64)
        npz_payload[f"{safe_k}__sdv1_dmean"] = np.array(sdv["d_mean"], dtype=np.float64)
        npz_payload[f"{safe_k}__sdv1_dmax"] = np.array(sdv["d_max"], dtype=np.float64)

    npz_out = os.path.join(EV145, "n1_ctrl_1427145_key_frames.npz")
    np.savez_compressed(npz_out, **npz_payload)

    commits = [r for r in cr_rows if r["Event"].strip() == "LOP2_COMMIT"]
    rollbacks = [r for r in cr_rows if r["Event"].strip() == "LOP1_ROLLBACK_BEFORE_RESTORE"]
    w141 = audit_dat_warnings(
        os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427141_n1_ctrl_dc_pass", "PK_C3_N1_CTRL_INCR_U_DC_dat.txt")
    )
    w194 = audit_dat_warnings(os.path.join(EV194, "PK_C3_N2_RES_R3_INCR_U_DC_dat.txt"))
    w145 = audit_dat_warnings(os.path.join(EV145, "PK_C3_N1_CTRL_INCR_U_dat.txt"))

    with open(R3_AUDIT_JSON, "r", encoding="utf-8") as fh:
        r3_audit = json.load(fh)
    with open(os.path.join(EV194, "N2_DATACHECK_RECEIPT.json"), "r", encoding="utf-8") as fh:
        rec194 = json.load(fh)

    summary = {
        "schema": "PKG312_1427145_AND_1427194_AUDIT_V1",
        "job_1427145_n1_ctrl_solve": {
            "pbs_job_id": "1427145.mmaster02",
            "reservation_id": "RES-M1C3-N2-A09B1465078E-M1_MC_C3_N1_CTRL_SOLVE",
            "exit_status": 0,
            "cput": "00:18:28",
            "walltime": "00:18:55",
            "mem_kb": 4577220,
            "accepted_increments_total": 234,
            "step1_hold_increments": 1,
            "step1_hold_iters": 1,
            "step2_advance_increments": 233,
            "lop2_commit_events": len(commits),
            "lop2_commit_coverage_pct": 100.0 * len(commits) / 234.0,
            "rollback_restore_events": len(rollbacks),
            "hold_inc1_rf2_kN": traj[0]["rf2_kN"],
            "donor_1427007_rf2_kN": 3.446433099921937,
            "hold_rf2_diff_pct": 100.0 * (traj[0]["rf2_kN"] - 3.446433099921937) / 3.446433099921937,
            "terminal_inc233": traj[-1],
            "peak_rf2_point": max(traj, key=lambda r: r["rf2_kN"]),
            "min_rf2_point": min(traj, key=lambda r: r["rf2_kN"]),
            "max_across_234_incs": {
                "max_assembled_rd_abs": max(r["max_assembled_rd_abs"] for r in traj),
                "max_phi_abs": max(r["max_phi_abs"] for r in traj),
                "min_slack_l": min(r["min_slack_l"] for r in traj),
                "min_slack_u": min(r["min_slack_u"] for r in traj),
                "min_d": min(r["min_d"] for r in traj),
                "max_d": max(r["max_d"] for r in traj),
                "min_delta_d_committed": min(r["min_delta_d_committed"] for r in traj),
            },
            "key_frame_audits": key_audits,
            "dat_warnings": w145,
            "key_frames_npz_sha256": sha256_file(npz_out),
        },
        "job_1427194_n2_res_r3_dc": {
            "pbs_job_id": "1427194.mmaster02",
            "reservation_id": rec194["reservation_id"],
            "passed": rec194["passed"],
            "dc_rc": rec194["dc_rc"],
            "receipt_sha256": sha256_file(os.path.join(EV194, "N2_DATACHECK_RECEIPT.json")),
            "dat_warnings": w194,
        },
        "warning_reconciliation_1427141": w141,
    }

    audit_path = os.path.join(EV145, "n1_ctrl_1427145_audit.json")
    with open(audit_path, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)

    os.remove(raw_odb_json)
    os.remove(raw_sdv_json)

    # 3-panel diagnostic figure comparing 1427145 N1_CTRL vs 1427139 fail vs N2_RES_R3 init
    os.makedirs(os.path.dirname(FIG_OUT), exist_ok=True)
    fig, axes = plt.subplots(1, 3, figsize=(16.8, 5.2), dpi=220)

    u2s = [r["u2_total_mm"] for r in traj]
    rf2s = [r["rf2_kN"] for r in traj]
    axes[0].plot(u2s, rf2s, "-b", lw=1.8, label="N1_CTRL 1427145 (234 incs, LPF=1.02)")
    axes[0].plot(u2s[0], rf2s[0], "ko", ms=6, label=f"N1_CTRL Hold ({rf2s[0]:.3f} kN)")
    eq_rf2 = r3_audit["case3_energy_01_accounting"]["offline_equilibrium_r3_init"]["rf2_kN"]
    axes[0].plot(u2s[0], eq_rf2, "gs", ms=7, label=f"N2_RES_R3 Opt1 init ({eq_rf2:.3f} kN, DC 1427194 PASS)")
    axes[0].plot(u2s[0], rf2s[0], "rx", ms=8, mew=2, label="1427139 N2_RES_R2 fail (Hold Inc 1)")
    axes[0].set_title("Load-Displacement Trajectory (Hold + RIKS)")
    axes[0].set_xlabel("Total top-hole displacement u2 [mm]")
    axes[0].set_ylabel("Reaction force RF2 [kN]")
    axes[0].grid(True, alpha=0.3)
    axes[0].legend(fontsize=7.3, loc="best")

    seqs = [r["seq"] for r in traj]
    axes[1].plot(seqs, [r["e_elastic_kNmm"] for r in traj], "-b", lw=1.6, label="E_elastic [kNmm]")
    axes[1].plot(seqs, [r["e_fracture_kNmm"] for r in traj], "-r", lw=1.6, label="E_fracture [kNmm]")
    axes[1].plot(seqs, [r["e_total_kNmm"] for r in traj], "-k", lw=1.6, label="E_total [kNmm]")
    axes[1].plot(1, r3_audit["case3_energy_01_accounting"]["offline_equilibrium_r3_init"]["e_tot_kNmm"], "go", ms=6, label="N2_RES_R3 init E_tot")
    axes[1].set_title("CASE3-ENERGY-01 Evolution (N1_CTRL 1427145)")
    axes[1].set_xlabel("Accepted increment (Hold=1, Advance=2..234)")
    axes[1].set_ylabel("Energy [kNmm]")
    axes[1].grid(True, alpha=0.3)
    axes[1].legend(fontsize=7.3, loc="best")

    # Panel C: terminal N1_CTRL element SDV1 mean damage field around crack & hole
    fin_sdv = sdv_data["Step-2-Advance_inc_233"]
    fin_dmean_by_eid = {int(e): float(v) for e, v in zip(fin_sdv["eids"], fin_sdv["d_mean"])}
    xlim_c, ylim_c = (8.0, 26.0), (63.0, 77.0)
    pc = gf._poly_collection_from_mesh(
        nodes, quads, tris, xlim_c, ylim_c,
        lambda eid, _conn: fin_dmean_by_eid[eid],
        cmap="inferno", norm=plt.Normalize(0.0, 1.0), edge_lw=0.12,
    )
    axes[2].add_collection(pc)
    hold_tip = key_audits[0]
    fin_tip = key_audits[-1]
    axes[2].plot(hold_tip["connected_tip_0p5_x_mm"], hold_tip["connected_tip_0p5_y_mm"], "wo", ms=5, mec="k",
                 label=f"Hold tip ({hold_tip['connected_tip_0p5_x_mm']:.2f}, {hold_tip['connected_tip_0p5_y_mm']:.2f})")
    axes[2].plot(fin_tip["connected_tip_0p5_x_mm"], fin_tip["connected_tip_0p5_y_mm"], "c*", ms=10, mec="k",
                 label=f"Inc 233 tip ({fin_tip['connected_tip_0p5_x_mm']:.2f}, {fin_tip['connected_tip_0p5_y_mm']:.2f})")
    axes[2].set_xlim(*xlim_c)
    axes[2].set_ylim(*ylim_c)
    axes[2].set_aspect("equal")
    axes[2].set_title("N1_CTRL Inc 233 SDV1 Damage (Hole Approach)")
    axes[2].set_xlabel("x [mm]")
    axes[2].set_ylabel("y [mm]")
    axes[2].legend(fontsize=7.2, loc="lower left")
    fig.colorbar(pc, ax=axes[2], fraction=0.046, pad=0.04, label="Element mean SDV1 d")

    fig.tight_layout()
    fig.savefig(FIG_OUT, dpi=220)
    plt.close(fig)
    print("AUDIT_OK", audit_path, sha256_file(audit_path))
    print("NPZ_OK", npz_out, sha256_file(npz_out))
    print("FIG_OK", FIG_OUT, sha256_file(FIG_OUT))


if __name__ == "__main__":
    main()
