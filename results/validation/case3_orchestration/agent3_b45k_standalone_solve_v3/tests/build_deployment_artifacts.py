#!/usr/bin/env python3
"""Generate the exact deployment diff + hash manifest + rollback + deployment
receipt format for the B45K-enabled deployable files (production scripts/hpc
are NOT modified)."""
import difflib
import hashlib
import json
import pathlib

REPO = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
QDIR = REPO / "results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3"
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
    manifest = {
        "record": "B45K_STANDALONE_SOLVE_V3_DEPLOYABLE_FILES",
        "operation_id": "B45K_STANDALONE_SOLVE_PIN_AND_DEPLOYMENT_CLOSURE_V3",
        "review_correlation_id": "HND-C22R-ORCH45-20261215-001",
        "agent": "AGENT 3",
        "production_deployment": False,
        "managed_files": [],
        "notes": [
            "All four target files are proposed replacements; production scripts/hpc are byte-identical and untouched.",
            "Deployment requires independent review approval. Apply by byte copy of each deployable file to its target path.",
            "No production ledger or model manifest is modified by this deployment package.",
        ],
    }
    for rel_src, target, status in TARGETS:
        src = QDIR / rel_src
        prod = REPO / target
        entry = {
            "deployable_path": str((QDIR / rel_src).relative_to(REPO)).replace("\\", "/"),
            "target_path": target,
            "status": status,
            "deployable_sha256": sha(src),
            "deployable_bytes": src.stat().st_size,
            "baseline_sha256": sha(prod) if prod.exists() else None,
            "production_sha256": sha(prod) if prod.exists() else None,
            "production_bytes": prod.stat().st_size if prod.exists() else None,
        }
        manifest["managed_files"].append(entry)
        if prod.exists():
            a = lines(prod)
            b = lines(src)
            d = list(difflib.unified_diff(a, b, fromfile="a/" + target, tofile="b/" + target, n=3))
            diff_chunks.append("".join(d))
        else:
            b = lines(src)
            body = "".join("+" + ln for ln in b)
            diff_chunks.append("diff --git a/%s b/%s\nnew file mode 100644\n--- /dev/null\n+++ b/%s\n%s" % (
                target, target, target, body))
    (DEPL / "DEPLOYMENT.diff").write_text("\n".join(diff_chunks), encoding="utf-8")
    manifest["diff_file"] = "deployable/DEPLOYMENT.diff"
    manifest["diff_sha256"] = sha(DEPL / "DEPLOYMENT.diff")
    manifest["rollback"] = {
        "strategy": "restore the three modified production files byte-exactly from their pinned baseline SHA-256 and delete the new verifier file",
        "preconditions": [
            "No submission has been made with the new package; if a B45K submission was reserved/consumed, preserve all ledgers/receipts and roll back only source files, never accounting state.",
        ],
        "steps": [
            "1. Read deployable/DEPLOYABLE_FILES.json; verify every baseline_sha256 and deployable_sha256 against current repository bytes.",
            "2. Restore scripts/hpc/mode1_execution_gate.py to baseline SHA-256 C7387DFFCBE3924DCCCAD3DB760AA2E181D28B39349EB2299FA45E4FB3637825.",
            "3. Restore scripts/hpc/preflight_package49_authorization.py to baseline SHA-256 ADC8F2B22D72C881B357A3389397D6E3FB5A2415EB455E4490CA949C6FAB0EB3.",
            "4. Restore scripts/hpc/Submit-Mode1Batch.ps1 to baseline SHA-256 90BDB2492F577B5F07658717AEB80879916DD4097AE7EC42A2D339691C8B9144.",
            "5. Delete scripts/hpc/case3_standalone_solve_binding.py (it did not exist before deployment).",
            "6. Re-hash the three restored files and confirm exact equality with the baseline SHA-256 values; record a rollback receipt.",
        ],
        "baseline_sha256": {
            "scripts/hpc/mode1_execution_gate.py": "C7387DFFCBE3924DCCCAD3DB760AA2E181D28B39349EB2299FA45E4FB3637825",
            "scripts/hpc/preflight_package49_authorization.py": "ADC8F2B22D72C881B357A3389397D6E3FB5A2415EB455E4490CA949C6FAB0EB3",
            "scripts/hpc/Submit-Mode1Batch.ps1": "90BDB2492F577B5F07658717AEB80879916DD4097AE7EC42A2D339691C8B9144",
        },
    }
    manifest["deployment_receipt_format"] = {
        "format": "JSON object, UTF-8, LF, no trailing whitespace changes, written once per deployment transaction",
        "required_fields": {
            "record": "B45K_STANDALONE_SOLVE_V3_DEPLOYMENT_RECEIPT",
            "operation_id": "B45K_STANDALONE_SOLVE_PIN_AND_DEPLOYMENT_CLOSURE_V3",
            "deployment_id": "uuid or timestamp-derived unique id",
            "deployed_at_utc": "ISO-8601 UTC",
            "deployed_by": "operator identity",
            "independent_review_correlation_id": "HND-C22R-ORCH45-20261215-001 or superseding review id",
            "diff_sha256": "must equal deployable/DEPLOYABLE_FILES.json diff_sha256",
            "files": [
                {
                    "target_path": "scripts/hpc/...",
                    "status": "MODIFIED|NEW_FILE",
                    "baseline_sha256": "baseline or null for NEW_FILE",
                    "replacement_sha256": "deployable_sha256",
                    "deployed_sha256": "recomputed after byte copy; must equal replacement_sha256",
                    "bytes": "integer",
                }
            ],
            "post_deployment_rehash_verified": True,
            "production_ledgers_untouched": True,
            "rollback_available": True,
            "notes": "optional string",
        },
        "verification_rule": "For every file entry deployed_sha256 == replacement_sha256 and (if not NEW_FILE) pre-copy sha256 == baseline_sha256.",
    }
    (DEPL / "DEPLOYABLE_FILES.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (DEPL / "DEPLOYMENT_RECEIPT_TEMPLATE.json").write_text(json.dumps({
        "record": "B45K_STANDALONE_SOLVE_V3_DEPLOYMENT_RECEIPT",
        "operation_id": "B45K_STANDALONE_SOLVE_PIN_AND_DEPLOYMENT_CLOSURE_V3",
        "deployment_id": "",
        "deployed_at_utc": "",
        "deployed_by": "",
        "independent_review_correlation_id": "",
        "diff_sha256": manifest["diff_sha256"],
        "files": [
            {
                "target_path": e["target_path"],
                "status": e["status"],
                "baseline_sha256": e["baseline_sha256"],
                "replacement_sha256": e["deployable_sha256"],
                "deployed_sha256": "",
                "bytes": e["deployable_bytes"],
            } for e in manifest["managed_files"]
        ],
        "post_deployment_rehash_verified": False,
        "production_ledgers_untouched": True,
        "rollback_available": True,
        "notes": "",
    }, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
