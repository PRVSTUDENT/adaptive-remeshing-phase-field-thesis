#!/usr/bin/env python3
"""Consolidated guard/receiver framework v1 regression tests on saved Case2/3/4 snapshots."""
from __future__ import annotations
import copy, json, math, sys, tempfile, unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent; REPO=BASE.parents[2]
if str(BASE) not in sys.path: sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as core
import autonomous_driver_abaqus as ab
import adaptive_increment_controller as aic
from PIL import Image

def _cfg(case):
    name={"case1":"case1_consolidated_v24.json","case2":"case2_consolidated_v32.json","case3":"case3_consolidated_v23.json","case4":"case4_consolidated_v24.json"}[case]
    return core.load_case_config(path=BASE/"autonomous_driver_configs"/name)

def _snap(rel):
    return json.loads((BASE/rel).read_text(encoding="utf-8"))

def _mesh_state(cfg,s):
    nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}
    g=cfg["geometry"]
    mm=aic.MeshModel(nodes=nodes,quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]},
                     tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]},
                     n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],
                     slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
    return mm

class TestConsolidatedDomain(unittest.TestCase):
    def test_01_all_four_configs_consistent(self):
        for case in ("case1","case2","case3","case4"):
            cfg=_cfg(case); cg=cfg["coverage_guard"]; hg=cfg["donor_h_guard"]; rg=cfg["cycle"]["refinement"]["red_green"]; corr=rg["corridor"]; l0=float(cfg["l0_mm"]); pb=[float(x) for x in cfg["geometry"]["plate_bounds"]]
            self.assertEqual(cg["damage_threshold"],0.15); self.assertEqual(cg["band_include_damage_threshold"],0.15)
            self.assertEqual(cg["hotspot_damage_threshold"],0.30); self.assertEqual(cg["refined_h_over_l0"],0.5); self.assertEqual(hg["max_h_over_l0"],0.5)
            self.assertEqual(cg["ahead_h_guard_l0"],4.0); self.assertGreaterEqual(hg["eval_radius_l0_mult"],cg["ahead_h_guard_l0"])
            self.assertGreaterEqual(hg["refine_radius_l0_mult"],hg["eval_radius_l0_mult"])
            self.assertEqual(cg["max_coarse_ahead_enlargements"],3); self.assertEqual(cg["max_coverage_halvings"],10)
            self.assertEqual(cg["coarse_ahead_policy"],"enlarge_path_ahead_retry")
            self.assertTrue(cg["exclude_plate_boundary_low_damage"]); self.assertEqual(cg["plate_boundary_exclude_max_d"],0.30)
            self.assertEqual([corr["corridor_x_min_mm"],corr["corridor_x_max_mm"],corr["corridor_y_min_mm"],corr["corridor_y_max_mm"]],pb)
            self.assertGreaterEqual(corr["tip_ahead_mm"],4.0*l0); self.assertGreaterEqual(corr["tip_ahead_mm"],float(cfg["path_ahead_guard"]["max_ahead_mm"]))
            self.assertGreaterEqual(corr["half_height_mm"],6.0*l0); self.assertGreaterEqual(corr["wake_back_mm"],0.3*l0-1e-12)
            self.assertEqual(rg["allowed_max_level"],8); self.assertEqual(rg["max_refinement_iterations"],8); self.assertTrue(rg["enforce_donor_h_le_l0_half"])
            ref=cfg["cycle"]["refinement"]
            self.assertNotIn("cavity",ref)
            self.assertEqual(ref["multi_hotspot"]["guard_margin_l0_mult"],2.0)
            self.assertEqual(ref["multi_hotspot"]["disc_radius_l0_mult"],6.0)
            self.assertEqual(ref["multi_hotspot"]["gradual_ring_count"],2)
            self.assertTrue(ref["final_stage_band"]["enabled"])
            self.assertEqual(ref["final_stage_band"]["h_limit_over_l0"],0.5)
            self.assertEqual(cfg["cycle"]["iteration_cap"],100); self.assertEqual(cfg["cycle"]["max_cycles"],80); self.assertEqual(cfg["cycle"]["max_halvings"],3)
            self.assertEqual(cfg["cycle"]["u2_hold_compare_tol_mm"],1e-8); self.assertEqual(cfg["cycle"]["severance"]["rf2_fraction_of_peak"],0.05)

