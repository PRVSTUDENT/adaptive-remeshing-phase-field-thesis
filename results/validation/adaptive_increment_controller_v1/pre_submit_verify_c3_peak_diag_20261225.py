#!/usr/bin/env python3
"""Offline pre-submission verification for Case 3 Variant A/B peak diagnostics."""
from __future__ import annotations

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


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def amp_interp(table, t):
    if t <= table[0][0]:
        return table[0][1]
    for (t0, a0), (t1, a1) in zip(table, table[1:]):
        if t0 <= t <= t1:
            return a1 if t1 == t0 else a0 + (t - t0) / (t1 - t0) * (a1 - a0)
    return table[-1][1]


def parse_step2(deck_text):
    all_lines = deck_text.splitlines()
    k0 = next(i for i, ln in enumerate(all_lines)
              if ln.strip() == "*AMPLITUDE, NAME=AMP_ADVANCE_COSINE, DEFINITION=TABULAR")
    nums = []
    for ln in all_lines[k0 + 1:]:
        if ln.strip().startswith("*"):
            break
        nums.extend(float(x) for x in ln.split(",") if x.strip())
    table = list(zip(nums[0::2], nums[1::2]))
    idx = deck_text.index("*STEP, NAME=Step-2-Advance")
    lines = deck_text[idx:].splitlines()
    j = next(i for i, ln in enumerate(lines) if ln.strip() == "*STATIC")
    static_vals = [float(x) for x in lines[j + 1].split(",")]
    rp_line = next(ln for ln in lines if ln.strip().startswith("N_RP, 2, 2,"))
    u2_target = float(rp_line.split(",")[-1])
    return table, static_vals, u2_target


def make_state(cfg, u2_mm=0.044735):
    inp = REPO / cfg["coarse_donor"]["deck_rel"]
    m = ab._parse_mesh_for_cfg(inp, cfg)
    nodes, quads, tris = m["nodes"], m["quads"], m["tris"]
    l0 = float(cfg["l0_mm"])
    tx, ty = float(cfg["geometry"].get("notch_root_x_mm", 10.0)), float(cfg["geometry"]["slit_y"])
    u_disp = {n: (0.0, u2_mm * xy[1] / 120.0) for n, xy in nodes.items()}
    d_node = {n: (0.35 if ((xy[0] - tx) ** 2 + (xy[1] - ty) ** 2) <= (2.0 * l0) ** 2 else 0.0)
              for n, xy in nodes.items()}
    d_elem = {e: sum(d_node[n] for n in conn) / float(len(conn))
              for e, conn in list(quads.items()) + list(tris.items())}
    gp_h = {}
    for eid in quads:
        for gp in (1, 2, 3, 4):
            gp_h[(eid, gp)] = max(1e-5, d_elem[eid] * 0.001)
    for eid in tris:
        gp_h[(eid, 1)] = max(1e-5, d_elem[eid] * 0.001)
    mm = aic.MeshModel(nodes=nodes, quads=quads, tris=tris, n_top=set(m["n_top"]),
                       n_bottom=set(m["n_bottom"]), n_pin=set(m["n_pin"]),
                       elem_levels={e: 0 for e in list(quads) + list(tris)},
                       parent_map={}, hanging_ties=[], slit_y=ty, slit_a0=float(cfg["geometry"]["slit_a0"]))
    st = aic.CommittedState(ext_step=589, remesh_cycle=0, u_ext_mm=u2_mm, u_disp=u_disp,
                            d_node=d_node, d_elem=d_elem, gp_h=gp_h, d_lb=dict(d_node),
                            d_ub={n: 1.0 for n in nodes}, rf2_kN=3.5, rf2_top_kN=3.5, rf2_bot_kN=-3.5,
                            e_elastic_kNmm=0.08, e_fracture_kNmm=0.001, mesh=mm, cumulative_internal_incs=589)
    meta = {"source_job_id": "pre_submit_verify", "attempt_id": "coarse_donor", "causal_prefix_step": 1,
            "causal_prefix_inc": 589, "causal_prefix_t": 0.589, "u2_mm": u2_mm, "dat_rp_rf2_kN": 3.5,
            "donor_max_d": max(d_node.values()), "donor_e_elastic_kNmm": 0.08, "donor_e_fracture_kNmm": 0.001,
            "elems": len(quads) + len(tris), "q4": len(quads), "t3": len(tris), "n_nodes": len(nodes)}
    return st, meta, len(nodes), len(quads) + len(tris)


