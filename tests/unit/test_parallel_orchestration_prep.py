"""Mock-only tests for the prep orchestration state machine.

Zero Abaqus/PBS/HPC/physical assemblies. Model: muse-ember-1.1 (free).
"""
from project_coordination.parallel_orchestration_prep.cycle_orchestration import (
    CycleOrchestrator, CycleRecord, Residuals, State)

PASS_AUDIT = {"feasible": True, "h15_preserved": True, "no_healing": True,
              "repeatability_pass": True, "force_continuity_pass": True,
              "energy_continuity_pass": True, "checkpoint_hash_verified": True}
GOOD = Residuals(1e-12, 2e-12, 3e-12)
BAD = Residuals(1e-12, 5e-7, 4e-7)


def _orch(remesh_indicated=True, fwd=GOOD, reeq=GOOD, audit_ok=True):
    rec = CycleRecord(cycle_index=1, load_target=0.0463, mesh_id="mock")
    steps = dict(
        advance_load=lambda r: None,
        solve_forward=lambda r: (fwd, PASS_AUDIT),
        eval_f1852=lambda r: remesh_indicated,
        remesh=lambda r: None,
        transfer=lambda r: None,
        reequilibrate=lambda r: (reeq, PASS_AUDIT),
        audit=lambda r: audit_ok,
    )
    return CycleOrchestrator(**steps), rec


def test_synthetic_pass_cycle_commits():
    orch, rec = _orch()
    orch.run_cycle(rec)
    assert rec.committed is True
    assert orch.state is State.DONE
    assert rec.forward_residuals.combined <= 1e-10
    assert rec.reequil_residuals.combined <= 1e-10


def test_forward_gate_failure_rolls_back():
    orch, rec = _orch(fwd=BAD)
    orch.run_cycle(rec)
    assert rec.committed is False
    assert orch.state is State.REVIEW
    assert "rollback" in " ".join(rec.transitions)


def test_reequil_gate_failure_rolls_back():
    orch, rec = _orch(reeq=BAD)
    orch.run_cycle(rec)
    assert rec.committed is False
    assert orch.state is State.REVIEW


def test_transfer_audit_failure_rolls_back():
    orch, rec = _orch(audit_ok=False)
    orch.run_cycle(rec)
    assert rec.committed is False
    assert orch.state is State.REVIEW


def test_checkpoint_hash_mismatch_stops():
    # Simulated hash-mismatch guard: audit callable raises -> rollback path.
    orch, rec = _orch()
    def boom(r):
        raise RuntimeError("checkpoint hash mismatch")
    orch.audit = boom
    orch.run_cycle(rec)
    assert rec.committed is False
    assert orch.state is State.REVIEW


def test_missing_force_energy_hash_flags_rollback():
    orch, rec = _orch()
    def _solve(r):
        return GOOD, {"feasible": True, "h15_preserved": True, "no_healing": True,
                      "repeatability_pass": True}  # force/energy/hash MISSING
    orch.solve_forward = _solve
    orch.run_cycle(rec)
    assert rec.committed is False
    assert orch.state is State.REVIEW


def test_three_consecutive_cycles_sequence():
    orch, rec1 = _orch()
    orch.run_cycle(rec1)
    assert rec1.committed and orch.state is State.DONE
    for idx in (2, 3):
        rec = CycleRecord(cycle_index=idx, load_target=0.0463, mesh_id="mock")
        assert orch.state is State.DONE
        # Next cycle re-enters from accepted donor state.
        orch.state = State.ACCEPTED
        orch.run_cycle(rec)
        assert rec.committed is True