class TestSavedSnapshotRegressions(unittest.TestCase):
    def test_02_case2_r5_c3_receiver_refines_corridor_and_passes_h_guard(self):
        cfg=_cfg("case2"); s=_snap("c2_r5_1431691_harvest_20261227/evidence/attempts/cycle02_att03_h0/mesh_damage_snapshot.json")
        mm=_mesh_state(cfg,s); dn={int(x[0]):float(x[1]) for x in s["d_node"]}; de={int(x[0]):float(x[1]) for x in s["d_elem"]}
        st=aic.CommittedState(ext_step=2,remesh_cycle=2,u_ext_mm=0.0054651429,u_disp={n:(0.0,0.0) for n in mm.nodes},d_node=dn,d_elem=de,gp_h={},d_lb=dict(dn),d_ub={n:1.0 for n in dn},rf2_kN=0.49761119,rf2_top_kN=0.49761119,rf2_bot_kN=-0.49761119,e_elastic_kNmm=1.0,e_fracture_kNmm=1e-5,mesh=mm,cumulative_internal_incs=0)
        ref,info=ab.build_red_green_receiver(st,cfg,3,coverage_enlarge_level=0)
        self.assertTrue(info["donor_h_guard"]["after"]["passed"])
        self.assertLessEqual(info["donor_h_guard"]["after"]["h_max_mm"],0.5*float(cfg["l0_mm"])+1e-12)
        self.assertTrue(all(x["untouched"] for x in ref["hole_checks"]))
        self.assertLessEqual(info["corridor_bounds_mm"]["x_hi"] if "corridor_bounds_mm" in info else float("inf"),float(cfg["geometry"]["plate_bounds"][1])+1e-9)
        # No invariant guard node outside replacable corridor: band threshold equals guard threshold.
        self.assertEqual(cfg["coverage_guard"]["band_include_damage_threshold"],cfg["coverage_guard"]["damage_threshold"])

    def test_03_case3_r6_right_rim_snapshot_nodes_are_receiver_band_centers(self):
        cfg=_cfg("case3"); s16=_snap("c3_r6_1431623_harvest_20261227/evidence/attempts/cycle16_att01_h0_r6/mesh_damage_snapshot.json")
        s17=_snap("c3_r6_1431623_harvest_20261227/evidence/attempts/cycle17_att09_h8_r6/mesh_damage_snapshot.json")
        mm=_mesh_state(cfg,s16); dn={int(x[0]):float(x[1]) for x in s16["d_node"]}; de={int(x[0]):float(x[1]) for x in s16["d_elem"]}
        st=aic.CommittedState(ext_step=2,remesh_cycle=16,u_ext_mm=0.15575595,u_disp={n:(0.0,0.0) for n in mm.nodes},d_node=dn,d_elem=de,gp_h={},d_lb=dict(dn),d_ub={n:1.0 for n in dn},rf2_kN=1.670192,rf2_top_kN=1.670192,rf2_bot_kN=-1.670192,e_elastic_kNmm=1.0,e_fracture_kNmm=1e-5,mesh=mm,cumulative_internal_incs=0)
        centers=ab.h_guard_band_centers(st,(35.528198,62.685798),damage_node_threshold=float(cfg["coverage_guard"]["band_include_damage_threshold"]))
        centers05=ab.h_guard_band_centers(st,(35.528198,62.685798),damage_node_threshold=0.5)
        near=lambda cs: sum(1 for x,y in cs if 45.5<=x<=48.0 and 48.5<=y<=53.0)
        self.assertGreater(near(centers),0); self.assertEqual(near(centers05),0)
        # c17 saved snapshot: six interior right-rim nodes are outside refined, NOT boundary-exempted, and all are d>=0.15 centers.
        m=ab.compute_coverage_guard_metrics(_mesh_state(cfg,s17),{int(x[0]):float(x[1]) for x in s17["d_node"]},None,cfg,tip_xy_mm=s17["tip_xy_mm"])
        self.assertGreaterEqual(m["damage_outside_refined_all_nodes"],6)
        self.assertEqual(m["damage_plate_boundary_low_d_excluded_nodes"],0)
        d17={int(x[0]):float(x[1]) for x in s17["d_node"]}; nodes17={int(n[0]):(float(n[1]),float(n[2])) for n in s17["nodes"]}
        hurt=[(nodes17[n],d) for n,d in d17.items() if n in nodes17 and d>=0.15 and math.hypot(nodes17[n][0]-36.5,nodes17[n][1]-51)<=11.0 and any(abs(nodes17[n][0]-x)<1e-9 and abs(nodes17[n][1]-y)<1e-9 for x,y in centers)]
        self.assertGreaterEqual(len(hurt),6)

    def test_04_case4_and_case2_outer_boundary_low_damage_exemptions_recorded(self):
        for case,rel,node in (("case4","c4_r3_1431580_harvest_20261227/evidence/attempts/cycle10_att11_h10/mesh_damage_snapshot.json",105),("case2","c2_r4_1431619_harvest_20261227/evidence/attempts/cycle17_att09_h5_r3/mesh_damage_snapshot.json",74)):
            cfg=_cfg(case); s=_snap(rel); m=ab.compute_coverage_guard_metrics(_mesh_state(cfg,s),{int(x[0]):float(x[1]) for x in s["d_node"]},None,cfg,tip_xy_mm=s["tip_xy_mm"])
            self.assertEqual(m["damage_outside_refined_all_nodes"],0)
            self.assertEqual(m["damage_plate_boundary_low_d_excluded_nodes"],1)
            self.assertEqual(m["damage_plate_boundary_low_d_excluded_node_ids"],[node])
            self.assertLess(m["damage_plate_boundary_low_d_excluded_max_d"],0.30)
            self.assertTrue(m["damage_plate_boundary_exclusion_enabled"])