def diff(a, b, prefix=""):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k.startswith("_") or k in ("title", "note", "status", "variant", "upgrade_note",
                                          "v14_change_note", "v12_change_note"):
                continue
            if k not in a:
                out.append((prefix + k, "<absent>", b[k]))
            elif k not in b:
                out.append((prefix + k, a[k], "<absent>"))
            else:
                out += diff(a[k], b[k], prefix + k + ".")
    elif a != b:
        out.append((prefix, a, b))
    return out


def main():
    cfg14 = json.loads((HERE / "autonomous_driver_configs/case3_v14.json").read_text(encoding="utf-8"))
    out = {"schema": "C3_PEAK_DIAG_PRESUBMIT_VERIFY_V1", "date": "2026-12-25", "variants": {}}
    all_ok = True
    for name, cname, rl0 in (("A", "case3_v15.json", 4.0), ("B", "case3_v16.json", 6.0)):
        cfg_path = HERE / "autonomous_driver_configs" / cname
        cfg = core.load_case_config(path=cfg_path)
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
        d = diff(raw, cfg14)
        # ensure only authorized changes
        allowed_prefixes = ("cycle.u2_advance_mm", "cycle.step2_num_increments",
                            "cycle.step2_max_u2_increment_mm", "cycle.max_cycles", "cycle.iteration_cap",
                            "cycle.early_intervention.enabled", "cycle.late_stage.enabled",
                            "cycle.rollback", "cycle.peak_diagnostic_stop", "coverage_guard", "coarse_donor.deck_rel")
        unexpected = [(k, av, bv) for k, av, bv in d if not any(k == ap or k.startswith(ap + ".") for ap in allowed_prefixes)]
        # advance plan
        u2h, u2t = 0.044735, 0.044735 + float(raw["cycle"]["u2_advance_mm"])
        plan = ab.plan_step2_subdivision(raw["cycle"], u2h, u2t, int(raw["cycle"]["step2_num_increments"]),
                                         raw["cycle"]["step2_max_u2_increment_mm"])
        with tempfile.TemporaryDirectory(prefix=f"c3_verify_{name}_") as td:
            st, meta, nn, ne = make_state(raw)
            deck_name = f"AUTOC3_{name}_VERIFY.inp"
            deck_meta = ab.write_cycle_deck(
                Path(td), raw, st, job_base=f"AUTOC3_{name}_VERIFY", deck_name=deck_name,
                u2_hold=u2h, u2_target=u2t,
                step2_num_increments=int(raw["cycle"]["step2_num_increments"]),
                step1_line_search=bool(raw["cycle"].get("step1_line_search", False)),
                step2_line_search=bool(raw["cycle"].get("step2_line_search", False)),
                step2_extrapolation=str(raw["cycle"].get("step2_extrapolation", "NO")),
                bc_collar_nodes=ab.bc_collar_nodes(st.mesh, raw),
                damage_pinned_nodes=[],
                step1_time_inc_controls=raw["cycle"].get("step1_time_inc_controls"))
            deck_path = Path(td) / deck_name
            deck_text = deck_path.read_text(encoding="utf-8").replace("\r\n", "\n")
            table, static_vals, u2_target = parse_step2(deck_text)
            n_eff = int(deck_meta["deck_stats"]["step2_num_increments"])
            dt = static_vals[3]
            n_steps = int(round(1.0 / dt))
            actual_max = max(abs(u2_target * (amp_interp(table, k * dt) - amp_interp(table, (k - 1) * dt)))
                             for k in range(1, n_steps + 1))
            if name == "A":
                audit = json.loads((HERE / "disc_donor_approval_20261222/disc_donor_step0_audit.json").read_text(encoding="utf-8"))
                donor_audit = next(d for d in audit["donors"] if d["case"] == "case3")
            else:
                donor_audit = json.loads((HERE / "C3_V21DISC6L0_DONOR_PREVIEW_20261225.json").read_text(encoding="utf-8"))
            holes_ok = all(h["untouched"] for h in donor_audit["hole_checks"])
            pin_bc_present = all(s in deck_text for s in (
                "999999, 2.0000000000e+01, 1.0000000000e+02",
                "N_BOTTOM, 1, 1, 0.0\nN_BOTTOM, 2, 2, 0.0",
                "N_TOP, 1, 1, 0.0"))
            checks = {
                "config_valid": True,
                "unexpected_config_diffs": unexpected,
                "config_diff_count": len(d),
                "u2_advance_mm": float(raw["cycle"]["u2_advance_mm"]),
                "step2_max_u2_increment_mm": float(raw["cycle"]["step2_max_u2_increment_mm"]),
                "step2_num_increments_base": int(raw["cycle"]["step2_num_increments"]),
                "effective_step2_num_increments": n_eff,
                "bound_from_amplitude_table_mm": float(plan["step2_max_u2_increment_mm_bound"]),
                "deck_static_line": static_vals,
                "deck_static_max_dt": dt,
                "increments_from_1_over_dt": n_steps,
                "deck_max_prescribed_increment_actual_mm": float(actual_max),
                "min_8_increments": bool(n_eff >= 8 and n_steps == n_eff),
                "bound_ok": bool(float(plan["step2_max_u2_increment_mm_bound"]) <= float(raw["cycle"]["step2_max_u2_increment_mm"]) + 1e-15),
                "actual_ok": bool(actual_max <= float(raw["cycle"]["step2_max_u2_increment_mm"]) * (1 + 1e-9)),
                "donor_deck": raw["coarse_donor"]["deck_rel"],
                "donor_sha256": sha(REPO / raw["coarse_donor"]["deck_rel"]),
                "disc_radius_l0": rl0,
                "disc_radius_mm": rl0 * float(raw["l0_mm"]),
                "topology_n_nodes": nn, "topology_nphys": ne,
                "deck_sha256": deck_meta["deck_sha256_upper"],
                "holes_untouched": holes_ok,
                "pin_hole_bc_present": pin_bc_present,
                "coverage_guard": raw.get("coverage_guard"),
                "peak_diagnostic_stop": raw["cycle"].get("peak_diagnostic_stop"),
                "snap_exception": raw["cycle"].get("snap_exception"),
                "documented_snap_accept": raw["cycle"].get("documented_snap_accept"),
                "gate_values": {
                    "hold_gate_pct": raw["cycle"].get("hold_gate_pct"),
                    "max_halvings": raw["cycle"].get("max_halvings"),
                    "severance_rf2_fraction_of_peak": raw["cycle"]["severance"]["rf2_fraction_of_peak"],
                    "path_ahead_guard": raw.get("path_ahead_guard"),
                    "donor_h_guard": raw.get("donor_h_guard"),
                },
            }
            checks["all_checks_passed"] = bool(
                not unexpected and checks["min_8_increments"] and checks["bound_ok"] and checks["actual_ok"]
                and checks["holes_untouched"] and checks["pin_hole_bc_present"]
                and checks["effective_step2_num_increments"] == 25
                and checks["u2_advance_mm"] == 0.0125 and checks["step2_max_u2_increment_mm"] == 0.0015625)
            all_ok = all_ok and checks["all_checks_passed"]
            out["variants"][name] = checks
    out["all_checks_passed"] = bool(all_ok)
    (HERE / "C3_PEAK_DIAGNOSTICS_PRESUBMIT_VERIFY_20261225.json").write_text(
        json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"all_checks_passed": all_ok, "variants": {
        k: {kk: vv[kk] for kk in ("effective_step2_num_increments", "bound_from_amplitude_table_mm",
                                 "deck_max_prescribed_increment_actual_mm", "donor_sha256", "disc_radius_mm",
                                 "unexpected_config_diffs", "all_checks_passed")}
        for k, vv in out["variants"].items()}}, indent=2))


if __name__ == "__main__":
    main()
