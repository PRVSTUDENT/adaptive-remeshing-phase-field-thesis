#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic offline builder & auditor for the isolated package-local Case 3
Stage C single-remesh C48 -> C49 triangle Gauss-point history transfer fix:

    models/pandey_kumar_mode1/296_method_c_case3_stage_c_c48_c49_tri_gp_fix_r1/

STRICT GOVERNANCE BOUNDARIES:
- ZERO Abaqus solver executions.
- ZERO Abaqus datacheck executions.
- ZERO PBS / HPC submissions or qsub invocations.
- ZERO edits to frozen UELs (CE8D5EDC... / D9C47D11...).
- ZERO edits to shared engines (scripts/state_transfer/isoparametric_gp_transfer.py,
  scripts/state_transfer/build_package171_r12.py, scripts/remeshing/case3_single_job_orchestrator.py,
  models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py,
  or any Case 1/2/5 orchestrator or historical package 171/290..295).
- 100% clean-checkout reproducible from committed repository files only.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.validation.audit_method_c_transfer_irreversibility_energy import (  # noqa: E402
    normalize_donor_fields,
    parse_inp_with_ic,
    poly_area,
)
from scripts.validation.verify_method_c_triangle_gp_stage_ab import (  # noqa: E402
    FROZEN_UEL_290_SHA,
    FROZEN_UEL_ROOT_SHA,
    PKG171_R12_INC_SHA,
    compute_initial_efrac_from_nodal_d,
    detect_coincident_slit_pairs,
    verify_case125_isolation,
    verify_package171_r12_bitwise,
)

PKG_REL = "models/pandey_kumar_mode1/296_method_c_case3_stage_c_c48_c49_tri_gp_fix_r1"
PKG_DIR = REPO_ROOT / PKG_REL
DEFAULT_AUDIT_JSON = REPO_ROOT / "results/validation/case3_stage_c_c48_c49_tri_gp_package_audit.json"

JOB_ID = "M1_MC_C3_STAGEC_C49"
DECK_FILENAME = "PK_METHOD_C_CASE3_STAGE_C_C49_PATCHED.inp"
PBS_FILENAME = "submit_M1_MC_C3_STAGEC_C49.pbs"
AUTH_FILENAME = "M1_MC_C3_STAGEC_C49_AUTHORIZATION.json"
ORCH_FILENAME = "case3_stage_c_orchestrator_patched.py"
REMOTE_RUN_DIR = "/scratch9/pr21vyci/runs/mode1_296_case3_stage_c_c48_c49_tri_gp_fix_r1"
NOTIFICATION_EMAIL = "pr21vyci@mailserver.tu-freiberg.de"

# Case 3 C48 -> C49 fixed physical parameters (matching phase1b C48->C49 exactly)
DONOR_U2_MM = 0.2894
TARGET_U2_MM = 0.2994
DONOR_RF2_KN = 2.311824
CYCLE_IDX = 49
SLIT_Y_MM = 70.0
SLIT_A0_MM = 10.0
BIN_SIZE_MM = 0.4
BENCHMARK_L0_MM = 0.2850
BENCHMARK_GC_KN_MM = 0.002280
BENCHMARK_E_GPA = 210.0
BENCHMARK_NU = 0.30
BENCHMARK_K_RES = 1.0e-7

# Historical legacy phase1b C48 -> C49 solver observables (committed summary + reviewed ODB inventory)
LEGACY_C48_C49_OBSERVED = {
    "donor_rf2_kn": 2.311824,
    "step1_hold_rf2_kn": 2.297643,
    "step1_hold_rf2_delta_pct_vs_donor": -0.613412,
    "step1_hold_rf2_delta_pct_in_summary": -0.6098,
    "step1_efrac_donor_knmm": 0.26196,
    "step1_efrac_hold_knmm": 0.26368,
    "step1_efrac_delta_pct": 0.656,
    "step1_eel_donor_knmm": 0.33452,
    "step1_eel_hold_knmm": 0.33247,
    "step1_eel_delta_pct": -0.613,
    "step1_etot_delta_pct": -0.056,
    "step2_terminal_u2_mm": 0.29998805,
    "step2_terminal_rf2_kn": 1.619497,
    "step2_delta_efrac_knmm": 0.05740,
    "provenance": (
        "Committed models/pandey_kumar_mode1/290_method_c_case3/phase1b_wake_preserving_validation/"
        "PK_METHOD_C_CASE3_CYCLE49_SUMMARY.json and reviewed results/validation/"
        "method_c_prod_phase1b_inventory_and_continuity.json (local Windows Abaqus phase1b run)."
    ),
}

# Pinned committed repository sources (verified before build; zero untracked dependencies)
SOURCE_PATHS: Dict[str, Tuple[Path, str]] = {
    "c48_donor_phys_inp": (
        REPO_ROOT / "models/pandey_kumar_mode1/290_method_c_case3/phase1d_hold_force_investigation/PK_METHOD_C_CASE3_CYCLE48_PHYS.inp",
        "3B56CC50DD5E34557FF8F688F9D9E5DEE77EADC9DD9EC5BC8A9D1273B37EABA8",
    ),
    "c48_donor_state_json": (
        REPO_ROOT / "models/pandey_kumar_mode1/290_method_c_case3/local_windows_full_run/PK_METHOD_C_CASE3_CYCLE48_state.json",
        "D8F51CA38287E4E8FE97B3BC8FEFA758834F3CA862BF78C56DB826224BEB9ABD",
    ),
    "c49_receiver_phys_inp": (
        REPO_ROOT / "models/pandey_kumar_mode1/290_method_c_case3/phase1b_wake_preserving_validation/PK_METHOD_C_CASE3_CYCLE49_PHYS.inp",
        "ECA0A9E036CED82DDE87D73D9DD536467E3297D8544BD61CDD9C24E5E7D0B98D",
    ),
    "c49_legacy_summary_json": (
        REPO_ROOT / "models/pandey_kumar_mode1/290_method_c_case3/phase1b_wake_preserving_validation/PK_METHOD_C_CASE3_CYCLE49_SUMMARY.json",
        "4F427DC60DB17DC314F3F461CD9DE92FEA805D49E9D5F1D816DEC201E7B3520E",
    ),
    "c3_orch_290_base": (
        REPO_ROOT / "models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py",
        "9DDE7BB884DF2D822F675BB763A498DF9597F86E37A04366C081D5608FA7AA7D",
    ),
    "c3_orch_scripts_remeshing": (
        REPO_ROOT / "scripts/remeshing/case3_single_job_orchestrator.py",
        "9DDE7BB884DF2D822F675BB763A498DF9597F86E37A04366C081D5608FA7AA7D",
    ),
    "frozen_uel_case3": (
        REPO_ROOT / "models/computational_cost_analysis/case3/method_c/f42_mixed_uel.for",
        FROZEN_UEL_290_SHA,
    ),
    "frozen_uel_root": (
        REPO_ROOT / "models/pandey_kumar_mode1/f42_mixed_uel.for",
        FROZEN_UEL_ROOT_SHA,
    ),
    "isoparametric_gp_transfer": (
        REPO_ROOT / "scripts/state_transfer/isoparametric_gp_transfer.py",
        "6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1",
    ),
    "job_notifications_sh": (
        REPO_ROOT / "scripts/hpc/notifications/job_notifications.sh",
        "41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11",
    ),
}

OPTIONAL_LOCAL_C49_INP = Path(r"D:\mc3_local\validation_phase1b\PK_METHOD_C_CASE3_CYCLE49.inp")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def write_lf_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(normalized)


def verify_pinned_sources() -> Dict[str, str]:
    verified: Dict[str, str] = {}
    for key in sorted(SOURCE_PATHS.keys()):
        path, expected_sha = SOURCE_PATHS[key]
        if not path.is_file():
            raise FileNotFoundError(f"Pinned source missing: {key} -> {path}")
        actual = sha256_file(path)
        if actual != expected_sha:
            raise ValueError(f"Pinned source SHA mismatch for {key}: actual={actual} expected={expected_sha}")
        verified[key] = actual
    return verified


