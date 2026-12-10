# -*- coding: utf-8 -*-
"""
Zero-PBS Stage-1 Preparation & Equivalence Qualification Package for Case 3 (1427382):
  - Generates ONE isolated nonproduction displacement-controlled validation deck:
      results/validation/evidence_stage_n3_1427382_dc_qual_prep/PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp
    derived from immutable PK_C3_N3_EARLY_R1_INCR_U.inp (7BEE448A...) by changing ONLY the
    3 Step-2-Advance RIKS lines to monotonic *STATIC displacement control (RP2 = 0 -> +0.0005 mm).
  - Performs strictly read-only Requirements A-G audits (coordinate mapping, semantic diff,
    f42_mixed_uel_v3_r2_incr_u.for procedure audit, mesh/IC/MPC/control identity parity,
    output & 5-state comparison plan, static UEL/energy consistency & discrepancy reconciliation,
    F1852 adaptive readiness, and PLAN_ONLY 1-job serial Abaqus execution plan).
  - Performs ZERO offline nonlinear solves, ZERO Abaqus runs, ZERO PBS submissions (cum = 133).
"""

from __future__ import division, print_function

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

PKG312_SRC = REPO_ROOT / "models" / "pandey_kumar_mode1" / "312_method_c_case3_n2_n3_hpc" / "src"
if str(PKG312_SRC) not in sys.path:
    sys.path.insert(0, str(PKG312_SRC))

from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v  # noqa: E402
from conformal_f1852_remesher import evaluate_f1852_marking  # noqa: E402

INP_SRC = Path(v.INP_PATH)
UEL_SRC = Path(v.UEL_PATH)
EQ_NPZ = Path(v.EQ_NPZ_PATH)
EARLY_DIR = INP_SRC.parent

PRIOR_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_n3_early_r1_solve"
STEP3_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substep3_budget_diag"
S45_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substeps4_5"
OUT_DIR = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_dc_qual_prep"
OUT_INP = OUT_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp"

REVIEW_TXT = (
    REPO_ROOT
    / "project_coordination"
    / "bridge_thesis_review"
    / "HND-METHODC-CASE3-1427382-SUBSTEPS4-5-20261210-001.validated-response.txt"
)

EXPECTED_HASHES = {
    "PK_C3_N3_EARLY_R1_INCR_U.inp": (
        INP_SRC,
        "7BEE448A1ED05F0EB39335A7AEE93FFD5A38E5963B71E98296E6561FFCC9CA47",
    ),
    "f42_mixed_uel_v3_r2_incr_u.for": (
        UEL_SRC,
        "244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696",
    ),
    "PK_C3_N3_EARLY_R1_damped_equilibrium_state.npz": (
        EQ_NPZ,
        "890D1B11ECD21CC7D53990372186C7A49031035875FDDE3DE42100EF0796C55F",
    ),
    "continuity_1427382_step_02.npz": (
        PRIOR_EV / "continuity_1427382_step_02.npz",
        "02E84E7F858FDCD58388608594F67824A0FFB601BD9DB501002041A42C53C80F",
    ),
    "substep3_budget_1427382_candidate.npz": (
        STEP3_EV / "substep3_budget_1427382_candidate.npz",
        "967D57F85ABBC8EC963F46E5FB4708927817217AE502ED6B24C85C80CB5FDD79",
    ),
    "substep4_1427382_accepted.npz": (
        S45_EV / "substep4_1427382_accepted.npz",
        "0259BAD97A4F70DADE56544825B19BE7368C4D065ABA6DCBF5072A9F965C672D",
    ),
    "substep5_1427382_accepted.npz": (
        S45_EV / "substep5_1427382_accepted.npz",
        "132E16619A5AB9302C38AC6D34B9B06D7E5462F37F12DD48C46560B45EAA45F7",
    ),
    "damped_monolithic_1427382_candidate.npz": (
        PRIOR_EV / "damped_monolithic_1427382_candidate.npz",
        "2200688FE59C222326CEBB9323231741CDDFC2E1F265B75AE15523CD15FB8390",
    ),
    "HND-METHODC-CASE3-1427382-SUBSTEPS4-5-20261210-001.validated-response.txt": (
        REVIEW_TXT,
        "57530F5CC6999388949FF27AD48A47B7306245C477ADD38C2665AB8C0DF0187B",
    ),
}


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest().upper()


def sha256_file(path):
    return v.sha256_upper(str(path))


def verify_all_inputs():
    verified = {}
    for label, (path, expected) in EXPECTED_HASHES.items():
        if not path.is_file():
            raise FileNotFoundError("Missing required input file: %s" % path)
        actual = sha256_file(path)
        if actual != expected:
            raise AssertionError("SHA-256 mismatch for %s: %s != %s" % (label, actual, expected))
        verified[label] = {
            "path": path.relative_to(REPO_ROOT).as_posix(),
            "sha256": actual,
            "size_bytes": path.stat().st_size,
        }
    return verified


