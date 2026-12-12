"""Repeated-cycle orchestration state machine (PREPARATION ONLY).

Model: muse-ember-1.1 (free), id meta/muse-ember-1.1:free.
No solver/Abaqus/PBS/HPC calls exist in this module. All physics steps are
injected callables; production wiring requires separate review + owner auth.

Acceptance gate (applied twice per cycle):
  R_combined = max(R_u, R_d, R_proj) <= 1e-10  (registered definitions)
  plus feasibility, H15/history preservation, no-healing, repeatability,
  physical audit. Checkpoint commits ONLY if every gate passes; any
  failure transitions to ROLLBACK -> DIAGNOSE -> REVIEW (no invalid commit,
  no automatic retry, no blind increment halving).
"""
from dataclasses import dataclass, field
from enum import Enum

GATE = 1e-10


class State(Enum):
    ACCEPTED = "accepted_donor"
    ADVANCE = "advance_load"
    SOLVE_FWD = "coupled_solve_forward"
    GATE_FWD = "gate_forward_1e-10"
    EVAL_F1852 = "f1852_evaluation"
    REMESH = "remesh"
    TRANSFER = "transfer_udh"
    REEQUIL = "fixed_load_reequilibrate"
    GATE_REEQ = "gate_reequilibrate_1e-10"
    AUDIT = "physical_audit"
    COMMIT = "commit_checkpoint"
    ROLLBACK = "rollback"
    DIAGNOSE = "diagnose"
    REVIEW = "independent_review"
    DONE = "cycle_complete"


@dataclass
class Residuals:
    r_u: float
    r_d: float
    r_proj: float

    @property
    def combined(self) -> float:
        return max(self.r_u, self.r_d, self.r_proj)

    def passes(self, gate: float = GATE) -> bool:
        return self.combined <= gate


@dataclass
class CycleRecord:
    cycle_index: int
    load_target: float
    mesh_id: str
    n_elements: int = 0
    n_nodes: int = 0
    donor_hash: str = ""
    checkpoint_hash: str = ""
    transfer_id: str = ""
    # DIRECTLY_VERIFIED | REPORTED_ONLY | INFERRED | MISSING
    label_source: str = "MISSING"
    forward_residuals: Residuals | None = None
    reequil_residuals: Residuals | None = None
    corrections: int = 0
    fallback_count: int = 0
    fallback_reasons: dict = field(default_factory=dict)
    assemblies: int = 0
    newton_iterations: int = 0
    walltimes: dict = field(default_factory=dict)
    cpus_used: int = 0
    force_continuity: str = "MISSING"
    energy_continuity: str = "MISSING"
    no_healing: bool | None = None
    h15_preserved: bool | None = None
    crack_tip: str = "MISSING"
    transitions: list = field(default_factory=list)
    committed: bool = False


def _gate_ok(res: Residuals | None, audits: dict) -> bool:
    # Hardened per prep-review F02: force/energy continuity and checkpoint
    # hash verification are REQUIRED audit flags before COMMIT; non-finite
    # or negative residuals fail closed.
    if res is None:
        return False
    import math
    vals = (res.r_u, res.r_d, res.r_proj)
    if any((not isinstance(v, (int, float))) or (not math.isfinite(v)) or v < 0 for v in vals):
        return False
    return bool(res.passes()
                and audits.get("feasible", False)
                and audits.get("h15_preserved", False)
                and audits.get("no_healing", False)
                and audits.get("repeatability_pass", False)
                and audits.get("force_continuity_pass", False)
                and audits.get("energy_continuity_pass", False)
                and audits.get("checkpoint_hash_verified", False))


class CycleOrchestrator:
    """Injected-step state machine. Steps are callables returning
    (residuals, audits) or raising; defaults fail closed."""

    def __init__(self, advance_load, solve_forward, eval_f1852, remesh,
                 transfer, reequilibrate, audit, gate: float = GATE):
        self.advance_load = advance_load
        self.solve_forward = solve_forward
        self.eval_f1852 = eval_f1852
        self.remesh = remesh
        self.transfer = transfer
        self.reequilibrate = reequilibrate
        self.audit = audit
        self.gate = gate
        self.state = State.ACCEPTED

    def _go(self, rec: CycleRecord, nxt: State):
        rec.transitions.append(f"{self.state.value}->{nxt.value}")
        self.state = nxt

    def run_cycle(self, rec: CycleRecord) -> CycleRecord:
        try:
            self._go(rec, State.ADVANCE); self.advance_load(rec)
            self._go(rec, State.SOLVE_FWD)
            res_f, aud_f = self.solve_forward(rec)
            rec.forward_residuals = res_f
            self._go(rec, State.GATE_FWD)
            if not _gate_ok(res_f, aud_f):
                raise RuntimeError("forward 1e-10 gate failed")
            self._go(rec, State.EVAL_F1852)
            indicated = bool(self.eval_f1852(rec))
            if indicated:
                self._go(rec, State.REMESH); self.remesh(rec)
                self._go(rec, State.TRANSFER); self.transfer(rec)
            self._go(rec, State.REEQUIL)
            res_r, aud_r = self.reequilibrate(rec)
            rec.reequil_residuals = res_r
            self._go(rec, State.GATE_REEQ)
            ok_r = _gate_ok(res_r, aud_r)
            self._go(rec, State.AUDIT)
            ok_a = bool(self.audit(rec)) if ok_r else False
            if not (ok_r and ok_a):
                raise RuntimeError("re-equilibration gate/audit failed")
            self._go(rec, State.COMMIT)
            # No code path reaches COMMIT with a failed gate: both gates
            # and audit are checked above before this point.
            rec.committed = True
            self._go(rec, State.DONE)
        except Exception as exc:  # fail closed: rollback + diagnose + review
            rec.committed = False
            rec.transitions.append(f"FAIL:{exc}")
            self._go(rec, State.ROLLBACK)
            self._go(rec, State.DIAGNOSE)
            self._go(rec, State.REVIEW)
        return rec
