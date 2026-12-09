#!/usr/bin/env python3
"""
generate_all_visualizations.py
==============================
Single-command automated visualization generator for Case_1, Case_2, Case_3, and Case_4 (Seven Holes).
Supports offline generation from packaged reference_results without Abaqus!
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
from generate_comparison_plots import plot_cost_bar
from generate_energy_balance import plot_energy_csv
from generate_mesh_images import plot_mesh_h_over_l0
from generate_damage_contours import plot_damage_from_npz

CASE_MAP = {
    "Case_1": ("reference_results/Case_1", "config/case1_mode1.json"),
    "Case_2": ("reference_results/Case_2", "config/case2_off_axis_hole.json"),
    "Case_3": ("reference_results/Case_3", "config/case3_notch_holes.json"),
    "Case_4": ("reference_results/Case_4_Seven_Holes", "config/case4_seven_holes.json"),
}


def run_for_case(case_id, source, results_dir, output_dir, dpi, normalize_energy, mesh_overlay):
    ref_rel, cfg_rel = CASE_MAP[case_id]
    cfg = json.load(open(os.path.join(REL_ROOT, cfg_rel), "r", encoding="utf-8"))
    src_dir = os.path.join(REL_ROOT, ref_rel) if source == "reference" else os.path.abspath(results_dir)
    if not os.path.isdir(src_dir):
        raise FileNotFoundError(f"Results directory not found for {case_id}: {src_dir}")
    out_case = os.path.join(os.path.abspath(output_dir), case_id)
    os.makedirs(out_case, exist_ok=True)

    bundle = load_case_reference_bundle(src_dir)
    generated = []
    notes = list(bundle["missing"])

    if bundle["cost"]:
        p = plot_cost_bar(bundle["cost"], os.path.join(out_case, f"{case_id}_computational_cost.png"), f"{case_id}: Computational Cost Comparison", dpi=dpi)
        if p:
            generated.append(p)
    else:
        notes.append(f"{case_id}: no cost JSON found")

    if bundle["energy"] and bundle["energy"]["rows"]:
        p = plot_energy_csv(bundle["energy"]["rows"], os.path.join(out_case, f"{case_id}_energy_balance.png"), f"{case_id}: Energy Balance", dpi=dpi, normalize=normalize_energy)
        if p:
            generated.append(p)
    else:
        notes.append(f"{case_id}: energy CSV unavailable in source directory (explicitly preserved as missing)")

    # Generate initial mesh plot if an .inp is packaged in initial_mesh/ or input_files/
    l0 = float(cfg["material"]["l0_mm"])
    inp_found = None
    for sub in ("initial_mesh", "input_files"):
        sd = os.path.join(src_dir, sub)
        if os.path.isdir(sd):
            inps = sorted(f for f in os.listdir(sd) if f.lower().endswith(".inp"))
            if inps:
                inp_found = os.path.join(sd, inps[0])
                break
    if inp_found:
        p = plot_mesh_h_over_l0(inp_found, l0, os.path.join(out_case, f"{case_id}_initial_mesh_h_over_l0.png"), f"{case_id}: Packaged Mesh", dpi=dpi)
        generated.append(p)
        if bundle["fields_npz"] and os.path.isfile(bundle["fields_npz"]):
            import numpy as np
            z = np.load(bundle["fields_npz"])
            for fk in ("d_hold", "d_term"):
                if fk in z.files:
                    pd = plot_damage_from_npz(inp_found, bundle["fields_npz"], fk, os.path.join(out_case, f"{case_id}_damage_{fk}.png"), f"{case_id}: {fk}", dpi=dpi, mesh_overlay=mesh_overlay)
                    generated.append(pd)

    summary = {"case_id": case_id, "source": src_dir, "generated_files": generated, "missing_or_notes": notes}
    with open(os.path.join(out_case, "visualization_manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    return summary


def main():
    ap = argparse.ArgumentParser(description="Automated visualization generator for Adaptive_Remeshing_PFF")
    ap.add_argument("--benchmark", required=True, choices=["Case_1", "Case_2", "Case_3", "Case_4", "all"])
    ap.add_argument("--source", default="reference", choices=["reference", "workdir"])
    ap.add_argument("--results-dir", default=None)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--dpi", type=int, default=200)
    ap.add_argument("--normalize-energy", action="store_true")
    ap.add_argument("--no-mesh-overlay", action="store_true")
    args = ap.parse_args()

    targets = ["Case_1", "Case_2", "Case_3", "Case_4"] if args.benchmark == "all" else [args.benchmark]
    report = []
    for cid in targets:
        report.append(run_for_case(cid, args.source, args.results_dir, args.output_dir, args.dpi, args.normalize_energy, not args.no_mesh_overlay))
    print(json.dumps({"status": "OK", "benchmarks_processed": len(report), "results": report}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
