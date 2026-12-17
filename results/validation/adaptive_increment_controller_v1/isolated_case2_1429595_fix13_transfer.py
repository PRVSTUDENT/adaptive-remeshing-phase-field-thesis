#!/usr/bin/env python3
"""Offline FIX-13 causal transfer & fixed-load re-equilibration on authentic 1429595.mmaster02
(Case 2 V4 EXP_V5_R2 donor snapshot, Step 1 Inc 500, t=1.0, u2=0.006950 mm, max_d=0.585488).
Zero live code edits; zero new PBS submissions.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
from typing import Any, Dict, Tuple

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
for _p in (str(REPO_ROOT), str(THIS_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adaptive_increment_controller as aic  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402


def _sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def load_real_1429595_donor_state(inp_path: Path, ev_dir: Path) -> Tuple[aic.CommittedState, Dict[str, Any]]:
    mesh_raw = sixg.parse_case1_inp_mesh(inp_path)
    snap = sixg.g0a.parse_fortran_snapshot_bin(ev_dir / "cb_committed_state_v3.bin")
    dat_incs = sixg.g0a.parse_dat_increments(ev_dir / "PK_C2_C00_EXP5R2_DONOR_V4_EQ.dat")
    ckpt_step, ckpt_inc = int(snap["step"]), int(snap["inc"])
    dat_ckpt = dat_incs[(ckpt_step, ckpt_inc)]
    dat_u = {int(nid): (float(vals[0]), float(vals[1])) for nid, vals in dat_ckpt["phys"].items()}
    u2_mm = float(dat_ckpt["rp"]["u2"])
    dat_rp_rf2 = float(dat_ckpt["rp"]["rf2"])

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

    d_node = {int(nid): max(0.0, min(1.0, float(snap["dn_c"][nid]))) for nid in sorted(mesh_raw["nodes"])}
    d_elem = {int(eid): float(snap["sv_phase_committed"][eid]) for eid in sorted(list(mesh_raw["quads"]) + list(mesh_raw["tris"]))}
    gp_h: Dict[Tuple[int, int], float] = {}
    for eid in sorted(mesh_raw["quads"]):
        for g in range(1, 5):
            gp_h[(eid, g)] = float(snap["sv_h_committed"][eid][g - 1])
    for eid in sorted(mesh_raw["tris"]):
        gp_h[(eid, 1)] = float(snap["sv_h_committed"][eid][0])

    donor_mech = cand.compute_receiver_gp_mechanics_and_energies(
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
    rf2_top_discrete = float(sum(f_donor[2 * (n - 1) + 1] for n in mesh_raw["n_top"]))
    rf2_bot_discrete = float(sum(f_donor[2 * (n - 1) + 1] for n in mesh_raw["n_bottom"]))

    donor_state = aic.CommittedState(
        ext_step=ckpt_inc,
        remesh_cycle=0,
        u_ext_mm=u2_mm,
        u_disp=dat_u,
        d_node=d_node,
        d_elem=d_elem,
        gp_h=gp_h,
        d_lb=dict(d_node),
        d_ub={nid: 1.0 for nid in d_node},
        rf2_kN=rf2_top_discrete,
        rf2_top_kN=rf2_top_discrete,
        rf2_bot_kN=rf2_bot_discrete,
        e_elastic_kNmm=float(donor_mech["elastic_energy_degraded"]),
        e_fracture_kNmm=float(donor_mech["fracture_energy_at2"]),
        mesh=mesh_model,
        cumulative_internal_incs=ckpt_inc,
        cumulative_internal_iters=0,
        cumulative_internal_cutbacks=0,
    )
    meta = {
        "source_job_id": "1429595.mmaster02",
        "specimen": "Case 2 Single Hole center=(0.65,0.65)mm r=0.10mm",
        "source_inp": str(inp_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "source_inp_sha256": _sha256_upper(inp_path),
        "snapshot_sha256": _sha256_upper(ev_dir / "cb_committed_state_v3.bin"),
        "snapshot_step": ckpt_step,
        "snapshot_inc": ckpt_inc,
        "snapshot_step_time": float(snap["step_time"]),
        "snapshot_imix8_verified": bool(snap["imix8_digest_verified"]),
        "u2_mm": u2_mm,
        "dat_rp_rf2_kN": dat_rp_rf2,
        "discrete_donor_rf2_top_kN": rf2_top_discrete,
        "discrete_donor_rf2_bot_kN": rf2_bot_discrete,
        "donor_e_elastic_kNmm": float(donor_mech["elastic_energy_degraded"]),
        "donor_e_fracture_kNmm": float(donor_mech["fracture_energy_at2"]),
        "donor_e_total_kNmm": float(donor_mech["total_internal_energy"]),
        "donor_h_integral": float(sum(donor_mech["gp_weights"][k] * gp_h[k] for k in gp_h)),
        "donor_pos_m_integral": float(donor_mech["pos_m_integral"]),
        "donor_max_d": float(max(d_node.values())),
        "donor_nodes": len(mesh_raw["nodes"]),
        "donor_quads": len(mesh_raw["quads"]),
        "donor_tris": len(mesh_raw["tris"]),
        "donor_active_gps": len(gp_h),
    }
    return donor_state, meta


def main() -> int:
    inp_path = (
        REPO_ROOT
        / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
        / "P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp"
    )
    ev_dir = Path(
        r"C:\Users\pruth\.gemini\antigravity-cli\brain\75c8a792-7876-4655-8103-85abfbbfd268\scratch\ckpt_audit_ev_r2\P1_CASE2_V4_R2_HOLD"
    )
    donor_state, donor_meta = load_real_1429595_donor_state(inp_path, ev_dir)
    report = itd2.run_snapshot_fix13_transfer_verification(donor_state, donor_meta, allowed_max_level=1)
    report["schema"] = "ISOLATED_TRANSFER_FIX_REAL_1429595_CASE2_V4_VERIFICATION_V1"

    # Also record FIX-13 geometry check vs true Case 2 hole center=(0.65, 0.65), r=0.10 mm
    cfg = aic.ControllerConfig(remesh_enabled=True, max_remesh_cycles=1, allowed_max_level=1)
    ok_rm, prep, _ = aic.evaluate_causal_refinement_and_transfer(donor_state, cfg)
    assert ok_rm and prep is not None
    tr_base, _cert, marked = prep
    tr_mesh = tr_base.mesh
    marked_x_max = max(
        max(donor_state.mesh.nodes[n][0] for n in (donor_state.mesh.quads.get(e) or donor_state.mesh.tris[e]))
        for e in marked
    )
    min_r_hole = min(
        ((xy[0] - 0.65) ** 2 + (xy[1] - 0.65) ** 2) ** 0.5 for xy in tr_mesh.nodes.values()
    )
    marked_near_hole = sum(
        1 for e in marked
        if min(((donor_state.mesh.nodes[n][0] - 0.65) ** 2 + (donor_state.mesh.nodes[n][1] - 0.65) ** 2) ** 0.5
               for n in (donor_state.mesh.quads.get(e) or donor_state.mesh.tris[e])) < 0.12
    )
    report["hole_geometry_check"] = {
        "hole_center_mm": [0.65, 0.65],
        "hole_radius_mm": 0.10,
        "marked_parent_x_max_mm": float(marked_x_max),
        "marked_parents_within_r012_of_hole": int(marked_near_hole),
        "min_receiver_node_radius_to_hole_center_mm": float(min_r_hole),
        "hole_interior_untouched": bool(min_r_hole >= 0.10 - 1e-5),
    }

    # Generate publication-quality before/after mesh & damage figure
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.collections import PolyCollection

        fig_dir = THIS_DIR / "figures"
        fig_dir.mkdir(parents=True, exist_ok=True)
        fig_path = fig_dir / "fig_case2_1429595_donor_vs_fix13_transfer.png"

        cand_full_sp = report["variant_reequilibration_comparison"]["C_gap_tg06_fixed_plus_posm_lift"]["single_pass_fixed_h_reeq"]
        tr_c = tr_base.clone()
        tr_mech_c = cand.transfer_and_project_receiver_state(
            donor_mesh=itd2._mesh_to_transfer_dict(donor_state.mesh),
            donor_history_dict=donor_state.gp_h,
            receiver_mesh=itd2._mesh_to_transfer_dict(tr_mesh),
            receiver_u_nodal=tr_c.u_disp,
            receiver_d_nodal=tr_c.d_node,
            limiter_mode="convex_clamp",
            slit_y=0.50,
            slit_a0=0.50,
            bin_size=0.01,
            E_GPa=osh.E_GPA,
            nu=osh.NU,
            Gc=osh.GC,
            l0=osh.L0,
            k_res=osh.K_RES,
        )
        tr_c.gp_h = dict(tr_mech_c["consistent_history_dict"])
        reeq_sp = osh.RealMixedReeqBackend().solve_fixed_load_reequilibration(tr_c.clone())

        fig, axes = plt.subplots(1, 2, figsize=(11.5, 5.0), dpi=180, constrained_layout=True)
        panels = [
            (axes[0], donor_state.mesh, donor_state.d_node,
             f"Donor 1429595 (Inc 500, t=1.0, u2=0.00695 mm)\n"
             f"2,906 elems | max d={donor_meta['donor_max_d']:.4f} | RF2={donor_meta['discrete_donor_rf2_top_kN']:.4f} kN"),
            (axes[1], tr_mesh, reeq_sp.d_node,
             f"FIX-13 Receiver (Single-Pass Fixed-Load Reeq, u2=0.00695 mm)\n"
             f"{len(tr_mesh.quads)+len(tr_mesh.tris)} elems ({len(marked)} refined) | max d={max(reeq_sp.d_node.values()):.4f} | RF2 {cand_full_sp['force_change_pct_vs_donor']:+.2f}%"),
        ]
        for ax, msh, dmap, title in panels:
            verts, vals = [], []
            for conn in list(msh.quads.values()) + list(msh.tris.values()):
                verts.append([msh.nodes[n] for n in conn])
                vals.append(sum(dmap[n] for n in conn) / len(conn))
            pc = PolyCollection(verts, array=np.array(vals), cmap="inferno", edgecolors="#222222", linewidths=0.22, clim=(0.0, 1.0))
            ax.add_collection(pc)
            ax.set_xlim(0.0, 1.0)
            ax.set_ylim(0.0, 1.0)
            ax.set_aspect("equal")
            ax.set_xlabel("x (mm)")
            ax.set_ylabel("y (mm)")
            ax.set_title(title, fontsize=9.5)
        fig.colorbar(pc, ax=axes.ravel().tolist(), label="Element mean phase-field damage d (-)", shrink=0.88)
        fig.savefig(fig_path, dpi=180)
        plt.close(fig)
        report["figure_relpath"] = fig_path.relative_to(REPO_ROOT).as_posix()
        report["figure_sha256"] = _sha256_upper(fig_path)
    except Exception as exc:
        report["figure_error"] = str(exc)

    out_json = THIS_DIR / "REAL_1429595_CASE2_FIX13_TRANSFER_REPORT_20261217.json"
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("WROTE:", out_json, "SHA256:", _sha256_upper(out_json))
    print("FIX13_MESH:", json.dumps(report["fix13_receiver_mesh"]))
    print("HOLE_CHECK:", json.dumps(report["hole_geometry_check"]))
    print("C_SINGLE_REASONS:", json.dumps(report["variant_reequilibration_comparison"]["C_gap_tg06_fixed_plus_posm_lift"]["single_pass_fixed_h_reeq"]["admissibility_reasons"]))
    print("C_SINGLE_METRICS:", json.dumps(report["variant_reequilibration_comparison"]["C_gap_tg06_fixed_plus_posm_lift"]["single_pass_fixed_h_reeq"]["admissibility_metrics"]))
    print("FIGURE:", report.get("figure_relpath"), report.get("figure_sha256"))
    for k, vdict in report["variant_reequilibration_comparison"].items():
        for mode, v in vdict.items():
            print(
                f"VARIANT {k} [{mode}]: conv={v['converged']} adm={v['admissible']} "
                f"RF2={v['rf2_kN']:.6f} ({v['force_change_pct_vs_donor']:+.3f}%) "
                f"E_el={v['e_elastic_kNmm']:.6e} ({v['elastic_energy_change_pct_vs_donor']:+.3f}%) "
                f"E_fr={v['e_fracture_kNmm']:.6e} ({v['fracture_energy_change_pct_vs_donor']:+.3f}%) "
                f"max_d={v['max_d_after_reeq']:.4f} heal_d={v['d_healing_violations_gt_1e7']} "
                f"heal_h={v['h_healing_violations_gt_1e7']} pre_posm={v['pre_reeq_posm_violation_count']} "
                f"post_posm={v['post_reeq_posm_violation_max']:.2e} mech={v['mech_free_res_kN']:.2e} kkt={v['phase_kkt_res_kNmm']:.2e}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
