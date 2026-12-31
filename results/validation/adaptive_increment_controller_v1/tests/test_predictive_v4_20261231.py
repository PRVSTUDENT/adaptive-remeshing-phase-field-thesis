import json,math,sys,tempfile,threading,time,unittest
from pathlib import Path
from types import SimpleNamespace
BASE=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as drv, autonomous_driver_abaqus as abq, live_odb_metrics_producer as prod
CFG=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_r1.json").read_text())
V3=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v3_r1.json").read_text())
class TestV4(unittest.TestCase):
 def test_config_v4_and_retains_v3(self):
  self.assertTrue(drv._predictive_v4_enabled(CFG)); self.assertTrue(drv._predictive_v3_enabled(CFG))
  v4=CFG["cycle"]["predictive_refinement"]["v4"]; self.assertTrue(v4["hole_annulus"]["never_downgrade"]); self.assertTrue(v4["secondary_hole_protection"]["enabled"]); self.assertAlmostEqual(v4["secondary_hole_protection"]["sector_radius_hole_plus_l0_mult"],6.0); self.assertTrue(v4["early_abort"]["producer_enabled"])
 def test_hole_annulus_never_downgraded_v4_vs_v3(self):
  l0=float(CFG["l0_mm"]); hc=CFG["geometry"]["hole_center"]; r=CFG["geometry"]["hole_radius"]; cx,cy=hc
  nodes={1:[cx-r,cy],2:[cx+r,cy],3:[cx+r*0.8,cy+0.02],4:[cx-r*0.8,cy+0.02]}; quads={1:[1,2,3,4]}
  mesh=SimpleNamespace(nodes=nodes,quads=quads,tris={})
  donor=SimpleNamespace(mesh=mesh,d_node={1:1.0,2:1.0,3:1.0,4:1.0})
  m4=abq.build_reduced_refinement_model(donor,CFG,1,{})
  self.assertEqual(m4["ann"]["active_pockets"],1); self.assertEqual(m4["ann"]["downgraded_pockets"],0); self.assertFalse(m4["ann"]["downgrade_after_arrival"]); self.assertTrue(m4["ann"]["v4_never_downgrade"])
  m3=abq.build_reduced_refinement_model(donor,V3,1,{})
  self.assertEqual(m3["ann"]["active_pockets"],0); self.assertEqual(m3["ann"]["downgraded_pockets"],1)
  q=abq._reduced_refinement_query_v2(m4,cx+r+0.25*l0,cy); self.assertEqual(q["zone"],"hole_annulus"); self.assertAlmostEqual(q["target_h_mm"],0.5*l0,places=12); self.assertTrue(q["annulus"])
 def test_far_side_hole_sector_generic(self):
  hc=CFG["geometry"]["hole_center"]; r=CFG["geometry"]["hole_radius"]; l0=float(CFG["l0_mm"]); tips=[{"role":"primary","tip_xy_mm":[hc[0]-r,hc[1]]}]
  secs=drv.build_hole_secondary_protection_sectors(CFG,tips); self.assertEqual(len(secs),1); s=secs[0]
  self.assertEqual(s["sector_radius_policy"],"hole_rim_to_nearest_far_side_boundary"); self.assertGreater(s["sector_radius_mm"],6*l0+0.1); self.assertGreaterEqual(s["sector_radius_mm"],max(0.198053,0.298655)); self.assertIn(s["nearest_boundary_side"],("right","top")); self.assertGreaterEqual(s["far_side_direction_xy"][0],0.4)
  b14=drv.v2_element_budget_status(CFG,14000); b16=drv.v2_element_budget_status(CFG,16000); self.assertNotEqual(b14["status"],"review_required"); self.assertTrue(b16.get("review_cap_exceeded") or b16["status"]!="within_target")
  cap={"id":s["id"],"origin_xy_mm":s["hole_center_xy_mm"],"kind":"disc","direction_xy":s["far_side_direction_xy"],"ahead_length_mm":s["sector_radius_mm"],"lateral_half_width_mm":s["sector_radius_mm"],"ring1_width_mm":l0,"ring2_width_mm":2*l0,"core_h_mm":0.5*l0,"ring1_h_mm":l0,"ring2_h_mm":2*l0,"far_side_only":True,"far_side_cosine_min":0.0}
  ctx={"enabled":True,"capsules":[cap]}
  qfar=drv.predictive_target_at_point(ctx,l0,hc[0]+r+0.03,0.65); self.assertEqual(qfar["zone"],"hole_secondary_sector_core"); self.assertAlmostEqual(qfar["target_h_mm"],0.5*l0,places=12)
  qnear=drv.predictive_target_at_point(ctx,l0,hc[0]-r-0.03,0.65); self.assertIsNone(qnear["target_h_mm"])
 def test_producer_recorded_attempt_feed_and_abort_before_completion(self):
  # Recorded V3 cycle6 att2 rejection: 56 nodes outside refined, maxd=1.0, final increment 100.
  rec={"increment":60,"damage_outside_refined_new_nodes":56,"damage_outside_refined_new_max_d":1.0,"coarse_h_incident_elems":27}
  with tempfile.TemporaryDirectory() as td:
   feed=Path(td)/"early_abort_live_metrics.json"; stream=Path(td)/"recorded_stream.jsonl"; state={"completed_at":None,"aborted_at":None,"abort_increment":None,"feed_seen_during_solve":False,"feed_bytes":0}
   def mock_solver():
    for inc in range(1,101):
     obs={"increment":inc,"damage_outside_refined_new_nodes":0,"damage_outside_refined_new_max_d":0.0}
     if inc>=60: obs=dict(rec,increment=inc)
     with stream.open("a",encoding="utf-8") as fh: fh.write(json.dumps(obs)+"\n"); fh.flush()
     time.sleep(0.02)
    state["completed_at"]=time.monotonic()
   def producer_loop():
    seen=0
    while state["completed_at"] is None and state["aborted_at"] is None:
     if stream.exists():
      lines=stream.read_text().splitlines()
      if len(lines)>seen:
       obs=[json.loads(x) for x in lines]
       prod._atomic_write(feed,{"schema":"V4_LIVE_METRICS_FEED_V1","observations":obs}); seen=len(lines)
     time.sleep(0.01)
   t1=threading.Thread(target=mock_solver); t2=threading.Thread(target=producer_loop); t1.start(); t2.start()
   deadline=time.monotonic()+5.0
   while time.monotonic()<deadline and state["abort_increment"] is None:
    if feed.exists():
     try:
      data=json.loads(feed.read_text()); ev=drv.evaluate_early_abort_monitor(CFG,data.get("observations") or [])
     except Exception:
      time.sleep(0.005); continue
     if ev["abort"]:
      state.update(aborted_at=time.monotonic(),abort_increment=ev.get("increment"),feed_seen_during_solve=state["completed_at"] is None,feed_bytes=feed.stat().st_size)
    time.sleep(0.005)
   t1.join(timeout=3.0); t2.join(timeout=3.0)
   self.assertIsNotNone(state['aborted_at']); self.assertTrue(state['feed_seen_during_solve']); self.assertLess(state['abort_increment'],100); self.assertGreater(state['feed_bytes'],0)
   self.assertLess(state['aborted_at'],state['completed_at'])
 def test_live_metric_reducer_flags_coarse_outside_damage(self):
  nodes={1:(0,0),2:(0.1,0),3:(0.1,0.1),4:(0,0.1),5:(0.11,0),6:(0.11,0.1)}; elements={1:[1,2,3,4],2:[2,5,6,3]}; ed={1:0.9,2:0.2}
  obs=prod.compute_live_observation(nodes,elements,ed,0.0075,0.30,42); self.assertEqual(obs["increment"],42); self.assertGreater(obs["damage_outside_refined_new_nodes"],0); self.assertAlmostEqual(obs["damage_outside_refined_new_max_d"],0.9); self.assertGreater(obs["coarse_h_incident_elems"],0)
  self.assertTrue(drv.evaluate_early_abort_monitor(CFG,[obs])["abort"])
if __name__=="__main__": unittest.main()
