#!/usr/bin/env python3
"""Build NON-EQUIVALENT Case3 SURROGATE (owner surrogate directive HND-119/120).

6.5x12 mm geometry (all notch/holes/pins coords /10), l0=0.057 mm (orig/5),
h<=l0/2=0.0285, Gc=0.000456 kN/mm (orig/5), displacement/advance /10,
same V1.1 pre-solve headroom enlargement version. Label non-equivalent;
never thesis Case3.
"""
import copy, hashlib, json, math, re, sys
from pathlib import Path
ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HERE = ROOT / "results/validation/adaptive_increment_controller_v1"
CFG = HERE / "autonomous_driver_configs"
sys.path.insert(0, str(HERE))
import autonomous_driver_v1 as core
import build_autodrv_stageb_packages as stageb
import fresh_start_step0 as fresh_step0

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()

def scale_deck_nodes(src_deck: Path, dst_deck: Path, scale: float = 0.1):
    lines = Path(src_deck).read_text(encoding="utf-8", errors="ignore").splitlines()
    out = []
    in_nodes = False
    node_lines = 0
    for line in lines:
        s = line.strip()
        if s.startswith("*"):
            up = s.upper()
            if up.startswith("*NODE") and not up.startswith("*NODE OUTPUT") and not up.startswith("*NODE PRINT"):
                in_nodes = True
                out.append(line)
                continue
            in_nodes = False
            out.append(line)
            continue
        if in_nodes and s and not s.startswith("**"):
            p = [x.strip() for x in s.split(",")]
            if len(p) >= 3:
                try:
                    nid = int(p[0]); x = float(p[1]) * scale; y = float(p[2]) * scale
                    out.append(f"{nid}, {x:.10e}, {y:.10e}" + ("," + ",".join(p[3:]) if len(p) > 3 else ""))
                    node_lines += 1
                    continue
                except ValueError:
                    pass
        out.append(line)
    header = ("** SURROGATE NON-EQUIVALENT CASE3 SCALED COARSE DONOR (geometry /10: 6.5x12 mm; l0=0.057; "
              "Gc/5=0.000456; displacement/advance /10; label NON-THESIS-SURROGATE)\n")
    dst_deck.parent.mkdir(parents=True, exist_ok=True)
    dst_deck.write_text(header + "\n".join(out) + "\n", encoding="utf-8", newline="\n")
    return {"source_deck": str(src_deck), "scaled_deck": str(dst_deck), "node_lines_scaled": node_lines,
            "coordinate_scale": float(scale), "scaled_deck_sha256": sha(dst_deck)}

