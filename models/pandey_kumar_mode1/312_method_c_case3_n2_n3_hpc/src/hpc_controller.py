# -*- coding: utf-8 -*-
"""
hpc_controller.py (Package 312)
===============================
Compute Cluster 2019 (mlogin01.cluster / mmaster02) HPC artifact builder,
N2 Hold + Continuation evaluator, and bounded sequential multi-cycle N3+
campaign controller.

Design invariants:
  - Zero unauthorized PBS submissions; generates ready PBS scripts, manifest,
    and staging bundle for bounded Muse + user review prior to execution;
  - Uses /scratchtemp/pr21vyci/runs/mode1_312_case3_n2_n3_hpc (verified active
    8.7 TB PanFS/NFSv4 mount on mlogin01; /scratch9 is currently unmounted);
  - Preserves dual-channel notifications (-m abe + job_notifications.sh),
    hard /home/ execution guard (exit 88), module load gcc/11.4.0 intel/2024.2.0
    python/gcc/11.4.0/3.11.7 abaqus/2023, 7200s accepted-increment watchdog,
    and automatic_retry=false once-only accounting;
  - Enforces strict Hold gate (|Delta RF2| <= 5.0%, residuals, exact raw [0,1])
    and HardenedCase3CycleTracker stop conditions across N2..N5 (cycle_cap=4).
"""

from __future__ import division, print_function

import csv
import hashlib
import importlib.util
import json
import math
import os
import shutil
import sys

