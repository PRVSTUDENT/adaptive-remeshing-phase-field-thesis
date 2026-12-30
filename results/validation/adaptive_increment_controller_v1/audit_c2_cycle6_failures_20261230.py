import json,math,sys
from pathlib import Path
BASE=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1"); sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as core
B=BASE/"c2_cycle6_failure_audit_20261230/evidence"; H=BASE/"live_verify_1432481_gate_20261230/full_history.json"; cfg=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_reduced_fresh_r1.json").read_text()); l0=float(cfg["l0_mm"]); hlim=0.5*l0; hist=json.loads(H.read_text())["rows"]
# att3 old checkpoint with 39 centers
cp_att3=json.loads((BASE/"live_status_verify_20261230/1432481/checkpoint.json").read_text())["coverage_local_patch"]
print("ATT3_OLD_CHECKPOINT_LP",cp_att3.get("patch_level"),cp_att3.get("centers_count"),cp_att3.get("radius_mm"),"centers",len(cp_att3.get("centers_mm") or []))
rows={r["attempt_id"]:r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("cycle")==6}
def elem_h(pts):
 n=len(pts); cx=sum(p[0] for p in pts)/n; cy=sum(p[1] for p in pts)/n
 # same element_char_size_mm approximate sqrt area for quad/tri? inspect directly if function available
 area=abs(sum(pts[i][0]*pts[(i+1)%n][1]-pts[(i+1)%n][0]*pts[i][1] for i in range(n)))/2.0
 return math.sqrt(area) if area>0 else 0.0
def dist_point_poly(px,py,pts):
 # sufficient here: if point on vertex exactly distance0; use segment distance
 def seg(x1,y1,x2,y2):
  dx=x2-x1; dy=y2-y1; den=dx*dx+dy*dy
  t=0.0 if den<=1e-30 else max(0.0,min(1.0,((px-x1)*dx+(py-y1)*dy)/den))
  return math.hypot(px-(x1+t*dx),py-(y1+t*dy))
 return min(seg(*pts[i],*pts[(i+1)%len(pts)]) for i in range(len(pts)))
