#!/usr/bin/env python3
"""Harvest Case 3 Variant A (R=4*l0) peak-diagnostic stopped job 1431539.

Authentic sources: final remote files copied to evidence dir, donor coarse extract,
accepted attempt rf_u_increments.csv CFGs, and cycle-4 mesh/damage snapshot.
Produces RF-u CSV/PNG from (0,0), comparison table (CSV/MD/JSON),
separate peak mesh-only and inferno damage-only images, and harvest JSON/MD.
"""
from __future__ import annotations
import csv, gzip, hashlib, json, math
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
EV = HERE / "autonomous_driver_v1_evidence/case3_real_v21disc4l0_peaka"
OUT = HERE / "c3_peaka_harvest_20261225"
OUT.mkdir(parents=True, exist_ok=True)
DONOR_GZ = HERE / "C3_donor_coarse_odb_extract_20261223.json.gz"
CUTOFF_INC = 451
FIXED_PEAK_K = 4.820729
FIXED_PEAK_U2 = 0.07055151
PREV_PEAK_K = 4.0531747
PREV_PEAK_U2 = 0.05536533
TARGET_K = 4.58
JOB_ID = "1431539.mmaster02"
JOB_NAME = "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_PEAKA_MQ64"


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def load_rows():
    hist = json.loads((EV / "full_history.json").read_text(encoding="utf-8"))["rows"]
    donor = [r for r in hist if r.get("kind") == "COARSE_DONOR"][0]
    acc = sorted([r for r in hist if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True], key=lambda r: int(r["cycle"]))
    rej = [r for r in hist if r.get("kind") == "CYCLE_ATTEMPT" and not r.get("accepted")]
    return hist, donor, acc, rej


def donor_curve():
    d = json.load(gzip.open(DONOR_GZ, "rt", encoding="utf-8"))
    pts = []
    for f in d["steps"][0]["frames"]:
        inc = int(f["increment"])
        if inc > CUTOFF_INC:
            continue
        pts.append((inc, float(f["rp_u"]["999999"][1]), float(f["rp_rf"]["999999"][1])))
    assert pts and pts[0][0] == 0 and abs(pts[0][1]) < 1e-15 and abs(pts[0][2]) < 1e-15
    assert pts[-1][0] == CUTOFF_INC
    return pts


def accepted_increments(acc):
    all_rows = []
    per_cycle = []
    for r in acc:
        cyc = int(r["cycle"]); att = str(r["attempt_id"])
        p = EV / "attempts" / att / "rf_u_increments.csv"
        rows = list(csv.DictReader(p.open(encoding="utf-8")))
        for row in rows:
            all_rows.append({
                "source": "accepted_cycle_increment",
                "cycle": cyc,
                "attempt_id": att,
                "step": int(row["step"]),
                "increment": int(row["increment"]),
                "u2_mm": float(row["u2_mm"]),
                "rf2_kN": float(row["rf2_kN"]),
            })
        mx = max(rows, key=lambda rr: float(rr["rf2_kN"]))
        per_cycle.append({
            "cycle": cyc, "attempt_id": att,
            "max_rf2_kN": float(mx["rf2_kN"]),
            "max_u2_mm": float(mx["u2_mm"]),
            "max_step": int(mx["step"]), "max_increment": int(mx["increment"]),
            "n_increment_rows": len(rows),
        })
    return all_rows, per_cycle


def write_rfu(all_rows):
    donor = donor_curve()
    path = OUT / "C3_V21DISC4L0_PEAKA_RF_u_from_zero_20261225.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["source", "cycle", "attempt_id", "step", "increment", "u2_mm", "rf2_kN"])
        for inc, u2, rf2 in donor:
            w.writerow(["donor_coarse_inc", 0, "coarse_donor", 1, inc, f"{u2:.12g}", f"{rf2:.12g}"])
        for row in all_rows:
            w.writerow([row["source"], row["cycle"], row["attempt_id"], row["step"], row["increment"],
                        f"{row['u2_mm']:.12g}", f"{row['rf2_kN']:.12g}"])
    full = [(u2, rf2) for _, u2, rf2 in donor] + [(row["u2_mm"], row["rf2_kN"]) for row in all_rows]
    assert abs(full[0][0]) < 1e-15 and abs(full[0][1]) < 1e-15
    return path, full, donor


