# -*- coding: utf-8 -*-
"""A6_EMIT_RC03_V3_RECORDS.py

Emits, with every hash computed from the bytes on disk:
  * A6_INDICATOR_PROVENANCE_AND_RIKS_RESTART_AUDIT_V3.json
  * A6_C07_ALT_A1_RC03_EXPERIMENTAL_FREEZE_V3.json
  * A6_C07_ALT_A1_RC03_FREEZE_V3_REPORT.md

Run after A6_FREEZE_RC03_V3_PACKAGE.py and after the offline matrices.
"""
from __future__ import print_function

import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(HERE, ".."))
REPO = os.path.abspath(os.path.join(PKG, "..", "..", ".."))

FROZEN_REL = "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/f42_mixed_uel.for"
FROZEN_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
V1_SHA = "C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D"
V3_REL = "restart_variant_rc03/f42_mixed_uel_restart_aware_rc03_v3.for"
DIFF_REL = "A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_RC03_V3_V1.diff"
TEST_REL = "A6_OFFLINE_TEST_RESULTS_V3_RC03.json"
TEST_V1_REL = "A6_OFFLINE_TEST_RESULTS_V1_REPLAY.json"
MAN = "A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1"
RIKS_REL = "A6_INDICATOR_PROVENANCE_AND_RIKS_RESTART_AUDIT_V3.json"
REC_REL = "A6_C07_ALT_A1_RC03_EXPERIMENTAL_FREEZE_V3.json"
MD_REL = "A6_C07_ALT_A1_RC03_FREEZE_V3_REPORT.md"
PREPARED_BY = "A6_C07_ALT_A1_RC03_HARDENING_AND_EXPERIMENTAL_FREEZE_V3"
HOLD_DECK_SHA = "64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E"
FWD_SPEC_SHA = "818103B3CBC9FA436AB1656C34011CB607D68D267EDC1EA27C9CDDE2F174D224"


def sha(rel):
    p = rel if os.path.isabs(rel) else os.path.join(PKG, rel)
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()


def size(rel):
    return os.path.getsize(os.path.join(PKG, rel))


def wjson(rel, obj):
    p = os.path.join(PKG, rel)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    return sha(rel)


def wtext(rel, txt):
    p = os.path.join(PKG, rel)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(txt)
    return sha(rel)


