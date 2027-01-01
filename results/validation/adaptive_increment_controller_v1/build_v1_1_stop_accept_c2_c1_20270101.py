#!/usr/bin/env python3
"""Build REDUCED V1.1 STOP-AND-ACCEPT configs, Step-0 previews, diffs, and PBS packages (C2 first, C1 second)."""
import copy
import hashlib
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
from matplotlib.figure import Figure
from matplotlib.patches import Circle
from PIL import Image

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HERE = ROOT / "results/validation/adaptive_increment_controller_v1"
CFG = HERE / "autonomous_driver_configs"
OUT = HERE / "V1_1_STOP_ACCEPT_STEP0_PREVIEW_20270101"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "results/validation/cross_benchmark_resolution_v2"))

import autonomous_driver_v1 as core
import fresh_start_step0 as fs0
import build_autodrv_stageb_packages as stageb
import audit_p0_c1_donor_v4_six_gates as sixg

VERSION = "CONSOLIDATED_GUARD_RECEIVER_V2_ALIGNED_D030_PB_LOCAL_PATCH_COMPLETE_REDUCED_V1_1_STOP_ACCEPT"
TPL_NAME = "CONSOLIDATED_GENERIC_FRAMEWORK_TEMPLATE_V2_D030_PB_LOCAL_PATCH_COMPLETE.json"
RED_TPL_NAME = "REDUCED_FROZEN_FRAMEWORK_TEMPLATE_20270101.json"
EXPECTED_RED_SHA = "DC5F8DFD13190010663A032B2489BDD77C08229753E653D41D649004942AC1C1"

STOP_AND_ACCEPT_BLOCK = {
    "enabled": True,
    "feed_filename": "v1_1_stop_and_accept_live_metrics.json",
    "producer_enabled": True,
    "producer_interval_sec": 15.0,
    "poll_interval_sec": 15.0,
    "d50_trigger_l0_mult": 1.5,
    "extra_margin_l0_mult": 0.5,
    "early_threshold": 0.30,
    "mature_threshold": 0.50,
    "pre_patch_from_stop_front": True,
    "pre_patch_shift_l0_mult": 1.5,
    "fine_stepping": {
        "factor": 0.5,
        "hole_proximity_l0_mult": 6.0,
        "near_peak_rf2_fraction": 0.90,
        "second_rf_rise_drop_fraction": 0.02,
    },
    "notes": "REDUCED V1.1 stop-and-accept (HND-106): clean equilibrium stop-frame accept when d>=0.50 front within max(1.5*l0, expected+0.5*l0) of h>l0/2 boundary OR d>=0.30 front reaches boundary (every hotspot incl. hole re-nucleation). Linear hold, nominal advance cap, fine stepping 0.5x near initiation/peak/new hotspot/6*l0 hole-boundary/2nd RF rise, exact shifted pre-patch.",
}

GRADED_SAFETY_BLOCK = {
    "enabled": True,
    "fine_h_over_l0": 0.5,
    "ring1_h_over_l0": 1.0,
    "early_threshold": 0.30,
    "mature_threshold": 0.50,
    "notes": "REDUCED V1.1 graded safety: reject ONLY d>=0.50 in coarse h>l0/2 OR d>=0.30 in h>l0; d in [0.30,0.50) inside ring1 (0.5*l0<h<=l0) permitted. Healing=0, force gate, documented snap, rollback max 3 unchanged.",
}


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()


def diff_paths(a, b, p=""):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            q = f"{p}.{k}" if p else k
            if k not in a:
                out.append({"path": q, "absent_in": "first", "second": b[k]})
            elif k not in b:
                out.append({"path": q, "first": a[k], "absent_in": "second"})
            elif a[k] != b[k]:
                out += diff_paths(a[k], b[k], q)
    elif a != b:
        out.append({"path": p, "first": a, "second": b})
    return out


