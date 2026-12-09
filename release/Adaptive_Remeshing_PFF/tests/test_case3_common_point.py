"""Synthetic checks for recorded sampled no-healing audit; not solver evidence."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from case3_common_point import audit_lower_bound_against_donor_damage

class Case3CommonPointTests(unittest.TestCase):
 def setUp(self):
    n={1:(0.,0.),2:(1.,0.),3:(1.,1.),4:(0.,1.)};q={1:(1,2,3,4)}
    self.donor={'nodes':n,'quads':q,'tris':{},'d_by_nid':{i:.7 for i in n}}
    self.receiver={'nodes':dict(n),'quads':dict(q),'tris':{},'lb_by_nid':{i:.7 for i in n}}
 def test_no_healing_pass_is_explicitly_offline(self):
    r=audit_lower_bound_against_donor_damage(self.donor,self.receiver)
    self.assertEqual(r['status'],'OFFLINE_SAMPLED_NO_HEALING_PASS_NOT_SOLVER_ACCEPTANCE');self.assertEqual(r['audit']['overall_violation_count'],0)
 def test_healing_fails(self):
    self.receiver['lb_by_nid']={i:.6 for i in self.receiver['nodes']}
    with self.assertRaises(ValueError):audit_lower_bound_against_donor_damage(self.donor,self.receiver)
 def test_nonfinite_damage_fails(self):
    self.donor['d_by_nid'][1]=float('nan')
    with self.assertRaises(ValueError):audit_lower_bound_against_donor_damage(self.donor,self.receiver)
 def test_missing_domain_coverage_fails(self):
    self.receiver['nodes']={i:(xy[0]+10,xy[1]+10) for i,xy in self.receiver['nodes'].items()}
    with self.assertRaises(ValueError):audit_lower_bound_against_donor_damage(self.donor,self.receiver)
if __name__=='__main__':unittest.main()
