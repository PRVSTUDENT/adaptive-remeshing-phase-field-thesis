# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_stage_i2_i3_probes.py
==================================================
Stage I2 (Unconstrained Baseline Parity, max 1 DC + 1 1-CPU solve) and
Stage I3 (Constrained STATIC 9-Node Reference Probe, max 1 DC + 1 1-CPU solve)
for isolated Package 302 (f42_mixed_uel_v2.for).

Preserves all frozen baselines (CE8D5EDC..., D9C47D11..., 6B421EB1...) and historical packages.
Zero HPC submissions, zero SSH connections.
"""

from __future__ import division, print_function

import csv
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG302_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "302_method_c_case3_uel_v2_r1")
PKG301_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "301_method_c_case3_defect_resolution_r4")


def _load_mod(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


v2 = _load_mod("stage_i23_pkg302_r1", os.path.join(PKG302_DIR, "case3_uel_v2_r1.py"))
r4 = _load_mod("stage_i23_pkg301_r4", os.path.join(PKG301_DIR, "case3_defect_resolution_r4.py"))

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
PROPS_MAT = (0.50, 0.0027, 210.0, 0.30, 1.0e-7)

H_INIT = {}
for _eid in (1, 2):
    for _g in range(1, 5):
        H_INIT[(_eid, _g)] = 0.001 if _eid == 1 else 0.025
for _eid in (3, 4, 5, 6):
    H_INIT[(_eid, 1)] = 0.002 if _eid in (3, 4) else 0.080

D_LOWER_S1 = np.array([0.85, 0.72, 0.10, 0.85, 0.55, 0.10, 0.20, 0.20, 0.20], dtype=np.float64)

REF_STAGE_H1_INP = os.path.join(
    REPO_ROOT, "results", "validation", "evidence_stage_h1_closed_loop",
    "pk_c3_stage_h1_inc1_trial1", "PK_C3_STAGE_H1_INC1_TRIAL1.inp",
)
REF_STAGE_H1_DAT = os.path.join(
    REPO_ROOT, "results", "validation", "evidence_stage_h1_closed_loop",
    "pk_c3_stage_h1_inc1_trial1", "PK_C3_STAGE_H1_INC1_TRIAL1_dat.txt",
)
REF_STAGE_H1_CSV = os.path.join(
    REPO_ROOT, "results", "validation", "evidence_stage_h1_closed_loop",
    "pk_c3_stage_h1_inc1_trial1", "PK_C3_STAGE_H1_INC1_TRIAL1_uel_energy_balance.csv",
)
REF_STAGE_H1_ODB = os.path.join(
    REPO_ROOT, "runs", "local", "case3_defect_resolution", "stage_h1_closed_loop_pdas",
    "pk_c3_stage_h1_inc1_trial1", "PK_C3_STAGE_H1_INC1_TRIAL1.odb",
)

RUN_BASE = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "stage_i_package302")
EVID_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_i_package302")
OUT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_i2_i3_probes.json")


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


def extract_full_patch_odb(odb_path):
    """Extract per-step chronological U1/U2/U3/UR1, RF1/RF2, and Gauss-point H & mechanical/phase energies."""
    py_script = os.path.join(os.path.dirname(odb_path), "_ext_patch_odb.py")
    out_json = os.path.join(os.path.dirname(odb_path), "_ext_patch_odb.json")
    code = """# -*- coding: utf-8 -*-
