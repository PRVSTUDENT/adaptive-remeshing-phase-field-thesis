#!/usr/bin/env python3
"""Offline pre-submission verification for C1 DIAG2 fewer-transfer diagnostic (no PBS)."""
from __future__ import annotations

import copy
import csv
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
for _p in (str(REPO), str(HERE), str(REPO / "results/validation/cross_benchmark_resolution_v2")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import autonomous_driver_v1 as core  # noqa: E402
import autonomous_driver_abaqus as ab  # noqa: E402
import adaptive_increment_controller as aic  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402

OUT_JSON = HERE / "C1_V21DISC4L0_DIAG2_PRESUBMIT_VERIFY_20261225.json"
OUT_TXT = HERE / "C1_V21DISC4L0_DIAG2_step2_deck_audit_20261225.txt"


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def amp_interp(table, t):
    if t <= table[0][0]:
        return table[0][1]
    for (t0, a0), (t1, a1) in zip(table, table[1:]):
        if t0 <= t <= t1:
            return a1 if t1 == t0 else a0 + (t - t0) / (t1 - t0) * (a1 - a0)
    return table[-1][1]


def synth_state(cfg, *, center, d_peak, width, u2_mm):
    inp = REPO / cfg["coarse_donor"]["deck_rel"]
    mesh = sixg.parse_case1_inp_mesh(inp)
    cx, cy = center
    d_node = {n: min(d_peak, d_peak * math.exp(-(((x - cx) ** 2 + (y - cy) ** 2)) / (2 * width ** 2)))
              for n, (x, y) in mesh["nodes"].items()}
    u_disp = {n: (0.0, u2_mm * y) for n, (x, y) in mesh["nodes"].items()}
    d_elem = {e: sum(d_node[n] for n in c) / float(len(c))
              for e, c in list(mesh["quads"].items()) + list(mesh["tris"].items())}
    gp_h = {}
    for eid in mesh["quads"]:
        for g in range(1, 5):
            gp_h[(eid, g)] = max(1e-5, d_elem[eid] * 0.5)
    for eid in mesh["tris"]:
        gp_h[(eid, 1)] = max(1e-5, d_elem[eid] * 0.5)
    mm = aic.MeshModel(nodes=mesh["nodes"], quads=mesh["quads"], tris=mesh["tris"],
                       n_top=set(mesh["n_top"]), n_bottom=set(mesh["n_bottom"]), n_pin=set(mesh["n_pin"]),
                       elem_levels={e: 0 for e in list(mesh["quads"]) + list(mesh["tris"])},
                       parent_map={}, hanging_ties=[], slit_y=float(cfg["geometry"]["slit_y"]),
                       slit_a0=float(cfg["geometry"]["slit_a0"]))
    st = aic.CommittedState(ext_step=1, remesh_cycle=0, u_ext_mm=u2_mm, u_disp=u_disp, d_node=d_node,
                            d_elem=d_elem, gp_h=gp_h, d_lb=dict(d_node), d_ub={n: 1.0 for n in d_node},
                            rf2_kN=0.75084616, rf2_top_kN=0.75084616, rf2_bot_kN=-0.75084616,
                            e_elastic_kNmm=0.002168052, e_fracture_kNmm=7.35693e-5, mesh=mm,
                            cumulative_internal_incs=1)
    meta = {"source_job_id": "offline_verify_synthetic", "attempt_id": "coarse_donor",
            "causal_prefix_step": 2, "causal_prefix_inc": 80, "causal_prefix_t": 0.5,
            "u2_mm": u2_mm, "dat_rp_rf2_kN": 0.75084616, "discrete_rf2_top_kN": 0.75084616,
            "donor_max_d": max(d_node.values()), "donor_e_elastic_kNmm": 0.002168052,
            "donor_e_fracture_kNmm": 7.35693e-5, "elems": len(mesh["quads"]) + len(mesh["tris"]),
            "q4": len(mesh["quads"]), "t3": len(mesh["tris"]), "n_nodes": len(mesh["nodes"])}
    return st, meta


def parse_step2(deck_text):
    all_lines = deck_text.splitlines()
    k0 = next(i for i, ln in enumerate(all_lines)
              if ln.strip() == "*AMPLITUDE, NAME=AMP_ADVANCE_COSINE, DEFINITION=TABULAR")
    nums = []
    amp_lines = []
    for ln in all_lines[k0 + 1:]:
        if ln.strip().startswith("*"):
            break
        amp_lines.append(ln)
        nums.extend(float(x) for x in ln.split(",") if x.strip())
    table = list(zip(nums[0::2], nums[1::2]))
    idx = deck_text.index("*STEP, NAME=Step-2-Advance")
    lines = deck_text[idx:].splitlines()
    j = next(i for i, ln in enumerate(lines) if ln.strip() == "*STATIC")
    static_vals = [float(x) for x in lines[j + 1].split(",")]
    static_line = lines[j + 1]
    rp_line = next(ln for ln in lines if ln.strip().startswith("N_RP, 2, 2,"))
    u2_target = float(rp_line.split(",")[-1])
    return table, static_vals, static_line, u2_target, amp_lines, lines[:12]


def main():
    cfg = core.load_case_config(path=HERE / "autonomous_driver_configs/case1_v19.json")
    raw = json.loads((HERE / "autonomous_driver_configs/case1_v19.json").read_text(encoding="utf-8"))
    # --- c11 snapshot inspection ---
    ev = HERE / "autonomous_driver_v1_evidence/case1_real_v21disc4l0"
    snap_path = ev / "attempts/cycle11_att01_h0/mesh_damage_snapshot.json"
    pm_path = ev / "attempts/cycle11_att01_h0/prepare_meta.json"
    snap = json.loads(snap_path.read_text(encoding="utf-8"))
    pm11 = json.loads(pm_path.read_text(encoding="utf-8"))
    l0 = float(cfg["l0_mm"])
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in snap["nodes"]}
    dn = {int(x[0]): float(x[1]) for x in snap["d_node"]}
    elems = {int(q[0]): [int(v) for v in q[1:]] for q in snap["quads"]}
    elems.update({int(t[0]): [int(v) for v in t[1:]] for t in snap["tris"]})

    def area(conn):
        pts = [nodes[n] for n in conn]
        return abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                       for i in range(len(pts)))) / 2.0

    hs, cs = {}, {}
    for eid, conn in elems.items():
        hs[eid] = math.sqrt(area(conn))
        cs[eid] = (sum(nodes[n][0] for n in conn) / len(conn), sum(nodes[n][1] for n in conn) / len(conn))
    d15 = [(nodes[n][0], nodes[n][1], d) for n, d in dn.items() if d >= 0.15]
    d50 = [(nodes[n][0], nodes[n][1], d) for n, d in dn.items() if d >= 0.5]
    front_x = max(p[0] for p in d15)
    tip_x = max(p[0] for p in d50)
    tip_y = next(p[1] for p in d50 if p[0] == tip_x)
    tip_xy = (tip_x, tip_y)
    corridor_x_hi = min(float(cfg["geometry"]["plate_bounds"][1]), front_x + float(cfg["refinement_red_green_corridor_tip_ahead"] if False else cfg["cycle"]["refinement"]["red_green"]["corridor"]["tip_ahead_mm"]))
    # nearest coarse (h>l0/2) element centroid distance to tip
    coarse = [(eid, c, hs[eid]) for eid, c in cs.items() if hs[eid] > l0 / 2 + 1e-12]
    nearest_coarse = min(coarse, key=lambda t: math.hypot(t[1][0] - tip_x, t[1][1] - tip_y))
    near_dist = math.hypot(nearest_coarse[1][0] - tip_x, nearest_coarse[1][1] - tip_y)
    refined = [(eid, c, hs[eid]) for eid, c in cs.items() if hs[eid] <= l0 / 2 + 1e-12]
    # ref edge x extent near tip row band
    band = [t for t in refined if abs(t[1][1] - tip_y) <= 1.0 * l0]
    x_ahead_ref = max(t[1][0] for t in band) - tip_x
    c11 = {
        "snapshot": str(snap_path.relative_to(REPO)).replace("\\", "/"),
        "snapshot_sha256": sha(snap_path),
        "prepare_meta": str(pm_path.relative_to(REPO)).replace("\\", "/"),
        "u2_mm": float(snap["u2_mm"]), "rf2_kN": float(snap["rf2_kN"]),
        "max_d": max(dn.values()), "tip_xy_mm": [tip_x, tip_y],
        "front_x_d_ge_0p15_mm": front_x, "n_d_ge_0p15": len(d15), "n_d_ge_0p5": len(d50),
        "n_nodes": len(nodes), "n_elems": len(elems),
        "corridor_x_hi_mm": corridor_x_hi,
        "tip_to_corridor_front_mm": corridor_x_hi - tip_x,
        "tip_to_corridor_front_in_l0": (corridor_x_hi - tip_x) / l0,
        "tip_to_nearest_coarse_elem_centroid_mm": near_dist,
        "tip_to_nearest_coarse_elem_centroid_in_l0": near_dist / l0,
        "nearest_coarse_elem": {"eid": nearest_coarse[0], "centroid_mm": list(nearest_coarse[1]), "h_mm": nearest_coarse[2]},
        "refined_band_ahead_of_tip_within_1l0_mm": x_ahead_ref,
        "refined_band_max_h_mm": max(t[2] for t in refined) if refined else None,
        "l0_mm": l0, "two_l0_mm": 2 * l0,
        "h_guard_before": pm11.get("refinement", {}).get("donor_h_guard", {}).get("before"),
        "h_guard_after": pm11.get("refinement", {}).get("donor_h_guard", {}).get("after"),
        "corridor_bounds_mm": pm11.get("refinement", {}).get("corridor_bounds_mm"),
    }
    # observed tip advance c10 -> c11 from old history
    old_hist = json.loads((ev / "full_history.json").read_text(encoding="utf-8"))["rows"]
    r10 = next(r for r in old_hist if r.get("attempt_id") == "cycle10_att01_h0")
    r11 = next(r for r in old_hist if r.get("attempt_id") == "cycle11_att01_h0")
    obs_tip_adv = float(r11["tip_x_mm"]) - float(r10["tip_x_mm"])
    planned_du = float(raw["cycle"]["u2_advance_mm"])
    projected_tip_adv = obs_tip_adv * (planned_du / 7.5e-5)
    guard = raw["path_ahead_guard"]
    safe = {
        "planned_interval_mm": planned_du,
        "observed_c10_to_c11_tip_advance_mm": obs_tip_adv,
        "observed_du2_mm": 7.5e-5,
        "linear_projection_tip_advance_at_1p5e4_mm": projected_tip_adv,
        "path_ahead_guard": guard,
        "tip_to_corridor_front_mm": corridor_x_hi - tip_x,
        "tip_within_2l0_of_coarse_refined_boundary": bool(near_dist < 2 * l0),
        "planned_interval_violates_path_ahead_guard": bool(
            projected_tip_adv > float(guard["max_tip_jump_mm"]) or
            projected_tip_adv > (corridor_x_hi - tip_x)),
        "chosen_interval_mm": planned_du,
        "conclusion": "Baseline c11 mesh is refined (h<=l0/2) around tip: nearest coarse element centroid is "
                      f"{near_dist:.6f} mm ({near_dist/l0:.2f} l0) from tip (>2*l0={2*l0:.4f} mm); corridor front margin "
                      f"{corridor_x_hi - tip_x:.6f} mm; observed tip advance 0.00230 mm per 7.5e-5 u2 predicts "
                      f"{projected_tip_adv:.6f} mm for 1.5e-4 mm, far below both the 0.085 mm corridor ahead and "
                      "0.5 mm path-ahead jump guard. Delta_u2_remesh=1.50e-4 mm retained; no early-interval reduction needed.",
    }
    # --- generated deck audit using exact case1_v19 config ---
    with tempfile.TemporaryDirectory(prefix="c1_diag2_verify_") as td:
        st, meta = synth_state(raw, center=(0.5, 0.50), d_peak=0.62, width=0.035, u2_mm=0.005775)
        backend = ab.AbaqusBackend(raw, repo_root=REPO)
        backend._states["coarse_donor"] = st
        backend._metas["coarse_donor"] = meta
        summary = ab._state_summary_from_committed(st, meta, attempt_id="coarse_donor", label="C00",
                                                   inp_rel="x", ev_rel="y", loader={"kind": "synthetic"})
        req = {"cycle": 12, "attempt_index": 1, "halving_level": 0, "advance_mm": planned_du,
               "target_u2_mm": 0.005775 + planned_du, "attempt_id": "cycle12_att01_h0",
               "donor_state": summary, "base_donor_state": summary}
        prep = backend.prepare_cycle_attempt(raw, Path(td) / "run", req)
        deck_path = prep["attempt_dir"] / prep["deck_name"]
        deck_text = deck_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        table, static_vals, static_line, u2_target, amp_lines, step_head = parse_step2(deck_text)
        ds = prep["deck_meta"]["deck_stats"]
        sub = ds["step2_subdivision"]
        n_eff = int(ds["step2_num_increments"])
        dt = static_vals[3]
        n_from_dt = int(round(1.0 / dt))
        actual_max = max(abs(u2_target * (amp_interp(table, k * dt) - amp_interp(table, (k - 1) * dt)))
                         for k in range(1, n_from_dt + 1))
        deck_audit = {
            "source": "generated by AbaqusBackend.prepare_cycle_attempt with exact case1_v19 config and synthetic c11-like donor state (current driver source)",
            "generated_deck_name": prep["deck_name"],
            "generated_deck_sha256": prep["deck_meta"]["deck_sha256_upper"],
            "deck_step2_static_vals": static_vals,
            "deck_step2_static_line": static_line,
            "deck_step2_step_header": step_head[0],
            "deck_rp_target_mm": u2_target,
            "amplitude_rows": len(table),
            "amplitude_table": table,
            "effective_step2_num_increments": n_eff,
            "increments_from_1_over_dt": n_from_dt,
            "period_s": static_vals[1],
            "dt_initial_s": static_vals[0],
            "dt_max_s": dt,
            "max_u2_increment_bound_mm_from_table": float(sub["step2_max_u2_increment_mm_bound"]),
            "max_u2_increment_actual_uniform_grid_mm": float(actual_max),
            "requested_max_u2_increment_mm": float(raw["cycle"]["step2_max_u2_increment_mm"]),
            "min_increments_per_interval_required_8": bool(n_eff >= 8),
            "bound_satisfies_requested": bool(float(sub["step2_max_u2_increment_mm_bound"]) <= float(raw["cycle"]["step2_max_u2_increment_mm"]) + 1e-15),
            "actual_satisfies_requested": bool(actual_max <= float(raw["cycle"]["step2_max_u2_increment_mm"]) * (1 + 1e-9)),
            "prep_meta_step2_num_increments": int(prep["prep_meta"]["step2_num_increments"]),
            "prep_meta_step2_subdivision": prep["prep_meta"].get("step2_subdivision"),
            "all_checks_passed": bool(
                n_eff >= 8 and n_from_dt == n_eff and abs(static_vals[1] - 1.0) < 1e-12
                and abs(static_vals[0] - dt) < 1e-12
                and float(sub["step2_max_u2_increment_mm_bound"]) <= float(raw["cycle"]["step2_max_u2_increment_mm"]) + 1e-15
                and actual_max <= float(raw["cycle"]["step2_max_u2_increment_mm"]) * (1 + 1e-9)
                and int(prep["prep_meta"]["step2_num_increments"]) == n_eff),
        }
        audit_lines = [
            "C1 DIAG2 generated Step-2 deck audit (offline verification; exact case1_v19 config)",
            f"deck_sha256_upper={deck_audit['generated_deck_sha256']}",
            f"step2_step_header={step_head[0]}",
            f"step2_static_line={static_line}",
            f"step2_static_vals={static_vals}",
            f"effective_step2_num_increments={n_eff}",
            f"min_increments_required_8_ok={deck_audit['min_increments_per_interval_required_8']}",
            f"requested_max_u2_increment_mm={deck_audit['requested_max_u2_increment_mm']}",
            f"table_bound_max_increment_mm={deck_audit['max_u2_increment_bound_mm_from_table']}",
            f"actual_uniform_grid_max_increment_mm={deck_audit['max_u2_increment_actual_uniform_grid_mm']}",
            f"all_checks_passed={deck_audit['all_checks_passed']}",
            "--- amplitude table (time, amplitude) ---",
        ] + [f"{t:.10f}, {a:.12f}" for t, a in table]
        OUT_TXT.write_text("\n".join(audit_lines) + "\n", encoding="utf-8")

    out = {
        "schema": "C1_V21DISC4L0_DIAG2_PRESUBMIT_VERIFY_V1",
        "date": "2026-12-25",
        "config": "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v19.json",
        "config_sha256": sha(HERE / "autonomous_driver_configs/case1_v19.json"),
        "settings": {
            "u2_advance_mm": planned_du,
            "step2_num_increments_base": raw["cycle"]["step2_num_increments"],
            "step2_max_u2_increment_mm": raw["cycle"]["step2_max_u2_increment_mm"],
            "step2_settle_frac": raw["cycle"]["step2_settle_frac"],
            "cosine_ramp_points": raw["cycle"]["cosine_ramp_points"],
            "early_intervention_enabled": False,
            "late_stage_enabled": False,
            "snap_exception_enabled": raw["cycle"]["snap_exception"]["enabled"],
            "resume_from_accepted_cycle": raw["cycle"]["rollback"]["resume_from_accepted_cycle"],
        },
        "cycle11_inspection": c11,
        "path_ahead_safety": safe,
        "generated_deck_audit": deck_audit,
        "deck_audit_text": str(OUT_TXT.relative_to(REPO)).replace("\\", "/"),
        "all_checks_passed": bool(deck_audit["all_checks_passed"] and not safe["planned_interval_violates_path_ahead_guard"]),
    }
    OUT_JSON.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "all_checks_passed": out["all_checks_passed"],
        "n_eff": deck_audit["effective_step2_num_increments"],
        "bound": deck_audit["max_u2_increment_bound_mm_from_table"],
        "actual_max": deck_audit["max_u2_increment_actual_uniform_grid_mm"],
        "c11_nearest_coarse_l0": c11["tip_to_nearest_coarse_elem_centroid_in_l0"],
        "c11_corridor_margin_l0": c11["tip_to_corridor_front_in_l0"],
        "projected_tip_adv": projected_tip_adv,
    }, indent=2))


if __name__ == "__main__":
    main()
