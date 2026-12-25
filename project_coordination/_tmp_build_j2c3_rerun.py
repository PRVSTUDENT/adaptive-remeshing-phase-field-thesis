import hashlib
import json
import re
from pathlib import Path

root = Path(r"D:\Master thesis\normal-baselines-20261217")
srcdir = root / "models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/job2_adaptive_case3"
out = root / "models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/rerun_r1"
out.mkdir(parents=True, exist_ok=True)
for k in ("dc", "solve"):
    (out / k).mkdir(exist_ok=True)

orig_inp = srcdir / "PK_F1859_J2_C3.inp"
orig_uel = srcdir / "f42_native_miseseri_interface_v1.for"
lines = orig_inp.read_text(encoding="utf-8").splitlines(keepends=True)
text = "".join(lines)

# elements
counts = {}
i = 0
while i < len(lines):
    l = lines[i].strip()
    if l.upper().startswith("*ELEMENT"):
        m = re.search(r"TYPE=([A-Z0-9]+)", l.upper())
        et = m.group(1) if m else "?"
        i += 1
        c = 0
        while i < len(lines) and not lines[i].lstrip().startswith("*"):
            if lines[i].strip():
                c += 1
            i += 1
        counts[et] = counts.get(et, 0) + c
    else:
        i += 1
phys = counts.get("CPE4", 0) + counts.get("CPE3", 0)
assert phys == 45009, counts
assert "*RESTART, WRITE, FREQUENCY=1\n" in text
assert text.count("*OUTPUT, FIELD, FREQUENCY=1\n") == 2
assert "0.002, 1.0, 1.0e-8, 0.002\n" in text

text = text.replace("*RESTART, WRITE, FREQUENCY=1\n", "")
text = text.replace("*OUTPUT, FIELD, FREQUENCY=1\n", "*OUTPUT, FIELD, FREQUENCY=10\n")
text = text.replace("*STEP, NAME=Step-2, NLGEOM=NO, INC=20000\n", "*STEP, NAME=Step-2, NLGEOM=NO, INC=100000\n")
old_static = "*STATIC\n0.002, 1.0, 1.0e-8, 0.002\n"
assert old_static in text
new_block = (
    "*STATIC\n"
    ".001, 1.0, 1.0e-8, .001\n"
    "*CONTROLS, PARAMETERS=TIME INCREMENTATION\n"
    "20, 20, 25, 35, 30, 15, 50, 10\n"
    "*CONTROLS, PARAMETERS=LINE SEARCH\n"
    "4\n"
)
text = text.replace(old_static, new_block, 1)
assert "*CONTROLS, PARAMETERS=LINE SEARCH" in text

inp_sha = hashlib.sha256(text.encode("utf-8")).hexdigest().upper()
uel_sha = hashlib.sha256(orig_uel.read_bytes()).hexdigest().upper()
(orig_uel.stat())

for k in ("dc", "solve"):
    (out / k / "PK_F1859_J2_C3_RERUN.inp").write_bytes(text.encode("utf-8"))
    (out / k / "f42_native_miseseri_interface_v1.for").write_bytes(orig_uel.read_bytes())

summary = {
    "source_deck": str(orig_inp.relative_to(root)),
    "source_uel": str(orig_uel.relative_to(root)),
    "element_counts": counts,
    "physical_elements": phys,
    "deck_sha256": inp_sha,
    "uel_sha256": uel_sha,
    "changes": [
        "removed *RESTART, WRITE, FREQUENCY=1 from Step-1 and Step-2 (no .stt restart state writing)",
        "both *OUTPUT, FIELD FREQ 1 -> 10 (retains early, intermediate, final frames; 10x smaller ODB)",
        "Step-2 *STATIC .002,1.0,1e-8,.002 -> .001,1.0,1e-8,.001 (BAND8 initial/max increment)",
        "Step-2 added *CONTROLS TIME INCREMENTATION 20,20,25,35,30,15,50,10 (BAND8)",
        "Step-2 added *CONTROLS LINE SEARCH=4 (BAND8)",
        "Step-2 INC 20000 -> 100000 (sufficient increments for target 1.5 mm)",
        "kept *NODE PRINT FREQ=1 NSET=N_RP U2,RF2 for RF-u every increment from (0,0)",
        "mesh, geometry, holes, notch, BCs, prescribed displacements, material, UEL, campaign unchanged"
    ],
}
(out / "RERUN_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
print(json.dumps(summary, indent=2))