class TestCheckpointInheritanceAssertion(unittest.TestCase):
    def test_05_missing_checkpoint_fails_loudly(self):
        cfg=copy.deepcopy(_cfg("case2"))
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(RuntimeError,"RESUME_CHECKPOINT_MISSING"):
                core.assert_resume_checkpoint(Path(td),cfg)

    def test_06_checkpoint_cycle_and_case_identity(self):
        cfg=copy.deepcopy(_cfg("case2")); target=int(cfg["cycle"]["rollback"]["resume_from_accepted_cycle"])
        with tempfile.TemporaryDirectory() as td:
            td=Path(td); cp={"schema":core.CHECKPOINT_SCHEMA,"case_id":"case2","accepted_cycles":target-1}
            (td/"checkpoint.json").write_text(json.dumps(cp),encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError,"RESUME_CHECKPOINT_CYCLE_INVALID"):
                core.assert_resume_checkpoint(td,cfg)
            cp["accepted_cycles"]=target; (td/"checkpoint.json").write_text(json.dumps(cp),encoding="utf-8")
            self.assertEqual(core.assert_resume_checkpoint(td,cfg)["accepted_cycles"],target)
            cp["case_id"]="case3"; (td/"checkpoint.json").write_text(json.dumps(cp),encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError,"RESUME_CHECKPOINT_CASE_MISMATCH"):
                core.assert_resume_checkpoint(td,cfg)
        cfg2=copy.deepcopy(cfg); cfg2["cycle"]["rollback"].pop("resume_from_accepted_cycle",None)
        with tempfile.TemporaryDirectory() as td:
            self.assertIsNone(core.assert_resume_checkpoint(Path(td),cfg2))

if __name__=="__main__":
    unittest.main()
