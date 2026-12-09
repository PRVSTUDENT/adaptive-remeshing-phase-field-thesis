#!/usr/bin/env python3
"""
generate_all_visualizations.py (Closes RELEASE-G07, G08, G09, G11, G12)
======================================================================
Chronological frame-manifest-driven visualization & MP4 generator for
Case_1, Case_2, Case_3, and Case_4 (Seven Holes).
Returns explicit status: COMPLETE | PARTIAL_REFERENCE_AVAILABILITY | FAILED.
"""
import argparse
import json
import os
import sys

VIS_DIR = os.path.dirname(os.path.abspath(__file__))
REL_ROOT = os.path.abspath(os.path.join(VIS_DIR, ".."))
if VIS_DIR not in sys.path:
    sys.path.insert(0, VIS_DIR)

from extract_results import load_case_reference_bundle
from generate_animation import build_animation_from_ordered_frames
from generate_comparison_plots import plot_cost_bar, plot_element_count_evolution, plot_load_displacement
from generate_damage_contours import plot_damage_from_npz, plot_damage_polygons
from generate_energy_balance import plot_energy_csv
from generate_mesh_images import load_cycle_json_mesh_and_damage, plot_mesh_h_over_l0, plot_mesh_polygons

CASE_MAP = {
    "Case_1": ("reference_results/Case_1", "config/case1_mode1.json"),
    "Case_2": ("reference_results/Case_2", "config/case2_off_axis_hole.json"),
    "Case_3": ("reference_results/Case_3", "config/case3_notch_holes.json"),
    "Case_4": ("reference_results/Case_4_Seven_Holes", "config/case4_seven_holes.json"),
}


def resolve_source_file(source_dir, relative_path):
    if not isinstance(relative_path, str) or os.path.isabs(relative_path):
        raise ValueError("Frame path must be relative to the selected source")
    root = os.path.realpath(source_dir)
    target = os.path.realpath(os.path.join(root, relative_path))
    if os.path.commonpath([root, target]) != root or not os.path.isfile(target):
        raise ValueError("Missing or out-of-source frame file: %s" % relative_path)
    return target


