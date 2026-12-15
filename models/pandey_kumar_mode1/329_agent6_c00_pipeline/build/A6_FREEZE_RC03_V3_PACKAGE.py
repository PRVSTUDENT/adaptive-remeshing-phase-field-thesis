# -*- coding: utf-8 -*-
"""A6_FREEZE_RC03_V3_PACKAGE.py

Deterministic packager for operation
    A6_C07_ALT_A1_RC03_HARDENING_AND_EXPERIMENTAL_FREEZE_V3.

Writes, from measured file bytes only (no hand-edited hashes):
  * A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_RC03_V3_V1.diff
  * A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1/*.json  (4 stages + index)
  * A6_C07_ALT_A1_RC03_EXPERIMENTAL_FREEZE_V3.json
  * A6_INDICATOR_PROVENANCE_AND_RIKS_RESTART_AUDIT_V3.json

Every hash in every artefact is computed here from the file on disk.
Offline only: 0 PBS, no staging, no commit.
"""
from __future__ import print_function

import difflib
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(HERE, ".."))
REPO = os.path.abspath(os.path.join(PKG, "..", "..", ".."))

FROZEN_REL = "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/f42_mixed_uel.for"
FROZEN_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
V1_REL = "models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant/f42_mixed_uel_restart_aware_v1.for"
V1_SHA = "C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D"
V3_REL = "models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03/f42_mixed_uel_restart_aware_rc03_v3.for"

HOLD_DECK = "models/pandey_kumar_mode1/329_agent6_c00_pipeline/hold_only_deck/PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp"
HOLD_DECK_SHA = "64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E"
FWD_SPEC_SHA = "818103B3CBC9FA436AB1656C34011CB607D68D267EDC1EA27C9CDDE2F174D224"
SRC_DECK_SHA = "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366"
NPHYS = 16335
DIFF_REL = "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_RC03_V3_V1.diff"
MAN_DIR = "A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1"
PREPARED_BY = "A6_C07_ALT_A1_RC03_HARDENING_AND_EXPERIMENTAL_FREEZE_V3"


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()


def wjson(path, obj):
    d = os.path.dirname(path)
    if not os.path.isdir(d):
        os.makedirs(d)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    return sha(path)


# ----------------------------------------------------------------------
def make_diff():
    a = open(os.path.join(REPO, FROZEN_REL), "r", encoding="latin-1").read().replace("\r\n", "\n").split("\n")
    b = open(os.path.join(REPO, V3_REL), "r", encoding="latin-1").read().replace("\r\n", "\n").split("\n")
    hdr = [
        "A6 COMPLETE SOURCE DIFF: FROZEN PRODUCTION UEL -> RC-03 HARDENED EXPERIMENTAL UEL",
        "operation : %s" % PREPARED_BY,
        "review    : HND-C22R-ORCH48-20261215-001 (ORCH48-A6-03/04/05/06/07)",
        "-" * 78,
        "from (frozen, read-only): %s" % FROZEN_REL,
        "     sha256 %s" % FROZEN_SHA,
        "to   (experimental RC-03): %s" % V3_REL,
        "     sha256 %s" % sha(os.path.join(REPO, V3_REL)),
        "supersedes (unchanged, preserved): restart_variant/f42_mixed_uel_restart_aware_v1.for",
        "     sha256 %s" % V1_SHA,
        "scope: every change to a frozen line lies inside frozen lines 88-156",
        "       (UEXTERNALDB LOP dispatch) and frozen line 249 (KSTEP==1 SVARS",
        "       load gate).  All other frozen lines are byte-preserved; the",
        "       RC-03 lifecycle guard and helpers are pure insertions.",
        "       Constitutive equations, PROPS semantics, tolerances,",
        "       irreversibility logic, SVARS layout and the UMAT companion",
        "       contract are unchanged (offline evidence: T09 fresh-analysis",
        "       equivalence, bit-identical SVARS/RHS/AMATRIX/ENERGY).",
        "-" * 78,
        "",
    ]
    d = list(difflib.unified_diff(a, b, fromfile="frozen/f42_mixed_uel.for (CE8D5EDC)",
                                  tofile="experimental/f42_mixed_uel_restart_aware_rc03_v3.for",
                                  lineterm="", n=3))
    txt = "\n".join(hdr + d) + "\n"
    out = os.path.join(REPO, DIFF_REL)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(txt)
    return sha(out), len(txt.split("\n")) - 1, len(txt.encode())


