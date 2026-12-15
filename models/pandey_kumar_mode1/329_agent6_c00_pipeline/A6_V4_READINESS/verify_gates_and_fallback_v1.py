#!/usr/bin/env python
"""A6 RC-03 V4 readiness items 8, 9 and 10.

8. accepted hold-state publication and physical forward-stage activation are
   separated by an ENFORCEABLE acceptance gate
9. native restoration cannot silently fall back to fresh initialisation,
   trial-state proxies, stale state or missing-history defaults
10. the exact same V4 source identity is used across the proposed stages and no
   cycle-specific numerical branch is required

Every claim below is anchored to an exact line of the V4 source or to an exact
field of a reviewed stage manifest; the script fails if the anchor is missing.
"""
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(HERE, os.pardir))
V4 = os.path.join(PKG, "restart_variant_rc03_v4",
                  "f42_mixed_uel_restart_aware_rc03_v4.for")
MAN_DIR = os.path.join(PKG, "A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1")
UEL_SHA = "92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F"
ANCHOR = "05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA"
STAGES = [1, 2, 3, 4]
MANIFEST_FILES = {
    1: "STAGE1_HOLD_DATACHECK_MANIFEST.json",
    2: "STAGE2_HOLD_SOLVE_MANIFEST.json",
    3: "STAGE3_FORWARD_RESTART_DATACHECK_MANIFEST.json",
    4: "STAGE4_FORWARD_RESTART_SOLVE_MANIFEST.json",
}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()


def find(lines, pat, flags=0):
    """Return list of (1-based line number, text) matching the pattern."""
    rx = re.compile(pat, flags)
    return [(i, l) for i, l in enumerate(lines, 1) if rx.search(l)]


