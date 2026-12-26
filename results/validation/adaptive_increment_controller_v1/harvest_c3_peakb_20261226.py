#!/usr/bin/env python3
"""Harvest Case 3 Variant B (R=6*l0) stopped job 1431549 and compare with references.

Authentic sources: final remote files, accepted-cycle per-increment RF-u CSVs,
peak-cycle mesh/damage snapshot, fresh R6 donor ODB extract, and fixed BAND8
job 1431457 DAT snapshot (NODE FOOT U2/RF2).
"""
from __future__ import annotations
import csv, gzip, hashlib, json, re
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
EV = HERE / "autonomous_driver_v1_evidence/case3_real_v21disc6l0_peakb"
OUT = HERE / "c3_peakb_harvest_20261226"
OUT.mkdir(parents=True, exist_ok=True)
DONOR_GZ = EV / "donor/coarse_donor/odb_extract.json.gz"
FIXED_DAT = OUT / "fixed_band8_dat_snapshot/band8_v4.dat"
FIXED_STA = OUT / "fixed_band8_dat_snapshot/band8_v4.sta"
R5_CSV = HERE / "C3_V21DISC4L0_R5_RF_u_from_zero_20261224.csv"
VA_CSV = HERE / "c3_peaka_harvest_20261225/C3_V21DISC4L0_PEAKA_RF_u_from_zero_20261225.csv"
JOB_ID = "1431549.mmaster02"
JOB_NAME = "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_MQ64"
JOB_WALLTIME = "02:46:43"; JOB_WALLTIME_SEC = 10003; JOB_CPUT = "02:42:50"
FIXED_PEAK_K = 4.820729; FIXED_PEAK_U2 = 0.07055151
PREV_PEAK_K = 4.0531747; PREV_PEAK_U2 = 0.05536533
VA_PEAK_K = 4.5216326; VA_PEAK_U2 = 0.063174048
VA_END_K = 4.4663239; VA_END_U2 = 0.063177826
TARGET_K = 4.58


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with Path(p).open("rb") as fh:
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
        if inc > 451:
            continue
        u2 = float(f["rp_u"]["999999"][1]); rf2 = float(f["rp_rf"]["999999"][1])
        if inc == 0:
            assert abs(u2) < 1e-15 and abs(rf2) < 1e-15
            rf2 = 0.0
        pts.append((inc, u2, rf2))
    assert pts[0][0] == 0 and pts[-1][0] == 451, (pts[0], pts[-1])
    return pts


def accepted_increments(acc):
    all_rows, per_cycle = [], []
    for r in acc:
        cyc = int(r["cycle"]); att = str(r["attempt_id"])
        rows = list(csv.DictReader((EV / "attempts" / att / "rf_u_increments.csv").open(encoding="utf-8")))
        for row in rows:
            all_rows.append({"source": "accepted_cycle_increment", "cycle": cyc, "attempt_id": att,
                             "step": int(row["step"]), "increment": int(row["increment"]),
                             "u2_mm": float(row["u2_mm"]), "rf2_kN": float(row["rf2_kN"])})
        mx = max(rows, key=lambda rr: float(rr["rf2_kN"]))
        per_cycle.append({"cycle": cyc, "attempt_id": att, "max_rf2_kN": float(mx["rf2_kN"]),
                          "max_u2_mm": float(mx["u2_mm"]), "max_step": int(mx["step"]),
                          "max_increment": int(mx["increment"]), "n_increment_rows": len(rows)})
    return all_rows, per_cycle


def write_rfu(all_rows, donor):
    p = OUT / "C3_V21DISC6L0_PEAKB_RF_u_from_zero_20261226.csv"
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["source", "cycle", "attempt_id", "step", "increment", "u2_mm", "rf2_kN"])
        for inc, u2, rf2 in donor:
            w.writerow(["donor_coarse_inc", 0, "coarse_donor", 1, inc, f"{u2:.12g}", f"{rf2:.12g}"])
        for row in all_rows:
            w.writerow([row["source"], row["cycle"], row["attempt_id"], row["step"], row["increment"],
                        f"{row['u2_mm']:.12g}", f"{row['rf2_kN']:.12g}"])
    full = [(u2, rf2) for _, u2, rf2 in donor] + [(row["u2_mm"], row["rf2_kN"]) for row in all_rows]
    assert abs(full[0][0]) < 1e-15 and abs(full[0][1]) < 1e-15
    return p, full, donor


def parse_fixed_band8():
    lines = FIXED_DAT.read_text(encoding="utf-8", errors="replace").splitlines()
    pts = []
    for i, line in enumerate(lines):
        if "NODE FOOT-  U2" in line and "RF2" in line:
            for j in range(i + 1, min(i + 8, len(lines))):
                m = re.match(r"\s*999999\s+([-+0-9.Ee]+)\s+([-+0-9.Ee]+)", lines[j])
                if m:
                    pts.append((float(m.group(1)), float(m.group(2)))); break
    assert pts, "no fixed NODE FOOT U2/RF2 rows"
    pts = [(0.0, 0.0)] + pts
    assert all(pts[k][0] <= pts[k + 1][0] + 1e-12 for k in range(len(pts) - 1)), "nonmonotonic fixed u2"
    mx = max(pts, key=lambda p: p[1])
    assert abs(mx[1] - FIXED_PEAK_K) < 1e-5 and abs(mx[0] - FIXED_PEAK_U2) < 1e-6, mx
    p = OUT / "C3_FIXED_BAND8_1431457_RF_u_peak_so_far_20261226.csv"
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["u2_mm", "rf2_kN"])
        for u2, rf2 in pts: w.writerow([f"{u2:.12g}", f"{rf2:.12g}"])
    return p, pts, mx


