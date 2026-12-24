#!/usr/bin/env python3
"""Render separate mesh-only/damage-only frames for C2 R14 accepted cycles 1-23 (fresh snapshots c1-21, R14 snapshots c22-23)."""
import json, hashlib
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Circle
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"
EV_F=HERE/"autonomous_driver_v1_evidence/case2_real_v21disc4l0_fresh"; EV_R=HERE/"autonomous_driver_v1_evidence/case2_real_v21disc4l0_r14"; HIST=EV_R/"full_history.json"
OUTDIR=HERE/"separate_frames_20261223/C2_R14_all_cycles"; MANIFEST=HERE/"C2_V21DISC4L0_R14_all_cycles_separate_frames_20261224.json"
HOLES=[(0.65,0.65,0.1)]
def sha(p):
 h=hashlib.sha256(); h.update(p.read_bytes()); return h.hexdigest().upper()
def main():
 OUTDIR.mkdir(parents=True,exist_ok=True)
 rows=json.loads(HIST.read_text())["rows"]
 acc=[r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted") is True]; acc.sort(key=lambda r:int(r["cycle"]))
 assert [int(r["cycle"]) for r in acc]==list(range(1,24)), [r["cycle"] for r in acc]
 recs=[]
 for r in acc:
  cyc=int(r["cycle"]); att=str(r["attempt_id"]); base=EV_F if cyc<=21 else EV_R; sp=base/"attempts"/att/"mesh_damage_snapshot.json"
  s=json.loads(sp.read_text()); assert int(s.get("cycle",-1))==cyc,(cyc,att,s.get("cycle"))
  nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; dn={int(x[0]):float(x[1]) for x in s["d_node"]}
  polys=[]; dv=[]
  for q in s["quads"]:
   ids=[int(x) for x in q[1:]]; polys.append([nodes[i] for i in ids]); dv.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
  for t in s["tris"]:
   ids=[int(x) for x in t[1:]]; polys.append([nodes[i] for i in ids]); dv.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
  tip=s.get("tip_xy_mm") or [None,None]; label=f"C2 R14 cycle {cyc:02d} ({att}, {r.get('status')})"
  fig,ax=plt.subplots(figsize=(7.2,7.2),dpi=150); ax.add_collection(PolyCollection(polys,facecolors="white",edgecolors="#1f1f1f",linewidths=0.14,antialiased=True))
  for hx,hy,hr in HOLES: ax.add_patch(Circle((hx,hy),hr,facecolor="white",edgecolor="none",zorder=4))
  ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([]); ax.set_title(f"{label} — mesh-only ({len(polys)} elems)",fontsize=9.5)
  fig.tight_layout(); mp=OUTDIR/f"C2_R14_cycle{cyc:02d}_mesh_only.png"; fig.savefig(mp,bbox_inches="tight",facecolor="white"); plt.close(fig)
  fig,ax=plt.subplots(figsize=(7.2,7.2),dpi=150); pc=PolyCollection(polys,array=np.asarray(dv,dtype=float),cmap="viridis",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc)
  for hx,hy,hr in HOLES: ax.add_patch(Circle((hx,hy),hr,facecolor="white",edgecolor="none",zorder=4))
  if tip[0] is not None: ax.plot(float(tip[0]),float(tip[1]),marker="*",color="#ff2d2d",markersize=12,zorder=6)
  ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([]); ax.set_title(f"{label} — damage-only (no mesh edges)",fontsize=9.5); fig.colorbar(pc,ax=ax,fraction=0.046,pad=0.03,label="damage d")
  fig.tight_layout(); dp=OUTDIR/f"C2_R14_cycle{cyc:02d}_damage_only.png"; fig.savefig(dp,bbox_inches="tight",facecolor="white"); plt.close(fig)
  recs.append({"cycle":cyc,"attempt_id":att,"status":r.get("status"),"rf2_end_kN":r.get("rf2_end_kN"),"rf2_pct_of_peak":r.get("rf2_pct_of_peak"),"rf2_hold_end_jump_pct":r.get("rf2_hold_end_jump_pct"),"d_healing_count":r.get("d_healing_count"),"h_healing_count":r.get("h_healing_count"),"elems":r.get("elems"),"u2_end_mm":r.get("u2_end_mm"),"d_max":round(float(max(dv)),4),"snapshot_path":str(sp.relative_to(ROOT)).replace("\\","/"),"snapshot_sha256":sha(sp),"mesh_only_path":str(mp.relative_to(ROOT)).replace("\\","/"),"mesh_only_sha256":sha(mp),"damage_only_path":str(dp.relative_to(ROOT)).replace("\\","/"),"damage_only_sha256":sha(dp)})
  print(f"rendered C2 R14 cycle {cyc}/23 {att} elems={r.get('elems')} dmax={max(dv):.3f}",flush=True)
 manifest={"schema":"C2_V21DISC4L0_R14_ALL_CYCLES_SEPARATE_FRAMES_V1","case_id":"case2","job_id":"1431417.mmaster02","job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14","status":"COMPLETED_SEVERANCE","cycles":[int(r["cycle"]) for r in acc],"cycles_count":len(acc),"files_count":len(acc)*2,"holes_mm":HOLES,"cycles_1_21_provenance":"fresh run 1431333 snapshots (identical accepted history through cycle21)","cycles_22_23_provenance":"C2 R14 1431417 snapshots (cycle22 final-stage band not triggered tip .780<.85; cycle23 triggered tip .8875>=.85 rect [0.85,1.0,0.61786,0.665656], h<=l0/2)","script":str(Path(__file__).resolve().relative_to(ROOT)).replace("\\","/"),"script_sha256":sha(Path(__file__).resolve()),"frames":recs}
 MANIFEST.write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf-8")
 print(json.dumps({"manifest":str(MANIFEST),"cycles":len(acc),"files":len(acc)*2}))
if __name__=="__main__": main()
