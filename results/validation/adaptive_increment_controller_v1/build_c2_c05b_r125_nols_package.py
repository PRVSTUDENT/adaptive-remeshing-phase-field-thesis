#!/usr/bin/env python3
"""Build Case 2 Cycle-5B (C05B_R125_NOLS) from the causal pre-1.0 cutoff of 1429906.mmaster02 Step-2 Inc 14
(u2=0.006170 mm, nodal max_d=0.9860 < 1.0, GP max=0.9004).

Rationale: the C05 cycle (donor = 1429906 Step-2 terminal Inc 60, nodal max_d=1.0000) failed in its
Step-1 Hold (1429908 Exit 1, repeated LINE SEARCH SCALE FACTOR=1e-4, FORCE EQUILIBRIUM NOT ACHIEVED,
"TOO MANY ATTEMPTS MADE FOR THIS INCREMENT"). The approved HND-020 instruction requires remeshing
*before* max_d reaches 1.0. This package therefore selects the latest accepted causal state of the
same job with nodal max_d < 1.0 (Inc 14) as donor; only data up to Inc 14 is used (no retrospective
leakage). Same 1.25**3 conforming T3 tip-tracking cavity recipe (0 hanging ties, hole untouched),
Step-1 Hold (default LINE SEARCH=4) then Step-2 Advance u2 0.006170 -> 0.006470 (+0.000300 mm,
explicit LINE SEARCH=0 NOLS diagnostic carried forward from the C01-C04 sequence).
"""
from __future__ import annotations

import gzip, json, math, sys
from pathlib import Path
from typing import Any, Dict, Set, Tuple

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
import build_c2_c02_conforming_package as bc2  # noqa: E402
import conforming_green_refiner as cgr  # noqa: E402
import isolated_case2_integrated_multicycle_pilot as pilot  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_ratio_sweep_2_15_125 as r2s  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402

EV_1429906_DIR = REPO_ROOT / "scratchpad/c2_nols_ev/ev_1429906"
C04_INP = PKG_BASE / "P1_case2_c04_exp5_r2_r125_nols_u0061_entryq/solve/PK_C2_C04_R125_NOLS_U0061.inp"
C05B_PKG = "P1_case2_c05b_exp5_r2_r125_nols_u00617_entryq"
CUTOFF_INC = 14