def load_ref_csv(path, kind):
    pts = []
    for r in csv.DictReader(path.open(encoding="utf-8")):
        if kind == "r5":
            if r.get("u2_end_mm") in (None, "") or r.get("rf2_end_kN") in (None, ""): continue
            u2, rf2 = float(r["u2_end_mm"]), float(r["rf2_end_kN"])
        elif kind == "va":
            u2, rf2 = float(r["u2_mm"]), float(r["rf2_kN"])
        else: raise ValueError(kind)
        pts.append((u2, rf2))
    assert pts and abs(pts[0][0]) < 1e-15 and abs(pts[0][1]) < 1e-12
    return pts


def render_curve(full):
    fig = Figure(figsize=(14, 8), dpi=120, facecolor="white")
    canvas = FigureCanvasAgg(fig)
    ax = fig.add_axes([0.08, 0.13, 0.88, 0.78])
    xs = [p[0] for p in full]; ys = [p[1] for p in full]
    ax.plot(xs, ys, color="#8b1a1a", lw=2.1, solid_joinstyle="round", solid_capstyle="round", zorder=3)
    peak = max(full, key=lambda p: p[1])
    ax.plot([peak[0]], [peak[1]], marker="o", ms=9, mfc="#d62728", mec="white", mew=1.4, zorder=6)
    ax.axhline(FIXED_PEAK_K, color="#666666", ls=":", lw=1.1, label=f"Fixed BAND8 peak-so-far {FIXED_PEAK_K:.6f} kN")
    ax.axhline(TARGET_K, color="#d97706", ls="--", lw=1.1, label=f"Continuation target ~{TARGET_K:.2f} kN")
    ax.axhline(VA_PEAK_K, color="#2ca02c", ls="-.", lw=1.0, label=f"Variant A peak {VA_PEAK_K:.7f} kN")
    ax.annotate(f"Variant B solver-increment peak\n{peak[1]:.7f} kN at u2={peak[0]:.9f} mm (cycle 3, Step 2 inc 6)",
                xy=peak, xytext=(peak[0] - 0.040, 3.95),
                arrowprops=dict(arrowstyle="->", lw=1.1, color="#333333"), fontsize=10.5,
                bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="#cccccc"))
    ax.set_xlim(0.0, max(xs) * 1.03); ax.set_ylim(0.0, max(max(ys), FIXED_PEAK_K) * 1.10)
    ax.set_xlabel("Prescribed displacement u2 (mm)", fontsize=12)
    ax.set_ylabel("Reaction force RF2 (kN)", fontsize=12)
    ax.set_title("Case 3 Variant B (R=6*l0) — RF-u from (0,0): fresh donor inc 0–451 + accepted cycles 1–4",
                 fontsize=13.5, fontweight="bold")
    ax.grid(True, color="#d0d0d0", ls=":", lw=0.7, alpha=0.8)
    ax.legend(loc="lower right", fontsize=9.5)
    ax.tick_params(labelsize=10)
    for s in ax.spines.values(): s.set_linewidth(0.9); s.set_color("#222222")
    p = OUT / "C3_V21DISC6L0_PEAKB_RF_u_from_zero_20261226.png"
    canvas.draw(); arr = np.asarray(canvas.buffer_rgba())[:, :, :3]
    Image.fromarray(arr).save(p)
    return p, peak


def render_overlay(full, fixed_pts, r5_pts, va_pts):
    fig = Figure(figsize=(14, 8), dpi=120, facecolor="white")
    canvas = FigureCanvasAgg(fig)
    ax = fig.add_axes([0.08, 0.13, 0.88, 0.78])
    ax.plot([p[0] for p in fixed_pts], [p[1] for p in fixed_pts], color="#111111", lw=1.9,
            label=f"Fixed BAND8 peak-so-far (1431457, peak {FIXED_PEAK_K:.6f} kN)")
    ax.plot([p[0] for p in r5_pts], [p[1] for p in r5_pts], color="#1f77b4", lw=1.4,
            label=f"Previous thesis incremental R5 (1431436, peak {PREV_PEAK_K:.7f} kN)")
    ax.plot([p[0] for p in va_pts], [p[1] for p in va_pts], color="#2ca02c", lw=1.5,
            label=f"Variant A R=4*l0 (1431539, peak {VA_PEAK_K:.7f} kN)")
    ax.plot([p[0] for p in full], [p[1] for p in full], color="#d62728", lw=2.0,
            label=f"Variant B R=6*l0 (1431549, peak {max(p[1] for p in full):.7f} kN)")
    ax.axhline(TARGET_K, color="#d97706", ls="--", lw=1.1, label=f"Continuation target ~{TARGET_K:.2f} kN")
    full_peak = max(full, key=lambda p: p[1])
    ax.plot([full_peak[0]], [full_peak[1]], marker="o", ms=7.5, mfc="#d62728", mec="white", mew=1.3, zorder=7)
    ax.set_xlim(0.0, 0.10); ax.set_ylim(0.0, 5.25)
    ax.text(0.099, 0.08, f"Peak-region view (u2 <= 0.10 mm); full fixed BAND8 trace to u2 {max(p[0] for p in fixed_pts):.3f} mm in CSV",
            ha="right", va="bottom", fontsize=8.5, color="#444444")
    ax.set_xlabel("Prescribed displacement u2 (mm)", fontsize=12)
    ax.set_ylabel("Reaction force RF2 (kN)", fontsize=12)
    ax.set_title("Case 3 RF-u overlay from (0,0): fixed BAND8 peak-so-far, R5, Variant A and Variant B",
                 fontsize=14, fontweight="bold")
    ax.grid(True, color="#d0d0d0", ls=":", lw=0.7, alpha=0.8)
    ax.legend(loc="upper left", fontsize=8.8, framealpha=0.95)
    ax.tick_params(labelsize=10)
    for s in ax.spines.values(): s.set_linewidth(0.9); s.set_color("#222222")
    p = OUT / "C3_V21DISC6L0_PEAKB_RF_u_OVERLAY_20261226.png"
    canvas.draw(); arr = np.asarray(canvas.buffer_rgba())[:, :, :3]
    Image.fromarray(arr).save(p)
    return p


