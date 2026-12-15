# -*- coding: utf-8 -*-
"""A6_EMIT_RC03_V4_RECORDS.py

Emitter for the V4 records of operation
    A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4.

Consumes the offline matrix output A6_V4/A6_OFFLINE_TEST_RESULTS_V4_RC03.json
and writes every mandatory V4 deliverable, the regenerated stage manifests
and the artifact manifest.  No file of V1/V2/V3 is modified.
"""
from __future__ import print_function

import difflib
import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(HERE, ".."))
REPO = os.path.abspath(os.path.join(PKG, "..", "..", ".."))
V4DIR = os.path.join(PKG, "A6_V4")
MAN_DIR = os.path.join(PKG, "A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1")

FROZEN = os.path.join(REPO, "models/pandey_kumar_mode1/325_c22_restart_"
                      "investigation/prospective_prep/f42_mixed_uel.for")
V3_FOR = os.path.join(PKG, "restart_variant_rc03",
                      "f42_mixed_uel_restart_aware_rc03_v3.for")
V4_FOR = os.path.join(PKG, "restart_variant_rc03_v4",
                      "f42_mixed_uel_restart_aware_rc03_v4.for")
V1_FOR = os.path.join(PKG, "restart_variant",
                      "f42_mixed_uel_restart_aware_v1.for")
HOLD_DECK = os.path.join(PKG, "hold_only_deck",
                         "PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp")
C07_DECK = os.path.join(REPO, "models/pandey_kumar_mode1/325_c22_restart_"
                        "investigation/prospective_prep/"
                        "PK_METHOD_C_CASE3_CYCLE7.inp")
RESULTS = os.path.join(V4DIR, "A6_OFFLINE_TEST_RESULTS_V4_RC03.json")

FROZEN_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
V3_SHA = "735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1"
V1_SHA = "C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D"
V4_SHA = "92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F"
V4_ANCHOR = "05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA"
DECK_SHA = "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366"
HOLD_DECK_SHA = "64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E"
NPHYS_C07 = 16335
OPERATION = "A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4"
REVIEW = "HND-C22R-ORCH51-20261215-001"
DATE = "2026-12-15"


def sha_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()


def sha_txt(t):
    return hashlib.sha256(t.encode("utf-8")).hexdigest().upper()


def dump(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True)
        fh.write("\n")
    return {"path": os.path.relpath(path, PKG).replace("\\", "/"),
            "sha256": sha_file(path), "bytes": os.path.getsize(path)}


# ----------------------------------------------------------------------
def mesh_inventory():
    """Deterministic inventory of the C07 receiver mesh from the frozen
    deck: every physical element index 1..16335 with its phase and
    mechanical element identity, connectivity and predicted type mask."""
    lines = open(C07_DECK, "r", errors="replace").read().split("\n")
    blocks = {}
    i = 0
    while i < len(lines):
        l = lines[i].strip()
        if l.upper().startswith("*ELEMENT,") and "TYPE=" in l.upper():
            m = re.search(r"TYPE=(\w+)", l, re.I)
            typ = m.group(1).upper()
            recs = []
            j = i + 1
            while j < len(lines) and not lines[j].startswith("*"):
                s = lines[j].strip()
                if s:
                    recs.append([int(x) for x in s.split(",") if x.strip()])
                j += 1
            blocks[typ] = recs
            i = j
        else:
            i += 1
    u1 = {r[0]: r for r in blocks.get("U1", [])}
    u3 = {r[0]: r for r in blocks.get("U3", [])}
    u2 = {r[0]: r for r in blocks.get("U2", [])}
    u4 = {r[0]: r for r in blocks.get("U4", [])}
    inv_lines = []
    problems = []
    masks = {3: 0, 12: 0}
    for p in range(1, NPHYS_C07 + 1):
        pe, me = u1.get(p), u2.get(p + NPHYS_C07)
        if pe is None:
            pe, me = u3.get(p), u4.get(p + NPHYS_C07)
        if pe is None or me is None:
            problems.append(["missing", p])
            continue
        jt_phase = 1 if p in u1 else 3
        jt_mech = 2 if (p + NPHYS_C07) in u2 else 4
        mask = (1 << (jt_phase - 1)) | (1 << (jt_mech - 1))
        masks[mask] = masks.get(mask, 0) + 1
        inv_lines.append("%d;%d;%s|%d;%s" % (
            p, jt_phase, ",".join(str(x) for x in pe),
            jt_mech, ",".join(str(x) for x in me)))
    ids = []
    for t in ("U1", "U3", "U2", "U4"):
        ids.extend([r[0] for r in blocks.get(t, [])])
    dups = len(ids) - len(set(ids))
    canonical = "\n".join(inv_lines) + "\n"
    return {
        "deck": {"path": os.path.relpath(C07_DECK, REPO).replace("\\", "/"),
                 "sha256": sha_file(C07_DECK),
                 "bytes": os.path.getsize(C07_DECK)},
        "deck_sha256_expected": DECK_SHA,
        "layer_element_counts": {k: len(v) for k, v in sorted(blocks.items())},
        "physical_elements_expected": NPHYS_C07,
        "physical_elements_inventoried": len(inv_lines),
        "unexplained_missing_or_duplicate_records": problems,
        "duplicate_element_ids_across_layers": dups,
        "type_mask_histogram": {str(k): v for k, v in sorted(masks.items())},
        "type_mask_expectation": {
            "3": "quad phase (JTYPE 1) + quad mech (JTYPE 2)",
            "12": "tri phase (JTYPE 3) + tri mech (JTYPE 4)"},
        "record_rule": ("per physical index i in 1..16335: phase layer record "
                        "(JTYPE, element id, nodes...) then the mechanical "
                        "layer record at element id i + N_PHYS"),
        "canonical_inventory_sha256": sha_txt(canonical),
        "canonical_inventory_bytes": len(canonical.encode()),
        "first_records": inv_lines[:3],
        "last_records": inv_lines[-3:],
        "coverage": "PHASE layer 1..16335; the JTYPE 2/4 mechanical layers "
                    "share the same physical indices (PHYSIDX = JELEM - N_PHYS)",
    }


