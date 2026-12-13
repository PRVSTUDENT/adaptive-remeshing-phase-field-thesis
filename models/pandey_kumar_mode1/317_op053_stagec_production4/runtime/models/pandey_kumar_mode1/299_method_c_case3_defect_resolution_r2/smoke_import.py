# -*- coding: utf-8 -*-
"""Clean smoke import and integrity check for Package 299 (Case 3 Defect Resolution R2)."""

import os
import sys

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

from case3_defect_resolution_r2 import (  # noqa: E402
    Case3DefectResolutionOrchestratorR2,
    FROZEN_UEL_SHA256,
    compute_sha256,
    parse_node_print_u3_from_dat,
    classify_mesh_transition,
    verify_ligament_connectivity,
)


def main():
    uel_path = os.path.join(THIS_DIR, "f42_mixed_uel.for")
    assert os.path.isfile(uel_path), "Missing f42_mixed_uel.for in Package 299"
    assert compute_sha256(uel_path) == FROZEN_UEL_SHA256
    orch = Case3DefectResolutionOrchestratorR2(THIS_DIR)
    assert orch.verify_prerequisites() is True
    assert callable(parse_node_print_u3_from_dat)
    assert callable(classify_mesh_transition)
    assert callable(verify_ligament_connectivity)
    print("CASE3_DEFECT_RESOLUTION_299_SMOKE_IMPORT_PASS")


if __name__ == "__main__":
    main()
