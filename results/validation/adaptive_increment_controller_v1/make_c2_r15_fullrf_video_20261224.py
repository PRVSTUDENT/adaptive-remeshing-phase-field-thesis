#!/usr/bin/env python3
"""Build C2 R15 NONSEVERED 3-column video: donor inc0-311 + accepted cycles1-22; cycle23 all 4 attempts failed."""
import argparse, gzip, hashlib, json, subprocess, tempfile
from pathlib import Path
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"
EV=HERE/"autonomous_driver_v1_evidence/case2_real_v21disc4l0_r15"; HIST=EV/"full_history.json"
FRAMES_MANIFEST=HERE/"C2_V21DISC4L0_R15_all_cycles_separate_frames_20261224.json"
GZ=HERE/"C2_fresh_donor_coarse_odb_extract_20261223.json.gz"
OUT_MP4=HERE/"C2_V21DISC4L0_R15_fullRF_donor_cycles1_22_NONSEVERED_RFu_mesh_damage_20261224.mp4"
OUT_MANIFEST=HERE/"C2_V21DISC4L0_R15_fullRF_donor_cycles1_22_NONSEVERED_RFu_mesh_damage_20261224.json"
OUT_SCRIPT=Path(__file__).resolve(); CUTOFF_INC=311
def sha(p):
 h=hashlib.sha256()
 with open(p,"rb") as fh:
  for c in iter(lambda: fh.read(1<<20),b""): h.update(c)
 return h.hexdigest()
def load_donor():
 d=json.load(gzip.open(GZ,"rt")); frames=d["steps"][0]["frames"]; pts=[]
 for f in frames:
  inc=int(f["increment"])
  if inc>CUTOFF_INC: continue
  pts.append((inc,float(f["rp_u"]["999999"][1]),float(f["rp_rf"]["999999"][1])))
 assert pts[0][0]==0 and abs(pts[0][1])<1e-15 and abs(pts[0][2])<1e-15
 assert pts[-1][0]==CUTOFF_INC
 return pts
def load_snap(path):
 s=json.loads(Path(path).read_text()); nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; dn={int(r[0]):float(r[1]) for r in s["d_node"]}
 polys=[]; dv=[]; segs=[]
 for q in s["quads"]:
  ids=[int(x) for x in q[1:]]; polys.append([nodes[i] for i in ids]); dv.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
  segs.extend([[nodes[ids[k]],nodes[ids[(k+1)%len(ids)]]] for k in range(len(ids))])
 for t in s["tris"]:
  ids=[int(x) for x in t[1:]]; polys.append([nodes[i] for i in ids]); dv.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
  segs.extend([[nodes[ids[k]],nodes[ids[(k+1)%len(ids)]]] for k in range(len(ids))])
 return s,polys,np.asarray(dv,dtype=float),segs
