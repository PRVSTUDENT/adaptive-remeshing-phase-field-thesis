#!/usr/bin/env python3
"""Priority-1 Case 2 Cycle 3 (C03) Conforming Level-2/3 Builder from Harvested 1429873 (C02 Step-2 Terminal).

Causal provenance:
- Donor: 1429873.mmaster02 (PK_C2_C02_EXP5R2_CONF_U0058_EQ) terminal Step-2 accepted frame.
- Damage trigger: DAMAGE_ENVELOPE (max_d >= 0.50), refining the evolving crack tip + ligament corridor toward the hole.
- Transfer: Nonmatching (u, d, H) transfer + convex clamp + POS_M lift -> Step-1 Hold -> Step-2 Advance toward hole.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any, Dict, Tuple

import numpy as np
from scipy.spatial import cKDTree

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
import offline_solver_harness as osh  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402

EV_1429873_DIR = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\e0c47d0c-13c7-445f-8480-fd020fd3b95a\scratch\ev_1429873")
C02_INP = PKG_BASE / "P1_case2_c02_exp5_r2_conf_u0058_entryq/solve/PK_C2_C02_EXP5R2_CONF_U0058.inp"
C03_PKG_DIR = "P1_case2_c03_exp5_r2_conf_entryq"


def _sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def load_causal_1429873_terminal(
    inp_path: Path = C02_INP,
    ev_dir: Path = EV_1429873_DIR,
) -> Tuple[aic.CommittedState, Dict[str, Any]]:
    mesh_raw = sixg.parse_case1_inp_mesh(inp_path)
    nphys = len(mesh_raw["quads"]) + len(mesh_raw["tris"])
    dummy_offset = 2 * nphys
    dat_path = ev_dir / "PK_C2_C02_EXP5R2_CONF_U0058_EQ.dat"
    dat_incs = sixg.g0a.parse_dat_increments(dat_path)

    odb = json.loads(gzip.decompress((ev_dir / "odb_extract.json.gz").read_bytes()))
    s2_frames = odb["steps"][1]["frames"]
    fr_term = s2_frames[-1]
    term_inc = int(fr_term["increment"])
    assert (2, term_inc) in dat_incs, f"Missing (2, {term_inc}) in DAT"
    d_rec = dat_incs[(2, term_inc)]
    dat_u = {int(nid): (float(vals[0]), float(vals[1])) for nid, vals in d_rec["phys"].items()}
    d_node = {int(nid): max(0.0, min(1.0, float(d_rec["phys"][nid][2]))) for nid in sorted(mesh_raw["nodes"])}
    u2_mm = float(d_rec["rp"]["u2"])
    dat_rf2 = float(d_rec["rp"]["rf2"])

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

    c02_state = aic.CommittedState(
        ext_step=term_inc, remesh_cycle=2, u_ext_mm=u2_mm,
        u_disp=dat_u, d_node=d_node, d_elem=d_elem, gp_h=gp_h,
        d_lb=dict(d_node), d_ub={nid: 1.0 for nid in d_node},
        rf2_kN=rf2_top_disc, rf2_top_kN=rf2_top_disc, rf2_bot_kN=rf2_bot_disc,
        e_elastic_kNmm=float(mech["elastic_energy_degraded"]),
        e_fracture_kNmm=float(mech["fracture_energy_at2"]),
        mesh=mesh_model, cumulative_internal_incs=term_inc,
        cumulative_internal_iters=0, cumulative_internal_cutbacks=0,
    )
    meta = {
        "source_job_id": "1429873.mmaster02",
        "causal_prefix_step": 2,
        "causal_prefix_inc": term_inc,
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
    return c02_state, meta


def build_c03_mesh_and_transfer(c02_state: aic.CommittedState) -> Tuple[aic.CommittedState, Dict[str, Any], Dict[str, Any]]:
    base_donor, _ = pilot.load_causal_1429595_inc190(
        pilot.C2_V4_SOLVE_DIR / "PK_C2_C00_EXP5R2_DONOR_V4.inp", pilot.EV_1429595_DIR
    )
    c1_marked, _, _ = pilot.select_driver_marked_eids(base_donor, allowed_max_level=1, zz_top_frac=0.04)
    dmg_pts = [c02_state.mesh.nodes[n] for n, dv in c02_state.d_node.items() if dv >= 0.30]
    dmg_tree = cKDTree(np.array(dmg_pts, dtype=float)) if dmg_pts else None
    hole_cx, hole_cy, hole_r = 0.65, 0.65, 0.10

    # Level 2 extends forward corridor; Level 3 refines active tip envelope toward hole rim
    def c2_pred(cx: float, cy: float) -> bool:
        dist_hole_rim = math.hypot(cx - hole_cx, cy - hole_cy) - hole_r
        in_env = bool(dmg_tree is not None and dmg_tree.query([cx, cy])[0] <= 0.032)
        in_arc = (0.48 <= cx <= 0.63) and (0.47 <= cy <= 0.60) and (dist_hole_rim >= 0.004)
        return in_env or in_arc

    dmg_core = [c02_state.mesh.nodes[n] for n, dv in c02_state.d_node.items() if dv >= 0.45]
    core_tree = cKDTree(np.array(dmg_core, dtype=float)) if dmg_core else dmg_tree
    tip_info = pilot.measure_crack_tip_toward_hole(c02_state, d_thr=0.50)
    tip_xy = tip_info.get("tip_closest_hole_xy", [0.50, 0.50])

    def c3_pred(cx: float, cy: float) -> bool:
        dist_hole_rim = math.hypot(cx - hole_cx, cy - hole_cy) - hole_r
        near_core = bool(core_tree is not None and core_tree.query([cx, cy])[0] <= 0.018)
        near_tip = math.hypot(cx - tip_xy[0], cy - tip_xy[1]) <= 0.035
        return (near_core or near_tip) and (dist_hole_rim >= 0.004)

    ref_out = cgr.refine_multilevel_red_green_from_base(
        base_donor.mesh.nodes, base_donor.mesh.quads, base_donor.mesh.tris,
        bottom_nids=base_donor.mesh.n_bottom, top_nids=base_donor.mesh.n_top, pin_nids=base_donor.mesh.n_pin,
        marked_eids_by_level=[c1_marked],
        level_predicates=[lambda cx, cy: False, c2_pred, c3_pred],
    )
    tr_state, tr_mech = cgr.transfer_donor_state_to_conforming_mesh(c02_state, ref_out)
    tr_state.remesh_cycle = 3
    return tr_state, ref_out, tr_mech


def main() -> int:
    deploy = "--deploy" in sys.argv[1:]
    c02_state, donor_meta = load_causal_1429873_terminal()
    c02_tip = pilot.measure_crack_tip_toward_hole(c02_state, d_thr=0.50)
    print("C02 TERMINAL TIP (d>=0.50):", json.dumps(c02_tip), "E_el=", c02_state.e_elastic_kNmm, "E_fr=", c02_state.e_fracture_kNmm)
    tr_state, ref_out, tr_mech = build_c03_mesh_and_transfer(c02_state)
    chk = bc2.run_offline_checks(c02_state, tr_state)
    print("C03 CONFORMITY:", json.dumps(ref_out["conformity"]))
    print("C03 HOLE_CHECKS:", json.dumps(ref_out["hole_checks"]))
    print("C03 OFFLINE_REEQ:", json.dumps(chk, indent=2))

    u2_start = float(c02_state.u_ext_mm)
    u2_adv = round(u2_start + 0.000400, 6)
    meta = bc1.build_conforming_cycle_packages(
        pkg_dir_name=C03_PKG_DIR,
        deck_name="PK_C2_C03_EXP5R2_CONF.inp",
        job_base="PK_C2_C03_EXP5R2_CONF",
        campaign_id="CROSSBENCH_EXP_V5_R2_P1_CASE2_C03_CONF",
        run_dir_base="/scratchtemp/pr21vyci/runs/mode1_c2_c03_exp5r2_conf",
        dc_contract_id="PK_C2_C03_EXP5R2_CONF_EQ_DC_EXACT_BINDING_V1",
        solve_contract_id="PK_C2_C03_EXP5R2_CONF_EQ_EXACT_BINDING_V1",
        dc_trust_const="LANE_B_P1_CASE2_C03_CONF_R2_DC_CONTRACT_ID",
        solve_trust_const="LANE_B_P1_CASE2_C03_CONF_R2_SOLVE_CONTRACT_ID",
        dc_ssh_var="$isLaneBC2C03ConfDcUpload",
        solve_ssh_var="$isLaneBC2C03ConfSolveUpload",
        tr_state=tr_state,
        ref_meta=ref_out,
        tr_mech=tr_mech,
        donor_meta=donor_meta,
        u2_adv=u2_adv,
        step2_dt=0.02,
        step2_print_freq=1,
        step2_line_search=False,
        step2_extrapolation="NO",
        walltime_solve_h=2,
        hypothesis=(
            "Priority 1 C03 Level-3 conforming Red-Green (0 hanging ties) receiver from harvested 1429873 "
            f"(u2={u2_start:.6f} mm, max_d={donor_meta['donor_max_d']:.4f} >= 0.50 -> DAMAGE_ENVELOPE): transfers C02->C03, "
            f"holds at u2={u2_start:.6f} mm, then monotonic Step-2-Advance (EXTRAPOLATION=NO, NOLS, dt=0.02) to u2={u2_adv:.6f} mm "
            "demonstrating forward crack growth toward the off-axis circular hole across 3 sequential adaptive cycles."
        ),
    )
    summary = {
        "schema": "C2_C03_CONFORMING_PACKAGE_SUMMARY_V1",
        "driver_branch": "DAMAGE_ENVELOPE",
        "donor_job_id": "1429873.mmaster02",
        "donor_max_d": donor_meta["donor_max_d"],
        "conformity": ref_out["conformity"],
        "hole_checks": ref_out["hole_checks"],
        "posm_lifted_gps": tr_mech["energy_and_consistency_accounting"]["num_gps_activated_by_posm"],
        "offline_reeq_checks": chk,
        "packages": meta,
    }
    sum_path = PKG_BASE / C03_PKG_DIR / "PACKAGE_BUILD_SUMMARY.json"
    sum_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("WROTE:", sum_path)
    if deploy:
        hashes = bc1.deploy_stage_live(meta["dc"], is_stage2=False)
        print("DEPLOYED C03 STAGE1 DC:", json.dumps(hashes))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
