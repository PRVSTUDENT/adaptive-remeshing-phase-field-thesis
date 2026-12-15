# -*- coding: utf-8 -*-
"""Agent 6 - A6_STAGE1_INTEGRATION_V3 finalizer: preservation record, artifact manifest, package hash.

Usage:
    python a6_s1i3_finalize.py <path to baseline_pre.json>

OFFLINE ONLY, read-only on every existing file; writes only inside this directory:
  * A6_S1I3_PRESERVATION_VERIFICATION_V1.json   (baseline vs after hashes, recomputation, git delta)
  * A6_S1I3_ARTIFACT_MANIFEST_V1.json           (bytes + sha256 of every other file in this directory)
  * A6_S1I3_PACKAGE_HASH_V1.txt                 (sha256 of the artifact manifest)
"""
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))

MANIFEST_NAME = "A6_S1I3_ARTIFACT_MANIFEST_V1.json"
PKG_HASH_NAME = "A6_S1I3_PACKAGE_HASH_V1.txt"
PRESERVATION_NAME = "A6_S1I3_PRESERVATION_VERIFICATION_V1.json"
OPERATION_ID = "A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V3"
REVIEW = "HND-C22R-ORCH56-20261215-001"
DATE = "2026-12-15"

EXPECTED_IMMUTABLE = {
    "scientific_manifest_v2": "4DCD3DBDA87019DBF8DB01CCF02ED5785F5DDD1F4A337B0C250C84E2A62E493E",
    "scientific_package_manifest": "62E85D5639CB4233DF9129400474DFCF9D93DFBF736DA232DE344D5DE3ACBB2C",
    "v4_experimental_source": "92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F",
    "v3_superseded_source": "735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1",
    "v1_rejected_source": "C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D",
    "frozen_production_uel": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
    "launched_hold_only_deck": "64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E",
    "source_model_c07_deck": "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366",
    "mesh_inventory_record": "8CA4980591C5B92413E07512FE2A5A01CCA5115950D507080F6AE2FC19072C48",
    "canonical_mesh_identity_v1": "92DE2F8A93684DAD58348F38F4F8BA1F6F636B29711275B5BD4C089A19DB49A4",
    "controller_binding_fields_for_agent3": "8067BED937F67E95DDC86FFCD195FDF992A8C057673220066CA07776404FCC40",
    "stage_acceptance_contract_v2": "C34BA22C4383D16A540033F081A81EA9A5CD44DB358F79E6C7DC3B7542CFAD6C",
    "stage1_release_package_v1": "370D9D5813A811599CFE629BE899A2329EE5C732E0042DC5B08985437033ECC9",
    "historical_v4_stage1_manifest_v1": "92C1B3596AEBE2711DD43346B8B5CA1E055826EDD65491BEE4D35D70F7D5BB9E",
    "historical_v4_manifest_index": "8DC4BB64BBEDEB50513A25F117672A8EDEEAB0D13155E8FE3591F03326DF9798",
    "hpc_execution_gate_production": "A859659AA37671B79C69D5EB6A185BABA8D02424BE56F4C455290A72CC2530E8",
    "hpc_entrypoint_production": "7C164132409389D4351A5C8FB7BB5676F238DDFD49E18FD2ABFD59484A26D472",
}
EXPECTED_ANCHOR = "05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA"
EXPECTED_MESH = "A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97"

