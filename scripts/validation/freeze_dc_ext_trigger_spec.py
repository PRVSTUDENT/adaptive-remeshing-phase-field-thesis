# -*- coding: utf-8 -*-
"""
Freeze the Prospective Chronological F1852 Trigger Specification for
M1_MC_C3_N3_EARLY_R1_DC_EXT before dependent SOLVE release.
Zero PBS submissions; deterministic evaluation on 1427503 Hold & Terminal (2,11).
"""

from __future__ import division, print_function

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
PKG312_DIR = REPO_ROOT / "models" / "pandey_kumar_mode1" / "312_method_c_case3_n2_n3_hpc"
PKG312_SRC = PKG312_DIR / "src"
for p in (str(REPO_ROOT), str(PKG312_SRC)):
    if p not in sys.path:
        sys.path.insert(0, p)

from conformal_f1852_remesher import element_area, evaluate_f1852_marking  # noqa: E402
from scripts.validation import analyze_1427313_r3_solve as front  # noqa: E402
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v  # noqa: E402

EV_1427503 = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427503_dc_qual_solve"
EXT_INP = PKG312_DIR / "n3_early_r1_dc_ext" / "PK_C3_N3_EARLY_R1_INCR_U_DC_EXT.inp"
OUT_SPEC = EV_1427503 / "n3_early_r1_dc_ext_f1852_trigger_spec.json"


def _sha256_upper(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def main():
    m = v.sl.parse_case3_mesh_and_sets_from_inp(str(EXT_INP))
    nodes, quads, tris = m["nodes"], m["quads"], m["tris"]
    all_elems = dict(quads)
    all_elems.update(tris)
    heq_by_eid = {e: math.sqrt(element_area([nodes[n] for n in c])) for e, c in all_elems.items()}

    zp = np.load(EV_1427503 / "production_1427503_states_compact.npz")
    pn_set = set(int(n) for n in zp["phase_nids"])
    d_hold = {int(n): float(val) for n, val in zip(zp["all_nids"], zp["d_hold"]) if int(n) in pn_set}
    d_term = {int(n): float(val) for n, val in zip(zp["all_nids"], zp["d_term"]) if int(n) in pn_set}

    res_h0 = evaluate_f1852_marking(nodes, quads, tris, d_hold, l0_mm=v.L0_MM, causal_halo_radius_mm=0.0)
    res_h3 = evaluate_f1852_marking(nodes, quads, tris, d_hold, l0_mm=v.L0_MM, causal_halo_radius_mm=3.0)
    res_t0 = evaluate_f1852_marking(nodes, quads, tris, d_term, l0_mm=v.L0_MM, causal_halo_radius_mm=0.0)
    res_t3 = evaluate_f1852_marking(nodes, quads, tris, d_term, l0_mm=v.L0_MM, causal_halo_radius_mm=3.0)

    fine_band_eids = sorted(
        e for e, c in all_elems.items()
        if abs(sum(nodes[n][1] for n in c) / len(c) - 69.7) <= 1.0 and (heq_by_eid[e] / v.L0_MM) <= 0.50
    )
    fine_band_max_x = max(sum(nodes[n][0] for n in all_elems[e]) / len(all_elems[e]) for e in fine_band_eids)

    spec = {
        "schema": "CASE3_N3_EARLY_R1_DC_EXT_CHRONOLOGICAL_F1852_TRIGGER_SPEC_V1",
        "frozen_before_solve_release": True,
        "mesh_input": str(EXT_INP.relative_to(REPO_ROOT)).replace("\\", "/"),
        "mesh_input_sha256": _sha256_upper(EXT_INP),
        "f1852_driver_parameters": {
            "indicator_type": "F1852_MEASURED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "selected_driver": "CONSTRUCTED_DAMAGE_ENVELOPE",
            "native_miseseri_equivalence_claimed": False,
            "l0_mm": 0.2850,
            "h_bg_mm": 2.0,
            "d_core": 0.5,
            "d_proc": 0.1,
            "d_noise": 0.01,
            "core_factor": 2.5,
            "process_factor": 1.2,
            "element_size_measure": "h_eq = sqrt(area)",
            "causal_halo_radius_mm": 3.0,
            "halo_h_target_mm": 0.1425,
        },
        "baseline_hold_reference": {
            "source_job": "1427503.mmaster02 Step-1 Inc 1",
            "marked_no_halo_eids": sorted(int(e) for e in res_h0["marked_elements"]),
            "marked_no_halo_count": len(res_h0["marked_elements"]),
            "core_ge_0p5_eids_count": len(res_h0["seed_core_elements_ge_05"]),
            "marked_3mm_halo_only_count": len(res_h3["halo_marked_elements"]),
            "marked_3mm_total_count": len(res_h3["marked_elements"]),
        },
        "baseline_step2_terminal": {
            "source_job": "1427503.mmaster02 Step-2 Inc 11",
            "marked_no_halo_eids": sorted(int(e) for e in res_t0["marked_elements"]),
            "marked_no_halo_count": len(res_t0["marked_elements"]),
            "core_ge_0p5_eids_count": len(res_t0["seed_core_elements_ge_05"]),
            "core_marked_violation_count": len(set(res_t0["seed_core_elements_ge_05"]) & set(res_t0["marked_elements"])),
            "marked_3mm_halo_only_count": len(res_t3["halo_marked_elements"]),
            "marked_3mm_total_count": len(res_t3["marked_elements"]),
            "connected_tip_x_mm": 14.5337866375,
            "fine_core_band_h_eq_le_0p5_max_x_mm": fine_band_max_x,
        },
        "chronological_trigger_rule": {
            "evaluation_scope": "Every accepted Step-3-Continue increment in chronological order using causal state through t_k only (no lookahead)",
            "conditions_evaluated": {
                "C1_intrinsic_core_violation": "count(seed_core_elements_ge_05 & marked_no_halo) > 0",
                "C2_connected_front_under_resolved_entry": "any newly connected broken (d_mean >= 0.5) element has h_eq / l0 > 0.50 (e.g., front exits fine <=0.50 band max_x=15.34458 mm)",
                "C3_prospective_transition_expansion": "count(marked_no_halo - baseline_hold_marked_no_halo) > 25 (prospective operational scheduling threshold, not intrinsic F1852 formula)",
            },
            "trigger_logic": "TRIGGER_CYCLE4 = C1 OR C2 OR C3",
            "safety_precedence": "C3 never overrides an earlier C1 or C2 hit. If C2 triggers after entry into an under-resolved transition element, preserve both the triggered state and the immediately preceding accepted state as candidate causal donors.",
            "halo_bookkeeping_policy": "Record both authentic frozen N3_EARLY_R1 candidate donor markings (zero lookahead) and separate reconstructable Cycle-3 set counts without ever relabeling missing original 769-element historical IDs.",
        },
        "historical_gap_preserved": {
            "original_769_halo_membership": "MISSING",
        },
    }
    OUT_SPEC.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    print("FROZEN_TRIGGER_SPEC_SHA256=", _sha256_upper(OUT_SPEC))
    print("fine_band_max_x=", fine_band_max_x, "baseline_hold_nh=", len(res_h0["marked_elements"]), "step2_term_nh=", len(res_t0["marked_elements"]))


if __name__ == "__main__":
    main()
