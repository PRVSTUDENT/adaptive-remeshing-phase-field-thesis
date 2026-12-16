#!/usr/bin/env python3
"""Build P0 Case 1 C00 EXP_V5_R1 Admissible Donor V2 Package (P0-R02 & P0-R03 Closure).

Preserves the original P0_case1_c00_exp5_r1_donor draft and P0_case1_c00_exp5_donor
completely untouched as historical evidence.

Key scientific upgrades closing P0-R02 and P0-R03 with ZERO modifications to EXP_V5_R1 (40D3803C):
  1. Step-1 uses piecewise-linear *AMPLITUDE, NAME=RAMP_HOLD_C1_DONOR:
       - t = 0.00 -> 0.20 (100 incs, dt=0.002): linear ramp u2 = 0.0 -> 0.005000 mm (elastic)
       - t = 0.20 -> 0.90 (350 incs, dt=0.002): fine ramp u2 = 0.005000 -> 0.008850 mm
         (strictly pre-peak on rising branch dRF2/du2 > 0 where historical 1429164 reached
          d_max = 0.537 > 0.50 F1852 damage-envelope threshold before unstable softening)
       - t = 0.90 -> 1.00 (50 incs, dt=0.002): FIXED-DISPLACEMENT STAGGERED EQUILIBRATION HOLD
         at u2 = 0.008850 mm so staggered d_commit -> d_trial & H_commit -> H_trial converge to
         a coupled fixed point satisfying newly-committed mechanical equilibrium ||T_u^T K(d_commit) u||_inf <= 1e-7 kN
         and constrained phase-field KKT stationarity <= 1e-6 kN*mm (P0-R02).
  2. At the EXACT Step-1 terminal increment (Step=1, Inc=500, t=1.00, u2=0.008850 mm), unchanged
     EXP_V5_R1 (40D3803C) automatically publishes the authenticated 64-bit double-precision
     cb_committed_state_v3.bin + cb_hold_receipt_v3.manifest (all 2,988 DN_C/D_LB_N/D_UB_N/ACT_L/ACT_U
     and all 4*2,906 = 11,624 SV_H_COMMITTED GP values), coinciding identically with FREQ=5 DAT
     nodal U1/U2/U3, FREQ=1 ODB U/RF/SDV/MISESERI, FREQ=10 *RESTART, and 100% .msg double-precision
     commit audit (P0-R03).
  3. Step-2 continues u2 = 0.008850 -> 0.010000 mm (250 incs, dt=0.004) to complete fracture on the
     fixed C00 mesh (internal same-formulation reference) without altering Step-1's published snapshot.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys

REPO_ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
A6_MAT = (
    REPO_ROOT
    / "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_IRR_EXP_OBSTACLE_V1/run_irr_exp_obstacle_v1_matrix.py"
)

sys.path.insert(0, str(HERE))
import shared_deck_and_pkg_builder_v2 as bld  # noqa: E402
import build_p0_case1_exp5_r1_package as p0v1  # noqa: E402

EXP_V5_R1_REL = p0v1.EXP_V5_R1_REL
EXP_V5_R1_SHA256 = p0v1.EXP_V5_R1_SHA256
EXP_V5_R1_ANCHOR = p0v1.EXP_V5_R1_ANCHOR

OLD_P0_V1_INP = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor/dc/PK_C1_C00_EXP5R1_DONOR.inp"
CANON_C1_INP = REPO_ROOT / "models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_COARSE_JOB1.inp"
OUT_ROOT = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v2"

U2_DONOR_MM = 0.008850
AMP_AT_0P20 = 0.005000 / U2_DONOR_MM  # 0.5649717514124294


def _sha256_lower(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().lower()


def _sha256_file_lower(path: Path) -> str:
    return _sha256_lower(path.read_bytes())


def build_p0_v2_deck(out_inp: Path) -> str:
    txt = OLD_P0_V1_INP.read_text(encoding="utf-8")
    assert _sha256_file_lower(OLD_P0_V1_INP).upper() == "DB80981EC006F94F91AB67672806BA66A1D87E5D3F88BED516CFE5B6A24D103E"

    old_steps_block = """*STEP, NAME=Step-1, NLGEOM=NO, INC=1000
