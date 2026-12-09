"""Synthetic software checks; these are not scientific acceptance results."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from receiver_transfer import prepare_receiver_state

class ReceiverPreparationTests(unittest.TestCase):
    def setUp(self):
        self.nodes={1:(0.,0.),2:(1.,0.),3:(1.,1.),4:(0.,1.)}
        self.quads={1:(1,2,3,4)}
        self.u={i:(xy[0],2*xy[1]) for i,xy in self.nodes.items()}
        self.d={i:1. for i in self.nodes}
        self.lb={i:1. for i in self.nodes}
        self.h={(1,k):2. for k in range(1,5)}
        self.kw={'slit_y':-10.,'slit_a0':-10.,'l0_mm':.285,'h_bg_mm':2.,'max_levels':1,'bin_size':1.}
    def call(self):
        return prepare_receiver_state(self.nodes,self.quads,{},self.u,self.d,self.lb,self.h,**self.kw)
    def test_refined_receiver_and_constant_history(self):
        out=self.call();r=out['receiver']
        self.assertEqual(out['status'],'PREPARED_NOT_SCIENTIFICALLY_ACCEPTED')
        self.assertEqual(len(r['quads']),4)
        self.assertEqual(len(out['history']),16)
        self.assertTrue(all(abs(v-2.)<1e-12 for v in out['history'].values()))
        self.assertEqual(out['history_audit']['fallback_total_count'],0)
        self.assertTrue(any('Hold' in s for s in out['pending']))
        for nid,(x,y) in r['nodes'].items():
            self.assertAlmostEqual(r['u_by_nid'][nid][0],x)
            self.assertAlmostEqual(r['u_by_nid'][nid][1],2*y)
    def test_missing_damage_fails_before_mapping(self):
        del self.d[1]
        with self.assertRaises(ValueError):self.call()
    def test_missing_history_fails(self):
        del self.h[(1,1)]
        with self.assertRaises((ValueError,KeyError)):self.call()
    def test_invalid_budget_or_numerics_fail(self):
        for key,value in [('max_levels',0),('bin_size',0),('l0_mm',float('nan'))]:
            old=self.kw[key];self.kw[key]=value
            with self.assertRaises(ValueError):self.call()
            self.kw[key]=old
if __name__=='__main__':unittest.main()
