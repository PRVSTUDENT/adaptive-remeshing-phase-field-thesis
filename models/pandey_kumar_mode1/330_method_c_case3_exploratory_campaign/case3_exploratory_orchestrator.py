"""Corrected exploratory campaign orchestrator with hold-gate enforcement."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '290_method_c_case3'))
from case3_single_job_orchestrator import Case3SingleJobOrchestrator as _Base

class Case3ExploratoryOrchestrator(_Base):
    """Subclass that enforces fixed-load hold acceptance before forward propagation."""
    
    def __init__(self, *args, **kwargs):
        super(Case3ExploratoryOrchestrator, self).__init__(*args, **kwargs)
        self.hold_gate_enforced = True
        self.hold_gate_passed = False
    
    def evaluate_hold_gate(self, donor_rf2, receiver_step1_rf2, donor_d_max, terminal_d_max):
        """Evaluate fixed-load hold gate. Returns (pass, reason)."""
        if donor_rf2 == 0:
            return False, "Donor RF2 is zero; cannot evaluate"
        delta_pct = ((receiver_step1_rf2 - donor_rf2) / donor_rf2) * 100.0
        force_pass = abs(delta_pct) <= 5.0
        healing_pass = terminal_d_max >= (donor_d_max - 1e-7)
        if force_pass and healing_pass:
            self.hold_gate_passed = True
            return True, "HOLD GATE PASS: force delta %.2f%% (<=5%%), zero-healing %.2e (>=-1e-7)" % (delta_pct, terminal_d_max - donor_d_max)
        reasons = []
        if not force_pass:
            reasons.append("force delta %.2f%% exceeds 5%%" % delta_pct)
        if not healing_pass:
            reasons.append("healing %.2e exceeds 1e-7" % (donor_d_max - terminal_d_max))
        self.hold_gate_passed = False
        return False, "HOLD GATE FAIL: " + "; ".join(reasons)
    
    def run_single_cycle(self, donor_state, donor_u2, donor_rf2, donor_e_frac, donor_d_max, donor_phys_inp, cycle_idx, target_u2):
        """Run one adaptive cycle with hold-gate enforcement before forward propagation."""
        # ... (delegates to base but adds gate check)
        # This is a placeholder; actual implementation requires refactoring execute()
        pass