*STATIC
0.05, 1.0, 1.0e-7, 0.05
*BOUNDARY
N_BOTTOM, 2, 2, 0.0
N_PIN, 1, 1, 0.0
N_TOP, 1, 1, 0.0
N_RP, 2, 2, 0.005000
*RESTART, WRITE, FREQUENCY=10
*OUTPUT, FIELD, FREQUENCY=1
*NODE OUTPUT, NSET=N_PHYS
U
*NODE OUTPUT, NSET=N_RP
U, RF
*NODE OUTPUT, NSET=N_BOTTOM
RF
*ELEMENT OUTPUT, ELSET=umatelem
MISESERI, MISESAVG, S, EVOL, SDV
*NODE PRINT, FREQ=1, NSET=N_RP
U2, RF2
*NODE PRINT, FREQ=5, NSET=N_PHYS
U1, U2, U3
*END STEP
*STEP, NAME=Step-2, NLGEOM=NO, INC=5000
*STATIC
0.002, 1.0, 1.0e-9, 0.002
*BOUNDARY, OP=MOD
N_RP, 2, 2, 0.010000
*RESTART, WRITE, FREQUENCY=10
*OUTPUT, FIELD, FREQUENCY=1
*NODE OUTPUT, NSET=N_PHYS
U
*NODE OUTPUT, NSET=N_RP
U, RF
*NODE OUTPUT, NSET=N_BOTTOM
RF
*ELEMENT OUTPUT, ELSET=umatelem
MISESERI, MISESAVG, S, EVOL, SDV
*NODE PRINT, FREQ=1, NSET=N_RP
U2, RF2
*NODE PRINT, FREQ=5, NSET=N_PHYS
U1, U2, U3
*END STEP"""

    new_steps_block = f"""*AMPLITUDE, NAME=RAMP_HOLD_C1_DONOR
