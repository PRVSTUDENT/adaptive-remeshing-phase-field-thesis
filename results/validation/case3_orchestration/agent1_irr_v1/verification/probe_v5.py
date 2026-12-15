# -*- coding: utf-8 -*-
import gzip, json, os

V5 = r"results\validation\case3_orchestration\agent1_c07_v5"
p = os.path.join(V5, "C07_V5_ROUND3_CONSTRAINED_NODAL_DAMAGE.csv.gz")
with gzip.open(p, "rt") as f:
    print("HDR:", f.readline().strip())
    for i in range(3):
        print(f.readline().strip())
ctx = json.load(open(os.path.join(V5, "C07_V5_STAGE_CONTEXT.json")))
print(json.dumps(ctx, indent=1)[:3000])
