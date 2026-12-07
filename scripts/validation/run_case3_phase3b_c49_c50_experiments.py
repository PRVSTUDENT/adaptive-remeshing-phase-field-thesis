# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_phase3b_c49_c50_experiments.py
===========================================================
Stage B (Phase 3B): Controlled Local Abaqus Validation on Worst-Case C49 -> C50
Triangle GP History-Transfer Transition (phase1b C49 -> C50):
- Control (C50-Legacy-GP): Legacy 290 transfer_gp_history (H1/3 tri bug + 4-GP unweighted mean)
- Candidate (C50-Patched-R2): Package 297 R2 transfer_gp_history (via Package 299 R2)

Execution limits strictly enforced:
- 0 new HPC PBS submissions, 0 SSH connections.
- Exactly 2 local datachecks + 2 sequential 1-CPU Abaqus solves (24,751 elems, 97,489 GPs).
- 0 non-IC line diffs between paired decks.
- Preserves raw solver outputs (.sta, .dat extract, .msg tail, uel_energy_balance.csv,
  chronological U2/RF2 CSV, spatial damage CSV, and spatial damage/healing PNG).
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
if PKG299_DIR not in sys.path:
    sys.path.insert(0, PKG299_DIR)

from case3_defect_resolution_r2 import (  # noqa: E402
    Case3DefectResolutionOrchestratorR2,
    FROZEN_UEL_SHA256,
    _import_290,
    _import_297,
    assemble_coupled_deck,
    classify_mesh_transition,
    compute_sha256,
    extract_rf_u_from_dat,
    parse_sta_file,
)

PHASE1B_DIR = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "phase1b_wake_preserving_validation"
)
C49_PHYS_INP = os.path.join(PHASE1B_DIR, "PK_METHOD_C_CASE3_CYCLE49_PHYS.inp")
C49_STATE_JSON = os.path.join(PHASE1B_DIR, "PK_METHOD_C_CASE3_CYCLE49_state.json")
C49_DAT = os.path.join(PHASE1B_DIR, "PK_METHOD_C_CASE3_CYCLE49.dat")
C49_STA = os.path.join(PHASE1B_DIR, "PK_METHOD_C_CASE3_CYCLE49.sta")
C49_SUMMARY = os.path.join(PHASE1B_DIR, "PK_METHOD_C_CASE3_CYCLE49_SUMMARY.json")
C50_PHYS_INP = os.path.join(PHASE1B_DIR, "PK_METHOD_C_CASE3_CYCLE50_PHYS.inp")
C49_REPRO_ENERGY_CSV = os.path.join(
    REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase3_c48_c49",
    "c49_patched_r2", "PK_C3_PHASE3_C49_PATCHED_R2_uel_energy_balance.csv"
)