0.0, 0.0, 0.20, {AMP_AT_0P20:.16f}, 0.90, 1.0, 1.0, 1.0
*STEP, NAME=Step-1, NLGEOM=NO, INC=2000
*STATIC
0.002, 1.0, 1.0e-9, 0.002
*BOUNDARY
N_BOTTOM, 2, 2, 0.0
N_PIN, 1, 1, 0.0
N_TOP, 1, 1, 0.0
*BOUNDARY, AMPLITUDE=RAMP_HOLD_C1_DONOR
N_RP, 2, 2, {U2_DONOR_MM:.6f}
*RESTART, WRITE, FREQUENCY=10
*OUTPUT, FIELD, FREQUENCY=1
*NODE OUTPUT, NSET=N_PHYS
U
*NODE OUTPUT, NSET=N_RP
U, RF
*NODE OUTPUT, NSET=N_BOTTOM
RF
*ELEMENT OUTPUT, ELSET=umatelem
MISESERI, MISESAVG, S, EVOL, SDV
*NODE PRINT, FREQ=1, NSET=N_RP
U2, RF2
*NODE PRINT, FREQ=5, NSET=N_PHYS
U1, U2, U3
*END STEP
*STEP, NAME=Step-2, NLGEOM=NO, INC=5000
*STATIC
0.004, 1.0, 1.0e-9, 0.004
*BOUNDARY, OP=MOD
N_RP, 2, 2, 0.010000
*RESTART, WRITE, FREQUENCY=10
*OUTPUT, FIELD, FREQUENCY=1
*NODE OUTPUT, NSET=N_PHYS
U
*NODE OUTPUT, NSET=N_RP
U, RF
*NODE OUTPUT, NSET=N_BOTTOM
RF
*ELEMENT OUTPUT, ELSET=umatelem
MISESERI, MISESAVG, S, EVOL, SDV
*NODE PRINT, FREQ=1, NSET=N_RP
U2, RF2
*NODE PRINT, FREQ=5, NSET=N_PHYS
U1, U2, U3
*END STEP"""

    assert old_steps_block in txt, "Step block not found in V1 deck"
    txt = txt.replace("EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR", "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V2", 1)
    txt = txt.replace("** Job Label: PK_C1_C00_EXP5R1_DONOR", "** Job Label: PK_C1_C00_EXP5R1_DONOR_V2", 1)
    txt = txt.replace(old_steps_block, new_steps_block, 1)
    assert "UR3" not in txt and "U, UR" not in txt and "N_RP, 1, 1" not in txt
    assert "*AMPLITUDE, NAME=RAMP_HOLD_C1_DONOR" in txt
    out_inp.parent.mkdir(parents=True, exist_ok=True)
    out_inp.write_bytes(txt.encode("utf-8"))
    return _sha256_file_lower(out_inp)


def write_checkpoint_contract(out_path: Path) -> str:
    contract = {
        "schema": "P0_CASE1_DONOR_CHECKPOINT_ACCEPTANCE_CONTRACT_V1",
        "closes": ["P0-R02", "P0-R03"],
        "target_job": "PK_C1_C00_EXP5R1_DONOR_V2",
        "uel_sha256": EXP_V5_R1_SHA256,
        "selected_donor_checkpoint": {
            "step": 1,
            "target_step_time": 1.0,
            "expected_increment_if_zero_cutbacks": 500,
            "prescribed_u2_mm": U2_DONOR_MM,
            "u2_tolerance_mm": 1e-9,
            "equilibration_hold_schedule": "RAMP_HOLD_C1_DONOR: t=0->0.20 (0->0.0050 mm), t=0.20->0.90 (0.0050->0.008850 mm), t=0.90->1.00 (50 constant-u2 staggered equilibration increments at 0.008850 mm)",
            "snapshot_acquisition_mechanism": (
                "Unchanged EXP_V5_R1 (40D3803C) publishes the authenticated 64-bit double-precision "
                "cb_committed_state_v3.bin + cb_hold_receipt_v3.manifest automatically at Step-1 terminal "
                "LOP=6. No arbitrary Step-2 checkpoint is authenticated by a Step-1 snapshot; the selected "
                "donor checkpoint IS the exact Step-1 terminal state where cb_committed_state_v3.bin is written, "
                "coinciding with FREQ=5 DAT nodal U1/U2/U3, FREQ=1 ODB U/RF/SDV/MISESERI, FREQ=10 *RESTART, "
                "and 100% .msg double-precision commit telemetry."
            ),
            "no_sdv2_substitution_rule": (
                "Rounded float32 overlay SDV2 is NEVER substituted for authenticated 64-bit committed GP "
                "history. Transfer to C01 MUST consume the 11,624 64-bit SV_H_COMMITTED(1..2906, 1..4) "
                "and 2,988 64-bit DN_C/D_LB_N values decoded directly from cb_committed_state_v3.bin, "
                "cross-checked against FREQ=1 ODB SDV2 and FREQ=5 DAT nodal U3."
            ),
        },
        "mandatory_transfer_admission_gates": {
            "G_CKPT_01_newly_committed_mechanical_equilibrium": {
                "formula": "||T_u^T K(d_commit) u_ckpt||_inf <= 1e-7 kN where d_commit is the NEWLY COMMITTED damage (SV_PHASE_COMMITTED from cb_committed_state_v3.bin at Step-1 end, NOT lagged d_{k-1})",
                "tolerance_kN": 1e-7,
                "case3_offline_ref_note_kN": 1e-10,
                "global_rf2_top_plus_bottom_tol_kN": 1e-7,
                "failure_disposition": "PROHIBIT_ADAPTIVE_TRANSFER_PRESERVE_AS_DIAGNOSTIC_ONLY",
            },
            "G_CKPT_02_committed_phase_kkt_stationarity": {
                "formula": "Constrained phase-field KKT residual evaluated using 64-bit DN_C, D_LB_N, D_UB_N, ACT_L, ACT_U, and 64-bit SV_H_COMMITTED(1..2906, 1..4) from cb_committed_state_v3.bin",
                "tolerance_kNmm": 1e-6,
                "failure_disposition": "PROHIBIT_ADAPTIVE_TRANSFER_PRESERVE_AS_DIAGNOSTIC_ONLY",
            },
            "G_CKPT_03_100pct_accepted_increment_irreversibility_and_bounds": {
                "channels": [
                    "All accepted increments in .msg double-precision A6-EXP_V1 commit audit (all 2,988 nodes: d_lb_viol <= 1e-7, d_ub_viol <= 1e-7)",
                    "All accepted increments in FREQ=1 ODB SDV1 (element-mean d, 0 healing > 1e-7) and SDV2 (4*2,906 GPs, min dH >= 0)",
                    "All FREQ=5 DAT physical-node U3 (2,988 nodes) and reconstructed bilinear GP d(xi,eta) (0 healing > 1e-7, bounds [-1e-7, 1+1e-7])",
                ],
                "tolerance": 1e-7,
                "failure_disposition": "PROHIBIT_ADAPTIVE_TRANSFER_PRESERVE_AS_DIAGNOSTIC_ONLY",
            },
            "G_CKPT_04_authenticated_64bit_snapshot_provenance": {
                "requirements": [
                    "cb_committed_state_v3.bin and cb_hold_receipt_v3.manifest exist at Step-1 terminal increment",
                    "Independent Python Fortran-IMIX8 recomputation matches IH, IH2 (obstacle), and IH3 (connectivity) bit-for-bit",
                    "Snapshot step/inc/u2 match selected donor checkpoint identically",
                    "All 11,624 64-bit SV_H_COMMITTED values match FREQ=1 ODB SDV2 within float32 precision (<= 1e-6 relative)",
                    "All 2,988 64-bit DN_C values match DAT nodal U3 within 1PE14.7 8-digit print precision (<= 1e-7)",
                ],
                "failure_disposition": "PROHIBIT_ADAPTIVE_TRANSFER_PRESERVE_AS_DIAGNOSTIC_ONLY",
            },
            "G_CKPT_05_causal_damage_trigger_threshold": {
                "requirement": "max(DN_C) >= 0.50 at Step-1 terminal u2 = 0.008850 mm (F1852 damage-envelope driver threshold) and specimen not yet completely fractured (RF2 > 0.20 kN)",
                "failure_disposition": "IF max(DN_C) < 0.50 OR PREMATURELY FRACTURED, PRESERVE AS DIAGNOSTIC AND PROPOSE REVISED STEP-1 TARGET u2 WITHOUT TRANSFERRING AN UNAUTHENTICATED STEP-2 STATE",
            },
            "G_CKPT_06_explicit_incremental_energy_accounting": {
                "requirements": [
                    "Report fixed-stiffness elastic identity |E_el - 0.5*RF2*u2| separately as diagnostic only (NOT work-energy balance)",
                    "Compute incremental and cumulative trapezoidal external work dW_ext = 0.5*(RF2_{k-1}+RF2_k)*(u2_k - u2_{k-1}) vs dE_el + dE_frac across Step-1 ramp, Step-1 hold, and Step-2 continuation",
                    "Quantify staggered-commit elastic release during ramp vs convergence toward <= 1e-7 kN*mm over the final constant-u2 equilibration hold increments",
                ],
                "unchanged_tolerance_kNmm": 1e-7,
            },
        },
        "if_later_checkpoint_needed_contingency": (
            "If u2=0.008850 mm does not satisfy G_CKPT_05 under EXP_V5_R1 (e.g., max(DN_C) < 0.50 because "
            "removing CE8D5EDC negative-d overshoots slightly shifts initiation load), the smallest necessary "
            "subsequent operation is a single revised Step-1 target u2 deck (still zero EXP_V5_R1 changes) "
            "submitted for separate exact-hash review — NEVER extracting an unauthenticated Step-2 frame."
        ),
    }
    out_path.write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
    return _sha256_file_lower(out_path).upper()


def main() -> int:
    uel_src = REPO_ROOT / EXP_V5_R1_REL
    assert _sha256_file_lower(uel_src).upper() == EXP_V5_R1_SHA256
    bounds, elems = p0v1.parse_p0_mesh_and_bounds()

    dc_dir = OUT_ROOT / "dc"
    sv_dir = OUT_ROOT / "solve"
    dc_dir.mkdir(parents=True, exist_ok=True)
    sv_dir.mkdir(parents=True, exist_ok=True)

    ckpt_contract_path = HERE / "P0_CASE1_DONOR_CHECKPOINT_ACCEPTANCE_CONTRACT.json"
    ckpt_contract_sha = write_checkpoint_contract(ckpt_contract_path)

    inp_name = "PK_C1_C00_EXP5R1_DONOR_V2.inp"
    inp_sha = build_p0_v2_deck(dc_dir / inp_name)
    shutil.copy2(dc_dir / inp_name, sv_dir / inp_name)
    assert _sha256_file_lower(sv_dir / inp_name) == inp_sha

    for d in (dc_dir, sv_dir):
        shutil.copy2(uel_src, d / uel_src.name)
        shutil.copy2(REPO_ROOT / bld.NOTIF_SH_REL, d / "job_notifications.sh")
        shutil.copy2(REPO_ROOT / bld.GUARD_PY_REL, d / "n2_execution_guard.py")

    dc_run_dir = "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_dc"
    sv_run_dir = "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_solve"

    dc_contract = p0v1.write_p0_contracts(
        dc_dir,
        job_name="PK_C1_C00_EXP5R1_DONOR_V2_DC",
        inp_sha256_upper=inp_sha.upper(),
        campaign_id="CROSSBENCH_EXP_V5_R1_P0_CASE1_V2",
        operation_id="P0_C1_C00_EXP5R1_DONOR_V2_DC",
        attempt_id="P0-C1-C00-EXP5R1-V2-DC-0001",
        auth_id="P0-C1-C00-EXP5R1-V2-DC-AUTH-0001",
        bounds=bounds,
        elems=elems,
    )
    sv_contract = p0v1.write_p0_contracts(
        sv_dir,
        job_name="PK_C1_C00_EXP5R1_DONOR_V2",
        inp_sha256_upper=inp_sha.upper(),
        campaign_id="CROSSBENCH_EXP_V5_R1_P0_CASE1_V2",
        operation_id="P0_C1_C00_EXP5R1_DONOR_V2_SOLVE",
        attempt_id="P0-C1-C00-EXP5R1-V2-SOLVE-0001",
        auth_id="P0-C1-C00-EXP5R1-V2-SOLVE-AUTH-0001",
        bounds=bounds,
        elems=elems,
    )

    dc_pbs = dc_dir / "submit_PK_C1_C00_EXP5R1_DONOR_V2_DC.pbs"
    sv_pbs = sv_dir / "submit_PK_C1_C00_EXP5R1_DONOR_V2.pbs"
    dc_pbs_sha = p0v1.write_p0_pbs(
        dc_pbs,
        job_base="PK_C1_C00_EXP5R1_DONOR_V2",
        run_dir=dc_run_dir,
        inp_name=inp_name,
        uel_name=uel_src.name,
        walltime_hours=1,
        reservation_id="RES-M1P0-C1-C00-EXP5R1-V2-DC-0001",
        datacheck=True,
        expected_inp_sha256=inp_sha.upper(),
        expected_uel_sha256=EXP_V5_R1_SHA256,
    )
    sv_pbs_sha = p0v1.write_p0_pbs(
        sv_pbs,
        job_base="PK_C1_C00_EXP5R1_DONOR_V2",
        run_dir=sv_run_dir,
        inp_name=inp_name,
        uel_name=uel_src.name,
        walltime_hours=2,
        reservation_id="RES-M1P0-C1-C00-EXP5R1-V2-SOLVE-0001",
        datacheck=False,
    )

    def _build_manifest(stage: int):
        is_dc = stage == 1
        d = dc_dir if is_dc else sv_dir
        job_id = "PK_C1_C00_EXP5R1_DONOR_V2_DC" if is_dc else "PK_C1_C00_EXP5R1_DONOR_V2"
        run_dir = dc_run_dir if is_dc else sv_run_dir
        pbs_p = dc_pbs if is_dc else sv_pbs
        pbs_sha = dc_pbs_sha if is_dc else sv_pbs_sha
        csum = dc_contract if is_dc else sv_contract
        wall_h = 1 if is_dc else 2
        cmd = (
            f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
            f'-RemoteCommand "qsub -q entry_imfdfkmq {run_dir}/{pbs_p.name}"'
        )
        cmd_sha = _sha256_lower(" ".join(cmd.strip().split()).encode("utf-8"))
        files = {
            inp_name: inp_sha,
            uel_src.name: EXP_V5_R1_SHA256.lower(),
            "job_notifications.sh": _sha256_file_lower(d / "job_notifications.sh"),
            "n2_execution_guard.py": _sha256_file_lower(d / "n2_execution_guard.py"),
            pbs_p.name: pbs_sha,
        }
        files.update(csum["contract_files"])
        man = {
            "adapter": "mode1-exp-v5-g0-patch-v1",
            "batch_name": "M1_P0_C1_C00_EXP5R1_DONOR_V2_DC" if is_dc else "M1_P0_C1_C00_EXP5R1_DONOR_V2",
            "scientific_scope": "MODE1",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1_V2",
            "operation_id": "P0_C1_C00_EXP5R1_DONOR_V2_DC" if is_dc else "P0_C1_C00_EXP5R1_DONOR_V2_SOLVE",
            "g0_qualification_contract": (
                "EXP_V5_R1_P0_C1_C00_V2_DC_EXACT_BINDING_V1" if is_dc else "EXP_V5_R1_P0_C1_C00_V2_SOLVE_EXACT_BINDING_V1"
            ),
            "execution_authorization_status": "NON_EXECUTABLE_DRAFT_PENDING_INDEPENDENT_REVIEW",
            "donor_checkpoint_acceptance_contract": {
                "path": "results/validation/cross_benchmark_resolution_v2/P0_CASE1_DONOR_CHECKPOINT_ACCEPTANCE_CONTRACT.json",
                "sha256": ckpt_contract_sha,
                "selected_checkpoint_step": 1,
                "selected_checkpoint_u2_mm": U2_DONOR_MM,
                "equilibration_hold_increments": 50,
            },
            "supersedes_non_executable_draft": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor (preserved untouched)",
            "stage": stage,
            "stage_kind": "HOLD_DATACHECK" if is_dc else "DONOR_SOLVE",
            "stage_job_name": job_id,
            "remote_run_dir": run_dir,
            "max_submissions": 1,
            "automatic_retry": False,
            "geometry_and_physics_provenance": {
                "canonical_source_deck": "models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_COARSE_JOB1.inp",
                "canonical_source_sha256": _sha256_file_lower(CANON_C1_INP).upper(),
                "specimen": "Canonical Case 1 straight edge-notched 1.0 x 1.0 mm plate, 0.5 mm open slit at y = 0.5 mm, NO hole",
                "mesh": "2,988 nodes, 2,818 Q4 + 88 T3 = 2,906 physical elements (0 hanging equations, verified node/element/slit exact match)",
                "material": "E = 210.0 GPa, nu = 0.30, Gc = 0.0027 kN/mm, l0 = 0.0075 mm, k = 1e-7",
                "loading": (
                    "Step-1 (RAMP_HOLD_C1_DONOR, dt=0.002, 500 incs): ramp 0->0.0050 mm (t=0..0.20), "
                    "fine ramp 0.0050->0.008850 mm (t=0.20..0.90), fixed-u2 staggered equilibration hold at "
                    "u2=0.008850 mm (t=0.90..1.00, 50 incs) publishing 64-bit cb_committed_state_v3.bin at Step-1 end; "
                    "Step-2 (dt=0.004, 250 incs): continuation u2=0.008850->0.010000 mm to complete fracture."
                ),
            },
            "purpose": (
                f"P0 Case 1 C00 Admissible Donor V2 [{'DC' if is_dc else 'SOLVE'}]: canonical 2,906-el straight edge-notched plate under unchanged EXP_V5_R1 ({EXP_V5_R1_SHA256[:8]}) with Step-1 equilibrated donor checkpoint at u2={U2_DONOR_MM:.6f} mm"
            ),
            "acceptance_criteria": (
                [
                    "AC-P0C1V2-DC-1: Stage-1 datacheck Exit 0 & ANALYSIS DATACHECK COMPLETE with EXP_V5_R1 40D3803C and A6-EXP_V1 obstacle authenticated (nnode=2988, nelem=2906)",
                    "AC-P0C1V2-DC-2: Zero ***ERROR, zero UR3 warnings, zero inactive N_RP DOF-1 warnings",
                    "AC-P0C1V2-DC-3: Distinct PKG312_R2_N2_DATACHECK_RECEIPT_V1 (G0_EXP5_DATACHECK_RECEIPT.json inside mode1_c1_c00_exp5r1_donor_v2_dc attempt) passed=true",
                ]
                if is_dc
                else [
                    "AC-P0C1V2-SOLVE-1: Stage-2 SOLVE Exit 0 after authenticated Stage-1 DC receipt; RL_ARMED=0, zero forrtl errors",
                    "AC-P0C1V2-SOLVE-2 (P0-R02): Newly-committed mechanical equilibrium ||T_u^T K(d_commit) u||_inf <= 1e-7 kN and constrained phase KKT <= 1e-6 kN*mm at selected Step-1 terminal donor checkpoint (prohibits transfer if failed; diagnostic only)",
                    "AC-P0C1V2-SOLVE-3 (P0-R03): Authentic 64-bit cb_committed_state_v3.bin + cb_hold_receipt_v3.manifest published at exact Step-1 terminal donor checkpoint (u2=0.008850 mm), verified via Fortran IMIX8 digest & 11,624-GP SV_H_COMMITTED vs ODB SDV2 parity",
                    "AC-P0C1V2-SOLVE-4: 100% accepted-increment irreversibility via .msg double-precision (all 2,988 nodes) + FREQ=1 ODB SDV1/SDV2 + FREQ=5 DAT nodal U3 & reconstructed bilinear GP d (zero healing > 1e-7; bounds [-1e-7, 1+1e-7])",
                    "AC-P0C1V2-SOLVE-5: Causal damage trigger max(DN_C) >= 0.50 at Step-1 terminal checkpoint with explicit incremental/cumulative work-energy accounting (unchanged 1e-7 kN*mm tol)",
                ]
            ),
            "acceptance": (
                "Stage-1 DC Exit 0, A6-EXP_V1 authenticated (2988/2906), zero UR3/N_RP warnings, G0_EXP5_DATACHECK_RECEIPT passed=true"
                if is_dc
                else "Stage-2 SOLVE Exit 0, Step-1 terminal equilibrated donor at u2=0.008850 mm passing newly-committed mech <=1e-7 kN, phase KKT <=1e-6 kNmm, 64-bit IMIX8 snapshot, 100% irreversibility <=1e-7, and explicit energy accounting"
            ),
            "uel_source": EXP_V5_R1_REL,
            "uel_sha256": EXP_V5_R1_SHA256,
            "uel_content_anchor_sha256": EXP_V5_R1_ANCHOR,
            "launched_deck_sha256": inp_sha.upper(),
            "canonical_mesh_sha256": csum["mesh_sha256"],
            "nphys": 2906,
            "nnode": 2988,
            "schema": "A6CBSTATE_v3",
            "marker_bytes": 4,
            "attempt_id": "P0-C1-C00-EXP5R1-V2-DC-0001" if is_dc else "P0-C1-C00-EXP5R1-V2-SOLVE-0001",
            "auth_id": "P0-C1-C00-EXP5R1-V2-DC-AUTH-0001" if is_dc else "P0-C1-C00-EXP5R1-V2-SOLVE-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V2-DC-0001" if is_dc else "RES-M1P0-C1-C00-EXP5R1-V2-SOLVE-0001",
            "contract_summary": csum,
            "files": files,
            "jobs": [
                {
                    "id": job_id,
                    "job_kind": "DATACHECK" if is_dc else "SOLVE",
                    "execution_mode": "DATACHECK" if is_dc else "SOLVE",
                    "datacheck": "PK_C1_C00_EXP5R1_DONOR_V2_DC.dat",
                    "input": inp_name,
                    "user_subroutine": uel_src.name,
                    "pbs": pbs_p.name,
                    "command": cmd,
                    "command_sha256": cmd_sha,
                    "cpus": 1,
                    "memory_gb": 16,
                    "walltime_hours": wall_h,
                    "queue": "entry_imfdfkmq",
                    "execution": "single-rank serial",
                    "mpi": False,
                    "smp": False,
                    "depends_on": [],
                    "max_submissions": 1,
                    "purpose": f"P0 Case 1 C00 Donor V2 [{'DC' if is_dc else 'SOLVE'}]: {job_id}",
                }
            ],
        }
        return d, man

    dc_d, dc_man = _build_manifest(1)
    dc_mpath = dc_d / "M1_P0_C1_C00_EXP5R1_DONOR_V2_DC_MANIFEST.json"
    dc_mpath.write_text(json.dumps(dc_man, indent=2) + "\n", encoding="utf-8")
    dc_man_sha = _sha256_file_lower(dc_mpath)

    sv_d, sv_man = _build_manifest(2)
    sv_man["predecessor_dc_job_id"] = "PK_C1_C00_EXP5R1_DONOR_V2_DC"
    sv_man["predecessor_dc_manifest_sha256"] = dc_man_sha
    sv_mpath = sv_d / "M1_P0_C1_C00_EXP5R1_DONOR_V2_MANIFEST.json"
    sv_mpath.write_text(json.dumps(sv_man, indent=2) + "\n", encoding="utf-8")
    sv_man_sha = _sha256_file_lower(sv_mpath)

    summary = {
        "schema": "P0_CASE1_C00_EXP5R1_V2_PACKAGE_SUMMARY_V1",
        "execution_status": "NON_EXECUTABLE_DRAFT_PENDING_INDEPENDENT_REVIEW",
        "donor_checkpoint_contract_path": "results/validation/cross_benchmark_resolution_v2/P0_CASE1_DONOR_CHECKPOINT_ACCEPTANCE_CONTRACT.json",
        "donor_checkpoint_contract_sha256": ckpt_contract_sha,
        "selected_checkpoint_step": 1,
        "selected_checkpoint_u2_mm": U2_DONOR_MM,
        "uel_source": EXP_V5_R1_REL,
        "uel_sha256": EXP_V5_R1_SHA256,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR,
        "deck_sha256": inp_sha.upper(),
        "canonical_mesh_sha256": dc_contract["mesh_sha256"],
        "obst_txt_sha256": dc_contract["contract_files"]["cb_obstacle_v1.txt"].upper(),
        "dc_manifest_path": str(dc_mpath.relative_to(REPO_ROOT)).replace("\\", "/"),
        "dc_manifest_sha256": dc_man_sha.upper(),
        "dc_pbs_path": str(dc_pbs.relative_to(REPO_ROOT)).replace("\\", "/"),
        "dc_pbs_sha256": dc_pbs_sha.upper(),
        "dc_reservation_id": "RES-M1P0-C1-C00-EXP5R1-V2-DC-0001",
        "dc_command": dc_man["jobs"][0]["command"],
        "dc_command_sha256": dc_man["jobs"][0]["command_sha256"].upper(),
        "dc_cb_exec_mode_sha256": dc_contract["contract_files"]["cb_exec_mode_v3.txt"].upper(),
        "dc_cb_attempt_auth_sha256": dc_contract["contract_files"]["cb_attempt_auth_v1.txt"].upper(),
        "solve_manifest_path": str(sv_mpath.relative_to(REPO_ROOT)).replace("\\", "/"),
        "solve_manifest_sha256": sv_man_sha.upper(),
        "solve_pbs_path": str(sv_pbs.relative_to(REPO_ROOT)).replace("\\", "/"),
        "solve_pbs_sha256": sv_pbs_sha.upper(),
        "solve_reservation_id": "RES-M1P0-C1-C00-EXP5R1-V2-SOLVE-0001",
        "solve_command": sv_man["jobs"][0]["command"],
        "solve_command_sha256": sv_man["jobs"][0]["command_sha256"].upper(),
        "solve_cb_exec_mode_sha256": sv_contract["contract_files"]["cb_exec_mode_v3.txt"].upper(),
        "solve_cb_attempt_auth_sha256": sv_contract["contract_files"]["cb_attempt_auth_v1.txt"].upper(),
    }
    sum_path = OUT_ROOT / "P0_CASE1_C00_EXP5R1_V2_SUMMARY.json"
    sum_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
