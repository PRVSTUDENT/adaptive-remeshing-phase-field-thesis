#!/usr/bin/env python3
"""Regression test: generic fresh Step-0 supports annuli-only mode for Case4."""
from __future__ import annotations
import copy,json,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent; REPO=BASE.parents[2]; sys.path.insert(0,str(BASE)); sys.path.insert(0,str(REPO/"results/validation/cross_benchmark_resolution_v2"))
import autonomous_driver_v1 as core, fresh_start_step0 as fs0

class TestFreshStep0AnnuliOnly(unittest.TestCase):
    def test_01_disc_disabled_refines_annuli_only_without_notch_disc(self):
        cfg=copy.deepcopy(json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_fresh_r1.json").read_text()))
        s0=cfg["coarse_donor"]["fresh_start_step0"]; s0["enabled"]=True; s0["disc_enabled"]=False
        cfg["coarse_donor"]["fresh_start_step0"]=s0
        core.validate_case_config(cfg)
        base_deck=REPO/s0["initial_coarse_deck_rel"]
        audit,nodes,quads,tris,top,bot,pin,spec=fs0.generate_step0_mesh(cfg,base_deck)
        self.assertFalse(audit.get("disc_enabled",True))
        self.assertEqual(audit["disc_elems"],0)
        self.assertGreater(audit["annulus_elems"],0)
        self.assertLessEqual(audit["annulus_max_h_sqrt_area_mm"],audit["h_limit_mm"]+1e-9)
        self.assertGreater(audit["base_nphys"],0)
        self.assertGreater(audit["nphys"],audit["base_nphys"])

if __name__=="__main__": unittest.main()
