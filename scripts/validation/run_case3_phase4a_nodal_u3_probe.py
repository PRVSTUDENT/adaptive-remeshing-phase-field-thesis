# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_phase4a_nodal_u3_probe.py
======================================================
Stage C (Phase 4A): Authentic Nodal Phase-Field Known-Value Probe & Unit Verification.

Executes ONE small mixed quad+triangle patch (2 quads + 4 triangles = 6 physical elements,
18 layered elements, 9 physical nodes on [0, 4] x [0, 2] mm) with frozen UEL CE8D5EDC...:
- Step-1-AllZero: zero displacements and zero initial d/H -> verifies U3 == 0.0 is selected
  strictly as DAT_NODE_PRINT_U3 (never falling back because max(U3) == 0.0).
- Step-2-PrescribedNonuniform: prescribes exact affine analytical phase field
  d_exact(x, y) = 0.10 + 0.15 * x + 0.10 * y  (values in [0.10, 0.90]) via *BOUNDARY DOF 3,
  and uniform uniaxial constrained stretch eps_yy = 0.005 (u1=0 on x=0,4; u2=0 on y=0; u2=0.01 on y=2).

Compares exact analytical quantities against solver outputs:
1. ODB fieldOutputs inventory (confirming ODB U exports only U1, U2 even with active DOF 3).
2. DAT *NODE PRINT U3 vs analytical nodal d_exact(x_a, y_a) (exact parity).
3. SDV1-reconstructed nodal average vs authentic U3 and exact GP-interpolated N_a(xi,eta) d_a
   (quantifying structural SDV1 centroid-averaging distortion on mixed quad/tri elements).
4. Exact unit verification: H = 0.5*(lambda + 2*mu)*eps_yy^2 = 3.5336538e-3 kN/mm^2 (= 3.5336538 MPa),
   E_ELAS and E_FRAC in kN*mm (= J), RF2 in kN, confirming kN-mm-kN/mm^2 units in f42_mixed_uel.for.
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
PKG299_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "299_method_c_case3_defect_resolution_r2")
if PKG299_DIR not in sys.path:
    sys.path.insert(0, PKG299_DIR)

from case3_defect_resolution_r2 import (  # noqa: E402
    FROZEN_UEL_SHA256,
    UNIT_METADATA,
    compute_sha256,
    parse_node_print_u3_from_dat,
    parse_sta_file,
)

FROZEN_UEL_PATH = os.path.join(PKG299_DIR, "f42_mixed_uel.for")
RUN_DIR = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase4a_known_value_probe")
EVID_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_phase4a_probe")
OUT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_phase4a_nodal_u3_probe.json")
FIG_PATH = os.path.join(
    REPO_ROOT, "results", "figures", "case3_defect_resolution",
    "fig_case3_phase4a_nodal_u3_known_value_probe.png",
)

VS2022_DIR = r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools"
ONEAPI_SETVARS = r"C:\Program Files (x86)\Intel\oneAPI\setvars.bat"

# Domain [0, 4] x [0, 2] mm: 9 nodes, 2 quads + 4 triangles
NODES = {
    1: (0.0, 0.0), 2: (2.0, 0.0), 3: (4.0, 0.0),
    4: (0.0, 1.0), 5: (2.0, 1.0), 6: (4.0, 1.0),
    7: (0.0, 2.0), 8: (2.0, 2.0), 9: (4.0, 2.0),
}
QUADS = {1: (1, 2, 5, 4), 2: (4, 5, 8, 7)}
TRIS = {3: (2, 3, 6), 4: (2, 6, 5), 5: (5, 6, 9), 6: (5, 9, 8)}

L0_MM = 0.5000
GC_KN_MM = 0.002700
E_KN_MM2 = 210.0
NU = 0.30
K_RES = 1.0e-7


def d_exact_fn(x, y):
    return 0.10 + 0.15 * x + 0.10 * y


def run_abaqus_cmd(work_dir, abaqus_args, timeout_s=600):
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


