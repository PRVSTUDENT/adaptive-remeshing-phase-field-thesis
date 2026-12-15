#!/usr/bin/env python3
"""Generate exact diff, hash manifest, rollback steps and receipt template for
the isolated RC03 V4 stage-1 controller candidate. Production scripts/hpc are
NOT modified."""
import difflib
import hashlib
import json
import pathlib

REPO = pathlib.Path(__file__).resolve().parents[5]
QDIR = pathlib.Path(__file__).resolve().parents[1]
DEPL = QDIR / "deployable"

TARGETS = [
    ("deployable/mode1_execution_gate.py", "scripts/hpc/mode1_execution_gate.py", "MODIFIED"),
    ("deployable/preflight_package49_authorization.py",
     "scripts/hpc/preflight_package49_authorization.py", "MODIFIED"),
    ("deployable/Submit-Mode1Batch.ps1", "scripts/hpc/Submit-Mode1Batch.ps1", "MODIFIED"),
    ("deployable/rc03v4_stage1_trust_root.py",
     "scripts/hpc/rc03v4_stage1_trust_root.py", "NEW_FILE"),
]


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest().upper()


def lines(path):
    return pathlib.Path(path).read_text(encoding="utf-8-sig").splitlines(keepends=True)


def main():
    diff_chunks = []
    manifest = {
        "record": "RC03_V4_STAGE1_CONTROLLER_V2_DEPLOYABLE_FILES",
        "operation_id": "A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V2",
        "review_correlation_id": "HND-C22R-ORCH55-20261215-001",
        "agent": "AGENT 3 (existing controller owner)",
        "production_deployment": False,
        "managed_files": [],
        "notes": [
            "All four target files are proposed replacements; production scripts/hpc are byte-identical and untouched in this operation.",
            "Deployment requires independent review approval. Apply by byte copy of each deployable file to its target path.",
            "No production ledger or model manifest is modified by this deployment package.",
            "The new trust_root module is deployed as scripts/hpc/rc03v4_stage1_trust_root.py alongside mode1_execution_gate.py; the gate loads it from its own directory.",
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
    manifest["unchanged_protected_files"] = {
        "scripts/hpc/Invoke-Mode1Execution.ps1": sha(REPO / "scripts/hpc/Invoke-Mode1Execution.ps1"),
        "scripts/hpc/Invoke-Mode1Engine.ps1": sha(REPO / "scripts/hpc/Invoke-Mode1Engine.ps1"),
        "scripts/hpc/case3_standalone_solve_binding.py": sha(REPO / "scripts/hpc/case3_standalone_solve_binding.py"),
        ".agents/qsub-safety-gate.ps1": sha(REPO / ".agents/qsub-safety-gate.ps1"),
        "scripts/hpc/notify_mode1_submitted.sh": sha(REPO / "scripts/hpc/notify_mode1_submitted.sh"),
        "models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for":
            sha(REPO / "models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for"),
        "models/pandey_kumar_mode1/329_agent6_c00_pipeline/hold_only_deck/PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp":
            sha(REPO / "models/pandey_kumar_mode1/329_agent6_c00_pipeline/hold_only_deck/PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp"),
    }
    manifest["rollback"] = {
        "strategy": "restore the three modified production files byte-exactly from their pinned baseline SHA-256 and delete the new trust-root module",
        "preconditions": [
            "No stage-1 submission has been made with the new package; if a reservation/authorization/attempt was created, preserve all ledgers/receipts and roll back only source files, never accounting state.",
            "Independent review approval of this exact deployable manifest is rescinded or a post-deployment defect is found.",
        ],
        "steps": [
            "1. Read deployable/DEPLOYABLE_FILES.json; verify every baseline_sha256 and deployable_sha256 against current repository bytes.",
            "2. Restore scripts/hpc/mode1_execution_gate.py to baseline SHA-256 A859659AA37671B79C69D5EB6A185BABA8D02424BE56F4C455290A72CC2530E8.",
            "3. Restore scripts/hpc/preflight_package49_authorization.py to baseline SHA-256 53763DC70FF575758137770CEB63943FC9E06E6235B879044A7E5E6E6988476F.",
            "4. Restore scripts/hpc/Submit-Mode1Batch.ps1 to baseline SHA-256 73982C55697B8F5D1C04B540A2B4AAB6F958578FC8AFDDACBBBA64D391BD5063.",
            "5. Delete scripts/hpc/rc03v4_stage1_trust_root.py (it did not exist before deployment).",
            "6. Re-hash the three restored files and confirm exact equality with the baseline SHA-256 values; record a rollback receipt.",
        ],
        "baseline_sha256": {
            "scripts/hpc/mode1_execution_gate.py": "A859659AA37671B79C69D5EB6A185BABA8D02424BE56F4C455290A72CC2530E8",
            "scripts/hpc/preflight_package49_authorization.py": "53763DC70FF575758137770CEB63943FC9E06E6235B879044A7E5E6E6988476F",
            "scripts/hpc/Submit-Mode1Batch.ps1": "73982C55697B8F5D1C04B540A2B4AAB6F958578FC8AFDDACBBBA64D391BD5063",
        },
    }
    manifest["deployment_receipt_format"] = {
        "format": "JSON object, UTF-8, LF, written once per deployment transaction",
        "required_fields": {
            "record": "RC03_V4_STAGE1_CONTROLLER_V2_DEPLOYMENT_RECEIPT",
            "operation_id": "A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V2",
            "deployment_id": "uuid or timestamp-derived unique id",
            "deployed_at_utc": "ISO-8601 UTC",
            "deployed_by": "operator identity",
            "independent_review_correlation_id": "HND-C22R-ORCH55-20261215-001 or superseding review id",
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
        "record": "RC03_V4_STAGE1_CONTROLLER_V2_DEPLOYMENT_RECEIPT",
        "operation_id": "A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V2",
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
    print(json.dumps({"managed_files": manifest["managed_files"],
                      "diff_sha256": manifest["diff_sha256"]}, indent=2))


if __name__ == "__main__":
    main()