def main():
    base = json.loads((CFG / "case3_consolidated_v2_d030_reduced_fresh_r1.json").read_text(encoding="utf-8"))
    v11 = json.loads((CFG / "case2_reduced_v1_1_stop_accept_r5_resume_c17.json").read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    l0_orig = float(base["l0_mm"]); l0_new = 0.057; l0_ratio = l0_new / l0_orig
    gscale = 0.1; gc_orig = float(base["material"]["gc_kn_mm"]); gc_new = 0.000456
    adv_orig = float(base["cycle"]["u2_advance_mm"]); adv_new = round(adv_orig * 0.1, 12)
    inc_orig = float(base["cycle"]["step2_max_u2_increment_mm"]); inc_new = round(inc_orig * 0.1, 12)
    cfg["title"] = "NON-EQUIVALENT CASE3 SURROGATE V1.1 HEADROOM R1 (6.5x12 mm geometry /10, l0=0.057, h<=0.0285, Gc=0.000456 /5, advance/10; NOT THESIS CASE3)"
    cfg["status"] = "CONFIGURED_NON_EQUIVALENT_CASE3_SURROGATE_V1_1_HEADROOM_R1"
    cfg["variant"] = "CASE3_SURROGATE_NON_EQUIVALENT_V1_1_HEADROOM_R1"
    cfg["l0_mm"] = l0_new
    cfg["framework_version"] = "NON_EQUIVALENT_CASE3_SURROGATE_V1_1_HEADROOM_R1"
    cfg["material"]["gc_kn_mm"] = gc_new
    cfg["material"]["provenance"] = (base["material"].get("provenance", "")
        + " | SURROGATE NON-EQUIVALENT: Gc scaled original/5 = 0.000456 kN/mm; E=210 GPa, nu=0.30, k_res=1e-7 unchanged as declared in scaling table.")
    geom = cfg["geometry"]
    pb = [float(x) for x in geom["plate_bounds"]]
    geom["plate_bounds"] = [pb[0], pb[1] * gscale, pb[2], pb[3] * gscale]
    geom["slit_y"] = float(geom["slit_y"]) * gscale
    geom["slit_a0"] = float(geom["slit_a0"]) * gscale
    geom["slit_thickness_mm"] = float(geom["slit_thickness_mm"]) * gscale
    geom["notch_root_x_mm"] = float(geom["notch_root_x_mm"]) * gscale
    geom["hole_radius_check_tol_mm"] = 1.5e-6
    geom["rp_coords_mm"] = [float(x) * gscale for x in geom["rp_coords_mm"]]
    for v in geom.get("voids") or []:
        v["x"] = float(v["x"]) * gscale; v["y"] = float(v["y"]) * gscale; v["r"] = float(v["r"]) * gscale
    if isinstance(geom.get("bc_collar"), dict):
        geom["bc_collar"]["radius_mm"] = float(geom["bc_collar"].get("radius_mm", 0.0)) * gscale
    # scaled coarse deck
    src_deck = ROOT / cfg["coarse_donor"]["deck_rel"]
    sur_deck_dir = ROOT / "models/pandey_kumar_mode1/336_autonomous_driver_v1/P3_case3_surrogate_non_equivalent_6p5x12_donor/coarse"
    scaled_deck = sur_deck_dir / "PK_C3_SURROGATE_6P5X12_NON_EQUIVALENT_DONOR.inp"
    deck_info = scale_deck_nodes(src_deck, scaled_deck, gscale)
    deck_rel = str(scaled_deck.relative_to(ROOT)).replace("\\", "/")
    cfg["coarse_donor"]["deck_rel"] = deck_rel
    cfg["coarse_donor"]["campaign_id"] = "AUTONOMOUS_DRIVER_V1_CASE3_SURROGATE_NON_EQUIVALENT"
    cfg["coarse_donor"]["job_base"] = "AUTOC3_SURROGATE_NON_EQUIVALENT_STEP0"
    fs0 = cfg["coarse_donor"]["fresh_start_step0"]
    fs0["initial_coarse_deck_rel"] = deck_rel
    fs0["disc_center_xy_mm"] = [float(x) * gscale for x in fs0["disc_center_xy_mm"]]
    fs0["rp_coords_mm"] = [float(x) * gscale for x in fs0["rp_coords_mm"]]
    for v in fs0.get("annulus_holes") or []:
        v["x"] = float(v["x"]) * gscale; v["y"] = float(v["y"]) * gscale; v["r"] = float(v["r"]) * gscale
    fs0["h_over_l0_limit"] = 0.5
    fs0["load_target_u2_mm"] = 0.0048
    fs0["policy"] = ("SURROGATE NON-EQUIVALENT fresh-start Step-0: scaled geometry /10, l0=0.057, R=6*l0 disc + thin r+0.5*l0 annulus around 3 scaled holes; "
                     "h<=l0/2=0.0285; label NON-THESIS-SURROGATE; no hand-built donor/predefined path.")
    cyc = cfg["cycle"]
    cyc["u2_advance_mm"] = adv_new
    cyc["step2_max_u2_increment_mm"] = inc_new
    cyc["step2_ramp"] = "linear_hold"
    cyc["stop_and_accept"] = copy.deepcopy(v11["cycle"]["stop_and_accept"])
    cyc["stop_and_accept"]["notes"] = (
        v11["cycle"]["stop_and_accept"].get("notes", "")
        + " | SURROGATE NON-EQUIVALENT: same V1.1 pre-solve headroom audit/enlargement version; linear_hold; label NON-THESIS-SURROGATE; physical displacement/advance /10; l0=0.057, h<=0.0285; no blind trigger suppression.")
    if cyc.get("late_stage"):
        cyc["late_stage"]["u2_advance_mm"] = round(float(cyc["late_stage"].get("u2_advance_mm", 0.003125)) * 0.1, 12)
    cfg["coverage_guard"]["graded_safety"] = copy.deepcopy(v11["coverage_guard"]["graded_safety"])
    cfg["coverage_guard"]["graded_safety"]["notes"] = "SURROGATE NON-EQUIVALENT REDUCED V1.1 graded safety: reject ONLY d>=0.50 in coarse h>l0/2 OR d>=0.30 in h>l0; h limits l0=0.057/l0/2=0.0285; healing0/force gate/documented snap retained."
    cfg["coverage_guard"]["tip_boundary_exemption_tol_mm"] = 1e-6
    rg = cfg["cycle"]["refinement"]["red_green"]
    rg["min_elem_area_mm2"] = round(0.015 * l0_ratio * l0_ratio, 9)
    cor = rg["corridor"]
    cor["corridor_x_min_mm"] = 0.0; cor["corridor_x_max_mm"] = geom["plate_bounds"][1]
    cor["corridor_y_min_mm"] = 0.0; cor["corridor_y_max_mm"] = geom["plate_bounds"][3]
    cor["hole_clearance_mm"] = round(0.5 * l0_ratio, 9)
    cor["tip_ahead_mm"] = round(3.42 * l0_ratio, 9)
    cor["wake_back_mm"] = round(0.5 * l0_ratio, 9)
    cor["half_height_mm"] = round(3.0 * l0_ratio, 9)
    cor["notes"] = (cor.get("notes", "") + " | SURROGATE NON-EQUIVALENT: plate bounds /10 6.5x12; l0-based physical corridor offsets scaled by l0 ratio 0.2; label NON-THESIS-SURROGATE.")
    rr = cfg["cycle"]["refinement"]["reduced_refinement"]
    rr["directional"] = {"ahead_l0_mult": 6.0, "lateral_l0_mult": 2.0, "behind_l0_mult": 1.0,
                         "core_h_over_l0": 0.5, "core_damage_threshold": 0.3}
    rr["notes"] = (rr.get("notes", "") + " | SURROGATE NON-EQUIVALENT: V1.1 ahead6/lat2/beh1 h<=l0/2=0.0285, ring1/ring2 same multipliers, wake coarsening OFF, separate hotspots.")
    pah = cfg.get("path_ahead_guard") or {}
    pah["max_ahead_mm"] = round(float(pah.get("max_ahead_mm", 10.26)) * l0_ratio, 9)
    pah["max_tip_jump_mm"] = round(float(pah.get("max_tip_jump_mm", 6.84)) * l0_ratio, 9)
    pah["max_tip_regression_mm"] = round(float(pah.get("max_tip_regression_mm", 0.57)) * l0_ratio, 9)
    cfg["path_ahead_guard"] = pah
    cfg["solver"]["notes"] = ("SURROGATE NON-EQUIVALENT Case3 V1.1 headroom single rank serial 64GB longq; geometry half-scales /10 6.5x12 mm; l0=0.057; "
                              "h<=0.0285; Gc=0.000456; displacement/advance /10; same V1.1 pre-solve headroom enlargement; label NON-THESIS-SURROGATE.")
    cfg["surrogate_non_equivalent"] = {
        "enabled": True,
        "label": "NON_EQUIVALENT_CASE3_SURROGATE_NOT_THESIS_CASE3",
        "scaling_table": {
            "plate_bounds_mm": {"original": [0.0, 65.0, 0.0, 120.0], "new": geom["plate_bounds"], "scale": 0.1},
            "slit_y_mm": {"original": 70.0, "new": geom["slit_y"], "scale": 0.1},
            "slit_a0_notch_root_x_mm": {"original": [10.0, 10.0], "new": [geom["slit_a0"], geom["notch_root_x_mm"]], "scale": 0.1},
            "slit_thickness_mm": {"original": 0.4, "new": geom["slit_thickness_mm"], "scale": 0.1},
            "central_hole_xy_r_mm": {"original": [36.5, 51.0, 10.0], "new": [3.65, 5.1, 1.0], "scale": 0.1},
            "lower_pin_hole_xy_r_mm": {"original": [20.0, 20.0, 5.0], "new": [2.0, 2.0, 0.5], "scale": 0.1},
            "upper_pin_hole_xy_r_mm": {"original": [20.0, 100.0, 5.0], "new": [2.0, 10.0, 0.5], "scale": 0.1},
            "rp_coords_mm": {"original": [20.0, 100.0], "new": geom["rp_coords_mm"], "scale": 0.1},
            "bc_collar_radius_mm": {"original": 2.0, "new": geom["bc_collar"]["radius_mm"], "scale": 0.1},
            "l0_mm": {"original": l0_orig, "new": l0_new, "scale": l0_ratio, "note": "l0/5 (non-equivalent mixed scaling)"},
            "h_limit_mm": {"original": 0.1425, "new": 0.0285, "note": "h<=l0/2"},
            "Gc_kn_mm": {"original": gc_orig, "new": gc_new, "scale": gc_new / gc_orig, "note": "Gc/5"},
            "E_gpa_nu_k_res": {"original": [210.0, 0.3, 1e-7], "new": [210.0, 0.3, 1e-7], "scale": 1.0},
            "u2_advance_mm": {"original": adv_orig, "new": adv_new, "scale": 0.1},
            "step2_max_u2_increment_mm": {"original": inc_orig, "new": inc_new, "scale": 0.1},
            "step1_load_target_u2_mm": {"original": 0.048, "new": 0.0048, "scale": 0.1},
            "min_elem_area_mm2": {"original": 0.015, "new": rg["min_elem_area_mm2"], "scale": l0_ratio * l0_ratio},
            "path_ahead_guard_mm": {"original": {"max_ahead": 10.26, "max_tip_jump": 6.84, "max_tip_regression": 0.57}, "new": {"max_ahead": pah["max_ahead_mm"], "max_tip_jump": pah["max_tip_jump_mm"], "max_tip_regression": pah["max_tip_regression_mm"]}, "scale": l0_ratio},
            "corridor_physical_mm": {"original": {"bounds": [0, 65, 0, 120], "hole_clearance": 0.5, "tip_ahead": 3.42, "wake_back": 0.5, "half_height": 3.0}, "new": {"bounds": [0, 6.5, 0, 12], "hole_clearance": cor["hole_clearance_mm"], "tip_ahead": cor["tip_ahead_mm"], "wake_back": cor["wake_back_mm"], "half_height": cor["half_height_mm"]}, "note": "geometry bounds /10; l0-based corridor offsets scaled l0 ratio 0.2"},
            "reduced_directional_l0_mults": {"original": [4,2,1], "new": [6,2,1], "note": "V1.1 ahead6/lat2/beh1"},
            "scaled_coarse_deck": deck_info,
            "non_equivalent_label": "NEVER_THESIS_CASE3",
        },
    }
    dst = CFG / "case3_surrogate_non_equivalent_v1_1_headroom_r1.json"
    dst.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    loaded = core.load_case_config(path=dst)
    core.validate_case_config(loaded)
    # local Step-0 mesh generation audit + images
    step0_dir = HERE / "SURROGATE_CASE3_NON_EQUIVALENT_V1_1_STEP0_PREVIEW_20270101"; step0_dir.mkdir(parents=True, exist_ok=True)
    audit, nodes, quads, tris, top, bot, pin, spec = fresh_step0.generate_step0_mesh(loaded, scaled_deck)
    (step0_dir / "SURROGATE_C3_STEP0_AUDIT.json").write_text(json.dumps(audit, indent=2, default=str) + "\n", encoding="utf-8")
    snap = {"schema": "AUTONOMOUS_DRIVER_MESH_DAMAGE_SNAPSHOT_V1", "attempt_id": "surrogate_step0", "cycle": 0,
            "attempt_index": 1, "phase": "step0", "accepted": True, "status": "STEP0", "label": "SURROGATE_STEP0",
            "case_id": "case3_surrogate_non_equivalent", "u2_mm": 0.0, "rf2_kN": 0.0, "max_d": 0.0,
            "tip_xy_mm": [1.0, 7.0], "nodes": [[int(k), float(v[0]), float(v[1])] for k, v in sorted(nodes.items())],
            "quads": [[int(k), *[int(x) for x in v]] for k, v in sorted(quads.items())],
            "tris": [[int(k), *[int(x) for x in v]] for k, v in sorted(tris.items())],
            "d_node": [[int(n), 0.0] for n in sorted(nodes)], "d_elem": [[int(e), 0.0] for e in list(quads) + list(tris)]}
    (step0_dir / "SURROGATE_C3_STEP0_snapshot.json").write_text(json.dumps(snap, separators=(",", ":")) + "\n", encoding="utf-8")
    from build_harvest_1432613_1432636_20270101 import render_pair
    imgs = render_pair(snap, loaded, step0_dir, "SURROGATE_C3_STEP0",
        "NON-EQUIVALENT CASE3 SURROGATE Step-0 (logo label NON-THESIS-SURROGATE)",
        f"6.5x12 mm geometry /10; l0=0.057; h<=0.0285; Gc=0.000456; advance/10; V1.1 headroom version",
        f"{len(quads)+len(tris):,} elems ({len(quads):,} Q4 / {len(tris):,} T3); base coarse {audit.get('base_nphys')}; no thesis Case3 claim",
        red_flag=False)
    # package
    job_name = "PK_AUTODRV_C3_SINGLEJOB_EQ_SURROGATE_NON_EQUIVALENT_HEADROOM_R1"
    out_dir = "P3_case3_surrogate_non_equivalent_6p5x12_v1_1_headroom_r1_lq64_entryq"
    bundle_name = "AUTODRV_C3_SURROGATE_NON_EQUIVALENT_V1_1_HEADROOM_R1_BUNDLE.tar.gz"
    pbs_name = f"submit_{job_name}.pbs"; manifest_name = f"M1_{job_name}_MANIFEST.json"
    run_dir = "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_surrogate_non_equivalent_v1_1_headroom_r1_lq64_entryq"
    contract_id = "AUTODRV_V1_CASE3_SURROGATE_NON_EQUIVALENT_HEADROOM_R1"
    pspec = {"case_id": "case3", "config_name": dst.name, "out_dir": out_dir,
             "bundle_name": bundle_name, "pbs_name": pbs_name, "manifest_name": manifest_name,
             "job_name": job_name, "run_dir": run_dir, "contract_id": contract_id,
             "batch_name": f"M1_{job_name}", "campaign_id": "AUTODRV_V1_1_CASE3_SURROGATE_NON_EQUIVALENT_HEADROOM_R1",
             "operation_id": "AUTODRV_V1_1_CASE3_SURROGATE_SINGLEJOB_RUN_HEADROOM_R1",
             "purpose": "NON-EQUIVALENT Case3 surrogate logic test (label NON-THESIS-SURROGATE): geometry 6.5x12 mm /10 notch/holes/pins, l0=0.057, h<=0.0285, Gc/5=0.000456, displacement/advance /10, same V1.1 pre-solve headroom/enlargement, rejection/rollback/healing/force/documented snap unchanged; not thesis Case3.",
             "walltime": "168:00:00", "walltime_hours": 168, "memory_gb": 64}
    built = stageb.build_one(pspec)
    od = ROOT / "models/pandey_kumar_mode1/336_autonomous_driver_v1" / out_dir
    # register profiles
    pf = ROOT / "scripts/hpc/preflight_package49_authorization.py"; txt = pf.read_text(encoding="utf-8")
    if f"'{contract_id}':" not in txt:
        block = (f"    '{contract_id}': {{\n"
            f"        'job': '{job_name}', 'job_kind': 'SOLVE', 'run_dir': '{run_dir}',\n"
            f"        'manifest_filename': '{manifest_name}', 'manifest_sha': '{built['manifest_sha256'].upper()}',\n"
            f"        'pbs': '{pbs_name}', 'pbs_sha': '{built['pbs_sha256'].upper()}',\n"
            f"        'bundle_filename': '{bundle_name}', 'bundle_sha': '{built['bundle_sha256'].upper()}',\n"
            f"        'config_filename': '{dst.name}',\n"
            f"        'notif_sha': '{built['notif_sha256'].upper()}', 'command_sha': '{built['command_sha256'].upper()}',\n"
            f"        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',\n"
            f"    }},\n")
        pf.write_text(txt.replace("AUTODRV_PROFILES = {\n", "AUTODRV_PROFILES = {\n" + block, 1), encoding="utf-8", newline="\n")
    guard = ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"; gtxt = guard.read_text(encoding="utf-8")
    var = "$isAutodrvC3SurrogateNonEqR1"
    if var + " =" not in gtxt:
        toks = "|".join([manifest_name.replace(".", "\\."), pbs_name.replace(".", "\\."), bundle_name.replace(".", "\\."), "job_notifications\\.sh"])
        line = f"    {var} = ($RemotePath -match '^{re.escape(run_dir)}/(?:preflight_package49_authorization\\.py|{toks})$')\n"
        anchor = "$isAutodrvC2V11STOPACCR5 = ($RemotePath"
        if anchor not in gtxt: raise RuntimeError("guard R5 anchor missing")
        gtxt = gtxt.replace(anchor, line + anchor, 1)
        cond = "$isAutodrvC2V11STOPACCR5 -or"
        if cond not in gtxt: raise RuntimeError("guard R5 OR missing")
        gtxt = gtxt.replace(cond, f"{var} -or $isAutodrvC2V11STOPACCR5 -or", 1)
        guard.write_text(gtxt, encoding="utf-8", newline="\n")
    tr = ROOT / "scripts/hpc/autonomous_driver_trust_root.py"; ttxt = tr.read_text(encoding="utf-8")
    if f'"{contract_id}": _variant_profile(' not in ttxt:
        man = json.loads((od / manifest_name).read_text(encoding="utf-8"))
        block = (f'    "{contract_id}": _variant_profile(\n'
            f'        "{contract_id}",\n        "{man["campaign_id"]}",\n        "{man["operation_id"]}",\n'
            f'        "{job_name}",\n        "{run_dir}",\n        "{pbs_name}", "{built["pbs_sha256"].upper()}",\n'
            f'        "{manifest_name}", "{built["manifest_sha256"].upper()}",\n        "{bundle_name}", "{built["bundle_sha256"].upper()}",\n'
            f'        "{dst.name}", "{built["command_sha256"].upper()}",\n        walltime_hours=168, memory_gb=64,\n    ),\n')
        tr.write_text(ttxt.replace("PROFILES = {\n", "PROFILES = {\n" + block, 1), encoding="utf-8", newline="\n")
    out = {"schema": "SURROGATE_CASE3_NON_EQUIVALENT_V1_1_HEADROOM_BUILD_20270101_V1", "date": "2027-01-01",
           "label": "NON_EQUIVALENT_CASE3_SURROGATE_NOT_THESIS_CASE3",
           "source_shas": {"autonomous_driver_v1.py": sha(HERE / "autonomous_driver_v1.py"),
                           "autonomous_driver_abaqus.py": sha(HERE / "autonomous_driver_abaqus.py"),
                           "live_odb_metrics_producer.py": sha(HERE / "live_odb_metrics_producer.py"),
                           "coarse_scaled_deck": deck_info["scaled_deck_sha256"]},
           "config_path": str(dst.relative_to(ROOT)).replace("\\", "/"), "config_sha256": sha(dst),
           "scaling_table": cfg["surrogate_non_equivalent"]["scaling_table"],
           "step0": {"audit_path": str((step0_dir / "SURROGATE_C3_STEP0_AUDIT.json").relative_to(ROOT)).replace("\\", "/"),
                     "audit_sha256": sha(step0_dir / "SURROGATE_C3_STEP0_AUDIT.json"),
                     "images": imgs, "base_coarse_elems": audit.get("base_nphys"), "step0_refined_elems": audit.get("nphys")},
           "job_name": job_name, "contract_id": contract_id, "run_dir": run_dir, "out_dir": out_dir,
           "manifest_name": manifest_name, "manifest_sha256": built["manifest_sha256"],
           "pbs_name": pbs_name, "pbs_sha256": built["pbs_sha256"],
           "bundle_name": bundle_name, "bundle_sha256": built["bundle_sha256"],
           "command_sha256": built["command_sha256"], "notif_sha256": built["notif_sha256"]}
    bp = HERE / "SURROGATE_CASE3_NON_EQUIVALENT_V1_1_HEADROOM_BUILD_20270101.json"
    bp.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8", newline="\n")
    print("SURROGATE_BUILT", job_name, "cfg=", sha(dst), "man=", built["manifest_sha256"], "pbs=", built["pbs_sha256"], "bun=", built["bundle_sha256"], "step0_elems=", audit.get("nphys"), "base=", audit.get("base_nphys"), "imgs=", len(imgs))

if __name__ == "__main__":
    main()
