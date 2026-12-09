"""Synthetic checks of recorded mapping-energy measurement, not acceptance."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from case3_mapping_energy import measure_mapping_energy

class Case3MappingEnergyTests(unittest.TestCase):
 def test_identical_mesh_constant_damage_has_expected_energy(self):
    n={1:(0.,0.),2:(1.,0.),3:(1.,1.),4:(0.,1.)};q={1:(1,2,3,4)};u={i:(0.,0.) for i in n};d={i:.5 for i in n};lam={i:0. for i in n};h={(1,i):0. for i in range(1,5)}
    donor={'mesh':{'nodes':n,'quads':q,'tris':{}},'u_by_nid':u,'d_by_nid':d,'lb_by_nid':d,'lam_by_nid':lam,'h_gp':h};receiver={'nodes':n,'quads':q,'tris':{},'u_by_nid':u,'lb_by_nid':d,'h_gp':h}
    result=measure_mapping_energy(donor,receiver,(.285,.00228,210.,.3,1e-7))
    self.assertEqual(result['status'],'MEASURED_NOT_SCIENTIFIC_ACCEPTANCE');self.assertEqual(result['issue'],'CASE3-ENERGY-01 OPEN');self.assertAlmostEqual(result['difference_kNmm'],0.);self.assertAlmostEqual(result['donor']['e_fracture_kNmm'],.00228*.5*.25/.285)
if __name__=='__main__':unittest.main()
