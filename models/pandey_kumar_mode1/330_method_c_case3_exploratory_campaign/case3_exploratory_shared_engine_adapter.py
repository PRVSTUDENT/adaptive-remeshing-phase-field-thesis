"""Case 3 exploratory campaign V4: thin composition adapter around the Agent 5
shared campaign engine (``328_agent5_case3_e2e_campaign/campaign_engine.py``).

Operation: CASE3_EXPLORATORY_SHARED_ENGINE_INTEGRATION_V4
Authority: validated independent review HND-CASE3-EXPLORATORY-CAMPAIGN-V3-20261215-001
           (decision REJECT for V3 execution release; action CONTINUE)
Owner    : AGENT_05

Hard design rules (V3 findings EXP-V3-F01..F08):
  * NO inheritance from the legacy 290 Case3SingleJobOrchestrator. The legacy
    ``execute()`` path is removed from the executable entrypoint: calling
    ``execute`` on this adapter raises ``LegacyExecuteUnavailable``.
  * All campaign control flow, budget accounting, ledger, checkpoint and
    gates come from the shared Agent 5 engine (``campaign_engine.py``).
  * The shared operative-irreversibility dependency (Agent 1/6, ORCH57) is an
    explicit dependency; physical execution is refused unless the native
    qualification gates are satisfied.
  * The C06 donor is authenticated from original terminal artifacts; native
    transfer/hold interfaces remain explicit dependency blockers.
  * Zero PBS submissions are made by this module.
"""
from __future__ import division, print_function

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ENGINE_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1",
                          "328_agent5_case3_e2e_campaign")
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import campaign_engine as ce  # noqa: E402
import operative_irreversibility_dependency as oid  # noqa: E402

C06_SOLVE_RECEIPT_REL = (
    "models/pandey_kumar_mode1/325_c22_restart_investigation/"
    "prospective_prep/C3_PROSP_C06_SOLVE_RECEIPT.json"
)
C06_EVIDENCE_DIR_REL = (
    "models/pandey_kumar_mode1/325_c22_restart_investigation/"
    "prospective_prep/solve_evidence_c06_1428721"
)
FROZEN_PRODUCTION_UEL_REL = (
    "models/pandey_kumar_mode1/325_c22_restart_investigation/"
    "prospective_prep/f42_mixed_uel.for"
)
FROZEN_PRODUCTION_UEL_SHA256 = (
    "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
)

#: Registered shared acceptance definitions (unchanged; no new operative
#: thresholds are introduced here).
REGISTERED_SHARED_ENVELOPE = {
    "hold_force_rel_pct_max": 5.0,
    "severance_rf_ratio": 0.05,
    "residual_mech_kN": 1e-7,
    "residual_stationarity_kNmm": 1e-6,
    "residual_projection_kNmm": 1e-6,
    "mpc_kinematic_error_mm": 1e-12,
    "damage_feasibility_tol": 1e-7,
    "no_healing_max": -1e-7,
}

#: Proposed finite ceiling. Accounting only -- never an authorization.
PROPOSED_MAX_PBS_LAUNCHES = 10
CPUS_PER_JOB = 1
MEMORY_GB_PER_JOB = 16
WALLTIME_HOURS_PER_JOB = 8


class LegacyExecuteUnavailable(RuntimeError):
    """The exploratory entrypoint must not reach the legacy 290 execute path."""


def _file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


