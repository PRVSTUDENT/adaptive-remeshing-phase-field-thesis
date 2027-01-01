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
OUT = HERE / "C2_REDUCED_FRESH_FINAL_STEP0_PREVIEW_20270101"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "results/validation/cross_benchmark_resolution_v2"))

import autonomous_driver_v1 as core
import fresh_start_step0 as fs0
import build_autodrv_stageb_packages as stageb
import audit_p0_c1_donor_v4_six_gates as sixg

VERSION = "CONSOLIDATED_GUARD_RECEIVER_V2_ALIGNED_D030_PB_LOCAL_PATCH_COMPLETE_REDUCED"
TPL_NAME = "CONSOLIDATED_GENERIC_FRAMEWORK_TEMPLATE_V2_D030_PB_LOCAL_PATCH_COMPLETE.json"
RED_TPL_NAME = "REDUCED_FROZEN_FRAMEWORK_TEMPLATE_20270101.json"
EXPECTED_RED_SHA = "DC5F8DFD13190010663A032B2489BDD77C08229753E653D41D649004942AC1C1"
C2_SRC_NAME = "case2_consolidated_v2_d030_reduced_fresh_r1.json"
C2_DST_NAME = "case2_consolidated_v2_d030_reduced_fresh_final_r1.json"
C1_NAME = "case1_consolidated_v2_d030_reduced_fresh_r1.json"
C3_NAME = "case3_consolidated_v2_d030_reduced_fresh_r1.json"
C4_NAME = "case4_consolidated_v2_d030_reduced_fresh_r1.json"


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


