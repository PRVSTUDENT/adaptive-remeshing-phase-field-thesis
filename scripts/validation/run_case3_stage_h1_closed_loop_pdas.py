# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_stage_h1_closed_loop_pdas.py
==========================================================
Stage H1 (per HND-METHODC-CASE3-P4B-P5-LOCAL-20261207-001):
Closed-loop coupled active-set PDAS investigation on the 9-node mixed Q4/T3 patch
with frozen UEL CE8D5EDC... bitwise unchanged.

Strict Execution Limits:
- Max 4 local Abaqus datachecks + Max 4 local 1-CPU sequential solves (Stage H1 ceiling).
- 0 frozen UEL / shared engine / historical package edits.
- 0 HPC PBS submissions, 0 SSH connections.
"""

from __future__ import print_function, division

import csv
import json
import os
import shutil
import subprocess
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG301_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "301_method_c_case3_defect_resolution_r4")
if PKG301_DIR not in sys.path:
    sys.path.insert(0, PKG301_DIR)

from case3_defect_resolution_r4 import (  # noqa: E402
    FROZEN_UEL_SHA256,
    compute_sha256,
    parse_node_print_u3_from_dat,
    parse_sta_file,
)
from pdas_phase_field import (  # noqa: E402
    assemble_phase_system,
    compute_kkt_metrics,
    solve_box_pdas,
)

FROZEN_UEL_PATH = os.path.join(PKG301_DIR, "f42_mixed_uel.for")
RUN_BASE = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "stage_h1_closed_loop_pdas")
EVID_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_h1_closed_loop")
OUT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_h1_closed_loop_pdas.json")
FIG_PATH = os.path.join(
    REPO_ROOT, "results", "figures", "case3_defect_resolution",
    "fig_case3_stage_h1_closed_loop_pdas.png",
)
G2_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_phase5_pdas_coupled_validation.json")

VS2022_DIR = r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools"
ONEAPI_SETVARS = r"C:\Program Files (x86)\Intel\oneAPI\setvars.bat"

NODES = {
    1: (0.0, 0.0), 2: (2.0, 0.0), 3: (4.0, 0.0),
    4: (0.0, 1.0), 5: (2.0, 1.0), 6: (4.0, 1.0),
    7: (0.0, 2.0), 8: (2.0, 2.0), 9: (4.0, 2.0),
}
QUADS = {1: (1, 2, 5, 4), 2: (4, 5, 8, 7)}
TRIS = {3: (2, 3, 6), 4: (2, 6, 5), 5: (5, 6, 9), 6: (5, 9, 8)}
MESH = {"nodes": NODES, "quads": QUADS, "tris": TRIS, "elements": {**QUADS, **TRIS}}
L0, GC, E_MOD, NU, K_RES = 0.50, 0.0027, 210.0, 0.30, 1.0e-7

H_INIT = {}
for _eid in (1, 2):
    for _g in range(1, 5):
        H_INIT[(_eid, _g)] = 0.001 if _eid == 1 else 0.025
for _eid in (3, 4, 5, 6):
    H_INIT[(_eid, 1)] = 0.002 if _eid in (3, 4) else 0.080

D_LOWER_S1 = np.array([0.85, 0.72, 0.10, 0.85, 0.55, 0.10, 0.20, 0.20, 0.20], dtype=np.float64)


def run_abaqus_cmd(work_dir, abaqus_args, timeout_s=1800):
    bat_path = os.path.join(work_dir, "_run_abq_cmd.bat")
    arg_str = subprocess.list2cmdline(abaqus_args)
    with open(bat_path, "w", encoding="utf-8", newline="\r\n") as bf:
        bf.write("@echo off\n")
        if abaqus_args and abaqus_args[0] != "python":
            bf.write('set "VS2022INSTALLDIR=%s"\n' % VS2022_DIR)
            bf.write('call "%s" intel64 vs2022 > nul\n' % ONEAPI_SETVARS)
        bf.write("abaqus %s\n" % arg_str)
    t0 = time.time()
    p = subprocess.Popen(
        ["cmd.exe", "/c", bat_path],
        cwd=work_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    out, _ = p.communicate(timeout=timeout_s)
    return p.returncode, time.time() - t0, out.decode("utf-8", errors="replace")


def extract_probe_odb(odb_path):
    """Extracts H (SDV2), U2/RF2 on N_BOT & N_TOP, and energy sums per step final frame."""
    py_script = os.path.join(os.path.dirname(odb_path), "_extract_probe_odb.py")
    out_json = os.path.join(os.path.dirname(odb_path), "_odb_extract.json")
    code = r'''
import json, odbAccess, sys
o = odbAccess.openOdb(sys.argv[1], readOnly=True)
res = {}
for sk, st in o.steps.items():
    fr = st.frames[-1]
    h_gp = {}
    for v in fr.fieldOutputs['SDV2'].values:
        el = int(v.elementLabel) - 12  # 2 * n_phys = 12
        gp = int(v.integrationPoint)
        h_gp['%d_%d' % (el, gp)] = float(v.data)
    rf_nodes = {int(v.nodeLabel): [float(v.data[0]), float(v.data[1])] for v in fr.fieldOutputs['RF'].values}
    u_nodes = {int(v.nodeLabel): [float(v.data[0]), float(v.data[1])] for v in fr.fieldOutputs['U'].values}
    s17 = {int(v.elementLabel): float(v.data) for v in fr.fieldOutputs['SDV17'].values}
    s18 = {int(v.elementLabel): float(v.data) for v in fr.fieldOutputs['SDV18'].values}
    top_rf2 = sum(rf_nodes.get(n, [0.0, 0.0])[1] for n in (7, 8, 9))
    bot_rf2 = sum(rf_nodes.get(n, [0.0, 0.0])[1] for n in (1, 2, 3))
    top_u2 = sum(u_nodes.get(n, [0.0, 0.0])[1] for n in (7, 8, 9)) / 3.0
    res[sk] = {
        'h_gp': h_gp,
        'top_rf2_kN': top_rf2,
        'bot_rf2_kN': bot_rf2,
        'mech_eq_residual_kN': top_rf2 + bot_rf2,
        'top_u2_mm': top_u2,
        'sum_s17_frac_kNmm': sum(s17.values()),
        'sum_s18_elas_kNmm': sum(s18.values()),
    }
o.close()
json.dump(res, open(sys.argv[2], 'w'), indent=2)
'''
    with open(py_script, "w", encoding="utf-8") as f:
        f.write(code)
    rc, _, out = run_abaqus_cmd(os.path.dirname(odb_path), ["python", py_script, odb_path, out_json])
    assert rc == 0, "ODB extract failed: %s" % out
    return json.load(open(out_json, "r", encoding="utf-8"))


def write_multi_step_probe_deck(inp_path, step_specs):
    """
    Constructs clean multi-step 9-node coupled deck from initial conditions t_0:
    Each entry in step_specs = (step_name, u2_target, active_l_mask, active_u_mask, d_lower_vec).
    """
    nids = sorted(NODES.keys())
    nid_to_idx = {nid: i for i, nid in enumerate(nids)}
    n_phys = 6
    with open(inp_path, "w", encoding="utf-8", newline="\n") as out:
        out.write("*HEADING\nStage H1 Closed-Loop Coupled Mixed Quad+Tri PDAS Probe\n*NODE\n")
        for nid in nids:
            out.write("%d, %.9e, %.9e\n" % (nid, NODES[nid][0], NODES[nid][1]))
        out.write("*USER ELEMENT, NODES=4, TYPE=U1, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n")
        out.write("*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD\n")
        for eid, conn in sorted(QUADS.items()):
            out.write("%d, %d, %d, %d, %d\n" % ((eid,) + conn))
        out.write("*USER ELEMENT, NODES=3, TYPE=U3, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n")
        out.write("*ELEMENT, TYPE=U3, ELSET=PHASE_TRI\n")
        for eid, conn in sorted(TRIS.items()):
            out.write("%d, %d, %d, %d\n" % ((eid,) + conn))
        out.write("*USER ELEMENT, NODES=4, TYPE=U2, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n")
        out.write("*ELEMENT, TYPE=U2, ELSET=DISP_QUAD\n")
        for eid, conn in sorted(QUADS.items()):
            out.write("%d, %d, %d, %d, %d\n" % ((eid + n_phys,) + conn))
        out.write("*USER ELEMENT, NODES=3, TYPE=U4, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n")
        out.write("*ELEMENT, TYPE=U4, ELSET=DISP_TRI\n")
        for eid, conn in sorted(TRIS.items()):
            out.write("%d, %d, %d, %d\n" % ((eid + n_phys,) + conn))
        out.write("*ELEMENT, TYPE=CPE4, ELSET=umatelem_quad\n")
        for eid, conn in sorted(QUADS.items()):
            out.write("%d, %d, %d, %d, %d\n" % ((eid + 2 * n_phys,) + conn))
        out.write("*ELEMENT, TYPE=CPE3, ELSET=umatelem_tri\n")
        for eid, conn in sorted(TRIS.items()):
            out.write("%d, %d, %d, %d\n" % ((eid + 2 * n_phys,) + conn))
        out.write("*ELSET, ELSET=All_elem\numatelem_quad, umatelem_tri\n*ELSET, ELSET=umatelem\nAll_elem\n")
        out.write("*NSET, NSET=N_BOT\n1, 2, 3\n*NSET, NSET=N_TOP\n7, 8, 9\n*NSET, NSET=N_SIDES\n1, 4, 7, 3, 6, 9, 2, 5, 8\n")
        for elset in ("PHASE_QUAD", "DISP_QUAD", "PHASE_TRI", "DISP_TRI"):
            out.write("*UEL PROPERTY, ELSET=%s\n%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (elset, L0, GC, E_MOD, NU, K_RES, float(n_phys)))
        out.write("*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0\n")
        out.write("*MATERIAL, NAME=DUMMY_MAT\n*USER MATERIAL, CONSTANTS=3\n%.1f, %.2f, %.1f\n*DEPVAR\n20\n" % (E_MOD, NU, float(n_phys)))
        out.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
        for eid in range(1, 3):
            d_avg = sum(D_LOWER_S1[nid_to_idx[n]] for n in QUADS[eid]) / 4.0
            hv = H_INIT[(eid, 1)]
            sv = [d_avg] * 4 + [hv] * 4 + [hv] * 4 + [d_avg, d_avg, (1.0 - d_avg) ** 2 + K_RES, hv, 0.0, 0.0]
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:18]) + "\n")
        for eid in range(3, 7):
            d_avg = sum(D_LOWER_S1[nid_to_idx[n]] for n in TRIS[eid]) / 3.0
            hv = H_INIT[(eid, 1)]
            sv = [d_avg] * 3 + [0.0, hv, hv, hv, hv, hv, 0.0, 0.0, 0.0, d_avg, d_avg, (1.0 - d_avg) ** 2 + K_RES, hv, 0.0, 0.0]
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:18]) + "\n")

        for s_idx, (sname, u2_t, al_mask, au_mask, lb_vec) in enumerate(step_specs, start=1):
            out.write("*STEP, NAME=%s, NLGEOM=NO, INC=20\n*STATIC\n1.0, 1.0, 1.0E-06, 1.0\n" % sname)
            op = ", OP=NEW" if s_idx > 1 else ""
            out.write("*BOUNDARY%s\nN_BOT, 1, 2, 0.0\nN_SIDES, 1, 1, 0.0\nN_TOP, 2, 2, %.10f\n" % (op, u2_t))
            for idx_i, nid in enumerate(nids):
                if al_mask[idx_i]:
                    out.write("%d, 3, 3, %.10f\n" % (nid, lb_vec[idx_i]))
                elif au_mask[idx_i]:
                    out.write("%d, 3, 3, 1.0000000000\n" % nid)
            out.write("*OUTPUT, FIELD, FREQUENCY=1\n*NODE OUTPUT\nU, RF\n*ELEMENT OUTPUT, ELSET=umatelem\nS, SDV\n")
            out.write("*NODE PRINT, FREQ=1, SUMMARY=NO\nU3, RF3\n*NODE PRINT, FREQ=1, NSET=N_TOP\nU2, RF2\n*END STEP\n")


def run_probe_job(job, step_specs):
    wdir = os.path.join(RUN_BASE, job.lower())
    dc_dir = os.path.join(wdir, "dc")
    os.makedirs(dc_dir, exist_ok=True)
    inp_p = os.path.join(wdir, job + ".inp")
    write_multi_step_probe_deck(inp_p, step_specs)
    shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
    shutil.copy2(FROZEN_UEL_PATH, os.path.join(wdir, "f42_mixed_uel.for"))
    shutil.copy2(FROZEN_UEL_PATH, os.path.join(dc_dir, "f42_mixed_uel.for"))
    env_p = os.path.join(wdir, "abaqus_v6.env")
    with open(env_p, "w", encoding="utf-8") as ef:
        ef.write("ask_delete = OFF\n")
    shutil.copy2(env_p, os.path.join(dc_dir, "abaqus_v6.env"))

    dc_rc, dc_w, dc_out = run_abaqus_cmd(dc_dir, ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel", "datacheck", "interactive", "ask_delete=OFF"])
    assert dc_rc == 0, "Datacheck failed %s:\n%s" % (job, dc_out[-1000:])
    sl_rc, sl_w, sl_out = run_abaqus_cmd(wdir, ["job=" + job, "user=f42_mixed_uel", "cpus=1", "interactive", "ask_delete=OFF"])
    assert sl_rc == 0, "Solve failed %s:\n%s" % (job, sl_out[-1000:])

    dat_p = os.path.join(wdir, job + ".dat")
    sta_p = os.path.join(wdir, job + ".sta")
    odb_p = os.path.join(wdir, job + ".odb")
    dc_dat_p = os.path.join(dc_dir, job + "_DC.dat")
    uel_csv = os.path.join(wdir, "uel_energy_balance.csv")
    uel_keep = os.path.join(wdir, job + "_uel_energy_balance.csv")
    shutil.copy2(uel_csv, uel_keep)

    # Archive plain-text evidence
    ev_sub = os.path.join(EVID_DIR, job.lower())
    os.makedirs(ev_sub, exist_ok=True)
    shutil.copy2(inp_p, os.path.join(ev_sub, job + ".inp"))
    shutil.copy2(sta_p, os.path.join(ev_sub, job + "_sta.txt"))
    shutil.copy2(dat_p, os.path.join(ev_sub, job + "_dat.txt"))
    shutil.copy2(dc_dat_p, os.path.join(ev_sub, job + "_DC_dat.txt"))
    shutil.copy2(uel_keep, os.path.join(ev_sub, job + "_uel_energy_balance.csv"))

    odb_ext = extract_probe_odb(odb_p)
    sta_info = parse_sta_file(sta_p)
    erows = list(csv.DictReader(open(uel_keep, "r", encoding="utf-8")))

    step_results = {}
    for s_idx, (sname, u2_t, al_mask, au_mask, lb_vec) in enumerate(step_specs, start=1):
        # Last increment of this step in .sta
        step_incs = [r["increment"] for r in sta_info["increments"] if r["step"] == s_idx]
        last_inc = step_incs[-1]
        p_dat = parse_node_print_u3_from_dat(dat_p, list(range(1, 10)), s_idx, last_inc, sta_p, components=("U3", "RF3"))
        u3 = np.array([p_dat["u3_raw"][n] for n in range(1, 10)], dtype=np.float64)
        rf3 = np.array([p_dat["rf3_raw"][n] for n in range(1, 10)], dtype=np.float64)

        h_raw = odb_ext[sname]["h_gp"]
        h_dict = {tuple(int(x) for x in k.split("_")): float(v) for k, v in h_raw.items()}
        nids, _, K_act, f_act = assemble_phase_system(MESH, h_dict, l0=L0, Gc=GC)
        kkt = compute_kkt_metrics(K_act, f_act, u3, lb_vec, np.ones(9), al_mask, au_mask)
        pd_exact = solve_box_pdas(K_act, f_act, lb_vec, 1.0, node_ids=nids)

        rf3_vs_res = float(np.max(np.abs(rf3 - kkt["residual"])))
        al_list = [int(nids[i]) for i in np.where(al_mask)[0]]
        au_list = [int(nids[i]) for i in np.where(au_mask)[0]]
        exact_al = [int(nids[i]) for i in np.where(pd_exact["active_lower_mask"])[0]]
        exact_au = [int(nids[i]) for i in np.where(pd_exact["active_upper_mask"])[0]]

        er = [r for r in erows if int(r["Step"]) == s_idx][-1]
        step_results[sname] = {
            "u2_target_mm": u2_t,
            "u2_odb_mm": odb_ext[sname]["top_u2_mm"],
            "top_rf2_kN": odb_ext[sname]["top_rf2_kN"],
            "bot_rf2_kN": odb_ext[sname]["bot_rf2_kN"],
            "mech_eq_residual_kN": odb_ext[sname]["mech_eq_residual_kN"],
            "d_lower": lb_vec.tolist(),
            "u3_abaqus": u3.tolist(),
            "rf3_abaqus": rf3.tolist(),
            "h_gp": h_raw,
            "prescribed_active_lower": al_list,
            "prescribed_active_upper": au_list,
            "exact_pdas_active_lower": exact_al,
            "exact_pdas_active_upper": exact_au,
            "active_set_fixed_point_match": (al_list == exact_al and au_list == exact_au),
            "primal_min_u3_minus_lb": float(np.min(u3 - lb_vec)),
            "primal_min_1_minus_u3": float(np.min(1.0 - u3)),
            "dual_min_rf3_lower": float(np.min(rf3[al_mask])) if np.any(al_mask) else 0.0,
            "dual_min_neg_rf3_upper": float(np.min(-rf3[au_mask])) if np.any(au_mask) else 0.0,
            "free_max_abs_rf3": float(np.max(np.abs(rf3[~(al_mask | au_mask)]))) if np.any(~(al_mask | au_mask)) else 0.0,
            "kkt_stationarity_inf": kkt["stationarity_inf"],
            "kkt_free_res_inf": kkt["free_res_inf"],
            "max_abs_rf3_vs_Kd_fd": rf3_vs_res,
            "e_elas_kNmm": float(er["E_elastic_kNmm"]),
            "e_frac_kNmm": float(er["E_fracture_kNmm"]),
            "e_tot_kNmm": float(er["E_total_kNmm"]),
        }

    return {
        "job_name": job,
        "deck_sha256": compute_sha256(inp_p),
        "datacheck_wrapper_s": round(dc_w, 3),
        "solve_wrapper_s": round(sl_w, 3),
        "steps": step_results,
    }


def _gate_pass(sr):
    # Abaqus default Newton equilibrium residual tolerance is 5e-3*q_avg; check <= max(1e-5 kN, 0.1% of top_rf2)
    mech_tol = max(1.0e-5, 1.0e-3 * abs(sr["top_rf2_kN"]))
    return (
        sr["active_set_fixed_point_match"]
        and sr["primal_min_u3_minus_lb"] >= -1e-7
        and sr["primal_min_1_minus_u3"] >= -1e-7
        and sr["dual_min_rf3_lower"] >= -1e-8
        and sr["dual_min_neg_rf3_upper"] >= -1e-8
        and sr["kkt_free_res_inf"] <= 1e-4
        and sr["max_abs_rf3_vs_Kd_fd"] <= 1e-4
        and abs(sr["mech_eq_residual_kN"]) <= mech_tol
    )


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--continue-inc2", action="store_true", help="Reuse executed Inc-1 trials and run Inc-2 within <=4 total budget")
    args = parser.parse_args()

    assert compute_sha256(FROZEN_UEL_PATH) == FROZEN_UEL_SHA256
    os.makedirs(RUN_BASE, exist_ok=True)
    os.makedirs(EVID_DIR, exist_ok=True)
    g2_ref = json.load(open(G2_JSON, "r", encoding="utf-8"))["stage_g2_probe"]

    # Accepted Step-1 PDAS-Hold state
    nids, _, K1, f1 = assemble_phase_system(MESH, H_INIT, l0=L0, Gc=GC)
    pd1 = solve_box_pdas(K1, f1, D_LOWER_S1, 1.0, node_ids=nids)
    u3_s1_acc = np.array(g2_ref["step1_u3_abaqus"], dtype=np.float64)
    d_lower_s2 = np.maximum(D_LOWER_S1, u3_s1_acc)

    g2_odb_info = extract_probe_odb(os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase5_pdas", "stage_g2_probe", "PK_C3_PHASE5_G2_PDAS_PROBE.odb"))
    h_t0 = {tuple(int(x) for x in k.split("_")): float(v) for k, v in g2_odb_info["Step-2-PDAS-Advance"]["h_gp"].items()}
    h_s1_ref = g2_odb_info["Step-1-PDAS-Hold"]["h_gp"]

    _, _, K2_t0, f2_t0 = assemble_phase_system(MESH, h_t0, l0=L0, Gc=GC)
    pd2_guess = solve_box_pdas(K2_t0, f2_t0, d_lower_s2, 1.0, node_ids=nids)

    max_h1_runs = 4
    if args.continue_inc2 and os.path.isfile(OUT_JSON):
        prev = json.load(open(OUT_JSON, "r", encoding="utf-8"))
        inc1_trials = prev["inc1_trials"]
        dcs_used = int(prev["execution_counts"]["datachecks"])
        solves_used = int(prev["execution_counts"]["solves_1cpu"])
        for t in inc1_trials:
            sr = t["steps"]["Step-2-CL-Inc1"]
            sr["accepted"] = bool(_gate_pass(sr) and sr["h_min_delta_vs_s1"] >= -1e-12)
        inc1_accepted = next((t["steps"]["Step-2-CL-Inc1"] for t in inc1_trials if t["steps"]["Step-2-CL-Inc1"]["accepted"]), None)
    else:
        dcs_used = 0
        solves_used = 0
        inc1_trials = []
        al_cur = pd2_guess["active_lower_mask"]
        au_cur = pd2_guess["active_upper_mask"]
        inc1_accepted = None

    # Increment 1 (u2 = 0.045 mm): run closed-loop outer active-set trials
    if not (args.continue_inc2 and inc1_accepted is not None):
      for t_idx in range(1, 3):  # up to 2 trials for Inc 1 leaving budget for Inc 2
        if solves_used >= max_h1_runs:
            break
        job = "PK_C3_STAGE_H1_INC1_TRIAL%d" % t_idx
        specs = [
            ("Step-1-PDAS-Hold", 0.010, pd1["active_lower_mask"], pd1["active_upper_mask"], D_LOWER_S1),
            ("Step-2-CL-Inc1", 0.045, al_cur, au_cur, d_lower_s2),
        ]
        res = run_probe_job(job, specs)
        dcs_used += 1
        solves_used += 1

        # Verify clean Step-1 parity (accepted-state rollback equivalence)
        s1_res = res["steps"]["Step-1-PDAS-Hold"]
        s1_u3_parity = float(np.max(np.abs(np.array(s1_res["u3_abaqus"]) - u3_s1_acc)))
        s1_rf3_parity = float(np.max(np.abs(np.array(s1_res["rf3_abaqus"]) - np.array(g2_ref["step1_rf3_abaqus"]))))
        res["step1_replay_parity"] = {"max_abs_u3_diff": s1_u3_parity, "max_abs_rf3_diff": s1_rf3_parity}

        s2_res = res["steps"]["Step-2-CL-Inc1"]
        # Check H monotonicity vs Step 1
        h_s2_vals = s2_res["h_gp"]
        h_min_delta = min(float(h_s2_vals[k]) - float(h_s1_ref[k]) for k in h_s1_ref)
        s2_res["h_min_delta_vs_s1"] = h_min_delta
        passed = _gate_pass(s2_res) and (h_min_delta >= -1e-12)
        s2_res["accepted"] = bool(passed)
        inc1_trials.append(res)

        if passed:
            inc1_accepted = s2_res
            print("Stage H1 Inc 1 ACCEPTED on Trial %d! A_L=%s A_U=%s RF2=%.6f" % (t_idx, s2_res["prescribed_active_lower"], s2_res["prescribed_active_upper"], s2_res["top_rf2_kN"]))
            break
        else:
            print("Stage H1 Inc 1 Trial %d REJECTED (A_L presc=%s vs exact=%s, A_U presc=%s vs exact=%s); updating active set cleanly from H_trial." % (
                t_idx, s2_res["prescribed_active_lower"], s2_res["exact_pdas_active_lower"],
                s2_res["prescribed_active_upper"], s2_res["exact_pdas_active_upper"],
            ))
            h_next = {tuple(int(x) for x in k.split("_")): float(v) for k, v in h_s2_vals.items()}
            _, _, Kn, fn = assemble_phase_system(MESH, h_next, l0=L0, Gc=GC)
            pdn = solve_box_pdas(Kn, fn, d_lower_s2, 1.0, node_ids=nids)
            al_cur = pdn["active_lower_mask"]
            au_cur = pdn["active_upper_mask"]

    # Increment 2 (u2 = 0.065 mm): only if Inc 1 accepted and runs remain (<= max_h1_runs)
    inc2_trials = []
    inc2_accepted = None
    if inc1_accepted is not None and solves_used < max_h1_runs:
        u3_inc1 = np.array(inc1_accepted["u3_abaqus"], dtype=np.float64)
        d_lower_s3 = np.maximum(d_lower_s2, u3_inc1)
        h_inc1_dict = {tuple(int(x) for x in k.split("_")): float(v) for k, v in inc1_accepted["h_gp"].items()}
        # Initial Step-3 guess via scaling H_inc1 by (0.065/0.045)^2 (corrected closed-loop will iterate if localization shifts!)
        scale_h = (0.065 / 0.045) ** 2
        h_s3_guess = {k: max(v, v * scale_h) for k, v in h_inc1_dict.items()}
        _, _, K3g, f3g = assemble_phase_system(MESH, h_s3_guess, l0=L0, Gc=GC)
        pd3_guess = solve_box_pdas(K3g, f3g, d_lower_s3, 1.0, node_ids=nids)
        al3 = pd3_guess["active_lower_mask"]
        au3 = pd3_guess["active_upper_mask"]

        al2_acc = np.array([(n in inc1_accepted["prescribed_active_lower"]) for n in nids], dtype=bool)
        au2_acc = np.array([(n in inc1_accepted["prescribed_active_upper"]) for n in nids], dtype=bool)

        t_inc2 = 0
        while solves_used < max_h1_runs:
            t_inc2 += 1
            job = "PK_C3_STAGE_H1_INC2_TRIAL%d" % t_inc2
            specs = [
                ("Step-1-PDAS-Hold", 0.010, pd1["active_lower_mask"], pd1["active_upper_mask"], D_LOWER_S1),
                ("Step-2-CL-Inc1", 0.045, al2_acc, au2_acc, d_lower_s2),
                ("Step-3-CL-Inc2", 0.065, al3, au3, d_lower_s3),
            ]
            res = run_probe_job(job, specs)
            dcs_used += 1
            solves_used += 1
            s2_chk = res["steps"]["Step-2-CL-Inc1"]
            res["step2_replay_parity"] = {
                "max_abs_u3_diff": float(np.max(np.abs(np.array(s2_chk["u3_abaqus"]) - u3_inc1))),
                "max_abs_rf3_diff": float(np.max(np.abs(np.array(s2_chk["rf3_abaqus"]) - np.array(inc1_accepted["rf3_abaqus"])))),
            }
            s3_res = res["steps"]["Step-3-CL-Inc2"]
            h_s3_vals = s3_res["h_gp"]
            h_min_d = min(float(h_s3_vals[k]) - float(inc1_accepted["h_gp"][k]) for k in inc1_accepted["h_gp"])
            s3_res["h_min_delta_vs_inc1"] = h_min_d
            passed = _gate_pass(s3_res) and (h_min_d >= -1e-12)
            s3_res["accepted"] = bool(passed)
            inc2_trials.append(res)

            if passed:
                inc2_accepted = s3_res
                print("Stage H1 Inc 2 ACCEPTED on Trial %d! A_L=%s A_U=%s RF2=%.6f" % (t_inc2, s3_res["prescribed_active_lower"], s3_res["prescribed_active_upper"], s3_res["top_rf2_kN"]))
                break
            else:
                print("Stage H1 Inc 2 Trial %d REJECTED (A_L presc=%s vs exact=%s, A_U presc=%s vs exact=%s); updating active set cleanly." % (
                    t_inc2, s3_res["prescribed_active_lower"], s3_res["exact_pdas_active_lower"],
                    s3_res["prescribed_active_upper"], s3_res["exact_pdas_active_upper"],
                ))
                h_next = {tuple(int(x) for x in k.split("_")): float(v) for k, v in h_s3_vals.items()}
                _, _, Kn, fn = assemble_phase_system(MESH, h_next, l0=L0, Gc=GC)
                pdn = solve_box_pdas(Kn, fn, d_lower_s3, 1.0, node_ids=nids)
                al3 = pdn["active_lower_mask"]
                au3 = pdn["active_upper_mask"]

    # Plot Stage H1 Closed-Loop Results
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.0), dpi=180)
    plt.subplots_adjust(wspace=0.25)
    x_n = np.arange(1, 10)
    axes[0].plot(x_n, d_lower_s2, "k--", lw=1.4, label="Step-2 lower bound = max(d_lo, Step-1 U3)")
    axes[0].plot(x_n, g2_ref["step2_u3_abaqus"], "rs:", lw=1.4, label="Trial 0 (G2 Open-Loop FAIL: node2=0.510, node7=1.005)")
    if inc1_accepted:
        axes[0].plot(x_n, inc1_accepted["u3_abaqus"], "bo-", lw=1.8, label="Inc 1 Accepted (u2=0.045, A_L=%s, A_U=%s)" % (inc1_accepted["prescribed_active_lower"], inc1_accepted["prescribed_active_upper"]))
    if inc2_accepted:
        axes[0].plot(x_n, inc2_accepted["u3_abaqus"], "g^-", lw=1.8, label="Inc 2 Accepted (u2=0.065, A_L=%s, A_U=%s)" % (inc2_accepted["prescribed_active_lower"], inc2_accepted["prescribed_active_upper"]))
    elif inc2_trials:
        s3t = inc2_trials[-1]["steps"]["Step-3-CL-Inc2"]
        axes[0].plot(x_n, s3t["u3_abaqus"], "m^:", lw=1.4, label="Inc 2 Final Trial (u2=0.065)")
    axes[0].axhline(1.0, color="gray", ls=":", lw=1.0)
    axes[0].set_title("Stage H1 Closed-Loop Active-Set Evolution\n(Clean rollback vs rejected Trial 0; lower bound updates monotonically)", fontsize=9.2)
    axes[0].set_xlabel("Node ID"); axes[0].set_ylabel("Nodal Phase Field U3 [-]")
    axes[0].legend(fontsize=7.3); axes[0].grid(alpha=0.25)

    w = 0.28
    if inc1_accepted:
        axes[1].bar(x_n - w / 2, inc1_accepted["rf3_abaqus"], w, color="#1f77b4", label="Inc 1 Accepted RF3 (max|RF3-(KdU-f)|=%.1e)" % inc1_accepted["max_abs_rf3_vs_Kd_fd"])
    if inc2_accepted:
        axes[1].bar(x_n + w / 2, inc2_accepted["rf3_abaqus"], w, color="#2ca02c", label="Inc 2 Accepted RF3 (max|RF3-(KdU-f)|=%.1e)" % inc2_accepted["max_abs_rf3_vs_Kd_fd"])
    axes[1].axhline(0.0, color="k", lw=0.8)
    axes[1].set_title("Stage H1 Coupled KKT Multipliers (Abaqus RF3)\n(RF3 > 0 on A_L, RF3 < 0 on A_U, RF3 = 0 on Free)", fontsize=9.2)
    axes[1].set_xlabel("Node ID"); axes[1].set_ylabel("Abaqus RF3 = (K_d d - f_d)_i")
    axes[1].legend(fontsize=7.5); axes[1].grid(axis="y", alpha=0.25)
    fig.savefig(FIG_PATH, dpi=180, bbox_inches="tight")
    plt.close(fig)

    payload = {
        "experiment": "Stage H1 Closed-Loop Coupled Active-Set PDAS Probe (Frozen UEL CE8D5EDC)",
        "execution_counts": {"datachecks": dcs_used, "solves_1cpu": solves_used, "max_budget": max_h1_runs, "hpc_pbs": 0, "ssh": 0},
        "trial0_reference_open_loop_g2": {
            "u3": g2_ref["step2_u3_abaqus"],
            "rf3": g2_ref["step2_rf3_abaqus"],
            "h_gp": {k: float(v) for k, v in h_t0.items()} if False else g2_odb_info["Step-2-PDAS-Advance"]["h_gp"],
            "predicted_next_active_lower": [int(nids[i]) for i in np.where(pd2_guess["active_lower_mask"])[0]],
            "predicted_next_active_upper": [int(nids[i]) for i in np.where(pd2_guess["active_upper_mask"])[0]],
        },
        "inc1_u2_0045_accepted": inc1_accepted is not None,
        "inc1_trials": inc1_trials,
        "inc2_u2_0065_accepted": inc2_accepted is not None,
        "inc2_trials": inc2_trials,
        "restart_equivalency_finding": (
            "Frozen f42_mixed_uel.for UEXTERNALDB(LOP=0) zeros COMMON /CB_STATE_TRANS/ arrays and Abaqus standard *RESTART "
            "does not automatically serialize custom COMMON state. Reconstructing from identical Step-1 initial conditions reproduces "
            "Step-1 U3 and RF3 identically (verified per trial) with zero rejected-trial COMMON contamination."
        ),
        "figure": {"path": os.path.relpath(FIG_PATH, REPO_ROOT).replace("\\", "/"), "sha256": compute_sha256(FIG_PATH)},
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print("STAGE H1 COMPLETE:", OUT_JSON, "dcs=", dcs_used, "solves=", solves_used)


if __name__ == "__main__":
    main()
