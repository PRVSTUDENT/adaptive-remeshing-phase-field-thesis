"""Synthetic deck-interface checks; no solver or scientific acceptance."""
import sys
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from case3_deck_candidate import write_candidate

class Case3DeckCandidateTests(unittest.TestCase):
    def setUp(self):
        self.uel=ROOT/'uel/f42_mixed_uel_v3_r2_incr_u.for'
        self.nodes={1:(0.,0.),2:(1.,0.),3:(1.,1.),4:(0.,1.),5:(2.,2.)}
        self.receiver={'nodes':self.nodes,'quads':{1:(1,2,3,4)},'tris':{},'nsets':{'N_LOWER_HOLE':[1,2],'N_UPPER_HOLE':[3,4],'N_RP':[5]},'equations':[[(3,2,1.),(5,2,-1.)],[(4,2,1.),(5,2,-1.)]]}
        self.kw={'uel_path':self.uel,'receiver':self.receiver,'props_mat':(.285,.00228,210.,.3,1e-7),'h_init':{(1,i):.25 for i in range(1,5)},'u_base':{1:(0.,0.),2:(0.,0.),3:(0.,.1),4:(0.,.1),5:(0.,.1)},'d_base':{i:.2 for i in range(1,5)},'lower_bound':{i:.2 for i in range(1,5)},'upper_bound':{i:1. for i in range(1,5)},'lambda_base':{i:0. for i in range(1,5)},'hold_u2_mm':.1,'delta_u2_mm':.01,'advance_inc_limit':800,'riks_init_arc':.02,'riks_max_arc':.01,'heading':'synthetic software check'}
    def test_candidate_has_hold_advance_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'receiver.inp';res=write_candidate(path,**self.kw)
            self.assertEqual(res['status'],'CANDIDATE_NOT_SCIENTIFICALLY_ACCEPTED')
            text=path.read_text(encoding='utf-8');self.assertIn('*STEP, NAME=Step-1-Hold',text);self.assertIn('*STEP, NAME=Step-2-Advance',text);self.assertIn('*STATIC, RIKS',text)
            original=path.read_bytes()
            with self.assertRaises(FileExistsError):write_candidate(path,**self.kw)
            self.assertEqual(path.read_bytes(),original)
    def test_missing_boundary_or_internal_state_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            self.receiver['nsets']['N_RP']=[]
            with self.assertRaises(ValueError):write_candidate(Path(td)/'missing.inp',**self.kw)
            self.receiver['nsets']['N_RP']=[5];del self.kw['lambda_base'][1]
            with self.assertRaises(ValueError):write_candidate(Path(td)/'missing.inp',**self.kw)
    def test_wrong_uel_and_invalid_bounds_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);wrong=root/'wrong.for';wrong.write_text('wrong');self.kw['uel_path']=wrong
            with self.assertRaises(ValueError):write_candidate(root/'wrong.inp',**self.kw)
            self.kw['uel_path']=self.uel;self.kw['lower_bound'][1]=-0.1
            with self.assertRaises(ValueError):write_candidate(root/'invalid.inp',**self.kw)
            self.assertFalse((root/'invalid.inp').exists())
if __name__=='__main__':unittest.main()