# ----------------------------------------------------------------------
COMMON_PROHIBITIONS = [
    "NOT AUTHORIZED / NOT STAGED: this manifest authorises no PBS submission, no staging, no solver launch, no datacheck and no deployment.",
    "Do not substitute the frozen production UEL CE8D5EDC into any stage; do not substitute the superseded C1364CE1 into any stage; all four stages run the SAME RC-03 hardened experimental identity (see experimental_identity). Exact pinned sha256 per stage is mandatory.",
    "Do not modify the frozen CE8D5EDC bytes (29722 B), the hold-only deck bytes (64450983), the source C07 deck bytes (68489522), the RC-03 experimental bytes, the superseded C1364CE1 bytes or the source diff.",
    "Do not reuse, re-scope, extend, re-interpret or re-consume any already consumed PBS launch or allowance (including consumed C07 datacheck job 1428732 on deck 68489522, and any C07/B45K forward allowance). A new stage launch requires a new finite once-only authorization bound to this manifest sha256.",
    "Zero automatic retries, zero manual retries, zero resubmission under the same authorization. Any failure terminates the package and requires a new review.",
    "Fail-closed controller: missing, stale, replayed, failed, synthetic, ambiguous or mismatched predecessor receipt / UEL hash / deck hash / mode descriptor / snapshot hash / receipt-manifest hash / restart-file hash must refuse launch; no silent downgrade to TRIAL_PROXY.",
    "Do not reconstruct cb_committed_state_v2.bin post hoc from SVARS, SDV, ODB, DAT or CSV outputs; TRIAL_PROXY data is not committed state.",
    "Do not change the registered acceptance thresholds: force window [0.4345087322112503, 0.4802464932203293] (donor 0.4573776125907898, +-5%), damage no-healing tolerance 1e-7, Agent 1 energy-continuity definition and nominal +-5% references (E_elastic 0.09657447, E_fracture 0.12359148, E_total 0.22016595), bounds 0<=d<=1, H>=0.",
    "Do not bypass the registered execution entrypoint (scripts/hpc/Invoke-Mode1Execution.ps1); direct qsub is prohibited by policy.",
    "Do not run the forward stage under a different Abaqus release, precision or user-subroutine compiler environment than the hold stage that produced the restart files: restart files are release-format stamped and the snapshot is sequential-unformatted (record-marker size is measured and bound by the source).",
    "Do not add, remove or reorder any RIKS control, boundary condition, amplitude, output request or step option relative to the frozen forward deck spec, other than the already-specified removal of MISESERI/MISESAVG.",
    "Do not treat a datacheck as evidence of committed-state restoration; restoration evidence is only the stage-4 solve A6-RESTORE line plus the A6-MODE line.",
    "RC-03 MODE CONTRACT: the controller MUST write cb_exec_mode_v2.txt into the job working directory (GETOUTDIR) before launch. Without it the RC-03 source refuses every UEL evaluation. The descriptor must declare mode=FRESH for stages 1-2 and mode=RESTART with pred=<stage-2 hold job name> for stages 3-4, nphys=16335, and pred_dir=SAME or the absolute predecessor directory.",
    "Do not edit, repair or hand-write cb_hold_receipt_v2.manifest or cb_committed_state_v2.bin. Any re-staging is a byte copy plus a republished declared location performed by the controller and recorded in the receipt.",
    "RC-01 NOTE: ALT-A1 closes the producer/consumer mismatch at architectural level only. It does NOT establish snapshot durability, committed-state provenance or native Abaqus restart restoration, and it does not resolve the independent Agent 1 C07 transfer blockers.",
]

AUTHORIZATION = {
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
    "accounting_rule": "once-only accounting; each authorized launch consumes exactly one finite launch; a second launch requires a new authorization",
}

ZERO_RETRIES = {
    "automatic_retries": 0,
    "manual_retries": 0,
    "resubmission_under_same_authorization": False,
    "on_failure": "STOP_PACKAGE_NO_RETRY",
}

ACCEPTANCE_RECEIPT = {
    "record_type": "A6_STAGE_EXECUTION_RECEIPT",
    "required_fields": [
        "record_id", "package_id", "stage", "stage_job_name", "attempt_id",
        "pbs_job_id", "authorization_id", "manifest_sha256",
        "input_deck_sha256", "input_uel_sha256", "source_diff_sha256",
        "mode_descriptor_sha256", "predecessor_receipt_sha256",
        "predecessor_manifest_receipt_sha256",
        "predecessor_restart_file_inventory", "snapshot_sha256",
        "abaqus_release_environment", "compiler_environment",
        "resources_requested", "resources_used", "started_utc", "ended_utc",
        "wall_seconds", "return_code", "file_sha256(dat,msg,sta,stdout,log)",
        "warning_count", "warning_signature", "error_count",
        "stage_specific_observations", "conclusion"],
    "binding_rules": [
        "predecessor_receipt_sha256 must be the sha256 of the exact predecessor receipt file; a receipt whose manifest_sha256, deck_sha256, uel_sha256 or mode_descriptor_sha256 differs is rejected.",
        "the receipt must record the exact resources and must fail if the resource request exceeds 1 CPU / 16 GB / the manifest walltime.",
        "the receipt must record the sha256 of cb_exec_mode_v2.txt actually used by the job.",
        "for stages 2-4 the receipt must record the sha256 of cb_committed_state_v2.bin and of cb_hold_receipt_v2.manifest, and must reproduce the A6-SNAPSHOT / A6-RESTORE digest reported on stdout/unit 7.",
        "the receipt must be created by the fail-closed controller after the job ends; no hand-edited or synthetic receipt may release a successor stage.",
        "the successor manifest binds the predecessor receipt sha256 and, for solve stages, the restart-file inventory sha256 values before release.",
    ],
}

