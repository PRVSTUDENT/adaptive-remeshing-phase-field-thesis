#!/usr/bin/env python3
"""Build one Method C path-ahead cycle DC+SOLVE package for any lane (A1/A2/B1/B2/B3).

Baseline lanes (A1/A2) use the exact reviewed Case-2 recipe (defaults).
Improved lanes (B1/B2/B3) pass --improved-profile B which enables:
  oriented band (ahead 4*l0, sides 3*l0, damage-direction derived),
  graded h (l0/2 near tip -> l0 -> 2*l0 ROI edge), hole sector annulus (90 deg),
  reduced ZZ cap (top 1%). wake_coarsening and fewer_t3_closure are NOT yet
  implemented; they are explicitly recorded as disabled in the summary.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
V1 = ROOT / "results/validation/adaptive_increment_controller_v1"
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
ENG = ROOT / "results/validation/pathahead_lanes/_engine"
for _p in (str(ROOT), str(V1), str(V2), str(ENG)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_c2_c01_conforming_package as bc1  # noqa: E402
import pa_common as pc  # noqa: E402
import pa_gate as pag  # noqa: E402

STEP1_CONTROLS = "60, 60, 70, 80, 75, 4, 100, 10"
PKG_BASE = pc.PKG_BASE

LANE_PREFIX = {
    "A1": {"case": "case1", "pkg": "P1_case1_pa", "job": "PK_C1_PA", "trust": "LANE_B_P1_C1_PA",
           "campaign": "CB_R2_P1_C1_PA", "ssh": "isLaneBP1C1Pa"},
    "A2": {"case": "case4", "pkg": "P1_case4_pa", "job": "PK_C4_PA", "trust": "LANE_B_P1_C4_PA",
           "campaign": "CB_R2_P1_C4_PA", "ssh": "isLaneBP1C4Pa"},
    "B1": {"case": "case1", "pkg": "P1_case1_paimp", "job": "PK_C1_PAIMP", "trust": "LANE_B_P1_C1_PAIMP",
           "campaign": "CB_R2_P1_C1_PAIMP", "ssh": "isLaneBP1C1PaImp"},
    "B2": {"case": "case2", "pkg": "P1_case2_paimp", "job": "PK_C2_PAIMP", "trust": "LANE_B_P1_C2_PAIMP",
           "campaign": "CB_R2_P1_C2_PAIMP", "ssh": "isLaneBP1C2PaImp"},
    "B3": {"case": "case4", "pkg": "P1_case4_paimp", "job": "PK_C4_PAIMP", "trust": "LANE_B_P1_C4_PAIMP",
           "campaign": "CB_R2_P1_C4_PAIMP", "ssh": "isLaneBP1C4PaImp"},
}


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def _pct(new: float, old: float) -> float:
    return 100.0 * (new - old) / (abs(old) if abs(old) > 1e-18 else 1.0)


def _quality_metrics(nodes, quads, tris):
    import conforming_green_refiner as cgr
    import math
    min_jac = float("inf"); min_area = float("inf"); min_angle = 180.0
    low_angle = 0; n_q4 = 0; n_t3 = 0
    for conn in quads.values():
        n_q4 += 1
        j = cgr._min_jac(nodes, [int(x) for x in conn])
        min_jac = min(min_jac, j)
        pts = [nodes[int(x)] for x in conn]
        for i in range(4):
            p0, p1, p2 = pts[(i - 1) % 4], pts[i], pts[(i + 1) % 4]
            v1 = (p0[0] - p1[0], p0[1] - p1[1]); v2 = (p2[0] - p1[0], p2[1] - p1[1])
            d = math.hypot(*v1) * math.hypot(*v2)
            if d > 1e-30:
                c = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / d))
                a = math.degrees(math.acos(c)); min_angle = min(min_angle, a)
                if a < 15.0: low_angle += 1
    for conn in tris.values():
        n_t3 += 1
        pts = [nodes[int(x)] for x in conn]
        min_area = min(min_area, cgr._signed_area(pts))
        for i in range(3):
            p0, p1, p2 = pts[(i - 1) % 3], pts[i], pts[(i + 1) % 3]
            v1 = (p0[0] - p1[0], p0[1] - p1[1]); v2 = (p2[0] - p1[0], p2[1] - p1[1])
            d = math.hypot(*v1) * math.hypot(*v2)
            if d > 1e-30:
                c = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / d))
                a = math.degrees(math.acos(c)); min_angle = min(min_angle, a)
                if a < 15.0: low_angle += 1
    return {"n_q4": n_q4, "n_t3": n_t3, "min_q4_jacobian": min_jac, "min_t3_area": min_area,
            "min_corner_angle_deg": round(min_angle, 5), "low_angle_corner_count_lt15deg": low_angle}


def _smooth_receiver_mesh(ref_out, iters: int, relax: float) -> Dict[str, Any]:
    from collections import defaultdict
    nodes = {int(k): (float(v[0]), float(v[1])) for k, v in ref_out["nodes"].items()}
    quads = ref_out["quads"]; tris = ref_out["tris"]
    ec = defaultdict(int); nbr = defaultdict(set)
    for conns in list(quads.values()) + list(tris.values()):
        k = len(conns)
        for i in range(k):
            a = int(conns[i]); b = int(conns[(i + 1) % k])
            ek = (a, b) if a < b else (b, a); ec[ek] += 1; nbr[a].add(b); nbr[b].add(a)
    preserve = {n for ek, cnt in ec.items() if cnt == 1 for n in ek}
    interior = [n for n in nodes if n not in preserve]
    pre = _quality_metrics(nodes, quads, tris)
    cur = dict(nodes); performed = 0; best_nodes = dict(nodes); best_metrics = pre; best_iter = 0
    for it in range(1, max(0, int(iters)) + 1):
        cand = dict(cur); max_move = 0.0
        for n in interior:
            ns = nbr.get(n)
            if not ns: continue
            avx = sum(cur[m][0] for m in ns) / len(ns); avy = sum(cur[m][1] for m in ns) / len(ns)
            nxp = (1.0 - relax) * cur[n][0] + relax * avx; nyp = (1.0 - relax) * cur[n][1] + relax * avy
            max_move = max(max_move, ((nxp - cur[n][0]) ** 2 + (nyp - cur[n][1]) ** 2) ** 0.5)
            cand[n] = (nxp, nyp)
        if max_move < 1e-12:
            break
        post = _quality_metrics(cand, quads, tris)
        if post["min_q4_jacobian"] <= 0.0 or post["min_t3_area"] <= 0.0:
            break
        cur = cand; performed = it
        better = ((post["low_angle_corner_count_lt15deg"], -post["min_corner_angle_deg"]) <=
                  (best_metrics["low_angle_corner_count_lt15deg"], -best_metrics["min_corner_angle_deg"]))
        if better:
            best_nodes = dict(cand); best_metrics = post; best_iter = it
    ref_out["nodes"] = best_nodes
    meta = {"method": "constrained_interior_laplacian_best_state", "requested_iters": int(iters), "performed_iters": performed,
            "selected_iteration": best_iter, "accepted_iters": best_iter,
            "relaxation": float(relax), "preserved_boundary_nodes": len(preserve), "interior_nodes": len(interior),
            "pre": pre, "post": best_metrics}
    ref_out["laplacian_repair"] = meta
    return meta


def _improved_profile(lane: str) -> Dict[str, Any]:
    if not lane.startswith("B"):
        return {}
    return {
        # oriented narrow band to ±3*l0 sides cannot satisfy the UNCHANGED hard gate
        # (refined h<=l0/2 required inside the full 4*l0 lookahead ball around the tip),
        # so it is DISABLED for improved lanes and the breach is documented.
        "oriented_band": None,
        "oriented_band_disabled_reason": "narrow band (±3*l0 sides) breaches unchanged 4*l0 lookahead hard gate",
        # 90-deg sector annulus works only when no hole annulus is active (B1/B2).
        # With active multi-hole annuli (B3 Case 4) the unchanged gate requires the full
        # +/-4*l0 annulus band; sector restriction breaches it, so disable & document.
        "annulus_sector_deg": None,
        "annulus_sector_disabled_reason": "90-deg sector breaches unchanged full-annulus hard gate on active Case 4 holes",
        "graded_h": True,
        "zz_top_frac": 0.01,
        "max_preserving_transfer": True,
        "wake_coarsening_implemented": False,
        "fewer_t3_closure_implemented": False,
    }


def _write_records(pkg: Path, job_base: str, campaign: str, deck_name: str,
                   lane_cfg: Dict[str, Any], a, meta_packages: Dict[str, Any]) -> Dict[str, Any]:
    dc_dir, sv_dir = pkg / "dc", pkg / "solve"
    recs = {}
    for kind, d in (("dc", dc_dir), ("solve", sv_dir)):
        m = meta_packages[kind]
        man_name = str(m["manifest_name"])
        man = json.loads((d / man_name).read_text(encoding="utf-8"))
        job = str(m["job_id"])
        pbs_name = str(m["pbs"])
        rec = {
            "job_id": job, "job_base": job_base, "campaign": campaign,
            "contract_id": str(m["contract_id"]),
            "trust_const": str(m["trust_const"]),
            "ssh_guard_var": str(m["ssh_guard_var"]),
            "pbs": pbs_name, "manifest_name": man_name,
            "manifest_rel": str(m["manifest_rel"]),
            "manifest_sha256": _sha(d / man_name),
            "pbs_sha256": _sha(d / pbs_name),
            "cb_exec_mode_sha256": _sha(d / "cb_exec_mode_v3.txt"),
            "cb_attempt_auth_sha256": _sha(d / "cb_attempt_auth_v1.txt"),
            "obst_txt_sha256": _sha(d / "cb_obstacle_v1.txt"),
            "mesh_sha256": str(man["canonical_mesh_sha256"]).upper(),
            "deck_sha256_upper": str(man["launched_deck_sha256"]).upper(),
            "d_lb_digest": str(man["contract_summary"]["d_lb_digest"]).upper(),
            "conn_digest": str(man["contract_summary"]["conn_digest"]).upper(),
            "nphys": int(man["nphys"]), "nnode": int(man["nnode"]),
            "deck_filename": deck_name,
            "run_dir": str(m["run_dir"]),
            "attempt_prefix": str(m["attempt_prefix"]),
            "stage_kind": str(m["stage_kind"]),
            "walltime_hours": int(m["walltime_hours"]),
            "operation_id": str(m["operation_id"]),
            "batch_name": str(m["batch_name"]),
            "attempt_id": str(m["attempt_id"]), "auth_id": str(m["auth_id"]),
            "reservation_id": str(m["reservation_id"]),
            "mode": "FRESH", "stage": 1 if kind == "dc" else 2,
            "technical_stage": "C1-2",
            "uel_filename": str(m["uel_filename"]),
            "uel_sha256": str(m["uel_sha256"]).upper(),
            "uel_anchor_sha256": str(m["uel_anchor_sha256"]).upper(),
            "deck_heading": str(m["deck_heading"]),
        }
        if not rec["deck_heading"].startswith("EXP_V5_R2 Method C "):
            rec["deck_heading"] = f"EXP_V5_R2 Method C {job_base}"
        recs[kind] = rec
    return recs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lane", required=True, choices=sorted(LANE_PREFIX))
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
    ap.add_argument("--step1-controls", default="")
    ap.add_argument("--step1-ramp", choices=["", "linear", "cosine"], default="")
    ap.add_argument("--step1-dt", type=float, default=0.1)
    ap.add_argument("--step1-line-search", action="store_true")
    ap.add_argument("--smooth-iters", type=int, default=0)
    ap.add_argument("--smooth-relaxation", type=float, default=0.5)
    ap.add_argument("--improved-profile", default="")
    ap.add_argument("--graded-h-inner-l0", type=float, default=4.0)
    ap.add_argument("--variant", default="")
    a = ap.parse_args()

    cfg = LANE_PREFIX[a.lane]
    profile = pc.get_profile(cfg["case"])
    improved = _improved_profile(a.lane) if a.improved_profile else {}
    if improved and a.zz_top_frac == 0.02:
        a.zz_top_frac = float(improved.get("zz_top_frac", a.zz_top_frac))
    ev = Path(a.donor_ev)
    if not ev.is_absolute():
        ev = ROOT / ev
    inp = Path(a.donor_inp)
    if not inp.is_absolute():
        inp = ROOT / inp

    donor_state, donor_meta, circles = pc.load_frame(
        profile, ev, inp, a.donor_step, a.donor_inc,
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
    cc_lower = cc.lower()
    job_base = a.job_base or f"{cfg['job']}_C{cc}_U{u_tag}"
    deck_name = a.deck_name or f"{job_base}.inp"
    pkg_dir_name = a.pkg_dir_name or f"{cfg['pkg']}_c{cc_lower}_u{u_tag}_entryq"
    run_dir_base = a.run_dir_base or f"/scratchtemp/pr21vyci/runs/mode1_{cfg['pkg'].replace('P1_', '')}_c{cc_lower}_u{u_tag}"
    campaign_id = f"{cfg['campaign']}_C{cc}"
    dc_contract = f"{job_base}_EQ_DC_EXACT_BINDING_V1"
    sv_contract = f"{job_base}_EQ_EXACT_BINDING_V1"
    dc_trust = f"{cfg['trust']}_C{cc}_DC_CONTRACT_ID"
    sv_trust = f"{cfg['trust']}_C{cc}_SOLVE_CONTRACT_ID"
    dc_ssh = f"${cfg['ssh']}C{cc}DcUpload"
    sv_ssh = f"${cfg['ssh']}C{cc}SolveUpload"
    step1_controls = a.step1_controls or STEP1_CONTROLS
    bnodes = set(donor_state.mesh.n_top) | set(donor_state.mesh.n_bottom) | set(donor_state.mesh.n_pin)

    # gate at donor state (generalized path-ahead gate)
    tipinfo = pag.locate_tip(donor_state.mesh.nodes, donor_state.d_node, d_thr=pag.D_TIP,
                            anchor=profile.anchor, holes=profile.holes)
    tip_xy = (tipinfo["leading_tip_xy"][0], tipinfo["leading_tip_xy"][1])
    gate_donor = pc.gate(profile, donor_state)
    donor_at_trigger = bool(gate_donor["trigger"])
    donor_tip_edge = gate_donor.get("tip_to_coarse_edge_mm")
    donor_tip_on_refined_boundary = bool(donor_at_trigger and (donor_tip_edge is None or donor_tip_edge <= 0.0))
    # NOTE: unlike the Case-2 mid-crack donor, a fresh donor's leading damaged node can sit
    # exactly at the notch tip on the refined-band boundary; the post-transfer gate is the
    # authoritative check that the new receiver closes the lookahead/annulus.

    t0 = time.time()
    print(f"[build] donor loaded: elems={len(donor_state.mesh.quads)+len(donor_state.mesh.tris)} "
          f"u2={donor_state.u_ext_mm:.7f} max_d={max(donor_state.d_node.values()):.5f} "
          f"gate_trigger={gate_donor['trigger']}", flush=True)
    mark_radius_l0 = (a.lookahead_l0 + a.boundary_l0) if a.mark_radius_l0 is None else float(a.mark_radius_l0)
    zz_err = pc.compute_zz_error(donor_state)
    improved_spec = {
        "oriented_band": improved.get("oriented_band") or None,
        "graded_h": bool(improved.get("graded_h", False)),
        "graded_h_inner_l0": float(a.graded_h_inner_l0),
        "annulus_sector_deg": improved.get("annulus_sector_deg"),
    }
    ref_out, mark_summary = pc.build_pathahead_receiver_mesh(
        profile, donor_state, tip_xy=tip_xy, h_target_ratio=a.h_target_ratio,
        lookahead_l0=a.lookahead_l0, mark_radius_l0=mark_radius_l0, zz_top_frac=a.zz_top_frac,
        d_damage_mark=a.d_damage_mark, exclude_bc_rings=a.bc_rings, max_passes=a.max_passes,
        zz_err=zz_err, improved=improved_spec,
    )
    build_secs = time.time() - t0
    print(f"[build] receiver mesh built: elems={len(ref_out['quads'])+len(ref_out['tris'])} "
          f"(q4={len(ref_out['quads'])}, t3={len(ref_out['tris'])}) in {build_secs:.1f}s", flush=True)
    if a.smooth_iters > 0:
        smeta = _smooth_receiver_mesh(ref_out, a.smooth_iters, a.smooth_relaxation)
        print(f"[repair] laplacian iters={smeta['accepted_iters']}/{a.smooth_iters} relax={a.smooth_relaxation} "
              f"min_angle {smeta['pre']['min_corner_angle_deg']}->{smeta['post']['min_corner_angle_deg']} deg "
              f"low_angle {smeta['pre']['low_angle_corner_count_lt15deg']}->{smeta['post']['low_angle_corner_count_lt15deg']} "
              f"min_jac {smeta['post']['min_q4_jacobian']:.3e} min_t3_area {smeta['post']['min_t3_area']:.3e}", flush=True)
    print("[build] transfer start", flush=True)
    tr_state, tr_mech = pc.transfer(profile, donor_state, ref_out,
                                    max_preserving=bool(improved.get("max_preserving_transfer", False)))
    print("[build] transfer done", flush=True)
    tr_state.remesh_cycle = a.cycle

    gate_transfer = pc.gate(profile, tr_state)
    print(f"[build] gate_after_transfer trigger={gate_transfer['trigger']}", flush=True)
    extra_iters_used = 0
    for _it in range(int(a.extra_transfer_iters)):
        if not gate_transfer["trigger"]:
            break
        extra_iters_used += 1
        tipinfo2 = pag.locate_tip(tr_state.mesh.nodes, tr_state.d_node, d_thr=pag.D_TIP,
                                 anchor=profile.anchor, holes=profile.holes)
        tip_xy2 = (tipinfo2["leading_tip_xy"][0], tipinfo2["leading_tip_xy"][1])
        zz2 = pc.compute_zz_error(tr_state)
        ref2, mark2 = pc.build_pathahead_receiver_mesh(
            profile, tr_state, tip_xy=tip_xy2, h_target_ratio=a.h_target_ratio,
            lookahead_l0=a.lookahead_l0, mark_radius_l0=mark_radius_l0, zz_top_frac=a.zz_top_frac,
            d_damage_mark=a.d_damage_mark, exclude_bc_rings=a.bc_rings, max_passes=a.max_passes,
            zz_err=zz2, improved=improved_spec,
        )
        donor_map = {
            n: float(donor_state.d_lb.get(n, donor_state.d_node.get(n, 0.0)))
            for n in donor_state.mesh.nodes
        }
        if a.smooth_iters > 0:
            _smooth_receiver_mesh(ref2, a.smooth_iters, a.smooth_relaxation)
        tr_state, tr_mech = pc.transfer(profile, tr_state, ref2,
                                        max_preserving=bool(improved.get("max_preserving_transfer", False)))
        tr_state.remesh_cycle = a.cycle
        ref_out = ref2
        mark_summary = mark2
        gate_transfer = pc.gate(profile, tr_state)
    if gate_transfer["trigger"]:
        raise RuntimeError(f"Post-transfer state still breaches hard gate after {a.extra_transfer_iters} extra iterations: {gate_transfer}")

    t1 = time.time()
    chk = pc.run_offline_checks(profile, donor_state, tr_state, include_coupled=(not a.skip_coupled))
    offline_secs = time.time() - t1

    donor_meta = dict(donor_meta)
    donor_meta["trigger_branch"] = (
        f"PATH_AHEAD_{a.lane}_C{cc} (donor {a.donor_job} S{a.donor_step} Inc{a.donor_inc}; "
        f"lookahead={a.lookahead_l0}*l0, boundary={a.boundary_l0}*l0, h_gate=l0/2; improved={bool(improved)})"
    )
    if a.donor_label:
        donor_meta["donor_label"] = a.donor_label

    hypothesis = (
        f"METHOD_C_PATH_AHEAD lane {a.lane} ({cfg['case']}) Cycle C{cc}: donor {a.donor_job} "
        f"S{a.donor_step} Inc{a.donor_inc} (u2={donor_state.u_ext_mm:.7f} mm, max_d={donor_meta['donor_max_d']:.4f}); "
        f"conforming Q4+T3 path-ahead receiver {len(tr_state.mesh.quads)+len(tr_state.mesh.tris)} el "
        f"({len(tr_state.mesh.quads)} Q4 + {len(tr_state.mesh.tris)} T3, 0 ties, h_target={a.h_target_ratio*profile.l0_mm:.4f} mm); "
        f"Step-1 hold at {donor_state.u_ext_mm:.7f} mm (LINE SEARCH={'4' if a.step1_line_search else '0'} disclosed, controls {step1_controls}, ramp={a.step1_ramp or 'none'}, step1_dt={a.step1_dt}, laplacian_iters={a.smooth_iters}, relax={a.smooth_relaxation}), "
        f"Step-2 NOLS advance du2=+{u2_adv-donor_state.u_ext_mm:.6f} -> u2_adv={u2_adv:.6f} mm "
        f"({a.n_inc} inc, dt={1.0/a.n_inc:.6f}, EXTRAPOLATION=NO); hard path-ahead gate evaluated every increment."
    )

    if "green_q4_split_count" not in ref_out:
        ref_out = dict(ref_out)
        ref_out["green_q4_split_count"] = max(0, len(tr_state.mesh.quads) - len(donor_state.mesh.quads))
        ref_out["green_t3_split_count"] = max(0, len(tr_state.mesh.tris) - len(donor_state.mesh.tris))
    meta = bc1.build_conforming_cycle_packages(
        pkg_dir_name=pkg_dir_name, deck_name=deck_name, job_base=job_base,
        campaign_id=campaign_id, run_dir_base=run_dir_base,
        dc_contract_id=dc_contract, solve_contract_id=sv_contract,
        dc_trust_const=dc_trust, solve_trust_const=sv_trust,
        dc_ssh_var=dc_ssh, solve_ssh_var=sv_ssh,
        tr_state=tr_state, ref_meta=ref_out, tr_mech=tr_mech, donor_meta=donor_meta,
        u2_adv=float(u2_adv), step2_dt=1.0 / float(a.n_inc), step2_print_freq=1,
        step2_line_search=False, step2_extrapolation="NO", step1_line_search=bool(a.step1_line_search),
        walltime_solve_h=int(a.walltime_h), hypothesis=hypothesis,
        l0_mm=profile.l0_mm, gc_kn_mm=profile.gc_kn_mm, e_gpa=profile.e_gpa, nu=profile.nu,
        rp_coords=(0.5, 1.0), fix_bottom_u1_all=False,
        step1_ramp=(a.step1_ramp == "linear"), step1_ramp_mode=("cosine" if a.step1_ramp == "cosine" else ""),
        step1_dt=float(a.step1_dt), step1_time_controls=step1_controls,
        step2_inc_max=1000, step2_field_freq=1, step2_restart_freq=5,
    )

    ref_summary = {k: v for k, v in ref_out.items()
                   if k not in ("nodes", "quads", "tris", "top_nids", "bottom_nids", "pin_nids")}
    summary = {
        "schema": "PA_V1_CYCLE_PACKAGE_SUMMARY",
        "lane": a.lane, "case": cfg["case"], "cycle": int(a.cycle), "variant": variant,
        "generated_by_model": "Command Code (Muse / muse-ember-1.1 coordinator, sole writer)",
        "job_base": job_base, "campaign": campaign_id,
        "package": pkg_dir_name, "pkg_dir_name": pkg_dir_name,
        "donor": {
            "job": a.donor_job, "step": int(a.donor_step), "inc": int(a.donor_inc),
            "u2_mm": float(donor_state.u_ext_mm), "max_d": donor_meta["donor_max_d"],
            "rf2_kN": donor_meta["discrete_rf2_top_kN"],
            "e_elastic_kNmm": donor_meta["donor_e_elastic_kNmm"],
            "e_fracture_kNmm": donor_meta["donor_e_fracture_kNmm"],
            "ev_dir": str(ev), "inp": str(inp), "donor_meta": donor_meta,
        },
        "advance": {"u2_adv_mm": float(u2_adv), "du2_mm": round(float(u2_adv) - float(donor_state.u_ext_mm), 8),
                    "n_inc": int(a.n_inc), "step2_dt": 1.0 / float(a.n_inc)},
        "step1_hold": {"ramp_mode": a.step1_ramp or "none", "dt": float(a.step1_dt), "controls": step1_controls, "line_search": bool(a.step1_line_search)},
        "quality_repair": {"smooth_iters_requested": int(a.smooth_iters), "smooth_relaxation": float(a.smooth_relaxation), "applied": a.smooth_iters > 0},
        "gate_rule": {
            "lookahead_l0": a.lookahead_l0, "boundary_l0": a.boundary_l0, "mark_radius_l0": mark_radius_l0,
            "h_gate_over_l0": pag.H_GATE_RATIO, "h_target_over_l0": a.h_target_ratio,
            "h_gate_mm": round(pag.H_GATE_RATIO * profile.l0_mm, 7),
            "h_target_mm": round(a.h_target_ratio * profile.l0_mm, 7),
            "bc_collar_rings": a.bc_rings, "d_front": pag.D_FRONT, "d_max_intact": pag.D_MAX_INTACT,
            "d_tip": pag.D_TIP, "d_damage_mark": a.d_damage_mark, "zz_top_frac": a.zz_top_frac,
            "hole_annulus_extension": bool(profile.holes), "holes": [list(h) for h in profile.holes],
            "uses_future_frames": False, "max_d_initial_trigger": 0.30,
            "improved_profile": improved, "improved_effective": improved_spec if improved else {},
            "improvements_disabled": ({
                "oriented_band": improved.get("oriented_band_disabled_reason"),
                "annulus_sector_deg": improved.get("annulus_sector_disabled_reason"),
                "wake_coarsening": "not_implemented",
                "fewer_t3_closure": "not_implemented",
            } if improved else {}),
        },
        "gate_at_donor": gate_donor, "donor_at_trigger": donor_at_trigger,
        "donor_tip_on_refined_boundary": donor_tip_on_refined_boundary,
        "gate_after_transfer": gate_transfer, "recipient_refinement": ref_summary,
        "recipient_marking_initial": mark_summary, "extra_transfer_iterations_used": int(extra_iters_used),
        "offline_reeq_checks": chk, "coupled_offline_skipped": bool(a.skip_coupled),
        "timings_sec": {"mesh_build": round(build_secs, 2), "offline_reeq": round(offline_secs, 2)},
        "transferred": {
            "ems": {"n_elems": len(tr_state.mesh.quads) + len(tr_state.mesh.tris),
                    "q4": len(tr_state.mesh.quads), "t3": len(tr_state.mesh.tris),
                    "nodes": len(tr_state.mesh.nodes)},
            "posm_lifted_gps": tr_mech["energy_and_consistency_accounting"]["num_gps_activated_by_posm"],
            "energy_consistent_h_projection": False,
        },
        "packages": meta,
    }
    pkg_root = PKG_BASE / pkg_dir_name
    (pkg_root / "PACKAGE_BUILD_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    recs = _write_records(pkg_root, job_base, campaign_id, deck_name, cfg, a, meta)
    (pkg_root / "PACKAGE_RECORDS.json").write_text(json.dumps(recs, indent=2) + "\n", encoding="utf-8")
    print("BUILT PA CYCLE", a.lane, a.cycle, json.dumps({
        "pkg": pkg_dir_name, "job_base": job_base, "donor_max_d": donor_meta["donor_max_d"], "u2_adv": u2_adv,
        "elems": len(tr_state.mesh.quads) + len(tr_state.mesh.tris),
        "q4": len(tr_state.mesh.quads), "t3": len(tr_state.mesh.tris),
        "gate_donor_trigger": gate_donor["trigger"], "gate_transfer_trigger": gate_transfer["trigger"],
        "gate_transfer_tip_margin_mm": gate_transfer["tip_to_coarse_edge_mm"],
        "offline_single_pass_rf2_jump_pct": chk["single_pass"]["rf2_jump_pct"],
        "dc_manifest": recs["dc"]["manifest_sha256"], "solve_manifest": recs["solve"]["manifest_sha256"],
        "build_secs": summary["timings_sec"]["mesh_build"], "offline_secs": summary["timings_sec"]["offline_reeq"],
    }))
    if a.deploy_dc:
        h = bc1.deploy_stage_live(meta["dc"], is_stage2=False)
        print("DEPLOYED PA CYCLE DC:", json.dumps(h))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
