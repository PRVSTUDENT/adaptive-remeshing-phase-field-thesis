# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_stage_n2_n3_pkg312.py
==================================================
CLI entrypoint for Package 312 (Method C Case 3 N2/N3 HPC pipeline):
  --prepare-n2 : Verifies authentic N1 imfd026 donor, generates causal F1852
                 conformal N2 receiver mesh, performs state + GP history transfer,
                 serializes 16-digit HP N2 deck, generates Compute Cluster 2019
                 PBS scripts & manifest, and creates N1->N2 figures (0 HPC jobs).
"""

from __future__ import division, print_function

import argparse
import importlib.util
import json
import os
import sys

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG312_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc")
SRC_DIR = os.path.join(PKG312_DIR, "src")
N2_PKG_DIR = os.path.join(PKG312_DIR, "n2_package")
EVID_N1_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n1_imfd026_r1")
OUT_N1_REG_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_n1_c0_constr_imfd026_r1.json")
OUT_N2_PREP_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_n2_pkg312_readiness.json")
OUT_FIG_DIR = os.path.join(REPO_ROOT, "results", "figures", "method_c_case3_n2")

if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from state_transfer_and_deck import (
    EXPECTED_N1_INP_SHA256,
    EXPECTED_N1_NPZ_SHA256,
    EXPECTED_SHARED_GP_SHA256,
    EXPECTED_UEL_V3_R2_SHA256,
    build_receiver_cycle_package,
    compute_sha256,
)
from hpc_controller import (
    Case3SequentialCampaignController,
    REMOTE_RUN_DIR_DEFAULT,
    generate_n1_to_n2_figures,
    write_n2_hpc_bundle,
)


def register_n1_imfd026_provenance():
    """Verify and register the retrieved imfd026 N1 workstation run & independent review."""
    req_files = {
        "npz": (os.path.join(EVID_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR_terminal_donor_state.npz"), EXPECTED_N1_NPZ_SHA256),
        "inp": (os.path.join(EVID_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR.inp"), EXPECTED_N1_INP_SHA256),
        "scientific_audit": (os.path.join(EVID_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR_scientific_audit.json"), "025B66006F808CFAE3C9EE698E45262A9008B3178763A30969C24648505F6F93"),
        "chronological_csv": (os.path.join(EVID_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR_chronological_audit.csv"), "B40E021BED9F040F00AAB2C74553D142F44C9B27EDBC569AD6E0C7F00C20C6FE"),
        "independent_review": (os.path.join(EVID_N1_DIR, "independent_review.json"), "4204E680363C85F12FA8E02894C168FB7D47D259933D3BAD4E1EAAFCC4A1E1DB"),
        "damage_seed_elements": (os.path.join(EVID_N1_DIR, "damage_seed_elements.json"), "325E7874ECA31765C40D6335673142553CE5D668DAD34EFACF8EE83235B6D63E"),
    }
    verified = {}
    for key, (fpath, exp) in req_files.items():
        if not os.path.isfile(fpath):
            raise FileNotFoundError("Missing N1 artifact %s: %s" % (key, fpath))
        act = compute_sha256(fpath)
        if act != exp:
            raise ValueError("N1 artifact %s hash mismatch: %s != %s" % (key, act, exp))
        verified[key] = {"path": os.path.relpath(fpath, REPO_ROOT).replace("\\", "/"), "sha256": act}

    sci = json.load(open(req_files["scientific_audit"][0], "r", encoding="utf-8"))
    ind = json.load(open(req_files["independent_review"][0], "r", encoding="utf-8"))
    seeds = json.load(open(req_files["damage_seed_elements"][0], "r", encoding="utf-8"))

    reg = {
        "schema": "STAGE_N1_IMFD026_PROVENANCE_RECORD_V1",
        "experiment": "N1_C0_CONSTR_ROTATION_CONTROL_R1",
        "reservation_id": "RES-IMFD026-N1-SOLVE-20261208-003",
        "host": "imfd026",
        "package": "311_r1_method_c_case3_university_workstation_portable",
        "uel_sha256": EXPECTED_UEL_V3_R2_SHA256,
        "automated_classification": sci["classification"],
        "independent_classification": ind["classification"],
        "independent_n2_execution_authorized": ind["n2_execution_authorized"],
        "verified_artifacts": verified,
        "solver_summary": sci["solver_resources_and_timing"],
        "terminal_summary": sci["terminal_summary"],
        "independent_checks": {
            "accepted_commit_keys": ind["accepted_commit_keys"],
            "unique_nodes_per_commit": ind["unique_nodes_per_commit"],
            "unique_gp_per_commit": ind["unique_gp_per_commit"],
            "max_FIL_commit_d_diff": ind["max_FIL_commit_d_diff"],
            "max_FIL_commit_lambda_diff": ind["max_FIL_commit_lambda_diff"],
            "max_LB_recurrence_diff": ind["max_LB_recurrence_diff"],
            "max_terminal_NPZ_H_diff": ind["max_terminal_NPZ_H_diff"],
            "min_d_minus_running_lower_bound": ind["min_d_minus_running_lower_bound"],
            "min_H_increment": ind["min_H_increment"],
            "max_raw_damage_below_zero": ind["max_raw_damage_below_zero"],
            "max_raw_damage_above_one": ind["max_raw_damage_above_one"],
            "diagnostic_seed_elements_count": len(seeds["elements"]),
            "energy_diagnostic": ind["energy_diagnostic"],
            "limitations": ind["limitations"],
        },
        "cumulative_pbs_submissions_preserved": 113,
    }
    os.makedirs(os.path.dirname(OUT_N1_REG_JSON), exist_ok=True)
    with open(OUT_N1_REG_JSON, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(reg, fh, indent=2)
    return reg


def run_prepare_n2():
    n1_reg = register_n1_imfd026_provenance()
    donor_inp = os.path.join(EVID_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR.inp")
    donor_npz = os.path.join(EVID_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR_terminal_donor_state.npz")
    seeds_json = json.load(open(os.path.join(EVID_N1_DIR, "damage_seed_elements.json"), "r", encoding="utf-8"))

    pkg = build_receiver_cycle_package(
        donor_inp_path=donor_inp,
        donor_npz_path=donor_npz,
        out_dir=N2_PKG_DIR,
        job_name="PK_C3_STAGE_N2_C1_CONSTR",
        expected_npz_sha256=EXPECTED_N1_NPZ_SHA256,
        expected_inp_sha256=EXPECTED_N1_INP_SHA256,
        donor_e_elas_kNmm=n1_reg["terminal_summary"]["e_elas_kNmm"],
        donor_e_frac_kNmm=n1_reg["terminal_summary"]["e_frac_kNmm"],
        delta_u2_mm=0.01,
        l0_mm=0.285,
        h_bg_mm=2.0,
        max_levels=2,
    )

    # Explicitly assert 55 diagnostic seed elements match F1852 d >= 0.5 set identically
    f1852_seeds = sorted(pkg["f1852_causal_remeshing"]["seed_core_elements_ge_05"])
    if f1852_seeds != sorted(seeds_json["elements"]):
        raise RuntimeError("F1852 core seed elements != independent audit 55 diagnostic seeds!")

    hpc = write_n2_hpc_bundle(N2_PKG_DIR, remote_run_dir=REMOTE_RUN_DIR_DEFAULT)
    figs = generate_n1_to_n2_figures(
        donor_inp_path=donor_inp,
        donor_npz_path=donor_npz,
        recv_audit_json_path=pkg["audit_json_path"],
        recv_state_npz_path=pkg["transferred_state_npz"]["path"],
        recv_inp_path=pkg["receiver_deck_N0_DECK_01"]["inp_path"],
        out_fig_dir=OUT_FIG_DIR,
    )

    # Package 312 manifest
    pkg_files = {}
    for root_dir, _, files in os.walk(PKG312_DIR):
        for fn in sorted(files):
            if fn in ("PACKAGE_MANIFEST.json",) or "__pycache__" in root_dir or fn.endswith(".pyc"):
                continue
            fp = os.path.join(root_dir, fn)
            rel = os.path.relpath(fp, PKG312_DIR).replace("\\", "/")
            pkg_files[rel] = compute_sha256(fp)
    pkg_manifest = {
        "package": "312_method_c_case3_n2_n3_hpc",
        "execution_status": "N2_R3_OFFLINE_PREPARED_AWAITING_MUSE_REVIEW_FOR_COMPUTE_CLUSTER_2019",
        "cumulative_pbs_submissions_preserved": 114,
        "new_pbs_submissions_added": 0,
        "reference_uel_sha256": EXPECTED_UEL_V3_R2_SHA256,
        "shared_gp_engine_sha256": EXPECTED_SHARED_GP_SHA256,
        "files": pkg_files,
    }
    pkg_man_path = os.path.join(PKG312_DIR, "PACKAGE_MANIFEST.json")
    with open(pkg_man_path, "w", encoding="utf-8", newline="\n") as pm:
        json.dump(pkg_manifest, pm, indent=2)

    # Machine-readable R2 marking, transfer, mesh quality & binary byte/SHA-256 evidence (REV312-R1-B08)
    from conformal_f1852_remesher import evaluate_f1852_marking
    import numpy as np
    sl_mod = __import__("hpc_controller").sl
    dm_mesh = sl_mod.parse_case3_mesh_and_sets_from_inp(donor_inp)
    d_npz_arr = np.load(donor_npz)
    d_map_arr = {int(n): float(v) for n, v in zip(d_npz_arr["phase_nids"], d_npz_arr["d_term"])}
    f1852_full = evaluate_f1852_marking(dm_mesh["nodes"], dm_mesh["quads"], dm_mesh["tris"], d_map_arr, l0_mm=0.285, h_bg_mm=2.0)

    def _finfo(rel_p):
        ap = os.path.join(REPO_ROOT, rel_p)
        return {"path": rel_p.replace("\\", "/"), "bytes": os.path.getsize(ap), "sha256": compute_sha256(ap)}

    mech_ev = {
        "schema": "STAGE_N2_PKG312_R2_MACHINE_EVIDENCE_V1",
        "f1852_marking_membership": {
            "seed_elements_ge_05_count": len(f1852_full["seed_core_elements_ge_05"]),
            "seed_elements_ge_05": [int(x) for x in f1852_full["seed_core_elements_ge_05"]],
            "pass1_marked_elements_count": len(f1852_full["marked_elements"]),
            "pass1_marked_elements": [int(x) for x in f1852_full["marked_elements"]],
            "marked_seed_count": len(set(f1852_full["seed_core_elements_ge_05"]) & set(f1852_full["marked_elements"])),
            "marked_buffer_count": len(set(f1852_full["marked_elements"]) - set(f1852_full["seed_core_elements_ge_05"])),
            "fine_seed_not_marked_count": len(set(f1852_full["seed_core_elements_ge_05"]) - set(f1852_full["marked_elements"])),
        },
        "receiver_mesh_quality": pkg["f1852_causal_remeshing"]["receiver_quality_summary"],
        "gp_transfer_audit": pkg["state_transfer_verification"]["transfer_manifest"]["gp_transfer_audit"],
        "common_point_L0": pkg["state_transfer_verification"]["transfer_manifest"]["common_point_sampled_audit_L0_COMMONPOINT_01_03"],
        "verified_binary_and_visual_assets": [
            _finfo("results/validation/evidence_stage_n1_imfd026_r1/PK_C3_STAGE_N1_C0_CONSTR_terminal_donor_state.npz"),
            _finfo("results/validation/evidence_stage_n1_imfd026_r1/PK_C3_STAGE_N1_C0_CONSTR.inp"),
            _finfo("models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for"),
            _finfo("scripts/state_transfer/isoparametric_gp_transfer.py"),
            _finfo("models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_package/PK_C3_STAGE_N2_C1_CONSTR_transferred_state.npz"),
            _finfo("models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_package/PK_C3_STAGE_N2_C1_CONSTR.inp"),
            _finfo("results/figures/method_c_case3_n2/fig_n1_to_n2_mesh_refinement_comparison.png"),
            _finfo("results/figures/method_c_case3_n2/fig_n2_f1852_marking_and_gp_transfer.png"),
        ],
    }
    mech_out_p = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_n2_pkg312_r2_machine_evidence.json")
    with open(mech_out_p, "w", encoding="utf-8", newline="\n") as mf:
        json.dump(mech_ev, mf, indent=2)

    readiness = {
        "schema": "STAGE_N2_PKG312_READINESS_V1",
        "n1_provenance_record": os.path.relpath(OUT_N1_REG_JSON, REPO_ROOT).replace("\\", "/"),
        "machine_evidence_json": os.path.relpath(mech_out_p, REPO_ROOT).replace("\\", "/"),
        "machine_evidence_sha256": compute_sha256(mech_out_p),
        "n1_seeds_verified_exact_55_of_55": True,
        "package_manifest_path": os.path.relpath(pkg_man_path, REPO_ROOT).replace("\\", "/"),
        "package_manifest_sha256": compute_sha256(pkg_man_path),
        "n2_batch_manifest_path": os.path.relpath(hpc["manifest_path"], REPO_ROOT).replace("\\", "/"),
        "n2_batch_manifest_sha256": hpc["manifest_sha256"],
        "n2_audit_json_path": os.path.relpath(pkg["audit_json_path"], REPO_ROOT).replace("\\", "/"),
        "n2_audit_json_sha256": pkg["audit_json_sha256"],
        "n2_inp_sha256": pkg["receiver_deck_N0_DECK_01"]["validation"]["inp_sha256"],
        "donor_canonical_mesh_sha256": pkg["f1852_causal_remeshing"]["donor_mesh_audit_M3_MESH_02"]["canonical_mesh_sha256"],
        "receiver_canonical_mesh_sha256": pkg["f1852_causal_remeshing"]["receiver_mesh_audit_M3_MESH_02"]["canonical_mesh_sha256"],
        "figures": {
            k: {"path": os.path.relpath(v["path"], REPO_ROOT).replace("\\", "/"), "sha256": v["sha256"]}
            for k, v in figs.items()
        },
        "new_pbs_submissions_added": 0,
        "cumulative_pbs_submissions_preserved": 114,
    }
    with open(OUT_N2_PREP_JSON, "w", encoding="utf-8", newline="\n") as rfh:
        json.dump(readiness, rfh, indent=2)
    print(json.dumps(readiness, indent=2))
    return readiness


def main(argv=None):
    ap = argparse.ArgumentParser(description="Package 312 Case 3 N2/N3 HPC Runner")
    ap.add_argument("--prepare-n2", action="store_true", help="Verify N1, build N2 conformal receiver, transfer state, HPC scripts & figures")
    args = ap.parse_args(argv)
    if args.prepare_n2:
        run_prepare_n2()
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
