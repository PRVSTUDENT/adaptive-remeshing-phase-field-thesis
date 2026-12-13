# -*- coding: utf-8 -*-
import importlib.util
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
for name, fn in [("pkg306_launcher_smoke", "stage_m_launcher.py"), ("pkg306_m3_smoke", "stage_m3_orchestrator_fixed.py")]:
    spec = importlib.util.spec_from_file_location(name, os.path.join(here, fn))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
print("PKG306_SMOKE_IMPORT_OK")