# ----------------------------------------------------------------------
def stage_manifest(stage, kind, job, walltime, ident, mesh, results):
    common_prohib = [
        "NOT AUTHORIZED / NOT STAGED: this manifest authorises no PBS "
        "submission, no staging, no solver launch, no datacheck and no "
        "deployment.",
        "Do not substitute the frozen production UEL CE8D5EDC, the accepted "
        "V3 identity 735722C8 or the superseded C1364CE1 into any stage; all "
        "four stages run the SAME V4 experimental identity (sha "
        + V4_SHA + ").",
        "Do not modify the frozen CE8D5EDC bytes (29722 B), the hold-only "
        "deck bytes (64450983), the source C07 deck bytes (68489522), the V4 "
        "experimental bytes, the accepted V3 bytes or the source diffs.",
        "Zero automatic retries, zero manual retries, zero resubmission under "
        "the same authorization. Any failure terminates the package.",
        "Fail-closed controller: a missing, stale, replayed, failed, "
        "synthetic, ambiguous or mismatched contract file, receipt, hash or "
        "binding must refuse launch. No silent downgrade to TRIAL_PROXY.",
        "Do not reconstruct cb_committed_state_v2.bin post hoc from SVARS, "
        "SDV, ODB, DAT or CSV outputs; TRIAL_PROXY data is not committed "
        "state.",
        "Do not change the registered acceptance thresholds: force window "
        "[0.4345087322112503, 0.4802464932203293] (donor 0.4573776125907898), "
        "damage no-healing tolerance 1e-7, bounds 0<=d<=1, H>=0, and the "
        "registered Agent 1 energy-continuity definition.",
        "Do not bypass the registered execution entrypoint "
        "(scripts/hpc/Invoke-Mode1Execution.ps1); direct qsub is prohibited.",
        "Do not run the forward stage under a different Abaqus release, "
        "precision or user-subroutine compiler environment than the hold "
        "stage.",
        "Do not edit, repair or hand-write cb_hold_receipt_v2.manifest, "
        "cb_exec_mode_v3.txt, cb_exec_mode_v3.sha256, cb_attempt_auth_v1.txt "
        "or cb_attempt_auth_v1.sha256.",
        "V4 CONTROLLER CONTRACT: the controller MUST write the five contract "
        "files listed in execution_mode_contract into GETOUTDIR before "
        "launch. The descriptor is bound to its own digest file, to the "
        "attempt authorisation and to the attempt authorisation digest file; "
        "the UEL refuses every constitutive evaluation without a fully "
        "authenticated bundle.",
    ]
    ac = []
    if stage == 1:
        ac = [
            "AC1-1: datacheck completes; .dat/.msg contain no error and no "
            "'A6-FATAL' line.",
            "AC1-2: the log records 'A6-MODE: authenticated mode= 1 job= %s "
            "pred= NONE nphys= 16335 mrk= <n>' and the resolved descriptor "
            "path inside GETOUTDIR." % job,
            "AC1-3: the log records whether UEXTERNALDB was invoked at all "
            "(LOP=0 / LOP=1 / LOP=3); this is the empirical answer to the "
            "datacheck-invocation question.",
            "AC1-4: NO snapshot and NO receipt are produced by a datacheck "
            "(the writer requires an accepted increment).",
            "AC1-5: the controller records the sha256 of all five contract "
            "files and the Abaqus/compiler environment in the stage receipt.",
        ]
    elif stage == 2:
        ac = [
            "AC2-1: .sta completion, Step-1-Hold complete; record the "
            "terminal accepted increment n_hold, iteration counts, cutbacks.",
            "AC2-2: .dat/.msg zero errors; warning signature no worse than "
            "the stage-1 registered set.",
            "AC2-3 (C6): terminal RF2 at N_RP inside [0.4345087322112503, "
            "0.4802464932203293] (donor 0.4573776125907898, +-5%).",
            "AC2-4 (energy): uel_energy_balance.csv terminal totals vs the "
            "Agent 1 C06 terminal references under the registered +-5%.",
            "AC2-5 (irreversibility): no healing > 1e-7; bounds; H "
            "non-decreasing.",
            "AC2-6: restart file set present/non-zero; sha256 of "
            ".res/.mdl/.stt/.prt recorded.",
            "AC2-7: log contains 'A6-MODE: authenticated mode= 1 job= %s ...' "
            "with nphys= 16335, and the three V4 binding lines (uel=, "
            "campaign=, attempt=)." % job,
            "AC2-8: SNAPSHOT MANDATORY: cb_committed_state_v2.bin present, "
            "header A6CBSTATE_v2, NREC=MAXIDX=16335, STEP=1, INC=n_hold, "
            "NPHYSD=16335, MRK=<measured>, and the unit-7 lines 'A6-SNAPSHOT: "
            "wrote accepted committed state records= 16335 step= 1 inc= "
            "<n_hold> digest= <hex>' and 'A6-SNAPSHOT: published bytes= <n> "
            "marker_bytes= <n>' are present with a 16-digit hex digest.",
            "AC2-9: RECEIPT MANDATORY: cb_hold_receipt_v2.manifest present, "
            "terminated by ENDOFRECEIPT, manifest_digest consistent, "
            "hold_job=%s, nrec=nphys_decl=16335, step=1, inc=n_hold, "
            "file_bytes equal to the on-disk size, digest equal to the "
            "A6-SNAPSHOT digest." % job,
            "AC2-10: no 'cb_hold_receipt_v2.manifest.tmp' remains in "
            "GETOUTDIR (the tmp receipt is the pre-publication copy).",
            "AC2-11: NO 'A6-FATAL' line; the lifecycle events actually "
            "delivered (LOP=0/1/2/3/4/5/6) are recorded.",
            "AC2-12: the controller records the sha256 of the snapshot and of "
            "the receipt manifest; these become immutable pins for stages 3 "
            "and 4.",
        ]
    elif stage == 3:
        ac = [
            "AC3-1: datacheck of the *RESTART, READ input completes with no "
            "error and no 'A6-FATAL' line.",
            "AC3-2: the log contains 'A6-MODE: authenticated mode= 2 job= %s "
            "pred= <stage-2 hold job>' and the V4 binding lines." % job,
            "AC3-3: the log contains 'A6-RESTORE: accepted committed snapshot "
            "authenticated, records= 16335 step= 1 inc= <n_hold> t= <t_hold> "
            "digest= <16 hex>' and 'A6-RESTORE: bound hold_job= <hold job> "
            "receipt= <path>'.",
            "AC3-4: the log records the exact LOP sequence delivered "
            "(LOP=4 only, LOP=0 only, or LOP=0 then LOP=4). A LOP=1 or a UEL "
            "evaluation before LOP=4 must be absent; if present the stage "
            "fails and answers the callback-order question.",
            "AC3-5: no dual/failed restoration: exactly one A6-RESTORE "
            "success line, no 'duplicate initialisation callback' line and no "
            "A6-FATAL code.",
            "AC3-6: the controller records the sha256 of all five contract "
            "files and of the predecessor snapshot and receipt.",
        ]
    else:
        ac = [
            "AC4-1: the *RESTART, READ solve completes Step-2 with no error "
            "and no 'A6-FATAL' line.",
            "AC4-2: the log contains the AC3-2 and AC3-3 lines exactly as "
            "specified (one authenticated restoration).",
            "AC4-3: the first accepted forward increment starts from the hold "
            "state: restore digest equals the stage-2 published digest and "
            "the first A6-RESTORE line precedes every UEL evaluation.",
            "AC4-4: RIKS observations recorded: LPF trace (not arc length), "
            "lambda=0 at the restarted accepted hold equilibrium, N_RP RF2 "
            "continuity inside the registered force window, the 16 *EQUATION "
            "MPCs active, OP=MOD only on N_RP u2.",
            "AC4-5: uel_energy_balance_restart.csv created with the "
            "RESTORE_HEADER line and one row per accepted increment; the "
            "frozen uel_energy_balance.csv of the hold is not modified.",
            "AC4-6: irreversibility: no healing > 1e-7 relative to the "
            "restored state; d in [0,1]; H non-decreasing.",
            "AC4-7: no second snapshot is published by the restored lifecycle "
            "('A6-SNAPSHOT: refused in a restored lifecycle' expected).",
        ]
    return {
        "record": "A6_ALT_A1_V4_STAGE%d_%s_MANIFEST" % (stage, kind),
        "record_version": "V4",
        "operation_id": "C3_C07_HOLD_GATE_QUALIFICATION_V1",
        "package_id": "A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1",
        "executor_agent": "AGENT_06",
        "prepared_by_operation": OPERATION,
        "prepared_utc_date": DATE,
        "review_consumed": REVIEW,
        "status": "PROPOSAL_ONLY__NOT_AUTHORIZED__NOT_STAGED",
        "stage": stage,
        "stage_kind": kind,
        "registration_note": "Separately bound stage manifest; each stage is "
                             "independently hashed and independently released. "
                             "No stage may be launched from this file.",
        "authorization": {
            "pbs_authorized_by_this_manifest": 0,
            "pbs_consumed_by_this_operation": 0,
            "new_pbs_launches_authorized": 0,
            "submission_authorized": False,
            "staging_authorized": False,
            "deployment_authorized": False,
            "production_uel_replacement_authorized": False,
            "existing_allowances_modified": False,
            "automatic_retries_authorized": 0,
            "direct_qsub": False,
            "execution_entrypoint": "scripts/hpc/Invoke-Mode1Execution.ps1",
        },
        "zero_retries": {
            "automatic_retries": 0, "manual_retries": 0,
            "resubmission_under_same_authorization": False,
            "on_failure": "STOP_PACKAGE_NO_RETRY"},
        "prohibitions": common_prohib,
        "job_name": job,
        "resources": {
            "nodes": 1, "ncpus": 1, "mpi": False, "cpus_abaqus_arg": 1,
            "memory_gb_max": 16, "walltime": walltime,
            "storage_gb_max_proposal": 5,
            "storage_status": "UNQUALIFIED_PROPOSAL",
            "resource_basis": "1 CPU serial only (the UEL keeps history in "
                              "Fortran COMMON and the source is serial-only); "
                              "walltimes are the V3 proposals unchanged "
                              "(S1 00:30, S2 04:00, S3 00:30, S4 06:00) and "
                              "remain planning bounds until measured stage-2 "
                              "sizes exist.",
        },
        "launch_form_proposal_only":
            "abaqus job=%s input=%s user=%s cpus=1 memory='16 gb' "
            "interactive" % (job, os.path.basename(HOLD_DECK),
                             os.path.basename(V4_FOR)),
        "pbs_script_status": "NOT_WRITTEN__NOT_STAGED",
        "experimental_identity": ident,
        "c07_receiver_mesh": {
            "physical_element_count": NPHYS_C07,
            "deck_sha256": DECK_SHA,
            "canonical_inventory_sha256": mesh["canonical_inventory_sha256"],
            "inventory_record": "A6_V4/A6_RC03_V4_C07_RECEIVER_MESH_INVENTORY"
                                ".json",
            "changed_mesh_rule": "NREC = RL_MAXIDX = 16335 applies to this "
                                 "receiver mesh only; a changed mesh requires "
                                 "a regenerated inventory and regenerated "
                                 "manifests before any launch.",
        },
        "execution_mode_contract": {
            "descriptor_file": "cb_exec_mode_v3.txt (written by the "
                               "controller into GETOUTDIR before launch)",
            "required_files": [
                "cb_exec_mode_v3.txt",
                "cb_exec_mode_v3.sha256  (64 upper-case hex of the descriptor "
                "bytes)",
                "cb_attempt_auth_v1.txt",
                "cb_attempt_auth_v1.sha256  (64 upper-case hex of the "
                "authorisation bytes)"],
            "descriptor_content_fresh": [
                "A6EXECMODE v3", "mode=FRESH", "job=%s" % job,
                "pred=NONE", "nphys=16335", "pred_dir=NONE",
                "campaign=C3_C07_HOLD_GATE_QUALIFICATION_V1",
                "operation=" + OPERATION,
                "uel_sha256=" + V4_SHA,
                "uel_anchor_sha256=" + V4_ANCHOR,
                "deck_sha256=" + DECK_SHA,
                "mesh_sha256=<canonical mesh inventory sha256>",
                "pred_reservation=NONE", "hold_step=0", "hold_inc=0",
                "snapshot_sha256=NONE", "receipt_sha256=NONE",
                "schema=A6CBSTATE_v2", "marker_bytes=<measured 4 or 8>",
                "attempt=<attempt id>", "auth_sha256=<sha of the auth file>",
                "auth_digest_file=cb_attempt_auth_v1.sha256"],
            "descriptor_content_restart": [
                "A6EXECMODE v3", "mode=RESTART", "job=%s" % job,
                "pred=<stage-2 hold job name>", "nphys=16335",
                "pred_dir=SAME | <absolute predecessor directory>",
                "campaign=...", "operation=" + OPERATION,
                "uel_sha256=" + V4_SHA,
                "uel_anchor_sha256=" + V4_ANCHOR,
                "deck_sha256=" + DECK_SHA,
                "mesh_sha256=<canonical mesh inventory sha256>",
                "pred_reservation=<the authentic stage-2 reservation id>",
                "hold_step=1", "hold_inc=<stage-2 terminal accepted inc>",
                "snapshot_sha256=<sha256 of cb_committed_state_v2.bin>",
                "receipt_sha256=<sha256 of cb_hold_receipt_v2.manifest>",
                "schema=A6CBSTATE_v2", "marker_bytes=<measured 4 or 8>",
                "attempt=<attempt id>", "auth_sha256=<sha of the auth file>",
                "auth_digest_file=cb_attempt_auth_v1.sha256"],
            "why_required": "V4 authenticated execution mode and controller "
                            "binding; see "
                            "A6_V4/A6_RC03_V4_DESCRIPTOR_AUTHENTICATION_AND_"
                            "CONTROLLER_BINDING.json",
        },
        "input_identity": {"hold_only_deck": {
            "path": os.path.relpath(HOLD_DECK, REPO).replace("\\", "/"),
            "sha256": HOLD_DECK_SHA,
            "bytes": os.path.getsize(HOLD_DECK)}, "hold_uel": ident},
        "acceptance_criteria": ac,
        "stop_conditions": [
            "STOP-1: any acceptance criterion failure, missing or malformed "
            "contract file, snapshot or receipt, NREC != 16335, "
            "non-completion, gate criterion failure, or ambiguous receipt.",
            "STOP-2: absence of the snapshot OR of the finalised receipt is a "
            "failed stage-2 qualification.",
            "STOP-3: no retry; the package terminates.",
            "STOP-4: any 'A6-FATAL' line, any XIT, any second restoration or "
            "any publication in a restored lifecycle terminates the package.",
        ],
        "next_stage_gate": "Stage %d may be released only with an authentic "
                           "stage-%d PASS receipt AND the exact pinned "
                           "sha256 values AND a new finite once-only "
                           "authorization." % (stage + 1, stage)
        if stage < 4 else "Stage 4 is the final stage of this package.",
    }