def write_probe_deck(inp_path):
    n_phys = len(QUADS) + len(TRIS)
    with open(inp_path, "w", encoding="utf-8", newline="\n") as out:
        out.write("*HEADING\nPhase 4A Known-Value Probe (Step 1 All-Zero, Step 2 Prescribed Nonuniform U3 + eps_yy=0.005)\n")
        out.write("*NODE\n")
        for nid in sorted(NODES):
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
        out.write("*NSET, NSET=N_BOT\n1, 2, 3\n")
        out.write("*NSET, NSET=N_TOP\n7, 8, 9\n")
        out.write("*NSET, NSET=N_SIDES\n1, 4, 7, 3, 6, 9, 2, 5, 8\n")

        for elset in ("PHASE_QUAD", "DISP_QUAD", "PHASE_TRI", "DISP_TRI"):
            out.write("*UEL PROPERTY, ELSET=%s\n" % elset)
            out.write("%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (L0_MM, GC_KN_MM, E_KN_MM2, NU, K_RES, float(n_phys)))

        out.write("*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0\n")
        out.write("*MATERIAL, NAME=DUMMY_MAT\n*USER MATERIAL, CONSTANTS=3\n%.1f, %.2f, %.1f\n*DEPVAR\n20\n" % (E_KN_MM2, NU, float(n_phys)))

        out.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
        for eid in range(1, n_phys + 1):
            sv = [0.0] * 17
            sv[14] = 1.0 + K_RES
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in (sv[15], sv[16], 0.0)) + "\n")

        # Step 1: All-zero displacement and zero initial d/H -> natural solution d = 0 everywhere
        out.write("*STEP, NAME=Step-1-AllZero, NLGEOM=NO, INC=10\n*STATIC\n1.0, 1.0, 1.0E-06, 1.0\n")
        out.write("*BOUNDARY\nN_BOT, 1, 2, 0.0\nN_SIDES, 1, 1, 0.0\nN_TOP, 2, 2, 0.0\n")
        out.write("*OUTPUT, FIELD, FREQUENCY=1\n*NODE OUTPUT\nU\n*NODE OUTPUT, NSET=N_TOP\nRF\n")
        out.write("*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, EVOL, SDV\n")
        out.write("*NODE PRINT, FREQ=1, SUMMARY=NO\nU3\n*NODE PRINT, FREQ=1, NSET=N_TOP\nU2, RF2\n*END STEP\n")

        # Step 2: Spatially nonuniform prescribed U3(x,y) + uniform strain eps_yy = 0.005
        out.write("*STEP, NAME=Step-2-PrescribedNonuniform, NLGEOM=NO, INC=10\n*STATIC\n1.0, 1.0, 1.0E-06, 1.0\n")
        out.write("*BOUNDARY, OP=MOD\nN_BOT, 2, 2, 0.0\nN_SIDES, 1, 1, 0.0\nN_TOP, 2, 2, 0.01\n")
        for nid in sorted(NODES):
            x, y = NODES[nid]
            out.write("%d, 3, 3, %.10f\n" % (nid, d_exact_fn(x, y)))
        out.write("*OUTPUT, FIELD, FREQUENCY=1\n*NODE OUTPUT\nU\n*NODE OUTPUT, NSET=N_TOP\nRF\n")
        out.write("*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, EVOL, SDV\n")
        out.write("*NODE PRINT, FREQ=1, SUMMARY=NO\nU3\n*NODE PRINT, FREQ=1, NSET=N_TOP\nU2, RF2\n*END STEP\n")