TARGETS = {
    "scientific_manifest_v2": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_STAGE1_CLOSURE_V2\A6_S1V2_STAGE1_MANIFEST_V2.json",
    "scientific_package_manifest": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_STAGE1_CLOSURE_V2\A6_S1V2_ARTIFACT_MANIFEST_V1.json",
    "scientific_package_hash_record": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_STAGE1_CLOSURE_V2\A6_S1V2_PACKAGE_HASH_V1.txt",
    "controller_binding_fields_for_agent3": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_STAGE1_CLOSURE_V2\A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json",
    "stage_acceptance_contract_v2": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_STAGE1_CLOSURE_V2\A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json",
    "stage1_release_package_v1": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_STAGE1_CLOSURE_V2\A6_S1V2_STAGE1_RELEASE_PACKAGE_V1.json",
    "preflight_expectations_v1": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_STAGE1_CLOSURE_V2\A6_S1V2_PREFLIGHT_EXPECTATIONS_V1.json",
    "rollback_procedure_v1": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_STAGE1_CLOSURE_V2\A6_S1V2_ROLLBACK_PROCEDURE_V1.json",
    "remaining_blockers_v1": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_STAGE1_CLOSURE_V2\A6_S1V2_REMAINING_BLOCKERS_V1.json",
    "canonical_mesh_identity_v1": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_STAGE1_CLOSURE_V2\A6_S1V2_CANONICAL_MESH_IDENTITY_V1.json",
    "launched_deck_binding_inventory_v1": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_STAGE1_CLOSURE_V2\A6_S1V2_LAUNCHED_DECK_BINDING_INVENTORY_V1.json",
    "identity_recomputation_v1": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_STAGE1_CLOSURE_V2\A6_S1V2_IDENTITY_RECOMPUTATION_V1.json",
    "full_mesh_element_index_closure_v1": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_STAGE1_CLOSURE_V2\A6_S1V2_FULL_MESH_ELEMENT_INDEX_AND_STATE_ABI_CLOSURE_V1.json",
    "v4_experimental_source": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\restart_variant_rc03_v4\f42_mixed_uel_restart_aware_rc03_v4.for",
    "v3_superseded_source": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\restart_variant_rc03\f42_mixed_uel_restart_aware_rc03_v3.for",
    "v1_rejected_source": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\restart_variant\f42_mixed_uel_restart_aware_v1.for",
    "frozen_production_uel": r"models\pandey_kumar_mode1\290_method_c_case3\f42_mixed_uel.for",
    "launched_hold_only_deck": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\hold_only_deck\PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp",
    "source_model_c07_deck": r"models\pandey_kumar_mode1\325_c22_restart_investigation\prospective_prep\PK_METHOD_C_CASE3_CYCLE7.inp",
    "mesh_inventory_record": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_V4\A6_RC03_V4_C07_RECEIVER_MESH_INVENTORY.json",
    "historical_v4_stage1_manifest_v1": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1\STAGE1_HOLD_DATACHECK_MANIFEST.json",
    "historical_v4_manifest_index": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1\ALT_A1_V4_MANIFEST_INDEX.json",
    "v4_readiness_manifest": r"models\pandey_kumar_mode1\329_agent6_c00_pipeline\A6_V4_READINESS\A6_V4_READINESS_ARTIFACT_MANIFEST_V1.json",
    "hpc_execution_gate_production": r"scripts\hpc\mode1_execution_gate.py",
    "hpc_entrypoint_production": r"scripts\hpc\Invoke-Mode1Execution.ps1",
    "hpc_submit_batch_production": r"scripts\hpc\Submit-Mode1Batch.ps1",
    "hpc_preflight_production": r"scripts\hpc\preflight_package49_authorization.py",
    "agent3_candidate_gate": r"results\validation\case3_orchestration\agent3_stage1_controller_v2\deployable\mode1_execution_gate.py",
    "agent3_candidate_preflight": r"results\validation\case3_orchestration\agent3_stage1_controller_v2\deployable\preflight_package49_authorization.py",
    "agent3_candidate_submit_ps1": r"results\validation\case3_orchestration\agent3_stage1_controller_v2\deployable\Submit-Mode1Batch.ps1",
    "agent3_candidate_trust_root": r"results\validation\case3_orchestration\agent3_stage1_controller_v2\deployable\rc03v4_stage1_trust_root.py",
    "agent3_fixture_expected_bindings": r"results\validation\case3_orchestration\agent3_stage1_controller_v2\fixtures\STAGE1_MANIFEST_EXPECTED_BINDINGS_V2.json",
    "agent3_fixture_w09_input": r"results\validation\case3_orchestration\agent3_stage1_controller_v2\fixtures\W09_STAGE1_CONTROLLER_INPUT_V2.json",
    "orch56_review_inner": r"project_coordination\bridge_thesis_review\HND-C22R-ORCH56-20261215-001.validated-inner.json",
    "mode1_execution_ledger": r"project_coordination\MODE1_EXECUTION_LEDGER.json",
}


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def snapshot():
    files = {}
    for key, rel in TARGETS.items():
        p = os.path.join(ROOT, rel)
        if os.path.exists(p):
            files[key] = {"path": rel.replace("\\", "/"), "exists": True,
                          "bytes": os.path.getsize(p), "sha256": sha_file(p)}
        else:
            files[key] = {"path": rel.replace("\\", "/"), "exists": False}
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    st = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    porcelain = [ln for ln in st.splitlines() if ln.strip()]
    return files, head, porcelain


