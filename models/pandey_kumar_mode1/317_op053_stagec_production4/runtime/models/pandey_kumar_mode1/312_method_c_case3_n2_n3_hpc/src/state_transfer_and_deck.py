# -*- coding: utf-8 -*-
"""
state_transfer_and_deck.py (Package 312)
========================================
Authentic Method C state transfer, GP history transfer (Package 297 R2 wrapping
unmodified isoparametric_gp_transfer.py 6B421EB1...), mapping energy audit,
common-point irreversibility audit, 16-digit HP Abaqus receiver deck serialization,
and N0-DECK-01 strict validation for N2 (and subsequent N3+ cycles).
"""

from __future__ import division, print_function

import hashlib
import importlib.util
import json
import math
import os
import sys

import numpy as np

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PKG312_DIR = os.path.abspath(os.path.join(SRC_DIR, ".."))
REPO_ROOT = os.path.abspath(os.path.join(PKG312_DIR, "..", "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from conformal_f1852_remesher import generate_f1852_conformal_receiver_mesh


def _load_mod(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sn = _load_mod(
    "pkg312_pkg307_sn",
    os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale", "stage_n_preflight_and_transfer.py"),
)
n3 = _load_mod(
    "pkg312_pkg307_n3",
    os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale", "stage_n3_orchestrator_hardened.py"),
)
pkg297_r2 = _load_mod(
    "pkg312_pkg297_r2",
    os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2", "case3_stage_c_orchestrator_patched_r2.py"),
)
sl = sn.sl
ml = sn.ml


EXPECTED_SHARED_GP_SHA256 = "6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1"
EXPECTED_UEL_V3_R2_SHA256 = "DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"
EXPECTED_N1_NPZ_SHA256 = "0994689F1FB181345BBB12B29E642E42F67EADB56CA1FB15BB47DE949ED2483A"
EXPECTED_N1_INP_SHA256 = "1401D3587ABFE3E7C139CEC2E0768CABF1A846E1B17BB3C052972F872A87CBA2"


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def load_verified_donor_state(donor_inp_path, donor_npz_path, expected_npz_sha256=None, expected_inp_sha256=None):
    """
    Fail-closed donor state loader (P309-HPC-DONOR-02 + N1-RAW-BOUNDS-01):
      - Verifies on-disk SHA-256 of donor NPZ and donor INP;
      - Validates finite, exact [0.0, 1.0] raw terminal damage, H >= 0.0, 100% GP coverage,
        finite scalar u2/RF2, and max_d >= 0.5 driver trigger.
    """
    if not os.path.isfile(donor_inp_path):
        raise FileNotFoundError("Missing donor input deck: %s" % donor_inp_path)
    if not os.path.isfile(donor_npz_path):
        raise FileNotFoundError("Missing donor NPZ: %s" % donor_npz_path)

    inp_sha = compute_sha256(donor_inp_path)
    npz_sha = compute_sha256(donor_npz_path)
    if expected_inp_sha256 and inp_sha != str(expected_inp_sha256).upper():
        raise ValueError("Donor INP SHA-256 mismatch: %s != %s" % (inp_sha, expected_inp_sha256))
    if expected_npz_sha256 and npz_sha != str(expected_npz_sha256).upper():
        raise ValueError("Donor NPZ SHA-256 mismatch: %s != %s" % (npz_sha, expected_npz_sha256))

    mesh = sl.parse_case3_mesh_and_sets_from_inp(donor_inp_path)
    nodes, quads, tris = mesh["nodes"], mesh["quads"], mesh["tris"]
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))

    npz = np.load(donor_npz_path)
    all_nids_npz = [int(x) for x in npz["all_nids"]]
    phase_nids_npz = [int(x) for x in npz["phase_nids"]]
    if sorted(phase_nids_npz) != phase_nids:
        raise ValueError("Donor NPZ phase_nids (%d) != deck phase nodes (%d)" % (len(phase_nids_npz), len(phase_nids)))
    if sorted(all_nids_npz) != sorted(nodes.keys()):
        raise ValueError("Donor NPZ all_nids (%d) != deck nodes (%d)" % (len(all_nids_npz), len(nodes)))

    u_arr = np.asarray(npz["u_term"], dtype=np.float64)
    d_arr = np.asarray(npz["d_term"], dtype=np.float64)
    lb_arr = np.asarray(npz["lb_term"], dtype=np.float64)
    lam_arr = np.asarray(npz["lam_term"], dtype=np.float64)
    h_arr = np.asarray(npz["h_term"], dtype=np.float64)
    gp_eids = [int(x) for x in npz["gp_eids"]]
    gp_kpts = [int(x) for x in npz["gp_kpts"]]

    if not (np.all(np.isfinite(u_arr)) and np.all(np.isfinite(d_arr)) and np.all(np.isfinite(lb_arr)) and np.all(np.isfinite(lam_arr)) and np.all(np.isfinite(h_arr))):
        raise ValueError("Donor NPZ contains non-finite state values")
    if float(np.min(d_arr)) < 0.0 or float(np.max(d_arr)) > 1.0:
        raise ValueError("N1-RAW-BOUNDS-01: raw d_term outside exact [0.0, 1.0]: [%.3e, %.9f]" % (float(np.min(d_arr)), float(np.max(d_arr))))
    if float(np.min(lb_arr)) < 0.0 or float(np.max(lb_arr)) > 1.0:
        raise ValueError("Donor lb_term outside exact [0.0, 1.0]")
    if float(np.max(d_arr)) < 0.5:
        raise ValueError("Donor max_d=%.4f < 0.5 F1852 damage threshold" % float(np.max(d_arr)))
    if float(np.min(h_arr)) < 0.0:
        raise ValueError("Donor H_term contains negative value %.3e" % float(np.min(h_arr)))

    expected_gp_keys = set((e, g) for e in quads for g in range(1, 5)) | set((e, 1) for e in tris)
    h_gp = {}
    for e, k, hv in zip(gp_eids, gp_kpts, h_arr):
        h_gp[(int(e), int(k))] = float(hv)
    if set(h_gp.keys()) != expected_gp_keys:
        raise ValueError("Donor GP coverage mismatch: got %d, expected %d" % (len(h_gp), len(expected_gp_keys)))

    u2_mm = float(npz["terminal_u2_mm"])
    rf2_kN = float(npz["terminal_rf2_kN"])
    if not (math.isfinite(u2_mm) and math.isfinite(rf2_kN)):
        raise ValueError("Non-finite terminal scalar u2/RF2")

    return {
        "inp_path": donor_inp_path,
        "inp_sha256": inp_sha,
        "npz_path": donor_npz_path,
        "npz_sha256": npz_sha,
        "mesh": mesh,
        "u_by_nid": {int(n): (float(uv[0]), float(uv[1])) for n, uv in zip(all_nids_npz, u_arr)},
        "d_by_nid": {int(n): float(v) for n, v in zip(phase_nids_npz, d_arr)},
        "lb_by_nid": {int(n): float(v) for n, v in zip(phase_nids_npz, lb_arr)},
        "lam_by_nid": {int(n): float(v) for n, v in zip(phase_nids_npz, lam_arr)},
        "h_gp": h_gp,
        "terminal_step": int(npz["terminal_step"]),
        "terminal_increment": int(npz["terminal_increment"]),
        "terminal_u2_mm": u2_mm,
        "terminal_rf2_kN": rf2_kN,
    }


def _build_constrained_step_body(
    step_name,
    method_lines,
    u2_bc_mm,
    inc_limit=100,
    include_time_controls=False,
    include_file_format_ascii=False,
):
    lines = [
        "*STEP, NAME=%s, NLGEOM=NO, INC=%d, UNSYMM=YES" % (step_name, int(inc_limit)),
    ] + list(method_lines)
    if include_time_controls:
        lines += [
            "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
            "8, 12",
        ]
    lines += [
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT",
        "1.0E-08, 1.0E-08",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION",
        "1.0E-08, 1.0E-08, , , 1.0E-08, 1.0E-08, 1.0E-08, 1.0E-08",
        "*BOUNDARY",
        "N_LOWER_HOLE, 1, 2, 0.0",
        "N_UPPER_HOLE, 1, 1, 0.0",
        "N_RP, 1, 1, 0.0",
        "N_RP, 2, 2, %.15e" % float(u2_bc_mm),
    ]
    if include_file_format_ascii:
        lines.append("*FILE FORMAT, ASCII")
    lines += [
        "*NODE FILE, FREQUENCY=1",
        "U, RF",
        "*OUTPUT, FIELD, FREQUENCY=1",
        "*NODE OUTPUT",
        "U, UR, RF, RM",
        "*ELEMENT OUTPUT, ELSET=umatelem",
        "S, MISESERI, MISESAVG, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP",
        "U1, U2, RF1, RF2",
        "*END STEP",
    ]
    return lines


def build_stage_n2_step_lines_validated(donor_u2_mm, delta_u2_mm=0.01, rp_nid=999999, preload_u2_mm=0.04):
    """
    Stage N2+ R4 4-step RIKS-stabilized schedule preserving the validated 8-field
    N1 ROTATION controls on every step:
      Step-1-Preload    (*STATIC)      : 0 -> preload_u2_mm (strictly pre-instability; <= 0.70*u2_hold)
      Step-2-Hold-RIKS  (*STATIC,RIKS) : preload_u2_mm -> u2_hold (traverses snap-back cleanly)
      Step-3-Hold-Exact (*STATIC)      : locks exact N_RP u2 = u2_hold (|err| <= 1e-6 mm) & separates RIKS steps
      Step-4-Advance    (*STATIC,RIKS) : u2_hold -> u2_hold + delta_u2_mm (+0.01 mm forward growth)
    """
    u2_hold = float(donor_u2_mm)
    u2_preload = min(float(preload_u2_mm), 0.70 * u2_hold)
    u2_hold_upper = u2_hold + 0.012
    u2_target = u2_hold + float(delta_u2_mm)
    u2_upper = u2_target + float(delta_u2_mm)
    lines = [
        "** ----------------------------------------------------------",
        "** STEP 1: Pre-critical constrained STATIC preload to u2 = %.15e mm" % u2_preload,
        "** ----------------------------------------------------------",
    ]
    lines += _build_constrained_step_body(
        "Step-1-Preload",
        ["*STATIC", "0.25, 1.0, 1.0E-06, 0.25"],
        u2_preload,
        inc_limit=100,
        include_file_format_ascii=True,
    )
    lines += [
        "** ----------------------------------------------------------",
        "** STEP 2: RIKS-stabilized Hold-target equilibration to u2 = %.15e mm" % u2_hold,
        "** ----------------------------------------------------------",
    ]
    lines += _build_constrained_step_body(
        "Step-2-Hold-RIKS",
        ["*STATIC, RIKS", "0.02, 1.0, 1.0E-07, 0.01, 1.0, %d, 2, %.15e" % (int(rp_nid), u2_hold)],
        u2_hold_upper,
        inc_limit=300,
        include_time_controls=True,
    )
    lines += [
        "** ----------------------------------------------------------",
        "** STEP 3: Exact Fixed-Displacement Hold lock at u2 = %.15e mm" % u2_hold,
        "** ----------------------------------------------------------",
    ]
    lines += _build_constrained_step_body(
        "Step-3-Hold-Exact",
        ["*STATIC", "1.0, 1.0, 1.0E-06, 1.0"],
        u2_hold,
        inc_limit=50,
    )
    lines += [
        "** ----------------------------------------------------------",
        "** STEP 4: Continuous constrained RIKS forward crack growth (+%.4f mm -> %.15e mm)" % (delta_u2_mm, u2_target),
        "** ----------------------------------------------------------",
    ]
    lines += _build_constrained_step_body(
        "Step-4-Advance",
        ["*STATIC, RIKS", "0.04, 1.0, 1.0E-07, 0.04, 1.0, %d, 2, %.15e" % (int(rp_nid), u2_target)],
        u2_upper,
        inc_limit=300,
        include_time_controls=True,
    )
    return lines


def build_receiver_cycle_package(
    donor_inp_path,
    donor_npz_path,
    out_dir,
    job_name="PK_C3_STAGE_N2_C1_CONSTR",
    expected_npz_sha256=None,
    expected_inp_sha256=None,
    donor_e_elas_kNmm=None,
    donor_e_frac_kNmm=None,
    delta_u2_mm=0.01,
    l0_mm=0.285,
    h_bg_mm=2.0,
    max_levels=2,
):
    """
    End-to-end causal F1852 receiver mesh generation, displacement/damage/GP-history transfer,
    mapping-energy evaluation, common-point irreversibility audit, 16-digit HP deck serialization,
    and N0-DECK-01 strict validation.
    """
    os.makedirs(out_dir, exist_ok=True)
    shared_gp_path = os.path.join(REPO_ROOT, "scripts", "state_transfer", "isoparametric_gp_transfer.py")
    shared_gp_sha = compute_sha256(shared_gp_path)
    if shared_gp_sha != EXPECTED_SHARED_GP_SHA256:
        raise ValueError("Shared GP engine hash mismatch: %s != %s" % (shared_gp_sha, EXPECTED_SHARED_GP_SHA256))

    uel_path = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "304_method_c_case3_uel_v3_r2", "f42_mixed_uel_v3_r2.for")
    uel_sha = compute_sha256(uel_path)
    if uel_sha != EXPECTED_UEL_V3_R2_SHA256:
        raise ValueError("Frozen Package 304 UEL hash mismatch: %s != %s" % (uel_sha, EXPECTED_UEL_V3_R2_SHA256))

    donor = load_verified_donor_state(
        donor_inp_path,
        donor_npz_path,
        expected_npz_sha256=expected_npz_sha256,
        expected_inp_sha256=expected_inp_sha256,
    )
    d_mesh = donor["mesh"]
    d_nodes, d_quads, d_tris = d_mesh["nodes"], d_mesh["quads"], d_mesh["tris"]

    # 1. Generate causal F1852 conformal receiver mesh
    remesh_res = generate_f1852_conformal_receiver_mesh(
        d_nodes,
        d_quads,
        d_tris,
        donor["d_by_nid"],
        donor_u_by_nid=donor["u_by_nid"],
        donor_lb_by_nid=donor["lb_by_nid"],
        nsets=d_mesh["nsets"],
        equations=d_mesh["equations"],
        l0_mm=l0_mm,
        h_bg_mm=h_bg_mm,
        max_levels=max_levels,
    )
    r_nodes = remesh_res["nodes"]
    r_quads = remesh_res["quads"]
    r_tris = remesh_res["tris"]
    r_nsets = remesh_res["nsets"]
    r_eqs = remesh_res["equations"]
    r_phase_nids = sorted(set(n for c in list(r_quads.values()) + list(r_tris.values()) for n in c))

    # 2. Independent isoparametric nodal transfer check (slit-flank isolated) for u and d
    donor_mesh_dict = {"nodes": d_nodes, "quads": d_quads, "tris": d_tris}
    recv_phys_mesh_dict = {"nodes": {n: r_nodes[n] for n in r_phase_nids}, "quads": r_quads, "tris": r_tris}
    u_iso, d_iso = pkg297_r2.transfer_nodal_fields(
        donor_mesh_dict,
        {n: donor["u_by_nid"][n] for n in d_nodes if n != 999999},
        donor["d_by_nid"],
        recv_phys_mesh_dict,
        slit_y=70.0,
        slit_a0=10.0,
        bin_size=0.5,
    )
    r_u_by_nid = {int(n): (float(u_iso[n][0]), float(u_iso[n][1])) for n in r_phase_nids}
    if 999999 in r_nodes:
        r_u_by_nid[999999] = donor["u_by_nid"][999999]

    max_u_conformal_vs_iso_diff = max(
        max(abs(r_u_by_nid[n][0] - remesh_res["u_by_nid"][n][0]), abs(r_u_by_nid[n][1] - remesh_res["u_by_nid"][n][1]))
        for n in r_phase_nids
    )
    max_d_conformal_vs_iso_diff = max(
        abs(d_iso[n] - remesh_res["d_by_nid"][n]) for n in r_phase_nids
    )

    # 3. Gauss-point history H transfer via Package 297 R2 (wrapping unmodified shared engine 6B421EB1...)
    h_recv, gp_audit = pkg297_r2.transfer_gp_history(
        donor_mesh_dict,
        donor["h_gp"],
        recv_phys_mesh_dict,
        limiter_mode="convex_clamp",
        slit_y=70.0,
        slit_a0=10.0,
        bin_size=0.4,
        return_audit=True,
    )
    if gp_audit["fallback_total_count"] != 0 or gp_audit["gp_coverage_pct"] != 100.0:
        raise RuntimeError("GP transfer coverage incomplete or fallback used: %r" % (gp_audit,))

    # Strip large per-GP host dicts for compact audit summary while recording counts
    gp_summary = {
        "operator": gp_audit["operator"],
        "shared_engine_path": gp_audit["shared_engine_path"],
        "shared_engine_sha256": shared_gp_sha,
        "n_quad_gps": gp_audit["n_quad_gps"],
        "n_tri_gps": gp_audit["n_tri_gps"],
        "n_total_gps": gp_audit["n_total_gps"],
        "quad_fallback_count": gp_audit["quad_fallback_count"],
        "tri_fallback_count": gp_audit["tri_fallback_count"],
        "fallback_total_count": gp_audit["fallback_total_count"],
        "gp_coverage_pct": gp_audit["gp_coverage_pct"],
        "extrapolation_count": gp_audit["extrapolation_count"],
        "clamped_count": gp_audit["clamped_count"],
        "negative_prevented_count": gp_audit["negative_prevented_count"],
        "max_extrapolation_distance": gp_audit["max_extrapolation_distance"],
        "h_min_transferred": float(min(h_recv.values())),
        "h_max_transferred": float(max(h_recv.values())),
    }

    # 4. Compute mapping-stage elastic & fracture energy directly on donor vs mapped receiver fields
    props_mat = (l0_mm, 0.002280, 210.0, 0.30, 1.0e-7)
    d_phase_nids = sorted(donor["d_by_nid"].keys())
    d_asm = sl.assemble_combined_system_residuals_fast(
        d_nodes, d_quads, d_tris, props_mat,
        donor["u_by_nid"], donor["d_by_nid"], donor["h_gp"],
        donor["lb_by_nid"], {n: 1.0 for n in d_phase_nids}, donor["lam_by_nid"], pen_c=1.0
    )
    r_lam_reset = {n: 0.0 for n in r_phase_nids}
    r_ub1 = {n: 1.0 for n in r_phase_nids}
    r_asm_d = sl.assemble_combined_system_residuals_fast(
        r_nodes, r_quads, r_tris, props_mat,
        r_u_by_nid, remesh_res["d_by_nid"], h_recv,
        remesh_res["lb_by_nid"], r_ub1, r_lam_reset, pen_c=1.0
    )
    r_asm_lb = sl.assemble_combined_system_residuals_fast(
        r_nodes, r_quads, r_tris, props_mat,
        r_u_by_nid, remesh_res["lb_by_nid"], h_recv,
        remesh_res["lb_by_nid"], r_ub1, r_lam_reset, pen_c=1.0
    )

    # 5. Build N2 transfer manifest & L0-COMMONPOINT-01..03 sampled irreversibility audit
    r_lb_by_nid = {n: float(remesh_res["lb_by_nid"][n]) for n in r_phase_nids}
    transfer_manifest = sn.build_stage_n2_transfer_manifest(
        donor["terminal_step"],
        donor["terminal_increment"],
        donor["npz_sha256"],
        donor["terminal_u2_mm"],
        donor["terminal_rf2_kN"],
        d_nodes, d_quads, d_tris, donor["d_by_nid"],
        r_nodes, r_quads, r_tris, r_lb_by_nid,
        gp_transfer_audit=gp_summary,
        tol=1.0e-7,
    )
    if not transfer_manifest["n2_transfer_gate_pass"]:
        raise RuntimeError("N2 transfer gate failed common-point irreversibility: %r" % (transfer_manifest,))

    # Also record common-point displacement u1, u2 transfer fidelity at receiver nodes
    d_u1_map = {n: donor["u_by_nid"][n][0] for n in d_phase_nids}
    d_u2_map = {n: donor["u_by_nid"][n][1] for n in d_phase_nids}
    r_pts = np.array([r_nodes[n] for n in r_phase_nids], dtype=np.float64)
    u1_at_rn, ok_u1 = sl._eval_fe_field_at_points(d_nodes, d_quads, d_tris, d_u1_map, r_pts)
    u2_at_rn, ok_u2 = sl._eval_fe_field_at_points(d_nodes, d_quads, d_tris, d_u2_map, r_pts)
    max_u1_err = float(np.max(np.abs(u1_at_rn[ok_u1] - np.array([r_u_by_nid[n][0] for n in r_phase_nids])[ok_u1])))
    max_u2_err = float(np.max(np.abs(u2_at_rn[ok_u2] - np.array([r_u_by_nid[n][1] for n in r_phase_nids])[ok_u2])))

    # 6. Serialize 16-digit HP receiver Abaqus input deck + N0-DECK-01 strict audit
    recv_inp_path = os.path.join(out_dir, job_name + ".inp")
    step_lines = build_stage_n2_step_lines_validated(
        donor["terminal_u2_mm"], delta_u2_mm=delta_u2_mm, rp_nid=int(r_nsets["N_RP"][0])
    )
    ml.write_case3_full_scale_v3_r2_deck_hp(
        recv_inp_path,
        r_nodes,
        r_quads,
        r_tris,
        r_nsets,
        r_eqs,
        props_mat,
        h_recv,
        step_lines,
        r_lb_by_nid,
        r_ub1,
        pen_c=1.0,
        commit_stat_tol=1.0e-6,
        commit_feas_tol=1.0e-7,
        snapshot_flag=1,
        heading="%s: CAUSAL F1852 CONFORMAL ADAPTIVE RECEIVER (PKG312 16-DIGIT HP)" % job_name,
    )
    deck_val = sn.validate_serialized_stage_n_deck_strict(
        recv_inp_path,
        expected_n_phys=len(r_quads) + len(r_tris),
        expected_n_u5=len(r_phase_nids),
        max_coord_err=1.0e-12,
    )

    # 7. Canonical mesh identity comparison (M3-MESH-02) confirming changed mesh
    donor_mesh_audit = n3.audit_mesh_identity_and_quality_m3(
        d_nodes, d_quads, d_tris, donor["inp_sha256"], l0_mm=l0_mm
    )
    recv_mesh_audit = n3.audit_mesh_identity_and_quality_m3(
        r_nodes, r_quads, r_tris, deck_val["inp_sha256"], l0_mm=l0_mm
    )
    mesh_changed = (
        donor_mesh_audit["canonical_mesh_sha256"] != recv_mesh_audit["canonical_mesh_sha256"]
        and recv_mesh_audit["n_phys_elements"] > donor_mesh_audit["n_phys_elements"]
    )
    if not mesh_changed:
        raise RuntimeError("Refusing unchanged physical mesh in adaptive cycle!")

    # Save transferred receiver fields NPZ for downstream audits/plotting/verification
    recv_state_npz = os.path.join(out_dir, job_name + "_transferred_state.npz")
    sorted_all_r_nids = sorted(r_nodes.keys())
    sorted_gp_keys = sorted(h_recv.keys())
    np.savez(
        recv_state_npz,
        all_nids=np.array(sorted_all_r_nids, dtype=np.int64),
        phase_nids=np.array(r_phase_nids, dtype=np.int64),
        u_mapped=np.array([r_u_by_nid[n] for n in sorted_all_r_nids], dtype=np.float64),
        d_mapped=np.array([remesh_res["d_by_nid"][n] for n in r_phase_nids], dtype=np.float64),
        lb_mapped=np.array([r_lb_by_nid[n] for n in r_phase_nids], dtype=np.float64),
        lam_init=np.zeros(len(r_phase_nids), dtype=np.float64),
        gp_eids=np.array([k[0] for k in sorted_gp_keys], dtype=np.int64),
        gp_kpts=np.array([k[1] for k in sorted_gp_keys], dtype=np.int64),
        h_mapped=np.array([h_recv[k] for k in sorted_gp_keys], dtype=np.float64),
        donor_u2_mm=np.array(donor["terminal_u2_mm"], dtype=np.float64),
        donor_rf2_kN=np.array(donor["terminal_rf2_kN"], dtype=np.float64),
    )

    ref_e_elas = float(donor_e_elas_kNmm) if donor_e_elas_kNmm is not None else d_asm["e_elas_total"]
    ref_e_frac = float(donor_e_frac_kNmm) if donor_e_frac_kNmm is not None else d_asm["e_frac_total"]

    f1852_info = remesh_res["f1852_initial_indicator"]
    summary = {
        "schema": "PACKAGE_312_RECEIVER_TRANSFER_AND_DECK_V1",
        "job_name": job_name,
        "donor_provenance": {
            "inp_path": donor_inp_path,
            "inp_sha256": donor["inp_sha256"],
            "npz_path": donor_npz_path,
            "npz_sha256": donor["npz_sha256"],
            "terminal_step": donor["terminal_step"],
            "terminal_increment": donor["terminal_increment"],
            "terminal_u2_mm": donor["terminal_u2_mm"],
            "terminal_rf2_kN": donor["terminal_rf2_kN"],
            "assembled_e_elas_kNmm": d_asm["e_elas_total"],
            "assembled_e_frac_kNmm": d_asm["e_frac_total"],
            "reported_e_elas_kNmm": ref_e_elas,
            "reported_e_frac_kNmm": ref_e_frac,
        },
        "f1852_causal_remeshing": {
            "indicator_type": f1852_info["indicator_type"],
            "indicator_role": f1852_info["indicator_role"],
            "selected_driver": f1852_info["selected_driver"],
            "signal": f1852_info["signal"],
            "seed_core_elements_ge_05_count": len(f1852_info["seed_core_elements_ge_05"]),
            "seed_core_elements_ge_05": f1852_info["seed_core_elements_ge_05"],
            "pass1_marked_elements_count": len(f1852_info["marked_elements"]),
            "pass_records": remesh_res["pass_records"],
            "core_elements_ge_05_receiver_count": remesh_res["core_elements_ge_05_count"],
            "core_h_max_mm": remesh_res["core_h_max_mm"],
            "core_h_median_mm": remesh_res["core_h_median_mm"],
            "transition_centroid_guards_total": remesh_res["transition_centroid_guards_total"],
            "transition_centroid_max_g_cross": remesh_res["transition_centroid_max_g_cross"],
            "mesh_changed_physically": mesh_changed,
            "donor_mesh_audit_M3_MESH_02": donor_mesh_audit,
            "receiver_mesh_audit_M3_MESH_02": recv_mesh_audit,
            "receiver_quality_summary": remesh_res["quality_summary"],
        },
        "state_transfer_verification": {
            "transfer_manifest": transfer_manifest,
            "displacement_audit": {
                "max_conformal_vs_isoparametric_u_diff_mm": float(max_u_conformal_vs_iso_diff),
                "max_conformal_vs_isoparametric_d_diff": float(max_d_conformal_vs_iso_diff),
                "max_common_point_u1_err_mm": max_u1_err,
                "max_common_point_u2_err_mm": max_u2_err,
                "note": "u_mapped verified for displacement transfer continuity; Abaqus Step-1-Hold solves mechanical equilibrium from zero-strain reference under exact donor u2_hold BC.",
            },
            "mapping_energy_audit_kNmm": {
                "donor_assembled_e_elas": d_asm["e_elas_total"],
                "donor_assembled_e_frac": d_asm["e_frac_total"],
                "mapped_d_e_elas": r_asm_d["e_elas_total"],
                "mapped_d_e_frac": r_asm_d["e_frac_total"],
                "mapped_lb_e_elas": r_asm_lb["e_elas_total"],
                "mapped_lb_e_frac": r_asm_lb["e_frac_total"],
                "delta_e_elas_mapping": r_asm_lb["e_elas_total"] - d_asm["e_elas_total"],
                "delta_e_frac_mapping": r_asm_lb["e_frac_total"] - d_asm["e_frac_total"],
                "delta_e_total_mapping": (r_asm_lb["e_elas_total"] + r_asm_lb["e_frac_total"]) - (d_asm["e_elas_total"] + d_asm["e_frac_total"]),
            },
        },
        "receiver_deck_N0_DECK_01": {
            "inp_path": recv_inp_path,
            "uel_path": uel_path,
            "uel_sha256": uel_sha,
            "validation": deck_val,
            "hold_u2_mm": donor["terminal_u2_mm"],
            "donor_rf2_kN": donor["terminal_rf2_kN"],
            "hold_rf2_acceptable_range_kN": [
                0.95 * donor["terminal_rf2_kN"],
                1.05 * donor["terminal_rf2_kN"],
            ],
            "continuation_target_u2_mm": donor["terminal_u2_mm"] + float(delta_u2_mm),
            "rotation_controls": "1.0E-08, 1.0E-08, , , 1.0E-08, 1.0E-08, 1.0E-08, 1.0E-08",
        },
        "transferred_state_npz": {
            "path": recv_state_npz,
            "sha256": compute_sha256(recv_state_npz),
        },
    }

    audit_json_path = os.path.join(out_dir, job_name + "_transfer_and_deck_audit.json")
    with open(audit_json_path, "w", encoding="utf-8", newline="\n") as af:
        json.dump(summary, af, indent=2)
    summary["audit_json_path"] = audit_json_path
    summary["audit_json_sha256"] = compute_sha256(audit_json_path)
    return summary


