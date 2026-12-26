#!/usr/bin/env python3
"""Prepare Case 1 guard-corrected continuation from accepted cycle 16 (offline only; no submission)."""
from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import autonomous_driver_v1 as core  # noqa: E402

CFG_DIR = HERE / "autonomous_driver_configs"
OUT = HERE / "c1_guard_correction_prep_20261226"
OUT.mkdir(parents=True, exist_ok=True)
SNAP = HERE / "autonomous_driver_v1_evidence/case1_real_v21disc4l0_diag2_guard/attempts/cycle16_att01_h0_r3/mesh_damage_snapshot.json"


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def build_config() -> Path:
    base = json.loads((CFG_DIR / "case1_v20.json").read_text(encoding="utf-8"))
    cfg = copy.deepcopy(base)
    cfg["title"] = (
        "C1 V21DISC4L0 guard-corrected continuation from accepted c16: coarse-ahead-only rejection "
        "enlarges damage-derived path-ahead refinement band and retries with unchanged advance; "
        "damage-outside-refined retains advance halving; interval 1.50e-4 mm; Step-2 max increment 1.875e-5 mm"
    )
    cfg["variant"] = "C1_GUARD_ENLARGE_CONTINUATION_FROM_C16"
    cg = cfg["coverage_guard"]
    cg["coarse_ahead_policy"] = "enlarge_path_ahead_retry"
    cg["max_coarse_ahead_enlargements"] = 3
    cg["coarse_ahead_enlarge_step_l0"] = 4.0
    cg["notes"] = (
        "Generic post-cycle guard with policy-aware rollback. If rejection is caused by coarse elements h>l0/2 "
        "within ahead_h_guard_l0*l0 ahead of the tip (and no damage-outside-refined/secondary-hotspot reason), "
        "return to the previous accepted donor state, keep the remesh advance unchanged, enlarge the damage-derived "
        "path-ahead refinement band/h-guard evaluation radius by coarse_ahead_enlarge_step_l0*l0 per retry level "
        "(level 1: effective eval/refine radius 8*l0, corridor half-height +4*l0, red-green iteration cap +1), "
        "retry until the guard zone has h<=l0/2; stop after max_coarse_ahead_enlargements=3. If damage develops "
        "outside refined elements or a secondary hotspot outside refined region persists, retain advance halving "
        "(max_coverage_halvings=10). Config-enabled example; gates, healing, severance and snap policy unchanged."
    )
    cfg["note"] = (
        "26 Dec 2026 Case 1 guard-corrected continuation from accepted diagnostic cycle 16 "
        "(u2=0.006525 mm, RF2=0.70139545 kN, 6,393 elements; same frozen V21DISC4L0 geometry/donor/physics/UEL). "
        "Implements supervisor-directed generic guard correction: coarse-ahead-only rejection returns previous "
        "accepted donor and retries with enlarged damage-derived path-ahead refinement band instead of halving "
        "advance; damage-outside-refined retains advance halving. Preserves hold gate +-5%, healing zero, "
        "severance RF2<=5% peak, snap policy and max Step-2 increment 1.875e-5 mm. Offline prepared for author "
        "approval; no Case 1 continuation submitted."
    )
    # exact diff audit vs case1_v20
    diff = {}
    def walk(a, b, prefix=""):
        if isinstance(a, dict) and isinstance(b, dict):
            for k in sorted(set(a) | set(b)):
                p = f"{prefix}.{k}" if prefix else k
                if k not in a: diff[p] = {"added": b[k]}
                elif k not in b: diff[p] = {"removed": a[k]}
                elif a[k] != b[k]: walk(a[k], b[k], p)
        else:
            diff[prefix] = {"from": a, "to": b}
    walk(base, cfg)
    core.validate_case_config(cfg)
    p = CFG_DIR / "case1_v21.json"
    p.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    return p, diff


