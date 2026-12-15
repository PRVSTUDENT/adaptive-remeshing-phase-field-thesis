#!/usr/bin/env python
"""A6 RC03 V4 readiness: independent recomputation of every reviewed artifact identity.

Read-only against the V4 package. Writes only into A6_V4_READINESS/.
"""
import hashlib
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
MANIFEST = os.path.join(ROOT, "A6_V4", "A6_RC03_V4_ARTIFACT_MANIFEST.json")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def main():
    with open(MANIFEST, "r", encoding="utf-8") as f:
        man = json.load(f)
    rows = []
    ok = True
    for a in man["artifacts"]:
        p = os.path.join(ROOT, a["path"].replace("/", os.sep))
        exists = os.path.exists(p)
        actual = sha256(p) if exists else None
        size = os.path.getsize(p) if exists else None
        sha_match = (actual == a["sha256"])
        size_match = (size == a.get("bytes"))
        if not (exists and sha_match and size_match):
            ok = False
        rows.append({
            "path": a["path"],
            "exists": exists,
            "declared_sha256": a["sha256"],
            "recomputed_sha256": actual,
            "sha256_match": sha_match,
            "declared_bytes": a.get("bytes"),
            "recomputed_bytes": size,
            "bytes_match": size_match,
        })
    # preserved V3/production hashes
    pres = man["preserved_v3_hashes"]
    pres_rows = []
    pres_targets = {
        "A6_C07_ALT_A1_RC03_EXPERIMENTAL_FREEZE_V3.json": "A6_C07_ALT_A1_RC03_EXPERIMENTAL_FREEZE_V3.json",
        "A6_OFFLINE_TEST_RESULTS_V3_RC03.json": "A6_OFFLINE_TEST_RESULTS_V3_RC03.json",
        "A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1/ALT_A1_V3_MANIFEST_INDEX.json": "A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1/ALT_A1_V3_MANIFEST_INDEX.json",
        "A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_RC03_V3_V1.diff": "A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_RC03_V3_V1.diff",
        "restart_variant_rc03/...rc03_v3.for": "restart_variant_rc03/f42_mixed_uel_restart_aware_rc03_v3.for",
        "frozen_production_uel": os.path.join("..", "..", "..", "method_c_all_benchmarks_pc", "uel", "f42_mixed_uel.for"),
    }
    for k, v in pres.items():
        rel = pres_targets.get(k)
        p = os.path.normpath(os.path.join(ROOT, rel)) if rel else None
        exists = bool(p) and os.path.exists(p)
        actual = sha256(p) if exists else None
        m = (actual == v)
        if not (exists and m):
            ok = False
        pres_rows.append({
            "key": k,
            "resolved_path": p,
            "exists": exists,
            "declared_sha256": v,
            "recomputed_sha256": actual,
            "match": m,
        })
    out = {
        "record": "A6_V4_READINESS_ARTIFACT_IDENTITY_RECOMPUTATION_V1",
        "operation_id": "A6_RC03_V4_NATIVE_QUALIFICATION_READINESS_CLOSURE_V1",
        "executor_agent": "AGENT_06",
        "manifest_consumed": "A6_V4/A6_RC03_V4_ARTIFACT_MANIFEST.json",
        "manifest_sha256": sha256(MANIFEST),
        "manifest_declared_n_artifacts": man["n_artifacts"],
        "n_artifacts_checked": len(rows),
        "n_artifacts_matching": sum(1 for r in rows if r["sha256_match"] and r["bytes_match"]),
        "all_artifacts_reconcile": ok,
        "artifacts": rows,
        "preserved_identities": pres_rows,
        "all_preserved_reconcile": all(r["match"] for r in pres_rows),
    }
    dest = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "A6_V4_READINESS_ARTIFACT_IDENTITY_RECOMPUTATION_V1.json")
    with open(dest, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    print("wrote", dest)
    print("all_artifacts_reconcile =", ok)
    print("all_preserved_reconcile =", out["all_preserved_reconcile"])
    for r in rows:
        if not (r["sha256_match"] and r["bytes_match"] and r["exists"]):
            print("MISMATCH", r["path"], r["declared_sha256"], r["recomputed_sha256"])
    for r in pres_rows:
        if not r["match"]:
            print("PRESERVED_MISMATCH", r["key"], r["declared_sha256"], r["recomputed_sha256"])
    return 0 if ok and out["all_preserved_reconcile"] else 1


if __name__ == "__main__":
    sys.exit(main())
