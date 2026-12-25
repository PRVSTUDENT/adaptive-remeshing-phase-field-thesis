#!/usr/bin/env python3
"""Build Case 1 POSTPEAK comparison metrics, RF-u CSV, 3-way overlay, and final mesh/damage images."""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DEST = HERE / "autonomous_driver_v1_evidence" / "case1_real_v21disc4l0_postpeak"
EV_ORIG = HERE / "autonomous_driver_v1_evidence" / "case1_real_v21disc4l0"
EV_TAIL = HERE / "autonomous_driver_v1_evidence" / "case1_real_v21disc4l0_tail"
FIXED_CSV = Path(
    r"D:\Master thesis\normal-baselines-20261217\results\validation\normal_baseline_20261218"
    r"\rf_u_export_20261224\normal_case1_1430160_rf_u.csv"
)
FIXED_ENERGY_JSON = HERE / "C1_FIXED_NORMAL_1430160_ENERGY_RESIDUAL_20261225.json"
CFG_ORIG = HERE / "autonomous_driver_configs" / "case1_v16.json"
CFG_NEW = HERE / "autonomous_driver_configs" / "case1_v18.json"
OUT_JSON = HERE / "C1_POSTPEAK_COMPARISON_20261225.json"
OUT_MD = HERE / "C1_POSTPEAK_COMPARISON_20261225.md"
OUT_CSV = HERE / "C1_V21DISC4L0_POSTPEAK_RF_u_20261225.csv"
DONOR_CSV = HERE / "C1_COARSE_DONOR_RF_u_FROM_ZERO_20261225.csv"
OVERLAY = HERE / "figures" / "C1_POSTPEAK_RF_u_OVERLAY_20261225.png"
IMGDIR = HERE / "separate_frames_20261223" / "C1_POSTPEAK"
IMG_MESH = IMGDIR / "C1_POSTPEAK_final_c22_mesh_only.png"
IMG_DMG = IMGDIR / "C1_POSTPEAK_final_c22_damage_only.png"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def trapz(pts):
    a = 0.0
    for (u0, f0), (u1, f1) in zip(pts, pts[1:]):
        a += 0.5 * (f0 + f1) * (u1 - u0)
    return a


def curve_at_x(pts, x):
    if x <= pts[0][0]:
        return pts[0][1]
    for (u0, f0), (u1, f1) in zip(pts, pts[1:]):
        if u0 <= x <= u1:
            return f1 if u1 == u0 else f0 + (x - u0) / (u1 - u0) * (f1 - f0)
    return pts[-1][1]


def area_up_to(pts, xmax):
    sub = [(u, f) for u, f in pts if u <= xmax]
    if sub and sub[-1][0] < xmax:
        sub.append((xmax, curve_at_x(pts, xmax)))
    return trapz(sub)


def diff_cfg(a, b, p=""):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append((p + k, "ABSENT", b[k]))
            elif k not in b:
                out.append((p + k, a[k], "ABSENT"))
            else:
                out += diff_cfg(a[k], b[k], p + k + ".")
    elif a != b:
        out.append((p.rstrip("."), a, b))
    return out


def crossing_after_peak(pts, peak_idx, target):
    if pts[peak_idx][1] <= target:
        return None
    for i in range(peak_idx + 1, len(pts)):
        if pts[i][1] <= target:
            u0, f0 = pts[i - 1]
            u1, f1 = pts[i]
            if f0 == f1:
                return {"u2_mm": u1, "from": [u0, f0], "to": [u1, f1]}
            u = u0 + (f0 - target) / (f0 - f1) * (u1 - u0)
            return {"u2_mm": u, "from": [u0, f0], "to": [u1, f1]}
    return None


def largest_drop(pts, peak_idx):
    best = None
    for i in range(1, len(pts)):
        drop = pts[i - 1][1] - pts[i][1]
        if drop <= 0:
            continue
        if best is None or drop > best["drop_kN"]:
            best = {"from_u2_mm": pts[i - 1][0], "to_u2_mm": pts[i][0],
                    "from_rf2_kN": pts[i - 1][1], "to_rf2_kN": pts[i][1],
                    "du2_mm": pts[i][0] - pts[i - 1][0], "drop_kN": drop}
    if best and peak_idx is not None:
        best["pct_of_peak"] = 100.0 * best["drop_kN"] / pts[peak_idx][1]
    return best


def render_final_images(snap_path: Path):
    s = json.loads(snap_path.read_text(encoding="utf-8"))
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
    dn = {int(x[0]): float(x[1]) for x in s["d_node"]}
    polys, dvals = [], []
    for q in s["quads"]:
        ids = [int(x) for x in q[1:]]
        polys.append([nodes[i] for i in ids])
        dvals.append(sum(dn.get(i, 0.0) for i in ids) / len(ids))
    for tr in s["tris"]:
        ids = [int(x) for x in tr[1:]]
        polys.append([nodes[i] for i in ids])
        dvals.append(sum(dn.get(i, 0.0) for i in ids) / len(ids))
    IMGDIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(5.6, 5.6), dpi=200)
    ax.add_collection(PolyCollection(polys, facecolors="white", edgecolors="#1f1f1f", linewidths=0.10, antialiased=True))
    ax.set_xlim(0.0, 1.0); ax.set_ylim(0.0, 1.0); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    fig.tight_layout()
    fig.savefig(IMG_MESH, bbox_inches="tight", facecolor="white", dpi=200)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(5.8, 5.4), dpi=200)
    pc = PolyCollection(polys, array=np.asarray(dvals, dtype=float), cmap="inferno",
                        norm=Normalize(vmin=0.0, vmax=1.0), edgecolors="none", linewidths=0.0, antialiased=False)
    ax.add_collection(pc)
    ax.set_xlim(0.0, 1.0); ax.set_ylim(0.0, 1.0); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    cb = fig.colorbar(pc, ax=ax, fraction=0.046, pad=0.03, label="damage d")
    cb.set_ticks([0.0, 0.25, 0.5, 0.75, 1.0]); cb.ax.tick_params(labelsize=7)
    fig.tight_layout()
    fig.savefig(IMG_DMG, bbox_inches="tight", facecolor="white", dpi=200)
    plt.close(fig)