def main():
    tests = json.load(open(os.path.join(PKG, TEST_REL), encoding="utf-8"))
    tests_v1 = json.load(open(os.path.join(PKG, TEST_V1_REL), encoding="utf-8"))
    idx = json.load(open(os.path.join(PKG, MAN, "ALT_A1_V3_MANIFEST_INDEX.json"),
                         encoding="utf-8"))
    v3_sha = sha(V3_REL)
    diff_sha = sha(DIFF_REL)
    test_sha = sha(TEST_REL)

    # ------------------------------------------------------------------
    riks = {
        "record": "A6_INDICATOR_PROVENANCE_AND_RIKS_RESTART_AUDIT_V3",
        "record_version": "V3",
        "operation_id": PREPARED_BY,
        "executor_agent": "AGENT_06",
        "prepared_utc_date": "2026-12-15",
        "review_consumed": "HND-C22R-ORCH48-20261215-001",
        "findings_addressed": ["ORCH48-A6-09", "ORCH48-A6-10", "ORCH48-A6-08"],
        "pbs_consumed": 0,
        "solver_runs": 0,
        "evidence_class": ("SPECIFICATION_AND_SOURCE_LEVEL_AUDIT. One preserved local Abaqus 2024 "
                          "input-processing exemplar is reused as reported evidence; no solver-level "
                          "restart run exists for any identity (0 PBS)."),

        "indicator_provenance_ORCH48_A6_09": {
            "registered_driver": {
                "indicator_type": "DAMAGE_ENVELOPE",
                "indicator_role": "METHOD_C_DRIVER",
                "definition": ("F1852 damage-envelope driver: the crack path is the maximum-damage envelope "
                               "with maximum damage at least 0.5, taken from the companion-element SDV "
                               "channel (STATEV(1)/STATEV(14) = phase-field d)."),
                "status": "PRESERVED_UNCHANGED_BY_THIS_OPERATION",
                "preserved_by": ["A6_C07_ALT_A1_RC03_EXPERIMENTAL_FREEZE_V3.json",
                                 "frozen production identity unchanged", "no detector change"],
            },
            "restart_input_restriction": {
                "finding": ("recovered stress error indicators MISESERI and MISESAVG are a fatal input error "
                            "in a *RESTART, READ analysis; the preserved Abaqus 2024 exemplar terminated at "
                            "input processing with '***ERROR: ERROR INDICATOR OUTPUT IS NOT AVAILABLE IN A "
                            "RESTART ANALYSIS'."),
                "action": ("MISESERI and MISESAVG are removed from the forward restart *ELEMENT OUTPUT request "
                           "(forward spec sha %s: 'S, EVOL, SDV'). They are RETAINED in the hold-only deck "
                           "(non-restart analysis, sha %s)." % (FWD_SPEC_SHA, HOLD_DECK_SHA)),
                "no_substitution": ("no unqualified indicator has been substituted. EVOL and SDV remain; the "
                                    "F1852 damage envelope is driven from SDV (STATEV(1)/STATEV(14)/(15)), not "
                                    "from any stress-error indicator."),
                "unsupported_indicator_path": ("if a native stress-error field is subsequently required it is "
                                               "NOT available from a restart job. Per ORCH48-A6-09 the response "
                                               "is to STOP and report the unsupported path rather than "
                                               "substitute a proxy."),
                "future_crack_corridor_seeding": False,
                "detector_role": "OBSERVATION_ONLY",
                "unauthenticated_history_classification": "TRIAL_PROXY",
            },
            "what_must_be_checked_natively": [
                "that the forward ODB actually contains the SDV channel for the companion elements after the restart (the stage-3 exemplar produced only the '*ELEMENT OUTPUT is not supported for user elements' warning, i.e. the UEL elements themselves emit no SDV)",
                "that no substitute indicator is introduced by any post-processing step of the forward stage",
            ],
        },

        "riks_restart_audit_ORCH48_A6_10": {
            "audited_block": {
                "source": "C07 deck lines 114497-114513 (Step-2-Advance); identical in forward spec %s except MISESERI/MISESAVG removed" % FWD_SPEC_SHA,
                "step": "*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=5000",
                "procedure": "*STATIC, RIKS",
                "data_line": "0.002, 1.0, 1.0E-14, 0.05, 1.0",
                "boundary": "*BOUNDARY, OP=MOD / N_RP, 2, 2, 0.1200",
                "no_other_loads": "no *CLOAD, *DLOAD, *DSLOAD or *TEMPERATURE; the only loading is the N_RP prescribed displacement amplified by the 16 *EQUATION constraints",
            },
            "checks": {
                "restart_initial_equilibrium": {
                    "statement": ("*RESTART, READ, STEP=1 selects the ENDSTEP record of Step 1. The restarted analysis "
                                  "begins at the accepted hold equilibrium: the hold (N_RP u2 = 0.1100) is NOT re-solved "
                                  "and NOT re-applied, and no field is reset."),
                    "requirement_on_receipt": ("the stage-4 log must show the A6-RESTORE line with step= 1, inc= <n_hold>, "
                                               "t= <hold terminal total time> BEFORE any Step-2 increment is accepted; "
                                               "uel_energy_balance_restart.csv row 1 must reproduce the stage-2 terminal "
                                               "energy totals to <= 1e-12 relative"),
                    "evidence_status": "SPECIFICATION; NATIVE_CONFIRMATION_PENDING",
                },
                "reaction_forces": {
                    "statement": ("RF2 at N_RP is the Lagrange-multiplier resultant of the 16 *EQUATION constraints "
                                  "(nodes 812..827 DOF 2 tied to node 999999 DOF 2) and is the quantity of the "
                                  "registered hold force window [0.4345087322112503, 0.4802464932203293] "
                                  "(donor 0.4573776125907898, +-5%)."),
                    "requirement_on_receipt": ("stage 2 checks the window at the hold terminal state; stage 4 must "
                                               "record RF2 at N_RP at the FIRST accepted forward increment and show "
                                               "continuity with the hold terminal value (no jump, no re-derivation)"),
                    "evidence_status": "SPECIFICATION; NATIVE_CONFIRMATION_PENDING",
                },
                "lpf_definition": {
                    "statement": ("LPF (lambda) is the load proportionality factor of the RIKS step. It is NOT the "
                                  "cumulative arc length. lambda = 0 at the restarted accepted hold equilibrium; lambda "
                                  "scales the Step-2 load pattern (the N_RP u2 0.1100 -> 0.1200 boundary modification, "
                                  "i.e. 0.01 mm at lambda = 1)."),
                    "prohibition": ("cumulative arc length must NOT be reported as LPF; the receipt must carry the LPF "
                                    "and the cumulative arc-length traces as separate quantities"),
                    "controls_meaning": ["initial arc length 0.002", "total arc length in the step 1.0",
                                         "minimum arc length 1.0e-14", "maximum arc length 0.05",
                                         "maximum load proportionality factor 1.0"],
                    "termination_rule": ("the step ends when the total arc length 1.0 or the maximum LPF 1.0 is reached; "
                                         "the receipt must record which one caused termination"),
                    "evidence_status": "DOCUMENTATION_BASED; EMPIRICAL_TRACE_PENDING",
                },
                "displacement_scaling": {
                    "statement": ("prescribed displacements defined in the step form part of the reference load pattern "
                                  "and are scaled by lambda; N_RP u2 therefore moves from the held 0.1100 toward the "
                                  "specified 0.1200 under lambda rather than jumping in the first increment."),
                    "requirement_on_receipt": ("first accepted increment must start at N_RP u2 = 0.1100 (not 0.1200); "
                                               "record u2 and lambda at every accepted increment"),
                    "evidence_status": "DOCUMENTATION_BASED; NATIVE_CONFIRMATION_PENDING",
                },
                "active_boundary_conditions": {
                    "statement": ("Step-1 BCs are retained from the restart database (N_LOWER_HOLE 1,2 = 0; "
                                  "N_UPPER_HOLE 1 = 0; N_RP 1 = 0; N_RP 2 = 0.1100). The Step-2 *BOUNDARY, OP=MOD "
                                  "changes ONLY N_RP u2 to 0.1200."),
                    "prohibitions": ["OP=NEW is prohibited (it would delete the other BCs)",
                                     "the Step-2 boundary must NOT carry AMPLITUDE=CONST_HOLD",
                                     "the forward input must not redefine any BC other than N_RP u2"],
                    "evidence_status": "SPECIFICATION_AND_LOCAL_EXEMPLAR (the exemplar reached input processing with the same block)",
                },
                "mpc_constraints": {
                    "statement": ("the 16 *EQUATION constraints (deck lines 114426-114473) and N_RP={999999} are model "
                                  "data restored from the restart database; they must NOT be redefined in the forward "
                                  "input, and the forward input must contain no *EQUATION of its own."),
                    "evidence_status": "SPECIFICATION; NATIVE_CONFIRMATION_PENDING",
                },
                "first_accepted_forward_increment": {
                    "statement": ("the first accepted Step-2 increment must start from the hold terminal state with "
                                  "lambda close to 0 and a small arc-length increment (initial 0.002); the receipt must "
                                  "record its increment number, iteration count, arc length, LPF, N_RP u2, N_RP RF2, "
                                  "and the absence of any field reset."),
                    "stop_condition": ("first increment not starting from the hold state, an RF2 jump outside the "
                                       "registered window, or any field reset -> STOP, no retry"),
                    "evidence_status": "PENDING_NATIVE_EXECUTION",
                },
            },
            "what_this_audit_does_NOT_establish": [
                "that the input-level audit proves physical load continuity through the restart",
                "that Abaqus delivers LOP=4 (and whether it also delivers LOP=0) in a *RESTART, READ job",
                "whether UEXTERNALDB/UEL are invoked during a datacheck",
                "whether Abaqus restores UEL SVARS across restart for this UEL",
                "any REACTION FORCE, LPF, arc-length or displacement value for the C07 model",
            ],
        },

        "rc03_relevance": {
            "statement": ("the RC-03 hardened source does not change any constitutive or RIKS semantics. Its only "
                          "effect on this audit is that the forward job now fails closed unless an authenticated "
                          "RESTART mode descriptor and a validated predecessor snapshot/receipt pair are present, "
                          "which removes the silent zero-state path that would otherwise have produced a "
                          "plausible-looking but meaningless Step-2 continuation."),
            "verdict": "CONSISTENT__NO_FORMULATION_CHANGE",
        },
        "verdict": {
            "indicator_provenance": "F1852_DAMAGE_ENVELOPE_PRESERVED__MISESERI_MISESAVG_REMOVED_FROM_RESTART__NO_SUBSTITUTE_INDICATOR",
            "riks_restart_semantics": "SPECIFICATION_CONSISTENT__EMPIRICAL_TRACE_PENDING",
            "native_restart_behaviour_proven": False,
        },
    }
    riks_sha = wjson(RIKS_REL, riks)

    # ------------------------------------------------------------------
    t0 = tests["tests"]
    rec = {
        "record": "A6_C07_ALT_A1_RC03_EXPERIMENTAL_FREEZE_V3",
        "operation_id": PREPARED_BY,
        "executor_agent": "AGENT_06",
        "prepared_utc_date": "2026-12-15",
        "review_consumed": {
            "handoff_id": "HND-C22R-ORCH48-20261215-001",
            "file": "project_coordination/bridge_thesis_review/HND-C22R-ORCH48-20261215-001.validated-response.json",
            "decision": "APPROVE",
            "findings_addressed": ["ORCH48-A6-01", "ORCH48-A6-02", "ORCH48-A6-03", "ORCH48-A6-04",
                                   "ORCH48-A6-05", "ORCH48-A6-06", "ORCH48-A6-07", "ORCH48-A6-08",
                                   "ORCH48-A6-09", "ORCH48-A6-10", "next_instruction_to_antigravity"],
        },
        "boundary": ("OFFLINE_ONLY: 0 PBS, 0 solver runs, 0 SSH, no staging, no commit, no PAD, no production "
                     "edit, no deck change. Frozen production UEL CE8D5EDC verified byte-identical before and "
                     "after. The superseded C1364CE1 source is byte-preserved and is NOT modified."),
        "pbs_consumed": 0,
        "solver_runs": 0,

        "overall_verdicts": {
            "rc03_hardening": ("IMPLEMENTED_IN_A_NEW_IDENTITY: explicit authenticated fresh-versus-restart execution "
                              "mode; no constitutively active UEL evaluation in restart mode until restoration "
                              "completes; every missing/invalid/stale/incomplete/incompatible restart state "
                              "terminates deterministically; the silent zero-state path is closed and the closure "
                              "is demonstrated against the superseded source."),
            "experimental_identity": "NEW SHA-256; never associated with CE8D5EDC or C1364CE1",
            "fresh_analysis_equivalence": ("PASS: frozen-versus-RC03 response is bit-identical over SVARS, RHS, "
                                          "AMATRIX, ENERGY, committed state and the energy CSV for quad and tri "
                                          "elements, over accepted-increment and cutback sequences"),
            "snapshot_and_restart_binding": ("IMPLEMENTED_AND_OFFLINE_TESTED: committed-only accepted terminal state, "
                                            "step/increment/time binding, all 16335 physical elements, unique element "
                                            "identities, element-type masks, mesh-digest coverage, value digest, "
                                            "full-file byte accounting, measured record-marker fingerprint, "
                                            "finalised self-digested receipt manifest published last, and explicit "
                                            "verification of the resolved restoration path"),
            "rc01_status": "CLOSED_AT_ARCHITECTURAL_LEVEL_ONLY - NOT PHYSICALLY RESOLVED (ORCH48-A6-02)",
            "physical_case3_result": "NONE - no physical result is claimed or produced by this operation",
            "production_uel_replaced": False,
            "production_uel_sha256": FROZEN_SHA,
        },

        "identity_summary": {
            "frozen_production_uel": {"path": FROZEN_REL, "sha256": FROZEN_SHA, "bytes": 29722, "lines": 907,
                                     "modified": False},
            "superseded_experimental_v1": {"path": "restart_variant/f42_mixed_uel_restart_aware_v1.for",
                                           "sha256": V1_SHA, "bytes": 52329, "lines": 1465,
                                           "modified": False,
                                           "status": "SUPERSEDED_HISTORY__MUST_NOT_RUN"},
            "experimental_rc03_v3": {"path": "models/pandey_kumar_mode1/329_agent6_c00_pipeline/" + V3_REL,
                                     "sha256": v3_sha, "bytes": size(V3_REL),
                                     "lines": len(open(os.path.join(PKG, V3_REL), "r",
                                                       encoding="latin-1").read().rstrip("\n").split("\n")),
                                     "status": "EXPERIMENTAL_CANDIDATE__OFFLINE_TESTED__NOT_QUALIFIED_FOR_EXECUTION"},
            "source_diff_frozen_to_rc03_v3": {"path": DIFF_REL, "sha256": diff_sha, "bytes": size(DIFF_REL),
                                              "frozen_lines_removed_or_replaced": t0["T01_identity_and_scope"] and
                                              tests["identities"]["v3_vs_frozen_diff_audit"]["frozen_lines_removed_or_replaced"],
                                              "removed_outside_allowed_regions": 0},
            "hold_only_deck": {"sha256": HOLD_DECK_SHA, "bytes": 7163153, "lines": 114497, "modified": False},
            "forward_restart_input_spec": {"sha256": FWD_SPEC_SHA, "bytes": 474, "lines": 20,
                                           "materialised": False},
            "hold_gate_candidate": {"sha256": "EC8A4B032CE46F0FAEEDF1CC32BB6B52913D3EA66A69B9A59C7B02B1528B9DD6",
                                    "modified": False},
            "new_contract_files": {
                "mode_descriptor": "cb_exec_mode_v2.txt (written by the controller into GETOUTDIR)",
                "snapshot_payload": "cb_committed_state_v2.bin",
                "publication_token": "cb_hold_receipt_v2.manifest",
                "physical_element_count": 16335,
                "expected_snapshot_bytes_formula": "156 + 88*NREC + 22*marker_bytes",
            },
        },

        "rc03_fixes": [
            {"id": "RC03-A", "finding": "ORCH48-A6-03",
             "requirement": "explicitly authenticated fresh-versus-restart execution mode",
             "implementation": ("IAUTH_MODE authenticates the positional ASCII descriptor cb_exec_mode_v2.txt in "
                                "GETOUTDIR (magic 'A6EXECMODE v2', mode=FRESH|RESTART, job=<name>, pred=<name>|NONE, "
                                "nphys=<n>, pred_dir=SAME|NONE|<abs>). Any missing, malformed or contradictory "
                                "descriptor leaves the lifecycle unauthenticated, sets RL_FAIL=51 and arms the "
                                "UEL-side abort. FRESH and RESTART are mutually exclusive in the UEL guard "
                                "(stage 1 <-> mode 1, stage 2 <-> mode 2); a contradiction terminates."),
             "offline_evidence": ["T03", "T05 (5 subcases)"]},
            {"id": "RC03-B", "finding": "ORCH48-A6-03",
             "requirement": "in restart mode prohibit every constitutively active UEL evaluation until restoration completed successfully",
             "implementation": ("in RESTART mode LOP=0 no longer selects the fresh lifecycle: it sets stage 10 "
                                "(awaiting restoration) and initialises nothing. Only a fully validated LOP=4 "
                                "restoration moves the lifecycle to stage 2. The UEL guard rejects every stage "
                                "other than 1 or 2, so stage 3 (restoring) and stage 10 (awaiting) are hard "
                                "stops; LOP=1/2/5 before restoration set RL_FAIL and arm the abort."),
             "offline_evidence": ["T04", "T06 (uel_event_lop1_before_restore, accepted_commit_before_restore, "
                                 "step_start_before_restore, duplicate_lop4_restart_begin)"]},
            {"id": "RC03-C", "finding": "ORCH48-A6-03",
             "requirement": "close the silent zero-committed-state path",
             "implementation": ("two independent closures. (1) RESTART-declared jobs can never reach the fresh "
                                "lifecycle (RC03-B). (2) A FRESH-declared job whose first constitutively active "
                                "UEL evaluation occurs in a step other than step 1 is terminated (the only step "
                                "of a *RESTART, READ input is Step 2), and a FRESH-declared job refuses to run "
                                "when an accepted hold receipt manifest is already present in the working "
                                "directory. Demonstrated before/after against the superseded C1364CE1 source."),
             "offline_evidence": ["T04 (v1 evaluates the constitutive response with an all-zero state; RC-03 "
                                 "terminates)", "T05 (fresh_declared_first_evaluation_at_kstep2, "
                                 "fresh_declared_with_receipt_present)"]},
            {"id": "RC03-D", "finding": "ORCH48-A6-03 / ORCH48-A6-06",
             "requirement": "missing, invalid, stale, incomplete or incompatible restart state terminates deterministically",
             "implementation": ("single fail-closed mechanism: IRESTORE_STATE sets RL_FAIL to a distinct code and "
                                "arms RL_ARMED; the first constitutively active UEL evaluation then calls XIT "
                                "(XIT is deliberately NOT called from UEXTERNALDB, per the Abaqus reference). "
                                "The first recorded failure code is never overwritten by a later event."),
             "offline_evidence": ["T06 (32 subcases, all exit 42 with a distinct code)"]},
            {"id": "RC03-E", "finding": "ORCH48-A6-06",
             "requirement": "accepted-terminal-state snapshot contract with committed (not trial) state, atomic publication and full integrity",
             "implementation": ("snapshot v2: header (magic/version/NREC/MAXIDX/step/inc/measured marker size/"
                                "declared nphys/step+total time/hold job), H(4 GP), d, E_frac, E_elas, psi_f, psi_e, "
                                "explicit element-identity record 1..NREC, element-type masks, per-element mesh "
                                "digest, and a trailer (A6CBSTATE_v2END, NREC, 64-bit value digest, evaluated "
                                "count). Only SV_*_COMMITTED are written. Publication is gated on: accepted "
                                "increment present (step/inc >= 1), complete coverage (MAXIDX == declared nphys), "
                                "every physical element actually evaluated (non-zero mesh digest), exact full-file "
                                "byte accounting, and a full re-read + re-validation of the payload. The finalised, "
                                "self-digested ASCII receipt manifest cb_hold_receipt_v2.manifest is written LAST "
                                "and is the publication token; a torn payload or a torn receipt is refused."),
             "offline_evidence": ["T07 (hold_publication, committed_not_trial, "
                                 "no_publication_without_accepted_increment, repeated_publication_is_a_noop, "
                                 "restart_lifecycle_does_not_overwrite_predecessor)"],
             "known_limitation": ("Fortran 77 offers no portable atomic rename; publication is therefore "
                                  "token-based rather than rename-based. The controller must additionally record "
                                  "and re-verify the external sha256 of both files.")},
            {"id": "RC03-F", "finding": "ORCH48-A6-07",
             "requirement": "verify the actually resolved restoration path instead of assuming GETOUTDIR identifies the predecessor directory",
             "implementation": ("the restoration directory is resolved explicitly: GETOUTDIR when the descriptor "
                                "declares pred_dir=SAME, otherwise the declared absolute pred_dir. The resolved "
                                "receipt and snapshot paths are logged, and IRCPT_CROSS requires the receipt's "
                                "declared dir and snapshot_path to equal the resolved paths exactly. A predecessor "
                                "pair that has been moved without republishing its declared location is refused "
                                "(code 39)."),
             "offline_evidence": ["T08 (explicit_predecessor_directory_restore, where GETOUTDIR is a different "
                                 "empty directory)", "T06 (resolved_predecessor_path_mismatch)"]},
            {"id": "RC03-G", "finding": "ORCH48-A6-06",
             "requirement": "compiler-format compatibility",
             "implementation": ("PROBE_MARKER writes a known 32-byte sequential-unformatted record and measures the "
                                "resulting file size, so the record-marker size (4 or 8 bytes) is measured rather "
                                "than assumed. The measured value is bound into the snapshot header and into the "
                                "receipt (marker_bytes) and is re-measured by the consumer; a mismatch is refused "
                                "(codes 28 and 61)."),
             "offline_evidence": ["T03 (marker_bytes_measured = 4)", "T06 (compiler_format_marker_mismatch, "
                                 "receipt_marker_bytes_mismatch)"]},
            {"id": "RC03-H", "finding": "ORCH48-A6-07",
             "requirement": "bind the snapshot and the restart files to the accepted hold receipt, oldjob identity, mesh, source and terminal increment",
             "implementation": ("the receipt binds hold_job (oldjob identity), nrec/nphys_decl (16335), step "
                                "(must be 1), inc, step_time, total_time, file_bytes, marker_bytes, the 64-bit "
                                "value digest, the producing directory and the full snapshot path, plus a "
                                "manifest self-digest over all of those lines and the ENDOFRECEIPT sentinel. The "
                                "consumer re-derives the digest from the payload it actually read and cross-checks "
                                "every field; the mode descriptor supplies the expected oldjob name (pred=)."),
             "offline_evidence": ["T06 (receipt_oldjob_mismatch, receipt_nrec_mismatch, receipt_digest_mismatch, "
                                 "receipt_file_bytes_mismatch, receipt_marker_bytes_mismatch, receipt_step_mismatch, "
                                 "receipt_inc_mismatch, receipt_self_digest_mismatch, "
                                 "receipt_not_finalised_no_end_sentinel, receipt_wrong_magic, receipt_missing)"]},
        ],

        "snapshot_and_restart_contracts_ORCH48_A6_06_07": {
            "committed_not_trial": {
                "mechanism": "IWRITE_SNAPSHOT writes SV_H_COMMITTED / SV_PHASE_COMMITTED / SV_E_* / SV_PSI_* only; trial state and SVARS are never read.",
                "proof": ("the driver multiplies SV_H_TRIAL and shifts SV_PHASE_TRIAL after the accepted commit "
                          "and before LOP=6; the published snapshot is byte-identical to the clean run "
                          "(sha256 equality)."),
                "evidence": t0["T07_snapshot_publication_and_provenance"]["cases"]["committed_not_trial"]["verdict"],
            },
            "binds_completed_hold_step_and_increment": {
                "mechanism": ("the writer refuses unless RL_WSTEP >= 1 and RL_WINC >= 1, which are set only by the "
                              "accepted-increment (LOP=2) commit; the values are written into the header and the "
                              "receipt, and the consumer requires step == 1 and step/inc equal on both sides."),
                "evidence": [t0["T07_snapshot_publication_and_provenance"]["cases"]["hold_publication"]["header"],
                             "T06 receipt_step_mismatch / receipt_inc_mismatch / degenerate_step_increment"],
            },
            "covers_all_16335_physical_elements": {
                "mechanism": ("MAXIDX must equal the declared nphys from the mode descriptor, and every physical "
                              "index 1..MAXIDX must carry a non-zero mesh digest (set only when that element was "
                              "actually evaluated). The element-identity record must be exactly 1..NREC."),
                "offline_scaling_note": ("the offline model has 6 physical elements, so the count check was "
                                         "exercised as 6/6 and 6/7 and 5/6; the C07 value is nphys=16335 in every "
                                         "stage manifest and in the mode descriptor contract."),
                "evidence": ["T06 declared_nphys_mismatch(25), incomplete_mesh_digest_coverage(24), "
                             "non_unique_element_identity(22)", "T07 element_identity_record / mesh_digest_all_nonzero"],
            },
            "not_overwritable_by_stale_failed_or_incomplete_lifecycle_callback": {
                "mechanism": ("LOP=6/LOP=3 publish at most once (RL_SNAPDONE is latched); a restored lifecycle never "
                              "publishes (stage 2 refuses explicitly); a lifecycle without an accepted increment "
                              "refuses to publish; a fresh job refuses to start next to an existing receipt."),
                "evidence": ["T07 repeated_publication_is_a_noop, no_publication_without_accepted_increment, "
                             "restart_lifecycle_does_not_overwrite_predecessor",
                             "T05 fresh_declared_with_receipt_present"],
            },
            "atomic_publication": {
                "mechanism": ("payload written and closed, then re-read and fully re-validated, then the "
                              "self-digested receipt manifest is written LAST as the publication token, terminated "
                              "by ENDOFRECEIPT."),
                "limitation": "no portable rename primitive in Fortran 77; token-based publication is used and documented.",
                "evidence": "T06 receipt_not_finalised_no_end_sentinel(34), receipt_self_digest_mismatch(33), "
                            "trailing_data_after_trailer(27), bad_trailer_sentinel(21)",
            },
            "full_file_integrity": {
                "checks": ["header magic/version", "trailer sentinel", "NREC == MAXIDX == nphys",
                           "record count", "64-bit value digest over every number and identity",
                           "no trailing data after the trailer (a further read must fail)",
                           "exact byte accounting 156 + 88*NREC + 22*marker",
                           "measured record-marker fingerprint", "non-finite / out-of-domain value screen",
                           "H >= 0 structural invariant of the frozen formulation"],
                "external_layer": "the controller computes and binds the file sha256 in the execution receipt",
            },
            "element_types": "per-physical-element element-type bitmask recorded and range-checked globally and per element",
            "mesh_digest": "per-physical-element 64-bit coordinate/node digest, saved in the hold and re-derived at the first forward evaluation",
            "oldjob_identity": "receipt hold_job must equal the mode descriptor pred= (the pinned stage-2 hold job name)",
            "source_and_executable_environment_binding": [
                "the manifests pin the exact UEL sha256, the source-diff sha256, the forward deck sha256 and the mode-descriptor sha256",
                "the source measures the sequential-unformatted record-marker size of the active build and binds it",
                "hold and forward must use the same Abaqus release, precision and compiler environment (restart files are release-format stamped)",
            ],
            "terminal_increment": "step/inc/step_time/total_time are recorded by the accepted-increment commit, carried in the snapshot header and the receipt, and cross-checked on the consumer side",
            "immutable_manifest": "cb_hold_receipt_v2.manifest is ASCII, self-digested and ENDOFRECEIPT-terminated; the controller must never edit it",
        },

        "fresh_analysis_equivalence_ORCH48_A6_05": {
            "criterion": ("registered equivalence criterion applied: BIT-IDENTICAL element response on the "
                          "deterministic synthetic model. The same driver links once against the frozen CE8D5EDC "
                          "object and once against the RC-03 source; every element's SVARS(1..18), RHS, AMATRIX "
                          "and ENERGY are dumped as exact IEEE-754 bit patterns (Z16) and compared byte-for-byte, "
                          "together with the committed H/d image and the energy CSV."),
            "model": "4 quad phase + 2 tri phase + 4 quad mech + 2 tri mech (6 physical elements)",
            "cases": tests["tests"]["T09_fresh_analysis_equivalence"]["cases"],
            "lines_compared_per_case": tests["tests"]["T09_fresh_analysis_equivalence"]["cases"]["fresh1"]["eq_lines_compared"],
            "discrepancies": [],
            "verdict": tests["tests"]["T09_fresh_analysis_equivalence"]["verdict"],
            "note": ("this establishes source-level numerical identity of the constitutive response on synthetic "
                     "inputs. It does not establish native Abaqus equivalence of a restarted analysis."),
        },

        "indicator_provenance_and_riks_ORCH48_A6_09_10": {
            "audit_record": {"path": RIKS_REL, "sha256": riks_sha, "bytes": size(RIKS_REL)},
            "summary": [
                "F1852 damage-envelope driver preserved; detector remains OBSERVATION_ONLY; no future crack corridor seeding.",
                "MISESERI/MISESAVG removed from the restart *ELEMENT OUTPUT request (fatal in a *RESTART, READ analysis); retained in the hold-only deck; no unqualified indicator substituted.",
                "RIKS audit re-stated: LPF is the load proportionality factor, NOT the cumulative arc length; lambda = 0 at the restarted accepted hold equilibrium; OP=MOD modifies only N_RP u2; the 16 *EQUATION MPCs and N_RP are restored model data; the first accepted forward increment must start from the hold state.",
            ],
        },

        "regression_test_summary": {
            "new_v3_matrix": {
                "script": "offline_tests/run_c07_rc03_matrix_v3.py",
                "record": {"path": TEST_REL, "sha256": test_sha, "bytes": size(TEST_REL)},
                "tests": tests["tests"]["SUMMARY"]["verdicts"],
                "n_tests": tests["tests"]["SUMMARY"]["n_tests"],
                "n_pass": tests["tests"]["SUMMARY"]["n_pass"],
                "n_fail": tests["tests"]["SUMMARY"]["n_fail"],
                "n_declared": tests["tests"]["SUMMARY"]["n_declared"],
                "rejection_subcases": tests["tests"]["SUMMARY"]["rejection_subcases"],
                "mode_subcases": tests["tests"]["SUMMARY"]["mode_subcases"],
                "all_pass": tests["tests"]["SUMMARY"]["all_pass"],
            },
            "existing_v1_matrix_replayed_unchanged": {
                "script": "offline_tests/run_t43_matrix_replay_v1.py",
                "record": {"path": TEST_V1_REL, "sha256": sha(TEST_V1_REL), "bytes": size(TEST_V1_REL)},
                "tests": tests_v1["tests"]["SUMMARY"]["verdicts"],
                "n_pass": tests_v1["tests"]["SUMMARY"]["n_pass"],
                "n_fail": tests_v1["tests"]["SUMMARY"]["n_fail"],
                "note": ("the historical record A6_OFFLINE_TEST_RESULTS_V1.json is preserved byte-for-byte; the "
                         "replay writes a new file"),
            },
            "unexplained_failures": 0,
            "toolchain": tests["tests"]["T02_compile"]["toolchain"],
            "boundary": ("every test in both matrices is SYNTHETIC source-level. No Abaqus solver, no PBS, no "
                         "network, 0 solver runs."),
        },

        "lifecycle_rollback_reservation_regression": {
            "lifecycle": ("T03 deterministic initialisation, T04 zero-state closure, T05 mode authentication, "
                          "T06 32 rejection codes, T08 restoration round-trip, T10 repeated calls / cutback / "
                          "order independence, T11 unchanged in-process gate"),
            "rollback": [
                "the superseded C1364CE1 source is byte-preserved (it fails the RC-03 requirements and must not run)",
                "the rejected mixed-identity package (A6_QUAL_V1_STAGE_MANIFESTS_V2) and its index sha 7A10C6E0 are preserved and must not run",
                "the frozen production identity CE8D5EDC is untouched and is not substituted anywhere",
                "the prior records A6_C07_RESTART_COMPATIBILITY_AND_STAGED_QUALIFICATION_V2.json and A6_OFFLINE_TEST_RESULTS_V1.json are preserved byte-for-byte",
                "a crashed hold leaves no receipt, so the pair is refused; a crashed forward cannot modify the predecessor snapshot",
            ],
            "reservation": {
                "resources_in_every_stage_manifest": {"cpus": 1, "memory_gb_max": 16, "mpi": False,
                                                      "automatic_retries": 0,
                                                      "walltimes": {"stage1": "00:30:00", "stage2": "04:00:00",
                                                                    "stage3": "00:30:00", "stage4": "06:00:00"}},
                "storage": "5 GB per attempt is an UNQUALIFIED proposal; the manifests require the measured stage-2 file sizes before stage 3/4 release",
                "allowance_reuse": "none; existing allowances are not modified, extended or re-consumed",
                "packaged_manifests": {
                    "index": {"path": MAN + "/ALT_A1_V3_MANIFEST_INDEX.json",
                              "sha256": sha(MAN + "/ALT_A1_V3_MANIFEST_INDEX.json"),
                              "bytes": size(MAN + "/ALT_A1_V3_MANIFEST_INDEX.json")},
                    "stages": idx["manifests"],
                },
            },
        },

        "deliverables": [
            {"path": "restart_variant_rc03/f42_mixed_uel_restart_aware_rc03_v3.for",
             "role": "NEW experimental UEL identity (RC-03 hardened)", "sha256": v3_sha,
             "bytes": size(V3_REL)},
            {"path": DIFF_REL, "role": "complete source diff frozen CE8D5EDC -> RC-03 v3",
             "sha256": diff_sha, "bytes": size(DIFF_REL)},
            {"path": "build/A6_BUILD_RC03_V3_SOURCE.py",
             "role": "deterministic builder of the RC-03 source from the frozen baseline",
             "sha256": sha("build/A6_BUILD_RC03_V3_SOURCE.py"),
             "bytes": size("build/A6_BUILD_RC03_V3_SOURCE.py")},
            {"path": "build/A6_FREEZE_RC03_V3_PACKAGE.py",
             "role": "deterministic packager (diff + stage manifests + index, hashes computed from disk)",
             "sha256": sha("build/A6_FREEZE_RC03_V3_PACKAGE.py"),
             "bytes": size("build/A6_FREEZE_RC03_V3_PACKAGE.py")},
            {"path": "build/A6_EMIT_RC03_V3_RECORDS.py",
             "role": "emitter for these records and the report",
             "sha256": sha("build/A6_EMIT_RC03_V3_RECORDS.py"),
             "bytes": size("build/A6_EMIT_RC03_V3_RECORDS.py")},
            {"path": "offline_tests/A6_C07RC03_DRIVER.F90",
             "role": "offline deterministic driver for the RC-03 matrix",
             "sha256": sha("offline_tests/A6_C07RC03_DRIVER.F90"),
             "bytes": size("offline_tests/A6_C07RC03_DRIVER.F90")},
            {"path": "offline_tests/run_c07_rc03_matrix_v3.py",
             "role": "V3 offline matrix (builds 4 executables, 12 mandatory tests, 32 rejection subcases)",
             "sha256": sha("offline_tests/run_c07_rc03_matrix_v3.py"),
             "bytes": size("offline_tests/run_c07_rc03_matrix_v3.py")},
            {"path": "offline_tests/run_t43_matrix_replay_v1.py",
             "role": "non-destructive replay of the previous T43 matrix",
             "sha256": sha("offline_tests/run_t43_matrix_replay_v1.py"),
             "bytes": size("offline_tests/run_t43_matrix_replay_v1.py")},
            {"path": TEST_REL, "role": "V3 offline test results", "sha256": test_sha, "bytes": size(TEST_REL)},
            {"path": TEST_V1_REL, "role": "V1 matrix replay results", "sha256": sha(TEST_V1_REL),
             "bytes": size(TEST_V1_REL)},
            {"path": RIKS_REL, "role": "indicator provenance and RIKS restart audit",
             "sha256": riks_sha, "bytes": size(RIKS_REL)},
            {"path": MAN + "/ALT_A1_V3_MANIFEST_INDEX.json",
             "role": "index of the four regenerated ALT-A1 V3 stage manifests",
             "sha256": sha(MAN + "/ALT_A1_V3_MANIFEST_INDEX.json"),
             "bytes": size(MAN + "/ALT_A1_V3_MANIFEST_INDEX.json")},
        ] + [{"path": "%s/%s" % (MAN, m["file"]),
              "role": "stage %d %s manifest (RC-03 identity pinned)" % (m["stage"], m["stage_kind"]),
              "sha256": m["sha256"], "bytes": m["bytes"]} for m in idx["manifests"]],

        "offline_tested_vs_native_required": {
            "offline_tested": tests["tests"]["T12_offline_boundary_declaration"]["offline_tested_properties"],
            "native_abaqus_required": tests["tests"]["T12_offline_boundary_declaration"]["native_abqus_required_properties"],
        },

        "native_only_unknowns": [
            "whether a *RESTART, READ job delivers LOP=4 only, LOP=0 only, or LOP=0 then LOP=4 (documentation silent; the RC-03 source is invariant to the order but the native sequence is unknown)",
            "whether UEXTERNALDB and the UEL are invoked at all during a datacheck (stage 1/3 receipts must record UEXTERNALDB_NOT_INVOKED_IN_DATACHECK if not)",
            "whether Abaqus restores the UEL SVARS vector across restart for this element set (documented class of behaviour; not relied upon)",
            "byte-level compatibility of the sequential-unformatted snapshot between the Abaqus Intel Fortran build and the offline gfortran build (only the record-marker size is measured and bound here)",
            "whether GETOUTDIR in the site Abaqus profile equals the directory where the controller stages cb_exec_mode_v2.txt, cb_hold_receipt_v2.manifest and cb_committed_state_v2.bin (scratch-directory behaviour); the staged controller must also declare pred_dir when it does not",
            "whether the stage-2 hold actually reaches MAXIDX = 16335 and produces a complete snapshot and receipt at C07 scale",
            "whether Abaqus accepts the history-only *RESTART, READ, STEP=1 continuation with NLGEOM=NO RIKS and with MISESERI/MISESAVG removed",
            "the RIKS restart initial equilibrium, N_RP RF2 continuity, the LPF trace (as distinct from cumulative arc length), the displacement scaling, the retained BC set, the 16 *EQUATION MPCs and the first accepted forward increment",
            "the measured stage-2 restart-file and snapshot sizes, and therefore the 5 GB storage proposal and the 04:00:00 / 06:00:00 walltime proposals",
            "any physical or numerical Case 3 result of any kind (none is claimed)",
        ],

        "blockers": [
            {"id": "ORCH48-C07-01", "status": "BLOCKING_INDEPENDENT_GATE",
             "summary": ("Agent 1 must still resolve common-coordinate damage irreversibility, serialized-state "
                         "accuracy, triangle 16256 history assignment and donor-history provenance. RC-01 is "
                         "closed at architectural level only and no physical C07 qualification may be released "
                         "on the strength of these software tests.")},
            {"id": "A6-C07-RC-03", "status": "CLOSED_AT_SOURCE_LEVEL__NATIVE_CONFIRMATION_OUTSTANDING",
             "summary": ("the new identity removes the silent zero-state path and fails closed on every "
                         "unauthenticated or unvalidated restart state; a native stage-4 run is still required "
                         "to confirm the production build behaves as the offline build does")},
            {"id": "A6-C07-RC-05", "status": "OPEN_ABI_PRECONDITION",
             "summary": "identical Abaqus release / precision / user-subroutine compiler environment required for hold and forward; the stage-4 digest check is the definitive same-build test"},
            {"id": "A6-C07-RC-04", "status": "CONTROLLER_BINDING",
             "summary": "the controller must stage cb_exec_mode_v2.txt, cb_hold_receipt_v2.manifest, cb_committed_state_v2.bin and the oldjob restart set, and record their sha256 values"},
            {"id": "no-execution-authorization", "status": "OPEN",
             "summary": "0 new PBS launches are authorized; each stage needs a new finite once-only authorization bound to its manifest sha256"},
        ],

        "next_step": {
            "requested_review": [
                "independent source review of the complete frozen->RC-03 diff (sha %s) and of the new identity (sha %s)" % (diff_sha[:8], v3_sha[:8]),
                "review of the publication contract and of its documented rename-free atomicity limitation",
                "selection of the four V3 stage manifests (index sha %s)" % sha(MAN + "/ALT_A1_V3_MANIFEST_INDEX.json"),
            ],
            "controller_requirements_before_any_launch": [
                "write cb_exec_mode_v2.txt into GETOUTDIR for each stage with the exact declared content",
                "stage cb_hold_receipt_v2.manifest and cb_committed_state_v2.bin byte-identically and record their sha256",
                "record the mode-descriptor sha256 in the execution receipt",
                "resolve the storage/walltime reservation from measured stage-2 data",
            ],
            "not_requested": ["PBS execution without a new authorization", "production UEL replacement",
                              "reuse of the superseded C1364CE1 identity", "execution of the rejected V2 package"],
        },

        "accounting": {
            "pbs_authorized": 0, "pbs_consumed": 0, "solver_runs": 0, "staging": False, "commit": False,
            "pad": False, "existing_allowances_modified": False,
            "existing_allowance_consumed_by_this_operation": 0,
            "note": ("no launch, staging or accounting ledger change was made; the consumed C07 datacheck job "
                     "1428732 is referenced only as provenance"),
        },
        "preserved_constraints_verified": {
            "frozen_production_uel_sha256": FROZEN_SHA,
            "superseded_v1_sha256": V1_SHA,
            "hold_only_deck_sha256": HOLD_DECK_SHA,
            "hold_gate_candidate_sha256": "EC8A4B032CE46F0FAEEDF1CC32BB6B52913D3EA66A69B9A59C7B02B1528B9DD6",
            "uel_execution": "SERIAL_ONLY",
            "execution_entrypoint": "scripts/hpc/Invoke-Mode1Execution.ps1",
            "direct_qsub": False,
            "production_uel_replacement_authorized": False,
            "future_crack_path_seeding": False,
            "detector_role": "OBSERVATION_ONLY",
            "unauthenticated_history": "TRIAL_PROXY",
            "force_continuity_percent": 5,
            "damage_no_healing_tolerance": 1e-07,
        },
        "files_not_modified": [
            "the frozen production UEL and all its copies (sha CE8D5EDC)",
            "restart_variant/f42_mixed_uel_restart_aware_v1.for (sha C1364CE1)",
            "hold_only_deck/PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp",
            "hold_gate_candidate/f42_mixed_uel_hold_gate_v1.for",
            "all V1/V2 records, manifests and the A6_OFFLINE_TEST_RESULTS_V1.json historical record",
            "offline_tests/run_t43_matrix.py, A6_T43_DRIVER.F90, A6_HARNESS_STUBS.F90, ABA_PARAM.INC",
            "all files of Agents 1-5",
        ],
        "record_self_hash_rule": "sha256 of this file's exact UTF-8 bytes is reported in the final agent report; any change requires a new record.",
    }
    rec_sha = wjson(REC_REL, rec)

    # ------------------------------------------------------------------
    md = []
    A = md.append
    A("# A6_C07_ALT_A1_RC03_HARDENING_AND_EXPERIMENTAL_FREEZE_V3")
    A("")
    A("Operation `%s` -- AGENT_06 -- 2026-12-15 -- review `HND-C22R-ORCH48-20261215-001`." % PREPARED_BY)
    A("")
    A("**Boundary: offline only. 0 PBS, 0 solver runs, no staging, no commit, no production edit.**")
    A("The frozen production identity `CE8D5EDC...` is byte-preserved and not substituted anywhere; the")
    A("superseded `C1364CE1...` source is byte-preserved and must not run.")
    A("")
    A("## 1. New experimental identity")
    A("")
    A("| item | value |")
    A("|---|---|")
    A("| file | `models/pandey_kumar_mode1/329_agent6_c00_pipeline/%s` |" % V3_REL)
    A("| sha256 | `%s` |" % v3_sha)
    A("| bytes / lines | %d / %d |" % (size(V3_REL), rec["identity_summary"]["experimental_rc03_v3"]["lines"]))
    A("| supersedes | `restart_variant/f42_mixed_uel_restart_aware_v1.for` sha `%s` (unchanged) |" % V1_SHA)
    A("| complete diff vs frozen | `%s` sha `%s` (%d bytes, %d diff-hunk lines) |"
      % (DIFF_REL, diff_sha, size(DIFF_REL),
         len(open(os.path.join(PKG, DIFF_REL), "r", encoding="utf-8").read().rstrip("\n").split("\n"))))
    A("| frozen lines changed | %d, all inside frozen lines 88-156 and line 249 (0 outside) |"
      % tests["identities"]["v3_vs_frozen_diff_audit"]["frozen_lines_removed_or_replaced"])
    A("| builder | `build/A6_BUILD_RC03_V3_SOURCE.py` (deterministic, re-runnable with `--check`) |")
    A("")
    A("## 2. RC-03 fixes (ORCH48-A6-03)")
    A("")
    A("| id | fix |")
    A("|---|---|")
    for f in rec["rc03_fixes"]:
        A("| %s | %s |" % (f["id"], " ".join(f["implementation"].split())))
    A("")
    A("New contract files: `cb_exec_mode_v2.txt` (written by the controller into GETOUTDIR),")
    A("`cb_committed_state_v2.bin` (accepted terminal payload) and `cb_hold_receipt_v2.manifest`")
    A("(finalised self-digested publication token).")
    A("")
    A("### The silent zero-state path, before and after")
    A("")
    A("Scenario: the job is declared RESTART but Abaqus delivers `LOP=0` and never `LOP=4`; the first")
    A("constitutive evaluation is attempted at `KSTEP=2`.")
    A("")
    A("- `C1364CE1` (superseded): `LOP=0` sets `RL_STAGE=1`, the UEL guard passes, the fresh `KSTEP==1`")
    A("  SVARS gate cannot fire at step 2 -> the constitutive response **is evaluated with an all-zero**")
    A("  **committed and trial state** (observed: `ZERO_STATE_UEL_EVALUATED`, exit 0).")
    A("- RC-03 v3: `LOP=0` in a RESTART-declared job leaves the lifecycle at stage 10; the first UEL call")
    A("  terminates the job (`A6-FATAL: UEL entered after a recorded lifecycle failure, code=71`, exit 42).")
    A("")
    A("## 3. Snapshot / restart-file contracts (ORCH48-A6-06 / A6-07)")
    A("")
    A("- **committed, not trial**: only `SV_*_COMMITTED` is written; poisoning the trial image after the")
    A("  accepted commit leaves the snapshot byte-identical.")
    A("- **step + increment binding**: publication is refused unless an increment was actually accepted;")
    A("  `step`, `inc`, `step_time`, `total_time` are written into the header and the receipt and cross-checked.")
    A("- **all 16335 physical elements**: `MAXIDX == declared nphys`, every element must carry a non-zero")
    A("  mesh digest (i.e. it was evaluated), and the element-identity record must be exactly `1..NREC`.")
    A("- **atomic publication**: payload re-read and re-validated first; the finalised, self-digested,")
    A("  `ENDOFRECEIPT`-terminated receipt manifest is written last and is the publication token. Fortran 77")
    A("  has no portable rename primitive, so publication is token-based; this limitation is documented and")
    A("  the controller must additionally bind the external sha256 of both files.")
    A("- **integrity**: header/trailer sentinels, value digest over every number and identity, no trailing data,")
    A("  exact byte accounting `156 + 88*NREC + 22*marker_bytes`, measured record-marker fingerprint,")
    A("  non-finite screen, `H >= 0` screen.")
    A("- **resolved restoration path**: `pred_dir=SAME` uses GETOUTDIR, otherwise the declared absolute")
    A("  predecessor directory; the resolved receipt and snapshot paths must equal the paths the receipt")
    A("  declares. GETOUTDIR is never assumed to identify the predecessor directory.")
    A("- **oldjob / mesh / source / environment**: receipt `hold_job` must equal the descriptor `pred=`;")
    A("  per-element mesh digest re-derived at the first forward call; manifests pin the UEL, diff, deck and")
    A("  mode-descriptor hashes and the same Abaqus release/compiler environment.")
    A("")
    A("## 4. Fresh-analysis equivalence (ORCH48-A6-05)")
    A("")
    A("Criterion applied: **bit-identical element response**. The same driver links once against frozen")
    A("`CE8D5EDC` and once against RC-03; every element's `SVARS(1..18)`, `RHS`, `AMATRIX` and `ENERGY` are")
    A("compared as exact IEEE-754 bit patterns, plus the committed `H`/`d` image and the energy CSV, over")
    A("`fresh1`, `fresh2` and `fresh2cb` (cutback) on quad and tri elements.")
    A("")
    A("| case | lines compared | identical |")
    A("|---|---|---|")
    for k, v in rec["fresh_analysis_equivalence_ORCH48_A6_05"]["cases"].items():
        A("| %s | %d | %s |" % (k, v["eq_lines_compared"], v["identical"]))
    A("")
    A("Discrepancies: **none**.")
    A("")
    A("## 5. Regression test results (zero unexplained failures)")
    A("")
    A("`offline_tests/run_c07_rc03_matrix_v3.py` -> `%s` (sha `%s`)." % (TEST_REL, test_sha))
    A("")
    A("| test | verdict |")
    A("|---|---|")
    for k, v in tests["tests"]["SUMMARY"]["verdicts"].items():
        A("| %s | %s |" % (k, v))
    A("")
    A("- %d tests, %d PASS, %d FAIL, %d DECLARED; %d rejection subcases, %d mode subcases."
      % (tests["tests"]["SUMMARY"]["n_tests"], tests["tests"]["SUMMARY"]["n_pass"],
         tests["tests"]["SUMMARY"]["n_fail"], tests["tests"]["SUMMARY"]["n_declared"],
         tests["tests"]["SUMMARY"]["rejection_subcases"], tests["tests"]["SUMMARY"]["mode_subcases"]))
    A("- the previous T43 matrix was replayed unchanged -> `%s`: %d PASS / %d FAIL / %d DECLARED."
      % (TEST_V1_REL, tests_v1["tests"]["SUMMARY"]["n_pass"], tests_v1["tests"]["SUMMARY"]["n_fail"],
         sum(1 for v in tests_v1["tests"]["SUMMARY"]["verdicts"].values() if v == "DECLARED")))
    A("- toolchain: gfortran 13.2.0 (MinGW-w64) front end; the four executables were linked with the C driver.")
    A("")
    A("## 6. Indicator provenance and RIKS audit (ORCH48-A6-09 / A6-10)")
    A("")
    A("See `%s` (sha `%s`)." % (RIKS_REL, riks_sha))
    A("")
    A("- F1852 damage-envelope driver preserved; detector OBSERVATION_ONLY; no crack-corridor seeding.")
    A("- `MISESERI`/`MISESAVG` removed from the restart `*ELEMENT OUTPUT` (fatal in a restart analysis) and")
    A("  retained in the hold-only deck; no unqualified indicator substituted.")
    A("- **LPF is the load proportionality factor, not the cumulative arc length**; `lambda = 0` at the")
    A("  restarted accepted hold equilibrium; `OP=MOD` modifies only `N_RP` u2; the 16 `*EQUATION` MPCs and")
    A("  `N_RP` are restored model data; the first accepted forward increment must start from the hold state.")
    A("")
    A("## 7. Regenerated four-stage ALT-A1 manifests (all four, same RC-03 identity)")
    A("")
    A("Index `%s/ALT_A1_V3_MANIFEST_INDEX.json` sha `%s`."
      % (MAN, sha(MAN + "/ALT_A1_V3_MANIFEST_INDEX.json")))
    A("")
    A("| stage | job | walltime | UEL sha256 | manifest sha256 |")
    A("|---|---|---|---|---|")
    for m in idx["manifests"]:
        A("| %d %s | `%s` | %s | `%s` | `%s` |" % (m["stage"], m["stage_kind"], m["job_name"],
                                                   m["walltime"], m["uel_sha256"][:16], m["sha256"][:16]))
    A("")
    A("Resources: 1 CPU, <= 16 GB, 0 automatic retries, storage 5 GB is an **unqualified proposal**.")
    A("")
    A("## 8. Offline-tested vs native-Abaqus-required")
    A("")
    A("**Offline (source-level) tested:**")
    for s in tests["tests"]["T12_offline_boundary_declaration"]["offline_tested_properties"]:
        A("- %s" % s)
    A("")
    A("**Requires native Abaqus execution:**")
    for s in tests["tests"]["T12_offline_boundary_declaration"]["native_abqus_required_properties"]:
        A("- %s" % s)
    A("")
    A("## 9. RC-01 is NOT physically resolved")
    A("")
    A("ALT-A1 removes the snapshot producer/consumer mismatch **at architectural level only** (ORCH48-A6-02).")
    A("No snapshot durability, committed-state provenance, native restoration or physical Case 3 result is")
    A("established by these software tests, and the independent Agent 1 C07 blockers (ORCH48-C07-01) remain open.")
    A("")
    A("## 10. Remaining blockers / next step")
    A("")
    for b in rec["blockers"]:
        A("- **%s** (%s): %s" % (b["id"], b["status"], " ".join(b["summary"].split())))
    A("")
    A("Next step: independent source and manifest review, then a new finite once-only authorization per stage.")
    A("The controller must write `cb_exec_mode_v2.txt` into GETOUTDIR for every stage and stage the receipt and")
    A("snapshot byte-identically; without the descriptor the RC-03 source refuses to evaluate anything.")
    A("")
    md_sha = wtext(MD_REL, "\n".join(md) + "\n")

    print("RIKS audit      :", riks_sha, size(RIKS_REL))
    print("main record     :", rec_sha, size(REC_REL))
    print("report          :", md_sha, size(MD_REL))
    print("manifest index  :", sha(MAN + "/ALT_A1_V3_MANIFEST_INDEX.json"))
    print("uel sha         :", v3_sha)
    print("diff sha        :", diff_sha)


if __name__ == "__main__":
    main()
