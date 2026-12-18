#!/usr/bin/env python3
"""Build Case 4 (Seven-Hole) Cycle-1 (P2_C4_C01_CONF_U00565) from V7C causal donor 1429962 Step-1 Inc-733.

Causal & G2/G6 provenance:
- Donor job: 1429962.mmaster02 (PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_EQ, Exit 0, 29:05, l0=0.0080 mm).
- V7C terminal audit (G_CKPT_AUDIT_1429962_C4_V7C_COSINE_HOLD.json) had G1/G3/G4/G5 PASS,
  G2 FAIL (5.958e-6 > 1e-6) and G6 ramp FAIL (3.784e-5 / -2.516e-4) at post-snap terminal inc 2010 (max_d=1.0).
  Per C4_FIRST_REMESH_PREPARATION_V7C_DONOR_20261217.md, G2/G6 are non-blocking quality caveats, and
  offline check at terminal inc 2010 confirmed 10-stag hold RF2 -22.25% (supercritical post-snap).
- Selected causal donor cutoff: Step 1 Inc 733 (u2=0.005650 mm, RF2=0.74828 kN, max_d=0.3001 at Hole-6 rim
  (0.65,0.60)), strictly pre-peak (V7C peak inc 1535, u2=0.006385 mm, RF2=0.8055 kN).
- Receiver: conforming Red-Green Q4+T3 (0 hanging ties, 7/7 circular holes verified untouched) +
  flank-aware transfer (slit_y=-1.0, slit_a0=-1.0, l0=0.0080 mm) + SP & 10-stag/80-stag continuity checks.
- Package: Step-1 Hold 0.005650 (NOLS-hold) + Step-2 Advance 0.005650 -> 0.006050 mm (40 incs, dt=0.025).
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path
from typing import Any, Dict, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
from matplotlib.patches import Circle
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
import isolated_hole_snapback_and_mitigation as hsm  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402

C4_L0 = 0.0080
EV_V7C_DIR = REPO_ROOT / "scratchpad/c2_nols_ev/ev_1429962"
V7C_INP = PKG_BASE / "P2_case4_exp5_r2_seven_hole_v7c_entryq/solve/PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C.inp"
C4_C01_PKG = "P2_case4_c01_exp5_r2_conf_u00565_entryq"
DONOR_INC = 733


def load_v7c_inc(inc_n: int = DONOR_INC) -> Tuple[aic.CommittedState, Dict[str, Any], list]:
    mesh_raw = sixg.parse_case1_inp_mesh(V7C_INP)
    nphys = len(mesh_raw["quads"]) + len(mesh_raw["tris"])
    dat_path = next(EV_V7C_DIR.glob("*.dat"))
    dat_incs = sixg.g0a.parse_dat_increments(dat_path)
    odb = json.loads(gzip.decompress((EV_V7C_DIR / "odb_extract.json.gz").read_bytes()))
    frames_by_inc = {int(fr["increment"]): fr for fr in odb["steps"][0]["frames"]}
    fr_sel = frames_by_inc[inc_n]
    d_rec = dat_incs[(1, inc_n)]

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
    assert len(circles) == 7, f"Expected 7 holes, got {len(circles)}"

    st = aic.CommittedState(
        ext_step=inc_n, remesh_cycle=0, u_ext_mm=u2_mm,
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
        "source_job_id": "1429962.mmaster02",
        "causal_prefix_step": 1,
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
        "g2_g6_donor_caveat": (
            "V7C terminal audit (inc 2010) failed G2 (5.958e-6 > 1e-6) and G6 ramp (3.784e-5 / -2.516e-4) "
            "after post-peak snap; non-blocking quality caveats per C4_FIRST_REMESH_PREPARATION_V7C_DONOR_20261217.md. "
            "Selected causal prefix inc 733 (u2=0.005650 mm, max_d=0.3001) is strictly pre-peak/pre-snap."
        ),
        "dummy_offset_used": dummy_offset,
    }
    return st, meta, circles


def run_case4_offline_checks(donor_state: aic.CommittedState, tr_state: aic.CommittedState) -> Dict[str, Any]:
    prev_l0 = osh.L0
    osh.L0 = C4_L0
    try:
        sp = osh.RealMixedReeqBackend().solve_fixed_load_reequilibration(tr_state.clone())
        r10 = osh.RealStaggeredCase1Backend(max_stag_per_inc=10, l0_mm=C4_L0).solve_fixed_load_reequilibration(tr_state.clone())
        cp = osh.RealStaggeredCase1Backend(max_stag_per_inc=80, l0_mm=C4_L0).solve_fixed_load_reequilibration(tr_state.clone())
    finally:
        osh.L0 = prev_l0

    def _pack(res: aic.TrialStepResult) -> Dict[str, Any]:
        h_d = sum(1 for n in tr_state.d_node if res.d_node[n] < tr_state.d_node[n] - 1e-7)
        h_h = sum(1 for k in tr_state.gp_h if res.gp_h[k] < tr_state.gp_h[k] - 1e-10)
        return {
            "converged": bool(res.converged),
            "iters": int(res.internal_iters),
            "rf2_kN": float(res.rf2_top_kN),
            "rf2_jump_pct": (res.rf2_top_kN / donor_state.rf2_top_kN - 1.0) * 100.0,
            "e_el_jump_pct": (res.e_elastic_kNmm / donor_state.e_elastic_kNmm - 1.0) * 100.0,
            "e_fr_jump_pct": (res.e_fracture_kNmm / donor_state.e_fracture_kNmm - 1.0) * 100.0,
            "max_d": float(max(res.d_node.values())),
            "heal_d_gt_1e7": int(h_d),
            "heal_h_gt_1e10": int(h_h),
            "mech_res_kN": float(res.mech_free_res_kN),
            "kkt_res_kNmm": float(res.phase_kkt_res_kNmm),
        }

    return {
        "l0_mm": C4_L0,
        "donor_elems": len(donor_state.mesh.quads) + len(donor_state.mesh.tris),
        "receiver_elems": len(tr_state.mesh.quads) + len(tr_state.mesh.tris),
        "receiver_q4": len(tr_state.mesh.quads),
        "receiver_t3": len(tr_state.mesh.tris),
        "receiver_nodes": len(tr_state.mesh.nodes),
        "single_pass": _pack(sp),
        "staggered_10inc_proxy": _pack(r10),
        "coupled_80iter": _pack(cp),
    }


def plot_donor_vs_receiver(donor_state: aic.CommittedState, tr_state: aic.CommittedState, circles: list, chk: Dict[str, Any]) -> Path:
    fig_dir = THIS_DIR / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 5.6), dpi=200)
    panels = [
        (axes[0], donor_state.mesh, donor_state.d_node,
         f"V7C Donor (inc={DONOR_INC}, u2={donor_state.u_ext_mm:.6f} mm)\n"
         f"{len(donor_state.mesh.quads)+len(donor_state.mesh.tris)} el (Q4={len(donor_state.mesh.quads)}, T3={len(donor_state.mesh.tris)}), "
         f"max_d={max(donor_state.d_node.values()):.4f}, RF2={donor_state.rf2_top_kN:.4f} kN"),
        (axes[1], tr_state.mesh, tr_state.d_node,
         f"C01 Conforming Receiver (0 hanging ties, 7/7 holes OK)\n"
         f"{chk['receiver_elems']} el (Q4={chk['receiver_q4']}, T3={chk['receiver_t3']}), "
         f"SP RF2={chk['single_pass']['rf2_jump_pct']:+.2f}%, 10-stag={chk['staggered_10inc_proxy']['rf2_jump_pct']:+.2f}%"),
    ]
    im = None
    for ax, m, dn, title in panels:
        pts = []; nid_to_idx = {}
        for nid, xy in m.nodes.items():
            nid_to_idx[nid] = len(pts); pts.append(xy)
        tri_idx = []; vals = []
        for conn in m.quads.values():
            a, b, c, d = (nid_to_idx[n] for n in conn)
            v = max(dn[n] for n in conn)
            tri_idx.append([a, b, c]); vals.append(v)
            tri_idx.append([a, c, d]); vals.append(v)
        for conn in m.tris.values():
            a, b, c = (nid_to_idx[n] for n in conn)
            tri_idx.append([a, b, c]); vals.append(max(dn[n] for n in conn))
        pts_a = np.asarray(pts, dtype=float)
        tri = mtri.Triangulation(pts_a[:, 0], pts_a[:, 1], np.asarray(tri_idx, dtype=int))
        im = ax.tripcolor(tri, facecolors=np.asarray(vals), cmap="inferno", vmin=0.0, vmax=0.5, shading="flat", linewidth=0.0)
        ax.triplot(tri, color="white", lw=0.14, alpha=0.35)
        for ci in circles:
            ax.add_patch(Circle((ci["cx"], ci["cy"]), ci["r"], fill=False, edgecolor="cyan", lw=1.1))
        ax.set_xlim(0.0, 1.0); ax.set_ylim(0.0, 1.0); ax.set_aspect("equal")
        ax.set_title(title, fontsize=9.2)
        ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
    fig.colorbar(im, ax=axes.ravel().tolist(), shrink=0.82, label="transferred nodal damage max d (capped 0.5)")
    fig.suptitle("Case 4 (Seven-Hole) C01 Receiver & Flank-Aware Transfer from V7C Donor (1429962 inc=733)", fontsize=11)
    out_png = fig_dir / "fig_c4_c01_donor_vs_receiver_mesh.png"
    fig.savefig(out_png, bbox_inches="tight")
    fig.savefig(fig_dir / "fig_c4_c01_donor_vs_receiver_mesh.pdf", bbox_inches="tight")
    plt.close(fig)
    return out_png


def main() -> int:
    deploy_dc = "--deploy-dc" in sys.argv[1:]
    donor_state, donor_meta, circles = load_v7c_inc(DONOR_INC)
    print(f"Case 4 V7C inc={DONOR_INC}: u2={donor_state.u_ext_mm:.6f} RF2={donor_state.rf2_top_kN:.6f} max_d={donor_meta['donor_max_d']:.5f} xy={donor_meta['donor_max_d_xy_mm']}")

    marked, branch, extra = pilot.select_driver_marked_eids(donor_state, allowed_max_level=1, zz_top_frac=0.04)
    donor_meta["trigger_branch"] = f"{branch} (V7C inc={DONOR_INC}, max_d={donor_meta['donor_max_d']:.4f} < 0.50)"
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
    tr_state.remesh_cycle = 1
    chk = run_case4_offline_checks(donor_state, tr_state)
    fig_p = plot_donor_vs_receiver(donor_state, tr_state, circles, chk)
    print("C4_C01 CONFORMITY:", json.dumps(conf))
    print("C4_C01 OFFLINE_REEQ:", json.dumps(chk, indent=2))
    print("C4_C01 FIG:", fig_p)

    sp_rep = {
        "schema": "CASE4_C01_RECEIVER_TRANSFER_SP_REPORT_V1",
        "donor_job_id": "1429962.mmaster02",
        "donor_cutoff_inc": DONOR_INC,
        "donor_meta": donor_meta,
        "driver_branch": branch,
        "marked_elems": len(marked),
        "arc_snapback": {
            "snapped_node_count": snap_info["snapped_node_count"],
            "rejected_jacobian_count": snap_info["rejected_jacobian_count"],
            "hole_checks": snap_info["circle_checks"],
        },
        "conformity": conf,
        "transfer_accounting": tr_mech["energy_and_consistency_accounting"],
        "offline_reeq_checks": chk,
        "figure": fig_p.relative_to(REPO_ROOT).as_posix(),
    }
    (THIS_DIR / "C4_C01_RECEIVER_TRANSFER_SP_REPORT_20261218.json").write_text(
        json.dumps(sp_rep, indent=2) + "\n", encoding="utf-8"
    )

    meta = bc1.build_conforming_cycle_packages(
        pkg_dir_name=C4_C01_PKG,
        deck_name="PK_C4_C01_EXP5R2_CONF_U00565.inp",
        job_base="PK_C4_C01_EXP5R2_CONF_U00565",
        campaign_id="CROSSBENCH_EXP_V5_R2_P2_C4_C01_CONF_U00565",
        run_dir_base="/scratchtemp/pr21vyci/runs/mode1_c4_c01_exp5r2_conf_u00565",
        dc_contract_id="PK_C4_C01_EXP5R2_CONF_U00565_EQ_DC_EXACT_BINDING_V1",
        solve_contract_id="PK_C4_C01_EXP5R2_CONF_U00565_EQ_EXACT_BINDING_V1",
        dc_trust_const="LANE_B_P2_C4_C01_CONF_U00565_DC_CONTRACT_ID",
        solve_trust_const="LANE_B_P2_C4_C01_CONF_U00565_SOLVE_CONTRACT_ID",
        dc_ssh_var="$isLaneBP2C4C01ConfU00565DcUpload",
        solve_ssh_var="$isLaneBP2C4C01ConfU00565SolveUpload",
        tr_state=tr_state,
        ref_meta=ref_out,
        tr_mech=tr_mech,
        donor_meta=donor_meta,
        u2_adv=0.006050,
        step2_dt=0.025,
        step2_print_freq=1,
        step2_line_search=False,
        step2_extrapolation="NO",
        step1_line_search=False,
        walltime_solve_h=2,
        l0_mm=C4_L0,
        hypothesis=(
            "Case 4 (Seven-Hole) Cycle-1: causal V7C donor 1429962 Step-1 Inc-733 (u2=0.005650 mm, max_d=0.3001 "
            "at Hole-6 rim; pre-peak/pre-snap vs V7C terminal G2/G6 caveats); conforming Q4+T3 receiver (0 ties, "
            "7/7 holes untouched), flank-aware transfer (slit_y=-1, l0=0.0080 mm), NOLS-hold at 0.005650 + "
            "Step-2 Advance du2=+0.000400 -> 0.006050 mm (40 incs); gate: ROLLBACK-ON-GATE-BREACH (+/-5% hold RF2)."
        ),
    )
    summary = {
        "schema": "C4_C01_R125_CONFORMING_PACKAGE_SUMMARY_V1",
        "donor_job_id": "1429962.mmaster02",
        "donor_cutoff_inc": DONOR_INC,
        "l0_mm": C4_L0,
        "conformity": conf,
        "hole_checks": snap_info["circle_checks"],
        "offline_reeq_checks": chk,
        "packages": meta,
    }
    (PKG_BASE / C4_C01_PKG / "PACKAGE_BUILD_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if deploy_dc:
        try:
            h = bc1.deploy_stage_live(meta["dc"], is_stage2=False)
            print("DEPLOYED C4_C01_DC:", json.dumps(h))
        except PermissionError as exc:
            print("DEPLOYED C4_C01_DC_PYCACHE_WARN (files written):", exc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
