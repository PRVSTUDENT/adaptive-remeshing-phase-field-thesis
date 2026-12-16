# -*- coding: utf-8 -*-
"""
Comprehensive Lane B unit & physical mesh verification tests covering:
  - All 18 adapted V2 fixtures (zero threshold changes).
  - CBV2-BLOCK-01..05 and G0-R01..R03, G0-R09 negative & positive regressions in
    shared_acceptance_gate_v2_resolved (including real physical mesh & PK_EXP5_PATCH_EQ_Q1.inp verification).
  - CBV2-BLOCK-06..07 and G0-R04 in donor_space_refiner_v2 (plus Case 1, Case 2, Five-Hole Diagnostic meshes).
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
TMP_SCRATCH = Path(
    r"C:\Users\pruth\.gemini\antigravity-cli\brain\c68035a0-28a0-48d2-8d91-20afbb6718b2\scratch\lane_b_test_tmp"
)

for p in (str(V2_RES_DIR), str(V2_OLD_DIR), str(V1_REG_DIR)):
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


def _make_conforming_tri_mesh(n_tris: int, n_holes=None):
    """Build an authentic conforming T3 strip with zero T-junctions and exact n_tris GPs."""
    nodes = {}
    tris = {}
    for i in range(max(1, n_tris)):
        x0 = float(i)
        n1, n2, n3 = 3 * i + 1, 3 * i + 2, 3 * i + 3
        if i == 0:
            nodes[1] = [0.0, 0.0]
            nodes[2] = [1.0, 0.0]
            nodes[3] = [0.0, 1.0]
            tris[1] = [1, 2, 3]
        else:
            # Share diagonal/vertical edges cleanly using adjacent grid nodes
            pass
    # Build clean grid triangulation on [0, k] x [0, 1] with odd/even triangles
    nodes = {}
    tris = {}
    ncols = (n_tris + 1) // 2 + 1
    nid = 1
    bot_n, top_n = [], []
    for c in range(ncols):
        nodes[nid] = [float(c), 0.0]
        bot_n.append(nid)
        nid += 1
        nodes[nid] = [float(c), 1.0]
        top_n.append(nid)
        nid += 1
    eid = 1
    for c in range(ncols - 1):
        tris[eid] = [bot_n[c], bot_n[c + 1], top_n[c]]
        eid += 1
        if eid <= n_tris:
            tris[eid] = [bot_n[c + 1], top_n[c + 1], top_n[c]]
            eid += 1
    mesh = {"nodes": {str(k): v for k, v in nodes.items()}, "quads": {}, "tris": {str(k): v for k, v in tris.items()}, "equations": []}
    if n_holes is not None:
        mesh["n_holes"] = n_holes
    gp_ids = [f"e{e}_gp1" for e in sorted(tris)]
    return mesh, gp_ids


def _make_nonconforming_q4_mesh():
    """Build an authentic 2:1 nonconforming 5-Q4 patch (20 GPs, 1 interior hanging node 7 on (2,3) -> 3 equations)."""
    nodes = {
        1: [0.0, 0.0], 2: [0.5, 0.0], 3: [0.5, 1.0], 4: [0.0, 1.0],
        5: [1.0, 0.0], 6: [1.0, 1.0],
        7: [0.5, 0.5], 8: [0.25, 0.0], 9: [0.25, 1.0], 10: [0.0, 0.5], 11: [0.25, 0.5],
        999999: [0.5, 1.0],  # RP excluded cleanly
    }
    quads = {
        1: [1, 8, 11, 10],
        2: [8, 2, 7, 11],
        3: [10, 11, 9, 4],
        4: [11, 7, 3, 9],
        5: [2, 5, 6, 3],
    }
    equations = [
        {"mid": 7, "a": 2, "b": 3, "dof": 1, "w_mid": 1.0, "w_a": -0.5, "w_b": -0.5},
        {"mid": 7, "a": 2, "b": 3, "dof": 2, "w_mid": 1.0, "w_a": -0.5, "w_b": -0.5},
        {"mid": 7, "a": 2, "b": 3, "dof": 3, "w_mid": 1.0, "w_a": -0.5, "w_b": -0.5},
    ]
    mesh = {
        "nodes": {str(k): v for k, v in nodes.items()},
        "quads": {str(k): v for k, v in quads.items()},
        "tris": {},
        "equations": equations,
    }
    gp_ids = [f"e{e}_gp{k}" for e in sorted(quads) for k in range(1, 5)]
    return mesh, gp_ids


def _adapt_for_resolved(record, art_dir: Path, strict_sec6: bool = True, mesh_mode: str = "conforming"):
    """Adapt a V2 fixture to strict G0-R01..R03 & G0-R09 physical mesh verification."""
    r = copy.deepcopy(record)
    r["schema"] = "METHOD_C_ACCEPTANCE_EVIDENCE_V2_RESOLVED"
    art_files = {}

    df = r.get("damage_field")
    bounds = (df or {}).get("bounds") if isinstance(df, dict) else None
    pw = (df or {}).get("pointwise") if isinstance(df, dict) else None

    if mesh_mode == "nonconforming":
        mesh_obj, gp_ids = _make_nonconforming_q4_mesh()
        hanging_count = 3
        has_hang = True
        if isinstance(pw, dict):
            pairs = [{"id": gid, "donor": 0.2, "receiver": 0.25} for gid in gp_ids]
            pw["pairs"] = pairs
            pw["n_pairs"] = len(pairs)
            pw["expected_mesh_pair_count"] = len(pairs)
            pw["expected_pair_ids"] = list(gp_ids)
            pw["min_delta_d"] = 0.05
    else:
        n_target = 1
        if isinstance(pw, dict):
            if isinstance(pw.get("n_pairs"), int) and pw["n_pairs"] > 0:
                n_target = min(pw["n_pairs"], 4)
            elif isinstance(pw.get("pairs"), list) and pw["pairs"]:
                n_target = len(pw["pairs"])
        mesh_obj, gp_ids = _make_conforming_tri_mesh(n_target)
        hanging_count = 0
        has_hang = False
        if isinstance(pw, dict):
            if isinstance(pw.get("min_delta_d"), (int, float)):
                md = float(pw["min_delta_d"])
                pairs = [{"id": gp_ids[0], "donor": 0.0, "receiver": md}]
                for gid in gp_ids[1:]:
                    pairs.append({"id": gid, "donor": 0.1, "receiver": 0.1})
                pw["pairs"] = pairs
                pw["n_pairs"] = len(pairs)
                pw["expected_mesh_pair_count"] = len(pairs)
                pw["expected_pair_ids"] = list(gp_ids)
            elif isinstance(pw.get("pairs"), list):
                for idx_p, item in enumerate(pw["pairs"]):
                    if isinstance(item, dict):
                        item["id"] = gp_ids[idx_p]
                if "expected_mesh_pair_count" not in pw:
                    pw["expected_mesh_pair_count"] = pw.get("n_pairs") if isinstance(pw.get("n_pairs"), int) else len(pw["pairs"])
                pw["expected_pair_ids"] = list(gp_ids[:len(pw["pairs"])])

    donor_b = b"donor-field-canonical"
    (art_dir / "donor.bin").write_bytes(donor_b)
    art_files["donor"] = (str(art_dir / "donor.bin"), sha_bytes(donor_b))
    for nm in ("dmesh", "src", "uel"):
        p = art_dir / f"{nm}.bin"
        b = f"{nm}-bytes".encode("utf-8")
        p.write_bytes(b)
        art_files[nm] = (str(p), sha_bytes(b))

    art_files["rmesh"] = _write_json_art(art_dir, "rmesh", mesh_obj)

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
            hanging_equation_count=hanging_count,
        )
        art_files["sec6_eq"] = _write_json_art(art_dir, "sec6_eq", eq_obj)
        r["equilibrium"] = {
            "phase_stationarity_inf": 1e-10, "mech_free_dof_inf": 1e-11, "dirichlet_rf_inf": 1e-11,
            "rp_coupling_inf": 1e-11, "has_hanging_nodes": has_hang, "mpc_kinematic_inf": 1e-14,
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


def _swap_receiver_mesh(rec: dict, out_dir: Path, name: str, mesh_path: Path, mesh_sha: str, eq_hang_count: int = 0):
    rec["identity"]["receiver_mesh_artifact_path"] = str(mesh_path)
    rec["identity"]["receiver_mesh_sha256"] = mesh_sha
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
        def _upd(o, _s=mesh_sha, _hc=eq_hang_count, _sec=sec):
            o["receiver_mesh_sha256"] = _s
            if _sec == "equilibrium":
                o["hanging_equation_count"] = _hc
        _rewrite_payload(rec, sec, ak, sk, out_dir, f"{name}_{sec}", _upd)


class TestLaneBGateAndRefiner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if TMP_SCRATCH.exists():
            import shutil
            shutil.rmtree(TMP_SCRATCH)
        TMP_SCRATCH.mkdir(parents=True, exist_ok=True)

    def test_gate_v2_fixtures_plus_g0_r01_to_r03_and_r09_regressions(self):
        fixtures = fx_v2.build_fixtures()
        self.assertEqual(len(fixtures), 18)
        for name, raw in fixtures.items():
            adir = TMP_SCRATCH / name
            adir.mkdir(parents=True, exist_ok=True)
            exp_verdict, _ = fx_v2.FIXTURE_EXPECTATIONS[name]
            rec = _adapt_for_resolved(raw, adir, strict_sec6=True, mesh_mode="conforming")
            if "placeholder_hash" in name:
                rec["history_provenance"]["committed_checkpoint_sha256"] = "0" * 64
            res = gate_r.evaluate_shared_acceptance_gate_v2_resolved(rec)
            self.assertEqual(res["verdict"], exp_verdict, (name, res["issues"]))

        # Valid single-level nonconforming Q4 mesh PASS + all 7 G0-R09 adversarial tests
        nc_dir = TMP_SCRATCH / "nc_base"
        nc_dir.mkdir(parents=True, exist_ok=True)
        nc_base = _adapt_for_resolved(fixtures["valid_control"], nc_dir, strict_sec6=True, mesh_mode="nonconforming")
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(nc_base)["verdict"], "PASS")

        # Real Abaqus G0 PK_EXP5_PATCH_EQ_Q1.inp passes full physical GP & 6-MPC reconstruction (RP 999999 excluded!)
        g0_inp = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_hanging_patch_q1/dc/PK_EXP5_PATCH_EQ_Q1.inp"
        g0_meta = gate_r._reconstruct_physical_mesh_and_mpcs(str(g0_inp))
        self.assertTrue(g0_meta["known"])
        self.assertEqual(g0_meta["gp_count"], 40)
        self.assertEqual(g0_meta["hanging_equation_count"], 6)
        self.assertEqual(g0_meta["mpc_errors"], [], g0_meta["mpc_errors"])

        def assert_rejects(base_rec, mut_fn, expected_cat=None):
            cand = copy.deepcopy(base_rec)
            mut_fn(cand)
            res = gate_r.evaluate_shared_acceptance_gate_v2_resolved(cand)
            self.assertEqual(res["verdict"], "REJECT", res["issues"])
            if expected_cat:
                self.assertIn(expected_cat, {i["category"] for i in res["issues"]}, res["issues"])

        # G0-R09 required adversarial tests on nonconforming mesh:
        nc_mesh_src = json.loads(Path(nc_base["identity"]["receiver_mesh_artifact_path"]).read_text(encoding="utf-8"))

        # 1. Nonconforming physical mesh with all hanging EQUATION records removed -> REJECT
        def mut_no_eq(r):
            bad_m = copy.deepcopy(nc_mesh_src)
            bad_m["equations"] = []
            mp, ms = _write_json_art(nc_dir, "m_no_eq", bad_m)
            _swap_receiver_mesh(r, nc_dir, "noeq", Path(mp), ms, eq_hang_count=3)
        assert_rejects(nc_base, mut_no_eq, "EQUILIBRIUM_GATE_FAIL")

        # 2. Nonconforming physical mesh accompanied by false zero-hanging-node metadata -> REJECT
        def mut_false_nohang(r):
            r["equilibrium"]["has_hanging_nodes"] = False
        assert_rejects(nc_base, mut_false_nohang, "EQUILIBRIUM_GATE_FAIL")

        # 3. Correct GP count with wrong element or integration-point identities -> REJECT
        def mut_wrong_gp_ids(r):
            pairs = r["damage_field"]["pointwise"]["pairs"]
            bad_ids = [f"wrong_{i}" for i in range(len(pairs))]
            for p, nid in zip(pairs, bad_ids):
                p["id"] = nid
            r["damage_field"]["pointwise"]["expected_pair_ids"] = bad_ids
        assert_rejects(nc_base, mut_wrong_gp_ids, "POINTWISE_INVENTORY_MISMATCH")

        # 4. Correct count with duplicated or omitted material-point identities -> REJECT
        def mut_dup_gp_ids(r):
            pairs = r["damage_field"]["pointwise"]["pairs"]
            pairs[1]["id"] = pairs[0]["id"]
        assert_rejects(nc_base, mut_dup_gp_ids, "DUPLICATE_PAIR_ID")

        # 5. Missing phase-field DOF-3 constraint at a genuine hanging node -> REJECT
        def mut_missing_dof3(r):
            bad_m = copy.deepcopy(nc_mesh_src)
            bad_m["equations"] = [e for e in bad_m["equations"] if e["dof"] != 3]
            mp, ms = _write_json_art(nc_dir, "m_nodof3", bad_m)
            _swap_receiver_mesh(r, nc_dir, "nodof3", Path(mp), ms, eq_hang_count=3)
        assert_rejects(nc_base, mut_missing_dof3, "EQUILIBRIUM_GATE_FAIL")

        # 6. Incorrect hanging-node interpolation coefficient or endpoint identity -> REJECT
        def mut_bad_coeff(r):
            bad_m = copy.deepcopy(nc_mesh_src)
            bad_m["equations"][0]["w_a"] = -0.25
            bad_m["equations"][0]["w_b"] = -0.75
            mp, ms = _write_json_art(nc_dir, "m_badcoef", bad_m)
            _swap_receiver_mesh(r, nc_dir, "badcoef", Path(mp), ms, eq_hang_count=3)
        assert_rejects(nc_base, mut_bad_coeff, "EQUILIBRIUM_GATE_FAIL")

        # 7. Summary-only JSON mesh without connectivity fails closed -> REJECT
        def mut_summary_only_mesh(r):
            mp, ms = _write_json_art(nc_dir, "m_summary_only", {"expected_pair_ids": [p["id"] for p in r["damage_field"]["pointwise"]["pairs"]], "hanging_edge_ties": 3})
            _swap_receiver_mesh(r, nc_dir, "sumonly", Path(mp), ms, eq_hang_count=3)
        assert_rejects(nc_base, mut_summary_only_mesh, "UNAUTHENTICATED_EVIDENCE")

        # G0-R09A: Non-finite MPC weights (NaN, +Inf, -Inf) and non-finite coordinates fail closed
        for label, bad_w in [("nan", float("nan")), ("pinf", float("inf")), ("ninf", float("-inf"))]:
            def _mut_nonfinite_eq(r, _w=bad_w, _lbl=label):
                bad_m = copy.deepcopy(nc_mesh_src)
                bad_m["equations"][0]["w_a"] = _w
                raw_txt = json.dumps(bad_m, indent=2)
                mp_p = nc_dir / f"m_nonfin_{_lbl}.json"
                mp_p.write_text(raw_txt, encoding="utf-8")
                ms = hashlib.sha256(mp_p.read_bytes()).hexdigest()
                _swap_receiver_mesh(r, nc_dir, f"nonfin_{_lbl}", mp_p, ms, eq_hang_count=3)
            assert_rejects(nc_base, _mut_nonfinite_eq, "EQUILIBRIUM_GATE_FAIL")

        def _mut_nonfinite_node(r):
            bad_m = copy.deepcopy(nc_mesh_src)
            first_nid = sorted(bad_m["nodes"].keys())[0]
            bad_m["nodes"][first_nid] = [float("nan"), 0.0]
            mp_p = nc_dir / "m_nonfin_node.json"
            mp_p.write_text(json.dumps(bad_m, indent=2), encoding="utf-8")
            ms = hashlib.sha256(mp_p.read_bytes()).hexdigest()
            _swap_receiver_mesh(r, nc_dir, "nonfin_node", mp_p, ms, eq_hang_count=3)
        assert_rejects(nc_base, _mut_nonfinite_node, "UNAUTHENTICATED_EVIDENCE")

        g0_inp_raw = g0_inp.read_text(encoding="utf-8")
        self.assertIn("4, 1, -0.5", g0_inp_raw)
        for tag, bad_str in [("nan", "NaN"), ("pinf", "Inf"), ("ninf", "-Inf")]:
            bad_inp = nc_dir / f"bad_eq_{tag}.inp"
            bad_inp.write_text(
                g0_inp_raw.replace("4, 1, -0.5", f"4, 1, {bad_str}", 1),
                encoding="utf-8",
            )
            bm = gate_r._reconstruct_physical_mesh_and_mpcs(str(bad_inp))
            self.assertGreater(len(bm["mpc_errors"]), 0, (tag, bm))

        self.assertIn("1, 0.0000000000e+00, 0.0000000000e+00", g0_inp_raw)
        bad_node_inp = nc_dir / "bad_node_nan.inp"
        bad_node_inp.write_text(
            g0_inp_raw.replace("1, 0.0000000000e+00, 0.0000000000e+00", "1, NaN, 0.0000000000e+00", 1),
            encoding="utf-8",
        )
        bnm = gate_r._reconstruct_physical_mesh_and_mpcs(str(bad_node_inp))
        self.assertFalse(bnm["known"], bnm)

        # G0-R01..R03 negative tests:
        base_dir = TMP_SCRATCH / "neg_base"
        base_dir.mkdir(parents=True, exist_ok=True)
        base = _adapt_for_resolved(fixtures["valid_control"], base_dir, strict_sec6=True, mesh_mode="conforming")
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(base)["verdict"], "PASS")

        assert_rejects(base, lambda r: _rewrite_payload(r, "equilibrium", "evidence_artifact_path", "evidence_sha256", base_dir, "eq_mfail", lambda o: o.__setitem__("mech_free_dof_inf", 1e-4)), "PAYLOAD_MISMATCH")
        assert_rejects(base, lambda r: _rewrite_payload(r, "energy", "evidence_artifact_path", "evidence_sha256", base_dir, "en_nocase", lambda o: o.pop("case_id")), "IDENTITY_MISMATCH")
        assert_rejects(base, lambda r: _rewrite_payload(r, "equilibrium", "evidence_artifact_path", "evidence_sha256", base_dir, "eq_c99", lambda o: o.__setitem__("cycle_id", "C99")), "IDENTITY_MISMATCH")
        assert_rejects(base, lambda r: r["equilibrium"].__setitem__("mech_free_dof_inf", True), "EQUILIBRIUM_GATE_FAIL")
        assert_rejects(base, lambda r: r["equilibrium"].__setitem__("mech_free_dof_inf", "0.0"), "EQUILIBRIUM_GATE_FAIL")
        assert_rejects(base, lambda r: r["damage_field"].pop("irreversibility_budget"), "MISSING_EVIDENCE")

        # G0-R03: Separate Five-Hole Diagnostic vs Seven-Hole Thesis Case 4
        def _build_case_record(cdir: Path, cid: str, fc_record: dict, fc_payload: dict, n_holes: int, override_don_sha=None):
            cdir.mkdir(parents=True, exist_ok=True)
            rec = _adapt_for_resolved(fixtures["valid_control"], cdir, strict_sec6=True, mesh_mode="conforming")
            rec["identity"]["case_id"] = cid
            mesh_m, _ = _make_conforming_tri_mesh(len(rec["damage_field"]["pointwise"]["pairs"]), n_holes=n_holes)
            rm_p, rm_s = _write_json_art(cdir, "rmesh_custom", mesh_m)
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
                    lambda o, _cid=cid, _r=rm_s, _d=rec["identity"]["donor_mesh_sha256"]: o.update({"case_id": _cid, "receiver_mesh_sha256": _r, "donor_mesh_sha256": _d}),
                )
            full_fc_p = {
                "case_id": cid, "cycle_id": "C01", "step": 1, "increment": 1,
                "donor_mesh_sha256": rec["identity"]["donor_mesh_sha256"],
                "receiver_mesh_sha256": rm_s,
            }
            full_fc_p.update(fc_payload)
            fc_ap, fc_as = _write_json_art(cdir, "fc_custom", full_fc_p)
            rec["fracture_connectivity"] = dict(fc_record, evidence_artifact_path=fc_ap, evidence_sha256=fc_as)
            return rec

        c5h_ok = _build_case_record(
            TMP_SCRATCH / "c5h_ok", "CASE4_FIVEHOLE_DIAGNOSTIC",
            {"connectivity_method": "ligament_graph", "operation_scope": "INTERMEDIATE_TRANSITION",
             "n_holes": 5, "ligaments": {"h1-h2": "INTACT", "h2-h3": "SEVERED", "h3-h4": "SEVERED", "h4-h5": "SEVERED"}},
            {"connectivity_method": "ligament_graph", "operation_scope": "INTERMEDIATE_TRANSITION",
             "n_holes": 5, "ligaments": {"h1-h2": "INTACT", "h2-h3": "SEVERED", "h3-h4": "SEVERED", "h4-h5": "SEVERED"}},
            n_holes=5,
        )
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(c5h_ok)["verdict"], "PASS")

        full_7h_graph = {e: "SEVERED" for e in gate_r.SEVENHOLE_REQUIRED_EDGES}
        c7h_ok = _build_case_record(
            TMP_SCRATCH / "c7h_ok", "CASE4",
            {"connectivity_method": "ligament_graph", "operation_scope": "COMPLETE_FRACTURE",
             "n_holes": 7, "ligament_graph": full_7h_graph},
            {"connectivity_method": "ligament_graph", "operation_scope": "COMPLETE_FRACTURE",
             "n_holes": 7, "ligament_graph": full_7h_graph},
            n_holes=7,
        )
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(c7h_ok)["verdict"], "PASS")

        c7h_5h_sha = _build_case_record(
            TMP_SCRATCH / "c7h_5h_sha", "CASE4",
            {"connectivity_method": "ligament_graph", "operation_scope": "COMPLETE_FRACTURE",
             "n_holes": 7, "ligament_graph": full_7h_graph},
            {"connectivity_method": "ligament_graph", "operation_scope": "COMPLETE_FRACTURE",
             "n_holes": 7, "ligament_graph": full_7h_graph},
            n_holes=7, override_don_sha=gate_r.FIVEHOLE_DECK_SHA256,
        )
        self.assertEqual(gate_r.evaluate_shared_acceptance_gate_v2_resolved(c7h_5h_sha)["verdict"], "REJECT")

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

        for mut_h in [dict(p_h) for _ in range(1)]:
            mut_h.pop((1, 4))
            with self.assertRaises(ValueError):
                refiner.refine_donor_space_conforming_2to1(p_nodes, p_quads, p_tris, {1}, p_d, p_u, p_d, mut_h, elem_levels=p_lvl, slit_y=None)
        h_miss_t3 = dict(p_h)
        h_miss_t3.pop((3, 1))
        with self.assertRaises(ValueError):
            refiner.refine_donor_space_conforming_2to1(p_nodes, p_quads, p_tris, {1}, p_d, p_u, p_d, h_miss_t3, elem_levels=p_lvl, slit_y=None)
        with self.assertRaises(ValueError):
            refiner.refine_donor_space_conforming_2to1(ref["nodes"], ref["quads"], ref["tris"], {1}, ref["d_by_nid"], ref["u_by_nid"], ref["lb_by_nid"], ref["gp_h_by_elem"], elem_levels=None, slit_y=None)
        fake_lvl0 = {e: 0 for e in {**ref["quads"], **ref["tris"]}}
        with self.assertRaises(ValueError):
            refiner.refine_donor_space_conforming_2to1(ref["nodes"], ref["quads"], ref["tris"], {1}, ref["d_by_nid"], ref["u_by_nid"], ref["lb_by_nid"], ref["gp_h_by_elem"], elem_levels=fake_lvl0, slit_y=None)
        with self.assertRaises(NotImplementedError):
            refiner.refine_donor_space_conforming_2to1(ref["nodes"], ref["quads"], ref["tris"], {1}, ref["d_by_nid"], ref["u_by_nid"], ref["lb_by_nid"], ref["gp_h_by_elem"], elem_levels=ref["elem_levels"], slit_y=None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
