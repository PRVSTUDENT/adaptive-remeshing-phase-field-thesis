"""Offline causal replay of predictive refinement over saved reduced snapshots.

Uses only history/snapshot information available before each target cycle/attempt.
Writes results/validation/adaptive_increment_controller_v1/PREDICTIVE_OFFLINE_REPLAY_20261230.json.
"""
from __future__ import annotations

import copy
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
REPO = BASE.parents[2] if False else BASE  # keep BASE as validation dir
# BASE is results/validation/adaptive_increment_controller_v1
sys.path.insert(0, str(BASE))

import autonomous_driver_v1 as core

# Runtime-only workaround for a typo in adaptive_advance_selection (prev_tip[1][0]
# should be prev_tip[0][1]). Framework file is not edited.
import inspect
_src = inspect.getsource(core.adaptive_advance_selection)
_src = _src.replace(
    "ext = math.hypot(tip[0] - prev_tip[0][0], tip[1] - prev_tip[1][0])",
    "ext = math.hypot(tip[0] - prev_tip[0][0], tip[1] - prev_tip[0][1])",
)
exec(compile(_src, "<runtime_patch_adaptive_advance_selection>", "exec"), core.__dict__)

PREDICTIVE_REFINEMENT = {
    "enabled": True,
    "capsule": {
        "min_ahead_l0_mult": 6.0,
        "safety_ahead_l0_mult": 4.0,
        "max_ahead_l0_mult": 12.0,
        "min_lateral_half_l0_mult": 3.0,
        "lateral_half_fraction": 0.35,
        "core_h_over_l0": 0.5,
        "ring1_width_l0_mult": 2.0,
        "ring2_width_l0_mult": 4.0,
        "ring1_h_over_l0": 1.0,
        "ring2_h_over_l0": 2.0,
        "behind_l0_mult": 0.5,
        "uncertain_direction_min_samples": 2,
        "uncertain_direction_angle_deg": 20.0,
    },
    "rejected_retry": {"enabled": True, "safety_margin_l0_mult": 4.0},
    "adaptive_advance": {
        "enabled": True,
        "nominal_advance_mm": 0.0006,
        "min_factor": 0.25,
        "max_factor": 1.0,
        "restore_multiplier": 1.25,
        "low_growth_streak_required": 2,
        "target_extension_l0_mult": 6.0,
    },
}


def _clean(x):
    if x is None:
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(v):
        return None
    return v


def extract_snapshot_components(snap):
    """Extract d>=0.5 connected components (bbox+tip) from a saved snapshot."""
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in snap["nodes"]}
    dn = {int(x[0]): float(x[1]) for x in snap["d_node"]}
    high = [nid for nid, d in dn.items() if d >= 0.5 and nid in nodes]
    quads = {int(q[0]): [int(x) for x in q[1:]] for q in snap["quads"]}
    tris = {int(t[0]): [int(x) for x in t[1:]] for t in snap["tris"]}
    highset = set(high)

    parent = {n: n for n in high}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    for conn in list(quads.values()) + list(tris.values()):
        hs = [n for n in conn if n in highset]
        for i in range(len(hs)):
            for j in range(i + 1, len(hs)):
                union(hs[i], hs[j])

    groups = defaultdict(list)
    for n in high:
        groups[find(n)].append(n)

    comps = []
    for gnodes in groups.values():
        xs = [nodes[n][0] for n in gnodes]
        ys = [nodes[n][1] for n in gnodes]
        tip_node = max(gnodes, key=lambda n: (nodes[n][0], nodes[n][1]))
        comps.append({
            "tip_xy_mm": [float(nodes[tip_node][0]), float(nodes[tip_node][1])],
            "bbox_mm": [float(min(xs)), float(max(xs)), float(min(ys)), float(max(ys))],
            "node_count": int(len(gnodes)),
            "peak_d": float(max(dn[n] for n in gnodes)),
        })

    comps.sort(key=lambda c: (-int(c.get("node_count") or 0), -float(c["tip_xy_mm"][0])))
    for i, c in enumerate(comps):
        c["component_id"] = "primary" if i == 0 else "secondary_%d" % (i - 1)
        c["role"] = "primary" if i == 0 else "secondary"
    return comps, high, dn, nodes


def load_full_history(rel):
    return json.loads((BASE / rel).read_text(encoding="utf-8"))


def build_cfg(base_cfg, nominal_advance):
    cfg = copy.deepcopy(base_cfg)
    block = copy.deepcopy(PREDICTIVE_REFINEMENT)
    block["adaptive_advance"]["nominal_advance_mm"] = float(nominal_advance)
    cfg["cycle"]["predictive_refinement"] = block
    return cfg


def causal_rows_for(full_hist, target_attempt_id):
    rows = full_hist["rows"]
    target_idx = None
    for i, r in enumerate(rows):
        if r.get("attempt_id") == target_attempt_id:
            target_idx = i
            break
    if target_idx is None:
        raise RuntimeError("target attempt not found: %s" % target_attempt_id)
    causal = [copy.deepcopy(r) for i, r in enumerate(rows) if i < target_idx]
    return causal, target_idx, rows


