#!/usr/bin/env python3
"""Tests for DRIVER_PATHAHEAD_UPGRADE_V1 (path-ahead guard, max_d~0.30,
rollback half-advance, donor h<=l0/2, R2 UEL, conforming, cosine, flank-aware,
BC-collar, iteration cap, ZZ, 1.25x)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import sys
import tempfile
from pathlib import Path
import unittest

THIS_DIR = Path(__file__).resolve().parent
BASE_DIR = THIS_DIR.parent
REPO_ROOT = BASE_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
for _p in (str(REPO_ROOT), str(BASE_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adaptive_increment_controller as aic  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import autonomous_driver_v1 as core  # noqa: E402
import autonomous_driver_abaqus as ab  # noqa: E402


def _sha_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def _load_cfg(name: str, **geom_overrides):
    cfg = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs" / name)
    cfg = json.loads(json.dumps({k: v for k, v in cfg.items() if not k.startswith("_")}))
    for k, v in geom_overrides.items():
        cfg["geometry"][k] = v
    return cfg


def _synthetic_state(cfg, *, center, d_peak, width, u2_mm):
    inp = REPO_ROOT / cfg["coarse_donor"]["deck_rel"]
    mesh = sixg.parse_case1_inp_mesh(inp)
    cx, cy = center
    d_node = {}
    for n, (x, y) in mesh["nodes"].items():
        r2 = (x - cx) ** 2 + (y - cy) ** 2
        d_node[n] = min(d_peak, d_peak * math.exp(-r2 / (2.0 * width ** 2)))
    u_disp = {n: (0.0, u2_mm * y) for n, (x, y) in mesh["nodes"].items()}
    d_elem = {e: sum(d_node[n] for n in c) / float(len(c))
              for e, c in list(mesh["quads"].items()) + list(mesh["tris"].items())}
    gp_h = {}
    for eid in mesh["quads"]:
        for g in range(1, 5):
            gp_h[(eid, g)] = max(1.0e-5, d_elem[eid] * 0.5)
    for eid in mesh["tris"]:
        gp_h[(eid, 1)] = max(1.0e-5, d_elem[eid] * 0.5)
    mm = aic.MeshModel(
        nodes=mesh["nodes"], quads=mesh["quads"], tris=mesh["tris"],
        n_top=set(mesh["n_top"]), n_bottom=set(mesh["n_bottom"]), n_pin=set(mesh["n_pin"]),
        elem_levels={e: 0 for e in list(mesh["quads"]) + list(mesh["tris"])},
        parent_map={}, hanging_ties=[],
        slit_y=float(cfg["geometry"]["slit_y"]), slit_a0=float(cfg["geometry"]["slit_a0"]),
    )
    st = aic.CommittedState(
        ext_step=1, remesh_cycle=0, u_ext_mm=u2_mm, u_disp=u_disp, d_node=d_node,
        d_elem=d_elem, gp_h=gp_h, d_lb=dict(d_node), d_ub={n: 1.0 for n in d_node},
        rf2_kN=0.59, rf2_top_kN=0.59, rf2_bot_kN=-0.59, e_elastic_kNmm=0.00162,
        e_fracture_kNmm=5.45e-5, mesh=mm, cumulative_internal_incs=1,
    )
    meta = {
        "source_job_id": "synthetic_test", "attempt_id": "coarse_donor",
        "causal_prefix_step": 1, "causal_prefix_inc": 1, "causal_prefix_t": 0.3,
        "u2_mm": u2_mm, "dat_rp_rf2_kN": 0.59, "discrete_rf2_top_kN": 0.59,
        "donor_max_d": max(d_node.values()), "donor_e_elastic_kNmm": 0.00162,
        "donor_e_fracture_kNmm": 5.45e-5, "elems": len(mesh["quads"]) + len(mesh["tris"]),
        "q4": len(mesh["quads"]), "t3": len(mesh["tris"]), "n_nodes": len(mesh["nodes"]),
    }
    return st, meta


class TestDriverPathAheadUpgrade(unittest.TestCase):
    def test_01_upgrade_configs_valid_and_carry_required_features(self) -> None:
        for name in ("case1_v3.json", "case4_v3.json", "case3_v2.json"):
            raw = json.loads((BASE_DIR / "autonomous_driver_configs" / name).read_text(encoding="utf-8"))
            cfg = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs" / name)
            self.assertEqual(cfg["upgrade_schema"], core.DRIVER_UPGRADE_SCHEMA, msg=name)
            self.assertEqual(raw["coarse_donor"]["causal_cutoff"]["rule"], "max_d_threshold")
            self.assertAlmostEqual(raw["coarse_donor"]["causal_cutoff"]["threshold"], 0.30, places=12)
            self.assertAlmostEqual(raw["cycle"]["refinement"]["ratio"], 1.25, places=12)
            self.assertEqual(raw["cycle"]["step2_ramp"], "cosine")
            self.assertEqual(raw["cycle"]["rollback"]["policy"], "half_advance")
            self.assertGreaterEqual(raw["cycle"]["iteration_cap"], raw["cycle"]["max_cycles"])
            self.assertTrue(raw["path_ahead_guard"]["enabled"])
            self.assertTrue(raw["donor_h_guard"]["enabled"])
            self.assertAlmostEqual(raw["donor_h_guard"]["max_h_over_l0"], 0.5, places=12)
            self.assertIn("bc_collar", raw["geometry"])
            self.assertEqual(cfg["material"]["%s" % "E_gpa"], 210.0)
            self.assertIn("zz_top_count", raw["cycle"]["refinement"]["red_green"])
            self.assertGreaterEqual(raw["cycle"]["refinement"]["red_green"]["allowed_max_level"], 1)
        self.assertEqual(len(core.UPGRADE_FEATURES), 12)

    def test_02_upgrade_config_validation_fails_closed(self) -> None:
        base = json.loads((BASE_DIR / "autonomous_driver_configs/case1_v3.json").read_text(encoding="utf-8"))
        mutations = [
            lambda c: c["coarse_donor"]["causal_cutoff"].__setitem__("threshold", 0.37),
            lambda c: c["cycle"]["refinement"].__setitem__("ratio", 1.1),
            lambda c: c["cycle"].__setitem__("step2_ramp", "bogus"),
            lambda c: c["cycle"].__setitem__("iteration_cap", 3),
            lambda c: c["cycle"].__setitem__("rollback", {"policy": "none"}),
            lambda c: c["path_ahead_guard"].__setitem__("enabled", False),
            lambda c: c["path_ahead_guard"].__setitem__("max_ahead_mm", -0.1),
            lambda c: c["donor_h_guard"].__setitem__("max_h_over_l0", 1.0),
            lambda c: c["geometry"].__setitem__("bc_collar", {"enabled": True, "radius_mm": 0.0,
                                                              "include_nodesets": ["N_BAD"]}),
        ]
        for mutate in mutations:
            bad = json.loads(json.dumps(base))
            mutate(bad)
            with self.assertRaises(ValueError):
                core.validate_case_config(bad)

    def test_03_path_ahead_guard_pure_evaluation(self) -> None:
        cfg = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs/case1_v3.json")
        donor = {"tip_x_mm": 0.50}
        self.assertTrue(core.evaluate_path_ahead_guard(cfg, {"tip_x_mm": 0.52}, donor)["passed"])
        # small regression within tolerance
        self.assertTrue(core.evaluate_path_ahead_guard(cfg, {"tip_x_mm": 0.49}, donor)["passed"])
        reg = core.evaluate_path_ahead_guard(cfg, {"tip_x_mm": 0.47}, donor)
        self.assertFalse(reg["passed"])
        self.assertIn("PATH_TIP_REGRESSION", reg["reasons"][0])
        jump = core.evaluate_path_ahead_guard(cfg, {"tip_x_mm": 1.4}, donor)
        self.assertFalse(jump["passed"])
        self.assertIn("PATH_TIP_JUMP", jump["reasons"][0])
        missing = core.evaluate_path_ahead_guard(cfg, {}, donor)
        self.assertTrue(missing["passed"])
        self.assertTrue(missing.get("tip_evidence_missing"))

    def test_04_iteration_cap_deterministic_stop(self) -> None:
        cfg = _load_cfg("case1_v3.json")
        cfg["cycle"]["max_cycles"] = 3
        cfg["cycle"]["iteration_cap"] = 3
        clock = core.DeterministicClock()
        breach = {"metrics": {"rf2_hold_end_jump_pct": -8.0, "rf2_end_kN": 0.55,
                              "u2_end_mm": 0.0072, "max_d_end": 0.40,
                              "tip_x_mm": 0.56, "tip_y_mm": 0.50}, "solver_wall_sec": 1.0}
        backend = core.MockSolverBackend(cfg, [breach, breach, breach], clock=clock)
        with tempfile.TemporaryDirectory(prefix="autodrv_cap_") as td:
            driver = core.AutonomousDriver(cfg, Path(td), backend, clock=clock, mode="dry-run")
            summary = driver.run(resume=False)
            self.assertEqual(summary["status"], core.STATUS_STOPPED_ITERATION_CAP)
            self.assertEqual(summary["iteration_cap"], 3)
            self.assertEqual(summary["cycle_attempts_used"], 3)
            self.assertEqual(summary["accepted_cycles"], 0)
            self.assertEqual(summary["rejected_attempts_count"], 3)
            self.assertIn(core.DRIVER_UPGRADE_SCHEMA, summary["upgrade_schema"])
            self.assertEqual(len(summary["upgrade_features"]), 12)
            events = [json.loads(l)["event"] for l in
                      (Path(td) / "driver.log.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
            self.assertIn("stop_iteration_cap", events)
            self.assertIn("path_ahead_guard", events)
            self.assertIn("rollback_halve", events)

    def _prepare_upgraded(self, cfg, *, center, u2_hold, target, advance, attempt_id="cycle01_att01_h0"):
        st, meta = _synthetic_state(cfg, center=center, d_peak=0.34, width=0.03, u2_mm=u2_hold)
        backend = ab.AbaqusBackend(cfg, repo_root=REPO_ROOT)
        backend._states["coarse_donor"] = st
        backend._metas["coarse_donor"] = meta
        summary = ab._state_summary_from_committed(
            st, meta, attempt_id="coarse_donor", label="C00", inp_rel="x", ev_rel="y",
            loader={"kind": "synthetic"})
        req = {"cycle": 1, "attempt_index": 1, "halving_level": 0, "advance_mm": advance,
               "target_u2_mm": target, "attempt_id": attempt_id,
               "donor_state": summary, "base_donor_state": summary}
        td = tempfile.TemporaryDirectory(prefix="autodrv_upg_")
        self.addCleanup(td.cleanup)
        prep = backend.prepare_cycle_attempt(cfg, Path(td.name), req)
        return prep

    def _assert_upgraded_prepare(self, cfg, prep, *, expected_holes: int) -> None:
        pm = prep["prep_meta"]
        self.assertTrue(pm["conformity"]["conforming_q4_t3"])
        self.assertEqual(pm["conformity"]["hanging_ties"], 0)
        ref = pm["refinement"]
        self.assertTrue(ref["path_ahead_guard"]["passed"])
        self.assertGreater(ref["marked_eids_count"], 0)
        hg = ref["donor_h_guard"]
        self.assertTrue(hg["enabled"])
        self.assertTrue(hg["after"]["passed"])
        self.assertLessEqual(hg["after"]["h_max_mm"], hg["after"]["max_allowed_h_mm"] + 1e-12)
        self.assertGreaterEqual(hg["after"]["frac_h_le_l0_half"], 1.0)
        self.assertLessEqual(ref["refinement_iterations_used"], ref["refinement_iteration_cap"])
        self.assertGreaterEqual(ref["refinement_iterations_used"], 1)
        self.assertGreaterEqual(ref["zz_proxy"]["selected_top_count"], 1)
        self.assertTrue(pm["flank_aware_transfer"]["enabled"])
        bcc = pm["bc_collar"]
        self.assertTrue(bcc["enabled"])
        self.assertGreater(bcc["node_count"], 0)
        self.assertEqual(bcc["phase_dof"], 3)
        self.assertEqual(pm["deck_stats"]["step2_ramp"], "cosine")
        self.assertEqual(pm["upgrade"]["schema"], core.DRIVER_UPGRADE_SCHEMA)
        self.assertEqual(len(pm["upgrade"]["features"]), 12)
        self.assertEqual(pm["uel_sha256"], core.EXP_V5_R2_UEL_SHA256)
        self.assertEqual(len(pm["hole_checks"]), expected_holes)
        if expected_holes:
            self.assertTrue(all(h["untouched"] for h in pm["hole_checks"]))
        deck = (prep["attempt_dir"] / prep["deck_name"]).read_text(encoding="utf-8").replace("\r\n", "\n")
        for needle in (
            "*AMPLITUDE, NAME=AMP_ADVANCE_COSINE, DEFINITION=TABULAR",
            "*BOUNDARY, OP=MOD, AMPLITUDE=AMP_ADVANCE_COSINE",
            "*NSET, NSET=N_BC_COLLAR",
            "N_BC_COLLAR, 3, 3, 0.0",
            "*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=200",
            "*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=1000",
        ):
            self.assertIn(needle, deck, msg=needle)
        amp_block = __import__("re").search(
            r"\*AMPLITUDE, NAME=AMP_ADVANCE_COSINE, DEFINITION=TABULAR\n([\s\S]*?)\n\*",
            deck).group(1).splitlines()
        amp_pairs = [tuple(float(x) for x in ln.split(",")) for ln in amp_block if ln.strip()]
        self.assertEqual(len(amp_pairs), 25)
        self.assertAlmostEqual(amp_pairs[0][0], 0.0, places=9)
        self.assertAlmostEqual(amp_pairs[-1][0], 1.0, places=9)
        self.assertAlmostEqual(amp_pairs[-1][1], 1.0, places=9)
        u2_hold = float(pm["u2_hold_mm"])
        u2_target = float(pm["u2_target_mm"])
        hold_frac = u2_hold / u2_target
        self.assertAlmostEqual(amp_pairs[0][1], hold_frac, places=8)
        self.assertAlmostEqual(amp_pairs[0][1] * u2_target, u2_hold, places=8)
        self.assertAlmostEqual(amp_pairs[12][1], hold_frac + (1.0 - hold_frac) * 0.5, places=8)
        amps = [p[1] for p in amp_pairs]
        self.assertTrue(all(b >= a - 1e-12 for a, b in zip(amps, amps[1:])))
        snap_p = prep["attempt_dir"] / "mesh_damage_snapshot.json"
        self.assertTrue(snap_p.is_file())
        snap = json.loads(snap_p.read_text(encoding="utf-8"))
        self.assertEqual(snap["schema"], "AUTONOMOUS_DRIVER_MESH_DAMAGE_SNAPSHOT_V1")
        self.assertEqual(snap["phase"], "pre_solve")
        self.assertEqual(len(snap["nodes"]), pm["receiver"]["n_nodes"])
        self.assertEqual(len(snap["quads"]), pm["receiver"]["q4"])
        self.assertEqual(len(snap["tris"]), pm["receiver"]["t3"])
        self.assertEqual(len(snap["d_node"]), len(snap["nodes"]))
        dmap = {int(n): float(v) for n, v in snap["d_node"]}
        collar_ids = set(__import__("re").search(
            r"\*NSET, NSET=N_BC_COLLAR\n([\s\S]*?)\n\*AMPLITUDE", deck).group(1).replace("\n", ",").split(","))
        collar_ids = {int(x.strip()) for x in collar_ids if x.strip()}
        self.assertTrue(all(abs(dmap[n]) <= 1e-9 for n in collar_ids if n in dmap))
        # Obstacle lower bounds must be consistent with the BC-collar damage clamp.
        ob = (prep["attempt_dir"] / "cb_obstacle_v1.txt").read_text(encoding="ascii")
        lb_block = ob.split("BEGIND_LB\n", 1)[1].split("\nENDOFD_LB", 1)[0].splitlines()
        lb = {int(parts[0]): float(parts[1]) for parts in (ln.split() for ln in lb_block if ln.strip())}
        for n in collar_ids:
            self.assertAlmostEqual(lb[n], 0.0, places=12, msg=f"collar node {n} d_lb not clamped")
        for n, dval in dmap.items():
            self.assertLessEqual(lb[n], dval + 1e-3, msg=f"node {n} d_lb={lb[n]} > d={dval}")

    def test_05_prepare_case1_v3_guards_cosine_collar_snapshot(self) -> None:
        cfg = _load_cfg("case1_v3.json", notch_root_x_mm=0.56)
        prep = self._prepare_upgraded(cfg, center=(0.56, 0.50), u2_hold=0.0069,
                                      target=0.0072, advance=0.0003)
        self._assert_upgraded_prepare(cfg, prep, expected_holes=0)

    def test_06_prepare_case4_v3_guards_holes_intact(self) -> None:
        cfg = _load_cfg("case4_v3.json", notch_root_x_mm=0.65)
        prep = self._prepare_upgraded(cfg, center=(0.65, 0.50), u2_hold=0.00565,
                                      target=0.00605, advance=0.0004)
        self._assert_upgraded_prepare(cfg, prep, expected_holes=7)

    def test_06b_bc_collar_clamps_damage_and_lower_bound_consistently(self) -> None:
        # Synthetic damage near the top BC boundary so collar nodes have nonzero
        # transferred damage and donor lower bound before clamping.
        cfg = _load_cfg("case1_v3.json", notch_root_x_mm=0.50)
        prep = self._prepare_upgraded(cfg, center=(0.50, 0.98), u2_hold=0.0069,
                                      target=0.0072, advance=0.0003)
        pm = prep["prep_meta"]
        self.assertGreater(pm["bc_collar"]["clamped_nonzero_d_nodes"], 0)
        snap = json.loads((prep["attempt_dir"] / "mesh_damage_snapshot.json").read_text(encoding="utf-8"))
        dmap = {int(n): float(v) for n, v in snap["d_node"]}
        deck = (prep["attempt_dir"] / prep["deck_name"]).read_text(encoding="utf-8").replace("\r\n", "\n")
        collar_ids = set()
        for line in __import__("re").search(
                r"\*NSET, NSET=N_BC_COLLAR\n([\s\S]*?)\n\*AMPLITUDE", deck).group(1).replace("\n", ",").split(","):
            if line.strip():
                collar_ids.add(int(line.strip()))
        ob = (prep["attempt_dir"] / "cb_obstacle_v1.txt").read_text(encoding="ascii")
        lb_block = ob.split("BEGIND_LB\n", 1)[1].split("\nENDOFD_LB", 1)[0].splitlines()
        lb = {int(p[0]): float(p[1]) for p in (ln.split() for ln in lb_block if ln.strip())}
        self.assertTrue(any(lb[n] == 0.0 and dmap[n] == 0.0 for n in collar_ids))
        for n in collar_ids:
            self.assertEqual(dmap[n], 0.0)
            self.assertEqual(lb[n], 0.0)
        for n, dval in dmap.items():
            self.assertLessEqual(lb[n], dval + 1e-3)

    def test_09_monotonic_rollback_holds_accepted_donor_end_u2(self) -> None:
        """V7 regression: rollback retries must start at accepted donor end u2 and never
        step the donor back below it; target = donor_end + advance/2^h."""
        cfg = _load_cfg("case1_v3.json", notch_root_x_mm=0.56)
        donor_u2 = 0.007496
        base_advance = 0.0003
        for h in (1, 2, 3):
            advance = base_advance / float(2 ** h)
            st, meta = _synthetic_state(cfg, center=(0.56, 0.50), d_peak=0.34, width=0.03,
                                        u2_mm=donor_u2)
            meta = dict(meta)
            meta["causal_prefix_step"] = 2
            meta["causal_prefix_inc"] = 100
            backend = ab.AbaqusBackend(cfg, repo_root=REPO_ROOT)
            donor_aid = "cycle05_att01_h0"
            backend._states[donor_aid] = st
            backend._metas[donor_aid] = meta
            summary = ab._state_summary_from_committed(
                st, meta, attempt_id=donor_aid, label="C05",
                inp_rel="attempts/cycle05_att01_h0/AUTOC1_CYCLE05_ATT01_H0.inp",
                ev_rel="attempts/cycle05_att01_h0",
                loader={"kind": "terminal", "inp_rel": "x", "ev_rel": "y", "step": 2, "inc": 100,
                        "source_job_id": "synthetic", "attempt_id": donor_aid})
            self.assertAlmostEqual(float(summary["u2_mm"]), donor_u2, places=12)
            req = {
                "cycle": 6, "attempt_index": h + 1, "halving_level": h,
                "advance_mm": advance, "target_u2_mm": donor_u2 + advance,
                "attempt_id": f"cycle06_att0{h+1}_h{h}",
                "donor_state": summary, "base_donor_state": summary,
            }
            td = tempfile.TemporaryDirectory(prefix="autodrv_v7_rb_")
            self.addCleanup(td.cleanup)
            prep = backend.prepare_cycle_attempt(cfg, Path(td.name), req)
            pm = prep["prep_meta"]
            self.assertAlmostEqual(float(pm["u2_hold_mm"]), donor_u2, places=12, msg=f"h={h}")
            self.assertAlmostEqual(float(pm["u2_target_mm"]), donor_u2 + advance, places=12, msg=f"h={h}")
            self.assertGreater(float(pm["u2_target_mm"]), float(pm["u2_hold_mm"]))
            self.assertEqual(int(pm["donor_cutoff_inc"]), 100, msg=f"h={h} step-back must be disabled")
            self.assertEqual(int(pm["donor_rollback_halving"]), 0)
            self.assertTrue(pm["rollback_monotonic_donor_end_hold"])
            deck = (prep["attempt_dir"] / prep["deck_name"]).read_text(encoding="utf-8").replace("\r\n", "\n")
            amp_block = __import__("re").search(
                r"\*AMPLITUDE, NAME=AMP_ADVANCE_COSINE, DEFINITION=TABULAR\n([\s\S]*?)\n\*",
                deck).group(1).splitlines()
            first = tuple(float(x) for x in amp_block[0].split(","))
            self.assertAlmostEqual(first[1] * float(pm["u2_target_mm"]), donor_u2, places=8)

    def test_08_monotonic_u2_gate_and_step2_diagnostics(self) -> None:
        cfg = _load_cfg("case1_v3.json")
        donor = {"u2_mm": 0.007496}
        metrics = {
            "solver_status": "SOLVED", "exit_status": 0, "sta_completed_successfully": True,
            "rf2_hold_end_jump_pct": 0.0, "d_healing_count": 0, "h_healing_count": 0,
            "u2_end_mm": 0.007796, "u2_step2_monotonic": True, "u2_step2_drop_mm": 0.0,
        }
        self.assertTrue(core.evaluate_gate(cfg, metrics, donor)["accepted"])
        bad = dict(metrics, u2_step2_monotonic=False)
        d = core.evaluate_gate(cfg, bad, donor)
        self.assertFalse(d["accepted"])
        self.assertIn("STEP2_U2_NON_MONOTONIC", d["reasons"])
        bad2 = dict(metrics, u2_step2_drop_mm=1.0e-4)
        d2 = core.evaluate_gate(cfg, bad2, donor)
        self.assertFalse(d2["accepted"])
        self.assertTrue(any(r.startswith("STEP2_U2_DROP_") for r in d2["reasons"]))
        bad3 = dict(metrics, u2_end_mm=0.003898)
        d3 = core.evaluate_gate(cfg, bad3, donor)
        self.assertFalse(d3["accepted"])
        self.assertTrue(any(r.startswith("U2_END_") and "BELOW_DONOR" in r for r in d3["reasons"]))
        dat_incs = {
            (2, 1): {"rp": {"u2": 0.0075}},
            (2, 2): {"rp": {"u2": 0.0076}},
            (2, 3): {"rp": {"u2": 0.0077}},
        }
        diag = ab._step2_u2_diagnostics(dat_incs, 0.007496)
        self.assertTrue(diag["u2_step2_monotonic"])
        self.assertEqual(diag["u2_step2_drop_mm"], 0.0)
        dat_bad = {
            (1, 1): {"rp": {"u2": 0.007496}},
            (2, 1): {"rp": {"u2": 0.003748}},
            (2, 2): {"rp": {"u2": 0.007496}},
        }
        diag_bad = ab._step2_u2_diagnostics(dat_bad, 0.007496)
        self.assertFalse(diag_bad["u2_step2_monotonic"])
        self.assertAlmostEqual(diag_bad["u2_step2_drop_mm"], 0.007496 - 0.003748, places=9)

    def test_07_rebuilt_stageb_v3_and_case3_v2_packages_match_profiles(self) -> None:
        tr = self._load_mod("tr_upg", REPO_ROOT / "scripts/hpc/autonomous_driver_trust_root.py")
        pf = self._load_mod("pf_upg", REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py")
        cases = [
            ("case1", "case1_v3.json", "P0_case1_singlejob_v3_pathahead_entryq",
             "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V3_MANIFEST.json", "AUTODRV_C1_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V3"),
            ("case4", "case4_v3.json", "P2_case4_singlejob_v3_pathahead_entryq",
             "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V3_MANIFEST.json", "AUTODRV_C4_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V3"),
            ("case3", "case3_v2.json", "P3_case3_singlejob_v2_pathahead_entryq",
             "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2_MANIFEST.json", "AUTODRV_C3_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2"),
            ("case1", "case1_v3.json", "P0_case1_singlejob_v4_pathahead_entryq",
             "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V4_MANIFEST.json", "AUTODRV_C1_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V4"),
            ("case4", "case4_v3.json", "P2_case4_singlejob_v4_pathahead_entryq",
             "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V4_MANIFEST.json", "AUTODRV_C4_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V4"),
            ("case3", "case3_v2.json", "P3_case3_singlejob_v3_pathahead_entryq",
             "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MANIFEST.json", "AUTODRV_C3_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V3"),
            ("case3", "case3_v2.json", "P3_case3_singlejob_v3_mediumq36_entryq",
             "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MQ36_MANIFEST.json", "AUTODRV_C3_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V3_MQ36"),
            ("case1", "case1_v3.json", "P0_case1_singlejob_v5_pathahead_entryq",
             "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V5_MANIFEST.json", "AUTODRV_C1_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V5"),
            ("case4", "case4_v3.json", "P2_case4_singlejob_v5_pathahead_entryq",
             "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V5_MANIFEST.json", "AUTODRV_C4_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V5"),
            ("case1", "case1_v3.json", "P0_case1_singlejob_v7_pathahead_entryq",
             "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V7_MANIFEST.json", "AUTODRV_C1_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V7"),
            ("case4", "case4_v3.json", "P2_case4_singlejob_v7_pathahead_entryq",
             "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V7_MANIFEST.json", "AUTODRV_C4_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V7"),
            ("case3", "case3_v2.json", "P3_case3_singlejob_v5_mediumq64_entryq",
             "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V5_MQ64_MANIFEST.json", "AUTODRV_C3_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V5_MQ64"),
            ("case1", "case1_v3.json", "P0_case1_singlejob_v10_pathahead_entryq",
             "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V10_MANIFEST.json", "AUTODRV_C1_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V10"),
            ("case4", "case4_v3.json", "P2_case4_singlejob_v10_pathahead_entryq",
             "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V10_MANIFEST.json", "AUTODRV_C4_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V10"),
            ("case1", "case1_v3.json", "P0_case1_singlejob_v11_pathahead_entryq",
             "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V11_MANIFEST.json", "AUTODRV_C1_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V11"),
            ("case4", "case4_v3.json", "P2_case4_singlejob_v11_pathahead_entryq",
             "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V11_MANIFEST.json", "AUTODRV_C4_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V11"),
            ("case1", "case1_v4.json", "P0_case1_singlejob_v12_pathahead_entryq",
             "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V12_MANIFEST.json", "AUTODRV_C1_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V12"),
            ("case4", "case4_v4.json", "P2_case4_singlejob_v12_pathahead_entryq",
             "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V12_MANIFEST.json", "AUTODRV_C4_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V12"),
            ("case1", "case1_v5.json", "P0_case1_singlejob_v13_pathahead_entryq",
             "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V13_MANIFEST.json", "AUTODRV_C1_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V13"),
            ("case4", "case4_v5.json", "P2_case4_singlejob_v13_pathahead_entryq",
             "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V13_MANIFEST.json", "AUTODRV_C4_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V13"),
            ("case4", "case4_v9.json", "P2_case4_singlejob_v17_pathahead_entryq",
             "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V17_MANIFEST.json", "AUTODRV_C4_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V17"),
            ("case3", "case3_v4.json", "P3_case3_singlejob_v7_mediumq64_entryq",
             "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V7_MQ64_MANIFEST.json", "AUTODRV_C3_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V7_MQ64"),
            ("case1", "case1_v9.json", "P0_case1_singlejob_v17_pathahead_entryq",
             "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V17_MANIFEST.json", "AUTODRV_C1_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V17"),
            ("case4", "case4_v10.json", "P2_case4_singlejob_v18_pathahead_entryq",
             "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V18_MANIFEST.json", "AUTODRV_C4_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V18"),
            ("case1", "case1_v10.json", "P0_case1_singlejob_v18_pathahead_entryq",
             "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V18_MANIFEST.json", "AUTODRV_C1_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V18"),
            ("case3", "case3_v5.json", "P3_case3_singlejob_v8_mediumq64_entryq",
             "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V8_MQ64_MANIFEST.json", "AUTODRV_C3_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V8_MQ64"),
            ("case4", "case4_v12.json", "P2_case4_singlejob_v20_pathahead_entryq",
             "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V20_MANIFEST.json", "AUTODRV_C4_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V20"),
            ("case1", "case1_v12.json", "P0_case1_singlejob_v20_pathahead_entryq",
             "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V20_MANIFEST.json", "AUTODRV_C1_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V20"),
            ("case1", "case1_v13.json", "P0_case1_singlejob_v21_pathahead_entryq",
             "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21_MANIFEST.json", "AUTODRV_C1_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21"),
            ("case4", "case4_v13.json", "P2_case4_singlejob_v21_pathahead_entryq",
             "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21_MANIFEST.json", "AUTODRV_C4_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21"),
            ("case2", "case2_v6.json", "P1_case2_singlejob_v21_entryq",
             "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21_MANIFEST.json", "AUTODRV_C2_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21"),
            ("case3", "case3_v6.json", "P3_case3_singlejob_v21_mediumq64_entryq",
             "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21_MQ64_MANIFEST.json", "AUTODRV_C3_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21_MQ64"),
            ("case1", "case1_v14.json", "P0_case1_singlejob_v21rfd_pathahead_entryq",
             "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFD_MANIFEST.json", "AUTODRV_C1_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21RFD"),
            ("case4", "case4_v14.json", "P2_case4_singlejob_v21rfd_pathahead_entryq",
             "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21RFD_MANIFEST.json", "AUTODRV_C4_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21RFD"),
            ("case2", "case2_v7.json", "P1_case2_singlejob_v21rfd_entryq",
             "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFD_MANIFEST.json", "AUTODRV_C2_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21RFD"),
            ("case3", "case3_v7.json", "P3_case3_singlejob_v21rfd_mediumq64_entryq",
             "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD_MQ64_MANIFEST.json", "AUTODRV_C3_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21RFD_MQ64"),
            ("case1", "case1_v15.json", "P0_case1_singlejob_v21rfdb_broad_entryq",
             "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB_MANIFEST.json", "AUTODRV_C1_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21RFDB"),
            ("case2", "case2_v8.json", "P1_case2_singlejob_v21rfdb_broad_entryq",
             "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB_MANIFEST.json", "AUTODRV_C2_BUNDLE.tar.gz",
             "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21RFDB"),
        ]
        for case, cfg_name, pkg_dir, manifest_name, bundle, contract in cases:
            cfg = core.load_case_config(path=BASE_DIR / "autonomous_driver_configs" / cfg_name)
            bm = ab.bundle_source_manifest(cfg, REPO_ROOT)
            self.assertTrue(bm["all_present"], msg=f"{case}: {bm['missing']}")
            pkg = REPO_ROOT / "models/pandey_kumar_mode1/336_autonomous_driver_v1" / pkg_dir
            self.assertTrue((pkg / bundle).is_file(), pkg_dir)
            rel_cfg = f"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/{cfg_name}"
            with __import__("tarfile").open(pkg / bundle, "r:gz") as tf:
                self.assertIn(rel_cfg, set(tf.getnames()))
                self.assertEqual(tf.extractfile(rel_cfg).read(), (REPO_ROOT / rel_cfg).read_bytes())
            manifest_path = pkg / manifest_name
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            summary = json.loads((pkg / "BUILD_SUMMARY.json").read_text(encoding="utf-8"))
            files = {}
            for name, expected in manifest["files"].items():
                actual = _sha_upper(pkg / name)
                self.assertEqual(actual.lower(), expected.lower(), msg=f"{case}:{name}")
                files[name] = actual.lower()
            job = manifest["jobs"][0]
            self.assertTrue(tr.validate_adapter_manifest(manifest, files, job, manifest_path))
            prof = tr.PROFILES[contract]
            self.assertEqual(prof["job"], job["id"])
            self.assertEqual(prof["manifest_sha256"], _sha_upper(manifest_path))
            self.assertEqual(prof["pbs_sha256"], summary["pbs_sha256"].upper())
            self.assertEqual(prof["bundle_sha256"], summary["bundle_sha256"].upper())
            self.assertEqual(prof["command_sha256"], summary["command_sha256"].upper())
            self.assertEqual(prof["config_filename"], cfg_name)
            pf_prof = pf.AUTODRV_PROFILES[contract]
            self.assertEqual(pf_prof["job"], job["id"])
            self.assertEqual(pf_prof["manifest_sha"], _sha_upper(manifest_path))
            self.assertEqual(pf_prof["pbs_sha"], summary["pbs_sha256"].upper())
            self.assertEqual(pf_prof["bundle_sha"], summary["bundle_sha256"].upper())
            self.assertEqual(pf_prof["command_sha"], summary["command_sha256"].upper())
            self.assertEqual(pf_prof["config_filename"], cfg_name)
            pbs_text = (pkg / job["pbs"]).read_text(encoding="utf-8")
            self.assertIn("--mode real", pbs_text)
            self.assertIn(cfg_name, pbs_text)

    def test_10_v11_saturated_damage_nodes_pinned_as_dirichlet(self) -> None:
        """V11 regression: nodes with transferred d (or d_lb) at 1.0 have the collapsed
        obstacle interval [1,1] and are pinned as Dirichlet phase DOF3=1 in the deck."""
        import conforming_green_refiner as cgr
        self.assertAlmostEqual(cgr.D_SATURATED_TOL, 1.0e-9, places=15)
        pinned = cgr.saturated_damage_nodes(
            {1: 1.0, 2: 1.0 - 1.0e-10, 3: 0.5, 4: 0.0, 5: 0.0},
            {1: 1.0, 2: 0.4, 3: 0.1, 4: 1.0, 5: 0.0},
            exclude={4})
        self.assertEqual(pinned, [1, 2])
        # Direct repair test: one distorted interior quad among normal quads.
        nodes = {
            1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0),
            5: (0.3, 0.3), 6: (0.7, 0.3), 7: (0.7, 0.7), 8: (0.3, 0.7),
            9: (0.5, 0.25),
        }
        quads = {
            1: [1, 9, 5, 4],
            2: [9, 2, 6, 5],
            3: [5, 6, 7, 8],
        }
        nodes_before = dict(nodes)
        info = cgr.repair_distorted_elements(
            nodes, quads, {}, circles=[], slit_y=0.5, slit_a0=0.5,
            top_nids={3, 4}, bottom_nids={1, 2}, pin_nids={1, 4},
            plate_bounds=(0.0, 1.0, 0.0, 1.0),
        )
        self.assertIn("distorted_after", info)
        self.assertEqual(cgr._signed_area([nodes_before[1], nodes_before[9], nodes_before[5], nodes_before[4]]) > 0, True)
        # Boundary nodes must never move.
        for n in (1, 2, 3, 4):
            self.assertEqual(nodes[n], nodes_before[n])
        # Prepare regression: donor d=1 -> pinned nodes get DOF3=1 boundaries and [1,1] bounds.
        cfg = _load_cfg("case1_v3.json", notch_root_x_mm=0.56)
        st, meta = _synthetic_state(cfg, center=(0.56, 0.50), d_peak=1.0, width=0.03,
                                    u2_mm=0.007496)
        max_d_syn = max(st.d_node.values())
        sat_src = [n for n, v in st.d_node.items() if v >= max_d_syn - 1e-12]
        self.assertGreater(len(sat_src), 0)
        for n in sat_src:
            st.d_node[n] = 1.0
            st.d_lb[n] = 1.0
        meta = dict(meta)
        meta["causal_prefix_step"] = 2
        meta["causal_prefix_inc"] = 100
        backend = ab.AbaqusBackend(cfg, repo_root=REPO_ROOT)
        donor_aid = "cycle05_att01_h0"
        backend._states[donor_aid] = st
        backend._metas[donor_aid] = meta
        summary = ab._state_summary_from_committed(
            st, meta, attempt_id=donor_aid, label="C05",
            inp_rel="attempts/cycle05_att01_h0/AUTOC1_CYCLE05_ATT01_H0.inp",
            ev_rel="attempts/cycle05_att01_h0",
            loader={"kind": "terminal", "inp_rel": "x", "ev_rel": "y", "step": 2, "inc": 100,
                    "source_job_id": "synthetic", "attempt_id": donor_aid})
        req = {
            "cycle": 6, "attempt_index": 1, "halving_level": 0,
            "advance_mm": 0.0003, "target_u2_mm": 0.007796,
            "attempt_id": "cycle06_att01_h0",
            "donor_state": summary, "base_donor_state": summary,
        }
        td = tempfile.TemporaryDirectory(prefix="autodrv_v11_pin_")
        self.addCleanup(td.cleanup)
        prep = backend.prepare_cycle_attempt(cfg, Path(td.name), req)
        pm = prep["prep_meta"]
        dp = pm["damage_pin"]
        self.assertTrue(dp["enabled"])
        self.assertGreaterEqual(dp["node_count"], 1)
        self.assertEqual(dp["phase_dof"], 3)
        self.assertEqual(dp["value"], 1.0)
        self.assertEqual(pm["deck_stats"]["damage_pinned_node_count"], dp["node_count"])
        deck = (prep["attempt_dir"] / prep["deck_name"]).read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertIn("*NSET, NSET=N_DAMAGE_PINNED", deck)
        self.assertEqual(deck.count("N_DAMAGE_PINNED, 3, 3, 1.0"), 2)
        step2_idx = deck.index("*STEP, NAME=Step-2-Advance")
        self.assertLess(deck.index("N_DAMAGE_PINNED, 3, 3, 1.0"), step2_idx)
        self.assertGreater(deck.rindex("N_DAMAGE_PINNED, 3, 3, 1.0"), step2_idx)
        pin_ids = set()
        for line in __import__("re").search(
                r"\*NSET, NSET=N_DAMAGE_PINNED\n([\s\S]*?)\n\*", deck).group(1).replace("\n", ",").split(","):
            if line.strip():
                pin_ids.add(int(line.strip()))
        self.assertEqual(len(pin_ids), dp["node_count"])
        ob = (prep["attempt_dir"] / "cb_obstacle_v1.txt").read_text(encoding="ascii")
        lb_block = ob.split("BEGIND_LB\n", 1)[1].split("\nENDOFD_LB", 1)[0].splitlines()
        bounds = {int(p[0]): (float(p[1]), float(p[2])) for p in
                  (ln.split() for ln in lb_block if ln.strip())}
        snap = json.loads((prep["attempt_dir"] / "mesh_damage_snapshot.json").read_text(encoding="utf-8"))
        dmap = {int(n): float(v) for n, v in snap["d_node"]}
        for n in pin_ids:
            self.assertEqual(bounds[n], (1.0, 1.0), msg=f"pinned node {n} bounds")
            self.assertEqual(dmap[n], 1.0, msg=f"pinned node {n} snapshot d")
        for n, (vlb, vub) in bounds.items():
            self.assertLessEqual(vlb, vub + 1e-12, msg=f"node {n} inverted bounds")
            self.assertGreaterEqual(vlb, 0.0)
            self.assertLessEqual(vub, 1.0)
            self.assertLessEqual(vlb, dmap[n] + 1e-3, msg=f"node {n} lb={vlb} > d={dmap[n]}")

    def test_11_v12_v13_line_search_configuration(self) -> None:
        """V12/V13 regression: v4 enables line search in both steps; v5 enables it only
        in Step-1 Hold because Step-2 Advance line search causes slow convergence."""
        combos = (
            ("case1_v4.json", "AUTOC1", True, True),
            ("case4_v4.json", "AUTOC4", True, True),
            ("case1_v5.json", "AUTOC1", True, False),
            ("case4_v5.json", "AUTOC4", True, False),
        )
        for cfg_name, prefix, exp1, exp2 in combos:
            cfg = _load_cfg(cfg_name, notch_root_x_mm=0.56)
            self.assertEqual(cfg["cycle"]["step1_line_search"], exp1, msg=cfg_name)
            self.assertEqual(cfg["cycle"]["step2_line_search"], exp2, msg=cfg_name)
            st, meta = _synthetic_state(cfg, center=(0.56, 0.50), d_peak=0.99, width=0.03,
                                        u2_mm=0.007496)
            meta = dict(meta)
            meta["causal_prefix_step"] = 2
            meta["causal_prefix_inc"] = 100
            backend = ab.AbaqusBackend(cfg, repo_root=REPO_ROOT)
            donor_aid = "cycle05_att01_h0"
            backend._states[donor_aid] = st
            backend._metas[donor_aid] = meta
            summary = ab._state_summary_from_committed(
                st, meta, attempt_id=donor_aid, label="C05",
                inp_rel="attempts/cycle05_att01_h0/" + prefix + "_CYCLE05_ATT01_H0.inp",
                ev_rel="attempts/cycle05_att01_h0",
                loader={"kind": "terminal", "inp_rel": "x", "ev_rel": "y", "step": 2,
                        "inc": 100, "source_job_id": "synthetic", "attempt_id": donor_aid})
            req = {
                "cycle": 6, "attempt_index": 1, "halving_level": 0,
                "advance_mm": 0.0003, "target_u2_mm": 0.007796,
                "attempt_id": "cycle06_att01_h0",
                "donor_state": summary, "base_donor_state": summary,
            }
            td = tempfile.TemporaryDirectory(prefix="autodrv_v13_ls_")
            self.addCleanup(td.cleanup)
            prep = backend.prepare_cycle_attempt(cfg, Path(td.name), req)
            pm = prep["prep_meta"]
            self.assertEqual(pm["deck_stats"]["step1_line_search"], exp1, msg=cfg_name)
            self.assertEqual(pm["deck_stats"]["step2_line_search"], exp2, msg=cfg_name)
            deck = (prep["attempt_dir"] / prep["deck_name"]).read_text(
                encoding="utf-8").replace("\r\n", "\n")
            self.assertEqual(deck.count("*CONTROLS, PARAMETERS=LINE SEARCH\n4"), 1 + int(exp2))
            self.assertEqual(deck.count("*CONTROLS, PARAMETERS=LINE SEARCH\n0"), 1 - int(exp2))

    def test_12_v14_step1_widened_controls_and_no_linesearch(self) -> None:
        """V14 regression: v6 disables line search in both steps and widens Step-1
        TIME INCREMENTATION controls to match proven Case 2 C08_R2 (120,120,140,200,150,4,100,10)."""
        expected_ctrl = [120, 120, 140, 200, 150, 4, 100, 10]
        for cfg_name, prefix in (("case1_v6.json", "AUTOC1"), ("case4_v6.json", "AUTOC4")):
            cfg = _load_cfg(cfg_name, notch_root_x_mm=0.56)
            self.assertFalse(cfg["cycle"]["step1_line_search"], msg=cfg_name)
            self.assertFalse(cfg["cycle"]["step2_line_search"], msg=cfg_name)
            self.assertEqual(cfg["cycle"]["step1_time_inc_controls"], expected_ctrl, msg=cfg_name)
            st, meta = _synthetic_state(cfg, center=(0.56, 0.50), d_peak=0.99, width=0.03,
                                        u2_mm=0.007496)
            meta = dict(meta)
            meta["causal_prefix_step"] = 2
            meta["causal_prefix_inc"] = 100
            backend = ab.AbaqusBackend(cfg, repo_root=REPO_ROOT)
            donor_aid = "cycle05_att01_h0"
            backend._states[donor_aid] = st
            backend._metas[donor_aid] = meta
            summary = ab._state_summary_from_committed(
                st, meta, attempt_id=donor_aid, label="C05",
                inp_rel="attempts/cycle05_att01_h0/" + prefix + "_CYCLE05_ATT01_H0.inp",
                ev_rel="attempts/cycle05_att01_h0",
                loader={"kind": "terminal", "inp_rel": "x", "ev_rel": "y", "step": 2,
                        "inc": 100, "source_job_id": "synthetic", "attempt_id": donor_aid})
            req = {
                "cycle": 6, "attempt_index": 1, "halving_level": 0,
                "advance_mm": 0.0003, "target_u2_mm": 0.007796,
                "attempt_id": "cycle06_att01_h0",
                "donor_state": summary, "base_donor_state": summary,
            }
            td = tempfile.TemporaryDirectory(prefix="autodrv_v14_ctrl_")
            self.addCleanup(td.cleanup)
            prep = backend.prepare_cycle_attempt(cfg, Path(td.name), req)
            pm = prep["prep_meta"]
            self.assertFalse(pm["deck_stats"]["step1_line_search"], msg=cfg_name)
            self.assertFalse(pm["deck_stats"]["step2_line_search"], msg=cfg_name)
            self.assertEqual(pm["deck_stats"]["step1_time_inc_controls"], expected_ctrl, msg=cfg_name)
            deck = (prep["attempt_dir"] / prep["deck_name"]).read_text(
                encoding="utf-8").replace("\r\n", "\n")
            step2_idx = deck.index("*STEP, NAME=Step-2-Advance")
            self.assertIn("120, 120, 140, 200, 150, 4, 100, 10", deck[:step2_idx])
            self.assertIn("20, 20, 25, 35, 30, 4, 50, 10", deck[step2_idx:])
            self.assertEqual(deck.count("*CONTROLS, PARAMETERS=LINE SEARCH\n0"), 2)
            self.assertEqual(deck.count("*CONTROLS, PARAMETERS=LINE SEARCH\n4"), 0)

    def test_13_per_cycle_cost_instrumentation(self) -> None:
        """Per-cycle cost instrumentation logs one row per attempt (incl. rejected/halving)
        into cycle_cost_breakdown.{json,csv} with cumulative solve/preprocessing/rejected totals."""
        import csv as _csv
        td = tempfile.TemporaryDirectory(prefix="autodrv_cost_inst_")
        self.addCleanup(td.cleanup)
        tdir = Path(td.name)
        (tdir / "J1.msg").write_text(
            " ANALYSIS SUMMARY:\n"
            " TOTAL OF         110  INCREMENTS\n"
            "                    2  CUTBACKS IN AUTOMATIC INCREMENTATION\n"
            "                 1234  ITERATIONS INCLUDING CONTACT ITERATIONS IF PRESENT\n",
            encoding="utf-8",
        )
        st1 = ab.parse_sta_msg_cost_stats(tdir, "J1")
        self.assertEqual(st1["total_increments"], 110)
        self.assertEqual(st1["total_cutbacks"], 2)
        self.assertEqual(st1["total_iterations"], 1234)
        self.assertEqual(st1["source"], "msg_summary")
        (tdir / "J2.sta").write_text(
            "   1     1   1U    0    20    20  0.00       0.00       0.1000\n"
            "   1     1   2U    0    20    20  0.00       0.00       0.0250\n"
            "   1     1   3     0    12    12  0.10       0.10       0.0062\n",
            encoding="utf-8",
        )
        st2 = ab.parse_sta_msg_cost_stats(tdir, "J2")
        self.assertEqual(st2["total_increments"], 1)
        self.assertEqual(st2["total_cutbacks"], 2)
        self.assertEqual(st2["total_iterations"], 52)
        self.assertEqual(st2["source"], "sta_rows")

        cfg = _load_cfg("case1_v6.json")
        script = [
            {
                "solver_wall_sec": 100.0,
                "preprocessing_wall_sec": 12.0,
                "postprocess_wall_sec": 3.0,
                "metrics": {
                    "rf2_end_kN": 0.85, "rf2_hold_end_jump_pct": -1.2,
                    "d_healing_count": 0, "h_healing_count": 0,
                    "elems": 3800, "preprocessing_wall_sec": 12.0,
                    "postprocess_wall_sec": 3.0,
                    "total_increments": 110, "total_iterations": 1200, "total_cutbacks": 0,
                },
            },
            {
                "solver_wall_sec": 90.0,
                "preprocessing_wall_sec": 15.0,
                "postprocess_wall_sec": 2.0,
                "metrics": {
                    "rf2_end_kN": 0.70, "rf2_hold_end_jump_pct": -8.5,
                    "d_healing_count": 1, "h_healing_count": 0,
                    "elems": 5200, "preprocessing_wall_sec": 15.0,
                    "postprocess_wall_sec": 2.0,
                    "total_increments": 1, "total_iterations": 200, "total_cutbacks": 10,
                },
            },
            {
                "solver_wall_sec": 95.0,
                "preprocessing_wall_sec": 14.0,
                "postprocess_wall_sec": 4.0,
                "metrics": {
                    "rf2_end_kN": 0.03, "rf2_hold_end_jump_pct": -0.9,
                    "d_healing_count": 0, "h_healing_count": 0,
                    "elems": 5200, "preprocessing_wall_sec": 14.0,
                    "postprocess_wall_sec": 4.0,
                    "total_increments": 110, "total_iterations": 1100, "total_cutbacks": 1,
                },
            },
        ]
        backend = core.MockSolverBackend(cfg, cycle_script=script, clock=core.SystemClock())
        run_dir = tdir / "drv_run"
        drv = core.AutonomousDriver(cfg, run_dir, backend, clock=core.SystemClock(), mode="replay")
        drv.run()
        jb = json.loads((run_dir / "cycle_cost_breakdown.json").read_text(encoding="utf-8"))
        self.assertEqual(jb["schema"], core.COST_BREAKDOWN_SCHEMA)
        self.assertEqual(len(jb["rows"]), 4)
        self.assertEqual(jb["totals"]["accepted_cycle_attempts_count"], 2)
        self.assertEqual(jb["totals"]["rejected_attempts_count"], 1)
        self.assertAlmostEqual(jb["totals"]["total_preprocessing_sec"], 41.0, places=3)
        self.assertAlmostEqual(jb["totals"]["rejected_preprocessing_sec"], 15.0, places=3)
        self.assertAlmostEqual(jb["totals"]["rejected_solve_sec"], 90.0, places=3)
        self.assertEqual(jb["totals"]["total_increments"], 221)
        self.assertEqual(jb["totals"]["total_iterations"], 2500)
        self.assertEqual(jb["totals"]["total_cutbacks"], 11)
        with (run_dir / "cycle_cost_breakdown.csv").open("r", encoding="utf-8") as fh:
            crows = list(_csv.DictReader(fh))
        self.assertEqual(len(crows), 4)
        self.assertEqual(crows[2]["accepted"], "false")
        self.assertEqual(crows[2]["halving_level"], "0")
        self.assertEqual(crows[2]["elems"], "5200")
        self.assertEqual(crows[2]["iterations"], "200")
        self.assertEqual(crows[2]["rf2_hold_end_jump_pct"], "-8.5")
        self.assertEqual(crows[2]["d_healing_count"], "1")
        self.assertEqual(crows[3]["halving_level"], "1")

    def test_14_invariant_hold_breach_early_stop(self) -> None:
        """With stop_on_invariant_hold_breach=true, a pure Step-1 Hold breach stops
        immediately without wasting h1..h3 on identical Step-1 Hold solves, while mixed
        or healing breaches still halve normally."""
        self.assertTrue(core.is_step1_hold_only_breach(["RF2_HOLD_JUMP_-16.4180PCT_OUTSIDE_PM5PCT"]))
        self.assertTrue(core.is_step1_hold_only_breach(["RF2_HOLD_JUMP_-8.7PCT", "E_EL_HOLD_JUMP_-8.9PCT"]))
        self.assertFalse(core.is_step1_hold_only_breach(["RF2_HOLD_JUMP_-8.7PCT", "DAMAGE_HEALING_COUNT_1"]))
        self.assertFalse(core.is_step1_hold_only_breach(["DAMAGE_HEALING_COUNT_1"]))
        self.assertFalse(core.is_step1_hold_only_breach([]))

        cfg = _load_cfg("case1_v7.json")
        cfg["cycle"]["stop_on_invariant_hold_breach"] = True
        script = [{
            "solver_wall_sec": 100.0,
            "metrics": {"rf2_end_kN": 0.65, "rf2_hold_end_jump_pct": -9.5,
                        "d_healing_count": 0, "h_healing_count": 0, "elems": 5835},
        }]
        td = tempfile.TemporaryDirectory(prefix="autodrv_early_hold_")
        self.addCleanup(td.cleanup)
        backend = core.MockSolverBackend(cfg, cycle_script=script, clock=core.SystemClock())
        drv = core.AutonomousDriver(cfg, Path(td.name) / "run", backend, clock=core.SystemClock(), mode="replay")
        summary = drv.run()
        self.assertEqual(summary["status"], core.STATUS_STOPPED_PHYSICAL_SNAP_EVENT)
        self.assertEqual(summary["termination_reason"], "STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE")
        self.assertEqual(summary["rejected_attempts_count"], 1)

    def test_15_step2_settle_plateau_and_cost_harvest(self) -> None:
        """V16 regression: step2_settle_frac=0.25 ramps cosine over [0, 0.75] then holds
        flat at amp=1.0 over [0.75, 1.0] so 1-pass staggered solver settles before handoff;
        also verifies harvest_autodrv_run discovers cycle_cost_breakdown JSON/CSV."""
        import harvest_autodrv_run as harv  # noqa: E402
        self.assertIn("cycle_cost_breakdown.json", harv.TOP_LEVEL_ALLOWLIST)
        self.assertIn("cycle_cost_breakdown.csv", harv.TOP_LEVEL_ALLOWLIST)
        cfg = _load_cfg("case4_v8.json")
        self.assertAlmostEqual(cfg["cycle"]["step2_settle_frac"], 0.25, places=12)
        self.assertTrue(cfg["cycle"]["stop_on_invariant_hold_breach"])
        st, meta = _synthetic_state(cfg, center=(0.56, 0.50), d_peak=0.80, width=0.03,
                                    u2_mm=0.00645)
        meta = dict(meta)
        meta["causal_prefix_step"] = 2
        meta["causal_prefix_inc"] = 40
        backend = ab.AbaqusBackend(cfg, repo_root=REPO_ROOT)
        backend._states["cycle04_att01_h0"] = st
        backend._metas["cycle04_att01_h0"] = meta
        summary = ab._state_summary_from_committed(
            st, meta, attempt_id="cycle04_att01_h0", label="C04",
            inp_rel="attempts/cycle04_att01_h0/AUTOC4_CYCLE04_ATT01_H0.inp",
            ev_rel="attempts/cycle04_att01_h0",
            loader={"kind": "terminal", "inp_rel": "x", "ev_rel": "y", "step": 2,
                    "inc": 40, "source_job_id": "synthetic", "attempt_id": "cycle04_att01_h0"})
        req = {
            "cycle": 5, "attempt_index": 1, "halving_level": 0,
            "advance_mm": 0.0002, "target_u2_mm": 0.00665,
            "attempt_id": "cycle05_att01_h0",
            "donor_state": summary, "base_donor_state": summary,
        }
        td = tempfile.TemporaryDirectory(prefix="autodrv_v16_settle_")
        self.addCleanup(td.cleanup)
        prep = backend.prepare_cycle_attempt(cfg, Path(td.name), req)
        self.assertAlmostEqual(prep["prep_meta"]["deck_stats"]["step2_settle_frac"], 0.25, places=12)
        deck = (prep["attempt_dir"] / prep["deck_name"]).read_text(encoding="utf-8").replace("\r\n", "\n")
        block = deck.split("*AMPLITUDE, NAME=AMP_ADVANCE_COSINE, DEFINITION=TABULAR\n", 1)[1].split("\n*", 1)[0]
        pts = [tuple(float(x.strip()) for x in ln.split(",")) for ln in block.splitlines() if ln.strip()]
        self.assertEqual(len(pts), 26)
        self.assertAlmostEqual(pts[-2][0], 0.75, places=9)
        self.assertAlmostEqual(pts[-2][1], 1.0, places=9)
        self.assertAlmostEqual(pts[-1][0], 1.0, places=9)
        self.assertAlmostEqual(pts[-1][1], 1.0, places=9)
        for (_, a0), (_, a1) in zip(pts, pts[1:]):
            self.assertGreaterEqual(a1 + 1e-12, a0)

    def test_16_v17_halved_advance_and_stronger_settle(self) -> None:
        """V17 regression: case4_v9 halves advance to 0.0001 and strengthens settle
        plateau to 0.40 over 80 increments (48 ramp + 32 constant-u2_target increments)."""
        cfg = _load_cfg("case4_v9.json")
        self.assertAlmostEqual(cfg["cycle"]["u2_advance_mm"], 0.0001, places=12)
        self.assertEqual(int(cfg["cycle"]["step2_num_increments"]), 80)
        self.assertAlmostEqual(cfg["cycle"]["step2_settle_frac"], 0.40, places=12)
        self.assertTrue(cfg["cycle"]["stop_on_invariant_hold_breach"])
        st, meta = _synthetic_state(cfg, center=(0.56, 0.50), d_peak=0.80, width=0.03,
                                    u2_mm=0.00705)
        meta = dict(meta)
        meta["causal_prefix_step"] = 2
        meta["causal_prefix_inc"] = 80
        backend = ab.AbaqusBackend(cfg, repo_root=REPO_ROOT)
        aid = "cycle08_att01_h0"
        backend._states[aid] = st
        backend._metas[aid] = meta
        summary = ab._state_summary_from_committed(
            st, meta, attempt_id=aid, label="C08",
            inp_rel=f"attempts/{aid}/AUTOC4_CYCLE08_ATT01_H0.inp",
            ev_rel=f"attempts/{aid}",
            loader={"kind": "terminal", "inp_rel": "x", "ev_rel": "y", "step": 2,
                    "inc": 80, "source_job_id": "synthetic", "attempt_id": aid})
        req = {
            "cycle": 9, "attempt_index": 1, "halving_level": 0,
            "advance_mm": 0.0001, "target_u2_mm": 0.00715,
            "attempt_id": "cycle09_att01_h0",
            "donor_state": summary, "base_donor_state": summary,
        }
        td = tempfile.TemporaryDirectory(prefix="autodrv_v17_settle_")
        self.addCleanup(td.cleanup)
        prep = backend.prepare_cycle_attempt(cfg, Path(td.name), req)
        self.assertAlmostEqual(prep["prep_meta"]["deck_stats"]["step2_settle_frac"], 0.40, places=12)
        deck = (prep["attempt_dir"] / prep["deck_name"]).read_text(
            encoding="utf-8").replace("\r\n", "\n")
        block = deck.split("*AMPLITUDE, NAME=AMP_ADVANCE_COSINE, DEFINITION=TABULAR\n", 1)[1].split("\n*", 1)[0]
        pts = [tuple(float(x.strip()) for x in ln.split(",")) for ln in block.splitlines() if ln.strip()]
        self.assertEqual(len(pts), 26)
        self.assertAlmostEqual(pts[-2][0], 0.60, places=9)
        self.assertAlmostEqual(pts[-1][0], 1.0, places=9)
        self.assertAlmostEqual(pts[-1][1], 1.0, places=9)

    def test_17_v17_case3_halved_advance_and_stronger_settle(self) -> None:
        """V17 Case 3 regression: case3_v4 halves u2_advance to 0.0125 and strengthens
        settle plateau to 0.40 over 80 increments while keeping 64GB/36h and max level 4."""
        cfg = _load_cfg("case3_v4.json")
        self.assertAlmostEqual(cfg["cycle"]["u2_advance_mm"], 0.0125, places=12)
        self.assertEqual(int(cfg["cycle"]["step2_num_increments"]), 80)
        self.assertAlmostEqual(cfg["cycle"]["step2_settle_frac"], 0.40, places=12)
        self.assertTrue(cfg["cycle"]["stop_on_invariant_hold_breach"])
        self.assertEqual(cfg["cycle"]["refinement"]["red_green"]["allowed_max_level"], 4)
        self.assertEqual(cfg["cycle"]["refinement"]["red_green"]["max_refinement_iterations"], 5)
        self.assertEqual(cfg["solver"]["memory_gb"], 64)

    def test_18_v17_case1_halved_advance_and_stronger_settle(self) -> None:
        """V17 Case 1 regression: case1_v9 halves u2_advance to 0.000075 and strengthens
        settle plateau to 0.40 over 80 increments with early-stop kept."""
        cfg = _load_cfg("case1_v9.json")
        self.assertAlmostEqual(cfg["cycle"]["u2_advance_mm"], 0.000075, places=12)
        self.assertEqual(int(cfg["cycle"]["step2_num_increments"]), 80)
        self.assertAlmostEqual(cfg["cycle"]["step2_settle_frac"], 0.40, places=12)
        self.assertTrue(cfg["cycle"]["stop_on_invariant_hold_breach"])

    def test_19_v18_max_preserving_transfer_floor_and_healing_early_stop(self) -> None:
        """V18 regression: Step-1-only healing is invariant; Step-2 healing requires
        reproduction across a halving; prepare applies max-preserving transfer and
        d_lb := max(d_lb, transferred d) floor."""
        self.assertTrue(core.is_invariant_healing_breach(
            ["DAMAGE_HEALING_COUNT_1"],
            {"d_healing_count_step1": 1, "d_healing_count_step2": 0}))
        self.assertFalse(core.is_invariant_healing_breach(
            ["DAMAGE_HEALING_COUNT_1"],
            {"d_healing_count_step1": 0, "d_healing_count_step2": 1}))
        self.assertTrue(core.is_invariant_healing_breach(
            ["DAMAGE_HEALING_COUNT_1"],
            {"d_healing_count_step1": 0, "d_healing_count_step2": 1},
            same_healing_as_prev=True))
        self.assertFalse(core.is_invariant_healing_breach(
            ["STEP2_U2_NON_MONOTONIC"], {"d_healing_count_step1": 1}))
        cfg = _load_cfg("case4_v9.json")
        st, meta = _synthetic_state(cfg, center=(0.56, 0.50), d_peak=0.80, width=0.03,
                                    u2_mm=0.00645)
        meta = dict(meta)
        meta["causal_prefix_step"] = 2
        meta["causal_prefix_inc"] = 80
        backend = ab.AbaqusBackend(cfg, repo_root=REPO_ROOT)
        aid = "cycle07_att01_h0"
        backend._states[aid] = st
        backend._metas[aid] = meta
        summary = ab._state_summary_from_committed(
            st, meta, attempt_id=aid, label="C07",
            inp_rel=f"attempts/{aid}/AUTOC4_CYCLE07_ATT01_H0.inp",
            ev_rel=f"attempts/{aid}",
            loader={"kind": "terminal", "inp_rel": "x", "ev_rel": "y", "step": 2,
                    "inc": 80, "source_job_id": "synthetic", "attempt_id": aid})
        req = {
            "cycle": 8, "attempt_index": 1, "halving_level": 0,
            "advance_mm": 0.0001, "target_u2_mm": 0.00655,
            "attempt_id": "cycle08_att01_h0",
            "donor_state": summary, "base_donor_state": summary,
        }
        td = tempfile.TemporaryDirectory(prefix="autodrv_v18_floor_")
        self.addCleanup(td.cleanup)
        prep = backend.prepare_cycle_attempt(cfg, Path(td.name), req)
        pm = prep["prep_meta"]
        self.assertFalse(pm["transfer_max_preserving"])
        self.assertEqual(pm["transfer_d_policy"], "plain_donor_interpolation")
        self.assertEqual(pm["h_transfer_policy"], "donor_local_interpolation_cap")
        self.assertTrue(pm["d_lb_floor"]["enabled"])
        self.assertGreaterEqual(int(pm["d_lb_floor"]["raised_nodes"]), 0)
        ob = (prep["attempt_dir"] / "cb_obstacle_v1.txt").read_text(encoding="ascii")
        lb_block = ob.split("BEGIND_LB\n", 1)[1].split("\nENDOFD_LB", 1)[0].splitlines()
        bounds = {int(p[0]): (float(p[1]), float(p[2])) for p in
                  (ln.split() for ln in lb_block if ln.strip())}
        snap = json.loads((prep["attempt_dir"] / "mesh_damage_snapshot.json").read_text(encoding="utf-8"))
        dmap = {int(n): float(v) for n, v in snap["d_node"]}
        for n, (vlb, vub) in bounds.items():
            self.assertLessEqual(vlb, vub + 1e-12)
            self.assertLessEqual(vlb, 1.0 + 1e-12)
            self.assertGreaterEqual(vlb, dmap[n] - 1e-4, msg=f"node {n} lb floor")

    def test_20_v18_step2_u2_precision_prevents_roundoff_drop(self) -> None:
        """C1 V18 regression: deck u2 hold/target use 12-decimal precision so Step-2
        prescribed u2 cannot start below hold by 1e-6 rounding."""
        cfg = _load_cfg("case1_v9.json")
        st, meta = _synthetic_state(cfg, center=(0.56, 0.50), d_peak=0.80, width=0.03,
                                    u2_mm=0.00645)
        meta = dict(meta)
        meta["causal_prefix_step"] = 2
        meta["causal_prefix_inc"] = 80
        backend = ab.AbaqusBackend(cfg, repo_root=REPO_ROOT)
        aid = "cycle09_att01_h0"
        backend._states[aid] = st
        backend._metas[aid] = meta
        summary = ab._state_summary_from_committed(
            st, meta, attempt_id=aid, label="C09",
            inp_rel=f"attempts/{aid}/AUTOC1_CYCLE09_ATT01_H0.inp",
            ev_rel=f"attempts/{aid}",
            loader={"kind": "terminal", "inp_rel": "x", "ev_rel": "y", "step": 2,
                    "inc": 80, "source_job_id": "synthetic", "attempt_id": aid})
        req = {
            "cycle": 10, "attempt_index": 1, "halving_level": 0,
            "advance_mm": 0.000075, "target_u2_mm": 0.006525,
            "attempt_id": "cycle10_att01_h0",
            "donor_state": summary, "base_donor_state": summary,
        }
        td = tempfile.TemporaryDirectory(prefix="autodrv_v18_u2prec_")
        self.addCleanup(td.cleanup)
        prep = backend.prepare_cycle_attempt(cfg, Path(td.name), req)
        deck = (prep["attempt_dir"] / prep["deck_name"]).read_text(
            encoding="utf-8").replace("\r\n", "\n")
        rp_lines = [ln for ln in deck.splitlines()
                    if ln.startswith("N_RP, 2, 2,")]
        self.assertEqual(len(rp_lines), 2)
        vals = [float(ln.split(",")[3]) for ln in rp_lines]
        self.assertAlmostEqual(vals[0], 0.00645, places=10)
        self.assertAlmostEqual(vals[1], 0.006525, places=10)
        for ln in rp_lines:
            frac = ln.split(",")[3].strip().split(".")[1]
            self.assertGreaterEqual(len(frac), 9, msg=ln)

    def test_21_v20_plain_d_interpolation_with_d_lb_floor(self) -> None:
        """V20: prepare uses plain donor d interpolation (NOT host-node max d),
        H donor local interpolation cap, and d_lb := max(d_lb, d_transferred) floor;
        plain interpolation preserves donor weighted d while floor makes healing
        impossible for d by construction."""
        import isolated_case2_integrated_multicycle_pilot as pilot
        nodes = {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0)}
        mm = aic.MeshModel(
            nodes=nodes, quads={10: [1, 2, 3, 4]}, tris={},
            n_top={3, 4}, n_bottom={1, 2}, n_pin={1, 2},
            elem_levels={10: 0}, parent_map={}, hanging_ties=[],
            slit_y=0.50, slit_a0=0.50,
        )
        u_src = {n: (0.0, 0.01 * nodes[n][1]) for n in nodes}
        d_src = {1: 0.10, 2: 0.90, 3: 0.20, 4: 0.30}
        lb_src = {1: 0.05, 2: 0.10, 3: 0.05, 4: 0.05}
        dst_nodes = {101: (0.4, 0.1), 102: (0.6, 0.1),
                     103: (0.6, 0.9), 104: (0.4, 0.9)}
        dst_quads = {1: [101, 102, 103, 104]}
        _, d_plain, lb_plain = pilot._interpolate_nodal_state_nonmatching(
            mm, dst_nodes, dst_quads, {}, u_src, d_src, lb_src,
            slit_y=-10.0, slit_a0=-10.0, bin_size=1.0, max_preserving=False,
        )
        host_max_d = max(d_src.values())
        for nid in dst_nodes:
            self.assertLess(d_plain[nid], host_max_d - 1e-6)
            self.assertLessEqual(lb_plain[nid], d_plain[nid] + 1e-12)
        cfg = _load_cfg("case4_v11.json")
        st, meta = _synthetic_state(cfg, center=(0.56, 0.50), d_peak=0.80, width=0.03,
                                    u2_mm=0.00645)
        meta = dict(meta)
        meta["causal_prefix_step"] = 2
        meta["causal_prefix_inc"] = 80
        backend = ab.AbaqusBackend(cfg, repo_root=REPO_ROOT)
        aid = "cycle07_att01_h0"
        backend._states[aid] = st
        backend._metas[aid] = meta
        summary = ab._state_summary_from_committed(
            st, meta, attempt_id=aid, label="C07",
            inp_rel=f"attempts/{aid}/AUTOC4_CYCLE07_ATT01_H0.inp",
            ev_rel=f"attempts/{aid}",
            loader={"kind": "terminal", "inp_rel": "x", "ev_rel": "y", "step": 2,
                    "inc": 80, "source_job_id": "synthetic", "attempt_id": aid})
        req = {
            "cycle": 8, "attempt_index": 1, "halving_level": 0,
            "advance_mm": 0.0001, "target_u2_mm": 0.00655,
            "attempt_id": "cycle08_att01_h0",
            "donor_state": summary, "base_donor_state": summary,
        }
        td = tempfile.TemporaryDirectory(prefix="autodrv_v20_plaind_")
        self.addCleanup(td.cleanup)
        prep = backend.prepare_cycle_attempt(cfg, Path(td.name), req)
        pm = prep["prep_meta"]
        self.assertFalse(pm["transfer_max_preserving"])
        self.assertEqual(pm["transfer_d_policy"], "plain_donor_interpolation")
        self.assertEqual(pm["h_transfer_policy"], "donor_local_interpolation_cap")
        self.assertTrue(pm["d_lb_floor"]["enabled"])
        snap = json.loads((prep["attempt_dir"] / "mesh_damage_snapshot.json").read_text(encoding="utf-8"))
        dmap = {int(n): float(v) for n, v in snap["d_node"]}
        ob = (prep["attempt_dir"] / "cb_obstacle_v1.txt").read_text(encoding="ascii")
        lb_block = ob.split("BEGIND_LB\n", 1)[1].split("\nENDOFD_LB", 1)[0].splitlines()
        bounds = {int(p[0]): (float(p[1]), float(p[2])) for p in
                  (ln.split() for ln in lb_block if ln.strip())}
        for n, (vlb, vub) in bounds.items():
            self.assertLessEqual(vlb, vub + 1e-12)
            self.assertGreaterEqual(vlb, dmap[n] - 1e-4, msg=f"node {n} lb floor")

    def test_22_v21_late_stage_and_documented_snap_exception(self) -> None:
        """V21: late-stage rule below 50% peak (smaller advance, 100 incs, settle 0.45);
        snap exception eligible ONLY with hold-jump-only breach, RF<40% peak at hold end
        and cycle end, healing 0, |E_fr jump|<=10%, falling RF."""
        cfg = _load_cfg("case1_v13.json")
        self.assertEqual(cfg["cycle"]["late_stage"]["u2_advance_mm"], 0.0000375)
        self.assertEqual(cfg["cycle"]["late_stage"]["step2_num_increments"], 100)
        self.assertEqual(cfg["cycle"]["late_stage"]["step2_settle_frac"], 0.45)
        self.assertTrue(cfg["cycle"]["snap_exception"]["enabled"])
        m = {
            "d_healing_count": 0, "h_healing_count": 0,
            "rf2_hold_end_kN": 0.2976, "rf2_end_kN": 0.090888552,
            "e_fr_hold_end_jump_pct": 3.6614,
        }
        donor = {"rf2_kN": 0.32362511}
        peak = 0.88753303
        reasons = ["RF2_HOLD_JUMP_-8.0416PCT_OUTSIDE_PM5PCT"]
        res = core.evaluate_snap_exception(cfg, m, donor, peak, reasons)
        self.assertTrue(res["eligible"], res)
        self.assertFalse(core.evaluate_snap_exception(cfg, dict(m, d_healing_count=1), donor, peak, reasons)["eligible"])
        self.assertFalse(core.evaluate_snap_exception(cfg, dict(m, h_healing_count=1), donor, peak, reasons)["eligible"])
        self.assertFalse(core.evaluate_snap_exception(cfg, dict(m, e_fr_hold_end_jump_pct=10.01), donor, peak, reasons)["eligible"])
        self.assertFalse(core.evaluate_snap_exception(cfg, dict(m, rf2_hold_end_kN=0.40), donor, peak, reasons)["eligible"])
        self.assertFalse(core.evaluate_snap_exception(cfg, dict(m, rf2_end_kN=0.31), donor, peak, reasons)["eligible"])
        self.assertFalse(core.evaluate_snap_exception(cfg, m, donor, peak, ["DAMAGE_HEALING_COUNT_1"])["eligible"])
        # backend applies per-request late-stage settle/increment overrides
        st, meta = _synthetic_state(cfg, center=(0.56, 0.50), d_peak=0.80, width=0.03, u2_mm=0.00645)
        meta = dict(meta); meta["causal_prefix_step"] = 2; meta["causal_prefix_inc"] = 80
        backend = ab.AbaqusBackend(cfg, repo_root=REPO_ROOT)
        aid = "cycle13_att01_h0"
        backend._states[aid] = st; backend._metas[aid] = meta
        summary = ab._state_summary_from_committed(
            st, meta, attempt_id=aid, label="C13",
            inp_rel=f"attempts/{aid}/AUTOC1_CYCLE13_ATT01_H0.inp", ev_rel=f"attempts/{aid}",
            loader={"kind": "terminal", "inp_rel": "x", "ev_rel": "y", "step": 2,
                    "inc": 80, "source_job_id": "synthetic", "attempt_id": aid})
        req = {
            "cycle": 14, "attempt_index": 1, "halving_level": 0,
            "advance_mm": 0.0000375, "target_u2_mm": 0.0064875,
            "attempt_id": "cycle14_att01_h0", "donor_state": summary,
            "base_donor_state": summary, "late_stage_active": True,
            "step2_settle_frac": 0.45, "step2_num_increments": 100,
        }
        td = tempfile.TemporaryDirectory(prefix="autodrv_v21_late_")
        self.addCleanup(td.cleanup)
        prep = backend.prepare_cycle_attempt(cfg, Path(td.name), req)
        pm = prep["prep_meta"]
        self.assertTrue(pm["late_stage_active"])
        self.assertEqual(pm["step2_num_increments"], 100)
        self.assertAlmostEqual(pm["step2_settle_frac"], 0.45, places=12)
        deck = (prep["attempt_dir"] / prep["deck_name"]).read_text(encoding="utf-8")
        self.assertIn("0.01, 1.0, 1.0e-10, 0.01", deck)  # Step-2 dt = 1/100

    @staticmethod
    def _load_mod(name: str, path: Path):
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod


if __name__ == "__main__":
    unittest.main()
