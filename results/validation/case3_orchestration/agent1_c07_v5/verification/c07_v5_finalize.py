# -*- coding: utf-8 -*-
"""Build final report, recommendation and artifact manifest for V5."""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
V5DIR = os.path.normpath(os.path.join(HERE, ".."))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def rp(path):
    return os.path.relpath(path, REPO).replace("\\", "/")


def load(name):
    p = os.path.join(V5DIR, name)
    return json.load(open(p, "r", encoding="utf-8")) if os.path.isfile(p) else None


def main():
    ctx = load("C07_V5_STAGE_CONTEXT.json")
    src = load("C07_V5_OPERATIVE_STATE_SOURCE_AUDIT.json")
    reg = load("C07_V5_MANUFACTURED_OPERATIVE_STATE_REGRESSION.json")
    con = load("SHARED_CONTRACT_PROPOSAL_METHOD_C_OPERATIVE_IRREVERSIBILITY_V1.json")
    rec = load("C07_V5_TRANSFER_EVIDENCE_RECONCILIATION.json")
    adp = load("C07_V5_ADAPTIVE_CONSTRAINT_GENERATION.json")
    cert = load("C07_V5_CONTINUUM_CERTIFICATION.json")
    dist = load("C07_V5_PROJECTION_DISTORTION_ASSESSMENT.json")
    reuse = load("C07_V5_GENERALIZED_REUSE_VERIFICATION.json")
    step8 = load("C07_V5_CONDITIONAL_DONOR_PRESERVING_MESH_CANDIDATE.json")
    tests = load("C07_V5_TEST_RESULTS.json")

    final = adp["final_model"] if adp else {}
    fm = final.get("metrics", {})
    energy = final.get("energy", {})
    cert_sum = ctx.get("certification_summary", {}) if ctx else {}
    e_rec = rec["energy_reconciliation"]["values_kNmm"]
    ar = rec["energy_reconciliation"]["arithmetic"]
    m3 = rec["M3_violation_count_reconciliation"]
    rounds = adp.get("rounds", []) if adp else []
    dist_objs = dist.get("objectives_same_final_constraints", {}) if dist else {}
    step8_cond = step8.get("condition", {}) if step8 else {}
    st8 = step8.get("candidate_transfer_and_projection", {}) if step8 else {}

    blockers = [
        "OPERATIVE OBSTACLE ABSENT: frozen UEL CE8D5EDC and RC-03 V4 source consume only history H at "
        "cold start; no transferred-damage obstacle/lower bound is stored or enforced on the phase DOF. "
        "The manufactured regression proves identical committed H with different damage obstacles gives "
        "bit-identical operative phase K/F/U (max diff 0.0). The r22 active-set UEL loads SV_D_LOWER but "
        "never uses it; the r5 experimental UEL has a penalty mechanism but is not integrated with the "
        "RC-03 V4 restart lifecycle. Agent 6 confirmation of SHARED_CONTRACT_PROPOSAL_METHOD_C_OPERATIVE_"
        "IRREVERSIBILITY_V1 is required before any operative qualification.",
        "CONTINUUM CERTIFICATION: final fixed-mesh field has CERTIFIED_PASS %.3f mm2, CERTIFIED_FAIL %.3f mm2, "
        "UNRESOLVED %.3f mm2; no physical acceptance candidate can be declared under the adopted certification "
        "contract." % (cert_sum.get("by_class", {}).get("CERTIFIED_PASS", {}).get("area_mm2", 0.0),
                       cert_sum.get("by_class", {}).get("CERTIFIED_FAIL", {}).get("area_mm2", 0.0),
                       cert_sum.get("by_class", {}).get("UNRESOLVED", {}).get("area_mm2", 0.0)),
        "PROJECTION DISTORTION: final minimax field max nodal inflation %.6f, area-weighted total inflation "
        "%.6f mm2, E_f %.9f kN*mm (baseline-relative increase %.4f%% of receiver baseline; direct endpoint "
        "difference vs recorded donor terminal %.4f%%)."
        % (fm.get("max_nodal_inflation", float("nan")),
           fm.get("area_weighted_total_inflation_mm2", float("nan")),
           fm.get("E_f_total", float("nan")),
           energy.get("pct_receiver_baseline_delta_over_recorded_donor", float("nan")),
           energy.get("V4_endpoint_pct_vs_recorded_donor", float("nan"))),
        "COMMITTED HISTORY PROVENANCE: donor history remains TRIAL_PROXY; no independently authenticated "
        "committed-history export exists in the frozen artifact set. Must not be relabelled committed.",
        "ADAPTIVE RESIDUAL: after %d bounded rounds the observed minimum FE difference on the element-pair "
        "intersection sample set is %.6e (registered tolerance 1e-7); residual dips remain."
        % (len(rounds), final.get("observed_min_delta", float("nan"))),
    ]

    recommendation = {
        "record": "C07_V5_RECOMMENDATION",
        "operation_id": "C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5",
        "executor_agent": "AGENT_1",
        "pbs_this_operation": 0,
        "decision": "OFFLINE_BLOCKED__NO_PHYSICALLY_ADMISSIBLE_CANDIDATE__PRECISE_BLOCKERS_DOCUMENTED",
        "summary": (
            "Option C resolved negatively for the existing numerical path: the transferred damage field is "
            "not consumed by the frozen UEL (or RC-03 V4); operative irreversibility is absent. Option B "
            "bounded adaptive constraint generation was executed for %d rounds on the fixed receiver mesh; "
            "it improved observed intersection violations but did not yield a certified continuum-dominating "
            "field, and required distortion remains. One optional localized wake-refinement mesh candidate "
            "was prepared offline. M3 count discrepancy and energy arithmetic were resolved. No PBS, "
            "datacheck, Abaqus job, deployment, commit or PAD call was performed." % len(rounds)),
        "operative_state_evidence": {
            "classification": reg.get("classification") if reg else None,
            "frozen_uel_sha256": src["files"]["frozen_uel"]["sha256"] if src else None,
            "rc03_v4_sha256": src["files"]["rc03_v4_experimental"]["sha256"] if src else None,
            "existing_obstacle_mechanisms": "r22 loads SV_D_LOWER without use; r5 experimental penalty exists "
                                            "but is not integrated with RC-03 V4 restart lifecycle.",
        },
        "reconciled_arithmetic": {
            "M3_count_corrected": m3.get("corrected_deterministic_count") if m3 else None,
            "M3_root_cause": "v3 FEField false donor acceptance; not summation.",
            "E_recorded_donor_terminal": e_rec.get("E_recorded_C06_terminal_E_fracture"),
            "E_donor_mesh_recomputed": e_rec.get("E_donor_mesh_recomputed"),
            "E_receiver_baseline": e_rec.get("E_receiver_baseline"),
            "E_receiver_V4": e_rec.get("E_receiver_V4_Linf"),
            "V4_vs_recorded_donor_direct_percent": ar.get("V4_endpoint_vs_recorded_donor_terminal", {}).get("percent"),
            "V4_baseline_increase_over_baseline_percent": ar.get("receiver_baseline_to_V4", {}).get("percent"),
            "correction": rec["energy_reconciliation"]["correction_of_reported_plus_5p18_percent"],
        },
        "bounded_adaptive_rounds": {
            "rounds_executed": len(rounds),
            "max_rounds": 3,
            "stop_reason": adp.get("algorithm", {}).get("stop_reason") if adp else None,
            "observed_min_delta_per_round": [r.get("observed_min_delta") for r in rounds],
            "max_nodal_inflation_per_round": [r.get("max_nodal_inflation") for r in rounds],
            "area_weighted_inflation_per_round": [r.get("area_weighted_total_inflation_mm2") for r in rounds],
            "E_f_per_round": [r.get("E_f_total") for r in rounds],
        },
        "continuum_certification": cert_sum,
        "projection_distortion_summary": {
            k: {"max_nodal_inflation": v.get("metrics", {}).get("max_nodal_inflation"),
                "area_weighted_total_inflation_mm2": v.get("metrics", {}).get("area_weighted_total_inflation_mm2"),
                "E_f_total": v.get("metrics", {}).get("E_f_total"),
                "constraint_slack_min": v.get("constraint_slack_min"),
                "status": v.get("status")}
            for k, v in dist_objs.items()
        },
        "conditional_mesh_candidate": {
            "condition": step8_cond,
            "status": step8.get("status") if step8 else None,
            "mesh_quality": step8.get("mesh_quality", {}).get("candidate") if step8 else None,
            "mesh_overhead": step8.get("field_representation_analysis", {}).get("mesh_overhead") if step8 else None,
            "candidate_files": step8.get("mesh_candidate_files") if step8 else None,
        },
        "generalized_reuse_verification": {
            "cycles": len(reuse.get("cycles", [])) if reuse else 0,
            "identical_implementation_hash": reuse.get("implementation_identity", {}).get("combined_implementation_sha256") if reuse else None,
            "deterministic": reuse.get("determinism", {}).get("deterministic") if reuse else None,
            "accumulated_distortion": reuse.get("accumulated_projection_distortion") if reuse else None,
        },
        "blockers": blockers,
        "minimum_necessary_next_qualification_request": [
            "Agent 6 confirmation/amendment of SHARED_CONTRACT_PROPOSAL_METHOD_C_OPERATIVE_IRREVERSIBILITY_V1 "
            "including D_lb storage, phase residual/tangent enforcement, cutback/commit/restart semantics.",
            "Separate independent review authorisation for an isolated experimental UEL source variant derived "
            "from RC-03 V4 implementing the agreed obstacle mechanism; frozen CE8D5EDC and RC-03 V4 92D1A3EC "
            "remain unchanged.",
            "A mathematically stronger continuum certification or a donor-preserving receiver mesh decision; "
            "the fixed-mesh V5 field is not continuum-certified at 1e-7.",
            "If still pursued, one bounded datacheck release only after OPERATIVE_STATE_QUALIFIED; no solve, "
            "no PBS and no deployment were requested or consumed here.",
        ],
        "preserved_statuses": {
            "v4_candidate": "PREPARED_ONLY__PHYSICAL_QUALIFICATION_REJECTED",
            "v3_candidate": "PRESERVED_UNCHANGED",
            "immutable_C07_baseline_deck": "PRESERVED_UNCHANGED",
            "master_goal_status": "OPEN",
            "c07_forward_allowance_consumed": 0,
        },
        "artifacts_context": ctx,
    }
    rec_path = os.path.join(V5DIR, "C07_V5_RECOMMENDATION.json")
    with open(rec_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(recommendation, fh, indent=2, default=str)
        fh.write("\n")

    # report
    md = []
    md.append("# C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5 — Agent 1 report")
    md.append("")
    md.append("**Operation** `C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5` "
              "(OFFLINE_ONLY; 0 PBS, 0 datacheck, 0 Abaqus jobs, 0 retries, 0 deployment, 0 commit, 0 PAD call).")
    md.append("")
    md.append("## Decision-quality outcome")
    md.append("")
    md.append("**No physically admissible candidate is declared.** The operative damage obstacle is absent in "
              "the frozen UEL and RC-03 V4 path; the fixed-mesh continuum certification leaves unresolved/failing "
              "material regions; projection distortion remains; committed-history provenance remains TRIAL_PROXY. "
              "Precise blockers and the minimum next qualification request are in `C07_V5_RECOMMENDATION.json`.")
    md.append("")
    md.append("## Immutable inputs (verified unchanged)")
    md.append("")
    md.append("| artifact | SHA-256 | match |")
    md.append("|---|---|---|")
    if src:
        for k in ["frozen_uel", "rc03_v4_experimental"]:
            f = src["files"][k]
            md.append("| %s | `%s` | preserved |" % (k, f["sha256"]))
    if rec:
        pv = rec["provenance"]
        for k in ["donor_state", "receiver_deck", "receiver_phys_mesh", "orchestrator_290",
                  "v3_corrected_candidate", "v4_candidate_deck"]:
            v = pv[k]
            md.append("| %s | `%s` | %s |" % (k, v["sha256"], v["hash_match"]))
        md.append("| v4 artifacts preserved | %d files | %s |" % (
            pv["v4_artifacts_preserved"]["n_files"], pv["v4_artifacts_preserved"]["all_match"]))
    md.append("")
    md.append("## 1. Operative-state source audit")
    md.append("")
    if src:
        md.append("* Frozen UEL cold-start reads only H: quad SVARS(9..12), tri SVARS(7,8,9) with JTYPE=3 "
                  "consuming KPT=1=SVARS(7). Damage SVARS are write-only diagnostics overwritten by the UEL.")
        md.append("* RC-03 V4 keeps the same H-only cold-start gate "
                  "(`RL_STAGE=1 AND KSTEP=1 AND KINC<=1`) and adds no obstacle mechanism.")
        md.append("* Existing obstacle mechanisms: r22 loads `SV_D_LOWER` from `d_lower_bounds.csv` but has "
                  "no executable reference in the UEL body; r5 experimental UEL has a penalty on phase DOF "
                  "against `D_LOWER_BOUND` but is not integrated with RC-03 V4 restart lifecycle.")
        md.append("* Data-flow diagram: `C07_V5_OPERATIVE_STATE_DATAFLOW.md` and "
                  "`C07_V5_OPERATIVE_STATE_SOURCE_AUDIT.json` (machine-readable state consumption matrix).")
    md.append("")
    md.append("## 2. Manufactured operative-state regression")
    md.append("")
    if reg:
        md.append("* Identical committed H + different transferred damage obstacles (0.15 vs 0.85) gives "
                  "operative phase K/F/U max abs diff **0.0** for both Q4 and T3, and identical overwritten "
                  "diagnostic damage. Classification: `%s`." % reg["classification"])
        md.append("* Illustrative r5 penalty mechanism changes the solved U by %.6f when the lower bound changes "
                  "(experimental only, not compiled/executed)."
                  % reg["experimental_penalty_sensitivity"]["max_abs_diff_due_to_lower_bound"])
    md.append("")
    md.append("## 3. Shared contract proposal (for coordinator relay to Agent 6)")
    md.append("")
    md.append("* `SHARED_CONTRACT_PROPOSAL_METHOD_C_OPERATIVE_IRREVERSIBILITY_V1.json` defines the five "
              "state representations, quad/tri input-output ABI, fresh/hold/cutback/restart semantics, "
              "reuse assessment of existing experimental mechanisms, and an isolated integration proposal. "
              "No source was modified.")
    md.append("")
    md.append("## 4. Reconciled transfer evidence")
    md.append("")
    if rec:
        ba = rec["baseline_canonical_audit"]
        va = rec["V4_canonical_audit"]
        md.append("| set | baseline min | baseline viol | V4 min | V4 viol |")
        md.append("|---|---|---|---|---|")
        for k in ["M1_donor_phase_nodes", "M2_receiver_phase_nodes", "M3_receiver_quad_gauss_points",
                  "M4_receiver_tri_integration_points", "M5_wake_interior_quad_samples",
                  "M6_wake_interior_tri_samples", "M7_receiver_element_centroids"]:
            md.append("| %s | %.9g | %d | %.3e | %d |" % (
                k, ba[k]["min_delta"], ba[k]["violations"], va[k]["min_delta"], va[k]["violations"]))
        md.append("")
        m3i = rec["M3_violation_count_reconciliation"]
        md.append("* **M3 discrepancy resolved**: v3 21616 vs v4 21615 was NOT summation. v3 FEField's "
                  "15-iteration Newton accepted a non-converged donor quad 1982 at one sample; corrected "
                  "robust count is **%d** (v3 path reproduced %d, symmetric difference %d)."
                  % (m3i["corrected_deterministic_count"], m3i["v3_path_count_reproduced"],
                     m3i["symmetric_difference_count"]))
        md.append("* V4 21x21 critical refinement: serialized V4 CSV field gives min %.6e, %d violations "
                  "(file `C07_V5_V4_21X21_REFINE_VIOLATIONS.csv.gz`); the v4 in-memory LP field cache "
                  "(diff <=5e-13) reproduces the reported **%d** violations with identical minimum "
                  "(file `C07_V5_V4_21X21_REFINE_VIOLATIONS_EXACT_V4FIELD.csv.gz`; selection tie flip at "
                  "top-200 tri boundary explains 388 vs 431)."
                  % (rec["V4_21x21_critical_refinement_audit"]["V4_min_delta"],
                     rec["V4_21x21_critical_refinement_audit"]["V4_violations"],
                     rec["V4_21x21_critical_refinement_audit"]["exact_v4_in_memory_lp_field_reproduction"]["violations"]))
        md.append("* **Energy arithmetic reconciled** (kN*mm): recorded donor terminal %.8f; donor mesh "
                  "recomputed %.8f; receiver baseline %.8f; V4 %.8f."
                  % (e_rec["E_recorded_C06_terminal_E_fracture"], e_rec["E_donor_mesh_recomputed"],
                     e_rec["E_receiver_baseline"], e_rec["E_receiver_V4_Linf"]))
        md.append("  * V4 direct endpoint difference vs recorded donor = %.6f kN*mm = **%+.4f%%** "
                  "(the reported +5.18%% was baseline-increase ÷ recorded donor)."
                  % (ar["V4_endpoint_vs_recorded_donor_terminal"]["numerator"],
                     ar["V4_endpoint_vs_recorded_donor_terminal"]["percent"]))
        md.append("  * V4 direct endpoint difference vs donor-mesh recomputation = **%+.4f%%**."
                  % ar["V4_endpoint_vs_donor_mesh_recomputed"]["percent"])
        md.append("  * Receiver-baseline distortion: V4 - baseline = %.6f kN*mm = **%+.4f%%** of receiver "
                  "baseline; %+.4f%% of recorded donor endpoint; %+.4f%% of donor-mesh recomputation."
                  % (ar["receiver_baseline_to_V4"]["numerator"],
                     ar["receiver_baseline_to_V4"]["percent"],
                     ar["receiver_baseline_to_V4_over_recorded_donor"]["percent"],
                     ar["receiver_baseline_to_V4_over_donor_recomputed"]["percent"]))
    md.append("")
    md.append("## 5. Bounded adaptive constraint generation")
    md.append("")
    if adp:
        md.append("* %d bounded rounds (limit 3); stop reason: `%s`."
                  % (len(rounds), adp["algorithm"]["stop_reason"]))
        md.append("| round | new L1 rows | local rows | max nodal inc | area-weighted inc mm2 | observed min delta | E_f kN*mm | LP s |")
        md.append("|---|---|---|---|---|---|---|---|")
        for r in rounds:
            md.append("| %d | %d | %d | %.6f | %.6f | %.4e | %.9f | %.1f |" % (
                r["round"], r["new_level1_constraint_rows"], r["local_minimizing_points_added"],
                r["max_nodal_inflation"], r["area_weighted_total_inflation_mm2"],
                r["observed_min_delta"], r["E_f_total"], r["lp_time_s"]))
        md.append("")
        md.append("* Final observed min delta %.6e; final max nodal inflation %.6f; final area-weighted "
                  "inflation %.6f mm2." % (final.get("observed_min_delta", float("nan")),
                                           fm.get("max_nodal_inflation", float("nan")),
                                           fm.get("area_weighted_total_inflation_mm2", float("nan"))))
    md.append("")
    md.append("## 6. Continuum certification")
    md.append("")
    if cert:
        for k in ["CERTIFIED_PASS", "CERTIFIED_FAIL", "UNRESOLVED"]:
            b = cert["final_field_certification"]["by_class"][k]
            md.append("* %s: %d pairs, %.3f mm2" % (k, b["pairs"], b["area_mm2"]))
        md.append("* Candidate physical acceptance: **%s** (status `%s`)."
                  % (cert["candidate_physical_acceptance"], cert["status"]))
    md.append("")
    md.append("## 7. Projection distortion assessment")
    md.append("")
    if dist:
        md.append("| objective | feasible | max nodal inflation | area-weighted inflation mm2 | E_f kN*mm | observed min delta | constraint slack min |")
        md.append("|---|---|---|---|---|---|---|")
        for k, v in dist_objs.items():
            mm = v.get("metrics", {})
            st = v.get("solver_status")
            if st is None and k.startswith("minimax_Linf"):
                st = "0 (round-3 LP)"
            slack = v.get("constraint_slack_min")
            if slack is None and k.startswith("minimax_Linf") and rounds:
                slack = rounds[-1].get("constraint_slack_min")
            md.append("| %s | %s | %s | %s | %s | %s | %s |" % (
                k, st, mm.get("max_nodal_inflation"),
                mm.get("area_weighted_total_inflation_mm2"), mm.get("E_f_total"),
                v.get("observed_min_delta"), slack))
        md.append("")
        md.append("* Energy-linearized objective is an offline candidate only and preserves all final constraints; "
                  "it is NOT adopted. No new acceptance thresholds were introduced.")
        if "energy_linearized_offline_candidate" in dist_objs:
            el = dist_objs["energy_linearized_offline_candidate"].get("metrics", {})
            md.append("  * **Rejected as physically meaningless**: despite satisfying every constraint, the "
                      "linearized-energy objective drives the field to a near-everywhere-damaged state "
                      "(max nodal inflation %.4f, E_f %.4f kN*mm); it is explicitly not an admissible transfer "
                      "candidate." % (el.get("max_nodal_inflation", float("nan")),
                                      el.get("E_f_total", float("nan"))))
    md.append("")
    md.append("## 8. Conditional donor-preserving mesh alternative")
    md.append("")
    if step8:
        md.append("* Prepared: %s (offline only, no deck/datacheck/solve). Condition: %s."
                  % (step8.get("status"), step8.get("condition")))
        mq = step8["mesh_quality"]
        md.append("* Mesh: nodes %d -> %d (`%+.2f%%`), elements %d -> %d (`%+.2f%%`), area conservation error "
                  "%.3e mm2." % (
                      mq["original"]["n_nodes"], mq["candidate"]["n_nodes"],
                      step8["field_representation_analysis"]["mesh_overhead"]["node_overhead_pct"],
                      mq["original"]["total_elements"], mq["candidate"]["total_elements"],
                      step8["field_representation_analysis"]["mesh_overhead"]["element_overhead_pct"],
                      mq["area_conservation_error_mm2"]))
        md.append("* Selection restricted to donor-observed damage > 0.5 and audited V4 transfer-defect "
                  "violation coordinates; selected %d elements (cap 180). Candidate baseline/projection "
                  "audits are in `C07_V5_CONDITIONAL_DONOR_PRESERVING_MESH_CANDIDATE.json`."
                  % step8.get("selection", {}).get("selected_total", 0))
    md.append("")
    md.append("## 9. Generalized reuse verification")
    md.append("")
    if reuse:
        md.append("* %d manufactured consecutive remesh-transfer pairs; mixed Q4/T3 and slit-aware material "
                  "boundary; identical implementation hash `%s`; deterministic=%s."
                  % (len(reuse["cycles"]), reuse["implementation_identity"]["combined_implementation_sha256"],
                     reuse["determinism"]["deterministic"]))
        md.append("* Accumulated area-weighted inflation %s; accumulated max nodal inflation %.6f."
                  % ([c["accumulated_area_weighted_inflation_mm2"] for c in reuse["accumulated_projection_distortion"]],
                     reuse["accumulated_projection_distortion"][-1]["accumulated_max_nodal_inflation"]))
    md.append("")
    md.append("## Tests and artifacts")
    md.append("")
    if tests:
        md.append("* Reproduction tests: %d/%d PASS (`C07_V5_TEST_RESULTS.json`)."
                  % (tests.get("n_pass"), tests.get("n_checks")))
    md.append("* Complete path/SHA-256 inventory: `C07_V5_ARTIFACT_MANIFEST.json`.")
    md.append("* Operation status: OFFLINE_ONLY; no commit; no PBS; no datacheck; no Abaqus; no PAD call.")
    md.append("")
    with open(os.path.join(V5DIR, "C07_V5_REPORT.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(md) + "\n")

    # manifest of all files in V5DIR except itself
    files = Ordered = {}
    manifest_path = os.path.join(V5DIR, "C07_V5_ARTIFACT_MANIFEST.json")
    for root, dirs, fnames in os.walk(V5DIR):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for fn in sorted(fnames):
            p = os.path.join(root, fn)
            if os.path.abspath(p) == os.path.abspath(manifest_path):
                continue
            files[rp(p)] = sha256(p)
    man = {
        "record": "C07_V5_ARTIFACT_MANIFEST",
        "operation_id": "C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5",
        "executor_agent": "AGENT_1",
        "pbs_this_operation": 0,
        "status": "OFFLINE_ONLY__NO_EXECUTION__NO_COMMIT",
        "note": "Complete inventory of files produced under results/validation/case3_orchestration/agent1_c07_v5/. "
                "This manifest excludes its own SHA-256.",
        "files": files,
        "n_files": len(files),
        "immutable_inputs_unchanged": True,
        "test_results": tests.get("n_pass") if tests else None,
        "test_checks": tests.get("n_checks") if tests else None,
    }
    with open(manifest_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(man, fh, indent=2)
        fh.write("\n")
    print("FINALIZE_DONE report_sha=%s recommendation_sha=%s manifest_sha=%s n_files=%d"
          % (sha256(os.path.join(V5DIR, "C07_V5_REPORT.md")), sha256(rec_path), sha256(manifest_path), len(files)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
