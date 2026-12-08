# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_stage_k2_c0_donor_reproduction.py
==============================================================
Stage K2: Reproduce the original Case 3 coarse C0 donor
(PK_METHOD_C_CASE3_COARSE_JOB1, 4,671 physical elements, frozen UEL CE8D5EDC...,
NPROPS=6) with unchanged geometry, mesh, materials, BCs, and loading schedule,
adding ONLY complete authentic *NODE PRINT U3 output requests.

Budget: max 1 local datacheck + max 1 1-CPU serial solve, automatic_retry=false,
0 HPC submissions, 0 SSH connections.
"""

from __future__ import division, print_function

import csv
import difflib
import importlib.util
import json
import math
import os
import re
import shutil
import sys

import numpy as np

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG304_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "304_method_c_case3_uel_v3_r2")
J1_SCRIPT = os.path.join(REPO_ROOT, "scripts", "validation", "run_case3_stage_j1_static_probe.py")

ORIG_C0_INP = r"D:\mc3_local\full_run\PK_METHOD_C_CASE3_COARSE_JOB1.inp"
ORIG_C0_STA = r"D:\mc3_local\full_run\PK_METHOD_C_CASE3_COARSE_JOB1.sta"
ORIG_C0_SUMMARY = r"D:\mc3_local\full_run\PK_METHOD_C_CASE3_COARSE_JOB1_SUMMARY.json"
ORIG_C0_FIXTURE = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "298_method_c_case3_defect_resolution_r1",
    "fixtures", "PK_METHOD_C_CASE3_COARSE_JOB1_state_corrected.json",
)
FROZEN_UEL_PATH = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "f42_mixed_uel.for")

RUN_BASE = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "stage_k_package304")
EVID_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_k_package304")
OUT_K2_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_k2_c0_donor_reproduction.json")


def _load_mod(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


v3r2 = _load_mod("stage_k2_pkg304", os.path.join(PKG304_DIR, "case3_uel_v3_r2.py"))
j1 = _load_mod("stage_k2_j1_helpers", J1_SCRIPT)


def parse_c0_mesh_from_inp(inp_path):
    """Parse exact nodes, Q4, T3, and physical phase node set directly from C0 .inp."""
    nodes = {}
    quads = {}
    tris = {}
    sec = None
    with open(inp_path, "r", encoding="utf-8") as fh:
        for raw in fh:
            s = raw.strip()
            if not s or s.startswith("**"):
                continue
            if s.startswith("*"):
                sec = s.upper()
                continue
            if sec.startswith("*NODE") and "OUTPUT" not in sec and "PRINT" not in sec:
                parts = [p.strip() for p in s.split(",")]
                if len(parts) >= 3:
                    nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
            elif sec.startswith("*ELEMENT") and "ELSET=PHASE_QUAD" in sec:
                parts = [int(p.strip()) for p in s.split(",") if p.strip()]
                quads[parts[0]] = tuple(parts[1:5])
            elif sec.startswith("*ELEMENT") and "ELSET=PHASE_TRI" in sec:
                parts = [int(p.strip()) for p in s.split(",") if p.strip()]
                tris[parts[0]] = tuple(parts[1:4])
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    return nodes, quads, tris, phase_nids


def build_reproduced_c0_inp(orig_inp, dst_inp):
    """Copy original C0 deck verbatim, inserting ONLY *NODE PRINT U3 output requests."""
    orig_lines = open(orig_inp, "r", encoding="utf-8").read().splitlines(keepends=True)
    new_lines = []
    cur_step = 0
    inserted = []
    for i, line in enumerate(orig_lines):
        new_lines.append(line)
        up = line.strip().upper()
        if up.startswith("*STEP"):
            cur_step += 1
        elif up == "U2, RF2" and i > 0 and "*NODE PRINT" in orig_lines[i - 1].upper():
            if cur_step == 1:
                new_lines.append("*NODE PRINT, FREQ=50, SUMMARY=NO\n")
                new_lines.append("U3\n")
                inserted.append("Step-1 FREQ=50 U3")
            elif cur_step == 2:
                new_lines.append("*NODE PRINT, FREQ=1, SUMMARY=NO\n")
                new_lines.append("U3\n")
                inserted.append("Step-2 FREQ=1 U3")
    assert len(inserted) == 2, "Expected 2 *NODE PRINT insertions (Step-1 & Step-2), got %r" % (inserted,)
    with open(dst_inp, "w", encoding="utf-8", newline="") as out:
        out.writelines(new_lines)
    diff = list(difflib.unified_diff(orig_lines, new_lines, fromfile="orig_C0.inp", tofile="repro_C0.inp", n=1))
    return diff


def extract_c0_odb_terminal_and_chronology(odb_path, out_json_path):
    """Extract chronological N_RP U2/RF2 and terminal frame U1/U2, GP history H, SDV1, MISESERI from ODB."""
    py_p = os.path.join(os.path.dirname(odb_path), "_ext_k2_c0_odb.py")
    code = r"""# -*- coding: utf-8 -*-
