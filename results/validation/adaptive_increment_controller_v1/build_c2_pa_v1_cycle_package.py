#!/usr/bin/env python3
"""Build one CASE2_PATHAHEAD_RERUN_V1 Case 2 path-ahead Method C cycle DC+SOLVE package.

From a strictly causal harvested donor frame (DAT + ODB extract):
  1. evaluate the path-ahead hard gate at the donor state;
  2. build a conforming Q4+T3 receiver mesh by causal red-green refinement of the
     isotropic 4*l0 lookahead, damage envelope (d_elem>=0.20), active hole annulus
     (when tip within 4*l0 of the rim), and one-level top-2% ZZ-error marking,
     targeting h<=0.0030 mm (l0/2 divided by 1.25), BC-collar 10-ring guard;
  3. flank-aware transfer of (u, d, d_lb, H) with GAP-TG-06 + POS_M lift (H-proj off);
  4. verify hard gate satisfied at the post-transfer state (extra causal refinement
     iterations if needed);
  5. run offline single-pass and coupled fixed-load re-equilibration checks;
  6. write EXP_V5_R2 DC+SOLVE packages: Step-1 NOLS hold (LINE SEARCH=0 disclosed,
     TIME INCREMENTATION 60,60,70,80,75,4,100,10) and short Step-2 monotonic advance
     (LINE SEARCH=0 NOLS, EXTRAPOLATION=NO) to u2_adv.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

THIS_DIR = Path(__file__).resolve().parent
ROOT = THIS_DIR.parents[2]
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
PKG_BASE = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
for _p in (str(ROOT), str(THIS_DIR), str(V2)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_c2_c01_conforming_package as bc1  # noqa: E402
import case2_pathahead_common as c2  # noqa: E402
import conforming_green_refiner as cgr  # noqa: E402
import path_ahead_gate as pag  # noqa: E402

STEP1_CONTROLS = "60, 60, 70, 80, 75, 4, 100, 10"


def _pct(new: float, old: float) -> float:
    return 100.0 * (new - old) / (abs(old) if abs(old) > 1e-18 else 1.0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cycle", type=int, required=True)
    ap.add_argument("--donor-ev", required=True)
    ap.add_argument("--donor-inp", required=True)
    ap.add_argument("--donor-step", type=int, required=True)
    ap.add_argument("--donor-inc", type=int, required=True)
    ap.add_argument("--donor-job", default="UNKNOWN")
    ap.add_argument("--donor-label", default="")
    ap.add_argument("--u2-adv", type=float, default=None)
    ap.add_argument("--du2", type=float, default=None)
    ap.add_argument("--n-inc", type=int, default=60)
    ap.add_argument("--pkg-dir-name", default="")
    ap.add_argument("--deck-name", default="")
    ap.add_argument("--job-base", default="")
    ap.add_argument("--run-dir-base", default="")
    ap.add_argument("--h-target-ratio", type=float, default=pag.H_TARGET_RATIO)
    ap.add_argument("--lookahead-l0", type=float, default=pag.LOOKAHEAD_L0)
    ap.add_argument("--boundary-l0", type=float, default=pag.BOUNDARY_L0)
    ap.add_argument("--mark-radius-l0", type=float, default=None)
    ap.add_argument("--zz-top-frac", type=float, default=0.02)
    ap.add_argument("--d-damage-mark", type=float, default=pag.D_DAMAGE_MARK)
    ap.add_argument("--bc-rings", type=int, default=pag.EXCLUDE_BC_RINGS)
    ap.add_argument("--max-passes", type=int, default=6)
    ap.add_argument("--walltime-h", type=int, default=3)
    ap.add_argument("--skip-coupled", action="store_true")
    ap.add_argument("--deploy-dc", action="store_true")
    ap.add_argument("--extra-transfer-iters", type=int, default=2)
    ap.add_argument("--variant", default="")
    ap.add_argument("--step1-controls", default="")
    a = ap.parse_args()

    ev = Path(a.donor_ev)
    if not ev.is_absolute():
        ev = ROOT / ev
    inp = Path(a.donor_inp)
    if not inp.is_absolute():
        inp = ROOT / inp

    donor_state, donor_meta, circles = c2.load_case2_frame(
        ev, inp, a.donor_step, a.donor_inc,
        source_job_id=a.donor_job, remesh_cycle=a.cycle - 1,
    )
    if a.du2 is not None and a.u2_adv is not None:
        raise SystemExit("give either --du2 or --u2-adv, not both")
    if a.du2 is not None:
        u2_adv = float(donor_state.u_ext_mm) + float(a.du2)
    elif a.u2_adv is not None:
        u2_adv = float(a.u2_adv)
    else:
        raise SystemExit("one of --du2 / --u2-adv is required")
    if u2_adv <= donor_state.u_ext_mm:
        raise SystemExit(f"u2_adv {u2_adv} must exceed donor u2 {donor_state.u_ext_mm}")

    u_tag = f"{int(round(u2_adv * 1e6)):06d}"
    variant = a.variant.strip().upper()
    cc = f"{a.cycle:02d}{variant}"
    cc_lower = f"{a.cycle:02d}{variant.lower()}"
    tag = f"C2_PA_C{cc}"
    job_base = a.job_base or f"PK_C2_PA_C{cc}_U{u_tag}"
    deck_name = a.deck_name or f"{job_base}.inp"
    pkg_dir_name = a.pkg_dir_name or f"P1_case2_pa_c{cc_lower}_u{u_tag}_entryq"
    run_dir_base = a.run_dir_base or f"/scratchtemp/pr21vyci/runs/mode1_c2_pa_c{cc_lower}_u{u_tag}"
    campaign_id = f"CB_R2_P1_C2_PA_C{cc}"
    dc_contract = f"{job_base}_EQ_DC_EXACT_BINDING_V1"
    sv_contract = f"{job_base}_EQ_EXACT_BINDING_V1"
    dc_trust = f"LANE_B_P1_C2_PA_C{cc}_DC_CONTRACT_ID"
    sv_trust = f"LANE_B_P1_C2_PA_C{cc}_SOLVE_CONTRACT_ID"
    dc_ssh = f"$isLaneBP1C2PaC{cc}DcUpload"
    sv_ssh = f"$isLaneBP1C2PaC{cc}SolveUpload"
    step1_controls = a.step1_controls or STEP1_CONTROLS
    bnodes = set(donor_state.mesh.n_top) | set(donor_state.mesh.n_bottom) | set(donor_state.mesh.n_pin)
    hole = (c2.HOLE_CX, c2.HOLE_CY, c2.HOLE_R)

    tipinfo = pag.locate_tip(donor_state.mesh.nodes, donor_state.d_node, d_thr=pag.D_TIP, hole=hole)
    tip_xy = (tipinfo["leading_tip_xy"][0], tipinfo["leading_tip_xy"][1])
    gate_donor = pag.evaluate_path_ahead_gate(
        donor_state.mesh.nodes, donor_state.mesh.quads, donor_state.mesh.tris, donor_state.d_node,
        d_elem=donor_state.d_elem, l0_mm=c2.L0_MM, bc_nodes=bnodes, exclude_bc_rings=a.bc_rings,
        h_gate_ratio=pag.H_GATE_RATIO, lookahead_l0=a.lookahead_l0, boundary_l0=a.boundary_l0,
        d_front=pag.D_FRONT, d_max_intact=pag.D_MAX_INTACT, d_tip=pag.D_TIP, hole=hole,
    )
    donor_at_trigger = bool(gate_donor["trigger"])
    if donor_at_trigger and (gate_donor.get("tip_to_coarse_edge_mm") is None or gate_donor["tip_to_coarse_edge_mm"] <= 0.0):
        raise RuntimeError(f"Donor state has exited the refined zone before remesh: {gate_donor}")

    t0 = time.time()
    mark_radius_l0 = (a.lookahead_l0 + a.boundary_l0) if a.mark_radius_l0 is None else float(a.mark_radius_l0)
    ref_out, mark_summary = c2.build_pathahead_receiver_mesh(
        donor_state, tip_xy=tip_xy, l0_mm=c2.L0_MM, h_target_ratio=a.h_target_ratio,
        lookahead_l0=a.lookahead_l0, mark_radius_l0=mark_radius_l0, zz_top_frac=a.zz_top_frac,
        d_damage_mark=a.d_damage_mark, exclude_bc_rings=a.bc_rings, max_passes=a.max_passes,
    )
    build_secs = time.time() - t0
    tr_state, tr_mech = cgr.transfer_donor_state_to_conforming_mesh(
        donor_state, ref_out, slit_y=c2.SLIT_Y, slit_a0=c2.SLIT_A0, l0_mm=c2.L0_MM,
        energy_consistent_h_projection=False,
    )
    tr_state.remesh_cycle = a.cycle

    gate_transfer = pag.evaluate_path_ahead_gate(
        tr_state.mesh.nodes, tr_state.mesh.quads, tr_state.mesh.tris, tr_state.d_node,
        d_elem=tr_state.d_elem, l0_mm=c2.L0_MM, bc_nodes=bnodes, exclude_bc_rings=a.bc_rings,
        h_gate_ratio=pag.H_GATE_RATIO, lookahead_l0=a.lookahead_l0, boundary_l0=a.boundary_l0,
        d_front=pag.D_FRONT, d_max_intact=pag.D_MAX_INTACT, d_tip=pag.D_TIP, hole=hole,
    )
    extra_iters_used = 0
    for it in range(int(a.extra_transfer_iters)):
        if not gate_transfer["trigger"]:
            break
        extra_iters_used += 1
        tipinfo2 = pag.locate_tip(tr_state.mesh.nodes, tr_state.d_node, d_thr=pag.D_TIP, hole=hole)
        tip_xy2 = (tipinfo2["leading_tip_xy"][0], tipinfo2["leading_tip_xy"][1])
        ref2, mark2 = c2.build_pathahead_receiver_mesh(
            tr_state, tip_xy=tip_xy2, l0_mm=c2.L0_MM, h_target_ratio=a.h_target_ratio,
            lookahead_l0=a.lookahead_l0, mark_radius_l0=mark_radius_l0, zz_top_frac=a.zz_top_frac,
            d_damage_mark=a.d_damage_mark, exclude_bc_rings=a.bc_rings, max_passes=a.max_passes,
        )
        tr_state, tr_mech = cgr.transfer_donor_state_to_conforming_mesh(
            tr_state, ref2, slit_y=c2.SLIT_Y, slit_a0=c2.SLIT_A0, l0_mm=c2.L0_MM,
            energy_consistent_h_projection=False,
        )
        tr_state.remesh_cycle = a.cycle
        ref_out = ref2
        mark_summary = mark2
        gate_transfer = pag.evaluate_path_ahead_gate(
            tr_state.mesh.nodes, tr_state.mesh.quads, tr_state.mesh.tris, tr_state.d_node,
            d_elem=tr_state.d_elem, l0_mm=c2.L0_MM, bc_nodes=bnodes, exclude_bc_rings=a.bc_rings,
            h_gate_ratio=pag.H_GATE_RATIO, lookahead_l0=a.lookahead_l0, boundary_l0=a.boundary_l0,
            d_front=pag.D_FRONT, d_max_intact=pag.D_MAX_INTACT, d_tip=pag.D_TIP, hole=hole,
        )
    if gate_transfer["trigger"]:
        raise RuntimeError(f"Post-transfer state still breaches hard gate after {a.extra_transfer_iters} extra iterations: {gate_transfer}")

    t1 = time.time()
    chk = c2.run_offline_checks(donor_state, tr_state, include_coupled=(not a.skip_coupled))
    offline_secs = time.time() - t1

    donor_meta = dict(donor_meta)
    donor_meta["trigger_branch"] = (
        f"PATH_AHEAD_C{cc} (donor {a.donor_job} S{a.donor_step} Inc{a.donor_inc}; "
        f"lookahead={a.lookahead_l0}*l0, boundary={a.boundary_l0}*l0, h_gate=l0/2)"
    )
    if a.donor_label:
        donor_meta["donor_label"] = a.donor_label

    hypothesis = (
        f"CASE2_PATHAHEAD_RERUN_V1 Cycle C{cc} (HND-...-035 APPROVE/CONTINUE): donor {a.donor_job} "
        f"S{a.donor_step} Inc{a.donor_inc} (u2={donor_state.u_ext_mm:.7f} mm, max_d={donor_meta['donor_max_d']:.4f}); "
        f"conforming Q4+T3 path-ahead receiver {len(tr_state.mesh.quads)+len(tr_state.mesh.tris)} el "
        f"({len(tr_state.mesh.quads)} Q4 + {len(tr_state.mesh.tris)} T3, 0 ties, h_target={a.h_target_ratio*c2.L0_MM:.4f} mm); "
        f"Step-1 NOLS hold at {donor_state.u_ext_mm:.7f} mm (LINE SEARCH=0 disclosed, controls {step1_controls}), "
        f"Step-2 NOLS advance du2=+{u2_adv-donor_state.u_ext_mm:.6f} -> u2_adv={u2_adv:.6f} mm "
        f"({a.n_inc} inc, dt={1.0/a.n_inc:.6f}, EXTRAPOLATION=NO); hard path-ahead gate evaluated every increment."
    )

    meta = bc1.build_conforming_cycle_packages(
        pkg_dir_name=pkg_dir_name,
        deck_name=deck_name,
        job_base=job_base,
        campaign_id=campaign_id,
        run_dir_base=run_dir_base,
        dc_contract_id=dc_contract,
        solve_contract_id=sv_contract,
        dc_trust_const=dc_trust,
        solve_trust_const=sv_trust,
        dc_ssh_var=dc_ssh,
        solve_ssh_var=sv_ssh,
        tr_state=tr_state,
        ref_meta=ref_out,
        tr_mech=tr_mech,
        donor_meta=donor_meta,
        u2_adv=float(u2_adv),
        step2_dt=1.0 / float(a.n_inc),
        step2_print_freq=1,
        step2_line_search=False,
        step2_extrapolation="NO",
        step1_line_search=False,
        walltime_solve_h=int(a.walltime_h),
        hypothesis=hypothesis,
        l0_mm=c2.L0_MM,
        gc_kn_mm=c2.GC_KN_MM,
        e_gpa=c2.E_GPA,
        nu=c2.NU,
        rp_coords=(0.5, 1.0),
        fix_bottom_u1_all=False,
        step1_ramp=False,
        step1_dt=0.1,
        step1_time_controls=step1_controls,
        step2_inc_max=1000,
        step2_field_freq=1,
        step2_restart_freq=5,
    )

    ref_summary = {
        k: v for k, v in ref_out.items()
        if k not in ("nodes", "quads", "tris", "top_nids", "bottom_nids", "pin_nids")
    }
    summary = {
        "schema": "C2_PA_V1_CYCLE_PACKAGE_SUMMARY",
        "cycle": int(a.cycle),
        "generated_by_model": "DeepSeek V4.1 Flash (coordinator, sole writer)",
        "package": pkg_dir_name,
        "pkg_dir_name": pkg_dir_name,
        "donor": {
            "job": a.donor_job,
            "step": int(a.donor_step),
            "inc": int(a.donor_inc),
            "u2_mm": float(donor_state.u_ext_mm),
            "max_d": donor_meta["donor_max_d"],
            "rf2_kN": donor_meta["discrete_rf2_top_kN"],
            "e_elastic_kNmm": donor_meta["donor_e_elastic_kNmm"],
            "e_fracture_kNmm": donor_meta["donor_e_fracture_kNmm"],
            "ev_dir": str(ev),
            "inp": str(inp),
            "donor_meta": donor_meta,
        },
        "advance": {
            "u2_adv_mm": float(u2_adv),
            "du2_mm": round(float(u2_adv) - float(donor_state.u_ext_mm), 8),
            "n_inc": int(a.n_inc),
            "step2_dt": 1.0 / float(a.n_inc),
        },
        "gate_rule": {
            "lookahead_l0": a.lookahead_l0, "boundary_l0": a.boundary_l0,
            "mark_radius_l0": mark_radius_l0,
            "h_gate_over_l0": pag.H_GATE_RATIO, "h_target_over_l0": a.h_target_ratio,
            "h_gate_mm": round(pag.H_GATE_RATIO * c2.L0_MM, 7),
            "h_target_mm": round(a.h_target_ratio * c2.L0_MM, 7),
            "bc_collar_rings": a.bc_rings, "d_front": pag.D_FRONT,
            "d_max_intact": pag.D_MAX_INTACT, "d_tip": pag.D_TIP,
            "d_damage_mark": a.d_damage_mark, "zz_top_frac": a.zz_top_frac,
            "hole_annulus_extension": True, "uses_future_frames": False,
            "max_d_initial_trigger": 0.30,
        },
        "gate_at_donor": gate_donor,
        "donor_at_trigger": donor_at_trigger,
        "gate_after_transfer": gate_transfer,
        "recipient_refinement": ref_summary,
        "recipient_marking_initial": mark_summary,
        "extra_transfer_iterations_used": int(extra_iters_used),
        "offline_reeq_checks": chk,
        "timings_sec": {"mesh_build": round(build_secs, 2), "offline_reeq": round(offline_secs, 2)},
        "transferred": {
            "ems": {
                "n_elems": len(tr_state.mesh.quads) + len(tr_state.mesh.tris),
                "q4": len(tr_state.mesh.quads), "t3": len(tr_state.mesh.tris),
                "nodes": len(tr_state.mesh.nodes),
            },
            "posm_lifted_gps": tr_mech["energy_and_consistency_accounting"]["num_gps_activated_by_posm"],
            "energy_consistent_h_projection": False,
        },
        "packages": meta,
    }
    PKG_BASE.mkdir(parents=True, exist_ok=True)
    (PKG_BASE / pkg_dir_name / "PACKAGE_BUILD_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("BUILT C2 PA CYCLE", a.cycle, json.dumps({
        "pkg": pkg_dir_name, "job_base": job_base,
        "donor_max_d": donor_meta["donor_max_d"], "u2_adv": u2_adv,
        "elems": len(tr_state.mesh.quads) + len(tr_state.mesh.tris),
        "q4": len(tr_state.mesh.quads), "t3": len(tr_state.mesh.tris),
        "gate_donor_trigger": gate_donor["trigger"],
        "gate_transfer_trigger": gate_transfer["trigger"],
        "gate_transfer_tip_margin_mm": gate_transfer["tip_to_coarse_edge_mm"],
        "offline_single_pass_rf2_jump_pct": chk["single_pass"]["rf2_jump_pct"],
        "dc_manifest": meta["dc"]["manifest_sha256"], "solve_manifest": meta["solve"]["manifest_sha256"],
        "build_secs": summary["timings_sec"]["mesh_build"], "offline_secs": summary["timings_sec"]["offline_reeq"],
    }))
    if a.deploy_dc:
        h = bc1.deploy_stage_live(meta["dc"], is_stage2=False)
        print("DEPLOYED C2 PA CYCLE DC:", json.dumps(h))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