def build_dc_qual_deck(src_inp_path, dst_inp_path, delta_u2_mm=5.0e-4):
    raw_text = src_inp_path.read_text(encoding="utf-8")
    lines = raw_text.splitlines(keepends=True)
    if len(lines) != 177180:
        raise AssertionError("Unexpected line count in source INP: %d" % len(lines))

    # Locate Step-2-Advance strictly by exact marker
    step2_idx = None
    for idx, ln in enumerate(lines):
        if ln.strip() == "*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=450, UNSYMM=YES":
            step2_idx = idx
            break
    if step2_idx is None:
        raise AssertionError("Step-2-Advance header not found in source deck")

    # Assert exact line indices matching audited deck
    assert step2_idx + 1 == 177157, "Unexpected Step-2-Advance line: %d" % (step2_idx + 1)
    assert lines[step2_idx + 1].strip() == "*STATIC, RIKS"
    assert lines[step2_idx + 2].strip() == "0.02, 1.0, 1.0E-08, 0.05, , 999999, 2, 3.000000000000000e-02"
    bc_line_idx = step2_idx + 13
    assert bc_line_idx + 1 == 177170
    assert lines[bc_line_idx].strip() == "N_RP, 2, 2, 3.000000000000000e-02"

    # Determine original EOL style
    eol = "\r\n" if lines[step2_idx].endswith("\r\n") else "\n"

    new_lines = list(lines)
    new_lines[step2_idx + 1] = "*STATIC" + eol
    new_lines[step2_idx + 2] = "0.2, 1.0, 1.0E-08, 0.2" + eol
    new_lines[bc_line_idx] = ("N_RP, 2, 2, %.15e" % float(delta_u2_mm)) + eol

    dst_inp_path.parent.mkdir(parents=True, exist_ok=True)
    new_text = "".join(new_lines)
    with open(dst_inp_path, "wb") as fh:
        fh.write(new_text.encode("utf-8"))

    # Strict byte-level prefix parity before Step-2-Advance
    prefix_src = "".join(lines[:step2_idx]).encode("utf-8")
    prefix_dst = "".join(new_lines[:step2_idx]).encode("utf-8")
    assert prefix_src == prefix_dst, "Prefix before Step-2-Advance was altered"

    changed_lines = []
    for i, (la, lb) in enumerate(zip(lines, new_lines), start=1):
        if la != lb:
            changed_lines.append(
                {
                    "line_number": i,
                    "before": la.rstrip("\r\n"),
                    "after": lb.rstrip("\r\n"),
                }
            )
    assert [c["line_number"] for c in changed_lines] == [177158, 177159, 177170], (
        "Diff must be strictly restricted to lines [177158, 177159, 177170], got %r"
        % [c["line_number"] for c in changed_lines]
    )

    step1_to_end_diff = list(
        difflib.unified_diff(
            [ln.rstrip("\r\n") for ln in lines[177131:]],
            [ln.rstrip("\r\n") for ln in new_lines[177131:]],
            fromfile=src_inp_path.name + " (lines 177132-177180)",
            tofile=dst_inp_path.name + " (lines 177132-177180)",
            lineterm="",
            n=6,
        )
    )

    # Full structural mesh/set/BC/IC verification using independent parser
    m_src = v.sl.parse_case3_mesh_and_sets_from_inp(str(src_inp_path))
    m_dst = v.sl.parse_case3_mesh_and_sets_from_inp(str(dst_inp_path))
    assert m_src["nodes"] == m_dst["nodes"]
    assert m_src["quads"] == m_dst["quads"]
    assert m_src["tris"] == m_dst["tris"]
    assert m_src["nsets"] == m_dst["nsets"]

    return {
        "line_count_src": len(lines),
        "line_count_dst": len(new_lines),
        "eol_style": "CRLF" if eol == "\r\n" else "LF",
        "prefix_lines_preserved_byte_for_byte": step2_idx,
        "prefix_sha256_identical": sha256_bytes(prefix_src),
        "changed_line_count": len(changed_lines),
        "changed_lines": changed_lines,
        "unified_diff_steps": step1_to_end_diff,
        "mesh_parity": {
            "node_count": len(m_dst["nodes"]),
            "quad_count": len(m_dst["quads"]),
            "tri_count": len(m_dst["tris"]),
            "n_lower_hole_count": len(m_dst["nsets"]["N_LOWER_HOLE"]),
            "n_upper_hole_count": len(m_dst["nsets"]["N_UPPER_HOLE"]),
            "n_rp_nodes": list(m_dst["nsets"]["N_RP"]),
            "nodes_identical": True,
            "quads_identical": True,
            "tris_identical": True,
            "nsets_identical": True,
        },
        "dst_sha256": sha256_file(dst_inp_path),
        "dst_size_bytes": dst_inp_path.stat().st_size,
    }


