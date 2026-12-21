#!/usr/bin/env python3
"""Offline tests for the real Abaqus backend of the autonomous Method C driver.

No Abaqus/PBS execution: exercises
  * bundle source manifest completeness for all four case configs;
  * byte-exact A6 contract text parity vs existing qualified packages;
  * byte-exact A6 obstacle text parity vs the qualified Case 2 coarse donor;
  * pinned UEL/frozen-UEL hash invariants;
  * causal cutoff selection rules on synthetic DAT/ODB records;
  * cycle prepare (adaptive mark/remesh/transfer/deck/contracts) for Case 2
    (1.25x conforming T3 cavity) and Case 4 (conforming Red-Green) and Case 1;
  * measurement wrapper on a tiny synthetic DAT/ODB fixture (not physical).
"""
from __future__ import annotations

import gzip
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

THIS_DIR = Path(__file__).resolve().parent
BASE_DIR = THIS_DIR.parent
REPO_ROOT = BASE_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
for _p in (str(REPO_ROOT), str(BASE_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import autonomous_driver_v1 as core  # noqa: E402
import autonomous_driver_abaqus as ab  # noqa: E402
import adaptive_increment_controller as aic  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402

PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
FROZEN_SAMPLE = (
    REPO_ROOT
    / "models/pandey_kumar_mode1/100_c5_pdas_snesvi_projected_continuation/f42_mixed_uel.for"
)


def _synthetic_state_and_meta(cfg, *, d_peak: float, width: float, u2_mm: float):
    inp = REPO_ROOT / str(cfg["coarse_donor"]["deck_rel"])
    mesh = sixg.parse_case1_inp_mesh(inp)
    nphys = len(mesh["quads"]) + len(mesh["tris"])
    geom = cfg["geometry"]
    cx = float(geom.get("notch_root_x_mm", 0.5))
    cy = float(geom["slit_y"]) if float(geom["slit_y"]) >= 0.0 else 0.5
    d_node = {}
    for n, (x, y) in mesh["nodes"].items():
        r2 = (x - cx) ** 2 + (y - cy) ** 2
        d_node[n] = min(d_peak, d_peak * math.exp(-r2 / (2.0 * width ** 2)))
    u_disp = {n: (0.0, u2_mm * y) for n, (x, y) in mesh["nodes"].items()}
    d_elem = {}
    for eid, c in mesh["quads"].items():
        d_elem[eid] = sum(d_node[n] for n in c) / 4.0
    for eid, c in mesh["tris"].items():
        d_elem[eid] = sum(d_node[n] for n in c) / 3.0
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
        slit_y=float(geom["slit_y"]), slit_a0=float(geom["slit_a0"]),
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
        "donor_e_fracture_kNmm": 5.45e-5, "elems": nphys,
        "q4": len(mesh["quads"]), "t3": len(mesh["tris"]), "n_nodes": len(mesh["nodes"]),
    }
    return st, meta, mesh, nphys


class TestAutonomousDriverAbaqusOffline(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="autodrv_abq_test_")
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_01_bundle_source_manifest_all_present(self) -> None:
        for case_id in ("case1", "case2", "case3", "case4"):
            cfg = core.load_case_config(case_id=case_id)
            m = ab.bundle_source_manifest(cfg, REPO_ROOT)
            self.assertTrue(m["all_present"], msg=f"{case_id}: missing {m['missing']}")
            self.assertEqual(m["case_id"], case_id)
            self.assertTrue(any(f["rel"].endswith("f42_mixed_uel_committed_obstacle_exp_v5_r2.for") for f in m["files"]))

    def test_02_contract_text_byte_parity_with_existing_package(self) -> None:
        pkg = PKG_BASE / "P1_case2_c01_exp5_r2_r125_nols_u0055_entryq/solve"
        auth_ref = (pkg / "cb_attempt_auth_v1.txt").read_text(encoding="utf-8")
        exec_ref = (pkg / "cb_exec_mode_v3.txt").read_text(encoding="utf-8")
        job = "PK_C2_C01_R125_NOLS_U0055_EQ"
        attempt_id = "pk_c2_c01_r125_nols_u0055_eq-0001"
        auth_id = "PK_C2_C01_R125_NOLS_U0055_EQ-AUTH-0001"
        campaign = "CROSSBENCH_EXP_V5_R2_P1_PK_C2_C01_R125_NOLS_U0055"
        operation = campaign + "_SOLVE"
        deck_sha = core.sha256_upper_file(pkg / "PK_C2_C01_R125_NOLS_U0055.inp")
        mesh_sha = "14C60A224F9A1E81DA958B9DCB58A53807DEFC2266C2B92762FC8F40D126744E"
        auth_gen = ab.build_a6_auth_txt(job, attempt_id, auth_id, campaign, operation, deck_sha, mesh_sha)
        self.assertEqual(auth_gen, auth_ref)
        auth_up = core.sha256_upper_bytes(auth_gen.encode("utf-8"))
        exec_gen = ab.build_a6_exec_txt(job, attempt_id, campaign, operation, 2983, deck_sha, mesh_sha, auth_up)
        self.assertEqual(exec_gen, exec_ref)

    def test_03_obstacle_byte_parity_with_qualified_case2_donor(self) -> None:
        inp = PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp"
        mesh = sixg.parse_case1_inp_mesh(inp)
        ob = ab.build_obstacle_text(mesh["nodes"], mesh["quads"], mesh["tris"], {n: 0.0 for n in mesh["nodes"]})
        ref = (inp.parent / "cb_obstacle_v1.txt").read_text(encoding="ascii").replace("\r\n", "\n")
        self.assertEqual(ob["text"], ref)
        self.assertEqual(ob["mesh_sha256"], "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A")

    def test_04_pinned_uel_and_frozen_uel_hashes(self) -> None:
        r2 = PKG_BASE / "P2_case4_c06_exp5_r2_conf_u00920_entryq/solve" / core.EXP_V5_R2_UEL_FILENAME
        self.assertEqual(core.sha256_upper_file(r2), core.EXP_V5_R2_UEL_SHA256)
        self.assertEqual(core.sha256_upper_file(FROZEN_SAMPLE), core.FROZEN_UEL_SHA256)
        self.assertNotEqual(core.EXP_V5_R2_UEL_SHA256, core.FROZEN_UEL_SHA256)

    def test_05_select_causal_cutoff_rules_synthetic(self) -> None:
        dat_incs = {}
        frames = [{"increment": 0, "frame_value": 0.0}]
        for inc, dmax in ((1, 0.10), (2, 0.31), (3, 0.45)):
            dat_incs[(1, inc)] = {"phys": {1: (0.0, 0.0, dmax)},
                                  "rp": {"u2": 0.001 * inc, "rf2": 0.5 + 0.01 * inc}}
            frames.append({"increment": inc, "frame_value": 0.1 * inc})
        odb = {"steps": [{"step_name": "Step-1", "frames": frames}]}
        cfg = core.load_case_config(case_id="case2")
        sel = ab.select_causal_cutoff(dat_incs, odb, cfg)
        self.assertEqual((sel["step"], sel["inc"]), (1, 2))
        self.assertEqual(sel["cutoff_rule"], "max_d_threshold")
        self.assertAlmostEqual(sel["cutoff_trigger_value"], 0.30)
        self.assertAlmostEqual(sel["cutoff_max_d"], 0.31)
        # threshold never reached -> fallback last frame
        cfg_hi = json.loads(json.dumps({k: v for k, v in cfg.items() if not k.startswith("_")}))
        cfg_hi["coarse_donor"]["causal_cutoff"]["threshold"] = 0.90
        sel_hi = ab.select_causal_cutoff(dat_incs, odb, cfg_hi)
        self.assertEqual((sel_hi["step"], sel_hi["inc"]), (1, 3))
        self.assertEqual(sel_hi["cutoff_rule"], "max_d_threshold_fallback_last_frame")
        # last_frame rule
        cfg_last = json.loads(json.dumps({k: v for k, v in cfg.items() if not k.startswith("_")}))
        cfg_last["coarse_donor"]["causal_cutoff"]["rule"] = "last_frame"
        sel_last = ab.select_causal_cutoff(dat_incs, odb, cfg_last)
        self.assertEqual((sel_last["step"], sel_last["inc"]), (1, 3))
        self.assertEqual(sel_last["cutoff_rule"], "last_frame")

    def _prepare_synthetic(self, case_id: str, *, d_peak: float, width: float, u2_hold: float,
                           target_u2: float, advance: float, cfg_name: str | None = None):
        cfg = (
            core.load_case_config(path=BASE_DIR / "autonomous_driver_configs" / cfg_name)
            if cfg_name is not None
            else core.load_case_config(case_id=case_id)
        )
        st, meta, mesh, nphys = _synthetic_state_and_meta(
            cfg, d_peak=d_peak, width=width, u2_mm=u2_hold)
        backend = ab.AbaqusBackend(cfg)
        backend._states["coarse_donor"] = st
        backend._metas["coarse_donor"] = meta
        summary = ab._state_summary_from_committed(
            st, meta, attempt_id="coarse_donor", label="C00", inp_rel="x", ev_rel="y",
            loader={"kind": "synthetic"})
        req = {"cycle": 1, "attempt_index": 1, "halving_level": 0, "advance_mm": advance,
               "target_u2_mm": target_u2, "attempt_id": "cycle01_att01_h0",
               "donor_state": summary, "base_donor_state": summary}
        out = self.tmp / case_id
        prep = backend.prepare_cycle_attempt(cfg, out, req)
        return cfg, prep, mesh, nphys, out

    def _assert_common_prepare(self, cfg, prep, out: Path) -> None:
        adir = prep["attempt_dir"]
        self.assertTrue(adir.is_dir())
        pm = prep["prep_meta"]
        self.assertTrue(pm["conformity"]["conforming_q4_t3"])
        self.assertEqual(pm["conformity"]["hanging_ties"], 0)
        self.assertGreater(pm["conformity"]["min_q4_jacobian"], 0.0)
        self.assertGreater(pm["conformity"]["min_t3_area"], 0.0)
        self.assertEqual(pm["receiver"]["hanging_ties"], 0)
        self.assertEqual(len(prep["tr_state"].mesh.hanging_ties), 0)
        # files + hashes
        deck_path = adir / prep["deck_name"]
        self.assertTrue(deck_path.is_file())
        self.assertEqual(prep["deck_meta"]["deck_sha256_upper"], core.sha256_upper_file(deck_path))
        self.assertEqual(core.sha256_upper_file(adir / prep["uel_name"]), core.EXP_V5_R2_UEL_SHA256)
        for stem in ("cb_obstacle_v1", "cb_attempt_auth_v1", "cb_exec_mode_v3"):
            txt = adir / f"{stem}.txt"
            sha = adir / f"{stem}.sha256"
            self.assertTrue(txt.is_file() and sha.is_file(), msg=stem)
            self.assertEqual(sha.read_text(encoding="utf-8").strip(), core.sha256_upper_file(txt))
        auth_txt = (adir / "cb_attempt_auth_v1.txt").read_text(encoding="utf-8")
        exec_txt = (adir / "cb_exec_mode_v3.txt").read_text(encoding="utf-8")
        ob_txt = (adir / "cb_obstacle_v1.txt").read_text(encoding="ascii")
        self.assertIn(f"uel_sha256={core.EXP_V5_R2_UEL_SHA256}", auth_txt)
        self.assertIn(f"uel_anchor_sha256={core.EXP_V5_R2_ANCHOR_SHA256}", auth_txt)
        self.assertIn(f"job={prep['job']}", auth_txt)
        self.assertIn("attempt=cycle01_att01_h0", auth_txt)
        self.assertIn(f"uel_anchor={core.EXP_V5_R2_ANCHOR_SHA256}", ob_txt)
        self.assertIn(f"nphys={pm['receiver']['elems']}", ob_txt)
        self.assertIn("auth_digest_file=cb_attempt_auth_v1.sha256", exec_txt)
        self.assertIn("marker_bytes=4", exec_txt)
        # prepare meta persisted
        on_disk = json.loads((adir / "prepare_meta.json").read_text(encoding="utf-8"))
        self.assertEqual(on_disk["attempt_id"], "cycle01_att01_h0")
        self.assertEqual(on_disk["uel_sha256"], core.EXP_V5_R2_UEL_SHA256)
        self.assertEqual(on_disk["frozen_uel_sha256_untouched"], core.FROZEN_UEL_SHA256)
        # deck structure (EXP_V5_R2 hold + advance)
        deck = deck_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        for needle in (
            "** Abaqus Input Deck - EXP_V5_R2 (C1 Regime B, 3DCE168B) Conforming Method C",
            f"*HEADING\nEXP_V5_R2 Method C {prep['job']}\n",
            "*AMPLITUDE, NAME=CONST_HOLD", "0.0, 1.0, 1.0, 1.0",
            "*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=200",
            "*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=1000, EXTRAPOLATION=NO",
            "*CONTROLS, PARAMETERS=TIME INCREMENTATION\n20, 20, 25, 35, 30, 4, 50, 10",
            "*CONTROLS, PARAMETERS=LINE SEARCH\n0",
            f"N_RP, 2, 2, {prep['u2_hold_mm']:.12f}",
            f"N_RP, 2, 2, {prep['u2_target_mm']:.12f}",
            "S, MISESERI, MISESAVG, EVOL, SDV",
            "*INITIAL CONDITIONS, TYPE=SOLUTION",
            "** Hanging *EQUATION terms: 0",
        ):
            self.assertIn(needle, deck)
        self.assertNotIn("N_RP, 2, 2, 0.000000", deck)
        # no absolute local paths in prepared meta
        self.assertNotIn("D:\\\\", json.dumps(on_disk))

    def test_06_prepare_case2_ratio_cavity_cycle(self) -> None:
        cfg, prep, mesh, nphys, out = self._prepare_synthetic(
            "case2", d_peak=0.32, width=0.035, u2_hold=0.005501, target_u2=0.0058,
            advance=0.000299)
        self._assert_common_prepare(cfg, prep, out)
        pm = prep["prep_meta"]
        self.assertEqual(pm["refinement"]["strategy"], "ratio_cavity_base")
        self.assertEqual(pm["refinement"]["ratio_power"], 1)
        self.assertAlmostEqual(pm["refinement"]["ratio"], 1.25)
        self.assertGreater(pm["refinement"]["cavity_eids_count"], 0)
        rec = pm["receiver"]
        self.assertGreater(rec["elems"], nphys)
        self.assertLess(rec["elems"], 5000)
        self.assertGreater(rec["t3"], 0)
        self.assertEqual(len(pm["hole_checks"]), 1)
        self.assertTrue(pm["hole_checks"][0]["untouched"])
        self.assertAlmostEqual(pm["hole_checks"][0]["cx"], 0.65, places=4)
        self.assertAlmostEqual(pm["hole_checks"][0]["cy"], 0.65, places=4)
        self.assertAlmostEqual(pm["u2_hold_mm"], 0.005501, places=9)
        self.assertAlmostEqual(pm["u2_target_mm"], 0.0058, places=9)
        self.assertIn("Step-2-Advance", (prep["attempt_dir"] / prep["deck_name"]).read_text(encoding="utf-8"))

    def test_07_prepare_case4_red_green_cycle(self) -> None:
        cfg, prep, mesh, nphys, out = self._prepare_synthetic(
            "case4", d_peak=0.60, width=0.05, u2_hold=0.00565, target_u2=0.00605,
            advance=0.0004)
        self._assert_common_prepare(cfg, prep, out)
        pm = prep["prep_meta"]
        self.assertEqual(pm["refinement"]["strategy"], "red_green_current")
        self.assertGreater(pm["refinement"]["marked_eids_count"], 0)
        self.assertFalse(pm["refinement"]["same_mesh_continuation"])
        self.assertEqual(len(pm["hole_checks"]), 7)
        self.assertTrue(all(h["untouched"] for h in pm["hole_checks"]))
        rec = pm["receiver"]
        self.assertGreater(rec["elems"], nphys)
        self.assertEqual(pm["receiver"]["hanging_ties"], 0)
        self.assertEqual(cm_slit(prep), -1.0)

    def test_08_prepare_case1_ratio_cavity_cycle(self) -> None:
        cfg, prep, mesh, nphys, out = self._prepare_synthetic(
            "case1", d_peak=0.38, width=0.035, u2_hold=0.006934, target_u2=0.007234,
            advance=0.0003)
        self._assert_common_prepare(cfg, prep, out)
        pm = prep["prep_meta"]
        self.assertEqual(pm["refinement"]["strategy"], "ratio_cavity_base")
        self.assertGreater(pm["refinement"]["cavity_eids_count"], 0)
        self.assertEqual(len(pm["hole_checks"]), 0)
        self.assertLess(pm["receiver"]["elems"], 4000)
        self.assertGreater(pm["receiver"]["elems"], nphys)

    def test_10_prepare_case2_refined_donor_cycle1_offline(self) -> None:
        cfg, prep, mesh, nphys, out = self._prepare_synthetic(
            "case2", d_peak=0.32, width=0.035, u2_hold=0.0044148808,
            target_u2=0.0047148808, advance=0.0003, cfg_name="case2_v7.json")
        self._assert_common_prepare(cfg, prep, out)
        self.assertEqual(prep["prep_meta"]["refinement"]["strategy"], "ratio_cavity_base")
        self.assertEqual(len(prep["prep_meta"]["hole_checks"]), 1)
        self.assertTrue(prep["prep_meta"]["hole_checks"][0]["untouched"])
        self.assertEqual(nphys, 3943)

    # ---- synthetic measurement wrapper test (tiny 2D grid; not physical)
    def _build_tiny_measure_fixture(self, adir: Path, job: str, *, heal: bool = False,
                                    omit_node: int | None = None,
                                    adv_scale: float | None = None):
        adir.mkdir(parents=True, exist_ok=True)
        # 2x2 quad grid on unit square
        coords = {
            1: (0.0, 0.0), 2: (0.5, 0.0), 3: (1.0, 0.0),
            4: (0.0, 0.5), 5: (0.5, 0.5), 6: (1.0, 0.5),
            7: (0.0, 1.0), 8: (0.5, 1.0), 9: (1.0, 1.0),
        }
        quads = {1: [1, 2, 5, 4], 2: [2, 3, 6, 5], 3: [4, 5, 8, 7], 4: [5, 6, 9, 8]}
        lines = ["*HEADING", f"SYNTHETIC MEASURE TEST {job}", "*NODE"]
        for n in sorted(coords):
            lines.append(f"{n}, {coords[n][0]:.8f}, {coords[n][1]:.8f}")
        lines += ["*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD"]
        for eid in sorted(quads):
            lines.append(f"{eid}, " + ", ".join(str(n) for n in quads[eid]))
        lines += ["*ELEMENT, TYPE=CPE4, ELSET=umatelem_quad"]
        for eid in sorted(quads):
            lines.append(f"{eid}, " + ", ".join(str(n) for n in quads[eid]))
        lines += ["*NSET, NSET=N_BOTTOM", "1, 2, 3", "*NSET, NSET=N_TOP", "7, 8, 9",
                  "*NSET, NSET=N_PIN", "1"]
        (adir / f"{job}.inp").write_text("\n".join(lines) + "\n", encoding="utf-8")

        def dfield(scale: float):
            return {n: (0.30 if n == 5 else 0.10) * scale for n in coords}

        states = {
            ("hold", 1): {"u2": 0.005, "rf2": 0.990, "d": dfield(1.0)},
            ("hold", 2): {"u2": 0.005, "rf2": 0.980, "d": dfield(1.05)},
            ("adv", 1): {"u2": 0.006, "rf2": 0.800,
                         "d": dfield(adv_scale if adv_scale is not None else (0.80 if heal else 1.10))},
        }
        gps = {"hold1": 1.0, "hold2": 1.0, "adv": 1.0}

        def dat_block(step: int, inc: int, st: dict, tag: str) -> str:
            out = [f"S T E P {step} S T A T I C", f"INCREMENT {inc} SUMMARY"]
            out.append("NODE SET N_RP")
            out.append(f" 999999 {st['u2']:.7E} {st['rf2']:.7E}")
            out.append("MAXIMUM")
            out.append("NODE SET N_PHYS")
            for n in sorted(coords):
                if omit_node is not None and int(n) == int(omit_node):
                    continue
                out.append(f" {n} 0.0000000E+00 {st['u2'] * coords[n][1]:.7E} {st['d'][n]:.7E}")
            out.append("MAXIMUM")
            return "\n".join(out)

        dat_txt = "\n".join([
            dat_block(1, 1, states[("hold", 1)], "hold1"),
            dat_block(1, 2, states[("hold", 2)], "hold2"),
            dat_block(2, 1, states[("adv", 1)], "adv"),
        ]) + "\n"
        (adir / f"{job}.dat").write_text(dat_txt, encoding="utf-8")

        def sdv_rows(dmap: dict):
            rows = []
            for eid, conn in quads.items():
                d_el = sum(dmap[n] for n in conn) / 4.0
                for gp in range(1, 5):
                    rows.append([eid, gp, d_el])
            return rows

        # Small deterministic debonded damage states; h = 0.5*d + 1e-4
        def frame(inc: int, st: dict) -> dict:
            d = st["d"]
            return {
                "increment": inc, "frame_value": 0.1 * inc,
                "sdvs": {
                    "SDV1": sdv_rows(d),
                    "SDV2": [[eid, gp, 0.5 * val + 1.0e-4] for eid, gp, val in sdv_rows(d)],
                },
            }

        odb = {"steps": [
            {"step_name": "Step-1-Hold", "frames": [frame(1, states[("hold", 1)]), frame(2, states[("hold", 2)])]},
            {"step_name": "Step-2-Advance", "frames": [frame(1, states[("adv", 1)])]},
        ]}
        (adir / "odb_extract.json.gz").write_bytes(
            gzip.compress(json.dumps(odb).encode("utf-8")))

    def test_09_measure_attempt_synthetic_wrapper(self) -> None:
        cfg = core.load_case_config(case_id="case1")
        adir = self.tmp / "measure_synth"
        job = "SYNTH_MEASURE_JOB"
        self._build_tiny_measure_fixture(adir, job, heal=False)
        donor = {"rf2_kN": 1.000, "e_elastic_kNmm": 0.001, "e_fracture_kNmm": 0.001,
                 "max_d": 0.25}
        m = ab.measure_attempt(adir, job, adir / f"{job}.inp", cfg, donor)
        self.assertFalse(m.get("missing_outputs"))
        self.assertEqual(m["elems"], 4)
        self.assertEqual(m["q4"], 4)
        self.assertEqual(m["t3"], 0)
        self.assertEqual(m["n_nodes"], 9)
        self.assertAlmostEqual(m["rf2_hold_end_jump_pct"], -2.0, places=6)
        self.assertAlmostEqual(m["rf2_end_kN"], 0.8, places=9)
        self.assertAlmostEqual(m["u2_start_mm"], 0.005, places=9)
        self.assertAlmostEqual(m["u2_end_mm"], 0.006, places=9)
        self.assertEqual(m["d_healing_count"], 0)
        self.assertEqual(m["h_healing_count"], 0)
        self.assertEqual(m["nodes_d_ge_0p5"], 0)
        self.assertAlmostEqual(m["max_d_end"], 0.33, places=6)
        self.assertEqual(m["tip_x_mm"], 0.5)
        self.assertEqual(m["tip_y_mm"], 0.5)
        self.assertEqual(m["holes_detected"], 0)
        self.assertIsNone(m["holes_untouched"])
        self.assertEqual(m["terminal_step"], 2)
        self.assertEqual(m["terminal_inc"], 1)
        # gate accepts this synthetic passing record
        cfg2 = json.loads(json.dumps({k: v for k, v in cfg.items() if not k.startswith("_")}))
        cfg2["cycle"]["max_cycles"] = 1
        m["solver_status"] = "SOLVED"; m["exit_status"] = 0; m["sta_completed_successfully"] = True
        self.assertTrue(core.evaluate_gate(cfg2, m, donor)["accepted"])
        # healing detection variant
        adir2 = self.tmp / "measure_synth_heal"
        self._build_tiny_measure_fixture(adir2, job, heal=True)
        m2 = ab.measure_attempt(adir2, job, adir2 / f"{job}.inp", cfg, donor)
        self.assertEqual(m2["d_healing_count"], 1)
        self.assertLess(m2["min_dd"], -1.0e-6)
        self.assertFalse(core.evaluate_gate(cfg2, m2, donor)["accepted"])
        adir_tiny = self.tmp / "measure_synth_roundoff"
        self._build_tiny_measure_fixture(
            adir_tiny, job, heal=False, adv_scale=1.05 - (1.49e-8 / 0.15)
        )
        m_tiny = ab.measure_attempt(adir_tiny, job, adir_tiny / f"{job}.inp", cfg, donor)
        self.assertLess(m_tiny["min_dd"], -1.0e-8)
        self.assertGreater(m_tiny["min_dd"], -1.0e-6)
        self.assertEqual(m_tiny["d_healing_count"], 0)
        m_tiny["solver_status"] = "SOLVED"; m_tiny["exit_status"] = 0
        m_tiny["sta_completed_successfully"] = True
        gate_tiny = core.evaluate_gate(cfg2, m_tiny, donor)
        self.assertFalse(any(r.startswith("DAMAGE_HEALING_COUNT_") for r in gate_tiny.get("reasons", [])))

        # Fully constrained node omitted from Abaqus NODE PRINT (e.g. N_PIN +
    # N_BOTTOM + BC-collar DOF3): measurement must default it to zero, not KeyError.
        adir3 = self.tmp / "measure_synth_omit"
        self._build_tiny_measure_fixture(adir3, job, heal=False, omit_node=5)
        m3 = ab.measure_attempt(adir3, job, adir3 / f"{job}.inp", cfg, donor)
        self.assertFalse(m3.get("missing_outputs"))
        self.assertEqual(m3["elems"], 4)
        self.assertEqual(m3["terminal_step"], 2)
        # helper-level check: omitted node has zero u/d, present nodes preserved
        u, d = ab._dat_phys_nodal({1: (1.0e-3, 2.0e-3, 0.25)}, {1: (0.0, 0.0), 2: (1.0, 0.0)})
        self.assertEqual(u[1], (1.0e-3, 2.0e-3))
        self.assertAlmostEqual(d[1], 0.25)
        self.assertEqual(u[2], (0.0, 0.0))
        self.assertEqual(d[2], 0.0)


def cm_slit(prep: dict) -> float:
    return float(prep["tr_state"].mesh.slit_y)


if __name__ == "__main__":
    unittest.main()