def render_previews():
    s = json.loads(SNAP.read_text(encoding="utf-8"))
    assert int(s.get("cycle")) == 16 and s.get("status") == "SOLVED_PENDING_GATE"
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
    dmap = {int(r[0]): float(r[1]) for r in s.get("d_elem", [])}
    polys, dvals, edges = [], [], set()
    conn_q, conn_t = s["quads"], s["tris"]
    for q in conn_q:
        eid = int(q[0]); ids = [int(x) for x in q[1:]]
        polys.append([nodes[i] for i in ids]); dvals.append(dmap.get(eid, 0.0))
        for k in range(len(ids)):
            a, b = ids[k], ids[(k + 1) % len(ids)]; edges.add((a, b) if a < b else (b, a))
    for t in conn_t:
        eid = int(t[0]); ids = [int(x) for x in t[1:]]
        polys.append([nodes[i] for i in ids]); dvals.append(dmap.get(eid, 0.0))
        for k in range(len(ids)):
            a, b = ids[k], ids[(k + 1) % len(ids)]; edges.add((a, b) if a < b else (b, a))
    assert len(polys) == 6393, len(polys)
    segs = [[nodes[a], nodes[b]] for a, b in edges]
    dvals = np.asarray(dvals, dtype=float)
    sub = ("Case 1 guard-corrected continuation donor · accepted cycle 16 · u2 = 0.006525 mm · "
           "RF2 = 0.70139545 kN · 6,393 elements · 3,921 Q4 + 2,472 T3 · offline preview; not submitted")
    paths = {}
    for kind in ("mesh_only", "damage_only"):
        fig = Figure(figsize=(19.2, 10.8), dpi=100, facecolor="white")
        canvas = FigureCanvasAgg(fig)
        fig.text(0.5, 0.955, "Case 1 guard-corrected continuation — cycle-16 donor (starting state)",
                 ha="center", va="center", fontsize=24, fontweight="bold")
        fig.text(0.5, 0.905, sub, ha="center", va="center", fontsize=12.5, color="#333333")
        ax = fig.add_axes([0.30, 0.145, 0.40, 0.66])
        ax.set_xlim(0.0, 1.0); ax.set_ylim(0.0, 1.0); ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("x (mm)", fontsize=12); ax.set_ylabel("y (mm)", fontsize=12)
        ax.set_xticks([0.0, 0.5, 1.0]); ax.set_yticks([0.0, 0.5, 1.0]); ax.tick_params(labelsize=10)
        for sp in ax.spines.values(): sp.set_linewidth(1.0); sp.set_color("#111111")
        if kind == "mesh_only":
            ax.add_collection(LineCollection(segs, colors="#2b2b2b", linewidths=0.20, antialiased=False))
            ax.set_title("Donor adaptive mesh — mesh only", fontsize=17, pad=10)
            outp = OUT / "C1_GUARD_FIX_c16_donor_mesh_only.png"
        else:
            pc = PolyCollection(polys, array=dvals, cmap="inferno", norm=Normalize(0.0, 1.0),
                                edgecolors="none", linewidths=0.0, antialiased=False)
            ax.add_collection(pc)
            ax.set_title("Donor phase-field damage — damage only", fontsize=17, pad=10)
            cax = fig.add_axes([0.70, 0.145, 0.015, 0.66])
            cb = fig.colorbar(pc, cax=cax); cb.set_ticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
            cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d", fontsize=12)
            outp = OUT / "C1_GUARD_FIX_c16_donor_damage_only.png"
        canvas.draw(); arr = np.asarray(canvas.buffer_rgba())[:, :, :3]
        assert arr.shape == (1080, 1920, 3), arr.shape
        Image.fromarray(arr).save(outp); paths[kind] = outp
    return paths, {"nodes": len(nodes), "elems": len(polys), "q4": len(conn_q), "t3": len(conn_t),
                   "d_min": float(np.min(dvals)), "d_max": float(np.max(dvals)),
                   "u2_mm": s.get("u2_mm"), "rf2_kN": s.get("rf2_kN"), "tip_xy_mm": s.get("tip_xy_mm")}


def run_tests():
    tests = [
        "results/validation/adaptive_increment_controller_v1/tests/test_autonomous_driver_guard_enlarge.py",
        "results/validation/adaptive_increment_controller_v1/tests/test_autonomous_driver_coverage_guard_and_peak_stop.py",
        "results/validation/adaptive_increment_controller_v1/tests/test_autonomous_driver_v1.py",
        "results/validation/adaptive_increment_controller_v1/tests/test_autonomous_driver_step2_subdivision.py",
        "results/validation/adaptive_increment_controller_v1/tests/test_autonomous_driver_rf_tail_extension.py",
    ]
    out_txt, summary = [], {}
    for t in tests:
        r = subprocess.run([sys.executable, "-m", "unittest", t, "-v"], cwd=str(REPO),
                           capture_output=True, text=True)
        out_txt.append(f"### {Path(t).name}\n{r.stdout}\n{r.stderr}")
        summary[Path(t).name] = {"returncode": r.returncode, "passed": r.returncode == 0}
        assert r.returncode == 0, (t, r.stderr[-2000:])
    tp = OUT / "C1_GUARD_ENLARGE_TEST_OUTPUT_20261226.txt"
    tp.write_text("\n".join(out_txt), encoding="utf-8")
    return tp, summary