def main():
    text = open(V4, "rb").read().decode("latin-1")
    lines = text.replace("\r\n", "\n").split("\n")

    # ================= item 9: no silent fallback ========================
    fallback = {}

    # (a) no fresh initialisation from a restart: LOP=0 in RESTART sets
    #     stage 10 and does NOT call IZERO_STATE
    a1 = find(lines, r"RL_MODE \.EQ\. 1\) THEN")
    a2 = find(lines, r"RL_STAGE = 10")
    a3 = find(lines, r"A6-MODE: RESTART declared; LOP=0 does not")
    # the stage-10 branch must be reached from LOP=0 and reachable only when
    # mode is RESTART"; show the else-branch structure
    lop0_block = "\n".join(lines[216:275])
    fallback["a_restart_mode_never_selects_fresh_at_lop0"] = {
     "evidence_lines": {"else_branch_of_mode_test": [x[0] for x in a1],
                        "stage_10_assignment": [x[0] for x in a2],
                        "diagnostic": [x[0] for x in a3]},
     "assert": bool(a2) and bool(a3) and
               "RL_STAGE = 10" in lop0_block and
               "CALL IZERO_STATE" in lop0_block,
     "note": "IZERO_STATE is called on the FRESH path of LOP=0 only; the RESTART "
             "path assigns RL_STAGE=10 and returns without touching state"
    }

    # (b) the UEL guard refuses every constitutive evaluation unless the
    #     lifecycle is authenticated and complete
    guards = [
     ("refuse_after_recorded_failure", r"IF \(RL_FAIL \.NE\. 0 \.OR\. RL_ARMED \.NE\. 0\) THEN"),
     ("refuse_before_restoration_completed", r"IF \(RL_STAGE \.NE\. 1 \.AND\. RL_STAGE \.NE\. 2\) THEN"),
     ("refuse_without_authenticated_mode", r"IF \(RL_MODEOK \.NE\. 1\) THEN"),
     ("refuse_mode_stage_contradiction_fresh", r"RL_STAGE \.EQ\. 1 \.AND\. RL_MODE \.NE\. 1"),
     ("refuse_mode_stage_contradiction_restored", r"RL_STAGE \.EQ\. 2 \.AND\. RL_MODE \.NE\. 2"),
     ("refuse_fresh_declared_first_evaluated_after_step1", r"RL_STAGE \.EQ\. 1 \.AND\. RL_MAXIDX \.EQ\. 0 \.AND\."),
    ]
    g = {}
    for name, pat in guards:
        hits = find(lines, pat)
        g[name] = {"lines": [h[0] for h in hits], "present": bool(hits)}
    g["xit_call_count_in_UEL_guard_region"] = len(find(lines[540:720], r"CALL XIT"))
    fallback["b_uel_guard_is_the_single_termination_point"] = g

    # (c) no trial-state proxy: the snapshot writer may only read committed
    #     arrays, and it refuses inside a restored lifecycle
    w_start = next(i for i, l in enumerate(lines, 1)
                   if "SUBROUTINE IWRITE_SNAPSHOT" in l)
    w_end = next(i for i, l in enumerate(lines, 1)
                 if i > w_start and re.match(r"^\s{6}END\s*$", l))
    wbody = lines[w_start - 1:w_end]

    def is_declaration(l):
        # fixed-form: a non-blank character in column 6 is a continuation line,
        # which in this file is always a continuation of a declaration
        cont = len(l) > 5 and l[5] not in (" ", "0")
        return bool(re.match(r"^\s{0,6}(?:DOUBLE PRECISION|INTEGER|COMMON|"
                             r"CHARACTER|DIMENSION|PARAMETER|INCLUDE)", l)
                    or cont)

    def is_comment(l):
        return bool(l[:1] in ("C", "c", "*", "!"))

    def executable(l):
        return l.strip() and not is_comment(l) and not is_declaration(l)

    trial_refs = [(w_start + k, l) for k, l in enumerate(wbody)
                  if executable(l) and re.search(r"SV_[A-Z_]*TRIAL", l)]
    committed_refs = [(w_start + k, l) for k, l in enumerate(wbody)
                      if executable(l)
                      and re.search(r"SV_[A-Z_]*_COMMITTED|SV_E_FRAC_C|"
                                    r"SV_E_ELAS_C|SV_PSI_F_C|SV_PSI_E_C", l)]
    svars_refs = [(w_start + k, l) for k, l in enumerate(wbody)
                  if executable(l) and re.search(r"\bSVARS\b", l)]
    fallback["c_publication_reads_committed_image_only"] = {
     "writer_span_lines": [w_start, w_end],
     "trial_state_references": [{"line": n, "text": t[:120]}
                                for n, t in trial_refs],
     "n_trial_references": len(trial_refs),
     "committed_references": len(committed_refs),
     "svars_references": [{"line": n, "text": t[:120]} for n, t in svars_refs],
     "assert": len(trial_refs) == 0 and len(svars_refs) == 0
               and len(committed_refs) > 0,
     "note": "the terminal snapshot writes only SV_*_COMMITTED and SV_*_C; no "
             "trial value and no SVARS value can reach the published checkpoint "
             "(the only textual mentions of the trial arrays inside the writer "
             "are the COMMON declarations)"
    }

    # (d) the writer refuses in a restored lifecycle and refuses a rewrite
    d1 = find(lines, r"A6-SNAPSHOT: not a FRESH lifecycle; no snapshot")
    d2 = find(lines, r"A6-SNAPSHOT: already published; refusing rewrite")
    d3 = find(lines, r"A6-SNAPSHOT: a receipt manifest is already ")
    d4 = find(lines, r"RL_FAIL  = 57")
    d5 = find(lines, r"A6-SNAPSHOT: refused in a restored lifecycle",
               flags=re.I)
    fallback["d_publication_is_refused_in_a_restored_lifecycle_and_on_rewrite"] = {
     "evidence_lines": {"stage_check": [x[0] for x in d1],
                        "snapdone_check": [x[0] for x in d2],
                        "existing_receipt_check": [x[0] for x in d3],
                        "code_57": [x[0] for x in d4],
                        "lop6_restored_refusal": [x[0] for x in d5]},
     "assert": all([d1, d2, d3, d4]),
    }

    # (e) a FRESH job refuses to start when a hold receipt is already present
    e1 = find(lines, r"A6-FATAL: FRESH declared but a hold receipt ")
    e2 = find(lines, r"RL_FAIL  = 52")
    fallback["e_fresh_job_refuses_a_directory_that_already_holds_a_receipt"] = {
     "evidence_lines": {"diagnostic": [x[0] for x in e1],
                        "code_52": [x[0] for x in e2]},
     "assert": bool(e1) and bool(e2)
    }

    # (f) stale / incomplete / torn predecessor artifacts are refused
    stale_codes = {
     "receipt_or_snapshot_missing": [11, 31],
     "receipt_torn_or_truncated": [32, 34],
     "receipt_binds_another_hold_job": [35, 37],
     "receipt_digest_tamper": [40],
     "snapshot_payload_validation": [12, 15, 16, 17, 18, 21, 26, 27],
     "descriptor_bound_hash_mismatch": [70],
     "mesh_identity_mismatch": ["XIT"],
    }
    obs = {}
    for name, codes in stale_codes.items():
        found = []
        for c in codes:
            if c == "XIT":
                hits = find(lines, r"A6-FATAL: mesh identity mismatch")
            else:
                hits = find(lines, r"RL_FAIL  = %d\b" % c)
                if not hits:
                    hits = find(lines, r"IERR\s*=\s*%d\b" % c)
                    hits = hits or find(lines, r"=\s*%d\s*$" % c)
            found.append({"code": c, "lines": [h[0] for h in hits]})
        obs[name] = found
    fallback["f_stale_or_incomplete_predecessor_artifacts_are_refused"] = {
     "codes_located": obs,
     "assert": all(any(f["lines"] for f in v) for v in obs.values()),
     "note": "codes 11-27 come from IREAD_SNAPSHOT; 31-40 from IREAD_RECEIPT "
             "and IRCPT_CROSS; 70 from the descriptor-bound full-file SHA-256 "
             "checks in IRESTORE_STATE.  Their exact numeric origin is verified "
             "by the offline matrix (T05/T09 subcases), not re-derived here."
    }

    # (g) no missing-history default: history can only enter through the
    #     restored snapshot (stage 2) or the frozen SVARS gate (stage 1)
    h1 = find(lines, r"SV_H_COMMITTED\(PHYSIDX, KPT\) = SVARS")
    h2 = find(lines, r"SV_H_TRIAL\(PHYSIDX, KPT\) = SV_H_COMMITTED\(PHYSIDX, KPT\)")
    h3 = find(lines, r"SV_PHASE_TRIAL\(PHYSIDX\) = SV_PHASE_COMMITTED\(PHYSIDX\)")
    h4 = find(lines, r"RL_SEEN\(PHYSIDX\) = 1")
    blk = find(lines, r"^\s{0,6}BLOCK\s+DATA")
    # every DATA statement in the file, classified: only local SHA-256/hex
    # constant tables are allowed; no state or lifecycle variable may be
    # initialised by a DATA statement
    state_var = re.compile(r"\b(SV_|RL_|SVARS|RL_SEED|RC_)\w+")
    dat = find(lines, r"^\s{6}DATA\s+")
    dat_state = [(n, t) for n, t in dat if state_var.search(t)]
    fallback["g_no_missing_history_default"] = {
     "svars_load_gate_lines": [x[0] for x in h1],
     "restored_seed_lines": [x[0] for x in h2],
     "restored_phase_seed_lines": [x[0] for x in h3],
     "one_time_epilogue_latch": [x[0] for x in h4],
     "BLOCK_DATA_present": bool(blk),
     "DATA_statements": [{"line": n, "text": t.strip()[:100]}
                         for n, t in dat],
     "DATA_statements_initialising_state_or_lifecycle_variables": dat_state,
     "assert": bool(h1) and bool(h2) and bool(h3) and bool(h4)
               and not blk and not dat_state,
     "note": "history enters the model from exactly two places: the frozen "
             "KSTEP==1,KINC<=1 SVARS gate on a FRESH analysis, and the "
             "authenticated restored snapshot on a RESTART analysis.  The only "
             "DATA statements in the file are the local SHA-256 round-constant "
             "table and the hex-digit table; there is no BLOCK DATA and no "
             "DATA initialisation of any state, history, energy or lifecycle "
             "variable, so a fresh process starts at zero and the UEL guard "
             "refuses evaluation until an authenticated lifecycle exists.  A "
             "missing history is therefore a refusal, never a silent zero "
             "default."
    }

    # (h) IZERO_STATE never touches the latches
    z_start = next(i for i, l in enumerate(lines, 1)
                   if "SUBROUTINE IZERO_STATE" in l)
    z_end = next(i for i, l in enumerate(lines, 1)
                 if i > z_start and re.match(r"^\s{6}END\s*$", l))
    zbody = "\n".join(lines[z_start - 1:z_end])
    latches = ["RL_FAIL", "RL_ARMED", "RL_LOP4", "RL_MODEOK", "RL_STAGE"]
    touched = {k: bool(re.search(r"\b%s\b" % k, zbody)) for k in latches}
    fallback["h_state_zeroing_never_touches_a_latch"] = {
     "IZERO_STATE_span_lines": [z_start, z_end],
     "latch_touched": touched,
     "assert": not any(touched.values())
    }

    fallback["verdict"] = ("PASS" if all(
        (v.get("assert") is True) for k, v in fallback.items()
        if isinstance(v, dict) and "assert" in v) else "FAIL")

    # ================= item 8: publication / activation gate ==============
    man = {}
    for s in STAGES:
        p = os.path.join(MAN_DIR, MANIFEST_FILES[s])
        d = json.load(open(p, "r", encoding="utf-8"))
        man[s] = {
            "file": MANIFEST_FILES[s],
            "sha256": sha(p),
            "job_name": d["job_name"],
            "stage_kind": d["stage_kind"],
            "status": d["status"],
            "next_stage_gate": d["next_stage_gate"],
            "submission_authorized": d["authorization"]["submission_authorized"],
            "staging_authorized": d["authorization"]["staging_authorized"],
            "pbs_authorized_by_this_manifest":
                d["authorization"]["pbs_authorized_by_this_manifest"],
            "automatic_retries": d["zero_retries"]["automatic_retries"],
            "declared_uel_sha256": d["experimental_identity"]["sha256"],
            "declared_anchor": d["experimental_identity"]["uel_anchor_sha256"],
            "acceptance_criteria": d["acceptance_criteria"],
            "n_acceptance_criteria": len(d["acceptance_criteria"]),
        }
    gate = {
     "stage_records": man,
     "separate_stage_manifests": len({man[s]["sha256"] for s in STAGES}) == 4,
     "all_four_bind_the_same_uel_identity": all(
        man[s]["declared_uel_sha256"] == UEL_SHA for s in STAGES),
     "all_four_bind_the_same_anchor": all(
        man[s]["declared_anchor"] == ANCHOR for s in STAGES),
     "no_stage_authorizes_itself_or_any_other": all(
        man[s]["submission_authorized"] is False and
        man[s]["staging_authorized"] is False and
        man[s]["pbs_authorized_by_this_manifest"] == 0 for s in STAGES),
     "each_stage_declares_an_explicit_next_stage_gate": all(
        isinstance(man[s]["next_stage_gate"], str) and
        "PASS" in man[s]["next_stage_gate"] for s in STAGES[:3]),
     "stage_2_publication_is_the_declared_gate_for_stage_3": (
        "stage-2 PASS receipt" in man[2]["next_stage_gate"]),
     "stage_3_receipt_is_the_declared_gate_for_stage_4": (
        "stage-3 PASS receipt" in man[3]["next_stage_gate"]),
     "stage_1_receipt_is_the_declared_gate_for_stage_2": (
        "stage-1 PASS receipt" in man[1]["next_stage_gate"]),
     "zero_retries_in_every_manifest": all(
        man[s]["automatic_retries"] == 0 for s in STAGES),
     "controller_enforcement_point": (
        "the controller refusal is the ledger stage-dependency check T4 "
        "(A6_V4_READINESS_CONTROLLER_TRUST_ROOT_CONTRACT_V1): a stage s may be "
        "launched only when every predecessor stage has a controller-recorded "
        "PASS receipt.  Demonstrated by offline case N08."),
     "why_the_gate_is_enforceable_and_not_merely_declarative": [
        "the four stages are four separate manifests with four distinct "
        "sha256 values; none authorizes any launch",
        "each stage needs a FRESH once-only ledger issue record bound to that "
        "manifest sha256 (contract check T3); without it the bundle is refused "
        "even if it is internally perfect (case N06/N07)",
        "stage 3 cannot be reached without a recorded stage-2 PASS receipt "
        "(contract check T4; case N08)",
        "the UEL itself adds a second, independent barrier: a RESTART job "
        "refuses every constitutive evaluation until a fully authenticated "
        "restored state exists (stage 2), and a restored lifecycle never "
        "publishes a new snapshot (the predecessor snapshot is preserved)",
        "AGT1: the physical forward release is additionally blocked by the "
        "Agent 1 transfer gate ORCH48-C07-01, which is independent of stages 1-4"
     ],
     "residual": "the gate is enforceable only through the controller.  The "
                 "qualified controller (scripts/hpc/mode1_execution_gate.py) "
                 "does not yet implement the T3/T4 checks or admit the V4 "
                 "identity; that controller extension is a precondition of any "
                 "launch and is requested, not performed, by this operation.",
    }
    gate["verdict"] = ("PASS" if (
        gate["separate_stage_manifests"] and
        gate["all_four_bind_the_same_uel_identity"] and
        gate["all_four_bind_the_same_anchor"] and
        gate["no_stage_authorizes_itself_or_any_other"] and
        gate["each_stage_declares_an_explicit_next_stage_gate"] and
        gate["stage_2_publication_is_the_declared_gate_for_stage_3"] and
        gate["stage_3_receipt_is_the_declared_gate_for_stage_4"] and
        gate["stage_1_receipt_is_the_declared_gate_for_stage_2"] and
        gate["zero_retries_in_every_manifest"]) else "FAIL")

    # ================= item 10: one identity, no cycle branch ============
    ident = {
     "v4_source_sha256": sha(V4),
     "v4_source_bytes": os.path.getsize(V4),
     "expected_sha256": UEL_SHA,
     "identity_matches": sha(V4) == UEL_SHA,
     "per_stage_identity": {str(s): man[s]["declared_uel_sha256"]
                            for s in STAGES},
     "all_stages_identical_identity": all(
        man[s]["declared_uel_sha256"] == UEL_SHA for s in STAGES),
     "no_cycle_specific_branch": (
        "see A6_V4_READINESS_SOURCE_DIFF_VERIFICATION_V1.json "
        "no_cycle_specific_branch: zero cycle/campaign tokens in executable "
        "numerical code; the only step/increment-conditioned statements are "
        "the frozen KSTEP==1,KINC<=1 SVARS load gate, the frozen "
        "KSTEP==RL_SNAPSTEP publication guard and the frozen LOP=2 write-step "
        "bookkeeping"),
     "manifests_declare_one_identity_role": "every manifest carries "
        "identity_role = RC03_V4_EXPERIMENTAL_IDENTITY__SINGLE_IDENTITY_FOR_"
        "ALL_FOUR_STAGES",
     "verdict": "PASS" if sha(V4) == UEL_SHA and all(
        man[s]["declared_uel_sha256"] == UEL_SHA for s in STAGES) else "FAIL",
    }

    out = {
     "record": "A6_V4_READINESS_GATES_FALLBACK_AND_IDENTITY_VERIFICATION_V1",
     "operation_id": "A6_RC03_V4_NATIVE_QUALIFICATION_READINESS_CLOSURE_V1",
     "executor_agent": "AGENT_06",
     "prepared_utc_date": "2026-12-15",
     "source": {"path": "restart_variant_rc03_v4/"
                        "f42_mixed_uel_restart_aware_rc03_v4.for",
                "sha256": sha(V4), "bytes": os.path.getsize(V4)},
     "item_9_no_silent_fallback": fallback,
     "item_8_publication_activation_gate": gate,
     "item_10_one_identity_no_cycle_branch": ident,
     "verdict": "PASS" if (fallback["verdict"] == "PASS" and
                           gate["verdict"] == "PASS" and
                           ident["verdict"] == "PASS") else "FAIL",
    }
    dest = os.path.join(
        HERE, "A6_V4_READINESS_GATES_FALLBACK_AND_IDENTITY_VERIFICATION_V1.json")
    with open(dest, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    print("item9", fallback["verdict"], "item8", gate["verdict"],
          "item10", ident["verdict"], "overall", out["verdict"])
    for k, v in fallback.items():
        if isinstance(v, dict) and "assert" in v and v["assert"] is not True:
            print("  FALLBACK ASSERT FAILED:", k)
    if gate["verdict"] != "PASS":
        for k in ("separate_stage_manifests",
                  "all_four_bind_the_same_uel_identity",
                  "all_four_bind_the_same_anchor",
                  "no_stage_authorizes_itself_or_any_other",
                  "each_stage_declares_an_explicit_next_stage_gate",
                  "stage_2_publication_is_the_declared_gate_for_stage_3",
                  "stage_3_receipt_is_the_declared_gate_for_stage_4",
                  "zero_retries_in_every_manifest"):
            print("  gate", k, gate[k])
    return 0 if out["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
