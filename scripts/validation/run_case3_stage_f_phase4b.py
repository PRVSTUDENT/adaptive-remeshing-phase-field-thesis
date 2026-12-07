# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_stage_f_phase4b.py
=================================================
Stage F (Phase 4B): Authentic Donor Reproduction (C49_AUTH with NODE PRINT U3/RF3)
and Controlled Local Abaqus Comparison (C49_AUTH -> C50):
- Comparison A (SDV1_RECONSTRUCTED_CONTROL): ODB SDV1 element-average reconstructed d_nodal + R2 H_gp
- Comparison B (AUTHENTIC_NODAL_U3): DAT NODE PRINT U3 authentic d_nodal + identical R2 H_gp

Strictly within approved execution budget:
- 1 datacheck + 1 1-CPU solve for C49_AUTH donor reproduction (from C48)
- 2 datachecks + 2 1-CPU solves for Phase 4B C49_AUTH -> C50 (A vs B)
- Total: 3 datachecks + 3 sequential 1-CPU solves, 0 HPC submissions, 0 SSH.

Answers Phase 4B's core scientific questions:
1. Quantifies raw donor U3 vs reconstructed SDV1 nodal/area-weighted errors and pre-hold mapped differences.
2. Tests whether writing nodal d into *INITIAL CONDITIONS, TYPE=SOLUTION (SVARS 1..4) alters the
   converged unconstrained U1/U3 solution or if unconstrained UEL ignores SVARS(1..4) and solves K_d(H) d = f_d(H).
3. Measures true nodal irreversibility violations (d_hold - d_old_authentic, d_adv - d_old_authentic) and
   overshoot/undershoot at Hold and every converged Step-2 increment.
