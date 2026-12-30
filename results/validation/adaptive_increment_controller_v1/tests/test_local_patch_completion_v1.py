#!/usr/bin/env python3
"""Saved regression and property tests for local-patch center coverage and receiver h completion."""
from __future__ import annotations
import json,math,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path: sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as core, autonomous_driver_abaqus as ab, adaptive_increment_controller as aic

def _cfg(tag):
    p=BASE/tag/"evidence/config_snapshot.json"; return json.loads(p.read_text(encoding="utf-8"))["config"]
def _rows(tag):
    return [r for r in json.loads((BASE/tag/"evidence/full_history.json").read_text(encoding="utf-8"))["rows"] if r.get("kind")=="CYCLE_ATTEMPT"]
def _covered(centers,pts,rad):
    return all(any(math.hypot(x-cx,y-cy)<=rad+1e-9 for cx,cy in centers) for x,y in pts)
def _state(cfg,s):
    nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; g=cfg["geometry"]
    mm=aic.MeshModel(nodes=nodes,quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]},tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]},n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
    dn={int(x[0]):float(x[1]) for x in s["d_node"]}; de={int(x[0]):float(x[1]) for x in s["d_elem"]}
    st=aic.CommittedState(ext_step=2,remesh_cycle=4,u_ext_mm=float(s.get("u2_mm") or 0.0),u_disp={n:(0.0,0.0) for n in mm.nodes},d_node=dn,d_elem=de,gp_h={},d_lb=dict(dn),d_ub={n:1.0 for n in dn},rf2_kN=float(s.get("rf2_kN") or 0.0),rf2_top_kN=0.0,rf2_bot_kN=0.0,e_elastic_kNmm=0.002,e_fracture_kNmm=0.0007,mesh=mm,cumulative_internal_incs=0)
    return st

class TestLocalPatchCompletion(unittest.TestCase):
    def test_01_saved_cap_stops_patch_centers_cover_all_offending_nodes(self):
        cases=[("c2_lp_1431995_harvest_20261230",{"cycle07_att01_h0_r6","cycle07_att02_h0_r6"}),("c3_lpep_1431993_harvest_20261230",{"cycle27_att01_h0_r11","cycle27_att02_h0_r11"})]
        for tag,ids in cases:
            cfg=_cfg(tag); rows=_rows(tag); by={r["attempt_id"]:r for r in rows}
            specs=[]
            for aid in sorted(ids):
                cg=by[aid]["coverage_guard"]; pts=cg.get("damage_outside_refined_new_node_xy_mm") or []
                self.assertGreater(len(pts),0,(tag,aid))
                spec=core.build_coverage_local_patch_spec(cfg,cg)
                self.assertIsNotNone(spec)
                self.assertTrue(_covered(spec["centers_mm"],pts,spec["radius_mm"]),(tag,aid,len(pts),len(spec["centers_mm"])))
                specs.append(spec)
            merged=core.merge_coverage_local_patch_specs(specs[0],specs[1],patch_level=2)
            self.assertIsNotNone(merged)
            latest_pts=by[sorted(ids)[1]]["coverage_guard"].get("damage_outside_refined_new_node_xy_mm") or []
            self.assertTrue(_covered(merged["centers_mm"],latest_pts,merged["radius_mm"]),(tag,len(latest_pts),len(merged["centers_mm"])))

    def test_02_saved_case3_1431994_receiver_refines_local_patch_to_h_target(self):
        tag="c3_lp_1431994_harvest_20261230"; cfg=_cfg(tag); rows=_rows(tag); by={r["attempt_id"]:r for r in rows}
        spec=core.build_coverage_local_patch_spec(cfg,by["cycle05_att01_h0_r3"]["coverage_guard"]); self.assertIsNotNone(spec)
        s=json.loads((BASE/tag/"evidence/attempts/cycle04_att07_h1/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
        st=_state(cfg,s); ref,info=ab.build_red_green_receiver(st,cfg,5,coverage_enlarge_level=0,local_patch=spec)
        lp=info.get("local_patch") or {}; self.assertTrue(lp.get("enabled")); self.assertTrue(lp.get("refined_h_ok"),lp)
        self.assertIsNotNone(lp.get("max_min_h_at_centers_mm")); self.assertLessEqual(lp["max_min_h_at_centers_mm"],lp["h_allowed_mm"]+1e-12)
        # all recorded att2 offending coordinates must lie in refined elements of the prepared receiver
        rm=aic.MeshModel(nodes=ref["nodes"],quads=ref["quads"],tris=ref["tris"],n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=-1.0,slit_a0=0.5)
        l0=float(cfg["l0_mm"]); pts=by["cycle05_att02_h0_r3"]["coverage_guard"].get("damage_outside_refined_new_node_xy_mm") or []
        for x,y in pts:
            covered=False
            for eid,c in list(rm.quads.items())+list(rm.tris.items()):
                if ab.element_char_size_mm(rm,eid)>0.5*l0+1e-12: continue
                polys=[rm.nodes[i] for i in c]
                if x<min(p[0] for p in polys)-1e-9 or x>max(p[0] for p in polys)+1e-9 or y<min(p[1] for p in polys)-1e-9 or y>max(p[1] for p in polys)+1e-9: continue
                if ab._point_to_polygon_distance(x,y,polys)<=1e-8: covered=True; break
            self.assertTrue(covered,(round(x,3),round(y,3)))

    def test_03_sparse_gt64_centers_never_truncated_and_covered(self):
        cfg=_cfg("c2_lp_1431995_harvest_20261230"); pts=[[round(0.05+0.04*i,6),round(0.05+0.04*j,6)] for i in range(21) for j in range(11)]
        self.assertGreater(len(pts),64)
        raw={"damage_outside_refined_new_nodes":len(pts),"damage_outside_refined_new_max_d":0.7,
             "damage_outside_refined_new_node_xy_mm":pts,"secondary_hotspot_outside_refined_count":0,
             "tip_ahead_4l0_coarse_elems":0,"tip_to_coarse_refined_boundary_mm":0.2}
        spec=core.build_coverage_local_patch_spec(cfg,raw); self.assertIsNotNone(spec)
        self.assertTrue(_covered(spec["centers_mm"],pts,spec["radius_mm"]),(len(pts),len(spec["centers_mm"])))

if __name__=="__main__": unittest.main()
