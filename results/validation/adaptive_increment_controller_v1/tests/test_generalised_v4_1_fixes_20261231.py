import ast,copy,csv,json,math,sys,tempfile,threading,time,unittest
from pathlib import Path
from types import SimpleNamespace
BASE=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as drv, autonomous_driver_abaqus as abq, live_odb_metrics_producer as prod
C2=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_1_generalised_r1.json").read_text())
C3=json.loads((BASE/"autonomous_driver_configs/case3_consolidated_v2_d030_reduced_fresh_v4_1_generalised_r1.json").read_text())
class TestGeneralisedV41Fixes(unittest.TestCase):
 def test_l0_scope_nonempty_sector_no_nameerror(self):
  rows=json.loads((BASE/"harvest_1432575_20261231/full_history.json").read_text())["rows"]
  prefix=[r for r in rows if r.get("kind")=="COARSE_DONOR" or (r.get("kind")=="CYCLE_ATTEMPT" and int(r.get("cycle") or 0)<=3 and r.get("accepted"))]
  ctx=drv.build_predictive_context(C2,prefix,None,float(C2["cycle"]["u2_advance_mm"]))
  self.assertTrue(ctx.get("enabled")); self.assertGreaterEqual(len(ctx.get("hole_secondary_sectors") or []),1)
 def test_v3_c6_jump_coverage_att1_att2(self):
  h=json.loads((BASE/"harvest_1432622_final_20261231/full_history.json").read_text())["rows"]
  for aid,expected in [("cycle06_att01_h0",3),("cycle06_att02_h0",56)]:
   r=next(x for x in h if x.get("attempt_id")==aid); cg=r["coverage_guard"]; pts=cg["damage_outside_refined_new_node_xy_mm"]
   tip=[r.get("primary_tip_x_mm"),r.get("primary_tip_y_mm")]; secs=drv.build_hole_secondary_protection_sectors(C2,[{"role":"primary","tip_xy_mm":tip}])
   def cov(p):
    for s in secs:
     cx,cy=s["hole_center_xy_mm"]; dx,dy=p[0]-cx,p[1]-cy; rho=math.hypot(dx,dy); ux,uy=s["far_side_direction_xy"]; dot=(dx*ux+dy*uy)/max(rho,1e-12)
     if rho<=s["sector_radius_mm"]+1e-9 and dot>=s.get("wedge_ring2_cosine_min",s.get("far_side_cosine_min",0.0))-1e-9: return True
    return False
   self.assertEqual(len(pts),expected); self.assertEqual(sum(1 for p in pts if cov(p)),expected); self.assertGreaterEqual(len(secs),1)
 def test_inc_limit_fine_coarse_halving_both_cases(self):
  cases=[("C2",C2,.00576514,.00606514),("C3",C3,.03975387,.04600387),("C3_adv0125",C3,.03975387,.05225387)]
  for name,c,u0,u1 in cases:
   for ph in ("fine","coarse"):
    cc=dict(c["cycle"]); cc.update(c["cycle"]["predictive_refinement"]["v4"]["stepping"][ph]); cc["step2_inc_limit"]=c["cycle"]["step2_inc_limit"]
    adv=abs(u1-u0); req=cc["step2_max_u2_increment_mm"]; sub=abq.plan_step2_subdivision(cc,u0,u1,int(cc["step2_num_increments"]),req); plan=abq.plan_step2_inc_limit(cc,u0,u1,int(cc["step2_num_increments"]),req)
    self.assertGreaterEqual(plan["step2_inc_limit"],int(math.ceil(adv/req))+int(cc["step2_inc_limit"]["safety_margin"]))
    self.assertGreaterEqual(plan["step2_inc_limit"],int(sub["step2_num_increments"]))
    self.assertGreaterEqual(plan["step2_inc_limit"],200)
  cc=dict(C2["cycle"]); cc.update(C2["cycle"]["predictive_refinement"]["v4"]["stepping"]["fine"]); cc["step2_inc_limit"]=C2["cycle"]["step2_inc_limit"]
  self.assertEqual(abq.plan_step2_inc_limit(cc,.00576514,.00606514,80,1e-5)["step2_inc_limit"],217)
  cc3=dict(C3["cycle"]); cc3.update(C3["cycle"]["predictive_refinement"]["v4"]["stepping"]["fine"]); cc3["step2_inc_limit"]=C3["cycle"]["step2_inc_limit"]
  self.assertEqual(abq.plan_step2_inc_limit(cc3,.03975387,.04600387,80,1e-5)["step2_inc_limit"],2505)
 def test_producer_python2_syntax_and_atomic_feed(self):
  src=(BASE/"live_odb_metrics_producer.py").read_text(encoding="utf-8"); tree=ast.parse(src)
  def walk(n):
   yield n
   for ch in ast.iter_child_nodes(n): 
    for x in walk(ch): yield x
  nodes=list(walk(tree))
  self.assertFalse(any(isinstance(n,(ast.JoinedStr,ast.AnnAssign,ast.AsyncFunctionDef,ast.AsyncFor,ast.AsyncWith)) for n in nodes))
  self.assertFalse(any(isinstance(n,(ast.Import,ast.ImportFrom)) and (getattr(n,"module","")=="__future__" or any(getattr(a,"name","")=="pathlib" for a in getattr(n,"names",[]))) for n in nodes))
  self.assertFalse(any(isinstance(n,ast.Attribute) and n.attr=="replace" and isinstance(n.value,ast.Name) and n.value.id=="os" for n in nodes))
  self.assertFalse(any(isinstance(n,ast.Call) and any(k.arg=="encoding" for k in n.keywords) for n in nodes))
  with tempfile.TemporaryDirectory() as td:
   feed=Path(td)/"early_abort_live_metrics.json"; prod._atomic_write(str(feed),{"schema":"V4_LIVE_METRICS_FEED_V1","observations":[]})
   self.assertTrue(feed.is_file()); self.assertFalse((Path(td)/"early_abort_live_metrics.json.tmp").exists())
   self.assertIn("observations",json.loads(feed.read_text(encoding="utf-8")))
 def test_producer_repository_without_get(self):
  class Repo:
   def __init__(self,d): self.d=d
   def keys(self): return list(self.d.keys())
   def __getitem__(self,k): return self.d[k]
  class Val: elementLabel=1; data=0.9
  class Fields: values=[Val()]
  class Frame: incrementNumber=7; fieldOutputs=Repo({"SDV1":Fields()})
  class Step: frames=[Frame()]
  class Inst:
   nodes=[SimpleNamespace(label=1,coordinates=(0,0)),SimpleNamespace(label=2,coordinates=(0.1,0)),SimpleNamespace(label=3,coordinates=(0.1,0.1)),SimpleNamespace(label=4,coordinates=(0,0.1))]
   elements=[SimpleNamespace(label=1,connectivity=(1,2,3,4))]
  class Instances:
   def keys(self): return [1]
   def __getitem__(self,k): return Inst()
  class Root: instances=Instances()
  class Odb:
   rootAssembly=Root(); steps=Repo({"S1":Step()})
   def close(self): pass
  import types
  fake=types.ModuleType("odbAccess"); fake.openOdb=lambda **kw: Odb(); old=sys.modules.get("odbAccess"); sys.modules["odbAccess"]=fake
  try:
   obs=prod._extract_odb_frame("x.odb",0.01,0.30)
   self.assertIsNotNone(obs); self.assertEqual(obs["increment"],7); self.assertEqual(obs["step"],"S1"); self.assertGreater(obs["damage_outside_refined_new_nodes"],0)
  finally:
   if old is None: sys.modules.pop("odbAccess",None)
   else: sys.modules["odbAccess"]=old
 def test_producer_recorded_attempt_abort_before_completion(self):
  rec={"increment":60,"damage_outside_refined_new_nodes":56,"damage_outside_refined_new_max_d":1.0,"coarse_h_incident_elems":27}
  with tempfile.TemporaryDirectory() as td:
   feed=Path(td)/"early_abort_live_metrics.json"; stream=Path(td)/"recorded_stream.jsonl"; state={"completed_at":None,"aborted_at":None,"abort_increment":None,"feed_seen":False}
   def solver():
    for inc in range(1,101):
     obs={"increment":inc,"damage_outside_refined_new_nodes":0,"damage_outside_refined_new_max_d":0.0}
     if inc>=60: obs=dict(rec,increment=inc)
     with stream.open("a",encoding="utf-8") as fh: fh.write(json.dumps(obs)+"\n"); fh.flush()
     time.sleep(0.015)
    state["completed_at"]=time.monotonic()
   def producer():
    seen=0
    while state["completed_at"] is None and state["aborted_at"] is None:
     if stream.exists():
      lines=stream.read_text().splitlines()
      if len(lines)>seen:
       prod._atomic_write(str(feed),{"schema":"V4_LIVE_METRICS_FEED_V1","observations":[json.loads(x) for x in lines]}); seen=len(lines)
     time.sleep(0.01)
   t1=threading.Thread(target=solver); t2=threading.Thread(target=producer); t1.start(); t2.start(); deadline=time.monotonic()+5.0
   while time.monotonic()<deadline and state["aborted_at"] is None:
    if feed.exists():
     try: ev=drv.evaluate_early_abort_monitor(C2,(json.loads(feed.read_text()).get("observations") or []))
     except Exception: time.sleep(0.005); continue
     if ev["abort"]: state.update(aborted_at=time.monotonic(),abort_increment=ev.get("increment"),feed_seen=True)
    time.sleep(0.005)
   t1.join(3.0); t2.join(3.0)
   self.assertIsNotNone(state["aborted_at"]); self.assertTrue(state["feed_seen"]); self.assertLess(state["abort_increment"],100); self.assertLess(state["aborted_at"],state["completed_at"])
 def test_complete_peak_from_real_case3_csv_and_endpoint_separate(self):
  p=BASE/"harvest_1432613_final_20261231/rfu_cycle03_att03_h0.csv"; pk=drv.read_complete_rf_peak_from_rf_u_csv(p)
  self.assertAlmostEqual(pk["solver_peak_rf2_kN"],5.1499293,places=7); self.assertEqual(pk["solver_peak_source"],"rf_u_increments.csv")
  fake=SimpleNamespace(complete_peak_rf2_kN=0.0,complete_peak_location=None,endpoint_peak_rf2_kN=0.0,endpoint_peak_attempt_id=None,peak_rf2_kN=0.0,cfg=C3)
  row={"kind":"CYCLE_ATTEMPT","cycle":3,"attempt_id":"cycle03_att03_h0","accepted":True,"rf2_end_kN":4.8254016,"u2_end_mm":0.079802407,"terminal_step":3,"terminal_inc":100}
  row.update(pk); drv.AutonomousDriver._set_peak_fields(fake,row,True)
  self.assertAlmostEqual(fake.complete_peak_rf2_kN,5.1499293,places=7); self.assertAlmostEqual(fake.endpoint_peak_rf2_kN,4.8254016,places=7)
  self.assertLess(fake.endpoint_peak_rf2_kN,fake.complete_peak_rf2_kN); self.assertEqual(fake.complete_peak_location["attempt_id"],"cycle03_att03_h0"); self.assertIsNotNone(fake.complete_peak_location["increment"])
  self.assertAlmostEqual(row["complete_peak_rf2_kN"],5.1499293,places=7); self.assertAlmostEqual(row["endpoint_peak_rf2_kN"],4.8254016,places=7)
 def test_annulus_retention_ligament_step_and_snap_configs(self):
  for c in (C2,C3):
   v4=c["cycle"]["predictive_refinement"]["v4"]; self.assertTrue(v4["hole_annulus"]["never_downgrade"]); self.assertTrue(v4["secondary_hole_protection"]["enabled"]); self.assertTrue(v4["step2_inc_limit"]["enabled"]); self.assertTrue(c["cycle"]["documented_snap_accept"]["allow_step2_recovery_above_hold"])
  self.assertEqual(C2["cycle"]["predictive_refinement"]["v4"]["stepping"],C3["cycle"]["predictive_refinement"]["v4"]["stepping"])
  self.assertEqual(C2["cycle"]["step2_inc_limit"],C3["cycle"]["step2_inc_limit"])
if __name__=="__main__": unittest.main()
