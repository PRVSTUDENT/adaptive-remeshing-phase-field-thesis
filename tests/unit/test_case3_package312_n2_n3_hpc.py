# -*- coding: utf-8 -*-
"""Offline verification tests for Method C Case 3 Package 312 (N1 provenance, N2 remesh/transfer/deck, N3 controller)."""

from __future__ import division, print_function

import csv
import hashlib
import importlib.util
import json
import os
import tempfile
import unittest

import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG312_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc")
N2_PKG_DIR = os.path.join(PKG312_DIR, "n2_package")
EVIDENCE_N1_DIR = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n1_imfd026_r1")


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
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


class TestPackage312MethodCCase3N2N3(unittest.TestCase):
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
            "test_pkg312_sl",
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
        self.assertNotEqual(
            rem["donor_mesh_audit_M3_MESH_02"]["canonical_mesh_sha256"],
            rem["receiver_mesh_audit_M3_MESH_02"]["canonical_mesh_sha256"],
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

        self.assertEqual(_sha256_upper(inp_path), "8E745D66EE68EFFC27468205FD56E417A18B08423B249822BFD46BF49C669690")
        self.assertEqual(txt.count("*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION"), 2)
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

    def test_n2_hpc_bundle_and_pbs_contracts(self):
        manifest_path = os.path.join(N2_PKG_DIR, "M1_MC_C3_STAGE_N2_AUTHORIZATION.json")
        with open(manifest_path, "r", encoding="utf-8") as f:
            man = json.load(f)

        self.assertFalse(man["automatic_retry"])
        self.assertEqual(man["max_submissions"], 2)
        self.assertEqual(man["historical_cumulative_pbs_submissions"], 113)
        self.assertEqual(man["remote_run_dir"], "/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_n3_hpc")
        self.assertEqual(len(man["jobs"]), 2)
        self.assertEqual(man["jobs"][0]["cpus"], 1)
        self.assertEqual(man["jobs"][0]["memory_gb"], 16)
        self.assertEqual(man["jobs"][0]["walltime_hours"], 1)
        self.assertEqual(man["jobs"][1]["walltime_hours"], 8)

        for fn, expected_sha in man["files"].items():
            fp = os.path.join(N2_PKG_DIR, fn)
            self.assertEqual(_sha256_upper(fp).lower(), expected_sha.lower())
        for job in man["jobs"]:
            expected_cmd_sha = hashlib.sha256(job["command"].encode("utf-8")).hexdigest().lower()
            self.assertEqual(job["command_sha256"].lower(), expected_cmd_sha)

        for pbs_name in ("submit_M1_MC_C3_STAGE_N2_DC.pbs", "submit_M1_MC_C3_STAGE_N2_SOLVE.pbs"):
            with open(os.path.join(N2_PKG_DIR, pbs_name), "r", encoding="utf-8") as f:
                pbs_txt = f.read()
            self.assertIn("#PBS -m abe", pbs_txt)
            self.assertIn('if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi', pbs_txt)
            self.assertIn("job_notifications.sh", pbs_txt)
            self.assertIn("notification_install_terminal_trap", pbs_txt)
            self.assertIn("notify_start", pbs_txt)
            self.assertIn("/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_n3_hpc", pbs_txt)

    def test_sequential_campaign_controller_cycle_cap_and_hold_gate(self):
        ctrl_mod = _load_mod(
            "test_pkg312_ctrl",
            os.path.join(PKG312_DIR, "src", "hpc_controller.py"),
        )
        with tempfile.TemporaryDirectory() as td:
            ctrl = ctrl_mod.Case3SequentialCampaignController(td, max_cycles=4)
            res = ctrl.prepare_next_cycle_from_accepted_donor(
                5,
                os.path.join(EVIDENCE_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR.inp"),
                os.path.join(EVIDENCE_N1_DIR, "PK_C3_STAGE_N1_C0_CONSTR_terminal_donor_state.npz"),
            )
            self.assertTrue(res["stopped"])
            self.assertIn("CYCLE_CAP_REACHED", res["reason"])

            # Synthetic Hold gate pass vs fail check
            run_dir = os.path.join(td, "syn_run")
            os.makedirs(run_dir, exist_ok=True)
            recv_inp = os.path.join(N2_PKG_DIR, "PK_C3_STAGE_N2_C1_CONSTR.inp")
            mesh = ctrl_mod.sl.parse_case3_mesh_and_sets_from_inp(recv_inp)
            rp_nid = int(mesh["nsets"]["N_RP"][0])
            phase_nids = sorted(set(n for c in list(mesh["quads"].values()) + list(mesh["tris"].values()) for n in c))

            def _write_syn_outputs(hold_rf2_kN):
                with open(os.path.join(run_dir, "SYN.sta"), "w", encoding="utf-8") as f:
                    f.write("Abaqus/Standard\n")
                    f.write("      1     1   1     0     1     1  1.00       1.00       1.000\n")
                    f.write("      2     1   1     0     1     1  1.50       1.50       0.500\n")
                with open(os.path.join(run_dir, "uel_energy_balance.csv"), "w", encoding="utf-8", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["Step", "Increment", "TotalTime", "StepTime", "E_elastic_kNmm", "E_fracture_kNmm", "E_total_kNmm"])
                    w.writerow([1, 1, 1.0, 1.0, 0.1200, 0.0100, 0.1300])
                    w.writerow([2, 1, 1.5, 0.5, 0.1500, 0.0180, 0.1680])
                with open(os.path.join(run_dir, "uel_rollback_snapshots.csv"), "w", encoding="utf-8", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["Event", "Step", "Increment", "Attempt", "Rollback", "Kind", "Idx1", "Idx2", "Val1", "Val2", "Val3", "Val4", "Val5", "Val6"])
                    for stp in (1, 2):
                        w.writerow(["LOP2_COMMIT", stp, 1, 1, 0, "NODE", 1, phase_nids[0], 0.0, 0.2 if stp == 1 else 0.4, 0.2, 1.0, 0.0, 0.0])
                        w.writerow(["LOP2_COMMIT", stp, 1, 1, 0, "GP", 1, 1, 0.0, 1.0 if stp == 1 else 1.2, 0.0, 0.0, 0.0, 0.0])
                ctrl_mod.sl.parse_ascii_fil_nodal_u_rf = lambda _p: [
                    {"step": 1, "increment": 1, "U": {rp_nid: (0.0, 0.05753526875958086)}, "RF": {rp_nid: (0.0, hold_rf2_kN)}},
                    {"step": 2, "increment": 1, "U": {rp_nid: (0.0, 0.06753526875958086)}, "RF": {rp_nid: (0.0, 3.80)}},
                ]

            orig_fil = ctrl_mod.sl.parse_ascii_fil_nodal_u_rf
            try:
                _write_syn_outputs(4.15)  # -0.67% diff -> pass
                ok_res = ctrl_mod.evaluate_hold_and_continuation_results(
                    recv_inp, run_dir, "SYN",
                    0.05753526875958086, 4.178104169212716,
                    0.12019417314058958, 0.009987123251905951,
                    0.12003270525372967, 0.010001816050840296,
                )
                self.assertTrue(ok_res["hold_gate_passed"])
                self.assertTrue(ok_res["passed"])

                _write_syn_outputs(3.80)  # -9.05% diff -> fail Hold gate
                bad_res = ctrl_mod.evaluate_hold_and_continuation_results(
                    recv_inp, run_dir, "SYN",
                    0.05753526875958086, 4.178104169212716,
                    0.12019417314058958, 0.009987123251905951,
                    0.12003270525372967, 0.010001816050840296,
                )
                self.assertFalse(bad_res["hold_gate_passed"])
                self.assertFalse(bad_res["passed"])
            finally:
                ctrl_mod.sl.parse_ascii_fil_nodal_u_rf = orig_fil


if __name__ == "__main__":
    unittest.main()
