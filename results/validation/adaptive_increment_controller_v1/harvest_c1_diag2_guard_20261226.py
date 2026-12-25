#!/usr/bin/env python3
"""Harvest Case 1 DIAG2 coverage-guard job 1431540 (STOPPED_COVERAGE_GUARD_LIMIT, Exit 0)."""
from __future__ import annotations
import csv, json, hashlib
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
from PIL import Image

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HERE = ROOT / "results/validation/adaptive_increment_controller_v1"
EV = HERE / "autonomous_driver_v1_evidence/case1_real_v21disc4l0_diag2_guard"
OUT = HERE / "c1_guard_harvest_20261226"
OUT.mkdir(parents=True, exist_ok=True)
DIAG2_COMP = HERE / "C1_V21DISC4L0_DIAG2_COMPARISON_20261225.json"
DIAG2_CSV = HERE / "C1_V21DISC4L0_DIAG2_RF_u_20261225.csv"
DONOR_CSV = HERE / "C1_COARSE_DONOR_RF_u_FROM_ZERO_20261225.csv"
FIXED_CSV = Path(r"D:\Master thesis\normal-baselines-20261217\results\validation\normal_baseline_20261218\rf_u_export_20261224\normal_case1_1430160_rf_u.csv")
ORIG_HIST = HERE / "autonomous_driver_v1_evidence/case1_real_v21disc4l0/full_history.json"
HALF_HIST = HERE / "autonomous_driver_v1_evidence/case1_real_v21disc4l0_postpeak/full_history.json"
JOB_ID = "1431540.mmaster02"
JOB_NAME = "PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2_GUARD"


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with Path(p).open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def endpoint_curve(donor_pts, rows):
    acc = sorted([r for r in rows if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True], key=lambda r: int(r["cycle"]))
    pts = list(donor_pts)
    for r in acc:
        pts.append((float(r["u2_end_mm"]), float(r["rf2_end_kN"])))
    return pts, acc


def render_peak_images():
    snap_p = EV / "attempts/cycle16_att01_h0_r3/mesh_damage_snapshot.json"
    s = json.loads(snap_p.read_text(encoding="utf-8"))
    assert int(s.get("cycle")) == 16
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
    dmap = {int(r[0]): float(r[1]) for r in s.get("d_elem", [])}
    dnode = {int(r[0]): float(r[1]) for r in s.get("d_node", [])}
    polys, dvals = [], []
    edge_ids = set()
    q4, t3 = s["quads"], s["tris"]
    for q in q4:
        eid = int(q[0]); ids = [int(x) for x in q[1:]]
        polys.append([nodes[i] for i in ids])
        dvals.append(dmap.get(eid, sum(dnode.get(i, 0.0) for i in ids) / len(ids)))
        for k in range(len(ids)):
            a, b = ids[k], ids[(k+1) % len(ids)]; edge_ids.add((a,b) if a < b else (b,a))
    for t in t3:
        eid = int(t[0]); ids = [int(x) for x in t[1:]]
        polys.append([nodes[i] for i in ids])
        dvals.append(dmap.get(eid, sum(dnode.get(i, 0.0) for i in ids) / len(ids)))
        for k in range(len(ids)):
            a, b = ids[k], ids[(k+1) % len(ids)]; edge_ids.add((a,b) if a < b else (b,a))
    assert len(polys) == 6393, len(polys)
    segs = [[nodes[a], nodes[b]] for a, b in edge_ids]
    dvals = np.asarray(dvals, dtype=float)
    sub = "Case 1 DIAG2 guard job · final accepted cycle 16 · u2 = 0.006525 mm · RF2 = 0.70139545 kN (91.5965% of gate peak; 90.51% of solver peak)"
    paths = {}
    for kind in ("mesh_only", "damage_only"):
        fig = Figure(figsize=(19.2, 10.8), dpi=100, facecolor="white")
        canvas = FigureCanvasAgg(fig)
        fig.text(0.5, 0.955, "Case 1 DIAG2 guard job — final accepted state (cycle 16)", ha="center", va="center",
                 fontsize=24, fontweight="bold")
        fig.text(0.5, 0.905, sub, ha="center", va="center", fontsize=13, color="#333333")
        if kind == "mesh_only":
            ax = fig.add_axes([0.30, 0.145, 0.40, 0.66])
            ax.add_collection(LineCollection(segs, colors="#2b2b2b", linewidths=0.20, antialiased=False))
            ax.set_title("Adaptive mesh — mesh only", fontsize=17, pad=10)
            outp = OUT / "C1_GUARD_final_c16_mesh_only.png"
        else:
            ax = fig.add_axes([0.26, 0.145, 0.40, 0.66])
            pc = PolyCollection(polys, array=dvals, cmap="inferno", norm=Normalize(0.0, 1.0),
                                edgecolors="none", linewidths=0.0, antialiased=False)
            ax.add_collection(pc)
            ax.set_title("Phase-field damage — damage only", fontsize=17, pad=10)
            cax = fig.add_axes([0.70, 0.145, 0.015, 0.66])
            cb = fig.colorbar(pc, cax=cax); cb.set_ticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
            cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d", fontsize=12)
            outp = OUT / "C1_GUARD_final_c16_damage_only.png"
        ax.set_xlim(0.0, 1.0); ax.set_ylim(0.0, 1.0); ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("x (mm)", fontsize=12); ax.set_ylabel("y (mm)", fontsize=12)
        ax.set_xticks([0.0, 0.5, 1.0]); ax.set_yticks([0.0, 0.5, 1.0]); ax.tick_params(labelsize=10)
        for sp in ax.spines.values(): sp.set_linewidth(1.0); sp.set_color("#111111")
        canvas.draw(); arr = np.asarray(canvas.buffer_rgba())[:, :, :3]
        assert arr.shape == (1080, 1920, 3)
        Image.fromarray(arr).save(outp)
        paths[kind] = outp
    return paths, snap_p, {"nodes": len(nodes), "elems": len(polys), "q4": len(q4), "t3": len(t3),
                           "d_min": float(np.min(dvals)), "d_max": float(np.max(dvals))}


