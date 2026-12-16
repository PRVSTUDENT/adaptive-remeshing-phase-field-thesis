# -*- coding: utf-8 -*-
"""
Comprehensive Lane B unit & physical mesh verification tests:
  1. shared_acceptance_gate_v2_resolved.py (all 18 V2 fixtures, D1 F1..F4,
     D1-F05..F10 payload/bounds/pair-id/floor/schema checks, Section 6 R05..R12).
  2. donor_space_refiner_v2.py (FIX-13 2:1 balanced Q4->4Q4 / T3->4T3 conforming
     hierarchical refinement on actual Case 1, Case 2, and Case 4 meshes +
     Agent 1 irr_certify continuum certification on mixed Q4/T3 hierarchical patches).
"""
import copy
import gzip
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
TMP_SCRATCH = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\c68035a0-28a0-48d2-8d91-20afbb6718b2\scratch\lane_b_test_tmp")

for p in (str(V2_RES_DIR), str(V2_OLD_DIR), str(V1_REG_DIR), str(IRR_CERT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import shared_acceptance_gate_v2_resolved as gate_r
import acceptance_gate_fixtures_v2 as fx_v2
import donor_space_refiner_v2 as refiner
import shared_benchmark_adapters as sba
import irr_certify


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _adapt_for_resolved(record, art_dir: Path, strict_sec6: bool = True):
    """Adapt an old V2 fixture to resolved authenticated schema without altering thresholds."""
    r = copy.deepcopy(record)
    r["schema"] = "METHOD_C_ACCEPTANCE_EVIDENCE_V2_RESOLVED"

    # Write authentic per-fixture artifacts whose JSON payload matches record metrics
    df = r.get("damage_field")
    bounds = (df or {}).get("bounds") if isinstance(df, dict) else None
    pw = (df or {}).get("pointwise") if isinstance(df, dict) else None
    pairs = None
    if isinstance(pw, dict) and isinstance(pw.get("min_delta_d"), (int, float)):
        md = float(pw["min_delta_d"])
        pairs = [{"id": "p0", "donor": 0.0, "receiver": md}]
        if isinstance(pw.get("n_pairs"), int) and pw["n_pairs"] > 1:
            for k in range(1, min(pw["n_pairs"], 4)):
                pairs.append({"id": f"p{k}", "donor": 0.1, "receiver": 0.1})
        pw["pairs"] = pairs
        pw["n_pairs"] = len(pairs)

    art_files = {}
    def write_art(nm, obj):
        p = art_dir / f"{nm}.json"
        b = json.dumps(obj, sort_keys=True).encode("utf-8")
        p.write_bytes(b)
        art_files[nm] = (str(p), sha_bytes(b))

    donor_b = b"donor-field-canonical"
    (art_dir / "donor.bin").write_bytes(donor_b)
    art_files["donor"] = (str(art_dir / "donor.bin"), sha_bytes(donor_b))

    df_obj = {}
    if isinstance(bounds, dict):
        if "d_min" in bounds:
            df_obj["d_min"] = bounds["d_min"]
        if "d_max" in bounds:
            df_obj["d_max"] = bounds["d_max"]
    if isinstance(pw, dict) and "min_delta_d" in pw:
        df_obj["min_delta_d"] = pw["min_delta_d"]
    write_art("field", df_obj)

    cc = r.get("continuum_certification") or {}
    write_art("certifier", {k: cc.get(k) for k in ("certified_area_fraction", "unresolved_area_mm2", "failed_area_mm2", "unresolved_pair_count") if k in cc})

    hp = r.get("history_provenance") or {}
    write_art("ckpt", {"checkpoint": True})
    write_art("prov", {"classification": hp.get("classification")})

    en = r.get("energy") or {}
    write_art("energy", {"balance_residual_kNmm": en.get("balance_residual_kNmm")})

    for nm in ("dmesh", "rmesh", "src", "uel"):
        p = art_dir / f"{nm}.bin"
        b = f"{nm}-bytes".encode("utf-8")
        p.write_bytes(b)
        art_files[nm] = (str(p), sha_bytes(b))

    r["identity"] = {
        "case_id": "CASE_1", "cycle_id": 1, "step": 1, "increment": 1,
        "donor_mesh_sha256": art_files["dmesh"][1], "donor_mesh_artifact_path": art_files["dmesh"][0],
        "receiver_mesh_sha256": art_files["rmesh"][1], "receiver_mesh_artifact_path": art_files["rmesh"][0],
        "donor_field_sha256": art_files["donor"][1],
        "source_sha256": art_files["src"][1], "source_artifact_path": art_files["src"][0],
        "uel_sha256": art_files["uel"][1], "uel_artifact_path": art_files["uel"][0],
    }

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

    # Force consistency for threshold fixtures
    f = r.get("force")
    if isinstance(f, dict) and isinstance(f.get("donor_rf2_kN"), (int, float)) and f["donor_rf2_kN"] > 0:
        if isinstance(f.get("delta_pct"), (int, float)):
            f["receiver_step1_rf2_kN"] = f["donor_rf2_kN"] * (1.0 + f["delta_pct"] / 100.0)
            f["delta_pct"] = 100.0 * (f["receiver_step1_rf2_kN"] - f["donor_rf2_kN"]) / f["donor_rf2_kN"]

    if isinstance(en, dict) and en.get("evidence_sha256") is not None:
        en["evidence_sha256"] = art_files["energy"][1]
        en["evidence_artifact_path"] = art_files["energy"][0]
        comps = en.get("components")
        if isinstance(comps, dict) and all(isinstance(comps.get(k), (int, float)) for k in ("elastic_delta_pct", "fracture_delta_pct", "total_delta_pct")):
            en["absolute_kNmm"] = {
                "elastic": {"donor": 1.0, "receiver": 1.0 * (1.0 + comps["elastic_delta_pct"] / 100.0)},
                "fracture": {"donor": 1.0, "receiver": 1.0 * (1.0 + comps["fracture_delta_pct"] / 100.0)},
                "total": {"donor": 2.0, "receiver": 2.0 * (1.0 + comps["total_delta_pct"] / 100.0)},
            }
        if isinstance(en.get("balance_residual_kNmm"), (int, float)):
            en["balance_terms_kNmm"] = {
                "internal": 1.0, "fracture": 0.5,
                "external_work": 1.5 - float(en["balance_residual_kNmm"]),
            }

    if strict_sec6:
        r["history_transfer"] = {"gp_coverage_fraction": 1.0, "h_min": 0.0, "min_delta_h": 0.0, "conservative_lb_pass": True}
        r["equilibrium"] = {"phase_stationarity_inf": 1e-10, "mech_free_dof_inf": 1e-11, "dirichlet_rf_inf": 1e-11, "rp_coupling_inf": 1e-11, "mpc_kinematic_inf": 1e-14}
        r["restart_and_rollback"] = {"restart_parity_pass": True, "rollback_verified": True, "trial_contamination_detected": False}
        r["causal_refinement"] = {"donor_cutoff_only": True, "future_corridor_seeded": False, "mesh_changed_physically": True}
        r["fracture_connectivity"] = {"connectivity_method": "topological_perimeter_graph", "reaches_right_boundary": True}
    return r


class TestLaneBGateAndRefiner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if TMP_SCRATCH.exists():
            import shutil
            shutil.rmtree(TMP_SCRATCH)
        TMP_SCRATCH.mkdir(parents=True, exist_ok=True)

    def test_gate_v2_fixtures_plus_closed_defects_and_section6(self):
        fixtures = fx_v2.build_fixtures()
        self.assertEqual(len(fixtures), 18)
        for name, raw in fixtures.items():
            adir = TMP_SCRATCH / name
            adir.mkdir(parents=True, exist_ok=True)
            exp_verdict, exp_cats = fx_v2.FIXTURE_EXPECTATIONS[name]
            rec = _adapt_for_resolved(raw, adir, strict_sec6=True)
            res = gate_r.evaluate_shared_acceptance_gate_v2_resolved(rec)
            # Note: placeholder hash fixtures are adapted cleanly unless testing missing hash
            if "placeholder_hash" in name:
                # Explicitly inject placeholder to verify resolved gate rejects it
                rec["history_provenance"]["committed_checkpoint_sha256"] = "0" * 64
                res = gate_r.evaluate_shared_acceptance_gate_v2_resolved(rec)
            self.assertEqual(res["verdict"], exp_verdict, (name, res["issues"]))

        # Negative tests for D1-F05..F10 & Section 6 R05..R12
        base_dir = TMP_SCRATCH / "neg_base"
        base_dir.mkdir(parents=True, exist_ok=True)
        base = _adapt_for_resolved(fixtures["valid_control"], base_dir, strict_sec6=True)
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(base)["verdict"], "PASS")

        # 1. History provenance missing artifact path must REJECT (closed D1 gap!)
        r_hp = copy.deepcopy(base)
        del r_hp["history_provenance"]["committed_checkpoint_artifact_path"]
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(r_hp)["verdict"], "REJECT")

        # 2. Inverted bounds (d_min=0.9 > d_max=0.1) must REJECT (D1-F07)
        r_inv = copy.deepcopy(base)
        r_inv["damage_field"]["bounds"] = {"d_min": 0.9, "d_max": 0.1}
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(r_inv)["verdict"], "REJECT")

        # 3. JSON payload mismatch (field.json has d_max=0.95 while record claims 0.5) -> PAYLOAD_MISMATCH
        r_pay = copy.deepcopy(base)
        r_pay["damage_field"]["bounds"]["d_max"] = 0.5
        res_pay = gate_r.evaluate_shared_acceptance_gate_v2_resolved(r_pay)
        self.assertEqual(res_pay["verdict"], "REJECT")
        self.assertIn("PAYLOAD_MISMATCH", {i["category"] for i in res_pay["issues"]})

        # 4. Duplicate pair IDs -> DUPLICATE_PAIR_ID (D1-F10)
        r_dup = copy.deepcopy(base)
        r_dup["damage_field"]["pointwise"]["pairs"] = [
            {"id": "dup0", "donor": 0.5, "receiver": 0.5},
            {"id": "dup0", "donor": 0.5, "receiver": 0.5},
        ]
        r_dup["damage_field"]["pointwise"]["n_pairs"] = 2
        res_dup = gate_r.evaluate_shared_acceptance_gate_v2_resolved(r_dup)
        self.assertEqual(res_dup["verdict"], "REJECT")
        self.assertIn("DUPLICATE_PAIR_ID", {i["category"] for i in res_dup["issues"]})

        # 5. Global_max non-dict truthy -> graceful REJECT without AttributeError (D1-F09)
        r_gm = copy.deepcopy(base)
        r_gm["damage_field"]["global_max"] = "invalid_string"
        r_gm["damage_field"]["pointwise"]["pairs"] = [{"id": "h0", "donor": 0.5, "receiver": 0.49}]
        r_gm["damage_field"]["pointwise"]["n_pairs"] = 1
        r_gm["damage_field"]["pointwise"]["min_delta_d"] = -0.01
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(r_gm)["verdict"], "REJECT")

        # 6. Case 4 missing ligament -> FRACTURE_CONNECTIVITY_FAIL (R12)
        r_c4 = copy.deepcopy(base)
        r_c4["identity"]["case_id"] = "CASE_4_FIVE_HOLE"
        r_c4["fracture_connectivity"] = {"connectivity_method": "ligament_graph", "ligaments": {"h3-h4": True}}
        res_c4 = gate_r.evaluate_shared_acceptance_gate_v2_resolved(r_c4)
        self.assertEqual(res_c4["verdict"], "REJECT")
        self.assertIn("FRACTURE_CONNECTIVITY_FAIL", {i["category"] for i in res_c4["issues"]})

    def test_fix13_physical_meshes_c1_c2_c4_and_irr_certify(self):
        # Verify FIX-13 on authentic Case 1, Case 2, and Case 4 meshes!
        b_dir = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\c68035a0-28a0-48d2-8d91-20afbb6718b2\scratch\extracted_bundles")
        c1_inp = REPO_ROOT / "models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_COARSE_PHYS.inp"
        c2_inp = REPO_ROOT / "models/pandey_kumar_mode1/292_method_c_case2/PK_METHOD_C_CASE2_COARSE_PHYS.inp"
        c4_inp = REPO_ROOT / "models/pandey_kumar_mode1/213_f1720_coarse_coupled/PK_F1720_COARSE_COUPLED.inp"

        for spec, inp_p in [(sba.CASE1_SPEC, c1_inp), (sba.CASE2_SPEC, c2_inp), (sba.CASE4_SPEC, c4_inp)]:
            m = sba.load_physical_mesh(inp_p)
            nodes, quads, tris = m["nodes"], m["quads"], m["tris"]
            # Synthetic causal smooth damage & displacement field inside valid [0, 1] on physical nodes
            # (for Case 1 & 2 keep slit flanks continuous inside upper/lower independently, max d >= 0.5 near tip)
            d_n = {}
            u_n = {}
            lb_n = {}
            for nid, (x, y) in nodes.items():
                if spec.case_id in ("Case 1", "Case 2"):
                    r2 = (x - 0.55) ** 2 + (y - 0.5) ** 2
                    d_n[nid] = 0.85 * pow(2.718281828, -r2 / (2 * 0.04 ** 2))
                    lb_n[nid] = d_n[nid]
                    # Slit-separated realistic opening u2 ~ +0.0045 on y>=0.5, -0.0045 on y<0.5 for x<=0.5
                    sign = 1.0 if y >= 0.5 - 1e-7 else -1.0
                    u_n[nid] = (0.001 * x, 0.0045 * y + (0.002 * sign * max(0.0, 0.5 - x)))
                else:
                    # Case 4 h3-h4 zone
                    r2 = (x - 0.66) ** 2 + (y - 0.52) ** 2
                    d_n[nid] = 0.60 * pow(2.718281828, -r2 / (2 * 0.05 ** 2))
                    lb_n[nid] = d_n[nid]
                    u_n[nid] = (0.0005 * x, 0.0055 * y)

            h_gp = {}
            for eid, conn in quads.items():
                for k in range(1, 5):
                    h_gp[(eid, k)] = 2.0 * max(d_n[n] for n in conn)
            for eid, conn in tris.items():
                h_gp[(eid, 1)] = 2.0 * max(d_n[n] for n in conn)

            top_nids = {n for n, (x, y) in nodes.items() if abs(y - 1.0) < 1e-7}
            bot_nids = {n for n, (x, y) in nodes.items() if abs(y - 0.0) < 1e-7}
            pin_nids = {n for n, (x, y) in nodes.items() if abs(x) < 1e-7 and abs(y) < 1e-7}

            marked = refiner.select_causal_refinement_eids(
                nodes, quads, tris, d_n, h_gp, d_thresh=0.20, halo_rings=1
            )
            self.assertGreater(len(marked), 10)

            res = refiner.refine_donor_space_conforming_2to1(
                nodes, quads, tris, marked, d_n, u_n, lb_n, h_gp,
                top_nids=top_nids, bottom_nids=bot_nids, pin_nids=pin_nids,
                slit_y=spec.slit_y, slit_a0=spec.slit_a0,
            )
            st = res["stats"]
            self.assertGreater(st["receiver_elements"], st["donor_elements"])
            self.assertGreater(st["hanging_edge_ties"], 0)
            self.assertEqual(st["undercut_violations"], 0)
            self.assertLess(st["max_prolongation_u_err_mm"], 1e-13)
            self.assertLess(st["max_prolongation_d_err"], 1e-13)
            self.assertGreater(st["min_child_area_mm2"], 0.0)
            cert_full = refiner.certify_hierarchical_continuum_preservation(nodes, quads, tris, d_n, res, tol=1.0e-7)
            self.assertEqual(cert_full["status"], "CERTIFIED")
            self.assertEqual(cert_full["failed_area_mm2"], 0.0)
            self.assertEqual(cert_full["unresolved_area_mm2"], 0.0)
            self.assertAlmostEqual(cert_full["certified_area_fraction"], 1.0, places=12)

        # Independent continuum check via Agent 1's irr_certify on unrefined pairs + exact parent-child certifier on all pairs
        p_nodes = {
            1: (0.0, 0.0), 2: (0.5, 0.0), 3: (1.0, 0.0),
            4: (0.0, 0.5), 5: (0.5, 0.5), 6: (1.0, 0.5),
            7: (0.0, 1.0), 8: (0.5, 1.0), 9: (1.0, 1.0),
        }
        p_quads = {1: [1, 2, 5, 4], 2: [2, 3, 6, 5]}
        p_tris = {3: [4, 5, 8], 4: [4, 8, 7], 5: [5, 6, 9], 6: [5, 9, 8]}
        p_d = {1: 0.9, 2: 0.8, 3: 0.2, 4: 0.7, 5: 0.6, 6: 0.1, 7: 0.3, 8: 0.4, 9: 0.05}
        p_u = {n: (0.001 * x, 0.005 * y) for n, (x, y) in p_nodes.items()}
        p_h = {}
        for e in p_quads:
            for k in range(1, 5):
                p_h[(e, k)] = 1.5
        for e in p_tris:
            p_h[(e, 1)] = 0.8
        ref = refiner.refine_donor_space_conforming_2to1(
            p_nodes, p_quads, p_tris, {1, 3}, p_d, p_u, p_d, p_h, slit_y=None, slit_a0=-1.0
        )
        # Verify 100% pass via exact difference-space certifier AND zero certified failures via Agent 1 irr_certify
        cert_patch = refiner.certify_hierarchical_continuum_preservation(p_nodes, p_quads, p_tris, p_d, ref, tol=1.0e-7)
        self.assertEqual(cert_patch["status"], "CERTIFIED")
        self.assertLess(cert_patch["max_abs_delta_d"], 1.0e-13)
        don_m = {"nodes": p_nodes, "quads": p_quads, "tris": p_tris}
        rec_m = {"nodes": ref["nodes"], "quads": ref["quads"], "tris": ref["tris"]}
        limits = {
            "max_subdivision_depth": 8,
            "max_leaves_per_pair": 512,
            "max_total_leaves_per_case": 50000,
            "max_wall_clock_seconds_per_case": 30.0,
        }
        summary, witnesses, _ = irr_certify.certify_case(
            rec_m, ref["lb_by_nid"], don_m, p_d, limits, "FIX13_MIXED_Q4_T3_PATCH", verbose=False
        )
        self.assertEqual(summary["area_CERTIFIED_FAIL_mm2"], 0.0, witnesses[:3])
        self.assertAlmostEqual(summary["area_pass_fraction"], 0.75, places=12)


if __name__ == "__main__":
    unittest.main(verbosity=2)
