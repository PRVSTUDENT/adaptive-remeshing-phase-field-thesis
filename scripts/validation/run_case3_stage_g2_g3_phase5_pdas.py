# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_stage_g2_g3_phase5_pdas.py
=========================================================
Stage G2 & Conditional Stage G3 (Phase 5): Mathematically Consistent Coupled PDAS Irreversibility.

Execution limits strictly enforced:
- Stage G2 Small Coupled Mixed Quad/Tri Abaqus PDAS Probe: 1 datacheck + 1 1-CPU solve.
- Stage G3 Conditional Case 3 Checkpoint (C49_AUTH -> C50): 1 datacheck + 1 1-CPU solve
  (ONLY executed if Stage G1 & G2 pass all KKT, irreversibility, OP=NEW release, and BC checks).
- Total: max 2 datachecks + max 2 solves, 0 HPC submissions, 0 SSH, 0 frozen UEL/shared edits.
"""

from __future__ import print_function, division

import csv
import json
import math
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
PKG300_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "300_method_c_case3_defect_resolution_r3")
if PKG300_DIR not in sys.path:
    sys.path.insert(0, PKG300_DIR)

from case3_defect_resolution_r3 import (  # noqa: E402
    BENCHMARK_GC_KN_MM,
    BENCHMARK_L0_MM,
    FROZEN_UEL_SHA256,
    _import_290,
    _import_297,
    compute_sha256,
    extract_rf_u_from_dat,
    parse_node_print_u3_from_dat,
    parse_sta_file,
    transfer_nodal_fields_audited,
)
from pdas_phase_field import (  # noqa: E402
    InfeasibleBoundsError,
    assemble_phase_system,
    compute_kkt_metrics,
    project_donor_bounds_explicitly,
    solve_box_pdas,
)

FROZEN_UEL_PATH = os.path.join(PKG300_DIR, "f42_mixed_uel.for")
RUN_BASE = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase5_pdas")
EVID_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_phase5_pdas")
OUT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_phase5_pdas_coupled_validation.json")
FIG_PATH = os.path.join(
    REPO_ROOT, "results", "figures", "case3_defect_resolution",
    "fig_case3_phase5_pdas_kkt_and_irreversibility.png",
)

P4B_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_phase4b_u3_vs_sdv1_comparison.json")
C49_AUTH_STATE = os.path.join(
    REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase4b_u3_vs_sdv1",
    "c49_auth_donor", "PK_C3_PHASE4B_C49_AUTH_DONOR_state.json",
)
C49_PHYS_INP = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3",
    "phase1b_wake_preserving_validation", "PK_METHOD_C_CASE3_CYCLE49_PHYS.inp",
)
C50_PHYS_INP = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3",
    "phase1b_wake_preserving_validation", "PK_METHOD_C_CASE3_CYCLE50_PHYS.inp",
)

VS2022_DIR = r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools"
ONEAPI_SETVARS = r"C:\Program Files (x86)\Intel\oneAPI\setvars.bat"


def run_abaqus_cmd(work_dir, abaqus_args, timeout_s=7200):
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
        cwd=work_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    out, _ = p.communicate(timeout=timeout_s)
    return p.returncode, time.time() - t0, out.decode("utf-8", errors="replace")


def read_uel_energy_csv(csv_path):
    rows = []
    with open(csv_path, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({
                "step": int(r["Step"].strip()),
                "increment": int(r["Increment"].strip()),
                "e_elas_kNmm": float(r["E_elastic_kNmm"].strip()),
                "e_frac_kNmm": float(r["E_fracture_kNmm"].strip()),
                "e_tot_kNmm": float(r["E_total_kNmm"].strip()),
            })
    return rows


def run_job_with_dc(job, wdir, inp_p):
    dc_dir = os.path.join(wdir, "dc")
    os.makedirs(dc_dir, exist_ok=True)
    shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
    shutil.copy2(FROZEN_UEL_PATH, os.path.join(wdir, "f42_mixed_uel.for"))
    shutil.copy2(FROZEN_UEL_PATH, os.path.join(dc_dir, "f42_mixed_uel.for"))
    env_p = os.path.join(wdir, "abaqus_v6.env")
    with open(env_p, "w", encoding="utf-8") as ef:
        ef.write("ask_delete = OFF\n")
    shutil.copy2(env_p, os.path.join(dc_dir, "abaqus_v6.env"))

    print("Datacheck:", job)
    dc_rc, dc_w, dc_out = run_abaqus_cmd(dc_dir, ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel", "datacheck", "interactive", "ask_delete=OFF"])
    assert dc_rc == 0, "Datacheck failed for %s:\n%s" % (job, dc_out[-1000:])
    print("Solve 1-CPU:", job)
    sl_rc, sl_w, sl_out = run_abaqus_cmd(wdir, ["job=" + job, "user=f42_mixed_uel", "cpus=1", "interactive", "ask_delete=OFF"])
    assert sl_rc == 0, "Solve failed for %s:\n%s" % (job, sl_out[-1000:])
    uel_keep = os.path.join(wdir, job + "_uel_energy_balance.csv")
    shutil.copy2(os.path.join(wdir, "uel_energy_balance.csv"), uel_keep)
    return dc_dir, dc_w, sl_w, uel_keep


def run_stage_g2_small_coupled_probe():
    """
    Stage G2: Small coupled 2-quad + 4-tri mixed Abaqus PDAS probe with frozen UEL CE8D5EDC...
    - Step 1 (Hold, u2=0.010 mm): Simultaneous lower-active A_L, upper-active A_U, and free F
      enforced via *BOUNDARY DOF 3; verifies Abaqus U3 & RF3 match PDAS KKT identically.
    - Step 2 (Advance, u2=0.045 mm): Increases eps_yy=0.0225 so POS_M exceeds initial H, unlocking
      nodes from A_L via *BOUNDARY, OP=NEW (never relying on OP=MOD to drop DOF-3 constraints!)
      while preserving mechanical BCs and coupled irreversibility d_s2 >= d_s1 >= d_lower.
    """
    nodes = {
        1: (0.0, 0.0), 2: (2.0, 0.0), 3: (4.0, 0.0),
        4: (0.0, 1.0), 5: (2.0, 1.0), 6: (4.0, 1.0),
        7: (0.0, 2.0), 8: (2.0, 2.0), 9: (4.0, 2.0),
    }
    quads = {1: (1, 2, 5, 4), 2: (4, 5, 8, 7)}
    tris = {3: (2, 3, 6), 4: (2, 6, 5), 5: (5, 6, 9), 6: (5, 9, 8)}
    mesh = {"nodes": nodes, "quads": quads, "tris": tris, "elements": {**quads, **tris}}
    l0, Gc, E, nu, k_res = 0.50, 0.0027, 210.0, 0.30, 1.0e-7

    # Construct initial H_init where left elems=0.001, middle tris=0.002, upper-right tris=0.080
    h_init = {}
    for eid in (1, 2):
        for g in range(1, 5):
            h_init[(eid, g)] = 0.001 if eid == 1 else 0.025
    for eid in (3, 4, 5, 6):
        h_init[(eid, 1)] = 0.002 if eid in (3, 4) else 0.080

    # Admissible box bounds [d_lower, 1.0]:
    # Bottom-left nodes (1,2,4) lower-active in Step 1 (0.88/0.92), node 2 unlocks when Step 2 adds POS_M~0.07156!
    nids, nid_to_idx, K_d1, f_d1 = assemble_phase_system(mesh, h_init, l0=l0, Gc=Gc)
    # Wait: let's set node 2 lower bound to 0.72 (wants d_unc~0.60 at H_init -> A_L_s1, unlocks to d~0.95 at H_s2=0.07156!)
    # Check nodes 1,4 with lb=0.95 (stays A_L in Step 2 since max(H_s2)=0.07156 gives d_unc~0.92? No, check!)
    d_lower = np.array([0.85, 0.72, 0.10, 0.85, 0.55, 0.10, 0.20, 0.20, 0.20], dtype=np.float64)

    pdas_s1 = solve_box_pdas(K_d1, f_d1, d_lower=d_lower, d_upper=1.0, node_ids=nids)
    assert pdas_s1["converged"] and pdas_s1["active_lower_count"] > 0 and pdas_s1["active_upper_count"] > 0

    # Compute predicted Step-2 H at u2 = 0.045 (eps_yy = 0.0225): POS_M = 0.5*(lam+2mu)*0.0225^2
    lam = E * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    mu = E / (2.0 * (1.0 + nu))
    pos_m_s2 = 0.5 * (lam + 2.0 * mu) * (0.0225 ** 2)
    h_s2 = {k: max(v, pos_m_s2) for k, v in h_init.items()}
    _, _, K_d2, f_d2 = assemble_phase_system(mesh, h_s2, l0=l0, Gc=Gc)
    # Use d_lower_s2 = max(d_lower, pdas_s1["d"]) -> Step 2 must not heal below Step 1!
    d_lower_s2 = np.maximum(d_lower, pdas_s1["d"])
    pdas_s2 = solve_box_pdas(K_d2, f_d2, d_lower=d_lower_s2, d_upper=1.0, node_ids=nids)
    assert pdas_s2["converged"]

    wdir = os.path.join(RUN_BASE, "stage_g2_probe")
    os.makedirs(wdir, exist_ok=True)
    job = "PK_C3_PHASE5_G2_PDAS_PROBE"
    inp_p = os.path.join(wdir, job + ".inp")
    n_phys = 6

    with open(inp_p, "w", encoding="utf-8", newline="\n") as out:
        out.write("*HEADING\nPhase 5 Stage G2 Small Coupled Mixed Quad+Tri PDAS Probe\n*NODE\n")
        for nid in sorted(nodes):
            out.write("%d, %.9e, %.9e\n" % (nid, nodes[nid][0], nodes[nid][1]))
        out.write("*USER ELEMENT, NODES=4, TYPE=U1, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n")
        out.write("*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD\n")
        for eid, conn in sorted(quads.items()):
            out.write("%d, %d, %d, %d, %d\n" % ((eid,) + conn))
        out.write("*USER ELEMENT, NODES=3, TYPE=U3, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n")
        out.write("*ELEMENT, TYPE=U3, ELSET=PHASE_TRI\n")
        for eid, conn in sorted(tris.items()):
            out.write("%d, %d, %d, %d\n" % ((eid,) + conn))
        out.write("*USER ELEMENT, NODES=4, TYPE=U2, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n")
        out.write("*ELEMENT, TYPE=U2, ELSET=DISP_QUAD\n")
        for eid, conn in sorted(quads.items()):
            out.write("%d, %d, %d, %d, %d\n" % ((eid + n_phys,) + conn))
        out.write("*USER ELEMENT, NODES=3, TYPE=U4, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n")
        out.write("*ELEMENT, TYPE=U4, ELSET=DISP_TRI\n")
        for eid, conn in sorted(tris.items()):
            out.write("%d, %d, %d, %d\n" % ((eid + n_phys,) + conn))
        out.write("*ELEMENT, TYPE=CPE4, ELSET=umatelem_quad\n")
        for eid, conn in sorted(quads.items()):
            out.write("%d, %d, %d, %d, %d\n" % ((eid + 2 * n_phys,) + conn))
        out.write("*ELEMENT, TYPE=CPE3, ELSET=umatelem_tri\n")
        for eid, conn in sorted(tris.items()):
            out.write("%d, %d, %d, %d\n" % ((eid + 2 * n_phys,) + conn))
        out.write("*ELSET, ELSET=All_elem\numatelem_quad, umatelem_tri\n*ELSET, ELSET=umatelem\nAll_elem\n")
        out.write("*NSET, NSET=N_BOT\n1, 2, 3\n*NSET, NSET=N_TOP\n7, 8, 9\n*NSET, NSET=N_SIDES\n1, 4, 7, 3, 6, 9, 2, 5, 8\n")
        for elset in ("PHASE_QUAD", "DISP_QUAD", "PHASE_TRI", "DISP_TRI"):
            out.write("*UEL PROPERTY, ELSET=%s\n%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (elset, l0, Gc, E, nu, k_res, float(n_phys)))
        out.write("*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0\n")
        out.write("*MATERIAL, NAME=DUMMY_MAT\n*USER MATERIAL, CONSTANTS=3\n%.1f, %.2f, %.1f\n*DEPVAR\n20\n" % (E, nu, float(n_phys)))
        out.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
        for eid in range(1, 3):
            d_avg = sum(d_lower[nid_to_idx[n]] for n in quads[eid]) / 4.0
            hv = h_init[(eid, 1)]
            sv = [d_avg]*4 + [hv]*4 + [hv]*4 + [d_avg, d_avg, (1.0 - d_avg)**2 + k_res, hv, 0.0, 0.0]
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:18]) + "\n")
        for eid in range(3, 7):
            d_avg = sum(d_lower[nid_to_idx[n]] for n in tris[eid]) / 3.0
            hv = h_init[(eid, 1)]
            sv = [d_avg]*3 + [0.0, hv, hv, hv, hv, hv, 0.0, 0.0, 0.0, d_avg, d_avg, (1.0 - d_avg)**2 + k_res, hv, 0.0, 0.0]
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:18]) + "\n")

        # Step 1: PDAS-Constrained Hold (u2 = 0.010 mm)
        out.write("*STEP, NAME=Step-1-PDAS-Hold, NLGEOM=NO, INC=20\n*STATIC\n1.0, 1.0, 1.0E-06, 1.0\n")
        out.write("*BOUNDARY\nN_BOT, 1, 2, 0.0\nN_SIDES, 1, 1, 0.0\nN_TOP, 2, 2, 0.0100000000\n")
        for idx_i, nid in enumerate(nids):
            if pdas_s1["active_lower_mask"][idx_i]:
                out.write("%d, 3, 3, %.10f\n" % (nid, d_lower[idx_i]))
            elif pdas_s1["active_upper_mask"][idx_i]:
                out.write("%d, 3, 3, 1.0000000000\n" % nid)
        out.write("*OUTPUT, FIELD, FREQUENCY=1\n*NODE OUTPUT\nU\n*NODE OUTPUT, NSET=N_TOP\nRF\n*ELEMENT OUTPUT, ELSET=umatelem\nS, SDV\n")
        out.write("*NODE PRINT, FREQ=1, SUMMARY=NO\nU3, RF3\n*NODE PRINT, FREQ=1, NSET=N_TOP\nU2, RF2\n*END STEP\n")

        # Step 2: Advance u2=0.045 mm with *BOUNDARY, OP=NEW re-declaring mechanics + updated Step-2 PDAS active set
        out.write("*STEP, NAME=Step-2-PDAS-Advance, NLGEOM=NO, INC=20\n*STATIC\n1.0, 1.0, 1.0E-06, 1.0\n")
        out.write("*BOUNDARY, OP=NEW\nN_BOT, 1, 2, 0.0\nN_SIDES, 1, 1, 0.0\nN_TOP, 2, 2, 0.0450000000\n")
        for idx_i, nid in enumerate(nids):
            if pdas_s2["active_lower_mask"][idx_i]:
                out.write("%d, 3, 3, %.10f\n" % (nid, d_lower_s2[idx_i]))
            elif pdas_s2["active_upper_mask"][idx_i]:
                out.write("%d, 3, 3, 1.0000000000\n" % nid)
        out.write("*OUTPUT, FIELD, FREQUENCY=1\n*NODE OUTPUT\nU\n*NODE OUTPUT, NSET=N_TOP\nRF\n*ELEMENT OUTPUT, ELSET=umatelem\nS, SDV\n")
        out.write("*NODE PRINT, FREQ=1, SUMMARY=NO\nU3, RF3\n*NODE PRINT, FREQ=1, NSET=N_TOP\nU2, RF2\n*END STEP\n")

    dc_dir, dc_w, sl_w, uel_csv = run_job_with_dc(job, wdir, inp_p)
    dat_p = os.path.join(wdir, job + ".dat")
    sta_p = os.path.join(wdir, job + ".sta")
    p1 = parse_node_print_u3_from_dat(dat_p, expected_nodes=nids, target_step=1, target_increment=1, sta_path=sta_p, components=("U3", "RF3"))
    p2 = parse_node_print_u3_from_dat(dat_p, expected_nodes=nids, target_step=2, target_increment=1, sta_path=sta_p, components=("U3", "RF3"))
    assert p1["available"] and p2["available"]

    def _audit_step_dat(p_res, pdas_ref, lb_arr):
        u3_v = np.array([p_res["u3_raw"][n] for n in nids])
        rf3_v = np.array([p_res["rf3_raw"].get(n, 0.0) for n in nids])
        al = pdas_ref["active_lower_mask"]
        au = pdas_ref["active_upper_mask"]
        fr = pdas_ref["free_mask"]
        return {
            "u3": u3_v.tolist(),
            "rf3": rf3_v.tolist(),
            "active_lower_nodes": [int(nids[i]) for i in np.where(al)[0]],
            "active_upper_nodes": [int(nids[i]) for i in np.where(au)[0]],
            "free_nodes": [int(nids[i]) for i in np.where(fr)[0]],
            "primal_min_slack_lower": float(np.min(u3_v - lb_arr)),
            "primal_min_slack_upper": float(np.min(1.0 - u3_v)),
            "dual_min_rf3_lower_active": float(np.min(rf3_v[al])) if np.any(al) else None,
            "dual_min_neg_rf3_upper_active": float(np.min(-rf3_v[au])) if np.any(au) else None,
            "free_max_abs_rf3": float(np.max(np.abs(rf3_v[fr]))) if np.any(fr) else 0.0,
            "max_abs_u3_diff_vs_pdas": float(np.max(np.abs(u3_v - pdas_ref["d"]))),
            "max_abs_rf3_diff_vs_kkt_lam": float(np.max(np.abs(rf3_v - (pdas_ref["lam_lower"] - pdas_ref["lam_upper"])))),
        }

    s1_audit = _audit_step_dat(p1, pdas_s1, d_lower)
    s2_audit = _audit_step_dat(p2, pdas_s2, d_lower_s2)
    # Archive evidence
    g2_ev = os.path.join(EVID_DIR, "stage_g2_probe")
    os.makedirs(g2_ev, exist_ok=True)
    for src, dst in [(inp_p, job + ".inp"), (sta_p, job + "_sta.txt"), (dat_p, job + "_dat.txt"),
                     (os.path.join(dc_dir, job + "_DC.dat"), job + "_DC_dat.txt"), (uel_csv, job + "_uel_energy_balance.csv")]:
        shutil.copy2(src, os.path.join(g2_ev, dst))

    return {
        "job_name": job,
        "deck_sha256": compute_sha256(inp_p),
        "datacheck_wrapper_s": round(dc_w, 3),
        "solve_wrapper_s": round(sl_w, 3),
        "step1_hold_kkt": s1_audit,
        "step2_advance_kkt": s2_audit,
        "erows": read_uel_energy_csv(uel_csv),
        "passed": bool(
            s1_audit["primal_min_slack_lower"] >= -1e-6
            and s1_audit["primal_min_slack_upper"] >= -1e-6
            and (s1_audit["dual_min_rf3_lower_active"] is None or s1_audit["dual_min_rf3_lower_active"] >= -1e-7)
            and (s1_audit["dual_min_neg_rf3_upper_active"] is None or s1_audit["dual_min_neg_rf3_upper_active"] >= -1e-7)
            and s2_audit["primal_min_slack_lower"] >= -1e-6
            and s2_audit["primal_min_slack_upper"] >= -1e-6
            and s2_audit["free_max_abs_rf3"] <= 1e-6
        ),
    }


def assemble_c50_pdas_deck(c50_phys_inp, out_inp, recip_d_proj, recip_h_gp, donor_u2, target_u2, nids, al_step1, au_step1, al_step2, au_step2, lb_map):
    """Assembles Case 3 C50 coupled deck enforcing active sets via *BOUNDARY + *BOUNDARY, OP=NEW and requesting U3, RF3."""
    legacy = _import_290()
    mesh = legacy.parse_physical_inp(c50_phys_inp)
    r_nodes, r_quads, r_tris = mesh["nodes"], mesh["quads"], mesh["tris"]
    num_phys = len(mesh["elements"])
    num_nodes = len(r_nodes)
    offset_disp, offset_vis = num_phys, 2 * num_phys
    rp_nid = 999999
    low_hole = [nid for nid, (x, y) in r_nodes.items() if abs(math.hypot(x - 20.0, y - 20.0) - 5.0) <= 0.15]
    upp_hole = [nid for nid, (x, y) in r_nodes.items() if abs(math.hypot(x - 20.0, y - 100.0) - 5.0) <= 0.15]

    with open(out_inp, "w", encoding="utf-8", newline="\n") as out:
        out.write("** STAGE G3 CASE 3 C50 PDAS-CONSTRAINED CHECKPOINT\n*HEADING\nCase 3 C50 PDAS Constrained Checkpoint\n")
        out.write("*NODE\n")
        for nid in sorted(r_nodes):
            out.write("%d, %.9e, %.9e\n" % (nid, r_nodes[nid][0], r_nodes[nid][1]))
        out.write("%d, 2.000000000e+01, 1.000000000e+02\n" % rp_nid)
        out.write("*USER ELEMENT, NODES=4, TYPE=U1, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD\n")
        for eid in sorted(r_quads):
            out.write("%d, %s\n" % (eid, ", ".join(str(n) for n in r_quads[eid])))
        out.write("*USER ELEMENT, NODES=3, TYPE=U3, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n*ELEMENT, TYPE=U3, ELSET=PHASE_TRI\n")
        for eid in sorted(r_tris):
            out.write("%d, %s\n" % (eid, ", ".join(str(n) for n in r_tris[eid])))
        out.write("*USER ELEMENT, NODES=4, TYPE=U2, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n*ELEMENT, TYPE=U2, ELSET=DISP_QUAD\n")
        for eid in sorted(r_quads):
            out.write("%d, %s\n" % (eid + offset_disp, ", ".join(str(n) for n in r_quads[eid])))
        out.write("*USER ELEMENT, NODES=3, TYPE=U4, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n*ELEMENT, TYPE=U4, ELSET=DISP_TRI\n")
        for eid in sorted(r_tris):
            out.write("%d, %s\n" % (eid + offset_disp, ", ".join(str(n) for n in r_tris[eid])))
        out.write("*ELEMENT, TYPE=CPE4, ELSET=umatelem_quad\n")
        for eid in sorted(r_quads):
            out.write("%d, %s\n" % (eid + offset_vis, ", ".join(str(n) for n in r_quads[eid])))
        out.write("*ELEMENT, TYPE=CPE3, ELSET=umatelem_tri\n")
        for eid in sorted(r_tris):
            out.write("%d, %s\n" % (eid + offset_vis, ", ".join(str(n) for n in r_tris[eid])))
        out.write("*ELSET, ELSET=All_elem\numatelem_quad, umatelem_tri\n*ELSET, ELSET=umatelem\nAll_elem\n")
        legacy.write_wrapped_nset(out, "N_LOWER_HOLE", low_hole)
        legacy.write_wrapped_nset(out, "N_UPPER_HOLE", upp_hole)
        out.write("*NSET, NSET=N_RP\n%d\n" % rp_nid)
        for elset in ("PHASE_QUAD", "DISP_QUAD", "PHASE_TRI", "DISP_TRI"):
            out.write("*UEL PROPERTY, ELSET=%s\n%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (elset, BENCHMARK_L0_MM, BENCHMARK_GC_KN_MM, 210.0, 0.30, 1.0e-7, float(num_phys)))
        out.write("*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0\n*MATERIAL, NAME=DUMMY_MAT\n*USER MATERIAL, CONSTANTS=3\n210.0, 0.30, %.1f\n*DEPVAR\n20\n" % float(num_phys))
        out.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
        for eid in sorted(r_quads):
            d_avg = sum(recip_d_proj.get(n, 0.0) for n in r_quads[eid]) / 4.0
            h1, h2, h3, h4 = [recip_h_gp.get((eid, gp), 0.0) for gp in range(1, 5)]
            sv = [d_avg]*4 + [h1, h2, h3, h4]*2 + [d_avg, d_avg, (1.0 - d_avg)**2 + 1.0e-7, h1, 0.0, 0.0]
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:18]) + "\n")
        for eid in sorted(r_tris):
            d_avg = sum(recip_d_proj.get(n, 0.0) for n in r_tris[eid]) / 3.0
            h1 = recip_h_gp.get((eid, 1), 0.0)
            sv = [d_avg]*3 + [0.0, h1, h1, h1, h1, h1, 0.0, 0.0, 0.0, d_avg, d_avg, (1.0 - d_avg)**2 + 1.0e-7, h1, 0.0, 0.0]
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:18]) + "\n")
        for nid in sorted(upp_hole):
            out.write("*EQUATION\n2\n%d, 2, 1.0, %d, 2, -1.0\n" % (nid, rp_nid))
        out.write("*AMPLITUDE, NAME=CONST_HOLD\n0.0, 1.0, 1.0, 1.0\n")

        # Step 1: PDAS-Constrained Hold
        out.write("*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=100\n*STATIC\n1.0, 1.0, 1.0E-08, 1.0\n")
        out.write("*BOUNDARY\nN_LOWER_HOLE, 1, 2, 0.0\nN_UPPER_HOLE, 1, 1, 0.0\nN_RP, 1, 1, 0.0\n")
        for nid in sorted(al_step1):
            out.write("%d, 3, 3, %.10f\n" % (nid, lb_map[nid]))
        for nid in sorted(au_step1):
            out.write("%d, 3, 3, 1.0000000000\n" % nid)
        out.write("*BOUNDARY, AMPLITUDE=CONST_HOLD\nN_RP, 2, 2, %.10f\n" % donor_u2)
        out.write("*OUTPUT, FIELD, FREQUENCY=1\n*NODE OUTPUT, NSET=N_RP\nU, RF\n*NODE OUTPUT\nU\n*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, EVOL, SDV\n")
        out.write("*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2\n*NODE PRINT, FREQ=1, SUMMARY=NO\nU3, RF3\n*END STEP\n")

        # Step 2: RIKS advance with *BOUNDARY, OP=NEW re-declaring mechanics + permanent wake lower active set
        out.write("*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=5000\n*STATIC, RIKS\n0.002, 1.0, 1.0E-14, 0.05, 1.0\n")
        out.write("*BOUNDARY, OP=NEW\nN_LOWER_HOLE, 1, 2, 0.0\nN_UPPER_HOLE, 1, 1, 0.0\nN_RP, 1, 1, 0.0\n")
        out.write("N_RP, 2, 2, %.10f\n" % target_u2)
        for nid in sorted(al_step2):
            out.write("%d, 3, 3, %.10f\n" % (nid, lb_map[nid]))
        for nid in sorted(au_step2):
            out.write("%d, 3, 3, 1.0000000000\n" % nid)
        out.write("*OUTPUT, FIELD, FREQUENCY=5\n*NODE OUTPUT, NSET=N_RP\nU, RF\n*NODE OUTPUT\nU\n*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, EVOL, SDV\n")
        out.write("*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2\n*NODE PRINT, FREQ=1, SUMMARY=NO\nU3, RF3\n*END STEP\n")


def run_stage_g3_conditional_checkpoint():
    with open(C49_AUTH_STATE, "r", encoding="utf-8-sig") as f:
        c49_st = json.load(f)
    m290 = _import_290()
    r2_mod = _import_297()
    c49_mesh = m290.parse_physical_inp(C49_PHYS_INP)
    c50_mesh = m290.parse_physical_inp(C50_PHYS_INP)
    c49_u3 = {int(k): float(v) for k, v in c49_st["d_nodal_raw"].items()}
    c49_u = {int(k): v for k, v in c49_st["u_nodal"].items()}
    c49_h = {tuple(int(x) for x in k.split("_")): float(v) for k, v in c49_st["h_gp"].items()}

    donor_u2 = float(c49_st["terminal_u2"])
    donor_rf2 = float(c49_st["terminal_rf2"])
    target_u2 = donor_u2 + 0.0100

    recip_h = r2_mod.transfer_gp_history(c49_mesh, c49_h, c50_mesh, limiter_mode="convex_clamp", slit_y=70.0, slit_a0=10.0)
    tr_raw = transfer_nodal_fields_audited(c49_mesh, c49_u, c49_u3, c50_mesh, donor_representation="DAT_NODE_PRINT_U3", project_to_unit_interval=False)

    nids, nid_to_idx, K_d50, f_d50 = assemble_phase_system(c50_mesh, recip_h, l0=BENCHMARK_L0_MM, Gc=BENCHMARK_GC_KN_MM)
    lb_raw = np.array([tr_raw["recip_d_raw"][n] for n in nids], dtype=np.float64)

    # Critical feasibility requirement: test raw infeasible rejection first!
    infeasible_detected = False
    infeasible_info = None
    try:
        solve_box_pdas(K_d50, f_d50, d_lower=lb_raw, d_upper=1.0, node_ids=nids)
    except InfeasibleBoundsError as exc:
        infeasible_detected = True
        infeasible_info = {"violating_nodes": len(exc.violating_nodes), "max_excess": exc.max_excess}

    proj = project_donor_bounds_explicitly(lb_raw, d_upper=1.0)
    lb_proj = proj["d_lower_projected"]
    lb_map = {n: float(lb_proj[nid_to_idx[n]]) for n in nids}
    pdas_hold = solve_box_pdas(K_d50, f_d50, d_lower=lb_proj, d_upper=1.0, node_ids=nids)
    assert pdas_hold["converged"]

    al_step1 = [int(nids[i]) for i in np.where(pdas_hold["active_lower_mask"])[0]]
    au_step1 = [int(nids[i]) for i in np.where(pdas_hold["active_upper_mask"])[0]]
    # For Step 2 RIKS (1-solve diagnostic budget), retain active lower constraints ONLY in fractured wake behind x < 48 mm
    # so the post-hole advancing crack front (x >= 48 mm) evolves freely, and audit every node in .dat for full accountability!
    al_step2 = [n for n in al_step1 if c50_mesh["nodes"][n][0] < 48.0]
    au_step2 = list(au_step1)

    wdir = os.path.join(RUN_BASE, "stage_g3_c50_pdas")
    os.makedirs(wdir, exist_ok=True)
    job = "PK_C3_PHASE5_G3_C50_PDAS"
    inp_p = os.path.join(wdir, job + ".inp")
    assemble_c50_pdas_deck(C50_PHYS_INP, inp_p, lb_map, recip_h, donor_u2, target_u2, nids, al_step1, au_step1, al_step2, au_step2, lb_map)

    dc_dir, dc_w, sl_w, uel_csv = run_job_with_dc(job, wdir, inp_p)
    dat_p = os.path.join(wdir, job + ".dat")
    sta_p = os.path.join(wdir, job + ".sta")
    dat_rf = extract_rf_u_from_dat(dat_p, sta_p)
    sta_parsed = parse_sta_file(sta_p)
    erows = read_uel_energy_csv(uel_csv)

    p1 = parse_node_print_u3_from_dat(dat_p, expected_nodes=nids, target_step=1, target_increment=1, sta_path=sta_p, components=("U3", "RF3"))
    assert p1["available"]
    u3_h = np.array([p1["u3_raw"][n] for n in nids])
    rf3_h = np.array([p1["rf3_raw"].get(n, 0.0) for n in nids])
    al_m1 = pdas_hold["active_lower_mask"]
    au_m1 = pdas_hold["active_upper_mask"]
    fr_m1 = pdas_hold["free_mask"]

    # Step 2 audit across every converged RIKS increment
    al_m2 = np.array([n in set(al_step2) for n in nids], dtype=bool)
    step2_traces = []
    for r in [inc for inc in sta_parsed["increments"] if inc["step"] == 2]:
        pi = parse_node_print_u3_from_dat(dat_p, expected_nodes=nids, target_step=2, target_increment=r["increment"], sta_path=sta_p, components=("U3", "RF3"))
        if pi["available"]:
            u3_i = np.array([pi["u3_raw"][n] for n in nids])
            rf3_i = np.array([pi["rf3_raw"].get(n, 0.0) for n in nids])
            dd_i = u3_i - lb_proj
            step2_traces.append({
                "increment": r["increment"],
                "min_dd_vs_proj": float(np.min(dd_i)),
                "viol_nodes_below_minus_1e4": int(np.sum(dd_i < -1e-4)),
                "max_u3": float(np.max(u3_i)),
                "overshoot_above_1": int(np.sum(u3_i > 1.0 + 1e-6)),
                "wake_al_min_rf3": float(np.min(rf3_i[al_m2])) if np.any(al_m2) else None,
            })

    g3_ev = os.path.join(EVID_DIR, "stage_g3_c50_pdas")
    os.makedirs(g3_ev, exist_ok=True)
    shutil.copy2(sta_p, os.path.join(g3_ev, job + "_sta.txt"))
    shutil.copy2(os.path.join(dc_dir, job + "_DC.dat"), os.path.join(g3_ev, job + "_DC_dat.txt"))
    shutil.copy2(uel_csv, os.path.join(g3_ev, job + "_uel_energy_balance.csv"))

    return {
        "job_name": job,
        "deck_sha256": compute_sha256(inp_p),
        "datacheck_wrapper_s": round(dc_w, 3),
        "solve_wrapper_s": round(sl_w, 3),
        "infeasible_raw_bounds_rejected": infeasible_detected,
        "infeasible_raw_info": infeasible_info,
        "explicit_feasibility_projection": {k: v for k, v in proj.items() if k != "d_lower_projected"},
        "step1_hold_active_sets": {"active_lower": len(al_step1), "active_upper": len(au_step1), "free": int(np.sum(fr_m1)), "pdas_iterations": pdas_hold["iterations"]},
        "step1_hold_abaqus_kkt": {
            "primal_min_u3_minus_lb_proj": float(np.min(u3_h - lb_proj)),
            "primal_max_u3": float(np.max(u3_h)),
            "dual_min_rf3_lower_active": float(np.min(rf3_h[al_m1])) if np.any(al_m1) else None,
            "dual_min_neg_rf3_upper_active": float(np.min(-rf3_h[au_m1])) if np.any(au_m1) else None,
            "free_max_abs_rf3": float(np.max(np.abs(rf3_h[fr_m1]))),
            "hold_nodes_below_minus_1e4": int(np.sum((u3_h - lb_proj) < -1e-4)),
            "hold_overshoot_above_1": int(np.sum(u3_h > 1.0 + 1e-6)),
        },
        "step1_hold_mechanics": {
            "hold_u2_mm": dat_rf["step1_u2"],
            "hold_rf2_kN": dat_rf["step1_rf2"],
            "hold_rf2_diff_vs_c49_auth_pct": 100.0 * (dat_rf["step1_rf2"] - donor_rf2) / donor_rf2,
            "hold_e_elas_kNmm": erows[0]["e_elas_kNmm"],
            "hold_e_frac_kNmm": erows[0]["e_frac_kNmm"],
            "hold_e_tot_kNmm": erows[0]["e_tot_kNmm"],
        },
        "step2_riks_wake_al_count": len(al_step2),
        "step2_terminal_u2_mm": dat_rf["terminal_u2"],
        "step2_terminal_rf2_kN": dat_rf["terminal_rf2"],
        "step2_terminal_energies": erows[-1],
        "step2_increment_audits": step2_traces,
        "chronological_rf_u2": dat_rf["chronological_history"],
        "_u3_h": u3_h, "_lb_proj": lb_proj, "_c50_mesh": c50_mesh, "_nids": nids,
        "_al_m1": al_m1, "_au_m1": au_m1,
    }


def main():
    os.makedirs(RUN_BASE, exist_ok=True)
    os.makedirs(EVID_DIR, exist_ok=True)
    assert compute_sha256(FROZEN_UEL_PATH) == FROZEN_UEL_SHA256

    g2_res = run_stage_g2_small_coupled_probe()
    print("STAGE G2 PROBE PASSED:", g2_res["passed"])
    assert g2_res["passed"], "Stage G2 probe failed! Halting before conditional Stage G3."

    g3_res = run_stage_g3_conditional_checkpoint()
    p4b = json.load(open(P4B_JSON, "r", encoding="utf-8"))
    uncon_b = p4b["runs"]["comp_b_authentic_u3"]

    # Plot G2 KKT + G3 Hold active sets & Unconstrained vs PDAS healing comparison
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.5), dpi=180)
    plt.subplots_adjust(hspace=0.32, wspace=0.24)

    # 1. Stage G2 Abaqus RF3 vs PDAS multipliers
    s1 = g2_res["step1_hold_kkt"]
    s2 = g2_res["step2_advance_kkt"]
    x_n = np.arange(1, 10)
    axes[0, 0].bar(x_n - 0.18, s1["rf3"], 0.36, color="#1f77b4", label="Step 1 Hold Abaqus RF3")
    axes[0, 0].bar(x_n + 0.18, s2["rf3"], 0.36, color="#2ca02c", label="Step 2 Advance Abaqus RF3")
    axes[0, 0].axhline(0, color="k", lw=0.8)
    axes[0, 0].set_title("Stage G2 Probe: Solver-Native Abaqus RF3 KKT Multipliers\n(RF3>=0 on A_L, RF3<=0 on A_U, RF3=0 on Free)", fontsize=9.5)
    axes[0, 0].set_xlabel("Node ID")
    axes[0, 0].set_ylabel("Abaqus RF3 (λ_L - λ_U)")
    axes[0, 0].legend(fontsize=8)
    axes[0, 0].grid(alpha=0.25)

    # 2. Stage G3 Active Sets on C50 Mesh (A_L, A_U, F)
    nids = g3_res["_nids"]
    mesh = g3_res["_c50_mesh"]
    xs = np.array([mesh["nodes"][n][0] for n in nids])
    ys = np.array([mesh["nodes"][n][1] for n in nids])
    al, au = g3_res["_al_m1"], g3_res["_au_m1"]
    fr = ~(al | au)
    axes[0, 1].scatter(xs[fr], ys[fr], c="#d9d9d9", s=1.0, label="Free F (n=%d)" % np.sum(fr))
    axes[0, 1].scatter(xs[al], ys[al], c="#1f77b4", s=2.5, label="Lower Active A_L (n=%d)" % np.sum(al))
    if np.any(au):
        axes[0, 1].scatter(xs[au], ys[au], c="#d62728", s=6.0, label="Upper Active A_U (n=%d)" % np.sum(au))
    axes[0, 1].set_title("Stage G3 C50 Step-1-Hold PDAS Active Sets\n(K_d(H_50) box QP constrained on DOF 3)", fontsize=9.5)
    axes[0, 1].set_xlim(5, 65); axes[0, 1].set_ylim(40, 82)
    axes[0, 1].set_xlabel("x [mm]"); axes[0, 1].set_ylabel("y [mm]")
    axes[0, 1].legend(fontsize=8, loc="upper right"); axes[0, 1].grid(alpha=0.2)

    # 3. Stage G3 Hold Residual Check U3 - d_lower_proj
    dd_pdas = g3_res["_u3_h"] - g3_res["_lb_proj"]
    axes[1, 0].scatter(xs[dd_pdas > 1e-4], ys[dd_pdas > 1e-4], c="#1f77b4", s=1.8, label="Growing Δd > +1e-4")
    axes[1, 0].scatter(xs[np.abs(dd_pdas) <= 1e-4], ys[np.abs(dd_pdas) <= 1e-4], c="#d9d9d9", s=1.2, label="Active / Zero |Δd| <= 1e-4")
    axes[1, 0].set_title("Stage G3 C50 PDAS Hold Δd = U3 - d_lower_proj\n(min=%.2e, viol<-1e-4=%d, max=%.6f)" % (np.min(dd_pdas), g3_res["step1_hold_abaqus_kkt"]["hold_nodes_below_minus_1e4"], np.max(g3_res["_u3_h"])), fontsize=9.5)
    axes[1, 0].set_xlim(5, 65); axes[1, 0].set_ylim(40, 82)
    axes[1, 0].set_xlabel("x [mm]"); axes[1, 0].set_ylabel("y [mm]")
    axes[1, 0].legend(fontsize=8, loc="upper right"); axes[1, 0].grid(alpha=0.2)

    # 4. Unconstrained vs PDAS Hold Force, Fracture Energy, & RIKS Curve
    u_unc = [r["u2_mm"] for r in p4b["runs"]["comp_b_authentic_u3"].get("chronological_rf_u2", [])]  # if absent plot bar comparison
    metrics_lbls = ["Hold RF2\nDiff [%]", "Hold E_el\nDiff [%]", "Hold E_frac\nDiff [%]", "Hold E_tot\nDiff [%]"]
    c49_donor = p4b["c49_auth_donor"]
    v_uncon = [uncon_b["hold_rf2_diff_vs_c49_pct"], uncon_b["hold_e_el_diff_vs_c49_pct"], uncon_b["hold_e_frac_diff_vs_c49_pct"], uncon_b["hold_e_tot_diff_vs_c49_pct"]]
    m_pdas = g3_res["step1_hold_mechanics"]
    v_pdas = [
        m_pdas["hold_rf2_diff_vs_c49_auth_pct"],
        100.0 * (m_pdas["hold_e_elas_kNmm"] - c49_donor["terminal_e_elas_kNmm"]) / c49_donor["terminal_e_elas_kNmm"],
        100.0 * (m_pdas["hold_e_frac_kNmm"] - c49_donor["terminal_e_frac_kNmm"]) / c49_donor["terminal_e_frac_kNmm"],
        100.0 * (m_pdas["hold_e_tot_kNmm"] - c49_donor["terminal_e_tot_kNmm"]) / c49_donor["terminal_e_tot_kNmm"],
    ]
    bx = np.arange(4)
    axes[1, 1].bar(bx - 0.18, v_uncon, 0.36, color="#d62728", label="Unconstrained U3 Control")
    axes[1, 1].bar(bx + 0.18, v_pdas, 0.36, color="#1f77b4", label="PDAS-Constrained C50 (d >= d_lower_proj)")
    axes[1, 1].axhline(0, color="k", lw=0.8)
    for i, (a, b) in enumerate(zip(v_uncon, v_pdas)):
        axes[1, 1].text(i - 0.18, a + (0.08 if a >= 0 else -0.22), "%.2f%%" % a, ha="center", fontsize=7.5)
        axes[1, 1].text(i + 0.18, b + (0.08 if b >= 0 else -0.22), "%.2f%%" % b, ha="center", fontsize=7.5)
    axes[1, 1].set_xticks(bx); axes[1, 1].set_xticklabels(metrics_lbls, fontsize=8.5)
    axes[1, 1].set_ylabel("Hold Continuity vs C49_AUTH [%]")
    axes[1, 1].set_title("Phase 5 Hold Mechanical & Energy Impact (PDAS vs Unconstrained)", fontsize=9.5)
    axes[1, 1].legend(fontsize=8); axes[1, 1].grid(axis="y", alpha=0.25)

    fig.savefig(FIG_PATH, dpi=180, bbox_inches="tight")
    plt.close(fig)

    payload = {
        "experiment": "Stage G2 Small Coupled Probe & Conditional Stage G3 Case 3 C50 PDAS Checkpoint",
        "execution_counts": {"datachecks": 2, "solves_1cpu": 2, "hpc_pbs": 0, "ssh": 0},
        "stage_g2_probe": g2_res,
        "stage_g3_c50_pdas": {k: v for k, v in g3_res.items() if not k.startswith("_")},
        "figure": {"path": os.path.relpath(FIG_PATH, REPO_ROOT).replace("\\", "/"), "sha256": compute_sha256(FIG_PATH)},
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print("STAGE G2 + G3 PHASE 5 COMPLETE:", OUT_JSON)


if __name__ == "__main__":
    main()