def run_for_case(case_id, source, results_dir, output_dir, dpi, fps, normalize_energy, mesh_overlay, skip_video):
    ref_rel, cfg_rel = CASE_MAP[case_id]
    cfg = json.load(open(os.path.join(REL_ROOT, cfg_rel), "r", encoding="utf-8"))
    src_dir = os.path.join(REL_ROOT, ref_rel) if source == "reference" else os.path.abspath(results_dir)
    if not os.path.isdir(src_dir):
        raise FileNotFoundError(f"Results directory not found for {case_id}: {src_dir}")
    out_case = os.path.join(os.path.abspath(output_dir), case_id)
    os.makedirs(out_case, exist_ok=True)

    l0 = float(cfg["material"]["l0_mm"])
    bundle = load_case_reference_bundle(src_dir)
    generated = []
    videos = []
    energy_audits = []
    missing = list(bundle["missing"])

    # 1. Cost chart
    if bundle["cost"]:
        p = plot_cost_bar(bundle["cost"], os.path.join(out_case, f"{case_id}_computational_cost.png"), f"{case_id}: Computational Cost Comparison", dpi=dpi)
        if p:
            generated.append(p)
    else:
        missing.append("computational_cost JSON missing")

    # 2. Energy balance charts (every packaged energy CSV)
    for ef in bundle["energy_files"]:
        stem = os.path.splitext(ef["file"])[0]
        p, esum = plot_energy_csv(ef["rows"], os.path.join(out_case, f"{case_id}_energy_{stem}.png"), f"{case_id}: {stem}", dpi=dpi, normalize=normalize_energy)
        if p:
            generated.append(p)
        energy_audits.append({"file": ef["file"], **esum})

    # Recorded order is preserved, including snap-back in a RIKS analysis.
    for curve in bundle["load_displacement_files"]:
        stem = os.path.splitext(curve["file"])[0]
        generated.append(plot_load_displacement(curve["rows"], os.path.join(out_case, f"{case_id}_load_displacement_{stem}.png"), f"{case_id}: {stem}", dpi=dpi))

    # 3. Chronological frame-manifest rendering (ordered strictly by integer cycle, step, increment!)
    fm = bundle["frame_manifest"]
    if fm and fm.get("frames"):
        if fm.get("case_id") != case_id:
            raise ValueError("Frame manifest benchmark identity mismatch")
        frames = sorted(fm["frames"], key=lambda r: (int(r.get("cycle", 0)), int(r.get("step", 0)), int(r.get("increment", 0))))
        mesh_frames, dmg_frames, cyc_stats = [], [], []
        for fr in frames:
            kind = fr["kind"]
            cid_lbl = f"cycle_{int(fr['cycle']):03d}_step_{int(fr.get('step', 0)):03d}_inc_{int(fr.get('increment', 0)):04d}"
            if kind == "cycle_json":
                jp = resolve_source_file(src_dir, fr["path"])
                nodes, elems, d_map, obj = load_cycle_json_mesh_and_damage(jp)
                cyc_stats.append({"cycle": int(fr["cycle"]), "n_elems": len(elems)})
                pm = plot_mesh_polygons(nodes, elems, l0, os.path.join(out_case, "mesh_frames", f"{case_id}_mesh_{cid_lbl}.png"),
                                        f"{case_id} Cycle {fr['cycle']} Mesh", dpi=dpi)
                pd = plot_damage_polygons(nodes, elems, d_map, os.path.join(out_case, "damage_frames", f"{case_id}_damage_{cid_lbl}.png"),
                                          f"{case_id} Cycle {fr['cycle']} Damage", dpi=dpi, mesh_overlay=mesh_overlay)
                mesh_frames.append(pm); dmg_frames.append(pd)
                generated.extend([pm, pd])
            elif kind == "inp_npz_state":
                ip = resolve_source_file(src_dir, fr["inp_path"])
                npzp = resolve_source_file(src_dir, fr["npz_path"])
                fk = fr["field_key"]
                pm = plot_mesh_h_over_l0(ip, l0, os.path.join(out_case, "mesh_frames", f"{case_id}_mesh_{cid_lbl}_{fk}.png"),
                                         f"{case_id} {fr.get('label', fk)} Mesh", dpi=dpi)
                pd = plot_damage_from_npz(ip, npzp, fk, os.path.join(out_case, "damage_frames", f"{case_id}_damage_{cid_lbl}_{fk}.png"),
                                          f"{case_id} {fr.get('label', fk)}", dpi=dpi, mesh_overlay=mesh_overlay)
                mesh_frames.append(pm); dmg_frames.append(pd)
                generated.extend([pm, pd])
            elif kind == "historical_png_frame":
                hp = resolve_source_file(src_dir, fr["path"])
                if not os.path.isfile(hp):
                    raise FileNotFoundError(hp)
                dmg_frames.append(hp)
            else:
                raise ValueError("Unsupported frame kind: %s" % kind)
        if not mesh_frames:
            missing.append("No mesh frames available")
        if not dmg_frames:
            missing.append("No damage frames available")
        if not skip_video and (len(mesh_frames) < 2 or len(dmg_frames) < 2):
            missing.append("At least two mesh and damage frames are required for animations")
        if cyc_stats:
            pe = plot_element_count_evolution(cyc_stats, os.path.join(out_case, f"{case_id}_element_count_evolution.png"), f"{case_id}: Adaptive Element Count Evolution", dpi=dpi)
            if pe:
                generated.append(pe)
        if not skip_video:
            if len(mesh_frames) >= 2:
                vm = build_animation_from_ordered_frames(mesh_frames, os.path.join(out_case, f"{case_id}_adaptive_mesh_evolution.mp4"), fps=fps)
                videos.append(vm)
            if len(dmg_frames) >= 2:
                vd = build_animation_from_ordered_frames(dmg_frames, os.path.join(out_case, f"{case_id}_phase_field_damage_evolution.mp4"), fps=fps)
                videos.append(vd)
    else:
        missing.append("No chronological frame_manifest frames available")

    case_status = "COMPLETE" if not missing else ("PARTIAL_REFERENCE_AVAILABILITY" if source == "reference" else "PARTIAL_WORKDIR_AVAILABILITY")
    summary = {
        "case_id": case_id,
        "source_kind": source,
        "status": case_status,
        "source": src_dir,
        "generated_png_count": len(generated),
        "generated_videos": videos,
        "energy_audits": energy_audits,
        "missing_or_limitations": missing,
    }
    with open(os.path.join(out_case, "visualization_manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    return summary


def main():
    ap = argparse.ArgumentParser(description="Automated chronological visualization & MP4 generator for Adaptive_Remeshing_PFF")
    ap.add_argument("--benchmark", required=True, choices=["Case_1", "Case_2", "Case_3", "Case_4", "all"])
    ap.add_argument("--source", default="reference", choices=["reference", "workdir"])
    ap.add_argument("--results-dir", default=None)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--dpi", type=int, default=160)
    ap.add_argument("--fps", type=int, default=2)
    ap.add_argument("--normalize-energy", action="store_true")
    ap.add_argument("--no-mesh-overlay", action="store_true")
    ap.add_argument("--skip-video", action="store_true")
    ap.add_argument("--strict-complete", action="store_true", help="Exit non-zero if any benchmark reports PARTIAL_REFERENCE_AVAILABILITY")
    args = ap.parse_args()

    if args.source == "workdir" and (not args.results_dir or args.benchmark == "all"):
        ap.error("--source workdir requires --results-dir and a single --benchmark")
    targets = ["Case_1", "Case_2", "Case_3", "Case_4"] if args.benchmark == "all" else [args.benchmark]
    results = []
    for cid in targets:
        results.append(run_for_case(cid, args.source, args.results_dir, args.output_dir, args.dpi, args.fps, args.normalize_energy, not args.no_mesh_overlay, args.skip_video))
    overall = "COMPLETE" if all(r["status"] == "COMPLETE" for r in results) else ("PARTIAL_REFERENCE_AVAILABILITY" if args.source == "reference" else "PARTIAL_WORKDIR_AVAILABILITY")
    print(json.dumps({"overall_status": overall, "benchmarks_processed": len(results), "results": results}, indent=2))
    if args.strict_complete and overall != "COMPLETE":
        return 10
    return 0


if __name__ == "__main__":
    sys.exit(main())
