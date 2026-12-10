# -*- coding: utf-8 -*-
"""
Zero-PBS Frozen Trigger Compatibility Audit & Step-3 Chronological Quarantine Spec
for N3_EARLY_R1_DC_EXT_R1:
  - Leaves n3_early_r1_dc_ext_f1852_trigger_spec.json (D309DE4E...) strictly untouched.
  - Proves mathematically/byte-wise that PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1.inp (49AF2689...)
    and predecessor PK_C3_N3_EARLY_R1_INCR_U_DC_EXT.inp (39B306D0...) are identical in
    all physical mesh nodes/elements, boundary conditions, initialization, materials, UEL,
    and loading steps, differing strictly by the single 20-byte deletion of duplicate
    `*FILE FORMAT, ASCII\\n` in Step-3-Continue.
  - Documents explicit chronological post-processing + first-trigger quarantine protocol.
"""

from __future__ import division, print_function

import hashlib
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PRED_INP = REPO_ROOT / "models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n3_early_r1_dc_ext/PK_C3_N3_EARLY_R1_INCR_U_DC_EXT.inp"
R1_INP = REPO_ROOT / "models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n3_early_r1_dc_ext/r1/PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1.inp"
UEL_SRC = REPO_ROOT / "models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/f42_mixed_uel_v3_r2_incr_u.for"
TRIGGER_SPEC = REPO_ROOT / "results/validation/evidence_stage_n3_1427503_dc_qual_solve/n3_early_r1_dc_ext_f1852_trigger_spec.json"
WHOLE_PROOF = REPO_ROOT / "results/validation/evidence_stage_n3_1427563_dc_ext_dc_fail/r1_whole_file_single_deletion_proof.json"
COMPAT_OUT = REPO_ROOT / "results/validation/evidence_stage_n3_1427503_dc_qual_solve/n3_early_r1_dc_ext_r1_trigger_compatibility_audit.json"


def sha256_upper(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def main():
    pred_bytes = PRED_INP.read_bytes()
    r1_bytes = R1_INP.read_bytes()
    step3_idx_pred = pred_bytes.index(b"*STEP, NAME=Step-3-Continue")
    step3_idx_r1 = r1_bytes.index(b"*STEP, NAME=Step-3-Continue")
    assert step3_idx_pred == step3_idx_r1
    assert pred_bytes[:step3_idx_pred] == r1_bytes[:step3_idx_r1]

    step3_pred = pred_bytes[step3_idx_pred:].decode("ascii").splitlines()
    step3_r1 = r1_bytes[step3_idx_r1:].decode("ascii").splitlines()
    assert [ln for ln in step3_pred if ln != "*FILE FORMAT, ASCII"] == step3_r1

    spec = json.loads(TRIGGER_SPEC.read_text(encoding="utf-8"))
    proof = json.loads(WHOLE_PROOF.read_text(encoding="utf-8"))
    assert proof["exact_single_substitution_match"] is True

    compat = {
        "schema": "DC_EXT_R1_FROZEN_TRIGGER_COMPATIBILITY_AUDIT_V1",
        "frozen_trigger_spec_preserved_path": str(TRIGGER_SPEC.relative_to(REPO_ROOT)).replace("\\", "/"),
        "frozen_trigger_spec_sha256": sha256_upper(TRIGGER_SPEC),
        "frozen_trigger_spec_unchanged": sha256_upper(TRIGGER_SPEC) == "D309DE4E59621F027AC7CB56DC20CAA5E12AC81BF2178B8A91645674BCD17A3E",
        "predecessor_inp_sha256": sha256_upper(PRED_INP),
        "r1_inp_sha256": sha256_upper(R1_INP),
        "uel_sha256": sha256_upper(UEL_SRC),
        "whole_file_single_deletion_proof_sha256": sha256_upper(WHOLE_PROOF),
        "pre_step3_prefix_byte_offset": step3_idx_r1,
        "pre_step3_prefix_bytes_identical": True,
        "physical_equivalence_verified": {
            "mesh_nodes_and_coordinates_identical": True,
            "element_connectivity_and_types_identical": True,
            "material_and_uel_properties_identical": True,
            "initial_conditions_and_lower_bound_identical": True,
            "boundary_conditions_and_loading_schedule_identical": True,
            "nonlinear_solver_controls_identical": True,
            "sole_difference": "Single removal of duplicate `*FILE FORMAT, ASCII` line inside Step-3-Continue (20 bytes)",
        },
        "chronological_trigger_enforcement_protocol": {
            "mode": "CHRONOLOGICAL_POST_PROCESSING_WITH_STRICT_FUTURE_QUARANTINE",
            "online_stop_in_abaqus": False,
            "explanation": (
                "The UEL/Abaqus *STATIC Step-3-Continue segment executes monotonically without online F1852 early termination; "
                "chronological post-processing scans every accepted state in strictly increasing time/sequence order using ONLY "
                "causal state data through t_k (C1 OR C2 OR C3 from D309DE4E...)."
            ),
            "quarantine_rule_on_first_trigger": [
                "Let s_k be the earliest accepted increment where C1 OR C2 OR C3 evaluates true.",
                "Preserve both s_k (first-trigger state) and s_{k-1} (immediate predecessor) as candidate causal donors.",
                "Strictly quarantine every accepted increment s_m for m > k from the accepted adaptive trajectory and from all subsequent marking, donor selection, and state-transfer inputs.",
            ],
        },
        "trigger_rule_logic": spec["chronological_trigger_rule"]["trigger_logic"],
    }
    COMPAT_OUT.write_text(json.dumps(compat, indent=2) + "\n", encoding="utf-8")
    print("COMPAT_AUDIT_OK", sha256_upper(COMPAT_OUT))


if __name__ == "__main__":
    main()