def run_transition(case, transition_id, prior_aid, target_aid, prior_snap_rel, target_snap_rel,
                   full_hist_rel, base_cfg, nominal_advance):
    full_hist = load_full_history(full_hist_rel)
    causal, target_idx, all_rows = causal_rows_for(full_hist, target_aid)

    prior_snap = json.loads((BASE / prior_snap_rel).read_text(encoding="utf-8"))
    target_snap = json.loads((BASE / target_snap_rel).read_text(encoding="utf-8"))

    prior_comps, prior_high, prior_dn, prior_nodes = extract_snapshot_components(prior_snap)
    target_comps, target_high, target_dn, target_nodes = extract_snapshot_components(target_snap)

    # inject snapshot components into the prior attempt row (latest prior row)
    for r in causal:
        if r.get("attempt_id") == prior_aid:
            r["d_ge05_components"] = copy.deepcopy(prior_comps)

    cfg = build_cfg(base_cfg, nominal_advance)

    ctx = core.build_predictive_context(cfg, causal, None, float(nominal_advance))

    # primary tip predicted extension
    pred_ext = float(ctx.get("predicted_extension_mm", 0.0))
    prim_tip = next((t for t in (ctx.get("tips") or []) if t.get("role") == "primary"),
                    (ctx.get("tips") or [None])[0])
    ahead = float(prim_tip["ahead_length_mm"]) if prim_tip else None
    halfw = float(prim_tip["lateral_half_width_mm"]) if prim_tip else None
    kind = prim_tip.get("kind") if prim_tip else None

    # actual primary tip extension to target snapshot
    actual_ext = math.hypot(
        float(target_snap["tip_xy_mm"][0]) - float(prior_snap["tip_xy_mm"][0]),
        float(target_snap["tip_xy_mm"][1]) - float(prior_snap["tip_xy_mm"][1]),
    )

    # capsule entry for primary
    prim_capsule = None
    for c in (ctx.get("capsules") or []):
        if c.get("role") == "primary" or c.get("component_id") == "primary":
            prim_capsule = c
            break
    if prim_capsule is None and ctx.get("capsules"):
        prim_capsule = ctx["capsules"][0]

    retry_region = ctx.get("retry_region")

    # coverage of target d>=0.5 nodes
    l0 = float(cfg["l0_mm"])
    n_nodes = len(target_high)
    covered_any = 0
    core_count = 0
    uncovered = []
    noncore = []
    for nid in target_high:
        x, y = target_nodes[nid]
        d = target_dn[nid]
        pr = core.predictive_target_at_point(ctx, l0, float(x), float(y))
        th = pr.get("target_h_mm")
        zone = pr.get("zone")
        rec = {"node_id": int(nid), "x": float(x), "y": float(y), "d": float(d),
               "target_h_mm": (None if th is None else float(th)), "zone": zone}
        if th is None:
            uncovered.append(rec)
        else:
            covered_any += 1
            if float(th) <= 0.5 * l0 + 1e-9:
                core_count += 1
            else:
                noncore.append(rec)

    cov_any_frac = (covered_any / n_nodes) if n_nodes else None
    core_frac = (core_count / n_nodes) if n_nodes else None

    transition = {
        "case": case,
        "transition_id": transition_id,
        "prior_attempt_id": prior_aid,
        "target_attempt_id": target_aid,
        "prior_cycle": prior_snap.get("cycle"),
        "target_cycle": target_snap.get("cycle"),
        "nominal_advance_mm": float(nominal_advance),
        "l0_mm": l0,
        "causal_cutoff": {
            "full_history_path": full_hist_rel,
            "included_row_indices": [i for i, r in enumerate(all_rows) if i < target_idx],
            "included_attempts": [r.get("attempt_id") for r in causal],
            "excluded_target_index": target_idx,
            "excluded_target_and_future_attempts": [r.get("attempt_id") for r in all_rows[target_idx:]],
        },
        "prior_snapshot_path": prior_snap_rel,
        "target_snapshot_path": target_snap_rel,
        "prior_snapshot_tip_xy_mm": [float(v) for v in prior_snap["tip_xy_mm"]],
        "target_snapshot_tip_xy_mm": [float(v) for v in target_snap["tip_xy_mm"]],
        "prior_components": prior_comps,
        "target_components": target_comps,
        "n_prior_high_nodes": len(prior_high),
        "n_target_high_nodes": len(target_high),
        "actual_primary_tip_extension_mm": float(actual_ext),
        "predicted_primary_extension_mm": pred_ext,
        "primary_capsule_kind": kind,
        "primary_ahead_length_mm": ahead,
        "primary_lateral_half_width_mm": halfw,
        "primary_growth_rate_mm_per_mm": float(prim_tip.get("growth_rate_mm_per_mm", 0.0)) if prim_tip else None,
        "primary_direction_uncertain": bool(prim_tip.get("direction_uncertain", True)) if prim_tip else None,
        "capsule_entry": prim_capsule,
        "retry_region": retry_region,
        "coverage": {
            "n_target_high_nodes": n_nodes,
            "covered_any_count": covered_any,
            "coverage_any_fraction": cov_any_frac,
            "core_count": core_count,
            "core_fraction": core_frac,
            "covered_any_boolean": bool(n_nodes > 0 and covered_any == n_nodes),
            "covered_core_boolean": bool(n_nodes > 0 and core_count == n_nodes),
            "uncovered_count": len(uncovered),
            "noncore_count": len(noncore),
            "uncovered_nodes": uncovered,
            "noncore_nodes": noncore,
        },
        "context": ctx,
    }
    return transition


