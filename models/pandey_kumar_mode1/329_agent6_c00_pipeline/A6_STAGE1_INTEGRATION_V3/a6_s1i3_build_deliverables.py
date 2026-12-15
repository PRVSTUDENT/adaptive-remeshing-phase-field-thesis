# -*- coding: utf-8 -*-
"""Agent 6 - A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V3.

Builds the scientific-to-controller binding map and the Agent 6 handoff records
for the ORCH56 (HND-C22R-ORCH56-20261215-001) integration closure.

OFFLINE ONLY.  Read-only on every existing file.  Writes only inside
models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_STAGE1_INTEGRATION_V3/.

Every scientific value quoted in the deliverables is read from the immutable
scientific manifest V2 / package records and asserted against the expected
pinned value, so a transcription error fails the build.
"""
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
V2_DIR = os.path.join(ROOT, "models", "pandey_kumar_mode1", "329_agent6_c00_pipeline", "A6_STAGE1_CLOSURE_V2")

# ---------------------------------------------------------------------------
# pinned identities (recomputed and asserted below)
# ---------------------------------------------------------------------------
MANIFEST_V2_SHA = "4DCD3DBDA87019DBF8DB01CCF02ED5785F5DDD1F4A337B0C250C84E2A62E493E"
PKG_MANIFEST_SHA = "62E85D5639CB4233DF9129400474DFCF9D93DFBF736DA232DE344D5DE3ACBB2C"
UEL = "92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F"
ANCHOR = "05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA"
HOLD = "64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E"
SOURCE = "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366"
MESH = "A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97"
FROZEN = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
V3SHA = "735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1"
V1SHA = "C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D"
AC_CONTRACT_SHA = "C34BA22C4383D16A540033F081A81EA9A5CD44DB358F79E6C7DC3B7542CFAD6C"
BINDING_V2_SHA = "8067BED937F67E95DDC86FFCD195FDF992A8C057673220066CA07776404FCC40"
RELEASE_PKG_SHA = "370D9D5813A811599CFE629BE899A2329EE5C732E0042DC5B08985437033ECC9"
PREFLIGHT_SHA = "83C89EFC814E5B693326BE9790C5A3028C6A1D076984CDC801021C4353BD2DBA"
ROLLBACK_SHA = "8C12D23F790353FC517770403F4436B0A2A71B5099F704B1C9875596BC695D96"
REMAINING_SHA = "8943E8A0572280EABB4A0D17356BD6C81BCA00A9F01D5E8912DC0EB3B0B1692A"
MESH_ID_REC_SHA = "92DE2F8A93684DAD58348F38F4F8BA1F6F636B29711275B5BD4C089A19DB49A4"
DECK_BIND_SHA = "6F94F00AF07B3054B3EBE6A03A78E3C6792AF6F04500AD355CE5E48BC6FA6F8B"
IDENT_RECOMP_SHA = "B310E3E76F69533D60FF84ECDAC0758419966B4378E37C140E9A85B9A5C30AF3"
ABI_CLOSURE_SHA = "864B247998C92B6B36B23DB6A79E74AA24C72BF6DBA9E6B82C9853E5E632054E"
HPC_GATE = "A859659AA37671B79C69D5EB6A185BABA8D02424BE56F4C455290A72CC2530E8"
HPC_ENTRY = "7C164132409389D4351A5C8FB7BB5676F238DDFD49E18FD2ABFD59484A26D472"
CAND_GATE = "D13E766A6BA05F32FB776648D565C5EE2CA803F777D778B0DE3C5807F1277B47"
CAND_PREFLIGHT = "4F50C89F80BC6EA8D6B73919EB5F6A684DD9AE848FB858BECD5A4AC95FFC97FF"
CAND_PS1 = "3A66B214688267D016FFB3C4B2FFD912C17DC2059EA996BEFE88E74CED97272E"
CAND_TRUST_ROOT = "8E820D3305C5E05FE2C38EB181E6E176EF3502442798694FFFF463AECCAD167E"
FIXT_BINDINGS_SHA = "329A6329ACF917A8FB14235EECA93FCB46E26419D2422B6BCAB7700924E2EAB7"
FIXT_W09_SHA = "53D69F45CAA8432C650A260CBEC1E5656ED1640B90721A159298BA6095E482D4"
LEDGER_SHA = "B427B399604808F82C2826C53877E78A54194E3118D54626A73B736DD91E63B8"
ORCH56_INNER_SHA = "656996EB267F9700FA930E6404C5BD81558C138E85399914D46E3F7318B69631"
HIST_V4_MANIFEST_SHA = "92C1B3596AEBE2711DD43346B8B5CA1E055826EDD65491BEE4D35D70F7D5BB9E"
HIST_V4_INDEX_SHA = "8DC4BB64BBEDEB50513A25F117672A8EDEEAB0D13155E8FE3591F03326DF9798"
V4_READINESS_MANIFEST_SHA = "BBD35C6CEC93A8CC90DB350886202FF1D2BB6E7F3870499A025A680497830C64"
MESH_RECORD_FILE_SHA = "8CA4980591C5B92413E07512FE2A5A01CCA5115950D507080F6AE2FC19072C48"

# Reviewer-approved (provisional) marker decision
MARKER_BYTES = 4

OPERATION_ID = "A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V3"
REVIEW = "HND-C22R-ORCH56-20261215-001"
DATE = "2026-12-15"

CAMPAIGN = "C3_C07_HOLD_GATE_QUALIFICATION_V1"
EXEC_OPERATION = "A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4"
JOB = "c3_c07q_a1_s1_hold_dc"
ADAPTER = "mode1-rc03v4-stage1-qualification-v1"
TECH_STAGE = "RC03_V4_STAGE1_HOLD_DATACHECK"
CONTRACT_ID = "RC03_V4_STAGE1_EXACT_BINDING_V1"
SCHEMA = "A6CBSTATE_v2"
NPHYS = 16335
CONTRACT_FILES = [
    "cb_exec_mode_v3.txt",
    "cb_exec_mode_v3.sha256",
    "cb_attempt_auth_v1.txt",
    "cb_attempt_auth_v1.sha256",
]
HOLD_DECK_NAME = "PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp"
SOURCE_DECK_NAME = "PK_METHOD_C_CASE3_CYCLE7.inp"
UEL_NAME = "f42_mixed_uel_restart_aware_rc03_v4.for"
PBS_NAME = "submit_M1_C3_C07_A1_S1_HOLD_DC.pbs"
NOTIFY_NAME = "job_notifications.sh"
JOB_PURPOSE = ("RC03 V4 stage-1 HOLD datacheck: software, deck and restart-interface qualification only "
               "(no physical result is produced or claimed)")

ABAQUS_INVOCATION_REQUIRED = (
    "abaqus job=c3_c07q_a1_s1_hold_dc input=PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp "
    "user=f42_mixed_uel_restart_aware_rc03_v4.for cpus=1 memory='16 gb' datacheck interactive"
)
GUARDED_COMMAND_TEMPLATE = (
    'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
    '-RemoteCommand "qsub -q entry_imfdfkmq <REMOTE_RUN_DIR>/submit_M1_C3_C07_A1_S1_HOLD_DC.pbs"'
)
REMOTE_RUN_DIR_REGEX = r"^/scratch(?:9|temp)/pr21vyci/runs/mode1_[a-z0-9_/]+$"


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest().upper()


def load(name):
    with open(os.path.join(V2_DIR, name), "r", encoding="utf-8") as fh:
        return json.load(fh)


def json_path(obj, path):
    cur = obj
    for tok in path.split("."):
        if "[" in tok:
            key, idx = tok[:-1].split("[")
            cur = cur[key][int(idx)]
        else:
            cur = cur[tok]
    return cur


def has_path(obj, path):
    try:
        json_path(obj, path)
        return True
    except Exception:
        return False


def write_json(name, obj):
    path = os.path.join(HERE, name)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True, ensure_ascii=True)
        fh.write("\n")
    return path


BOUNDARY = {
    "additional_pad_consumers": 0,
    "automatic_retries": 0,
    "canonical_ledger_writes": 0,
    "classification": "OFFLINE_ONLY",
    "commits": 0,
    "experimental_uel_source_modifications": 0,
    "native_abaqus_jobs": 0,
    "new_datachecks": 0,
    "new_pbs_submissions": 0,
    "pad_invoked": False,
    "production_deployments": 0,
    "production_uel_modifications": 0,
    "ssh_or_solver_or_controller_execution": False,
}

A6_FILES = {
    "acceptance_contract_v2": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json", "sha256": AC_CONTRACT_SHA},
    "binding_fields_for_agent3_v1": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json", "sha256": BINDING_V2_SHA},
    "canonical_mesh_identity_v1": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_CANONICAL_MESH_IDENTITY_V1.json", "sha256": MESH_ID_REC_SHA},
    "launched_deck_binding_inventory_v1": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_LAUNCHED_DECK_BINDING_INVENTORY_V1.json", "sha256": DECK_BIND_SHA},
    "preflight_expectations_v1": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_PREFLIGHT_EXPECTATIONS_V1.json", "sha256": PREFLIGHT_SHA},
    "rollback_procedure_v1": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_ROLLBACK_PROCEDURE_V1.json", "sha256": ROLLBACK_SHA},
    "stage1_release_package_v1": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_STAGE1_RELEASE_PACKAGE_V1.json", "sha256": RELEASE_PKG_SHA},
    "stage1_manifest_v2": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_STAGE1_MANIFEST_V2.json", "sha256": MANIFEST_V2_SHA},
    "identity_recomputation_v1": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_IDENTITY_RECOMPUTATION_V1.json", "sha256": IDENT_RECOMP_SHA},
    "full_mesh_element_index_closure_v1": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_FULL_MESH_ELEMENT_INDEX_AND_STATE_ABI_CLOSURE_V1.json", "sha256": ABI_CLOSURE_SHA},
}

AGENT3_FILES = {
    "deployable/mode1_execution_gate.py": CAND_GATE,
    "deployable/preflight_package49_authorization.py": CAND_PREFLIGHT,
    "deployable/Submit-Mode1Batch.ps1": CAND_PS1,
    "deployable/rc03v4_stage1_trust_root.py": CAND_TRUST_ROOT,
}


def common_header(record):
    return {
        "record": record,
        "operation_id": OPERATION_ID,
        "executor_agent": "AGENT_06",
        "review_consumed": REVIEW,
        "prepared_utc_date": DATE,
        "boundary": BOUNDARY,
    }


def entry(controller_field, required_value, enforced, rule, present, v2_path, v2_value,
          resolution, action, notes=None):
    e = {
        "controller_field": controller_field,
        "required_value": required_value,
        "validator_enforced": enforced,
        "validator_rule": rule,
        "present_in_scientific_manifest_v2": present,
        "v2_source_path": v2_path,
        "v2_source_value": v2_value,
        "controller_resolution_rule": resolution,
        "action_for_controller_facing_manifest": action,
    }
    if notes:
        e["notes"] = notes
    return e


