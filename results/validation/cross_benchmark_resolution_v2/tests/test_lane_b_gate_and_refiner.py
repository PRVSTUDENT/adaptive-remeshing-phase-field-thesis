# -*- coding: utf-8 -*-
"""
Comprehensive Lane B unit & physical mesh verification tests covering:
  - All 18 adapted V2 fixtures (zero threshold changes).
  - CBV2-BLOCK-01..05 negative & positive regressions in shared_acceptance_gate_v2_resolved.
  - CBV2-BLOCK-06..07 T3 verification, Q4 Jacobian positivity, and single-level scope
    checks in donor_space_refiner_v2 (plus Case 1, Case 2, Case 4 physical meshes & irr_certify).
"""
import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[4]
V2_RES_DIR = REPO_ROOT / "results" / "validation" / "cross_benchmark_resolution_v2"
V2_OLD_DIR = REPO_ROOT / "results" / "validation" / "shared_acceptance_gate_v2"
V1_REG_DIR = REPO_ROOT / "results" / "validation" / "cross_benchmark_regression_v1"
IRR_CERT_DIR = REPO_ROOT / "results" / "validation" / "case3_orchestration" / "agent1_irr_v1" / "verification"
TMP_SCRATCH = Path(
    r"C:\Users\pruth\.gemini\antigravity-cli\brain\c68035a0-28a0-48d2-8d91-20afbb6718b2\scratch\lane_b_test_tmp"
)

