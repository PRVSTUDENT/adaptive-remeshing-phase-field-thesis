#!/usr/bin/env python3
"""Repair A1 C01 PACKAGE_RECORDS from summary meta and cleanup bad table entries before re-register."""
import json, re, sys
from pathlib import Path
ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
ENG = ROOT / "results/validation/pathahead_lanes/_engine"
sys.path.insert(0, str(ENG))
import pa_cycle_build as pcb
GUARD = ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
PREFLIGHT = ROOT / "scripts/hpc/preflight_package49_authorization.py"
TRUSTROOT = ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
pkg_name = "P1_case1_pa_c01_u006891_entryq"
pkg = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages" / pkg_name
summary = json.loads((pkg / "PACKAGE_BUILD_SUMMARY.json").read_text())
meta = summary["packages"]
job_base = summary["job_base"]
campaign = meta["dc"]["campaign_id"]
cfg = pcb.LANE_PREFIX["A1"]

class _A:
    walltime_h = int(meta["solve"]["walltime_hours"])

recs = pcb._write_records(pkg, job_base, campaign, meta["dc"]["deck_filename"], cfg, _A(), meta)
(pkg / "PACKAGE_RECORDS.json").write_text(json.dumps(recs, indent=2) + "\n", encoding="utf-8")
print("NEW REC dc", recs["dc"]["run_dir"], recs["dc"]["trust_const"], recs["dc"]["ssh_guard_var"])
print("NEW REC sv", recs["solve"]["run_dir"], recs["solve"]["trust_const"], recs["solve"]["ssh_guard_var"])

# cleanup guard bad vars
txt = GUARD.read_text(encoding="utf-8")
lines = txt.splitlines(keepends=True)
lines = [ln for ln in lines if not re.match(r"^\s*\$isLaneBP1C1Pa(Dc|Solve)Upload = ", ln)]
txt = "".join(lines)
txt = txt.replace(" -or $isLaneBP1C1PaDcUpload -or $isLaneBP1C1PaSolveUpload", "")
GUARD.write_text(txt, encoding="utf-8")

# cleanup trustroot old names constants + blocks
txt = TRUSTROOT.read_text(encoding="utf-8")
lines = txt.splitlines(keepends=True)
out = []
i = 0
while i < len(lines):
    ln = lines[i]
    if re.match(r"^LANE_B_P1_C1_PA_(DC|SOLVE)_CONTRACT_ID = ", ln):
        i += 1
        continue
    if re.match(r"^    LANE_B_P1_C1_PA_(DC|SOLVE)_CONTRACT_ID: \{", ln):
        j = i + 1
        while j < len(lines) and lines[j].strip() != "},":
            j += 1
        i = j + 1
        continue
    out.append(ln)
    i += 1
TRUSTROOT.write_text("".join(out), encoding="utf-8")
print("CLEANED old guard/trust entries")