# ----------------------------------------------------------------------
def main():
    os.makedirs(V4DIR, exist_ok=True)
    os.makedirs(MAN_DIR, exist_ok=True)
    res = json.load(open(RESULTS, encoding="utf-8"))
    T = res
    written = []

    def _nf(t):
        return t.get("n_failed", sum(
            1 for v in t.get("subcases", {}).values()
            if isinstance(v, dict) and v.get("ok") is False))


    frozen_sha = sha_file(FROZEN)
    v3_sha = sha_file(V3_FOR)
    v1_sha = sha_file(V1_FOR)
    v4_sha = sha_file(V4_FOR)
    assert frozen_sha == FROZEN_SHA, "frozen UEL changed"
    assert v3_sha == V3_SHA, "V3 UEL changed"
    assert v1_sha == V1_SHA, "V1 UEL changed"
    assert v4_sha == V4_SHA, "V4 UEL unexpected: " + v4_sha

    mesh = mesh_inventory()
    written.append(dump(os.path.join(V4DIR,
                        "A6_RC03_V4_C07_RECEIVER_MESH_INVENTORY.json"),
                        dict(mesh, record="A6_RC03_V4_C07_RECEIVER_MESH_"
                                          "INVENTORY",
                             operation_id=OPERATION,
                             executor_agent="AGENT_06",
                             prepared_utc_date=DATE, review_consumed=REVIEW)))

    # ---- diffs --------------------------------------------------------
    def diff_write(a_path, b_path, out_name, la, lb):
        a = open(a_path, "rb").read().decode("latin-1").splitlines(True)
        b = open(b_path, "rb").read().decode("latin-1").splitlines(True)
        d = "".join(difflib.unified_diff(a, b, la, lb))
        p = os.path.join(V4DIR, out_name)
        with open(p, "w", encoding="latin-1", newline="\n") as fh:
            fh.write(d)
        return {"path": os.path.relpath(p, PKG).replace("\\", "/"),
                "sha256": sha_file(p), "bytes": os.path.getsize(p),
                "lines": d.count("\n")}

    d_frozen = diff_write(FROZEN, V4_FOR,
                          "A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_RC03_V4_V1.diff",
                          "frozen_CE8D5EDC/f42_mixed_uel.for",
                          "rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for")
    d_v3 = diff_write(V3_FOR, V4_FOR,
                      "A6_UELL_SOURCE_DIFF_RC03_V3_TO_RC03_V4_V1.diff",
                      "rc03_v3/f42_mixed_uel_restart_aware_rc03_v3.for",
                      "rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for")
    written += [d_frozen, d_v3]

    ident = {
        "record": "A6_RC03_V4_EXPERIMENTAL_IDENTITY",
        "identity_role": "RC03_V4_EXPERIMENTAL_IDENTITY__SINGLE_IDENTITY_FOR_"
                         "ALL_FOUR_STAGES",
        "path": os.path.relpath(V4_FOR, PKG).replace("\\", "/"),
        "sha256": v4_sha,
        "bytes": os.path.getsize(V4_FOR),
        "lines": open(V4_FOR, "rb").read().decode("latin-1").count("\n"),
        "uel_anchor_sha256": V4_ANCHOR,
        "anchor_rule": "SHA-256 of the V4 source bytes with the 64 hex digits "
                       "assigned to A6_UEL_ANCHOR replaced by 64 '0' "
                       "characters",
        "supersedes": {
            "path": os.path.relpath(V3_FOR, PKG).replace("\\", "/"),
            "sha256": V3_SHA,
            "status": "ACCEPTED_OFFLINE_PREDECESSOR__BYTE_PRESERVED__MUST_NOT_"
                      "RUN_AS_V4"},
        "superseded_history": {
            "path": os.path.relpath(V1_FOR, PKG).replace("\\", "/"),
            "sha256": V1_SHA,
            "status": "SUPERSEDED_HISTORY__BYTE_PRESERVED__MUST_NOT_RUN"},
        "source_diff_from_frozen": d_frozen,
        "source_diff_from_v3": d_v3,
        "built_from": {
            "frozen_baseline": os.path.relpath(FROZEN, REPO).replace("\\", "/"),
            "frozen_sha256": FROZEN_SHA,
            "builder": "build/A6_BUILD_RC03_V4_SOURCE.py",
            "builder_sha256": sha_file(os.path.join(
                HERE, "A6_BUILD_RC03_V4_SOURCE.py"))},
        "status": "EXPERIMENTAL_CANDIDATE__OFFLINE_TESTED__NOT_QUALIFIED_FOR_"
                  "EXECUTION",
        "offline_evidence": "A6_V4/A6_OFFLINE_TEST_RESULTS_V4_RC03.json",
    }

    # ---- deliverable 1 + 10 ------------------------------------------
    written.append(dump(
        os.path.join(V4DIR, "A6_RC03_V4_CANDIDATE_IDENTITY_AND_SOURCE_DIFF"
                            ".json"),
        {
            "record": "A6_RC03_V4_CANDIDATE_IDENTITY_AND_SOURCE_DIFF",
            "operation_id": OPERATION, "executor_agent": "AGENT_06",
            "prepared_utc_date": DATE, "review_consumed": REVIEW,
            "boundary": "OFFLINE_ONLY: 0 PBS, 0 solver runs, 0 SSH, no "
                        "staging, no deployment, no production UEL "
                        "replacement, no production controller change, no "
                        "automatic retries, no multicore UEL execution, no "
                        "threshold change.",
            "independent_reverification": {
                "frozen_production_uel_sha256_recomputed": frozen_sha,
                "frozen_production_uel_sha256_expected": FROZEN_SHA,
                "frozen_preserved": frozen_sha == FROZEN_SHA,
                "accepted_v3_sha256_recomputed": v3_sha,
                "accepted_v3_sha256_expected": V3_SHA,
                "v3_preserved": v3_sha == V3_SHA,
                "v3_diff_sha256": sha_file(os.path.join(
                    PKG, "A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_RC03_V3_V1.diff")),
                "v1_superseded_sha256_recomputed": v1_sha,
                "v1_preserved": v1_sha == V1_SHA,
                "hold_only_deck_sha256_recomputed": sha_file(HOLD_DECK),
                "hold_only_deck_expected": HOLD_DECK_SHA,
                "hold_only_deck_preserved": sha_file(HOLD_DECK)
                == HOLD_DECK_SHA,
                "new_v4_identity_created": True,
                "v3_file_not_overwritten": True,
            },
            "source_change_decision": {
                "decision": "NEW_IDENTITY_REQUIRED",
                "reason": "four offline defects were found in the accepted "
                          "735722C8 source and are fixed only in the new "
                          "identity",
                "defects": [
                    {"id": "V4-DEFECT-01", "finding": "ORCH51-A6-03",
                     "summary": "the LOP=0 branch unconditionally called "
                                "IZERO_STATE and reset RL_STAGE/RL_NREC/"
                                "RL_MAXIDX/RL_WSTEP/RL_WINC/RL_SNAPDONE and "
                                "re-opened the energy CSV. A second LOP=0 in "
                                "an already initialised process therefore "
                                "erased the committed image and the write "
                                "bookkeeping and silently restored a fresh "
                                "zero state.",
                     "evidence": "T06 s8: the accepted V3 executable "
                                 "evaluates the next increment after a "
                                 "duplicate initialisation callback and "
                                 "accepts the sequence (rc 0); the V4 "
                                 "executable records code 56, keeps the "
                                 "committed image and refuses the UEL.",
                     "fix": "V4-C2"},
                    {"id": "V4-DEFECT-02", "finding": "ORCH51-A6-07",
                     "summary": "the four energy arrays had no accepted-"
                                "increment commit, so a value produced by a "
                                "rejected increment could reach the published "
                                "terminal checkpoint when that element is not "
                                "re-evaluated in the accepted increment.",
                     "evidence": "T08: the V3 executable publishes "
                                 "E_FRAC(phys6)=0.0018302613616406253 (the "
                                 "rejected value) while the V4 executable "
                                 "publishes 0.001829496201640625 (the "
                                 "accepted committed value).",
                     "fix": "V4-C3/C4/C6/C9/C10/C14/C15/C16"},
                    {"id": "V4-DEFECT-03", "finding": "ORCH51-A6-05",
                     "summary": "the v2 execution-mode descriptor carried no "
                                "controller binding at all: a copied, edited "
                                "or self-consistent but unauthorised "
                                "descriptor permitted restart.",
                     "evidence": "T05: 30 rejection subcases, each with a "
                                 "distinct fail-closed code.",
                     "fix": "V4-C20 (descriptor v3 + attempt authorisation + "
                            "full-file SHA-256 bindings)"},
                    {"id": "V4-DEFECT-04", "finding": "ORCH51-A6-06",
                     "summary": "the receipt was published directly to its "
                                "final name with no pre-publication "
                                "self-authentication and no guard against a "
                                "receipt already existing at publication "
                                "time.",
                     "evidence": "T09 + T04 (no .tmp left; code 57 is "
                                 "defence in depth).",
                     "fix": "V4-C8/C11/C12 (temporary receipt, re-"
                            "authentication, copy, re-authentication)"},
                ]},
            "immutable_artifact_identities": ident,
            "regenerated_manifests": {
                "package": "A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1",
                "index": "A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/"
                         "ALT_A1_V4_MANIFEST_INDEX.json",
            },
            "preserved_unchanged": [
                "frozen production UEL CE8D5EDC and all its copies",
                "restart_variant_rc03/f42_mixed_uel_restart_aware_rc03_v3.for "
                "(735722C8)",
                "restart_variant/f42_mixed_uel_restart_aware_v1.for "
                "(C1364CE1, must-not-run)",
                "every V1/V2/V3 record, manifest, diff, test script and "
                "result file",
                "offline_tests/run_c07_rc03_matrix_v3.py, "
                "A6_C07RC03_DRIVER.F90, run_t43_matrix.py, "
                "A6_T43_DRIVER.F90, A6_HARNESS_STUBS.F90, ABA_PARAM.INC",
                "hold_only_deck, hold_gate_candidate, all files of Agents 1-5",
            ],
        }))

    # ---- deliverable 2 ------------------------------------------------
    t6 = T["T06_callback_sequence_acceptance_matrix"]
    written.append(dump(
        os.path.join(V4DIR, "A6_RC03_V4_CALLBACK_SEQUENCE_MATRIX.json"),
        {
            "record": "A6_RC03_V4_CALLBACK_SEQUENCE_MATRIX",
            "finding": "ORCH51-A6-03", "operation_id": OPERATION,
            "executor_agent": "AGENT_06", "prepared_utc_date": DATE,
            "review_consumed": REVIEW,
            "acceptance_criterion": "every supported native callback sequence "
                                    "preserves exactly one authenticated "
                                    "restoration; every unsupported or "
                                    "contradictory sequence terminates "
                                    "before constitutive evaluation; no "
                                    "callback erases a previously recorded "
                                    "failure or silently restores fresh zero "
                                    "state.",
            "source_inspection": {
                "IZERO_STATE": "zeroes SV_PHASE_COMMITTED/TRIAL, "
                               "SV_H_COMMITTED/TRIAL, SV_E_FRAC, SV_E_ELAS, "
                               "SV_PSI_F, SV_PSI_E and the new committed "
                               "energy image, RL_SEEN, RL_ETYPE, RL_CDIG, "
                               "RL_CDIG_R. It touches no lifecycle latch "
                               "(static audit in T07).",
                "IAUTH_MODE": "first call only (IF (RL_MODEOK .NE. 0) "
                              "RETURN); sets RL_MODEOK=-1 before parsing and "
                              "1 only after every binding is authenticated, "
                              "so a failure can never be re-attempted or "
                              "cleared.",
                "lifecycle_common_initialisation": "no BLOCK DATA and no DATA "
                                                   "initialisation: every "
                                                   "lifecycle COMMON variable "
                                                   "starts at 0 in a fresh "
                                                   "process (static audit "
                                                   "T07).",
                "lop0_branch": "V4-C2 makes LOP=0 a first-product event. If "
                               "RL_MODEOK is already set the branch records "
                               "code 56, arms the abort and returns without "
                               "touching state, counters, CSV or mode.",
                "lop4_success_path": "LOP=4 -> RL_FAIL/RL_ARMED zero -> "
                                     "RL_LOP4 zero -> latch RL_LOP4=1 -> "
                                     "IZERO_STATE -> stage 3 -> IAUTH_MODE "
                                     "(returns immediately if already "
                                     "authenticated) -> mode must be "
                                     "RESTART -> IRESTORE_STATE: receipt "
                                     "authentication, snapshot validation, "
                                     "receipt/snapshot cross-binding, "
                                     "full-file SHA-256 of both files, hold "
                                     "step/increment binding, attempt "
                                     "binding -> stage 2, RL_ARMED=0. "
                                     "Exactly one restoration is possible "
                                     "because RL_LOP4 is latched.",
            },
            "subcases": t6["subcases"],
            "n_subcases": t6["n_subcases"],
            "n_failed": _nf(t6),
            "superseded_v3_behaviour_on_the_same_sequences":
                t6["superseded_v3_behaviour_on_the_same_sequences"],
            "verdict": t6["verdict"],
            "declared_native_residual": [
                "the sequence delivered natively by Abaqus for this UEL is "
                "not observable offline: whether a *RESTART, READ job "
                "delivers LOP=4 only, LOP=0 only, or LOP=0 then LOP=4, and "
                "whether LOP=0 is ever delivered more than once per process",
                "a native LOP=0 delivered twice would now terminate the job "
                "with code 56 (fail-closed); stage 3/4 must record the exact "
                "LOP sequence delivered (AC3-4)",
            ],
        }))

    # ---- deliverable 3 ------------------------------------------------
    t7 = T["T07_failure_latch_persistence"]
    written.append(dump(
        os.path.join(V4DIR, "A6_RC03_V4_FAILURE_LATCH_PERSISTENCE.json"),
        {
            "record": "A6_RC03_V4_FAILURE_LATCH_PERSISTENCE",
            "finding": "ORCH51-A6-03 (failure-latch part)",
            "operation_id": OPERATION, "executor_agent": "AGENT_06",
            "prepared_utc_date": DATE, "review_consumed": REVIEW,
            "latch_variables": ["RL_FAIL", "RL_ARMED", "RL_LOP4",
                                "RL_MODEOK"],
            "mechanism": "RL_FAIL holds the FIRST recorded failure code; "
                         "every later lifecycle callback either refuses to "
                         "overwrite it (IF (RL_FAIL .EQ. 0) RL_FAIL = nn) or "
                         "returns before assigning it (IAUTH_MODE returns "
                         "immediately when RL_MODEOK .NE. 0). RL_ARMED is "
                         "monotone: once set, the UEL guard refuses every "
                         "constitutive evaluation with CALL XIT. RL_LOP4 is "
                         "set once at the first LOP=4 and makes a second "
                         "restoration impossible. RL_MODEOK is both the "
                         "'already initialised' marker and the mode-"
                         "authentication latch.",
            "static_audit": t7["static_audit"],
            "entry_paths_covered": t7["entry_paths_covered"],
            "subcases": t7["subcases"],
            "n_subcases": t7["n_subcases"], "n_failed": _nf(t7),
            "verdict": t7["verdict"],
            "restart_callback_before_fresh_init": {
                "covered": True,
                "subcase": "T06 s2_lop4_without_lop0",
                "result": "LOP=4 as the very first callback restores "
                          "successfully (stage 2, fail 0, RL_LOP4=1) because "
                          "IAUTH_MODE parses the descriptor itself and "
                          "PROBE_MARKER measures the record format itself.",
            },
            "conclusions": [
                "no tested entry path can clear or overwrite a recorded "
                "failure",
                "IZERO_STATE never assigns RL_FAIL, RL_ARMED, RL_LOP4 or "
                "RL_MODEOK",
                "IAUTH_MODE cannot be re-run: a failed authentication leaves "
                "RL_MODEOK=-1 for the rest of the process",
                "the UEL guard is the single termination point for every "
                "latched failure (CALL XIT before any constitutive "
                "evaluation)",
            ],
        }))

    # ---- deliverable 4 ------------------------------------------------
    t5 = T["T05_descriptor_authentication_and_controller_binding"]
    written.append(dump(
        os.path.join(V4DIR,
                     "A6_RC03_V4_DESCRIPTOR_AUTHENTICATION_AND_CONTROLLER_"
                     "BINDING.json"),
        {
            "record": "A6_RC03_V4_DESCRIPTOR_AUTHENTICATION_AND_CONTROLLER_"
                      "BINDING",
            "finding": "ORCH51-A6-05", "operation_id": OPERATION,
            "executor_agent": "AGENT_06", "prepared_utc_date": DATE,
            "review_consumed": REVIEW,
            "mandatory_bindings": [
                {"binding": "campaign/operation identity",
                 "descriptor_field": "campaign= , operation=",
                 "enforced_by": "UEL cross-check against the attempt "
                                "authorisation (code 69); controller "
                                "authenticity is a controller property"},
                {"binding": "exact experimental UEL SHA256",
                 "descriptor_field": "uel_sha256= , uel_anchor_sha256=",
                 "enforced_by": "UEL: uel_anchor_sha256 must equal the "
                                "content-hash anchor compiled into the source "
                                "(code 65). Controller: uel_sha256 is the "
                                "exact .for sha256 recorded in the "
                                "authenticated execution receipt."},
                {"binding": "exact receiver deck identity",
                 "descriptor_field": "deck_sha256=",
                 "enforced_by": "UEL cross-check descriptor<->authorisation "
                                "(code 69); the deck sha256 itself is "
                                "controller-enforced"},
                {"binding": "exact receiver mesh identity",
                 "descriptor_field": "mesh_sha256=",
                 "enforced_by": "UEL cross-check descriptor<->authorisation "
                                "(code 69) plus the per-element mesh digest "
                                "check at the first restored evaluation "
                                "(code XIT on mismatch) and the nphys "
                                "binding (PROPS(6) vs descriptor, XIT)"},
                {"binding": "authentic predecessor job ID / reservation",
                 "descriptor_field": "pred= , pred_reservation=",
                 "enforced_by": "UEL: receipt hold_job must equal pred= "
                                "(code 35). pred_reservation is cross-checked "
                                "descriptor<->authorisation (code 69); its "
                                "authenticity is controller-enforced."},
                {"binding": "terminal accepted hold step / increment",
                 "descriptor_field": "hold_step= , hold_inc=",
                 "enforced_by": "UEL: must equal the snapshot header values "
                                "(code 70) which in turn equal the receipt "
                                "(code 40) and require step == 1"},
                {"binding": "snapshot path + full byte hash",
                 "descriptor_field": "pred_dir= (path) , snapshot_sha256=",
                 "enforced_by": "UEL: resolved path must equal the receipt's "
                                "declared dir and snapshot_path (code 39); "
                                "ISHA256_FILE over the exact snapshot bytes "
                                "must equal snapshot_sha256 (code 70)"},
                {"binding": "snapshot schema / compiler-format identity",
                 "descriptor_field": "schema= , marker_bytes=",
                 "enforced_by": "UEL: schema must be A6CBSTATE_v2 (code 67); "
                                "marker_bytes must equal the measured "
                                "sequential-unformatted record marker of the "
                                "active build (code 66)"},
                {"binding": "authenticated hold acceptance receipt",
                 "descriptor_field": "receipt_sha256=",
                 "enforced_by": "UEL: ISHA256_FILE over the exact receipt "
                                "bytes must equal receipt_sha256 (code 70) "
                                "and the receipt must pass its own "
                                "authentication (codes 31-34, 61)"},
                {"binding": "attempt-local controller authorization",
                 "descriptor_field": "attempt= , auth_sha256= , "
                                     "auth_digest_file=",
                 "enforced_by": "UEL: cb_attempt_auth_v1.txt must exist, its "
                                "full-file SHA-256 must equal auth_sha256 and "
                                "the value in cb_attempt_auth_v1.sha256 (code "
                                "68); every mapped field of the authorisation "
                                "must equal the descriptor (code 69)"},
            ],
            "descriptor_vs_controller_authentication": {
                "descriptor": "a declaration of the attempt, written into "
                              "GETOUTDIR by the controller; it is NOT a "
                              "credential",
                "what_the_uel_enforces": "structural validity, self-digest "
                                         "against cb_exec_mode_v3.sha256, "
                                         "the compiled source anchor, the "
                                         "measured record marker, the schema, "
                                         "the attempt-authorisation digest "
                                         "and field-by-field agreement, and "
                                         "the full-file SHA-256 of the "
                                         "snapshot and receipt it actually "
                                         "reads",
                "what_only_the_controller_enforces": "that the campaign, "
                                                     "operation, deck sha256, "
                                                     "mesh sha256, "
                                                     "pred_reservation and "
                                                     "attempt authorization "
                                                     "were genuinely granted "
                                                     "once, and that the "
                                                     "descriptor and "
                                                     "authorisation bytes are "
                                                     "the ones recorded in the "
                                                     "authenticated execution "
                                                     "receipt",
                "residual": "a fully self-consistent forged bundle "
                            "(descriptor + sha256 + authorisation + sha256 + a "
                            "genuine predecessor pair) satisfies every UEL "
                            "check. The UEL has no secret and cannot "
                            "distinguish it. Mitigation: filesystem control of "
                            "the scratch directory, the controller's "
                            "once-only launch accounting and the sha256 of all "
                            "five contract files recorded in the "
                            "authenticated execution receipt.",
            },
            "subcases": t5["subcases"],
            "n_subcases": t5["n_subcases"], "n_failed": _nf(t5),
            "uel_sha256_enforcement": t5["uel_sha256_enforcement"],
            "verdict": t5["verdict"],
        }))

    # ---- deliverable 5 ------------------------------------------------
    t9 = T["T09_snapshot_receipt_publication_and_crash_consistency"]
    written.append(dump(
        os.path.join(V4DIR,
                     "A6_RC03_V4_SNAPSHOT_RECEIPT_PUBLICATION_TESTS.json"),
        {
            "record": "A6_RC03_V4_SNAPSHOT_RECEIPT_PUBLICATION_TESTS",
            "finding": "ORCH51-A6-06", "operation_id": OPERATION,
            "executor_agent": "AGENT_06", "prepared_utc_date": DATE,
            "review_consumed": REVIEW,
            "creation_sequence_verified": [
                "1 IWRITE_SNAPSHOT refuses unless stage 1, mode FRESH, "
                "RL_SNAPDONE=0 and no receipt manifest is present (code 57)",
                "2 payload written to cb_committed_state_v2.bin "
                "(sequential unformatted, STATUS='REPLACE'), records 1..11, "
                "CLOSE",
                "3 INQUIRE(SIZE) compared with 156 + 88*NREC + 22*marker",
                "4 payload reopened and fully re-validated by IREAD_SNAPSHOT "
                "(header, trailer, digest, identities, type masks, mesh "
                "digests, finiteness, byte accounting, no trailing data)",
                "5 receipt written to cb_hold_receipt_v2.manifest.tmp, CLOSE",
                "6 the temporary receipt is re-authenticated by IREAD_RECEIPT "
                "(code 62 on failure)",
                "7 the validated receipt is copied line-by-line to "
                "cb_hold_receipt_v2.manifest (ICOPY_TEXT, code 63), the "
                "temporary file is deleted",
                "8 the final receipt is re-authenticated again (code 63)",
                "9 only then RL_SNAPDONE=1 and RL_NWRITE+1",
            ],
            "stale_file_handling": [
                "a FRESH job refuses to start when a receipt manifest is "
                "already present in GETOUTDIR (code 52)",
                "a restored lifecycle never publishes (IWRITE_SNAPSHOT "
                "refuses, stage/mode guards and RL_SNAPDONE=1)",
                "a payload without a receipt is not a publication token "
                "(code 31)",
                "a receipt without a valid payload is refused (codes 11-27)",
                "a leftover .tmp receipt is not a publication token (code 31 "
                "when no final receipt exists)",
            ],
            "subcases": t9["subcases"], "n_subcases": t9["n_subcases"],
            "n_failed": _nf(t9), "verdict": t9["verdict"],
            "known_limitation": "Fortran 77 offers no portable atomic rename; "
                                "publication is token-based (the finalised "
                                "receipt is the token) with a validated "
                                "temporary copy. The controller must record "
                                "and re-verify the external sha256 of both "
                                "files.",
        }))

    # ---- deliverable 6 ------------------------------------------------
    t8 = T["T08_committed_state_inventory_and_provenance"]
    written.append(dump(
        os.path.join(V4DIR,
                     "A6_RC03_V4_COMMITTED_STATE_INVENTORY_AND_PROVENANCE"
                     ".json"),
        {
            "record": "A6_RC03_V4_COMMITTED_STATE_INVENTORY_AND_PROVENANCE",
            "finding": "ORCH51-A6-07", "operation_id": OPERATION,
            "executor_agent": "AGENT_06", "prepared_utc_date": DATE,
            "review_consumed": REVIEW,
            "quantity_table": [
                {"quantity": "SV_H_COMMITTED(1..NREC,1..4)", "role": "history "
                 "field H per Gauss point", "written_by": "UEL (SV_H_TRIAL) "
                 "then LOP=2 commit", "committed_at": "LOP=2 accepted "
                 "increment", "used_by_first_restarted_residual_tangent": True,
                 "rejected_increment_isolated": True},
                {"quantity": "SV_PHASE_COMMITTED(1..NREC)", "role": "phase "
                 "field d", "written_by": "UEL (SV_PHASE_TRIAL) then LOP=2",
                 "committed_at": "LOP=2", "used_by_first_restarted_residual_"
                 "tangent": True, "rejected_increment_isolated": True},
                {"quantity": "SV_E_FRAC / SV_E_ELAS / SV_PSI_F / SV_PSI_E",
                 "role": "element energy and energy density (ENERGY(2)/"
                         "ENERGY(7), CSV totals, UMAT STATEV(17)-(20))",
                 "written_by": "UEL (trial image) then LOP=2 commit into "
                               "SV_*_C (NEW in V4)",
                 "committed_at": "LOP=2", "used_by_first_restarted_residual_"
                 "tangent": False,
                 "used_by": "observation only (CSV, UMAT, snapshot digest)",
                 "rejected_increment_isolated": True,
                 "note": "V3 had no committed image for these four arrays; "
                         "V4 adds one (defect V4-DEFECT-02)"},
                {"quantity": "RL_ETYPE(1..NREC)", "role": "element-type "
                 "bitmask per physical element", "written_by": "UEL, ORed "
                 "after the restored-record validation",
                 "committed_at": "accumulated during the step; carried in the "
                 "snapshot", "used_by_first_restarted_residual_tangent": False,
                 "used_by": "type consistency gate (codes 23, XIT on "
                             "quad/tri mismatch)"},
                {"quantity": "RL_CDIG(1..NREC) / RL_CDIG_R(1..NREC)",
                 "role": "per-element coordinate/node digest",
                 "written_by": "UEL once per element (RL_SEEN latch); the "
                 "restored copy comes from the snapshot",
                 "committed_at": "snapshot", "used_by_first_restarted_"
                 "residual_tangent": False,
                 "used_by": "mesh identity gate at the first restored "
                             "evaluation"},
                {"quantity": "RL_WSTEP / RL_WINC / RL_WT1 / RL_WT2",
                 "role": "terminal accepted step, increment and times",
                 "written_by": "LOP=2", "committed_at": "LOP=2",
                 "used_by_first_restarted_residual_tangent": False,
                 "used_by": "snapshot header, receipt, restore binding (code "
                             "40/70)"},
                {"quantity": "RL_MAXIDX", "role": "highest evaluated physical "
                 "index", "written_by": "UEL", "committed_at": "continuous",
                 "used_by_first_restarted_residual_tangent": False,
                 "used_by": "coverage gate NREC = MAXIDX = nphys (code 45)"},
            ],
            "trial_state_initialisation": {
                "LOP=1": "copies the committed image into the trial image for "
                         "d, H and the four energy arrays at the start of "
                         "every increment, retry and cutback",
                "restored_lifecycle": "the per-element RL_SEEN block also "
                                      "seeds the trial H and d from the "
                                      "restored committed values once",
                "fresh_SVARS_transfer": "the frozen KSTEP==1,KINC<=1 SVARS "
                                        "load path is unchanged",
            },
            "terminal_snapshot_writer": "IWRITE_SNAPSHOT writes only the "
                                        "committed image (SV_*_COMMITTED and "
                                        "SV_*_C); no trial value and no SVARS",
            "offline_snapshot_audit": t8["snapshot"],
            "publication": t8["publication"],
            "rejected_increment_energy_commit":
                t8["rejected_increment_energy_commit"],
            "trial_state_reset_at_lop1": t8["trial_state_reset_at_lop1"],
            "c07_receiver_mesh": dict(
                t8["c07_receiver_mesh"],
                inventory=mesh,
                changed_mesh_rule="NREC = RL_MAXIDX = 16335 is a property of "
                                  "the present C07 receiver mesh only; a "
                                  "changed mesh requires a regenerated "
                                  "inventory record and regenerated stage "
                                  "manifests before any launch"),
            "coverage_rules": [
                "every physical index 1..NREC must carry an explicit element-"
                "identity record (1..NREC, no duplicate, no gap) - code 22",
                "every element type mask must be in {1,2,3,4,8,12} and must be "
                "globally consistent with the JTYPE that produced it - code 23 "
                "and XIT on quad/tri mismatch",
                "every physical element must have been actually evaluated "
                "(non-zero mesh digest) - code 24",
                "NREC must equal MAXIDX and the declared nphys - codes 45, 25",
                "every value must be finite and admissible (H >= 0, d in "
                "[0,1] up to the formulation bound, energies >= 0) - code 20",
            ],
            "verdict": t8["verdict"],
        }))

    # ---- deliverable 7 ------------------------------------------------
    t10 = T["T10_equivalence_and_rollback_regression"]
    written.append(dump(
        os.path.join(V4DIR,
                     "A6_RC03_V4_FOCUSED_EQUIVALENCE_AND_ROLLBACK_REGRESSION"
                     ".json"),
        {
            "record": "A6_RC03_V4_FOCUSED_EQUIVALENCE_AND_ROLLBACK_REGRESSION",
            "operation_id": OPERATION, "executor_agent": "AGENT_06",
            "prepared_utc_date": DATE, "review_consumed": REVIEW,
            "criterion": "registered equivalence criterion: BIT-IDENTICAL "
                         "element response (SVARS(1..18), RHS, AMATRIX, "
                         "ENERGY as exact IEEE-754 bit patterns, Z16) plus "
                         "identical committed state and identical published "
                         "terminal snapshot against the frozen CE8D5EDC "
                         "reference and against the accepted V3 publication.",
            "model": "4 quad phase + 2 tri phase + 4 quad mech + 2 tri mech "
                     "(6 physical elements): quad and tri, nonzero "
                     "transferred SVARS, evolving history, accepted "
                     "increments and a rejected-increment cutback",
            "subcases": t10["subcases"],
            "verdict": t10["verdict"],
            "note": "this establishes source-level numerical identity of the "
                    "constitutive response on synthetic inputs. It does not "
                    "establish native Abaqus equivalence of a restarted "
                    "analysis.",
        }))

    # ---- deliverable 8 ------------------------------------------------
    questions = [
        {"id": "Q1", "question": "Which lifecycle events does Abaqus deliver "
         "to UEXTERNALDB for this model, and in which order, for a *RESTART, "
         "READ job (LOP=4 only, LOP=0 only, or LOP=0 then LOP=4)? Does LOP=0 "
         "ever arrive more than once in one process?",
         "observable": "the A6-MODE / A6-RESTORE lines and the sequence of "
                       "lifecycle dispatches recorded in .msg/.log/unit 7",
         "stage_criterion": "AC3-4 and AC3-5 (stage 3 datacheck): exactly one "
                            "LOP=4, no A6-FATAL, exactly one A6-RESTORE "
                            "success line; a repeated LOP=0 would produce "
                            "code 56 and fail the stage"},
        {"id": "Q2", "question": "Is UEXTERNALDB invoked at all during a "
         "datacheck (stage 1 / stage 3)?",
         "observable": "presence or absence of the A6-MODE line in the stage "
                       "1 and stage 3 logs",
         "stage_criterion": "AC1-3 and AC3-2: the stage receipt must record "
                            "UEXTERNALDB_NOT_INVOKED_IN_DATACHECK if the line "
                            "is absent; the stage still passes only if no "
                            "A6-FATAL line appears"},
        {"id": "Q3", "question": "Does Abaqus restore the UEL SVARS vector "
         "across restart for this element set, and does it overwrite the "
         "KSTEP==1/KINC<=1 SVARS load path?",
         "observable": "the first restored committed state (A6-RESTORE "
                       "digest) vs the stage-2 published digest",
         "stage_criterion": "AC4-3: the restore digest must equal the stage-2 "
                            "published digest; a mismatch fails the stage"},
        {"id": "Q4", "question": "Is the sequential-unformatted snapshot "
         "written by the Abaqus Intel Fortran build byte-compatible with the "
         "record-marker size measured at run time, and is ACCESS='STREAM' "
         "supported by that compiler for the SHA-256 helper?",
         "observable": "the 'marker_bytes=' field in the A6-SNAPSHOT line and "
                       "a clean compile of ISHA256_FILE at stage 1",
         "stage_criterion": "AC1-2 (the A6-MODE line reports mrk= 4 or 8) and "
                            "AC2-8 (the published bytes equal 156 + 88*16335 "
                            "+ 22*marker); a compile failure of the helper is "
                            "a stage-1 STOP"},
        {"id": "Q5", "question": "Does GETOUTDIR equal the directory in which "
         "the controller stages the five contract files?",
         "observable": "the 'A6-MODE: resolved descriptor path=' line and the "
                       "A6-RESTORE resolved paths",
         "stage_criterion": "AC1-2/AC2-7/AC3-2: the resolved descriptor path "
                            "must be inside the controller's directory; "
                            "otherwise the controller must set pred_dir to the "
                            "absolute predecessor directory"},
        {"id": "Q6", "question": "Does the Abaqus solver accept the *RESTART, "
         "READ continuation with NLGEOM=NO, RIKS and the removed MISESERI/"
         "MISESAVG indicators?",
         "observable": ".dat/.msg preprocessor and solver messages",
         "stage_criterion": "AC3-1 and AC4-1: clean datacheck and clean solve "
                            "with no A6-FATAL line"},
        {"id": "Q7", "question": "Does the stage-2 hold reach MAXIDX = 16335 "
         "and publish a complete snapshot and receipt at C07 scale?",
         "observable": "the A6-SNAPSHOT lines, the snapshot header and the "
                       "receipt fields",
         "stage_criterion": "AC2-8 and AC2-9: NREC = MAXIDX = nphys_decl = "
                            "16335, step = 1, inc = n_hold, ENDOFRECEIPT "
                            "present, file_bytes equal to the on-disk size"},
        {"id": "Q8", "question": "What are the RIKS restart initial "
         "equilibrium, the N_RP RF2 continuity, the LPF trace (as distinct "
         "from the cumulative arc length), the displacement scaling, the "
         "retained BC set and the first accepted forward increment?",
         "observable": ".sta/.msg LPF and RF2 values, the first forward "
                       "increment's accepted state",
         "stage_criterion": "AC4-4 and AC4-5: LPF trace recorded, lambda=0 at "
                            "the restarted equilibrium, N_RP RF2 inside "
                            "[0.4345087322112503, 0.4802464932203293]"},
        {"id": "Q9", "question": "What are the measured stage-2 restart-file "
         "and snapshot sizes, and therefore are the 5 GB storage proposal and "
         "the 04:00:00 / 06:00:00 walltime proposals adequate?",
         "observable": "the measured .res/.mdl/.stt/.prt sizes and the "
                       "advisory wall time",
         "stage_criterion": "AC2-6 and AC2-12: sizes recorded in the stage-2 "
                            "receipt; the stage-3/4 manifests may only be "
                            "released after those values are bound"},
        {"id": "Q10", "question": "Does the native build accept the 132-column "
         "fixed-form source and the INTEGER*8 SHA-256 helper without warnings "
         "that change the constitutive numerics?",
         "observable": "compiler messages and the stage-4 equivalence against "
                       "the frozen response",
         "stage_criterion": "AC1-1 (clean compile) and T10 offline "
                            "bit-identity; a compiler-induced numeric change "
                            "fails stage 4"},
        {"id": "Q11", "question": "Any physical or numerical Case 3 result of "
         "any kind.",
         "observable": "NONE - no observable claimed; no physical result is "
                       "produced by this operation",
         "stage_criterion": "NOT CLAIMED. No physical result is produced by "
                            "this operation; the C07 physical gates remain "
                            "Agent 1 blockers (ORCH48-C07-01)."},
    ]
    written.append(dump(
        os.path.join(V4DIR, "A6_RC03_V4_NATIVE_ABAQUS_OPEN_QUESTIONS.json"),
        {
            "record": "A6_RC03_V4_NATIVE_ABAQUS_OPEN_QUESTIONS",
            "finding": "ORCH51-A6-11", "operation_id": OPERATION,
            "executor_agent": "AGENT_06", "prepared_utc_date": DATE,
            "review_consumed": REVIEW,
            "boundary": "every entry below is unanswerable offline. Each is "
                        "tied to an observable and to the stage acceptance "
                        "criterion that would resolve it.",
            "questions": questions,
            "n_questions": len(questions),
            "no_offline_defect_relabelled_native_only": True,
        }))

    # ---- deliverable 9 + manifests ------------------------------------
    plan = {
        "record": "A6_RC03_V4_STAGE_QUALIFICATION_PLAN",
        "finding": "ORCH51-A6-11", "operation_id": OPERATION,
        "executor_agent": "AGENT_06", "prepared_utc_date": DATE,
        "review_consumed": REVIEW,
        "status": "PROPOSAL_ONLY__NOT_AUTHORIZED__NOT_STAGED",
        "pbs_submissions_authorized": 0, "staging": False,
        "deployment": False, "production_uel_replacement": False,
        "automatic_retries": 0, "multicore": False,
        "resource_bounds": {"nodes": 1, "ncpus": 1, "mpi": False,
                            "memory_gb_max": 16, "cpus_abaqus_arg": 1,
                            "walltimes": {"stage1": "00:30:00",
                                          "stage2": "04:00:00",
                                          "stage3": "00:30:00",
                                          "stage4": "06:00:00"}},
        "stages": [
            {"stage": 1, "kind": "HOLD_DATACHECK",
             "job_name": "c3_c07q_a1_s1_hold_dc", "walltime": "00:30:00",
             "manifest": "A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/"
                         "STAGE1_HOLD_DATACHECK_MANIFEST.json",
             "purpose": "authenticate the V4 mode contract, confirm the V4 "
                        "source compiles and runs in the native build, and "
                        "answer whether UEXTERNALDB is invoked in a "
                        "datacheck"},
            {"stage": 2, "kind": "HOLD_SOLVE",
             "job_name": "c3_c07q_a1_s2_hold_solve", "walltime": "04:00:00",
             "manifest": "A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/"
                         "STAGE2_HOLD_SOLVE_MANIFEST.json",
             "purpose": "produce the accepted terminal committed-state "
                        "snapshot and the finalised receipt at C07 scale"},
            {"stage": 3, "kind": "FORWARD_RESTART_DATACHECK",
             "job_name": "c3_c07q_a1_s3_fwd_dc", "walltime": "00:30:00",
             "manifest": "A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/"
                         "STAGE3_FORWARD_RESTART_DATACHECK_MANIFEST.json",
             "purpose": "authenticate the restart contract, bind the "
                        "predecessor pair by full-file SHA-256 and answer the "
                        "LOP-sequence question"},
            {"stage": 4, "kind": "FORWARD_RESTART_SOLVE",
             "job_name": "c3_c07q_a1_s4_fwd_solve", "walltime": "06:00:00",
             "manifest": "A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/"
                         "STAGE4_FORWARD_RESTART_SOLVE_MANIFEST.json",
             "purpose": "execute the first accepted forward increment from the "
                        "authenticated hold state and record the RIKS "
                        "observables"},
        ],
        "stage_acceptance_criteria": "per stage manifest (acceptance_criteria)",
        "stop_conditions": "per stage manifest (stop_conditions); any failure "
                           "terminates the package with no retry",
        "authorization_note": "each stage needs a new finite once-only "
                              "authorization bound to that stage manifest "
                              "sha256; no launch is authorized by this file",
        "storage": "5 GB per attempt is an UNQUALIFIED proposal pending the "
                   "measured stage-2 sizes",
    }
    written.append(dump(os.path.join(V4DIR,
                        "A6_RC03_V4_STAGE_QUALIFICATION_PLAN.json"), plan))

    stage_files = []
    spec = [(1, "HOLD_DATACHECK", "c3_c07q_a1_s1_hold_dc", "00:30:00"),
            (2, "HOLD_SOLVE", "c3_c07q_a1_s2_hold_solve", "04:00:00"),
            (3, "FORWARD_RESTART_DATACHECK", "c3_c07q_a1_s3_fwd_dc",
             "00:30:00"),
            (4, "FORWARD_RESTART_SOLVE", "c3_c07q_a1_s4_fwd_solve",
             "06:00:00")]
    for st, kind, job, wt in spec:
        m = stage_manifest(st, kind, job, wt, ident, mesh, res)
        fn = "STAGE%d_%s_MANIFEST.json" % (st, kind)
        p = os.path.join(MAN_DIR, fn)
        info = dump(p, m)
        stage_files.append({"stage": st, "stage_kind": kind, "job_name": job,
                            "file": fn, "sha256": info["sha256"],
                            "bytes": info["bytes"], "uel_sha256": V4_SHA,
                            "walltime": wt})
        written.append(info)
    index = {
        "record": "A6_ALT_A1_V4_MANIFEST_INDEX",
        "record_version": "V4",
        "operation_id": "C3_C07_HOLD_GATE_QUALIFICATION_V1",
        "package_id": "A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1",
        "executor_agent": "AGENT_06",
        "prepared_by_operation": OPERATION,
        "prepared_utc_date": DATE,
        "review_consumed": REVIEW,
        "status": "PROPOSAL_ONLY__NOT_AUTHORIZED__NOT_STAGED",
        "supersedes_package": {
            "package": "A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1",
            "index_sha256": "7FE3A0B689B2B1B19D1B07FEFC788F64459103D7418B3C4B"
                            "DCFF76B3021407C5",
            "status": "PRESERVED_BYTE_FOR_BYTE__SUPERSEDED_BY_V4"},
        "rejected_package": {
            "package": "A6_QUAL_V1_STAGE_MANIFESTS_V2",
            "status": "PRESERVED__MUST_NOT_RUN"},
        "experimental_identity": {
            "path": "models/pandey_kumar_mode1/329_agent6_c00_pipeline/"
                    "restart_variant_rc03_v4/"
                    "f42_mixed_uel_restart_aware_rc03_v4.for",
            "sha256": V4_SHA, "anchor_sha256": V4_ANCHOR,
            "supersedes": V3_SHA,
            "superseded_history": V1_SHA,
            "must_not_run": [V1_SHA, V3_SHA],
            "production_uel_preserved": FROZEN_SHA},
        "source_diffs": [d_frozen, d_v3],
        "c07_receiver_mesh":
            {"physical_element_count": NPHYS_C07,
             "canonical_inventory_sha256": mesh["canonical_inventory_sha256"]},
        "stages": stage_files,
        "controller_contract_files": [
            "cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256",
            "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256"],
        "no_pbs_authorized": True, "no_staging": True,
    }
    written.append(dump(os.path.join(MAN_DIR,
                        "ALT_A1_V4_MANIFEST_INDEX.json"), index))

    # ---- deliverable 11 ----------------------------------------------
    checklist = {
        "record": "A6_RC03_V4_PHYSICAL_RELEASE_CHECKLIST",
        "operation_id": OPERATION, "executor_agent": "AGENT_06",
        "prepared_utc_date": DATE, "review_consumed": REVIEW,
        "status": "NOT_RELEASABLE__AGENT_1_GATE_OPEN",
        "principle": "no final executable package may be bound to a C07 deck "
                     "that has not passed the original damage / history / "
                     "energy gates. Software qualification (this package) is "
                     "necessary but not sufficient.",
        "agent1_blockers_that_still_gate_release": [
            {"id": "ORCH48-C07-01", "status": "BLOCKING_INDEPENDENT_GATE",
             "summary": "common-coordinate damage irreversibility, serialized-"
                        "state accuracy, triangle 16256 history assignment and "
                        "donor-history provenance are unresolved. RC-01 is "
                        "closed at architectural level only."},
            {"id": "damage_history_energy_gates", "status": "OPEN",
             "summary": "the C07 transfer candidate must pass the original "
                        "damage irreversibility (no healing > 1e-7), history "
                        "and energy continuation gates before any "
                        "executable package is bound to it."},
        ],
        "release_preconditions": [
            "P1: an independent review has accepted the V4 identity "
            "(sha " + V4_SHA + ") and the V4 offline matrix",
            "P2: the C07 transfer candidate has PASSED the original damage / "
            "history / energy gates (Agent 1) - NOT SATISFIED TODAY",
            "P3: a new finite once-only authorization exists for each stage, "
            "bound to that stage manifest sha256",
            "P4: the controller has fixed the receiver mesh identity "
            "(canonical inventory sha " + mesh["canonical_inventory_sha256"]
            + ") and its deck sha256 (" + DECK_SHA + ") in the descriptor",
            "P5: the controller has written the five contract files and "
            "recorded their sha256 in the authenticated execution receipt",
            "P6: the production UEL CE8D5EDC is still byte-identical and has "
            "NOT been replaced",
            "P7: stages 1-2 completed with PASS receipts and the measured "
            "snapshot/receipt sha256 values are pinned for stages 3-4",
        ],
        "bindable_only_after": [
            "ORCH48-C07-01 closure with independent evidence",
            "a stage-2 PASS receipt with a complete 16335-record snapshot and "
            "a finalised receipt",
            "a stage-4 PASS receipt with exactly one authenticated restoration",
        ],
        "what_must_never_be_done": [
            "do not bind this V4 executable package to a C07 deck that has not "
            "passed the damage/history/energy gates",
            "do not substitute CE8D5EDC or 735722C8 or C1364CE1 into any stage",
            "do not hand-edit the contract files, the snapshot or the receipt",
            "do not retry a failed stage under the same authorization",
            "do not run the V4 identity on more than 1 CPU",
        ],
        "explicit_statement": "This operation authorizes no release, no "
                              "submission, no staging and no deployment. The "
                              "physical release of any C07 executable package "
                              "remains blocked by Agent 1's C07 transfer "
                              "gate and by the absence of a new "
                              "authorization.",
    }
    written.append(dump(os.path.join(V4DIR,
                        "A6_RC03_V4_PHYSICAL_RELEASE_CHECKLIST.json"),
                        checklist))

    # ---- report -------------------------------------------------------
    counts = res["SUMMARY"]["counts"]
    rep = []
    A = rep.append
    A("# A6 RC-03 V4 -- CALLBACK / PUBLICATION / CONTROLLER-BINDING CLOSURE")
    A("")
    A("Operation: `%s`" % OPERATION)
    A("Review consumed: `%s` (ORCH51-A6-03, -05, -06, -07, -11)" % REVIEW)
    A("Executor: AGENT_06   Date: %s   Boundary: OFFLINE ONLY (0 PBS, 0 "
      "solver runs, no staging, no deployment)" % DATE)
    A("")
    A("## Outcome")
    A("")
    A("* NEW experimental identity created (the accepted 735722C8 file is "
      "preserved byte-for-byte and is NOT overwritten):")
    A("  * `restart_variant_rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for` "
      "sha256 `%s`" % V4_SHA)
    A("  * UEL anchor (content hash) `%s`" % V4_ANCHOR)
    A("  * supersedes 735722C8 (must-not-run as V4); superseded history "
      "C1364CE1 remains must-not-run")
    A("* Offline matrix: %d tests, %d PASS, %d FAIL, %d DECLARED"
      % (res["SUMMARY"]["n_tests"], counts["PASS"], counts["FAIL"],
         counts["DECLARED"]))
    A("* Frozen production UEL CE8D5EDC verified byte-identical before and "
      "after.")
    A("")
    A("## Why a new identity was required")
    A("")
    A("Four offline defects in 735722C8 were found and are fixed only in V4:")
    A("")
    A("| id | finding | defect | fix |")
    A("|---|---|---|---|")
    A("| V4-DEFECT-01 | ORCH51-A6-03 | a second LOP=0 in an initialised "
      "process called IZERO_STATE, reset RL_STAGE/RL_NREC/RL_MAXIDX/"
      "RL_WSTEP/RL_WINC/RL_SNAPDONE and re-opened the energy CSV: silent "
      "fresh zero state | V4-C2 |")
    A("| V4-DEFECT-02 | ORCH51-A6-07 | the four energy arrays had no accepted-"
      "increment commit, so a rejected-increment value could be published as "
      "committed state | V4-C3/C4/C6/C9/C10/C14-C16 |")
    A("| V4-DEFECT-03 | ORCH51-A6-05 | the v2 descriptor carried no controller "
      "binding: a copied or edited descriptor permitted restart | V4-C20 |")
    A("| V4-DEFECT-04 | ORCH51-A6-06 | the receipt was published to its final "
      "name with no pre-publication self-authentication and no guard against "
      "an existing receipt | V4-C8/C11/C12 |")
    A("")
    A("## V4 deliverable map")
    A("")
    A("1. identity and source diff -> `A6_RC03_V4_CANDIDATE_IDENTITY_AND_"
      "SOURCE_DIFF.json`, `A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_RC03_V4_V1.diff`, "
      "`A6_UELL_SOURCE_DIFF_RC03_V3_TO_RC03_V4_V1.diff`")
    A("2. callback-sequence matrix -> `A6_RC03_V4_CALLBACK_SEQUENCE_MATRIX"
      ".json`")
    A("3. failure-latch persistence -> `A6_RC03_V4_FAILURE_LATCH_PERSISTENCE"
      ".json`")
    A("4. descriptor authentication and controller binding -> "
      "`A6_RC03_V4_DESCRIPTOR_AUTHENTICATION_AND_CONTROLLER_BINDING.json`")
    A("5. snapshot/receipt publication and crash consistency -> "
      "`A6_RC03_V4_SNAPSHOT_RECEIPT_PUBLICATION_TESTS.json`")
    A("6. committed-state inventory and provenance -> `A6_RC03_V4_COMMITTED_"
      "STATE_INVENTORY_AND_PROVENANCE.json`, `A6_RC03_V4_C07_RECEIVER_MESH_"
      "INVENTORY.json`")
    A("7. equivalence and rollback regression -> `A6_RC03_V4_FOCUSED_"
      "EQUIVALENCE_AND_ROLLBACK_REGRESSION.json`")
    A("8. native Abaqus open questions -> `A6_RC03_V4_NATIVE_ABAQUS_OPEN_"
      "QUESTIONS.json`")
    A("9. stage qualification plan -> `A6_RC03_V4_STAGE_QUALIFICATION_PLAN"
      ".json` and `A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/`")
    A("10. updated immutable artifact identities -> `A6_RC03_V4_CANDIDATE_"
      "IDENTITY_AND_SOURCE_DIFF.json` + `A6_RC03_V4_ARTIFACT_MANIFEST.json`")
    A("11. physical release checklist -> `A6_RC03_V4_PHYSICAL_RELEASE_"
      "CHECKLIST.json`")
    A("")
    A("## Test results")
    A("")
    for k in sorted(res):
        if k == "SUMMARY":
            continue
        A("* `%s` -- %s" % (k, res[k].get("verdict")))
    A("")
    A("## Declared (not passed tests)")
    A("")
    A("* uel_sha256 in the descriptor is controller-enforced: the UEL cannot "
      "read its own source; it enforces uel_anchor_sha256 instead")
    A("* campaign / operation / deck / mesh / reservation / attempt "
      "authorisation authenticity is controller-enforced")
    A("* a fully self-consistent forged bundle satisfies the UEL consistency "
      "checks (no secret exists inside the UEL)")
    A("* IWRITE_SNAPSHOT code 57 is defence in depth (a single-process test "
      "cannot reach it)")
    A("* the offline model has 6 physical elements; 16335 is bound in the "
      "manifests and in the inventory record")
    A("* every native Abaqus question of deliverable 8")
    A("")
    A("## Blockers")
    A("")
    A("* ORCH48-C07-01 (Agent 1) still gates any physical release of a C07 "
      "executable package")
    A("* no execution is authorized: each stage needs a new finite once-only "
      "authorization bound to its manifest sha256")
    A("* the V4 identity is offline-qualified only and is NOT qualified for "
      "execution")
    A("")
    A("## Self-hash rule")
    A("")
    A("The sha256 of this report's exact UTF-8 bytes is reported in the "
      "artifact manifest; any change requires a new record.")
    rep_path = os.path.join(V4DIR, "A6_RC03_V4_RELEASE_CLOSURE_REPORT.md")
    open(rep_path, "w", encoding="utf-8", newline="\n").write("\n".join(rep)
                                                            + "\n")
    written.append({"path": os.path.relpath(rep_path, PKG).replace("\\", "/"),
                    "sha256": sha_file(rep_path),
                    "bytes": os.path.getsize(rep_path)})

    # ---- artifact manifest -------------------------------------------
    build_files = [
        "build/A6_BUILD_RC03_V4_SOURCE.py",
        "build/A6_RC03_V4_SHA256_BLOCK.for",
        "build/A6_EMIT_RC03_V4_RECORDS.py",
        "offline_tests/A6_C07RC03_V4_DRIVER.F90",
        "offline_tests/A6_SHA_PROBE.F90",
        "offline_tests/run_c07_rc03_matrix_v4.py",
        "offline_tests/diffutil.py",
        "restart_variant_rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for",
        "A6_V4/A6_OFFLINE_TEST_RESULTS_V4_RC03.json",
    ]
    art = []
    for f in build_files:
        p = os.path.join(PKG, f)
        art.append({"path": f, "sha256": sha_file(p),
                    "bytes": os.path.getsize(p)})
    for w in written:
        if w["path"] not in [a["path"] for a in art]:
            art.append(w)
    man = {
        "record": "A6_RC03_V4_ARTIFACT_MANIFEST",
        "operation_id": OPERATION, "executor_agent": "AGENT_06",
        "prepared_utc_date": DATE, "review_consumed": REVIEW,
        "artifacts": sorted(art, key=lambda a: a["path"]),
        "n_artifacts": len(art),
        "preserved_v3_hashes": {
            "restart_variant_rc03/...rc03_v3.for": V3_SHA,
            "A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_RC03_V3_V1.diff": sha_file(
                os.path.join(PKG,
                             "A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_RC03_V3_V1.diff")),
            "A6_C07_ALT_A1_RC03_EXPERIMENTAL_FREEZE_V3.json": sha_file(
                os.path.join(PKG,
                             "A6_C07_ALT_A1_RC03_EXPERIMENTAL_FREEZE_V3.json")),
            "A6_OFFLINE_TEST_RESULTS_V3_RC03.json": sha_file(
                os.path.join(PKG, "A6_OFFLINE_TEST_RESULTS_V3_RC03.json")),
            "A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1/"
            "ALT_A1_V3_MANIFEST_INDEX.json": sha_file(
                os.path.join(PKG,
                             "A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1",
                             "ALT_A1_V3_MANIFEST_INDEX.json")),
            "frozen_production_uel": FROZEN_SHA,
        },
    }
    written.append(dump(os.path.join(V4DIR,
                        "A6_RC03_V4_ARTIFACT_MANIFEST.json"), man))

    print(json.dumps({"n_files": len(written),
                      "files": written}, indent=1))
    print("MANIFEST_SHA", sha_file(os.path.join(
        V4DIR, "A6_RC03_V4_ARTIFACT_MANIFEST.json")))


if __name__ == "__main__":
    main()