def build_binding_map(v2):
    """Assemble the scientific-to-controller binding map; assert every V2 value."""
    assert sha_file(os.path.join(V2_DIR, "A6_S1V2_STAGE1_MANIFEST_V2.json")) == MANIFEST_V2_SHA
    assert sha_file(os.path.join(V2_DIR, "A6_S1V2_ARTIFACT_MANIFEST_V1.json")) == PKG_MANIFEST_SHA
    assert sha_file(os.path.join(V2_DIR, "A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json")) == AC_CONTRACT_SHA
    assert sha_file(os.path.join(V2_DIR, "A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json")) == BINDING_V2_SHA

    def v2val(path):
        val = json_path(v2, path)
        return val

    # --- scientific manifest V2 asserts (values that must be mapped) --------
    assert v2["operation_id"] == CAMPAIGN
    assert v2["prepared_by_operation"] == "A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V2"
    assert v2["stage"] == 1
    assert v2["stage_kind"] == "HOLD_DATACHECK"
    assert v2["job_name"] == JOB
    assert v2["experimental_identity"]["sha256"] == UEL
    assert v2["experimental_identity"]["uel_anchor_sha256"] == ANCHOR
    assert v2["input_identity"]["hold_uel"]["sha256"] == UEL
    assert v2["input_identity"]["launched_input_deck"]["sha256"] == HOLD
    assert v2["input_identity"]["launched_input_deck"]["bytes"] == 7163153
    assert v2["input_identity"]["source_model_deck"]["sha256"] == SOURCE
    assert v2["input_identity"]["source_model_deck"]["bytes"] == 7163492
    assert not has_path(v2, "input_identity.hold_only_deck")
    assert not has_path(v2, "c07_receiver_mesh.deck_sha256")
    assert v2["c07_receiver_mesh"]["canonical_inventory_sha256"] == MESH
    assert v2["c07_receiver_mesh"]["canonical_inventory_bytes"] == 1030612
    assert v2["c07_receiver_mesh"]["physical_element_count"] == NPHYS
    assert v2["execution_mode_contract"]["required_files_four"] == CONTRACT_FILES
    assert not has_path(v2, "execution_mode_contract.required_files")
    assert v2["execution_mode_contract"]["descriptor_content_fresh"][6] == "campaign=" + CAMPAIGN
    assert v2["execution_mode_contract"]["descriptor_content_fresh"][7] == "operation=" + EXEC_OPERATION
    assert v2["execution_mode_contract"]["descriptor_content_fresh"][8] == "uel_sha256=" + UEL
    assert v2["execution_mode_contract"]["descriptor_content_fresh"][9] == "uel_anchor_sha256=" + ANCHOR
    assert v2["execution_mode_contract"]["descriptor_content_fresh"][10] == "deck_sha256=" + HOLD
    assert v2["execution_mode_contract"]["descriptor_content_fresh"][11] == "mesh_sha256=" + MESH
    assert v2["execution_mode_contract"]["descriptor_content_fresh"][17] == "schema=" + SCHEMA
    assert v2["execution_mode_contract"]["descriptor_content_fresh"][18] == "marker_bytes=${MARKER_BYTES}"
    assert not has_path(v2, "adapter")
    assert not has_path(v2, "technical_stage")
    assert not has_path(v2, "stage1_qualification_contract")
    assert not has_path(v2, "scientific_scope")
    assert not has_path(v2, "nphys")
    assert not has_path(v2, "schema")
    assert not has_path(v2, "marker_bytes")
    assert not has_path(v2, "max_submissions")
    assert not has_path(v2, "automatic_retry")
    assert not has_path(v2, "external_predecessor_required")
    assert not has_path(v2, "acceptance")
    assert v2["resources"]["ncpus"] == 1
    assert v2["resources"]["cpus_abaqus_arg"] == 1
    assert v2["resources"]["memory_gb_max"] == 16
    assert v2["resources"]["walltime"] == "00:30:00"
    assert v2["resources"]["mpi"] is False
    assert v2["resources"]["nodes"] == 1
    assert v2["resources"]["queue"] == "entry_imfdfkmq"
    assert v2["zero_retries"]["automatic_retries"] == 0
    assert v2["zero_retries"]["manual_retries"] == 0
    assert v2["zero_retries"]["resubmission_under_same_authorization"] is False
    assert v2["pbs_script_status"] == "NOT_WRITTEN__NOT_STAGED"
    assert "datacheck" not in v2["launch_form_proposal_only"]
    assert v2["acceptance_criteria"][0].startswith("AC1-1")
    assert v2["acceptance_criteria"][1].startswith("AC1-2")
    assert v2["acceptance_criteria"][4].startswith("AC1-5")
    assert len(v2["acceptance_criteria"]) == 5
    assert v2["does_not_create_a_new_source_identity"] is True

    # binding fields record asserts (the A6-side records, not the manifest)
    bind = load("A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json")
    assert bind["stage_1_manifest_for_the_gate"]["proposed_adapter_id"] == "mode1-case3-rc03v4-hold-datacheck-v1"
    assert bind["stage_1_manifest_for_the_gate"]["proposed_technical_stage"] == TECH_STAGE
    assert bind["stage_1_manifest_for_the_gate"]["scientific_scope"] == "MODE1"
    assert bind["stage_1_manifest_for_the_gate"]["required_batch_fields"]["jobs[0]"]["id"] == "C3_C07_A1_S1_HOLD_DC"
    assert bind["constants"]["max_submissions"] == 1
    assert bind["constants"]["automatic_retry"] is False
    assert bind["constants"]["cpus"] == 1
    assert bind["constants"]["memory_gb"] == 16
    assert bind["constants"]["schema"] == SCHEMA
    assert bind["constants"]["nphys"] == NPHYS
    assert bind["constants"]["job_name"] == JOB

    rel = load("A6_S1V2_STAGE1_RELEASE_PACKAGE_V1.json")
    assert rel["what_is_requested"]["resource_limits"]["maximum_submissions"] == 1
    assert rel["what_is_requested"]["resource_limits"]["cpus"] == 1
    assert rel["what_is_requested"]["resource_limits"]["memory_gb_max"] == 16
    assert rel["reservation_contract"]["predecessor"] is None
    assert rel["reservation_contract"]["stage_1_requires_no_predecessor_artefact"] is True

    bm = []

    # ---------------- ORCH56-INT-01 adapter identity -----------------------
    bm.append(entry(
        "adapter", ADAPTER, True,
        "validate_stage1_manifest: batch['adapter'] == RC03V4_STAGE1_ADAPTER",
        "ABSENT", None, None,
        "no alias; flat field only",
        "ADD_FLAT. Value supplied by Agent 3's adopted adapter identity (fixture adapter_identity.adapter / trust-root const RC03V4_STAGE1_ADAPTER).",
        "A6's earlier proposed adapter id mode1-case3-rc03v4-hold-datacheck-v1 "
        "(A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json stage_1_manifest_for_the_gate.proposed_adapter_id) "
        "is WITHDRAWN/SUPERSEDED; do not use it and do not introduce a second alias adapter or duplicate execution lane."))
    bm.append(entry(
        "technical_stage", TECH_STAGE, True,
        "validate_stage1_manifest: batch['technical_stage'] == RC03V4_STAGE1_TECHNICAL_STAGE",
        "ABSENT", None, None,
        "no alias; flat field only",
        "ADD_FLAT",
        "Same token A6 already requested in A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json "
        "stage_1_manifest_for_the_gate.proposed_technical_stage = RC03_V4_STAGE1_HOLD_DATACHECK."))
    bm.append(entry(
        "stage1_qualification_contract", CONTRACT_ID, True,
        "validate_stage1_manifest: batch['stage1_qualification_contract'] == RC03V4_STAGE1_CONTRACT_ID (opt-in marker)",
        "ABSENT", None, None,
        "no alias; flat field only",
        "ADD_FLAT. Value supplied by Agent 3's fixture adapter_identity.stage1_qualification_contract / trust-root const.",
        "The opt-in marker ORCH56-E02 refers to; it is what admits the V4 stage-1 lane only."))

    # ---------------- ORCH56-INT-02 campaign/operation/provenance ---------
    bm.append(entry(
        "campaign_id", CAMPAIGN, True,
        "resolve_stage1_binding_fields: campaign = batch.campaign_id or batch.campaign or batch.operation_id; validate: == CAMPAIGN",
        "FLAT_BUT_MISNAMED",
        "operation_id", v2val("operation_id"),
        "batch.campaign_id (preferred) else batch.campaign else batch.operation_id",
        "ADD_FLAT campaign_id = C3_C07_HOLD_GATE_QUALIFICATION_V1. The V2 top-level operation_id field holds the CAMPAIGN id (historical semantic collision); do NOT copy V2 operation_id into the controller-facing operation_id.",
        "Same string also stored in V2 execution_mode_contract.descriptor_content_fresh[6] = 'campaign=C3_C07_HOLD_GATE_QUALIFICATION_V1', "
        "descriptor_content_restart[6], and the A6 controller-binding record constants.campaign."))
    bm.append(entry(
        "operation_id", EXEC_OPERATION, True,
        "resolve_stage1_binding_fields: operation = batch.operation_id if == OPERATION else batch.operation or batch.prepared_by_operation; validate: == OPERATION",
        "NESTED_ONLY",
        "execution_mode_contract.descriptor_content_fresh[7]", v2val("execution_mode_contract.descriptor_content_fresh[7]"),
        "batch.operation_id (when equal to OPERATION) else batch.operation else batch.prepared_by_operation",
        "ADD_FLAT operation_id = A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4 (also carried as descriptor_content_restart[7], auth line 'operation=', A6 binding record constants.operation).",
        "ADD_FLAT is mandatory: the V4 manifest does not store this value at top level and the resolver never parses descriptor_content_fresh."))
    bm.append(entry(
        "prepared_by_operation", OPERATION_ID, True,
        "resolve_stage1_binding_fields reads batch.prepared_by_operation only as an operation fallback (must therefore NOT hold a non-OPERATION string if operation_id is absent)",
        "FLAT_DIFFERENT_VALUE",
        "prepared_by_operation", v2val("prepared_by_operation"),
        "used as operation fallback only",
        "SET to A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V3 (package-preparation provenance). Keep distinct from campaign_id and from execution operation_id.",
        "The V2 value (..._CLOSURE_V2) is the immutable scientific-manifest preparation provenance; the V2 record is not edited."))

    # ---------------- ORCH56-INT-03 flat identity fields -------------------
    bm.append(entry(
        "uel_sha256", UEL, True,
        "resolve: batch.uel_sha256 or batch.experimental_identity.sha256; validate: .upper() == UEL_SHA",
        "NESTED",
        "experimental_identity.sha256", v2val("experimental_identity.sha256"),
        "flat uel_sha256 || experimental_identity.sha256",
        "ADD_FLAT (the nested alias experimental_identity.sha256 also resolves to the same exact value).",
        "Duplicate V2 storage input_identity.hold_uel.sha256 = same value; V2 descriptor_content_fresh[8] 'uel_sha256=' = same value."))
    bm.append(entry(
        "uel_content_anchor_sha256", ANCHOR, True,
        "resolve: batch.uel_content_anchor_sha256 or batch.experimental_identity.uel_anchor_sha256; validate: .upper() == UEL_ANCHOR",
        "NESTED",
        "experimental_identity.uel_anchor_sha256", v2val("experimental_identity.uel_anchor_sha256"),
        "flat uel_content_anchor_sha256 || experimental_identity.uel_anchor_sha256",
        "ADD_FLAT (nested alias resolves; note the key-name difference uel_content_anchor_sha256 vs V2 uel_anchor_sha256).",
        "V2 descriptor_content_fresh[9] 'uel_anchor_sha256=' = same value."))
    bm.append(entry(
        "launched_deck_sha256", HOLD, True,
        "resolve: batch.launched_deck_sha256 or batch.input_identity.hold_only_deck.sha256 or batch.input_sha256; validate: .upper() == HOLD_DECK_SHA",
        "NESTED_DIFFERENT_KEY",
        "input_identity.launched_input_deck.sha256", v2val("input_identity.launched_input_deck.sha256"),
        "flat launched_deck_sha256 || input_identity.hold_only_deck.sha256 || input_sha256",
        "ADD_FLAT launched_deck_sha256 = 64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E. Optionally also mirror the documented nested alias input_identity.hold_only_deck = {'sha256': same value} in the controller-facing manifest.",
        "V2 stores this value under input_identity.launched_input_deck.sha256; V2 has NO input_identity.hold_only_deck node, so the resolver alias misses it. V2 also carries bytes 7163153, lines 114497, role LAUNCHED_INPUT__AUTHORIZATION_BINDS_THESE_BYTES and descriptor_content_fresh[10] 'deck_sha256='. Do not edit V2."))
    bm.append(entry(
        "source_model_deck_sha256", SOURCE, True,
        "resolve: batch.source_model_deck_sha256 or batch.c07_receiver_mesh.deck_sha256; validate: .upper() == SOURCE_DECK_SHA and launched != source",
        "NESTED_DIFFERENT_KEY",
        "input_identity.source_model_deck.sha256", v2val("input_identity.source_model_deck.sha256"),
        "flat source_model_deck_sha256 || c07_receiver_mesh.deck_sha256",
        "ADD_FLAT source_model_deck_sha256 = 684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366. Do NOT reintroduce the ambiguous historical c07_receiver_mesh.deck_sha256 field; keep the value as lineage only.",
        "V2 input_identity.source_model_deck.role = MODEL_LINEAGE_ONLY__NEVER_LAUNCHED__NEVER_WRITTEN_INTO_THE_DESCRIPTOR_AS_deck_sha256; bytes 7163492, path 325_c22_restart_investigation/prospective_prep/PK_METHOD_C_CASE3_CYCLE7.inp."))
    bm.append(entry(
        "canonical_mesh_inventory_sha256", MESH, True,
        "resolve: batch.canonical_mesh_inventory_sha256 or batch.c07_receiver_mesh.canonical_inventory_sha256 or batch.mesh_sha256; validate: not placeholder and .upper() == MESH_INVENTORY_SHA",
        "NESTED",
        "c07_receiver_mesh.canonical_inventory_sha256", v2val("c07_receiver_mesh.canonical_inventory_sha256"),
        "flat canonical_mesh_inventory_sha256 || c07_receiver_mesh.canonical_inventory_sha256 || mesh_sha256",
        "ADD_FLAT (the nested alias c07_receiver_mesh.canonical_inventory_sha256 also resolves to the same exact value).",
        "V2 c07_receiver_mesh.canonical_inventory_bytes = 1030612; descriptor_content_fresh[11] 'mesh_sha256=' = same value; recomputed from the exact launched deck bytes this operation."))

    # ---------------- ORCH56-INT-04 contract file inventory ----------------
    bm.append(entry(
        "execution_mode_contract.required_files", CONTRACT_FILES, True,
        "validate_stage1_manifest: isinstance(list), len == 4, [str(e).split()[0] for e in required_files] == CONTRACT_FILES",
        "NESTED_DIFFERENT_KEY",
        "execution_mode_contract.required_files_four", v2val("execution_mode_contract.required_files_four"),
        "reads execution_mode_contract.required_files only (no alias, no fallback to required_files_four)",
        "POPULATE execution_mode_contract.required_files with the exact ordered four-file list; keep any copy of required_files_four only as documentation. Verify equality against V2 execution_mode_contract.required_files_four (ordered, exact).",
        "Order is significant only through list equality after first-token normalisation. The four contract files are controller-written and must NOT appear in files{}."))

    # ---------------- ORCH56-INT-05 controller batch manifest fields ------
    bm.append(entry(
        "scientific_scope", "MODE1", True,
        "validate_stage1_manifest: batch['scientific_scope'] == 'MODE1'",
        "ABSENT", None, None,
        "no alias; flat field only",
        "ADD_FLAT",
        "A6 controller-binding record stage_1_manifest_for_the_gate.scientific_scope = MODE1."))
    bm.append(entry(
        "batch_name", "must start with 'MODE1_' or 'M1_'", True,
        "validate_stage1_manifest: str(batch.get('batch_name')).startswith(('MODE1_','M1_'))",
        "ABSENT", None, None,
        "no alias; flat field only",
        "ADD_FLAT; value chosen by Agent 3 inside the registered scope (suggestion: MODE1_C3_C07_A1_S1_HOLD_DC).",
        "Not pinned by A6; the only constraint is the registered prefix."))
    bm.append(entry(
        "stage", 1, True,
        "validate_stage1_manifest: batch['stage'] == 1",
        "FLAT",
        "stage", v2val("stage"),
        "direct",
        "COPY_VERBATIM"))
    bm.append(entry(
        "stage_kind", "HOLD_DATACHECK", True,
        "validate_stage1_manifest: batch['stage_kind'] == 'HOLD_DATACHECK'",
        "FLAT",
        "stage_kind", v2val("stage_kind"),
        "direct",
        "COPY_VERBATIM"))
    bm.append(entry(
        "stage_job_name", JOB, True,
        "resolve: batch.stage_job_name or batch.job_name; validate: == STAGE_JOB[1]",
        "FLAT_ALIAS_ONLY",
        "job_name", v2val("job_name"),
        "flat stage_job_name || job_name",
        "SET stage_job_name = c3_c07q_a1_s1_hold_dc (keeping job_name = same value is admissible; the alias resolves exactly).",
        "Use the lowercase canonical job id everywhere (job.id, descriptor job=, auth job=). The historical uppercase id C3_C07_A1_S1_HOLD_DC in the A6 binding record is a deprecated alias."))
    bm.append(entry(
        "nphys", NPHYS, True,
        "validate_stage1_manifest: int(batch.get('nphys', -1)) == 16335",
        "NESTED",
        "c07_receiver_mesh.physical_element_count", v2val("c07_receiver_mesh.physical_element_count"),
        "top-level only (no nested alias, no coercion of a nested path)",
        "ADD_FLAT integer nphys = 16335",
        "Also stored in V2 execution_mode_contract.descriptor_content_fresh[4] = 'nphys=16335' and A6 binding record constants.nphys."))
    bm.append(entry(
        "schema", SCHEMA, True,
        "validate_stage1_manifest: batch['schema'] == 'A6CBSTATE_v2'",
        "NESTED_ONLY",
        "execution_mode_contract.descriptor_content_fresh[17]", v2val("execution_mode_contract.descriptor_content_fresh[17]"),
        "top-level only",
        "ADD_FLAT schema = A6CBSTATE_v2",
        "Also A6 binding record constants.schema; descriptor_content_restart[17] is the same template value."))
    bm.append(entry(
        "marker_bytes", MARKER_BYTES, True,
        "validate_stage1_manifest: int(batch.get('marker_bytes', -1)) == 4 (MARKER_BYTES)",
        "ABSENT_INTEGER_PLACEHOLDER_ONLY",
        "execution_mode_contract.runtime_tokens.${MARKER_BYTES}",
        v2val("execution_mode_contract.runtime_tokens")["${MARKER_BYTES}"],
        "top-level integer only",
        "ADD_FLAT integer marker_bytes = 4. The V2 descriptor template line 'marker_bytes=${MARKER_BYTES}' is a runtime token, not an integer, and no top-level integer exists in V2.",
        "Reviewer-approved PROVISIONAL value (HND-C22R-ORCH56 marker_bytes_decision): NOT native verified; the UEL compares the declared value with its own probe and fails closed with code 66 on mismatch; do not auto-switch to 8; do not regenerate authorization files after reservation; preserve the native probe and code 66."))
    bm.append(entry(
        "max_submissions", 1, True,
        "validate_stage1_manifest: batch['max_submissions'] == 1 (job-level also == 1)",
        "ABSENT",
        None, None,
        "top-level and job-level (no alias)",
        "ADD_FLAT integer max_submissions = 1 at batch level and in jobs[0]",
        "A6 binding record constants.max_submissions = 1; release package what_is_requested.resource_limits.maximum_submissions = 1."))
    bm.append(entry(
        "automatic_retry", False, True,
        "validate_stage1_manifest: batch['automatic_retry'] is False (identity check; JSON false)",
        "ABSENT_BOOLEAN",
        "zero_retries.automatic_retries", v2val("zero_retries.automatic_retries"),
        "top-level boolean only",
        "ADD_FLAT automatic_retry = false (JSON false, not 0)",
        "V2 zero_retries: automatic_retries 0, manual_retries 0, resubmission_under_same_authorization false, on_failure STOP_PACKAGE_NO_RETRY; A6 binding record constants.automatic_retry = false."))
    bm.append(entry(
        "external_predecessor_required", False, True,
        "validate_stage1_manifest: PREDECESSOR_REQUIREMENT_KEY='external_predecessor_required'; if present must be in (False, None); plus refusal of any non-empty predecessor_required / predecessor_identity / predecessor_receipt_sha256 / external_predecessor_pbs_job_id / external_predecessor_reservation / standalone_solve_contract / standalone_solve_contract_key, and of batch.depends_on",
        "ABSENT",
        None, None,
        "top-level boolean only",
        "ADD_FLAT external_predecessor_required = false; include none of the other predecessor keys and no batch-level depends_on",
        "Stage 1 is FRESH (V2 descriptor_content_fresh[1] mode=FRESH, [3] pred=NONE, [5] pred_dir=NONE, [12] pred_reservation=NONE; release package reservation_contract.predecessor null / predecessor_receipt null / predecessor_reservation null / stage_1_requires_no_predecessor_artefact true)."))

    # ---------------- resources -------------------------------------------
    bm.append(entry(
        "resources", "exact stage-1 envelope (see resource_alias_reconciliation)", True,
        "validate_stage1_manifest: resources['ncpus'] == 1 and resources.get('cpus_abaqus_arg', 1) == 1; resources['memory_gb_max'] == 16; resources['walltime'] == '00:30:00'; resources.get('mpi', False) is False and resources.get('smp', False) is False",
        "FLAT_OBJECT_SATISFIED",
        "resources", v2val("resources"),
        "direct object",
        "COPY V2 resources verbatim (it already satisfies every implementation-enforced check) and add the documented aliases cpus/memory_gb/walltime_hours/max_submissions/automatic_retry and explicit smp=false (see resource_alias_reconciliation).",
        "Do not rename ncpus/cpus_abaqus_arg/memory_gb_max/walltime away; they are the enforced keys."))

    # ---------------- acceptance block -------------------------------------
    bm.append(entry(
        "acceptance", "non-empty reference to the stage-1 acceptance contract (fixture-documented; not read by validate_stage1_manifest)", False,
        "fixture STAGE1_MANIFEST_EXPECTED_BINDINGS_V2 required_controller_manifest_fields.flat_preferred.acceptance = nonempty string",
        "ABSENT",
        "acceptance_contract_record", v2val("acceptance_contract_record"),
        "n/a",
        "ADD_FLAT acceptance = non-empty string, e.g. 'A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json sha256 C34BA22C4383D16A540033F081A81EA9A5CD44DB358F79E6C7DC3B7542CFAD6C'.",
        "Documentation field only in the candidate validator; harmless to supply."))
    bm.append(entry(
        "acceptance_criteria", v2val("acceptance_criteria"), True,
        "validate_stage1_manifest: non-empty list of non-empty strings, at least one entry starting 'AC1-'",
        "FLAT",
        "acceptance_criteria", v2val("acceptance_criteria"),
        "direct list",
        "COPY_VERBATIM (5 entries AC1-1 .. AC1-5 already present in V2)"))

    # ---------------- job block -------------------------------------------
    bm.append(entry(
        "jobs", "exactly one DATACHECK job (see jobs_block_requirements)", True,
        "validate_stage1_manifest: len(batch['jobs']) == 1 and every jobs[0] check below",
        "ABSENT",
        None, None,
        "top-level list",
        "ASSEMBLE one exact job object (see jobs_block_requirements).",
        "Single DATACHECK job c3_c07q_a1_s1_hold_dc; no solve, no restart job, no second job."))

    return bm


