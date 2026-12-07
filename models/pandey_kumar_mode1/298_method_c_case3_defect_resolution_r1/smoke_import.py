# -*- coding: utf-8 -*-
"""Smoke import and invariant check for Package 298 Case 3 Defect Resolution R1."""

import os
import sys

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

import case3_defect_resolution_orchestrator as orch


def main():
    uel_path = os.path.join(THIS_DIR, "f42_mixed_uel.for")
    uel_sha = orch.compute_sha256(uel_path)
    assert uel_sha == orch.FROZEN_UEL_SHA256, "Frozen UEL mismatch: %s" % uel_sha

    inst = orch.Case3DefectResolutionOrchestrator(run_dir=THIS_DIR, cpus=1)
    assert inst.verify_prerequisites() is True
    assert orch._format_bc_u2(0.05611011013388634) == "0.0561101101"
    print("CASE3_DEFECT_RESOLUTION_298_SMOKE_IMPORT_PASS")


if __name__ == "__main__":
    main()