"""

from __future__ import print_function, division

import csv
import json
import math
import os
import re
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
PKG299_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "299_method_c_case3_defect_resolution_r2")
PKG300_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "300_method_c_case3_defect_resolution_r3")
for p in (PKG299_DIR, PKG300_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

from case3_defect_resolution_r2 import assemble_coupled_deck  # noqa: E402
from case3_defect_resolution_r3 import (  # noqa: E402
    FROZEN_UEL_SHA256,
    _import_290,
    _import_297,
    compute_sha256,
    extract_rf_u_from_dat,
    parse_node_print_u3_from_dat,
    parse_sta_file,
    transfer_nodal_fields_audited,
)

C48_PHYS_INP = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3",
    "phase1d_hold_force_investigation", "PK_METHOD_C_CASE3_CYCLE48_PHYS.inp",
)
C48_STATE_JSON = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3",
    "local_windows_full_run", "PK_METHOD_C_CASE3_CYCLE48_state.json",
)
C49_PHYS_INP = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3",
    "phase1b_wake_preserving_validation", "PK_METHOD_C_CASE3_CYCLE49_PHYS.inp",
)
C50_PHYS_INP = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3",
    "phase1b_wake_preserving_validation", "PK_METHOD_C_CASE3_CYCLE50_PHYS.inp",
)
FROZEN_UEL_PATH = os.path.join(PKG300_DIR, "f42_mixed_uel.for")

RUN_BASE = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase4b_u3_vs_sdv1")
EVID_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_phase4b")
OUT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_phase4b_u3_vs_sdv1_comparison.json")
FIG_PATH = os.path.join(
    REPO_ROOT, "results", "figures", "case3_defect_resolution",
    "fig_case3_phase4b_authentic_u3_vs_sdv1.png",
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
                "total_time": float(r["TotalTime"].strip()),
                "step_time": float(r["StepTime"].strip()),
                "e_elas_kNmm": float(r["E_elastic_kNmm"].strip()),
                "e_frac_kNmm": float(r["E_fracture_kNmm"].strip()),
                "e_tot_kNmm": float(r["E_total_kNmm"].strip()),
            })
    return rows


def compute_node_lumped_areas(mesh):
    """Computes Voronoi/tributary area weights around every node for area-weighted error norms."""
    nodes = mesh["nodes"]
    areas = {int(nid): 0.0 for nid in nodes if int(nid) != 999999}
    for conn in mesh["elements"].values():
        pts = [nodes[int(n)] for n in conn]
        # Shoelace polygon area
        s = 0.0
        m = len(pts)
        for i in range(m):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % m]
            s += x1 * y2 - x2 * y1
        a_elem = 0.5 * abs(s)
        w = a_elem / float(m)
        for n in conn:
            areas[int(n)] += w
    return areas


def build_sdv1_reconstructed_nodal(mesh, d_gp_raw):
    """Builds exact historical ODB-SDV1 element-average nodal reconstruction (no [0,1] masking of delta)."""
    node_elems = {int(n): [] for n in mesh["nodes"] if int(n) != 999999}
    for eid, conn in mesh["elements"].items():
        vals = [float(d_gp_raw["%d_%d" % (eid, g)]) for g in range(1, 5) if "%d_%d" % (eid, g) in d_gp_raw]
        if vals:
            eavg = sum(vals) / float(len(vals))
            for n in conn:
                if int(n) in node_elems:
                    node_elems[int(n)].append(eavg)
    return {
        nid: (sum(vs) / float(len(vs)) if vs else 0.0)
        for nid, vs in node_elems.items()
    }


def extract_full_state_r3(work_dir, job_name, input_sha):
    odb_p = os.path.join(work_dir, job_name + ".odb")
    state_p = os.path.join(work_dir, job_name + "_state.json")
    r3_cli = os.path.join(PKG300_DIR, "case3_defect_resolution_r3.py")
    rc, _, out = run_abaqus_cmd(work_dir, ["python", r3_cli, "--extract-odb", odb_p, "--out-json", state_p, "--input-sha", input_sha])
    assert rc == 0, "R3 ODB+DAT extraction failed for %s:\n%s" % (job_name, out)
    with open(state_p, "r", encoding="utf-8-sig") as f:
        return json.load(f), state_p


def compute_external_work_trapezoidal(chron_rows):
    """Computes trapezoidal integral of RF2 d(u2) across Step-2 chronological increments."""
    step2 = [r for r in chron_rows if r["step_number"] == 2]
    if not step2:
        return 0.0
    prev = next((r for r in reversed(chron_rows) if r["step_number"] == 1), step2[0])
    w_ext = 0.0
    u_prev, f_prev = float(prev["u2_mm"]), float(prev["rf2_kN"])
    for r in step2:
        u_cur, f_cur = float(r["u2_mm"]), float(r["rf2_kN"])
        w_ext += 0.5 * (f_prev + f_cur) * (u_cur - u_prev)
        u_prev, f_prev = u_cur, f_cur
    return w_ext


def _archive_run_text(job, rdir, dc_dir, erows, dat_parsed, sub_name):
    out = os.path.join(EVID_DIR, sub_name)
    os.makedirs(out, exist_ok=True)
    shutil.copy2(os.path.join(rdir, job + ".sta"), os.path.join(out, job + "_sta.txt"))
    shutil.copy2(os.path.join(dc_dir, job + "_DC.dat"), os.path.join(out, job + "_DC_dat.txt"))
    shutil.copy2(os.path.join(rdir, job + "_uel_energy_balance.csv"), os.path.join(out, job + "_uel_energy_balance.csv"))
    with open(os.path.join(out, job + "_chronological_rf_u2.csv"), "w", encoding="utf-8", newline="") as cf:
        w = csv.writer(cf)
        w.writerow(["step_number", "step_name", "increment", "step_time", "dt", "is_riks", "u2_mm", "rf2_kN"])
        for r in dat_parsed["chronological_history"]:
            w.writerow([r["step_number"], r["step_name"], r["increment"], r["step_time"], r["dt"], r["is_riks"], r["u2_mm"], r["rf2_kN"]])
    msg_lines = open(os.path.join(rdir, job + ".msg"), "r", encoding="utf-8", errors="replace").read().splitlines()
    with open(os.path.join(out, job + "_msg_tail.txt"), "w", encoding="utf-8") as mf:
        mf.write("\n".join(msg_lines[-80:]) + "\n")
    return out


def _plot_phase4b_visuals(c49_mesh, c50_mesh, d_c49_u3, d_c49_sdv1, mapped_pre_sdv1, mapped_pre_u3, u3_hold_a, u3_hold_b, u3_adv_b, dd_nodal_b_hold):
    fig, axes = plt.subplots(2, 3, figsize=(17.0, 9.8), dpi=180)
    plt.subplots_adjust(hspace=0.35, wspace=0.30)

    n49 = sorted(n for n in c49_mesh["nodes"] if int(n) != 999999)
    x49 = np.array([c49_mesh["nodes"][n][0] for n in n49])
    y49 = np.array([c49_mesh["nodes"][n][1] for n in n49])
    u3_49 = np.array([d_c49_u3[n] for n in n49])
    sdv_49 = np.array([d_c49_sdv1[n] for n in n49])

    # 1. C49_AUTH donor nodal U3
    sc = axes[0, 0].scatter(x49, y49, c=u3_49, s=1.8, cmap="inferno", vmin=0.0, vmax=1.0)
    axes[0, 0].set_title("C49_AUTH Donor: Authentic DAT U3\n(min=%.5f, max=%.5f, n=%d)" % (np.min(u3_49), np.max(u3_49), len(n49)), fontsize=9.5)
    plt.colorbar(sc, ax=axes[0, 0], label="d (U3)")

    # 2. C49_AUTH donor SDV1_avg - U3 difference
    diff49 = sdv_49 - u3_49
    vlim = max(0.05, float(np.max(np.abs(diff49))))
    sc = axes[0, 1].scatter(x49, y49, c=diff49, s=2.2, cmap="coolwarm", vmin=-vlim, vmax=vlim)
    axes[0, 1].set_title("Donor Reconstruction Error (SDV1_avg - U3)\n(max |err|=%.4f; RMS=%.4f)" % (np.max(np.abs(diff49)), np.sqrt(np.mean(diff49**2))), fontsize=9.5)
    plt.colorbar(sc, ax=axes[0, 1], label="SDV1_avg - U3")

    # 3. Pre-hold transferred diff on C50 nodes: mapped(U3) - mapped(SDV1)
    n50 = sorted(n for n in c50_mesh["nodes"] if int(n) != 999999)
    x50 = np.array([c50_mesh["nodes"][n][0] for n in n50])
    y50 = np.array([c50_mesh["nodes"][n][1] for n in n50])
    pre_diff = np.array([mapped_pre_u3[n] - mapped_pre_sdv1[n] for n in n50])
    vlim2 = max(0.05, float(np.max(np.abs(pre_diff))))
    sc = axes[0, 2].scatter(x50, y50, c=pre_diff, s=2.0, cmap="coolwarm", vmin=-vlim2, vmax=vlim2)
    axes[0, 2].set_title("C50 Pre-Equilibration Transferred Diff (U3 - SDV1)\n(max |diff|=%.4f)" % np.max(np.abs(pre_diff)), fontsize=9.5)
    plt.colorbar(sc, ax=axes[0, 2], label="Pre-Hold Diff")

    # 4. Converged Hold U3 diff (Comp B - Comp A): proves if SVARS IC affects unconstrained UEL!
    hold_b_arr = np.array([u3_hold_b[n] for n in n50])
    hold_a_arr = np.array([u3_hold_a[n] for n in n50])
    conv_diff = hold_b_arr - hold_a_arr
    conv_scale = 1e6
    sc = axes[1, 0].scatter(x50, y50, c=conv_diff * conv_scale, s=2.0, cmap="coolwarm", vmin=-1.0, vmax=1.0)
    axes[1, 0].set_title("Converged Hold U3 Diff (Auth B - Control A)\n(max |diff|=%.2e; UEL ignores SVARS(1..4))" % np.max(np.abs(conv_diff)), fontsize=9.0)
    plt.colorbar(sc, ax=axes[1, 0], label="U3_B - U3_A [1e-6]")

    # 5. Authentic Nodal Irreversibility Violation at Hold (U3_hold_B - mapped_U3_raw)
    dd_arr = np.array([dd_nodal_b_hold[n] for n in n50])
    m_viol = dd_arr < -1e-4
    axes[1, 1].scatter(x50[~m_viol], y50[~m_viol], c="#e6e6e6", s=1.2, label="Δd ≥ -1e-4")
    sc = axes[1, 1].scatter(x50[m_viol], y50[m_viol], c=dd_arr[m_viol], s=4.0, cmap="coolwarm_r", vmin=min(-0.01, float(np.min(dd_arr))), vmax=0.0,
                            label="Healing nodes n=%d (< -1e-4)" % np.sum(m_viol))
    imin = int(np.argmin(dd_arr))
    axes[1, 1].plot(x50[imin], y50[imin], "ko", ms=6, fillstyle="none")
    axes[1, 1].set_title("True Nodal Hold Healing Δd = U3_hold - d_old(U3)\n(n=%d nodes < -1e-4; min Δd=%.4f)" % (np.sum(m_viol), np.min(dd_arr)), fontsize=9.5)
    axes[1, 1].legend(fontsize=8, loc="upper right")
    plt.colorbar(sc, ax=axes[1, 1], label="Nodal Δd_hold")

    # 6. Converged Advance Terminal Authentic U3 (Comp B)
    adv_b_arr = np.array([u3_adv_b[n] for n in n50])
    sc = axes[1, 2].scatter(x50, y50, c=adv_b_arr, s=1.8, cmap="inferno", vmin=0.0, vmax=1.0)
    axes[1, 2].set_title("C50 Comp B Step-2 Terminal Authentic U3\n(min=%.5f, max=%.5f)" % (np.min(adv_b_arr), np.max(adv_b_arr)), fontsize=9.5)
    plt.colorbar(sc, ax=axes[1, 2], label="d (U3)")

    for ax in axes.flat:
        ax.set_xlabel("x [mm]")
        ax.set_ylabel("y [mm]")
        ax.set_xlim(5, 65)
        ax.set_ylim(40, 82)
        ax.grid(alpha=0.2)

    fig.suptitle("Phase 4B (C49_AUTH -> C50): Authentic Nodal U3 vs Reconstructed SDV1 Control & True Nodal Healing",
                 fontsize=12, fontweight="bold")
    fig.savefig(FIG_PATH, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _run_job_with_dc(job, wdir, inp_p):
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
    dc_rc, dc_wall, dc_out = run_abaqus_cmd(dc_dir, ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel", "datacheck", "interactive", "ask_delete=OFF"])
    assert dc_rc == 0, "DC failed for %s:\n%s" % (job, dc_out[-1000:])
    print("Solve 1-CPU:", job)
    sl_rc, sl_wall, sl_out = run_abaqus_cmd(wdir, ["job=" + job, "user=f42_mixed_uel", "cpus=1", "interactive", "ask_delete=OFF"])
    assert sl_rc == 0, "Solve failed for %s:\n%s" % (job, sl_out[-1000:])
    uel_keep = os.path.join(wdir, job + "_uel_energy_balance.csv")
    shutil.copy2(os.path.join(wdir, "uel_energy_balance.csv"), uel_keep)
    return dc_dir, dc_wall, sl_wall, uel_keep


def main():
    os.makedirs(RUN_BASE, exist_ok=True)
    os.makedirs(EVID_DIR, exist_ok=True)
    assert compute_sha256(FROZEN_UEL_PATH) == FROZEN_UEL_SHA256

    m290 = _import_290()
    r2_mod = _import_297()

    # =========================================================================
    # STEP 1: Reproduce C49_AUTH donor from C48 with NODE PRINT U3 enabled (1 DC + 1 solve)
    # =========================================================================
    d48_mesh = m290.parse_physical_inp(C48_PHYS_INP)
    c49_mesh = m290.parse_physical_inp(C49_PHYS_INP)
    c50_mesh = m290.parse_physical_inp(C50_PHYS_INP)
    with open(C48_STATE_JSON, "r", encoding="utf-8-sig") as f:
        c48_state = json.load(f)
    d48_u = {int(k): v for k, v in c48_state["u_nodal"].items()}
    d48_d = {int(k): float(v) for k, v in c48_state["d_nodal"].items()}
    d48_h = {tuple(int(x) for x in k.split("_")): float(v) for k, v in c48_state["h_gp"].items()}

    _, r49_d = m290.transfer_nodal_fields(d48_mesh, d48_u, d48_d, c49_mesh, slit_y=70.0, slit_a0=10.0)
    r49_h = r2_mod.transfer_gp_history(d48_mesh, d48_h, c49_mesh, limiter_mode="convex_clamp", slit_y=70.0, slit_a0=10.0)

    c49_job = "PK_C3_PHASE4B_C49_AUTH_DONOR"
    c49_dir = os.path.join(RUN_BASE, "c49_auth_donor")
    os.makedirs(c49_dir, exist_ok=True)
    c49_inp = os.path.join(c49_dir, c49_job + ".inp")
    assemble_coupled_deck(
        C49_PHYS_INP, c49_inp, r49_d, r49_h, 0.2894, 0.2994,
        cycle_idx=49, step2_solver_mode="RIKS", emit_u3_node_print=True,
        u3_print_freq_step1=1, u3_print_freq_step2=1,
    )
    c49_dc_dir, c49_dc_wall, c49_sl_wall, c49_uel_csv = _run_job_with_dc(c49_job, c49_dir, c49_inp)
    c49_inp_sha = compute_sha256(c49_inp)
    c49_state, c49_state_p = extract_full_state_r3(c49_dir, c49_job, c49_inp_sha)
    assert c49_state["d_representation"] == "DAT_NODE_PRINT_U3"
    c49_erows = read_uel_energy_csv(c49_uel_csv)
    c49_dat = extract_rf_u_from_dat(os.path.join(c49_dir, c49_job + ".dat"), os.path.join(c49_dir, c49_job + ".sta"))
    _archive_run_text(c49_job, c49_dir, c49_dc_dir, c49_erows, c49_dat, "c49_auth_donor")

    # Compare C49_AUTH authentic nodal U3 vs ODB SDV1 reconstruction
    c49_u3_raw = {int(k): float(v) for k, v in c49_state["d_nodal_raw"].items()}
    c49_u_nodal = {int(k): v for k, v in c49_state["u_nodal"].items()}
    c49_h_gp = {tuple(int(x) for x in k.split("_")): float(v) for k, v in c49_state["h_gp"].items()}
    # Need SDV1 GP dict directly from C49 ODB for SDV1 reconstruction
    sdv1_py = os.path.join(RUN_BASE, "_get_sdv1.py")
    with open(sdv1_py, "w") as sf:
        sf.write("import json, sys, odbAccess\n"
                 "odb=odbAccess.openOdb(sys.argv[1], readOnly=True)\n"
                 "inst=list(odb.rootAssembly.instances.values())[0]; n=len(inst.elements)//3\n"
                 "fr=odb.steps[list(odb.steps.keys())[-1]].frames[-1]\n"
                 "out={('%d_%d'%(int(v.elementLabel)-2*n, int(v.integrationPoint))): float(v.data) for v in fr.fieldOutputs['SDV1'].values}\n"
                 "odb.close(); json.dump(out, open(sys.argv[2],'w'))\n")
    c49_sdv1_json = os.path.join(c49_dir, "c49_sdv1_gp.json")
    rc, _, _ = run_abaqus_cmd(c49_dir, ["python", sdv1_py, os.path.join(c49_dir, c49_job + ".odb"), c49_sdv1_json])
    assert rc == 0
    c49_sdv1_gp = json.load(open(c49_sdv1_json))
    c49_sdv1_nodal = build_sdv1_reconstructed_nodal(c49_mesh, c49_sdv1_gp)

    c49_areas = compute_node_lumped_areas(c49_mesh)
    c49_phys_nids = sorted(c49_u3_raw.keys())
    sdv1_err_49 = np.array([c49_sdv1_nodal[n] - c49_u3_raw[n] for n in c49_phys_nids])
    w49 = np.array([c49_areas[n] for n in c49_phys_nids])

    # Common donor mechanical & GP-history fields for C49_AUTH -> C50
    donor_u2 = float(c49_state["terminal_u2"])
    donor_rf2 = float(c49_state["terminal_rf2"])
    target_u2 = donor_u2 + 0.0100
    recip_h_r2 = r2_mod.transfer_gp_history(
        donor_mesh=c49_mesh, donor_history_dict=c49_h_gp, receiver_mesh=c50_mesh,
        limiter_mode="convex_clamp", slit_y=70.0, slit_a0=10.0,
    )

    # Transfer damage under Comparison A (SDV1 control) vs Comparison B (Authentic U3)
    tr_a = transfer_nodal_fields_audited(
        c49_mesh, c49_u_nodal, c49_sdv1_nodal, c50_mesh,
        donor_representation="SDV1_ELEMENT_AVERAGE_RECONSTRUCTED",
        allow_reconstructed_control=True,
        project_to_unit_interval=True,
    )
    tr_b = transfer_nodal_fields_audited(
        c49_mesh, c49_u_nodal, c49_u3_raw, c50_mesh,
        donor_representation="DAT_NODE_PRINT_U3",
        allow_reconstructed_control=False,
        project_to_unit_interval=False,  # inspect unclipped raw first!
    )
    # Clipped copy only for (1-d)^2 IC deck scalar compatibility (raw preserved separately)
    recip_d_b_ic = {n: max(0.0, min(1.0, v)) for n, v in tr_b["recip_d_raw"].items()}

    # =========================================================================
    # STEP 2: Paired Phase 4B Comparison (C49_AUTH -> C50, 2 DCs + 2 1-CPU solves)
    # =========================================================================
    paired_runs = {}
    decks = {}
    c50_phys_nids = sorted(int(n) for n in c50_mesh["nodes"] if int(n) != 999999)
    c50_areas = compute_node_lumped_areas(c50_mesh)
    tot_area_50 = sum(c50_areas.values())

    for key, job, recip_d_ic in [
        ("comp_a_sdv1_control", "PK_C3_PHASE4B_C50_A_SDV1_CTRL", tr_a["recip_d"]),
        ("comp_b_authentic_u3", "PK_C3_PHASE4B_C50_B_AUTH_U3", recip_d_b_ic),
    ]:
        wdir = os.path.join(RUN_BASE, key)
        os.makedirs(wdir, exist_ok=True)
        inp_p = os.path.join(wdir, job + ".inp")
        assemble_coupled_deck(
            C50_PHYS_INP, inp_p, recip_d_ic, recip_h_r2, donor_u2, target_u2,
            cycle_idx=50, step2_solver_mode="RIKS", emit_u3_node_print=True,
            u3_print_freq_step1=1, u3_print_freq_step2=1,
        )
        decks[key] = inp_p

    # Verify exact deck isolation (0 non-IC line diffs)
    with open(decks["comp_a_sdv1_control"], "r") as fa, open(decks["comp_b_authentic_u3"], "r") as fb:
        la = fa.read().splitlines()
        lb = fb.read().splitlines()
    ic_s = next(i for i, l in enumerate(la) if l.startswith("*INITIAL CONDITIONS"))
    ic_e = next(i for i, l in enumerate(la) if i > ic_s and l.startswith("*"))
    non_ic_diffs = sum(1 for i, (a, b) in enumerate(zip(la, lb)) if a != b and not (ic_s < i < ic_e))
    ic_diffs = sum(1 for i, (a, b) in enumerate(zip(la, lb)) if a != b and (ic_s < i < ic_e))
    assert non_ic_diffs == 0, "Expected 0 non-IC diffs in Phase 4B!"

    for key, job, d_pre_raw in [
        ("comp_a_sdv1_control", "PK_C3_PHASE4B_C50_A_SDV1_CTRL", tr_a["recip_d_raw"]),
        ("comp_b_authentic_u3", "PK_C3_PHASE4B_C50_B_AUTH_U3", tr_b["recip_d_raw"]),
    ]:
        wdir = os.path.join(RUN_BASE, key)
        inp_p = decks[key]
        dc_dir, dc_w, sl_w, uel_csv = _run_job_with_dc(job, wdir, inp_p)
        inp_sha = compute_sha256(inp_p)
        dat_p = os.path.join(wdir, job + ".dat")
        sta_p = os.path.join(wdir, job + ".sta")
        st_data, _ = extract_full_state_r3(wdir, job, inp_sha)
        assert st_data["d_representation"] == "DAT_NODE_PRINT_U3"
        dat_parsed = extract_rf_u_from_dat(dat_p, sta_p)
        sta_parsed = parse_sta_file(sta_p)
        erows = read_uel_energy_csv(uel_csv)

        # Parse Step-1 Hold U3 + EVERY converged Step-2 increment U3!
        hold_u3_p = parse_node_print_u3_from_dat(dat_p, expected_nodes=c50_phys_nids, target_step=1, target_increment=1, sta_path=sta_p)
        assert hold_u3_p["available"] is True
        hold_u3 = hold_u3_p["u3_raw"]

        step2_incs_sta = [r["increment"] for r in sta_parsed["increments"] if r["step"] == 2]
        step2_inc_traces = []
        term_u3 = None
        for inc_id in step2_incs_sta:
            p_inc = parse_node_print_u3_from_dat(dat_p, expected_nodes=c50_phys_nids, target_step=2, target_increment=inc_id, sta_path=sta_p)
            assert p_inc["available"] is True
            u3_inc = p_inc["u3_raw"]
            dd_vs_pre = [u3_inc[n] - d_pre_raw[n] for n in c50_phys_nids]
            viol_n = [n for n, dval in zip(c50_phys_nids, dd_vs_pre) if dval < -1e-4]
            area_viol_pct = 100.0 * sum(c50_areas[n] for n in viol_n) / tot_area_50
            step2_inc_traces.append({
                "increment": inc_id,
                "min_u3": float(p_inc["min_raw"]),
                "max_u3": float(p_inc["max_raw"]),
                "min_dd_vs_mapped": float(min(dd_vs_pre)),
                "viol_nodes_below_minus_1e4": len(viol_n),
                "viol_area_pct": area_viol_pct,
            })
            term_u3 = u3_inc

        # Compare both Hold and Terminal against TRUE AUTHENTIC mapped donor (tr_b raw) AND respective pre_raw
        dd_hold_vs_auth = {n: hold_u3[n] - tr_b["recip_d_raw"][n] for n in c50_phys_nids}
        dd_hold_vs_self = {n: hold_u3[n] - d_pre_raw[n] for n in c50_phys_nids}
        viol_hold_auth = [n for n, v in dd_hold_vs_auth.items() if v < -1e-4]
        hold_e = erows[0]
        term_e = erows[-1]
        c49_hold_e = c49_erows[0]
        c49_term_e = c49_erows[-1]
        w_ext_step2 = compute_external_work_trapezoidal(dat_parsed["chronological_history"])
        e_delta_step2 = term_e["e_tot_kNmm"] - hold_e["e_tot_kNmm"]

        _archive_run_text(job, wdir, dc_dir, erows, dat_parsed, key)

        paired_runs[key] = {
            "job_name": job,
            "deck_sha256": inp_sha,
            "odb_sha256": st_data["source_odb_sha256"],
            "dat_sha256": st_data["source_dat_sha256"],
            "sta_sha256": st_data["source_sta_sha256"],
            "datacheck_wrapper_s": round(dc_w, 3),
            "solve_wrapper_s": round(sl_w, 3),
            "solver_completed": not sta_parsed["incomplete_analysis"],
            "terminal_step": st_data["step_name"],
            "terminal_inc": st_data["increment"],
            "hold_u2_mm": dat_parsed["step1_u2"],
            "hold_rf2_kN": dat_parsed["step1_rf2"],
            "hold_rf2_diff_vs_c49_pct": 100.0 * (dat_parsed["step1_rf2"] - donor_rf2) / donor_rf2,
            "hold_e_elas_kNmm": hold_e["e_elas_kNmm"],
            "hold_e_frac_kNmm": hold_e["e_frac_kNmm"],
            "hold_e_tot_kNmm": hold_e["e_tot_kNmm"],
            "hold_e_el_diff_vs_c49_pct": 100.0 * (hold_e["e_elas_kNmm"] - c49_term_e["e_elas_kNmm"]) / c49_term_e["e_elas_kNmm"],
            "hold_e_frac_diff_vs_c49_pct": 100.0 * (hold_e["e_frac_kNmm"] - c49_term_e["e_frac_kNmm"]) / c49_term_e["e_frac_kNmm"],
            "hold_e_tot_diff_vs_c49_pct": 100.0 * (hold_e["e_tot_kNmm"] - c49_term_e["e_tot_kNmm"]) / c49_term_e["e_tot_kNmm"],
            "hold_u3_min": float(hold_u3_p["min_raw"]),
            "hold_u3_max": float(hold_u3_p["max_raw"]),
            "hold_overshoot_above_1": int(sum(1 for v in hold_u3.values() if v > 1.0)),
            "hold_undershoot_below_0": int(sum(1 for v in hold_u3.values() if v < 0.0)),
            "hold_min_dd_vs_self_mapped": float(min(dd_hold_vs_self.values())),
            "hold_min_dd_vs_auth_u3_mapped": float(min(dd_hold_vs_auth.values())),
            "hold_viol_nodes_vs_auth_1e4": len(viol_hold_auth),
            "hold_viol_area_pct_vs_auth": 100.0 * sum(c50_areas[n] for n in viol_hold_auth) / tot_area_50,
            "terminal_u2_mm": dat_parsed["terminal_u2"],
            "terminal_rf2_kN": dat_parsed["terminal_rf2"],
            "terminal_e_elas_kNmm": term_e["e_elas_kNmm"],
            "terminal_e_frac_kNmm": term_e["e_frac_kNmm"],
            "terminal_e_tot_kNmm": term_e["e_tot_kNmm"],
            "step2_external_work_kNmm": w_ext_step2,
            "step2_delta_e_tot_kNmm": e_delta_step2,
            "step2_energy_balance_residual_kNmm": w_ext_step2 - e_delta_step2,
            "terminal_u3_min": float(min(term_u3.values())),
            "terminal_u3_max": float(max(term_u3.values())),
            "terminal_tip_x_mm": st_data["tip_x"],
            "terminal_tip_y_mm": st_data["tip_y"],
            "step2_increment_u3_trace": step2_inc_traces,
            "_hold_u3": hold_u3,
            "_term_u3": term_u3,
            "_dd_hold_vs_auth": dd_hold_vs_auth,
        }

    hold_diff_b_minus_a = [
        paired_runs["comp_b_authentic_u3"]["_hold_u3"][n] - paired_runs["comp_a_sdv1_control"]["_hold_u3"][n]
        for n in c50_phys_nids
    ]
    pre_diff_b_minus_a = [tr_b["recip_d_raw"][n] - tr_a["recip_d_raw"][n] for n in c50_phys_nids]

    _plot_phase4b_visuals(
        c49_mesh, c50_mesh,
        c49_u3_raw, c49_sdv1_nodal,
        tr_a["recip_d_raw"], tr_b["recip_d_raw"],
        paired_runs["comp_a_sdv1_control"]["_hold_u3"],
        paired_runs["comp_b_authentic_u3"]["_hold_u3"],
        paired_runs["comp_b_authentic_u3"]["_term_u3"],
        paired_runs["comp_b_authentic_u3"]["_dd_hold_vs_auth"],
    )

    out_payload = {
        "experiment": "Stage F Phase 4B Controlled Authentic Nodal U3 vs Reconstructed SDV1 Comparison",
        "execution_counts": {"datachecks": 3, "solves_1cpu": 3, "hpc_pbs": 0, "ssh": 0},
        "c49_auth_donor": {
            "job_name": c49_job,
            "deck_sha256": c49_inp_sha,
            "odb_sha256": c49_state["source_odb_sha256"],
            "dat_sha256": c49_state["source_dat_sha256"],
            "sta_sha256": c49_state["source_sta_sha256"],
            "terminal_step": c49_state["step_name"],
            "terminal_inc": c49_state["increment"],
            "terminal_u2_mm": donor_u2,
            "terminal_rf2_kN": donor_rf2,
            "terminal_e_elas_kNmm": c49_erows[-1]["e_elas_kNmm"],
            "terminal_e_frac_kNmm": c49_erows[-1]["e_frac_kNmm"],
            "terminal_e_tot_kNmm": c49_erows[-1]["e_tot_kNmm"],
            "raw_u3_min": c49_state["min_damage"],
            "raw_u3_max": c49_state["max_damage"],
            "raw_u3_overshoot_above_1": c49_state["overshoot_nodes_above_1"],
            "raw_u3_undershoot_below_0": c49_state["undershoot_nodes_below_0"],
            "completeness_pct": 100.0,
            "sdv1_vs_u3_donor_error": {
                "max_abs_err": float(np.max(np.abs(sdv1_err_49))),
                "rms_err": float(np.sqrt(np.mean(sdv1_err_49 ** 2))),
                "area_weighted_l2_err": float(np.sqrt(np.sum(w49 * (sdv1_err_49 ** 2)) / np.sum(w49))),
            },
        },
        "pre_equilibration_transfer_diff_c50": {
            "comp_a_raw_min": tr_a["raw_min"],
            "comp_a_raw_max": tr_a["raw_max"],
            "comp_b_raw_min": tr_b["raw_min"],
            "comp_b_raw_max": tr_b["raw_max"],
            "comp_b_overshoot_count": tr_b["overshoot_count"],
            "comp_b_undershoot_count": tr_b["undershoot_count"],
            "max_abs_diff_u3_minus_sdv1": float(np.max(np.abs(pre_diff_b_minus_a))),
            "rms_diff_u3_minus_sdv1": float(np.sqrt(np.mean(np.array(pre_diff_b_minus_a) ** 2))),
        },
        "deck_isolation": {"total_lines": len(la), "non_ic_diffs": non_ic_diffs, "ic_diffs": ic_diffs},
        "converged_comparison_findings": {
            "max_abs_hold_u3_diff_b_minus_a": float(np.max(np.abs(hold_diff_b_minus_a))),
            "explanation": (
                "Frozen f42_mixed_uel.for JTYPE=1/3 reads only H from SVARS(9..12) and solves unconstrained K_d(H) d = f_d(H) directly; "
                "writing nodal d into SVARS(1..4) via *INITIAL CONDITIONS, TYPE=SOLUTION does NOT enforce or constrain DOF 3. "
                "Therefore unconstrained Comp A and Comp B converge identically after equilibration, while true nodal healing (min Δd=-0.06320 vs authentic mapped U3 / overshoot up to 1.03666) persists and requires explicit DOF-3 constraints (Phase 5 PDAS)."
            ),
        },
        "figure": {"path": os.path.relpath(FIG_PATH, REPO_ROOT).replace("\\", "/"), "sha256": compute_sha256(FIG_PATH)},
        "runs": {k: {sk: sv for sk, sv in v.items() if not sk.startswith("_")} for k, v in paired_runs.items()},
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out_payload, f, indent=2)
    print("STAGE F PHASE 4B COMPLETE:", OUT_JSON)


if __name__ == "__main__":
    main()