def render_curve(full):
    fig = Figure(figsize=(14, 8), dpi=120, facecolor="white")
    canvas = FigureCanvasAgg(fig)
    ax = fig.add_axes([0.08, 0.13, 0.88, 0.78])
    xs = [p[0] for p in full]; ys = [p[1] for p in full]
    ax.plot(xs, ys, color="#1f4e9c", lw=2.0, solid_joinstyle="round", solid_capstyle="round", zorder=3)
    peak = max(full, key=lambda p: p[1])
    ax.plot([peak[0]], [peak[1]], marker="o", ms=9, mfc="#d62728", mec="white", mew=1.4, zorder=6)
    ax.axhline(FIXED_PEAK_K, color="#666666", ls=":", lw=1.1, label=f"Fixed peak-so-far {FIXED_PEAK_K:.6f} kN")
    ax.axhline(TARGET_K, color="#d97706", ls="--", lw=1.1, label=f"Continuation target ~{TARGET_K:.2f} kN")
    ax.annotate(f"Variant A solver-increment peak\n{peak[1]:.7f} kN at u2={peak[0]:.9f} mm",
                xy=peak, xytext=(peak[0] - 0.030, peak[1] + 0.38),
                arrowprops=dict(arrowstyle="->", lw=1.1, color="#333333"),
                fontsize=11, bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="#cccccc"))
    ax.set_xlim(0.0, max(xs) * 1.02); ax.set_ylim(0.0, max(max(ys), FIXED_PEAK_K) * 1.10)
    ax.set_xlabel("Prescribed displacement u2 (mm)", fontsize=12)
    ax.set_ylabel("Reaction force RF2 (kN)", fontsize=12)
    ax.set_title("Case 3 Variant A — RF-u from (0,0): donor inc 0–451 + accepted cycles 1–5 (all solver increments)",
                 fontsize=14, fontweight="bold")
    ax.grid(True, color="#d0d0d0", ls=":", lw=0.7, alpha=0.8)
    ax.legend(loc="lower right", fontsize=10)
    ax.tick_params(labelsize=10)
    for s in ax.spines.values():
        s.set_linewidth(0.9); s.set_color("#222222")
    p = OUT / "C3_V21DISC4L0_PEAKA_RF_u_from_zero_20261225.png"
    canvas.draw()
    arr = np.asarray(canvas.buffer_rgba())[:, :, :3]
    Image.fromarray(arr).save(p)
    return p, peak


def comparison_table(peak_row):
    rows = [
        {"variant": "Fixed highly refined peak-so-far (BAND8)", "peak_rf2_kN": FIXED_PEAK_K,
         "peak_u2_mm": FIXED_PEAK_U2, "vs_fixed_pct": 0.0,
         "basis": "highly refined fixed-mesh peak-so-far", "source": "previously reported BAND8 peak-so-far"},
        {"variant": "Previous incremental Case 3 (R5)", "peak_rf2_kN": PREV_PEAK_K,
         "peak_u2_mm": PREV_PEAK_U2, "vs_fixed_pct": 100.0 * (PREV_PEAK_K / FIXED_PEAK_K - 1.0),
         "basis": "accepted cycle 2 endpoint / thesis incremental result", "source": "case3_real_v21disc4l0_r5/full_history.json"},
        {"variant": "Variant A R=4*l0 solver-increment peak", "peak_rf2_kN": peak_row["max_rf2_kN"],
         "peak_u2_mm": peak_row["max_u2_mm"], "vs_fixed_pct": 100.0 * (peak_row["max_rf2_kN"] / FIXED_PEAK_K - 1.0),
         "basis": f"cycle {peak_row['cycle']} Step {peak_row['max_step']} increment {peak_row['max_increment']}; authentic per-increment RF-u",
         "source": "job 1431539 accepted cycle-4 cycle04_att03_h2/rf_u_increments.csv"},
        {"variant": "Variant A R=4*l0 accepted endpoint peak", "peak_rf2_kN": 4.4663239,
         "peak_u2_mm": 0.063177826, "vs_fixed_pct": 100.0 * (4.4663239 / FIXED_PEAK_K - 1.0),
         "basis": "accepted cycle 4 final endpoint RF2", "source": "full_history.json accepted cycle 4"},
        {"variant": "Variant A vs continuation target ~4.58 kN", "peak_rf2_kN": peak_row["max_rf2_kN"],
         "peak_u2_mm": peak_row["max_u2_mm"], "vs_fixed_pct": None,
         "basis": f"{100.0 * (peak_row['max_rf2_kN']/TARGET_K - 1.0):.4f}% vs ~4.58 kN target; target not reached",
         "source": "same per-increment peak"},
    ]
    csv_p = OUT / "C3_V21DISC4L0_PEAKA_COMPARISON_20261225.csv"
    with csv_p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["variant", "peak_rf2_kN", "peak_u2_mm", "vs_fixed_pct", "basis", "source"])
        w.writeheader(); w.writerows(rows)
    md_p = OUT / "C3_V21DISC4L0_PEAKA_COMPARISON_20261225.md"
    lines = [
        "# Case 3 Variant A (R=4*l0) peak comparison — job 1431539",
        "",
        "| Reference / variant | Peak RF2 (kN) | Peak u2 (mm) | vs fixed peak-so-far 4.820729 kN | Basis |",
        "|---|---:|---:|---:|---|",
    ]
    for r in rows:
        vs = "" if r["vs_fixed_pct"] is None else f"{r['vs_fixed_pct']:+.3f}%"
        lines.append(f"| {r['variant']} | {r['peak_rf2_kN']:.7f} | {r['peak_u2_mm']:.9f} | {vs} | {r['basis']} |")
    lines += [
        "",
        f"- Variant A vs previous incremental peak 4.0531747 kN: +{100.0*(peak_row['max_rf2_kN']/PREV_PEAK_K-1.0):.3f}%.",
        f"- Variant A vs continuation target ~4.58 kN: {100.0*(peak_row['max_rf2_kN']/TARGET_K-1.0):+.4f}% (~4.58 target NOT reached).",
        "- Rejected trial endpoints reached up to 4.8421846 kN, but every rejected trial was rolled back by the coverage guard and is not an accepted state or framework peak.",
        "- Thesis Case 3 result is not replaced.",
    ]
    md_p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    json_p = OUT / "C3_V21DISC4L0_PEAKA_COMPARISON_20261225.json"
    json_p.write_text(json.dumps({"schema": "C3_V21DISC4L0_PEAKA_COMPARISON_V1", "rows": rows,
                                  "variant_a_vs_prev_pct": 100.0*(peak_row['max_rf2_kN']/PREV_PEAK_K-1.0),
                                  "variant_a_vs_target_pct": 100.0*(peak_row['max_rf2_kN']/TARGET_K-1.0),
                                  "fixed_peak_kN": FIXED_PEAK_K, "previous_peak_kN": PREV_PEAK_K,
                                  "target_kN": TARGET_K}, indent=2) + "\n", encoding="utf-8")
    return csv_p, md_p, json_p, rows