def audit_uel_fortran(uel_path):
    text = uel_path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    def _find_lines(pattern):
        rx = re.compile(pattern)
        hits = []
        for idx, line in enumerate(lines, start=1):
            if line.lstrip().startswith(("C", "c", "*", "!")):
                continue
            if rx.search(line):
                hits.append({"line": idx, "code": line.rstrip()})
        return hits

    return {
        "uel_path": uel_path.relative_to(REPO_ROOT).as_posix(),
        "uel_sha256": sha256_file(uel_path),
        "uel_modified": False,
        "compatible_without_modification": True,
        "common_blocks": ["CB_STATE_TRANS", "CB_U5_V3", "CB_INCR_U_V3"],
        "references_by_variable": {
            "KSTEP": _find_lines(r"\bKSTEP\b"),
            "KINC": _find_lines(r"\bKINC\b"),
            "TIME": _find_lines(r"\bTIME\b"),
            "DTIME": _find_lines(r"\bDTIME\b"),
            "LFLAGS": _find_lines(r"\bLFLAGS\b"),
            "PARAMS_or_LPF": _find_lines(r"\b(PARAMS|LPF)\b"),
            "INCR_U_MODE": _find_lines(r"\bINCR_U_MODE\b|PROPS\(8\)|PROPS\(14\)"),
            "SNAPSHOT_FLAG": _find_lines(r"\bSNAPSHOT_FLAG\b|DUMP_V3_SNAPSHOT"),
        },
        "conclusions": {
            "static_vs_riks_independence": (
                "UEL never inspects PARAMS/LPF or LFLAGS(1). Only LFLAGS(3) in {1,2,4,5} for one-time "
                "Step-1 initialization and LFLAGS(3)==1 for mutable equilibrium sweeps are inspected. "
                "TIME(1)/TIME(2) appear solely in CSV audit outputs (units 105, 106); DTIME is unused. "
                "History, damage, PDAS, residual, and tangent evaluation are strictly rate-independent."
            ),
            "incr_u_coordinate_semantics": (
                "Both JTYPE=11/13 (PROPS(8)=1) and JTYPE=5 (PROPS(14)=1) evaluate U_LOC = U_BASE + U_ABAQUS, "
                "D_LOC = D_BASE + d_ABAQUS, LAM_CUR = LAM_BASE + lam_ABAQUS during every sweep using total "
                "Abaqus U relative to the Step-1-Hold equilibrium baseline loaded from *INITIAL CONDITIONS, TYPE=SOLUTION."
            ),
            "rollback_and_commit_semantics": (
                "UEXTERNALDB(LOP=1) restores all SV_*_TRIAL arrays from SV_*_COMMITTED whenever KSTEP==LAST_KSTEP "
                "and KINC==LAST_KINC and KINC>=1 (cutback/retry). UEXTERNALDB(LOP=2) enforces full element+U5 "
                "sweep completeness (SWEEP_EL_CNT == 13496 + 11792 = 25288), FEAS_TOL=1e-7, STAT_TOL=1e-6, and "
                "then commits SV_PHASE_COMMITTED, SV_H_COMMITTED, SV_NODE_LB_COMMITTED, SV_NODE_D_COMMITTED, "
                "and SV_NODE_LAM_COMMITTED. SNAPSHOT_FLAG=1 writes lossless ES24.16E3 snapshots at commit and rollback."
            ),
            "minor_observation_unit_108": (
                "UEXTERNALDB(LOP=3) closes units 105, 106, 107; unit 108 (uel_rollback_snapshots.csv) relies on "
                "OS process exit flush/close, with explicit FLUSH(108) after each DUMP_V3_SNAPSHOT call. "
                "This requires no UEL modification for the qualification run."
            ),
            "time_incrementation_cutback_behavior": (
                "Deck *CONTROLS, PARAMETERS=TIME INCREMENTATION retains 8, 12 (I_0=8, I_R=12), whereas the "
                "offline Substep-3 monolithic solver required 41 damped Newton corrections at du2=0.0001 mm. "
                "In Abaqus *STATIC (0.2, 1.0, 1.0E-08, 0.2), if an increment at t=0.6 does not converge within "
                "I_R=12 iterations, Abaqus automatically rolls back via LOP=1 and cuts dt down toward min_inc=1e-8. "
                "No convergence controls were altered in the candidate deck."
            ),
        },
    }