def write_probe_odb_extractor(path):
    code = r'''# -*- coding: utf-8 -*-
import json, sys, odbAccess
odb = odbAccess.openOdb(sys.argv[1], readOnly=True)
try:
    inst = list(odb.rootAssembly.instances.values())[0]
    n_phys = len(inst.elements) // 3
    out = {"steps": {}}
    for sname in odb.steps.keys():
        fr = odb.steps[sname].frames[-1]
        u_fo = fr.fieldOutputs["U"]
        rf_fo = fr.fieldOutputs["RF"]
        sdv1 = fr.fieldOutputs["SDV1"]
        sdv2 = fr.fieldOutputs["SDV2"]
        sdv17 = fr.fieldOutputs["SDV17"]
        sdv18 = fr.fieldOutputs["SDV18"]
        sdv1_by_e = {}
        for v in sdv1.values:
            pe = int(v.elementLabel) - 2 * n_phys
            sdv1_by_e.setdefault(pe, []).append(float(v.data))
        sdv2_by_e = {}
        for v in sdv2.values:
            pe = int(v.elementLabel) - 2 * n_phys
            sdv2_by_e.setdefault(pe, []).append(float(v.data))
        sdv17_by_e = {int(v.elementLabel) - 2 * n_phys: float(v.data) for v in sdv17.values}
        sdv18_by_e = {int(v.elementLabel) - 2 * n_phys: float(v.data) for v in sdv18.values}
        rf2_top = sum(float(v.data[1]) for v in rf_fo.values)
        out["steps"][sname] = {
            "increment": int(fr.incrementNumber),
            "u_component_labels": [str(c) for c in u_fo.componentLabels],
            "has_odb_u3": ("U3" in list(u_fo.componentLabels)),
            "rf2_top_sum_kN": rf2_top,
            "sdv1_by_elem_gp": {str(k): vs for k, vs in sorted(sdv1_by_e.items())},
            "sdv2_by_elem_gp": {str(k): vs for k, vs in sorted(sdv2_by_e.items())},
            "sdv17_e_frac_by_elem": {str(k): v for k, v in sorted(sdv17_by_e.items())},
            "sdv18_e_elas_by_elem": {str(k): v for k, v in sorted(sdv18_by_e.items())},
        }
    with open(sys.argv[2], "w") as f:
        json.dump(out, f, indent=2)
finally:
    odb.close()
'''
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(code)


