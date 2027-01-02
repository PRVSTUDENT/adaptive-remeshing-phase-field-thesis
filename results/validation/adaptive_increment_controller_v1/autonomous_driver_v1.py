#!/usr/bin/env python3
"""Single-job autonomous Method C adaptive driver (AUTONOMOUS_DRIVER_BUILD_V1).

Wraps existing Method C cycle physics code unchanged (EXP_V5_R2 UEL
3DCE168B... and frozen CE8D5EDC... untouched; tolerances unchanged). One PBS job
runs: coarse donor solve -> causal cutoff -> loop[mark -> remesh -> transfer ->
deck/contracts -> Abaqus solve -> metrics -> hold-gate -> accept/rollback +
advance] -> severance. No agent between cycles.

Features:
  * per-cycle checkpoint/resume (atomic checkpoint after each attempt);
  * internal ROLLBACK-ON-GATE-BREACH (halve load advance, max 3 halvings,
    preserve rejected attempts, then STOPPED_PHYSICAL_SNAP_EVENT);
  * full history + cost accounting including rejected attempts;
  * per-case JSON configuration with frozen physics/tolerance validation;
  * deterministic JSONL logging;
  * backends: real (autonomous_driver_abaqus.AbaqusBackend), replay of Case 2
    recorded metrics, mock and dry-run backends (no PBS / no Abaqus).

This module has no heavy physics imports; it is importable in unit tests and on
the cluster. The real Abaqus backend lives in autonomous_driver_abaqus.py and is
imported lazily by the CLI.
"""
from __future__ import annotations

import argparse
import copy
import csv
import datetime as _dt
import hashlib
import json
import math
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

DRIVER_VERSION = "2.3.0"
DRIVER_UPGRADE_SCHEMA = "DRIVER_PATHAHEAD_UPGRADE_V1"
# Required feature set for the DRIVER_PATHAHEAD_UPGRADE_V1 revision. Each entry is
# checked/enforced by validate_case_config + the Abaqus backend prepare metadata.
UPGRADE_FEATURES = (
    "path_ahead_guard",
    "max_d_cutoff_0p30",
    "rollback_half_advance",
    "donor_h_le_l0_half",
    "exp_v5_r2_uel",
    "conforming_q4_t3",
    "cosine_ramp",
    "flank_aware_transfer",
    "bc_collar",
    "iteration_cap",
    "zz_error_proxy",
    "refinement_ratio_1p25",
)
ROLLBACK_ADVANCE_DIVISOR = 2
ALLOWED_STEP2_RAMPS = ("linear", "cosine", "linear_hold")
ALLOWED_ROLLBACK_POLICIES = ("half_advance",)
THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
CONFIG_DIR = THIS_DIR / "autonomous_driver_configs"
DEFAULT_C2_METRICS = THIS_DIR / "C2_R125_NOLS_CYCLE_METRICS.json"

# ---- Pinned immutable scientific identifiers (must never be changed by the driver) ----
EXP_V5_R2_UEL_FILENAME = "f42_mixed_uel_committed_obstacle_exp_v5_r2.for"
EXP_V5_R2_UEL_SHA256 = "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35"
EXP_V5_R2_ANCHOR_SHA256 = "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111"
FROZEN_UEL_SHA256 = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
PINNED_E_GPA = 210.0
PINNED_NU = 0.30
PINNED_GC_KN_MM = 0.0027
PINNED_GC_CASE3_KN_MM = 0.00228
SURROGATE_CASE3_L0_MM = 0.057
SURROGATE_CASE3_GC_KN_MM = 0.000456
PINNED_K_RES = 1.0e-7
TOL_FORCE_CONTINUITY_PCT = 5.0
SEVERANCE_RF2_FRACTION = 0.05
MAX_HALVINGS = 3
PINNED_L0_BY_CASE = {
    "case1": 0.0075,
    "case2": 0.0075,
    "case3": 0.285,
    "case4": 0.0080,
}
EXPECTED_HOLES_BY_CASE = {"case1": 0, "case2": 1, "case3": 3, "case4": 7}

# Status constants
STATUS_RUNNING = "RUNNING"
STATUS_COMPLETED_SEVERANCE = "COMPLETED_SEVERANCE"
STATUS_STOPPED_MAX_CYCLES = "STOPPED_MAX_CYCLES"
STATUS_STOPPED_PHYSICAL_SNAP_EVENT = "STOPPED_PHYSICAL_SNAP_EVENT"
STATUS_STOPPED_ITERATION_CAP = "STOPPED_ITERATION_CAP"
STATUS_STOPPED_PEAK_DIAGNOSTIC = "STOPPED_PEAK_DIAGNOSTIC"
STATUS_STOPPED_COVERAGE_GUARD_LIMIT = "STOPPED_COVERAGE_GUARD_LIMIT"
STATUS_PAUSED_WALL_BUDGET = "PAUSED_WALL_BUDGET"
STATUS_FAILED_COARSE_DONOR = "FAILED_COARSE_DONOR"
STATUS_FAILED_CONFIG = "FAILED_CONFIG"
STATUS_FAILED_PREPROCESSING = "FAILED_PREPROCESSING"
TERMINAL_STATUSES = {
    STATUS_COMPLETED_SEVERANCE,
    STATUS_STOPPED_MAX_CYCLES,
    STATUS_STOPPED_PHYSICAL_SNAP_EVENT,
    STATUS_STOPPED_ITERATION_CAP,
    STATUS_STOPPED_PEAK_DIAGNOSTIC,
    STATUS_STOPPED_COVERAGE_GUARD_LIMIT,
    STATUS_FAILED_COARSE_DONOR,
    STATUS_FAILED_PREPROCESSING,
}


def is_deterministic_preprocessing_failure(metrics: Dict[str, Any]) -> bool:
    """Structured deterministic preprocessing failure must preserve-for-review, not repeat halvings."""
    if not isinstance(metrics, dict):
        return False
    return (str(metrics.get("solver_status") or "").upper() == "SOLVER_FAILED"
            and str(metrics.get("failure_phase") or "").upper() == "PREPROCESSING")
ACCEPTED_STATUS = "ACCEPTED"
ACCEPTED_STOP_AND_ACCEPT = "ACCEPTED_STOP_AND_ACCEPT"
ACCEPTED_STATUSES = (ACCEPTED_STATUS, ACCEPTED_STOP_AND_ACCEPT,
                     "ACCEPTED_SNAP_EXCEPTION", "ACCEPTED_DOCUMENTED_SNAP")
REJECTED_GATE_BREACH = "REJECTED_GATE_BREACH"
REJECTED_NONCONVERGENCE = "REJECTED_NONCONVERGENCE"
REJECTED_POSTPROCESS_FAILED = "REJECTED_POSTPROCESS_FAILED"
REJECTED_COVERAGE_GUARD = "REJECTED_COVERAGE_GUARD"
REJECTED_STATUSES = (REJECTED_GATE_BREACH, REJECTED_NONCONVERGENCE,
                     REJECTED_POSTPROCESS_FAILED, REJECTED_COVERAGE_GUARD)
INTERRUPTED_STATUS = "INTERRUPTED"
COVERAGE_ROLLBACK_HALVE = "guard_half_advance"
COVERAGE_ROLLBACK_ENLARGE = "enlarge_path_ahead_retry"
COVERAGE_ROLLBACK_LOCAL_PATCH = "local_patch_retry"
COVERAGE_ROLLBACK_STOP = "coverage_guard_stop_unresolved"
COVERAGE_ROLLBACK_POLICIES = (COVERAGE_ROLLBACK_HALVE, COVERAGE_ROLLBACK_ENLARGE)
COVERAGE_DAMAGE_REASON_PREFIXES = ("COVERAGE_DAMAGE_OUTSIDE_REFINED", "COVERAGE_SECONDARY_HOTSPOT", "GRADED_SAFETY_")
COVERAGE_AHEAD_REASON_PREFIXES = ("COVERAGE_COARSE_ELEMENT_AHEAD",)
COVERAGE_TIP_REASON_PREFIXES = ("COVERAGE_TIP_WITHIN_",)
# Cases whose real-mode geometry/BC deck parameterization is not yet implemented (fail-closed).
REAL_BLOCKED_CASE_REASONS = {
    "case3": "CASE3_PINHOLE_BC_DECK_PARAMETERIZATION_PENDING",
}

CHECKPOINT_SCHEMA = "AUTONOMOUS_DRIVER_CHECKPOINT_V1"
HISTORY_SCHEMA = "AUTONOMOUS_DRIVER_FULL_HISTORY_V1"
COST_SCHEMA = "AUTONOMOUS_DRIVER_COST_ACCOUNTING_V1"
COST_BREAKDOWN_SCHEMA = "AUTONOMOUS_DRIVER_CYCLE_COST_BREAKDOWN_V1"
SUMMARY_SCHEMA = "AUTONOMOUS_DRIVER_RUN_SUMMARY_V1"
MANIFEST_SCHEMA = "AUTONOMOUS_DRIVER_MANIFEST_V1"

CYCLE_COST_COLUMNS = [
    "seq", "kind", "cycle", "attempt_index", "attempt_id", "halving_level",
    "status", "accepted", "elems", "increments", "iterations", "cutbacks",
    "preprocessing_sec", "abaqus_solve_sec", "postprocess_sec", "total_cycle_sec",
    "rf2_hold_end_jump_pct", "d_healing_count", "h_healing_count",
    "rejection_reason",
]

CSV_COLUMNS = [
    "seq", "kind", "cycle", "attempt_index", "attempt_id", "halving_level", "label",
    "coverage_enlarge_level", "coverage_rollback_policy",
    "accepted", "status", "rejection_reason", "rejection_reasons",
    "parent_donor_attempt_id", "retry_of_attempt_id", "donor_attempt_id",
    "advance_mm", "target_u2_mm", "u2_start_mm", "u2_end_mm",
    "max_d_before", "max_d_after_hold", "max_d_end",
    "rf2_transfer_inc1_jump_pct", "rf2_hold_end_jump_pct",
    "e_el_hold_end_jump_pct", "e_fr_hold_end_jump_pct",
    "d_healing_count", "h_healing_count", "min_dd", "min_dh",
    "rf2_end_kN", "e_el_end_kNmm", "e_fr_end_kNmm",
    "snap_exception_applied", "snap_exception_reasons", "late_stage_active",
    "elems", "q4", "t3", "n_nodes", "hanging_ties",
    "nodes_d_ge_0p5", "tip_x_mm", "tip_y_mm", "tip_to_hole_rim_mm",
    "holes_detected", "holes_untouched", "holes_status_source",
    "sta_completed_successfully", "exit_status", "solver_status",
    "failure_phase", "failure_reason",
    "peak_rf2_kN", "rf2_pct_of_peak", "severance_reached",
    "solver_wall_sec", "driver_wall_sec", "cumulative_solver_wall_sec",
    "preprocessing_wall_sec", "postprocess_wall_sec",
    "total_increments", "total_iterations", "total_cutbacks",
    "pbs_walltime", "replay_record_index", "source_inp", "source_ev_dir",
    "cutoff_step", "cutoff_inc", "cutoff_t", "cutoff_rule",
    "cutoff_max_d", "cutoff_trigger_value", "terminal_step", "terminal_inc",
    "path_ahead_guard_passed", "path_ahead_mm",
    "cap_governed", "cycle_cap_reason", "monitoring_overhead_sec",
    "interrupted", "resume_epoch",
]


# ---- Small utilities -------------------------------------------------------------
def sha256_upper_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def sha256_upper_file(path: Path) -> str:
    return sha256_upper_bytes(Path(path).read_bytes())


def sha256_lower_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest().lower()


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))
    os.replace(tmp, path)


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def config_sha256(cfg: Dict[str, Any]) -> str:
    return sha256_upper_bytes(canonical_json(cfg).encode("utf-8"))


def parse_hms_sec(text: str) -> float:
    parts = [float(x) for x in str(text).strip().split(":")]
    if len(parts) == 3:
        return parts[0] * 3600.0 + parts[1] * 60.0 + parts[2]
    if len(parts) == 2:
        return parts[0] * 60.0 + parts[1]
    return parts[0] if parts else 0.0


def _clean_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f):
        return None
    return f


def _round_or_none(value: Any, ndigits: int = 6) -> Optional[float]:
    f = _clean_float(value)
    return None if f is None else round(f, ndigits)


def read_complete_rf_peak_from_rf_u_csv(csv_path: Optional[Path]) -> Optional[Dict[str, Any]]:
    """Return maximum raw solver RF2 and its location from rf_u_increments.csv."""
    if csv_path is None:
        return None
    p = Path(csv_path)
    if not p.is_file():
        return None
    try:
        with p.open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        best = None
        for r in rows:
            rf = _clean_float(r.get("rf2_kN"))
            if rf is None:
                continue
            step = int(float(r.get("step") or 0))
            inc = int(float(r.get("increment") or 0))
            u2 = _clean_float(r.get("u2_mm"))
            cand = {
                "solver_peak_rf2_kN": rf,
                "solver_peak_u2_mm": u2,
                "solver_peak_step": step,
                "solver_peak_increment": inc,
                "solver_peak_source": "rf_u_increments.csv",
                "solver_peak_points": len(rows),
            }
            if best is None or rf > best["solver_peak_rf2_kN"]:
                best = cand
        return best
    except Exception:
        return None


