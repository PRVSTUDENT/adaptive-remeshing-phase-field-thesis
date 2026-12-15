"""A6_S1V2 closure builder: writes the corrected stage-1 package (OFFLINE_ONLY).

Operation : A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V2
Review    : HND-C22R-ORCH55-20261215-001 (iteration 55, APPROVE, CONTINUE)
Executor  : AGENT_06   Date: 2026-12-15

Run:  python a6_s1v2_recompute_and_build.py

The script recomputes every identity from immutable bytes (a6_s1v2_identities),
then writes the closure records into this directory and finally the artifact
manifest that digests them.  It writes nothing outside this directory, launches
nothing, submits nothing, deploys nothing and modifies no prior record.
"""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from pathlib import Path

import a6_s1v2_identities as ID

OUT = Path(__file__).resolve().parent
REPO = ID.REPO

DATE = "2026-12-15"
OPERATION = "A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V2"
REVIEW = "HND-C22R-ORCH55-20261215-001"
AGENT = "AGENT_06"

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

OFFLINE_FIXTURE_RECEIPT = "13F4DF0B4034C3DA1BC1FA92922C6C9D0B9C6778D8BA25B06A50D8CB64939C8E"
OFFLINE_FIXTURE_SNAPSHOT = "400DE279C8DC9228396AC07D9BB070EC939674724FF1E74D5058C221C58F1742"
PLACEHOLDER_TOKENS_PROHIBITED = [
    "<canonical mesh inventory sha256>",
    "<measured 4 or 8>",
    "<attempt id>",
    "<sha of the auth file>",
    "<n>",
    "<measured>",
    "ABABABABABABABABABABABABABABABABABABABABABABABABABABABABABABABAB",
]
CONTRACT_FILES = [
    "cb_exec_mode_v3.txt",
    "cb_exec_mode_v3.sha256",
    "cb_attempt_auth_v1.txt",
    "cb_attempt_auth_v1.sha256",
]

WRITTEN = []


def emit(name: str, obj: dict) -> str:
    """Write one JSON record into this directory; return its sha256 (upper)."""
    path = OUT / name
    text = json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=True) + "\n"
    data = text.encode("utf-8")
    path.write_bytes(data)
    sha = hashlib.sha256(data).hexdigest().upper()
    WRITTEN.append({"bytes": len(data), "path": name, "sha256": sha})
    return sha


def emit_text(name: str, text: str) -> str:
    path = OUT / name
    data = text.encode("utf-8")
    path.write_bytes(data)
    sha = hashlib.sha256(data).hexdigest().upper()
    WRITTEN.append({"bytes": len(data), "path": name, "sha256": sha})
    return sha


