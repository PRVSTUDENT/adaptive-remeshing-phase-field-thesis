#!/usr/bin/env python3
"""Real Abaqus backend for autonomous_driver_v1 (AUTONOMOUS_DRIVER_BUILD_V1).

Wraps existing Method C cycle code unchanged:
  * conforming_green_refiner (conforming Red-Green Q4+T3 + transfer + FIX-13 +
    GAP-TG-06 + POS_M lift);
  * isolated_hole_snapback_and_mitigation (arc snapback + hole boundary checks);
  * offline_ratio_sweep_2_15_125 (1.25x conforming T3 tip cavity);
  * isolated_case2_integrated_multicycle_pilot (F1852 marker + transfer
    interpolation + crack-tip measurement);
  * shared_deck_and_pkg_builder_v2 (3-layer EXP_V5 deck writer);
  * audit_p0_c1_donor_v4_six_gates / audit_g0_r1_1429277_seven_groups
    (mesh/DAT parsers, discrete mechanics);
  * transfer_gap_tg06_posm_candidate (receiver mechanics/energies);
  * EXP_V5_R2 UEL 3DCE168B... / anchor 22520AA4... (verified before every use).

No live controller/trust-root edits and no qsub: the backend runs Abaqus directly
inside the single PBS allocation (one sequential process at a time). Heavier
imports are confined to this module so core unit tests stay light.
"""
from __future__ import annotations

import copy
import gzip
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
from scipy.spatial import cKDTree

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
HEALING_COUNT_DD_MAX = -1.0e-6
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
for _p in (str(REPO_ROOT), str(THIS_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import autonomous_driver_v1 as core  # noqa: E402
import adaptive_increment_controller as aic  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import audit_g0_r1_1429277_seven_groups as g0a  # noqa: E402
import conforming_green_refiner as cgr  # noqa: E402
import isolated_case2_integrated_multicycle_pilot as pilot  # noqa: E402
import isolated_hole_snapback_and_mitigation as hsm  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_ratio_sweep_2_15_125 as r2s  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import shared_deck_and_pkg_builder_v2 as sdb  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402
import fresh_start_step0 as fresh_step0  # noqa: E402


# ---- Small file/text helpers ------------------------------------------------------
def _write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


def _write_contract_pair(directory: Path, stem: str, text: str) -> Tuple[str, str]:
    txt_p = directory / f"{stem}.txt"
    sha_p = directory / f"{stem}.sha256"
    _write_lf(txt_p, text)
    h_up = core.sha256_upper_file(txt_p)
    _write_lf(sha_p, h_up + "\n")
    return core.sha256_lower_text(text), h_up


def _hms_string(seconds: float) -> str:
    s = int(round(float(seconds)))
    return f"{s // 3600:02d}:{(s % 3600) // 60:02d}:{s % 60:02d}"


def _json_safe(obj: Any) -> Any:
    return json.loads(json.dumps(obj, default=lambda o: o.item() if hasattr(o, "item") else str(o)))


# ---- A6 contract text builders (byte-format parity with existing packages) -------
def build_a6_auth_txt(job: str, attempt_id: str, auth_id: str, campaign_id: str,
                      operation_id: str, deck_sha_hex_upper: str, mesh_sha_hex: str) -> str:
    lines = [
        "A6ATTEMPTAUTH v1",
        f"auth_id={auth_id}",
        f"attempt={attempt_id}",
        f"campaign={campaign_id}",
        f"operation={operation_id}",
        f"job={job}",
        "pred=NONE",
        "pred_reservation=NONE",
        f"uel_sha256={core.EXP_V5_R2_UEL_SHA256}",
        f"uel_anchor_sha256={core.EXP_V5_R2_ANCHOR_SHA256}",
        f"deck_sha256={deck_sha_hex_upper}",
        f"mesh_sha256={mesh_sha_hex}",
        "hold_step=0",
        "hold_inc=0",
        "snapshot_sha256=NONE",
        "receipt_sha256=NONE",
        "schema=A6CBSTATE_v3",
        "mode=FRESH",
        "ENDOFAUTH",
        "",
    ]
    return "\n".join(lines)


def build_a6_exec_txt(job: str, attempt_id: str, campaign_id: str, operation_id: str,
                      nphys: int, deck_sha_hex_upper: str, mesh_sha_hex: str,
                      auth_sha_hex_upper: str) -> str:
    lines = [
        "A6EXECMODE v3",
        "mode=FRESH",
        f"job={job}",
        "pred=NONE",
        f"nphys={int(nphys)}",
        "pred_dir=NONE",
        f"campaign={campaign_id}",
        f"operation={operation_id}",
        f"uel_sha256={core.EXP_V5_R2_UEL_SHA256}",
        f"uel_anchor_sha256={core.EXP_V5_R2_ANCHOR_SHA256}",
        f"deck_sha256={deck_sha_hex_upper}",
        f"mesh_sha256={mesh_sha_hex}",
        "pred_reservation=NONE",
        "hold_step=0",
        "hold_inc=0",
        "snapshot_sha256=NONE",
        "receipt_sha256=NONE",
        "schema=A6CBSTATE_v3",
        "marker_bytes=4",
        f"attempt={attempt_id}",
        f"auth_sha256={auth_sha_hex_upper}",
        "auth_digest_file=cb_attempt_auth_v1.sha256",
        "",
    ]
    return "\n".join(lines)


def build_obstacle_text(nodes: Dict[int, Tuple[float, float]], quads: Dict[int, List[int]],
                        tris: Dict[int, List[int]], d_lb: Dict[int, float],
                        d_ub: Optional[Dict[int, float]] = None) -> Dict[str, Any]:
    """Write A6OBSTACLE v1 text + mesh/digest metadata (EXP_V5_R2 anchor)."""
    mod = sdb._load_a6_module()
    nn, nphys = sdb._validate_mesh_contiguous(nodes, quads, tris)
    bounds: List[Tuple[int, float, float]] = []
    for nid in range(1, nn + 1):
        vlb = float(d_lb.get(nid, 0.0))
        vub = float(d_ub.get(nid, 1.0)) if d_ub is not None else 1.0
        if not (0.0 <= vlb <= vub <= 1.0):
            raise ValueError(f"Invalid obstacle bound at nid={nid}: [{vlb}, {vub}]")
        bounds.append((nid, vlb, vub))
    elems = []
    for eid in range(1, nphys + 1):
        if eid in quads:
            elems.append((eid, 1, 4, [int(x) for x in quads[eid]]))
        elif eid in tris:
            elems.append((eid, 3, 3, [int(x) for x in tris[eid]]))
        else:
            raise ValueError(f"Mesh element numbering gap at eid={eid}")
    ih2, ih3 = mod.obst_digests(nn, bounds, elems)
    conn_bytes = "\n".join(
        f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems
    ).encode("ascii")
    mesh_sha = core.sha256_upper_bytes(conn_bytes)
    d_lb_digest = mod.hex16(ih2)
    conn_digest = mod.hex16(ih3)
    lines = [
        "A6OBSTACLE v1",
        f"uel_anchor={core.EXP_V5_R2_ANCHOR_SHA256}",
        f"nphys={nphys}",
        f"nnode={nn}",
        f"mesh_sha256={mesh_sha}",
        f"d_lb_digest={d_lb_digest}",
        f"conn_digest={conn_digest}",
        "BEGIND_LB",
    ]
    lines.extend(f"{nid} {vlb:.17g} {vub:.17g}" for nid, vlb, vub in bounds)
    lines.extend(["ENDOFD_LB", "BEGINCONN"])
    lines.extend(f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems)
    lines.extend(["ENDOFCONN", "ENDOFOBSTACLE"])
    text = "\n".join(lines) + "\n"
    return {
        "text": text, "mesh_sha256": mesh_sha, "d_lb_digest": d_lb_digest,
        "conn_digest": conn_digest, "nphys": nphys, "nnode": nn,
    }


def write_contract_files(adir: Path, cfg: Dict[str, Any], nodes: Dict[int, Tuple[float, float]],
                         quads: Dict[int, List[int]], tris: Dict[int, List[int]],
                         d_lb: Dict[int, float], job: str, attempt_id: str,
                         deck_sha_hex_upper: str, campaign_id: str,
                         d_ub: Optional[Dict[int, float]] = None) -> Dict[str, Any]:
    ob = build_obstacle_text(nodes, quads, tris, d_lb, d_ub=d_ub)
    ob_low, ob_up = _write_contract_pair(adir, "cb_obstacle_v1", ob["text"])
    operation_id = f"{campaign_id}_SOLVE"
    auth_id = f"{job}-AUTH-0001"
    auth_txt = build_a6_auth_txt(job, attempt_id, auth_id, campaign_id, operation_id,
                                 deck_sha_hex_upper, ob["mesh_sha256"])
    _auth_low, auth_up = _write_contract_pair(adir, "cb_attempt_auth_v1", auth_txt)
    exec_txt = build_a6_exec_txt(job, attempt_id, campaign_id, operation_id, int(ob["nphys"]),
                                 deck_sha_hex_upper, ob["mesh_sha256"], auth_up)
    exec_low, exec_up = _write_contract_pair(adir, "cb_exec_mode_v3", exec_txt)
    return {
        "obstacle_sha256": ob_up, "auth_sha256": auth_up, "exec_mode_sha256": exec_up,
        "mesh_sha256": ob["mesh_sha256"], "d_lb_digest": ob["d_lb_digest"],
        "conn_digest": ob["conn_digest"], "nphys": ob["nphys"], "nnode": ob["nnode"],
        "operation_id": operation_id, "auth_id": auth_id,
    }


def copy_and_verify_uel(adir: Path, uel_src: Path) -> Path:
    if core.sha256_upper_file(uel_src) != core.EXP_V5_R2_UEL_SHA256:
        raise RuntimeError(f"EXP_V5_R2 UEL sha mismatch at {uel_src}")
    dst = adir / core.EXP_V5_R2_UEL_FILENAME
    if uel_src.resolve() != dst.resolve():
        shutil.copyfile(uel_src, dst)
    if core.sha256_upper_file(dst) != core.EXP_V5_R2_UEL_SHA256:
        raise RuntimeError("copied UEL sha mismatch")
    return dst


def _parse_mesh_for_cfg(inp_path: Path, cfg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Parse physical mesh and normalize Case 3 pin-hole NSET aliases (N_LOWER_HOLE/N_UPPER_HOLE)."""
    del cfg
    m = sixg.parse_case1_inp_mesh(inp_path)
    if not m.get("n_bottom") and m.get("n_lower_hole"):
        m["n_bottom"] = set(m["n_lower_hole"])
    if not m.get("n_top") and m.get("n_upper_hole"):
        m["n_top"] = set(m["n_upper_hole"])
    if not m.get("n_pin") and m.get("n_bottom"):
        m["n_pin"] = {min(m["n_bottom"])}
    return m


# ---- Cycle deck writer (EXP_V5_R2 unmodified physics, hold + advance steps) -------
def step2_amplitude_table(cyc_cfg: Dict[str, Any], u2_hold: float, u2_target: float) -> List[Tuple[float, float]]:
    """Return the Step-2 tabular amplitude (time, amplitude) rows used by write_cycle_deck."""
    ramp = str((cyc_cfg or {}).get("step2_ramp", "linear"))
    if ramp not in ("cosine", "linear_hold"):
        return [(0.0, 0.0), (1.0, 1.0)]
    hold_frac = (float(u2_hold) / float(u2_target)) if float(u2_target) != 0.0 else 0.0
    hold_frac = max(0.0, min(1.0, hold_frac))
    if ramp == "linear_hold":
        return [(0.0, hold_frac), (1.0, 1.0)]
    n_ramp_pts = max(5, int((cyc_cfg or {}).get("cosine_ramp_points", 25)))
    settle_frac = float((cyc_cfg or {}).get("step2_settle_frac", 0.0) or 0.0)
    if not (0.0 <= settle_frac < 0.5):
        raise ValueError(f"step2_settle_frac must be in [0.0, 0.5), got {settle_frac}")
    ramp_end_t = 1.0 - settle_frac
    table: List[Tuple[float, float]] = []
    for i in range(n_ramp_pts):
        u_i = i / float(n_ramp_pts - 1)
        t_i = u_i * ramp_end_t
        a_i = 0.5 * (1.0 - math.cos(math.pi * u_i))
        table.append((t_i, hold_frac + (1.0 - hold_frac) * a_i))
    if settle_frac > 0.0:
        table.append((1.0, 1.0))
    return table


def _max_piecewise_linear_slope(table: Sequence[Tuple[float, float]]) -> float:
    max_slope = 0.0
    for (t0, a0), (t1, a1) in zip(table, table[1:]):
        if t1 > t0:
            max_slope = max(max_slope, abs(a1 - a0) / (t1 - t0))
    return max_slope


def plan_step2_subdivision(cyc_cfg: Dict[str, Any], u2_hold: float, u2_target: float,
                            base_num_increments: int,
                            max_u2_increment_mm: Optional[float] = None) -> Dict[str, Any]:
    """Choose effective Step-2 increment count to bound each prescribed displacement step.

    The Abaqus deck uses a tabular amplitude on the RP boundary and *STATIC with
    max increment dt_max = 1/N.  Since the amplitude table is piecewise linear, the
    largest prescribed displacement change in any solver increment (dt <= 1/N) is
    bounded above by u2_target * max_segment_slope / N.  When a maximum is
    requested, N is raised so that this bound is <= the requested maximum.
    """
    base = int(base_num_increments)
    if base < 1:
        raise ValueError(f"base step2_num_increments must be >= 1, got {base!r}")
    table = step2_amplitude_table(cyc_cfg, u2_hold, u2_target)
    max_slope = _max_piecewise_linear_slope(table)
    req = None if max_u2_increment_mm is None else float(max_u2_increment_mm)
    if req is not None and req <= 0.0:
        raise ValueError(f"step2_max_u2_increment_mm must be > 0, got {req!r}")
    required = 0
    if req is not None:
        required = int(math.ceil(abs(float(u2_target)) * max_slope / req - 1.0e-12))
    n_eff = max(base, required)
    bound = abs(float(u2_target)) * max_slope / float(n_eff)
    if req is not None and bound > req + 1.0e-15:
        raise RuntimeError(
            f"Step-2 subdivision failed to satisfy max increment: bound={bound!r} > requested={req!r}")
    return {
        "step2_num_increments_base": base,
        "step2_num_increments": n_eff,
        "step2_max_u2_increment_mm_requested": req,
        "step2_max_amplitude_slope_per_time": float(max_slope),
        "step2_max_u2_increment_mm_bound": float(bound),
        "step2_increment_subdivision_enforced": bool(req is not None),
        "step2_increment_subdivision_satisfied": bool(req is None or bound <= req + 1.0e-15),
    }


def plan_step2_inc_limit(cyc_cfg: Dict[str, Any], u2_hold: float, u2_target: float,
                         step2_num_increments: int,
                         max_u2_increment_mm: Optional[float]) -> Dict[str, Any]:
    policy = cyc_cfg.get("step2_inc_limit") or {}
    factor = float(policy.get("safety_factor", 1.25))
    margin = int(policy.get("safety_margin", 100))
    minimum = int(policy.get("minimum", 200))
    if factor < 1.0 or margin < 0 or minimum < 1:
        raise ValueError("invalid step2_inc_limit policy")
    required_advance = 0
    required_amplitude = 0
    if max_u2_increment_mm is not None and float(max_u2_increment_mm) > 0.0:
        req = float(max_u2_increment_mm)
        advance = abs(float(u2_target) - float(u2_hold))
        required_advance = int(math.ceil(advance / req - 1.0e-12)) if advance > 0.0 else 1
        table = step2_amplitude_table(cyc_cfg, u2_hold, u2_target)
        max_slope = _max_piecewise_linear_slope(table)
        required_amplitude = int(math.ceil(abs(float(u2_target)) * max_slope / req - 1.0e-12))
    base_required = max(int(step2_num_increments), required_advance, required_amplitude, 1)
    limit = max(minimum, int(math.ceil(base_required * factor)) + margin)
    return {
        "step2_inc_limit": int(limit),
        "step2_inc_limit_required": int(base_required),
        "step2_inc_limit_required_advance": int(required_advance),
        "step2_inc_limit_required_amplitude": int(required_amplitude),
        "step2_inc_limit_safety_factor": factor,
        "step2_inc_limit_safety_margin": int(margin),
        "step2_inc_limit_minimum": int(minimum),
        "step2_inc_limit_policy": "max(minimum, ceil(max(num_increments,ceil(|advance|/max_du2),ceil(|u2_target|*max_amp_slope/max_du2))*safety_factor)+safety_margin)",
    }


def write_cycle_deck(adir: Path, cfg: Dict[str, Any], tr_state: aic.CommittedState, *,
                     job_base: str, deck_name: str, u2_hold: float, u2_target: float,
                     step2_num_increments: int, step1_line_search: bool,
                     step2_line_search: bool, step2_extrapolation: str,
                     bc_collar_nodes: Optional[Sequence[int]] = None,
                     damage_pinned_nodes: Optional[Sequence[int]] = None,
                     step1_time_inc_controls: Optional[Sequence[int]] = None) -> Dict[str, Any]:
    """Deck text mirrors build_c2_c01_conforming_package.build_conforming_cycle_packages
    (EXP_V5_R2 header, CONST_HOLD Step-1 Hold, monotonic *STATIC Step-2 Advance; supports
    Case 3 pin-hole pull BCs via geometry.rp_coords_mm and geometry.fix_bottom_u1_all)."""
    deck_path = adir / deck_name
    geom = cfg.get("geometry") or {}
    rp_raw = geom.get("rp_coords_mm", [0.5, 1.0])
    rp_coords = (float(rp_raw[0]), float(rp_raw[1]))
    fix_bottom_u1_all = bool(geom.get("fix_bottom_u1_all", False))
    sdb.write_3layer_exp_v5_deck(
        deck_path,
        tr_state.mesh.nodes, tr_state.mesh.quads, tr_state.mesh.tris,
        bottom_nids=sorted(tr_state.mesh.n_bottom),
        top_nids=sorted(tr_state.mesh.n_top),
        pin_nid=min(tr_state.mesh.n_pin),
        rp_coords=rp_coords,
        l0_mm=float(cfg["l0_mm"]),
        gc_kn_mm=float(cfg["material"]["gc_kn_mm"]),
        e_gpa=float(cfg["material"]["E_gpa"]),
        nu=float(cfg["material"]["nu"]),
        k_res=float(cfg["material"]["k_res"]),
        fix_top_u1=True,
        hanging_ties=[],
        d_by_nid=tr_state.d_node,
        gp_h_by_elem=tr_state.gp_h,
        step_mode="HOLD_AND_RIKS",
        u2_step1=float(u2_hold),
        u2_step2=float(u2_target),
        job_label=job_base,
        include_nodal_phase_output=True,
        output_freq_step2=1,
    )
    raw_txt = deck_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    raw_txt = raw_txt.replace(
        "** Abaqus Input Deck - EXP_V5 (457CBAA0) Shared Method C\n",
        "** Abaqus Input Deck - EXP_V5_R2 (C1 Regime B, 3DCE168B) Conforming Method C\n",
        1,
    )
    raw_txt = raw_txt.replace(
        f"*HEADING\nEXP_V5 Method C {job_base}\n",
        f"*HEADING\nEXP_V5_R2 Method C {job_base}\n",
        1,
    )
    cyc_cfg = cfg.get("cycle") or {}
    subdivision = plan_step2_subdivision(
        cyc_cfg, u2_hold, u2_target, step2_num_increments,
        cyc_cfg.get("step2_max_u2_increment_mm"),
    )
    step2_num_increments = int(subdivision["step2_num_increments"])
    inc_plan = plan_step2_inc_limit(
        cyc_cfg, u2_hold, u2_target, step2_num_increments,
        cyc_cfg.get("step2_max_u2_increment_mm"),
    )
    step2_inc_limit = int(inc_plan["step2_inc_limit"])
    step2_dt = 1.0 / float(step2_num_increments)
    extrap_kw = f", EXTRAPOLATION={step2_extrapolation}" if step2_extrapolation else ""
    ramp = str(cyc_cfg.get("step2_ramp", "linear"))
    n_ramp_pts = max(5, int(cyc_cfg.get("cosine_ramp_points", 25)))
    collar_nodes = sorted(set(int(n) for n in (bc_collar_nodes or [])))
    pinned_nodes = sorted(set(int(n) for n in (damage_pinned_nodes or [])) - set(collar_nodes))
    amp_extra: List[str] = []
    if ramp in ("cosine", "linear_hold"):
        amp_extra.append("*AMPLITUDE, NAME=AMP_ADVANCE_COSINE, DEFINITION=TABULAR")
        # *BOUNDARY multiplies the total prescribed value by the amplitude; start
        # the table at u2_hold/u2_target so Step-2 continues from the hold value
        # instead of dropping to zero, then follow a cosine ramp to u2_target.
        for t_i, amp_val in step2_amplitude_table(cyc_cfg, u2_hold, u2_target):
            amp_extra.append(f"{t_i:.10f}, {amp_val:.12f}")
    else:
        amp_extra.append("*AMPLITUDE, NAME=AMP_ADVANCE_COSINE, DEFINITION=TABULAR")
        amp_extra.append("0.0, 0.0, 1.0, 1.0")
    step2_bc: List[str] = []
    if collar_nodes:
        step2_bc.extend(["*BOUNDARY, OP=MOD", "N_BC_COLLAR, 3, 3, 0.0"])
    if pinned_nodes:
        step2_bc.extend([
            "*BOUNDARY, OP=MOD, AMPLITUDE=CONST_HOLD",
            "N_DAMAGE_PINNED, 3, 3, 1.0",
        ])
    if ramp in ("cosine", "linear_hold"):
        step2_bc.extend([
            "*BOUNDARY, OP=MOD, AMPLITUDE=AMP_ADVANCE_COSINE",
            f"N_RP, 2, 2, {float(u2_target):.12f}",
        ])
    else:
        step2_bc.extend([
            "*BOUNDARY, OP=MOD",
            f"N_RP, 2, 2, {float(u2_target):.12f}",
        ])
    step2_lines = [
        f"*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC={step2_inc_limit}{extrap_kw}",
        "*STATIC",
        f"{step2_dt}, 1.0, 1.0e-10, {step2_dt}",
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
        "20, 20, 25, 35, 30, 4, 50, 10",
        "*CONTROLS, PARAMETERS=LINE SEARCH",
        ("4" if step2_line_search else "0"),
    ] + step2_bc + [
        "*RESTART, WRITE, FREQUENCY=5",
        "*OUTPUT, FIELD, FREQUENCY=1",
        "*NODE OUTPUT, NSET=N_RP",
        "U, RF",
        "*NODE OUTPUT, NSET=N_BOTTOM",
        "RF",
        "*NODE OUTPUT, NSET=N_PHYS",
        "U, UR",
        "*ELEMENT OUTPUT, ELSET=umatelem",
        "S, MISESERI, MISESAVG, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP",
        "U2, RF2",
        "*NODE PRINT, FREQ=1, NSET=N_PHYS",
        "U1, U2, U3",
        "*END STEP",
        "",
    ]
    bc_lines = (
        ["N_BOTTOM, 1, 1, 0.0", "N_BOTTOM, 2, 2, 0.0"]
        if fix_bottom_u1_all
        else ["N_BOTTOM, 2, 2, 0.0"]
    )
    if collar_nodes:
        bc_lines.append("N_BC_COLLAR, 3, 3, 0.0")
    hold_bc_lines = ["N_DAMAGE_PINNED, 3, 3, 1.0"] if pinned_nodes else []
    s1_ctrl_vals = tuple(int(v) for v in (
        step1_time_inc_controls if step1_time_inc_controls is not None
        else (20, 20, 25, 35, 30, 4, 50, 10)
    ))
    if len(s1_ctrl_vals) != 8 or any(v < 1 for v in s1_ctrl_vals):
        raise ValueError(f"step1_time_inc_controls must be 8 positive ints, got {s1_ctrl_vals!r}")
    s1_ctrl_line = ", ".join(str(v) for v in s1_ctrl_vals)
    new_steps = "\n".join([
        "*AMPLITUDE, NAME=CONST_HOLD",
        "0.0, 1.0, 1.0, 1.0",
    ] + amp_extra + [
        "*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=200",
        "*STATIC",
        "0.1, 1.0, 1.0e-9, 0.1",
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
        s1_ctrl_line,
        "*CONTROLS, PARAMETERS=LINE SEARCH",
        ("4" if step1_line_search else "0"),
        "*BOUNDARY",
    ] + bc_lines + [
        "N_PIN, 1, 1, 0.0",
        "N_TOP, 1, 1, 0.0",
        "N_RP, 1, 1, 0.0",
        "*BOUNDARY, AMPLITUDE=CONST_HOLD",
    ] + hold_bc_lines + [
        f"N_RP, 2, 2, {float(u2_hold):.12f}",
        "*RESTART, WRITE, FREQUENCY=1",
        "*OUTPUT, FIELD, FREQUENCY=1",
        "*NODE OUTPUT, NSET=N_RP",
        "U, RF",
        "*NODE OUTPUT, NSET=N_BOTTOM",
        "RF",
        "*NODE OUTPUT, NSET=N_PHYS",
        "U, UR",
        "*ELEMENT OUTPUT, ELSET=umatelem",
        "S, MISESERI, MISESAVG, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP",
        "U2, RF2",
        "*NODE PRINT, FREQ=1, NSET=N_PHYS",
        "U1, U2, U3",
        "*END STEP",
    ] + step2_lines)
    anchor = "*AMPLITUDE, NAME=CONST_HOLD\n"
    if anchor not in raw_txt:
        raise RuntimeError("write_3layer_exp_v5_deck output missing CONST_HOLD anchor")
    inject_parts: List[str] = []
    if collar_nodes:
        nset_lines = ["*NSET, NSET=N_BC_COLLAR"]
        for i in range(0, len(collar_nodes), 16):
            nset_lines.append(", ".join(str(n) for n in collar_nodes[i:i + 16]))
        inject_parts.append("\n".join(nset_lines) + "\n")
    if pinned_nodes:
        nset_lines = ["*NSET, NSET=N_DAMAGE_PINNED"]
        for i in range(0, len(pinned_nodes), 16):
            nset_lines.append(", ".join(str(n) for n in pinned_nodes[i:i + 16]))
        inject_parts.append("\n".join(nset_lines) + "\n")
    inject = "".join(inject_parts)
    deck_txt = raw_txt[:raw_txt.index(anchor)] + inject + new_steps
    _write_lf(deck_path, deck_txt)
    deck_sha_low = core.sha256_lower_text(deck_txt.replace("\r\n", "\n"))
    return {
        "deck_path": deck_path,
        "deck_name": deck_name,
        "deck_sha256_lower": deck_sha_low,
        "deck_sha256_upper": deck_sha_low.upper(),
        "deck_stats": {
            "n_nodes": len(tr_state.mesh.nodes),
            "n_quads": len(tr_state.mesh.quads),
            "n_tris": len(tr_state.mesh.tris),
            "n_phys": len(tr_state.mesh.quads) + len(tr_state.mesh.tris),
            "step2_dt": step2_dt,
            "step2_num_increments": int(step2_num_increments),
            "step2_inc_limit": int(step2_inc_limit),
            "step2_inc_limit_plan": dict(inc_plan),
            "step2_subdivision": dict(subdivision),
            "step1_line_search": bool(step1_line_search),
            "step1_time_inc_controls": list(s1_ctrl_vals),
            "step2_line_search": bool(step2_line_search),
            "step2_extrapolation": step2_extrapolation,
            "step2_ramp": ramp,
            "step2_settle_frac": float((cfg.get("cycle") or {}).get("step2_settle_frac", 0.0) or 0.0),
            "cosine_ramp_points": int(n_ramp_pts) if ramp == "cosine" else None,
            "bc_collar_enabled": bool(collar_nodes),
            "bc_collar_node_count": len(collar_nodes),
            "damage_pinned_enabled": bool(pinned_nodes),
            "damage_pinned_node_count": len(pinned_nodes),
            "u2_hold_mm": float(u2_hold),
            "u2_target_mm": float(u2_target),
            "rp_coords_mm": [rp_coords[0], rp_coords[1]],
            "fix_bottom_u1_all": bool(fix_bottom_u1_all),
        },
    }


# ---- Output parsers / cutoff selection / state loader -----------------------------
def read_dat_and_odb(adir: Path, job: str) -> Tuple[Dict[Tuple[int, int], Dict[str, Any]], Dict[str, Any]]:
    dat_path = adir / f"{job}.dat"
    if not dat_path.is_file():
        dat_path = next(adir.glob("*.dat"))
    dat_incs = g0a.parse_dat_increments(dat_path)
    odb_gz = adir / "odb_extract.json.gz"
    if not odb_gz.is_file():
        raise FileNotFoundError(f"missing {odb_gz}")
    odb = json.loads(gzip.decompress(odb_gz.read_bytes()))
    return dat_incs, odb


def write_increment_rf_u_csv(adir: Path, dat_incs: Dict[Tuple[int, int], Dict[str, Any]]
                             ) -> Tuple[Optional[Path], List[Tuple[int, int, float, float]]]:
    """Write RF2-u2 at every parsed DAT increment of an attempt (generic, all cases)."""
    rows: List[Tuple[int, int, float, float]] = []
    for (si, inc) in sorted(dat_incs.keys(), key=lambda k: (int(k[0]), int(k[1]))):
        rec = dat_incs[(si, inc)] or {}
        rp = rec.get("rp") or {}
        u2 = rp.get("u2")
        rf2 = rp.get("rf2")
        if u2 is None or rf2 is None:
            continue
        rows.append((int(si), int(inc), float(u2), float(rf2)))
    if not rows:
        return None, rows
    adir = Path(adir)
    path = adir / "rf_u_increments.csv"
    lines = ["step,increment,u2_mm,rf2_kN"]
    for si, inc, u2, rf2 in rows:
        lines.append(f"{si},{inc},{u2:.15g},{rf2:.15g}")
    _write_lf(path, "\n".join(lines) + "\n")
    return path, rows


def select_coarse_cutoff_from_dat(dat_incs: Dict[Tuple[int, int], Dict[str, Any]],
                                  cfg: Dict[str, Any]) -> Tuple[int, int]:
    rule_cfg = cfg["coarse_donor"]["causal_cutoff"]
    rule = str(rule_cfg.get("rule", "max_d_threshold"))
    fallback = str(rule_cfg.get("fallback", "last_frame"))
    cands: List[Tuple[int, int, float]] = []
    for (si, inc), rec in dat_incs.items():
        if int(inc) <= 0:
            continue
        phys = rec.get("phys") or {}
        if not phys:
            continue
        max_d = max(float(v[2]) for v in phys.values())
        cands.append((int(si), int(inc), max_d))
    cands.sort()
    if not cands:
        raise RuntimeError("no coarse-donor DAT cutoff candidates (missing N_PHYS frames)")
    if rule == "last_frame":
        return cands[-1][0], cands[-1][1]
    if rule == "max_d_threshold":
        thr = float(rule_cfg.get("threshold"))
        hit = next((c for c in cands if c[2] >= thr - 1e-12), None)
        if hit is not None:
            return hit[0], hit[1]
        if fallback == "last_frame":
            return cands[-1][0], cands[-1][1]
        raise RuntimeError(f"max_d_threshold {thr} never reached and fallback={fallback!r}")
    raise ValueError(f"Unknown causal_cutoff rule {rule!r}")


def find_odb_frame(odb: Dict[str, Any], step_1based: int, inc: int) -> Dict[str, Any]:
    for si, st in enumerate(odb.get("steps", []), start=1):
        if si != step_1based:
            continue
        for fr in st.get("frames", []):
            if int(fr.get("increment", -1)) == int(inc):
                return fr
    raise ValueError(f"ODB frame not found for step={step_1based} inc={inc}")


def select_latest_mutually_complete_frame(
    dat_incs: Dict[Tuple[int, int], Dict[str, Any]],
    odb: Dict[str, Any],
    *,
    min_step: int = 2,
    expected_min_phys: int = 1,
) -> Optional[Tuple[int, int, Dict[str, Any]]]:
    """Return highest (step_1based, inc, odb_frame) mutually complete in ODB & DAT.

    Handles clean stop-and-accept mid-run termination where trailing .dat lines
    may be truncated or the latest .odb frame may not have finished flushing to .dat.
    Requires valid SDV1 & SDV2 in the ODB frame and non-empty RP u2/rf2 + phys in DAT.
    """
    best: Optional[Tuple[int, int, Dict[str, Any]]] = None
    for si, st in enumerate(odb.get("steps", []), start=1):
        if si < int(min_step):
            continue
        for fr in st.get("frames", []):
            inc = int(fr.get("increment", -1))
            if inc <= 0:
                continue
            sdvs = fr.get("sdvs") or {}
            if not sdvs.get("SDV1") or not sdvs.get("SDV2"):
                continue
            rec = dat_incs.get((si, inc))
            if not isinstance(rec, dict):
                continue
            rp = rec.get("rp") or {}
            if rp.get("u2") is None or rp.get("rf2") is None:
                continue
            phys = rec.get("phys") or {}
            if len(phys) < int(expected_min_phys):
                continue
            if best is None or (si, inc) > (best[0], best[1]):
                best = (int(si), int(inc), fr)
    return best


def select_causal_cutoff(dat_incs: Dict[Tuple[int, int], Dict[str, Any]], odb: Dict[str, Any],
                         cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Pick a strictly causal donor cutoff frame from the chronological coarse run."""
    rule_cfg = cfg["coarse_donor"]["causal_cutoff"]
    rule = str(rule_cfg.get("rule", "max_d_threshold"))
    fallback = str(rule_cfg.get("fallback", "last_frame"))
    threshold = rule_cfg.get("threshold")
    cands: List[Dict[str, Any]] = []
    for si, st in enumerate(odb.get("steps", []), start=1):
        for fr in st.get("frames", []):
            inc = int(fr.get("increment", 0))
            if inc <= 0:
                continue
            rec = dat_incs.get((si, inc))
            if rec is None:
                continue
            phys = rec.get("phys") or {}
            if not phys:
                continue
            max_d = max(float(v[2]) for v in phys.values())
            cands.append({
                "step": si, "inc": inc, "frame_value": float(fr.get("frame_value", 0.0)),
                "max_d": max_d, "u2_mm": float(rec["rp"]["u2"]), "rf2_kN": float(rec["rp"]["rf2"]),
                "frame": fr, "rec": rec,
            })
    cands.sort(key=lambda c: (c["step"], c["inc"]))
    if not cands:
        raise RuntimeError("no causal cutoff candidates (missing DAT N_PHYS frames)")
    used_rule = rule
    trigger_value: Optional[float] = None
    if rule == "last_frame":
        sel = cands[-1]
        used_rule = "last_frame"
    elif rule == "max_d_threshold":
        trigger_value = float(threshold)
        sel = next((c for c in cands if c["max_d"] >= trigger_value - 1e-12), None)
        if sel is None:
            if fallback != "last_frame":
                raise RuntimeError(f"max_d_threshold {trigger_value} never reached and fallback={fallback!r}")
            sel = cands[-1]
            used_rule = "max_d_threshold_fallback_last_frame"
    else:
        raise ValueError(f"Unknown causal_cutoff rule {rule!r}")
    return {
        "step": int(sel["step"]), "inc": int(sel["inc"]),
        "cutoff_t": float(sel["frame_value"]), "cutoff_rule": used_rule,
        "cutoff_max_d": float(sel["max_d"]), "cutoff_trigger_value": trigger_value,
        "u2_mm": float(sel["u2_mm"]), "rf2_kN": float(sel["rf2_kN"]),
        "frame": sel["frame"], "rec": sel["rec"],
    }


def compute_rollback_donor_inc(donor_summary: Dict[str, Any], halving_level: int) -> Optional[Tuple[int, int]]:
    """V7 monotonic rollback: donor step-back is disabled.

    The retry must hold the accepted donor end state (u2_hold = accepted donor u2) and
    advance by advance_mm/2^h (the driver already halves advance_mm). Stepping the donor
    state back to an earlier Step-2 increment put u2_hold below the accepted donor end,
    producing non-monotonic retries. Return None unconditionally so the terminal donor
    end state is loaded.
    """
    del donor_summary, halving_level
    return None


def _dat_phys_nodal(phys: Dict[Any, Any], nodes: Dict[int, Tuple[float, float]]
                    ) -> Tuple[Dict[int, Tuple[float, float]], Dict[int, float]]:
    """Convert DAT N_PHYS records to nodal u/d, defaulting omitted nodes to zero.

    Abaqus omits a node from *NODE PRINT when all its active DOFs are constrained
    (e.g. N_PIN + N_BOTTOM + BC-collar DOF3 all fixed). Those omitted nodes have
    zero displacement/damage.
    """
    u: Dict[int, Tuple[float, float]] = {int(n): (0.0, 0.0) for n in nodes}
    d: Dict[int, float] = {int(n): 0.0 for n in nodes}
    for n, v in (phys or {}).items():
        ni = int(n)
        if ni in u:
            u[ni] = (float(v[0]), float(v[1]))
            d[ni] = max(0.0, min(1.0, float(v[2])))
    return u, d


def _step2_u2_diagnostics(dat_incs: Dict[Tuple[int, int], Dict[str, Any]],
                          hold_u2_mm: float) -> Dict[str, Any]:
    """Summarize Step-2 RP U2 monotonicity from parsed DAT increments."""
    pts: List[Tuple[int, float]] = []
    for (st_i, inc_i), rec in dat_incs.items():
        if int(st_i) != 2:
            continue
        rp = rec.get("rp") or {}
        if rp.get("u2") is None:
            continue
        pts.append((int(inc_i), float(rp["u2"])))
    pts.sort()
    vals = [v for _, v in pts]
    if not vals:
        return {"u2_step2_first_mm": None, "u2_step2_min_mm": None,
                "u2_step2_drop_mm": None, "u2_step2_monotonic": None}
    running_max = float(hold_u2_mm)
    max_drop = 0.0
    for v in vals:
        max_drop = max(max_drop, running_max - v)
        running_max = max(running_max, v)
    tol = 1.0e-9
    seq = [float(hold_u2_mm)] + vals
    monotonic = all(b >= a - tol for a, b in zip(seq, seq[1:]))
    return {
        "u2_step2_first_mm": vals[0],
        "u2_step2_min_mm": min(vals),
        "u2_step2_drop_mm": max(0.0, max_drop),
        "u2_step2_monotonic": bool(monotonic),
    }


def load_state_from_outputs(inp_path: Path, ev_dir: Path, cfg: Dict[str, Any], *, step: int, inc: int,
                            source_job_id: str, attempt_id: str,
                            preloaded: Optional[Tuple[Dict[Tuple[int, int], Dict[str, Any]], Dict[str, Any]]] = None
                            ) -> Tuple[aic.CommittedState, Dict[str, Any]]:
    """Generic donor-state loader (same fields as recorded cycle builders)."""
    mesh_raw = _parse_mesh_for_cfg(inp_path, cfg)
    nodes = mesh_raw["nodes"]; quads = mesh_raw["quads"]; tris = mesh_raw["tris"]
    nphys = len(quads) + len(tris)
    if preloaded is not None:
        dat_incs, odb = preloaded
    else:
        dat_incs, odb = read_dat_and_odb(ev_dir, source_job_id)
    frame = find_odb_frame(odb, step, inc)
    if (step, inc) not in dat_incs:
        raise ValueError(f"DAT missing increment ({step},{inc})")
    d_rec = dat_incs[(step, inc)]
    dat_u, d_node = _dat_phys_nodal(d_rec.get("phys") or {}, nodes)
    u2_mm = float(d_rec["rp"]["u2"])
    dat_rf2 = float(d_rec["rp"]["rf2"])

    gp_h: Dict[Tuple[int, int], float] = {}
    labels = [int(r[0]) for r in frame["sdvs"]["SDV2"]]
    dummy_offset = 0 if (not labels or max(labels) <= nphys) else 2 * nphys
    for row in frame["sdvs"]["SDV2"]:
        eid = int(row[0]) - dummy_offset
        gp = int(row[1])
        val = max(0.0, float(row[2]))
        if eid in quads and 1 <= gp <= 4:
            gp_h[(eid, gp)] = val
        elif eid in tris and gp == 1:
            gp_h[(eid, 1)] = val
    if len(gp_h) != 4 * len(quads) + len(tris):
        raise ValueError(f"gp_h count {len(gp_h)} != {4 * len(quads) + len(tris)} (offset={dummy_offset})")

    d_elem: Dict[int, float] = {}
    for eid, conn in quads.items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 4.0
    for eid, conn in tris.items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 3.0

    mesh_model = aic.MeshModel(
        nodes=nodes, quads=quads, tris=tris,
        n_top=set(mesh_raw["n_top"]), n_bottom=set(mesh_raw["n_bottom"]), n_pin=set(mesh_raw["n_pin"]),
        elem_levels={eid: 0 for eid in list(quads) + list(tris)},
        parent_map={}, hanging_ties=[],
        slit_y=float(cfg["geometry"]["slit_y"]), slit_a0=float(cfg["geometry"]["slit_a0"]),
    )
    mech = cand.compute_receiver_gp_mechanics_and_energies(
        receiver_mesh=itd2._mesh_to_transfer_dict(mesh_model),
        u_nodal=dat_u, d_nodal=d_node,
        E_GPa=osh.E_GPA, nu=osh.NU, Gc=float(cfg["material"]["gc_kn_mm"]),
        l0=float(cfg["l0_mm"]), k_res=osh.K_RES,
    )
    k_donor = sixg.assemble_mixed_mech_K_sparse(mesh_raw, d_elem_by_eid=d_elem)
    nn = len(nodes)
    u_vec = np.zeros(2 * nn, dtype=float)
    for nid, (u1, u2) in dat_u.items():
        u_vec[2 * (nid - 1)] = u1
        u_vec[2 * (nid - 1) + 1] = u2
    f_donor = k_donor @ u_vec
    rf2_top_disc = float(sum(f_donor[2 * (n - 1) + 1] for n in mesh_raw["n_top"]))
    rf2_bot_disc = float(sum(f_donor[2 * (n - 1) + 1] for n in mesh_raw["n_bottom"]))
    st = aic.CommittedState(
        ext_step=int(inc), remesh_cycle=0, u_ext_mm=u2_mm,
        u_disp=dat_u, d_node=d_node, d_elem=d_elem, gp_h=gp_h,
        d_lb=dict(d_node), d_ub={n: 1.0 for n in d_node},
        rf2_kN=rf2_top_disc, rf2_top_kN=rf2_top_disc, rf2_bot_kN=rf2_bot_disc,
        e_elastic_kNmm=float(mech["elastic_energy_degraded"]),
        e_fracture_kNmm=float(mech["fracture_energy_at2"]),
        mesh=mesh_model, cumulative_internal_incs=int(inc),
        cumulative_internal_iters=0, cumulative_internal_cutbacks=0,
    )
    meta = {
        "source_job_id": source_job_id,
        "attempt_id": attempt_id,
        "causal_prefix_step": int(step),
        "causal_prefix_inc": int(inc),
        "causal_prefix_t": float(frame.get("frame_value", 0.0)),
        "u2_mm": u2_mm,
        "dat_rp_rf2_kN": dat_rf2,
        "discrete_rf2_top_kN": rf2_top_disc,
        "discrete_rf2_bot_kN": rf2_bot_disc,
        "donor_max_d": float(max(d_node.values())),
        "donor_e_elastic_kNmm": float(mech["elastic_energy_degraded"]),
        "donor_e_fracture_kNmm": float(mech["fracture_energy_at2"]),
        "elems": nphys, "q4": len(quads), "t3": len(tris), "n_nodes": nn,
    }
    return st, meta


def _state_summary_from_committed(st: aic.CommittedState, meta: Dict[str, Any], *, attempt_id: str,
                                  label: str, inp_rel: str, ev_rel: str,
                                  loader: Dict[str, Any]) -> Dict[str, Any]:
    tip_x, tip_y, _max_d = _state_tip(st)
    return {
        "attempt_id": attempt_id,
        "label": label,
        "u2_mm": float(meta["u2_mm"]),
        "rf2_kN": float(meta["dat_rp_rf2_kN"]),
        "e_elastic_kNmm": float(meta["donor_e_elastic_kNmm"]),
        "e_fracture_kNmm": float(meta["donor_e_fracture_kNmm"]),
        "max_d": float(meta["donor_max_d"]),
        "elems": int(meta["elems"]), "q4": int(meta["q4"]), "t3": int(meta["t3"]),
        "n_nodes": int(meta["n_nodes"]),
        "hanging_ties": 0,
        "tip_x_mm": tip_x,
        "tip_y_mm": tip_y,
        "inp_rel": inp_rel,
        "ev_rel": ev_rel,
        "state_loader": loader,
    }


# ---- Adaptive refinement / transfer strategies ------------------------------------
def _elem_area(mesh: aic.MeshModel, eid: int) -> float:
    conn = mesh.quads.get(eid) or mesh.tris.get(eid)
    if not conn:
        return 0.0
    return abs(float(cgr._signed_area([mesh.nodes[n] for n in conn])))


def element_char_size_mm(mesh: aic.MeshModel, eid: int) -> float:
    """Characteristic element size h = sqrt(area) in mm."""
    return math.sqrt(max(_elem_area(mesh, eid), 0.0))


def _elem_centroid(mesh: aic.MeshModel, eid: int) -> Tuple[float, float]:
    conn = mesh.quads.get(eid) or mesh.tris.get(eid) or ()
    if not conn:
        return (0.0, 0.0)
    return (sum(mesh.nodes[n][0] for n in conn) / float(len(conn)),
            sum(mesh.nodes[n][1] for n in conn) / float(len(conn)))


def compute_d_ge_threshold_components(nodes: Dict[int, Tuple[float, float]],
                                      quads: Dict[int, List[int]], tris: Dict[int, List[int]],
                                      d_node: Dict[int, float], d_elem: Optional[Dict[int, float]] = None,
                                      threshold: float = 0.5) -> List[Dict[str, Any]]:
    """Connected components of high-damage nodes through high-damage elements."""
    hi = {n: float(v) for n, v in d_node.items() if float(v) >= threshold and n in nodes}
    if not hi:
        return []
    de = d_elem or {}
    adj = {n: set() for n in hi}
    for eid, conn in list(quads.items()) + list(tris.items()):
        if float(de.get(eid, 0.0) or 0.0) >= threshold or all(int(i) in hi for i in conn):
            g = [int(i) for i in conn if int(i) in adj]
            for a in g:
                for b in g:
                    if b != a:
                        adj[a].add(b)
    seen = set(); comps = []
    for n in sorted(adj):
        if n in seen:
            continue
        stack = [n]; seen.add(n); comp = []
        while stack:
            u = stack.pop(); comp.append(u)
            for v in adj[u]:
                if v not in seen:
                    seen.add(v); stack.append(v)
        xs = [nodes[i][0] for i in comp]; ys = [nodes[i][1] for i in comp]
        nt = max(comp, key=lambda i: nodes[i][0])
        comps.append({
            "node_count": len(comp),
            "bbox_mm": [float(min(xs)), float(max(xs)), float(min(ys)), float(max(ys))],
            "max_x_tip_xy_mm": [float(nodes[nt][0]), float(nodes[nt][1])],
            "peak_d": float(max(hi[i] for i in comp)),
        })
    comps.sort(key=lambda c: (-int(c["node_count"]), float(c["bbox_mm"][0])))
    return comps


def _state_tip(st: aic.CommittedState) -> Tuple[float, float, Optional[float]]:
    """Measured crack tip (d>=0.5 max-x node, else max-d node) + tip x/y/max_d."""
    mesh = st.mesh
    d = st.d_node
    if not d:
        return (None, None, None)
    thr = 0.5
    hi = [(val, n) for n, val in d.items() if float(val) >= thr]
    if hi:
        _, ntip = max(hi, key=lambda t: mesh.nodes[t[1]][0])
    else:
        ntip = max(d, key=lambda n: d[n])
    return (float(mesh.nodes[ntip][0]), float(mesh.nodes[ntip][1]), float(max(d.values())))


def _corridor_cfg(cfg: Dict[str, Any], prefix: str) -> Dict[str, Any]:
    ref = (cfg.get("cycle") or {}).get("refinement") or {}
    if prefix == "red_green":
        src = (ref.get("red_green") or {}).get("corridor")
        if isinstance(src, dict):
            return src
    if isinstance(ref.get("cavity"), dict):
        return ref["cavity"]
    return {}


def detect_damage_hotspots(donor_st: aic.CommittedState, cfg: Dict[str, Any], cycle: int) -> Dict[str, Any]:
    """Detect separated d>=threshold damage hotspots (connected on mesh), each with its own disc/guard metadata."""
    ref = (cfg.get("cycle") or {}).get("refinement") or {}
    mh = ref.get("multi_hotspot") or {}
    l0 = float(cfg["l0_mm"])
    d_thresh = float(mh.get("damage_node_threshold", 0.30))
    radius = float(mh.get("disc_radius_l0_mult", 4.0)) * l0
    guard_margin_l0 = float(mh.get("guard_margin_l0_mult", 2.0))
    refine_radius = radius + guard_margin_l0 * l0
    min_nodes = int(mh.get("min_hotspot_nodes", 1))
    out: Dict[str, Any] = {
        "enabled": bool(mh.get("enabled", False)), "cycle": int(cycle),
        "damage_node_threshold": d_thresh, "disc_radius_l0_mult": float(mh.get("disc_radius_l0_mult", 4.0)),
        "guard_margin_l0_mult": guard_margin_l0,
        "disc_radius_mm": float(radius), "refine_radius_mm": float(refine_radius), "hotspots": [],
        "_node_centers": [], "_refine_ref": None,
    }
    if not out["enabled"]:
        return out
    m = donor_st.mesh
    good = {int(n) for n, d in donor_st.d_node.items()
            if float(d) >= d_thresh and int(n) in m.nodes}
    if not good:
        return out
    adj: Dict[int, Set[int]] = {n: set() for n in good}
    for conn in list(m.quads.values()) + list(m.tris.values()):
        ids = [int(n) for n in conn if int(n) in good]
        for a in ids:
            for b in ids:
                if a != b:
                    adj[a].add(b)
    seen: Set[int] = set()
    comps: List[List[int]] = []
    for n in sorted(good):
        if n in seen:
            continue
        stack = [n]; seen.add(n); comp = []
        while stack:
            u = stack.pop(); comp.append(u)
            for v in adj[u]:
                if v not in seen:
                    seen.add(v); stack.append(v)
        if len(comp) >= min_nodes:
            comps.append(sorted(comp))
    guard = cfg.get("path_ahead_guard") or {}
    max_ahead = float(guard.get("max_ahead_mm", 4.0 * l0))
    all_centers: List[Tuple[float, float]] = []
    hotspots = []
    for idx, comp in enumerate(comps):
        pts = [(float(m.nodes[n][0]), float(m.nodes[n][1]), float(donor_st.d_node[n])) for n in comp]
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        peak = max(pts, key=lambda p: p[2])
        front = max(pts, key=lambda p: (p[0], p[2]))
        centers = [(p[0], p[1]) for p in pts]
        all_centers.extend(centers)
        hotspots.append({
            "id": idx, "node_count": len(comp),
            "bbox_mm": [min(xs), max(xs), min(ys), max(ys)],
            "centroid_mm": [sum(xs) / len(xs), sum(ys) / len(ys)],
            "peak_d": peak[2], "peak_xy_mm": [peak[0], peak[1]],
            "front_x_mm": front[0], "front_xy_mm": [front[0], front[1]],
            "disc_radius_mm": float(radius), "max_ahead_mm": float(max_ahead),
            "_centers": centers,
        })
    hotspots.sort(key=lambda h: (h["centroid_mm"][0], h["centroid_mm"][1]))
    for i, h in enumerate(hotspots):
        h["id"] = i
    out["hotspots"] = [{k: v for k, v in h.items() if not k.startswith("_")} for h in hotspots]
    out["_hotspot_data"] = hotspots
    out["_node_centers"] = all_centers
    return out


def v1_3_locality_cfg(cfg: Dict[str, Any]) -> Dict[str, Any]:
    rr = (((cfg.get("cycle") or {}).get("refinement") or {}).get("reduced_refinement") or {})
    return rr.get("locality_v1_3") or {}


def v1_3_locality_enabled(cfg: Dict[str, Any]) -> bool:
    return bool(v1_3_locality_cfg(cfg).get("enabled", False))


def v1_3_mesh_area_mm2(ref_out: Dict[str, Any]) -> float:
    nodes = ref_out.get("nodes") or {}
    total = 0.0
    for conn in list((ref_out.get("quads") or {}).values()) + list((ref_out.get("tris") or {}).values()):
        pts = [nodes[int(n)] for n in conn if int(n) in nodes]
        if len(pts) >= 3:
            total += abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                             for i in range(len(pts)))) / 2.0
    return float(total)


def v1_3_refined_area_mm2(mesh: aic.MeshModel, model: Dict[str, Any]) -> float:
    total = 0.0
    for eid in list(mesh.quads) + list(mesh.tris):
        cx, cy = _elem_centroid(mesh, eid)
        q = reduced_refinement_query(model, cx, cy)
        if q.get("target_h_mm") is not None:
            total += _elem_area(mesh, eid)
    return float(total)


def v1_3_guard_remedy_map(reasons: Sequence[str]) -> List[Dict[str, str]]:
    """Audit invariant: every guard/headroom rejection maps to a receiver remedy capable of fixing it."""
    out: List[Dict[str, str]] = []
    rules = [
        ("V1_1_START_HEADROOM_UNSATISFIED", "V1_3_DIRECTIONAL_SECTOR_ENLARGEMENT_TOWARD_D50_D30_FRONT_AND_COARSE_BOUNDARY"),
        ("HEADROOM_NOT_GT", "V1_3_DIRECTIONAL_SECTOR_ENLARGEMENT_TOWARD_D50_D30_FRONT_AND_COARSE_BOUNDARY"),
        ("V1_3_HEADROOM_ENLARGEMENT_NO_PROGRESS", "STOP_PRESERVE_FIX_SECTOR_DIRECTION_OR_GEOMETRY_NO_BLIND_REPEAT"),
        ("COVERAGE_DAMAGE_OUTSIDE_REFINED", "EXACT_LOCAL_PATCH_AT_OFFENDING_NODES_AND_OR_HALVE_ADVANCE_FROM_PREVIOUS_ACCEPTED_DONOR"),
        ("COVERAGE_SECONDARY_HOTSPOT_OUTSIDE_REFINED", "EXACT_LOCAL_PATCH_AT_SECONDARY_HOTSPOT_AND_OR_HALVE_ADVANCE_FROM_PREVIOUS_ACCEPTED_DONOR"),
        ("COVERAGE_COARSE_ELEMENT_AHEAD", "PATH_AHEAD_LOCAL_PATCH_ENLARGE_OR_HALVE_ADVANCE_FROM_PREVIOUS_ACCEPTED_DONOR"),
        ("LOCAL_PATCH_H_GUARD_UNSATISFIED", "EXPAND_EXACT_LOCAL_PATCH_COVERAGE_AND_OR_HALVE_ADVANCE_FROM_PREVIOUS_ACCEPTED_DONOR"),
        ("RF2_HOLD_JUMP", "FORCE_HOLD_GATE_ROLLBACK_HALVE_PLANNED_ADVANCE_FROM_PREVIOUS_ACCEPTED_DONOR"),
        ("RF2_TRANSFER", "FORCE_HOLD_TRANSFER_GATE_ROLLBACK_PRESERVE_PREVIOUS_ACCEPTED_DONOR"),
        ("HEALING", "HEALING_GATE_ROLLBACK_PRESERVE_ZERO_HEALING_PREVIOUS_ACCEPTED_DONOR"),
        ("COVERAGE_GUARD_METRICS_MISSING", "STOP_PRESERVE_MISSING_METRICS_NO_BLIND_RETRY"),
    ]
    for reason in reasons or []:
        rs = str(reason)
        remedy = "PRESERVE_AND_REVIEW_NO_AUTOMATIC_REMEDY"
        for token, rem in rules:
            if token.lower() in rs.lower():
                remedy = rem; break
        out.append({"reason": rs, "receiver_remedy": remedy,
                    "capable": bool(remedy != "PRESERVE_AND_REVIEW_NO_AUTOMATIC_REMEDY")})
    return out


def build_v1_3_raw_coarse_base_mesh(cfg: Dict[str, Any], src_deck: Path) -> aic.MeshModel:
    """Rebuild every V1.3 cycle from the raw coarse deck mesh (not the cumulative donor mesh)."""
    nodes, quads, tris, nsets = fresh_step0.parse_coarse_deck(Path(src_deck))
    geom = cfg.get("geometry") or {}
    top = {int(n) for n in nsets.get("N_TOP", []) if int(n) in nodes}
    bot = {int(n) for n in nsets.get("N_BOTTOM", []) if int(n) in nodes}
    pin = {int(n) for n in nsets.get("N_PIN", []) if int(n) in nodes}
    return aic.MeshModel(
        nodes={int(k): (float(v[0]), float(v[1])) for k, v in nodes.items()},
        quads={int(k): [int(x) for x in v] for k, v in quads.items()},
        tris={int(k): [int(x) for x in v] for k, v in tris.items()},
        n_top=top, n_bottom=bot, n_pin=pin, elem_levels={}, parent_map={}, hanging_ties=[],
        slit_y=float(geom.get("slit_y", 0.0)), slit_a0=float(geom.get("slit_a0", 0.0)))


def build_reduced_refinement_model(donor_st: aic.CommittedState, cfg: Dict[str, Any], cycle: int,
                                   predictive_context: Optional[Dict[str, Any]] = None,
                                   v2_width_scale: float = 1.0,
                                   active_secondary_hotspots: Optional[Sequence[Dict[str, Any]]] = None,
                                   tip_direction_xy: Optional[Sequence[float]] = None) -> Dict[str, Any]:
    """Build generic directional/graded/narrow-wake/thin-annulus/separate-hotspot target model."""
    rr = (((cfg.get("cycle") or {}).get("refinement") or {}).get("reduced_refinement") or {})
    if not bool(rr.get("enabled", False)):
        return {"enabled": False, "cycle": int(cycle)}
    loc = rr.get("locality_v1_3") or {}
    v13en = bool(loc.get("enabled", False))
    v2en = bool(core._predictive_v2_enabled(cfg))
    v2c = core._predictive_v2_cfg(cfg) if v2en else {}
    v4en = bool(core._predictive_v4_enabled(cfg))
    v4c = core._predictive_v4_cfg(cfg) if v4en else {}
    never_dg = bool(v4en and (v4c.get("hole_annulus") or {}).get("never_downgrade", True))
    wscale = max(0.05, min(1.0, float(v2_width_scale))) if v2en else 1.0
    l0 = float(cfg["l0_mm"]); geom = cfg.get("geometry") or {}; m = donor_st.mesh
    dir_cfg = rr.get("directional") or {}; graded = rr.get("graded") or {}; wake = rr.get("narrow_wake") or {}
    ann = rr.get("thin_hole_annulus") or {}
    core_d = float(dir_cfg.get("core_damage_threshold", 0.30))
    mature_d = float(wake.get("mature_damage_threshold", 0.50))
    good = {int(n) for n, d in donor_st.d_node.items() if float(d) >= core_d and int(n) in m.nodes}
    adj: Dict[int, Set[int]] = {n: set() for n in good}
    for conn in list(m.quads.values()) + list(m.tris.values()):
        ids = [int(n) for n in conn if int(n) in good]
        for a in ids:
            for b in ids:
                if a != b:
                    adj[a].add(b)
    seen: Set[int] = set(); comps: List[List[int]] = []
    for n in sorted(good):
        if n in seen:
            continue
        stack = [n]; seen.add(n); comp = []
        while stack:
            u = stack.pop(); comp.append(u)
            for v in adj[u]:
                if v not in seen:
                    seen.add(v); stack.append(v)
        comps.append(sorted(comp))
    comps.sort(key=lambda c: min(m.nodes[n][0] for n in c))
    core_rows = []
    for cid, comp in enumerate(comps):
        for n in comp:
            x, y = m.nodes[int(n)]
            core_rows.append((float(x), float(y), float(donor_st.d_node[int(n)]), int(cid)))
    if not core_rows:
        if not v13en:
            return {"enabled": True, "cycle": int(cycle), "l0_mm": l0, "empty": True,
                    "zone_core": "directional_core", "separate_hotspot_components": 0,
                    "dir_cfg": dir_cfg, "graded": graded, "wake": wake, "ann": ann,
                    "pockets": [], "core_pts": np.zeros((0, 2)), "core_meta": np.zeros((0, 3)),
                    "mature_pts": np.zeros((0, 2)), "tip_x_mm": None, "tip_y_mm": None,
                    "predictive_context": predictive_context or {"enabled": False}}
        # V1.3 initiation/empty-damage cycle: geometric notch-tip/core initiation zone only.
        geo = geom or {}
        sx, sy = geo.get("notch_root_x_mm"), geo.get("slit_y")
        if sx is None:
            sx = geo.get("slit_a0")
        try:
            sx, sy = float(sx), float(sy)
        except (TypeError, ValueError):
            sx = sy = None
        if sx is None or sy is None or sx < 0.0 or sy < 0.0:
            fs0 = (((cfg.get("coarse_donor") or {}).get("fresh_start_step0") or {}).get("disc_center_xy_mm"))
            if isinstance(fs0, (list, tuple)) and len(fs0) >= 2:
                sx, sy = float(fs0[0]), float(fs0[1])
        if sx is None or sy is None or sx < 0.0 or sy < 0.0:
            pbb = geo.get("plate_bounds") or [0.0, 1.0, 0.0, 1.0]
            sx, sy = 0.5 * (float(pbb[0]) + float(pbb[1])), 0.5 * (float(pbb[2]) + float(pbb[3]))
        core_rows = []
        mature_rows = []
        tip_n = None
        tip_x, tip_y = float(sx), float(sy)
    else:
        mature_nodes = [int(n) for n, d in donor_st.d_node.items()
                        if float(d) >= mature_d and int(n) in m.nodes]
        if mature_nodes:
            tip_n = max(mature_nodes, key=lambda n: (m.nodes[n][0], donor_st.d_node[n]))
        else:
            tip_n = max(good, key=lambda n: (donor_st.d_node[n], m.nodes[n][0]))
        tip_x, tip_y = m.nodes[int(tip_n)]
        mature_rows = [(float(m.nodes[int(n)][0]), float(m.nodes[int(n)][1]), float(donor_st.d_node[int(n)]))
                       for n in mature_nodes]
        if not mature_rows:
            mature_rows = [(float(r[0]), float(r[1]), float(r[2])) for r in core_rows]
    core_pts = np.asarray([[r[0], r[1]] for r in core_rows], float).reshape((-1, 2))
    core_meta = np.asarray([[r[2], r[3]] for r in core_rows], float).reshape((-1, 2))
    mature_pts = np.asarray([[r[0], r[1]] for r in mature_rows], float).reshape((-1, 2))
    v13_active_secs: List[Dict[str, Any]] = []
    v13_tip_dir = None
    primary_comp_id = None
    v13_comps: Sequence[Sequence[int]] = comps
    if v13en:
        for k, item in enumerate(active_secondary_hotspots or []):
            if isinstance(item, dict):
                tip = item.get("tip_xy_mm") or item.get("tip_xy")
                cidx = item.get("component_index")
                if isinstance(tip, (list, tuple)) and len(tip) >= 2:
                    v13_active_secs.append({"component_index": (int(cidx) if cidx is not None else None),
                                            "tip_xy_mm": [float(tip[0]), float(tip[1])],
                                            "activity_reason": str(item.get("activity_reason") or "ACTIVE")})
            elif isinstance(item, (list, tuple)) and len(item) >= 2:
                v13_active_secs.append({"component_index": None, "tip_xy_mm": [float(item[0]), float(item[1])],
                                        "activity_reason": "ACTIVE"})
        if isinstance(tip_direction_xy, (list, tuple)) and len(tip_direction_xy) >= 2:
            vx, vy = float(tip_direction_xy[0]), float(tip_direction_xy[1])
            n = math.hypot(vx, vy)
            if n > 1.0e-12:
                v13_tip_dir = [vx / n, vy / n]
        if v13_tip_dir is None and len(mature_pts) >= 2:
            order = np.argsort(mature_pts[:, 0])
            k_behind = max(1, len(order) // 5)
            cbehind = mature_pts[order[:k_behind]].mean(axis=0)
            vx, vy = float(tip_x) - float(cbehind[0]), float(tip_y) - float(cbehind[1])
            n = math.hypot(vx, vy)
            if n > 1.0e-12:
                v13_tip_dir = [vx / n, vy / n]
        if v13_tip_dir is None and geom.get("slit_a0") is not None and float(geom.get("slit_a0") or -1.0) >= 0.0:
            vx, vy = float(tip_x) - float(geom["slit_a0"]), float(tip_y) - float(geom.get("slit_y") or 0.0)
            n = math.hypot(vx, vy)
            if n > 1.0e-12:
                v13_tip_dir = [vx / n, vy / n]
        if v13_tip_dir is None:
            v13_tip_dir = [1.0, 0.0] if (float(geom.get("plate_bounds", [0, 1, 0, 1])[1])
                                         - float(geom.get("plate_bounds", [0, 1, 0, 1])[0])) >= (
                float(geom.get("plate_bounds", [0, 1, 0, 1])[3]) - float(geom.get("plate_bounds", [0, 1, 0, 1])[2])) else [0.0, 1.0]
        primary_comp_id = next((cid for cid, comp in enumerate(comps) if int(tip_n) in comp), None)
        if primary_comp_id is None and comps:
            primary_comp_id = max(range(len(comps)),
                                  key=lambda cid: max(float(m.nodes[int(n)][0]) for n in comps[cid] if int(n) in m.nodes))
        active_ids = {int(x["component_index"]) for x in v13_active_secs if x.get("component_index") is not None}
        keep_ids = set(active_ids)
        if primary_comp_id is not None:
            keep_ids.add(int(primary_comp_id))
        v13_comps = [comp for cid, comp in enumerate(comps) if cid in keep_ids] if keep_ids else comps
    pockets = []
    for v in geom.get("voids") or []:
        pockets.append({"x": float(v["x"]), "y": float(v["y"]), "r": float(v["r"]), "active": True})
    if not pockets and geom.get("hole_center") is not None:
        pockets.append({"x": float(geom["hole_center"][0]), "y": float(geom["hole_center"][1]),
                        "r": float(geom["hole_radius"]), "active": True})
    if v2en and pockets:
        hmargin = float(v2c.get("hole_downgrade_mature_clearance_l0_mult", 1.5)) * l0
        if len(mature_pts) > 0:
            mt = cKDTree(mature_pts)
            for p in pockets:
                dnear = float(mt.query([p["x"], p["y"]], k=1)[0]) - float(p["r"])
                p["min_mature_clearance_mm"] = dnear
                p["active"] = True if never_dg else bool(dnear > hmargin + 1e-12)
                p["downgrade_suppressed_v4"] = bool(never_dg)
        else:
            for p in pockets:
                p["active"] = True
                p["min_mature_clearance_mm"] = None
                p["downgrade_suppressed_v4"] = bool(never_dg)
    return {
        "enabled": True, "cycle": int(cycle), "l0_mm": l0, "empty": False,
        "core_pts": core_pts, "core_meta": core_meta,
        "core_tree": cKDTree(core_pts), "mature_tree": cKDTree(mature_pts),
        "mature_pts": mature_pts, "pockets": pockets,
        "v2_enabled": bool(v2en), "v2_width_scale": float(wscale),
        "v2": {
            "enabled": bool(v2en),
            "wake_half_width_l0_mult": float(v2c.get("wake_half_width_l0_mult", 1.5)),
            "strict_core_radius_l0_mult": float(v2c.get("strict_core_radius_l0_mult", 1.5)),
            "wake_ring1_width_l0_mult": float(v2c.get("wake_ring1_width_l0_mult", 1.0)) * wscale,
            "wake_ring2_width_l0_mult": float(v2c.get("wake_ring2_width_l0_mult", 1.0)) * wscale,
            "strict_ring1_width_l0_mult": float(v2c.get("strict_ring1_width_l0_mult", 1.0)) * wscale,
            "strict_ring2_width_l0_mult": float(v2c.get("strict_ring2_width_l0_mult", 1.0)) * wscale,
            "hole_downgrade_mature_clearance_l0_mult": float(v2c.get("hole_downgrade_mature_clearance_l0_mult", 1.5)),
            "core_h_over_l0": 0.5,
            "ring1_h_over_l0": 1.0,
            "ring2_h_over_l0": 2.0,
            "policy": "predictive_v2_fresh_rebuild_active_only_downgrade",
        },
        "separate_hotspot_components": len(comps),
        "tip_x_mm": float(tip_x), "tip_y_mm": float(tip_y),
        "zone_core": "directional_core",
        "predictive_context": predictive_context or {"enabled": False},
        "boundary_bands": _build_boundary_bands(
            rr=rr, geom=geom, l0=l0, comps=(v13_comps if v13en else comps), m=m, tip_x=float(tip_x), tip_y=float(tip_y)
        ),
        "v1_3_enabled": bool(v13en),
        "v1_3": ({
            "enabled": True,
            "l0_mm": float(l0),
            "tip_xy_mm": [float(tip_x), float(tip_y)],
            "tip_direction_xy": list(v13_tip_dir or [1.0, 0.0]),
            "ahead_l0_mult": float(dir_cfg.get("ahead_l0_mult", 6.0)),
            "lateral_l0_mult": float(dir_cfg.get("lateral_l0_mult", 2.0)),
            "behind_l0_mult": float(dir_cfg.get("behind_l0_mult", 1.0)),
            "core_h_over_l0": float(dir_cfg.get("core_h_over_l0", 0.5)),
            "wake_margin_l0_mult": min(float(wake.get("fine_margin_l0_mult", 1.5)),
                                       float(loc.get("wake_margin_max_l0_mult", 1.5))),
            "annulus_width_l0_mult": float(ann.get("width_l0_mult", 0.5)),
            "annulus_h_over_l0": float(ann.get("core_h_over_l0", 0.5)),
            "ring1_h_over_l0": min(float(graded.get("ring1_h_over_l0", 1.0)), 1.0),
            "ring2_h_over_l0": min(float(graded.get("ring2_h_over_l0", 2.0)), 2.0),
            "ring1_width_l0_mult": min(float(graded.get("ring1_width_l0_mult", 1.0)),
                                       float(loc.get("ring1_max_width_l0_mult", 2.0))),
            "ring2_width_l0_mult": min(float(graded.get("ring2_width_l0_mult", 2.0)),
                                       float(loc.get("ring2_max_width_l0_mult", 2.0))),
            "mature_pts": mature_pts,
            "mature_tree": cKDTree(mature_pts),
            "active_secondary_hotspots": v13_active_secs,
            "headroom_sectors": list((loc.get("headroom_sectors") or [])),
            "special_required_zones": {
                "wake_band_narrow_singular": "narrow_wake d>=0.50 band <=1.5*l0: retained; active secondary core only while active; obsolete prior cores/enlargements/rings removed by raw-coarse-base rebuild"
            },
            "primary_component_index": primary_comp_id,
            "boundary_core_half_width_max_l0_mult": float(loc.get("boundary_core_half_width_max_l0_mult", 2.0)),
            "boundary_ring1_width_max_l0_mult": float(loc.get("boundary_ring1_width_max_l0_mult", 2.0)),
            "boundary_ring2_width_max_l0_mult": float(loc.get("boundary_ring2_width_max_l0_mult", 2.0)),
            "coarsen_obsolete_regions": bool(loc.get("rebuild_from_raw_coarse_base", True)),
            "policy": "v1_3_rebuild_from_raw_coarse_base_active_only_required_zones_plus_max2l0_rings",
        } if v13en else {"enabled": False}),
        "dir_cfg": {
            "ahead_l0_mult": float(dir_cfg.get("ahead_l0_mult", 4.0)),
            "lateral_l0_mult": float(dir_cfg.get("lateral_l0_mult", 2.0)),
            "behind_l0_mult": float(dir_cfg.get("behind_l0_mult", 1.0)),
            "core_h_over_l0": float(dir_cfg.get("core_h_over_l0", 0.5)),
            "core_damage_threshold": core_d,
        },
        "graded": {
            "ring1_h_over_l0": float(graded.get("ring1_h_over_l0", 1.0)),
            "ring2_h_over_l0": float(graded.get("ring2_h_over_l0", 2.0)),
            "ring1_width_l0_mult": float(graded.get("ring1_width_l0_mult", 1.0)) * wscale,
            "ring2_width_l0_mult": float(graded.get("ring2_width_l0_mult", 2.0)) * wscale,
        },
        "wake": {
            "mature_damage_threshold": mature_d,
            "fine_margin_l0_mult": float(wake.get("fine_margin_l0_mult", 1.5)),
            "wake_half_width_l0_mult": float(v2c.get("wake_half_width_l0_mult", 1.5)) if v2en else float(wake.get("fine_margin_l0_mult", 1.5)),
            "coarsening_enabled": bool((wake.get("wake_coarsening") or {}).get("enabled", False)),
        },
        "ann": {
            "width_l0_mult": float(ann.get("width_l0_mult", 0.5)),
            "ring1_width_l0_mult": float(ann.get("ring1_width_l0_mult", 0.5)),
            "ring2_width_l0_mult": float(ann.get("ring2_width_l0_mult", 1.0)),
            "core_h_over_l0": float(ann.get("core_h_over_l0", 0.5)),
            "downgrade_after_arrival": bool(v2en and not never_dg),
            "v4_never_downgrade": bool(never_dg),
            "active_pockets": sum(1 for p in pockets if p.get("active", True)),
            "downgraded_pockets": sum(1 for p in pockets if not p.get("active", True)),
        },
        "separate_hotspots": rr.get("separate_hotspots") or {"enabled": bool(rr.get("separate_hotspots", {}).get("enabled", True))},
        "policy": str(rr.get("policy") or "direction_graded_narrow_wake_thin_annulus_separate_hotspots"),
    }


def _nearest_plate_boundary(x: float, y: float, pb: Sequence[float]) -> Dict[str, Any]:
    x0, x1, y0, y1 = float(pb[0]), float(pb[1]), float(pb[2]), float(pb[3])
    cands = [
        (max(0.0, x - x0), "left", (x0, y), (-1.0, 0.0)),
        (max(0.0, x1 - x), "right", (x1, y), (1.0, 0.0)),
        (max(0.0, y - y0), "bottom", (x, y0), (0.0, -1.0)),
        (max(0.0, y1 - y), "top", (x, y1), (0.0, 1.0)),
    ]
    d, side, bpt, normal = min(cands, key=lambda t: t[0])
    return {"distance_mm": float(d), "side": side, "boundary_point_xy": [float(bpt[0]), float(bpt[1])],
            "direction_from_point_xy": [float(normal[0]), float(normal[1])]}


def _build_boundary_bands(*, rr: Dict[str, Any], geom: Dict[str, Any], l0: float,
                          comps: Sequence[Sequence[int]], m: aic.MeshModel,
                          tip_x: float, tip_y: float) -> List[Dict[str, Any]]:
    """Generic narrow final band from a hotspot/tip within trigger distance of any plate boundary."""
    bb = rr.get("boundary_band") or {}
    if not bool(bb.get("enabled", False)):
        return []
    trigger = float(bb.get("trigger_l0_mult", 8.0)) * l0
    pb = tuple(float(v) for v in geom.get("plate_bounds", [0.0, 1.0, 0.0, 1.0]))
    x0, x1, y0, y1 = pb
    bands: List[Dict[str, Any]] = []
    origins: List[Tuple[float, float]] = []

    def add_band(cid: int, ox: float, oy: float) -> None:
        nb = _nearest_plate_boundary(ox, oy, pb)
        ux, uy = nb["direction_from_point_xy"]
        length = max(1e-12, float(nb["distance_mm"]))
        # if centroid is already on boundary, still orient inward band behind boundary using normal
        for bx, by in origins:
            if math.hypot(ox - bx, oy - by) <= 0.25 * l0:
                return
        origins.append((float(ox), float(oy)))
        bands.append({
            "id": len(bands), "hotspot_component_id": int(cid),
            "origin_xy_mm": [float(ox), float(oy)],
            "direction_xy": [float(ux), float(uy)],
            "length_to_boundary_mm": float(length),
            "boundary_side": nb["side"], "boundary_point_xy_mm": nb["boundary_point_xy"],
            "trigger_distance_mm": float(min(nb["distance_mm"], trigger)),
            "core_half_width_mm": 0.5 * float(bb.get("core_width_l0_mult", 4.0)) * l0,
            "ring1_width_mm": float(bb.get("ring1_width_l0_mult", 2.0)) * l0,
            "ring2_width_mm": float(bb.get("ring2_width_l0_mult", 4.0)) * l0,
            "behind_mm": float(bb.get("behind_l0_mult", 1.0)) * l0,
            "core_h_mm": float(bb.get("core_h_over_l0", 0.5)) * l0,
        })

    for cid, comp in enumerate(comps):
        pts = [(float(m.nodes[int(n)][0]), float(m.nodes[int(n)][1])) for n in comp if int(n) in m.nodes]
        if not pts:
            continue
        min_d = min(_nearest_plate_boundary(x, y, pb)["distance_mm"] for x, y in pts)
        if min_d <= trigger + 1e-12:
            ox = sum(x for x, _ in pts) / len(pts); oy = sum(y for _, y in pts) / len(pts)
            add_band(cid, ox, oy)
    if _nearest_plate_boundary(tip_x, tip_y, pb)["distance_mm"] <= trigger + 1e-12:
        add_band(-1, tip_x, tip_y)
    return bands


def _reduced_refinement_query_v2(model: Dict[str, Any], x: float, y: float) -> Dict[str, Any]:
    """V2 point query: no cumulative core boxes; active capsules + narrow wake + strict incident + graded rings."""
    if not isinstance(model, dict) or not model.get("enabled") or model.get("empty"):
        return {"target_h_mm": None, "zone": None, "core": False, "wake": False, "annulus": False}
    l0 = float(model["l0_mm"]); v2 = model.get("v2") or {}
    h_core = float(v2.get("core_h_over_l0", 0.5)) * l0
    h_r1 = float(v2.get("ring1_h_over_l0", 1.0)) * l0
    h_r2 = float(v2.get("ring2_h_over_l0", 2.0)) * l0
    wake_half = float(v2.get("wake_half_width_l0_mult", 1.5)) * l0
    strict_r = float(v2.get("strict_core_radius_l0_mult", 1.5)) * l0
    wr1 = float(v2.get("wake_ring1_width_l0_mult", 1.0)) * l0
    wr2 = float(v2.get("wake_ring2_width_l0_mult", 1.0)) * l0
    sr1 = float(v2.get("strict_ring1_width_l0_mult", 1.0)) * l0
    sr2 = float(v2.get("strict_ring2_width_l0_mult", 1.0)) * l0
    mature_d = float((model.get("wake") or {}).get("mature_damage_threshold", 0.50))
    target = None; zone = None; is_core = False; is_wake = False; is_annulus = False

    def apply(h: float, z: str, *, core: bool = False, wake: bool = False, ann: bool = False) -> None:
        nonlocal target, zone, is_core, is_wake, is_annulus
        if target is None or h < target - 1e-15:
            target = float(h); zone = z
            is_core = bool(core or is_core); is_wake = bool(wake or is_wake); is_annulus = bool(ann or is_annulus)
        elif abs(h - target) <= 1e-15:
            if core and not is_core:
                zone = z; is_core = True; is_wake = bool(wake or is_wake); is_annulus = bool(ann or is_annulus)
            elif wake and not is_wake and core:
                zone = z; is_wake = True; is_annulus = bool(ann or is_annulus)
            elif wake and not is_wake and not is_core:
                zone = z; is_wake = True
            elif ann and not is_annulus:
                zone = z; is_annulus = True

    core_pts = model.get("core_pts")
    if core_pts is not None and len(core_pts) > 0:
        dc = float(model["core_tree"].query([float(x), float(y)], k=1)[0])
        dm = float(model["mature_tree"].query([float(x), float(y)], k=1)[0]) if len(model.get("mature_pts")) > 0 else float("inf")
        # active narrow wake around d>=0.50 crack core, max wake_half each side
        if dm <= wake_half + 1e-12:
            apply(h_core, "wake_core", core=True, wake=True)
        elif dm <= wake_half + wr1 + 1e-12:
            apply(h_r1, "wake_ring1")
        elif dm <= wake_half + wr1 + wr2 + 1e-12:
            apply(h_r2, "wake_ring2")
        # strict incident refinement around d>=0.30 damage
        if dc <= strict_r + 1e-12:
            apply(h_core, "strict_core_incident", core=True)
        elif dc <= strict_r + sr1 + 1e-12:
            apply(h_r1, "strict_ring1")
        elif dc <= strict_r + sr1 + sr2 + 1e-12:
            apply(h_r2, "strict_ring2")
    # boundary-aware narrow band preserved unchanged
    for band in model.get("boundary_bands") or []:
        ox, oy = band["origin_xy_mm"]; ux, uy = band["direction_xy"]
        dx, dy = float(x) - ox, float(y) - oy
        sx = dx * ux + dy * uy; tx = abs(-dx * uy + dy * ux)
        L = float(band["length_to_boundary_mm"]); beh = float(band["behind_mm"])
        core_half = float(band["core_half_width_mm"]); r1 = float(band["ring1_width_mm"]); r2 = float(band["ring2_width_mm"])
        if sx >= -beh - r1 - r2 - 1e-12 and sx <= L + 1e-12:
            if sx >= -beh - 1e-12 and tx <= core_half + 1e-12:
                apply(float(band["core_h_mm"]), "boundary_core", core=True)
            elif sx >= -beh - r1 - 1e-12 and tx <= core_half + r1 + 1e-12:
                apply(h_r1, "boundary_ring1")
            elif tx <= core_half + r1 + r2 + 1e-12:
                apply(h_r2, "boundary_ring2")
    # hole annulus active only while undamaged/no mature damage has arrived; otherwise downgraded
    ac = model.get("ann") or {}
    aw = float(ac.get("width_l0_mult", 0.5)) * l0
    ah1 = float(ac.get("ring1_width_l0_mult", 0.5)) * l0
    ah2 = float(ac.get("ring2_width_l0_mult", 1.0)) * l0
    for p in model.get("pockets") or []:
        if not p.get("active", True):
            continue
        rp = math.hypot(float(x) - p["x"], float(y) - p["y"]) - p["r"]
        if rp < -1e-9:
            continue
        if rp <= aw + 1e-12:
            apply(float(ac.get("core_h_over_l0", 0.5)) * l0, "hole_annulus", ann=True)
        elif rp <= aw + ah1 + 1e-12:
            apply(h_r1, "hole_ring1")
        elif rp <= aw + ah1 + ah2 + 1e-12:
            apply(h_r2, "hole_ring2")
    pctx = model.get("predictive_context")
    if isinstance(pctx, dict) and pctx.get("enabled"):
        pr = core.predictive_target_at_point(pctx, l0, float(x), float(y))
        if pr.get("target_h_mm") is not None:
            apply(float(pr["target_h_mm"]), str(pr.get("zone") or "predictive_core"),
                  core=("core" in str(pr.get("zone") or "")), wake=("wake" in str(pr.get("zone") or "")))
    return {"target_h_mm": target, "zone": zone, "core": bool(is_core), "wake": bool(is_wake), "annulus": bool(is_annulus)}


def _v1_3_box_distance(x: float, y: float, ox: float, oy: float,
                       ux: float, uy: float, ahead: float, behind: float, lateral: float) -> float:
    dx, dy = float(x) - float(ox), float(y) - float(oy)
    s = dx * ux + dy * uy
    t = abs(-dx * uy + dy * ux)
    ex = max(0.0, s - ahead, -behind - s)
    ey = max(0.0, t - lateral)
    return math.hypot(ex, ey)


def _reduced_refinement_query_v1_3(model: Dict[str, Any], x: float, y: float) -> Dict[str, Any]:
    """V1.3 active-only locality query: tip core + narrow mature wake + hole annuli +
    active secondary hotspot cores + max-2l0 graded rings + narrow final band."""
    if not isinstance(model, dict) or not model.get("enabled") or model.get("empty"):
        return {"target_h_mm": None, "zone": None, "core": False, "wake": False,
                "annulus": False, "secondary": False, "required": False,
                "distance_to_required_mm": None}
    v = model.get("v1_3") or {}
    if not v.get("enabled"):
        return {"target_h_mm": None, "zone": None, "core": False, "wake": False,
                "annulus": False, "secondary": False, "required": False,
                "distance_to_required_mm": None}
    l0 = float(model.get("l0_mm", v.get("l0_mm")))
    h_core = float(v.get("core_h_over_l0", 0.5)) * l0
    h_r1 = float(v.get("ring1_h_over_l0", 1.0)) * l0
    h_r2 = float(v.get("ring2_h_over_l0", 2.0)) * l0
    ahead = float(v.get("ahead_l0_mult", 6.0)) * l0
    lateral = float(v.get("lateral_l0_mult", 2.0)) * l0
    behind = float(v.get("behind_l0_mult", 1.0)) * l0
    ux, uy = [float(z) for z in (v.get("tip_direction_xy") or [1.0, 0.0])][:2]
    tip = v.get("tip_xy_mm") or model.get("tip_x_mm")
    if isinstance(tip, dict):
        tip = [tip.get("x"), tip.get("y")]
    tx, ty = float(tip[0]), float(tip[1])
    dist_tip = _v1_3_box_distance(x, y, tx, ty, ux, uy, ahead, behind, lateral)
    mature_tree = v.get("mature_tree")
    mature_pts = v.get("mature_pts")
    wake_margin_mm = float(v.get("wake_margin_l0_mult", 1.5)) * l0
    if mature_tree is not None and mature_pts is not None and len(mature_pts) > 0:
        dist_wake = max(0.0, float(mature_tree.query([float(x), float(y)], k=1)[0]) - wake_margin_mm)
    else:
        dist_wake = float("inf")
    aw = float(v.get("annulus_width_l0_mult", 0.5)) * l0
    dist_ann = float("inf")
    for p in model.get("pockets") or []:
        rp = math.hypot(float(x) - float(p["x"]), float(y) - float(p["y"])) - float(p["r"])
        if rp < -1e-9:
            continue
        dist_ann = min(dist_ann, max(0.0, rp - aw))
    dist_sec = float("inf")
    active_secs = list(v.get("active_secondary_hotspots") or [])
    for hs in active_secs:
        hx, hy = hs.get("tip_xy_mm") or [None, None]
        if hx is None or hy is None:
            continue
        dist_sec = min(dist_sec, _v1_3_box_distance(x, y, float(hx), float(hy), ux, uy, ahead, behind, lateral))
    dist_sector = float("inf")
    for sec in (v.get("headroom_sectors") or []):
        if not isinstance(sec, dict):
            continue
        o = sec.get("origin_xy_mm") or [None, None]
        d = sec.get("direction_xy") or [1.0, 0.0]
        if o[0] is None or o[1] is None:
            continue
        L = float(sec.get("length_mm") or sec.get("length_l0") * l0 or 0.0)
        hwid = float(sec.get("half_width_mm") or 0.0)
        if L <= 0.0 or hwid <= 0.0:
            continue
        nv = math.hypot(float(d[0]), float(d[1]))
        if nv <= 1e-15:
            continue
        sux, suy = float(d[0]) / nv, float(d[1]) / nv
        dist_sector = min(dist_sector, _v1_3_box_distance(x, y, float(o[0]), float(o[1]), sux, suy, L, 0.0, hwid))
    # Narrow final-stage boundary bands (only bands already triggered near boundary).
    band_core_max = float(v.get("boundary_core_half_width_max_l0_mult", 2.0)) * l0
    band_r1_max = float(v.get("boundary_ring1_width_max_l0_mult", 2.0)) * l0
    band_r2_max = float(v.get("boundary_ring2_width_max_l0_mult", 2.0)) * l0
    dist_band = float("inf")
    band_ring1_dist = float("inf"); band_ring2_dist = float("inf")
    for band in model.get("boundary_bands") or []:
        ox, oy = [float(z) for z in band["origin_xy_mm"]][:2]
        bux, buy = [float(z) for z in band["direction_xy"]][:2]
        L = float(band["length_to_boundary_mm"]); beh = float(band.get("behind_mm", 1.0) * l0)
        core_half = min(float(band["core_half_width_mm"]), band_core_max)
        r1w = min(float(band["ring1_width_mm"]), band_r1_max)
        r2w = min(float(band["ring2_width_mm"]), band_r2_max)
        db = _v1_3_box_distance(x, y, ox, oy, bux, buy, L, beh, core_half)
        dist_band = min(dist_band, db)
        if db > 0.0:
            if db <= r1w + 1e-12:
                band_ring1_dist = min(band_ring1_dist, db)
            elif db <= r1w + r2w + 1e-12:
                band_ring2_dist = min(band_ring2_dist, db)
    nonband_dist = min(dist_tip, dist_wake, dist_ann, dist_sec, dist_sector)
    min_dist = min(nonband_dist, dist_band)
    core_tol = 1e-10
    if min_dist <= core_tol:
        if dist_tip <= core_tol:
            z, core_f, wake_f, ann_f, sec_f, sect_f = "tip_core", True, False, False, False, False
        elif dist_wake <= core_tol:
            z, core_f, wake_f, ann_f, sec_f, sect_f = "narrow_wake", False, True, False, False, False
        elif dist_sector <= core_tol:
            z, core_f, wake_f, ann_f, sec_f, sect_f = "headroom_sector", True, False, False, False, True
        elif dist_ann <= core_tol:
            z, core_f, wake_f, ann_f, sec_f, sect_f = "hole_annulus", False, False, True, False, False
        elif dist_sec <= core_tol:
            z, core_f, wake_f, ann_f, sec_f, sect_f = "secondary_hotspot_core", False, False, False, True, False
        else:
            z, core_f, wake_f, ann_f, sec_f, sect_f = "final_band_core", True, False, False, False, False
        return {"target_h_mm": float(h_core), "zone": z, "core": bool(core_f or wake_f or sect_f),
                "tip_core": bool(z == "tip_core"), "sector": bool(sect_f), "wake": bool(wake_f),
                "annulus": bool(ann_f), "secondary": bool(sec_f), "required": True,
                "distance_to_required_mm": 0.0, "final_band": bool(z == "final_band_core")}
    r1w = float(v.get("ring1_width_l0_mult", 1.0)) * l0
    r2w = float(v.get("ring2_width_l0_mult", 2.0)) * l0
    ring_h = None; ring_zone = None
    if nonband_dist <= r1w + 1e-12:
        ring_h = h_r1; ring_zone = "ring1"
    elif nonband_dist <= r1w + r2w + 1e-12:
        ring_h = h_r2; ring_zone = "ring2"
    if band_ring1_dist < float("inf"):
        if ring_h is None or h_r1 < ring_h - 1e-15:
            ring_h = h_r1; ring_zone = "final_band_ring1"
    elif band_ring2_dist < float("inf"):
        if ring_h is None or h_r2 < ring_h - 1e-15:
            ring_h = h_r2; ring_zone = "final_band_ring2"
    return {"target_h_mm": (float(ring_h) if ring_h is not None else None),
            "zone": ring_zone, "core": False, "tip_core": False, "wake": False,
            "annulus": False, "secondary": False, "required": False,
            "distance_to_required_mm": float(min_dist),
            "final_band": bool(ring_zone and ring_zone.startswith("final_band"))}


def v1_3_locality_audit(mesh: aic.MeshModel, model: Dict[str, Any], cfg: Dict[str, Any], *,
                        previous_total_elems: Optional[int] = None,
                        growth_evidence: Optional[Dict[str, Any]] = None,
                        allowed_unexplained_fine: int = 0,
                        base_mesh: Optional[aic.MeshModel] = None) -> Dict[str, Any]:
    """Per-cycle V1.3 locality audit: zone counts, refined area fraction, fine-element
    containment/distance from required zones, and growth explanation."""
    l0 = float(cfg.get("l0_mm") or 0.0)
    geom = cfg.get("geometry") or {}
    pb = [float(x) for x in (geom.get("plate_bounds") or [0.0, 1.0, 0.0, 1.0])]
    plate_area = max(1e-15, (pb[1] - pb[0]) * (pb[3] - pb[2]))
    requested_zones = ["tip_core", "headroom_sector", "narrow_wake", "hole_annulus",
                       "secondary_hotspot_core", "ring1", "ring2", "coarse"]
    zone_counts = {z: 0 for z in requested_zones}
    raw_zone_counts: Dict[str, int] = {}
    total_area = 0.0
    refined_area = 0.0
    fine_area = 0.0
    fine_total = 0
    fine_inside = 0
    fine_dists: List[float] = []
    unexplained: List[Dict[str, Any]] = []
    fine_elem_info: Dict[int, Dict[str, Any]] = {}
    elem_zone_cat: Dict[int, Tuple[str, str, bool]] = {}
    elem_centroid_h: Dict[int, Tuple[float, float, float]] = {}
    node_to_fine: Dict[int, List[int]] = {}
    h_fine = 0.5 * l0
    for eid in list(mesh.quads) + list(mesh.tris):
        cx, cy = _elem_centroid(mesh, eid)
        h = element_char_size_mm(mesh, eid)
        area = _elem_area(mesh, eid)
        elem_centroid_h[int(eid)] = (float(cx), float(cy), float(h))
        q = reduced_refinement_query(model, cx, cy)
        rz = str(q.get("zone") or "coarse")
        raw_zone_counts[rz] = raw_zone_counts.get(rz, 0) + 1
        if rz in ("tip_core", "final_band_core"):
            cat = "tip_core"
        elif rz == "headroom_sector":
            cat = "headroom_sector"
        elif rz in ("narrow_wake", "wake_core"):
            cat = "narrow_wake"
        elif rz == "hole_annulus":
            cat = "hole_annulus"
        elif rz == "secondary_hotspot_core":
            cat = "secondary_hotspot_core"
        elif rz in ("ring1", "final_band_ring1"):
            cat = "ring1"
        elif rz in ("ring2", "final_band_ring2"):
            cat = "ring2"
        else:
            cat = "coarse"
        zone_counts[cat] = zone_counts.get(cat, 0) + 1
        total_area += area
        if q.get("target_h_mm") is not None:
            refined_area += area
        req = bool(q.get("required"))
        elem_zone_cat[int(eid)] = (rz, cat, req)
        is_fine = h <= h_fine + 1e-9
        if is_fine:
            fine_total += 1; fine_area += area
            dist = q.get("distance_to_required_mm")
            dist = float(dist) if dist is not None and math.isfinite(float(dist)) else 0.0
            fine_dists.append(0.0 if req else dist)
            fine_elem_info[int(eid)] = {"required": req, "zone": rz, "cat": cat, "cx": cx, "cy": cy,
                                        "h_mm": h, "distance_to_required_mm": (0.0 if req else dist)}
            if req:
                fine_inside += 1
            else:
                unexplained.append({"eid": int(eid), "cx": round(cx, 6), "cy": round(cy, 6),
                                    "h_mm": round(h, 7), "zone": rz,
                                    "distance_to_required_mm": round(dist, 7)})
            conn = mesh.quads.get(int(eid)) or mesh.tris.get(int(eid)) or ()
            for n in conn:
                node_to_fine.setdefault(int(n), []).append(int(eid))
    # Classify outside-required fine elements: transition-ring overshoot and conforming
    # closure attached (through the refined closure graph: red-promoted quads + green T3)
    # to required/transition elements are explained; orphaned refined elements fail.
    base_h0_elem: Dict[int, float] = {}
    base_h0_nearest: Dict[int, float] = {}
    if base_mesh is not None:
        bkeys = list(base_mesh.quads) + list(base_mesh.tris)
        bcen = []; bh = []
        for eid in bkeys:
            bx, by = _elem_centroid(base_mesh, eid)
            bcen.append([float(bx), float(by)]); bh.append(float(element_char_size_mm(base_mesh, eid)))
        btree = cKDTree(np.asarray(bcen, float)) if bcen else None
        bh_arr = np.asarray(bh, float)
        refined_ids = set()
        for eid, (cx, cy, h) in elem_centroid_h.items():
            if btree is None:
                refined_ids.add(int(eid)); continue
            kq = min(4, len(bh_arr))
            dists0, idx0 = btree.query([cx, cy], k=kq)
            idx0 = np.atleast_1d(idx0); dists0 = np.atleast_1d(dists0)
            base_h0_nearest[int(eid)] = float(bh_arr[int(idx0[0])])
            h0 = float(max(bh_arr[int(j)] for j in idx0))
            base_h0_elem[int(eid)] = h0
            if h <= 0.70 * h0 + 1e-12:
                refined_ids.add(int(eid))
        for eid, (_rz, cat, req) in elem_zone_cat.items():
            if req or cat in ("ring1", "ring2"):
                refined_ids.add(int(eid))
        for eid in refined_ids:
            conn = mesh.quads.get(int(eid)) or mesh.tris.get(int(eid)) or ()
            for n in conn:
                node_to_fine.setdefault(int(n), []).append(int(eid))
    else:
        for teid, tconn in mesh.tris.items():
            for n in tconn:
                node_to_fine.setdefault(int(n), []).append(int(teid))
    transition_ring_fine = 0
    seeds = set()
    for eid, (rz, cat, req) in elem_zone_cat.items():
        if req or cat in ("ring1", "ring2"):
            seeds.add(eid)
    for eid, info in fine_elem_info.items():
        if not info["required"] and info["cat"] in ("ring1", "ring2"):
            transition_ring_fine += 1
    visited = set(seeds); stack = list(seeds)
    while stack:
        e0 = stack.pop()
        conn = mesh.quads.get(e0) or mesh.tris.get(e0) or ()
        for n in conn:
            for e1 in node_to_fine.get(int(n), []):
                if e1 not in visited:
                    visited.add(e1); stack.append(e1)
    unexplained_final = []
    closure_explained = 0
    base_inherent_fine = 0
    for item in unexplained:
        eid = int(item["eid"])
        info = fine_elem_info.get(eid) or {}
        if info.get("required"):
            continue
        if info.get("cat") in ("ring1", "ring2"):
            continue
        if eid in visited:
            closure_explained += 1
            continue
        h0e = base_h0_nearest.get(eid, base_h0_elem.get(eid))
        if h0e is not None and float(info.get("h_mm") or 0.0) >= 0.90 * float(h0e):
            base_inherent_fine += 1
            continue
        unexplained_final.append(item)
    total_elems = len(mesh.quads) + len(mesh.tris)
    prev = int(previous_total_elems) if previous_total_elems is not None else None
    delta = (total_elems - prev) if prev is not None else None
    ev = dict(growth_evidence or {})
    crack_adv = bool(ev.get("crack_or_hotspot_advance_evidence") or ev.get("new_secondary_or_hotspot")
                     or ev.get("initial_cycle_or_no_previous"))
    enlarge_repeat = int(ev.get("headroom_enlargement_repeat") or 0)
    growth_explained = bool(delta is None or delta <= 0 or crack_adv or enlarge_repeat > 0)
    if delta is None:
        growth_reason = "NO_PREVIOUS_CYCLE_REFERENCE"
    elif delta <= 0:
        growth_reason = "NO_GROWTH_OR_COARSENED"
    elif crack_adv:
        growth_reason = "CRACK_OR_HOTSPOT_ADVANCE"
    elif enlarge_repeat > 0:
        growth_reason = "HEADROOM_ENLARGEMENT"
    else:
        growth_reason = "UNEXPLAINED_GROWTH_WITHOUT_ADVANCE_OR_ENLARGEMENT"
    dmax = max(fine_dists) if fine_dists else 0.0
    p95 = float(np.percentile(fine_dists, 95)) if fine_dists else 0.0
    unexplained_growth = bool(delta is not None and delta > 0 and not (crack_adv or enlarge_repeat > 0))
    # Prune detailed unexplained list to bounded output while retaining full count/first examples.
    locality_ok = bool(len(unexplained_final) <= int(allowed_unexplained_fine) and not unexplained_growth)
    reasons = []
    if len(unexplained_final) > int(allowed_unexplained_fine):
        reasons.append(f"UNEXPLAINED_FINE_ELEMENTS_{len(unexplained_final)}_OUTSIDE_REQUIRED_AND_CONFORMING_TRANSITION_CLOSURE")
    if unexplained_growth:
        reasons.append("UNEXPLAINED_ELEMENT_GROWTH_WITHOUT_CRACK_HOTSPOT_ADVANCE_OR_ENLARGEMENT")
    return {
        "schema": "V1_3_MESH_LOCALITY_AUDIT_V1",
        "cycle": int(model.get("cycle") or 0),
        "enabled": bool(model.get("v1_3_enabled")),
        "total_elements": int(total_elems),
        "elements_by_zone": zone_counts,
        "raw_query_zone_counts": raw_zone_counts,
        "refined_area_mm2": round(float(refined_area), 6),
        "refined_area_fraction": round(refined_area / plate_area, 6),
        "fine_area_fraction": round(fine_area / plate_area, 6),
        "fine_h_le_l0_half_elements": int(fine_total),
        "fine_inside_required_elements": int(fine_inside),
        "fine_inside_required_pct": round(100.0 * fine_inside / max(1, fine_total), 3),
        "fine_distance_to_required_mm": {"max": round(float(dmax), 7), "p95": round(float(p95), 7),
                                         "max_l0": round(float(dmax) / l0, 5) if l0 > 0 else None,
                                         "p95_l0": round(float(p95) / l0, 5) if l0 > 0 else None},
        "outside_required_fine_elements_count": int(len(unexplained)),
        "transition_ring_fine_elements_count": int(transition_ring_fine),
        "conforming_closure_explained_fine_elements_count": int(closure_explained),
        "base_mesh_inherent_fine_elements_count": int(base_inherent_fine),
        "unexplained_fine_elements_count": int(len(unexplained_final)),
        "unexplained_fine_examples": unexplained_final[:24],
        "previous_total_elems": prev,
        "element_growth": delta,
        "element_growth_reason": growth_reason,
        "growth_evidence": ev,
        "growth_explained": bool(growth_explained),
        "allowed_unexplained_fine": int(allowed_unexplained_fine),
        "locality_ok": bool(locality_ok),
        "failure_reasons": reasons,
    }


def reduced_refinement_query(model: Dict[str, Any], x: float, y: float) -> Dict[str, Any]:
    """Pure point query for the generic reduced-refinement target h and zone."""
    if isinstance(model, dict) and model.get("v1_3_enabled"):
        return _reduced_refinement_query_v1_3(model, x, y)
    if isinstance(model, dict) and model.get("v2_enabled"):
        return _reduced_refinement_query_v2(model, x, y)
    if not isinstance(model, dict) or not model.get("enabled") or model.get("empty"):
        return {"target_h_mm": None, "zone": None, "core": False, "wake": False, "annulus": False}
    l0 = float(model["l0_mm"]); dc = model["dir_cfg"]; gc = model["graded"]; wk = model["wake"]; ac = model["ann"]
    ahead = dc["ahead_l0_mult"] * l0; lateral = dc["lateral_l0_mult"] * l0; behind = dc["behind_l0_mult"] * l0
    h_core = dc["core_h_over_l0"] * l0
    h_r1 = gc["ring1_h_over_l0"] * l0; h_r2 = gc["ring2_h_over_l0"] * l0
    r1w = gc["ring1_width_l0_mult"] * l0; r2w = gc["ring2_width_l0_mult"] * l0
    mature_d = wk["mature_damage_threshold"]; wake_margin = wk["fine_margin_l0_mult"] * l0
    tip_x = float(model["tip_x_mm"])

    def excess(dx: float, dy: float) -> float:
        if dx >= 0.0:
            ex = max(0.0, dx - ahead)
        else:
            ex = max(0.0, (-dx) - behind)
        ey = max(0.0, abs(dy) - lateral)
        return math.hypot(ex, ey)

    target = None; zone = None; is_core = False; is_wake = False; is_annulus = False

    def apply(h: float, z: str, *, core: bool = False, wake: bool = False, ann: bool = False) -> None:
        nonlocal target, zone, is_core, is_wake, is_annulus
        if target is None or h < target - 1e-15:
            target = float(h); zone = z
            is_core = bool(core or is_core); is_wake = bool(wake or is_wake); is_annulus = bool(ann or is_annulus)
        elif abs(h - target) <= 1e-15:
            # Prefer more specific core/wake/annulus label over generic ring when equal.
            if core and not is_core:
                zone = z; is_core = True
            elif wake and not is_wake:
                zone = z; is_wake = True
            elif ann and not is_annulus:
                zone = z; is_annulus = True

    core_pts = model["core_pts"]
    if len(core_pts) > 0:
        dist, idx = model["core_tree"].query([float(x), float(y)], k=1)
        px, py = core_pts[int(idx)]
        pd = float(model["core_meta"][int(idx)][0])
        dx, dy = float(x) - float(px), float(y) - float(py)
        in_box = ((dx >= 0.0 and dx <= ahead + 1e-12) or (dx < 0.0 and -dx <= behind + 1e-12)) and abs(dy) <= lateral + 1e-12
        is_mature_pt = pd >= mature_d or float(px) >= tip_x - behind + 1e-12
        if in_box:
            if is_mature_pt:
                apply(h_core, "wake_core" if (float(x) < tip_x - behind - 1e-12) else "core", core=True,
                      wake=bool(float(x) < tip_x - behind - 1e-12))
            else:
                dm = float(model["mature_tree"].query([float(x), float(y)], k=1)[0])
                if dm <= wake_margin + 1e-12:
                    apply(h_core, "wake_core", core=True, wake=True)
                else:
                    gap = max(0.0, dm - wake_margin)
                    if gap <= r1w + 1e-12:
                        apply(h_r1, "ring1")
                    elif gap <= r1w + r2w + 1e-12:
                        apply(h_r2, "ring2")
        else:
            gap = excess(dx, dy)
            if gap <= r1w + 1e-12:
                apply(h_r1, "ring1")
            elif gap <= r1w + r2w + 1e-12:
                apply(h_r2, "ring2")
    # boundary-aware narrow final band from hotspot/tip to nearest plate boundary
    for band in model.get("boundary_bands") or []:
        ox, oy = band["origin_xy_mm"]; ux, uy = band["direction_xy"]
        dx, dy = float(x) - ox, float(y) - oy
        sx = dx * ux + dy * uy; tx = abs(-dx * uy + dy * ux)
        L = float(band["length_to_boundary_mm"]); beh = float(band["behind_mm"])
        core_half = float(band["core_half_width_mm"]); r1 = float(band["ring1_width_mm"]); r2 = float(band["ring2_width_mm"])
        if sx >= -beh - r1 - r2 - 1e-12 and sx <= L + 1e-12:
            if sx >= -beh - 1e-12 and tx <= core_half + 1e-12:
                apply(float(band["core_h_mm"]), "boundary_core", core=True)
            elif sx >= -beh - r1 - 1e-12 and tx <= core_half + r1 + 1e-12:
                apply(h_r1, "boundary_ring1")
            elif tx <= core_half + r1 + r2 + 1e-12:
                apply(h_r2, "boundary_ring2")
    # hole thin annulus + rapid grading rings (independent local zones)
    if model.get("pockets"):
        aw = ac["width_l0_mult"] * l0; ah1 = ac["ring1_width_l0_mult"] * l0; ah2 = ac["ring2_width_l0_mult"] * l0
        for p in model["pockets"]:
            rp = math.hypot(float(x) - p["x"], float(y) - p["y"]) - p["r"]
            if rp < -1e-9:
                continue
            if rp <= aw + 1e-12:
                apply(ac["core_h_over_l0"] * l0, "hole_annulus", ann=True)
            elif rp <= aw + ah1 + 1e-12:
                apply(h_r1, "hole_ring1")
            elif rp <= aw + ah1 + ah2 + 1e-12:
                apply(h_r2, "hole_ring2")
    # predictive directional capsule / uncertain-direction disc / rejected-extent retry region
    pctx = model.get("predictive_context")
    if isinstance(pctx, dict) and pctx.get("enabled"):
        pr = core.predictive_target_at_point(pctx, l0, float(x), float(y))
        if pr.get("target_h_mm") is not None:
            apply(float(pr["target_h_mm"]), str(pr.get("zone") or "predictive_core"))
    return {"target_h_mm": target, "zone": zone, "core": bool(is_core), "wake": bool(is_wake), "annulus": bool(is_annulus)}


def reduced_refinement_h_guard_eval(mesh: aic.MeshModel, model: Dict[str, Any], cfg: Dict[str, Any],
                                    *, pockets: Sequence[Dict[str, Any]] = (), hole_clearance: float = 0.0,
                                    excluded_eids: Optional[set] = None) -> Dict[str, Any]:
    """Evaluate reduced target h over all defined core/graded/annulus zones; none outside."""
    hg = cfg.get("donor_h_guard") or {}
    enabled = bool(hg.get("enabled", False)) and bool(model.get("enabled"))
    l0 = float(cfg["l0_mm"]); excl = excluded_eids or set()
    zone_counts: Dict[str, int] = {}; violations = []; max_ratio = 0.0; n_target = 0; max_h = 0.0; max_allowed = 0.0
    for eid in list(mesh.quads) + list(mesh.tris):
        if eid in excl:
            continue
        cx, cy = _elem_centroid(mesh, eid)
        q = reduced_refinement_query(model, cx, cy)
        th = q.get("target_h_mm")
        if th is None:
            continue
        z = str(q.get("zone") or "unknown"); zone_counts[z] = zone_counts.get(z, 0) + 1
        h = element_char_size_mm(mesh, eid); n_target += 1
        max_h = max(max_h, h); max_allowed = max(max_allowed, float(th))
        if th > 0.0:
            max_ratio = max(max_ratio, h / th)
        if h > th + 1e-12:
            violations.append((h - th, h, eid, cx, cy, th, z))
    violations.sort(reverse=True)
    required = 0
    if violations and max_allowed > 0.0:
        required = int(math.ceil(math.log2(max(max_ratio, 1.0))))
    return {
        "enabled": enabled, "mode": "reduced_refinement", "l0_mm": l0,
        "target_elem_count": n_target, "zone_elem_counts": zone_counts,
        "violating_elems": len(violations),
        "h_max_mm": float(max_h) if n_target else None,
        "max_allowed_h_mm": float(max_allowed) if n_target else None,
        "max_h_over_target_ratio": float(max_ratio) if n_target else None,
        "required_extra_levels": int(required),
        "passed": bool(len(violations) == 0),
        "worst_elements": [
            {"excess_h_mm": round(float(de), 6), "h_mm": round(float(h), 6), "eid": int(eid),
             "cx": round(float(cx), 6), "cy": round(float(cy), 6), "target_h_mm": round(float(th), 6),
             "zone": z} for de, h, eid, cx, cy, th, z in violations[:8]
        ],
    }


def audit_core_node_incident_h(mesh: aic.MeshModel, d_node: Dict[int, float], h_allowed: float, *,
                               damage_threshold: float = 0.30,
                               plate_bounds: Optional[Sequence[float]] = None,
                               extra_node_ids: Optional[Sequence[int]] = None,
                               boundary_tol_mm: float = 1e-7) -> Dict[str, Any]:
    """Strict patch/core audit: every incident element at d>=threshold core/boundary nodes must have h<=h_allowed."""
    core_nodes = {int(n) for n, d in d_node.items()
                  if float(d) >= damage_threshold and int(n) in mesh.nodes}
    for n in extra_node_ids or []:
        if int(n) in mesh.nodes:
            core_nodes.add(int(n))
    inc: Dict[int, List[int]] = {n: [] for n in core_nodes}
    for eid, conn in list(mesh.quads.items()) + list(mesh.tris.items()):
        for n in conn:
            if int(n) in inc:
                inc[int(n)].append(int(eid))
    violations: List[Dict[str, Any]] = []; coarse_elems: set = set()
    x0, x1, y0, y1 = (float(v) for v in (plate_bounds or [0.0, 1.0, 0.0, 1.0]))
    boundary_viol_nodes = 0; max_incident_h = 0.0
    for n in sorted(core_nodes):
        es = sorted(set(inc.get(n) or []))
        vals = [(eid, float(element_char_size_mm(mesh, eid))) for eid in es]
        coarse = [(eid, h) for eid, h in vals if h > float(h_allowed) + 1e-12]
        if vals:
            max_incident_h = max(max_incident_h, max(h for _, h in vals))
        if not coarse:
            continue
        xy = mesh.nodes[n]; on_boundary = bool(abs(xy[0] - x0) <= boundary_tol_mm or abs(xy[0] - x1) <= boundary_tol_mm
                                              or abs(xy[1] - y0) <= boundary_tol_mm or abs(xy[1] - y1) <= boundary_tol_mm)
        if on_boundary:
            boundary_viol_nodes += 1
        for eid, _h in coarse:
            coarse_elems.add(eid)
        violations.append({
            "node_id": int(n), "xy_mm": [float(xy[0]), float(xy[1])],
            "d": float(d_node.get(n, 0.0)), "on_plate_boundary": on_boundary,
            "incident_elems": len(es), "coarse_incident_elems": len(coarse),
            "max_incident_h_mm": float(max(h for _, h in coarse)),
            "coarse_eids": [int(eid) for eid, _ in coarse[:16]],
        })
    violations.sort(key=lambda v: (-float(v["max_incident_h_mm"]), int(v["node_id"])))
    return {
        "passed": bool(len(violations) == 0), "damage_threshold": float(damage_threshold),
        "h_allowed_mm": float(h_allowed), "core_node_count": len(core_nodes),
        "coarse_incident_nodes": len(violations), "boundary_coarse_incident_nodes": int(boundary_viol_nodes),
        "coarse_incident_elems": len(coarse_elems),
        "max_incident_h_mm": float(max_incident_h) if core_nodes else None,
        "max_incident_h_over_h_allowed": float(max_incident_h / h_allowed) if (core_nodes and h_allowed > 0.0) else None,
        "violations": violations[:24],
    }


def donor_damage_corridor(donor_st: aic.CommittedState, cfg: Dict[str, Any], cycle: int) -> Dict[str, Any]:
    """Dynamic damage/tip corridor + DRIVER_PATHAHEAD_UPGRADE_V1 ahead guard bounds."""
    cav = _corridor_cfg(cfg, "red_green")
    geom = cfg["geometry"]
    l0 = float(cfg["l0_mm"])
    m = donor_st.mesh
    d_thresh = float(cav.get("damage_node_threshold", 0.15))
    include_wake = bool(cav.get("include_damage_wake", True))
    damaged = [(m.nodes[n][0], m.nodes[n][1], float(d)) for n, d in donor_st.d_node.items()
               if float(d) >= d_thresh]
    dmax_n = max(donor_st.d_node, key=lambda n: donor_st.d_node[n])
    tip_x, tip_y = m.nodes[dmax_n]
    xs = [p[0] for p in damaged] if damaged else [tip_x]
    ys = [p[1] for p in damaged] if damaged else [tip_y]
    front_x = max(xs)
    pb = tuple(float(x) for x in geom.get("plate_bounds", [0.0, 1.0, 0.0, 1.0]))
    x_min_lim = float(cav.get("corridor_x_min_mm", pb[0]))
    x_max_lim = float(cav.get("corridor_x_max_mm", pb[1]))
    y_min_lim = float(cav.get("corridor_y_min_mm", pb[2]))
    y_max_lim = float(cav.get("corridor_y_max_mm", pb[3]))
    corridor_bounds_mode = str(cav.get("corridor_bounds_mode", "dynamic_corridor"))
    tip_ahead = float(cav.get("tip_ahead_mm", max(0.085, 12.0 * l0)))
    wake_back = float(cav.get("wake_back_mm", max(0.002, 0.3 * l0)))
    half_h = float(cav.get("half_height_mm", max(0.05, 6.0 * l0)))
    if corridor_bounds_mode == "full_plate":
        x_lo, x_hi = float(pb[0]), float(pb[1])
        y_lo, y_hi = float(pb[2]), float(pb[3])
    else:
        base_x = min(xs) if (damaged and include_wake) else tip_x
        x_lo = max(x_min_lim, base_x - wake_back)
        x_hi = min(x_max_lim, front_x + tip_ahead)
        if include_wake and damaged:
            y_lo = min(ys) - half_h
            y_hi = max(ys) + half_h
        else:
            y_lo = tip_y - half_h
            y_hi = tip_y + half_h
        y_lo = max(y_min_lim, y_lo)
        y_hi = min(y_max_lim, y_hi)
    if x_hi <= x_lo or y_hi <= y_lo:
        raise RuntimeError(f"Degenerate cavity bounds x=[{x_lo},{x_hi}] y=[{y_lo},{y_hi}]")
    pockets: List[Dict[str, Any]] = []
    if geom.get("voids"):
        for v in geom["voids"]:
            pockets.append({"x": float(v["x"]), "y": float(v["y"]), "r": float(v["r"])})
    elif geom.get("hole_center") is not None:
        pockets.append({"x": float(geom["hole_center"][0]), "y": float(geom["hole_center"][1]),
                        "r": float(geom["hole_radius"])})
    hole_clear = float(cav.get("hole_clearance_mm", 0.0))
    guard = cfg.get("path_ahead_guard") or {}
    guard_info: Dict[str, Any] = {"enabled": bool(guard.get("enabled", False)), "passed": True}
    if guard.get("enabled"):
        max_ahead = float(guard["max_ahead_mm"])
        clamped_hi = min(x_hi, front_x + max_ahead)
        guard_info.update({
            "front_x_mm": float(front_x),
            "tip_x_mm": float(tip_x),
            "tip_ahead_mm": float(tip_x - front_x),
            "max_ahead_mm": max_ahead,
            "corridor_ahead_mm": float(x_hi - front_x),
            "clamped_ahead_mm": float(clamped_hi - front_x),
            "clamped": bool(clamped_hi < x_hi - 1e-12),
        })
        x_hi = max(x_lo + 1e-9, clamped_hi)
    info = {
        "mode": "damage_corridor",
        "corridor_bounds_mode": corridor_bounds_mode,
        "cycle": int(cycle),
        "damage_node_threshold": d_thresh,
        "damage_node_count": len(damaged),
        "include_damage_wake": include_wake,
        "tip_xy_mm": [float(tip_x), float(tip_y)],
        "front_x_mm": float(front_x),
        "corridor_bounds_mm": {"x_lo": float(x_lo), "x_hi": float(x_hi), "y_lo": float(y_lo), "y_hi": float(y_hi)},
        "hole_clearance_mm": hole_clear,
        "path_ahead_guard": guard_info,
    }
    info["_pockets"] = pockets
    info["_guard"] = guard
    return info


def h_guard_band_centers(donor_st: aic.CommittedState, tip_xy_mm: Sequence[float],
                         *, damage_node_threshold: float = 0.5) -> List[Tuple[float, float]]:
    """Process-zone centers: max-d tip plus all nodes with d >= threshold (active crack band)."""
    centers: List[Tuple[float, float]] = [(float(tip_xy_mm[0]), float(tip_xy_mm[1]))]
    for n, d in donor_st.d_node.items():
        if float(d) >= damage_node_threshold and n in donor_st.mesh.nodes:
            centers.append((float(donor_st.mesh.nodes[n][0]), float(donor_st.mesh.nodes[n][1])))
    return centers


def donor_h_guard_eval(mesh: aic.MeshModel, cfg: Dict[str, Any], cycle: int,
                       corridor_bounds: Dict[str, float], *, tip_xy_mm: Tuple[float, float],
                       pockets: Sequence[Dict[str, Any]] = (), hole_clearance: float = 0.0,
                       excluded_eids: Optional[set] = None,
                       band_centers: Optional[Sequence[Tuple[float, float]]] = None,
                       hotspot_centers: Optional[Sequence[Tuple[float, float]]] = None,
                       hotspot_radius_mm: float = 0.0,
                       final_rect: Optional[Tuple[float, float, float, float]] = None) -> Dict[str, Any]:
    """Evaluate donor h<=l0/2 inside the active process-zone band + all multi-hotspot discs."""
    hg = cfg.get("donor_h_guard") or {}
    l0 = float(cfg["l0_mm"])
    geom = cfg.get("geometry") or {}
    enabled = bool(hg.get("enabled", False))
    max_h = float(hg.get("max_h_over_l0", 0.5)) * l0
    x_lo = float(corridor_bounds["x_lo"]); x_hi = float(corridor_bounds["x_hi"])
    y_lo = float(corridor_bounds["y_lo"]); y_hi = float(corridor_bounds["y_hi"])
    radius = float(hg.get("eval_radius_l0_mult", hg.get("tip_radius_l0_mult", 3.0))) * l0
    sy = float(geom.get("slit_y", -1.0)); sa = float(geom.get("slit_a0", -1.0))
    slit_t = float(geom.get("slit_thickness_mm", 0.0))
    slit_line = sy >= 0.0 and sa > 0.0 and slit_t <= 0.0
    excl = excluded_eids or set()
    centers = list(band_centers) if band_centers else [(float(tip_xy_mm[0]), float(tip_xy_mm[1]))]
    band_h: List[float] = []
    for eid in list(mesh.quads) + list(mesh.tris):
        if eid in excl:
            continue
        conn = mesh.quads.get(eid) or mesh.tris.get(eid) or ()
        if slit_line and any(abs(float(mesh.nodes[n][1]) - sy) < 1e-6 and
                             float(mesh.nodes[n][0]) <= sa + 1e-6 for n in conn):
            continue
        cx, cy = _elem_centroid(mesh, eid)
        in_corridor = (x_lo - 1e-12 <= cx <= x_hi + 1e-12 and y_lo - 1e-12 <= cy <= y_hi + 1e-12
                       and any(math.hypot(cx - bx, cy - by) <= radius for bx, by in centers))
        in_hotspot = bool(hotspot_centers and hotspot_radius_mm > 0.0 and any(
            math.hypot(cx - bx, cy - by) <= hotspot_radius_mm + 1e-12 for bx, by in hotspot_centers))
        in_final = bool(final_rect is not None and final_rect[0] - 1e-12 <= cx <= final_rect[1] + 1e-12
                        and final_rect[2] - 1e-12 <= cy <= final_rect[3] + 1e-12)
        if not (in_corridor or in_hotspot or in_final):
            continue
        if pockets and hole_clearance > 0.0:
            if any(math.hypot(cx - p["x"], cy - p["y"]) - p["r"] < hole_clearance - 1e-12 for p in pockets):
                continue
        band_h.append((element_char_size_mm(mesh, eid), eid, cx, cy, len(conn)))
    if not band_h:
        return {"enabled": enabled, "cycle": int(cycle), "band_elem_count": 0,
                "max_allowed_h_mm": max_h, "h_max_mm": None,
                "frac_h_le_l0_half": None, "required_extra_levels": 0, "passed": True}
    band_h_sorted = sorted(band_h, key=lambda t: t[0], reverse=True)
    h_max = band_h_sorted[0][0]
    frac = sum(1 for h, *_ in band_h if h <= max_h + 1e-12) / float(len(band_h))
    required = 0
    if h_max > max_h + 1e-12:
        required = int(math.ceil(math.log2(h_max / max_h)))
    worst = [
        {"h": round(float(h), 6), "eid": int(eid), "cx": round(float(cx), 6),
         "cy": round(float(cy), 6), "n_nodes": int(nn)}
        for h, eid, cx, cy, nn in band_h_sorted[:5]
    ]
    return {
        "enabled": enabled,
        "cycle": int(cycle),
        "l0_mm": l0,
        "max_allowed_h_mm": float(max_h),
        "band_elem_count": len(band_h),
        "h_max_mm": float(h_max),
        "h_median_mm": float(sorted(h for h, *_ in band_h)[len(band_h) // 2]),
        "frac_h_le_l0_half": float(frac),
        "required_extra_levels": int(required),
        "passed": bool(h_max <= max_h + 1e-12),
        "worst_elements": worst,
    }


def _point_to_polygon_distance(px: float, py: float, pts: Sequence[Tuple[float, float]]) -> float:
    """Distance from a point to a convex polygon (0 when inside)."""
    n = len(pts)
    inside = False
    best = float("inf")
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        vx, vy = x2 - x1, y2 - y1
        den = vx * vx + vy * vy
        if den > 1e-30:
            t = ((px - x1) * vx + (py - y1) * vy) / den
            t = max(0.0, min(1.0, t))
            dx = px - (x1 + t * vx); dy = py - (y1 + t * vy)
            best = min(best, math.hypot(dx, dy))
        if (y1 > py) != (y2 > py) and y2 != y1:
            if px < (x2 - x1) * (py - y1) / (y2 - y1) + x1:
                inside = not inside
    return 0.0 if inside else best


def derive_slit_void_from_mesh(mesh: aic.MeshModel, slit_y: Optional[float], slit_a0: Optional[float],
                               *, boundary_tol_mm: float = 1.0e-5,
                               plate_bounds: Optional[Sequence[float]] = None) -> Dict[str, Any]:
    """Derive physical slit opening from actual material mesh gaps straddling nominal slit_y."""
    info: Dict[str, Any] = {
        "derived": False, "slit_y_mm": slit_y, "slit_a0_mm": slit_a0,
        "source": "mesh_material_node_extremes_x_le_slit_a0_straddling_slit_y",
        "lower_face_y_mm": None, "upper_face_y_mm": None, "gap_mm": None,
        "x_limit_mm": (float(slit_a0) if slit_a0 is not None else None),
        "max_plausible_gap_mm": None,
    }
    if slit_y is None or slit_a0 is None:
        return info
    sy = float(slit_y); xlim = float(slit_a0) + float(boundary_tol_mm) + 1e-12
    lower: List[float] = []; upper: List[float] = []
    for _nid, xy in mesh.nodes.items():
        x = float(xy[0]); y = float(xy[1])
        if x > xlim:
            continue
        if y < sy - 1e-12:
            lower.append(y)
        elif y > sy + 1e-12:
            upper.append(y)
    if not lower or not upper:
        return info
    ly = max(lower); uy = min(upper); gap = uy - ly
    if plate_bounds is not None and len(plate_bounds) >= 4:
        h_plate = abs(float(plate_bounds[3]) - float(plate_bounds[2]))
        w_plate = abs(float(plate_bounds[1]) - float(plate_bounds[0]))
        scale = max(h_plate, w_plate, 1e-12)
    else:
        scale = 1.0
    max_gap = max(20.0 * float(boundary_tol_mm), 0.05 * scale)
    info.update({
        "lower_face_y_mm": float(ly), "upper_face_y_mm": float(uy), "gap_mm": float(gap),
        "max_plausible_gap_mm": float(max_gap),
        "derived": bool(gap >= 0.0 and gap <= max_gap),
    })
    return info


def audit_local_patch_center_coverage(
    mesh: aic.MeshModel,
    centers: Sequence[Sequence[float]],
    h_allowed_mm: float,
    *,
    plate_bounds: Optional[Sequence[float]] = None,
    circles: Optional[Sequence[Dict[str, Any]]] = None,
    hole_clearance_mm: float = 0.0,
    slit_y: Optional[float] = None,
    slit_a0: Optional[float] = None,
    cover_tol_mm: float = 1.0e-5,
    boundary_tol_mm: float = 1.0e-5,
) -> Dict[str, Any]:
    """Classify every local-patch center and audit material containment/exemption.

    Classes: MATERIAL (covered by material element), HOLE_VOID, SLIT_VOID_OPENING
    (derived from actual mesh gap straddling slit_y), EXTERNAL_BOUNDARY, INTERIOR.
    Only MATERIAL may satisfy h<=h_allowed; physical void/external centers are
    explicit geometry exemptions. INTERIOR uncovered centers fail closed.
    """
    details: List[Dict[str, Any]] = []
    covered = 0; exempt = 0; uncovered = 0
    max_min_h: Optional[float] = None
    class_counts: Dict[str, int] = {"MATERIAL": 0, "HOLE_VOID": 0, "SLIT_VOID_OPENING": 0, "EXTERNAL_BOUNDARY": 0, "INTERIOR": 0}
    slit_gap_details: List[Dict[str, Any]] = []
    elems = list(mesh.quads.items()) + list(mesh.tris.items())
    for center in centers:
        bx, by = float(center[0]), float(center[1])
        best_h: Optional[float] = None
        best_eid: Optional[int] = None
        min_dist: Optional[float] = None
        nearest_eid: Optional[int] = None
        for eid, conn in elems:
            pts = [mesh.nodes[int(n)] for n in conn if int(n) in mesh.nodes]
            if not pts:
                continue
            dval = _point_to_polygon_distance(bx, by, pts)
            if min_dist is None or dval < min_dist:
                min_dist = float(dval); nearest_eid = int(eid)
            if dval <= cover_tol_mm:
                hval = element_char_size_mm(mesh, int(eid))
                if best_h is None or hval < best_h:
                    best_h = float(hval); best_eid = int(eid)
        if best_h is not None:
            covered += 1; class_counts["MATERIAL"] += 1
            max_min_h = best_h if max_min_h is None else max(max_min_h, best_h)
            h_ok = bool(best_h <= float(h_allowed_mm) + 1e-12)
            details.append({
                "center": [bx, by], "classification": "MATERIAL", "status": "COVERED",
                "nearest_material_distance_mm": float(0.0 if (min_dist is not None and min_dist <= cover_tol_mm) else (min_dist or 0.0)),
                "min_h_mm": float(best_h), "element": best_eid, "nearest_element": nearest_eid,
                "h_allowed_mm": float(h_allowed_mm), "h_ok": h_ok,
                "exemption": None, "coverage_reason": "MATERIAL_ELEMENT_CONTAINED",
            })
            continue
        classification = "INTERIOR"; reason: Optional[str] = None; status = "UNCOVERED_NO_REMEDY"
        slit_for_detail: Optional[Dict[str, Any]] = None
        if plate_bounds is not None and len(plate_bounds) >= 4:
            xmin, xmax, ymin, ymax = float(plate_bounds[0]), float(plate_bounds[1]), float(plate_bounds[2]), float(plate_bounds[3])
            if bx < xmin - boundary_tol_mm or bx > xmax + boundary_tol_mm or by < ymin - boundary_tol_mm or by > ymax + boundary_tol_mm:
                classification = "EXTERNAL_BOUNDARY"; reason = "OUTSIDE_PLATE_DOMAIN"; status = "EXPLICIT_GEOMETRY_EXEMPT"
            elif (abs(bx - xmin) <= boundary_tol_mm or abs(bx - xmax) <= boundary_tol_mm
                  or abs(by - ymin) <= boundary_tol_mm or abs(by - ymax) <= boundary_tol_mm):
                classification = "EXTERNAL_BOUNDARY"; reason = "PLATE_BOUNDARY"; status = "EXPLICIT_GEOMETRY_EXEMPT"
        if reason is None and circles:
            for c in circles:
                rr = math.hypot(bx - float(c["cx"]), by - float(c["cy"]))
                rad = float(c["r"])
                if rr <= rad + cover_tol_mm:
                    classification = "HOLE_VOID"; reason = "HOLE_RIM_OR_INTERIOR"; status = "EXPLICIT_GEOMETRY_EXEMPT"; break
                if rr <= rad + float(hole_clearance_mm) + boundary_tol_mm:
                    classification = "HOLE_VOID"; reason = "HOLE_CLEARANCE"; status = "EXPLICIT_GEOMETRY_EXEMPT"; break
        if reason is None and slit_y is not None and slit_a0 is not None:
            sy = float(slit_y)
            in_slit_x = bool(bx <= float(slit_a0) + boundary_tol_mm + 1e-12)
            if in_slit_x:
                below: List[float] = []; above: List[float] = []; local_eids: List[int] = []
                for eid, conn in list(mesh.quads.items()) + list(mesh.tris.items()):
                    pts = [mesh.nodes[int(n)] for n in conn if int(n) in mesh.nodes]
                    if not pts:
                        continue
                    xs = [p[0] for p in pts]
                    if bx < min(xs) - boundary_tol_mm or bx > max(xs) + boundary_tol_mm:
                        continue
                    local_eids.append(int(eid))
                    for _px, py in pts:
                        if py < sy - 1e-12:
                            below.append(float(py))
                        elif py > sy + 1e-12:
                            above.append(float(py))
                local_gap: Optional[Dict[str, Any]] = None
                if below and above:
                    ly = max(below); uy = min(above); gap = uy - ly
                    if plate_bounds is not None and len(plate_bounds) >= 4:
                        scale = max(abs(float(plate_bounds[3]) - float(plate_bounds[2])),
                                    abs(float(plate_bounds[1]) - float(plate_bounds[0])), 1e-12)
                    else:
                        scale = 1.0
                    max_gap = max(20.0 * float(boundary_tol_mm), 0.05 * scale)
                    derived = bool(gap >= 0.0 and gap <= max_gap)
                    local_gap = {
                        "derived": derived, "derivation": "local_material_elements_straddling_center_x",
                        "center_x_mm": bx, "x_limit_mm": float(slit_a0), "slit_y_mm": sy,
                        "lower_face_y_mm": float(ly), "upper_face_y_mm": float(uy),
                        "gap_mm": float(gap), "max_plausible_gap_mm": float(max_gap),
                        "local_element_count": len(local_eids),
                        "local_element_ids": local_eids[:16],
                    }
                if (local_gap is not None and local_gap["derived"]
                        and float(local_gap["lower_face_y_mm"]) - boundary_tol_mm <= by <= float(local_gap["upper_face_y_mm"]) + boundary_tol_mm):
                    classification = "SLIT_VOID_OPENING"; reason = "SLIT_VOID_OPENING_MESH_GAP"; status = "EXPLICIT_GEOMETRY_EXEMPT"
                    slit_for_detail = local_gap
                    slit_gap_details.append(local_gap)
                elif abs(by - sy) <= boundary_tol_mm:
                    legacy_gap = derive_slit_void_from_mesh(mesh, sy, slit_a0, boundary_tol_mm=boundary_tol_mm, plate_bounds=plate_bounds)
                    classification = "SLIT_VOID_OPENING"; reason = "SLIT_SURFACE_NOMINAL"; status = "EXPLICIT_GEOMETRY_EXEMPT"
                    slit_for_detail = local_gap or legacy_gap
                    if slit_for_detail is not None:
                        slit_gap_details.append(slit_for_detail)
        if status == "EXPLICIT_GEOMETRY_EXEMPT":
            exempt += 1
        else:
            uncovered += 1
            reason = None
        class_counts[classification] = class_counts.get(classification, 0) + 1
        details.append({
            "center": [bx, by], "classification": classification, "status": status,
            "nearest_material_distance_mm": (float(min_dist) if min_dist is not None else None),
            "min_h_mm": None, "element": None, "nearest_element": nearest_eid,
            "h_allowed_mm": float(h_allowed_mm), "h_ok": None,
            "exemption": reason,
            "coverage_reason": (reason if reason is not None else "NO_MATERIAL_CONTAINMENT_NO_VOID_OR_BOUNDARY_PROOF"),
            "slit_gap_info": (slit_for_detail if classification == "SLIT_VOID_OPENING" else None),
        })
    h_centers_ok = bool(covered == 0 or (max_min_h is not None and max_min_h <= float(h_allowed_mm) + 1e-12))
    top_slit_gap = (slit_gap_details[0] if slit_gap_details else
                    derive_slit_void_from_mesh(mesh, slit_y, slit_a0, boundary_tol_mm=boundary_tol_mm, plate_bounds=plate_bounds))
    return {
        "centers_count": len(centers),
        "covered_centers": int(covered),
        "exempt_centers": int(exempt),
        "uncovered_centers": int(uncovered),
        "material_centers_count": int(class_counts.get("MATERIAL", 0)),
        "center_classification_counts": class_counts,
        "max_min_h_at_centers_mm": (float(max_min_h) if max_min_h is not None else None),
        "h_allowed_mm": float(h_allowed_mm),
        "h_at_centers_ok": h_centers_ok,
        "all_covered_or_exempt": bool(uncovered == 0),
        "slit_gap_info": top_slit_gap,
        "slit_gap_details": slit_gap_details,
        "center_details": details,
    }


def v1_1_immediate_tiny_cycle_advance(planned_advance_mm: float, actual_advance_mm: float,
                                      threshold_fraction: float = 0.25) -> bool:
    """HND-117: actual advance <=25% planned flags immediate-trigger tiny cycle."""
    try:
        planned = float(planned_advance_mm)
        actual = float(actual_advance_mm)
    except (TypeError, ValueError):
        return False
    if planned <= 0.0 or actual < 0.0:
        return False
    return bool(actual <= float(threshold_fraction) * planned + 1e-15)


def _mesh_dict_content_hash(mesh_dict: Dict[str, Any]) -> str:
    import hashlib
    payload = {
        "nodes": [[int(k), round(float(v[0]), 10), round(float(v[1]), 10)]
                  for k, v in sorted(mesh_dict.get("nodes", {}).items())],
        "quads": [[int(k), *[int(x) for x in v]] for k, v in sorted(mesh_dict.get("quads", {}).items())],
        "tris": [[int(k), *[int(x) for x in v]] for k, v in sorted(mesh_dict.get("tris", {}).items())],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest().upper()


def v1_3_headroom_signal_l0(aud: Dict[str, Any]) -> Optional[float]:
    vals: List[float] = []
    for hs in (aud.get("hotspots") or []):
        d50 = hs.get("d50_l0")
        d30 = hs.get("d30_l0")
        v = d50 if d50 is not None else d30
        if v is not None:
            vals.append(float(v))
    return min(vals) if vals else None


def _v1_3_front_context(ref_out: Dict[str, Any], donor_st: Any, l0: float) -> Dict[str, Any]:
    nodes_xy = {int(k): (float(v[0]), float(v[1])) for k, v in (ref_out.get("nodes") or {}).items()}
    elements: Dict[int, List[int]] = {}
    for eid, c in (ref_out.get("quads") or {}).items():
        elements[int(eid)] = [int(x) for x in c]
    for eid, c in (ref_out.get("tris") or {}).items():
        elements[int(eid)] = [int(x) for x in c]
    d_node_new: Dict[int, float] = {}
    try:
        donor_nodes = getattr(donor_st, "mesh").nodes
        donor_d = getattr(donor_st, "d_node") or {}
        dkeys = [int(n) for n in donor_d if int(n) in donor_nodes]
        if dkeys:
            dxy = np.asarray([[donor_nodes[n][0], donor_nodes[n][1]] for n in dkeys], float)
            dvals = np.asarray([float(donor_d[n]) for n in dkeys], float)
            tree = cKDTree(dxy)
            for nid, xy in nodes_xy.items():
                _dd, ii = tree.query([xy[0], xy[1]], k=1)
                d_node_new[nid] = float(dvals[int(ii)])
    except Exception:
        d_node_new = {}
    elem_h: Dict[int, float] = {}
    elem_d: Dict[int, float] = {}
    flags: Dict[Tuple[int, int], List[bool]] = {}
    for eid, conn in elements.items():
        pts = [nodes_xy[n] for n in conn if n in nodes_xy]
        area = 0.0
        for i in range(len(pts)):
            x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % len(pts)]
            area += x1 * y2 - x2 * y1
        h = math.sqrt(max(0.0, abs(area) * 0.5))
        elem_h[eid] = h
        isf = bool(h <= 0.5 * l0 + 1e-12)
        vals = [d_node_new.get(n, 0.0) for n in conn if n in nodes_xy]
        elem_d[eid] = float(max(vals) if vals else 0.0)
        for i, n in enumerate(conn):
            nj = conn[(i + 1) % len(conn)]
            ek = (n, nj) if n < nj else (nj, n)
            fl = flags.setdefault(ek, [False, False])
            if isf: fl[0] = True
            else: fl[1] = True
    boundary_edges = []
    for (na, nb), fl in flags.items():
        if fl[0] and fl[1] and na in nodes_xy and nb in nodes_xy:
            boundary_edges.append((nodes_xy[na][0], nodes_xy[na][1], nodes_xy[nb][0], nodes_xy[nb][1]))
    node_in_gt_half: Dict[int, bool] = {}
    node_d: Dict[int, float] = {}
    for eid, conn in elements.items():
        isf = bool(elem_h[eid] <= 0.5 * l0 + 1e-12)
        d = elem_d.get(eid, 0.0)
        for n in conn:
            if n in nodes_xy:
                if not isf: node_in_gt_half[n] = True
                if d > node_d.get(n, -1e9): node_d[n] = d
    def _seg_dist(px, py, x1, y1, x2, y2):
        vx = x2 - x1; vy = y2 - y1; den = vx * vx + vy * vy
        if den <= 1e-30:
            return math.hypot(px - x1, py - y1)
        t = ((px - x1) * vx + (py - y1) * vy) / den
        t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
        return math.hypot(px - (x1 + t * vx), py - (y1 + t * vy))
    def _dist_to_bdy(nid):
        if node_in_gt_half.get(nid, False): return 0.0
        if not boundary_edges: return None
        px, py = nodes_xy[nid]
        return min(_seg_dist(px, py, *e) for e in boundary_edges)
    d50_pts: List[Dict[str, Any]] = []
    d30_pts: List[Dict[str, Any]] = []
    for nid, xy in nodes_xy.items():
        d = float(node_d.get(nid, 0.0))
        if d >= 0.3 - 1e-12:
            dist = _dist_to_bdy(nid)
            if dist is None: continue
            rec = {"node": int(nid), "xy": [xy[0], xy[1]], "d": d, "dist_mm": float(dist)}
            d30_pts.append(rec)
            if d >= 0.5 - 1e-12:
                rec2 = dict(rec); rec2["component"] = "d50"; d50_pts.append(rec2)
    return {"nodes": nodes_xy, "elements": elements, "elem_h": elem_h, "d_node": node_d,
            "d50_pts": d50_pts, "d30_pts": d30_pts, "boundary_edges": boundary_edges}


def _v1_3_point_in_sector(px: float, py: float, sec: Dict[str, Any], tol: float = 1e-12) -> bool:
    o = sec.get("origin_xy_mm") or [None, None]; d = sec.get("direction_xy") or [None, None]
    if o[0] is None or o[1] is None or d[0] is None or d[1] is None: return False
    ux, uy = float(d[0]), float(d[1]); nv = math.hypot(ux, uy)
    if nv <= 1e-15: return False
    ux /= nv; uy /= nv
    dx, dy = float(px) - float(o[0]), float(py) - float(o[1])
    along = dx * ux + dy * uy; perp = abs(dx * (-uy) + dy * ux)
    return bool(along >= -tol and along <= float(sec.get("length_mm") or 0.0) + tol
                and perp <= float(sec.get("half_width_mm") or 0.0) + tol)


def v1_3_front_extent_audit(ref_out: Dict[str, Any], donor_st: Any, l0: float,
                            sectors: Sequence[Dict[str, Any]], *,
                            target_headroom_l0_mult: float = 3.0) -> Dict[str, Any]:
    ctx = _v1_3_front_context(ref_out, donor_st, l0)
    target_mm = float(target_headroom_l0_mult) * float(l0)
    d50_pts = sorted(ctx["d50_pts"], key=lambda p: p["dist_mm"])
    d30_pts = sorted(ctx["d30_pts"], key=lambda p: p["dist_mm"])
    d50_lim = [p for p in d50_pts if p["dist_mm"] <= target_mm + 1e-12]
    d30_lim = [p for p in d30_pts if p["dist_mm"] <= target_mm + 1e-12]
    extent_pts = list(d50_lim if d50_lim else d30_lim)
    seen = set(); front_all = []
    for p in sorted(d50_lim + d30_lim, key=lambda q: q["dist_mm"]):
        if p["node"] in seen: continue
        seen.add(p["node"]); front_all.append({"xy": p["xy"], "dist_mm": p["dist_mm"], "dist_l0": p["dist_mm"] / l0,
                                                "d": p["d"], "component": p.get("component", "d30")})
    secs = list(sectors or [])
    covered = [p for p in front_all if any(_v1_3_point_in_sector(p["xy"][0], p["xy"][1], s) for s in secs)]
    uncovered = [p for p in front_all if not any(_v1_3_point_in_sector(p["xy"][0], p["xy"][1], s) for s in secs)]
    sec_audit = []
    for si, sec in enumerate(secs):
        o = sec.get("origin_xy_mm") or [0.0, 0.0]; d = sec.get("direction_xy") or [0.0, 0.0]
        nv = math.hypot(float(d[0]), float(d[1]))
        if nv <= 1e-15: continue
        ux, uy = float(d[0]) / nv, float(d[1]) / nv
        perps = []; angs = []; outside_lat = 0; outside_box = 0
        for p in front_all:
            dx = p["xy"][0] - float(o[0]); dy = p["xy"][1] - float(o[1])
            along = dx * ux + dy * uy; sp = dx * (-uy) + dy * ux; perp = abs(sp)
            if along >= -1e-12:
                perps.append(perp); angs.append(math.degrees(math.atan2(sp, max(along, 1e-12))))
                if perp > float(sec.get("half_width_mm") or 0.0) + 1e-12: outside_lat += 1
                if not _v1_3_point_in_sector(p["xy"][0], p["xy"][1], sec): outside_box += 1
        extent = max(perps) if perps else 0.0
        sec_audit.append({
            "sector_index": si, "direction_xy": [ux, uy],
            "angular_extent_deg": ([min(angs), max(angs)] if angs else None),
            "lateral_extent_l0": float(extent / l0), "lateral_extent_mm": float(extent),
            "required_half_width_l0": float((extent + 2.0 * l0) / l0),
            "current_half_width_l0": float(float(sec.get("half_width_mm") or 0.0) / l0),
            "front_points_forward": len(perps), "front_points_outside_lateral": int(outside_lat),
            "front_points_outside_sector": int(outside_box),
            "front_coverage_pct": round(100.0 * (len(perps) - outside_box) / max(1, len(perps)), 4) if perps else None,
        })
    return {
        "schema": "V1_3_FRONT_EXTENT_AUDIT_V1", "target_headroom_l0_mult": float(target_headroom_l0_mult),
        "d50_total_nodes": len(d50_pts), "d30_total_nodes": len(d30_pts),
        "d50_limiting_count": len(d50_lim), "d30_limiting_count": len(d30_lim),
        "front_limiting_count": len(front_all), "front_covered_count": len(covered),
        "front_uncovered_count": len(uncovered),
        "front_coverage_pct": round(100.0 * len(covered) / max(1, len(front_all)), 4) if front_all else None,
        "min_d50_mm": (d50_pts[0]["dist_mm"] if d50_pts else None),
        "min_d50_l0": (d50_pts[0]["dist_mm"] / l0 if d50_pts else None),
        "d50_closest_xy_mm": (d50_pts[0]["xy"] if d50_pts else None),
        "min_d30_mm": (d30_pts[0]["dist_mm"] if d30_pts else None),
        "min_d30_l0": (d30_pts[0]["dist_mm"] / l0 if d30_pts else None),
        "d30_closest_xy_mm": (d30_pts[0]["xy"] if d30_pts else None),
        "extent_front_points": extent_pts[:512],
        "front_points_all": front_all[:512],
        "front_uncovered_points_sample": uncovered[:64],
        "sectors_audit": sec_audit,
        "assumes_sector_h_le_l0_over_2": True,
    }


def v1_3_sector_union_extent(cfg: Dict[str, Any], l0: float) -> Dict[str, Any]:
    loc = v1_3_locality_cfg(cfg); secs = list(loc.get("headroom_sectors") or [])
    area = 0.0; lengths = []; widths = []
    for s in secs:
        L = float(s.get("length_mm") or 0.0); hw = float(s.get("half_width_mm") or 0.0)
        area += max(0.0, L) * max(0.0, 2.0 * hw); lengths.append(L); widths.append(hw)
    return {"sector_count": len(secs), "union_box_area_mm2": float(area),
            "max_length_l0": (max(lengths) / l0 if lengths else 0.0),
            "max_half_width_l0": (max(widths) / l0 if widths else 0.0),
            "sector_area_mm2": [round(max(0.0, float(s.get("length_mm") or 0.0)) * max(0.0, 2.0 * float(s.get("half_width_mm") or 0.0)), 8) for s in secs]}


def v1_3_widen_sectors_for_monotonic(cfg: Dict[str, Any], aud: Dict[str, Any], l0: float) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Preserve union; widen only sectors with audited front points outside current sector."""
    cfg_w = copy.deepcopy(cfg); loc = v1_3_locality_cfg(cfg_w); secs = list(loc.get("headroom_sectors") or [])
    fa = aud.get("front_extent") or {}
    pts = list(fa.get("front_points_all") or [])
    widened = []; added = None
    for si, sec in enumerate(secs):
        o = sec.get("origin_xy_mm") or [0.0, 0.0]; d = sec.get("direction_xy") or [0.0, 0.0]
        nv = math.hypot(float(d[0]), float(d[1]))
        if nv <= 1e-15: continue
        ux, uy = float(d[0]) / nv, float(d[1]) / nv
        outside = []
        for p in pts:
            dx = p["xy"][0] - float(o[0]); dy = p["xy"][1] - float(o[1])
            along = dx * ux + dy * uy; perp = abs(dx * (-uy) + dy * ux)
            if along >= -1e-12 and perp > float(sec.get("half_width_mm") or 0.0) + 1e-12:
                outside.append({"xy": p["xy"], "dist_l0": p.get("dist_l0"), "perp_l0": perp / l0})
        if outside:
            extent = max(x["perp_l0"] for x in outside) * l0
            new_hw = max(float(sec.get("half_width_mm") or 0.0), extent + 2.0 * l0)
            old_hw = float(sec.get("half_width_mm") or 0.0)
            if new_hw > old_hw + 1e-12:
                sec["half_width_mm"] = float(new_hw); sec["half_width_l0"] = float(new_hw / l0)
                sec["lateral_widened_by_monotonic_remedy"] = True
                sec["monotonic_widen_repeat"] = int(sec.get("repeat_index") or 0)
            widened.append({"sector_index": si, "old_half_width_l0": old_hw / l0, "new_half_width_l0": new_hw / l0,
                            "outside_front_points": len(outside), "outside_sample": sorted(outside, key=lambda z: -z["perp_l0"])[:8]})
    if not widened and pts:
        # No sector had lateral outside points: add an oriented sector toward closest uncovered front point.
        secs_cover = [p for p in pts if any(_v1_3_point_in_sector(p["xy"][0], p["xy"][1], s) for s in secs)]
        uncovered = [p for p in pts if not any(_v1_3_point_in_sector(p["xy"][0], p["xy"][1], s) for s in secs)]
        if uncovered:
            src = uncovered[0]
            hs = (aud.get("hotspots") or [{}])[0]
            origin = hs.get("tip_xy_mm") or (secs[0].get("origin_xy_mm") if secs else None)
            if origin is not None:
                vx, vy = src["xy"][0] - origin[0], src["xy"][1] - origin[1]
                dist = math.hypot(vx, vy)
                if dist > 1e-12:
                    ux, uy = vx / dist, vy / dist
                    perps = []
                    for p in pts:
                        dx = p["xy"][0] - origin[0]; dy = p["xy"][1] - origin[1]
                        if dx * ux + dy * uy >= -1e-12: perps.append(abs(dx * (-uy) + dy * ux))
                    extent = max(perps) if perps else 0.0
                    sec_new = {"origin_xy_mm": [float(origin[0]), float(origin[1])], "direction_xy": [float(ux), float(uy)],
                               "target_xy_mm": list(src["xy"]), "length_mm": float(dist + 2.0 * l0),
                               "length_l0": float((dist + 2.0 * l0) / l0),
                               "half_width_mm": float(extent + 2.0 * l0), "half_width_l0": float((extent + 2.0 * l0) / l0),
                               "h_required_mm": 0.5 * l0, "repeat_index": int((secs[-1].get("repeat_index") if secs else 0) or 0),
                               "increment_ahead_l0_this_repeat": 2.0,
                               "lateral_widen_proof": {"front_points_outside_current": len(uncovered),
                                                       "lateral_extent_l0": float(extent / l0),
                                                       "required_half_width_l0": float((extent + 2.0 * l0) / l0),
                                                       "sample": uncovered[:8]},
                               "direction_reason": "MONOTONIC_REMEDY_ADD_SECTOR_TOWARD_UNCOVERED_FRONT"}
                    secs.append(sec_new); added = sec_new
    loc = dict(loc); loc["headroom_sectors"] = secs
    loc["headroom_sector_max_lateral_l0_mult"] = max([float(s.get("half_width_l0") or 0.0) for s in secs] or [2.0])
    rr = ((cfg_w.get("cycle") or {}).get("refinement") or {}).get("reduced_refinement")
    if isinstance(rr, dict): rr["locality_v1_3"] = loc
    return cfg_w, {"schema": "V1_3_MONOTONIC_REMEDY_AUDIT_V1", "widened_triggered": bool(widened or added),
                   "widened_sectors": widened, "added_sector": added,
                   "union_preserved": True, "sector_count_before": len(cfg.get("cycle", {}).get("refinement", {}).get("reduced_refinement", {}).get("locality_v1_3", {}).get("headroom_sectors") or []),
                   "sector_count_after": len(secs)}


def v1_1_enlarge_headroom_spec(cfg: Dict[str, Any], local_patch: Optional[Dict[str, Any]],
                               hotspots: Sequence[Dict[str, Any]], *,
                               repeat_index: int = 1,
                               donor_tip_xy: Optional[Sequence[float]] = None,
                               front_audit: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    """Generic headroom enlargement: +2*l0 ahead/lateral per repeat around hotspot/hole-rim.

    Returns (cfg_enlarged, local_patch_enlarged, enlargement_record).
    """
    l0 = float(cfg.get("l0_mm") or 0.0)
    extra_l0 = 2.0 * float(max(1, int(repeat_index)))
    cfg_en = copy.deepcopy(cfg)
    rr = (((cfg_en.get("cycle") or {}).get("refinement") or {}).get("reduced_refinement") or {})
    v13en = v1_3_locality_enabled(cfg_en)
    loc_cfg = v1_3_locality_cfg(cfg_en)
    directional = rr.get("directional") if isinstance(rr.get("directional"), dict) else {}
    base_ahead = float(directional.get("ahead_l0_mult", 4.0))
    base_lat = float(directional.get("lateral_l0_mult", 2.0))
    directional["ahead_l0_mult"] = base_ahead + extra_l0
    directional["behind_l0_mult"] = float(directional.get("behind_l0_mult", 1.0))
    if not v13en:
        directional["lateral_l0_mult"] = base_lat + extra_l0
    else:
        directional["lateral_l0_mult"] = base_lat
    rr["directional"] = directional
    cg = cfg_en.get("coverage_guard") or (cfg_en.get("cycle") or {}).get("coverage_guard") or {}
    lp_cfg = cg.get("local_patch") if isinstance(cg.get("local_patch"), dict) else {}
    base_radius_l0 = float(lp_cfg.get("radius_l0_mult", 1.0))
    if not v13en:
        lp_cfg["radius_l0_mult"] = base_radius_l0 + extra_l0
    if cg:
        cg["local_patch"] = lp_cfg
    coords: List[List[float]] = []
    sector_dirs: List[Dict[str, Any]] = []
    pb_sector = tuple(float(x) for x in ((cfg.get("geometry") or {}).get("plate_bounds") or [0.0, 1.0, 0.0, 1.0]))
    sectors_cur = copy.deepcopy(list(loc_cfg.get("headroom_sectors") or [])) if v13en else []
    front_pts = list((front_audit or {}).get("extent_front_points") or [])
    all_front_pts = list((front_audit or {}).get("front_points_all") or [])
    max_lat_l0 = float(loc_cfg.get("headroom_sector_max_lateral_l0_mult") or 2.0) if v13en else float(base_lat)
    if not v13en:
        max_lat_l0 = max_lat_l0
    def _width_metrics(tx, ty, ux, uy, sec_cur=None):
        perps = []; angs = []; lat_outside = []; box_outside = []
        for p in front_pts:
            dx = p["xy"][0] - tx; dy = p["xy"][1] - ty
            along = dx * ux + dy * uy; sp = dx * (-uy) + dy * ux; perp = abs(sp)
            if along < -1e-12:
                continue
            perps.append(perp); angs.append(math.degrees(math.atan2(sp, max(along, 1e-12))))
            if sec_cur is not None:
                if perp > float(sec_cur.get("half_width_mm") or 0.0) + 1e-12:
                    lat_outside.append({"xy": p["xy"], "perp_l0": perp / l0, "dist_l0": p.get("dist_l0")})
                if not _v1_3_point_in_sector(p["xy"][0], p["xy"][1], sec_cur):
                    box_outside.append(p)
        union_outside = [p for p in all_front_pts if not any(_v1_3_point_in_sector(p["xy"][0], p["xy"][1], s) for s in sectors_cur)]
        extent = max(perps) if perps else 0.0
        return {"extent_mm": float(extent), "extent_l0": float(extent / l0),
                "required_half_width_mm": float(extent + 2.0 * l0),
                "required_half_width_l0": float((extent + 2.0 * l0) / l0),
                "angular_extent_deg": ([min(angs), max(angs)] if angs else None),
                "forward_front_points": len(perps), "lateral_outside_points": len(lat_outside),
                "lateral_outside_sample": sorted(lat_outside, key=lambda z: -z["perp_l0"])[:8],
                "box_outside_points": len(box_outside),
                "union_outside_points": len(union_outside),
                "union_outside_sample": sorted(union_outside, key=lambda z: z.get("dist_l0") or 0.0)[:8]}
    for hs in hotspots or []:
        if not isinstance(hs, dict):
            continue
        tip = hs.get("tip_xy_mm")
        if isinstance(tip, (list, tuple)) and len(tip) >= 2:
            tx, ty = float(tip[0]), float(tip[1])
            if v13en:
                target = hs.get("d50_closest_xy_mm") or hs.get("d30_closest_xy_mm")
                vec = None; dist_front = 0.0
                if isinstance(target, (list, tuple)) and len(target) >= 2:
                    vx, vy = float(target[0]) - tx, float(target[1]) - ty
                    dist_front = math.hypot(vx, vy)
                    if dist_front > 1.0e-12:
                        vec = [vx, vy]
                if vec is None:
                    nb = _nearest_plate_boundary(tx, ty, pb_sector)
                    vec = list(nb.get("direction_from_point_xy") or [1.0, 0.0])
                if vec is None or math.hypot(vec[0], vec[1]) <= 1.0e-12:
                    vec = [1.0, 0.0]
                nv = math.hypot(vec[0], vec[1])
                ux, uy = vec[0] / nv, vec[1] / nv
                d50 = hs.get("d50_min_dist_mm"); d30 = hs.get("d30_min_dist_mm")
                hd_l0 = None
                try:
                    hd_l0 = (float(d50) / l0 if d50 is not None else (float(d30) / l0 if d30 is not None else None))
                except Exception:
                    hd_l0 = None
                # Union preservation: only extend same-origin/same-direction sector; never rotate/remove prior sectors.
                matched = None
                for sec in sectors_cur:
                    o = sec.get("origin_xy_mm") or [None, None]
                    d = sec.get("direction_xy") or [0.0, 0.0]
                    if o[0] is None or o[1] is None:
                        continue
                    if math.hypot(float(o[0]) - tx, float(o[1]) - ty) <= 0.25 * l0 + 1e-12:
                        nv2 = math.hypot(float(d[0]), float(d[1]))
                        if nv2 > 1e-12 and (float(d[0]) * ux + float(d[1]) * uy) / nv2 >= 0.999999:
                            matched = sec; break
                if matched is not None:
                    wm = _width_metrics(tx, ty, ux, uy, matched)
                    old_hw = float(matched.get("half_width_mm") or base_lat * l0)
                    widen = bool(wm["lateral_outside_points"] > 0 and front_pts)
                    new_hw = max(old_hw, float(wm["required_half_width_mm"])) if widen else old_hw
                    new_len = float(matched.get("length_mm") or 0.0) + 2.0 * l0
                    matched.setdefault("union_history", []).append({"repeat_index": int(repeat_index), "added_length_l0": 2.0,
                                                                    "direction_xy": [float(matched.get("direction_xy", [ux, uy])[0]), float(matched.get("direction_xy", [ux, uy])[1])]})
                    matched.update({"length_mm": float(new_len), "length_l0": float(new_len / l0),
                                    "half_width_mm": float(new_hw), "half_width_l0": float(new_hw / l0),
                                    "repeat_index": int(repeat_index),
                                    "target_xy_mm": (list(target) if isinstance(target, (list, tuple)) else None),
                                    "headroom_before_l0": hd_l0, "increment_ahead_l0_this_repeat": 2.0,
                                    "angular_extent_deg": wm["angular_extent_deg"],
                                    "lateral_extent_l0": wm["extent_l0"],
                                    "required_half_width_l0": wm["required_half_width_l0"],
                                    "front_points_outside_current": int(wm["lateral_outside_points"]),
                                    "front_forward_points": int(wm["forward_front_points"]),
                                    "lateral_widening_proof": {"front_points_outside_current": int(wm["lateral_outside_points"]),
                                                               "lateral_extent_l0": wm["extent_l0"],
                                                               "required_half_width_l0": wm["required_half_width_l0"],
                                                               "sample": wm["lateral_outside_sample"]},
                                    "width_from_front_extent": bool(widen),
                                    "angular_extent_preserved": True})
                    sec_obj = matched
                else:
                    wm = _width_metrics(tx, ty, ux, uy, None)
                    new_len = float(dist_front) + 2.0 * l0
                    widen = bool(front_pts and wm["union_outside_points"] > 0 and wm["required_half_width_l0"] > base_lat)
                    hw_l0 = max(float(base_lat), float(wm["required_half_width_l0"])) if widen else float(base_lat)
                    hw = hw_l0 * l0
                    sec_obj = {"origin_xy_mm": [tx, ty], "direction_xy": [ux, uy],
                               "target_xy_mm": (list(target) if isinstance(target, (list, tuple)) else None),
                               "length_mm": float(new_len), "length_l0": float(new_len / l0),
                               "half_width_mm": float(hw), "half_width_l0": float(hw_l0),
                               "h_required_mm": 0.5 * l0, "repeat_index": int(repeat_index),
                               "headroom_before_l0": hd_l0,
                               "increment_ahead_l0_this_repeat": 2.0,
                               "union_history": [{"repeat_index": int(repeat_index), "added_length_l0": 2.0,
                                                  "direction_xy": [ux, uy]}],
                               "angular_extent_deg": wm["angular_extent_deg"],
                               "lateral_extent_l0": wm["extent_l0"],
                               "required_half_width_l0": wm["required_half_width_l0"],
                               "front_points_outside_current": int(wm["union_outside_points"]),
                               "front_forward_points": int(wm["forward_front_points"]),
                               "lateral_widening_proof": {"front_points_outside_current": int(wm["union_outside_points"]),
                                                          "lateral_extent_l0": wm["extent_l0"],
                                                          "required_half_width_l0": wm["required_half_width_l0"],
                                                          "sample": wm["union_outside_sample"]},
                               "width_from_front_extent": bool(widen),
                               "direction_reason": ("TOWARD_D50_D30_FRONT_AND_NEAREST_COARSE_H_GT_L0_HALF_BOUNDARY"
                                                    if isinstance(target, (list, tuple)) else "TOWARD_NEAREST_PLATE_BOUNDARY")}
                    sectors_cur.append(sec_obj)
                step = float(sec_obj["length_mm"])
                coords.extend([[tx, ty], [tx + ux * step, ty + uy * step]])
                sector_dirs.append(dict(sec_obj))
            else:
                coords.extend([[tx, ty], [tx + extra_l0 * l0, ty], [tx - extra_l0 * l0, ty],
                               [tx, ty + extra_l0 * l0], [tx, ty - extra_l0 * l0],
                               [tx + extra_l0 * l0, ty + extra_l0 * l0],
                               [tx + extra_l0 * l0, ty - extra_l0 * l0]])
    if v13en:
        max_lat_l0 = max([float(s.get("half_width_l0") or 0.0) for s in sectors_cur] or [float(base_lat)])
        loc_cfg = dict(loc_cfg); loc_cfg["headroom_sectors"] = sectors_cur
        loc_cfg["headroom_sector_max_lateral_l0_mult"] = float(max_lat_l0)
        rr["locality_v1_3"] = loc_cfg
    if not coords and donor_tip_xy is not None and len(donor_tip_xy) >= 2:
        tx, ty = float(donor_tip_xy[0]), float(donor_tip_xy[1])
        coords.extend([[tx, ty], [tx + extra_l0 * l0, ty], [tx, ty + extra_l0 * l0]] if not v13en
                      else [[tx, ty], [tx + extra_l0 * l0, ty]])
    old_level = int((local_patch or {}).get("patch_level") or 0) if isinstance(local_patch, dict) else 0
    new_spec = None
    if coords:
        new_spec = core.build_v1_1_shifted_prepatch_spec(
            cfg_en, coords, tip_xy_mm=donor_tip_xy, prev_tip_xy_mm=donor_tip_xy,
            patch_level=old_level + int(repeat_index), shift_l0_mult=extra_l0)
    lp_en = core.merge_coverage_local_patch_specs(local_patch, new_spec,
                                                  patch_level=old_level + int(repeat_index))
    if lp_en is not None and not v13en:
        lp_radius_l0 = float(lp_en.get("radius_l0_mult") or base_radius_l0)
        lp_en = dict(lp_en)
        lp_en["radius_l0_mult"] = lp_radius_l0 + extra_l0
        lp_en["radius_mm"] = float(lp_en["radius_l0_mult"]) * l0
        lp_en["patch_level"] = old_level + int(repeat_index)
    if v13en and lp_en is not None:
        lp_en = dict(lp_en)
        lp_en["radius_l0_mult"] = float(loc_cfg.get("headroom_sector_patch_radius_l0_mult", 1.0))
        lp_en["radius_mm"] = float(lp_en["radius_l0_mult"]) * l0
    rec = {
        "repeat_index": int(repeat_index),
        "extra_l0": float(extra_l0),
        "ahead_l0_mult": float(directional["ahead_l0_mult"]),
        "lateral_l0_mult": float(directional["lateral_l0_mult"]),
        "local_patch_radius_l0_mult": float(lp_cfg["radius_l0_mult"]),
        "patch_centers": int((lp_en or {}).get("centers_count") or 0),
        "patch_level": int((lp_en or {}).get("patch_level") or 0),
        "candidate_coords": len(coords),
        "v1_3_sector_based": bool(v13en),
        "whole_perimeter_enlargement": False if v13en else True,
        "lateral_unchanged_v1_3": bool(v13en and directional["lateral_l0_mult"] == base_lat),
        "sector_directions": sector_dirs,
        "headroom_sectors": copy.deepcopy(sectors_cur) if v13en else [],
        "sector_union_preserved": bool(v13en),
        "sector_union_count": len(sectors_cur) if v13en else 0,
        "sector_union_extent": v1_3_sector_union_extent(cfg_en, l0) if v13en else None,
        "sector_max_lateral_l0_mult": float(max_lat_l0),
        "sector_ahead_increment_l0": 2.0,
        "front_extent_summary": {k: (front_audit or {}).get(k) for k in ("target_headroom_l0_mult","d50_limiting_count","d30_limiting_count","front_limiting_count","front_covered_count","front_uncovered_count","front_coverage_pct","min_d50_l0","min_d30_l0","sectors_audit")},
        "direction": ("SECTOR_DIRECTIONAL_UNION_TO_BOUNDARY_OR_HOTSPOT" if v13en else "ALL_DIRECTIONS_LEGACY"),
    }
    return cfg_en, lp_en, rec


def v1_1_audit_start_headroom(cfg: Dict[str, Any], ref_out: Dict[str, Any],
                              donor_st: Any, l0: float, *,
                              trigger_l0_mult: float = 1.5,
                              target_headroom_l0_mult: float = 2.5,
                              minimum_headroom_l0_mult: Optional[float] = None) -> Dict[str, Any]:
    """Pre-solve new-mesh hotspot trigger-distance audit with geometry/graded-safety facts."""
    import live_odb_metrics_producer as live_prod
    def _cf(v):
        try:
            f = float(v)
            return f if math.isfinite(f) else None
        except (TypeError, ValueError):
            return None
    nodes_xy = ref_out.get("nodes") or {}
    elements: Dict[int, Sequence[int]] = {}
    for eid, conn in (ref_out.get("quads") or {}).items():
        elements[int(eid)] = list(conn)
    for eid, conn in (ref_out.get("tris") or {}).items():
        elements[int(eid)] = list(conn)
    d_node_new: Dict[int, float] = {}
    try:
        donor_nodes = getattr(donor_st, "mesh").nodes
        donor_d = getattr(donor_st, "d_node") or {}
        dkeys = [int(n) for n in donor_d if int(n) in donor_nodes]
        if dkeys:
            dxy = np.asarray([[donor_nodes[n][0], donor_nodes[n][1]] for n in dkeys], float)
            dvals = np.asarray([float(donor_d[n]) for n in dkeys], float)
            tree = cKDTree(dxy)
            for nid, xy in nodes_xy.items():
                _dd, ii = tree.query([float(xy[0]), float(xy[1])], k=1)
                d_node_new[int(nid)] = float(dvals[int(ii)])
    except Exception:
        d_node_new = {}
    ed: Dict[int, float] = {}
    for eid, conn in elements.items():
        vals = [d_node_new.get(int(n), 0.0) for n in conn if int(n) in nodes_xy]
        ed[int(eid)] = float(max(vals) if vals else 0.0)
    obs = live_prod.compute_live_observation_v1_1(
        nodes_xy, elements, ed, float(l0), increment=0, step="PRE_SOLVE_HEADROOM_CHECK",
        frame_value=0.0)
    hs_list = list(obs.get("hotspots") or [])
    if not hs_list and (obs.get("d50_min_dist_to_gt_half_mm") is not None
                        or obs.get("d30_min_dist_to_gt_half_mm") is not None):
        hs_list = [{
            "component_id": 0, "tip_xy_mm": obs.get("tip_xy_mm"),
            "d50_min_dist_to_gt_half_mm": obs.get("d50_min_dist_to_gt_half_mm"),
            "d30_min_dist_to_gt_half_mm": obs.get("d30_min_dist_to_gt_half_mm"),
            "d30_reaches_gt_half_boundary": obs.get("d30_reaches_gt_half_boundary"),
        }]
    trigger_lim = float(trigger_l0_mult) * float(l0)
    target_lim = float(target_headroom_l0_mult) * float(l0)
    min_mult = float(minimum_headroom_l0_mult) if minimum_headroom_l0_mult is not None else float(target_headroom_l0_mult)
    minimum_lim = min_mult * float(l0)
    insufficient_reasons: List[str] = []
    headroom_reasons: List[str] = []
    minimum_headroom_reasons: List[str] = []
    min_ok_all = True
    near_hole = False
    geom = cfg.get("geometry") or {}
    circles = []
    if geom.get("hole_center") is not None:
        circles.append((float(geom["hole_center"][0]), float(geom["hole_center"][1]),
                        float(geom.get("hole_radius", 0.0))))
    for v in geom.get("voids") or []:
        try:
            circles.append((float(v["x"]), float(v["y"]), float(v["r"])))
        except Exception:
            pass
    hole_clear = float(geom.get("hole_clearance_mm", 0.03))
    hs_out = []
    for k, hs in enumerate(hs_list):
        d50 = _cf(hs.get("d50_min_dist_to_gt_half_mm"))
        d30 = _cf(hs.get("d30_min_dist_to_gt_half_mm"))
        d30_reach = bool(hs.get("d30_reaches_gt_half_boundary", False))
        insuff = False
        if d50 is not None and d50 <= trigger_lim + 1e-12:
            insuff = True
            insufficient_reasons.append(f"HS{k}_D50_{d50/l0:.3f}L0_LE_{trigger_l0_mult:.3f}L0")
        if d30_reach or (d30 is not None and d30 <= 1e-12):
            insuff = True
            insufficient_reasons.append(f"HS{k}_D30_REACHES_BOUNDARY")
        head_ok = bool((d50 is None or d50 > target_lim + 1e-12) and not d30_reach
                       and (d30 is None or d30 > 1e-12))
        if not head_ok:
            headroom_reasons.append(f"HS{k}_HEADROOM_NOT_GT_{target_headroom_l0_mult:.2f}L0")
        min_ok = bool((d50 is None or d50 > minimum_lim + 1e-12) and not d30_reach
                      and (d30 is None or d30 > 1e-12))
        if not min_ok:
            min_ok_all = False
            minimum_headroom_reasons.append(f"HS{k}_HEADROOM_NOT_GT_{min_mult:.2f}L0")
        tip = hs.get("tip_xy_mm")
        tip_near_hole = False
        if isinstance(tip, (list, tuple)) and len(tip) >= 2:
            for cx, cy, r in circles:
                if math.hypot(float(tip[0]) - cx, float(tip[1]) - cy) <= r + hole_clear + 2.0 * float(l0) + 1e-12:
                    tip_near_hole = True
                    break
        near_hole = bool(near_hole or tip_near_hole)
        hs_out.append({
            "component_id": int(hs.get("component_id", k)),
            "tip_xy_mm": list(tip) if isinstance(tip, (list, tuple)) else None,
            "d50_closest_xy_mm": hs.get("d50_closest_xy_mm"),
            "d30_closest_xy_mm": hs.get("d30_closest_xy_mm"),
            "d50_min_dist_mm": d50, "d50_l0": (d50 / l0 if d50 is not None else None),
            "d30_min_dist_mm": d30, "d30_l0": (d30 / l0 if d30 is not None else None),
            "d30_reaches": bool(d30_reach),
            "insufficient": insuff, "headroom_ok": head_ok, "minimum_headroom_ok": min_ok,
            "tip_near_hole": tip_near_hole,
        })
    graded_safe = False
    try:
        mesh_obj = aic.MeshModel(
            nodes=ref_out["nodes"], quads=ref_out["quads"], tris=ref_out["tris"],
            n_top=set(ref_out.get("top_nids") or ()), n_bottom=set(ref_out.get("bottom_nids") or ()),
            n_pin=set(ref_out.get("pin_nids") or ()), elem_levels={}, parent_map={}, hanging_ties=[],
            slit_y=float(geom.get("slit_y", 0.0)), slit_a0=float(geom.get("slit_a0", 0.0)))
        elem_h = {int(e): element_char_size_mm(mesh_obj, int(e)) for e in elements}
        gs = core._graded_safety_cfg(cfg) if hasattr(core, "_graded_safety_cfg") else {}
        gm = compute_graded_safety_metrics(
            mesh_obj, d_node_new, elem_h, float(l0),
            fine_h_over_l0=float(gs.get("fine_h_over_l0", 0.5)),
            ring1_h_over_l0=float(gs.get("ring1_h_over_l0", 1.0)),
            early_threshold=float(gs.get("early_threshold", 0.30)),
            mature_threshold=float(gs.get("mature_threshold", 0.50)))
        graded_safe = bool(int(gm.get("d50_in_coarse_gt_half_count") or 0) == 0
                           and int(gm.get("d30_in_coarse_gt_ring1_count") or 0) == 0)
    except Exception:
        graded_safe = False
    front_extent = None
    if v1_3_locality_enabled(cfg):
        try:
            front_extent = v1_3_front_extent_audit(
                ref_out, donor_st, l0,
                list(v1_3_locality_cfg(cfg).get("headroom_sectors") or []),
                target_headroom_l0_mult=float(target_headroom_l0_mult))
        except Exception as exc:
            front_extent = {"schema": "V1_3_FRONT_EXTENT_AUDIT_V1", "error": str(exc)}
    return {
        "schema": "V1_1_START_HEADROOM_AUDIT_V1",
        "mesh_hash": _mesh_dict_content_hash(ref_out),
        "elems": len(elements),
        "trigger_l0_mult": float(trigger_l0_mult),
        "target_headroom_l0_mult": float(target_headroom_l0_mult),
        "minimum_headroom_l0_mult": float(min_mult),
        "hotspots": hs_out,
        "insufficient": bool(insufficient_reasons),
        "insufficient_reasons": insufficient_reasons,
        "headroom_ok": bool(headroom_reasons == []),
        "headroom_reasons": headroom_reasons,
        "minimum_headroom_ok": bool(minimum_headroom_reasons == []),
        "minimum_headroom_reasons": minimum_headroom_reasons,
        "tip_near_hole": bool(near_hole),
        "graded_safety_safe": bool(graded_safe),
        "explicit_geometry_exemption": bool(insufficient_reasons and near_hole and graded_safe),
        "front_extent": front_extent,
    }


def compute_graded_safety_metrics(mesh: aic.MeshModel, d_node: Dict[int, float],
                                  elem_h: Dict[int, float], l0: float,
                                  *,
                                  fine_h_over_l0: float = 0.5,
                                  ring1_h_over_l0: float = 1.0,
                                  early_threshold: float = 0.30,
                                  mature_threshold: float = 0.50) -> Dict[str, Any]:
    """REDUCED V1.1 graded safety mesh metrics on a solved equilibrium state.

    Checks element-level nodal max damage against element characteristic size h:
      - d >= mature_threshold (0.50) inside coarse h > fine_h_over_l0 * l0
      - d >= early_threshold  (0.30) inside coarse h > ring1_h_over_l0 * l0
    Damage in [0.30, 0.50) inside ring1 (0.5*l0 < h <= l0) is explicitly allowed.
    """
    fine_lim = float(fine_h_over_l0) * float(l0)
    ring1_lim = float(ring1_h_over_l0) * float(l0)
    d50_elems: List[int] = []
    d50_nodes: Set[int] = set()
    d50_max_d = 0.0
    d30_elems: List[int] = []
    d30_nodes: Set[int] = set()
    d30_max_d = 0.0
    for eid, conn in list(mesh.quads.items()) + list(mesh.tris.items()):
        hval = float(elem_h.get(eid, 0.0))
        d_el_max = max((float(d_node.get(int(n), 0.0)) for n in conn), default=0.0)
        if d_el_max >= float(mature_threshold) - 1e-12 and hval > fine_lim + 1e-12:
            d50_elems.append(int(eid))
            d50_max_d = max(d50_max_d, d_el_max)
            for n in conn:
                if float(d_node.get(int(n), 0.0)) >= float(mature_threshold) - 1e-12:
                    d50_nodes.add(int(n))
        if d_el_max >= float(early_threshold) - 1e-12 and hval > ring1_lim + 1e-12:
            d30_elems.append(int(eid))
            d30_max_d = max(d30_max_d, d_el_max)
            for n in conn:
                if float(d_node.get(int(n), 0.0)) >= float(early_threshold) - 1e-12:
                    d30_nodes.add(int(n))
    d50_ids = sorted(n for n in d50_nodes if n in mesh.nodes)
    d30_ids = sorted(n for n in d30_nodes if n in mesh.nodes)
    return {
        "graded_safety_enabled": True,
        "graded_fine_h_over_l0": float(fine_h_over_l0),
        "graded_ring1_h_over_l0": float(ring1_h_over_l0),
        "graded_early_threshold": float(early_threshold),
        "graded_mature_threshold": float(mature_threshold),
        "d50_in_coarse_gt_half_count": int(len(d50_elems)),
        "d50_in_coarse_gt_half_eids": sorted(d50_elems)[:64],
        "d50_in_coarse_gt_half_max_d": float(d50_max_d if d50_elems else 0.0),
        "d50_in_coarse_gt_half_node_ids": d50_ids[:256],
        "d50_in_coarse_gt_half_xy_mm": [
            [float(mesh.nodes[n][0]), float(mesh.nodes[n][1])] for n in d50_ids[:256]
        ],
        "d30_in_coarse_gt_ring1_count": int(len(d30_elems)),
        "d30_in_coarse_gt_ring1_eids": sorted(d30_elems)[:64],
        "d30_in_coarse_gt_ring1_max_d": float(d30_max_d if d30_elems else 0.0),
        "d30_in_coarse_gt_ring1_node_ids": d30_ids[:256],
        "d30_in_coarse_gt_ring1_xy_mm": [
            [float(mesh.nodes[n][0]), float(mesh.nodes[n][1])] for n in d30_ids[:256]
        ],
    }


def compute_coverage_guard_metrics(mesh: aic.MeshModel, d_node: Dict[int, float],
                                    baseline_d_lb: Optional[Dict[int, float]],
                                    cfg: Dict[str, Any],
                                    tip_xy_mm: Optional[Sequence[Any]] = None) -> Dict[str, Any]:
    """Compute generic post-cycle coverage-guard evidence on the solved receiver mesh.

    Raw fields only; rejection reasons are generated by the driver's pure evaluator so
    the policy thresholds remain in the driver config and are unit-testable offline.
    """
    guard = cfg.get("coverage_guard") or (cfg.get("cycle") or {}).get("coverage_guard") or {}
    if not bool(guard.get("enabled", False)):
        return {"enabled": False}
    l0 = float(cfg["l0_mm"])
    dmg_thr = float(guard.get("damage_threshold", 0.15))
    h_limit = float(guard.get("refined_h_over_l0", 0.5)) * l0
    hot_thr = float(guard.get("hotspot_damage_threshold", 0.30))
    hot_min = max(1, int(guard.get("hotspot_min_nodes", 1)))
    base_lb = baseline_d_lb or {}
    rg_cov = ((cfg.get("cycle") or {}).get("refinement") or {}).get("red_green") or {}
    corr_cov = rg_cov.get("corridor") if isinstance(rg_cov.get("corridor"), dict) else {}
    hole_clear = float(corr_cov.get("hole_clearance_mm", guard.get("hole_clearance_mm", 0.0)))
    geom_cov = cfg.get("geometry") or {}
    hole_pockets = []
    for v in geom_cov.get("voids") or []:
        hole_pockets.append((float(v["x"]), float(v["y"]), float(v["r"])))
    if not hole_pockets and geom_cov.get("hole_center") is not None:
        hole_pockets.append((float(geom_cov["hole_center"][0]), float(geom_cov["hole_center"][1]),
                             float(geom_cov["hole_radius"])))
    hole_exempt: Dict[int, float] = {}
    boundary_exempt: Dict[int, float] = {}
    pb_cov = tuple(float(x) for x in (geom_cov.get("plate_bounds") or [0.0, 1.0, 0.0, 1.0]))
    exclude_boundary_low = bool(guard.get("exclude_plate_boundary_low_damage", False))
    boundary_max_d = float(guard.get("plate_boundary_exclude_max_d", hot_thr))
    elem_h = {eid: element_char_size_mm(mesh, eid) for eid in list(mesh.quads) + list(mesh.tris)}
    node_refined: Dict[int, bool] = {}
    node_coarse: Dict[int, bool] = {}
    for eid, conn in list(mesh.quads.items()) + list(mesh.tris.items()):
        ref = elem_h[eid] <= h_limit + 1e-12
        for n in conn:
            if ref:
                node_refined[n] = True
            else:
                node_coarse[n] = True
    dmg_out_new = []
    dmg_out_all = []
    for n, d in d_node.items():
        if float(d) < dmg_thr:
            continue
        in_ref = bool(node_refined.get(n, False))
        if in_ref:
            continue
        if hole_clear > 0.0 and n in mesh.nodes and hole_pockets:
            x_n, y_n = mesh.nodes[n]
            if any(math.hypot(x_n - hx, y_n - hy) - hr < hole_clear - 1e-12
                   for hx, hy, hr in hole_pockets):
                hole_exempt[int(n)] = float(d)
                continue
        if exclude_boundary_low and n in mesh.nodes and float(d) < boundary_max_d:
            x_n, y_n = mesh.nodes[n]
            if (abs(x_n - pb_cov[0]) <= 1.0e-7 or abs(x_n - pb_cov[1]) <= 1.0e-7
                    or abs(y_n - pb_cov[2]) <= 1.0e-7 or abs(y_n - pb_cov[3]) <= 1.0e-7):
                boundary_exempt[int(n)] = float(d)
                continue
        dmg_out_all.append(n)
        if float(base_lb.get(n, 0.0)) < dmg_thr:
            dmg_out_new.append(n)
    new_max_d = max((float(d_node[n]) for n in dmg_out_new), default=0.0)
    all_max_d = max((float(d_node[n]) for n in dmg_out_all), default=0.0)

    def _components(good: set) -> List[List[int]]:
        adj: Dict[int, set] = {n: set() for n in good}
        for conn in list(mesh.quads.values()) + list(mesh.tris.values()):
            g = [int(n) for n in conn if int(n) in good]
            for a in g:
                for b in g:
                    if a != b:
                        adj[a].add(b)
        seen = set()
        comps = []
        for n in sorted(good):
            if n in seen:
                continue
            stack = [n]; seen.add(n); comp = []
            while stack:
                u = stack.pop(); comp.append(u)
                for v in adj[u]:
                    if v not in seen:
                        seen.add(v); stack.append(v)
            if len(comp) >= hot_min:
                comps.append(comp)
        return comps

    good_solved = {int(n) for n, d in d_node.items() if float(d) >= hot_thr}
    good_base = {int(n) for n, d in base_lb.items() if float(d) >= hot_thr and int(n) in mesh.nodes}
    comps_solved = _components(good_solved)
    comps_base = _components(good_base)

    def _secondary_outside_counts(comps: List[List[int]], dmap: Dict[int, float]) -> Dict[str, Any]:
        if not comps:
            return {"total": 0, "primary": None, "secondary": 0,
                    "secondary_outside_refined": 0, "outside_components": []}
        peak_d = {i: max(float(dmap.get(n, 0.0)) for n in comp) for i, comp in enumerate(comps)}
        primary = max(range(len(comps)), key=lambda i: (peak_d[i], len(comps[i])))
        secondary = [comp for i, comp in enumerate(comps) if i != primary]
        outside_cnt = 0
        details: List[Dict[str, Any]] = []
        for comp in secondary:
            out_nodes = [int(n) for n in comp
                         if (not node_refined.get(n, False)) and int(n) not in hole_exempt
                         and int(n) not in boundary_exempt]
            if not out_nodes:
                continue
            outside_cnt += 1
            xy_out = [mesh.nodes[n] for n in out_nodes if n in mesh.nodes]
            if not xy_out:
                continue
            xs = [float(p[0]) for p in xy_out]; ys = [float(p[1]) for p in xy_out]
            details.append({
                "node_count": len(comp), "outside_node_count": len(out_nodes),
                "centroid_xy_mm": [sum(xs) / len(xs), sum(ys) / len(ys)],
                "bbox_mm": [min(xs), min(ys), max(xs), max(ys)],
                "outside_node_xy_mm": [[float(x), float(y)] for x, y in xy_out[:64]],
            })
        return {"total": len(comps), "primary": primary, "secondary": len(secondary),
                "secondary_outside_refined": int(outside_cnt),
                "outside_components": details}

    sec_solved = _secondary_outside_counts(comps_solved, d_node)
    sec_base = _secondary_outside_counts(comps_base, base_lb)

    tx = ty = None
    if tip_xy_mm is not None and len(tip_xy_mm) >= 2 and tip_xy_mm[0] is not None and tip_xy_mm[1] is not None:
        tx, ty = float(tip_xy_mm[0]), float(tip_xy_mm[1])
    elif d_node:
        hi = [(float(d), int(n)) for n, d in d_node.items() if float(d) >= 0.5]
        if hi:
            _, ntip = max(hi, key=lambda t: mesh.nodes[t[1]][0])
        else:
            ntip = max(d_node, key=lambda n: float(d_node[n]))
        tx, ty = float(mesh.nodes[ntip][0]), float(mesh.nodes[ntip][1])

    coarse_eids_all = [eid for eid, h in elem_h.items() if h > h_limit + 1e-12]
    coarse_hole_exempt: List[Tuple[float, int, float, float]] = []
    coarse_eids: List[int] = []
    if hole_clear > 0.0 and hole_pockets:
        for eid in coarse_eids_all:
            cx, cy = _elem_centroid(mesh, eid)
            if any(math.hypot(cx - hx, cy - hy) - hr < hole_clear - 1e-12
                   for hx, hy, hr in hole_pockets):
                coarse_hole_exempt.append((float(elem_h[eid]), int(eid), float(cx), float(cy)))
            else:
                coarse_eids.append(eid)
        coarse_hole_exempt.sort(reverse=True)
    else:
        coarse_eids = list(coarse_eids_all)
    tip_boundary_dist = None
    nearest_coarse_centroid = None
    tip_nearest_coarse_eid = None
    tip_nearest_coarse_centroid_xy = None
    tip_nearest_coarse_bbox = None
    if tx is not None and ty is not None and coarse_eids:
        best_c = float("inf")
        best_e = None
        for eid in coarse_eids:
            conn = mesh.quads.get(eid) or mesh.tris.get(eid) or ()
            pts = [mesh.nodes[n] for n in conn]
            d = _point_to_polygon_distance(tx, ty, pts)
            if d < best_c:
                best_c = d; best_e = eid
        tip_boundary_dist = float(best_c)
        if best_e is not None:
            cx, cy = _elem_centroid(mesh, best_e)
            nearest_coarse_centroid = float(math.hypot(tx - cx, ty - cy))
            conn = mesh.quads.get(best_e) or mesh.tris.get(best_e) or ()
            pts = [mesh.nodes[n] for n in conn]
            tip_nearest_coarse_eid = int(best_e)
            tip_nearest_coarse_centroid_xy = [float(cx), float(cy)]
            tip_nearest_coarse_bbox = [float(min(p[0] for p in pts)), float(min(p[1] for p in pts)),
                                       float(max(p[0] for p in pts)), float(max(p[1] for p in pts))]
    ahead_l0 = float(guard.get("ahead_h_guard_l0", 4.0))
    ahead_total = 0
    ahead_coarse = []
    ahead_hole_exempt = []
    active_coarse = set(coarse_eids)
    if tx is not None and ty is not None and ahead_l0 > 0.0:
        ahead_r = ahead_l0 * l0
        for eid, hval in elem_h.items():
            cx, cy = _elem_centroid(mesh, eid)
            dx = cx - tx
            if dx >= -1e-12 and math.hypot(dx, cy - ty) <= ahead_r + 1e-12:
                ahead_total += 1
                if hval > h_limit + 1e-12:
                    if eid in active_coarse:
                        ahead_coarse.append((float(hval), int(eid), float(cx), float(cy)))
                    else:
                        ahead_hole_exempt.append((float(hval), int(eid), float(cx), float(cy)))
    ahead_coarse.sort(reverse=True)
    ahead_hole_exempt.sort(reverse=True)
    out_cov = {
        "enabled": True,
        "damage_threshold": dmg_thr,
        "refined_h_limit_mm": float(h_limit),
        "hotspot_damage_threshold": hot_thr,
        "hotspot_min_nodes": int(hot_min),
        "tip_margin_l0": float(guard.get("tip_margin_l0", 2.0)),
        "n_elems": len(elem_h),
        "n_coarse_elems_all": len(coarse_eids_all),
        "n_coarse_elems": len(coarse_eids),
        "coarse_hole_clearance_excluded_elems": len(coarse_hole_exempt),
        "coarse_hole_clearance_excluded_max_h_mm": float(coarse_hole_exempt[0][0]) if coarse_hole_exempt else 0.0,
        "coarse_hole_clearance_excluded_eids": sorted(int(t[1]) for t in coarse_hole_exempt)[:20],
        "damage_outside_refined_new_nodes": len(dmg_out_new),
        "damage_outside_refined_all_nodes": len(dmg_out_all),
        "damage_outside_refined_new_max_d": float(new_max_d),
        "damage_outside_refined_all_max_d": float(all_max_d),
        "damage_outside_refined_new_node_ids": sorted(int(n) for n in dmg_out_new)[:256],
        "damage_outside_refined_new_node_xy_mm": [
            [float(mesh.nodes[int(n)][0]), float(mesh.nodes[int(n)][1])]
            for n in sorted(int(x) for x in dmg_out_new)[:256] if int(n) in mesh.nodes
        ],
        "damage_outside_refined_all_node_xy_mm": [
            [float(mesh.nodes[int(n)][0]), float(mesh.nodes[int(n)][1])]
            for n in sorted(int(x) for x in dmg_out_all)[:256] if int(n) in mesh.nodes
        ],
        "hole_clearance_mm": float(hole_clear),
        "damage_hole_clearance_excluded_nodes": len(hole_exempt),
        "damage_hole_clearance_excluded_max_d": float(max(hole_exempt.values())) if hole_exempt else 0.0,
        "damage_hole_clearance_excluded_node_ids": sorted(hole_exempt)[:20],
        "damage_plate_boundary_low_d_excluded_nodes": len(boundary_exempt),
        "damage_plate_boundary_low_d_excluded_max_d": float(max(boundary_exempt.values())) if boundary_exempt else 0.0,
        "damage_plate_boundary_low_d_excluded_node_ids": sorted(boundary_exempt)[:20],
        "damage_plate_boundary_exclude_max_d": float(boundary_max_d),
        "damage_plate_boundary_exclusion_enabled": bool(exclude_boundary_low),
        "secondary_hotspot_count": len(comps_solved),
        "secondary_hotspot_baseline_count": len(comps_base),
        "secondary_hotspot_sizes": [len(c) for c in comps_solved],
        "secondary_hotspot_components_total": sec_solved["total"],
        "secondary_hotspot_components_secondary": sec_solved["secondary"],
        "secondary_hotspot_outside_refined_count": sec_solved["secondary_outside_refined"],
        "secondary_hotspot_outside_refined_baseline_count": sec_base["secondary_outside_refined"],
        "secondary_hotspot_outside_refined_components": sec_solved["outside_components"],
        "tip_ahead_h_guard_l0": ahead_l0,
        "tip_ahead_4l0_total_elems": int(ahead_total),
        "tip_ahead_4l0_coarse_elems": len(ahead_coarse),
        "tip_ahead_4l0_coarse_max_h_mm": float(ahead_coarse[0][0]) if ahead_coarse else 0.0,
        "tip_ahead_4l0_coarse_sample": [
            {"h_mm": h, "eid": eid, "cx": cx, "cy": cy} for h, eid, cx, cy in ahead_coarse[:5]
        ],
        "tip_ahead_4l0_coarse_all_sample": [
            {"h_mm": h, "eid": eid, "cx": cx, "cy": cy} for h, eid, cx, cy in ahead_coarse[:256]
        ],
        "tip_ahead_4l0_hole_clearance_excluded_elems": len(ahead_hole_exempt),
        "tip_ahead_4l0_hole_clearance_excluded_max_h_mm": float(ahead_hole_exempt[0][0]) if ahead_hole_exempt else 0.0,
        "tip_ahead_4l0_hole_clearance_excluded_sample": [
            {"h_mm": h, "eid": eid, "cx": cx, "cy": cy} for h, eid, cx, cy in ahead_hole_exempt[:5]
        ],
        "tip_xy_mm": [tx, ty] if tx is not None else None,
        "tip_to_coarse_refined_boundary_mm": tip_boundary_dist,
        "tip_to_coarse_refined_boundary_l0": (tip_boundary_dist / l0) if tip_boundary_dist is not None else None,
        "tip_to_nearest_coarse_elem_centroid_mm": nearest_coarse_centroid,
        "tip_nearest_coarse_elem_eid": tip_nearest_coarse_eid,
        "tip_nearest_coarse_elem_centroid_xy_mm": tip_nearest_coarse_centroid_xy,
        "tip_nearest_coarse_elem_bbox_mm": tip_nearest_coarse_bbox,
    }
    gs = guard.get("graded_safety") or {}
    if bool(gs.get("enabled", False)):
        g_metrics = compute_graded_safety_metrics(
            mesh, d_node, elem_h, l0,
            fine_h_over_l0=float(gs.get("fine_h_over_l0", 0.5)),
            ring1_h_over_l0=float(gs.get("ring1_h_over_l0", 1.0)),
            early_threshold=float(gs.get("early_threshold", 0.30)),
            mature_threshold=float(gs.get("mature_threshold", 0.50)),
        )
        out_cov.update(g_metrics)
        viol_ids = sorted(set(g_metrics["d50_in_coarse_gt_half_node_ids"])
                          | set(g_metrics["d30_in_coarse_gt_ring1_node_ids"]))
        viol_xy = [[float(mesh.nodes[n][0]), float(mesh.nodes[n][1])] for n in viol_ids if n in mesh.nodes]
        out_cov["damage_outside_refined_new_nodes"] = len(viol_ids)
        out_cov["damage_outside_refined_new_node_ids"] = viol_ids[:256]
        out_cov["damage_outside_refined_new_node_xy_mm"] = viol_xy[:256]
        out_cov["coarse_h_incident_node_xy_mm"] = viol_xy[:256]
    return out_cov


def bc_collar_nodes(mesh: aic.MeshModel, cfg: Dict[str, Any]) -> List[int]:
    """Select BC-collar nodes (damage DOF3 clamped to 0) for the configured BC regions."""
    bcc = (cfg.get("geometry") or {}).get("bc_collar") or {}
    if not bool(bcc.get("enabled", False)):
        return []
    radius = float(bcc.get("radius_mm", 0.0))
    sets = set(str(x) for x in (bcc.get("include_nodesets") or []))
    base: List[int] = []
    if "N_TOP" in sets:
        base.extend(sorted(mesh.n_top))
    if "N_BOTTOM" in sets:
        base.extend(sorted(mesh.n_bottom))
    if "N_PIN" in sets:
        base.extend(sorted(mesh.n_pin))
    base.extend(int(n) for n in (bcc.get("explicit_nodes") or []))
    base_set = sorted(set(n for n in base if n in mesh.nodes))
    if radius <= 0.0 or not base_set:
        return base_set
    collar = set(base_set)
    base_xy = [mesh.nodes[n] for n in base_set]
    for nid, (x, y) in mesh.nodes.items():
        for bx, by in base_xy:
            if (x - bx) ** 2 + (y - by) ** 2 <= radius * radius + 1e-18:
                collar.add(int(nid))
                break
    return sorted(collar)


def write_mesh_damage_snapshot(adir: Path, *, attempt_id: str, cycle: int, attempt_index: int,
                               phase: str, case_id: str, status: Optional[str],
                               label: str, u2_mm: Optional[float], rf2_kN: Optional[float],
                               mesh: aic.MeshModel, d_node: Dict[int, float],
                               d_elem: Dict[int, float], tip_xy_mm: Optional[Sequence[Any]],
                               accepted: Optional[bool] = None) -> Path:
    """Write compact lightweight per-attempt mesh+damage snapshot for harvesting/plotting."""
    def _r(v: Any, nd: int = 6) -> Optional[float]:
        if v is None:
            return None
        try:
            f = float(v)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(f):
            return None
        return round(f, nd)
    payload = {
        "schema": "AUTONOMOUS_DRIVER_MESH_DAMAGE_SNAPSHOT_V1",
        "attempt_id": attempt_id,
        "cycle": int(cycle),
        "attempt_index": int(attempt_index),
        "phase": phase,
        "accepted": accepted,
        "status": status,
        "label": label,
        "case_id": case_id,
        "u2_mm": _r(u2_mm, 8),
        "rf2_kN": _r(rf2_kN, 6),
        "max_d": _r(max(d_node.values()) if d_node else None, 6),
        "tip_xy_mm": (None if not tip_xy_mm or tip_xy_mm[0] is None
                      else [_r(tip_xy_mm[0], 6), _r(tip_xy_mm[1], 6)]),
        "nodes": [[int(n), _r(xy[0]), _r(xy[1])] for n, xy in sorted(mesh.nodes.items())],
        "quads": [[int(e), *[int(c) for c in conn]] for e, conn in sorted(mesh.quads.items())],
        "tris": [[int(e), *[int(c) for c in conn]] for e, conn in sorted(mesh.tris.items())],
        "d_node": [[int(n), _r(v, 4)] for n, v in sorted(d_node.items())],
        "d_elem": [[int(e), _r(v, 4)] for e, v in sorted(d_elem.items())],
    }
    path = adir / "mesh_damage_snapshot.json"
    _write_lf(path, json.dumps(payload, separators=(",", ":"), sort_keys=False) + "\n")
    return path


def select_cavity_eids(base_st: aic.CommittedState, donor_st: aic.CommittedState,
                       cfg: Dict[str, Any], cycle: int) -> Tuple[List[int], Dict[str, Any]]:
    """Dynamic damage/tip-driven cavity on the base mesh with path-ahead + h<=l0/2 guards."""
    cav = cfg["cycle"]["refinement"]["cavity"]
    m0 = base_st.mesh
    cinfo = donor_damage_corridor(donor_st, cfg, cycle)
    bounds = cinfo["corridor_bounds_mm"]
    x_lo, x_hi = float(bounds["x_lo"]), float(bounds["x_hi"])
    y_lo, y_hi = float(bounds["y_lo"]), float(bounds["y_hi"])
    holes = [(p["x"], p["y"], p["r"]) for p in cinfo["_pockets"]]
    hole_clear = float(cinfo["hole_clearance_mm"])
    min_area = float(cav.get("min_elem_area_mm2", 0.0))

    cands = set()
    for eid, conn in list(m0.quads.items()) + list(m0.tris.items()):
        cx = sum(m0.nodes[n][0] for n in conn) / float(len(conn))
        cy = sum(m0.nodes[n][1] for n in conn) / float(len(conn))
        if not (x_lo - 1e-12 <= cx <= x_hi + 1e-12 and y_lo - 1e-12 <= cy <= y_hi + 1e-12):
            continue
        if _elem_area(m0, eid) <= min_area:
            continue
        if holes and hole_clear > 0.0:
            if any(math.hypot(cx - hx, cy - hy) - hr < hole_clear - 1e-12 for hx, hy, hr in holes):
                continue
        cands.add(eid)

    # keep largest edge-connected component (build_ratio_cavity_mesh expects one simple boundary)
    if cands:
        conn_of = {e: (m0.quads.get(e) or m0.tris.get(e)) for e in cands}
        edge_to: Dict[Tuple[int, int], List[int]] = {}
        for e, conn in conn_of.items():
            k = len(conn)
            for i in range(k):
                a, b = int(conn[i]), int(conn[(i + 1) % k])
                edge_to.setdefault((a, b) if a < b else (b, a), []).append(e)
        seen = set()
        comps: List[List[int]] = []
        for e in sorted(cands):
            if e in seen:
                continue
            stack = [e]
            comp = []
            seen.add(e)
            while stack:
                cur = stack.pop()
                comp.append(cur)
                cc = conn_of[cur]
                k = len(cc)
                for i in range(k):
                    a, b = int(cc[i]), int(cc[(i + 1) % k])
                    ek = (a, b) if a < b else (b, a)
                    for nb in edge_to.get(ek, []):
                        if nb not in seen:
                            seen.add(nb)
                            stack.append(nb)
            comps.append(sorted(comp))
        comps.sort(key=lambda c: (-len(c), c[0]))
        kept = comps[0]
        dropped = sum(len(c) for c in comps[1:])
    else:
        kept = []
        dropped = 0
    guard = cinfo["path_ahead_guard"]
    if guard.get("enabled"):
        max_x = max((_elem_centroid(m0, e)[0] for e in kept), default=None)
        allowed = float(guard["front_x_mm"]) + float(guard["max_ahead_mm"]) + 1e-6
        if max_x is not None and max_x > allowed:
            raise RuntimeError(
                f"PATH_AHEAD_GUARD_VIOLATION: selected x={max_x:.8f} > allowed {allowed:.8f}")
        guard.update({"max_selected_x_mm": None if max_x is None else float(max_x),
                      "passed": True})
    h_guard = donor_h_guard_eval(
        m0, cfg, cycle, bounds, tip_xy_mm=tuple(cinfo["tip_xy_mm"]),
        pockets=cinfo["_pockets"], hole_clearance=hole_clear,
        band_centers=h_guard_band_centers(donor_st, cinfo["tip_xy_mm"]))
    info = {k: v for k, v in cinfo.items() if not k.startswith("_")}
    info.update({
        "cavity_eids_count": len(kept),
        "connected_components": len(comps) if cands else 0,
        "dropped_small_components_eids": int(dropped),
        "donor_h_guard": h_guard,
    })
    return kept, info


def coverage_guard_enlarged_cfg(cfg: Dict[str, Any], coverage_enlarge_level: int = 0
                                ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Generic coarse-ahead guard correction: enlarge the damage-derived process-zone
    refinement band and h-guard evaluation radius by one guard width per retry level.
    Leaves configured physics, UEL, multi-hotspot disc radius, gates and snap policy unchanged."""
    lvl = max(0, int(coverage_enlarge_level or 0))
    eff = cfg
    hg_base = dict(cfg.get("donor_h_guard") or {})
    l0 = float(cfg.get("l0_mm") or 0.0)
    cg = cfg.get("coverage_guard") or (cfg.get("cycle") or {}).get("coverage_guard") or {}
    guard_l0 = float(cg.get("ahead_h_guard_l0", 4.0))
    step_l0 = float(cg.get("coarse_ahead_enlarge_step_l0", guard_l0))
    base_eval = float(hg_base.get("eval_radius_l0_mult", hg_base.get("tip_radius_l0_mult", 3.0)))
    base_refine = float(hg_base.get("refine_radius_l0_mult", base_eval + 3.0))
    meta: Dict[str, Any] = {
        "enabled": bool(lvl > 0), "level": lvl, "guard_ahead_l0": guard_l0,
        "enlarge_step_l0": step_l0, "base_eval_radius_l0": base_eval,
        "base_refine_radius_l0": base_refine, "effective_eval_radius_l0": base_eval,
        "effective_refine_radius_l0": base_refine, "corridor_half_height_mm_before": None,
        "corridor_half_height_mm_after": None,
        "rule": "coarse-ahead-only guard rejection enlarges damage-derived path-ahead refinement band; advance unchanged",
    }
    if lvl <= 0:
        return eff, meta
    if l0 <= 0.0 or guard_l0 <= 0.0 or step_l0 <= 0.0:
        raise ValueError("coverage_guard enlargement requires l0, ahead_h_guard_l0 and step > 0")
    eff = copy.deepcopy(cfg)
    effective_radius_l0 = guard_l0 + float(lvl) * step_l0
    hg = dict(eff.get("donor_h_guard") or {})
    hg["eval_radius_l0_mult"] = max(base_eval, effective_radius_l0)
    hg["refine_radius_l0_mult"] = max(base_refine, effective_radius_l0)
    eff["donor_h_guard"] = hg
    rg = ((eff.get("cycle") or {}).get("refinement") or {}).get("red_green")
    if isinstance(rg, dict):
        base_allowed = int(rg.get("allowed_max_level", 1))
        base_iters = int(rg.get("max_refinement_iterations", base_allowed))
        # Each enlargement level adds an outer coarse ring that requires a red-green
        # convergence cascade; give two extra refinement passes per enlargement level.
        extra_passes = 2 * int(lvl)
        rg["allowed_max_level"] = base_allowed + extra_passes
        rg["max_refinement_iterations"] = base_iters + extra_passes
        meta["allowed_max_level_before"] = base_allowed
        meta["allowed_max_level_after"] = int(rg["allowed_max_level"])
        meta["max_refinement_iterations_before"] = base_iters
        meta["max_refinement_iterations_after"] = int(rg["max_refinement_iterations"])
        if isinstance(rg.get("corridor"), dict):
            corr = dict(rg["corridor"])
            before = float(corr.get("half_height_mm", max(0.05, 6.0 * l0)))
            after = before + float(lvl) * guard_l0 * l0
            corr["half_height_mm"] = after
            rg["corridor"] = corr
            meta["corridor_half_height_mm_before"] = before
            meta["corridor_half_height_mm_after"] = after
    meta["effective_eval_radius_l0"] = float(hg["eval_radius_l0_mult"])
    meta["effective_refine_radius_l0"] = float(hg["refine_radius_l0_mult"])
    meta["effective_eval_radius_mm"] = float(hg["eval_radius_l0_mult"]) * l0
    meta["effective_refine_radius_mm"] = float(hg["refine_radius_l0_mult"]) * l0
    return eff, meta


def u2_hold_not_below_accepted(u2_hold: float, accepted_donor_u2: float,
                               *, tol_mm: float = 1.0e-8) -> bool:
    """Compare reported hold vs accepted donor displacement with decimal-rounding tolerance."""
    return float(u2_hold) >= float(accepted_donor_u2) - abs(float(tol_mm))


def apply_v42_wedge_narrowing(predictive_context: Optional[Dict[str, Any]],
                              level: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not isinstance(predictive_context, dict) or not level:
        return predictive_context
    out = copy.deepcopy(predictive_context)
    core_deg = float(level.get("core_half_angle_deg", 30.0))
    ring1_deg = float(level.get("ring1_half_angle_deg", 60.0))
    ring2_deg = float(level.get("ring2_half_angle_deg", 75.0))
    if not (0.0 < core_deg <= ring1_deg <= ring2_deg < 90.0):
        raise ValueError(f"invalid wedge narrowing angles: {core_deg}/{ring1_deg}/{ring2_deg}")
    cores = [math.cos(math.radians(core_deg)), math.cos(math.radians(ring1_deg)),
             math.cos(math.radians(ring2_deg))]
    for key in ("capsules", "hole_secondary_sectors"):
        for cap in out.get(key) or []:
            if key == "capsules" and not (cap.get("wedge_enabled") or cap.get("role") == "secondary_hole_sector"):
                continue
            if key == "hole_secondary_sectors" and not cap.get("wedge_enabled"):
                continue
            cap["wedge_enabled"] = True
            cap["wedge_core_half_angle_deg"] = core_deg
            cap["wedge_ring1_half_angle_deg"] = ring1_deg
            cap["wedge_ring2_half_angle_deg"] = ring2_deg
            cap["wedge_core_cosine_min"] = cores[0]
            cap["wedge_ring1_cosine_min"] = cores[1]
            cap["wedge_ring2_cosine_min"] = cores[2]
            cap["wedge_narrowing_level"] = int(level.get("level", 0))
    out["wedge_narrowing_level"] = int(level.get("level", 0))
    return out


def build_red_green_receiver(donor_st: aic.CommittedState, cfg: Dict[str, Any],
                             cycle: int, coverage_enlarge_level: int = 0,
                             local_patch: Optional[Dict[str, Any]] = None,
                             predictive_context: Optional[Dict[str, Any]] = None,
                             rebuild_base_st: Optional[aic.CommittedState] = None,
                             v2_width_scale: float = 1.0,
                             wedge_narrowing_level: Optional[Dict[str, Any]] = None,
                             rebuild_base_mesh: Optional[aic.MeshModel] = None,
                             active_secondary_hotspots: Optional[Sequence[Dict[str, Any]]] = None,
                             tip_direction_xy: Optional[Sequence[float]] = None
                             ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Conforming red-green receiver with path-ahead guard, ZZ proxy, and capped h<=l0/2 iterations."""
    cfg, coverage_enlarge_info = coverage_guard_enlarged_cfg(cfg, coverage_enlarge_level)
    lp_centers: List[Tuple[float, float]] = []
    lp_radius = 0.0
    lp_enabled = False
    lp_level = 0
    if isinstance(local_patch, dict) and bool(local_patch.get("enabled", False)):
        lr = local_patch.get("radius_mm")
        if lr is not None and float(lr) > 0.0:
            for xy in local_patch.get("centers_mm") or []:
                if isinstance(xy, (list, tuple)) and len(xy) >= 2:
                    lp_centers.append((float(xy[0]), float(xy[1])))
            lp_radius = float(lr)
            lp_level = int(local_patch.get("patch_level") or 1)
            lp_enabled = bool(lp_centers and lp_radius > 0.0)
    rg = cfg["cycle"]["refinement"]["red_green"]
    geom = cfg["geometry"]
    sy = float(geom["slit_y"]); sa = float(geom["slit_a0"])
    slit_t = float(geom.get("slit_thickness_mm", 0.0))
    pb = tuple(float(x) for x in geom.get("plate_bounds", [0.0, 1.0, 0.0, 1.0]))
    tol = float(geom.get("hole_radius_check_tol_mm", 1.5e-5))
    v13en = v1_3_locality_enabled(cfg)
    if v13en:
        rp_pockets = [{"x": float(v["x"]), "y": float(v["y"]), "r": float(v["r"]), "active": True}
                      for v in (geom.get("voids") or [])]
        if not rp_pockets and geom.get("hole_center") is not None:
            rp_pockets.append({"x": float(geom["hole_center"][0]), "y": float(geom["hole_center"][1]),
                               "r": float(geom["hole_radius"]), "active": True})
        _tx0, _ty0, _md0 = _state_tip(donor_st)
        tip0 = [float(_tx0 if _tx0 is not None else 0.5 * (pb[0] + pb[1])),
                float(_ty0 if _ty0 is not None else 0.5 * (pb[2] + pb[3]))]
        cinfo = {"corridor_bounds_mm": {"x_lo": pb[0], "x_hi": pb[1], "y_lo": pb[2], "y_hi": pb[3]},
                 "_pockets": rp_pockets, "hole_clearance_mm": float(geom.get("hole_clearance_mm", 0.03)),
                 "path_ahead_guard": {"enabled": False}, "tip_xy_mm": tip0,
                 "front_x_mm": float(tip0[0])}
        hotspot_info = {}
    else:
        cinfo = donor_damage_corridor(donor_st, cfg, cycle)
        hotspot_info = detect_damage_hotspots(donor_st, cfg, cycle)
    v2en = bool(core._predictive_v2_enabled(cfg))
    v2c = core._predictive_v2_cfg(cfg) if v2en else {}
    rebuild_v2 = bool(v2en and rebuild_base_st is not None and bool(v2c.get("rebuild_from_base_mesh", True)))
    rebuild_v13 = bool(v13en and bool(v1_3_locality_cfg(cfg).get("rebuild_from_raw_coarse_base", True)))
    if rebuild_v13 and rebuild_base_mesh is not None:
        start_mesh = rebuild_base_mesh
    elif rebuild_v2:
        start_mesh = rebuild_base_st.mesh
    else:
        start_mesh = donor_st.mesh
    if v2en and isinstance(predictive_context, dict):
        if wedge_narrowing_level is not None:
            predictive_context = apply_v42_wedge_narrowing(predictive_context, wedge_narrowing_level)
        if abs(float(v2_width_scale) - 1.0) > 1e-12:
            if wedge_narrowing_level is None:
                predictive_context = copy.deepcopy(predictive_context)
            for cap in predictive_context.get("capsules") or []:
                cap["lateral_half_width_mm"] = float(cap.get("lateral_half_width_mm", 0.0)) * float(v2_width_scale)
                cap["ring1_width_mm"] = float(cap.get("ring1_width_mm", 0.0)) * float(v2_width_scale)
                cap["ring2_width_mm"] = float(cap.get("ring2_width_mm", 0.0)) * float(v2_width_scale)
                if cap.get("wedge_enabled") or cap.get("role") == "secondary_hole_sector":
                    cap["wedge_ring1_width_scale"] = float(v2_width_scale)
                    cap["wedge_ring2_width_scale"] = float(v2_width_scale)
    red_model = build_reduced_refinement_model(donor_st, cfg, cycle, predictive_context=predictive_context,
                                                v2_width_scale=v2_width_scale,
                                                active_secondary_hotspots=active_secondary_hotspots,
                                                tip_direction_xy=tip_direction_xy)
    reduced_enabled = bool(red_model.get("enabled", False))
    hotspot_centers = list(hotspot_info.get("_node_centers") or [])
    hotspot_radius = float(hotspot_info.get("disc_radius_mm", 0.0) or 0.0)
    hotspot_refine_radius = float(hotspot_info.get("refine_radius_mm", hotspot_radius) or hotspot_radius)
    if reduced_enabled:
        hotspot_centers = []; hotspot_radius = 0.0; hotspot_refine_radius = 0.0
    hot_xy: List[Tuple[float, float]] = hotspot_centers
    bounds = cinfo["corridor_bounds_mm"]
    x_lo, x_hi = float(bounds["x_lo"]), float(bounds["x_hi"])
    y_lo, y_hi = float(bounds["y_lo"]), float(bounds["y_hi"])
    pockets = cinfo["_pockets"]
    holes = [(p["x"], p["y"], p["r"]) for p in pockets]
    hole_clear = float(cinfo["hole_clearance_mm"])

    if v13en:
        marked, branch, sel_info, top_zz, zz_err = set(), {}, {}, set(), {}
        n_top_zz = int(rg.get("zz_top_count", 150))
    else:
        marked, branch, sel_info = pilot.select_driver_marked_eids(
            donor_st, allowed_max_level=int(rg.get("allowed_max_level", 1)),
            zz_top_frac=float(rg.get("zz_top_frac", 0.02)),
        )
        zz_err = pilot.compute_offline_zz_mises_error_proxy(donor_st.mesh, donor_st.u_disp, donor_st.d_elem)
        n_top_zz = int(rg.get("zz_top_count", 150))
        top_zz = set(sorted(zz_err, key=lambda e: zz_err[e], reverse=True)[:n_top_zz])
    max_d_el = float(rg.get("max_elem_d_elem", 0.60))
    amin = float(rg.get("min_elem_area_mm2", 0.0))
    hg = cfg.get("donor_h_guard") or {}
    h_enabled = bool(hg.get("enabled", False))
    h_allowed = float(hg.get("max_h_over_l0", 0.5)) * float(cfg["l0_mm"])
    h_radius = float(hg.get("refine_radius_l0_mult",
                            float(hg.get("tip_radius_l0_mult", 3.0)) + 3.0)) * float(cfg["l0_mm"])
    h_eval_radius = float(hg.get("eval_radius_l0_mult",
                                 hg.get("tip_radius_l0_mult", 3.0))) * float(cfg["l0_mm"])
    cg_band_cfg = cfg.get("coverage_guard") or (cfg.get("cycle") or {}).get("coverage_guard") or {}
    band_damage_thr = cg_band_cfg.get("band_include_damage_threshold")
    if v13en:
        band_centers = []
    else:
        band_centers = h_guard_band_centers(
            donor_st, cinfo["tip_xy_mm"],
            damage_node_threshold=(float(band_damage_thr) if band_damage_thr is not None else 0.5),
        )
    if not v13en and bool(cg_band_cfg.get("band_include_plate_boundary_nodes", False)):
        pb_band = tuple(float(x) for x in (geom.get("plate_bounds") or [0.0, 1.0, 0.0, 1.0]))
        btol = 1.0e-7
        for _bn, (_bx, _by) in donor_st.mesh.nodes.items():
            if (abs(_bx - pb_band[0]) <= btol or abs(_bx - pb_band[1]) <= btol
                    or abs(_by - pb_band[2]) <= btol or abs(_by - pb_band[3]) <= btol):
                band_centers.append((float(_bx), float(_by)))
    fs_cfg = ((cfg.get("cycle") or {}).get("refinement") or {}).get("final_stage_band") or {}
    fs_enabled = bool(fs_cfg.get("enabled", False))
    fs_frac = float(fs_cfg.get("tip_x_fraction_of_width", 0.85))
    fs_threshold_x = float(pb[0]) + fs_frac * (float(pb[1]) - float(pb[0]))
    measured_tip_x, measured_tip_y, _measured_max_d = _state_tip(donor_st)
    fs_tip_x = float(measured_tip_x if measured_tip_x is not None else cinfo["tip_xy_mm"][0])
    fs_triggered = bool(fs_enabled and fs_tip_x >= fs_threshold_x - 1e-12)
    final_rect = None
    fs_info: Dict[str, Any] = {
        "enabled": fs_enabled, "cycle": int(cycle),
        "tip_x_fraction_of_width": fs_frac, "threshold_x_mm": float(fs_threshold_x),
        "tip_x_mm": float(fs_tip_x), "triggered": bool(fs_triggered),
        "x_start_mode": str(fs_cfg.get("x_start_mode", "threshold")),
        "plate_right_x_mm": float(pb[1]), "rect_mm": None, "hotspot_id": None,
        "h_limit_over_l0": float(fs_cfg.get("h_limit_over_l0", 0.5)),
        "y_extent": "same as selected tip/rightmost hotspot bbox y extent",
    }
    if fs_triggered:
        hps = hotspot_info.get("hotspots") or []
        if hps:
            hp = max(hps, key=lambda h: (float(h["front_x_mm"]), float(h["peak_d"])))
            x_start_mode = str(fs_cfg.get("x_start_mode", "threshold"))
            x_lo_fs = fs_tip_x if x_start_mode == "tip" else fs_threshold_x
            y_lo_fs = float(hp["bbox_mm"][2]); y_hi_fs = float(hp["bbox_mm"][3])
            final_rect = (float(x_lo_fs), float(pb[1]), float(y_lo_fs), float(y_hi_fs))
            fs_info.update({"rect_mm": [float(final_rect[0]), float(final_rect[1]),
                                        float(final_rect[2]), float(final_rect[3])],
                            "hotspot_id": int(hp["id"]),
                            "hotspot_front_x_mm": float(hp["front_x_mm"])})
    if reduced_enabled:
        h_guard_before = reduced_refinement_h_guard_eval(
            start_mesh, red_model, cfg, pockets=pockets, hole_clearance=hole_clear)
        h_guard_before["note"] = "reduced framework guard over defined core/ring/wake/thin-annulus target zones only"
    else:
        h_guard_before = donor_h_guard_eval(
            donor_st.mesh, cfg, cycle, bounds, tip_xy_mm=tuple(cinfo["tip_xy_mm"]),
            pockets=pockets, hole_clearance=hole_clear, band_centers=band_centers,
            hotspot_centers=hot_xy, hotspot_radius_mm=hotspot_radius, final_rect=final_rect)
        h_guard_before["note"] = "evaluated on donor mesh active corridor/process-zone band + multi-hotspot discs + final-stage rectangular band (slit/holes excluded)"

    def _in_hotspot(cx: float, cy: float) -> bool:
        if not hot_xy or hotspot_refine_radius <= 0.0:
            return False
        return any(math.hypot(cx - bx, cy - by) <= hotspot_refine_radius + 1e-12 for bx, by in hot_xy)

    mh_gradual_cfg = (cfg.get("cycle") or {}).get("refinement", {}).get("multi_hotspot") or {}
    gradual_ring_count = int(mh_gradual_cfg.get("gradual_ring_count", 0) or 0)
    gradual_ring_width = float(mh_gradual_cfg.get("gradual_ring_width_l0_mult", 1.0) or 1.0) * float(cfg["l0_mm"])
    hotspot_outer_radius = hotspot_refine_radius + max(0, gradual_ring_count) * gradual_ring_width

    def _hotspot_distance(cx: float, cy: float) -> float:
        if not hot_xy:
            return float("inf")
        return min(math.hypot(cx - bx, cy - by) for bx, by in hot_xy)

    def _h_allowed_for_point(cx: float, cy: float, base_allowed: float) -> float:
        final_pt = bool(final_rect is not None and final_rect[0] - 1e-12 <= cx <= final_rect[1] + 1e-12
                        and final_rect[2] - 1e-12 <= cy <= final_rect[3] + 1e-12)
        if final_pt:
            return base_allowed
        if not hot_xy or gradual_ring_count <= 0 or gradual_ring_width <= 0.0:
            return base_allowed
        d = _hotspot_distance(cx, cy)
        if d <= hotspot_refine_radius + 1e-12:
            return base_allowed
        ring = int(math.ceil((d - hotspot_refine_radius) / gradual_ring_width))
        return base_allowed * (2.0 ** min(max(ring, 1), gradual_ring_count))

    def _in_hguard_eval_band(cx: float, cy: float) -> bool:
        corridor_band = bool(
            x_lo - 1e-12 <= cx <= x_hi + 1e-12 and y_lo - 1e-12 <= cy <= y_hi + 1e-12
            and any(math.hypot(cx - bx, cy - by) <= h_eval_radius + 1e-12 for bx, by in band_centers))
        hotspot_band = bool(hot_xy and hotspot_radius > 0.0 and any(
            math.hypot(cx - bx, cy - by) <= hotspot_radius + 1e-12 for bx, by in hot_xy))
        final_band = bool(final_rect is not None and final_rect[0] - 1e-12 <= cx <= final_rect[1] + 1e-12
                          and final_rect[2] - 1e-12 <= cy <= final_rect[3] + 1e-12)
        if not (corridor_band or hotspot_band or final_band):
            return False
        if holes and hole_clear > 0.0:
            if any(math.hypot(cx - hx, cy - hy) - hr < hole_clear - 1e-12 for hx, hy, hr in holes):
                return False
        return True

    def _xy_ok(cx: float, cy: float, radius: Optional[float]) -> bool:
        corridor_ok = bool(x_lo - 1e-12 <= cx <= x_hi + 1e-12 and y_lo - 1e-12 <= cy <= y_hi + 1e-12)
        hotspot_ok = _hotspot_distance(cx, cy) <= hotspot_outer_radius + 1e-12 if hot_xy else False
        final_ok = bool(final_rect is not None and final_rect[0] - 1e-12 <= cx <= final_rect[1] + 1e-12
                        and final_rect[2] - 1e-12 <= cy <= final_rect[3] + 1e-12)
        if not (corridor_ok or hotspot_ok or final_ok):
            return False
        if holes and hole_clear > 0.0:
            if any(math.hypot(cx - hx, cy - hy) - hr < hole_clear - 1e-12 for hx, hy, hr in holes):
                return False
        if radius is not None and corridor_ok and not hotspot_ok and not final_ok:
            return any(math.hypot(cx - bx, cy - by) <= radius for bx, by in band_centers)
        return True

    def _in_local_patch_elem(mesh: aic.MeshModel, eid: int) -> bool:
        if not lp_enabled:
            return False
        conn = mesh.quads.get(eid) or mesh.tris.get(eid) or ()
        if not conn:
            return False
        pts = [mesh.nodes[int(n)] for n in conn if int(n) in mesh.nodes]
        if not pts:
            return False
        xmin = min(p[0] for p in pts); xmax = max(p[0] for p in pts)
        ymin = min(p[1] for p in pts); ymax = max(p[1] for p in pts)
        pad = lp_radius + 1e-12
        for bx, by in lp_centers:
            if bx < xmin - pad or bx > xmax + pad or by < ymin - pad or by > ymax + pad:
                continue
            if _point_to_polygon_distance(bx, by, pts) <= lp_radius + 1e-12:
                return True
        return False

    def _slit_node_ids(nodes: Dict[int, Tuple[float, float]]) -> set:
        if not (sy >= 0.0 and sa > 0.0 and slit_t <= 0.0):
            return set()
        return {int(n) for n, xy in nodes.items()
                if abs(float(xy[1]) - sy) < 1.0e-6 and float(xy[0]) <= sa + 1.0e-6}

    def _touches_slit_cur(mesh: aic.MeshModel, eid: int, slit_ids: set) -> bool:
        if not slit_ids:
            return False
        conn = mesh.quads.get(eid) or mesh.tris.get(eid) or ()
        return any(int(n) in slit_ids for n in conn)

    def _core_incident_eids(mesh: aic.MeshModel) -> set:
        if not reduced_enabled:
            return set()
        thr = float((cfg.get("coverage_guard") or {}).get("damage_threshold", 0.30))
        if rebuild_v2:
            high_xy = np.asarray([[donor_st.mesh.nodes[int(n)][0], donor_st.mesh.nodes[int(n)][1]]
                                  for n, d in donor_st.d_node.items()
                                  if float(d) >= thr and int(n) in donor_st.mesh.nodes], float)
            if len(high_xy) == 0:
                return set()
            sr = float(v2c.get("strict_core_radius_l0_mult", 1.5)) * float(cfg["l0_mm"])
            tree = cKDTree(high_xy)
            out = set()
            for eid in list(mesh.quads) + list(mesh.tris):
                cx, cy = _elem_centroid(mesh, eid)
                if float(tree.query([cx, cy], k=1)[0]) <= sr + 0.5 * element_char_size_mm(mesh, eid) + 1e-12:
                    out.add(int(eid))
            return out
        core_ids = {int(n) for n, d in donor_st.d_node.items()
                    if float(d) >= thr and int(n) in mesh.nodes}
        if not core_ids:
            return set()
        return {int(eid) for eid, conn in list(mesh.quads.items()) + list(mesh.tris.items())
                if any(int(n) in core_ids for n in conn)}

    def _core_incident_pending_elems(mesh: aic.MeshModel) -> List[int]:
        if not reduced_enabled:
            return []
        slit_ids = _slit_node_ids(mesh.nodes)
        pending: List[int] = []
        for eid in _core_incident_eids(mesh):
            if element_char_size_mm(mesh, eid) <= h_allowed + 1e-12:
                continue
            if _elem_area(mesh, eid) <= amin:
                continue
            if _touches_slit_cur(mesh, eid, slit_ids):
                continue
            pending.append(int(eid))
        return sorted(pending)

    def _local_patch_pending_elems(mesh: aic.MeshModel) -> List[int]:
        if not lp_enabled:
            return []
        slit_ids = _slit_node_ids(mesh.nodes)
        pending: List[int] = []
        for eid in list(mesh.quads) + list(mesh.tris):
            if not _in_local_patch_elem(mesh, eid):
                continue
            if element_char_size_mm(mesh, eid) <= h_allowed + 1e-12:
                continue
            if _elem_area(mesh, eid) <= amin:
                continue
            if _touches_slit_cur(mesh, eid, slit_ids):
                continue
            pending.append(eid)
        return pending

    # Iteration 1 marked set: pilot damage envelope / ZZ proxy top elements, corridor-restricted.
    donor_mesh = donor_st.mesh
    donor_slit_ids = _slit_node_ids(donor_mesh.nodes)
    cand_eids = {e for e in marked if donor_st.d_elem[e] < max_d_el} | top_zz
    corridor_filter = (isinstance(rg.get("corridor"), dict)
                       or bool((cfg.get("path_ahead_guard") or {}).get("enabled")))
    marked_final = sorted(
        e for e in cand_eids
        if _elem_area(donor_mesh, e) > amin
        and donor_st.d_elem[e] < max_d_el
        and not _touches_slit_cur(donor_mesh, e, donor_slit_ids)
        and (not corridor_filter or _xy_ok(*_elem_centroid(donor_mesh, e), None))
    )
    guard = cinfo["path_ahead_guard"]
    if guard.get("enabled"):
        max_x = max((_elem_centroid(donor_mesh, e)[0] for e in marked_final), default=None)
        allowed = float(guard["front_x_mm"]) + float(guard["max_ahead_mm"]) + 1e-6
        if max_x is not None and max_x > allowed:
            raise RuntimeError(
                f"PATH_AHEAD_GUARD_VIOLATION: marked x={max_x:.8f} > allowed {allowed:.8f}")
        guard.update({"marked_max_x_mm": None if max_x is None else float(max_x),
                      "marked_count": len(marked_final), "passed": True})

    allowed_max_level = int(rg.get("allowed_max_level", 1))
    max_ref_iter = int(rg.get("max_refinement_iterations", allowed_max_level))
    if lp_enabled:
        lp_bonus = 2 * max(1, lp_level)
        allowed_max_level += lp_bonus
        max_ref_iter += lp_bonus
    iteration_cap = max(1, min(allowed_max_level, max_ref_iter))
    required = int(h_guard_before.get("required_extra_levels", 0)) if h_enabled else 0

    cur: Dict[str, Any] = {
        "nodes": start_mesh.nodes, "quads": start_mesh.quads, "tris": start_mesh.tris,
        "top_nids": set(getattr(start_mesh, "n_top", ())), "bottom_nids": set(getattr(start_mesh, "n_bottom", ())),
        "pin_nids": set(getattr(start_mesh, "n_pin", ())),
    }
    iterations: List[Dict[str, Any]] = []
    hotspot_guards_latest: List[Dict[str, Any]] = []
    hotspot_guards_accum: Dict[int, Dict[str, Any]] = {}
    total_green_q4 = 0
    total_green_t3 = 0
    for it in range(1, iteration_cap + 1):
        cur_mesh = aic.MeshModel(
            nodes=cur["nodes"], quads=cur["quads"], tris=cur["tris"],
            n_top=set(cur["top_nids"]), n_bottom=set(cur["bottom_nids"]),
            n_pin=set(cur["pin_nids"]), elem_levels={}, parent_map={}, hanging_ties=[],
            slit_y=sy, slit_a0=sa,
        )
        cur_slit_ids = _slit_node_ids(cur_mesh.nodes)
        core_incident_cur = set() if v13en else _core_incident_eids(cur_mesh)
        h_target_cur: set = set()
        if h_enabled:
            for eid in list(cur_mesh.quads) + list(cur_mesh.tris):
                cx, cy = _elem_centroid(cur_mesh, eid)
                in_local = _in_local_patch_elem(cur_mesh, eid)
                if reduced_enabled:
                    if v13en:
                        if in_local:
                            local_h_allowed = h_allowed
                        else:
                            qred = reduced_refinement_query(red_model, cx, cy)
                            if qred.get("target_h_mm") is None:
                                continue
                            local_h_allowed = float(qred["target_h_mm"])
                    elif in_local or eid in core_incident_cur:
                        local_h_allowed = h_allowed
                    else:
                        qred = reduced_refinement_query(red_model, cx, cy)
                        if qred.get("target_h_mm") is None:
                            continue
                        local_h_allowed = float(qred["target_h_mm"])
                else:
                    if not (_xy_ok(cx, cy, h_radius) or in_local):
                        continue
                    local_h_allowed = (h_allowed if (_in_hguard_eval_band(cx, cy) or in_local)
                                       else _h_allowed_for_point(cx, cy, h_allowed))
                if element_char_size_mm(cur_mesh, eid) <= local_h_allowed + 1e-12:
                    continue
                if _elem_area(cur_mesh, eid) <= amin:
                    continue
                if _touches_slit_cur(cur_mesh, eid, cur_slit_ids):
                    continue
                h_target_cur.add(eid)
        seeds = set(h_target_cur)
        if it == 1 and not reduced_enabled:
            seeds |= set(marked_final)
        if not seeds:
            break
        hotspot_guards = []
        for hp in ([] if reduced_enabled else hotspot_info.get("_hotspot_data", [])):
            centers = hp["_centers"]
            sel_x = []
            for eid in seeds:
                cx, cy = _elem_centroid(cur_mesh, eid)
                if final_rect is not None and final_rect[0] - 1e-12 <= cx <= final_rect[1] + 1e-12 and final_rect[2] - 1e-12 <= cy <= final_rect[3] + 1e-12:
                    continue
                if any(math.hypot(cx - ox, cy - oy) <= hotspot_outer_radius + 1e-12 for ox, oy in centers):
                    sel_x.append(cx)
            max_sel = max(sel_x) if sel_x else None
            allowed = float(hp["front_x_mm"]) + float(hp["max_ahead_mm"]) + 1e-6
            passed = max_sel is None or max_sel <= allowed
            hotspot_guards.append({
                "id": int(hp["id"]), "node_count": int(hp["node_count"]),
                "front_x_mm": float(hp["front_x_mm"]),
                "max_selected_x_mm": None if max_sel is None else float(max_sel),
                "max_ahead_mm": float(hp["max_ahead_mm"]),
                "allowed_x_mm": float(allowed), "selected_elems": len(sel_x),
                "passed": bool(passed),
            })
            acc = hotspot_guards_accum.setdefault(int(hp["id"]), {
                "id": int(hp["id"]), "node_count": int(hp["node_count"]),
                "front_x_mm": float(hp["front_x_mm"]),
                "max_selected_x_mm": None,
                "max_ahead_mm": float(hp["max_ahead_mm"]),
                "allowed_x_mm": float(allowed), "selected_elems": 0, "passed": True,
            })
            if max_sel is not None and (acc["max_selected_x_mm"] is None or max_sel > acc["max_selected_x_mm"]):
                acc["max_selected_x_mm"] = float(max_sel)
            acc["selected_elems"] += len(sel_x)
            acc["passed"] = bool(acc["passed"] and passed)
            if not passed:
                raise RuntimeError(
                    f"MULTI_HOTSPOT_GUARD_VIOLATION: hotspot {hp['id']} selected x={max_sel:.8f} > allowed {allowed:.8f}")
        hotspot_guards_latest = [hotspot_guards_accum[k] for k in sorted(hotspot_guards_accum)]
        ref = cgr.refine_multilevel_red_green_from_base(
            cur["nodes"], cur["quads"], cur["tris"],
            bottom_nids=cur["bottom_nids"], top_nids=cur["top_nids"], pin_nids=cur["pin_nids"],
            marked_eids_by_level=[sorted(seeds)],
            slit_y=sy, slit_a0=sa, plate_bounds=pb, slit_thickness=slit_t,
            hole_interior_tol_mm=tol,
        )
        total_green_q4 += int(ref.get("green_q4_split_count", 0))
        total_green_t3 += int(ref.get("green_t3_split_count", 0))
        cur = ref
        it_mesh = aic.MeshModel(
            nodes=cur["nodes"], quads=cur["quads"], tris=cur["tris"],
            n_top=set(cur["top_nids"]), n_bottom=set(cur["bottom_nids"]),
            n_pin=set(cur["pin_nids"]), elem_levels={}, parent_map={}, hanging_ties=[],
            slit_y=sy, slit_a0=sa,
        )
        if reduced_enabled and not v13en:
            hg_it = reduced_refinement_h_guard_eval(it_mesh, red_model, cfg, pockets=pockets, hole_clearance=hole_clear)
        elif v13en:
            hg_it = {"h_max_mm": None, "note": "V1.3 per-iteration full guard deferred to final audit"}
        else:
            hg_it = donor_h_guard_eval(
                it_mesh, cfg, cycle, bounds, tip_xy_mm=tuple(cinfo["tip_xy_mm"]),
                pockets=pockets, hole_clearance=hole_clear, band_centers=band_centers,
                hotspot_centers=hot_xy, hotspot_radius_mm=hotspot_radius, final_rect=final_rect)
        lp_pending_it = _local_patch_pending_elems(it_mesh) if lp_enabled else []
        lp_pending_max_h = max((element_char_size_mm(it_mesh, e) for e in lp_pending_it), default=None)
        core_pending_it = (_core_incident_pending_elems(it_mesh) if reduced_enabled and not v13en else [])
        core_pending_max_h = max((element_char_size_mm(it_mesh, e) for e in core_pending_it), default=None)
        iterations.append({
            "iteration": int(it),
            "seeds": len(seeds),
            "marked_eids_count": len(marked_final) if it == 1 else 0,
            "h_target_seeds": len(h_target_cur),
            "local_patch_pending_elems": len(lp_pending_it),
            "local_patch_pending_max_h_mm": lp_pending_max_h,
            "core_incident_pending_elems": len(core_pending_it),
            "core_incident_pending_max_h_mm": core_pending_max_h,
            "elems_after": len(cur["quads"]) + len(cur["tris"]),
            "h_max_after_mm": hg_it.get("h_max_mm"),
            "h_guard_passed": bool(hg_it.get("passed")),
            "reduced_guard_violating_elems": hg_it.get("violating_elems") if reduced_enabled else None,
            "reduced_zone_elem_counts": hg_it.get("zone_elem_counts") if reduced_enabled else None,
        })
        if not h_enabled:
            break
        if hg_it.get("passed") and not lp_pending_it and not core_pending_it:
            break

    circles = hsm.detect_circular_hole_boundaries(
        donor_mesh.nodes, donor_mesh.quads, donor_mesh.tris,
        plate_bounds=pb, slit_y=sy, slit_a0=sa,
    )
    ref_out: Dict[str, Any] = {
        "nodes": cur["nodes"], "quads": cur["quads"], "tris": cur["tris"],
        "top_nids": cur["top_nids"], "bottom_nids": cur["bottom_nids"],
        "pin_nids": cur["pin_nids"],
        "green_q4_split_count": total_green_q4,
        "green_t3_split_count": total_green_t3,
        "max_level_reached": len(iterations),
    }

    def _postprocess_receiver_mesh(mesh_dict: Dict[str, Any]) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]], Dict[str, Any]]:
        snap_info_local = None
        if bool(rg.get("apply_arc_snapback", True)) and circles:
            snap_info_local = hsm.apply_arc_snapback_on_ref_out(
                mesh_dict, donor_mesh.nodes, donor_mesh.quads, donor_mesh.tris, circles)
            mesh_dict = snap_info_local["ref_out"]
        repair_info_local = cgr.repair_distorted_elements(
            mesh_dict["nodes"], mesh_dict["quads"], mesh_dict["tris"], circles=circles,
            slit_y=sy, slit_a0=sa,
            top_nids=set(mesh_dict["top_nids"]), bottom_nids=set(mesh_dict["bottom_nids"]),
            pin_nids=set(mesh_dict["pin_nids"]), plate_bounds=pb,
        )
        mesh_dict["distorted_repair"] = repair_info_local
        return mesh_dict, snap_info_local, repair_info_local

    ref_out, snap_info, repair_info = _postprocess_receiver_mesh(ref_out)
    ref_mesh = aic.MeshModel(
        nodes=ref_out["nodes"], quads=ref_out["quads"], tris=ref_out["tris"],
        n_top=set(ref_out["top_nids"]), n_bottom=set(ref_out["bottom_nids"]),
        n_pin=set(ref_out["pin_nids"]), elem_levels={}, parent_map={}, hanging_ties=[],
        slit_y=sy, slit_a0=sa,
    )
    if reduced_enabled:
        h_guard_after = reduced_refinement_h_guard_eval(ref_mesh, red_model, cfg, pockets=pockets, hole_clearance=hole_clear)
    else:
        h_guard_after = donor_h_guard_eval(
            ref_mesh, cfg, cycle, bounds, tip_xy_mm=tuple(cinfo["tip_xy_mm"]),
            pockets=pockets, hole_clearance=hole_clear, band_centers=band_centers,
            hotspot_centers=hot_xy, hotspot_radius_mm=hotspot_radius, final_rect=final_rect)
    post_repair_passes: List[Dict[str, Any]] = []
    core_pending_after = (_core_incident_pending_elems(ref_mesh) if reduced_enabled and not v13en else [])
    while (h_enabled and bool(rg.get("enforce_donor_h_le_l0_half", True))
           and (not h_guard_after["passed"] or bool(core_pending_after)) and len(iterations) < iteration_cap):
        post_mesh = aic.MeshModel(
            nodes=ref_out["nodes"], quads=ref_out["quads"], tris=ref_out["tris"],
            n_top=set(ref_out["top_nids"]), n_bottom=set(ref_out["bottom_nids"]),
            n_pin=set(ref_out["pin_nids"]), elem_levels={}, parent_map={}, hanging_ties=[],
            slit_y=sy, slit_a0=sa,
        )
        post_slit_ids = _slit_node_ids(post_mesh.nodes)
        post_core_incident = set() if v13en else _core_incident_eids(post_mesh)
        post_seeds = set()
        for eid in list(post_mesh.quads) + list(post_mesh.tris):
            cx, cy = _elem_centroid(post_mesh, eid)
            in_local = _in_local_patch_elem(post_mesh, eid)
            if reduced_enabled:
                if v13en:
                    if in_local:
                        local_h_allowed = h_allowed
                    else:
                        qred = reduced_refinement_query(red_model, cx, cy)
                        if qred.get("target_h_mm") is None:
                            continue
                        local_h_allowed = float(qred["target_h_mm"])
                elif in_local or eid in post_core_incident:
                    local_h_allowed = h_allowed
                else:
                    qred = reduced_refinement_query(red_model, cx, cy)
                    if qred.get("target_h_mm") is None:
                        continue
                    local_h_allowed = float(qred["target_h_mm"])
            else:
                if not (_xy_ok(cx, cy, h_radius) or in_local):
                    continue
                local_h_allowed = (h_allowed if (_in_hguard_eval_band(cx, cy) or in_local)
                                   else _h_allowed_for_point(cx, cy, h_allowed))
            if element_char_size_mm(post_mesh, eid) <= local_h_allowed + 1e-12:
                continue
            if _elem_area(post_mesh, eid) <= amin:
                continue
            if _touches_slit_cur(post_mesh, eid, post_slit_ids):
                continue
            post_seeds.add(eid)
        if not post_seeds:
            break
        ref_post = cgr.refine_multilevel_red_green_from_base(
            ref_out["nodes"], ref_out["quads"], ref_out["tris"],
            bottom_nids=set(ref_out["bottom_nids"]), top_nids=set(ref_out["top_nids"]),
            pin_nids=set(ref_out["pin_nids"]), marked_eids_by_level=[sorted(post_seeds)],
            slit_y=sy, slit_a0=sa, plate_bounds=pb, slit_thickness=slit_t,
            hole_interior_tol_mm=tol,
        )
        total_green_q4 += int(ref_post.get("green_q4_split_count", 0))
        total_green_t3 += int(ref_post.get("green_t3_split_count", 0))
        ref_out["nodes"] = ref_post["nodes"]
        ref_out["quads"] = ref_post["quads"]
        ref_out["tris"] = ref_post["tris"]
        ref_out["top_nids"] = set(ref_post["top_nids"])
        ref_out["bottom_nids"] = set(ref_post["bottom_nids"])
        ref_out["pin_nids"] = set(ref_post["pin_nids"])
        ref_out, snap_info, repair_info = _postprocess_receiver_mesh(ref_out)
        ref_mesh = aic.MeshModel(
            nodes=ref_out["nodes"], quads=ref_out["quads"], tris=ref_out["tris"],
            n_top=set(ref_out["top_nids"]), n_bottom=set(ref_out["bottom_nids"]),
            n_pin=set(ref_out["pin_nids"]), elem_levels={}, parent_map={}, hanging_ties=[],
            slit_y=sy, slit_a0=sa,
        )
        if reduced_enabled:
            h_guard_after = reduced_refinement_h_guard_eval(ref_mesh, red_model, cfg, pockets=pockets, hole_clearance=hole_clear)
        else:
            h_guard_after = donor_h_guard_eval(
                ref_mesh, cfg, cycle, bounds, tip_xy_mm=tuple(cinfo["tip_xy_mm"]),
                pockets=pockets, hole_clearance=hole_clear, band_centers=band_centers,
                hotspot_centers=hot_xy, hotspot_radius_mm=hotspot_radius, final_rect=final_rect)
        post_repair_passes.append({
            "iteration": len(iterations) + 1,
            "post_repair_seeds": len(post_seeds),
            "core_incident_pending_elems": (len(_core_incident_pending_elems(ref_mesh)) if reduced_enabled and not v13en else 0),
            "elems_after": len(ref_out["quads"]) + len(ref_out["tris"]),
            "h_max_after_mm": h_guard_after.get("h_max_mm"),
            "h_guard_passed": bool(h_guard_after.get("passed")),
        })
        core_pending_after = (_core_incident_pending_elems(ref_mesh) if reduced_enabled and not v13en else [])
        iterations.append(post_repair_passes[-1])
    conf = cgr.verify_mesh_strictly_conforming(
        ref_out["nodes"], ref_out["quads"], ref_out["tris"],
        plate_bounds=pb, slit_y=sy, slit_a0=sa, slit_thickness=slit_t, circles=circles)
    tol = float(geom.get("hole_radius_check_tol_mm", 1.5e-5))
    hole_checks = []
    for c in circles:
        min_r = min(math.hypot(xy[0] - c["cx"], xy[1] - c["cy"]) for xy in ref_out["nodes"].values())
        hole_checks.append({
            "cx": float(c["cx"]), "cy": float(c["cy"]), "r": float(c["r"]),
            "min_node_radius_mm": float(min_r), "untouched": bool(min_r >= c["r"] - tol),
        })
    ref_out["conformity"] = conf
    ref_out["hole_checks"] = hole_checks
    ref_out["green_q4_split_count"] = int(total_green_q4)
    ref_out["green_t3_split_count"] = int(total_green_t3)
    ref_out["max_level_reached"] = int(len(iterations))
    local_patch_audit: Dict[str, Any] = {
        "enabled": bool(lp_enabled), "patch_level": int(lp_level),
        "centers_count": len(lp_centers), "radius_mm": float(lp_radius),
        "h_allowed_mm": float(h_allowed), "covered_centers": 0,
        "max_min_h_at_centers_mm": None, "refined_h_ok": False,
    }
    core_incident_audit = (audit_core_node_incident_h(
        ref_mesh, donor_st.d_node, h_allowed, damage_threshold=0.30, plate_bounds=pb)
        if (reduced_enabled and not rebuild_v2 and not v13en) else None)
    if reduced_enabled and v13en:
        core_incident_audit = {
            "passed": True, "audit_mode": "V1_3_ACTIVE_LOCALITY_ONLY_NOT_GLOBAL_DONOR_INCIDENT",
            "note": "V1.3 replaces global donor d>=0.30 incident forcing with active required zones + locality audit + graded safety guard; exact local patch remains enforced separately.",
            "h_allowed_mm": float(h_allowed),
        }
    if reduced_enabled and rebuild_v2:
        spatial_pending = _core_incident_pending_elems(ref_mesh)
        core_incident_audit = {
            "passed": bool(len(spatial_pending) == 0), "damage_threshold": 0.30,
            "h_allowed_mm": float(h_allowed), "audit_mode": "v2_spatial_pre_transfer_final_strict_in_prepare",
            "core_node_count": None, "coarse_incident_nodes": len(spatial_pending),
            "boundary_coarse_incident_nodes": 0, "coarse_incident_elems": len(spatial_pending),
            "violations": [{"eid": int(e), "h_mm": float(element_char_size_mm(ref_mesh, e))} for e in spatial_pending[:24]],
        }
    local_patch_audit["core_incident_h_audit"] = core_incident_audit
    local_patch_audit["core_incident_h_ok"] = bool(core_incident_audit is not None and core_incident_audit.get("passed")) if reduced_enabled else None
    if lp_enabled:
        pend_cov = _local_patch_pending_elems(ref_mesh)
        max_min_h = 0.0; covered = 0
        for bx, by in lp_centers:
            best_h = None
            for eid, conn in list(ref_mesh.quads.items()) + list(ref_mesh.tris.items()):
                pts = [ref_mesh.nodes[int(n)] for n in conn if int(n) in ref_mesh.nodes]
                if not pts:
                    continue
                if bx < min(p[0] for p in pts) - 1e-12 or bx > max(p[0] for p in pts) + 1e-12:
                    continue
                if by < min(p[1] for p in pts) - 1e-12 or by > max(p[1] for p in pts) + 1e-12:
                    continue
                if _point_to_polygon_distance(bx, by, pts) <= 1e-8:
                    hval = element_char_size_mm(ref_mesh, eid)
                    if best_h is None or hval < best_h:
                        best_h = hval
            if best_h is not None:
                covered += 1; max_min_h = max(max_min_h, best_h)
        pending_final = _local_patch_pending_elems(ref_mesh)
        center_cov = audit_local_patch_center_coverage(
            ref_mesh, lp_centers, h_allowed,
            plate_bounds=pb, circles=circles, hole_clearance_mm=hole_clear,
            slit_y=sy, slit_a0=sa,
        )
        local_patch_audit["legacy_covered_centers_poly_tol_1e8"] = int(covered)
        local_patch_audit["legacy_max_min_h_at_centers_mm"] = float(max_min_h) if covered > 0 else None
        local_patch_audit["covered_centers"] = int(center_cov["covered_centers"])
        local_patch_audit["exempt_centers"] = int(center_cov["exempt_centers"])
        local_patch_audit["uncovered_centers"] = int(center_cov["uncovered_centers"])
        local_patch_audit["max_min_h_at_centers_mm"] = center_cov["max_min_h_at_centers_mm"]
        local_patch_audit["h_at_centers_ok"] = bool(center_cov["h_at_centers_ok"])
        local_patch_audit["all_covered_or_exempt"] = bool(center_cov["all_covered_or_exempt"])
        local_patch_audit["center_details"] = center_cov["center_details"]
        local_patch_audit["center_classification_counts"] = center_cov.get("center_classification_counts")
        local_patch_audit["material_centers_count"] = center_cov.get("material_centers_count")
        local_patch_audit["slit_gap_info"] = center_cov.get("slit_gap_info")
        local_patch_audit["h_allowed_mm"] = center_cov.get("h_allowed_mm")
        local_patch_audit["pending_elems_final"] = len(pending_final)
        local_patch_audit["pending_max_h_final_mm"] = max((element_char_size_mm(ref_mesh, e) for e in pending_final), default=None)
        local_patch_audit["refined_h_ok"] = bool(center_cov["all_covered_or_exempt"]
                                                 and not pending_final
                                                 and center_cov["h_at_centers_ok"]
                                                 and (bool(core_incident_audit.get("passed"))
                                                      if core_incident_audit is not None else True))
    if lp_enabled and not local_patch_audit.get("refined_h_ok"):
        raise RuntimeError(
            "LOCAL_PATCH_H_GUARD_UNSATISFIED: receiver local-patch h_target not reached "
            f"(centers={len(lp_centers)}, covered={local_patch_audit.get('covered_centers')}, "
            f"exempt={local_patch_audit.get('exempt_centers')}, uncovered={local_patch_audit.get('uncovered_centers')}, "
            f"max_min_h_at_centers_mm={local_patch_audit.get('max_min_h_at_centers_mm')}, "
            f"pending_elems={local_patch_audit.get('pending_elems_final')}, "
            f"pending_max_h_mm={local_patch_audit.get('pending_max_h_final_mm')}, "
            f"core_incident_coarse_nodes={None if core_incident_audit is None else core_incident_audit.get('coarse_incident_nodes')}, "
            f"h_allowed_mm={h_allowed}, iterations_used={len(iterations)}, cap={iteration_cap}, "
            f"center_classification_counts={local_patch_audit.get('center_classification_counts')}, "
            f"slit_gap_info={local_patch_audit.get('slit_gap_info')}, "
            f"center_details={local_patch_audit.get('center_details')})")
    if reduced_enabled and not local_patch_audit.get("core_incident_h_ok"):
        raise RuntimeError(
            "CORE_INCIDENT_H_GUARD_UNSATISFIED: every incident element at d>=0.30 core/boundary nodes "
            f"must have h<={h_allowed} (coarse_incident_nodes={local_patch_audit['core_incident_h_audit'].get('coarse_incident_nodes')}, "
            f"boundary_coarse_incident_nodes={local_patch_audit['core_incident_h_audit'].get('boundary_coarse_incident_nodes')}, "
            f"coarse_incident_elems={local_patch_audit['core_incident_h_audit'].get('coarse_incident_elems')}, "
            f"violations={local_patch_audit['core_incident_h_audit'].get('violations')})")
    if reduced_enabled and h_enabled and bool(rg.get("enforce_donor_h_le_l0_half", True)) and not h_guard_after["passed"]:
        raise RuntimeError(
            "REDUCED_H_GUARD_UNSATISFIED: "
            f"violating_elems={h_guard_after.get('violating_elems')} "
            f"zone_counts={h_guard_after.get('zone_elem_counts')} "
            f"iterations_used={len(iterations)} cap={iteration_cap} "
            f"worst={h_guard_after.get('worst_elements')}")
    if not reduced_enabled and h_enabled and bool(rg.get("enforce_donor_h_le_l0_half", True)) and not h_guard_after["passed"]:
        raise RuntimeError(
            "DONOR_H_GUARD_UNSATISFIED: receiver band h_max="
            f"{h_guard_after['h_max_mm']} > allowed {h_guard_after['max_allowed_h_mm']} "
            f"(iterations_used={len(iterations)}, required={required}, cap={iteration_cap}, "
            f"post_repair_passes={len(post_repair_passes)}, "
            f"worst={h_guard_after.get('worst_elements')})")
    reduced_audit: Dict[str, Any] = {"enabled": bool(reduced_enabled)}
    if reduced_enabled:
        zone_counts_raw = h_guard_after.get("zone_elem_counts") or {}
        core_elems = sum(int(zone_counts_raw.get(z, 0)) for z in ("core", "wake_core", "strict_core_incident", "boundary_core", "predictive_capsule_core", "predictive_disc_core", "predictive_retry_core"))
        wake_elems = int(zone_counts_raw.get("wake_core", 0))
        annulus_elems = int(zone_counts_raw.get("hole_annulus", 0))
        ring1_elems = sum(int(zone_counts_raw.get(z, 0)) for z in ("ring1", "hole_ring1", "boundary_ring1", "wake_ring1", "strict_ring1", "predictive_capsule_ring1", "predictive_disc_ring1", "predictive_retry_ring1"))
        ring2_elems = sum(int(zone_counts_raw.get(z, 0)) for z in ("ring2", "hole_ring2", "boundary_ring2", "wake_ring2", "strict_ring2", "predictive_capsule_ring2", "predictive_disc_ring2", "predictive_retry_ring2"))
        target_elems = int(sum(zone_counts_raw.values()))
        total_elems = len(ref_out["quads"]) + len(ref_out["tris"])
        lp_elems = sum(1 for eid in list(ref_out["quads"]) + list(ref_out["tris"])
                       if _in_local_patch_elem(ref_mesh, eid)) if lp_enabled else 0
        reduced_audit = {
            "enabled": True, "policy": red_model.get("policy"),
            "l0_mm": float(cfg["l0_mm"]), "parameters": {
                "directional": red_model.get("dir_cfg"), "graded": red_model.get("graded"),
                "narrow_wake": red_model.get("wake"), "thin_hole_annulus": red_model.get("ann"),
                "separate_hotspots": red_model.get("separate_hotspots"),
            },
            "separate_hotspot_components": int(red_model.get("separate_hotspot_components") or 0),
            "tip_x_mm": red_model.get("tip_x_mm"), "tip_y_mm": red_model.get("tip_y_mm"),
            "zone_elem_counts_raw": zone_counts_raw,
            "zone_elem_counts": {
                "core": core_elems, "wake": wake_elems, "annulus": annulus_elems,
                "strict_core_incident": int(zone_counts_raw.get("strict_core_incident", 0)),
                "ring1": ring1_elems, "ring2": ring2_elems,
                "transition": ring1_elems + ring2_elems,
                "local_patch": lp_elems,
                "outside_target_coarse": max(0, total_elems - target_elems),
                "total": total_elems,
            },
            "rebuild_from_base_step0": bool(rebuild_v2),
            "v2_width_scale": float(v2_width_scale),
            "v2_enabled": bool(v2en),
            "pockets_v2": red_model.get("pockets") or [],
            "wake_coarsening_enabled": bool((red_model.get("wake") or {}).get("coarsening_enabled", False)),
            "boundary_bands": red_model.get("boundary_bands") or [],
            "core_incident_h_audit": core_incident_audit,
            "guard_after": h_guard_after,
            "iterations_used": len(iterations),
        }
    info = {
        "strategy": "red_green_current",
        "cycle": int(cycle),
        "reduced_refinement": reduced_audit,
        "coverage_guard_enlargement": coverage_enlarge_info,
        "local_patch": local_patch_audit,
        "multi_hotspot": {
            "enabled": bool(hotspot_info.get("enabled", False)),
            "damage_node_threshold": hotspot_info.get("damage_node_threshold"),
            "disc_radius_l0_mult": hotspot_info.get("disc_radius_l0_mult"),
            "disc_radius_mm": hotspot_info.get("disc_radius_mm"),
            "guard_margin_l0_mult": hotspot_info.get("guard_margin_l0_mult"),
            "refine_radius_mm": hotspot_info.get("refine_radius_mm"),
            "gradual_ring_count": gradual_ring_count,
            "gradual_ring_width_l0_mult": float(mh_gradual_cfg.get("gradual_ring_width_l0_mult", 1.0) or 1.0),
            "hotspot_outer_radius_mm": float(hotspot_outer_radius),
            "hotspot_count": len(hotspot_info.get("hotspots", [])),
            "hotspots": hotspot_info.get("hotspots", []),
            "hotspot_guards": hotspot_guards_latest,
        },
        "final_stage_band": fs_info,
        "branch": branch,
        "marked_eids_count": len(marked_final),
        "same_mesh_continuation": len(marked_final) == 0 and len(iterations) == 0,
        "zz_top_count": n_top_zz,
        "zz_top_frac": float(rg.get("zz_top_frac", 0.02)),
        "zz_proxy": {
            "max": float(max(zz_err.values())) if zz_err else None,
            "selected_top_count": len(top_zz),
        },
        "max_elem_d_elem": max_d_el,
        "min_elem_area_mm2": amin,
        "allowed_max_level": allowed_max_level,
        "max_refinement_iterations": max_ref_iter,
        "refinement_iteration_cap": iteration_cap,
        "refinement_iterations_used": len(iterations),
        "refinement_iterations": iterations,
        "applied_refinement_levels": len(iterations),
        "max_level_reached": int(ref_out.get("max_level_reached", 0)),
        "apply_arc_snapback": bool(rg.get("apply_arc_snapback", True)),
        "selected_info": sel_info,
        "path_ahead_guard": guard,
        "donor_h_guard": {
            "enabled": h_enabled,
            "before": h_guard_before,
            "after": h_guard_after,
            "l0_mm": float(cfg["l0_mm"]),
            "max_h_over_l0": float(hg.get("max_h_over_l0", 0.5)),
            "iteration_cap": iteration_cap,
            "iterations_used": len(iterations),
            "post_repair_passes": post_repair_passes,
        },
        "corridor_bounds_mm": {
            "x_lo": x_lo, "x_hi": x_hi, "y_lo": y_lo, "y_hi": y_hi,
        },
        "front_x_mm": cinfo["front_x_mm"],
        "tip_xy_mm": cinfo["tip_xy_mm"],
    }
    return ref_out, info


# ---- Measurement (same definitions as measure_c1/c4 and compute_c2_r125) ----------
def measure_attempt(adir: Path, job: str, inp_path: Path, cfg: Dict[str, Any],
                    donor_state: Dict[str, Any], *, stop_frame_mode: bool = False) -> Dict[str, Any]:
    adir = Path(inp_path).parent
    mesh_raw = _parse_mesh_for_cfg(inp_path, cfg)
    nodes = mesh_raw["nodes"]; quads = mesh_raw["quads"]; tris = mesh_raw["tris"]
    nphys = len(quads) + len(tris)
    dat_incs, odb = read_dat_and_odb(Path(inp_path).parent, job)
    steps = odb.get("steps", [])
    if len(steps) < 2 or len(steps[0].get("frames", [])) < 2 or not steps[1].get("frames"):
        return {"missing_outputs": True, "failure_reason": "INCOMPLETE_TWO_STEP_OUTPUT"}
    geom = cfg["geometry"]
    mesh_model = aic.MeshModel(
        nodes=nodes, quads=quads, tris=tris,
        n_top=set(mesh_raw["n_top"]), n_bottom=set(mesh_raw["n_bottom"]), n_pin=set(mesh_raw["n_pin"]),
        elem_levels={eid: 0 for eid in list(quads) + list(tris)},
        parent_map={}, hanging_ties=[],
        slit_y=float(geom["slit_y"]), slit_a0=float(geom["slit_a0"]),
    )
    transfer_mesh = itd2._mesh_to_transfer_dict(mesh_model)

    def _eval_frame(step_i: int, inc_i: int, fr_obj: Dict[str, Any]) -> Dict[str, Any]:
        rec = dat_incs.get((step_i, int(inc_i)))
        if rec is None:
            raise KeyError(f"DAT increment missing for ({step_i},{inc_i})")
        u, d = _dat_phys_nodal(rec.get("phys") or {}, nodes)
        mech = cand.compute_receiver_gp_mechanics_and_energies(
            receiver_mesh=transfer_mesh, u_nodal=u, d_nodal=d,
            E_GPa=osh.E_GPA, nu=osh.NU, Gc=float(cfg["material"]["gc_kn_mm"]),
            l0=float(cfg["l0_mm"]), k_res=osh.K_RES,
        )
        return {
            "step": int(step_i), "inc": int(inc_i),
            "u2_mm": float(rec["rp"]["u2"]), "rf2_kN": float(rec["rp"]["rf2"]),
            "e_el_kNmm": float(mech["elastic_energy_degraded"]),
            "e_fr_kNmm": float(mech["fracture_energy_at2"]),
            "max_d_nodal": float(max(d.values())), "d_node": d,
        }

    frames1 = steps[0]["frames"]
    frames2 = steps[1]["frames"]
    f1_first = next((fr for fr in frames1 if int(fr.get("increment", 0)) > 0), None)
    if f1_first is None:
        return {"missing_outputs": True, "failure_reason": "NO_STEP1_ACCEPTED_FRAME"}
    s1_1 = _eval_frame(1, int(f1_first["increment"]), f1_first)
    s1_end = _eval_frame(1, int(frames1[-1]["increment"]), frames1[-1])
    stop_step = len(steps)
    stop_inc = int(frames2[-1]["increment"])
    if stop_frame_mode:
        sel = select_latest_mutually_complete_frame(dat_incs, odb, min_step=2)
        if sel is None:
            return {"missing_outputs": True, "failure_reason": "NO_COMPLETE_STEP2_STOP_FRAME"}
        stop_step, stop_inc, _stop_fr = sel
        s2_end = _eval_frame(stop_step, stop_inc, _stop_fr)
    else:
        s2_end = _eval_frame(2, int(frames2[-1]["increment"]), frames2[-1])

    prev_d = prev_h = None
    min_dd = min_dh = 0.0
    heal_d = heal_h = 0
    heal_d_step1 = heal_d_step2 = 0
    heal_h_step1 = heal_h_step2 = 0
    min_dd_step = min_dd_inc = min_dd_elem = min_dd_gp = None
    min_dd_xy = None
    min_dh_step = min_dh_inc = min_dh_elem = min_dh_gp = None
    min_dh_xy = None
    n_frames = 0
    for step_i, st in enumerate(steps, start=1):
        for fr in st.get("frames", []):
            inc_i = int(fr.get("increment", 0))
            if inc_i == 0:
                continue
            if stop_frame_mode and (step_i, inc_i) > (stop_step, stop_inc):
                continue
            n_frames += 1
            cur_d = {(int(r[0]), int(r[1])): float(r[2]) for r in fr["sdvs"]["SDV1"]}
            cur_h = {(int(r[0]), int(r[1])): float(r[2]) for r in fr["sdvs"]["SDV2"]}
            if prev_d is not None and set(cur_d) == set(prev_d):
                kd = min(cur_d, key=lambda k: cur_d[k] - prev_d[k])
                dd = cur_d[kd] - prev_d[kd]
                kh = min(cur_h, key=lambda k: cur_h[k] - prev_h[k])
                dh = cur_h[kh] - prev_h[kh]
                if dd < min_dd:
                    min_dd = dd
                    min_dd_step, min_dd_inc = step_i, inc_i
                    min_dd_elem, min_dd_gp = int(kd[0]), int(kd[1])
                    try:
                        cx, cy = _elem_centroid(mesh_model, int(kd[0]))
                        min_dd_xy = [float(cx), float(cy)]
                    except Exception:
                        min_dd_xy = None
                if dh < min_dh:
                    min_dh = dh
                    min_dh_step, min_dh_inc = step_i, inc_i
                    min_dh_elem, min_dh_gp = int(kh[0]), int(kh[1])
                    try:
                        cx, cy = _elem_centroid(mesh_model, int(kh[0]))
                        min_dh_xy = [float(cx), float(cy)]
                    except Exception:
                        min_dh_xy = None
                if dd < HEALING_COUNT_DD_MAX:
                    heal_d += 1
                    if step_i == 1:
                        heal_d_step1 += 1
                    else:
                        heal_d_step2 += 1
                if dh < -1.0e-12:
                    heal_h += 1
                    if step_i == 1:
                        heal_h_step1 += 1
                    else:
                        heal_h_step2 += 1
            prev_d, prev_h = cur_d, cur_h

    tip_rule = str(geom.get("tip_rule", "max_x_d_ge_threshold"))
    thr = float(geom.get("tip_d_threshold", 0.5))
    hi = [(d, n) for n, d in s2_end["d_node"].items() if d >= thr]
    n50 = len(hi)
    tip_max_x_xy = None
    tip_to_hole_rim = None
    if tip_rule == "closest_hole_toward":
        term = SimpleNamespace(mesh=mesh_model, d_node=s2_end["d_node"])
        tip = pilot.measure_crack_tip_toward_hole(term, d_thr=thr)
        tip_xy = tip.get("tip_closest_hole_xy") or [tip.get("tip_x"), tip.get("tip_y")]
        tip_max_x_xy = tip.get("tip_max_x_xy")
        tip_to_hole_rim = tip.get("dist_to_hole_rim_mm")
        n50 = int(tip.get("n_nodes_ge_thr", n50))
        tip_source = "closest_hole_toward"
    else:
        if hi:
            _, ntip = max(hi, key=lambda t: nodes[t[1]][0])
            tip_xy = [float(nodes[ntip][0]), float(nodes[ntip][1])]
            tip_source = "d>=0.5 node with max x"
            tip_max_x_xy = list(tip_xy)
        else:
            dmax_n = max(s2_end["d_node"], key=lambda n: s2_end["d_node"][n])
            tip_xy = [float(nodes[dmax_n][0]), float(nodes[dmax_n][1])]
            tip_source = f"max-d node (d={s2_end['d_node'][dmax_n]:.4f} < {thr})"
    if tip_xy[0] is None or tip_xy[1] is None:
        tip_xy = [None, None]

    exp_holes = int(geom.get("expected_holes", 0))
    pb = tuple(float(x) for x in geom.get("plate_bounds", [0.0, 1.0, 0.0, 1.0]))
    circles = hsm.detect_circular_hole_boundaries(
        nodes, quads, tris, plate_bounds=pb,
        slit_y=float(geom["slit_y"]), slit_a0=float(geom["slit_a0"]))
    tol = float(geom.get("hole_radius_check_tol_mm", 1.5e-5))
    hole_checks = []
    for c in circles:
        min_r = min(math.hypot(xy[0] - c["cx"], xy[1] - c["cy"]) for xy in nodes.values())
        hole_checks.append({
            "cx": float(c["cx"]), "cy": float(c["cy"]), "r": float(c["r"]),
            "min_node_radius_mm": float(min_r), "untouched": bool(min_r >= c["r"] - tol),
        })
    holes_detected = len(circles)
    if exp_holes > 0:
        holes_untouched: Optional[bool] = bool(
            holes_detected == exp_holes and all(h["untouched"] for h in hole_checks))
        holes_source = "DETECTED_ON_RECEIVER_MESH"
    else:
        holes_untouched = None
        holes_source = "RECEIVER_MESH_SCAN_CASE_EXPECTS_ZERO_HOLES"

    def _pct(a: Optional[float], b: Optional[float]) -> Optional[float]:
        if a is None or b is None:
            return None
        if abs(float(b)) < 1.0e-30:
            return None
        return (float(a) / float(b) - 1.0) * 100.0

    u2_step2 = _step2_u2_diagnostics(dat_incs, float(s1_end["u2_mm"]))
    inc_csv_path, inc_rows = write_increment_rf_u_csv(adir, dat_incs)
    step2_pts = sorted(
        (int(inc), float(rec["rp"]["u2"]), float(rec["rp"]["rf2"]))
        for (si, inc), rec in dat_incs.items()
        if int(si) == 2 and isinstance(rec.get("rp"), dict)
        and rec["rp"].get("u2") is not None and rec["rp"].get("rf2") is not None
    )
    max_du2 = max_abs_du2 = 0.0
    for (_, ua, _), (_, ub, _) in zip(step2_pts, step2_pts[1:]):
        max_du2 = max(max_du2, ub - ua)
        max_abs_du2 = max(max_abs_du2, abs(ub - ua))
    if step2_pts:
        inc_peak, u2_peak, rf2_peak = max(step2_pts, key=lambda t: t[2])
    else:
        inc_peak = u2_peak = rf2_peak = None
    return {
        "missing_outputs": False,
        "label": job,
        "u2_start_mm": s1_1["u2_mm"],
        "u2_end_mm": s2_end["u2_mm"],
        "u2_step2_first_mm": u2_step2["u2_step2_first_mm"],
        "u2_step2_min_mm": u2_step2["u2_step2_min_mm"],
        "u2_step2_drop_mm": u2_step2["u2_step2_drop_mm"],
        "u2_step2_monotonic": u2_step2["u2_step2_monotonic"],
        "rf_u_increments_csv": (inc_csv_path.name if inc_csv_path is not None else None),
        "rf_u_increment_rows": int(len(inc_rows)),
        "step2_increment_count": int(len(step2_pts)),
        "step2_max_u2_increment_mm": float(max_du2),
        "step2_max_abs_u2_increment_mm": float(max_abs_du2),
        "step2_rf2_max_kN": (float(rf2_peak) if rf2_peak is not None else None),
        "step2_u2_at_rf2_max_mm": (float(u2_peak) if u2_peak is not None else None),
        "step2_inc_at_rf2_max": (int(inc_peak) if inc_peak is not None else None),
        "max_d_before": donor_state.get("max_d"),
        "max_d_after_hold": s1_end["max_d_nodal"],
        "max_d_end": s2_end["max_d_nodal"],
        "rf2_transfer_inc1_jump_pct": _pct(s1_1["rf2_kN"], donor_state.get("rf2_kN")),
        "rf2_hold_end_jump_pct": _pct(s1_end["rf2_kN"], donor_state.get("rf2_kN")),
        "e_el_hold_end_jump_pct": _pct(s1_end["e_el_kNmm"], donor_state.get("e_elastic_kNmm")),
        "e_fr_hold_end_jump_pct": _pct(s1_end["e_fr_kNmm"], donor_state.get("e_fracture_kNmm")),
        "rf2_hold_end_kN": s1_end["rf2_kN"],
        "d_healing_count": int(heal_d),
        "h_healing_count": int(heal_h),
        "d_healing_count_step1": int(heal_d_step1),
        "d_healing_count_step2": int(heal_d_step2),
        "h_healing_count_step1": int(heal_h_step1),
        "h_healing_count_step2": int(heal_h_step2),
        "min_dd": float(min_dd), "min_dh": float(min_dh),
        "min_dd_step": min_dd_step, "min_dd_inc": min_dd_inc,
        "min_dd_elem": min_dd_elem, "min_dd_gp": min_dd_gp,
        "min_dd_xy_mm": min_dd_xy,
        "min_dh_step": min_dh_step, "min_dh_inc": min_dh_inc,
        "min_dh_elem": min_dh_elem, "min_dh_gp": min_dh_gp,
        "min_dh_xy_mm": min_dh_xy,
        "n_frames_post_hold": int(n_frames),
        "rf2_end_kN": s2_end["rf2_kN"],
        "e_el_end_kNmm": s2_end["e_el_kNmm"],
        "e_fr_end_kNmm": s2_end["e_fr_kNmm"],
        "elems": nphys, "q4": len(quads), "t3": len(tris), "n_nodes": len(nodes),
        "hanging_ties": 0,
        "nodes_d_ge_0p5": int(n50),
        "d_ge05_components": compute_d_ge_threshold_components(nodes, quads, tris, s2_end["d_node"], s2_end.get("d_elem"), 0.5),
        "tip_xy_mm": tip_xy,
        "tip_x_mm": tip_xy[0], "tip_y_mm": tip_xy[1],
        "tip_source": tip_source,
        "tip_max_x_xy_mm": tip_max_x_xy,
        "tip_to_hole_rim_mm": tip_to_hole_rim,
        "holes_detected": int(holes_detected),
        "holes_untouched": holes_untouched,
        "holes_status_source": holes_source,
        "hole_checks": hole_checks,
        "terminal_step": int(stop_step),
        "terminal_inc": int(s2_end["inc"]),
        "step1_hold_end_rf2_kN": s1_end["rf2_kN"],
    }


# ---- Real backend -----------------------------------------------------------------
class AbaqusBackend:
    """Single-job real backend: runs Abaqus inline via subprocess (no qsub)."""

    def __init__(self, cfg: Dict[str, Any], repo_root: Path = REPO_ROOT, clock: Any = None,
                 runner: Optional[Callable[..., Dict[str, Any]]] = None,
                 extractor: Optional[Callable[..., Any]] = None) -> None:
        self.cfg = cfg
        self.repo_root = Path(repo_root)
        self.clock = clock
        self.runner = runner or self._default_run_abaqus
        self.extractor = extractor or self._default_extract_odb
        self._states: Dict[str, aic.CommittedState] = {}
        self._metas: Dict[str, Dict[str, Any]] = {}

    # -- repo resolution
    def _resolve_repo(self, rel: str) -> Path:
        p = Path(rel)
        cand = p if p.is_absolute() else (self.repo_root / p)
        if not cand.is_file():
            raise FileNotFoundError(f"Required staged source file missing: {cand}")
        return cand

    # -- solver/extraction subprocesses
    def _early_abort_feed_check(self, adir: Path, cfg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not core._predictive_v3_enabled(cfg):
            return None
        pc = core._predictive_cfg(cfg); v3 = core._predictive_v3_cfg(cfg)
        ea = pc.get("early_abort") or v3.get("early_abort") or {}
        if not bool(ea.get("enabled", False)):
            return None
        feed = Path(adir) / str(ea.get("feed_filename", "early_abort_live_metrics.json"))
        if not feed.is_file():
            return None
        try:
            data = json.loads(feed.read_text(encoding="utf-8"))
        except Exception:
            return None
        obs = data.get("observations") if isinstance(data, dict) else data
        ev = core.evaluate_early_abort_monitor(cfg, obs or [])
        return ev if ev.get("abort") else None

    def _stop_and_accept_feed_check(self, adir: Path, cfg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not core._stop_and_accept_enabled(cfg):
            return None
        sa_cfg = core._stop_and_accept_cfg(cfg)
        feed = Path(adir) / str(sa_cfg.get("feed_filename", "v1_1_stop_and_accept_live_metrics.json"))
        if not feed.is_file():
            return None
        try:
            data = json.loads(feed.read_text(encoding="utf-8"))
        except Exception:
            return None
        obs = data.get("observations") if isinstance(data, dict) else data
        ev = core.evaluate_stop_and_accept_monitor(cfg, obs or [])
        if isinstance(data, dict):
            ev["monitoring_overhead_sec"] = float(data.get("monitoring_overhead_sec") or 0.0)
            ev["probe_count"] = int(data.get("probe_count") or 0)
        return ev if ev.get("stop_and_accept") else None

    def _default_run_abaqus(self, adir: Path, job: str, deck_name: str, uel_name: str,
                            cfg: Dict[str, Any], timeout: float) -> Dict[str, Any]:
        exe = str(cfg["solver"].get("abaqus_executable", "abaqus"))
        cmd = [
            exe, f"job={job}", f"input={deck_name}", f"user={uel_name}",
            f"cpus={int(cfg['solver'].get('cpus', 1))}",
            f"memory={int(cfg['solver'].get('memory_gb', 16))} gb",
            "interactive",
        ]
        log_path = adir / f"{job}_stdout.log"
        t0 = time.monotonic()
        timed_out = False
        early_aborted = None
        stop_and_accept_ev = None
        rc: Optional[int] = None
        pc = core._predictive_cfg(cfg); v3 = core._predictive_v3_cfg(cfg)
        ea_cfg = pc.get("early_abort") or v3.get("early_abort") or {}
        ea_active = bool((core._predictive_v3_enabled(cfg) or core._predictive_v4_enabled(cfg))
                         and ea_cfg.get("enabled", False))
        sa_cfg = core._stop_and_accept_cfg(cfg)
        sa_active = bool(core._stop_and_accept_enabled(cfg))
        poll_sec = max(1.0, float(
            sa_cfg.get("poll_interval_sec", 15.0) if sa_active else ea_cfg.get("poll_interval_sec", 30.0)
        ))
        deadline = (t0 + float(timeout)) if (timeout and float(timeout) > 0) else None
        producer = None
        producer_started = False
        stop_file = adir / f"{job}_live_producer.stop"
        feed_file = adir / str(
            sa_cfg.get("feed_filename", "v1_1_stop_and_accept_live_metrics.json")
            if sa_active else ea_cfg.get("feed_filename", "early_abort_live_metrics.json")
        )
        with log_path.open("w", encoding="utf-8", errors="replace") as lf:
            try:
                if os.name == "posix":
                    proc = subprocess.Popen(cmd, cwd=str(adir), stdout=lf, stderr=subprocess.STDOUT,
                                            start_new_session=True)
                else:
                    proc = subprocess.Popen(cmd, cwd=str(adir), stdout=lf, stderr=subprocess.STDOUT)
                want_producer = bool(
                    (sa_active and sa_cfg.get("producer_enabled", True))
                    or (ea_active and ea_cfg.get("producer_enabled", False))
                )
                if want_producer:
                    pscript = Path(__file__).with_name("live_odb_metrics_producer.py")
                    if pscript.is_file():
                        try:
                            if stop_file.exists():
                                stop_file.unlink()
                            plog_name = f"{job}_v1_1_live_producer.log" if sa_active else f"{job}_early_abort_producer.log"
                            plog = (adir / plog_name).open("w", encoding="utf-8", errors="replace")
                            pcmd = [
                                exe, "python", str(pscript),
                                "--odb", str(adir / f"{job}.odb"), "--out", str(feed_file),
                                "--l0", str(float(cfg["l0_mm"])),
                                "--damage-threshold", str(float(sa_cfg.get("early_threshold", 0.30) if sa_active else ea_cfg.get("damage_threshold", 0.30))),
                                "--interval", str(float(sa_cfg.get("producer_interval_sec", 15.0) if sa_active else ea_cfg.get("producer_interval_sec", 15.0))),
                                "--max-seconds", str(max(60.0, float(timeout or 14400.0) + 30.0)),
                                "--stop-file", str(stop_file),
                            ]
                            if sa_active:
                                gs_cfg = core._graded_safety_cfg(cfg)
                                pcmd.extend([
                                    "--v1-1-mode",
                                    "--fine-h-over-l0", str(float(gs_cfg.get("fine_h_over_l0", 0.5))),
                                    "--ring1-h-over-l0", str(float(gs_cfg.get("ring1_h_over_l0", 1.0))),
                                    "--mature-threshold", str(float(sa_cfg.get("mature_threshold", 0.50))),
                                ])
                                am_cfg = sa_cfg.get("adaptive_monitoring") or {}
                                if bool(am_cfg.get("enabled", False)):
                                    pcmd.extend([
                                        "--adaptive-monitoring",
                                        "--min-interval", str(float(am_cfg.get("min_interval_sec", 2.0))),
                                        "--max-interval", str(float(am_cfg.get("max_interval_sec", 20.0))),
                                        "--probe-movement-l0-mult", str(float(am_cfg.get("probe_movement_l0_mult", 0.5))),
                                        "--headroom-large-l0-mult", str(float(am_cfg.get("headroom_large_l0_mult", 4.0))),
                                        "--trigger-margin-l0-mult", str(float(am_cfg.get("trigger_margin_l0_mult", 1.5))),
                                    ])
                            producer = subprocess.Popen(pcmd, cwd=str(adir), stdout=plog, stderr=subprocess.STDOUT)
                            producer_started = True
                        except Exception as exc:
                            lf.write(f"LIVE_PRODUCER_START_FAILED: {type(exc).__name__}:{exc}\n")

                def _terminate_proc() -> None:
                    try:
                        if os.name == "posix":
                            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                        else:
                            proc.kill()
                    except Exception:
                        try:
                            proc.kill()
                        except Exception:
                            pass
                    try:
                        proc.wait(timeout=30.0)
                    except Exception:
                        pass

                monitor_active = bool(ea_active or sa_active)
                if not monitor_active and deadline is None:
                    rc = proc.wait()
                else:
                    while True:
                        remaining = (deadline - time.monotonic()) if deadline is not None else None
                        if remaining is not None and remaining <= 0.0:
                            timed_out = True
                            _terminate_proc()
                            rc = -9
                            break
                        wait_for = poll_sec if monitor_active else remaining
                        if remaining is not None and wait_for is not None:
                            wait_for = min(wait_for, max(0.05, remaining))
                        try:
                            rc = proc.wait(timeout=wait_for)
                            break
                        except subprocess.TimeoutExpired:
                            if sa_active:
                                sev = self._stop_and_accept_feed_check(adir, cfg)
                                if sev:
                                    stop_and_accept_ev = sev
                                    _terminate_proc()
                                    rc = -9
                                    break
                            elif ea_active:
                                ev = self._early_abort_feed_check(adir, cfg)
                                if ev:
                                    early_aborted = ev
                                    _terminate_proc()
                                    rc = -9
                                    break
                            if deadline is not None and time.monotonic() >= deadline - 1e-9:
                                timed_out = True
                                _terminate_proc()
                                rc = -9
                                break
            except FileNotFoundError:
                lf.write(f"ABAQUS_EXECUTABLE_NOT_FOUND: {exe}\n")
                rc = 127
            finally:
                if producer_started:
                    try:
                        stop_file.write_text("stop\n", encoding="utf-8")
                    except Exception:
                        pass
                if producer is not None:
                    try:
                        producer.terminate()
                        producer.wait(timeout=10.0)
                    except Exception:
                        try: producer.kill()
                        except Exception: pass
        mon_sec = 0.0
        if feed_file.is_file():
            try:
                fdata = json.loads(feed_file.read_text(encoding="utf-8"))
                if isinstance(fdata, dict):
                    mon_sec = float(fdata.get("monitoring_overhead_sec") or 0.0)
            except Exception:
                pass
        return {"returncode": int(rc if rc is not None else -1), "wall_sec": time.monotonic() - t0,
                "timed_out": timed_out, "cmd": cmd,
                "early_aborted": early_aborted,
                "stop_and_accept_triggered": bool(stop_and_accept_ev is not None),
                "stop_and_accept_eval": stop_and_accept_ev,
                "monitoring_overhead_sec": mon_sec,
                "early_abort_producer_started": bool(producer_started),
                "early_abort_feed_present": bool(feed_file.is_file())}

    def _default_extract_odb(self, adir: Path, job: str, cfg: Dict[str, Any]) -> Path:
        exe = str(cfg["solver"].get("abaqus_executable", "abaqus"))
        odb_file = adir / f"{job}.odb"
        if not odb_file.is_file():
            raise RuntimeError(f"ODB_MISSING:{odb_file.name}")
        odb_path = odb_file.as_posix()
        out_path = (adir / "odb_extract.json.gz").as_posix()
        script = adir / f"_extract_odb_{job}.py"

        cutoff_step = cutoff_inc = None
        coarse_job = str(cfg.get("coarse_donor", {}).get("job_base", ""))
        if str(job) == coarse_job:
            dat_path = adir / f"{job}.dat"
            if dat_path.is_file():
                dat_incs = g0a.parse_dat_increments(dat_path)
                cutoff_step, cutoff_inc = select_coarse_cutoff_from_dat(dat_incs, cfg)
                del dat_incs
        limited = cutoff_step is not None and cutoff_inc is not None

        code = (
            "import gzip, json\n"
            "from odbAccess import openOdb\n"
            f"odb = openOdb({odb_path!r}, readOnly=True)\n"
            "asm = odb.rootAssembly\n"
            "inst = asm.instances[list(asm.instances.keys())[0]]\n"
            "n_rp = asm.nodeSets['N_RP'] if 'N_RP' in asm.nodeSets else inst.nodeSets['N_RP']\n"
            f"LIMITED = {limited!r}\n"
            f"CUTOFF_STEP = {cutoff_step!r}\n"
            f"CUTOFF_INC = {cutoff_inc!r}\n"
            "steps_out = []\n"
            "for si, (sname, step) in enumerate(odb.steps.items(), start=1):\n"
            "    frames_out = []\n"
            "    for fi, fr in enumerate(step.frames):\n"
            "        inc = int(fr.incrementNumber)\n"
            "        rec = {'step': sname, 'frame_index': fi, 'increment': inc,\n"
            "               'frame_value': float(fr.frameValue), 'description': str(fr.description)}\n"
            "        u_rp = fr.fieldOutputs['U'].getSubset(region=n_rp).values\n"
            "        rf_rp = fr.fieldOutputs['RF'].getSubset(region=n_rp).values\n"
            "        rec['rp_u'] = {int(v.nodeLabel): [float(x) for x in v.data] for v in u_rp}\n"
            "        rec['rp_rf'] = {int(v.nodeLabel): [float(x) for x in v.data] for v in rf_rp}\n"
            "        collect_sdvs = (not LIMITED) or (si == CUTOFF_STEP and inc == CUTOFF_INC)\n"
            "        sdvs = {}\n"
            "        if collect_sdvs:\n"
            "            for k in ('SDV1', 'SDV2'):\n"
            "                if k in fr.fieldOutputs:\n"
            "                    fo = fr.fieldOutputs[k]\n"
            "                    blks = fo.bulkDataBlocks\n"
            "                    if blks:\n"
            "                        rows = []\n"
            "                        for blk in blks:\n"
            "                            els = blk.elementLabels.tolist()\n"
            "                            ips = blk.integrationPoints.tolist() if blk.integrationPoints is not None else [1] * len(els)\n"
            "                            das = blk.data[:, 0].tolist() if getattr(blk.data, 'ndim', 1) == 2 else blk.data.tolist()\n"
            "                            rows.extend([[int(e), int(p), float(d)] for e, p, d in zip(els, ips, das)])\n"
            "                        sdvs[k] = rows\n"
            "                    else:\n"
            "                        vals = fo.values\n"
            "                        sdvs[k] = [[int(v.elementLabel), int(getattr(v, 'integrationPoint', 1) or 1), float(v.data)] for v in vals]\n"
            "        rec['sdvs'] = sdvs\n"
            "        frames_out.append(rec)\n"
            "    steps_out.append({'step_name': sname, 'frames': frames_out})\n"
            f"with gzip.open({out_path!r}, 'wb', compresslevel=1) as gz:\n"
            "    gz.write(json.dumps({'steps': steps_out}, separators=(',', ':')).encode('utf-8'))\n"
            "odb.close()\n"
        )
        script.write_text(code, encoding="ascii")
        timeout = float(cfg["solver"].get("per_attempt_timeout_sec") or 900.0)
        r = subprocess.run([exe, "python", str(script)], cwd=str(adir), capture_output=True,
                           text=True, timeout=min(timeout, 1800.0))
        if r.returncode != 0:
            raise RuntimeError(f"abaqus python ODB extraction failed rc={r.returncode}: {(r.stdout or '')[-1000:]} {(r.stderr or '')[-1000:]}")
        if not (adir / "odb_extract.json.gz").is_file():
            raise RuntimeError("abaqus python ODB extraction produced no odb_extract.json.gz")
        return adir / "odb_extract.json.gz"

    # -- helpers
    def _sta_completed(self, adir: Path, job: str) -> bool:
        sta = adir / f"{job}.sta"
        if not sta.is_file():
            return False
        txt = sta.read_text(encoding="utf-8", errors="replace")
        return "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in txt

    @staticmethod
    def _parse_sta_msg_cost_stats(adir: Path, job: str) -> Dict[str, Any]:
        return parse_sta_msg_cost_stats(adir, job)

    def _get_committed_state(self, run_dir: Path, summary: Dict[str, Any], cfg: Dict[str, Any],
                             *, override_step_inc: Optional[Tuple[int, int]] = None
                             ) -> Tuple[aic.CommittedState, Dict[str, Any]]:
        aid = str(summary.get("attempt_id"))
        cache_key = aid if override_step_inc is None else f"{aid}@s{override_step_inc[0]}i{override_step_inc[1]}"
        if cache_key in self._states:
            return self._states[cache_key], self._metas[cache_key]
        loader = summary.get("state_loader")
        if not loader:
            raise RuntimeError(f"No state_loader for donor {aid!r}; cannot reconstruct committed state")
        inp = run_dir / str(loader["inp_rel"])
        ev = run_dir / str(loader["ev_rel"])
        step = int(override_step_inc[0]) if override_step_inc is not None else int(loader["step"])
        inc = int(override_step_inc[1]) if override_step_inc is not None else int(loader["inc"])
        st, meta = load_state_from_outputs(
            inp, ev, cfg, step=step, inc=inc,
            source_job_id=str(loader.get("source_job_id", aid)), attempt_id=aid)
        self._states[cache_key] = st
        self._metas[cache_key] = meta
        return st, meta

    def _new_coarse_dir(self, run_dir: Path) -> Path:
        base = run_dir / "donor" / "coarse_donor"
        if not base.exists():
            return base
        i = 1
        while (run_dir / "donor" / f"coarse_donor_r{i}").exists():
            i += 1
        return run_dir / "donor" / f"coarse_donor_r{i}"

    # -- coarse donor
    def run_coarse_donor(self, cfg: Dict[str, Any], run_dir: Path) -> Dict[str, Any]:
        t_prep0 = time.monotonic()
        run_dir = Path(run_dir)
        adir = self._new_coarse_dir(run_dir)
        adir.mkdir(parents=True, exist_ok=True)
        fresh_s0 = (cfg.get("coarse_donor") or {}).get("fresh_start_step0") or {}
        src_deck = self._resolve_repo(fresh_s0.get("initial_coarse_deck_rel") or cfg["coarse_donor"]["deck_rel"])
        src_uel = self._resolve_repo(cfg["coarse_donor"]["uel_rel"])
        job = str(cfg["coarse_donor"]["job_base"])
        deck_name = f"{job}.inp"
        step0_audit = None
        if fresh_s0.get("enabled"):
            step0_audit, _, _, _ = fresh_step0.write_step0_deck(cfg, src_deck, adir / deck_name, job)
            _write_lf(adir / "step0_refinement_audit.json", json.dumps(step0_audit, indent=2) + "\n")
        else:
            shutil.copyfile(src_deck, adir / deck_name)
        uel_dst = copy_and_verify_uel(adir, src_uel)
        deck_sha_up = core.sha256_upper_file(adir / deck_name)
        raw_mesh = sixg.parse_case1_inp_mesh(adir / deck_name)
        nn, nphys = sdb._validate_mesh_contiguous(raw_mesh["nodes"], raw_mesh["quads"], raw_mesh["tris"])
        d_lb = {nid: 0.0 for nid in raw_mesh["nodes"]}
        contracts = write_contract_files(
            adir, cfg, raw_mesh["nodes"], raw_mesh["quads"], raw_mesh["tris"], d_lb, job,
            "coarse_donor-0001", deck_sha_up, str(cfg["coarse_donor"]["campaign_id"]),
        )
        prep_wall = round(time.monotonic() - t_prep0, 6)
        timeout = float(cfg["solver"].get("per_attempt_timeout_sec") or 0.0)
        solver = self.runner(adir, job, deck_name, uel_dst.name, cfg, timeout)
        t_post0 = time.monotonic()
        attempt_dir_rel = adir.relative_to(run_dir).as_posix()
        sta_ok = self._sta_completed(adir, job)
        solver_wall = float(solver.get("wall_sec", 0.0))
        sta_stats = parse_sta_msg_cost_stats(adir, job)

        def _fail(reason: str, failure_phase: str) -> Dict[str, Any]:
            post_wall = round(time.monotonic() - t_post0, 6)
            status = "SOLVER_FAILED" if failure_phase == "SOLVER" else "POSTPROCESS_FAILED"
            metrics = {
                "solver_status": status, "failure_phase": failure_phase, "failure_reason": reason,
                "exit_status": int(solver.get("returncode", -1)),
                "sta_completed_successfully": bool(sta_ok),
                "label": job, "pbs_walltime": _hms_string(solver_wall),
                "elems": int(nphys),
                "preprocessing_wall_sec": prep_wall,
                "postprocess_wall_sec": post_wall,
                "total_increments": sta_stats.get("total_increments"),
                "total_iterations": sta_stats.get("total_iterations"),
                "total_cutbacks": sta_stats.get("total_cutbacks"),
            }
            return {"attempt_id": "coarse_donor", "solver_status": status,
                    "metrics": metrics, "state": None, "solver_wall_sec": solver_wall,
                    "preprocessing_wall_sec": prep_wall, "postprocess_wall_sec": post_wall,
                    "attempt_dir_rel": attempt_dir_rel}

        if int(solver.get("returncode", -1)) != 0 or solver.get("timed_out") or not sta_ok:
            reason = "TIMED_OUT" if solver.get("timed_out") else (
                "NONZERO_EXIT" if int(solver.get("returncode", -1)) != 0 else "STA_NOT_COMPLETED")
            return _fail(reason, "SOLVER")
        try:
            self.extractor(adir, job, cfg)
        except Exception as exc:  # noqa: BLE001
            return _fail(f"ODB_EXTRACTION_FAILED:{exc}", "ODB_EXTRACTION")
        try:
            dat_incs, odb = read_dat_and_odb(adir, job)
            sel = select_causal_cutoff(dat_incs, odb, cfg)
            st, meta = load_state_from_outputs(
                adir / deck_name, adir, cfg, step=sel["step"], inc=sel["inc"],
                source_job_id=job, attempt_id="coarse_donor", preloaded=(dat_incs, odb))
            del dat_incs, odb
        except Exception as exc:  # noqa: BLE001
            return _fail(f"COARSE_DONOR_STATE_LOAD_FAILED:{exc}", "STATE_LOAD")
        self._states["coarse_donor"] = st
        self._metas["coarse_donor"] = meta
        inp_rel = f"{attempt_dir_rel}/{deck_name}"
        ev_rel = attempt_dir_rel
        state = _state_summary_from_committed(
            st, meta, attempt_id="coarse_donor", label="C00_DONOR", inp_rel=inp_rel, ev_rel=ev_rel,
            loader={"kind": "coarse_cutoff", "inp_rel": inp_rel, "ev_rel": ev_rel,
                    "step": sel["step"], "inc": sel["inc"], "source_job_id": job,
                    "attempt_id": "coarse_donor"})
        post_wall = round(time.monotonic() - t_post0, 6)
        metrics = {
            "solver_status": "SOLVED", "exit_status": int(solver.get("returncode", 0)),
            "sta_completed_successfully": bool(sta_ok), "label": "C00_DONOR",
            "pbs_walltime": _hms_string(solver_wall),
            "preprocessing_wall_sec": prep_wall,
            "postprocess_wall_sec": post_wall,
            "total_increments": sta_stats.get("total_increments"),
            "total_iterations": sta_stats.get("total_iterations"),
            "total_cutbacks": sta_stats.get("total_cutbacks"),
            "u2_mm": float(meta["u2_mm"]), "rf2_kN": float(meta["dat_rp_rf2_kN"]),
            "e_elastic_kNmm": float(meta["donor_e_elastic_kNmm"]),
            "e_fracture_kNmm": float(meta["donor_e_fracture_kNmm"]),
            "max_d": float(meta["donor_max_d"]),
            "elems": int(meta["elems"]), "q4": int(meta["q4"]), "t3": int(meta["t3"]),
            "n_nodes": int(meta["n_nodes"]),
            "cutoff_step": sel["step"], "cutoff_inc": sel["inc"], "cutoff_t": sel["cutoff_t"],
            "cutoff_rule": sel["cutoff_rule"], "cutoff_max_d": sel["cutoff_max_d"],
            "cutoff_trigger_value": sel["cutoff_trigger_value"],
            "contract": _json_safe(contracts),
            "deck_sha256_upper": deck_sha_up,
        }
        if step0_audit is not None:
            metrics["step0_refinement"] = {
                "initial_coarse_elems": step0_audit.get("base_nphys"),
                "step0_refined_elems": step0_audit.get("nphys"),
                "disc_elems": step0_audit.get("disc_elems"),
                "disc_radius_mm": step0_audit.get("disc_radius_mm"),
                "disc_center_xy_mm": step0_audit.get("disc_center_xy_mm"),
                "annulus_elems": step0_audit.get("annulus_elems"),
                "annulus_holes": step0_audit.get("annulus_holes"),
                "audit_rel": f"{attempt_dir_rel}/step0_refinement_audit.json",
                "policy": step0_audit.get("step0_policy"),
            }
        return {"attempt_id": "coarse_donor", "solver_status": "SOLVED", "metrics": metrics,
                "state": state, "solver_wall_sec": solver_wall,
                "preprocessing_wall_sec": prep_wall, "postprocess_wall_sec": post_wall,
                "attempt_dir_rel": attempt_dir_rel}

    # -- cycle preparation (geometry + transfer + deck + contracts; no solver)
    def prepare_cycle_attempt(self, cfg: Dict[str, Any], run_dir: Path, request: Dict[str, Any]
                              ) -> Dict[str, Any]:
        run_dir = Path(run_dir)
        attempt_id = str(request["attempt_id"])
        cycle = int(request["cycle"])
        adir = run_dir / "attempts" / attempt_id
        adir.mkdir(parents=True, exist_ok=True)
        donor_summary = request["donor_state"]
        base_summary = request.get("base_donor_state") or donor_summary
        halving_level = int(request.get("halving_level") or 0)
        # V7 MONOTONIC ROLLBACK: never step the donor state back below the accepted donor
        # end. Retry holds the accepted donor end u2 and advances by the already-halved
        # request advance (donor_end + advance/2^h).
        donor_st, donor_meta = self._get_committed_state(run_dir, donor_summary, cfg)
        base_st, base_meta = self._get_committed_state(run_dir, base_summary, cfg)
        effective_donor_summary = donor_summary
        v13en = v1_3_locality_enabled(cfg)
        v13loc = v1_3_locality_cfg(cfg)
        v13_raw_base_mesh = None
        if v13en:
            fs0 = (cfg.get("coarse_donor") or {}).get("fresh_start_step0") or {}
            src_deck_rel = fs0.get("initial_coarse_deck_rel") or (cfg.get("coarse_donor") or {}).get("deck_rel")
            if not src_deck_rel:
                raise RuntimeError("V1_3_RAW_COARSE_BASE_DECK_MISSING")
            v13_raw_base_mesh = build_v1_3_raw_coarse_base_mesh(cfg, self._resolve_repo(src_deck_rel))
        v13_active_secs = request.get("v1_3_active_secondary_hotspots")
        v13_tip_dir = request.get("v1_3_tip_direction_xy")

        ref_cfg = cfg["cycle"]["refinement"]
        geom = cfg["geometry"]
        pb = tuple(float(x) for x in geom.get("plate_bounds", [0.0, 1.0, 0.0, 1.0]))
        sy = float(geom["slit_y"]); sa = float(geom["slit_a0"])
        strategy = str(ref_cfg["strategy"])
        v2en = bool(core._predictive_v2_enabled(cfg))
        v2c = core._predictive_v2_cfg(cfg) if v2en else {}
        if strategy == "ratio_cavity_base":
            cav_eids, ref_info = select_cavity_eids(base_st, donor_st, cfg, cycle)
            if not cav_eids:
                raise RuntimeError("ratio_cavity_base: empty cavity element set (fail-closed)")
            power = min(cycle, int(ref_cfg.get("ratio_max_power", 1)))
            ratio = float(ref_cfg["ratio"]) ** power
            ref_out = r2s.build_ratio_cavity_mesh(base_st, cav_eids, ratio=ratio)
            ref_out["green_q4_split_count"] = 0
            ref_out["green_t3_split_count"] = int(ref_out["n_cav_tris"])
            ref_info["ratio_power"] = int(power)
            ref_info["ratio"] = float(ratio)
            ref_info["cavity_eids_count"] = len(cav_eids)
            ref_info["strategy"] = "ratio_cavity_base"
        elif strategy == "red_green_current":
            if v2en:
                bcfg = v2c.get("element_budget") or {}
                target_max = int(bcfg.get("target_max", 14000))
                review_max = int(bcfg.get("review_max", 16000))
                v4c_budget = core._predictive_v4_cfg(cfg) if core._predictive_v4_enabled(cfg) else {}
                hs_budget = (v4c_budget.get("secondary_hole_protection") or {})
                bn = hs_budget.get("budget_narrowing") or {}
                levels = list(bn.get("levels") or []) if bool(bn.get("enabled", False)) else []
                remedy_req = request.get("coverage_wedge_remedy")
                if levels and isinstance(remedy_req, dict):
                    rem = dict(remedy_req)
                    base_lv = next((dict(x) for x in levels if int(x.get("level", -1)) == int(rem.get("budget_narrowing_level", -1))), dict(levels[0]))
                    rsc = max(0.0005, min(1.0, float(rem.get("width_scale", base_lv.get("width_scale", 1.0)))))
                    levels = []
                    for j, wf in enumerate((1.0, 0.5, 0.25)):
                        lv = dict(base_lv)
                        lv["width_scale"] = max(0.0005, min(1.0, rsc * wf))
                        lv["remedy_level"] = int(rem.get("remedy_level") or 1)
                        lv["remedy_width_step"] = int(j)
                        lv["remedy_policy"] = str(rem.get("policy") or "widen_wedge_one_level_narrow_graded_widths_before_terminal")
                        levels.append(lv)
                budget_attempts = []
                chosen = None
                if levels:
                    for idx_lvl, raw_lvl in enumerate(levels):
                        lvl = dict(raw_lvl)
                        sc = max(0.0005, min(1.0, float(lvl.get("width_scale", 1.0))))
                        ro, ri = build_red_green_receiver(
                            donor_st, cfg, cycle,
                            coverage_enlarge_level=int(request.get("coverage_enlarge_level") or 0),
                            local_patch=request.get("coverage_local_patch"),
                            predictive_context=request.get("predictive_context"),
                            rebuild_base_st=base_st, v2_width_scale=sc,
                            wedge_narrowing_level=lvl)
                        ne = len(ro["quads"]) + len(ro["tris"])
                        att = {
                            "narrowing_level": int(lvl.get("level", idx_lvl)),
                            "core_half_angle_deg": float(lvl.get("core_half_angle_deg", 30.0)),
                            "ring1_half_angle_deg": float(lvl.get("ring1_half_angle_deg", 60.0)),
                            "ring2_half_angle_deg": float(lvl.get("ring2_half_angle_deg", 75.0)),
                            "width_scale": sc, "elems": int(ne),
                        }
                        if lvl.get("remedy_level") is not None:
                            att["remedy_level"] = int(lvl["remedy_level"])
                            att["remedy_width_step"] = int(lvl.get("remedy_width_step", 0))
                        budget_attempts.append(att)
                        ri["element_budget"] = {
                            "target_max": target_max, "review_max": review_max,
                            "width_scale": sc, "elems": int(ne),
                            "narrowing_level": att["narrowing_level"],
                            "narrowing_policy": str(bn.get("policy", "v4_2_progressive_wedge_and_width_narrowing_before_budget_failure")),
                            "attempts": [dict(x) for x in budget_attempts],
                        }
                        if lvl.get("remedy_level") is not None:
                            ri["element_budget"]["coverage_wedge_remedy"] = {
                                "remedy_level": int(lvl["remedy_level"]),
                                "budget_narrowing_level": att["narrowing_level"],
                                "width_scale": sc,
                                "policy": str(lvl.get("remedy_policy")),
                            }
                        if chosen is None or ne < (len(chosen[0]["quads"]) + len(chosen[0]["tris"])):
                            chosen = (ro, ri)
                        if ne <= target_max:
                            chosen = (ro, ri)
                            break
                else:
                    scales = [float(x) for x in (bcfg.get("shrink_scales") or [1.0, 0.75, 0.5, 0.25, 0.1])]
                    scales = [max(0.05, min(1.0, s)) for s in scales] or [1.0]
                    for sc in scales:
                        ro, ri = build_red_green_receiver(
                            donor_st, cfg, cycle,
                            coverage_enlarge_level=int(request.get("coverage_enlarge_level") or 0),
                            local_patch=request.get("coverage_local_patch"),
                            predictive_context=request.get("predictive_context"),
                            rebuild_base_st=base_st, v2_width_scale=sc)
                        ne = len(ro["quads"]) + len(ro["tris"])
                        budget_attempts.append({"narrowing_level": None, "width_scale": float(sc), "elems": int(ne)})
                        ri["element_budget"] = {
                            "target_max": target_max, "review_max": review_max,
                            "width_scale": float(sc), "elems": int(ne),
                            "attempts": [dict(x) for x in budget_attempts],
                        }
                        if chosen is None or ne < (len(chosen[0]["quads"]) + len(chosen[0]["tris"])):
                            chosen = (ro, ri)
                        if ne <= target_max:
                            chosen = (ro, ri)
                            break
                ref_out, ref_info = chosen
                nfinal = len(ref_out["quads"]) + len(ref_out["tris"])
                bstat_obj = core.v2_element_budget_status(cfg, nfinal)
                bstat = bstat_obj["status"]
                ref_info["element_budget"].update({
                    "status": bstat, "elems": int(nfinal),
                    "target_exceeded": bool(nfinal > target_max),
                    "review_cap_exceeded": bool(nfinal > review_max),
                })
                if nfinal > review_max:
                    diag = {
                        "schema": "V2_ELEMENT_BUDGET_FAILURE_V1", "attempt_id": attempt_id,
                        "cycle": int(cycle), "target_max": target_max, "review_max": review_max,
                        "final_elems": int(nfinal), "attempts": budget_attempts,
                        "narrowing_levels_exhausted": bool(levels),
                        "reason": "V2_ELEMENT_BUDGET_REVIEW_REQUIRED: all wedge/width narrowing levels exhausted without <=review_max; do not solve",
                    }
                    _write_lf(adir / "v2_element_budget_failure.json", json.dumps(_json_safe(diag), indent=2) + "\n")
                    try:
                        meshm = aic.MeshModel(
                            nodes=ref_out["nodes"], quads=ref_out["quads"], tris=ref_out["tris"],
                            n_top=set(ref_out.get("top_nids") or ()), n_bottom=set(ref_out.get("bottom_nids") or ()),
                            n_pin=set(ref_out.get("pin_nids") or ()), elem_levels={}, parent_map={},
                            hanging_ties=[], slit_y=sy, slit_a0=sa)
                        dn_review = {}
                        if donor_st.mesh.nodes and donor_st.d_node:
                            dxy = np.asarray([[donor_st.mesh.nodes[int(n)][0], donor_st.mesh.nodes[int(n)][1]]
                                              for n in donor_st.d_node if int(n) in donor_st.mesh.nodes], float)
                            dvals = np.asarray([float(donor_st.d_node[int(n)]) for n in donor_st.d_node
                                                if int(n) in donor_st.mesh.nodes], float)
                            if len(dxy) > 0:
                                dd, ii = cKDTree(dxy).query(np.asarray([[xy[0], xy[1]] for xy in meshm.nodes.values()], float), k=1)
                                dn_review = {int(n): float(dvals[int(ii[k])]) for k, n in enumerate(meshm.nodes.keys())}
                        write_mesh_damage_snapshot(
                            adir, attempt_id=attempt_id, cycle=cycle,
                            attempt_index=int(request.get("attempt_index") or 1),
                            phase="pre_solve", case_id=str(cfg["case_id"]),
                            status="PREPARED_BUDGET_REVIEW", label="V2_BUDGET_REVIEW_NOT_SOLVED",
                            u2_mm=float(donor_st.u_ext_mm),
                            rf2_kN=float(donor_summary.get("rf2_kN")) if donor_summary.get("rf2_kN") is not None else None,
                            mesh=meshm, d_node=dn_review,
                            d_elem={eid: sum(dn_review.get(n, 0.0) for n in conn) / float(len(conn))
                                    for eid, conn in list(meshm.quads.items()) + list(meshm.tris.items())},
                            tip_xy_mm=_state_tip(donor_st)[:2], accepted=False)
                    except Exception:
                        pass
                    core.assert_v2_element_budget_solvable(cfg, nfinal)
                    raise RuntimeError(
                        f"ELEMENT_BUDGET_EXCEEDED_REVIEW_REQUIRED: final_elems={nfinal} > review_max={review_max}; "
                        f"attempts={budget_attempts}; mesh snapshot/diagnosis written, solver not run")
            else:
                ref_out, ref_info = build_red_green_receiver(
                    donor_st, cfg, cycle,
                    coverage_enlarge_level=int(request.get("coverage_enlarge_level") or 0),
                    local_patch=request.get("coverage_local_patch"),
                    predictive_context=request.get("predictive_context"),
                    rebuild_base_st=base_st,
                    rebuild_base_mesh=v13_raw_base_mesh,
                    active_secondary_hotspots=v13_active_secs,
                    tip_direction_xy=v13_tip_dir)
                cfg_cur = copy.deepcopy(cfg)
                lp_cur = copy.deepcopy(request.get("coverage_local_patch"))
                if core._stop_and_accept_enabled(cfg):
                    l0_hr = float(cfg.get("l0_mm") or 0.0)
                    donor_tip_xy = None
                    try:
                        _tx, _ty, _md = _state_tip(donor_st)
                        if _tx is not None and _ty is not None:
                            donor_tip_xy = [float(_tx), float(_ty)]
                    except Exception:
                        donor_tip_xy = None
                    donor_hash = None
                    try:
                        donor_hash = _mesh_dict_content_hash({
                            "nodes": donor_st.mesh.nodes, "quads": donor_st.mesh.quads, "tris": donor_st.mesh.tris})
                    except Exception:
                        donor_hash = None
                    lp_cur = copy.deepcopy(request.get("coverage_local_patch"))
                    cfg_cur = copy.deepcopy(cfg)
                    headroom_attempts = []
                    prev_hash = None
                    applied = False
                    exemption_applied = False
                    headroom_minimum_only = False
                    v13loc_hr = v1_3_locality_cfg(cfg_cur)
                    v13_target_mult = float(v13loc_hr.get("target_headroom_l0_mult", 3.0)) if v13en else 2.5
                    v13_min_mult = float(v13loc_hr.get("minimum_headroom_l0_mult", 2.5)) if v13en else None
                    def _audit_hr(cfgx, refx):
                        return v1_1_audit_start_headroom(
                            cfgx, refx, donor_st, l0_hr,
                            target_headroom_l0_mult=(v13_target_mult if v13en else 2.5),
                            minimum_headroom_l0_mult=(v13_min_mult if v13en else None))
                    def _refined_area_hr(cfgx, refx):
                        mmodel = build_reduced_refinement_model(donor_st, cfgx, cycle,
                                                                active_secondary_hotspots=v13_active_secs,
                                                                tip_direction_xy=v13_tip_dir)
                        msh = aic.MeshModel(
                            nodes={int(k): (float(v[0]), float(v[1])) for k, v in refx["nodes"].items()},
                            quads={int(k): [int(x) for x in v] for k, v in refx["quads"].items()},
                            tris={int(k): [int(x) for x in v] for k, v in refx["tris"].items()},
                            n_top=set(refx.get("top_nids") or ()), n_bottom=set(refx.get("bottom_nids") or ()),
                            n_pin=set(refx.get("pin_nids") or ()), elem_levels={}, parent_map={}, hanging_ties=[],
                            slit_y=sy, slit_a0=sa)
                        return v1_3_refined_area_mm2(msh, mmodel)
                    for repeat_i in range(0, 4):
                        aud = _audit_hr(cfg_cur, ref_out)
                        mh = aud.get("mesh_hash")
                        changed = bool(prev_hash is None or mh != prev_hash)
                        mesh_changed_vs_donor = bool(donor_hash is not None and mh != donor_hash)
                        headroom_attempts.append({
                            "repeat_index": int(repeat_i),
                            "mesh_hash": mh, "mesh_changed_from_previous": changed,
                            "mesh_changed_vs_donor": mesh_changed_vs_donor,
                            "elems": aud.get("elems"),
                            "insufficient": aud.get("insufficient"),
                            "insufficient_reasons": aud.get("insufficient_reasons"),
                            "headroom_ok": aud.get("headroom_ok"),
                            "headroom_reasons": aud.get("headroom_reasons"),
                            "minimum_headroom_ok": aud.get("minimum_headroom_ok"),
                            "minimum_headroom_reasons": aud.get("minimum_headroom_reasons"),
                            "target_headroom_l0_mult": aud.get("target_headroom_l0_mult"),
                            "minimum_headroom_l0_mult": aud.get("minimum_headroom_l0_mult"),
                            "tip_near_hole": aud.get("tip_near_hole"),
                            "graded_safety_safe": aud.get("graded_safety_safe"),
                            "explicit_geometry_exemption": aud.get("explicit_geometry_exemption"),
                            "hotspots": aud.get("hotspots"),
                            "sector_union_extent": v1_3_sector_union_extent(cfg_cur, l0_hr) if v13en else None,
                            "front_extent_summary": {k: (aud.get("front_extent") or {}).get(k) for k in (
                                "d50_limiting_count", "d30_limiting_count", "front_limiting_count",
                                "front_covered_count", "front_uncovered_count", "front_coverage_pct",
                                "min_d50_l0", "min_d30_l0", "sectors_audit")},
                        })
                        if aud.get("headroom_ok"):
                            applied = True
                            break
                        if (aud.get("explicit_geometry_exemption") and mesh_changed_vs_donor and repeat_i > 0):
                            exemption_applied = True
                            applied = True
                            break
                        if v13en and bool(aud.get("minimum_headroom_ok")) and repeat_i >= 3:
                            applied = True
                            headroom_minimum_only = True
                            headroom_attempts[-1]["accepted_minimum_only"] = True
                            break
                        if repeat_i >= 3:
                            break
                        # Only tolerate changed mesh on enlargement; never identical mesh loop.
                        if prev_hash is not None and mh == prev_hash and repeat_i > 0:
                            headroom_attempts[-1]["diagnostic"] = "IDENTICAL_MESH_AFTER_ENLARGEMENT"
                        prev_hash = mh
                        elems_before_hr = len(ref_out.get("quads") or {}) + len(ref_out.get("tris") or {})
                        area_before_hr = v1_3_mesh_area_mm2(ref_out) if v13en else None
                        refined_area_before_hr = _refined_area_hr(cfg_cur, ref_out) if v13en else None
                        union_before_hr = v1_3_sector_union_extent(cfg_cur, l0_hr) if v13en else None
                        head_before_l0 = v1_3_headroom_signal_l0(aud) if v13en else None
                        cfg_en, lp_en, en_rec = v1_1_enlarge_headroom_spec(
                            cfg_cur, lp_cur, aud.get("hotspots") or [],
                            repeat_index=repeat_i + 1, donor_tip_xy=donor_tip_xy,
                            front_audit=aud.get("front_extent"))
                        ref_try, info_try = build_red_green_receiver(
                            donor_st, cfg_en, cycle,
                            coverage_enlarge_level=int(request.get("coverage_enlarge_level") or 0),
                            local_patch=lp_en,
                            predictive_context=request.get("predictive_context"),
                            rebuild_base_st=base_st,
                            rebuild_base_mesh=v13_raw_base_mesh,
                            active_secondary_hotspots=v13_active_secs,
                            tip_direction_xy=v13_tip_dir)
                        aud_after = _audit_hr(cfg_en, ref_try)
                        head_after_l0 = v1_3_headroom_signal_l0(aud_after) if v13en else None
                        internal_rebuild = None
                        if (v13en and head_before_l0 is not None
                                and (head_after_l0 is None or head_after_l0 < head_before_l0 - 1e-9
                                     or abs(head_after_l0 - head_before_l0) <= 1e-9)):
                            cfg_w, widen_aud = v1_3_widen_sectors_for_monotonic(cfg_en, aud_after, l0_hr)
                            ref_w, info_w = build_red_green_receiver(
                                donor_st, cfg_w, cycle,
                                coverage_enlarge_level=int(request.get("coverage_enlarge_level") or 0),
                                local_patch=lp_en,
                                predictive_context=request.get("predictive_context"),
                                rebuild_base_st=base_st,
                                rebuild_base_mesh=v13_raw_base_mesh,
                                active_secondary_hotspots=v13_active_secs,
                                tip_direction_xy=v13_tip_dir)
                            aud_w = _audit_hr(cfg_w, ref_w)
                            head_w_l0 = v1_3_headroom_signal_l0(aud_w)
                            internal_rebuild = {
                                "schema": "V1_3_INTERNAL_REJECTED_MESH_MONOTONIC_REBUILD_V1",
                                "rejected_mesh_hash": _mesh_dict_content_hash(ref_try),
                                "rejected_headroom_after_l0": head_after_l0,
                                "headroom_before_l0": head_before_l0,
                                "reject_reason": ("HEADROOM_DECREASE" if (head_after_l0 is not None and head_after_l0 < head_before_l0 - 1e-9)
                                                  else "HEADROOM_IDENTICAL_NO_PROGRESS"),
                                "previous_sector_union_retained": True,
                                "lateral_widening_audit": widen_aud,
                                "rebuilt_mesh_hash": _mesh_dict_content_hash(ref_w),
                                "rebuilt_headroom_after_l0": head_w_l0,
                                "rebuilt_elems": len(ref_w.get("quads") or {}) + len(ref_w.get("tris") or {}),
                            }
                            cfg_en, ref_try, info_try, aud_after, head_after_l0 = cfg_w, ref_w, info_w, aud_w, head_w_l0
                        new_hash = _mesh_dict_content_hash(ref_try)
                        en_rec["mesh_hash_before"] = mh
                        en_rec["mesh_hash_after"] = new_hash
                        en_rec["mesh_hash_changed"] = bool(new_hash != mh)
                        if internal_rebuild is not None:
                            en_rec["internal_rebuild_widening"] = internal_rebuild
                        if v13en:
                            elems_after_hr = len(ref_try.get("quads") or {}) + len(ref_try.get("tris") or {})
                            area_after_hr = v1_3_mesh_area_mm2(ref_try)
                            refined_area_after_hr = _refined_area_hr(cfg_en, ref_try)
                            union_after_hr = v1_3_sector_union_extent(cfg_en, l0_hr)
                            area_changed = bool(refined_area_after_hr > float(refined_area_before_hr or 0.0) + 1e-12)
                            union_extent_increased = bool(union_before_hr is not None
                                                          and union_after_hr["union_box_area_mm2"] > union_before_hr["union_box_area_mm2"] + 1e-12
                                                          and union_after_hr["sector_count"] >= union_before_hr["sector_count"])
                            head_nondecreasing = bool(head_before_l0 is None or head_after_l0 is None
                                                      or head_after_l0 >= float(head_before_l0) - 1e-9)
                            head_changed = bool(head_before_l0 is not None and head_after_l0 is not None
                                                and abs(head_after_l0 - float(head_before_l0)) > 1e-9)
                            en_rec.update({
                                "elems_before": int(elems_before_hr), "elems_after": int(elems_after_hr),
                                "elems_increased": bool(elems_after_hr > elems_before_hr),
                                "mesh_area_before_mm2": round(float(area_before_hr), 6),
                                "mesh_area_after_mm2": round(float(area_after_hr), 6),
                                "mesh_area_increased": bool(area_after_hr > area_before_hr + 1e-12),
                                "refined_area_before_mm2": round(float(refined_area_before_hr or 0.0), 8),
                                "refined_area_after_mm2": round(float(refined_area_after_hr), 8),
                                "refined_area_increased": area_changed,
                                "headroom_before_l0": head_before_l0,
                                "headroom_after_l0": head_after_l0,
                                "headroom_increased": head_changed,
                                "headroom_nondecreasing": head_nondecreasing,
                                "headroom_changed": head_changed,
                                "sector_count": len(en_rec.get("headroom_sectors") or []),
                                "sector_union_before": union_before_hr,
                                "sector_union_after": union_after_hr,
                                "refined_extent_increased": union_extent_increased,
                                "front_extent_after": {k: (aud_after.get("front_extent") or {}).get(k) for k in (
                                    "front_coverage_pct", "front_covered_count", "front_uncovered_count",
                                    "d50_limiting_count", "d30_limiting_count", "min_d50_l0", "min_d30_l0",
                                    "sectors_audit")},
                            })
                            progress_ok = bool((new_hash != mh) and area_changed and union_extent_increased
                                               and head_nondecreasing and head_changed)
                            en_rec["all_progress_hash_refined_area_extent_headroom"] = progress_ok
                            if not progress_ok:
                                headroom_attempts[-1]["diagnostic"] = "V1_3_HEADROOM_ENLARGEMENT_NO_PROGRESS"
                                try:
                                    _write_lf(adir / "v1_1_start_headroom_failure.json",
                                              json.dumps(_json_safe({"schema": "V1_1_START_HEADROOM_FAILURE_V1",
                                                                      "attempt_id": attempt_id, "cycle": cycle,
                                                                      "attempts": headroom_attempts,
                                                                      "failure": "V1_3_HEADROOM_ENLARGEMENT_NO_PROGRESS",
                                                                      "receiver_remedy": v1_3_guard_remedy_map(["V1_3_HEADROOM_ENLARGEMENT_NO_PROGRESS"])}), indent=2) + "\n")
                                except Exception:
                                    pass
                                raise RuntimeError(
                                    "V1_3_HEADROOM_ENLARGEMENT_NO_PROGRESS: every repeat must change mesh hash, refined area, "
                                    "refined sector extent and monotonic non-decreasing headroom; "
                                    f"hash={new_hash != mh} area={area_changed} extent={union_extent_increased} "
                                    f"headroom_nondecreasing={head_nondecreasing} headroom_changed={head_changed} rec={en_rec}")
                        headroom_attempts[-1]["enlargement"] = en_rec
                        if new_hash == mh:
                            # identical rebuild is prohibited; preserve record and fail exact diagnostic
                            headroom_attempts[-1]["diagnostic"] = "ENLARGEMENT_DID_NOT_CHANGE_MESH_HASH"
                            ref_info["v1_1_start_headroom_audit"] = {
                                "schema": "V1_1_START_HEADROOM_APPROVED_V1", "applied": False,
                                "exemption_applied": False, "attempts": headroom_attempts,
                            }
                            raise RuntimeError(
                                "V1_1_START_HEADROOM_UNSATISFIED: enlargement produced identical mesh hash; "
                                f"attempts={headroom_attempts}")
                        cfg_cur, lp_cur = cfg_en, lp_en
                        ref_out, ref_info = ref_try, info_try
                    if not applied:
                        ref_info["v1_1_start_headroom_audit"] = {
                            "schema": "V1_1_START_HEADROOM_APPROVED_V1", "applied": False,
                            "exemption_applied": False, "attempts": headroom_attempts,
                        }
                        try:
                            _reasons = []
                            for att in headroom_attempts:
                                _reasons.extend(list(att.get("insufficient_reasons") or []))
                                _reasons.extend(list(att.get("minimum_headroom_reasons") or []))
                            _write_lf(adir / "v1_1_start_headroom_failure.json",
                                      json.dumps(_json_safe({"schema": "V1_1_START_HEADROOM_FAILURE_V1",
                                                              "attempt_id": attempt_id, "cycle": cycle,
                                                              "attempts": headroom_attempts,
                                                              "rejection_reasons": _reasons,
                                                              "receiver_remedy": v1_3_guard_remedy_map(_reasons)}), indent=2) + "\n")
                        except Exception:
                            pass
                        raise RuntimeError(
                            "V1_1_START_HEADROOM_UNSATISFIED: V1.3 requires start headroom >3.0*l0 where geometry permits "
                            "and minimum >2.5*l0; non-V1.3 >2.5*l0 or explicit "
                            f"geometry exemption after bounded enlargement attempts={headroom_attempts}; "
                            f"receiver_remedy={v1_3_guard_remedy_map(['V1_1_START_HEADROOM_UNSATISFIED'])}")
                    ref_info["v1_1_start_headroom_audit"] = {
                        "schema": "V1_1_START_HEADROOM_APPROVED_V1",
                        "applied": True, "exemption_applied": bool(exemption_applied),
                        "minimum_only_accepted": bool(headroom_minimum_only),
                        "preferred_target_l0_mult": float(v13_target_mult if v13en else 2.5),
                        "minimum_headroom_l0_mult": (float(v13_min_mult) if v13en and v13_min_mult is not None else 2.5),
                        "monotonic_nondecreasing_required": bool(v13en),
                        "attempts": headroom_attempts,
                    }
        else:
            raise ValueError(f"Unknown refinement strategy {strategy!r}")

        if v13en:
            v13_growth = dict(request.get("v1_3_growth_evidence") or {})
            hr_aud = (ref_info.get("v1_1_start_headroom_audit") or {})
            hr_attempts = list(hr_aud.get("attempts") or [])
            v13_growth["headroom_enlargement_repeat"] = max(0, len(hr_attempts) - 1) if len(hr_attempts) > 1 else 0
            loc_model = build_reduced_refinement_model(
                donor_st, cfg_cur, cycle,
                active_secondary_hotspots=v13_active_secs, tip_direction_xy=v13_tip_dir)
            loc_mesh = aic.MeshModel(
                nodes={int(k): (float(v[0]), float(v[1])) for k, v in ref_out["nodes"].items()},
                quads={int(k): [int(x) for x in v] for k, v in ref_out["quads"].items()},
                tris={int(k): [int(x) for x in v] for k, v in ref_out["tris"].items()},
                n_top=set(ref_out.get("top_nids") or ()), n_bottom=set(ref_out.get("bottom_nids") or ()),
                n_pin=set(ref_out.get("pin_nids") or ()), elem_levels={}, parent_map={}, hanging_ties=[],
                slit_y=sy, slit_a0=sa)
            allowed_uf = int(v13loc.get("allowed_unexplained_fine_elements", 0) or 0)
            loc_audit = v1_3_locality_audit(
                loc_mesh, loc_model, cfg_cur,
                previous_total_elems=v13_growth.get("previous_total_elems"),
                growth_evidence=v13_growth, allowed_unexplained_fine=allowed_uf,
                base_mesh=v13_raw_base_mesh)
            ref_info["v1_3_locality_audit"] = loc_audit
            try:
                _write_lf(adir / "v1_3_locality_audit.json", json.dumps(_json_safe(loc_audit), indent=2) + "\n")
            except Exception:
                pass
            if bool(v13loc.get("fail_on_locality_audit", True)) and not loc_audit.get("locality_ok"):
                raise RuntimeError(
                    "V1_3_LOCALITY_AUDIT_FAILED: " + ",".join(loc_audit.get("failure_reasons") or [])
                    + f"; unexplained_fine={loc_audit.get('unexplained_fine_elements_count')}"
                    + f"; growth={loc_audit.get('element_growth')}; reason={loc_audit.get('element_growth_reason')}")

        circles = hsm.detect_circular_hole_boundaries(
            ref_out["nodes"], ref_out["quads"], ref_out["tris"], plate_bounds=pb, slit_y=sy, slit_a0=sa)
        slit_t = float(geom.get("slit_thickness_mm", 0.0))
        conf = cgr.verify_mesh_strictly_conforming(
            ref_out["nodes"], ref_out["quads"], ref_out["tris"],
            plate_bounds=pb, slit_y=sy, slit_a0=sa, slit_thickness=slit_t, circles=circles)
        if not conf.get("conforming_q4_t3") or int(conf.get("hanging_ties", -1)) != 0:
            raise RuntimeError(f"Receiver mesh failed strict conformity: {conf}")
        tol = float(geom.get("hole_radius_check_tol_mm", 1.5e-5))
        hole_checks = []
        for c in circles:
            min_r = min(math.hypot(xy[0] - c["cx"], xy[1] - c["cy"]) for xy in ref_out["nodes"].values())
            hole_checks.append({
                "cx": float(c["cx"]), "cy": float(c["cy"]), "r": float(c["r"]),
                "min_node_radius_mm": float(min_r), "untouched": bool(min_r >= c["r"] - tol),
            })
        exp_h = int(geom.get("expected_holes", 0))
        if exp_h > 0:
            if len(circles) != exp_h or not all(h["untouched"] for h in hole_checks):
                raise RuntimeError(
                    f"Receiver hole check failed: detected={len(circles)} expected={exp_h} "
                    f"untouched={[h['untouched'] for h in hole_checks]}")
        ref_out["conformity"] = conf
        ref_out["hole_checks"] = hole_checks

        tr_state, tr_mech = cgr.transfer_donor_state_to_conforming_mesh(
            donor_st, ref_out, slit_y=sy, slit_a0=sa, l0_mm=float(cfg["l0_mm"]),
            max_preserving=False)
        tr_state.remesh_cycle = cycle
        tr_state.u_ext_mm = float(donor_st.u_ext_mm)
        if len(tr_state.mesh.hanging_ties) != 0:
            raise RuntimeError("Receiver transfer produced hanging ties (must be 0)")
        if v2en and isinstance(ref_info.get("reduced_refinement"), dict) and ref_info["reduced_refinement"].get("rebuild_from_base_step0"):
            h_allowed_v2 = float(cfg.get("donor_h_guard", {}).get("max_h_over_l0", 0.5)) * float(cfg["l0_mm"])
            strict_v2 = audit_core_node_incident_h(
                tr_state.mesh, tr_state.d_node, h_allowed_v2,
                damage_threshold=float((cfg.get("coverage_guard") or {}).get("damage_threshold", 0.30)),
                plate_bounds=pb)
            ref_info["reduced_refinement"]["core_incident_h_audit"] = strict_v2
            if isinstance(ref_info.get("local_patch"), dict):
                ref_info["local_patch"]["core_incident_h_audit"] = strict_v2
                ref_info["local_patch"]["core_incident_h_ok"] = bool(strict_v2.get("passed"))
            if not strict_v2.get("passed"):
                raise RuntimeError(
                    "CORE_INCIDENT_H_GUARD_UNSATISFIED_V2: every incident element at transferred d>=0.30 nodes "
                    f"must have h<={h_allowed_v2}; coarse_incident_nodes={strict_v2.get('coarse_incident_nodes')}, "
                    f"coarse_incident_elems={strict_v2.get('coarse_incident_elems')}, "
                    f"max_incident_h={strict_v2.get('max_incident_h_mm')}, violations={strict_v2.get('violations')[:6]}")

        # BC-collar: clamp damage to zero on configured BC collar nodes (phase DOF3 fixed in deck).
        collar_nodes = bc_collar_nodes(tr_state.mesh, cfg)
        collar_clamped: List[int] = []
        if collar_nodes:
            for n in collar_nodes:
                if float(tr_state.d_node.get(n, 0.0)) > 0.0:
                    collar_clamped.append(int(n))
                tr_state.d_node[n] = 0.0
                # Keep the obstacle lower bound consistent with the clamped damage;
                # otherwise the UEL reports d_lb_violation at the first increment.
                if n in tr_state.d_lb:
                    tr_state.d_lb[n] = 0.0
                else:
                    tr_state.d_lb[n] = 0.0
            for eid, conn in list(tr_state.mesh.quads.items()):
                tr_state.d_elem[eid] = sum(tr_state.d_node[n] for n in conn) / 4.0
            for eid, conn in list(tr_state.mesh.tris.items()):
                tr_state.d_elem[eid] = sum(tr_state.d_node[n] for n in conn) / 3.0

        # Saturated damage nodes (transferred d or d_lb at the upper bound 1.0) have a
        # collapsed admissible interval [1,1]: pin them as Dirichlet phase DOF3=1 in the deck
        # so the semismooth obstacle penalty does not oscillate across its tangent kink at
        # the bounds.  Their obstacle bounds stay [1.0, 1.0].
        damage_pin_cfg = (cfg.get("cycle") or {}).get("damage_pin") or {}
        damage_pin_tol = float(damage_pin_cfg.get("saturated_tol", cgr.D_SATURATED_TOL))
        pinned_damage_nodes = cgr.saturated_damage_nodes(
            tr_state.d_node, tr_state.d_lb, exclude=collar_nodes, tol=damage_pin_tol)
        if pinned_damage_nodes:
            pinned_set = set(pinned_damage_nodes)
            for n in pinned_damage_nodes:
                tr_state.d_node[n] = 1.0
                tr_state.d_lb[n] = 1.0
            for eid, conn in list(tr_state.mesh.quads.items()):
                if any(n in pinned_set for n in conn):
                    tr_state.d_elem[eid] = sum(tr_state.d_node[n] for n in conn) / 4.0
            for eid, conn in list(tr_state.mesh.tris.items()):
                if any(n in pinned_set for n in conn):
                    tr_state.d_elem[eid] = sum(tr_state.d_node[n] for n in conn) / 3.0
        for _n, _v in list(tr_state.d_lb.items()):
            if float(_v) > 1.0 + 1e-12:
                raise RuntimeError(f"Transferred obstacle d_lb exceeds upper bound at node {_n}: {_v}")
        d_lb_floor_raised = 0
        for _n, _d in list(tr_state.d_node.items()):
            _dv = max(0.0, min(1.0, float(_d)))
            _lb = float(tr_state.d_lb.get(_n, 0.0))
            _new_lb = max(_lb, _dv)
            if _new_lb > _lb + 1e-15:
                d_lb_floor_raised += 1
            tr_state.d_lb[_n] = min(1.0, _new_lb)

        u2_hold = float(donor_st.u_ext_mm)
        accepted_donor_u2 = donor_summary.get("u2_mm")
        u2_hold_tol = float((cfg.get("cycle") or {}).get("u2_hold_compare_tol_mm", 1.0e-8))
        if accepted_donor_u2 is not None and u2_hold_not_below_accepted(
                u2_hold, float(accepted_donor_u2), tol_mm=u2_hold_tol) is False:
            raise RuntimeError(
                f"ROLLBACK_U2_HOLD_BELOW_ACCEPTED_DONOR: hold={u2_hold} "
                f"accepted_donor={float(accepted_donor_u2)} tol={u2_hold_tol}")
        u2_target = u2_hold + float(request["advance_mm"])
        if not (u2_target > u2_hold):
            raise ValueError(f"target u2 {u2_target} must exceed hold u2 {u2_hold}")
        n_incs = int(request.get("step2_num_increments") or cfg["cycle"]["step2_num_increments"])
        cfg_deck = cfg
        cycle_eff = cfg["cycle"]
        req_max_inc = request.get("step2_max_u2_increment_mm")
        if request.get("step2_settle_frac") is not None or req_max_inc is not None:
            cycle_eff = dict(cfg["cycle"])
            if request.get("step2_settle_frac") is not None:
                cycle_eff["step2_settle_frac"] = float(request["step2_settle_frac"])
            if req_max_inc is not None:
                cycle_eff["step2_max_u2_increment_mm"] = float(req_max_inc)
            cfg_deck = dict(cfg)
            cfg_deck["cycle"] = cycle_eff
        job = f"{str(cfg['solver'].get('job_prefix', 'AUTO'))}_{attempt_id.upper()}"
        deck_name = f"{job}.inp"
        deck_meta = write_cycle_deck(
            adir, cfg_deck, tr_state, job_base=job, deck_name=deck_name,
            u2_hold=u2_hold, u2_target=u2_target, step2_num_increments=n_incs,
            step1_line_search=bool(cfg["cycle"].get("step1_line_search", False)),
            step2_line_search=bool(cfg["cycle"].get("step2_line_search", False)),
            step2_extrapolation=str(cfg["cycle"].get("step2_extrapolation", "NO")),
            bc_collar_nodes=collar_nodes,
            damage_pinned_nodes=pinned_damage_nodes,
            step1_time_inc_controls=(cfg.get("cycle") or {}).get("step1_time_inc_controls"),
        )
        uel_dst = copy_and_verify_uel(adir, self._resolve_repo(cfg["coarse_donor"]["uel_rel"]))
        contracts = write_contract_files(
            adir, cfg, tr_state.mesh.nodes, tr_state.mesh.quads, tr_state.mesh.tris,
            dict(tr_state.d_lb), job, attempt_id, deck_meta["deck_sha256_upper"],
            str(cfg["coarse_donor"]["campaign_id"]),
            d_ub={n: 1.0 for n in tr_state.mesh.nodes},
        )
        posm_lifted = int(tr_mech.get("energy_and_consistency_accounting", {}).get("num_gps_activated_by_posm", 0))
        prep_meta = {
            "schema": "AUTONOMOUS_DRIVER_PREPARE_META_V1",
            "attempt_id": attempt_id, "cycle": cycle,
            "attempt_index": request.get("attempt_index"),
            "halving_level": request.get("halving_level"),
            "donor_attempt_id": donor_summary.get("attempt_id"),
            "donor_rollback_halving": 0,
            "rollback_monotonic_donor_end_hold": True,
            "donor_cutoff_step": int(donor_meta["causal_prefix_step"]),
            "donor_cutoff_inc": int(donor_meta["causal_prefix_inc"]),
            "base_donor_attempt_id": base_summary.get("attempt_id"),
            "job": job, "deck_name": deck_name,
            "u2_hold_mm": u2_hold, "u2_target_mm": u2_target,
            "advance_mm": float(request["advance_mm"]),
            "stepping_decision": request.get("stepping_decision"),
            "coverage_enlarge_level": int(request.get("coverage_enlarge_level") or 0),
            "refinement": _json_safe(ref_info),
            "conformity": _json_safe(conf),
            "hole_checks": _json_safe(hole_checks),
            "receiver": {
                "elems": len(tr_state.mesh.quads) + len(tr_state.mesh.tris),
                "q4": len(tr_state.mesh.quads), "t3": len(tr_state.mesh.tris),
                "n_nodes": len(tr_state.mesh.nodes), "hanging_ties": 0,
            },
            "posm_lifted_gps": posm_lifted,
            "deck_stats": _json_safe(deck_meta["deck_stats"]),
            "deck_sha256_lower": deck_meta["deck_sha256_lower"],
            "contract": _json_safe(contracts),
            "uel_sha256": core.EXP_V5_R2_UEL_SHA256,
            "frozen_uel_sha256_untouched": core.FROZEN_UEL_SHA256,
            "flank_aware_transfer": {
                "enabled": True,
                "slit_y": sy, "slit_a0": sa,
                "mechanism": "pilot._interpolate_nodal_state_nonmatching on-slit side_override",
            },
            "damage_pin": {
                "enabled": bool(pinned_damage_nodes),
                "node_count": len(pinned_damage_nodes),
                "phase_dof": 3,
                "value": 1.0,
                "saturated_tol": damage_pin_tol,
                "rule": "transferred d or d_lb >= 1-tol pinned as Dirichlet DOF3=1",
            },
            "transfer_max_preserving": bool(tr_mech.get("transfer_max_preserving", False)),
            "transfer_d_policy": "plain_donor_interpolation",
            "h_transfer_policy": str(
                (tr_mech.get("transfer_diagnostics") or {}).get("h_transfer_policy", "donor_local_interpolation_cap")
            ),
            "late_stage_active": bool(request.get("late_stage_active", False)),
            "step2_num_increments": int(deck_meta["deck_stats"].get("step2_num_increments", n_incs)),
            "step2_subdivision": _json_safe(deck_meta["deck_stats"].get("step2_subdivision")),
            "step2_settle_frac": float(cycle_eff.get("step2_settle_frac", 0.0) or 0.0),
            "d_lb_floor": {
                "enabled": True,
                "raised_nodes": int(d_lb_floor_raised),
                "rule": "d_lb := max(transferred d_lb, transferred d)",
            },
            "distorted_repair": _json_safe(ref_out.get("distorted_repair")),
            "bc_collar": {
                "enabled": bool(collar_nodes),
                "node_count": len(collar_nodes),
                "clamped_nonzero_d_nodes": len(collar_clamped),
                "radius_mm": float(((geom.get("bc_collar") or {}).get("radius_mm", 0.0))),
                "include_nodesets": list(((geom.get("bc_collar") or {}).get("include_nodesets") or [])),
                "phase_dof": 3,
            },
            "upgrade": {
                "schema": cfg.get("upgrade_schema"),
                "features": (list(core.UPGRADE_FEATURES)
                             if cfg.get("upgrade_schema") == core.DRIVER_UPGRADE_SCHEMA else []),
                "path_ahead_guard": _json_safe(ref_info.get("path_ahead_guard")),
                "donor_h_guard": _json_safe(ref_info.get("donor_h_guard")),
                "step2_ramp": deck_meta["deck_stats"].get("step2_ramp"),
                "rollback_policy": str(((cfg.get("cycle") or {}).get("rollback") or {}).get(
                    "policy", "half_advance")),
                "rollback_monotonic_donor_end_hold": True,
                "iteration_cap": (cfg.get("cycle") or {}).get("iteration_cap"),
                "refinement_ratio": ref_cfg.get("ratio"),
                "zz_proxy": _json_safe(ref_info.get("zz_proxy")),
                "uel_sha256": core.EXP_V5_R2_UEL_SHA256,
                "conforming_q4_t3": bool(conf.get("conforming_q4_t3")),
                "hanging_ties": int(conf.get("hanging_ties", 0)),
                "max_d_cutoff_threshold": ((cfg.get("coarse_donor") or {}).get(
                    "causal_cutoff") or {}).get("threshold"),
            },
        }
        _write_lf(adir / "prepare_meta.json", json.dumps(prep_meta, indent=2, sort_keys=True) + "\n")
        try:
            tip_x, tip_y, _md = _state_tip(tr_state)
            donor_rf2 = effective_donor_summary.get("rf2_kN")
            write_mesh_damage_snapshot(
                adir, attempt_id=attempt_id, cycle=cycle,
                attempt_index=int(request.get("attempt_index") or 1),
                phase="pre_solve", case_id=str(cfg["case_id"]), status="PREPARED",
                label=job, u2_mm=u2_hold,
                rf2_kN=float(donor_rf2) if donor_rf2 is not None else None,
                mesh=tr_state.mesh, d_node=tr_state.d_node, d_elem=tr_state.d_elem,
                tip_xy_mm=(tip_x, tip_y), accepted=None)
        except Exception:  # noqa: BLE001
            pass
        return {
            "attempt_id": attempt_id, "attempt_dir": adir, "attempt_dir_rel": adir.relative_to(run_dir).as_posix(),
            "job": job, "deck_name": deck_name, "uel_name": uel_dst.name,
            "u2_hold_mm": u2_hold, "u2_target_mm": u2_target,
            "effective_donor_state": effective_donor_summary,
            "donor_cutoff_step": int(donor_meta["causal_prefix_step"]),
            "donor_cutoff_inc": int(donor_meta["causal_prefix_inc"]),
            "tr_state": tr_state, "ref_out": ref_out, "prep_meta": prep_meta,
            "deck_meta": deck_meta, "contracts": contracts,
        }

    # -- cycle attempt (prepare + solver + extraction + measurement)
    def run_cycle_attempt(self, cfg: Dict[str, Any], run_dir: Path, request: Dict[str, Any]) -> Dict[str, Any]:
        run_dir = Path(run_dir)
        attempt_id = str(request["attempt_id"])
        t_prep0 = time.monotonic()
        try:
            prep = self.prepare_cycle_attempt(cfg, run_dir, request)
        except Exception as exc:  # noqa: BLE001
            prep_wall = round(time.monotonic() - t_prep0, 6)
            reason = f"PREPROCESSING_FAILED:{type(exc).__name__}:{exc}"
            metrics = {
                "solver_status": "SOLVER_FAILED", "failure_phase": "PREPROCESSING",
                "failure_reason": reason, "exit_status": 1,
                "sta_completed_successfully": False, "label": attempt_id,
                "missing_outputs": True, "elems": None,
                "preprocessing_wall_sec": prep_wall, "postprocess_wall_sec": 0.0,
            }
            return {"attempt_id": attempt_id, "solver_status": "SOLVER_FAILED",
                    "metrics": metrics, "state": None, "solver_wall_sec": 0.0,
                    "preprocessing_wall_sec": prep_wall, "postprocess_wall_sec": 0.0,
                    "attempt_dir_rel": (run_dir / "attempts" / attempt_id).relative_to(run_dir).as_posix()
                    if (run_dir / "attempts" / attempt_id).exists() else None}
        prep_wall = round(time.monotonic() - t_prep0, 6)
        adir = prep["attempt_dir"]
        job = prep["job"]; deck_name = prep["deck_name"]; uel_name = prep["uel_name"]
        recv_elems = int(((prep.get("prep_meta") or {}).get("receiver") or {}).get("elems") or 0)
        timeout = float(cfg["solver"].get("per_attempt_timeout_sec") or 0.0)
        solver = self.runner(adir, job, deck_name, uel_name, cfg, timeout)
        t_post0 = time.monotonic()
        solver_wall = float(solver.get("wall_sec", 0.0))
        sta_ok = self._sta_completed(adir, job)
        sta_stats = parse_sta_msg_cost_stats(adir, job)
        attempt_dir_rel = prep["attempt_dir_rel"]

        if solver.get("early_aborted"):
            ev = solver.get("early_aborted") or {}
            obs = ev.get("observation") or {}
            wall_ea = float(solver.get("wall_sec", 0.0))
            donor = prep.get("effective_donor_state") or {}
            ea_cfg_ea = core._predictive_cfg(cfg).get("early_abort") or core._predictive_v3_cfg(cfg).get("early_abort") or {}
            ea_thr = float(ea_cfg_ea.get("damage_threshold", 0.30))
            n_out = int(obs.get("damage_outside_refined_new_nodes") or obs.get("damage_outside_refined_nodes") or 0)
            maxd = obs.get("damage_outside_refined_new_max_d", obs.get("damage_outside_refined_max_d"))
            if n_out <= 0:
                n_out = 1
                maxd = float(maxd) if maxd is not None else ea_thr
            n_coarse_ea = int(obs.get("n_coarse_elems") or (1 if obs.get("coarse_h_incident_elems") else 0))
            cov_ea = {
                "enabled": True, "early_abort": True,
                "early_abort_reasons": list(ev.get("reasons") or []),
                "damage_outside_refined_new_nodes": n_out,
                "damage_outside_refined_new_max_d": float(maxd),
                "damage_outside_refined_new_node_ids": list(obs.get("damage_outside_refined_new_node_ids") or []),
                "damage_outside_refined_new_node_xy_mm": list(obs.get("damage_outside_refined_new_node_xy_mm") or []),
                "coarse_h_incident_node_xy_mm": list(obs.get("coarse_h_incident_node_xy_mm") or obs.get("damage_outside_refined_new_node_xy_mm") or []),
                "tip_ahead_4l0_coarse_elems": int(obs.get("tip_ahead_4l0_coarse_elems") or 0),
                "tip_ahead_4l0_coarse_max_h_mm": float(obs.get("tip_ahead_4l0_coarse_max_h_mm") or 0.0),
                "n_coarse_elems": n_coarse_ea,
                "tip_to_coarse_refined_boundary_mm": float(obs.get("tip_to_coarse_refined_boundary_mm") or 0.0),
            }
            d_u2 = donor.get("u2_mm")
            d_rf2 = donor.get("rf2_kN")
            metrics_ea = {
                "solver_status": "SOLVED", "exit_status": 0,
                "sta_completed_successfully": True, "early_abort": True,
                "early_abort_reasons": list(ev.get("reasons") or []),
                "early_abort_remedy": ev.get("remedy"),
                "label": job, "pbs_walltime": _hms_string(wall_ea),
                "missing_outputs": False, "elems": recv_elems if recv_elems > 0 else None,
                "u2_start_mm": d_u2, "u2_end_mm": d_u2,
                "target_u2_mm": float(prep["u2_target_mm"]),
                "rf2_hold_end_jump_pct": 0.0, "rf2_hold_end_kN": d_rf2,
                "rf2_end_kN": d_rf2,
                "d_healing_count": 0, "h_healing_count": 0,
                "holes_detected": int(cfg["geometry"].get("expected_holes", 0)),
                "holes_untouched": True, "coverage_guard": cov_ea,
                "preprocessing_wall_sec": prep_wall, "postprocess_wall_sec": 0.0,
                "total_increments": sta_stats.get("total_increments"),
                "total_iterations": sta_stats.get("total_iterations"),
                "total_cutbacks": sta_stats.get("total_cutbacks"),
            }
            return {"attempt_id": attempt_id, "solver_status": "SOLVED",
                    "metrics": metrics_ea, "state": None, "solver_wall_sec": wall_ea,
                    "early_aborted": True,
                    "preprocessing_wall_sec": prep_wall, "postprocess_wall_sec": 0.0,
                    "attempt_dir_rel": attempt_dir_rel}

        def _fail(reason: str, failure_phase: str) -> Dict[str, Any]:
            post_wall = round(time.monotonic() - t_post0, 6)
            status = "SOLVER_FAILED" if failure_phase == "SOLVER" else "POSTPROCESS_FAILED"
            metrics = {
                "solver_status": status, "failure_phase": failure_phase, "failure_reason": reason,
                "exit_status": int(solver.get("returncode", -1)),
                "sta_completed_successfully": bool(sta_ok),
                "label": job, "pbs_walltime": _hms_string(solver_wall),
                "missing_outputs": True,
                "elems": recv_elems if recv_elems > 0 else None,
                "preprocessing_wall_sec": prep_wall,
                "postprocess_wall_sec": post_wall,
                "total_increments": sta_stats.get("total_increments"),
                "total_iterations": sta_stats.get("total_iterations"),
                "total_cutbacks": sta_stats.get("total_cutbacks"),
            }
            return {"attempt_id": attempt_id, "solver_status": status,
                    "metrics": metrics, "state": None, "solver_wall_sec": solver_wall,
                    "preprocessing_wall_sec": prep_wall, "postprocess_wall_sec": post_wall,
                    "attempt_dir_rel": attempt_dir_rel}

        sa_triggered = bool(solver.get("stop_and_accept_triggered", False))
        sa_eval = solver.get("stop_and_accept_eval") or {}
        mon_sec = float(solver.get("monitoring_overhead_sec") or sa_eval.get("monitoring_overhead_sec") or 0.0)
        if not sa_triggered and (int(solver.get("returncode", -1)) != 0 or solver.get("timed_out") or not sta_ok):
            reason = "TIMED_OUT" if solver.get("timed_out") else (
                "NONZERO_EXIT" if int(solver.get("returncode", -1)) != 0 else "STA_NOT_COMPLETED")
            return _fail(reason, "SOLVER")
        try:
            self.extractor(adir, job, cfg)
        except Exception as exc:  # noqa: BLE001
            return _fail(f"ODB_EXTRACTION_FAILED:{exc}", "ODB_EXTRACTION")
        try:
            metrics = measure_attempt(
                adir, job, adir / deck_name, cfg, prep["effective_donor_state"],
                stop_frame_mode=sa_triggered,
            )
        except Exception as exc:  # noqa: BLE001
            return _fail(f"MEASUREMENT_FAILED:{exc}", "MEASUREMENT")
        if metrics.get("missing_outputs"):
            if sa_triggered and metrics.get("failure_reason") in (
                "NO_COMPLETE_STEP2_STOP_FRAME",
                "INCOMPLETE_TWO_STEP_OUTPUT",
            ):
                # Immediate trigger before any Step-2 equilibrium frame completed:
                # reject via graded safety with exact stop/front coords so rollback patches!
                donor = prep.get("effective_donor_state") or {}
                d_u2 = donor.get("u2_mm"); d_rf2 = donor.get("rf2_kN")
                viol_xy = list(sa_eval.get("outside_xy_mm") or sa_eval.get("front_xy_mm") or [])
                cov_imm = {
                    "enabled": True, "graded_safety_enabled": True, "immediate_trigger_no_step2_frame": True,
                    "d50_in_coarse_gt_half_count": max(1, int((sa_eval.get("observation") or {}).get("d50_in_coarse_gt_half_count") or 0)),
                    "d50_in_coarse_gt_half_max_d": float((sa_eval.get("observation") or {}).get("d50_in_coarse_gt_half_max_d") or 0.50),
                    "d50_in_coarse_gt_half_xy_mm": viol_xy,
                    "damage_outside_refined_new_nodes": len(viol_xy) or 1,
                    "damage_outside_refined_new_node_xy_mm": viol_xy,
                }
                post_wall = round(time.monotonic() - t_post0, 6)
                return {
                    "attempt_id": attempt_id, "solver_status": "SOLVED",
                    "metrics": {
                        "solver_status": "SOLVED", "exit_status": 0,
                        "sta_completed_successfully": True, "label": job,
                        "pbs_walltime": _hms_string(solver_wall), "missing_outputs": False,
                        "elems": recv_elems if recv_elems > 0 else None,
                        "u2_start_mm": d_u2, "u2_end_mm": d_u2,
                        "target_u2_mm": float(prep["u2_target_mm"]),
                        "rf2_hold_end_jump_pct": 0.0, "rf2_hold_end_kN": d_rf2, "rf2_end_kN": d_rf2,
                        "d_healing_count": 0, "h_healing_count": 0,
                        "holes_detected": int(cfg["geometry"].get("expected_holes", 0)),
                        "holes_untouched": True, "coverage_guard": cov_imm,
                        "stop_and_accept_triggered": True,
                        "stop_and_accept_reasons": list(sa_eval.get("reasons") or []),
                        "monitoring_overhead_sec": mon_sec,
                        "preprocessing_wall_sec": prep_wall, "postprocess_wall_sec": post_wall,
                        "total_increments": sta_stats.get("total_increments"),
                        "total_iterations": sta_stats.get("total_iterations"),
                        "total_cutbacks": sta_stats.get("total_cutbacks"),
                    },
                    "state": None, "solver_wall_sec": solver_wall,
                    "stop_and_accept_triggered": True, "stop_and_accept_eval": sa_eval,
                    "monitoring_overhead_sec": mon_sec,
                    "preprocessing_wall_sec": prep_wall, "postprocess_wall_sec": post_wall,
                    "attempt_dir_rel": attempt_dir_rel,
                }
            return _fail(str(metrics.get("failure_reason", "INCOMPLETE_OUTPUT")), "MEASUREMENT")
        metrics["u2_target_mm"] = float(prep["u2_target_mm"])
        metrics["cutoff_step"] = int(prep["donor_cutoff_step"])
        metrics["cutoff_inc"] = int(prep["donor_cutoff_inc"])
        metrics["monitoring_overhead_sec"] = mon_sec
        if sa_triggered:
            metrics["stop_and_accept_triggered"] = True
            metrics["stop_and_accept_reasons"] = list(sa_eval.get("reasons") or [])
            metrics["stop_step"] = int(metrics["terminal_step"])
            metrics["stop_inc"] = int(metrics["terminal_inc"])
        try:
            tstep = int(metrics["terminal_step"]); tinc = int(metrics["terminal_inc"])
            new_st, new_meta = load_state_from_outputs(
                adir / deck_name, adir, cfg, step=tstep, inc=tinc,
                source_job_id=job, attempt_id=attempt_id)
        except Exception as exc:  # noqa: BLE001
            return _fail(f"STATE_LOAD_FAILED:{exc}", "STATE_LOAD")
        self._states[attempt_id] = new_st
        self._metas[attempt_id] = new_meta
        inp_rel = f"{attempt_dir_rel}/{deck_name}"
        ev_rel = attempt_dir_rel
        state = _state_summary_from_committed(
            new_st, new_meta, attempt_id=attempt_id, label=job, inp_rel=inp_rel, ev_rel=ev_rel,
            loader={"kind": "stop_frame" if sa_triggered else "terminal", "inp_rel": inp_rel, "ev_rel": ev_rel,
                    "step": tstep, "inc": tinc, "source_job_id": job, "attempt_id": attempt_id})
        metrics["exit_status"] = 0 if sa_triggered else int(solver.get("returncode", 0))
        metrics["sta_completed_successfully"] = True if sa_triggered else bool(sta_ok)
        metrics["solver_status"] = "SOLVED"
        metrics["label"] = job
        metrics["pbs_walltime"] = _hms_string(solver_wall)
        metrics["source_inp"] = inp_rel
        try:
            tip_x, tip_y, _md = _state_tip(new_st)
            write_mesh_damage_snapshot(
                adir, attempt_id=attempt_id, cycle=int(request["cycle"]),
                attempt_index=int(request.get("attempt_index") or 1),
                phase="post_solve", case_id=str(cfg["case_id"]), status="SOLVED_PENDING_GATE",
                label=job, u2_mm=metrics.get("u2_end_mm", new_st.u_ext_mm),
                rf2_kN=metrics.get("rf2_end_kN"), mesh=new_st.mesh,
                d_node=new_st.d_node, d_elem=new_st.d_elem,
                tip_xy_mm=(tip_x, tip_y), accepted=None)
        except Exception:  # noqa: BLE001
            pass
        try:
            cg_cfg = cfg.get("coverage_guard") or (cfg.get("cycle") or {}).get("coverage_guard") or {}
            if bool(cg_cfg.get("enabled", False)):
                tip_x, tip_y, _md = _state_tip(new_st)
                metrics["coverage_guard"] = compute_coverage_guard_metrics(
                    new_st.mesh, new_st.d_node,
                    getattr(prep.get("tr_state"), "d_lb", None), cfg,
                    tip_xy_mm=(tip_x, tip_y))
        except Exception as exc:  # noqa: BLE001
            metrics["coverage_guard"] = {"enabled": True, "compute_error": str(exc)}
        post_wall = round(time.monotonic() - t_post0, 6)
        metrics["preprocessing_wall_sec"] = prep_wall
        metrics["postprocess_wall_sec"] = post_wall
        metrics["total_increments"] = sta_stats.get("total_increments")
        metrics["total_iterations"] = sta_stats.get("total_iterations")
        metrics["total_cutbacks"] = sta_stats.get("total_cutbacks")
        return {"attempt_id": attempt_id, "solver_status": "SOLVED", "metrics": metrics,
                "state": state, "solver_wall_sec": solver_wall,
                "stop_and_accept_triggered": sa_triggered,
                "stop_and_accept_eval": sa_eval if sa_triggered else None,
                "monitoring_overhead_sec": mon_sec,
                "preprocessing_wall_sec": prep_wall, "postprocess_wall_sec": post_wall,
                "attempt_dir_rel": attempt_dir_rel}


def parse_sta_msg_cost_stats(adir: Path, job: str) -> Dict[str, Any]:
    """Parse lightweight increment/iteration/cutback counts from Abaqus .sta/.msg files.

    Prefers .msg ANALYSIS SUMMARY when present; falls back to summing .sta attempt rows
    (which also works for non-converged/aborted attempts). Returns None values when files
    are absent (e.g. mocked offline runs).
    """
    adir = Path(adir)
    sta = adir / f"{job}.sta"
    msg = adir / f"{job}.msg"
    out: Dict[str, Any] = {
        "total_increments": None,
        "total_iterations": None,
        "total_cutbacks": None,
        "source": None,
    }
    if msg.is_file():
        txt = msg.read_text(encoding="utf-8", errors="replace")
        m_inc = re.search(r"TOTAL OF\s+(\d+)\s+INCREMENTS", txt)
        m_cut = re.search(r"(\d+)\s+CUTBACKS IN AUTOMATIC INCREMENTATION", txt)
        m_itr = re.search(r"(\d+)\s+ITERATIONS INCLUDING CONTACT", txt)
        if m_inc or m_cut or m_itr:
            out["total_increments"] = int(m_inc.group(1)) if m_inc else None
            out["total_cutbacks"] = int(m_cut.group(1)) if m_cut else None
            out["total_iterations"] = int(m_itr.group(1)) if m_itr else None
            out["source"] = "msg_summary"
            return out
    if sta.is_file():
        accepted_incs = 0
        cutbacks = 0
        total_iters = 0
        saw_row = False
        row_re = re.compile(r"^\s*(\d+)\s+(\d+)\s+(\d+)(U?)\s+(\d+)\s+(\d+)\s+(\d+)\s+")
        for line in sta.read_text(encoding="utf-8", errors="replace").splitlines():
            m = row_re.match(line)
            if not m:
                continue
            saw_row = True
            if m.group(4) == "U":
                cutbacks += 1
            else:
                accepted_incs += 1
            total_iters += int(m.group(7))
        if saw_row:
            out["total_increments"] = accepted_incs
            out["total_cutbacks"] = cutbacks
            out["total_iterations"] = total_iters
            out["source"] = "sta_rows"
    return out


def bundle_source_manifest(cfg: Dict[str, Any], repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    """List repo-relative files that a single-job PBS bundle must stage."""
    root = Path(repo_root)
    rels = [
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1.py",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_abaqus.py",
        "results/validation/adaptive_increment_controller_v1/live_odb_metrics_producer.py",
        "results/validation/adaptive_increment_controller_v1/fresh_start_step0.py",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v1.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v2.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v1.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v2.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v3.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v3.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v4.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v4.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v5.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v5.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v6.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v6.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v7.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v7.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v8.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v9.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v10.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v11.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v12.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v13.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v14.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v15.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v8.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v9.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v10.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v11.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v12.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v13.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v14.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v2.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v3.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v4.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v5.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v6.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v7.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v4.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v5.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v6.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v7.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v8.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v1.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4.json",
        "results/validation/adaptive_increment_controller_v1/adaptive_increment_controller.py",
        "results/validation/adaptive_increment_controller_v1/conforming_green_refiner.py",
        "results/validation/adaptive_increment_controller_v1/transfer_gap_tg06_posm_candidate.py",
        "results/validation/adaptive_increment_controller_v1/isolated_hole_snapback_and_mitigation.py",
        "results/validation/adaptive_increment_controller_v1/isolated_case2_integrated_multicycle_pilot.py",
        "results/validation/adaptive_increment_controller_v1/isolated_transfer_driver_v2.py",
        "results/validation/adaptive_increment_controller_v1/offline_ratio_sweep_2_15_125.py",
        "results/validation/adaptive_increment_controller_v1/offline_solver_harness.py",
        "results/validation/adaptive_increment_controller_v1/energy_consistent_h_projection.py",
        "results/validation/adaptive_increment_controller_v1/isolated_case2_1429595_fix13_transfer.py",
        "results/validation/adaptive_increment_controller_v1/build_exp_v5_r2_c2_pilot.py",
        "results/validation/adaptive_increment_controller_v1/build_entryq_reroute_candidate.py",
        "results/validation/adaptive_increment_controller_v1/offline_energy_consistent_transfer.py",
        "results/validation/adaptive_increment_controller_v1/isolated_case1_1429623_fix13_transfer.py",
        "results/validation/cross_benchmark_resolution_v2/shared_deck_and_pkg_builder_v2.py",
        "results/validation/cross_benchmark_resolution_v2/donor_space_refiner_v2.py",
        "results/validation/cross_benchmark_resolution_v2/audit_p0_c1_donor_v4_six_gates.py",
        "results/validation/cross_benchmark_resolution_v2/audit_g0_r1_1429277_seven_groups.py",
        "results/validation/cross_benchmark_regression_v1/shared_benchmark_adapters.py",
        "scripts/state_transfer/isoparametric_gp_transfer.py",
        "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_IRR_EXP_OBSTACLE_V1/run_irr_exp_obstacle_v1_matrix.py",
        "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_IRR_EXP_OBSTACLE_V1/a6_build_exp_obstacle_v1_source.py",
        "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_IRR_EXP_OBSTACLE_V1/A6_IRR_EXP_OBSTACLE_V1_SOURCE_IDENTITY.json",
        "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_IRR_EXP_OBSTACLE_V1/A6_IRR_EXP_OBSTACLE_V1_TEST_RESULTS.json",
        "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_IRR_EXP_OBSTACLE_V1/frag_iload_obstacle.for.txt",
        "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_IRR_EXP_OBSTACLE_V1/frag_iread_snapshot.for.txt",
        "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_IRR_EXP_OBSTACLE_V1/frag_iwrite_snapshot.for.txt",
        "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_IRR_EXP_OBSTACLE_V1/offline_tests/A6_IRR_DRIVER.F90",
        "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_IRR_EXP_OBSTACLE_V1/restart_variant_rc03_v4_exp_obstacle_v1/f42_mixed_uel_operative_damage_obstacle_exp_v1.for",
        str(cfg["coarse_donor"]["uel_rel"]),
        str(cfg["coarse_donor"]["deck_rel"]),
        "scripts/hpc/notifications/job_notifications.sh",
    ]
    cfg_dir = "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs"
    for cp in sorted((root / cfg_dir).glob("*.json")):
        rel = cp.relative_to(root).as_posix()
        if rel not in rels:
            rels.append(rel)
    files = []
    missing = []
    for rel in rels:
        p = root / rel
        if not p.is_file():
            missing.append(rel)
            continue
        files.append({"rel": rel, "bytes": p.stat().st_size, "sha256": core.sha256_upper_file(p)})
    return {
        "schema": "AUTONOMOUS_DRIVER_BUNDLE_SOURCE_MANIFEST_V1",
        "case_id": cfg["case_id"],
        "files": files,
        "missing": missing,
        "all_present": not missing,
    }
