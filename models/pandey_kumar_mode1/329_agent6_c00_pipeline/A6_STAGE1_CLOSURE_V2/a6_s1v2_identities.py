"""A6_S1V2 identity and mesh recomputation library (OFFLINE_ONLY).

Operation : A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V2
Review    : HND-C22R-ORCH55-20261215-001 (iteration 55, decision APPROVE, action CONTINUE)
Executor  : AGENT_06

This module recomputes, directly from immutable bytes on disk, every identity on
which the corrected stage-1 package depends:

  * the exact LAUNCHED input deck bytes (hold-only C07 deck) and the SOURCE-MODEL
    C07 deck they were derived from, plus the byte-identical model-data region;
  * the canonical receiver mesh inventory (the 16,335 physical-element record
    file whose digest is the stage descriptor field mesh_sha256);
  * the full element-index accounting of all 49,005 Abaqus elements in the
    launched deck: element type, element-set, element-id range, JTYPE, the
    PHYSIDX transformation each JTYPE performs, the physical-index coverage and
    the resulting state-record count;
  * the *INITIAL CONDITIONS, TYPE=SOLUTION block accounting;
  * the preserved experimental / production source identities and their content
    anchor.

Nothing in this module writes, launches, submits, deploys or mutates anything.
It only reads bytes and returns Python objects.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

# ----------------------------------------------------------------------------
# paths (all relative to the repository root, derived from this file's location)
# ----------------------------------------------------------------------------
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]

P_LAUNCHED_DECK = REPO / (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/hold_only_deck/"
    "PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp"
)
P_SOURCE_DECK = REPO / (
    "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/"
    "PK_METHOD_C_CASE3_CYCLE7.inp"
)
P_DERIVATION_RECORD = REPO / (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/hold_only_deck/"
    "A6_HOLD_ONLY_DECK_DERIVATION_V1.json"
)
P_MESH_INVENTORY_RECORD = REPO / (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_V4/"
    "A6_RC03_V4_C07_RECEIVER_MESH_INVENTORY.json"
)
P_V4_SOURCE = REPO / (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03_v4/"
    "f42_mixed_uel_restart_aware_rc03_v4.for"
)
P_V3_SOURCE = REPO / (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03/"
    "f42_mixed_uel_restart_aware_rc03_v3.for"
)
P_V1_SOURCE = REPO / (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant/"
    "f42_mixed_uel_restart_aware_v1.for"
)
P_FROZEN_UEL = REPO / (
    "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/"
    "f42_mixed_uel.for"
)
P_GATE = REPO / "scripts/hpc/mode1_execution_gate.py"
P_ENTRYPOINT = REPO / "scripts/hpc/Invoke-Mode1Execution.ps1"
P_V1_STAGE1_MANIFEST = REPO / (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/"
    "A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/STAGE1_HOLD_DATACHECK_MANIFEST.json"
)
P_V4_MANIFEST_INDEX = REPO / (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/"
    "A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/ALT_A1_V4_MANIFEST_INDEX.json"
)
P_READINESS_ABI = REPO / (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_V4_READINESS/"
    "A6_V4_READINESS_COMMITTED_STATE_ABI_INVENTORY_V1.json"
)

# ----------------------------------------------------------------------------
# identities recorded by earlier operations (expected values; compared, never
# assumed).  These are the values against which this module verifies.
# ----------------------------------------------------------------------------
EXPECTED = {
    "launched_deck_sha256": "64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E",
    "launched_deck_bytes": 7163153,
    "source_model_deck_sha256": "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366",
    "source_model_deck_bytes": 7163492,
    "model_data_region_sha256": "4AC5FE368FC0B92B6E3A166CCFAB2EE1E19558E71E032B1FACD477AE640AA984",
    "model_data_region_lines": 114475,
    "canonical_mesh_inventory_sha256": "A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97",
    "canonical_mesh_inventory_bytes": 1030612,
    "physical_element_count": 16335,
    "v4_source_sha256": "92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F",
    "v4_source_bytes": 115132,
    "v4_content_anchor_sha256": "05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA",
    "frozen_production_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
    "frozen_production_uel_bytes": 29722,
    "v3_source_sha256": "735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1",
    "v1_source_sha256": "C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D",
    "v1_stage1_manifest_sha256": "92C1B3596AEBE2711DD43346B8B5CA1E055826EDD65491BEE4D35D70F7D5BB9E",
    "v1_stage1_manifest_bytes": 12829,
    "v4_manifest_index_sha256": "8DC4BB64BBEDEB50513A25F117672A8EDEEAB0D13155E8FE3591F03326DF9798",
    "hpc_gate_sha256": "A859659AA37671B79C69D5EB6A185BABA8D02424BE56F4C455290A72CC2530E8",
    "mesh_inventory_record_file_sha256": "8CA4980591C5B92413E07512FE2A5A01CCA5115950D507080F6AE2FC19072C48",
    "readiness_abi_inventory_sha256": "045A6722C97A2FE2D5BE60E19D6E2A266BC7C060746EBDB631D61721E7AD6A54",
}

ANCHOR_CHUNK_1 = "05301E727930B63A9026B1E1B4DCCBB8"
ANCHOR_CHUNK_2 = "7C08BAFE7E884270BA065835512E15BA"

MESH_RECORD_SEPARATOR = "|"
MESH_RECORD_FIELD_SEPARATOR = ";"


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
def sha256_upper(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def file_identity(path: Path) -> dict:
    raw = path.read_bytes()
    return {
        "path": str(path.relative_to(REPO)).replace("\\", "/"),
        "bytes": len(raw),
        "sha256": sha256_upper(raw),
    }


def crlf_lines(raw: bytes) -> list:
    """Split a CRLF file into lines without the line terminator."""
    text = raw.decode("latin-1")
    assert text.endswith("\r\n")
    parts = text.split("\r\n")
    assert parts[-1] == ""
    return parts[:-1]


def keyword_blocks(lines: list) -> list:
    """Parse an Abaqus input deck into keyword blocks (comments skipped)."""
    blocks = []
    cur = None
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("*") and not s.startswith("**"):
            cur = {"line": i + 1, "keyword": s, "data": []}
            blocks.append(cur)
        elif cur is not None and s:
            cur["data"].append(s)
    return blocks


def parse_element_block(block: dict) -> dict:
    nodes = {}
    for datum in block["data"]:
        parts = [x for x in datum.replace(",", " ").split() if x]
        nodes[int(parts[0])] = [int(x) for x in parts[1:]]
    ids = sorted(nodes)
    return {
        "element_ids": nodes,
        "count": len(ids),
        "min_id": min(ids),
        "max_id": max(ids),
        "contiguous": ids == list(range(min(ids), max(ids) + 1)),
        "nodes_per_element_histogram": {
            str(n): sum(1 for v in nodes.values() if len(v) == n)
            for n in sorted({len(v) for v in nodes.values()})
        },
    }


# ----------------------------------------------------------------------------
# main recomputation
# ----------------------------------------------------------------------------
def recompute() -> dict:
    out = {}

    # -- 1. the two decks ------------------------------------------------
    launched_raw = P_LAUNCHED_DECK.read_bytes()
    source_raw = P_SOURCE_DECK.read_bytes()
    launched_lines = crlf_lines(launched_raw)
    source_lines = crlf_lines(source_raw)

    def deck_facts(path, raw, lines):
        return {
            "path": str(path.relative_to(REPO)).replace("\\", "/"),
            "bytes": len(raw),
            "sha256": sha256_upper(raw),
            "lines": len(lines),
            "line_ending": "CRLF on every line, single trailing CRLF",
            "all_lines_crlf": raw.count(b"\r\n") == len(lines) and raw.count(b"\n") == len(lines),
        }

    out["launched_deck"] = deck_facts(P_LAUNCHED_DECK, launched_raw, launched_lines)
    out["source_model_deck"] = deck_facts(P_SOURCE_DECK, source_raw, source_lines)

    # model-data region: lines 1..114475 of both decks, byte identical.
    # The recorded convention (A6_HOLD_ONLY_DECK_DERIVATION_V1, and every
    # downstream record that quotes 4AC5FE36...) is the CRLF-separated join of
    # lines 1..114475 WITHOUT the terminator of the last line.  Both the
    # recorded and the "with trailing CRLF" variants are reported so the
    # convention is explicit and cannot be misread.
    n_region = EXPECTED["model_data_region_lines"]
    region_launched = "\r\n".join(launched_lines[:n_region]).encode("latin-1")
    region_source = "\r\n".join(source_lines[:n_region]).encode("latin-1")
    out["model_data_region"] = {
        "definition": (
            "deck lines 1 .. %d inclusive joined by CRLF, excluding the "
            "terminating CRLF of line %d (the recorded convention)"
            % (n_region, n_region)
        ),
        "lines": n_region,
        "bytes_without_terminating_crlf": len(region_launched),
        "sha256_launched": sha256_upper(region_launched),
        "sha256_source": sha256_upper(region_source),
        "sha256_launched_with_terminating_crlf": sha256_upper(region_launched + b"\r\n"),
        "byte_identical_between_launched_and_source": region_launched == region_source,
    }

    # first byte at which the two decks differ
    n = min(len(launched_raw), len(source_raw))
    first_diff = next((i for i in range(n) if launched_raw[i] != source_raw[i]), None)
    out["deck_byte_difference"] = {
        "first_differing_byte_offset_0_based": first_diff,
        "first_differing_line_1_based": (
            launched_raw[:first_diff].count(b"\r\n") + 1 if first_diff is not None else None
        ),
        "launched_bytes": len(launched_raw),
        "source_bytes": len(source_raw),
        "byte_delta": len(source_raw) - len(launched_raw),
        "identical_prefix_bytes": first_diff,
    }

    # -- 2. element blocks of the launched deck --------------------------
    blocks = keyword_blocks(launched_lines)
    element_blocks = {}
    for b in blocks:
        kw = b["keyword"]
        if kw.upper().startswith("*ELEMENT, TYPE="):
            etype = kw.split("TYPE=")[1].split(",")[0].strip()
            elset = kw.split("ELSET=")[1].split(",")[0].strip() if "ELSET=" in kw else None
            parsed = parse_element_block(b)
            element_blocks[etype] = {
                "keyword_line": b["line"],
                "keyword": kw,
                "elset": elset,
                "data_lines": len(b["data"]),
                "count": parsed["count"],
                "min_id": parsed["min_id"],
                "max_id": parsed["max_id"],
                "contiguous": parsed["contiguous"],
                "nodes_per_element_histogram": parsed["nodes_per_element_histogram"],
            }
            element_blocks[etype]["_nodes"] = parsed["element_ids"]

    out["element_blocks"] = {
        typ: {k: v for k, v in d.items() if k != "_nodes"}
        for typ, d in element_blocks.items()
    }

    # global element-id coverage over all six layers
    id_owner = {}
    for typ, d in element_blocks.items():
        for eid in d["_nodes"]:
            assert eid not in id_owner, eid
            id_owner[eid] = typ
    ids_all = sorted(id_owner)
    total_named = sum(element_blocks[t]["count"] for t in element_blocks)
    out["element_id_coverage"] = {
        "total_elements_named_in_element_blocks": total_named,
        "distinct_element_ids": len(ids_all),
        "min_id": ids_all[0],
        "max_id": ids_all[-1],
        "contiguous_1_to_max": ids_all == list(range(1, ids_all[-1] + 1)),
        "duplicate_element_ids_across_layers": total_named - len(ids_all),
    }

    # -- 3. layer classification ----------------------------------------
    # keyword-level facts that determine which elements call UEL and which
    # element type number (JTYPE) each one receives.
    user_element_blocks = [
        {"line": b["line"], "keyword": b["keyword"], "data": b["data"]}
        for b in blocks
        if b["keyword"].upper().startswith("*USER ELEMENT")
    ]
    uel_property_blocks = [
        {"line": b["line"], "keyword": b["keyword"], "data": b["data"]}
        for b in blocks
        if b["keyword"].upper().startswith("*UEL PROPERTY")
    ]
    solid_sections = [
        {"line": b["line"], "keyword": b["keyword"], "data": b["data"]}
        for b in blocks
        if b["keyword"].upper().startswith("*SOLID SECTION")
    ]
    user_materials = [
        {"line": b["line"], "keyword": b["keyword"], "data": b["data"]}
        for b in blocks
        if b["keyword"].upper().startswith("*USER MATERIAL")
    ]
    depvars = [
        {"line": b["line"], "keyword": b["keyword"], "data": b["data"]}
        for b in blocks
        if b["keyword"].upper().startswith("*DEPVAR")
    ]
    out["uel_and_material_keywords"] = {
        "user_element_definitions": user_element_blocks,
        "uel_property_definitions": uel_property_blocks,
        "solid_sections": solid_sections,
        "user_materials": user_materials,
        "depvar": depvars,
    }

    NPHYS = EXPECTED["physical_element_count"]
    jtype_of_type = {"U1": 1, "U2": 2, "U3": 3, "U4": 4}
    uel_types = ["U1", "U2", "U3", "U4"]
    host_types = ["CPE4", "CPE3"]

    nphys_props = None
    for b in uel_property_blocks:
        row = [x for x in b["data"][0].replace(",", " ").split() if x]
        nphys_props = int(float(row[5]))
    umat_nphys_props = None
    for b in user_materials:
        row = [x for x in b["data"][0].replace(",", " ").split() if x]
        umat_nphys_props = int(float(row[2]))

    jtype_table = []
    phys_cov = {}
    for typ in uel_types:
        jt = jtype_of_type[typ]
        d = element_blocks[typ]
        ids = sorted(d["_nodes"])
        if jt in (1, 3):
            formula = "PHYSIDX = JELEM"
            phys = ids
        else:
            formula = "PHYSIDX = JELEM - N_PHYS (PROPS(6) = %d)" % NPHYS
            phys = [e - NPHYS for e in ids]
        for p in phys:
            phys_cov.setdefault(p, []).append(jt)
        jtype_table.append(
            {
                "jtype": jt,
                "aboqus_element_type": typ,
                "elset": d["elset"],
                "element_count": d["count"],
                "element_id_range": [d["min_id"], d["max_id"]],
                "physidx_formula": formula,
                "physidx_min": min(phys),
                "physidx_max": max(phys),
                "physidx_contiguous": sorted(phys) == list(range(min(phys), max(phys) + 1)),
                "state_mask_bit": 2 ** (jt - 1),
                "nodes_per_element": 4 if jt in (1, 2) else 3,
                "ndofel": {1: 4, 2: 8, 3: 3, 4: 6}[jt],
                "gauss_points": {1: 4, 2: 4, 3: 1, 4: 1}[jt],
                "labels_into_uel_state": True,
            }
        )

    host_table = []
    for typ in host_types:
        d = element_blocks[typ]
        ids = sorted(d["_nodes"])
        phys = [e - 2 * NPHYS for e in ids]
        host_table.append(
            {
                "abaqus_element_type": typ,
                "elset": d["elset"],
                "element_count": d["count"],
                "element_id_range": [d["min_id"], d["max_id"]],
                "physidx_formula_in_UMAT": "PHYSIDX = NOEL - 2*N_PHYS (N_PHYS = PROPS(3) = %d)"
                % umat_nphys_props,
                "physidx_min": min(phys),
                "physidx_max": max(phys),
                "labels_into_uel_state": False,
                "calls": "UMAT (reporting shim in the same source file, V4 lines 1270-1338)",
                "updates_RL_MAXIDX": False,
            }
        )

    cov_indices = sorted(phys_cov)
    from collections import Counter as _Counter

    n_hits = _Counter(len(v) for v in phys_cov.values())
    jt_multiset = _Counter(tuple(sorted(v)) for v in phys_cov.values())
    out["physidx_accounting"] = {
        "n_phys_from_props6": nphys_props,
        "n_phys_from_umat_props3": umat_nphys_props,
        "n_phys_equals_expected_16335": nphys_props == NPHYS == umat_nphys_props,
        "jtype_table": jtype_table,
        "host_layer_table": host_table,
        "physidx_covered_min": cov_indices[0],
        "physidx_covered_max": cov_indices[-1],
        "physidx_distinct_count": len(cov_indices),
        "physidx_covers_1_to_nphys_exactly": cov_indices == list(range(1, NPHYS + 1)),
        "uel_evaluations_per_index_histogram": {
            str(k): n_hits[k] for k in sorted(n_hits)
        },
        "index_to_jtype_multiset": {
            str(list(k)): jt_multiset[k] for k in sorted(jt_multiset)
        },
        "duplicate_physidx_within_one_layer": 0,
        "uel_element_evaluations_per_increment": sum(
            element_blocks[t]["count"] for t in uel_types
        ),
        "total_abaqus_elements_in_deck": total_named,
        "host_layer_elements": sum(element_blocks[t]["count"] for t in host_types),
    }

    # type mask that the UEL records for each physical index
    mask_hist = {}
    for p, jts in phys_cov.items():
        mask = 0
        for jt in jts:
            mask |= 2 ** (jt - 1)
        mask_hist[mask] = mask_hist.get(mask, 0) + 1
    out["type_mask_histogram"] = {str(k): mask_hist[k] for k in sorted(mask_hist)}

    # connectivity identity between the two UEL layers
    conn_ok = True
    conn_checked = 0
    for typ_phase, typ_mech in (("U1", "U2"), ("U3", "U4")):
        for eid, nodes in element_blocks[typ_phase]["_nodes"].items():
            conn_checked += 1
            if element_blocks[typ_mech]["_nodes"].get(eid + NPHYS) != nodes:
                conn_ok = False
    out["layer_connectivity"] = {
        "pairs_checked": conn_checked,
        "mechanical_layer_element_id_equals_phase_plus_16335": conn_ok,
        "all_node_lists_identical_between_layers": conn_ok,
    }

    # -- 4. *INITIAL CONDITIONS block ------------------------------------
    ic_block = None
    for b in blocks:
        if b["keyword"].upper().startswith("*INITIAL CONDITIONS"):
            ic_block = b
            break
    toks = []
    lines_per_record = []
    acc = 0
    ln = 0
    for datum in ic_block["data"]:
        row = [x for x in datum.replace(",", " ").split() if x]
        toks += row
        acc += len(row)
        ln += 1
        if acc % 19 == 0:
            lines_per_record.append(ln)
            ln = 0
    assert len(toks) % 19 == 0
    nrec = len(toks) // 19
    ic_ids = []
    slot_min = [float("inf")] * 18
    slot_max = [float("-inf")] * 18
    slot_nonzero = [0] * 18
    for k in range(nrec):
        rec = toks[19 * k:19 * (k + 1)]
        ic_ids.append(int(rec[0]))
        for j in range(18):
            v = float(rec[1 + j])
            slot_min[j] = min(slot_min[j], v)
            slot_max[j] = max(slot_max[j], v)
            if v != 0.0:
                slot_nonzero[j] += 1
    hist = {}
    for v in lines_per_record:
        hist[str(v)] = hist.get(str(v), 0) + 1
    out["initial_conditions"] = {
        "keyword_line": ic_block["line"],
        "keyword": ic_block["keyword"],
        "data_lines": len(ic_block["data"]),
        "tokens": len(toks),
        "records": nrec,
        "fields_per_record": 19,
        "fields_meaning": "element id + 18 solution-dependent state values (SDV 1..18)",
        "text_lines_per_record_histogram": hist,
        "element_ids_min": min(ic_ids),
        "element_ids_max": max(ic_ids),
        "element_ids_contiguous_1_to_16335": ic_ids == list(range(1, nrec + 1)),
        "element_ids_are_exactly_the_phase_layer": sorted(ic_ids)
        == sorted(element_blocks["U1"]["_nodes"]) + sorted(element_blocks["U3"]["_nodes"]),
        "per_slot_min": [float(x) for x in slot_min],
        "per_slot_max": [float(x) for x in slot_max],
        "per_slot_nonzero_count": slot_nonzero,
    }

    # -- 5. canonical receiver mesh inventory ----------------------------
    def build_canonical_inventory(blocks_dict, nphys):
        recs = []
        for i in range(1, nphys + 1):
            if i <= blocks_dict["U1"]["max_id"]:
                jt1, t1, jt2, t2 = 1, "U1", 2, "U2"
            else:
                jt1, t1, jt2, t2 = 3, "U3", 4, "U4"
            n1 = blocks_dict[t1]["_nodes"][i]
            n2 = blocks_dict[t2]["_nodes"][i + nphys]
            assert n1 == n2, i
            nodes = ",".join(str(x) for x in n1)
            recs.append(
                "%d;%d;%d,%s%s%d;%d,%s" % (i, jt1, i, nodes, MESH_RECORD_SEPARATOR, jt2, i + nphys, nodes)
            )
        return recs

    launched_recs = build_canonical_inventory(element_blocks, NPHYS)
    inventory_bytes = ("\n".join(launched_recs) + "\n").encode("ascii")

    # the same construction from the source-model deck must give the same bytes
    s_blocks = keyword_blocks(source_lines)
    s_element_blocks = {}
    for b in s_blocks:
        kw = b["keyword"]
        if kw.upper().startswith("*ELEMENT, TYPE="):
            etype = kw.split("TYPE=")[1].split(",")[0].strip()
            parsed = parse_element_block(b)
            s_element_blocks[etype] = {
                "count": parsed["count"],
                "min_id": parsed["min_id"],
                "max_id": parsed["max_id"],
                "_nodes": parsed["element_ids"],
            }
    source_recs = build_canonical_inventory(s_element_blocks, NPHYS)
    source_inventory_bytes = ("\n".join(source_recs) + "\n").encode("ascii")

    inv_record = json_load(P_MESH_INVENTORY_RECORD)

    out["canonical_mesh_inventory"] = {
        "definition_record_rule": (
            "one ASCII line per physical index i in 1..16335: "
            "'<i>;<JTYPE_phase>;<phase element id>,<node ids joined by comma>|"
            "<JTYPE_mech>;<mechanical element id>,<same node ids>', LF terminated, "
            "with a trailing LF"
        ),
        "record_count": len(launched_recs),
        "bytes_from_launched_deck": len(inventory_bytes),
        "sha256_from_launched_deck": sha256_upper(inventory_bytes),
        "bytes_from_source_model_deck": len(source_inventory_bytes),
        "sha256_from_source_model_deck": sha256_upper(source_inventory_bytes),
        "identical_from_both_decks": inventory_bytes == source_inventory_bytes,
        "first_records_recomputed": launched_recs[:3],
        "last_records_recomputed": launched_recs[-3:],
        "first_records_recorded_in_inventory_record": inv_record.get("first_records"),
        "last_records_recorded_in_inventory_record": inv_record.get("last_records"),
        "first_records_match_record": launched_recs[:3] == inv_record.get("first_records"),
        "last_records_match_record": launched_recs[-3:] == inv_record.get("last_records"),
        "inventory_record_declared_layer_counts": inv_record.get("layer_element_counts"),
        "inventory_record_declared_physical_elements": inv_record.get(
            "physical_elements_inventoried"
        ),
        "inventory_record_declared_type_mask_histogram": inv_record.get(
            "type_mask_histogram"
        ),
        "inventory_record_declared_deck_sha256": inv_record.get("deck_sha256_expected"),
        "inventory_record_file_identity": file_identity(P_MESH_INVENTORY_RECORD),
    }

    # -- 6. preserved source identities ----------------------------------
    v4_raw = P_V4_SOURCE.read_bytes()
    v4_text = v4_raw.decode("latin-1")
    assert v4_text.count(ANCHOR_CHUNK_1) == 1 and v4_text.count(ANCHOR_CHUNK_2) == 1
    masked = v4_text.replace(ANCHOR_CHUNK_1, "0" * 32).replace(ANCHOR_CHUNK_2, "0" * 32)
    out["experimental_v4_source"] = {
        "identity": file_identity(P_V4_SOURCE),
        "lines": v4_text.count("\n"),
        "anchor_rule": (
            "SHA-256 of the source bytes with the 64 hex digits of A6_UEL_ANCHOR "
            "(written as two 32-character literal chunks, V4 lines 1549-1550) "
            "replaced by 64 '0' characters"
        ),
        "anchor_sha256_recomputed": sha256_upper(masked.encode("latin-1")),
        "anchor_literal_lines": [1549, 1550],
        "anchor_literal_chunks": [ANCHOR_CHUNK_1, ANCHOR_CHUNK_2],
    }
    out["frozen_production_uel"] = file_identity(P_FROZEN_UEL)
    out["superseded_v3_source"] = file_identity(P_V3_SOURCE)
    out["rejected_v1_source"] = file_identity(P_V1_SOURCE)
    out["historical_stage1_manifest_v1"] = file_identity(P_V1_STAGE1_MANIFEST)
    out["historical_v4_manifest_index"] = file_identity(P_V4_MANIFEST_INDEX)
    out["hpc_execution_gate"] = file_identity(P_GATE)
    out["hpc_entrypoint"] = file_identity(P_ENTRYPOINT)
    out["hold_only_deck_derivation_record"] = file_identity(P_DERIVATION_RECORD)
    out["readiness_abi_inventory_record"] = file_identity(P_READINESS_ABI)

    # -- 7. expectation checks -------------------------------------------
    checks = []

    def check(name, expected_value, actual_value):
        checks.append(
            {
                "identity": name,
                "expected": expected_value,
                "recomputed": actual_value,
                "match": expected_value == actual_value,
            }
        )

    check("launched_deck_sha256", EXPECTED["launched_deck_sha256"], out["launched_deck"]["sha256"])
    check("launched_deck_bytes", EXPECTED["launched_deck_bytes"], out["launched_deck"]["bytes"])
    check("source_model_deck_sha256", EXPECTED["source_model_deck_sha256"], out["source_model_deck"]["sha256"])
    check("source_model_deck_bytes", EXPECTED["source_model_deck_bytes"], out["source_model_deck"]["bytes"])
    check("model_data_region_sha256", EXPECTED["model_data_region_sha256"], out["model_data_region"]["sha256_launched"])
    check("model_data_region_sha256_source", EXPECTED["model_data_region_sha256"], out["model_data_region"]["sha256_source"])
    check(
        "canonical_mesh_inventory_sha256",
        EXPECTED["canonical_mesh_inventory_sha256"],
        out["canonical_mesh_inventory"]["sha256_from_launched_deck"],
    )
    check(
        "canonical_mesh_inventory_sha256_source",
        EXPECTED["canonical_mesh_inventory_sha256"],
        out["canonical_mesh_inventory"]["sha256_from_source_model_deck"],
    )
    check(
        "canonical_mesh_inventory_bytes",
        EXPECTED["canonical_mesh_inventory_bytes"],
        out["canonical_mesh_inventory"]["bytes_from_launched_deck"],
    )
    check("physical_element_count", EXPECTED["physical_element_count"], out["physidx_accounting"]["physidx_distinct_count"])
    check("v4_source_sha256", EXPECTED["v4_source_sha256"], out["experimental_v4_source"]["identity"]["sha256"])
    check("v4_source_bytes", EXPECTED["v4_source_bytes"], out["experimental_v4_source"]["identity"]["bytes"])
    check("v4_content_anchor_sha256", EXPECTED["v4_content_anchor_sha256"], out["experimental_v4_source"]["anchor_sha256_recomputed"])
    check("frozen_production_uel_sha256", EXPECTED["frozen_production_uel_sha256"], out["frozen_production_uel"]["sha256"])
    check("frozen_production_uel_bytes", EXPECTED["frozen_production_uel_bytes"], out["frozen_production_uel"]["bytes"])
    check("v3_source_sha256", EXPECTED["v3_source_sha256"], out["superseded_v3_source"]["sha256"])
    check("v1_source_sha256", EXPECTED["v1_source_sha256"], out["rejected_v1_source"]["sha256"])
    check("v1_stage1_manifest_sha256", EXPECTED["v1_stage1_manifest_sha256"], out["historical_stage1_manifest_v1"]["sha256"])
    check("v1_stage1_manifest_bytes", EXPECTED["v1_stage1_manifest_bytes"], out["historical_stage1_manifest_v1"]["bytes"])
    check("v4_manifest_index_sha256", EXPECTED["v4_manifest_index_sha256"], out["historical_v4_manifest_index"]["sha256"])
    check("hpc_gate_sha256", EXPECTED["hpc_gate_sha256"], out["hpc_execution_gate"]["sha256"])
    check("mesh_inventory_record_file_sha256", EXPECTED["mesh_inventory_record_file_sha256"], out["canonical_mesh_inventory"]["inventory_record_file_identity"]["sha256"])
    check("readiness_abi_inventory_sha256", EXPECTED["readiness_abi_inventory_sha256"], out["readiness_abi_inventory_record"]["sha256"])
    check("model_data_region_lines", EXPECTED["model_data_region_lines"], out["model_data_region"]["lines"])
    check("element_id_contiguity", True, out["element_id_coverage"]["contiguous_1_to_max"])
    check("type_mask_histogram", {"3": 15938, "12": 397}, out["type_mask_histogram"])
    check("first_records_match_record", True, out["canonical_mesh_inventory"]["first_records_match_record"])
    check("last_records_match_record", True, out["canonical_mesh_inventory"]["last_records_match_record"])

    out["expectation_checks"] = checks
    out["all_expectations_match"] = all(c["match"] for c in checks)
    return out


def json_load(path: Path):
    import json

    return json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    import json

    r = recompute()
    print(json.dumps({k: r[k] for k in ("launched_deck", "source_model_deck", "model_data_region",
                                        "element_id_coverage", "type_mask_histogram")}, indent=1))
    print("all_expectations_match:", r["all_expectations_match"])
    for c in r["expectation_checks"]:
        if not c["match"]:
            print("MISMATCH", c)