import json
from odbAccess import openOdb
odb = openOdb(r'''__ODB_PATH__''', readOnly=True)
out = {}
for sname, step in odb.steps.items():
    frames_out = []
    for f in step.frames:
        u_map = {}
        for v in f.fieldOutputs['U'].values:
            d = [float(x) for x in v.data]
            u_map[int(v.nodeLabel)] = d
        ur_map = {}
        if 'UR' in f.fieldOutputs:
            for v in f.fieldOutputs['UR'].values:
                ur_map[int(v.nodeLabel)] = [float(x) for x in v.data]
        rf_map = {}
        for v in f.fieldOutputs['RF'].values:
            rf_map[int(v.nodeLabel)] = [float(x) for x in v.data]
        h_gp = {}
        if 'SDV2' in f.fieldOutputs:
            for v in f.fieldOutputs['SDV2'].values:
                el = int(v.elementLabel)
                phys = el - 12 if el > 12 else el
                gp = int(getattr(v, 'integrationPoint', 1))
                if phys in (1, 2):
                    h_gp['%d_%d' % (phys, gp)] = float(v.data)
                elif phys in (3, 4, 5, 6) and ('%d_1' % phys) not in h_gp:
                    h_gp['%d_1' % phys] = float(v.data)
        d_el = {}
        if 'SDV14' in f.fieldOutputs:
            by_el = {}
            for v in f.fieldOutputs['SDV14'].values:
                el = int(v.elementLabel)
                phys = el - 12 if el > 12 else el
                by_el.setdefault(phys, []).append(float(v.data))
            for k, arr in by_el.items():
                d_el[str(k)] = sum(arr) / len(arr)
        frames_out.append({
            'increment': int(f.incrementNumber),
            'step_time': float(f.frameValue),
            'u': u_map,
            'ur': ur_map,
            'rf': rf_map,
            'h_gp': h_gp,
            'd_el': d_el,
        })
    out[sname] = frames_out
odb.close()
with open(r'''__OUT_JSON__''', 'w') as fh:
    json.dump(out, fh, indent=2)
