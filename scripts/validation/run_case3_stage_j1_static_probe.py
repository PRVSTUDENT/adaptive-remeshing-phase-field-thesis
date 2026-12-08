# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_stage_j1_static_probe.py
======================================================
Stage J0 offline record + Stage J1 Constrained STATIC 9-Node Reference Probe
(max 1 datacheck + max 1 1-CPU Abaqus solve) using Package 303 (f42_mixed_uel_v3.for).

Stops cleanly and reports exact blocker if any J1 increment violates acceptance gates.
"""

from __future__ import division, print_function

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
PKG303_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "303_method_c_case3_uel_v3_r1")
VS2022_DIR = r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools"
ONEAPI_SETVARS = r"C:\Program Files (x86)\Intel\oneAPI\setvars.bat"


def _load_mod(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


v3 = _load_mod("stage_j1_pkg303_r1", os.path.join(PKG303_DIR, "case3_uel_v3_r1.py"))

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
LB_INIT_MAP = {nid: float(D_LOWER_S1[nid - 1]) for nid in range(1, 10)}
UB_INIT_MAP = {nid: 1.0 for nid in range(1, 10)}

RUN_BASE = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "stage_j_package303")
EVID_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_j_package303")
OUT_J1_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_j1_static_probe.json")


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
        cwd=work_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    out, _ = p.communicate(timeout=timeout_s)
    return p.returncode, time.time() - t0, out.decode("utf-8", errors="replace")


def free_mech_mask_9node(sorted_nids, nid_to_idx):
    mask = np.zeros(2 * len(sorted_nids), dtype=bool)
    for nid in sorted_nids:
        idx = nid_to_idx[nid]
        if abs(NODES[nid][1] - 1.0) < 1.0e-9:
            mask[2 * idx + 1] = True
    return mask


def extract_odb_zero_u12_nids(odb_path):
    """Verify from .odb which nodes have |U1|==0 and |U2|==0 (for Abaqus all-zero .dat suppression)."""
    py_p = os.path.join(os.path.dirname(odb_path), "_ext_j1_zeros.py")
    out_p = os.path.join(os.path.dirname(odb_path), "_ext_j1_zeros.json")
    code = (
        "import json\n"
        "from odbAccess import openOdb\n"
        "odb = openOdb(r'''__ODB__''', readOnly=True)\n"
        "out = {}\n"
        "for s_idx, (sname, step) in enumerate(odb.steps.items(), start=1):\n"
        "    for f in step.frames:\n"
        "        inc = int(f.incrementNumber)\n"
        "        if inc == 0:\n"
        "            continue\n"
        "        zeros = []\n"
        "        for v in f.fieldOutputs['U'].values:\n"
        "            if abs(float(v.data[0])) <= 1.0e-12 and abs(float(v.data[1])) <= 1.0e-12:\n"
        "                zeros.append(int(v.nodeLabel))\n"
        "        out['%d_%d' % (s_idx, inc)] = zeros\n"
        "odb.close()\n"
        "open(r'''__OUT__''', 'w').write(json.dumps(out))\n"
    ).replace("__ODB__", odb_path).replace("__OUT__", out_p)
    open(py_p, "w", encoding="utf-8").write(code)
    rc, _, txt = run_abaqus_cmd(os.path.dirname(odb_path), ["python", py_p])
    assert rc == 0, "ODB extraction failed:\n%s" % txt
    raw = json.load(open(out_p, "r", encoding="utf-8"))
    return {tuple(int(x) for x in k.split("_")): set(v) for k, v in raw.items()}


def main():
    audit_only = "--audit-only" in sys.argv[1:]
    crit = json.load(open(v3.CRITERIA_PATH, "r", encoding="utf-8"))["J1_constrained_STATIC_reference"]
    job = "PK_C3_STAGE_J1_CONSTR_STATIC"
    wdir = os.path.join(RUN_BASE, "j1_constrained_static")
    dc_dir = os.path.join(wdir, "dc")
    os.makedirs(dc_dir, exist_ok=True)
    inp_p = os.path.join(wdir, job + ".inp")

    step_specs = [("HOLD_001", 0.01), ("ADV_0045", 0.045), ("ADV_0065", 0.065)]
    step_lines = []
    for idx, (sname, u2_t) in enumerate(step_specs, start=1):
        op = ", OP=NEW" if idx > 1 else ""
        step_lines.append("*STEP, NAME=%s, NLGEOM=NO, INC=25, UNSYMM=YES" % sname)
        step_lines.append("*STATIC\n1.0, 1.0, 1.0E-06, 1.0")
        step_lines.append("*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT\n1.0E-08, 1.0E-08")
        step_lines.append("*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION\n1.0E-08, 1.0E-08")
        step_lines.append("*BOUNDARY%s\nN_BOT, 1, 2, 0.0\nN_SIDES, 1, 1, 0.0\nN_TOP, 2, 2, %.10f" % (op, u2_t))
        step_lines.append("*OUTPUT, FIELD, FREQUENCY=1\n*NODE OUTPUT\nU, UR, RF, RM\n*ELEMENT OUTPUT, ELSET=umatelem\nS, SDV")
        step_lines.append("*NODE PRINT, FREQ=1, SUMMARY=NO\nU1, U2")
        step_lines.append("*NODE PRINT, FREQ=1, SUMMARY=NO\nU3, UR1")
        step_lines.append("*NODE PRINT, FREQ=1, SUMMARY=NO\nRF1, RF2")
        step_lines.append("*END STEP")

    meta = v3.write_small_uel_v3_probe_deck(
        inp_p,
        NODES,
        QUADS,
        TRIS,
        PROPS_MAT,
        H_INIT,
        step_lines,
        lb_vec=D_LOWER_S1,
        ub_vec=np.ones(9),
        pen_c=1.0,
        commit_stat_tol=1.0e-7,
    )
    shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
    shutil.copy2(v3.UEL_V3_PATH, os.path.join(wdir, "f42_mixed_uel_v3.for"))
    shutil.copy2(v3.UEL_V3_PATH, os.path.join(dc_dir, "f42_mixed_uel_v3.for"))
    for d in (wdir, dc_dir):
        with open(os.path.join(d, "abaqus_v6.env"), "w", encoding="utf-8") as ef:
            ef.write("ask_delete = OFF\n")

    dc_dat_p = os.path.join(dc_dir, job + "_DC.dat")
    dc_w = 0.0
    sl_w = 0.0
    if not audit_only:
        dc_rc, dc_w, dc_out = run_abaqus_cmd(
            dc_dir, ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel_v3", "datacheck", "interactive", "ask_delete=OFF"]
        )
        dc_dat_txt = open(dc_dat_p, "r", encoding="utf-8", errors="replace").read() if os.path.isfile(dc_dat_p) else ""
        assert dc_rc == 0 and "***ERROR" not in dc_dat_txt and "FATAL ERRORS" not in dc_dat_txt, (
            "J1 datacheck failed:\n%s\n%s" % (dc_out[-800:], dc_dat_txt[-1200:])
        )

        sl_rc, sl_w, sl_out = run_abaqus_cmd(
            wdir, ["job=" + job, "user=f42_mixed_uel_v3", "cpus=1", "interactive", "ask_delete=OFF"]
        )
    else:
        dc_dat_txt = open(dc_dat_p, "r", encoding="utf-8", errors="replace").read() if os.path.isfile(dc_dat_p) else ""

    sta_p = os.path.join(wdir, job + ".sta")
    sta_txt = open(sta_p, "r", encoding="utf-8", errors="replace").read() if os.path.isfile(sta_p) else ""
    assert "COMPLETED SUCCESSFULLY" in sta_txt, "J1 solve did not complete:\n%s" % (sta_txt[-800:],)

    z_u12_by_key = extract_odb_zero_u12_nids(os.path.join(wdir, job + ".odb"))
    audit = v3.audit_chronological_v3_run(
        wdir,
        job,
        NODES,
        QUADS,
        TRIS,
        PROPS_MAT,
        H_INIT,
        LB_INIT_MAP,
        UB_INIT_MAP,
        stat_tol=crit["stationarity_inf_max_kNmm"],
        phi_tol=crit["projection_residual_inf_max_kNmm"],
        mech_tol=crit["mechanical_nodal_equilibrium_inf_max_kN"],
        feas_tol=crit["damage_feasibility_tolerance"],
        free_mech_dofs_fn=free_mech_mask_9node,
        pen_c=1.0,
        is_riks=False,
        require_completed=True,
        verified_zero_u12_nids_by_key=z_u12_by_key,
    )

    # Compare EVERY accepted increment against independent Package 301 solve_box_pdas reference
    # AND full 18-DOF mechanical equilibrium (R_u - RF = 0)
    dat_path = os.path.join(wdir, job + ".dat")
    u12_blocks = {(b["step"], b["increment"]): b["values"] for b in v3.parse_all_node_print_blocks_from_dat(dat_path, ("U1", "U2"))}
    rf_blocks = {(b["step"], b["increment"]): b["values"] for b in v3.parse_all_node_print_blocks_from_dat(dat_path, ("RF1", "RF2"))}

    h_cur_ref = dict(H_INIT)
    enriched_incs = []
    for inc_rec in audit["increments"]:
        key = (inc_rec["step"], inc_rec["increment"])
        z_u12 = z_u12_by_key.get(key, set())
        if not audit_only:
            pass
        u_by_nid = {
            nid: ([u12_blocks[key][nid]["U1"], u12_blocks[key][nid]["U2"]] if nid in u12_blocks[key] else ([0.0, 0.0] if nid in z_u12 else (_ for _ in ()).throw(KeyError(nid))))
            for nid in sorted(NODES)
        }
        d_by_nid = inc_rec["d_by_nid"]
        lam_by_nid = inc_rec["lam_by_nid"]
        lb_used = inc_rec["lb_used"]

        asm = v3.assemble_combined_system_residuals(
            NODES, QUADS, TRIS, PROPS_MAT, u_by_nid, d_by_nid, h_cur_ref, lb_used, UB_INIT_MAP, lam_by_nid, pen_c=1.0
        )
        rf_vec = np.array([val for nid in sorted(NODES) for val in (rf_blocks[key][nid]["RF1"], rf_blocks[key][nid]["RF2"])], dtype=np.float64)
        full_18dof_eq_inf = float(np.max(np.abs(asm["r_u_global"] - rf_vec)))

        nids, _, k_sp, f_vec = v3.assemble_phase_system(MESH, asm["h_trial"], l0=PROPS_MAT[0], Gc=PROPS_MAT[1])
        lb_arr = np.array([lb_used[n] for n in nids], dtype=np.float64)
        pdas_ref = v3.solve_box_pdas(k_sp, f_vec, lb_arr, np.ones(9))
        lam_pdas = pdas_ref["lam_upper"] - pdas_ref["lam_lower"]
        d_abq = np.array([d_by_nid[n] for n in nids], dtype=np.float64)
        lam_abq = np.array([lam_by_nid[n] for n in nids], dtype=np.float64)
        d_diff_pdas = float(np.max(np.abs(d_abq - pdas_ref["d"])))
        lam_diff_pdas = float(np.max(np.abs(lam_abq - lam_pdas)))

        inc_pass = (
            inc_rec["pass"]
            and full_18dof_eq_inf <= crit["mechanical_nodal_equilibrium_inf_max_kN"]
            and d_diff_pdas <= crit["reference_damage_difference_max"]
            and lam_diff_pdas <= crit["reference_multiplier_difference_max_kNmm"]
        )
        rec_out = dict(inc_rec)
        rec_out["full_18dof_mech_rf_eq_inf_kN"] = full_18dof_eq_inf
        rec_out["d_diff_vs_pdas301"] = d_diff_pdas
        rec_out["lam_diff_vs_pdas301_kNmm"] = lam_diff_pdas
        rec_out["j1_increment_pass"] = bool(inc_pass)
        enriched_incs.append(rec_out)
        if inc_rec["pass"]:
            h_cur_ref = asm["h_trial"]

    ev_sub = os.path.join(EVID_DIR, "j1_constrained_static")
    os.makedirs(ev_sub, exist_ok=True)
    for src, dst_name in [
        (inp_p, job + ".inp"),
        (sta_p, job + "_sta.txt"),
        (dat_path, job + "_dat.txt"),
        (dc_dat_p, job + "_DC_dat.txt"),
        (os.path.join(wdir, "uel_energy_balance.csv"), job + "_uel_energy_balance.csv"),
        (os.path.join(wdir, "uel_u5_state_audit.csv"), job + "_uel_u5_state_audit.csv"),
        (os.path.join(wdir, "uel_commit_rollback_audit.csv"), job + "_uel_commit_rollback_audit.csv"),
    ]:
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(ev_sub, dst_name))

    all_steps_seen = sorted(set(r["step"] for r in enriched_incs))
    j1_pass = (
        audit["completed_successfully"]
        and all_steps_seen == [1, 2, 3]
        and all(r["j1_increment_pass"] for r in enriched_incs)
    )
    out = {
        "stage": "J1_constrained_STATIC_reference",
        "job_name": job,
        "inp_sha256": v3.compute_sha256(inp_p),
        "uel_v3_sha256": v3.compute_sha256(v3.UEL_V3_PATH),
        "datacheck_wall_s": round(dc_w, 3),
        "solve_wall_s": round(sl_w, 3),
        "units": v3.PHYSICAL_UNITS,
        "criteria": crit,
        "completed_successfully": audit["completed_successfully"],
        "steps_completed": all_steps_seen,
        "increment_count": len(enriched_incs),
        "j1_pass": bool(j1_pass),
        "increments": enriched_incs,
    }
    os.makedirs(os.path.dirname(OUT_J1_JSON), exist_ok=True)
    with open(OUT_J1_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)

    print("J1_RESULT:", "PASS" if j1_pass else "FAIL", "incs=", len(enriched_incs), "steps=", all_steps_seen)
    for r in enriched_incs:
        print(
            "  S%d I%d stat=%.3e phi=%.3e mech_free=%.3e eq18=%.3e feas=%.3e d_pdas=%.3e lam_pdas=%.3e pass=%s"
            % (
                r["step"], r["increment"], r["stationarity_inf"], r["phi_inf"],
                r["mech_free_inf"], r["full_18dof_mech_rf_eq_inf_kN"], r["feasibility_violation"],
                r["d_diff_vs_pdas301"], r["lam_diff_vs_pdas301_kNmm"], r["j1_increment_pass"],
            )
        )
    return 0 if j1_pass else 2


if __name__ == "__main__":
    raise SystemExit(main())