def build_deliverable_1(v2):
    binding_map = build_binding_map(v2)
    v2_resources = json_path(v2, "resources")

    contract_files_v2 = json_path(v2, "execution_mode_contract.required_files_four")

    reconcile = {
        "issue": "ORCH56-INT-05 additional_requirement: the actual validator checks resources.ncpus and resources.memory_gb_max, whereas the Agent 3 fixture documentation also describes cpus and memory_gb.",
        "implementation_enforced_resources_keys": {
            "ncpus": 1,
            "cpus_abaqus_arg": 1,
            "memory_gb_max": 16,
            "walltime": "00:30:00",
            "mpi": False,
            "smp": False,
        },
        "fixture_documented_resources_alias_keys": {
            "cpus": 1,
            "memory_gb": 16,
            "walltime_hours": 0.5,
            "max_submissions": 1,
            "automatic_retry": False,
        },
        "job_level_enforced_keys": {
            "cpus": 1,
            "memory_gb": 16,
            "walltime_hours": 0.5,
            "queue": "entry_imfdfkmq",
            "execution": "single-rank serial",
            "mpi": False,
            "smp": False,
            "max_submissions": 1,
        },
        "v2_resources_verbatim": v2_resources,
        "reconciliation_rule": [
            "Copy the V2 resources object verbatim into the controller-facing manifest (every implementation-enforced key is already present and exact).",
            "ADD the fixture-documented aliases cpus=1, memory_gb=16, walltime_hours=0.5, max_submissions=1, automatic_retry=false as additive documentation; also add explicit smp=false (the validator defaults an absent smp to false, so this only removes ambiguity).",
            "ASSERT the consistency identities: ncpus == cpus_abaqus_arg == cpus == 1; memory_gb_max == memory_gb == 16; walltime == '00:30:00' and walltime_hours == 0.5; max_submissions == 1; automatic_retry is false; mpi is false and smp is false.",
            "The validator enforces ncpus/cpus_abaqus_arg/memory_gb_max/walltime/mpi/smp at resources level and cpus/memory_gb/walltime_hours/queue/execution/mpi/smp/max_submissions at job level; none of these keys is renamed, dropped or relaxed.",
        ],
        "validation_weakened": False,
        "note_on_walltime_hours": "00:30:00 == 0.5 hours exactly; the validator compares resources.walltime to the PBS string and job.walltime_hours to the float 0.5.",
    }

    jobs_requirements = {
        "cardinality": "len(batch['jobs']) == 1 (exactly one job)",
        "job_0": {
            "id": JOB,
            "job_kind": "DATACHECK",
            "input": HOLD_DECK_NAME,
            "user_subroutine": UEL_NAME,
            "pbs": PBS_NAME,
            "cpus": 1,
            "memory_gb": 16,
            "walltime_hours": 0.5,
            "execution": "single-rank serial",
            "queue": "entry_imfdfkmq",
            "mpi": False,
            "smp": False,
            "max_submissions": 1,
            "purpose": JOB_PURPOSE,
            "depends_on": [],
            "command": GUARDED_COMMAND_TEMPLATE.replace("<REMOTE_RUN_DIR>", "<remote_run_dir>"),
            "command_sha256": "sha256(canonical(command)).hexdigest() lowercase, canonical(command) = ' '.join(command.strip().split()) (mode1_execution_gate.canonical L192-193; digest L188-189)",
        },
        "validator_rules": [
            "job['id'] == STAGE_JOB[1] == 'c3_c07q_a1_s1_hold_dc'",
            "job['job_kind'] == 'DATACHECK'",
            "job['cpus'] == 1; job['memory_gb'] == 16; job['walltime_hours'] == 0.5; job['execution'] == 'single-rank serial'; job['queue'] == 'entry_imfdfkmq'; job.get('mpi', False) is False and job.get('smp', False) is False; job['max_submissions'] == 1",
            "not job.get('depends_on')",
            "job.get('purpose') truthy",
            "input name in files and Path(input).name == input and != 'PK_METHOD_C_CASE3_CYCLE7.inp'",
            "files[input].upper() == HOLD_DECK_SHA; files[user_subroutine].upper() == UEL_SHA; pbs name in files",
            "'job_notifications.sh' in files",
            "every files value is 64 hex and no files value uppercases to FROZEN/V3/V1",
            "no contract file name of CONTRACT_FILES appears in files{}",
            "Submit-Mode1Batch.ps1 additionally enforces pbs matching ^submit_(?:M1_)?[A-Za-z0-9_]+\\.pbs$ and job['command'] equal to the exact guarded command for the manifest remote_run_dir",
        ],
        "job_level_notes": [
            "The A6 binding record's historical uppercase id C3_C07_A1_S1_HOLD_DC must NOT be used as job.id; the canonical stage-1 job id is the lowercase c3_c07q_a1_s1_hold_dc.",
            "The PBS file name is Agent 3's choice within the regex; the fixture example submit_M1_C3_C07_A1_S1_HOLD_DC.pbs is a valid choice and is used throughout this handoff.",
        ],
    }

    files_requirements = {
        "rule": "files is a flat map of staged basename -> 64-hex SHA-256 (lowercase by convention in the gate/fixture; the validator uppercases before comparison). It must contain at least the hold-only deck, the V4 .for source, the offline PBS script and job_notifications.sh. Controller-written contract files must NOT be listed.",
        "required_entries": {
            HOLD_DECK_NAME: HOLD.lower(),
            UEL_NAME: UEL.lower(),
            PBS_NAME: "<lowercase sha256 of the exact offline-generated PBS script owned by Agent 3>",
            NOTIFY_NAME: "<lowercase sha256 of the existing pinned job_notifications.sh helper, staged unchanged>",
        },
        "fixed_lowercase_hashes": {
            HOLD_DECK_NAME: HOLD.lower(),
            UEL_NAME: UEL.lower(),
        },
        "prohibited_entries": {
            "controller_written_contract_files": CONTRACT_FILES,
            "any_file_with_hash_in": [FROZEN, V3SHA, V1SHA],
            "original_source_model_deck_as_input": SOURCE_DECK_NAME,
        },
        "job_bindings": {
            "input": HOLD_DECK_NAME,
            "user_subroutine": UEL_NAME,
            "pbs": PBS_NAME,
        },
        "v2_status": "V2 pbs_script_status = NOT_WRITTEN__NOT_STAGED; A6 supplies the requirement and the two fixed file identities; the PBS script bytes, its hash and the notification-helper hash are produced by Agent 3's offline integration package.",
    }

    pbs_requirements = {
        "owner": "AGENT_03 (controller-facing package); A6 states the scientific requirement only",
        "status_in_scientific_manifest_v2": v2["pbs_script_status"],
        "required_pbs_directives": [
            "#PBS -q entry_imfdfkmq",
            "#PBS -l select=1:ncpus=1:mem=16gb",
            "#PBS -l walltime=00:30:00",
            "#PBS -r n",
        ],
        "directive_source": "Agent 3 fixture fixtures/W09_STAGE1_CONTROLLER_INPUT_V2.json preflight_expectations.pbs_expectations (sha256 %s)" % FIXT_W09_SHA,
        "required_abaqus_invocation": ABAQUS_INVOCATION_REQUIRED,
        "required_tokens": [
            "abaqus",
            "job=c3_c07q_a1_s1_hold_dc",
            "input=PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp",
            "user=f42_mixed_uel_restart_aware_rc03_v4.for",
            "cpus=1",
            "memory='16 gb'",
            "datacheck",
            "interactive",
        ],
        "required_semantics": [
            "The Abaqus command executed by the PBS script MUST contain the datacheck argument (ORCH56-INT-06).",
            "The input MUST be the pinned hold-only deck PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp (hash 64450983...).",
            "The user subroutine MUST be the pinned RC03 V4 experimental source f42_mixed_uel_restart_aware_rc03_v4.for (hash 92D1A3EC...).",
            "cpus=1 and memory='16 gb' MUST appear; no parallel/MPI/SMP argument may appear.",
            "There MUST be exactly one abaqus invocation line in the PBS script and no second job inside the script.",
        ],
        "forbidden_tokens_and_forms": [
            "oldjob=",
            "restart",
            "multiple",
            "double=",
            "parallel",
            "mp_mode",
            "domains=",
            "standard_parallel",
            "memory='32 gb' or any memory larger than 16 gb",
            "cpus other than 1",
            "any 'abaqus' line lacking the 'datacheck' token (would start a mechanical analysis)",
            "any qsub/qdel/qmove invoked from inside the PBS script",
        ],
        "why_the_v2_launch_form_must_not_be_used_literally": "V2 launch_form_proposal_only omits the datacheck argument (the superseded V4_ALT_A1 and V3_ALT_A1 stage-1 manifests carried it: '... cpus=1 memory=\\'16 gb\\' datacheck interactive'); executing V2's string literally could start a mechanical solve. The corrected stage-1 form is required_abaqus_invocation above.",
        "proof_requirement": "ORCH56-INT-06 asks Agent 3 to prove that neither a solve nor a restart can be substituted by changing an unvalidated argument; A6 confirms the above token/forbidden-token set is the scientific content of that proof.",
    }

    guarded = {
        "owner": "AGENT_03",
        "command_template": GUARDED_COMMAND_TEMPLATE,
        "remote_run_dir_regex": REMOTE_RUN_DIR_REGEX,
        "remote_run_dir_note": "must not contain '..'; the fixture example form is /scratchtemp/pr21vyci/runs/mode1_<safe>; the value is Agent 3's choice inside the regex",
        "command_sha256_definition": "sha256(' '.join(command.strip().split()).encode('utf-8')).hexdigest() lowercase (mode1_execution_gate.py canonical() L192-193, digest() L188-189; Submit-Mode1Batch.ps1 L12-14 recomputes the expected command from the manifest remote_run_dir and job pbs and rejects any deviation)",
        "enforcement": [
            "mode1_execution_gate.py L720-721: require(job['command'] == expected and digest(canonical(expected).encode()) == job['command_sha256'])",
            "Submit-Mode1Batch.ps1 L11-14: remote path regex, pbs regex, exact guarded adapter command",
            "ledger receipts record command_sha256 and refuse a receipt command mismatch (mode1_execution_gate.py L1088)",
        ],
        "scientific_requirement": "The guarded remote command may only submit the single stage-1 DATACHECK PBS script: qsub -q entry_imfdfkmq <remote_run_dir>/%s" % PBS_NAME,
    }

    preflight_binding = {
        "owner": "AGENT_03",
        "fixture_reference": "fixtures/W09_STAGE1_CONTROLLER_INPUT_V2.json rc03v4_stage1_binding (sha256 %s)" % FIXT_W09_SHA,
        "expected_block": {
            "adapter": ADAPTER,
            "campaign": CAMPAIGN,
            "operation": EXEC_OPERATION,
            "stage": 1,
            "job": JOB,
            "uel_sha256": UEL,
            "uel_content_anchor_sha256": ANCHOR,
            "launched_deck_sha256": HOLD,
            "source_model_deck_sha256": SOURCE,
            "canonical_mesh_inventory_sha256": MESH,
            "nphys": NPHYS,
            "schema": SCHEMA,
            "marker_bytes": MARKER_BYTES,
            "reservation_status": "NOT_YET_RESERVED",
        },
        "rules": [
            "preflight datacheck status for the job must be RC03V4_STAGE1_READY",
            "dc['input_sha256'] == files[job['input']]",
            "dc['rc03v4_stage1_binding'] == proof['rc03v4_stage1_binding'] == the exact expected block",
        ],
    }

    discrepancies = [
        {
            "id": "D-01", "orch56_gap": "ORCH56-INT-01", "severity": "BLOCKING_DEPLOYMENT_AND_EXECUTION",
            "scientific_manifest_v2": "no adapter, technical_stage or stage1_qualification_contract field exists in A6_S1V2_STAGE1_MANIFEST_V2.json",
            "controller_required": "adapter=%s, technical_stage=%s, stage1_qualification_contract=%s" % (ADAPTER, TECH_STAGE, CONTRACT_ID),
            "resolution_in_controller_facing_manifest": "ADD three flat fields with these exact values. No change to the scientific manifest or source.",
            "scientific_manifest_change_required": False,
        },
        {
            "id": "D-02", "orch56_gap": "ORCH56-INT-02", "severity": "BLOCKING_DEPLOYMENT_AND_EXECUTION",
            "scientific_manifest_v2": "top-level operation_id = C3_C07_HOLD_GATE_QUALIFICATION_V1 (the campaign id); prepared_by_operation = A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V2",
            "controller_required": "campaign_id=%s; operation_id=%s; prepared_by_operation=%s" % (CAMPAIGN, EXEC_OPERATION, OPERATION_ID),
            "resolution_in_controller_facing_manifest": "Keep the three identities in three distinct fields with the exact required values. The V2 top-level operation_id value is the campaign and must not be copied into operation_id; the execution operation is stored in V2 only inside sensor-free descriptor templates (never parsed by the resolver).",
            "scientific_manifest_change_required": False,
        },
        {
            "id": "D-03", "orch56_gap": "ORCH56-INT-02", "severity": "BLOCKING_DEPLOYMENT_AND_EXECUTION",
            "scientific_manifest_v2": "prepared_by_operation = ..._CLOSURE_V2",
            "controller_required": "prepared_by_operation = ..._CLOSURE_V3",
            "resolution_in_controller_facing_manifest": "Set the controller-facing prepared_by_operation to the V3 operation; the V2 record is immutable and keeps ..._CLOSURE_V2 as its own preparation provenance.",
            "scientific_manifest_change_required": False,
        },
        {
            "id": "D-04", "orch56_gap": "ORCH56-INT-03", "severity": "BLOCKING_DEPLOYMENT_AND_EXECUTION",
            "scientific_manifest_v2": "launched deck stored at input_identity.launched_input_deck.sha256 = %s" % HOLD,
            "controller_required": "flat launched_deck_sha256, or alias input_identity.hold_only_deck.sha256 (absent in V2)",
            "resolution_in_controller_facing_manifest": "ADD flat launched_deck_sha256; optionally mirror input_identity.hold_only_deck = {'sha256': same}. Preserve the V2 nested provenance.",
            "scientific_manifest_change_required": False,
        },
        {
            "id": "D-05", "orch56_gap": "ORCH56-INT-03", "severity": "BLOCKING_DEPLOYMENT_AND_EXECUTION",
            "scientific_manifest_v2": "source deck stored at input_identity.source_model_deck.sha256 = %s; c07_receiver_mesh.deck_sha256 was deliberately removed" % SOURCE,
            "controller_required": "flat source_model_deck_sha256, or alias c07_receiver_mesh.deck_sha256",
            "resolution_in_controller_facing_manifest": "ADD flat source_model_deck_sha256. Do NOT reintroduce c07_receiver_mesh.deck_sha256 (ambiguous historical field). Keep lineage-only role.",
            "scientific_manifest_change_required": False,
        },
        {
            "id": "D-06", "orch56_gap": "ORCH56-INT-04", "severity": "BLOCKING_DEPLOYMENT_AND_EXECUTION",
            "scientific_manifest_v2": "execution_mode_contract.required_files_four = %r" % (contract_files_v2,),
            "controller_required": "execution_mode_contract.required_files == %r (ordered)" % (CONTRACT_FILES,),
            "resolution_in_controller_facing_manifest": "POPULATE execution_mode_contract.required_files with the exact ordered list; equality with V2 required_files_four verified: %s" % (contract_files_v2 == CONTRACT_FILES),
            "scientific_manifest_change_required": False,
        },
        {
            "id": "D-07", "orch56_gap": "ORCH56-INT-05", "severity": "BLOCKING_DEPLOYMENT_AND_EXECUTION",
            "scientific_manifest_v2": "no top-level scientific_scope, nphys, schema, marker_bytes (integer), max_submissions, automatic_retry, external_predecessor_required, acceptance; nphys/schema exist only nested",
            "controller_required": "scientific_scope=MODE1, nphys=16335, schema=A6CBSTATE_v2, marker_bytes=4 (int), max_submissions=1, automatic_retry=false, external_predecessor_required=false",
            "resolution_in_controller_facing_manifest": "ADD all seven flat fields plus the documented acceptance string; copy stage/stage_kind/job_name/stage_job_name, resources and acceptance_criteria from V2.",
            "scientific_manifest_change_required": False,
        },
        {
            "id": "D-08", "orch56_gap": "ORCH56-INT-05 additional_requirement", "severity": "BLOCKING_DEPLOYMENT_AND_EXECUTION",
            "scientific_manifest_v2": "resources uses ncpus/cpus_abaqus_arg/memory_gb_max/walltime (validator form); no cpus/memory_gb/walltime_hours alias",
            "controller_required": "validator enforces ncpus and memory_gb_max; fixture documentation uses cpus and memory_gb",
            "resolution_in_controller_facing_manifest": "Keep the V2 resources verbatim (all validator keys exact) and add the documented alias keys with identical values plus explicit smp=false; see resource_alias_reconciliation.",
            "scientific_manifest_change_required": False,
        },
        {
            "id": "D-09", "orch56_gap": "ORCH56-INT-06", "severity": "BLOCKING_EXECUTION",
            "scientific_manifest_v2": "launch_form_proposal_only = %r (no datacheck argument)" % v2["launch_form_proposal_only"],
            "controller_required": "offline PBS script whose Abaqus invocation includes datacheck; %s" % ABAQUS_INVOCATION_REQUIRED,
            "resolution_in_controller_facing_manifest": "Agent 3 generates the PBS script; A6 records the corrected invocation and accumulated forbidden tokens above. The V2 launch_form string must never be executed literally.",
            "scientific_manifest_change_required": False,
        },
        {
            "id": "D-10", "orch56_gap": "ORCH56-INT-05 (job identity)", "severity": "BLOCKING_DEPLOYMENT_AND_EXECUTION",
            "scientific_manifest_v2": "A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json required_batch_fields.jobs[0].id = C3_C07_A1_S1_HOLD_DC (historical uppercase alias), while constants.job_name = c3_c07q_a1_s1_hold_dc",
            "controller_required": "job.id == stage_job_name == descriptor job= == auth job= == c3_c07q_a1_s1_hold_dc",
            "resolution_in_controller_facing_manifest": "Use the lowercase canonical c3_c07q_a1_s1_hold_dc everywhere; treat C3_C07_A1_S1_HOLD_DC as deprecated.",
            "scientific_manifest_change_required": False,
        },
        {
            "id": "D-11", "orch56_gap": "ORCH56-INT-01 (adapter naming)", "severity": "BLOCKING_DEPLOYMENT_AND_EXECUTION",
            "scientific_manifest_v2": "A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json proposed_adapter_id = mode1-case3-rc03v4-hold-datacheck-v1",
            "controller_required": "adapter = mode1-rc03v4-stage1-qualification-v1",
            "resolution_in_controller_facing_manifest": "Withdraw A6's proposed name; adopt Agent 3's existing adapter identity. No second alias adapter, no duplicate execution lane.",
            "scientific_manifest_change_required": False,
        },
        {
            "id": "D-12", "orch56_gap": "ORCH56-INT-05 (staged-file digests)", "severity": "BLOCKING_DEPLOYMENT_AND_EXECUTION",
            "scientific_manifest_v2": "pbs_script_status = NOT_WRITTEN__NOT_STAGED; no PBS script hash and no job_notifications.sh hash exist in the A6 package (A6 binding record has the placeholder '<existing pinned notification helper, unchanged>')",
            "controller_required": "files{} must hash-bind the offline PBS script and job_notifications.sh",
            "resolution_in_controller_facing_manifest": "Agent 3's package supplies the PBS script, its lowercase sha256 and the staged job_notifications.sh sha256; A6 fixes the two file identities 64450983... and 92D1A3EC... and forbids contract files in files{}.",
            "scientific_manifest_change_required": False,
        },
        {
            "id": "D-13", "orch56_gap": "ORCH56-INT-05 (majority of job fields)", "severity": "BLOCKING_DEPLOYMENT_AND_EXECUTION",
            "scientific_manifest_v2": "no jobs[] block, no files{} map, no remote_run_dir, no command/command_sha256 (the manifest is a scientific qualification record)",
            "controller_required": "one exact DATACHECK job with all job-level fields, files{}, remote_run_dir, guarded command and command_sha256 (see jobs_block_requirements, files_requirements, pbs_script_requirements, guarded_command_binding)",
            "resolution_in_controller_facing_manifest": "Agent 3 assembles the complete controller-facing launch manifest from the immutable scientific package; A6 supplies every scientific value and predicate in this record.",
            "scientific_manifest_change_required": False,
        },
    ]

    must_not_change = [
        {"field": "experimental_identity.sha256", "value": UEL, "why": "RC03 V4 experimental identity - single identity for all four stages; byte-preserved"},
        {"field": "experimental_identity.uel_anchor_sha256", "value": ANCHOR, "why": "content anchor recomputed from the V4 bytes with the 64-hex literal zeroed"},
        {"field": "input_identity.launched_input_deck.sha256", "value": HOLD, "why": "the launched hold-only deck is the only bound input; never replaced by the source deck"},
        {"field": "input_identity.source_model_deck.sha256", "value": SOURCE, "why": "lineage only; must never become the launched input or the descriptor deck_sha256"},
        {"field": "c07_receiver_mesh.canonical_inventory_sha256", "value": MESH, "why": "canonical receiver mesh inventory recomputed from the launched deck bytes (1,030,612 B)"},
        {"field": "c07_receiver_mesh.canonical_inventory_bytes", "value": 1030612, "why": "inventory size"},
        {"field": "c07_receiver_mesh.physical_element_count", "value": NPHYS, "why": "nphys = NREC = RL_MAXIDX = 16335"},
        {"field": "job_name", "value": JOB, "why": "stage-1 job identity"},
        {"field": "stage / stage_kind", "value": "1 / HOLD_DATACHECK", "why": "single admitted stage"},
        {"field": "stage_kind semantics / descriptor mode", "value": "FRESH, pred=NONE, pred_dir=NONE, pred_reservation=NONE, hold_step=0, hold_inc=0, snapshot_sha256=NONE, receipt_sha256=NONE", "why": "stage 1 has no predecessor"},
        {"field": "execution_mode_contract.required_files_four", "value": CONTRACT_FILES, "why": "four controller-written contract files; no fifth contract file exists"},
        {"field": "execution_mode_contract.descriptor_content_fresh", "value": "22 lines as recorded in V2 (with ${MARKER_BYTES}, ${ATTEMPT_ID}, ${AUTH_SHA256} the only runtime tokens)", "why": "the UEL parses the descriptor positionally; the descriptor file is controller-written"},
        {"field": "resources.ncpus / cpus_abaqus_arg / memory_gb_max / walltime / nodes / queue / mpi", "value": "1 / 1 / 16 / 00:30:00 / 1 / entry_imfdfkmq / false", "why": "exact stage-1 resource envelope (plus job-level cpus/memory_gb/walltime_hours/queue/execution/mpi/smp/max_submissions)"},
        {"field": "zero_retries", "value": "automatic_retries 0, manual_retries 0, resubmission_under_same_authorization false, on_failure STOP_PACKAGE_NO_RETRY", "why": "once-only accounting; a failure terminates the package"},
        {"field": "acceptance_criteria", "value": "AC1-1 .. AC1-5 as recorded", "why": "no threshold, window, tolerance or bound may be relaxed"},
        {"field": "acceptance contract reference", "value": AC_CONTRACT_SHA, "why": "governing evaluation definition"},
        {"field": "numerical thresholds", "value": "force window [0.4345087322112503, 0.4802464932203293] (donor 0.4573776125907898); damage no-healing tolerance 1e-7; 0<=d<=1; H>=0; Agent 1 energy definition", "why": "registered values preserved unchanged (see ORCH56-NUM-01 record); do not substitute the historical C06 RF2"},
        {"field": "authorization flags", "value": "all false / 0 as recorded in V2 authorization", "why": "this package authorises nothing executable"},
    ]

    return {
        **common_header("A6_S1I3_BINDING_MAP_SCIENTIFIC_TO_CONTROLLER_V1"),
        "role": "SCIENTIFIC_PACKAGE_OWNER__BINDING_MAP_AND_ACCEPTANCE_VALUES_ONLY__NO_CONTROLLER_IMPLEMENTATION",
        "ownership": {
            "agent_3_owns": "the controller-facing launch manifest and the complete controller-facing package under results/validation/case3_orchestration/agent3_stage1_integration_v3/, the isolated adapter/trust-root implementation, the offline PBS script, the staged-file hash inventory and the end-to-end offline qualification",
            "agent_6_provides": "the exact scientific values, the V2 source paths, the acceptance criteria and the datacheck observability contract recorded here",
            "no_agent3_file_modified": True,
            "no_agent3_integration_directory_created_by_a6": True,
        },
        "immutable_scientific_package": {
            "package_id": "A6_STAGE1_CLOSURE_V2",
            "package_hash_sha256": PKG_MANIFEST_SHA,
            "package_hash_record": "A6_STAGE1_CLOSURE_V2/A6_S1V2_PACKAGE_HASH_V1.txt",
            "scientific_manifest_v2": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_STAGE1_MANIFEST_V2.json", "sha256": MANIFEST_V2_SHA, "bytes": 19036},
            "package_manifest": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_ARTIFACT_MANIFEST_V1.json", "sha256": PKG_MANIFEST_SHA, "bytes": 8432},
            "stage_acceptance_contract_v2": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json", "sha256": AC_CONTRACT_SHA},
            "controller_binding_fields_for_agent3_v1": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json", "sha256": BINDING_V2_SHA},
            "a6_records": A6_FILES,
            "identities": {
                "experimental_uel_sha256": UEL,
                "experimental_uel_content_anchor_sha256": ANCHOR,
                "launched_hold_only_deck_sha256": HOLD,
                "source_model_c07_deck_sha256": SOURCE,
                "canonical_mesh_inventory_sha256": MESH,
                "frozen_production_uel_sha256_unchanged": FROZEN,
                "accepted_v3_superseded_sha256_unchanged": V3SHA,
                "rejected_v1_sha256_unchanged": V1SHA,
                "historical_v4_stage1_manifest_v1_sha256_unchanged": HIST_V4_MANIFEST_SHA,
                "historical_v4_manifest_index_sha256_unchanged": HIST_V4_INDEX_SHA,
                "hpc_execution_gate_production_sha256_unchanged": HPC_GATE,
                "hpc_entrypoint_production_sha256_unchanged": HPC_ENTRY,
            },
        },
        "controller_interface_reference": {
            "candidate_controller_root": "results/validation/case3_orchestration/agent3_stage1_controller_v2",
            "candidate_files": AGENT3_FILES,
            "validator_module": "results/validation/case3_orchestration/agent3_stage1_controller_v2/deployable/rc03v4_stage1_trust_root.py",
            "validator_functions": ["resolve_stage1_binding_fields (L515-543)", "validate_stage1_manifest (L546-683)", "stage1_preflight_binding_expected (L686-702)", "require_stage1_preflight_proof (L705-715)"],
            "fixture_expected_bindings": {"path": "results/validation/case3_orchestration/agent3_stage1_controller_v2/fixtures/STAGE1_MANIFEST_EXPECTED_BINDINGS_V2.json", "sha256": FIXT_BINDINGS_SHA},
            "fixture_w09_input": {"path": "results/validation/case3_orchestration/agent3_stage1_controller_v2/fixtures/W09_STAGE1_CONTROLLER_INPUT_V2.json", "sha256": FIXT_W09_SHA},
            "review_record": {"path": "project_coordination/bridge_thesis_review/HND-C22R-ORCH56-20261215-001.validated-inner.json", "sha256": ORCH56_INNER_SHA},
            "installed_production_controller_files_unchanged": {
                "scripts/hpc/mode1_execution_gate.py": HPC_GATE,
                "scripts/hpc/Invoke-Mode1Execution.ps1": HPC_ENTRY,
            },
            "note": "The candidate validator implementation, not the fixture prose, is the executable interface contract (ORCH56-INT-05).",
        },
        "canonical_controller_facing_values": {
            "note": "These are the values Agent 3 assembles into the controller-facing launch manifest. This block is NOT a manifest and A6 does not author the manifest.",
            "adapter": ADAPTER,
            "technical_stage": TECH_STAGE,
            "stage1_qualification_contract": CONTRACT_ID,
            "scientific_scope": "MODE1",
            "campaign_id": CAMPAIGN,
            "operation_id": EXEC_OPERATION,
            "prepared_by_operation": OPERATION_ID,
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "stage_job_name": JOB,
            "uel_sha256": UEL,
            "uel_content_anchor_sha256": ANCHOR,
            "launched_deck_sha256": HOLD,
            "source_model_deck_sha256": SOURCE,
            "canonical_mesh_inventory_sha256": MESH,
            "nphys": NPHYS,
            "schema": SCHEMA,
            "marker_bytes": MARKER_BYTES,
            "max_submissions": 1,
            "automatic_retry": False,
            "external_predecessor_required": False,
            "acceptance": "A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json sha256 " + AC_CONTRACT_SHA,
            "acceptance_criteria": v2["acceptance_criteria"],
            "execution_mode_contract": {
                "required_files": CONTRACT_FILES,
            },
            "resources": {
                "ncpus": 1,
                "cpus_abaqus_arg": 1,
                "memory_gb_max": 16,
                "walltime": "00:30:00",
                "nodes": 1,
                "queue": "entry_imfdfkmq",
                "mpi": False,
                "smp": False,
                "execution": "single-rank serial",
                "cpus": 1,
                "memory_gb": 16,
                "walltime_hours": 0.5,
                "max_submissions": 1,
                "automatic_retry": False,
            },
            "files_fixed_entries": {
                HOLD_DECK_NAME: HOLD.lower(),
                UEL_NAME: UEL.lower(),
            },
            "files_agent3_entries": [PBS_NAME, NOTIFY_NAME],
            "jobs": [jobs_requirements["job_0"]],
        },
        "binding_map": binding_map,
        "required_files_inventory_check": {
            "v2_source_path": "execution_mode_contract.required_files_four",
            "v2_value": contract_files_v2,
            "controller_required_path": "execution_mode_contract.required_files",
            "controller_required_value": CONTRACT_FILES,
            "ordered_lists_equal": contract_files_v2 == CONTRACT_FILES,
            "controller_normalization": "validate_stage1_manifest L613-617: len == 4; [str(entry).split()[0] for entry in required_files if str(entry).strip()] == CONTRACT_FILES",
            "disposition": "the scientific inventory already equals the controller-required ordered list; only the key name differs (required_files_four vs required_files). Populate required_files in the controller-facing manifest; leave V2 immutable.",
        },
        "resource_alias_reconciliation": reconcile,
        "jobs_block_requirements": jobs_requirements,
        "files_block_requirements": files_requirements,
        "pbs_script_requirements": pbs_requirements,
        "guarded_command_binding": guarded,
        "preflight_binding_expectations": preflight_binding,
        "predecessor_and_retry_flags": {
            "predecessor": None,
            "predecessor_receipt": None,
            "predecessor_reservation": None,
            "descriptor_fresh_defaults": {"mode": "FRESH", "pred": "NONE", "pred_dir": "NONE", "pred_reservation": "NONE", "hold_step": 0, "hold_inc": 0, "snapshot_sha256": "NONE", "receipt_sha256": "NONE"},
            "batch_depends_on": [],
            "job_depends_on": [],
            "automatic_retry": False,
            "max_submissions": 1,
            "forbidden_predecessor_keys": ["predecessor_required", "predecessor_identity", "predecessor_receipt_sha256", "external_predecessor_pbs_job_id", "external_predecessor_reservation", "standalone_solve_contract", "standalone_solve_contract_key"],
        },
        "discrepancies_scientific_v2_vs_controller_required": discrepancies,
        "fields_that_must_not_change": must_not_change,
        "not_written_by_a6": [
            "the controller-facing launch manifest (Agent 3)",
            "the offline PBS script and its hash (Agent 3)",
            "the staged-file inventory hashes for the PBS script and job_notifications.sh (Agent 3)",
            "any file under results/validation/case3_orchestration/agent3_stage1_integration_v3/ (Agent 3)",
            "any file under scripts/hpc (untouched; production deployment is withheld)",
            "any scientific manifest V2 field (immutable) or any historical manifest",
        ],
        "verdict": "MAPPING_COMPLETE__ALL_SCIENTIFIC_VALUES_RESOLVED_TO_EXACT_CONTROLLER_FIELDS__CONTROLLER_FACING_MANIFEST_OWNED_BY_AGENT_3__NO_SCIENTIFIC_MANIFEST_CHANGE",
    }


