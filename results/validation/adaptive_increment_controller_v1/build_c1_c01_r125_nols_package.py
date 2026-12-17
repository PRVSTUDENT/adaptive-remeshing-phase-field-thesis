#!/usr/bin/env python3
"""Build Case 1 Cycle-1 (P0_C1_C01_R125_NOLS_U00693) from 1429623.mmaster02 causal early-trigger cutoff.

HND-021 second-shift authorized Case 1 multi-cycle loop using the proven recipe:
  early trigger max_d 0.30-0.40, 1.25x conforming Q4+T3 cavity, smaller du2,
  NOLS-hold declared protocol (Step-1 LINE SEARCH=0) + Step-2 NOLS.
Donor: 1429623.mmaster02 Step-1 Inc 288 (nodal max_d ~0.3748, u2=0.006934 mm); only data up to Inc 288 used.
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
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_ratio_sweep_2_15_125 as r2s  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402

EV_1429623_DIR = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\75c8a792-7876-4655-8103-85abfbbfd268\scratch\ckpt_audit_ev_r2\P0_CASE1_V7_R2_HOLD")
C1_DONOR_INP = PKG_BASE / "P0_case1_c00_exp5_r2_donor_v7_entryq/solve/PK_C1_C00_EXP5R2_DONOR_V7.inp"
CUTOFF_STEP = 1
CUTOFF_INC = 288
C1_PKG = "P0_case1_c01_exp5_r2_r125_nols_u00693_entryq"


def load_case1_cutoff(step: int = CUTOFF_STEP, inc: int = CUTOFF_INC) -> Tuple[aic.CommittedState, Dict[str, Any]]:
    mesh_raw = sixg.parse_case1_inp_mesh(C1_DONOR_INP)
    nphys = len(mesh_raw["quads"]) + len(mesh_raw["tris"])
    dat_path = EV_1429623_DIR / "PK_C1_C00_EXP5R2_DONOR_V7_EQ.dat"
    dat_incs = sixg.g0a.parse_dat_increments(dat_path)
    odb = json.loads(gzip.decompress((EV_1429623_DIR / "odb_extract.json.gz").read_bytes()))
    fr_sel = None
    for fr in odb["steps"][0]["frames"]:
        if int(fr["increment"]) == inc:
            fr_sel = fr
            break
    assert fr_sel is not None, f"increment {inc} not found in donor odb"
    d_rec = dat_incs[(step, inc)]
    dat_u = {int(n): (float(v[0]), float(v[1])) for n, v in d_rec["phys"].items()}
    d_node = {int(n): max(0.0, min(1.0, float(d_rec["phys"][n][2]))) for n in sorted(mesh_raw["nodes"])}
    u2_mm = float(d_rec["rp"]["u2"])
    dat_rf2 = float(d_rec["rp"]["rf2"])

    # SDV rows may carry the 2*nphys dummy-elements offset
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
        ext_step=inc, remesh_cycle=0, u_ext_mm=u2_mm,
        u_disp=dat_u, d_node=d_node, d_elem=d_elem, gp_h=gp_h,
        d_lb=dict(d_node), d_ub={n: 1.0 for n in d_node},
        rf2_kN=rf2_top_disc, rf2_top_kN=rf2_top_disc, rf2_bot_kN=rf2_bot_disc,
        e_elastic_kNmm=float(mech["elastic_energy_degraded"]),
        e_fracture_kNmm=float(mech["fracture_energy_at2"]),
        mesh=mesh_model, cumulative_internal_incs=inc,
        cumulative_internal_iters=0, cumulative_internal_cutbacks=0,
    )
    meta = {
        "source_job_id": "1429623.mmaster02",
        "causal_prefix_step": step,
        "causal_prefix_inc": inc,
        "causal_prefix_t": float(fr_sel["frame_value"]),
        "u2_mm": u2_mm,
        "dat_rp_rf2_kN": dat_rf2,
        "discrete_rf2_top_kN": rf2_top_disc,
        "donor_max_d": float(max(d_node.values())),
        "donor_gp_max_d": float(max(float(r[2]) for r in fr_sel["sdvs"]["SDV1"])),
        "donor_e_elastic_kNmm": float(mech["elastic_energy_degraded"]),
        "donor_e_fracture_kNmm": float(mech["fracture_energy_at2"]),
        "trigger_branch": "DAMAGE_ENVELOPE (causal early-trigger cutoff Step-1 Inc 288; nodal max_d ~0.3748 in 0.30-0.40)",
        "dummy_offset_used": dummy_offset,
    }
    return st, meta


def main() -> int:
    deploy_dc = "--deploy-dc" in sys.argv[1:]
    donor_state, donor_meta = load_case1_cutoff()
    print(f"1429623 Inc{CUTOFF_INC}: u2={donor_state.u_ext_mm:.6f} RF2={donor_state.rf2_top_kN:.6f} max_d={donor_meta['donor_max_d']:.5f} gp_max={donor_meta['donor_gp_max_d']:.5f} E_el={donor_state.e_elastic_kNmm:.6e} E_fr={donor_state.e_fracture_kNmm:.6e}")
    m0 = donor_state.mesh
    cav_eids: Set[int] = set()
    for eid, conn in list(m0.quads.items()) + list(m0.tris.items()):
        cx = sum(m0.nodes[n][0] for n in conn) / len(conn)
        cy = sum(m0.nodes[n][1] for n in conn) / len(conn)
        if 0.50 <= cx <= 0.58 and 0.45 <= cy <= 0.55:
            cav_eids.add(eid)
    ref_cav = r2s.build_ratio_cavity_mesh(donor_state, cav_eids, ratio=1.25)
    assert ref_cav["conformity"]["conforming_q4_t3"]
    assert ref_cav["conformity"]["hanging_ties"] == 0
    ref_cav["green_q4_split_count"] = 0
    ref_cav["green_t3_split_count"] = int(ref_cav["n_cav_tris"])
    ref_cav["hole_checks"] = []
    tr_state, tr_mech = cgr.transfer_donor_state_to_conforming_mesh(donor_state, ref_cav)
    tr_state.remesh_cycle = 1
    chk = bc2.run_offline_checks(donor_state, tr_state)
    print("C1_C01 CONFORMITY:", json.dumps(ref_cav["conformity"]))
    print("C1_C01 OFFLINE_REEQ:", json.dumps(chk, indent=2))

    meta = bc1.build_conforming_cycle_packages(
        pkg_dir_name=C1_PKG,
        deck_name="PK_C1_C01_R125_NOLS_U00693.inp",
        job_base="PK_C1_C01_R125_NOLS_U00693",
        campaign_id="CROSSBENCH_EXP_V5_R2_P0_C1_C01_R125_NOLS_U00693",
        run_dir_base="/scratchtemp/pr21vyci/runs/mode1_c1_c01_r125_nols_u00693",
        dc_contract_id="PK_C1_C01_R125_NOLS_U00693_EQ_DC_EXACT_BINDING_V1",
        solve_contract_id="PK_C1_C01_R125_NOLS_U00693_EQ_EXACT_BINDING_V1",
        dc_trust_const="LANE_B_P0_C1_C01_R125_NOLS_U00693_DC_CONTRACT_ID",
        solve_trust_const="LANE_B_P0_C1_C01_R125_NOLS_U00693_SOLVE_CONTRACT_ID",
        dc_ssh_var="$isLaneBP0C1C01R125NolsDcUpload",
        solve_ssh_var="$isLaneBP0C1C01R125NolsSolveUpload",
        tr_state=tr_state,
        ref_meta=ref_cav,
        tr_mech=tr_mech,
        donor_meta=donor_meta,
        u2_adv=0.007234,
        step2_dt=0.0166667,
        step2_print_freq=1,
        step2_line_search=False,
        step2_extrapolation="NO",
        step1_line_search=False,
        walltime_solve_h=2,
        hypothesis=(
            "HND-021 second-shift Case 1 multi-cycle loop (C01): donor 1429623 Step-1 Inc 288 causal early-trigger cutoff "
            "(u2=0.006934 mm, nodal max_d~0.375 in 0.30-0.40); 1.25x conforming Q4+T3 tip cavity (no holes, 0 ties); "
            "Step-1 Hold at 0.006934 mm then Step-2 Advance du2=+0.000300 -> 0.007234 mm, LINE SEARCH=0 (NOLS-hold "
            "declared protocol per HND-021)."
        ),
    )
    summary = {
        "schema": "C1_C01_R125_CONFORMING_PACKAGE_SUMMARY_V1",
        "ratio": 1.25,
        "donor_job_id": "1429623.mmaster02",
        "donor_cutoff_inc": CUTOFF_INC,
        "conformity": ref_cav["conformity"],
        "offline_reeq_checks": chk,
        "packages": meta,
    }
    (PKG_BASE / C1_PKG / "PACKAGE_BUILD_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if deploy_dc:
        h = bc1.deploy_stage_live(meta["dc"], is_stage2=False)
        print("DEPLOYED C1_C01_DC:", json.dumps(h))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
