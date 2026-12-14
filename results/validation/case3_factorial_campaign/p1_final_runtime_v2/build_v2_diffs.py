#!/usr/bin/env python3
"""Generate exact V2 deployment diffs (zero PBS). Writes P1_V2_DEPLOYMENT.diff."""
import hashlib, pathlib, difflib, json

REPO = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
V2 = REPO / "results/validation/case3_factorial_campaign/p1_final_runtime_v2"
OLD = REPO / "results/validation/case3_factorial_campaign/p1_final_runtime"
JOB2 = REPO / "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11/final_runtime_v2"
JOB = REPO / "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11/final_runtime"

def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest().upper()
def lines(p): return pathlib.Path(p).read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)

out = []
out.append("# P1 V2 deployment diffs (FACT34 zero-PBS PROPOSAL; NOT deployed)\n")
out.append("# Generated deterministically by build_v2_diffs.py\n\n")
# 1 PBS old FINAL -> V2 substituted
a = JOB / "submit_P1_F11_SOLVE.pbs"; b = JOB2 / "submit_P1_F11_SOLVE.pbs"
out.append(f"## 1. submit_P1_F11_SOLVE.pbs (B0E0-era 79592F44 -> V2 substituted 1F0C13CA)\n")
out.append(f"--- a/submit_P1_F11_SOLVE.pbs ({sha(a)})\n+++ b/submit_P1_F11_SOLVE.pbs ({sha(b)})\n")
out.extend(difflib.unified_diff(lines(a), lines(b), lineterm="", n=3))
out.append("\n## 2. P1 stage-verify (V1 proposed 7FE6BF93 -> V2 proposed; see P1_V2_STAGE_VERIFY.ps1.proposed)\n")
a2 = OLD / "P1_FINAL_STAGE_VERIFY.ps1.proposed"; b2 = V2 / "P1_V2_STAGE_VERIFY.ps1.proposed"
out.append(f"--- a/P1_FINAL_STAGE_VERIFY.ps1.proposed ({sha(a2)})\n+++ b/P1_V2_STAGE_VERIFY.ps1.proposed ({sha(b2)})\n")
out.extend(difflib.unified_diff(lines(a2), lines(b2), lineterm="", n=3))
out.append("\n## 3. Submit-Mode1Batch.ps1 producer (deployed 90BDB249 -> V2 proposed insert)\n")
out.append("# See Submit-Mode1Batch_V2.ps1.proposed for exact insert text (gated final_runtime_package_v2=true).\n")
out.append(f"# deployed SHA-256 {sha(REPO/'scripts/hpc/Submit-Mode1Batch.ps1')} (must remain until Decision A deployment)\n")
out.append("\n## 4. Solve manifest (B0E0B33F -> C0FA67C6; B0E0 preserved byte-identical)\n")
a4 = JOB / "P1_F11_SOLVE_AUTHORIZATION_FINAL.json"; b4 = JOB2 / "P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json"
out.append(f"--- a/P1_F11_SOLVE_AUTHORIZATION_FINAL.json ({sha(a4)})\n+++ b/P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json ({sha(b4)})\n")
out.extend(difflib.unified_diff(lines(a4), lines(b4), lineterm="", n=2))
(V2 / "P1_V2_DEPLOYMENT.diff").write_text("".join(out), encoding="utf-8")
print("diff sha", sha(V2 / "P1_V2_DEPLOYMENT.diff"), "bytes", (V2 / "P1_V2_DEPLOYMENT.diff").stat().st_size)
print("B0E0 preserved", sha(a4), "V2 manifest", sha(b4))
