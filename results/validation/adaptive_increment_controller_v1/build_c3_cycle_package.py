#!/usr/bin/env python3
"""Build a Case 3 conforming red-green Method C cycle package from a causal-prefix frame.

Uses shared red-green conforming refiner + arc snapback + flank-aware transfer, imposes the
Case 3 material/BC constants, runs offline fixed-load re-equilibration checks, and writes
EXP_V5_R2 DC+SOLVE packages via the shared builder. Deploy DC only when --deploy-dc is given.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, Set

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


def _elem_area(state, eid: int) -> float:
    conn = state.mesh.quads.get(eid) or state.mesh.tris[eid]
    pts = [state.mesh.nodes[n] for n in conn]
    s = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        s += x1 * y2 - x2 * y1
    return 0.5 * abs(s)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cycle", type=int, required=True)
    ap.add_argument("--ev-dir", required=True)
    ap.add_argument("--inp", required=True)
    ap.add_argument("--step", type=int, required=True)
    ap.add_argument("--inc", type=int, required=True)
    ap.add_argument("--source-job", default="")
    ap.add_argument("--u2-adv", type=float, required=True)
    ap.add_argument("--n-inc", type=int, default=50)
    ap.add_argument("--zz-top-frac", type=float, default=0.04)
    ap.add_argument("--allowed-max-level", type=int, default=1)
    ap.add_argument("--a-min-refine", type=float, default=0.0)
    ap.add_argument("--skip-coupled80", action="store_true")
    ap.add_argument("--max-neighbor-d-elem", type=float, default=2.0)
    ap.add_argument("--step1-line-search", action="store_true")
    ap.add_argument("--same-mesh", action="store_true")
    ap.add_argument("--step1-ramp", action="store_true")
    ap.add_argument("--step1-dt", type=float, default=0.1)
    ap.add_argument("--step1-time-controls", default="20, 20, 25, 35, 30, 4, 50, 10")
    ap.add_argument("--zz-only-d-max", type=float, default=-1.0)
    ap.add_argument("--exclude-bc-rings", type=int, default=0)
    ap.add_argument("--step2-inc-max", type=int, default=1000)
    ap.add_argument("--step2-field-freq", type=int, default=1)
    ap.add_argument("--step2-restart-freq", type=int, default=5)
    ap.add_argument("--pkg-dir-name", required=True)
    ap.add_argument("--deck-name", required=True)
    ap.add_argument("--job-base", required=True)
    ap.add_argument("--run-dir-base", required=True)
    ap.add_argument("--walltime-h", type=int, default=4)
    ap.add_argument("--tag-suffix", default="")
    ap.add_argument("--model-used", default="AGY (Gemini High)")
    ap.add_argument("--deploy-dc", action="store_true")
    a = ap.parse_args()

    ev_dir = Path(a.ev_dir)
    if not ev_dir.is_absolute():
        ev_dir = ROOT / ev_dir
    inp = Path(a.inp)
    if not inp.is_absolute():
        inp = ROOT / inp
    source_job = a.source_job or "UNKNOWN"
    donor_state, donor_meta, circles = c3.load_c3_frame(
        ev_dir, inp, a.step, a.inc, source_job_id=source_job, remesh_cycle=a.cycle - 1
    )
    print(
        f"C3 C{a.cycle:02d} prefix {source_job} step{a.step} inc{a.inc}: "
        f"u2={donor_state.u_ext_mm:.6f} RF2={donor_state.rf2_top_kN:.6f} "
        f"max_d={donor_meta['donor_max_d']:.5f} xy={donor_meta['donor_max_d_xy_mm']}"
    )

    marked, branch, extra = pilot.select_driver_marked_eids(
        donor_state, allowed_max_level=a.allowed_max_level, zz_top_frac=a.zz_top_frac
    )
    marked = set(int(e) for e in marked)
    marked_before_area = len(marked)
    zz_top_added = 0
    if a.zz_only_d_max > 0.0:
        zz_err = pilot.compute_offline_zz_mises_error_proxy(
            donor_state.mesh, donor_state.u_disp, donor_state.d_elem
        )
        top_k = max(50, int(round(a.zz_top_frac * len(zz_err))))
        top_zz = {int(e) for e in sorted(zz_err, key=lambda e: zz_err[e], reverse=True)[:top_k]}
        marked = {e for e in top_zz if float(donor_state.d_elem.get(e, 0.0)) < a.zz_only_d_max}
        branch = f"ZZ_STRESS_ERROR_ACTIVE_INTACT (d_elem<{a.zz_only_d_max:.2f})"
        zz_top_added = len(marked)
    elif branch == "DAMAGE_ENVELOPE":
        zz_err = pilot.compute_offline_zz_mises_error_proxy(
            donor_state.mesh, donor_state.u_disp, donor_state.d_elem
        )
        top_k = max(50, int(round(a.zz_top_frac * len(zz_err))))
        top_zz = {int(e) for e in sorted(zz_err, key=lambda e: zz_err[e], reverse=True)[:top_k]}
        zz_top_added = len(top_zz - marked)
        marked = (marked | top_zz)
        marked = {e for e in marked if float(donor_state.d_elem.get(e, 0.0)) < 0.60}
    if a.a_min_refine > 0.0:
        marked = {e for e in marked if _elem_area(donor_state, e) > a.a_min_refine}
    marked_before_neighbor = len(marked)
    if a.max_neighbor_d_elem < 1.99:
        from collections import defaultdict
        node2elems = defaultdict(list)
        for eid, conn in list(donor_state.mesh.quads.items()) + list(donor_state.mesh.tris.items()):
            for n in conn:
                node2elems[int(n)].append(int(eid))

        def _neighbor_dmax(eid: int) -> float:
            conn = donor_state.mesh.quads.get(eid) or donor_state.mesh.tris[eid]
            touched = set()
            for n in conn:
                touched.update(node2elems[int(n)])
            return max((float(donor_state.d_elem[f]) for f in touched), default=0.0)

        marked = {e for e in marked if _neighbor_dmax(e) < a.max_neighbor_d_elem}
    marked_before_bc_excl = len(marked)
    if a.exclude_bc_rings > 0 and marked:
        from collections import defaultdict
        all_el = {**donor_state.mesh.quads, **donor_state.mesh.tris}
        n2e = defaultdict(list)
        for eid, conn in all_el.items():
            for n in conn:
                n2e[int(n)].append(int(eid))
        excl_nodes = set(donor_state.mesh.n_top) | set(donor_state.mesh.n_bottom)
        excl_elems: Set[int] = set()
        for _ in range(int(a.exclude_bc_rings)):
            new_e: Set[int] = set()
            for n in excl_nodes:
                new_e.update(n2e[int(n)])
            excl_elems |= new_e
            for e in new_e:
                excl_nodes.update(int(x) for x in all_el[e])
        marked = marked - excl_elems
    if a.same_mesh:
        marked = set()
    donor_meta["trigger_branch"] = (
        f"{branch} (prefix {source_job} step{a.step} inc{a.inc}, max_d={donor_meta['donor_max_d']:.4f})"
    )
    donor_meta["marking"] = {
        **extra,
        "marked_before_area_filter": marked_before_area,
        "zz_top_added": zz_top_added,
        "marked_before_neighbor_filter": marked_before_neighbor,
        "marked_before_bc_excl": marked_before_bc_excl,
        "exclude_bc_rings": int(a.exclude_bc_rings),
        "max_neighbor_d_elem": a.max_neighbor_d_elem,
        "marked_count": len(marked),
        "same_mesh": bool(a.same_mesh),
        "a_min_refine_mm2": a.a_min_refine,
        "allowed_max_level": a.allowed_max_level,
    }

    ref_out = cgr.refine_multilevel_red_green_from_base(
        donor_state.mesh.nodes, donor_state.mesh.quads, donor_state.mesh.tris,
        bottom_nids=donor_state.mesh.n_bottom, top_nids=donor_state.mesh.n_top, pin_nids=donor_state.mesh.n_pin,
        marked_eids_by_level=[marked],
        slit_y=c3.C3_SLIT_Y, slit_a0=c3.C3_SLIT_A0, slit_thickness=0.4, plate_bounds=c3.C3_PLATE_BOUNDS,
        hole_interior_tol_mm=1.0e-5,
    )
    snap_info = hsm.apply_arc_snapback_on_ref_out(
        ref_out, donor_state.mesh.nodes, donor_state.mesh.quads, donor_state.mesh.tris, circles
    )
    ref_out = snap_info["ref_out"]
    conf = cgr.verify_mesh_strictly_conforming(
        ref_out["nodes"], ref_out["quads"], ref_out["tris"],
        plate_bounds=c3.C3_PLATE_BOUNDS, slit_y=c3.C3_SLIT_Y, slit_a0=c3.C3_SLIT_A0,
        slit_thickness=0.4, circles=circles,
    )
    assert conf["conforming_q4_t3"] and conf["hanging_ties"] == 0, conf
    assert all(h["hole_interior_untouched"] for h in snap_info["circle_checks"]), snap_info["circle_checks"]
    ref_out["conformity"] = conf
    ref_out["hole_checks"] = snap_info["circle_checks"]

    tr_state, tr_mech = cgr.transfer_donor_state_to_conforming_mesh(
        donor_state, ref_out, slit_y=c3.C3_SLIT_Y, slit_a0=c3.C3_SLIT_A0, l0_mm=c3.C3_L0
    )
    tr_state.remesh_cycle = a.cycle
    chk = c3.run_c3_offline_checks(donor_state, tr_state, include_coupled80=(not a.skip_coupled80))
    print("C3 CONFORMITY:", json.dumps(conf))
    print("C3 HOLE_CHECKS:", json.dumps([{k: v for k, v in h.items() if k != "boundary_nids"} for h in snap_info["circle_checks"]]))
    print("C3 OFFLINE_REEQ:", json.dumps(chk, indent=2))

    job_base = a.job_base
    tag = f"P3_C3_C{a.cycle:02d}{a.tag_suffix}"
    campaign_id = f"CB_R2_{tag}_{job_base.replace('PK_', '')}"
    if len(campaign_id) > 54:
        campaign_id = campaign_id[:54]
    assert len(campaign_id) + 6 <= 64, f"operation length exceeds Fortran CHARACTER*64: {campaign_id}"
    meta = bc1.build_conforming_cycle_packages(
        pkg_dir_name=a.pkg_dir_name,
        deck_name=a.deck_name,
        job_base=job_base,
        campaign_id=campaign_id,
        run_dir_base=a.run_dir_base,
        dc_contract_id=f"{job_base}_EQ_DC_EXACT_BINDING_V1",
        solve_contract_id=f"{job_base}_EQ_EXACT_BINDING_V1",
        dc_trust_const=f"LANE_B_{tag}_DC_CONTRACT_ID",
        solve_trust_const=f"LANE_B_{tag}_SOLVE_CONTRACT_ID",
        dc_ssh_var=f"$isLaneB{tag}DcUpload",
        solve_ssh_var=f"$isLaneB{tag}SolveUpload",
        tr_state=tr_state,
        ref_meta=ref_out,
        tr_mech=tr_mech,
        donor_meta=donor_meta,
        u2_adv=float(a.u2_adv),
        step2_dt=1.0 / float(a.n_inc),
        step2_print_freq=int(a.step2_field_freq),
        step2_field_freq=int(a.step2_field_freq),
        step2_restart_freq=int(a.step2_restart_freq),
        step2_line_search=False,
        step2_extrapolation="NO",
        step1_line_search=bool(a.step1_line_search),
        walltime_solve_h=int(a.walltime_h),
        l0_mm=c3.C3_L0,
        gc_kn_mm=c3.C3_GC,
        e_gpa=c3.C3_E,
        nu=c3.C3_NU,
        rp_coords=(20.0, 100.0),
        fix_bottom_u1_all=True,
        step1_ramp=bool(a.step1_ramp),
        step1_dt=float(a.step1_dt),
        step1_time_controls=str(a.step1_time_controls),
        step2_inc_max=int(a.step2_inc_max),
        hypothesis=(
            f"Case 3 Method C Cycle-{a.cycle}: causal prefix {source_job} Step-{a.step} Inc-{a.inc} "
            f"(u2={donor_state.u_ext_mm:.6f} mm, max_d={donor_meta['donor_max_d']:.4f}); conforming Q4+T3 "
            f"red-green receiver (0 hanging ties, 3/3 holes untouched), flank-aware transfer "
            f"(slit_y=70, slit_a0=10, l0=0.285 mm), NOLS-hold at {donor_state.u_ext_mm:.6f} + Step-2 advance "
            f"to {a.u2_adv:.6f} mm ({a.n_inc} increments); gate: ROLLBACK-ON-GATE-BREACH (+/-5% hold RF2, healing=0). "
            + ("Step-1 line search=4 enabled as technical globalization correction after C06/C06B NOLS Newton divergence." if a.step1_line_search else "NOLS-hold protocol.")
        ),
    )
    summary = {
        "schema": "C3_R2_CONFORMING_CYCLE_PACKAGE_SUMMARY_V1",
        "cycle": a.cycle,
        "model_used": str(a.model_used),
        "step1_time_controls": str(a.step1_time_controls),
        "zz_only_d_max": float(a.zz_only_d_max),
        "ratio_note": (
            f"red-green marked={len(marked)} (zz_top_frac={a.zz_top_frac}); "
            f"elements {chk['donor_elems']} -> {chk['receiver_elems']} "
            f"(x{chk['receiver_elems']/max(chk['donor_elems'],1):.3f})"
        ),
        "donor_job_id": source_job,
        "donor_cutoff_step": a.step,
        "donor_cutoff_inc": a.inc,
        "u2_hold_mm": donor_state.u_ext_mm,
        "u2_adv_mm": a.u2_adv,
        "n_step2_inc": a.n_inc,
        "step1_line_search": bool(a.step1_line_search),
        "step1_ramp": bool(a.step1_ramp),
        "step1_dt": float(a.step1_dt),
        "step2_inc_max": int(a.step2_inc_max),
        "step2_field_freq": int(a.step2_field_freq),
        "step2_restart_freq": int(a.step2_restart_freq),
        "l0_mm": c3.C3_L0,
        "gc_kn_mm": c3.C3_GC,
        "conformity": conf,
        "hole_checks": snap_info["circle_checks"],
        "arc_snapback": {
            "snapped_node_count": snap_info["snapped_node_count"],
            "rejected_jacobian_count": snap_info["rejected_jacobian_count"],
        },
        "marking": donor_meta["marking"],
        "offline_reeq_checks": chk,
        "packages": meta,
    }
    (PKG_BASE / a.pkg_dir_name / "PACKAGE_BUILD_SUMMARY.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print("WROTE", PKG_BASE / a.pkg_dir_name / "PACKAGE_BUILD_SUMMARY.json")
    if a.deploy_dc:
        try:
            h = bc1.deploy_stage_live(meta["dc"], is_stage2=False)
            print("DEPLOYED_C3_DC:", json.dumps(h))
        except PermissionError as exc:
            print("DEPLOYED_C3_DC_PYCACHE_WARN (files written):", exc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