def build_incremental_u_step_lines_validated(
    delta_u2_mm=0.01,
    rp_nid=999999,
    advance_inc_limit=300,
    riks_init_arc=0.02,
    riks_max_arc=0.01,
):
    """
    Build clean 2-step genuine incremental-displacement Hold + Advance-RIKS schedule
    for INCR_U_MODE (U_LOC = U_BASE + U_ABAQUS, D_LOC = D_BASE + d_Abaqus).
    RIKS is strictly the LAST step in the deck (fixing 1426886 Abaqus pre error).
    """
    d_u2 = float(delta_u2_mm)
    if not math.isfinite(d_u2) or d_u2 <= 0.0:
        raise ValueError("Invalid continuation displacement increment: %r" % delta_u2_mm)
    lines = _build_constrained_step_body(
        step_name="Step-1-Hold",
        method_lines=["*STATIC", "1.0, 1.0, 1.0E-06, 1.0"],
        u2_bc_mm=0.0,
        inc_limit=50,
        include_time_controls=True,
        include_file_format_ascii=True,
    )
    lines.extend(
        _build_constrained_step_body(
            step_name="Step-2-Advance",
            method_lines=[
                "*STATIC, RIKS",
                "%.6g, 1.0, 1.0E-08, %.6g, , %d, 2, %.15e" % (float(riks_init_arc), float(riks_max_arc), int(rp_nid), d_u2),
            ],
            u2_bc_mm=d_u2,
            inc_limit=int(advance_inc_limit),
            include_time_controls=True,
            include_file_format_ascii=False,
        )
    )
    return lines


