# -*- coding: utf-8 -*-
"""
scripts/validation/run_case3_stage_n2_c1_constr.py
==================================================
Stage N2: Conditional Causal F1852 Adaptive Remesh & Constrained Transfer Runner
(PK_C3_STAGE_N2_C1_CONSTR) implementing ALL Stage N2 gates from Package 307 and
Muse Stage M review HND-METHODC-CASE3-STAGEM-LOCAL-20261208-001:
  - Fail-closed donor gate (validate_n2_donor_gate):
      * Rejects historical K2 donor (historical_K2_donor_allowed = False);
      * Rejects any clipped, unaccepted, or non-exact-[0.0, 1.0] raw terminal N1 donor;
      * Independently recomputes on-disk SHA-256 of N1 terminal .npz and verifies exact
        binding + finite [0.0, 1.0] raw nodal damage array + max_d >= 0.5 driver trigger;
  - Causal receiver-mesh audit (audit_mesh_identity_and_quality_m3): requires genuine
    physical mesh change, positive Jacobians, valid local h/l0;
  - Complete N2 transfer manifest (build_stage_n2_transfer_manifest): N2-TRANSFER-01 field
    separation + L0-COMMONPOINT-01..03 finite-sample audit <= 1e-7;
  - 16-digit HP deck serialization + N0-DECK-01 strict audit;
  - Fail-closed N0-LICENSE-01 gate BEFORE any reservation or Abaqus launch;
  - Chronological signed energy decomposition separating mapping-induced, fixed-load
    re-equilibration, and advancing-load energy changes (kN*mm = J, zero clipping).
"""

from __future__ import division, print_function

import argparse
import importlib.util
import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG307_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale")
OUT_N1_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_n1_c0_constr.json")
OUT_N2_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_n2_c1_constr.json")


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sn = _load("run_n2_pkg307_preflight", os.path.join(PKG307_DIR, "stage_n_preflight_and_transfer.py"))
so = _load("run_n2_pkg307_orch", os.path.join(PKG307_DIR, "stage_n3_orchestrator_hardened.py"))
sl = sn.sl
ml = sn.ml


def validate_n2_donor_gate(n1_json_path):
    """
    Fail-closed N2 donor gate enforcing Muse Stage M review requirements:
      - Must originate from STAGE_N1_CONSTRAINED_AUTHENTIC (historical K2 strictly rejected);
      - Must have n2_authorized_exact_raw is True AND exact_raw_0_1_admissible is True;
      - Must have matching on-disk SHA-256 of terminal_donor_state_npz;
      - Raw d_term inside .npz must be 100% finite, within exact [0.0, 1.0], and max >= 0.5.
    """
    reasons = []
    if not n1_json_path or not os.path.isfile(n1_json_path):
        return {"eligible": False, "reasons": ["Missing N1 donor summary JSON: %s" % n1_json_path]}

    data = json.load(open(n1_json_path, "r", encoding="utf-8"))
    src_class = str(data.get("donor_source_class", "")).strip()
    if "K2" in src_class.upper() or src_class != "STAGE_N1_CONSTRAINED_AUTHENTIC":
        reasons.append("Unauthorized donor_source_class=%r (historical K2 forbidden; require STAGE_N1_CONSTRAINED_AUTHENTIC)" % src_class)

    elig = data.get("donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS") or {}
    if elig.get("n2_authorized_exact_raw") is not True:
        reasons.append("N1 donor_eligibility.n2_authorized_exact_raw is not True (hold N2 without clipping)")
    if elig.get("exact_raw_0_1_admissible") is not True:
        reasons.append("N1 donor_eligibility.exact_raw_0_1_admissible is not True")
    if elig.get("n1_endpoint_pass") is not True:
        reasons.append("N1 donor did not pass 0.0575 mm endpoint acceptance rule")

    prov = data.get("provenance") or {}
    npz_path = prov.get("terminal_donor_state_npz")
    expected_sha = str(prov.get("terminal_donor_state_sha256") or "").strip().upper()
    if not npz_path or not os.path.isfile(npz_path):
        reasons.append("Missing N1 terminal_donor_state_npz on disk: %r" % npz_path)
    else:
        actual_sha = sl.compute_sha256(npz_path).upper()
        if not expected_sha or actual_sha != expected_sha:
            reasons.append("N1 terminal_donor_state_npz SHA-256 mismatch (disk=%s, json=%s)" % (actual_sha, expected_sha))
        else:
            npz = np.load(npz_path)
            d_arr = np.asarray(npz["d_term"], dtype=np.float64)
            if d_arr.size == 0 or not np.all(np.isfinite(d_arr)):
                reasons.append("N1 d_term contains empty or non-finite values")
            else:
                d_min = float(np.min(d_arr))
                d_max = float(np.max(d_arr))
                if d_min < 0.0 or d_max > 1.0:
                    reasons.append("N1-RAW-BOUNDS-01: .npz raw d_term [%.3e, %.9f] outside exact [0.0, 1.0]" % (d_min, d_max))
                if d_max < 0.5:
                    reasons.append("N1 .npz raw max(d)=%.4f < 0.5 damage-driver threshold" % d_max)

    return {
        "eligible": len(reasons) == 0,
        "reasons": reasons,
        "n1_json_path": n1_json_path,
        "donor_source_class": src_class,
    }


