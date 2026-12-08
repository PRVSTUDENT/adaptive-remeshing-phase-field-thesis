# -*- coding: utf-8 -*-
import os
import sys

sys.dont_write_bytecode = True
THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

from case3_defect_resolution_r4 import (  # noqa: E402
    Case3DefectResolutionOrchestratorR4,
    FROZEN_UEL_SHA256,
    verify_graph_crack_connectivity,
    extract_topological_boundary_sets,
    transfer_nodal_fields_audited,
)
from pdas_phase_field import (  # noqa: E402
    InfeasibleBoundsError,
    assemble_phase_system,
    validate_or_reject_box_bounds,
    solve_box_pdas,
    parse_uel_phase_properties,
)

orch = Case3DefectResolutionOrchestratorR4(THIS_DIR)
assert orch.verify_prerequisites() is True
print("CASE3_DEFECT_RESOLUTION_301_SMOKE_IMPORT_PASS")