def build_deliverable_2(v2):
    checklist = [
        {
            "id": "ORCH56-INT-01", "a6_confirmation": "CONFIRMED",
            "orch56_finding": "The Agent 6 manifest does not declare the controller's required adapter, technical_stage and stage1_qualification_contract fields.",
            "scientific_side_fact": "A6_S1V2_STAGE1_MANIFEST_V2.json (sha256 %s) contains no adapter, technical_stage or stage1_qualification_contract key (asserted by the build). It declares stage=1 and stage_kind=HOLD_DATACHECK." % MANIFEST_V2_SHA,
            "values_a6_supplies": {"adapter": ADAPTER, "technical_stage": TECH_STAGE, "stage1_qualification_contract": CONTRACT_ID},
            "agent6_does_not_do": "does not create a second adapter alias, a second execution lane or any controller implementation; does not edit V2.",
            "one_residual_note": "A6's earlier proposal mode1-case3-rc03v4-hold-datacheck-v1 (A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json stage_1_manifest_for_the_gate.proposed_adapter_id) is withdrawn; Agent 3's mode1-rc03v4-stage1-qualification-v1 is the single adapter identity.",
            "status": "A6_SIDE_COMPLETE__AGENT_3_ADOPTS_VALUES_IN_CONTROLLER_FACING_MANIFEST",
        },
        {
            "id": "ORCH56-INT-02", "a6_confirmation": "CONFIRMED",
            "orch56_finding": "The Agent 6 top-level operation_id contains the campaign identifier; prepared_by_operation contains the integration-closure operation; the controller resolver does not extract the operation from descriptor_content_fresh.",
            "scientific_side_fact": "V2 top-level operation_id = %s (campaign); V2 prepared_by_operation = %s. The V4 execution operation appears in V2 only as descriptor text: execution_mode_contract.descriptor_content_fresh[7] = '%s', descriptor_content_restart[7], and in the descriptor/auth line templates (never parsed by resolve_stage1_binding_fields)." % (v2["operation_id"], v2["prepared_by_operation"], v2["execution_mode_contract"]["descriptor_content_fresh"][7]),
            "values_a6_supplies": {"campaign_id": CAMPAIGN, "operation_id": EXEC_OPERATION, "prepared_by_operation": OPERATION_ID},
            "agent6_does_not_do": "does not edit the V2 manifest; does not collapse the three identities into one field.",
            "status": "A6_SIDE_COMPLETE__THREE_DISTINCT_FIELDS_SUPPLIED",
        },
        {
            "id": "ORCH56-INT-03", "a6_confirmation": "CONFIRMED",
            "orch56_finding": "The controller resolves source_model_deck_sha256 from a flat field or the historical c07_receiver_mesh.deck_sha256 alias; Agent 6 removed that field and stores lineage under input_identity.source_model_deck.sha256. The controller expects launched_deck_sha256 or input_identity.hold_only_deck.sha256, whereas Agent 6 uses input_identity.launched_input_deck.sha256.",
            "scientific_side_fact": "Exact V2 paths: input_identity.launched_input_deck.sha256 = %s; input_identity.source_model_deck.sha256 = %s; input_identity.hold_only_deck absent; c07_receiver_mesh.deck_sha256 absent (deliberately removed in V2, see V2 diff_vs_the_superseded_v1_manifest.removed)." % (HOLD, SOURCE),
            "values_a6_supplies": {"uel_sha256": UEL, "uel_content_anchor_sha256": ANCHOR, "launched_deck_sha256": HOLD, "source_model_deck_sha256": SOURCE, "canonical_mesh_inventory_sha256": MESH},
            "agent6_does_not_do": "does not reintroduce the ambiguous historical deck field; does not modify the nested V2 provenance records (they remain the scientific lineage record).",
            "status": "A6_SIDE_COMPLETE__FLAT_FIELDS_SUPPLIED__NESTED_PROVENANCE_PRESERVED",
        },
        {
            "id": "ORCH56-INT-04", "a6_confirmation": "CONFIRMED",
            "orch56_finding": "The scientific manifest uses execution_mode_contract.required_files_four, while validate_stage1_manifest reads execution_mode_contract.required_files.",
            "scientific_side_fact": "V2 execution_mode_contract.required_files_four = %r (ordered). V2 has no execution_mode_contract.required_files key (asserted)." % (v2["execution_mode_contract"]["required_files_four"],),
            "values_a6_supplies": {"execution_mode_contract.required_files": CONTRACT_FILES},
            "equality_verified": v2["execution_mode_contract"]["required_files_four"] == CONTRACT_FILES,
            "agent6_does_not_do": "does not edit V2 and does not add a fifth contract file or reorder the list.",
            "status": "A6_SIDE_COMPLETE__POPULATE_REQUIRED_FILES_KEY_WITH_EXACT_ORDERED_LIST",
        },
        {
            "id": "ORCH56-INT-05", "a6_confirmation": "CONFIRMED",
            "orch56_finding": "The Agent 6 manifest remains a scientific qualification record rather than a complete controller batch manifest; nphys, schema, marker_bytes, max_submissions, automatic_retry, scientific_scope, batch_name, remote_run_dir, staged-file digests and jobs are not fully instantiated. The validator checks resources.ncpus and resources.memory_gb_max while the fixture documentation also describes cpus and memory_gb.",
            "scientific_side_fact": "V2 is a scientific qualification record: no top-level scientific_scope, nphys, schema, marker_bytes (integer), max_submissions, automatic_retry, external_predecessor_required, acceptance, jobs, files, batch_name, remote_run_dir or command. Nested values: nphys -> c07_receiver_mesh.physical_element_count = %d; schema -> descriptor_content_fresh[17] = '%s'; marker_bytes -> descriptor_content_fresh[18] = '%s' (placeholder) with runtime_tokens['${MARKER_BYTES}'] = 'integer 4 or 8 ... (proposed 4)'; resources -> V2 resources object (ncpus 1, cpus_abaqus_arg 1, memory_gb_max 16, walltime 00:30:00, mpi false, nodes 1, queue entry_imfdfkmq)." % (NPHYS, v2["execution_mode_contract"]["descriptor_content_fresh"][17], v2["execution_mode_contract"]["descriptor_content_fresh"][18]),
            "values_a6_supplies": {
                "scientific_scope": "MODE1", "stage": 1, "stage_kind": "HOLD_DATACHECK", "stage_job_name": JOB,
                "nphys": NPHYS, "schema": SCHEMA, "marker_bytes": MARKER_BYTES, "max_submissions": 1,
                "automatic_retry": False, "external_predecessor_required": False,
                "resources_validator_keys": {"ncpus": 1, "cpus_abaqus_arg": 1, "memory_gb_max": 16, "walltime": "00:30:00", "mpi": False, "smp": False},
                "resources_documented_aliases": {"cpus": 1, "memory_gb": 16, "walltime_hours": 0.5, "max_submissions": 1, "automatic_retry": False},
                "job": "one DATACHECK job c3_c07q_a1_s1_hold_dc with input %s (64450983...), user_subroutine %s (92D1A3EC...), pbs %s, cpus 1, memory_gb 16, walltime_hours 0.5, execution single-rank serial, queue entry_imfdfkmq, mpi false, smp false, max_submissions 1, depends_on [], purpose nonempty, guarded command and command_sha256" % (HOLD_DECK_NAME, UEL_NAME, PBS_NAME),
                "files": "hold-only deck 64450983... and V4 source 92d1a3ec... fixed by A6; PBS script and job_notifications.sh hashed by Agent 3; contract files forbidden in files{}",
                "notification_helper": NOTIFY_NAME + " must be staged and hash-bound (validator L665-666)",
                "offline_pbs_script": {"owner": "AGENT_03", "required_invocation": ABAQUS_INVOCATION_REQUIRED, "pbs_directives": ["#PBS -q entry_imfdfkmq", "#PBS -l select=1:ncpus=1:mem=16gb", "#PBS -l walltime=00:30:00", "#PBS -r n"]},
                "guarded_command": GUARDED_COMMAND_TEMPLATE + " with command_sha256 = sha256(canonical(command)) lowercase; remote_run_dir must match " + REMOTE_RUN_DIR_REGEX,
                "marker_bytes_provisional": "marker_bytes = 4 is a reviewer-approved provisional hypothesis, not a native measurement; code 66 fail-closed preserved",
            },
            "resource_alias_reconciliation": "Both key sets are carried with identical values; the implementation-enforced keys (ncpus, cpus_abaqus_arg, memory_gb_max, walltime, mpi, smp) remain present and exact; validation is not weakened (see binding map resource_alias_reconciliation).",
            "agent6_does_not_do": "does not write the controller-facing launch manifest, the PBS script, the staged-file digests that require those bytes, or the batch_name/remote_run_dir choices.",
            "status": "A6_SIDE_COMPLETE__VALUES_SUPPLIED__MANIFEST_ASSEMBLY_OWNED_BY_AGENT_3",
        },
        {
            "id": "ORCH56-INT-08", "a6_confirmation": "CONFIRMED (scientific side)",
            "orch56_finding": "The existing binding resolver prefers flat fields over historical nested aliases; without an explicit consistency check duplicated identity fields could disagree while one representation is accepted.",
            "scientific_side_fact": "All duplicated identity representations in the A6 package agree with a single canonical value: experimental_identity.sha256 = input_identity.hold_uel.sha256 = 92D1A3EC...; descriptor_content_fresh[8..11] carry the same uel/anchor/deck/mesh values; c07_receiver_mesh.canonical_inventory_sha256 = A53C80B5...; job_name = c3_c07q_a1_s1_hold_dc. The V2 identity recomputation record (sha256 %s) matched 28/28 expectations and this operation independently re-recomputed the anchor %s, the V4 hash %s and the canonical mesh digest %s (1,030,612 B) from the immutable bytes." % (IDENT_RECOMP_SHA, ANCHOR, UEL, MESH),
            "canonical_value_table_for_the_consistency_check": {
                "uel_sha256": UEL,
                "uel_content_anchor_sha256": ANCHOR,
                "launched_deck_sha256": HOLD,
                "source_model_deck_sha256": SOURCE,
                "canonical_mesh_inventory_sha256": MESH,
                "campaign": CAMPAIGN,
                "operation": EXEC_OPERATION,
                "stage": 1,
                "job": JOB,
                "nphys": NPHYS,
                "schema": SCHEMA,
                "marker_bytes": MARKER_BYTES,
                "required_files": CONTRACT_FILES,
            },
            "a6_position": "Every representation that duplicates an identity must equal this canonical value; a conflicting duplicate must be refused fail-closed (no first-one-wins). A6 will not introduce differing representations; the controller-side consistency check is Agent 3's implementation (ORCH56-INT-08).",
            "agent6_does_not_do": "does not modify the controller resolver or its tests.",
            "status": "A6_SIDE_CONFIRMED__CANONICAL_VALUES_SUPPLIED__IMPLEMENTATION_AND_TESTS_OWNED_BY_AGENT_3",
        },
        {
            "id": "ORCH56-INT-06", "a6_confirmation": "CONFIRMED - supplied A6 scientific content; owner AGENT_03",
            "orch56_finding": "The current launch_form_proposal_only string does not contain the Abaqus datacheck argument; executing it literally could start a mechanical analysis.",
            "scientific_side_fact": "V2 launch_form_proposal_only = %r (no datacheck). The superseded V4_ALT_A1 and V3_ALT_A1 stage-1 manifests carried 'datacheck interactive'." % v2["launch_form_proposal_only"],
            "values_a6_supplies": {"required_abaqus_invocation": ABAQUS_INVOCATION_REQUIRED, "forbidden_tokens": ["oldjob=", "restart", "parallel", "double=", "multiple"], "pbs_directives": ["#PBS -q entry_imfdfkmq", "#PBS -l select=1:ncpus=1:mem=16gb", "#PBS -l walltime=00:30:00", "#PBS -r n"]},
            "agent6_does_not_do": "does not generate the PBS script or its hash; Agent 3 generates the exact offline PBS script and proves the datacheck invocation cannot become a solve or a restart.",
            "status": "A6_INPUT_COMPLETE__PBS_SCRIPT_OWNED_BY_AGENT_3",
        },
        {
            "id": "ORCH56-INT-07", "a6_confirmation": "ACKNOWLEDGED - no A6 side action; owner AGENT_03",
            "orch56_finding": "The hardlink fixture incident demonstrates that the existing test harness can modify an input artifact shared with the source package.",
            "scientific_side_fact": "This operation writes only inside A6_STAGE1_INTEGRATION_V3/ and reads all immutable artifacts; no file linked to the V2 package, the V4 source, the decks or scripts/hpc is written, linked or copied.",
            "agent6_does_not_do": "does not create hardlink fixtures; A6 preservation record hashes every immutable identity before and after.",
            "status": "AGENT_3_OWNED__A6_READ_ONLY_PRESERVATION_VERIFIED",
        },
    ]

    field_adjustments = [
        {"kind": "ADD_FLAT", "fields": ["adapter", "technical_stage", "stage1_qualification_contract"], "values": [ADAPTER, TECH_STAGE, CONTRACT_ID], "why": "ORCH56-INT-01; absent from V2"},
        {"kind": "ADD_FLAT", "fields": ["scientific_scope", "nphys", "schema", "marker_bytes", "max_submissions", "automatic_retry", "external_predecessor_required", "acceptance"], "values": ["MODE1", NPHYS, SCHEMA, MARKER_BYTES, 1, False, False, "non-empty acceptance-contract reference"], "why": "ORCH56-INT-05; absent from V2 or nested only"},
        {"kind": "ADD_FLAT", "fields": ["campaign_id", "operation_id"], "values": [CAMPAIGN, EXEC_OPERATION], "why": "ORCH56-INT-02; V2 top-level operation_id holds the campaign id"},
        {"kind": "SET_FLAT", "fields": ["prepared_by_operation"], "values": [OPERATION_ID], "why": "ORCH56-INT-02; V2 records ..._CLOSURE_V2 as preparation provenance"},
        {"kind": "ADD_FLAT", "fields": ["uel_sha256", "uel_content_anchor_sha256", "launched_deck_sha256", "source_model_deck_sha256", "canonical_mesh_inventory_sha256"], "values": [UEL, ANCHOR, HOLD, SOURCE, MESH], "why": "ORCH56-INT-03; exact flat identities (launched and source decks have no usable V2 alias)"},
        {"kind": "MIRROR_KEY", "fields": ["execution_mode_contract.required_files"], "values": [CONTRACT_FILES], "why": "ORCH56-INT-04; V2 key is required_files_four"},
        {"kind": "COPY_VERBATIM", "fields": ["stage", "stage_kind", "job_name (as stage_job_name alias)", "acceptance_criteria", "resources"], "values": ["from V2"], "why": "already exact; validator accepts the aliases"},
        {"kind": "ADD_ALIASES", "fields": ["resources.cpus", "resources.memory_gb", "resources.walltime_hours", "resources.max_submissions", "resources.automatic_retry", "resources.smp"], "values": [1, 16, 0.5, 1, False, False], "why": "ORCH56-INT-05 additional requirement; additive only, validation not weakened"},
        {"kind": "ADD_BLOCK", "fields": ["jobs[0] (single DATACHECK job)", "files{}", "remote_run_dir", "command", "command_sha256", "batch_name"], "why": "ORCH56-INT-05; complete controller batch manifest required; values per binding map"},
        {"kind": "DO_NOT_COPY_AS_IS", "fields": ["operation_id (V2 value)", "launch_form_proposal_only", "pbs_script_status"], "why": "V2 operation_id is the campaign id; V2 launch form lacks datacheck; V2 pbs_script_status is NOT_WRITTEN__NOT_STAGED"},
        {"kind": "NO_PHYSICAL_OR_SPECTRAL_ADJUSTMENT", "fields": [], "why": "The controller-facing manifest requires no change to any scientific content: no threshold, window, tolerance, deck, mesh, source, UEL, campaign, operation or acceptance criterion is altered. If 'spectral' is read literally: no spectral or field-transfer quantity is involved in stage 1 at all."},
    ]

    return {
        **common_header("A6_S1I3_ORCH56_GAP_CONFIRMATION_CHECKLIST_V1"),
        "scope": "Agent 6 scientific-side confirmation for ORCH56 gaps ORCH56-INT-01 .. INT-05 and INT-08 (plus INT-06/INT-07 A6 inputs).",
        "ownership_statement": {
            "controller_facing_launch_manifest_owner": "AGENT_03",
            "statement": "Agent 3 is the accountable lead for the final executable interface and owns the controller-facing launch manifest and the complete controller-facing package under results/validation/case3_orchestration/agent3_stage1_integration_v3/. Agent 6 supplies the exact scientific bindings and acceptance criteria and does NOT create, edit or pre-empt any Agent 3 file, controller implementation, PBS script or deployment.",
            "files_created_by_a6_in_this_operation": "only inside models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_STAGE1_INTEGRATION_V3/",
        },
        "gaps": checklist,
        "controller_facing_manifest_field_adjustments": field_adjustments,
        "a6_fields_that_must_not_change": [
            "experimental_identity.sha256 = " + UEL,
            "experimental_identity.uel_anchor_sha256 = " + ANCHOR,
            "input_identity.launched_input_deck.sha256 = " + HOLD,
            "input_identity.source_model_deck.sha256 = " + SOURCE,
            "c07_receiver_mesh.canonical_inventory_sha256 = " + MESH + " (1,030,612 bytes)",
            "job_name = " + JOB,
            "stage = 1, stage_kind = HOLD_DATACHECK",
            "execution_mode_contract.required_files_four = the four contract files in order",
            "execution_mode_contract.descriptor_content_fresh (22 lines; only ${MARKER_BYTES}, ${ATTEMPT_ID}, ${AUTH_SHA256} are runtime tokens)",
            "resources.ncpus = 1, resources.cpus_abaqus_arg = 1, resources.memory_gb_max = 16, resources.walltime = 00:30:00, resources.mpi = false, resources.queue = entry_imfdfkmq",
            "marker_bytes = 4 (provisional; no auto-switch to 8)",
            "zero_retries (0 automatic, 0 manual, no resubmission under the same authorization)",
            "acceptance_criteria AC1-1 .. AC1-5 and the numeric thresholds (force window, no-healing 1e-7, bounds, H>=0, energy definition)",
            "all authorization flags false/0 (nothing executable is authorised by the scientific package)",
            "the immutable scientific manifest V2 itself (sha256 %s), the package manifest (sha256 %s) and every historical manifest" % (MANIFEST_V2_SHA, PKG_MANIFEST_SHA),
        ],
        "verdict": "ALL_A6_SIDE_ITEMS_CONFIRMED__CONTROLLER_FACING_MANIFEST_OWNED_BY_AGENT_3__NO_SCIENTIFIC_MANIFEST_CHANGE",
    }


