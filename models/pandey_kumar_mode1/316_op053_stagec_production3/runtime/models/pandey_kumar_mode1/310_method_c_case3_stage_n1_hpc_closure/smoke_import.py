# -*- coding: utf-8 -*-
"""Package 310 offline smoke & manifest verification (0 Abaqus runs, 0 HPC SSH/PBS)."""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("pkg310_n1", os.path.join(HERE, "stage_n1_hpc_closure.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

prov = mod.verify_package_provenance(
    HERE,
    expected_uel_sha256="DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E",
    inp_path=os.path.join(HERE, "PK_C3_STAGE_N1_C0_CONSTR.inp"),
)
assert prov["verified"] is True, prov["reasons"]
print("PKG310_N1_CLOSURE_SMOKE_PASS (manifest=%s)" % prov["manifest_sha256"])
