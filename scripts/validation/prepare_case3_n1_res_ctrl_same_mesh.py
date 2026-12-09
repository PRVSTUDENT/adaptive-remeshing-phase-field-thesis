# -*- coding: utf-8 -*-
"""
Prepare Matched Same-Mesh Continuation Control (`N1_RES_MATCHED_SAME_MESH_CONTINUATION_CONTROL`)
from the authenticated live 1427007.mmaster02 Cycle 1 causal donor (Step 2 Increment 800,
chronological sequence index 801, ZERO future frames).

Purpose:
  Isolate the influence of non-matching Cycle 2 remeshing (N1_RES -> N2_RES) from
  the intrinsic RIKS continuation and coupled history evolution under the exact same
  physical loading schedule (Step-1-Hold du2=0.0 + Step-2-Advance RIKS du2=+0.025 mm,
  riks_init_arc=0.02, riks_max_arc=0.05, INC=450) and frozen UEL 244B5A2C...

Zero PBS submissions executed here; preparation only.
"""

from __future__ import division, print_function

import hashlib
import json
import os
import shutil
import sys
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

PKG312_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc")
PKG312_SRC = os.path.join(PKG312_DIR, "src")
if PKG312_SRC not in sys.path:
    sys.path.insert(0, PKG312_SRC)

import state_transfer_and_deck as std  # noqa: E402
import hpc_controller as ctrl  # noqa: E402
from scripts.validation.prepare_case3_r5_incr_u_candidates import (  # noqa: E402
    _save_state_npz,
    _validate_incr_u_inp_strict,
)
from scripts.validation import probe_case3_stage_n2_physics as probe  # noqa: E402

sl = std.sl

PROPS_MAT = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
EXPECTED_DONOR_INP_SHA256 = "6E241C5D7BFD7DDC265FBFB63DE752C43F21381B273EAC2B822D4787AE05F74C"
EXPECTED_DONOR_NPZ_SHA256 = "C7088C943E9270BD20E6F1BB162552AD39FC9E99F887E34625008906CF52C3D6"
EXPECTED_UEL_SHA256 = "244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696"

