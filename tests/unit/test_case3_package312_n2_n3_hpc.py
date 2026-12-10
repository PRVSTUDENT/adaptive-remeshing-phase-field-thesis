# -*- coding: utf-8 -*-
"""Comprehensive verification and fail-closed negative-control suite for Package 312 R1."""

from __future__ import division, print_function

import csv
import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest

import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

PKG312_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc")
SRC_DIR = os.path.join(PKG312_DIR, "src")
N2_PKG_DIR = os.path.join(PKG312_DIR, "n2_package")
EVIDENCE_N1_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n1_imfd026_r1")


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _sha256_upper(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().upper()


def _solve_strip_free_equilibrium(sl_mod, nodes, quads, nsets, u2_val, h_prev_map, lb_override=None):
    """Compute exact mechanical & free-phase equilibrium (lam=0 => rd=0, phi=0) on a 3-Q4 strip."""
    props_mat = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
    phase_nids = sorted(n for n in nodes if n != 999999)
    u_by_nid = {}
    for nid, (x, y) in nodes.items():
        if nid == 999999 or y > 65.0:
            u_by_nid[nid] = [0.0, float(u2_val)]
        else:
            u_by_nid[nid] = [0.0, 0.0]

    ub1 = {n: 1.0 for n in phase_nids}
    lb_zero = {n: 0.0 for n in phase_nids}
    lam_zero = {n: 0.0 for n in phase_nids}

    # Assemble linear phase operator r_d(d) = A*d + c for fixed u and H_trial(u, h_prev)
    d_zero = {n: 0.0 for n in phase_nids}
    asm0 = sl_mod.assemble_combined_system_residuals_fast(
        nodes, quads, {}, props_mat, u_by_nid, d_zero, h_prev_map, lb_zero, ub1, lam_zero, pen_c=1.0
    )
    nid_to_idx = asm0["nid_to_idx"]
    p_idx = [nid_to_idx[n] for n in phase_nids]
    c_vec = asm0["r_d_phys"][p_idx].copy()
    k = len(phase_nids)
    a_mat = np.zeros((k, k), dtype=np.float64)
    for j, nj in enumerate(phase_nids):
        dj = dict(d_zero)
        dj[nj] = 1.0
        asm_j = sl_mod.assemble_combined_system_residuals_fast(
            nodes, quads, {}, props_mat, u_by_nid, dj, h_prev_map, lb_zero, ub1, lam_zero, pen_c=1.0
        )
        a_mat[:, j] = asm_j["r_d_phys"][p_idx] - c_vec
    d_sol = np.linalg.solve(a_mat, -c_vec)
    d_map = {n: float(d_sol[i]) for i, n in enumerate(phase_nids)}

    lb_use = lb_override if lb_override is not None else lb_zero
    if lb_override is not None:
        lb_arr = np.array([lb_use[n] for n in phase_nids], dtype=np.float64)
        d_p = np.maximum(d_sol.copy(), lb_arr)
        lam_p = -(a_mat @ d_p + c_vec)
        for _ in range(12):
            act_l = (lam_p + (d_p - lb_arr)) < 0.0
            act_u = ((lam_p - (1.0 - d_p)) > 0.0) & (~act_l)
            free = ~(act_l | act_u)
            dn = d_p.copy()
            dn[act_l] = lb_arr[act_l]
            dn[act_u] = 1.0
            fi = np.where(free)[0]
            if len(fi) > 0:
                rhs_f = -c_vec[fi] - (a_mat[np.ix_(fi, ~free)] @ dn[~free] if np.any(~free) else 0.0)
                dn[fi] = np.linalg.solve(a_mat[np.ix_(fi, fi)], rhs_f)
            ln = -(a_mat @ dn + c_vec)
            ln[free] = 0.0
            d_p, lam_p = dn, ln
        d_map = {n: float(d_p[i]) for i, n in enumerate(phase_nids)}
        lam_used = {n: float(lam_p[i]) for i, n in enumerate(phase_nids)}
    else:
        lam_used = dict(lam_zero)
    asm = sl_mod.assemble_combined_system_residuals_fast(
        nodes, quads, {}, props_mat, u_by_nid, d_map, h_prev_map, lb_use, ub1, lam_used, pen_c=1.0
    )
    r_u = asm["r_u_global"]
    rf_by_nid = {}
    for nid in sorted(nodes.keys()):
        if nid == 999999:
            rf_by_nid[nid] = (0.0, sum(float(r_u[2 * nid_to_idx[n] + 1]) for n in nsets["N_UPPER_HOLE"]))
        else:
            idx = nid_to_idx[nid]
            rf_by_nid[nid] = (float(r_u[2 * idx]), float(r_u[2 * idx + 1]))
    return {
        "u": u_by_nid,
        "rf": rf_by_nid,
        "d": d_map,
        "lam": lam_used,
        "h_trial": dict(asm["h_trial"]),
        "e_elas": float(asm["e_elas_total"]),
        "e_frac": float(asm["e_frac_total"]),
    }


def _write_strip_fixture(td, sl_mod, extra_steps=""):
    inp_p = os.path.join(td, "SYN_N2.inp")
    npz_p = os.path.join(td, "SYN_N2_transferred_state.npz")
    with open(inp_p, "w", encoding="utf-8") as f:
        f.write("""*HEADING
SYN_N2_3ELEM
*NODE, NSET=ALLNODES
1, 10.0, 58.5
2, 11.0, 58.5
3, 12.0, 58.5
4, 13.0, 58.5
5, 10.0, 70.0
6, 11.0, 70.0
7, 12.0, 70.0
8, 13.0, 70.0
999999, 11.5, 70.0
*NSET, NSET=N_LOWER_HOLE
1, 2, 3, 4
*NSET, NSET=N_UPPER_HOLE
5, 6, 7, 8
*NSET, NSET=N_RP
999999
*ELEMENT, TYPE=CPE4, ELSET=umatelem
1, 1, 2, 6, 5
2, 2, 3, 7, 6
3, 3, 4, 8, 7
*END STEP
""" + extra_steps)
    mesh = sl_mod.parse_case3_mesh_and_sets_from_inp(inp_p)
    nodes, quads, nsets = mesh["nodes"], mesh["quads"], mesh["nsets"]
    phase_nids = sorted([1, 2, 3, 4, 5, 6, 7, 8])
    gp_keys = sorted((e, g) for e in (1, 2, 3) for g in range(1, 5))
    u2_hold = 0.05753526875958086
    u2_adv = 0.06753526875958086
    h_init = {(e, g): (0.0044 if e == 1 else 0.0) for e, g in gp_keys}
    eq_hold = _solve_strip_free_equilibrium(sl_mod, nodes, quads, nsets, u2_hold, h_init)
    eq_adv = _solve_strip_free_equilibrium(sl_mod, nodes, quads, nsets, u2_adv, eq_hold["h_trial"])
    np.savez(
        npz_p,
        all_nids=np.array(sorted(nodes.keys()), dtype=np.int64),
        phase_nids=np.array(phase_nids, dtype=np.int64),
        u_mapped=np.zeros((9, 2), dtype=np.float64),
        d_mapped=np.zeros(8, dtype=np.float64),
        lb_mapped=np.zeros(8, dtype=np.float64),
        lam_init=np.zeros(8, dtype=np.float64),
        gp_eids=np.array([k[0] for k in gp_keys], dtype=np.int64),
        gp_kpts=np.array([k[1] for k in gp_keys], dtype=np.int64),
        h_mapped=np.array([h_init[k] for k in gp_keys], dtype=np.float64),
    )
    return inp_p, npz_p, nodes, quads, nsets, phase_nids, gp_keys, h_init, u2_hold, eq_hold, eq_adv


class TestPackage312R1MethodCCase3N2N3(unittest.TestCase):
    def test_n1_provenance_and_exact_55_seeds(self):
        prov_path = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_n1_c0_constr_imfd026_r1.json")
        self.assertTrue(os.path.isfile(prov_path))
        with open(prov_path, "r", encoding="utf-8") as f:
            prov = json.load(f)

        self.assertEqual(prov["experiment"], "N1_C0_CONSTR_ROTATION_CONTROL_R1")
        self.assertEqual(prov["reservation_id"], "RES-IMFD026-N1-SOLVE-20261208-003")
        self.assertFalse(prov["independent_n2_execution_authorized"])
        self.assertEqual(prov["cumulative_pbs_submissions_preserved"], 113)
        self.assertEqual(prov["uel_sha256"], "DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E")

        npz_path = os.path.join(EVIDENCE_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR_terminal_donor_state.npz")
        inp_path = os.path.join(EVIDENCE_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR.inp")
        seed_path = os.path.join(EVIDENCE_N1_DIR, "damage_seed_elements.json")
        self.assertEqual(_sha256_upper(npz_path), "0994689F1FB181345BBB12B29E642E42F67EADB56CA1FB15BB47DE949ED2483A")
        self.assertEqual(_sha256_upper(inp_path), "1401D3587ABFE3E7C139CEC2E0768CABF1A846E1B17BB3C052972F872A87CBA2")

        sl = _load_mod(
            "test_pkg312_r1_sl",
            os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "305_method_c_case3_stage_l_full_scale", "stage_l_full_scale.py"),
        )
        mesh = sl.parse_case3_mesh_and_sets_from_inp(inp_path)
        npz = np.load(npz_path)
        d_by_nid = {int(n): float(v) for n, v in zip(npz["phase_nids"], npz["d_term"])}

        computed_seeds = set()
        for eid, conn in list(mesh["quads"].items()) + list(mesh["tris"].items()):
            if max(d_by_nid[n] for n in conn) >= 0.5:
                computed_seeds.add(int(eid))

        with open(seed_path, "r", encoding="utf-8") as f:
            seed_json = json.load(f)
        self.assertEqual(len(computed_seeds), 55)
        self.assertEqual(computed_seeds, set(int(x) for x in seed_json["elements"]))

    def test_n2_f1852_conformal_mesh_and_gp_transfer_audit(self):
        audit_path = os.path.join(N2_PKG_DIR, "PK_C3_STAGE_N2_C1_CONSTR_transfer_and_deck_audit.json")
        with open(audit_path, "r", encoding="utf-8") as f:
            audit = json.load(f)

        rem = audit["f1852_causal_remeshing"]
        self.assertEqual(rem["indicator_type"], "F1852_MEASURED_DRIVER")
        self.assertEqual(rem["indicator_role"], "METHOD_C_DRIVER")
        self.assertEqual(rem["selected_driver"], "CONSTRUCTED_DAMAGE_ENVELOPE")
        self.assertEqual(rem["seed_core_elements_ge_05_count"], 55)
        self.assertGreater(rem["pass1_marked_elements_count"], 55)
        self.assertTrue(rem["mesh_changed_physically"])
        self.assertEqual(
            rem["donor_mesh_audit_M3_MESH_02"]["canonical_mesh_sha256"],
            "406050405F35FC2154BE6B0FC389C349ECB5168FF54C6D0AFB34600BB3366BC9",
        )
        self.assertEqual(
            rem["receiver_mesh_audit_M3_MESH_02"]["canonical_mesh_sha256"],
            "C4DA2F2E46EE62EFF6DA1EA78BDDD4661D10794385C28DD2CD27FD3AA76D9D53",
        )
        self.assertEqual(rem["donor_mesh_audit_M3_MESH_02"]["n_phys_elements"], 4671)
        self.assertEqual(rem["receiver_mesh_audit_M3_MESH_02"]["n_phys_elements"], 6360)
        self.assertLess(rem["core_h_max_mm"], 0.1425)
        self.assertGreater(rem["receiver_quality_summary"]["min_gp_detj"], 0.0)

        tm = audit["state_transfer_verification"]["transfer_manifest"]
        gp = tm["gp_transfer_audit"]
        self.assertEqual(gp["shared_engine_sha256"], "6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1")
        self.assertEqual(gp["n_total_gps"], 22392)
        self.assertEqual(gp["fallback_total_count"], 0)
        self.assertEqual(gp["gp_coverage_pct"], 100.0)
        self.assertTrue(tm["receiver_lb_exact_0_1"])
        self.assertTrue(tm["n2_transfer_gate_pass"])

        cp = tm["common_point_sampled_audit_L0_COMMONPOINT_01_03"]
        self.assertEqual(cp["total_unmatched_points"], 0)
        self.assertEqual(cp["base_audit"]["overall_violation_count"], 0)
        self.assertEqual(cp["donor_gauss_points"]["violation_count_below_neg_tol"], 0)
        self.assertGreaterEqual(cp["overall_min_diff_all_sets"], -1.0e-7)
        self.assertTrue(cp["sampled_irreversibility_pass"])

    def test_n2_receiver_deck_strict_and_state_npz(self):
        inp_path = os.path.join(N2_PKG_DIR, "PK_C3_STAGE_N2_C1_CONSTR.inp")
        npz_path = os.path.join(N2_PKG_DIR, "PK_C3_STAGE_N2_C1_CONSTR_transferred_state.npz")
        with open(inp_path, "r", encoding="utf-8") as f:
            txt = f.read()

        self.assertEqual(_sha256_upper(inp_path), "A576472F352402257CA1534CE7703E19575062906B4766C6EC2445405DA3440E")
        self.assertEqual(_sha256_upper(npz_path), "7E1AC46BBCDFC494B2C17F8BEC5F5182D93441059FFD1BAE8DF901829716FABF")
        self.assertEqual(txt.count("*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION"), 4)
        self.assertIn("1.0E-08, 1.0E-08, , , 1.0E-08, 1.0E-08, 1.0E-08, 1.0E-08", txt)
        self.assertIn("5.753526875958086e-02", txt)
        self.assertIn("6.753526875958085e-02", txt)

        z = np.load(npz_path)
        self.assertEqual(int(z["h_mapped"].shape[0]), 22392)
        self.assertGreaterEqual(float(np.min(z["h_mapped"])), 0.0)
        self.assertGreaterEqual(float(np.min(z["d_mapped"])), 0.0)
        self.assertLessEqual(float(np.max(z["d_mapped"])), 1.0)
        self.assertGreaterEqual(float(np.min(z["lb_mapped"])), 0.0)
        self.assertLessEqual(float(np.max(z["lb_mapped"])), 1.0)
        self.assertEqual(float(np.max(np.abs(z["lam_init"]))), 0.0)

    def test_n2_hpc_bundle_and_mode1_execution_gate_contracts(self):
        from scripts.hpc.mode1_execution_gate import reserve, validate_manifest

        manifest_path = os.path.join(N2_PKG_DIR, "M1_MC_C3_STAGE_N2_AUTHORIZATION.json")
        batch, manifest_key, files = validate_manifest(manifest_path)
        self.assertEqual(batch["adapter"], "mode1-case3-methodc-v1")
        self.assertEqual(batch["technical_stage"], "CASE3_METHOD_C_N2")
        self.assertEqual(batch["execution_entrypoint"], "scripts/hpc/Invoke-Mode1Execution.ps1")
        self.assertEqual(batch["execution_boundary_classification"], "BOUNDED_DIAGNOSTIC_COMBINED_SOLVE_WITH_RETROSPECTIVE_SCIENTIFIC_GATE")
        self.assertFalse(batch["automatic_retry"])
        self.assertEqual(batch["max_submissions"], 2)
        self.assertEqual(batch["historical_cumulative_pbs_submissions"], 116)
        self.assertEqual(batch["remote_run_dir"], "/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_n3_hpc")
        self.assertEqual(batch["jobs"][1]["depends_on"], ["M1_MC_C3_STAGE_N2_DC"])
        self.assertIn("n2_execution_guard.py", files)

        for pbs_name in ("submit_M1_MC_C3_STAGE_N2_DC.pbs", "submit_M1_MC_C3_STAGE_N2_SOLVE.pbs"):
            with open(os.path.join(N2_PKG_DIR, pbs_name), "r", encoding="utf-8") as f:
                pbs_txt = f.read()
            self.assertIn("#PBS -m abe", pbs_txt)
            self.assertIn("n2_execution_guard.py", pbs_txt)
            self.assertIn("run-watchdog", pbs_txt)
            self.assertIn("module load gcc/11.4.0 intel/2024.2.0 abaqus/2023", pbs_txt)
            self.assertIn("module load python/gcc/11.4.0/3.11.7", pbs_txt)
            # R3 Exit-88 fix: cd "${RUN_DIR}" MUST execute BEFORE pwd -P ^/home/ check!
            cd_pos = pbs_txt.index('cd "${RUN_DIR}"')
            pwd_pos = pbs_txt.index('if [[ "$(pwd -P)" =~ ^/home/ ]]')
            self.assertLess(cd_pos, pwd_pos, pbs_name)
            # R3 REV312-R2-S03: reject env-var override discrepancies with exit 72
            self.assertIn("exit 72", pbs_txt)
        with open(os.path.join(N2_PKG_DIR, "submit_M1_MC_C3_STAGE_N2_DC.pbs"), "r", encoding="utf-8") as f:
            self.assertIn("verify-datacheck", f.read())
        with open(os.path.join(N2_PKG_DIR, "submit_M1_MC_C3_STAGE_N2_SOLVE.pbs"), "r", encoding="utf-8") as f:
            stxt = f.read()
            self.assertIn("verify-solve-precondition", stxt)
            self.assertIn("--scientific-review-json", stxt)
            self.assertIn("--inactivity-s 7200", stxt)

        # Negative control: attempted duplicate submission blocked in mode1_execution_gate.reserve
        with tempfile.TemporaryDirectory() as td:
            root = os.path.join(td, "repo")
            pkg_rel = os.path.join("models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "n2_package")
            pkg_abs = os.path.join(root, pkg_rel)
            os.makedirs(pkg_abs, exist_ok=True)
            for fn in os.listdir(N2_PKG_DIR):
                src = os.path.join(N2_PKG_DIR, fn)
                if os.path.isfile(src):
                    with open(src, "rb") as sf, open(os.path.join(pkg_abs, fn), "wb") as df:
                        df.write(sf.read())
            coord = os.path.join(root, "project_coordination")
            os.makedirs(coord, exist_ok=True)
            sub_json = {manifest_key: {"M1_MC_C3_STAGE_N2_DC": {"pbs_job_id": "1499999.mmaster02", "command_sha256": batch["jobs"][0]["command_sha256"]}}}
            with open(os.path.join(coord, "MODE1_BATCH_SUBMISSIONS.json"), "w", encoding="utf-8") as f:
                json.dump(sub_json, f)
            from datetime import datetime, timezone
            from pathlib import Path
            ledger = {
                "version": 1,
                "batches": {
                    manifest_key: {
                        "manifest_path": os.path.join(pkg_abs, "M1_MC_C3_STAGE_N2_AUTHORIZATION.json"),
                        "attempts": {"M1_MC_C3_STAGE_N2_DC": 1},
                        "audit": [],
                        "preflight": {"checked_at": datetime.now(timezone.utc).isoformat(), "active_job_count": 0},
                    }
                },
            }
            with open(os.path.join(coord, "MODE1_EXECUTION_LEDGER.json"), "w", encoding="utf-8") as f:
                json.dump(ledger, f)
            with self.assertRaisesRegex(ValueError, "already submitted/reserved"):
                reserve(batch["jobs"][0]["command"], root=Path(root))

    def test_n2_execution_guard_negative_controls_and_watchdog(self):
        guard = _load_mod("test_pkg312_r1_guard", os.path.join(SRC_DIR, "n2_execution_guard.py"))
        with tempfile.TemporaryDirectory() as td:
            inp_p = os.path.join(td, "dc.inp")
            uel_p = os.path.join(td, "uel.for")
            dat_p = os.path.join(td, "dc.dat")
            msg_p = os.path.join(td, "dc.msg")
            out_p = os.path.join(td, "dc_stdout.log")
            rec_p = os.path.join(td, "dc_exec.json")
            rcpt_p = os.path.join(td, "N2_DATACHECK_RECEIPT.json")

            for p, txt in (
                (inp_p, "*HEADING\n"),
                (uel_p, "SUBROUTINE UEL()\n"),
                (dat_p, "ANALYSIS DATACHECK COMPLETE\n"),
                (msg_p, "For use by TU Bergakademie Freiberg\n"),
                (out_p, "Abaqus JOB PK_N2_DC COMPLETED\n"),
            ):
                with open(p, "w", encoding="utf-8") as f:
                    f.write(txt)

            inp_sha = guard.compute_sha256(inp_p)
            uel_sha = guard.compute_sha256(uel_p)
            man_sha = "A" * 64
            launch_ep = time.time() - 5.0
            with open(rec_p, "w", encoding="utf-8") as f:
                json.dump({
                    "reservation_id": "RES_DC_001",
                    "returncode": 0,
                    "launch_epoch": launch_ep,
                    "solver_process_exited": True,
                    "descendants_verified_dead": True,
                    "timed_out_reason": None,
                }, f)

            ok = guard.verify_hpc_datacheck_strict(
                "att1", "RES_DC_001", td, "PK_N2_DC", dat_p, msg_p, out_p, inp_p, uel_p, man_sha, rec_p, uel_sha, inp_sha,
                pbs_job_id="1499001.mmaster02",
            )
            self.assertTrue(ok["passed"], ok["reasons"])
            # REV312-R2-S02: empty pbs_job_id must fail datacheck receipt generation
            no_pbs = guard.verify_hpc_datacheck_strict(
                "att1", "RES_DC_001", td, "PK_N2_DC", dat_p, msg_p, out_p, inp_p, uel_p, man_sha, rec_p, uel_sha, inp_sha,
                pbs_job_id="",
            )
            self.assertFalse(no_pbs["passed"])
            self.assertTrue(any("pbs_job_id" in r for r in no_pbs["reasons"]))

            guard._atomic_write_json(rcpt_p, ok)
            rcpt_sha = guard.compute_sha256(rcpt_p)
            rev_p = os.path.join(td, "N2_DC_SCIENTIFIC_REVIEW.json")
            sbnd_p = os.path.join(td, "M1_MC_C3_SOLVE_BINDING.json")
            with open(rev_p, "w", encoding="utf-8") as rf:
                json.dump({
                    "scientific_review": "PASS",
                    "terminal_exit_status": 0,
                    "batch_manifest_sha256": man_sha,
                    "predecessor_reservation_id": "RES_DC_001",
                    "predecessor_pbs_job_id": "1499001.mmaster02",
                    "datacheck_receipt_sha256": rcpt_sha,
                }, rf)
            rev_sha = guard.compute_sha256(rev_p)
            with open(sbnd_p, "w", encoding="utf-8") as sbf:
                json.dump({
                    "solve_reservation_id": "RES_SOLVE_001",
                    "manifest_sha256": man_sha,
                    "expected_dc_reservation_id": "RES_DC_001",
                    "expected_dc_receipt_sha256": rcpt_sha,
                    "expected_dc_pbs_job_id": "1499001.mmaster02",
                    "expected_scientific_review_sha256": rev_sha,
                }, sbf)
            sol_ok = guard.verify_solve_precondition(
                rcpt_p, "PK_N2_DC", "RES_DC_001", man_sha, inp_p, uel_p, inp_sha, uel_sha,
                expected_dc_receipt_sha256=rcpt_sha, expected_dc_pbs_job_id="1499001.mmaster02",
                solve_binding_path=sbnd_p, scientific_review_path=rev_p,
            )
            self.assertTrue(sol_ok["authorized"], sol_ok["reasons"])
            # REV312-R2-S01: tampered staged scientific review fails SOLVE launch precondition
            with open(rev_p, "a", encoding="utf-8") as rf:
                rf.write(" ")
            self.assertFalse(guard.verify_solve_precondition(
                rcpt_p, "PK_N2_DC", "RES_DC_001", man_sha, inp_p, uel_p, inp_sha, uel_sha,
                solve_binding_path=sbnd_p, scientific_review_path=rev_p,
            )["authorized"])

            # Negative 1: Wrong reservation ID / empty / missing reservation ID (REV312-R1-B02)
            bad_res = guard.verify_solve_precondition(
                rcpt_p, "PK_N2_DC", "RES_OTHER", man_sha, inp_p, uel_p, inp_sha, uel_sha,
                expected_dc_receipt_sha256=rcpt_sha, expected_dc_pbs_job_id="1499001.mmaster02",
            )
            self.assertFalse(bad_res["authorized"])
            empty_res = guard.verify_solve_precondition(
                rcpt_p, "PK_N2_DC", "", man_sha, inp_p, uel_p, inp_sha, uel_sha,
                expected_dc_receipt_sha256=rcpt_sha, expected_dc_pbs_job_id="1499001.mmaster02",
            )
            self.assertFalse(empty_res["authorized"])
            self.assertTrue(any("expected_dc_reservation_id" in r for r in empty_res["reasons"]))

            # Negative 2: Wrong/empty PBS job ID, wrong receipt SHA, wrong manifest SHA, changed DAT after review
            self.assertFalse(guard.verify_solve_precondition(
                rcpt_p, "PK_N2_DC", "RES_DC_001", man_sha, inp_p, uel_p, inp_sha, uel_sha,
                expected_dc_receipt_sha256=rcpt_sha, expected_dc_pbs_job_id="",
            )["authorized"])
            self.assertFalse(guard.verify_solve_precondition(
                rcpt_p, "PK_N2_DC", "RES_DC_001", man_sha, inp_p, uel_p, inp_sha, uel_sha,
                expected_dc_receipt_sha256=rcpt_sha, expected_dc_pbs_job_id="1499002.mmaster02",
            )["authorized"])
            self.assertFalse(guard.verify_solve_precondition(
                rcpt_p, "PK_N2_DC", "RES_DC_001", man_sha, inp_p, uel_p, inp_sha, uel_sha,
                expected_dc_receipt_sha256="F" * 64, expected_dc_pbs_job_id="1499001.mmaster02",
            )["authorized"])
            bad_man = guard.verify_solve_precondition(
                rcpt_p, "PK_N2_DC", "RES_DC_001", "B" * 64, inp_p, uel_p, inp_sha, uel_sha,
                expected_dc_receipt_sha256=rcpt_sha, expected_dc_pbs_job_id="1499001.mmaster02",
            )
            self.assertFalse(bad_man["authorized"])
            with open(dat_p, "a", encoding="utf-8") as df:
                df.write("TAMPERED_AFTER_REVIEW\n")
            self.assertFalse(guard.verify_solve_precondition(
                rcpt_p, "PK_N2_DC", "RES_DC_001", man_sha, inp_p, uel_p, inp_sha, uel_sha,
                expected_dc_receipt_sha256=rcpt_sha, expected_dc_pbs_job_id="1499001.mmaster02",
            )["authorized"])
            with open(dat_p, "w", encoding="utf-8") as df:
                df.write("ANALYSIS DATACHECK COMPLETE\n")

            # Negative 3: Stale datacheck DAT artifact (mtime older than launch_epoch)
            old_t = launch_ep - 60.0
            os.utime(dat_p, (old_t, old_t))
            stale = guard.verify_hpc_datacheck_strict(
                "att1", "RES_DC_001", td, "PK_N2_DC", dat_p, msg_p, out_p, inp_p, uel_p, man_sha, rec_p, uel_sha, inp_sha,
                pbs_job_id="1499001.mmaster02",
            )
            self.assertFalse(stale["passed"])
            self.assertTrue(any("stale DAT" in r for r in stale["reasons"]))

            # Negative 4: Live inactivity watchdog terminates stalled child process group
            sta_idle = os.path.join(td, "idle.sta")
            with open(sta_idle, "w", encoding="utf-8") as f:
                f.write("      1     1   1     0     1     1  0.25 0.25 0.25\n")
            wd_rec = guard.monitor_hpc_command_with_unique_increment_watchdog(
                [sys.executable, "-c", "import time; time.sleep(10)"],
                td, os.path.join(td, "wd_stdout.log"), sta_path=sta_idle,
                inactivity_limit_s=0.25, total_wall_limit_s=5.0, poll_interval_s=0.05,
                exec_record_out=os.path.join(td, "wd_exec.json"), attempt_id="wd1", reservation_id="RES_WD",
            )
            self.assertTrue(wd_rec["process_tree_terminated"])
            self.assertTrue(wd_rec["descendants_verified_dead"])
            self.assertIn("INACTIVITY_EXCEEDED", wd_rec["timed_out_reason"])

    def test_evaluator_positive_control_and_10_negative_controls(self):
        ctrl_mod = _load_mod("test_pkg312_r1_ctrl", os.path.join(SRC_DIR, "hpc_controller.py"))
        sl = ctrl_mod.sl
        with tempfile.TemporaryDirectory() as td:
            inp_p, npz_p, nodes, quads, nsets, phase_nids, gp_keys, h_init, u2_hold, eq_hold, eq_adv = _write_strip_fixture(td, sl)

            u2_adv = u2_hold + 0.01
            # Verify test fixture geometry properties before asserting
            self.assertGreaterEqual(max(eq_hold["d"][n] for n in quads[1]), 0.5)
            self.assertLess(max(eq_hold["d"][n] for n in quads[3]), 0.5)
            self.assertGreaterEqual(max(eq_adv["d"][n] for n in quads[3]), 0.5)

            donor_rf2 = float(eq_hold["rf"][999999][1])

            def _build_run(
                rdir,
                sta_completed=True,
                hold_rf2_override=None,
                hold_lam_shift=0.0,
                hold_d_override=None,
                adv_d_override=None,
                adv_h_override=None,
                omit_hold_commit=False,
                duplicate_commit=False,
                drop_gp=False,
                nonfinite_h=False,
                extra_step3=False,
                out_of_order_sta=False,
                hold_u2_excursion=False,
                adv_u2_overshoot=False,
                extra_nonfinal_step2=False,
            ):
                os.makedirs(rdir, exist_ok=True)
                with open(os.path.join(rdir, "SYN_N2.sta"), "w", encoding="utf-8") as f:
                    f.write("Abaqus/Standard\n")
                    if out_of_order_sta:
                        f.write("      2     1   1     0     1     1  1.50       1.50       0.500\n")
                        f.write("      1     1   1     0     1     1  1.00       1.00       1.000\n")
                    else:
                        f.write("      1     1   1     0     1     1  0.50       0.50       0.500\n")
                        f.write("      1     2   1     0     1     1  1.00       1.00       1.000\n")
                        f.write("      2     1   1     0     1     1  1.50       1.50       0.500\n")
                        if extra_step3:
                            f.write("      3     1   1     0     1     1  2.00       2.00       0.500\n")
                    if sta_completed:
                        f.write(" THE ANALYSIS HAS COMPLETED SUCCESSFULLY\n")

                dh = dict(eq_hold["d"])
                if hold_d_override:
                    dh.update(hold_d_override)
                da = dict(adv_d_override if adv_d_override is not None else eq_adv["d"])
                ha = dict(adv_h_override if adv_h_override is not None else eq_adv["h_trial"])
                u2_adv_use = (u2_adv + 0.005) if adv_u2_overshoot else u2_adv
                eq_adv_use = _solve_strip_free_equilibrium(sl, nodes, quads, nsets, u2_adv_use, eq_hold["h_trial"]) if adv_u2_overshoot else eq_adv
                if adv_u2_overshoot:
                    da = dict(eq_adv_use["d"])
                    ha = dict(eq_adv_use["h_trial"])

                eh_ex = _solve_strip_free_equilibrium(sl, nodes, quads, nsets, u2_hold + 0.002, h_init) if hold_u2_excursion else eq_hold

                with open(os.path.join(rdir, "uel_energy_balance.csv"), "w", encoding="utf-8", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["Step", "Increment", "TotalTime", "StepTime", "E_elastic_kNmm", "E_fracture_kNmm", "E_total_kNmm"])
                    w.writerow([1, 1, 0.5, 0.5, eh_ex["e_elas"], eh_ex["e_frac"], eh_ex["e_elas"] + eh_ex["e_frac"]])
                    w.writerow([1, 2, 1.0, 1.0, eq_hold["e_elas"], eq_hold["e_frac"], eq_hold["e_elas"] + eq_hold["e_frac"]])
                    w.writerow([2, 1, 1.5, 0.5, eq_adv_use["e_elas"], eq_adv_use["e_frac"], eq_adv_use["e_elas"] + eq_adv_use["e_frac"]])
                    if extra_step3:
                        w.writerow([3, 1, 2.0, 0.5, eq_adv_use["e_elas"], eq_adv_use["e_frac"], eq_adv_use["e_elas"] + eq_adv_use["e_frac"]])

                with open(os.path.join(rdir, "uel_rollback_snapshots.csv"), "w", encoding="utf-8", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["Event", "Step", "Increment", "Attempt", "Rollback", "Kind", "Idx1", "Idx2", "Val1", "Val2", "Val3", "Val4", "Val5", "Val6"])
                    seq_states = [
                        (1, 1, eh_ex["d"] if hold_u2_excursion else dh, eh_ex, eh_ex["h_trial"]),
                        (1, 2, dh, eq_hold, eq_hold["h_trial"]),
                        (2, 1, da, eq_adv_use, ha),
                    ]
                    if extra_step3:
                        seq_states.append((3, 1, da, eq_adv_use, ha))
                    for stp, inc_n, dmap, eq, hmap in seq_states:
                        if stp == 1 and omit_hold_commit:
                            continue
                        for idx_n, nid in enumerate(phase_nids, start=1):
                            lamv = eq["lam"][nid] + (hold_lam_shift if stp == 1 else 0.0)
                            row = ["LOP2_COMMIT", stp, inc_n, 1, 0, "NODE", idx_n, nid, dmap[nid], dmap[nid], dmap[nid], 1.0, lamv, lamv]
                            w.writerow(row)
                            if duplicate_commit and stp == 1 and inc_n == 1 and nid == 1:
                                w.writerow(row)
                        for idx_g, gk in enumerate(gp_keys):
                            if drop_gp and stp == 1 and idx_g == 0:
                                continue
                            hv = float("nan") if (nonfinite_h and stp == 2 and idx_g == 0) else hmap[gk]
                            w.writerow(["LOP2_COMMIT", stp, inc_n, 1, 0, "GP", gk[0], gk[1], hv, hv, 0.0, 0.0, 0.0, 0.0])

                def _fil_entry(stp, inc_n, eq, dmap, rf_ov=None, lam_sh=0.0):
                    u_rec = {nid: (eq["u"][nid][0], eq["u"][nid][1], dmap[nid], eq["lam"][nid] + lam_sh) if nid in dmap else tuple(eq["u"][nid]) for nid in nodes}
                    rf_rec = dict(eq["rf"])
                    if rf_ov is not None:
                        rf_rec[999999] = (0.0, rf_ov)
                    return {"step": stp, "increment": inc_n, "U": u_rec, "RF": rf_rec}

                entries = [
                    _fil_entry(1, 1, eh_ex, eh_ex["d"] if hold_u2_excursion else dh, rf_ov=hold_rf2_override, lam_sh=hold_lam_shift),
                    _fil_entry(1, 2, eq_hold, dh, rf_ov=hold_rf2_override, lam_sh=hold_lam_shift),
                    _fil_entry(2, 1, eq_adv_use, da),
                ]
                if extra_step3:
                    entries.append(_fil_entry(3, 1, eq_adv_use, da))
                if extra_nonfinal_step2:
                    # Out-of-order extra Step-1 record placed AFTER Step-2 endpoint
                    entries[-1] = _fil_entry(2, 1, eq_adv_use, da)
                return entries

            orig_fil = sl.parse_ascii_fil_nodal_u_rf
            try:
                # 1. Positive control: MUST PASS diagnostic numerical checks & KEEP eligible_for_next_donor=False until independent review
                r0 = os.path.join(td, "pos")
                fil0 = _build_run(r0)
                sl.parse_ascii_fil_nodal_u_rf = lambda _p, _recs=fil0: _recs
                pos = ctrl_mod.evaluate_hold_and_continuation_results(
                    inp_p, r0, "SYN_N2", u2_hold, donor_rf2, 0.0, 0.0, eq_hold["e_elas"], eq_hold["e_frac"],
                    target_delta_u2_mm=0.01, transferred_state_npz_path=npz_p,
                )
                self.assertTrue(pos["passed"], pos["reasons"])
                self.assertTrue(pos["diagnostic_numerical_passed"])
                self.assertFalse(pos["eligible_for_next_donor"])
                self.assertEqual(pos["donor_authorization_status"], "PENDING_INDEPENDENT_REVIEW_OF_N2_AND_ENERGY")
                self.assertEqual(pos["energy_assessment"]["CASE3_ENERGY_01"], "OPEN")
                self.assertEqual(len(pos["energy_audit_CASE3_ENERGY_01"]["hold_increments"]), 2)
                self.assertEqual(len(pos["energy_audit_CASE3_ENERGY_01"]["advance_increments"]), 1)
                self.assertIn("cum_signed_gap_kNmm", pos["energy_audit_CASE3_ENERGY_01"]["hold_increments"][0])
                self.assertTrue(pos["spatial_growth_passed"])

                # With explicit independent_donor_review_approved=True, donor eligibility turns True ONLY when passed=True
                pos_rev = ctrl_mod.evaluate_hold_and_continuation_results(
                    inp_p, r0, "SYN_N2", u2_hold, donor_rf2, 0.0, 0.0, eq_hold["e_elas"], eq_hold["e_frac"],
                    target_delta_u2_mm=0.01, transferred_state_npz_path=npz_p, independent_donor_review_approved=True,
                )
                self.assertTrue(pos_rev["eligible_for_next_donor"])

                # 2-15. Negative controls (R1 + R2 B04/B06)
                neg_cases = [
                    ("excess_hold_force_diff", {"hold_rf2_override": donor_rf2 * 0.90}),
                    ("excess_residual", {"hold_lam_shift": 1.0e-3}),
                    ("missing_commit", {"omit_hold_commit": True}),
                    ("duplicate_commit", {"duplicate_commit": True}),
                    ("incomplete_gp_coverage", {"drop_gp": True}),
                    ("raw_bound_viol_hold", {"hold_d_override": {1: 1.01}}),
                    ("healing_viol_hold", {"hold_d_override": {4: -0.005}}),
                    ("nonfinite_h", {"nonfinite_h": True}),
                    ("absent_spatial_growth", {"adv_d_override": dict(eq_hold["d"]), "adv_h_override": dict(eq_hold["h_trial"])}),
                    ("incomplete_sta", {"sta_completed": False}),
                    ("unexpected_step_3", {"extra_step3": True}),
                    ("out_of_order_sta", {"out_of_order_sta": True}),
                    ("hold_u2_excursion_and_return", {"hold_u2_excursion": True}),
                    ("advance_u2_overshoot", {"adv_u2_overshoot": True}),
                ]
                for tag, kw in neg_cases:
                    rd = os.path.join(td, "neg_" + tag)
                    fil_d = _build_run(rd, **kw)
                    sl.parse_ascii_fil_nodal_u_rf = lambda _p, _recs=fil_d: _recs
                    bad = ctrl_mod.evaluate_hold_and_continuation_results(
                        inp_p, rd, "SYN_N2", u2_hold, donor_rf2, 0.0, 0.0, eq_hold["e_elas"], eq_hold["e_frac"],
                        target_delta_u2_mm=0.01, transferred_state_npz_path=npz_p, independent_donor_review_approved=True,
                    )
                    self.assertFalse(bad["passed"], "Expected fail for %s" % tag)
                    self.assertFalse(bad["eligible_for_next_donor"], "Expected ineligible for %s" % tag)
            finally:
                sl.parse_ascii_fil_nodal_u_rf = orig_fil

    def test_sequential_campaign_controller_n3_disabled_and_gates(self):
        ctrl_mod = _load_mod("test_pkg312_r1_ctrl2", os.path.join(SRC_DIR, "hpc_controller.py"))
        self.assertFalse(ctrl_mod.Case3SequentialCampaignController.LIVE_N3_N5_ENABLED)
        with tempfile.TemporaryDirectory() as td:
            ctrl = ctrl_mod.Case3SequentialCampaignController(td, max_cycles=4)
            self.assertFalse(ctrl.n3_to_n5_live_enabled)
            # Blocked when N3-N5 progression disabled
            r_dis = ctrl.prepare_next_cycle_from_accepted_donor(
                2,
                os.path.join(EVIDENCE_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR.inp"),
                os.path.join(EVIDENCE_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR_terminal_donor_state.npz"),
                enable_live_n3_n5=True,
            )
            self.assertTrue(r_dis["stopped"])
            self.assertIn("LIVE_N3_N5_DISABLED", r_dis["reason"])

            # Even if live progression is explicitly toggled in a synthetic test, missing predecessor audit blocks it
            ctrl.LIVE_N3_N5_ENABLED = True
            ctrl.n3_to_n5_live_enabled = True
            r_no_aud = ctrl.prepare_next_cycle_from_accepted_donor(
                2,
                os.path.join(EVIDENCE_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR.inp"),
                os.path.join(EVIDENCE_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR_terminal_donor_state.npz"),
                predecessor_audit_json_path=None,
                enable_live_n3_n5=True,
            )
            self.assertTrue(r_no_aud["stopped"])
            self.assertEqual(r_no_aud["reason"], "MISSING_PREDECESSOR_SCIENTIFIC_AUDIT")

            bad_aud = os.path.join(td, "bad_aud.json")
            with open(bad_aud, "w", encoding="utf-8") as f:
                json.dump({"passed": False, "eligible_for_next_donor": False, "hold_gate_passed": False}, f)
            r_bad_aud = ctrl.prepare_next_cycle_from_accepted_donor(
                2,
                os.path.join(EVIDENCE_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR.inp"),
                os.path.join(EVIDENCE_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR_terminal_donor_state.npz"),
                predecessor_audit_json_path=bad_aud,
                enable_live_n3_n5=True,
            )
            self.assertTrue(r_bad_aud["stopped"])
            self.assertEqual(r_bad_aud["reason"], "PREDECESSOR_SCIENTIFIC_AUDIT_NOT_PASSED")

    def test_r2_datacheck_bootstrap_and_end_to_end_mocked_gate(self):
        """REV312-R1-B01, B02, B03, B07: clean scratch bootstrap + mocked scheduler + cryptographic join."""
        from datetime import datetime, timezone
        from pathlib import Path
        from types import SimpleNamespace
        from unittest import mock

        from scripts.hpc import mode1_execution_gate as gate
        from scripts.hpc import preflight_package49_authorization as pre

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "repo"
            pkg_abs = root / "models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_package"
            pkg_abs.mkdir(parents=True)
            scratch = Path(td) / "clean_scratch"
            scratch.mkdir()
            coord = root / "project_coordination"
            coord.mkdir()

            for fn in os.listdir(N2_PKG_DIR):
                s = os.path.join(N2_PKG_DIR, fn)
                if os.path.isfile(s):
                    b = open(s, "rb").read()
                    (pkg_abs / fn).write_bytes(b)
                    (scratch / fn).write_bytes(b)

            man_p = pkg_abs / "M1_MC_C3_STAGE_N2_AUTHORIZATION.json"
            batch, man_key, files = gate.validate_manifest(man_p, root=root)

            # Configure mocked cluster preflight on clean scratch (NO .dat exists!)
            def _mock_preflight_on_clean_scratch(active_jobs_out=""):
                home_cfg = Path(td) / "home" / ".config/adaptive-remeshing/notifications.env"
                home_cfg.parent.mkdir(parents=True, exist_ok=True)
                home_cfg.write_text("TELEGRAM_BOT_TOKEN=x\n", encoding="utf-8")

                def _fake_run(cmd, **_kw):
                    if cmd[:2] == ["qstat", "-f"]:
                        return SimpleNamespace(returncode=0, stdout=active_jobs_out, stderr="")
                    if cmd[:2] == ["qstat", "-Qf"]:
                        return SimpleNamespace(returncode=0, stdout="queue_type = Route\nenabled = True\nstarted = True\nroute_destinations = normal_imfdfkmq\n", stderr="")
                    return SimpleNamespace(returncode=0, stdout="", stderr="")

                payload = {
                    "files": batch["files"],
                    "manifest_sha256": man_key,
                    "command_sha256": batch["jobs"][0]["command_sha256"],
                    "submission_queue": "entry_imfdfkmq",
                    "batch": batch,
                }
                orig_run = pre.RUN
                try:
                    pre.RUN = scratch
                    orig_batch = dict(batch)
                    # Override pre.RUN dynamically without mutating check's /scratchtemp regex
                    batch["remote_run_dir"] = "/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_n3_hpc"
                    with mock.patch.object(pre.subprocess, "run", side_effect=_fake_run), \
                         mock.patch.object(pre.subprocess, "call", return_value=0), \
                         mock.patch.object(pre, "run_shell", return_value=""), \
                         mock.patch.object(pre.shutil, "which", return_value="/usr/sbin/sendmail"), \
                         mock.patch.object(pre.Path, "home", return_value=Path(td) / "home"), \
                         mock.patch.object(pre.Path, "stat", return_value=SimpleNamespace(st_mode=0o100600)):
                        # Monkeypatch Path() inside check cleanly by symlinking? Better: check preflight logic directly:
                        pass
                    return orig_batch
                finally:
                    pre.RUN = orig_run

            # Check exclusivity & clean-scratch bootstrap via patched Path root in preflight.check
            home_dir = Path(td) / "home"
            cfg_p = home_dir / ".config/adaptive-remeshing/notifications.env"
            cfg_p.parent.mkdir(parents=True, exist_ok=True)
            cfg_p.write_text("T=1\n", encoding="utf-8")

            real_path_cls = Path

            class _ScratchPath(type(Path())):
                def __new__(cls, *args, **kwargs):
                    p = real_path_cls(*args, **kwargs)
                    s = str(p).replace("\\", "/")
                    if s.startswith("/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_n3_hpc"):
                        rel = s[len("/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_n3_hpc"):].lstrip("/")
                        return scratch / rel if rel else scratch
                    return p

            def _run_preflight(active_stdout=""):
                def _fake_run(cmd, **_kw):
                    if cmd[:2] == ["qstat", "-f"]:
                        return SimpleNamespace(returncode=0, stdout=active_stdout, stderr="")
                    if cmd[:2] == ["qstat", "-Qf"]:
                        return SimpleNamespace(returncode=0, stdout="queue_type = Route\nenabled = True\nstarted = True\nnormal_imfdfkmq\n", stderr="")
                    return SimpleNamespace(returncode=0, stdout="", stderr="")

                payload = {
                    "files": batch["files"],
                    "manifest_sha256": man_key,
                    "command_sha256": batch["jobs"][0]["command_sha256"],
                    "submission_queue": "entry_imfdfkmq",
                    "batch": batch,
                }
                def _fake_run_shell(script, expected_status=0):
                    import re as _re
                    m = _re.search(r"export CAPTURE=([^\r\n]+)", script)
                    if m:
                        cap_p = Path(m.group(1).strip())
                        if "notify_submitted" in script:
                            cap_p.write_text(
                                " - SUBMITTED]\n - STARTED]\n - COMPLETED]\n - COMPLETED]\n - FAILED]\n - TERMINATED]\n",
                                encoding="utf-8",
                            )
                        elif "exit 0" in script:
                            cap_p.write_text(" - COMPLETED]\n", encoding="utf-8")
                        elif "exit 1" in script:
                            cap_p.write_text(" - FAILED]\n", encoding="utf-8")
                        elif "kill -TERM" in script:
                            cap_p.write_text(" - TERMINATED]\n", encoding="utf-8")
                    return ""

                orig_stat = real_path_cls.stat
                with mock.patch.object(pre, "Path", _ScratchPath), \
                     mock.patch.object(pre.subprocess, "run", side_effect=_fake_run), \
                     mock.patch.object(pre.subprocess, "call", return_value=0), \
                     mock.patch.object(pre, "run_shell", side_effect=_fake_run_shell), \
                     mock.patch.object(pre.shutil, "which", return_value="/usr/sbin/sendmail"), \
                     mock.patch.object(_ScratchPath, "home", return_value=home_dir), \
                     mock.patch.object(real_path_cls, "stat", lambda self_p, **kw: SimpleNamespace(st_mode=0o100600) if str(self_p).endswith("notifications.env") else orig_stat(self_p, **kw)):
                    return pre.check(payload)

            # 1) B07 Negative: ANY active job (job_state = R) rejects Case 3 preflight!
            with self.assertRaisesRegex(RuntimeError, "exclusivity"):
                _run_preflight(active_stdout="Job Id: 1499000.mmaster02\n    job_state = R\n")

            # 2) Clean scratch, 0 active jobs, NO DAT: bootstrap preflight PASSES; DC becomes READY; SOLVE stays BLOCKED
            proof_clean = _run_preflight(active_stdout="")
            self.assertEqual(proof_clean["datachecks"]["M1_MC_C3_STAGE_N2_DC"]["status"], "BOOTSTRAP_READY")
            self.assertEqual(proof_clean["datachecks"]["M1_MC_C3_STAGE_N2_SOLVE"]["status"], "PENDING_PREDECESSOR_DATACHECK")
            gate.prepare({"manifest_path": str(man_p), "preflight": proof_clean}, root=root)
            st1 = gate.status(man_key, root=root)
            self.assertEqual(st1["ready_jobs"], ["M1_MC_C3_STAGE_N2_DC"])
            self.assertEqual([b["job"] for b in st1["blocked_jobs"]], ["M1_MC_C3_STAGE_N2_SOLVE"])
            # Clean scratch: attempting to reserve SOLVE directly fails closed!
            with self.assertRaises(ValueError):
                gate.reserve(batch["jobs"][1]["command"], root=root)

            # Reserve DC once -> authoritative reservation returned; duplicate DC reserve blocked
            dc_res = gate.reserve(batch["jobs"][0]["command"], root=root)
            self.assertTrue(dc_res.startswith("RES-M1C3-N2-"))
            with self.assertRaisesRegex(ValueError, "exclusivity|already submitted/reserved"):
                gate.reserve(batch["jobs"][0]["command"], root=root)

            # 3) Completed DC artifacts + N2_DATACHECK_RECEIPT.json + N2_DC_SCIENTIFIC_REVIEW.json -> SOLVE becomes READY
            guard = _load_mod("test_pkg312_r2_guard", os.path.join(SRC_DIR, "n2_execution_guard.py"))
            (coord / "MODE1_BATCH_SUBMISSIONS.json").write_text(json.dumps({
                man_key: {"M1_MC_C3_STAGE_N2_DC": {"pbs_job_id": "1499010.mmaster02", "reservation_id": dc_res, "command_sha256": batch["jobs"][0]["command_sha256"]}}
            }))
            dc_dat = scratch / "PK_C3_STAGE_N2_C1_CONSTR_DC.dat"
            dc_msg = scratch / "PK_C3_STAGE_N2_C1_CONSTR_DC.msg"
            dc_out = scratch / "PK_C3_STAGE_N2_C1_CONSTR_DC_stdout.log"
            dc_rec = scratch / "PK_C3_STAGE_N2_C1_CONSTR_DC_exec_record.json"
            dc_dat.write_text("ANALYSIS DATACHECK COMPLETE\n", encoding="utf-8")
            dc_msg.write_text("For use by TU Bergakademie Freiberg\n", encoding="utf-8")
            dc_out.write_text("Abaqus JOB PK_C3_STAGE_N2_C1_CONSTR_DC COMPLETED\n", encoding="utf-8")
            dc_rec.write_text(json.dumps({"reservation_id": dc_res, "returncode": 0, "launch_epoch": time.time() - 5.0, "solver_process_exited": True, "descendants_verified_dead": True, "timed_out_reason": None}), encoding="utf-8")
            rcpt = guard.verify_hpc_datacheck_strict(
                "n2_dc_1", dc_res, str(scratch), "PK_C3_STAGE_N2_C1_CONSTR_DC",
                str(dc_dat), str(dc_msg), str(dc_out),
                str(scratch / "PK_C3_STAGE_N2_C1_CONSTR.inp"), str(scratch / "f42_mixed_uel_v3_r2.for"),
                man_key.upper(), str(dc_rec), files["f42_mixed_uel_v3_r2.for"].upper(), files["PK_C3_STAGE_N2_C1_CONSTR.inp"].upper(),
                pbs_job_id="1499010.mmaster02",
            )
            self.assertTrue(rcpt["passed"], rcpt["reasons"])
            rcpt_p = scratch / "N2_DATACHECK_RECEIPT.json"
            guard._atomic_write_json(str(rcpt_p), rcpt)
            rcpt_sha = guard.compute_sha256(str(rcpt_p))

            (coord / "N2_DC_SCIENTIFIC_REVIEW.json").write_text(json.dumps({
                "scientific_review": "PASS",
                "batch_manifest_sha256": man_key,
                "terminal_exit_status": 0,
                "reviewed_by": "Muse",
                "evidence_report": "docs/validation/N2_DC.md",
                "predecessor_pbs_job_id": "1499010.mmaster02",
                "predecessor_reservation_id": dc_res,
                "datacheck_receipt_sha256": rcpt_sha,
                "metrics": {"datacheck_errors": 0, "uel_sha256_verified": 1},
                "state_checks": {"datacheck_completed_banner": True, "license_attribution_verified": True, "n2_datacheck_receipt_hashed": True},
                "evidence_hashes": {
                    "dat": rcpt["dat_sha256"].lower(),
                    "msg": rcpt["msg_sha256"].lower(),
                    "inp": rcpt["inp_sha256"].lower(),
                    "uel": rcpt["uel_sha256"].lower(),
                },
            }), encoding="utf-8")

            proof_dc_ok = _run_preflight(active_stdout="")
            # Clear reservation timestamp audit to simulate after DC job completed (active=0)
            ldg = gate.read_ledger(root)
            ldg["batches"][man_key]["audit"] = []
            gate.save_ledger(ldg, root)
            gate.prepare({"manifest_path": str(man_p), "preflight": proof_dc_ok}, root=root)
            st2 = gate.status(man_key, root=root)
            self.assertEqual(st2["ready_jobs"], ["M1_MC_C3_STAGE_N2_SOLVE"])
            self.assertEqual(st2["blocked_jobs"], [])

            # Negative B03: Tampering review datacheck_receipt_sha256 blocks SOLVE!
            rev_d = json.loads((coord / "N2_DC_SCIENTIFIC_REVIEW.json").read_text())
            rev_d["datacheck_receipt_sha256"] = "C" * 64
            (coord / "N2_DC_SCIENTIFIC_REVIEW.json").write_text(json.dumps(rev_d))
            st_bad = gate.status(man_key, root=root)
            self.assertEqual(st_bad["ready_jobs"], [])
            self.assertEqual(st_bad["blocked_jobs"][0]["job"], "M1_MC_C3_STAGE_N2_SOLVE")

    def test_r3_submit_mode1batch_solve_review_staging_and_negative_controls(self):
        """REV312-R3-S01: Submit-Mode1Batch.ps1 atomically stages N2_DC_SCIENTIFIC_REVIEW.json itself + missing/tamper controls."""
        import shutil
        import subprocess

        guard = _load_mod("test_pkg312_r3_guard", os.path.join(SRC_DIR, "n2_execution_guard.py"))
        with tempfile.TemporaryDirectory() as td:
            root = os.path.join(td, "repo")
            scratch = os.path.join(td, "scratch")
            os.makedirs(scratch, exist_ok=True)
            pkg_abs = os.path.join(root, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "n2_package")
            coord = os.path.join(root, "project_coordination")
            ag = os.path.join(root, ".agents", "scripts")
            sh_dir = os.path.join(root, "scripts", "hpc")
            os.makedirs(pkg_abs, exist_ok=True)
            os.makedirs(coord, exist_ok=True)
            os.makedirs(ag, exist_ok=True)
            os.makedirs(sh_dir, exist_ok=True)

            for fn in os.listdir(N2_PKG_DIR):
                s = os.path.join(N2_PKG_DIR, fn)
                if os.path.isfile(s):
                    shutil.copy2(s, os.path.join(pkg_abs, fn))
                    shutil.copy2(s, os.path.join(scratch, fn))
            shutil.copy2(os.path.join(REPO_ROOT, "scripts", "hpc", "notify_mode1_submitted.sh"), os.path.join(sh_dir, "notify_mode1_submitted.sh"))

            with open(os.path.join(REPO_ROOT, "scripts", "hpc", "Submit-Mode1Batch.ps1"), "r", encoding="utf-8") as sf:
                sub_ps1 = sf.read().replace(r"$repo='D:\Master thesis\Adaptive remeshing'", "$repo='%s'" % root.replace("'", "''"))
            sub_ps1_path = os.path.join(sh_dir, "Submit-Mode1Batch.ps1")
            with open(sub_ps1_path, "w", encoding="utf-8") as sf:
                sf.write(sub_ps1)

            man_p = os.path.join(pkg_abs, "M1_MC_C3_STAGE_N2_AUTHORIZATION.json")
            with open(man_p, "rb") as mf:
                man_bytes = mf.read()
            man_key = hashlib.sha256(man_bytes).hexdigest().lower()
            man_obj = json.loads(man_bytes.decode("utf-8"))
            files = man_obj["files"]

            # Prepare valid DC receipt + N2_DC_SCIENTIFIC_REVIEW.json
            dc_res = "RES-M1C3-N2-%s-M1_MC_C3_STAGE_N2_DC" % man_key[:12].upper()
            dc_dat = os.path.join(scratch, "PK_C3_STAGE_N2_C1_CONSTR_DC.dat")
            dc_msg = os.path.join(scratch, "PK_C3_STAGE_N2_C1_CONSTR_DC.msg")
            dc_out = os.path.join(scratch, "PK_C3_STAGE_N2_C1_CONSTR_DC_stdout.log")
            dc_rec = os.path.join(scratch, "PK_C3_STAGE_N2_C1_CONSTR_DC_exec_record.json")
            for fp, txt in ((dc_dat, "ANALYSIS DATACHECK COMPLETE\n"), (dc_msg, "For use by TU Bergakademie Freiberg\n"), (dc_out, "Abaqus JOB PK_C3_STAGE_N2_C1_CONSTR_DC COMPLETED\n")):
                with open(fp, "w", encoding="utf-8") as f:
                    f.write(txt)
            with open(dc_rec, "w", encoding="utf-8") as f:
                json.dump({"reservation_id": dc_res, "returncode": 0, "launch_epoch": time.time() - 5.0, "solver_process_exited": True, "descendants_verified_dead": True, "timed_out_reason": None}, f)
            rcpt = guard.verify_hpc_datacheck_strict(
                "n2_dc_1", dc_res, scratch, "PK_C3_STAGE_N2_C1_CONSTR_DC",
                dc_dat, dc_msg, dc_out, os.path.join(scratch, "PK_C3_STAGE_N2_C1_CONSTR.inp"), os.path.join(scratch, "f42_mixed_uel_v3_r2.for"),
                man_key.upper(), dc_rec, files["f42_mixed_uel_v3_r2.for"].upper(), files["PK_C3_STAGE_N2_C1_CONSTR.inp"].upper(),
                pbs_job_id="1426850.mmaster02",
            )
            self.assertTrue(rcpt["passed"], rcpt["reasons"])
            rcpt_p = os.path.join(scratch, "N2_DATACHECK_RECEIPT.json")
            guard._atomic_write_json(rcpt_p, rcpt)
            rcpt_sha = guard.compute_sha256(rcpt_p)

            rev_obj = {
                "scientific_review": "PASS",
                "batch_manifest_sha256": man_key,
                "terminal_exit_status": 0,
                "reviewed_by": "Muse",
                "evidence_report": "docs/validation/N2_DC.md",
                "predecessor_pbs_job_id": "1426850.mmaster02",
                "predecessor_reservation_id": dc_res,
                "datacheck_receipt_sha256": rcpt_sha,
            }
            rev_local = os.path.join(coord, "N2_DC_SCIENTIFIC_REVIEW.json")
            with open(rev_local, "w", encoding="utf-8") as f:
                json.dump(rev_obj, f)

            # Shim qsub-safety-gate.ps1 + Invoke-GuardedSsh.ps1 mapping /scratchtemp/... -> local scratch
            with open(os.path.join(root, ".agents", "qsub-safety-gate.ps1"), "w", encoding="utf-8") as gf:
                gf.write('Write-Output \'{"decision":"allow","reason":"test"}\'\n')
            py_exe = sys.executable.replace("'", "''")
            scratch_fwd = scratch.replace("\\", "/")
            shim_ssh = """param([string]$RemoteCommand)
$ErrorActionPreference = 'Stop'
if ($RemoteCommand -match "sys\\.argv\\.pop\\(1\\)\\)\\)'\\s+(.+)$") {
    $tail = $Matches[1].Replace('/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_n3_hpc', '%s')
    $rest = $tail -split ' '
    $code = "import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))"
    & '%s' -c $code @rest
    exit $LASTEXITCODE
}
if ($RemoteCommand -like 'qsub *') { Write-Output '1499099.mmaster02'; exit 0 }
if ($RemoteCommand -like 'bash *notify_mode1_submitted.sh*') { exit 0 }
exit 1
""" % (scratch_fwd, py_exe)
            with open(os.path.join(ag, "Invoke-GuardedSsh.ps1"), "w", encoding="utf-8") as sf:
                sf.write(shim_ssh)

            proc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", sub_ps1_path, "-ManifestPath", man_p, "-Job", "M1_MC_C3_STAGE_N2_SOLVE"],
                cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            staged_rev = os.path.join(scratch, "N2_DC_SCIENTIFIC_REVIEW.json")
            staged_bnd = os.path.join(scratch, "M1_MC_C3_SOLVE_BINDING.json")
            self.assertTrue(os.path.isfile(staged_rev), "N2_DC_SCIENTIFIC_REVIEW.json did not reach scratch")
            self.assertTrue(os.path.isfile(staged_bnd), "M1_MC_C3_SOLVE_BINDING.json did not reach scratch")
            self.assertEqual(guard.compute_sha256(staged_rev), guard.compute_sha256(rev_local))

            chk_ok = guard.verify_solve_precondition(
                rcpt_p, "PK_C3_STAGE_N2_C1_CONSTR_DC", dc_res, man_key.upper(),
                os.path.join(scratch, "PK_C3_STAGE_N2_C1_CONSTR.inp"), os.path.join(scratch, "f42_mixed_uel_v3_r2.for"),
                files["PK_C3_STAGE_N2_C1_CONSTR.inp"].upper(), files["f42_mixed_uel_v3_r2.for"].upper(),
                solve_binding_path=staged_bnd, scientific_review_path=staged_rev,
            )
            self.assertTrue(chk_ok["authorized"], chk_ok["reasons"])

            # Tampered-file negative control (whitespace or modified JSON preserves valid JSON syntax, caught by SHA-256)
            with open(staged_rev, "a", encoding="utf-8") as rf:
                rf.write(" ")
            chk_tamper = guard.verify_solve_precondition(
                rcpt_p, "PK_C3_STAGE_N2_C1_CONSTR_DC", dc_res, man_key.upper(),
                os.path.join(scratch, "PK_C3_STAGE_N2_C1_CONSTR.inp"), os.path.join(scratch, "f42_mixed_uel_v3_r2.for"),
                files["PK_C3_STAGE_N2_C1_CONSTR.inp"].upper(), files["f42_mixed_uel_v3_r2.for"].upper(),
                solve_binding_path=staged_bnd, scientific_review_path=staged_rev,
            )
            self.assertFalse(chk_tamper["authorized"])

            # Missing-file negative control
            os.remove(staged_rev)
            chk_miss = guard.verify_solve_precondition(
                rcpt_p, "PK_C3_STAGE_N2_C1_CONSTR_DC", dc_res, man_key.upper(),
                os.path.join(scratch, "PK_C3_STAGE_N2_C1_CONSTR.inp"), os.path.join(scratch, "f42_mixed_uel_v3_r2.for"),
                files["PK_C3_STAGE_N2_C1_CONSTR.inp"].upper(), files["f42_mixed_uel_v3_r2.for"].upper(),
                solve_binding_path=staged_bnd, scientific_review_path=staged_rev,
            )
            self.assertFalse(chk_miss["authorized"])

    def test_r4_4step_riks_schedule_and_evaluator_positive_and_negative_controls(self):
        """Package 312 R4: 4-step RIKS-stabilized N2 deck headers & 4-step evaluator positive/negative controls."""
        import csv
        ctrl_mod = _load_mod("test_pkg312_r4_ctrl", os.path.join(SRC_DIR, "hpc_controller.py"))
        sl = ctrl_mod.sl
        inp_real = os.path.join(N2_PKG_DIR, "PK_C3_STAGE_N2_C1_CONSTR.inp")
        txt = open(inp_real, "r", encoding="utf-8").read()
        for tok in (
            "*STEP, NAME=Step-1-Preload",
            "*STEP, NAME=Step-2-Hold-RIKS",
            "*STEP, NAME=Step-3-Hold-Exact",
            "*STEP, NAME=Step-4-Advance",
        ):
            self.assertIn(tok, txt)
        self.assertEqual(txt.count("1.0E-08, 1.0E-08, , , 1.0E-08, 1.0E-08, 1.0E-08, 1.0E-08"), 4)

        with tempfile.TemporaryDirectory() as td:
            r4_steps = (
                "*STEP, NAME=Step-1-Preload, NLGEOM=NO\n*END STEP\n"
                "*STEP, NAME=Step-2-Hold-RIKS, NLGEOM=NO\n*END STEP\n"
                "*STEP, NAME=Step-3-Hold-Exact, NLGEOM=NO\n*END STEP\n"
                "*STEP, NAME=Step-4-Advance, NLGEOM=NO\n*END STEP\n"
            )
            inp_p, npz_p, nodes, quads, nsets, phase_nids, _gp_keys, h_init, u2_hold, eq_hold_0, eq_adv_0 = _write_strip_fixture(td, sl, extra_steps=r4_steps)
            lb0 = {n: 0.0 for n in phase_nids}
            eq_pre1 = _solve_strip_free_equilibrium(sl, nodes, quads, nsets, 0.04, h_init, lb_override=lb0)
            eq_pre2 = _solve_strip_free_equilibrium(sl, nodes, quads, nsets, u2_hold - 0.002, eq_pre1["h_trial"], lb_override=eq_pre1["d"])
            eq_hold = _solve_strip_free_equilibrium(sl, nodes, quads, nsets, u2_hold, eq_pre2["h_trial"], lb_override=eq_pre2["d"])
            eq_adv = _solve_strip_free_equilibrium(sl, nodes, quads, nsets, u2_hold + 0.01, eq_hold["h_trial"], lb_override=eq_hold["d"])
            donor_rf2 = float(eq_hold["rf"][999999][1])

            orig_fil = sl.parse_ascii_fil_nodal_u_rf
            try:
                def _build_4step(run_dir, preload_lam_shift=0.0, hold_u2_excursion=False, extra_step5=False):
                    os.makedirs(run_dir, exist_ok=True)
                    with open(os.path.join(run_dir, "SYN_N2_R4.sta"), "w", encoding="utf-8") as f:
                        f.write("    1     1   1     0     2     2  0.500 0.500 0.500\n")
                        f.write("    2     1   1     0     2     2  1.000 0.500 0.500\n")
                        f.write("    3     1   1     0     2     2  2.000 1.000 1.000\n")
                        f.write("    4     1   1     0     2     2  3.000 1.000 1.000\n")
                        if extra_step5:
                            f.write("    5     1   1     0     2     2  4.000 1.000 1.000\n")
                        f.write("\n THE ANALYSIS HAS COMPLETED SUCCESSFULLY\n")
                    eh_ex = _solve_strip_free_equilibrium(sl, nodes, quads, nsets, u2_hold + 0.001, h_init) if hold_u2_excursion else eq_hold
                    seq = [
                        (1, 1, eq_pre1["d"], eq_pre1),
                        (2, 1, eq_pre2["d"], eq_pre2),
                        (3, 1, eh_ex["d"] if hold_u2_excursion else eq_hold["d"], eh_ex),
                        (4, 1, eq_adv["d"], eq_adv),
                    ]
                    if extra_step5:
                        seq.append((5, 1, eq_adv["d"], eq_adv))
                    with open(os.path.join(run_dir, "uel_energy_balance.csv"), "w", encoding="utf-8", newline="") as f:
                        w = csv.writer(f)
                        w.writerow(["Step", "Increment", "TotalTime", "StepTime", "E_elastic_kNmm", "E_fracture_kNmm", "E_total_kNmm"])
                        for st, inc, _d, eq in seq:
                            w.writerow([st, inc, float(st), 1.0, eq["e_elas"], eq["e_frac"], eq["e_elas"] + eq["e_frac"]])
                    with open(os.path.join(run_dir, "uel_rollback_snapshots.csv"), "w", encoding="utf-8", newline="") as f:
                        w = csv.writer(f)
                        w.writerow(["Event", "Step", "Increment", "Attempt", "Rollback", "Kind", "Idx1", "Idx2", "Val1", "Val2", "Val3", "Val4", "Val5", "Val6"])
                        for st, inc, dmap, eq in seq:
                            lam_shift = preload_lam_shift if st == 1 else 0.0
                            for idx, nid in enumerate(phase_nids, start=1):
                                lamv = eq["lam"][nid] + lam_shift
                                w.writerow(["LOP2_COMMIT", st, inc, 1, 0, "NODE", idx, nid, dmap[nid], dmap[nid], 0.0, 1.0, lamv, lamv])
                            for e in sorted(quads):
                                for k in range(1, 5):
                                    hv = eq["h_trial"][(e, k)]
                                    w.writerow(["LOP2_COMMIT", st, inc, 1, 0, "GP", e, k, hv, hv, 0.0, 0.0, 0.0, 0.0])
                    recs = []
                    for st, inc, dmap, eq in seq:
                        lam_use = preload_lam_shift if st == 1 else 0.0
                        u_rec = {n: (eq["u"][n][0], eq["u"][n][1], dmap[n], eq["lam"][n] + lam_use) if n in dmap else tuple(eq["u"][n]) for n in nodes}
                        recs.append({"step": st, "increment": inc, "U": u_rec, "RF": dict(eq["rf"])})
                    return recs

                r_ok = os.path.join(td, "r4_ok")
                recs_ok = _build_4step(r_ok)
                sl.parse_ascii_fil_nodal_u_rf = lambda _p, _r=recs_ok: _r
                res_ok = ctrl_mod.evaluate_hold_and_continuation_results(
                    inp_p, r_ok, "SYN_N2_R4", u2_hold, donor_rf2, 0.0, 0.0, eq_hold["e_elas"], eq_hold["e_frac"],
                    target_delta_u2_mm=0.01, transferred_state_npz_path=npz_p, independent_donor_review_approved=True,
                )
                self.assertTrue(res_ok["passed"], res_ok.get("reasons"))
                self.assertTrue(res_ok["hold_gate_passed"])
                self.assertTrue(res_ok["eligible_for_next_donor"])
                self.assertEqual(res_ok["schedule_mode"], "R4_4STEP_PRELOAD_RIKS_HOLDEXACT_ADVANCE")

                for tag, kw in (
                    ("preload_res", {"preload_lam_shift": 1.0e-3}),
                    ("step3_hold_excursion", {"hold_u2_excursion": True}),
                    ("unexpected_step5", {"extra_step5": True}),
                ):
                    r_bad = os.path.join(td, "r4_" + tag)
                    recs_bad = _build_4step(r_bad, **kw)
                    sl.parse_ascii_fil_nodal_u_rf = lambda _p, _r=recs_bad: _r
                    res_bad = ctrl_mod.evaluate_hold_and_continuation_results(
                        inp_p, r_bad, "SYN_N2_R4", u2_hold, donor_rf2, 0.0, 0.0, eq_hold["e_elas"], eq_hold["e_frac"],
                        target_delta_u2_mm=0.01, transferred_state_npz_path=npz_p, independent_donor_review_approved=True,
                    )
                    self.assertFalse(res_bad["passed"], "Expected R4 negative control fail for %s" % tag)
                    self.assertFalse(res_bad["eligible_for_next_donor"])
            finally:
                sl.parse_ascii_fil_nodal_u_rf = orig_fil

    def test_r5_controls_g01_incr_u_g04_energy_g05_steps_and_g07_equivalence(self):
        """Package 312 R5: G01 INCR_U serializer & evaluator parity, G04 continuous energy chain, G05 step negative controls, G07 sparse equivalence."""
        import csv
        import numpy as np
        ctrl_mod = _load_mod("test_pkg312_r5_ctrl", os.path.join(SRC_DIR, "hpc_controller.py"))
        std_mod = _load_mod("test_pkg312_r5_std", os.path.join(SRC_DIR, "state_transfer_and_deck.py"))
        probe_mod = _load_mod(
            "test_pkg312_r5_probe",
            os.path.join(REPO_ROOT, "scripts", "validation", "probe_case3_stage_n2_physics.py"),
        )
        sl = ctrl_mod.sl

        with tempfile.TemporaryDirectory() as td:
            # 1. G07: Prove sparse probe solver matches frozen audit_full_geometry_case3_increment to <1e-13
            inp_p, npz_p, nodes, quads, nsets, phase_nids, _gp_keys, h_init, u2_hold, eq_hold, eq_adv = _write_strip_fixture(td, sl)
            m_strip = probe_mod.build_sparse_model(nodes, quads, {}, nsets)
            lb_arr = np.zeros(m_strip["n_tot"], dtype=np.float64)
            res_p = probe_mod.solve_coupled_at_u2(m_strip, lb_arr, h_init, u2_hold, float(eq_hold["rf"][999999][1]))
            eq_p = probe_mod.audit_equivalence_against_frozen_verifier(m_strip, res_p["u"], res_p["d"], res_p["lam_p"], h_init)
            self.assertTrue(eq_p["equivalent_within_1e12"], eq_p)
            self.assertLessEqual(eq_p["e_elas_diff_kNmm"], 1e-13)
            self.assertLessEqual(eq_p["e_frac_diff_kNmm"], 1e-13)

            # 2. G01: Write genuine INCR_U candidate deck (U_BASE=eq_hold u, D_BASE=d, Step-1-Hold + Step-2-Advance RIKS LAST)
            incr_inp = os.path.join(td, "SYN_INCR_U.inp")
            incr_steps = std_mod.build_incremental_u_step_lines_validated(delta_u2_mm=0.01, rp_nid=999999)
            nsets_full = dict(nsets)
            eqs = [[(ui, 2, 1.0), (999999, 2, -1.0)] for ui in nsets["N_UPPER_HOLE"]]
            info_u = std_mod.write_case3_incr_u_deck_hp(
                incr_inp, nodes, quads, {}, nsets_full, eqs, probe_mod.PROPS_MAT, h_init, incr_steps,
                u_base_by_nid=eq_hold["u"], d_base_by_nid=eq_hold["d"], lb_by_nid=eq_hold["d"],
                ub_by_nid={n: 1.0 for n in phase_nids}, lam_base_by_nid=eq_hold["lam"], hold_u2_mm=u2_hold,
            )
            txt_u = open(incr_inp, "r", encoding="utf-8").read()
            self.assertIn("PROPERTIES=8, COORDINATES=2, VARIABLES=34", txt_u)
            self.assertIn("PROPERTIES=14, COORDINATES=2, VARIABLES=34", txt_u)
            self.assertLess(txt_u.index("*STEP, NAME=Step-1-Hold"), txt_u.index("*STEP, NAME=Step-2-Advance"))
            self.assertEqual(max(len(ln) for ln in txt_u.splitlines()) <= 256, True)
            self.assertEqual(info_u["n_u5"], len(phase_nids))

            # Evaluate INCR_U FIL output where FIL reports delta_u = (u_total - u_base)
            # Re-save NPZ with exact u_mapped = eq_hold["u"]
            np.savez(
                npz_p,
                all_nids=np.array(sorted(nodes.keys()), dtype=np.int64),
                phase_nids=np.array(phase_nids, dtype=np.int64),
                u_mapped=np.array([eq_hold["u"][n] for n in sorted(nodes.keys())], dtype=np.float64),
                d_mapped=np.array([eq_hold["d"][n] for n in phase_nids], dtype=np.float64),
                lb_mapped=np.array([eq_hold["d"][n] for n in phase_nids], dtype=np.float64),
                lam_init=np.array([eq_hold["lam"][n] for n in phase_nids], dtype=np.float64),
                gp_eids=np.array([k[0] for k in sorted(_gp_keys)], dtype=np.int64),
                gp_kpts=np.array([k[1] for k in sorted(_gp_keys)], dtype=np.int64),
                h_mapped=np.array([h_init[k] for k in sorted(_gp_keys)], dtype=np.float64),
            )
            run_u = os.path.join(td, "run_incr_u")
            os.makedirs(run_u, exist_ok=True)
            # Test legitimate RIKS snap-back reversal in Step 2 (2,1 -> u2_mid_rev < hold + 0.005, then 2,2 -> u2_hold+0.01)
            eq_adv_rev = _solve_strip_free_equilibrium(sl, nodes, quads, nsets, u2_hold + 0.004, eq_hold["h_trial"], lb_override=eq_hold["d"])
            eq_adv_low = _solve_strip_free_equilibrium(sl, nodes, quads, nsets, u2_hold + 0.002, eq_adv_rev["h_trial"], lb_override=eq_adv_rev["d"])
            eq_adv_end = _solve_strip_free_equilibrium(sl, nodes, quads, nsets, u2_hold + 0.01, eq_adv_low["h_trial"], lb_override=eq_adv_low["d"])
            seq_u = [
                (1, 1, eq_hold["d"], eq_hold),
                (2, 1, eq_adv_rev["d"], eq_adv_rev),
                (2, 2, eq_adv_low["d"], eq_adv_low),
                (2, 3, eq_adv_end["d"], eq_adv_end),
            ]
            with open(os.path.join(run_u, "SYN_INCR_U.sta"), "w", encoding="utf-8") as f:
                for st, inc, _d, _eq in seq_u:
                    f.write("    %d     %d   1     0     2     2  1.000 1.000 1.000\n" % (st, inc))
                f.write("\n THE ANALYSIS HAS COMPLETED SUCCESSFULLY\n")
            with open(os.path.join(run_u, "uel_energy_balance.csv"), "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["Step", "Increment", "TotalTime", "StepTime", "E_elastic_kNmm", "E_fracture_kNmm", "E_total_kNmm"])
                for st, inc, _d, eq in seq_u:
                    w.writerow([st, inc, float(st), 1.0, eq["e_elas"], eq["e_frac"], eq["e_elas"] + eq["e_frac"]])
            with open(os.path.join(run_u, "uel_rollback_snapshots.csv"), "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["Event", "Step", "Increment", "Attempt", "Rollback", "Kind", "Idx1", "Idx2", "Val1", "Val2", "Val3", "Val4", "Val5", "Val6"])
                for st, inc, dmap, eq in seq_u:
                    for idx, nid in enumerate(phase_nids, start=1):
                        w.writerow(["LOP2_COMMIT", st, inc, 1, 0, "NODE", idx, nid, dmap[nid], dmap[nid], 0.0, 1.0, eq["lam"][nid], eq["lam"][nid]])
                    for e in sorted(quads):
                        for k in range(1, 5):
                            hv = eq["h_trial"][(e, k)]
                            w.writerow(["LOP2_COMMIT", st, inc, 1, 0, "GP", e, k, hv, hv, 0.0, 0.0, 0.0, 0.0])

            orig_fil = sl.parse_ascii_fil_nodal_u_rf
            try:
                recs_u = []
                for st, inc, dmap, eq in seq_u:
                    # Authentic INCR_U_MODE FIL reports incremental (du1, du2, dd, dlam) relative to immutable baseline!
                    u_rec = {
                        n: (
                            eq["u"][n][0] - eq_hold["u"][n][0],
                            eq["u"][n][1] - eq_hold["u"][n][1],
                            dmap[n] - eq_hold["d"][n],
                            eq["lam"][n] - eq_hold["lam"][n],
                        ) if n in dmap else (eq["u"][n][0] - eq_hold["u"][n][0], eq["u"][n][1] - eq_hold["u"][n][1])
                        for n in nodes
                    }
                    recs_u.append({"step": st, "increment": inc, "U": u_rec, "RF": dict(eq["rf"])})
                sl.parse_ascii_fil_nodal_u_rf = lambda _p, _r=recs_u: _r
                res_u = ctrl_mod.evaluate_hold_and_continuation_results(
                    incr_inp, run_u, "SYN_INCR_U", u2_hold, float(eq_hold["rf"][999999][1]),
                    eq_hold["e_elas"], eq_hold["e_frac"], eq_hold["e_elas"], eq_hold["e_frac"],
                    target_delta_u2_mm=0.01, transferred_state_npz_path=npz_p, independent_donor_review_approved=True,
                )
                self.assertTrue(res_u["passed"], res_u.get("reasons"))
                self.assertEqual(res_u["schedule_mode"], "GENUINE_INCR_U_2STEP_HOLD_ADVANCE")
                self.assertLessEqual(abs(res_u["energy_audit_CASE3_ENERGY_01"]["continuous_chain_ledger"]["chain_closure_error_kNmm"]), 1e-12)

                # 3. G05 Negative controls: swapped steps, malformed 3-step deck, missing Step-2 accepted increments
                bad_swapped = os.path.join(td, "SYN_SWAPPED.inp")
                with open(bad_swapped, "w", encoding="utf-8") as f:
                    f.write("*STEP, NAME=Step-1-Preload\n*END STEP\n*STEP, NAME=Step-3-Hold-Exact\n*END STEP\n*STEP, NAME=Step-2-Hold-RIKS\n*END STEP\n*STEP, NAME=Step-4-Advance\n*END STEP\n")
                r_sw = ctrl_mod.evaluate_hold_and_continuation_results(
                    bad_swapped, run_u, "SYN_INCR_U", u2_hold, float(eq_hold["rf"][999999][1]),
                    eq_hold["e_elas"], eq_hold["e_frac"], eq_hold["e_elas"], eq_hold["e_frac"],
                    transferred_state_npz_path=npz_p,
                )
                self.assertFalse(r_sw["passed"])

                bad_3step = os.path.join(td, "SYN_3STEP.inp")
                with open(bad_3step, "w", encoding="utf-8") as f:
                    f.write("*STEP, NAME=Step-1-Preload\n*END STEP\n*STEP, NAME=Step-3-Hold-Exact\n*END STEP\n*STEP, NAME=Step-4-Advance\n*END STEP\n")
                r_3s = ctrl_mod.evaluate_hold_and_continuation_results(
                    bad_3step, run_u, "SYN_INCR_U", u2_hold, float(eq_hold["rf"][999999][1]),
                    eq_hold["e_elas"], eq_hold["e_frac"], eq_hold["e_elas"], eq_hold["e_frac"],
                    transferred_state_npz_path=npz_p,
                )
                self.assertFalse(r_3s["passed"])
            finally:
                sl.parse_ascii_fil_nodal_u_rf = orig_fil

    def test_r6_g01_incr_u_full_field_reconstruction_and_g02_baseline_parity(self):
        """REV312-R5-G01 & G02: zero-increment nonzero-baseline identity, signed increments, healing/bounds rejection, baseline integrity, commit parity, uniform NSVARS=34."""
        import csv
        import numpy as np
        ctrl_mod = _load_mod("test_pkg312_r6_ctrl", os.path.join(SRC_DIR, "hpc_controller.py"))
        std_mod = _load_mod("test_pkg312_r6_std", os.path.join(SRC_DIR, "state_transfer_and_deck.py"))
        prep_mod = _load_mod(
            "test_pkg312_r6_prep",
            os.path.join(REPO_ROOT, "scripts", "validation", "prepare_case3_r5_incr_u_candidates.py"),
        )
        sl = ctrl_mod.sl

        with tempfile.TemporaryDirectory() as td:
            inp_p, _npz0, nodes, quads, nsets, phase_nids, _gp_keys, h_init, u2_hold, eq_hold, _eq_adv = _write_strip_fixture(td, sl)
            # Construct a nonzero-damage, nonzero-multiplier equilibrium baseline by clamping notch node slightly above unconstrained d
            u2_base = u2_hold
            lb_nonzero = {n: min(0.95, eq_hold["d"][n] + (0.08 if n == phase_nids[0] else 0.0)) for n in phase_nids}
            eq_base = _solve_strip_free_equilibrium(sl, nodes, quads, nsets, u2_base, h_init, lb_override=lb_nonzero)
            self.assertGreater(max(eq_base["d"].values()), 0.5)
            self.assertGreater(max(abs(v) for v in eq_base["lam"].values()), 1.0e-8)

            # Advance state at u2_base + 0.01 (signed dlam and positive dd with connected spatial crack growth)
            eq_adv = _solve_strip_free_equilibrium(sl, nodes, quads, nsets, u2_base + 0.01, eq_base["h_trial"], lb_override=eq_base["d"])
            self.assertGreater(max(eq_adv["d"][n] - eq_base["d"][n] for n in phase_nids), 1.0e-3)
            self.assertGreater(max(abs(eq_adv["lam"][n] - eq_base["lam"][n]) for n in phase_nids), 1.0e-8)
            incr_inp = os.path.join(td, "R6_CTRL_A.inp")
            incr_steps = std_mod.build_incremental_u_step_lines_validated(delta_u2_mm=0.01, rp_nid=999999)
            eqs = [[(ui, 2, 1.0), (999999, 2, -1.0)] for ui in nsets["N_UPPER_HOLE"]]
            std_mod.write_case3_incr_u_deck_hp(
                incr_inp, nodes, quads, {}, dict(nsets), eqs, prep_mod.PROPS_MAT, eq_base["h_trial"], incr_steps,
                u_base_by_nid=eq_base["u"], d_base_by_nid=eq_base["d"], lb_by_nid=eq_base["d"],
                ub_by_nid={n: 1.0 for n in phase_nids}, lam_base_by_nid=eq_base["lam"], hold_u2_mm=u2_base,
            )
            # Verify uniform NSVARS=34 & G02 elem-vs-U5 parity == 0.0
            val_ok = prep_mod._validate_incr_u_inp_strict(incr_inp, len(quads), len(phase_nids))
            self.assertEqual(val_ok["uniform_nsvars"], 34)
            self.assertEqual(val_ok["g02_elem_vs_u5_dbase_max_diff"], 0.0)

            # Negative control on G02/1426906: tampering U5 VARIABLES=22 fails offline validation
            bad_u5_inp = os.path.join(td, "R6_BAD_U5_V22.inp")
            with open(bad_u5_inp, "w", encoding="utf-8") as f:
                f.write(open(incr_inp, "r", encoding="utf-8").read().replace("TYPE=U5, PROPERTIES=14, COORDINATES=2, VARIABLES=34", "TYPE=U5, PROPERTIES=14, COORDINATES=2, VARIABLES=22"))
            with self.assertRaises(ValueError):
                prep_mod._validate_incr_u_inp_strict(bad_u5_inp, len(quads), len(phase_nids))

            def _save_npz(path, drop_key=None, dup_phase=False, nan_d=False, missing_u_node=False):
                all_n = sorted(nodes.keys())
                if missing_u_node:
                    all_n = all_n[:-1]
                p_n = list(phase_nids) + ([phase_nids[0]] if dup_phase else [])
                d_arr = np.array([eq_base["d"][n] for n in p_n], dtype=np.float64)
                if nan_d:
                    d_arr[0] = np.nan
                kw = {
                    "all_nids": np.array(all_n, dtype=np.int64),
                    "phase_nids": np.array(p_n, dtype=np.int64),
                    "u_mapped": np.array([eq_base["u"][n] for n in all_n], dtype=np.float64),
                    "d_mapped": d_arr,
                    "d_base": d_arr,
                    "lb_mapped": np.array([eq_base["d"][n] for n in p_n], dtype=np.float64),
                    "lam_init": np.array([eq_base["lam"][n] for n in p_n], dtype=np.float64),
                    "lam_base": np.array([eq_base["lam"][n] for n in p_n], dtype=np.float64),
                    "gp_eids": np.array([k[0] for k in sorted(_gp_keys)], dtype=np.int64),
                    "gp_kpts": np.array([k[1] for k in sorted(_gp_keys)], dtype=np.int64),
                    "h_mapped": np.array([eq_base["h_trial"][k] for k in sorted(_gp_keys)], dtype=np.float64),
                }
                if drop_key:
                    for dk in (drop_key if isinstance(drop_key, tuple) else (drop_key,)):
                        kw.pop(dk, None)
                np.savez(path, **kw)

            npz_ok = os.path.join(td, "R6_CTRL_A_transferred_state.npz")
            _save_npz(npz_ok)

            def _build_run(rdir, dd_hold_shift=0.0, dlam_hold_shift=0.0, snap_d_shift=0.0):
                os.makedirs(rdir, exist_ok=True)
                seq = [(1, 1, eq_base), (2, 1, eq_adv)]
                with open(os.path.join(rdir, "R6_CTRL_A.sta"), "w", encoding="utf-8") as f:
                    for st, inc, _eq in seq:
                        f.write("    %d     %d   1     0     2     2  1.000 1.000 1.000\n" % (st, inc))
                    f.write("\n THE ANALYSIS HAS COMPLETED SUCCESSFULLY\n")
                with open(os.path.join(rdir, "uel_energy_balance.csv"), "w", encoding="utf-8", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["Step", "Increment", "TotalTime", "StepTime", "E_elastic_kNmm", "E_fracture_kNmm", "E_total_kNmm"])
                    for st, inc, eq in seq:
                        w.writerow([st, inc, float(st), 1.0, eq["e_elas"], eq["e_frac"], eq["e_elas"] + eq["e_frac"]])
                with open(os.path.join(rdir, "uel_rollback_snapshots.csv"), "w", encoding="utf-8", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["Event", "Step", "Increment", "Attempt", "Rollback", "Kind", "Idx1", "Idx2", "Val1", "Val2", "Val3", "Val4", "Val5", "Val6"])
                    for st, inc, eq in seq:
                        for idx, nid in enumerate(phase_nids, start=1):
                            ds = (snap_d_shift if (st == 1 and idx == 1) else 0.0)
                            w.writerow(["LOP2_COMMIT", st, inc, 1, 0, "NODE", idx, nid, eq["d"][nid] + ds, eq["d"][nid] + ds, eq_base["d"][nid], 1.0, eq["lam"][nid], eq["lam"][nid]])
                        for e in sorted(quads):
                            for k in range(1, 5):
                                hv = eq["h_trial"][(e, k)]
                                w.writerow(["LOP2_COMMIT", st, inc, 1, 0, "GP", e, k, hv, hv, 0.0, 0.0, 0.0, 0.0])
                recs = []
                for st, inc, eq in seq:
                    u_rec = {}
                    for n in nodes:
                        du1 = eq["u"][n][0] - eq_base["u"][n][0]
                        du2 = eq["u"][n][1] - eq_base["u"][n][1]
                        if n in eq["d"]:
                            dd = (eq["d"][n] - eq_base["d"][n]) + (dd_hold_shift if (st == 1 and n == phase_nids[0]) else 0.0)
                            dl = (eq["lam"][n] - eq_base["lam"][n]) + (dlam_hold_shift if (st == 1 and n == phase_nids[0]) else 0.0)
                            u_rec[n] = (du1, du2, dd, dl)
                        else:
                            u_rec[n] = (du1, du2)
                    recs.append({"step": st, "increment": inc, "U": u_rec, "RF": dict(eq["rf"])})
                return recs

            orig_fil = sl.parse_ascii_fil_nodal_u_rf
            try:
                # (1) Zero-increment identity at Hold with nonzero d_base & lam_base + signed Advance increments -> PASS
                r_id = os.path.join(td, "r_identity")
                recs_id = _build_run(r_id)
                self.assertEqual(recs_id[0]["U"][phase_nids[0]], (0.0, 0.0, 0.0, 0.0))
                sl.parse_ascii_fil_nodal_u_rf = lambda _p, _r=recs_id: _r
                res_id = ctrl_mod.evaluate_hold_and_continuation_results(
                    incr_inp, r_id, "R6_CTRL_A", u2_base, float(eq_base["rf"][999999][1]),
                    eq_base["e_elas"], eq_base["e_frac"], eq_base["e_elas"], eq_base["e_frac"],
                    target_delta_u2_mm=0.01, transferred_state_npz_path=npz_ok, independent_donor_review_approved=True,
                )
                self.assertTrue(res_id["passed"], res_id.get("reasons"))
                self.assertTrue(res_id["hold_gate_passed"])

                # (2) Physical healing (negative delta_d below lb_mapped - 1e-7) -> REJECTED
                r_heal = os.path.join(td, "r_heal")
                recs_heal = _build_run(r_heal, dd_hold_shift=-1.0e-4)
                sl.parse_ascii_fil_nodal_u_rf = lambda _p, _r=recs_heal: _r
                res_heal = ctrl_mod.evaluate_hold_and_continuation_results(
                    incr_inp, r_heal, "R6_CTRL_A", u2_base, float(eq_base["rf"][999999][1]),
                    eq_base["e_elas"], eq_base["e_frac"], eq_base["e_elas"], eq_base["e_frac"],
                    target_delta_u2_mm=0.01, transferred_state_npz_path=npz_ok, independent_donor_review_approved=True,
                )
                self.assertFalse(res_heal["passed"])

                # (3) Total damage bound violation (d_base + dd > 1.0) -> REJECTED
                r_bnd = os.path.join(td, "r_bnd")
                recs_bnd = _build_run(r_bnd, dd_hold_shift=0.95)
                sl.parse_ascii_fil_nodal_u_rf = lambda _p, _r=recs_bnd: _r
                res_bnd = ctrl_mod.evaluate_hold_and_continuation_results(
                    incr_inp, r_bnd, "R6_CTRL_A", u2_base, float(eq_base["rf"][999999][1]),
                    eq_base["e_elas"], eq_base["e_frac"], eq_base["e_elas"], eq_base["e_frac"],
                    target_delta_u2_mm=0.01, transferred_state_npz_path=npz_ok, independent_donor_review_approved=True,
                )
                self.assertFalse(res_bnd["passed"])

                # (4) Reconstructed FIL vs LOP2_COMMIT parity mismatch -> REJECTED
                r_par = os.path.join(td, "r_par")
                recs_par = _build_run(r_par, snap_d_shift=1.0e-3)
                sl.parse_ascii_fil_nodal_u_rf = lambda _p, _r=recs_par: _r
                res_par = ctrl_mod.evaluate_hold_and_continuation_results(
                    incr_inp, r_par, "R6_CTRL_A", u2_base, float(eq_base["rf"][999999][1]),
                    eq_base["e_elas"], eq_base["e_frac"], eq_base["e_elas"], eq_base["e_frac"],
                    target_delta_u2_mm=0.01, transferred_state_npz_path=npz_ok, independent_donor_review_approved=True,
                )
                self.assertFalse(res_par["passed"])

                # (5) Missing, duplicate, incomplete, and non-finite baselines -> ALL REJECTED
                sl.parse_ascii_fil_nodal_u_rf = lambda _p, _r=recs_id: _r
                for tag, kw in (
                    ("missing_d", {"drop_key": ("d_base", "d_mapped")}),
                    ("missing_lam", {"drop_key": ("lam_base", "lam_init")}),
                    ("missing_u_node", {"missing_u_node": True}),
                    ("dup_phase", {"dup_phase": True}),
                    ("nan_d", {"nan_d": True}),
                ):
                    np_bad = os.path.join(td, "bad_%s.npz" % tag)
                    _save_npz(np_bad, **kw)
                    rb = ctrl_mod.evaluate_hold_and_continuation_results(
                        incr_inp, r_id, "R6_CTRL_A", u2_base, float(eq_base["rf"][999999][1]),
                        eq_base["e_elas"], eq_base["e_frac"], eq_base["e_elas"], eq_base["e_frac"],
                        target_delta_u2_mm=0.01, transferred_state_npz_path=np_bad, independent_donor_review_approved=True,
                    )
                    self.assertFalse(rb["passed"], "Expected fail-closed baseline rejection for %s" % tag)
            finally:
                sl.parse_ascii_fil_nodal_u_rf = orig_fil

    def test_r6_g02_strict_validator_rejects_missing_u13_and_duplicate_ids(self):
        """REV312-R6-G02: _validate_incr_u_inp_strict checks U13 header when tris exist and rejects duplicate/mismatched IDs."""
        import importlib.util
        import tempfile

        mod_path = os.path.join(REPO_ROOT, "scripts", "validation", "prepare_case3_r5_incr_u_candidates.py")
        spec = importlib.util.spec_from_file_location("prep_r5_g02_test", mod_path)
        prep = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prep)

        ctrl_inp = os.path.join(
            PKG312_DIR, "n2_r5_incr_u_candidates", "c3_control_a_same_mesh", "PK_C3_CTRL_A_SAME_MESH_INCR_U.inp"
        )
        n2_inp = os.path.join(
            PKG312_DIR, "n2_r5_incr_u_candidates", "n2_lvl2_existing", "PK_C3_STAGE_N2_LVL2_INCR_U.inp"
        )
        # Positive controls on real Control A and N2 decks (N2 contains both U11 quads and U13 tris)
        v_ctrl = prep._validate_incr_u_inp_strict(ctrl_inp, 4671, 4812)
        self.assertEqual(v_ctrl["uniform_nsvars"], 34)
        self.assertEqual(v_ctrl["g02_elem_vs_u5_dbase_max_diff"], 0.0)
        v_n2 = prep._validate_incr_u_inp_strict(n2_inp, 6360, 6076)
        self.assertEqual(v_n2["uniform_nsvars"], 34)
        self.assertEqual(v_n2["g02_elem_vs_u5_dbase_max_diff"], 0.0)

        with open(n2_inp, "r", encoding="utf-8") as fh:
            n2_text = fh.read()
        with tempfile.TemporaryDirectory() as td:
            # 1) Missing/wrong U13 VARIABLES header while U13 elements exist -> reject
            bad_u13 = os.path.join(td, "bad_u13.inp")
            old_u13 = "*USER ELEMENT, NODES=3, TYPE=U13, PROPERTIES=8, COORDINATES=2, VARIABLES=34, UNSYMM"
            self.assertIn(old_u13, n2_text)
            with open(bad_u13, "w", encoding="utf-8") as fh:
                fh.write(n2_text.replace(old_u13, old_u13.replace("VARIABLES=34", "VARIABLES=22")))
            with self.assertRaises(ValueError):
                prep._validate_incr_u_inp_strict(bad_u13, 6360, 6076)

            # 2) Duplicate *NODE ID -> reject
            bad_dup_node = os.path.join(td, "bad_dup_node.inp")
            lines = n2_text.splitlines(True)
            out_lines = []
            duped = False
            in_node = False
            for ln in lines:
                out_lines.append(ln)
                if ln.strip().upper().startswith("*NODE") and not in_node:
                    in_node = True
                elif in_node and not duped and ln.strip() and not ln.strip().startswith("*"):
                    out_lines.append(ln)
                    duped = True
            with open(bad_dup_node, "w", encoding="utf-8") as fh:
                fh.writelines(out_lines)
            with self.assertRaises(ValueError):
                prep._validate_incr_u_inp_strict(bad_dup_node, 6360, 6076)

            # 3) Duplicate *ELEMENT physical ID -> reject
            bad_dup_el = os.path.join(td, "bad_dup_el.inp")
            out_lines = []
            duped = False
            in_el = False
            for ln in lines:
                out_lines.append(ln)
                if ln.strip().upper().startswith("*ELEMENT") and "TYPE=U11" in ln.upper():
                    in_el = True
                elif in_el and not duped and ln.strip() and not ln.strip().startswith("*"):
                    out_lines.append(ln)
                    duped = True
            with open(bad_dup_el, "w", encoding="utf-8") as fh:
                fh.writelines(out_lines)
            with self.assertRaises(ValueError):
                prep._validate_incr_u_inp_strict(bad_dup_el, 6360, 6076)

    def test_n1_res_audit_r1_strict_connected_and_active_metrics_regression(self):
        """REV312-N1RES-LIVE-G01/G02: fail on legacy connected_elem_ids omission, enforce cardinality, report nonzero halo/core h."""
        import importlib.util

        mod_path = os.path.join(REPO_ROOT, "scripts", "validation", "audit_n1_res_1427007_streaming.py")
        spec = importlib.util.spec_from_file_location("audit_n1_res_r1_test", mod_path)
        aud = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(aud)

        all_elems = {
            1: [1, 2, 3, 4],
            2: [3, 4, 5, 6],
            3: [7, 8, 9, 10],
        }
        d_field = {
            1: 0.9, 2: 0.85, 3: 0.72, 4: 0.65, 5: 0.2, 6: 0.1,
            7: 0.60, 8: 0.10, 9: 0.05, 10: 0.02,
        }
        elem_h = {1: 0.11, 2: 0.12, 3: 0.18}
        front_halo_set = {2, 3}
        front_halo_above_half_l0 = {3}

        # Positive control: nonzero connected cluster -> non-zero core h, connected halo broken, and total active halo broken
        front_ok = {"connected_elements": [1, 2], "connected_elem_count": 2}
        res = aud.extract_strict_connected_and_active_metrics(
            front_ok, all_elems, d_field, elem_h, front_halo_set, front_halo_above_half_l0, thresh=0.5, l0_mm=0.285
        )
        self.assertEqual(res["conn_elems_sorted"], [1, 2])
        self.assertEqual(res["active_elems_sorted"], [1, 2, 3])
        self.assertEqual(res["conn_halo_broken_count"], 1)
        self.assertEqual(res["conn_halo_broken_ids"], [2])
        self.assertEqual(res["active_halo_broken_count"], 2)
        self.assertEqual(res["active_halo_broken_ids"], [2, 3])
        self.assertEqual(res["active_halo_broken_gt_half_l0_count"], 1)
        self.assertAlmostEqual(res["conn_core_h_max_mm"], 0.12, places=12)
        self.assertAlmostEqual(res["active_core_h_max_mm"], 0.18, places=12)
        self.assertGreater(res["conn_core_h_max_mm"], 0.0)

        # Regression negative control (the original G01/G02 bug): dict with legacy 'connected_elem_ids' without 'connected_elements' MUST fail
        front_legacy_bug = {"connected_elem_ids": [1, 2], "connected_elem_count": 2}
        with self.assertRaises(KeyError):
            aud.extract_strict_connected_and_active_metrics(
                front_legacy_bug, all_elems, d_field, elem_h, front_halo_set, front_halo_above_half_l0
            )

        # Cardinality mismatch negative control
        front_mismatch = {"connected_elements": [1], "connected_elem_count": 2}
        with self.assertRaises(ValueError):
            aud.extract_strict_connected_and_active_metrics(
                front_mismatch, all_elems, d_field, elem_h, front_halo_set, front_halo_above_half_l0
            )

    def test_preflight_detects_missing_runtime_manifest_and_guard(self):
        """1427076 recovery: preflight_package49_authorization fails closed on missing manifest/runtime dependencies."""
        from pathlib import Path
        from types import SimpleNamespace
        from unittest import mock
        from scripts.hpc import mode1_execution_gate as gate
        from scripts.hpc import preflight_package49_authorization as pre

        n2_dir = Path(PKG312_DIR) / "n2_res_adaptive"
        man_p = n2_dir / "M1_MC_C3_N2_RES_R2_AUTHORIZATION.json"
        batch, man_key, _files = gate.validate_manifest(man_p)

        with tempfile.TemporaryDirectory() as td:
            scratch = Path(td) / "scratch"
            scratch.mkdir()
            home_dir = Path(td) / "home"
            cfg_p = home_dir / ".config/adaptive-remeshing/notifications.env"
            cfg_p.parent.mkdir(parents=True, exist_ok=True)
            cfg_p.write_text("T=1\n", encoding="utf-8")

            for fn in list(batch["files"].keys()) + ["M1_MC_C3_N2_RES_R2_AUTHORIZATION.json"]:
                (scratch / fn).write_bytes((n2_dir / fn).read_bytes())

            real_path_cls = Path
            class _ScratchPath(type(Path())):
                def __new__(cls, *args, **kwargs):
                    if args and str(args[0]).startswith("/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_res_adaptive"):
                        rel = str(args[0]).split("/mode1_312_case3_n2_res_adaptive_r2", 1)[-1].lstrip("/")
                        return real_path_cls(scratch / rel) if rel else real_path_cls(scratch)
                    return real_path_cls(*args, **kwargs)

            def _fake_run(cmd, **_kw):
                if cmd[:2] == ["qstat", "-f"]:
                    return SimpleNamespace(returncode=0, stdout="", stderr="")
                if cmd[:2] == ["qstat", "-Qf"]:
                    return SimpleNamespace(returncode=0, stdout="queue_type = Route\nenabled = True\nstarted = True\nnormal_imfdfkmq\n", stderr="")
                return SimpleNamespace(returncode=0, stdout="", stderr="")

            def _fake_run_shell(script, expected_status=0):
                import re as _re
                m = _re.search(r"export CAPTURE=([^\r\n]+)", script)
                if m:
                    cap_p = Path(m.group(1).strip())
                    if "notify_submitted" in script:
                        cap_p.write_text(" - SUBMITTED]\n - STARTED]\n - COMPLETED]\n - COMPLETED]\n - FAILED]\n - TERMINATED]\n", encoding="utf-8")
                    elif "exit 0" in script:
                        cap_p.write_text(" - COMPLETED]\n", encoding="utf-8")
                    elif "exit 1" in script:
                        cap_p.write_text(" - FAILED]\n", encoding="utf-8")
                    elif "kill -TERM" in script:
                        cap_p.write_text(" - TERMINATED]\n", encoding="utf-8")
                return ""

            payload = {
                "files": batch["files"],
                "manifest_filename": "M1_MC_C3_N2_RES_R2_AUTHORIZATION.json",
                "manifest_sha256": man_key,
                "command_sha256": batch["jobs"][0]["command_sha256"],
                "submission_queue": "entry_imfdfkmq",
                "batch": batch,
            }
            orig_stat = real_path_cls.stat
            with mock.patch.object(pre, "Path", _ScratchPath), \
                 mock.patch.object(pre.subprocess, "run", side_effect=_fake_run), \
                 mock.patch.object(pre.subprocess, "call", return_value=0), \
                 mock.patch.object(pre, "run_shell", side_effect=_fake_run_shell), \
                 mock.patch.object(pre.shutil, "which", return_value="/usr/sbin/sendmail"), \
                 mock.patch.object(_ScratchPath, "home", return_value=home_dir), \
                 mock.patch.object(real_path_cls, "stat", lambda self_p, **kw: SimpleNamespace(st_mode=0o100600) if str(self_p).endswith("notifications.env") else orig_stat(self_p, **kw)):
                # Positive control: all runtime dependencies present
                ok = pre.check(payload)
                self.assertTrue(ok["passed"])

                # Negative control 1: missing manifest JSON on scratch (exact 1427076 defect)
                (scratch / "M1_MC_C3_N2_RES_R2_AUTHORIZATION.json").unlink()
                with self.assertRaisesRegex(RuntimeError, "Missing staged runtime dependency"):
                    pre.check(payload)

                # Negative control 2: manifest present with wrong hash
                (scratch / "M1_MC_C3_N2_RES_R2_AUTHORIZATION.json").write_text("{}", encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "Staged manifest hash mismatch"):
                    pre.check(payload)

                # Negative control 3: missing manifest detected via PBS regex even without manifest_filename key
                payload_no_key = dict(payload)
                payload_no_key.pop("manifest_filename")
                (scratch / "M1_MC_C3_N2_RES_R2_AUTHORIZATION.json").unlink()
                with self.assertRaisesRegex(RuntimeError, "Missing staged runtime dependency"):
                    pre.check(payload_no_key)

    def test_n2_res_activation_metrics_separates_586_and_1173(self):
        from scripts.validation import audit_n2_res_streaming as an2

        all_elems = {
            1: [1, 2, 3, 4],     # already Hold active
            2: [3, 4, 5, 6],     # newly activated in 586 ONLY
            3: [5, 6, 7, 8],     # newly activated in BOTH 586 & 1173 (overlap)
            4: [7, 8, 9, 10],    # newly activated in 1173 ONLY (inherited halo descendant)
            5: [9, 10, 11, 12],  # inactive
        }
        d_field = {1: 1.0, 2: 1.0, 3: 0.9, 4: 0.9, 5: 0.8, 6: 0.8, 7: 0.6, 8: 0.6, 9: 0.2, 10: 0.2, 11: 0.0, 12: 0.0}
        elem_h = {1: 0.10, 2: 0.12, 3: 0.13, 4: 0.14, 5: 0.25}
        front = {
            "connected_elements": [1, 2, 3],
            "connected_elem_count": 3,
        }
        res = an2.extract_n2_res_activation_metrics(
            front,
            all_elems,
            d_field,
            elem_h,
            hold_active_set={1},
            causal_newly_refined_586={2, 3},
            n1_halo_descendants_1173={3, 4},
        )
        self.assertEqual(res["conn_elem_count"], 3)
        self.assertEqual(res["active_elem_count"], 4)
        self.assertEqual(res["new_conn_elem_count"], 2)
        self.assertEqual(res["new_active_elem_count"], 3)
        self.assertEqual(res["new_conn_in_586_ids"], [2, 3])
        self.assertEqual(res["new_conn_in_1173_ids"], [3])
        self.assertEqual(res["new_active_in_1173_ids"], [3, 4])
        self.assertEqual(res["new_conn_in_overlap_279_count"], 1)
        self.assertEqual(res["new_conn_in_n2_only_307_count"], 1)
        self.assertAlmostEqual(res["conn_core_h_max_mm"], 0.13, places=12)

        # Must fail closed if Hold-active element is included ONLY because hold_active_set is empty vs set
        res_inherited_only = an2.extract_n2_res_activation_metrics(
            {"connected_elements": [1, 4], "connected_elem_count": 2},
            {1: [1, 2, 3, 4], 4: [7, 8, 9, 10]},
            {1: 1.0, 2: 1.0, 3: 0.9, 4: 0.9, 7: 0.6, 8: 0.6, 9: 0.2, 10: 0.2},
            {1: 0.10, 4: 0.14},
            hold_active_set={1},
            causal_newly_refined_586={2, 3},
            n1_halo_descendants_1173={3, 4},
        )
        self.assertEqual(res_inherited_only["new_conn_in_586_count"], 0)
        self.assertEqual(res_inherited_only["new_conn_in_1173_count"], 1)

    def test_n1_res_ctrl_same_mesh_preparation_identity(self):
        from pathlib import Path
        ctrl_dir = (
            Path(REPO_ROOT)
            / "models"
            / "pandey_kumar_mode1"
            / "312_method_c_case3_n2_n3_hpc"
            / "n1_res_ctrl_same_mesh"
        )
        audit_p = ctrl_dir / "n1_res_ctrl_preparation_audit.json"
        if not audit_p.is_file():
            self.skipTest("n1_res_ctrl_preparation_audit.json not present")
        audit = json.loads(audit_p.read_text(encoding="utf-8"))
        self.assertEqual(audit["donor_pbs_job_id"], "1427007.mmaster02")
        self.assertEqual(audit["donor_step_inc"], [2, 800])
        self.assertEqual(audit["donor_chronological_sequence_index"], 801)
        self.assertEqual(audit["n_elems"], 12208)
        self.assertEqual(audit["n_gps"], 39991)
        self.assertLess(abs(audit["eval_state_rf2_diff_pct"]), 1e-8)
        self.assertLess(audit["t0_audit"]["max_free_mech_residual_kN"], 1e-9)
        self.assertEqual(audit["t0_audit"]["mpc_kinematic_err_mm"], 0.0)
        self.assertFalse(audit["submission_authorized"])
        man = json.loads((ctrl_dir / "M1_MC_C3_N1_CTRL_AUTHORIZATION.json").read_text(encoding="utf-8"))
        self.assertEqual([j["id"] for j in man["jobs"]], ["M1_MC_C3_N1_CTRL_DC", "M1_MC_C3_N1_CTRL_SOLVE"])

    def test_n2_res_r3_option1_preparation_and_lb_independence(self):
        from pathlib import Path
        r3_dir = (
            Path(REPO_ROOT)
            / "models"
            / "pandey_kumar_mode1"
            / "312_method_c_case3_n2_n3_hpc"
            / "n2_res_r3_adaptive"
        )
        audit_p = r3_dir / "n2_res_r3_preparation_audit.json"
        if not audit_p.is_file():
            self.skipTest("n2_res_r3_preparation_audit.json not present")
        audit = json.loads(audit_p.read_text(encoding="utf-8"))
        self.assertEqual(audit["donor_pbs_job_id"], "1427007.mmaster02")
        self.assertEqual(audit["donor_chronological_sequence_index"], 801)
        rt = audit["roundtrip_reconstruction_parity"]
        self.assertLessEqual(rt["max_u_diff_mm"], 1e-14)
        self.assertLessEqual(rt["max_d_base_diff"], 1e-14)
        self.assertEqual(rt["max_u5_vs_u11_d_base_diff"], 0.0)
        self.assertLessEqual(rt["max_lb_diff"], 1e-14)
        self.assertLessEqual(rt["max_lam_diff"], 1e-14)
        self.assertLessEqual(rt["max_h_mapped_diff"], 1e-14)
        lbi = audit["lb_independence_audit"]
        self.assertGreater(lbi["max_d_eq_minus_lb"], 0.1)
        self.assertGreater(lbi["nodes_with_d_eq_gt_lb_1e7"], 1000)
        self.assertGreaterEqual(lbi["min_d_eq_minus_lb"], -1e-12)
        res = audit["reconstructed_inp_seven_residuals"]
        self.assertLess(res["max_free_mech_residual_kN"], 1e-12)
        self.assertLess(res["max_dirichlet_rf_residual_kN"], 1e-12)
        self.assertLess(res["rp_coupling_residual_kN"], 1e-12)
        self.assertEqual(res["mpc_kinematic_err_mm"], 0.0)
        self.assertLess(res["stationarity_inf_kNmm"], 1e-12)
        self.assertLess(res["phi_inf_kNmm"], 1e-12)
        self.assertLess(res["feasibility_violation"], 1e-12)
        self.assertEqual(audit["common_point_no_healing_35236"]["violations_below_neg_1e7"], 0)
        self.assertEqual(audit["history_temporal_semantics_audit"]["n_gps"], 41334)
        self.assertFalse(audit["submission_authorized"])
        man = json.loads((r3_dir / "M1_MC_C3_N2_RES_R3_AUTHORIZATION.json").read_text(encoding="utf-8"))
        self.assertEqual([j["id"] for j in man["jobs"]], ["M1_MC_C3_N2_RES_R3_DC", "M1_MC_C3_N2_RES_R3_SOLVE"])

    def test_1427145_n1_ctrl_solve_and_1427194_r3_dc_audit(self):
        from pathlib import Path
        prep_src = (Path(REPO_ROOT) / "scripts" / "validation" / "prepare_case3_n2_res_r3_adaptive.py").read_text(encoding="utf-8")
        self.assertNotIn("or True", prep_src)
        ev145 = Path(REPO_ROOT) / "results" / "validation" / "evidence_stage_n2_1427145_n1_ctrl_solve_pass"
        ev194 = Path(REPO_ROOT) / "results" / "validation" / "evidence_stage_n2_1427194_n2_res_r3_dc_pass"
        audit_p = ev145 / "n1_ctrl_1427145_audit.json"
        if not audit_p.is_file():
            self.skipTest("n1_ctrl_1427145_audit.json not present")
        audit = json.loads(audit_p.read_text(encoding="utf-8"))
        ctrl = audit["job_1427145_n1_ctrl_solve"]
        self.assertEqual(ctrl["pbs_job_id"], "1427145.mmaster02")
        self.assertEqual(ctrl["exit_status"], 0)
        self.assertEqual(ctrl["accepted_increments_total"], 234)
        self.assertEqual(ctrl["lop2_commit_events"], 234)
        self.assertEqual(ctrl["lop2_commit_coverage_pct"], 100.0)
        self.assertLess(abs(ctrl["hold_rf2_diff_pct"]), 1e-6)
        self.assertGreater(ctrl["terminal_inc233"]["e_fracture_kNmm"], 0.03)
        self.assertGreaterEqual(ctrl["max_across_234_incs"]["min_delta_d_committed"], -1e-9)
        self.assertGreater(ctrl["key_frame_audits"][-1]["connected_tip_0p5_x_mm"], 18.0)
        for tag in ("job_1427145_n1_ctrl_solve", "job_1427194_n2_res_r3_dc"):
            w = audit[tag]["dat_warnings"]
            self.assertEqual(w["banner_warning_count"], 10)
            self.assertEqual(sum(w["categories"].values()), 10)
            self.assertEqual(w["error_count"], 0)
        w141 = audit["warning_reconciliation_1427141"]
        self.assertEqual(w141["banner_warning_count"], 10)
        self.assertEqual(sum(w141["categories"].values()), 10)
        rec194 = json.loads((ev194 / "N2_DATACHECK_RECEIPT.json").read_text(encoding="utf-8"))
        self.assertTrue(rec194["passed"])
        self.assertEqual(rec194["dc_rc"], 0)
        r1_p = ev145 / "n1_ctrl_1427145_audit_r1.json"
        if r1_p.is_file():
            r1 = json.loads(r1_p.read_text(encoding="utf-8"))
            term = r1["terminal_inc233"]
            self.assertAlmostEqual(term["solver_lpf_from_sta"], 1.02, places=6)
            self.assertAlmostEqual(term["uel_step_time"], 11.363906, places=6)
            self.assertGreater(term["lpf_exact_from_u2_inc"], 1.02)
            self.assertLess(abs(r1["step2_signed_energy_defect_kNmm"]), 5e-4)
            self.assertTrue((ev145 / "n1_ctrl_1427145_trajectory.csv").is_file())

    def test_1427313_n2_res_r3_live_hold_and_halo_penetration_audit(self):
        from pathlib import Path
        ev313 = Path(REPO_ROOT) / "results" / "validation" / "evidence_stage_n2_1427313_n2_res_r3_solve"
        audit_p = ev313 / "n2_res_r3_1427313_scientific_audit.json"
        if not audit_p.is_file():
            self.skipTest("n2_res_r3_1427313_scientific_audit.json not present")
        a = json.loads(audit_p.read_text(encoding="utf-8"))
        self.assertEqual(a["pbs_job_id"], "1427313.mmaster02")
        self.assertEqual(a["exit_status"], 1)
        self.assertEqual(a["accepted_increments_total"], 213)
        self.assertEqual(a["lop2_commit_events"], 213)
        self.assertEqual(a["lop2_commit_coverage_pct"], 100.0)
        self.assertTrue(a["hold_gate"]["passed"])
        self.assertLess(abs(a["hold_gate"]["diff_vs_donor_pct"]), 5.0)
        self.assertLess(a["hold_gate"]["hold_free_mech_residual_kN"], 1e-11)
        self.assertTrue(a["advance_gate"]["causal_halo_penetration_gate_passed"])
        self.assertGreater(a["advance_gate"]["connected_tip_0p5_growth_past_live_hold_mm"], 2.0)
        self.assertGreater(a["advance_gate"]["terminal_connected_0p5_intersection_with_586"], 0)
        self.assertGreater(a["advance_gate"]["terminal_connected_0p9_intersection_with_586"], 0)
        self.assertFalse(a["advance_gate"]["full_schedule_lpf_1p0_completed"])
        self.assertGreaterEqual(a["max_across_213_accepted_incs"]["min_delta_d_committed"], -1e-9)
        self.assertTrue((ev313 / "n2_res_r3_1427313_trajectory.csv").is_file())

    def test_1427313_qa06_to_qa10_donor212_stall_and_n3_res_stopped_candidate(self):
        import csv
        from pathlib import Path
        ev145 = Path(REPO_ROOT) / "results" / "validation" / "evidence_stage_n2_1427145_n1_ctrl_solve_pass"
        t145_r2 = ev145 / "n1_ctrl_1427145_trajectory_r2.csv"
        self.assertTrue(t145_r2.is_file())
        rows145 = list(csv.DictReader(t145_r2.open("r", encoding="utf-8")))
        inc172 = [r for r in rows145 if r["step"] == "2" and r["inc"] == "172"]
        self.assertEqual(len(inc172), 1)
        self.assertEqual(inc172[0]["chronological_branch"], "RIKS_RELOADING_PAST_HOLD_U2")

        ev313 = Path(REPO_ROOT) / "results" / "validation" / "evidence_stage_n2_1427313_n2_res_r3_solve"
        qa_p = ev313 / "n2_res_r3_1427313_complete_qa_and_donor212_audit.json"
        self.assertTrue(qa_p.is_file())
        qa = json.loads(qa_p.read_text(encoding="utf-8"))
        qa07 = qa["qa07_hold_evaluator_reconciliation"]
        self.assertEqual(qa07["convention_a_nodal_corner_max_ge_0p5"]["offline_eq_connected_elems"], 293)
        self.assertEqual(qa07["convention_a_nodal_corner_max_ge_0p5"]["live_hold_connected_elems"], 293)
        self.assertEqual(qa07["convention_b_uel_elem_avg_sdv1_ge_0p5"]["offline_eq_elem_avg_connected_elems"], 254)
        self.assertEqual(qa07["convention_b_uel_elem_avg_sdv1_ge_0p5"]["live_hold_sdv1_connected_elems"], 254)
        self.assertEqual(qa07["common_35236_no_healing"]["violations_vs_donor1427007_lt_neg_1e7"], 0)
        self.assertEqual(qa07["common_35236_no_healing"]["violations_vs_offline_eq_lt_neg_1e7"], 0)
        self.assertEqual(qa["qa08_rollback_counts"]["rollback_count_at_last_accepted_inc_212"], 15)
        self.assertEqual(qa["qa08_rollback_counts"]["rollback_restore_pairs_in_complete_execution_record"], 19)
        self.assertEqual(qa["live_hold_history_law"]["activated_h_gp_count"], 6808)
        self.assertLess(qa["live_hold_history_law"]["max_abs_diff_vs_max_h_mapped_psi_plus"], 1e-12)
        self.assertEqual(len(qa["causal_halo_60_activated_elements"]), 60)
        for rec in qa["causal_halo_60_activated_elements"]:
            self.assertLess(rec["hold_sdv1_dmax"], 0.5)
            self.assertIsNotNone(rec["parent_n1_eid"])
        d212 = qa["donor_212_authentication"]
        self.assertTrue(d212["qualified_for_cycle3_offline_preparation"])
        self.assertEqual(d212["qa09_sequence_namespace"]["cycle2_preserved_remesh_time"], 801)
        self.assertEqual(d212["qa09_sequence_namespace"]["cycle3_local_accepted_sequence_index"], 213)
        self.assertTrue(d212["qa09_sequence_namespace"]["failed_inc213_excluded"])
        self.assertLess(d212["reconstructed_metrics"]["float64_u_precision_recovery"]["recovered_f64_max_free_mech_kN"], 1e-12)
        self.assertTrue(qa["inc_213_stall_diagnostic"]["global_inc212_offline_stationarity_at_fixed_u2"]["is_stationary_below_1e9"])

        n3_dir = Path(REPO_ROOT) / "models" / "pandey_kumar_mode1" / "312_method_c_case3_n2_n3_hpc" / "n3_res_adaptive"
        n3a = json.loads((n3_dir / "n3_res_preparation_audit.json").read_text(encoding="utf-8"))
        n3m = json.loads((n3_dir / "M1_MC_C3_N3_RES_AUTHORIZATION.json").read_text(encoding="utf-8"))
        self.assertFalse(n3m["submission_authorized"])
        self.assertFalse(n3m["datacheck_authorized"])
        self.assertFalse(n3m["solve_authorized"])
        self.assertTrue(n3m["promotion_stopped"])
        self.assertEqual(n3m["historical_cumulative_pbs_submissions"], 131)
        self.assertEqual(n3a["pbs_submissions_executed"], 0)
        self.assertTrue(n3a["promotion_stopped"])
        self.assertFalse(n3a["datacheck_release_requested"])
        self.assertLess(abs(n3a["frozen_d_elastic_transfer_continuity"]["diff_vs_donor_pct"]), 1.0)
        self.assertFalse(n3a["serialized_roundtrip_and_7res_verification"]["hold_within_5pct"])
        self.assertLess(n3a["serialized_roundtrip_and_7res_verification"]["max_free_mech_residual_kN"], 1e-12)
        self.assertTrue(n3a["common_point_healing_audit"]["offline_equilibrated_d_minus_donor_accepted_d"]["passes_1e7_no_healing_gate"])
        self.assertFalse(n3a["common_point_healing_audit"]["restart_lb_minus_donor_accepted_d"]["passes_1e7_no_healing_gate"])

    def test_conservative_parent_lb_synthetic_and_multipass_invariants(self):
        from pathlib import Path
        src_dir = str(Path(REPO_ROOT) / "models" / "pandey_kumar_mode1" / "312_method_c_case3_n2_n3_hpc" / "src")
        if src_dir not in sys.path:
            sys.path.insert(0, src_dir)
        import numpy as np
        import conformal_f1852_remesher as cfr
        import state_transfer_and_deck as std

        # Build 3x1 quad strip with unchanged Q4, +cross Q4, -cross Q4, constant/linear, and d=1.0 notch
        nodes = {
            1: (0.0, 0.0), 2: (1.0, 0.0), 3: (2.0, 0.0), 4: (3.0, 0.0),
            5: (0.0, 1.0), 6: (1.0, 1.0), 7: (2.0, 1.0), 8: (3.0, 1.0),
        }
        quads = {1: (1, 2, 6, 5), 2: (2, 3, 7, 6), 3: (3, 4, 8, 7)}
        tris = {}

        # Case A: Constant & linear exactness (max_lift == 0.0)
        d_lin = {n: min(1.0, 0.1 * xy[0] + 0.2 * xy[1]) for n, xy in nodes.items()}
        r1 = cfr.refine_mesh_conformal_once(nodes, quads, tris, [1, 2], d_lin)
        lb_lin, aud_lin = cfr.transfer_conservative_parent_lb(
            nodes, quads, tris, d_lin, r1["nodes"], r1["quads"], r1["tris"],
            eval_fn=std.sl._eval_fe_field_at_points, return_audit=True,
        )
        self.assertEqual(aud_lin["lifted_nodes_count"], 0)
        self.assertEqual(aud_lin["exact_unchanged_donor_max_diff"], 0.0)

        # Case B: Both signs of bilinear cross-term g + d=1.0 cap + multi-pass T3 splits + interior/edge/vertex check
        d_cross = {1: 1.0, 2: 0.2, 3: 0.8, 4: 0.0, 5: 0.2, 6: 0.9, 7: 0.1, 8: 0.0}
        # Pass 1 refines elem 1 (creates Q4+T3 transition in elem 2, leaves elem 3 untouched)
        p1 = cfr.refine_mesh_conformal_once(nodes, quads, tris, [1], d_cross)
        # Pass 2 splits a T3 transition child inside elem 2 AND Q4 child inside elem 1
        t3_targets = sorted(p1["tris"].keys())[:2]
        p2 = cfr.refine_mesh_conformal_once(p1["nodes"], p1["quads"], p1["tris"], t3_targets, p1["d_by_nid"])
        # Pass 3 splits newly created descendant T3s again (multi-pass T3 chain!)
        t3_p2 = sorted(p2["tris"].keys())[-2:]
        p3 = cfr.refine_mesh_conformal_once(p2["nodes"], p2["quads"], p2["tris"], t3_p2, p2["d_by_nid"])

        lb_p3, aud_p3 = cfr.transfer_conservative_parent_lb(
            nodes, quads, tris, d_cross, p3["nodes"], p3["quads"], p3["tris"],
            eval_fn=std.sl._eval_fe_field_at_points, return_audit=True,
        )
        self.assertEqual(aud_p3["exact_unchanged_donor_max_diff"], 0.0)
        # Unchanged element 3 nodes (4, 8) keep exact donor values
        self.assertEqual(lb_p3[4], d_cross[4])
        self.assertEqual(lb_p3[8], d_cross[8])
        # Bounds strictly [0, 1]
        for v in lb_p3.values():
            self.assertGreaterEqual(v, 0.0)
            self.assertLessEqual(v, 1.0)
        # Check dense interior, edge, and vertex points across every descendant element
        test_pts = []
        for dct in (p3["quads"], p3["tris"]):
            for c in dct.values():
                xy = np.array([p3["nodes"][n] for n in c], dtype=np.float64)
                if len(c) == 3:
                    for i in range(6):
                        for j in range(6 - i):
                            w = np.array([i, j, 5 - i - j], dtype=np.float64) / 5.0
                            test_pts.append(w @ xy)
                else:
                    for u in np.linspace(-1.0, 1.0, 5):
                        for v in np.linspace(-1.0, 1.0, 5):
                            w = np.array([0.25*(1-u)*(1-v), 0.25*(1+u)*(1-v), 0.25*(1+u)*(1+v), 0.25*(1-u)*(1+v)])
                            test_pts.append(w @ xy)
        pts_arr = np.array(test_pts, dtype=np.float64)
        d0_e, ok0 = std.sl._eval_fe_field_at_points(nodes, quads, tris, d_cross, pts_arr)
        lb_e, ok1 = std.sl._eval_fe_field_at_points(p3["nodes"], p3["quads"], p3["tris"], lb_p3, pts_arr)
        self.assertTrue(np.all(ok0) and np.all(ok1))
        self.assertGreaterEqual(float(np.min(lb_e - d0_e)), -1e-10)

    def test_qa11_13_conservative_lb_r1_and_n3_early_r1_artifacts(self):
        from pathlib import Path
        ev313 = Path(REPO_ROOT) / "results" / "validation" / "evidence_stage_n2_1427313_n2_res_r3_solve"
        qa11 = json.loads((ev313 / "n3_res_qa11_qa12_qa13_reconciliation.json").read_text(encoding="utf-8"))
        self.assertEqual(qa11["qa11_gp_count_reconciliation"]["physical_gps"], 47699)
        self.assertEqual(qa11["qa11_gp_count_reconciliation"]["audit_total_gps"], 47699)
        self.assertLess(qa11["qa12_gp_extrapolation_and_clamping_provenance"]["max_extrapolation_distance"], 0.422650)
        self.assertFalse(qa11["qa13_mesh_shape_extrema_localization"]["any_worst_shape_inside_3mm_halo"])

        lb_ver = json.loads((ev313 / "n3_res_conservative_lb_r1_verification.json").read_text(encoding="utf-8"))
        self.assertEqual(lb_ver["sample_count"], 40929)
        self.assertEqual(lb_ver["before_legacy_violations_lt_neg_1e7"], 2)
        self.assertEqual(lb_ver["after_conservative_r1_violations_lt_neg_1e7"], 0)
        self.assertGreaterEqual(lb_ver["after_conservative_r1_min_diff"], -1e-7)

        e_dir = Path(REPO_ROOT) / "models" / "pandey_kumar_mode1" / "312_method_c_case3_n2_n3_hpc" / "n3_early_r1_adaptive"
        ea = json.loads((e_dir / "n3_early_r1_preparation_audit.json").read_text(encoding="utf-8"))
        em = json.loads((e_dir / "M1_MC_C3_N3_EARLY_R1_AUTHORIZATION.json").read_text(encoding="utf-8"))
        self.assertFalse(em["submission_authorized"])
        self.assertEqual(em["historical_cumulative_pbs_submissions"], 131)
        self.assertEqual(ea["pbs_submissions_executed"], 0)
        self.assertEqual(ea["candidate_gate_status"], "READY_FOR_DATACHECK_REVIEW")
        self.assertEqual(ea["donor_authentication"]["donor_step_inc"], [2, 124])
        self.assertEqual(ea["donor_authentication"]["odb_halo_hits_in_586"], [12578])
        self.assertTrue(ea["coupled_equilibration_and_7res"]["hold_within_5pct"])
        self.assertLess(abs(ea["coupled_equilibration_and_7res"]["hold_rf2_diff_vs_donor_pct"]), 1.0)
        self.assertLess(ea["coupled_equilibration_and_7res"]["seven_residuals"]["max_free_mech_residual_kN"], 1e-12)
        self.assertTrue(ea["common_point_healing_audit"]["healing_gate_1e7_passed"])
        self.assertEqual(ea["common_point_healing_audit"]["restart_lb_minus_donor_accepted_d"]["violations_below_neg_1e7"], 0)
        self.assertEqual(ea["mesh_and_transfer"]["gp_history_transfer"]["fallback_total_count"], 0)

    def test_conservative_parent_lb_fail_closed_no_mutable_descendant(self):
        from pathlib import Path
        src_dir = str(Path(REPO_ROOT) / "models" / "pandey_kumar_mode1" / "312_method_c_case3_n2_n3_hpc" / "src")
        if src_dir not in sys.path:
            sys.path.insert(0, src_dir)
        import conformal_f1852_remesher as cfr
        import state_transfer_and_deck as std

        nodes = {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0)}
        quads = {1: (1, 2, 3, 4)}
        tris = {}
        d_saddle = {1: 0.9, 2: 0.0, 3: 0.9, 4: 0.0}
        # Split across 2-4 without adding a center node -> +0.45 deficit on original vertices only
        recv_tris = {1: (1, 2, 4), 2: (2, 3, 4)}
        with self.assertRaises(RuntimeError) as ctx:
            cfr.transfer_conservative_parent_lb(
                nodes, quads, tris, d_saddle, nodes, {}, recv_tris,
                eval_fn=std.sl._eval_fe_field_at_points,
            )
        self.assertIn("fail-closed", str(ctx.exception))

    def test_n3_early_r1_preflight_qa15_to_qa17_and_dc_1427381_receipt(self):
        from pathlib import Path
        ev313 = Path(REPO_ROOT) / "results" / "validation" / "evidence_stage_n2_1427313_n2_res_r3_solve"
        pref = json.loads((ev313 / "n3_early_r1_preflight_qa15_qa16_qa17_audit.json").read_text(encoding="utf-8"))
        self.assertTrue(pref["QA15_dense_serialized_lower_bound"]["passed"])
        self.assertEqual(pref["QA15_dense_serialized_lower_bound"]["violations_below_minus_1e7"], 0)
        self.assertGreater(pref["QA15_dense_serialized_lower_bound"]["dense_samples_total"], 500000)
        self.assertTrue(pref["QA16_original_donor_preservation"]["passed"])
        self.assertFalse(pref["QA16_original_donor_preservation"]["donor_fallback_triggered_on_n3_early_r1"])
        self.assertEqual(pref["QA16_original_donor_preservation"]["original_nodes_modified_gt_1e13"], [])
        self.assertTrue(pref["QA17_serialized_deck_roundtrip_and_7res"]["passed"])
        self.assertLess(pref["QA17_serialized_deck_roundtrip_and_7res"]["roundtrip_field_errors"]["vs_equilibrium_checkpoint"]["h_gp_max_rel_diff"], 1e-14)
        self.assertEqual(pref["QA19_early_halo_resolution_distribution"]["new_3mm_halo_elements"], 769)
        self.assertEqual(pref["QA19_early_halo_resolution_distribution"]["elements_exceeding_0p5_count"], 224)

        ev1381 = Path(REPO_ROOT) / "results" / "validation" / "evidence_stage_n3_1427381_n3_early_r1_dc_pass"
        rec = json.loads((ev1381 / "N2_DATACHECK_RECEIPT.json").read_text(encoding="utf-8"))
        aud = json.loads((ev1381 / "n3_early_r1_dc_1427381_audit.json").read_text(encoding="utf-8"))
        self.assertTrue(rec["passed"])
        self.assertEqual(rec["pbs_job_id"], "1427381.mmaster02")
        self.assertEqual(rec["dc_rc"], 0)
        self.assertTrue(rec["license_corroboration"]["corroborating_attribution_pass"])
        self.assertEqual(aud["exit_status"], 0)
        self.assertEqual(aud["dat_reconciliation"]["errors"], 0)
        self.assertEqual(aud["dat_reconciliation"]["total_warnings"], 10)
        self.assertEqual(aud["dat_reconciliation"]["sum_classified_warning_blocks"], 10)
        self.assertEqual(aud["cumulative_pbs_submissions_after"], 132)


if __name__ == "__main__":
    unittest.main()
