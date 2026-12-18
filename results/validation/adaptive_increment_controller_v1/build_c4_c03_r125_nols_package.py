#!/usr/bin/env python3
"""Build Case 4 (Seven-Hole) Cycle-3 (P2_C4_C03_CONF_U00610) from C02 causal prefix 1430003 Step-2 Inc-50.

Offline stability selection:
- C02 terminal (Step-2 Inc-70, u2=0.006200 mm) and near-snap plateau (Inc-60/65) show unstable outer-ligament
  snap under 10-stag hold (-11.3% / -23.8%).
- At C02 causal prefix Step-2 Inc-50 (u2=0.006100 mm, RF2=0.523394 kN, crack bridged Hole 4-6-7 & arrested
  at Hole 7), unbiased Red-Green refinement (DAMAGE_ENVELOPE (d<0.60) | top-150 ZZ Mises with h-target
  guard area > 4e-5 mm^2 to avoid over-refining already-fine elements; 6623 el, 0 ties, 7/7 holes untouched)
  gives SP RF2 = -0.3954% and 10-stag hold RF2 = -2.8482% (well within +-5% gate, healing 0).
- Package: Step-1 Hold 0.006100 (NOLS-hold) + Step-2 Advance 0.006100 -> 0.007100 mm (200 incs, dt=1/200).
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
for _p in (str(REPO_ROOT), str(THIS_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adaptive_increment_controller as aic  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import build_c2_c01_conforming_package as bc1  # noqa: E402
import build_c4_c01_r125_nols_package as bc4_1  # noqa: E402
import conforming_green_refiner as cgr  # noqa: E402
import isolated_case2_integrated_multicycle_pilot as pilot  # noqa: E402
import isolated_hole_snapback_and_mitigation as hsm  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402

C4_L0 = 0.0080
EV_C02_DIR = REPO_ROOT / "scratchpad/c2_nols_ev/ev_1430003"
C02_INP = PKG_BASE / "P2_case4_c02_exp5_r2_conf_u00585_entryq/solve/PK_C4_C02_EXP5R2_CONF_U00585.inp"
C4_C03_PKG = "P2_case4_c03_exp5_r2_conf_u00610_entryq"
DONOR_INC = 50
A_MIN_REFINE = 4.0e-5


def _elem_area(st: aic.CommittedState, eid: int) -> float:
    conn = st.mesh.quads.get(eid) or st.mesh.tris[eid]
    pts = [st.mesh.nodes[n] for n in conn]
    s = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        s += x1 * y2 - x2 * y1
    return 0.5 * abs(s)


def load_c02_inc(inc_n: int = DONOR_INC) -> Tuple[aic.CommittedState, Dict[str, Any], list]:
    mesh_raw = sixg.parse_case1_inp_mesh(C02_INP)
    nphys = len(mesh_raw["quads"]) + len(mesh_raw["tris"])
    dat_path = next(EV_C02_DIR.glob("*.dat"))
    dat_incs = sixg.g0a.parse_dat_increments(dat_path)
    odb = json.loads(gzip.decompress((EV_C02_DIR / "odb_extract.json.gz").read_bytes()))
    frames_by_inc = {int(fr["increment"]): fr for fr in odb["steps"][1]["frames"]}
    fr_sel = frames_by_inc[inc_n]
    d_rec = dat_incs[(2, inc_n)]

    dat_u = {int(n): (float(v[0]), float(v[1])) for n, v in d_rec["phys"].items()}
    d_node = {int(n): max(0.0, min(1.0, float(d_rec["phys"][n][2]))) for n in sorted(mesh_raw["nodes"])}
    u2_mm = float(d_rec["rp"]["u2"])
    dat_rf2 = float(d_rec["rp"]["rf2"])

    labels = [int(r[0]) for r in fr_sel["sdvs"]["SDV2"]]
    dummy_offset = 0 if max(labels) <= nphys else 2 * nphys
    gp_h: Dict[Tuple[int, int], float] = {}
    for row in fr_sel["sdvs"]["SDV2"]:
        eid = int(row[0]) - dummy_offset
        gp = int(row[1])
        val = max(0.0, float(row[2]))
        if eid in mesh_raw["quads"] and 1 <= gp <= 4:
            gp_h[(eid, gp)] = val
        elif eid in mesh_raw["tris"] and gp == 1:
            gp_h[(eid, 1)] = val
    assert len(gp_h) == 4 * len(mesh_raw["quads"]) + len(mesh_raw["tris"]), f"gp_h {len(gp_h)}"

    d_elem = {}
    for eid, conn in mesh_raw["quads"].items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 4.0
    for eid, conn in mesh_raw["tris"].items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 3.0

    mesh_model = aic.MeshModel(
        nodes=mesh_raw["nodes"], quads=mesh_raw["quads"], tris=mesh_raw["tris"],
        n_top=set(mesh_raw["n_top"]), n_bottom=set(mesh_raw["n_bottom"]), n_pin=set(mesh_raw["n_pin"]),
        elem_levels={eid: 0 for eid in list(mesh_raw["quads"]) + list(mesh_raw["tris"])},
        parent_map={}, hanging_ties=[], slit_y=-1.0, slit_a0=-1.0,
    )
    mech = cand.compute_receiver_gp_mechanics_and_energies(
        receiver_mesh=itd2._mesh_to_transfer_dict(mesh_model),
        u_nodal=dat_u, d_nodal=d_node,
        E_GPa=osh.E_GPA, nu=osh.NU, Gc=osh.GC, l0=C4_L0, k_res=osh.K_RES,
    )
    K_donor = sixg.assemble_mixed_mech_K_sparse(mesh_raw, d_elem_by_eid=d_elem)
    nn = len(mesh_raw["nodes"])
    u_vec = np.zeros(2 * nn, dtype=float)
    for nid, (u1, u2) in dat_u.items():
        u_vec[2 * (nid - 1)] = u1
        u_vec[2 * (nid - 1) + 1] = u2
    f_donor = K_donor @ u_vec
    rf2_top_disc = float(sum(f_donor[2 * (n - 1) + 1] for n in mesh_raw["n_top"]))
    rf2_bot_disc = float(sum(f_donor[2 * (n - 1) + 1] for n in mesh_raw["n_bottom"]))

    circles = hsm.detect_circular_hole_boundaries(
        mesh_raw["nodes"], mesh_raw["quads"], mesh_raw["tris"], slit_y=0.50, slit_a0=0.50
    )
    assert len(circles) == 7

    st = aic.CommittedState(
        ext_step=inc_n, remesh_cycle=2, u_ext_mm=u2_mm,
        u_disp=dat_u, d_node=d_node, d_elem=d_elem, gp_h=gp_h,
        d_lb=dict(d_node), d_ub={n: 1.0 for n in d_node},
        rf2_kN=rf2_top_disc, rf2_top_kN=rf2_top_disc, rf2_bot_kN=rf2_bot_disc,
        e_elastic_kNmm=float(mech["elastic_energy_degraded"]),
        e_fracture_kNmm=float(mech["fracture_energy_at2"]),
        mesh=mesh_model, cumulative_internal_incs=inc_n,
        cumulative_internal_iters=0, cumulative_internal_cutbacks=0,
    )
    dmax_n = max(d_node, key=lambda n: d_node[n])
    meta = {
        "source_job_id": "1430003.mmaster02",
        "causal_prefix_step": 2,
        "causal_prefix_inc": inc_n,
        "causal_prefix_t": float(fr_sel["frame_value"]),
        "u2_mm": u2_mm,
        "dat_rp_rf2_kN": dat_rf2,
        "discrete_rf2_top_kN": rf2_top_disc,
        "donor_max_d": float(max(d_node.values())),
        "donor_max_d_xy_mm": list(mesh_raw["nodes"][dmax_n]),
        "donor_gp_max_d": float(max(float(r[2]) for r in fr_sel["sdvs"]["SDV1"])),
        "donor_e_elastic_kNmm": float(mech["elastic_energy_degraded"]),
        "donor_e_fracture_kNmm": float(mech["fracture_energy_at2"]),
        "l0_mm": C4_L0,
        "cutoff_selection_note": (
            "C02 terminal inc 70 (u2=0.006200) and inc 60/65 (u2=0.006150/0.006175) gave 10-stag hold RF2 -11.3% / -23.8%; "
            "selected causal prefix Step-2 Inc-50 (u2=0.006100, RF2=0.523394 kN, arrested at Hole 7 rim) with unbiased "
            "DAMAGE_ENVELOPE (d<0.60) | top-150 ZZ Mises & area > 4e-5 target check (10-stag hold RF2 -2.85%)."
        ),
        "dummy_offset_used": dummy_offset,
    }
    return st, meta, circles


def main() -> int:
    deploy_dc = "--deploy-dc" in sys.argv[1:]
    donor_state, donor_meta, circles = load_c02_inc(DONOR_INC)
    print(f"Case 4 C02 inc={DONOR_INC}: u2={donor_state.u_ext_mm:.6f} RF2={donor_state.rf2_top_kN:.6f} max_d={donor_meta['donor_max_d']:.5f}")

    marked_all, branch, _ = pilot.select_driver_marked_eids(donor_state, allowed_max_level=1, zz_top_frac=0.02)
    zz_err = pilot.compute_offline_zz_mises_error_proxy(donor_state.mesh, donor_state.u_disp, donor_state.d_elem)
    top_zz = set(sorted(zz_err, key=lambda e: zz_err[e], reverse=True)[:150])
    cand_eids = {e for e in marked_all if donor_state.d_elem[e] < 0.60} | top_zz
    marked = sorted(e for e in cand_eids if _elem_area(donor_state, e) > A_MIN_REFINE and donor_state.d_elem[e] < 0.60)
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
    tr_state.remesh_cycle = 3
    chk = bc4_1.run_case4_offline_checks(donor_state, tr_state)
    print("C4_C03 CONFORMITY:", json.dumps(conf))
    print("C4_C03 OFFLINE_REEQ:", json.dumps(chk, indent=2))

    meta = bc1.build_conforming_cycle_packages(
        pkg_dir_name=C4_C03_PKG,
        deck_name="PK_C4_C03_EXP5R2_CONF_U00610.inp",
        job_base="PK_C4_C03_EXP5R2_CONF_U00610",
        campaign_id="CROSSBENCH_EXP_V5_R2_P2_C4_C03_CONF_U00610",
        run_dir_base="/scratchtemp/pr21vyci/runs/mode1_c4_c03_exp5r2_conf_u00610",
        dc_contract_id="PK_C4_C03_EXP5R2_CONF_U00610_EQ_DC_EXACT_BINDING_V1",
        solve_contract_id="PK_C4_C03_EXP5R2_CONF_U00610_EQ_EXACT_BINDING_V1",
        dc_trust_const="LANE_B_P2_C4_C03_CONF_U00610_DC_CONTRACT_ID",
        solve_trust_const="LANE_B_P2_C4_C03_CONF_U00610_SOLVE_CONTRACT_ID",
        dc_ssh_var="$isLaneBP2C4C03ConfU00610DcUpload",
        solve_ssh_var="$isLaneBP2C4C03ConfU00610SolveUpload",
        tr_state=tr_state,
        ref_meta=ref_out,
        tr_mech=tr_mech,
        donor_meta=donor_meta,
        u2_adv=0.007100,
        step2_dt=1.0 / 200.0,
        step2_print_freq=1,
        step2_line_search=False,
        step2_extrapolation="NO",
        step1_line_search=False,
        walltime_solve_h=4,
        l0_mm=C4_L0,
        hypothesis=(
            "Case 4 (Seven-Hole) Cycle-3: C02 causal prefix 1430003 Step-2 Inc-50 (u2=0.006100 mm, RF2=0.5234 kN); "
            "conforming Q4+T3 receiver (0 ties, 7/7 holes untouched), flank-aware transfer (slit_y=-1, l0=0.0080 mm), "
            "NOLS-hold at 0.006100 + Step-2 Advance du2=+0.001000 -> 0.007100 mm (200 incs); gate: ROLLBACK-ON-GATE-BREACH."
        ),
    )
    summary = {
        "schema": "C4_C03_R125_CONFORMING_PACKAGE_SUMMARY_V1",
        "donor_job_id": "1430003.mmaster02",
        "donor_cutoff_inc": DONOR_INC,
        "l0_mm": C4_L0,
        "donor_meta": donor_meta,
        "conformity": conf,
        "hole_checks": snap_info["circle_checks"],
        "offline_reeq_checks": chk,
        "packages": meta,
    }
    (PKG_BASE / C4_C03_PKG / "PACKAGE_BUILD_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if deploy_dc:
        try:
            h = bc1.deploy_stage_live(meta["dc"], is_stage2=False)
            print("DEPLOYED C4_C03_DC:", json.dumps(h))
        except PermissionError as exc:
            print("DEPLOYED C4_C03_DC_PYCACHE_WARN (files written):", exc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