def main():
    cfg_p, diff = build_config()
    cfg = core.load_case_config(path=cfg_p)
    previews, snap_info = render_previews()
    test_out, test_summary = run_tests()
    driver_files = [
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1.py",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_abaqus.py",
        "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v21.json",
    ]
    prep = {
        "schema": "C1_GUARD_CORRECTION_PREP_V1", "date": "2026-12-26", "case_id": "case1",
        "status": "PREPARED_FOR_AUTHOR_APPROVAL_NOT_SUBMITTED", "pbs_submitted": False,
        "resume_from_accepted_cycle": 16,
        "resume_source_job_id": "1431540.mmaster02",
        "donor_state": {"attempt_id": "cycle16_att01_h0_r3", "accepted_cycle": 16,
                        "u2_mm": 0.006525, "rf2_kN": 0.70139545, **snap_info},
        "config_path": str(cfg_p.relative_to(REPO)).replace("\\", "/"),
        "config_sha256": sha(cfg_p),
        "diff_from_case1_v20": diff,
        "coverage_guard": cfg["coverage_guard"],
        "generic_guard_correction": {
            "policy": "enlarge_path_ahead_retry",
            "trigger": "coverage guard rejection with coarse element(s) h>l0/2 within 4*l0 ahead of tip and no damage-outside-refined/secondary-hotspot reason",
            "action": "return to previous accepted donor state; keep remesh advance unchanged; increment coverage_enlarge_level; retry",
            "enlargement": "level k: effective damage-derived eval/refine band radius = (4 + 4*k)*l0 (level 1 = 8*l0); corridor half-height +4*k*l0 (level 1 = 0.08 mm); red-green allowed level/iteration cap +k; refine until guard-zone h<=l0/2",
            "damage_outside_policy": "retain advance halving and max_coverage_halvings=10; combined damage+coarse reason falls back to halving",
            "max_coarse_ahead_enlargements": 3,
            "stop_if_exhausted": "STOPPED_COVERAGE_GUARD_LIMIT / COVERAGE_GUARD_MAX_ENLARGEMENTS_3_PRESERVE_FOR_REVIEW",
            "preserved": "physics, geometry, UEL, V21DISC4L0 donor R=4*l0, refinement ratio 1.25, hold gate +-5%, healing zero, severance RF2<=5% peak, snap policy, nominal remesh interval 1.50e-4 mm and max Step-2 increment 1.875e-5 mm",
        },
        "offline_verification": {"tests": test_summary, "test_output_path": str(test_out.relative_to(REPO)).replace("\\", "/"),
                                 "test_output_sha256": sha(test_out)},
        "previews": {k: {"path": str(v.relative_to(REPO)).replace("\\", "/"), "sha256": sha(v)} for k, v in previews.items()},
        "source_hashes": {rel: sha(REPO / rel) for rel in driver_files},
        "snapshot_path": str(SNAP.relative_to(REPO)).replace("\\", "/"),
        "snapshot_sha256": sha(SNAP),
        "next_gate": "Author visual approval of the cycle-16 donor previews and guard-correction plan before package staging; no Case 1 submission yet.",
        "thesis_case1_result_replaced": False,
    }
    (OUT / "C1_GUARD_CORRECTION_PREP_20261226.json").write_text(json.dumps(prep, indent=2) + "\n", encoding="utf-8")
    md = f"""# Case 1 guard-corrected continuation preparation (offline; not submitted)

- Resume source: accepted cycle 16 of job 1431540 (`cycle16_att01_h0_r3`), u2 0.006525 mm, RF2 0.70139545 kN, 6,393 elements (3,921 Q4, 2,472 T3, 5,295 nodes).
- New config: `{prep['config_path']}` SHA256 `{prep['config_sha256']}`.
- **Guard correction:** coarse-ahead-only rejection returns to previous accepted donor, keeps advance unchanged, increments enlargement level and retries with enlarged damage-derived path-ahead refinement band/eval radius by 4*l0 per level until guard-zone h<=l0/2; damage-outside-refined retains advance halving. Preserves hold gate ±5%, healing zero, severity 5% peak, snap policy and physics/UEL.
- Offline tests: `test_autonomous_driver_guard_enlarge.py`, `test_autonomous_driver_coverage_guard_and_peak_stop.py`, `test_autonomous_driver_v1.py`, `test_autonomous_driver_step2_subdivision.py`, `test_autonomous_driver_rf_tail_extension.py` all PASS.
- Previews: separate c16 donor mesh-only and inferno d=0–1 damage-only images.
- **No Case 1 continuation submitted or staged**; author visual approval is the next gate.
"""
    (OUT / "C1_GUARD_CORRECTION_PREP_20261226.md").write_text(md, encoding="utf-8")
    print(json.dumps({"config": str(cfg_p), "sha": prep["config_sha256"], "diff": diff,
                      "tests": test_summary, "previews": list(prep["previews"]), "snap": snap_info}, indent=2))


if __name__ == "__main__":
    main()