for p in (str(V2_RES_DIR), str(V2_OLD_DIR), str(V1_REG_DIR), str(IRR_CERT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import shared_acceptance_gate_v2_resolved as gate_r  # noqa: E402
import acceptance_gate_fixtures_v2 as fx_v2  # noqa: E402
import donor_space_refiner_v2 as refiner  # noqa: E402
import shared_benchmark_adapters as sba  # noqa: E402
import irr_certify  # noqa: E402


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _adapt_for_resolved(record, art_dir: Path, strict_sec6: bool = True):
    """Adapt an old V2 fixture to typed JSON schema without altering thresholds."""
    r = copy.deepcopy(record)
    r["schema"] = "METHOD_C_ACCEPTANCE_EVIDENCE_V2_RESOLVED"

    art_files = {}

    def write_art(nm, obj):
        p = art_dir / f"{nm}.json"
        b = json.dumps(obj, sort_keys=True).encode("utf-8")
        p.write_bytes(b)
        art_files[nm] = (str(p), sha_bytes(b))

    donor_b = b"donor-field-canonical"
    (art_dir / "donor.bin").write_bytes(donor_b)
    art_files["donor"] = (str(art_dir / "donor.bin"), sha_bytes(donor_b))
    for nm in ("dmesh", "rmesh", "src", "uel"):
        p = art_dir / f"{nm}.bin"
        b = f"{nm}-bytes".encode("utf-8")
        p.write_bytes(b)
        art_files[nm] = (str(p), sha_bytes(b))

    ident = {
        "case_id": "CASE_1", "cycle_id": 1, "step": 1, "increment": 1,
        "donor_mesh_sha256": art_files["dmesh"][1], "donor_mesh_artifact_path": art_files["dmesh"][0],
        "receiver_mesh_sha256": art_files["rmesh"][1], "receiver_mesh_artifact_path": art_files["rmesh"][0],
        "donor_field_sha256": art_files["donor"][1],
        "source_sha256": art_files["src"][1], "source_artifact_path": art_files["src"][0],
        "uel_sha256": art_files["uel"][1], "uel_artifact_path": art_files["uel"][0],
    }
    r["identity"] = ident
    prov_head = {"case_id": "CASE_1", "step": 1, "increment": 1, "receiver_mesh_sha256": art_files["rmesh"][1]}

    df = r.get("damage_field")
    bounds = (df or {}).get("bounds") if isinstance(df, dict) else None
    pw = (df or {}).get("pointwise") if isinstance(df, dict) else None
    if isinstance(pw, dict):
        if isinstance(pw.get("min_delta_d"), (int, float)):
            md = float(pw["min_delta_d"])
            pairs = [{"id": "gp_0", "donor": 0.0, "receiver": md}]
            if isinstance(pw.get("n_pairs"), int) and pw["n_pairs"] > 1:
                for k in range(1, min(pw["n_pairs"], 4)):
                    pairs.append({"id": f"gp_{k}", "donor": 0.1, "receiver": 0.1})
            pw["pairs"] = pairs
            pw["n_pairs"] = len(pairs)
            pw["expected_mesh_pair_count"] = len(pairs)
        elif isinstance(pw.get("pairs"), list):
            for idx_p, item in enumerate(pw["pairs"]):
                if isinstance(item, dict) and "id" not in item and "gp_id" not in item:
                    item["id"] = f"gp_{idx_p}"
            if "expected_mesh_pair_count" not in pw:
                pw["expected_mesh_pair_count"] = pw.get("n_pairs") if isinstance(pw.get("n_pairs"), int) else len(pw["pairs"])

    df_obj = dict(prov_head)
    if isinstance(bounds, dict):
        if "d_min" in bounds:
            df_obj["d_min"] = bounds["d_min"]
        if "d_max" in bounds:
            df_obj["d_max"] = bounds["d_max"]
    if isinstance(pw, dict) and "min_delta_d" in pw:
        df_obj["min_delta_d"] = pw["min_delta_d"]
    write_art("field", df_obj)

    cc = r.get("continuum_certification") or {}
    cc_obj = dict(prov_head)
    cc_obj.update({k: cc.get(k) for k in ("certified_area_fraction", "unresolved_area_mm2", "failed_area_mm2", "unresolved_pair_count") if k in cc})
    write_art("certifier", cc_obj)

    hp = r.get("history_provenance") or {}
    write_art("ckpt", {"checkpoint": True})
    prov_obj = dict(prov_head)
    prov_obj["classification"] = hp.get("classification")
    write_art("prov", prov_obj)

    f = r.get("force")
    if isinstance(f, dict) and isinstance(f.get("donor_rf2_kN"), (int, float)) and f["donor_rf2_kN"] > 0:
        if isinstance(f.get("delta_pct"), (int, float)):
            f["receiver_step1_rf2_kN"] = f["donor_rf2_kN"] * (1.0 + f["delta_pct"] / 100.0)
            f["delta_pct"] = 100.0 * (f["receiver_step1_rf2_kN"] - f["donor_rf2_kN"]) / f["donor_rf2_kN"]
    if isinstance(f, dict):
        f.setdefault("hold_u2_donor_mm", 0.009)
        f.setdefault("hold_u2_receiver_mm", 0.009)
        f.setdefault("hold_u2_err_mm", 0.0)
        f_obj = dict(prov_head)
        f_obj.update({
            "donor_rf2_kN": f.get("donor_rf2_kN"),
            "receiver_step1_rf2_kN": f.get("receiver_step1_rf2_kN"),
            "hold_u2_donor_mm": f.get("hold_u2_donor_mm"),
            "hold_u2_receiver_mm": f.get("hold_u2_receiver_mm"),
        })
        write_art("force_hist", f_obj)
        f["reaction_history_sha256"] = art_files["force_hist"][1]
        f["reaction_history_artifact_path"] = art_files["force_hist"][0]

    en = r.get("energy") or {}
    en_obj = dict(prov_head)
    if "balance_residual_kNmm" in en:
        en_obj["balance_residual_kNmm"] = en["balance_residual_kNmm"]
    if isinstance(en, dict):
        comps = en.get("components")
        if isinstance(comps, dict) and all(isinstance(comps.get(k), (int, float)) for k in ("elastic_delta_pct", "fracture_delta_pct", "total_delta_pct")):
            en["absolute_kNmm"] = {
                "elastic": {"donor": 1.0, "receiver": 1.0 * (1.0 + comps["elastic_delta_pct"] / 100.0)},
                "fracture": {"donor": 1.0, "receiver": 1.0 * (1.0 + comps["fracture_delta_pct"] / 100.0)},
                "total": {"donor": 2.0, "receiver": 2.0 * (1.0 + comps["total_delta_pct"] / 100.0)},
            }
            for cn in ("elastic", "fracture", "total"):
                en_obj[f"{cn}_donor_kNmm"] = en["absolute_kNmm"][cn]["donor"]
                en_obj[f"{cn}_receiver_kNmm"] = en["absolute_kNmm"][cn]["receiver"]
        if isinstance(en.get("balance_residual_kNmm"), (int, float)):
            en["balance_terms_kNmm"] = {
                "elastic": 1.0, "fracture": 0.5, "total": 1.5,
                "external_work": 1.5 - float(en["balance_residual_kNmm"]),
            }
            for bk, bv in en["balance_terms_kNmm"].items():
                en_obj[f"balance_{bk}_kNmm"] = bv
    write_art("energy", en_obj)

    if isinstance(df, dict):
        if df.get("field_sha256") is not None and df.get("field_sha256") != "0" * 64:
            df["field_sha256"] = art_files["field"][1]
            df["field_artifact_path"] = art_files["field"][0]
        df["donor_field_sha256"] = art_files["donor"][1]
        df["donor_field_artifact_path"] = art_files["donor"][0]
    if isinstance(cc, dict) and cc.get("certifier_sha256") is not None:
        cc["certifier_sha256"] = art_files["certifier"][1]
        cc["certifier_artifact_path"] = art_files["certifier"][0]
    if isinstance(hp, dict):
        if hp.get("committed_checkpoint_sha256") is not None:
            hp["committed_checkpoint_sha256"] = art_files["ckpt"][1]
            hp["committed_checkpoint_artifact_path"] = art_files["ckpt"][0]
        if hp.get("provenance_evidence_sha256") is not None:
            hp["provenance_evidence_sha256"] = art_files["prov"][1]
            hp["provenance_evidence_artifact_path"] = art_files["prov"][0]
    if isinstance(en, dict) and en.get("evidence_sha256") is not None:
        en["evidence_sha256"] = art_files["energy"][1]
        en["evidence_artifact_path"] = art_files["energy"][0]

    if strict_sec6:
        ht_obj = dict(prov_head, h_min=0.0, min_delta_h=0.0)
        write_art("sec6_ht", ht_obj)
        r["history_transfer"] = {
            "gp_coverage_fraction": 1.0, "h_min": 0.0, "min_delta_h": 0.0, "conservative_lb_pass": True,
            "evidence_sha256": art_files["sec6_ht"][1], "evidence_artifact_path": art_files["sec6_ht"][0],
        }
        eq_obj = dict(prov_head, phase_stationarity_inf=1e-10, mpc_kinematic_inf=1e-14)
        write_art("sec6_eq", eq_obj)
        r["equilibrium"] = {
            "phase_stationarity_inf": 1e-10, "mech_free_dof_inf": 1e-11, "dirichlet_rf_inf": 1e-11,
            "rp_coupling_inf": 1e-11, "has_hanging_nodes": True, "mpc_kinematic_inf": 1e-14,
            "evidence_sha256": art_files["sec6_eq"][1], "evidence_artifact_path": art_files["sec6_eq"][0],
        }
        rr_obj = dict(prov_head, restart_parity_pass=True, rollback_verified=True)
        write_art("sec6_rr", rr_obj)
        r["restart_and_rollback"] = {
            "restart_parity_pass": True, "rollback_verified": True, "trial_contamination_detected": False,
            "evidence_sha256": art_files["sec6_rr"][1], "evidence_artifact_path": art_files["sec6_rr"][0],
        }
        cr_obj = dict(prov_head, donor_cutoff_only=True)
        write_art("sec6_cr", cr_obj)
        r["causal_refinement"] = {
            "donor_cutoff_only": True, "future_corridor_seeded": False, "mesh_changed_physically": True,
            "evidence_sha256": art_files["sec6_cr"][1], "evidence_artifact_path": art_files["sec6_cr"][0],
        }
        fc_obj = dict(prov_head, connectivity_method="topological_perimeter_graph", operation_scope="COMPLETE_FRACTURE")
        write_art("sec6_fc", fc_obj)
        r["fracture_connectivity"] = {
            "connectivity_method": "topological_perimeter_graph", "operation_scope": "COMPLETE_FRACTURE",
            "reaches_right_boundary": True,
            "evidence_sha256": art_files["sec6_fc"][1], "evidence_artifact_path": art_files["sec6_fc"][0],
        }
    return r


class TestLaneBGateAndRefiner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if TMP_SCRATCH.exists():
            import shutil
            shutil.rmtree(TMP_SCRATCH)
        TMP_SCRATCH.mkdir(parents=True, exist_ok=True)

    def test_gate_v2_fixtures_plus_cbv2_block_01_to_05_regressions(self):
        fixtures = fx_v2.build_fixtures()
        self.assertEqual(len(fixtures), 18)
        for name, raw in fixtures.items():
            adir = TMP_SCRATCH / name
            adir.mkdir(parents=True, exist_ok=True)
            exp_verdict, _ = fx_v2.FIXTURE_EXPECTATIONS[name]
            rec = _adapt_for_resolved(raw, adir, strict_sec6=True)
            if "placeholder_hash" in name:
                rec["history_provenance"]["committed_checkpoint_sha256"] = "0" * 64
            res = gate_r.evaluate_shared_acceptance_gate_v2_resolved(rec)
            self.assertEqual(res["verdict"], exp_verdict, (name, res["issues"]))

        base_dir = TMP_SCRATCH / "neg_base"
        base_dir.mkdir(parents=True, exist_ok=True)
        base = _adapt_for_resolved(fixtures["valid_control"], base_dir, strict_sec6=True)
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(base)["verdict"], "PASS")

        def assert_rejects(mut_fn, expected_cat=None):
            cand = copy.deepcopy(base)
            mut_fn(cand)
            res = gate_r.evaluate_shared_acceptance_gate_v2_resolved(cand)
            self.assertEqual(res["verdict"], "REJECT", res["issues"])
            if expected_cat:
                self.assertIn(expected_cat, {i["category"] for i in res["issues"]}, res["issues"])

        # CBV2-BLOCK-01: negative/nonfinite residuals + missing MPC on hanging nodes
        assert_rejects(lambda r: r["equilibrium"].__setitem__("mech_free_dof_inf", -1e-12), "EQUILIBRIUM_GATE_FAIL")
        assert_rejects(lambda r: r["equilibrium"].__setitem__("phase_stationarity_inf", -1e-12), "EQUILIBRIUM_GATE_FAIL")
        assert_rejects(lambda r: r["equilibrium"].__setitem__("mech_free_dof_inf", float("nan")), "EQUILIBRIUM_GATE_FAIL")
        assert_rejects(lambda r: r["equilibrium"].pop("mpc_kinematic_inf"), "EQUILIBRIUM_GATE_FAIL")
        # Genuine zero residual with authentic evidence passes
        zero_eq = copy.deepcopy(base)
        zero_eq["equilibrium"].update({"phase_stationarity_inf": 0.0, "mech_free_dof_inf": 0.0, "dirichlet_rf_inf": 0.0, "rp_coupling_inf": 0.0, "mpc_kinematic_inf": 0.0})
        ep = Path(zero_eq["equilibrium"]["evidence_artifact_path"])
        ep_obj = json.loads(ep.read_text(encoding="utf-8"))
        ep_obj.update({"phase_stationarity_inf": 0.0, "mpc_kinematic_inf": 0.0})
        ep_b = json.dumps(ep_obj, sort_keys=True).encode("utf-8")
        ep.write_bytes(ep_b)
        zero_eq["equilibrium"]["evidence_sha256"] = sha_bytes(ep_b)
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(zero_eq)["verdict"], "PASS")

        # CBV2-BLOCK-02: hash-correct empty JSON, non-JSON, missing scalar key, wrong identity, force mismatch
        def mut_empty_json(r):
            p = base_dir / "empty.json"
            b = b"{}"
            p.write_bytes(b)
            r["damage_field"]["field_artifact_path"] = str(p)
            r["damage_field"]["field_sha256"] = sha_bytes(b)
        assert_rejects(mut_empty_json, "PAYLOAD_MISMATCH")

        def mut_non_json(r):
            p = base_dir / "notjson.bin"
            b = b"binary-blob"
            p.write_bytes(b)
            r["damage_field"]["field_artifact_path"] = str(p)
            r["damage_field"]["field_sha256"] = sha_bytes(b)
        assert_rejects(mut_non_json, "UNAUTHENTICATED_EVIDENCE")

        def mut_missing_key(r):
            p = base_dir / "no_dmin.json"
            b = json.dumps({"d_max": 0.85, "min_delta_d": 0.0}).encode("utf-8")
            p.write_bytes(b)
            r["damage_field"]["field_artifact_path"] = str(p)
            r["damage_field"]["field_sha256"] = sha_bytes(b)
        assert_rejects(mut_missing_key, "PAYLOAD_MISMATCH")

        def mut_wrong_case_in_payload(r):
            p = base_dir / "wrong_case.json"
            obj = json.loads(Path(r["energy"]["evidence_artifact_path"]).read_text(encoding="utf-8"))
            obj["case_id"] = "CASE_999"
            b = json.dumps(obj, sort_keys=True).encode("utf-8")
            p.write_bytes(b)
            r["energy"]["evidence_artifact_path"] = str(p)
            r["energy"]["evidence_sha256"] = sha_bytes(b)
        assert_rejects(mut_wrong_case_in_payload, "PAYLOAD_MISMATCH")

        assert_rejects(lambda r: r["force"].__setitem__("receiver_step1_rf2_kN", 1.0), "PAYLOAD_MISMATCH")

        # CBV2-BLOCK-03: 1-pair subset for larger mesh, missing/unknown/dup pair id, hidden healing
        assert_rejects(lambda r: r["damage_field"]["pointwise"].__setitem__("expected_mesh_pair_count", 100), "POINTWISE_SUMMARY_MISMATCH")
        assert_rejects(lambda r: r["damage_field"]["pointwise"].__setitem__("expected_pair_ids", ["gp_0", "gp_missing"]), "POINTWISE_INVENTORY_MISMATCH")
        assert_rejects(lambda r: r["damage_field"]["pointwise"]["pairs"].__setitem__(0, {"donor": 0.1, "receiver": 0.1}), "MISSING_EVIDENCE")
        def mut_dup_id(r):
            r["damage_field"]["pointwise"]["pairs"] = [
                {"id": "dup0", "donor": 0.5, "receiver": 0.5},
                {"id": "dup0", "donor": 0.5, "receiver": 0.5},
            ]
            r["damage_field"]["pointwise"]["n_pairs"] = 2
            r["damage_field"]["pointwise"]["expected_mesh_pair_count"] = 2
        assert_rejects(mut_dup_id, "DUPLICATE_PAIR_ID")

        # CBV2-BLOCK-04: connectivity empty/missing/null-C4/incomplete-vs-intermediate, unauth restart/causal
        assert_rejects(lambda r: r.__setitem__("fracture_connectivity", {}), "FRACTURE_CONNECTIVITY_FAIL")
        assert_rejects(lambda r: r["fracture_connectivity"].pop("connectivity_method"), "FRACTURE_CONNECTIVITY_FAIL")
        def mut_c4_null(r):
            r["identity"]["case_id"] = "CASE_4_FIVE_HOLE"
            p = base_dir / "c4_fc.json"
            obj = {"connectivity_method": "ligament_graph", "operation_scope": "COMPLETE_FRACTURE"}
            b = json.dumps(obj, sort_keys=True).encode("utf-8")
            p.write_bytes(b)
            r["fracture_connectivity"] = {
                "connectivity_method": "ligament_graph", "operation_scope": "COMPLETE_FRACTURE",
                "ligaments": {"h1-h2": None, "h2-h3": None, "h3-h4": None, "h4-h5": None},
                "evidence_sha256": sha_bytes(b), "evidence_artifact_path": str(p),
            }
        assert_rejects(mut_c4_null, "FRACTURE_CONNECTIVITY_FAIL")

        # Intermediate transition passes valid C4 ligaments (not all SEVERED yet)
        c4_dir = TMP_SCRATCH / "c4_inter"
        c4_dir.mkdir(parents=True, exist_ok=True)
        c4_inter = _adapt_for_resolved(fixtures["valid_control"], c4_dir, strict_sec6=True)
        c4_inter["identity"]["case_id"] = "CASE_4_FIVE_HOLE"
        for k_art, sec_pair in [
            ("field", ("damage_field", "field_sha256", "field_artifact_path")),
            ("certifier", ("continuum_certification", "certifier_sha256", "certifier_artifact_path")),
            ("prov", ("history_provenance", "provenance_evidence_sha256", "provenance_evidence_artifact_path")),
            ("force_hist", ("force", "reaction_history_sha256", "reaction_history_artifact_path")),
            ("energy", ("energy", "evidence_sha256", "evidence_artifact_path")),
            ("sec6_ht", ("history_transfer", "evidence_sha256", "evidence_artifact_path")),
            ("sec6_eq", ("equilibrium", "evidence_sha256", "evidence_artifact_path")),
            ("sec6_rr", ("restart_and_rollback", "evidence_sha256", "evidence_artifact_path")),
            ("sec6_cr", ("causal_refinement", "evidence_sha256", "evidence_artifact_path")),
        ]:
            ap = c4_dir / f"{k_art}.json"
            obj = json.loads(ap.read_text(encoding="utf-8"))
            obj["case_id"] = "CASE_4_FIVE_HOLE"
            bb = json.dumps(obj, sort_keys=True).encode("utf-8")
            ap.write_bytes(bb)
            c4_inter[sec_pair[0]][sec_pair[1]] = sha_bytes(bb)
            c4_inter[sec_pair[0]][sec_pair[2]] = str(ap)
        c4_p = c4_dir / "c4_inter_fc.json"
        c4_b = json.dumps({"case_id": "CASE_4_FIVE_HOLE", "connectivity_method": "ligament_graph", "operation_scope": "INTERMEDIATE_TRANSITION"}, sort_keys=True).encode("utf-8")
        c4_p.write_bytes(c4_b)
        c4_inter["fracture_connectivity"] = {
            "connectivity_method": "ligament_graph", "operation_scope": "INTERMEDIATE_TRANSITION",
            "ligaments": {"h1-h2": "INTACT", "h2-h3": "SEVERED", "h3-h4": "SEVERED", "h4-h5": "SEVERED"},
            "evidence_sha256": sha_bytes(c4_b), "evidence_artifact_path": str(c4_p),
        }
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(c4_inter)["verdict"], "PASS")
        # Same C4 state must REJECT under COMPLETE_FRACTURE because h1-h2 != SEVERED
        c4_comp = copy.deepcopy(c4_inter)
        c4_comp_b = json.dumps({"case_id": "CASE_4_FIVE_HOLE", "connectivity_method": "ligament_graph", "operation_scope": "COMPLETE_FRACTURE"}, sort_keys=True).encode("utf-8")
        c4_p.write_bytes(c4_comp_b)
        c4_comp["fracture_connectivity"]["operation_scope"] = "COMPLETE_FRACTURE"
        c4_comp["fracture_connectivity"]["evidence_sha256"] = sha_bytes(c4_comp_b)
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(c4_comp)["verdict"], "REJECT")
        # Unsubstantiated restart_and_rollback (missing evidence artifact) must reject
        assert_rejects(lambda r: r["restart_and_rollback"].pop("evidence_artifact_path"), "UNAUTHENTICATED_EVIDENCE")

        # CBV2-BLOCK-05: negative budget term & energy double-counting reject
        assert_rejects(lambda r: r["damage_field"].__setitem__("irreversibility_budget", {"projection": -1e-8, "enforcement": 1e-8, "serialization": 0.0, "evaluation": 0.0}), "IRREVERSIBILITY_BUDGET_INVALID")
        def mut_double_count_energy(r):
            r["energy"]["balance_terms_kNmm"] = {"elastic": 1.0, "fracture": 0.5, "total": 2.0, "external_work": 2.0}
        assert_rejects(mut_double_count_energy, "ENERGY_BALANCE_INCONSISTENT")
        assert_rejects(lambda r: r["force"].pop("hold_u2_err_mm"), "MISSING_EVIDENCE")

    def test_fix13_physical_meshes_plus_cbv2_block06_and_block07(self):
        c1_inp = REPO_ROOT / "models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_COARSE_PHYS.inp"
        c2_inp = REPO_ROOT / "models/pandey_kumar_mode1/292_method_c_case2/PK_METHOD_C_CASE2_COARSE_PHYS.inp"
        c4_inp = REPO_ROOT / "models/pandey_kumar_mode1/213_f1720_coarse_coupled/PK_F1720_COARSE_COUPLED.inp"

        for spec, inp_p in [(sba.CASE1_SPEC, c1_inp), (sba.CASE2_SPEC, c2_inp), (sba.CASE4_SPEC, c4_inp)]:
            m = sba.load_physical_mesh(inp_p)
            nodes, quads, tris = m["nodes"], m["quads"], m["tris"]
            d_n, u_n, lb_n = {}, {}, {}
            for nid, (x, y) in nodes.items():
                if spec.case_id in ("Case 1", "Case 2"):
                    r2 = (x - 0.55) ** 2 + (y - 0.5) ** 2
                    d_n[nid] = 0.85 * pow(2.718281828, -r2 / (2 * 0.04 ** 2))
                    lb_n[nid] = d_n[nid]
                    sign = 1.0 if y >= 0.5 - 1e-7 else -1.0
                    u_n[nid] = (0.001 * x, 0.0045 * y + (0.002 * sign * max(0.0, 0.5 - x)))
                else:
                    r2 = (x - 0.66) ** 2 + (y - 0.52) ** 2
                    d_n[nid] = 0.60 * pow(2.718281828, -r2 / (2 * 0.05 ** 2))
                    lb_n[nid] = d_n[nid]
                    u_n[nid] = (0.0005 * x, 0.0055 * y)
            h_gp = {(eid, k): 2.0 * max(d_n[n] for n in conn) for eid, conn in quads.items() for k in range(1, 5)}
            for eid, conn in tris.items():
                h_gp[(eid, 1)] = 2.0 * max(d_n[n] for n in conn)

            top_nids = {n for n, (x, y) in nodes.items() if abs(y - 1.0) < 1e-7}
            bot_nids = {n for n, (x, y) in nodes.items() if abs(y - 0.0) < 1e-7}
            pin_nids = {n for n, (x, y) in nodes.items() if abs(x) < 1e-7 and abs(y) < 1e-7}
            marked = refiner.select_causal_refinement_eids(nodes, quads, tris, d_n, h_gp, d_thresh=0.20, halo_rings=1)
            res = refiner.refine_donor_space_conforming_2to1(
                nodes, quads, tris, marked, d_n, u_n, lb_n, h_gp,
                top_nids=top_nids, bottom_nids=bot_nids, pin_nids=pin_nids,
                slit_y=spec.slit_y, slit_a0=spec.slit_a0,
            )
            st = res["stats"]
            self.assertEqual(st["qualification_scope"], "SINGLE_LEVEL_INITIAL_CONFORMING_DONOR_ONLY")
            self.assertFalse(st["repeated_multi_cycle_qualified"])
            self.assertEqual(st["continuum_cert_status"], "CERTIFIED")
            self.assertGreater(st["min_child_jacobian_mm2"], 0.0)
            self.assertLess(st["max_prolongation_u_err_mm"], 1e-13)
            self.assertLess(st["max_prolongation_d_err"], 1e-13)

        # BLOCK-06 + BLOCK-07: Mixed Q4/T3 T3-prolongation check + repeated nonconforming interface refusal
        p_nodes = {
            1: (0.0, 0.0), 2: (0.5, 0.0), 3: (1.0, 0.0),
            4: (0.0, 0.5), 5: (0.5, 0.5), 6: (1.0, 0.5),
            7: (0.0, 1.0), 8: (0.5, 1.0), 9: (1.0, 1.0),
        }
        p_quads = {1: [1, 2, 5, 4], 2: [2, 3, 6, 5]}
        p_tris = {3: [4, 5, 8], 4: [4, 8, 7], 5: [5, 6, 9], 6: [5, 9, 8]}
        p_d = {1: 0.9, 2: 0.8, 3: 0.2, 4: 0.7, 5: 0.6, 6: 0.1, 7: 0.3, 8: 0.4, 9: 0.05}
        p_u = {n: (0.001 * x, 0.005 * y) for n, (x, y) in p_nodes.items()}
        p_h = {(e, k): 1.5 for e in p_quads for k in range(1, 5)}
        p_h.update({(e, 1): 0.8 for e in p_tris})
        ref = refiner.refine_donor_space_conforming_2to1(
            p_nodes, p_quads, p_tris, {1, 3}, p_d, p_u, p_d, p_h, slit_y=None, slit_a0=-1.0
        )
        self.assertEqual(ref["stats"]["continuum_cert_status"], "CERTIFIED")
        self.assertLess(ref["stats"]["max_prolongation_d_err"], 1e-13)

        # Repeated 2nd-cycle call on mixed-level nonconforming output must fail explicitly (BLOCK-07)
        with self.assertRaises(NotImplementedError):
            refiner.refine_donor_space_conforming_2to1(
                ref["nodes"], ref["quads"], ref["tris"], {1}, ref["d_by_nid"],
                ref["u_by_nid"], ref["lb_by_nid"], ref["gp_h_by_elem"],
                elem_levels=ref["elem_levels"], slit_y=None, slit_a0=-1.0,
            )

        # Bowtie Q4 (positive net area=0 or nonconvex negative corner Jacobian) must fail closed
        bt_nodes = {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (0.2, 0.2), 4: (0.0, 1.0)}
        with self.assertRaises(ValueError):
            refiner.refine_donor_space_conforming_2to1(
                bt_nodes, {1: [1, 2, 3, 4]}, {}, {1},
                {i: 0.5 for i in range(1, 5)}, {i: (0.0, 0.0) for i in range(1, 5)},
                {i: 0.5 for i in range(1, 5)}, {(1, k): 0.5 for k in range(1, 5)},
                slit_y=None,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