def build_deliverable_3(v2):
    acc = load("A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json")
    crit = {c["id"]: c for c in acc["stage_1_acceptance_criteria"]}
    ac3 = acc["stage_3_acceptance_criterion_clarified"]
    aux = {a["id"]: a for a in acc["stage_1_auxiliary_measurements"]}

    crit_out = {}
    for cid in ["AC1-1", "AC1-2", "AC1-3", "AC1-4", "AC1-5"]:
        c = crit[cid]
        crit_out[cid] = {
            "requirement": c["requirement"],
            "observed_quantity": c["observed_quantity"],
            "expected_condition": c["expected_condition"],
            "evaluation_procedure": c["evaluation_procedure"],
            "required_artifact": c["required_artifact"],
            "fail_closed_result": c["fail_closed_result"],
            "datacheck_observable": c["datacheck_observable"],
            "native_minimum_stage": c.get("native_minimum_stage", 1),
        }

    return {
        **common_header("A6_S1I3_ACCEPTANCE_AND_OBSERVABILITY_HANDOFF_V1"),
        "governing_contract": {
            "path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json",
            "sha256": AC_CONTRACT_SHA,
            "no_criterion_relaxed": acc["no_criterion_relaxed"],
            "fail_closed_disposition": acc["fail_closed_disposition"],
        },
        "stage_1_acceptance_criteria": crit_out,
        "AC1_2_three_valued_semantics": {
            "outcomes": {
                "PASS_OBSERVED": "UEXTERNALDB was invoked AND all four expected A6-MODE lines are present and exact (<attempt id> from the controller attempt record; nphys= 16335; mrk= in {4,8}; resolved descriptor path inside the controller attempt directory). Only then is mode authentication counted as observed.",
                "NOT_OBSERVABLE_UEXTERNALDB_NOT_INVOKED": "No A6-MODE line is present because a datacheck did not call UEXTERNALDB. The receipt records NOT_OBSERVABLE_UEXTERNALDB_NOT_INVOKED and mode authentication is recorded as NOT VERIFIED at stage 1; it becomes mandatory at stage 2. This is NOT a pass of mode authentication.",
                "FAIL": "An A6-MODE line is present but differs from the exact expected text, mrk= is outside {4,8}, the resolved descriptor path lies outside the controller attempt directory, or any A6-FATAL line appears -> STOP_PACKAGE_NO_RETRY.",
            },
            "expected_lines_if_observed": v2["acceptance_criteria"][1],
            "expected_lines_exact": [
                "A6-MODE: authenticated mode= 1 job= c3_c07q_a1_s1_hold_dc pred= NONE nphys= 16335 mrk= 4|8",
                "A6-MODE: uel=%s anchor=%s" % (UEL, ANCHOR),
                "A6-MODE: campaign=%s attempt=<attempt id>" % CAMPAIGN,
                "A6-MODE: resolved descriptor path=<controller attempt directory>/cb_exec_mode_v3.txt",
            ],
            "absence_token_AC1_3": "UEXTERNALDB_NOT_INVOKED_IN_DATACHECK",
            "why_this_is_not_a_relaxation": acc["no_criterion_relaxed"]["why_the_conditional_AC1_2_is_not_a_relaxation"],
            "controller_test_reference": "ORCH56 mandatory integrated test I08: demonstrate PASS_OBSERVED, NOT_OBSERVABLE_UEXTERNALDB_NOT_INVOKED and FAIL without classifying an unobserved callback as authenticated.",
        },
        "AC3_6_clarified": {
            "id": ac3["id"],
            "requirement": ac3["requirement"],
            "observed_quantity": ac3["observed_quantity"],
            "expected_condition": ac3["expected_condition"],
            "required_artifact": ac3["required_artifact"],
            "prohibition": ac3["prohibition"],
            "fail_closed_result": ac3["fail_closed_result"],
            "stage_1_relevance": "AC3-6 is a STAGE-3 criterion (forward restart datacheck). It requires the FOUR contract files + TWO staged files + the TWO stage-2 predecessor artefacts (cb_committed_state_v2.bin, cb_hold_receipt_v2.manifest) = eight digests. It is NOT evaluated at stage 1; stage 1 records six digests (four contract files + two staged files).",
            "fixture_values_never_accepted": ["13F4DF0B4034C3DA1BC1FA92922C6C9D0B9C6778D8BA25B06A50D8CB64939C8E", "400DE279C8DC9228396AC07D9BB070EC939674724FF1E74D5058C221C58F1742"],
        },
        "contract_file_inventory": acc["contract_file_inventory_resolution"],
        "no_stage_1_criterion_depends_on_callback_or_accepted_increment": {
            "statement": acc["what_a_datacheck_can_and_cannot_establish"]["explicit_statement"],
            "genuinely_testable_during_a_datacheck": acc["what_a_datacheck_can_and_cannot_establish"]["genuinely_testable_during_a_datacheck"],
            "requires_a_genuinely_accepted_native_increment": acc["what_a_datacheck_can_and_cannot_establish"]["requires_a_genuinely_accepted_native_increment"],
            "confirmation": "CONFIRMED: no stage-1 criterion (AC1-1 .. AC1-5) depends on a callback, an accepted increment, a snapshot/receipt publication, or any stage-2..4 quantity. AC1-2 is three-valued for exactly this reason.",
        },
        "stage_1_auxiliary_measurements": aux,
        "exact_observable_artifacts_expected_from_native_stage_1_datacheck": {
            "job_artifacts": [
                {"artifact": "job .dat", "used_by": ["AC1-1", "S4 (compile banner)", "AC1-5 (environment strings)"], "expectation": "no '***ERROR' record; no 'A6-FATAL' line; datacheck completion record for Step-1-Hold; user-subroutine compile/link lines with return code 0"},
                {"artifact": "job .msg", "used_by": ["AC1-1", "AC1-2 (unit 7 A6-MODE diagnostics)", "AC1-3 (LOP list)", "AC1-4 (grep 'A6-SNAPSHOT')"], "expectation": "no error; A6-MODE lines exact if UEXTERNALDB invoked; no 'A6-SNAPSHOT: wrote accepted committed state'/'A6-SNAPSHOT: published' line"},
                {"artifact": "job .sta", "used_by": ["AC1-1"], "expectation": "datacheck completed for Step-1-Hold"},
                {"artifact": "job .log", "used_by": ["AC1-2", "AC1-3", "AC1-5"], "expectation": "unit 7 journal copy of the A6-MODE lines and the ordered LOP list; environment/banner strings"},
                {"artifact": "user-subroutine compile/link output", "used_by": ["AC1-1", "S4", "S5"], "expectation": "compile/link of f42_mixed_uel_restart_aware_rc03_v4.for completed return code 0; warnings recorded verbatim; ISHA256_FILE / ISHA256_COMP build (compile failure is a stage-1 STOP)"},
                {"artifact": "controller attempt directory listing with sha256 of every file left in the directory", "used_by": ["AC1-4", "AC1-5"], "expectation": "cb_committed_state_v2.bin, cb_committed_state_v2.bin.tmp, cb_hold_receipt_v2.manifest, cb_hold_receipt_v2.manifest.tmp ABSENT; the four contract files present with sha256(cb_exec_mode_v3.txt) == content of cb_exec_mode_v3.sha256 and sha256(cb_attempt_auth_v1.txt) == content of cb_attempt_auth_v1.sha256"},
                {"artifact": "stage receipt (controller-written)", "used_by": ["AC1-2", "AC1-3", "AC1-4", "AC1-5"], "expectation": "records the three-valued AC1-2 outcome or the token UEXTERNALDB_NOT_INVOKED_IN_DATACHECK; the ordered LOP list or the literal token; the four contract-file digests, the two staged-file digests (staged .for must equal %s, staged .inp must equal %s), the Abaqus release/version/precision and user-subroutine compiler identification" % (UEL, HOLD)},
                {"artifact": "descriptor/authorisation contract files written by the controller into GETOUTDIR before launch", "used_by": ["AC1-5", "AC1-2"], "expectation": "cb_exec_mode_v3.txt (22 lines with only ${MARKER_BYTES}=4, ${ATTEMPT_ID}, ${AUTH_SHA256} instantiated), cb_exec_mode_v3.sha256, cb_attempt_auth_v1.txt (19 lines with only ${AUTH_ID}, ${ATTEMPT_ID} instantiated), cb_attempt_auth_v1.sha256; no prohibited literal and no unexpanded '${' token"},
            ],
            "grep_patterns_to_record": ["***ERROR", "A6-FATAL", "USER SUBROUTINE ... XIT", "A6-MODE:", "A6-SNAPSHOT:", "ANALYSIS DATACHECK COMPLETE"],
            "counts_to_record": "for each pattern: file, count, and the sha256 of the artefact (AC1-1 evaluation procedure)",
            "must_be_absent": ["cb_committed_state_v2.bin", "cb_committed_state_v2.bin.tmp", "cb_hold_receipt_v2.manifest", "cb_hold_receipt_v2.manifest.tmp"],
            "not_expected_at_stage_1_because_they_require_an_accepted_increment": ["code 44/45/46 publication predicates", "NREC=MAXIDX=NEVAL=16335", "snapshot or receipt manifest", "RF2/energy/irreversibility hold criteria", "restored state / per-element mesh-digest binding", "RIKS restart equilibrium / LPF trace"],
        },
        "marker_bytes_decision": {
            "selected_value": MARKER_BYTES,
            "decision": "APPROVE_AS_PROVISIONAL_STAGE1_QUALIFICATION_PARAMETER",
            "scientific_status": "NOT_NATIVE_VERIFIED",
            "restated_from": "HND-C22R-ORCH56-20261215-001 marker_bytes_decision (sha256 %s)" % ORCH56_INNER_SHA,
            "rationale": "A four-byte sequential Fortran record marker is a reasonable candidate supported by the reported offline MinGW measurement and the existing controller implementation. Compiler platform, runtime and build flags can affect the actual binary record format, so the offline result is not an authenticated measurement of the native Abaqus build.",
            "requirements": [
                "Instantiate marker_bytes as the integer 4 in the controller-facing manifest and as marker_bytes=4 in the generated descriptor (the descriptor template line is marker_bytes=${MARKER_BYTES} with ${MARKER_BYTES}=4).",
                "Preserve the existing native probe and fail-closed code 66 behaviour (UEL compares the declared value with its measured probe; mismatch = RL_FAIL 66 = stage STOP).",
                "If the actual target compiler and relevant build flags permit a read-only or offline local probe before scheduler reservation, record that evidence without creating an additional PBS job.",
                "If native measurement is unavailable before the separately authorized datacheck, the stage-1 attempt may explicitly test the four-byte hypothesis.",
                "If UEXTERNALDB is not invoked during the datacheck, mark the native record-marker width NOT_OBSERVABLE and retain the unresolved hypothesis (AC1-2 outcome NOT_OBSERVABLE_UEXTERNALDB_NOT_INVOKED; mrk= is then absent).",
                "If the native probe reports eight bytes or any incompatible representation, terminate the attempt and preserve all evidence.",
                "Do NOT switch to eight bytes automatically.",
                "Do NOT regenerate authorization files after reservation.",
                "Do NOT suppress code 66 and do NOT retry the job under the same authorization.",
            ],
            "requires_new_uel_version": False,
            "requires_additional_pbs_probe": False,
            "a6_confirmation": "CONFIRMED: value 4 is carried unchanged in the scientific manifest V2 runtime token (proposed 4) and supplied to Agent 3 as integer 4; no switch, no regeneration, no suppression, no retry.",
        },
        "what_a_stage_1_pass_would_and_would_not_establish": {
            "would_establish": [
                "the V4 source compiles in the native Abaqus user-subroutine build (and whether the SHA-256 helper builds)",
                "whether UEXTERNALDB is invoked in a datacheck and with which LOP values",
                "if invoked: the authenticated execution-mode contract can be satisfied on the native build, GETOUTDIR resolves to the controller attempt directory, and nphys/PROPS(6) agrees at 16335",
                "if invoked: the measured record-marker size of the native sequential-unformatted format",
            ],
            "would_not_establish": [
                "that the held state is published (requires stage 2, AC2-8/AC2-9)",
                "that codes 45/46 pass at publication (stage 2)",
                "that the committed state restores, or that the per-element mesh digest binding holds (stage 3)",
                "the RIKS restart equilibrium, the N_RP RF2 continuity or the LPF trace (stage 4)",
                "any physical or numerical Case 3 result (Q11 NOT CLAIMED)",
                "production UEL acceptance; the production identity remains CE8D5EDC and is unchanged",
            ],
        },
        "stop_conditions": v2["stop_conditions"],
        "verdict": "ACCEPTANCE_SEMANTICS_CONFIRMED__THREE_VALUED_AC1_2__AC3_6_STAGE_3_ONLY__NO_STAGE_1_CRITERION_DEPENDS_ON_CALLBACK_OR_ACCEPTED_INCREMENT__MARKER_BYTES_4_PROVISIONAL",
    }