def render_step0_pair(case_label: str, tag: str, cfg: dict, audit: dict, nodes: dict, quads: dict, tris: dict):
    conns = list(quads.values()) + list(tris.values())
    polys = [[nodes[n] for n in c] for c in conns]
    edges = set()
    for c in quads.values():
        for k in range(4):
            a, b = c[k], c[(k + 1) % 4]
            edges.add((a, b) if a < b else (b, a))
    for c in tris.values():
        for k in range(3):
            a, b = c[k], c[(k + 1) % 3]
            edges.add((a, b) if a < b else (b, a))
    x0, x1, y0, y1 = cfg["geometry"]["plate_bounds"]
    hole = cfg["geometry"].get("hole_center")
    hr = cfg["geometry"].get("hole_radius")
    imgs = {}
    for kind in ("mesh_only", "damage_only"):
        fig = Figure(figsize=(16.5, 9.6), dpi=115, facecolor="white")
        canvas = FigureCanvasAgg(fig)
        fig.text(0.5, 0.955, f"{case_label} REDUCED V1.1 STOP-AND-ACCEPT — Step-0: {kind.replace('_', ' ')}", ha="center", va="center", fontsize=17.5, fontweight="bold")
        fig.text(0.5, 0.92, f"Coarse {audit['base_nphys']:,} -> Step-0 {audit['nphys']:,} elems ({len(quads):,} Q4 + {len(tris):,} T3, {len(nodes):,} nodes) · d=0 pristine", ha="center", va="center", fontsize=11.5, color="#333333")
        fig.text(0.5, 0.892, f"Core ahead6/lat2/beh1 l0 h<=0.5*l0 · ring1 h<=l0 · ring2 h<=2*l0 · linear_hold · stop-and-accept + graded safety · wake coarsening OFF · template DC5F8DFD...", ha="center", va="center", fontsize=9.8, color="#333333")
        ax = fig.add_axes([0.33, 0.07, 0.34, 0.78])
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("x (mm)", fontsize=11)
        ax.set_ylabel("y (mm)", fontsize=11)
        ax.tick_params(labelsize=9)
        if kind == "mesh_only":
            ax.add_collection(LineCollection([[nodes[a], nodes[b]] for a, b in edges], colors="#2b2b2b", linewidths=0.12, antialiased=False))
            if hole is not None and hr is not None:
                ax.add_patch(Circle((hole[0], hole[1]), hr, fill=False, edgecolor="#1f77b4", linewidth=1.5, ls="--", zorder=6))
            ax.add_patch(Circle((audit["disc_center_xy_mm"][0], audit["disc_center_xy_mm"][1]), audit["disc_radius_mm"], fill=False, edgecolor="#d62728", linewidth=1.8, ls="--", zorder=7))
            ax.set_title("Step-0 mesh only", fontsize=14, pad=8)
            outp = OUT / f"{tag}_STEP0_mesh_only.png"
        else:
            pc = PolyCollection(polys, array=np.zeros(len(polys), float), cmap="inferno", norm=Normalize(0, 1), edgecolors="none", linewidths=0, antialiased=False)
            ax.add_collection(pc)
            if hole is not None and hr is not None:
                ax.add_patch(Circle((hole[0], hole[1]), hr, facecolor="white", edgecolor="none", zorder=6))
            ax.set_title("Step-0 damage only (virgin d=0)", fontsize=14, pad=8)
            cax = fig.add_axes([0.68, 0.07, 0.014, 0.78])
            cb = fig.colorbar(pc, cax=cax)
            cb.set_ticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
            cb.ax.tick_params(labelsize=9)
            cb.set_label("Phase-field damage d (inferno 0-1)", fontsize=11)
            outp = OUT / f"{tag}_STEP0_damage_only.png"
        canvas.draw()
        Image.fromarray(np.asarray(canvas.buffer_rgba())[:, :, :3]).save(outp)
        imgs[kind] = {"path": str(outp.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(outp), "bytes": outp.stat().st_size}
    return imgs


def build_case(spec: dict, red_tpl: dict, red_sha: str):
    src_cfg = json.loads((CFG / spec["src_cfg_name"]).read_text(encoding="utf-8"))
    cfg = copy.deepcopy(src_cfg)
    cfg["title"] = f"{spec['case_label']} REDUCED V1.1 STOP-AND-ACCEPT R1 (ahead6/lat2/beh1, linear_hold, graded safety)"
    cfg["status"] = f"CONFIGURED_V1_1_STOP_ACCEPT_R1"
    cfg["variant"] = spec["variant"]
    cfg["framework_version"] = VERSION
    cfg["framework_template"] = str((CFG / TPL_NAME).relative_to(ROOT)).replace("\\", "/")

    ref = cfg["cycle"]["refinement"]
    ref["strategy"] = "red_green_current"
    ref["ratio"] = 1.25
    ref["reduced_refinement"] = copy.deepcopy(red_tpl["reduced_refinement"])
    ref["reduced_refinement"]["directional"]["ahead_l0_mult"] = 6.0
    ref["reduced_refinement"]["directional"]["lateral_l0_mult"] = 2.0
    ref["reduced_refinement"]["directional"]["behind_l0_mult"] = 1.0
    ref["reduced_refinement"]["directional"]["core_h_over_l0"] = 0.5
    ref["reduced_refinement"]["graded"]["ring1_h_over_l0"] = 1.0
    ref["reduced_refinement"]["graded"]["ring2_h_over_l0"] = 2.0
    ref["reduced_refinement"]["narrow_wake"]["wake_coarsening"]["enabled"] = False
    ref["reduced_refinement"]["separate_hotspots"]["enabled"] = True
    ref["final_stage_band"] = copy.deepcopy(red_tpl["final_stage_band"])
    ref["multi_hotspot"] = copy.deepcopy(red_tpl["multi_hotspot"])

    cfg["coverage_guard"] = copy.deepcopy(red_tpl["coverage_guard"])
    cfg["coverage_guard"]["graded_safety"] = copy.deepcopy(GRADED_SAFETY_BLOCK)

    cfg["cycle"]["step2_ramp"] = "linear_hold"
    cfg["cycle"]["stop_and_accept"] = copy.deepcopy(STOP_AND_ACCEPT_BLOCK)
    cfg["cycle"]["documented_snap_accept"] = copy.deepcopy(red_tpl["documented_snap_accept"])
    cfg["cycle"]["max_halvings"] = int(red_tpl["cycle_guard"]["max_halvings"])
    cfg["cycle"]["rollback"] = copy.deepcopy(red_tpl["cycle_guard"]["rollback"])
    cfg["cycle"]["rollback"]["resume_from_accepted_cycle"] = None
    cfg["cycle"]["rollback"]["restart_last_accepted_on_resume"] = False
    cfg["cycle"]["rollback"]["resume_after_terminal_snap"] = True
    cfg["cycle"]["adaptive_advance"] = copy.deepcopy(red_tpl["cycle_guard"]["adaptive_advance"])
    cfg["cycle"]["adaptive_advance"]["reason"] = "Superseded by REDUCED V1.1 stop_and_accept fine stepping & nominal cap per HND-106."
    cfg["cycle"]["retained_peak_rf2_kN"] = None
    cfg["cycle"]["iteration_cap"] = 100
    cfg["cycle"]["late_stage"]["enabled"] = False
    cfg["cycle"]["rf_tail_extension"]["enabled"] = False
    cfg["cycle"]["early_intervention"]["enabled"] = False

    cfg["coarse_donor"]["job_base"] = spec["job_base"]
    cfg["solver"]["notes"] = (
        f"REDUCED V1.1 STOP-AND-ACCEPT single rank serial in 64GB/168h longq (HND-106); "
        f"ahead6/lat2/beh1 h<=l0/2, ring1 h<=l0, ring2 h<=2*l0, narrow wake, thin annuli, "
        f"separate hotspots, wake coarsening OFF, linear_hold, graded safety + rejection/rollback kept."
    )

    blob = json.dumps(cfg).lower()
    for bad in ("wedge", "budget_narrow", "budget-aware", "early_abort", "early-abort", "stepfix", "step_fix", "predictive_capsule", "predictive_refinement"):
        assert bad not in blob, f"Forbidden token found in {spec['case_id']} V1.1 config: {bad}"

    dst = CFG / spec["dst_cfg_name"]
    dst.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    loaded = core.load_case_config(path=dst)
    core.validate_case_config(loaded)

    base_rel = cfg["coarse_donor"]["deck_rel"]
    tmpdeck = OUT / f"_{spec['case_id']}_v1_1_step0_preview.inp"
    audit, nodes, quads, tris = fs0.write_step0_deck(loaded, ROOT / base_rel, tmpdeck, spec["job_base"])
    parsed = sixg.parse_case1_inp_mesh(tmpdeck)
    assert len(parsed["nodes"]) == len(nodes) and len(parsed["quads"]) == len(quads) and len(parsed["tris"]) == len(tris)
    tmpdeck.unlink()
    audit["out_deck"] = None
    audit["out_deck_sha256"] = None
    audit_path = OUT / f"{spec['tag']}_STEP0_AUDIT.json"
    audit_path.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")

    imgs = render_step0_pair(spec["case_label"], spec["tag"], cfg, audit, nodes, quads, tris)

    pspec = {
        "case_id": spec["case_id"],
        "config_name": spec["dst_cfg_name"],
        "out_dir": spec["out_dir"],
        "bundle_name": spec["bundle_name"],
        "pbs_name": f"submit_{spec['job_name']}.pbs",
        "manifest_name": f"M1_{spec['job_name']}_MANIFEST.json",
        "job_name": spec["job_name"],
        "run_dir": spec["run_dir"],
        "contract_id": spec["contract_id"],
        "batch_name": f"M1_{spec['job_name']}",
        "campaign_id": spec["campaign_id"],
        "operation_id": spec["operation_id"],
        "purpose": f"{spec['case_label']} REDUCED V1.1 STOP-AND-ACCEPT R1 (HND-106): ahead6/lat2/beh1 h<=l0/2, ring1 h<=l0, ring2 h<=2*l0, narrow wake, thin annuli, separate hotspots, wake coarsening OFF, linear_hold, live stop-and-accept (d>=0.50 predictive margin / d>=0.30 boundary reach), graded safety (d>=0.50 in h>l0/2 or d>=0.30 in h>l0), healing=0/force gate/documented snap/rollback max 3 kept.",
        "walltime": "168:00:00",
        "walltime_hours": 168,
        "memory_gb": 64,
    }
    built = stageb.build_one(pspec)
    od = ROOT / "models/pandey_kumar_mode1/336_autonomous_driver_v1" / spec["out_dir"]
    diffs = diff_paths(cfg, src_cfg)

    return {
        "case_id": spec["case_id"],
        "job_name": spec["job_name"],
        "contract_id": spec["contract_id"],
        "run_dir": spec["run_dir"],
        "out_dir": spec["out_dir"],
        "config_path": str(dst.relative_to(ROOT)).replace("\\", "/"),
        "config_sha256": sha(dst),
        "base_config_name": spec["src_cfg_name"],
        "base_config_sha256": sha(CFG / spec["src_cfg_name"]),
        "manifest_path": str((od / pspec["manifest_name"]).relative_to(ROOT)).replace("\\", "/"),
        "manifest_name": pspec["manifest_name"],
        "manifest_sha256": built["manifest_sha256"],
        "pbs_name": pspec["pbs_name"],
        "pbs_sha256": built["pbs_sha256"],
        "bundle_name": spec["bundle_name"],
        "bundle_sha256": built["bundle_sha256"],
        "command_sha256": built["command_sha256"],
        "notif_sha256": built["notif_sha256"],
        "step0": {
            "initial_coarse_elems": audit["base_nphys"],
            "step0_refined_elems": audit["nphys"],
            "q4": len(quads), "t3": len(tris), "nodes": len(nodes),
            "disc_elems": audit["disc_elems"],
            "disc_max_h_over_l0": audit["disc_max_h_sqrt_area_over_l0"],
            "annulus_elems": audit["annulus_elems"],
            "annulus_max_h_over_l0": audit["annulus_max_h_sqrt_area_over_l0"],
            "audit_path": str(audit_path.relative_to(ROOT)).replace("\\", "/"),
            "audit_sha256": sha(audit_path),
        },
        "images": imgs,
        "config_diff_vs_reduced_v1": diffs,
    }


def main():
    red_tpl_path = CFG / RED_TPL_NAME
    red_sha = sha(red_tpl_path)
    assert red_sha == EXPECTED_RED_SHA, f"Template SHA mismatch: {red_sha} != {EXPECTED_RED_SHA}"
    red_tpl = json.loads(red_tpl_path.read_text(encoding="utf-8"))

    specs = [
        {
            "case_id": "case2",
            "case_label": "Case 2",
            "tag": "C2_V1_1_STOP_ACCEPT_R1",
            "src_cfg_name": "case2_consolidated_v2_d030_reduced_fresh_final_r1.json",
            "dst_cfg_name": "case2_reduced_v1_1_stop_accept_r1.json",
            "variant": "CASE2_REDUCED_V1_1_STOP_ACCEPT_R1",
            "job_base": "AUTOC2_V1_1_STOP_ACCEPT_STEP0",
            "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V1_1_STOP_ACCEPT_R1",
            "out_dir": "P1_case2_singlejob_v1_1_stop_accept_r1_lq64_entryq",
            "bundle_name": "AUTODRV_C2_V1_1_STOP_ACCEPT_R1_BUNDLE.tar.gz",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v1_1_stop_accept_r1_lq64_entryq",
            "contract_id": "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V1_1_STOP_ACCEPT_R1",
            "campaign_id": "AUTODRV_V1_1_CASE2_STOP_ACCEPT_R1",
            "operation_id": "AUTODRV_V1_1_CASE2_SINGLEJOB_RUN_STOP_ACCEPT_R1",
        },
        {
            "case_id": "case1",
            "case_label": "Case 1",
            "tag": "C1_V1_1_STOP_ACCEPT_R1",
            "src_cfg_name": "case1_consolidated_v2_d030_reduced_fresh_r1.json",
            "dst_cfg_name": "case1_reduced_v1_1_stop_accept_r1.json",
            "variant": "CASE1_REDUCED_V1_1_STOP_ACCEPT_R1",
            "job_base": "AUTOC1_V1_1_STOP_ACCEPT_STEP0",
            "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V1_1_STOP_ACCEPT_R1",
            "out_dir": "P0_case1_singlejob_v1_1_stop_accept_r1_lq64_entryq",
            "bundle_name": "AUTODRV_C1_V1_1_STOP_ACCEPT_R1_BUNDLE.tar.gz",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_v1_1_stop_accept_r1_lq64_entryq",
            "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V1_1_STOP_ACCEPT_R1",
            "campaign_id": "AUTODRV_V1_1_CASE1_STOP_ACCEPT_R1",
            "operation_id": "AUTODRV_V1_1_CASE1_SINGLEJOB_RUN_STOP_ACCEPT_R1",
        },
    ]

    results = {}
    diffs_all = {}
    for s in specs:
        res = build_case(s, red_tpl, red_sha)
        diffs_all[s["case_id"]] = res.pop("config_diff_vs_reduced_v1")
        results[s["case_id"]] = res
        print(f"{s['case_id'].upper()}: elems={res['step0']['initial_coarse_elems']}->{res['step0']['step0_refined_elems']} cfg={res['config_sha256']} man={res['manifest_sha256']} pbs={res['pbs_sha256']} bun={res['bundle_sha256']}")

    build_json = HERE / "V1_1_STOP_ACCEPT_BUILD_20270101.json"
    build_json.write_text(json.dumps({
        "schema": "V1_1_STOP_ACCEPT_BUILD_20270101_V1",
        "date": "2027-01-01",
        "reduced_frozen_template_sha256": red_sha,
        "submission_order": ["case2", "case1"],
        "source_shas": {
            "autonomous_driver_v1.py": sha(HERE / "autonomous_driver_v1.py"),
            "autonomous_driver_abaqus.py": sha(HERE / "autonomous_driver_abaqus.py"),
            "live_odb_metrics_producer.py": sha(HERE / "live_odb_metrics_producer.py"),
        },
        "jobs": results,
    }, indent=2) + "\n", encoding="utf-8", newline="\n")

    diff_json = HERE / "V1_1_STOP_ACCEPT_CONFIG_DIFF_20270101.json"
    diff_json.write_text(json.dumps({
        "schema": "V1_1_STOP_ACCEPT_CONFIG_DIFF_V1",
        "date": "2027-01-01",
        "reduced_frozen_template_sha256": red_sha,
        "diffs_vs_reduced_v1": diffs_all,
    }, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("BUILD_JSON:", sha(build_json), "DIFF_JSON:", sha(diff_json))


if __name__ == "__main__":
    main()
