#!/usr/bin/env python3
"""Prepare Case4 R2 annuli-only package and donor preview after Case1 R2 harvest."""
from __future__ import annotations
import copy,hashlib,json,sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1")
HERE=ROOT/"results/validation/adaptive_increment_controller_v1"
CFG_DIR=HERE/"autonomous_driver_configs"; sys.path.insert(0,str(HERE))
import autonomous_driver_v1 as core
import autonomous_driver_abaqus as ab
import build_autodrv_stageb_packages as stageb
OUT=HERE/"c4_r2_prep_20261226"; OUT.mkdir(parents=True,exist_ok=True)
CFG=CFG_DIR/"case4_v22.json"
def sha(p):
 h=hashlib.sha256()
 with Path(p).open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
base=json.loads((CFG_DIR/"case4_v21.json").read_text(encoding="utf-8"))
cfg=copy.deepcopy(base)
cfg["title"]="C4 V21DISC4L0_GUARDFIX_R2 fresh annuli-only rerun; R=6*l0 damage-triggered discs, fewer transfers, smaller solver increments, combined guard enlargement"
cfg["variant"]="C4_GUARD_ENLARGE_FRESH_R2_ANNULI_ONLY"
cfg["status"]="CONFIGURED_CASE4_R2_ANNULI_ONLY_R6L0"
mh=cfg["cycle"]["refinement"]["multi_hotspot"]
mh["disc_radius_l0_mult"]=6.0
mh["notes"]="Detect separated d>=0.30 mesh-connected hotspots (C4 annuli-only donor); 6*l0 damage-triggered discs + 0.5*l0 guard halo; per-hotspot path-ahead guards; h<=l0/2; no future path seeded; gradual outer rings preserved."
cfg["v22_change_note"]="26 Dec 2026 Case4 R2 clean annuli-only same-framework package queued behind Case2 R2: frozen annuli-only coarse donor unchanged, R=6*l0 damage-triggered discs (upgraded from 4*l0), fewer transfers u2_advance=2e-4 mm, Step-2 max 3e-6 mm/80 inc, combined coarse-ahead enlargement guard, hold gate 5%, healing zero, snap policy and 5% severance unchanged; fresh clean run_dir R2 after canceled 1431564."
CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
loaded=core.load_case_config(path=CFG)
assert loaded["case_id"]=="case4" and loaded["cycle"]["refinement"]["multi_hotspot"]["disc_radius_l0_mult"]==6.0
assert loaded["cycle"]["hold_gate_pct"]==5.0 and loaded["cycle"]["severance"]["rf2_fraction_of_peak"]==0.05
# donor preview from frozen annuli-only deck
donor_rel=loaded["coarse_donor"]["deck_rel"]; donor_path=ROOT/donor_rel
mesh_raw=ab._parse_mesh_for_cfg(donor_path,loaded)
nodes=mesh_raw["nodes"]; quads=mesh_raw["quads"]; tris=mesh_raw["tris"]
r=ROOT
def rel(pp): return str(Path(pp).relative_to(r)).replace("\\","/")
# render mesh-only and damage d=0 inferno previews
polys=[]; edges=set(); dvals=[]
for eid,conn in quads.items():
 polys.append([nodes[n] for n in conn]); dvals.append(0.0)
 for k in range(4):
  a,b=conn[k],conn[(k+1)%4]; edges.add((a,b) if a<b else (b,a))
for eid,conn in tris.items():
 polys.append([nodes[n] for n in conn]); dvals.append(0.0)
 for k in range(3):
  a,b=conn[k],conn[(k+1)%3]; edges.add((a,b) if a<b else (b,a))
