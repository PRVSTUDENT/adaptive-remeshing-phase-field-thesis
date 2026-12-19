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

import gzip
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.spatial import cKDTree

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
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
def write_cycle_deck(adir: Path, cfg: Dict[str, Any], tr_state: aic.CommittedState, *,
                     job_base: str, deck_name: str, u2_hold: float, u2_target: float,
                     step2_num_increments: int, step1_line_search: bool,
                     step2_line_search: bool, step2_extrapolation: str) -> Dict[str, Any]:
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
    step2_dt = 1.0 / float(step2_num_increments)
    extrap_kw = f", EXTRAPOLATION={step2_extrapolation}" if step2_extrapolation else ""
    step2_lines = [
        f"*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=1000{extrap_kw}",
        "*STATIC",
        f"{step2_dt}, 1.0, 1.0e-10, {step2_dt}",
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
        "20, 20, 25, 35, 30, 4, 50, 10",
        "*CONTROLS, PARAMETERS=LINE SEARCH",
        ("4" if step2_line_search else "0"),
        "*BOUNDARY, OP=MOD",
        f"N_RP, 2, 2, {float(u2_target):.6f}",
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
    new_steps = "\n".join([
        "*AMPLITUDE, NAME=CONST_HOLD",
        "0.0, 1.0, 1.0, 1.0",
        "*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=200",
        "*STATIC",
        "0.1, 1.0, 1.0e-9, 0.1",
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
        "20, 20, 25, 35, 30, 4, 50, 10",
        "*CONTROLS, PARAMETERS=LINE SEARCH",
        ("4" if step1_line_search else "0"),
        "*BOUNDARY",
    ] + bc_lines + [
        "N_PIN, 1, 1, 0.0",
        "N_TOP, 1, 1, 0.0",
        "N_RP, 1, 1, 0.0",
        "*BOUNDARY, AMPLITUDE=CONST_HOLD",
        f"N_RP, 2, 2, {float(u2_hold):.6f}",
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
    deck_txt = raw_txt[:raw_txt.index(anchor)] + new_steps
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
            "step1_line_search": bool(step1_line_search),
            "step2_line_search": bool(step2_line_search),
            "step2_extrapolation": step2_extrapolation,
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
    """Protocol rollback-on-gate-breach: when halving_level >= 1 on a previous cycle donor,
    step back to an earlier Step-2 increment (midpoint / quarter / eighth) instead of
    re-holding the identical post-snap donor end state."""
    h = int(halving_level or 0)
    if h <= 0 or not isinstance(donor_summary, dict):
        return None
    loader = donor_summary.get("state_loader")
    if not isinstance(loader, dict):
        return None
    if loader.get("kind") != "terminal":
        return None
    step = int(loader.get("step", 0))
    orig_inc = int(loader.get("inc", 0))
    if step != 2 or orig_inc <= 1:
        return None
    rb_inc = max(1, int(round(orig_inc / float(2 ** h))))
    if rb_inc >= orig_inc:
        rb_inc = orig_inc - 1
    return step, rb_inc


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
    dat_u = {int(n): (float(v[0]), float(v[1])) for n, v in d_rec["phys"].items()}
    d_node = {int(n): max(0.0, min(1.0, float(d_rec["phys"][n][2]))) for n in sorted(nodes)}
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
    del st  # summary uses meta values recorded with the committed state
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


def select_cavity_eids(base_st: aic.CommittedState, donor_st: aic.CommittedState,
                       cfg: Dict[str, Any], cycle: int) -> Tuple[List[int], Dict[str, Any]]:
    """Dynamic damage/tip-driven cavity on the base mesh (no future-path seeding)."""
    cav = cfg["cycle"]["refinement"]["cavity"]
    geom = cfg["geometry"]
    m0 = base_st.mesh
    dmesh = donor_st.mesh
    d_thresh = float(cav.get("damage_node_threshold", 0.15))
    include_wake = bool(cav.get("include_damage_wake", True))
    damaged = [(dmesh.nodes[n][0], dmesh.nodes[n][1], float(d))
               for n, d in donor_st.d_node.items() if float(d) >= d_thresh]
    dmax_n = max(donor_st.d_node, key=lambda n: donor_st.d_node[n])
    tip_x, tip_y = dmesh.nodes[dmax_n]
    xs = [p[0] for p in damaged] if damaged else [tip_x]
    ys = [p[1] for p in damaged] if damaged else [tip_y]
    front_x = max(xs)
    x_min_lim = float(cav.get("corridor_x_min_mm", 0.5))
    x_max_lim = float(cav.get("corridor_x_max_mm", 1.0))
    y_min_lim = float(cav.get("corridor_y_min_mm", 0.0))
    y_max_lim = float(cav.get("corridor_y_max_mm", 1.0))
    tip_ahead = float(cav.get("tip_ahead_mm", 0.085))
    wake_back = float(cav.get("wake_back_mm", 0.002))
    half_h = float(cav.get("half_height_mm", 0.05))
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

    holes: List[Tuple[float, float, float]] = []
    if geom.get("voids"):
        for v in geom["voids"]:
            holes.append((float(v["x"]), float(v["y"]), float(v["r"])))
    elif geom.get("hole_center") is not None:
        holes.append((float(geom["hole_center"][0]), float(geom["hole_center"][1]), float(geom["hole_radius"])))
    hole_clear = float(cav.get("hole_clearance_mm", 0.0))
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
    info = {
        "mode": "damage_corridor",
        "cycle": int(cycle),
        "damage_node_threshold": d_thresh,
        "damage_node_count": len(damaged),
        "include_damage_wake": include_wake,
        "tip_xy_mm": [float(tip_x), float(tip_y)],
        "front_x_mm": float(front_x),
        "corridor_bounds_mm": {"x_lo": float(x_lo), "x_hi": float(x_hi), "y_lo": float(y_lo), "y_hi": float(y_hi)},
        "hole_clearance_mm": hole_clear,
        "cavity_eids_count": len(kept),
        "connected_components": len(comps) if cands else 0,
        "dropped_small_components_eids": int(dropped),
    }
    return kept, info


def build_red_green_receiver(donor_st: aic.CommittedState, cfg: Dict[str, Any],
                             cycle: int) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    rg = cfg["cycle"]["refinement"]["red_green"]
    geom = cfg["geometry"]
    sy = float(geom["slit_y"]); sa = float(geom["slit_a0"])
    slit_t = float(geom.get("slit_thickness_mm", 0.0))
    pb = tuple(float(x) for x in geom.get("plate_bounds", [0.0, 1.0, 0.0, 1.0]))
    tol = float(geom.get("hole_radius_check_tol_mm", 1.5e-5))
    marked, branch, sel_info = pilot.select_driver_marked_eids(
        donor_st, allowed_max_level=int(rg.get("allowed_max_level", 1)),
        zz_top_frac=float(rg.get("zz_top_frac", 0.02)),
    )
    zz_err = pilot.compute_offline_zz_mises_error_proxy(donor_st.mesh, donor_st.u_disp, donor_st.d_elem)
    n_top_zz = int(rg.get("zz_top_count", 150))
    top_zz = set(sorted(zz_err, key=lambda e: zz_err[e], reverse=True)[:n_top_zz])
    max_d_el = float(rg.get("max_elem_d_elem", 0.60))
    amin = float(rg.get("min_elem_area_mm2", 0.0))
    cand_eids = {e for e in marked if donor_st.d_elem[e] < max_d_el} | top_zz
    slit_nodes: set[int] = set()
    if sy >= 0.0 and sa > 0.0 and slit_t <= 0.0:
        slit_nodes = {
            int(n) for n, xy in donor_st.mesh.nodes.items()
            if abs(float(xy[1]) - sy) < 1.0e-6 and float(xy[0]) <= sa + 1.0e-6
        }
    def _touches_slit(eid: int) -> bool:
        if not slit_nodes:
            return False
        conn = donor_st.mesh.quads.get(eid) or donor_st.mesh.tris.get(eid) or ()
        return any(int(n) in slit_nodes for n in conn)
    marked_final = sorted(e for e in cand_eids if _elem_area(donor_st.mesh, e) > amin
                          and donor_st.d_elem[e] < max_d_el
                          and not _touches_slit(e))
    circles = hsm.detect_circular_hole_boundaries(
        donor_st.mesh.nodes, donor_st.mesh.quads, donor_st.mesh.tris,
        plate_bounds=pb, slit_y=sy, slit_a0=sa,
    )
    ref_out = cgr.refine_multilevel_red_green_from_base(
        donor_st.mesh.nodes, donor_st.mesh.quads, donor_st.mesh.tris,
        bottom_nids=donor_st.mesh.n_bottom, top_nids=donor_st.mesh.n_top, pin_nids=donor_st.mesh.n_pin,
        marked_eids_by_level=[marked_final], slit_y=sy, slit_a0=sa,
        plate_bounds=pb, slit_thickness=slit_t, hole_interior_tol_mm=tol,
    )
    if bool(rg.get("apply_arc_snapback", True)) and circles:
        snap_info = hsm.apply_arc_snapback_on_ref_out(
            ref_out, donor_st.mesh.nodes, donor_st.mesh.quads, donor_st.mesh.tris, circles)
        ref_out = snap_info["ref_out"]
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
    ref_out["green_q4_split_count"] = int(ref_out.get("green_q4_split_count", 0))
    ref_out["green_t3_split_count"] = int(ref_out.get("green_t3_split_count", 0))
    info = {
        "strategy": "red_green_current",
        "cycle": int(cycle),
        "branch": branch,
        "marked_eids_count": len(marked_final),
        "same_mesh_continuation": len(marked_final) == 0,
        "zz_top_count": n_top_zz,
        "zz_top_frac": float(rg.get("zz_top_frac", 0.02)),
        "max_elem_d_elem": max_d_el,
        "min_elem_area_mm2": amin,
        "allowed_max_level": int(rg.get("allowed_max_level", 1)),
        "apply_arc_snapback": bool(rg.get("apply_arc_snapback", True)),
        "selected_info": sel_info,
    }
    return ref_out, info


# ---- Measurement (same definitions as measure_c1/c4 and compute_c2_r125) ----------
def measure_attempt(adir: Path, job: str, inp_path: Path, cfg: Dict[str, Any],
                    donor_state: Dict[str, Any]) -> Dict[str, Any]:
    del adir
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
        u = {int(n): (float(v[0]), float(v[1])) for n, v in rec["phys"].items()}
        d = {int(n): max(0.0, min(1.0, float(rec["phys"][n][2]))) for n in sorted(nodes)}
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
    s2_end = _eval_frame(2, int(frames2[-1]["increment"]), frames2[-1])

    prev_d = prev_h = None
    min_dd = min_dh = 0.0
    heal_d = heal_h = 0
    n_frames = 0
    for st in steps:
        for fr in st.get("frames", []):
            if int(fr.get("increment", 0)) == 0:
                continue
            n_frames += 1
            cur_d = {(int(r[0]), int(r[1])): float(r[2]) for r in fr["sdvs"]["SDV1"]}
            cur_h = {(int(r[0]), int(r[1])): float(r[2]) for r in fr["sdvs"]["SDV2"]}
            if prev_d is not None and set(cur_d) == set(prev_d):
                dd = min(cur_d[k] - prev_d[k] for k in cur_d)
                dh = min(cur_h[k] - prev_h[k] for k in cur_h)
                min_dd = min(min_dd, dd)
                min_dh = min(min_dh, dh)
                if dd < -1.0e-8:
                    heal_d += 1
                if dh < -1.0e-12:
                    heal_h += 1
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

    return {
        "missing_outputs": False,
        "label": job,
        "u2_start_mm": s1_1["u2_mm"],
        "u2_end_mm": s2_end["u2_mm"],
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
        "min_dd": float(min_dd), "min_dh": float(min_dh),
        "n_frames_post_hold": int(n_frames),
        "rf2_end_kN": s2_end["rf2_kN"],
        "e_el_end_kNmm": s2_end["e_el_kNmm"],
        "e_fr_end_kNmm": s2_end["e_fr_kNmm"],
        "elems": nphys, "q4": len(quads), "t3": len(tris), "n_nodes": len(nodes),
        "hanging_ties": 0,
        "nodes_d_ge_0p5": int(n50),
        "tip_xy_mm": tip_xy,
        "tip_x_mm": tip_xy[0], "tip_y_mm": tip_xy[1],
        "tip_source": tip_source,
        "tip_max_x_xy_mm": tip_max_x_xy,
        "tip_to_hole_rim_mm": tip_to_hole_rim,
        "holes_detected": int(holes_detected),
        "holes_untouched": holes_untouched,
        "holes_status_source": holes_source,
        "hole_checks": hole_checks,
        "terminal_step": len(steps),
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
        rc: Optional[int] = None
        with log_path.open("w", encoding="utf-8", errors="replace") as lf:
            try:
                if os.name == "posix":
                    proc = subprocess.Popen(cmd, cwd=str(adir), stdout=lf, stderr=subprocess.STDOUT,
                                            start_new_session=True)
                else:
                    proc = subprocess.Popen(cmd, cwd=str(adir), stdout=lf, stderr=subprocess.STDOUT)
                try:
                    rc = proc.wait(timeout=float(timeout) if timeout and timeout > 0 else None)
                except subprocess.TimeoutExpired:
                    timed_out = True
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
                    proc.wait()
                    rc = -9
            except FileNotFoundError:
                lf.write(f"ABAQUS_EXECUTABLE_NOT_FOUND: {exe}\n")
                rc = 127
        return {"returncode": int(rc if rc is not None else -1), "wall_sec": time.monotonic() - t0,
                "timed_out": timed_out, "cmd": cmd}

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
        run_dir = Path(run_dir)
        adir = self._new_coarse_dir(run_dir)
        adir.mkdir(parents=True, exist_ok=True)
        src_deck = self._resolve_repo(cfg["coarse_donor"]["deck_rel"])
        src_uel = self._resolve_repo(cfg["coarse_donor"]["uel_rel"])
        job = str(cfg["coarse_donor"]["job_base"])
        deck_name = f"{job}.inp"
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
        timeout = float(cfg["solver"].get("per_attempt_timeout_sec") or 0.0)
        solver = self.runner(adir, job, deck_name, uel_dst.name, cfg, timeout)
        attempt_dir_rel = adir.relative_to(run_dir).as_posix()
        sta_ok = self._sta_completed(adir, job)
        solver_wall = float(solver.get("wall_sec", 0.0))

        def _fail(reason: str, failure_phase: str) -> Dict[str, Any]:
            status = "SOLVER_FAILED" if failure_phase == "SOLVER" else "POSTPROCESS_FAILED"
            metrics = {
                "solver_status": status, "failure_phase": failure_phase, "failure_reason": reason,
                "exit_status": int(solver.get("returncode", -1)),
                "sta_completed_successfully": bool(sta_ok),
                "label": job, "pbs_walltime": _hms_string(solver_wall),
            }
            return {"attempt_id": "coarse_donor", "solver_status": status,
                    "metrics": metrics, "state": None, "solver_wall_sec": solver_wall,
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
        metrics = {
            "solver_status": "SOLVED", "exit_status": int(solver.get("returncode", 0)),
            "sta_completed_successfully": bool(sta_ok), "label": "C00_DONOR",
            "pbs_walltime": _hms_string(solver_wall),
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
        return {"attempt_id": "coarse_donor", "solver_status": "SOLVED", "metrics": metrics,
                "state": state, "solver_wall_sec": solver_wall, "attempt_dir_rel": attempt_dir_rel}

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
        rb_step_inc = compute_rollback_donor_inc(donor_summary, halving_level)
        donor_st, donor_meta = self._get_committed_state(
            run_dir, donor_summary, cfg, override_step_inc=rb_step_inc)
        base_st, base_meta = self._get_committed_state(run_dir, base_summary, cfg)
        if rb_step_inc is not None:
            effective_donor_summary = dict(donor_summary)
            effective_donor_summary.update({
                "u2_mm": float(donor_meta["u2_mm"]),
                "rf2_kN": float(donor_meta["dat_rp_rf2_kN"]),
                "e_elastic_kNmm": float(donor_meta["donor_e_elastic_kNmm"]),
                "e_fracture_kNmm": float(donor_meta["donor_e_fracture_kNmm"]),
                "max_d": float(donor_meta["donor_max_d"]),
            })
        else:
            effective_donor_summary = donor_summary

        ref_cfg = cfg["cycle"]["refinement"]
        geom = cfg["geometry"]
        pb = tuple(float(x) for x in geom.get("plate_bounds", [0.0, 1.0, 0.0, 1.0]))
        sy = float(geom["slit_y"]); sa = float(geom["slit_a0"])
        strategy = str(ref_cfg["strategy"])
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
            ref_out, ref_info = build_red_green_receiver(donor_st, cfg, cycle)
        else:
            raise ValueError(f"Unknown refinement strategy {strategy!r}")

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
            donor_st, ref_out, slit_y=sy, slit_a0=sa, l0_mm=float(cfg["l0_mm"]))
        tr_state.remesh_cycle = cycle
        tr_state.u_ext_mm = float(donor_st.u_ext_mm)
        if len(tr_state.mesh.hanging_ties) != 0:
            raise RuntimeError("Receiver transfer produced hanging ties (must be 0)")

        u2_hold = float(donor_st.u_ext_mm)
        if rb_step_inc is not None:
            u2_target = u2_hold + float(request["advance_mm"])
        else:
            u2_target = float(request["target_u2_mm"])
        if not (u2_target > u2_hold):
            raise ValueError(f"target u2 {u2_target} must exceed hold u2 {u2_hold}")
        n_incs = int(cfg["cycle"]["step2_num_increments"])
        job = f"{str(cfg['solver'].get('job_prefix', 'AUTO'))}_{attempt_id.upper()}"
        deck_name = f"{job}.inp"
        deck_meta = write_cycle_deck(
            adir, cfg, tr_state, job_base=job, deck_name=deck_name,
            u2_hold=u2_hold, u2_target=u2_target, step2_num_increments=n_incs,
            step1_line_search=bool(cfg["cycle"].get("step1_line_search", False)),
            step2_line_search=bool(cfg["cycle"].get("step2_line_search", False)),
            step2_extrapolation=str(cfg["cycle"].get("step2_extrapolation", "NO")),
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
            "donor_rollback_halving": halving_level if rb_step_inc is not None else 0,
            "donor_cutoff_step": int(donor_meta["causal_prefix_step"]),
            "donor_cutoff_inc": int(donor_meta["causal_prefix_inc"]),
            "base_donor_attempt_id": base_summary.get("attempt_id"),
            "job": job, "deck_name": deck_name,
            "u2_hold_mm": u2_hold, "u2_target_mm": u2_target,
            "advance_mm": float(request["advance_mm"]),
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
        }
        _write_lf(adir / "prepare_meta.json", json.dumps(prep_meta, indent=2, sort_keys=True) + "\n")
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
        prep = self.prepare_cycle_attempt(cfg, run_dir, request)
        adir = prep["attempt_dir"]
        job = prep["job"]; deck_name = prep["deck_name"]; uel_name = prep["uel_name"]
        attempt_id = str(request["attempt_id"])
        timeout = float(cfg["solver"].get("per_attempt_timeout_sec") or 0.0)
        solver = self.runner(adir, job, deck_name, uel_name, cfg, timeout)
        solver_wall = float(solver.get("wall_sec", 0.0))
        sta_ok = self._sta_completed(adir, job)
        attempt_dir_rel = prep["attempt_dir_rel"]

        def _fail(reason: str, failure_phase: str) -> Dict[str, Any]:
            status = "SOLVER_FAILED" if failure_phase == "SOLVER" else "POSTPROCESS_FAILED"
            metrics = {
                "solver_status": status, "failure_phase": failure_phase, "failure_reason": reason,
                "exit_status": int(solver.get("returncode", -1)),
                "sta_completed_successfully": bool(sta_ok),
                "label": job, "pbs_walltime": _hms_string(solver_wall),
                "missing_outputs": True,
            }
            return {"attempt_id": attempt_id, "solver_status": status,
                    "metrics": metrics, "state": None, "solver_wall_sec": solver_wall,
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
            metrics = measure_attempt(adir, job, adir / deck_name, cfg, prep["effective_donor_state"])
        except Exception as exc:  # noqa: BLE001
            return _fail(f"MEASUREMENT_FAILED:{exc}", "MEASUREMENT")
        if metrics.get("missing_outputs"):
            return _fail(str(metrics.get("failure_reason", "INCOMPLETE_OUTPUT")), "MEASUREMENT")
        metrics["u2_target_mm"] = float(prep["u2_target_mm"])
        metrics["cutoff_step"] = int(prep["donor_cutoff_step"])
        metrics["cutoff_inc"] = int(prep["donor_cutoff_inc"])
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
            loader={"kind": "terminal", "inp_rel": inp_rel, "ev_rel": ev_rel,
                    "step": tstep, "inc": tinc, "source_job_id": job, "attempt_id": attempt_id})
        metrics["exit_status"] = int(solver.get("returncode", 0))
        metrics["sta_completed_successfully"] = bool(sta_ok)
        metrics["solver_status"] = "SOLVED"
        metrics["label"] = job
        metrics["pbs_walltime"] = _hms_string(solver_wall)
        metrics["source_inp"] = inp_rel
        return {"attempt_id": attempt_id, "solver_status": "SOLVED", "metrics": metrics,
                "state": state, "solver_wall_sec": solver_wall, "attempt_dir_rel": attempt_dir_rel}


def bundle_source_manifest(cfg: Dict[str, Any], repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    """List repo-relative files that a single-job PBS bundle must stage."""
    root = Path(repo_root)
    rels = [
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1.py",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_abaqus.py",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v1.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v2.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v1.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v2.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v4.json",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_v5.json",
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