PATCHED_TRANSFER_GP_HISTORY_BLOCK = '''def _detect_coincident_slit_pairs_local(mesh, slit_y=70.0, slit_a0=10.0):
    """Detect coincident lower/upper crack-seam node pairs on y=slit_y, x<=slit_a0."""
    nodes = mesh["nodes"]
    quads = mesh.get("quads", {})
    tris = mesh.get("tris", {})
    upper_nodes = set()
    for elem_dict in (quads, tris):
        for conn in elem_dict.values():
            cy = sum(nodes[n][1] for n in conn) / float(len(conn))
            if cy >= slit_y - 1e-7:
                upper_nodes.update(conn)

    by_x = defaultdict(list)
    for nid, (x, y) in nodes.items():
        if abs(y - slit_y) < 1e-5 and x <= slit_a0 + 1e-5:
            by_x[round(x, 6)].append(nid)

    pairs = []
    for _, nids in sorted(by_x.items()):
        if len(nids) == 2:
            n_low = min(nids, key=lambda n: n in upper_nodes)
            n_up = max(nids, key=lambda n: n in upper_nodes)
            if n_low != n_up:
                pairs.append((n_low, n_up))
    return pairs


def _normalize_and_validate_donor_history_fail_closed(donor_mesh, donor_history_dict):
    """
    Fail-closed normalization and completeness validation of donor GP history.
    Closes the silent 0.0 fallback for missing triangle keys in unmodified
    scripts/state_transfer/isoparametric_gp_transfer.py (L619-624) without
    modifying the shared engine.
    """
    donor_h_norm = {}
    for k, v in donor_history_dict.items():
        if isinstance(k, tuple):
            nk = (int(k[0]), int(k[1]))
        elif isinstance(k, str):
            if "_" in k:
                parts = k.split("_")
                nk = (int(parts[0]), int(parts[1]))
            elif "," in k:
                parts = k.split(",")
                nk = (int(parts[0]), int(parts[1]))
            else:
                raise KeyError("Fail-closed: Ambiguous donor history key format: %r" % (k,))
        else:
            raise KeyError("Fail-closed: Unsupported donor history key type: %r" % (k,))
        val = float(v)
        if not math.isfinite(val) or val < 0.0:
            raise ValueError("Fail-closed: Invalid non-finite or negative donor history %r at %r" % (v, nk))
        donor_h_norm[nk] = val

    missing_quad = []
    for eid in sorted(donor_mesh.get("quads", {}).keys()):
        for gp_i in range(1, 5):
            if (eid, gp_i) not in donor_h_norm:
                missing_quad.append((eid, gp_i))

    missing_tri = []
    for eid in sorted(donor_mesh.get("tris", {}).keys()):
        if (eid, 1) not in donor_h_norm and (eid, 0) not in donor_h_norm:
            missing_tri.append((eid, 1))

    if missing_quad or missing_tri:
        raise KeyError(
            "Fail-closed: Incomplete donor GP history: missing_quad=%d (e.g. %s), missing_tri=%d (e.g. %s)"
            % (len(missing_quad), missing_quad[:3], len(missing_tri), missing_tri[:3])
        )
    return donor_h_norm


def transfer_gp_history(donor_mesh, donor_history_dict, receiver_mesh, limiter_mode="convex_clamp",
                        slit_y=70.0, slit_a0=10.0, bin_size=0.4, return_audit=False):
    """
    PACKAGE-LOCAL PATCHED Stage C history transfer operator (296_method_c_case3_stage_c_c48_c49_tri_gp_fix_r1).

    Replaces the defective legacy c3_orch.transfer_gp_history (which divided 1-GP donor triangle
    history H1 by 3 via range(1,4), took unweighted 4-GP means for receiver triangles inside donor
    quads, and silently returned 0.0 on missing keys or outside expanded bboxes) with a strict
    fail-closed wrapper around unmodified scripts/state_transfer/isoparametric_gp_transfer.py
    (SHA-256 6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1).
    """
    from scripts.state_transfer.isoparametric_gp_transfer import (
        transfer_isoparametric_gp_history as _shared_transfer_isoparametric_gp_history,
    )

    donor_h_norm = _normalize_and_validate_donor_history_fail_closed(donor_mesh, donor_history_dict)

    d_mesh_in = dict(donor_mesh)
    r_mesh_in = dict(receiver_mesh)
    if "coincident_slit_pairs" not in d_mesh_in:
        d_mesh_in["coincident_slit_pairs"] = _detect_coincident_slit_pairs_local(d_mesh_in, slit_y, slit_a0)
    if "coincident_slit_pairs" not in r_mesh_in:
        r_mesh_in["coincident_slit_pairs"] = _detect_coincident_slit_pairs_local(r_mesh_in, slit_y, slit_a0)

    res = _shared_transfer_isoparametric_gp_history(
        donor_mesh=d_mesh_in,
        donor_history_dict=donor_h_norm,
        receiver_mesh=r_mesh_in,
        limiter_mode=limiter_mode,
        slit_y=slit_y,
        slit_a0=slit_a0,
        bin_size=bin_size,
    )

    # Audit receiver triangles for fail-closed unmatched detection and fallback counting
    d_nodes = d_mesh_in["nodes"]
    d_all = {}
    d_all.update(d_mesh_in.get("quads", {}))
    d_all.update(d_mesh_in.get("tris", {}))
    if not d_all:
        raise ValueError("Fail-closed: Donor mesh contains zero elements.")

    r_nodes = r_mesh_in["nodes"]
    r_quads = r_mesh_in.get("quads", {})
    r_tris = r_mesh_in.get("tris", {})
    upper_slit_nids = set(p[1] for p in r_mesh_in.get("coincident_slit_pairs", []))

    bins_upper = defaultdict(list)
    bins_lower = defaultdict(list)
    bboxes_upper = []
    bboxes_lower = []
    for eid, conn in d_all.items():
        xs = [d_nodes[n][0] for n in conn]
        ys = [d_nodes[n][1] for n in conn]
        cx = sum(xs) / float(len(conn))
        cy = sum(ys) / float(len(conn))
        item = (eid, min(xs), max(xs), min(ys), max(ys), cx, cy, conn)
        is_up = cy >= slit_y - 1e-7
        t_list = bboxes_upper if is_up else bboxes_lower
        t_bins = bins_upper if is_up else bins_lower
        t_list.append(item)
        bx0 = max(0, int(item[1] / bin_size))
        bx1 = int(math.ceil(item[2] / bin_size))
        by0 = max(0, int(item[3] / bin_size))
        by1 = int(math.ceil(item[4] / bin_size))
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                t_bins[(bx, by)].append(item)

    def _locate_host_local(px, py, r_conn):
        is_in_slit = px <= slit_a0 + 1e-5
        if is_in_slit:
            is_up = (py >= slit_y - 1e-7) or any(n in upper_slit_nids for n in r_conn)
            t_bins_list = [bins_upper if is_up else bins_lower]
            t_fb_list = [bboxes_upper if is_up else bboxes_lower]
        else:
            t_bins_list = [bins_upper, bins_lower]
            t_fb_list = [bboxes_upper, bboxes_lower]

        bx = max(0, int(px / bin_size))
        by = max(0, int(py / bin_size))
        cands = []
        seen = set()
        for tb in t_bins_list:
            for dbx in (-1, 0, 1):
                for dby in (-1, 0, 1):
                    for it in tb.get((bx + dbx, by + dby), []):
                        if it[0] not in seen:
                            seen.add(it[0])
                            cands.append(it)

        def _scan(cand_list, req_contained):
            b_eid = None
            b_conn = None
            b_cd = float("inf")
            b_c2 = float("inf")
            for deid, xmin, xmax, ymin, ymax, cx, cy, conn in cand_list:
                if req_contained and not (xmin - 1e-5 <= px <= xmax + 1e-5 and ymin - 1e-5 <= py <= ymax + 1e-5):
                    continue
                verts = [d_nodes[n] for n in conn]
                if len(conn) == 4:
                    xi_c, eta_c, conv = inverse_isoparametric_quad(verts, px, py)
                    if not conv:
                        continue
                    cd = max(0.0, abs(xi_c) - 1.0, abs(eta_c) - 1.0)
                else:
                    _, _, _, cd = point_in_triangle(verts, px, py)
                if req_contained and cd > 1e-5:
                    continue
                c2 = (px - cx) ** 2 + (py - cy) ** 2
                if (cd < b_cd - 1e-12) or (abs(cd - b_cd) <= 1e-12 and c2 < b_c2):
                    b_cd = cd
                    b_c2 = c2
                    b_eid = deid
                    b_conn = conn
                    if req_contained and cd < 1e-10:
                        break
            return b_eid, b_conn, b_cd

        beid, bconn, bcd = _scan(cands, True)
        if beid is not None:
            return beid, bconn, False, float(bcd)
        beid = None
        bconn = None
        bcd = float("inf")
        for fb in t_fb_list:
            ceid, cconn, ccd = _scan(fb, False)
            if ceid is not None and ccd < bcd:
                beid, bconn, bcd = ceid, cconn, ccd
        return beid, bconn, True, float(bcd)

    tri_unmatched = []
    tri_fallback_count = 0
    tri_host_types = {}
    for r_eid in sorted(r_tris.keys()):
        r_conn = r_tris[r_eid]
        r_coords = [r_nodes[n] for n in r_conn]
        gx = sum(c[0] for c in r_coords) / 3.0
        gy = sum(c[1] for c in r_coords) / 3.0
        beid, bconn, used_fb, bcd = _locate_host_local(gx, gy, r_conn)
        if beid is None or bconn is None:
            tri_unmatched.append(r_eid)
        else:
            tri_host_types[r_eid] = len(bconn)
            if used_fb:
                tri_fallback_count += 1
                if bcd > 0.05:
                    raise ValueError(
                        "Fail-closed: Receiver tri %d centroid (%.6f, %.6f) far outside donor domain (cd=%.6e)"
                        % (r_eid, gx, gy, bcd)
                    )

    if tri_unmatched:
        raise ValueError("Fail-closed: Unmatched receiver triangles: %s" % (tri_unmatched[:5],))

    quad_host_types = {}
    if return_audit:
        for r_eid in sorted(r_quads.keys()):
            r_conn = r_quads[r_eid]
            r_coords = [r_nodes[n] for n in r_conn]
            for gp_idx, (r_xi, r_eta) in enumerate(QUAD_GP_LOCAL, start=1):
                N_r = quad_nodal_shape_functions(r_xi, r_eta)
                gx = sum(N_r[i] * r_coords[i][0] for i in range(4))
                gy = sum(N_r[i] * r_coords[i][1] for i in range(4))
                _, bconn, _, _ = _locate_host_local(gx, gy, r_conn)
                quad_host_types[(r_eid, gp_idx)] = len(bconn) if bconn is not None else 0

    transferred = res["transferred_history_dict"]
    if return_audit:
        n_quad_gps = 4 * len(r_quads)
        n_tri_gps = len(r_tris)
        n_total_gps = n_quad_gps + n_tri_gps
        quad_fb = int(res["exceptional_mapping_count"])
        total_fb = quad_fb + tri_fallback_count
        audit = {
            "operator": "package_local_fail_closed_isoparametric_gp_transfer",
            "shared_engine_path": "scripts/state_transfer/isoparametric_gp_transfer.py",
            "n_quad_gps": n_quad_gps,
            "n_tri_gps": n_tri_gps,
            "n_total_gps": n_total_gps,
            "quad_fallback_count": quad_fb,
            "tri_fallback_count": tri_fallback_count,
            "fallback_total_count": total_fb,
            "gp_coverage_pct": (100.0 * (n_total_gps - total_fb) / n_total_gps) if n_total_gps else 100.0,
            "extrapolation_count": int(res["extrapolation_count"]),
            "clamped_count": int(res["clamped_count"]),
            "negative_prevented_count": int(res["negative_prevented_count"]),
            "max_extrapolation_distance": float(res["max_extrapolation_distance"]),
            "quad_host_types": quad_host_types,
            "tri_host_types": tri_host_types,
        }
        return transferred, audit

    return transferred
'''


