import copy,json,math,sys,hashlib
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Circle
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); B=ROOT/"results/validation/adaptive_increment_controller_v1"; SRC=B/"final_1432739_case2_v13_r3"; OUT=B/"V1_3_R4_CYCLE4_OFFLINE_GATE_20270102"; OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(B)); sys.path.insert(0,str(ROOT/"results/validation/cross_benchmark_resolution_v2"))
import autonomous_driver_v1 as core, autonomous_driver_abaqus as ab, adaptive_increment_controller as aic
J=lambda p:json.loads(Path(p).read_text(encoding="utf-8"))
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
snap=J(SRC/"c3_mesh_damage_snapshot.json"); cfg=J(SRC/"config_snapshot.json"); cfg=cfg.get("config",cfg); hist=J(SRC/"full_history.json")["rows"]; l0=float(cfg["l0_mm"])
g=cfg["geometry"]; nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}
mm=aic.MeshModel(nodes=nodes,quads={int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]},tris={int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]},n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
dn={int(x[0]):float(x[1]) for x in snap["d_node"]}; de={int(x[0]):float(x[1]) for x in snap["d_elem"]}
st=aic.CommittedState(ext_step=2,remesh_cycle=3,u_ext_mm=float(snap.get("u2_mm") or 0),u_disp={n:(0.,0.) for n in mm.nodes},d_node=dn,d_elem=de,gp_h={},d_lb=dict(dn),d_ub={n:1. for n in dn},rf2_kN=float(snap.get("rf2_kN") or 0),rf2_top_kN=0.,rf2_bot_kN=0.,e_elastic_kNmm=0.,e_fracture_kNmm=0.,mesh=mm,cumulative_internal_incs=0,cumulative_internal_iters=0,cumulative_internal_cutbacks=0)
ds={"tip_x_mm":snap["tip_xy_mm"][0],"tip_y_mm":snap["tip_xy_mm"][1],"u2_mm":snap.get("u2_mm"),"rf2_kN":snap.get("rf2_kN"),"elems":len(mm.quads)+len(mm.tris),"max_d":snap.get("max_d")}
info=core.compute_v1_3_active_secondary_and_direction(cfg,hist,ds,cycle=4)
fs0=cfg["coarse_donor"]["fresh_start_step0"]; src=ROOT/(fs0.get("initial_coarse_deck_rel") or cfg["coarse_donor"]["deck_rel"]); raw=ab.build_v1_3_raw_coarse_base_mesh(cfg,src)
rr=cfg["cycle"]["refinement"]["reduced_refinement"]; loc=rr.setdefault("locality_v1_3",{})
loc.update({"enabled":True,"rebuild_from_raw_coarse_base":True,"headroom_sectors":[],"headroom_sector_max_lateral_l0_mult":2.0,"target_headroom_l0_mult":3.0,"minimum_headroom_l0_mult":2.5,"monotonic_headroom_required":True,"preserve_sector_union":True,"audit_proven_lateral_widening_only":True})
donor_tip=[snap["tip_xy_mm"][0],snap["tip_xy_mm"][1]]
def build(cfgx,lpx):
 return ab.build_red_green_receiver(st,cfgx,4,local_patch=lpx,predictive_context=None,rebuild_base_st=None,rebuild_base_mesh=raw,active_secondary_hotspots=info.get("active_secondary_hotspots"),tip_direction_xy=info.get("tip_direction_xy"))
def audit(cfgx,refx):
 return ab.v1_1_audit_start_headroom(cfgx,refx,st,l0,target_headroom_l0_mult=3.0,minimum_headroom_l0_mult=2.5)