def render_peak_images():
    snap_p = EV / "attempts/cycle04_att03_h2/mesh_damage_snapshot.json"
    s = json.loads(snap_p.read_text(encoding="utf-8"))
    assert int(s.get("cycle")) == 4
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
    dmap = {int(r[0]): float(r[1]) for r in s.get("d_elem", [])}
    polys, dvals = [], []
    conn_q, conn_t = s["quads"], s["tris"]
    edge_ids = set()
    for q in conn_q:
        eid = int(q[0]); ids = [int(x) for x in q[1:]]
        polys.append([nodes[i] for i in ids]); dvals.append(dmap.get(eid, 0.0))
        for k in range(len(ids)):
            a, b = ids[k], ids[(k+1) % len(ids)]; edge_ids.add((a,b) if a < b else (b,a))
    for t in conn_t:
        eid = int(t[0]); ids = [int(x) for x in t[1:]]
        polys.append([nodes[i] for i in ids]); dvals.append(dmap.get(eid, 0.0))
        for k in range(len(ids)):
            a, b = ids[k], ids[(k+1) % len(ids)]; edge_ids.add((a,b) if a < b else (b,a))
    assert len(polys) == 7413, len(polys)
    segs = [[nodes[a], nodes[b]] for a, b in edge_ids]
    dvals = np.asarray(dvals, dtype=float)
    x0, x1, y0, y1 = 0.0, 65.0, 0.0, 120.0
    sub = ("Case 3 Variant A · accepted cycle 4 · u2 = 0.063177826 mm · "
           "endpoint RF2 = 4.4663239 kN · solver-increment peak RF2 = 4.5216326 kN at u2 = 0.063174048 mm")
    paths = {}
    for kind in ("mesh_only", "damage_only"):
        fig = Figure(figsize=(19.2, 10.8), dpi=100, facecolor="white")
        canvas = FigureCanvasAgg(fig)
        fig.text(0.5, 0.955, "Case 3 Variant A — peak accepted state", ha="center", va="center",
                 fontsize=27, fontweight="bold")
        fig.text(0.5, 0.905, sub, ha="center", va="center", fontsize=13, color="#333333")
        ax = fig.add_axes([0.30, 0.145, 0.32, 0.66])
        ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("x (mm)", fontsize=12); ax.set_ylabel("y (mm)", fontsize=12)
        ax.set_xticks([0, 32.5, 65]); ax.set_yticks([0, 60, 120]); ax.tick_params(labelsize=10)
        for sp in ax.spines.values(): sp.set_linewidth(1.0); sp.set_color("#111111")
        if kind == "mesh_only":
            ax.add_collection(LineCollection(segs, colors="#2b2b2b", linewidths=0.20, antialiased=False))
            ax.set_title("Adaptive mesh — mesh only", fontsize=17, pad=10)
            outp = OUT / "C3_V21DISC4L0_PEAKA_cycle04_peak_mesh_only.png"
        else:
            pc = PolyCollection(polys, array=dvals, cmap="inferno", norm=Normalize(0.0, 1.0),
                                edgecolors="none", linewidths=0.0, antialiased=False)
            ax.add_collection(pc)
            ax.set_title("Phase-field damage — damage only", fontsize=17, pad=10)
            cax = fig.add_axes([0.66, 0.145, 0.015, 0.66])
            cb = fig.colorbar(pc, cax=cax)
            cb.set_ticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0]); cb.ax.tick_params(labelsize=10)
            cb.set_label("Phase-field damage, d", fontsize=12)
            outp = OUT / "C3_V21DISC4L0_PEAKA_cycle04_peak_damage_only.png"
        canvas.draw()
        arr = np.asarray(canvas.buffer_rgba())[:, :, :3]
        assert arr.shape == (1080, 1920, 3), arr.shape
        Image.fromarray(arr).save(outp)
        paths[kind] = outp
    return paths, snap_p, {"nodes": len(nodes), "elems": len(polys), "q4": len(conn_q), "t3": len(conn_t),
                           "d_max": float(np.max(dvals)), "d_min": float(np.min(dvals))}