def build_deliverable_4(v2):
    donor = 0.4573776125907898
    lo, hi = 0.4345087322112503, 0.4802464932203293
    c06 = 1.7557352
    u2_donor = 0.27179256081581116
    u2_c06 = 0.11001029
    assert abs(donor * 1.05 - hi) < 1e-16
    lo_delta_vs_donor_0_95 = lo - donor * 0.95
    assert abs(lo_delta_vs_donor_0_95) < 1e-9
    ratio = c06 / donor
    band_lo, band_hi = c06 * 0.95, c06 * 1.05

    def ident(rel):
        p = os.path.join(ROOT, rel.replace("/", os.sep))
        return {"path": rel, "sha256": sha_file(p), "bytes": os.path.getsize(p)}

    prov = {
        "donor_window_origin": ident("results/validation/case3_orchestration/agent2_factorial/comparison_analysis.py"),
        "factorial_definitions": ident("results/validation/case3_orchestration/agent2_factorial/FACTORIAL_DEFINITIONS.json"),
        "cycle22_recovery_record": ident("results/validation/case3_c22_parallel_investigation/CYCLE22_RECOVERY_RECORD.json"),
        "f00_comparability_audit": ident("results/validation/case3_orchestration/agent2_factorial/F00_COMPARABILITY_AUDIT.json"),
        "comparison_today": ident("results/validation/case3_orchestration/agent2_factorial/COMPARISON_TODAY.json"),
        "authenticated_donor_script": ident("scripts/validation/case3_c22_authenticated_donor.py"),
        "c07_hold_observables_for_agent6": ident("results/validation/case3_orchestration/agent1_c07/C07_HOLD_OBSERVABLES_FOR_AGENT6.json"),
        "c06_solve_receipt": ident("models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/C3_PROSP_C06_SOLVE_RECEIPT.json"),
        "a6_hold_gate_observable_availability": ident("models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_HOLD_GATE_OBSERVABLE_AVAILABILITY_V1.json"),
        "a6_indicator_provenance_and_riks_audit": ident("models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_INDICATOR_PROVENANCE_AND_RIKS_RESTART_AUDIT_V3.json"),
        "a6_native_abaqus_restart_and_riks_audit": ident("models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_NATIVE_ABAQUS_RESTART_AND_RIKS_AUDIT_V2.json"),
        "a6_architecture_decision": ident("models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_ARCHITECTURE_DECISION_AND_QUALIFICATION_V1.json"),
        "a6_c07_restart_compatibility_v2": ident("models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_C07_RESTART_COMPATIBILITY_AND_STAGED_QUALIFICATION_V2.json"),
        "a6_v4_readiness_native_question_stage_map": ident("models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_V4_READINESS/A6_V4_READINESS_NATIVE_QUESTION_STAGE_MAP_V1.json"),
        "scientific_manifest_v2": ident("models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_STAGE1_CLOSURE_V2/A6_S1V2_STAGE1_MANIFEST_V2.json"),
        "stage_acceptance_contract_v2": ident("models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_STAGE1_CLOSURE_V2/A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json"),
        "launched_hold_only_deck": ident("models/pandey_kumar_mode1/329_agent6_c00_pipeline/hold_only_deck/PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp"),
    }

    # where the value is recorded in the A6 package (assert the literal appears)
    manifest_text = open(os.path.join(V2_DIR, "A6_S1V2_STAGE1_MANIFEST_V2.json"), "r", encoding="utf-8").read()
    assert "0.4345087322112503" in manifest_text and "0.4573776125907898" in manifest_text
    assert manifest_text.count("0.4802464932203293") >= 1

    return {
        **common_header("A6_S1I3_ORCH56_NUM_01_FORCE_WINDOW_PROVENANCE_V1"),
        "gap": "ORCH56-NUM-01",
        "severity": "REQUIRED_BEFORE_STAGE2_PHYSICAL_ACCEPTANCE",
        "status": "CLARIFIED__QUANTITY_AUTHENTICATED__EQUIVALENCE_TO_HISTORICAL_C06_NOT_ESTABLISHED__NOT_A_STAGE_1_BLOCKER__THRESHOLDS_UNCHANGED",
        "summary": (
            "The two values are the same named physical quantity (RF2 at reference node N_RP in DOF 2, global frame, "
            "reported in kN, raw unnormalised reaction/Lagrange-multiplier resultant) but they belong to DIFFERENT "
            "authenticated states: 0.4573776125907898 kN is the cycle-21 (C21) advance-terminal donor reaction at "
            "u2 = 0.27179256081581116 mm (C21->C22 severance state, 26,611-element C22 mesh), while the historical "
            "Case 3 C06 terminal RF2 = 1.7557352 kN is the C06 advance-terminal reaction at u2 = 0.11001029 mm. "
            "Their equivalence is NOT ESTABLISHED. No threshold or window is changed in this operation and the "
            "historical C06 value is NOT substituted."
        ),
        "value_recorded_in_the_a6_scientific_manifest_v2": {
            "force_window": [lo, hi],
            "donor_rf2": donor,
            "tolerance": "+/-5 percent about the donor value",
            "recorded_at": [
                "A6_S1V2_STAGE1_MANIFEST_V2.json prohibitions[6] ('force window [0.4345087322112503, 0.4802464932203293] (donor 0.4573776125907898)')",
                "A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json no_criterion_relaxed.unchanged_values.terminal_RF2_window / donor_RF2",
                "A6_HOLD_GATE_OBSERVABLE_AVAILABILITY_V1.json force_criterion_source_analysis.criterion",
                "A6_ARCHITECTURE_DECISION_AND_QUALIFICATION_V1.json launch_form stage-2 expected_result and blocking_evidence_for_candidate_A",
                "A6_INDICATOR_PROVENANCE_AND_RIKS_RESTART_AUDIT_V3.json indicators.reaction_forces.statement",
                "A6_NATIVE_ABAQUS_RESTART_AND_RIKS_AUDIT_V2.json hold/BC/mpc_retention note",
                "A6_C07_RESTART_COMPATIBILITY_AND_STAGED_QUALIFICATION_V2.json thresholds.force_window / donor_rf2",
                "A6_V4_READINESS_NATIVE_QUESTION_STAGE_MAP_V1.json Q8 acceptance_criterion (AC4-4 / AC4-5)",
            ],
            "window_arithmetic_verified": {
                "donor_times_0_95": donor * 0.95,
                "donor_times_1_05": donor * 1.05,
                "recorded_upper_bound_equals_donor_times_1_05_exactly": abs(donor * 1.05 - hi) < 1e-16,
                "recorded_lower_bound_minus_donor_times_0_95": lo_delta_vs_donor_0_95,
                "observation": "the recorded upper bound is exactly 1.05 x the recorded donor; the recorded lower bound is 2.5e-10 kN above 0.95 x the recorded donor (it corresponds to a donor of 0.45737761285394773 kN at the 10th decimal). This is a sub-1e-9 rounding artefact in the recorded window; the window is preserved exactly as registered and is NOT recomputed in this operation.",
                "window_recorded_unchanged": True,
            },
        },
        "authentication_of_the_quantity_as_recorded": {
            "quantity": "RF2 = reaction force in degree of freedom 2 at reference point node 999999",
            "node_set": "N_RP = {999999} (C07 deck line 65403-65404; *NODE PRINT, FREQ=1, NSET=N_RP)",
            "physical_meaning": "the boundary reaction at N_RP plus the sum of the 16 *EQUATION Lagrange multipliers (nodes 812..827 DOF 2 tied to node 999999 DOF 2 with coefficients +1.0 / -1.0; deck lines 114426-114473); the Lagrange-multiplier resultant",
            "component": "DOF 2 (global y-direction)",
            "frame": "global Cartesian coordinate system, direction 2; small-displacement (NLGEOM=NO) frame",
            "units": "kN as recorded in the repository records (fields rp_rf2_kN and terminal_RF2_kN_from_dat); the deck itself uses mm/MPa consistent units, and both values were reported through the same pipeline and the same kN label, so no differential unit factor is involved in their comparison",
            "normalization": "raw unnormalised nodal reaction/Lagrange-multiplier resultant; NOT per unit thickness or area, NOT multiplied by the load-proportionality factor (LPF), NOT scaled, no unit conversion applied when the window was adopted",
            "reading_route": "Abaqus *NODE PRINT of U2,RF2 at NSET=N_RP (FREQ=1) in the .dat output; the same RF is recoverable from the .odb nodal RF",
            "state_of_the_0_4573776125907898_value": {
                "job": "1425070.mmaster02 PK_COST_EXT_C3_MC (cycle 21 donor)",
                "step": "Step-2-Advance increment 7, frame value 0.043562501668930054 (final converged donor frame)",
                "rp_u2_mm": u2_donor,
                "rp_rf2_kN": donor,
                "records": ["results/validation/case3_c22_parallel_investigation/CYCLE22_RECOVERY_RECORD.json donor_frame", "results/validation/case3_orchestration/agent2_factorial/F00_COMPARABILITY_AUDIT.json", "results/validation/case3_orchestration/agent2_factorial/FACTORIAL_DEFINITIONS.json"],
                "mesh": "cycle-21/22 factorial mesh: 26,000 quads + 611 tris = 26,611 elements (CYCLE22_RECOVERY_RECORD.json fields)",
                "cycle": "C21 donor -> C22 receiver factorial campaign (F00/F01/F10/F11), deck 705430A514ACD7C0AA7D5FBC50B35C39323B4941F7D5B17885B25DF4FA2D911E (C22), UEL frozen CE8D5EDC",
                "registered_in": "results/validation/case3_orchestration/agent2_factorial/FACTORIAL_DEFINITIONS.json acceptance_gates.hold_force_gate",
                "constant_definition": "results/validation/case3_orchestration/agent2_factorial/comparison_analysis.py lines 68-71: DONOR_RF2 = 0.4573776125907898; DONOR_U2 = 0.27179256081581116; GATE_LO = DONOR_RF2*0.95; GATE_HI = DONOR_RF2*1.05",
                "observed_receiver_result_at_that_gate": "C22 F00 hold RF2 = 0.036442842334508896 kN at u2 = 0.2718000113964081 mm (matched percent -92.0322, FAIL)",
            },
        },
        "historical_case3_c06_reference": {
            "value_kN": c06,
            "job": "1428721.mmaster02 C3_PROSP_C06",
            "step": "Step-2-Advance increment 269 (terminal, frame_idx 54, LPF reached 1.0, 29 cutback attempts)",
            "terminal_u2_mm": u2_c06,
            "step1_hold_terminal_RF2_kN": 1.8783151,
            "c05_donor_terminal_RF2_kN_used_by_the_accepted_C06_continuity_test": 1.9194119,
            "matched_load_deviation_pct_accepted_for_C06": -2.1411,
            "c06_deck_sha256": "CD943A434A604474CF7531DA0BB81503D4E2C04CA442C059153A2D8F7DBFB2C0",
            "mesh_classification": "FRESH (CAE-generated from authentic C05 donor)",
            "component_units_frame_normalization": "identical definition: RF2 at N_RP (node 999999), DOF 2, global frame, kN, unnormalised reaction/Lagrange-multiplier resultant",
            "pm5_band_about_the_c06_value_kN": [band_lo, band_hi],
            "source_records": [
                "results/validation/case3_orchestration/agent1_c07/C07_HOLD_OBSERVABLES_FOR_AGENT6.json donor_reference_C06_terminal (terminal_RF2_kN_from_dat 1.7557352; primary pass band [1.6679484399999998, 1.8435219600000001] kN; secondary C06 hold-terminal 1.8783151 kN with band [1.784399345, 1.972230855] kN)",
                "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/C3_PROSP_C06_SOLVE_RECEIPT.json outcome.terminal ('terminal .dat RF2=1.7557352 kN @ u2=0.11001029 mm')",
            ],
            "registered_for_the_C07_hold_as": "Agent 1 mandatory hold observable O1_matched_load_force_continuity: rel_pct = 100*(RF2_hold_C07 - 1.7557352)/1.7557352; PASS iff |rel_pct| <= 5.0; expected hold value 1.7557352 kN, range [1.6679484399999998, 1.8435219600000001] kN at the C07 hold displacement u2 = 0.1100 mm",
        },
        "comparison": {
            "same_named_quantity": True,
            "same_component_DOF": True,
            "same_node_set_N_RP": True,
            "same_units_label_kN": True,
            "same_frame": True,
            "same_normalization": True,
            "same_job": False,
            "same_cycle": False,
            "same_deck": False,
            "same_mesh": False,
            "same_displacement_state": False,
            "u2_of_the_0_4573776125907898_value_mm": u2_donor,
            "u2_of_the_1_7557352_value_mm": u2_c06,
            "ratio_C06_over_donor_0_4574": ratio,
            "ratio_is_not_a_unit_factor": True,
            "equivalence_to_historical_C06": "NOT ESTABLISHED",
            "equivalence_statement": (
                "The 0.4573776125907898 kN donor value and the historical Case 3 C06 terminal RF2 1.7557352 kN are NOT "
                "equivalent states: different jobs (1425070 C21 vs 1428721 C06), different step/increment history "
                "(C21 Step-2 inc7 frameValue 0.04356 at u2 = 0.27179256 mm vs C06 Step-2 inc269 terminal at "
                "u2 = 0.11001029 mm), different decks and meshes (C22 26,611-element factorial mesh vs the fresh "
                "C06 receiver mesh). The ratio %.6f is not a unit or normalisation factor. Equivalence is NOT ESTABLISHED."
                % ratio
            ),
        },
        "load_state_mismatch_with_the_c07_hold_deck": {
            "c07_hold_deck_step1_hold_prescribed_u2_mm": 0.11,
            "evidence": "hold_only_deck/PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp line 114484: 'N_RP, 2, 2, 0.1100' with *AMPLITUDE, NAME=CONST_HOLD; header line 6: 'Hold at u2 = 0.1100 mm, advancing to u2 = 0.1200 mm'",
            "matched_u2_donor_for_the_c07_hold": "the C06 terminal state at u2 = 0.11001029 mm (RF2 = 1.7557352 kN) per Agent 1 C07_HOLD_OBSERVABLES_FOR_AGENT6.json",
            "the_0_4573776125907898_donor_is_not_at_the_c07_hold_displacement": True,
            "implication": (
                "The window [0.4345087322112503, 0.4802464932203293] kN was registered for the C21->C22 factorial "
                "campaign at u2 = 0.2718 mm and adopted into the A6 stage-2/stage-4 hold criteria. Applied to the "
                "C07 deck whose Step-1-Hold prescribes u2 = 0.1100 mm, the window is not a matched-displacement "
                "reference; the matched-displacement donor recorded by Agent 1 is the C06 terminal RF2 1.7557352 kN "
                "(band [1.6679484399999998, 1.8435219600000001] kN). This is recorded as an open scientific question "
                "to be resolved before stage-2 physical acceptance."
            ),
        },
        "disposition": {
            "thresholds_or_windows_changed_by_this_operation": False,
            "a6_recorded_values_changed_by_this_operation": False,
            "historical_c06_value_substituted": False,
            "window_remains": [lo, hi],
            "donor_remains": donor,
            "stage_1_blocker": False,
            "stage_1_statement": "Stage 1 is a technical HOLD datacheck with no mechanical increment; none of AC1-1..AC1-5 evaluates any force window. ORCH56-NUM-01 must not block the stage-1 datacheck.",
            "blocking_point": "before stage-2 physical acceptance (the stage-2 hold criteria AC2-3..AC2-5) and before the stage-4 AC4-4/AC4-5 use of the same window",
            "required_resolution": [
                "authenticate the donor frame, force component, units, boundary conditions and normalisation of the 0.4573776125907898 kN value (done here: RF2 at N_RP, DOF 2, global frame, kN, unnormalised reaction/Lagrange-multiplier resultant; C21 Step-2-Advance inc7, u2 = 0.27179256 mm)",
                "decide, through the Agent 1 / Agent 2 evidence owners and an independent reviewer, whether the C22 factorial window or the Agent 1 C07 matched-displacement C06 window governs the C07 stage-2/stage-4 physical acceptance; any change is a governed re-registration with its evidence chain",
                "do not substitute the historical C06 force or redefine the window inside A6 records without that evidence chain",
            ],
            "owner": "AGENT_01 / AGENT_02 (evidence and registration owners) + independent reviewer; AGENT_06 preserves the registered values unchanged",
        },
        "provenance_files": prov,
        "verdict": "QUANTITY_AUTHENTICATED__SAME_NAMED_QF2_AT_N_RP__DIFFERENT_STATES__EQUIVALENCE_TO_HISTORICAL_C06_NOT_ESTABLISHED__THRESHOLDS_UNCHANGED__NOT_A_STAGE_1_BLOCKER",
    }


