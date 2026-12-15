"""Agent 5 v5: deterministic offline donor-to-receiver state-propagation trace.

Consumes the authenticated committed-state artifacts of the prospective C07
transition and drives the concrete Case 3 backend preparation:

  C06 terminal state artifact (sha256 F89A7FA1... recorded as
  donor_terminal_state_sha256 in the committed C3_PROSP_C07_PREPARATION_MANIFEST)
        -> companion-UMAT STATEV extraction channel (STATEV1=d, STATEV2=H)
        -> qualified transfer (transfer_nodal_fields / transfer_gp_history;
           generator code sha256 18491F56...)
        -> concrete state ABI initialization records (18 values/element,
           triangle asymmetry handled)
        -> comparison with the committed C07 deck *INITIAL CONDITIONS block
        -> deterministic hold-only deck derivative (Agent 6 preview sha 7CB9E80D...)
        -> bounded offline hold-slot manifests + mocked scheduler/Abaqus
           boundaries (the ONLY mocked external boundaries).

Output: A5_DONOR_TO_RECEIVER_TRACE_V1.json in this directory. Offline; 0 PBS;
no production files written (all bounded workdir artifacts go to the session
scratchpad / the caller-specified campaign root).
"""
from __future__ import division, print_function

import argparse
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import campaign_engine as ce  # noqa: E402
import campaign_engine  # noqa: E402
import case3_backend as cb  # noqa: E402
import state_abi as abi  # noqa: E402

SYNTHETIC_ENVELOPE_AUTH_SEED = "A5_V5_OFFLINE_BOUNDED_NOT_A_DECISION_A_GRANT"
# Independently reproduced digests of the qualified transfer on the
# authenticated C06 terminal state (full second run in this operation; bitwise
# identical to the prior session reproduction proto_out.json).
EXPECTED_TRANSFER_DIGESTS = {
    "recip_u": "B9C56EFCBA44BA3D72B0F9ABB04BB998E6389B8A44933BE809D139E8AD479642",
    "recip_d": "C537A367A7AAB210D4E3F1959B574F53E72F316351AE6EAB19C152166FAC70B1",
    "recip_h_gp": "B5024BD1B8A85B836A58AA61308471D3925FA9B23D8E2986994328DFF354FCB3",
}


