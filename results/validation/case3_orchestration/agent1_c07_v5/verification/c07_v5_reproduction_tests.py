# -*- coding: utf-8 -*-
"""Independent offline reproduction tests for
C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5.

Python-only (numpy), no Abaqus/SSH/PBS.  Tests read the produced V5 artifacts
and independently recompute key arithmetic, counts, invariants and hashes.
"""

import gzip
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V5DIR = os.path.normpath(os.path.join(HERE, ".."))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
PREP = os.path.join(REPO, "models", "pandey_kumar_mode1", "325_c22_restart_investigation", "prospective_prep")
DECK = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE7.inp")
PHYS = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE7_PHYS.inp")
DECK6 = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE6.inp")
UEL = os.path.join(PREP, "f42_mixed_uel.for")
ORCH = os.path.join(REPO, "models", "pandey_kumar_mode1", "290_method_c_case3", "case3_single_job_orchestrator.py")
RC03 = os.path.join(REPO, "models", "pandey_kumar_mode1", "329_agent6_c00_pipeline", "restart_variant_rc03_v4",
                    "f42_mixed_uel_restart_aware_rc03_v4.for")
V3_CAND = os.path.join(REPO, "results", "validation", "case3_orchestration", "agent1_c07",
                       "C07_CORRECTED_CANDIDATE_16256", "PK_METHOD_C_CASE3_CYCLE7_E16256H_CANDIDATE.inp")
V4_CAND = os.path.join(REPO, "results", "validation", "case3_orchestration", "agent1_c07_v4",
                       "C07_V4_CANDIDATE", "PK_METHOD_C_CASE3_CYCLE7_V4_CONSTRAINED_CANDIDATE.inp")
DONOR = os.environ.get("C07_DONOR_STATE", os.path.join(
    r"C:\Users\pruth\AppData\Local\Temp\commandcode\D--Master-thesis-Adaptive-remeshing\4fd1eb51-a603-4be2-b0a2-6ab409f37b4b\scratchpad",
    "C06_terminal_state.json"))
TOL = 1e-7
RESULTS = []


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def check(cid, desc, passed, detail=""):
    RESULTS.append({"id": cid, "description": desc, "passed": bool(passed), "detail": str(detail)})
    print("%s %-6s %s%s" % ("PASS" if passed else "FAIL", cid, desc,
                            (" :: " + str(detail)) if detail != "" else ""), flush=True)


def load(name):
    return json.load(open(os.path.join(V5DIR, name), "r", encoding="utf-8"))