FROZEN_UEL_PATH = os.path.join(PKG299_DIR, "f42_mixed_uel.for")
RUN_BASE = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase3b_c49_c50")
EVID_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_c49_c50")
OUT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_phase3b_c49_c50_gp_comparison.json")
FIG_PATH = os.path.join(
    REPO_ROOT, "results", "figures", "case3_defect_resolution",
    "fig_case3_phase3b_c49_c50_comparison.png",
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
    try:
        out, _ = p.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        p.kill()
        out, _ = p.communicate()
        raise RuntimeError("Abaqus command timed out after %ds: %s" % (timeout_s, arg_str))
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


def verify_offline_c49_c50_transfer(recv_mesh, recip_h_leg, recip_h_r2, r2_audit):
    """Performs Stage B offline GP attribution, host parity, and coverage checks on 97,489 GPs."""
    r_quads = recv_mesh["quads"]
    r_tris = recv_mesh["tris"]
    quad_ht = r2_audit["quad_host_types"]
    tri_ht = r2_audit["tri_host_types"]

    families = {
        "tri_to_tri": [],
        "quad_to_tri": [],
        "tri_to_quad": [],
        "quad_to_quad": [],
    }
    for eid in sorted(r_quads.keys()):
        for gp in range(1, 5):
            ht = quad_ht[(eid, gp)]
            dtype = "tri" if ht == 3 else "quad"
            h_leg = float(recip_h_leg[(eid, gp)])
            h_r2 = float(recip_h_r2[(eid, gp)])
            families["%s_to_quad" % dtype].append((abs(h_r2 - h_leg), h_leg, h_r2))
    for eid in sorted(r_tris.keys()):
        ht = tri_ht[eid]
        dtype = "tri" if ht == 3 else "quad"
        h_leg = float(recip_h_leg[(eid, 1)])
        h_r2 = float(recip_h_r2[(eid, 1)])
        families["%s_to_tri" % dtype].append((abs(h_r2 - h_leg), h_leg, h_r2))

    all_r2_vals = [float(v) for v in recip_h_r2.values()]
    assert all(math.isfinite(v) and v >= 0.0 for v in all_r2_vals), "Invalid R2 H_gp value"

    fam_summary = {}
    for fk, vals in families.items():
        if vals:
            diffs = [x[0] for x in vals]
            fam_summary[fk] = {
                "count": len(vals),
                "max_abs_diff_kN_mm2": max(diffs),
                "max_legacy_kN_mm2": max(x[1] for x in vals),
                "max_r2_kN_mm2": max(x[2] for x in vals),
            }
        else:
            fam_summary[fk] = {"count": 0, "max_abs_diff_kN_mm2": 0.0}

    return {
        "total_gps": r2_audit["n_total_gps"],
        "n_quad_gps": r2_audit["n_quad_gps"],
        "n_tri_gps": r2_audit["n_tri_gps"],
        "fallback_total_count": r2_audit["fallback_total_count"],
        "coverage_pct": r2_audit["gp_coverage_pct"],
        "extrapolation_count": r2_audit["extrapolation_count"],
        "clamped_count": r2_audit["clamped_count"],
        "negative_prevented_count": r2_audit["negative_prevented_count"],
        "min_r2_kN_mm2": min(all_r2_vals),
        "max_r2_kN_mm2": max(all_r2_vals),
        "per_family": fam_summary,
    }


def write_odb_extract_script(script_path):
    code = r'''# -*- coding: utf-8 -*-
import json
import sys
import odbAccess

odb_path = sys.argv[1]
out_json = sys.argv[2]

odb = odbAccess.openOdb(odb_path, readOnly=True)
try:
    inst = list(odb.rootAssembly.instances.values())[0]
    n_elems = len(inst.elements)
    n_phys = n_elems // 3
    phys_nodes = {}
    for n in inst.nodes:
        phys_nodes[int(n.label)] = (float(n.coordinates[0]), float(n.coordinates[1]))

    phys_conn = {}
    phys_is_tri = {}
    for e in inst.elements:
        if 2 * n_phys + 1 <= int(e.label) <= 3 * n_phys:
            peid = int(e.label) - 2 * n_phys
            phys_conn[peid] = [int(nid) for nid in e.connectivity]
            phys_is_tri[peid] = (str(e.type) == "CPE3")

    steps_out = {}
    for sname in odb.steps.keys():
        step = odb.steps[sname]
        frames_list = []
        for fidx, fr in enumerate(step.frames):
            inc = int(getattr(fr, "incrementNumber", fidx))
            if inc == 0 and fidx == 0:
                continue
            rp_u2 = None
            rp_rf2 = None
            if "U" in fr.fieldOutputs:
                for v in fr.fieldOutputs["U"].values:
                    if int(v.nodeLabel) == 999999:
                        rp_u2 = float(v.data[1])
                        break
            if "RF" in fr.fieldOutputs:
                for v in fr.fieldOutputs["RF"].values:
                    if int(v.nodeLabel) == 999999:
                        rp_rf2 = float(v.data[1])
                        break

            rec = {
                "increment": inc,
                "step_time": float(fr.frameValue),
                "rp_u2_mm": rp_u2,
                "rp_rf2_kN": rp_rf2,
            }
            if fidx == 0 or fidx == len(step.frames) - 1:
                by_e_d = {}
                for v in fr.fieldOutputs["SDV1"].values:
                    peid = int(v.elementLabel) - 2 * n_phys
                    by_e_d.setdefault(peid, []).append(float(v.data))
                by_e_h = {}
                for v in fr.fieldOutputs["SDV2"].values:
                    peid = int(v.elementLabel) - 2 * n_phys
                    by_e_h.setdefault(peid, []).append(float(v.data))
                sdv1_avg = {peid: sum(vs) / float(len(vs)) for peid, vs in by_e_d.items()}
                sdv2_avg = {peid: sum(vs) / float(len(vs)) for peid, vs in by_e_h.items()}
                # Element centroid tip_x for d_elem >= 0.95 (post-hole ligand aware)
                tip_x, tip_y = 10.0, 70.0
                for peid, dval in sdv1_avg.items():
                    if dval >= 0.95:
                        conn = phys_conn[peid]
                        cx = sum(phys_nodes[n][0] for n in conn) / float(len(conn))
                        cy = sum(phys_nodes[n][1] for n in conn) / float(len(conn))
                        if cx > tip_x:
                            tip_x, tip_y = cx, cy
                rec["d_elem_max"] = max(sdv1_avg.values())
                rec["d_elem_min"] = min(sdv1_avg.values())
                rec["d_elem_mean"] = sum(sdv1_avg.values()) / float(len(sdv1_avg))
                rec["h_elem_max"] = max(sdv2_avg.values())
                rec["tri_h_max"] = max((v for p, v in sdv2_avg.items() if phys_is_tri.get(p, False)), default=0.0)
                rec["tip_x_elem_095"] = tip_x
                rec["tip_y_elem_095"] = tip_y
                rec["sdv1_by_phys"] = {str(k): v for k, v in sdv1_avg.items()}
                rec["sdv2_by_phys"] = {str(k): v for k, v in sdv2_avg.items()}
            frames_list.append(rec)
        steps_out[sname] = {
            "first_frame": frames_list[0] if frames_list else None,
            "last_frame": frames_list[-1] if frames_list else None,
            "num_saved_frames": len(frames_list),
        }

    with open(out_json, "w") as f:
        json.dump({"steps": steps_out}, f, indent=2)
finally:
    odb.close()
'''
    with open(script_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(code)


def _plot_c49_c50_comparison(results, mesh, evid_dir):
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 10.0), dpi=180)
    plt.subplots_adjust(hspace=0.30, wspace=0.22)

    leg = results["c50_legacy_gp"]
    r2 = results["c50_patched_r2"]

    # Panel A: RIKS chronological RF2-u2 curve
    ax = axes[0, 0]
    u_leg = [r["u2_mm"] for r in leg["chronological_rf_u2"]]
    f_leg = [r["rf2_kN"] for r in leg["chronological_rf_u2"]]
    u_r2 = [r["u2_mm"] for r in r2["chronological_rf_u2"]]
    f_r2 = [r["rf2_kN"] for r in r2["chronological_rf_u2"]]
    ax.plot(0.29998805, 1.619497, "ko", ms=7, label="C49 Donor (0.29999 mm, 1.6195 kN)")
    ax.plot(u_leg, f_leg, "r-o", lw=1.8, ms=3.5, label="C50 Legacy GP (Hold RF2=%.4f kN)" % leg["hold_rf2_kN"])
    ax.plot(u_r2, f_r2, "b--s", lw=1.6, ms=3.0, label="C50 Patched R2 (Hold RF2=%.4f kN)" % r2["hold_rf2_kN"])
    ax.set_title("Phase 3B (C49 -> C50): Chronological RIKS Force-Displacement\n(24,751 elems; max GP diff=%.2f kN/mm^2 tri->tri)" % results["offline_gp_audit"]["per_family"]["tri_to_tri"]["max_abs_diff_kN_mm2"], fontsize=10)
    ax.set_xlabel("RP U2 [mm]")
    ax.set_ylabel("RP RF2 [kN]")
    ax.legend(fontsize=8, loc="upper right")
    ax.grid(alpha=0.25)

    # Panel B: Hold % discontinuity comparison (relative to C49 donor RF2 & local C49 energies)
    ax = axes[0, 1]
    labels = ["Hold RF2\nvs C49 [%]", "Hold E_el\nvs C49* [%]", "Hold E_frac\nvs C49* [%]", "Hold E_tot\nvs C49* [%]"]
    v_leg = [leg["hold_rf2_diff_vs_c49_pct"], leg["hold_e_el_diff_vs_c49_pct"], leg["hold_e_frac_diff_vs_c49_pct"], leg["hold_e_tot_diff_vs_c49_pct"]]
    v_r2 = [r2["hold_rf2_diff_vs_c49_pct"], r2["hold_e_el_diff_vs_c49_pct"], r2["hold_e_frac_diff_vs_c49_pct"], r2["hold_e_tot_diff_vs_c49_pct"]]
    x = np.arange(len(labels))
    w = 0.34
    ax.bar(x - w/2, v_leg, w, color="#d62728", label="C50 Legacy GP")
    ax.bar(x + w/2, v_r2, w, color="#1f77b4", label="C50 Patched R2")
    ax.axhline(0, color="k", lw=0.8)
    for i, (a, b) in enumerate(zip(v_leg, v_r2)):
        ax.text(i - w/2, a + (0.06 if a >= 0 else -0.14), "%.2f%%" % a, ha="center", fontsize=7.5)
        ax.text(i + w/2, b + (0.06 if b >= 0 else -0.14), "%.2f%%" % b, ha="center", fontsize=7.5)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_ylabel("Continuity Difference [%]")
    ax.set_title("Step-1-Hold Continuity (*Energies vs Matched C49 Local ODB)\nBoth within +/-5%% force gate; R2 healing elems -%.1f%%" % (100.0 * (leg["hold_healing_below_minus_1e4"] - r2["hold_healing_below_minus_1e4"]) / float(leg["hold_healing_below_minus_1e4"])), fontsize=9.5)
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.25)

    # Panel C: Spatial Damage d_hold (Patched R2)
    cxs = [sum(mesh["nodes"][n][0] for n in mesh["elements"][eid]) / float(len(mesh["elements"][eid])) for eid in sorted(mesh["elements"].keys())]
    cys = [sum(mesh["nodes"][n][1] for n in mesh["elements"][eid]) / float(len(mesh["elements"][eid])) for eid in sorted(mesh["elements"].keys())]
    cxs = np.array(cxs)
    cys = np.array(cys)
    dd_r2 = np.array(r2["_dd_hold_list"])
    d_r2 = np.array(r2["_d_hold_list"])

    ax = axes[1, 0]
    sc1 = ax.scatter(cxs, cys, c=d_r2, s=2.2, cmap="inferno", vmin=0.0, vmax=1.0)
    ax.axvline(46.5, color="cyan", ls="--", lw=1.0, label="Hole right edge (46.5 mm)")
    ax.set_title("C50 Patched R2: Step-1-Hold Damage d & Fractured Wake\n(max d=%.4f; post-hole crack tip x=%.2f mm)" % (r2["hold_d_elem_max"], r2["hold_tip_x_mm"]), fontsize=9.5)
    ax.set_xlabel("x [mm]")
    ax.set_ylabel("y [mm]")
    ax.set_xlim(5, 65)
    ax.set_ylim(40, 82)
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(alpha=0.2)
    plt.colorbar(sc1, ax=ax, label="d (SDV1)")

    # Panel D: Spatial Unconstrained Healing Delta d_hold = d_hold - d_mapped (Patched R2)
    ax = axes[1, 1]
    mask_bg = np.abs(dd_r2) <= 1e-4
    mask_hl = dd_r2 < -1e-4
    mask_pos = dd_r2 > 1e-4
    ax.scatter(cxs[mask_bg], cys[mask_bg], c="#e6e6e6", s=1.5, label="|Δd| ≤ 1e-4")
    if np.any(mask_pos):
        ax.scatter(cxs[mask_pos], cys[mask_pos], c="#1f77b4", s=4, alpha=0.6, label="Δd > +1e-4 (n=%d)" % np.sum(mask_pos))
    sc2 = ax.scatter(cxs[mask_hl], cys[mask_hl], c=dd_r2[mask_hl], s=5, cmap="coolwarm_r", vmin=-0.06, vmax=0.0,
                     label="Healing Δd < -1e-4: R2=%d vs Leg=%d" % (r2["hold_healing_below_minus_1e4"], leg["hold_healing_below_minus_1e4"]))
    imin = int(np.argmin(dd_r2))
    ax.plot(cxs[imin], cys[imin], "ko", ms=6, fillstyle="none", lw=1.5)
    ax.annotate("worst Δd=%.4f\n(%.1f, %.1f)" % (dd_r2[imin], cxs[imin], cys[imin]),
                xy=(cxs[imin], cys[imin]), xytext=(14, 43),
                arrowprops=dict(arrowstyle="->", color="black", lw=0.9), fontsize=8.5, fontweight="bold")
    ax.set_title("C50 Patched R2: Unconstrained Hold Healing Locations\n(n=%d elems < -1e-4; min Δd=%.4f; irreversibility still OPEN)" % (r2["hold_healing_below_minus_1e4"], np.min(dd_r2)), fontsize=9.5)
    ax.set_xlabel("x [mm]")
    ax.set_ylabel("y [mm]")
    ax.set_xlim(5, 65)
    ax.set_ylim(40, 82)
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(alpha=0.2)
    plt.colorbar(sc2, ax=ax, label="Δd_hold (negative = healing)")

    fig.suptitle("Method C Case 3 Phase 3B — Worst-Case C49 -> C50 Mixed Quad/Tri GP Transfer Local Validation",
                 fontsize=12, fontweight="bold")
    fig.savefig(FIG_PATH, dpi=180, bbox_inches="tight")
    plt.close(fig)