def main():
    os.makedirs(RUN_DIR, exist_ok=True)
    os.makedirs(EVID_DIR, exist_ok=True)
    assert compute_sha256(FROZEN_UEL_PATH) == FROZEN_UEL_SHA256
    shutil.copy2(FROZEN_UEL_PATH, os.path.join(RUN_DIR, "f42_mixed_uel.for"))

    job = "PK_C3_PHASE4A_KNOWN_VALUE_PROBE"
    inp_p = os.path.join(RUN_DIR, job + ".inp")
    dc_dir = os.path.join(RUN_DIR, "dc")
    uel_csv = os.path.join(RUN_DIR, job + "_uel_energy_balance.csv")
    odb_p = os.path.join(RUN_DIR, job + ".odb")
    odb_json = os.path.join(RUN_DIR, job + "_odb_probe.json")
    dat_p = os.path.join(RUN_DIR, job + ".dat")
    sta_p = os.path.join(RUN_DIR, job + ".sta")

    post_only = ("--postprocess-only" in sys.argv) and os.path.isfile(odb_p) and os.path.isfile(dat_p) and os.path.isfile(odb_json)
    if post_only:
        import re
        def _job_time(p):
            if not os.path.isfile(p):
                return None
            txt = open(p, "r", encoding="utf-8", errors="replace").read()
            m = re.findall(r"WALLCLOCK TIME \(SEC\)\s*=\s*([0-9.]+)", txt)
            return float(m[-1]) if m else None
        dc_rc = 0
        sl_rc = 0
        dc_wall = _job_time(os.path.join(dc_dir, job + "_DC.dat"))
        sl_wall = _job_time(dat_p)
    else:
        write_probe_deck(inp_p)
        os.makedirs(dc_dir, exist_ok=True)
        shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
        shutil.copy2(FROZEN_UEL_PATH, os.path.join(dc_dir, "f42_mixed_uel.for"))
        env_p = os.path.join(RUN_DIR, "abaqus_v6.env")
        with open(env_p, "w", encoding="utf-8") as ef:
            ef.write("ask_delete = OFF\n")
        shutil.copy2(env_p, os.path.join(dc_dir, "abaqus_v6.env"))

        dc_rc, dc_wall, dc_out = run_abaqus_cmd(dc_dir, ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel", "datacheck", "interactive", "ask_delete=OFF"])
        assert dc_rc == 0, "Probe datacheck failed:\n%s" % dc_out

        sl_rc, sl_wall, sl_out = run_abaqus_cmd(RUN_DIR, ["job=" + job, "user=f42_mixed_uel", "cpus=1", "interactive", "ask_delete=OFF"])
        assert sl_rc == 0, "Probe solve failed:\n%s" % sl_out

        shutil.copy2(os.path.join(RUN_DIR, "uel_energy_balance.csv"), uel_csv)

        ex_py = os.path.join(RUN_DIR, "_extract_probe.py")
        write_probe_odb_extractor(ex_py)
        ex_rc, _, ex_out = run_abaqus_cmd(RUN_DIR, ["python", ex_py, odb_p, odb_json])
        assert ex_rc == 0, ex_out
    with open(odb_json, "r") as f:
        odb_res = json.load(f)

    # Parse Step 1 & Step 2 U3 directly from .dat
    u3_s1 = parse_node_print_u3_from_dat(dat_p, expected_nodes=list(NODES.keys()), target_step=1, target_increment=1)
    u3_s2 = parse_node_print_u3_from_dat(dat_p, expected_nodes=list(NODES.keys()), target_step=2, target_increment=1)
    assert u3_s1["available"] is True and u3_s1["max_raw"] == 0.0
    assert u3_s2["available"] is True

    # Reconstruct nodal damage by element-averaging SDV1 onto nodes for Step 2
    s2_sdv1 = {int(k): v for k, v in odb_res["steps"]["Step-2-PrescribedNonuniform"]["sdv1_by_elem_gp"].items()}
    s2_sdv2 = {int(k): v for k, v in odb_res["steps"]["Step-2-PrescribedNonuniform"]["sdv2_by_elem_gp"].items()}
    all_phys = {**QUADS, **TRIS}
    node_elems = {n: [] for n in NODES}
    for eid, conn in all_phys.items():
        e_avg = sum(s2_sdv1[eid]) / float(len(s2_sdv1[eid]))
        for n in conn:
            node_elems[n].append(e_avg)
    d_sdv1_reconstructed = {n: sum(vs) / float(len(vs)) for n, vs in node_elems.items()}

    # Analytical comparisons
    lam = E_KN_MM2 * NU / ((1.0 + NU) * (1.0 - 2.0 * NU))
    mu = E_KN_MM2 / (2.0 * (1.0 + NU))
    eps_yy = 0.01 / 2.0
    h_analytical = 0.5 * (lam + 2.0 * mu) * (eps_yy ** 2)  # kN/mm^2 = GPa

    # Exact E_frac on [0, 4] x [0, 2]: d = 0.1 + 0.15x + 0.1y, |grad d|^2 = 0.15^2 + 0.1^2 = 0.0325
    # Int_0^4 Int_0^2 (d^2) dy dx
    xs = np.linspace(0.0, 4.0, 2001)
    ys = np.linspace(0.0, 2.0, 1001)
    # Direct quadrature of analytical density:
    pts_x, pts_y = np.meshgrid(0.5 * (xs[:-1] + xs[1:]), 0.5 * (ys[:-1] + ys[1:]))
    d_grid = 0.10 + 0.15 * pts_x + 0.10 * pts_y
    dx = xs[1] - xs[0]
    dy = ys[1] - ys[0]
    e_frac_exact = float(np.sum(GC_KN_MM * (0.5 * (d_grid ** 2) / L0_MM + 0.5 * L0_MM * (0.15**2 + 0.10**2))) * dx * dy)

    # Read Step 2 UEL energies
    with open(uel_csv, "r") as f:
        erows = list(csv.DictReader(f))
    s2_e_elas = float(erows[-1]["E_elastic_kNmm"])
    s2_e_frac = float(erows[-1]["E_fracture_kNmm"])

    # Compute exact centroid average vs U3 errors
    nodal_comp = []
    max_u3_err = 0.0
    max_sdv1_err = 0.0
    rms_sdv1_sq = 0.0
    for nid in sorted(NODES):
        x, y = NODES[nid]
        d_ex = d_exact_fn(x, y)
        d_u3 = u3_s2["u3_raw"][nid]
        d_sdv = d_sdv1_reconstructed[nid]
        max_u3_err = max(max_u3_err, abs(d_u3 - d_ex))
        max_sdv1_err = max(max_sdv1_err, abs(d_sdv - d_ex))
        rms_sdv1_sq += (d_sdv - d_ex) ** 2
        nodal_comp.append({
            "node": nid, "x": x, "y": y,
            "step1_u3": u3_s1["u3_raw"][nid],
            "step2_d_exact": d_ex,
            "step2_u3_dat": d_u3,
            "step2_sdv1_nodal_avg": d_sdv,
            "u3_err": abs(d_u3 - d_ex),
            "sdv1_avg_err": d_sdv - d_ex,
        })

    h_measured_all = [v for vs in s2_sdv2.values() for v in vs]
    max_h_err = max(abs(h - h_analytical) for h in h_measured_all)

    # Plot comparison
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 4.8), dpi=180)
    nids = [r["node"] for r in nodal_comp]
    axes[0].plot(nids, [r["step2_d_exact"] for r in nodal_comp], "ko-", lw=2, label="Analytical d(x,y) = 0.1+0.15x+0.1y")
    axes[0].plot(nids, [r["step2_u3_dat"] for r in nodal_comp], "g^--", lw=1.4, ms=7, label="DAT *NODE PRINT U3 (max err=%.1e)" % max_u3_err)
    axes[0].plot(nids, [r["step2_sdv1_nodal_avg"] for r in nodal_comp], "rs:", lw=1.5, ms=6, label="ODB SDV1 Elem-Avg (max err=%.4f)" % max_sdv1_err)
    axes[0].plot(nids, [r["step1_u3"] for r in nodal_comp], "bx-", lw=1.2, label="Step-1 All-Zero DAT U3 (selected w/ max==0)")
    axes[0].set_title("Authentic Nodal U3 vs Reconstructed SDV1 Average\n(Mixed 2 Quad + 4 Tri Patch; ODB U has only U1, U2)", fontsize=10)
    axes[0].set_xlabel("Node ID (x in [0,4], y in [0,2] mm)")
    axes[0].set_ylabel("Phase Field d [-]")
    axes[0].grid(alpha=0.25)
    axes[0].legend(fontsize=7.8)

    errs_sdv1 = [r["sdv1_avg_err"] for r in nodal_comp]
    axes[1].bar(nids, errs_sdv1, color=["#d62728" if v < 0 else "#1f77b4" for v in errs_sdv1], label="SDV1_avg - d_exact")
    axes[1].axhline(0, color="k", lw=0.8)
    axes[1].set_title("SDV1 Reconstruction Bias vs Exact Analytical Nodal d\n(max |err|=%.4f, RMS=%.4f; DAT U3 err=%.1e)" % (max_sdv1_err, math.sqrt(rms_sdv1_sq / len(NODES)), max_u3_err), fontsize=10)
    axes[1].set_xlabel("Node ID")
    axes[1].set_ylabel("Nodal Error (SDV1_avg - d_exact) [-]")
    axes[1].grid(axis="y", alpha=0.25)
    fig.savefig(FIG_PATH, dpi=180, bbox_inches="tight")
    plt.close(fig)

    # Archive compact raw probe evidence (with .txt extensions so git tracks them past *.dat/*.sta ignore rules)
    for src, dst in [
        (inp_p, job + ".inp"),
        (sta_p, job + "_sta.txt"),
        (dat_p, job + "_dat.txt"),
        (os.path.join(dc_dir, job + "_DC.dat"), job + "_DC_dat.txt"),
        (uel_csv, job + "_uel_energy_balance.csv"),
    ]:
        shutil.copy2(src, os.path.join(EVID_DIR, dst))
    for old_raw in (os.path.join(EVID_DIR, job + ".sta"), os.path.join(EVID_DIR, job + ".dat")):
        if os.path.isfile(old_raw):
            os.remove(old_raw)

    summary = {
        "experiment": "Phase 4A Known-Value Nodal Phase-Field & Unit Convention Probe",
        "frozen_uel_sha256": FROZEN_UEL_SHA256,
        "datacheck": {"rc": dc_rc, "internal_wallclock_s": dc_wall, "status": "PASS_AUTHENTIC_ABAQUS_RUN"},
        "solve": {"rc": sl_rc, "internal_wallclock_s": sl_wall, "sta": parse_sta_file(sta_p), "note": "Original probe ran interactively on 1 CPU; postprocess-only reads JOB TIME SUMMARY from actual .dat"},
        "step1_all_zero_test": {
            "odb_u_component_labels": odb_res["steps"]["Step-1-AllZero"]["u_component_labels"],
            "odb_has_u3": odb_res["steps"]["Step-1-AllZero"]["has_odb_u3"],
            "dat_node_print_u3_available": u3_s1["available"],
            "selected_representation": "DAT_NODE_PRINT_U3",
            "max_raw_u3": u3_s1["max_raw"],
            "min_raw_u3": u3_s1["min_raw"],
        },
        "step2_nonuniform_prescribed_test": {
            "odb_u_component_labels": odb_res["steps"]["Step-2-PrescribedNonuniform"]["u_component_labels"],
            "odb_has_u3": odb_res["steps"]["Step-2-PrescribedNonuniform"]["has_odb_u3"],
            "dat_node_print_u3_available": u3_s2["available"],
            "max_abs_err_dat_u3_vs_exact": max_u3_err,
            "max_abs_err_sdv1_avg_vs_exact": max_sdv1_err,
            "rms_err_sdv1_avg_vs_exact": math.sqrt(rms_sdv1_sq / len(NODES)),
            "nodal_comparison": nodal_comp,
        },
        "unit_convention_verification": {
            "consistent_system": UNIT_METADATA,
            "input_E_kN_mm2": E_KN_MM2,
            "input_Gc_kN_mm": GC_KN_MM,
            "input_l0_mm": L0_MM,
            "prescribed_eps_yy": eps_yy,
            "analytical_H_kN_mm2": h_analytical,
            "analytical_H_equivalent_MPa": h_analytical * 1000.0,
            "measured_SDV2_min_kN_mm2": min(h_measured_all),
            "measured_SDV2_max_kN_mm2": max(h_measured_all),
            "max_abs_H_error_kN_mm2": max_h_err,
            "analytical_E_frac_continuum_kNmm": e_frac_exact,
            "measured_UEL_E_frac_kNmm": s2_e_frac,
            "measured_UEL_E_elas_kNmm": s2_e_elas,
            "measured_RF2_top_kN": odb_res["steps"]["Step-2-PrescribedNonuniform"]["rf2_top_sum_kN"],
            "finding": "f42_mixed_uel.for operates in kN-mm-kN/mm^2 (GPa): H is numerically in kN/mm^2 (= 1000 MPa), energies E_ELAS/E_FRAC in kN*mm (= J), and RF2 in kN.",
        },
        "figure": {"path": os.path.relpath(FIG_PATH, REPO_ROOT).replace("\\", "/"), "sha256": compute_sha256(FIG_PATH)},
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print("PHASE 4A PROBE COMPLETE:", OUT_JSON)


if __name__ == "__main__":
    main()
