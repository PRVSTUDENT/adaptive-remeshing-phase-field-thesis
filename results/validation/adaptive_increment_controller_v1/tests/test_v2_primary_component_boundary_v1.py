#!/usr/bin/env python3
"""Saved-snapshot regression tests for primary-component tip continuity and boundary receiver envelope."""
from __future__ import annotations
import copy,json,math,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path: sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as core, autonomous_driver_abaqus as ab, adaptive_increment_controller as aic

def _snap_components(s):
    nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}
    dn={int(x[0]):float(x[1]) for x in s["d_node"]}; de={int(x[0]):float(x[1]) for x in s["d_elem"]}
    conn={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}; conn.update({int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]})
    hi={n:d for n,d in dn.items() if d>=0.5}; adj={n:set() for n in hi}
    for e,c in conn.items():
        if de.get(e,0.0)>=0.5 or all(i in hi for i in c):
            g=[i for i in c if i in adj]
            for a in g:
                for b in g:
                    if b!=a: adj[a].add(b)
    seen=set(); comps=[]
    for n in adj:
        if n in seen: continue
        st=[n]; seen.add(n); comp=[]
        while st:
            u=st.pop(); comp.append(u)
            for v in adj[u]:
                if v not in seen: seen.add(v); st.append(v)
        xs=[nodes[i][0] for i in comp]; ys=[nodes[i][1] for i in comp]
        nt=max(comp,key=lambda i:nodes[i][0])
        comps.append({"node_count":len(comp),"bbox_mm":[min(xs),max(xs),min(ys),max(ys)],"max_x_tip_xy_mm":[nodes[nt][0],nodes[nt][1]],"peak_d":max(dn[i] for i in comp)})
    comps.sort(key=lambda c:(-c["node_count"],c["bbox_mm"][0]))
    return nodes,dn,comps

def _cfg(case):
    fn={"case3":"case3_consolidated_v2_d030_v24.json","case2":"case2_consolidated_v2_d030_v33.json"}[case]
    cfg=copy.deepcopy(core.load_case_config(path=BASE/"autonomous_driver_configs"/fn))
    cfg["coverage_guard"]["max_coarse_ahead_enlargements"]=8
    l0=float(cfg["l0_mm"]); cfg["path_ahead_guard"]["max_ahead_mm"]=36.0*l0
    return cfg

def _cfg_with_step0_fresh_like(case):
    fn={"case3":"case3_consolidated_v2_d030_v24.json","case2":"case2_consolidated_v2_d030_v33.json"}[case]
    return copy.deepcopy(core.load_case_config(path=BASE/"autonomous_driver_configs"/fn))

class TestPrimaryBoundary(unittest.TestCase):
    def test_01_case3_c26_secondary_component_not_tip_jump(self):
        ev=BASE/"c3_r9_1431836_harvest_20261229/evidence"
        s=json.loads((ev/"attempts/cycle26_att06_h3_r8/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
        nodes,dn,comps=_snap_components(s)
        donor={"tip_x_mm":35.528198023,"tip_y_mm":62.685797684,"tip_max_x_mm":35.528198023}
        metrics={"tip_x_mm":46.950433294,"tip_y_mm":51.623295305,"tip_max_x_xy_mm":s.get("tip_xy_mm"),"d_ge05_components":comps}
        out=core.evaluate_path_ahead_guard(_cfg("case3"),metrics,donor)
        self.assertEqual(len(comps),2)
        self.assertEqual(max(comps,key=lambda c:c["node_count"])["node_count"],4636)
        self.assertTrue(out["passed"],out["reasons"])
        self.assertLess(abs(out.get("attempt_primary_tip_x_mm",999)-35.528198023),1e-5)

    def test_02_case2_att8_primary_component_and_boundary_envelope(self):
        ev=BASE/"c2_r9_1431837_harvest_20261229/evidence"; cfg=_cfg("case2"); l0=float(cfg["l0_mm"])
        s8=json.loads((ev/"attempts/cycle07_att08_h1_r4/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
        nodes,dn,comps=_snap_components(s8)
        donor={"tip_x_mm":0.59081229816,"tip_y_mm":0.56939717621,"tip_max_x_mm":0.59081229816}
        metrics={"tip_x_mm":0.59081229816,"tip_y_mm":0.56939717621,"tip_max_x_xy_mm":s8.get("tip_xy_mm"),"d_ge05_components":comps}
        out=core.evaluate_path_ahead_guard(cfg,metrics,donor)
        self.assertTrue(out["passed"],out["reasons"])
        self.assertLess(abs(out.get("attempt_primary_tip_x_mm",999)-0.608249),1e-4)
        s6=json.loads((ev/"attempts/cycle06_att05_h1_r3/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
        st,_mm,_dn=_state(cfg,s6)
        cinfo=ab.donor_damage_corridor(st,cfg,7); self.assertGreaterEqual(cinfo["corridor_bounds_mm"]["x_hi"],0.998)
        ref,info=ab.build_red_green_receiver(st,cfg,7,coverage_enlarge_level=8)
        self.assertTrue(info["donor_h_guard"]["after"]["passed"])
        self.assertLessEqual(info["donor_h_guard"]["after"]["h_max_mm"],0.5*l0+1e-12)
        rm=aic.MeshModel(nodes=ref["nodes"],quads=ref["quads"],tris=ref["tris"],n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=-1.0,slit_a0=0.5)
        near=[]
        for eid,c in list(rm.quads.items())+list(rm.tris.items()):
            cx=sum(rm.nodes[i][0] for i in c)/len(c); cy=sum(rm.nodes[i][1] for i in c)/len(c)
            if 0.988<=cx<=1.0+1e-9 and 0.61<=cy<=0.65 and ab.element_char_size_mm(rm,eid)<=0.5*l0+1e-12: near.append(eid)
        self.assertGreater(len(near),0)

def _state(cfg,s):
    nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; g=cfg["geometry"]
    mm=aic.MeshModel(nodes=nodes,quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]},tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]},n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
    dn={int(x[0]):float(x[1]) for x in s["d_node"]}; de={int(x[0]):float(x[1]) for x in s["d_elem"]}
    st=aic.CommittedState(ext_step=2,remesh_cycle=6,u_ext_mm=float(s.get("u2_mm") or 0.0),u_disp={n:(0.0,0.0) for n in mm.nodes},d_node=dn,d_elem=de,gp_h={},d_lb=dict(dn),d_ub={n:1.0 for n in dn},rf2_kN=float(s.get("rf2_kN") or 0.0),rf2_top_kN=0.0,rf2_bot_kN=0.0,e_elastic_kNmm=0.002,e_fracture_kNmm=0.0007,mesh=mm,cumulative_internal_incs=0)
    return st,mm,dn

if __name__=="__main__": unittest.main()