class Case3ExploratorySharedEngineAdapter(object):
    """Composition-only shared-engine adapter for the exploratory campaign."""

    def __init__(self, campaign_root, starting_cycle=6, additional_cycles=10,
                 max_pbs_launches=PROPOSED_MAX_PBS_LAUNCHES,
                 hold_datacheck_required=False,
                 forward_restart_datacheck_required=False,
                 authorization_sha256=None, offline_synthetic=False,
                 backend=None, operative_qualifications=None,
                 repo_root=None, campaign_id=None):
        self.repo_root = os.path.abspath(repo_root or REPO_ROOT)
        self.campaign_root = os.path.abspath(campaign_root)
        self.starting_cycle = int(starting_cycle)
        self.additional_cycles = int(additional_cycles)
        self.max_pbs_launches = int(max_pbs_launches)
        self.hold_datacheck_required = bool(hold_datacheck_required)
        self.forward_restart_datacheck_required = bool(
            forward_restart_datacheck_required)
        self.offline_synthetic = bool(offline_synthetic)
        self.backend = backend
        if self.additional_cycles < 1:
            raise ValueError("ADDITIONAL_CYCLES_MUST_BE_POSITIVE")
        if self.max_pbs_launches < 1:
            raise ValueError("MAX_PBS_LAUNCHES_MUST_BE_POSITIVE")
        if self.max_pbs_launches > PROPOSED_MAX_PBS_LAUNCHES:
            raise ValueError("MAX_PBS_LAUNCHES_EXCEEDS_PROPOSED_CEILING")
        # Derive phase-based launch accounting from the selected architecture.
        self.phase_plan = ce.derive_cycle_job_plan(
            ce.HOLD_ARCH_SEPARATE, self.hold_datacheck_required,
            self.forward_restart_datacheck_required)
        per_cycle = self.phase_plan["required_total_jobs"]
        self.cycle_launch_cost = per_cycle
        self.max_cycles_from_budget = self.max_pbs_launches // per_cycle
        self.effective_max_cycles = min(
            self.additional_cycles, self.max_cycles_from_budget)
        if self.effective_max_cycles < 1:
            raise ValueError(
                "BUDGET_INSUFFICIENT_FOR_ONE_COMPLETE_CYCLE: launches=%d "
                "per_cycle=%d" % (self.max_pbs_launches, per_cycle))
        self.accounting = ce.derive_campaign_accounting(
            self.effective_max_cycles, ce.HOLD_ARCH_SEPARATE,
            self.hold_datacheck_required,
            self.forward_restart_datacheck_required)
        auth = authorization_sha256 or ("0" * 64)
        derived = self.accounting["derived_required_jobs"]
        env_spec = {
            "campaign_id": campaign_id or "CASE3_EXPLORATORY_C06_START_V4",
            "authorization_sha256": auth,
            "max_cycles": self.effective_max_cycles,
            "max_datachecks": derived["datachecks"],
            "max_hold_solves": derived["hold_solves"],
            "max_forward_solves": derived["forward_solves"],
            "max_total_pbs": self.max_pbs_launches,
            "per_job_cpus": CPUS_PER_JOB,
            "per_job_memory_gb": MEMORY_GB_PER_JOB,
            "per_job_walltime_hours": WALLTIME_HOURS_PER_JOB,
            "overall_campaign_walltime_hours": float(
                self.effective_max_cycles * WALLTIME_HOURS_PER_JOB),
            "hold_architecture": ce.HOLD_ARCH_SEPARATE,
            "hold_datacheck_required": self.hold_datacheck_required,
            "forward_restart_datacheck_required":
                self.forward_restart_datacheck_required,
            "frozen_uel_sha256": ce.FROZEN_UEL_SHA256,
            "starting_donor_job": "1428721.mmaster02",
            "starting_cycle": "C06",
            "campaign_classification": "EXPLORATORY",
            "history_classification": "TRIAL_PROXY",
            "repository_root": self.repo_root,
        }
        env_spec.update(REGISTERED_SHARED_ENVELOPE)
        if self.offline_synthetic:
            env_spec["offline_synthetic"] = True
        if operative_qualifications is not None:
            env_spec["operative_irreversibility_qualifications"] = \
                operative_qualifications
        self.envelope_spec = env_spec
        self.envelope = ce.CampaignEnvelope(env_spec)
        self.orchestrator = None
        self.cycle_log = []

    # ---- explicit removal of the legacy 290 execute path ----------------
    def execute(self, *args, **kwargs):
        raise LegacyExecuteUnavailable(
            "LEGACY_290_EXECUTE_NOT_AVAILABLE: the exploratory campaign must "
            "run through the shared Agent 5 campaign engine")

    # ---- dependency classification (native interfaces) ------------------
    def dependency_classification(self):
        """Report the true native dependency state.

        Deliberately ignores the offline_synthetic test exemption: an
        offline integration test never substitutes for native qualification.
        """
        res = oid.evaluate_operative_irreversibility_dependency(
            repo_root=self.repo_root,
            qualifications=self.envelope.get(
                "operative_irreversibility_qualifications"))
        if res["qualified"]:
            classification = "QUALIFIED"
        else:
            classification = "DEPENDENCY_BLOCKED"
        return {
            "classification": classification,
            "issues": res["issues"],
            "gates": res["gates"],
            "interface": res["interface"],
            "agents": {
                "AGENT_01": "EQUIVALENT_COORDINATE_IRREVERSIBILITY_AUDIT",
                "AGENT_06": "OPERATIVE_OBSTACLE_AND_RESTART_CONTRACT",
            },
            "native_evidence_substituted": False,
        }

    # ---- C06 donor authentication from original artifacts ----------------
    def authenticate_c06_donor(self):
        receipt_path = os.path.join(self.repo_root, C06_SOLVE_RECEIPT_REL)
        evdir = os.path.join(self.repo_root, C06_EVIDENCE_DIR_REL)
        if not os.path.isfile(receipt_path):
            return {"status": "NOT_AVAILABLE",
                    "detail": "C06 solve receipt missing"}
        try:
            with open(receipt_path, "r", encoding="utf-8") as fh:
                receipt = json.load(fh)
        except Exception as exc:  # noqa: BLE001
            return {"status": "INVALID", "detail": "receipt unreadable: %r"
                    % (exc,)}
        files = receipt.get("evidence_files_local") or {}
        map_files = {
            "sta_sha256": "C3_PROSP_C06.sta",
            "msg_sha256": "C3_PROSP_C06.msg",
            "dat_sha256": "C3_PROSP_C06.dat",
            "exec_record_sha256": "C3_PROSP_C06_exec_record.json",
            "stdout_sha256": "C3_PROSP_C06_stdout.log",
        }
        verified = {}
        failed = []
        for key, fname in map_files.items():
            p = os.path.join(evdir, fname)
            if not os.path.isfile(p):
                failed.append({"file": fname, "reason": "missing"})
                continue
            actual = _file_sha256(p)
            expected = str(files.get(key, "")).upper()
            verified[key] = actual
            if not expected or actual != expected:
                failed.append({"file": fname, "expected": expected,
                               "actual": actual})
        sta_path = os.path.join(evdir, "C3_PROSP_C06.sta")
        terminal_ok = False
        terminal_line = None
        if os.path.isfile(sta_path):
            with open(sta_path, "r", errors="replace") as fh:
                lines = [ln.rstrip("\r\n") for ln in fh]
            for ln in reversed(lines):
                p = ln.split()
                if len(p) >= 8 and p[0] == "2":
                    terminal_line = ln
                    break
            joined = "\n".join(lines)
            terminal_ok = ("THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in joined
                           and terminal_line is not None
                           and terminal_line.split()[1] == "269")
        rec = receipt.get("evidence_files_local") or {}
        status = "AUTHENTICATED_TERMINAL_ARTIFACTS" if (
            not failed and terminal_ok) else "FAILED"
        return {
            "status": status,
            "pbs_job_id": receipt.get("pbs_job_id"),
            "deck_sha256": receipt.get("deck_sha256"),
            "receiver_mesh_sha256": receipt.get("fresh_receiver_sha256"),
            "terminal_step_increment": "Step-2 inc269" if terminal_ok
                                       else None,
            "terminal_sta_line": terminal_line,
            "evidence_files_verified": verified,
            "failures": failed,
            "odb_local_available": False,
            "odb_authentication": "REMOTE_ONLY_NOT_AUTHENTICATED_LOCALLY",
            "history_classification": "TRIAL_PROXY",
            "local_evidence_source": C06_EVIDENCE_DIR_REL,
        }

    # ---- executable shared-engine pathway --------------------------------
    def absolute_cycle_for(self, engine_cycle):
        return self.starting_cycle + 1 + int(engine_cycle)

    def run(self, initial_donor, cycle_fn=None, max_cycles=None,
            deadline_s=None):
        """Run the shared campaign engine (actual executable control flow)."""
        if self.backend is None and cycle_fn is None:
            raise ValueError("SHARED_BACKEND_OR_CYCLE_FN_REQUIRED")
        wrapped = None
        if cycle_fn is not None:
            def wrapped(engine_cycle, donor):
                entry = {
                    "engine_cycle": int(engine_cycle),
                    "absolute_cycle": self.absolute_cycle_for(engine_cycle),
                }
                self.cycle_log.append(entry)
                return cycle_fn(engine_cycle, donor)
        orch = ce.Case3CampaignOrchestrator(
            self.envelope, self.backend, self.campaign_root,
            cycle_fn=wrapped)
        self.orchestrator = orch
        return orch.run(initial_donor, max_cycles=max_cycles,
                        deadline_s=deadline_s)

    def launch_accounting(self):
        return {
            "phase_plan": self.phase_plan,
            "campaign_accounting": self.accounting,
            "max_pbs_launches_proposed": self.max_pbs_launches,
            "per_cycle_launches": self.cycle_launch_cost,
            "effective_max_cycles": self.effective_max_cycles,
            "additional_cycles_requested": self.additional_cycles,
            "starting_cycle": "C06",
            "starting_donor_job": "1428721.mmaster02",
            "authorization_granted": False,
        }

    def proposed_c06_start_configuration(self):
        return {
            "record": "CASE3_EXPLORATORY_SHARED_ENGINE_ADAPTER_CONFIG_V4",
            "starting_donor_job": "1428721.mmaster02",
            "starting_cycle": "C06",
            "additional_cycles_upper_target": self.additional_cycles,
            "effective_max_cycles_due_to_budget": self.effective_max_cycles,
            "maximum_pbs_launches": self.max_pbs_launches,
            "per_cycle_launches": self.cycle_launch_cost,
            "history_classification": "TRIAL_PROXY",
            "acceptance_definitions": dict(REGISTERED_SHARED_ENVELOPE),
            "physical_execution": "DEPENDENCY_BLOCKED",
            "native_dependency_status": self.dependency_classification(),
        }
