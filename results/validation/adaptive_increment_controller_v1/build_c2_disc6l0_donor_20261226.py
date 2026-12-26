#!/usr/bin/env python3
"""Build Case 2 coarse-global + framework-generated R=6*l0 notch disc + thin hole annulus donor."""
from __future__ import annotations
import copy, hashlib, json, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
sys.path.insert(0,str(REPO)); sys.path.insert(0,str(HERE)); sys.path.insert(0,str(REPO/"results/validation/cross_benchmark_resolution_v2"))
import build_disc_donor_meshes_20261222 as bd
PKG=REPO/"models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
OUT=HERE/"C2_V21DISC6L0_DONOR_PREVIEW_20261226.json"
SPEC={
 "case":"case2","l0":0.0075,"gc":0.0027,
 "base":PKG/"P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp",
 "out_dir":PKG/"P1_case2_disc6l0_donor_v21",
 "deck":"PK_C2_DISC6L0_D0.inp","job":"PK_C2_DISC6L0_D0",
 "notch_xy":(0.5,0.5),"plate":(0.0,1.0,0.0,1.0),
 "slit_y":0.5,"slit_a0":0.5,"slit_thickness":0.0,
 "holes":[(0.65,0.65,0.10)],"annulus_holes":[(0.65,0.65,0.10)],"rp":(0.5,1.0),
 "load_target":0.004800,"quality_repair":True,
 "disc_basis":"geometric notch tip (0.5,0.5); zero-gap slit root; R=6*l0 notch disc + thin hole annulus",
 "disc_radius_l0":6.0,
}
def sha(p:Path)->str: return hashlib.sha256(p.read_bytes()).hexdigest().upper()
audit,nodes,quads,tris=bd.refine_step0(SPEC)
out_deck=SPEC["out_dir"]/SPEC["deck"]
res={"schema":"C2_V21DISC6L0_DONOR_PREVIEW_V1","date":"2026-12-26","case_id":"case2",
 "disc_radius_l0":6.0,"disc_radius_mm":6.0*0.0075,"disc_center_xy_mm":[0.5,0.5],
 "hole_annulus":"thin annulus r+0.5*l0 at hole (0.65,0.65,0.10)",
 "donor_deck":str(out_deck.relative_to(REPO)).replace("\\","/"),"donor_sha256":sha(out_deck),
 "base_deck":audit["base_deck"],"base_sha256":audit["base_sha256"],
 "nphys":audit["nphys"],"nodes":audit["nodes"],"q4":audit["q4"],"t3":audit["t3"],
 "disc_elems":audit["disc_elems"],"annulus_elems":audit["annulus_elems"],
 "disc_h_sqrt_area_over_l0_max":audit["disc_h_sqrt_area_over_l0_max"],"annulus_h_over_l0_max":audit["annulus_h_over_l0_max"],
 "passes":audit["passes"],"hole_checks":audit["hole_checks"],"remesh_routine":audit["remesh_routine"],
 "passes_ok":bool(audit.get("passes"))}
OUT.write_text(json.dumps(res,indent=2)+"\n",encoding="utf-8")
print(json.dumps({k:res[k] for k in ("donor_deck","donor_sha256","nphys","nodes","q4","t3","disc_elems","annulus_elems","disc_h_sqrt_area_over_l0_max","annulus_h_over_l0_max","hole_checks")},indent=2))