DONOR_INP = os.path.join(PKG312_DIR, "n1_res_adaptive", "PK_C3_N1_RES_INCR_U.inp")
DONOR_NPZ = os.path.join(
    REPO_ROOT,
    "results",
    "validation",
    "evidence_stage_n2_1427007_n1_res_solve",
    "PK_C3_N1_RES_INCR_U_causal_checkpoint_state_r1.npz",
)
UEL_INCR_SRC = os.path.join(PKG312_SRC, "f42_mixed_uel_v3_r2_incr_u.for")
OUT_DIR = os.path.join(PKG312_DIR, "n1_res_ctrl_same_mesh")


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def build_n1_res_ctrl_same_mesh(historical_cumulative_pbs_submissions=127):
    os.makedirs(OUT_DIR, exist_ok=True)
    donor_inp_sha = _sha256_file(DONOR_INP)
    donor_npz_sha = _sha256_file(DONOR_NPZ)
    if donor_inp_sha != EXPECTED_DONOR_INP_SHA256:
        raise ValueError(f"Donor INP SHA256 mismatch: {donor_inp_sha} != {EXPECTED_DONOR_INP_SHA256}")
    if donor_npz_sha != EXPECTED_DONOR_NPZ_SHA256:
        raise ValueError(f"Donor NPZ SHA256 mismatch: {donor_npz_sha} != {EXPECTED_DONOR_NPZ_SHA256}")

    uel_dst = os.path.join(OUT_DIR, "f42_mixed_uel_v3_r2_incr_u.for")
    shutil.copy2(UEL_INCR_SRC, uel_dst)
    uel_sha = _sha256_file(uel_dst)
    if uel_sha != EXPECTED_UEL_SHA256:
        raise ValueError(f"UEL SHA256 mismatch: {uel_sha} != {EXPECTED_UEL_SHA256}")

    dm = sl.parse_case3_mesh_and_sets_from_inp(DONOR_INP)
    dz = np.load(DONOR_NPZ)
    all_nids = [int(x) for x in dz["all_nids"]]
    phase_nids = [int(x) for x in dz["phase_nids"]]
    u_by_nid = {all_nids[i]: (float(dz["u_term"][i, 0]), float(dz["u_term"][i, 1])) for i in range(len(all_nids))}
    d_by_nid = {phase_nids[i]: float(dz["d_term"][i]) for i in range(len(phase_nids))}
    lb_by_nid = {phase_nids[i]: float(dz["lb_term"][i]) for i in range(len(phase_nids))}
    lam_by_nid = {phase_nids[i]: float(dz["lam_term"][i]) for i in range(len(phase_nids))}
    h_gp = {(int(dz["gp_eids"][i]), int(dz["gp_kpts"][i])): float(dz["h_term"][i]) for i in range(len(dz["gp_eids"]))}
    u2_hold = float(dz["terminal_u2_mm"])
    rf2_donor = float(dz["terminal_rf2_kN"])

    donor_dict = {
        "mesh": dm,
        "terminal_u2_mm": u2_hold,
        "terminal_rf2_kN": rf2_donor,
    }

    inp_out = os.path.join(OUT_DIR, "PK_C3_N1_CTRL_INCR_U.inp")
    npz_out = os.path.join(OUT_DIR, "PK_C3_N1_CTRL_INCR_U_transferred_state.npz")
    ub1 = {n: 1.0 for n in phase_nids}
    steps = std.build_incremental_u_step_lines_validated(
        delta_u2_mm=0.025,
        rp_nid=int(dm["nsets"]["N_RP"][0]),
        advance_inc_limit=450,
        riks_init_arc=0.02,
        riks_max_arc=0.05,
    )
    std.write_case3_incr_u_deck_hp(
        inp_out,
        dm["nodes"],
        dm["quads"],
        dm["tris"],
        dm["nsets"],
        dm["equations"],
        PROPS_MAT,
        h_gp,
        steps,
        u_base_by_nid=u_by_nid,
        d_base_by_nid=d_by_nid,
        lb_by_nid=lb_by_nid,
        ub_by_nid=ub1,
        lam_base_by_nid=lam_by_nid,
        hold_u2_mm=u2_hold,
        heading="PK_C3_N1_CTRL_INCR_U: MATCHED SAME-MESH CONTINUATION CONTROL FROM N1_RES 1427007 (2,800)",
    )
    _save_state_npz(
        npz_out,
        dm["nodes"],
        phase_nids,
        u_by_nid,
        d_by_nid,
        lb_by_nid,
        lam_by_nid,
        h_gp,
        donor_dict,
        d_base_by_nid=d_by_nid,
    )

    n_phys = len(dm["quads"]) + len(dm["tris"])
    val = _validate_incr_u_inp_strict(inp_out, n_phys, len(phase_nids))

    # Offline same-mesh Hold identity verification
    aud0 = sl.audit_full_geometry_case3_increment(
        dm["nodes"],
        dm["quads"],
        dm["tris"],
        dm["nsets"],
        PROPS_MAT,
        {n: list(u_by_nid[n]) for n in dm["nodes"]},
        {n: (0.0, 0.0) for n in dm["nodes"]},
        d_by_nid,
        lam_by_nid,
        h_gp,
        lb_by_nid,
        ub1,
        d_prev_by_nid=d_by_nid,
        pen_c=1.0,
    )
    mod = probe.build_sparse_model(dm["nodes"], dm["quads"], dm["tris"], dm["nsets"], PROPS_MAT)
    es = probe.eval_state(mod, probe._u_arr_from_nid_map(mod, u_by_nid), probe._arr_from_nid_map(mod, d_by_nid), h_gp)

    hpc_bundle = ctrl.write_n2_hpc_bundle(
        OUT_DIR,
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_312_case3_n1_res_ctrl_same_mesh",
        dc_job_id="M1_MC_C3_N1_CTRL_DC",
        solve_job_id="M1_MC_C3_N1_CTRL_SOLVE",
        inp_name="PK_C3_N1_CTRL_INCR_U.inp",
        uel_src_path=UEL_INCR_SRC,
        adapter="mode1-case3-methodc-incr-u-v1",
        hypothesis=(
            "Unchanged N1_RES 12,208-element matched same-mesh continuation control from 1427007.mmaster02 "
            "Step-2 Inc-800 (seq=801, u2=0.046783 mm, RF2=3.446433 kN) with matched Step-1-Hold (du2=0) "
            "and Step-2-Advance RIKS (du2=+0.025 mm, max_arc=0.05, INC=450) reproduces exact Hold identity "
            "and isolates pure mesh-continuation effects without remeshing refinement."
        ),
        dc_job_stem="PK_C3_N1_CTRL_INCR_U_DC",
        solve_job_stem="PK_C3_N1_CTRL_INCR_U",
        manifest_filename="M1_MC_C3_N1_CTRL_AUTHORIZATION.json",
        historical_cumulative_pbs_submissions=int(historical_cumulative_pbs_submissions),
        solve_walltime_hours=4,
        acceptance_text=(
            "Same-mesh N1_RES continuation control from 1427007 Step-2 Inc-800 (12,208 elems, frozen UEL 244B5A2C...): "
            "Step-1-Hold must reproduce donor u2=0.0467831527177997 mm and RF2=3.446433099921937 kN identically "
            "(formal <=5% gate, expected <0.01%), all 7 residual gates, exact [0,1] bounds, and Step-2-Advance RIKS "
            "(du2=+0.025 mm, max_arc=0.05, INC=450) baseline without adaptive remeshing."
        ),
        dc_purpose="Case 3 N1_RES matched same-mesh continuation control datacheck (1 CPU, 16 GB, 1 h)",
        solve_purpose="Case 3 N1_RES matched same-mesh continuation control Hold + RIKS Advance solve (1 CPU, 16 GB, 4 h)",
    )

    audit = {
        "schema": "PKG312_N1_RES_MATCHED_SAME_MESH_CONTROL_PREP_V1",
        "donor_pbs_job_id": "1427007.mmaster02",
        "donor_step_inc": [2, 800],
        "donor_chronological_sequence_index": 801,
        "donor_inp_sha256": donor_inp_sha,
        "donor_npz_sha256": donor_npz_sha,
        "uel_sha256": uel_sha,
        "n_elems": n_phys,
        "n_quads": len(dm["quads"]),
        "n_tris": len(dm["tris"]),
        "n_phase_nodes": len(phase_nids),
        "n_gps": len(h_gp),
        "hold_u2_mm": u2_hold,
        "donor_rf2_kN": rf2_donor,
        "eval_state_rf2_kN": float(es["rf2_kN"]),
        "eval_state_rf2_diff_pct": float(100.0 * (float(es["rf2_kN"]) - rf2_donor) / rf2_donor),
        "eval_state_ru_free_max_kN": float(es["ru_free_max_kN"]),
        "t0_audit": {
            "max_free_mech_residual_kN": float(aud0["max_free_mech_residual_kN"]),
            "mpc_kinematic_err_mm": float(aud0["mpc_kinematic_err_mm"]),
            "stationarity_inf_kNmm": float(aud0["stationarity_inf_kNmm"]),
            "phi_inf_kNmm": float(aud0["phi_inf_kNmm"]),
            "feasibility_violation": float(aud0["feasibility_violation"]),
        },
        "deck_validation": val,
        "npz_sha256": _sha256_file(npz_out),
        "manifest_path": os.path.relpath(hpc_bundle["manifest_path"], REPO_ROOT).replace("\\", "/"),
        "manifest_sha256": hpc_bundle["manifest_sha256"],
        "submission_authorized": False,
        "preparation_only": True,
    }
    audit_path = os.path.join(OUT_DIR, "n1_res_ctrl_preparation_audit.json")
    with open(audit_path, "w", encoding="utf-8") as af:
        json.dump(audit, af, indent=2)
    print(json.dumps(audit, indent=2))
    return audit


if __name__ == "__main__":
    build_n1_res_ctrl_same_mesh()