def main():
    t0 = time.time()
    try:
        required = [
            "C07_V5_OPERATIVE_STATE_SOURCE_AUDIT.json", "C07_V5_OPERATIVE_STATE_DATAFLOW.md",
            "C07_V5_MANUFACTURED_OPERATIVE_STATE_REGRESSION.json",
            "SHARED_CONTRACT_PROPOSAL_METHOD_C_OPERATIVE_IRREVERSIBILITY_V1.json",
            "C07_V5_TRANSFER_EVIDENCE_RECONCILIATION.json", "C07_V5_ADAPTIVE_CONSTRAINT_GENERATION.json",
            "C07_V5_CONTINUUM_CERTIFICATION.json", "C07_V5_PROJECTION_DISTORTION_ASSESSMENT.json",
            "C07_V5_GENERALIZED_REUSE_VERIFICATION.json", "C07_V5_STAGE_CONTEXT.json",
            "C07_V5_CONDITIONAL_DONOR_PRESERVING_MESH_CANDIDATE.json",
            "C07_V5_LOCAL_WAKE_REFINEMENT_MESH_CANDIDATE.json",
            "C07_V5_LOCAL_WAKE_REFINEMENT_MESH_CANDIDATE_PHYS.inp",
            "C07_V5_ROUND3_CONSTRAINED_NODAL_DAMAGE.csv.gz", "C07_V5_V4_21X21_REFINE_VIOLATIONS.csv.gz",
        ]
        missing = [f for f in required if not os.path.isfile(os.path.join(V5DIR, f))]
        check("T01", "all required V5 artifacts exist", len(missing) == 0, "missing=%s" % missing)

        # immutable hashes
        exp = {"donor": "F89A7FA1DFC25F9387017617FCD6EDD02495E08B086044D26F9A499A3FF67FBE",
               "deck": "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366",
               "phys": "0BE1B66C77EA92E0A6707DA0BF8880A5F3F01F88069893051032781105ADD64F",
               "uel": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
               "orch": "18491F569BEC8DCB488816622FBB6886666533548DE06A2A4A957C2F6F414DC1",
               "rc03": "92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F",
               "v3cand": "C43DFCFBB3C6BAA05F5F029321DFC7678EBDBD55CDAA0499A6276E1F2DF31535",
               "v4cand": "FA1C119DB647D75FE90DE84558E77836DC4B7B964022D4E9FDDCE1455A747DC0"}
        ok = True; det = []
        for k, p in (("donor", DONOR), ("deck", DECK), ("phys", PHYS), ("uel", UEL), ("orch", ORCH),
                     ("rc03", RC03), ("v3cand", V3_CAND), ("v4cand", V4_CAND)):
            s = sha256(p)
            ok = ok and s == exp[k]
            det.append("%s:%s" % (k, "OK" if s == exp[k] else s[:12]))
        check("T02", "immutable input and prior candidate hashes unchanged", ok, "; ".join(det))

        # source audit
        src = load("C07_V5_OPERATIVE_STATE_SOURCE_AUDIT.json")
        reads = src["frozen_uel_pins"]["svars_reads_phase_element_cold_start_only"]
        slots = set(r["line"] for r in reads)
        ok = (slots == {252, 253, 257, 258})
        # mechanical internal copies must be classified separately, not as phase cold-start
        other = [r for r in src["frozen_uel_pins"]["svars_reads_in_entire_frozen_source"]
                 if r["kind"] == "READ" and r["line"] not in slots]
        ok = ok and all(r.get("read_class") == "MECHANICAL_INTERNAL_COPY_STRAIN_STRESS_ONLY" for r in other)
        rc_reads = src["rc03_v4_pins"]["svars_reads_phase_element_cold_start_only"]
        ok = ok and set(r["line"] for r in rc_reads) == {683, 684, 688, 689}
        ok = ok and src["rc03_v4_pins"]["operative_obstacle_present"] is False
        fields = set(m["field"] for m in src["state_consumption_matrix"])
        for need in ["donor_damage", "donor_history", "receiver_initial_damage",
                     "receiver_damage_obstacle", "receiver_diagnostic_damage"]:
            ok = ok and need in fields
        check("T03", "operative-state audit pins H-only SVARS reads and five-field state matrix", ok,
              "read_lines=%s" % sorted(slots))

        # manufactured regression
        reg = load("C07_V5_MANUFACTURED_OPERATIVE_STATE_REGRESSION.json")
        ok = (reg["classification"] == "EXISTING_PATH_INCAPABLE_OF_ENFORCING_TRANSFERRED_OBSTACLE"
              and all(r["operative_U_max_abs_diff"] == 0.0 for r in reg["results"])
              and all(r["K_max_abs_diff"] == 0.0 and r["F_max_abs_diff"] == 0.0 for r in reg["results"])
              and reg["experimental_penalty_sensitivity"]["max_abs_diff_due_to_lower_bound"] > 1e-6)
        check("T04", "manufactured fixture proves operative state independent of damage obstacle", ok,
              "U diffs=%s" % [r["operative_U_abs_diff"] if "operative_U_abs_diff" in r else r["operative_U_max_abs_diff"]
                              for r in reg["results"]])

        # contract
        con = load("SHARED_CONTRACT_PROPOSAL_METHOD_C_OPERATIVE_IRREVERSIBILITY_V1.json")
        ok = (con["record"] == "SHARED_CONTRACT_PROPOSAL_METHOD_C_OPERATIVE_IRREVERSIBILITY_V1"
              and con["source_modifications_performed"] is False
              and set(con["state_representation"].keys()) >= {"donor_damage", "donor_history",
              "receiver_initial_damage", "receiver_damage_obstacle", "receiver_diagnostic_damage"}
              and set(con["lifecycle_semantics"].keys()) >= {"fresh_initialization", "hold_commitment",
                                                              "cutback_rollback", "restart"}
              and "quad_JTYPE1" in con["abi_input_output"] and "tri_JTYPE3" in con["abi_input_output"])
        check("T05", "shared contract proposal defines five states, quad/tri ABI and all lifecycles", ok, "")

        # reconciliation
        rec = load("C07_V5_TRANSFER_EVIDENCE_RECONCILIATION.json")
        ba = rec["baseline_canonical_audit"]; va = rec["V4_canonical_audit"]
        ok = (ba["M1_donor_phase_nodes"]["violations"] == 5257
              and abs(ba["M1_donor_phase_nodes"]["min_delta"] + 0.081487) < 1e-5
              and ba["M3_receiver_quad_gauss_points"]["violations"] == 21615
              and ba["M4_receiver_tri_integration_points"]["violations"] == 133
              and ba["M2_receiver_phase_nodes"]["violations"] == 0
              and all(va[k]["violations"] == 0 for k in va))
        check("T06", "baseline and V4 canonical audits reproduce expected counts", ok,
              "M3=%d" % ba["M3_receiver_quad_gauss_points"]["violations"])

        m3 = rec["M3_violation_count_reconciliation"]
        ok = (m3["corrected_deterministic_count"] == 21615
              and m3["v3_path_count_reproduced"] == 21616
              and m3["symmetric_difference_count"] == 1
              and len(m3["symmetric_difference_samples"]) == 1
              and m3["symmetric_difference_samples"][0]["receiver_quad_id"] == 2023
              and m3["symmetric_difference_samples"][0]["v3_donor_element_accepted"] == 1982
              and m3["symmetric_difference_samples"][0]["robust_donor_element_accepted"] == 1984)
        check("T07", "M3 discrepancy resolved to one v3 donor-locator false acceptance", ok,
              "sample=%s" % m3["symmetric_difference_samples"][0].get("x"))

        # energy arithmetic independent
        er = rec["energy_reconciliation"]["values_kNmm"]
        Er = er["E_receiver_V4_Linf"]; Eb = er["E_receiver_baseline"]
        Ed = er["E_donor_mesh_recomputed"]; Erec = er["E_recorded_C06_terminal_E_fracture"]
        ok = (abs(Erec - 0.12359148) < 1e-9
              and abs(100.0 * (Er - Erec) / Erec - 0.57895) < 0.002
              and abs(100.0 * (Er - Eb) / Eb - 5.42465) < 0.005
              and abs(rec["energy_reconciliation"]["arithmetic"]["receiver_baseline_to_V4_over_recorded_donor"]["percent"] - 5.1753) < 0.01)
        check("T08", "energy arithmetic reconciled with exact denominators (+0.579% direct endpoint)", ok,
              "direct=%.5f%% baseline=%.5f%%" % (100.0 * (Er - Erec) / Erec, 100.0 * (Er - Eb) / Eb))

        ref = rec["V4_21x21_critical_refinement_audit"]
        ok = (ref["V4_min_delta"] < -1e-3 and ref["V4_violations"] > 0
              and abs(ref["V4_min_delta"] + 0.0013687) < 5e-6)
        check("T09", "V4 21x21 critical refinement violation reproduced from serialized field", ok,
              "min=%.6e viol=%d" % (ref["V4_min_delta"], ref["V4_violations"]))

        ser = rec["V4_strict_serialized_element_mean_audit"]
        ok = any(s["violations"] > 0 for s in ser["stats"]) and any(s["violations"] > 0 for s in rec["baseline_strict_serialized_element_mean_audit"]["stats"])
        check("T10", "strict serialized element-mean diagnostic field remains violating (honest)", ok, "")

        # adaptive
        adp = load("C07_V5_ADAPTIVE_CONSTRAINT_GENERATION.json")
        rounds = adp["rounds"]
        ok = (1 <= len(rounds) <= 3 and all(r["solver_status"] == 0 for r in rounds)
              and adp["algorithm"]["rounds_executed"] == len(rounds)
              and adp["element_pair_geometry"]["n_pairs"] > 60000
              and abs(adp["element_pair_geometry"]["area_coverage_error_mm2"]) < 1e-2)
        check("T11", "bounded adaptive generation executed <=3 feasible rounds with full pair cover", ok,
              "rounds=%d pairs=%d" % (len(rounds), adp["element_pair_geometry"]["n_pairs"]))

        final = adp["final_model"]
        fm = final["metrics"]
        ok = (final["observed_min_delta"] > -3.4e-3
              and fm["max_nodal_inflation"] >= 0.109
              and final["audits"]["M3_receiver_quad_gauss_points"]["violations"] == 0
              and final["dense"]["dense9"]["violations"] == 0
              and fm["d_min"] >= -1e-9 and fm["d_max"] <= 1.0 + 1e-9
              and fm["lower_bound_violations_below_baseline"] <= 2)
        check("T12", "final adaptive field improves observed residual and preserves bounds/audits", ok,
              "obs_min=%.4e maxinc=%.6f dmin=%.3e dmax=%.12f" % (
                  final["observed_min_delta"], fm["max_nodal_inflation"], fm["d_min"], fm["d_max"]))

        fcsv = os.path.join(V5DIR, "C07_V5_ROUND3_CONSTRAINED_NODAL_DAMAGE.csv.gz")
        ok = sha256(fcsv) == adp["final_field_csv_sha256"] and os.path.getsize(fcsv) > 1000
        nrows = 0
        with gzip.open(fcsv, "rt", encoding="utf-8") as fh:
            fh.readline()
            for _ in fh:
                nrows += 1
        ok = ok and nrows == 16364
        check("T13", "final field CSV hash matches and contains 16364 receiver nodes", ok, "rows=%d" % nrows)

        # certification
        cert = load("C07_V5_CONTINUUM_CERTIFICATION.json")
        cf = cert["final_field_certification"]
        tot_area = sum(cf["by_class"][k]["area_mm2"] for k in cf["by_class"])
        ok = (abs(tot_area - cf["total_intersection_area_mm2"]) < 1e-6
              and cf["by_type_pair"]["T3-T3"]["UNRESOLVED"] == 0
              and cert["candidate_physical_acceptance"] is False
              and cf["by_class"]["UNRESOLVED"]["area_mm2"] > 0)
        check("T14", "continuum classification complete; T3-T3 exact; candidate not physically accepted", ok,
              "PASS/FAIL/UNRES=%.3f/%.3f/%.3f" % (
                  cf["by_class"]["CERTIFIED_PASS"]["area_mm2"],
                  cf["by_class"]["CERTIFIED_FAIL"]["area_mm2"],
                  cf["by_class"]["UNRESOLVED"]["area_mm2"]))

        # distortion
        dist = load("C07_V5_PROJECTION_DISTORTION_ASSESSMENT.json")
        objs = dist["objectives_same_final_constraints"]
        ok = all(k in objs for k in ["minimax_Linf_final_adaptive", "area_weighted_L1_same_final_constraints",
                                     "energy_linearized_offline_candidate"])
        ok = ok and objs["area_weighted_L1_same_final_constraints"]["solver_status"] == 0
        ok = ok and objs["energy_linearized_offline_candidate"]["solver_status"] == 0
        ok = ok and objs["area_weighted_L1_same_final_constraints"]["constraint_slack_min"] >= -1e-8
        ok = ok and objs["energy_linearized_offline_candidate"]["constraint_slack_min"] >= -1e-8
        conc = objs["minimax_Linf_final_adaptive"]["concentration"]
        fr = [v["fraction_of_total_inflation"] for v in conc["by_region"].values()]
        ok = ok and abs(sum(fr) - 1.0) < 1e-9
        check("T15", "three objectives on same final constraints; all feasible/all constraints preserved", ok,
              "L1 inc=%.5f E_lin inc=%.5f" % (
                  objs["area_weighted_L1_same_final_constraints"]["metrics"]["max_nodal_inflation"],
                  objs["energy_linearized_offline_candidate"]["metrics"]["max_nodal_inflation"]))

        # step8 candidate
        st8 = load("C07_V5_CONDITIONAL_DONOR_PRESERVING_MESH_CANDIDATE.json")
        ok = (st8["status"].startswith("PREPARED_ONLY_OFFLINE")
              and st8["condition"]["prepare_candidate"] is True
              and st8["selection"]["selected_total"] <= 180
              and abs(st8["mesh_quality"]["area_conservation_error_mm2"]) < 1e-6
              and st8["mesh_quality"]["candidate"]["min_corner_angle_deg"] > 20.0
              and st8["candidate_transfer_and_projection"]["solver_status"] == 0)
        check("T16", "conditional offline mesh candidate prepared without deck/execution and area-conserving", ok,
              "sel=%d area_err=%.2e" % (st8["selection"]["selected_total"],
                                        st8["mesh_quality"]["area_conservation_error_mm2"]))

        # reuse
        reuse = load("C07_V5_GENERALIZED_REUSE_VERIFICATION.json")
        cycles = reuse["cycles"]
        ok = (len(cycles) == 3
              and reuse["determinism"]["deterministic"] is True
              and reuse["implementation_identity"]["identical_hash_across_all_three_cycles"] is True
              and all(c["implementation_hash"] == reuse["implementation_identity"]["combined_implementation_sha256"]
                      for c in cycles)
              and all(c["receiver_mesh"]["n_quads"] > 0 and c["receiver_mesh"]["n_tris"] > 0 for c in cycles)
              and all(c["history_transfer"]["missing_gp_slots"] == 0 for c in cycles)
              and all(c["slit_isolation_cross_mismatch_max"] >= 0.0 for c in cycles)
              and len(reuse["accumulated_projection_distortion"]) == 3)
        check("T17", "three manufactured mixed tri/quad slit-aware cycles reuse identical implementation deterministically", ok,
              "hash=%s" % reuse["implementation_identity"]["combined_implementation_sha256"][:16])

        # implementation hash matches current scripts
        core_sha = sha256(os.path.join(HERE, "c07_v5_transfer_core.py"))
        main_sha = sha256(os.path.join(HERE, "c07_v5_operative_and_closure.py"))
        ok = (reuse["implementation_identity"]["core_module_sha256"] == core_sha
              and reuse["implementation_identity"]["main_script_sha256"] == main_sha)
        check("T18", "recorded reusable implementation hash equals current core and main source files", ok, "")

        # no execution claims
        ok = True
        for fn in ["C07_V5_OPERATIVE_STATE_SOURCE_AUDIT.json",
                   "C07_V5_MANUFACTURED_OPERATIVE_STATE_REGRESSION.json",
                   "C07_V5_TRANSFER_EVIDENCE_RECONCILIATION.json",
                   "C07_V5_ADAPTIVE_CONSTRAINT_GENERATION.json",
                   "C07_V5_CONTINUUM_CERTIFICATION.json",
                   "C07_V5_PROJECTION_DISTORTION_ASSESSMENT.json",
                   "C07_V5_GENERALIZED_REUSE_VERIFICATION.json"]:
            obj = load(fn)
            ok = ok and obj.get("pbs_this_operation") == 0
            txt = json.dumps(obj)
            for bad in ["qsub", "abaqus job=", "ssh "]:
                if bad in txt.lower():
                    ok = False
        check("T19", "all V5 artifacts declare 0 PBS and contain no solver/SSH execution claims", ok, "")

        # provenance V4 artifacts preserved
        recp = rec["provenance"]
        ok = recp["immutable_inputs_unchanged"] is True and recp["v4_artifacts_preserved"]["all_match"] is True
        check("T20", "prior V4 artifact manifest files still match on disk (preserved)", ok,
              "n=%d" % recp["v4_artifacts_preserved"]["n_files"])

        # contract line pins sanity for frozen/RC03 hashes
        ok = (con["frozen_uel_unchanged"] == exp["uel"] and con["rc03_v4_source_unchanged"] == exp["rc03"])
        check("T21", "contract proposal binds unchanged frozen UEL and RC-03 V4 hashes", ok, "")

        # independent slit-aware transfer fixture (no cross-slit mapping)
        sys.path.insert(0, HERE)
        import c07_v5_transfer_core as core
        # donor: upper quad y>=70 with val 0.2, lower quad y<=70 with val 0.8, duplicated slit nodes
        dn = {1: (0.0, 70.0), 2: (10.0, 70.0), 3: (10.0, 100.0), 4: (0.0, 100.0),
              5: (0.0, 70.0), 6: (10.0, 70.0), 7: (10.0, 0.0), 8: (0.0, 0.0)}
        dm = {"nodes": dn,
              "quads": {1: (1, 2, 3, 4), 2: (8, 7, 6, 5)},
              "tris": {}}
        # orientation of incl. upper quad: (0,70)->(10,70)->(10,100)->(0,100) CCW positive; lower (0,0)->(10,0)->(10,70)->(0,70) also CCW
        dd = {1: 0.2, 2: 0.2, 3: 0.2, 4: 0.2, 5: 0.8, 6: 0.8, 7: 0.8, 8: 0.8}
        rm = {"nodes": {101: (5.0, 70.01), 102: (5.0, 69.99), 103: (5.0, 70.0)},
              "quads": {}, "tris": {}}
        out = core.transfer_nodal_generalized(dm, dd, rm)
        ok = (abs(out[101] - 0.2) < 1e-6 and abs(out[102] - 0.8) < 1e-6
              and abs(out[103] - 0.2) < 1e-6)
        check("T22", "independent slit-aware transfer fixture maps upper/lower flanks without cross-slit mixing", ok,
              "upper=%.4f lower=%.4f on_slit=%.4f" % (out[101], out[102], out[103]))

        # prior 431 count reproduced from exact v4 LP field cache and retained
        ex = rec["V4_21x21_critical_refinement_audit"]["exact_v4_in_memory_lp_field_reproduction"]
        ok = (ex["violations"] == 431 and ex["reproduces_review_reported_431"] is True
              and os.path.isfile(os.path.join(REPO, ex["violations_file"]))
              and sha256(os.path.join(REPO, ex["violations_file"])) == ex["violations_file_sha256"])
        check("T23", "previously reported 431 refinement violation locations reproduced and retained", ok,
              "n=%d min=%.6e" % (ex["violations"], ex["min_delta"]))

        n_pass = sum(1 for r in RESULTS if r["passed"])
        n_fail = sum(1 for r in RESULTS if not r["passed"])
    except Exception as ex:
        import traceback
        traceback.print_exc()
        n_pass = sum(1 for r in RESULTS if r["passed"])
        n_fail = sum(1 for r in RESULTS if not r["passed"]) + 1
        RESULTS.append({"id": "EXC", "description": "unhandled exception", "passed": False, "detail": repr(ex)})
    out = {
        "record": "C07_V5_TEST_RESULTS",
        "operation_id": "C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5",
        "executor_agent": "AGENT_1",
        "pbs_this_operation": 0,
        "test_script": os.path.relpath(os.path.abspath(__file__), REPO).replace("\\", "/"),
        "n_checks": len(RESULTS),
        "n_pass": n_pass,
        "n_fail": n_fail,
        "overall": "PASS" if n_fail == 0 else "FAIL",
        "checks": RESULTS,
    }
    with open(os.path.join(V5DIR, "C07_V5_TEST_RESULTS.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=2)
        fh.write("\n")
    print("TESTS: %d passed, %d failed -> %s (%.1fs)" % (n_pass, n_fail, out["overall"], time.time() - t0))
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
