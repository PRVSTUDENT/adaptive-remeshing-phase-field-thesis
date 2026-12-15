#!/usr/bin/env python3
"""Generate the exact deployment diff + hash manifest for the corrected
deployable files (production scripts/hpc are NOT modified)."""
import difflib
import hashlib
import json
import pathlib

REPO = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
QDIR = REPO / "results/validation/case3_orchestration/agent3_standalone_solve_v1"
DEPL = QDIR / "deployable"

TARGETS = [
    ("deployable/mode1_execution_gate.py", "scripts/hpc/mode1_execution_gate.py", "MODIFIED"),
    ("deployable/preflight_package49_authorization.py",
     "scripts/hpc/preflight_package49_authorization.py", "MODIFIED"),
    ("deployable/Submit-Mode1Batch.ps1", "scripts/hpc/Submit-Mode1Batch.ps1", "MODIFIED"),
    ("deployable/case3_standalone_solve_binding.py",
     "scripts/hpc/case3_standalone_solve_binding.py", "NEW_FILE"),
]


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest().upper()


def lines(path):
    return pathlib.Path(path).read_text(encoding="utf-8-sig").splitlines(keepends=True)


def main():
    diff_chunks = []
    manifest = {"operation_id": "CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_BINDING_V1",
                "agent": "AGENT 3", "production_deployment": False,
                "managed_files": [], "notes": []}
    for rel_src, target, status in TARGETS:
        src = QDIR / rel_src
        prod = REPO / target
        entry = {"deployable_path": str((QDIR / rel_src).relative_to(REPO)).replace("\\", "/"),
                 "target_path": target, "status": status,
                 "deployable_sha256": sha(src),
                 "deployable_bytes": src.stat().st_size,
                 "production_sha256": sha(prod) if prod.exists() else None,
                 "production_bytes": prod.stat().st_size if prod.exists() else None}
        manifest["managed_files"].append(entry)
        if prod.exists():
            a = lines(prod)
            b = lines(src)
            d = list(difflib.unified_diff(a, b, fromfile="a/" + target, tofile="b/" + target, n=3))
            diff_chunks.append("".join(d))
        else:
            b = lines(src)
            body = "".join("+" + ln if not ln.endswith("\n") else "+" + ln for ln in b)
            diff_chunks.append("diff --git a/%s b/%s\nnew file mode 100644\n--- /dev/null\n+++ b/%s\n%s" % (
                target, target, target, body))
    (DEPL / "DEPLOYMENT.diff").write_text("\n".join(diff_chunks), encoding="utf-8")
    manifest["diff_file"] = "deployable/DEPLOYMENT.diff"
    manifest["diff_sha256"] = sha(DEPL / "DEPLOYMENT.diff")
    (DEPL / "DEPLOYABLE_FILES.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