def _load(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _sha(path):
    return cb.file_sha256(path)


def setup_bounded_repo(repo, temp_repo):
    """Create a scratchpad repo-scope copy holding only the read-only artifacts
    needed by the production manifest scope rule and identity checks."""
    pairs = [
        (os.path.join(repo, cb.FROZEN_UEL_REL), os.path.join(temp_repo, cb.FROZEN_UEL_REL)),
        (os.path.join(repo, cb.QUALIFIED_ORCH_REL), os.path.join(temp_repo, cb.QUALIFIED_ORCH_REL)),
        (os.path.join(repo, cb.C07_PREPARATION_MANIFEST_REL),
         os.path.join(temp_repo, cb.C07_PREPARATION_MANIFEST_REL)),
        (os.path.join(repo, cb.ENTRYPOINT_REL), os.path.join(temp_repo, cb.ENTRYPOINT_REL)),
    ]
    copied = []
    for src, dst in pairs:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        copied.append({"rel": os.path.relpath(dst, temp_repo),
                       "sha256": _sha(dst), "bytes": os.path.getsize(dst)})
    return copied


def main():
    ap = argparse.ArgumentParser(description="Agent 5 v5 offline donor-to-receiver trace")
    ap.add_argument("--repo", default=os.path.abspath(os.path.join(HERE, "..", "..", "..")))
    ap.add_argument("--donor-state", required=True,
                    help="authenticated C06 terminal state JSON (sha F89A7FA1...)")
    ap.add_argument("--campaign-root", required=True,
                    help="scratchpad directory for bounded offline artifacts")
    ap.add_argument("--temp-repo", required=True,
                    help="scratchpad repo-scope copy used for the manifest scope rule")
    ap.add_argument("--out", default=os.path.join(HERE, "A5_DONOR_TO_RECEIVER_TRACE_V1.json"))
    ap.add_argument("--umax-seconds", type=float, default=0.0)
    args = ap.parse_args()

    repo = os.path.abspath(args.repo)
    temp_repo = os.path.abspath(args.temp_repo)
    campaign_root = os.path.abspath(args.campaign_root)
    scope = os.path.join(temp_repo, "models", "pandey_kumar_mode1") + os.sep
    if not campaign_root.lower().startswith(scope.lower()):
        # The production manifest scope rule (Invoke-Mode1Execution.ps1) requires
        # manifests under <repo>/models/pandey_kumar_mode1/. The bounded artifacts
        # therefore live under the scratchpad repo-scope copy, never in the repo.
        campaign_root = os.path.join(
            temp_repo, "models", "pandey_kumar_mode1", "328_agent5_case3_e2e_campaign",
            "bounded_campaign")
    os.makedirs(campaign_root, exist_ok=True)
    os.makedirs(temp_repo, exist_ok=True)

    # ---- 1. frozen UEL source verification (actual bytes of CE8D5EDC) ----
    uel_path = os.path.join(repo, abi.FROZEN_UEL_REL_PATH)
    uel_ver = abi.verify_frozen_uel_source(uel_path)
    if not uel_ver["verified"]:
        raise RuntimeError("FROZEN_UEL_ABI_VERIFICATION_FAILED: %s" % uel_ver["failed_checks"])

    # ---- 2. committed records cross-check (manifest + generation record) ----
    pm_path = os.path.join(repo, cb.C07_PREPARATION_MANIFEST_REL)
    gen_path = os.path.join(repo, cb.C07_GENERATION_RECORD_REL)
    prep_manifest = _load(pm_path)
    gen_record = _load(gen_path)
    c07_deck = os.path.join(repo, abi.C07_DECK_REL_PATH)
    c07_phys = os.path.join(repo, abi.C07_PHYS_REL_PATH)
    orch_path = os.path.join(repo, cb.QUALIFIED_ORCH_REL)
    c06_deck = os.path.join(
        repo, "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/"
              "PK_METHOD_C_CASE3_CYCLE6.inp")
    checks = []

    def add_check(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    donor_sha = _sha(args.donor_state)
    add_check("DONOR_STATE_HASH_EQUALS_COMMITTED_MANIFEST",
              donor_sha == str(prep_manifest["donor_terminal_state_sha256"]).upper()
              == str(gen_record["donor_terminal_state_sha256"]).upper()
              == abi.C06_TERMINAL_STATE_SHA256,
              "C06 terminal state sha %s" % donor_sha)
    add_check("C07_DECK_HASH_EQUALS_COMMITTED_MANIFEST",
              _sha(c07_deck) == str(prep_manifest["deck_sha256"]).upper()
              == str(gen_record["deck_sha256"]).upper() == abi.C07_DECK_SHA256,
              "C07 deck sha %s" % _sha(c07_deck))
    add_check("C07_RECEIVER_MESH_HASH_EQUALS_COMMITTED_MANIFEST",
              _sha(c07_phys) == str(prep_manifest["fresh_receiver_mesh_sha256"]).upper()
              == abi.C07_PHYS_SHA256,
              "C07 PHYS sha %s" % _sha(c07_phys))
    add_check("QUALIFIED_TRANSFER_CODE_IDENTITY",
              _sha(orch_path) == str(gen_record["generator_code_sha256"]).upper()
              == cb.QUALIFIED_ORCH_SHA256,
              "case3_single_job_orchestrator.py sha %s" % _sha(orch_path))
    add_check("FROZEN_UEL_HASH",
              _sha(uel_path) == abi.FROZEN_UEL_SHA256,
              "f42_mixed_uel.for sha %s, %d bytes, %d lines"
              % (_sha(uel_path), os.path.getsize(uel_path), uel_ver["lines"]))
    add_check("DONOR_C06_DECK_MESH_PRESENT", os.path.isfile(c06_deck),
              "C06 donor deck %s sha %s" % (c06_deck, _sha(c06_deck)))
    if not all(c["ok"] for c in checks):
        raise RuntimeError("COMMITTED_ARTIFACT_AUTHENTICATION_FAILED: %s"
                           % [c for c in checks if not c["ok"]])

    # ---- 3. bounded offline repo scope + envelope (SYNTHETIC identity) ----
    repo_scope_files = setup_bounded_repo(repo, temp_repo)
    env_spec = _load(os.path.join(HERE, "CAMPAIGN_ENVELOPE_V1.json"))
    synth_auth = hashlib.sha256(SYNTHETIC_ENVELOPE_AUTH_SEED.encode("utf-8")).hexdigest().upper()
    env_spec["campaign_id"] = "C3-A5-V5-OFFLINE-BOUNDED"
    env_spec["authorization_sha256"] = synth_auth
    env_spec["status"] = "OFFLINE_BOUNDED_NOT_AN_AUTHORIZATION"
    env = ce.CampaignEnvelope(env_spec)

    # ---- 4. architecture feasibility gate + full-cycle refusal ----
    gate_issues = ce.evaluate_architecture_feasibility(env)
    if not gate_issues or gate_issues[0]["category"] != ce.ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL:
        raise RuntimeError("ARCHITECTURE_GATE_DID_NOT_REJECT_FROZEN_SEPARATE_ROUTE")

    cfg = {
        "donor_state_path": args.donor_state,
        "donor_state_expected_sha256": abi.C06_TERMINAL_STATE_SHA256,
        "preparation_manifest_path": os.path.join(temp_repo, cb.C07_PREPARATION_MANIFEST_REL),
        "donor_mesh_path": c06_deck,
        "receiver_phys_path": c07_phys,
        "receiver_phys_expected_sha256": abi.C07_PHYS_SHA256,
        "receiver_deck_path": c07_deck,
        "receiver_deck_expected_sha256": abi.C07_DECK_SHA256,
        "expected_hold_only_sha256": cb.HOLD_ONLY_PREVIEW_SHA256,
        "k_res": abi.DEFAULT_K_RES,
    }

    boundary_log = {"runner_calls": [], "poller_calls": [], "harvester_calls": []}

    def mock_runner(argv):
        boundary_log["runner_calls"].append(list(argv))
        return {"pbs_job_id": "OFFLINE-BOUNDED-MOCK-PBS-0001",
                "exit_code": 0,
                "boundary": "SCHEDULER_AND_SUBPROCESS_MOCKED: no PowerShell/qsub executed"}

    def mock_poller(job_id):
        boundary_log["poller_calls"].append(job_id)
        return {"job_id": job_id, "job_state": "F", "Exit_status": 0,
                "boundary": "SCHEDULER_STATE_MOCKED: no guarded ssh executed"}

    def mock_harvester(job_id):
        boundary_log["harvester_calls"].append(job_id)
        return {
            "phase": "HOLD",
            "job_id": job_id,
            "boundary": "ABAQUS_ODB_SUBPROCESS_MOCKED: recorded fixture reuse, not a new job result",
            "terminal_state_reused_from": os.path.basename(args.donor_state),
            "terminal_state_reuse_label": "RECORDED_FIXTURE_REUSE_NOT_A_NEW_JOB_RESULT",
            "artifact_paths": {os.path.basename(args.donor_state): args.donor_state},
            "artifact_hashes": {os.path.basename(args.donor_state): donor_sha},
        }

    backend = cb.Case3ProductionBackend(
        env, campaign_root, runner=mock_runner, poller=mock_poller,
        harvester=mock_harvester, repo_root=temp_repo, prepare_config=cfg,
        boundary_labels={"runner_is_mock": True, "poller_is_mock": True,
                         "harvester_is_mock": True})

    full_cycle_attempt = backend.prepare_cycle(7)
    if full_cycle_attempt.get("ok"):
        raise RuntimeError("FULL_CYCLE_PREPARE_UNEXPECTEDLY_SUCCEEDED_UNDER_FROZEN_UEL")

    # ---- 5. real state transfer + receiver initialization (heavy, real data) ----
    st = backend.prepare_state_transfer_for_cycle(7, cfg)
    digests = st["digests"]
    determinism_ok = (digests["recip_u"] == EXPECTED_TRANSFER_DIGESTS["recip_u"]
                      and digests["recip_d"] == EXPECTED_TRANSFER_DIGESTS["recip_d"]
                      and digests["recip_h_gp"] == EXPECTED_TRANSFER_DIGESTS["recip_h_gp"])
    rec_meta = st["record"]
    deck_cmp = rec_meta.get("receiver_deck", {}).get("generated_vs_deck", {})
    ic_verify = rec_meta.get("receiver_deck", {}).get("ic_layout_verification", {})
    if not determinism_ok:
        raise RuntimeError("TRANSFER_NOT_DETERMINISTIC: digests %s vs %s"
                           % (digests, EXPECTED_TRANSFER_DIGESTS))

    # ---- 6. hold-only preparation (the one feasible phase) + forward refusal ----
    demo = backend.prepare_hold_only_demo(7, cfg, state_transfer=st)
    if not demo.get("ok"):
        raise RuntimeError("HOLD_ONLY_PREPARATION_FAILED: %s" % demo)
    hold_dc = demo["slots"][ce.SLOT_HOLD_DC]
    hold_solve = demo["slots"][ce.SLOT_HOLD_SOLVE]
    forward_refusal = backend.prepare_phase_slot(
        7, {"slot": ce.SLOT_FORWARD_SOLVE, "kind": "SOLVE", "phase": ce.PHASE_FORWARD},
        state_transfer=st, prepare_config=cfg)
    if forward_refusal.get("ok"):
        raise RuntimeError("FORWARD_PREPARATION_UNEXPECTEDLY_SUCCEEDED_UNDER_FROZEN_UEL")

    # ---- 7. continuous trace: submit / poll / harvest of the HOLD_DC manifest
    #         through the concrete backend with mocked external boundaries ----
    submission = backend.submit(hold_dc["manifest_path"],
                                hold_dc["job_id"], "DATACHECK")
    polled = backend.poll(submission["pbs_job_id"])
    harvested = backend.harvest(submission["pbs_job_id"])
    hold_solve_manifest = cb.validate_manifest(hold_solve["manifest_path"], env,
                                               repo_root=temp_repo)
    entry_argv = cb.execution_entrypoint_argv(hold_dc["manifest_path"], temp_repo)
    entry_display = cb.execution_entrypoint_display(hold_dc["manifest_path"], temp_repo)

    trace = {
        "record": "A5_DONOR_TO_RECEIVER_TRACE_V1",
        "operation_id": "A5_CASE3_AUTHENTIC_STATE_ABI_AND_CONCRETE_BACKEND_V5",
        "execution_scope": "OFFLINE_ONLY; 0 PBS; scheduler and Abaqus subprocess boundaries mocked",
        "inputs": {
            "frozen_uel": {"path": abi.FROZEN_UEL_REL_PATH, "sha256": abi.FROZEN_UEL_SHA256,
                           "bytes": os.path.getsize(uel_path), "lines": uel_ver["lines"]},
            "c06_terminal_state": {"path_label": "session scratchpad C06_terminal_state.json",
                                   "sha256": donor_sha,
                                   "recorded_as": "donor_terminal_state_sha256 in committed "
                                                  "C3_PROSP_C07_PREPARATION_MANIFEST.json",
                                   "extraction_channel": "companion UMAT STATEV (SDV1=d, SDV2=H)"},
            "donor_mesh": {"path_label": "PK_METHOD_C_CASE3_CYCLE6.inp", "sha256": _sha(c06_deck)},
            "receiver_mesh": {"path_label": "PK_METHOD_C_CASE3_CYCLE7_PHYS.inp", "sha256": _sha(c07_phys)},
            "receiver_deck": {"path_label": "PK_METHOD_C_CASE3_CYCLE7.inp", "sha256": _sha(c07_deck)},
            "qualified_transfer_code": {"path_label": cb.QUALIFIED_ORCH_REL,
                                        "sha256": _sha(orch_path)},
            "preparation_manifest": {"sha256": _sha(pm_path)},
            "generation_record": {"sha256": _sha(gen_path)},
        },
        "committed_record_authentication": checks,
        "frozen_uel_source_verification": {
            "verified": uel_ver["verified"],
            "check_count": len(uel_ver["checks"]),
            "failed_checks": uel_ver["failed_checks"],
            "checks": [{"id": c["id"], "ok": c["ok"],
                        "line": c.get("first_line", c.get("all_lines"))}
                       for c in uel_ver["checks"]],
        },
        "architecture_feasibility_gate": {
            "envelope_architecture": env["hold_architecture"],
            "frozen_uel_sha256": env["frozen_uel_sha256"],
            "gate_category": gate_issues[0]["category"],
            "gate_detail": gate_issues[0]["detail"],
            "full_cycle_prepare_result": {
                "ok": full_cycle_attempt.get("ok"),
                "reason": full_cycle_attempt.get("reason"),
            },
            "forward_phase_prepare_result": {
                "ok": forward_refusal.get("ok"),
                "issues": forward_refusal.get("issues"),
            },
            "agent6_reference": {
                "record": cb.A6_RESTART_EVIDENCE_REL,
                "findings": ["A6R-01", "A6R-02", "A6R-03", "A6R-04", "A6R-05", "A6R-06"],
                "blocker": "BLK-A6-01",
                "interface_defect": "BLK-A6-03",
            },
        },
        "state_transfer": {
            "counts": st["counts"],
            "coverage": st["coverage"],
            "digests": digests,
            "expected_digests_independent_reproduction": EXPECTED_TRANSFER_DIGESTS,
            "determinism_verified": determinism_ok,
            "triangle_asymmetry": st["triangle_asymmetry"],
            "transfer_code": st["transfer_code"],
            "state_transfer_record_sha256": st["record_sha256"],
        },
        "receiver_initialization": {
            "abi_version": abi.STATE_ABI_VERSION,
            "committed_c07_deck_ic_layout_verification": {
                "valid": ic_verify.get("valid"),
                "issue_count": ic_verify.get("issue_count"),
                "phase_quad_elements": ic_verify.get("phase_quad_elements"),
                "phase_tri_elements": ic_verify.get("phase_tri_elements"),
                "checked_quads": ic_verify.get("checked_quads"),
                "checked_tris": ic_verify.get("checked_tris"),
                "tri_records_with_init_slot7_equal_slot8":
                    ic_verify.get("tri_records_with_init_slot7_equal_slot8"),
                "tri_records_where_init_slot7_equals_d_avg":
                    ic_verify.get("tri_records_where_init_slot7_equals_d_avg"),
                "frozen_consumed_slots_quad_1based": [9, 10, 11, 12],
                "frozen_consumed_slots_tri_1based": [7, 8, 9],
            },
            "generated_records_vs_committed_deck": {
                "deck_records": deck_cmp.get("deck_records"),
                "generated_records": deck_cmp.get("generated_records"),
                "matching_within_tolerance": deck_cmp.get("matching_within_tolerance"),
                "mismatched_count": deck_cmp.get("mismatched_count"),
                "missing_in_generated": deck_cmp.get("missing_in_generated"),
                "max_abs_diff_per_slot_1based": deck_cmp.get("max_abs_diff_per_slot_1based"),
                "atol": deck_cmp.get("atol"),
                "all_within_tolerance": deck_cmp.get("all_within_tolerance"),
            },
            "init_block": {"sha256": hold_solve["init_block_sha256"]},
        },
        "hold_only_preparation": {
            "hold_dc": {
                "job_id": hold_dc["job_id"],
                "phase": hold_dc["phase"],
                "manifest_sha256": hold_dc["manifest_sha256"],
                "input_deck_sha256": hold_dc["input_deck_sha256"],
                "files": hold_dc["files"],
                "verified_files_count": len(hold_dc["verified_files"]),
            },
            "hold_solve": {
                "job_id": hold_solve["job_id"],
                "phase": hold_solve["phase"],
                "manifest_sha256": hold_solve["manifest_sha256"],
                "input_deck_sha256": hold_solve["input_deck_sha256"],
                "files": hold_solve["files"],
                "solve_preconditions_validated": True,
                "validated_manifest_sha256": hold_solve_manifest["manifest_sha256"],
            },
            "hold_only_deck": {
                "agent6_recorded_preview_sha256": cb.HOLD_ONLY_PREVIEW_SHA256,
                "produced_sha256": hold_dc["input_deck_sha256"],
                "matches_agent6_preview": hold_dc["input_deck_sha256"] == cb.HOLD_ONLY_PREVIEW_SHA256,
            },
        },
        "production_equivalent_command": {
            "entrypoint_argv": entry_argv,
            "entrypoint_display": entry_display,
            "manifest_parameter": os.path.basename(hold_dc["manifest_path"]),
            "manifest_self_hash_policy": "SHA256(canonical JSON, manifest_self_sha256=\"\", "
                                         "sort_keys, separators (, :), ensure_ascii)",
            "job_command_shape": hold_dc["files"] and "guarded ssh qsub shape (never executed offline)",
        },
        "bounded_offline_boundaries": {
            "mocked_external_boundaries_only": ["runner (PowerShell/qsub subprocess)",
                                                "poller (scheduler state)",
                                                "harvester (Abaqus ODB subprocess)"],
            "runner_is_mock": True, "poller_is_mock": True, "harvester_is_mock": True,
            "submission": {
                "pbs_job_id": submission["pbs_job_id"],
                "command": submission["command"],
                "command_display": submission["command_display"],
                "manifest_sha256": submission["manifest_sha256"],
                "external_boundary_mock": submission["external_boundary_mock"],
            },
            "poll": {"job_state": polled["job_state"], "Exit_status": polled.get("Exit_status"),
                     "external_boundary_mock": polled["external_boundary_mock"]},
            "harvest": {"verified_artifacts": harvested.get("verified_artifacts"),
                        "external_boundary_mock": harvested["external_boundary_mock"],
                        "label": harvested.get("terminal_state_reuse_label")},
            "boundary_call_log": boundary_log,
        },
        "authorization_label": {
            "identity": synth_auth,
            "classification": "SYNTHETIC_OFFLINE_TEST_IDENTITY_NOT_A_DECISION_A_GRANT",
            "manifest_submission_authorized": False,
            "manifest_datacheck_authorized": False,
            "manifest_solve_authorized": False,
            "pbs_consumed": 0,
        },
        "not_established": [
            "No Abaqus, PowerShell, qsub or guarded ssh process was started; the scheduler and "
            "ODB extraction boundaries are mocked.",
            "No hold acceptance is claimed: the harvest fixture is a recorded-state reuse label, "
            "not a numerical result of a new hold job.",
            "The forward *RESTART, READ route is NOT admissible under frozen CE8D5EDC (BLK-A6-01); "
            "only the hold-only phase was prepared.",
            "Manifest artifacts live in a scratchpad work directory; nothing was submitted and no "
            "production deployment is implied.",
        ],
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(trace, f, indent=1, sort_keys=True)
    return trace


if __name__ == "__main__":
    tr = main()
    print(json.dumps({
        "out": True,
        "state_transfer": tr["state_transfer"]["counts"],
        "determinism_verified": tr["state_transfer"]["determinism_verified"],
        "generated_vs_deck": tr["receiver_initialization"]["generated_records_vs_committed_deck"],
        "hold_only_matches_agent6": tr["hold_only_preparation"]["hold_only_deck"]["matches_agent6_preview"],
    }, indent=1))
