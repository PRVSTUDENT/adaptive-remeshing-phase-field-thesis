import sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(BASE))
import autonomous_driver_abaqus as ab
class TestU2HoldTolerance(unittest.TestCase):
    def test_reported_rounding_mismatch_allowed(self):
        self.assertTrue(ab.u2_hold_not_below_accepted(0.10575595,0.105755951))
    def test_real_rollback_rejected(self):
        self.assertFalse(ab.u2_hold_not_below_accepted(0.09325595,0.105755951))
    def test_exact_hold_allowed(self):
        self.assertTrue(ab.u2_hold_not_below_accepted(0.105755951,0.105755951))
if __name__=="__main__": unittest.main()
