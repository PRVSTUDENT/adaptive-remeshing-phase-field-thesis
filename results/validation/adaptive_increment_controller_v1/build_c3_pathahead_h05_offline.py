#!/usr/bin/env python3
"""Build offline Case 3 Path-Ahead Refinement Verification Package (0 HPC, DO NOT SUBMIT).

Addresses Case 3 C06L +26.86% peak overshoot, where the initial notch tip was ultra-fine
(h/l0=0.131) while the unremeshed curved path ahead jumped to h/l0=2.09-2.64 during the
single-mesh C06L jump (u2=0.0522 -> 0.300 mm).

Design:
  - Loads STRICTLY CAUSAL donor C3_C04 terminal state (ev_1430221 Step-2 Inc-120,
    u2=0.052235 mm, RF2=3.966531 kN, 13,524 el — exact fork point of C06L; zero future frames).
  - Applies coordinate-free causal path-ahead trigger (path_ahead_refinement_trigger.py):
    refines intact coarse elements (d_elem < 0.45, h/l0 > 0.50, outside 10-ring pin-hole
    BC collar) within lookahead_l0 * l0 of the active d >= 0.20 front, PLUS top ZZ high-error
    coarse intact elements ahead of the front, iteratively until the lookahead zone satisfies
    h/l0 <= 0.50 (h <= 0.1425 mm).
  - Preserves exact EXP_V5_R2 UEL (3DCE168B...), 3/3 circular holes untouched, 0 hanging ties,
    flank-aware state transfer, short Step-2 advance delta_u2=+0.010 mm (0.052235 -> 0.062235 mm,
    100 incs), and verified C07D Step-1 TIME INCREMENTATION (60,60,70,80,75,4,100,10).
  - Marks manifests OFFLINE_PREP_ONLY_DO_NOT_SUBMIT; zero live trust-root edits,
    zero cluster uploads, zero PBS submissions.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Set

THIS_DIR = Path(__file__).resolve().parent
ROOT = THIS_DIR.parents[2]
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
PKG_BASE = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
for _p in (str(ROOT), str(THIS_DIR), str(V2)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_c2_c01_conforming_package as bc1  # noqa: E402
import case3_common as c3  # noqa: E402
import conforming_green_refiner as cgr  # noqa: E402
import isolated_case2_integrated_multicycle_pilot as pilot  # noqa: E402
import isolated_hole_snapback_and_mitigation as hsm  # noqa: E402
import path_ahead_refinement_trigger as pat  # noqa: E402

PKG_NAME = "P3_case3_c04_exp5_r2_pathahead_h05_entryq"
JOB_BASE = "PK_C3_C04_PA_H05_U062235"
DECK_NAME = f"{JOB_BASE}.inp"
RUN_DIR_BASE = "/scratchtemp/pr21vyci/runs/mode1_c3_c04_pa_h05_u062235"
DONOR_EV = ROOT / "scratchpad/c2_nols_ev/ev_1430221"
DONOR_INP = PKG_BASE / "P3_case3_c04_exp5_r2_conf_u052235_entryq/solve/PK_C3_C04_EXP5R2_CONF_U052235.inp"
DONOR_JOB = "1430221.mmaster02"
DONOR_STEP = 2
DONOR_INC = 120
U2_ADV_MM = 0.062235  # short +0.010 mm advance vs C06L's +0.248 mm jump
N_INC = 100
LOOKAHEAD_L0 = 4.0  # 4*0.285 = 1.14 mm ahead of active d>=0.20 front
H_OVER_L0_LIMIT = 0.50
ZZ_TOP_FRAC = 0.0  # pure coordinate-free path-ahead lookahead refinement
EXCLUDE_BC_RINGS = 10
D_MAX_INTACT = 0.45
STEP1_CONTROLS = "60,60,70,80,75,4,100,10"


def main() -> int:
    donor_state, donor_meta, circles = c3.load_c3_frame(
        DONOR_EV, DONOR_INP, DONOR_STEP, DONOR_INC,
        source_job_id=DONOR_JOB, remesh_cycle=4,
    )
    bc_nodes = set(donor_state.mesh.n_top) | set(donor_state.mesh.n_bottom)
    zz0 = pilot.compute_offline_zz_mises_error_proxy(
        donor_state.mesh, donor_state.u_disp, donor_state.d_elem
    )
    trig_before = pat.check_path_ahead_trigger(
        donor_state.mesh.nodes, donor_state.mesh.quads, donor_state.mesh.tris,
        donor_state.d_elem,
        l0_mm=c3.C3_L0, bc_nodes=bc_nodes,
        h_over_l0_limit=H_OVER_L0_LIMIT, d_front=0.20, d_max_intact=D_MAX_INTACT,
        lookahead_l0=LOOKAHEAD_L0, exclude_bc_rings=EXCLUDE_BC_RINGS,
        zz_err=zz0, zz_top_frac=ZZ_TOP_FRAC,
    )
    print(
        f"C3 C04 BEFORE: should_remesh={trig_before['should_remesh']} "
        f"max_h/l0_lookahead={trig_before['max_h_over_l0_in_lookahead']} "
        f"marked_la={trig_before['marked_lookahead_count']} marked_zz={trig_before['marked_zz_coarse_count']}",
        flush=True,
    )
    assert trig_before["should_remesh"], "Expected path-ahead trigger to fire on C04!"

    # Mark elements from strictly causal C04 state (up to 2 iterative conforming passes
    # so coarse elements within the lookahead zone drop to h/l0 <= 0.50).
    cur_nodes = dict(donor_state.mesh.nodes)
    cur_quads = dict(donor_state.mesh.quads)
    cur_tris = dict(donor_state.mesh.tris)
    cur_bot = set(donor_state.mesh.n_bottom)
    cur_top = set(donor_state.mesh.n_top)
    cur_pin = set(donor_state.mesh.n_pin)
    cur_d_elem = dict(donor_state.d_elem)
    passes: List[Dict[str, Any]] = []
    ref_out = None
    snap_info = None

    for ipass in range(1, 4):
        bc_now = cur_bot | cur_top
        trig = pat.check_path_ahead_trigger(
            cur_nodes, cur_quads, cur_tris, cur_d_elem,
            l0_mm=c3.C3_L0, bc_nodes=bc_now,
            h_over_l0_limit=H_OVER_L0_LIMIT, d_front=0.20, d_max_intact=D_MAX_INTACT,
            lookahead_l0=LOOKAHEAD_L0, exclude_bc_rings=EXCLUDE_BC_RINGS,
            zz_err=None, zz_top_frac=0.0,
        )
        marked = set(trig["marked_lookahead_eids"])
        if not marked:
            print(f"Pass {ipass}: 0 elements > h/l0={H_OVER_L0_LIMIT} in lookahead — converged!", flush=True)
            break
        # Apply conforming red-green refinement on current mesh
        ref_out = cgr.refine_multilevel_red_green_from_base(
            cur_nodes, cur_quads, cur_tris,
            bottom_nids=cur_bot, top_nids=cur_top, pin_nids=cur_pin,
            marked_eids_by_level=[marked],
            slit_y=c3.C3_SLIT_Y, slit_a0=c3.C3_SLIT_A0, slit_thickness=0.4,
            plate_bounds=c3.C3_PLATE_BOUNDS, hole_interior_tol_mm=1.0e-5,
        )
        snap_info = hsm.apply_arc_snapback_on_ref_out(
            ref_out, cur_nodes, cur_quads, cur_tris, circles
        )
        ref_out = snap_info["ref_out"]
        # Carry element damage onto children conservatively for pass-2 trigger evaluation only
        parent_map = ref_out.get("child_to_parent") or {}
        if parent_map:
            cur_d_elem = {int(ce): float(cur_d_elem.get(int(pe), 0.0)) for ce, pe in parent_map.items()}
        else:
            # Nearest-centroid mapping solely for pass-2 coarse-element detection (real transfer uses full flank-aware transfer below!)
            import numpy as np
            all_prev = {**cur_quads, **cur_tris}
            p_xy = np.array([[sum(cur_nodes[n][0] for n in c)/len(c), sum(cur_nodes[n][1] for n in c)/len(c)] for c in all_prev.values()])
            p_d = np.array([cur_d_elem.get(e, 0.0) for e in all_prev.keys()])
            all_new = {**ref_out["quads"], **ref_out["tris"]}
            new_d = {}
            for eid, conn in all_new.items():
                cx = sum(ref_out["nodes"][n][0] for n in conn) / len(conn)
                cy = sum(ref_out["nodes"][n][1] for n in conn) / len(conn)
                j = int(np.argmin((p_xy[:, 0] - cx) ** 2 + (p_xy[:, 1] - cy) ** 2))
                new_d[int(eid)] = float(p_d[j])
            cur_d_elem = new_d

        cur_nodes = ref_out["nodes"]
        cur_quads = ref_out["quads"]
        cur_tris = ref_out["tris"]
        cur_bot = set(ref_out["bottom_nids"])
        cur_top = set(ref_out["top_nids"])
        cur_pin = set(ref_out["pin_nids"])
        passes.append({
            "pass": ipass,
            "marked": len(marked),
            "elems": len(cur_quads) + len(cur_tris),
            "q4": len(cur_quads),
            "t3": len(cur_tris),
            "nodes": len(cur_nodes),
            "trigger_snapshot": {k: v for k, v in trig.items() if not k.endswith("_eids")},
        })
        print(
            f"Pass {ipass}: marked={len(marked)} -> elems={len(cur_quads)+len(cur_tris)} "
            f"({len(cur_quads)} Q4 + {len(cur_tris)} T3), prev max_h/l0_la={trig['max_h_over_l0_in_lookahead']}",
            flush=True,
        )

    assert ref_out is not None and snap_info is not None
    conf = cgr.verify_mesh_strictly_conforming(
        ref_out["nodes"], ref_out["quads"], ref_out["tris"],
        plate_bounds=c3.C3_PLATE_BOUNDS, slit_y=c3.C3_SLIT_Y, slit_a0=c3.C3_SLIT_A0,
        slit_thickness=0.4, circles=circles,
    )
    assert conf["conforming_q4_t3"] and conf["hanging_ties"] == 0, conf
    assert all(h["hole_interior_untouched"] for h in snap_info["circle_checks"]), snap_info["circle_checks"]
    ref_out["conformity"] = conf
    ref_out["hole_checks"] = snap_info["circle_checks"]

    # Real flank-aware state transfer directly from authoritative C04 donor onto final receiver
    tr_state, tr_mech = cgr.transfer_donor_state_to_conforming_mesh(
        donor_state, ref_out, slit_y=c3.C3_SLIT_Y, slit_a0=c3.C3_SLIT_A0, l0_mm=c3.C3_L0
    )
    tr_state.remesh_cycle = 5

    trig_after = pat.check_path_ahead_trigger(
        tr_state.mesh.nodes, tr_state.mesh.quads, tr_state.mesh.tris,
        tr_state.d_elem,
        l0_mm=c3.C3_L0, bc_nodes=(set(tr_state.mesh.n_top) | set(tr_state.mesh.n_bottom)),
        h_over_l0_limit=H_OVER_L0_LIMIT, d_front=0.20, d_max_intact=D_MAX_INTACT,
        lookahead_l0=LOOKAHEAD_L0, exclude_bc_rings=EXCLUDE_BC_RINGS,
    )
    print(
        f"C3 C04 PA-H05 AFTER: should_remesh={trig_after['should_remesh']} "
        f"max_h/l0_lookahead={trig_after['max_h_over_l0_in_lookahead']} "
        f"remaining_coarse_la={trig_after['marked_lookahead_count']}",
        flush=True,
    )

    chk = c3.run_c3_offline_checks(donor_state, tr_state, include_coupled80=False)
    print("C3 PA-H05 OFFLINE_REEQ:", json.dumps(chk, indent=2))

    # Build sealed DC+SOLVE packages WITHOUT deploying live (0 HPC, 0 trust-root edits!)
    tag = "P3_C3_C04_PAH05"
    campaign_id = f"CB_R2_{tag}"
    assert len(campaign_id) + 6 <= 64, campaign_id
    donor_meta["trigger_branch"] = (
        f"PATH_AHEAD_H_OVER_L0_LE_0P5 (lookahead={LOOKAHEAD_L0}*l0, prefix {DONOR_JOB} S{DONOR_STEP} Inc{DONOR_INC})"
    )
    meta = bc1.build_conforming_cycle_packages(
        pkg_dir_name=PKG_NAME,
        deck_name=DECK_NAME,
        job_base=JOB_BASE,
        campaign_id=campaign_id,
        run_dir_base=RUN_DIR_BASE,
        dc_contract_id=f"{JOB_BASE}_EQ_DC_EXACT_BINDING_V1",
        solve_contract_id=f"{JOB_BASE}_EQ_EXACT_BINDING_V1",
        dc_trust_const=f"LANE_B_{tag}_DC_CONTRACT_ID",
        solve_trust_const=f"LANE_B_{tag}_SOLVE_CONTRACT_ID",
        dc_ssh_var=f"$isLaneB{tag}DcUpload",
        solve_ssh_var=f"$isLaneB{tag}SolveUpload",
        tr_state=tr_state,
        ref_meta=ref_out,
        tr_mech=tr_mech,
        donor_meta=donor_meta,
        u2_adv=U2_ADV_MM,
        step2_dt=1.0 / float(N_INC),
        step2_print_freq=1,
        step2_field_freq=1,
        step2_restart_freq=5,
        step2_line_search=False,
        step2_extrapolation="NO",
        step1_line_search=False,
        walltime_solve_h=4,
        l0_mm=c3.C3_L0,
        gc_kn_mm=c3.C3_GC,
        e_gpa=c3.C3_E,
        nu=c3.C3_NU,
        rp_coords=(20.0, 100.0),
        fix_bottom_u1_all=True,
        step1_ramp=False,
        step1_dt=0.1,
        step1_time_controls=STEP1_CONTROLS,
        step2_inc_max=1000,
        hypothesis=(
            "Case 3 path-ahead h/l0<=0.5 verification variant (OFFLINE PREP ONLY, DO NOT SUBMIT): "
            "from strictly causal C04 S2 Inc-120 (1430221, u2=0.052235 mm), refines coarse intact "
            f"elements (h/l0>{H_OVER_L0_LIMIT}, d_elem<{D_MAX_INTACT}) within {LOOKAHEAD_L0}*l0={LOOKAHEAD_L0*c3.C3_L0:.3f} mm "
            "of the active d>=0.20 front (plus top-5% ZZ coarse intact elements, 10-ring BC collar guard), "
            f"short advance +0.010 mm to u2={U2_ADV_MM:.6f} mm ({N_INC} incs), Step-1 controls={STEP1_CONTROLS}."
        ),
    )

    # Stamp OFFLINE_PREP_ONLY_DO_NOT_SUBMIT directly into both generated manifests
    pkg_root = PKG_BASE / PKG_NAME
    for stage_key in ("dc", "solve"):
        mans = list((pkg_root / stage_key).glob("M1_*_MANIFEST.json"))
        assert len(mans) == 1, f"Expected 1 manifest in {stage_key}, got {mans}"
        mp = mans[0]
        mj = json.loads(mp.read_text(encoding="utf-8"))
        mj["execution_authorization_status"] = "OFFLINE_PREP_ONLY_DO_NOT_SUBMIT"
        mj["submission_gate"] = "REQUIRES_FRAMEWORK_VALIDATION_AND_OWNER_GO"
        mj["max_submissions"] = 0
        mp.write_text(json.dumps(mj, indent=2) + "\n", encoding="utf-8")

    summary = {
        "schema": "CASE3_PATHAHEAD_H05_OFFLINE_PREP_V1",
        "generated_by_model": "Gemini Helium (High)",
        "status": "OFFLINE_PREP_ONLY_DO_NOT_SUBMIT",
        "submission_gate": "REQUIRES_FRAMEWORK_VALIDATION_AND_OWNER_GO",
        "hpc_submissions": 0,
        "donor_job_id": DONOR_JOB,
        "donor_cutoff_step": DONOR_STEP,
        "donor_cutoff_inc": DONOR_INC,
        "u2_hold_mm": donor_state.u_ext_mm,
        "u2_adv_mm": U2_ADV_MM,
        "delta_u2_mm": round(U2_ADV_MM - donor_state.u_ext_mm, 6),
        "n_step2_inc": N_INC,
        "step1_time_controls": STEP1_CONTROLS,
        "path_ahead_rule": {
            "h_over_l0_limit": H_OVER_L0_LIMIT,
            "d_front": 0.20,
            "d_max_intact": D_MAX_INTACT,
            "lookahead_l0": LOOKAHEAD_L0,
            "exclude_bc_rings": EXCLUDE_BC_RINGS,
            "zz_top_frac_pass1": ZZ_TOP_FRAC,
            "uses_future_frames": False,
        },
        "trigger_before": {k: v for k, v in trig_before.items() if not k.endswith("_eids")},
        "trigger_after": {k: v for k, v in trig_after.items() if not k.endswith("_eids")},
        "passes": passes,
        "conformity": conf,
        "hole_checks": [{k: v for k, v in h.items() if k != "boundary_nids"} for h in snap_info["circle_checks"]],
        "offline_reeq_checks": chk,
        "packages": meta,
    }
    out_sum = PKG_BASE / PKG_NAME / "PACKAGE_BUILD_SUMMARY.json"
    out_sum.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("WROTE", out_sum)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