def build_patched_orchestrator_source(base_orch_path: Path) -> str:
    """Create the isolated package-local patched orchestrator via exact verified replacement."""
    src = base_orch_path.read_text(encoding="utf-8").replace("\r\n", "\n")

    start_marker = 'def transfer_gp_history(donor_mesh, donor_history_dict, receiver_mesh, limiter_mode="convex_clamp",'
    end_marker = '\ndef assemble_coupled_deck(receiver_phys_inp, out_deck_path, recip_d, recip_h_gp, donor_u2, target_u2,'

    i_start = src.find(start_marker)
    i_end = src.find(end_marker)
    if i_start < 0 or i_end < 0 or i_end <= i_start:
        raise RuntimeError("Could not locate exact transfer_gp_history block in base Case 3 orchestrator.")

    header_banner = (
        "# -*- coding: utf-8 -*-\n"
        "# ISOLATED PACKAGE-LOCAL TEST COPY FOR METHOD C CASE 3 STAGE C (C48 -> C49)\n"
        "# derived_from: models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py\n"
        "# derived_from_sha256: 9DDE7BB884DF2D822F675BB763A498DF9597F86E37A04366C081D5608FA7AA7D\n"
        "# modification_scope: ONLY transfer_gp_history() replaced with fail-closed wrapper around\n"
        "#   unmodified scripts/state_transfer/isoparametric_gp_transfer.py (SHA 6B421EB1...), plus\n"
        "#   deterministic UTF-8 LF write in assemble_coupled_deck(). Zero shared-engine or UEL edits.\n"
    )
    if src.startswith("# -*- coding: utf-8 -*-\n"):
        src_body = src[len("# -*- coding: utf-8 -*-\n"):]
    else:
        src_body = src

    # Recompute markers on src_body
    i_start = src_body.find(start_marker)
    i_end = src_body.find(end_marker)
    assert i_start >= 0 and i_end > i_start

    patched = header_banner + src_body[:i_start] + PATCHED_TRANSFER_GP_HISTORY_BLOCK + "\n" + src_body[i_end:]

    old_open = '    with open(out_deck_path, "w") as out:\n'
    new_open = '    with open(out_deck_path, "w", encoding="utf-8", newline="\\n") as out:\n'
    if patched.count(old_open) != 1:
        raise RuntimeError(f"Expected exactly 1 assemble_coupled_deck open() call, found {patched.count(old_open)}")
    patched = patched.replace(old_open, new_open, 1)
    return patched


def _load_module_no_bytecode(path: Path, name: str):
    prev = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location(name, str(path))
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Could not create module spec for {path}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = prev


def _divergence_stats(arr_a: np.ndarray, arr_b: np.ndarray) -> Dict[str, Any]:
    if arr_a.size == 0:
        return {
            "count": 0,
            "max_abs_diff_mpa": 0.0,
            "mae_mpa": 0.0,
            "rms_diff_mpa": 0.0,
            "count_gt_1e12": 0,
            "count_gt_1e4": 0,
            "count_gt_1e0": 0,
            "max_patched_mpa": 0.0,
            "max_legacy_mpa": 0.0,
        }
    diff = np.abs(arr_a - arr_b)
    return {
        "count": int(arr_a.size),
        "max_abs_diff_mpa": float(np.max(diff)),
        "mae_mpa": float(np.mean(diff)),
        "rms_diff_mpa": float(np.sqrt(np.mean(diff ** 2))),
        "count_gt_1e12": int(np.sum(diff > 1e-12)),
        "count_gt_1e4": int(np.sum(diff > 1e-4)),
        "count_gt_1e0": int(np.sum(diff > 1.0)),
        "max_patched_mpa": float(np.max(arr_a)),
        "max_legacy_mpa": float(np.max(arr_b)),
    }


def _render_run_datacheck_sh() -> str:
    return "\n".join([
        "#!/bin/bash",
        "set -euo pipefail",
        'RUN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"',
        'cd "${RUN_DIR}"',
        "",
        "if ! type module >/dev/null 2>&1; then",
        "    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true",
        "fi",
        "module purge",
        "module load gcc/11.4.0 intel/2024.2.0 abaqus/2023",
        "command -v ifort",
        "",
        'DC_NAME="M1_MC_C3_STAGEC_C49_DC"',
        f'INP_NAME="{DECK_FILENAME}"',
        'echo "=== Running Stage C C48->C49 Datacheck (${DC_NAME}) ==="',
        'abaqus job="${DC_NAME}" user=f42_mixed_uel.for input="${INP_NAME}" cpus=1 memory="8 gb" datacheck interactive > "${DC_NAME}.stdout.txt" 2>&1',
        'test -f "${DC_NAME}.dat"',
        'grep -q \'THE ANALYSIS HAS COMPLETED SUCCESSFULLY\' "${DC_NAME}.dat" || grep -q \'ANALYSIS DATACHECK COMPLETE\' "${DC_NAME}.dat"',
        'if grep -q \'\\*\\*\\*ERROR\' "${DC_NAME}.dat"; then',
        '    echo "${DC_NAME}: DATACHECK_ERROR"',
        "    exit 66",
        "fi",
        'echo "${DC_NAME}: AUTHENTIC_DATACHECK_PASS"',
        "",
    ])


def _render_pbs_script() -> str:
    return "\n".join([
        "#!/bin/bash",
        f"#PBS -N {JOB_ID}",
        "#PBS -l select=1:ncpus=1:mem=16gb",
        "#PBS -l walltime=04:00:00",
        "#PBS -q entry_imfdfkmq",
        "#PBS -j oe",
        "#PBS -r n",
        f"#PBS -o {REMOTE_RUN_DIR}/pbs_execution.log",
        "#PBS -m abe",
        f"#PBS -M {NOTIFICATION_EMAIL}",
        "",
        "set -euo pipefail",
        f'RUN_DIR="{REMOTE_RUN_DIR}"',
        'cd "${RUN_DIR}"',
        "",
        f'export JOB_NAME="{JOB_ID}"',
        'export NOTIFICATION_CONFIG="${NOTIFICATION_CONFIG:-${HOME}/.config/adaptive-remeshing/notifications.env}"',
        'source "${RUN_DIR}/job_notifications.sh"',
        "notification_load_config",
        "notification_install_terminal_trap",
        "notify_start",
        "",
        "if ! type module >/dev/null 2>&1; then",
        "    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true",
        "fi",
        "module purge",
        "module load gcc/11.4.0 intel/2024.2.0 abaqus/2023",
        "command -v ifort",
        "",
        'SOLVE_JOB="PK_METHOD_C_CASE3_STAGE_C_C49_PATCHED"',
        f'INP_NAME="{DECK_FILENAME}"',
        'USER_SUB="f42_mixed_uel.for"',
        "",
        'test ! -e "${SOLVE_JOB}.lck"',
        "",
        'echo "Starting Stage C C48->C49 Single-Remesh Triangle GP Fix Diagnostic (1 CPU serial)..."',
        'abaqus job="${SOLVE_JOB}" input="${INP_NAME}" user="${USER_SUB}" cpus=1 memory="12 gb" interactive',
        "EXIT_CODE=$?",
        "",
        'if [ -f "uel_energy_balance.csv" ]; then',
        '    cp -p "uel_energy_balance.csv" "${SOLVE_JOB}_uel_energy_balance.csv"',
        "fi",
        "",
        'echo "Stage C C48->C49 finished with Exit Code: ${EXIT_CODE}"',
        "exit ${EXIT_CODE}",
        "",
    ])


