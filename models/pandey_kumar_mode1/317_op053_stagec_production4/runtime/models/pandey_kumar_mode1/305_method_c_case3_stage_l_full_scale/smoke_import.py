# -*- coding: utf-8 -*-
import importlib.util
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("pkg305_stage_l_smoke", os.path.join(here, "stage_l_full_scale.py"))
mod = importlib.util.module_from_spec(spec)
sys.modules["pkg305_stage_l_smoke"] = mod
spec.loader.exec_module(mod)

assert os.path.isfile(mod.UEL_V3_R2_PATH)
assert mod.compute_sha256(mod.UEL_V3_R2_PATH) == mod.EXPECTED_UEL_V3_R2_SHA256
print("PKG305_SMOKE_IMPORT_OK", mod.EXPECTED_UEL_V3_R2_SHA256)