def render_peak_images(peak_increment_row):
    snap_p = EV / "attempts/cycle03_att02_h1/mesh_damage_snapshot.json"
    s = json.loads(snap_p.read_text(encoding="utf-8"))
    assert int(s.get("cycle")) == 3
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
    dmap = {int(r[0]): float(r[1]) for r in s.get("d_elem", [])}
    polys, dvals = [], []
    conn_q, conn_t = s["quads"], s["tris"]; edge_ids = set()
    for q in conn_q:
        eid = int(q[0]); ids = [int(x) for x in q[1:]]
        polys.append([nodes[i] for i in ids]); dvals.append(dmap.get(eid, 0.0))
        for k in range(len(ids)):
            a, b = ids[k], ids[(k + 1) % len(ids)]; edge_ids.add((a, b) if a < b else (b, a))
    for t in conn_t:
        eid = int(t[0]); ids = [int(x) for x in t[1:]]
        polys.append([nodes[i] for i in ids]); dvals.append(dmap.get(eid, 0.0))
        for k in range(len(ids)):
            a, b = ids[k], ids[(k + 1) % len(ids)]; edge_ids.add((a, b) if a < b else (b, a))
    assert len(polys) == 9185, len(polys)
    segs = [[nodes[a], nodes[b]] for a, b in edge_ids]
    dvals = np.asarray(dvals, dtype=float)
    sub = ("Case 3 Variant B · accepted peak cycle 3 · endpoint u2 = 0.067865326 mm · "
           f"endpoint RF2 = 4.7555836 kN · solver-increment peak RF2 = {peak_increment_row['max_rf2_kN']:.7f} kN at u2 = {peak_increment_row['max_u2_mm']:.9f} mm")
    paths = {}
    for kind in ("mesh_only", "damage_only"):
        fig = Figure(figsize=(19.2, 10.8), dpi=100, facecolor="white")
        canvas = FigureCanvasAgg(fig)
        fig.text(0.5, 0.955, "Case 3 Variant B (R=6*l0) — peak accepted state (cycle 3)", ha="center", va="center",
                 fontsize=25, fontweight="bold")
        fig.text(0.5, 0.905, sub, ha="center", va="center", fontsize=12.5, color="#333333")
        ax = fig.add_axes([0.30, 0.145, 0.32, 0.66])
        ax.set_xlim(0.0, 65.0); ax.set_ylim(0.0, 120.0); ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("x (mm)", fontsize=12); ax.set_ylabel("y (mm)", fontsize=12)
        ax.set_xticks([0, 32.5, 65]); ax.set_yticks([0, 60, 120]); ax.tick_params(labelsize=10)
        for sp in ax.spines.values(): sp.set_linewidth(1.0); sp.set_color("#111111")
        if kind == "mesh_only":
            ax.add_collection(LineCollection(segs, colors="#2b2b2b", linewidths=0.20, antialiased=False))
            ax.set_title("Adaptive mesh — mesh only", fontsize=17, pad=10)
            outp = OUT / "C3_V21DISC6L0_PEAKB_cycle03_peak_mesh_only.png"
        else:
            pc = PolyCollection(polys, array=dvals, cmap="inferno", norm=Normalize(0.0, 1.0),
                                edgecolors="none", linewidths=0.0, antialiased=False)
            ax.add_collection(pc)
            ax.set_title("Phase-field damage — damage only", fontsize=17, pad=10)
            cax = fig.add_axes([0.66, 0.145, 0.015, 0.66])
            cb = fig.colorbar(pc, cax=cax)
            cb.set_ticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0]); cb.ax.tick_params(labelsize=10)
            cb.set_label("Phase-field damage, d", fontsize=12)
            outp = OUT / "C3_V21DISC6L0_PEAKB_cycle03_peak_damage_only.png"
        canvas.draw(); arr = np.asarray(canvas.buffer_rgba())[:, :, :3]
        assert arr.shape == (1080, 1920, 3), arr.shape
        Image.fromarray(arr).save(outp); paths[kind] = outp
    return paths, snap_p, {"nodes": len(nodes), "elems": len(polys), "q4": len(conn_q), "t3": len(conn_t),
                           "d_max": float(np.max(dvals)), "d_min": float(np.min(dvals))}


