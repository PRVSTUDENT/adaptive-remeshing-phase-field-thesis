#!/usr/bin/env python3
"""Offline tests for generic Step-2 solver-increment subdivision and per-increment RF-u output."""
from __future__ import annotations

import copy
import csv
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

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


def _base_cfg() -> dict:
    raw = json.loads((BASE_DIR / "autonomous_driver_configs/case1_v16.json").read_text(encoding="utf-8"))
    raw = json.loads(json.dumps({k: v for k, v in raw.items() if not k.startswith("_")}))
    raw["cycle"]["u2_advance_mm"] = 1.5e-4
    raw["cycle"]["step2_num_increments"] = 8
    raw["cycle"]["step2_settle_frac"] = 0.4
    raw["cycle"]["cosine_ramp_points"] = 25
    raw["cycle"]["step2_max_u2_increment_mm"] = 1.875e-5
    return raw


def _synthetic_state(cfg: dict, *, center, d_peak: float, width: float, u2_mm: float):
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


def _amp_interp(table, t):
    if t <= table[0][0]:
        return table[0][1]
    for (t0, a0), (t1, a1) in zip(table, table[1:]):
        if t0 <= t <= t1:
            return a1 if t1 == t0 else a0 + (t - t0) / (t1 - t0) * (a1 - a0)
    return table[-1][1]


def _parse_deck_step2(deck_text: str):
    idx = deck_text.index("*STEP, NAME=Step-2-Advance")
    lines = deck_text[idx:].splitlines()
    # *STATIC line values
    j = next(i for i, ln in enumerate(lines) if ln.strip() == "*STATIC")
    static_vals = [float(x) for x in lines[j + 1].split(",")]
    # amplitude table lives before Step-1 in the injected deck
    all_lines = deck_text.splitlines()
    k0 = next(i for i, ln in enumerate(all_lines)
              if ln.strip() == "*AMPLITUDE, NAME=AMP_ADVANCE_COSINE, DEFINITION=TABULAR")
    table = []
    nums = []
    for ln in all_lines[k0 + 1:]:
        if ln.strip().startswith("*"):
            break
        nums.extend(float(x) for x in ln.split(",") if x.strip())
    for a, b in zip(nums[0::2], nums[1::2]):
        table.append((a, b))
    rp_line = next(ln for ln in lines if ln.strip().startswith("N_RP, 2, 2,"))
    u2_target = float(rp_line.split(",")[-1])
    return static_vals, table, u2_target


