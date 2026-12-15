# -*- coding: utf-8 -*-
import gzip, os
V5 = r"results\validation\case3_orchestration\agent1_c07_v5"
for f in ("C07_V5_V4_21X21_REFINE_VIOLATIONS.csv.gz",
          "C07_V5_V4_21X21_REFINE_VIOLATIONS_EXACT_V4FIELD.csv.gz"):
    p = os.path.join(V5, f)
    with gzip.open(p, "rt") as fh:
        print(f, "HDR:", fh.readline().strip())
        for i in range(3):
            print("  ", fh.readline().strip())
        n = 3
        for line in fh:
            n += 1
        print("   rows(+3):", n)