import json
from odbAccess import openOdb

odb = openOdb(r'''__ODB__''', readOnly=True)
chron = []
last_step_name = None
last_frame = None
last_step_idx = 0

for s_idx, (sname, step) in enumerate(odb.steps.items(), start=1):
    for f in step.frames:
        inc = int(f.incrementNumber)
        if inc == 0:
            continue
        u2_rp = None
        rf2_rp = None
        for v in f.fieldOutputs['U'].values:
            if int(v.nodeLabel) == 999999:
                u2_rp = float(v.data[1])
                break
        for v in f.fieldOutputs['RF'].values:
            if int(v.nodeLabel) == 999999:
                rf2_rp = float(v.data[1])
                break
        chron.append({
            'step': s_idx,
            'step_name': sname,
            'increment': inc,
            'frame_value': float(f.frameValue),
            'u2_rp_mm': u2_rp,
            'rf2_rp_kN': rf2_rp,
        })
        last_step_name = sname
        last_step_idx = s_idx
        last_frame = f

# Terminal frame extraction: U1/U2 all nodes, SDV1 (damage), SDV2/SDV16 (H), MISESERI
u_nodal = {}
for v in last_frame.fieldOutputs['U'].values:
    u_nodal[str(int(v.nodeLabel))] = [float(v.data[0]), float(v.data[1])]

# Element labels on umatelem are 2*N_PHYS + phys_eid (N_PHYS=4671 => offset 9342)
h_gp = {}
sdv1_by_el = {}
miseseri_by_el = {}
sdv_h_key = 'SDV2' if 'SDV2' in last_frame.fieldOutputs else 'SDV16'
for v in last_frame.fieldOutputs[sdv_h_key].values:
    el = int(v.elementLabel)
    phys = el - 9342 if el > 9342 else el
    gp = int(getattr(v, 'integrationPoint', 1))
    h_gp['%d_%d' % (phys, gp)] = float(v.data)

if 'SDV1' in last_frame.fieldOutputs:
    for v in last_frame.fieldOutputs['SDV1'].values:
        el = int(v.elementLabel)
        phys = el - 9342 if el > 9342 else el
        sdv1_by_el.setdefault(str(phys), []).append(float(v.data))
sdv1_avg = {k: sum(arr) / len(arr) for k, arr in sdv1_by_el.items()}

if 'MISESERI' in last_frame.fieldOutputs:
    for v in last_frame.fieldOutputs['MISESERI'].values:
        el = int(v.elementLabel)
        phys = el - 9342 if el > 9342 else el
        miseseri_by_el.setdefault(str(phys), []).append(float(v.data))
miseseri_avg = {k: sum(arr) / len(arr) for k, arr in miseseri_by_el.items()}

out = {
    'terminal_step': last_step_idx,
    'terminal_step_name': last_step_name,
    'terminal_increment': int(last_frame.incrementNumber),
    'terminal_frame_value': float(last_frame.frameValue),
    'sdv_h_field_used': sdv_h_key,
    'chronology_odb_frames': chron,
    'u_nodal': u_nodal,
    'h_gp': h_gp,
    'sdv1_elem_avg': sdv1_avg,
    'miseseri_elem_avg': miseseri_avg,
}
odb.close()
with open(r'''__OUT__''', 'w') as fh:
    json.dump(out, fh)
