# -*- coding: utf-8 -*-
import importlib.util
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
for name, fn in [("pkg307_preflight", "stage_n_preflight_and_transfer.py"), ("pkg307_orch", "stage_n3_orchestrator_hardened.py")]:
    spec = importlib.util.spec_from_file_location(name, os.path.join(here, fn))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
print("PKG307_SMOKE_IMPORT_OK")