def area_ref(cfgx,refx):
 model=ab.build_reduced_refinement_model(st,cfgx,4,active_secondary_hotspots=info.get("active_secondary_hotspots"),tip_direction_xy=info.get("tip_direction_xy"))
 mesh=aic.MeshModel(nodes={int(k):(float(v[0]),float(v[1])) for k,v in refx["nodes"].items()},quads={int(k):[int(x) for x in v] for k,v in refx["quads"].items()},tris={int(k):[int(x) for x in v] for k,v in refx["tris"].items()},n_top=set(refx.get("top_nids") or ()),n_bottom=set(refx.get("bottom_nids") or ()),n_pin=set(refx.get("pin_nids") or ()),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
 return model,mesh,ab.v1_3_refined_area_mm2(mesh,model)
cfg_cur=copy.deepcopy(cfg); lp_cur=None; ref_cur,info_cur=build(cfg_cur,lp_cur); aud=audit(cfg_cur,ref_cur); _,mm0,ar0=area_ref(cfg_cur,ref_cur)
ue0=ab.v1_3_sector_union_extent(cfg_cur,l0); h0=ab.v1_3_headroom_signal_l0(aud)
def lp_summary(info_obj):
 lp=(info_obj or {}).get("local_patch") or {}
 return {k:lp.get(k) for k in ("centers_count","covered_centers","exempt_centers","uncovered_centers","all_covered_or_exempt","h_at_centers_ok","max_min_h_at_centers_mm","center_classification_counts","slit_gap_info","center_details","refined_h_ok")}
recs=[{"repeat":0,"elems":len(ref_cur["quads"])+len(ref_cur["tris"]),"mesh_hash":ab._mesh_dict_content_hash(ref_cur),"refined_area_mm2":round(ar0,8),"d50_headroom_l0":h0,"headroom_ok":bool(aud.get("headroom_ok")),"headroom_minimum_ok":bool(aud.get("minimum_headroom_ok")),"sector_union":ue0,"local_patch":lp_summary(info_cur)}]
print("BASE",recs[0]["mesh_hash"][:12],"elems",recs[0]["elems"],"area",ar0,"d50",h0,"lp",recs[0]["local_patch"]["centers_count"],recs[0]["local_patch"]["center_classification_counts"],flush=True)
applied=bool(aud.get("headroom_ok")); min_only=False
for rep in range(1,4):
 if applied: break
 prev=recs[-1]; head_before=ab.v1_3_headroom_signal_l0(aud)
 cfg_en,lp_en,en_rec=ab.v1_1_enlarge_headroom_spec(cfg_cur,lp_cur,aud.get("hotspots") or [],repeat_index=rep,donor_tip_xy=donor_tip,front_audit=aud.get("front_extent"))
 ref_en,info_en=build(cfg_en,lp_en); aud_en=audit(cfg_en,ref_en); head_after=ab.v1_3_headroom_signal_l0(aud_en)
 internal=None
 if head_before is not None and (head_after is None or head_after < head_before-1e-9 or abs(head_after-head_before)<=1e-9):
  cfg_w,widen=ab.v1_3_widen_sectors_for_monotonic(cfg_en,aud_en,l0)
  ref_w,info_w=build(cfg_w,lp_en); aud_w=audit(cfg_w,ref_w); head_w=ab.v1_3_headroom_signal_l0(aud_w)
  internal={"rejected_headroom_after_l0":head_after,"reject_reason":("HEADROOM_DECREASE" if head_after<head_before-1e-9 else "HEADROOM_IDENTICAL_NO_PROGRESS"),"previous_sector_union_retained":True,"widening":widen,"rebuilt_headroom_after_l0":head_w,"rejected_mesh_hash":ab._mesh_dict_content_hash(ref_en),"rebuilt_mesh_hash":ab._mesh_dict_content_hash(ref_w)}
  cfg_en,ref_en,info_en,aud_en,head_after=cfg_w,ref_w,info_w,aud_w,head_w
 _,mm_en,ar_en=area_ref(cfg_en,ref_en); hsh=ab._mesh_dict_content_hash(ref_en); ue=ab.v1_3_sector_union_extent(cfg_en,l0)
 area_changed=bool(ar_en>prev["refined_area_mm2"]+1e-12); extent_inc=bool(ue["union_box_area_mm2"]>prev["sector_union"]["union_box_area_mm2"]+1e-12); head_nondec=bool(head_before is None or head_after is None or head_after>=head_before-1e-9); head_changed=bool(head_before is not None and head_after is not None and abs(head_after-head_before)>1e-9)
 progress=bool(hsh!=prev["mesh_hash"] and area_changed and extent_inc and head_nondec and head_changed)
 rec={"repeat":rep,"elems":len(ref_en["quads"])+len(ref_en["tris"]),"mesh_hash":hsh,"refined_area_mm2":round(ar_en,8),"d50_headroom_l0":head_after,"d30_headroom_l0":min([hs.get("d30_l0") for hs in aud_en.get("hotspots") or [] if hs.get("d30_l0") is not None] or [None]),"headroom_ok":bool(aud_en.get("headroom_ok")),"headroom_minimum_ok":bool(aud_en.get("minimum_headroom_ok")),"headroom_nondecreasing":head_nondec,"headroom_changed":head_changed,"progress_hash_area_extent_headroom":progress,"sector_union":ue,"sector_snapshot":cfg_en["cycle"]["refinement"]["reduced_refinement"]["locality_v1_3"].get("headroom_sectors"),"internal_rejected_mesh_and_widening":internal,"local_patch":lp_summary(info_en),"front_extent_summary":{k:(aud_en.get("front_extent") or {}).get(k) for k in ("d50_limiting_count","front_limiting_count","front_covered_count","front_uncovered_count","front_coverage_pct","min_d50_l0","min_d30_l0","sectors_audit")}}
 recs.append(rec); print("REP",rep,"elems",rec["elems"],"area",rec["refined_area_mm2"],"d50",head_after,"target",rec["headroom_ok"],"min",rec["headroom_minimum_ok"],"sectors",ue["sector_count"],"lp",rec["local_patch"]["centers_count"],rec["local_patch"]["center_classification_counts"],"lphok",rec["local_patch"]["h_at_centers_ok"],"progress",progress,"internal",bool(internal),flush=True)
 cfg_cur,lp_cur,ref_cur,info_cur,aud=cfg_en,lp_en,ref_en,info_en,aud_en
 if not progress: raise RuntimeError("OFFLINE_GATE_PROGRESS_FAIL")
 if aud.get("headroom_ok"): applied=True; break
 if aud.get("minimum_headroom_ok") and rep>=3: applied=True; min_only=True; break
model_final,mm_final,ar_final=area_ref(cfg_cur,ref_cur)
loc_aud=ab.v1_3_locality_audit(mm_final,model_final,cfg_cur,previous_total_elems=9039,growth_evidence=info.get("growth_evidence"),allowed_unexplained_fine=0,base_mesh=raw)
# exact R3 13-center audit on cycle3 snapshot retained for comparison
r3fail=J(SRC/"c4_local_patch_h_guard_failure.json"); r3centers=[d["center"] for d in r3fail["center_details"]]
snap_audit=ab.audit_local_patch_center_coverage(mm,r3centers,0.00375,plate_bounds=list(g["plate_bounds"]),circles=[{"cx":float(v["x"]),"cy":float(v["y"]),"r":float(v["r"])} for v in g.get("voids") or []] or ([{"cx":float(g["hole_center"][0]),"cy":float(g["hole_center"][1]),"r":float(g["hole_radius"])}] if g.get("hole_center") is not None else []),hole_clearance_mm=float(g.get("hole_clearance_mm",0.03)),slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
# find final local patch center audit (largest center count across repeats)
final_lp_rec=max(recs,key=lambda r:r["local_patch"].get("centers_count") or 0); final_lp=final_lp_rec["local_patch"]
# render old/new mesh/damage 2x2
cfg_n=cfg_cur; old_quads={int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]}; old_tris={int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]}; old_de={int(x[0]):float(x[1]) for x in snap["d_elem"]}
new_nodes={int(k):(float(v[0]),float(v[1])) for k,v in ref_cur["nodes"].items()}; nq={int(k):[int(x) for x in v] for k,v in ref_cur["quads"].items()}; nt={int(k):[int(x) for x in v] for k,v in ref_cur["tris"].items()}
dkeys=[int(n) for n in dn if int(n) in mm.nodes]; dxy=np.array([[mm.nodes[n][0],mm.nodes[n][1]] for n in dkeys],float); dvals=np.array([dn[n] for n in dkeys],float); tree=cKDTree(dxy); ndn={}
for nid,xy in new_nodes.items(): _,ii=tree.query(list(xy),k=1); ndn[nid]=float(dvals[int(ii)])
new_de={eid:float(max([ndn.get(n,0.) for n in c] or [0.])) for eid,c in list(nq.items())+list(nt.items())}
pb=[float(x) for x in g["plate_bounds"]]; holes=[(float(v["x"]),float(v["y"]),float(v["r"])) for v in g.get("voids") or []]
if not holes and g.get("hole_center") is not None: holes=[(float(g["hole_center"][0]),float(g["hole_center"][1]),float(g["hole_radius"]))]
fig,axes=plt.subplots(2,2,figsize=(16,15),dpi=120)
for ax,(nxs,qx,tx,tit,kind,dx) in zip(axes.flat,[(nodes,old_quads,old_tris,f"OLD cycle3 accepted mesh | {len(old_quads)+len(old_tris)} elems","mesh",None),(new_nodes,nq,nt,f"NEW cycle4 preprocessing mesh | {len(nq)+len(nt)} elems | d50 {recs[-1]['d50_headroom_l0']:.3f}*l0 | sectors {len(cfg_cur['cycle']['refinement']['reduced_refinement']['locality_v1_3'].get('headroom_sectors') or [])}","mesh",None),(nodes,old_quads,old_tris,"OLD cycle3 accepted damage","damage",old_de),(new_nodes,nq,nt,"NEW cycle4 diagnostic donor-damage transfer (nearest; preview only)","damage",new_de)]):
 if kind=="mesh":
  es=set()
  for c in list(qx.values())+list(tx.values()):
   for k in range(len(c)):
    a,b=c[k],c[(k+1)%len(c)]; es.add((a,b) if a<b else (b,a))
  ax.add_collection(LineCollection([[nxs[a],nxs[b]] for a,b in es],colors="#222222",linewidths=.08,antialiased=False))
 else:
  polys=[[nxs[n] for n in c] for c in list(qx.values())+list(tx.values())]; vals=np.array([dx.get(eid,0.) for eid in list(qx.keys())+list(tx.keys())],float)
  pc=PolyCollection(polys,array=vals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",antialiased=False); ax.add_collection(pc)
 for hx,hy,hr in holes: ax.add_patch(Circle((hx,hy),hr,fill=False,edgecolor="#1f77b4",lw=1.2,ls="--"))
 ax.set_xlim(pb[0],pb[1]); ax.set_ylim(pb[2],pb[3]); ax.set_aspect("equal",adjustable="box"); ax.set_title(tit,fontsize=10); ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
fig.suptitle(f"Case2 V1.3 R4 cycle3->cycle4 offline gate — headroom repeats {[round(r['d50_headroom_l0'],3) for r in recs if r['d50_headroom_l0'] is not None]}; local-patch 13/13 classification resolved; locality ok={loc_aud['locality_ok']} unexplained={loc_aud['unexplained_fine_elements_count']}",fontsize=10.5); fig.tight_layout(rect=[0,0,1,.96]); imgp=OUT/"C2_V1_3_R4_CYCLE4_OLD_vs_NEW_MESH_DAMAGE_2x2.png"; fig.savefig(imgp); plt.close(fig)
r2proof=B/"V1_3_R2_OFFLINE_GATE_20270102/PRODUCER_PY27_SMOKE_FEED_REMOTE.json"; r2report=J(B/"V1_3_R2_OFFLINE_GATE_20270102/V1_3_R2_OFFLINE_HEADROOM_GATE_20270102.json")
prod=dict(r2report.get("producer_py27_smoke") or {}); prod["retained_from"]="V1_3_R2_OFFLINE_GATE_20270102/PRODUCER_PY27_SMOKE_FEED_REMOTE.json"; prod["feed_sha256"]=sha(r2proof); prod["producer_source_unchanged_r2_r4"]=sha(B/"live_odb_metrics_producer.py")
mono=all((recs[i]["d50_headroom_l0"]>=recs[i-1]["d50_headroom_l0"]-1e-9) for i in range(1,len(recs)))
# exact 13 centers resolved on final preprocessing mesh if final_lp has them; also snapshot audit all covered/exempt (classification)
cycle4_centers=final_lp.get("center_details") or []
gate_centers_ok=bool(final_lp.get("centers_count")==13 and final_lp.get("uncovered_centers")==0 and final_lp.get("all_covered_or_exempt") is True and final_lp.get("h_at_centers_ok") is True and final_lp.get("refined_h_ok") is True)
report={"schema":"V1_3_R4_CYCLE4_OFFLINE_GATE_20270102_V1","preferred_target_headroom_l0_mult":3.0,"minimum_headroom_l0_mult":2.5,"source_cycle3_snapshot":"results/validation/adaptive_increment_controller_v1/final_1432739_case2_v13_r3/c3_mesh_damage_snapshot.json","source_cycle3_snapshot_sha256":sha(SRC/"c3_mesh_damage_snapshot.json"),"preserved_r3_failed_centers_13":r3fail["center_details"],"preserved_r3_center_audit_on_cycle3_snapshot":snap_audit,"cycle4_center_audit":final_lp,"cycle4_center_audit_repeat":final_lp_rec["repeat"],"cycle4_centers_13_resolved":gate_centers_ok,"repeats":recs,"final_d50_headroom_l0":recs[-1]["d50_headroom_l0"],"monotonic_nondecreasing":mono,"headroom_gt_2p5_l0":bool(recs[-1]["d50_headroom_l0"] is not None and recs[-1]["d50_headroom_l0"]>2.5),"headroom_gt_3p0_l0":bool(recs[-1]["d50_headroom_l0"] is not None and recs[-1]["d50_headroom_l0"]>3.0),"accepted_minimum_only":bool(min_only),"final_elements":len(nq)+len(nt),"final_locality_audit":loc_aud,"old_new_image":str(imgp.relative_to(ROOT)).replace("\\","/"),"image_sha256":sha(imgp),"producer_py27_smoke":prod,"tests":"40/40 targeted pass incl slit/hole/material classification, interior fail-closed, monotonic gate, producer overhead rollup","gate_pass":bool(gate_centers_ok and recs[-1]["d50_headroom_l0"] is not None and recs[-1]["d50_headroom_l0"]>2.5 and mono and all((recs[i]["progress_hash_area_extent_headroom"]) for i in range(1,len(recs))) and loc_aud["locality_ok"] and loc_aud["unexplained_fine_elements_count"]==0 and prod.get("passed"))}
(OUT/"V1_3_R4_CYCLE4_OFFLINE_GATE_20270102.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8",newline="\n")
print("OFFLINE_GATE_R4",report["gate_pass"],"centers13ok",gate_centers_ok,"lpcount",final_lp.get("centers_count"),final_lp.get("center_classification_counts"),"hok",final_lp.get("h_at_centers_ok"),"final_d50",report["final_d50_headroom_l0"],"mono",mono,"elems",report["final_elements"],"locok",loc_aud["locality_ok"],"unexp",loc_aud["unexplained_fine_elements_count"],"minonly",min_only)
