# -*- coding: utf-8 -*-
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import case3_uel_v2_r1  # noqa: E402

if __name__ == "__main__":
    assert os.path.isfile(case3_uel_v2_r1.UEL_V2_PATH)
    assert os.path.isfile(case3_uel_v2_r1.CRITERIA_PATH)
    print("CASE3_UEL_V2_302_SMOKE_IMPORT_PASS")