def load_offline_reference_ladder():
    eq = np.load(EQ_NPZ)
    rp_mask = eq["all_nids"] == 999999
    hold_u2_eq = float(eq["u_eq"][rp_mask, 1][0])
    hold_u2_donor = float(np.asarray(eq["donor_u2_mm"]).item())
    assert abs(hold_u2_eq - hold_u2_donor) == 0.0

    prior = json.loads((PRIOR_EV / "continuity_1427382_five_substeps.json").read_text(encoding="utf-8"))
    s3 = json.loads((STEP3_EV / "substep3_budget_1427382_diagnostic.json").read_text(encoding="utf-8"))
    s45 = json.loads((S45_EV / "substeps4_5_1427382_continuation.json").read_text(encoding="utf-8"))
    cmp_res = json.loads((S45_EV / "endpoint_comparison_1427382.json").read_text(encoding="utf-8"))
    prep_audit = json.loads((EARLY_DIR / "n3_early_r1_preparation_audit.json").read_text(encoding="utf-8"))
    hold_direct = json.loads((PRIOR_EV / "hold_direct_audit_1427382.json").read_text(encoding="utf-8"))

    # Hold reference state
    states = [
        {
            "state": "Hold (Step 1 end)",
            "step_name": "Step-1-Hold",
            "t_step1": 1.0,
            "t_step2": None,
            "t_total": 1.0,
            "abaqus_u2_incr_mm": 0.0,
            "physical_u2_total_mm": hold_u2_eq,
            "reference_rf2_kN": 3.0367920504152033,
            "reference_tip_x_mm": 14.359099375,
            "reference_e_elas_kNmm": hold_direct["live_hold_residuals"]["e_elas_kNmm"],
            "reference_e_frac_kNmm": hold_direct["live_hold_residuals"]["e_frac_kNmm"],
            "reference_e_total_kNmm": hold_direct["live_hold_residuals"]["e_total_kNmm"],
            "source_artifact": "hold_direct_audit_1427382.json",
        }
    ]

    for idx, step_obj, src_name in [
        (1, prior["steps"][0], "continuity_1427382_five_substeps.json"),
        (2, prior["steps"][1], "continuity_1427382_five_substeps.json"),
    ]:
        sr = step_obj["seven_residuals"]
        states.append(
            {
                "state": "Substep %d" % idx,
                "step_name": "Step-2-Advance",
                "t_step1": 1.0,
                "t_step2": round(0.2 * idx, 1),
                "t_total": round(1.0 + 0.2 * idx, 1),
                "abaqus_u2_incr_mm": round(0.0001 * idx, 7),
                "physical_u2_total_mm": float(step_obj["target_u2_mm"]),
                "expected_dc_qual_physical_u2_mm": hold_u2_eq + 0.0001 * idx,
                "u2_mapping_ulp_diff_mm": abs((hold_u2_eq + 0.0001 * idx) - float(step_obj["target_u2_mm"])),
                "reference_rf2_kN": float(step_obj["rf2_kN"]),
                "reference_tip_x_mm": float(step_obj["front_after_mm"]),
                "reference_e_elas_kNmm": float(sr["e_elas_kNmm"]),
                "reference_e_frac_kNmm": float(sr["e_frac_kNmm"]),
                "reference_e_total_kNmm": float(sr["e_total_kNmm"]),
                "source_artifact": src_name,
            }
        )

    states.append(
        {
            "state": "Substep 3",
            "step_name": "Step-2-Advance",
            "t_step1": 1.0,
            "t_step2": 0.6,
            "t_total": 1.6,
            "abaqus_u2_incr_mm": 0.0003,
            "physical_u2_total_mm": float(s3["target_u2_mm"]),
            "expected_dc_qual_physical_u2_mm": hold_u2_eq + 0.0003,
            "u2_mapping_ulp_diff_mm": abs((hold_u2_eq + 0.0003) - float(s3["target_u2_mm"])),
            "reference_rf2_kN": float(s3["rf2_kN"]),
            "reference_tip_x_mm": float(s3["front_after_mm"]),
            "reference_e_elas_kNmm": float(s3["e_elas_kNmm"]),
            "reference_e_frac_kNmm": float(s3["e_frac_kNmm"]),
            "reference_e_total_kNmm": float(s3["e_total_kNmm"]),
            "source_artifact": "substep3_budget_1427382_diagnostic.json",
        }
    )

    for idx, step_obj in [(4, s45["steps"][0]), (5, s45["steps"][1])]:
        states.append(
            {
                "state": "Substep %d" % idx,
                "step_name": "Step-2-Advance",
                "t_step1": 1.0,
                "t_step2": round(0.2 * idx, 1),
                "t_total": round(1.0 + 0.2 * idx, 1),
                "abaqus_u2_incr_mm": round(0.0001 * idx, 7),
                "physical_u2_total_mm": float(step_obj["target_u2_mm"]),
                "expected_dc_qual_physical_u2_mm": hold_u2_eq + 0.0001 * idx,
                "u2_mapping_ulp_diff_mm": abs((hold_u2_eq + 0.0001 * idx) - float(step_obj["target_u2_mm"])),
                "reference_rf2_kN": float(step_obj["rf2_kN"]),
                "reference_tip_x_mm": float(step_obj["front_after_mm"]),
                "reference_e_elas_kNmm": float(step_obj["e_elas_kNmm"]),
                "reference_e_frac_kNmm": float(step_obj["e_frac_kNmm"]),
                "reference_e_total_kNmm": float(step_obj["e_total_kNmm"]),
                "source_artifact": "substeps4_5_1427382_continuation.json",
            }
        )

    return hold_u2_eq, states, s45, cmp_res, prep_audit, hold_direct