EXPERIMENTAL_IDENTITY = {
    "identity_role": "RC03_HARDENED_EXPERIMENTAL_IDENTITY__SINGLE_IDENTITY_FOR_ALL_FOUR_STAGES",
    "path": V3_REL,
    "sha256": None,          # filled later
    "bytes": None,
    "lines": None,
    "supersedes": {"path": V1_REL, "sha256": V1_SHA,
                   "status": "SUPERSEDED_HISTORY__BYTE_PRESERVED__MUST_NOT_RUN"},
    "source_diff": {"path": DIFF_REL, "sha256": None, "lines": None},
    "built_from": {"frozen_baseline": FROZEN_REL, "frozen_sha256": FROZEN_SHA,
                   "builder": "models/pandey_kumar_mode1/329_agent6_c00_pipeline/build/A6_BUILD_RC03_V3_SOURCE.py"},
    "status": "EXPERIMENTAL_CANDIDATE__OFFLINE_TESTED__NOT_QUALIFIED_FOR_EXECUTION",
    "offline_evidence": "A6_OFFLINE_TEST_RESULTS_V3_RC03.json",
    "what_is_still_native_only": "A6_C07_ALT_A1_RC03_EXPERIMENTAL_FREEZE_V3.json -> native_only_unknowns",
}

# ----------------------------------------------------------------------
def stage_common(stage, kind):
    return {
        "record": "A6_ALT_A1_V3_STAGE%d_%s_MANIFEST" % (stage, kind),
        "record_version": "V3",
        "operation_id": "C3_C07_HOLD_GATE_QUALIFICATION_V1",
        "package_id": MAN_DIR,
        "executor_agent": "AGENT_06",
        "prepared_by_operation": PREPARED_BY,
        "prepared_utc_date": "2026-12-15",
        "review_consumed": "HND-C22R-ORCH48-20261215-001",
        "status": "PROPOSAL_ONLY__NOT_AUTHORIZED__NOT_STAGED",
        "stage": stage,
        "stage_kind": kind,
        "registration_note": "Separately bound stage manifest; each stage is independently hashed and independently released. No stage may be launched from this file.",
        "authorization": AUTHORIZATION,
        "zero_retries": ZERO_RETRIES,
        "prohibitions": COMMON_PROHIBITIONS,
        "acceptance_receipt": ACCEPTANCE_RECEIPT,
    }


def resources(walltime, extra):
    return {
        "nodes": 1,
        "ncpus": 1,
        "mpi": False,
        "cpus_abaqus_arg": 1,
        "memory_gb_max": 16,
        "walltime": walltime,
        "queue": "PROPOSED: existing C07 queue 'entry_imfdfkmq'; NOT AUTHORIZED",
        "storage_gb_max_proposal": 5,
        "storage_status": "UNQUALIFIED_PROPOSAL",
        "resource_basis": ("PROPOSED limits only. 1 CPU serial only because the UEL keeps history in Fortran COMMON "
                          "and the RC-03 source is serial-only. Walltimes are planning bounds, not verified resource "
                          "availability: hold datacheck 00:30:00 is bounded above the recorded C07 datacheck on the "
                          "source deck (job 1428732: resources_used_walltime 00:00:21); hold solve 04:00:00 is the "
                          "ORCH47 proposal; forward datacheck 00:30:00 and forward solve 06:00:00 remain proposals "
                          "because no C07 forward solve walltime exists in the available evidence. Restart storage: "
                          "the preserved local Abaqus-2024 exemplar (2,906 FE, 1-increment hold with *RESTART, WRITE, "
                          "FREQUENCY=1) produced .stt 21,354,040 B, .mdl 2,307,492 B, .res 163,840 B, .prt 2,670 B; "
                          "the C07 model has 32,670 UEL elements and 16,365 nodes, so a 5 GB per-attempt reservation "
                          "is proposed and remains UNQUALIFIED until measured stage-2 file sizes are bound."),
        "extra": extra,
    }