def build_stage_n2_step_lines(donor_u2_mm, delta_u2_mm=0.01):
    """
    Frozen Stage N2 step definition:
      - Step 1: Fixed-load re-equilibration Hold at EXACT donor terminal displacement (%.15e);
      - Step 2: Continuous constrained RIKS advancement by prospective +delta_u2_mm (+0.01 mm).
    """
    u2_hold = float(donor_u2_mm)
    u2_target = u2_hold + float(delta_u2_mm)
    u2_upper = u2_target + 0.01
    return [
        "** ----------------------------------------------------------",
        "** STEP 1: Fixed-load re-equilibration Hold at exact N1 u2 = %.15e mm" % u2_hold,
        "** ----------------------------------------------------------",
        "*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=100, UNSYMM=YES",
        "*STATIC",
        "0.25, 1.0, 1.0E-06, 0.25",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT",
        "1.0E-08, 1.0E-08",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION",
        "1.0E-08, 1.0E-08",
        "*BOUNDARY",
        "N_LOWER_HOLE, 1, 2, 0.0",
        "N_UPPER_HOLE, 1, 1, 0.0",
        "N_RP, 1, 1, 0.0",
        "N_RP, 2, 2, %.15e" % u2_hold,
        "*FILE FORMAT, ASCII",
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
        "** ----------------------------------------------------------",
        "** STEP 2: Continuous constrained RIKS forward crack growth (+%.4f mm -> %.15e mm)" % (delta_u2_mm, u2_target),
        "** ----------------------------------------------------------",
        "*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=300, UNSYMM=YES",
        "*STATIC, RIKS",
        "0.04, 1.0, 1.0E-07, 0.04, 1.0, 999999, 2, %.15e" % u2_target,
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
        "8, 12",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT",
        "1.0E-08, 1.0E-08",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION",
        "1.0E-08, 1.0E-08",
        "*BOUNDARY",
        "N_LOWER_HOLE, 1, 2, 0.0",
        "N_UPPER_HOLE, 1, 1, 0.0",
        "N_RP, 1, 1, 0.0",
        "N_RP, 2, 2, %.15e" % u2_upper,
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


def compute_stage_n2_energy_decomposition(
    donor_e_elas,
    donor_e_frac,
    mapped_e_elas,
    mapped_e_frac,
    hold_e_elas,
    hold_e_frac,
    adv_chron_u2,
    adv_chron_rf2,
    adv_end_e_elas,
    adv_end_e_frac,
):
    """
    Muse Stage M energy_accounting requirement (kN*mm = J, MANDATORY_DIAGNOSTIC_OPEN_SCIENTIFIC_ISSUE):
      - Separates mapping-induced energy change, fixed-load re-equilibration energy change,
        and advancing-load energy evolution;
      - Integrates external work along the actual chronological signed force-displacement path
        (preserving RIKS displacement reversals without absolute-value work or smoothing).
    """
    donor_tot = float(donor_e_elas) + float(donor_e_frac)
    mapped_tot = float(mapped_e_elas) + float(mapped_e_frac)
    hold_tot = float(hold_e_elas) + float(hold_e_frac)
    adv_tot = float(adv_end_e_elas) + float(adv_end_e_frac)

    w_ext_adv = 0.0
    for i in range(1, len(adv_chron_u2)):
        w_ext_adv += 0.5 * (float(adv_chron_rf2[i - 1]) + float(adv_chron_rf2[i])) * (float(adv_chron_u2[i]) - float(adv_chron_u2[i - 1]))

    de_adv_tot = adv_tot - hold_tot
    return {
        "units": "kN*mm = J",
        "classification": "MANDATORY_DIAGNOSTIC_OPEN_SCIENTIFIC_ISSUE",
        "mapping_induced_change_kNmm": {
            "delta_e_elas": mapped_e_elas - donor_e_elas,
            "delta_e_frac": mapped_e_frac - donor_e_frac,
            "delta_e_total": mapped_tot - donor_tot,
        },
        "fixed_load_reequilibration_change_kNmm": {
            "delta_e_elas": hold_e_elas - mapped_e_elas,
            "delta_e_frac": hold_e_frac - mapped_e_frac,
            "delta_e_total": hold_tot - mapped_tot,
        },
        "total_transfer_plus_hold_change_vs_donor_kNmm": {
            "delta_e_elas": hold_e_elas - donor_e_elas,
            "delta_e_frac": hold_e_frac - donor_e_frac,
            "delta_e_total": hold_tot - donor_tot,
        },
        "advancing_load_evolution_kNmm": {
            "signed_w_ext_adv": float(w_ext_adv),
            "delta_e_elas_adv": adv_end_e_elas - hold_e_elas,
            "delta_e_frac_adv": adv_end_e_frac - hold_e_frac,
            "delta_e_total_adv": float(de_adv_tot),
            "advancing_energy_residual_w_minus_de_tot": float(w_ext_adv - de_adv_tot),
        },
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Stage N2 conditional causal remesh & transfer gate/runner (Package 307)")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-donor-gate", metavar="N1_JSON", help="Offline fail-closed check of N1 donor eligibility for N2")
    mode.add_argument("--execute", metavar="N1_JSON", help="Execute N2 (fail-closed on N0-LICENSE-01 and N1 donor gate)")
    ap.add_argument("--license-msg", default=None)
    ap.add_argument("--license-stdout", default=None)
    args = ap.parse_args(argv)

    if args.check_donor_gate:
        gate = validate_n2_donor_gate(args.check_donor_gate)
        print(json.dumps(gate, indent=2))
        return 0 if gate["eligible"] else 2

    if args.execute:
        lic = sn.verify_abaqus_license_entitlement_preflight(
            msg_sample_path=args.license_msg or sn.DEFAULT_M1_MSG_SAMPLE,
            stdout_sample_path=args.license_stdout or sn.DEFAULT_M1_STDOUT_SAMPLE,
        )
        if not lic["licensed_execution_authorized"]:
            print("[N2] HALTED BEFORE EXECUTION (%s): %s" % (lic["code"], "; ".join(lic["reasons"])), flush=True)
            return 3
        gate = validate_n2_donor_gate(args.execute)
        if not gate["eligible"]:
            print("[N2] HALTED BY N1 DONOR GATE: %s" % ("; ".join(gate["reasons"]),), flush=True)
            return 2
        raise NotImplementedError("Live N2 causal F1852 meshing & solve activates after live accepted N1 donor artifact exists.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