def main():
    red_tpl_path = CFG / RED_TPL_NAME
    red_sha = sha(red_tpl_path)
    assert red_sha == EXPECTED_RED_SHA, f"Template SHA mismatch: {red_sha} != {EXPECTED_RED_SHA}"
    red_tpl = json.loads(red_tpl_path.read_text(encoding="utf-8"))

    c2_src = json.loads((CFG / C2_SRC_NAME).read_text(encoding="utf-8"))
    c1 = json.loads((CFG / C1_NAME).read_text(encoding="utf-8"))
    c3 = json.loads((CFG / C3_NAME).read_text(encoding="utf-8"))
    c4 = json.loads((CFG / C4_NAME).read_text(encoding="utf-8"))

    cfg = copy.deepcopy(c2_src)
    cfg["title"] = "CASE2 REDUCED-FROZEN FINAL FRESH-START Step-0 validation R1 (R=6*l0 notch disc + thin hole annulus r+0.5*l0)"
    cfg["status"] = "CONFIGURED_V2_D030_REDUCED_FRESH_FINAL_R1"
    cfg["variant"] = "CASE2_V2_D030_REDUCED_FRESH_FINAL_R1"
    cfg["framework_version"] = VERSION
    cfg["framework_template"] = str((CFG / TPL_NAME).relative_to(ROOT)).replace("\\", "/")

    # Stamp canonical REDUCED_FROZEN_FRAMEWORK_TEMPLATE_20270101 blocks identically to C1/C3/C4
    ref = cfg["cycle"]["refinement"]
    ref["strategy"] = "red_green_current"
    ref["ratio"] = 1.25
    ref["reduced_refinement"] = copy.deepcopy(red_tpl["reduced_refinement"])
    ref["final_stage_band"] = copy.deepcopy(red_tpl["final_stage_band"])
    ref["multi_hotspot"] = copy.deepcopy(red_tpl["multi_hotspot"])
    rg = ref["red_green"]
    rg["allowed_max_level"] = 8
    rg["apply_arc_snapback"] = True
    rg["enforce_donor_h_le_l0_half"] = True
    rg["flank_aware"] = True
    rg["max_refinement_iterations"] = 8
    rg["notes"] = "REDUCED frozen final framework: conforming 1.25x red-green, full-plate corridor with geometry-specific bounds/clearance, h<=l0/2 active band, 0 hanging ties, hole untouched; no hard-coded path."

    cfg["coverage_guard"] = copy.deepcopy(red_tpl["coverage_guard"])
    cfg["cycle"]["documented_snap_accept"] = copy.deepcopy(red_tpl["documented_snap_accept"])
    cfg["cycle"]["max_halvings"] = int(red_tpl["cycle_guard"]["max_halvings"])
    cfg["cycle"]["rollback"] = copy.deepcopy(red_tpl["cycle_guard"]["rollback"])
    cfg["cycle"]["rollback"]["resume_from_accepted_cycle"] = None
    cfg["cycle"]["rollback"]["restart_last_accepted_on_resume"] = False
    cfg["cycle"]["rollback"]["resume_after_terminal_snap"] = True
    cfg["cycle"]["adaptive_advance"] = copy.deepcopy(red_tpl["cycle_guard"]["adaptive_advance"])
    cfg["cycle"]["adaptive_advance"]["reason"] = "Disabled in reduced C3/C1/C4 frozen template; matched for reduced final Case2 per HND-104."
    cfg["cycle"]["retained_peak_rf2_kN"] = None
    cfg["cycle"]["iteration_cap"] = 100
    cfg["cycle"]["late_stage"]["enabled"] = False
    cfg["cycle"]["rf_tail_extension"]["enabled"] = False
    cfg["cycle"]["early_intervention"]["enabled"] = False

    base_rel = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp"
    job_base = "AUTOC2_REDUCED_FRESH_FINAL_V2D030_STEP0"
    cfg["coarse_donor"]["deck_rel"] = base_rel
    cfg["coarse_donor"]["job_base"] = job_base
    cfg["coarse_donor"]["fresh_start_step0"] = {
        "enabled": True,
        "disc_enabled": True,
        "initial_coarse_deck_rel": base_rel,
        "disc_center_xy_mm": [0.5, 0.5],
        "disc_radius_l0_mult": 6.0,
        "annulus_holes": [{"x": 0.65, "y": 0.65, "r": 0.1}],
        "annulus_width_l0_mult": 0.5,
        "h_over_l0_limit": 0.5,
        "rp_coords_mm": [0.5, 1.0],
        "load_target_u2_mm": 0.0048,
        "quality_repair": True,
        "min_angle_deg": 15.0,
        "policy": "Framework-generated Step-0 from initial coarse mesh only (R=6*l0 notch disc + thin hole annulus r+0.5*l0); h<=l0/2; reduced frozen final framework; no hand-built donor; no predefined crack path; no broad-band pre-refinement.",
    }
    cfg["coarse_donor"]["causal_cutoff"]["expected_from_recorded"] = {
        "note": "Fresh-start reduced final validation: framework generates Step-0 from initial coarse mesh; causal max_d>=0.30 cutoff unchanged; no prior-solution donor or predefined crack path.",
        "threshold": 0.3,
    }
    cfg["solver"]["notes"] = f"Reduced-frozen final fresh-start Step-0 validation single rank serial in 64GB/168h longq; initial coarse deck {base_rel}; framework generates R=6*l0 disc + thin annulus r+0.5*l0 h<=l0/2; no hand-built donor; no V4.2/V1.1 features."

    # Assert zero V4.2 / V1.1 feature keys
    blob = json.dumps(cfg).lower()
    for bad in ("wedge", "budget_narrow", "budget-aware", "early_abort", "early-abort", "stepfix", "step_fix", "linear_hold", "predictive_context", "predictive_advance"):
        assert bad not in blob, f"Forbidden V4.2/V1.1 token found: {bad}"

    dst = CFG / C2_DST_NAME
    dst.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    loaded = core.load_case_config(path=dst)
    core.validate_case_config(loaded)

    # Preview Step-0 mesh from base coarse deck
    tmpdeck = OUT / "_c2_step0_preview.inp"
    audit, nodes, quads, tris = fs0.write_step0_deck(loaded, ROOT / base_rel, tmpdeck, job_base)
    parsed = sixg.parse_case1_inp_mesh(tmpdeck)
    assert len(parsed["nodes"]) == len(nodes) and len(parsed["quads"]) == len(quads) and len(parsed["tris"]) == len(tris)
    tmpdeck.unlink()
    audit["out_deck"] = None
    audit["out_deck_sha256"] = None
    audit_path = OUT / "C2_REDUCED_FRESH_FINAL_V2D030_STEP0_AUDIT.json"
    audit_path.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")

    # Render separate Step-0 mesh-only and damage-only PNGs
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
    imgs = {}
    for kind in ("mesh_only", "damage_only"):
        fig = Figure(figsize=(16.5, 9.6), dpi=115, facecolor="white")
        canvas = FigureCanvasAgg(fig)
        fig.text(0.5, 0.955, f"Case 2 REDUCED-FROZEN FINAL FRESH START — Step-0 framework refinement: {kind.replace('_', ' ')}", ha="center", va="center", fontsize=17.5, fontweight="bold")
        fig.text(0.5, 0.92, f"Initial coarse {audit['base_nphys']:,} elems -> Step-0 {audit['nphys']:,} elems ({len(quads):,} Q4 + {len(tris):,} T3, {len(nodes):,} nodes) · d=0 pristine", ha="center", va="center", fontsize=11.5, color="#333333")
        fig.text(0.5, 0.892, f"R=6*l0 notch disc + thin hole annulus r+0.5*l0 · annulus {audit['annulus_elems']:,} (maxh/l0 {audit['annulus_max_h_sqrt_area_over_l0']:.4f}) · disc {audit['disc_elems']:,} (maxh/l0 {audit['disc_max_h_sqrt_area_over_l0']:.4f}) · h<=0.5*l0 · template DC5F8DFD...", ha="center", va="center", fontsize=9.8, color="#333333")
        ax = fig.add_axes([0.33, 0.07, 0.34, 0.78])
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("x (mm)", fontsize=11)
        ax.set_ylabel("y (mm)", fontsize=11)
        ax.tick_params(labelsize=9)
        if kind == "mesh_only":
            ax.add_collection(LineCollection([[nodes[a], nodes[b]] for a, b in edges], colors="#2b2b2b", linewidths=0.12, antialiased=False))
            ax.add_patch(Circle((0.65, 0.65), 0.1, fill=False, edgecolor="#1f77b4", linewidth=1.5, ls="--", zorder=6))
            ax.add_patch(Circle((audit["disc_center_xy_mm"][0], audit["disc_center_xy_mm"][1]), audit["disc_radius_mm"], fill=False, edgecolor="#d62728", linewidth=1.8, ls="--", zorder=7))
            ax.set_title("Step-0 mesh only", fontsize=14, pad=8)
            outp = OUT / "C2_REDUCED_FRESH_FINAL_V2D030_STEP0_mesh_only.png"
        else:
            pc = PolyCollection(polys, array=np.zeros(len(polys), float), cmap="inferno", norm=Normalize(0, 1), edgecolors="none", linewidths=0, antialiased=False)
            ax.add_collection(pc)
            ax.add_patch(Circle((0.65, 0.65), 0.1, facecolor="white", edgecolor="none", zorder=6))
            ax.set_title("Step-0 damage only (virgin d=0)", fontsize=14, pad=8)
            cax = fig.add_axes([0.68, 0.07, 0.014, 0.78])
            cb = fig.colorbar(pc, cax=cax)
            cb.set_ticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
            cb.ax.tick_params(labelsize=9)
            cb.set_label("Phase-field damage d (inferno 0-1)", fontsize=11)
            outp = OUT / "C2_REDUCED_FRESH_FINAL_V2D030_STEP0_damage_only.png"
        canvas.draw()
        Image.fromarray(np.asarray(canvas.buffer_rgba())[:, :, :3]).save(outp)
        imgs[kind] = {"path": str(outp.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(outp), "bytes": outp.stat().st_size}

    # Build package via stageb.build_one
    job_name = "PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_FINAL_R1"
    out_dir = "P1_case2_singlejob_v2d030_reduced_fresh_final_r1_lq64_entryq"
    bundle_name = "AUTODRV_C2_REDUCED_FRESH_FINAL_R1_BUNDLE.tar.gz"
    pbs_name = f"submit_{job_name}.pbs"
    manifest_name = f"M1_{job_name}_MANIFEST.json"
    run_dir = "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v2d030_reduced_fresh_final_r1_lq64_entryq"
    contract_id = "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V2D030_REDUCED_FRESH_FINAL_R1"

    pspec = {
        "case_id": "case2",
        "config_name": C2_DST_NAME,
        "out_dir": out_dir,
        "bundle_name": bundle_name,
        "pbs_name": pbs_name,
        "manifest_name": manifest_name,
        "job_name": job_name,
        "run_dir": run_dir,
        "contract_id": contract_id,
        "batch_name": f"M1_{job_name}",
        "campaign_id": "AUTODRV_V1_CASE2_V2D030_REDUCED_FRESH_FINAL_R1",
        "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V2D030_REDUCED_FRESH_FINAL_R1",
        "purpose": "Case2 fresh REDUCED frozen FINAL framework R1 from initial coarse mesh using REDUCED_FROZEN_FRAMEWORK_TEMPLATE_20270101 (SHA DC5F8DFD...): framework-generated Step-0 R=6*l0 disc + thin hole annulus r+0.5*l0, h<=l0/2, no hand-built donor/path; identical full reduced specification to C1 (1432671), C3, C4 (1432672); removes legacy C2 reduced config caveat; no V4.2/V1.1 features.",
        "walltime": "168:00:00",
        "walltime_hours": 168,
        "memory_gb": 64,
    }
    built = stageb.build_one(pspec)
    od = ROOT / "models/pandey_kumar_mode1/336_autonomous_driver_v1" / out_dir

    diffs = {
        "case2_final_vs_case2_old_reduced": diff_paths(cfg, c2_src),
        "case2_final_vs_case1_reduced": diff_paths(cfg, c1),
        "case2_final_vs_case4_reduced": diff_paths(cfg, c4),
        "case2_final_vs_case3_reduced": diff_paths(cfg, c3),
    }

    budget_target, budget_review = 14000, 16000
    budget_status = "PASS_TARGET" if audit["nphys"] <= budget_target else ("REVIEW_GT_REVIEW_THRESHOLD" if audit["nphys"] > budget_review else "ABOVE_TARGET_BELOW_REVIEW_THRESHOLD")

    summary = {
        "schema": "C2_REDUCED_FRESH_FINAL_STEP0_PREVIEW_BUILD_20270101_V1",
        "date": "2027-01-01",
        "framework_version": VERSION,
        "reduced_frozen_template_path": str(red_tpl_path.relative_to(ROOT)).replace("\\", "/"),
        "reduced_frozen_template_sha256": red_sha,
        "job": {
            "case_id": "case2",
            "job_name": job_name,
            "contract_id": contract_id,
            "run_dir": run_dir,
            "out_dir": out_dir,
            "config_path": str(dst.relative_to(ROOT)).replace("\\", "/"),
            "config_sha256": sha(dst),
            "base_deck": base_rel,
            "base_deck_sha256": sha(ROOT / base_rel),
            "manifest_path": str((od / manifest_name).relative_to(ROOT)).replace("\\", "/"),
            "manifest_name": manifest_name,
            "manifest_sha256": built["manifest_sha256"],
            "pbs_name": pbs_name,
            "pbs_sha256": built["pbs_sha256"],
            "bundle_name": bundle_name,
            "bundle_sha256": built["bundle_sha256"],
            "command_sha256": built["command_sha256"],
            "notif_sha256": built["notif_sha256"],
            "step0": {
                "initial_coarse_elems": audit["base_nphys"],
                "initial_coarse_nodes": audit["base_nodes"],
                "step0_refined_elems": audit["nphys"],
                "step0_refined_nodes": audit["nodes"],
                "q4": len(quads),
                "t3": len(tris),
                "disc_elems": audit["disc_elems"],
                "disc_max_h_over_l0": audit["disc_max_h_sqrt_area_over_l0"],
                "annulus_elems": audit["annulus_elems"],
                "annulus_max_h_over_l0": audit["annulus_max_h_sqrt_area_over_l0"],
                "hole_checks": audit["hole_checks"],
                "budget_reporting_only": {"target": budget_target, "review_threshold": budget_review, "step0_elems": audit["nphys"], "status": budget_status},
                "audit_path": str(audit_path.relative_to(ROOT)).replace("\\", "/"),
                "audit_sha256": sha(audit_path),
            },
            "images": imgs,
        },
        "shared_reduced_blocks_identical_to_C1_C3_C4": {
            "reduced_refinement": cfg["cycle"]["refinement"]["reduced_refinement"] == c1["cycle"]["refinement"]["reduced_refinement"] == c4["cycle"]["refinement"]["reduced_refinement"] == c3["cycle"]["refinement"]["reduced_refinement"],
            "final_stage_band": cfg["cycle"]["refinement"]["final_stage_band"] == c1["cycle"]["refinement"]["final_stage_band"] == c4["cycle"]["refinement"]["final_stage_band"] == c3["cycle"]["refinement"]["final_stage_band"],
            "multi_hotspot": cfg["cycle"]["refinement"]["multi_hotspot"] == c1["cycle"]["refinement"]["multi_hotspot"] == c4["cycle"]["refinement"]["multi_hotspot"] == c3["cycle"]["refinement"]["multi_hotspot"],
            "coverage_guard": cfg["coverage_guard"] == c1["coverage_guard"] == c4["coverage_guard"] == c3["coverage_guard"],
            "documented_snap_accept": cfg["cycle"]["documented_snap_accept"] == c1["cycle"]["documented_snap_accept"] == c4["cycle"]["documented_snap_accept"] == c3["cycle"]["documented_snap_accept"],
            "max_halvings": cfg["cycle"]["max_halvings"] == c1["cycle"]["max_halvings"] == c4["cycle"]["max_halvings"] == c3["cycle"]["max_halvings"],
            "adaptive_advance_enabled": cfg["cycle"]["adaptive_advance"]["enabled"],
        },
    }
    build_json = HERE / "C2_REDUCED_FRESH_FINAL_STEP0_PREVIEW_BUILD_20270101.json"
    build_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    diff_json = HERE / "C2_REDUCED_FRESH_FINAL_CONFIG_DIFF_20270101.json"
    diff_json.write_text(json.dumps({
        "schema": "C2_REDUCED_FRESH_FINAL_CONFIG_DIFF_V1",
        "date": "2027-01-01",
        "reduced_frozen_template_sha256": red_sha,
        "shared_blocks_identical_to_C1_C3_C4": summary["shared_reduced_blocks_identical_to_C1_C3_C4"],
        "diffs": diffs,
    }, indent=2) + "\n", encoding="utf-8", newline="\n")

    print("SHARED_IDENTICAL:", summary["shared_reduced_blocks_identical_to_C1_C3_C4"])
    print("C2_FINAL CONFIG:", summary["job"]["config_sha256"])
    print("STEP0:", audit["base_nphys"], "->", audit["nphys"], "q4", len(quads), "t3", len(tris), "disc", audit["disc_elems"], "ann", audit["annulus_elems"], "budget", budget_status)
    print("MANIFEST:", built["manifest_sha256"], "PBS:", built["pbs_sha256"], "BUNDLE:", built["bundle_sha256"])
    print("IMAGES:", imgs)
    print("DIFF_COUNTS:", {k: len(v) for k, v in diffs.items()})
    print("BUILD_JSON_SHA:", sha(build_json), "DIFF_JSON_SHA:", sha(diff_json))


if __name__ == "__main__":
    main()