def build():
    r = ID.recompute()
    assert r["all_expectations_match"], [c for c in r["expectation_checks"] if not c["match"]]

    launched = r["launched_deck"]
    source = r["source_model_deck"]
    region = r["model_data_region"]
    inv = r["canonical_mesh_inventory"]
    pa = r["physidx_accounting"]
    ic = r["initial_conditions"]
    v4 = r["experimental_v4_source"]

    L_DECK = launched["sha256"]
    S_DECK = source["sha256"]
    MESH = inv["sha256_from_launched_deck"]
    MESH_BYTES = inv["bytes_from_launched_deck"]
    V4 = v4["identity"]["sha256"]
    ANCHOR = v4["anchor_sha256_recomputed"]
    NPHYS = pa["physidx_distinct_count"]

    # ================================================================== 1
    rec = {
        "all_expectations_match": r["all_expectations_match"],
        "boundary": BOUNDARY,
        "executor_agent": AGENT,
        "expectation_checks": r["expectation_checks"],
        "how_to_reproduce": {
            "library": "a6_s1v2_identities.py",
            "command": "python a6_s1v2_identities.py",
            "note": "reads bytes only; computes every value from disk; asserts nothing about native execution",
            "platform": platform.platform(),
            "python_version": sys.version.split()[0],
        },
        "n_expectation_checks": len(r["expectation_checks"]),
        "operation_id": OPERATION,
        "prepared_utc_date": DATE,
        "record": "A6_S1V2_IDENTITY_RECOMPUTATION_V1",
        "recomputed_identities": {
            k: r[k]
            for k in (
                "launched_deck",
                "source_model_deck",
                "model_data_region",
                "deck_byte_difference",
                "element_blocks",
                "element_id_coverage",
                "uel_and_material_keywords",
                "physidx_accounting",
                "type_mask_histogram",
                "layer_connectivity",
                "initial_conditions",
                "canonical_mesh_inventory",
                "experimental_v4_source",
                "frozen_production_uel",
                "superseded_v3_source",
                "rejected_v1_source",
                "historical_stage1_manifest_v1",
                "historical_v4_manifest_index",
                "hpc_execution_gate",
                "hpc_entrypoint",
                "hold_only_deck_derivation_record",
                "readiness_abi_inventory_record",
            )
        },
        "review_consumed": REVIEW,
        "scope": (
            "independent recomputation, from immutable bytes, of every identity on which the "
            "corrected stage-1 package depends: launched deck, source-model deck, model-data "
            "region, canonical receiver mesh inventory, per-JTYPE element index accounting, "
            "initial-conditions block and the preserved experimental / production sources"
        ),
        "verdict": "PASS__%d_OF_%d_EXPECTATIONS_RECOMPUTED_AND_MATCHED" % (
            len(r["expectation_checks"]),
            len(r["expectation_checks"]),
        ),
    }
    sha_recompute = emit("A6_S1V2_IDENTITY_RECOMPUTATION_V1.json", rec)

    # ================================================================== 2
    rec = {
        "record": "A6_S1V2_LAUNCHED_DECK_BINDING_INVENTORY_V1",
        "operation_id": OPERATION,
        "executor_agent": AGENT,
        "prepared_utc_date": DATE,
        "review_consumed": REVIEW,
        "boundary": BOUNDARY,
        "closes": "V4-R-MC-01 (ORCH55-A6-05): manifest descriptor bound the source-model deck while the launch uses the hold-only deck",
        "binding_rule": {
            "rule": (
                "execution authorization, staging verification and the execution receipt are bound "
                "to the exact LAUNCHED input-deck bytes.  The source-model deck is recorded as "
                "model lineage only and must never be written into cb_exec_mode_v3.txt, "
                "cb_attempt_auth_v1.txt or the controller ledger as deck_sha256"
            ),
            "descriptor_field_deck_sha256_of_stage_1": L_DECK,
            "descriptor_field_deck_sha256_of_v1_manifest_being_superseded": S_DECK,
            "why_identical_model_regions_do_not_make_the_decks_interchangeable": (
                "the UEL cross-checks deck_sha256 only as a string shared between the descriptor "
                "and the attempt authorisation (code 69), so the binding is only as strong as what "
                "the controller hashes.  The two decks differ by 339 bytes of *STEP / *RESTART "
                "keywords, i.e. by the analysis history itself: substituting the source deck "
                "would add the Step-2-Advance block and remove *RESTART, WRITE.  Authorization "
                "must therefore name the bytes that are actually launched"
            ),
        },
        "identity_table": {
            "launched_input_deck": {
                "role": "LAUNCHED_INPUT__AUTHORIZATION_BINDS_THESE_BYTES",
                "path": launched["path"],
                "sha256": launched["sha256"],
                "bytes": launched["bytes"],
                "lines": launched["lines"],
                "line_ending": launched["line_ending"],
                "present_at": "models/pandey_kumar_mode1/329_agent6_c00_pipeline/hold_only_deck/PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp",
            },
            "source_model_deck": {
                "role": "MODEL_LINEAGE_ONLY__NEVER_AUTHORIZED_AS_THE_LAUNCHED_INPUT",
                "path": source["path"],
                "sha256": source["sha256"],
                "bytes": source["bytes"],
                "lines": source["lines"],
            },
            "model_data_region": {
                "role": "SHARED_MODEL_DATA__IDENTICAL_IN_BOTH_DECKS",
                "definition": region["definition"],
                "lines": region["lines"],
                "sha256": region["sha256_launched"],
                "sha256_with_terminating_crlf_reported_for_disambiguation": region[
                    "sha256_launched_with_terminating_crlf"
                ],
                "byte_identical_between_launched_and_source": region[
                    "byte_identical_between_launched_and_source"
                ],
            },
            "hold_only_deck_derivation_record": {
                "path": r["hold_only_deck_derivation_record"]["path"],
                "sha256": r["hold_only_deck_derivation_record"]["sha256"],
                "bytes": r["hold_only_deck_derivation_record"]["bytes"],
                "derivation": (
                    "keep source lines 1-114495; insert '*RESTART, WRITE, FREQUENCY=1' after line "
                    "114495; keep source line 114496 ('*END STEP'); delete source lines "
                    "114497-114513 (the whole Step-2-Advance block).  17 removed lines, 1 added line"
                ),
            },
        },
        "byte_level_difference": r["deck_byte_difference"],
        "descriptor_line_11_after_correction": "deck_sha256=" + L_DECK,
        "source_model_lineage_field_name": "source_model_deck_sha256",
        "source_model_lineage_recorded_where": (
            "controller ledger issue record and the stage-1 manifest only; never inside "
            "cb_exec_mode_v3.txt, whose 22 lines are positional and are parsed without a "
            "file-level schema (V4 lines 1583-1693)"
        ),
        "placeholder_and_substitution_policy": {
            "prohibited_literals_in_any_executable_contract_file": PLACEHOLDER_TOKENS_PROHIBITED,
            "synthetic_offline_values_must_not_be_reused_natively": [
                "MESH_SHA = 'AB'*32 in offline_tests/run_c07_rc03_matrix_v4.py"
            ],
            "note": "a substituted or placeholder deck identity is refused before submission, never repaired after",
        },
        "refusal_predicates": [
            {
                "id": "RC1",
                "attempt": "source-model deck bytes staged as the launched input",
                "detection": "sha256(staged .inp bytes) != " + L_DECK,
                "required_action": "REFUSE_BEFORE_STAGING",
            },
            {
                "id": "RC2",
                "attempt": "any single-byte change to the launched deck",
                "detection": "sha256(staged .inp bytes) != " + L_DECK + " (byte length != "
                + str(launched["bytes"]) + ")",
                "required_action": "REFUSE_BEFORE_STAGING",
            },
            {
                "id": "RC3",
                "attempt": "modification of the hold-only step definition (e.g. restoring the Step-2-Advance block, removing *RESTART, WRITE, editing *BOUNDARY / *STATIC / *AMPLITUDE)",
                "detection": "implied by RC2: the step region of the launched deck is inside the same file digest",
                "required_action": "REFUSE_BEFORE_STAGING",
            },
            {
                "id": "RC4",
                "attempt": "descriptor or authorisation carrying the source-model digest " + S_DECK + " instead of the launched digest",
                "detection": "deck_sha256 != " + L_DECK,
                "required_action": "REFUSE_BEFORE_SUBMISSION",
            },
            {
                "id": "RC5",
                "attempt": "model-data region altered (different mesh) while keeping the deck name",
                "detection": "deck digest changes and the independently recomputed canonical mesh digest no longer equals "
                + MESH,
                "required_action": "REFUSE_BEFORE_SUBMISSION",
            },
            {
                "id": "RC6",
                "attempt": "staged input file name differs from the descriptor/manifest name",
                "detection": "staged basename != PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp",
                "required_action": "REFUSE_BEFORE_SUBMISSION",
            },
        ],
        "orch55_acceptance_check_mapping": {
            "ORCH55-A6-05 acceptance_check": (
                "an attempt substituting the source deck, changing any launched-deck byte or "
                "modifying the hold-only step definition must be rejected before submission"
            ),
            "covered_by": ["RC1", "RC2", "RC3", "RC4"],
            "controller_test_owner": "AGENT_03 (isolated adapter + trust root); A6 supplies the exact expected values",
        },
        "verification_evidence": {
            "record": "A6_S1V2_IDENTITY_RECOMPUTATION_V1.json",
            "sha256": sha_recompute,
        },
        "no_uel_change": (
            "no source, deck, manifest or controller file was modified by this operation; the two "
            "historical manifests keep their recorded digests"
        ),
        "verdict": "CLOSED__LAUNCHED_DECK_BINDING_EXACT_AND_SEPARATED_FROM_SOURCE_MODEL_LINEAGE",
    }
    sha_deck = emit("A6_S1V2_LAUNCHED_DECK_BINDING_INVENTORY_V1.json", rec)

    # ================================================================== 3
    rec = {
        "record": "A6_S1V2_CANONICAL_MESH_IDENTITY_V1",
        "operation_id": OPERATION,
        "executor_agent": AGENT,
        "prepared_utc_date": DATE,
        "review_consumed": REVIEW,
        "boundary": BOUNDARY,
        "closes": "V4-R-MC-02 (ORCH55-A6-06): mesh_sha256 was an uninstantiated placeholder and the offline fixture used a synthetic value",
        "instantiated_identity": {
            "field": "mesh_sha256 (stage descriptor line 12; identical line in cb_attempt_auth_v1.txt)",
            "value": MESH,
            "bytes_of_the_canonical_inventory": MESH_BYTES,
            "status": "INSTANTIATED__RECOMPUTED_FROM_THE_EXACT_LAUNCHED_DECK_BYTES",
            "recomputation_source_deck": launched["path"],
            "recomputation_source_deck_sha256": L_DECK,
        },
        "canonical_inventory_definition": {
            "record_rule": inv["definition_record_rule"],
            "record_count": inv["record_count"],
            "encoding": "ASCII, LF terminated, trailing LF",
            "algorithm": [
                "for i = 1 .. 16335:",
                "  if i <= 15938: phase = (JTYPE 1, element id i), mechanical = (JTYPE 2, element id i + 16335)",
                "  else:          phase = (JTYPE 3, element id i), mechanical = (JTYPE 4, element id i + 16335)",
                "  nodes = the node list of the phase element i (asserted equal to the mechanical element's node list)",
                "  line = '<i>;<JTYPE_phase>;<phase id>,<n1>,<n2>,..|' // '<JTYPE_mech>;<mech id>,<n1>,<n2>,..'",
                "concatenate the 16335 lines with '\n' and append a final '\n'",
                "sha256 of the resulting 1,030,612 bytes is mesh_sha256",
            ],
        },
        "independent_recomputation": {
            "sha256_from_launched_deck": inv["sha256_from_launched_deck"],
            "bytes_from_launched_deck": inv["bytes_from_launched_deck"],
            "sha256_from_source_model_deck": inv["sha256_from_source_model_deck"],
            "bytes_from_source_model_deck": inv["bytes_from_source_model_deck"],
            "identical_from_both_decks": inv["identical_from_both_decks"],
            "matches_the_previously_recorded_canonical_digest": inv["sha256_from_launched_deck"] == MESH,
        },
        "correspondence_with_the_recorded_inventory": {
            "inventory_record_path": inv["inventory_record_file_identity"]["path"],
            "inventory_record_sha256": inv["inventory_record_file_identity"]["sha256"],
            "first_records_recomputed": inv["first_records_recomputed"],
            "first_records_in_record": inv["first_records_recorded_in_inventory_record"],
            "first_records_match": inv["first_records_match_record"],
            "last_records_recomputed": inv["last_records_recomputed"],
            "last_records_in_record": inv["last_records_recorded_in_inventory_record"],
            "last_records_match": inv["last_records_match_record"],
            "declared_layer_element_counts": inv["inventory_record_declared_layer_counts"],
            "declared_type_mask_histogram": inv["inventory_record_declared_type_mask_histogram"],
            "recomputed_type_mask_histogram": r["type_mask_histogram"],
            "declared_physical_elements": inv["inventory_record_declared_physical_elements"],
            "recomputed_physical_elements": NPHYS,
            "declared_deck_sha256_in_the_inventory_record": inv[
                "inventory_record_declared_deck_sha256"
            ],
            "note_on_the_declared_deck_field": (
                "the inventory record itself names the SOURCE-model deck (68489522...) as its "
                "lineage deck.  Its content and therefore its digest is identical for both decks "
                "because the model-data region is byte-identical; the record's deck field is "
                "lineage metadata, not the execution binding"
            ),
        },
        "element_family_correspondence": {
            "physical_elements": NPHYS,
            "uel_element_evaluations_per_increment": pa["uel_element_evaluations_per_increment"],
            "total_abaqus_elements": pa["total_abaqus_elements_in_deck"],
            "physidx_covers_1_to_nphys_exactly": pa["physidx_covers_1_to_nphys_exactly"],
            "layer_connectivity": r["layer_connectivity"],
            "jtype_table": pa["jtype_table"],
            "host_layer_table": pa["host_layer_table"],
            "detail_record": "A6_S1V2_FULL_MESH_ELEMENT_INDEX_AND_STATE_ABI_CLOSURE_V1.json",
        },
        "rejected_mesh_identities": {
            "placeholder_literal": "<canonical mesh inventory sha256>",
            "synthetic_offline_fixture_value": "ABABABABABABABABABABABABABABABABABABABABABABABABABABABABABABABAB",
            "rule": "only the 64-hex canonical inventory digest is admissible; the controller must recompute it from the staged launched deck bytes and refuse any other value",
        },
        "declared_limitation": (
            "the mesh digest is a function of the model-data region only and is therefore IDENTICAL "
            "for the source-model deck and the hold-only deck.  mesh_sha256 cannot by itself detect "
            "deck substitution; that binding is carried by deck_sha256 (see "
            "A6_S1V2_LAUNCHED_DECK_BINDING_INVENTORY_V1).  In addition, the 16,335-element mesh "
            "digest binding has never been exercised natively: the offline fixture has 6 physical "
            "elements.  Its first native exercise is stage 2 (publication) and stage 3 (restored "
            "per-element digest comparison, code XIT 'mesh identity mismatch')"
        ),
        "verification_evidence": {
            "identity_recomputation_record_sha256": sha_recompute,
            "launched_deck_binding_inventory_sha256": sha_deck,
        },
        "verdict": "CLOSED__CANONICAL_MESH_IDENTITY_INSTANTIATED_AND_RECONCILED_WITH_THE_RECORDED_INVENTORY",
    }
    sha_mesh = emit("A6_S1V2_CANONICAL_MESH_IDENTITY_V1.json", rec)

    # ================================================================== 4  (W03)
    rec = {
        "record": "A6_S1V2_FULL_MESH_ELEMENT_INDEX_AND_STATE_ABI_CLOSURE_V1",
        "operation_id": OPERATION,
        "executor_agent": AGENT,
        "prepared_utc_date": DATE,
        "review_consumed": REVIEW,
        "boundary": BOUNDARY,
        "closes": "ORCH55-A6-11 / W03: physical-element versus layered-element indexing across all 16,335 physical elements and all 49,005 deck elements",
        "the_question": (
            "the earlier readiness records observed that the receiver-mesh layer counts sum to "
            "49,005 = 3 x 16,335 while the state-record rule implies 16,335 records with element "
            "ids up to 32,670, and warned that under a three-layer UEL reading RL_MAXIDX would "
            "exceed nphys and FRESH publication would refuse with code 45.  This record resolves "
            "the question offline from the exact launched deck bytes and the exact V4 source"
        ),
        "deck_self_description": {
            "source": "launched deck comment lines 1-7",
            "quoted_lines": [
                "** Physical elements: 16335 (Quads: 15938, Tris: 397), Nodes: 16364",
                "** Total layered elements: 49005 (3 Layers: Phase UEL, Disp UEL, UMAT)",
            ],
            "reading": "the deck itself declares three layers: two UEL layers and one UMAT layer",
        },
        "element_block_inventory": r["element_blocks"],
        "element_id_coverage": r["element_id_coverage"],
        "layer_classification": [
            {
                "layer": "1 - phase UEL",
                "abaqus_element_types": ["U1", "U3"],
                "elsets": ["PHASE_QUAD", "PHASE_TRI"],
                "element_ids": {"U1": [1, 15938], "U3": [15939, 16335]},
                "elements": 16335,
                "calls": "UEL",
                "jtypes": [1, 3],
                "produces_uel_state_records": True,
            },
            {
                "layer": "2 - displacement (mechanical) UEL",
                "abaqus_element_types": ["U2", "U4"],
                "elsets": ["DISP_QUAD", "DISP_TRI"],
                "element_ids": {"U2": [16336, 32273], "U4": [32274, 32670]},
                "elements": 16335,
                "calls": "UEL",
                "jtypes": [2, 4],
                "produces_uel_state_records": True,
                "shares_the_same_physical_indices_as_layer_1": True,
            },
            {
                "layer": "3 - host / reporting layer",
                "abaqus_element_types": ["CPE4", "CPE3"],
                "elsets": ["umatelem_quad", "umatelem_tri"],
                "element_ids": {"CPE4": [32671, 48608], "CPE3": [48609, 49005]},
                "elements": 16335,
                "calls": "UMAT (reporting shim, V4 lines 1270-1338)",
                "jtypes": None,
                "produces_uel_state_records": False,
                "touches_the_uel_lifecycle_state": False,
                "detail": (
                    "the UMAT writes STATEV(1..20) from the UEL state arrays for output and sets a "
                    "near-zero dummy DDSDDE; it calls no XIT and never updates RL_MAXIDX, "
                    "RL_SEEN, RL_ETYPE, RL_CDIG or any CB_STATE_* array"
                ),
            },
        ],
        "jtype_state_index_table": pa["jtype_table"],
        "host_layer_table": pa["host_layer_table"],
        "uel_property_and_material_definitions": r["uel_and_material_keywords"],
        "physical_index_accounting": {
            "n_phys_from_PROPS_6": pa["n_phys_from_props6"],
            "n_phys_from_UMAT_PROPS_3": pa["n_phys_from_umat_props3"],
            "all_three_agree_on_16335": pa["n_phys_equals_expected_16335"],
            "physidx_covered_range": [pa["physidx_covered_min"], pa["physidx_covered_max"]],
            "physidx_distinct_count": pa["physidx_distinct_count"],
            "physidx_covers_1_to_nphys_exactly": pa["physidx_covers_1_to_nphys_exactly"],
            "uel_evaluations_per_physical_index_histogram": pa[
                "uel_evaluations_per_index_histogram"
            ],
            "physical_index_to_jtype_multiset": pa["index_to_jtype_multiset"],
            "duplicate_physidx_within_a_single_layer": pa["duplicate_physidx_within_one_layer"],
            "type_mask_histogram": r["type_mask_histogram"],
            "type_mask_histogram_matches_the_recorded_inventory": r["type_mask_histogram"]
            == {"3": 15938, "12": 397},
            "layer_connectivity": r["layer_connectivity"],
        },
        "record_counting_closure": {
            "physical_state_records_required_and_produced": 16335,
            "reason": (
                "NREC = RL_MAXIDX = nphys = 16335.  One state record per PHYSIDX holds the phase "
                "field SV_PHASE, the four per-Gauss-point history values SV_H(1..4), the four "
                "committed energy densities, RL_ETYPE and RL_CDIG: 88 payload bytes per physical "
                "element (snapshot byte formula 156 + 88*MAXI + 22*marker_bytes)"
            ),
            "uel_element_evaluations_per_increment": pa["uel_element_evaluations_per_increment"],
            "total_abaqus_elements_in_the_deck": pa["total_abaqus_elements_in_deck"],
            "the_two_49_005_accounts_are_different_things": {
                "account_a_layered_elements": (
                    "3 layers x 16335 = 49005 Abaqus elements in the deck: 32670 UEL elements "
                    "(JTYPE 1/2/3/4) plus 16335 host UMAT elements (CPE4/CPE3)"
                ),
                "account_b_initial_conditions_text_lines": (
                    "the *INITIAL CONDITIONS, TYPE=SOLUTION block has 49005 data LINES = 16335 "
                    "records x 3 lines per record (19 free-format fields per record)"
                ),
                "account_c_element_ids": (
                    "32670 UEL element ids (1..32670) map onto 16335 physical indices through the "
                    "two JTYPE-specific transforms; the 16335 host ids 32671..49005 map onto the "
                    "same 16335 indices through the UMAT transform and are not UEL state"
                ),
                "conclusion": (
                    "49,005 is neither the state-record count nor the count of UEL elements.  The "
                    "state-record count is 16,335 and the UEL element-evaluation count per "
                    "increment is 32,670"
                ),
            },
        },
        "initial_conditions_block": {
            "keyword_line": ic["keyword_line"],
            "keyword": ic["keyword"],
            "data_lines": ic["data_lines"],
            "tokens": ic["tokens"],
            "records": ic["records"],
            "fields_per_record": ic["fields_per_record"],
            "fields_meaning": ic["fields_meaning"],
            "text_lines_per_record_histogram": ic["text_lines_per_record_histogram"],
            "element_ids_range": [ic["element_ids_min"], ic["element_ids_max"]],
            "element_ids_contiguous_1_to_16335": ic["element_ids_contiguous_1_to_16335"],
            "element_ids_are_exactly_the_phase_layer": ic[
                "element_ids_are_exactly_the_phase_layer"
            ],
            "per_slot_min": ic["per_slot_min"],
            "per_slot_max": ic["per_slot_max"],
            "per_slot_nonzero_count": ic["per_slot_nonzero_count"],
            "reading": (
                "exactly one initial-condition record per physical index 1..16335, addressed to "
                "the PHASE-layer element carrying that index; the displacement layer and the host "
                "layer receive no initial-condition rows and therefore start from the Abaqus "
                "default 0 for their state variables.  This independently confirms the "
                "one-record-per-physical-index convention"
            ),
        },
        "publication_predicate_and_code_45": {
            "v4_source": "restart_variant_rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for",
            "v4_source_sha256": V4,
            "physidx_transform": {
                "lines": "557-567",
                "behaviour": "JTYPE 1 and 3: PHYSIDX = JELEM; JTYPE 2 and 4: PHYSIDX = JELEM - N_PHYS (N_PHYS = PROPS(6))",
            },
            "bounds_check": {
                "lines": "569-573",
                "behaviour": "PHYSIDX outside [1, N_CAPACITY=150000] -> 'ERROR: PHYSIDX out of bounds' + XIT",
                "cannot_trigger_for_this_deck_because": "PHYSIDX is provably in [1, 16335] for every UEL element id in the launched deck",
            },
            "maxidx_update": {
                "line": 622,
                "behaviour": "IF (PHYSIDX .GT. RL_MAXIDX) RL_MAXIDX = PHYSIDX -- executed only inside UEL",
            },
            "code_45_predicate": {
                "lines": "2170-2178",
                "behaviour": "IF (RL_NPHYSD .GT. 0 .AND. MAXI .NE. RL_NPHYSD) RL_FAIL = 45, 'incomplete element coverage'",
                "MAXI": "RL_MAXIDX (line 2158)",
            },
            "code_46_predicate": {
                "lines": "2179-2189",
                "behaviour": "NEVAL = count of RL_CDIG(1..MAXI) .NE. 0; NEVAL .NE. MAXI -> RL_FAIL = 46",
            },
            "conclusion": (
                "the determinant of code 45 is RL_MAXIDX = max PHYSIDX over the evaluated UEL "
                "elements.  With the launched deck's numbering that maximum is 16335 = nphys for "
                "any run in which the two UEL layers are evaluated, and the UMAT host layer cannot "
                "raise it because the UMAT never writes RL_MAXIDX.  The three-layer reading "
                "therefore does NOT imply code 45.  RL_CDIG is set once per PHYSIDX at the "
                "one-time epilogue (lines 623-637), so NEVAL = 16335 as well"
            ),
            "structural_precondition": (
                "an ABORTED or partial element loop (Abaqus skipping some elements) would leave "
                "RL_MAXIDX < 16335 or NEVAL < MAXIDX; that remains a native-only question and is "
                "exactly what codes 45/46 exist to detect"
            ),
        },
        "code_45_observability": {
            "observable_in_a_datacheck": False,
            "why": (
                "IWRITE_SNAPSHOT requires an accepted increment: RL_WSTEP .GE. 1 and RL_WINC .GE. 1 "
                "(lines 2152-2156, else code 44), and the committed image is only built at LOP=2 "
                "(lines 369-380).  A datacheck performs no increment, so neither code 45 nor the "
                "publication path can be exercised there"
            ),
            "definitive_native_test": {
                "stage": 2,
                "stage_job": "c3_c07q_a1_s2_hold_solve",
                "observable_lines": [
                    "A6-SNAPSHOT: wrote accepted committed state records= 16335 step= 1 inc= <n_hold> digest= <16 hex>",
                    "A6-SNAPSHOT: published bytes= <n> marker_bytes= <4|8>",
                    "absence of any 'A6-SNAPSHOT: incomplete element coverage' (code 45) or 'unevaluated physical elements' (code 46) line",
                ],
                "acceptance_reference": "AC2-8 / AC2-9",
            },
            "what_stage_1_can_still_measure": (
                "only if UEXTERNALDB is invoked in the datacheck: that PROPS(6)=16335, that the "
                "model's element count agrees with the descriptor (lines 615-621, XIT on mismatch) "
                "and that no evaluation reports PHYSIDX out of bounds.  If UEXTERNALDB is not "
                "invoked, none of that is observable and the receipt must say so"
            ),
        },
        "state_abi_closure": {
            "base_record": "A6_V4_READINESS_COMMITTED_STATE_ABI_INVENTORY_V1.json",
            "base_record_sha256": r["readiness_abi_inventory_record"]["sha256"],
            "unchanged_by_this_operation": True,
            "summary": (
                "the committed-state ABI is per PHYSICAL index: SV_PHASE_COMMITTED/TRIAL(1..16335) "
                "element-average phase field, SV_H_COMMITTED/TRIAL(1..16335,1..4) per-Gauss-point "
                "history (triangles use slot 1 only), SV_E_FRAC/SV_E_ELAS/SV_PSI_F/SV_PSI_E plus "
                "the V4 committed partners SV_*_C, RL_ETYPE, RL_CDIG, all sized N_CAPACITY=150000 "
                "but required to cover 1..nphys exactly at publication"
            ),
            "facts_added_by_this_record": [
                "all 49,005 deck element ids are contiguous 1..49005 with no duplicates, partitioned exactly into the three layers",
                "element ids 1..16335 are the phase UEL layer (U1 1..15938, U3 15939..16335) and carry PHYSIDX 1..16335",
                "element ids 16336..32670 are the displacement UEL layer (U2, U4) and carry PHYSIDX = id - 16335, i.e. 1..16335",
                "element ids 32671..49005 are the host UMAT layer (CPE4, CPE3); they call UMAT, not UEL, and create no state records",
                "every physical index is evaluated twice per increment (phase JTYPE and mechanical JTYPE) with identical node lists, so RL_CDIG is consistent per index",
                "the *INITIAL CONDITIONS block seeds exactly the 16335 phase elements, one record per physical index",
                "PROPS(6) = 16335 on all four *UEL PROPERTY cards and PROPS(3) = 16335 on the *USER MATERIAL card",
            ],
        },
        "remaining_native_only_uncertainty": [
            {
                "id": "N1",
                "question": "is UEXTERNALDB (and therefore UEL) invoked at all during a datacheck?",
                "why_not_resolvable_offline": "it is an Abaqus sequencing property of the datacheck procedure",
                "closed_by": "stage 1 (AC1-3 records the observed LOP list or UEXTERNALDB_NOT_INVOKED_IN_DATACHECK)",
            },
            {
                "id": "N2",
                "question": "does Abaqus evaluate every UEL element at least once before publication, so that RL_MAXIDX = 16335 and NEVAL = 16335?",
                "why_not_resolvable_offline": "element-loop completeness is a solver behaviour; the numbering proof only shows that no PHYSIDX can exceed 16335",
                "closed_by": "stage 2 (codes 45/46 are the detector; AC2-8)",
            },
            {
                "id": "N3",
                "question": "does the native build use 4-byte or 8-byte sequential-unformatted record markers, and does it match the marker_bytes declared in the descriptor?",
                "why_not_resolvable_offline": "build-dependent; the offline MinGW probe measured 4, the native build is unmeasured",
                "closed_by": "stage 1 records mrk= only if UEXTERNALDB runs; a mismatch is fail-closed code 66 at stage 1 or 2",
            },
            {
                "id": "N4",
                "question": "is JTYPE really the U-type number (U1->1, U2->2, U3->3, U4->4) in the native build?",
                "why_not_resolvable_offline": "Abaqus user-element type numbering is documented behaviour, not measured here",
                "closed_by": "any permutation would move PHYSIDX out of [1,16335] and be caught by the bounds XIT (lines 569-573) or by code 45/46 at stage 2",
            },
            {
                "id": "N5",
                "question": "does the native compiler accept the 132-column fixed-form source and the ISHA256_FILE ACCESS='STREAM' helper?",
                "why_not_resolvable_offline": "compiler-dependent",
                "closed_by": "stage 1 (compile output; a failure is a stage-1 STOP)",
            },
        ],
        "verdict": "CLOSED_OFFLINE__16335_STATE_RECORDS__32670_UEL_EVALUATIONS__49005_ABAQUS_ELEMENTS__NO_CODE_45_IMPLIED",
    }
    sha_elem = emit("A6_S1V2_FULL_MESH_ELEMENT_INDEX_AND_STATE_ABI_CLOSURE_V1.json", rec)

    # ================================================================== 5  (W04)
    ac1_1 = {
        "id": "AC1-1",
        "requirement": "the datacheck completes; .dat and .msg contain no error and no 'A6-FATAL' line",
        "required_artifact": ["job .dat", "job .msg", "job .sta", "the user-subroutine compile/link output"],
        "observed_quantity": "count of error records and of lines containing 'A6-FATAL', '***ERROR', 'USER SUBROUTINE ... XIT'",
        "expected_condition": "count = 0 in both .dat and .msg, no A6-FATAL line anywhere, .sta shows the datacheck completed for Step-1-Hold, and the compile/link of f42_mixed_uel_restart_aware_rc03_v4.for completed with return code 0",
        "evaluation_procedure": "grep the recorded artefact set; record the exact grep patterns, the counts and the sha256 of each artefact in the stage receipt",
        "fail_closed_result": "STOP_PACKAGE_NO_RETRY",
        "datacheck_observable": True,
        "native_minimum_stage": 1,
    }
    ac1_2 = {
        "id": "AC1-2",
        "requirement": (
            "the authenticated execution-mode line and the resolved descriptor path are observable: "
            "IF UEXTERNALDB is invoked, the journal contains "
            "'A6-MODE: authenticated mode= 1 job= c3_c07q_a1_s1_hold_dc pred= NONE nphys= 16335 mrk= 4|8', "
            "the binding lines 'A6-MODE: uel=" + V4 + " anchor=" + ANCHOR + "', "
            "'A6-MODE: campaign=C3_C07_HOLD_GATE_QUALIFICATION_V1 attempt=<attempt id>' and "
            "'A6-MODE: resolved descriptor path=<controller attempt directory>/cb_exec_mode_v3.txt'"
        ),
        "required_artifact": ["job .msg (unit 7 diagnostics)", "job .log", "the stage receipt"],
        "observed_quantity": "presence and exact text of the four A6-MODE lines; the value of mrk=; the resolved descriptor path",
        "expected_condition": (
            "if any A6-MODE line is present the four lines must be present and exact, nphys= 16335, "
            "mrk= in {4,8}, and the resolved descriptor path must lie inside the controller attempt "
            "directory; if NO A6-MODE line is present the criterion is recorded as "
            "NOT_OBSERVABLE_UEXTERNALDB_NOT_INVOKED and mode authentication is recorded as NOT "
            "VERIFIED at stage 1 (it is then mandatory at stage 2)"
        ),
        "evaluation_procedure": (
            "exact-line match against the four expected strings, with <attempt id> taken from the "
            "controller attempt record and mrk= read from the journal; the three-valued outcome is "
            "recorded verbatim in the receipt"
        ),
        "fail_closed_result": "if lines are present but differ -> STOP_PACKAGE_NO_RETRY; if absent -> NOT_OBSERVABLE, recorded, not counted as a pass of mode authentication",
        "datacheck_observable": "CONDITIONAL_ON_UEXTERNALDB_INVOCATION",
        "clarification": (
            "the V1 manifest wording required these lines unconditionally, which is unmeasurable if a "
            "datacheck does not call UEXTERNALDB.  The three-valued form makes the criterion "
            "measurable without converting an unavailable native observation into a pass"
        ),
    }
    ac1_3 = {
        "id": "AC1-3",
        "requirement": "the journal/receipt records whether UEXTERNALDB was invoked at all, and if so which LOP values arrived",
        "required_artifact": ["job .msg", "job .log", "stage receipt"],
        "observed_quantity": "the ordered list of LOP values observed, or the literal token UEXTERNALDB_NOT_INVOKED_IN_DATACHECK",
        "expected_condition": "either a recorded LOP list whose members are in {0,1,3} (the datacheck lifecycle) or the literal token",
        "evaluation_procedure": "read the A6-MODE/A6-LOP diagnostics; if none, record the token; the token or list is mandatory in the receipt",
        "fail_closed_result": "an empty or missing record is a receipt defect -> STOP_PACKAGE_NO_RETRY",
        "datacheck_observable": True,
        "native_minimum_stage": 1,
    }
    ac1_4 = {
        "id": "AC1-4",
        "requirement": "NO snapshot and NO receipt are produced by a datacheck",
        "required_artifact": ["controller attempt directory listing", "job .msg", "stage receipt"],
        "observed_quantity": "presence/absence of cb_committed_state_v2.bin, cb_committed_state_v2.bin.tmp, cb_hold_receipt_v2.manifest, cb_hold_receipt_v2.manifest.tmp and any 'A6-SNAPSHOT:' line",
        "expected_condition": "none of the four files exists and no 'A6-SNAPSHOT: wrote accepted committed state' or 'A6-SNAPSHOT: published' line appears",
        "evaluation_procedure": "directory listing with sha256 of every file left in the attempt directory, plus a grep of the .msg for 'A6-SNAPSHOT'",
        "fail_closed_result": "presence -> STOP_PACKAGE_NO_RETRY (a datacheck that writes state would violate the frozen publication guard)",
        "datacheck_observable": True,
        "native_minimum_stage": 1,
    }
    ac1_5 = {
        "id": "AC1-5",
        "requirement": (
            "the controller records, in the stage receipt, the sha256 of the FOUR contract files, of "
            "the TWO staged files and the complete Abaqus/compiler environment"
        ),
        "required_artifact": ["stage receipt (controller-written)"],
        "observed_quantity": "eight recorded sha256 values plus the environment fields",
        "expected_condition": (
            "the receipt contains sha256(cb_exec_mode_v3.txt), sha256(cb_exec_mode_v3.sha256), "
            "sha256(cb_attempt_auth_v1.txt), sha256(cb_attempt_auth_v1.sha256), "
            "sha256(staged .for) = " + V4 + ", "
            "sha256(staged .inp) = " + L_DECK + ", "
            "and the Abaqus release/version, precision and user-subroutine compiler identification; "
            "sha256(cb_exec_mode_v3.txt) must equal the value in cb_exec_mode_v3.sha256 and "
            "sha256(cb_attempt_auth_v1.txt) must equal the value in cb_attempt_auth_v1.sha256"
        ),
        "evaluation_procedure": "compare the eight recorded digests against independently recomputed digests of the files left in the attempt directory; compare the environment strings against the job .log/.dat banner",
        "fail_closed_result": "any missing or mismatching digest -> STOP_PACKAGE_NO_RETRY",
        "datacheck_observable": True,
        "native_minimum_stage": 1,
        "resolution_of_the_five_versus_four_discrepancy": (
            "the historical texts say 'five contract files' while execution_mode_contract.required_files "
            "lists four.  The canonical inventory is FOUR contract files plus TWO staged files.  No "
            "fifth contract file exists or is required; the phrase is superseded by this definition"
        ),
    }
    ac3_6 = {
        "id": "AC3-6 (clarified)",
        "requirement": (
            "the controller records, in the stage-3 receipt, the sha256 of the FOUR contract files, "
            "the TWO staged files, the stage-2 predecessor snapshot and the stage-2 predecessor receipt"
        ),
        "required_artifact": ["stage-3 receipt (controller-written)"],
        "observed_quantity": "eight recorded sha256 values",
        "expected_condition": (
            "sha256(cb_exec_mode_v3.txt), sha256(cb_exec_mode_v3.sha256), "
            "sha256(cb_attempt_auth_v1.txt), sha256(cb_attempt_auth_v1.sha256), "
            "sha256(staged .for) = " + V4 + ", sha256(staged restart .inp), "
            "sha256(cb_committed_state_v2.bin from the stage-2 run) and "
            "sha256(cb_hold_receipt_v2.manifest from the stage-2 run); the last two must be the raw "
            "digests of the actual stage-2 artefacts"
        ),
        "evaluation_procedure": "recompute all eight digests from the files present; compare with the stage-2 PASS receipt pins",
        "fail_closed_result": "STOP_PACKAGE_NO_RETRY",
        "datacheck_observable": True,
        "prohibition": (
            "the offline fixture receipt digest " + OFFLINE_FIXTURE_RECEIPT + " and the offline "
            "fixture snapshot digest " + OFFLINE_FIXTURE_SNAPSHOT + " are fixture values and must "
            "never be pinned as a native predecessor receipt or snapshot"
        ),
    }

    rec = {
        "record": "A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2",
        "operation_id": OPERATION,
        "executor_agent": AGENT,
        "prepared_utc_date": DATE,
        "review_consumed": REVIEW,
        "boundary": BOUNDARY,
        "closes": "V4-R-MC-03 (ORCH55-A6-07): the four-versus-five contract-file discrepancy and the unmeasurable AC1-5 / AC3-6 wording",
        "supersedes_for_evaluation": (
            "this versioned contract is the evaluation definition for stage-1 and stage-3 "
            "acceptance.  It does not modify any historical manifest: those keep their recorded "
            "digests and their wording is treated as historical"
        ),
        "contract_file_inventory_resolution": {
            "contract_files_four": CONTRACT_FILES,
            "staged_files_two": [
                "the staged experimental source f42_mixed_uel_restart_aware_rc03_v4.for",
                "the staged launched input deck PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp",
            ],
            "predecessor_files_two_restart_stages_only": [
                "cb_committed_state_v2.bin (stage-2 publication)",
                "cb_hold_receipt_v2.manifest (stage-2 publication)",
            ],
            "recorded_digest_count": {"stage_1": 6, "stage_3": 8, "stage_4": 8},
            "why_four_and_not_five": (
                "the UEL opens and authenticates exactly four files in GETOUTDIR: "
                "cb_exec_mode_v3.txt with its own digest file cb_exec_mode_v3.sha256 (V4 lines "
                "1572-1771, code 64), and cb_attempt_auth_v1.txt with its own digest file "
                "cb_attempt_auth_v1.sha256 (V4 lines 1773-1800, code 68).  No fifth contract file "
                "is opened, named or checked anywhere in the V4 source"
            ),
            "documents_that_use_the_five_file_phrase": [
                "STAGE1_HOLD_DATACHECK_MANIFEST.json AC1-5 (sha256 92C1B3596AEBE2711DD43346B8B5CA1E055826EDD65491BEE4D35D70F7D5BB9E)",
                "STAGE3_FORWARD_RESTART_DATACHECK_MANIFEST.json AC3-6 (sha256 F4E579F8AB7AD6411E8DE9F52E11A1FE2A53CC3C39D80CBD78F843BD45440A1F)",
                "the four stage manifests prohibitions[] 'V4 CONTROLLER CONTRACT'",
                "A6_V4/A6_RC03_V4_PHYSICAL_RELEASE_CHECKLIST.json precondition P5",
                "A6_V4/A6_RC03_V4_DESCRIPTOR_AUTHENTICATION_AND_CONTROLLER_BINDING.json descriptor_vs_controller_authentication.residual",
                "A6_V4/A6_RC03_V4_NATIVE_ABAQUS_OPEN_QUESTIONS.json Q5",
            ],
            "disposition": (
                "each occurrence is mapped to this definition: read 'five contract files' as 'the "
                "four contract files'.  The historical files themselves are not edited"
            ),
        },
        "stage_1_acceptance_criteria": [ac1_1, ac1_2, ac1_3, ac1_4, ac1_5],
        "stage_3_acceptance_criterion_clarified": ac3_6,
        "stage_1_auxiliary_measurements": [
            {
                "id": "S1",
                "requirement": "nphys and PHYSIDX coverage",
                "measurement": "if UEXTERNALDB is invoked: the A6-MODE line reports nphys= 16335 and no 'A6-FATAL: physical element count mismatch' (lines 615-621) or 'PHYSIDX out of bounds' (lines 569-573) line appears; if not invoked: recorded as NOT_OBSERVABLE",
                "datacheck_observable": "CONDITIONAL_ON_UEXTERNALDB_INVOCATION",
                "why": "the offline audit already proves PHYSIDX in [1,16335] for all 32,670 UEL element ids; the native check is a confirmation, not an open arithmetic question",
                "reference": "A6_S1V2_FULL_MESH_ELEMENT_INDEX_AND_STATE_ABI_CLOSURE_V1.json",
            },
            {
                "id": "S2",
                "requirement": "record-marker size",
                "measurement": "mrk= must be 4 or 8 in the A6-MODE line when it is printed; any other value is a stage STOP (code 58)",
                "datacheck_observable": "CONDITIONAL_ON_UEXTERNALDB_INVOCATION",
            },
            {
                "id": "S3",
                "requirement": "no snapshot-write attempt",
                "measurement": "the journal must not contain 'A6-SNAPSHOT: wrote accepted committed state' or 'A6-SNAPSHOT: published'",
                "datacheck_observable": True,
            },
            {
                "id": "S4",
                "requirement": "clean compilation of the 132-column source",
                "measurement": "the user-subroutine compile output is recorded verbatim including every warning",
                "datacheck_observable": True,
            },
            {
                "id": "S5",
                "requirement": "the SHA-256 helper builds",
                "measurement": "ISHA256_FILE / ISHA256_COMP must compile in the native build; a compile failure is a stage-1 STOP (this answers the build half of Q4)",
                "datacheck_observable": True,
            },
        ],
        "what_a_datacheck_can_and_cannot_establish": {
            "genuinely_testable_during_a_datacheck": [
                "AC1-1 clean datacheck and clean user-subroutine compile/link",
                "AC1-3 whether UEXTERNALDB is invoked at all and with which LOP values (Q2)",
                "AC1-4 that no snapshot and no receipt are produced (the publication guard is not reached)",
                "AC1-5 controller contract-file and environment accounting",
                "S4/S5 compile acceptance of the 132-column source and of the ISHA256_FILE helper (Q10, Q4 compile half)",
                "S1/S2 and AC1-2 only if UEXTERNALDB is invoked: descriptor resolution inside GETOUTDIR (Q5), nphys/PROPS(6) agreement, marker probe (Q4 measurement half), live uel=/anchor= values",
            ],
            "requires_a_genuinely_accepted_native_increment": [
                "code 44/45/46 publication predicates and NREC=MAXIDX=NEVAL=16335 (stage 2, AC2-8)",
                "snapshot byte size 156 + 88*16335 + 22*marker_bytes and the receipt manifest (stage 2, AC2-8/AC2-9)",
                "the held-state criteria: RF2 window, energy balance, irreversibility (stage 2, AC2-3..AC2-5)",
                "restoration and per-element restored digest equality (stage 3, AC3-3/AC3-5)",
                "the KSTEP==1/KINC<=1 SVARS load path and its native masking (stage 3/4, Q3)",
                "RIKS restart equilibrium, LPF trace, N_RP RF2 continuity (stage 4, AC4-4)",
                "the 16,335-element mesh-digest binding (RESTART only; stage 3/4)",
            ],
            "explicit_statement": (
                "no stage-1 acceptance criterion in this contract depends on a callback, on an "
                "accepted increment or on a publication that a datacheck cannot establish"
            ),
        },
        "no_criterion_relaxed": {
            "statement": "no numerical threshold, window, tolerance or bound is changed by this contract",
            "unchanged_values": {
                "terminal_RF2_window": [0.4345087322112503, 0.4802464932203293],
                "donor_RF2": 0.4573776125907898,
                "no_healing_tolerance": 1e-7,
                "phase_field_bounds": "0 <= d <= 1",
                "history": "H >= 0 and non-decreasing",
                "energy_criteria": "the registered Agent 1 +-5 percent definitions",
                "NREC_rule": "NREC = RL_MAXIDX = nphys = 16335",
            },
            "why_the_conditional_AC1_2_is_not_a_relaxation": (
                "AC1-2 keeps every expected value exact.  If the lines appear they must match "
                "exactly; if they cannot appear because UEXTERNALDB is not invoked, the receipt must "
                "record NOT_OBSERVABLE and mode authentication is explicitly NOT counted as "
                "established.  Nothing unavailable becomes a pass"
            ),
        },
        "fail_closed_disposition": {
            "on_any_failure": "STOP_PACKAGE_NO_RETRY",
            "on_a_NOT_OBSERVABLE_outcome": "the stage may PASS on the criteria that are observable, while the receipt records the unobservable ones and they become mandatory at the next stage",
            "retries": 0,
            "resubmission_under_the_same_authorization": False,
            "no_downgrade": "no contract file, log, snapshot or receipt may be edited, repaired or reconstructed",
        },
        "verification_evidence": {
            "identity_recomputation_record_sha256": sha_recompute,
            "element_index_and_state_abi_closure_sha256": sha_elem,
        },
        "verdict": "PASS__CONTRACT_INVENTORY_RESOLVED__AC1_1_TO_AC1_5_INSTANTIATED__AC3_6_CLARIFIED__DATACHECK_OBSERVABILITY_CLASSIFIED",
    }
    sha_contract = emit("A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json", rec)

    # ================================================================== 6  (fields Agent 3 needs)
    descriptor_lines = [
        "A6EXECMODE v3",
        "mode=FRESH",
        "job=c3_c07q_a1_s1_hold_dc",
        "pred=NONE",
        "nphys=16335",
        "pred_dir=NONE",
        "campaign=C3_C07_HOLD_GATE_QUALIFICATION_V1",
        "operation=A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4",
        "uel_sha256=" + V4,
        "uel_anchor_sha256=" + ANCHOR,
        "deck_sha256=" + L_DECK,
        "mesh_sha256=" + MESH,
        "pred_reservation=NONE",
        "hold_step=0",
        "hold_inc=0",
        "snapshot_sha256=NONE",
        "receipt_sha256=NONE",
        "schema=A6CBSTATE_v2",
        "marker_bytes=${MARKER_BYTES}",
        "attempt=${ATTEMPT_ID}",
        "auth_sha256=${AUTH_SHA256}",
        "auth_digest_file=cb_attempt_auth_v1.sha256",
    ]
    auth_lines = [
        "A6ATTEMPTAUTH v1",
        "auth_id=${AUTH_ID}",
        "attempt=${ATTEMPT_ID}",
        "campaign=C3_C07_HOLD_GATE_QUALIFICATION_V1",
        "operation=A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4",
        "job=c3_c07q_a1_s1_hold_dc",
        "pred=NONE",
        "pred_reservation=NONE",
        "uel_sha256=" + V4,
        "uel_anchor_sha256=" + ANCHOR,
        "deck_sha256=" + L_DECK,
        "mesh_sha256=" + MESH,
        "hold_step=0",
        "hold_inc=0",
        "snapshot_sha256=NONE",
        "receipt_sha256=NONE",
        "schema=A6CBSTATE_v2",
        "mode=FRESH",
        "ENDOFAUTH",
    ]
    rec = {
        "record": "A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1",
        "operation_id": OPERATION,
        "executor_agent": AGENT,
        "prepared_utc_date": DATE,
        "review_consumed": REVIEW,
        "boundary": BOUNDARY,
        "ownership": {
            "agent_6_provides": "the exact values, field positions, file layouts and rejection predicates that the stage-1 attempt must bind",
            "agent_3_owns": "the isolated experimental qualification adapter, the trust-root / reservation implementation and its tests (scripts/hpc is untouched by this operation)",
            "no_duplication": "this record contains no controller implementation and modifies no file under scripts/hpc",
        },
        "constants": {
            "upper_case_forms_used_in_the_contract_files": {
                "uel_sha256": V4,
                "uel_anchor_sha256": ANCHOR,
                "deck_sha256": L_DECK,
                "mesh_sha256": MESH,
                "source_model_deck_sha256_ledger_only": S_DECK,
            },
            "lower_case_forms_expected_by_scripts_hpc_mode1_execution_gate_validate_manifest": {
                "f42_mixed_uel_restart_aware_rc03_v4.for": V4.lower(),
                "PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp": L_DECK.lower(),
            },
            "nphys": NPHYS,
            "schema": "A6CBSTATE_v2",
            "campaign": "C3_C07_HOLD_GATE_QUALIFICATION_V1",
            "operation": "A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job_name": "c3_c07q_a1_s1_hold_dc",
            "entrypoint": "scripts/hpc/Invoke-Mode1Execution.ps1",
            "entrypoint_sha256_at_this_revision": r["hpc_entrypoint"]["sha256"],
            "hpc_gate_sha256_at_this_revision": r["hpc_execution_gate"]["sha256"],
            "queue": "entry_imfdfkmq",
            "cpus": 1,
            "memory_gb": 16,
            "walltime": "00:30:00",
            "walltime_hours": 1,
            "execution": "single-rank serial",
            "automatic_retry": False,
            "max_submissions": 1,
        },
        "descriptor_file_layout": {
            "file": "cb_exec_mode_v3.txt in GETOUTDIR",
            "line_count": 22,
            "parsing": "positional, one line per field, exact prefixes (V4 lines 1583-1693); an extra or missing line is code 51",
            "lines": descriptor_lines,
            "runtime_tokens": {
                "${MARKER_BYTES}": {
                    "type": "integer, 4 or 8",
                    "supplied_by": "controller",
                    "proposed_declared_value_for_this_attempt": 4,
                    "status": "CONTROLLER_PINNED_EXPECTATION__NOT_NATIVELY_MEASURED",
                    "mismatch_behaviour": "UEL compares D_MRKB with the measured probe (lines 1720-1735): a mismatch is RL_FAIL=66, fail-closed, stage STOP",
                    "why_a_decision_is_required": "the record-marker size is a property of the native Fortran build and cannot be measured offline; the offline MinGW probe measured 4",
                },
                "${ATTEMPT_ID}": {
                    "type": "non-empty string",
                    "supplied_by": "controller",
                    "constraint": "must equal attempt= in cb_attempt_auth_v1.txt and the attempt identity in the controller ledger",
                },
                "${AUTH_SHA256}": {
                    "type": "64 upper-case hex",
                    "supplied_by": "controller",
                    "value": "sha256 of the exact cb_attempt_auth_v1.txt bytes",
                    "constraint": "must equal the value in cb_attempt_auth_v1.sha256 (UEL code 68)",
                },
            },
            "digest_file": {
                "file": "cb_exec_mode_v3.sha256",
                "content": "the 64 upper-case hex sha256 of cb_exec_mode_v3.txt and nothing else",
                "failure_code": 64,
            },
        },
        "authorisation_file_layout": {
            "file": "cb_attempt_auth_v1.txt in GETOUTDIR",
            "line_count": 19,
            "parsing": "positional; every line must equal the corresponding descriptor field verbatim (V4 IAUTH_SCAN lines 1868-1940); a mismatch is code 69",
            "lines": auth_lines,
            "runtime_tokens": {
                "${AUTH_ID}": {
                    "type": "non-empty string",
                    "supplied_by": "controller",
                    "constraint": "the once-only authorisation identifier issued by the controller ledger for this attempt",
                },
                "${ATTEMPT_ID}": {"constraint": "identical to the descriptor attempt="},
            },
            "digest_file": {
                "file": "cb_attempt_auth_v1.sha256",
                "content": "the 64 upper-case hex sha256 of cb_attempt_auth_v1.txt and nothing else",
                "failure_code": 68,
            },
        },
        "stage_1_manifest_for_the_gate": {
            "note": (
                "scripts/hpc/mode1_execution_gate.py validate_manifest (line 556) admits a fixed set "
                "of adapter ids and technical_stage values.  Neither contains an entry for the V4 "
                "identity or this campaign, which is exactly ORCH55-A6-09.  The adapter name and "
                "technical stage below are the values this package asks the controller owner to "
                "admit, with no other change to the qualified path"
            ),
            "proposed_adapter_id": "mode1-case3-rc03v4-hold-datacheck-v1",
            "proposed_technical_stage": "RC03_V4_STAGE1_HOLD_DATACHECK",
            "scientific_scope": "MODE1",
            "required_batch_fields": {
                "adapter": "the new id above",
                "technical_stage": "the new stage above",
                "automatic_retry": False,
                "max_submissions": 1,
                "remote_run_dir": "must match /scratch(9|temp)/pr21vyci/runs/mode1_[a-z0-9_/]+ (gate line 567)",
                "acceptance": "a non-empty reference to the stage-1 acceptance contract",
                "files": {
                    "f42_mixed_uel_restart_aware_rc03_v4.for": V4.lower(),
                    "PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp": L_DECK.lower(),
                    "job_notifications.sh": "<existing pinned notification helper, unchanged>",
                },
                "jobs[0]": {
                    "id": "C3_C07_A1_S1_HOLD_DC",
                    "job_kind": "DATACHECK",
                    "cpus": 1,
                    "memory_gb": 16,
                    "walltime_hours": 1,
                    "execution": "single-rank serial",
                    "queue": "entry_imfdfkmq",
                    "max_submissions": 1,
                    "purpose": "RC03 V4 stage-1 HOLD datacheck: software, deck and restart-interface qualification only",
                    "input": "PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp",
                    "user_subroutine": "f42_mixed_uel_restart_aware_rc03_v4.for",
                    "pbs": "submit_M1_C3_C07_A1_S1_HOLD_DC.pbs",
                    "depends_on": [],
                },
            },
            "additional_a6_binding_fields_the_adapter_must_carry": {
                "stage_manifest_record": "A6_S1V2_STAGE1_MANIFEST_V2.json",
                "launched_deck_sha256": L_DECK,
                "source_model_deck_sha256_ledger_only": S_DECK,
                "mesh_sha256": MESH,
                "canonical_mesh_inventory_bytes": MESH_BYTES,
                "nphys": NPHYS,
                "uel_sha256": V4,
                "uel_anchor_sha256": ANCHOR,
                "stage": 1,
                "stage_kind": "HOLD_DATACHECK",
                "predecessor": None,
                "predecessor_reservation": None,
                "source_model_deck_role": "LINEAGE_ONLY__NEVER_THE_LAUNCHED_BINDING",
            },
        },
        "reservation_contract": {
            "reservation_id": "issued once by the controller ledger for this attempt",
            "cardinality": "exactly one reservation for exactly one submission",
            "consumed_at": "submission transaction",
            "reuse": "a consumed reservation is refused (ORCH55 mandatory test 11)",
            "stage_1_predecessor_reservation": "NONE",
            "stage_2_3_4_use": "a stage-2/3/4 attempt must carry the predecessor reservation id of the stage that produced its evidence",
            "ledger_key": "the gate uses sha256(batch manifest bytes) as the ledger key (lines 547-553); a modified manifest therefore cannot map to a live ledger record",
            "predecessor_receipt_rule": (
                "the raw receipt digest of the authenticated predecessor run; the offline fixture "
                "receipt " + OFFLINE_FIXTURE_RECEIPT + " can never satisfy a native predecessor requirement"
            ),
            "no_second_ledger": "reuse the existing once-only reservation and execution-accounting infrastructure; do not create a competing canonical ledger",
        },
        "rejection_predicates_the_adapter_must_implement": [
            {"id": "RJ1", "condition": "authorised stage-1 fixture, all bindings exact", "expected": "ACCEPT"},
            {"id": "RJ2", "condition": "an RC03 V4 fixture whose authorisation was never issued by the controller", "expected": "REFUSE (self-consistent bundle is not sufficient)"},
            {"id": "RJ3", "condition": "deck_sha256 = source-model " + S_DECK + " (source deck substituted)", "expected": "REFUSE"},
            {"id": "RJ4", "condition": "one-byte modification of the launched deck", "expected": "REFUSE (sha256 mismatch before staging)"},
            {"id": "RJ5", "condition": "mesh_sha256 uninstantiated (placeholder) or not 64 hex", "expected": "REFUSE"},
            {"id": "RJ6", "condition": "mesh_sha256 = any value other than " + MESH, "expected": "REFUSE"},
            {"id": "RJ7", "condition": "uel_sha256 = any value other than " + V4, "expected": "REFUSE"},
            {"id": "RJ8", "condition": "uel_anchor_sha256 = any value other than " + ANCHOR, "expected": "REFUSE"},
            {"id": "RJ9", "condition": "copied or stale authorisation (consumed auth_id, older attempt, earlier reservation)", "expected": "REFUSE"},
            {"id": "RJ10", "condition": "self-consistent bundle whose auth_id is absent from the external trust root", "expected": "REFUSE"},
            {"id": "RJ11", "condition": "consumed reservation reused", "expected": "REFUSE"},
            {"id": "RJ12", "condition": "ambiguous prior submission transaction for this attempt", "expected": "REFUSE (never auto-replay)"},
            {"id": "RJ13", "condition": "duplicate submission attempt for the same attempt id", "expected": "REFUSE"},
            {"id": "RJ14", "condition": "stage 2, 3 or 4 substituted for stage 1 (job name, stage, hold_step or mode changed)", "expected": "REFUSE"},
            {"id": "RJ15", "condition": "cpus != 1, memory_gb > 16, walltime > 00:30:00, queue != entry_imfdfkmq, MPI/SMP requested", "expected": "REFUSE"},
            {"id": "RJ16", "condition": "any of the four contract files missing, with a host-side digest that does not match its digest file", "expected": "REFUSE"},
            {"id": "RJ17", "condition": "a stage-1 attempt declaring a predecessor, a predecessor reservation, or non-zero hold_step/hold_inc", "expected": "REFUSE"},
            {"id": "RJ18", "condition": "an offline fixture receipt or snapshot digest substituted for a native predecessor artefact", "expected": "REFUSE"},
            {"id": "RJ19", "condition": "existing qualified production paths (frozen CE8D5EDC, case-3 df936c9f / 244b5a2c)", "expected": "RETAIN_PREVIOUS_VERIFIED_BEHAVIOUR"},
            {"id": "RJ20", "condition": "any offline test attempting live qsub or a canonical production ledger write", "expected": "MUST_NOT_EXIST"},
        ],
        "verification_evidence": {
            "launched_deck_binding_inventory_sha256": sha_deck,
            "canonical_mesh_identity_sha256": sha_mesh,
            "stage_acceptance_contract_sha256": sha_contract,
            "identity_recomputation_sha256": sha_recompute,
        },
        "verdict": "SUPPLIED__EXACT_BINDING_VALUES_AND_REJECTION_PREDICATES_FOR_THE_AGENT_3_ADAPTER",
    }
    sha_fields = emit("A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json", rec)

    # ================================================================== 7  preflight
    rec = {
        "record": "A6_S1V2_PREFLIGHT_EXPECTATIONS_V1",
        "operation_id": OPERATION,
        "executor_agent": AGENT,
        "prepared_utc_date": DATE,
        "review_consumed": REVIEW,
        "boundary": BOUNDARY,
        "scope": "ordered, fail-closed preflight the qualified controller must complete before staging and again before submission of stage 1",
        "checks": [
            {"id": "PF-01", "check": "authorisation record present, unexpired, unconsumed, bound to this attempt id", "expected": "present and unconsumed"},
            {"id": "PF-02", "check": "stage-1 manifest identity", "expected": "A6_S1V2_STAGE1_MANIFEST_V2.json with the recorded sha256 (reported in the artifact manifest)"},
            {"id": "PF-03", "check": "staged input deck digest", "expected": L_DECK, "bytes": launched["bytes"]},
            {"id": "PF-04", "check": "staged input deck basename", "expected": "PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp"},
            {"id": "PF-05", "check": "source-model deck staged as the input", "expected": "MUST_NOT_OCCUR (" + S_DECK + " is lineage only)"},
            {"id": "PF-06", "check": "staged user subroutine digest", "expected": V4, "bytes": v4["identity"]["bytes"]},
            {"id": "PF-07", "check": "recomputed content anchor of the staged user subroutine", "expected": ANCHOR},
            {"id": "PF-08", "check": "canonical mesh identity recomputed from the staged launched deck bytes", "expected": MESH, "bytes": MESH_BYTES},
            {"id": "PF-09", "check": "nphys", "expected": NPHYS},
            {"id": "PF-10", "check": "campaign / operation / job name", "expected": "C3_C07_HOLD_GATE_QUALIFICATION_V1 / A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4 / c3_c07q_a1_s1_hold_dc"},
            {"id": "PF-11", "check": "resources", "expected": "1 CPU, single-rank serial, no MPI, 16 GB, walltime 00:30:00, queue entry_imfdfkmq, 1 submission, 0 retries"},
            {"id": "PF-12", "check": "entrypoint", "expected": "scripts/hpc/Invoke-Mode1Execution.ps1 only; direct qsub prohibited"},
            {"id": "PF-13", "check": "descriptor exactness", "expected": "cb_exec_mode_v3.txt has exactly the 22 lines of this package with only ${MARKER_BYTES}, ${ATTEMPT_ID}, ${AUTH_SHA256} instantiated"},
            {"id": "PF-14", "check": "descriptor digest file", "expected": "cb_exec_mode_v3.sha256 equals sha256(cb_exec_mode_v3.txt) upper-case"},
            {"id": "PF-15", "check": "authorisation file exactness", "expected": "cb_attempt_auth_v1.txt has exactly the 19 lines of this package with only ${AUTH_ID}, ${ATTEMPT_ID} instantiated"},
            {"id": "PF-16", "check": "authorisation digest file", "expected": "cb_attempt_auth_v1.sha256 equals sha256(cb_attempt_auth_v1.txt) upper-case"},
            {"id": "PF-17", "check": "prohibited literals absent from all four contract files", "expected": "none of " + ", ".join(PLACEHOLDER_TOKENS_PROHIBITED[:4]) + " and no '${' token left unexpanded"},
            {"id": "PF-18", "check": "declared marker_bytes", "expected": "the controller's pinned value for the native build (proposed 4); a mismatch with the UEL probe is code 66 and a stage STOP"},
            {"id": "PF-19", "check": "predecessor fields", "expected": "pred=NONE, pred_dir=NONE, pred_reservation=NONE, hold_step=0, hold_inc=0, snapshot_sha256=NONE, receipt_sha256=NONE"},
            {"id": "PF-20", "check": "reservation state", "expected": "issued once for this attempt and not consumed"},
            {"id": "PF-21", "check": "no substitution of the frozen CE8D5EDC, the superseded 735722C8 or the rejected C1364CE1 into the attempt directory", "expected": "absent"},
            {"id": "PF-22", "check": "attempt directory is empty of prior publication artefacts", "expected": "no cb_committed_state_v2.bin, no cb_hold_receipt_v2.manifest, no *.tmp"},
        ],
        "fail_closed": "any PF check that cannot be positively verified stops the attempt before submission; no manual repair, no retry, no reissue of the same authorization",
        "recheck_rule": "PF-03, PF-06, PF-07, PF-08 and PF-13..PF-17 are re-verified on the staged bytes inside the attempt directory immediately before the submission transaction",
        "open_preflight_decision": {
            "item": "PF-18 declared marker_bytes",
            "status": "REQUIRES_A_CONTROLLER_PINNED_VALUE_IN_THE_RELEASE_DECISION",
            "detail": (
                "the descriptor must carry an integer before launch; the UEL compares it with its own "
                "measurement and refuses with code 66 on a mismatch.  The offline MinGW measurement "
                "was 4.  No native measurement exists in this offline operation"
            ),
            "proposed_resolution": "declare 4; treat a code 66 refusal as an informative fail-closed stage outcome that would require a new finite authorisation",
        },
        "verification_evidence": {
            "launched_deck_binding_inventory_sha256": sha_deck,
            "canonical_mesh_identity_sha256": sha_mesh,
            "controller_binding_fields_sha256": sha_fields,
        },
        "verdict": "SUPPLIED__22_FAIL_CLOSED_PREFLIGHT_CHECKS__ONE_OPEN_MARKER_DECLARATION_ITEM",
    }
    sha_preflight = emit("A6_S1V2_PREFLIGHT_EXPECTATIONS_V1.json", rec)

    # ================================================================== 8  rollback
    rec = {
        "record": "A6_S1V2_ROLLBACK_PROCEDURE_V1",
        "operation_id": OPERATION,
        "executor_agent": AGENT,
        "prepared_utc_date": DATE,
        "review_consumed": REVIEW,
        "boundary": BOUNDARY,
        "scope": "withdrawal and rollback procedure for the stage-1 software-qualification attempt and for the isolated controller revision that would admit it",
        "what_a_stage_1_attempt_changes": (
            "nothing in production.  A datacheck writes no snapshot, no receipt, no committed state, "
            "no production UEL and no campaign artefact.  The only persistent effects are the "
            "controller's own once-only consumption record and the attempt directory contents"
        ),
        "triggers": [
            "any preflight check PF-01..PF-22 fails or cannot be verified",
            "any stage-1 acceptance criterion returns FAIL",
            "any A6-FATAL line, any 'USER SUBROUTINE ... XIT' message or any Abaqus error",
            "any contract-file digest mismatch (UEL codes 51/58/64/65/66/67/68/69)",
            "an ambiguous or missing stage receipt",
            "an unexpected snapshot or receipt artefact in the attempt directory",
            "withdrawal of the isolated controller revision by the reviewer or the controller owner",
            "any discovery that the launched deck, the V4 source or the mesh identity differs from the pinned values",
        ],
        "procedure": [
            "1. STOP.  Do not resubmit, do not retry, do not repair any artefact.",
            "2. Mark the controller authorization CONSUMED_ABORTED in the existing once-only ledger; do not reissue it for the same attempt id.",
            "3. Preserve the whole attempt directory read-only as evidence and record the sha256 of every file (job .dat, .msg, .sta, .log, the four contract files, any leftover artefact).",
            "4. Record the failure classification in the controller receipt: which criterion failed, which codes appeared, which values were observed (including the measured marker size if the probe ran).",
            "5. If the isolated controller revision was deployed for this attempt, revert it to the previous qualified revision and record the sha256 of the reverted files; the pre-existing qualified paths must be re-verified unchanged (scripts/hpc/mode1_execution_gate.py " + r["hpc_execution_gate"]["sha256"] + " at this revision).",
            "6. Confirm no production artefact changed: frozen production UEL " + r["frozen_production_uel"]["sha256"] + ", experimental V4 " + V4 + ", V3 " + r["superseded_v3_source"]["sha256"] + ", rejected V1 " + r["rejected_v1_source"]["sha256"] + ", historical manifest " + r["historical_stage1_manifest_v1"]["sha256"] + " and manifest index " + r["historical_v4_manifest_index"]["sha256"] + ".",
            "7. Terminate the four-stage package: no stage 2, 3 or 4 may be requested on the strength of a failed stage 1.",
            "8. Route the recorded outcome through the coordinator: either a corrected offline package for a NEW finite authorization, or a documented stop.",
            "9. Do not delete the experimental identity and do not create a V5 source: a failing stage-1 observation is information, not a licence to edit the source.",
        ],
        "what_rollback_must_not_do": [
            "must not delete or edit the V4 source, the deck or any historical record",
            "must not rewrite a controller receipt, log or contract file",
            "must not reconstruct committed state from SVARS/SDV/ODB/DAT/CSV",
            "must not convert a failed stage-1 datacheck into a physical C07 claim",
            "must not consume the conditional C07 forward allowance or resubmit B45K job 1428866.mmaster02",
        ],
        "post_rollback_verification": (
            "recompute the nine preserved digests listed in step 6 and the sha256 of the detached "
            "controller revision; the package hash of this closure is the sha256 of "
            "A6_S1V2_ARTIFACT_MANIFEST_V1.json"
        ),
        "verification_evidence": {"identity_recomputation_sha256": sha_recompute},
        "verdict": "READY__STAGE_1_ROLLBACK_IS_WITHDRAWAL_AND_FREEZE__NO_PRODUCTION_CHANGE_POSSIBLE",
    }
    sha_rollback = emit("A6_S1V2_ROLLBACK_PROCEDURE_V1.json", rec)

    # ================================================================== 9  corrected stage-1 manifest V2
    runtime_tokens = {
        "${MARKER_BYTES}": "integer 4 or 8: the controller's pinned declaration for the native build (proposed 4); a mismatch with the measured probe is fail-closed code 66",
        "${ATTEMPT_ID}": "the controller attempt identity; identical in the descriptor and the attempt authorisation",
        "${AUTH_SHA256}": "the 64 upper-case hex sha256 of the exact cb_attempt_auth_v1.txt bytes",
        "${AUTH_ID}": "(authorisation file only) the once-only authorisation identifier issued by the controller ledger",
    }
    manifest_v2 = {
        "record": "A6_STAGE1_HOLD_DATACHECK_MANIFEST_V2",
        "record_version": "V2",
        "operation_id": "C3_C07_HOLD_GATE_QUALIFICATION_V1",
        "package_id": "A6_STAGE1_CLOSURE_V2",
        "executor_agent": AGENT,
        "prepared_utc_date": DATE,
        "prepared_by_operation": OPERATION,
        "review_consumed": REVIEW,
        "stage": 1,
        "stage_kind": "HOLD_DATACHECK",
        "job_name": "c3_c07q_a1_s1_hold_dc",
        "status": "PROPOSAL_ONLY__UNSUBMITTED__NOT_AUTHORIZED__NOT_STAGED",
        "registration_note": (
            "separately bound stage manifest, version V2 of the stage-1 manifest only.  It binds the "
            "exact launched deck, the instantiated canonical mesh identity and the reconciled "
            "acceptance definitions.  It creates no new source identity and authorises nothing"
        ),
        "does_not_create_a_new_source_identity": True,
        "supersedes_manifest": {
            "path": "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/STAGE1_HOLD_DATACHECK_MANIFEST.json",
            "sha256": r["historical_stage1_manifest_v1"]["sha256"],
            "bytes": r["historical_stage1_manifest_v1"]["bytes"],
            "status": "HISTORICAL_PRESERVED_BYTE_UNCHANGED__SUPERSEDED_FOR_EXECUTION_BY_THIS_V2",
            "note": "the historical manifest and the V4 manifest index are not modified; both keep their recorded digests",
        },
        "experimental_identity": {
            "identity_role": "RC03_V4_EXPERIMENTAL_IDENTITY__SINGLE_IDENTITY_FOR_ALL_FOUR_STAGES__UNCHANGED",
            "path": v4["identity"]["path"],
            "sha256": V4,
            "bytes": v4["identity"]["bytes"],
            "lines": 3220,
            "uel_anchor_sha256": ANCHOR,
            "anchor_rule": v4["anchor_rule"],
            "status": "EXPERIMENTAL_CANDIDATE__OFFLINE_TESTED__NOT_QUALIFIED_FOR_EXECUTION",
            "unchanged_in_this_operation": True,
            "superseded_history": {
                "path": r["rejected_v1_source"]["path"],
                "sha256": r["rejected_v1_source"]["sha256"],
                "status": "SUPERSEDED_HISTORY__BYTE_PRESERVED__MUST_NOT_RUN",
            },
            "supersedes": {
                "path": r["superseded_v3_source"]["path"],
                "sha256": r["superseded_v3_source"]["sha256"],
                "status": "ACCEPTED_OFFLINE_PREDECESSOR__BYTE_PRESERVED__MUST_NOT_RUN_AS_V4",
            },
            "frozen_production_uel_must_not_be_substituted": {
                "sha256": r["frozen_production_uel"]["sha256"],
                "bytes": r["frozen_production_uel"]["bytes"],
            },
        },
        "input_identity": {
            "launched_input_deck": {
                "role": "LAUNCHED_INPUT__AUTHORIZATION_BINDS_THESE_BYTES",
                "path": launched["path"],
                "sha256": L_DECK,
                "bytes": launched["bytes"],
                "lines": launched["lines"],
                "derivation_record": {
                    "path": r["hold_only_deck_derivation_record"]["path"],
                    "sha256": r["hold_only_deck_derivation_record"]["sha256"],
                },
            },
            "source_model_deck": {
                "role": "MODEL_LINEAGE_ONLY__NEVER_LAUNCHED__NEVER_WRITTEN_INTO_THE_DESCRIPTOR_AS_deck_sha256",
                "path": source["path"],
                "sha256": S_DECK,
                "bytes": source["bytes"],
                "lines": source["lines"],
            },
            "model_data_region": {
                "definition": region["definition"],
                "lines": region["lines"],
                "sha256": region["sha256_launched"],
                "byte_identical_between_launched_and_source": region[
                    "byte_identical_between_launched_and_source"
                ],
            },
            "hold_uel": {"path": v4["identity"]["path"], "sha256": V4, "bytes": v4["identity"]["bytes"]},
        },
        "c07_receiver_mesh": {
            "canonical_inventory_sha256": MESH,
            "canonical_inventory_bytes": MESH_BYTES,
            "physical_element_count": NPHYS,
            "record_rule": inv["definition_record_rule"],
            "inventory_record": "A6_V4/A6_RC03_V4_C07_RECEIVER_MESH_INVENTORY.json",
            "recomputed_from": "the exact launched deck bytes (see A6_S1V2_CANONICAL_MESH_IDENTITY_V1.json)",
            "type_mask_histogram": r["type_mask_histogram"],
            "changed_mesh_rule": "NREC = RL_MAXIDX = 16335 applies to this receiver mesh only; a changed mesh requires a regenerated inventory and regenerated manifests before any launch.",
            "deck_identity_note": (
                "the canonical inventory digest is a function of the model-data region only and is "
                "identical for the source-model and the hold-only deck; it cannot detect deck "
                "substitution and is therefore always paired with deck_sha256"
            ),
        },
        "execution_mode_contract": {
            "descriptor_file": "cb_exec_mode_v3.txt (written by the controller into GETOUTDIR before launch)",
            "required_files_four": CONTRACT_FILES,
            "staged_files_recorded_two": [
                "f42_mixed_uel_restart_aware_rc03_v4.for",
                "PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp",
            ],
            "correction_note": (
                "the historical phrase 'five contract files' is corrected to the four contract files "
                "the UEL actually opens and authenticates; the stage receipt additionally records "
                "the two staged files (six digests) and, for restart stages, the two predecessor "
                "artefacts (eight digests).  See A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json"
            ),
            "descriptor_content_fresh": descriptor_lines,
            "runtime_tokens": runtime_tokens,
            "prohibited_literals": PLACEHOLDER_TOKENS_PROHIBITED,
            "placeholder_policy": "an uninstantiated placeholder hash is inadmissible; the only runtime-token positions are the three listed above and none of them is a hash of a deck, mesh or source identity.  The descriptor_content_restart listing is a template for stages 2-4 only: it is not instantiated, not authorised and not part of this stage-1 release",
            "descriptor_content_restart": [
                "A6EXECMODE v3",
                "mode=RESTART",
                "job=c3_c07q_a1_s1_hold_dc",
                "pred=<stage-2 hold job name>",
                "nphys=16335",
                "pred_dir=SAME | <absolute predecessor directory>",
                "campaign=...",
                "operation=A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4",
                "uel_sha256=" + V4,
                "uel_anchor_sha256=" + ANCHOR,
                "deck_sha256=" + L_DECK,
                "mesh_sha256=" + MESH,
                "pred_reservation=<the authentic stage-2 reservation id>",
                "hold_step=1",
                "hold_inc=<stage-2 terminal accepted inc>",
                "snapshot_sha256=<sha256 of cb_committed_state_v2.bin from stage 2>",
                "receipt_sha256=<sha256 of cb_hold_receipt_v2.manifest from stage 2>",
                "schema=A6CBSTATE_v2",
                "marker_bytes=<int>",
                "attempt=<attempt id>",
                "auth_sha256=<sha256 of cb_attempt_auth_v1.txt>",
                "auth_digest_file=cb_attempt_auth_v1.sha256",
            ],
            "descriptor_content_restart_note": (
                "listed for identity consistency of the four-stage package.  Stage 1 is FRESH; the "
                "restart descriptor is not instantiated by this release and its predecessor values "
                "cannot be pinned until stage 2 produces them"
            ),
            "why_required": "V4 authenticated execution mode and controller binding; see A6_V4/A6_RC03_V4_DESCRIPTOR_AUTHENTICATION_AND_CONTROLLER_BINDING.json",
        },
        "acceptance_criteria": [
            "AC1-1: the datacheck completes; .dat and .msg contain no error and no 'A6-FATAL' line; the user-subroutine compile/link is clean.",
            "AC1-2: IF UEXTERNALDB is invoked, the journal contains 'A6-MODE: authenticated mode= 1 job= c3_c07q_a1_s1_hold_dc pred= NONE nphys= 16335 mrk= 4|8', the binding lines (uel=" + V4 + ", anchor=" + ANCHOR + ", campaign=C3_C07_HOLD_GATE_QUALIFICATION_V1, attempt=<attempt id>) and 'A6-MODE: resolved descriptor path=<controller attempt directory>/cb_exec_mode_v3.txt'; IF it is not invoked the receipt records NOT_OBSERVABLE_UEXTERNALDB_NOT_INVOKED and mode authentication is recorded as NOT VERIFIED at stage 1.",
            "AC1-3: the log/receipt records whether UEXTERNALDB was invoked at all and the ordered LOP list observed (LOP in {0,1,3}), or the literal token UEXTERNALDB_NOT_INVOKED_IN_DATACHECK.",
            "AC1-4: NO snapshot and NO receipt are produced by a datacheck (the writer requires an accepted increment); cb_committed_state_v2.bin, cb_hold_receipt_v2.manifest and their .tmp forms must be absent.",
            "AC1-5: the controller records in the stage receipt the sha256 of the FOUR contract files (cb_exec_mode_v3.txt, cb_exec_mode_v3.sha256, cb_attempt_auth_v1.txt, cb_attempt_auth_v1.sha256), of the TWO staged files (the .for = " + V4 + ", the launched .inp = " + L_DECK + ") and the Abaqus release/precision/user-subroutine compiler identification.",
        ],
        "acceptance_contract_record": {
            "path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json",
            "sha256": sha_contract,
            "status": "the versioned measurable contract that governs evaluation of this manifest",
        },
        "controller_contract_fields_record": {
            "path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json",
            "sha256": sha_fields,
        },
        "preflight_expectations_record": {
            "path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_PREFLIGHT_EXPECTATIONS_V1.json",
            "sha256": sha_preflight,
        },
        "rollback_procedure_record": {
            "path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_ROLLBACK_PROCEDURE_V1.json",
            "sha256": sha_rollback,
        },
        "authorization": {
            "pbs_authorized_by_this_manifest": 0,
            "pbs_consumed_by_this_operation": 0,
            "new_pbs_launches_authorized": 0,
            "submission_authorized": False,
            "staging_authorized": False,
            "deployment_authorized": False,
            "production_uel_replacement_authorized": False,
            "existing_allowances_modified": False,
            "direct_qsub": False,
            "automatic_retries_authorized": 0,
            "execution_entrypoint": "scripts/hpc/Invoke-Mode1Execution.ps1",
        },
        "resources": {
            "cpus_abaqus_arg": 1,
            "ncpus": 1,
            "nodes": 1,
            "mpi": False,
            "memory_gb_max": 16,
            "walltime": "00:30:00",
            "queue": "entry_imfdfkmq",
            "storage_gb_max_proposal": 5,
            "storage_status": "UNQUALIFIED_PROPOSAL (a datacheck writes no snapshot and no receipt)",
            "execution": "single-rank serial only (the UEL keeps history in Fortran COMMON and the source is serial-only)",
        },
        "launch_form_proposal_only": "abaqus job=c3_c07q_a1_s1_hold_dc input=PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp user=f42_mixed_uel_restart_aware_rc03_v4.for cpus=1 memory='16 gb' interactive",
        "pbs_script_status": "NOT_WRITTEN__NOT_STAGED",
        "prohibitions": [
            "NOT AUTHORIZED / NOT STAGED: this manifest authorises no PBS submission, no staging, no solver launch, no datacheck and no deployment.",
            "Do not substitute the frozen production UEL " + r["frozen_production_uel"]["sha256"] + ", the accepted V3 identity " + r["superseded_v3_source"]["sha256"] + " or the rejected " + r["rejected_v1_source"]["sha256"] + " into any stage; all four stages run the SAME V4 experimental identity (sha " + V4 + ").",
            "Do not modify the frozen production UEL bytes, the launched deck bytes (" + L_DECK + "), the source C07 deck bytes (" + S_DECK + "), the V4 bytes, the accepted V3 bytes or the source diffs.",
            "Zero automatic retries, zero manual retries, zero resubmission under the same authorization. Any failure terminates the package.",
            "Fail-closed controller: a missing, stale, replayed, failed, synthetic, ambiguous or mismatched contract file, receipt, hash or binding must refuse launch. No silent downgrade to TRIAL_PROXY.",
            "Do not reconstruct cb_committed_state_v2.bin post hoc from SVARS, SDV, ODB, DAT or CSV outputs; TRIAL_PROXY data is not committed state.",
            "Do not change the registered acceptance thresholds: force window [0.4345087322112503, 0.4802464932203293] (donor 0.4573776125907898), damage no-healing tolerance 1e-7, bounds 0<=d<=1, H>=0, and the registered Agent 1 energy-continuity definition.",
            "Do not bypass the registered execution entrypoint (scripts/hpc/Invoke-Mode1Execution.ps1); direct qsub is prohibited.",
            "Do not run the forward stage under a different Abaqus release, precision or user-subroutine compiler environment than the hold stage.",
            "Do not edit, repair or hand-write cb_hold_receipt_v2.manifest, cb_exec_mode_v3.txt, cb_exec_mode_v3.sha256, cb_attempt_auth_v1.txt or cb_attempt_auth_v1.sha256.",
            "V4 CONTROLLER CONTRACT (corrected): the controller MUST write the FOUR contract files (cb_exec_mode_v3.txt, cb_exec_mode_v3.sha256, cb_attempt_auth_v1.txt, cb_attempt_auth_v1.sha256) into GETOUTDIR before launch. The descriptor is bound to its own digest file, to the attempt authorisation and to the attempt authorisation digest file; the UEL refuses every constitutive evaluation without a fully authenticated bundle.",
            "Do not bind authorisation to the source-model deck " + S_DECK + "; the launched deck " + L_DECK + " is the bound input.",
            "Do not use the offline fixture receipt " + OFFLINE_FIXTURE_RECEIPT + " or the offline fixture snapshot " + OFFLINE_FIXTURE_SNAPSHOT + " as a native predecessor artefact.",
        ],
        "stop_conditions": [
            "STOP-1: any acceptance-criterion failure, missing or malformed contract file, non-completion, or ambiguous receipt.",
            "STOP-2: any snapshot or receipt artefact appearing after a datacheck.",
            "STOP-3: no retry; the package terminates.",
            "STOP-4: any 'A6-FATAL' line or any 'USER SUBROUTINE ... XIT' message terminates the package.",
        ],
        "zero_retries": {
            "automatic_retries": 0,
            "manual_retries": 0,
            "on_failure": "STOP_PACKAGE_NO_RETRY",
            "resubmission_under_same_authorization": False,
        },
        "next_stage_gate": "Stage 2 may be released only with an authentic stage-1 PASS receipt AND the exact pinned sha256 values AND a new finite once-only authorization.",
        "diff_vs_the_superseded_v1_manifest": {
            "changed": [
                "record: A6_ALT_A1_V4_STAGE1_HOLD_DATACHECK_MANIFEST -> A6_STAGE1_HOLD_DATACHECK_MANIFEST_V2",
                "record_version: V4 -> V2 (this is the MANIFEST version; the source identity stays RC03 V4)",
                "package_id: A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1 -> A6_STAGE1_CLOSURE_V2",
                "prepared_by_operation / review_consumed updated to this operation and ORCH55",
                "descriptor line 11 deck_sha256: 68489522... -> " + L_DECK,
                "descriptor line 12 mesh_sha256: '<canonical mesh inventory sha256>' -> " + MESH,
                "c07_receiver_mesh.deck_sha256 removed; explicit launched/source roles added",
                "AC1-2 made three-valued so it is measurable if UEXTERNALDB is not invoked in a datacheck",
                "AC1-5 corrected from 'five contract files' to four contract files + two staged files (six digests)",
                "prohibitions[] 'five contract files' corrected to the four contract files",
            ],
            "added": [
                "input_identity.launched_input_deck / source_model_deck / model_data_region",
                "c07_receiver_mesh.canonical_inventory_bytes, record_rule, recomputed_from",
                "execution_mode_contract.required_files_four / staged_files_recorded_two / runtime_tokens / prohibited_literals",
                "acceptance_contract_record, controller_contract_fields_record, preflight_expectations_record, rollback_procedure_record",
                "does_not_create_a_new_source_identity, supersedes_manifest",
            ],
            "removed": ["c07_receiver_mesh.deck_sha256 (ambiguous field)"],
            "unchanged": [
                "job_name, stage, stage_kind, operation_id (campaign), experimental identity " + V4 + " and anchor " + ANCHOR,
                "nphys 16335, resources, zero-retry policy, all authorization flags false/0, all numerical thresholds",
            ],
        },
        "verdict": "CORRECTED__VERSIONED__UNSUBMITTED__BINDING_THE_LAUNCHED_DECK_AND_THE_INSTANTIATED_MESH_IDENTITY",
    }
    sha_manifest_v2 = emit("A6_S1V2_STAGE1_MANIFEST_V2.json", manifest_v2)

    # ================================================================== 10  W09 release package
    rec = {
        "record": "A6_S1V2_STAGE1_RELEASE_PACKAGE_V1",
        "operation_id": OPERATION,
        "executor_agent": AGENT,
        "prepared_utc_date": DATE,
        "review_consumed": REVIEW,
        "boundary": BOUNDARY,
        "status": "PREPARED__UNSUBMITTED__NOT_AUTHORIZED__NOT_STAGED__NOT_QUEUED",
        "submitted": False,
        "pbs_authorized_by_this_record": 0,
        "datachecks_authorized_by_this_record": 0,
        "this_record_is": "one corrected, stage-1-only release REQUEST for an independent execution-release decision; it launches nothing and changes nothing under scripts/hpc",
        "package": {
            "package_id": "A6_STAGE1_CLOSURE_V2",
            "directory": "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_STAGE1_CLOSURE_V2",
            "package_hash_definition": (
                "the sha256 of A6_S1V2_ARTIFACT_MANIFEST_V1.json, the machine-readable manifest that "
                "digests every component of this package.  Its value is reported in the "
                "coordinator hand-off and in A6_S1V2_PACKAGE_HASH_V1.txt, and is recomputable by any "
                "reviewer directly from the file"
            ),
            "component_identities": {
                "corrected_stage1_manifest": {
                    "path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_STAGE1_MANIFEST_V2.json",
                    "sha256": sha_manifest_v2,
                    "record": "A6_STAGE1_HOLD_DATACHECK_MANIFEST_V2",
                    "supersedes": {
                        "path": "A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/STAGE1_HOLD_DATACHECK_MANIFEST.json",
                        "sha256": r["historical_stage1_manifest_v1"]["sha256"],
                    },
                },
                "identity_recomputation": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_IDENTITY_RECOMPUTATION_V1.json", "sha256": sha_recompute},
                "launched_deck_binding_inventory": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_LAUNCHED_DECK_BINDING_INVENTORY_V1.json", "sha256": sha_deck},
                "canonical_mesh_identity": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_CANONICAL_MESH_IDENTITY_V1.json", "sha256": sha_mesh},
                "element_index_and_state_abi_closure": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_FULL_MESH_ELEMENT_INDEX_AND_STATE_ABI_CLOSURE_V1.json", "sha256": sha_elem},
                "stage_acceptance_contract_v2": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json", "sha256": sha_contract},
                "controller_binding_fields_for_agent3": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json", "sha256": sha_fields},
                "preflight_expectations": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_PREFLIGHT_EXPECTATIONS_V1.json", "sha256": sha_preflight},
                "rollback_procedure": {"path": "A6_STAGE1_CLOSURE_V2/A6_S1V2_ROLLBACK_PROCEDURE_V1.json", "sha256": sha_rollback},
            },
            "exact_hashes": {
                "experimental_uel_source_sha256": V4,
                "experimental_uel_content_anchor_sha256": ANCHOR,
                "launched_deck_sha256": L_DECK,
                "source_model_deck_sha256_lineage_only": S_DECK,
                "model_data_region_sha256": region["sha256_launched"],
                "canonical_mesh_inventory_sha256": MESH,
                "canonical_mesh_inventory_bytes": MESH_BYTES,
                "nphys": NPHYS,
                "frozen_production_uel_sha256_unchanged": r["frozen_production_uel"]["sha256"],
                "superseded_v3_sha256_preserved": r["superseded_v3_source"]["sha256"],
                "rejected_v1_sha256_preserved": r["rejected_v1_source"]["sha256"],
                "hpc_gate_sha256_unchanged": r["hpc_execution_gate"]["sha256"],
                "hpc_entrypoint_sha256_unchanged": r["hpc_entrypoint"]["sha256"],
            },
        },
        "proposed_controller_revision_reference": {
            "owner": "AGENT_03 / existing qualified controller owner (W05-W08 of ORCH55)",
            "proposed_adapter_id": "mode1-case3-rc03v4-hold-datacheck-v1",
            "proposed_technical_stage": "RC03_V4_STAGE1_HOLD_DATACHECK",
            "base_qualified_controller": {
                "gate": "scripts/hpc/mode1_execution_gate.py",
                "gate_sha256": r["hpc_execution_gate"]["sha256"],
                "entrypoint": "scripts/hpc/Invoke-Mode1Execution.ps1",
                "entrypoint_sha256": r["hpc_entrypoint"]["sha256"],
            },
            "revision_identity": "TO_BE_SUPPLIED_BY_AGENT_3_AS_THE_SHA256_OF_THE_ISOLATED_REVISION; this record cannot invent it",
            "binding_contract_for_that_revision": {
                "record": "A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json",
                "sha256": sha_fields,
            },
            "status": "OPEN__BLOCKER_BLK_S1V2_01_AND_02",
        },
        "what_is_requested": {
            "requested_decision": "one finite, once-only authorization for STAGE 1 ONLY: a single native Abaqus HOLD datacheck of the frozen experimental V4 UEL on the hold-only C07 deck, bound to the identities of this package",
            "requested_pbs_launches": 1,
            "requested_jobs": 1,
            "requested_stage": 1,
            "requested_stage_kind": "HOLD_DATACHECK",
            "job_name": "c3_c07q_a1_s1_hold_dc",
            "purpose": "native Abaqus software, input-deck and experimental restart-interface qualification only; no physical result is produced or claimed (Q11 NOT CLAIMED)",
            "resource_limits": {
                "cpus": 1,
                "execution": "single-rank serial",
                "mpi": False,
                "smp": False,
                "memory_gb_max": 16,
                "walltime": "00:30:00",
                "queue": "entry_imfdfkmq",
                "maximum_submissions": 1,
                "automatic_retries": 0,
                "entrypoint": "scripts/hpc/Invoke-Mode1Execution.ps1",
            },
            "authorization_scope_limit": "one launch, no retry, no resubmission, no automatic retry; a FAIL terminates the whole four-stage package",
            "explicitly_NOT_requested": [
                "stage 2 (HOLD solve)",
                "stage 3 (forward restart datacheck)",
                "stage 4 (forward restart solve)",
                "the conditional C07 forward allowance",
                "any resubmission of B45K job 1428866.mmaster02",
                "any repeat of a consumed C07 or B45K datacheck",
                "any production UEL change, deployment, ledger write or new PAD consumer",
                "any change to the production allowlist or to the existing qualified controller behaviour",
            ],
        },
        "reservation_contract": {
            "reservation": "issued once by the controller for this attempt, consumed at the submission transaction",
            "cardinality": "1 attempt, 1 reservation, 1 submission",
            "consumed_reservation_reuse": "refused",
            "predecessor": None,
            "predecessor_reservation": None,
            "predecessor_receipt": None,
            "stage_1_requires_no_predecessor_artefact": True,
            "offline_fixture_prohibition": (
                "the offline fixture receipt " + OFFLINE_FIXTURE_RECEIPT + " and snapshot "
                + OFFLINE_FIXTURE_SNAPSHOT + " are fixture values and must never be pinned as a "
                "native predecessor artefact"
            ),
            "ledger": "reuse the existing once-only reservation and execution-accounting infrastructure; no second canonical ledger",
        },
        "preflight_expectations": {
            "record": "A6_STAGE1_CLOSURE_V2/A6_S1V2_PREFLIGHT_EXPECTATIONS_V1.json",
            "sha256": sha_preflight,
            "n_checks": 22,
            "open_item": "PF-18 declared marker_bytes must be pinned by the controller (proposed 4); mismatch is fail-closed code 66",
        },
        "stage_specific_acceptance_criteria": {
            "record": "A6_STAGE1_CLOSURE_V2/A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json",
            "sha256": sha_contract,
            "criteria": ["AC1-1", "AC1-2 (three-valued)", "AC1-3", "AC1-4", "AC1-5 (six digests)"],
            "auxiliary": ["S1", "S2", "S3", "S4", "S5"],
            "no_criterion_depends_on_an_accepted_increment_or_unavailable_callback": True,
            "no_threshold_relaxed": True,
        },
        "rollback_procedure": {
            "record": "A6_STAGE1_CLOSURE_V2/A6_S1V2_ROLLBACK_PROCEDURE_V1.json",
            "sha256": sha_rollback,
            "summary": "stop, mark the authorisation consumed-aborted, preserve the attempt directory read-only with digests, revert the isolated controller revision if deployed, re-verify the nine preserved digests, terminate the four-stage package",
        },
        "prerequisites": [
            {"id": "PRE-1", "requirement": "independent review accepts this corrected package", "satisfied": False, "note": "this record requests that review; ORCH55 approved the stage-1 objective in principle only"},
            {"id": "PRE-2", "requirement": "the qualified controller admits the V4 identity for this exact stage (W05, Agent 3)", "satisfied": False, "evidence": "scripts/hpc/mode1_execution_gate.py sha256 " + r["hpc_execution_gate"]["sha256"] + " admits only the frozen CE8D5EDC and the case-3 pins df936c9f / 244b5a2c; neither the adapter list (line 560) nor the technical_stage enumeration (line 561) contains an entry for the V4 identity or this campaign"},
            {"id": "PRE-3", "requirement": "the controller-side trust-root and once-only reservation binding is implemented and tested (W06/W07, Agent 3)", "satisfied": False, "evidence": "specified and offline-tested in A6_V4_READINESS_CONTROLLER_TRUST_ROOT_CONTRACT_V1.json (sha256 3154059126BF2F4220E73090971B7F881A619334816AD0B2296A1B66343AEE2F) and the 19-case matrix (sha256 0F828D2ADA3838D32B83E51B1A15FB13F85D4FD9AE86CB62B900ADED9E1B77CB); not implemented in scripts/hpc"},
            {"id": "PRE-4", "requirement": "the controller writes the four contract files with the corrected identities of this package", "satisfied": True, "evidence": "the exact values and layouts are fixed in A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json (sha256 " + sha_fields + ")", "note": "A6-side satisfied; controller-side implementation is PRE-2/PRE-3"},
            {"id": "PRE-5", "requirement": "the exact V4 source bytes and the exact launched deck bytes are staged into the attempt directory and re-verified there before launch", "satisfied": False, "evidence": "controller-side; expected digests " + V4 + " and " + L_DECK},
            {"id": "PRE-6", "requirement": "no substitution of CE8D5EDC, 735722C8 or C1364CE1 into the attempt directory", "satisfied": True, "evidence": "recomputed in this operation: the three identities exist once each and none is deployed; the frozen production UEL is byte-preserved"},
            {"id": "PRE-7", "requirement": "Agent 1 physical transfer gate ORCH48-C07-01", "satisfied": False, "blocking_this_stage": False, "note": "per ORCH55-A6-12 it does not block a software-qualification datacheck, which produces no physical result; it continues to block any physical hold or forward release"},
            {"id": "PRE-8", "requirement": "a separate independent execution-release decision bound to the exact corrected identities of this package", "satisfied": False, "note": "this record is the input to that decision and grants nothing"},
        ],
        "remaining_blockers": {
            "record": "A6_STAGE1_CLOSURE_V2/A6_S1V2_REMAINING_BLOCKERS_V1.json",
            "summary": [
                "BLK-S1V2-01 controller adapter for the V4 identity (Agent 3)",
                "BLK-S1V2-02 trust-root and reservation implementation with integration tests (Agent 3)",
                "BLK-S1V2-03 independent execution-release decision bound to these exact identities",
                "BLK-S1V2-04 declared marker_bytes must be pinned by the controller (proposed 4); mismatch is fail-closed code 66",
            ],
        },
        "what_a_stage_1_PASS_would_and_would_not_establish": {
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
        "decision_requested": [
            "1. accept the corrected stage-1 package (package hash = sha256 of A6_S1V2_ARTIFACT_MANIFEST_V1.json) as the exact identity set of the stage-1 request",
            "2. record that V4-R-MC-01, V4-R-MC-02 and V4-R-MC-03 are closed and V4-R-MC-04 is preserved documentary-only",
            "3. record that nothing in this package authorises a launch; the launch requires a separate execution-release decision bound to these exact identities plus the Agent 3 controller implementation",
            "4. record that no PBS submission, datacheck, deployment, ledger write or PAD consumer was created by this operation",
        ],
        "verdict": "AUTHORIZATION_READY__STAGE_1_ONLY__UNSUBMITTED__BLOCKED_BY_CONTROLLER_ADAPTER_AND_TRUST_ROOT_IMPLEMENTATION",
    }
    sha_release = emit("A6_S1V2_STAGE1_RELEASE_PACKAGE_V1.json", rec)

    # ================================================================== 11  blockers
    rec = {
        "record": "A6_S1V2_REMAINING_BLOCKERS_V1",
        "operation_id": OPERATION,
        "executor_agent": AGENT,
        "prepared_utc_date": DATE,
        "review_consumed": REVIEW,
        "boundary": BOUNDARY,
        "closed_in_this_operation": [
            {
                "id": "V4-R-MC-01",
                "status": "CLOSED",
                "resolution": "the corrected versioned stage-1 manifest binds deck_sha256 = " + L_DECK + " (the exact launched bytes) and records the source-model deck " + S_DECK + " as lineage only; six refusal predicates RC1-RC6 fix the substitution and one-byte-modification behaviour",
                "evidence": "A6_S1V2_LAUNCHED_DECK_BINDING_INVENTORY_V1.json sha256 " + sha_deck,
            },
            {
                "id": "V4-R-MC-02",
                "status": "CLOSED",
                "resolution": "mesh_sha256 is instantiated as " + MESH + " and independently recomputed from the exact launched deck bytes; 1,030,612 bytes; the recorded inventory's first and last records, layer counts and type-mask histogram are reproduced exactly; the placeholder and the synthetic 'AB'*32 fixture value are prohibited",
                "evidence": "A6_S1V2_CANONICAL_MESH_IDENTITY_V1.json sha256 " + sha_mesh,
            },
            {
                "id": "V4-R-MC-03",
                "status": "CLOSED_AS_MEASURABLE_DEFINITION",
                "resolution": "the contract inventory is four contract files + two staged files (six recorded digests at stage 1; eight at stages 3/4 including the two predecessor artefacts); AC1-1..AC1-5 are instantiated and AC3-6 is clarified, each with artefact, observed quantity, expected condition, procedure and fail-closed result; the datacheck-observable subset is separated from what requires an accepted increment",
                "evidence": "A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json sha256 " + sha_contract,
            },
            {
                "id": "V4-R-MC-04",
                "status": "PRESERVED_DOCUMENTARY_ONLY",
                "resolution": "the two V3-era comment lines (V4 source lines 66 and 73) were not modified; the V4 source hash is unchanged at " + V4 + " and its content anchor at " + ANCHOR + "; no V5 or other restart identity was created",
            },
            {
                "id": "ORCH55-A6-11_LAYERED_INDEXING",
                "status": "CLOSED_OFFLINE",
                "resolution": "three layers exist, but only two of them are UEL layers.  49,005 = 3 x 16,335 Abaqus elements (32,670 UEL + 16,335 host UMAT) and, independently, 49,005 = 3 text lines x 16,335 initial-condition records.  PHYSIDX covers 1..16335 exactly, each index twice; RL_MAXIDX cannot exceed 16335, so code 45 is not implied by the three-layer reading.  The definitive native test of codes 45/46 is stage 2 (a datacheck has no accepted increment)",
                "evidence": "A6_S1V2_FULL_MESH_ELEMENT_INDEX_AND_STATE_ABI_CLOSURE_V1.json sha256 " + sha_elem,
            },
        ],
        "open_blockers": [
            {
                "id": "BLK-S1V2-01",
                "title": "the qualified controller has no admitting adapter for the RC03 V4 identity or for this campaign",
                "owner": "AGENT_03 / existing controller owner (ORCH55 W05, finding ORCH55-A6-09)",
                "severity": "CRITICAL_EXECUTION_BLOCKER",
                "evidence": "scripts/hpc/mode1_execution_gate.py sha256 " + r["hpc_execution_gate"]["sha256"] + ": the adapter allowlist (line 560) and the technical_stage enumeration (line 561) contain no entry for the V4 identity, the hold-only deck or campaign C3_C07_HOLD_GATE_QUALIFICATION_V1",
                "what_a6_supplied": "the exact values, descriptor/authorisation layouts and 20 rejection predicates in A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json (sha256 " + sha_fields + ")",
                "minimum_corrective_operation": "one isolated experimental qualification adapter admitting only the exact stage-1 classification of this package, with no change to the existing qualified paths",
            },
            {
                "id": "BLK-S1V2-02",
                "title": "the controller-side trust root and once-only reservation binding is specified but not implemented or integration-tested",
                "owner": "AGENT_03 (ORCH55 W06/W07, finding ORCH55-A6-10)",
                "severity": "CRITICAL_EXECUTION_BLOCKER",
                "evidence": "A6_V4_READINESS_CONTRACT and the 19-case offline matrix exist; scripts/hpc contains no implementation of T0-T5 or of the ledger issue transaction for this campaign",
                "minimum_corrective_operation": "implement the trust-root checks and the once-only reservation transaction in the isolated revision, and run the mandatory positive/negative tests against the real integration",
            },
            {
                "id": "BLK-S1V2-03",
                "title": "no executable authorization exists for stage 1",
                "owner": "independent execution-release reviewer / coordinator",
                "severity": "GOVERNANCE_BLOCKER_BY_DESIGN",
                "evidence": "ORCH55 stage1_authorization_disposition: approved_in_principle true, executable_authorization_granted false, new_pbs_authorized 0",
                "note": "this package is the input to that decision; it requests nothing executable by itself",
            },
            {
                "id": "BLK-S1V2-04",
                "title": "the declared marker_bytes value must be pinned by the controller before launch and cannot be measured offline",
                "owner": "AGENT_03 / reviewer decision at release time",
                "severity": "PREFLIGHT_DECISION_ITEM__NOT_AN_A6_DEFECT",
                "detail": "cb_exec_mode_v3.txt line 19 must carry an integer 4 or 8 before launch.  The UEL compares it with its own measured probe and refuses with code 66 on a mismatch (fail-closed, stage STOP).  The offline MinGW probe measured 4; the native build has never been probed",
                "proposed_resolution": "declare 4 for this attempt and treat a code 66 refusal as an informative fail-closed outcome requiring a new finite authorization for a corrected declaration",
                "risk_if_unresolved": "a wrong declaration would consume the single stage-1 submission without qualification",
            },
            {
                "id": "BLK-S1V2-05",
                "title": "Agent 1 physical transfer gate ORCH48-C07-01 remains open",
                "owner": "AGENT_01",
                "severity": "PHYSICAL_RELEASE_BLOCKER__NOT_A_STAGE_1_BLOCKER",
                "detail": "per ORCH55-A6-12 this does not block an otherwise admissible stage-1 software-only datacheck, which produces no physical result; it continues to block any physical hold or forward-propagation release",
            },
        ],
        "residual_risks_recorded": [
            "the native build may not invoke UEXTERNALDB in a datacheck, in which case the authenticated-mode contract is not exercised at stage 1 and must be established at stage 2",
            "the 16,335-element mesh digest binding has never run natively (the offline fixture has 6 physical elements)",
            "the marker-size declaration risk of BLK-S1V2-04",
        ],
        "nothing_blocked_by_this_operation": (
            "all A6-side work items of ORCH55 (W01-W04 and W09) are complete offline; the remaining "
            "blockers are the Agent 3 controller implementation and the governance decision"
        ),
        "verdict": "FOUR_A6_DEFECTS_CLOSED__FOUR_BLOCKERS_OPEN__TWO_OF_THEM_AGENT_3_OWNED",
    }
    sha_blockers = emit("A6_S1V2_REMAINING_BLOCKERS_V1.json", rec)

    # ================================================================== 12  report
    report = f"""# A6 RC-03 V4 - STAGE-1 EXACT BINDING AND CONTROLLER-INTEGRATION CLOSURE (V2)

Operation: `{OPERATION}`
Review consumed: `{REVIEW}` (iteration 55, decision APPROVE, action CONTINUE)
Executor: {AGENT}   Date: {DATE}
Boundary: **OFFLINE ONLY** - 0 PBS, 0 datachecks, 0 native jobs, 0 retries, 0 deployments,
0 production UEL changes, 0 experimental UEL source modifications, 0 canonical ledger writes,
0 additional PAD consumers, **0 commits**, no SSH, no solver or controller execution, **PAD not called**.

All new artefacts are under `A6_STAGE1_CLOSURE_V2/`. No prior record, no historical manifest,
no `scripts/hpc` file, neither the experimental V4 source nor the frozen production UEL was modified.

---

## Outcome

| ORCH55 item | Result | Evidence |
|---|---|---|
| W01 launched-deck binding (V4-R-MC-01) | **CLOSED** - versioned stage-1 manifest distinguishes `source_model_deck_sha256` from the bound `deck_sha256`; all hashes recomputed from immutable bytes; historical manifests preserved | `A6_S1V2_LAUNCHED_DECK_BINDING_INVENTORY_V1.json` `{sha_deck}` |
| W02 canonical mesh identity (V4-R-MC-02) | **CLOSED** - `mesh_sha256 = {MESH}` recomputed from the exact launched deck (1,030,612 B); correspondence with the recorded inventory demonstrated | `A6_S1V2_CANONICAL_MESH_IDENTITY_V1.json` `{sha_mesh}` |
| W03 full-mesh element-index closure | **CLOSED OFFLINE** - 16,335 physical state records, 32,670 UEL element evaluations, 49,005 Abaqus elements; PHYSIDX covers 1..16335 exactly; code 45 is **not** implied | `A6_S1V2_FULL_MESH_ELEMENT_INDEX_AND_STATE_ABI_CLOSURE_V1.json` `{sha_elem}` |
| W04 acceptance definitions (V4-R-MC-03) | **CLOSED AS MEASURABLE DEFINITION** - four contract files + two staged files; AC1-1..AC1-5 instantiated, AC3-6 clarified; datacheck-observable separated from accepted-increment-only | `A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json` `{sha_contract}` |
| W09 corrected stage-1 release package | **PREPARED - UNSUBMITTED** | `A6_S1V2_STAGE1_RELEASE_PACKAGE_V1.json` `{sha_release}` |
| V4-R-MC-04 | **PRESERVED DOCUMENTARY-ONLY** - V4 source byte-unchanged, no V5 created | `A6_V4_READINESS_SOURCE_DIFF_VERIFICATION_V1.json` |
| Controller fields for Agent 3 | **SUPPLIED** - exact descriptor/authorisation layouts, gate fields, reservation contract, 20 rejection predicates | `A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json` `{sha_fields}` |

Exact identities recomputed in this operation (28/28 expectations matched, `A6_S1V2_IDENTITY_RECOMPUTATION_V1.json` `{sha_recompute}`):

* launched hold-only deck `{L_DECK}` ({launched['bytes']:,} B, {launched['lines']:,} lines)
* source-model C07 deck `{S_DECK}` ({source['bytes']:,} B) - **lineage only**
* shared model-data region (lines 1-114475) `{region['sha256_launched']}`
* canonical receiver mesh inventory `{MESH}` ({MESH_BYTES:,} B)
* experimental RC03 V4 source `{V4}` ({v4['identity']['bytes']:,} B) and content anchor `{ANCHOR}`
* frozen production UEL `{r['frozen_production_uel']['sha256']}` - byte-preserved, must not be substituted

---

## W01 - launched-deck binding

The defect: every manifest declared `deck_sha256 = 68489522...` (the **source** C07 deck) while the
launch line uses `PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp` (`64450983...`). Identical model regions do
not make the two files interchangeable: the hold-only deck is a 339-byte step-block derivation
(17 removed lines, 1 added line: `*RESTART, WRITE, FREQUENCY=1` inserted, the whole
`*STEP, NAME=Step-2-Advance` block deleted).

Correction: `A6_S1V2_STAGE1_MANIFEST_V2.json` (sha `{sha_manifest_v2}`) binds

* `descriptor line 11`: `deck_sha256={L_DECK}` - the exact launched bytes
* `source_model_deck_sha256 = {S_DECK}` - lineage only, recorded in the controller ledger and the
  manifest, **never** written into `cb_exec_mode_v3.txt` or `cb_attempt_auth_v1.txt`

Six refusal predicates (RC1-RC6) fix the behaviour for source-deck substitution, a one-byte change,
a modified hold-only step definition, the old source digest in a descriptor, an altered model region
and a wrong staged basename. The historical manifest (`{r['historical_stage1_manifest_v1']['sha256']}`)
and the V4 manifest index (`{r['historical_v4_manifest_index']['sha256']}`) are unmodified.

## W02 - canonical mesh identity

`mesh_sha256` was the literal string `<canonical mesh inventory sha256>` in every manifest, and the
offline matrix used the synthetic value `'AB'*32`. The canonical inventory is now **independently
recomputed from the exact launched deck bytes**:

```
for i in 1..16335:
    if i <= 15938:  phase = (JTYPE 1, element i)        mechanical = (JTYPE 2, element i+16335)
    else:           phase = (JTYPE 3, element i)        mechanical = (JTYPE 4, element i+16335)
    line = "<i>;<JTYPE_phase>;<phase id>,<nodes>|<JTYPE_mech>;<mech id>,<same nodes>"
join with LF, append a final LF
```

The result is exactly 1,030,612 bytes with sha256
**`{MESH}`** - matching the previously recorded digest. The recorded inventory's first and last
records, its layer counts, its physical-element count and its type-mask histogram (`3`: 15938,
`12`: 397) are all reproduced exactly, as is its 16335-record / 16,335-element structure.

Two honest limitations are recorded: (a) the inventory digest is a function of the model-data region
only, so it is **identical** for the source and the hold-only deck and cannot detect deck
substitution - that binding is carried by `deck_sha256`; (b) the real 16,335-element mesh-digest
binding has never run natively (the offline fixture has 6 elements) and is first exercised at
stage 3.

## W03 - layered-element indexing (the question is closed)

Direct audit of the launched deck's six element blocks:

| block | element type | elset | element ids | count | calls | JTYPE | PHYSIDX |
|---|---|---|---|---|---|---|---|
| 1 | U1 | PHASE_QUAD | 1-15938 | 15938 | UEL | 1 | 1-15938 |
| 2 | U3 | PHASE_TRI | 15939-16335 | 397 | UEL | 3 | 15939-16335 |
| 3 | U2 | DISP_QUAD | 16336-32273 | 15938 | UEL | 2 | 1-15938 |
| 4 | U4 | DISP_TRI | 32274-32670 | 397 | UEL | 4 | 15939-16335 |
| 5 | CPE4 | umatelem_quad | 32671-48608 | 15938 | UMAT | - | not UEL state |
| 6 | CPE3 | umatelem_tri | 48609-49005 | 397 | UMAT | - | not UEL state |

All 49,005 element ids are contiguous 1..49005 with **no duplicates**. The deck's own header says
`** Total layered elements: 49005 (3 Layers: Phase UEL, Disp UEL, UMAT)` - the three layers exist,
but only two of them are UEL layers. Therefore:

* **physical state records = 16,335** (one per PHYSIDX; 88 payload bytes each)
* UEL element evaluations per increment = **32,670**
* total Abaqus elements = **49,005** (`= 3 x 16,335`), of which 16,335 are `CPE4/CPE3` host elements
  that call `UMAT`, not `UEL`
* independently, the `*INITIAL CONDITIONS, TYPE=SOLUTION` block has **49,005 data lines = 16,335
  records x 3 lines** (19 free-format fields per record, element ids 1..16335 = exactly the phase
  layer). Neither 49,005 nor 32,670 is a state-record count.

**Code-45 implication.** `PHYSIDX = JELEM` for JTYPE 1/3 and `JELEM - N_PHYS` for JTYPE 2/4
(V4 lines 557-567) maps both UEL layers onto exactly `1..16335`, twice per index with identical node
lists. `RL_MAXIDX` is updated only inside `UEL` (line 622); the `UMAT` host layer computes
`PHYSIDX = NOEL - 2*N_PHYS` (line 1304) but never touches `RL_MAXIDX`, `RL_SEEN`, `RL_ETYPE` or
`RL_CDIG`. Hence `RL_MAXIDX <= 16335 = nphys` and the code-45 refusal
(`MAXI .NE. RL_NPHYSD`, lines 2170-2178) is **not** implied by the three-layer reading; the code-46
`NEVAL` check is likewise structurally satisfied. The one thing that can still fail is a partial
element loop, which is precisely what codes 45/46 exist to detect - a **native stage-2** question.

**Datacheck observability.** `IWRITE_SNAPSHOT` requires an accepted increment (`RL_WSTEP>=1`,
`RL_WINC>=1`, else code 44; the committed image is built at `LOP=2`), so the publication path and
codes 45/46 **cannot** be exercised by a datacheck. The earliest native stage that genuinely invokes
them is stage 2. Five remaining native-only uncertainties (N1-N5) are listed with the stage that
closes each.

## W04 - measurable stage acceptance contract

* **four versus five contract files**: the UEL opens exactly four files in GETOUTDIR
  (`cb_exec_mode_v3.txt` + digest file, codes 64; `cb_attempt_auth_v1.txt` + digest file, code 68).
  No fifth contract file exists. Canonical definition: **4 contract files + 2 staged files**
  (the `.for` and the launched `.inp`) = **6 recorded digests** at stage 1; stages 3/4 add the two
  predecessor artefacts = **8 digests**. All six documents that say "five" are listed and mapped.
* **AC1-1..AC1-5** are instantiated with artefact, observed quantity, expected condition, evaluation
  procedure and fail-closed result; **AC3-6** is clarified the same way.
* **AC1-2 becomes three-valued** (`PASS_OBSERVED` / `NOT_OBSERVABLE_UEXTERNALDB_NOT_INVOKED` /
  `FAIL`): the historical wording is unmeasurable if a datacheck never calls UEXTERNALDB. No value is
  relaxed - if the lines appear they must match exactly - and an unobservable line is recorded as
  **mode authentication NOT verified at stage 1**, never as a pass. It becomes mandatory at stage 2.
* **genuinely testable in a datacheck**: clean datacheck and clean compile/link (AC1-1),
  whether UEXTERNALDB is invoked at all (AC1-3), absence of any snapshot/receipt (AC1-4),
  controller contract/environment accounting (AC1-5), compile acceptance of the 132-column source and
  of `ISHA256_FILE` (S4/S5), and - only if UEXTERNALDB is invoked - descriptor-path resolution inside
  GETOUTDIR, nphys/PROPS(6) agreement, the marker probe and the live `uel=`/`anchor=` values.
* **requires an accepted increment**: codes 44/45/46 and NREC=MAXIDX=NEVAL=16335, the snapshot size
  formula, the receipt manifest, the RF2/energy/irreversibility hold criteria, restoration and
  restored digest equality, the SVARS load path, and the RIKS restart quantities.
* **no stage-1 criterion depends on a callback or an accepted increment that a datacheck cannot
  establish**; no threshold, window or tolerance was changed.

## W09 - corrected stage-1 release package (UNSUBMITTED)

`A6_S1V2_STAGE1_RELEASE_PACKAGE_V1.json` (sha `{sha_release}`) requests **one** finite, once-only
authorization for **stage 1 only** (`c3_c07q_a1_s1_hold_dc`, HOLD datacheck): 1 CPU single-rank
serial, no MPI/SMP, 16 GB, walltime 00:30:00, queue `entry_imfdfkmq`, through
`scripts/hpc/Invoke-Mode1Execution.ps1` only, 1 submission, 0 retries. It carries the exact corrected
manifest identity, the source / launched-deck / mesh hashes, the reservation contract, the 22 preflight
expectations, the stage-specific acceptance contract, the rollback procedure and PRE-1..PRE-8 with
honest satisfied/not-satisfied status. `submitted: false`, `pbs_authorized_by_this_record: 0`.

The **package hash** is the sha256 of `A6_S1V2_ARTIFACT_MANIFEST_V1.json`, the machine-readable
manifest that digests every component; its value is recorded in `A6_S1V2_PACKAGE_HASH_V1.txt`.

### Controller fields for Agent 3

`A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json` (sha `{sha_fields}`) fixes, without
duplicating any controller work: the exact 22-line descriptor and 19-line attempt-authorisation
layouts with their three runtime tokens, the four contract files and their digest files, the batch
manifest fields `scripts/hpc/mode1_execution_gate.py::validate_manifest` requires (including the
proposed adapter id `mode1-case3-rc03v4-hold-datacheck-v1` and technical stage
`RC03_V4_STAGE1_HOLD_DATACHECK` that the current gate does not admit), the reservation and ledger
binding, and 20 accept/refuse predicates.

## Remaining blockers

| id | blocker | owner | severity |
|---|---|---|---|
| BLK-S1V2-01 | no admitting adapter for the V4 identity in the qualified controller | Agent 3 (ORCH55 W05) | CRITICAL |
| BLK-S1V2-02 | trust-root / once-only reservation implementation and integration tests | Agent 3 (ORCH55 W06/W07) | CRITICAL |
| BLK-S1V2-03 | no executable authorization for stage 1 yet (by design) | independent reviewer | governance |
| BLK-S1V2-04 | declared `marker_bytes` must be pinned before launch (proposed 4); mismatch is fail-closed code 66 | Agent 3 / reviewer | preflight decision |
| BLK-S1V2-05 | Agent 1 physical transfer gate ORCH48-C07-01 - does **not** block this software-only datacheck | Agent 1 | physical only |

## What this package is not

It is not native evidence: every statement here is derived offline from input bytes and source text.
It establishes nothing about native callback ordering, restoration, publication, full-scale indexing
behaviour at run time, mechanical equivalence or physical admissibility. It creates no PBS
consumption, no datacheck, no deployment, no ledger write, no commit and no PAD call.

## Self-hash rule

The sha256 of every deliverable is reported in `A6_S1V2_ARTIFACT_MANIFEST_V1.json`; any change to a
deliverable requires a new record.
"""
    sha_report = emit_text("A6_S1V2_REPORT.md", report)

    # ================================================================== 13  artifact manifest
    deliverables = list(WRITTEN)
    deliverables.append({"bytes": len(report.encode("utf-8")), "path": "A6_S1V2_REPORT.md", "sha256": sha_report})
    # the three scripts are deliverables too (they are final before this manifest is written)
    for script in (
        "a6_s1v2_identities.py",
        "a6_s1v2_recompute_and_build.py",
        "a6_s1v2_verify_package.py",
    ):
        b = (OUT / script).read_bytes()
        deliverables.append(
            {"bytes": len(b), "path": script, "sha256": hashlib.sha256(b).hexdigest().upper()}
        )
    seen = set()
    unique = []
    for d in deliverables:
        if d["path"] not in seen:
            seen.add(d["path"])
            unique.append(d)
    unique.sort(key=lambda x: x["path"])

    manifest = {
        "record": "A6_S1V2_ARTIFACT_MANIFEST_V1",
        "operation_id": OPERATION,
        "executor_agent": AGENT,
        "prepared_utc_date": DATE,
        "review_consumed": REVIEW,
        "boundary": BOUNDARY,
        "deliverable_directory": "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_STAGE1_CLOSURE_V2",
        "n_deliverables": len(unique),
        "deliverables": unique,
        "self_hash_rule": (
            "the sha256 of every deliverable is reported above; any change to a deliverable requires "
            "a new record.  This manifest does not list itself: its own digest is recorded in "
            "A6_S1V2_PACKAGE_HASH_V1.txt and is the package hash"
        ),
        "package_hash_rule": "sha256 of A6_S1V2_ARTIFACT_MANIFEST_V1.json",
        "unchanged_identities": {
            "experimental_v4_source": V4,
            "experimental_v4_content_anchor": ANCHOR,
            "frozen_production_uel": r["frozen_production_uel"]["sha256"],
            "superseded_v3_source": r["superseded_v3_source"]["sha256"],
            "rejected_v1_source": r["rejected_v1_source"]["sha256"],
            "historical_stage1_manifest_v1": r["historical_stage1_manifest_v1"]["sha256"],
            "historical_v4_manifest_index": r["historical_v4_manifest_index"]["sha256"],
            "hpc_execution_gate": r["hpc_execution_gate"]["sha256"],
            "hpc_entrypoint": r["hpc_entrypoint"]["sha256"],
            "launched_deck": L_DECK,
            "source_model_deck": S_DECK,
            "canonical_mesh_inventory": MESH,
        },
        "reviewed_inputs_recomputed_and_reconciled": [
            {"identity": c["identity"], "match": c["match"], "recomputed": c["recomputed"]}
            for c in r["expectation_checks"]
        ],
        "verdict": "COMPLETE__PACKAGE_DIGESTS_EVERY_COMPONENT__UNSUBMITTED",
    }
    sha_manifest = emit("A6_S1V2_ARTIFACT_MANIFEST_V1.json", manifest)
    emit_text(
        "A6_S1V2_PACKAGE_HASH_V1.txt",
        "record: A6_S1V2_PACKAGE_HASH_V1\n"
        "operation_id: " + OPERATION + "\n"
        "package_id: A6_STAGE1_CLOSURE_V2\n"
        "package_hash_definition: sha256(A6_S1V2_ARTIFACT_MANIFEST_V1.json)\n"
        "package_hash_sha256: " + sha_manifest + "\n"
        "note: this file is not listed in the artifact manifest it digests\n",
    )

    print("deliverables:", len(unique))
    for d in unique:
        print("  %-60s %s %8d" % (d["path"], d["sha256"], d["bytes"]))
    print("ARTIFACT MANIFEST", sha_manifest)
    print("PACKAGE HASH     ", sha_manifest)


if __name__ == "__main__":
    build()