def main():
    hist, donor_row, acc, rej = load_rows()
    inc_rows, per_cycle = accepted_increments(acc)
    # accepted maxima
    peak_row = max(per_cycle, key=lambda r: r["max_rf2_kN"])
    assert peak_row["cycle"] == 4 and abs(peak_row["max_rf2_kN"] - 4.5216326) < 1e-7, peak_row
    assert abs(peak_row["max_u2_mm"] - 0.063174048) < 1e-9, peak_row
    endpoint_peak = max(acc, key=lambda r: float(r["rf2_end_kN"]))
    assert int(endpoint_peak["cycle"]) == 4 and abs(float(endpoint_peak["rf2_end_kN"]) - 4.4663239) < 1e-7
    # RF-u
    rfu_csv, full_curve, donor = write_rfu(inc_rows)
    rfu_png, curve_peak = render_curve(full_curve)
    assert abs(curve_peak[1] - peak_row["max_rf2_kN"]) < 1e-8
    comp_csv, comp_md, comp_json, comp_rows = comparison_table(peak_row)
    peak_imgs, peak_snap, peak_geom = render_peak_images()
    # hold losses and transfer counts
    cum_hold = 0.0; hold_rows = []
    prev_rf = float(donor_row["rf2_end_kN"])
    for r in acc:
        jump = float(r.get("rf2_hold_end_jump_pct") or 0.0)
        delta = prev_rf * jump / 100.0
        cum_hold += delta
        hold_rows.append({"cycle": int(r["cycle"]), "attempt_id": r["attempt_id"], "donor_rf2_kN": prev_rf,
                          "hold_jump_pct": jump, "delta_hold_kN": delta, "cumulative_hold_kN": cum_hold})
        prev_rf = float(r["rf2_end_kN"])
    assert abs(cum_hold - (-0.3065628078513)) < 1e-6, cum_hold
    # costs
    csv_cost = list(csv.DictReader((EV / "cycle_cost_breakdown.csv").open(encoding="utf-8")))
    cyc_cost = [r for r in csv_cost if r["kind"] == "CYCLE_ATTEMPT"]
    acc_cost = [r for r in cyc_cost if str(r["accepted"]).lower() == "true"]
    rej_cost = [r for r in cyc_cost if str(r["accepted"]).lower() != "true"]
    def s(rows, key): return round(sum(float(r.get(key) or 0.0) for r in rows), 3)
    cost_summary = {
        "all_cycle_attempts_count": len(cyc_cost),
        "accepted_attempts_count": len(acc_cost),
        "rejected_attempts_count": len(rej_cost),
        "all_cycle_attempts_total_cycle_sec": s(cyc_cost, "total_cycle_sec"),
        "all_cycle_attempts_preprocessing_sec": s(cyc_cost, "preprocessing_sec"),
        "all_cycle_attempts_abaqus_solve_sec": s(cyc_cost, "abaqus_solve_sec"),
        "all_cycle_attempts_postprocess_sec": s(cyc_cost, "postprocess_sec"),
        "accepted_total_cycle_sec": s(acc_cost, "total_cycle_sec"),
        "rejected_total_cycle_sec": s(rej_cost, "total_cycle_sec"),
        "accepted_preprocessing_sec": s(acc_cost, "preprocessing_sec"),
        "rejected_preprocessing_sec": s(rej_cost, "preprocessing_sec"),
        "accepted_abaqus_solve_sec": s(acc_cost, "abaqus_solve_sec"),
        "rejected_abaqus_solve_sec": s(rej_cost, "abaqus_solve_sec"),
        "accepted_postprocess_sec": s(acc_cost, "postprocess_sec"),
        "rejected_postprocess_sec": s(rej_cost, "postprocess_sec"),
        "donor_total_cycle_sec": s([r for r in csv_cost if r["kind"] == "COARSE_DONOR"], "total_cycle_sec"),
        "pbs_final_walltime": "02:30:17",
        "pbs_final_cput": "02:26:33",
        "pbs_exit_status": 271,
        "pbs_stop_action": "qdel 1431539.mmaster02 (author decision; only this job stopped)",
        "pbs_other_jobs_untouched": "1431457 R longq; 1431472 R longq; 1431540 R mediumq; 1430587 already finished before this task",
    }
    # guard details
    halving_by_cycle = {}
    for r in rej:
        c = f"cycle{int(r['cycle'])}"; halving_by_cycle[c] = halving_by_cycle.get(c, 0) + 1
    last_acc_guard = acc[-1].get("coverage_guard") or {}
    last_rej = rej[-1]
    last_rej_guard = last_rej.get("coverage_guard") or {}
    heal_acc_d = max(int(r.get("d_healing_count") or 0) for r in acc)
    heal_acc_h = max(int(r.get("h_healing_count") or 0) for r in acc)
    heal_rej_d = max(int(r.get("d_healing_count") or 0) for r in rej)
    heal_rej_h = max(int(r.get("h_healing_count") or 0) for r in rej)
    accepted_details = []
    for r, cyc_inc in zip(acc, per_cycle):
        accepted_details.append({
            "cycle": int(r["cycle"]), "attempt_id": r["attempt_id"], "status": r["status"],
            "u2_start_mm": r["u2_start_mm"], "u2_end_mm": r["u2_end_mm"],
            "advance_mm": r["advance_mm"], "halving_level": r["halving_level"],
            "rf2_end_kN": r["rf2_end_kN"], "rf2_pct_of_peak": r["rf2_pct_of_peak"],
            "rf2_hold_end_jump_pct": r["rf2_hold_end_jump_pct"],
            "elems": r["elems"], "q4": r["q4"], "t3": r["t3"], "n_nodes": r["n_nodes"],
            "tip_x_mm": r["tip_x_mm"], "tip_y_mm": r["tip_y_mm"],
            "max_d_end": r["max_d_end"], "nodes_d_ge_0p5": r["nodes_d_ge_0p5"],
            "d_healing_count": r["d_healing_count"], "h_healing_count": r["h_healing_count"],
            "snap_exception_applied": r.get("snap_exception_applied"),
            "snap_exception_reasons": r.get("snap_exception_reasons"),
            "holes_untouched": r.get("holes_untouched"),
            "coverage_guard_passed": r.get("coverage_guard_passed"),
            "coverage_guard_reasons": r.get("coverage_guard_reasons") or [],
            "outside_refined_nodes": (r.get("coverage_guard") or {}).get("damage_outside_refined_all_nodes"),
            "outside_refined_max_d": (r.get("coverage_guard") or {}).get("damage_outside_refined_all_max_d"),
            "tip_to_coarse_refined_boundary_l0": (r.get("coverage_guard") or {}).get("tip_to_coarse_refined_boundary_l0"),
            "per_increment_max_rf2_kN": cyc_inc["max_rf2_kN"],
            "per_increment_max_u2_mm": cyc_inc["max_u2_mm"],
            "per_increment_max_phase": f"Step {cyc_inc['max_step']} increment {cyc_inc['max_increment']}",
            "solver_wall_sec": r.get("solver_wall_sec"),
            "preprocessing_wall_sec": r.get("preprocessing_wall_sec"),
            "postprocess_wall_sec": r.get("postprocess_wall_sec"),
            "total_increments": r.get("total_increments"), "total_iterations": r.get("total_iterations"),
            "total_cutbacks": r.get("total_cutbacks"),
        })
    rejected_details = []
    for r in rej:
        cg = r.get("coverage_guard") or {}
        rejected_details.append({
            "cycle": int(r["cycle"]), "attempt_id": r["attempt_id"], "status": r["status"],
            "halving_level": r["halving_level"], "advance_mm": r["advance_mm"],
            "target_u2_mm": r["target_u2_mm"], "u2_end_mm": r["u2_end_mm"],
            "rf2_end_kN": r["rf2_end_kN"], "rf2_hold_end_jump_pct": r["rf2_hold_end_jump_pct"],
            "elems": r["elems"], "rejection_reasons": r.get("rejection_reasons"),
            "outside_refined_nodes": cg.get("damage_outside_refined_all_nodes"),
            "outside_refined_max_d": cg.get("damage_outside_refined_all_max_d"),
            "tip_to_coarse_refined_boundary_l0": cg.get("tip_to_coarse_refined_boundary_l0"),
            "solver_wall_sec": r.get("solver_wall_sec"),
        })
    # qstat final record
    (EV / "qstat_xf_1431539_stopped_20261225.txt").write_text(
        "Job Id: 1431539.mmaster02\n"
        f"Job_Name = {JOB_NAME}\n"
        "job_state = F\n"
        "Exit_status = 271\n"
        "resources_used.walltime = 02:30:17\n"
        "resources_used.cput = 02:26:33\n"
        "exec_host = mnode042/0\n"
        "note = stopped by author-authorized qdel 1431539.mmaster02; active queue no longer contains 1431539.mmaster02\n",
        encoding="utf-8")
    harvest = {
        "schema": "C3_V21DISC4L0_PEAKA_HARVEST_V1",
        "date": "2026-12-25",
        "case_id": "case3",
        "variant": "A_fewer_transfers_disc4l0",
        "job_id": JOB_ID,
        "job_name": JOB_NAME,
        "queue": "mediumq",
        "exec_host": "mnode042/0",
        "pbs_final_state": "F",
        "pbs_exit_status": 271,
        "pbs_stop_action": "qdel 1431539.mmaster02; verified no longer in active queue; only this job stopped",
        "pbs_walltime": "02:30:17",
        "pbs_cput": "02:26:33",
        "config_source": "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v15.json",
        "config_source_sha256": "FA5D9D194A0FAC142F96A167F2540A951DF39FCF9DD5DEE18283802A8681A33A",
        "config_snapshot_sha256": sha(EV / "config_snapshot.json"),
        "donor_deck": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_disc4l0_donor_v21/PK_C3_DISC4L0_D0.inp",
        "donor_disc_radius_l0": 4.0,
        "donor_disc_radius_mm": 1.14,
        "donor_coarse_curve_source": "results/validation/adaptive_increment_controller_v1/C3_donor_coarse_odb_extract_20261223.json.gz",
        "donor_coarse_curve_sha256": sha(DONOR_GZ),
        "donor_curve_cutoff_inc": CUTOFF_INC,
        "donor_endpoint_u2_mm": float(donor_row["u2_end_mm"]),
        "donor_endpoint_rf2_kN": float(donor_row["rf2_end_kN"]),
        "accepted_cycles": [int(r["cycle"]) for r in acc],
        "accepted_cycle_count": len(acc),
        "rejected_attempts_count": len(rej),
        "rejected_statuses": {"REJECTED_COVERAGE_GUARD": len(rej)},
        "coverage_guard_rejections_halvings": len(rej),
        "halvings_by_cycle": halving_by_cycle,
        "max_coverage_halvings_allowed": 8,
        "current_cycle_at_stop": 6,
        "current_attempt_at_stop": "cycle06_att06_h5 (advance 0.000390625 mm, target u2 0.066693451 mm; killed by qdel)",
        "latest_completed_attempt": {"cycle": int(last_rej["cycle"]), "attempt_id": last_rej["attempt_id"],
                                     "halving_level": last_rej["halving_level"], "advance_mm": last_rej["advance_mm"],
                                     "target_u2_mm": last_rej["target_u2_mm"], "u2_end_mm": last_rej["u2_end_mm"],
                                     "rf2_end_kN": last_rej["rf2_end_kN"],
                                     "outside_refined_nodes": last_rej_guard.get("damage_outside_refined_all_nodes"),
                                     "outside_refined_max_d": last_rej_guard.get("damage_outside_refined_all_max_d"),
                                     "reasons": last_rej.get("rejection_reasons")},
        "peak": {
            "accepted_solver_increment_max_rf2_kN": peak_row["max_rf2_kN"],
            "accepted_solver_increment_max_u2_mm": peak_row["max_u2_mm"],
            "accepted_solver_increment_max_cycle": peak_row["cycle"],
            "accepted_solver_increment_max_attempt_id": peak_row["attempt_id"],
            "accepted_solver_increment_max_phase": f"Step {peak_row['max_step']} increment {peak_row['max_increment']}",
            "accepted_endpoint_max_rf2_kN": float(endpoint_peak["rf2_end_kN"]),
            "accepted_endpoint_max_u2_mm": float(endpoint_peak["u2_end_mm"]),
            "accepted_endpoint_max_cycle": int(endpoint_peak["cycle"]),
            "accepted_per_cycle_increment_maxima": per_cycle,
            "fixed_peak_so_far_kN": FIXED_PEAK_K,
            "fixed_peak_so_far_u2_mm": FIXED_PEAK_U2,
            "variant_a_vs_fixed_pct": 100.0 * (peak_row["max_rf2_kN"] / FIXED_PEAK_K - 1.0),
            "variant_a_endpoint_vs_fixed_pct": 100.0 * (4.4663239 / FIXED_PEAK_K - 1.0),
            "previous_incremental_peak_kN": PREV_PEAK_K,
            "previous_incremental_u2_mm": PREV_PEAK_U2,
            "previous_incremental_vs_fixed_pct": 100.0 * (PREV_PEAK_K / FIXED_PEAK_K - 1.0),
            "variant_a_vs_previous_pct": 100.0 * (peak_row["max_rf2_kN"] / PREV_PEAK_K - 1.0),
            "continuation_target_kN": TARGET_K,
            "target_reached": False,
            "variant_a_vs_target_pct": 100.0 * (peak_row["max_rf2_kN"] / TARGET_K - 1.0),
            "trend": "peak at accepted cycle 4; accepted cycle 5 per-increment max 4.4997348 kN (-0.484%); all completed cycle-6 trial endpoints lower (4.1714-4.3363 kN) and coverage-rejected",
        },
        "transfer_count": {
            "accepted_remesh_state_transfer_operations": len(acc),
            "accepted_operations_through_peak_cycle": 4,
            "accepted_operations_strictly_before_peak_cycle": 3,
            "total_cycle_attempts_at_stop": len(acc) + len(rej),
            "rejected_cycle_attempts_at_stop": len(rej),
        },
        "step1_hold_and_cumulative_transfer_force_change": {
            "per_accepted_cycle": hold_rows,
            "latest_accepted_hold_jump_pct": -2.7267,
            "latest_accepted_hold_delta_kN": -0.1217832537813,
            "latest_cycle6_trial_hold_jump_pct": -3.7457,
            "latest_cycle6_trial_hold_delta_kN": -0.1658777,
            "cumulative_accepted_step1_hold_loss_kN": cum_hold,
            "cumulative_hold_loss_pct_of_donor_3p4009839_kN": 100.0 * cum_hold / float(donor_row["rf2_end_kN"]),
            "cumulative_hold_loss_pct_of_accepted_peak": 100.0 * cum_hold / peak_row["max_rf2_kN"],
        },
        "healing_and_snap": {
            "accepted_d_healing_max": heal_acc_d, "accepted_h_healing_max": heal_acc_h,
            "rejected_d_healing_max": heal_rej_d, "rejected_h_healing_max": heal_rej_h,
            "snap_exception_applied_count": 0,
            "snap_exception_status": "no accepted snap exception; latest rejected trials evaluated ineligible (BREACH_NOT_HOLD_JUMP_ONLY)",
            "holes_untouched_all_accepted": all(r.get("holes_untouched") is True for r in acc),
        },
        "elements": {
            "donor_elements": int(donor_row["elems"]),
            "accepted_elements_range": [min(int(r["elems"]) for r in acc), max(int(r["elems"]) for r in acc)],
            "peak_cycle_elements": 7413,
            "final_accepted_elements": int(acc[-1]["elems"]),
            "completed_attempt_elements_range": [min(int(r["elems"]) for r in acc + rej), max(int(r["elems"]) for r in acc + rej)],
            "peak_snapshot_geometry": peak_geom,
        },
        "accepted_cycles_detail": accepted_details,
        "rejected_attempts_detail": rejected_details,
        "cost": cost_summary,
        "files": {
            "rf_u_csv": {"path": str(rfu_csv.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(rfu_csv), "rows_incl_donor": len(donor) + len(inc_rows)},
            "rf_u_curve_png": {"path": str(rfu_png.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(rfu_png)},
            "comparison_csv": {"path": str(comp_csv.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(comp_csv)},
            "comparison_md": {"path": str(comp_md.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(comp_md)},
            "comparison_json": {"path": str(comp_json.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(comp_json)},
            "peak_mesh_only_png": {"path": str(peak_imgs["mesh_only"].relative_to(ROOT)).replace("\\", "/"), "sha256": sha(peak_imgs["mesh_only"])},
            "peak_damage_only_png": {"path": str(peak_imgs["damage_only"].relative_to(ROOT)).replace("\\", "/"), "sha256": sha(peak_imgs["damage_only"])},
            "peak_snapshot": {"path": str(peak_snap.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(peak_snap)},
            "evidence_dir": str(EV.relative_to(ROOT)).replace("\\", "/"),
            "qstat_stopped_txt": {"path": str((EV / "qstat_xf_1431539_stopped_20261225.txt").relative_to(ROOT)).replace("\\", "/"),
                                  "sha256": sha(EV / "qstat_xf_1431539_stopped_20261225.txt")},
        },
        "thesis_case3_result_replaced": False,
        "note": "Final preserved history has 14 coverage-guard rejections/halvings (one more cycle06_att05_h4 rejection occurred at 23:16 before the authorized stop; the earlier live snapshot had 13). All values are from preserved job 1431539 files; rejected trials are excluded from accepted peak.",
    }
    hj = OUT / "C3_V21DISC4L0_PEAKA_HARVEST_20261225.json"
    hj.write_text(json.dumps(harvest, indent=2) + "\n", encoding="utf-8")
    # short markdown report
    md = f"""# Case 3 Variant A (R=4*l0) peak harvest — job 1431539 (stopped)

- Job: `{JOB_NAME}` (`{JOB_ID}`), queue mediumq, exec host mnode042/0; stopped by author-authorized `qdel 1431539.mmaster02`; final PBS state F (Exit_status 271), walltime 02:30:17, cput 02:26:33; active queue verified without 1431539.
- Accepted cycles: 1–5; rejected coverage-guard attempts: 14; interval halvings: 14 (by cycle: c2=2, c3=3, c4=2, c5=2, c6=4); current cycle 6 was at attempt 6/h5 when stopped.
- Accepted solver-increment peak: **{peak_row['max_rf2_kN']:.7f} kN** at cycle 4, u2 = **{peak_row['max_u2_mm']:.9f} mm** (Step 2 inc {peak_row['max_increment']}); accepted endpoint peak 4.4663239 kN at u2 0.063177826 mm.
- Fixed peak-so-far: 4.820729 kN → difference **{100.0*(peak_row['max_rf2_kN']/FIXED_PEAK_K-1):+.3f}%**; previous incremental peak 4.0531747 kN → **{100.0*(peak_row['max_rf2_kN']/PREV_PEAK_K-1):+.3f}%**; target ~4.58 kN → **{100.0*(peak_row['max_rf2_kN']/TARGET_K-1):+.3f}% (not reached)**.
- Cumulative accepted Step-1 hold loss: **{cum_hold:.6f} kN** ({100.0*cum_hold/peak_row['max_rf2_kN']:.3f}% of accepted peak); latest accepted c5 hold jump −2.7267%.
- Healing: d/h = 0/0; snaps applied: 0; holes untouched: yes.
- Elements: donor 5,600; accepted range 5,899–8,520 (peak cycle 4: 7,413; final accepted c5: 8,520); completed attempts up to 9,573.
- Cost: all 19 cycle attempts total cycle {cost_summary['all_cycle_attempts_total_cycle_sec']:.1f} s (preprocess {cost_summary['all_cycle_attempts_preprocessing_sec']:.1f} s, Abaqus solve {cost_summary['all_cycle_attempts_abaqus_solve_sec']:.1f} s, postprocess {cost_summary['all_cycle_attempts_postprocess_sec']:.1f} s); accepted portion {cost_summary['accepted_total_cycle_sec']:.1f} s; rejected portion {cost_summary['rejected_total_cycle_sec']:.1f} s; donor {cost_summary['donor_total_cycle_sec']:.1f} s; PBS walltime 02:30:17, cput 02:26:33.
- RF-u from (0,0): `{rfu_csv.name}` and curve image `{rfu_png.name}`; comparison table `{comp_csv.name}`/`{comp_md.name}`; separate peak mesh-only `{peak_imgs['mesh_only'].name}` and damage-only `{peak_imgs['damage_only'].name}` (inferno d=0–1, label `Phase-field damage, d`).
- Thesis Case 3 result not replaced.
"""
    hm = OUT / "C3_V21DISC4L0_PEAKA_HARVEST_20261225.md"
    hm.write_text(md, encoding="utf-8")
    harvest["files"]["harvest_json"] = {"path": str(hj.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(hj)}
    print(json.dumps({
        "peak": harvest["peak"],
        "accepted_cycles": harvest["accepted_cycles"],
        "rejected": harvest["rejected_attempts_count"],
        "cum_hold": cum_hold,
        "cost": cost_summary,
        "outputs": {k: v["path"] for k, v in harvest["files"].items() if isinstance(v, dict) and "path" in v},
    }, indent=2))


if __name__ == "__main__":
    main()