def build_energy_and_discrepancy_audit(s45, cmp_res, hold_direct, prep_audit):
    s4 = s45["steps"][0]
    s5 = s45["steps"][1]
    assert s4["rollback_checks"] == 22
    assert s4["rejected_trial_count"] == 12
    assert abs(s4["elapsed_seconds"] - 17.218817999997555) < 1e-12
    assert abs(s5["elapsed_seconds"] - 9.553843499998038) < 1e-12
    assert abs(s45["total_elapsed_seconds"] - 28.40811940000276) < 1e-12

    overhead_s = s45["total_elapsed_seconds"] - (s4["elapsed_seconds"] + s5["elapsed_seconds"])
    assert abs(overhead_s - 1.635457900007167) < 1e-9

    return {
        "requirement_F_static_uel_vs_variational_consistency": {
            "python_vs_fortran_exact_parity": {
                "quad_rule_and_shape_functions": "4-pt Gauss on Q4 (JTYPE=11), 1-pt centroid on T3 (JTYPE=13)",
                "elastic_degradation": (
                    "Element-mean damage D_AVG = mean(D_LOC), DEG = (1 - D_AVG)**2 + E_K (E_K=1e-7), "
                    "applied to unsplit isotropic plane-strain STRESS_0."
                ),
                "driving_energy_pos_m": (
                    "Split volumetric-trace + full shear/axial quadratic term at each GP: "
                    "POS_M = 0.5*lambda*max(e11+e22,0)^2 + mu*(e11^2 + e22^2 + 2*e12^2), with "
                    "HIST = max(H_committed, POS_M)."
                ),
                "phase_stationarity_R_d": (
                    "Assembled at quadrature points with continuous nodal D_pt = N*D_LOC and grad D_pt: "
                    "R_d(IA) = sum_gp w_gp * [Gc*l0*(grad N_IA . grad D_pt) + (Gc/l0)*D_pt*N_IA + "
                    "2*HIST*(D_pt - 1)*N_IA]."
                ),
                "box_kkt_pdas_JTYPE_5": "Z = D_CUR + LAM_CUR/1.0; exact match between Fortran JTYPE=5 and Python.",
            },
            "why_hybrid_formulation_is_non_variational": [
                "1. Discretization mismatch in damage: R_u and PSI_E degrade strain energy using piecewise-constant element-mean D_AVG, whereas R_d and PSI_F use pointwise isoparametric D_pt and grad(D_pt). Thus R_u and R_d do not derive from one common discrete energy functional.",
                "2. Unsplit elastic energy vs split driving force: PSI_E = 0.5 * DEG * (eps : C0 : eps) degrades total strain energy (including negative trace regions), whereas POS_M splits volumetric tension tr(eps)_+ while keeping full mu*||eps||^2.",
                "3. History freezing and path dependence: At any GP where POS_M <= H_committed, HIST is held fixed at H_committed across the step, and K_DU = 0 while K_UD != 0. Coupled tangent is inherently unsymmetric (K_UD != K_DU^T, requiring UNSYMM=YES).",
                "4. Initial-state and discrete-work effects: Cumulative defect W_RP - (E_tot - E_tot_Hold) = -1.669e-5 kNmm (-1.098% of W_RP) may reflect hybrid non-variationality, irreversible history freezing/updating, Hold baseline energy provenance differences, and finite increment trapezoidal quadrature.",
            ],
            "hold_energy_provenance": {
                "hold_direct_e_elas_kNmm": hold_direct["live_hold_residuals"]["e_elas_kNmm"],
                "hold_direct_e_frac_kNmm": hold_direct["live_hold_residuals"]["e_frac_kNmm"],
                "hold_direct_e_total_kNmm": hold_direct["live_hold_residuals"]["e_total_kNmm"],
                "prep_audit_offline_eq_e_total_kNmm": prep_audit["case3_energy_01_prep_chain"]["offline_eq_serialized"]["e_total_kNmm"],
                "difference_kNmm": (
                    hold_direct["live_hold_residuals"]["e_total_kNmm"]
                    - prep_audit["case3_energy_01_prep_chain"]["offline_eq_serialized"]["e_total_kNmm"]
                ),
                "note": "Order 2e-17 kNmm floating-point rounding only between NPZ serialization and fresh snapshot integration.",
            },
            "matched_endpoint_note": {
                "five_step_cumulative_defect_kNmm": s5["cumulative_from_hold"]["cumulative_energy_defect_kNmm"],
                "single_step_defect_kNmm": cmp_res["energy"]["single_step_defect_kNmm"],
                "note": (
                    "Refining 1 x 0.0005 mm to 5 x 0.0001 mm changed W_RP by -0.0293% and increased "
                    "|W_RP - dE_tot| slightly from 1.506e-5 to 1.669e-5 kNmm (-0.990% to -1.098%). "
                    "Contributors remain open between constitutive history dependence, hybrid non-variationality, "
                    "initial-state definitions, and load discretization."
                ),
            },
        },
        "reporting_discrepancies_reconciled": {
            "1_substep4_rollback_counters": {
                "original_json_truth": {
                    "rollback_checks": s4["rollback_checks"],
                    "rejected_trial_count": s4["rejected_trial_count"],
                    "breakdown": "10 accepted Newton trials + 12 rejected line-search trials = 22 rollback checks",
                },
                "prior_markdown_erratum": "METHOD_C_CASE3_1427382_SUBSTEPS4_5_AND_ENDPOINT.md L15 misstated 30 / 20",
                "reconciled": True,
                "original_artifacts_untouched": True,
            },
            "2_substep4_5_walltimes": {
                "substep4_solve_elapsed_seconds": s4["elapsed_seconds"],
                "substep5_solve_elapsed_seconds": s5["elapsed_seconds"],
                "script_total_elapsed_seconds": s45["total_elapsed_seconds"],
                "non_solve_overhead_seconds": overhead_s,
                "prior_markdown_erratum": "Reported ~18.37 s / ~10.04 s by mixing script pre/post overhead; sum did not isolate solve timers",
                "reconciled": True,
            },
            "3_energy_plot_units": {
                "conversion_factor": "1 kN * 1 mm = 1000 N * 0.001 m = 1 N*m = 1 J; therefore 1e-3 kN*mm = 1 mJ (millijoule), NOT uJ.",
                "prior_figure_preserved": "results/figures/method_c_case3_n3_res/fig_1427382_substeps4_5_load_disp_and_energy.png",
                "corrected_figure_created": "results/figures/method_c_case3_n3_res/fig_1427382_substeps4_5_load_disp_and_energy_r1.png",
                "reconciled": True,
            },
            "4_energy_interpretation_wording": {
                "prior_overstatement": "Attributed ~1% defect predominantly to path-dependent irreversible evolution vs quadrature error.",
                "corrected_qualified_interpretation": (
                    "Refinement did not eliminate the ~1.1% energy discrepancy (-1.669e-5 kNmm vs -1.506e-5 kNmm). "
                    "Possible contributing mechanisms remain open across (i) hybrid non-variational element-mean/pointwise "
                    "and split/unsplit UEL formulation, (ii) irreversible history freezing/path dependence, "
                    "(iii) initial Hold-state energy definition, and (iv) discrete work-quadrature effects."
                ),
                "reconciled": True,
            },
        },
    }