def _render_smoke_import_py() -> str:
    return "\n".join([
        "#!/usr/bin/env python3",
        "# -*- coding: utf-8 -*-",
        '"""Offline smoke check for isolated Stage C C48->C49 package (zero solver calls)."""',
        "",
        "import hashlib",
        "import importlib.util",
        "import sys",
        "from pathlib import Path",
        "",
        "PKG_DIR = Path(__file__).resolve().parent",
        "REPO_ROOT = PKG_DIR.parents[2]",
        "if str(REPO_ROOT) not in sys.path:",
        "    sys.path.insert(0, str(REPO_ROOT))",
        "",
        f'EXPECTED_UEL_SHA = "{FROZEN_UEL_290_SHA}"',
        'EXPECTED_SHARED_ISO_SHA = "6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1"',
        "",
        "def sha256_file(p: Path) -> str:",
        "    return hashlib.sha256(p.read_bytes()).hexdigest().upper()",
        "",
        "def main() -> int:",
        '    assert sha256_file(PKG_DIR / "f42_mixed_uel.for") == EXPECTED_UEL_SHA',
        '    iso_path = REPO_ROOT / "scripts/state_transfer/isoparametric_gp_transfer.py"',
        "    assert sha256_file(iso_path) == EXPECTED_SHARED_ISO_SHA",
        f'    orch_path = PKG_DIR / "{ORCH_FILENAME}"',
        '    spec = importlib.util.spec_from_file_location("stage_c_orch_smoke", str(orch_path))',
        "    mod = importlib.util.module_from_spec(spec)",
        "    spec.loader.exec_module(mod)",
        "",
        "    # T1 quick check: 1-GP donor tri -> receiver quad (must recover 12.5, not 12.5/3)",
        '    d_m = {"nodes": {1: (0.0, 0.0), 2: (2.0, 0.0), 3: (0.0, 2.0)}, "quads": {}, "tris": {1: [1, 2, 3]}}',
        '    r_m = {"nodes": {1: (0.1, 0.1), 2: (0.6, 0.1), 3: (0.6, 0.6), 4: (0.1, 0.6)}, "quads": {10: [1, 2, 3, 4]}, "tris": {}}',
        "    out = mod.transfer_gp_history(d_m, {(1, 1): 12.5}, r_m, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)",
        "    assert max(abs(out[(10, g)] - 12.5) for g in range(1, 5)) <= 1e-14",
        "",
        "    # T5 quick fail-closed check: missing donor tri key raises KeyError",
        "    raised = False",
        "    try:",
        "        mod.transfer_gp_history(d_m, {}, r_m, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)",
        "    except KeyError:",
        "        raised = True",
        "    assert raised",
        '    print("STAGE_C_C48_C49_SMOKE_IMPORT_PASS")',
        "    return 0",
        "",
        'if __name__ == "__main__":',
        "    raise SystemExit(main())",
        "",
    ])