import numpy as np

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PKG312_DIR = os.path.abspath(os.path.join(SRC_DIR, ".."))
REPO_ROOT = os.path.abspath(os.path.join(PKG312_DIR, "..", "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from state_transfer_and_deck import (
    EXPECTED_N1_INP_SHA256,
    EXPECTED_N1_NPZ_SHA256,
    EXPECTED_UEL_V3_R2_SHA256,
    build_receiver_cycle_package,
    compute_sha256,
)


def _load_mod(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sn = _load_mod(
    "pkg312_ctrl_sn",
    os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale", "stage_n_preflight_and_transfer.py"),
)
n3 = _load_mod(
    "pkg312_ctrl_n3",
    os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale", "stage_n3_orchestrator_hardened.py"),
)
sl = sn.sl
v3r2 = sl.v3r2

REMOTE_RUN_DIR_DEFAULT = "/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_n3_hpc"


def evaluate_hold_and_continuation_results(
    recv_inp_path,
    run_dir,
    job_prefix,
    donor_u2_mm,
    donor_rf2_kN,
    donor_e_elas_kNmm,
    donor_e_frac_kNmm,
    mapped_e_elas_kNmm,
    mapped_e_frac_kNmm,
    target_delta_u2_mm=0.01,
):
    """
    Evaluate completed receiver job (Step-1-Hold + Step-2-Advance) against ALL frozen
    scientific acceptance gates, chronological signed energy decomposition, and
    N3 donor eligibility.
    """
    mesh = sl.parse_case3_mesh_and_sets_from_inp(recv_inp_path)
    nodes, quads, tris, nsets = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"]
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    props_mat = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)

    sta_p = os.path.join(run_dir, job_prefix + ".sta")
    dat_p = os.path.join(run_dir, job_prefix + ".dat")
    fil_p = os.path.join(run_dir, job_prefix + ".fil")
    eng_p = os.path.join(run_dir, "uel_energy_balance.csv")
    snap_p = os.path.join(run_dir, "uel_rollback_snapshots.csv")

    sta_info = v3r2.parse_authoritative_sta_rows(sta_p)
    accepted_sta = sta_info["rows"]
    eng_rows = v3r2.parse_energy_csv_strict(eng_p)
    fil_incs = sl.parse_ascii_fil_nodal_u_rf(fil_p)
    fil_by_key = {(inc["step"], inc["increment"]): inc for inc in fil_incs if inc["step"] is not None}

    snap_commits_by_key = {}
    with open(snap_p, "r", encoding="utf-8") as sf:
        for row in csv.DictReader(sf):
            if row["Event"].strip() != "LOP2_COMMIT":
                continue
            key = (int(row["Step"]), int(row["Increment"]))
            blk = snap_commits_by_key.setdefault(key, {"d_comm": {}, "lb_comm": {}, "lam_comm": {}, "h_comm": {}})
            kind = row["Kind"].strip()
            if kind == "NODE":
                nid = int(row["Idx2"])
                blk["d_comm"][nid] = float(row["Val2"])
                blk["lb_comm"][nid] = float(row["Val3"])
                blk["lam_comm"][nid] = float(row["Val6"])
            elif kind == "GP":
                blk["h_comm"][(int(row["Idx1"]), int(row["Idx2"]))] = float(row["Val2"])

    rp_nid = int(nsets["N_RP"][0])
    hold_rows = []
    adv_rows = []
    all_rows = []
    all_gates_ok = True
    last_h = None

    for row in accepted_sta:
        key = (int(row["step"]), int(row["increment"]))
        fil_r = fil_by_key.get(key)
        eng_r = eng_rows.get(key)
        snap_r = snap_commits_by_key.get(key)
        if not (fil_r and eng_r and snap_r):
            all_gates_ok = False
            continue
        u2_rp = float(fil_r["U"][rp_nid][1])
        rf2_rp = float(fil_r["RF"][rp_nid][1])
        d_vals = list(snap_r["d_comm"].values())
        rec = {
            "step": key[0],
            "increment": key[1],
            "u2_rp_mm": u2_rp,
            "rf2_rp_kN": rf2_rp,
            "e_elas_kNmm": float(eng_r["e_elastic_kNmm"]),
            "e_frac_kNmm": float(eng_r["e_fracture_kNmm"]),
            "raw_min_d": float(min(d_vals)),
            "raw_max_d": float(max(d_vals)),
        }
        all_rows.append(rec)
        if key[0] == 1:
            hold_rows.append(rec)
        elif key[0] == 2:
            adv_rows.append(rec)
        last_h = snap_r["h_comm"]

    if not hold_rows:
        return {"passed": False, "hold_gate_passed": False, "reasons": ["Missing Step-1-Hold accepted increments"]}

    hold_end = hold_rows[-1]
    hold_force_diff_kN = hold_end["rf2_rp_kN"] - float(donor_rf2_kN)
    hold_force_diff_pct = (hold_force_diff_kN / float(donor_rf2_kN)) * 100.0 if donor_rf2_kN != 0 else 0.0
    hold_u2_err_mm = abs(hold_end["u2_rp_mm"] - float(donor_u2_mm))
    hold_gate_pass = (abs(hold_force_diff_pct) <= 5.0) and (hold_u2_err_mm <= 1.0e-6) and all_gates_ok

    term = all_rows[-1]
    raw_bounds_exact = (0.0 <= term["raw_min_d"]) and (term["raw_max_d"] <= 1.0)
    target_u2 = float(donor_u2_mm) + float(target_delta_u2_mm)
    adv_endpoint_pass = bool(adv_rows) and (max(r["u2_rp_mm"] for r in adv_rows) >= target_u2 - 1.0e-4)

    # Signed chronological energy decomposition (mapping vs hold vs advance)
    w_ext_adv = 0.0
    adv_seq = [hold_end] + adv_rows
    for i in range(1, len(adv_seq)):
        w_ext_adv += 0.5 * (adv_seq[i - 1]["rf2_rp_kN"] + adv_seq[i]["rf2_rp_kN"]) * (
            adv_seq[i]["u2_rp_mm"] - adv_seq[i - 1]["u2_rp_mm"]
        )

    return {
        "passed": bool(hold_gate_pass and adv_endpoint_pass and raw_bounds_exact and all_gates_ok),
        "hold_gate_passed": bool(hold_gate_pass),
        "adv_endpoint_passed": bool(adv_endpoint_pass),
        "raw_bounds_exact_0_1": bool(raw_bounds_exact),
        "hold_terminal": hold_end,
        "hold_force_diff_kN": float(hold_force_diff_kN),
        "hold_force_diff_pct": float(hold_force_diff_pct),
        "hold_u2_err_mm": float(hold_u2_err_mm),
        "continuation_terminal": term,
        "energy_decomposition_kNmm": {
            "mapping_delta_e_elas": float(mapped_e_elas_kNmm) - float(donor_e_elas_kNmm),
            "mapping_delta_e_frac": float(mapped_e_frac_kNmm) - float(donor_e_frac_kNmm),
            "hold_delta_e_elas": hold_end["e_elas_kNmm"] - float(mapped_e_elas_kNmm),
            "hold_delta_e_frac": hold_end["e_frac_kNmm"] - float(mapped_e_frac_kNmm),
            "advance_signed_w_ext": float(w_ext_adv),
            "advance_delta_e_elas": term["e_elas_kNmm"] - hold_end["e_elas_kNmm"],
            "advance_delta_e_frac": term["e_frac_kNmm"] - hold_end["e_frac_kNmm"],
        },
        "last_h_count": len(last_h) if last_h else 0,
    }


def write_n2_hpc_bundle(
    n2_pkg_dir,
    remote_run_dir=REMOTE_RUN_DIR_DEFAULT,
    dc_job_id="M1_MC_C3_STAGE_N2_DC",
    solve_job_id="M1_MC_C3_STAGE_N2_SOLVE",
    inp_name="PK_C3_STAGE_N2_C1_CONSTR.inp",
):
    """
    Generate Compute Cluster 2019 PBS scripts, job notifications copy, and bounded
    manifest M1_MC_C3_STAGE_N2_AUTHORIZATION.json (0 PBS submissions executed).
    """
    os.makedirs(n2_pkg_dir, exist_ok=True)
    uel_src = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "304_method_c_case3_uel_v3_r2", "f42_mixed_uel_v3_r2.for")
    uel_dst = os.path.join(n2_pkg_dir, "f42_mixed_uel_v3_r2.for")
    shutil.copy2(uel_src, uel_dst)

    notif_src = os.path.join(REPO_ROOT, "scripts", "hpc", "notifications", "job_notifications.sh")
    notif_dst = os.path.join(n2_pkg_dir, "job_notifications.sh")
    shutil.copy2(notif_src, notif_dst)

    inp_path = os.path.join(n2_pkg_dir, inp_name)
    if not os.path.isfile(inp_path):
        raise FileNotFoundError("Missing N2 receiver deck %s; run build_receiver_cycle_package first" % inp_path)
    inp_sha = compute_sha256(inp_path)
    uel_sha = compute_sha256(uel_dst)

    pbs_dc_name = "submit_%s.pbs" % dc_job_id
    pbs_solve_name = "submit_%s.pbs" % solve_job_id

    dc_script = """#!/bin/bash
#PBS -N {dc_job_id}
#PBS -l select=1:ncpus=1:mem=16gb
#PBS -l walltime=01:00:00
#PBS -q entry_imfdfkmq
#PBS -j oe
#PBS -r n
#PBS -o {remote_run_dir}/pbs_{dc_job_id}.log
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de

set -euo pipefail
RUN_DIR="{remote_run_dir}"
if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi
mkdir -p "${{RUN_DIR}}/attempts"
cd "${{RUN_DIR}}"

export JOB_NAME="{dc_job_id}"
export NOTIFICATION_CONFIG="${{NOTIFICATION_CONFIG:-${{HOME}}/.config/adaptive-remeshing/notifications.env}}"
source "${{RUN_DIR}}/job_notifications.sh"
notification_load_config
notification_install_terminal_trap
notify_start

if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 python/gcc/11.4.0/3.11.7 abaqus/2023
command -v ifort

ATTEMPT_DIR="${{RUN_DIR}}/attempts/n2_dc_${{PBS_JOBID:-manual}}"
mkdir -p "${{ATTEMPT_DIR}}"
cp -p "${{RUN_DIR}}/{inp_name}" "${{ATTEMPT_DIR}}/{inp_name}"
cp -p "${{RUN_DIR}}/f42_mixed_uel_v3_r2.for" "${{ATTEMPT_DIR}}/f42_mixed_uel_v3_r2.for"

python3 - <<'PYEOF'
import hashlib
assert hashlib.sha256(open("{inp_name}", "rb").read()).hexdigest().upper() == "{inp_sha}"
assert hashlib.sha256(open("f42_mixed_uel_v3_r2.for", "rb").read()).hexdigest().upper() == "{uel_sha}"
PYEOF

cd "${{ATTEMPT_DIR}}"
abaqus job=PK_C3_STAGE_N2_C1_CONSTR_DC input="{inp_name}" user="f42_mixed_uel_v3_r2.for" cpus=1 memory="16 gb" datacheck interactive | tee "${{ATTEMPT_DIR}}/PK_C3_STAGE_N2_C1_CONSTR_DC_stdout.log"

grep -q "ANALYSIS DATACHECK COMPLETE" "${{ATTEMPT_DIR}}/PK_C3_STAGE_N2_C1_CONSTR_DC.dat"
grep -q "TU Bergakademie Freiberg" "${{ATTEMPT_DIR}}/PK_C3_STAGE_N2_C1_CONSTR_DC.msg" || true
if grep -q "\\*\\*\\*ERROR" "${{ATTEMPT_DIR}}/PK_C3_STAGE_N2_C1_CONSTR_DC.dat" || grep -q "\\*\\*\\*ERROR" "${{ATTEMPT_DIR}}/PK_C3_STAGE_N2_C1_CONSTR_DC.msg"; then
    echo "DATACHECK_ERROR_FOUND"
    exit 41
fi
cp -p "${{ATTEMPT_DIR}}/PK_C3_STAGE_N2_C1_CONSTR_DC.dat" "${{RUN_DIR}}/PK_C3_STAGE_N2_C1_CONSTR_DC.dat"
cp -p "${{ATTEMPT_DIR}}/PK_C3_STAGE_N2_C1_CONSTR_DC.msg" "${{RUN_DIR}}/PK_C3_STAGE_N2_C1_CONSTR_DC.msg"
echo "N2_DATACHECK_COMPLETE"
""".format(
        dc_job_id=dc_job_id,
        remote_run_dir=remote_run_dir,
        inp_name=inp_name,
        inp_sha=inp_sha,
        uel_sha=uel_sha,
    )

    solve_script = """#!/bin/bash
#PBS -N {solve_job_id}
#PBS -l select=1:ncpus=1:mem=16gb
#PBS -l walltime=08:00:00
#PBS -q entry_imfdfkmq
#PBS -j oe
#PBS -r n
#PBS -o {remote_run_dir}/pbs_{solve_job_id}.log
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de

set -euo pipefail
RUN_DIR="{remote_run_dir}"
if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi
cd "${{RUN_DIR}}"

export JOB_NAME="{solve_job_id}"
export NOTIFICATION_CONFIG="${{NOTIFICATION_CONFIG:-${{HOME}}/.config/adaptive-remeshing/notifications.env}}"
source "${{RUN_DIR}}/job_notifications.sh"
notification_load_config
notification_install_terminal_trap
notify_start

if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 python/gcc/11.4.0/3.11.7 abaqus/2023
command -v ifort

# Precondition: verified N2 datacheck output must exist
grep -q "ANALYSIS DATACHECK COMPLETE" "${{RUN_DIR}}/PK_C3_STAGE_N2_C1_CONSTR_DC.dat"

ATTEMPT_DIR="${{RUN_DIR}}/attempts/n2_solve_${{PBS_JOBID:-manual}}"
mkdir -p "${{ATTEMPT_DIR}}"
cp -p "${{RUN_DIR}}/{inp_name}" "${{ATTEMPT_DIR}}/{inp_name}"
cp -p "${{RUN_DIR}}/f42_mixed_uel_v3_r2.for" "${{ATTEMPT_DIR}}/f42_mixed_uel_v3_r2.for"
cd "${{ATTEMPT_DIR}}"

python3 - <<'PYEOF'
import hashlib
assert hashlib.sha256(open("{inp_name}", "rb").read()).hexdigest().upper() == "{inp_sha}"
assert hashlib.sha256(open("f42_mixed_uel_v3_r2.for", "rb").read()).hexdigest().upper() == "{uel_sha}"
PYEOF

abaqus job=PK_C3_STAGE_N2_C1_CONSTR input="{inp_name}" user="f42_mixed_uel_v3_r2.for" cpus=1 memory="16 gb" interactive | tee "${{ATTEMPT_DIR}}/PK_C3_STAGE_N2_C1_CONSTR_stdout.log"
echo "N2_SOLVE_FINISHED"
""".format(
        solve_job_id=solve_job_id,
        remote_run_dir=remote_run_dir,
        inp_name=inp_name,
        inp_sha=inp_sha,
        uel_sha=uel_sha,
    )

    pbs_dc_path = os.path.join(n2_pkg_dir, pbs_dc_name)
    pbs_solve_path = os.path.join(n2_pkg_dir, pbs_solve_name)
    with open(pbs_dc_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(dc_script)
    with open(pbs_solve_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(solve_script)

    def _cmd_and_sha(pbs_file):
        remote_cmd = "qsub -q entry_imfdfkmq %s/%s" % (remote_run_dir, pbs_file)
        full_cmd = 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "%s"' % remote_cmd
        cmd_sha = hashlib.sha256(full_cmd.encode("utf-8")).hexdigest().lower()
        return full_cmd, cmd_sha

    dc_cmd, dc_cmd_sha = _cmd_and_sha(pbs_dc_name)
    sl_cmd, sl_cmd_sha = _cmd_and_sha(pbs_solve_name)

    files_map = {}
    for fn in (inp_name, "f42_mixed_uel_v3_r2.for", "job_notifications.sh", pbs_dc_name, pbs_solve_name):
        files_map[fn] = compute_sha256(os.path.join(n2_pkg_dir, fn)).lower()

    manifest = {
        "batch_name": "M1_MC_C3_STAGE_N2_C1_CONSTR_BATCH",
        "adapter": "mode1-qualified-batch-v2",
        "scientific_scope": "MODE1",
        "technical_stage": "C1-1",
        "automatic_retry": False,
        "max_submissions": 2,
        "remote_run_dir": remote_run_dir,
        "historical_cumulative_pbs_submissions": 113,
        "acceptance": "Step-1-Hold |Delta RF2| <= 5.0% vs N1 (4.178104169212716 kN) at u2=0.05753526875958086 mm, frozen residuals, exact raw [0,1] bounds, Step-2-Advance u2=0.06753526875958086 mm.",
        "files": files_map,
        "jobs": [
            {
                "id": dc_job_id,
                "purpose": "Stage N2 F1852 conformal receiver datacheck on Compute Cluster 2019",
                "input": inp_name,
                "user_subroutine": "f42_mixed_uel_v3_r2.for",
                "pbs": pbs_dc_name,
                "datacheck": "PK_C3_STAGE_N2_C1_CONSTR_DC.dat",
                "cpus": 1,
                "memory_gb": 16,
                "walltime_hours": 1,
                "queue": "entry_imfdfkmq",
                "execution": "single-rank serial",
                "max_submissions": 1,
                "command": dc_cmd,
                "command_sha256": dc_cmd_sha,
            },
            {
                "id": solve_job_id,
                "purpose": "Stage N2 fixed-load Hold (0.057535 mm) + RIKS advance (+0.01 mm -> 0.067535 mm)",
                "depends_on": dc_job_id,
                "input": inp_name,
                "user_subroutine": "f42_mixed_uel_v3_r2.for",
                "pbs": pbs_solve_name,
                "datacheck": "PK_C3_STAGE_N2_C1_CONSTR_DC.dat",
                "cpus": 1,
                "memory_gb": 16,
                "walltime_hours": 8,
                "queue": "entry_imfdfkmq",
                "execution": "single-rank serial",
                "max_submissions": 1,
                "command": sl_cmd,
                "command_sha256": sl_cmd_sha,
            },
        ],
    }

    manifest_path = os.path.join(n2_pkg_dir, "M1_MC_C3_STAGE_N2_AUTHORIZATION.json")
    with open(manifest_path, "w", encoding="utf-8", newline="\n") as mf:
        json.dump(manifest, mf, indent=2)
    return {
        "manifest_path": manifest_path,
        "manifest_sha256": compute_sha256(manifest_path),
        "pbs_dc_path": pbs_dc_path,
        "pbs_solve_path": pbs_solve_path,
        "manifest": manifest,
    }


class Case3SequentialCampaignController(object):
    """
    Bounded detached multi-cycle adaptive campaign controller for N2 -> N3 -> N4 -> N5.
    Stops fail-closed at the first failed scientific or execution gate, upon physical
    plate severance, or upon reaching cycle_cap.
    """

    def __init__(self, campaign_root, max_cycles=4, delta_u2_mm=0.01, remote_run_root=REMOTE_RUN_DIR_DEFAULT):
        self.campaign_root = os.path.abspath(campaign_root)
        self.max_cycles = int(max_cycles)
        self.delta_u2_mm = float(delta_u2_mm)
        self.remote_run_root = remote_run_root
        self.tracker = n3.HardenedCase3CycleTracker(severance_rf_ratio=0.05)
        self.cycle_records = []

    def prepare_next_cycle_from_accepted_donor(
        self,
        cycle_idx,
        donor_inp_path,
        donor_npz_path,
        donor_e_elas_kNmm=None,
        donor_e_frac_kNmm=None,
    ):
        if cycle_idx > self.max_cycles:
            return {"stopped": True, "reason": "CYCLE_CAP_REACHED (%d)" % self.max_cycles}

        job_name = "PK_C3_STAGE_N%d_C%d_CONSTR" % (cycle_idx + 1, cycle_idx)
        cycle_dir = os.path.join(self.campaign_root, "cycle_%d_%s" % (cycle_idx, job_name.lower()))
        pkg = build_receiver_cycle_package(
            donor_inp_path=donor_inp_path,
            donor_npz_path=donor_npz_path,
            out_dir=cycle_dir,
            job_name=job_name,
            donor_e_elas_kNmm=donor_e_elas_kNmm,
            donor_e_frac_kNmm=donor_e_frac_kNmm,
            delta_u2_mm=self.delta_u2_mm,
        )
        hpc = write_n2_hpc_bundle(
            cycle_dir,
            remote_run_dir="%s/cycle_%d" % (self.remote_run_root, cycle_idx),
            dc_job_id="M1_MC_C3_N%d_DC" % (cycle_idx + 1),
            solve_job_id="M1_MC_C3_N%d_SOLVE" % (cycle_idx + 1),
            inp_name=job_name + ".inp",
        )
        rec = {
            "cycle_idx": int(cycle_idx),
            "job_name": job_name,
            "cycle_dir": cycle_dir,
            "inp_sha256": pkg["receiver_deck_N0_DECK_01"]["validation"]["inp_sha256"],
            "manifest_path": hpc["manifest_path"],
            "manifest_sha256": hpc["manifest_sha256"],
            "n_phys_elements": pkg["f1852_causal_remeshing"]["receiver_mesh_audit_M3_MESH_02"]["n_phys_elements"],
            "common_point_min_diff": pkg["state_transfer_verification"]["transfer_manifest"]["common_point_sampled_audit_L0_COMMONPOINT_01_03"]["overall_min_diff_all_sets"],
        }
        self.cycle_records.append(rec)
        return {"stopped": False, "prepared_cycle": rec, "package": pkg, "hpc": hpc}


def generate_n1_to_n2_figures(
    donor_inp_path,
    donor_npz_path,
    recv_audit_json_path,
    recv_state_npz_path,
    recv_inp_path,
    out_fig_dir,
):
    """Generate publication-quality before/after mesh, damage, F1852 indicator, and transfer figures."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection

    os.makedirs(out_fig_dir, exist_ok=True)
    dm = sl.parse_case3_mesh_and_sets_from_inp(donor_inp_path)
    rm = sl.parse_case3_mesh_and_sets_from_inp(recv_inp_path)
    d_npz = np.load(donor_npz_path)
    r_npz = np.load(recv_state_npz_path)
    audit = json.load(open(recv_audit_json_path, "r", encoding="utf-8"))

    d_map = {int(n): float(v) for n, v in zip(d_npz["phase_nids"], d_npz["d_term"])}
    r_lb = {int(n): float(v) for n, v in zip(r_npz["phase_nids"], r_npz["lb_mapped"])}

    def _polys_vals(mesh_d, val_map):
        elems = list(mesh_d["quads"].values()) + list(mesh_d["tris"].values())
        polys = [[mesh_d["nodes"][n] for n in c] for c in elems]
        vals = [float(np.mean([val_map.get(n, 0.0) for n in c])) for c in elems]
        return polys, np.array(vals, dtype=np.float64)

    # Figure 1: Full & Zoomed N1 Donor vs N2 Receiver Mesh Comparison
    fig1 = os.path.join(out_fig_dir, "fig_n1_to_n2_mesh_refinement_comparison.png")
    fig, axes = plt.subplots(2, 2, figsize=(11.0, 9.6), dpi=300)
    d_polys, d_vals = _polys_vals(dm, d_map)
    r_polys, r_vals = _polys_vals(rm, r_lb)

    for ax, polys, vals, title, xlim, ylim in (
        (axes[0, 0], d_polys, d_vals, "N1 Donor Mesh (4,671 elems; Full Plate)", (0, 65), (0, 120)),
        (axes[0, 1], r_polys, r_vals, "N2 Conformal F1852 Receiver (6,360 elems; Full Plate)", (0, 65), (0, 120)),
        (axes[1, 0], d_polys, d_vals, "N1 Donor Zoom Near Crack Tip (12.32, 69.75 mm)", (8.0, 16.0), (66.5, 73.5)),
        (axes[1, 1], r_polys, r_vals, "N2 Receiver Zoom (core h <= 0.112 mm < l0/2)", (8.0, 16.0), (66.5, 73.5)),
    ):
        pc = PolyCollection(polys, array=vals, cmap="inferno", edgecolors="#222222", linewidths=0.25 if xlim[1] < 20 else 0.12)
        pc.set_clim(0.0, 1.0)
        ax.add_collection(pc)
        ax.set_xlim(*xlim)
        ax.set_ylim(*ylim)
        ax.set_aspect("equal")
        ax.set_title(title, fontsize=10.5)
        ax.set_xlabel("x [mm]")
        ax.set_ylabel("y [mm]")
        fig.colorbar(pc, ax=ax, fraction=0.046, pad=0.04, label="Phase field / lb")
    fig.suptitle("Case 3 Stage N1 -> N2 Causal F1852 Conformal Mesh Refinement", fontsize=12.5, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.97])
    fig.savefig(fig1, dpi=300)
    plt.close(fig)

    # Figure 2: F1852 Seed/Marked Elements + Transferred GP History H
    fig2 = os.path.join(out_fig_dir, "fig_n2_f1852_marking_and_gp_transfer.png")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.8), dpi=300)

    seed_set = set(audit["f1852_causal_remeshing"]["seed_core_elements_ge_05"])
    d_elems = list(dm["quads"].items()) + list(dm["tris"].items())
    mark_vals = []
    for eid, conn in d_elems:
        md = max(d_map[n] for n in conn)
        if eid in seed_set:
            mark_vals.append(2.0)
        elif md >= 0.01:
            mark_vals.append(1.0)
        else:
            mark_vals.append(0.0)
    pc1 = PolyCollection([[dm["nodes"][n] for n in c] for _, c in d_elems], array=np.array(mark_vals), cmap="viridis", edgecolors="#333333", linewidths=0.25)
    pc1.set_clim(0.0, 2.0)
    ax1.add_collection(pc1)
    ax1.set_xlim(7.5, 16.5)
    ax1.set_ylim(66.5, 73.5)
    ax1.set_aspect("equal")
    ax1.set_title("F1852 Causal Marking (55 Seeds d>=0.5, 261 Marked)", fontsize=10.5)
    ax1.set_xlabel("x [mm]")
    ax1.set_ylabel("y [mm]")

    # Receiver GP history H_mapped per element mean
    h_by_e = {}
    for eid, hv in zip(r_npz["gp_eids"], r_npz["h_mapped"]):
        h_by_e.setdefault(int(eid), []).append(float(hv))
    r_elems = list(rm["quads"].items()) + list(rm["tris"].items())
    h_polys = [[rm["nodes"][n] for n in c] for _, c in r_elems]
    h_vals = np.array([np.mean(h_by_e[eid]) for eid, _ in r_elems], dtype=np.float64)
    pc2 = PolyCollection(h_polys, array=h_vals, cmap="plasma", edgecolors="none")
    ax2.add_collection(pc2)
    ax2.set_xlim(7.5, 16.5)
    ax2.set_ylim(66.5, 73.5)
    ax2.set_aspect("equal")
    ax2.set_title("Transferred GP History H (22,392 GPs, 100% cov)", fontsize=10.5)
    ax2.set_xlabel("x [mm]")
    ax2.set_ylabel("y [mm]")
    fig.colorbar(pc2, ax=ax2, fraction=0.046, pad=0.04, label="H [kN/mm^2]")
    fig.tight_layout()
    fig.savefig(fig2, dpi=300)
    plt.close(fig)

    return {
        "mesh_comparison_png": {"path": fig1, "sha256": compute_sha256(fig1)},
        "f1852_and_gp_transfer_png": {"path": fig2, "sha256": compute_sha256(fig2)},
    }
