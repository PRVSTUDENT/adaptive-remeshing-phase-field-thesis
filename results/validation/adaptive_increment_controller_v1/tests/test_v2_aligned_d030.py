#!/usr/bin/env python3
"""Regression tests for CONSOLIDATED_GUARD_RECEIVER_V2_ALIGNED_D030 on saved failure snapshots."""
from __future__ import annotations
import copy,json,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent; REPO=BASE.parents[2]
if str(BASE) not in sys.path: sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as core, autonomous_driver_abaqus as ab, adaptive_increment_controller as aic

def _cfg(case):
    return core.load_case_config(path=BASE/"autonomous_driver_configs"/{"case2":"case2_consolidated_v32.json","case3":"case3_consolidated_v23.json"}[case])

def _v2_cfg(case):
    cfg=copy.deepcopy(_cfg(case)); l0=float(cfg["l0_mm"])
    cfg["coverage_guard"]["damage_threshold"]=0.30; cfg["coverage_guard"]["band_include_damage_threshold"]=0.30; cfg["coverage_guard"]["hotspot_damage_threshold"]=0.30
    cfg["coverage_guard"]["max_coarse_ahead_enlargements"]=6
    corr=cfg["cycle"]["refinement"]["red_green"]["corridor"]; corr["corridor_bounds_mode"]="full_plate"
    cfg["path_ahead_guard"]["max_ahead_mm"]=28.0*l0; cfg["path_ahead_guard"]["max_tip_jump_mm"]=24.0*l0
    return cfg

def _mesh_state(cfg,s):
    nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; g=cfg["geometry"]
    mm=aic.MeshModel(nodes=nodes,quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]},tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]},n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
    dn={int(x[0]):float(x[1]) for x in s["d_node"]}; de={int(x[0]):float(x[1]) for x in s["d_elem"]}
    st=aic.CommittedState(ext_step=2,remesh_cycle=6,u_ext_mm=float(s.get("u2_mm") or 0.0),u_disp={n:(0.0,0.0) for n in mm.nodes},d_node=dn,d_elem=de,gp_h={},d_lb=dict(dn),d_ub={n:1.0 for n in dn},rf2_kN=float(s.get("rf2_kN") or 0.0),rf2_top_kN=0.0,rf2_bot_kN=0.0,e_elastic_kNmm=0.002,e_fracture_kNmm=0.0007,mesh=mm,cumulative_internal_incs=0)
    return st,mm,dn

class TestV2AlignedD030(unittest.TestCase):
    def test_01_case3_c23_single_node_d0150_no_coverage_block(self):
        cfg=_v2_cfg("case3"); s=json.loads((BASE/"v2_regression_evidence_20261228/c3_c23_att10_snapshot.json").read_text(encoding="utf-8"))
        st,mm,dn=_mesh_state(cfg,s); m=ab.compute_coverage_guard_metrics(mm,dn,None,cfg,tip_xy_mm=s.get("tip_xy_mm")); ev=core.evaluate_coverage_guard(cfg,{"coverage_guard":m})
        self.assertEqual(m["damage_outside_refined_all_nodes"],0)
        self.assertFalse(any(r.startswith("COVERAGE_DAMAGE_OUTSIDE_REFINED") for r in ev["reasons"]),ev["reasons"])

    def test_02_case2_c7_nodes_maxd_02822_no_coverage_block(self):
        cfg=_v2_cfg("case2"); s=json.loads((BASE/"v2_regression_evidence_20261228/c2_c7_att14_snapshot.json").read_text(encoding="utf-8"))
        st,mm,dn=_mesh_state(cfg,s); m=ab.compute_coverage_guard_metrics(mm,dn,None,cfg,tip_xy_mm=s.get("tip_xy_mm")); ev=core.evaluate_coverage_guard(cfg,{"coverage_guard":m})
        self.assertEqual(m["damage_outside_refined_all_nodes"],0)
        self.assertFalse(any(r.startswith("COVERAGE_DAMAGE_OUTSIDE_REFINED") for r in ev["reasons"]),ev["reasons"])

    def test_03_case2_coarse_ahead_17_elements_refinable_envelope(self):
        cfg=_v2_cfg("case2"); l0=float(cfg["l0_mm"])
        s6=json.loads((BASE/"c2_r8_1431700_harvest_20261228/evidence/attempts/cycle06_att05_h1_r3/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
        st,mm,dn=_mesh_state(cfg,s6)
        cinfo=ab.donor_damage_corridor(st,cfg,7); bounds=cinfo["corridor_bounds_mm"]
        # Full-plate + 28*l0 path-ahead envelope must cover x=0.9518 + 4*l0 guard domain.
        self.assertGreaterEqual(bounds["x_hi"],0.9518)
        self.assertGreaterEqual(cfg["path_ahead_guard"]["max_ahead_mm"],24.0*l0+4.0*l0-1e-12)
        self.assertEqual(cinfo.get("corridor_bounds_mode"),"full_plate")
        # Receiver at max allowed enlargement 6 must refine coarse elements around the re-nucleated region.
        ref,info=ab.build_red_green_receiver(st,cfg,7,coverage_enlarge_level=6)
        self.assertTrue(info["donor_h_guard"]["after"]["passed"])
        self.assertLessEqual(info["donor_h_guard"]["after"]["h_max_mm"],0.5*l0+1e-12)
        rm=aic.MeshModel(nodes=ref["nodes"],quads=ref["quads"],tris=ref["tris"],n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=-1.0,slit_a0=0.5)
        near_ref=[]
        for eid,c in list(rm.quads.items())+list(rm.tris.items()):
            cx=sum(rm.nodes[i][0] for i in c)/len(c); cy=sum(rm.nodes[i][1] for i in c)/len(c)
            if 0.92<=cx<=0.96 and 0.60<=cy<=0.67 and ab.element_char_size_mm(rm,eid)<=0.5*l0+1e-12: near_ref.append(eid)
        self.assertGreater(len(near_ref),0)

    def test_04_case2_path_tip_regression_is_re_nucleation_component_not_physical(self):
        cfg=_v2_cfg("case2")
        ev=BASE/"c2_r8_1431700_harvest_20261228/evidence"; hist=json.loads((ev/"full_history.json").read_text(encoding="utf-8")); rows=hist["rows"]
        acc=[r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")][-1]
        rej=[r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")][-1]
        s14=json.loads((ev/"attempts/cycle07_att14_h10_r3/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
        # Rejected solver snapshot has max-x d>=0.5 tip 0.925883 > donor 0.773245; closest-hole 'tip' 0.590812 falsely looks regressed.
        metrics={"tip_x_mm":rej.get("tip_x_mm"),"tip_y_mm":rej.get("tip_y_mm"),"tip_max_x_xy_mm":s14.get("tip_xy_mm")}
        cp=json.loads((ev/"checkpoint.json").read_text(encoding="utf-8")); donor_state={"tip_id":acc["attempt_id"],"tip_x_mm":cp["donor"]["tip_x_mm"],"tip_y_mm":cp["donor"]["tip_y_mm"]}
        out=core.evaluate_path_ahead_guard(cfg,metrics,donor_state)
        self.assertGreater(float(s14["tip_xy_mm"][0]),float(cp["donor"]["tip_x_mm"]))
        self.assertTrue(out["passed"],out["reasons"])

if __name__=="__main__": unittest.main()
