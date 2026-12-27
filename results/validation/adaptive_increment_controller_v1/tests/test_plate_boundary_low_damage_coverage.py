import json,unittest,sys
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(BASE))
import autonomous_driver_abaqus as ab, adaptive_increment_controller as aic
class TestPlateBoundaryExemption(unittest.TestCase):
    def setUp(self):
        ev=BASE/"c4_r3_1431580_harvest_20261227/evidence"
        self.cfg=json.loads((ev/"config_snapshot.json").read_text(encoding="utf-8"))["config"]
        s=json.loads((ev/"attempts/cycle10_att11_h10/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
        nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]}
        self.dn={int(x[0]):float(x[1]) for x in s["d_node"]}; self.tip=s["tip_xy_mm"]
        g=self.cfg["geometry"]; self.mesh=aic.MeshModel(nodes=nodes,quads=quads,tris=tris,n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=g["slit_y"],slit_a0=g["slit_a0"])
    def test_boundary_low_d_excluded_when_enabled(self):
        c=json.loads(json.dumps(self.cfg)); c["coverage_guard"]["exclude_plate_boundary_low_damage"]=True; c["coverage_guard"]["plate_boundary_exclude_max_d"]=0.3
        m=ab.compute_coverage_guard_metrics(self.mesh,self.dn,None,c,tip_xy_mm=self.tip)
        self.assertEqual(m["damage_outside_refined_all_nodes"],0)
        self.assertEqual(m["damage_plate_boundary_low_d_excluded_nodes"],1)
        self.assertAlmostEqual(m["damage_plate_boundary_low_d_excluded_max_d"],0.1567,places=4)
        self.assertEqual(m["damage_plate_boundary_low_d_excluded_node_ids"],[105])
    def test_boundary_node_gated_when_disabled(self):
        c=json.loads(json.dumps(self.cfg)); c["coverage_guard"]["exclude_plate_boundary_low_damage"]=False
        m=ab.compute_coverage_guard_metrics(self.mesh,self.dn,None,c,tip_xy_mm=self.tip)
        self.assertEqual(m["damage_outside_refined_all_nodes"],1); self.assertAlmostEqual(m["damage_outside_refined_all_max_d"],0.1567,places=4)
if __name__=="__main__": unittest.main()