def run_stage_a_on_patched_orchestrator(patched_mod: Any, legacy_mod: Any) -> Dict[str, Any]:
    """Run synthetic T1-T6 verification directly on the isolated package-local patched orchestrator."""
    from scripts.state_transfer.isoparametric_gp_transfer import QUAD_GP_LOCAL, quad_nodal_shape_functions

    # T1: 1-GP donor tri -> receiver quad
    m_t1_d = {"nodes": {1: (0.0, 0.0), 2: (2.0, 0.0), 3: (0.0, 2.0)}, "quads": {}, "tris": {1: [1, 2, 3]}}
    m_t1_r = {"nodes": {1: (0.1, 0.1), 2: (0.6, 0.1), 3: (0.6, 0.6), 4: (0.1, 0.6)}, "quads": {10: [1, 2, 3, 4]}, "tris": {}}
    h_t1 = {(1, 1): 12.5}
    t1_p = patched_mod.transfer_gp_history(m_t1_d, h_t1, m_t1_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    t1_l = legacy_mod.transfer_gp_history(m_t1_d, h_t1, m_t1_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    t1_p_err = max(abs(t1_p[(10, g)] - 12.5) for g in range(1, 5))
    t1_l_vals = [t1_l[(10, g)] for g in range(1, 5)]

    # T2: 4-GP linear donor quad -> off-centroid receiver tri
    m_t2_d = {"nodes": {1: (0.0, 0.0), 2: (2.0, 0.0), 3: (2.0, 2.0), 4: (0.0, 2.0)}, "quads": {1: [1, 2, 3, 4]}, "tris": {}}
    h_fn = lambda x, y: 1.5 + 4.0 * x + 6.0 * y
    h_t2 = {}
    for gi, (xi, eta) in enumerate(QUAD_GP_LOCAL, start=1):
        N = quad_nodal_shape_functions(xi, eta)
        gx = sum(N[i] * m_t2_d["nodes"][i + 1][0] for i in range(4))
        gy = sum(N[i] * m_t2_d["nodes"][i + 1][1] for i in range(4))
        h_t2[(1, gi)] = h_fn(gx, gy)
    m_t2_r = {"nodes": {1: (1.2, 1.3), 2: (1.8, 1.3), 3: (1.5, 1.9)}, "quads": {}, "tris": {20: [1, 2, 3]}}
    t2_exact = h_fn((1.2 + 1.8 + 1.5) / 3.0, (1.3 + 1.3 + 1.9) / 3.0)
    t2_p = patched_mod.transfer_gp_history(m_t2_d, h_t2, m_t2_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)[(20, 1)]
    t2_l = legacy_mod.transfer_gp_history(m_t2_d, h_t2, m_t2_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)[(20, 1)]

    # T3: Tri -> Tri congruent + shifted
    m_t3_same = {"nodes": {1: (0.0, 0.0), 2: (2.0, 0.0), 3: (0.0, 2.0)}, "quads": {}, "tris": {1: [1, 2, 3]}}
    m_t3_shift = {"nodes": {1: (0.1, 0.1), 2: (0.9, 0.1), 3: (0.1, 0.9)}, "quads": {}, "tris": {30: [1, 2, 3]}}
    t3_same = patched_mod.transfer_gp_history(m_t1_d, h_t1, m_t3_same, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)[(1, 1)]
    t3_shift = patched_mod.transfer_gp_history(m_t1_d, h_t1, m_t3_shift, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)[(30, 1)]
    t3_leg = legacy_mod.transfer_gp_history(m_t1_d, h_t1, m_t3_shift, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)[(30, 1)]

    # T4: Slit flank separation across y=70.0, x<=10.0
    m_t4_d = {
        "nodes": {
            1: (0.0, 70.0), 2: (5.0, 70.0), 3: (5.0, 71.0), 4: (0.0, 71.0),
            5: (0.0, 69.0), 6: (5.0, 69.0), 7: (5.0, 70.0), 8: (0.0, 70.0),
        },
        "quads": {},
        "tris": {1: [1, 2, 3], 2: [1, 3, 4], 3: [5, 6, 7], 4: [5, 7, 8]},
    }
    h_t4 = {(1, 1): 20.0, (2, 1): 20.0, (3, 1): 0.5, (4, 1): 0.5}
    m_t4_r = {
        "nodes": {
            1: (0.5, 70.0), 2: (2.5, 70.0), 3: (2.5, 70.8), 4: (0.5, 70.8),
            5: (0.5, 69.2), 6: (2.5, 69.2), 7: (2.5, 70.0), 8: (0.5, 70.0),
            9: (2.5, 70.0), 10: (4.5, 70.0), 11: (3.5, 70.6),
            12: (2.5, 70.0), 13: (4.5, 70.0), 14: (3.5, 69.4),
        },
        "quads": {10: [1, 2, 3, 4], 11: [5, 6, 7, 8]},
        "tris": {12: [9, 10, 11], 13: [12, 13, 14]},
    }
    t4_p = patched_mod.transfer_gp_history(m_t4_d, h_t4, m_t4_r, slit_y=70.0, slit_a0=10.0, bin_size=1.0)
    t4_up = [t4_p[(10, g)] for g in range(1, 5)] + [t4_p[(12, 1)]]
    t4_lo = [t4_p[(11, g)] for g in range(1, 5)] + [t4_p[(13, 1)]]
    t4_leak = max([abs(v - 20.0) for v in t4_up] + [abs(v - 0.5) for v in t4_lo])

    # T5: Fail-closed missing tri key (both quad & tri receivers), out-of-bbox same-flank fallback, far-outside ValueError
    missing_quad_raises = False
    try:
        patched_mod.transfer_gp_history(m_t1_d, {}, m_t1_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    except KeyError:
        missing_quad_raises = True

    missing_tri_raises = False
    try:
        patched_mod.transfer_gp_history(m_t1_d, {}, m_t3_same, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    except KeyError:
        missing_tri_raises = True

    m_t5_d = {"nodes": {1: (0.0, 70.0), 2: (1.0, 70.0), 3: (1.0, 71.0), 4: (0.0, 71.0)}, "quads": {1: [1, 2, 3, 4]}, "tris": {}}
    h_t5 = {(1, 1): 4.0, (1, 2): 8.0, (1, 3): 8.0, (1, 4): 4.0}
    m_t5_r = {
        "nodes": {
            1: (1.01, 70.1), 2: (1.02, 70.1), 3: (1.02, 70.9), 4: (1.01, 70.9),
            5: (1.005, 70.2), 6: (1.025, 70.2), 7: (1.015, 70.8),
        },
        "quads": {10: [1, 2, 3, 4]},
        "tris": {11: [5, 6, 7]},
    }
    t5_fb_vals, t5_fb_audit = patched_mod.transfer_gp_history(
        m_t5_d, h_t5, m_t5_r, slit_y=70.0, slit_a0=0.5, bin_size=0.5, return_audit=True
    )
    t5_leg_vals = legacy_mod.transfer_gp_history(m_t5_d, h_t5, m_t5_r, slit_y=70.0, slit_a0=0.5, bin_size=0.5)

    m_t5_far_tri = {"nodes": {1: (1.5, 70.1), 2: (1.6, 70.1), 3: (1.55, 70.9)}, "quads": {}, "tris": {12: [1, 2, 3]}}
    far_tri_raises = False
    try:
        patched_mod.transfer_gp_history(m_t5_d, h_t5, m_t5_far_tri, slit_y=70.0, slit_a0=0.5, bin_size=0.5)
    except ValueError:
        far_tri_raises = True

    # T6: Convex clamp bounds
    h_t6_d = {(1, 1): 0.0, (1, 2): 10.0, (1, 3): 0.0, (1, 4): 0.0}
    m_t6_r = {
        "nodes": {
            1: (0.85, 70.02), 2: (0.98, 70.02), 3: (0.98, 70.15), 4: (0.85, 70.15),
            5: (0.02, 70.02), 6: (0.12, 70.02), 7: (0.05, 70.12),
        },
        "quads": {10: [1, 2, 3, 4]},
        "tris": {11: [5, 6, 7]},
    }
    t6_p = patched_mod.transfer_gp_history(m_t5_d, h_t6_d, m_t6_r, slit_y=-10.0, slit_a0=-10.0, bin_size=0.5)
    t6_vals = list(t6_p.values())

    return {
        "T1_tri_to_quad": {
            "passed": bool(t1_p_err <= 1e-14 and abs(t1_l_vals[0] - 12.5 / 3.0) <= 1e-12),
            "patched_max_abs_err_mpa": float(t1_p_err),
            "legacy_h_mpa": float(t1_l_vals[0]),
        },
        "T2_quad_to_tri": {
            "passed": bool(abs(t2_p - t2_exact) <= 1e-12 and abs(t2_l - t2_exact) > 1.0),
            "exact_h_mpa": float(t2_exact),
            "patched_h_mpa": float(t2_p),
            "patched_abs_err_mpa": float(abs(t2_p - t2_exact)),
            "legacy_unweighted_mean_mpa": float(t2_l),
        },
        "T3_tri_to_tri": {
            "passed": bool(
                abs(t3_same - 12.5) <= 1e-14
                and abs(t3_shift - 12.5) <= 1e-14
                and abs(t3_leg - 12.5 / 3.0) <= 1e-12
            ),
            "same_mesh_err_mpa": float(abs(t3_same - 12.5)),
            "shifted_mesh_err_mpa": float(abs(t3_shift - 12.5)),
            "legacy_shifted_h_mpa": float(t3_leg),
        },
        "T4_slit_flank_separation": {
            "passed": bool(t4_leak <= 1e-14),
            "max_cross_flank_err_mpa": float(t4_leak),
        },
        "T5_fail_closed_and_fallback": {
            "passed": bool(
                missing_quad_raises
                and missing_tri_raises
                and far_tri_raises
                and t5_fb_audit["quad_fallback_count"] == 4
                and t5_fb_audit["tri_fallback_count"] == 1
                and all(v > 0.0 for v in t5_fb_vals.values())
                and all(v == 0.0 for v in t5_leg_vals.values())
            ),
            "missing_quad_raises_keyerror": missing_quad_raises,
            "missing_tri_raises_keyerror": missing_tri_raises,
            "far_outside_tri_raises_valueerror": far_tri_raises,
            "quad_fallback_count": int(t5_fb_audit["quad_fallback_count"]),
            "tri_fallback_count": int(t5_fb_audit["tri_fallback_count"]),
            "legacy_outside_bbox_all_zero": all(v == 0.0 for v in t5_leg_vals.values()),
        },
        "T6_convex_clamp_bounds": {
            "passed": bool(min(t6_vals) >= 0.0 and max(t6_vals) <= 10.0 + 1e-14),
            "min_h_mpa": float(min(t6_vals)),
            "max_h_mpa": float(max(t6_vals)),
        },
    }


def _compare_decks_single_variable(patched_deck_path: Path, legacy_deck_path: Path) -> Dict[str, Any]:
    """Prove that the patched deck differs from the legacy-assembled deck ONLY inside *INITIAL CONDITIONS, TYPE=SOLUTION."""
    p_lines = patched_deck_path.read_text(encoding="utf-8").splitlines()
    l_lines = legacy_deck_path.read_text(encoding="utf-8").splitlines()
    if len(p_lines) != len(l_lines):
        raise ValueError(f"Deck line count mismatch: patched={len(p_lines)} legacy={len(l_lines)}")

    in_ic = False
    non_ic_diffs = 0
    ic_diffs = 0
    for pl, ll in zip(p_lines, l_lines):
        if pl.startswith("*"):
            in_ic = pl.strip().upper().startswith("*INITIAL CONDITIONS, TYPE=SOLUTION")
            if pl != ll:
                non_ic_diffs += 1
            continue
        if pl != ll:
            if in_ic:
                ic_diffs += 1
            else:
                non_ic_diffs += 1

    return {
        "total_lines": len(p_lines),
        "non_ic_line_differences": non_ic_diffs,
        "ic_solution_line_differences": ic_diffs,
        "strictly_single_variable_ic_only_diff": bool(non_ic_diffs == 0 and ic_diffs > 0),
    }


def build_package(
    out_dir: Path = PKG_DIR,
    audit_json_path: Optional[Path] = DEFAULT_AUDIT_JSON,
    include_regression_checks: bool = True,
) -> Dict[str, Any]:
    verified_sources = verify_pinned_sources()
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Generate isolated package-local patched orchestrator
    patched_orch_src = build_patched_orchestrator_source(SOURCE_PATHS["c3_orch_290_base"][0])
    patched_orch_path = out_dir / ORCH_FILENAME
    write_lf_text(patched_orch_path, patched_orch_src)

    # 2. Copy frozen UEL and dual-channel notifications helper bitwise
    uel_bytes = SOURCE_PATHS["frozen_uel_case3"][0].read_bytes()
    assert sha256_bytes(uel_bytes) == FROZEN_UEL_290_SHA
    (out_dir / "f42_mixed_uel.for").write_bytes(uel_bytes)

    notif_bytes = SOURCE_PATHS["job_notifications_sh"][0].read_bytes()
    (out_dir / "job_notifications.sh").write_bytes(notif_bytes)

    # 3. Write datacheck, PBS, and smoke scripts (LF)
    write_lf_text(out_dir / "run_datacheck.sh", _render_run_datacheck_sh())
    write_lf_text(out_dir / PBS_FILENAME, _render_pbs_script())
    write_lf_text(out_dir / "smoke_import.py", _render_smoke_import_py())

    # 4. Load both unmodified legacy orchestrator and isolated package-local patched orchestrator
    legacy_mod = _load_module_no_bytecode(SOURCE_PATHS["c3_orch_290_base"][0], "c3_orch_legacy_ref")
    patched_mod = _load_module_no_bytecode(patched_orch_path, "c3_orch_stage_c_patched")

    # 5. Parse committed C48 donor & C49 receiver meshes and load C48 causal donor state
    d_inp = SOURCE_PATHS["c48_donor_phys_inp"][0]
    r_inp = SOURCE_PATHS["c49_receiver_phys_inp"][0]
    d_state_path = SOURCE_PATHS["c48_donor_state_json"][0]

    d_mesh = patched_mod.parse_physical_inp(str(d_inp))
    r_mesh = patched_mod.parse_physical_inp(str(r_inp))
    d_state = json.loads(d_state_path.read_text(encoding="utf-8"))
    _, d_h_norm = normalize_donor_fields(d_state["d_nodal"], d_state["h_gp"])

    # Nodal transfer (identical between legacy and patched orchestrators)
    _, recip_d = patched_mod.transfer_nodal_fields(
        donor_mesh=d_mesh,
        donor_u=d_state["u_nodal"],
        donor_d=d_state["d_nodal"],
        receiver_mesh=r_mesh,
        slit_y=SLIT_Y_MM,
        slit_a0=SLIT_A0_MM,
        bin_size=BIN_SIZE_MM,
    )

    # Patched history transfer with audit
    patched_h_gp, transfer_audit = patched_mod.transfer_gp_history(
        donor_mesh=d_mesh,
        donor_history_dict=d_state["h_gp"],
        receiver_mesh=r_mesh,
        limiter_mode="convex_clamp",
        slit_y=SLIT_Y_MM,
        slit_a0=SLIT_A0_MM,
        bin_size=BIN_SIZE_MM,
        return_audit=True,
    )

    # Legacy history transfer (for single-variable isolation & per-family attribution)
    legacy_h_gp = legacy_mod.transfer_gp_history(
        donor_mesh=d_mesh,
        donor_history_dict=d_state["h_gp"],
        receiver_mesh=r_mesh,
        limiter_mode="convex_clamp",
        slit_y=SLIT_Y_MM,
        slit_a0=SLIT_A0_MM,
        bin_size=BIN_SIZE_MM,
    )

    # Assemble patched Stage C C48 -> C49 coupled deck
    patched_deck_path = out_dir / DECK_FILENAME
    patched_mod.assemble_coupled_deck(
        receiver_phys_inp=str(r_inp),
        out_deck_path=str(patched_deck_path),
        recip_d=recip_d,
        recip_h_gp=patched_h_gp,
        donor_u2=DONOR_U2_MM,
        target_u2=TARGET_U2_MM,
        cycle_idx=CYCLE_IDX,
        l0=BENCHMARK_L0_MM,
        Gc=BENCHMARK_GC_KN_MM,
        E_GPa=BENCHMARK_E_GPA,
        nu=BENCHMARK_NU,
        k_res=BENCHMARK_K_RES,
    )

    # Assemble ephemeral legacy deck in temp dir to prove single-variable IC-only diff
    with tempfile.TemporaryDirectory() as tmpd:
        tmp_leg_deck = Path(tmpd) / "legacy_c49.inp"
        patched_mod.assemble_coupled_deck(
            receiver_phys_inp=str(r_inp),
            out_deck_path=str(tmp_leg_deck),
            recip_d=recip_d,
            recip_h_gp=legacy_h_gp,
            donor_u2=DONOR_U2_MM,
            target_u2=TARGET_U2_MM,
            cycle_idx=CYCLE_IDX,
            l0=BENCHMARK_L0_MM,
            Gc=BENCHMARK_GC_KN_MM,
            E_GPa=BENCHMARK_E_GPA,
            nu=BENCHMARK_NU,
            k_res=BENCHMARK_K_RES,
        )
        deck_isolation_diff = _compare_decks_single_variable(patched_deck_path, tmp_leg_deck)

    # Parse back written patched deck ICs to confirm %14.7e round-trip accuracy
    parsed_patched_deck = parse_inp_with_ic(patched_deck_path)
    ic_svars = parsed_patched_deck["ic_svars"]
    r_nodes = r_mesh["nodes"]
    d_nodes = d_mesh["nodes"]
    r_quads = r_mesh["quads"]
    r_tris = r_mesh["tris"]
    quad_host_types = transfer_audit["quad_host_types"]
    tri_host_types = transfer_audit["tri_host_types"]

    q_p, q_l, q_w, q_ic = [], [], [], []
    q_tri_p, q_tri_l = [], []
    q_quad_p, q_quad_l = [], []
    for eid in sorted(r_quads.keys()):
        area = poly_area([r_nodes[n] for n in r_quads[eid]])
        sv = ic_svars[eid]
        for gp_i in range(1, 5):
            vp = patched_h_gp[(eid, gp_i)]
            vl = legacy_h_gp[(eid, gp_i)]
            q_p.append(vp)
            q_l.append(vl)
            q_w.append(0.25 * area)
            q_ic.append(sv[7 + gp_i])  # SVARs 9..12 (0-based 8..11)
            ht = quad_host_types.get((eid, gp_i), 0)
            if ht == 3:
                q_tri_p.append(vp)
                q_tri_l.append(vl)
            elif ht == 4:
                q_quad_p.append(vp)
                q_quad_l.append(vl)

    t_p, t_l, t_w, t_ic = [], [], [], []
    t_tri_p, t_tri_l = [], []
    t_quad_p, t_quad_l = [], []
    for eid in sorted(r_tris.keys()):
        area = poly_area([r_nodes[n] for n in r_tris[eid]])
        sv = ic_svars[eid]
        vp = patched_h_gp[(eid, 1)]
        vl = legacy_h_gp[(eid, 1)]
        t_p.append(vp)
        t_l.append(vl)
        t_w.append(area)
        t_ic.append(sv[6])  # SVAR 7 (0-based 6)
        ht = tri_host_types.get(eid, 0)
        if ht == 3:
            t_tri_p.append(vp)
            t_tri_l.append(vl)
        elif ht == 4:
            t_quad_p.append(vp)
            t_quad_l.append(vl)

    q_p_a, q_l_a, q_w_a, q_ic_a = map(lambda x: np.asarray(x, dtype=np.float64), (q_p, q_l, q_w, q_ic))
    t_p_a, t_l_a, t_w_a, t_ic_a = map(lambda x: np.asarray(x, dtype=np.float64), (t_p, t_l, t_w, t_ic))
    all_p_a = np.concatenate([q_p_a, t_p_a])
    all_l_a = np.concatenate([q_l_a, t_l_a])

    # Donor integrals
    d_quad_int = sum(
        poly_area([d_nodes[n] for n in conn]) * (sum(d_h_norm[(eid, k)] for k in range(1, 5)) / 4.0)
        for eid, conn in d_mesh["quads"].items()
    )
    d_tri_int = sum(
        poly_area([d_nodes[n] for n in conn]) * d_h_norm[(eid, 1) if (eid, 1) in d_h_norm else (eid, 0)]
        for eid, conn in d_mesh["tris"].items()
    )
    d_tot_int = d_quad_int + d_tri_int

    p_quad_int = float(np.sum(q_w_a * q_p_a))
    p_tri_int = float(np.sum(t_w_a * t_p_a))
    p_tot_int = p_quad_int + p_tri_int

    l_quad_int = float(np.sum(q_w_a * q_l_a))
    l_tri_int = float(np.sum(t_w_a * t_l_a))
    l_tot_int = l_quad_int + l_tri_int

    efrac_d_init = compute_initial_efrac_from_nodal_d(r_mesh, recip_d, BENCHMARK_GC_KN_MM, BENCHMARK_L0_MM)

    per_family = {
        "all_gps": _divergence_stats(all_p_a, all_l_a),
        "receiver_quads_all": _divergence_stats(q_p_a, q_l_a),
        "receiver_quads_from_donor_tris_H1_over_3": _divergence_stats(
            np.asarray(q_tri_p, dtype=np.float64), np.asarray(q_tri_l, dtype=np.float64)
        ),
        "receiver_quads_from_donor_quads": _divergence_stats(
            np.asarray(q_quad_p, dtype=np.float64), np.asarray(q_quad_l, dtype=np.float64)
        ),
        "receiver_tris_all": _divergence_stats(t_p_a, t_l_a),
        "receiver_tris_from_donor_tris_H1_over_3": _divergence_stats(
            np.asarray(t_tri_p, dtype=np.float64), np.asarray(t_tri_l, dtype=np.float64)
        ),
        "receiver_tris_from_donor_quads_mean_vs_bilinear": _divergence_stats(
            np.asarray(t_quad_p, dtype=np.float64), np.asarray(t_quad_l, dtype=np.float64)
        ),
    }

    reconstructed_integrals = {
        "donor_int_h_total_kN": float(d_tot_int),
        "donor_int_h_quads_kN": float(d_quad_int),
        "donor_int_h_tris_kN": float(d_tri_int),
        "legacy_int_h_total_kN": float(l_tot_int),
        "legacy_int_h_quads_kN": float(l_quad_int),
        "legacy_int_h_tris_kN": float(l_tri_int),
        "legacy_vs_donor_int_h_delta_pct": float(100.0 * (l_tot_int - d_tot_int) / d_tot_int),
        "patched_int_h_total_kN": float(p_tot_int),
        "patched_int_h_quads_kN": float(p_quad_int),
        "patched_int_h_tris_kN": float(p_tri_int),
        "patched_vs_donor_int_h_delta_pct": float(100.0 * (p_tot_int - d_tot_int) / d_tot_int),
        "patched_vs_legacy_int_h_tri_delta_pct": float(100.0 * (p_tri_int - l_tri_int) / l_tri_int),
        "reconstructed_initial_efrac_from_d_kNmm": float(efrac_d_init),
    }

    deck_ic_roundtrip = {
        "quad_ic_vs_patched_max_mpa": float(np.max(np.abs(q_ic_a - q_p_a))),
        "tri_ic_vs_patched_max_mpa": float(np.max(np.abs(t_ic_a - t_p_a))),
        "quad_ic_vs_legacy_max_mpa": float(np.max(np.abs(q_ic_a - q_l_a))),
        "tri_ic_vs_legacy_max_mpa": float(np.max(np.abs(t_ic_a - t_l_a))),
    }

    # Optional local historical CYCLE49.inp comparison (explicitly tagged local_only_not_committed_to_git)
    local_c49_check: Dict[str, Any] = {
        "present_locally": False,
        "provenance": "local_only_not_committed_to_git",
    }
    if OPTIONAL_LOCAL_C49_INP.is_file():
        loc_m = parse_inp_with_ic(OPTIONAL_LOCAL_C49_INP)
        loc_sv = loc_m["ic_svars"]
        loc_q = np.asarray([loc_sv[eid][7 + g] for eid in sorted(r_quads.keys()) for g in range(1, 5)], dtype=np.float64)
        loc_t = np.asarray([loc_sv[eid][6] for eid in sorted(r_tris.keys())], dtype=np.float64)
        local_c49_check = {
            "present_locally": True,
            "provenance": "local_only_not_committed_to_git",
            "local_path": str(OPTIONAL_LOCAL_C49_INP),
            "sha256": sha256_file(OPTIONAL_LOCAL_C49_INP),
            "quad_local_ic_vs_legacy_max_mpa": float(np.max(np.abs(loc_q - q_l_a))),
            "tri_local_ic_vs_legacy_max_mpa": float(np.max(np.abs(loc_t - t_l_a))),
            "quad_local_ic_vs_patched_max_mpa": float(np.max(np.abs(loc_q - q_p_a))),
            "tri_local_ic_vs_patched_max_mpa": float(np.max(np.abs(loc_t - t_p_a))),
        }

    # Stage A synthetic T1-T6 on the isolated package-local patched orchestrator
    stage_a_patched = run_stage_a_on_patched_orchestrator(patched_mod, legacy_mod)

    # Regression scope checks (Package 171 R12 bitwise + Case 1/2/5 isolation)
    pkg171_reg = verify_package171_r12_bitwise() if include_regression_checks else None
    case125_iso = verify_case125_isolation() if include_regression_checks else None

    # 6. Build deterministic PACKAGE_MANIFEST.json (covering all content files before auth manifest)
    content_filenames = sorted([
        DECK_FILENAME,
        ORCH_FILENAME,
        "f42_mixed_uel.for",
        "job_notifications.sh",
        "run_datacheck.sh",
        "smoke_import.py",
        PBS_FILENAME,
    ])
    content_files_meta = {
        fname: {
            "bytes": (out_dir / fname).stat().st_size,
            "sha256": sha256_file(out_dir / fname),
        }
        for fname in content_filenames
    }

    pkg_manifest = {
        "package_id": "296_method_c_case3_stage_c_c48_c49_tri_gp_fix_r1",
        "task_id": "METHOD-C-CASE3-STAGE-C-C48-C49-TRI-GP-FIX-20261207",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "execution_status": "OFFLINE_PREPARED_ZERO_SOLVER_ZERO_DATACHECK_ZERO_PBS_HPC_MAINTENANCE_BLOCKED",
        "causal_evidence_status": "PLANNED (offline isolated package & verification only; HPC login node 139.20.68.154 unreachable due to urgent security maintenance)",
        "shared_engines_modified": False,
        "frozen_uel_modified": False,
        "legacy_case3_orchestrators_modified": False,
        "prior_packages_modified": False,
        "derived_from": {
            "orchestrator": "models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py",
            "orchestrator_sha256": verified_sources["c3_orch_290_base"],
            "shared_isoparametric_engine": "scripts/state_transfer/isoparametric_gp_transfer.py",
            "shared_isoparametric_engine_sha256": verified_sources["isoparametric_gp_transfer"],
            "frozen_uel": "models/computational_cost_analysis/case3/method_c/f42_mixed_uel.for",
            "frozen_uel_sha256": FROZEN_UEL_290_SHA,
        },
        "causal_cutoff": {
            "transition": "phase1b C48 -> C49",
            "donor_phys_inp": "models/pandey_kumar_mode1/290_method_c_case3/phase1d_hold_force_investigation/PK_METHOD_C_CASE3_CYCLE48_PHYS.inp",
            "donor_phys_inp_sha256": verified_sources["c48_donor_phys_inp"],
            "donor_state_json": "models/pandey_kumar_mode1/290_method_c_case3/local_windows_full_run/PK_METHOD_C_CASE3_CYCLE48_state.json",
            "donor_state_json_sha256": verified_sources["c48_donor_state_json"],
            "receiver_phys_inp": "models/pandey_kumar_mode1/290_method_c_case3/phase1b_wake_preserving_validation/PK_METHOD_C_CASE3_CYCLE49_PHYS.inp",
            "receiver_phys_inp_sha256": verified_sources["c49_receiver_phys_inp"],
            "donor_u2_mm": DONOR_U2_MM,
            "target_u2_mm": TARGET_U2_MM,
            "donor_rf2_kn": DONOR_RF2_KN,
            "uses_future_frames": False,
        },
        "physical_parameters": {
            "l0_mm": BENCHMARK_L0_MM,
            "gc_kn_per_mm": BENCHMARK_GC_KN_MM,
            "E_gpa": BENCHMARK_E_GPA,
            "nu": BENCHMARK_NU,
            "k_res": BENCHMARK_K_RES,
            "slit_y_mm": SLIT_Y_MM,
            "slit_a0_mm": SLIT_A0_MM,
            "bin_size_mm": BIN_SIZE_MM,
            "limiter_mode": "convex_clamp",
        },
        "mesh_counts": {
            "donor_quads": len(d_mesh["quads"]),
            "donor_tris": len(d_mesh["tris"]),
            "donor_nodes": len(d_mesh["nodes"]),
            "receiver_quads": len(r_quads),
            "receiver_tris": len(r_tris),
            "receiver_physical_elements": len(r_quads) + len(r_tris),
            "receiver_layered_elements": 3 * (len(r_quads) + len(r_tris)),
            "receiver_nodes": len(r_nodes),
            "receiver_tri_pct": float(100.0 * len(r_tris) / (len(r_quads) + len(r_tris))),
            "n_quad_gps": int(transfer_audit["n_quad_gps"]),
            "n_tri_gps": int(transfer_audit["n_tri_gps"]),
            "n_total_gps": int(transfer_audit["n_total_gps"]),
        },
        "single_variable_deck_isolation": deck_isolation_diff,
        "transfer_audit_summary": {
            "gp_coverage_pct": transfer_audit["gp_coverage_pct"],
            "quad_fallback_count": transfer_audit["quad_fallback_count"],
            "tri_fallback_count": transfer_audit["tri_fallback_count"],
            "fallback_total_count": transfer_audit["fallback_total_count"],
            "extrapolation_count": transfer_audit["extrapolation_count"],
            "clamped_count": transfer_audit["clamped_count"],
            "negative_prevented_count": transfer_audit["negative_prevented_count"],
            "max_extrapolation_distance": transfer_audit["max_extrapolation_distance"],
            "patched_min_h_mpa": float(np.min(all_p_a)),
            "patched_max_h_mpa": float(np.max(all_p_a)),
            "donor_max_h_mpa": float(max(d_h_norm.values())),
        },
        "per_family_divergence_patched_vs_legacy": per_family,
        "reconstructed_domain_integrals": reconstructed_integrals,
        "deck_ic_roundtrip_verification": deck_ic_roundtrip,
        "legacy_c48_c49_baseline_reference": LEGACY_C48_C49_OBSERVED,
        "files": content_files_meta,
    }
    pkg_manifest_path = out_dir / "PACKAGE_MANIFEST.json"
    write_lf_text(pkg_manifest_path, json.dumps(pkg_manifest, indent=2, sort_keys=True) + "\n")

    # 7. Build mode1_execution_gate-compatible authorization/batch manifest (zero submissions)
    exact_command = (
        'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
        f'-RemoteCommand "qsub -q entry_imfdfkmq {REMOTE_RUN_DIR}/{PBS_FILENAME}"'
    )
    canonical_cmd = " ".join(exact_command.strip().split())
    command_sha256 = hashlib.sha256(canonical_cmd.encode("utf-8")).hexdigest()

    auth_files = {
        fname: sha256_file(out_dir / fname).lower()
        for fname in sorted(content_filenames + ["PACKAGE_MANIFEST.json"])
    }

    auth_manifest = {
        "acceptance": {
            JOB_ID: (
                "Single-remesh C48->C49 diagnostic comparing patched fail-closed isoparametric_gp_transfer "
                "against legacy phase1b C48->C49 baseline (RF2 -0.613%, E_frac +0.656%, E_el -0.613%, "
                "E_tot -0.056%) with per-family attribution (Quad<-Tri H1/3 718 GPs max 40.77 MPa; "
                "Tri<-Tri H1/3 13 GPs max 0.0002 MPa; Tri<-Quad bilinear 479 GPs max 10.61 MPa; "
                "Quad<-Quad 88,714 GPs max 2.94e-8 MPa; 0 fallbacks), preserving SDV1 irreversibility "
                "audit and uel_energy_balance.csv without inventing new acceptance thresholds."
            )
        },
        "adapter": "mode1-qualified-batch-v2",
        "automatic_retry": False,
        "batch_name": "MODE1_METHOD_C_CASE3_STAGE_C_C48_C49_TRI_GP_FIX_R1",
        "configuration": "MODE1_BASELINE",
        "execution_status": "OFFLINE_CANDIDATE_NOT_SUBMITTED_HPC_MAINTENANCE_BLOCKED",
        "files": auth_files,
        "hours_valid": 24,
        "jobs": [
            {
                "command": exact_command,
                "command_sha256": command_sha256,
                "cpus": 1,
                "datacheck": "M1_MC_C3_STAGEC_C49_DC.dat",
                "depends_on": [],
                "execution": "single-rank serial",
                "id": JOB_ID,
                "input": DECK_FILENAME,
                "max_submissions": 1,
                "memory_gb": 16,
                "pbs": PBS_FILENAME,
                "purpose": (
                    "Stage C single-remesh Case 3 C48->C49 diagnostic isolating the patched triangle "
                    "GP history transfer operator (fail-closed isoparametric_gp_transfer in package-local "
                    "test copy) vs legacy c3_orch.transfer_gp_history, frozen UEL CE8D5EDC unchanged, "
                    "1 CPU serial, 16 GB, 4h, entry_imfdfkmq."
                ),
                "queue": "entry_imfdfkmq",
                "walltime_hours": 4,
            }
        ],
        "max_submissions": 1,
        "remote_run_dir": REMOTE_RUN_DIR,
        "runtime_root": f"{REMOTE_RUN_DIR}/runtime",
        "scientific_predecessor_review": (
            "Authorized as bounded Stage C C48->C49 single-remesh diagnostic by Muse review "
            "HND-METHODC-TRI-GP-STAGE-AB-20261206-001 (APPROVE, master_goal_status=OPEN); "
            "NOT submitted because HPC cluster login node 139.20.68.154 is unreachable due to "
            "urgent security maintenance and this built package awaits independent review."
        ),
        "scientific_scope": "MODE1",
        "technical_stage": "MODE1_BASELINE",
    }
    auth_manifest_path = out_dir / AUTH_FILENAME
    write_lf_text(auth_manifest_path, json.dumps(auth_manifest, indent=2, sort_keys=True) + "\n")

    # 8. Assemble comprehensive audit record
    audit_record = {
        "audit_id": "METHOD-C-CASE3-STAGE-C-C48-C49-TRI-GP-PACKAGE-20261207",
        "task_id": "METHOD-C-CASE3-STAGE-C-C48-C49-TRI-GP-FIX-20261207",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "governance": {
            "hpc_submissions": 0,
            "solver_runs": 0,
            "datachecks_executed": 0,
            "shared_engine_edits": 0,
            "frozen_uel_edits": 0,
            "legacy_orchestrator_edits": 0,
            "causal_evidence_status": "PLANNED",
            "hpc_connectivity_blocker": {
                "checked_via": ".agents/scripts/Invoke-GuardedSsh.ps1",
                "ssh_exit_code": 1,
                "cluster_response": (
                    "Due to an urgent security maintenance login to this node is currently not possible. "
                    "We'll inform you as soon as access is possible again. "
                    "Connection closed by 139.20.68.154 port 22"
                ),
                "submission_blocked": True,
            },
        },
        "verified_source_hashes": verified_sources,
        "package_dir": str(out_dir.relative_to(REPO_ROOT)).replace("\\", "/") if out_dir.is_relative_to(REPO_ROOT) else str(out_dir),
        "package_manifest_sha256": sha256_file(pkg_manifest_path),
        "authorization_manifest_sha256": sha256_file(auth_manifest_path),
        "package_file_hashes": {
            fname: sha256_file(out_dir / fname)
            for fname in sorted(content_filenames + ["PACKAGE_MANIFEST.json", AUTH_FILENAME])
        },
        "stage_a_on_package_local_patched_orchestrator": stage_a_patched,
        "single_variable_deck_isolation": deck_isolation_diff,
        "transfer_audit_summary": pkg_manifest["transfer_audit_summary"],
        "per_family_divergence_patched_vs_legacy": per_family,
        "reconstructed_domain_integrals": reconstructed_integrals,
        "deck_ic_roundtrip_verification": deck_ic_roundtrip,
        "optional_local_c49_historical_ic_check": local_c49_check,
        "legacy_c48_c49_baseline_reference": LEGACY_C48_C49_OBSERVED,
        "regression_scope": {
            "package171_r12_bitwise_identity": pkg171_reg,
            "case125_isolation": case125_iso,
        },
        "explicit_unfixed_issues_preserved": {
            "early_cycle_1_hold_jump": {
                "observed_hpc_1425070_delta_pct": -11.3283,
                "observed_hpc_1425070_rf2_kn": [4.241979, 3.761434],
                "observed_local_full_run_delta_pct": -11.31,
                "observed_local_full_run_rf2_kn": [4.2420, 3.7622],
                "status": "UNFIXED_REQUIRES_SOLVER_AND_MESH_CONVERGENCE_STUDY",
            },
            "cycle22_fixed_load_rupture_1425070": {
                "observed_hpc_1425070_delta_pct": -92.0322,
                "observed_hpc_1425070_rf2_kn": [0.457378, 0.036443],
                "observed_elements_donor_to_recv": [26611, 26611],
                "observed_u2_mm": 0.271793,
                "post_severance_cycles_23_60_rf2_kn_range": [0.001665, 0.002036],
                "status": "UNFIXED_REQUIRES_CONTROLLED_SOLVER_INVESTIGATION",
            },
            "missing_artifacts_preserved": [
                "1425914/1425915/1425158 purged ODBs (MISSING) and Cycles 0-3 overwritten uel_energy_balance.csv (MISSING)",
                "1425070 Cycles 0-59 overwritten uel_energy_balance.csv (MISSING); 61 ODBs PRESENT_REMOTE_ONLY / Step-1 NOT INSPECTED (currently unreachable during maintenance)",
                "phase1b Cycles 49-52 overwritten uel_energy_balance.csv (MISSING); C53 local-only outside repo",
                "GAP-TRI-01 (scripts/hpc/benchmark_binned_gp_transfer.py UNTRACKED_LOCAL_ONLY)",
                "GAP-TRI-08/09/10 pre-existing untracked local-only fixtures for older test_package171_r12_qualification.py and test_isoparametric_gp_transfer.py",
                "Unilateral nodal lower bound d >= d_old absent across remeshing/unloading (phase1b wake d drops to -0.1065)",
                "Case 3 6x peak-force discrepancy (4.3318 kN vs ~0.7 kN literature) unresolved",
            ],
        },
    }

    if audit_json_path is not None:
        write_lf_text(audit_json_path, json.dumps(audit_record, indent=2, sort_keys=True) + "\n")

    return audit_record


def main() -> int:
    parser = argparse.ArgumentParser(description="Build isolated Case 3 Stage C C48->C49 triangle GP fix package.")
    parser.add_argument("--output-dir", type=Path, default=PKG_DIR)
    parser.add_argument("--audit-json", type=Path, default=DEFAULT_AUDIT_JSON)
    parser.add_argument("--skip-regression", action="store_true")
    args = parser.parse_args()

    rec = build_package(
        out_dir=args.output_dir,
        audit_json_path=args.audit_json,
        include_regression_checks=not args.skip_regression,
    )
    print(f"BUILT_PACKAGE_DIR={rec['package_dir']}")
    print(f"PACKAGE_MANIFEST_SHA256={rec['package_manifest_sha256']}")
    print(f"AUTHORIZATION_MANIFEST_SHA256={rec['authorization_manifest_sha256']}")
    print(f"SINGLE_VAR_ISOLATION={rec['single_variable_deck_isolation']}")
    print(f"PER_FAMILY_QUAD_FROM_TRI={rec['per_family_divergence_patched_vs_legacy']['receiver_quads_from_donor_tris_H1_over_3']}")
    print(f"PER_FAMILY_TRI_FROM_TRI={rec['per_family_divergence_patched_vs_legacy']['receiver_tris_from_donor_tris_H1_over_3']}")
    print(f"PER_FAMILY_TRI_FROM_QUAD={rec['per_family_divergence_patched_vs_legacy']['receiver_tris_from_donor_quads_mean_vs_bilinear']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