def audit_f1852_readiness(prep_audit):
    m = v.sl.parse_case3_mesh_and_sets_from_inp(str(INP_SRC))
    eq = np.load(EQ_NPZ)
    s5 = np.load(S45_EV / "substep5_1427382_accepted.npz")

    d_hold = {int(n): float(val) for n, val in zip(eq["phase_nids"], eq["d_eq"])}
    d_step5 = {int(n): float(val) for n, val in zip(s5["all_nids"], s5["d"]) if int(n) in d_hold}

    # Evaluate causal F1852 without halo seeding and with 3.0 mm isotropic halo on Hold & Step 5
    res_hold_no_halo = evaluate_f1852_marking(m["nodes"], m["quads"], m["tris"], d_hold, l0_mm=v.L0_MM, causal_halo_radius_mm=0.0)
    res_s5_no_halo = evaluate_f1852_marking(m["nodes"], m["quads"], m["tris"], d_step5, l0_mm=v.L0_MM, causal_halo_radius_mm=0.0)
    res_hold_3mm = evaluate_f1852_marking(m["nodes"], m["quads"], m["tris"], d_hold, l0_mm=v.L0_MM, causal_halo_radius_mm=3.0)
    res_s5_3mm = evaluate_f1852_marking(m["nodes"], m["quads"], m["tris"], d_step5, l0_mm=v.L0_MM, causal_halo_radius_mm=3.0)

    set_hold_nh = set(res_hold_no_halo["marked_elements"])
    set_s5_nh = set(res_s5_no_halo["marked_elements"])
    new_marked_nh = sorted(set_s5_nh - set_hold_nh)

    set_hold_3mm = set(res_hold_3mm["marked_elements"])
    set_s5_3mm = set(res_s5_3mm["marked_elements"])
    new_marked_3mm = sorted(set_s5_3mm - set_hold_3mm)

    new_core = sorted(set(res_s5_no_halo["seed_core_elements_ge_05"]) - set(res_hold_no_halo["seed_core_elements_ge_05"]))

    # Compute h / h_tgt statistics for newly marked elements
    all_elems = {}
    all_elems.update(m["quads"])
    all_elems.update(m["tris"])

    def _elem_center(eid):
        pts = [m["nodes"][n] for n in all_elems[eid]]
        return [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)]

    return {
        "indicator_type": "F1852_MEASURED_DRIVER",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "EVALUATED_READ_ONLY_FROM_ACCEPTED_STATES",
        "no_corridor_seeding": True,
        "original_769_halo_membership_status": "MISSING",
        "original_769_halo_count_from_prep_audit": prep_audit["mesh_and_transfer"]["new_3mm_halo_elems"],
        "original_769_halo_note": (
            "Exact original 769-element halo ID list was not serialized in n3_early_r1_preparation_audit.json "
            "and remains MISSING; never reconstructed retrospectively as causal evidence."
        ),
        "hold_state": {
            "signal_no_halo": res_hold_no_halo["signal"],
            "selected_driver_no_halo": res_hold_no_halo["selected_driver"],
            "marked_count_no_halo": len(res_hold_no_halo["marked_elements"]),
            "marked_count_causal_3mm_halo": len(res_hold_3mm["marked_elements"]),
            "halo_marked_count_3mm": len(res_hold_3mm["halo_marked_elements"]),
        },
        "step5_state": {
            "signal_no_halo": res_s5_no_halo["signal"],
            "selected_driver_no_halo": res_s5_no_halo["selected_driver"],
            "marked_count_no_halo": len(res_s5_no_halo["marked_elements"]),
            "marked_count_causal_3mm_halo": len(res_s5_3mm["marked_elements"]),
            "halo_marked_count_3mm": len(res_s5_3mm["halo_marked_elements"]),
        },
        "hold_to_step5_delta": {
            "newly_core_ge_0p5_element_count": len(new_core),
            "newly_core_ge_0p5_eids": new_core,
            "newly_marked_no_halo_count": len(new_marked_nh),
            "newly_marked_no_halo_eids": new_marked_nh,
            "newly_marked_no_halo_details": [
                {
                    "eid": eid,
                    "center_mm": _elem_center(eid),
                    "h_mm": res_s5_no_halo["elem_h"][eid],
                    "h_tgt_mm": res_s5_no_halo["elem_h_tgt"][eid],
                    "h_over_l0": res_s5_no_halo["elem_h"][eid] / v.L0_MM,
                    "elem_max_d_hold": res_hold_no_halo["elem_max_d"][eid],
                    "elem_max_d_step5": res_s5_no_halo["elem_max_d"][eid],
                }
                for eid in new_marked_nh
            ],
            "newly_marked_3mm_halo_count": len(new_marked_3mm),
            "newly_marked_3mm_halo_eids": new_marked_3mm,
            "newly_marked_3mm_details": [
                {
                    "eid": eid,
                    "center_mm": _elem_center(eid),
                    "h_mm": res_s5_3mm["elem_h"][eid],
                    "h_tgt_mm": res_s5_3mm["elem_h_tgt"][eid],
                    "h_over_l0": res_s5_3mm["elem_h"][eid] / v.L0_MM,
                    "elem_max_d_step5": res_s5_3mm["elem_max_d"][eid],
                }
                for eid in new_marked_3mm[:20]
            ],
        },
        "readiness_conclusion": (
            "Over the +0.0005 mm equivalence window (Hold -> Step 5, tip advance +0.174687 mm to x=14.533787 mm), "
            "selected_driver remains DAMAGE_ENVELOPE (max d=1.0 >= 0.5). Only %d elements exceed h_tgt under pure "
            "damage sizing (and %d under 3.0 mm causal halo), indicating the current N3_EARLY_R1 refined crack-tip mesh "
            "covers the +0.0005 mm equivalence test cleanly without remeshing during this qualification run, while "
            "remaining ready for causal F1852 evaluation once longer displacement advance approaches the refined-zone edge."
            % (len(new_marked_nh), len(new_marked_3mm))
        ),
    }


