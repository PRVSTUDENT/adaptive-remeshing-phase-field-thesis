# -*- coding: utf-8 -*-
"""Corrected Method C cycle-acceptance state machine (candidate, offline).

Fixes the historical partial-solve governance defect: cycles previously
advanced from cutback-exhausted states with check=False process handling and
no solver-completion verification (freeze-creep lineage).

States (reviewer-specified):
  COMPLETED_WITH_QUALIFIED_ADVANCEMENT  - solver COMPLETED + new accepted
                                           increments beyond donor + gates pass
  COMPLETED_WITHOUT_QUALIFIED_ADVANCEMENT - solver finished but negligible progress
  PARTIAL_WITH_ACCEPTED_CHECKPOINT       - NOT COMPLETED but authentic accepted
                                           increments exist (preserve, do NOT advance)
  FAILED_WITHOUT_ACCEPTED_CHECKPOINT     - no accepted increments to preserve
  TRANSFER_REEQUILIBRATION_REJECTED      - +-5% gate/no-healing failed
  RESOURCE_LIMITED                       - walltime/memory exhausted
  FRACTURE_COMPLETION_CANDIDATE          - observation-only detector fired
                                           (never auto-terminates in this mode)

Continuation candidate configuration (DET-3 evidence-based):
  Step-1-Hold: *STATIC (fixed-load re-equilibration, unchanged)
  Step-2-Advance: *STATIC, RIKS  data '0.002, 1.0, 1e-14, 0.05, 1.0'
Progress tolerances are EXPLICIT PROPOSALS for review, not silently adopted
acceptance thresholds.
"""
import math

# PROPOSED progress tolerances (require independent review before adoption)
MIN_NEW_ACCEPTED_INCREMENTS = 1        # >=1 accepted increment beyond donor state
MIN_ARC_PROGRESS = 1e-6                # arc-length units (RIKS path measure)
MIN_U_PROGRESS_MM = 1e-6               # displacement progress OR arc progress (snap-back safe)

STATES = ("COMPLETED_WITH_QUALIFIED_ADVANCEMENT", "COMPLETED_WITHOUT_QUALIFIED_ADVANCEMENT",
          "PARTIAL_WITH_ACCEPTED_CHECKPOINT", "FAILED_WITHOUT_ACCEPTED_CHECKPOINT",
          "TRANSFER_REEQUILIBRATION_REJECTED", "RESOURCE_LIMITED", "FRACTURE_COMPLETION_CANDIDATE")


def classify_cycle(solver_verdict, accepted_beyond_donor, arc_progress, u_progress_mm,
                   transfer_gate_ok, rf_provenance_ok, resource_limited=False,
                   completion_candidate=False):
    """Returns (state, may_advance, reason).
    solver_verdict: 'COMPLETED'/'NOT_COMPLETED' from authentic STA/MSG records
    (NEVER from subprocess return code)."""
    if resource_limited:
        return ("RESOURCE_LIMITED", False, "walltime/memory limit")
    if completion_candidate:
        return ("FRACTURE_COMPLETION_CANDIDATE", False,
                "observation-only candidate (no auto-termination in this mode)")
    if not transfer_gate_ok or not rf_provenance_ok:
        return ("TRANSFER_REEQUILIBRATION_REJECTED", False,
                "force-continuity/no-healing/provenance gate failed")
    new_acc = int(accepted_beyond_donor or 0)
    progressed = (new_acc >= MIN_NEW_ACCEPTED_INCREMENTS and
                  (abs(float(arc_progress or 0.0)) >= MIN_ARC_PROGRESS or
                   abs(float(u_progress_mm or 0.0)) >= MIN_U_PROGRESS_MM))
    if solver_verdict == "COMPLETED":
        if progressed:
            return ("COMPLETED_WITH_QUALIFIED_ADVANCEMENT", True, "completed + progressed")
        return ("COMPLETED_WITHOUT_QUALIFIED_ADVANCEMENT", False,
                "completed but negligible progress: repeated remeshing prohibited")
    # NOT COMPLETED (or unknown verdict treated conservatively)
    if new_acc > 0:
        return ("PARTIAL_WITH_ACCEPTED_CHECKPOINT", False,
                "preserve last authentic accepted checkpoint; ordinary advancement prohibited")
    return ("FAILED_WITHOUT_ACCEPTED_CHECKPOINT", False, "no accepted checkpoint")


def may_remesh_at_same_state(recent_states):
    """Freeze-creep guard: True only if a qualified advancement occurred recently.
    recent_states: list of classify_cycle states, most recent last."""
    if not recent_states:
        return False
    return recent_states[-1] == "COMPLETED_WITH_QUALIFIED_ADVANCEMENT"


DET3_CONTINUATION_CONFIG = {
    "step1_hold": "*STATIC (fixed-load re-equilibration, unchanged from historical)",
    "step2_advance": "*STATIC, RIKS",
    "riks_data_line": "0.002, 1.0, 1e-14, 0.05, 1.0",
    "evidence": "DET-3 (d366f31d) COMPLETED inc520 on DET-1 mesh/init where STATIC died inc12",
    "status": "CANDIDATE_FOR_PROSPECTIVE_VALIDATION_NOT_PRODUCTION_DEFAULT",
}
