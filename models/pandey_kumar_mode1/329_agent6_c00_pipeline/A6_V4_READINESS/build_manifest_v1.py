#!/usr/bin/env python
"""Build A6_V4_READINESS_ARTIFACT_MANIFEST_V1.json: sha256 of every deliverable
in this directory, plus the reviewed inputs it consumed and the identities it
did NOT change."""
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(HERE, os.pardir))
OUT = os.path.join(HERE, "A6_V4_READINESS_ARTIFACT_MANIFEST_V1.json")

DELIVERABLE_ORDER = [
    "A6_V4_READINESS_ARTIFACT_IDENTITY_RECOMPUTATION_V1.json",
    "A6_V4_READINESS_SOURCE_DIFF_VERIFICATION_V1.json",
    "A6_V4_READINESS_OFFLINE_REPLAY_RESULTS_V1.json",
    "A6_V4_READINESS_OFFLINE_REPLAY_RECEIPT_V1.json",
    "A6_V4_READINESS_OFFLINE_REPLAY_LOG_V1.txt",
    "A6_V4_READINESS_REPLAY_FROZEN_DIFF_V1.json",
    "A6_V4_READINESS_CONTROLLER_TRUST_ROOT_CONTRACT_V1.json",
    "A6_V4_READINESS_NEGATIVE_TEST_MATRIX_V1.json",
    "A6_V4_READINESS_MANIFEST_CONSISTENCY_AUDIT_V1.json",
    "A6_V4_READINESS_COMMITTED_STATE_ABI_INVENTORY_V1.json",
    "A6_V4_READINESS_NATIVE_QUESTION_STAGE_MAP_V1.json",
    "A6_V4_READINESS_GATES_FALLBACK_AND_IDENTITY_VERIFICATION_V1.json",
    "A6_V4_READINESS_STAGE1_AUTHORIZATION_REQUEST_V1.json",
    "A6_V4_READINESS_FREEZE_PRESERVATION_V1.json",
    "A6_V4_READINESS_REPORT.md",
    "verify_manifest_v1.py",
    "verify_source_diff_v1.py",
    "replay_v4_offline_matrix_v1.py",
    "compare_replay_v1.py",
    "a6_v4_trust_root_validator.py",
    "verify_gates_and_fallback_v1.py",
    "build_manifest_v1.py",
]

