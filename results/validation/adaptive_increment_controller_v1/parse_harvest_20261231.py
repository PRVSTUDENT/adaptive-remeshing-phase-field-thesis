import json,math
from pathlib import Path
B=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1")
for jid in ["1432524","1432180"]:
 O=B/f"harvest_{jid}_20261231"; cp=json.loads((O/"checkpoint.json").read_text()); rs=json.loads((O/"run_summary.json").read_text()); hist=json.loads((O/"full_history.json").read_text())["rows"]; ca=json.loads((O/"cost_accounting.json").read_text())["totals"]; cb=json.loads((O/"cycle_cost_breakdown.json").read_text())["totals"]; cyc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT"]; acc=[r for r in cyc if r.get("accepted")]; rej=[r for r in cyc if not r.get("accepted")]
 print("====",jid); print("CP",{k:cp.get(k) for k in ["status","phase","accepted_cycles","current_cycle","attempt_index","halving_level","peak_rf2_kN","saved_at_utc","termination_reason","in_progress","rejected_streak_in_cycle"]}).__str__(); print("RS",{k:rs.get(k) for k in ["status","termination_reason","accepted_cycles","final_rf2_kN","final_rf2_pct_of_peak","severance_achieved","rejected_attempts_count","peak_rf2_kN","last_accepted_cycle"]})
 print("COUNT acc",len(acc),"rej",len(rej),"attempts",len(cyc)); print("LASTACC",{k:acc[-1].get(k) for k in ["cycle","attempt_id","status","elems","u2_end_mm","rf2_end_kN","rf2_pct_of_peak","primary_tip_x_mm","primary_tip_y_mm","tip_max_x_mm","max_d_end","d_healing_count","h_healing_count","snap_exception_applied","snap_exception_reasons","solver_wall_sec","preprocessing_wall_sec"]})
 r=rej[-1]; print("FINALATT",{k:r.get(k) for k in ["cycle","attempt_id","status","elems","u2_end_mm","rf2_end_kN","rf2_pct_of_peak","primary_tip_x_mm","primary_tip_y_mm","max_d_end","d_healing_count","h_healing_count","rejection_reasons","snap_exception_applied","solver_wall_sec","preprocessing_wall_sec"]})
 print("CYCLE10",[(r.get("attempt_id"),r.get("status"),r.get("rf2_end_kN"),r.get("rf2_pct_of_peak"),r.get("elems"),r.get("rejection_reasons")) for r in cyc if int(r.get("cycle") or 0)==10])
 print("COST acct",{k:ca.get(k) for k in ["accepted_cycle_attempts_count","accepted_solver_wall_sec","coarse_donor_solver_wall_sec","rejected_attempts_count","rejected_solver_wall_sec","total_solver_wall_sec_incl_rejected","total_driver_wall_sec","total_driver_wall_min"]}); print("COST cb",{k:cb.get(k) for k in ["attempt_rows","accepted_cycle_attempts_count","rejected_attempts_count","rejected_solve_sec","rejected_preprocessing_sec","rejected_share_pct","total_cycle_sec","total_solve_sec","total_increments","total_iterations","total_cutbacks"]})
 for tag,fn in [("ACC","accepted_snapshot.json"),("FINAL","final_attempt_snapshot.json")]:
  s=json.loads((O/fn).read_text()); nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; dn={int(x[0]):float(x[1]) for x in s["d_node"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]}; hi={n for n,d in dn.items() if d>=.5}; adj={n:set() for n in hi}
  for c in list(quads.values())+list(tris.values()):
   ids=[n for n in c if n in hi]
   for a in ids:
    for b in ids:
     if a!=b: adj[a].add(b)
  seen=set(); comps=[]
  for n in sorted(hi):
   if n in seen: continue
   st=[n]; seen.add(n); comp=[]
   while st:
    u=st.pop(); comp.append(u)
    for v in adj[u]:
     if v not in seen: seen.add(v); st.append(v)
   comps.append(comp)
  comps.sort(key=lambda c:(nodes[c[0]][0], -len(c)))
  cm=[{"n":len(c),"x":[round(min(nodes[x][0] for x in c),3),round(max(nodes[x][0] for x in c),3)],"y":[round(min(nodes[x][1] for x in c),3),round(max(nodes[x][1] for x in c),3)],"dmax":round(max(dn[x] for x in c),3)} for c in comps]
  cfg=json.loads((O/"config_snapshot.json").read_text()); cfg=cfg.get("config",cfg); geom=cfg["geometry"]; holes=[(h.get("name",str(i)),float(h["x"]),float(h["y"]),float(h["r"])) for i,h in enumerate(geom.get("voids") or [])]
  # hole clearances and exit nodes
  arrives={name:round(min(math.hypot(nodes[n][0]-hx,nodes[n][1]-hy)-hr for n in hi),4) if hi else None for name,hx,hy,hr in holes}
  pb=geom.get("plate_bounds",[0,65,0,120]); ex=[n for n in hi if nodes[n][0]>=pb[1]-.002*(pb[1]-pb[0])]
  # secondary hole damage maxima within holes vicinity? max d node per hole in annulus r+0.5l0? use all nodes in holes listed
  l0=float(cfg["l0_mm"]); holemax={name:round(max([dn[n] for n in dn if n in nodes and math.hypot(nodes[n][0]-hx,nodes[n][1]-hy)-hr<=1.5*l0]+[0]),3) for name,hx,hy,hr in holes}
  print(tag,"snap",s.get("attempt_id"),s.get("cycle"),s.get("phase"),s.get("status"),"elems",len(quads)+len(tris),"u2",s.get("u2_mm"),"rf2",s.get("rf2_kN"),"tip",s.get("tip_xy_mm"),"comps",len(comps),cm,"hole_clear",arrives,"exitz",[(round(nodes[n][0],3),round(nodes[n][1],3)) for n in ex[:4]],"exit_y",[round(min(nodes[n][1] for n in ex),3),round(max(nodes[n][1] for n in ex),3)] if ex else None,"holemax",holemax)
