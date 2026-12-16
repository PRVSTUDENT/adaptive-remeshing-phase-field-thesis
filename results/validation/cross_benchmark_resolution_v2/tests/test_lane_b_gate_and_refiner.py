# -*- coding: utf-8 -*-
"""
Comprehensive Lane B unit & physical mesh verification tests covering:
  - All 18 adapted V2 fixtures (zero threshold changes).
  - CBV2-BLOCK-01..05 and G0-R01..R03 negative & positive regressions in shared_acceptance_gate_v2_resolved.
  - CBV2-BLOCK-06..07 and G0-R04 T3 verification, Q4 Jacobian positivity, missing GP history rejection,
    T-junction coarse-fine interface rejection, and single-level scope in donor_space_refiner_v2
    (plus Case 1, Case 2, Five-Hole Diagnostic physical meshes).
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


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _write_json_art(art_dir: Path, nm: str, obj: dict):
    p = art_dir / f"{nm}.json"
    b = json.dumps(obj, sort_keys=True).encode("utf-8")
    p.write_bytes(b)
    return str(p), sha_bytes(b)


def _adapt_for_resolved(record, art_dir: Path, strict_sec6: bool = True, hanging_edge_ties: int = 2):
    """Adapt a V2 fixture to strict G0-R01..R03 typed JSON provenance without altering thresholds."""
    r = copy.deepcopy(record)
    r["schema"] = "METHOD_C_ACCEPTANCE_EVIDENCE_V2_RESOLVED"
    art_files = {}

    df = r.get("damage_field")
    bounds = (df or {}).get("bounds") if isinstance(df, dict) else None
    pw = (df or {}).get("pointwise") if isinstance(df, dict) else None
    mesh_pair_ids = []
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
            pw["expected_pair_ids"] = [p["id"] for p in pairs]
            mesh_pair_ids = list(pw["expected_pair_ids"])
        elif isinstance(pw.get("pairs"), list):
            for idx_p, item in enumerate(pw["pairs"]):
                if isinstance(item, dict) and "id" not in item and "gp_id" not in item:
                    item["id"] = f"gp_{idx_p}"
            ids = [it.get("id") or it.get("gp_id") or f"gp_{i}" for i, it in enumerate(pw["pairs"])]
            if "expected_mesh_pair_count" not in pw:
                pw["expected_mesh_pair_count"] = pw.get("n_pairs") if isinstance(pw.get("n_pairs"), int) else len(pw["pairs"])
            pw["expected_pair_ids"] = list(ids)
            mesh_pair_ids = list(ids)
    if not mesh_pair_ids:
        mesh_pair_ids = ["gp_0"]

    donor_b = b"donor-field-canonical"
    (art_dir / "donor.bin").write_bytes(donor_b)
    art_files["donor"] = (str(art_dir / "donor.bin"), sha_bytes(donor_b))
    for nm in ("dmesh", "src", "uel"):
        p = art_dir / f"{nm}.bin"
        b = f"{nm}-bytes".encode("utf-8")
        p.write_bytes(b)
        art_files[nm] = (str(p), sha_bytes(b))

    art_files["rmesh"] = _write_json_art(
        art_dir, "rmesh",
        {"expected_pair_ids": mesh_pair_ids, "hanging_edge_ties": hanging_edge_ties},
    )

    ident = {
        "case_id": "CASE_1", "cycle_id": "C01", "step": 1, "increment": 1,
        "donor_mesh_sha256": art_files["dmesh"][1], "donor_mesh_artifact_path": art_files["dmesh"][0],
        "receiver_mesh_sha256": art_files["rmesh"][1], "receiver_mesh_artifact_path": art_files["rmesh"][0],
        "donor_field_sha256": art_files["donor"][1],
        "source_sha256": art_files["src"][1], "source_artifact_path": art_files["src"][0],
        "uel_sha256": art_files["uel"][1], "uel_artifact_path": art_files["uel"][0],
    }
    r["identity"] = ident
    prov_head = {
        "case_id": "CASE_1", "cycle_id": "C01", "step": 1, "increment": 1,
        "donor_mesh_sha256": art_files["dmesh"][1], "receiver_mesh_sha256": art_files["rmesh"][1],
    }

    df_obj = dict(prov_head)
    if isinstance(bounds, dict):
        if "d_min" in bounds:
            df_obj["d_min"] = bounds["d_min"]
        if "d_max" in bounds:
            df_obj["d_max"] = bounds["d_max"]
    if isinstance(pw, dict) and "min_delta_d" in pw:
        df_obj["min_delta_d"] = pw["min_delta_d"]
    if isinstance(df, dict):
        bud = df.get("irreversibility_budget")
        if bud is None:
            bud = {"projection": 0.0, "enforcement": 0.0, "serialization": 0.0, "evaluation": 0.0}
            df["irreversibility_budget"] = bud
        df_obj["irreversibility_budget"] = bud
    art_files["field"] = _write_json_art(art_dir, "field", df_obj)

    cc = r.get("continuum_certification") or {}
    cc_obj = dict(prov_head)
    cc_obj.update({k: cc.get(k) for k in ("certified_area_fraction", "unresolved_area_mm2", "failed_area_mm2", "unresolved_pair_count") if k in cc})
    art_files["certifier"] = _write_json_art(art_dir, "certifier", cc_obj)

    hp = r.get("history_provenance") or {}
    art_files["ckpt"] = _write_json_art(art_dir, "ckpt", {"checkpoint": True})
    prov_obj = dict(prov_head)
    prov_obj["classification"] = hp.get("classification")
    art_files["prov"] = _write_json_art(art_dir, "prov", prov_obj)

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
        art_files["force_hist"] = _write_json_art(art_dir, "force_hist", f_obj)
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
    art_files["energy"] = _write_json_art(art_dir, "energy", en_obj)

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
        ht_obj = dict(prov_head, gp_coverage_fraction=1.0, conservative_lb_pass=True, h_min=0.0, min_delta_h=0.0)
        art_files["sec6_ht"] = _write_json_art(art_dir, "sec6_ht", ht_obj)
        r["history_transfer"] = {
            "gp_coverage_fraction": 1.0, "h_min": 0.0, "min_delta_h": 0.0, "conservative_lb_pass": True,
            "evidence_sha256": art_files["sec6_ht"][1], "evidence_artifact_path": art_files["sec6_ht"][0],
        }
        eq_obj = dict(
            prov_head, phase_stationarity_inf=1e-10, mech_free_dof_inf=1e-11,
            dirichlet_rf_inf=1e-11, rp_coupling_inf=1e-11, mpc_kinematic_inf=1e-14,
            hanging_equation_count=hanging_edge_ties,
        )
        art_files["sec6_eq"] = _write_json_art(art_dir, "sec6_eq", eq_obj)
        r["equilibrium"] = {
            "phase_stationarity_inf": 1e-10, "mech_free_dof_inf": 1e-11, "dirichlet_rf_inf": 1e-11,
            "rp_coupling_inf": 1e-11, "has_hanging_nodes": (hanging_edge_ties > 0),
            "mpc_kinematic_inf": 1e-14,
            "evidence_sha256": art_files["sec6_eq"][1], "evidence_artifact_path": art_files["sec6_eq"][0],
        }
        rr_obj = dict(prov_head, restart_parity_pass=True, rollback_verified=True, trial_contamination_detected=False)
        art_files["sec6_rr"] = _write_json_art(art_dir, "sec6_rr", rr_obj)
        r["restart_and_rollback"] = {
            "restart_parity_pass": True, "rollback_verified": True, "trial_contamination_detected": False,
            "evidence_sha256": art_files["sec6_rr"][1], "evidence_artifact_path": art_files["sec6_rr"][0],
        }
        cr_obj = dict(prov_head, donor_cutoff_only=True, future_corridor_seeded=False, mesh_changed_physically=True)
        art_files["sec6_cr"] = _write_json_art(art_dir, "sec6_cr", cr_obj)
        r["causal_refinement"] = {
            "donor_cutoff_only": True, "future_corridor_seeded": False, "mesh_changed_physically": True,
            "evidence_sha256": art_files["sec6_cr"][1], "evidence_artifact_path": art_files["sec6_cr"][0],
        }
        fc_obj = dict(prov_head, connectivity_method="topological_perimeter_graph", operation_scope="COMPLETE_FRACTURE", reaches_right_boundary=True)
        art_files["sec6_fc"] = _write_json_art(art_dir, "sec6_fc", fc_obj)
        r["fracture_connectivity"] = {
            "connectivity_method": "topological_perimeter_graph", "operation_scope": "COMPLETE_FRACTURE",
            "reaches_right_boundary": True,
            "evidence_sha256": art_files["sec6_fc"][1], "evidence_artifact_path": art_files["sec6_fc"][0],
        }
    return r


def _rewrite_payload(base_rec: dict, section_key: str, art_path_key: str, art_sha_key: str, out_dir: Path, fname: str, mut_fn):
    ap = Path(base_rec[section_key][art_path_key])
    obj = json.loads(ap.read_text(encoding="utf-8"))
    mut_fn(obj)
    np_p, np_s = _write_json_art(out_dir, fname, obj)
    base_rec[section_key][art_path_key] = np_p
    base_rec[section_key][art_sha_key] = np_s


class TestLaneBGateAndRefiner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if TMP_SCRATCH.exists():
            import shutil
            shutil.rmtree(TMP_SCRATCH)
        TMP_SCRATCH.mkdir(parents=True, exist_ok=True)

    def test_gate_v2_fixtures_plus_g0_r01_to_r03_regressions(self):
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

        # G0-R01 required negative tests:
        # 1. Mechanical residual in record passes while authenticated payload fails
        def mut_eq_payload_fail(r):
            _rewrite_payload(r, "equilibrium", "evidence_artifact_path", "evidence_sha256",
                             base_dir, "eq_mech_fail", lambda o: o.__setitem__("mech_free_dof_inf", 1e-4))
        assert_rejects(mut_eq_payload_fail, "PAYLOAD_MISMATCH")

        # 2. Payload omits case or checkpoint identity
        def mut_omit_prov(r):
            _rewrite_payload(r, "energy", "evidence_artifact_path", "evidence_sha256",
                             base_dir, "en_no_case", lambda o: o.pop("case_id"))
        assert_rejects(mut_omit_prov, "IDENTITY_MISMATCH")

        # 3. Payload belongs to a different adaptive cycle
        def mut_diff_cycle(r):
            _rewrite_payload(r, "equilibrium", "evidence_artifact_path", "evidence_sha256",
                             base_dir, "eq_c99", lambda o: o.__setitem__("cycle_id", "C99"))
        assert_rejects(mut_diff_cycle, "IDENTITY_MISMATCH")

        # 4. Record declares has_hanging_nodes=false despite authenticated hanging equations
        assert_rejects(lambda r: r["equilibrium"].__setitem__("has_hanging_nodes", False), "EQUILIBRIUM_GATE_FAIL")

        # 5. Boolean or numeric-string substitution for numeric residual
        assert_rejects(lambda r: r["equilibrium"].__setitem__("mech_free_dof_inf", True), "EQUILIBRIUM_GATE_FAIL")
        assert_rejects(lambda r: r["equilibrium"].__setitem__("mech_free_dof_inf", "0.0"), "EQUILIBRIUM_GATE_FAIL")

        # G0-R02 required negative tests:
        # 1. Incomplete 1-pair inventory declares its own expected count as 1 against multi-GP mesh
        def mut_1pair_for_multigp(r):
            rm_p, rm_s = _write_json_art(base_dir, "rmesh_2el", {"expected_pair_ids": ["gp_0", "gp_1", "gp_2", "gp_3"], "hanging_edge_ties": 2})
            r["identity"]["receiver_mesh_artifact_path"] = rm_p
            r["identity"]["receiver_mesh_sha256"] = rm_s
            for sec, ak, sk in [
                ("damage_field", "field_artifact_path", "field_sha256"),
                ("continuum_certification", "certifier_artifact_path", "certifier_sha256"),
                ("history_provenance", "provenance_evidence_artifact_path", "provenance_evidence_sha256"),
                ("force", "reaction_history_artifact_path", "reaction_history_sha256"),
                ("energy", "evidence_artifact_path", "evidence_sha256"),
                ("history_transfer", "evidence_artifact_path", "evidence_sha256"),
                ("equilibrium", "evidence_artifact_path", "evidence_sha256"),
                ("restart_and_rollback", "evidence_artifact_path", "evidence_sha256"),
                ("causal_refinement", "evidence_artifact_path", "evidence_sha256"),
                ("fracture_connectivity", "evidence_artifact_path", "evidence_sha256"),
            ]:
                _rewrite_payload(r, sec, ak, sk, base_dir, f"rm_{sec}", lambda o, _s=rm_s: o.__setitem__("receiver_mesh_sha256", _s))
            r["damage_field"]["pointwise"]["pairs"] = [{"id": "gp_0", "donor": 0.5, "receiver": 0.5}]
            r["damage_field"]["pointwise"]["n_pairs"] = 1
            r["damage_field"]["pointwise"]["expected_mesh_pair_count"] = 1
            r["damage_field"]["pointwise"]["expected_pair_ids"] = ["gp_0"]
        assert_rejects(mut_1pair_for_multigp, "POINTWISE_INVENTORY_MISMATCH")

        # 2. Right pair count with wrong material-point identities
        assert_rejects(lambda r: r["damage_field"]["pointwise"].__setitem__("expected_pair_ids", ["gp_wrong"]), "POINTWISE_INVENTORY_MISMATCH")

        # 3. Artifact reports trial contamination while record reports none
        def mut_trial_contam(r):
            _rewrite_payload(r, "restart_and_rollback", "evidence_artifact_path", "evidence_sha256",
                             base_dir, "rr_contam", lambda o: o.__setitem__("trial_contamination_detected", True))
        assert_rejects(mut_trial_contam, "PAYLOAD_MISMATCH")

        # 4. Artifact reports future-path seeding while record denies it
        def mut_future_seed(r):
            _rewrite_payload(r, "causal_refinement", "evidence_artifact_path", "evidence_sha256",
                             base_dir, "cr_seed", lambda o: o.__setitem__("future_corridor_seeded", True))
        assert_rejects(mut_future_seed, "PAYLOAD_MISMATCH")

        # 5. Missing mandatory irreversibility_budget
        assert_rejects(lambda r: r["damage_field"].pop("irreversibility_budget"), "MISSING_EVIDENCE")

        # G0-R03: Separate Five-Hole Diagnostic vs Seven-Hole Thesis Case 4
        def _build_case_record(cdir: Path, cid: str, fc_record: dict, fc_payload: dict, mesh_meta: dict, override_don_sha=None):
            cdir.mkdir(parents=True, exist_ok=True)
            rec = _adapt_for_resolved(fixtures["valid_control"], cdir, strict_sec6=True)
            rec["identity"]["case_id"] = cid
            if mesh_meta:
                mm = dict(mesh_meta)
                mm["expected_pair_ids"] = list(rec["damage_field"]["pointwise"]["expected_pair_ids"])
                rm_p, rm_s = _write_json_art(cdir, "rmesh_custom", mm)
                rec["identity"]["receiver_mesh_artifact_path"] = rm_p
                rec["identity"]["receiver_mesh_sha256"] = rm_s
            if override_don_sha:
                rec["identity"]["donor_mesh_sha256"] = override_don_sha
            for sec, ak, sk in [
                ("damage_field", "field_artifact_path", "field_sha256"),
                ("continuum_certification", "certifier_artifact_path", "certifier_sha256"),
                ("history_provenance", "provenance_evidence_artifact_path", "provenance_evidence_sha256"),
                ("force", "reaction_history_artifact_path", "reaction_history_sha256"),
                ("energy", "evidence_artifact_path", "evidence_sha256"),
                ("history_transfer", "evidence_artifact_path", "evidence_sha256"),
                ("equilibrium", "evidence_artifact_path", "evidence_sha256"),
                ("restart_and_rollback", "evidence_artifact_path", "evidence_sha256"),
                ("causal_refinement", "evidence_artifact_path", "evidence_sha256"),
            ]:
                _rewrite_payload(
                    rec, sec, ak, sk, cdir, f"rw_{sec}",
                    lambda o, _cid=cid, _r=rec["identity"]["receiver_mesh_sha256"], _d=rec["identity"]["donor_mesh_sha256"]: o.update({"case_id": _cid, "receiver_mesh_sha256": _r, "donor_mesh_sha256": _d}),
                )
            full_fc_p = {
                "case_id": cid, "cycle_id": "C01", "step": 1, "increment": 1,
                "donor_mesh_sha256": rec["identity"]["donor_mesh_sha256"],
                "receiver_mesh_sha256": rec["identity"]["receiver_mesh_sha256"],
            }
            full_fc_p.update(fc_payload)
            fc_ap, fc_as = _write_json_art(cdir, "fc_custom", full_fc_p)
            rec["fracture_connectivity"] = dict(fc_record, evidence_artifact_path=fc_ap, evidence_sha256=fc_as)
            return rec

        # Valid CASE4_FIVEHOLE_DIAGNOSTIC intermediate + artifact intact ligament mismatch (G0-R02 #4)
        c5h_ok = _build_case_record(
            TMP_SCRATCH / "c5h_ok", "CASE4_FIVEHOLE_DIAGNOSTIC",
            {"connectivity_method": "ligament_graph", "operation_scope": "INTERMEDIATE_TRANSITION",
             "n_holes": 5, "ligaments": {"h1-h2": "INTACT", "h2-h3": "SEVERED", "h3-h4": "SEVERED", "h4-h5": "SEVERED"}},
            {"connectivity_method": "ligament_graph", "operation_scope": "INTERMEDIATE_TRANSITION",
             "n_holes": 5, "ligaments": {"h1-h2": "INTACT", "h2-h3": "SEVERED", "h3-h4": "SEVERED", "h4-h5": "SEVERED"}},
            {"expected_pair_ids": ["gp_0"], "hanging_edge_ties": 2, "n_holes": 5},
        )
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(c5h_ok)["verdict"], "PASS")

        # Artifact reports INTACT ligament while record claims SEVERED
        c5h_mismatch = copy.deepcopy(c5h_ok)
        c5h_mismatch["fracture_connectivity"]["ligaments"]["h1-h2"] = "SEVERED"
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(c5h_mismatch)["verdict"], "REJECT")

        # Valid 7-hole Thesis Case 4 COMPLETE_FRACTURE passes
        full_7h_graph = {e: "SEVERED" for e in gate_r.SEVENHOLE_REQUIRED_EDGES}
        c7h_ok = _build_case_record(
            TMP_SCRATCH / "c7h_ok", "CASE4",
            {"connectivity_method": "ligament_graph", "operation_scope": "COMPLETE_FRACTURE",
             "n_holes": 7, "ligament_graph": full_7h_graph},
            {"connectivity_method": "ligament_graph", "operation_scope": "COMPLETE_FRACTURE",
             "n_holes": 7, "ligament_graph": full_7h_graph},
            {"expected_pair_ids": ["gp_0"], "hanging_edge_ties": 2, "n_holes": 7},
        )
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(c7h_ok)["verdict"], "PASS")

        # G0-R03 negative tests:
        # 1) Five-hole geometry hash submitted under thesis Case 4
        c7h_fivehole_hash = _build_case_record(
            TMP_SCRATCH / "c7h_5h_sha", "CASE4",
            {"connectivity_method": "ligament_graph", "operation_scope": "COMPLETE_FRACTURE",
             "n_holes": 7, "ligament_graph": full_7h_graph},
            {"connectivity_method": "ligament_graph", "operation_scope": "COMPLETE_FRACTURE",
             "n_holes": 7, "ligament_graph": full_7h_graph},
            {"expected_pair_ids": ["gp_0"], "hanging_edge_ties": 2, "n_holes": 7},
            override_don_sha=gate_r.FIVEHOLE_DECK_SHA256,
        )
        r_5sha = gate_r.evaluate_shared_acceptance_gate_v2_resolved(c7h_fivehole_hash)
        self.assertEqual(r_5sha["verdict"], "REJECT")
        self.assertIn("GEOMETRY_IDENTITY_MISMATCH", {i["category"] for i in r_5sha["issues"]})

        # 2) Seven-hole Case 4 with broken/incomplete ligament path
        broken_7h = dict(full_7h_graph)
        broken_7h["h7-right_edge"] = "INTACT"
        c7h_broken = _build_case_record(
            TMP_SCRATCH / "c7h_broken", "CASE4",
            {"connectivity_method": "ligament_graph", "operation_scope": "COMPLETE_FRACTURE",
             "n_holes": 7, "ligament_graph": broken_7h},
            {"connectivity_method": "ligament_graph", "operation_scope": "COMPLETE_FRACTURE",
             "n_holes": 7, "ligament_graph": broken_7h},
            {"expected_pair_ids": ["gp_0"], "hanging_edge_ties": 2, "n_holes": 7},
        )
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(c7h_broken)["verdict"], "REJECT")

        # 3) Five-hole 4-ligament record submitted under CASE4 (non-diagnostic identifier)
        c7h_4lig = _build_case_record(
            TMP_SCRATCH / "c7h_4lig", "CASE4",
            {"connectivity_method": "ligament_graph", "operation_scope": "COMPLETE_FRACTURE",
             "n_holes": 5, "ligaments": {"h1-h2": "SEVERED", "h2-h3": "SEVERED", "h3-h4": "SEVERED", "h4-h5": "SEVERED"}},
            {"connectivity_method": "ligament_graph", "operation_scope": "COMPLETE_FRACTURE",
             "n_holes": 5, "ligaments": {"h1-h2": "SEVERED", "h2-h3": "SEVERED", "h3-h4": "SEVERED", "h4-h5": "SEVERED"}},
            {"expected_pair_ids": ["gp_0"], "hanging_edge_ties": 2, "n_holes": 5},
        )
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(c7h_4lig)["verdict"], "REJECT")

    def test_fix13_physical_meshes_plus_cbv2_block06_07_and_g0_r04(self):
        c1_inp = REPO_ROOT / "models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_COARSE_PHYS.inp"
        c2_inp = REPO_ROOT / "models/pandey_kumar_mode1/292_method_c_case2/PK_METHOD_C_CASE2_COARSE_PHYS.inp"
        c4_inp = REPO_ROOT / "models/pandey_kumar_mode1/213_f1720_coarse_coupled/PK_F1720_COARSE_COUPLED.inp"

        for spec, inp_p in [(sba.CASE1_SPEC, c1_inp), (sba.CASE2_SPEC, c2_inp), (sba.CASE4_SPEC, c4_inp)]:
            m = sba.load_physical_mesh(inp_p)
            nodes, quads, tris = m["nodes"], m["quads"], m["tris"]
            all_e = {**quads, **tris}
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
                elem_levels={eid: 0 for eid in all_e}, slit_y=spec.slit_y, slit_a0=spec.slit_a0,
            )
            st = res["stats"]
            self.assertEqual(st["qualification_scope"], "SINGLE_LEVEL_INITIAL_CONFORMING_DONOR_ONLY")
            self.assertFalse(st["repeated_multi_cycle_qualified"])
            self.assertEqual(st["continuum_cert_status"], "CERTIFIED")
            self.assertGreater(st["min_child_jacobian_mm2"], 0.0)
            self.assertGreaterEqual(st["min_delta_h"], -1e-12)
            self.assertTrue(st["history_preservation_verified"])
            self.assertLess(st["max_prolongation_u_err_mm"], 1e-13)
            self.assertLess(st["max_prolongation_d_err"], 1e-13)

        p_nodes = {
            1: (0.0, 0.0), 2: (0.5, 0.0), 3: (1.0, 0.0),
            4: (0.0, 0.5), 5: (0.5, 0.5), 6: (1.0, 0.5),
            7: (0.0, 1.0), 8: (0.5, 1.0), 9: (1.0, 1.0),
        }
        p_quads = {1: [1, 2, 5, 4], 2: [2, 3, 6, 5]}
        p_tris = {3: [4, 5, 8], 4: [4, 8, 7], 5: [5, 6, 9], 6: [5, 9, 8]}
        p_all = {**p_quads, **p_tris}
        p_d = {1: 0.9, 2: 0.8, 3: 0.2, 4: 0.7, 5: 0.6, 6: 0.1, 7: 0.3, 8: 0.4, 9: 0.05}
        p_u = {n: (0.001 * x, 0.005 * y) for n, (x, y) in p_nodes.items()}
        p_h = {(e, k): 1.5 for e in p_quads for k in range(1, 5)}
        p_h.update({(e, 1): 0.8 for e in p_tris})
        p_lvl = {e: 0 for e in p_all}

        ref = refiner.refine_donor_space_conforming_2to1(
            p_nodes, p_quads, p_tris, {1, 3}, p_d, p_u, p_d, p_h,
            elem_levels=p_lvl, slit_y=None, slit_a0=-1.0,
        )
        self.assertEqual(ref["stats"]["continuum_cert_status"], "CERTIFIED")
        self.assertLess(ref["stats"]["max_prolongation_d_err"], 1e-13)

        # G0-R04 negative tests:
        # 1. Missing one Q4 committed GP history entry
        h_miss_q4 = dict(p_h)
        h_miss_q4.pop((1, 4))
        with self.assertRaises(ValueError):
            refiner.refine_donor_space_conforming_2to1(
                p_nodes, p_quads, p_tris, {1}, p_d, p_u, p_d, h_miss_q4, elem_levels=p_lvl, slit_y=None,
            )

        # 2. Missing T3 committed GP history entry
        h_miss_t3 = dict(p_h)
        h_miss_t3.pop((3, 1))
        with self.assertRaises(ValueError):
            refiner.refine_donor_space_conforming_2to1(
                p_nodes, p_quads, p_tris, {1}, p_d, p_u, p_d, h_miss_t3, elem_levels=p_lvl, slit_y=None,
            )

        # 3. Nonfinite displacement component
        u_nan = dict(p_u)
        u_nan[5] = (float("nan"), 0.0)
        with self.assertRaises(ValueError):
            refiner.refine_donor_space_conforming_2to1(
                p_nodes, p_quads, p_tris, {1}, p_d, u_nan, p_d, p_h, elem_levels=p_lvl, slit_y=None,
            )

        # 4. Mixed-level donor supplied without elem_levels metadata
        with self.assertRaises(ValueError):
            refiner.refine_donor_space_conforming_2to1(
                ref["nodes"], ref["quads"], ref["tris"], {1}, ref["d_by_nid"],
                ref["u_by_nid"], ref["lb_by_nid"], ref["gp_h_by_elem"],
                elem_levels=None, slit_y=None, slit_a0=-1.0,
            )

        # 5. Existing coarse-fine T-junction interface disguised as initial level-0 conforming donor
        fake_lvl0 = {e: 0 for e in {**ref["quads"], **ref["tris"]}}
        with self.assertRaises(ValueError):
            refiner.refine_donor_space_conforming_2to1(
                ref["nodes"], ref["quads"], ref["tris"], {1}, ref["d_by_nid"],
                ref["u_by_nid"], ref["lb_by_nid"], ref["gp_h_by_elem"],
                elem_levels=fake_lvl0, slit_y=None, slit_a0=-1.0,
            )

        # 6. Repeated 2nd-cycle call on mixed-level nonconforming output with metadata refuses NotImplementedError
        with self.assertRaises(NotImplementedError):
            refiner.refine_donor_space_conforming_2to1(
                ref["nodes"], ref["quads"], ref["tris"], {1}, ref["d_by_nid"],
                ref["u_by_nid"], ref["lb_by_nid"], ref["gp_h_by_elem"],
                elem_levels=ref["elem_levels"], slit_y=None, slit_a0=-1.0,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