def load_1429906_cutoff(cutoff_inc: int = CUTOFF_INC) -> Tuple[aic.CommittedState, Dict[str, Any]]:
    mesh_raw = sixg.parse_case1_inp_mesh(C04_INP)
    nphys = len(mesh_raw["quads"]) + len(mesh_raw["tris"])
    dummy_offset = 2 * nphys
    dat_path = next(EV_1429906_DIR.glob("*.dat"))
    dat_incs = sixg.g0a.parse_dat_increments(dat_path)
    odb = json.loads(gzip.decompress((EV_1429906_DIR / "odb_extract.json.gz").read_bytes()))
    frames = odb["steps"][1]["frames"]
    fr_sel = None
    for fr in frames:
        if int(fr["increment"]) == cutoff_inc:
            fr_sel = fr
            break
    assert fr_sel is not None, f"increment {cutoff_inc} not found"
    d_rec = dat_incs[(2, cutoff_inc)]
    dat_u = {int(n): (float(v[0]), float(v[1])) for n, v in d_rec["phys"].items()}
    d_node = {int(n): max(0.0, min(1.0, float(d_rec["phys"][n][2]))) for n in sorted(mesh_raw["nodes"])}
    u2_mm = float(d_rec["rp"]["u2"])
    dat_rf2 = float(d_rec["rp"]["rf2"])

    gp_h: Dict[Tuple[int, int], float] = {}
    for row in fr_sel["sdvs"]["SDV2"]:
        eid = int(row[0]) - dummy_offset
        gp = int(row[1])
        val = max(0.0, float(row[2]))
        if eid in mesh_raw["quads"] and 1 <= gp <= 4:
            gp_h[(eid, gp)] = val
        elif eid in mesh_raw["tris"] and gp == 1:
            gp_h[(eid, 1)] = val
    assert len(gp_h) == 4 * len(mesh_raw["quads"]) + len(mesh_raw["tris"])

    d_elem = {}
    for eid, conn in mesh_raw["quads"].items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 4.0
    for eid, conn in mesh_raw["tris"].items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 3.0

    mesh_model = aic.MeshModel(
        nodes=mesh_raw["nodes"], quads=mesh_raw["quads"], tris=mesh_raw["tris"],
        n_top=set(mesh_raw["n_top"]), n_bottom=set(mesh_raw["n_bottom"]), n_pin=set(mesh_raw["n_pin"]),
        elem_levels={eid: 0 for eid in list(mesh_raw["quads"]) + list(mesh_raw["tris"])},
        parent_map={}, hanging_ties=[], slit_y=0.50, slit_a0=0.50,
    )
    mech = cand.compute_receiver_gp_mechanics_and_energies(
        receiver_mesh=itd2._mesh_to_transfer_dict(mesh_model),
        u_nodal=dat_u, d_nodal=d_node,
        E_GPa=osh.E_GPA, nu=osh.NU, Gc=osh.GC, l0=osh.L0, k_res=osh.K_RES,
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

    st = aic.CommittedState(
        ext_step=cutoff_inc, remesh_cycle=5, u_ext_mm=u2_mm,
        u_disp=dat_u, d_node=d_node, d_elem=d_elem, gp_h=gp_h,
        d_lb=dict(d_node), d_ub={n: 1.0 for n in d_node},
        rf2_kN=rf2_top_disc, rf2_top_kN=rf2_top_disc, rf2_bot_kN=rf2_bot_disc,
        e_elastic_kNmm=float(mech["elastic_energy_degraded"]),
        e_fracture_kNmm=float(mech["fracture_energy_at2"]),
        mesh=mesh_model, cumulative_internal_incs=cutoff_inc,
        cumulative_internal_iters=0, cumulative_internal_cutbacks=0,
    )
    meta = {
        "source_job_id": "1429906.mmaster02",
        "causal_prefix_step": 2,
        "causal_prefix_inc": cutoff_inc,
        "causal_prefix_t": float(fr_sel["frame_value"]),
        "u2_mm": u2_mm,
        "dat_rp_rf2_kN": dat_rf2,
        "discrete_rf2_top_kN": rf2_top_disc,
        "donor_max_d": float(max(d_node.values())),
        "donor_gp_max_d": float(max(float(r[2]) for r in fr_sel["sdvs"]["SDV1"])),
        "donor_e_elastic_kNmm": float(mech["elastic_energy_degraded"]),
        "donor_e_fracture_kNmm": float(mech["fracture_energy_at2"]),
        "trigger_branch": "DAMAGE_ENVELOPE (causal pre-1.0 cutoff Inc 14; nodal max_d=0.9860, GP max=0.9004)",
    }
    return st, meta


def main() -> int:
    deploy_dc = "--deploy-dc" in sys.argv[1:]
    c04_state, donor_meta = load_1429906_cutoff()
    print(f"1429906 Inc14 Terminal: u2={c04_state.u_ext_mm:.6f} RF2={c04_state.rf2_top_kN:.6f} max_d_nodal={donor_meta['donor_max_d']:.5f} gp_max={donor_meta['donor_gp_max_d']:.5f} E_el={c04_state.e_elastic_kNmm:.6e} E_fr={c04_state.e_fracture_kNmm:.6e}")

    base_donor, _ = pilot.load_causal_1429595_inc190(
        pilot.C2_V4_SOLVE_DIR / "PK_C2_C00_EXP5R2_DONOR_V4.inp", pilot.EV_1429595_DIR
    )
    m0 = base_donor.mesh
    cav_eids: Set[int] = set()
    for eid, conn in list(m0.quads.items()) + list(m0.tris.items()):
        cx = sum(m0.nodes[n][0] for n in conn) / len(conn)
        cy = sum(m0.nodes[n][1] for n in conn) / len(conn)
        if 0.50 <= cx <= 0.605 and 0.45 <= cy <= 0.575 and (math.hypot(cx - 0.65, cy - 0.65) - 0.10 >= 0.01):
            cav_eids.add(eid)
    ref_cav = r2s.build_ratio_cavity_mesh(base_donor, cav_eids, ratio=1.25 ** 3)
    assert ref_cav["conformity"]["conforming_q4_t3"]
    assert ref_cav["conformity"]["hanging_ties"] == 0
    circles = r2s.hsm.detect_circular_hole_boundaries(ref_cav["nodes"], ref_cav["quads"], ref_cav["tris"], slit_y=0.50, slit_a0=0.50)
    hole_checks = []
    for c in circles:
        min_r = min((v[0] - c["cx"]) ** 2 + (v[1] - c["cy"]) ** 2 for v in ref_cav["nodes"].values()) ** 0.5
        hole_checks.append({
            "cx": c["cx"], "cy": c["cy"], "r": c["r"],
            "min_node_radius_mm": min_r, "hole_interior_untouched": min_r >= c["r"] - 1.0e-7,
        })
    assert hole_checks and all(h["hole_interior_untouched"] for h in hole_checks)
    ref_cav["green_q4_split_count"] = 0
    ref_cav["green_t3_split_count"] = int(ref_cav["n_cav_tris"])
    ref_cav["hole_checks"] = hole_checks

    tr_state, tr_mech = cgr.transfer_donor_state_to_conforming_mesh(c04_state, ref_cav)
    tr_state.remesh_cycle = 5
    chk = bc2.run_offline_checks(c04_state, tr_state)
    print("C05B_R125 CONFORMITY:", json.dumps(ref_cav["conformity"]))
    print("C05B_R125 OFFLINE_REEQ:", json.dumps(chk, indent=2))

    meta = bc1.build_conforming_cycle_packages(
        pkg_dir_name=C05B_PKG,
        deck_name="PK_C2_C05B_R125_NOLS_U00617.inp",
        job_base="PK_C2_C05B_R125_NOLS_U00617",
        campaign_id="CROSSBENCH_EXP_V5_R2_P1_C2_C05B_R125_NOLS_U00617",
        run_dir_base="/scratchtemp/pr21vyci/runs/mode1_c2_c05b_r125_nols_u00617",
        dc_contract_id="PK_C2_C05B_R125_NOLS_U00617_EQ_DC_EXACT_BINDING_V1",
        solve_contract_id="PK_C2_C05B_R125_NOLS_U00617_EQ_EXACT_BINDING_V1",
        dc_trust_const="LANE_B_P1_C2_C05B_R125_NOLS_U00617_DC_CONTRACT_ID",
        solve_trust_const="LANE_B_P1_C2_C05B_R125_NOLS_U00617_SOLVE_CONTRACT_ID",
        dc_ssh_var="$isLaneBC2C05BR125NolsDcUpload",
        solve_ssh_var="$isLaneBC2C05BR125NolsSolveUpload",
        tr_state=tr_state,
        ref_meta=ref_cav,
        tr_mech=tr_mech,
        donor_meta=donor_meta,
        u2_adv=0.006470,
        step2_dt=0.0166667,
        step2_print_freq=1,
        step2_line_search=False,
        step2_extrapolation="NO",
        walltime_solve_h=2,
        hypothesis=(
            "HND-020 Case 2 Cycle-5B (causal pre-1.0 cutoff donor 1429906 Step-2 Inc 14, u2=0.006170 mm, "
            "nodal max_d=0.9860, GP max=0.9004; 1.25^3 conforming T3 tip-tracking cavity, 0 ties): "
            "Step-1 Hold at 0.006170 mm then Step-2 Advance (du2=+0.000300 -> 0.006470 mm, explicit "
            "LINE SEARCH=0 NOLS) after C05 (donor at max_d=1.0) stalled in Step-1 Hold (1429908 Exit 1). "
            "Tests the approved 'remesh before max_d=1.0' rule."
        ),
    )
    summary = {
        "schema": "C2_C05B_R125_CONFORMING_PACKAGE_SUMMARY_V1",
        "ratio": 1.25,
        "donor_job_id": "1429906.mmaster02",
        "donor_cutoff_inc": CUTOFF_INC,
        "conformity": ref_cav["conformity"],
        "hole_checks": hole_checks,
        "offline_reeq_checks": chk,
        "packages": meta,
    }
    (PKG_BASE / C05B_PKG / "PACKAGE_BUILD_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if deploy_dc:
        h = bc1.deploy_stage_live(meta["dc"], is_stage2=False)
        print("DEPLOYED C05B_R125_NOLS_DC:", json.dumps(h))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
