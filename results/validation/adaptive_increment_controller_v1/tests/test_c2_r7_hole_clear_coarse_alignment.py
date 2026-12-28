#!/usr/bin/env python3
"""Regression: Case2 R7 c3 saved snapshot - coarse-ahead elements inside hole-clearance zone."""
from __future__ import annotations
import json, sys, unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent; REPO=BASE.parents[2]
if str(BASE) not in sys.path: sys.path.insert(0,str(BASE))
import autonomous_driver_abaqus as ab
import adaptive_increment_controller as aic
class TestC2R7HoleClearCoarseAlignment(unittest.TestCase):
    def test_c3_coarse_ahead_in_hole_clearance_zone_excluded_and_recorded(self):
        ev=BASE/"c2_r7_1431695_harvest_20261228/evidence"
        cfg=json.loads((ev/"config_snapshot.json").read_text(encoding="utf-8"))["config"]
        s=json.loads((ev/"attempts/cycle03_att04_h0_r2/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
        nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]}
        g=cfg["geometry"]; mm=aic.MeshModel(nodes=nodes,quads=quads,tris=tris,n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=g["slit_y"],slit_a0=g["slit_a0"])
        m=ab.compute_coverage_guard_metrics(mm,{int(x[0]):float(x[1]) for x in s["d_node"]},None,cfg,tip_xy_mm=s["tip_xy_mm"])
        l0=float(cfg["l0_mm"])
        # Guard coarse-ahead/tip-coarse domain must use the same documented hole-clearance exemption as receiver/h-guard.
        self.assertGreaterEqual(m.get("coarse_hole_clearance_excluded_elems",0),8)
        self.assertEqual(m.get("tip_ahead_4l0_coarse_elems",0),0)
        self.assertGreaterEqual(m.get("tip_ahead_4l0_hole_clearance_excluded_elems",0),8)
        self.assertGreater(float(m.get("tip_to_coarse_refined_boundary_mm") or 0.0),2.0*l0)
        # Coverage evaluator passes the same snapshot under frozen CONFIGURED framework once domains align.
        import autonomous_driver_v1 as core
        evr=core.evaluate_coverage_guard(cfg,{"coverage_guard":m})
        self.assertTrue(evr["passed"],evr["reasons"])
if __name__=="__main__": unittest.main()
