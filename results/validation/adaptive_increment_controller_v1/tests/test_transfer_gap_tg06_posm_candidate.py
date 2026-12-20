#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression test suite for isolated Method C transfer-fix candidate:
  results/validation/adaptive_increment_controller_v1/transfer_gap_tg06_posm_candidate.py

Covers:
  T1: Tri -> Quad exact H0 transfer (explicitly rejects GAP-TG-06 H0/3 attenuation)
  T2: Quad -> Tri linear gradient transfer via M_k(xi, eta) (rejects unweighted 4-GP mean)
  T3: Tri -> Tri identity transfer (shortcut & bypass) + (eid, 0) key support
  T4: FIX-13 slit-flank isolation (upper vs lower flanks for gx <= slit_a0)
  T5: Fail-closed missing/invalid donor keys + unclipped same-flank boundary fallback
  T6: Exact POS_M(eps) plane-strain constitutive verification for Q4 and T3 (tension/compression/shear)
  T7: H := max(H_transferred, POS_M_receiver) projection & explicit Q4+T3 energy accounting
  T8: Isolated candidate non-mutation guard (frozen EXP_V5_R1 hash & live targets untouched)
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from results.validation.adaptive_increment_controller_v1 import (  # noqa: E402
    transfer_gap_tg06_posm_candidate as cand,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


class TestTransferGapTg06PosmCandidate(unittest.TestCase):
    def test_t1_tri_to_quad_preserves_exact_h0_no_div3(self) -> None:
        """T1: Donor T3 with H0=12.0 -> Receiver Q4 inside T3 must get 12.0 (NOT 4.0 = 12/3)."""
        donor_mesh = {
            "nodes": {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (0.0, 1.0)},
            "quads": {},
            "tris": {10: [1, 2, 3]},
        }
        receiver_mesh = {
            "nodes": {
                101: (0.10, 0.10),
                102: (0.30, 0.10),
                103: (0.30, 0.30),
                104: (0.10, 0.30),
            },
            "quads": {20: [101, 102, 103, 104]},
            "tris": {},
        }
        donor_h = {(10, 1): 12.0}
        res = cand.transfer_gp_history_gap_tg06_fixed(
            donor_mesh=donor_mesh,
            donor_history_dict=donor_h,
            receiver_mesh=receiver_mesh,
            slit_y=-10.0,
            slit_a0=-10.0,
            bin_size=0.5,
        )
        self.assertEqual(res["tri_host_reads"], 4)
        self.assertEqual(res["quad_host_reads"], 0)
        for gp in range(1, 5):
            val = res["transferred_history_dict"][(20, gp)]
            self.assertAlmostEqual(val, 12.0, places=12)
            self.assertNotAlmostEqual(val, 4.0, places=6)

    def test_t2_quad_to_tri_reproduces_linear_gradient_not_mean(self) -> None:
        """T2: Donor Q4 with linear H(x,y) = 10 + 6x + 4y -> off-center T3 gets exact H(x_c, y_c)."""
        # Unit square [0, 1]^2
        donor_mesh = {
            "nodes": {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0)},
            "quads": {1: [1, 2, 3, 4]},
            "tris": {},
        }
        q = cand.Q_GAUSS
        # Evaluate linear field H(x,y) = 10 + 6x + 4y at the 4 quad Gauss points
        donor_h = {}
        for gp_idx, (xi, eta) in enumerate(cand.QUAD_GP_LOCAL, start=1):
            x = 0.5 * (xi + 1.0)
            y = 0.5 * (eta + 1.0)
            donor_h[(1, gp_idx)] = 10.0 + 6.0 * x + 4.0 * y
        quad_mean = sum(donor_h.values()) / 4.0  # 15.0

        # Receiver triangle whose centroid lies inside the GP box [-q, q]^2 but off-center:
        # centroid = (0.70, 0.65) -> xi = 0.40 <= q, eta = 0.30 <= q
        receiver_mesh = {
            "nodes": {
                10: (0.60, 0.55),
                11: (0.80, 0.60),
                12: (0.70, 0.80),
            },
            "quads": {},
            "tris": {5: [10, 11, 12]},
        }
        xc = (0.60 + 0.80 + 0.70) / 3.0
        yc = (0.55 + 0.60 + 0.80) / 3.0
        expected_h = 10.0 + 6.0 * xc + 4.0 * yc  # 16.80

        res = cand.transfer_gp_history_gap_tg06_fixed(
            donor_mesh=donor_mesh,
            donor_history_dict=donor_h,
            receiver_mesh=receiver_mesh,
            limiter_mode="convex_clamp",
            slit_y=-10.0,
            slit_a0=-10.0,
            bin_size=0.5,
        )
        got = res["transferred_history_dict"][(5, 1)]
        self.assertAlmostEqual(got, expected_h, places=10)
        self.assertGreater(abs(got - quad_mean), 1.0)
        self.assertEqual(res["quad_host_reads"], 1)

    def test_t3_tri_to_tri_identity_and_zero_based_key_compat(self) -> None:
        """T3: Tri -> Tri preserves exact history with shortcut, bypass, and (eid, 0) key."""
        mesh = {
            "nodes": {1: (0.0, 0.0), 2: (0.5, 0.0), 3: (0.25, 0.5)},
            "quads": {},
            "tris": {7: [1, 2, 3]},
        }
        for key_tuple in ((7, 1), (7, 0)):
            for bypass in (False, True):
                res = cand.transfer_gp_history_gap_tg06_fixed(
                    donor_mesh=mesh,
                    donor_history_dict={key_tuple: 3.14159},
                    receiver_mesh=mesh,
                    bypass_same_mesh_shortcut=bypass,
                    slit_y=-10.0,
                    slit_a0=-10.0,
                    bin_size=0.25,
                )
                self.assertAlmostEqual(res["transferred_history_dict"][(7, 1)], 3.14159, places=12)

    def test_t4_fix13_slit_flank_isolation(self) -> None:
        """T4: Upper and lower slit flanks at y=0.5, x <= 0.5 never cross-contaminate."""
        donor_mesh = {
            "nodes": {
                # Lower flank quad [0, 0.5] x [0.0, 0.5]
                1: (0.0, 0.0), 2: (0.5, 0.0), 3: (0.5, 0.5), 4: (0.0, 0.5),
                # Upper flank quad [0, 0.5] x [0.5, 1.0] (duplicate slit nodes 5, 6)
                5: (0.0, 0.5), 6: (0.5, 0.5), 7: (0.5, 1.0), 8: (0.0, 1.0),
            },
            "quads": {1: [1, 2, 3, 4], 2: [5, 6, 7, 8]},
            "tris": {},
        }
        donor_h = {
            (1, 1): 1.0, (1, 2): 1.0, (1, 3): 1.0, (1, 4): 1.0,
            (2, 1): 99.0, (2, 2): 99.0, (2, 3): 99.0, (2, 4): 99.0,
        }
        # Receiver triangles sitting tightly on opposite sides of the slit y=0.5
        receiver_mesh = {
            "nodes": {
                10: (0.10, 0.499), 11: (0.30, 0.499), 12: (0.20, 0.480),
                20: (0.10, 0.500), 21: (0.30, 0.500), 22: (0.20, 0.520),
            },
            "quads": {},
            "tris": {100: [10, 11, 12], 200: [20, 21, 22]},
            "coincident_slit_pairs": [(10, 20), (11, 21)],
        }
        res = cand.transfer_gp_history_gap_tg06_fixed(
            donor_mesh=donor_mesh,
            donor_history_dict=donor_h,
            receiver_mesh=receiver_mesh,
            slit_y=0.5,
            slit_a0=0.5,
            bin_size=0.1,
        )
        self.assertAlmostEqual(res["transferred_history_dict"][(100, 1)], 1.0, places=12)
        self.assertAlmostEqual(res["transferred_history_dict"][(200, 1)], 99.0, places=12)
        self.assertEqual(res["cross_flank_violations"], 0)

    def test_t5_fail_closed_missing_keys_and_unclipped_fallback(self) -> None:
        """T5: Missing donor tri key raises KeyError (no silent 0.0); tiny boundary overhang uses unclipped fallback."""
        donor_mesh = {
            "nodes": {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (0.0, 1.0)},
            "quads": {},
            "tris": {1: [1, 2, 3]},
        }
        receiver_inside = {
            "nodes": {10: (0.1, 0.1), 11: (0.3, 0.1), 12: (0.1, 0.3)},
            "quads": {},
            "tris": {10: [10, 11, 12]},
        }
        # Missing donor key -> MUST fail closed with KeyError
        with self.assertRaises(KeyError):
            cand.transfer_gp_history_gap_tg06_fixed(
                donor_mesh=donor_mesh,
                donor_history_dict={},
                receiver_mesh=receiver_inside,
                slit_y=-10.0,
                slit_a0=-10.0,
                bin_size=0.5,
            )

        # Negative donor value -> MUST fail closed with ValueError
        with self.assertRaises(ValueError):
            cand.transfer_gp_history_gap_tg06_fixed(
                donor_mesh=donor_mesh,
                donor_history_dict={(1, 1): -0.01},
                receiver_mesh=receiver_inside,
                slit_y=-10.0,
                slit_a0=-10.0,
                bin_size=0.5,
            )

        # Slight boundary overhang (centroid y = -0.002 outside donor bbox [0, 1]) ->
        # unclipped fallback resolves host tri 1 (c_dist = 0.002 <= 0.05) instead of failing bbox skip!
        receiver_overhang = {
            "nodes": {20: (0.2, -0.002), 21: (0.4, -0.002), 22: (0.3, -0.002)},
            "quads": {},
            "tris": {20: [20, 21, 22]},
        }
        res_fb = cand.transfer_gp_history_gap_tg06_fixed(
            donor_mesh=donor_mesh,
            donor_history_dict={(1, 1): 7.5},
            receiver_mesh=receiver_overhang,
            slit_y=-10.0,
            slit_a0=-10.0,
            bin_size=0.5,
        )
        self.assertEqual(res_fb["fallback_count"], 1)
        self.assertAlmostEqual(res_fb["transferred_history_dict"][(20, 1)], 7.5, places=12)

        # Far-outside point -> MUST fail closed with ValueError
        receiver_far = {
            "nodes": {30: (5.0, 5.0), 31: (5.1, 5.0), 32: (5.0, 5.1)},
            "quads": {},
            "tris": {30: [30, 31, 32]},
        }
        with self.assertRaises(ValueError):
            cand.transfer_gp_history_gap_tg06_fixed(
                donor_mesh=donor_mesh,
                donor_history_dict={(1, 1): 7.5},
                receiver_mesh=receiver_far,
                slit_y=-10.0,
                slit_a0=-10.0,
                bin_size=0.5,
            )

    def test_t6_exact_pos_m_formula_q4_and_t3(self) -> None:
        """T6: Verifies Q4 & T3 POS_M match f42_mixed_uel plane-strain split in tension, compression, shear."""
        E, nu = 210.0, 0.30
        c11_0, c12_0, c33_0 = cand.lame_plane_strain_constants(E, nu)

        # Mixed mesh: 1 unit-square Q4 + 1 adjacent right triangle T3 (area 0.5)
        mesh = {
            "nodes": {
                1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0),
                5: (2.0, 0.0),
            },
            "quads": {1: [1, 2, 3, 4]},
            "tris": {2: [2, 5, 3]},
        }

        # Case A: Uniaxial tension in y: u1 = 0, u2 = eps22 * y (eps22 = +0.01)
        eps_t = 0.01
        u_tens = {nid: (0.0, eps_t * y) for nid, (_x, y) in mesh["nodes"].items()}
        d_zero = {nid: 0.0 for nid in mesh["nodes"]}
        mech_t = cand.compute_receiver_gp_mechanics_and_energies(mesh, u_tens, d_zero, E_GPa=E, nu=nu)
        expected_pos_t = 0.5 * c12_0 * (eps_t ** 2) + c33_0 * (eps_t ** 2)
        expected_psi_t = 0.5 * c11_0 * (eps_t ** 2)
        self.assertAlmostEqual(mech_t["domain_area"], 1.5, places=12)
        for gp in range(1, 5):
            self.assertAlmostEqual(mech_t["pos_m_dict"][(1, gp)], expected_pos_t, places=12)
        self.assertAlmostEqual(mech_t["pos_m_dict"][(2, 1)], expected_pos_t, places=12)
        self.assertAlmostEqual(mech_t["elastic_energy_undamaged"], 1.5 * expected_psi_t, places=12)

        # Case B: Pure volumetric compression: u1 = -0.01*x, u2 = -0.01*y -> tr(eps) < 0 -> E_POS = 0
        eps_c = -0.01
        u_comp = {nid: (eps_c * x, eps_c * y) for nid, (x, y) in mesh["nodes"].items()}
        mech_c = cand.compute_receiver_gp_mechanics_and_energies(mesh, u_comp, d_zero, E_GPa=E, nu=nu)
        expected_pos_c = c33_0 * (eps_c ** 2 + eps_c ** 2)  # NO C12_0 term since E_POS == 0
        self.assertAlmostEqual(mech_c["pos_m_dict"][(1, 1)], expected_pos_c, places=12)
        self.assertAlmostEqual(mech_c["pos_m_dict"][(2, 1)], expected_pos_c, places=12)

        # Case C: Simple shear: u1 = 0.02*y, u2 = 0 -> gamma12 = 0.02, e12 = 0.01 -> POS_M = 2*C33_0*e12^2
        u_shear = {nid: (0.02 * y, 0.0) for nid, (_x, y) in mesh["nodes"].items()}
        mech_s = cand.compute_receiver_gp_mechanics_and_energies(mesh, u_shear, d_zero, E_GPa=E, nu=nu)
        expected_pos_s = c33_0 * (2.0 * (0.01 ** 2))
        self.assertAlmostEqual(mech_s["pos_m_dict"][(1, 2)], expected_pos_s, places=12)
        self.assertAlmostEqual(mech_s["pos_m_dict"][(2, 1)], expected_pos_s, places=12)

    def test_t7_pos_m_consistency_projection_and_energy_accounting(self) -> None:
        """T7: Verifies H := max(H_tr, POS_M) lift when under-estimated, invariance when above, and energy integrals."""
        mesh = {
            "nodes": {
                1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0),
                5: (2.0, 0.0),
            },
            "quads": {1: [1, 2, 3, 4]},
            "tris": {2: [2, 5, 3]},
        }
        # Uniform tensile strain eps22 = 0.005 -> POS_M = 0.5*c12_0*eps^2 + c33_0*eps^2
        eps = 0.005
        u_nodal = {nid: (0.0, eps * y) for nid, (_x, y) in mesh["nodes"].items()}
        # Non-zero uniform damage d = 0.25 -> AT2 fracture density = Gc * (0.5 * d^2 / l0)
        d_nodal = {nid: 0.25 for nid in mesh["nodes"]}

        _, c12_0, c33_0 = cand.lame_plane_strain_constants()
        pos_m_exact = 0.5 * c12_0 * (eps ** 2) + c33_0 * (eps ** 2)

        # Case 1: Donor history BELOW POS_M on Q4 (half of POS_M) and ABOVE POS_M on T3 (2x POS_M)
        donor_h_mixed = {
            (1, 1): 0.5 * pos_m_exact,
            (1, 2): 0.5 * pos_m_exact,
            (1, 3): 0.5 * pos_m_exact,
            (1, 4): 0.5 * pos_m_exact,
            (2, 1): 2.0 * pos_m_exact,
        }
        out = cand.transfer_and_project_receiver_state(
            donor_mesh=mesh,
            donor_history_dict=donor_h_mixed,
            receiver_mesh=mesh,
            receiver_u_nodal=u_nodal,
            receiver_d_nodal=d_nodal,
            slit_y=-10.0,
            slit_a0=-10.0,
            bin_size=0.5,
        )
        acct = out["energy_and_consistency_accounting"]
        self.assertEqual(acct["num_gps_total"], 5)
        self.assertEqual(acct["num_gps_activated_by_posm"], 4)  # All 4 Q4 GPs raised; T3 unchanged
        self.assertAlmostEqual(acct["pos_m_inconsistency_before_max"], 0.5 * pos_m_exact, places=12)
        self.assertEqual(acct["pos_m_inconsistency_after_max"], 0.0)
        self.assertAlmostEqual(acct["max_h_raise"], 0.5 * pos_m_exact, places=12)
        # Integral lift = area(Q4=1.0) * (0.5 * pos_m_exact)
        self.assertAlmostEqual(acct["h_activation_delta_integral"], 1.0 * 0.5 * pos_m_exact, places=12)
        self.assertAlmostEqual(out["consistent_history_dict"][(2, 1)], 2.0 * pos_m_exact, places=12)
        # AT2 fracture energy exact for constant d=0.25 over area=1.5:
        expected_efrac = 1.5 * cand.DEFAULT_GC_KN_MM * (0.5 * (0.25 ** 2) / cand.DEFAULT_L0_MM)
        self.assertAlmostEqual(acct["fracture_energy_at2"], expected_efrac, places=12)
        self.assertAlmostEqual(
            acct["total_internal_energy"],
            acct["elastic_energy_degraded"] + acct["fracture_energy_at2"],
            places=12,
        )

        # Case 2: Donor history strictly >= POS_M everywhere -> zero activation
        donor_h_high = {k: 3.0 * pos_m_exact for k in donor_h_mixed}
        out_high = cand.transfer_and_project_receiver_state(
            donor_mesh=mesh,
            donor_history_dict=donor_h_high,
            receiver_mesh=mesh,
            receiver_u_nodal=u_nodal,
            receiver_d_nodal=d_nodal,
            slit_y=-10.0,
            slit_a0=-10.0,
            bin_size=0.5,
        )
        acct_h = out_high["energy_and_consistency_accounting"]
        self.assertEqual(acct_h["num_gps_activated_by_posm"], 0)
        self.assertEqual(acct_h["max_h_raise"], 0.0)
        self.assertAlmostEqual(acct_h["h_activation_delta_integral"], 0.0, places=15)

    def test_t9_v19_h_transfer_interpolated_not_element_max(self) -> None:
        """V19: max_preserving must not floor receiver H to the host-element maximum;
        H comes from donor local interpolation (capped at the interpolated value) and
        the transferred E_fr proxy stays within 2% of the donor integral."""
        donor_mesh = {
            "nodes": {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0)},
            "quads": {10: [1, 2, 3, 4]},
            "tris": {},
        }
        donor_h = {(10, 1): 0.10, (10, 2): 0.90, (10, 3): 0.20, (10, 4): 0.30}
        receiver_mesh = {
            "nodes": {101: (0.25, 0.25), 102: (0.75, 0.25),
                      103: (0.75, 0.75), 104: (0.25, 0.75)},
            "quads": {20: [101, 102, 103, 104]},
            "tris": {},
        }
        res_plain = cand.transfer_gp_history_gap_tg06_fixed(
            donor_mesh=donor_mesh, donor_history_dict=donor_h,
            receiver_mesh=receiver_mesh, slit_y=-10.0, slit_a0=-10.0, bin_size=0.5,
            max_preserving=False,
        )
        res_mp = cand.transfer_gp_history_gap_tg06_fixed(
            donor_mesh=donor_mesh, donor_history_dict=donor_h,
            receiver_mesh=receiver_mesh, slit_y=-10.0, slit_a0=-10.0, bin_size=0.5,
            max_preserving=True,
        )
        self.assertEqual(res_mp["transferred_history_dict"],
                         res_plain["transferred_history_dict"])
        self.assertEqual(res_mp["max_preserving_raised_count"], 0)
        self.assertEqual(res_mp["h_transfer_policy"], "donor_local_interpolation_cap")
        vals = list(res_mp["transferred_history_dict"].values())
        self.assertLess(max(vals), 0.90 - 1e-6)  # never raised to host-element max

        # E_fr proxy = integral of H over the domain; identical mesh bypasses shortcut
        # through the interpolation path and must stay within 2% of the donor integral.
        mesh = {
            "nodes": {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0)},
            "quads": {1: [1, 2, 3, 4]},
            "tris": {},
        }
        u_nodal = {nid: (0.0, 0.0) for nid in mesh["nodes"]}
        d_nodal = {nid: 0.25 for nid in mesh["nodes"]}
        h_dict = {(1, 1): 0.40, (1, 2): 0.44, (1, 3): 0.46, (1, 4): 0.42}
        out = cand.transfer_and_project_receiver_state(
            donor_mesh=mesh, donor_history_dict=h_dict, receiver_mesh=mesh,
            receiver_u_nodal=u_nodal, receiver_d_nodal=d_nodal,
            slit_y=-10.0, slit_a0=-10.0, bin_size=0.5,
            bypass_same_mesh_shortcut=True,
            max_preserving=True,
        )
        mech = cand.compute_receiver_gp_mechanics_and_energies(
            receiver_mesh=mesh, u_nodal=u_nodal, d_nodal=d_nodal,
        )
        donor_integral = sum(float(mech["gp_weights"][k]) * h_dict[k]
                             for k in mech["gp_weights"])
        rec_integral = float(out["energy_and_consistency_accounting"]["h_integral_transferred"])
        self.assertLessEqual(abs(rec_integral - donor_integral) / donor_integral, 0.02)

    def test_t10_v20_plain_d_transfer_efr_proxy_within_2pct_donor(self) -> None:
        """V20: plain donor d interpolation (max_preserving=False) with H interpolation
        cap transfers a nonmatching 2x2 submesh with E_fr proxy within 2% of donor."""
        donor_mesh = {
            "nodes": {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0)},
            "quads": {1: [1, 2, 3, 4]},
            "tris": {},
        }
        rec_nodes = {101: (0.0, 0.0), 102: (0.5, 0.0), 103: (1.0, 0.0),
                     104: (1.0, 0.5), 105: (0.5, 0.5), 106: (0.0, 0.5),
                     107: (0.0, 1.0), 108: (0.5, 1.0), 109: (1.0, 1.0)}
        receiver_mesh = {
            "nodes": rec_nodes,
            "quads": {11: [101, 102, 105, 106], 12: [102, 103, 104, 105],
                      13: [106, 105, 108, 107], 14: [105, 104, 109, 108]},
            "tris": {},
        }
        u_donor = {n: (0.0, 0.0) for n in donor_mesh["nodes"]}
        d_donor = {n: 0.25 for n in donor_mesh["nodes"]}
        h_donor = {(1, 1): 0.40, (1, 2): 0.44, (1, 3): 0.46, (1, 4): 0.42}
        u_rec = {n: (0.0, 0.0) for n in rec_nodes}
        d_rec = {n: 0.25 for n in rec_nodes}
        out = cand.transfer_and_project_receiver_state(
            donor_mesh=donor_mesh, donor_history_dict=h_donor,
            receiver_mesh=receiver_mesh, receiver_u_nodal=u_rec,
            receiver_d_nodal=d_rec, slit_y=-10.0, slit_a0=-10.0, bin_size=0.5,
            bypass_same_mesh_shortcut=True, max_preserving=False,
        )
        mech_donor = cand.compute_receiver_gp_mechanics_and_energies(
            receiver_mesh=donor_mesh, u_nodal=u_donor, d_nodal=d_donor,
        )
        donor_efr = float(mech_donor["fracture_energy_at2"])
        rec_efr = float(out["energy_and_consistency_accounting"]["fracture_energy_at2"])
        self.assertGreater(donor_efr, 0.0)
        self.assertLessEqual(abs(rec_efr - donor_efr) / donor_efr, 0.02)
        self.assertEqual(out["transfer_diagnostics"]["h_transfer_policy"],
                         "donor_local_interpolation_cap")
        self.assertFalse(out["transfer_diagnostics"]["max_preserving"])

    def test_t8_isolated_candidate_preserves_frozen_uel_and_scope(self) -> None:
        """T8: Confirms frozen EXP_V5_R1 Fortran source hash is intact and candidate scope is isolated."""
        uel_path = (
            REPO_ROOT
            / "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1"
            / "f42_mixed_uel_committed_obstacle_exp_v5_r1.for"
        )
        self.assertTrue(uel_path.is_file())
        self.assertTrue(_sha256(uel_path).startswith("40D3803C"))
        scope = cand.describe_isolated_candidate_scope()
        self.assertTrue(scope["frozen_uel_unchanged"])
        self.assertEqual(len(scope["untouched_live_targets"]), 3)


if __name__ == "__main__":
    unittest.main()