O=B/"harvest_1432575_20261231"; cp=json.loads((O/"checkpoint.json").read_text()); hist=json.loads((O/"full_history.json").read_text())["rows"]; cyc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT"]; acc=[r for r in cyc if r.get("accepted")]; rej=[r for r in cyc if not r.get("accepted")]; ca=json.loads((O/"cost_accounting.json").read_text())["totals"]; cb=json.loads((O/"cycle_cost_breakdown.json").read_text())["totals"]
print("==== 1432575"); print("CP",{k:cp.get(k) for k in ["status","phase","accepted_cycles","current_cycle","attempt_index","saved_at_utc","peak_rf2_kN"]},cp.get("in_progress")); print("ACC",len(acc),"REJ",len(rej)); a=acc[-1]; print("LASTACC",{k:a.get(k) for k in ["cycle","attempt_id","status","elems","u2_end_mm","rf2_end_kN","rf2_pct_of_peak","primary_tip_x_mm","primary_tip_y_mm","max_d_end","d_healing_count","h_healing_count","snap_exception_applied","solver_wall_sec","preprocessing_wall_sec"]}); print("ATTEMPTS",[(r.get("cycle"),r.get("attempt_id"),r.get("accepted"),r.get("status"),r.get("elems"),r.get("u2_end_mm"),r.get("rf2_end_kN"),r.get("rf2_pct_of_peak"),r.get("rejection_reasons")) for r in cyc]); print("COST",{k:ca.get(k) for k in ["accepted_cycle_attempts_count","rejected_attempts_count","rejected_solver_wall_sec","total_solver_wall_sec_incl_rejected","total_driver_wall_sec"]}, {k:cb.get(k) for k in ["attempt_rows","rejected_share_pct","total_cycle_sec"]}); pm=json.loads((O/"accepted_prepare_meta.json").read_text()); red=(pm.get("refinement") or {}).get("reduced_refinement") or {}; print("ACC_ZONES",red.get("zone_elem_counts"),"BUDGET",(pm.get("refinement") or {}).get("element_budget"))