REVIEWED_INPUTS = [
    ("A6_V4/A6_OFFLINE_TEST_RESULTS_V4_RC03.json",
     "87B840B852DC687DD8B199E3065AF210F0E87B54B44B6DE752F9222F5CA0BAAA"),
    ("A6_V4/A6_RC03_V4_ARTIFACT_MANIFEST.json",
     "783BDB51AFF63B3030C9B5D45D6624A2061C64297DE4C343223E121A57BF5CAD"),
    ("A6_V4/A6_RC03_V4_NATIVE_ABAQUS_OPEN_QUESTIONS.json",
     "E1670AFB330177EE22113E1E89F4F3FC431E01AC204E8A1FFB855BFEBFC855DE"),
    ("A6_V4/A6_UELL_SOURCE_DIFF_RC03_V3_TO_RC03_V4_V1.diff",
     "C06BA1424A4BED51DC843CB66A80A859FBEB826DA6ABACEA03727CCA5E35491B"),
    ("A6_V4/A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_RC03_V4_V1.diff",
     "0C184A36FE0936BD7B5B6F669A7B9E0C4B6C57B454964FAA8686321DF24C5900"),
    ("build/A6_BUILD_RC03_V4_SOURCE.py",
     "178E3E69949C1B8BD3D5FD3CA40DC0E2736440B647140A02250C93F4923A0F87"),
    ("offline_tests/run_c07_rc03_matrix_v4.py",
     "72A620E297EFE127C8728785E275EF867F4BD4B06790935F69CBEE9794BD9B51"),
    ("A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/ALT_A1_V4_MANIFEST_INDEX.json",
     "8DC4BB64BBEDEB50513A25F117672A8EDEEAB0D13155E8FE3591F03326DF9798"),
    ("A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/STAGE1_HOLD_DATACHECK_MANIFEST.json",
     "92C1B3596AEBE2711DD43346B8B5CA1E055826EDD65491BEE4D35D70F7D5BB9E"),
    ("A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/STAGE2_HOLD_SOLVE_MANIFEST.json",
     "FE5788E522486CE1DEAF9DF6A8965B7CA84372C43773838F42F54B510DC4A5E6"),
    ("A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/STAGE3_FORWARD_RESTART_DATACHECK_MANIFEST.json",
     "F4E579F8AB7AD6411E8DE9F52E11A1FE2A53CC3C39D80CBD78F843BD45440A1F"),
    ("A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/STAGE4_FORWARD_RESTART_SOLVE_MANIFEST.json",
     "C750EF96BACF2B9C7C6800664A577E81288AEED107FC8D38B4B549C48C0F1C3E"),
    ("restart_variant_rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for",
     "92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F"),
    ("restart_variant_rc03/f42_mixed_uel_restart_aware_rc03_v3.for",
     "735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1"),
    ("restart_variant/f42_mixed_uel_restart_aware_v1.for",
     "C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D"),
    ("hold_only_deck/PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp",
     "64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E"),
    ("hold_only_deck/A6_HOLD_ONLY_DECK_DERIVATION_V1.json",
     "4EAD4ADA622005076039E8531BAB320C51AAECBF844E9DA8046CC254B669F06A"),
]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def main():
    arts = []
    for name in DELIVERABLE_ORDER:
        p = os.path.join(HERE, name)
        if not os.path.exists(p):
            raise SystemExit("missing deliverable " + name)
        arts.append({"path": "A6_V4_READINESS/" + name,
                     "sha256": sha(p), "bytes": os.path.getsize(p)})
    # auto-include any further file present in the directory
    known = set(DELIVERABLE_ORDER) | {"A6_V4_READINESS_ARTIFACT_MANIFEST_V1.json"}
    for name in sorted(os.listdir(HERE)):
        if name in known or not os.path.isfile(os.path.join(HERE, name)):
            continue
        p = os.path.join(HERE, name)
        arts.append({"path": "A6_V4_READINESS/" + name,
                     "sha256": sha(p), "bytes": os.path.getsize(p)})
    inputs = []
    for rel, expected in REVIEWED_INPUTS:
        p = os.path.join(PKG, rel.replace("/", os.sep))
        actual = sha(p) if os.path.exists(p) else None
        inputs.append({"path": rel, "expected_sha256": expected,
                       "recomputed_sha256": actual,
                       "match": actual == expected})
    doc = {
        "record": "A6_V4_READINESS_ARTIFACT_MANIFEST_V1",
        "operation_id": "A6_RC03_V4_NATIVE_QUALIFICATION_READINESS_CLOSURE_V1",
        "executor_agent": "AGENT_06",
        "prepared_utc_date": "2026-12-15",
        "review_consumed": "HND-C22R-ORCH53-20261215-001",
        "deliverable_directory": "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_V4_READINESS",
        "n_deliverables": len(arts),
        "deliverables": arts,
        "reviewed_inputs_consumed_and_reconciled": inputs,
        "all_reviewed_inputs_reconcile": all(i["match"] for i in inputs),
        "unchanged_identities": {
            "experimental_v4_source": "92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F",
            "content_anchor": "05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA",
            "frozen_production_uel": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "v3_source": "735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1",
            "v1_source": "C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D",
            "manifest_index": "8DC4BB64BBEDEB50513A25F117672A8EDEEAB0D13155E8FE3591F03326DF9798",
            "frozen_offline_results": "87B840B852DC687DD8B199E3065AF210F0E87B54B44B6DE752F9222F5CA0BAAA",
        },
        "execution_limits": {
            "new_pbs_submissions": 0, "new_datachecks": 0,
            "native_abaqus_qualification_jobs": 0, "automatic_retries": 0,
            "production_deployments": 0, "production_uel_changes": 0,
            "additional_pad_consumers": 0,
        },
        "self_hash_rule": "the sha256 of every deliverable is reported above; "
                          "any change to a deliverable requires a new record",
    }
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, indent=1, sort_keys=True)
        f.write("\n")
    print("n_deliverables", len(arts))
    print("all_reviewed_inputs_reconcile",
          doc["all_reviewed_inputs_reconcile"])
    for i in inputs:
        if not i["match"]:
            print("INPUT MISMATCH", i["path"], i["expected_sha256"],
                  i["recomputed_sha256"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