def main():
    hist, donor_row, acc, rej = load_rows()
    summary = json.loads((EV / "run_summary.json").read_text(encoding="utf-8"))
    assert summary["status"] == "STOPPED_COVERAGE_GUARD_LIMIT" and summary["severance_achieved"] is False
    assert len(acc) == 4 and len(rej) == 16
    donor = donor_curve()
    assert abs(donor[-1][1] - float(donor_row["u2_end_mm"])) < 1e-8
    assert abs(donor[-1][2] - float(donor_row["rf2_end_kN"])) < 1e-6
    all_rows, per_cycle = accepted_increments(acc)
    peak_row = max(per_cycle, key=lambda r: r["max_rf2_kN"])
    endpoint_peak = max(acc, key=lambda r: float(r["rf2_end_kN"]))
    assert peak_row["cycle"] == 3 and peak_row["max_step"] == 2 and peak_row["max_increment"] == 6
    assert abs(peak_row["max_rf2_kN"] - 4.8718279) < 1e-7 and abs(peak_row["max_u2_mm"] - 0.067725638) < 1e-9, peak_row
    assert int(endpoint_peak["cycle"]) == 3 and abs(float(endpoint_peak["rf2_end_kN"]) - 4.7555836) < 1e-7, endpoint_peak
    endpoint_u2_exact = max((row for row in all_rows if row["cycle"] == 3), key=lambda row: (row["step"], row["increment"]))["u2_mm"]
    final_u2_exact = max((row for row in all_rows if row["cycle"] == 4), key=lambda row: (row["step"], row["increment"]))["u2_mm"]
    assert abs(endpoint_u2_exact - 0.067865326) < 1e-9, endpoint_u2_exact
    assert abs(final_u2_exact - 0.068255951) < 1e-9, final_u2_exact
    rfu_csv, full, _ = write_rfu(all_rows, donor)
    curve_png, full_peak = render_curve(full)
    assert abs(full_peak[1] - 4.8718279) < 1e-7
    fixed_csv, fixed_pts, fixed_pk = parse_fixed_band8()
    r5_pts = load_ref_csv(R5_CSV, "r5"); va_pts = load_ref_csv(VA_CSV, "va")
    r5_pk = max(r5_pts, key=lambda p: p[1]); va_pk = max(va_pts, key=lambda p: p[1])
    assert abs(r5_pk[1] - PREV_PEAK_K) < 1e-5 and abs(va_pk[1] - VA_PEAK_K) < 1e-5, (r5_pk, va_pk)
    overlay_png = render_overlay(full, fixed_pts, r5_pts, va_pts)
    imgs, peak_snap, geom = render_peak_images(peak_row)
    # accepted endpoints
    acc_end_curve = [(0.0, 0.0)] + [(u, r) for _, u, r in donor] + [(float(r["u2_end_mm"]), float(r["rf2_end_kN"])) for r in acc]
    acc_end_peak = max(acc_end_curve, key=lambda p: p[1])
    final_acc = acc[-1]; final_u2 = final_u2_exact; final_rf2 = float(final_acc["rf2_end_kN"])
    pct_final_gate_peak = 100.0 * final_rf2 / float(endpoint_peak["rf2_end_kN"])
    pct_final_solver_peak = 100.0 * final_rf2 / peak_row["max_rf2_kN"]
    assert abs(pct_final_gate_peak - 94.06) < 0.05
    # comparisons
    def pdiff(x, ref): return 100.0 * (x / ref - 1.0)
    comparisons = {
        "solver_increment_peak_vs_variant_a_pct": pdiff(peak_row["max_rf2_kN"], VA_PEAK_K),
        "solver_increment_peak_vs_target_pct": pdiff(peak_row["max_rf2_kN"], TARGET_K),
        "solver_increment_peak_vs_fixed_pct": pdiff(peak_row["max_rf2_kN"], FIXED_PEAK_K),
        "solver_increment_peak_vs_previous_incremental_pct": pdiff(peak_row["max_rf2_kN"], PREV_PEAK_K),
        "accepted_endpoint_peak_vs_variant_a_pct": pdiff(float(endpoint_peak["rf2_end_kN"]), VA_PEAK_K),
        "accepted_endpoint_peak_vs_target_pct": pdiff(float(endpoint_peak["rf2_end_kN"]), TARGET_K),
        "accepted_endpoint_peak_vs_fixed_pct": pdiff(float(endpoint_peak["rf2_end_kN"]), FIXED_PEAK_K),
        "accepted_endpoint_peak_vs_previous_incremental_pct": pdiff(float(endpoint_peak["rf2_end_kN"]), PREV_PEAK_K),
        "peak_reached_target_4p58": bool(peak_row["max_rf2_kN"] >= TARGET_K and float(endpoint_peak["rf2_end_kN"]) >= TARGET_K),
    }
    # guard rejection/halving audit
    by_cycle = {}
    for r in rej:
        cyc = int(r["cycle"]); e = by_cycle.setdefault(cyc, {"rejected_attempts": 0, "levels": [], "reason_counts": {},
                                                              "outside_refined_nodes_max": 0, "outside_refined_max_d": 0.0,
                                                              "ahead_4l0_coarse_elems_max": 0, "ahead_4l0_coarse_max_h_mm": 0.0,
                                                              "tip_boundary_l0_min": None})
        e["rejected_attempts"] += 1; e["levels"].append(int(r["halving_level"]))
        for reason in (r.get("rejection_reasons") or []):
            e["reason_counts"][reason] = e["reason_counts"].get(reason, 0) + 1
        cg = r.get("coverage_guard") or {}
        e["outside_refined_nodes_max"] = max(e["outside_refined_nodes_max"], int(cg.get("damage_outside_refined_all_nodes") or 0))
        e["outside_refined_max_d"] = max(e["outside_refined_max_d"], float(cg.get("damage_outside_refined_all_max_d") or 0.0))
        e["ahead_4l0_coarse_elems_max"] = max(e["ahead_4l0_coarse_elems_max"], int(cg.get("tip_ahead_4l0_coarse_elems") or 0))
        e["ahead_4l0_coarse_max_h_mm"] = max(e["ahead_4l0_coarse_max_h_mm"], float(cg.get("tip_ahead_4l0_coarse_max_h_mm") or 0.0))
        tb = cg.get("tip_to_coarse_refined_boundary_l0")
        if tb is not None: e["tip_boundary_l0_min"] = min(e["tip_boundary_l0_min"], float(tb)) if e["tip_boundary_l0_min"] is not None else float(tb)
    for cyc, e in by_cycle.items():
        e["halving_level_min"] = min(e["levels"]); e["halving_level_max"] = max(e["levels"])
        e["accepted_attempt"] = next((r["attempt_id"] for r in acc if int(r["cycle"]) == cyc), None)
        e["accepted_halving_level"] = next((int(r["halving_level"]) for r in acc if int(r["cycle"]) == cyc), None)
    log_lines = [json.loads(x) for x in (EV / "driver.log.jsonl").read_text(encoding="utf-8").splitlines()]
    log_counts = {}
    for j in log_lines: log_counts[j.get("event")] = log_counts.get(j.get("event"), 0) + 1
    # hold / transfer force loss (same method verified against Variant A -0.306563 kN)
    prev_rf2 = float(donor_row["rf2_end_kN"]); cum_hold = 0.0; hold_rows = []
    for r in acc:
        pct = float(r["rf2_hold_end_jump_pct"]); delta = prev_rf2 * pct / 100.0; cum_hold += delta
        inc1_pct = float(r["rf2_transfer_inc1_jump_pct"])
        hold_rows.append({"cycle": int(r["cycle"]), "attempt_id": r["attempt_id"], "donor_rf2_kN": prev_rf2,
                          "hold_jump_pct": pct, "hold_delta_kN": delta, "cumulative_hold_delta_kN": cum_hold,
                          "transfer_inc1_jump_pct": inc1_pct,
                          "transfer_inc1_delta_kN": prev_rf2 * inc1_pct / 100.0,
                          "accepted_endpoint_rf2_kN": float(r["rf2_end_kN"])})
        prev_rf2 = float(r["rf2_end_kN"])
    assert abs(cum_hold - (-0.2960193687243)) < 1e-9, cum_hold
    # cost totals
    ca = json.loads((EV / "cost_accounting.json").read_text(encoding="utf-8"))
    cj = json.loads((EV / "cycle_cost_breakdown.json").read_text(encoding="utf-8"))["totals"]
    cost = {"pbs_walltime": JOB_WALLTIME, "pbs_walltime_sec": JOB_WALLTIME_SEC, "pbs_cput": JOB_CPUT, "pbs_exit_status": 0,
            "total_driver_wall_sec": cj["total_cycle_sec"], "total_driver_wall_min": round(cj["total_cycle_sec"] / 60.0, 2),
            "total_preprocessing_sec": cj["total_preprocessing_sec"], "total_solver_sec": cj["total_solve_sec"],
            "total_postprocessing_sec": cj["total_postprocess_sec"], "total_cost_including_rejected_sec": cj["total_cycle_sec"],
            "coarse_donor_solver_sec": cj["coarse_donor_solve_sec"],
            "accepted_cycle_preprocessing_sec": cj["accepted_preprocessing_sec"],
            "accepted_cycle_solver_sec": cj["accepted_solve_sec"],
            "rejected_attempt_preprocessing_sec": cj["rejected_preprocessing_sec"],
            "rejected_attempt_solver_sec": cj["rejected_solve_sec"],
            "rejected_cycle_total_sec": cj["total_rejected_cycle_sec"],
            "rejected_share_of_total_pct": cj["rejected_share_pct"], "total_cutbacks": cj["total_cutbacks"],
            "total_increments": cj["total_increments"], "total_iterations": cj["total_iterations"]}
    # element range / healing snaps
    acc_elems = [int(r["elems"]) for r in acc]
    healing = {"accepted_d_healing_max": max(int(r.get("d_healing_count") or 0) for r in acc),
               "accepted_h_healing_max": max(int(r.get("h_healing_count") or 0) for r in acc),
               "rejected_d_healing_max": max(int(r.get("d_healing_count") or 0) for r in rej),
               "rejected_h_healing_max": max(int(r.get("h_healing_count") or 0) for r in rej)}
    snaps = {"snap_exception_applied_count": sum(1 for r in acc + rej if r.get("snap_exception_applied")),
             "accepted_snap_exception_applied": [bool(r.get("snap_exception_applied")) for r in acc],
             "rejected_snap_exception_applied": sum(1 for r in rej if r.get("snap_exception_applied")),
             "rejected_snap_eval_reasons": sorted(set(tuple(r.get("snap_exception_reasons") or []) for r in rej)),
             "note": "no snap exception applied; rejected cycle attempts evaluated snap ineligible BREACH_NOT_HOLD_JUMP_ONLY"}
    # comparison table rows
    comp_rows = [
        {"variant": "Fixed BAND8 peak-so-far 1431457", "peak_rf2_kN": fixed_pk[1], "peak_u2_mm": fixed_pk[0],
         "basis": "NODE FOOT U2/RF2 DAT snapshot; fixed curve still running; peak-so-far", "source": "band8_v4.dat snapshot"},
        {"variant": "Previous thesis incremental R5 1431436", "peak_rf2_kN": r5_pk[1], "peak_u2_mm": r5_pk[0],
         "basis": "accepted curve from (0,0); completed severance", "source": "C3_V21DISC4L0_R5_RF_u_from_zero_20261224.csv"},
        {"variant": "Variant A R=4*l0 solver-increment peak 1431539", "peak_rf2_kN": va_pk[1], "peak_u2_mm": va_pk[0],
         "basis": "cycle 4 Step 2 increment 11; authentic per-increment RF-u", "source": "C3_V21DISC4L0_PEAKA_RF_u_from_zero_20261225.csv"},
        {"variant": "Variant A R=4*l0 accepted endpoint peak 1431539", "peak_rf2_kN": VA_END_K, "peak_u2_mm": VA_END_U2,
         "basis": "cycle 4 final endpoint", "source": "Variant A harvest"},
        {"variant": "Variant B R=6*l0 solver-increment peak 1431549", "peak_rf2_kN": peak_row["max_rf2_kN"], "peak_u2_mm": peak_row["max_u2_mm"],
         "basis": "accepted cycle 3 Step 2 increment 6; authentic per-increment RF-u", "source": "attempts/cycle03_att02_h1/rf_u_increments.csv"},
        {"variant": "Variant B R=6*l0 accepted endpoint peak 1431549", "peak_rf2_kN": float(endpoint_peak["rf2_end_kN"]), "peak_u2_mm": endpoint_u2_exact,
         "basis": "accepted cycle 3 final endpoint", "source": "full_history.json accepted cycle 3"},
    ]
    for r in comp_rows:
        r["vs_fixed_pct"] = pdiff(r["peak_rf2_kN"], FIXED_PEAK_K)
        r["vs_variant_a_pct"] = pdiff(r["peak_rf2_kN"], VA_PEAK_K)
        r["vs_prev_incremental_pct"] = pdiff(r["peak_rf2_kN"], PREV_PEAK_K)
        r["vs_target_4p58_pct"] = pdiff(r["peak_rf2_kN"], TARGET_K)
    comp_csv = OUT / "C3_V21DISC6L0_PEAKB_COMPARISON_20261226.csv"
    with comp_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(comp_rows[0].keys())); w.writeheader(); w.writerows(comp_rows)
    comp_md = OUT / "C3_V21DISC6L0_PEAKB_COMPARISON_20261226.md"
    lines = ["# Case 3 Variant B (R=6*l0) peak comparison — job 1431549", "",
             "| Reference / variant | Peak RF2 (kN) | Peak u2 (mm) | vs fixed 4.820729 | vs Variant A 4.5216326 | vs prev. incremental 4.0531747 | vs ~4.58 target |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for r in comp_rows:
        lines.append(f"| {r['variant']} | {r['peak_rf2_kN']:.7f} | {r['peak_u2_mm']:.9f} | {r['vs_fixed_pct']:+.4f}% | {r['vs_variant_a_pct']:+.4f}% | {r['vs_prev_incremental_pct']:+.4f}% | {r['vs_target_4p58_pct']:+.4f}% |")
    lines += ["", f"- Variant B solver-increment peak 4.8718279 kN at u2 0.067725638 mm (cycle 3, Step 2 increment 6).",
              f"- Variant B accepted endpoint peak 4.7555836 kN at u2 0.067865326 mm (cycle 3 endpoint).",
              "- Both peaks exceed the ~4.58 kN continuation target; Variant B is above Variant A and previous incremental peak and above fixed peak-so-far at solver-increment level.",
              "- Recommendation: peak >= ~4.58 kN, so continue Variant B from preserved cycle-4 checkpoint to complete fracture; note cycle 5 stopped with 2 coarse elements ahead within 4*l0 (max h 0.172644 mm) even at h8, so continuation must address/expect that coverage-guard blocker.",
              "- Thesis Case 3 result is not replaced."]
    comp_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    comp_json = OUT / "C3_V21DISC6L0_PEAKB_COMPARISON_20261226.json"
    comp_json.write_text(json.dumps({"schema": "C3_V21DISC6L0_PEAKB_COMPARISON_V1", "date": "2026-12-26",
                                      "rows": comp_rows, "differences": comparisons, "target_kN": TARGET_K,
                                      "fixed_peak_kN": FIXED_PEAK_K, "variant_a_peak_kN": VA_PEAK_K,
                                      "previous_incremental_peak_kN": PREV_PEAK_K}, indent=2) + "\n", encoding="utf-8")
    # main harvest JSON
    harvest = {
        "schema": "C3_V21DISC6L0_PEAKB_HARVEST_V1", "date": "2026-12-26", "case_id": "case3",
        "job_id": JOB_ID, "job_name": JOB_NAME, "pbs_state": "F", "exit_status": 0,
        "walltime": JOB_WALLTIME, "walltime_sec": JOB_WALLTIME_SEC, "cput": JOB_CPUT, "exec_host": "mnode042/0",
        "status": summary["status"], "termination_reason": summary["termination_reason"],
        "severance_achieved": False, "complete_fracture_reached": False,
        "accepted_cycles": [{"cycle": int(r["cycle"]), "attempt_id": r["attempt_id"], "u2_end_mm": float(r["u2_end_mm"]),
                             "rf2_end_kN": float(r["rf2_end_kN"]), "advance_mm": float(r["advance_mm"]),
                             "halving_level": int(r["halving_level"]), "elems": int(r["elems"]),
                             "q4": int(r["q4"]), "t3": int(r["t3"]), "n_nodes": int(r["n_nodes"]),
                             "rf2_hold_end_jump_pct": float(r["rf2_hold_end_jump_pct"]),
                             "rf2_transfer_inc1_jump_pct": float(r["rf2_transfer_inc1_jump_pct"]),
                             "d_healing_count": int(r["d_healing_count"] or 0), "h_healing_count": int(r["h_healing_count"] or 0),
                             "snap_exception_applied": bool(r["snap_exception_applied"]), "severance_reached": bool(r["severance_reached"])} for r in acc],
        "accepted_cycle_count": 4, "rejected_attempts_count": 16, "cycle_attempts_total": 20,
        "rejected_attempts": [{"cycle": int(r["cycle"]), "attempt_id": r["attempt_id"], "halving_level": int(r["halving_level"]),
                               "advance_mm": float(r["advance_mm"]), "u2_end_mm": float(r["u2_end_mm"]),
                               "rf2_end_kN": float(r["rf2_end_kN"]), "elems": int(r["elems"]),
                               "status": r["status"], "rejection_reasons": r.get("rejection_reasons"),
                               "outside_refined_nodes": (r.get("coverage_guard") or {}).get("damage_outside_refined_all_nodes"),
                               "outside_refined_max_d": (r.get("coverage_guard") or {}).get("damage_outside_refined_all_max_d"),
                               "ahead_4l0_coarse_elems": (r.get("coverage_guard") or {}).get("tip_ahead_4l0_coarse_elems"),
                               "ahead_4l0_coarse_max_h_mm": (r.get("coverage_guard") or {}).get("tip_ahead_4l0_coarse_max_h_mm"),
                               "tip_boundary_l0": (r.get("coverage_guard") or {}).get("tip_to_coarse_refined_boundary_l0"),
                               "d_healing_count": int(r.get("d_healing_count") or 0), "h_healing_count": int(r.get("h_healing_count") or 0),
                               "snap_exception_applied": bool(r.get("snap_exception_applied")),
                               "solver_wall_sec": float(r.get("solver_wall_sec") or 0)} for r in rej],
        "peak": {"solver_increment_peak_rf2_kN": peak_row["max_rf2_kN"], "solver_increment_peak_u2_mm": peak_row["max_u2_mm"],
                 "solver_increment_peak_cycle": peak_row["cycle"], "solver_increment_peak_attempt_id": peak_row["attempt_id"],
                 "solver_increment_peak_step": peak_row["max_step"], "solver_increment_peak_increment": peak_row["max_increment"],
                 "solver_increment_peak_source": "accepted per-increment rf_u_increments.csv",
                 "accepted_endpoint_peak_rf2_kN": float(endpoint_peak["rf2_end_kN"]), "accepted_endpoint_peak_u2_mm": endpoint_u2_exact,
                 "accepted_endpoint_peak_cycle": int(endpoint_peak["cycle"]), "accepted_endpoint_peak_attempt_id": endpoint_peak["attempt_id"],
                 "gate_peak_rf2_kN": float(summary["peak_rf2_kN"]), "endpoint_curve_peak_check": [acc_end_peak[0], acc_end_peak[1]],
                 "differences": comparisons, "peak_reached_target_approx_4p58": True},
        "final_accepted": {"cycle": int(final_acc["cycle"]), "attempt_id": final_acc["attempt_id"], "u2_mm": final_u2,
                           "rf2_kN": final_rf2, "rf2_pct_of_gate_peak": pct_final_gate_peak,
                           "rf2_pct_of_solver_peak": pct_final_solver_peak, "summary_final_rf2_pct_of_peak": float(summary["final_rf2_pct_of_peak"]),
                           "severed": False, "elems": int(final_acc["elems"]), "q4": int(final_acc["q4"]), "t3": int(final_acc["t3"]), "n_nodes": int(final_acc["n_nodes"]),
                           "checkpoint_donor_attempt_id": final_acc["attempt_id"]},
        "guard_rejections_by_cycle": {str(k): v for k, v in sorted(by_cycle.items())},
        "guard_log_event_counts": log_counts,
        "outside_refined_damage_accepted_cycles": {
            "max_nodes": max(int((r.get("coverage_guard") or {}).get("damage_outside_refined_all_nodes") or 0) for r in acc),
            "max_d": max(float((r.get("coverage_guard") or {}).get("damage_outside_refined_all_max_d") or 0.0) for r in acc),
            "per_cycle": {str(int(r["cycle"])): {"nodes": (r.get("coverage_guard") or {}).get("damage_outside_refined_all_nodes"),
                                                 "max_d": (r.get("coverage_guard") or {}).get("damage_outside_refined_all_max_d")} for r in acc}},
        "hold_transfer_force_loss": {"method": "sum over accepted cycles of donor/preceding accepted RF2 * rf2_hold_end_jump_pct/100; matches Variant A -0.306563 kN",
                                      "cumulative_step1_hold_loss_kN": cum_hold, "per_cycle": hold_rows,
                                      "cumulative_transfer_inc1_delta_kN": sum(x["transfer_inc1_delta_kN"] for x in hold_rows)},
        "healing": healing, "snap_exceptions": snaps,
        "elements": {"donor": int(donor_row["elems"]), "accepted_range": [min(acc_elems), max(acc_elems)],
                     "peak_cycle": 3, "peak_cycle_attempt_id": "cycle03_att02_h1", "peak_cycle_elems": 9185,
                     "final_accepted_cycle": 4, "final_accepted_attempt_id": "cycle04_att06_h5", "final_accepted_elems": int(final_acc["elems"]),
                     "final_q4": int(final_acc["q4"]), "final_t3": int(final_acc["t3"]), "final_nodes": int(final_acc["n_nodes"]),
                     "rejected_cycle5_elems": 12806, "peak_snapshot_geometry": geom},
        "cost": cost, "comparison_table": comp_rows,
        "recommendation": {"decision": "CONTINUE_VARIANT_B_FROM_CHECKPOINT_TO_COMPLETE_FRACTURE",
                           "reason": "Both accepted solver-increment peak 4.8718279 kN and accepted endpoint peak 4.7555836 kN exceed the ~4.58 kN continuation target.",
                           "checkpoint": {"remote_run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq",
                                          "donor_attempt_id": "cycle04_att06_h5", "accepted_cycle": 4,
                                          "u2_mm": final_u2, "rf2_kN": final_rf2, "elems": 10755},
                           "caveat": "Cycle 5 continued to stop under coverage_guard at h8 because 2 coarse elements remained within 4*l0 ahead of the tip (max h 0.172644 mm > l0/2); continuation must resolve or expect that demonstrated blocker before it can reach complete fracture.",
                           "thesis_case3_result_replaced": False},
        "artifacts": {}, "sources": {
            "config_sha256": sha(EV / "config_snapshot.json"), "donor_extract_sha256": sha(DONOR_GZ),
            "fixed_band8_dat_sha256": sha(FIXED_DAT), "fixed_band8_sta_sha256": sha(FIXED_STA),
            "fixed_band8_source": "1431457 snapshot_v4 DAT NODE FOOT U2/RF2 at remote /scratchtemp/pr21vyci/runs/mode1_normal_r3_case3_band8_solve/dat_snap_v4/band8_v4.dat",
            "r5_curve_sha256": sha(R5_CSV), "variant_a_curve_sha256": sha(VA_CSV),
            "fixed_curve_csv": str(fixed_csv.relative_to(ROOT)).replace("\\", "/"),
            "r5_csv": str(R5_CSV.relative_to(ROOT)).replace("\\", "/"),
            "variant_a_csv": str(VA_CSV.relative_to(ROOT)).replace("\\", "/"),
            "peak_snapshot_path": str(peak_snap.relative_to(ROOT)).replace("\\", "/"),
            "peak_snapshot_sha256": sha(peak_snap)},
    }
    artifacts = {
        "rfu_csv": rfu_csv, "rfu_png": curve_png, "overlay_png": overlay_png,
        "peak_mesh_only_png": imgs["mesh_only"], "peak_damage_only_png": imgs["damage_only"],
        "comparison_csv": comp_csv, "comparison_md": comp_md, "comparison_json": comp_json,
        "fixed_curve_csv": fixed_csv, "fixed_dat_snapshot": FIXED_DAT, "fixed_sta_snapshot": FIXED_STA,
    }
    harvest["artifacts"] = {k: {"path": str(v.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(v)} for k, v in artifacts.items()}
    hj = OUT / "C3_V21DISC6L0_PEAKB_HARVEST_20261226.json"
    hj.write_text(json.dumps(harvest, indent=2) + "\n", encoding="utf-8")
    md = f"""# Case 3 Variant B (R=6*l0) harvest — job 1431549

- **Final status:** `{summary['status']}` — `{summary['termination_reason']}`; PBS F, Exit 0, walltime 02:46:43 (10003 s), cput 02:42:50. **Not severed**; thesis Case 3 result not replaced.
- **Accepted cycles:** 1–4; **rejected attempts:** 16 (20 cycle attempts total); cycle 5 stopped at coverage-guard halving limit; heals/snaps absent.
- **Accepted solver-increment peak:** **{peak_row['max_rf2_kN']:.7f} kN** at u2 **{peak_row['max_u2_mm']:.9f} mm**, cycle **{peak_row['cycle']}** (`{peak_row['attempt_id']}`, Step {peak_row['max_step']} increment {peak_row['max_increment']}).
- **Accepted endpoint peak:** **{float(endpoint_peak['rf2_end_kN']):.7f} kN** at u2 **{endpoint_u2_exact:.9f} mm**, cycle **{int(endpoint_peak['cycle'])}**.
- **Peak differences:** solver peak vs Variant A 4.5216326: **{comparisons['solver_increment_peak_vs_variant_a_pct']:+.4f}%**; vs ~4.58 target: **{comparisons['solver_increment_peak_vs_target_pct']:+.4f}%**; vs fixed 4.820729: **{comparisons['solver_increment_peak_vs_fixed_pct']:+.4f}%**; vs previous incremental 4.0531747: **{comparisons['solver_increment_peak_vs_previous_incremental_pct']:+.4f}%**. Endpoint peak vs target: **{comparisons['accepted_endpoint_peak_vs_target_pct']:+.4f}%**; vs fixed: **{comparisons['accepted_endpoint_peak_vs_fixed_pct']:+.4f}%**. **Target ~4.58 kN reached by both accepted peaks.**
- **Final accepted c4:** u2 **{final_u2:.9f} mm**, RF2 **{final_rf2:.7f} kN**, **{pct_final_gate_peak:.4f}%** of accepted endpoint peak (summary 94.06%) / **{pct_final_solver_peak:.4f}%** of solver-increment peak; not severed.
- **Guard rejections/halvings by cycle:** cycle 2 = 1 rejection (h0→accepted h1); cycle 3 = 1 rejection (h0→accepted h1); cycle 4 = 5 rejections (h0–h4→accepted h5); cycle 5 = 9 rejections (h0–h8; stopped at h8 limit). Final c5 cause: 2 coarse elements within 4*l0 ahead (max h 0.172644 mm > l0/2) at h3–h8; outside-refined damage 0 at h3+.
- **Accepted outside-refined damage:** 0 nodes / max d 0.0 in all accepted cycles 1–4.
- **Cumulative Step-1 hold/transfer force loss:** net cumulative hold loss **{cum_hold:.6f} kN** (per-cycle +{hold_rows[0]['hold_delta_kN']:.6f}, {hold_rows[1]['hold_delta_kN']:.6f}, {hold_rows[2]['hold_delta_kN']:.6f}, {hold_rows[3]['hold_delta_kN']:.6f} kN); transfer inc1 jumps 0.1759%, -0.0923%, -0.1949%, -0.3720%.
- **Healing/snaps:** d/h healing 0/0 accepted and rejected; snap exception applied 0; no snap accepted.
- **Elements:** donor 6,954; accepted range **7,252–10,755**; peak cycle 3 = **9,185**; final c4 = **10,755** (7,939 Q4, 2,816 T3, 9,565 nodes); rejected c5 mesh 12,806.
- **Cost including rejected work:** solver **{cost['total_solver_sec']:.3f} s** (accepted cycles {cost['accepted_cycle_solver_sec']:.3f} s, donor {cost['coarse_donor_solver_sec']:.3f} s, rejected {cost['rejected_attempt_solver_sec']:.3f} s); preprocessing **{cost['total_preprocessing_sec']:.3f} s**; postprocessing **{cost['total_postprocessing_sec']:.3f} s**; total driver cost **{cost['total_cost_including_rejected_sec']:.3f} s** ({cost['total_driver_wall_min']:.2f} min); PBS walltime 10,003 s; rejected share {cost['rejected_share_of_total_pct']:.2f}%.
- **Recommendation:** **continue Variant B from preserved cycle-4 checkpoint to complete fracture** because peak >= ~4.58 kN; cycle-5 coverage-guard blocker (2 coarse elements ahead, max h 0.172644 mm) remains to be resolved/expected before complete fracture.
- **Artifacts:** `{rfu_csv.name}`, `{curve_png.name}`, `{overlay_png.name}`, `{imgs['mesh_only'].name}`, `{imgs['damage_only'].name}`, `{comp_csv.name}` / `.md` / `.json`, `{fixed_csv.name}`.
"""
    (OUT / "C3_V21DISC6L0_PEAKB_HARVEST_20261226.md").write_text(md, encoding="utf-8")
    print(json.dumps({"status": summary["status"], "accepted_cycles": 4, "rejected": 16,
                      "solver_peak": [peak_row["max_rf2_kN"], peak_row["max_u2_mm"], peak_row["cycle"], peak_row["max_step"], peak_row["max_increment"]],
                      "endpoint_peak": [float(endpoint_peak["rf2_end_kN"]), endpoint_u2_exact, int(endpoint_peak["cycle"])],
                      "differences": comparisons, "final": [final_u2, final_rf2, pct_final_gate_peak, pct_final_solver_peak],
                      "cum_hold": cum_hold, "cost": cost, "fixed_peak": fixed_pk,
                      "guard_by_cycle": by_cycle, "healing": healing, "snaps": snaps,
                      "elements": harvest["elements"], "files": list(harvest["artifacts"].keys())}, indent=2))


if __name__ == "__main__":
    main()
