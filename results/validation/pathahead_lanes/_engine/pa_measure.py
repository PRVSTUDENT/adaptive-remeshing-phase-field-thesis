#!/usr/bin/env python3
"""Measure path-ahead donor/cycle metrics and per-increment hard-gate audit for any lane/case."""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
V1 = ROOT / "results/validation/adaptive_increment_controller_v1"
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
ENG = ROOT / "results/validation/pathahead_lanes/_engine"
for _p in (str(ROOT), str(V1), str(V2), str(ENG)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import pa_common as pc  # noqa: E402
import pa_gate as pag  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402

REF_PEAKS = {
    "case1": {"normal_1430160_kN": 0.79323279, "normal_partial_kN": 0.793233, "normal_longq": "pending",
              "method_a_kN": None, "method_a_note": "to be extracted from Case 1 Method A records"},
    "case2": {"normal_partial_kN": 0.54471624, "normal_1430228_kN": None, "method_a_kN": 0.60830435},
    "case4": {"normal_partial_kN": 0.740600, "normal_longq": "pending (disclose)",
              "method_a_kN": None, "method_a_note": "to be extracted from Case 4 Method A records"},
}

# Muse 093 correction: damage roundoff tolerance; healing only when dd < -1e-6.
HEALING_D_TOL = -1.0e-6


def is_damage_healing(dd: float) -> bool:
    return float(dd) < HEALING_D_TOL


def _load_odb(ev: Path) -> Dict[str, Any]:
    return json.loads(gzip.decompress((ev / "odb_extract.json.gz").read_bytes()))


def _frames(ev: Path) -> Tuple[Any, Dict[Tuple[int, int], dict], Dict[Tuple[int, int], dict]]:
    dat_incs = sixg.g0a.parse_dat_increments(next(ev.glob("*.dat")))
    odb = _load_odb(ev)
    frames: Dict[Tuple[int, int], dict] = {}
    for si, st in enumerate(odb["steps"]):
        for fr in st["frames"]:
            inc = int(fr["increment"])
            if inc == 0:
                continue
            frames[(si + 1, inc)] = fr
    return dat_incs, frames, odb


def _energies(profile, mesh, u_nodal, d_nodal):
    import adaptive_increment_controller as aic
    mm = aic.MeshModel(
        nodes=mesh["nodes"], quads=mesh["quads"], tris=mesh["tris"],
        n_top=set(mesh["n_top"]), n_bottom=set(mesh["n_bottom"]), n_pin=set(mesh["n_pin"]),
        elem_levels={}, parent_map={}, hanging_ties=[],
        slit_y=profile.slit_y, slit_a0=profile.slit_a0,
    )
    mech = cand.compute_receiver_gp_mechanics_and_energies(
        receiver_mesh=itd2._mesh_to_transfer_dict(mm),
        u_nodal=u_nodal, d_nodal=d_nodal,
        E_GPa=profile.e_gpa, nu=profile.nu, Gc=profile.gc_kn_mm, l0=profile.l0_mm, k_res=profile.k_res,
    )
    return float(mech["elastic_energy_degraded"]), float(mech["fracture_energy_at2"])


def run_donor(a, profile) -> int:
    ev = Path(a.ev_dir)
    if not ev.is_absolute():
        ev = ROOT / ev
    inp = Path(a.inp)
    if not inp.is_absolute():
        inp = ROOT / inp
    mesh = pc.parse_mesh(inp)
    dat_incs, frames, odb = _frames(ev)
    rows = []
    for (step, inc) in sorted(frames):
        if (step, inc) not in dat_incs:
            continue
        rec = dat_incs[(step, inc)]
        phys = rec["phys"]
        md = max(float(phys[n][2]) for n in mesh["nodes"] if n in phys)
        rows.append({"step": step, "inc": int(inc), "u2_mm": float(rec["rp"]["u2"]),
                     "rf2_kN": float(rec["rp"]["rf2"]), "max_d": md,
                     "frame_value": float(frames[(step, inc)].get("frame_value", 0.0))})
    if not rows:
        raise RuntimeError("No donor frames found")
    peak_row = max(rows, key=lambda r: r["rf2_kN"])
    prefix = pc.choose_causal_prefix(rows, target=0.30, lo=0.30, hi=0.45)
    pre_step, pre_inc = int(prefix["step"]), int(prefix["inc"])
    st, meta, circles = pc.load_frame(profile, ev, inp, pre_step, pre_inc, source_job_id=a.job_id, remesh_cycle=0)
    gate = pc.gate(profile, st)
    qstat_p = ev / "qstat_xf_job.json"
    qstat = json.loads(qstat_p.read_text(encoding="utf-8")) if qstat_p.is_file() else {}
    sta = next(ev.glob("*.sta")).read_text(encoding="utf-8", errors="replace")
    hole_checks = []
    for c in circles:
        min_r = min(math.hypot(x - c["cx"], y - c["cy"]) for x, y in st.mesh.nodes.values())
        hole_checks.append({"cx": round(c["cx"], 6), "cy": round(c["cy"], 6), "r": round(c["r"], 6),
                            "min_node_r_mm": min_r, "untouched": bool(min_r >= c["r"] - 1.5e-5)})
    out = {
        "schema": "PA_DONOR_ANALYSIS", "mode": "donor", "case": profile.case, "lane": a.lane,
        "job_id": a.job_id, "ev_dir": str(ev), "inp": str(inp), "inp_sha256": pc.sha256_upper(inp),
        "mesh": {"elems": len(st.mesh.quads) + len(st.mesh.tris), "q4": len(st.mesh.quads),
                 "t3": len(st.mesh.tris), "nodes": len(st.mesh.nodes), "hanging_ties": 0,
                 "hole_checks": hole_checks},
        "n_frames": len(rows), "peak_rf2_kN": peak_row["rf2_kN"],
        "peak_frame": {"step": peak_row["step"], "inc": peak_row["inc"], "u2_mm": peak_row["u2_mm"]},
        "final_row": rows[-1],
        "donor_prefix": {"step": pre_step, "inc": pre_inc, "selection": prefix["selection"],
                         "u2_mm": float(prefix["u2_mm"]), "rf2_kN": float(prefix["rf2_kN"]),
                         "max_d": float(prefix["max_d"]), "max_d_exact_frame": meta["donor_max_d"],
                         "nearest_target_frame": prefix.get("nearest_target_frame")},
        "donor_prefix_meta": meta, "gate_at_donor_prefix": gate, "hole_checks": hole_checks,
        "sta_completed_successfully": "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in sta,
        "exit_status": int(qstat.get("Exit_status", -1)) if qstat else None,
        "job_state": qstat.get("job_state") if qstat else None,
        "walltime": (qstat.get("resources_used", {}) or {}).get("walltime") if qstat else None,
        "cput": (qstat.get("resources_used", {}) or {}).get("cput") if qstat else None,
    }
    if a.out_trajectory_csv:
        p = Path(a.out_trajectory_csv)
        if not p.is_absolute():
            p = ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["step", "inc", "u2_mm", "rf2_kN", "max_d", "frame_value"])
            w.writeheader(); w.writerows(rows)
    if a.out_json:
        p = Path(a.out_json)
        if not p.is_absolute():
            p = ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
        print("WROTE", p)
    if a.campaign_state:
        cp = Path(a.campaign_state)
        if not cp.is_absolute():
            cp = ROOT / cp
        cs = json.loads(cp.read_text(encoding="utf-8")) if cp.is_file() else {}
        cs.update({"schema": "PA_CAMPAIGN_STATE", "lane": a.lane, "case": profile.case,
                   "reference_peaks": REF_PEAKS[profile.case]})
        cs["donor"] = {"job_id": a.job_id, "peak_rf2_kN": peak_row["rf2_kN"],
                       "prefix_step": pre_step, "prefix_inc": pre_inc,
                       "prefix_u2_mm": float(prefix["u2_mm"]), "prefix_rf2_kN": float(prefix["rf2_kN"]),
                       "prefix_max_d": float(prefix["max_d"]), "ev_dir": str(ev), "inp": str(inp),
                       "inp_sha256": pc.sha256_upper(inp)}
        cs["peak_rf2_kN"] = max(float(cs.get("peak_rf2_kN", 0.0)), float(peak_row["rf2_kN"]))
        if float(peak_row["rf2_kN"]) >= float(cs.get("peak_rf2_kN", 0.0)):
            cs["peak_label"] = f"donor {a.job_id}"
        cp.parent.mkdir(parents=True, exist_ok=True)
        cp.write_text(json.dumps(cs, indent=2) + "\n", encoding="utf-8")
        print("UPDATED", cp)
    print("DONOR PREFIX", a.lane, json.dumps(out["donor_prefix"]))
    print("PEAK RF2", peak_row["rf2_kN"], out["peak_frame"])
    print("GATE", json.dumps({k: gate.get(k) for k in ("trigger", "boundary_trigger", "lookahead_h_trigger",
                                                      "annulus_trigger", "tip_xy", "tip_to_coarse_edge_mm",
                                                      "max_h_over_l0_lookahead_intact", "tip_to_hole_rim_mm")}))
    return 0


