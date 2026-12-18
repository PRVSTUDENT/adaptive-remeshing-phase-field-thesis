#!/usr/bin/env python3
"""Build Case 4 (Seven-Hole) Cycle-4B Rollback Attempt 2 (P2_C4_C04B_CONF_U00680) from C03 causal prefix 1430008 Step-2 Inc-140.

Rollback rationale (PROTOCOL_ROLLBACK_ON_GATE_BREACH_20261217):
- Attempt 1 (P2_case4_c04_exp5_r2_conf_u00690_entryq, 1430016.mmaster02 from C03 Inc-160 u2=0.006900) failed
  Exit 1 in Step-1 Hold due to active-set snap divergence at the Hole 1-Hole 2 ligament (coupled_80iter=-48.77%).
- Preserving 1430015/1430016 untouched and rolling back C03 donor cutoff to Step-2 Inc-140 (u2=0.006800 mm,
  RF2=0.279585 kN): conformal Red-Green receiver (7526 el = 4471 Q4 + 3055 T3, 6349 nodes, 0 ties,
  7/7 holes untouched) gives SP -0.2665%, 10-stag -1.0515%, and coupled_80iter -2.1692% (all < 5%, heal 0).
- Package: Step-1 Hold 0.006800 (NOLS-hold) + Step-2 Advance 0.006800 -> 0.007900 mm (220 incs, dt=1/220).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
for _p in (str(REPO_ROOT), str(THIS_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_c2_c01_conforming_package as bc1  # noqa: E402
import build_c4_c01_r125_nols_package as bc4_1  # noqa: E402
import build_c4_c03_r125_nols_package as bc4_3  # noqa: E402
import build_c4_c04_r125_nols_package as bc4_4  # noqa: E402
import conforming_green_refiner as cgr  # noqa: E402
import isolated_case2_integrated_multicycle_pilot as pilot  # noqa: E402
import isolated_hole_snapback_and_mitigation as hsm  # noqa: E402

C4_L0 = 0.0080
C4_C04B_PKG = "P2_case4_c04b_exp5_r2_conf_u00680_entryq"
DONOR_INC = 140
A_MIN_REFINE = 4.0e-5


def main() -> int:
    deploy_dc = "--deploy-dc" in sys.argv[1:]
    donor_state, donor_meta, circles = bc4_4.load_c03_inc(DONOR_INC)
    donor_meta["cutoff_selection_note"] = (
        "Rollback Attempt 2 after 1430016 (C03 Inc-160 u2=0.006900) Step-1 Hold active-set divergence: "
        "selected causal prefix C03 Step-2 Inc-140 (u2=0.006800, RF2=0.279585 kN) where SP=-0.27%, "
        "10-stag=-1.05%, and coupled_80iter=-2.17% (deeply pre-collapse)."
    )
    print(f"Case 4 C03 inc={DONOR_INC}: u2={donor_state.u_ext_mm:.6f} RF2={donor_state.rf2_top_kN:.6f} max_d={donor_meta['donor_max_d']:.5f}")

    marked_all, branch, _ = pilot.select_driver_marked_eids(donor_state, allowed_max_level=1, zz_top_frac=0.02)
    zz_err = pilot.compute_offline_zz_mises_error_proxy(donor_state.mesh, donor_state.u_disp, donor_state.d_elem)
    top_zz = set(sorted(zz_err, key=lambda e: zz_err[e], reverse=True)[:150])
    cand_eids = {e for e in marked_all if donor_state.d_elem[e] < 0.60} | top_zz
    marked = sorted(e for e in cand_eids if bc4_3._elem_area(donor_state, e) > A_MIN_REFINE and donor_state.d_elem[e] < 0.60)
    donor_meta["trigger_branch"] = f"{branch} (d<0.60) | top150_ZZ (area>{A_MIN_REFINE:.1e}, marked={len(marked)})"

    ref_out = cgr.refine_multilevel_red_green_from_base(
        donor_state.mesh.nodes, donor_state.mesh.quads, donor_state.mesh.tris,
        bottom_nids=donor_state.mesh.n_bottom, top_nids=donor_state.mesh.n_top, pin_nids=donor_state.mesh.n_pin,
        marked_eids_by_level=[marked],
    )
    snap_info = hsm.apply_arc_snapback_on_ref_out(ref_out, donor_state.mesh.nodes, donor_state.mesh.quads, donor_state.mesh.tris, circles)
    ref_out = snap_info["ref_out"]
    conf = cgr.verify_mesh_strictly_conforming(ref_out["nodes"], ref_out["quads"], ref_out["tris"], circles=circles)
    assert conf["conforming_q4_t3"] and conf["hanging_ties"] == 0
    assert all(h["hole_interior_untouched"] for h in snap_info["circle_checks"])
    ref_out["conformity"] = conf
    ref_out["hole_checks"] = snap_info["circle_checks"]

    tr_state, tr_mech = cgr.transfer_donor_state_to_conforming_mesh(
        donor_state, ref_out, slit_y=-1.0, slit_a0=-1.0, l0_mm=C4_L0
    )
    tr_state.remesh_cycle = 4
    chk = bc4_1.run_case4_offline_checks(donor_state, tr_state)
    print("C4_C04B CONFORMITY:", json.dumps(conf))
    print("C4_C04B OFFLINE_REEQ:", json.dumps(chk, indent=2))

    meta = bc1.build_conforming_cycle_packages(
        pkg_dir_name=C4_C04B_PKG,
        deck_name="PK_C4_C04B_EXP5R2_CONF_U00680.inp",
        job_base="PK_C4_C04B_EXP5R2_CONF_U00680",
        campaign_id="CROSSBENCH_EXP_V5_R2_P2_C4_C04B_CONF_U00680",
        run_dir_base="/scratchtemp/pr21vyci/runs/mode1_c4_c04b_exp5r2_conf_u00680",
        dc_contract_id="PK_C4_C04B_EXP5R2_CONF_U00680_EQ_DC_EXACT_BINDING_V1",
        solve_contract_id="PK_C4_C04B_EXP5R2_CONF_U00680_EQ_EXACT_BINDING_V1",
        dc_trust_const="LANE_B_P2_C4_C04B_CONF_U00680_DC_CONTRACT_ID",
        solve_trust_const="LANE_B_P2_C4_C04B_CONF_U00680_SOLVE_CONTRACT_ID",
        dc_ssh_var="$isLaneBP2C4C04BConfU00680DcUpload",
        solve_ssh_var="$isLaneBP2C4C04BConfU00680SolveUpload",
        tr_state=tr_state,
        ref_meta=ref_out,
        tr_mech=tr_mech,
        donor_meta=donor_meta,
        u2_adv=0.007900,
        step2_dt=1.0 / 220.0,
        step2_print_freq=1,
        step2_line_search=False,
        step2_extrapolation="NO",
        step1_line_search=False,
        walltime_solve_h=4,
        l0_mm=C4_L0,
        hypothesis=(
            "Case 4 (Seven-Hole) Cycle-4B Rollback Attempt 2: C03 causal prefix 1430008 Step-2 Inc-140 (u2=0.006800 mm, RF2=0.2796 kN); "
            "conforming Q4+T3 receiver (7526 el, 0 ties, 7/7 holes untouched), SP -0.27%, 10-stag -1.05%, coupled_80 -2.17%; "
            "NOLS-hold at 0.006800 + Step-2 Advance du2=+0.001100 -> 0.007900 mm (220 incs); target: full severance."
        ),
    )
    summary = {
        "schema": "C4_C04B_R125_CONFORMING_PACKAGE_SUMMARY_V1",
        "donor_job_id": "1430008.mmaster02",
        "donor_cutoff_inc": DONOR_INC,
        "l0_mm": C4_L0,
        "donor_meta": donor_meta,
        "conformity": conf,
        "hole_checks": snap_info["circle_checks"],
        "offline_reeq_checks": chk,
        "packages": meta,
    }
    (PKG_BASE / C4_C04B_PKG / "PACKAGE_BUILD_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if deploy_dc:
        try:
            h = bc1.deploy_stage_live(meta["dc"], is_stage2=False)
            print("DEPLOYED C4_C04B_DC:", json.dumps(h))
        except PermissionError as exc:
            print("DEPLOYED C4_C04B_DC_PYCACHE_WARN (files written):", exc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