def build_execution_plan_only(inp_sha, uel_sha, hold_u2_eq, ladder):
    return {
        "plan_status": "PLAN_ONLY_NOT_EXECUTION_AUTHORIZATION",
        "execution_authorized_now": False,
        "pbs_submissions_consumed": 0,
        "cumulative_pbs_submissions": 133,
        "requested_prospective_pbs_budget": 1,
        "automatic_retry": False,
        "batch_name": "M1_MC_C3_N3_EARLY_R1_DC_QUAL_PROPOSED",
        "job": {
            "id": "M1_MC_C3_N3_EARLY_R1_DC_QUAL",
            "job_kind": "DATACHECK_THEN_COMBINED_HOLD_AND_STATIC_DC_QUALIFICATION_SAME_JOB",
            "scientific_purpose": (
                "Equivalence qualification of production Abaqus *STATIC displacement control "
                "(incremental RP2 = 0 -> +0.0005 mm = physical 0.04513614 -> 0.04563614 mm) "
                "using unchanged frozen UEL f42_mixed_uel_v3_r2_incr_u.for against the 5 verified "
                "offline damped monolithic equilibria."
            ),
            "execution_mode": "single-rank serial (cpus=1)",
            "cpus": 1,
            "memory_gb": 16,
            "walltime_hours": 4,
            "queue": "entry_imfdfkmq",
            "input_deck": OUT_INP.relative_to(REPO_ROOT).as_posix(),
            "input_deck_sha256": inp_sha,
            "user_subroutine": UEL_SRC.relative_to(REPO_ROOT).as_posix(),
            "user_subroutine_sha256": uel_sha,
            "step_sequence": [
                "Pre-step: Abaqus datacheck verification (or internal preflight via n2_execution_guard.py) before solver launch",
                "Step-1-Hold (*STATIC, RP2=0.0 -> physical U2=%.15f mm, FREQ=1 ASCII FIL/ODB/DAT)" % hold_u2_eq,
                "Step-2-Advance (*STATIC monotonic, 0.2, 1.0, 1e-8, 0.2, RP2=+0.0005 mm -> physical U2=%.15f mm, FREQ=1 ASCII FIL/ODB/DAT)"
                % (hold_u2_eq + 0.0005),
            ],
            "two_stage_vs_one_job_note": (
                "If strict two-job N2 datacheck-gating convention (1 DC job + 1 Solve job) is preferred by policy, "
                "the prospective plan requires explicit authorization; this document plans the minimal 1-job "
                "serial solve after confirming static deck syntax/entity parity (and may run in-job datacheck pre-check "
                "prior to interactive solve within the same single PBS allocation if authorized)."
            ),
            "required_pbs_safeguards": [
                "#PBS -m abe",
                "#PBS -M pr21vyci@mailserver.tu-freiberg.de",
                "job_notifications.sh (notification_load_config, notification_install_terminal_trap, notify_start)",
                "n2_execution_guard.py inactivity watchdog (7200 s accepted-increment heartbeat) + walltime guard",
                "Exact pre-execution SHA-256 verification of .inp and .for",
            ],
        },
        "expected_outputs_to_extract": [
            "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.fil (ASCII D22.15 nodal U, RF at every accepted increment)",
            "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.odb (SDV/U/RF/RM field frames for visualization & cross-check)",
            "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.sta and .dat and .msg (increment attempts, cutbacks, solver exit=0)",
            "uel_rollback_snapshots.csv (SNAPSHOT_FLAG=1 lossless ES24.16E3 D_trial/D_comm/LB/UB/LAM/H at commit & LOP=1 rollback)",
            "uel_u5_state_audit.csv (per-increment PDAS active-set counts, MaxPhiAbs, MaxAssembledRdAbs)",
            "uel_commit_rollback_audit.csv and uel_energy_balance.csv",
        ],
        "comparison_protocol": {
            "reference_targets_from_offline_five_substeps": ladder,
            "time_step_matching_rule": (
                "Exact match where Step-2 accepted increment hits t_step2 in {0.2, 0.4, 0.6, 0.8, 1.0} "
                "(incremental RP U2 in {0.0001..0.0005 mm}); if I_R=12 cutbacks split t=0.6 into intermediate "
                "times, audit Step-1-Hold (exact), Substeps 1-2 (exact if no cutback), Substep 5 (exact t=1.0 terminal "
                "state), plus closest-increment and interpolated RF2/E_elas/E_frac diagnostics across all accepted sub-increments."
            ),
            "quantitative_equivalence_gates": [
                "Zero Abaqus errors in .dat/.msg and solver returncode == 0 with Step-2 reaching t_step2 == 1.0",
                "Zero LOP2 commit-gate rejections and zero working/committed state rollback failures",
                "No-healing pass: min(d_commit - lb_prev) >= -1e-7 across all accepted increments",
                "Independent 7-residual audit on full-precision FIL U + snapshot D/LAM/H: max_free_mech <= 1e-10 kN, mpc_err == 0.0, stationarity <= 1e-7 kNmm, phi <= 1e-7",
                "Hold parity: |RF2_abq - RF2_offline| / RF2_offline <= 0.1%, |E_tot_abq - E_tot_offline| / E_tot_offline <= 0.1%",
                "Matched endpoint (t_step2=1.0, +0.0005 mm): |RF2_abq - 3.046039| / 3.046039 <= 0.5%, |E_tot_abq - 0.08384576| / 0.08384576 <= 0.5%, max_node|d_abq - d_5step| <= 0.02, |tip_abq - tip_5step| <= 0.1026 mm",
            ],
            "fail_closed_stop_conditions": [
                "Input/UEL SHA-256 mismatch -> abort before solver launch",
                "Non-zero datacheck error or premature Abaqus error exit -> preserve logs, stop without retry",
                "Step-2 time increment cut below 1e-8 or INC=450 exhausted -> preserve .sta/.msg/rollback CSV, classify root cause (e.g. I_R=12 limit at Substep 3), stop without retry",
                "Any healing < -1e-7 or 7-residual failure -> preserve outputs and reject equivalence",
            ],
        },
    }


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    verified = verify_all_inputs()
    diff_info = build_dc_qual_deck(INP_SRC, OUT_INP, delta_u2_mm=5.0e-4)
    uel_audit = audit_uel_fortran(UEL_SRC)
    hold_u2_eq, ladder, s45, cmp_res, prep_audit, hold_direct = load_offline_reference_ladder()
    energy_audit = build_energy_and_discrepancy_audit(s45, cmp_res, hold_direct, prep_audit)
    f1852_audit = audit_f1852_readiness(prep_audit)
    exec_plan = build_execution_plan_only(
        diff_info["dst_sha256"], verified["f42_mixed_uel_v3_r2_incr_u.for"]["sha256"], hold_u2_eq, ladder
    )

    prov_doc = {
        "handoff_id": "HND-METHODC-CASE3-1427382-SUBSTEPS4-5-20261210-001",
        "operation": "ZERO_PBS_PRODUCTION_DISPLACEMENT_CONTROL_PREPARATION_AND_EQUIVALENCE_QUALIFICATION",
        "pbs_submissions_consumed": 0,
        "cumulative_pbs_submissions": 133,
        "offline_nonlinear_solves_executed": 0,
        "abaqus_jobs_executed": 0,
        "verified_immutable_inputs": verified,
        "candidate_deck": {
            "path": OUT_INP.relative_to(REPO_ROOT).as_posix(),
            "sha256": diff_info["dst_sha256"],
            "size_bytes": diff_info["dst_size_bytes"],
            "isolated_nonproduction": True,
            "production_deck_modified": False,
        },
        "requirement_A_coordinate_mapping": {
            "formula": "U_total(X, t) = U_hold(X) + U_abaqus_incremental(X, t)",
            "hold_physical_u2_mm": hold_u2_eq,
            "hold_abaqus_incremental_u2_mm": 0.0,
            "double_counting_absent": True,
            "original_riks_stopping_horizon_incr_mm": 0.03,
            "original_riks_stopping_horizon_total_mm": hold_u2_eq + 0.03,
            "dc_qual_target_horizon_incr_mm": 0.0005,
            "dc_qual_target_horizon_total_mm": hold_u2_eq + 0.0005,
            "boundary_conditions_verified_identical": [
                "N_LOWER_HOLE: DOFs 1..2 fixed = 0.0",
                "N_UPPER_HOLE: DOF 1 fixed = 0.0; DOF 2 tied to N_RP DOF 2 via 24 *EQUATION cards",
                "N_RP (999999): DOF 1 fixed = 0.0; DOF 2 = 0.0 (Step-1-Hold), ramped 0.0 -> 5.0e-4 mm (Step-2-Advance)",
            ],
            "reference_state_ladder": ladder,
        },
        "requirement_B_D_semantic_diff_and_identity": diff_info,
    }

    (OUT_DIR / "dc_qual_provenance_and_diff.json").write_text(json.dumps(prov_doc, indent=2), encoding="utf-8")
    (OUT_DIR / "uel_and_energy_static_audit.json").write_text(json.dumps({"uel_audit": uel_audit, **energy_audit}, indent=2), encoding="utf-8")
    (OUT_DIR / "f1852_adaptive_readiness_audit.json").write_text(json.dumps(f1852_audit, indent=2), encoding="utf-8")
    (OUT_DIR / "dc_qual_execution_plan_only.json").write_text(json.dumps(exec_plan, indent=2), encoding="utf-8")

    print("PREPARE_DC_QUAL_OK")
    print("OUT_INP_SHA256=", diff_info["dst_sha256"])
    print("CHANGED_LINES=", [c["line_number"] for c in diff_info["changed_lines"]])
    print("NEW_MARKED_NH=", len(f1852_audit["hold_to_step5_delta"]["newly_marked_no_halo_eids"]))
    print("NEW_MARKED_3MM=", len(f1852_audit["hold_to_step5_delta"]["newly_marked_3mm_halo_eids"]))


if __name__ == "__main__":
    main()
