# -*- coding: utf-8 -*-
"""Clean smoke import and integrity check for Package 300 (Case 3 Defect Resolution R3)."""

import os
import sys

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

from case3_defect_resolution_r3 import (  # noqa: E402
    Case3DefectResolutionOrchestratorR3,
    FROZEN_UEL_SHA256,
    compute_sha256,
    parse_node_print_u3_from_dat,
    transfer_nodal_fields_audited,
    verify_graph_crack_connectivity,
)
from pdas_phase_field import (  # noqa: E402
    InfeasibleBoundsError,
    assemble_phase_system,
    solve_box_pdas,
)


def main():
    uel_path = os.path.join(THIS_DIR, "f42_mixed_uel.for")
    assert os.path.isfile(uel_path)
    assert compute_sha256(uel_path) == FROZEN_UEL_SHA256
    orch = Case3DefectResolutionOrchestratorR3(THIS_DIR)
    assert orch.verify_prerequisites() is True
    assert callable(verify_graph_crack_connectivity)
    assert callable(transfer_nodal_fields_audited)
    assert callable(assemble_phase_system) and callable(solve_box_pdas)
    assert issubclass(InfeasibleBoundsError, ValueError)
    print("CASE3_DEFECT_RESOLUTION_300_SMOKE_IMPORT_PASS")


if __name__ == "__main__":
    main()