def main():
 ap=argparse.ArgumentParser(); ap.add_argument("--fps",type=int,default=2); args=ap.parse_args()
 rows=json.loads(HIST.read_text())["rows"]; coarse=[r for r in rows if r.get("kind")=="COARSE_DONOR"][0]
 fm=json.loads(FRAMES_MANIFEST.read_text()); frames=fm["frames"]
 acc=[r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted") is True]; acc.sort(key=lambda r:int(r["cycle"]))
 assert [int(r["cycle"]) for r in acc]==list(range(1,23))==[int(f["cycle"]) for f in frames]
 peak=float(acc[-1]["peak_rf2_kN"]); thr=peak*0.05; donor=load_donor(); du=[p[1] for p in donor]; dr=[p[2] for p in donor]
 assert abs(du[-1]-float(coarse["u2_end_mm"]))<5e-9 and abs(dr[-1]-float(coarse["rf2_end_kN"]))<5e-4
 us=[float(r["u2_end_mm"]) for r in acc]; rfs=[float(r["rf2_end_kN"]) for r in acc]
 xhi=max(du+us)+0.0001; yhi=max(max(dr+rfs),peak)*1.08
 fdir=Path(tempfile.mkdtemp(prefix="c2_r15_fullrf_frames_")); paths=[]; recs=[]
 for idx,(r,fr) in enumerate(zip(acc,frames)):
  cyc=int(r["cycle"]); att=str(r["attempt_id"]); assert int(fr["cycle"])==cyc and str(fr["attempt_id"])==att
  sp=ROOT/fr["snapshot_path"]; s,polys,dv,segs=load_snap(sp); assert int(s.get("cycle",-1))==cyc
  rf=float(r["rf2_end_kN"]); pct=float(r["rf2_pct_of_peak"]); hold=float(r.get("rf2_hold_end_jump_pct") or 0.0); elems=int(r["elems"]); u2=float(r["u2_end_mm"]); tip=s.get("tip_xy_mm") or [None,None]
  fig=Figure(figsize=(18,6.2),dpi=110,facecolor="white"); canvas=FigureCanvasAgg(fig)
  gs=fig.add_gridspec(1,3,wspace=0.10,left=0.05,right=0.955,bottom=0.10,top=0.86); ax_rf=fig.add_subplot(gs[0,0]); ax_mesh=fig.add_subplot(gs[0,1]); ax_dmg=fig.add_subplot(gs[0,2])
  ax_rf.plot(du,dr,color="#d97706",linewidth=1.5,label=f"donor inc 0-{CUTOFF_INC}",zorder=2); ax_rf.plot([du[-1]],[dr[-1]],marker="D",color="#d97706",markersize=4.5,zorder=3)
  ax_rf.plot(us,rfs,color="#c8c8c8",linewidth=1.0,zorder=1); ax_rf.plot(us[:idx+1],rfs[:idx+1],color="#1f4e9c",linewidth=1.6,marker="o",markersize=2.8,zorder=3); ax_rf.plot([u2],[rf],marker="o",color="#d62728",markersize=8,zorder=5)
  ax_rf.axhline(peak,color="#999999",linestyle=":",linewidth=0.8); ax_rf.axhline(thr,color="#d62728",linestyle="--",linewidth=0.8,alpha=0.7)
  ax_rf.set_xlim(0.0,xhi); ax_rf.set_ylim(0.0,yhi); ax_rf.set_xlabel("u2 (mm)",fontsize=9); ax_rf.set_ylabel("RF2 (kN)",fontsize=9); ax_rf.set_title(f"RF2-u2 from (0,0): donor inc 0-{CUTOFF_INC} + cycles 1-22",fontsize=10)
  ax_rf.grid(True,linestyle=":",linewidth=0.4,alpha=0.5); ax_rf.tick_params(labelsize=8); ax_rf.legend(loc="lower right",fontsize=7.5,framealpha=0.9)
  ax_rf.text(0.03,0.97,f"cycle {cyc}\nRF2 = {rf:.6f} kN\n{pct:.3f}% peak\nhold {hold:+.3f}%",transform=ax_rf.transAxes,va="top",ha="left",fontsize=8.5,bbox=dict(boxstyle="round,pad=0.25",fc="white",ec="#cccccc",alpha=0.95))
  ax_mesh.add_collection(LineCollection(segs,colors="#222222",linewidths=0.16,alpha=0.9)); ax_mesh.set_xlim(0,1); ax_mesh.set_ylim(0,1); ax_mesh.set_aspect("equal"); ax_mesh.set_title(f"Cycle {cyc:02d} mesh-only ({elems} elems)",fontsize=10); ax_mesh.set_xticks([0,0.5,1]); ax_mesh.set_yticks([0,0.5,1]); ax_mesh.tick_params(labelsize=7)
  pc=PolyCollection(polys,array=dv,cmap="viridis",norm=Normalize(0.0,1.0),edgecolors="none",linewidths=0.0,antialiased=False); ax_dmg.add_collection(pc)
  if tip[0] is not None: ax_dmg.plot(float(tip[0]),float(tip[1]),marker="*",color="#ff2d2d",markersize=11,zorder=6)
  ax_dmg.set_xlim(0,1); ax_dmg.set_ylim(0,1); ax_dmg.set_aspect("equal"); ax_dmg.set_title(f"Cycle {cyc:02d} damage-only contour (no mesh edges)",fontsize=10); ax_dmg.set_xticks([0,0.5,1]); ax_dmg.set_yticks([0,0.5,1]); ax_dmg.tick_params(labelsize=7)
  cb=fig.colorbar(pc,ax=ax_dmg,fraction=0.046,pad=0.02); cb.set_label("damage d",fontsize=8); cb.ax.tick_params(labelsize=7)
  st=str(r.get("status"))+(" [SNAP EXCEPTION]" if "SNAP" in str(r.get("status")) else "")
  fig.suptitle(f"Case 2 R15 — cycle {cyc}/22 ({att}, {st}) | donor 0-{CUTOFF_INC} -> peak {peak:.8f} kN | {pct:.4f}% peak | NOT SEVERED (c23 solver failed)",fontsize=10,y=0.965)
  out=fdir/f"frame_{cyc:02d}.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(out); paths.append(out)
  recs.append({"cycle":cyc,"attempt_id":att,"status":r.get("status"),"rf2_end_kN":rf,"rf2_pct_of_peak":pct,"rf2_hold_end_jump_pct":hold,"u2_end_mm":u2,"elems":elems,"snapshot_path":str(sp.relative_to(ROOT)).replace("\\","/"),"snapshot_sha256":sha(sp)})
  print(f"frame {cyc}/22 {att} elems={elems} dmax={float(dv.max()):.3f} rf={rf:.8f} pct={pct:.4f}",flush=True)
 ff=subprocess.run(["ffmpeg","-y","-framerate",str(args.fps),"-i",str(fdir/"frame_%02d.png"),"-c:v","libx264","-pix_fmt","yuv420p","-crf","20","-preset","medium","-movflags","+faststart",str(OUT_MP4)],capture_output=True,text=True)
 if ff.returncode!=0: print(ff.stderr[-4000:]); raise SystemExit(ff.returncode)
 manifest={"schema":"C2_V21DISC4L0_R15_FULLRF_DONOR_CYCLES1_22_NONSEVERED_VIDEO_MANIFEST_V1","case_id":"case2","job_id":"1431424.mmaster02","job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R15","status":"STOPPED_PHYSICAL_SNAP_EVENT","termination_reason":"GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW","severed":False,"pbs_state":"F","pbs_exit_status":0,"resources_used_walltime":"00:31:53","accepted_cycles":22,"failed_cycle":23,"failed_attempts":["cycle23_att01_h0_r2","cycle23_att02_h1_r2","cycle23_att03_h2_r2","cycle23_att04_h3_r2"],"cycles":[1,22],"fps":args.fps,"frames":len(paths),"mp4_path":str(OUT_MP4.relative_to(ROOT)).replace("\\","/"),"mp4_sha256":sha(OUT_MP4),"mp4_bytes":OUT_MP4.stat().st_size,"script":str(OUT_SCRIPT.relative_to(ROOT)).replace("\\","/"),"script_sha256":sha(OUT_SCRIPT),"peak_rf2_kN":peak,"severance_threshold_kN":thr,"terminal_accepted_rf2_kN":float(acc[-1]["rf2_end_kN"]),"terminal_accepted_pct_of_peak":float(acc[-1]["rf2_pct_of_peak"]),"d_healing_count":0,"h_healing_count":0,"donor_curve":{"source_gz":str(GZ.relative_to(ROOT)).replace("\\","/"),"source_gz_sha256":sha(GZ),"cutoff_inc":CUTOFF_INC,"increments_plotted":len(donor),"start_point":[0.0,0.0],"endpoint_u2_mm":du[-1],"endpoint_rf2_kN":dr[-1],"matched_history_coarse_u2_mm":float(coarse["u2_end_mm"]),"matched_history_coarse_rf2_kN":float(coarse["rf2_end_kN"])},"columns":["RF2-u2 from (0,0) donor inc 0-311 + cycles 1-22","mesh-only snapshot","damage-only contour no mesh edges"],"note":"NONSEVERED run: cycle22 accepted documented snap RF2 0.18203183 kN=33.5802% peak; cycle23 attempts h0-h3 all SOLVER_FAILED NONZERO_EXIT; STOPPED_PHYSICAL_SNAP_EVENT. This video is NOT a severance video.","source_snapshots":recs}
 OUT_MANIFEST.write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf-8")
 print(json.dumps({"mp4":str(OUT_MP4),"bytes":OUT_MP4.stat().st_size,"sha256":manifest["mp4_sha256"],"frames":len(paths),"donor_pts":len(donor)}))
if __name__=="__main__": main()