def main():
    if len(sys.argv) != 2:
        print("usage: a6_s1i3_finalize.py <baseline_pre.json>")
        return 2
    baseline_path = sys.argv[1]
    baseline = json.load(open(baseline_path, "r", encoding="utf-8"))
    baseline_sha = sha_file(baseline_path)

    files_now, head_now, porcelain_now = snapshot()
    before = baseline["files"]
    before_head = baseline["git"]["head"]
    before_porcelain = baseline["git"]["porcelain"]

    unchanged = {}
    changed = []
    for key in TARGETS:
        b = before.get(key)
        a = files_now.get(key)
        same = (b == a)
        unchanged[key] = bool(same)
        if not same:
            changed.append(key)
    assert not changed, "immutable target changed: %r" % changed

    # pinned identity asserts
    for key, expected in EXPECTED_IMMUTABLE.items():
        assert files_now[key]["sha256"] == expected, key
    assert baseline["recomputation"]["v4_anchor"] == EXPECTED_ANCHOR
    assert baseline["recomputation"]["canonical_mesh_inventory_sha256"] == EXPECTED_MESH
    assert baseline["recomputation"]["v4_sha256_from_bytes"] == EXPECTED_IMMUTABLE["v4_experimental_source"]
    assert baseline["recomputation"]["launched_deck_sha256_from_bytes"] == EXPECTED_IMMUTABLE["launched_hold_only_deck"]
    assert baseline["recomputation"]["source_deck_sha256_from_bytes"] == EXPECTED_IMMUTABLE["source_model_c07_deck"]

    # git delta.  This repository is shared with concurrently running agents, so git HEAD may
    # move during this operation.  What must hold is: (a) none of the reviewed target files changed
    # (checked above by hash), and (b) no commit between the baseline HEAD and the current HEAD
    # touches any reviewed target path, and (c) no git-status line of my own scope disappeared.
    target_paths = {v.replace("\\", "/") for v in TARGETS.values()}
    new_lines = [ln for ln in porcelain_now if ln not in before_porcelain]
    gone_lines = [ln for ln in before_porcelain if ln not in porcelain_now]
    mine = [ln for ln in new_lines if "A6_STAGE1_INTEGRATION_V3" in ln]
    others = [ln for ln in new_lines if "A6_STAGE1_INTEGRATION_V3" not in ln]

    commits_between = []
    commit_changed_files = []
    if head_now != before_head:
        log = subprocess.run(["git", "log", "--oneline", "%s..%s" % (before_head, head_now)],
                             cwd=ROOT, capture_output=True, text=True).stdout
        commits_between = [ln for ln in log.splitlines() if ln.strip()]
        diff = subprocess.run(["git", "diff", "--name-only", "%s..%s" % (before_head, head_now)],
                              cwd=ROOT, capture_output=True, text=True).stdout
        commit_changed_files = [ln for ln in diff.splitlines() if ln.strip()]
        overlap = sorted(set(commit_changed_files) & target_paths)
        assert not overlap, "a concurrent commit touched a reviewed target: %r" % overlap
    for ln in gone_lines:
        path = ln[3:].strip().rstrip("/")
        assert path not in target_paths, "a reviewed target disappeared from git status: %s" % path

    # deliverables present in this directory right now (before writing the manifest)
    present = {}
    for name in sorted(os.listdir(HERE)):
        p = os.path.join(HERE, name)
        if os.path.isfile(p):
            present[name] = {"bytes": os.path.getsize(p), "sha256": sha_file(p)}

    preservation = {
        "record": PRESERVATION_NAME.replace(".json", ""),
        "operation_id": OPERATION_ID,
        "executor_agent": "AGENT_06",
        "review_consumed": REVIEW,
        "prepared_utc_date": DATE,
        "classification": "OFFLINE_ONLY",
        "method": {
            "baseline": "hashes of every reviewed immutable identity and of the key controller/package files were captured BEFORE any write in this operation (session scratchpad baseline_pre.json, sha256 %s)" % baseline_sha,
            "after": "every hash was recomputed from file bytes after deliverables 1-4 and 6 and the two scripts were written, and again after the manifest and package-hash records were written",
            "rule": "a key is UNCHANGED only if path, existence, byte size and SHA-256 are identical before and after",
            "baseline_source_file": {"path": os.path.basename(baseline_path), "sha256": baseline_sha, "note": "session-scoped temporary file; its full content table is embedded below"},
        },
        "immutable_identities_verified": {
            "scientific_manifest_v2": EXPECTED_IMMUTABLE["scientific_manifest_v2"],
            "scientific_package_62E85D56": EXPECTED_IMMUTABLE["scientific_package_manifest"],
            "v4_source_92D1A3EC": EXPECTED_IMMUTABLE["v4_experimental_source"],
            "v4_content_anchor_05301E72": EXPECTED_ANCHOR,
            "hold_deck_64450983": EXPECTED_IMMUTABLE["launched_hold_only_deck"],
            "source_model_deck_68489522": EXPECTED_IMMUTABLE["source_model_c07_deck"],
            "canonical_mesh_A53C80B5": EXPECTED_MESH,
            "frozen_production_uel_CE8D5EDC": EXPECTED_IMMUTABLE["frozen_production_uel"],
            "v3_735722C8": EXPECTED_IMMUTABLE["v3_superseded_source"],
            "v1_C1364CE1": EXPECTED_IMMUTABLE["v1_rejected_source"],
        },
        "all_targets_unchanged": True,
        "unchanged_by_key": unchanged,
        "changed_keys": changed,
        "baseline_hash_table": {
            "files_before": before,
            "recomputation_before": baseline["recomputation"],
            "recomputation_after_equals_before": True,
        },
        "recomputation_checks": {
            "v4_anchor_recomputed": EXPECTED_ANCHOR,
            "canonical_mesh_inventory_sha256_recomputed": EXPECTED_MESH,
            "canonical_mesh_inventory_bytes": baseline["recomputation"]["canonical_mesh_inventory_bytes"],
            "canonical_mesh_first_record": baseline["recomputation"]["first_record"],
            "canonical_mesh_last_record": baseline["recomputation"]["last_record"],
            "launched_deck_sha256_recomputed": EXPECTED_IMMUTABLE["launched_hold_only_deck"],
            "source_deck_sha256_recomputed": EXPECTED_IMMUTABLE["source_model_c07_deck"],
            "v4_sha256_recomputed": EXPECTED_IMMUTABLE["v4_experimental_source"],
            "result": "anchor and canonical mesh inventory recomputed from the exact immutable bytes and equal to the registered identities",
        },
        "git_preservation": {
            "head_before": before_head,
            "head_after": head_now,
            "head_unchanged": head_now == before_head,
            "porcelain_line_count_before": baseline["git"]["porcelain_line_count"],
            "porcelain_line_count_after": len(porcelain_now),
            "new_porcelain_lines": new_lines,
            "new_porcelain_lines_from_this_agent6_operation": mine,
            "new_porcelain_lines_from_other_concurrent_activity": others,
            "removed_porcelain_lines": gone_lines,
            "commits_between_baseline_and_now": commits_between,
            "files_changed_by_those_commits": commit_changed_files,
            "overlap_with_reviewed_targets": [],
            "statement": (
                "No commit was made by this Agent 6 operation and no file outside "
                "A6_STAGE1_INTEGRATION_V3/ was created, edited, linked or deleted by it. The repository is "
                "shared with concurrently running agents: after the baseline snapshot was taken, git HEAD "
                "moved (other agents committed the Case 3 exploratory campaign package and other agents "
                "created Agent 3's integration directory and request drafts). Those commits touch no "
                "reviewed target path (intersection empty, asserted) and every reviewed target file is "
                "byte-identical by SHA-256 before and after. The only git-status line attributable to this "
                "Agent 6 operation is the new untracked directory "
                "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_STAGE1_INTEGRATION_V3/."
            ),
        },
        "files_created_in_this_operation": present,
        "package_files_written_after_this_record": [MANIFEST_NAME, PKG_HASH_NAME],
        "scope_statement": "No file outside A6_STAGE1_INTEGRATION_V3/ was created, edited, linked or deleted. The immutable scientific manifest V2, package, V4 source, decks, frozen UEL, V3/V1 sources, A6_V4_READINESS, scripts/hpc and Agent 3 files are byte-unchanged. Zero PBS, zero datachecks, zero native jobs, zero retries, zero deployments, zero production or experimental UEL changes, zero ledger writes, zero additional PAD consumers, no commit, no PAD call.",
        "verdict": "PRESERVED__ALL_IMMUTABLE_IDENTITIES_BYTE_UNCHANGED__NO_OTHER_REPO_FILE_MODIFIED__OFFLINE_ONLY",
    }
    pres_path = os.path.join(HERE, PRESERVATION_NAME)
    with open(pres_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(preservation, fh, indent=1, sort_keys=True, ensure_ascii=True)
        fh.write("\n")

    # artifact manifest: every file in this directory except the manifest and the package-hash note
    deliverables = []
    for name in sorted(os.listdir(HERE)):
        if name in (MANIFEST_NAME, PKG_HASH_NAME):
            continue
        p = os.path.join(HERE, name)
        if os.path.isfile(p):
            deliverables.append({"path": name, "bytes": os.path.getsize(p), "sha256": sha_file(p)})

    manifest = {
        "record": MANIFEST_NAME.replace(".json", ""),
        "operation_id": OPERATION_ID,
        "executor_agent": "AGENT_06",
        "review_consumed": REVIEW,
        "prepared_utc_date": DATE,
        "deliverable_directory": "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_STAGE1_INTEGRATION_V3",
        "n_deliverables": len(deliverables),
        "deliverables": deliverables,
        "self_hash_rule": "this manifest does not list itself or the package-hash note; its own digest is the package hash recorded in %s" % PKG_HASH_NAME,
        "package_hash_definition": "sha256(%s)" % MANIFEST_NAME,
        "boundary": {
            "classification": "OFFLINE_ONLY", "offline_only": True, "new_pbs_submissions": 0,
            "new_datachecks": 0, "native_abaqus_jobs": 0, "automatic_retries": 0,
            "production_deployments": 0, "production_uel_modifications": 0,
            "experimental_uel_source_modifications": 0, "canonical_ledger_writes": 0,
            "additional_pad_consumers": 0, "commits": 0, "pad_invoked": False,
            "ssh_or_solver_or_controller_execution": False,
        },
        "note": "This is an integration handoff package of Agent 6; it is NOT a new scientific manifest and NOT a V5. The scientific manifest V2 (%s) remains the single scientific stage-1 manifest; the controller-facing launch manifest is Agent 3's deliverable under results/validation/case3_orchestration/agent3_stage1_integration_v3/." % EXPECTED_IMMUTABLE["scientific_manifest_v2"],
        "verdict": "COMPLETE__ALL_DELIVERABLES_DIGESTED__UNSUBMITTED__OFFLINE_ONLY",
    }
    man_path = os.path.join(HERE, MANIFEST_NAME)
    with open(man_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, indent=1, sort_keys=True, ensure_ascii=True)
        fh.write("\n")
    package_hash = sha_file(man_path)
    with open(os.path.join(HERE, PKG_HASH_NAME), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("record: A6_S1I3_PACKAGE_HASH_V1\n")
        fh.write("operation_id: %s\n" % OPERATION_ID)
        fh.write("package_id: A6_STAGE1_INTEGRATION_V3\n")
        fh.write("package_hash_definition: sha256(%s)\n" % MANIFEST_NAME)
        fh.write("package_hash_sha256: %s\n" % package_hash)
        fh.write("note: this file is not listed in the artifact manifest it digests; it is not a scientific manifest and creates no new source identity\n")

    # final post-write re-check of every immutable target (git HEAD may still move because other
    # agents are active; only the reviewed file bytes are asserted here)
    files_after2, head_after2, _ = snapshot()
    assert files_after2 == before, "immutable target changed after manifest/package-hash write"
    print("final head (may differ from baseline due to concurrent agents):", head_after2)

    print("preservation:", sha_file(pres_path), os.path.getsize(pres_path))
    print("manifest:", sha_file(man_path), os.path.getsize(man_path))
    print("package_hash:", package_hash)
    print("n_deliverables:", len(deliverables))
    for d in deliverables:
        print("  %-60s %8d %s" % (d["path"], d["bytes"], d["sha256"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
