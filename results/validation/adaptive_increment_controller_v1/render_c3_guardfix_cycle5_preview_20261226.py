#!/usr/bin/env python3
"""Render authentic corrected cycle-5 pre-solve previews from live attempt cycle05_att05_h3_r2."""
from __future__ import annotations
import hashlib, json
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
EV=ROOT/"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v21disc6l0_peakb_guardfix/attempts/cycle05_att06_h3_r2"
OUT=ROOT/"results/validation/adaptive_increment_controller_v1/c3_peakb_guardfix_cycle05_preview_20261226"
OUT.mkdir(parents=True,exist_ok=True)
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
def main():
 s=json.loads((EV/"mesh_damage_snapshot.json").read_text(encoding="utf-8"))
 pm=json.loads((EV/"prepare_meta.json").read_text(encoding="utf-8"))
 assert s["attempt_id"]=="cycle05_att06_h3_r2" and int(s["cycle"])==5 and s["phase"]=="post_solve"
 assert int(pm["coverage_enlarge_level"])==2 and int(pm["halving_level"])==3
 assert abs(float(pm["advance_mm"])-0.0015625)<1e-12
 cg=pm["refinement"]["coverage_guard_enlargement"]
 assert cg["enabled"] and cg["level"]==2 and abs(cg["effective_eval_radius_l0"]-12.0)<1e-12
 nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}
 dmap={int(r[0]):float(r[1]) for r in s.get("d_elem",[])}
 polys,dvals,edges=[],[],set()
 q,t=s["quads"],s["tris"]
 for e in q:
  eid=int(e[0]); ids=[int(x) for x in e[1:]]
  polys.append([nodes[i] for i in ids]); dvals.append(dmap.get(eid,0.0))
  for k in range(len(ids)):
   a,b=ids[k],ids[(k+1)%len(ids)]; edges.add((a,b) if a<b else (b,a))
 for e in t:
  eid=int(e[0]); ids=[int(x) for x in e[1:]]
  polys.append([nodes[i] for i in ids]); dvals.append(dmap.get(eid,0.0))
  for k in range(len(ids)):
   a,b=ids[k],ids[(k+1)%len(ids)]; edges.add((a,b) if a<b else (b,a))
 assert len(polys)==16252,(len(polys),len(q),len(t))
 segs=[[nodes[a],nodes[b]] for a,b in edges]
 dvals=np.asarray(dvals,dtype=float)
 sub1=("Case 3 Variant B · guard-corrected cycle 5 ACCEPTED (attempt 6, enlarge level 2) · halving level 3 · "
       "advance 0.0015625 mm unchanged · RF2 4.2156976 kN")
 sub2=("16,252 elements (11,216 Q4 + 5,036 T3) · eval/refine radius 12*l0 = "
       f"{cg['effective_eval_radius_mm']:.2f} mm · h_max {pm['refinement']['donor_h_guard']['after']['h_max_mm']:.6f} "
       "<= l0/2 = 0.1425 mm · 3/3 holes untouched · guard PASSED")
 paths={}
 for kind in ("mesh_only","damage_only"):
  fig=Figure(figsize=(19.2,10.8),dpi=100,facecolor="white")
  canvas=FigureCanvasAgg(fig)
  fig.text(0.5,0.955,"Case 3 Variant B — guard-corrected cycle 5 accepted state",ha="center",va="center",fontsize=24,fontweight="bold")
  fig.text(0.5,0.912,sub1,ha="center",va="center",fontsize=12.5,color="#333333")
  fig.text(0.5,0.878,sub2,ha="center",va="center",fontsize=12.5,color="#333333")
  ax=fig.add_axes([0.30,0.135,0.32,0.635])
  ax.set_xlim(0.0,65.0); ax.set_ylim(0.0,120.0); ax.set_aspect("equal",adjustable="box")
  ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12)
  ax.set_xticks([0,32.5,65]); ax.set_yticks([0,60,120]); ax.tick_params(labelsize=10)
  for sp in ax.spines.values(): sp.set_linewidth(1.0); sp.set_color("#111111")
  if kind=="mesh_only":
   ax.add_collection(LineCollection(segs,colors="#2b2b2b",linewidths=0.20,antialiased=False))
   ax.set_title("Corrected cycle 5 adaptive mesh — mesh only",fontsize=17,pad=10)
   outp=OUT/"C3_PEAKB_FIX_cycle05_enlarge2_mesh_only.png"
  else:
   pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0.0,1.0),edgecolors="none",linewidths=0.0,antialiased=False)
   ax.add_collection(pc)
   ax.set_title("Corrected cycle 5 phase-field damage — damage only",fontsize=17,pad=10)
   cax=fig.add_axes([0.66,0.145,0.015,0.66]); cb=fig.colorbar(pc,cax=cax)
   cb.set_ticks([0.0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d",fontsize=12)
   outp=OUT/"C3_PEAKB_FIX_cycle05_enlarge2_damage_only.png"
  canvas.draw(); arr=np.asarray(canvas.buffer_rgba())[:,:,:3]
  assert arr.shape==(1080,1920,3)
  Image.fromarray(arr).save(outp); paths[kind]=outp
 meta={
  "schema":"C3_PEAKB_GUARDFIX_CYCLE05_PREVIEW_V1","date":"2026-12-26",
  "source_attempt_id":"cycle05_att06_h3_r2","job_id":"1431555.mmaster02",
  "attempt_index":6,"cycle":5,"coverage_enlarge_level":2,"halving_level":3,
  "accepted":True,"status":"ACCEPTED","rf2_end_kN":4.2156976,"u2_end_mm":0.06981845,
  "peak_rf2_kN":4.7555836,"rf2_pct_of_peak":88.6473,"healing":{"d":0,"h":0},
  "post_solve_coverage_guard":{"passed":True,"damage_outside_refined_all_nodes":0,"tip_ahead_4l0_coarse_elems":0,
                               "tip_to_coarse_refined_boundary_l0":5.763807260100279,"n_elems":16252},
  "correction_attempt_history":[
    {"attempt_id":"cycle05_att04_h3_r2","halving_level":3,"coverage_enlarge_level":0,"elems":12806,"rf2_kN":4.2180716,"outcome":"REJECTED_COVERAGE_GUARD: coarse-ahead-only 2 elems max h 0.172644 mm; triggered enlargement retry with advance unchanged"},
    {"attempt_id":"cycle05_att05_h3_r2","coverage_enlarge_level":1,"effective_radius_l0":8.0,"elems":12835,"outcome":"REJECTED_COVERAGE_GUARD: still 2 coarse elements ahead at (17.263751,69.825502) h=0.172644 mm and (17.235119,69.673689) h=0.172059 mm; 8*l0=2.28 mm radius missed them (~2.73 mm from donor tip)"},
    {"attempt_id":"cycle05_att06_h3_r2","coverage_enlarge_level":2,"effective_radius_l0":12.0,"elems":16252,"outcome":"ACCEPTED; guard passed 0 outside-refined nodes, 0 coarse-ahead elements, tip-boundary 5.764*l0, RF2 4.2156976 kN, healing 0/0; cycle 6 started"}
  ],
  "advance_mm":float(pm["advance_mm"]),"u2_hold_mm":float(pm["u2_hold_mm"]),"u2_target_mm":float(pm["u2_target_mm"]),
  "coverage_guard_enlargement":cg,
  "donor_h_guard_after":pm["refinement"]["donor_h_guard"]["after"],
  "mesh":{"nodes":len(nodes),"elems":len(polys),"q4":len(q),"t3":len(t),"hanging_ties":pm["receiver"].get("hanging_ties"),
          "hole_checks":pm.get("hole_checks")},
  "damage":{"d_min":float(np.min(dvals)),"d_max":float(np.max(dvals)),"tip_xy_mm":pm["refinement"].get("tip_xy_mm")},
  "source_snapshot":{"path":str((EV/"mesh_damage_snapshot.json").relative_to(ROOT)).replace("\\","/"),"sha256":sha(EV/"mesh_damage_snapshot.json")},
  "source_prepare_meta":{"path":str((EV/"prepare_meta.json").relative_to(ROOT)).replace("\\","/"),"sha256":sha(EV/"prepare_meta.json")},
  "previews":{k:{"path":str(v.relative_to(ROOT)).replace("\\","/"),"sha256":sha(v)} for k,v in paths.items()},
  "note":"Authentic post_solve accepted cycle-5 snapshot captured 08:25 local from running job 1431555; gate ACCEPTED at 07:25:43Z UTC; cycle 6 started."
 }
 (OUT/"C3_PEAKB_GUARDFIX_CYCLE05_PREVIEW_20261226.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf-8")
 print(json.dumps(meta,indent=2))
if __name__=="__main__": main()