def main():
    case2_base = json.loads((BASE / "autonomous_driver_configs/case2_consolidated_v2_d030_reduced_fresh_r1.json").read_text(encoding="utf-8"))
    case3_base = json.loads((BASE / "c3_reduced_1432524_status_images_20261230/evidence/config_snapshot.json").read_text(encoding="utf-8"))["config"]

    transitions = []

    # Case2 transitions
    transitions.append(run_transition(
        "case2", "c5_accepted_to_c6_att01_rejected",
        "cycle05_att01_h0", "cycle06_att01_h0",
        "c2_reduced_1432481_images_20261230/evidence/cycle05_att01_h0_snapshot.json",
        "c2_cycle6_failure_audit_20261230/evidence/cycle06_att01_h0_snapshot.json",
        "c2_reduced_1432481_rfu_overlay_20261230/evidence/full_history.json",
        case2_base, 0.0006,
    ))
    transitions.append(run_transition(
        "case2", "c6_att01_rejected_to_c6_att02_rejected",
        "cycle06_att01_h0", "cycle06_att02_h0",
        "c2_cycle6_failure_audit_20261230/evidence/cycle06_att01_h0_snapshot.json",
        "c2_cycle6_failure_audit_20261230/evidence/cycle06_att02_h0_snapshot.json",
        "c2_reduced_1432481_rfu_overlay_20261230/evidence/full_history.json",
        case2_base, 0.0006,
    ))
    transitions.append(run_transition(
        "case2", "c6_att02_rejected_to_c6_att03_rejected",
        "cycle06_att02_h0", "cycle06_att03_h0",
        "c2_cycle6_failure_audit_20261230/evidence/cycle06_att02_h0_snapshot.json",
        "c2_cycle6_failure_audit_20261230/evidence/cycle06_att03_h0_snapshot.json",
        "c2_reduced_1432481_rfu_overlay_20261230/evidence/full_history.json",
        case2_base, 0.0006,
    ))

    # Case3 transition
    transitions.append(run_transition(
        "case3", "c2_att03_accepted_to_c3_att02_rejected",
        "cycle02_att03_h0", "cycle03_att02_h0",
        "c3_reduced_1432524_status_images_20261230/evidence/cycle02_att03_h0_snapshot.json",
        "c3_reduced_1432524_status_images_20261230/evidence/cycle03_att02_h0_snapshot.json",
        "c3_reduced_1432524_status_images_20261230/evidence/full_history.json",
        case3_base, 0.0125,
    ))

    # summary table
    summary = []
    for t in transitions:
        cap = t["capsule_entry"] or {}
        rr = t["retry_region"] or {}
        cov = t["coverage"]
        summary.append({
            "case": t["case"],
            "target": "%s -> %s" % (t["prior_attempt_id"], t["target_attempt_id"]),
            "pred_ext_mm": t["predicted_primary_extension_mm"],
            "actual_ext_mm": t["actual_primary_tip_extension_mm"],
            "capsule_kind": t["primary_capsule_kind"],
            "ahead_mm": t["primary_ahead_length_mm"],
            "halfwidth_mm": t["primary_lateral_half_width_mm"],
            "retry_region_bbox_mm": (rr.get("bbox_mm") if isinstance(rr, dict) else None),
            "coverage_any_fraction": cov["coverage_any_fraction"],
            "core_fraction": cov["core_fraction"],
            "covered_boolean": cov["covered_any_boolean"],
            "uncovered_nodes": cov["uncovered_count"],
        })

    report = {
        "schema": "PREDICTIVE_OFFLINE_REPLAY_20261230_V1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "description": "Causal offline replay of predictive refinement over saved reduced snapshots. No framework/PBS edits.",
        "predictive_refinement_block": PREDICTIVE_REFINEMENT,
        "transitions": transitions,
        "summary_table": summary,
        "case3_note": "c3 att02 has no accepted snapshot target; no further predictive transition evaluated.",
    }

    out_path = BASE / "PREDICTIVE_OFFLINE_REPLAY_20261230.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("WROTE", out_path)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()