def write_case3_incr_u_deck_hp(
    inp_path,
    nodes,
    quads,
    tris,
    nsets,
    equations,
    props_mat,
    h_init,
    step_lines,
    u_base_by_nid,
    d_base_by_nid,
    lb_by_nid,
    ub_by_nid,
    lam_base_by_nid=None,
    hold_u2_mm=0.0,
    bc_tol_mm=1.0e-10,
    pen_c=1.0,
    commit_stat_tol=1.0e-6,
    commit_feas_tol=1.0e-7,
    snapshot_flag=1,
    heading="PKG312 REV312-R4-G01 INCR_U GENUINE MECHANICAL STATE INITIALIZATION",
):
    """
    High-precision serializer for isolated candidate f42_mixed_uel_v3_r2_incr_u.for
    encoding U_BASE (SVARS 23..30) and D_BASE (SVARS 31..34) on JTYPE=11/13 (NSVARS=34, PROPS(8)=1.0)
    and LB_0/LAM_0 on JTYPE=5 (PROPS(14)=1.0), enforcing kinematic boundary compatibility.
    """
    v3r2 = sl.v3r2
    l0, gc, e_mod, nu, k_res = [float(x) for x in props_mat]
    all_eids = sorted(set(quads.keys()) | set(tris.keys()))
    n_phys = max(all_eids)
    phase_elems = {**quads, **tris}
    u5_offset = 3 * n_phys
    u5_entries = v3r2.build_u5_node_mapping(phase_elems, nodes, u5_offset)
    topo = v3r2.validate_full_scale_v3_r2_topology(nodes, quads, tris, u5_offset, u5_entries)
    nid_to_u5_slot = {int(row["nid"]): int(row["slot"]) for row in u5_entries}

    phase_nids = sorted(int(r["nid"]) for r in u5_entries)
    lb_vec = np.array([float(lb_by_nid[n]) for n in phase_nids], dtype=np.float64)
    ub_vec = np.array([float(ub_by_nid[n]) for n in phase_nids], dtype=np.float64)
    lb_arr, ub_arr, _ = v3r2.validate_or_reject_box_bounds(lb_vec, ub_vec, node_ids=phase_nids, production_strict=True)
    lb_valid = {n: float(lb_arr[i]) for i, n in enumerate(phase_nids)}
    ub_valid = {n: float(ub_arr[i]) for i, n in enumerate(phase_nids)}

    u_clean = {int(n): (float(u_base_by_nid[n][0]), float(u_base_by_nid[n][1])) for n in nodes}
    for ln in nsets.get("N_LOWER_HOLE", []):
        ux, uy = u_clean[int(ln)]
        if max(abs(ux), abs(uy)) > bc_tol_mm:
            raise ValueError("N_LOWER_HOLE u_base deviates by %.3e > %.3e mm" % (max(abs(ux), abs(uy)), bc_tol_mm))
        u_clean[int(ln)] = (0.0, 0.0)
    for un in nsets.get("N_UPPER_HOLE", []) + nsets.get("N_RP", []):
        ux, uy = u_clean[int(un)]
        err = max(abs(ux), abs(uy - float(hold_u2_mm)))
        if err > bc_tol_mm:
            raise ValueError("N_UPPER_HOLE/N_RP u_base deviates by %.3e > %.3e mm" % (err, bc_tol_mm))
        u_clean[int(un)] = (0.0, float(hold_u2_mm))

    d_clean = {}
    for n in phase_nids:
        dv = float(d_base_by_nid[n])
        if not math.isfinite(dv) or dv < 0.0 or dv > 1.0:
            raise ValueError("Invalid d_base at node %d: %r" % (n, dv))
        d_clean[n] = dv
    lam_clean = {n: float((lam_base_by_nid or {}).get(n, 0.0)) for n in phase_nids}

    for eid in quads:
        for gpt in range(1, 5):
            hv = float(h_init[(eid, gpt)])
            if not math.isfinite(hv) or hv < 0.0:
                raise ValueError("Invalid H_init at Q4 elem %d gp %d" % (eid, gpt))
    for eid in tris:
        hv = float(h_init[(eid, 1)])
        if not math.isfinite(hv) or hv < 0.0:
            raise ValueError("Invalid H_init at T3 elem %d gp 1" % eid)

    def _write_sv_record(out_fh, eid_val, sv_vals):
        # First line: eid + up to 7 values; continuation lines: up to 8 values each (<256 chars)
        out_fh.write("%d, " % eid_val + ", ".join("%.15e" % v for v in sv_vals[:7]) + "\n")
        for idx in range(7, len(sv_vals), 8):
            out_fh.write(" " + ", ".join("%.15e" % v for v in sv_vals[idx : idx + 8]) + "\n")

    sorted_all_nids = sorted(nodes.keys())
    with open(inp_path, "w", encoding="utf-8", newline="\n") as out:
        out.write("*HEADING\n%s\n" % heading)
        out.write("*PREPRINT, ECHO=NO, MODEL=NO, HISTORY=NO\n")
        out.write("*NODE, NSET=ALLNODES\n")
        for nid in sorted_all_nids:
            out.write("%d, %.15e, %.15e\n" % (nid, nodes[nid][0], nodes[nid][1]))

        if quads:
            out.write("*USER ELEMENT, NODES=4, TYPE=U11, PROPERTIES=8, COORDINATES=2, VARIABLES=34, UNSYMM\n1, 2, 3\n")
            out.write("*ELEMENT, TYPE=U11, ELSET=COMB_QUAD\n")
            for eid in sorted(quads.keys()):
                out.write("%d, %d, %d, %d, %d\n" % ((eid,) + quads[eid]))
        if tris:
            out.write("*USER ELEMENT, NODES=3, TYPE=U13, PROPERTIES=8, COORDINATES=2, VARIABLES=34, UNSYMM\n1, 2, 3\n")
            out.write("*ELEMENT, TYPE=U13, ELSET=COMB_TRI\n")
            for eid in sorted(tris.keys()):
                out.write("%d, %d, %d, %d\n" % ((eid,) + tris[eid]))

        out.write("*USER ELEMENT, NODES=1, TYPE=U5, PROPERTIES=14, COORDINATES=2, VARIABLES=34, UNSYMM\n3, 4\n")
        out.write("*ELEMENT, TYPE=U5, ELSET=CONSTR_U5\n")
        for row in u5_entries:
            out.write("%d, %d\n" % (row["u5_eid"], row["nid"]))

        if quads:
            out.write("*ELEMENT, TYPE=CPE4, ELSET=umatelem_quad\n")
            for eid in sorted(quads.keys()):
                out.write("%d, %d, %d, %d, %d\n" % ((eid + 2 * n_phys,) + quads[eid]))
        if tris:
            out.write("*ELEMENT, TYPE=CPE3, ELSET=umatelem_tri\n")
            for eid in sorted(tris.keys()):
                out.write("%d, %d, %d, %d\n" % ((eid + 2 * n_phys,) + tris[eid]))

        all_vis = [x for x, flag in [("umatelem_quad", bool(quads)), ("umatelem_tri", bool(tris))] if flag]
        out.write("*ELSET, ELSET=All_elem\n" + ", ".join(all_vis) + "\n*ELSET, ELSET=umatelem\nAll_elem\n")

        for ns_name in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
            if ns_name in nsets:
                out.write("*NSET, NSET=%s\n" % ns_name)
                vals = nsets[ns_name]
                for i in range(0, len(vals), 16):
                    out.write(", ".join(str(v) for v in vals[i : i + 16]) + "\n")

        if quads:
            out.write("*UEL PROPERTY, ELSET=COMB_QUAD\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 2.0, 1.0\n" % (
                l0, gc, e_mod, nu, k_res, float(n_phys)
            ))
        if tris:
            out.write("*UEL PROPERTY, ELSET=COMB_TRI\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 2.0, 1.0\n" % (
                l0, gc, e_mod, nu, k_res, float(n_phys)
            ))
        out.write(
            "*UEL PROPERTY, ELSET=CONSTR_U5\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 2.0, %.1f,\n"
            "%.10f, %.6e, %.6e, %.1f, %.1f, 1.0\n" % (
                l0, gc, e_mod, nu, k_res, float(n_phys), float(u5_offset),
                float(pen_c), float(commit_stat_tol), float(commit_feas_tol),
                float(len(u5_entries)), float(snapshot_flag),
            )
        )

        out.write("*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0\n")
        out.write("*MATERIAL, NAME=DUMMY_MAT\n*USER MATERIAL, CONSTANTS=3\n%.6f, %.6f, %.1f\n*DEPVAR\n20\n" % (
            e_mod, nu, float(n_phys)
        ))

        out.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
        for eid in sorted(quads.keys()):
            h1, h2, h3, h4 = [float(h_init[(eid, g)]) for g in range(1, 5)]
            slots = [float(nid_to_u5_slot[nid]) for nid in quads[eid]]
            u_b = [v for nid in quads[eid] for v in u_clean[nid]]
            d_b = [d_clean[nid] for nid in quads[eid]]
            sv = [0.0] * 4 + [h1, h2, h3, h4, h1, h2, h3, h4, 0.0, 0.0, 1.0 + k_res, h1, 0.0, 0.0] + slots + u_b + d_b
            _write_sv_record(out, eid, sv)
        for eid in sorted(tris.keys()):
            hv = float(h_init[(eid, 1)])
            slots = [float(nid_to_u5_slot[nid]) for nid in tris[eid]] + [0.0]
            u_b = [v for nid in tris[eid] for v in u_clean[nid]] + [0.0, 0.0]
            d_b = [d_clean[nid] for nid in tris[eid]] + [0.0]
            sv = [0.0, 0.0, 0.0, 0.0, hv, hv, hv, hv, hv, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0 + k_res, hv, 0.0, 0.0] + slots + u_b + d_b
            _write_sv_record(out, eid, sv)
        for row in u5_entries:
            nid = int(row["nid"])
            sv_u5 = [lb_valid[nid], ub_valid[nid], lam_clean[nid], float(nid), float(row["x"]), float(row["y"]), d_clean[nid]] + [0.0] * 27
            _write_sv_record(out, row["u5_eid"], sv_u5)

        for eq_terms in equations:
            out.write("*EQUATION\n%d\n" % len(eq_terms))
            out.write(", ".join("%d, %d, %.6f" % (n, d, c) for (n, d, c) in eq_terms) + "\n")

        for sline in step_lines:
            out.write(sline.rstrip("\n") + "\n")

    return {
        "inp_path": inp_path,
        "inp_sha256": compute_sha256(inp_path),
        "n_phys": n_phys,
        "n_u5": len(u5_entries),
        "u5_offset": u5_offset,
        "topology": topo,
    }
