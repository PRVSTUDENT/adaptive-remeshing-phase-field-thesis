#!/usr/bin/env python3
"""Priority-1 Case 2 Cycle 2 (C02) Conforming Level-2 Builder from Harvested 1429847 (C01_R2 Step-2 Inc-40).

Causal provenance:
- Donor: 1429847.mmaster02 (PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ) Step-2 Inc-40 (t=1.0, u2=0.005800 mm).
- Damage trigger: max_d = 0.693058 >= 0.50 (nodal U3 / DAT) & max_sdv1 = 0.523843 >= 0.50 (IP ODB)
  -> DAMAGE_ENVELOPE branch explicitly authorized over offline ZZ-proxy fallback.
- Refinement: 2-level Red-Green conforming Q4+T3 from base Case 2 mesh (0 hanging ties).
- Transfer: Nonmatching (u, d, H) transfer + convex clamp + POS_M lift -> C02 hold at u2=0.005800 mm
  then Step-2-Advance (EXTRAPOLATION=NO, NOLS) to u2=0.006050 mm for forward crack propagation toward hole.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any, Callable, Dict, Set, Tuple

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
import conforming_green_refiner as cgr  # noqa: E402
import isolated_case2_integrated_multicycle_pilot as pilot  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402

EV_1429847_DIR = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\e0c47d0c-13c7-445f-8480-fd020fd3b95a\scratch\ev_1429847")
C01_R2_INP = PKG_BASE / "P1_case2_c01_exp5_r2_conf_u0055_r2_entryq/solve/PK_C2_C01_EXP5R2_CONF_U0055_R2.inp"
C02_PKG_DIR = "P1_case2_c02_exp5_r2_conf_u0058_entryq"


def _sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def load_causal_1429847_step2_inc40(
    inp_path: Path = C01_R2_INP,
    ev_dir: Path = EV_1429847_DIR,
) -> Tuple[aic.CommittedState, Dict[str, Any]]:
    mesh_raw = sixg.parse_case1_inp_mesh(inp_path)
    nphys = len(mesh_raw["quads"]) + len(mesh_raw["tris"])
    dummy_offset = 2 * nphys
    dat_path = ev_dir / "PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ.dat"
    dat_incs = sixg.g0a.parse_dat_increments(dat_path)
    d240 = dat_incs[(2, 40)]
    dat_u = {int(nid): (float(vals[0]), float(vals[1])) for nid, vals in d240["phys"].items()}
    d_node = {int(nid): max(0.0, min(1.0, float(d240["phys"][nid][2]))) for nid in sorted(mesh_raw["nodes"])}
    u2_mm = float(d240["rp"]["u2"])
    dat_rf2 = float(d240["rp"]["rf2"])

    odb = json.loads(gzip.decompress((ev_dir / "odb_extract.json.gz").read_bytes()))
    fr_term = odb["steps"][1]["frames"][-1]
    assert int(fr_term["increment"]) == 40
    gp_h: Dict[Tuple[int, int], float] = {}
    for row in fr_term["sdvs"]["SDV2"]:
        eid = int(row[0]) - dummy_offset
        gp = int(row[1])
        val = max(0.0, float(row[2]))
        if eid in mesh_raw["quads"] and 1 <= gp <= 4:
            gp_h[(eid, gp)] = val
        elif eid in mesh_raw["tris"] and gp == 1:
            gp_h[(eid, 1)] = val
    assert len(gp_h) == 4 * len(mesh_raw["quads"]) + len(mesh_raw["tris"])

    d_elem: Dict[int, float] = {}
    for eid, conn in mesh_raw["quads"].items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 4.0
    for eid, conn in mesh_raw["tris"].items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 3.0

    mesh_model = aic.MeshModel(
        nodes=mesh_raw["nodes"],
        quads=mesh_raw["quads"],
        tris=mesh_raw["tris"],
        n_top=set(mesh_raw["n_top"]),
        n_bottom=set(mesh_raw["n_bottom"]),
        n_pin=set(mesh_raw["n_pin"]),
        elem_levels={eid: 0 for eid in list(mesh_raw["quads"]) + list(mesh_raw["tris"])},
        parent_map={},
        hanging_ties=[],
        slit_y=0.50,
        slit_a0=0.50,
    )
    mech = cand.compute_receiver_gp_mechanics_and_energies(
        receiver_mesh=itd2._mesh_to_transfer_dict(mesh_model),
        u_nodal=dat_u,
        d_nodal=d_node,
        E_GPa=osh.E_GPA,
        nu=osh.NU,
        Gc=osh.GC,
        l0=osh.L0,
        k_res=osh.K_RES,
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

    c01_state = aic.CommittedState(
        ext_step=50,
        remesh_cycle=1,
        u_ext_mm=u2_mm,
        u_disp=dat_u,
        d_node=d_node,
        d_elem=d_elem,
        gp_h=gp_h,
        d_lb=dict(d_node),
        d_ub={nid: 1.0 for nid in d_node},
        rf2_kN=rf2_top_disc,
        rf2_top_kN=rf2_top_disc,
        rf2_bot_kN=rf2_bot_disc,
        e_elastic_kNmm=float(mech["elastic_energy_degraded"]),
        e_fracture_kNmm=float(mech["fracture_energy_at2"]),
        mesh=mesh_model,
        cumulative_internal_incs=50,
        cumulative_internal_iters=0,
        cumulative_internal_cutbacks=0,
    )
    meta = {
        "source_job_id": "1429847.mmaster02",
        "causal_prefix_step": 2,
        "causal_prefix_inc": 40,
        "causal_prefix_t": float(fr_term["frame_value"]),
        "held_out_future_t_range": [],
        "source_inp": str(inp_path.relative_to(REPO_ROOT).as_posix()),
        "source_inp_sha256": _sha256_upper(inp_path),
        "odb_extract_sha256": _sha256_upper(ev_dir / "odb_extract.json.gz"),
        "dat_sha256": _sha256_upper(dat_path),
        "u2_mm": u2_mm,
        "dat_rp_rf2_kN": dat_rf2,
        "discrete_rf2_top_kN": rf2_top_disc,
        "donor_max_d": float(max(d_node.values())),
        "donor_e_elastic_kNmm": float(mech["elastic_energy_degraded"]),
        "donor_e_fracture_kNmm": float(mech["fracture_energy_at2"]),
        "trigger_branch": "DAMAGE_ENVELOPE",
    }
    return c01_state, meta


def build_c02_level2_mesh_and_transfer(
    c01_state: aic.CommittedState,
) -> Tuple[aic.CommittedState, Dict[str, Any], Dict[str, Any]]:
    # Reconstruct exact Level-1 marked base element set from 1429595 C00 donor + C02 damage envelope predicate
    base_donor, _ = pilot.load_causal_1429595_inc190(
        pilot.C2_V4_SOLVE_DIR / "PK_C2_C00_EXP5R2_DONOR_V4.inp", pilot.EV_1429595_DIR
    )
    c1_marked, branch1, _ = pilot.select_driver_marked_eids(base_donor, allowed_max_level=1, zz_top_frac=0.04)

    from scipy.spatial import cKDTree
    dmg_pts = [c01_state.mesh.nodes[n] for n, dv in c01_state.d_node.items() if dv >= 0.25]
    dmg_tree = cKDTree(np.array(dmg_pts, dtype=float)) if dmg_pts else None
    hole_cx, hole_cy, hole_r = 0.65, 0.65, 0.10

    def c2_pred(cx: float, cy: float) -> bool:
        # Mark Level-1 cells near the evolving tip damage envelope (d >= 0.25) and ligament toward hole rim
        dist_hole_rim = math.hypot(cx - hole_cx, cy - hole_cy) - hole_r
        in_damage_env = bool(dmg_tree is not None and dmg_tree.query([cx, cy])[0] <= 0.028)
        in_forward_arc = (0.48 <= cx <= 0.60) and (0.47 <= cy <= 0.58) and (dist_hole_rim >= 0.005)
        return in_damage_env or in_forward_arc

    ref_out = cgr.refine_multilevel_red_green_from_base(
        base_donor.mesh.nodes,
        base_donor.mesh.quads,
        base_donor.mesh.tris,
        bottom_nids=base_donor.mesh.n_bottom,
        top_nids=base_donor.mesh.n_top,
        pin_nids=base_donor.mesh.n_pin,
        marked_eids_by_level=[c1_marked],
        level_predicates=[lambda cx, cy: False, c2_pred],
    )
    tr_state, tr_mech = cgr.transfer_donor_state_to_conforming_mesh(c01_state, ref_out)
    tr_state.remesh_cycle = 2
    return tr_state, ref_out, tr_mech


def run_offline_checks(c01_state: aic.CommittedState, tr_state: aic.CommittedState) -> Dict[str, Any]:
    bk = osh.RealStaggeredCase1Backend()
    sp_bk = osh.RealMixedReeqBackend()
    sp_res = sp_bk.solve_fixed_load_reequilibration(tr_state.clone())
    sp_heal = sum(1 for n in tr_state.mesh.nodes if sp_res.d_node[n] < tr_state.d_lb[n] - 1e-7)

    cp_res = bk.solve_fixed_load_reequilibration(tr_state.clone(), record_trace=True)
    cp_heal = sum(1 for n in tr_state.mesh.nodes if cp_res.d_node[n] < tr_state.d_lb[n] - 1e-7)

    def _pct(new: float, old: float) -> float:
        return 100.0 * (new - old) / (abs(old) if abs(old) > 1e-18 else 1.0)

    return {
        "c01_elems": len(c01_state.mesh.quads) + len(c01_state.mesh.tris),
        "c02_elems": len(tr_state.mesh.quads) + len(tr_state.mesh.tris),
        "c02_q4": len(tr_state.mesh.quads),
        "c02_t3": len(tr_state.mesh.tris),
        "c02_nodes": len(tr_state.mesh.nodes),
        "single_pass": {
            "converged": sp_res.converged,
            "rf2_kN": sp_res.rf2_top_kN,
            "rf2_jump_pct": _pct(sp_res.rf2_top_kN, c01_state.rf2_top_kN),
            "e_el_jump_pct": _pct(sp_res.e_elastic_kNmm, c01_state.e_elastic_kNmm),
            "e_fr_jump_pct": _pct(sp_res.e_fracture_kNmm, c01_state.e_fracture_kNmm),
            "max_d": max(sp_res.d_node.values()),
            "heal_d_gt_1e7": sp_heal,
        },
        "coupled": {
            "converged": cp_res.converged,
            "rf2_kN": cp_res.rf2_top_kN,
            "rf2_jump_pct": _pct(cp_res.rf2_top_kN, c01_state.rf2_top_kN),
            "e_el_jump_pct": _pct(cp_res.e_elastic_kNmm, c01_state.e_elastic_kNmm),
            "e_fr_jump_pct": _pct(cp_res.e_fracture_kNmm, c01_state.e_fracture_kNmm),
            "max_d": max(cp_res.d_node.values()),
            "heal_d_gt_1e7": cp_heal,
            "mech_res_kN": cp_res.mech_free_res_kN,
            "kkt_res_kNmm": cp_res.phase_kkt_res_kNmm,
        },
    }


def main() -> int:
    deploy = "--deploy" in sys.argv[1:]
    c01_state, donor_meta = load_causal_1429847_step2_inc40()
    tr_state, ref_out, tr_mech = build_c02_level2_mesh_and_transfer(c01_state)
    chk = run_offline_checks(c01_state, tr_state)
    print("C02 CONFORMITY:", json.dumps(ref_out["conformity"]))
    print("C02 HOLE_CHECKS:", json.dumps(ref_out["hole_checks"]))
    print("C02 OFFLINE_REEQ:", json.dumps(chk, indent=2))

    # Advance 0.005800 -> 0.006100 mm (dt=0.025 -> 40 incs, EXTRAPOLATION=NO, NOLS) for forward crack growth toward hole
    meta = bc1.build_conforming_cycle_packages(
        pkg_dir_name=C02_PKG_DIR,
        deck_name="PK_C2_C02_EXP5R2_CONF_U0058.inp",
        job_base="PK_C2_C02_EXP5R2_CONF_U0058",
        campaign_id="CROSSBENCH_EXP_V5_R2_P1_CASE2_C02_CONF_U0058",
        run_dir_base="/scratchtemp/pr21vyci/runs/mode1_c2_c02_exp5r2_conf_u0058",
        dc_contract_id="PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC_EXACT_BINDING_V1",
        solve_contract_id="PK_C2_C02_EXP5R2_CONF_U0058_EQ_EXACT_BINDING_V1",
        dc_trust_const="LANE_B_P1_CASE2_C02_CONF_U0058_R2_DC_CONTRACT_ID",
        solve_trust_const="LANE_B_P1_CASE2_C02_CONF_U0058_R2_SOLVE_CONTRACT_ID",
        dc_ssh_var="$isLaneBC2C02ConfU0058DcUpload",
        solve_ssh_var="$isLaneBC2C02ConfU0058SolveUpload",
        tr_state=tr_state,
        ref_meta=ref_out,
        tr_mech=tr_mech,
        donor_meta=donor_meta,
        u2_adv=0.006100,
        step2_dt=0.025,
        step2_print_freq=1,
        step2_line_search=False,
        step2_extrapolation="NO",
        walltime_solve_h=2,
        hypothesis=(
            "Priority 1 C02 Level-2 conforming Red-Green (0 hanging ties) receiver from harvested 1429847 Step-2 Inc-40 "
            f"(u2=0.005800 mm, max_d=0.6931 >= 0.50 -> DAMAGE_ENVELOPE): transfers C01->C02, holds at 0.005800 mm, "
            "then monotonic Step-2-Advance (EXTRAPOLATION=NO, NOLS, dt=0.025) to u2=0.006100 mm (forward crack propagation toward hole)."
        ),
    )
    summary = {
        "schema": "C2_C02_CONFORMING_PACKAGE_SUMMARY_V1",
        "driver_branch": "DAMAGE_ENVELOPE",
        "donor_job_id": "1429847.mmaster02",
        "donor_max_d": donor_meta["donor_max_d"],
        "conformity": ref_out["conformity"],
        "hole_checks": ref_out["hole_checks"],
        "posm_lifted_gps": tr_mech["energy_and_consistency_accounting"]["num_gps_activated_by_posm"],
        "offline_reeq_checks": chk,
        "packages": meta,
    }
    sum_path = PKG_BASE / C02_PKG_DIR / "PACKAGE_BUILD_SUMMARY.json"
    sum_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("WROTE:", sum_path)
    if deploy:
        hashes = bc1.deploy_stage_live(meta["dc"], is_stage2=False)
        print("DEPLOYED C02 STAGE1 DC:", json.dumps(hashes))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