def run_cycle(a, profile) -> int:
    ev = Path(a.ev_dir)
    if not ev.is_absolute():
        ev = ROOT / ev
    inp = Path(a.inp)
    if not inp.is_absolute():
        inp = ROOT / inp
    mesh = pc.parse_mesh(inp)
    nphys = len(mesh["quads"]) + len(mesh["tris"])
    nn = len(mesh["nodes"])
    bnodes = set(mesh["n_top"]) | set(mesh["n_bottom"]) | set(mesh["n_pin"])
    # Cache geometry / BC-collar precomputations across frames (identical results,
    # avoids rebuilding 25k-element polygons and 10-ring BFS on every increment).
    _geo_cache = {}
    _og = pag.element_geometry
    def _cgeo(nodes, quads, tris):
        key = (id(nodes), id(quads), id(tris))
        v = _geo_cache.get(key)
        if v is None:
            v = _og(nodes, quads, tris)
            _geo_cache[key] = v
        return v
    pag.element_geometry = _cgeo
    _bc_cache = {}
    _obc = pag.bc_collar_elements
    def _cbc(nodes, quads, tris, bc_nodes_in, rings_in):
        key = (id(nodes), id(quads), id(tris), id(bc_nodes_in), int(rings_in))
        v = _bc_cache.get(key)
        if v is None:
            v = _obc(nodes, quads, tris, bc_nodes_in, rings_in)
            _bc_cache[key] = v
        return v
    pag.bc_collar_elements = _cbc
    dat_incs, frames, odb = _frames(ev)
    ordered = []
    for si, st in enumerate(odb["steps"]):
        for fr in st["frames"]:
            inc = int(fr["increment"])
            if inc == 0:
                continue
            key = (si + 1, inc)
            frames.setdefault(key, fr)
            ordered.append(key)
    ordered = sorted(set(ordered), key=lambda k: (k[0], k[1]))
    prev_d = prev_h = None
    min_dd = min_dh = 0.0
    heal_d = heal_h = n_heal = 0
    rows = []
    frame_cache = {}
    for (step, inc) in ordered:
        if (step, inc) not in dat_incs:
            continue
        fr = frames[(step, inc)]
        rec = dat_incs[(step, inc)]
        phys = rec["phys"]
        u = {int(n): (float(phys[n][0]), float(phys[n][1])) for n in mesh["nodes"] if n in phys}
        d_node = {int(n): max(0.0, min(1.0, float(phys[n][2]))) for n in sorted(mesh["nodes"])}
        d_elem = {int(e): sum(d_node[n] for n in conn) / len(conn)
                  for e, conn in {**mesh["quads"], **mesh["tris"]}.items()}
        gate = pag.evaluate_path_ahead_gate(
            mesh["nodes"], mesh["quads"], mesh["tris"], d_node, d_elem=d_elem,
            l0_mm=profile.l0_mm, bc_nodes=bnodes, exclude_bc_rings=pag.EXCLUDE_BC_RINGS,
            holes=profile.holes, anchor=profile.anchor,
        )
        sdv = fr.get("sdvs", {})
        sdv1_max = max(float(r[2]) for r in sdv["SDV1"]) if sdv.get("SDV1") else None
        cur_d = {(int(r[0]), int(r[1])): float(r[2]) for r in sdv.get("SDV1", [])}
        cur_h = {(int(r[0]), int(r[1])): float(r[2]) for r in sdv.get("SDV2", [])}
        if prev_d is not None and cur_d and set(cur_d) == set(prev_d):
            dd = min(cur_d[k] - prev_d[k] for k in cur_d)
            dh = (min(cur_h[k] - prev_h[k] for k in cur_h)
                  if prev_h is not None and cur_h and set(cur_h) == set(prev_h) else 0.0)
            min_dd = min(min_dd, dd); min_dh = min(min_dh, dh)
            if is_damage_healing(dd):
                heal_d += 1
            if dh < -1.0e-12:
                heal_h += 1
            n_heal += 1
        prev_d, prev_h = cur_d, cur_h
        rows.append({
            "step": step, "inc": int(inc), "u2_mm": float(rec["rp"]["u2"]),
            "rf2_kN": float(rec["rp"]["rf2"]), "max_d_nodal": float(max(d_node.values())),
            "max_sdv1": sdv1_max,
            "gate_trigger": bool(gate["trigger"]), "boundary_trigger": bool(gate["boundary_trigger"]),
            "lookahead_h_trigger": bool(gate["lookahead_h_trigger"]),
            "annulus_trigger": bool(gate["annulus_trigger"]),
            "tip_xy": gate["tip_xy"], "tip_to_coarse_edge_mm": gate["tip_to_coarse_edge_mm"],
            "tip_to_coarse_centroid_mm": gate["tip_to_coarse_centroid_mm"],
            "max_h_over_l0_lookahead_intact": gate["max_h_over_l0_lookahead_intact"],
            "lookahead_coarse_intact_count": gate["lookahead_coarse_intact_count"],
            "annulus_active": gate["annulus_active"], "annulus_coarse_count": gate["annulus_coarse_count"],
            "tip_to_hole_rim_mm": gate["tip_to_hole_rim_mm"],
        })
        frame_cache[(step, inc)] = {"u": u, "d": d_node, "rec": rec, "fr": fr}
    if not rows:
        raise RuntimeError("No cycle frames found")
    if a.step and a.inc and (a.step, a.inc) in frame_cache:
        rows_ord = sorted(rows, key=lambda r: (r["step"], r["inc"]))
    else:
        rows_ord = rows
    step1_rows = [r for r in rows if r["step"] == 1]
    step2_rows = [r for r in rows if r["step"] == 2]
    if not step1_rows or not step2_rows:
        raise RuntimeError(f"Expected Step-1 and Step-2 frames, got {len(step1_rows)}/{len(step2_rows)}")

    def key_of(r):
        return (r["step"], r["inc"])

    s1_1, s1_end, s2_end = step1_rows[0], step1_rows[-1], step2_rows[-1]
    first_trig = next((r for r in rows_ord if r["gate_trigger"]), None)
    hold_trig = [r for r in step1_rows if r["gate_trigger"]]
    adv_trig = [r for r in step2_rows if r["gate_trigger"]]

    def _inside(r):
        d = r["tip_to_coarse_edge_mm"]
        return d is None or d > 0.0

    if first_trig is None:
        cutoff = s2_end
        cutoff_reason = "no_hard_gate_trigger_full_step2_accepted"
    elif _inside(first_trig):
        cutoff = first_trig
        cutoff_reason = "first_hard_gate_trigger_frame_still_inside_refined_zone"
    else:
        idx = rows_ord.index(first_trig)
        cutoff = rows_ord[idx - 1] if idx > 0 else first_trig
        cutoff_reason = "last_frame_before_tip_exited_refined_zone"
    cutoff_idx = rows_ord.index(cutoff)
    accepted_rows = rows_ord[:cutoff_idx + 1]
    held_out_rows = rows_ord[cutoff_idx + 1:]
    exited = [r for r in accepted_rows if r["tip_to_coarse_edge_mm"] is not None and r["tip_to_coarse_edge_mm"] <= 0.0]
    margins = [r["tip_to_coarse_edge_mm"] for r in accepted_rows if r["tip_to_coarse_edge_mm"] is not None]
    hmax_acc = max(r["max_h_over_l0_lookahead_intact"] for r in accepted_rows)

    def _frame_energies(r):
        fc = frame_cache[key_of(r)]
        e_el, e_fr = _energies(profile, mesh, fc["u"], fc["d"])
        return {"step": r["step"], "inc": r["inc"], "u2_mm": r["u2_mm"], "rf2_kN": r["rf2_kN"],
                "e_elastic_kNmm": e_el, "e_fracture_kNmm": e_fr,
                "max_d_nodal": r["max_d_nodal"], "max_sdv1": r["max_sdv1"]}

    e_s1_1, e_s1_end, e_s2_end, e_cut = (_frame_energies(x) for x in (s1_1, s1_end, s2_end, cutoff))

    def _pct(new, old):
        return None if old is None or abs(old) <= 1e-18 else round(100.0 * (new - old) / abs(old), 4)

    def _tip_metrics(r):
        fc = frame_cache[key_of(r)]
        d_node = fc["d"]
        n50 = sum(1 for v in d_node.values() if v >= 0.5)
        ti = pag.locate_tip(mesh["nodes"], d_node, d_thr=0.5, anchor=profile.anchor, holes=profile.holes)
        return {"tip_xy_mm": ti["leading_tip_xy"], "tip_closest_hole_xy_mm": ti["closest_hole_tip_xy"],
                "n_nodes_ge_0.5": n50, "tip_to_hole_rim_mm": r["tip_to_hole_rim_mm"], "tip_source": ti["tip_source"]}

    tip_cut, tip_end = _tip_metrics(cutoff), _tip_metrics(s2_end)
    rf2_i1 = _pct(s1_1["rf2_kN"], a.donor_rf2)
    rf2_he = _pct(s1_end["rf2_kN"], a.donor_rf2)
    el_he = _pct(e_s1_end["e_elastic_kNmm"], a.donor_e_el)
    fr_he = _pct(e_s1_end["e_fracture_kNmm"], a.donor_e_fr)
    rollback_breach = bool((rf2_he is not None and abs(rf2_he) > 5.0) or heal_d > 0 or heal_h > 0)
    qstat_p = ev / "qstat_xf_job.json"
    qstat = json.loads(qstat_p.read_text(encoding="utf-8")) if qstat_p.is_file() else {}
    sta = next(ev.glob("*.sta")).read_text(encoding="utf-8", errors="replace")
    uel_csv = ev / "uel_energy_balance.csv"
    uel_last = None
    if uel_csv.is_file():
        ls = [l.strip() for l in uel_csv.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
        if ls:
            uel_last = ls[-1]
    circles = pc.detect_circles(profile, mesh["nodes"], mesh["quads"], mesh["tris"])
    hole_checks = []
    for c in circles:
        min_r = min(math.hypot(xy[0] - c["cx"], xy[1] - c["cy"]) for xy in mesh["nodes"].values())
        hole_checks.append({"cx": round(c["cx"], 6), "cy": round(c["cy"], 6), "r": round(c["r"], 6),
                            "min_node_r_mm": min_r, "untouched": bool(min_r >= c["r"] - 1.5e-5)})
    cycle_peak = max(r["rf2_kN"] for r in rows)
    peak_row = max(rows, key=lambda r: r["rf2_kN"])
    out = {
        "schema": "PA_CYCLE_METRICS", "mode": "cycle", "lane": a.lane, "case": profile.case,
        "cycle": int(a.cycle), "label": a.label, "pbs_job_id": a.pbs, "dc_pbs_job_id": a.dc_pbs,
        "ev_dir": str(ev), "inp": str(inp), "inp_sha256": pc.sha256_upper(inp),
        "mesh": {"elems": nphys, "q4": len(mesh["quads"]), "t3": len(mesh["tris"]), "nodes": nn,
                 "hanging_ties": 0, "hole_checks": hole_checks},
        "u2_start_mm": round(s1_1["u2_mm"], 7), "u2_end_mm": round(s2_end["u2_mm"], 7),
        "donor": {"u2_mm": a.donor_u2, "rf2_kN": a.donor_rf2,
                  "e_elastic_kNmm": a.donor_e_el, "e_fracture_kNmm": a.donor_e_fr, "max_d": a.donor_max_d},
        "hold": {"n_frames": len(step1_rows), "inc1": e_s1_1, "end": e_s1_end,
                 "rf2_transfer_inc1_jump_pct": rf2_i1, "rf2_hold_end_jump_pct": rf2_he,
                 "e_el_hold_end_jump_pct": el_he, "e_fr_hold_end_jump_pct": fr_he,
                 "healing_d_count": heal_d, "healing_h_count": heal_h, "min_dd": min_dd, "min_dh": min_dh,
                 "n_healing_compared_frames": n_heal, "rollback_gate_breach": rollback_breach,
                 "rollback_gate_criteria": "|hold-end RF2 jump| <= 5% AND healing d/h == 0"},
        "advance": {"n_frames": len(step2_rows), "end": e_s2_end, "rf2_end_kN": s2_end["rf2_kN"],
                    "e_el_end_kNmm": e_s2_end["e_elastic_kNmm"], "e_fr_end_kNmm": e_s2_end["e_fracture_kNmm"],
                    "max_d_end": s2_end["max_d_nodal"]},
        "cycle_peak_rf2_kN": cycle_peak,
        "cycle_peak_frame": {"step": peak_row["step"], "inc": peak_row["inc"], "u2_mm": peak_row["u2_mm"]},
        "tip_at_cutoff": tip_cut, "tip_at_step2_end": tip_end,
        "path_ahead_gate_audit": {
            "rule": {"lookahead_l0": pag.LOOKAHEAD_L0, "boundary_l0": pag.BOUNDARY_L0,
                     "h_gate_over_l0": pag.H_GATE_RATIO, "bc_collar_rings": pag.EXCLUDE_BC_RINGS,
                     "hole_annulus_extension": bool(profile.holes), "holes": [list(h) for h in profile.holes],
                     "checked_every_increment": True},
            "n_frames_audited": len(rows), "hold_trigger_frame_count": len(hold_trig),
            "advance_trigger_frame_count": len(adv_trig),
            "first_trigger_frame": None if first_trig is None else {
                "step": first_trig["step"], "inc": first_trig["inc"], "u2_mm": first_trig["u2_mm"],
                "boundary_trigger": first_trig["boundary_trigger"],
                "lookahead_h_trigger": first_trig["lookahead_h_trigger"],
                "annulus_trigger": first_trig["annulus_trigger"], "tip_xy": first_trig["tip_xy"],
                "tip_to_coarse_edge_mm": first_trig["tip_to_coarse_edge_mm"],
                "max_h_over_l0_lookahead_intact": first_trig["max_h_over_l0_lookahead_intact"]},
            "cutoff_reason": cutoff_reason,
            "cutoff_frame": {"step": cutoff["step"], "inc": cutoff["inc"], "u2_mm": cutoff["u2_mm"],
                             "rf2_kN": cutoff["rf2_kN"], "max_d_nodal": cutoff["max_d_nodal"],
                             "tip_xy": cutoff["tip_xy"], "tip_to_coarse_edge_mm": cutoff["tip_to_coarse_edge_mm"],
                             "max_h_over_l0_lookahead_intact": cutoff["max_h_over_l0_lookahead_intact"],
                             "gate_trigger": cutoff["gate_trigger"], "annulus_active": cutoff["annulus_active"],
                             "tip_to_hole_rim_mm": cutoff["tip_to_hole_rim_mm"]},
            "cutoff_energies": e_cut, "accepted_chain_frames": len(accepted_rows),
            "held_out_tail_frames": len(held_out_rows),
            "crack_exited_refined_zone_in_accepted_chain": bool(len(exited) > 0),
            "n_accepted_frames_with_tip_edge_distance_le_0": len(exited),
            "accepted_chain_min_tip_to_coarse_edge_mm": None if not margins else round(min(margins), 7),
            "accepted_chain_max_h_over_l0_lookahead_intact": round(hmax_acc, 5),
            "accepted_chain_max_h_over_l0_within_hard_gate": bool(hmax_acc <= pag.H_GATE_RATIO + 1e-9),
            "refined_zone_always_inside_for_accepted_chain": bool(len(exited) == 0),
        },
        "sta_completed_successfully": "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in sta,
        "exit_status": int(qstat.get("Exit_status", -1)) if qstat else None,
        "job_state": qstat.get("job_state") if qstat else None,
        "pbs_walltime": (qstat.get("resources_used", {}) or {}).get("walltime") if qstat else None,
        "pbs_cput": (qstat.get("resources_used", {}) or {}).get("cput") if qstat else None,
        "uel_energy_balance_last_row": uel_last,
    }
    if a.out_json:
        p = Path(a.out_json)
        if not p.is_absolute():
            p = ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
        print("WROTE", p)
    if a.out_frames_csv:
        p = Path(a.out_frames_csv)
        if not p.is_absolute():
            p = ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        fields = ["step", "inc", "u2_mm", "rf2_kN", "max_d_nodal", "max_sdv1", "gate_trigger",
                  "boundary_trigger", "lookahead_h_trigger", "annulus_trigger", "tip_xy",
                  "tip_to_coarse_edge_mm", "tip_to_coarse_centroid_mm",
                  "max_h_over_l0_lookahead_intact", "lookahead_coarse_intact_count",
                  "annulus_active", "annulus_coarse_count", "tip_to_hole_rim_mm"]
        with p.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields); w.writeheader()
            for r in rows:
                w.writerow({k: json.dumps(r[k]) if isinstance(r[k], list) else r[k] for k in fields})
    if a.campaign_state:
        cp = Path(a.campaign_state)
        if not cp.is_absolute():
            cp = ROOT / cp
        cs = json.loads(cp.read_text(encoding="utf-8")) if cp.is_file() else {}
        cs.setdefault("schema", "PA_CAMPAIGN_STATE")
        cs["lane"] = a.lane; cs["case"] = profile.case
        cs.setdefault("cycles", [])
        entry = {"cycle": int(a.cycle), "label": a.label, "pbs_job_id": a.pbs, "dc_pbs_job_id": a.dc_pbs,
                 "elems": nphys, "q4": len(mesh["quads"]), "t3": len(mesh["tris"]),
                 "u2_start_mm": out["u2_start_mm"], "u2_end_mm": out["u2_end_mm"],
                 "cutoff_step": cutoff["step"], "cutoff_inc": cutoff["inc"],
                 "cutoff_u2_mm": cutoff["u2_mm"], "cutoff_rf2_kN": cutoff["rf2_kN"],
                 "cutoff_max_d": cutoff["max_d_nodal"], "cutoff_tip_xy": cutoff["tip_xy"],
                 "cutoff_tip_to_coarse_edge_mm": cutoff["tip_to_coarse_edge_mm"],
                 "cycle_peak_rf2_kN": cycle_peak, "rf2_hold_end_jump_pct": rf2_he,
                 "e_el_hold_end_jump_pct": el_he, "e_fr_hold_end_jump_pct": fr_he,
                 "healing_d": heal_d, "healing_h": heal_h, "rollback_gate_breach": rollback_breach,
                 "gate_trigger_count": len(hold_trig) + len(adv_trig),
                 "accepted_chain_never_exits_refined_zone": bool(len(exited) == 0),
                 "refined_zone_always_inside_for_accepted_chain": bool(len(exited) == 0),
                 "refined_zone_h_gate_ok_accepted": bool(hmax_acc <= pag.H_GATE_RATIO + 1e-9),
                 "tip_at_cutoff_xy": tip_cut["tip_xy_mm"], "tip_to_hole_rim_mm": cutoff["tip_to_hole_rim_mm"],
                 "n_nodes_ge_0.5": tip_cut["n_nodes_ge_0.5"],
                 "sta_completed_successfully": out["sta_completed_successfully"],
                 "exit_status": out["exit_status"], "pbs_walltime": out["pbs_walltime"],
                 "inp": str(inp.relative_to(ROOT).as_posix()) if inp.is_relative_to(ROOT) else str(inp),
                 "ev_dir": str(ev)}
        cs["cycles"] = [c for c in cs["cycles"] if int(c.get("cycle", -1)) != int(a.cycle)] + [entry]
        cs["cycles"].sort(key=lambda c: int(c["cycle"]))
        cs["peak_rf2_kN"] = max(float(cs.get("peak_rf2_kN", 0.0)), cycle_peak)
        if cycle_peak >= float(cs.get("peak_rf2_kN", cycle_peak)):
            cs["peak_label"] = f"C{int(a.cycle):02d} ({a.pbs})"
        refs = REF_PEAKS[profile.case]
        cs["reference_peaks"] = refs
        if refs.get("normal_partial_kN"):
            cs["peak_vs_normal_partial_pct"] = round(100.0 * (cs["peak_rf2_kN"] / refs["normal_partial_kN"] - 1.0), 3)
        if refs.get("method_a_kN"):
            cs["peak_vs_method_a_pct"] = round(100.0 * (cs["peak_rf2_kN"] / refs["method_a_kN"] - 1.0), 3)
        cs["latest_cutoff"] = {"cycle": int(a.cycle), "step": cutoff["step"], "inc": cutoff["inc"],
                               "u2_mm": cutoff["u2_mm"], "rf2_kN": cutoff["rf2_kN"], "max_d": cutoff["max_d_nodal"],
                               "tip_xy": cutoff["tip_xy"], "tip_to_coarse_edge_mm": cutoff["tip_to_coarse_edge_mm"],
                               "gate_trigger_at_cutoff": cutoff["gate_trigger"]}
        cs["severed_5pct_of_peak"] = bool(cutoff["rf2_kN"] <= 0.05 * cs["peak_rf2_kN"])
        if refs.get("method_a_kN"):
            cs["severed_5pct_of_method_a"] = bool(cutoff["rf2_kN"] <= 0.05 * refs["method_a_kN"])
        cp.parent.mkdir(parents=True, exist_ok=True)
        cp.write_text(json.dumps(cs, indent=2) + "\n", encoding="utf-8")
        print("UPDATED", cp)
    print("CYCLE", a.lane, a.cycle, a.label, json.dumps({
        "elems": nphys, "u2": [out["u2_start_mm"], out["u2_end_mm"]],
        "max_d": [a.donor_max_d, s1_end["max_d_nodal"], s2_end["max_d_nodal"]],
        "hold_rf2_jump_pct": rf2_he, "e_el_jump_pct": el_he, "e_fr_jump_pct": fr_he,
        "healing": [heal_d, heal_h], "rollback_gate_breach": rollback_breach,
        "cutoff": [cutoff["step"], cutoff["inc"], cutoff["u2_mm"], cutoff["rf2_kN"]],
        "cutoff_reason": cutoff_reason, "accepted_always_inside": bool(len(exited) == 0),
        "max_h_over_l0_lookahead_accepted": round(hmax_acc, 5),
        "min_tip_edge_margin_mm": None if not margins else round(min(margins), 7),
        "exit_status": out["exit_status"], "sta_ok": out["sta_completed_successfully"],
        "walltime": out["pbs_walltime"],
    }, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("donor", "cycle"), required=True)
    ap.add_argument("--lane", required=True)
    ap.add_argument("--case", default="")
    ap.add_argument("--ev-dir", required=True)
    ap.add_argument("--inp", required=True)
    ap.add_argument("--job-id", default="")
    ap.add_argument("--cycle", type=int, default=0)
    ap.add_argument("--label", default="")
    ap.add_argument("--pbs", default="")
    ap.add_argument("--dc-pbs", default="")
    ap.add_argument("--donor-u2", type=float, default=0.0)
    ap.add_argument("--donor-rf2", type=float, default=0.0)
    ap.add_argument("--donor-e-el", type=float, default=0.0)
    ap.add_argument("--donor-e-fr", type=float, default=0.0)
    ap.add_argument("--donor-max-d", type=float, default=0.0)
    ap.add_argument("--step", type=int, default=0)
    ap.add_argument("--inc", type=int, default=0)
    ap.add_argument("--out-json", default="")
    ap.add_argument("--out-frames-csv", default="")
    ap.add_argument("--out-trajectory-csv", default="")
    ap.add_argument("--campaign-state", default="")
    a = ap.parse_args()
    lane_case = {"A1": "case1", "A2": "case4", "B1": "case1", "B2": "case2", "B3": "case4"}
    case = a.case or lane_case.get(a.lane, "")
    profile = pc.get_profile(case)
    if a.mode == "donor":
        return run_donor(a, profile)
    return run_cycle(a, profile)


if __name__ == "__main__":
    raise SystemExit(main())