class TestStep2SubdivisionAndIncrementCurve(unittest.TestCase):
    def test_01_option_validation(self) -> None:
        raw = _base_cfg()
        core.validate_case_config(raw)
        bad1 = copy.deepcopy(raw); bad1["cycle"]["step2_max_u2_increment_mm"] = 0.0
        with self.assertRaises(ValueError):
            core.validate_case_config(bad1)
        bad2 = copy.deepcopy(raw); bad2["cycle"]["step2_max_u2_increment_mm"] = -1.0e-5
        with self.assertRaises(ValueError):
            core.validate_case_config(bad2)

    def test_02_plan_bounds_cosine_actual_increment(self) -> None:
        cyc = {"step2_ramp": "cosine", "step2_settle_frac": 0.4, "cosine_ramp_points": 25}
        u2h, u2t, max_inc = 0.005775, 0.005925, 1.875e-5
        plan = ab.plan_step2_subdivision(cyc, u2h, u2t, 8, max_inc)
        n = plan["step2_num_increments"]
        self.assertTrue(plan["step2_increment_subdivision_enforced"])
        self.assertTrue(plan["step2_increment_subdivision_satisfied"])
        self.assertGreaterEqual(n, 8)
        self.assertGreater(n, 8)  # cosine peak slope requires more than uniform 8
        self.assertLessEqual(plan["step2_max_u2_increment_mm_bound"], max_inc + 1e-15)
        required = int(math.ceil(abs(u2t) * plan["step2_max_amplitude_slope_per_time"] / max_inc - 1e-12))
        self.assertEqual(n, max(8, required))
        table = ab.step2_amplitude_table(cyc, u2h, u2t)
        dt = 1.0 / n
        actual = max(abs(u2t * (_amp_interp(table, k * dt) - _amp_interp(table, (k - 1) * dt)))
                     for k in range(1, n + 1))
        self.assertLessEqual(actual, max_inc * (1.0 + 1e-12))
        # N-1 would violate the analytic bound when N>required base
        self.assertGreater(abs(u2t) * plan["step2_max_amplitude_slope_per_time"] / (n - 1), max_inc)
        p_none = ab.plan_step2_subdivision(cyc, u2h, u2t, 8, None)
        self.assertEqual(p_none["step2_num_increments"], 8)
        self.assertFalse(p_none["step2_increment_subdivision_enforced"])

    def test_03_generated_deck_subdivision_from_prepare(self) -> None:
        cfg = _base_cfg()
        core.validate_case_config(cfg)
        with tempfile.TemporaryDirectory(prefix="autodrv_step2_test_") as td:
            st, meta = _synthetic_state(cfg, center=(0.5, 0.50), d_peak=0.62, width=0.035, u2_mm=0.005775)
            backend = ab.AbaqusBackend(cfg, repo_root=REPO_ROOT)
            backend._states["coarse_donor"] = st
            backend._metas["coarse_donor"] = meta
            summary = ab._state_summary_from_committed(
                st, meta, attempt_id="coarse_donor", label="C00", inp_rel="x", ev_rel="y",
                loader={"kind": "synthetic"})
            u2_target = 0.005925
            req = {"cycle": 12, "attempt_index": 1, "halving_level": 0, "advance_mm": 1.5e-4,
                   "target_u2_mm": u2_target, "attempt_id": "cycle12_att01_h0",
                   "donor_state": summary, "base_donor_state": summary}
            prep = backend.prepare_cycle_attempt(cfg, Path(td) / "run", req)
            deck_path = prep["attempt_dir"] / prep["deck_name"]
            txt = deck_path.read_text(encoding="utf-8").replace("\r\n", "\n")
            static_vals, table, u2t_deck = _parse_deck_step2(txt)
            ds = prep["deck_meta"]["deck_stats"]
            n_eff = int(ds["step2_num_increments"])
            self.assertEqual(n_eff, int(prep["prep_meta"]["step2_num_increments"]))
            sub = ds["step2_subdivision"]
            self.assertTrue(sub["step2_increment_subdivision_enforced"])
            self.assertTrue(sub["step2_increment_subdivision_satisfied"])
            self.assertGreaterEqual(n_eff, 8)
            self.assertLessEqual(sub["step2_max_u2_increment_mm_bound"], 1.875e-5 + 1e-15)
            self.assertAlmostEqual(static_vals[1], 1.0, places=12)      # period
            self.assertAlmostEqual(static_vals[3], 1.0 / n_eff, places=12)  # max dt
            self.assertAlmostEqual(static_vals[0], 1.0 / n_eff, places=12)  # initial dt
            self.assertAlmostEqual(u2t_deck, u2_target, places=12)
            dt = static_vals[3]
            n_steps = int(round(1.0 / dt))
            self.assertGreaterEqual(n_steps, 8)
            actual = max(abs(u2t_deck * (_amp_interp(table, k * dt) - _amp_interp(table, (k - 1) * dt)))
                         for k in range(1, n_steps + 1))
            self.assertLessEqual(actual, 1.875e-5 * (1.0 + 1e-9), msg=f"actual={actual}")

    def test_04_increment_rf_u_csv_writer(self) -> None:
        dat_incs = {
            (1, 2): {"rp": {"u2": 0.005775, "rf2": 0.740}, "phys": {}},
            (1, 1): {"rp": {"u2": 0.005775, "rf2": 0.750}, "phys": {}},
            (2, 1): {"rp": {"u2": 0.00580, "rf2": 0.730}, "phys": {}},
            (2, 2): {"rp": {"u2": 0.00590, "rf2": 0.700}, "phys": {}},
            (2, 3): {"rp": {}, "phys": {}},
        }
        with tempfile.TemporaryDirectory(prefix="autodrv_inc_csv_") as td:
            path, rows = ab.write_increment_rf_u_csv(Path(td), dat_incs)
            self.assertIsNotNone(path)
            self.assertEqual(len(rows), 4)
            with path.open("r", encoding="utf-8", newline="") as fh:
                got = list(csv.DictReader(fh))
            self.assertEqual([(int(r["step"]), int(r["increment"])) for r in got],
                             [(1, 1), (1, 2), (2, 1), (2, 2)])
            self.assertEqual(got[0]["u2_mm"], "0.005775")
            self.assertEqual(got[3]["rf2_kN"], "0.7")


if __name__ == "__main__":
    unittest.main()
