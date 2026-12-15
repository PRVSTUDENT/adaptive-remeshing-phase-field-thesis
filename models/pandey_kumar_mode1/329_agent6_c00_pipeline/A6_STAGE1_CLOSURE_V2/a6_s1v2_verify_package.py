"""A6_S1V2 package verifier (OFFLINE_ONLY, read-only).

Run:  python a6_s1v2_verify_package.py         (exit code 0 = PASS)

The verifier reads every deliverable of the A6_STAGE1_CLOSURE_V2 package, recomputes
its sha256 and byte length, re-derives every identity from immutable bytes, and checks
the internal consistency of the corrected stage-1 package.  It writes nothing and it
launches nothing.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import a6_s1v2_identities as ID

OUT = Path(__file__).resolve().parent

EXPECTED_PROHIBITED = [
    "<canonical mesh inventory sha256>",
    "<measured 4 or 8>",
    "<attempt id>",
    "<sha of the auth file>",
    "<n>",
    "<measured>",
    "ABABABABABABABABABABABABABABABABABABABABABABABABABABABABABABABAB",
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def load(name: str) -> dict:
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def main() -> int:
    failures = []

    def check(cond, label):
        print(("  PASS  " if cond else "  FAIL  ") + label)
        if not cond:
            failures.append(label)

    print("== 1. artifact manifest digests ==")
    manifest = load("A6_S1V2_ARTIFACT_MANIFEST_V1.json")
    for d in manifest["deliverables"]:
        p = OUT / d["path"]
        ok = p.is_file() and sha(p) == d["sha256"] and p.stat().st_size == d["bytes"]
        check(ok, "%s %s" % (d["path"], d["sha256"][:16]))
    check(
        manifest["n_deliverables"] == len(manifest["deliverables"]),
        "n_deliverables consistent (%d)" % manifest["n_deliverables"],
    )
    listed = {d["path"] for d in manifest["deliverables"]}
    on_disk = {p.name for p in OUT.iterdir() if p.is_file()}
    unlisted = sorted(on_disk - listed - {"A6_S1V2_ARTIFACT_MANIFEST_V1.json", "A6_S1V2_PACKAGE_HASH_V1.txt"})
    check(not unlisted, "no unlisted file beside the manifest (found %s)" % unlisted)

    print("== 2. package hash file ==")
    pkg = (OUT / "A6_S1V2_PACKAGE_HASH_V1.txt").read_text(encoding="utf-8")
    msha = sha(OUT / "A6_S1V2_ARTIFACT_MANIFEST_V1.json")
    check("package_hash_sha256: " + msha in pkg, "package hash equals the manifest digest")

    print("== 3. identity recomputation from immutable bytes ==")
    r = ID.recompute()
    check(r["all_expectations_match"], "all %d recorded identities recompute" % len(r["expectation_checks"]))
    L = r["launched_deck"]["sha256"]
    S = r["source_model_deck"]["sha256"]
    MESH = r["canonical_mesh_inventory"]["sha256_from_launched_deck"]
    V4 = r["experimental_v4_source"]["identity"]["sha256"]
    ANCHOR = r["experimental_v4_source"]["anchor_sha256_recomputed"]

    print("== 4. corrected stage-1 manifest V2 ==")
    m2 = load("A6_S1V2_STAGE1_MANIFEST_V2.json")
    bad_paths = []
    for name in sorted(p.name for p in OUT.glob("*.json")):
        text = (OUT / name).read_text(encoding="utf-8")
        if "models/models/" in text:
            bad_paths.append(name)
    check(not bad_paths, "no doubled repository path in any record (%s)" % bad_paths)
    deckrec = load("A6_S1V2_LAUNCHED_DECK_BINDING_INVENTORY_V1.json")
    check(
        deckrec["identity_table"]["launched_input_deck"]["path"] == r["launched_deck"]["path"]
        and deckrec["identity_table"]["source_model_deck"]["path"] == r["source_model_deck"]["path"],
        "deck inventory paths equal the recomputed repository-relative paths",
    )
    dc = m2["execution_mode_contract"]["descriptor_content_fresh"]
    auth = load("A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json")["authorisation_file_layout"]["lines"]
    check(len(dc) == 22, "descriptor is exactly 22 lines")
    check(dc[0] == "A6EXECMODE v3" and dc[1] == "mode=FRESH", "descriptor header and mode")
    check(dc[4] == "nphys=16335", "descriptor nphys")
    check(dc[10] == "deck_sha256=" + L, "descriptor line 11 binds the LAUNCHED deck")
    check(dc[11] == "mesh_sha256=" + MESH, "descriptor line 12 instantiates the canonical mesh identity")
    check(dc[8] == "uel_sha256=" + V4 and dc[9] == "uel_anchor_sha256=" + ANCHOR, "descriptor UEL identity and anchor")
    check(
        all(S not in line for line in dc) and all(S not in line for line in auth),
        "the source-model deck digest appears in no contract-file line",
    )
    for tok in ("${MARKER_BYTES}", "${ATTEMPT_ID}", "${AUTH_SHA256}"):
        check(sum(tok in line for line in dc) == 1, "descriptor carries exactly one %s token" % tok)
    check(len(auth) == 19 and auth[0] == "A6ATTEMPTAUTH v1" and auth[-1] == "ENDOFAUTH", "authorisation is exactly 19 lines")
    check(auth[10] == "deck_sha256=" + L and auth[11] == "mesh_sha256=" + MESH, "authorisation binds launched deck and mesh")
    for name, lines in (("descriptor", dc), ("authorisation", auth)):
        bad = [t for t in EXPECTED_PROHIBITED if any(t in line for line in lines)]
        check(not bad, "%s contains none of the prohibited placeholder literals %s" % (name, bad))
    check(
        m2["input_identity"]["launched_input_deck"]["sha256"] == L
        and m2["input_identity"]["source_model_deck"]["sha256"] == S
        and m2["input_identity"]["source_model_deck"]["role"].startswith("MODEL_LINEAGE_ONLY"),
        "manifest V2 separates the launched deck from the source-model lineage",
    )
    check(m2["c07_receiver_mesh"]["canonical_inventory_sha256"] == MESH, "manifest V2 mesh identity")
    check(
        m2["supersedes_manifest"]["sha256"] == ID.EXPECTED["v1_stage1_manifest_sha256"]
        and m2["does_not_create_a_new_source_identity"] is True,
        "manifest V2 supersedes the V1 manifest without creating a source identity",
    )
    check(
        m2["authorization"]["pbs_authorized_by_this_manifest"] == 0
        and m2["authorization"]["submission_authorized"] is False
        and m2["authorization"]["staging_authorized"] is False,
        "manifest V2 authorises nothing",
    )
    check(
        m2["experimental_identity"]["sha256"] == V4
        and m2["experimental_identity"]["uel_anchor_sha256"] == ANCHOR
        and m2["experimental_identity"]["unchanged_in_this_operation"] is True,
        "experimental V4 identity and anchor unchanged",
    )

    print("== 5. acceptance contract ==")
    ac = load("A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json")
    inv = ac["contract_file_inventory_resolution"]
    check(len(inv["contract_files_four"]) == 4 and len(inv["staged_files_two"]) == 2, "contract inventory is four + two")
    check(inv["recorded_digest_count"] == {"stage_1": 6, "stage_3": 8, "stage_4": 8}, "digest counts per stage")
    ids = [c["id"] for c in ac["stage_1_acceptance_criteria"]]
    check(ids == ["AC1-1", "AC1-2", "AC1-3", "AC1-4", "AC1-5"], "AC1-1..AC1-5 instantiated")
    for c in ac["stage_1_acceptance_criteria"]:
        check(
            all(k in c for k in ("required_artifact", "observed_quantity", "expected_condition",
                                 "evaluation_procedure", "fail_closed_result", "datacheck_observable")),
            "%s has artefact/quantity/condition/procedure/fail-closed/observability" % c["id"],
        )
    check(ac["no_criterion_relaxed"]["unchanged_values"]["no_healing_tolerance"] == 1e-7, "no-healing tolerance unchanged")
    check(
        ac["no_criterion_relaxed"]["unchanged_values"]["terminal_RF2_window"]
        == [0.4345087322112503, 0.4802464932203293],
        "RF2 window unchanged",
    )
    check(ac["stage_3_acceptance_criterion_clarified"]["id"].startswith("AC3-6"), "AC3-6 clarified")
    check(
        len(ac["what_a_datacheck_can_and_cannot_establish"]["requires_a_genuinely_accepted_native_increment"]) >= 5,
        "datacheck-observable subset separated from accepted-increment-only subset",
    )

    print("== 6. element-index closure ==")
    el = load("A6_S1V2_FULL_MESH_ELEMENT_INDEX_AND_STATE_ABI_CLOSURE_V1.json")
    pia = el["physical_index_accounting"]
    check(pia["physidx_covered_range"] == [1, 16335], "PHYSIDX range is 1..16335")
    check(pia["physidx_distinct_count"] == 16335 and pia["physidx_covers_1_to_nphys_exactly"], "16335 distinct physical indices")
    check(pia["type_mask_histogram"] == {"3": 15938, "12": 397}, "type-mask histogram")
    rc = el["record_counting_closure"]
    check(
        rc["physical_state_records_required_and_produced"] == 16335
        and rc["uel_element_evaluations_per_increment"] == 32670
        and rc["total_abaqus_elements_in_the_deck"] == 49005,
        "16335 state records / 32670 UEL evaluations / 49005 Abaqus elements",
    )
    check(el["code_45_observability"]["observable_in_a_datacheck"] is False, "code 45 is not claimed as datacheck-observable")
    check(
        el["code_45_observability"]["definitive_native_test"]["stage"] == 2,
        "code-45 definitive native test assigned to stage 2",
    )

    print("== 7. release package and blockers ==")
    rel = load("A6_S1V2_STAGE1_RELEASE_PACKAGE_V1.json")
    check(rel["submitted"] is False and rel["pbs_authorized_by_this_record"] == 0, "release package unsubmitted, authorises nothing")
    comp = rel["package"]["component_identities"]
    for key, entry in comp.items():
        p = OUT / entry["path"].split("/")[-1]
        check(p.is_file() and sha(p) == entry["sha256"], "component %s digest" % key)
    check(
        rel["package"]["exact_hashes"]["launched_deck_sha256"] == L
        and rel["package"]["exact_hashes"]["canonical_mesh_inventory_sha256"] == MESH
        and rel["package"]["exact_hashes"]["experimental_uel_source_sha256"] == V4,
        "release package exact hashes",
    )
    check(rel["what_is_requested"]["requested_stage"] == 1, "stage 1 only")
    rl = rel["what_is_requested"]["resource_limits"]
    check(
        rl["cpus"] == 1 and rl["memory_gb_max"] == 16 and rl["walltime"] == "00:30:00"
        and rl["queue"] == "entry_imfdfkmq" and rl["automatic_retries"] == 0,
        "resource limits",
    )
    bl = load("A6_S1V2_REMAINING_BLOCKERS_V1.json")
    open_ids = [b["id"] for b in bl["open_blockers"]]
    check(
        open_ids == ["BLK-S1V2-01", "BLK-S1V2-02", "BLK-S1V2-03", "BLK-S1V2-04", "BLK-S1V2-05"],
        "blocker list",
    )
    closed_ids = [c["id"] for c in bl["closed_in_this_operation"]]
    for want in ("V4-R-MC-01", "V4-R-MC-02", "V4-R-MC-03", "V4-R-MC-04", "ORCH55-A6-11_LAYERED_INDEXING"):
        check(want in closed_ids, "closed item recorded: " + want)

    print("== 8. preservation of prior records and frozen identities ==")
    for path, expected in (
        (ID.P_V4_SOURCE, ID.EXPECTED["v4_source_sha256"]),
        (ID.P_FROZEN_UEL, ID.EXPECTED["frozen_production_uel_sha256"]),
        (ID.P_V3_SOURCE, ID.EXPECTED["v3_source_sha256"]),
        (ID.P_V1_SOURCE, ID.EXPECTED["v1_source_sha256"]),
        (ID.P_V1_STAGE1_MANIFEST, ID.EXPECTED["v1_stage1_manifest_sha256"]),
        (ID.P_V4_MANIFEST_INDEX, ID.EXPECTED["v4_manifest_index_sha256"]),
        (ID.P_GATE, ID.EXPECTED["hpc_gate_sha256"]),
        (ID.P_MESH_INVENTORY_RECORD, ID.EXPECTED["mesh_inventory_record_file_sha256"]),
        (ID.P_READINESS_ABI, ID.EXPECTED["readiness_abi_inventory_sha256"]),
        (ID.P_SOURCE_DECK, ID.EXPECTED["source_model_deck_sha256"]),
        (ID.P_LAUNCHED_DECK, ID.EXPECTED["launched_deck_sha256"]),
    ):
        check(sha(path) == expected, "unchanged: %s" % path.name)

    print()
    if failures:
        print("VERIFY FAILED: %d check(s)" % len(failures))
        for f in failures:
            print("  -", f)
        return 1
    print("VERIFY PASSED: every deliverable digest, identity, layout, invariance and preservation check holds")
    return 0


if __name__ == "__main__":
    sys.exit(main())