def donor_state_from_accepted_history_row(row: Dict[str, Any], run_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Reconstruct a driver donor state dict from an accepted CYCLE_ATTEMPT history row."""
    if row.get("kind") != "CYCLE_ATTEMPT" or row.get("accepted") is not True:
        raise ValueError("checkpoint-resume requires an accepted CYCLE_ATTEMPT history row")
    attempt_id = str(row.get("attempt_id") or "")
    ev_rel = str(row.get("attempt_dir_rel") or "")
    inp_rel = str(row.get("source_inp") or "")
    label = str(row.get("label") or attempt_id.upper())
    if not attempt_id or not ev_rel or not inp_rel:
        raise ValueError("accepted history row missing attempt_id/attempt_dir_rel/source_inp")
    if run_dir is not None:
        rd = Path(run_dir)
        if not (rd / ev_rel).is_dir():
            raise FileNotFoundError(f"checkpoint-resume evidence directory missing: {ev_rel}")
        if not (rd / inp_rel).is_file():
            raise FileNotFoundError(f"checkpoint-resume donor INP missing: {inp_rel}")
    step = row.get("terminal_step")
    inc = row.get("terminal_inc")
    if (step is None or inc is None) and run_dir is not None:
        rfu_csv = Path(run_dir) / ev_rel / "rf_u_increments.csv"
        if rfu_csv.is_file():
            try:
                with rfu_csv.open(encoding="utf-8") as fh:
                    rows = list(csv.DictReader(fh))
                if rows:
                    last = max(rows, key=lambda x: (int(x["step"]), int(x["increment"])))
                    step = int(last["step"]); inc = int(last["increment"])
            except Exception:
                pass
    if (step is None or inc is None) and run_dir is not None:
        cp_path = Path(run_dir) / "checkpoint.json"
        if cp_path.is_file():
            try:
                cp = json.loads(cp_path.read_text(encoding="utf-8"))
                cpd = cp.get("donor") or {}
                cpl = cpd.get("state_loader") or {}
                if cpd.get("attempt_id") == attempt_id and cpl.get("step") is not None and cpl.get("inc") is not None:
                    step = int(cpl["step"]); inc = int(cpl["inc"])
            except Exception:
                pass
    if step is None:
        step = int(row.get("cutoff_step") if row.get("cutoff_step") is not None else 2)
    if inc is None:
        inc = int(row.get("cutoff_inc") if row.get("cutoff_inc") is not None else row.get("total_increments"))
    u2_actual = _clean_float(row.get("u2_end_mm"))
    if u2_actual is None:
        u2_actual = _clean_float(row.get("target_u2_mm"))
    required = {
        "u2_mm": u2_actual,
        "rf2_kN": _clean_float(row.get("rf2_end_kN")),
        "e_elastic_kNmm": _clean_float(row.get("e_el_end_kNmm")),
        "e_fracture_kNmm": _clean_float(row.get("e_fr_end_kNmm")),
        "max_d": _clean_float(row.get("max_d_end")),
        "tip_x_mm": _clean_float(row.get("tip_x_mm")),
        "tip_y_mm": _clean_float(row.get("tip_y_mm")),
    }
    missing = [k for k, v in required.items() if v is None]
    if missing:
        raise ValueError(f"accepted history row missing fields: {missing}")
    primary_tip_x = _clean_float(row.get("primary_tip_x_mm"))
    primary_tip_y = _clean_float(row.get("primary_tip_y_mm"))
    tip_x_out = primary_tip_x if primary_tip_x is not None else required["tip_x_mm"]
    tip_y_out = primary_tip_y if primary_tip_y is not None else required["tip_y_mm"]
    tip_max_x_out = primary_tip_x if primary_tip_x is not None else (
        float(row.get("tip_max_x_mm")) if _clean_float(row.get("tip_max_x_mm")) is not None else tip_x_out)
    return {
        "attempt_id": attempt_id,
        "label": label,
        "u2_mm": required["u2_mm"],
        "rf2_kN": required["rf2_kN"],
        "e_elastic_kNmm": required["e_elastic_kNmm"],
        "e_fracture_kNmm": required["e_fracture_kNmm"],
        "elems": int(row.get("elems") or 0),
        "n_nodes": int(row.get("n_nodes") or 0),
        "q4": int(row.get("q4") or 0),
        "t3": int(row.get("t3") or 0),
        "max_d": required["max_d"],
        "tip_x_mm": tip_x_out,
        "tip_y_mm": tip_y_out,
        "tip_max_x_mm": tip_max_x_out,
        "hanging_ties": int(row.get("hanging_ties") or 0),
        "ev_rel": ev_rel,
        "inp_rel": inp_rel,
        "state_loader": {
            "kind": "terminal", "attempt_id": attempt_id, "ev_rel": ev_rel, "inp_rel": inp_rel,
            "step": step, "inc": inc, "source_job_id": label,
        },
    }


# ---- Clocks (deterministic for tests / dry-run, system for real) -----------------
class SystemClock:
    def utc_now(self) -> str:
        return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def monotonic(self) -> float:
        return time.monotonic()


class DeterministicClock:
    """Fixed-step logical clock so dry-run/replay logs and histories are byte-identical."""

    def __init__(self, start_utc: str = "2026-12-18T00:00:00Z", utc_step_sec: float = 1.0,
                 mono_step_sec: float = 0.5) -> None:
        t = _dt.datetime.strptime(start_utc, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=_dt.timezone.utc)
        self._utc = t
        self._utc_step = float(utc_step_sec)
        self._mono = 0.0
        self._mono_step = float(mono_step_sec)

    def utc_now(self) -> str:
        s = self._utc.strftime("%Y-%m-%dT%H:%M:%SZ")
        self._utc = self._utc + _dt.timedelta(seconds=self._utc_step)
        return s

    def monotonic(self) -> float:
        v = self._mono
        self._mono += self._mono_step
        return v


# ---- Per-case configuration load/validation --------------------------------------
def config_path_for_case(case_id: str) -> Path:
    if case_id not in PINNED_L0_BY_CASE:
        raise ValueError(f"Unknown case_id: {case_id!r}")
    return CONFIG_DIR / f"{case_id}.json"


def assert_resume_checkpoint(run_dir: Path, cfg: Dict[str, Any],
                             accepted_cycles: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Hard assertion: configured resume requires inherited checkpoint dir/cycle/case."""
    rb = (cfg.get("cycle") or {}).get("rollback") or {}
    target = rb.get("resume_from_accepted_cycle")
    if target is None:
        return None
    target_cycle = int(target)
    cp_path = Path(run_dir).resolve() / "checkpoint.json"
    if not cp_path.is_file():
        raise RuntimeError(
            "RESUME_CHECKPOINT_MISSING: resume_from_accepted_cycle="
            f"{target_cycle} requires inherited checkpoint.json in run_dir "
            f"{Path(run_dir).resolve()}; refusing silent fresh restart")
    cp = json.loads(cp_path.read_text(encoding="utf-8"))
    if cp.get("schema") != CHECKPOINT_SCHEMA:
        raise RuntimeError(f"RESUME_CHECKPOINT_SCHEMA_INVALID: {cp.get('schema')!r}")
    if cp.get("case_id") != cfg.get("case_id"):
        raise RuntimeError(
            f"RESUME_CHECKPOINT_CASE_MISMATCH: checkpoint case_id={cp.get('case_id')!r} "
            f"!= config case_id={cfg.get('case_id')!r}")
    cp_accepted = cp.get("accepted_cycles")
    if accepted_cycles is not None:
        cp_accepted = accepted_cycles
    if cp_accepted is None or int(cp_accepted) < target_cycle:
        raise RuntimeError(
            "RESUME_CHECKPOINT_CYCLE_INVALID: checkpoint accepted_cycles="
            f"{cp_accepted} < resume_from_accepted_cycle={target_cycle}")
    return cp


def validate_case_config(raw: Dict[str, Any]) -> None:
    """Fail-closed validation: frozen physics and registered tolerances must match."""
    errs: List[str] = []
    if raw.get("schema") != "AUTONOMOUS_DRIVER_CASE_CONFIG_V1":
        errs.append(f"schema must be AUTONOMOUS_DRIVER_CASE_CONFIG_V1, got {raw.get('schema')!r}")
    case_id = raw.get("case_id")
    surrogate_case3 = bool(case_id == "case3"
                           and (raw.get("surrogate_non_equivalent") or {}).get("enabled") is True)
    if case_id not in PINNED_L0_BY_CASE:
        errs.append(f"case_id invalid: {case_id!r}")
    else:
        l0 = _clean_float(raw.get("l0_mm"))
        exp_l0 = SURROGATE_CASE3_L0_MM if surrogate_case3 else PINNED_L0_BY_CASE[case_id]
        if l0 is None or abs(l0 - exp_l0) > 1e-12:
            errs.append(f"l0_mm must equal pinned {exp_l0} for {case_id}"
                        f"{'_surrogate_non_equivalent' if surrogate_case3 else ''}, got {raw.get('l0_mm')!r}")
    mat = raw.get("material") or {}
    if _clean_float(mat.get("E_gpa")) != PINNED_E_GPA:
        errs.append(f"material.E_gpa must stay {PINNED_E_GPA}")
    if _clean_float(mat.get("nu")) != PINNED_NU:
        errs.append(f"material.nu must stay {PINNED_NU}")
    if _clean_float(mat.get("k_res")) != PINNED_K_RES:
        errs.append(f"material.k_res must stay {PINNED_K_RES}")
    exp_gc = (SURROGATE_CASE3_GC_KN_MM if surrogate_case3
              else (PINNED_GC_CASE3_KN_MM if case_id == "case3" else PINNED_GC_KN_MM))
    if _clean_float(mat.get("gc_kn_mm")) != exp_gc:
        errs.append(f"material.gc_kn_mm must stay {exp_gc} for {case_id}"
                    f"{'_surrogate_non_equivalent' if surrogate_case3 else ''}")
    cyc = raw.get("cycle") or {}
    if _clean_float(cyc.get("hold_gate_pct")) != TOL_FORCE_CONTINUITY_PCT:
        errs.append(f"cycle.hold_gate_pct must stay {TOL_FORCE_CONTINUITY_PCT}")
    if int(cyc.get("max_halvings", -1)) != MAX_HALVINGS:
        errs.append(f"cycle.max_halvings must stay {MAX_HALVINGS}")
    sev = cyc.get("severance") or {}
    if _clean_float(sev.get("rf2_fraction_of_peak")) != SEVERANCE_RF2_FRACTION:
        errs.append(f"cycle.severance.rf2_fraction_of_peak must stay {SEVERANCE_RF2_FRACTION}")
    retained_peak = _clean_float(cyc.get("retained_peak_rf2_kN"))
    if cyc.get("retained_peak_rf2_kN") is not None and (retained_peak is None or retained_peak <= 0.0):
        errs.append("cycle.retained_peak_rf2_kN must be > 0 when set")
    tail_ext = cyc.get("rf_tail_extension")
    if tail_ext is not None:
        if not isinstance(tail_ext, dict):
            errs.append("cycle.rf_tail_extension must be a dict")
        elif bool(tail_ext.get("enabled", False)):
            tf = _clean_float(tail_ext.get("target_rf2_fraction_of_peak"))
            if tf is None or not (0.0 < tf < SEVERANCE_RF2_FRACTION):
                errs.append(
                    f"cycle.rf_tail_extension.target_rf2_fraction_of_peak must be in (0, {SEVERANCE_RF2_FRACTION})"
                )
            tadv = tail_ext.get("u2_advance_mm")
            if tadv is not None and (_clean_float(tadv) is None or float(tadv) <= 0.0):
                errs.append("cycle.rf_tail_extension.u2_advance_mm must be > 0")
            tincs = tail_ext.get("step2_num_increments")
            if tincs is not None and (isinstance(tincs, bool) or int(tincs) < 1):
                errs.append("cycle.rf_tail_extension.step2_num_increments must be >= 1")
            tset = tail_ext.get("step2_settle_frac")
            if tset is not None and (_clean_float(tset) is None or not (0.0 <= float(tset) < 0.5)):
                errs.append("cycle.rf_tail_extension.step2_settle_frac must be in [0.0, 0.5)")
    adv = _clean_float(cyc.get("u2_advance_mm"))
    if adv is None or adv <= 0:
        errs.append("cycle.u2_advance_mm must be > 0")
    if int(cyc.get("max_cycles", 0)) < 1:
        errs.append("cycle.max_cycles must be >= 1")
    if int(cyc.get("step2_num_increments", 0)) < 1:
        errs.append("cycle.step2_num_increments must be >= 1")
    step2_max_inc = cyc.get("step2_max_u2_increment_mm")
    if step2_max_inc is not None:
        smi = _clean_float(step2_max_inc)
        if smi is None or smi <= 0.0:
            errs.append("cycle.step2_max_u2_increment_mm must be > 0 when set")
    cg = raw.get("coverage_guard") or cyc.get("coverage_guard") or {}
    if cg:
        if not isinstance(cg, dict):
            errs.append("coverage_guard must be a dict")
        elif bool(cg.get("enabled", False)):
            rh = _clean_float(cg.get("refined_h_over_l0", 0.5))
            if rh is None or abs(rh - 0.5) > 1e-12:
                errs.append(f"coverage_guard.refined_h_over_l0 must be 0.5 (h<=l0/2), got {cg.get('refined_h_over_l0')!r}")
            for key in ("damage_threshold", "hotspot_damage_threshold", "tip_margin_l0", "ahead_h_guard_l0"):
                v = _clean_float(cg.get(key))
                if v is None or v <= 0.0:
                    errs.append(f"coverage_guard.{key} must be > 0 when set")
            hmn = cg.get("hotspot_min_nodes", 1)
            if isinstance(hmn, bool) or int(hmn) < 1:
                errs.append("coverage_guard.hotspot_min_nodes must be >= 1")
            mch = cg.get("max_coverage_halvings", 8)
            if isinstance(mch, bool) or int(mch) < 1:
                errs.append("coverage_guard.max_coverage_halvings must be >= 1")
            cp = str(cg.get("coarse_ahead_policy", COVERAGE_ROLLBACK_ENLARGE))
            if cp not in COVERAGE_ROLLBACK_POLICIES:
                errs.append(f"coverage_guard.coarse_ahead_policy must be one of {COVERAGE_ROLLBACK_POLICIES}, got {cp!r}")
            mce = cg.get("max_coarse_ahead_enlargements")
            if mce is not None and (isinstance(mce, bool) or int(mce) < 1):
                errs.append("coverage_guard.max_coarse_ahead_enlargements must be >= 1 when set")
            step_l0 = cg.get("coarse_ahead_enlarge_step_l0")
            if step_l0 is not None:
                sv = _clean_float(step_l0)
                if sv is None or sv <= 0.0:
                    errs.append("coverage_guard.coarse_ahead_enlarge_step_l0 must be > 0 when set")
    pd_stop = cyc.get("peak_diagnostic_stop")
    if pd_stop is not None:
        if not isinstance(pd_stop, dict):
            errs.append("cycle.peak_diagnostic_stop must be a dict")
        elif bool(pd_stop.get("enabled", False)):
            frac = _clean_float(pd_stop.get("rf2_fraction_of_peak"))
            if frac is None or not (0.0 < frac < 1.0):
                errs.append("cycle.peak_diagnostic_stop.rf2_fraction_of_peak must be in (0, 1)")
            ulim = _clean_float(pd_stop.get("u2_limit_mm"))
            if ulim is None or ulim <= 0.0:
                errs.append("cycle.peak_diagnostic_stop.u2_limit_mm must be > 0")
    ref = cyc.get("refinement") or {}
    if ref.get("strategy") not in ("ratio_cavity_base", "red_green_current"):
        errs.append("cycle.refinement.strategy must be ratio_cavity_base or red_green_current")
    if _clean_float(ref.get("ratio")) is None or float(ref.get("ratio", 0)) <= 1.0:
        errs.append("cycle.refinement.ratio must be > 1.0")
    geom = raw.get("geometry") or {}
    exp_h = EXPECTED_HOLES_BY_CASE.get(case_id)
    if exp_h is not None and int(geom.get("expected_holes", -1)) != exp_h:
        errs.append(f"geometry.expected_holes must be {exp_h} for {case_id}")
    if not raw.get("coarse_donor", {}).get("deck_rel"):
        errs.append("coarse_donor.deck_rel missing")
    if raw.get("upgrade_schema") == DRIVER_UPGRADE_SCHEMA:
        _validate_upgrade_config(raw, errs)
    if errs:
        raise ValueError("Invalid autonomous driver config: " + "; ".join(errs))


def _validate_upgrade_config(raw: Dict[str, Any], errs: List[str]) -> None:
    """Fail-closed checks for the DRIVER_PATHAHEAD_UPGRADE_V1 feature set."""
    cc = (raw.get("coarse_donor") or {}).get("causal_cutoff") or {}
    if str(cc.get("rule", "")) != "max_d_threshold":
        errs.append("upgrade: coarse_donor.causal_cutoff.rule must be max_d_threshold")
    thr = _clean_float(cc.get("threshold"))
    if thr is None or not (0.28 <= thr <= 0.32):
        errs.append(f"upgrade: causal_cutoff.threshold must be ~0.30 (0.28..0.32), got {cc.get('threshold')!r}")
    ref = (raw.get("cycle") or {}).get("refinement") or {}
    ratio = _clean_float(ref.get("ratio"))
    if ratio is None or abs(ratio - 1.25) > 1e-12:
        errs.append(f"upgrade: refinement.ratio must be 1.25, got {ref.get('ratio')!r}")
    rg = ref.get("red_green") or {}
    if str(ref.get("strategy")) == "red_green_current":
        if _clean_float(rg.get("zz_top_frac")) is None or float(rg.get("zz_top_frac", 0.0)) <= 0.0:
            errs.append("upgrade: red_green.zz_top_frac (ZZ error proxy) must be > 0")
        if int(rg.get("zz_top_count", 0)) < 1:
            errs.append("upgrade: red_green.zz_top_count (ZZ error proxy) must be >= 1")
        if not bool(rg.get("flank_aware", True)):
            errs.append("upgrade: flank_aware transfer cannot be disabled")
    rp = (raw.get("cycle") or {}).get("rollback") or {}
    policy = str(rp.get("policy", (raw.get("cycle") or {}).get("rollback_policy", "half_advance")))
    if policy not in ALLOWED_ROLLBACK_POLICIES:
        errs.append(f"upgrade: rollback policy must be one of {ALLOWED_ROLLBACK_POLICIES}, got {policy!r}")
    ramp = str((raw.get("cycle") or {}).get("step2_ramp", "cosine"))
    if ramp not in ALLOWED_STEP2_RAMPS:
        errs.append(f"upgrade: cycle.step2_ramp must be one of {ALLOWED_STEP2_RAMPS}, got {ramp!r}")
    ic = (raw.get("cycle") or {}).get("iteration_cap")
    if not isinstance(ic, int) or isinstance(ic, bool) or ic < int((raw.get("cycle") or {}).get("max_cycles", 1)):
        errs.append(f"upgrade: cycle.iteration_cap must be an int >= max_cycles, got {ic!r}")
    pah = raw.get("path_ahead_guard") or {}
    if pah.get("enabled") is not True:
        errs.append("upgrade: path_ahead_guard.enabled must be true")
    else:
        for key in ("max_tip_regression_mm", "max_ahead_mm"):
            v = _clean_float(pah.get(key))
            if v is None or v <= 0.0:
                errs.append(f"upgrade: path_ahead_guard.{key} must be > 0")
    hg = raw.get("donor_h_guard") or {}
    if hg.get("enabled") is not True:
        errs.append("upgrade: donor_h_guard.enabled must be true")
    else:
        mh = _clean_float(hg.get("max_h_over_l0"))
        if mh is None or abs(mh - 0.5) > 1e-12:
            errs.append(f"upgrade: donor_h_guard.max_h_over_l0 must be 0.5 (h<=l0/2), got {hg.get('max_h_over_l0')!r}")
    bcc = (raw.get("geometry") or {}).get("bc_collar")
    if not isinstance(bcc, dict):
        errs.append("upgrade: geometry.bc_collar configuration block required")
    elif bool(bcc.get("enabled")):
        rad = _clean_float(bcc.get("radius_mm", 0.0))
        if rad is None or rad < 0.0:
            errs.append("upgrade: geometry.bc_collar.radius_mm must be >= 0")
        ns = bcc.get("include_nodesets") or []
        if not ns or any(x not in ("N_TOP", "N_BOTTOM", "N_PIN") for x in ns):
            errs.append("upgrade: geometry.bc_collar.include_nodesets must be a non-empty subset of N_TOP/N_BOTTOM/N_PIN")


def load_case_config(path: Optional[Path] = None, case_id: Optional[str] = None) -> Dict[str, Any]:
    if path is None:
        if case_id is None:
            raise ValueError("Provide path or case_id")
        path = config_path_for_case(case_id)
    p = Path(path)
    if not p.is_absolute():
        cand = REPO_ROOT / p
        p = cand if cand.is_file() else (THIS_DIR / p)
    raw = json.loads(p.read_text(encoding="utf-8"))
    validate_case_config(raw)
    raw = dict(raw)
    raw["_config_path"] = str(p.as_posix())
    return raw


# ---- Logging ----------------------------------------------------------------------
class DriverLogger:
    def __init__(self, path: Path, clock: Any) -> None:
        self.path = Path(path)
        self.clock = clock
        self.seq = 0

    def event(self, name: str, **fields: Any) -> Dict[str, Any]:
        self.seq += 1
        rec: Dict[str, Any] = {"seq": self.seq, "utc": self.clock.utc_now(), "event": name}
        for k in sorted(fields):
            v = fields[k]
            if isinstance(v, Path):
                v = v.as_posix()
            rec[k] = v
        line = json.dumps(rec, sort_keys=True, separators=(",", ":"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(line + "\n")
        return rec

    @staticmethod
    def line_count(path: Path) -> int:
        if not path.is_file():
            return 0
        return sum(1 for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip())


# ---- Gate evaluation (PROTOCOL_ROLLBACK_ON_GATE_BREACH_20261217, unchanged) ------
def evaluate_gate(cfg: Dict[str, Any], metrics: Dict[str, Any], donor_state: Dict[str, Any],
                  *, allow_missing_hole_evidence: bool = False) -> Dict[str, Any]:
    """Pure gate decision. Never mutates inputs.

    Rule: |RF2 hold jump vs donor| <= 5%, d/h healing == 0, expected holes untouched.
    Solver non-convergence and post-processing failures follow the same rollback path.
    Hole evidence is fail-closed: for cases expecting holes, a missing/unknown
    holes_untouched metric is rejected unless the caller explicitly declares a
    recorded-metric-limited replay exemption (--mode replay only).
    """
    cyc = cfg["cycle"]
    reasons: List[str] = []
    solver_status = metrics.get("solver_status") or "SOLVED"
    failure_phase = metrics.get("failure_phase")
    failure_reason = metrics.get("failure_reason")
    if solver_status == "POSTPROCESS_FAILED":
        detail = ":".join(str(x) for x in (failure_phase, failure_reason) if x)
        reasons.append(f"POSTPROCESS_FAILURE{(':' + detail) if detail else ''}")
        return {"accepted": False, "status": REJECTED_POSTPROCESS_FAILED, "reasons": reasons}
    exit_status = metrics.get("exit_status")
    sta = metrics.get("sta_completed_successfully")
    solver_failed = (
        solver_status != "SOLVED"
        or (exit_status is not None and int(exit_status) != 0)
        or (sta is False)
        or metrics.get("missing_outputs") is True
    )
    if solver_failed:
        reason = "NON_CONVERGENCE_OR_INCOMPLETE_SOLVE"
        if failure_reason:
            reason = f"{reason}:{failure_reason}"
        reasons.append(reason)
        return {"accepted": False, "status": REJECTED_NONCONVERGENCE, "reasons": reasons}

    jump = _clean_float(metrics.get("rf2_hold_end_jump_pct"))
    if jump is None:
        reasons.append("MISSING_RF2_HOLD_END_JUMP")
    elif abs(jump) > float(cyc["hold_gate_pct"]) + 1e-12:
        reasons.append(f"RF2_HOLD_JUMP_{jump:+.4f}PCT_OUTSIDE_PM{float(cyc['hold_gate_pct']):g}PCT")
    if int(metrics.get("d_healing_count") or 0) > 0:
        reasons.append(f"DAMAGE_HEALING_COUNT_{int(metrics['d_healing_count'])}")
    if int(metrics.get("h_healing_count") or 0) > 0:
        reasons.append(f"HISTORY_HEALING_COUNT_{int(metrics['h_healing_count'])}")
    if metrics.get("u2_step2_monotonic") is False:
        reasons.append("STEP2_U2_NON_MONOTONIC")
    step2_drop = _clean_float(metrics.get("u2_step2_drop_mm"))
    if step2_drop is not None and step2_drop > 1.0e-8:
        reasons.append(f"STEP2_U2_DROP_{step2_drop:.9g}MM")
    u2_end = _clean_float(metrics.get("u2_end_mm"))
    donor_u2 = _clean_float((donor_state or {}).get("u2_mm")) if isinstance(donor_state, dict) else None
    if u2_end is not None and donor_u2 is not None and u2_end < donor_u2 - 1.0e-8:
        reasons.append(f"U2_END_{u2_end:.9g}_BELOW_DONOR_{donor_u2:.9g}")

    exp_holes = int(cfg["geometry"].get("expected_holes", 0))
    if exp_holes > 0:
        detected = metrics.get("holes_detected")
        if detected is not None and int(detected) != exp_holes:
            reasons.append(f"HOLE_COUNT_{int(detected)}_NE_EXPECTED_{exp_holes}")
        untouched = metrics.get("holes_untouched")
        if untouched is False:
            reasons.append("HOLE_INTERIOR_TOUCHED")
        elif untouched is None and not allow_missing_hole_evidence:
            reasons.append("MISSING_HOLE_UNTOUCHED_EVIDENCE")
    if reasons:
        return {"accepted": False, "status": REJECTED_GATE_BREACH, "reasons": reasons}
    return {"accepted": True, "status": ACCEPTED_STATUS, "reasons": []}


def is_step1_hold_only_breach(reasons: Sequence[str]) -> bool:
    """True iff every rejection reason is a Step-1 Hold continuity jump breach.

    With monotonic donor-end hold (no donor step-back), halving Step-2 advance_mm
    leaves Step-1 Hold identical, so retrying h1..h3 cannot clear a hold-only breach.
    """
    if not reasons:
        return False
    return all(
        str(r).startswith("RF2_HOLD_JUMP_") or str(r).startswith("E_EL_HOLD_JUMP_")
        for r in reasons
    )


def evaluate_snap_exception(cfg: Dict[str, Any], metrics: Dict[str, Any],
                            donor_state: Dict[str, Any], peak_rf2_kN: float,
                            reasons: Sequence[str]) -> Dict[str, Any]:
    """Opt-in documented snap exception (default disabled).

    Applies only when the sole breach is a Step-1 hold continuity jump AND all
    strict physics/integrity guards hold:
      - RF2 below 40% of peak at both hold end and cycle end,
      - healing count d == 0 and h == 0,
      - |E_fr hold-end jump| <= 10%,
      - RF2 falling (hold-end and cycle-end below donor RF2).
    """
    sc = cfg.get("cycle", {}).get("snap_exception") or {}
    out: Dict[str, Any] = {"enabled": bool(sc.get("enabled", False)), "eligible": False,
                           "criteria": {}, "reasons": []}
    if not out["enabled"]:
        return out
    if not reasons or not all(
        str(r).startswith(("RF2_HOLD_JUMP_", "E_EL_HOLD_JUMP_")) for r in reasons
    ):
        out["reasons"].append("BREACH_NOT_HOLD_JUMP_ONLY")
        return out
    thr = float(sc.get("rf2_below_pct_of_peak", 40.0))
    max_efr = float(sc.get("max_abs_e_fr_hold_jump_pct", 10.0))
    d_heal = int(metrics.get("d_healing_count") or 0)
    h_heal = int(metrics.get("h_healing_count") or 0)
    donor_rf2 = _clean_float((donor_state or {}).get("rf2_kN"))
    hold_rf2 = _clean_float(metrics.get("rf2_hold_end_kN"))
    end_rf2 = _clean_float(metrics.get("rf2_end_kN"))
    e_fr_jump = _clean_float(metrics.get("e_fr_hold_end_jump_pct"))
    crit = {
        "rf2_hold_end_pct_peak": (100.0 * hold_rf2 / peak_rf2_kN) if (hold_rf2 is not None and peak_rf2_kN > 0) else None,
        "rf2_end_pct_peak": (100.0 * end_rf2 / peak_rf2_kN) if (end_rf2 is not None and peak_rf2_kN > 0) else None,
        "rf2_below_threshold_pct": thr,
        "d_healing_count": d_heal, "h_healing_count": h_heal,
        "e_fr_hold_end_jump_pct": e_fr_jump, "max_abs_e_fr_pct": max_efr,
        "donor_rf2_kN": donor_rf2, "hold_end_rf2_kN": hold_rf2, "end_rf2_kN": end_rf2,
        "rf2_falling": bool(donor_rf2 is not None and hold_rf2 is not None and end_rf2 is not None
                            and hold_rf2 < donor_rf2 and end_rf2 < hold_rf2),
    }
    out["criteria"] = crit
    if d_heal != 0 or h_heal != 0:
        out["reasons"].append("HEALING_NONZERO")
    if e_fr_jump is None or abs(e_fr_jump) > max_efr:
        out["reasons"].append("E_FR_JUMP_EXCEEDS_LIMIT")
    if not crit["rf2_falling"]:
        out["reasons"].append("RF2_NOT_FALLING")
    if crit["rf2_hold_end_pct_peak"] is None or crit["rf2_end_pct_peak"] is None:
        out["reasons"].append("MISSING_RF2_FRACTION")
    elif max(crit["rf2_hold_end_pct_peak"], crit["rf2_end_pct_peak"]) >= thr:
        out["reasons"].append("RF2_NOT_BELOW_THRESHOLD")
    out["eligible"] = not out["reasons"]
    return out


def evaluate_documented_snap_accept(
    cfg: Dict[str, Any], metrics: Dict[str, Any], donor_state: Dict[str, Any],
    peak_rf2_kN: float, reasons: Sequence[str], *,
    history: Sequence[Dict[str, Any]], cycle: int, halving_level: int,
    coverage_enlarge_level: int, coverage_guard_passed: bool,
    coverage_guard_enabled: bool,
) -> Dict[str, Any]:
    """Generic disclosed documented snap acceptance for an invariant hold breach.

    Accepts a gate breach only when the sole breach is a Step-1 hold continuity
    jump, healing is zero (d/h), RF is falling (donor > hold end > cycle end),
    coverage guard passed, and the same hold jump has been reproduced across an
    advance-halving retry at the same coverage-enlargement level. This avoids
    repeated halvings that cannot change a fixed-displacement Step-1 hold while
    recording the exact hold percentage in the criteria manifest.
    """
    dc = (cfg.get("cycle") or {}).get("documented_snap_accept") or {}
    out: Dict[str, Any] = {"enabled": bool(dc.get("enabled", False)), "eligible": False,
                           "criteria": {}, "reasons": []}
    if not out["enabled"]:
        return out
    if not reasons or not all(
        str(r).startswith(("RF2_HOLD_JUMP_", "E_EL_HOLD_JUMP_")) for r in reasons
    ):
        out["reasons"].append("BREACH_NOT_HOLD_JUMP_ONLY")
        return out
    d_heal = int(metrics.get("d_healing_count") or 0)
    h_heal = int(metrics.get("h_healing_count") or 0)
    donor_rf2 = _clean_float((donor_state or {}).get("rf2_kN"))
    hold_rf2 = _clean_float(metrics.get("rf2_hold_end_kN"))
    end_rf2 = _clean_float(metrics.get("rf2_end_kN"))
    hold_jump = _clean_float(metrics.get("rf2_hold_end_jump_pct"))
    e_el_jump = _clean_float(metrics.get("e_el_hold_end_jump_pct"))
    e_fr_jump = _clean_float(metrics.get("e_fr_hold_end_jump_pct"))
    tol = float(dc.get("invariant_abs_tol_pct", 5.0e-4))
    hold_gate = float((cfg.get("cycle") or {}).get("hold_gate_pct", 5.0))
    allow_recovery = bool(dc.get("allow_step2_recovery_above_hold", True))
    hold_below_donor = bool(donor_rf2 is not None and hold_rf2 is not None and hold_rf2 < donor_rf2)
    end_below_donor = bool(donor_rf2 is not None and end_rf2 is not None and end_rf2 < donor_rf2)
    hold_downward = bool(hold_jump is not None and hold_jump < 0.0)
    if allow_recovery:
        falling = bool(hold_below_donor and end_below_donor and hold_downward)
    else:
        falling = bool(hold_below_donor and hold_rf2 is not None and end_rf2 is not None
                       and end_rf2 < hold_rf2 and hold_downward)
    step2_recovery_above_hold = bool(end_rf2 is not None and hold_rf2 is not None and end_rf2 >= hold_rf2)
    prior_matches: List[Dict[str, Any]] = []
    if hold_jump is not None:
        for r in history:
            if r.get("kind") != "CYCLE_ATTEMPT" or r.get("cycle") != cycle:
                continue
            prev_h = r.get("halving_level")
            prev_enl = r.get("coverage_enlarge_level")
            prev_jump = _clean_float(r.get("rf2_hold_end_jump_pct"))
            if (prev_h is None or prev_enl is None or prev_jump is None
                    or int(prev_h) >= int(halving_level)
                    or int(prev_enl) != int(coverage_enlarge_level)
                    or abs(prev_jump - hold_jump) > tol + 1e-12):
                continue
            prior_matches.append({
                "attempt_id": r.get("attempt_id"), "halving_level": int(prev_h),
                "coverage_enlarge_level": int(prev_enl),
                "rf2_hold_end_jump_pct": prev_jump,
            })
    exact_hold_pct = (round(float(hold_jump), 8) if hold_jump is not None else None)
    crit = {
        "policy": "documented_snap_accept_invariant_hold",
        "original_reasons": list(reasons),
        "rf2_hold_end_jump_pct_exact": exact_hold_pct,
        "e_el_hold_end_jump_pct_exact": round(float(e_el_jump), 8) if e_el_jump is not None else None,
        "e_fr_hold_end_jump_pct_exact": round(float(e_fr_jump), 6) if e_fr_jump is not None else None,
        "hold_gate_pct": hold_gate,
        "hold_jump_abs_excess_pct": (round(abs(float(hold_jump)) - hold_gate, 8)
                                      if hold_jump is not None else None),
        "d_healing_count": d_heal, "h_healing_count": h_heal,
        "donor_rf2_kN": donor_rf2, "hold_end_rf2_kN": hold_rf2, "end_rf2_kN": end_rf2,
        "rf2_falling": falling,
        "rf2_falling_policy": ("phase_aware_net_below_donor_allow_step2_recovery" if allow_recovery else "strict_monotonic_hold_and_end"),
        "rf2_hold_below_donor": hold_below_donor,
        "rf2_end_below_donor": end_below_donor,
        "rf2_hold_jump_downward": hold_downward,
        "rf2_step2_recovery_above_hold_allowed": allow_recovery,
        "rf2_step2_recovery_above_hold_observed": step2_recovery_above_hold,
        "rf2_hold_end_pct_peak": (100.0 * hold_rf2 / peak_rf2_kN) if (hold_rf2 is not None and peak_rf2_kN > 0) else None,
        "rf2_end_pct_peak": (100.0 * end_rf2 / peak_rf2_kN) if (end_rf2 is not None and peak_rf2_kN > 0) else None,
        "coverage_guard_enabled": bool(coverage_guard_enabled),
        "coverage_guard_passed": bool(coverage_guard_passed),
        "halving_level": int(halving_level), "coverage_enlarge_level": int(coverage_enlarge_level),
        "invariant_hold_across_halvings": len(prior_matches) > 0,
        "invariant_abs_tol_pct": tol,
        "prior_matching_attempts": prior_matches,
        "disclosed_as_documented_snap": bool(dc.get("disclose", True)),
    }
    out["criteria"] = crit
    if bool(dc.get("require_healing_zero", True)) and (d_heal != 0 or h_heal != 0):
        out["reasons"].append("HEALING_NONZERO")
    if bool(dc.get("require_falling_rf2", True)) and not falling:
        out["reasons"].append("RF2_NOT_FALLING")
    if bool(dc.get("require_coverage_guard_passed", True)) and not (
            coverage_guard_enabled and coverage_guard_passed):
        out["reasons"].append("COVERAGE_GUARD_NOT_PASSED")
    if bool(dc.get("require_invariant_hold_across_halvings", True)) and not prior_matches:
        out["reasons"].append("HOLD_JUMP_NOT_INVARIANT_ACROSS_HALVINGS")
    if hold_jump is None:
        out["reasons"].append("MISSING_RF2_HOLD_JUMP")
    out["eligible"] = not out["reasons"]
    return out


def is_invariant_healing_breach(
    reasons: Sequence[str],
    metrics: Dict[str, Any],
    *,
    same_healing_as_prev: bool = False,
) -> bool:
    """True iff the breach is hold/healing-only and healing is invariant under halving.

    Step-1-only healing is independent of Step-2 advance; Step-2 healing is treated as
    invariant only when the previous halved attempt reproduced identical healing counts.
    """
    if not reasons:
        return False
    inv_prefixes = (
        "RF2_HOLD_JUMP_", "E_EL_HOLD_JUMP_",
        "DAMAGE_HEALING_COUNT_", "HISTORY_HEALING_COUNT_",
    )
    if not all(str(r).startswith(inv_prefixes) for r in reasons):
        return False
    if not any(
        str(r).startswith(("DAMAGE_HEALING_COUNT_", "HISTORY_HEALING_COUNT_"))
        for r in reasons
    ):
        return False
    step1_heal = int(metrics.get("d_healing_count_step1") or 0) > 0 or int(
        metrics.get("h_healing_count_step1") or 0) > 0
    step2_heal = int(metrics.get("d_healing_count_step2") or 0) > 0 or int(
        metrics.get("h_healing_count_step2") or 0) > 0
    step1_only = step1_heal and not step2_heal
    return bool(step1_only or same_healing_as_prev)


def evaluate_path_ahead_guard(cfg: Dict[str, Any], metrics: Dict[str, Any],
                              donor_state: Dict[str, Any]) -> Dict[str, Any]:
    """DRIVER_PATHAHEAD_UPGRADE_V1 crack-path-ahead guard.

    Monotonic causal-path guard: a cycle whose measured crack tip regressed behind the
    donor tip (beyond ``max_tip_regression_mm``) or jumped ahead beyond
    ``max_tip_jump_mm`` is rejected as a non-physical path event.  Tip evidence is only
    checked when both donor and attempt report finite tip x coordinates.
    """
    guard = (cfg.get("path_ahead_guard") or (cfg.get("cycle") or {}).get("path_ahead_guard") or {})
    out: Dict[str, Any] = {"enabled": bool(guard.get("enabled", False)), "passed": True,
                           "reasons": [], "tip_ahead_mm": None, "tip_regression_mm": None}
    if not out["enabled"]:
        return out
    max_tip_xy = metrics.get("tip_max_x_xy_mm")
    tip_max_x = (_clean_float(max_tip_xy[0]) if isinstance(max_tip_xy, (list, tuple))
                 and len(max_tip_xy) >= 1 and _clean_float(max_tip_xy[0]) is not None else None)
    # Primary-component continuity: keep the donor primary crack tip anchored to the
    # component containing/nearest the previous primary tip; disconnected re-nucleated
    # secondary components are recorded/refined but are not misclassified as a path jump.
    tip_x = tip_max_x if tip_max_x is not None else _clean_float(metrics.get("tip_x_mm"))
    tip_y = (_clean_float(max_tip_xy[1]) if isinstance(max_tip_xy, (list, tuple)) and len(max_tip_xy) >= 2
             and _clean_float(max_tip_xy[1]) is not None else _clean_float(metrics.get("tip_y_mm")))
    donor_tip_x = _clean_float(donor_state.get("tip_max_x_mm"))
    if donor_tip_x is None:
        donor_tip_x = _clean_float(donor_state.get("tip_x_mm"))
    donor_tip_y = _clean_float(donor_state.get("tip_y_mm"))
    comps = metrics.get("d_ge05_components") or []
    if isinstance(comps, list) and comps and donor_tip_x is not None and donor_tip_y is not None:
        l0 = float((cfg or {}).get("l0_mm") or 0.0)
        tol = max(2.0 * l0, 1.0e-6)
        inside = []
        for c in comps:
            bb = c.get("bbox_mm") or []
            if len(bb) == 4 and bb[0] - tol <= donor_tip_x <= bb[1] + tol and bb[2] - tol <= donor_tip_y <= bb[3] + tol:
                inside.append(c)
        if inside:
            primary = max(inside, key=lambda c: int(c.get("node_count") or 0))
        else:
            def _bbox_dist(c):
                bb = c.get("bbox_mm") or [0, 0, 0, 0]
                dx = max(bb[0] - donor_tip_x, 0.0, donor_tip_x - bb[1])
                dy = max(bb[2] - donor_tip_y, 0.0, donor_tip_y - bb[3])
                return (dx * dx + dy * dy, -int(c.get("node_count") or 0))
            primary = min(comps, key=_bbox_dist)
        px = primary.get("max_x_tip_xy_mm") or []
        if len(px) >= 2 and _clean_float(px[0]) is not None and _clean_float(px[1]) is not None:
            tip_x = float(px[0]); tip_y = float(px[1])
            out["primary_component"] = primary
            out["secondary_components"] = [c for c in comps if c is not primary]
            out["tip_definition"] = "primary_component_containing_donor_tip_max_x_d_ge_0p5"
            out["attempt_primary_tip_x_mm"] = float(tip_x)
            out["attempt_primary_tip_y_mm"] = float(tip_y)
            out["attempt_secondary_component_count"] = len(out["secondary_components"])
    if tip_x is None or donor_tip_x is None:
        out["tip_evidence_missing"] = True
        return out
    if "tip_definition" not in out:
        out["tip_definition"] = "max_x_d_ge_0p5_across_components"
        out["attempt_primary_tip_x_mm"] = float(tip_x)
        out["attempt_primary_tip_y_mm"] = float(tip_y) if tip_y is not None else None
    out["attempt_tip_max_x_mm"] = float(tip_x)
    out["donor_tip_max_x_mm"] = float(donor_tip_x)
    ahead = float(tip_x) - float(donor_tip_x)
    out["tip_ahead_mm"] = round(ahead, 8)
    out["tip_regression_mm"] = round(max(0.0, -ahead), 8)
    max_reg = _clean_float(guard.get("max_tip_regression_mm"))
    max_jump = _clean_float(guard.get("max_tip_jump_mm"))
    if max_reg is not None and ahead < -float(max_reg) - 1e-12:
        out["reasons"].append(f"PATH_TIP_REGRESSION_{(-ahead):.6f}MM_GT_{float(max_reg):g}MM")
    if max_jump is not None and ahead > float(max_jump) + 1e-12:
        out["reasons"].append(f"PATH_TIP_JUMP_{ahead:.6f}MM_GT_{float(max_jump):g}MM")
    out["passed"] = not out["reasons"]
    return out


def coverage_rollback_policy_for_reasons(cfg: Dict[str, Any], reasons: Sequence[str], *,
                                         coverage_enlarge_level: int = 0,
                                         coverage_local_patch_level: int = 0) -> str:
    """Choose the coverage-guard rollback.

    Spatial coverage violations (damage nodes outside refined, secondary hotspot
    outside, tip-to-coarse boundary, coarse-ahead elements) are remedied by a local
    geometric patch around the exact offending coordinates. Halving advance alone
    cannot change spatial domain coverage and is never selected for those reasons
    while the local-patch remedy is enabled. Force/hold/healing issues are handled
    by the gate rollback separately.
    """
    guard = cfg.get("coverage_guard") or (cfg.get("cycle") or {}).get("coverage_guard") or {}
    lp = guard.get("local_patch") or {}
    policy = str(guard.get("coarse_ahead_policy", COVERAGE_ROLLBACK_ENLARGE))
    if policy not in COVERAGE_ROLLBACK_POLICIES:
        policy = COVERAGE_ROLLBACK_HALVE
    rs = [str(r) for r in (reasons or [])]
    has_ahead = any(r.startswith(COVERAGE_AHEAD_REASON_PREFIXES) for r in rs)
    has_damage = any(r.startswith(COVERAGE_DAMAGE_REASON_PREFIXES) for r in rs)
    has_tip = any(r.startswith(COVERAGE_TIP_REASON_PREFIXES) for r in rs)
    spatial = has_ahead or has_damage or has_tip
    if bool(lp.get("enabled", False)) and spatial:
        max_patch = max(0, int(lp.get("max_local_patches", 4)))
        if int(coverage_local_patch_level) < max_patch:
            return COVERAGE_ROLLBACK_LOCAL_PATCH
        if has_ahead and not (has_damage or has_tip):
            max_enlarge = int(guard.get("max_coarse_ahead_enlargements", 3))
            if policy == COVERAGE_ROLLBACK_ENLARGE and int(coverage_enlarge_level) < max_enlarge:
                return COVERAGE_ROLLBACK_ENLARGE
        return COVERAGE_ROLLBACK_STOP
    if policy == COVERAGE_ROLLBACK_ENLARGE and has_ahead:
        max_enlarge = int(guard.get("max_coarse_ahead_enlargements", 3))
        if int(coverage_enlarge_level) < max_enlarge:
            return COVERAGE_ROLLBACK_ENLARGE
        if has_damage:
            return COVERAGE_ROLLBACK_HALVE
        return COVERAGE_ROLLBACK_ENLARGE
    return COVERAGE_ROLLBACK_HALVE


def _pack_local_patch_centers(centers: Sequence[Sequence[Any]], radius_mm: float) -> List[List[float]]:
    """Greedily pack dense local-patch centers without dropping coverage.

    A point dropped because it lies within radius_mm of a retained center is
    covered by that retained patch disc, so every original center coordinate
    remains within patch radius of the returned centers.
    """
    packed: List[List[float]] = []
    r = max(0.0, float(radius_mm))
    for xy in centers:
        if not isinstance(xy, (list, tuple)) or len(xy) < 2:
            continue
        cx = _clean_float(xy[0]); cy = _clean_float(xy[1])
        if cx is None or cy is None:
            continue
        if any(math.hypot(cx - kx, cy - ky) <= r + 1e-12 for kx, ky in packed):
            continue
        packed.append([float(cx), float(cy)])
    return packed


def build_coverage_local_patch_spec(cfg: Dict[str, Any], raw: Dict[str, Any],
                                    *, patch_level: int = 1) -> Optional[Dict[str, Any]]:
    """Build a bounded local refinement patch around exact guard-offending coordinates."""
    if not isinstance(raw, dict):
        return None
    guard = cfg.get("coverage_guard") or (cfg.get("cycle") or {}).get("coverage_guard") or {}
    lp = guard.get("local_patch") or {}
    if not bool(lp.get("enabled", False)):
        return None
    l0 = _clean_float(cfg.get("l0_mm")) or 0.0
    if l0 <= 0.0:
        return None
    radius_l0 = _clean_float(lp.get("radius_l0_mult"))
    if radius_l0 is None or radius_l0 <= 0.0:
        radius_l0 = 4.0
    radius_mm = float(radius_l0) * l0
    geom = cfg.get("geometry") or {}
    pb = tuple(float(x) for x in (geom.get("plate_bounds") or [0.0, 1.0, 0.0, 1.0]))
    rg = ((cfg.get("cycle") or {}).get("refinement") or {}).get("red_green") or {}
    corr = rg.get("corridor") if isinstance(rg.get("corridor"), dict) else {}
    hole_clear = float(corr.get("hole_clearance_mm", guard.get("hole_clearance_mm", 0.0)))
    hole_pockets: List[Tuple[float, float, float]] = []
    for v in geom.get("voids") or []:
        hole_pockets.append((float(v["x"]), float(v["y"]), float(v["r"])))
    if not hole_pockets and geom.get("hole_center") is not None:
        hole_pockets.append((float(geom["hole_center"][0]), float(geom["hole_center"][1]),
                             float(geom["hole_radius"])))
    centers: List[List[float]] = []
    seen = set()
    sources: Dict[str, int] = {}
    skipped_exempt = 0

    def add_center(x: Any, y: Any, source: str, force_exact: bool = False) -> None:
        nonlocal skipped_exempt
        cx = _clean_float(x); cy = _clean_float(y)
        if cx is None or cy is None:
            return
        if not (math.isfinite(cx) and math.isfinite(cy)):
            return
        if (cx < pb[0] - 1e-8 or cx > pb[1] + 1e-8 or cy < pb[2] - 1e-8 or cy > pb[3] + 1e-8):
            return
        if hole_clear > 0.0 and hole_pockets and any(
                math.hypot(cx - hx, cy - hy) - hr < hole_clear - 1e-12 for hx, hy, hr in hole_pockets):
            disc_clear = all(math.hypot(cx - hx, cy - hy) - hr >= radius_mm - 1e-12 for hx, hy, hr in hole_pockets)
            if not (force_exact and disc_clear):
                skipped_exempt += 1
                return
        key = (round(cx, 8), round(cy, 8))
        if key in seen:
            return
        seen.add(key); centers.append([float(cx), float(cy)])
        sources[source] = int(sources.get(source, 0)) + 1

    for xy in raw.get("damage_outside_refined_new_node_xy_mm") or []:
        if isinstance(xy, (list, tuple)) and len(xy) >= 2:
            add_center(xy[0], xy[1], "damage_outside_refined", force_exact=True)
    for xy in raw.get("coarse_h_incident_node_xy_mm") or []:
        if isinstance(xy, (list, tuple)) and len(xy) >= 2:
            add_center(xy[0], xy[1], "coarse_h_incident", force_exact=True)
    sec_out = int(raw.get("secondary_hotspot_outside_refined_count") or 0)
    sec_base = int(raw.get("secondary_hotspot_outside_refined_baseline_count") or 0)
    if sec_out > max(0, sec_base):
        for comp in raw.get("secondary_hotspot_outside_refined_components") or []:
            cen = comp.get("centroid_xy_mm") or []
            if len(cen) >= 2:
                add_center(cen[0], cen[1], "secondary_hotspot_outside")
            for xy in comp.get("outside_node_xy_mm") or []:
                if isinstance(xy, (list, tuple)) and len(xy) >= 2:
                    add_center(xy[0], xy[1], "secondary_hotspot_outside")
    tip = raw.get("tip_xy_mm") or []
    dist = _clean_float(raw.get("tip_to_coarse_refined_boundary_mm"))
    margin = float(guard.get("tip_margin_l0", 2.0)) * l0
    if len(tip) >= 2 and dist is not None and dist <= margin + 1e-12:
        tx = _clean_float(tip[0]); ty = _clean_float(tip[1])
        if tx is not None and ty is not None:
            add_center(tx, ty, "tip_within_2l0_coarse_boundary")
            near = raw.get("tip_nearest_coarse_elem_centroid_xy_mm") or []
            if len(near) >= 2:
                nx = _clean_float(near[0]); ny = _clean_float(near[1])
                if nx is not None and ny is not None:
                    add_center(nx, ny, "tip_within_2l0_coarse_boundary")
                    vx, vy = nx - tx, ny - ty
                    vn = math.hypot(vx, vy)
                    if vn > 1e-12:
                        ux, uy = vx / vn, vy / vn
                        for k in range(1, 5):
                            add_center(tx + ux * k * l0, ty + uy * k * l0, "tip_directional_ahead")
            elif tx is not None and ty is not None:
                add_center(tx + l0, ty, "tip_directional_ahead")
    if int(raw.get("tip_ahead_4l0_coarse_elems") or 0) > 0:
        samples = (raw.get("tip_ahead_4l0_coarse_all_sample")
                   or raw.get("tip_ahead_4l0_coarse_sample") or [])
        for s in samples:
            add_center(s.get("cx"), s.get("cy"), "coarse_ahead_element")
    if not centers:
        return None
    raw_center_count = len(centers)
    packed_centers = _pack_local_patch_centers(centers, radius_mm)
    if not packed_centers:
        return None
    return {
        "enabled": True, "policy": COVERAGE_ROLLBACK_LOCAL_PATCH,
        "patch_level": int(patch_level), "radius_mm": radius_mm,
        "radius_l0_mult": float(radius_l0), "centers_mm": packed_centers,
        "candidate_centers_count": int(raw_center_count),
        "centers_count": len(packed_centers),
        "sources": sources, "skipped_hole_clearance_exempt_centers": int(skipped_exempt),
        "metadata": {
            "damage_outside_new_nodes": int(raw.get("damage_outside_refined_new_nodes") or 0),
            "secondary_hotspot_outside_count": int(sec_out),
            "tip_to_coarse_boundary_mm": dist,
            "coarse_ahead_elems": int(raw.get("tip_ahead_4l0_coarse_elems") or 0),
        },
    }


def merge_coverage_local_patch_specs(old_spec: Optional[Dict[str, Any]],
                                     new_spec: Optional[Dict[str, Any]],
                                     *, patch_level: int = 1) -> Optional[Dict[str, Any]]:
    """Union exact local-patch centers across consecutive spatial rejections."""
    specs = [s for s in (old_spec, new_spec) if isinstance(s, dict)]
    if not specs:
        return None
    l0_radius = max((_clean_float(s.get("radius_mm")) or 0.0) for s in specs)
    centers: List[List[float]] = []; seen = set(); sources: Dict[str, int] = {}
    skipped = 0
    for s in specs:
        skipped += int(s.get("skipped_hole_clearance_exempt_centers") or 0)
        for k, v in (s.get("sources") or {}).items():
            sources[str(k)] = int(sources.get(str(k), 0)) + int(v or 0)
        for xy in s.get("centers_mm") or []:
            if not isinstance(xy, (list, tuple)) or len(xy) < 2:
                continue
            cx = _clean_float(xy[0]); cy = _clean_float(xy[1])
            if cx is None or cy is None:
                continue
            key = (round(cx, 8), round(cy, 8))
            if key in seen:
                continue
            seen.add(key); centers.append([cx, cy])
    latest = specs[-1]
    packed_centers = _pack_local_patch_centers(centers, l0_radius)
    if not packed_centers:
        return None
    return {
        "enabled": True, "policy": COVERAGE_ROLLBACK_LOCAL_PATCH,
        "patch_level": int(patch_level), "radius_mm": l0_radius,
        "radius_l0_mult": max((_clean_float(s.get("radius_l0_mult")) or 0.0) for s in specs),
        "centers_mm": packed_centers,
        "candidate_centers_count": len(centers),
        "centers_count": len(packed_centers),
        "sources": sources,
        "skipped_hole_clearance_exempt_centers": int(skipped),
        "metadata": latest.get("metadata") or {},
    }


def _predictive_cfg(cfg: Dict[str, Any]) -> Dict[str, Any]:
    return (cfg.get("cycle") or {}).get("predictive_refinement") or {}


def _predictive_v2_cfg(cfg: Dict[str, Any]) -> Dict[str, Any]:
    pc = _predictive_cfg(cfg)
    v2 = pc.get("v2")
    return v2 if isinstance(v2, dict) else {}


def _predictive_v2_enabled(cfg: Dict[str, Any]) -> bool:
    pc = _predictive_cfg(cfg)
    v2 = _predictive_v2_cfg(cfg)
    return bool(pc.get("v2_enabled", False)
                or str(pc.get("version") or "").strip().lower() == "v2"
                or v2.get("enabled", False))


def _predictive_v3_cfg(cfg: Dict[str, Any]) -> Dict[str, Any]:
    pc = _predictive_cfg(cfg)
    v3 = pc.get("v3")
    return v3 if isinstance(v3, dict) else {}


def _predictive_v3_enabled(cfg: Dict[str, Any]) -> bool:
    pc = _predictive_cfg(cfg)
    v3 = _predictive_v3_cfg(cfg)
    aa = (cfg.get("cycle") or {}).get("adaptive_advance") or {}
    return bool(pc.get("v3_enabled", False)
                or str(pc.get("version") or "").strip().lower() == "v3"
                or v3.get("enabled", False)
                or aa.get("v3_enabled", False))


def _predictive_v4_cfg(cfg: Dict[str, Any]) -> Dict[str, Any]:
    pc = _predictive_cfg(cfg); v4 = pc.get("v4")
    return v4 if isinstance(v4, dict) else {}


def _predictive_v4_enabled(cfg: Dict[str, Any]) -> bool:
    pc = _predictive_cfg(cfg); v4 = _predictive_v4_cfg(cfg)
    aa = (cfg.get("cycle") or {}).get("adaptive_advance") or {}
    return bool(pc.get("v4_enabled", False)
                or str(pc.get("version") or "").strip().lower() == "v4"
                or v4.get("enabled", False) or aa.get("v4_enabled", False))


def _geometry_holes(cfg: Dict[str, Any]) -> List[Dict[str, float]]:
    geom = cfg.get("geometry") or {}; holes = []
    for v in geom.get("voids") or []:
        holes.append({"x": float(v["x"]), "y": float(v["y"]), "r": float(v["r"])})
    if not holes and geom.get("hole_center") is not None:
        holes.append({"x": float(geom["hole_center"][0]), "y": float(geom["hole_center"][1]),
                      "r": float(geom["hole_radius"])})
    return holes


def build_hole_secondary_protection_sectors(cfg: Dict[str, Any], tips: List[Dict[str, Any]], *,
                                             incoming_primary_tip_xy_mm: Optional[List[float]] = None,
                                             persisted_sector_directions: Optional[Dict[str, List[float]]] = None
                                             ) -> List[Dict[str, Any]]:
    """V4.2/V4.3 generic narrow directional hole-ligament wedge toward far boundary/next obstacle."""
    if not _predictive_v4_enabled(cfg):
        return []
    v4 = _predictive_v4_cfg(cfg); hs = v4.get("secondary_hole_protection") or {}
    if not bool(hs.get("enabled", True)):
        return []
    l0 = float(cfg["l0_mm"]); trigger = float(hs.get("primary_tip_hole_rim_trigger_l0_mult", 6.0)) * l0
    grow = float(hs.get("sector_radius_hole_plus_l0_mult", 6.0)) * l0
    core_deg = float(hs.get("wedge_core_half_angle_deg", 30.0))
    ring1_deg = float(hs.get("wedge_ring1_half_angle_deg", 60.0))
    ring2_deg = float(hs.get("wedge_ring2_half_angle_deg", 75.0))
    if not (0.0 < core_deg <= ring1_deg <= ring2_deg < 90.0):
        raise ValueError(f"invalid V4.2 wedge half-angles core={core_deg} ring1={ring1_deg} ring2={ring2_deg}")
    primary = next((t for t in tips if t.get("role") == "primary"), tips[0] if tips else None)
    if not primary or not primary.get("tip_xy_mm"):
        return []
    tx, ty = float(primary["tip_xy_mm"][0]), float(primary["tip_xy_mm"][1])
    persisted = persisted_sector_directions or {}
    sectors = []
    holes = _geometry_holes(cfg)
    for i, h in enumerate(holes):
        sid = f"hole_sector_{i}"
        dx, dy = h["x"] - tx, h["y"] - ty; dist_center = math.hypot(dx, dy); rim = max(0.0, dist_center - h["r"])
        if dist_center <= 1e-12 or rim > trigger + 1e-12:
            continue
        raw_ux, raw_uy = dx / dist_center, dy / dist_center
        anchor = None; anchor_source = None
        if incoming_primary_tip_xy_mm is not None:
            px, py = float(incoming_primary_tip_xy_mm[0]), float(incoming_primary_tip_xy_mm[1])
            ax, ay = h["x"] - px, h["y"] - py; ad = math.hypot(ax, ay)
            if ad > 1e-12:
                anchor = (ax / ad, ay / ad); anchor_source = "previous_accepted_tip_to_hole_center"
        ps = persisted.get(sid)
        if isinstance(ps, (list, tuple)) and len(ps) == 2:
            pd = math.hypot(float(ps[0]), float(ps[1]))
            if pd > 1e-12:
                pdir = (float(ps[0]) / pd, float(ps[1]) / pd)
                if anchor is None or (anchor[0] * pdir[0] + anchor[1] * pdir[1]) >= 0.95:
                    anchor = pdir; anchor_source = "persisted_prior_attempt_sector_direction"
        backward = bool(anchor is not None and (raw_ux * anchor[0] + raw_uy * anchor[1]) < 0.0)
        far_side = bool(anchor is not None and ((tx - h["x"]) * anchor[0] + (ty - h["y"]) * anchor[1]) > 0.0)
        flip_prevented = bool(anchor is not None and (backward or far_side))
        if flip_prevented:
            ux, uy = anchor
            axis_policy = "persisted_incoming_tip_to_hole_anchor_no_backward_ray"
        else:
            ux, uy = raw_ux, raw_uy
            axis_policy = "tip_through_obstacle_center_to_nearest_far_side_boundary_or_next_obstacle"
        radius = float(h["r"] + grow); extent = radius - float(h["r"]); side = "fixed_r_plus_6l0"
        policy = str(hs.get("sector_radius_policy", "hole_rim_to_nearest_far_side_boundary"))
        if policy == "hole_rim_to_nearest_far_side_boundary":
            pb = (cfg.get("geometry") or {}).get("plate_bounds") or [0.0, 1.0, 0.0, 1.0]
            x0, x1, y0, y1 = (float(v) for v in pb[:4]); cands = []
            if ux > 1e-12: cands.append(((x1 - h["x"]) / ux, "right"))
            elif ux < -1e-12: cands.append(((x0 - h["x"]) / ux, "left"))
            if uy > 1e-12: cands.append(((y1 - h["y"]) / uy, "top"))
            elif uy < -1e-12: cands.append(((y0 - h["y"]) / uy, "bottom"))
            for j, h2 in enumerate(holes):
                if j == i:
                    continue
                rx = h2["x"] - h["x"]; ry = h2["y"] - h["y"]
                proj = rx * ux + ry * uy; perp = abs(-rx * uy + ry * ux)
                if proj > 0.0 and perp < float(h2["r"]) - 1e-12:
                    hit_ob = proj - math.sqrt(max(0.0, float(h2["r"]) ** 2 - perp ** 2))
                    if hit_ob > 0.0:
                        cands.append((hit_ob, f"obstacle_{j}"))
            cands = [(float(t), s) for t, s in cands if t > 0.0]
            if cands:
                hit, side = min(cands, key=lambda z: z[0]); radius = max(radius, hit); extent = radius - float(h["r"])
        cap_sector = bool(flip_prevented and far_side)
        capped = False
        if cap_sector:
            cap_radius = float(h["r"] + grow)
            if radius > cap_radius + 1e-12:
                radius = cap_radius; extent = max(0.0, radius - float(h["r"])); capped = True
        if extent <= 1e-12:
            continue
        sectors.append({
            "id": sid, "hole_center_xy_mm": [float(h["x"]), float(h["y"])],
            "hole_radius_mm": float(h["r"]), "primary_tip_xy_mm": [tx, ty],
            "primary_tip_to_hole_rim_mm": float(rim), "trigger_distance_mm": float(trigger),
            "far_side_direction_xy": [float(ux), float(uy)],
            "sector_radius_mm": float(radius), "sector_radius_policy": policy,
            "ligament_extent_from_hole_rim_mm": float(extent), "nearest_boundary_side": side,
            "growth_margin_mm": float(grow),
            "wedge_enabled": True, "wedge_axis_policy": axis_policy,
            "sector_anchor_policy": axis_policy, "sector_anchor_source": anchor_source,
            "sector_flip_prevented": flip_prevented, "backward_ray_forbidden": backward,
            "far_side_renucleation_detected": far_side,
            "sector_radius_capped": capped,
            "wedge_core_half_angle_deg": core_deg, "wedge_ring1_half_angle_deg": ring1_deg,
            "wedge_ring2_half_angle_deg": ring2_deg,
            "wedge_core_cosine_min": float(math.cos(math.radians(core_deg))),
            "wedge_ring1_cosine_min": float(math.cos(math.radians(ring1_deg))),
            "wedge_ring2_cosine_min": float(math.cos(math.radians(ring2_deg))),
            "far_side_only": True,
            "core_h_mm": 0.5 * l0, "ring1_width_mm": l0, "ring2_width_mm": 2.0 * l0,
            "enabled": True,
        })
    return sectors


def v2_element_budget_status(cfg: Dict[str, Any], elems: int) -> Dict[str, Any]:
    v2 = _predictive_v2_cfg(cfg)
    b = v2.get("element_budget") or {}
    target_max = int(b.get("target_max", 14000))
    review_max = int(b.get("review_max", 16000))
    n = int(elems)
    status = ("within_target" if n <= target_max else
              ("above_target_within_review_cap" if n <= review_max else "review_required_above_cap"))
    return {"target_max": target_max, "review_max": review_max, "elems": n,
            "status": status, "target_exceeded": bool(n > target_max),
            "review_cap_exceeded": bool(n > review_max),
            "shrink_scales": [float(x) for x in (b.get("shrink_scales") or [1.0, 0.75, 0.5, 0.25, 0.1])]}


def assert_v2_element_budget_solvable(cfg: Dict[str, Any], elems: int) -> Dict[str, Any]:
    st = v2_element_budget_status(cfg, elems)
    if st["review_cap_exceeded"]:
        raise RuntimeError(
            f"ELEMENT_BUDGET_EXCEEDED_REVIEW_REQUIRED: final_elems={st['elems']} > "
            f"review_max={st['review_max']}; target_max={st['target_max']}; solver not run")
    return st


def _classify_v2_active_components(obs: List[Dict[str, Any]], cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Fresh per-cycle active-tip classification (no cumulative capsule memory)."""
    if not obs:
        return {"active": [], "inactive": [], "current": []}
    l0 = float(cfg["l0_mm"])
    v2 = _predictive_v2_cfg(cfg)
    eps = float(v2.get("active_growth_l0_mult", 0.05)) * l0
    prev_acc = [o for o in obs[:-1] if o.get("accepted")]
    prev = prev_acc[-1] if prev_acc else (obs[-2] if len(obs) >= 2 else None)
    cur = obs[-1]
    enriched = []
    if not cur.get("components"):
        return {"active": [], "inactive": [], "current": []}
    if prev is None:
        for c in cur["components"]:
            cc = copy.deepcopy(c); cc["growth_mm"] = None; cc["new_component"] = False
            cc["active"] = True
            enriched.append(cc)
    else:
        pcomps = prev.get("components") or []
        for c in cur["components"]:
            cc = copy.deepcopy(c)
            tx, ty = cc["tip_xy_mm"]
            if pcomps:
                near = min(pcomps, key=lambda q: math.hypot(q["tip_xy_mm"][0] - tx, q["tip_xy_mm"][1] - ty))
                growth = math.hypot(tx - near["tip_xy_mm"][0], ty - near["tip_xy_mm"][1])
            else:
                growth = None
            cc["growth_mm"] = None if growth is None else float(growth)
            cc["new_component"] = bool(not pcomps or (growth is not None and growth > max(eps, 2.0 * l0)))
            cc["active"] = bool(growth is None or growth > eps or len(cur["components"]) == 1)
            enriched.append(cc)
    active = [c for c in enriched if c.get("active")]
    if not active:
        lead = max(enriched, key=lambda c: (float(c.get("node_count") or 0), c["tip_xy_mm"][0]))
        lead["active"] = True
        active = [lead]
    active.sort(key=lambda c: (-(float(c.get("growth_mm") or 0.0)), -int(c.get("node_count") or 0)))
    for i, c in enumerate(active):
        c["component_id"] = "primary" if i == 0 else "secondary_%d" % (i - 1)
        c["role"] = "primary" if i == 0 else "secondary"
    inactive = []
    for i, c in enumerate([c for c in enriched if not c.get("active")]):
        c["component_id"] = "inactive_%d" % i
        c["role"] = "inactive"
        inactive.append(c)
    return {"active": active, "inactive": inactive, "current": enriched}


def _components_from_history_row(row: Dict[str, Any]) -> List[Dict[str, Any]]:
    comps = row.get("damage_components") or row.get("d_ge05_components") or []
    out = []
    for c in comps if isinstance(comps, list) else []:
        if not isinstance(c, dict):
            continue
        tip = c.get("tip_xy_mm") or c.get("max_x_tip_xy_mm")
        bbox = c.get("bbox_mm")
        if not (isinstance(tip, (list, tuple)) and len(tip) >= 2):
            continue
        tx, ty = float(tip[0]), float(tip[1])
        if not (isinstance(bbox, (list, tuple)) and len(bbox) >= 4):
            bbox = [tx, tx, ty, ty]
        out.append({"tip_xy_mm": [tx, ty], "bbox_mm": [float(v) for v in bbox[:4]],
                    "node_count": int(c.get("node_count") or 1),
                    "peak_d": _clean_float(c.get("peak_d"))})
    if not out:
        tx = _clean_float(row.get("primary_tip_x_mm"))
        ty = _clean_float(row.get("primary_tip_y_mm"))
        if tx is None:
            tx = _clean_float(row.get("tip_max_x_mm"))
        if ty is None:
            ty = _clean_float(row.get("tip_y_mm"))
        if tx is not None and ty is not None:
            out.append({"tip_xy_mm": [tx, ty], "bbox_mm": [tx, tx, ty, ty],
                        "node_count": 1, "peak_d": _clean_float(row.get("max_d_end"))})
    out.sort(key=lambda c: (-int(c.get("node_count") or 0), -float(c["tip_xy_mm"][0])))
    for i, c in enumerate(out):
        c["component_id"] = "primary" if i == 0 else f"secondary_{i-1}"
        c["role"] = "primary" if i == 0 else "secondary"
    return out


def _predictive_observations(history_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    obs = []
    for r in history_rows or []:
        if not isinstance(r, dict):
            continue
        if r.get("kind") not in ("COARSE_DONOR", "CYCLE_ATTEMPT"):
            continue
        u2 = _clean_float(r.get("u2_end_mm"))
        if u2 is None:
            u2 = _clean_float(r.get("u2_mm"))
        if u2 is None:
            continue
        comps = _components_from_history_row(r)
        if not comps:
            continue
        obs.append({"attempt_id": r.get("attempt_id"), "cycle": r.get("cycle"),
                    "accepted": bool(r.get("accepted")) if r.get("kind") == "CYCLE_ATTEMPT" else True,
                    "status": r.get("status"), "u2_mm": float(u2),
                    "components": comps})
    return obs


def predict_tip_extensions(observations: List[Dict[str, Any]], proposed_advance_mm: float,
                           cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Predict primary+secondary tip extension/direction from prior accepted/rejected observations."""
    pc = _predictive_cfg(cfg); l0 = float(cfg["l0_mm"]); caps = pc.get("capsule") or {}
    v2 = _predictive_v2_enabled(cfg)
    min_samples = int(caps.get("uncertain_direction_min_samples", 2))
    ang_lim = float(caps.get("uncertain_direction_angle_deg", 20.0))
    adv = max(0.0, float(proposed_advance_mm))
    if not observations:
        return []
    curr = observations[-1]
    prevobs = observations[:-1]
    results = []
    for comp in curr["components"]:
        tip = comp["tip_xy_mm"]; pairs = []
        for po in reversed(prevobs):
            if po["u2_mm"] == curr["u2_mm"]:
                continue
            cand = min(po["components"], key=lambda q: math.hypot(q["tip_xy_mm"][0] - tip[0], q["tip_xy_mm"][1] - tip[1]))
            dist = math.hypot(cand["tip_xy_mm"][0] - tip[0], cand["tip_xy_mm"][1] - tip[1])
            du = abs(curr["u2_mm"] - po["u2_mm"])
            if du > 1e-12:
                pairs.append({"prev": cand["tip_xy_mm"], "curr": tip, "distance": dist, "du": du,
                              "rate": dist / du,
                              "vec": [(tip[0] - cand["tip_xy_mm"][0]) / dist if dist > 1e-12 else 0.0,
                                      (tip[1] - cand["tip_xy_mm"][1]) / dist if dist > 1e-12 else 0.0]})
            if len(pairs) >= 4:
                break
        pairs = list(reversed(pairs))
        rate = pairs[-1]["rate"] if pairs else 0.0
        pred_ext = max(0.0, rate * adv)
        dirs = [p["vec"] for p in pairs if p["distance"] > 1e-12]
        if dirs:
            ux = sum(v[0] for v in dirs) / len(dirs); uy = sum(v[1] for v in dirs) / len(dirs)
            norm = math.hypot(ux, uy); direction = [ux / norm, uy / norm] if norm > 1e-12 else None
        else:
            direction = None
        uncertain = True
        if direction is not None and len(dirs) >= min_samples:
            uncertain = False
            for v in dirs:
                dot = max(-1.0, min(1.0, v[0] * direction[0] + v[1] * direction[1]))
                if math.degrees(math.acos(dot)) > ang_lim + 1e-9:
                    uncertain = True
                    break
        ahead = min(float(caps.get("max_ahead_l0_mult", 10.0 if v2 else 12.0)) * l0,
                    max(float(caps.get("min_ahead_l0_mult", 6.0)) * l0,
                        pred_ext + float(caps.get("safety_ahead_l0_mult", 4.0)) * l0))
        halfw = max(float(caps.get("min_lateral_half_l0_mult", 2.5 if v2 else 3.0)) * l0,
                    float(caps.get("lateral_half_fraction", 0.30 if v2 else 0.35)) * ahead)
        results.append({
            "component_id": comp.get("component_id"), "role": comp.get("role"),
            "tip_xy_mm": tip, "bbox_mm": comp["bbox_mm"], "node_count": comp.get("node_count"),
            "predicted_extension_mm": float(pred_ext), "growth_rate_mm_per_mm": float(rate),
            "direction_xy": direction, "direction_uncertain": bool(uncertain),
            "direction_samples": len(dirs),
            "ahead_length_mm": float(ahead), "lateral_half_width_mm": float(halfw),
            "kind": "disc" if uncertain else "capsule",
        })
    return results


def build_predictive_capsules(tips: List[Dict[str, Any]], cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    pc = _predictive_cfg(cfg); caps = pc.get("capsule") or {}; l0 = float(cfg["l0_mm"]); v2 = _predictive_v2_enabled(cfg)
    out = []
    for i, t in enumerate(tips):
        ox, oy = t["tip_xy_mm"]; ahead = float(t["ahead_length_mm"]); halfw = float(t["lateral_half_width_mm"])
        kind = t.get("kind") or ("disc" if t.get("direction_uncertain", True) else "capsule")
        direction = t.get("direction_xy") or [1.0, 0.0]
        out.append({
            "id": f"predictive_{i}", "component_id": t.get("component_id"), "role": t.get("role"),
            "kind": kind, "origin_xy_mm": [float(ox), float(oy)],
            "direction_xy": [float(direction[0]), float(direction[1])],
            "ahead_length_mm": float(ahead), "lateral_half_width_mm": float(halfw),
            "behind_length_mm": float(caps.get("behind_l0_mult", 0.5)) * l0,
            "core_h_mm": float(caps.get("core_h_over_l0", 0.5)) * l0,
            "ring1_width_mm": float(caps.get("ring1_width_l0_mult", 1.0 if v2 else 2.0)) * l0,
            "ring2_width_mm": float(caps.get("ring2_width_l0_mult", 1.0 if v2 else 4.0)) * l0,
            "ring1_h_mm": float(caps.get("ring1_h_over_l0", 1.0)) * l0,
            "ring2_h_mm": float(caps.get("ring2_h_over_l0", 2.0)) * l0,
            "predicted_extension_mm": float(t.get("predicted_extension_mm", 0.0)),
            "direction_uncertain": bool(t.get("direction_uncertain", kind == "disc")),
            "active": bool(t.get("active", True)),
        })
    return out


def audit_presolve_predictive_coverage(cfg: Dict[str, Any], tips: List[Dict[str, Any]],
                                         capsules: List[Dict[str, Any]],
                                         proposed_advance_mm: float) -> Dict[str, Any]:
    """V3 pre-solve audit: enlarge predicted capsule BEFORE solve if required."""
    pc = _predictive_cfg(cfg); v3 = _predictive_v3_cfg(cfg)
    pa = pc.get("presolve_audit") or v3.get("presolve_audit") or {}
    out: Dict[str, Any] = {"enabled": bool(_predictive_v3_enabled(cfg) and pa.get("enabled", False)),
                           "policy": "v3_presolve_predicted_extent_plus_margin_audit",
                           "decisions": [], "enlarged_count": 0}
    if not out["enabled"] or not tips or not capsules:
        return out
    l0 = float(cfg["l0_mm"])
    margin = float(pa.get("margin_l0_mult", 4.0)) * l0
    caps_cfg = pc.get("capsule") or {}
    min_lat = float(caps_cfg.get("min_lateral_half_l0_mult", 2.5)) * l0
    lat_frac = float(caps_cfg.get("lateral_half_fraction", 0.30))
    adv = max(0.0, float(proposed_advance_mm))
    for tip, cap in zip(tips, capsules):
        if not isinstance(cap, dict) or not cap.get("active", True):
            continue
        rate = max(0.0, float(tip.get("growth_rate_mm_per_mm") or 0.0))
        pred_ext = rate * adv
        required_ahead = pred_ext + margin
        prior_ahead = float(cap.get("ahead_length_mm") or 0.0)
        enlarged = bool(required_ahead > prior_ahead + 1e-12)
        new_ahead = max(prior_ahead, required_ahead) if enlarged else prior_ahead
        new_halfw = float(cap.get("lateral_half_width_mm") or 0.0)
        if enlarged:
            new_halfw = max(new_halfw, min_lat, lat_frac * new_ahead)
            cap["ahead_length_mm"] = float(new_ahead)
            cap["lateral_half_width_mm"] = float(new_halfw)
            cap["predicted_extension_mm"] = max(float(cap.get("predicted_extension_mm") or 0.0), pred_ext)
            out["enlarged_count"] += 1
        out["decisions"].append({
            "component_id": cap.get("component_id"), "kind": cap.get("kind"),
            "growth_rate_mm_per_mm": rate, "advance_mm": adv,
            "predicted_extension_mm": pred_ext, "margin_mm": margin,
            "required_ahead_mm": required_ahead, "prior_ahead_mm": prior_ahead,
            "new_ahead_mm": new_ahead, "prior_lateral_half_width_mm": float(cap.get("lateral_half_width_mm") or 0.0),
            "new_lateral_half_width_mm": new_halfw, "enlarged_before_solve": enlarged,
        })
    return out


def build_rejected_retry_region(cfg: Dict[str, Any], components: List[Dict[str, Any]],
                                tip_xy_mm: Optional[List[float]] = None,
                                prior_components: Optional[List[Dict[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    pc = _predictive_cfg(cfg); rr = pc.get("rejected_retry") or {}
    if not bool(rr.get("enabled", True)) or not components:
        return None
    l0 = float(cfg["l0_mm"]); v2 = _predictive_v2_enabled(cfg)
    margin = float(rr.get("safety_margin_l0_mult", 4.0)) * l0
    xs = []; ys = []; regions = []
    if v2 and prior_components:
        def add_region(pxs, pys, newflag, cid=None):
            if not pxs or not pys:
                return
            x0, x1, y0, y1 = min(pxs), max(pxs), min(pys), max(pys)
            xs.extend([x0, x1]); ys.extend([y0, y1])
            regions.append({"bbox_mm": [x0 - margin, x1 + margin, y0 - margin, y1 + margin],
                            "rejected_extent_bbox_mm": [x0, x1, y0, y1],
                            "component_id": cid, "new_component_or_extent": bool(newflag)})
        for c in components:
            b = [float(x) for x in (c.get("bbox_mm") or [])]
            t = [float(x) for x in (c.get("tip_xy_mm") or [])]
            if len(t) < 2:
                continue
            near = min(prior_components, key=lambda q: math.hypot(float(q["tip_xy_mm"][0]) - t[0], float(q["tip_xy_mm"][1]) - t[1]))
            pbbox = [float(x) for x in (near.get("bbox_mm") or [])]
            ptip = [float(x) for x in near["tip_xy_mm"]]
            overlaps = bool(len(b) >= 4 and len(pbbox) >= 4 and b[0] <= pbbox[1] + 1e-9 and b[1] >= pbbox[0] - 1e-9 and b[2] <= pbbox[3] + 1e-9 and b[3] >= pbbox[2] - 1e-9)
            if len(b) < 4 or (math.hypot(t[0] - ptip[0], t[1] - ptip[1]) > 2.0 * l0 and not overlaps):
                add_region([b[0], b[1], t[0]] if len(b) >= 4 else [t[0]],
                           [b[2], b[3], t[1]] if len(b) >= 4 else [t[1]], True, c.get("component_id"))
                continue
            pxs = [ptip[0], t[0]]; pys = [ptip[1], t[1]]; newext = False
            if len(b) >= 4 and len(pbbox) >= 4:
                if b[0] < pbbox[0] - 1e-9: pxs.append(b[0]); pys.append(t[1]); newext = True
                if b[1] > pbbox[1] + 1e-9: pxs.append(b[1]); pys.append(t[1]); newext = True
                if b[2] < pbbox[2] - 1e-9: pys.append(b[2]); pxs.append(t[0]); newext = True
                if b[3] > pbbox[3] + 1e-9: pys.append(b[3]); pxs.append(t[0]); newext = True
            # existing component: retry only newly rejected extent/tip beyond prior accepted component
            add_region(pxs, pys, newext, c.get("component_id"))
        if tip_xy_mm and len(tip_xy_mm) >= 2:
            add_region([float(tip_xy_mm[0])], [float(tip_xy_mm[1])], False, "primary_tip")
        # merge exact duplicates / keep localized separate regions
    else:
        for c in components:
            b = c.get("bbox_mm") or []
            t = c.get("tip_xy_mm") or []
            if len(b) >= 4:
                xs.extend([float(b[0]), float(b[1])]); ys.extend([float(b[2]), float(b[3])])
            if len(t) >= 2:
                xs.append(float(t[0])); ys.append(float(t[1]))
        if tip_xy_mm and len(tip_xy_mm) >= 2:
            xs.append(float(tip_xy_mm[0])); ys.append(float(tip_xy_mm[1]))
    if not xs or not ys:
        return None
    return {"enabled": True, "bbox_mm": [min(xs) - margin, max(xs) + margin, min(ys) - margin, max(ys) + margin],
            "rejected_extent_bbox_mm": [min(xs), max(xs), min(ys), max(ys)],
            "regions": regions if (v2 and prior_components and regions) else None,
            "safety_margin_mm": margin,
            "source": ("rejected_new_damage_extent_plus_tip_plus_4l0_separate_regions" if (v2 and prior_components) else "rejected_damage_extent_plus_tip_plus_4l0")}


def evaluate_accuracy_controlled_stepping(cfg: Dict[str, Any], history_rows: List[Dict[str, Any]],
                                           donor_summary: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Generic V4 precision-stepping decision: fine whenever ANY generic trigger holds."""
    pc = _predictive_cfg(cfg); v4 = _predictive_v4_cfg(cfg)
    st = v4.get("stepping") or pc.get("stepping") or {}
    l0 = float(cfg["l0_mm"]); out: Dict[str, Any] = {"enabled": bool(_predictive_v4_enabled(cfg) and st.get("enabled", False))}
    if not out["enabled"]:
        return out
    fine_cfg = st.get("fine") or {}; coarse_cfg = st.get("coarse") or {}; trig = st.get("triggers") or {}
    nominal = float((cfg.get("cycle") or {}).get("u2_advance_mm") or 0.0)
    rows = [r for r in (history_rows or []) if isinstance(r, dict) and r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted")]
    rows.sort(key=lambda r: int(r.get("cycle") or 0))
    donor = next((r for r in (history_rows or []) if isinstance(r, dict) and r.get("kind") == "COARSE_DONOR"), None) or donor_summary or {}
    latest = rows[-1] if rows else donor; prev = rows[-2] if len(rows) >= 2 else donor
    def rf(r): return _clean_float((r or {}).get("rf2_end_kN", (r or {}).get("rf2_kN")))
    def row_tip(r):
        if not isinstance(r, dict):
            return None
        for kx, ky in (("primary_tip_x_mm", "primary_tip_y_mm"), ("tip_x_mm", "tip_y_mm")):
            xv = _clean_float(r.get(kx)); yv = _clean_float(r.get(ky))
            if xv is not None and yv is not None:
                return [xv, yv]
        tp = r.get("tip_xy_mm")
        if isinstance(tp, (list, tuple)) and len(tp) >= 2:
            xv = _clean_float(tp[0]); yv = _clean_float(tp[1])
            if xv is not None and yv is not None:
                return [xv, yv]
        return None
    rf_latest = rf(latest) or 0.0; rf_prev = rf(prev) or rf_latest; rf_prev2 = rf(rows[-3]) if len(rows) >= 3 else rf_prev
    rf_harness = [rf(r) for r in rows + ([donor] if donor else [])]; rf_harness = [x for x in rf_harness if x is not None]
    peak = max(rf_harness) if rf_harness else 0.0
    peak_passed_rf = bool(peak > 0 and rf_latest < peak * float(trig.get("peak_passed_rf_fraction_of_peak", 0.95)) - 1e-12)
    tip = row_tip(latest)
    tip_x0 = None
    d_tip = row_tip(donor)
    if d_tip is not None:
        tip_x0 = d_tip[0]
    if tip_x0 is None:
        tip_x0 = _clean_float((donor or {}).get("tip_max_x_mm")) or _clean_float((latest or {}).get("tip_max_x_mm"))
    step0_cfg = (cfg.get("coarse_donor") or {}).get("fresh_start_step0") or {}
    disc_c = step0_cfg.get("disc_center_xy_mm") or list((cfg.get("geometry") or {}).get("notch_root_x_mm", 0.0) for _ in [0]) * 2
    disc_r = float(step0_cfg.get("disc_radius_l0_mult", 6.0)) * l0
    disc_dist = float("inf"); tip_beyond_disc = False
    if tip is not None and len(disc_c) >= 2:
        disc_dist = math.hypot(tip[0] - float(disc_c[0]), tip[1] - float(disc_c[1]))
        tip_beyond_disc = bool(disc_dist > disc_r + 1e-12)
    peak_passed = bool(peak_passed_rf or (tip_beyond_disc and peak > 0 and rf_latest < peak - 1e-12))
    # generic triggers
    reasons: List[str] = []
    if not peak_passed:
        reasons.append("PEAK_INITIATION_NOT_PASSED")
    rf_near_peak = bool(peak > 0 and rf_latest >= peak * float(trig.get("approach_local_peak_fraction", 0.98)) - 1e-12)
    if rf_near_peak:
        reasons.append("RF_NEAR_LOCAL_PEAK")
    d1 = rf_latest - rf_prev; d0 = rf_prev - rf_prev2
    slope_tol = abs(peak) * float(trig.get("rf_slope_deadband_fraction_of_peak", 0.005))
    slope_sign_change = bool(abs(d1) > slope_tol + 1e-12 and abs(d0) > slope_tol + 1e-12 and (d1 * d0) < 0)
    rf_rising_after_fall = bool(d0 < -slope_tol - 1e-12 and d1 > slope_tol + 1e-12)
    if slope_sign_change:
        reasons.append("RF_SLOPE_SIGN_CHANGE")
    if rf_rising_after_fall:
        reasons.append("RF_RISING_AFTER_FALL")
    sec_latest = int(latest.get("secondary_damage_component_count") or 0); sec_prev = int((prev or {}).get("secondary_damage_component_count") or 0)
    new_hotspot = bool(sec_latest > sec_prev)
    if new_hotspot:
        reasons.append("NEW_DISCONNECTED_HOTSPOT")
    nodes_latest = int(latest.get("nodes_d_ge_0p5") or latest.get("n_nodes_ge_0.5") or 0); nodes_prev = int((prev or {}).get("nodes_d_ge_0p5") or prev.get("n_nodes_ge_0.5") or 0)
    damage_growth = max(0, nodes_latest - nodes_prev)
    rapid_dN = max(1, int(trig.get("rapid_damage_growth_nodes", 50)))
    if damage_growth > rapid_dN:
        reasons.append("RAPID_DAMAGE_GROWTH")
    prev_tip = row_tip(prev)
    tip_growth = math.hypot(tip[0] - prev_tip[0], tip[1] - prev_tip[1]) if (tip is not None and prev_tip is not None) else 0.0
    rapid_tip = float(trig.get("rapid_tip_growth_l0_mult", 1.0)) * l0
    if tip_growth > rapid_tip + 1e-12:
        reasons.append("RAPID_TIP_GROWTH")
    holes = _geometry_holes(cfg); pb = (cfg.get("geometry") or {}).get("plate_bounds") or [0, 1, 0, 1]; near_obst = False
    if tip is not None and holes:
        if min(max(0.0, math.hypot(tip[0] - h["x"], tip[1] - h["y"]) - h["r"]) for h in holes) <= float(trig.get("obstacle_distance_l0_mult", 6.0)) * l0 + 1e-12:
            near_obst = True; reasons.append("TIP_WITHIN_6L0_OF_OBSTACLE")
    if tip is not None and min(abs(tip[0] - float(pb[0])), abs(tip[0] - float(pb[1])), abs(tip[1] - float(pb[2])), abs(tip[1] - float(pb[3]))) <= float(trig.get("boundary_distance_l0_mult", 6.0)) * l0 + 1e-12:
        near_obst = True; reasons.append("TIP_WITHIN_6L0_OF_BOUNDARY")
    if tip is not None and not tip_beyond_disc and disc_dist <= disc_r + 1e-12:
        reasons.append("TIP_WITHIN_INITIAL_DISC")
    growth_ratio = max(0.0, damage_growth / float(rapid_dN), tip_growth / max(rapid_tip, 1e-12))
    growth_ratio = min(1.0, growth_ratio)
    coarse_stable = bool(peak_passed and not reasons)
    phase = "coarse" if coarse_stable else "fine"
    adaptive_weight = max(0.0, min(1.0, 1.0 - growth_ratio)) if phase == "coarse" else 0.0
    fine_adv = float(fine_cfg.get("advance_factor", 0.5)); coarse_adv = float(coarse_cfg.get("advance_factor", 1.25))
    fine_n = int(fine_cfg.get("step2_num_increments", 80)); coarse_n = int(coarse_cfg.get("step2_num_increments", 40))
    fine_max = float(fine_cfg.get("step2_max_u2_increment_mm", 1.0e-5)); coarse_max = float(coarse_cfg.get("step2_max_u2_increment_mm", 2.0e-5))
    adv_factor = fine_adv + adaptive_weight * (coarse_adv - fine_adv)
    step2_n = int(round(fine_n + adaptive_weight * (coarse_n - fine_n)))
    step2_max = fine_max + adaptive_weight * (coarse_max - fine_max)
    out.update({"phase": phase, "advance_factor": adv_factor, "advance_mm": float(nominal * adv_factor) if nominal > 0 else 0.0,
                "step2_num_increments": step2_n, "step2_max_u2_increment_mm": step2_max, "reasons": reasons,
                "peak_passed": peak_passed, "recorded_peak_kN": float(peak), "rf_latest_kN": float(rf_latest),
                "peak_passed_rf": peak_passed_rf, "tip_beyond_initial_disc": tip_beyond_disc,
                "tip_distance_from_disc_center_mm": (float(disc_dist) if math.isfinite(disc_dist) else None), "initial_disc_radius_mm": float(disc_r),
                "tip_growth_mm": float(tip_growth), "damage_node_growth": int(damage_growth),
                "growth_ratio": float(growth_ratio), "adaptive_weight": float(adaptive_weight),
                "solver_increment_policy": "damage_growth_adaptive_linear_hold_ramp",
                "secondary_components_latest": sec_latest, "new_hotspot": new_hotspot,
                "rf_slopes": [float(d0), float(d1)], "slope_sign_change": slope_sign_change,
                "rf_slope_deadband_kN": float(slope_tol),
                "rf_rising_after_fall": rf_rising_after_fall, "near_obstacle_or_boundary": near_obst,
                "thresholds": {"peak_passed_rf_fraction_of_peak": float(trig.get("peak_passed_rf_fraction_of_peak", 0.95)),
                               "approach_local_peak_fraction": float(trig.get("approach_local_peak_fraction", 0.98)),
                               "rapid_damage_growth_nodes": rapid_dN,
                               "rapid_tip_growth_l0_mult": float(trig.get("rapid_tip_growth_l0_mult", 1.0)),
                               "obstacle_distance_l0_mult": float(trig.get("obstacle_distance_l0_mult", 6.0)),
                               "boundary_distance_l0_mult": float(trig.get("boundary_distance_l0_mult", 6.0)),
                               "rf_slope_deadband_fraction_of_peak": float(trig.get("rf_slope_deadband_fraction_of_peak", 0.005)),
                               "stable_damage_growth_nodes": int(trig.get("stable_damage_growth_nodes", 10)),
                               "stable_tip_growth_l0_mult": float(trig.get("stable_tip_growth_l0_mult", 0.25))},
                "policy": "v4_generalised_accuracy_controlled_stepping_adaptive_cost"})
    return out


def _adaptive_advance_selection_v4_generalised(cfg: Dict[str, Any], pc: Dict[str, Any], ac: Dict[str, Any],
                                                 history_rows: List[Dict[str, Any]], proposed_advance_mm: Optional[float],
                                                 *, l0: float, nominal: float) -> Dict[str, Any]:
    st = evaluate_accuracy_controlled_stepping(cfg, history_rows)
    proposed = _clean_float(proposed_advance_mm)
    if proposed is not None and nominal > 0 and proposed < nominal - 1e-12:
        advance = float(proposed); factor = advance / nominal; rollback = True
    else:
        advance = float(st["advance_mm"]); factor = float(advance / nominal) if nominal > 0 else 1.0; rollback = False
    return {"enabled": True, "nominal_advance_mm": float(nominal), "advance_mm": advance, "factor": factor,
            "bounds_mm": [min(float((cfg.get("cycle") or {}).get("u2_advance_mm") or nominal) * 0.125, nominal * 0.5), nominal * 1.25],
            "low_growth_streak": 0, "low_growth_streak_required": 2, "target_extension_mm": None, "restore_multiplier": 1.25,
            "predicted_extension_at_nominal_mm": None, "predicted_extension_at_selected_advance_mm": None,
            "policy": "predictive_adaptive_advance_v4_generalised_stepping", "v2_enabled": True, "v3_enabled": True, "v4_enabled": True,
            "normal_min_factor": 1.0, "breach_rollback_may_go_below_normal_min_only_after_gate_breach": True,
            "allow_subnominal_reduction": True, "rollback_preserved": rollback,
            "stepping_decision": st, "phase": st.get("phase"), "phase_reasons": st.get("reasons"),
            "step2_num_increments": st.get("step2_num_increments"), "step2_max_u2_increment_mm": st.get("step2_max_u2_increment_mm"),
            "events": [{"action": "accuracy_controlled_stepping", "phase": st.get("phase"), "reasons": st.get("reasons"),
                        "advance_mm": advance}],
            "hole_arrival_advance_gate": {"enabled": True, "triggered": st.get("near_obstacle_or_boundary"),
                                          "trigger_l0_mult": (st.get("thresholds") or {}).get("obstacle_distance_l0_mult")}}


def _adaptive_advance_selection_v3(cfg: Dict[str, Any], pc: Dict[str, Any], ac: Dict[str, Any],
                                   history_rows: List[Dict[str, Any]], proposed_advance_mm: Optional[float],
                                   *, l0: float, nominal: float) -> Dict[str, Any]:
    enabled = bool(pc.get("enabled", False) and ac.get("enabled", False))
    min_factor = max(1.0, float(ac.get("min_factor", 1.0)))
    max_factor = max(1.0, float(ac.get("max_factor", 1.25)))
    restore = max(1.0, float(ac.get("restore_multiplier", 1.25)))
    need_low = max(1, int(ac.get("low_growth_streak_required", 2)))
    target = float(ac.get("target_extension_l0_mult", 6.0)) * l0
    proposed = _clean_float(proposed_advance_mm)
    if proposed is not None and nominal > 0 and proposed < nominal - 1e-12:
        factor = proposed / nominal
        return {
            "enabled": enabled, "nominal_advance_mm": float(nominal),
            "advance_mm": float(proposed), "factor": float(factor),
            "bounds_mm": [nominal / 8.0, max_factor * nominal],
            "low_growth_streak": 0, "low_growth_streak_required": need_low,
            "target_extension_mm": float(target), "restore_multiplier": restore,
            "predicted_extension_at_nominal_mm": None,
            "predicted_extension_at_selected_advance_mm": None,
            "policy": "predictive_adaptive_advance_v3_gate_breach_rollback_preserved",
            "v2_enabled": True, "v3_enabled": True, "normal_min_factor": min_factor,
            "breach_rollback_may_go_below_normal_min_only_after_gate_breach": True,
            "allow_subnominal_reduction": False, "rollback_preserved": True,
            "events": [{"action": "preserve_actual_gate_breach_rollback_advance",
                        "proposed_advance_mm": proposed, "nominal_advance_mm": nominal}],
        }
    obs = _predictive_observations(history_rows)
    acc = [o for o in obs if o["accepted"]]
    factor = min_factor; low_streak = 0; events = []
    prev_tip = None
    for o in acc:
        comp = next((c for c in o["components"] if c.get("role") == "primary"), o["components"][0] if o["components"] else None)
        if comp is None:
            continue
        tip = comp["tip_xy_mm"]
        if prev_tip is not None:
            ext = math.hypot(tip[0] - prev_tip[0][0], tip[1] - prev_tip[0][1])
            du = abs(o["u2_mm"] - prev_tip[1])
            if du > 1e-12:
                pred_nom = (ext / du) * nominal
                if pred_nom > target + 1e-12:
                    events.append({"attempt_id": o["attempt_id"], "action": "keep_nominal_no_subnominal_reduction",
                                   "extension_mm": ext, "predicted_at_nominal_mm": pred_nom,
                                   "factor_before": factor, "factor_after": factor})
                    low_streak = 0
                else:
                    low_streak += 1
                    if low_streak >= need_low:
                        new_factor = min(max_factor, max(min_factor, factor * restore))
                        events.append({"attempt_id": o["attempt_id"], "action": "restore_factor_v3",
                                       "extension_mm": ext, "predicted_at_nominal_mm": pred_nom,
                                       "factor_before": factor, "factor_after": new_factor})
                        factor = new_factor; low_streak = 0
                    else:
                        events.append({"attempt_id": o["attempt_id"], "action": "low_growth_streak",
                                       "extension_mm": ext, "low_growth_streak": low_streak})
        prev_tip = (tip, o["u2_mm"])
    factor = max(min_factor, min(max_factor, factor))
    tips = predict_tip_extensions(obs, nominal, cfg) if obs else []
    rate = max((float(t["growth_rate_mm_per_mm"]) for t in tips), default=0.0)
    pred_nom = rate * nominal
    small_frac = float(ac.get("small_extension_fraction", 0.5))
    if enabled and pred_nom < target * small_frac and factor < max_factor:
        new_factor = min(max_factor, max(min_factor, factor * restore))
        events.append({"action": "increase_for_small_predicted_extension",
                       "predicted_at_nominal_mm": pred_nom, "small_threshold_mm": target * small_frac,
                       "factor_before": factor, "factor_after": new_factor})
        factor = new_factor
    v4 = _predictive_v4_enabled(cfg); v4cfg = _predictive_v4_cfg(cfg)
    hole_gate = {"enabled": bool(v4), "triggered": False, "trigger_l0_mult": None,
                 "min_primary_tip_to_hole_rim_mm": None, "min_primary_tip_to_hole_rim_l0": None}
    if v4:
        hg = v4cfg.get("hole_arrival_advance_gate") or {}
        trig_l0 = float(hg.get("primary_tip_hole_rim_trigger_l0_mult", 6.0)); hole_gate["trigger_l0_mult"] = trig_l0
        latest = obs[-1] if obs else None
        primary = next((c for c in (latest or {}).get("components", []) if c.get("role") == "primary"), None)
        holes = _geometry_holes(cfg)
        if primary and holes:
            tx, ty = primary["tip_xy_mm"]
            min_rim = min(max(0.0, math.hypot(tx - h["x"], ty - h["y"]) - h["r"]) for h in holes)
            hole_gate.update({"min_primary_tip_to_hole_rim_mm": float(min_rim),
                              "min_primary_tip_to_hole_rim_l0": float(min_rim / l0) if l0 > 0 else None,
                              "triggered": bool(min_rim <= trig_l0 * l0 + 1e-12)})
        if enabled and hole_gate["triggered"] and pred_nom > target + 1e-12:
            near_min = max(0.25, min(1.0, float(hg.get("near_hole_min_factor", 0.5))))
            new_factor = max(near_min, min(factor, target / pred_nom))
            events.append({"action": "reduce_advance_only_near_hole_arrival",
                           "predicted_at_nominal_mm": pred_nom, "factor_before": factor,
                           "factor_after": new_factor, "hole_gate": dict(hole_gate)})
            factor = new_factor
        if not hole_gate["triggered"]:
            factor = max(1.0, factor)
    advance = nominal * factor if nominal > 0 else max(0.0, float(proposed or 0.0))
    return {
        "enabled": enabled, "nominal_advance_mm": float(nominal),
        "advance_mm": float(advance), "factor": float(factor) if nominal > 0 else 1.0,
        "bounds_mm": [min_factor * nominal, max_factor * nominal],
        "low_growth_streak": int(low_streak), "low_growth_streak_required": need_low,
        "target_extension_mm": float(target), "restore_multiplier": restore,
        "predicted_extension_at_nominal_mm": float(pred_nom),
        "predicted_extension_at_selected_advance_mm": float(rate * advance),
        "policy": ("predictive_adaptive_advance_v4_hole_arrival_gated" if v4 else "predictive_adaptive_advance_v3_nominal_or_larger_no_subnominal"),
        "v2_enabled": True, "v3_enabled": True, "v4_enabled": bool(v4), "normal_min_factor": float(min_factor),
        "breach_rollback_may_go_below_normal_min_only_after_gate_breach": True,
        "allow_subnominal_reduction": bool(v4), "rollback_preserved": False,
        "hole_arrival_advance_gate": hole_gate,
        "events": events,
    }


def adaptive_advance_selection(cfg: Dict[str, Any], history_rows: List[Dict[str, Any]],
                               proposed_advance_mm: Optional[float] = None) -> Dict[str, Any]:
    pc = _predictive_cfg(cfg); ac = pc.get("adaptive_advance") or (cfg.get("cycle") or {}).get("adaptive_advance") or {}
    l0 = float(cfg["l0_mm"]); nominal = _clean_float(ac.get("nominal_advance_mm"))
    if nominal is None:
        nominal = _clean_float((cfg.get("cycle") or {}).get("u2_advance_mm")) or 0.0
    if _predictive_v3_enabled(cfg):
        st_cfg = _predictive_v4_cfg(cfg).get("stepping") or pc.get("stepping") or {}
        if bool(_predictive_v4_enabled(cfg) and st_cfg.get("enabled", False)):
            return _adaptive_advance_selection_v4_generalised(cfg, pc, ac, history_rows, proposed_advance_mm, l0=l0, nominal=nominal)
        return _adaptive_advance_selection_v3(cfg, pc, ac, history_rows, proposed_advance_mm, l0=l0, nominal=nominal)
    enabled = bool(pc.get("enabled", False) and ac.get("enabled", False))
    v2 = _predictive_v2_enabled(cfg)
    min_factor = max(1e-9, float(ac.get("min_factor", 0.5 if v2 else 0.25)))
    if v2:
        min_factor = max(0.5, min(1.0, min_factor))
    max_factor = min(1.0, float(ac.get("max_factor", 1.0)))
    restore = max(1.0, min(1.25, float(ac.get("restore_multiplier", 1.25))))
    need_low = max(1, int(ac.get("low_growth_streak_required", 2)))
    target = float(ac.get("target_extension_l0_mult", 6.0)) * l0
    obs = _predictive_observations(history_rows)
    acc = [o for o in obs if o["accepted"]]
    factor = 1.0; low_streak = 0; events = []
    prev_tip = None
    for o in acc:
        comp = next((c for c in o["components"] if c.get("role") == "primary"), o["components"][0] if o["components"] else None)
        if comp is None:
            continue
        tip = comp["tip_xy_mm"]
        if prev_tip is not None:
            ext = math.hypot(tip[0] - prev_tip[0][0], tip[1] - prev_tip[0][1])
            du = abs(o["u2_mm"] - prev_tip[1])
            if du > 1e-12:
                per_adv = ext / du
                pred_nom = per_adv * nominal
                if pred_nom > target + 1e-12:
                    new_factor = max(min_factor, min(factor, target / pred_nom))
                    events.append({"attempt_id": o["attempt_id"], "action": "reduce_factor",
                                   "extension_mm": ext, "predicted_at_nominal_mm": pred_nom,
                                   "factor_before": factor, "factor_after": new_factor})
                    factor = new_factor; low_streak = 0
                else:
                    low_streak += 1
                    if low_streak >= need_low:
                        new_factor = min(max_factor, factor * restore)
                        events.append({"attempt_id": o["attempt_id"], "action": "restore_factor_1p25",
                                       "extension_mm": ext, "factor_before": factor, "factor_after": new_factor})
                        factor = new_factor; low_streak = 0
                    else:
                        events.append({"attempt_id": o["attempt_id"], "action": "low_growth_streak",
                                       "extension_mm": ext, "low_growth_streak": low_streak})
        prev_tip = (tip, o["u2_mm"])
    factor = max(min_factor, min(max_factor, factor))
    # prediction from latest observation(s)
    adv_in = float(proposed_advance_mm if proposed_advance_mm is not None else nominal)
    tips = predict_tip_extensions(obs, adv_in, cfg) if obs else []
    prim = next((t for t in tips if t.get("role") == "primary"), tips[0] if tips else None)
    rate = max((float(t["growth_rate_mm_per_mm"]) for t in tips), default=0.0)
    pred_at_nom = rate * nominal
    if enabled and pred_at_nom > target + 1e-12:
        factor = max(min_factor, min(factor, target / pred_at_nom))
    advance = nominal * factor if enabled else (nominal if nominal > 0 else adv_in)
    advance = max(min_factor * nominal, min(max_factor * nominal, advance)) if nominal > 0 else max(0.0, adv_in)
    return {
        "enabled": enabled, "nominal_advance_mm": float(nominal),
        "advance_mm": float(advance), "factor": float(advance / nominal) if nominal > 0 else 1.0,
        "bounds_mm": [min_factor * nominal, max_factor * nominal],
        "low_growth_streak": int(low_streak), "low_growth_streak_required": need_low,
        "target_extension_mm": float(target), "restore_multiplier": restore,
        "predicted_extension_at_nominal_mm": float(pred_at_nom),
        "predicted_extension_at_selected_advance_mm": float(rate * advance),
        "policy": "predictive_adaptive_advance_v2" if (enabled and v2) else ("predictive_adaptive_advance" if enabled else "nominal"),
        "v2_enabled": bool(v2),
        "normal_min_factor": float(min_factor),
        "breach_rollback_may_go_below_normal_min_only_after_gate_breach": bool(v2),
        "events": events,
    }


def resolve_attempt_adaptive_advance(cfg: Dict[str, Any], history_rows: List[Dict[str, Any]],
                                     current_advance_mm: float, *,
                                     halving_level: int = 0,
                                     late_active: bool = False,
                                     tail_active: bool = False) -> float:
    """Resolve the actual advance for the next attempt before request construction.

    Accepted-cycle transition already stores adaptive advance in current_advance_mm.
    Explicit-resume/init starts may hold nominal advance, so phase-adaptive selection
    must be applied here. If a real gate-breach halving is active (halving_level>0),
    preserve the reduced/current advance instead of re-expanding it.
    """
    cur = float(current_advance_mm)
    predictive_cfg = (cfg.get("cycle") or {}).get("predictive_refinement") or {}
    if not bool(predictive_cfg.get("enabled", False)) or late_active or tail_active:
        return cur
    if int(halving_level) > 0:
        sel = adaptive_advance_selection(cfg, history_rows, proposed_advance_mm=cur)
    else:
        sel = adaptive_advance_selection(cfg, history_rows)
    adv = _clean_float((sel or {}).get("advance_mm"))
    return float(adv) if (adv is not None and adv > 0.0) else cur


def build_predictive_context(cfg: Dict[str, Any], history_rows: List[Dict[str, Any]],
                             donor_summary: Optional[Dict[str, Any]], proposed_advance_mm: float) -> Dict[str, Any]:
    pc = _predictive_cfg(cfg)
    if not bool(pc.get("enabled", False)):
        return {"enabled": False}
    l0 = float(cfg["l0_mm"])
    v2 = _predictive_v2_enabled(cfg); v4 = _predictive_v4_enabled(cfg)
    obs = _predictive_observations(history_rows)
    if not obs and donor_summary:
        fake = dict(donor_summary); fake["kind"] = "COARSE_DONOR"; fake["accepted"] = True
        obs = _predictive_observations([fake])
    inactive_components = []
    active_class = None
    if v2 and obs:
        active_class = _classify_v2_active_components(obs, cfg)
        active = copy.deepcopy(active_class["active"])
        inactive_components = copy.deepcopy(active_class["inactive"])
        if active:
            obs_pred = copy.deepcopy(obs)
            obs_pred[-1]["components"] = active
            tips = predict_tip_extensions(obs_pred, proposed_advance_mm, cfg) if obs_pred else []
        else:
            tips = []
    else:
        tips = predict_tip_extensions(obs, proposed_advance_mm, cfg) if obs else []
    for t in tips:
        t["active"] = True
    caps = build_predictive_capsules(tips, cfg)
    prev_acc_tip = None
    for r in history_rows or []:
        if not isinstance(r, dict) or not bool(r.get("accepted")):
            continue
        if r.get("primary_tip_x_mm") is not None and r.get("primary_tip_y_mm") is not None:
            prev_acc_tip = [float(r["primary_tip_x_mm"]), float(r["primary_tip_y_mm"])]
    persisted_sector_dirs = {}
    for r in reversed(history_rows or []):
        if not isinstance(r, dict):
            continue
        pcrow = r.get("predictive_context")
        if not isinstance(pcrow, dict):
            continue
        for sec in pcrow.get("hole_secondary_sectors") or []:
            if not isinstance(sec, dict) or not sec.get("id"):
                continue
            d = sec.get("far_side_direction_xy")
            if isinstance(d, (list, tuple)) and len(d) == 2:
                persisted_sector_dirs[str(sec["id"])] = [float(d[0]), float(d[1])]
        if persisted_sector_dirs:
            break
    hole_sectors = build_hole_secondary_protection_sectors(cfg, tips,
        incoming_primary_tip_xy_mm=prev_acc_tip,
        persisted_sector_directions=persisted_sector_dirs)
    caps = caps + [{
        "id": s["id"], "component_id": "hole_secondary", "role": "secondary_hole_sector",
        "kind": "disc", "origin_xy_mm": s["hole_center_xy_mm"],
        "direction_xy": s["far_side_direction_xy"],
        "ahead_length_mm": s["sector_radius_mm"],
        "lateral_half_width_mm": s["sector_radius_mm"],
        "behind_length_mm": s["sector_radius_mm"],
        "core_h_mm": s["core_h_mm"] if "core_h_mm" in s else s["core_h_mm"],
        "ring1_width_mm": s["ring1_width_mm"], "ring2_width_mm": s["ring2_width_mm"],
        "ring1_h_mm": l0 * 1.0, "ring2_h_mm": l0 * 2.0,
        "predicted_extension_mm": 0.0, "direction_uncertain": True,
        "wedge_enabled": bool(s.get("wedge_enabled", False)),
        "wedge_axis_policy": s.get("wedge_axis_policy"),
        "sector_anchor_policy": s.get("sector_anchor_policy"),
        "sector_anchor_source": s.get("sector_anchor_source"),
        "sector_flip_prevented": bool(s.get("sector_flip_prevented", False)),
        "backward_ray_forbidden": bool(s.get("backward_ray_forbidden", False)),
        "far_side_renucleation_detected": bool(s.get("far_side_renucleation_detected", False)),
        "sector_radius_capped": bool(s.get("sector_radius_capped", False)),
        "wedge_core_half_angle_deg": s.get("wedge_core_half_angle_deg"),
        "wedge_ring1_half_angle_deg": s.get("wedge_ring1_half_angle_deg"),
        "wedge_ring2_half_angle_deg": s.get("wedge_ring2_half_angle_deg"),
        "wedge_core_cosine_min": s.get("wedge_core_cosine_min"),
        "wedge_ring1_cosine_min": s.get("wedge_ring1_cosine_min"),
        "wedge_ring2_cosine_min": s.get("wedge_ring2_cosine_min"),
        "far_side_only": True,
        "hole_center_xy_mm": s["hole_center_xy_mm"], "hole_radius_mm": s["hole_radius_mm"],
        "active": True,
    } for s in hole_sectors]
    presolve_audit = audit_presolve_predictive_coverage(cfg, tips, caps, proposed_advance_mm)
    retry_region = None
    last_row = next((r for r in reversed(history_rows or []) if isinstance(r, dict) and r.get("kind") == "CYCLE_ATTEMPT"), None)
    retry_expired = True
    if last_row is not None and not bool(last_row.get("accepted")):
        comps = _components_from_history_row(last_row)
        last_tip = None
        if last_row.get("primary_tip_x_mm") is not None and last_row.get("primary_tip_y_mm") is not None:
            last_tip = [float(last_row["primary_tip_x_mm"]), float(last_row["primary_tip_y_mm"])]
        prior_comps_for_retry = None
        if v2:
            for rrrow in reversed(history_rows or []):
                if not isinstance(rrrow, dict):
                    continue
                if rrrow is last_row:
                    continue
                if rrrow.get("kind") == "COARSE_DONOR" or (rrrow.get("kind") == "CYCLE_ATTEMPT" and rrrow.get("accepted")):
                    prior_comps_for_retry = _components_from_history_row(rrrow)
                    break
        retry_region = build_rejected_retry_region(cfg, comps, last_tip, prior_components=prior_comps_for_retry)
        retry_expired = False
        if isinstance(retry_region, dict):
            retry_region["retry_cycle"] = last_row.get("cycle")
            retry_region["expires_after_retry_cycle"] = True
    previous_capsules = []
    if v2 and history_rows:
        for r in reversed(history_rows or []):
            pctx = r.get("predictive_context") if isinstance(r, dict) else None
            if isinstance(pctx, dict) and pctx.get("capsules"):
                previous_capsules = [c.get("component_id") or c.get("id") for c in pctx.get("capsules") or []]
                break
    active_ids = {c.get("component_id") for c in caps}
    expired_capsules = [cid for cid in previous_capsules if cid not in active_ids] if v2 else []
    adaptive = adaptive_advance_selection(cfg, history_rows, proposed_advance_mm)
    return {
        "enabled": True, "version": "v2" if v2 else "v1",
        "observations_count": len(obs),
        "latest_observation": obs[-1] if obs else None,
        "tips": tips, "capsules": caps, "retry_region": retry_region,
        "hole_secondary_sectors": hole_sectors,
        "retry_region_active": bool(retry_region is not None and not retry_expired),
        "retry_expired": bool(v2 and retry_region is None),
        "inactive_components": inactive_components,
        "active_component_count": len(tips),
        "inactive_component_count": len(inactive_components),
        "previous_capsules_ids": previous_capsules if v2 else [],
        "expired_capsules_ids": expired_capsules,
        "expired_capsules_count": len(expired_capsules),
        "adaptive_advance": adaptive,
        "presolve_coverage_audit": presolve_audit,
        "predicted_extension_mm": float(next((t["predicted_extension_mm"] for t in tips if t.get("role") == "primary"), 0.0)),
        "direction_uncertain": bool(next((t["direction_uncertain"] for t in tips if t.get("role") == "primary"), True)),
    }


def predictive_target_at_point(ctx: Dict[str, Any], l0: float, x: float, y: float) -> Dict[str, Any]:
    if not isinstance(ctx, dict) or not ctx.get("enabled"):
        return {"target_h_mm": None, "zone": None}
    target = None; zone = None

    def apply(h: float, z: str) -> None:
        nonlocal target, zone
        if target is None or h < target - 1e-15:
            target = float(h); zone = z

    for cap in ctx.get("capsules") or []:
        ox, oy = cap["origin_xy_mm"]; ahead = float(cap["ahead_length_mm"]); halfw = float(cap["lateral_half_width_mm"])
        r1 = float(cap["ring1_width_mm"]); r2 = float(cap["ring2_width_mm"])
        hc = float(cap["core_h_mm"]); hr1 = float(cap["ring1_h_mm"]); hr2 = float(cap["ring2_h_mm"])
        if cap.get("kind") == "disc":
            dx = float(x) - ox; dy = float(y) - oy
            d = math.hypot(dx, dy)
            if cap.get("wedge_enabled"):
                ux, uy = cap.get("direction_xy") or [1.0, 0.0]
                denom = max(1e-12, d)
                cosang = (dx * ux + dy * uy) / denom
                c_core = float(cap.get("wedge_core_cosine_min", math.cos(math.radians(float(cap.get("wedge_core_half_angle_deg", 30.0))))))
                c_r1 = float(cap.get("wedge_ring1_cosine_min", math.cos(math.radians(float(cap.get("wedge_ring1_half_angle_deg", 60.0))))))
                c_r2 = float(cap.get("wedge_ring2_cosine_min", math.cos(math.radians(float(cap.get("wedge_ring2_half_angle_deg", 75.0))))))
                if cosang >= c_core - 1e-12:
                    if d <= ahead + 1e-12: apply(hc, "hole_secondary_sector_core")
                    elif d <= ahead + r1 + 1e-12: apply(hr1, "hole_secondary_sector_ring1")
                    elif d <= ahead + r1 + r2 + 1e-12: apply(hr2, "hole_secondary_sector_ring2")
                elif cosang >= c_r1 - 1e-12:
                    if d <= ahead + 1e-12: apply(hr1, "hole_secondary_sector_ring1")
                    elif d <= ahead + r1 + r2 + 1e-12: apply(hr2, "hole_secondary_sector_ring2")
                elif cosang >= c_r2 - 1e-12:
                    if d <= ahead + 1e-12: apply(hr2, "hole_secondary_sector_ring2")
            else:
                if cap.get("far_side_only"):
                    ux, uy = cap.get("direction_xy") or [1.0, 0.0]
                    cos_min = float(cap.get("far_side_cosine_min", 0.0))
                    denom = max(1e-12, d)
                    if (dx * ux + dy * uy) / denom < cos_min - 1e-12:
                        continue
                if d <= ahead + 1e-12: apply(hc, "hole_secondary_sector_core")
                elif d <= ahead + r1 + 1e-12: apply(hr1, "hole_secondary_sector_ring1")
                elif d <= ahead + r1 + r2 + 1e-12: apply(hr2, "hole_secondary_sector_ring2")
        else:
            ux, uy = cap["direction_xy"]; dx = float(x) - ox; dy = float(y) - oy
            s = dx * ux + dy * uy; t = abs(-dx * uy + dy * ux); beh = float(cap.get("behind_length_mm", 0.0))
            if -beh - 1e-12 <= s <= ahead + 1e-12 and t <= halfw + 1e-12:
                apply(hc, "predictive_capsule_core")
            elif -beh - r1 - 1e-12 <= s <= ahead + r1 + 1e-12 and t <= halfw + r1 + 1e-12:
                apply(hr1, "predictive_capsule_ring1")
            elif -beh - r1 - r2 - 1e-12 <= s <= ahead + r1 + r2 + 1e-12 and t <= halfw + r1 + r2 + 1e-12:
                apply(hr2, "predictive_capsule_ring2")
    rr = ctx.get("retry_region")
    if isinstance(rr, dict) and rr.get("enabled"):
        retry_boxes = rr.get("regions") if isinstance(rr.get("regions"), list) and rr.get("regions") else [rr]
        for rb in retry_boxes:
            bb = rb.get("bbox_mm") if isinstance(rb, dict) else None
            if not (isinstance(bb, (list, tuple)) and len(bb) >= 4):
                continue
            x0, x1, y0, y1 = (float(v) for v in bb[:4])
            if x0 - 1e-12 <= x <= x1 + 1e-12 and y0 - 1e-12 <= y <= y1 + 1e-12:
                apply(0.5 * l0, "predictive_retry_core")
            else:
                r1 = 2.0 * l0; r2 = 4.0 * l0
                if x0 - r1 <= x <= x1 + r1 and y0 - r1 <= y <= y1 + r1:
                    apply(1.0 * l0, "predictive_retry_ring1")
                elif x0 - r1 - r2 <= x <= x1 + r1 + r2 and y0 - r1 - r2 <= y <= y1 + r1 + r2:
                    apply(2.0 * l0, "predictive_retry_ring2")
    return {"target_h_mm": target, "zone": zone}


def _tip_boundary_arrival_verification(cfg: Dict[str, Any], raw: Dict[str, Any],
                                       guard: Dict[str, Any]) -> Dict[str, Any]:
    """Verify tip has arrived on a plate boundary; only path-ahead tip reason may be exempted."""
    enabled = bool(guard.get("tip_boundary_exemption_enabled", False))
    tip = raw.get("tip_xy_mm") or []
    tol = _clean_float(guard.get("tip_boundary_exemption_tol_mm"))
    if tol is None:
        tol = 1e-5
    pb = ((cfg.get("geometry") or {}).get("plate_bounds") or [0.0, 1.0, 0.0, 1.0])
    x0, x1, y0, y1 = (float(pb[0]), float(pb[1]), float(pb[2]), float(pb[3]))
    verified = False; side = None; dmin = None
    if enabled and isinstance(tip, (list, tuple)) and len(tip) >= 2:
        tx = _clean_float(tip[0]); ty = _clean_float(tip[1])
        if tx is not None and ty is not None:
            inside_y = y0 - tol <= ty <= y1 + tol
            inside_x = x0 - tol <= tx <= x1 + tol
            cands = []
            if inside_y:
                cands.extend([(abs(tx - x0), "left"), (abs(tx - x1), "right")])
            if inside_x:
                cands.extend([(abs(ty - y0), "bottom"), (abs(ty - y1), "top")])
            if cands:
                dmin, side = min(cands)
                verified = bool(dmin is not None and dmin <= tol + 1e-12)
    return {"enabled": bool(enabled), "verified": bool(verified), "exempted": False,
            "plate_boundary_side": side if verified else None,
            "tip_xy_mm": [float(x) for x in tip] if isinstance(tip, (list, tuple)) and len(tip) >= 2 else None,
            "tip_to_boundary_mm": dmin, "tolerance_mm": float(tol),
            "plate_bounds": [x0, x1, y0, y1],
            "rule": "exempt path-ahead tip reason only after verified boundary arrival; damage coverage remains strict"}


def adaptive_load_advance_mm(cfg: Dict[str, Any], base_advance_mm: float, *,
                             prev_tip_x_mm: Optional[float] = None, current_tip_x_mm: Optional[float] = None,
                             prev_hotspot_nodes: int = 0, current_hotspot_nodes: int = 0) -> Dict[str, Any]:
    """Optional offline-proposed adaptive advance: reduce advance after rapid tip/hotspot growth."""
    aa = (cfg.get("cycle") or {}).get("adaptive_advance") or {}
    base = float(base_advance_mm)
    if not bool(aa.get("enabled", False)):
        return {"advance_mm": base, "triggered": False, "policy": "disabled",
                "base_advance_mm": base, "factor": 1.0}
    l0 = float(cfg["l0_mm"])
    tip_growth = None
    if prev_tip_x_mm is not None and current_tip_x_mm is not None:
        tip_growth = abs(float(current_tip_x_mm) - float(prev_tip_x_mm))
    tip_growth_l0 = (tip_growth / l0) if (tip_growth is not None and l0 > 0.0) else None
    hot_growth = max(0, int(current_hotspot_nodes) - int(prev_hotspot_nodes))
    tip_trigger = bool(tip_growth_l0 is not None and tip_growth_l0 >= float(aa.get("rapid_tip_growth_l0_mult", 4.0)) - 1e-12)
    hot_trigger = bool(hot_growth >= int(aa.get("rapid_hotspot_growth_nodes", 100)))
    triggered = tip_trigger or hot_trigger
    factor = float(aa.get("advance_factor", 0.5))
    min_adv = float(aa.get("min_advance_mm", min(base, l0 * 1e-2)))
    reduced = max(min_adv, base * factor)
    return {"advance_mm": float(reduced if triggered else base), "triggered": bool(triggered),
            "policy": "rapid_growth_reduce_advance" if triggered else "unchanged",
            "base_advance_mm": base, "factor": factor, "min_advance_mm": min_adv,
            "tip_growth_mm": tip_growth, "tip_growth_l0": tip_growth_l0,
            "hotspot_growth_nodes": int(hot_growth), "trigger_rule": {
                "tip_growth_l0_mult": float(aa.get("rapid_tip_growth_l0_mult", 4.0)),
                "hotspot_growth_nodes": int(aa.get("rapid_hotspot_growth_nodes", 100))}}


def evaluate_early_abort_monitor(cfg: Dict[str, Any], observations: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """V3 pure early-abort evaluator for streaming solver increment observations.

    Aborts immediately when live damage d>=threshold grows outside the refined
    region, when coarse elements remain ahead of the tip, or when incident
    coarse elements are reported; remedy is local patch before re-solve.
    """
    pc = _predictive_cfg(cfg); v3 = _predictive_v3_cfg(cfg)
    ea = pc.get("early_abort") or v3.get("early_abort") or {}
    out: Dict[str, Any] = {"enabled": bool(_predictive_v3_enabled(cfg) and ea.get("enabled", False)),
                           "abort": False, "reasons": [], "remedy": None, "observation": None}
    if not out["enabled"]:
        return out
    thr = float(ea.get("damage_threshold", 0.30))
    for i, o in enumerate(observations or []):
        if not isinstance(o, dict):
            continue
        reasons: List[str] = []
        n_out = int(o.get("damage_outside_refined_new_nodes") or o.get("damage_outside_refined_nodes") or 0)
        maxd = o.get("damage_outside_refined_new_max_d", o.get("damage_outside_refined_max_d"))
        maxd = _clean_float(maxd)
        if n_out > 0 and (maxd is None or maxd >= thr - 1e-12):
            reasons.append(f"EARLY_ABORT_DAMAGE_OUTSIDE_REFINED_{n_out}_NODES_MAXD_{(maxd if maxd is not None else -1):.4f}")
        n_ahead = int(o.get("tip_ahead_4l0_coarse_elems") or 0)
        if n_ahead > 0:
            reasons.append(f"EARLY_ABORT_COARSE_ELEMENT_AHEAD_4L0_{n_ahead}")
        n_inc = int(o.get("coarse_h_incident_elems") or 0)
        if n_inc > 0:
            reasons.append(f"EARLY_ABORT_COARSE_H_INCIDENT_{n_inc}")
        if reasons:
            out.update({"abort": True, "reasons": reasons,
                        "remedy": "local_patch_then_enlarge_before_resolve",
                        "observation": dict(o), "observation_index": i,
                        "increment": o.get("increment")})
            return out
    return out


def _stop_and_accept_cfg(cfg: Dict[str, Any]) -> Dict[str, Any]:
    return (cfg.get("cycle") or {}).get("stop_and_accept") or {}


def _stop_and_accept_enabled(cfg: Dict[str, Any]) -> bool:
    return bool(_stop_and_accept_cfg(cfg).get("enabled", False))


def _large_advance_v1_2_cfg(cfg: Dict[str, Any]) -> Dict[str, Any]:
    return (cfg.get("cycle") or {}).get("large_advance_v1_2") or {}


def _large_advance_v1_2_enabled(cfg: Dict[str, Any]) -> bool:
    return bool(_large_advance_v1_2_cfg(cfg).get("enabled", False))


def _v1_3_locality_cfg(cfg: Dict[str, Any]) -> Dict[str, Any]:
    rr = (((cfg.get("cycle") or {}).get("refinement") or {}).get("reduced_refinement") or {})
    return rr.get("locality_v1_3") or {}


def _v1_3_locality_enabled(cfg: Dict[str, Any]) -> bool:
    return bool(_v1_3_locality_cfg(cfg).get("enabled", False))


def _v1_3_comp_bbox_row(r: Dict[str, Any]) -> Dict[str, Any]:
    bb = r.get("bbox_mm") or [0, 0, 0, 0]
    if len(bb) >= 4:
        x0, x1, y0, y1 = [float(x) for x in bb[:4]]
        if x1 < x0:
            x0, x1 = x1, x0
        if y1 < y0:
            y0, y1 = y1, y0
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    else:
        x0 = x1 = y0 = y1 = cx = cy = 0.0
    tip = r.get("max_x_tip_xy_mm")
    if isinstance(tip, (list, tuple)) and len(tip) >= 2:
        tx, ty = float(tip[0]), float(tip[1])
    else:
        tx, ty = x1, cy
    return {"bbox_mm": [x0, x1, y0, y1], "center_xy": [cx, cy],
            "tip_xy": [tx, ty], "node_count": int(r.get("node_count") or 0),
            "peak_d": float(r.get("peak_d") or 0.0)}


def compute_v1_3_active_secondary_and_direction(cfg: Dict[str, Any],
                                                history: Sequence[Dict[str, Any]],
                                                donor_state: Optional[Dict[str, Any]],
                                                *,
                                                cycle: Optional[int] = None) -> Dict[str, Any]:
    """Generic V1.3 helper: active secondary hotspot tips + tip direction from accepted history."""
    acc = [r for r in (history or []) if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True]
    target_cycle = int(cycle) if cycle is not None else (int(acc[-1].get("cycle")) if acc and acc[-1].get("cycle") is not None else None)
    if target_cycle is not None:
        idx = None
        for i in range(len(acc) - 1, -1, -1):
            if acc[i].get("cycle") == target_cycle:
                idx = i; break
        cur_row = acc[idx] if idx is not None else (acc[-1] if acc else {})
        prev_row = acc[idx - 1] if (idx is not None and idx > 0) else (acc[-2] if len(acc) >= 2 and idx is None else {})
    else:
        cur_row = acc[-1] if acc else {}
        prev_row = acc[-2] if len(acc) >= 2 else {}
    cur_comps = [_v1_3_comp_bbox_row(x) for x in (cur_row.get("damage_components") or []) if isinstance(x, dict)]
    prev_comps = [_v1_3_comp_bbox_row(x) for x in (prev_row.get("damage_components") or []) if isinstance(x, dict)]
    ds = donor_state or {}
    tip = None
    if ds.get("tip_x_mm") is not None and ds.get("tip_y_mm") is not None:
        tip = [float(ds["tip_x_mm"]), float(ds["tip_y_mm"])]
    elif cur_row.get("primary_tip_x_mm") is not None:
        tip = [float(cur_row.get("primary_tip_x_mm")), float(cur_row.get("primary_tip_y_mm") or 0.0)]
    primary_idx = None
    if cur_comps:
        if tip is not None:
            def _dbox(c):
                x0, x1, y0, y1 = c["bbox_mm"]
                dx = max(x0 - tip[0], 0.0, tip[0] - x1); dy = max(y0 - tip[1], 0.0, tip[1] - y1)
                return math.hypot(dx, dy)
            primary_idx = min(range(len(cur_comps)), key=lambda i: _dbox(cur_comps[i]))
        else:
            primary_idx = max(range(len(cur_comps)), key=lambda i: cur_comps[i]["tip_xy"][0])
    l0 = float(cfg.get("l0_mm") or 0.0)
    active = []
    for i, c in enumerate(cur_comps):
        if i == primary_idx:
            continue
        matched = None; md = None
        for j, p in enumerate(prev_comps):
            dd = math.hypot(c["center_xy"][0] - p["center_xy"][0], c["center_xy"][1] - p["center_xy"][1])
            if md is None or dd < md:
                md = dd; matched = p
        active_comp = False
        reason = "NEW_SECONDARY_HOTSPOT"
        if matched is not None and md <= max(3.0 * l0, 0.05):
            grew_count = c["node_count"] > matched["node_count"] + max(1, int(0.02 * max(1, matched["node_count"])))
            grew_tip = (c["tip_xy"][0] - matched["tip_xy"][0]) > 0.25 * l0 or abs(c["tip_xy"][1] - matched["tip_xy"][1]) > 0.25 * l0
            grew_d = c["peak_d"] > matched["peak_d"] + 1.0e-3
            active_comp = bool(grew_count or grew_tip or grew_d)
            reason = "ACTIVE_GROWTH" if active_comp else "INACTIVE_STAGNANT_SECONDARY_HOTSPOT"
        if active_comp:
            active.append({"component_index": i, "tip_xy_mm": c["tip_xy"], "bbox_mm": c["bbox_mm"],
                           "center_xy_mm": c["center_xy"], "node_count": c["node_count"],
                           "peak_d": c["peak_d"], "activity_reason": reason})
    # Direction: recent primary tip velocity; else mature component bbox direction; else generic plate orientation.
    direction = None
    if cur_row.get("primary_tip_x_mm") is not None and prev_row.get("primary_tip_x_mm") is not None:
        vx = float(cur_row["primary_tip_x_mm"]) - float(prev_row["primary_tip_x_mm"])
        vy = float(cur_row.get("primary_tip_y_mm") or 0.0) - float(prev_row.get("primary_tip_y_mm") or 0.0)
        if math.hypot(vx, vy) > 1.0e-9:
            direction = [vx, vy]
    if direction is None and tip is not None and cur_comps and primary_idx is not None:
        c = cur_comps[primary_idx]
        vx = c["tip_xy"][0] - c["bbox_mm"][0]; vy = c["tip_xy"][1] - c["center_xy"][1]
        if math.hypot(vx, vy) > 1.0e-9:
            direction = [vx, vy]
    if direction is None and tip is not None:
        g = cfg.get("geometry") or {}
        if g.get("slit_a0") is not None and g.get("slit_y") is not None and float(g.get("slit_a0") or -1.0) >= 0.0:
            direction = [tip[0] - float(g["slit_a0"]), tip[1] - float(g["slit_y"])]
        if direction is None or math.hypot(direction[0], direction[1]) <= 1.0e-9:
            pb = g.get("plate_bounds") or [0.0, 1.0, 0.0, 1.0]
            direction = [1.0, 0.0] if (float(pb[1]) - float(pb[0])) >= (float(pb[3]) - float(pb[2])) else [0.0, 1.0]
    if direction is not None:
        n = math.hypot(direction[0], direction[1])
        direction = [float(direction[0]) / n, float(direction[1]) / n] if n > 1.0e-15 else None
    # Growth evidence for locality audit.
    tip_move = 0.0
    if cur_row.get("primary_tip_x_mm") is not None and prev_row.get("primary_tip_x_mm") is not None:
        tip_move = math.hypot(float(cur_row.get("primary_tip_x_mm") or 0.0) - float(prev_row.get("primary_tip_x_mm") or 0.0),
                              float(cur_row.get("primary_tip_y_mm") or 0.0) - float(prev_row.get("primary_tip_y_mm") or 0.0))
    growth = {
        "previous_total_elems": (int(prev_row.get("elems")) if prev_row.get("elems") is not None else None),
        "current_donor_total_elems": (int(cur_row.get("elems")) if cur_row.get("elems") is not None else None),
        "previous_accepted_cycle": prev_row.get("cycle"),
        "current_accepted_cycle": cur_row.get("cycle"),
        "tip_move_from_previous_l0": (float(tip_move) / l0 if l0 > 0 else None),
        "tip_move_from_previous_mm": float(tip_move),
        "secondary_component_count_previous": len(prev_comps),
        "secondary_component_count_current": len(cur_comps),
        "active_secondary_count": len(active),
        "new_secondary_or_hotspot": bool(len(cur_comps) > len(prev_comps) or len(active) > 0),
        "crack_or_hotspot_advance_evidence": bool((tip_move > 0.05 * l0) or len(active) > 0 or len(cur_comps) > len(prev_comps)),
        "initial_cycle_or_no_previous": (not prev_row),
    }
    return {"active_secondary_hotspots": active, "tip_direction_xy": direction,
            "growth_evidence": growth, "primary_component_index": primary_idx,
            "current_component_count": len(cur_comps), "previous_component_count": len(prev_comps)}


def v1_2_halved_advance_mm(planned_advance_mm: float) -> float:
    """V1.2 rollback: halve planned advance from previous accepted state (divisor 2)."""
    return float(planned_advance_mm) / float(ROLLBACK_ADVANCE_DIVISOR)


def _read_last_accepted_feed_observations(cfg: Dict[str, Any], history: Sequence[Dict[str, Any]],
                                          run_dir: Optional[Path]) -> List[Dict[str, Any]]:
    if run_dir is None:
        return []
    feed_name = str(_stop_and_accept_cfg(cfg).get("feed_filename", "v1_1_stop_and_accept_live_metrics.json"))
    try:
        rd = Path(run_dir)
    except Exception:
        return []
    for row in reversed(list(history or [])):
        if row.get("kind") != "CYCLE_ATTEMPT" or row.get("accepted") is not True:
            continue
        ev_rel = row.get("attempt_dir_rel")
        if not ev_rel:
            continue
        feed = rd / str(ev_rel) / feed_name
        if feed.is_file():
            try:
                data = json.loads(feed.read_text(encoding="utf-8"))
                obs = data.get("observations") if isinstance(data, dict) else data
                if isinstance(obs, list) and obs:
                    return [o for o in obs if isinstance(o, dict)]
            except Exception:
                return []
    return []


def evaluate_v1_2_large_advance(cfg: Dict[str, Any],
                                history: Sequence[Dict[str, Any]],
                                donor_state: Optional[Dict[str, Any]],
                                *,
                                run_dir: Optional[Path] = None,
                                nominal_advance_mm: float,
                                nominal_max_u2_increment_mm: Optional[float] = None) -> Dict[str, Any]:
    """V1.2 trigger-governed larger advance selector.

    Removes the tiny V1.1 total-advance cap as the normal stopping condition:
      - large safety ceiling >= min_ceiling_over_old_cap * old_nominal_cap_mm
      - adapted from latest front headroom and recent component tip velocity
        (primary or secondary hotspot) from the last accepted live feed
      - targets headroom_target_fraction (0.5-0.7) of available headroom
      - if primary is arrested/no velocity, uses secondary hotspot velocity or
        the large safety ceiling rather than producing tiny cycles.
    Solver max increment is never increased here; live stop-and-accept trigger
    remains the hard stop. If the safety ceiling is reached without trigger,
    the cycle is accepted and reported as CAP_GOVERNED; next ceiling adapts
    from the newly measured front velocity.
    """
    lc = _large_advance_v1_2_cfg(cfg)
    sa = _stop_and_accept_cfg(cfg)
    l0 = _clean_float(cfg.get("l0_mm")) or 0.0
    nom_adv = float(nominal_advance_mm)
    nom_inc = _clean_float(nominal_max_u2_increment_mm)
    old_cap = _clean_float(lc.get("old_nominal_cap_mm"))
    if old_cap is None or old_cap <= 0.0:
        fine_factor = float((sa.get("fine_stepping") or {}).get("factor", 0.5))
        old_cap = nom_adv * fine_factor
    min_mult = float(lc.get("min_ceiling_over_old_cap", 3.0))
    max_mult = float(lc.get("max_ceiling_over_old_cap", 20.0))
    min_ceiling = max(float(old_cap) * min_mult, 0.0)
    max_ceiling = max(min_ceiling, float(old_cap) * max(max_mult, min_mult))
    target_fraction = min(0.70, max(0.50, float(lc.get("target_headroom_fraction", 0.60))))
    probe_interval = float(lc.get("probe_interval_sec", sa.get("producer_interval_sec", 5.0)))
    velocity_floor = float(lc.get("velocity_floor_mm_per_u2", 1.0e-4))
    fallback_headroom = float(lc.get("fallback_headroom_l0_mult", 2.5)) * l0
    if not bool(lc.get("enabled", False)):
        return {"enabled": False, "advance_mm": min(nom_adv, old_cap),
                "old_nominal_cap_mm": float(old_cap), "safety_ceiling_mm": float(old_cap),
                "reason": "V1_2_DISABLED", "nominal_max_u2_increment_mm": nom_inc,
                "probe_interval_sec": probe_interval}
    observations = _read_last_accepted_feed_observations(cfg, history, run_dir)
    # Latest hotspot headroom and per-component tip velocity from accepted feed observations.
    comp_obs: Dict[int, List[Dict[str, Any]]] = {}
    latest_hs: Dict[int, Dict[str, Any]] = {}
    for o in observations:
        u2 = _clean_float(o.get("u2_mm"))
        for hs in (o.get("hotspots") or []):
            if not isinstance(hs, dict):
                continue
            cid = int(hs.get("component_id", 0))
            tip = hs.get("tip_xy_mm")
            if isinstance(tip, (list, tuple)) and len(tip) >= 2 and u2 is not None:
                comp_obs.setdefault(cid, []).append({"u2": float(u2), "x": float(tip[0]), "y": float(tip[1])})
            latest_hs[cid] = dict(hs)
    comp_velocity: Dict[int, Optional[float]] = {}
    for cid, pts in comp_obs.items():
        distinct = []
        for p in pts:
            if not distinct or abs(p["u2"] - distinct[-1]["u2"]) > 1e-12:
                distinct.append(p)
        v = None
        if len(distinct) >= 2:
            a, b = distinct[-2], distinct[-1]
            du = abs(b["u2"] - a["u2"])
            if du > 1e-12:
                v = math.hypot(b["x"] - a["x"], b["y"] - a["y"]) / du
        comp_velocity[cid] = v
    headroom_candidates: List[float] = []
    hotspot_rows: List[Dict[str, Any]] = []
    for cid, hs in sorted(latest_hs.items()):
        d50 = _clean_float(hs.get("d50_min_dist_to_gt_half_mm"))
        d30 = _clean_float(hs.get("d30_min_dist_to_gt_half_mm"))
        hd = d50 if d50 is not None else d30
        if hd is not None and hd > 0.0:
            headroom_candidates.append(float(hd))
        hotspot_rows.append({
            "component_id": int(cid), "headroom_mm": (float(hd) if hd is not None else None),
            "headroom_l0": (float(hd) / l0 if (hd is not None and l0 > 0) else None),
            "velocity_mm_per_u2": comp_velocity.get(cid),
            "tip_xy_mm": hs.get("tip_xy_mm"),
            "d50_min_dist_mm": d50, "d30_min_dist_mm": d30,
        })
    headroom_mm = min(headroom_candidates) if headroom_candidates else float(fallback_headroom)
    primary_v = comp_velocity.get(0)
    secondary_v = max((v for cid, v in comp_velocity.items() if cid != 0 and v is not None), default=None)
    effective_v = None
    fastest_cid = None
    reason = "NO_RECENT_FEED_LARGE_CEILING"
    vel_candidates = [(float(v), int(cid)) for cid, v in comp_velocity.items()
                      if v is not None and float(v) > velocity_floor]
    if vel_candidates:
        effective_v, fastest_cid = max(vel_candidates, key=lambda t: (t[0], -t[1]))
        cand_cids = {cid for _v, cid in vel_candidates}
        if cand_cids == {0}:
            reason = "PRIMARY_VELOCITY_HEADROOM_TARGET"
        elif primary_v is None or primary_v <= velocity_floor:
            reason = "ARRESTED_PRIMARY_SECONDARY_VELOCITY_HEADROOM_TARGET"
        else:
            reason = "FASTEST_RELEVANT_HOTSPOT_VELOCITY_HEADROOM_TARGET"
    elif latest_hs:
        reason = "ARRESTED_OR_ZERO_VELOCITY_LARGE_CEILING"
    if effective_v is not None and effective_v > 0.0:
        desired = (target_fraction * headroom_mm) / effective_v
        ceiling = min(max(desired, min_ceiling), max_ceiling)
        cap_governed = bool(desired > max_ceiling + 1e-15)
    else:
        ceiling = min_ceiling
        cap_governed = True
    ceiling = float(ceiling)
    return {
        "enabled": True,
        "advance_mm": ceiling,
        "safety_ceiling_mm": ceiling,
        "min_safety_ceiling_mm": float(min_ceiling),
        "max_safety_ceiling_mm": float(max_ceiling),
        "old_nominal_cap_mm": float(old_cap),
        "min_ceiling_over_old_cap": float(min_mult),
        "target_headroom_fraction": float(target_fraction),
        "headroom_mm": float(headroom_mm),
        "headroom_l0": (float(headroom_mm) / l0 if l0 > 0 else None),
        "primary_velocity_mm_per_u2": primary_v,
        "secondary_velocity_mm_per_u2": secondary_v,
        "effective_velocity_mm_per_u2": effective_v,
        "fastest_relevant_hotspot_component_id": fastest_cid,
        "fastest_relevant_velocity_mm_per_u2": effective_v,
        "velocity_selection_policy": "FASTEST_RELEVANT_HOTSPOT_NOT_PRIMARY_PREFERENCE",
        "secondary_hotspot_present": bool(any(cid != 0 for cid in latest_hs)),
        "hotspots": hotspot_rows,
        "reason": reason,
        "cap_governed_next": bool(cap_governed),
        "nominal_max_u2_increment_mm": nom_inc,
        "probe_interval_sec": float(probe_interval),
        "predictive_probe_movement_l0_mult": float(lc.get("predictive_probe_movement_l0_mult", 0.5)),
        "note": "live stop-and-accept trigger is hard stop; old tiny cap is not a normal stop; CAP_GOVERNED reported if safety ceiling reached without trigger",
    }


def _graded_safety_cfg(cfg: Dict[str, Any]) -> Dict[str, Any]:
    guard = cfg.get("coverage_guard") or (cfg.get("cycle") or {}).get("coverage_guard") or {}
    return guard.get("graded_safety") or {}


def _graded_safety_enabled(cfg: Dict[str, Any]) -> bool:
    return bool(_graded_safety_cfg(cfg).get("enabled", False))


def evaluate_stop_and_accept_monitor(cfg: Dict[str, Any],
                                     observations: Sequence[Dict[str, Any]],
                                     context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """REDUCED V1.1 pure stop-and-accept evaluator for live ODB observations.

    Stops loading cleanly at a saved equilibrium frame and accepts variable
    advance when, for ANY hotspot (including hole re-nucleation):
      - d >= 0.50 front is within predictive_margin of h > l0/2 boundary, where
        predictive_margin = max(1.5*l0, expected_tip_advance_before_next_check + 0.5*l0)
      - OR d >= 0.30 front reaches the h > l0/2 boundary (distance <= 0).
    Graded safety breaches inside observations are surfaced explicitly so the
    caller never masks them.
    """
    sa = _stop_and_accept_cfg(cfg)
    enabled = bool(sa.get("enabled", False))
    out: Dict[str, Any] = {
        "enabled": enabled,
        "stop_and_accept": False,
        "immediate_trigger": False,
        "reasons": [],
        "trigger_hotspots": [],
        "outside_xy_mm": [],
        "front_xy_mm": [],
        "predictive_margin_mm": None,
        "expected_tip_advance_before_next_check_mm": 0.0,
        "safety_breach_in_obs": False,
        "safety_breach_reasons": [],
        "observation": None,
        "observation_index": None,
        "step": None,
        "increment": None,
        "frame_value": None,
        "u2_mm": None,
        "rf2_kN": None,
        "tip_xy_mm": None,
    }
    if not enabled:
        return out
    l0 = _clean_float(cfg.get("l0_mm")) or 0.0
    if l0 <= 0.0:
        return out
    d50_mult = float(sa.get("d50_trigger_l0_mult", 1.5))
    extra_mult = float(sa.get("extra_margin_l0_mult", 0.5))
    ctx_adv = _clean_float((context or {}).get("expected_tip_advance_before_next_check_mm")) or 0.0
    for i, o in enumerate(observations or []):
        if not isinstance(o, dict):
            continue
        # Never trigger stop-and-accept during Step-1-Hold: loading has not
        # started advancing yet, so killing in Step-1 leaves no Step-2 frame.
        step_str = str(o.get("step") or "").strip().lower()
        if step_str and ("step-1" in step_str or "hold" in step_str or step_str == "1"):
            continue
        obs_adv = _clean_float(o.get("expected_tip_advance_before_next_check_mm"))
        exp_adv = max(0.0, obs_adv if obs_adv is not None else ctx_adv)
        pred_margin = max(d50_mult * l0, exp_adv + extra_mult * l0)
        hotspots = o.get("hotspots") or []
        reasons: List[str] = []
        trig_hs: List[Dict[str, Any]] = []
        front_xy: List[List[float]] = []
        outside_xy: List[List[float]] = []
        safety_reasons: List[str] = []
        if hotspots:
            for hs in hotspots:
                if not isinstance(hs, dict):
                    continue
                cid = hs.get("component_id", 0)
                d50_dist = _clean_float(hs.get("d50_min_dist_to_gt_half_mm"))
                d30_dist = _clean_float(hs.get("d30_min_dist_to_gt_half_mm"))
                d30_reach = bool(hs.get("d30_reaches_gt_half_boundary", False))
                hit = False
                if d50_dist is not None and d50_dist <= pred_margin + 1e-12:
                    reasons.append(
                        f"STOP_AND_ACCEPT_HS{cid}_D50_WITHIN_{pred_margin/l0:.3f}L0_AT_{d50_dist/l0:.3f}L0"
                    )
                    hit = True
                    if isinstance(hs.get("d50_closest_xy_mm"), (list, tuple)) and len(hs["d50_closest_xy_mm"]) >= 2:
                        front_xy.append([float(hs["d50_closest_xy_mm"][0]), float(hs["d50_closest_xy_mm"][1])])
                if d30_reach or (d30_dist is not None and d30_dist <= 1e-12):
                    reasons.append(
                        f"STOP_AND_ACCEPT_HS{cid}_D30_REACHES_GT_HALF_BOUNDARY"
                    )
                    hit = True
                    if isinstance(hs.get("d30_closest_xy_mm"), (list, tuple)) and len(hs["d30_closest_xy_mm"]) >= 2:
                        front_xy.append([float(hs["d30_closest_xy_mm"][0]), float(hs["d30_closest_xy_mm"][1])])
                if hit:
                    trig_hs.append(dict(hs))
                    if isinstance(hs.get("tip_xy_mm"), (list, tuple)) and len(hs["tip_xy_mm"]) >= 2:
                        front_xy.append([float(hs["tip_xy_mm"][0]), float(hs["tip_xy_mm"][1])])
                for xy in (hs.get("d50_in_coarse_gt_half_xy_mm") or []):
                    if isinstance(xy, (list, tuple)) and len(xy) >= 2:
                        outside_xy.append([float(xy[0]), float(xy[1])])
                for xy in (hs.get("d30_in_coarse_gt_ring1_xy_mm") or []):
                    if isinstance(xy, (list, tuple)) and len(xy) >= 2:
                        outside_xy.append([float(xy[0]), float(xy[1])])
        else:
            d50_dist = _clean_float(o.get("d50_min_dist_to_gt_half_mm"))
            d30_dist = _clean_float(o.get("d30_min_dist_to_gt_half_mm"))
            d30_reach = bool(o.get("d30_reaches_gt_half_boundary", False))
            if d50_dist is not None and d50_dist <= pred_margin + 1e-12:
                reasons.append(
                    f"STOP_AND_ACCEPT_D50_WITHIN_{pred_margin/l0:.3f}L0_AT_{d50_dist/l0:.3f}L0"
                )
            if d30_reach or (d30_dist is not None and d30_dist <= 1e-12):
                reasons.append("STOP_AND_ACCEPT_D30_REACHES_GT_HALF_BOUNDARY")
            if isinstance(o.get("tip_xy_mm"), (list, tuple)) and len(o["tip_xy_mm"]) >= 2:
                front_xy.append([float(o["tip_xy_mm"][0]), float(o["tip_xy_mm"][1])])
        n_d50_out = int(o.get("d50_in_coarse_gt_half_count") or 0)
        n_d30_out = int(o.get("d30_in_coarse_gt_ring1_count") or 0)
        if n_d50_out > 0:
            safety_reasons.append(
                f"GRADED_SAFETY_D50_IN_COARSE_GT_HALF_{n_d50_out}_MAXD_{float(o.get('d50_in_coarse_gt_half_max_d') or 0.0):.4f}"
            )
            for xy in (o.get("d50_in_coarse_gt_half_xy_mm") or []):
                if isinstance(xy, (list, tuple)) and len(xy) >= 2:
                    outside_xy.append([float(xy[0]), float(xy[1])])
        if n_d30_out > 0:
            safety_reasons.append(
                f"GRADED_SAFETY_D30_IN_COARSE_GT_RING1_{n_d30_out}_MAXD_{float(o.get('d30_in_coarse_gt_ring1_max_d') or 0.0):.4f}"
            )
            for xy in (o.get("d30_in_coarse_gt_ring1_xy_mm") or []):
                if isinstance(xy, (list, tuple)) and len(xy) >= 2:
                    outside_xy.append([float(xy[0]), float(xy[1])])
        if reasons or safety_reasons:
            imm = bool(i == 0 and (int(o.get("increment") or 0) <= 1 or bool(safety_reasons)
                                   or any("REACHES" in r or "AT_0.000L0" in r for r in reasons)))
            if not reasons and safety_reasons:
                reasons = list(safety_reasons)
            out.update({
                "stop_and_accept": True,
                "immediate_trigger": imm,
                "reasons": reasons,
                "trigger_hotspots": trig_hs,
                "outside_xy_mm": outside_xy,
                "front_xy_mm": front_xy,
                "predictive_margin_mm": float(pred_margin),
                "expected_tip_advance_before_next_check_mm": float(exp_adv),
                "safety_breach_in_obs": bool(safety_reasons),
                "safety_breach_reasons": safety_reasons,
                "observation": dict(o),
                "observation_index": i,
                "step": o.get("step"),
                "increment": o.get("increment"),
                "frame_value": _clean_float(o.get("frame_value")),
                "u2_mm": _clean_float(o.get("u2_mm")),
                "rf2_kN": _clean_float(o.get("rf2_kN")),
                "tip_xy_mm": o.get("tip_xy_mm"),
            })
            return out
    return out


def evaluate_graded_safety_guard(cfg: Dict[str, Any], metrics: Dict[str, Any]) -> Dict[str, Any]:
    """REDUCED V1.1 graded safety guard (pure evaluator).

    Rejects ONLY:
      1) d >= 0.50 in coarse elements with h > l0/2 (fine_h_over_l0 * l0)
      2) d >= 0.30 in coarse elements with h > l0   (ring1_h_over_l0 * l0)
    Damage in [0.30, 0.50) inside ring1 (0.5*l0 < h <= l0) is explicitly allowed.
    """
    raw = metrics.get("coverage_guard")
    out: Dict[str, Any] = {
        "enabled": True,
        "graded_safety": True,
        "passed": True,
        "reasons": [],
        "metrics": None,
        "violation_xy_mm": [],
    }
    if not isinstance(raw, dict) or not raw:
        out["passed"] = False
        out["reasons"] = ["COVERAGE_GUARD_METRICS_MISSING"]
        return out
    out["metrics"] = raw
    if raw.get("compute_error"):
        out["passed"] = False
        out["reasons"] = [f"COVERAGE_GUARD_COMPUTE_ERROR:{raw.get('compute_error')}"]
        return out
    n_d50 = int(raw.get("d50_in_coarse_gt_half_count") or 0)
    n_d30 = int(raw.get("d30_in_coarse_gt_ring1_count") or 0)
    viol_xy: List[List[float]] = []
    if n_d50 > 0:
        mx50 = float(raw.get("d50_in_coarse_gt_half_max_d") or 0.0)
        out["reasons"].append(f"GRADED_SAFETY_D50_IN_COARSE_GT_HALF_{n_d50}_ELEMS_MAXD_{mx50:.4f}")
        for xy in (raw.get("d50_in_coarse_gt_half_xy_mm") or []):
            if isinstance(xy, (list, tuple)) and len(xy) >= 2:
                viol_xy.append([float(xy[0]), float(xy[1])])
    if n_d30 > 0:
        mx30 = float(raw.get("d30_in_coarse_gt_ring1_max_d") or 0.0)
        out["reasons"].append(f"GRADED_SAFETY_D30_IN_COARSE_GT_RING1_{n_d30}_ELEMS_MAXD_{mx30:.4f}")
        for xy in (raw.get("d30_in_coarse_gt_ring1_xy_mm") or []):
            if isinstance(xy, (list, tuple)) and len(xy) >= 2:
                viol_xy.append([float(xy[0]), float(xy[1])])
    out["violation_xy_mm"] = viol_xy
    out["passed"] = not out["reasons"]
    return out


def evaluate_v1_1_fine_stepping(cfg: Dict[str, Any],
                                history: Sequence[Dict[str, Any]],
                                donor_state: Optional[Dict[str, Any]],
                                *,
                                nominal_advance_mm: float,
                                nominal_max_u2_inc_mm: Optional[float] = None) -> Dict[str, Any]:
    """REDUCED V1.1 advance cap & fine-stepping evaluator.

    Caps advance at nominal_advance_mm; applies 0.5x advance and max increment
    when ANY trigger holds:
      - near initiation (0.15 <= donor max_d < 0.50 or <=1 accepted cycles)
      - near peak (rf2 >= 90% of running peak or just passed peak)
      - new hotspot appeared vs prior accepted cycle
      - tip (or any hotspot) within 6*l0 of any hole boundary (from geometry)
      - re-entry on second RF rise (RF rising again after >=2% drop from prior peak)
    """
    sa = _stop_and_accept_cfg(cfg)
    nom_adv = float(nominal_advance_mm)
    nom_inc = _clean_float(nominal_max_u2_inc_mm)
    if not bool(sa.get("enabled", False)):
        return {
            "enabled": False,
            "fine_active": False,
            "triggers": [],
            "factor": 1.0,
            "advance_mm": nom_adv,
            "max_u2_increment_mm": nom_inc,
        }
    fs = sa.get("fine_stepping") or {}
    factor = float(fs.get("factor", 0.5))
    hole_l0_mult = float(fs.get("hole_proximity_l0_mult", 6.0))
    peak_frac = float(fs.get("near_peak_rf2_fraction", 0.90))
    rise_tol_frac = float(fs.get("second_rf_rise_drop_fraction", 0.02))
    l0 = _clean_float(cfg.get("l0_mm")) or 0.0
    ds = donor_state or {}
    donor_d = _clean_float(ds.get("max_d")) or 0.0
    donor_rf = _clean_float(ds.get("rf2_kN")) or 0.0
    acc = [r for r in (history or []) if r.get("kind") == "CYCLE_ATTEMPT" and bool(r.get("accepted"))]
    triggers: List[str] = []

    # 1. Near initiation
    if donor_d < 0.50 or len(acc) <= 1:
        triggers.append("NEAR_INITIATION")

    # 2. Near peak & 5. Re-entry on second RF rise
    rf_series: List[float] = []
    for r in (history or []):
        if r.get("kind") == "COARSE_DONOR" or (r.get("kind") == "CYCLE_ATTEMPT" and bool(r.get("accepted"))):
            v = _clean_float(r.get("rf2_end_kN"))
            if v is not None:
                rf_series.append(v)
    if donor_rf > 0.0 and (not rf_series or abs(rf_series[-1] - donor_rf) > 1e-12):
        rf_series.append(donor_rf)
    running_peak = max(rf_series) if rf_series else 0.0
    if running_peak > 0.0 and donor_rf >= peak_frac * running_peak - 1e-12:
        triggers.append("NEAR_PEAK")
    if len(rf_series) >= 3:
        local_peak = rf_series[0]
        saw_drop = False
        min_after_peak = local_peak
        for i in range(1, len(rf_series) - 1):
            if rf_series[i] > local_peak:
                local_peak = rf_series[i]
                saw_drop = False
                min_after_peak = local_peak
            elif local_peak > 0.0 and (local_peak - rf_series[i]) / local_peak >= rise_tol_frac - 1e-12:
                saw_drop = True
                min_after_peak = min(min_after_peak, rf_series[i])
        if saw_drop and rf_series[-1] > min_after_peak + 1e-9:
            triggers.append("SECOND_RF_RISE")

    # 3. New hotspot appeared
    if len(acc) >= 2:
        cur_hs = int(acc[-1].get("secondary_hotspot_component_count") or 0)
        prev_hs = int(acc[-2].get("secondary_hotspot_component_count") or 0)
        if cur_hs > prev_hs:
            triggers.append("NEW_HOTSPOT")

    # 4. Tip within 6*l0 of any hole boundary (geometry-driven, no hard-coding)
    geom = cfg.get("geometry") or {}
    holes: List[Tuple[float, float, float]] = []
    for v in (geom.get("voids") or []):
        holes.append((float(v["x"]), float(v["y"]), float(v["r"])))
    if not holes and geom.get("hole_center") is not None:
        holes.append((float(geom["hole_center"][0]), float(geom["hole_center"][1]),
                      float(geom["hole_radius"])))
    tip_xy = None
    if ds.get("tip_x_mm") is not None and ds.get("tip_y_mm") is not None:
        tip_xy = (float(ds["tip_x_mm"]), float(ds["tip_y_mm"]))
    if tip_xy is not None and holes and l0 > 0.0:
        for hx, hy, hr in holes:
            if math.hypot(tip_xy[0] - hx, tip_xy[1] - hy) - hr <= hole_l0_mult * l0 + 1e-12:
                triggers.append("NEAR_HOLE_BOUNDARY_6L0")
                break

    fine_active = bool(triggers)
    eff_factor = factor if fine_active else 1.0
    eff_adv = min(nom_adv, nom_adv * eff_factor)
    eff_inc = (nom_inc * eff_factor) if nom_inc is not None else None
    return {
        "enabled": True,
        "fine_active": fine_active,
        "triggers": triggers,
        "factor": float(eff_factor),
        "advance_mm": float(eff_adv),
        "nominal_advance_mm": float(nom_adv),
        "max_u2_increment_mm": (float(eff_inc) if eff_inc is not None else None),
    }


def build_v1_1_shifted_prepatch_spec(cfg: Dict[str, Any],
                                     coords_xy_mm: Sequence[Sequence[float]],
                                     *,
                                     tip_xy_mm: Optional[Sequence[float]] = None,
                                     prev_tip_xy_mm: Optional[Sequence[float]] = None,
                                     patch_level: int = 1,
                                     shift_l0_mult: float = 1.0) -> Optional[Dict[str, Any]]:
    """Build exact local pre-patch from previous front/outside coords shifted along tip direction."""
    l0 = _clean_float(cfg.get("l0_mm")) or 0.0
    if l0 <= 0.0 or not coords_xy_mm:
        return None
    guard = cfg.get("coverage_guard") or (cfg.get("cycle") or {}).get("coverage_guard") or {}
    lp = guard.get("local_patch") or {}
    radius_l0 = float(_clean_float(lp.get("radius_l0_mult")) or 1.0)
    radius_mm = radius_l0 * l0
    geom = cfg.get("geometry") or {}
    pb = tuple(float(x) for x in (geom.get("plate_bounds") or [0.0, 1.0, 0.0, 1.0]))
    ux, uy = 1.0, 0.0
    if (tip_xy_mm is not None and prev_tip_xy_mm is not None
            and len(tip_xy_mm) >= 2 and len(prev_tip_xy_mm) >= 2):
        vx = float(tip_xy_mm[0]) - float(prev_tip_xy_mm[0])
        vy = float(tip_xy_mm[1]) - float(prev_tip_xy_mm[1])
        vn = math.hypot(vx, vy)
        if vn > 1e-12:
            ux, uy = vx / vn, vy / vn
    shift = float(shift_l0_mult) * l0
    centers: List[List[float]] = []
    seen = set()

    def _add(x: float, y: float) -> None:
        if not (math.isfinite(x) and math.isfinite(y)):
            return
        if x < pb[0] - 1e-8 or x > pb[1] + 1e-8 or y < pb[2] - 1e-8 or y > pb[3] + 1e-8:
            return
        k = (round(x, 8), round(y, 8))
        if k not in seen:
            seen.add(k)
            centers.append([float(x), float(y)])

    for xy in coords_xy_mm:
        if not isinstance(xy, (list, tuple)) or len(xy) < 2:
            continue
        cx, cy = _clean_float(xy[0]), _clean_float(xy[1])
        if cx is None or cy is None:
            continue
        _add(cx, cy)
        if shift > 0.0:
            _add(cx + ux * shift, cy + uy * shift)
    packed = _pack_local_patch_centers(centers, radius_mm)
    if not packed:
        return None
    return {
        "enabled": True,
        "policy": COVERAGE_ROLLBACK_LOCAL_PATCH,
        "patch_level": int(patch_level),
        "radius_mm": radius_mm,
        "radius_l0_mult": radius_l0,
        "centers_mm": packed,
        "candidate_centers_count": len(centers),
        "centers_count": len(packed),
        "sources": {"v1_1_shifted_prepatch": len(centers)},
        "shift_direction_xy": [float(ux), float(uy)],
        "shift_l0_mult": float(shift_l0_mult),
        "skipped_hole_clearance_exempt_centers": 0,
        "metadata": {"origin": "v1_1_stop_front_or_outside_shifted"},
    }


def evaluate_coverage_guard(cfg: Dict[str, Any], metrics: Dict[str, Any]) -> Dict[str, Any]:
    """Generic post-cycle coverage guard (pure evaluation of backend raw mesh metrics)."""
    if _graded_safety_enabled(cfg):
        return evaluate_graded_safety_guard(cfg, metrics)
    guard = cfg.get("coverage_guard") or (cfg.get("cycle") or {}).get("coverage_guard") or {}
    out: Dict[str, Any] = {"enabled": bool(guard.get("enabled", False)), "passed": True,
                           "reasons": [], "metrics": None}
    if not out["enabled"]:
        return out
    raw = metrics.get("coverage_guard")
    if not isinstance(raw, dict) or not raw:
        out["passed"] = False
        out["reasons"] = ["COVERAGE_GUARD_METRICS_MISSING"]
        return out
    out["metrics"] = raw
    if raw.get("compute_error"):
        out["passed"] = False
        out["reasons"] = [f"COVERAGE_GUARD_COMPUTE_ERROR:{raw.get('compute_error')}"]
        return out
    l0 = _clean_float(cfg.get("l0_mm")) or 0.0
    n_new = int(raw.get("damage_outside_refined_new_nodes") or 0)
    if n_new > 0:
        mx = float(raw.get("damage_outside_refined_new_max_d") or 0.0)
        out["reasons"].append(f"COVERAGE_DAMAGE_OUTSIDE_REFINED_{n_new}_NODES_MAXD_{mx:.4f}")
    if "secondary_hotspot_outside_refined_count" in raw:
        sec_out = int(raw.get("secondary_hotspot_outside_refined_count") or 0)
        base_sec = int(raw.get("secondary_hotspot_outside_refined_baseline_count") or 0)
        if sec_out > max(0, base_sec):
            out["reasons"].append(f"COVERAGE_SECONDARY_HOTSPOT_OUTSIDE_REFINED_{sec_out}_COMPONENTS")
    else:
        solved_hot = int(raw.get("secondary_hotspot_count") or 0)
        base_hot = int(raw.get("secondary_hotspot_baseline_count") or 0)
        if solved_hot > 1 and solved_hot > max(1, base_hot):
            out["reasons"].append(f"COVERAGE_SECONDARY_HOTSPOT_{solved_hot}_COMPONENTS")
    if "tip_ahead_4l0_coarse_elems" in raw:
        n_ahead = int(raw.get("tip_ahead_4l0_coarse_elems") or 0)
        if n_ahead > 0:
            max_h_ahead = float(raw.get("tip_ahead_4l0_coarse_max_h_mm") or 0.0)
            out["reasons"].append(f"COVERAGE_COARSE_ELEMENT_AHEAD_4L0_{n_ahead}_ELEMS_MAXH_{max_h_ahead:.6f}MM")
    else:
        out["reasons"].append("COVERAGE_AHEAD_H_METRICS_MISSING")
    n_coarse = int(raw.get("n_coarse_elems") or 0)
    exempt = _tip_boundary_arrival_verification(cfg, raw, guard)
    if n_coarse > 0:
        dist = raw.get("tip_to_coarse_refined_boundary_mm")
        if dist is None or _clean_float(dist) is None:
            out["reasons"].append("COVERAGE_TIP_BOUNDARY_DISTANCE_MISSING")
        else:
            dval = float(dist)
            margin_l0 = float(guard.get("tip_margin_l0", 2.0))
            margin_mm = margin_l0 * l0
            if l0 > 0.0 and dval <= margin_mm + 1e-12:
                if exempt.get("verified"):
                    exempt["exempted"] = True
                else:
                    out["reasons"].append(
                        f"COVERAGE_TIP_WITHIN_{margin_l0:g}L0_COARSE_BOUNDARY_{dval:.6f}MM_{dval/l0:.3f}L0")
    out["tip_boundary_exemption"] = exempt
    out["passed"] = not out["reasons"]
    return out


# ---- Backends ---------------------------------------------------------------------
class ReplaySolverBackend:
    """Replay recorded Case 2 per-cycle metrics through the driver decision engine."""

    def __init__(self, cfg: Dict[str, Any], metrics_json: Path, clock: Any = None) -> None:
        self.cfg = cfg
        self.clock = clock
        self.path = Path(metrics_json)
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.schema = data.get("schema")
        self.cycles: List[Dict[str, Any]] = list(data.get("cycles", []))
        self.baseline: Dict[str, Any] = dict(data.get("baseline_c00", {}))
        self.cursor = 0

    def run_coarse_donor(self, cfg: Dict[str, Any], run_dir: Path) -> Dict[str, Any]:
        b = self.baseline
        state = {
            "attempt_id": "coarse_donor",
            "label": "C00_DONOR_REPLAY",
            "u2_mm": float(b["u2_mm"]),
            "rf2_kN": float(b["rf2_end_kN"]),
            "e_elastic_kNmm": float(b["e_el_end_kNmm"]),
            "e_fracture_kNmm": float(b["e_fr_end_kNmm"]),
            "max_d": float(b["max_d"]),
            "elems": int(b.get("elems", 0)),
            "q4": int(b.get("q4", 0)),
            "t3": int(b.get("t3", 0)),
            "n_nodes": int(b.get("n_nodes", 0)),
            "hanging_ties": int(b.get("hanging_ties", 0)),
            "state_loader": None,
        }
        metrics = {
            "solver_status": "SOLVED",
            "exit_status": 0,
            "sta_completed_successfully": True,
            "u2_mm": state["u2_mm"],
            "rf2_kN": state["rf2_kN"],
            "e_elastic_kNmm": state["e_elastic_kNmm"],
            "e_fracture_kNmm": state["e_fracture_kNmm"],
            "max_d": state["max_d"],
            "elems": state["elems"], "q4": state["q4"], "t3": state["t3"], "n_nodes": state["n_nodes"],
            "cutoff_step": 1, "cutoff_inc": 190,
            "cutoff_t": None, "cutoff_rule": "REPLAY_RECORDED_CASE2_BASELINE_C00",
            "cutoff_max_d": state["max_d"], "cutoff_trigger_value": 0.30,
            "replay_record_index": -1,
        }
        return {
            "attempt_id": "coarse_donor",
            "solver_status": "SOLVED",
            "metrics": metrics,
            "state": state,
            "solver_wall_sec": 0.0,
            "attempt_dir_rel": "donor/replay_coarse_donor",
        }

    def _record_to_metrics(self, rec: Dict[str, Any], idx: int) -> Dict[str, Any]:
        exit_status = int(rec.get("exit_status", 0))
        sta = bool(rec.get("sta_completed_successfully", True))
        solver_status = "SOLVED" if (exit_status == 0 and sta) else "SOLVER_FAILED"
        tip = rec.get("tip_xy_mm")
        tip_x = float(tip[0]) if isinstance(tip, (list, tuple)) and len(tip) >= 2 and tip[0] is not None else None
        tip_y = float(tip[1]) if isinstance(tip, (list, tuple)) and len(tip) >= 2 and tip[1] is not None else None
        nodes_ge = rec.get("n_nodes_ge_0.5", rec.get("nodes_d_ge_0p5"))
        holes_untouched = rec.get("holes_untouched")
        holes_source = rec.get("holes_status_source")
        if holes_untouched is None:
            holes_source = "NOT_PRESENT_IN_RECORDED_METRICS_JSON"
        return {
            "solver_status": solver_status,
            "exit_status": exit_status,
            "sta_completed_successfully": sta,
            "label": rec.get("label"),
            "u2_start_mm": rec.get("u2_start_mm"),
            "u2_end_mm": rec.get("u2_end_mm"),
            "target_u2_mm": rec.get("u2_end_mm"),
            "max_d_before": rec.get("max_d_before"),
            "max_d_after_hold": rec.get("max_d_after_hold"),
            "max_d_end": rec.get("max_d_end"),
            "rf2_transfer_inc1_jump_pct": rec.get("rf2_transfer_inc1_jump_pct"),
            "rf2_hold_end_jump_pct": rec.get("rf2_hold_end_jump_pct"),
            "e_el_hold_end_jump_pct": rec.get("e_el_hold_end_jump_pct"),
            "e_fr_hold_end_jump_pct": rec.get("e_fr_hold_end_jump_pct"),
            "d_healing_count": int(rec.get("d_healing_count", 0)),
            "h_healing_count": int(rec.get("h_healing_count", 0)),
            "min_dd": rec.get("min_dd"),
            "min_dh": rec.get("min_dh"),
            "rf2_end_kN": rec.get("rf2_end_kN"),
            "e_el_end_kNmm": rec.get("e_el_end_kNmm"),
            "e_fr_end_kNmm": rec.get("e_fr_end_kNmm"),
            "elems": rec.get("elems"), "q4": rec.get("q4"), "t3": rec.get("t3"),
            "n_nodes": rec.get("n_nodes"),
            "hanging_ties": rec.get("hanging_ties"),
            "nodes_d_ge_0p5": nodes_ge,
            "tip_xy_mm": tip,
            "tip_x_mm": tip_x, "tip_y_mm": tip_y,
            "tip_source": rec.get("tip_source"),
            "tip_max_x_xy_mm": rec.get("tip_max_x_xy_mm"),
            "tip_to_hole_rim_mm": rec.get("tip_to_hole_rim_mm"),
            "n_frames_post_hold": rec.get("n_frames_post_hold"),
            "holes_detected": rec.get("holes_detected"),
            "holes_untouched": holes_untouched,
            "holes_status_source": holes_source,
            "pbs_walltime": rec.get("pbs_walltime"),
            "replay_record_index": idx,
            "source_inp": rec.get("inp"),
            "source_ev_dir": None,
        }

    def run_cycle_attempt(self, cfg: Dict[str, Any], run_dir: Path, request: Dict[str, Any]) -> Dict[str, Any]:
        if self.cursor >= len(self.cycles):
            raise RuntimeError(f"ReplaySolverBackend exhausted after {self.cursor} recorded cycles")
        idx = self.cursor
        rec = self.cycles[idx]
        self.cursor += 1
        metrics = self._record_to_metrics(rec, idx)
        wall = parse_hms_sec(rec.get("pbs_walltime", "00:00:00")) if rec.get("pbs_walltime") else 0.0
        state = {
            "attempt_id": request["attempt_id"],
            "label": rec.get("label"),
            "u2_mm": float(metrics["u2_end_mm"]),
            "rf2_kN": float(metrics["rf2_end_kN"]),
            "e_elastic_kNmm": float(metrics["e_el_end_kNmm"]),
            "e_fracture_kNmm": float(metrics["e_fr_end_kNmm"]),
            "max_d": float(metrics["max_d_end"]),
            "elems": int(metrics.get("elems") or 0),
            "q4": int(metrics.get("q4") or 0),
            "t3": int(metrics.get("t3") or 0),
            "n_nodes": int(metrics.get("n_nodes") or 0),
            "hanging_ties": int(metrics.get("hanging_ties") or 0),
            "state_loader": None,
        }
        return {
            "attempt_id": request["attempt_id"],
            "solver_status": metrics["solver_status"],
            "metrics": metrics,
            "state": state,
            "solver_wall_sec": wall,
            "attempt_dir_rel": "attempts/replay_%s" % (rec.get("label") or f"rec{idx}"),
        }


class MockSolverBackend:
    """Scripted mock backend for unit tests (no Abaqus, deterministic)."""

    def __init__(self, cfg: Dict[str, Any], cycle_script: Sequence[Any],
                 coarse_state: Optional[Dict[str, Any]] = None, clock: Any = None,
                 coarse_wall_sec: float = 5.0, write_evidence_dirs: bool = True) -> None:
        self.cfg = cfg
        self.cycle_script = list(cycle_script)
        self.coarse_state = dict(coarse_state or self.default_mock_donor_state(cfg))
        self.clock = clock
        self.cursor = 0
        self.coarse_wall_sec = float(coarse_wall_sec)
        self.write_evidence_dirs = bool(write_evidence_dirs)
        self.requests: List[Dict[str, Any]] = []

    @staticmethod
    def default_mock_donor_state(cfg: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "attempt_id": "coarse_donor",
            "label": "C00_DONOR_MOCK",
            "u2_mm": 0.005501,
            "rf2_kN": 0.590013,
            "e_elastic_kNmm": 0.00162285,
            "e_fracture_kNmm": 5.4480e-5,
            "max_d": 0.3045,
            "elems": 2906, "q4": 2801, "t3": 105, "n_nodes": 3010, "hanging_ties": 0,
            "tip_x_mm": 0.5, "tip_y_mm": 0.5,
            "state_loader": None,
        }

    def run_coarse_donor(self, cfg: Dict[str, Any], run_dir: Path) -> Dict[str, Any]:
        st = dict(self.coarse_state)
        metrics = {
            "solver_status": "SOLVED", "exit_status": 0, "sta_completed_successfully": True,
            "u2_mm": st["u2_mm"], "rf2_kN": st["rf2_kN"],
            "e_elastic_kNmm": st["e_elastic_kNmm"], "e_fracture_kNmm": st["e_fracture_kNmm"],
            "max_d": st["max_d"], "elems": st["elems"], "q4": st["q4"], "t3": st["t3"],
            "n_nodes": st["n_nodes"],
            "cutoff_step": 1, "cutoff_inc": 190, "cutoff_t": 0.38,
            "cutoff_rule": "max_d_threshold", "cutoff_max_d": st["max_d"],
            "cutoff_trigger_value": 0.30,
        }
        return {
            "attempt_id": "coarse_donor", "solver_status": "SOLVED", "metrics": metrics,
            "state": st, "solver_wall_sec": self.coarse_wall_sec,
            "attempt_dir_rel": "donor/mock_coarse_donor",
        }

    def _normalize(self, request: Dict[str, Any], item: Dict[str, Any]) -> Dict[str, Any]:
        donor = request["donor_state"]
        cfg = self.cfg
        metric_over = item.get("metrics", item)
        m = dict(metric_over)
        hold_jump = float(m.get("rf2_hold_end_jump_pct", -0.2))
        m.setdefault("rf2_transfer_inc1_jump_pct", 0.0)
        m.setdefault("rf2_hold_end_jump_pct", hold_jump)
        m.setdefault("e_el_hold_end_jump_pct", hold_jump)
        m.setdefault("e_fr_hold_end_jump_pct", abs(hold_jump) * 0.5)
        m.setdefault("d_healing_count", 0)
        m.setdefault("h_healing_count", 0)
        m.setdefault("min_dd", 0.0)
        m.setdefault("min_dh", 0.0)
        m.setdefault("exit_status", 0)
        m.setdefault("sta_completed_successfully", True)
        m.setdefault("solver_status", "SOLVED")
        m.setdefault("u2_start_mm", donor["u2_mm"])
        m.setdefault("u2_end_mm", request["target_u2_mm"])
        m.setdefault("max_d_before", donor["max_d"])
        m.setdefault("max_d_after_hold", donor["max_d"])
        m.setdefault("max_d_end", donor["max_d"])
        m.setdefault("rf2_end_kN", donor["rf2_kN"])
        m.setdefault("e_el_end_kNmm", donor["e_elastic_kNmm"] * (1.0 + float(m["e_el_hold_end_jump_pct"]) / 100.0))
        m.setdefault("e_fr_end_kNmm", donor["e_fracture_kNmm"] * (1.0 + float(m["e_fr_hold_end_jump_pct"]) / 100.0))
        m.setdefault("elems", donor["elems"] + 20)
        m.setdefault("q4", donor["q4"])
        m.setdefault("t3", donor["t3"] + 20)
        m.setdefault("n_nodes", donor["n_nodes"] + 10)
        m.setdefault("hanging_ties", 0)
        m.setdefault("nodes_d_ge_0p5", 0)
        m.setdefault("tip_xy_mm", [0.5, 0.5])
        m.setdefault("tip_x_mm", m["tip_xy_mm"][0])
        m.setdefault("tip_y_mm", m["tip_xy_mm"][1])
        m.setdefault("tip_to_hole_rim_mm", None)
        exp_h = int(cfg["geometry"].get("expected_holes", 0))
        m.setdefault("holes_detected", exp_h if exp_h else None)
        m.setdefault("holes_untouched", True if exp_h else None)
        m.setdefault("holes_status_source", "MOCK")
        m.setdefault("n_frames_post_hold", 50)
        m.setdefault("label", item.get("label") or f"MOCK_CYCLE_{request['cycle']}_ATT{request['attempt_index']}")
        m.setdefault("pbs_walltime", None)
        m.setdefault("replay_record_index", None)
        m.setdefault("source_inp", None)
        m.setdefault("source_ev_dir", None)
        return m

    def run_cycle_attempt(self, cfg: Dict[str, Any], run_dir: Path, request: Dict[str, Any]) -> Dict[str, Any]:
        self.requests.append(dict(request))
        if self.cursor >= len(self.cycle_script):
            raise RuntimeError(f"MockSolverBackend script exhausted at attempt {request['attempt_id']}")
        item = self.cycle_script[self.cursor]
        self.cursor += 1
        if callable(item):
            item = item(request)
        if not isinstance(item, dict):
            raise TypeError(f"Mock script item must be dict or callable returning dict, got {type(item)!r}")
        if item.get("raise"):
            if self.write_evidence_dirs:
                adir = Path(run_dir) / "attempts" / request["attempt_id"]
                adir.mkdir(parents=True, exist_ok=True)
                (adir / "interrupted_partial.json").write_text(
                    json.dumps({"attempt_id": request["attempt_id"], "interrupted": True,
                                "reason": str(item["raise"])}, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")
            raise RuntimeError(str(item["raise"]))
        metrics = self._normalize(request, item)
        wall = float(item.get("solver_wall_sec", 10.0))
        if self.write_evidence_dirs:
            adir = Path(run_dir) / "attempts" / request["attempt_id"]
            adir.mkdir(parents=True, exist_ok=True)
            (adir / "mock_evidence.json").write_text(
                json.dumps({"attempt_id": request["attempt_id"], "mock": True, "metrics": metrics},
                           indent=2, sort_keys=True) + "\n", encoding="utf-8")
        state = {
            "attempt_id": request["attempt_id"],
            "label": metrics["label"],
            "u2_mm": float(metrics["u2_end_mm"]),
            "rf2_kN": float(metrics["rf2_end_kN"]),
            "e_elastic_kNmm": float(metrics["e_el_end_kNmm"]),
            "e_fracture_kNmm": float(metrics["e_fr_end_kNmm"]),
            "max_d": float(metrics["max_d_end"]),
            "elems": int(metrics.get("elems") or 0),
            "q4": int(metrics.get("q4") or 0),
            "t3": int(metrics.get("t3") or 0),
            "n_nodes": int(metrics.get("n_nodes") or 0),
            "hanging_ties": int(metrics.get("hanging_ties") or 0),
            "tip_x_mm": metrics.get("tip_x_mm"),
            "tip_y_mm": metrics.get("tip_y_mm"),
            "state_loader": None,
        }
        return {
            "attempt_id": request["attempt_id"],
            "solver_status": metrics["solver_status"],
            "metrics": metrics,
            "state": state,
            "solver_wall_sec": wall,
            "attempt_dir_rel": f"attempts/{request['attempt_id']}",
        }


class DryRunBackend(MockSolverBackend):
    """Deterministic no-Abaqus backend for --mode dry-run: accepts 3 synthetic cycles
    (RF2 0.59 -> 0.472 -> 0.236 -> 0.0236 kN = 4% of initial peak) and reaches
    COMPLETED_SEVERANCE. Clearly synthetic; never physical evidence."""

    def __init__(self, cfg: Dict[str, Any], clock: Any = None) -> None:
        super().__init__(cfg, cycle_script=[], clock=clock, write_evidence_dirs=True)
        self._n = 0

    def run_cycle_attempt(self, cfg: Dict[str, Any], run_dir: Path, request: Dict[str, Any]) -> Dict[str, Any]:
        self._n += 1
        donor_rf2 = float(request["donor_state"]["rf2_kN"])
        factor = {1: 0.8, 2: 0.5, 3: 0.1}.get(self._n, 0.99)
        rf2_end = donor_rf2 * factor
        item = {
            "solver_wall_sec": 1.0 * self._n,
            "metrics": {
                "rf2_end_kN": rf2_end,
                "max_d_end": min(1.0, float(request["donor_state"]["max_d"]) + 0.05),
                "nodes_d_ge_0p5": self._n,
            },
            "label": f"DRYRUN_C{request['cycle']:02d}_A{request['attempt_index']:02d}",
        }
        self.cycle_script.append(item)
        return super().run_cycle_attempt(cfg, run_dir, request)


# ---- Driver state machine ---------------------------------------------------------
class AutonomousDriver:
    def __init__(self, cfg: Dict[str, Any], run_dir: Path, backend: Any,
                 clock: Any = None, mode: str = "dry-run") -> None:
        validate_case_config(cfg)
        self.cfg = cfg
        self.case_id = cfg["case_id"]
        self.config_sha = config_sha256({k: v for k, v in cfg.items() if not k.startswith("_")})
        self.run_dir = Path(run_dir).resolve()
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.backend = backend
        self.clock = clock if clock is not None else SystemClock()
        self.mode = mode
        if self.mode == "real" and self.case_id in REAL_BLOCKED_CASE_REASONS:
            geom = self.cfg.get("geometry") or {}
            pin_hole_ok = (
                self.case_id == "case3"
                and str(geom.get("bc_mode", "")) == "pin_hole_pull"
                and geom.get("fix_bottom_u1_all") is True
                and isinstance(geom.get("rp_coords_mm"), list)
                and len(geom.get("rp_coords_mm")) == 2
            )
            if not pin_hole_ok:
                raise ValueError(
                    f"REAL_EXECUTION_BLOCKED:{self.case_id}:{REAL_BLOCKED_CASE_REASONS[self.case_id]}")
        self.logger = DriverLogger(self.run_dir / "driver.log.jsonl", self.clock)

        # state machine variables (persisted in checkpoint)
        self.phase = "init"
        self.status = STATUS_RUNNING
        self.donor: Optional[Dict[str, Any]] = None
        self.base_donor: Optional[Dict[str, Any]] = None
        self.accepted_cycles = 0
        self.current_cycle = 1
        self.attempt_index = 1
        self.halving_level = 0
        self.coverage_enlarge_level = 0
        self.coverage_local_patch_level = 0
        self.coverage_local_patch = None
        self.coverage_wedge_remedy_level = 0
        self.current_advance_mm = float(cfg["cycle"]["u2_advance_mm"])
        self.late_stage_active = False
        self.tail_extension_active = False
        self.rejected_streak_in_cycle = 0
        self.peak_rf2_kN = 0.0
        self.complete_peak_rf2_kN = 0.0
        self.complete_peak_location: Optional[Dict[str, Any]] = None
        self.endpoint_peak_rf2_kN = 0.0
        self.endpoint_peak_attempt_id: Optional[str] = None
        self.in_progress: Optional[Dict[str, Any]] = None
        self.resume_epoch = 0
        self.log_seq = 0
        self.history: List[Dict[str, Any]] = []
        self.history_seq = 0
        self.cumulative_solver_wall_sec = 0.0
        self.termination_reason: Optional[str] = None
        self.driver_started_monotonic = self.clock.monotonic()

    # -- paths
    @property
    def checkpoint_path(self) -> Path:
        return self.run_dir / "checkpoint.json"

    @property
    def history_json_path(self) -> Path:
        return self.run_dir / "full_history.json"

    @property
    def history_csv_path(self) -> Path:
        return self.run_dir / "full_history.csv"

    @property
    def cost_json_path(self) -> Path:
        return self.run_dir / "cost_accounting.json"

    @property
    def cost_breakdown_json_path(self) -> Path:
        return self.run_dir / "cycle_cost_breakdown.json"

    @property
    def cost_breakdown_csv_path(self) -> Path:
        return self.run_dir / "cycle_cost_breakdown.csv"

    @property
    def summary_json_path(self) -> Path:
        return self.run_dir / "run_summary.json"

    @property
    def manifest_json_path(self) -> Path:
        return self.run_dir / "manifest.json"

    @property
    def config_snapshot_path(self) -> Path:
        return self.run_dir / "config_snapshot.json"

    # -- checkpoint
    def _checkpoint_payload(self) -> Dict[str, Any]:
        return {
            "schema": CHECKPOINT_SCHEMA,
            "driver_version": DRIVER_VERSION,
            "case_id": self.case_id,
            "mode": self.mode,
            "config_sha256": self.config_sha,
            "status": self.status,
            "phase": self.phase,
            "accepted_cycles": self.accepted_cycles,
            "current_cycle": self.current_cycle,
            "attempt_index": self.attempt_index,
            "halving_level": self.halving_level,
            "coverage_enlarge_level": int(self.coverage_enlarge_level),
            "coverage_local_patch_level": int(self.coverage_local_patch_level),
            "coverage_local_patch": self.coverage_local_patch,
            "coverage_wedge_remedy_level": int(self.coverage_wedge_remedy_level),
            "current_advance_mm": self.current_advance_mm,
            "late_stage_active": bool(self.late_stage_active),
            "tail_extension_active": bool(self.tail_extension_active),
            "rejected_streak_in_cycle": self.rejected_streak_in_cycle,
            "donor": self.donor,
            "base_donor": self.base_donor,
            "peak_rf2_kN": self.peak_rf2_kN,
            "complete_peak_rf2_kN": self.complete_peak_rf2_kN,
            "complete_peak_location": self.complete_peak_location,
            "endpoint_peak_rf2_kN": self.endpoint_peak_rf2_kN,
            "endpoint_peak_attempt_id": self.endpoint_peak_attempt_id,
            "in_progress": self.in_progress,
            "resume_epoch": self.resume_epoch,
            "log_seq": self.logger.seq,
            "history_rows": len(self.history),
            "history_seq": self.history_seq,
            "cumulative_solver_wall_sec": self.cumulative_solver_wall_sec,
            "termination_reason": self.termination_reason,
            "saved_at_utc": self.clock.utc_now(),
        }

    def _save_checkpoint(self) -> None:
        atomic_write_text(self.checkpoint_path, json.dumps(self._checkpoint_payload(), indent=2, sort_keys=True) + "\n")

    def _load_checkpoint(self) -> Dict[str, Any]:
        cp = json.loads(self.checkpoint_path.read_text(encoding="utf-8"))
        if cp.get("schema") != CHECKPOINT_SCHEMA:
            raise ValueError("checkpoint schema mismatch")
        if cp.get("case_id") != self.case_id:
            raise ValueError(f"checkpoint case_id {cp.get('case_id')!r} != {self.case_id!r}")
        if cp.get("config_sha256") != self.config_sha:
            rb_cfg = (self.cfg.get("cycle") or {}).get("rollback") or {}
            allow_cfg_change = (bool(rb_cfg.get("allow_config_change_on_snap_resume", False))
                                or bool(rb_cfg.get("allow_config_change_on_resume", False)))
            status_ok = (cp.get("status") == STATUS_STOPPED_PHYSICAL_SNAP_EVENT
                         or bool(cp.get("in_progress"))
                         or rb_cfg.get("resume_from_accepted_cycle") is not None)
            if not (allow_cfg_change and status_ok):
                raise ValueError("checkpoint config_sha256 mismatch (config changed since checkpoint)")
        if cp.get("mode") != self.mode:
            raise ValueError(f"checkpoint mode {cp.get('mode')!r} != {self.mode!r}")
        self.phase = cp["phase"]
        self.status = cp["status"]
        self.donor = cp.get("donor")
        self.base_donor = cp.get("base_donor")
        self.accepted_cycles = int(cp["accepted_cycles"])
        self.current_cycle = int(cp["current_cycle"])
        self.attempt_index = int(cp["attempt_index"])
        self.halving_level = int(cp["halving_level"])
        self.coverage_enlarge_level = int(cp.get("coverage_enlarge_level", 0))
        self.coverage_local_patch_level = int(cp.get("coverage_local_patch_level", 0))
        self.coverage_local_patch = cp.get("coverage_local_patch")
        self.coverage_wedge_remedy_level = int(cp.get("coverage_wedge_remedy_level", 0))
        self.current_advance_mm = float(cp["current_advance_mm"])
        self.late_stage_active = bool(cp.get("late_stage_active", False))
        self.tail_extension_active = bool(cp.get("tail_extension_active", False))
        self.rejected_streak_in_cycle = int(cp["rejected_streak_in_cycle"])
        self.peak_rf2_kN = float(cp["peak_rf2_kN"])
        self.complete_peak_rf2_kN = float(cp.get("complete_peak_rf2_kN", self.peak_rf2_kN))
        self.complete_peak_location = cp.get("complete_peak_location")
        self.endpoint_peak_rf2_kN = float(cp.get("endpoint_peak_rf2_kN", 0.0))
        self.endpoint_peak_attempt_id = cp.get("endpoint_peak_attempt_id")
        self.in_progress = cp.get("in_progress")
        self.resume_epoch = int(cp.get("resume_epoch", 0))
        self.log_seq = int(cp.get("log_seq", 0))
        self.cumulative_solver_wall_sec = float(cp.get("cumulative_solver_wall_sec", 0.0))
        self.termination_reason = cp.get("termination_reason")
        return cp

    def _reconcile_monitoring_overhead_from_live_feeds(self) -> List[Dict[str, Any]]:
        """Ensure history/cost monitoring_overhead_sec includes full live producer overhead."""
        feed_name = str(_stop_and_accept_cfg(self.cfg).get("feed_filename", "v1_1_stop_and_accept_live_metrics.json"))
        corrections: List[Dict[str, Any]] = []
        for row in self.history:
            if row.get("kind") not in ("CYCLE_ATTEMPT", "COARSE_DONOR"):
                continue
            rel = row.get("attempt_dir_rel")
            if not rel:
                continue
            fp = self.run_dir / str(rel) / feed_name
            if not fp.is_file():
                continue
            try:
                data = json.loads(fp.read_text(encoding="utf-8"))
                feed_mon = float(data.get("monitoring_overhead_sec") or 0.0)
            except Exception:
                continue
            stored = float(row.get("monitoring_overhead_sec") or 0.0)
            if feed_mon > stored + 1e-9:
                row["monitoring_overhead_sec_before_reconcile"] = stored
                row["monitoring_overhead_sec"] = float(feed_mon)
                row["monitoring_overhead_sec_source"] = "live_producer_feed_reconciled"
                row["monitoring_probe_count"] = int(data.get("probe_count") or 0)
                corrections.append({
                    "seq": row.get("seq"), "cycle": row.get("cycle"), "attempt_id": row.get("attempt_id"),
                    "stored_sec": stored, "live_feed_sec": float(feed_mon),
                    "probe_count": int(row.get("monitoring_probe_count") or 0),
                })
        if corrections:
            self.logger.event(
                "monitoring_overhead_reconciled",
                corrections=corrections,
                total_monitoring_overhead_sec=round(sum(float(r.get("monitoring_overhead_sec") or 0.0) for r in self.history), 6),
            )
        return corrections

    def _apply_explicit_checkpoint_resume(self, target_cycle: int, rb_cfg: Dict[str, Any]) -> None:
        """Formal checkpoint-resume: rebuild donor/history from a chosen accepted cycle (all cases)."""
        matches = [(i, r) for i, r in enumerate(self.history)
                   if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True
                   and int(r.get("cycle") or 0) == int(target_cycle)]
        if not matches:
            raise RuntimeError(f"resume_from_accepted_cycle={target_cycle}: no accepted CYCLE_ATTEMPT row")
        idx, row = matches[-1]
        donor = donor_state_from_accepted_history_row(row, run_dir=self.run_dir)
        import shutil
        ts = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        backup_rel = f"pre_resume_backups/cycle{int(target_cycle):02d}_{ts}"
        backup_dir = self.run_dir / backup_rel
        backup_dir.mkdir(parents=True, exist_ok=False)
        for fname in ("checkpoint.json", "full_history.json", "full_history.csv",
                      "cycle_cost_breakdown.json", "summary.json", "config_snapshot.json",
                      "driver.log.jsonl"):
            src = self.run_dir / fname
            if src.is_file():
                shutil.copy2(src, backup_dir / fname)
        old_row_count = len(self.history)
        prefix = self.history[:idx + 1]
        self.history = prefix
        self.history_seq = len(prefix)
        self._reconcile_monitoring_overhead_from_live_feeds()
        self._write_history_and_cost()
        peaks = [p for p in (_clean_float(r.get("peak_rf2_kN")) for r in prefix) if p is not None]
        retained_peak_override = _clean_float((self.cfg.get("cycle") or {}).get("retained_peak_rf2_kN"))
        if retained_peak_override is not None:
            peaks.append(retained_peak_override)
        acc_prefix = [r for r in prefix if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True]
        complete_candidates = []
        for r in acc_prefix:
            val = _clean_float(r.get("solver_peak_rf2_kN"))
            if val is None:
                val = _clean_float(r.get("complete_peak_rf2_kN"))
            if val is None:
                val = _clean_float(r.get("peak_rf2_kN"))
            if val is not None:
                complete_candidates.append((val, r))
        if complete_candidates:
            cpk, cpr = max(complete_candidates, key=lambda x: x[0])
            self.complete_peak_rf2_kN = max(cpk, retained_peak_override or 0.0)
            self.complete_peak_location = {"cycle": int(cpr.get("cycle") or 0), "attempt_id": cpr.get("attempt_id"),
                                           "u2_mm": _clean_float(cpr.get("solver_peak_u2_mm")) if _clean_float(cpr.get("solver_peak_u2_mm")) is not None else _clean_float(cpr.get("u2_end_mm")),
                                           "step": cpr.get("solver_peak_step"), "increment": cpr.get("solver_peak_increment")}
        else:
            self.complete_peak_rf2_kN = max(peaks) if peaks else float(donor["rf2_kN"])
            self.complete_peak_location = {"cycle": 0, "attempt_id": donor.get("attempt_id")}
        self.peak_rf2_kN = max(self.complete_peak_rf2_kN, max(peaks) if peaks else 0.0)
        ep_candidates = [(float(r["rf2_end_kN"]), r) for r in acc_prefix if _clean_float(r.get("rf2_end_kN")) is not None]
        if ep_candidates:
            epk, epr = max(ep_candidates, key=lambda x: x[0])
            self.endpoint_peak_rf2_kN = epk
            self.endpoint_peak_attempt_id = epr.get("attempt_id")
        else:
            self.endpoint_peak_rf2_kN = float(donor["rf2_kN"])
            self.endpoint_peak_attempt_id = donor.get("attempt_id")
        early_cfg = (self.cfg.get("cycle") or {}).get("early_intervention") or {}
        donor_max_d = _clean_float(donor.get("max_d"))
        early_active = bool(bool(early_cfg.get("enabled", False)) and donor_max_d is not None
                            and donor_max_d >= float(early_cfg.get("max_d_threshold", 0.20)))
        base_adv = float(self.cfg["cycle"]["u2_advance_mm"])
        new_adv = (base_adv * float(early_cfg.get("advance_scale", 0.5))
                   if early_active else base_adv)
        late_cfg = (self.cfg.get("cycle") or {}).get("late_stage") or {}
        late_active = False
        if bool(late_cfg.get("enabled", False)) and self.peak_rf2_kN > 0 and donor.get("rf2_kN") is not None:
            if 100.0 * float(donor["rf2_kN"]) / self.peak_rf2_kN < float(late_cfg.get("rf2_below_pct_of_peak", 50.0)):
                late_active = True
        tail_cfg = (self.cfg.get("cycle") or {}).get("rf_tail_extension") or {}
        tail_active = bool(
            bool(tail_cfg.get("enabled", False))
            and self.peak_rf2_kN > 0
            and donor.get("rf2_kN") is not None
            and float(donor["rf2_kN"]) <= SEVERANCE_RF2_FRACTION * self.peak_rf2_kN + 1e-15
        )
        new_hl = 1 if early_active else 0
        if tail_active and tail_cfg.get("u2_advance_mm") is not None:
            new_adv = float(tail_cfg["u2_advance_mm"])
            new_hl = 0
        pred_cfg_resume = (self.cfg.get("cycle") or {}).get("predictive_refinement") or {}
        if bool(pred_cfg_resume.get("enabled", False)) and not tail_active and not late_active:
            new_adv = resolve_attempt_adaptive_advance(
                self.cfg, self.history, new_adv, halving_level=0,
                late_active=bool(late_active), tail_active=bool(tail_active))
        old_status = self.status
        old_resume_epoch = int(self.resume_epoch)
        self.donor = donor
        self.accepted_cycles = int(target_cycle)
        self.current_cycle = int(target_cycle) + 1
        self.attempt_index = 1
        self.halving_level = new_hl
        self.coverage_enlarge_level = 0
        self.coverage_local_patch_level = 0
        self.coverage_local_patch = None
        self.coverage_wedge_remedy_level = 0
        self.current_advance_mm = new_adv
        self.late_stage_active = bool(late_active)
        self.tail_extension_active = bool(tail_active)
        self.rejected_streak_in_cycle = 0
        self.in_progress = None
        self.resume_epoch = old_resume_epoch + 1
        self.status = STATUS_RUNNING
        self.phase = "cycle_loop"
        self.termination_reason = None
        snapshot = {
            "schema": "AUTONOMOUS_DRIVER_CONFIG_SNAPSHOT_V1",
            "driver_version": DRIVER_VERSION, "mode": self.mode,
            "config_sha256": self.config_sha,
            "config": {k: v for k, v in self.cfg.items() if not k.startswith("_")},
        }
        atomic_write_text(self.config_snapshot_path, json.dumps(snapshot, indent=2, sort_keys=True) + "\n")
        self._save_checkpoint()
        self.logger.event(
            "explicit_checkpoint_resume_from_accepted_cycle",
            accepted_cycle=int(target_cycle), resume_from_cycle=int(target_cycle),
            next_cycle=self.current_cycle, attempt_id=f"cycle{self.current_cycle:02d}_att01_"
            f"h{self.halving_level}_r{self.resume_epoch}",
            donor_attempt_id=donor.get("attempt_id"), donor_u2_mm=donor.get("u2_mm"),
            donor_rf2_kN=donor.get("rf2_kN"), donor_max_d=donor_max_d,
            old_history_rows=old_row_count, kept_history_rows=len(prefix),
            removed_history_rows=old_row_count - len(prefix), backup_rel=backup_rel,
            old_status=old_status, new_advance_mm=new_adv, base_advance_mm=base_adv,
            early_intervention_active=early_active, halving_level=self.halving_level,
            late_stage_active=bool(late_active), tail_extension_active=bool(tail_active),
            peak_rf2_kN=self.peak_rf2_kN,
            new_target_u2_mm=float(donor["u2_mm"]) + new_adv,
            resume_epoch=self.resume_epoch,
        )

    # -- history & outputs
    def _append_history(self, row: Dict[str, Any]) -> None:
        self.history_seq += 1
        row = dict(row)
        row["seq"] = self.history_seq
        self.history.append(row)
        self._write_history_and_cost()

    def _row_csv(self, row: Dict[str, Any]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for k in CSV_COLUMNS:
            v = row.get(k)
            if isinstance(v, bool):
                v = "true" if v else "false"
            elif isinstance(v, (list, tuple)):
                v = ";".join(str(x) for x in v)
            elif v is None:
                v = ""
            out[k] = v
        return out

    def _write_history_and_cost(self) -> None:
        atomic_write_text(
            self.history_json_path,
            json.dumps({"schema": HISTORY_SCHEMA, "case_id": self.case_id, "rows": self.history},
                       indent=2, sort_keys=True) + "\n",
        )
        tmp_csv = self.history_csv_path.with_name(self.history_csv_path.name + ".tmp")
        with tmp_csv.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
            w.writeheader()
            for row in self.history:
                w.writerow(self._row_csv(row))
        os.replace(tmp_csv, self.history_csv_path)
        cost = self._build_cost_accounting()
        atomic_write_text(self.cost_json_path, json.dumps(cost, indent=2, sort_keys=True) + "\n")
        breakdown = self._build_cycle_cost_breakdown()
        atomic_write_text(
            self.cost_breakdown_json_path,
            json.dumps(breakdown, indent=2, sort_keys=True) + "\n",
        )
        tmp_cb = self.cost_breakdown_csv_path.with_name(self.cost_breakdown_csv_path.name + ".tmp")
        with tmp_cb.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=CYCLE_COST_COLUMNS)
            w.writeheader()
            for crow in breakdown["rows"]:
                out: Dict[str, Any] = {}
                for k in CYCLE_COST_COLUMNS:
                    v = crow.get(k)
                    if isinstance(v, bool):
                        v = "true" if v else "false"
                    elif v is None:
                        v = ""
                    out[k] = v
                w.writerow(out)
        os.replace(tmp_cb, self.cost_breakdown_csv_path)

    def _build_cycle_cost_breakdown(self) -> Dict[str, Any]:
        rows = list(self.history)
        crows: List[Dict[str, Any]] = []
        acc_solve = rej_solve = intr_solve = coarse_solve = 0.0
        acc_prep = rej_prep = intr_prep = coarse_prep = 0.0
        acc_post = rej_post = intr_post = coarse_post = 0.0
        total_cycle = total_rejected_cycle = 0.0
        total_incs = total_iters = total_cuts = 0
        total_monitoring = 0.0
        has_incs = has_iters = has_cuts = False
        for r in rows:
            sw = float(r.get("solver_wall_sec") or 0.0)
            pw = float(r.get("preprocessing_wall_sec") or 0.0)
            qw = float(r.get("postprocess_wall_sec") or 0.0)
            dw = float(r.get("driver_wall_sec") or 0.0)
            mon = float(r.get("monitoring_overhead_sec") or 0.0)
            total_monitoring += mon
            if dw <= 0.0 and (sw > 0.0 or pw > 0.0 or qw > 0.0):
                dw = sw + pw + qw
            status = r.get("status")
            is_coarse = (r.get("kind") == "COARSE_DONOR")
            total_cycle += dw
            is_accepted = bool(r.get("accepted") is True)
            if is_coarse:
                coarse_solve += sw; coarse_prep += pw; coarse_post += qw
            elif is_accepted:
                acc_solve += sw; acc_prep += pw; acc_post += qw
            elif status == INTERRUPTED_STATUS:
                intr_solve += sw; intr_prep += pw; intr_post += qw
            else:
                rej_solve += sw; rej_prep += pw; rej_post += qw
                total_rejected_cycle += dw
            incs = r.get("total_increments")
            iters = r.get("total_iterations")
            cuts = r.get("total_cutbacks")
            if incs is not None:
                total_incs += int(incs); has_incs = True
            if iters is not None:
                total_iters += int(iters); has_iters = True
            if cuts is not None:
                total_cuts += int(cuts); has_cuts = True
            crows.append({
                "seq": r.get("seq"),
                "kind": r.get("kind"),
                "cycle": r.get("cycle"),
                "attempt_index": r.get("attempt_index"),
                "attempt_id": r.get("attempt_id"),
                "halving_level": r.get("halving_level"),
                "status": status,
                "accepted": bool(r.get("accepted")),
                "elems": r.get("elems"),
                "increments": incs,
                "iterations": iters,
                "cutbacks": cuts,
                "preprocessing_sec": round(pw, 6),
                "abaqus_solve_sec": round(sw, 6),
                "postprocess_sec": round(qw, 6),
                "total_cycle_sec": round(dw, 6),
                "rf2_hold_end_jump_pct": r.get("rf2_hold_end_jump_pct"),
                "d_healing_count": r.get("d_healing_count"),
                "h_healing_count": r.get("h_healing_count"),
                "rejection_reason": r.get("rejection_reason") or "",
            })
        total_solve = acc_solve + rej_solve + intr_solve + coarse_solve
        total_prep = acc_prep + rej_prep + intr_prep + coarse_prep
        total_post = acc_post + rej_post + intr_post + coarse_post
        denom = total_cycle if total_cycle > 0.0 else None
        return {
            "schema": COST_BREAKDOWN_SCHEMA,
            "case_id": self.case_id,
            "mode": self.mode,
            "driver_version": DRIVER_VERSION,
            "rows": crows,
            "totals": {
                "attempt_rows": len(crows),
                "accepted_cycle_attempts_count": sum(1 for r in crows if r["kind"] != "COARSE_DONOR" and r["accepted"]),
                "rejected_attempts_count": sum(1 for r in crows if r["kind"] != "COARSE_DONOR" and r["status"] in REJECTED_STATUSES),
                "coarse_donor_solve_sec": round(coarse_solve, 3),
                "accepted_solve_sec": round(acc_solve, 3),
                "rejected_solve_sec": round(rej_solve, 3),
                "interrupted_solve_sec": round(intr_solve, 3),
                "total_solve_sec": round(total_solve, 3),
                "coarse_donor_preprocessing_sec": round(coarse_prep, 3),
                "accepted_preprocessing_sec": round(acc_prep, 3),
                "rejected_preprocessing_sec": round(rej_prep, 3),
                "interrupted_preprocessing_sec": round(intr_prep, 3),
                "total_preprocessing_sec": round(total_prep, 3),
                "total_postprocess_sec": round(total_post, 3),
                "total_rejected_cycle_sec": round(total_rejected_cycle, 3),
                "monitoring_overhead_sec_total": round(total_monitoring, 3),
                "total_solver_plus_monitoring_sec": round(total_solve + total_monitoring, 3),
                "total_cycle_sec": round(total_cycle, 3),
                "total_increments": total_incs if has_incs else None,
                "total_iterations": total_iters if has_iters else None,
                "total_cutbacks": total_cuts if has_cuts else None,
                "solve_share_pct": round(100.0 * total_solve / denom, 2) if denom else None,
                "preprocessing_share_pct": round(100.0 * total_prep / denom, 2) if denom else None,
                "rejected_share_pct": round(100.0 * total_rejected_cycle / denom, 2) if denom else None,
            },
        }

    def _build_cost_accounting(self) -> Dict[str, Any]:
        rows = list(self.history)
        cost_rows = []
        accepted_solver = rejected_solver = interrupted_solver = coarse_solver = 0.0
        total_driver = 0.0
        total_monitoring = 0.0
        for r in rows:
            sw = float(r.get("solver_wall_sec") or 0.0)
            dw = float(r.get("driver_wall_sec") or 0.0)
            mon = float(r.get("monitoring_overhead_sec") or 0.0)
            total_monitoring += mon
            total_driver += dw
            status = r.get("status")
            if r.get("kind") == "COARSE_DONOR":
                coarse_solver += sw
            elif r.get("accepted") is True:
                accepted_solver += sw
            elif status == INTERRUPTED_STATUS:
                interrupted_solver += sw
            else:
                rejected_solver += sw
            cost_rows.append({
                "seq": r.get("seq"), "kind": r.get("kind"),
                "cycle": r.get("cycle"), "attempt_index": r.get("attempt_index"),
                "attempt_id": r.get("attempt_id"), "label": r.get("label"),
                "status": status, "accepted": r.get("accepted"),
                "halving_level": r.get("halving_level"),
                "u2_target_mm": r.get("target_u2_mm"), "u2_end_mm": r.get("u2_end_mm"),
                "elems": r.get("elems"),
                "solver_wall_sec": round(sw, 6), "driver_wall_sec": round(dw, 6),
                "monitoring_overhead_sec": round(mon, 6),
                "pbs_walltime": r.get("pbs_walltime"),
            })
        total_solver = accepted_solver + rejected_solver + interrupted_solver + coarse_solver
        total_driver = round(total_driver, 6)
        return {
            "schema": COST_SCHEMA,
            "case_id": self.case_id, "mode": self.mode, "driver_version": DRIVER_VERSION,
            "rows": cost_rows,
            "totals": {
                "coarse_donor_count": sum(1 for r in rows if r.get("kind") == "COARSE_DONOR"),
                "accepted_cycle_attempts_count": sum(1 for r in rows if r.get("kind") != "COARSE_DONOR" and r.get("accepted") is True),
                "rejected_attempts_count": sum(1 for r in rows if r.get("kind") != "COARSE_DONOR" and r.get("status") in REJECTED_STATUSES),
                "rejected_gate_breach_count": sum(1 for r in rows if r.get("status") == REJECTED_GATE_BREACH),
                "rejected_nonconvergence_count": sum(1 for r in rows if r.get("status") == REJECTED_NONCONVERGENCE),
                "rejected_postprocess_failed_count": sum(1 for r in rows if r.get("status") == REJECTED_POSTPROCESS_FAILED),
                "interrupted_attempts_count": sum(1 for r in rows if r.get("status") == INTERRUPTED_STATUS),
                "coarse_donor_solver_wall_sec": round(coarse_solver, 3),
                "accepted_solver_wall_sec": round(accepted_solver, 3),
                "rejected_solver_wall_sec": round(rejected_solver, 3),
                "interrupted_solver_wall_sec": round(interrupted_solver, 3),
                "monitoring_overhead_sec_total": round(total_monitoring, 3),
                "total_solver_wall_sec_incl_rejected": round(total_solver, 3),
                "total_solver_plus_monitoring_sec": round(total_solver + total_monitoring, 3),
                "total_solver_wall_min_incl_rejected": round(total_solver / 60.0, 2),
                "total_solver_plus_monitoring_min": round((total_solver + total_monitoring) / 60.0, 2),
                "total_driver_wall_sec": total_driver,
                "total_driver_wall_min": round(total_driver / 60.0, 2),
            },
        }

    def _build_summary(self) -> Dict[str, Any]:
        last_acc = None
        for r in reversed(self.history):
            if r.get("status") in ACCEPTED_STATUSES and r.get("kind") != "COARSE_DONOR":
                last_acc = r
                break
        final_rf2 = None
        if self.donor is not None:
            final_rf2 = float(self.donor["rf2_kN"])
        pct = None
        if final_rf2 is not None and self.peak_rf2_kN > 0:
            pct = round(100.0 * final_rf2 / self.peak_rf2_kN, 4)
        summary = {
            "schema": SUMMARY_SCHEMA,
            "driver_version": DRIVER_VERSION,
            "upgrade_schema": self.cfg.get("upgrade_schema"),
            "upgrade_features": list(UPGRADE_FEATURES) if self.cfg.get("upgrade_schema") == DRIVER_UPGRADE_SCHEMA else [],
            "iteration_cap": self._iteration_cap(),
            "cycle_attempts_used": self._cycle_attempts_used(),
            "case_id": self.case_id,
            "mode": self.mode,
            "config_sha256": self.config_sha,
            "status": self.status,
            "termination_reason": self.termination_reason,
            "phase": self.phase,
            "accepted_cycles": self.accepted_cycles,
            "attempts_total_rows": len(self.history),
            "rejected_attempts_count": sum(1 for r in self.history if r.get("status") in REJECTED_STATUSES),
            "interrupted_attempts_count": sum(1 for r in self.history if r.get("status") == INTERRUPTED_STATUS),
            "peak_rf2_kN": round(self.complete_peak_rf2_kN, 9),
            "complete_peak_rf2_kN": round(self.complete_peak_rf2_kN, 9),
            "complete_peak_location": self.complete_peak_location,
            "endpoint_peak_rf2_kN": round(self.endpoint_peak_rf2_kN, 9),
            "endpoint_peak_attempt_id": self.endpoint_peak_attempt_id,
            "endpoint_peak_pct_of_complete_peak": round(100.0 * self.endpoint_peak_rf2_kN / self.complete_peak_rf2_kN, 4) if self.complete_peak_rf2_kN > 0 else None,
            "final_rf2_kN": None if final_rf2 is None else round(final_rf2, 9),
            "final_rf2_pct_of_peak": pct,
            "severance_achieved": self.status == STATUS_COMPLETED_SEVERANCE,
            "severance_threshold_kN": round(self.peak_rf2_kN * float(self.cfg["cycle"]["severance"]["rf2_fraction_of_peak"]), 9),
            "last_accepted_cycle": None if last_acc is None else last_acc.get("cycle"),
            "last_accepted_label": None if last_acc is None else last_acc.get("label"),
            "donor_attempt_id": None if self.donor is None else self.donor.get("attempt_id"),
            "donor_u2_mm": None if self.donor is None else self.donor.get("u2_mm"),
        }
        tail_cfg = (self.cfg.get("cycle") or {}).get("rf_tail_extension") or {}
        if bool(tail_cfg.get("enabled", False)):
            tf = float(tail_cfg["target_rf2_fraction_of_peak"])
            summary["rf_tail_extension_enabled"] = True
            summary["rf_tail_extension_active"] = bool(self.tail_extension_active)
            summary["rf_tail_extension_target_pct_of_peak"] = round(100.0 * tf, 6)
            summary["rf_tail_extension_threshold_kN"] = round(self.peak_rf2_kN * tf, 9)
            summary["canonical_severance_already_reached"] = any(
                bool(r.get("severance_reached")) for r in self.history if r.get("accepted") is True
            )
        return summary

    def _finalize(self) -> Dict[str, Any]:
        self._write_history_and_cost()
        summary = self._build_summary()
        atomic_write_text(self.summary_json_path, json.dumps(summary, indent=2, sort_keys=True) + "\n")
        files = {}
        for p in (self.config_snapshot_path, self.history_csv_path, self.history_json_path,
                  self.cost_json_path, self.summary_json_path, self.checkpoint_path, self.logger.path):
            if p.is_file():
                files[p.name] = {"bytes": p.stat().st_size, "sha256": sha256_upper_file(p)}
        manifest = {
            "schema": MANIFEST_SCHEMA,
            "driver_version": DRIVER_VERSION,
            "case_id": self.case_id, "mode": self.mode,
            "status": self.status,
            "files": files,
        }
        atomic_write_text(self.manifest_json_path, json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        return summary

    # -- row builder
    def _make_row(self, *, kind: str, cycle: int, attempt_index: int, attempt_id: str,
                  halving_level: int, advance_mm: Optional[float], target_u2_mm: Optional[float],
                  request: Dict[str, Any], result: Optional[Dict[str, Any]], decision: Optional[Dict[str, Any]],
                  driver_wall_sec: float, interrupted: bool = False, resume_epoch: int = 0) -> Dict[str, Any]:
        metrics = (result or {}).get("metrics") or {}
        state = (result or {}).get("state") or {}
        donor = request.get("donor_state") or {}
        accepted = None if interrupted else (bool(decision["accepted"]) if decision else None)
        status = INTERRUPTED_STATUS if interrupted else (decision["status"] if decision else "UNKNOWN")
        reasons = ["INTERRUPTED_BEFORE_COMMIT_FOUND_AT_RESUME"] if interrupted else (list(decision["reasons"]) if decision else [])
        solver_wall = 0.0 if interrupted else float((result or {}).get("solver_wall_sec") or 0.0)
        self.cumulative_solver_wall_sec += solver_wall
        tip_xy = metrics.get("tip_xy_mm")
        tip_x = metrics.get("tip_x_mm")
        tip_y = metrics.get("tip_y_mm")
        if (tip_x is None or tip_y is None) and isinstance(tip_xy, (list, tuple)) and len(tip_xy) >= 2:
            tip_x, tip_y = tip_xy[0], tip_xy[1]
        rf2_hold = metrics.get("rf2_hold_end_jump_pct")
        rf2_end = metrics.get("rf2_end_kN")
        if rf2_end is None:
            rf2_end = metrics.get("rf2_kN", state.get("rf2_kN"))
        if kind == "COARSE_DONOR":
            rf2_hold = None
        row = {
            "kind": kind, "cycle": cycle, "attempt_index": attempt_index, "attempt_id": attempt_id,
            "halving_level": halving_level,
            "coverage_enlarge_level": int(request.get("coverage_enlarge_level") or 0),
            "coverage_local_patch_level": int(request.get("coverage_local_patch_level") or 0),
            "coverage_rollback_policy": None,
            "label": metrics.get("label") or state.get("label") or attempt_id,
            "accepted": accepted, "status": status,
            "rejection_reason": ";".join(reasons) if reasons else "",
            "rejection_reasons": reasons,
            "parent_donor_attempt_id": donor.get("attempt_id") if donor else None,
            "retry_of_attempt_id": request.get("retry_of_attempt_id"),
            "donor_attempt_id": donor.get("attempt_id") if donor else None,
            "advance_mm": advance_mm, "target_u2_mm": metrics.get("u2_target_mm", target_u2_mm),
            "u2_start_mm": _round_or_none(metrics.get("u2_start_mm"), 8),
            "u2_end_mm": _round_or_none(metrics.get("u2_end_mm", metrics.get("u2_mm")), 8),
            "max_d_before": _round_or_none(metrics.get("max_d_before"), 6),
            "max_d_after_hold": _round_or_none(metrics.get("max_d_after_hold"), 6),
            "max_d_end": _round_or_none(metrics.get("max_d_end", metrics.get("max_d")), 6),
            "rf2_transfer_inc1_jump_pct": _round_or_none(metrics.get("rf2_transfer_inc1_jump_pct"), 4),
            "rf2_hold_end_jump_pct": _round_or_none(rf2_hold, 4),
            "e_el_hold_end_jump_pct": _round_or_none(metrics.get("e_el_hold_end_jump_pct"), 4),
            "e_fr_hold_end_jump_pct": _round_or_none(metrics.get("e_fr_hold_end_jump_pct"), 4),
            "d_healing_count": metrics.get("d_healing_count"),
            "h_healing_count": metrics.get("h_healing_count"),
            "d_healing_count_step1": metrics.get("d_healing_count_step1"),
            "d_healing_count_step2": metrics.get("d_healing_count_step2"),
            "h_healing_count_step1": metrics.get("h_healing_count_step1"),
            "h_healing_count_step2": metrics.get("h_healing_count_step2"),
            "min_dd": metrics.get("min_dd"), "min_dh": metrics.get("min_dh"),
            "min_dd_step": metrics.get("min_dd_step"),
            "min_dd_inc": metrics.get("min_dd_inc"),
            "min_dd_elem": metrics.get("min_dd_elem"),
            "min_dd_gp": metrics.get("min_dd_gp"),
            "min_dd_xy_mm": metrics.get("min_dd_xy_mm"),
            "min_dh_elem": metrics.get("min_dh_elem"),
            "min_dh_gp": metrics.get("min_dh_gp"),
            "min_dh_xy_mm": metrics.get("min_dh_xy_mm"),
            "rf2_end_kN": rf2_end,
            "e_el_end_kNmm": metrics.get("e_el_end_kNmm", metrics.get("e_elastic_kNmm")),
            "e_fr_end_kNmm": metrics.get("e_fr_end_kNmm", metrics.get("e_fracture_kNmm")),
            "snap_exception_applied": bool(request.get("_snap_exception_applied", False)),
            "snap_exception_reasons": list(request.get("_snap_exception_reasons", [])),
            "late_stage_active": bool(request.get("late_stage_active", False)),
            "elems": metrics.get("elems", state.get("elems")),
            "q4": metrics.get("q4", state.get("q4")),
            "t3": metrics.get("t3", state.get("t3")),
            "n_nodes": metrics.get("n_nodes", state.get("n_nodes")),
            "hanging_ties": metrics.get("hanging_ties", state.get("hanging_ties")),
            "nodes_d_ge_0p5": metrics.get("nodes_d_ge_0p5"),
            "damage_components": metrics.get("d_ge05_components") or metrics.get("damage_components"),
            "predictive_context": request.get("predictive_context"),
            "adaptive_advance": request.get("predictive_context", {}).get("adaptive_advance") if isinstance(request.get("predictive_context"), dict) else None,
            "stepping_decision": request.get("stepping_decision"),
            "tip_x_mm": tip_x, "tip_y_mm": tip_y,
            "tip_max_x_mm": (_clean_float(metrics.get("tip_max_x_xy_mm", [None])[0])
                             if isinstance(metrics.get("tip_max_x_xy_mm"), (list, tuple)) and len(metrics.get("tip_max_x_xy_mm")) >= 1
                             and _clean_float(metrics.get("tip_max_x_xy_mm")[0]) is not None
                             else tip_x),
            "tip_to_hole_rim_mm": metrics.get("tip_to_hole_rim_mm"),
            "holes_detected": metrics.get("holes_detected"),
            "holes_untouched": metrics.get("holes_untouched"),
            "holes_status_source": metrics.get("holes_status_source"),
            "sta_completed_successfully": metrics.get("sta_completed_successfully"),
            "exit_status": metrics.get("exit_status"),
            "solver_status": metrics.get("solver_status"),
            "failure_phase": metrics.get("failure_phase"),
            "failure_reason": metrics.get("failure_reason"),
            "peak_rf2_kN": None, "rf2_pct_of_peak": None, "severance_reached": False,
            "solver_wall_sec": round(solver_wall, 6),
            "driver_wall_sec": round(float(driver_wall_sec), 6),
            "cumulative_solver_wall_sec": round(self.cumulative_solver_wall_sec, 3),
            "preprocessing_wall_sec": round(float(metrics.get("preprocessing_wall_sec", (result or {}).get("preprocessing_wall_sec")) or 0.0), 6),
            "postprocess_wall_sec": round(float(metrics.get("postprocess_wall_sec", (result or {}).get("postprocess_wall_sec")) or 0.0), 6),
            "total_increments": metrics.get("total_increments"),
            "total_iterations": metrics.get("total_iterations"),
            "total_cutbacks": metrics.get("total_cutbacks"),
            "pbs_walltime": metrics.get("pbs_walltime"),
            "replay_record_index": metrics.get("replay_record_index"),
            "source_inp": metrics.get("source_inp"),
            "source_ev_dir": metrics.get("source_ev_dir"),
            "cutoff_step": metrics.get("cutoff_step"),
            "cutoff_inc": metrics.get("cutoff_inc"),
            "cutoff_t": _round_or_none(metrics.get("cutoff_t"), 6),
            "cutoff_rule": metrics.get("cutoff_rule"),
            "cutoff_max_d": _round_or_none(metrics.get("cutoff_max_d"), 6),
            "cutoff_trigger_value": metrics.get("cutoff_trigger_value"),
            "terminal_step": metrics.get("terminal_step"),
            "terminal_inc": metrics.get("terminal_inc"),
            "path_ahead_guard_passed": None,
            "path_ahead_mm": None,
            "interrupted": bool(interrupted),
            "resume_epoch": resume_epoch,
            "attempt_dir_rel": (result or {}).get("attempt_dir_rel"),
        }
        return row

    def _attach_solver_complete_peak(self, row: Dict[str, Any]) -> None:
        rel = row.get("attempt_dir_rel")
        found = None
        if rel:
            found = read_complete_rf_peak_from_rf_u_csv(self.run_dir / str(rel) / "rf_u_increments.csv")
        if found is None:
            rf2 = _clean_float(row.get("rf2_end_kN"))
            found = {
                "solver_peak_rf2_kN": rf2,
                "solver_peak_u2_mm": _clean_float(row.get("u2_end_mm")),
                "solver_peak_step": row.get("terminal_step"),
                "solver_peak_increment": row.get("terminal_inc"),
                "solver_peak_source": "endpoint_fallback_no_rf_u_csv",
            }
        for k, v in found.items():
            if v is not None:
                row[k] = v

    def _set_peak_fields(self, row: Dict[str, Any], accepted: bool) -> None:
        rf2 = _clean_float(row.get("rf2_end_kN"))
        solver_peak = _clean_float(row.get("solver_peak_rf2_kN"))
        if solver_peak is None:
            solver_peak = rf2
        if accepted and solver_peak is not None:
            if solver_peak > self.complete_peak_rf2_kN:
                self.complete_peak_rf2_kN = solver_peak
                self.complete_peak_location = {
                    "cycle": int(row.get("cycle") or 0),
                    "attempt_id": row.get("attempt_id"),
                    "step": row.get("solver_peak_step"),
                    "increment": row.get("solver_peak_increment"),
                    "u2_mm": _clean_float(row.get("solver_peak_u2_mm")) if _clean_float(row.get("solver_peak_u2_mm")) is not None else _clean_float(row.get("u2_end_mm")),
                }
            self.peak_rf2_kN = max(self.peak_rf2_kN, self.complete_peak_rf2_kN, solver_peak)
        if accepted and rf2 is not None:
            if rf2 > self.endpoint_peak_rf2_kN:
                self.endpoint_peak_rf2_kN = rf2
                self.endpoint_peak_attempt_id = row.get("attempt_id")
        self.peak_rf2_kN = max(self.peak_rf2_kN, self.complete_peak_rf2_kN)
        row["solver_peak_rf2_kN"] = None if solver_peak is None else round(solver_peak, 9)
        row["solver_peak_u2_mm"] = _round_or_none(row.get("solver_peak_u2_mm"), 8)
        row["solver_peak_step"] = row.get("solver_peak_step")
        row["solver_peak_increment"] = row.get("solver_peak_increment")
        row["solver_peak_source"] = row.get("solver_peak_source")
        row["complete_peak_rf2_kN"] = round(self.complete_peak_rf2_kN, 9)
        row["complete_peak_location"] = copy.deepcopy(self.complete_peak_location)
        row["endpoint_peak_rf2_kN"] = round(self.endpoint_peak_rf2_kN, 9)
        row["endpoint_peak_attempt_id"] = self.endpoint_peak_attempt_id
        row["peak_rf2_kN"] = round(self.complete_peak_rf2_kN, 9)
        if rf2 is not None and self.complete_peak_rf2_kN > 0:
            row["rf2_pct_of_peak"] = round(100.0 * rf2 / self.complete_peak_rf2_kN, 4)
            frac = float(self.cfg["cycle"]["severance"]["rf2_fraction_of_peak"])
            row["severance_reached"] = bool(accepted and (rf2 <= frac * self.complete_peak_rf2_kN + 1e-15))
        else:
            row["rf2_pct_of_peak"] = None
            row["severance_reached"] = False

    # -- core phases
    def _run_coarse_donor(self) -> None:
        self.phase = "coarse_donor"
        self.in_progress = {"attempt_id": "coarse_donor", "kind": "COARSE_DONOR"}
        self._save_checkpoint()
        self.logger.event("coarse_donor_start", case_id=self.case_id, mode=self.mode)
        t0 = self.clock.monotonic()
        result = self.backend.run_coarse_donor(self.cfg, self.run_dir)
        driver_wall = self.clock.monotonic() - t0
        metrics = result.get("metrics") or {}
        state = result.get("state") or {}
        solver_status = result.get("solver_status") or metrics.get("solver_status") or "SOLVED"
        solved = solver_status == "SOLVED"
        if not solved:
            failed_status = REJECTED_POSTPROCESS_FAILED if solver_status == "POSTPROCESS_FAILED" else REJECTED_NONCONVERGENCE
            detail = metrics.get("failure_reason") or solver_status
            if metrics.get("failure_phase"):
                detail = f"{metrics.get('failure_phase')}:{detail}"
            reason = ("POSTPROCESS_FAILURE:" if failed_status == REJECTED_POSTPROCESS_FAILED
                      else "COARSE_DONOR_SOLVE_FAILED:") + str(detail)
            row = self._make_row(
                kind="COARSE_DONOR", cycle=0, attempt_index=0, attempt_id="coarse_donor",
                halving_level=0, advance_mm=None, target_u2_mm=None,
                request={}, result=result,
                decision={"accepted": False, "status": failed_status, "reasons": [reason]},
                driver_wall_sec=driver_wall,
            )
            self._set_peak_fields(row, accepted=False)
            self._append_history(row)
            self.in_progress = None
            self.status = STATUS_FAILED_COARSE_DONOR
            self.termination_reason = reason
            self.logger.event("coarse_donor_failed", attempt_id="coarse_donor", reasons=row["rejection_reasons"])
            self._save_checkpoint()
            return
        donor_state = dict(state)
        self.donor = donor_state
        self.base_donor = dict(donor_state)
        self.peak_rf2_kN = float(donor_state["rf2_kN"])
        row = self._make_row(
            kind="COARSE_DONOR", cycle=0, attempt_index=0, attempt_id="coarse_donor",
            halving_level=0, advance_mm=None, target_u2_mm=float(donor_state["u2_mm"]),
            request={}, result=result,
            decision={"accepted": True, "status": ACCEPTED_STATUS, "reasons": []},
            driver_wall_sec=driver_wall,
        )
        # coarse donor row uses single-state fields (no hold/advance steps)
        row["u2_end_mm"] = _round_or_none(donor_state.get("u2_mm"), 8)
        row["rf2_end_kN"] = donor_state.get("rf2_kN")
        row["e_el_end_kNmm"] = donor_state.get("e_elastic_kNmm")
        row["e_fr_end_kNmm"] = donor_state.get("e_fracture_kNmm")
        row["max_d_end"] = _round_or_none(donor_state.get("max_d"), 6)
        row["elems"] = donor_state.get("elems", row.get("elems"))
        row["q4"] = donor_state.get("q4", row.get("q4"))
        row["t3"] = donor_state.get("t3", row.get("t3"))
        row["n_nodes"] = donor_state.get("n_nodes", row.get("n_nodes"))
        row["hanging_ties"] = donor_state.get("hanging_ties", row.get("hanging_ties"))
        row["cutoff_step"] = metrics.get("cutoff_step", row.get("cutoff_step"))
        row["cutoff_inc"] = metrics.get("cutoff_inc", row.get("cutoff_inc"))
        row["cutoff_t"] = _round_or_none(metrics.get("cutoff_t", row.get("cutoff_t")), 6)
        row["cutoff_rule"] = metrics.get("cutoff_rule", row.get("cutoff_rule"))
        row["cutoff_max_d"] = _round_or_none(metrics.get("cutoff_max_d"), 6)
        row["cutoff_trigger_value"] = metrics.get("cutoff_trigger_value")
        self._attach_solver_complete_peak(row)
        self._set_peak_fields(row, accepted=True)
        self._append_history(row)
        self.in_progress = None
        self.phase = "cycle_loop"
        self._save_checkpoint()
        self.logger.event(
            "coarse_donor_done", attempt_id="coarse_donor", u2_mm=donor_state["u2_mm"],
            rf2_kN=donor_state["rf2_kN"], max_d=donor_state["max_d"],
            elems=donor_state.get("elems"), cutoff_step=row.get("cutoff_step"),
            cutoff_inc=row.get("cutoff_inc"), cutoff_rule=row.get("cutoff_rule"),
        )

    def _wall_budget_exhausted(self) -> bool:
        budget = _clean_float(self.cfg["cycle"].get("wall_budget_sec"))
        if budget is None or budget <= 0:
            return False
        return (self.clock.monotonic() - self.driver_started_monotonic) >= budget

    def _iteration_cap(self) -> Optional[int]:
        cap = self.cfg["cycle"].get("iteration_cap")
        if cap is None:
            return None
        try:
            return int(cap)
        except (TypeError, ValueError):
            return None

    def _cycle_attempts_used(self) -> int:
        epoch = int(getattr(self, "resume_epoch", 0) or 0)
        return sum(
            1 for r in self.history
            if r.get("kind") == "CYCLE_ATTEMPT"
            and r.get("status") != INTERRUPTED_STATUS
            and int(r.get("resume_epoch") or 0) == epoch
        )

    def _run_cycle_attempt(self) -> str:
        """Execute one cycle attempt. Returns 'accepted', 'rejected', 'stopped', 'paused'."""
        c = self.current_cycle
        a = self.attempt_index
        h = self.halving_level
        cap = self._iteration_cap()
        used = self._cycle_attempts_used()
        if cap is not None and used >= cap:
            self.status = STATUS_STOPPED_ITERATION_CAP
            self.termination_reason = "ITERATION_CAP_REACHED_DETERMINISTIC_STOP"
            self.phase = "terminal"
            self._save_checkpoint()
            self.logger.event("stop_iteration_cap", cycle=c, iteration_cap=cap,
                              attempts_used=used, accepted_cycles=self.accepted_cycles)
            return "stopped"
        adv = float(self.current_advance_mm)
        suffix = "" if self.resume_epoch == 0 else f"_r{self.resume_epoch}"
        attempt_id = f"cycle{c:02d}_att{a:02d}_h{h}{suffix}"
        late_cfg = (self.cfg.get("cycle") or {}).get("late_stage") or {}
        predictive_cfg = (self.cfg.get("cycle") or {}).get("predictive_refinement") or {}
        adv_resolved = resolve_attempt_adaptive_advance(
            self.cfg, self.history, adv, halving_level=int(self.halving_level),
            late_active=bool(self.late_stage_active), tail_active=bool(self.tail_extension_active))
        if abs(float(adv_resolved) - adv) > 1e-15:
            adv = float(adv_resolved)
            self.current_advance_mm = adv
        v1_1_step = None
        v1_2_plan = None
        if _stop_and_accept_enabled(self.cfg):
            nom_adv = float(self.cfg["cycle"]["u2_advance_mm"])
            nom_inc = _clean_float((self.cfg.get("cycle") or {}).get("step2_max_u2_increment_mm"))
            v1_1_step = evaluate_v1_1_fine_stepping(
                self.cfg, self.history, self.donor,
                nominal_advance_mm=nom_adv, nominal_max_u2_inc_mm=nom_inc)
            if _large_advance_v1_2_enabled(self.cfg):
                v1_2_plan = evaluate_v1_2_large_advance(
                    self.cfg, self.history, self.donor, run_dir=self.run_dir,
                    nominal_advance_mm=nom_adv, nominal_max_u2_increment_mm=nom_inc)
                if int(h) == 0:
                    adv = float(v1_2_plan["advance_mm"])
                    self.current_advance_mm = adv
                else:
                    adv = min(adv, float(v1_2_plan["advance_mm"]))
            else:
                if int(h) == 0:
                    adv = float(v1_1_step["advance_mm"])
                    self.current_advance_mm = adv
                else:
                    adv = min(adv, float(v1_1_step["advance_mm"]))
        target = float(self.donor["u2_mm"]) + adv
        predictive_context = (build_predictive_context(self.cfg, self.history, self.donor, adv)
                              if bool(predictive_cfg.get("enabled", False)) else {"enabled": False})
        request = {
            "cycle": c, "attempt_index": a, "halving_level": h,
            "coverage_enlarge_level": int(self.coverage_enlarge_level),
            "coverage_local_patch_level": int(self.coverage_local_patch_level),
            "coverage_local_patch": self.coverage_local_patch,
            "predictive_context": predictive_context,
            "advance_mm": adv, "target_u2_mm": target,
            "attempt_id": attempt_id,
            "donor_state": dict(self.donor),
            "base_donor_state": dict(self.base_donor) if self.base_donor is not None else None,
            "resume_epoch": self.resume_epoch,
            "retry_of_attempt_id": None,
            "late_stage_active": bool(self.late_stage_active),
        }
        st_dec = (predictive_context.get("adaptive_advance") or {}).get("stepping_decision") or {}
        if st_dec:
            request["stepping_decision"] = st_dec
            request["step2_num_increments"] = int(st_dec.get("step2_num_increments"))
            request["step2_max_u2_increment_mm"] = float(st_dec.get("step2_max_u2_increment_mm"))
        if v1_1_step is not None:
            request["v1_1_fine_stepping"] = v1_1_step
            if v1_1_step.get("max_u2_increment_mm") is not None:
                request["step2_max_u2_increment_mm"] = float(v1_1_step["max_u2_increment_mm"])
        if v1_2_plan is not None:
            request["v1_2_large_advance"] = v1_2_plan
        v1_3_info = None
        if _v1_3_locality_enabled(self.cfg):
            v1_3_info = compute_v1_3_active_secondary_and_direction(
                self.cfg, self.history, self.donor, cycle=int(c))
            request["v1_3_active_secondary_hotspots"] = list(v1_3_info.get("active_secondary_hotspots") or [])
            request["v1_3_tip_direction_xy"] = v1_3_info.get("tip_direction_xy")
            request["v1_3_growth_evidence"] = dict(v1_3_info.get("growth_evidence") or {})
            self.logger.event(
                "v1_3_locality_selection", attempt_id=attempt_id, cycle=c,
                active_secondary_hotspots=request["v1_3_active_secondary_hotspots"],
                tip_direction_xy=request["v1_3_tip_direction_xy"],
                growth_evidence=request["v1_3_growth_evidence"],
                locality_cfg=_v1_3_locality_cfg(self.cfg))
        cg_req = self.cfg.get("coverage_guard") or (self.cfg.get("cycle") or {}).get("coverage_guard") or {}
        wr_req = cg_req.get("wedge_widen_remedy") or {}
        request["coverage_wedge_remedy"] = None
        if bool(wr_req.get("enabled", False)) and int(self.coverage_wedge_remedy_level) > 0:
            lv_match = next((dict(x) for x in (wr_req.get("levels") or [])
                             if int(x.get("remedy_level", -1)) == int(self.coverage_wedge_remedy_level)), None)
            if lv_match is not None:
                lv_match.setdefault("policy", str(wr_req.get("policy", "")))
                request["coverage_wedge_remedy"] = lv_match
        if self.late_stage_active and late_cfg.get("enabled", False):
            request["step2_settle_frac"] = float(late_cfg.get("step2_settle_frac",
                                                              (self.cfg.get("cycle") or {}).get("step2_settle_frac", 0.0)))
            request["step2_num_increments"] = int(late_cfg.get("step2_num_increments",
                                                                (self.cfg.get("cycle") or {}).get("step2_num_increments", 1)))
        tail_cfg = (self.cfg.get("cycle") or {}).get("rf_tail_extension") or {}
        if self.tail_extension_active and bool(tail_cfg.get("enabled", False)):
            if tail_cfg.get("step2_settle_frac") is not None:
                request["step2_settle_frac"] = float(tail_cfg["step2_settle_frac"])
            if tail_cfg.get("step2_num_increments") is not None:
                request["step2_num_increments"] = int(tail_cfg["step2_num_increments"])
        if self.history:
            # lineage: link to previous rejected attempt in same cycle if any
            for r in reversed(self.history):
                if r.get("kind") == "COARSE_DONOR":
                    break
                if r.get("cycle") == c and r.get("status") in (
                        REJECTED_GATE_BREACH, REJECTED_NONCONVERGENCE,
                        REJECTED_POSTPROCESS_FAILED, REJECTED_COVERAGE_GUARD,
                        INTERRUPTED_STATUS):
                    request["retry_of_attempt_id"] = r.get("attempt_id")
                    break
                if r.get("cycle") == c and r.get("status") in ACCEPTED_STATUSES:
                    break
        self.logger.event(
            "predictive_refinement_selection", attempt_id=attempt_id, cycle=c, attempt_index=a,
            enabled=bool(predictive_context.get("enabled", False)),
            predicted_extension_mm=predictive_context.get("predicted_extension_mm"),
            direction_uncertain=predictive_context.get("direction_uncertain"),
            capsules=predictive_context.get("capsules") or [],
            retry_region=predictive_context.get("retry_region"),
            adaptive_advance=predictive_context.get("adaptive_advance"),
            proposed_advance_mm=adv,
        )
        if v1_2_plan is not None:
            self.logger.event(
                "v1_2_large_advance_selection", attempt_id=attempt_id, cycle=c,
                attempt_index=a, halving_level=h, advance_mm=adv, target_u2_mm=target,
                plan=v1_2_plan,
                fine_solver_max_u2_increment_mm=request.get("step2_max_u2_increment_mm"),
                solver_max_increment_unchanged_nominal=True)
        self.in_progress = {
            "attempt_id": attempt_id, "kind": "CYCLE_ATTEMPT",
            "cycle": c, "attempt_index": a, "halving_level": h,
            "coverage_enlarge_level": int(self.coverage_enlarge_level),
            "coverage_local_patch_level": int(self.coverage_local_patch_level),
            "coverage_local_patch": self.coverage_local_patch,
            "advance_mm": adv, "target_u2_mm": target,
            "donor_attempt_id": self.donor.get("attempt_id"),
            "retry_of_attempt_id": request["retry_of_attempt_id"],
            "resume_epoch": self.resume_epoch,
            "started_utc": self.clock.utc_now(),
        }
        self._save_checkpoint()
        self.logger.event(
            "cycle_attempt_start", attempt_id=attempt_id, cycle=c, attempt_index=a,
            halving_level=h, coverage_enlarge_level=int(self.coverage_enlarge_level),
            advance_mm=adv, target_u2_mm=target,
            donor_attempt_id=self.donor.get("attempt_id"),
            retry_of_attempt_id=request["retry_of_attempt_id"], resume_epoch=self.resume_epoch,
        )
        t0 = self.clock.monotonic()
        result = self.backend.run_cycle_attempt(self.cfg, self.run_dir, request)
        driver_wall = self.clock.monotonic() - t0
        metrics = result.get("metrics") or {}
        decision = evaluate_gate(self.cfg, metrics, self.donor,
                                 allow_missing_hole_evidence=(self.mode == "replay"))
        pguard = evaluate_path_ahead_guard(self.cfg, metrics, self.donor)
        if decision["accepted"] and not pguard["passed"]:
            decision = {"accepted": False, "status": REJECTED_GATE_BREACH,
                        "reasons": list(pguard["reasons"])}
        cguard = evaluate_coverage_guard(self.cfg, metrics)
        if cguard["enabled"] and not cguard["passed"]:
            decision = {"accepted": False, "status": REJECTED_COVERAGE_GUARD,
                        "reasons": list(cguard["reasons"])}
        snap = evaluate_snap_exception(self.cfg, metrics, self.donor,
                                       float(self.peak_rf2_kN), decision["reasons"])
        snap_applied = False
        if snap["enabled"]:
            self.logger.event(
                "snap_exception_evaluated", attempt_id=attempt_id,
                eligible=snap["eligible"], criteria=snap["criteria"], reasons=snap["reasons"],
            )
        if (not decision["accepted"] and decision["status"] == REJECTED_GATE_BREACH
                and snap.get("eligible")):
            snap_applied = True
            request["_snap_exception_applied"] = True
            request["_snap_exception_reasons"] = list(decision["reasons"])
            request["_snap_exception_criteria"] = snap["criteria"]
            self.logger.event(
                "snap_exception_applied", attempt_id=attempt_id, cycle=c,
                original_reasons=list(decision["reasons"]), criteria=snap["criteria"],
            )
            decision = {"accepted": True, "status": "ACCEPTED_SNAP_EXCEPTION", "reasons": []}
        doc_snap_applied = False
        doc_snap = evaluate_documented_snap_accept(
            self.cfg, metrics, self.donor or {}, float(self.peak_rf2_kN),
            decision["reasons"], history=self.history, cycle=c, halving_level=h,
            coverage_enlarge_level=int(self.coverage_enlarge_level),
            coverage_guard_passed=bool(cguard.get("passed", False)),
            coverage_guard_enabled=bool(cguard.get("enabled", False)),
        )
        if doc_snap["enabled"]:
            self.logger.event(
                "documented_snap_accept_evaluated", attempt_id=attempt_id,
                eligible=doc_snap["eligible"], criteria=doc_snap["criteria"],
                reasons=doc_snap["reasons"],
            )
        if (not decision["accepted"] and decision["status"] == REJECTED_GATE_BREACH
                and doc_snap.get("eligible")):
            doc_snap_applied = True
            ocrit = doc_snap["criteria"]
            request["_snap_exception_applied"] = True
            request["_snap_exception_reasons"] = list(decision["reasons"])
            request["_snap_exception_criteria"] = ocrit
            request["_documented_snap_accept"] = True
            self.logger.event(
                "documented_snap_accept_applied", attempt_id=attempt_id, cycle=c,
                criteria=ocrit,
            )
            decision = {"accepted": True, "status": "ACCEPTED_DOCUMENTED_SNAP", "reasons": []}
        self.logger.event(
            "path_ahead_guard", attempt_id=attempt_id, enabled=pguard["enabled"],
            passed=pguard["passed"], tip_ahead_mm=pguard["tip_ahead_mm"],
            reasons=pguard["reasons"],
        )
        if cguard["enabled"]:
            self.logger.event(
                "coverage_guard", attempt_id=attempt_id, cycle=c,
                passed=cguard["passed"], reasons=cguard["reasons"],
                metrics=cguard.get("metrics"),
            )
        self.logger.event(
            "cycle_attempt_solver_done", attempt_id=attempt_id,
            solver_status=result.get("solver_status") or metrics.get("solver_status"),
            solver_wall_sec=result.get("solver_wall_sec"),
            exit_status=metrics.get("exit_status"),
        )
        self.logger.event(
            "cycle_attempt_metrics", attempt_id=attempt_id,
            rf2_hold_end_jump_pct=metrics.get("rf2_hold_end_jump_pct"),
            e_el_hold_end_jump_pct=metrics.get("e_el_hold_end_jump_pct"),
            e_fr_hold_end_jump_pct=metrics.get("e_fr_hold_end_jump_pct"),
            d_healing_count=metrics.get("d_healing_count"),
            h_healing_count=metrics.get("h_healing_count"),
            d_healing_count_step1=metrics.get("d_healing_count_step1"),
            d_healing_count_step2=metrics.get("d_healing_count_step2"),
            h_healing_count_step1=metrics.get("h_healing_count_step1"),
            h_healing_count_step2=metrics.get("h_healing_count_step2"),
            min_dd=metrics.get("min_dd"),
            min_dd_step=metrics.get("min_dd_step"),
            min_dd_inc=metrics.get("min_dd_inc"),
            min_dd_elem=metrics.get("min_dd_elem"),
            min_dd_gp=metrics.get("min_dd_gp"),
            min_dd_xy_mm=metrics.get("min_dd_xy_mm"),
            rf2_end_kN=metrics.get("rf2_end_kN"),
            max_d_end=metrics.get("max_d_end"),
            elems=metrics.get("elems", (result.get("state") or {}).get("elems")),
            holes_untouched=metrics.get("holes_untouched"),
            nodes_d_ge_0p5=metrics.get("nodes_d_ge_0p5"),
        )
        row = self._make_row(
            kind="CYCLE_ATTEMPT", cycle=c, attempt_index=a, attempt_id=attempt_id,
            halving_level=h, advance_mm=adv, target_u2_mm=target,
            request=request, result=result, decision=decision,
            driver_wall_sec=driver_wall, resume_epoch=self.resume_epoch,
        )
        _mon_val = metrics.get("monitoring_overhead_sec")
        if _mon_val is None:
            _mon_val = result.get("monitoring_overhead_sec")
        row["monitoring_overhead_sec"] = float(_mon_val or 0.0)
        if metrics.get("probe_count") is not None:
            row["monitoring_probe_count"] = int(metrics.get("probe_count") or 0)
        self._attach_solver_complete_peak(row)
        if pguard["enabled"]:
            row["path_ahead_guard_passed"] = bool(pguard["passed"])
            row["path_ahead_mm"] = pguard["tip_ahead_mm"]
            if pguard.get("attempt_primary_tip_x_mm") is not None:
                row["primary_tip_x_mm"] = pguard.get("attempt_primary_tip_x_mm")
                row["primary_tip_y_mm"] = pguard.get("attempt_primary_tip_y_mm")
                row["primary_tip_definition"] = pguard.get("tip_definition")
                row["secondary_damage_component_count"] = int(pguard.get("attempt_secondary_component_count") or 0)
        if cguard["enabled"]:
            row["coverage_guard_passed"] = bool(cguard["passed"])
            row["coverage_guard_reasons"] = list(cguard["reasons"])
            row["coverage_guard"] = cguard.get("metrics")
        stop_accept_applied = bool(
            decision["accepted"]
            and (result.get("stop_and_accept_triggered") or metrics.get("stop_and_accept_triggered"))
            and not snap_applied
            and not doc_snap_applied
        )
        if stop_accept_applied:
            row["status"] = ACCEPTED_STOP_AND_ACCEPT
            decision["status"] = ACCEPTED_STOP_AND_ACCEPT
        if result.get("stop_and_accept_triggered") or metrics.get("stop_and_accept_triggered"):
            row["stop_and_accept_triggered"] = True
            row["stop_and_accept_reasons"] = list(
                metrics.get("stop_and_accept_reasons")
                or (result.get("stop_and_accept_eval") or {}).get("reasons") or []
            )
            row["stop_step"] = metrics.get("stop_step", metrics.get("terminal_step"))
            row["stop_inc"] = metrics.get("stop_inc", metrics.get("terminal_inc"))
            d_u2_base = _clean_float((self.donor or {}).get("u2_mm"))
            e_u2_end = _clean_float(row.get("u2_end_mm"))
            row["advance_actual_mm"] = (
                round(e_u2_end - d_u2_base, 8)
                if d_u2_base is not None and e_u2_end is not None else None
            )
        if v1_1_step is not None:
            row["fine_stepping_active"] = bool(v1_1_step.get("fine_active", False))
            row["fine_stepping_triggers"] = list(v1_1_step.get("triggers") or [])
        if v1_2_plan is not None:
            row["v1_2_large_advance_plan"] = v1_2_plan
            row["old_nominal_cap_mm"] = float(v1_2_plan.get("old_nominal_cap_mm"))
            row["safety_ceiling_mm"] = float(v1_2_plan.get("safety_ceiling_mm"))
            if decision["accepted"]:
                if stop_accept_applied:
                    row["cycle_cap_reason"] = "TRIGGER_GOVERNED_STOP_AND_ACCEPT"
                else:
                    e_u2_cap = _clean_float(row.get("u2_end_mm"))
                    cap_tol = max(1.0e-9, 0.001 * float(row.get("advance_mm") or 0.0))
                    if e_u2_cap is not None and e_u2_cap >= target - cap_tol:
                        row["cycle_cap_reason"] = "CAP_GOVERNED"
                        row["cap_governed"] = True
        if snap_applied:
            row["status"] = "ACCEPTED_SNAP_EXCEPTION"
            row["snap_exception_applied"] = True
            row["snap_exception_reasons"] = list(request.get("_snap_exception_reasons", []))
        if doc_snap_applied:
            row["status"] = "ACCEPTED_DOCUMENTED_SNAP"
            row["snap_exception_applied"] = True
            row["snap_exception_reasons"] = list(request.get("_snap_exception_reasons", []))
            row["documented_snap_accept"] = True
            row["documented_snap_criteria"] = request.get("_snap_exception_criteria")
        self.in_progress = None
        if decision["accepted"]:
            new_state = result.get("state")
            if not new_state:
                raise RuntimeError("Backend accepted attempt but returned no next donor state")
            prev_donor_tip_xy = (
                [_clean_float(self.donor.get("tip_x_mm")), _clean_float(self.donor.get("tip_y_mm"))]
                if self.donor and self.donor.get("tip_x_mm") is not None and self.donor.get("tip_y_mm") is not None
                else None
            )
            self._set_peak_fields(row, accepted=True)
            self.donor = dict(new_state)
            if pguard.get("attempt_primary_tip_x_mm") is not None:
                self.donor["tip_x_mm"] = float(pguard["attempt_primary_tip_x_mm"])
                if pguard.get("attempt_primary_tip_y_mm") is not None:
                    self.donor["tip_y_mm"] = float(pguard["attempt_primary_tip_y_mm"])
                self.donor["tip_max_x_mm"] = float(pguard["attempt_primary_tip_x_mm"])
            self.accepted_cycles += 1
            self.coverage_enlarge_level = 0
            self.coverage_local_patch_level = 0
            self.coverage_local_patch = None
            self.coverage_wedge_remedy_level = 0
            sa_cfg = _stop_and_accept_cfg(self.cfg)
            if stop_accept_applied and bool(sa_cfg.get("pre_patch_from_stop_front", True)):
                ev_sa = result.get("stop_and_accept_eval") or {}
                seed_coords = list(ev_sa.get("front_xy_mm") or []) + list(ev_sa.get("outside_xy_mm") or [])
                cur_tip_xy = (
                    [_clean_float(self.donor.get("tip_x_mm")), _clean_float(self.donor.get("tip_y_mm"))]
                    if self.donor.get("tip_x_mm") is not None and self.donor.get("tip_y_mm") is not None
                    else None
                )
                pre = build_v1_1_shifted_prepatch_spec(
                    self.cfg, seed_coords, tip_xy_mm=cur_tip_xy, prev_tip_xy_mm=prev_donor_tip_xy,
                    patch_level=1, shift_l0_mult=float(sa_cfg.get("pre_patch_shift_l0_mult", 1.0)))
                if pre is not None:
                    self.coverage_local_patch = pre
                    self.coverage_local_patch_level = 1
                    row["v1_1_next_prepatch_centers"] = int(pre.get("centers_count") or 0)
            self._append_history(row)
            self._save_checkpoint()
            self.logger.event(
                "gate_decision", attempt_id=attempt_id, accepted=True, status=decision["status"],
                reasons=[], peak_rf2_kN=row["peak_rf2_kN"], rf2_pct_of_peak=row["rf2_pct_of_peak"],
                severance_reached=row["severance_reached"], elems=row["elems"],
            )
            self.logger.event("attempt_accepted", attempt_id=attempt_id, cycle=c, attempt_index=a,
                              accepted_cycles=self.accepted_cycles)
            peak_stop_cfg = (self.cfg.get("cycle") or {}).get("peak_diagnostic_stop") or {}
            if bool(peak_stop_cfg.get("enabled", False)) and self.peak_rf2_kN > 0:
                pfrac = float(peak_stop_cfg.get("rf2_fraction_of_peak", 0.80))
                u2lim = _clean_float(peak_stop_cfg.get("u2_limit_mm"))
                rf2_end_val = _clean_float(row.get("rf2_end_kN"))
                u2_end_val = _clean_float(row.get("u2_end_mm"))
                stop_hits = []
                if rf2_end_val is not None and rf2_end_val <= pfrac * self.peak_rf2_kN + 1e-15:
                    stop_hits.append(f"RF2_LE_{100.0 * pfrac:g}PCT_PEAK")
                if u2lim is not None and u2_end_val is not None and u2_end_val >= float(u2lim) - 1e-15:
                    stop_hits.append(f"U2_GE_{u2lim:g}MM")
                if stop_hits:
                    self.status = STATUS_STOPPED_PEAK_DIAGNOSTIC
                    self.termination_reason = "PEAK_DIAGNOSTIC_STOP_" + "_".join(stop_hits)
                    self.phase = "terminal"
                    self._save_checkpoint()
                    self.logger.event(
                        "stop_peak_diagnostic", attempt_id=attempt_id, cycle=c,
                        reasons=stop_hits, rf2_end_kN=rf2_end_val, u2_end_mm=u2_end_val,
                        peak_rf2_kN=self.peak_rf2_kN, rf2_pct_of_peak=row.get("rf2_pct_of_peak"),
                        rf2_fraction_of_peak=pfrac, u2_limit_mm=u2lim, checkpoint_preserved=True,
                    )
                    return "stopped"
            if row["severance_reached"]:
                tail_cfg = (self.cfg.get("cycle") or {}).get("rf_tail_extension") or {}
                if bool(tail_cfg.get("enabled", False)):
                    self.tail_extension_active = True
                    tail_frac = float(tail_cfg["target_rf2_fraction_of_peak"])
                    rf2_end_val = _clean_float(row.get("rf2_end_kN"))
                    tail_reached = bool(
                        rf2_end_val is not None
                        and self.peak_rf2_kN > 0
                        and rf2_end_val <= tail_frac * self.peak_rf2_kN + 1e-15
                    )
                    if tail_reached:
                        self.status = STATUS_COMPLETED_SEVERANCE
                        self.termination_reason = "RF2_TERMINAL_LE_TAIL_EXTENSION_TARGET"
                        self.phase = "terminal"
                        self._save_checkpoint()
                        self.logger.event(
                            "tail_extension_target_reached", attempt_id=attempt_id, cycle=c,
                            rf2_end_kN=row["rf2_end_kN"], peak_rf2_kN=row["peak_rf2_kN"],
                            rf2_pct_of_peak=row["rf2_pct_of_peak"],
                            target_pct_of_peak=round(100.0 * tail_frac, 6),
                            threshold_kN=round(self.peak_rf2_kN * tail_frac, 9),
                        )
                        return "stopped"
                    self.logger.event(
                        "tail_extension_continued", attempt_id=attempt_id, cycle=c,
                        rf2_end_kN=row["rf2_end_kN"], peak_rf2_kN=row["peak_rf2_kN"],
                        rf2_pct_of_peak=row["rf2_pct_of_peak"],
                        target_pct_of_peak=round(100.0 * tail_frac, 6),
                        threshold_kN=round(self.peak_rf2_kN * tail_frac, 9),
                    )
                else:
                    self.status = STATUS_COMPLETED_SEVERANCE
                    self.termination_reason = "RF2_TERMINAL_LE_SEVERANCE_FRACTION_OF_PEAK"
                    self.phase = "terminal"
                    self._save_checkpoint()
                    self.logger.event(
                        "severance_reached", attempt_id=attempt_id, cycle=c,
                        rf2_end_kN=row["rf2_end_kN"], peak_rf2_kN=row["peak_rf2_kN"],
                        rf2_pct_of_peak=row["rf2_pct_of_peak"],
                        threshold_kN=round(self.peak_rf2_kN * float(self.cfg["cycle"]["severance"]["rf2_fraction_of_peak"]), 9),
                    )
                    return "stopped"
            if self.accepted_cycles >= int(self.cfg["cycle"]["max_cycles"]):
                self.status = STATUS_STOPPED_MAX_CYCLES
                self.termination_reason = "ACCEPTED_CYCLES_REACHED_MAX_CYCLES"
                self.phase = "terminal"
                self._save_checkpoint()
                self.logger.event("stop_max_cycles", attempt_id=attempt_id, accepted_cycles=self.accepted_cycles)
                return "stopped"
            # advance to next cycle (late-stage rule below RF2 threshold)
            self.current_cycle = c + 1
            self.attempt_index = 1
            self.halving_level = 0
            self.coverage_enlarge_level = 0
            if not (stop_accept_applied and self.coverage_local_patch is not None):
                self.coverage_local_patch_level = 0
                self.coverage_local_patch = None
            self.coverage_wedge_remedy_level = 0
            late_cfg = (self.cfg.get("cycle") or {}).get("late_stage") or {}
            late_active = False
            if late_cfg.get("enabled", False) and self.peak_rf2_kN > 0:
                pct_peak = 100.0 * float(self.donor["rf2_kN"]) / self.peak_rf2_kN
                if pct_peak < float(late_cfg.get("rf2_below_pct_of_peak", 50.0)):
                    late_active = True
            early_cfg = (self.cfg.get("cycle") or {}).get("early_intervention") or {}
            early_active = False
            donor_max_d = _clean_float((self.donor or {}).get("max_d"))
            if (bool(early_cfg.get("enabled", False)) and donor_max_d is not None
                    and donor_max_d >= float(early_cfg.get("max_d_threshold", 0.20))):
                early_active = True
            self.late_stage_active = bool(late_active)
            tail_cfg = (self.cfg.get("cycle") or {}).get("rf_tail_extension") or {}
            if self.tail_extension_active and bool(tail_cfg.get("enabled", False)) and tail_cfg.get("u2_advance_mm") is not None:
                self.current_advance_mm = float(tail_cfg["u2_advance_mm"])
            elif late_active:
                self.current_advance_mm = float(late_cfg["u2_advance_mm"])
            elif early_active:
                self.current_advance_mm = float(self.cfg["cycle"]["u2_advance_mm"]) * float(
                    early_cfg.get("advance_scale", 0.5))
            else:
                self.current_advance_mm = float(self.cfg["cycle"]["u2_advance_mm"])
            predictive_cfg = (self.cfg.get("cycle") or {}).get("predictive_refinement") or {}
            if bool(predictive_cfg.get("enabled", False)) and not self.tail_extension_active and not late_active:
                advsel = adaptive_advance_selection(self.cfg, self.history)
                self.current_advance_mm = float(advsel["advance_mm"])
                self.logger.event(
                    "predictive_adaptive_advance_selection", attempt_id=attempt_id, cycle=c,
                    selected_advance_mm=advsel["advance_mm"],
                    nominal_advance_mm=advsel["nominal_advance_mm"],
                    factor=advsel["factor"], bounds_mm=advsel["bounds_mm"],
                    predicted_extension_at_nominal_mm=advsel["predicted_extension_at_nominal_mm"],
                    predicted_extension_at_selected_advance_mm=advsel["predicted_extension_at_selected_advance_mm"],
                    low_growth_streak=advsel["low_growth_streak"], events=advsel["events"],
                )
            self.rejected_streak_in_cycle = 0
            self._save_checkpoint()
            if early_cfg.get("enabled", False):
                self.logger.event(
                    "early_intervention_selection", attempt_id=attempt_id, cycle=c,
                    donor_max_d=donor_max_d, max_d_threshold=float(early_cfg.get("max_d_threshold", 0.20)),
                    early_intervention_active=bool(early_active),
                    next_advance_mm=self.current_advance_mm,
                    advance_scale=float(early_cfg.get("advance_scale", 0.5)),
                )
            if late_cfg.get("enabled", False):
                self.logger.event(
                    "late_stage_selection", attempt_id=attempt_id, cycle=c,
                    donor_rf2_kN=self.donor.get("rf2_kN"), peak_rf2_kN=self.peak_rf2_kN,
                    donor_rf2_pct_peak=round(100.0 * float(self.donor["rf2_kN"]) / self.peak_rf2_kN, 4) if self.peak_rf2_kN > 0 else None,
                    late_stage_active=self.late_stage_active,
                    next_advance_mm=self.current_advance_mm,
                    next_step2_settle_frac=(late_cfg.get("step2_settle_frac") if late_active else None),
                    next_step2_num_increments=(late_cfg.get("step2_num_increments") if late_active else None),
                )
            return "accepted"
        # rejected -> rollback path
        self._set_peak_fields(row, accepted=False)
        if is_deterministic_preprocessing_failure(metrics):
            row["coverage_rollback_policy"] = "structured_preprocessing_failure_stop"
        elif decision["status"] == REJECTED_COVERAGE_GUARD:
            row["coverage_rollback_policy"] = coverage_rollback_policy_for_reasons(
                self.cfg, decision["reasons"], coverage_enlarge_level=int(self.coverage_enlarge_level),
                coverage_local_patch_level=int(self.coverage_local_patch_level))
        self._append_history(row)
        self.rejected_streak_in_cycle += 1
        self.logger.event(
            "gate_decision", attempt_id=attempt_id, accepted=False, status=decision["status"],
            reasons=decision["reasons"], rf2_hold_end_jump_pct=row["rf2_hold_end_jump_pct"],
            d_healing_count=row["d_healing_count"], h_healing_count=row["h_healing_count"],
        )
        self.logger.event("attempt_rejected", attempt_id=attempt_id, cycle=c, attempt_index=a,
                          status=decision["status"], reasons=decision["reasons"])
        if is_deterministic_preprocessing_failure(metrics):
            self.status = STATUS_FAILED_PREPROCESSING
            self.termination_reason = f"PREPROCESSING_FAILED_PRESERVE_FOR_REVIEW:{metrics.get('failure_reason')}"
            self.phase = "terminal"
            self._save_checkpoint()
            self.logger.event(
                "stop_preprocessing_failure_preserve_for_review", attempt_id=attempt_id, cycle=c,
                failure_phase=metrics.get("failure_phase"), failure_reason=metrics.get("failure_reason"),
                solver_status=metrics.get("solver_status"), advance_mm_unchanged=adv,
                halving_level=self.halving_level, donor_attempt_id=self.donor.get("attempt_id"),
            )
            return "stopped"
        if decision["status"] == REJECTED_COVERAGE_GUARD:
            cg_cfg = self.cfg.get("coverage_guard") or (self.cfg.get("cycle") or {}).get("coverage_guard") or {}
            lp_cfg = cg_cfg.get("local_patch") or {}
            max_cov = int(cg_cfg.get("max_coverage_halvings", 8))
            policy = coverage_rollback_policy_for_reasons(
                self.cfg, decision["reasons"], coverage_enlarge_level=int(self.coverage_enlarge_level),
                coverage_local_patch_level=int(self.coverage_local_patch_level))
            wr_cfg = cg_cfg.get("wedge_widen_remedy") or {}
            wr_levels = sorted((dict(x) for x in (wr_cfg.get("levels") or [])),
                               key=lambda x: int(x.get("remedy_level", 0))) if bool(wr_cfg.get("enabled", False)) else []
            cur_wr = int(self.coverage_wedge_remedy_level)
            next_wr = next((lv for lv in wr_levels if int(lv.get("remedy_level", 0)) > cur_wr), None)
            if policy == COVERAGE_ROLLBACK_LOCAL_PATCH:
                prior_patch = int(self.coverage_local_patch_level)
                new_patch = prior_patch + 1
                raw = cguard.get("metrics") or {}
                spec = build_coverage_local_patch_spec(self.cfg, raw, patch_level=new_patch)
                if spec is None:
                    if next_wr is not None:
                        self.coverage_wedge_remedy_level = int(next_wr["remedy_level"])
                        self.attempt_index = a + 1
                        self._save_checkpoint()
                        self.logger.event(
                            "coverage_guard_wedge_widen_remedy_retry", attempt_id=attempt_id, cycle=c,
                            reasons=decision["reasons"], coverage_guard=raw,
                            remedy_trigger="local_patch_unavailable",
                            previous_local_patch_level=prior_patch,
                            previous_wedge_remedy_level=cur_wr,
                            new_wedge_remedy_level=int(self.coverage_wedge_remedy_level),
                            remedy=next_wr, advance_mm_unchanged=adv, halving_level=self.halving_level,
                            donor_attempt_id=self.donor.get("attempt_id"),
                            new_target_u2_mm=float(self.donor["u2_mm"]) + adv,
                        )
                        return "rejected"
                    self.status = STATUS_STOPPED_COVERAGE_GUARD_LIMIT
                    self.termination_reason = "COVERAGE_GUARD_LOCAL_PATCH_UNAVAILABLE_PRESERVE_FOR_REVIEW"
                    self.phase = "terminal"
                    self._save_checkpoint()
                    self.logger.event(
                        "stop_coverage_guard_local_patch_unavailable", attempt_id=attempt_id, cycle=c,
                        reasons=decision["reasons"], coverage_guard=raw, local_patch_level=prior_patch,
                        wedge_remedy_level=cur_wr, remedies_exhausted=True,
                        local_patch_raw_has_coords=bool(raw.get("damage_outside_refined_new_node_xy_mm")),
                    )
                    return "stopped"
                merged = merge_coverage_local_patch_specs(
                    self.coverage_local_patch if prior_patch > 0 else None, spec, patch_level=new_patch)
                self.coverage_local_patch = merged
                self.coverage_local_patch_level = new_patch
                self.attempt_index = a + 1
                self._save_checkpoint()
                max_patch = max(0, int(lp_cfg.get("max_local_patches", 4)))
                self.logger.event(
                    "coverage_guard_local_patch_retry", attempt_id=attempt_id, cycle=c,
                    reasons=decision["reasons"], coverage_guard=raw,
                    coverage_guard_passed=False, rollback_policy=COVERAGE_ROLLBACK_LOCAL_PATCH,
                    previous_local_patch_level=prior_patch, new_local_patch_level=new_patch,
                    max_local_patches=max_patch, local_patch=merged,
                    advance_mm_unchanged=adv, halving_level=self.halving_level,
                    donor_attempt_id=self.donor.get("attempt_id"),
                    new_target_u2_mm=float(self.donor["u2_mm"]) + adv,
                )
                return "rejected"
            if policy == COVERAGE_ROLLBACK_STOP:
                max_patch = max(0, int(lp_cfg.get("max_local_patches", 4)))
                if next_wr is not None:
                    self.coverage_wedge_remedy_level = int(next_wr["remedy_level"])
                    self.attempt_index = a + 1
                    self._save_checkpoint()
                    self.logger.event(
                        "coverage_guard_wedge_widen_remedy_retry", attempt_id=attempt_id, cycle=c,
                        reasons=decision["reasons"], coverage_guard=cguard.get("metrics"),
                        remedy_trigger="local_patch_levels_exhausted",
                        previous_local_patch_level=int(self.coverage_local_patch_level),
                        max_local_patches=max_patch,
                        previous_wedge_remedy_level=cur_wr,
                        new_wedge_remedy_level=int(self.coverage_wedge_remedy_level),
                        remedy=next_wr, advance_mm_unchanged=adv, halving_level=self.halving_level,
                        donor_attempt_id=self.donor.get("attempt_id"),
                        new_target_u2_mm=float(self.donor["u2_mm"]) + adv,
                    )
                    return "rejected"
                self.status = STATUS_STOPPED_COVERAGE_GUARD_LIMIT
                self.termination_reason = f"COVERAGE_GUARD_MAX_LOCAL_PATCHES_{max_patch}_PRESERVE_FOR_REVIEW"
                self.phase = "terminal"
                self._save_checkpoint()
                self.logger.event(
                    "stop_coverage_guard_local_patch_limit", attempt_id=attempt_id, cycle=c,
                    reasons=decision["reasons"], coverage_guard=cguard.get("metrics"),
                    local_patch_level=int(self.coverage_local_patch_level),
                    wedge_remedy_level=cur_wr, remedies_exhausted=True,
                    max_local_patches=max_patch,
                )
                return "stopped"
            if policy == COVERAGE_ROLLBACK_ENLARGE:
                max_enlarge = int(cg_cfg.get("max_coarse_ahead_enlargements", 3))
                prior_enlarge = int(self.coverage_enlarge_level)
                if prior_enlarge < max_enlarge:
                    self.coverage_enlarge_level = prior_enlarge + 1
                    self.attempt_index = a + 1
                    self._save_checkpoint()
                    self.logger.event(
                        "coverage_guard_enlarge_path_ahead_retry", attempt_id=attempt_id, cycle=c,
                        reasons=decision["reasons"], coverage_guard=cguard.get("metrics"),
                        coverage_guard_passed=False, rollback_policy=COVERAGE_ROLLBACK_ENLARGE,
                        previous_enlarge_level=prior_enlarge, new_enlarge_level=self.coverage_enlarge_level,
                        max_coarse_ahead_enlargements=max_enlarge,
                        advance_mm_unchanged=adv, halving_level=self.halving_level,
                        donor_attempt_id=self.donor.get("attempt_id"),
                        new_target_u2_mm=float(self.donor["u2_mm"]) + adv,
                    )
                    return "rejected"
                self.status = STATUS_STOPPED_COVERAGE_GUARD_LIMIT
                self.termination_reason = f"COVERAGE_GUARD_MAX_ENLARGEMENTS_{max_enlarge}_PRESERVE_FOR_REVIEW"
                self.phase = "terminal"
                self._save_checkpoint()
                self.logger.event(
                    "stop_coverage_guard_enlarge_limit", attempt_id=attempt_id, cycle=c,
                    reasons=decision["reasons"], coverage_guard=cguard.get("metrics"),
                    enlarge_level=prior_enlarge, max_coarse_ahead_enlargements=max_enlarge,
                )
                return "stopped"
            prior_cov = sum(
                1 for rr in self.history
                if rr.get("kind") == "CYCLE_ATTEMPT"
                and int(rr.get("cycle") or 0) == c
                and rr.get("status") == REJECTED_COVERAGE_GUARD
                and rr.get("attempt_id") != attempt_id
                and rr.get("coverage_rollback_policy", COVERAGE_ROLLBACK_HALVE) == COVERAGE_ROLLBACK_HALVE
            )
            if prior_cov < max_cov:
                new_adv = v1_2_halved_advance_mm(adv)
                self.halving_level = h + 1
                self.current_advance_mm = new_adv
                self.attempt_index = a + 1
                self._save_checkpoint()
                self.logger.event(
                    "coverage_guard_rollback_halve", attempt_id=attempt_id, cycle=c,
                    reasons=decision["reasons"], coverage_guard=cguard.get("metrics"),
                    coverage_guard_passed=False, rollback_policy=COVERAGE_ROLLBACK_HALVE,
                    rollback_advance_divisor=ROLLBACK_ADVANCE_DIVISOR,
                    previous_advance_mm=adv, new_advance_mm=new_adv,
                    halving_level=self.halving_level, donor_attempt_id=self.donor.get("attempt_id"),
                    new_target_u2_mm=float(self.donor["u2_mm"]) + new_adv,
                    guard_halvings_used=prior_cov + 1, max_coverage_halvings=max_cov,
                )
                return "rejected"
            self.status = STATUS_STOPPED_COVERAGE_GUARD_LIMIT
            self.termination_reason = f"COVERAGE_GUARD_MAX_HALVINGS_{max_cov}_PRESERVE_FOR_REVIEW"
            self.phase = "terminal"
            self._save_checkpoint()
            self.logger.event(
                "stop_coverage_guard_limit", attempt_id=attempt_id, cycle=c,
                reasons=decision["reasons"], coverage_guard=cguard.get("metrics"),
                halvings_used=prior_cov, max_coverage_halvings=max_cov,
            )
            return "stopped"
        max_h = int(self.cfg["cycle"]["max_halvings"])
        stop_inv = bool((self.cfg.get("cycle") or {}).get("stop_on_invariant_hold_breach", False))
        rb_cfg = (self.cfg.get("cycle") or {}).get("rollback") or {}
        halve_step1_hold = bool(rb_cfg.get("halve_on_step1_hold_breach", True))
        if (
            stop_inv
            and not halve_step1_hold
            and decision["status"] == REJECTED_GATE_BREACH
            and is_step1_hold_only_breach(decision["reasons"])
        ):
            self.status = STATUS_STOPPED_PHYSICAL_SNAP_EVENT
            self.termination_reason = "STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE"
            self.phase = "terminal"
            self._save_checkpoint()
            self.logger.event(
                "stop_hold_breach_invariant_under_halving", attempt_id=attempt_id, cycle=c,
                halving_level=h, attempts_in_cycle=a, last_reasons=decision["reasons"],
            )
            return "stopped"
        same_healing_as_prev = False
        if a > 1 and len(self.history) >= 2:
            prev_row = self.history[-2]
            same_healing_as_prev = bool(
                prev_row.get("cycle") == c
                and prev_row.get("kind") == "CYCLE_ATTEMPT"
                and prev_row.get("d_healing_count") == row.get("d_healing_count")
                and prev_row.get("h_healing_count") == row.get("h_healing_count")
                and (
                    int(row.get("d_healing_count") or 0) > 0
                    or int(row.get("h_healing_count") or 0) > 0
                )
            )
        if (
            stop_inv
            and decision["status"] == REJECTED_GATE_BREACH
            and is_invariant_healing_breach(
                decision["reasons"], metrics, same_healing_as_prev=same_healing_as_prev)
        ):
            self.status = STATUS_STOPPED_PHYSICAL_SNAP_EVENT
            self.termination_reason = "STEP1_OR_HEALING_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE"
            self.phase = "terminal"
            self._save_checkpoint()
            self.logger.event(
                "stop_healing_breach_invariant_under_halving", attempt_id=attempt_id,
                cycle=c, halving_level=h, attempts_in_cycle=a,
                last_reasons=decision["reasons"],
                same_healing_as_prev=bool(same_healing_as_prev),
                d_healing_count_step1=metrics.get("d_healing_count_step1"),
                d_healing_count_step2=metrics.get("d_healing_count_step2"),
                min_dd=metrics.get("min_dd"),
                min_dd_step=metrics.get("min_dd_step"),
                min_dd_inc=metrics.get("min_dd_inc"),
                min_dd_elem=metrics.get("min_dd_elem"),
                min_dd_gp=metrics.get("min_dd_gp"),
                min_dd_xy_mm=metrics.get("min_dd_xy_mm"),
            )
            return "stopped"
        if h < max_h:
            new_adv = v1_2_halved_advance_mm(adv)
            self.halving_level = h + 1
            self.current_advance_mm = new_adv
            self.attempt_index = a + 1
            self._save_checkpoint()
            self.logger.event(
                "rollback_halve", attempt_id=attempt_id, cycle=c,
                rollback_policy="half_advance",
                rollback_advance_divisor=ROLLBACK_ADVANCE_DIVISOR,
                previous_advance_mm=adv, new_advance_mm=new_adv,
                halving_level=self.halving_level, donor_attempt_id=self.donor.get("attempt_id"),
                new_target_u2_mm=float(self.donor["u2_mm"]) + new_adv,
            )
            return "rejected"
        # max halvings exhausted -> preserve all attempts, physical snap event, stop for review
        self.status = STATUS_STOPPED_PHYSICAL_SNAP_EVENT
        self.termination_reason = (
            f"GATE_BREACH_AFTER_{max_h + 1}_ATTEMPTS_MAX_HALVINGS_{max_h}_PRESERVE_FOR_REVIEW"
        )
        self.phase = "terminal"
        self._save_checkpoint()
        self.logger.event(
            "stop_physical_snap_event", attempt_id=attempt_id, cycle=c,
            halvings_used=max_h, attempts_in_cycle=max_h + 1,
            last_reasons=decision["reasons"],
        )
        return "stopped"

    def _resume_reconcile_interrupted(self) -> None:
        if not self.in_progress:
            return
        ip = dict(self.in_progress)
        self.logger.event("resume_interrupted_attempt", **{k: ip.get(k) for k in (
            "attempt_id", "kind", "cycle", "attempt_index", "halving_level", "advance_mm",
            "target_u2_mm", "donor_attempt_id")})
        if ip.get("kind") == "COARSE_DONOR":
            row = self._make_row(
                kind="COARSE_DONOR", cycle=0, attempt_index=0, attempt_id="coarse_donor",
                halving_level=0, advance_mm=None, target_u2_mm=None,
                request={}, result=None, decision=None, driver_wall_sec=0.0,
                interrupted=True, resume_epoch=0,
            )
            self._set_peak_fields(row, accepted=False)
            self._append_history(row)
            self.in_progress = None
            self.phase = "init"
            self._save_checkpoint()
            self.logger.event("resume_rerun_coarse_donor")
            return
        request = {"donor_state": self.donor or {}, "retry_of_attempt_id": ip.get("retry_of_attempt_id")}
        row = self._make_row(
            kind="CYCLE_ATTEMPT", cycle=int(ip.get("cycle", self.current_cycle)),
            attempt_index=int(ip.get("attempt_index", self.attempt_index)),
            attempt_id=str(ip.get("attempt_id", "interrupted")),
            halving_level=int(ip.get("halving_level", self.halving_level)),
            advance_mm=ip.get("advance_mm"), target_u2_mm=ip.get("target_u2_mm"),
            request=request, result=None, decision=None,
            driver_wall_sec=0.0, interrupted=True, resume_epoch=int(ip.get("resume_epoch", 0)),
        )
        self._set_peak_fields(row, accepted=False)
        self._append_history(row)
        self.resume_epoch += 1
        self.in_progress = None
        self._save_checkpoint()
        self.logger.event("resume_rerun_same_attempt_spec",
                          cycle=self.current_cycle, attempt_index=self.attempt_index,
                          halving_level=self.halving_level, resume_epoch=self.resume_epoch)

    def run(self, resume: bool = False) -> Dict[str, Any]:
        assert_resume_checkpoint(self.run_dir, self.cfg)
        if self.checkpoint_path.is_file():
            if not resume:
                raise RuntimeError(
                    "checkpoint.json exists; pass resume=True (or --resume) instead of overwriting evidence")
            self._load_checkpoint()
            existing_lines = DriverLogger.line_count(self.logger.path)
            if existing_lines < self.log_seq:
                raise RuntimeError(
                    f"driver.log.jsonl has {existing_lines} lines but checkpoint log_seq={self.log_seq}")
            # every event writes exactly one line starting at seq=1; the log may legitimately
            # contain events written after the last checkpoint save (e.g. crash after start log)
            self.logger.seq = existing_lines
            if self.history_json_path.is_file():
                self.history = list(json.loads(self.history_json_path.read_text(encoding="utf-8")).get("rows", []))
                self.history_seq = len(self.history)
                self._reconcile_monitoring_overhead_from_live_feeds()
            self.logger.event("driver_resumed", case_id=self.case_id, mode=self.mode,
                              status=self.status, phase=self.phase,
                              accepted_cycles=self.accepted_cycles,
                              current_cycle=self.current_cycle,
                              attempt_index=self.attempt_index, halving_level=self.halving_level,
                              coverage_enlarge_level=int(self.coverage_enlarge_level),
                              history_rows=len(self.history))
            rb_resume = (self.cfg.get("cycle") or {}).get("rollback") or {}
            explicit_cycle = rb_resume.get("resume_from_accepted_cycle")
            explicit_applied = False
            if explicit_cycle is not None:
                target_cycle = int(explicit_cycle)
                assert_resume_checkpoint(self.run_dir, self.cfg,
                                         accepted_cycles=int(self.accepted_cycles))
                self.logger.event(
                    "checkpoint_inheritance_assertion_passed",
                    resume_from_accepted_cycle=target_cycle,
                    checkpoint_accepted_cycles=int(self.accepted_cycles),
                    checkpoint_path=str(self.checkpoint_path),
                    run_dir=str(self.run_dir))
                self._apply_explicit_checkpoint_resume(target_cycle, rb_resume)
                explicit_applied = True
            restart_flag = bool(rb_resume.get("restart_last_accepted_on_resume", False))
            can_restart = bool((not explicit_applied) and restart_flag and self.donor is not None and (
                self.status == STATUS_STOPPED_PHYSICAL_SNAP_EVENT
                or (self.status == STATUS_RUNNING and self.in_progress is not None)))
            if can_restart:
                if self.status == STATUS_RUNNING and self.in_progress is not None:
                    self._resume_reconcile_interrupted()
                last_acc = None
                for r in reversed(self.history):
                    if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True:
                        last_acc = r
                        break
                if last_acc is None or last_acc.get("attempt_id") != self.donor.get("attempt_id"):
                    raise RuntimeError("snap-resume donor is not last accepted donor")
                next_cycle = int(last_acc.get("cycle") or 0) + 1
                existing_idx = [int(r.get("attempt_index") or 0) for r in self.history
                                if r.get("kind") == "CYCLE_ATTEMPT" and int(r.get("cycle") or 0) == next_cycle]
                if int(self.current_cycle) == next_cycle:
                    existing_idx.append(int(self.attempt_index or 0))
                if self.in_progress and int(self.in_progress.get("cycle") or 0) == next_cycle:
                    existing_idx.append(int(self.in_progress.get("attempt_index") or 0))
                next_att = max(existing_idx + [0]) + 1
                early_cfg = (self.cfg.get("cycle") or {}).get("early_intervention") or {}
                donor_max_d = _clean_float((self.donor or {}).get("max_d"))
                early_active = bool(
                    bool(early_cfg.get("enabled", False)) and donor_max_d is not None
                    and donor_max_d >= float(early_cfg.get("max_d_threshold", 0.20)))
                base_adv = float(self.cfg["cycle"]["u2_advance_mm"])
                new_adv = (base_adv * float(early_cfg.get("advance_scale", 0.5))
                           if early_active else base_adv)
                late_cfg = (self.cfg.get("cycle") or {}).get("late_stage") or {}
                late_active = False
                if bool(late_cfg.get("enabled", False)) and self.peak_rf2_kN > 0 and self.donor.get("rf2_kN") is not None:
                    if 100.0 * float(self.donor["rf2_kN"]) / self.peak_rf2_kN < float(late_cfg.get("rf2_below_pct_of_peak", 50.0)):
                        late_active = True
                self.current_cycle = next_cycle
                self.attempt_index = next_att
                self.halving_level = 1 if early_active else 0
                self.coverage_enlarge_level = 0
                self.coverage_local_patch_level = 0
                self.coverage_local_patch = None
                self.coverage_wedge_remedy_level = 0
                self.current_advance_mm = new_adv
                self.late_stage_active = bool(late_active)
                self.rejected_streak_in_cycle = sum(
                    1 for r in self.history
                    if r.get("kind") == "CYCLE_ATTEMPT" and int(r.get("cycle") or 0) == next_cycle
                    and r.get("accepted") is not True)
                old_status = self.status
                self.status = STATUS_RUNNING
                self.phase = "cycle_loop"
                self.termination_reason = None
                snapshot = {
                    "schema": "AUTONOMOUS_DRIVER_CONFIG_SNAPSHOT_V1",
                    "driver_version": DRIVER_VERSION, "mode": self.mode,
                    "config_sha256": self.config_sha,
                    "config": {k: v for k, v in self.cfg.items() if not k.startswith("_")},
                }
                atomic_write_text(self.config_snapshot_path, json.dumps(snapshot, indent=2, sort_keys=True) + "\n")
                self._save_checkpoint()
                self.logger.event(
                    "restart_last_accepted_early_intervention", previous_status=old_status,
                    cycle=self.current_cycle, attempt_index=self.attempt_index,
                    halving_level=self.halving_level, new_advance_mm=new_adv,
                    base_advance_mm=base_adv, early_intervention_active=early_active,
                    donor_max_d=donor_max_d, max_d_threshold=float(early_cfg.get("max_d_threshold", 0.20)),
                    donor_attempt_id=self.donor.get("attempt_id"),
                    new_target_u2_mm=float(self.donor["u2_mm"]) + new_adv,
                    late_stage_active=bool(late_active),
                    new_step2_settle_frac=float((late_cfg.get("step2_settle_frac") if late_active else
                                                 (self.cfg.get("cycle") or {}).get("step2_settle_frac", 0.0)) or 0.0),
                )
            if (
                not can_restart
                and self.status == STATUS_STOPPED_PHYSICAL_SNAP_EVENT
                and bool(rb_resume.get("resume_after_terminal_snap", False))
                and self.donor is not None
            ):
                last_acc = None
                last_rej = None
                for r in reversed(self.history):
                    if r.get("kind") != "CYCLE_ATTEMPT":
                        continue
                    if last_acc is None and r.get("accepted") is True:
                        last_acc = r
                    if last_rej is None and r.get("accepted") is not True and r.get("cycle") == self.current_cycle:
                        last_rej = r
                    if last_acc is not None and last_rej is not None:
                        break
                if last_acc is None or last_acc.get("attempt_id") != self.donor.get("attempt_id"):
                    raise RuntimeError("terminal snap resume donor is not last accepted donor")
                max_h_resume = int(self.cfg["cycle"]["max_halvings"])
                if int(self.halving_level) < max_h_resume:
                    old_adv = float(self.current_advance_mm)
                    new_adv = old_adv / float(ROLLBACK_ADVANCE_DIVISOR)
                    self.halving_level = int(self.halving_level) + 1
                    self.attempt_index = int(self.attempt_index) + 1
                    self.coverage_enlarge_level = 0
                    self.coverage_local_patch_level = 0
                    self.coverage_local_patch = None
                    self.coverage_wedge_remedy_level = 0
                    self.current_advance_mm = new_adv
                    self.status = STATUS_RUNNING
                    self.phase = "cycle_loop"
                    self.termination_reason = None
                    snapshot = {
                        "schema": "AUTONOMOUS_DRIVER_CONFIG_SNAPSHOT_V1",
                        "driver_version": DRIVER_VERSION, "mode": self.mode,
                        "config_sha256": self.config_sha,
                        "config": {k: v for k, v in self.cfg.items() if not k.startswith("_")},
                    }
                    atomic_write_text(self.config_snapshot_path, json.dumps(snapshot, indent=2, sort_keys=True) + "\n")
                    self._save_checkpoint()
                    self.logger.event(
                        "resume_terminal_snap_halving", cycle=self.current_cycle,
                        attempt_index=self.attempt_index, halving_level=self.halving_level,
                        previous_advance_mm=old_adv, new_advance_mm=new_adv,
                        donor_attempt_id=self.donor.get("attempt_id"),
                        retry_of_attempt_id=(last_rej.get("attempt_id") if last_rej else None),
                        new_target_u2_mm=float(self.donor["u2_mm"]) + new_adv,
                        rollback_policy="half_advance",
                    )
            if self.status in TERMINAL_STATUSES:
                self.logger.event("driver_resume_terminal_noop", status=self.status)
                self._write_history_and_cost()
                return self._build_summary()
            self._resume_reconcile_interrupted()
            if self.phase == "coarse_donor":
                self.phase = "init"
            if self.phase == "cycle_loop" and self.donor is None:
                raise RuntimeError("checkpoint cycle_loop phase without committed donor")
        else:
            if resume:
                resume = False  # auto-resume with no checkpoint -> fresh start
            # fresh start: ensure no stale outputs are silently mixed in
            for p in (self.history_json_path, self.history_csv_path, self.cost_json_path,
                      self.summary_json_path, self.manifest_json_path):
                if p.exists():
                    raise RuntimeError(f"stale output {p.name} present without checkpoint.json; use a clean run_dir")
            snapshot = {
                "schema": "AUTONOMOUS_DRIVER_CONFIG_SNAPSHOT_V1",
                "driver_version": DRIVER_VERSION, "mode": self.mode,
                "config_sha256": self.config_sha,
                "config": {k: v for k, v in self.cfg.items() if not k.startswith("_")},
            }
            atomic_write_text(self.config_snapshot_path, json.dumps(snapshot, indent=2, sort_keys=True) + "\n")
            self.logger.event("driver_start", driver_version=DRIVER_VERSION, case_id=self.case_id,
                              mode=self.mode, config_sha256=self.config_sha)
            self._save_checkpoint()

        if self.phase == "init":
            self._run_coarse_donor()
            if self.status in TERMINAL_STATUSES:
                self._finalize()
                return self._build_summary()

        while self.status not in TERMINAL_STATUSES:
            if self.phase == "cycle_loop" and self._wall_budget_exhausted():
                self.status = STATUS_PAUSED_WALL_BUDGET
                self.termination_reason = "WALL_BUDGET_EXHAUSTED_RESUME_REQUIRED"
                self.logger.event("pause_wall_budget", accepted_cycles=self.accepted_cycles,
                                  current_cycle=self.current_cycle)
                self._save_checkpoint()
                return self._finalize()
            outcome = self._run_cycle_attempt()
            if outcome in ("stopped", "paused"):
                break
            if self._wall_budget_exhausted():
                self.status = STATUS_PAUSED_WALL_BUDGET
                self.termination_reason = "WALL_BUDGET_EXHAUSTED_RESUME_REQUIRED"
                self.logger.event("pause_wall_budget", accepted_cycles=self.accepted_cycles,
                                  current_cycle=self.current_cycle)
                self._save_checkpoint()
                return self._finalize()

        self.logger.event("driver_stop", status=self.status, termination_reason=self.termination_reason,
                          accepted_cycles=self.accepted_cycles, peak_rf2_kN=self.peak_rf2_kN,
                          donor_attempt_id=None if self.donor is None else self.donor.get("attempt_id"))
        return self._finalize()


# ---- PBS template emission (offline artifact; never submits) -----------------------
def emit_pbs_template(case_id: str, run_dir: str, job_name: str, walltime: str = "12:00:00",
                      bundle_root: Optional[str] = None, memory_gb: int = 16) -> str:
    """Emit an offline PBS launcher template.

    The staged source bundle must preserve repository-relative paths under bundle_root
    (e.g. bundle_root/results/validation/adaptive_increment_controller_v1/autonomous_driver_v1.py
    and bundle_root/models/.../coarse_donor_deck.inp) so module REPO_ROOT resolution, imports,
    config deck_rel/uel_rel paths and UEL verification all work on the compute node.
    """
    b_root = bundle_root or f"{run_dir}/bundle"
    driver_rel = "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1.py"
    cfg_rel = f"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/{case_id}.json"
    lines = [
        "#!/bin/bash",
        f"#PBS -N {job_name}",
        f"#PBS -l select=1:ncpus=1:mem={int(memory_gb)}gb",
        f"#PBS -l walltime={walltime}",
        "#PBS -q entryq",
        "#PBS -j oe",
        "#PBS -r n",
        f"#PBS -o {run_dir}/submit_{job_name}.log",
        "#PBS -m abe",
        "#PBS -M pr21vyci@mailserver.tu-freiberg.de",
        "",
        "# Generated OFFLINE by autonomous_driver_v1.emit_pbs_template; NOT submitted/registered.",
        "# The staged BUNDLE_ROOT must preserve repository-relative paths (bundle_source_manifest lists",
        "# every source/UEL/coarse-deck file); RUN_DIR must contain job_notifications.sh.",
        "set -euo pipefail",
        f'RUN_DIR="{run_dir}"',
        f'BUNDLE_ROOT="{b_root}"',
        'cd "${RUN_DIR}"',
        'if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi',
        f'export JOB_NAME="{job_name}"',
        'export NOTIFICATION_CONFIG="${NOTIFICATION_CONFIG:-${HOME}/.config/adaptive-remeshing/notifications.env}"',
        'source "${RUN_DIR}/job_notifications.sh"',
        "notification_load_config",
        "notification_install_terminal_trap",
        "notify_start",
        "if ! type module >/dev/null 2>&1; then",
        "    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true",
        "fi",
        "module purge",
        "module load gcc/11.4.0 intel/2024.2.0 abaqus/2023",
        "module load python/gcc/11.4.0/3.11.7",
        "export OMP_NUM_THREADS=1",
        "command -v ifort",
        "command -v abaqus",
        f'python3 "${{BUNDLE_ROOT}}/{driver_rel}" run --mode real '
        f'--config "${{BUNDLE_ROOT}}/{cfg_rel}" '
        f'--run-dir "${{RUN_DIR}}/autonomous_run_{job_name}" --repo-root "${{BUNDLE_ROOT}}" --resume',
        f'echo "{job_name}_FINISHED"',
        "",
    ]
    return "\n".join(lines)


def build_replay_backend(cfg: Dict[str, Any], metrics_json: Path, clock: Any = None) -> ReplaySolverBackend:
    return ReplaySolverBackend(cfg, metrics_json, clock=clock)


# ---- CLI ---------------------------------------------------------------------------
def _cmd_run(args: argparse.Namespace) -> int:
    if args.config:
        cfg = load_case_config(path=Path(args.config))
    else:
        cfg = load_case_config(case_id=args.case)
    deterministic = bool(args.deterministic_clock) or args.mode in ("dry-run", "replay")
    clock = DeterministicClock(args.fixed_start_utc) if deterministic else SystemClock()
    if args.mode == "dry-run":
        backend: Any = DryRunBackend(cfg, clock=clock)
    elif args.mode == "replay":
        if args.metrics_json:
            mj = Path(args.metrics_json)
            if not mj.is_absolute():
                for cand_base in (Path.cwd(), THIS_DIR, REPO_ROOT):
                    cand = cand_base / mj
                    if cand.is_file():
                        mj = cand
                        break
        else:
            mj = DEFAULT_C2_METRICS
        backend = ReplaySolverBackend(cfg, mj, clock=clock)
    elif args.mode == "real":
        from autonomous_driver_abaqus import AbaqusBackend  # lazy heavy import
        backend = AbaqusBackend(cfg, repo_root=Path(args.repo_root) if args.repo_root else REPO_ROOT, clock=clock)
    else:
        raise SystemExit(f"unknown mode {args.mode}")
    driver = AutonomousDriver(cfg, Path(args.run_dir), backend, clock=clock, mode=args.mode)
    summary = driver.run(resume=bool(args.resume))
    print(json.dumps({k: summary.get(k) for k in (
        "status", "termination_reason", "case_id", "mode", "accepted_cycles",
        "rejected_attempts_count", "interrupted_attempts_count", "peak_rf2_kN",
        "final_rf2_kN", "final_rf2_pct_of_peak", "severance_achieved")}, sort_keys=True))
    return 0 if summary["status"] in TERMINAL_STATUSES else 3


def _cmd_emit_pbs(args: argparse.Namespace) -> int:
    text = emit_pbs_template(args.case, args.run_dir, args.job_name, args.walltime,
                             bundle_root=(args.bundle_root or None))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(text.encode("utf-8"))
    print(json.dumps({"written": out.as_posix(), "bytes": len(text.encode("utf-8"))}))
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Single-job autonomous Method C adaptive driver")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run autonomous driver loop (dry-run/replay/real)")
    r.add_argument("--mode", choices=("dry-run", "replay", "real"), default="dry-run")
    g = r.add_mutually_exclusive_group(required=True)
    g.add_argument("--config", help="path to per-case JSON config")
    g.add_argument("--case", choices=tuple(sorted(PINNED_L0_BY_CASE)), help="case id shortcut")
    r.add_argument("--run-dir", required=True)
    r.add_argument("--resume", action="store_true", help="resume from checkpoint if present (else fresh)")
    r.add_argument("--metrics-json", default="", help="recorded metrics JSON for --mode replay")
    r.add_argument("--deterministic-clock", action="store_true")
    r.add_argument("--fixed-start-utc", default="2026-12-18T00:00:00Z")
    r.add_argument("--repo-root", default="")
    r.set_defaults(func=_cmd_run)
    p = sub.add_parser("emit-pbs-template", help="write offline PBS launcher template (never submits)")
    p.add_argument("--case", required=True, choices=tuple(sorted(PINNED_L0_BY_CASE)))
    p.add_argument("--run-dir", required=True)
    p.add_argument("--job-name", required=True)
    p.add_argument("--walltime", default="12:00:00")
    p.add_argument("--bundle-root", default="", help="staged repo-relative source bundle root (default RUN_DIR/bundle)")
    p.add_argument("--out", required=True)
    p.set_defaults(func=_cmd_emit_pbs)
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = build_arg_parser()
    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