out={}
for a in ["cycle06_att01_h0","cycle06_att02_h0","cycle06_att03_h0"]:
 s=json.loads((B/(a+"_snapshot.json")).read_text()); nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]}; dn={int(x[0]):float(x[1]) for x in s["d_node"]}; inc={}
 for eid,c in list(quads.items())+list(tris.items()):
  for n in c: inc.setdefault(n,[]).append(eid)
 row=rows[a]; cg=row["coverage_guard"]; ids=cg.get("damage_outside_refined_new_node_ids") or []; xys=cg.get("damage_outside_refined_new_node_xy_mm") or []
 if a=="cycle06_att02_h0": lp=core.build_coverage_local_patch_spec(cfg,cg,patch_level=1); centers=lp.get("centers_mm") if lp else []; radius=lp.get("radius_mm") if lp else 0.0
 elif a=="cycle06_att03_h0": centers=cp_att3.get("centers_mm") or []; radius=float(cp_att3.get("radius_mm") or 0.0)
 else: centers=[]; radius=0.0
 det=[]; all_incident_elems=set()
 for nid,xy in zip(ids,xys):
  es=inc.get(int(nid),[]); det_nodes=[]
  for eid in es:
   c=quads.get(eid) or tris.get(eid); pts=[nodes[int(n)] for n in c]; h=elem_h(pts); inpatch=False
   if centers and radius>0:
    inpatch=any(dist_point_poly(bx,by,pts)<=radius+1e-12 for bx,by in centers)
   det_nodes.append({"eid":int(eid),"h_mm":round(h,6),"h_over_l0":round(h/l0,4),"fine_le_l0_half":bool(h<=hlim+1e-12),"in_prepare_local_patch":bool(inpatch),"n_nodes":len(c)})
   all_incident_elems.add(int(eid))
  det.append({"node_id":int(nid),"xy_mm":[round(float(xy[0]),8),round(float(xy[1]),8)],"snapshot_d":round(dn.get(int(nid),0.0),6),"incident_count":len(es),"coarse_incident_count":sum(1 for z in det_nodes if not z["fine_le_l0_half"]),"coarse_not_in_patch_count":sum(1 for z in det_nodes if (not z["fine_le_l0_half"]) and (not z["in_prepare_local_patch"])),"incident":det_nodes})
 # old min-h at centers vs max incident h at centers
 max_min=0; max_all=0; centers_detail=[]
 for bx,by in centers:
  containing=[]; hit=None
  for eid,c in list(quads.items())+list(tris.items()):
   pts=[nodes[int(n)] for n in c]; xs=[p[0] for p in pts]; ys=[p[1] for p in pts]
   if bx<min(xs)-1e-12 or bx>max(xs)+1e-12 or by<min(ys)-1e-12 or by>max(ys)+1e-12: continue
   # inside polygon check using distance==0 sufficient on boundary nodes
   if dist_point_poly(bx,by,pts)<=1e-8:
    h=elem_h(pts); containing.append((eid,h))
  if containing:
   minh=min(h for _,h in containing); maxh=max(h for _,h in containing); max_min=max(max_min,minh); max_all=max(max_all,maxh)
   if maxh>hlim+1e-12: centers_detail.append({"xy":[round(float(bx),8),round(float(by),8)],"n_containing":len(containing),"min_h_mm":round(minh,6),"max_h_mm":round(maxh,6),"coarse_count":sum(1 for _,h in containing if h>hlim+1e-12)})
 # all d>=.30 core nodes incident coarse? count snapshot damage nodes outside refined target (guard outside); audit proposed all core nodes d>=.3 and boundary d>=.3
 core_viol=[]; boundary_viol=[]
 for nid,d in dn.items():
  if d<0.3 or nid not in set(nodes): continue
  es=inc.get(int(nid),[]); hvals=[elem_h([nodes[int(n)] for n in (quads.get(e) or tris.get(e))]) for e in es]
  if any(h>hlim+1e-12 for h in hvals):
   rec={"node_id":int(nid),"xy":[round(nodes[nid][0],6),round(nodes[nid][1],6)],"d":round(d,4),"max_incident_h_mm":round(max(hvals),6),"coarse_incident":sum(1 for h in hvals if h>hlim+1e-12)}
   core_viol.append(rec)
   if abs(nodes[nid][0]-1.0)<1e-8: boundary_viol.append(rec)
 out[a]={"guard_reasons":cg.get("coverage_guard_reasons"),"outside_nodes":det,"old_local_patch_audit":{"centers":len(centers),"radius_mm":radius,"max_min_h_at_centers_mm":round(max_min,6) if centers else None,"max_all_containing_h_at_centers_mm":round(max_all,6) if centers else None,"centers_with_coarse_incident_elems":len(centers_detail),"examples":centers_detail[:5],"old_refined_h_ok_rule":"min h among containing elems only"},"all_core_nodes_d_ge_0p3_with_coarse_incident":{"count":len(core_viol),"max_h":max([z["max_incident_h_mm"] for z in core_viol],default=None),"samples":core_viol[:12]},"right_boundary_nodes_d_ge_0p3_with_coarse_incident":{"count":len(boundary_viol),"nodes":boundary_viol[:12]},"outside_incident_unique_elems":len(all_incident_elems),"coarse_incident_elems_unique":sorted({z["eid"] for d in det for z in d["incident"] if not z["fine_le_l0_half"]})}
 print("==",a,"outside nodes",len(det),"incident coarse unique",len(out[a]["coarse_incident_elems_unique"]),"old max_min",out[a]["old_local_patch_audit"]["max_min_h_at_centers_mm"],"max_all",out[a]["old_local_patch_audit"]["max_all_containing_h_at_centers_mm"],"centers_with_coarse",out[a]["old_local_patch_audit"]["centers_with_coarse_incident_elems"],"core_viol",len(core_viol),"boundary_viol",len(boundary_viol))
 for dn0 in det: print("  node",dn0["node_id"],dn0["xy_mm"],"d",dn0["snapshot_d"],"incident",[(z["eid"],z["h_mm"],z["h_over_l0"],z["fine_le_l0_half"],z["in_prepare_local_patch"]) for z in dn0["incident"]])
 print("  centers_with_coarse examples",centers_detail[:3])
(BASE/"C2_CYCLE6_FAILURE_AUDIT_20261230.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