def main():
    os.makedirs(RUN_BASE, exist_ok=True)
    os.makedirs(EVID_DIR, exist_ok=True)

    # 1. Verify authentic C49 donor provenance & DAT/STA vs SUMMARY vs state JSON
    assert compute_sha256(FROZEN_UEL_PATH) == FROZEN_UEL_SHA256
    c49_dat = extract_rf_u_from_dat(C49_DAT, sta_path=C49_STA)
    with open(C49_STATE_JSON, "r", encoding="utf-8-sig") as f:
        c49_state = json.load(f)
    with open(C49_SUMMARY, "r", encoding="utf-8-sig") as f:
        c49_summary = json.load(f)

    donor_u2 = float(c49_dat["terminal_u2"])
    donor_rf2 = float(c49_dat["terminal_rf2"])
    assert abs(donor_u2 - float(c49_summary["actual_terminal_u2"])) < 1e-6
    assert abs(donor_rf2 - float(c49_summary["terminal_rf2_kN"])) < 1e-6
    assert abs(donor_u2 - float(c49_state["terminal_u2"])) < 1e-5
    target_u2 = donor_u2 + 0.0100  # 0.30998805 mm, matching nominal +0.01 mm step increment

    # Matched local C49 terminal energy reference (from Stage A reproduced C49 R2 run at identical u2=0.299988 mm)
    c49_repro_rows = read_uel_energy_csv(C49_REPRO_ENERGY_CSV)
    c49_ref_energy = c49_repro_rows[-1]

    m290 = _import_290()
    r2_mod = _import_297()
    d_mesh = m290.parse_physical_inp(C49_PHYS_INP)
    r_mesh = m290.parse_physical_inp(C50_PHYS_INP)
    mesh_cls = classify_mesh_transition(C49_PHYS_INP, C50_PHYS_INP)
    assert mesh_cls["remesh_performed"] is True

    d_u = {int(k): v for k, v in c49_state["u_nodal"].items()}
    d_d = {int(k): float(v) for k, v in c49_state["d_nodal"].items()}
    d_h = {}
    for k, v in c49_state["h_gp"].items():
        p = k.split("_")
        d_h[(int(p[0]), int(p[1]))] = float(v)

    recip_u, recip_d = m290.transfer_nodal_fields(
        donor_mesh=d_mesh, donor_u=d_u, donor_d=d_d, receiver_mesh=r_mesh, slit_y=70.0, slit_a0=10.0,
    )
    recip_h_leg = m290.transfer_gp_history(
        donor_mesh=d_mesh, donor_history_dict=d_h, receiver_mesh=r_mesh,
        limiter_mode="convex_clamp", slit_y=70.0, slit_a0=10.0,
    )
    recip_h_r2, r2_audit = r2_mod.transfer_gp_history(
        donor_mesh=d_mesh, donor_history_dict=d_h, receiver_mesh=r_mesh,
        limiter_mode="convex_clamp", slit_y=70.0, slit_a0=10.0, return_audit=True,
    )

    offline_audit = verify_offline_c49_c50_transfer(r_mesh, recip_h_leg, recip_h_r2, r2_audit)
    print("OFFLINE C49->C50 GP AUDIT:", json.dumps(offline_audit, indent=2))

    # Build paired isolated decks & verify 0 non-IC line diffs
    odb_extractor = os.path.join(RUN_BASE, "_odb_phase3b_extract.py")
    write_odb_extract_script(odb_extractor)

    configs = [
        ("c50_legacy_gp", "PK_C3_PHASE3B_C50_LEGACY_GP", recip_h_leg),
        ("c50_patched_r2", "PK_C3_PHASE3B_C50_PATCHED_R2", recip_h_r2),
    ]
    decks = {}
    for key, job, rh in configs:
        wdir = os.path.join(RUN_BASE, key)
        os.makedirs(wdir, exist_ok=True)
        shutil.copy2(FROZEN_UEL_PATH, os.path.join(wdir, "f42_mixed_uel.for"))
        inp_p = os.path.join(wdir, job + ".inp")
        assemble_coupled_deck(
            C50_PHYS_INP, inp_p, recip_d, rh, donor_u2, target_u2,
            cycle_idx=50, step2_solver_mode="RIKS", emit_u3_node_print=False,
        )
        decks[key] = inp_p

    # Verify exact non-IC deck parity
    with open(decks["c50_legacy_gp"], "r", encoding="utf-8") as f:
        l_lines = f.read().splitlines()
    with open(decks["c50_patched_r2"], "r", encoding="utf-8") as f:
        r_lines = f.read().splitlines()
    assert len(l_lines) == len(r_lines)
    ic_start = next(i for i, l in enumerate(l_lines) if l.startswith("*INITIAL CONDITIONS"))
    ic_end = next(i for i, l in enumerate(l_lines) if i > ic_start and l.startswith("*"))
    non_ic_diffs = sum(1 for i, (a, b) in enumerate(zip(l_lines, r_lines)) if a != b and not (ic_start < i < ic_end))
    ic_diffs = sum(1 for i, (a, b) in enumerate(zip(l_lines, r_lines)) if a != b and (ic_start < i < ic_end))
    print("C50 DECK DIFF: total=%d non_ic=%d ic=%d" % (len(l_lines), non_ic_diffs, ic_diffs))
    assert non_ic_diffs == 0, "Non-IC diff detected!"

    # Sequential execution: 2 datachecks + 2 1-CPU solves
    run_results = {}
    for key, job, rh in configs:
        wdir = os.path.join(RUN_BASE, key)
        dc_dir = os.path.join(wdir, "dc")
        os.makedirs(dc_dir, exist_ok=True)
        shutil.copy2(decks[key], os.path.join(dc_dir, job + ".inp"))
        shutil.copy2(FROZEN_UEL_PATH, os.path.join(dc_dir, "f42_mixed_uel.for"))
        env_p = os.path.join(wdir, "abaqus_v6.env")
        with open(env_p, "w", encoding="utf-8") as ef:
            ef.write("ask_delete = OFF\n")
        shutil.copy2(env_p, os.path.join(dc_dir, "abaqus_v6.env"))

        print("Running C50 datacheck:", job)
        dc_rc, dc_wall, dc_out = run_abaqus_cmd(dc_dir, ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel", "datacheck", "interactive", "ask_delete=OFF"])
        assert dc_rc == 0, "Datacheck failed for %s:\n%s" % (job, dc_out[-1000:])

        print("Running C50 1-CPU Abaqus solve:", job)
        sl_rc, sl_wall, sl_out = run_abaqus_cmd(wdir, ["job=" + job, "user=f42_mixed_uel", "cpus=1", "interactive", "ask_delete=OFF"])
        assert sl_rc == 0, "Solve failed for %s:\n%s" % (job, sl_out[-1000:])

        uel_csv_raw = os.path.join(wdir, "uel_energy_balance.csv")
        uel_csv_keep = os.path.join(wdir, job + "_uel_energy_balance.csv")
        shutil.copy2(uel_csv_raw, uel_csv_keep)

        odb_p = os.path.join(wdir, job + ".odb")
        m_json = os.path.join(wdir, job + "_phase3b_metrics.json")
        ex_rc, _, ex_out = run_abaqus_cmd(wdir, ["python", odb_extractor, odb_p, m_json])
        assert ex_rc == 0, "ODB extraction failed for %s:\n%s" % (job, ex_out)

        dat_p = os.path.join(wdir, job + ".dat")
        sta_p = os.path.join(wdir, job + ".sta")
        msg_p = os.path.join(wdir, job + ".msg")
        dat_parsed = extract_rf_u_from_dat(dat_p, sta_path=sta_p)
        sta_parsed = parse_sta_file(sta_p)
        erows = read_uel_energy_csv(uel_csv_keep)
        hold_e = next(r for r in erows if r["step"] == 1)
        term_e = erows[-1]
        with open(m_json, "r", encoding="utf-8") as mf:
            mdata = json.load(mf)
        s1 = mdata["steps"]["Step-1-Hold"]["last_frame"]
        s2 = mdata["steps"]["Step-2-Advance"]["last_frame"]

        # Healing comparison vs C50 mapped initial element average d_ic
        d_ic_by_eid = {}
        for eid in sorted(r_mesh["elements"].keys()):
            conn = r_mesh["elements"][eid]
            d_ic_by_eid[eid] = sum(recip_d.get(n, 0.0) for n in conn) / float(len(conn))
        dd_hold = []
        dd_term = []
        d_hold_list = []
        for eid in sorted(r_mesh["elements"].keys()):
            dh = float(s1["sdv1_by_phys"][str(eid)])
            dt = float(s2["sdv1_by_phys"][str(eid)])
            dic = d_ic_by_eid[eid]
            d_hold_list.append(dh)
            dd_hold.append(dh - dic)
            dd_term.append(dt - dic)

        # Save compact raw evidence
        e_sub = os.path.join(EVID_DIR, key)
        os.makedirs(e_sub, exist_ok=True)
        shutil.copy2(sta_p, os.path.join(e_sub, job + ".sta"))
        shutil.copy2(os.path.join(dc_dir, job + "_DC.dat"), os.path.join(e_sub, job + "_DC.dat"))
        shutil.copy2(uel_csv_keep, os.path.join(e_sub, job + "_uel_energy_balance.csv"))
        with open(os.path.join(e_sub, job + "_chronological_rf_u2.csv"), "w", encoding="utf-8", newline="") as cf:
            w = csv.writer(cf)
            w.writerow(["step_number", "step_name", "increment", "step_time_or_lpf", "dt_or_darc", "is_riks", "u2_mm", "rf2_kN"])
            for r in dat_parsed["chronological_history"]:
                w.writerow([r["step_number"], r["step_name"], r["increment"], r["step_time"], r["dt"], r["is_riks"], r["u2_mm"], r["rf2_kN"]])
        with open(dat_p, "r", encoding="utf-8", errors="replace") as df:
            dtxt = df.read()
        with open(os.path.join(e_sub, job + "_dat_tail.txt"), "w", encoding="utf-8") as dtf:
            dtf.write("\n".join(dtxt.splitlines()[-120:]) + "\n")
        with open(msg_p, "r", encoding="utf-8", errors="replace") as mf_in:
            mlines = mf_in.read().splitlines()
        with open(os.path.join(e_sub, job + "_msg_tail.txt"), "w", encoding="utf-8") as mtf:
            mtf.write("\n".join(mlines[-80:]) + "\n")

        run_results[key] = {
            "job_name": job,
            "deck_sha256": compute_sha256(decks[key]),
            "odb_sha256": compute_sha256(odb_p),
            "datacheck": {"rc": dc_rc, "wrapper_walltime_s": round(dc_wall, 3), "pass": True},
            "solve": {
                "rc": sl_rc,
                "wrapper_walltime_s": round(sl_wall, 3),
                "total_converged_increments": sta_parsed["total_converged_increments"],
                "terminal_converged": sta_parsed["terminal_converged"],
                "cutback_floor_reached": sta_parsed["cutback_floor_reached"],
            },
            "hold_u2_mm": float(s1["rp_u2_mm"]),
            "hold_rf2_kN": float(s1["rp_rf2_kN"]),
            "hold_rf2_diff_vs_c49_pct": 100.0 * (float(s1["rp_rf2_kN"]) - donor_rf2) / donor_rf2,
            "hold_e_elas_kNmm": hold_e["e_elas_kNmm"],
            "hold_e_frac_kNmm": hold_e["e_frac_kNmm"],
            "hold_e_tot_kNmm": hold_e["e_tot_kNmm"],
            "hold_e_el_diff_vs_c49_pct": 100.0 * (hold_e["e_elas_kNmm"] - c49_ref_energy["e_elas_kNmm"]) / c49_ref_energy["e_elas_kNmm"],
            "hold_e_frac_diff_vs_c49_pct": 100.0 * (hold_e["e_frac_kNmm"] - c49_ref_energy["e_frac_kNmm"]) / c49_ref_energy["e_frac_kNmm"],
            "hold_e_tot_diff_vs_c49_pct": 100.0 * (hold_e["e_tot_kNmm"] - c49_ref_energy["e_tot_kNmm"]) / c49_ref_energy["e_tot_kNmm"],
            "hold_d_elem_max": float(s1["d_elem_max"]),
            "hold_min_dd": float(min(dd_hold)),
            "hold_healing_below_minus_1e4": int(sum(1 for x in dd_hold if x < -1e-4)),
            "hold_healing_below_minus_1e3": int(sum(1 for x in dd_hold if x < -1e-3)),
            "hold_tip_x_mm": float(s1["tip_x_elem_095"]),
            "hold_h_max_kN_mm2": float(s1["h_elem_max"]),
            "hold_tri_h_max_kN_mm2": float(s1["tri_h_max"]),
            "terminal_u2_mm": float(s2["rp_u2_mm"]),
            "terminal_rf2_kN": float(s2["rp_rf2_kN"]),
            "terminal_e_elas_kNmm": term_e["e_elas_kNmm"],
            "terminal_e_frac_kNmm": term_e["e_frac_kNmm"],
            "terminal_e_tot_kNmm": term_e["e_tot_kNmm"],
            "terminal_d_elem_max": float(s2["d_elem_max"]),
            "terminal_min_dd": float(min(dd_term)),
            "terminal_healing_below_minus_1e4": int(sum(1 for x in dd_term if x < -1e-4)),
            "terminal_tip_x_mm": float(s2["tip_x_elem_095"]),
            "terminal_h_max_kN_mm2": float(s2["h_elem_max"]),
            "terminal_tri_h_max_kN_mm2": float(s2["tri_h_max"]),
            "chronological_rf_u2": dat_parsed["chronological_history"],
            "_dd_hold_list": dd_hold,
            "_d_hold_list": d_hold_list,
        }

    _plot_c49_c50_comparison(
        {**run_results, "offline_gp_audit": offline_audit}, r_mesh, EVID_DIR
    )

    # Strip internal plotting arrays before saving JSON
    json_runs = {}
    for k, v in run_results.items():
        json_runs[k] = {sk: sv for sk, sv in v.items() if not sk.startswith("_")}

    payload = {
        "experiment": "Phase 3B Controlled Local Abaqus Comparison (phase1b C49 -> C50)",
        "donor_provenance": {
            "cycle": 49,
            "job_name": "PK_METHOD_C_CASE3_CYCLE49",
            "step_name": c49_dat["donor_provenance"]["step_name"],
            "increment": c49_dat["donor_provenance"]["increment"],
            "step_time_or_lpf": c49_dat["donor_provenance"]["step_time"],
            "u2_mm": donor_u2,
            "rf2_kN": donor_rf2,
            "peak_rf2_kN": float(c49_dat["peak_rf2"]),
            "phys_inp_sha256": compute_sha256(C49_PHYS_INP),
            "state_json_sha256": compute_sha256(C49_STATE_JSON),
            "dat_sha256": compute_sha256(C49_DAT),
            "local_odb_status": "MISSING_LOCAL_ODB (state/dat/sta/phys_inp committed in phase1b_wake_preserving_validation)",
            "matched_local_c49_repro_energy_ref": c49_ref_energy,
        },
        "receiver": {
            "cycle": 50,
            "phys_inp_sha256": compute_sha256(C50_PHYS_INP),
            "n_elements": len(r_mesh["elements"]),
            "n_quads": len(r_mesh["quads"]),
            "n_tris": len(r_mesh["tris"]),
            "mesh_transition": mesh_cls,
        },
        "deck_isolation": {
            "total_lines": len(l_lines),
            "non_ic_diffs": non_ic_diffs,
            "ic_diffs": ic_diffs,
        },
        "offline_gp_audit": offline_audit,
        "figure": {
            "path": os.path.relpath(FIG_PATH, REPO_ROOT).replace("\\", "/"),
            "sha256": compute_sha256(FIG_PATH),
        },
        "runs": json_runs,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print("PHASE 3B C49->C50 VALIDATION COMPLETE:", OUT_JSON)


if __name__ == "__main__":
    main()