assert len(polys)==len(quads)+len(tris)
imgpaths={}
for kind in ("mesh_only","damage_only"):
 fig=Figure(figsize=(15.5,9.2),dpi=110,facecolor="white"); canvas=FigureCanvasAgg(fig)
 fig.text(0.5,0.955,"Case 4 R=6*l0 annuli-only donor preview — same-framework R2 fresh rerun",ha="center",va="center",fontsize=20,fontweight="bold")
 fig.text(0.5,0.918,f"Frozen annuli-only coarse donor · {len(quads)+len(tris)} elems ({len(quads)} Q4 + {len(tris)} T3) · {len(nodes)} nodes · 7 holes untouched · d=0.00 virgin donor",ha="center",va="center",fontsize=11.5,color="#333333")
 fig.text(0.5,0.888,f"Donor deck: {donor_rel} · sha256 {sha(donor_path)[:16]}… · discs R=6*l0 · u2 advance 2e-4 mm · Step-2 max 3e-6 mm",ha="center",va="center",fontsize=11,color="#333333")
 ax=fig.add_axes([0.25,0.10,0.50,0.72]); ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_aspect("equal",adjustable="box")
 ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.set_xticks([0,0.5,1]); ax.set_yticks([0,0.5,1]); ax.tick_params(labelsize=10)
 if kind=="mesh_only":
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.10,antialiased=False)); ax.set_title("Annuli-only coarse donor — mesh only",fontsize=16,pad=10); outp=OUT/"C4_R2_DONOR_PREVIEW_annuli_only_mesh.png"
 else:
  pc=PolyCollection(polys,array=np.asarray(dvals,float),cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Annuli-only coarse donor — virgin damage d=0",fontsize=16,pad=10)
  cax=fig.add_axes([0.77,0.10,0.015,0.72]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d (inferno 0-1)",fontsize=12); outp=OUT/"C4_R2_DONOR_PREVIEW_annuli_only_damage_d0.png"
 canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgpaths[kind]=outp
# package
spec={"case_id":"case4","config_name":"case4_v22.json","out_dir":"P2_case4_singlejob_v21disc4l0_guardfix_r2_lq64_entryq",
 "bundle_name":"AUTODRV_C4_BUNDLE.tar.gz","pbs_name":"submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R2.pbs",
 "manifest_name":"M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R2_MANIFEST.json","job_name":"PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R2",
 "run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_guardfix_r2_entryq",
 "contract_id":"AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_GUARDFIX_R2","batch_name":"M1_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R2",
 "campaign_id":"AUTODRV_V1_CASE4_V21DISC4L0_GUARDFIX_R2","operation_id":"AUTODRV_V1_CASE4_SINGLEJOB_RUN_V21DISC4L0_GUARDFIX_R2",
 "purpose":"Case4 R2 clean annuli-only same-framework rerun with frozen annuli-only donor, R=6*l0 damage-triggered discs, u2 advance 2e-4 mm, Step-2 max 3e-6 mm/80 inc, combined coarse-ahead enlargement guard; queued behind Case2 R2 1431575 after donor preview, duplicate check and datacheck.",
 "walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
built=stageb.build_one(spec)
preview={"schema":"C4_R2_DONOR_PREVIEW_V1","date":"2026-12-26","donor_deck":donor_rel,"donor_sha256":sha(donor_path),"annuli_only":True,"elems":len(quads)+len(tris),"q4":len(quads),"t3":len(tris),"nodes":len(nodes),"damage":"virgin d=0.00","disc_radius_l0_mult":6.0,"u2_advance_mm":loaded["cycle"]["u2_advance_mm"],"step2_max_u2_increment_mm":loaded["cycle"]["step2_max_u2_increment_mm"],
 "images":{"mesh_only":rel(imgpaths["mesh_only"]),"damage_only":rel(imgpaths["damage_only"])}}
(OUT/"C4_R2_DONOR_PREVIEW_20261226.json").write_text(json.dumps(preview,indent=2)+"\n",encoding="utf-8")
out={"schema":"C4_GUARDFIX_R2_PACKAGE_BUILD_V1","date":"2026-12-26","status":"BUILT_DONOR_PREVIEW_READY_VERIFY_PENDING","job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
 "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v22.json","config_sha256":sha(CFG),
 "manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],
 "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
 "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
 "donor_preview":rel(OUT/"C4_R2_DONOR_PREVIEW_20261226.json"),"donor_preview_images":preview["images"],
 "disc_radius_l0_mult":6.0,"u2_advance_mm":loaded["cycle"]["u2_advance_mm"],"step2_max_u2_increment_mm":loaded["cycle"]["step2_max_u2_increment_mm"]}
(OUT/"C4_R2_PACKAGE_BUILD_20261226.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
print(json.dumps(out,indent=2))