REPORT = """# Agent 6 - A6 RC-03 V4 stage-1 exact binding and controller-integration closure (V3)

Operation: `A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V3`
Review consumed: `HND-C22R-ORCH56-20261215-001` (iteration 56, decision APPROVE)
Executor: AGENT_06 (scientific-package owner)
Date: 2026-12-15
Boundary: **OFFLINE ONLY** - 0 PBS, 0 datachecks, 0 native jobs, 0 retries, 0 deployments,
0 production UEL changes, 0 experimental UEL source changes, 0 canonical ledger writes,
0 additional PAD consumers, 0 commits, no SSH/solver/controller execution, PAD not called.

All new artefacts are under `A6_STAGE1_INTEGRATION_V3/`. No file of the scientific manifest V2
package (`A6_STAGE1_CLOSURE_V2/`), of `A6_V4_READINESS/`, of `scripts/hpc/`, of the V4 source,
of the decks or of Agent 3 was edited. Agent 3 owns the controller-facing launch manifest and
the package under `results/validation/case3_orchestration/agent3_stage1_integration_v3/`.

## Deliverables

| # | file | purpose |
|---|---|---|
| 1 | `A6_S1I3_BINDING_MAP_SCIENTIFIC_TO_CONTROLLER_V1.json` | machine-readable mapping scientific manifest V2 -> every controller-facing required field (ORCH56-INT-01..05), with V2 source paths, resource-alias reconciliation, single DATACHECK job, notification helper, offline PBS script requirement, guarded command binding and 13 recorded discrepancies |
| 2 | `A6_S1I3_ORCH56_GAP_CONFIRMATION_CHECKLIST_V1.json` | Agent 6 confirmation of ORCH56-INT-01, INT-02, INT-03, INT-04, INT-05, INT-08 (plus INT-06/INT-07 inputs), the exact controller-facing field adjustments, the A6 fields that must not change, and the explicit statement that Agent 3 owns the controller-facing launch manifest |
| 3 | `A6_S1I3_ACCEPTANCE_AND_OBSERVABILITY_HANDOFF_V1.json` | AC1-1..AC1-5 and AC3-6 semantics, the three-valued AC1-2, the datacheck-observable artifacts, and the marker_bytes=4 provisional decision |
| 4 | `A6_S1I3_ORCH56_NUM_01_FORCE_WINDOW_PROVENANCE_V1.json` | ORCH56-NUM-01: provenance and authentication of the 0.4573776125907898 kN donor value and the historical C06 1.7557352 kN value; equivalence NOT ESTABLISHED |
| 5 | `A6_S1I3_PRESERVATION_VERIFICATION_V1.json` | baseline-vs-after SHA-256 of every immutable identity, recomputation of the anchor and the canonical mesh digest, git HEAD/status delta |
| 6 | `A6_S1I3_REPORT.md` | this report |
| 7 | `A6_S1I3_ARTIFACT_MANIFEST_V1.json` | byte size and SHA-256 of every deliverable of this directory |
| 8 | `A6_S1I3_PACKAGE_HASH_V1.txt` | package hash = sha256 of the artifact manifest |

## Immutable identities (recomputed from bytes, unchanged)

* scientific manifest V2 `4DCD3DBDA87019DBF8DB01CCF02ED5785F5DDD1F4A337B0C250C84E2A62E493E`
* scientific package `62E85D5639CB4233DF9129400474DFCF9D93DFBF736DA232DE344D5DE3ACBB2C`
* RC03 V4 source `92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F` (115,132 B)
* V4 content anchor `05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA`
* launched hold-only deck `64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E` (7,163,153 B)
* source-model C07 deck `684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366` (7,163,492 B)
* canonical mesh inventory `A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97` (1,030,612 B, recomputed)
* frozen production UEL `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`
* accepted V3 `735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1`; rejected V1 `C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D`

## Scientific-to-controller mapping (summary)

Requirements are all satisfied by values that already exist in the V2 package, except that the
controller-facing manifest must FLATTEN them; the V2 manifest itself is not modified.

| controller-facing field | value | V2 source |
|---|---|---|
| adapter | `mode1-rc03v4-stage1-qualification-v1` | absent in V2; Agent 3 adopted identity (A6's earlier `mode1-case3-rc03v4-hold-datacheck-v1` withdrawn) |
| technical_stage | `RC03_V4_STAGE1_HOLD_DATACHECK` | A6 binding record `proposed_technical_stage` |
| stage1_qualification_contract | `RC03_V4_STAGE1_EXACT_BINDING_V1` | absent in V2; Agent 3 adapter contract id |
| scientific_scope | `MODE1` | absent in V2 top level; A6 binding record |
| campaign_id | `C3_C07_HOLD_GATE_QUALIFICATION_V1` | V2 top-level `operation_id` (misnamed) and `descriptor_content_fresh[6]` |
| operation_id | `A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4` | V2 `descriptor_content_fresh[7]` only (never parsed by the resolver) |
| prepared_by_operation | `A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V3` | V2 stores `..._V2` |
| stage / stage_kind | `1` / `HOLD_DATACHECK` | V2 top level (copy) |
| stage_job_name | `c3_c07q_a1_s1_hold_dc` | V2 `job_name` (alias) |
| uel_sha256 | `92D1A3EC...` | V2 `experimental_identity.sha256` (also `input_identity.hold_uel.sha256`, descriptor line 9) |
| uel_content_anchor_sha256 | `05301E72...` | V2 `experimental_identity.uel_anchor_sha256` (descriptor line 10) |
| launched_deck_sha256 | `64450983...` | V2 `input_identity.launched_input_deck.sha256` (the resolver alias `input_identity.hold_only_deck.sha256` is absent -> flat field required) |
| source_model_deck_sha256 | `68489522...` | V2 `input_identity.source_model_deck.sha256` (lineage only; `c07_receiver_mesh.deck_sha256` deliberately removed and not to be reintroduced) |
| canonical_mesh_inventory_sha256 | `A53C80B5...` | V2 `c07_receiver_mesh.canonical_inventory_sha256` (alias resolves) |
| nphys | `16335` | V2 `c07_receiver_mesh.physical_element_count` (top level required) |
| schema | `A6CBSTATE_v2` | V2 `descriptor_content_fresh[17]` (top level required) |
| marker_bytes | `4` (integer) | V2 has only the placeholder token `marker_bytes=${MARKER_BYTES}` (proposed 4) |
| max_submissions / automatic_retry / external_predecessor_required | `1` / `false` / `false` | V2 `zero_retries`, release package resource limits; absent as top-level fields |
| resources.ncpus / cpus_abaqus_arg / memory_gb_max / walltime / mpi | `1` / `1` / `16` / `00:30:00` / `false` | V2 `resources` verbatim (all validator keys already exact) |
| resources.cpus / memory_gb / walltime_hours / max_submissions / automatic_retry | `1` / `16` / `0.5` / `1` / `false` | documented aliases, additive; validation not weakened |
| execution_mode_contract.required_files | `["cb_exec_mode_v3.txt","cb_exec_mode_v3.sha256","cb_attempt_auth_v1.txt","cb_attempt_auth_v1.sha256"]` | V2 `execution_mode_contract.required_files_four` (identical ordered list; only the key name differs) |
| acceptance_criteria | AC1-1..AC1-5 | V2 top level (copy) |

Single DATACHECK job / files / PBS / guarded command (Agent 3 assembles, A6 fixes the
scientific content): job id `c3_c07q_a1_s1_hold_dc`, kind `DATACHECK`, input
`PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp` (64450983), user subroutine
`f42_mixed_uel_restart_aware_rc03_v4.for` (92D1A3EC), cpus 1, memory_gb 16,
walltime_hours 0.5, execution `single-rank serial`, queue `entry_imfdfkmq`, mpi/smp false,
max_submissions 1, depends_on `[]`, purpose non-empty; files{} must also bind
`job_notifications.sh` and the offline PBS script (hash from Agent 3) and must not list the
four controller-written contract files; PBS directives `#PBS -q entry_imfdfkmq`,
`#PBS -l select=1:ncpus=1:mem=16gb`, `#PBS -l walltime=00:30:00`, `#PBS -r n`; the Abaqus
invocation MUST include `datacheck`:

    abaqus job=c3_c07q_a1_s1_hold_dc input=PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp user=f42_mixed_uel_restart_aware_rc03_v4.for cpus=1 memory='16 gb' datacheck interactive

(the V2 `launch_form_proposal_only` string omits `datacheck` and must not be executed; the
superseded V4_ALT_A1/V3_ALT_A1 manifests carried it). Guarded command: `powershell -NoProfile
-ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand
"qsub -q entry_imfdfkmq <remote_run_dir>/submit_M1_C3_C07_A1_S1_HOLD_DC.pbs"`, with
`command_sha256 = sha256(' '.join(command.strip().split()))` lowercase and `remote_run_dir`
matching `^/scratch(?:9|temp)/pr21vyci/runs/mode1_[a-z0-9_/]+$`.

## Discrepancies between V2 scientific fields and the controller-required fields

13 are enumerated with ids D-01..D-13 in deliverable 1. In short: three adapter fields absent
(INT-01); campaign/operation/preparation collision and `..._V2` provenance (INT-02); flat
identities required for launched and source decks, and the V2 nested key names do not match
the resolver aliases (INT-03); `required_files_four` vs `required_files` (INT-04); seven
top-level fields absent or nested only, a complete jobs/files/command block required, and the
resources ncpus/memory_gb_max vs cpus/memory_gb reconciliation (INT-05); the V2 launch form
lacks `datacheck` (INT-06); the uppercase historical job id; the withdrawn adapter name; the
missing PBS/notification hashes; no jobs block at all. **None requires a change to the
scientific manifest, the source, the decks or any threshold.**

## Acceptance and observability

AC1-1..AC1-5 and the clarified AC3-6 are restated with their exact observable artifacts. AC1-2
is three-valued: `PASS_OBSERVED` / `NOT_OBSERVABLE_UEXTERNALDB_NOT_INVOKED` / `FAIL`; an
unobserved callback is never a pass (mode authentication becomes mandatory at stage 2).
No stage-1 criterion depends on a callback, an accepted increment, a snapshot or a receipt.
`marker_bytes = 4` is a reviewer-approved provisional hypothesis, NOT native verified; the
native probe and fail-closed code 66 are preserved; there is no automatic switch to 8, no
regeneration of authorization files after reservation and no retry under the same
authorization.

## ORCH56-NUM-01 clarification

* `0.4573776125907898` kN is the RF2 (DOF 2, node N_RP = 999999, global frame, kN, raw
  unnormalised reaction/Lagrange-multiplier resultant) of the **cycle-21 donor**
  (job 1425070.mmaster02, Step-2-Advance inc 7, frame value 0.043562501668930054) at
  u2 = 0.27179256081581116 mm, with the 26,611-element cycle-22 factorial mesh. It is the
  constant `DONOR_RF2` of `agent2_factorial/comparison_analysis.py` L68-71 and the
  `hold_force_gate` of the agent-2 factorial definitions; the ±5% window
  `[0.4345087322112503, 0.4802464932203293]` kN is its 0.95/1.05 band.
* The historical Case 3 **C06 terminal** RF2 `1.7557352` kN is the same named quantity RF2 at
  N_RP, DOF 2, global frame, kN, unnormalised, but from job 1428721.mmaster02
  (Step-2-Advance inc 269, LPF 1.0) at u2 = 0.11001029 mm on the fresh C06 receiver mesh; its
  ±5% band is `[1.66794844, 1.84352196]` kN (Agent 1 `C07_HOLD_OBSERVABLES_FOR_AGENT6.json`).
* **Equivalence: NOT ESTABLISHED.** Different job, cycle, deck, mesh and displacement level
  (ratio 3.839, not a unit or normalisation factor).
* The C07 hold-only deck prescribes u2 = 0.1100 mm (line 114484), which matches the C06
  terminal u2 = 0.11001029 mm, not the C21 donor u2 = 0.27179256 mm. The C22 window is
  therefore not a matched-displacement reference for the C07 hold.
* Registered thresholds/windows are unchanged and the historical C06 value is not substituted.
  This is **not** a stage-1 blocker (a datacheck has no mechanical increment and AC1-1..AC1-5
  evaluate no force window); it must be resolved before stage-2 physical acceptance.

## What this package is not

It is not a scientific manifest revision, not a V5, not native evidence, not a controller
implementation and not an authorisation: it launches nothing, submits nothing, writes no ledger
and makes no commit. The controller-facing launch manifest remains Agent 3's deliverable.
"""


def main():
    v2 = load("A6_S1V2_STAGE1_MANIFEST_V2.json")
    files = [
        ("A6_S1I3_BINDING_MAP_SCIENTIFIC_TO_CONTROLLER_V1.json", build_deliverable_1(v2)),
        ("A6_S1I3_ORCH56_GAP_CONFIRMATION_CHECKLIST_V1.json", build_deliverable_2(v2)),
        ("A6_S1I3_ACCEPTANCE_AND_OBSERVABILITY_HANDOFF_V1.json", build_deliverable_3(v2)),
        ("A6_S1I3_ORCH56_NUM_01_FORCE_WINDOW_PROVENANCE_V1.json", build_deliverable_4(v2)),
    ]
    for name, obj in files:
        write_json(name, obj)
        print("wrote", name, os.path.getsize(os.path.join(HERE, name)))
    report_path = os.path.join(HERE, "A6_S1I3_REPORT.md")
    with open(report_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(REPORT)
    print("wrote A6_S1I3_REPORT.md", os.path.getsize(report_path))


if __name__ == "__main__":
    main()
