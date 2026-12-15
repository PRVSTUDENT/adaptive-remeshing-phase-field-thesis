# -*- coding: utf-8 -*-
import json, os

SCR = r"C:\Users\pruth\AppData\Local\Temp\commandcode\D--Master-thesis-Adaptive-remeshing\4fd1eb51-a603-4be2-b0a2-6ab409f37b4b\scratchpad"
p = os.path.join(SCR, "C06_terminal_state.json")
print("exists", os.path.isfile(p))
d = json.load(open(p))
print(list(d.keys()))
for k, v in d.items():
    if isinstance(v, (list, dict)) and len(v) > 30:
        print(k, "len", len(v), "sample", str(list(v.items())[:2])[:300] if isinstance(v, dict) else str(v[:3])[:300])
    else:
        print(k, str(v)[:500])
