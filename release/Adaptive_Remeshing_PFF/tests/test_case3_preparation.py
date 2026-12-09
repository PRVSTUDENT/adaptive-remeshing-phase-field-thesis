"""Synthetic Case 3 donor-to-candidate integration checks, not solver evidence."""
import hashlib
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from case3_donor import load_case3_donor
from case3_preparation import prepare_case3_candidate

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()

class Case3PreparationTests(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    self.deck=self.root/'donor.inp';self.state=self.root/'donor.npz'
    self.deck.write_text('*NODE\n1,0,0\n2,1,0\n3,1,1\n4,0,1\n999999,2,2\n*ELEMENT, TYPE=U11\n1,1,2,3,4\n*NSET, NSET=N_LOWER_HOLE\n1,2\n*NSET, NSET=N_UPPER_HOLE\n3,4\n*NSET, NSET=N_RP\n999999\n*EQUATION\n2\n3,2,1,999999,2,-1\n*EQUATION\n2\n4,2,1,999999,2,-1\n',encoding='utf-8')
    self.arrays={'all_nids':np.array([1,2,3,4,999999]),'phase_nids':np.array([1,2,3,4]),'gp_eids':np.array([1,1,1,1]),'gp_kpts':np.array([1,2,3,4]),'u_term':np.array([[0,0],[0,0],[0,.1],[0,.1],[0,.1]]),'d_term':np.ones(4),'lb_term':np.ones(4),'lam_term':np.zeros(4),'h_term':np.ones(4),'terminal_step':np.array(1),'terminal_increment':np.array(1),'terminal_u2_mm':np.array(.1),'terminal_rf2_kN':np.array(1.)}
    np.savez(self.state,**self.arrays)
    self.check={'expected_inp_sha256':digest(self.deck),'expected_npz_sha256':digest(self.state),'expected_step':1,'expected_increment':1}
    self.options={'uel_path':ROOT/'uel/f42_mixed_uel_v3_r2_incr_u.for','props_mat':(.285,.00228,210.,.3,1e-7),'h_bg_mm':2.,'max_levels':1,'bin_size':1.,'slit_y':-10.,'slit_a0':-10.,'causal_halo_radius_mm':0.,'halo_h_target_mm':None,'delta_u2_mm':.01,'advance_inc_limit':800,'riks_init_arc':.02,'riks_max_arc':.01,'multiplier_policy':'zero_reset_recorded_case3','heading':'synthetic software check'}
 def tearDown(self):self.tmp.cleanup()
 def test_checkpoint_to_candidate_is_explicitly_unaccepted(self):
    out=self.root/'candidate.inp';result=prepare_case3_candidate(self.deck,self.state,out,**self.check,**self.options)
    self.assertEqual(result['status'],'CANDIDATE_NOT_SCIENTIFICALLY_ACCEPTED');self.assertEqual((result['donor_elements'],result['receiver_elements']),(1,4));self.assertEqual(result['history_audit']['n_total_gps'],16);self.assertEqual(result['history_audit']['fallback_total_count'],0);self.assertTrue(out.is_file());self.assertTrue(any('Hold' in p for p in result['pending']))
 def test_wrong_hash_or_cutoff_rejected(self):
    bad=dict(self.check);bad['expected_npz_sha256']='0'*64
    with self.assertRaises(ValueError):load_case3_donor(str(self.deck),str(self.state),**bad)
    bad=dict(self.check);bad['expected_increment']=2
    with self.assertRaises(ValueError):load_case3_donor(str(self.deck),str(self.state),**bad)
 def test_duplicate_gp_rejected_even_when_hash_matches(self):
    self.arrays['gp_kpts']=np.array([1,2,3,3]);np.savez(self.state,**self.arrays);self.check['expected_npz_sha256']=digest(self.state)
    with self.assertRaises(ValueError):load_case3_donor(str(self.deck),str(self.state),**self.check)
 def test_failed_sampled_audit_prevents_deck(self):
    out=self.root/'candidate.inp'
    with mock.patch('case3_preparation.audit_lower_bound_against_donor_damage',side_effect=ValueError('sampled healing')):
        with self.assertRaises(ValueError):prepare_case3_candidate(self.deck,self.state,out,**self.check,**self.options)
    self.assertFalse(out.exists())
 def test_reset_policy_must_be_explicit(self):
    self.options['multiplier_policy']='unknown';out=self.root/'candidate.inp'
    with self.assertRaises(ValueError):prepare_case3_candidate(self.deck,self.state,out,**self.check,**self.options)
    self.assertFalse(out.exists())
if __name__=='__main__':unittest.main()