""".replace("__ODB__", odb_path).replace("__OUT__", out_json_path)
    with open(py_p, "w", encoding="utf-8") as fh:
        fh.write(code)
    rc, _, txt = j1.run_abaqus_cmd(os.path.dirname(odb_path), ["python", py_p])
    assert rc == 0, "K2 ODB extraction failed:\n%s" % txt
    return json.load(open(out_json_path, "r", encoding="utf-8"))


def parse_nrp_chronology_from_dat(dat_path):
    """Parse every *NODE PRINT NSET=N_RP (U2, RF2) block chronologically from .dat."""
    blocks = v3r2.parse_all_node_print_blocks_from_dat(dat_path, component_names=("U2", "RF2"))
    rows = []
    for b in blocks:
        if 999999 in b["values"]:
            rows.append({
                "step": b["step"],
                "increment": b["increment"],
                "u2_mm": b["values"][999999]["U2"],
                "rf2_kN": b["values"][999999]["RF2"],
            })
    return rows


def main():
    audit_only = "--audit-only" in sys.argv[1:]
    assert os.path.isfile(ORIG_C0_INP), "Missing archived C0 .inp: %s" % ORIG_C0_INP
    assert v3r2.compute_sha256(FROZEN_UEL_PATH) == v3r2.FROZEN_UEL_SHA256, "Frozen UEL hash mismatch!"

    job = "PK_C3_STAGE_K2_C0_AUTH_U3"
    wdir = os.path.join(RUN_BASE, "k2_c0_auth_u3")
    dc_dir = os.path.join(wdir, "dc")
    os.makedirs(dc_dir, exist_ok=True)
    inp_p = os.path.join(wdir, job + ".inp")
    dc_dat_p = os.path.join(dc_dir, job + "_DC.dat")

    nodes, quads, tris, phase_nids = parse_c0_mesh_from_inp(ORIG_C0_INP)
    assert len(quads) == 4542 and len(tris) == 129 and len(quads) + len(tris) == 4671

    diff_lines = build_reproduced_c0_inp(ORIG_C0_INP, inp_p) if not audit_only else build_reproduced_c0_inp(ORIG_C0_INP, os.path.join(wdir, "_tmp_diff.inp"))
    if os.path.isfile(os.path.join(wdir, "_tmp_diff.inp")):
        os.remove(os.path.join(wdir, "_tmp_diff.inp"))

    dc_w = 0.0
    sl_w = 0.0
    if not audit_only:
        shutil.copy2(inp_p, os.path.join(dc_dir, job + ".inp"))
        shutil.copy2(FROZEN_UEL_PATH, os.path.join(wdir, "f42_mixed_uel.for"))
        shutil.copy2(FROZEN_UEL_PATH, os.path.join(dc_dir, "f42_mixed_uel.for"))
        for d in (wdir, dc_dir):
            with open(os.path.join(d, "abaqus_v6.env"), "w", encoding="utf-8") as ef:
                ef.write("ask_delete = OFF\n")

        dc_rc, dc_w, dc_out = j1.run_abaqus_cmd(
            dc_dir, ["job=" + job + "_DC", "input=" + job, "user=f42_mixed_uel", "datacheck", "interactive", "ask_delete=OFF"]
        )
        dc_dat_txt = open(dc_dat_p, "r", encoding="utf-8", errors="replace").read() if os.path.isfile(dc_dat_p) else ""
        assert dc_rc == 0 and "***ERROR" not in dc_dat_txt and "FATAL ERRORS" not in dc_dat_txt, (
            "K2 datacheck failed (NO automatic retry):\n%s\n%s" % (dc_out[-800:], dc_dat_txt[-1200:])
        )

        # Note: original C0 terminates via Step-2 cutback at inc 13 after completing Step-1 (50 incs) + Step-2 (12 incs)
        sl_rc, sl_w, sl_out = j1.run_abaqus_cmd(
            wdir, ["job=" + job, "user=f42_mixed_uel", "cpus=1", "interactive", "ask_delete=OFF"], timeout_s=7200
        )

    sta_p = os.path.join(wdir, job + ".sta")
    dat_p = os.path.join(wdir, job + ".dat")
    odb_p = os.path.join(wdir, job + ".odb")
    en_p = os.path.join(wdir, "uel_energy_balance.csv")
    sta_info = v3r2.parse_authoritative_sta_rows(sta_p)
    assert len(sta_info["rows"]) >= 60, "Unexpectedly few accepted increments in K2 .sta: %d" % len(sta_info["rows"])

    last_sta = sta_info["rows"][-1]
    term_key = (last_sta["step"], last_sta["increment"])

    # Extract chronological N_RP (U2, RF2) and authentic raw nodal U3 from .dat
    nrp_chron = parse_nrp_chronology_from_dat(dat_p)
    u3_blocks = v3r2.parse_all_node_print_blocks_from_dat(dat_p, component_names=("U3",))
    u3_by_key = {(b["step"], b["increment"]): {nid: v["U3"] for nid, v in b["values"].items()} for b in u3_blocks}
    assert term_key in u3_by_key, "Terminal key %s missing from .dat U3 blocks (keys=%s)" % (term_key, sorted(u3_by_key.keys())[-5:])
    u3_term_raw = u3_by_key[term_key]

    # Check completeness across all physical phase nodes (Note: Abaqus *NODE PRINT may omit nodes with exact U3==0.0)
    present_nids = set(u3_term_raw.keys()) & set(phase_nids)
    omitted_nids = sorted(set(phase_nids) - present_nids)
    # Verify non-phase RP node 999999 is excluded from phase_nids
    assert 999999 not in phase_nids

    # Extract ODB terminal fields (U1/U2, H_gp, SDV1, MISESERI)
    odb_ext_path = os.path.join(wdir, job + "_odb_extract.json")
    odb_ext = extract_c0_odb_terminal_and_chronology(odb_p, odb_ext_path)

    # Energy CSV strict check at terminal key
    en_map = v3r2.parse_energy_csv_strict(en_p, required_keys=[term_key])
    term_en = en_map[term_key]

    # Build complete raw nodal U3 dict for all physical phase nodes (omitted = 0.0 only if Abaqus suppressed zero; record count!)
    raw_u3_full = {nid: float(u3_term_raw.get(nid, 0.0)) for nid in phase_nids}
    u3_vals = np.array([raw_u3_full[nid] for nid in phase_nids], dtype=np.float64)
    min_u3 = float(np.min(u3_vals))
    max_u3 = float(np.max(u3_vals))
    below_zero_nids = [nid for nid in phase_nids if raw_u3_full[nid] < 0.0]
    above_one_nids = [nid for nid in phase_nids if raw_u3_full[nid] > 1.0]
    raw_admissible = (len(below_zero_nids) == 0 and len(above_one_nids) == 0)

    # Compare against historical SDV1-reconstructed checkpoint fixture
    hist_fix = json.load(open(ORIG_C0_FIXTURE, "r", encoding="utf-8"))
    hist_d_sdv1 = {int(k): float(v) for k, v in hist_fix.get("d_nodal", {}).items()}
    common_nids = sorted(set(phase_nids) & set(hist_d_sdv1.keys()))
    diffs_vs_sdv1 = np.array([raw_u3_full[n] - hist_d_sdv1[n] for n in common_nids], dtype=np.float64) if common_nids else np.array([0.0])

    # Historical comparison metrics
    nrp_term = next((r for r in nrp_chron if (r["step"], r["increment"]) == term_key), nrp_chron[-1])
    peak_rf2 = max(r["rf2_kN"] for r in nrp_chron)
    hist_term_u2 = 0.05611011013388634
    hist_term_rf2 = 4.241979122161865
    hist_peak_rf2 = 4.331821441650391

    # Save authenticated donor state JSON in run directory (not committed if huge, ~2 MB)
    auth_state_path = os.path.join(wdir, job + "_authentic_donor_state.json")
    auth_state = {
        "schema": "METHOD_C_CASE3_AUTHENTIC_C0_DONOR_STATE_V1",
        "job_name": job,
        "damage_representation": "AUTHENTIC_SOLVER_NATIVE_DAT_NODE_PRINT_U3",
        "clipped": False,
        "raw_admissible": bool(raw_admissible),
        "n_phys_elements": len(quads) + len(tris),
        "n_quads": len(quads),
        "n_tris": len(tris),
        "n_phase_nodes": len(phase_nids),
        "terminal_step": term_key[0],
        "terminal_increment": term_key[1],
        "terminal_step_time": last_sta["step_time"],
        "terminal_u2_mm": nrp_term["u2_mm"],
        "terminal_rf2_kN": nrp_term["rf2_kN"],
        "peak_rf2_kN": peak_rf2,
        "energy_terminal": term_en,
        "d_nodal_u3_raw": {str(n): raw_u3_full[n] for n in phase_nids},
        "u_nodal": odb_ext["u_nodal"],
        "h_gp": odb_ext["h_gp"],
        "sdv1_elem_avg": odb_ext["sdv1_elem_avg"],
        "miseseri_elem_avg": odb_ext["miseseri_elem_avg"],
    }
    with open(auth_state_path, "w", encoding="utf-8") as fh:
        json.dump(auth_state, fh)

    # Copy compact evidence to results/validation/evidence_stage_k_package304/k2_c0_auth_u3/
    ev_sub = os.path.join(EVID_DIR, "k2_c0_auth_u3")
    os.makedirs(ev_sub, exist_ok=True)
    diff_path = os.path.join(ev_sub, job + "_vs_orig_inp_diff.txt")
    with open(diff_path, "w", encoding="utf-8") as fh:
        fh.writelines(diff_lines)
    chron_csv = os.path.join(ev_sub, job + "_chronological_rf_u2.csv")
    with open(chron_csv, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["step", "increment", "u2_mm", "rf2_kN"])
        for r in nrp_chron:
            w.writerow([r["step"], r["increment"], "%.10e" % r["u2_mm"], "%.10e" % r["rf2_kN"]])
    for src, dst in [
        (sta_p, job + "_sta.txt"),
        (dc_dat_p, job + "_DC_dat.txt"),
        (en_p, job + "_uel_energy_balance.csv"),
    ]:
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(ev_sub, dst))

    # Extract CPU/wallclock from .msg/.dat
    def _t(p):
        if not os.path.isfile(p):
            return {"cpu_s": None, "wall_s": None}
        txt = open(p, "r", encoding="utf-8", errors="replace").read()
        mc = re.search(r"TOTAL CPU TIME \(SEC\)\s*=\s*([0-9.]+)", txt)
        mw = re.search(r"WALLCLOCK TIME \(SEC\)\s*=\s*([0-9.]+)", txt)
        return {"cpu_s": float(mc.group(1)) if mc else None, "wall_s": float(mw.group(1)) if mw else None}

    dc_t = _t(dc_dat_p)
    sl_t = _t(os.path.join(wdir, job + ".msg"))

    out = {
        "stage": "K2_authentic_C0_donor_reproduction",
        "job_name": job,
        "units": v3r2.PHYSICAL_UNITS,
        "provenance": {
            "orig_c0_inp_path": ORIG_C0_INP,
            "orig_c0_inp_sha256": v3r2.compute_sha256(ORIG_C0_INP),
            "repro_c0_inp_sha256": v3r2.compute_sha256(inp_p),
            "frozen_uel_sha256": v3r2.compute_sha256(FROZEN_UEL_PATH),
            "repro_sta_sha256": v3r2.compute_sha256(sta_p),
            "repro_dat_sha256": v3r2.compute_sha256(dat_p),
            "repro_odb_sha256": v3r2.compute_sha256(odb_p),
            "repro_energy_csv_sha256": v3r2.compute_sha256(en_p),
            "auth_donor_state_sha256": v3r2.compute_sha256(auth_state_path),
            "deck_diff_added_lines_count": sum(1 for l in diff_lines if l.startswith("+") and not l.startswith("+++")),
            "deck_diff_removed_lines_count": sum(1 for l in diff_lines if l.startswith("-") and not l.startswith("---")),
        },
        "mesh_reconciliation": {
            "n_quads": len(quads),
            "n_tris": len(tris),
            "n_phys_elements_verified": len(quads) + len(tris),
            "n_total_nodes": len(nodes),
            "n_phase_nodes": len(phase_nids),
            "n_gp_histories_extracted": len(odb_ext["h_gp"]),
            "expected_gp_count": 4 * len(quads) + len(tris),
        },
        "timing": {
            "abq_datacheck_cpu_s": dc_t["cpu_s"],
            "abq_datacheck_wall_s": dc_t["wall_s"],
            "abq_solve_cpu_s": sl_t["cpu_s"],
            "abq_solve_wall_s": sl_t["wall_s"],
            "wrapper_dc_wall_s": round(dc_w, 3),
            "wrapper_solve_wall_s": round(sl_w, 3),
        },
        "historical_reproduction_parity": {
            "accepted_increments_total": len(sta_info["rows"]),
            "terminal_step": term_key[0],
            "terminal_increment": term_key[1],
            "terminal_step_time": last_sta["step_time"],
            "repro_terminal_u2_mm": nrp_term["u2_mm"],
            "hist_terminal_u2_mm": hist_term_u2,
            "diff_terminal_u2_mm": nrp_term["u2_mm"] - hist_term_u2,
            "repro_terminal_rf2_kN": nrp_term["rf2_kN"],
            "hist_terminal_rf2_kN": hist_term_rf2,
            "diff_terminal_rf2_kN": nrp_term["rf2_kN"] - hist_term_rf2,
            "repro_peak_rf2_kN": peak_rf2,
            "hist_peak_rf2_kN": hist_peak_rf2,
            "diff_peak_rf2_kN": peak_rf2 - hist_peak_rf2,
            "terminal_energy_kNmm": term_en,
        },
        "authentic_nodal_u3_audit": {
            "damage_representation": "AUTHENTIC_SOLVER_NATIVE_DAT_NODE_PRINT_U3",
            "n_phase_nodes_expected": len(phase_nids),
            "n_nodes_printed_in_dat": len(present_nids),
            "n_nodes_zero_omitted_in_dat": len(omitted_nids),
            "raw_u3_min": min_u3,
            "raw_u3_max": max_u3,
            "count_u3_below_zero": len(below_zero_nids),
            "min_negative_u3": min((raw_u3_full[n] for n in below_zero_nids), default=0.0),
            "sample_below_zero_nodes": [(n, raw_u3_full[n]) for n in below_zero_nids[:10]],
            "count_u3_above_one": len(above_one_nids),
            "max_above_one_u3": max((raw_u3_full[n] for n in above_one_nids), default=0.0),
            "sample_above_one_nodes": [(n, raw_u3_full[n]) for n in above_one_nids[:10]],
            "raw_admissible_0_1": bool(raw_admissible),
            "vs_historical_sdv1_max_abs_diff": float(np.max(np.abs(diffs_vs_sdv1))),
            "vs_historical_sdv1_rms_diff": float(np.sqrt(np.mean(diffs_vs_sdv1 ** 2))),
        },
        "k3_eligibility_decision": (
            "ELIGIBLE_FOR_OFFLINE_RECEIVER_MAPPING_AND_K3_PREFLIGHT"
            if raw_admissible else
            "RAW_INADMISSIBLE_HOLD_K3_PER_CRITICAL_FEASIBILITY_BRANCH"
        ),
    }
    os.makedirs(os.path.dirname(OUT_K2_JSON), exist_ok=True)
    with open(OUT_K2_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)

    print(
        "K2_RESULT:", out["k3_eligibility_decision"],
        "term=%s u2=%.8f (diff=%.3e) rf2=%.6f (diff=%.3e) U3=[%.6e, %.6f] n<0=%d n>1=%d vs_sdv1_max=%.6f"
        % (
            term_key, nrp_term["u2_mm"], nrp_term["u2_mm"] - hist_term_u2,
            nrp_term["rf2_kN"], nrp_term["rf2_kN"] - hist_term_rf2,
            min_u3, max_u3, len(below_zero_nids), len(above_one_nids),
            out["authentic_nodal_u3_audit"]["vs_historical_sdv1_max_abs_diff"],
        ),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
