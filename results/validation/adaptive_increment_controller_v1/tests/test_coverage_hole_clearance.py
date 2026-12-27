import json,unittest,sys
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
import autonomous_driver_abaqus as ab, adaptive_increment_controller as aic

class TestCoverageHoleClearance(unittest.TestCase):
    def setUp(self):
        ev=BASE/"c3_r3_1431565_harvest_20261227/evidence"
        self.cfg=json.loads((ev/"config_snapshot.json").read_text(encoding="utf-8"))["config"]
        s=json.loads((ev/"attempts/cycle12_att12_h8_r3/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
        nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}
        quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}
        tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]}
        self.dn={int(x[0]):float(x[1]) for x in s["d_node"]}
        geom=self.cfg["geometry"]
        self.mesh=aic.MeshModel(nodes=nodes,quads=quads,tris=tris,n_top=set(),n_bottom=set(),n_pin=set(),
            elem_levels={},parent_map={},hanging_ties=[],slit_y=geom["slit_y"],slit_a0=geom["slit_a0"])
        self.tip=s["tip_xy_mm"]
    def test_central_hole_rim_node_excluded_from_outside_refined(self):
        m=ab.compute_coverage_guard_metrics(self.mesh,self.dn,None,self.cfg,tip_xy_mm=self.tip)
        self.assertEqual(m["damage_outside_refined_all_nodes"],0)
        self.assertEqual(m["damage_hole_clearance_excluded_nodes"],1)
        self.assertAlmostEqual(m["damage_hole_clearance_excluded_max_d"],0.1568,places=4)
        self.assertEqual(m["damage_hole_clearance_excluded_node_ids"],[27983])
    def test_same_node_counted_when_hole_clearance_removed(self):
        c=json.loads(json.dumps(self.cfg)); c["cycle"]["refinement"]["red_green"]["corridor"]["hole_clearance_mm"]=0.0
        m=ab.compute_coverage_guard_metrics(self.mesh,self.dn,None,c,tip_xy_mm=self.tip)
        self.assertEqual(m["damage_outside_refined_all_nodes"],1)
        self.assertAlmostEqual(m["damage_outside_refined_all_max_d"],0.1568,places=4)
        self.assertEqual(m["damage_hole_clearance_excluded_nodes"],0)

if __name__=="__main__": unittest.main()
