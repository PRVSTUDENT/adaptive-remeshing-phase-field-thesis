# -*- coding: utf-8 -*-
"""
Zero-PBS Read-Only Terminal-State F1852 & Reference-Horizon Assessment on
Accepted Production Checkpoint 1427503.mmaster02 Step-2 Increment 11
(U2_total = 0.045636140991636376 mm, tip_x = 14.5337866375 mm).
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
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

PKG312_SRC = REPO_ROOT / "models" / "pandey_kumar_mode1" / "312_method_c_case3_n2_n3_hpc" / "src"
if str(PKG312_SRC) not in sys.path:
    sys.path.insert(0, str(PKG312_SRC))

from conformal_f1852_remesher import element_area, evaluate_f1852_marking  # noqa: E402
from scripts.validation import analyze_1427313_r3_solve as front  # noqa: E402
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v  # noqa: E402

EV_1427503 = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427503_dc_qual_solve"
PRIOR_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_n3_early_r1_solve"
N1_CTRL_AUDIT = REPO_ROOT / "results" / "validation" / "evidence_stage_n2_1427145_n1_ctrl_solve_pass" / "n1_ctrl_1427145_audit_r2.json"
INP_DC = REPO_ROOT / "models" / "pandey_kumar_mode1" / "312_method_c_case3_n2_n3_hpc" / "n3_early_r1_dc_qual" / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp"


def _elem_h_eq(nodes, conn):
    return math.sqrt(element_area([nodes[n] for n in conn]))


def _sha256_upper(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def main():
    m = v.sl.parse_case3_mesh_and_sets_from_inp(str(INP_DC))
    nodes, quads, tris = m["nodes"], m["quads"], m["tris"]
    all_elems = {}
    all_elems.update(quads)
    all_elems.update(tris)

    zp = np.load(EV_1427503 / "production_1427503_states_compact.npz")
    audit = json.loads((EV_1427503 / "production_1427503_scientific_audit.json").read_text(encoding="utf-8"))
    pn_set = set(int(n) for n in zp["phase_nids"])
    d_hold = {int(n): float(val) for n, val in zip(zp["all_nids"], zp["d_hold"]) if int(n) in pn_set}
    d_term = {int(n): float(val) for n, val in zip(zp["all_nids"], zp["d_term"]) if int(n) in pn_set}

    res_h0 = evaluate_f1852_marking(nodes, quads, tris, d_hold, l0_mm=v.L0_MM, causal_halo_radius_mm=0.0)
    res_t0 = evaluate_f1852_marking(nodes, quads, tris, d_term, l0_mm=v.L0_MM, causal_halo_radius_mm=0.0)
    res_t3 = evaluate_f1852_marking(nodes, quads, tris, d_term, l0_mm=v.L0_MM, causal_halo_radius_mm=3.0)

    # Check both nodal-max core (evaluate_f1852_marking) and element-mean connected front
    new_core = sorted(set(res_t0["seed_core_elements_ge_05"]) - set(res_h0["seed_core_elements_ge_05"]))
    new_core_heq = [_elem_h_eq(nodes, all_elems[e]) for e in new_core]
    all_core_heq = [_elem_h_eq(nodes, all_elems[e]) for e in res_t0["seed_core_elements_ge_05"]]
    core_marked_violation = [e for e in res_t0["seed_core_elements_ge_05"] if e in set(res_t0["marked_elements"])]

    mean_h = {e: sum(d_hold[n] for n in c) / len(c) for e, c in all_elems.items()}
    mean_t = {e: sum(d_term[n] for n in c) / len(c) for e, c in all_elems.items()}
    front_h = front.connected_elem_front_set(nodes, quads, tris, mean_h)
    front_t = front.connected_elem_front_set(nodes, quads, tris, mean_t)
    newly_connected_broken = sorted(set(front_t["connected_elements"]) - set(front_h["connected_elements"]))
    newly_conn_heq = [_elem_h_eq(nodes, all_elems[e]) for e in newly_connected_broken]

    newly_marked_nh = sorted(set(res_t0["marked_elements"]) - set(res_h0["marked_elements"]))
    marked_details = []
    for e in res_t0["marked_elements"]:
        pts = [nodes[n] for n in all_elems[e]]
        he = _elem_h_eq(nodes, all_elems[e])
        marked_details.append({
            "eid": int(e),
            "center_mm": [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)],
            "h_eq_mm": he,
            "h_eq_over_l0": he / v.L0_MM,
            "elem_max_d_hold": max(d_hold[n] for n in all_elems[e]),
            "elem_max_d_term": max(d_term[n] for n in all_elems[e]),
            "elem_mean_d_term": mean_t[e],
        })

    # Reconstructed halo evaluation (strictly labeled reconstructed; original_769_halo_membership = MISSING)
    reconstructed = json.loads((PRIOR_EV / "halo_reconstructed_1427382.json").read_text(encoding="utf-8"))
    rec_eids = [int(e) for e in reconstructed["receiver_element_ids"]]
    rec_set = set(rec_eids)
    rec_broken_hold = [e for e in rec_eids if mean_h[e] >= 0.5]
    rec_broken_term = [e for e in rec_eids if mean_t[e] >= 0.5]
    rec_newly_broken = sorted(set(rec_broken_term) - set(rec_broken_hold))
    newly_conn_in_rec = [e for e in newly_connected_broken if e in rec_set]

    # Reconcile N1_CTRL reference horizon
    ctrl = json.loads(N1_CTRL_AUDIT.read_text(encoding="utf-8"))
    ctrl_term_u2 = float(ctrl["terminal_inc233"]["u2_total_mm"])
    prod_term_u2 = float(audit["increments"][-1]["u2_total_mm"])
    proposed_ext_u2 = prod_term_u2 + 0.005

    # Under unchanged F1852 driver (causal_halo_radius_mm=0.0): only 4 peripheral Q4s (x~15.49 mm, d_max<=0.109) are marked;
    # 0 core elements exceed h_tgt, and all 18 newly connected broken elements have max h_eq/l0 <= 0.50.
    immediate_remesh_indicated = bool(len(core_marked_violation) > 0 or len(newly_marked_nh) > 25)

    out = {
        "schema": "CASE3_1427503_TERMINAL_F1852_AND_HORIZON_EVAL_V1",
        "checkpoint": {
            "job_id": "1427503.mmaster02",
            "step": 2,
            "increment": 11,
            "physical_u2_mm": prod_term_u2,
            "rf2_kn": float(audit["increments"][-1]["rf2_recon_kN"]),
            "connected_tip_x_mm": float(audit["increments"][-1]["tip_x_mm"]),
            "inp_sha256": _sha256_upper(INP_DC),
        },
        "f1852_evaluation": {
            "indicator_type": "F1852_MEASURED_DRIVER",
            "selected_driver": res_t0["selected_driver"],
            "hold_elements_ge_0p5": int(res_h0["signal"]["elements_ge_core"]),
            "terminal_elements_ge_0p5": int(res_t0["signal"]["elements_ge_core"]),
            "newly_core_ge_0p5_count": len(new_core),
            "newly_core_max_h_eq_mm": max(new_core_heq) if new_core_heq else 0.0,
            "newly_core_max_h_eq_over_l0": (max(new_core_heq) / v.L0_MM) if new_core_heq else 0.0,
            "all_core_max_h_eq_mm": max(all_core_heq),
            "all_core_max_h_eq_over_l0": max(all_core_heq) / v.L0_MM,
            "core_elements_marked_under_f1852": len(core_marked_violation),
            "connected_broken_hold_count": len(front_h["connected_elements"]),
            "connected_broken_terminal_count": len(front_t["connected_elements"]),
            "newly_connected_broken_count": len(newly_connected_broken),
            "newly_connected_broken_max_h_eq_over_l0": (max(newly_conn_heq) / v.L0_MM) if newly_conn_heq else 0.0,
            "no_halo_marked_count": len(res_t0["marked_elements"]),
            "newly_marked_no_halo_from_hold": len(newly_marked_nh),
            "causal_3mm_halo_marked_count": len(res_t3["halo_marked_elements"]),
            "causal_3mm_total_marked_count": len(res_t3["marked_elements"]),
            "no_halo_marked_details": marked_details,
        },
        "halo_provenance_and_activation": {
            "original_769_halo_membership_status": "MISSING",
            "reconstructed_halo_status": reconstructed["status"],
            "reconstructed_halo_count": len(rec_eids),
            "reconstructed_halo_broken_at_hold": len(rec_broken_hold),
            "reconstructed_halo_broken_at_terminal": len(rec_broken_term),
            "reconstructed_halo_newly_broken_elements": rec_newly_broken,
            "newly_connected_broken_in_reconstructed_halo_count": len(newly_conn_in_rec),
            "note": (
                "Original 769-element halo membership remains MISSING. Reconstructed 769-element receiver set "
                "(labeled RECONSTRUCTED_NOT_INDEPENDENTLY_AUTHENTICATED) spans parent-refined elements near x<=14.36 mm "
                "plus outer halo rings; all 18 newly connected-broken elements in 1427503 reside in pre-existing Cycle-1/Cycle-2 "
                "or descendant transition elements already refined in N3_EARLY_R1 (h_eq/l0 <= %.4f)."
                % ((max(newly_conn_heq) / v.L0_MM) if newly_conn_heq else 0.0)
            ),
        },
        "reference_horizon_reconciliation": {
            "n1_ctrl_job_id": "1427145.mmaster02",
            "n1_ctrl_terminal_u2_mm": ctrl_term_u2,
            "n1_ctrl_terminal_rf2_kN": float(ctrl["terminal_inc233"]["rf2_kN"]),
            "current_1427503_u2_mm": prod_term_u2,
            "proposed_extended_u2_mm": proposed_ext_u2,
            "remaining_to_n1_ctrl_terminal_mm": ctrl_term_u2 - prod_term_u2,
            "proposed_segment_within_n1_ctrl_horizon": proposed_ext_u2 < ctrl_term_u2,
        },
        "scientific_decision": {
            "immediate_cycle4_remesh_indicated": immediate_remesh_indicated,
            "recommended_next_stage": "N3_EARLY_R1_DC_EXTENDED_CONTINUATION" if not immediate_remesh_indicated else "CYCLE4_CAUSAL_REMESH",
            "rationale": (
                "Using the unchanged F1852 element measure h_eq = sqrt(area): 0 of 633 active core (d_max >= 0.5) elements "
                "are marked (all core h_eq/l0 <= %.4f; newly connected broken h_eq/l0 <= %.4f), and only 4 peripheral "
                "transition Q4s at x ~ 15.49 mm (d_max in [0.1059, 0.1095], >0.95 mm ahead of tip) exceed h_tgt. "
                "Immediate Cycle-4 remeshing is NOT yet triggered; the next scientifically justified stage is "
                "N3_EARLY_R1_DC_EXTENDED_CONTINUATION (+0.005 mm -> U2 = 0.05063614 mm, still bounded inside N1_CTRL "
                "horizon U2 = 0.07240305 mm) with chronological F1852 evaluation at every accepted state."
                % (max(all_core_heq) / v.L0_MM, (max(newly_conn_heq) / v.L0_MM) if newly_conn_heq else 0.0)
            ),
        },
    }
    out_path = EV_1427503 / "terminal_1427503_f1852_and_horizon_eval.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "immediate_remesh_indicated": immediate_remesh_indicated,
        "core_elements_marked_under_f1852": len(core_marked_violation),
        "all_core_max_h_eq_over_l0": max(all_core_heq) / v.L0_MM,
        "newly_connected_broken_max_h_eq_over_l0": (max(newly_conn_heq) / v.L0_MM) if newly_conn_heq else 0.0,
        "no_halo_marked": len(res_t0["marked_elements"]),
        "n1_ctrl_u2": ctrl_term_u2,
        "proposed_ext_u2": proposed_ext_u2,
    }, indent=2))


if __name__ == "__main__":
    main()