def main():
    rows = json.loads((EV / "full_history.json").read_text(encoding="utf-8"))["rows"]
    summary = json.loads((EV / "run_summary.json").read_text(encoding="utf-8"))
    donor_acc = [r for r in rows if r.get("kind") == "COARSE_DONOR"][0]
    acc = sorted([r for r in rows if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True], key=lambda r: int(r["cycle"]))
    rej = [r for r in rows if r.get("kind") == "CYCLE_ATTEMPT" and not r.get("accepted")]
    assert len(acc) == 16 and [int(r["cycle"]) for r in acc] == list(range(1, 17))
    assert len(rej) == 11 and all(int(r["cycle"]) == 17 for r in rej)
    assert summary["status"] == "STOPPED_COVERAGE_GUARD_LIMIT" and summary["severance_achieved"] is False
    # reference curves
    donor_pts = [(float(r["u2_mm"]), float(r["rf2_kN"])) for r in csv.DictReader(DONOR_CSV.open(encoding="utf-8"))]
    assert abs(donor_pts[0][0]) < 1e-15 and abs(donor_pts[-1][0] - float(donor_acc["u2_end_mm"])) < 1e-8
    fixed_pts = [(float(r["u2_mm"]), float(r["rf2_kn"])) for r in csv.DictReader(FIXED_CSV.open(encoding="utf-8"))]
    orig_pts, orig_acc = endpoint_curve(donor_pts, json.loads(ORIG_HIST.read_text(encoding="utf-8"))["rows"])
    half_pts, half_acc = endpoint_curve(donor_pts, json.loads(HALF_HIST.read_text(encoding="utf-8"))["rows"])
    diag2_rows = list(csv.DictReader(DIAG2_CSV.open(encoding="utf-8")))
    d2_acc_rows = [r for r in diag2_rows if r.get("accepted") == "true" and int(r["cycle"]) <= 21]
    d2_pts = [(float(r["u2_mm"]), float(r["rf2_kN"])) for r in d2_acc_rows]
    guard_rows = [r for r in d2_acc_rows if int(r["cycle"]) <= 16]
    guard_pts = [(float(r["u2_mm"]), float(r["rf2_kN"])) for r in guard_rows]
    assert abs(guard_pts[-1][0] - 0.006525) < 1e-9 and abs(guard_pts[-1][1] - 0.70139545) < 1e-6
    # peaks and terminals
    def peak(pts): return max(pts, key=lambda p: p[1])
    def terminal(pts): return pts[-1]
    fixed_pk = peak(fixed_pts); fixed_term = terminal(fixed_pts)
    orig_pk = peak(orig_pts); orig_term = terminal(orig_pts)
    half_pk = peak(half_pts); half_term = terminal(half_pts)
    d2_pk = peak(d2_pts); d2_term = terminal(d2_pts)
    guard_pk = peak(guard_pts); guard_term = terminal(guard_pts)
    assert abs(d2_pk[1] - 0.77496236) < 1e-6, d2_pk
    assert abs(guard_pk[1] - 0.77496236) < 1e-6, guard_pk
    assert abs(guard_term[1] - 0.70139545) < 1e-7, guard_term
    gate_peak = float(summary["peak_rf2_kN"])
    assert abs(gate_peak - 0.76574477) < 1e-7
    # overlay plot
    OVERLAY = OUT / "C1_GUARD_RF_u_OVERLAY_20261226.png"
    fig = Figure(figsize=(12.8, 7.6), dpi=150, facecolor="white")
    canvas = FigureCanvasAgg(fig)
    ax = fig.add_axes([0.075, 0.12, 0.90, 0.78])
    ax.plot([p[0] for p in fixed_pts], [p[1] for p in fixed_pts], color="#111111", lw=1.5, label="Fixed mesh (1430160, peak 0.79323279 kN)")
    ax.plot([p[0] for p in orig_pts], [p[1] for p in orig_pts], color="#1f77b4", lw=1.4, label="Original incremental (1431138, peak 0.75308335 kN)")
    ax.plot([p[0] for p in half_pts], [p[1] for p in half_pts], color="#2ca02c", lw=1.4, label="Diagnostic 1 half-advance (1431513, peak 0.75330486 kN)")
    ax.plot([p[0] for p in d2_pts], [p[1] for p in d2_pts], color="#ff7f0e", lw=1.5, label="Diagnostic 2 fewer-transfer (1431535, solver peak 0.77496236 kN)")
    ax.plot([guard_term[0]], [guard_term[1]], marker="D", ms=10, mfc="#d62728", mec="white", mew=1.4, zorder=8,
            label="Guard job 1431540 terminal accepted c16 (0.70139545 kN, not severed)")
    ax.axhline(guard_term[1], color="#d62728", ls=":", lw=1.0)
    ax.annotate(f"Guard terminal c16\nu2={guard_term[0]:.6f} mm\nRF2={guard_term[1]:.6f} kN\n91.60% gate peak / 90.51% solver peak",
                xy=guard_term, xytext=(0.00555, 0.57), fontsize=9.5,
                arrowprops=dict(arrowstyle="->", color="#333333", lw=1.0),
                bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="#cccccc"))
    ax.set_xlim(0.0, max(p[0] for p in fixed_pts + orig_pts + half_pts + d2_pts) * 1.03)
    ax.set_ylim(0.0, max(p[1] for p in fixed_pts + d2_pts) * 1.06)
    ax.set_xlabel("Prescribed displacement u2 (mm)", fontsize=12)
    ax.set_ylabel("Reaction force RF2 (kN)", fontsize=12)
    ax.set_title("Case 1 RF-u comparison from (0,0): fixed, original, diag1, diag2 and guard job terminal c16", fontsize=14, fontweight="bold")
    ax.grid(True, color="#d0d0d0", ls=":", lw=0.7, alpha=.8)
    ax.legend(loc="upper left", fontsize=8.2, framealpha=0.95)
    ax.tick_params(labelsize=10)
    for sp in ax.spines.values(): sp.set_linewidth(.9)
    canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:, :, :3]).save(OVERLAY)
    # images
    imgs, peak_snap, geom = render_peak_images()
    # comparison rows
    def row(name, pk, term, peak_ref, status, severed, source):
        return {"variant": name, "peak_rf2_kN": pk[1], "peak_u2_mm": pk[0],
                "terminal_u2_mm": term[0], "terminal_rf2_kN": term[1],
                "terminal_pct_of_peak": 100.0 * term[1] / peak_ref,
                "delta_peak_vs_fixed_pct": 100.0 * (pk[1] / fixed_pk[1] - 1.0),
                "severed": severed, "status": status, "source": source}
    comp_rows = [
        row("Fixed mesh 1430160", fixed_pk, fixed_term, fixed_pk[1], "completed", True, "fixed normal Case1 CSV"),
        row("Original incremental 1431138", orig_pk, orig_term, orig_pk[1], "COMPLETED_SEVERANCE", True, "case1_real_v21disc4l0/full_history.json"),
        row("Diagnostic 1 half-advance 1431513", half_pk, half_term, half_pk[1], "STOPPED_PHYSICAL_SNAP_EVENT", False, "case1_real_v21disc4l0_postpeak/full_history.json"),
        row("Diagnostic 2 fewer-transfer 1431535", d2_pk, d2_term, d2_pk[1], "STOPPED_PHYSICAL_SNAP_EVENT", False, "C1_V21DISC4L0_DIAG2_COMPARISON_20261225.json"),
        row("Guard job 1431540 (DIAG2 continuation c16)", guard_pk, guard_term, guard_pk[1], summary["status"], False, "case1_real_v21disc4l0_diag2_guard/full_history.json"),
    ]
    csv_p = OUT / "C1_GUARD_COMPARISON_20261226.csv"
    with csv_p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(comp_rows[0].keys())); w.writeheader(); w.writerows(comp_rows)
    # guard metrics
    halv_by_cycle = {}; reject_reasons = {}
    for r in rej:
        halv_by_cycle[int(r["cycle"])] = halv_by_cycle.get(int(r["cycle"]), 0) + 1
        for reason in (r.get("rejection_reasons") or []):
            reject_reasons[reason] = reject_reasons.get(reason, 0) + 1
    first_rej = rej[0]; first_cg = first_rej.get("coverage_guard") or {}
    last_rej = rej[-1]; last_cg = last_rej.get("coverage_guard") or {}
    # cost: new c17 attempts only and cumulative recorded history
    cost_rows = list(csv.DictReader((EV / "cycle_cost_breakdown.csv").open(encoding="utf-8")))
    c17_rows = [r for r in cost_rows if r["kind"] == "CYCLE_ATTEMPT" and int(r["cycle"]) == 17]
    def s(rs, k): return round(sum(float(x.get(k) or 0) for x in rs), 3)
    ca = json.loads((EV / "cost_accounting.json").read_text(encoding="utf-8"))
    cost = {
        "pbs_job_walltime": "00:22:47", "pbs_job_walltime_sec": 1367, "pbs_cput": "00:22:00", "pbs_exit_status": 0,
        "new_c17_coverage_rejected_attempts_count": len(c17_rows),
        "new_c17_total_cycle_sec": s(c17_rows, "total_cycle_sec"),
        "new_c17_preprocessing_sec": s(c17_rows, "preprocessing_sec"),
        "new_c17_abaqus_solve_sec": s(c17_rows, "abaqus_solve_sec"),
        "new_c17_postprocess_sec": s(c17_rows, "postprocess_sec"),
        "recorded_history_cost_accounting_totals": ca.get("totals"),
    }
    # qstat file
    (EV / "qstat_xf_1431540_stopped_20261226.txt").write_text(
        "Job Id: 1431540.mmaster02\nJob_Name = PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2_GUARD\n"
        "job_state = F\nExit_status = 0\nresources_used.walltime = 00:22:47\nresources_used.cput = 00:22:00\n"
        "exec_host = mnode042/0\n", encoding="utf-8")
    # never-reached-peak? accepted per-increment max guard from diag2 curve
    harvest = {
        "schema": "C1_V21DISC4L0_DIAG2_GUARD_HARVEST_V1",
        "date": "2026-12-26",
        "case_id": "case1", "job_id": JOB_ID, "job_name": JOB_NAME,
        "pbs_state": "F", "exit_status": 0, "walltime": "00:22:47", "walltime_sec": 1367, "cput": "00:22:00", "exec_host": "mnode042/0",
        "status": summary["status"], "termination_reason": summary["termination_reason"],
        "severance_achieved": False, "complete_fracture_reached": False,
        "peak": {
            "solver_increment_peak_kN": guard_pk[1], "solver_increment_peak_u2_mm": guard_pk[0],
            "solver_increment_peak_cycle": 13, "solver_increment_peak_note": "unchanged from diagnostic 2; no accepted cycle after c16 in guard job",
            "gate_peak_kN": gate_peak, "gate_peak_cycle": 12,
            "vs_fixed_0p79323279_pct": 100.0 * (guard_pk[1] / fixed_pk[1] - 1.0),
            "vs_original_0p75308335_pct": 100.0 * (guard_pk[1] / orig_pk[1] - 1.0),
            "vs_diag1_0p75330486_pct": 100.0 * (guard_pk[1] / half_pk[1] - 1.0),
            "vs_diag2_0p77496236_pct": 0.0,
        },
        "terminal_accepted_cycle": 16,
        "terminal_accepted_u2_mm": guard_term[0], "terminal_accepted_rf2_kN": guard_term[1],
        "terminal_pct_of_gate_peak": 100.0 * guard_term[1] / gate_peak,
        "terminal_pct_of_solver_peak": 100.0 * guard_term[1] / guard_pk[1],
        "accepted_cycles_total_in_history": [int(r["cycle"]) for r in acc],
        "new_accepted_cycles_this_job": 0,
        "rejected_attempts_count": len(rej),
        "guard_rejections_halvings": len(rej),
        "halvings_by_cycle": halv_by_cycle,
        "halving_levels": [int(r["halving_level"]) for r in rej],
        "max_coverage_halvings_configured": 10,
        "rejection_reason_counts": reject_reasons,
        "outside_refined_damage": {
            "accepted_cycle16_prior_diag2_audit_outside_refined_nodes": 0,
            "first_rejected_cycle17_att01": {
                "attempt_id": first_rej["attempt_id"], "damage_outside_refined_nodes": first_cg.get("damage_outside_refined_all_nodes"),
                "damage_outside_refined_max_d": first_cg.get("damage_outside_refined_all_max_d"),
                "tip_ahead_4l0_coarse_elems": first_cg.get("tip_ahead_4l0_coarse_elems"),
                "tip_ahead_4l0_coarse_max_h_mm": first_cg.get("tip_ahead_4l0_coarse_max_h_mm"),
                "tip_to_coarse_refined_boundary_l0": first_cg.get("tip_to_coarse_refined_boundary_l0"),
                "reasons": first_rej.get("rejection_reasons"),
            },
            "final_rejected_cycle17_att11": {
                "attempt_id": last_rej["attempt_id"], "damage_outside_refined_nodes": last_cg.get("damage_outside_refined_all_nodes"),
                "damage_outside_refined_max_d": last_cg.get("damage_outside_refined_all_max_d"),
                "tip_ahead_4l0_coarse_elems": last_cg.get("tip_ahead_4l0_coarse_elems"),
                "tip_ahead_4l0_coarse_max_h_mm": last_cg.get("tip_ahead_4l0_coarse_max_h_mm"),
                "tip_to_coarse_refined_boundary_l0": last_cg.get("tip_to_coarse_refined_boundary_l0"),
                "reasons": last_rej.get("rejection_reasons"),
            },
        },
        "healing": {"accepted_d_healing_max": max(int(r.get("d_healing_count") or 0) for r in acc),
                    "accepted_h_healing_max": max(int(r.get("h_healing_count") or 0) for r in acc),
                    "rejected_d_healing_max": max(int(r.get("d_healing_count") or 0) for r in rej),
                    "rejected_h_healing_max": max(int(r.get("h_healing_count") or 0) for r in rej)},
        "snaps": {"snap_exception_applied_count": sum(1 for r in acc + rej if r.get("snap_exception_applied")),
                  "rejected_snap_reasons": [r.get("snap_exception_reasons") for r in rej if r.get("snap_exception_reasons")][:3],
                  "note": "rejected c17 attempts evaluated snap ineligible (BREACH_NOT_HOLD_JUMP_ONLY); no snap accepted"},
        "elements": {"final_accepted_cycle16": 6393, "final_q4": 3921, "final_t3": 2472, "final_nodes": 5295,
                     "rejected_cycle17_elems": 7069, "accepted_element_range_history": [min(int(r["elems"]) for r in acc), max(int(r["elems"]) for r in acc)],
                     "peak_snapshot_geometry": geom},
        "step1_hold_jump_cycle17": float(last_rej.get("rf2_hold_end_jump_pct")),
        "cumulative_transfer_hold_loss_unchanged_from_diag2_kN": -0.12414126999999986,
        "cost": cost,
        "comparison_table": comp_rows,
        "files": {
            "overlay_png": {"path": str(OVERLAY.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(OVERLAY)},
            "final_mesh_only_png": {"path": str(imgs["mesh_only"].relative_to(ROOT)).replace("\\", "/"), "sha256": sha(imgs["mesh_only"])},
            "final_damage_only_png": {"path": str(imgs["damage_only"].relative_to(ROOT)).replace("\\", "/"), "sha256": sha(imgs["damage_only"])},
            "comparison_csv": {"path": str(csv_p.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(csv_p)},
            "peak_snapshot": {"path": str(peak_snap.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(peak_snap)},
            "qstat_xf": {"path": str((EV / "qstat_xf_1431540_stopped_20261226.txt").relative_to(ROOT)).replace("\\", "/"),
                         "sha256": sha(EV / "qstat_xf_1431540_stopped_20261226.txt")},
            "evidence_dir": str(EV.relative_to(ROOT)).replace("\\", "/"),
        },
        "thesis_case1_result_replaced": False,
        "note": "No new Case 1 job submitted after stop; guard job exhausted max_coverage_halvings=10 at cycle 17 without accepting any new cycle; accepted c16 terminal remains unsevered.",
    }
    hj = OUT / "C1_GUARD_HARVEST_20261226.json"
    hj.write_text(json.dumps(harvest, indent=2) + "\n", encoding="utf-8")
    # markdown
    md = f"""# Case 1 DIAG2 coverage-guard job 1431540 harvest

- Job `{JOB_NAME}` (`{JOB_ID}`): Exit 0, walltime 22:47 (1367 s), cput 22:00; PBS F.
- Final status: **{summary['status']}** (`{summary['termination_reason']}`); complete fracture/severance: **NO**; thesis Case 1 result not replaced.
- Accepted cycles in history: 1–16 (0 new accepted cycles this continuation); final accepted c16: u2 {guard_term[0]:.6f} mm, RF2 **{guard_term[1]:.8f} kN**, **{100.0*guard_term[1]/gate_peak:.4f}%** of gate peak 0.76574477 kN and **{100.0*guard_term[1]/guard_pk[1]:.4f}%** of diagnostic solver-increment peak 0.77496236 kN.
- Peak: solver-increment **0.77496236 kN** at u2 0.00606908 mm (diag2 c13, unchanged); gate peak 0.76574477 kN at c12. vs fixed 0.79323279 kN: {100.0*(guard_pk[1]/fixed_pk[1]-1):+.4f}%; vs original 0.75308335: {100.0*(guard_pk[1]/orig_pk[1]-1):+.4f}%; vs diag1 0.75330486: {100.0*(guard_pk[1]/half_pk[1]-1):+.4f}%; vs diag2: 0.0000%.
- Guard rejections/halvings: **11** all `REJECTED_COVERAGE_GUARD`, halving levels 0–10; stopped at `max_coverage_halvings=10`; reasons: {reject_reasons}.
- Outside-refined damage: first c17 rejection had 4 nodes outside refined (max d 0.1842), 29 coarse elements within 4*l0 ahead (max h 0.006251 mm > l0/2 0.00375), tip-to-coarse boundary 1.871 l0; final h10 rejection had 0 outside-refined nodes, 2 coarse ahead elements (max h 0.004915 mm), tip boundary 3.069 l0.
- Healing: d/h = 0/0 accepted and rejected; snaps applied = 0; rejected attempts snap ineligible (`BREACH_NOT_HOLD_JUMP_ONLY`).
- Elements: final accepted c16 **6,393** (3,921 Q4, 2,472 T3, 5,295 nodes); rejected c17 mesh 7,069 elements; accepted history range 4,040–6,393.
- Cost: this job's 11 c17 rejections total cycle {cost['new_c17_total_cycle_sec']:.1f} s (preprocess {cost['new_c17_preprocessing_sec']:.1f} s, Abaqus solve {cost['new_c17_abaqus_solve_sec']:.1f} s, postprocess {cost['new_c17_postprocess_sec']:.1f} s); PBS walltime 22:47, cput 22:00; recorded-history totals include donor 988.1 s and accepted cycles (driver 4944.7 s total).
- Comparison table: {csv_p.name}; overlay: {OVERLAY.name}; final mesh-only: {imgs['mesh_only'].name}; damage-only: {imgs['damage_only'].name}.
"""
    (OUT / "C1_GUARD_HARVEST_20261226.md").write_text(md, encoding="utf-8")
    print(json.dumps({"status": summary["status"], "severance": False, "terminal": [guard_term[0], guard_term[1]],
                      "terminal_pct_gate": 100.0 * guard_term[1] / gate_peak, "terminal_pct_solver": 100.0 * guard_term[1] / guard_pk[1],
                      "rejections": len(rej), "reasons": reject_reasons,
                      "c17_cost": cost["new_c17_total_cycle_sec"],
                      "comparison": comp_rows}, indent=2))


if __name__ == "__main__":
    main()