def main():
    new_hist = json.loads((DEST / "full_history.json").read_text(encoding="utf-8"))["rows"]
    new_summary = json.loads((DEST / "run_summary.json").read_text(encoding="utf-8"))
    new_cp = json.loads((DEST / "checkpoint.json").read_text(encoding="utf-8"))
    qstat_text = (DEST / "qstat_xf_1431513.mmaster02.txt").read_text(encoding="utf-8")
    orig_hist = json.loads((EV_ORIG / "full_history.json").read_text(encoding="utf-8"))["rows"]
    tail_hist = json.loads((EV_TAIL / "full_history.json").read_text(encoding="utf-8"))["rows"]
    cfg_orig = json.loads(CFG_ORIG.read_text(encoding="utf-8"))
    cfg_new = json.loads(CFG_NEW.read_text(encoding="utf-8"))
    fixed_energy = json.loads(FIXED_ENERGY_JSON.read_text(encoding="utf-8"))

    # Exact donor RF-u frames from coarse donor ODB extract (Step-1 inc 0..99, cutoff inc99)
    dg = json.loads(gzip.open(DEST / "donor/coarse_donor/odb_extract.json.gz", "rt", encoding="utf-8").read())
    donor_frames = dg["steps"][0]["frames"]
    donor_pts = []
    for fr in donor_frames:
        inc = int(fr["increment"])
        if inc > 99:
            continue
        u = float(list(fr["rp_u"].values())[0][1])
        f = float(list(fr["rp_rf"].values())[0][1])
        donor_pts.append((u, f))
    with DONOR_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["increment", "u2_mm", "rf2_kN"])
        for i, (u, f) in enumerate(donor_pts):
            w.writerow([i, u, f])

    fixed_rows = list(csv.DictReader(FIXED_CSV.open(encoding="utf-8")))
    fixed_pts = [(float(r["u2_mm"]), float(r["rf2_kn"])) for r in fixed_rows]
    fixed_peak_idx = max(range(len(fixed_pts)), key=lambda i: fixed_pts[i][1])
    fixed_peak = fixed_pts[fixed_peak_idx]
    fixed_term = fixed_pts[-1]

    def accepted_cycles(rows, *, resume_epoch_min=None):
        out = []
        for r in rows:
            if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True:
                if resume_epoch_min is not None and int(r.get("resume_epoch") or 0) < resume_epoch_min:
                    continue
                out.append(r)
        return out

    orig_acc = accepted_cycles(orig_hist)
    orig_curve = donor_pts + [(float(r["u2_end_mm"]), float(r["rf2_end_kN"])) for r in orig_acc]
    orig_peak_idx = max(range(len(orig_curve)), key=lambda i: orig_curve[i][1])
    orig_peak = orig_curve[orig_peak_idx]
    orig_term = orig_curve[-1]
    tail_acc_new = [r for r in tail_hist if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True
                    and int(r.get("cycle") or 0) > 21]
    orig_tail_curve = orig_curve + [(float(r["u2_end_mm"]), float(r["rf2_end_kN"])) for r in tail_acc_new]

    new_acc_all = accepted_cycles(new_hist)
    new_acc = accepted_cycles(new_hist, resume_epoch_min=2)
    new_rej = [r for r in new_hist if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is not True]
    new_curve = donor_pts + [(float(r["u2_end_mm"]), float(r["rf2_end_kN"])) for r in new_acc_all]
    new_peak_idx = max(range(len(new_curve)), key=lambda i: new_curve[i][1])
    new_peak = new_curve[new_peak_idx]
    new_term = new_curve[-1]

    # crossings at % of each curve's own peak
    fracs = [0.75, 0.50, 0.25, 0.10, 0.05]
    crossings = {"fixed": {}, "original": {}, "diagnostic": {}}
    for name, pts, pi in (("fixed", fixed_pts, fixed_peak_idx),
                           ("original", orig_curve, orig_peak_idx),
                           ("diagnostic", new_curve, new_peak_idx)):
        pk = pts[pi][1]
        for fr in fracs:
            key = f"{int(round(fr*100))}pct"
            c = crossing_after_peak(pts, pi, fr * pk)
            crossings[name][key] = c
    # indicative rejected c23 h0 segment for diagnostic 25/10/5%
    r23h0 = next(r for r in new_rej if r.get("attempt_id") == "cycle23_att01_h0_r2")
    rej_pt = (float(r23h0["target_u2_mm"]), float(r23h0["rf2_end_kN"]))
    new_curve_rej = new_curve + [rej_pt]
    diag_indicative = {}
    for fr in (0.25, 0.10, 0.05):
        diag_indicative[f"{int(round(fr*100))}pct"] = crossing_after_peak(new_curve_rej, new_peak_idx, fr * new_peak[1])

    # areas
    areas = {
        "fixed_full_from_origin_kNmm": trapz(fixed_pts),
        "original_1431138_from_origin_kNmm": trapz(orig_curve),
        "original_plus_tail_1431429_from_origin_kNmm": trapz(orig_tail_curve),
        "diagnostic_from_origin_kNmm": trapz(new_curve),
        "donor_preload_from_origin_kNmm": trapz(donor_pts),
    }
    common_u = min(fixed_term[0], orig_term[0], new_term[0])
    common = {}
    for name, pts in (("fixed", fixed_pts), ("original", orig_curve), ("diagnostic", new_curve)):
        a = area_up_to(pts, common_u)
        common[name] = a
    areas["common_u2_range"] = {
        "u_max_mm": common_u, **common,
        "ratio_diagnostic_over_fixed": common["diagnostic"] / common["fixed"],
        "ratio_original_over_fixed": common["original"] / common["fixed"],
        "ratio_diagnostic_over_original": common["diagnostic"] / common["original"],
    }
    common_orig = min(fixed_term[0], orig_term[0])
    areas["common_u2_range_original_terminal"] = {
        "u_max_mm": common_orig,
        "fixed": area_up_to(fixed_pts, common_orig),
        "original": area_up_to(orig_curve, common_orig),
        "ratio_original_over_fixed": area_up_to(orig_curve, common_orig) / area_up_to(fixed_pts, common_orig),
    }

    # largest drops
    fixed_hold_rows = [r for r in fixed_rows if int(r["step"]) == 1 and 450 <= int(r["increment"]) <= 500]
    fixed_hold_drop = {
        "u2_mm_constant": float(fixed_hold_rows[0]["u2_mm"]),
        "from_rf2_kN": float(fixed_hold_rows[0]["rf2_kn"]),
        "to_rf2_kN": float(fixed_hold_rows[-1]["rf2_kn"]),
        "printed_states": len(fixed_hold_rows),
        "drop_kN": float(fixed_hold_rows[0]["rf2_kn"]) - float(fixed_hold_rows[-1]["rf2_kn"]),
        "pct_of_peak": 100.0 * (float(fixed_hold_rows[0]["rf2_kn"]) - float(fixed_hold_rows[-1]["rf2_kn"])) / fixed_peak[1],
        "note": "Step-1 zero-u2 hold plateau at u2=0.0086 mm (inc450..500): total drop spreads over 51 printed states; largest single printed increment drop is 0.0195 kN (2.46% peak).",
    }
    drops = {
        "fixed": {"largest_consecutive_printed_row": largest_drop(fixed_pts, fixed_peak_idx),
                  "hold_plateau_total_drop": fixed_hold_drop},
        "original": {"largest_accepted_cycle_endpoint": largest_drop(orig_curve, orig_peak_idx)},
        "diagnostic_accepted": {"largest_accepted_cycle_endpoint": largest_drop(new_curve, new_peak_idx)},
        "diagnostic_including_rejected_c23_h0": {
            "donor_c22_to_rejected_end": {
                "from_u2_mm": new_term[0], "to_u2_mm": rej_pt[0],
                "from_rf2_kN": new_term[1], "to_rf2_kN": rej_pt[1],
                "du2_mm": rej_pt[0] - new_term[0],
                "drop_kN": new_term[1] - rej_pt[1],
                "pct_of_peak": 100.0 * (new_term[1] - rej_pt[1]) / new_peak[1],
            },
            "rejected_attempt_end_pct_peak": 100.0 * rej_pt[1] / new_peak[1],
        },
        "fixed_crossing_note": "Fixed 25/10/5% crossings occur during the Step-1 zero-u2 hold plateau at u2=0.0086 mm (inc450..500); 50% and 75% crossings precede it on the descending branch.",
    }

    # energy residual trajectories (exact donor preload + accepted endpoint trapezoids)
    def energy_trajectory(donor, acc_rows):
        W = trapz(donor)
        prev = donor[-1]
        out = []
        for r in acc_rows:
            u = float(r["u2_end_mm"]); f = float(r["rf2_end_kN"])
            W += 0.5 * (prev[1] + f) * (u - prev[0])
            prev = (u, f)
            el = float(r["e_el_end_kNmm"]); fr_ = float(r["e_fr_end_kNmm"])
            out.append({"cycle": r.get("cycle"), "attempt_id": r.get("attempt_id"), "u2_end_mm": u,
                        "rf2_end_kN": f, "W_ext_kNmm": W, "E_el_plus_E_fr_kNmm": el + fr_,
                        "energy_residual_kNmm": W - (el + fr_),
                        "energy_residual_pct_W": 100.0 * (W - (el + fr_)) / W if W > 0 else None})
        return out

    e_orig = energy_trajectory(donor_pts, orig_acc)
    e_new = energy_trajectory(donor_pts, new_acc_all)
    e_tail_all = energy_trajectory(donor_pts, orig_acc + tail_acc_new)
    peak_row_orig = next((x for x in e_orig if x["attempt_id"] == "cycle12_att01_h0"), None)
    term_row_orig = e_orig[-1]
    peak_row_new = next((x for x in e_new if x["attempt_id"] == "cycle12_att01_h1_r2"), None)
    term_row_new = e_new[-1]
    # rejected c23 h0 residual estimate from c22 accepted W + trapezoid to rejected endpoint
    W_rej = term_row_new["W_ext_kNmm"] + 0.5 * (new_term[1] + rej_pt[1]) * (rej_pt[0] - new_term[0])
    E_rej = float(r23h0["e_el_end_kNmm"]) + float(r23h0["e_fr_end_kNmm"])
    rej_residual = {"attempt_id": r23h0.get("attempt_id"), "W_ext_est_kNmm": W_rej,
                    "E_el_plus_E_fr_kNmm": E_rej,
                    "energy_residual_est_kNmm": W_rej - E_rej,
                    "energy_residual_est_pct_W": 100.0 * (W_rej - E_rej) / W_rej,
                    "note": "W_ext trapezoid from accepted c22 to rejected c23 h0 endpoint; not an accepted state."}
    energy = {
        "definition": "W_ext = integral RF2 du2 from (0,0) using exact coarse-donor Step-1 inc0..99 curve plus accepted cycle-endpoint trapezoids; residual = W_ext - (E_el + E_fr) from each accepted state's driver energies.",
        "original_1431138": {"peak_c12": peak_row_orig, "terminal_c21": term_row_orig,
                             "tail_c40_optional": e_tail_all[-1]},
        "diagnostic_1431513": {"peak_c12": peak_row_new, "terminal_c22": term_row_new,
                               "rejected_c23_h0_estimate": rej_residual},
        "fixed_1430160_receiver_formula": fixed_energy,
    }

    # solver/profile time sums
    new_rows_all = [r for r in new_hist if r.get("kind") == "CYCLE_ATTEMPT" and int(r.get("resume_epoch") or 0) >= 2]
    solver_new_total = sum(float(r.get("solver_wall_sec") or 0.0) for r in new_rows_all)
    solver_new_acc = sum(float(r.get("solver_wall_sec") or 0.0) for r in new_acc)
    solver_new_rej = sum(float(r.get("solver_wall_sec") or 0.0) for r in new_rej)
    driver_new_total = sum(float(r.get("driver_wall_sec") or 0.0) for r in new_rows_all)
    heal_d = sum(int(r.get("d_healing_count") or 0) for r in new_rows_all)
    heal_h = sum(int(r.get("h_healing_count") or 0) for r in new_rows_all)
    snapped_new = sum(1 for r in new_rows_all if r.get("snap_exception_applied"))
    walltime_str = "03:29:05"
    for pat in ("resources_used.walltime",):
        for ln in qstat_text.splitlines():
            if pat in ln:
                walltime_str = ln.split("=", 1)[1].strip()
    def hms_to_s(s):
        h, m, sec = [int(x) for x in s.split(":")]
        return h * 3600 + m * 60 + sec
    walltime_s = hms_to_s(walltime_str)

    # changed settings diff
    cfg_diff = [{"path": k, "original": o, "diagnostic": n} for k, o, n in diff_cfg(cfg_orig, cfg_new)]

    resume_row = next(r for r in new_hist if r.get("attempt_id") == "cycle11_att01_h0")
    resume = {
        "resume_from_accepted_cycle": cfg_new["cycle"]["rollback"]["resume_from_accepted_cycle"],
        "resume_donor_attempt_id": resume_row["attempt_id"],
        "resume_u2_mm": float(resume_row["u2_end_mm"]),
        "resume_rf2_kN": float(resume_row["rf2_end_kN"]),
        "resume_max_d_end": float(resume_row["max_d_end"]),
        "original_peak_cycle": 12,
        "original_peak_u2_mm": float(orig_peak[0]),
        "original_peak_rf2_kN": float(orig_peak[1]),
        "resumed_before_peak": float(resume_row["u2_end_mm"]) < float(orig_peak[0]),
        "identified_in_driver_log": any(
            e.get("event") == "explicit_checkpoint_resume_from_accepted_cycle" and e.get("accepted_cycle") == 11
            for e in [json.loads(l) for l in (DEST / "driver.log.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        ),
    }

    final_acc = new_acc[-1]
    final_attempt_id = final_acc.get("attempt_id")
    snap_path = DEST / "attempts" / final_attempt_id / "mesh_damage_snapshot.json"
    render_final_images(snap_path)

    # RF-u CSV from (0,0): donor frames then accepted cycles
    with OUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["kind", "seq", "cycle", "attempt_id", "status", "resume_epoch", "advance_mm",
                    "u2_mm", "rf2_kN", "rf2_pct_of_peak", "max_d_end", "tip_x_mm", "tip_y_mm",
                    "rf2_hold_end_jump_pct", "elems", "d_healing_count", "h_healing_count", "severance_reached"])
        for i, (u, f) in enumerate(donor_pts):
            w.writerow(["DONOR_STEP1", i, 0, "coarse_donor", "DONOR", 0, "", u, f, 100.0 * f / float(orig_peak[1]), "", "", "", "", "", "", "", ""])
        for r in new_acc_all:
            w.writerow(["ACCEPTED_CYCLE", r.get("seq"), r.get("cycle"), r.get("attempt_id"), r.get("status"),
                        r.get("resume_epoch"), r.get("advance_mm"), r.get("u2_end_mm"), r.get("rf2_end_kN"),
                        r.get("rf2_pct_of_peak"), r.get("max_d_end"), r.get("tip_x_mm"), r.get("tip_y_mm"),
                        r.get("rf2_hold_end_jump_pct"), r.get("elems"), r.get("d_healing_count"),
                        r.get("h_healing_count"), r.get("severance_reached")])

    # overlay plot (no internal title)
    OVERLAY.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7.4, 5.0), dpi=200)
    fx = [p[0] for p in fixed_pts]; fy = [p[1] for p in fixed_pts]
    ox = [p[0] for p in orig_curve]; oy = [p[1] for p in orig_curve]
    nx = [p[0] for p in new_curve]; ny = [p[1] for p in new_curve]
    ax.plot(fx, fy, color="#111111", linewidth=1.5, label="Fixed mesh (Normal 1430160)")
    ax.plot(ox, oy, color="#1f77b4", linewidth=1.4, label="Original incremental (V21DISC4L0 1431138)")
    ax.plot(nx, ny, color="#d62728", linewidth=1.5, label="Diagnostic POSTPEAK (1431513)")
    ax.set_xlim(0.0, 0.0101)
    ax.set_ylim(0.0, max(fy) * 1.06)
    ax.set_xlabel("u2 (mm)")
    ax.set_ylabel("RF2 (kN)")
    ax.grid(True, alpha=0.25, linewidth=0.5)
    ax.legend(loc="upper right", fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(OVERLAY, bbox_inches="tight", facecolor="white", dpi=200)
    plt.close(fig)

    # summary metrics
    new_peak_pct_fixed = 100.0 * new_peak[1] / fixed_peak[1]
    orig_peak_pct_fixed = 100.0 * orig_peak[1] / fixed_peak[1]
    comparison = {
        "schema": "C1_POSTPEAK_COMPARISON_V1",
        "date": "2026-12-25",
        "job_id": "1431513.mmaster02",
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_POSTPEAK",
        "qstat": {
            "walltime": walltime_str, "walltime_sec": walltime_s,
            "cput": "03:24:54", "exit_status": int(next((ln.split("=", 1)[1].strip() for ln in qstat_text.splitlines() if "Exit_status" in ln), "0")),
            "queue": "mediumq", "exec_host": "mnode038/1", "job_state": "F",
        },
        "resume": resume,
        "settings": {
            "changed_from_case1_v16": cfg_diff,
            "unchanged_confirmations": {
                "disc_radius_mult_of_l0": 4.0,
                "donor_deck": cfg_new["coarse_donor"]["deck_rel"],
                "donor_deck_sha256": "8DB817EE320BFA9B99A4F969007A628BBD2F7F9FAC6F1CE1FBCBA25B34C8B551",
                "geometry_and_refinement_identical": True,
                "hold_gate_pct": cfg_new["cycle"]["hold_gate_pct"],
                "severance_rf2_fraction_of_peak": cfg_new["cycle"]["severance"]["rf2_fraction_of_peak"],
                "max_halvings": cfg_new["cycle"]["max_halvings"],
                "early_intervention": cfg_new["cycle"]["early_intervention"],
                "snap_exception_enabled": cfg_new["cycle"]["snap_exception"]["enabled"],
                "generic_policy_note": "early intervention max_d>=0.20 / advance_scale 0.5 and strict rollback reuse generic driver mechanisms (same family as Case 2 R3); only the resume checkpoint index (11), cycle/wall budgets, and tail target are run-level choices.",
            },
        },
        "steps_and_resources": {
            "accepted_new_cycles": [{"cycle": r["cycle"], "attempt_id": r["attempt_id"],
                                     "u2_end_mm": float(r["u2_end_mm"]), "rf2_end_kN": float(r["rf2_end_kN"]),
                                     "rf2_pct_of_peak": float(r["rf2_pct_of_peak"]),
                                     "advance_mm": float(r["advance_mm"]), "elems": int(r["elems"]),
                                     "status": r["status"], "max_d_end": float(r["max_d_end"]),
                                     "rf2_hold_end_jump_pct": float(r["rf2_hold_end_jump_pct"]),
                                     "d_healing_count": int(r["d_healing_count"]), "h_healing_count": int(r["h_healing_count"])}
                                    for r in new_acc],
            "rejected_new_attempts": [{"cycle": r["cycle"], "attempt_id": r["attempt_id"],
                                       "halving_level": int(r["halving_level"]),
                                       "advance_mm": float(r["advance_mm"]), "u2_end_mm": float(r["u2_end_mm"]),
                                       "rf2_end_kN": float(r["rf2_end_kN"]),
                                       "rf2_hold_end_jump_pct": float(r["rf2_hold_end_jump_pct"]),
                                       "rf2_transfer_inc1_jump_pct": float(r["rf2_transfer_inc1_jump_pct"]),
                                       "rejection_reasons": r.get("rejection_reasons"),
                                       "elems": int(r["elems"]), "max_d_end": float(r["max_d_end"]),
                                       "d_healing_count": int(r["d_healing_count"]), "h_healing_count": int(r["h_healing_count"])}
                                      for r in new_rej],
            "accepted_new_count": len(new_acc), "rejected_new_count": len(new_rej),
            "total_cycle_attempts_used": new_summary.get("cycle_attempts_used"),
            "snap_exception_accepted_count": snapped_new,
            "physical_snap_events": 1 if new_rej else 0,
            "physical_snap_note": "cycle23 hold-gate breach -6.1204% at all four advances h0..h3; Step-1 hold is invariant under advance halving; driver stopped per strict rollback with 0 accepted snap exceptions.",
            "total_d_healing_count": heal_d, "total_h_healing_count": heal_h,
            "final_element_count": int(final_acc["elems"]),
            "final_mesh": {"q4": int(final_acc["q4"]), "t3": int(final_acc["t3"]),
                           "n_nodes": int(final_acc["n_nodes"]), "max_d_end": float(final_acc["max_d_end"]),
                           "tip_xy_mm": [float(final_acc["tip_x_mm"]), float(final_acc["tip_y_mm"])]},
            "rejected_attempt_element_count": int(r23h0["elems"]),
            "solver_wall_sec_new_total": solver_new_total,
            "solver_wall_sec_new_accepted": solver_new_acc,
            "solver_wall_sec_new_rejected": solver_new_rej,
            "driver_wall_sec_new_total": driver_new_total,
            "procedure_walltime_qstat": walltime_str,
            "procedure_walltime_sec": walltime_s,
            "status": new_summary.get("status"),
            "termination_reason": new_summary.get("termination_reason"),
            "severance_achieved": new_summary.get("severance_achieved"),
            "canonical_severance_already_reached": new_summary.get("canonical_severance_already_reached"),
        },
        "peak": {
            "fixed": {"u2_mm": fixed_peak[0], "rf2_kN": fixed_peak[1]},
            "original_incremental": {"u2_mm": orig_peak[0], "rf2_kN": orig_peak[1],
                                     "pct_of_fixed_peak": orig_peak_pct_fixed},
            "diagnostic": {"u2_mm": new_peak[0], "rf2_kN": new_peak[1],
                           "pct_of_fixed_peak": new_peak_pct_fixed,
                           "delta_vs_original_kN": new_peak[1] - orig_peak[1],
                           "delta_vs_original_pct": 100.0 * (new_peak[1] - orig_peak[1]) / orig_peak[1],
                           "delta_vs_fixed_pct": new_peak_pct_fixed - 100.0},
        },
        "terminal": {
            "fixed": {"u2_mm": fixed_term[0], "rf2_kN": fixed_term[1],
                      "pct_of_peak": 100.0 * fixed_term[1] / fixed_peak[1]},
            "original_incremental_c21": {"u2_mm": orig_term[0], "rf2_kN": orig_term[1],
                                         "pct_of_peak": 100.0 * orig_term[1] / orig_peak[1],
                                         "severed": True},
            "diagnostic_accepted_c22": {"u2_mm": new_term[0], "rf2_kN": new_term[1],
                                        "pct_of_peak": 100.0 * new_term[1] / new_peak[1],
                                        "complete_fracture_reached": bool(new_summary.get("severance_achieved")),
                                        "severed": False,
                                        "note": "accepted terminal is 25.85% peak; rejected c23 h0 step reached 0.482% peak at u2 0.006225 but was not accepted (hold-gate -6.1204%)."},
        },
        "crossings_displacement_at_pct_peak": crossings,
        "diagnostic_crossings_indicative_with_rejected_c23_h0": diag_indicative,
        "curve_area_work": areas,
        "largest_snap_drops": drops,
        "energy_balance_residual": energy,
        "artifacts": {
            "rf_u_csv": {"path": str(OUT_CSV.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256_file(OUT_CSV)},
            "donor_rf_u_csv": {"path": str(DONOR_CSV.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256_file(DONOR_CSV)},
            "overlay_png": {"path": str(OVERLAY.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256_file(OVERLAY)},
            "final_mesh_only_png": {"path": str(IMG_MESH.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256_file(IMG_MESH)},
            "final_damage_only_png": {"path": str(IMG_DMG.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256_file(IMG_DMG)},
            "qstat": str((DEST / "qstat_xf_1431513.mmaster02.txt").relative_to(ROOT)).replace("\\", "/"),
            "evidence_dir": str(DEST.relative_to(ROOT)).replace("\\", "/"),
        },
        "assessment": {},
    }

    def fmt_cross(c):
        return "not reached" if not c else f"{c['u2_mm']:.6f}"

    pk = comparison["peak"]; term = comparison["terminal"]["diagnostic_accepted_c22"]
    common_area = areas["common_u2_range"]
    assessment = {
        "peak_vs_original": "slightly improved (+0.0295%)",
        "peak_vs_fixed": "essentially unchanged / still ~5.03% below fixed",
        "post_peak_vs_original_and_fixed": "worsened/remained clearly mismatched: at 75% and 50% of peak the diagnostic falls at smaller u2 than the original incremental curve, and far earlier than the fixed mesh; accepted curve stops at 25.85% peak without complete fracture.",
        "evidence_justifies_clean_full_case1_run": False,
        "reason": "same generic settings hit an invariant Step-1 hold-gate snap at cycle23 (u2=0.0061875, RF2 25.85% peak; -6.1204% hold jump at h0..h3) and stop without severance; peak improves only 0.03% and post-peak matching is not closer to fixed. A clean full run from the coarse/disc mesh with these settings would apply the max_d>=0.20 half-advance from cycle1 (donor max_d=0.3003), so it is a different pre-peak path, but the diagnostic provides no evidence that it would fix the matching defect; resolve the physical/numerical hold-snap mechanism first.",
    }
    comparison["assessment"] = assessment
    OUT_JSON.write_text(json.dumps(comparison, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    md = f"""# Case 1 POSTPEAK diagnostic comparison (job 1431513, Exit 0)

## 1. Resume
- `resume_from_accepted_cycle = {resume['resume_from_accepted_cycle']}`, donor `{resume['resume_donor_attempt_id']}`:
  u2 = {resume['resume_u2_mm']:.6f} mm, RF2 = {resume['resume_rf2_kN']:.6f} kN, max_d = {resume['resume_max_d_end']:.6f}.
- Original incremental peak cycle 12: u2 = {resume['original_peak_u2_mm']:.6f} mm, RF2 = {resume['original_peak_rf2_kN']:.6f} kN. Resumed before peak? **{resume['resumed_before_peak']}**.

## 2. Changed settings vs original `case1_v16`
- Load advance: base 7.5e-5 mm unchanged; `early_intervention` (max_d >= 0.20, scale 0.5) halves the next advance to **3.75e-5 mm** from resume (donor max_d 0.6164 >= 0.20).
- Damage trigger: early intervention trigger max_d >= 0.20 (donor causal cutoff trigger remains 0.30; max_d already saturated 1.0 from cycle 13).
- Rollback/hold: `snap_exception.enabled` false; `rollback.halve_on_step1_hold_breach` true; `resume_after_terminal_snap` false; `restart_last_accepted_on_resume` false; `allow_config_change_on_resume` true; `resume_from_accepted_cycle` 11; hold gate 5.0% unchanged; max halvings 3 unchanged; severance 5% peak unchanged; healing-zero unchanged.
- Other: max_cycles 40->120; iteration_cap 90->270; wall_budget_sec 39600->122400; `rf_tail_extension` added (target 0.05% peak, advance 3.75e-5 mm, 100 incs, settle 0.45).
- Disc radius: **unchanged R = 4*l0**; donor deck sha256 `8DB817EE...B551` unchanged; geometry/refinement identical. Settings are generic driver policy (same early-intervention family as Case 2 R3), not Case-1-specific tuning; only the resume index (11), cycle/wall budgets and tail target are run-level choices.

## 3. Steps, snaps, healing, elements, time
- Accepted new cycles: {len(new_acc)} (cycles 12-22); total accepted CYCLE_ATTEMPT rows in history {len(new_acc_all)} (c1..c22, including 11 inherited prefix rows c1..c11).
- Rejected new attempts: {len(new_rej)} (cycle 23, h0..h3, all `RF2_HOLD_JUMP_-6.1204PCT_OUTSIDE_PM5PCT`; end RF2 0.003632 kN = 0.482% peak; advances 3.75e-5, 1.875e-5, 9.375e-6, 4.6875e-6 mm). Accepted snap-exception count: {snapped_new}. Physical snap events: 1 (Step-1 hold invariant under halving -> STOPPED_PHYSICAL_SNAP_EVENT).
- d/h healing counts (new accepted+rejected): {heal_d} / {heal_h}.
- Final accepted element count: **{int(final_acc['elems'])}** (Q4 {int(final_acc['q4'])}, T3 {int(final_acc['t3'])}, nodes {int(final_acc['n_nodes'])}); final rejected attempt mesh {int(r23h0['elems'])} elements.
- Solver wall time new attempts total {solver_new_total:.1f} s (accepted {solver_new_acc:.1f} s, rejected {solver_new_rej:.1f} s); driver wall total {driver_new_total:.1f} s; PBS walltime {walltime_str} ({walltime_s} s), CPUT 03:24:54, Exit 0.

| accepted new cycle | attempt_id | u2 mm | RF2 kN | % peak | advance mm | elems | max_d | hold jump % | d/h heal |
|---|---|---|---|---|---|---|---|---|---|
""" + "\n".join(
        f"| {r['cycle']} | {r['attempt_id']} | {float(r['u2_end_mm']):.6f} | {float(r['rf2_end_kN']):.8f} | {float(r['rf2_pct_of_peak']):.3f} | {float(r['advance_mm']):.3g} | {int(r['elems'])} | {float(r['max_d_end']):.3f} | {float(r['rf2_hold_end_jump_pct']):+.4f} | {int(r['d_healing_count'])}/{int(r['h_healing_count'])} |"
        for r in new_acc
    ) + """

| rejected new attempt | attempt_id | advance mm | u2 end mm | RF2 end kN | hold jump % | rejection |
|---|---|---|---|---|---|---|
""" + "\n".join(
        f"| {r['cycle']} | {r['attempt_id']} (h{r['halving_level']}) | {float(r['advance_mm']):.4g} | {float(r['u2_end_mm']):.6f} | {float(r['rf2_end_kN']):.8f} | {float(r['rf2_hold_end_jump_pct']):+.4f} | {';'.join(r.get('rejection_reasons') or [])} |"
        for r in new_rej
    ) + "\n" + f"""

## 4. Peak
- Diagnostic: **RF2 = {pk['diagnostic']['rf2_kN']:.8f} kN at u2 = {pk['diagnostic']['u2_mm']:.6f} mm** (cycle 12).
- Original incremental: {pk['original_incremental']['rf2_kN']:.8f} kN at {pk['original_incremental']['u2_mm']:.6f} mm -> diagnostic {pk['diagnostic']['delta_vs_original_pct']:+.4f}% ({pk['diagnostic']['delta_vs_original_kN']:+.8f} kN).
- Fixed mesh: {pk['fixed']['rf2_kN']:.8f} kN at {pk['fixed']['u2_mm']:.10f} mm -> diagnostic is {pk['diagnostic']['delta_vs_fixed_pct']:+.3f}% ({pk['diagnostic']['pct_of_fixed_peak']:.3f}% of fixed peak).

## 5. Terminal
- Accepted terminal (cycle 22, {final_attempt_id}): u2 = {term['u2_mm']:.6f} mm, RF2 = {term['rf2_kN']:.8f} kN = **{term['pct_of_peak']:.4f}% of peak**. Complete fracture reached? **No** (`severance_achieved=false`; canonical 5% threshold not reached). Rejected cycle23 h0 endpoint reached RF2 0.003632 kN (0.482% peak) at u2 0.006225 but was rejected on hold gate.

## 6. Post-peak comparison (displacement at % of each curve's peak)
| curve | 75% u2 (mm) | 50% u2 (mm) | 25% u2 (mm) | 10% u2 (mm) | 5% u2 (mm) | full area from (0,0) (kN*mm) |
|---|---|---|---|---|---|---|
| fixed (1430160) | {fmt_cross(crossings['fixed']['75pct'])} | {fmt_cross(crossings['fixed']['50pct'])} | {fmt_cross(crossings['fixed']['25pct'])} | {fmt_cross(crossings['fixed']['10pct'])} | {fmt_cross(crossings['fixed']['5pct'])} | {areas['fixed_full_from_origin_kNmm']:.6f} |
| original incremental (1431138) | {fmt_cross(crossings['original']['75pct'])} | {fmt_cross(crossings['original']['50pct'])} | {fmt_cross(crossings['original']['25pct'])} | {fmt_cross(crossings['original']['10pct'])} | {fmt_cross(crossings['original']['5pct'])} | {areas['original_1431138_from_origin_kNmm']:.6f} |
| diagnostic (1431513, accepted) | {fmt_cross(crossings['diagnostic']['75pct'])} | {fmt_cross(crossings['diagnostic']['50pct'])} | {fmt_cross(crossings['diagnostic']['25pct'])} | {fmt_cross(crossings['diagnostic']['10pct'])} | {fmt_cross(crossings['diagnostic']['5pct'])} | {areas['diagnostic_from_origin_kNmm']:.6f} |

- Fixed 25/10/5% crossings occur during the Step-1 zero-u2 hold plateau at u2=0.0086 mm (inc450..500); 50% and 75% crossings precede it on the descending branch.
- Diagnostic indicative crossings using rejected c23 h0 endpoint (not accepted): 25% {diag_indicative['25pct']['u2_mm'] if diag_indicative['25pct'] else 'n/a'}, 10% {diag_indicative['10pct']['u2_mm'] if diag_indicative['10pct'] else 'n/a'}, 5% {diag_indicative['5pct']['u2_mm'] if diag_indicative['5pct'] else 'n/a'} mm.
- Common-u2 area up to {common_area['u_max_mm']:.6f} mm: diagnostic {common_area['diagnostic']:.6f}, original {common_area['original']:.6f}, fixed {common_area['fixed']:.6f} kN*mm; diagnostic/fixed = {common_area['ratio_diagnostic_over_fixed']:.4f}, original/fixed = {common_area['ratio_original_over_fixed']:.4f}, diagnostic/original = {common_area['ratio_diagnostic_over_original']:.4f}.
- Largest drops: fixed consecutive printed row {drops['fixed']['largest_consecutive_printed_row']['drop_kN']:.6f} kN ({drops['fixed']['largest_consecutive_printed_row']['pct_of_peak']:.2f}% peak) at constant u2=0.0086 mm, with hold-plateau total {drops['fixed']['hold_plateau_total_drop']['drop_kN']:.6f} kN ({drops['fixed']['hold_plateau_total_drop']['pct_of_peak']:.2f}% peak) across {drops['fixed']['hold_plateau_total_drop']['printed_states']} printed states; original accepted {drops['original']['largest_accepted_cycle_endpoint']['drop_kN']:.6f} kN ({drops['original']['largest_accepted_cycle_endpoint']['pct_of_peak']:.2f}% peak, c20->c21); diagnostic accepted {drops['diagnostic_accepted']['largest_accepted_cycle_endpoint']['drop_kN']:.6f} kN ({drops['diagnostic_accepted']['largest_accepted_cycle_endpoint']['pct_of_peak']:.2f}% peak, c21->c22); diagnostic rejected c23 h0 donor->end {drops['diagnostic_including_rejected_c23_h0']['donor_c22_to_rejected_end']['drop_kN']:.6f} kN ({drops['diagnostic_including_rejected_c23_h0']['donor_c22_to_rejected_end']['pct_of_peak']:.2f}% peak).
- Energy residual (exact donor curve): diagnostic peak {peak_row_new['energy_residual_pct_W']:.3f}% W, accepted terminal {term_row_new['energy_residual_pct_W']:.3f}% W, rejected c23 h0 estimate {rej_residual['energy_residual_est_pct_W']:.3f}% W; original peak {peak_row_orig['energy_residual_pct_W']:.3f}% W, terminal {term_row_orig['energy_residual_pct_W']:.3f}% W; fixed receiver-formula peak +0.118% W, terminal +5.607% W.

## 7-8. Artifacts
- Overlay: `{comparison['artifacts']['overlay_png']['path']}` (sha256 {comparison['artifacts']['overlay_png']['sha256']})
- Final mesh-only: `{comparison['artifacts']['final_mesh_only_png']['path']}` (sha256 {comparison['artifacts']['final_mesh_only_png']['sha256']})
- Final damage-only: `{comparison['artifacts']['final_damage_only_png']['path']}` (sha256 {comparison['artifacts']['final_damage_only_png']['sha256']})
- RF-u CSV from (0,0): `{comparison['artifacts']['rf_u_csv']['path']}` (sha256 {comparison['artifacts']['rf_u_csv']['sha256']})

## 10. Assessment
- Peak matching vs original: **slightly improved** (+0.0295%), vs fixed: **still ~5.03% below**.
- Post-peak matching: **worsened / clearly mismatched**. At 75% and 50% peak the diagnostic falls at smaller u2 than original incremental and far earlier than fixed; the accepted curve ends at 25.85% peak with no complete fracture, and strict rollback stops at the invariant Step-1 hold snap.
- A clean full Case 1 run from the initial coarse/disc mesh using the same generic settings is **not justified** by this evidence: it would only repeat the same deterministic pre-peak path (with early intervention active from cycle 1 since donor max_d=0.3003 >= 0.20) and encounter the same class of Step-1 hold snap; the matching defect (peak ~5% low and premature loss of load capacity vs fixed) remains unresolved. No new PBS job was submitted; thesis results are not replaced.
"""
    OUT_MD.write_text(md, encoding="utf-8")
    print(json.dumps({"peak": comparison["peak"], "terminal": comparison["terminal"],
                      "common_area": common_area, "crossings": crossings,
                      "drops": drops, "solver_total": solver_new_total, "walltime_s": walltime_s}, indent=2))


if __name__ == "__main__":
    main()