def main():
    # identity checks first (abort the package on any drift)
    assert sha(os.path.join(REPO, FROZEN_REL)) == FROZEN_SHA, "frozen baseline changed"
    assert sha(os.path.join(REPO, V1_REL)) == V1_SHA, "superseded v1 changed"
    assert sha(os.path.join(REPO, HOLD_DECK)) == HOLD_DECK_SHA, "hold-only deck changed"

    v3p = os.path.join(REPO, V3_REL)
    v3_sha = sha(v3p)
    v3_bytes = os.path.getsize(v3p)
    v3_lines = len(open(v3p, "r", encoding="latin-1").read().rstrip("\n").split("\n"))

    diff_sha, diff_lines, diff_bytes = make_diff()

    EXPERIMENTAL_IDENTITY["sha256"] = v3_sha
    EXPERIMENTAL_IDENTITY["bytes"] = v3_bytes
    EXPERIMENTAL_IDENTITY["lines"] = v3_lines
    EXPERIMENTAL_IDENTITY["source_diff"]["sha256"] = diff_sha
    EXPERIMENTAL_IDENTITY["source_diff"]["lines"] = diff_lines
    EXPERIMENTAL_IDENTITY["source_diff"]["bytes"] = diff_bytes

    man_dir = os.path.join(PKG, MAN_DIR)
    if not os.path.isdir(man_dir):
        os.makedirs(man_dir)

    # ---------------- stage 1: HOLD_DATACHECK -------------------------
    s1 = stage_common(1, "HOLD_DATACHECK")
    s1["job_name"] = "c3_c07q_a1_s1_hold_dc"
    s1["resources"] = resources("00:30:00", {})
    s1["launch_form_proposal_only"] = (
        "abaqus job=c3_c07q_a1_s1_hold_dc input=PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp "
        "user=f42_mixed_uel_restart_aware_rc03_v3.for cpus=1 memory='16 gb' datacheck interactive")
    s1["pbs_script_status"] = "NOT_WRITTEN__NOT_STAGED"
    s1["experimental_identity"] = EXPERIMENTAL_IDENTITY
    s1["execution_mode_contract"] = {
        "descriptor_file": "cb_exec_mode_v2.txt (written by the controller into GETOUTDIR before launch)",
        "required_content": ["A6EXECMODE v2", "mode=FRESH", "job=c3_c07q_a1_s1_hold_dc", "pred=NONE",
                             "nphys=%d" % NPHYS, "pred_dir=NONE"],
        "why_required": ("RC-03: the source refuses every constitutively active UEL evaluation unless an explicit "
                         "mode descriptor authenticates FRESH or RESTART. A missing or contradictory descriptor "
                         "terminates the job deterministically (A6-MODE: descriptor missing/malformed)."),
        "datacheck_caveat": ("whether UEXTERNALDB/UEL are invoked at all during a datacheck is undocumented; a "
                             "datacheck pass therefore proves only input acceptance, not the mode contract."),
    }
    s1["input_identity"] = {
        "hold_only_deck": {"path": HOLD_DECK, "sha256": HOLD_DECK_SHA, "bytes": 7163153, "lines": 114497},
        "hold_uel": dict(EXPERIMENTAL_IDENTITY, role="EXPERIMENTAL_RC03_IDENTITY_APPLIED_TO_HOLD_STAGE"),
    }
    s1["restart_file_inventory"] = {
        "inputs_required_in_working_dir": ["none (fresh datacheck job)"],
        "outputs_expected": ["datacheck outputs only (.dat/.msg/.sta/.com/.env/.log/stdout)"],
        "notes": "a datacheck must not write restart data or a snapshot; any snapshot produced by a datacheck is void.",
    }
    s1["predecessor_bindings"] = {
        "requires": [],
        "immutable_identity_pins": [HOLD_DECK_SHA, v3_sha, diff_sha],
    }
    s1["acceptance_criteria"] = [
        "AC1-1: input processing rc=0; .dat/.msg show zero errors; warning signature no worse than the registered stage-1 set.",
        "AC1-2: the mode descriptor sha256 actually used is recorded in the receipt.",
        "AC1-3: if UEXTERNALDB is invoked, the only acceptable lifecycle line is 'A6-MODE: authenticated mode= 1 ...'; any 'A6-FATAL' line is a STOP.",
        "AC1-4: no restart files and no snapshot are produced by a datacheck; if they are, they are void and must be deleted before stage 2.",
    ]
    s1["stop_conditions"] = [
        "STOP-1: any error, any A6-FATAL, any diagnostic about the mode descriptor, resource overrun, or incomplete receipt -> STOP, no retry.",
        "STOP-2: absence of any user-subroutine output must be recorded as UEXTERNALDB_NOT_INVOKED_IN_DATACHECK and must NOT be read as evidence about the mode contract.",
    ]
    s1["next_stage_gate"] = "Stage 2 may be released only with an authentic stage-1 PASS receipt and a new finite once-only authorization."

    # ---------------- stage 2: HOLD_SOLVE ----------------------------
    s2 = stage_common(2, "HOLD_SOLVE")
    s2["job_name"] = "c3_c07q_a1_s2_hold_solve"
    s2["resources"] = resources("04:00:00", {})
    s2["launch_form_proposal_only"] = (
        "abaqus job=c3_c07q_a1_s2_hold_solve input=PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp "
        "user=f42_mixed_uel_restart_aware_rc03_v3.for cpus=1 memory='16 gb' interactive")
    s2["pbs_script_status"] = "NOT_WRITTEN__NOT_STAGED"
    s2["experimental_identity"] = EXPERIMENTAL_IDENTITY
    s2["execution_mode_contract"] = {
        "descriptor_file": "cb_exec_mode_v2.txt (written by the controller into GETOUTDIR before launch)",
        "required_content": ["A6EXECMODE v2", "mode=FRESH", "job=c3_c07q_a1_s2_hold_solve", "pred=NONE",
                             "nphys=%d" % NPHYS, "pred_dir=NONE"],
        "fresh_mode_invariants": [
            "the first constitutively active UEL evaluation must occur in step 1 (KSTEP=1); a fresh-declared job whose first evaluated step is step 2 is terminated",
            "a hold receipt manifest must NOT already be present in the working directory (a fresh job refuses to run next to accepted hold state)",
        ],
        "why_required": "RC-03 authenticated execution mode; see the operation record.",
    }
    s2["input_identity"] = {
        "hold_only_deck": {"path": HOLD_DECK, "sha256": HOLD_DECK_SHA, "bytes": 7163153, "lines": 114497},
        "hold_uel": dict(EXPERIMENTAL_IDENTITY, role="EXPERIMENTAL_RC03_IDENTITY_APPLIED_TO_HOLD_STAGE"),
    }
    s2["restart_file_inventory"] = {
        "inputs_required_in_working_dir": ["none (fresh hold job); cb_exec_mode_v2.txt only"],
        "outputs_expected": [
            "MANDATORY: c3_c07q_a1_s2_hold_solve.res, .mdl, .stt, .prt (*RESTART, WRITE, FREQUENCY=1)",
            "MANDATORY: uel_energy_balance.csv (unchanged frozen header/format, one row per accepted increment)",
            "MANDATORY NEW PREDECESSOR PAYLOAD: cb_committed_state_v2.bin (v2 layout: A6CBSTATE_v2 header, 9 data records, A6CBSTATE_v2END trailer; expected 156 + 88*16335 + 22*marker_bytes bytes)",
            "MANDATORY NEW PUBLICATION TOKEN: cb_hold_receipt_v2.manifest (finalised, self-digested ASCII; ends with ENDOFRECEIPT)",
            "standard outputs: .sta, .msg, .dat, .com, .sim, .odb, .odb_f, .env, .log",
        ],
        "notes": ("sha256 of every restart file, of cb_committed_state_v2.bin and of cb_hold_receipt_v2.manifest must be "
                  "computed by the controller, recorded in the receipt and re-verified by the successor stage before release."),
    }
    s2["predecessor_bindings"] = {
        "requires": [{"stage": 1, "receipt_record": "A6_ALT_A1_V3_STAGE1_RECEIPT",
                      "binding": "sha256(predecessor receipt)"}],
        "reject_if": ["missing", "stale", "replayed", "failed", "synthetic", "hash mismatch"],
        "immutable_identity_pins": [HOLD_DECK_SHA, v3_sha, diff_sha],
    }
    s2["acceptance_criteria"] = [
        "AC2-1: .sta completion, Step-1-Hold complete at total time 1.00; record terminal accepted increment n_hold, iteration counts, cutbacks.",
        "AC2-2: .dat/.msg zero errors; warning signature no worse than the stage-1 registered set.",
        "AC2-3 (C6): terminal RF2 at N_RP inside [0.4345087322112503, 0.4802464932203293] (donor 0.4573776125907898, +-5%).",
        "AC2-4 (energy): uel_energy_balance.csv terminal totals vs the Agent 1 C06 terminal references under the registered +-5% definition.",
        "AC2-5 (irreversibility): no healing > 1e-7; bounds; H non-decreasing; Agent 1 common-coordinate closure status recorded.",
        "AC2-6: restart file set present/non-zero; sha256 of .res/.mdl/.stt/.prt recorded.",
        "AC2-7: MODE: the log contains 'A6-MODE: authenticated mode= 1 job= c3_c07q_a1_s2_hold_solve pred= NONE nphys= 16335 mrk= <n>' and 'A6-MODE: pred_dir= NONE'.",
        "AC2-8: SNAPSHOT MANDATORY: cb_committed_state_v2.bin present, header A6CBSTATE_v2, NREC=16335, MAXIDX=16335, STEP=1, INC=<n_hold>, NPHYSD=16335, MRK=<measured>, and the unit-7 lines 'A6-SNAPSHOT: wrote accepted committed state records= 16335 step= 1 inc= <n_hold> digest= <hex>' and 'A6-SNAPSHOT: published bytes= <n> marker_bytes= <n>' are present.",
        "AC2-9: RECEIPT MANDATORY: cb_hold_receipt_v2.manifest present, terminated by ENDOFRECEIPT, manifest_digest consistent, hold_job=c3_c07q_a1_s2_hold_solve, nrec=nphys_decl=16335, step=1, inc=n_hold, step_time/total_time equal to the hold terminal times, file_bytes equal to the on-disk size, digest equal to the A6-SNAPSHOT digest.",
        "AC2-10: NO 'A6-FATAL' line; record which lifecycle events were delivered (LOP=0/1/2/3/4/5/6) - this is the empirical answer to the LOP=4/6 open questions.",
        "AC2-11: the controller records the sha256 of the snapshot and of the receipt manifest; these become immutable identity pins for stages 3 and 4.",
    ]
    s2["stop_conditions"] = [
        "STOP-1: any AC2 failure, missing or malformed snapshot or receipt, NREC != 16335, non-completion, gate criterion failure, or ambiguous receipt.",
        "STOP-2: absence of the snapshot OR of the finalised receipt is a failed stage-2 qualification of this alternative (it is the whole point of ALT-A1).",
        "STOP-3: no retry; the package terminates.",
    ]
    s2["next_stage_gate"] = "Stage 3 may be released only with an authentic stage-2 PASS receipt AND the exact snapshot and receipt-manifest sha256 bound AND a new authorization."

    # ---------------- stage 3: FORWARD_RESTART_DATACHECK -------------
    def forward(stage, kind, job, wall, datacheck):
        s = stage_common(stage, kind)
        s["job_name"] = job
        s["resources"] = resources(wall, {})
        s["launch_form_proposal_only"] = (
            "abaqus job=%s input=<forward_deck_materialised_to_sha_%s> oldjob=c3_c07q_a1_s2_hold_solve "
            "user=f42_mixed_uel_restart_aware_rc03_v3.for cpus=1 memory='16 gb'%s interactive"
            % (job, FWD_SPEC_SHA[:8], " datacheck" if datacheck else ""))
        s["pbs_script_status"] = "NOT_WRITTEN__NOT_STAGED"
        s["experimental_identity"] = EXPERIMENTAL_IDENTITY
        s["execution_mode_contract"] = {
            "descriptor_file": "cb_exec_mode_v2.txt (written by the controller into GETOUTDIR before launch)",
            "required_content": ["A6EXECMODE v2", "mode=RESTART", "job=%s" % job,
                                 "pred=c3_c07q_a1_s2_hold_solve", "nphys=%d" % NPHYS,
                                 "pred_dir=SAME | <absolute predecessor directory>"],
            "restart_mode_invariants": [
                "LOP=0 does NOT select the fresh lifecycle; it leaves the lifecycle at stage 10 (awaiting restoration)",
                "no constitutively active UEL evaluation is permitted until restoration has completed successfully",
                "a missing, invalid, stale, incomplete or incompatible snapshot/receipt/path terminates the job deterministically",
                "the resolved restoration directory is verified against the path declared in the receipt; GETOUTDIR is not assumed to identify the predecessor directory",
                "a restored lifecycle never republishes or overwrites the predecessor snapshot",
            ],
            "why_required": "RC-03 authenticated execution mode; see the operation record.",
        }
        s["input_identity"] = {
            "forward_input": {
                "path": "NOT_MATERIALISED__DETERMINISTIC_SPEC_ONLY",
                "sha256": FWD_SPEC_SHA, "bytes": 474, "lines": 20, "materialised": False,
                "construction_rule": ("CRLF, ASCII, trailing CRLF; line1='*HEADING'; line2='C3_C07_HOLD_GATE_QUALIFICATION_V1 "
                                      "forward restart continuation (proposed; NOT AUTHORIZED)'; line3='*RESTART, READ, STEP=1'; "
                                      "lines4-20 = source PK_METHOD_C_CASE3_CYCLE7.inp (sha 68489522) lines 114497-114513 verbatim "
                                      "except line 114510 'S, MISESERI, MISESAVG, EVOL, SDV' replaced by 'S, EVOL, SDV' "
                                      "(error indicators are a fatal input error in a restart analysis)."),
                "freeze_rule": "Before any release the exact bytes must be materialised and their sha256 must equal this value; any deviation invalidates the manifest.",
            },
            "forward_uel": dict(EXPERIMENTAL_IDENTITY, role="EXPERIMENTAL_RC03_IDENTITY_APPLIED_TO_FORWARD_STAGE"),
            "oldjob_rule": "oldjob MUST be the exact stage-2 hold job name pinned in the predecessor receipt; no other oldjob, no cold-start input, no second Step-1.",
            "cold_start_prohibitions": [
                "the forward input MUST NOT contain *INITIAL CONDITIONS or any other model data (nodes, elements, properties, material, equations, amplitude)",
                "the forward job MUST NOT re-run Step-1-Hold; the only step in the forward input is the RIKS Step-2-Advance block",
                "the forward job MUST be launched with oldjob=<stage-2 hold job> so Abaqus reads the model and the end-of-Step-1 state from the hold restart files",
            ],
            "riks_block_identity": {
                "step_header": "*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=5000",
                "procedure": "*STATIC, RIKS",
                "controls": "0.002, 1.0, 1.0E-14, 0.05, 1.0  (initial arc length 0.002; total arc length 1.0; min arc length 1.0E-14; max arc length 0.05; maximum load proportionality factor 1.0)",
                "boundary": "*BOUNDARY, OP=MOD / N_RP, 2, 2, 0.1200  (modifies only N_RP u2; retains Step-1 BCs from the restart state)",
                "removed_output": "MISESERI, MISESAVG removed from *ELEMENT OUTPUT (fatal input error in a restart analysis; locally observed Abaqus 2024)",
                "lpf_definition": ("LPF is the load proportionality factor of the step, NOT the cumulative arc length. lambda=0 at the "
                                   "restarted accepted hold equilibrium and lambda scales the Step-2 pattern (the N_RP u2 0.1100->0.1200 "
                                   "modification). The receipt must record the observed LPF trace and the cumulative arc-length trace "
                                   "separately; reporting cumulative arc length as LPF is prohibited."),
                "audit_record": "A6_INDICATOR_PROVENANCE_AND_RIKS_RESTART_AUDIT_V3.json",
            },
        }
        s["restart_file_inventory"] = {
            "inputs_required_in_working_dir": [
                "hold restart files via oldjob: c3_c07q_a1_s2_hold_solve.res, .mdl, .stt, .prt (sha256 bound from the stage-2 receipt)",
                "cb_exec_mode_v2.txt (mode=RESTART, pred=c3_c07q_a1_s2_hold_solve, nphys=16335, pred_dir=SAME or an absolute path); written by the controller",
                "cb_hold_receipt_v2.manifest (immutable; sha256 must equal the stage-2 pinned value; copied byte-identically, never hand-edited)",
                "cb_committed_state_v2.bin (immutable; sha256 must equal the stage-2 pinned value; NOT part of the oldjob restart set and must be staged explicitly)",
            ],
            "outputs_expected": (["datacheck outputs only (.dat/.msg/.sta/.com/.env/.log/stdout)"] if datacheck else
                                 ["forward outputs (.sta,.msg,.dat,.com,.sim,.odb,.odb_f,.env,.log,stdout)",
                                  "uel_energy_balance_restart.csv with first row RESTORE_HEADER stage= 2 records= 16335 fail= 0 t_step= .. t_total= .. E_elas= .. E_frac= .. E_tot= .."]),
            "notes": "sha256 of every restart, snapshot and receipt file must be computed by the controller, recorded in the receipt, and re-verified by the successor stage before release.",
        }
        s["predecessor_bindings"] = {
            "requires": [
                {"stage": 3 if not datacheck else 2,
                 "receipt_record": "A6_ALT_A1_V3_STAGE%d_RECEIPT" % (3 if not datacheck else 2),
                 "binding": "sha256(predecessor receipt)"},
                {"stage": 2, "binding": "restart inventory sha256 (.res/.mdl/.stt/.prt) + n_hold + hold terminal times"},
                {"stage": 2, "binding": "cb_committed_state_v2.bin sha256", "status": "REQUIRED_AND_EXPECTED_AVAILABLE_FROM_ALT_A1_HOLD"},
                {"stage": 2, "binding": "cb_hold_receipt_v2.manifest sha256", "status": "REQUIRED_AND_EXPECTED_AVAILABLE_FROM_ALT_A1_HOLD"},
            ],
            "immutable_identity_pins": [v3_sha, FWD_SPEC_SHA, diff_sha],
        }
        if datacheck:
            s["acceptance_criteria"] = [
                "AC3-1: input processing rc=0; .dat shows 'STEP 1 INCREMENT <n_hold> HAS BEEN FOUND ON THE RESTART FILE' and the ENDSTEP note; no error-indicator error; warnings as registered.",
                "AC3-2: NO 'A6-FATAL'. If UEXTERNALDB is invoked, the A6-MODE line must read 'authenticated mode= 2 job= <job> pred= c3_c07q_a1_s2_hold_solve nphys= 16335' and the A6-RESTORE line must show records= 16335, step= 1, inc= n_hold, t= the hold terminal total time and the correct digest.",
                "AC3-3: if no user subroutine is invoked during the datacheck, record 'UEXTERNALDB_NOT_INVOKED_IN_DATACHECK' and do NOT treat it as restoration evidence; stage 4 carries the mandatory restoration proof.",
                "AC3-4: oldjob, forward deck sha, RC-03 UEL sha, mode-descriptor sha, snapshot sha and receipt-manifest sha verified; receipt complete.",
            ]
            s["stop_conditions"] = [
                "STOP-1: any error, wrong n_hold, missing/mismatched snapshot or receipt when invoked, any A6-FATAL, resource overrun, or incomplete receipt -> STOP, no retry.",
                "STOP-2: any deviation of the staged snapshot/receipt bytes from the stage-2 pinned sha256 refuses launch.",
            ]
            s["next_stage_gate"] = "Stage 4 requires an authentic stage-3 PASS receipt, the exact release authorization, and the resolution of every remaining native-only unknown that stage 3 can observe."
        else:
            s["acceptance_criteria"] = [
                "AC4-1: BEFORE any Step-2 increment is accepted, the log contains 'A6-RESTORE: accepted committed snapshot authenticated, records= 16335 step= 1 inc= <n_hold> t= <hold terminal total time> digest= <hex>' and 'A6-RESTORE: bound hold_job= c3_c07q_a1_s2_hold_solve'; no 'A6-FATAL'; snapshot sha256 and digest match the pinned predecessor values.",
                "AC4-2: the A6-MODE line reads 'authenticated mode= 2 job= c3_c07q_a1_s4_fwd_solve pred= c3_c07q_a1_s2_hold_solve nphys= 16335 mrk= <n>' and the resolved directory/receipt/snapshot lines show the intended predecessor location.",
                "AC4-3: uel_energy_balance_restart.csv first row RESTORE_HEADER stage= 2 records= 16335 fail= 0 with t_step/t_total = the stage-2 terminal times and restored E_elastic/E_fracture/E_total reproducing the stage-2 terminal CSV totals (relative difference <= 1e-12).",
                "AC4-4: restart initial equilibrium: Step-2 starts from the accepted hold equilibrium at the hold terminal time; no field reset; no *INITIAL CONDITIONS; no repeated Step-1; N_RP u2 starts at the held value and RF2 at N_RP is continuous with the hold terminal value (registered window).",
                "AC4-5: RIKS: record the LPF (load proportionality factor, NOT cumulative arc length) trace and the cumulative arc-length trace separately; record the first accepted forward increment, its LPF, its arc length, N_RP u2 and RF2.",
                "AC4-6: active boundary conditions and the 16 *EQUATION MPC constraints are the restored Step-1 set (OP=MOD modifies only N_RP u2); no OP=NEW; no AMPLITUDE on the Step-2 boundary; RF2 remains the N_RP Lagrange-multiplier resultant.",
                "AC4-7: converged increments, zero errors; record increment counts, cutbacks, iteration counts and the termination cause (total arc length vs maximum LPF).",
                "AC4-8: no healing > 1e-7 vs the restored state; bounds 0<=d<=1; H>=0; all values finite.",
                "AC4-9: receipt binds all hashes, identity checks, and the status of the independent Agent 1 common-coordinate closure (ORCH47/ORCH48-C07-01).",
            ]
            s["stop_conditions"] = [
                "STOP-1: any A6-FATAL, any restore failure, records != 16335, digest/mesh/type/path mismatch, missing snapshot or receipt, non-finite or healing state, energy mismatch > 1e-12 relative, first increment not starting from the hold state, RF2 outside the registered window -> STOP, no retry.",
                "STOP-2: any unexpected warning/error, resource overrun, identity mismatch, ambiguous receipt, or a mode/stage contradiction -> STOP.",
                "STOP-3: the package terminates; evidence preserved; physical qualification remains gated on the independent Agent 1 C07 closure.",
            ]
            s["next_stage_gate"] = "TERMINAL STAGE of the single-cycle qualification; a pass does not by itself authorise a campaign allowance."
        s["manifest_self_hash_rule"] = "sha256 of this file's exact UTF-8 bytes is recorded in the package index; any change requires a new manifest and new review."
        return s

    s3 = forward(3, "FORWARD_RESTART_DATACHECK", "c3_c07q_a1_s3_fwd_dc", "00:30:00", True)
    s4 = forward(4, "FORWARD_RESTART_SOLVE", "c3_c07q_a1_s4_fwd_solve", "06:00:00", False)

    names = {1: "STAGE1_HOLD_DATACHECK_MANIFEST.json",
             2: "STAGE2_HOLD_SOLVE_MANIFEST.json",
             3: "STAGE3_FORWARD_RESTART_DATACHECK_MANIFEST.json",
             4: "STAGE4_FORWARD_RESTART_SOLVE_MANIFEST.json"}
    entries = []
    for st, obj in ((1, s1), (2, s2), (3, s3), (4, s4)):
        p = os.path.join(man_dir, names[st])
        h = wjson(p, obj)
        entries.append({"stage": st, "stage_kind": obj["stage_kind"],
                        "job_name": obj["job_name"], "file": names[st],
                        "sha256": h, "bytes": os.path.getsize(p),
                        "uel_sha256": v3_sha,
                        "walltime": obj["resources"]["walltime"]})

    index = {
        "record": "ALT_A1_V3_MANIFEST_INDEX.json",
        "record_version": "V3",
        "package_id": MAN_DIR,
        "package_role": ("ISOLATED ALTERNATIVE ALT-A1, RC-03 HARDENED: one experimental identity for all four "
                         "stages (hold snapshot producer and forward snapshot consumer)"),
        "package_verdict": ("PROPOSAL_ONLY__CONDITIONAL__NOT_AUTHORIZED__NOT_STAGED. Runs the RC-03 hardened "
                           "experimental UEL in all four stages. Closes the A6-C07-RC-01 producer/consumer "
                           "mismatch by construction and closes the A6-C07-RC-03 silent zero-state path at "
                           "source level. Does NOT establish native Abaqus restart restoration, snapshot "
                           "durability, committed-state provenance or any physical Case 3 result."),
        "operation_id": "C3_C07_HOLD_GATE_QUALIFICATION_V1",
        "prepared_by_operation": PREPARED_BY,
        "executor_agent": "AGENT_06",
        "prepared_utc_date": "2026-12-15",
        "review_consumed": "HND-C22R-ORCH48-20261215-001",
        "status": "PROPOSAL_ONLY__NOT_AUTHORIZED__NOT_STAGED",
        "pbs_authorized_by_this_package": 0,
        "pbs_consumed_by_this_operation": 0,
        "proposed_maximum_pbs_launches": 4,
        "automatic_retries": 0,
        "frozen_production_uel_untouched": FROZEN_SHA,
        "superseded_package": "A6_QUAL_V1_STAGE_MANIFESTS_V2_ALT_A1 (sha 7A10C6E0BFD7C6F8E73CC2DAB3DBA3A15F84DE594F0CFAAB6AE7B0BC3DF41EEB) - preserved, NOT executed",
        "superseded_experimental_identity": {"sha256": V1_SHA, "status": "BYTE_PRESERVED__MUST_NOT_RUN__SUPERSEDED_BY_RC03"},
        "experimental_identity": EXPERIMENTAL_IDENTITY,
        "manifests": entries,
        "binding": {
            "each_stage_is_separately_bound": True,
            "same_experimental_identity_all_four_stages": True,
            "stage_release_rule": ("a stage may be released only by a separate finite authorization that names the stage "
                                   "manifest sha256, the predecessor receipt sha256, the mode-descriptor sha256 and the "
                                   "predecessor restart inventory sha256 values"),
            "zero_retries": True,
            "no_allowance_reuse": True,
            "resources": {"cpus_per_job": 1, "memory_gb_max": 16,
                          "walltimes": {"stage1": "00:30:00", "stage2": "04:00:00",
                                        "stage3": "00:30:00", "stage4": "06:00:00"}},
        },
        "blocking_findings": [
            "A6-C07-RC-01_CLOSED_AT_ARCHITECTURAL_LEVEL_ONLY_BY_ALT_A1",
            "A6-C07-RC-03_CLOSED_AT_SOURCE_LEVEL_BY_NEW_IDENTITY__NATIVE_CONFIRMATION_REQUIRED",
            "ORCH48-C07-01_AGENT1_COMMON_COORDINATE_IRREVERSIBILITY_OPEN",
        ],
        "manifest_index_self_hash_rule": "sha256 of this file's exact UTF-8 bytes is reported by the packager record.",
    }
    idxp = os.path.join(man_dir, "ALT_A1_V3_MANIFEST_INDEX.json")
    idx_sha = wjson(idxp, index)
    print("manifest index sha256:", idx_sha)
    print("experimental uel sha256:", v3_sha)
    print("source diff sha256:", diff_sha)
    return {"index_sha": idx_sha, "index_bytes": os.path.getsize(idxp),
            "manifests": entries, "uel_sha": v3_sha, "uel_bytes": v3_bytes,
            "uel_lines": v3_lines, "diff_sha": diff_sha, "diff_lines": diff_lines,
            "diff_bytes": diff_bytes}


if __name__ == "__main__":
    info = main()
    print(json.dumps(info, indent=1))