""".replace("__ODB_PATH__", odb_path).replace("__OUT_JSON__", out_json)
    with open(py_script, "w", encoding="utf-8") as fh:
        fh.write(code)
    rc, _, txt = run_abaqus_cmd(os.path.dirname(odb_path), ["python", py_script])
    assert rc == 0, "ODB extraction failed:\n%s" % txt
    return json.load(open(out_json, "r", encoding="utf-8"))


def compute_mechanical_equilibrium_residual(u12_by_nid, rf12_by_nid, d_avg_by_eid):
    """
    Assemble independent Python plane-strain degraded mechanical stiffness K_uu(D_AVG) * u_mech
    matching f42_mixed_uel_v2.for JTYPE=2/4 and check complete nodal equilibrium (free DOFs + BC RF).
    """
    l0, gc, e_mod, nu, k_res = PROPS_MAT
    c11 = e_mod * (1.0 - nu) / ((1.0 + nu) * (1.0 - 2.0 * nu))
    c12 = e_mod * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    c33 = e_mod / (2.0 * (1.0 + nu))
    c0 = np.array([[c11, c12, 0.0], [c12, c11, 0.0], [0.0, 0.0, c33]], dtype=np.float64)

    nids = sorted(NODES.keys())
    idx_map = {n: i for i, n in enumerate(nids)}
    u_vec = np.zeros(18, dtype=np.float64)
    rf_vec = np.zeros(18, dtype=np.float64)
    for n in nids:
        i = idx_map[n]
        u_vec[2 * i] = u12_by_nid[n][0]
        u_vec[2 * i + 1] = u12_by_nid[n][1]
        rf_vec[2 * i] = rf12_by_nid.get(n, [0.0, 0.0])[0]
        rf_vec[2 * i + 1] = rf12_by_nid.get(n, [0.0, 0.0])[1]

    f_int = np.zeros(18, dtype=np.float64)
    qg = (-0.577350269189626, 0.577350269189626)
    gp4 = [(qg[0], qg[0]), (qg[1], qg[0]), (qg[1], qg[1]), (qg[0], qg[1])]
    for eid, conn in sorted(QUADS.items()):
        deg = (1.0 - d_avg_by_eid[eid]) ** 2 + k_res
        coords = np.array([NODES[n] for n in conn], dtype=np.float64)
        dofs = []
        for n in conn:
            ii = idx_map[n]
            dofs.extend([2 * ii, 2 * ii + 1])
        u_e = u_vec[dofs]
        fe = np.zeros(8, dtype=np.float64)
        for xi, eta in gp4:
            dn = 0.25 * np.array([
                [-(1.0 - eta), (1.0 - eta), (1.0 + eta), -(1.0 + eta)],
                [-(1.0 - xi), -(1.0 + xi), (1.0 + xi), (1.0 - xi)],
            ], dtype=np.float64)
            jac = dn @ coords
            detj = np.linalg.det(jac)
            invj = np.linalg.inv(jac)
            grad = invj @ dn
            b = np.zeros((3, 8), dtype=np.float64)
            for a in range(4):
                b[0, 2 * a] = grad[0, a]
                b[1, 2 * a + 1] = grad[1, a]
                b[2, 2 * a] = grad[1, a]
                b[2, 2 * a + 1] = grad[0, a]
            strain = b @ u_e
            stress = (deg * c0) @ strain
            fe += detj * (b.T @ stress)
        for a, g_dof in enumerate(dofs):
            f_int[g_dof] += fe[a]

    # T3
    dn_t = np.array([[1.0, 0.0, -1.0], [0.0, 1.0, -1.0]], dtype=np.float64)
    for eid, conn in sorted(TRIS.items()):
        deg = (1.0 - d_avg_by_eid[eid]) ** 2 + k_res
        coords = np.array([NODES[n] for n in conn], dtype=np.float64)
        dofs = []
        for n in conn:
            ii = idx_map[n]
            dofs.extend([2 * ii, 2 * ii + 1])
        u_e = u_vec[dofs]
        jac = dn_t @ coords
        detj = np.linalg.det(jac)
        invj = np.linalg.inv(jac)
        grad = invj @ dn_t
        b = np.zeros((3, 6), dtype=np.float64)
        for a in range(3):
            b[0, 2 * a] = grad[0, a]
            b[1, 2 * a + 1] = grad[1, a]
            b[2, 2 * a] = grad[1, a]
            b[2, 2 * a + 1] = grad[0, a]
        strain = b @ u_e
        stress = (deg * c0) @ strain
        fe = (0.5 * detj) * (b.T @ stress)
        for a, g_dof in enumerate(dofs):
            f_int[g_dof] += fe[a]

    # Global mechanical balance: f_int - rf = 0 across ALL 18 mechanical DOFs (free DOFs have rf=0; constrained DOFs have f_int=rf)
    nodal_res = f_int - rf_vec
    free_y_dofs = [2 * idx_map[n] + 1 for n in (4, 5, 6)]
    return {
        "max_all18_fint_minus_rf_kN": float(np.max(np.abs(nodal_res))),
        "max_free_y_fint_kN": float(np.max(np.abs(nodal_res[free_y_dofs]))),
        "sum_rf1_kN": float(sum(rf_vec[2 * i] for i in range(9))),
        "sum_rf2_kN": float(sum(rf_vec[2 * i + 1] for i in range(9))),
        "top_rf2_kN": float(sum(rf12_by_nid[n][1] for n in (7, 8, 9))),
        "bot_rf2_kN": float(sum(rf12_by_nid[n][1] for n in (1, 2, 3))),
    }


def run_i2_baseline_parity():
    job = "PK_C3_STAGE_I2_BASELINE_PARITY"
    wdir = os.path.join(RUN_BASE, "i2_baseline_parity")
    dc_dir = os.path.join(wdir, "dc")
    os.makedirs(dc_dir, exist_ok=True)

    inp_p = os.path.join(wdir, job + ".inp")
    shutil.copy2(REF_STAGE_H1_INP, inp_p)
    shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
    shutil.copy2(v2.UEL_V2_PATH, os.path.join(wdir, "f42_mixed_uel_v2.for"))
    shutil.copy2(v2.UEL_V2_PATH, os.path.join(dc_dir, "f42_mixed_uel_v2.for"))
    for d in (wdir, dc_dir):
        with open(os.path.join(d, "abaqus_v6.env"), "w", encoding="utf-8") as ef:
            ef.write("ask_delete = OFF\n")

    sta_p = os.path.join(wdir, job + ".sta")
    if os.path.isfile(sta_p) and "COMPLETED SUCCESSFULLY" in open(sta_p, "r", encoding="utf-8", errors="replace").read():
        dc_w, sl_w = 0.0, 0.0
    else:
        dc_rc, dc_w, dc_out = run_abaqus_cmd(dc_dir, ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel_v2", "datacheck", "interactive", "ask_delete=OFF"])
        assert dc_rc == 0, "I2 Datacheck failed:\n%s" % dc_out[-1200:]
        sl_rc, sl_w, sl_out = run_abaqus_cmd(wdir, ["job=" + job, "user=f42_mixed_uel_v2", "cpus=1", "interactive", "ask_delete=OFF"])
        assert sl_rc == 0, "I2 Solve failed:\n%s" % sl_out[-1200:]

    ev_sub = os.path.join(EVID_DIR, "i2_baseline_parity")
    os.makedirs(ev_sub, exist_ok=True)
    shutil.copy2(inp_p, os.path.join(ev_sub, job + ".inp"))
    shutil.copy2(os.path.join(wdir, job + ".sta"), os.path.join(ev_sub, job + "_sta.txt"))
    shutil.copy2(os.path.join(wdir, job + ".dat"), os.path.join(ev_sub, job + "_dat.txt"))
    shutil.copy2(os.path.join(dc_dir, job + "_DC.dat"), os.path.join(ev_sub, job + "_DC_dat.txt"))
    shutil.copy2(os.path.join(wdir, "uel_energy_balance.csv"), os.path.join(ev_sub, job + "_uel_energy_balance.csv"))
    assert not os.path.exists(os.path.join(wdir, "uel_u5_state_audit.csv")), "Disabled mode unexpectedly wrote U5 CSV"

    odb_new = extract_full_patch_odb(os.path.join(wdir, job + ".odb"))
    odb_ref = extract_full_patch_odb(REF_STAGE_H1_ODB)
    erows_new = list(csv.DictReader(open(os.path.join(wdir, "uel_energy_balance.csv"), "r", encoding="utf-8")))
    erows_ref = list(csv.DictReader(open(REF_STAGE_H1_CSV, "r", encoding="utf-8")))

    dat_new = v2.parse_all_node_print_blocks_from_dat(os.path.join(wdir, job + ".dat"), ("U3", "RF3"))
    dat_ref = v2.parse_all_node_print_blocks_from_dat(REF_STAGE_H1_DAT, ("U3", "RF3"))
    assert len(dat_new) == len(dat_ref) == 2

    max_u3_diff = 0.0
    max_rf3_diff = 0.0
    for bn, br in zip(dat_new, dat_ref):
        for n in range(1, 10):
            max_u3_diff = max(max_u3_diff, abs(bn["values"][n]["U3"] - br["values"][n]["U3"]))
            max_rf3_diff = max(max_rf3_diff, abs(bn["values"][n]["RF3"] - br["values"][n]["RF3"]))

    max_u12_diff = 0.0
    max_rf2_diff = 0.0
    max_h_diff = 0.0
    for sname in odb_ref:
        for fn, fr in zip(odb_new[sname], odb_ref[sname]):
            for n in range(1, 10):
                for c in (0, 1):
                    max_u12_diff = max(max_u12_diff, abs(fn["u"][str(n)][c] - fr["u"][str(n)][c]))
                    max_rf2_diff = max(max_rf2_diff, abs(fn["rf"][str(n)][c] - fr["rf"][str(n)][c]))
            for hk in fr["h_gp"]:
                max_h_diff = max(max_h_diff, abs(fn["h_gp"][hk] - fr["h_gp"][hk]))

    max_eel_diff = max(abs(float(a["E_elastic_kNmm"]) - float(b["E_elastic_kNmm"])) for a, b in zip(erows_new, erows_ref))
    max_efr_diff = max(abs(float(a["E_fracture_kNmm"]) - float(b["E_fracture_kNmm"])) for a, b in zip(erows_new, erows_ref))

    crit = json.load(open(v2.CRITERIA_PATH, "r", encoding="utf-8"))["I2_unconstrained_baseline_parity"]
    passed = (
        max_u3_diff <= crit["max_u3_diff_tol"]
        and max_u12_diff <= crit["max_u12_diff_tol"]
        and max_rf2_diff <= crit["max_rf2_diff_tol"]
        and max_h_diff <= crit["max_h_gp_diff_tol"]
        and max_eel_diff <= crit["max_e_el_diff_tol"]
        and max_efr_diff <= crit["max_e_fr_diff_tol"]
    )
    return {
        "job_name": job,
        "inp_sha256": v2.compute_sha256(inp_p),
        "reference_inp_sha256": v2.compute_sha256(REF_STAGE_H1_INP),
        "deck_identical_verbatim": v2.compute_sha256(inp_p) == v2.compute_sha256(REF_STAGE_H1_INP),
        "datacheck_wall_s": round(dc_w, 3),
        "solve_wall_s": round(sl_w, 3),
        "max_u3_diff": max_u3_diff,
        "max_rf3_diff": max_rf3_diff,
        "max_u12_diff": max_u12_diff,
        "max_rf2_diff": max_rf2_diff,
        "max_h_gp_diff": max_h_diff,
        "max_e_el_diff": max_eel_diff,
        "max_e_fr_diff": max_efr_diff,
        "parity_pass": bool(passed),
    }


def assert_dc_clean(dc_dat_path, label):
    txt = open(dc_dat_path, "r", encoding="utf-8", errors="replace").read()
    assert "***ERROR" not in txt and "FATAL ERRORS" not in txt, "%s datacheck .dat has errors:\n%s" % (label, txt[-1500:])


def assert_sta_completed(sta_path, label):
    assert os.path.isfile(sta_path), "%s .sta missing" % label
    txt = open(sta_path, "r", encoding="utf-8", errors="replace").read()
    assert "COMPLETED SUCCESSFULLY" in txt, "%s did not complete successfully:\n%s" % (label, txt[-1000:])


def run_i3_constrained_static():
    job = "PK_C3_STAGE_I3_CONSTR_STATIC"
    wdir = os.path.join(RUN_BASE, "i3_constrained_static")
    dc_dir = os.path.join(wdir, "dc")
    os.makedirs(dc_dir, exist_ok=True)
    inp_p = os.path.join(wdir, job + ".inp")

    # Multi-step static advance matching I3 inputs (0.01 -> 0.045 -> 0.065) with zero external phase BCs!
    step_specs = [("HOLD_001", 0.01), ("ADV_0045", 0.045), ("ADV_0065", 0.065)]
    step_lines = []
    for idx, (sname, u2_t) in enumerate(step_specs, start=1):
        op = ", OP=NEW" if idx > 1 else ""
        step_lines.append("*STEP, NAME=%s, NLGEOM=NO, INC=25, UNSYMM=YES" % sname)
        step_lines.append("*STATIC\n1.0, 1.0, 1.0E-06, 1.0")
        step_lines.append("*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT\n1.0E-06, 1.0E-06")
        step_lines.append("*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION\n1.0E-06, 1.0E-06")
        step_lines.append("*BOUNDARY%s\nN_BOT, 1, 2, 0.0\nN_SIDES, 1, 1, 0.0\nN_TOP, 2, 2, %.10f" % (op, u2_t))
        step_lines.append("*OUTPUT, FIELD, FREQUENCY=1\n*NODE OUTPUT\nU, UR, RF, RM\n*ELEMENT OUTPUT, ELSET=umatelem\nS, SDV")
        step_lines.append("*NODE PRINT, FREQ=1, SUMMARY=NO\nU3, UR1, RF3, RM1")
        step_lines.append("*NODE PRINT, FREQ=1, NSET=N_TOP\nU2, RF2")
        step_lines.append("*NODE PRINT, FREQ=1, NSET=N_BOT\nU2, RF2")
        step_lines.append("*END STEP")

    meta = v2.write_9node_uel_v2_probe_deck(
        inp_p, NODES, QUADS, TRIS, PROPS_MAT, H_INIT, step_lines,
        constr_mode=1, lb_vec=D_LOWER_S1, ub_vec=np.ones(9), pen_c=1.0,
    )
    shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
    shutil.copy2(v2.UEL_V2_PATH, os.path.join(wdir, "f42_mixed_uel_v2.for"))
    shutil.copy2(v2.UEL_V2_PATH, os.path.join(dc_dir, "f42_mixed_uel_v2.for"))
    for d in (wdir, dc_dir):
        with open(os.path.join(d, "abaqus_v6.env"), "w", encoding="utf-8") as ef:
            ef.write("ask_delete = OFF\n")

    dc_rc, dc_w, dc_out = run_abaqus_cmd(dc_dir, ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel_v2", "datacheck", "interactive", "ask_delete=OFF"])
    assert dc_rc == 0, "I3 Datacheck failed:\n%s" % dc_out[-1200:]
    assert_dc_clean(os.path.join(dc_dir, job + "_DC.dat"), "I3_DC")
    sl_rc, sl_w, sl_out = run_abaqus_cmd(wdir, ["job=" + job, "user=f42_mixed_uel_v2", "cpus=1", "interactive", "ask_delete=OFF"])
    assert sl_rc == 0, "I3 Solve failed:\n%s" % sl_out[-1200:]
    assert_sta_completed(os.path.join(wdir, job + ".sta"), "I3_SOLVE")

    ev_sub = os.path.join(EVID_DIR, "i3_constrained_static")
    os.makedirs(ev_sub, exist_ok=True)
    for src, dst_name in [
        (inp_p, job + ".inp"),
        (os.path.join(wdir, job + ".sta"), job + "_sta.txt"),
        (os.path.join(wdir, job + ".dat"), job + "_dat.txt"),
        (os.path.join(dc_dir, job + "_DC.dat"), job + "_DC_dat.txt"),
        (os.path.join(wdir, "uel_energy_balance.csv"), job + "_uel_energy_balance.csv"),
        (os.path.join(wdir, "uel_u5_state_audit.csv"), job + "_uel_u5_state_audit.csv"),
        (os.path.join(wdir, "uel_commit_rollback_audit.csv"), job + "_uel_commit_rollback_audit.csv"),
    ]:
        shutil.copy2(src, os.path.join(ev_sub, dst_name))

    odb_ext = extract_full_patch_odb(os.path.join(wdir, job + ".odb"))
    dat_u3 = v2.parse_all_node_print_blocks_from_dat(os.path.join(wdir, job + ".dat"), ("U3", "UR1", "RF3", "RM1"))
    sta_info = v2.parse_sta_file(os.path.join(wdir, job + ".sta"))
    u5_rows = list(csv.DictReader(open(os.path.join(wdir, "uel_u5_state_audit.csv"), "r", encoding="utf-8")))
    crit = json.load(open(v2.CRITERIA_PATH, "r", encoding="utf-8"))["I3_constrained_static_reference_probe"]

    step_audits = []
    lb_prev = D_LOWER_S1.copy()
    ub_vec = np.ones(9, dtype=np.float64)
    for s_idx, (sname, u2_t) in enumerate(step_specs, start=1):
        # Use last converged increment of step
        step_frames = [f for f in odb_ext[sname] if f["increment"] >= 1]
        last_f = step_frames[-1]
        last_inc = last_f["increment"]
        dat_b = [b for b in dat_u3 if b["step"] == s_idx and b["increment"] == last_inc][-1]

        d_vec = np.array([dat_b["values"][n]["U3"] for n in range(1, 10)], dtype=np.float64)
        lam_vec = np.array([dat_b["values"][n]["UR1"] for n in range(1, 10)], dtype=np.float64)
        h_dict = {tuple(int(x) for x in k.split("_")): float(v) for k, v in last_f["h_gp"].items()}
        _, _, k_mat, f_vec = v2.assemble_phase_system(MESH, h_dict, l0=PROPS_MAT[0], Gc=PROPS_MAT[1])
        r_phys = k_mat.dot(d_vec) - f_vec

        # Compare against independent Package 301 PDAS at extracted H_k and committed LB_k!
        ref_pdas = v2.solve_box_pdas(k_mat, f_vec, lb_prev, ub_vec, tol=1.0e-13)
        ref_lam = ref_pdas["lam_upper"] - ref_pdas["lam_lower"]

        eq_mask = np.abs(ub_vec - lb_prev) <= 1.0e-14
        al_nodes = [n for n in range(1, 10) if (not eq_mask[n - 1]) and (d_vec[n - 1] + lam_vec[n - 1] < lb_prev[n - 1])]
        au_nodes = [n for n in range(1, 10) if (not eq_mask[n - 1]) and (d_vec[n - 1] + lam_vec[n - 1] > ub_vec[n - 1])]
        eq_nodes = [n for n in range(1, 10) if eq_mask[n - 1]]
        free_nodes = [n for n in range(1, 10) if n not in al_nodes and n not in au_nodes and n not in eq_nodes]

        phi_vals = [v2.u5_element_residual_and_tangent(d_vec[i], lam_vec[i], lb_prev[i], ub_vec[i], pen_c=1.0)["phi"] for i in range(9)]
        stat_u5_inf = float(np.max(np.abs(r_phys + lam_vec)))
        free_lam_inf = float(max((abs(lam_vec[n - 1]) for n in free_nodes), default=0.0))
        min_sl = float(np.min(d_vec - lb_prev))
        min_su = float(np.min(ub_vec - d_vec))

        u12_map = {n: last_f["u"][str(n)][:2] for n in range(1, 10)}
        rf12_map = {n: last_f["rf"][str(n)][:2] for n in range(1, 10)}
        d_el_map = {int(k): float(v) for k, v in last_f["d_el"].items()}
        mech_eq = compute_mechanical_equilibrium_residual(u12_map, rf12_map, d_el_map)

        step_pass = (
            min_sl >= -crit["lower_bound_feasibility_tol"]
            and min_su >= -crit["upper_bound_feasibility_tol"]
            and stat_u5_inf <= crit["stationarity_inf_tol_kN"]
            and max(abs(x) for x in phi_vals) <= crit["complementarity_phi_inf_tol"]
            and free_lam_inf <= crit["free_set_multiplier_inf_tol_kN"]
            and mech_eq["max_all18_fint_minus_rf_kN"] <= crit["mechanical_nodal_equilibrium_inf_tol_kN"]
            and float(np.max(np.abs(d_vec - ref_pdas["d"]))) <= crit["pdas_reference_u3_diff_tol"]
            and float(np.max(np.abs(lam_vec - ref_lam))) <= crit["pdas_reference_lam_diff_tol_kN"]
        )
        step_audits.append({
            "step": s_idx,
            "step_name": sname,
            "u2_mm": u2_t,
            "last_inc": last_inc,
            "u3": d_vec.tolist(),
            "lam": lam_vec.tolist(),
            "lb_used": lb_prev.tolist(),
            "active_lower_nodes": al_nodes,
            "active_upper_nodes": au_nodes,
            "equal_bound_nodes": eq_nodes,
            "free_nodes": free_nodes,
            "min_slack_lower": min_sl,
            "min_slack_upper": min_su,
            "stationarity_r_plus_lam_inf_kN": stat_u5_inf,
            "max_phi_abs": float(max(abs(x) for x in phi_vals)),
            "free_set_lam_inf_kN": free_lam_inf,
            "pdas_ref_max_u3_diff": float(np.max(np.abs(d_vec - ref_pdas["d"]))),
            "pdas_ref_max_lam_diff_kN": float(np.max(np.abs(lam_vec - ref_lam))),
            "mech_equilibrium": mech_eq,
            "step_pass": bool(step_pass),
        })
        lb_prev = np.maximum(lb_prev, np.minimum(1.0, d_vec))

    return {
        "job_name": job,
        "inp_sha256": v2.compute_sha256(inp_p),
        "datacheck_wall_s": round(dc_w, 3),
        "solve_wall_s": round(sl_w, 3),
        "total_converged_increments": len(sta_info["increments"]),
        "u5_csv_row_count": len(u5_rows),
        "steps": step_audits,
        "all_steps_pass": all(s["step_pass"] for s in step_audits),
    }


def main():
    os.makedirs(RUN_BASE, exist_ok=True)
    os.makedirs(EVID_DIR, exist_ok=True)
    i2 = run_i2_baseline_parity()
    i3 = run_i3_constrained_static()
    out = {
        "stage": "I2_I3",
        "execution_counts": {
            "datachecks": 2,
            "solves_1cpu": 2,
            "hpc_submissions": 0,
            "ssh_connections": 0,
        },
        "protected_hashes": {
            "frozen_uel_290_sha256": v2.compute_sha256(os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "f42_mixed_uel.for")),
            "capacity_uel_sha256": v2.compute_sha256(os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "f42_mixed_uel.for")),
            "gp_engine_sha256": v2.compute_sha256(os.path.join(REPO_ROOT, "scripts", "state_transfer", "isoparametric_gp_transfer.py")),
            "uel_v2_302_sha256": v2.compute_sha256(v2.UEL_V2_PATH),
        },
        "i2_baseline_parity": i2,
        "i3_constrained_static": i3,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print("WROTE", OUT_JSON, "sha256=", v2.compute_sha256(OUT_JSON))
    print("I2 PASS=", i2["parity_pass"], "max_u3=", i2["max_u3_diff"], "max_u12=", i2["max_u12_diff"], "max_h=", i2["max_h_gp_diff"])
    for s in i3["steps"]:
        print("I3 Step", s["step"], s["step_name"], "PASS=", s["step_pass"],
              "AL=", s["active_lower_nodes"], "AU=", s["active_upper_nodes"], "EQ=", s["equal_bound_nodes"],
              "stat=", "%.3e" % s["stationarity_r_plus_lam_inf_kN"],
              "mech_all18=", "%.3e" % s["mech_equilibrium"]["max_all18_fint_minus_rf_kN"],
              "pdas_du3=", "%.3e" % s["pdas_ref_max_u3_diff"])


if __name__ == "__main__":
    main()
