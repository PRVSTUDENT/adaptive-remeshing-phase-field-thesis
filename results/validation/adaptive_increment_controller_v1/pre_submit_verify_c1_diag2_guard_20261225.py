#!/usr/bin/env python3
"""Offline pre-submission verification for C1 DIAG2 GUARD continuation (resume c16)."""
from __future__ import annotations
import hashlib, json, math, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
for _p in (str(REPO), str(HERE), str(REPO / "results/validation/cross_benchmark_resolution_v2")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import autonomous_driver_v1 as core
import autonomous_driver_abaqus as ab
import adaptive_increment_controller as aic


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()


def amp(tab, t):
    if t <= tab[0][0]:
        return tab[0][1]
    for (t0, a0), (t1, a1) in zip(tab, tab[1:]):
        if t0 <= t <= t1:
            return a1 if t1 == t0 else a0 + (t - t0) / (t1 - t0) * (a1 - a0)
    return tab[-1][1]


def diff(a, b, prefix=""):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k.startswith("_") or k in ("title", "note", "variant"):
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
    c20_path = HERE / "autonomous_driver_configs/case1_v20.json"
    cfg20 = json.loads(c20_path.read_text(encoding="utf-8"))
    cfg19 = json.loads((HERE / "autonomous_driver_configs/case1_v19.json").read_text(encoding="utf-8"))
    core.validate_case_config(cfg20)
    diffs = diff(cfg20, cfg19)
    allowed = {"coverage_guard", "cycle.rollback.resume_from_accepted_cycle", "cycle.rollback.allow_config_change_on_resume"}
    unexpected = [(k.rstrip("."), a, b) for k, a, b in diffs
                  if k.rstrip(".") not in allowed and not k.startswith("coverage_guard.")]
    l0 = float(cfg20["l0_mm"])
    u2h = 0.006525
    u2t = u2h + float(cfg20["cycle"]["u2_advance_mm"])
    plan = ab.plan_step2_subdivision(cfg20["cycle"], u2h, u2t,
                                     int(cfg20["cycle"]["step2_num_increments"]),
                                     cfg20["cycle"]["step2_max_u2_increment_mm"])
    inp = REPO / cfg20["coarse_donor"]["deck_rel"]
    m = ab._parse_mesh_for_cfg(inp, cfg20)
    nodes, quads, tris = m["nodes"], m["quads"], m["tris"]
    mm = aic.MeshModel(nodes=nodes, quads=quads, tris=tris, n_top=set(m["n_top"]),
                       n_bottom=set(m["n_bottom"]), n_pin=set(m["n_pin"]),
                       elem_levels={e: 0 for e in list(quads) + list(tris)}, parent_map={}, hanging_ties=[],
                       slit_y=float(cfg20["geometry"]["slit_y"]), slit_a0=float(cfg20["geometry"]["slit_a0"]))
    u_disp = {n: (0.0, u2h * xy[1]) for n, xy in nodes.items()}
    d_node = {n: 0.0 for n in nodes}
    d_elem = {e: 0.0 for e in list(quads) + list(tris)}
    gp_h = {}
    for eid, c in list(quads.items()) + list(tris.items()):
        for gp in range(1, len(c) + 1 if len(c) == 4 else 2):
            gp_h[(eid, gp)] = max(1e-5, 0.001)
    st = aic.CommittedState(ext_step=1, remesh_cycle=0, u_ext_mm=u2h, u_disp=u_disp, d_node=d_node,
                            d_elem=d_elem, gp_h=gp_h, d_lb=dict(d_node), d_ub={n: 1.0 for n in nodes},
                            rf2_kN=0.7, rf2_top_kN=0.7, rf2_bot_kN=-0.7,
                            e_elastic_kNmm=0.002, e_fracture_kNmm=1e-4, mesh=mm, cumulative_internal_incs=1)
    with tempfile.TemporaryDirectory(prefix="c1_guard_verify_") as td:
        dm = ab.write_cycle_deck(Path(td), cfg20, st, job_base="AUTOC1_GUARD_VERIFY",
                                 deck_name="AUTOC1_GUARD_VERIFY.inp", u2_hold=u2h, u2_target=u2t,
                                 step2_num_increments=int(cfg20["cycle"]["step2_num_increments"]),
                                 step1_line_search=bool(cfg20["cycle"].get("step1_line_search", False)),
                                 step2_line_search=bool(cfg20["cycle"].get("step2_line_search", False)),
                                 step2_extrapolation=str(cfg20["cycle"].get("step2_extrapolation", "NO")),
                                 bc_collar_nodes=ab.bc_collar_nodes(mm, cfg20), damage_pinned_nodes=[],
                                 step1_time_inc_controls=cfg20["cycle"].get("step1_time_inc_controls"))
        txt = (Path(td) / "AUTOC1_GUARD_VERIFY.inp").read_text(encoding="utf-8").replace("\r\n", "\n")
        lines = txt.splitlines()
        k0 = next(i for i, ln in enumerate(lines) if ln.strip() == "*AMPLITUDE, NAME=AMP_ADVANCE_COSINE, DEFINITION=TABULAR")
        nums = []
        for ln in lines[k0 + 1:]:
            if ln.strip().startswith("*"):
                break
            nums.extend(float(x) for x in ln.split(",") if x.strip())
        table = list(zip(nums[0::2], nums[1::2]))
        idx = txt.index("*STEP, NAME=Step-2-Advance")
        s2 = txt[idx:].splitlines()
        j = next(i for i, ln in enumerate(s2) if ln.strip() == "*STATIC")
        sv = [float(x) for x in s2[j + 1].split(",")]
        n_eff = int(dm["deck_stats"]["step2_num_increments"])
        dt = sv[3]
        nsteps = int(round(1.0 / dt))
        actual = max(abs(u2t * (amp(table, k * dt) - amp(table, (k - 1) * dt))) for k in range(1, nsteps + 1))
        res = {
            "schema": "C1_DIAG2_GUARD_PRESUBMIT_VERIFY_V1", "date": "2026-12-25",
            "config_sha256": sha(c20_path), "config_diffs_vs_v19": diffs,
            "unexpected_config_diffs": unexpected,
            "resume_from_accepted_cycle": cfg20["cycle"]["rollback"].get("resume_from_accepted_cycle"),
            "donor_deck": cfg20["coarse_donor"]["deck_rel"],
            "donor_sha256": sha(inp), "disc_radius_l0": 4.0, "l0_mm": l0,
            "u2_advance_mm": float(cfg20["cycle"]["u2_advance_mm"]),
            "step2_max_u2_increment_mm": float(cfg20["cycle"]["step2_max_u2_increment_mm"]),
            "effective_step2_num_increments": n_eff,
            "bound_from_amplitude_table_mm": float(plan["step2_max_u2_increment_mm_bound"]),
            "deck_static_vals": sv,
            "increments_from_1_over_dt": nsteps,
            "actual_max_increment_mm": float(actual),
            "min_8_increments": bool(n_eff >= 8 and nsteps == n_eff),
            "bound_ok": bool(float(plan["step2_max_u2_increment_mm_bound"]) <= 1.875e-5 + 1e-15),
            "actual_ok": bool(actual <= 1.875e-5 * (1 + 1e-9)),
            "coverage_guard": cfg20.get("coverage_guard"),
            "gates": {"hold_gate_pct": cfg20["cycle"].get("hold_gate_pct"),
                      "max_halvings": cfg20["cycle"].get("max_halvings"),
                      "severance": cfg20["cycle"]["severance"],
                      "snap_exception": cfg20["cycle"].get("snap_exception"),
                      "documented_snap_accept": cfg20["cycle"].get("documented_snap_accept")},
        }
        res["all_checks_passed"] = bool(not unexpected and res["min_8_increments"] and res["bound_ok"]
                                       and res["actual_ok"] and n_eff == 21)
        (HERE / "C1_V21DISC4L0_DIAG2_GUARD_PRESUBMIT_VERIFY_20261225.json").write_text(
            json.dumps(res, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({k: res[k] for k in ("all_checks_passed", "unexpected_config_diffs",
                                             "effective_step2_num_increments", "bound_from_amplitude_table_mm",
                                             "actual_max_increment_mm", "resume_from_accepted_cycle")}, indent=2))


if __name__ == "__main__":
    main()
