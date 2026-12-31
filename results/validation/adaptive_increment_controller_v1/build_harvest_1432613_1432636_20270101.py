import csv
import gzip
import hashlib
import json
import re
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Rectangle
from PIL import Image

REPO = Path(r"D:\Master thesis\autonomous-driver-v1")
BASE = REPO / "results/validation/adaptive_increment_controller_v1"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def qfield(text: str, name: str):
    m = re.search(r"^\s*" + re.escape(name) + r"\s*=\s*(.+)$", text, re.M)
    return m.group(1).strip() if m else None


def render_pair(snap: dict, cfg: dict, out_dir: Path, prefix: str, title: str, sub1: str, sub2: str, red_flag: bool = False):
    geom = cfg["geometry"]
    pb = geom.get("plate_bounds", [0, 1, 0, 1])
    holes = [(float(v["x"]), float(v["y"]), float(v["r"])) for v in (geom.get("voids") or [])]
    if not holes and geom.get("hole_center") is not None:
        holes = [(float(geom["hole_center"][0]), float(geom["hole_center"][1]), float(geom["hole_radius"]))]
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in snap["nodes"]}
    quads = {int(q[0]): [int(x) for x in q[1:]] for q in snap["quads"]}
    tris = {int(t[0]): [int(x) for x in t[1:]] for t in snap["tris"]}
    de = {int(e[0]): max(0.0, min(1.0, float(e[1]))) for e in snap["d_elem"]}
    edges = set()
    for cc in list(quads.values()) + list(tris.values()):
        m = len(cc)
        for k in range(m):
            a, b = cc[k], cc[(k + 1) % m]
            edges.add((a, b) if a < b else (b, a))
    polys = [[nodes[n] for n in cc] for cc in list(quads.values()) + list(tris.values())]
    dvals = np.asarray([de.get(eid, 0.0) for eid in list(quads) + list(tris)], dtype=float)
    w, h = float(pb[1]) - float(pb[0]), float(pb[3]) - float(pb[2])
    imgs = []
    for kind in ("mesh_only", "damage_only"):
        fig = Figure(figsize=(13.8, 15.0) if h / w > 1.3 else (14.4, 11.6), dpi=125, facecolor="white")
        canvas = FigureCanvasAgg(fig)
        hdr_col = "#b30000" if red_flag else "#0b5c2b"
        l1 = f"{title} — {'MESH ONLY' if kind == 'mesh_only' else 'DAMAGE ONLY'}"
        fig.text(0.5, 0.972, l1, ha="center", va="center", fontsize=12.6, fontweight="bold", color=hdr_col)
        fig.text(0.5, 0.943, sub1, ha="center", va="center", fontsize=9.1)
        fig.text(0.5, 0.916, sub2, ha="center", va="center", fontsize=8.6, color=("#b30000" if red_flag else "#333333"), fontweight=("bold" if red_flag else "normal"))
        axrect = [0.20, 0.08, 0.46, 0.80] if h / w > 1.3 else [0.15, 0.09, 0.62, 0.79]
        ax = fig.add_axes(axrect)
        ax.set_xlim(float(pb[0]), float(pb[1]))
        ax.set_ylim(float(pb[2]), float(pb[3]))
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("x (mm)")
        ax.set_ylabel("y (mm)")
        ax.set_title("MESH ONLY" if kind == "mesh_only" else "DAMAGE ONLY (inferno 0–1)", fontsize=12, color=hdr_col)
        if kind == "mesh_only":
            ax.add_collection(LineCollection([[nodes[a], nodes[b]] for a, b in edges], colors="#202020", linewidths=0.09, antialiased=False))
            for hx, hy, hr in holes:
                ax.add_patch(Circle((hx, hy), hr, fill=False, edgecolor="#1f77b4", linewidth=1.2, ls="--"))
        else:
            pc = PolyCollection(polys, array=dvals, cmap="inferno", norm=Normalize(0.0, 1.0), edgecolors="none", linewidths=0, antialiased=False)
            ax.add_collection(pc)
            for hx, hy, hr in holes:
                ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="none"))
            cax = fig.add_axes([0.70 if h / w > 1.3 else 0.82, axrect[1], 0.016, axrect[3]])
            cb = fig.colorbar(pc, cax=cax)
            cb.set_ticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
            cb.set_label("Phase-field damage d (inferno 0–1)")
        outp = out_dir / f"{prefix}_{kind}.png"
        canvas.draw()
        Image.fromarray(np.asarray(canvas.buffer_rgba())[:, :, :3]).save(outp)
        imgs.append({"kind": kind, "path": str(outp.relative_to(REPO)).replace("\\", "/"), "sha256": sha256(outp)})
        print("WROTE", outp.name, outp.stat().st_size, "bytes")
    return imgs


def load_curve_from_donor_and_attempts(h_dir: Path, hist_rows: list):
    donor = next((r for r in hist_rows if r.get("kind") == "COARSE_DONOR"), None)
    cutoff = int(donor.get("cutoff_inc") or 0) if donor else 0
    dr = json.load(gzip.open(h_dir / "donor/coarse_donor/odb_extract.json.gz", "rt", encoding="utf-8"))
    meta = []
    cur = []
    for fr in dr.get("steps", [])[0].get("frames", []):
        inc = int(fr.get("increment", 0))
        if inc > cutoff:
            continue
        u = float(fr["rp_u"]["999999"][1])
        rf = 0.0 if inc == 0 else float(fr["rp_rf"]["999999"][1])
        cur.append((u, rf))
        sd = re.sub(r"\D", "", str(fr.get("step") or "1"))
        meta.append({"series": "current", "cycle": 0, "attempt_id": "coarse_donor", "step": int(sd or 1), "increment": inc, "u2_mm": u, "rf2_kN": rf})
    acc = sorted([r for r in hist_rows if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted")], key=lambda x: int(x["cycle"]))
    for r in acc:
        aid = r["attempt_id"]
        rfp = h_dir / "attempts" / aid / "rf_u_increments.csv"
        if not rfp.exists():
            print("WARN missing rf_u_increments.csv:", rfp)
            continue
        with rfp.open(encoding="utf-8") as fh:
            for rr in csv.DictReader(fh):
                u = float(rr["u2_mm"])
                rf = float(rr["rf2_kN"])
                cur.append((u, rf))
                meta.append({"series": "current", "cycle": int(r["cycle"]), "attempt_id": aid, "step": int(rr["step"]), "increment": int(rr["increment"]), "u2_mm": u, "rf2_kN": rf})
    return cur, meta, acc


def load_fixed_csv(p: Path):
    rows = list(csv.DictReader(p.open(encoding="utf-8")))
    uk = next(k for k in ("u2_mm", "u2_end_mm") if k in rows[0])
    fk = next(k for k in ("rf2_kN", "rf2_kn", "rf2_end_kN") if k in rows[0])
    return [(float(r[uk]), float(r[fk])) for r in rows]


def plot_overlay(outp: Path, title: str, subtitle: str, cur_label: str, fixed_label: str, cur: list, meta: list, fixed: list, panel_lines: list, red_flag: bool = False):
    fig = Figure(figsize=(17.2, 10.8), dpi=140, facecolor="white")
    canvas = FigureCanvasAgg(fig)
    fig.text(0.5, 0.972, title, ha="center", va="center", fontsize=13.8, fontweight="bold")
    fig.text(0.5, 0.947, subtitle, ha="center", va="center", fontsize=9.3, color="#333333")
    ax = fig.add_axes([0.06, 0.105, 0.585, 0.785])
    col_cur = "#d62728" if red_flag else "#1f77b4"
    ax.plot([p[0] for p in fixed], [p[1] for p in fixed], color="#111111", lw=1.35, label=f"{fixed_label} ({len(fixed):,} pts)", zorder=2)
    ax.plot([p[0] for p in cur], [p[1] for p in cur], color=col_cur, lw=1.6, label=f"{cur_label} ({len(cur):,} pts)", zorder=3)
    fpidx = max(range(len(fixed)), key=lambda i: fixed[i][1])
    cpidx = max(range(len(cur)), key=lambda i: cur[i][1])
    fpeak, fterm = fixed[fpidx], fixed[-1]
    cpeak, cpm, cterm = cur[cpidx], meta[cpidx], cur[-1]
    ax.scatter([fpeak[0]], [fpeak[1]], marker="o", s=80, facecolor="#111111", edgecolor="white", zorder=6)
    ax.scatter([fterm[0]], [fterm[1]], marker="X", s=100, color="#111111", zorder=6)
    ax.scatter([cpeak[0]], [cpeak[1]], marker="o", s=85, facecolor=col_cur, edgecolor="white", zorder=7)
    ax.scatter([cterm[0]], [cterm[1]], marker="X", s=105, color=col_cur, zorder=7)
    if red_flag:
        ax.annotate(f"Current peak c{cpm['cycle']} s{cpm['step']} i{cpm['increment']}\n{cpeak[1]:.7g} kN", xy=cpeak, xytext=(-18, 22), ha="right", textcoords="offset points", fontsize=7.9, color=col_cur, arrowprops=dict(arrowstyle="->", color=col_cur, lw=0.9))
        ax.annotate(f"Fixed peak\n{fpeak[1]:.7g} kN", xy=fpeak, xytext=(28, 12), ha="left", textcoords="offset points", fontsize=7.9, color="#111111", arrowprops=dict(arrowstyle="->", color="#111111", lw=0.9))
        ax.annotate(f"Current end\n{cterm[1]:.6g} kN", xy=cterm, xytext=(18, -18), ha="left", textcoords="offset points", fontsize=7.8, color=col_cur, arrowprops=dict(arrowstyle="->", color=col_cur, lw=0.9))
    else:
        ax.annotate(f"Current peak c{cpm['cycle']} s{cpm['step']} i{cpm['increment']}\n{cpeak[1]:.7g} kN", xy=cpeak, xytext=(-18, 22), ha="right", textcoords="offset points", fontsize=7.9, color=col_cur, arrowprops=dict(arrowstyle="->", color=col_cur, lw=0.9))
        ax.annotate(f"Fixed peak\n{fpeak[1]:.7g} kN", xy=fpeak, xytext=(18, -32), ha="left", textcoords="offset points", fontsize=7.9, color="#111111", arrowprops=dict(arrowstyle="->", color="#111111", lw=0.9))
        ax.annotate(f"Current end\n{cterm[1]:.6g} kN", xy=cterm, xytext=(-12, 26), ha="right", textcoords="offset points", fontsize=7.8, color=col_cur, arrowprops=dict(arrowstyle="->", color=col_cur, lw=0.9))
    ax.annotate(f"Fixed end\n{fterm[1]:.6g} kN", xy=fterm, xytext=(-12, -28), ha="right", textcoords="offset points", fontsize=7.8, color="#111111", arrowprops=dict(arrowstyle="->", color="#111111", lw=0.9))
    xmax = max(max(p[0] for p in cur), max(p[0] for p in fixed)) * 1.06
    ymax = max(max(p[1] for p in cur), max(p[1] for p in fixed)) * 1.22
    ax.set_xlim(0.0, xmax)
    ax.set_ylim(0.0, ymax)
    ax.grid(True, color="#d0d0d0", ls=":", lw=0.65, alpha=0.85)
    ax.set_xlabel("Prescribed displacement u2 (mm)", fontsize=11)
    ax.set_ylabel("Reaction force RF2 (kN)", fontsize=11)
    ax.legend(loc="upper right", fontsize=8.3, framealpha=0.94)
    info = fig.add_axes([0.665, 0.055, 0.325, 0.845])
    info.axis("off")
    info.set_xlim(0, 1)
    info.set_ylim(0, 1)
    info.add_patch(Rectangle((0, 0), 1, 1, facecolor="#f7f7f7", edgecolor="#888888", lw=1.1, zorder=0))
    y = 0.955
    for txt, fs, fw, col in panel_lines:
        if txt:
            for sub in (textwrap.wrap(txt, width=65) or [""]):
                info.text(0.03, y, sub, ha="left", va="top", fontsize=fs, fontweight=fw, color=col)
                y -= (fs + 1.4) / 380.0
        else:
            y -= 0.018
    canvas.draw()
    Image.fromarray(np.asarray(canvas.buffer_rgba())[:, :, :3]).save(outp)
    print("WROTE", outp.name, outp.stat().st_size, "bytes")
    return cpeak, cpm, cterm, fpeak, fterm


def build_1432613():
    H = BASE / "harvest_1432613_final_20270101"
    rs = json.loads((H / "run_summary.json").read_text(encoding="utf-8"))
    cp = json.loads((H / "checkpoint.json").read_text(encoding="utf-8"))
    hist = json.loads((H / "full_history.json").read_text(encoding="utf-8"))["rows"]
    cost = json.loads((H / "cost_accounting.json").read_text(encoding="utf-8"))["totals"]
    cb = json.loads((H / "cycle_cost_breakdown.json").read_text(encoding="utf-8"))["totals"]
    bak_hist = json.loads((H / "pre_resume_backups/cycle09_20261231T114137Z/full_history.json").read_text(encoding="utf-8"))["rows"]
    cfg_raw = json.loads((H / "config_snapshot.json").read_text(encoding="utf-8"))
    cfg = cfg_raw.get("config", cfg_raw)
    snap = json.loads((H / "attempts/cycle21_att04_h0_r1/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
    pm = json.loads((H / "attempts/cycle21_att04_h0_r1/prepare_meta.json").read_text(encoding="utf-8"))
    qtxt = (H / "pbs_qstat_x_f_1432613.txt").read_text(encoding="utf-8", errors="ignore")

    cur, meta, acc = load_curve_from_donor_and_attempts(H, hist)
    fixed_csv = BASE / "c3_final_harvest_20261226/C3_FIXED_1431457_FINAL_RF_u_FROM_ZERO_20261226.csv"
    fixed = load_fixed_csv(fixed_csv)

    # Combined raw CSV
    csvp = H / "C3_REDUCED_1432613_FINAL_RF_u_VS_FIXED_FROM_ZERO_20270101.csv"
    with csvp.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["series", "cycle", "attempt_id", "step", "increment", "u2_mm", "rf2_kN", "point_index"])
        for i, m in enumerate(meta):
            w.writerow([m["series"], m["cycle"], m["attempt_id"], m["step"], m["increment"], f"{m['u2_mm']:.12g}", f"{m['rf2_kN']:.12g}", i])
        for i, (u, rf) in enumerate(fixed):
            w.writerow(["fixed_1431457", "", "", "", "", f"{u:.12g}", f"{rf:.12g}", i])

    # Pre-resume overwritten R1 c10 rows
    overwritten_rows = bak_hist[38:]
    ov_solve = sum(float(r.get("solver_wall_sec") or 0.0) for r in overwritten_rows)
    ov_drv = sum(float(r.get("driver_wall_sec") or 0.0) for r in overwritten_rows)
    ov_pre = sum(float(r.get("preprocessing_wall_sec") or 0.0) for r in overwritten_rows)
    ov_post = sum(float(r.get("postprocess_wall_sec") or 0.0) for r in overwritten_rows)
    ov_inc = sum(int(r.get("increments") or 0) for r in overwritten_rows)
    ov_iter = sum(int(r.get("iterations") or 0) for r in overwritten_rows)

    rej_rows = [r for r in hist if r.get("kind") == "CYCLE_ATTEMPT" and not r.get("accepted")]
    true_rej_solve = sum(float(r.get("solver_wall_sec") or 0.0) for r in rej_rows)
    true_rej_drv = sum(float(r.get("driver_wall_sec") or 0.0) for r in rej_rows)
    active_solve = float(cost["total_solver_wall_sec_incl_rejected"])
    active_drv = float(cost["total_driver_wall_sec"])
    lineage_solve = active_solve + ov_solve
    lineage_drv = active_drv + ov_drv
    lineage_rej_solve = true_rej_solve + ov_solve
    lineage_rej_drv = true_rej_drv + ov_drv

    fixed_peak = 4.820729
    own_peak = max(p[1] for p in cur)
    peak_err = 100.0 * (own_peak - fixed_peak) / fixed_peak
    endpoint_peak = max(float(r["rf2_end_kN"]) for r in acc)
    endpoint_peak_err = 100.0 * (endpoint_peak - fixed_peak) / fixed_peak
    la = acc[-1]
    term_rf2 = float(la["rf2_end_kN"])
    term_u2 = float(la["u2_end_mm"])
    term_pct = 100.0 * term_rf2 / own_peak
    term_pct_ep = 100.0 * term_rf2 / endpoint_peak
    n_elems = len(snap["quads"]) + len(snap["tris"])
    zones = ((pm.get("refinement") or {}).get("reduced_refinement") or {}).get("zone_elem_counts") or {}
    bud = (pm.get("refinement") or {}).get("element_budget") or {}

    panel = [
        ("CASE 3 FINAL SEVERANCE HARVEST", 11.2, "bold", "#0b5c2b"),
        ("Job 1432613 (reduced Case 3 cont., R1->C9CONT_C1)", 9.2, "bold", "#0b5c2b"),
        ("• Status: COMPLETED_SEVERANCE (Exit 0, PBS wall 08:46:32)", 8.5, "bold", "#0b5c2b"),
        ("• Reason: RF2_TERMINAL_LE_SEVERANCE_FRACTION_OF_PEAK", 8.3, "normal", "#111111"),
        (f"• True complete peak: {own_peak:.7f} kN ({peak_err:+.4f}% vs fixed)", 8.4, "bold", "#b30000"),
        (f"• Endpoint/retained peak: {endpoint_peak:.7f} kN ({endpoint_peak_err:+.4f}% vs fixed)", 8.3, "normal", "#0b5c2b"),
        (f"• Terminal: c21_att04_h0_r1, u2={term_u2:.8f} mm, RF2={term_rf2:.8g} kN", 8.3, "normal", "#111111"),
        (f"• Terminal %: {term_pct:.4f}% complete / {term_pct_ep:.4f}% retained peak", 8.3, "normal", "#111111"),
        (f"• Final elems: {n_elems:,} ({len(snap['quads']):,} Q4 / {len(snap['tris']):,} T3) vs 152,876 fixed", 8.4, "normal", "#111111"),
        ("• Tip: (65.0, 50.0) mm — right-edge exit; 3/3 holes untouched", 8.3, "normal", "#111111"),
        ("• Healing: d=0, h=0 across all 63 active rows; 0 cutbacks", 8.3, "normal", "#111111"),
        ("• Snaps: 6 doc-snap + 4 snap-exc accepts; 7 gate-breach rejects", 8.2, "normal", "#111111"),
        ("", 4, "normal", "#111111"),
        ("Full lineage cost (67 att = 63 active + 4 overwritten R1 c10):", 8.7, "bold", "#111111"),
        (f"• Driver wall: {lineage_drv:,.3f} s = {lineage_drv/3600:.4f} h", 8.4, "normal", "#111111"),
        (f"• Solver wall: {lineage_solve:,.3f} s = {lineage_solve/3600:.4f} h", 8.4, "normal", "#111111"),
        (f"• True rejected (45 att): {lineage_rej_solve:,.3f} s solve ({100*lineage_rej_solve/lineage_solve:.2f}%)", 8.3, "normal", "#111111"),
        (f"• True rejected driver: {lineage_rej_drv:,.3f} s ({100*lineage_rej_drv/lineage_drv:.2f}%)", 8.3, "normal", "#111111"),
        ("", 4, "normal", "#111111"),
        ("Fixed reference: Job 1431457, 152,876 el, peak 4.820729 kN", 8.7, "bold", "#111111"),
        (f"Element reduction: {152876/n_elems:.2f}x fewer elements than fixed ref", 8.5, "normal", "#111111"),
        ("Raw unsmoothed increments from (0,0); snap drops preserved.", 8.0, "normal", "#333333"),
    ]
    ovp = H / "C3_REDUCED_1432613_FINAL_RF_u_VS_FIXED_OVERLAY_20270101.png"
    cpeak, cpm, cterm, fpeak, fterm = plot_overlay(
        ovp,
        "CASE 3 RF2 vs u2 — Reduced Adaptive 1432613 FINAL (SEVERED) vs Fixed 1431457 (152,876 el)",
        "Complete raw solver increment traces from (0,0), unsmoothed; real snap drops preserved; rejected attempts excluded from curve, rejected cost included",
        "Reduced Case 3 1432613 (21 acc cycles)",
        "Fixed Case 3 1431457 (152,876 el)",
        cur, meta, fixed, panel, red_flag=False
    )

    imgs = render_pair(
        snap, cfg, H,
        "C3_REDUCED_1432613_FINAL_CYCLE21_ATT04_ACCEPTED",
        "Job 1432613 Reduced Case 3 — FINAL SEVERED Cycle 21 Attempt 4 h0 r1",
        f"u2 {term_u2:.8f} mm · RF2 {term_rf2:.8g} kN = {term_pct:.4f}% peak {own_peak:.7f} kN ({peak_err:+.4f}% vs fixed 4.820729) · {n_elems:,} elems (3.91x < fixed)",
        "COMPLETED_SEVERANCE (Exit 0) · tip (65.0, 50.0) right-edge exit · 3/3 holes untouched · healing 0/0 · snap-exc -9.3543% · 2 zones [5997, 4058]",
        red_flag=False
    )

    report = {
        "schema": "HARVEST_1432613_CASE3_REDUCED_FINAL_20270101_V1",
        "date": "2027-01-01",
        "job_id": "1432613.mmaster02",
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1_C9CONT_C1",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_reduced_fresh_r1_lq64_entryq",
        "pbs": {
            "state": qfield(qtxt, "job_state"),
            "exit_status": qfield(qtxt, "Exit_status"),
            "walltime": qfield(qtxt, "resources_used.walltime"),
            "cput": qfield(qtxt, "resources_used.cput"),
            "mem": qfield(qtxt, "resources_used.mem"),
            "exec_host": qfield(qtxt, "exec_host"),
            "session_id": qfield(qtxt, "session_id"),
            "obittime": qfield(qtxt, "obittime"),
        },
        "driver": {
            "status": rs.get("status"),
            "termination_reason": rs.get("termination_reason"),
            "severance_achieved": True,
            "severance_threshold_kN": rs.get("severance_threshold_kN"),
            "accepted_cycles": len(acc),
            "active_history_rows": len(hist),
            "overwritten_R1_c10_rows": len(overwritten_rows),
            "total_lineage_attempts": len(hist) + len(overwritten_rows),
            "run_summary_last_accepted_cycle_note": f"run_summary.last_accepted_cycle={rs.get('last_accepted_cycle')} filters status==ACCEPTED only; actual final accepted is c21_att04_h0_r1 (ACCEPTED_SNAP_EXCEPTION)",
        },
        "peaks": {
            "fixed_ref_1431457_kN": fixed_peak,
            "complete_accepted_solver_peak_kN": own_peak,
            "peak_cycle": int(cpm["cycle"]),
            "peak_attempt_id": cpm["attempt_id"],
            "peak_step": int(cpm["step"]),
            "peak_increment": int(cpm["increment"]),
            "peak_u2_mm": cpeak[0],
            "peak_error_abs_kN": own_peak - fixed_peak,
            "peak_error_pct": peak_err,
            "endpoint_retained_peak_kN": endpoint_peak,
            "endpoint_retained_peak_error_pct": endpoint_peak_err,
            "terminal_u2_mm": term_u2,
            "terminal_rf2_kN": term_rf2,
            "terminal_pct_of_complete_peak": term_pct,
            "terminal_pct_of_retained_peak": term_pct_ep,
        },
        "geometry_and_zones": {
            "final_elems": n_elems,
            "q4": len(snap["quads"]),
            "t3": len(snap["tris"]),
            "nodes": len(snap["nodes"]),
            "fixed_ref_elems": 152876,
            "element_reduction_factor": round(152876 / n_elems, 4),
            "tip_xy_mm": snap.get("tip_xy_mm"),
            "right_edge_exit": True,
            "holes_untouched": True,
            "damage_zones_count": 2,
            "damage_zone_sizes": [5997, 4058],
            "outside_refined": 0,
            "zone_elem_counts": zones,
            "element_budget": bud,
        },
        "healing_and_snaps": {
            "d_healing_count_all_63": 0,
            "h_healing_count_all_63": 0,
            "min_dh": 0.0,
            "accepted_documented_snap_count": sum(1 for r in hist if r.get("status") == "ACCEPTED_DOCUMENTED_SNAP"),
            "accepted_snap_exception_count": sum(1 for r in hist if r.get("status") == "ACCEPTED_SNAP_EXCEPTION"),
            "rejected_gate_breach_count": sum(1 for r in hist if r.get("status") == "REJECTED_GATE_BREACH"),
            "rejected_coverage_guard_count": sum(1 for r in hist if r.get("status") == "REJECTED_COVERAGE_GUARD"),
            "final_cycle21_snap_hold_rf2_pct": la.get("rf2_hold_end_jump_pct"),
        },
        "cost": {
            "active_63_driver_wall_sec": active_drv,
            "active_63_solver_wall_sec": active_solve,
            "active_63_true_rejected_solver_sec": true_rej_solve,
            "active_63_true_rejected_driver_sec": true_rej_drv,
            "active_63_cycle_cost_breakdown_totals": cb,
            "overwritten_R1_c10_4_rows": {
                "driver_sec": ov_drv, "solver_sec": ov_solve, "pre_sec": ov_pre,
                "post_sec": ov_post, "increments": ov_inc, "iterations": ov_iter,
            },
            "full_lineage_67_driver_wall_sec": lineage_drv,
            "full_lineage_67_driver_wall_h": lineage_drv / 3600.0,
            "full_lineage_67_solver_wall_sec": lineage_solve,
            "full_lineage_67_solver_wall_h": lineage_solve / 3600.0,
            "full_lineage_67_true_rejected_count": len(rej_rows) + len(overwritten_rows),
            "full_lineage_67_true_rejected_solver_sec": lineage_rej_solve,
            "full_lineage_67_true_rejected_solver_share_pct": 100.0 * lineage_rej_solve / lineage_solve,
            "full_lineage_67_true_rejected_driver_sec": lineage_rej_drv,
            "full_lineage_67_true_rejected_driver_share_pct": 100.0 * lineage_rej_drv / lineage_drv,
        },
        "artifacts": {
            "combined_raw_csv": str(csvp.relative_to(REPO)).replace("\\", "/"),
            "combined_raw_csv_sha256": sha256(csvp),
            "overlay_png": str(ovp.relative_to(REPO)).replace("\\", "/"),
            "overlay_png_sha256": sha256(ovp),
            "images": imgs,
        },
    }
    rp = H / "HARVEST_1432613_REPORT_20270101.json"
    rp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("WROTE", rp.name, "peak_err=", f"{peak_err:+.4f}%", "term_pct=", f"{term_pct:.4f}%", "elems=", n_elems, "cur_pts=", len(cur))


def build_1432636():
    H = BASE / "harvest_1432636_final_20270101"
    cp = json.loads((H / "checkpoint.json").read_text(encoding="utf-8"))
    hist = json.loads((H / "full_history.json").read_text(encoding="utf-8"))["rows"]
    cost = json.loads((H / "cost_accounting.json").read_text(encoding="utf-8"))["totals"]
    cb = json.loads((H / "cycle_cost_breakdown.json").read_text(encoding="utf-8"))["totals"]
    cfg_raw = json.loads((H / "config_snapshot.json").read_text(encoding="utf-8"))
    cfg = cfg_raw.get("config", cfg_raw)
    snap = json.loads((H / "attempts/cycle04_att02_h0/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
    pm = json.loads((H / "attempts/cycle04_att02_h0/prepare_meta.json").read_text(encoding="utf-8"))
    qtxt = (H / "pbs_qstat_x_f_1432636.txt").read_text(encoding="utf-8", errors="ignore")
    pbs_log = (H / "submit_PK_AUTODRV_C2_PREDICTIVE_V4_GENERALISED_R1.log").read_text(encoding="utf-8", errors="ignore")

    cur, meta, acc = load_curve_from_donor_and_attempts(H, hist)
    fixed_csv = BASE / "c2_r3_1431591_harvest_20261227/evidence/clean_fixed_1431472_rf_u.csv"
    fixed = load_fixed_csv(fixed_csv)

    csvp = H / "C2_GENV4_1432636_FINAL_RF_u_VS_FIXED_FROM_ZERO_20270101.csv"
    with csvp.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["series", "cycle", "attempt_id", "step", "increment", "u2_mm", "rf2_kN", "point_index"])
        for i, m in enumerate(meta):
            w.writerow([m["series"], m["cycle"], m["attempt_id"], m["step"], m["increment"], f"{m['u2_mm']:.12g}", f"{m['rf2_kN']:.12g}", i])
        for i, (u, rf) in enumerate(fixed):
            w.writerow(["fixed_1431472", "", "", "", "", f"{u:.12g}", f"{rf:.12g}", i])

    fixed_peak = 0.54471624
    own_peak = max(p[1] for p in cur)
    peak_err = 100.0 * (own_peak - fixed_peak) / fixed_peak
    endpoint_peak = max(float(r["rf2_end_kN"]) for r in acc)
    endpoint_peak_err = 100.0 * (endpoint_peak - fixed_peak) / fixed_peak
    la = acc[-1]
    term_rf2 = float(la["rf2_end_kN"])
    term_u2 = float(la["u2_end_mm"])
    term_pct = 100.0 * term_rf2 / own_peak
    term_pct_ep = 100.0 * term_rf2 / endpoint_peak
    n_elems = len(snap["quads"]) + len(snap["tris"])
    zones = ((pm.get("refinement") or {}).get("reduced_refinement") or {}).get("zone_elem_counts") or {}
    bud = (pm.get("refinement") or {}).get("element_budget") or {}
    rej_rows = [r for r in hist if r.get("kind") == "CYCLE_ATTEMPT" and not r.get("accepted")]
    rej_solve = float(cost["rejected_solver_wall_sec"])
    solve_total = float(cost["total_solver_wall_sec_incl_rejected"])
    drv_total = float(cost["total_driver_wall_sec"])

    panel = [
        ("CASE 2 GEN-V4 STOPPED HARVEST (EXIT 1)", 11.0, "bold", "#b30000"),
        ("Job 1432636 (PK_AUTODRV_C2_PREDICTIVE_V4_GENERALISED_R1)", 9.0, "bold", "#b30000"),
        ("• PBS: F, Exit_status=1, wall 01:29:18 (UNSEVERED SOFTWARE BUG)", 8.4, "bold", "#b30000"),
        ("• Traceback: autonomous_driver_v1.py:1949 NameError 'l0'", 8.3, "normal", "#111111"),
        ("  triggered when tip_to_hole_rim 0.0404 <= 6*l0 (0.045 mm)", 8.1, "normal", "#333333"),
        (f"• True complete peak: {own_peak:.8f} kN ({peak_err:+.4f}% vs fixed)", 8.4, "bold", "#0b5c2b"),
        (f"• Endpoint/retained peak: {endpoint_peak:.8f} kN ({endpoint_peak_err:+.4f}% vs fixed)", 8.2, "normal", "#111111"),
        (f"• Terminal accepted: c4_att02_h0, u2={term_u2:.8f} mm, RF2={term_rf2:.8g} kN", 8.3, "normal", "#111111"),
        (f"• Terminal %: {term_pct:.4f}% complete / {term_pct_ep:.4f}% retained peak", 8.2, "normal", "#111111"),
        (f"• Final elems: {n_elems:,} ({len(snap['quads']):,} Q4 / {len(snap['tris']):,} T3) · 0 ties", 8.3, "normal", "#111111"),
        ("• Healing: d=0, h=0 all 7 rows; snaps: 0; cutbacks: 0", 8.3, "normal", "#111111"),
        ("• Tip (0.5767, 0.5302) mm; rim 0.0404 mm; hole untouched", 8.3, "normal", "#111111"),
        ("", 4, "normal", "#111111"),
        ("Cost (7 rows: 1 donor + 4 acc + 2 rej coverage guard):", 8.7, "bold", "#111111"),
        (f"• Driver wall: {drv_total:,.3f} s = {drv_total/60:.2f} min", 8.4, "normal", "#111111"),
        (f"• Solver wall: {solve_total:,.3f} s = {solve_total/60:.2f} min ({100*solve_total/drv_total:.2f}%)", 8.4, "normal", "#111111"),
        (f"• Rejected solve (2 att): {rej_solve:,.3f} s ({100*rej_solve/solve_total:.2f}% solver)", 8.3, "normal", "#111111"),
        ("• Early-abort feed: ABSENT (Py2.7 SyntaxError producer.py:13)", 8.2, "normal", "#b30000"),
        ("", 4, "normal", "#111111"),
        ("Fixed reference: Job 1431472, 50,024 el, peak 0.54471624 kN", 8.7, "bold", "#111111"),
        ("V4 fine stepping resolved peak to +0.4651% (vs V3 +5.72%!).", 8.3, "bold", "#0b5c2b"),
        ("Raw unsmoothed increments from (0,0); rejected cost included.", 8.0, "normal", "#333333"),
    ]
    ovp = H / "C2_GENV4_1432636_FINAL_RF_u_VS_FIXED_OVERLAY_20270101.png"
    cpeak, cpm, cterm, fpeak, fterm = plot_overlay(
        ovp,
        "CASE 2 RF2 vs u2 — Generalised V4 1432636 (STOPPED C5 NameError) vs Fixed 1431472 (50,024 el)",
        "Complete raw solver increment traces from (0,0), unsmoothed; V4 fine initiation achieved +0.4651% complete peak error before C5 NameError bug",
        "Gen-V4 Case 2 1432636 (4 acc cycles, unsevered)",
        "Fixed Case 2 1431472 (50,024 el)",
        cur, meta, fixed, panel, red_flag=True
    )

    imgs = render_pair(
        snap, cfg, H,
        "C2_GENV4_1432636_FINAL_CYCLE04_ATT02_ACCEPTED",
        "Job 1432636 Gen-V4 Case 2 — FINAL ACCEPTED Cycle 4 Attempt 2 h0 — STOPPED_UNSEVERED",
        f"u2 {term_u2:.8f} mm · RF2 {term_rf2:.8g} kN = {term_pct:.4f}% peak {own_peak:.8f} kN ({peak_err:+.4f}% vs fixed 0.54471624) · {n_elems:,} elems",
        "PBS Exit 1 @ start of C5: NameError 'l0' in autonomous_driver_v1.py:1949 (hole sector triggered at rim 0.0404 mm <= 6*l0) · healing 0/0 · snaps 0",
        red_flag=True
    )

    report = {
        "schema": "HARVEST_1432636_CASE2_GENV4_EXIT1_20270101_V1",
        "date": "2027-01-01",
        "job_id": "1432636.mmaster02",
        "job_name": "PK_AUTODRV_C2_PREDICTIVE_V4_GENERALISED_R1",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_predictive_v4_generalised_r1_lq64_entryq",
        "pbs": {
            "state": qfield(qtxt, "job_state"),
            "exit_status": qfield(qtxt, "Exit_status"),
            "walltime": qfield(qtxt, "resources_used.walltime"),
            "cput": qfield(qtxt, "resources_used.cput"),
            "mem": qfield(qtxt, "resources_used.mem"),
            "exec_host": qfield(qtxt, "exec_host"),
            "session_id": qfield(qtxt, "session_id"),
            "obittime": qfield(qtxt, "obittime"),
        },
        "stop_chain": {
            "severed": False,
            "run_summary_present": False,
            "checkpoint_status": cp.get("status"),
            "error_type": "NameError",
            "error_message": "name 'l0' is not defined",
            "location": "autonomous_driver_v1.py:1949 (build_predictive_context listcomp)",
            "trigger_condition": "build_hole_secondary_protection_sectors first returned non-empty because c4 ended with tip_to_hole_rim=0.04042646 mm <= 6*l0=0.045 mm",
            "pbs_log_tail": pbs_log.splitlines()[-20:],
        },
        "peaks": {
            "fixed_ref_1431472_kN": fixed_peak,
            "complete_accepted_solver_peak_kN": own_peak,
            "peak_cycle": int(cpm["cycle"]),
            "peak_attempt_id": cpm["attempt_id"],
            "peak_step": int(cpm["step"]),
            "peak_increment": int(cpm["increment"]),
            "peak_u2_mm": cpeak[0],
            "peak_error_abs_kN": own_peak - fixed_peak,
            "peak_error_pct": peak_err,
            "endpoint_retained_peak_kN": endpoint_peak,
            "endpoint_retained_peak_error_pct": endpoint_peak_err,
            "terminal_u2_mm": term_u2,
            "terminal_rf2_kN": term_rf2,
            "terminal_pct_of_complete_peak": term_pct,
            "terminal_pct_of_retained_peak": term_pct_ep,
            "terminal_pct_of_fixed_ref": 100.0 * term_rf2 / fixed_peak,
        },
        "geometry_and_zones": {
            "final_elems": n_elems,
            "q4": len(snap["quads"]),
            "t3": len(snap["tris"]),
            "nodes": len(snap["nodes"]),
            "tip_xy_mm": snap.get("tip_xy_mm"),
            "tip_to_hole_rim_mm": 0.04042646,
            "hole_untouched": True,
            "right_edge_exit": False,
            "secondary_components": 0,
            "zone_elem_counts": zones,
            "element_budget": bud,
        },
        "healing_and_snaps": {
            "d_healing_count_all_7": 0,
            "h_healing_count_all_7": 0,
            "snap_exception_applied_count": 0,
            "rejected_count": len(rej_rows),
            "rejected_reasons": [r.get("rejection_reasons") for r in rej_rows],
        },
        "cost": {
            "driver_wall_sec": drv_total,
            "driver_wall_min": drv_total / 60.0,
            "solver_wall_sec_incl_rejected": solve_total,
            "accepted_solver_sec": float(cost["accepted_solver_wall_sec"]),
            "coarse_donor_solver_sec": float(cost["coarse_donor_solver_wall_sec"]),
            "rejected_solver_sec": rej_solve,
            "rejected_solver_share_pct": 100.0 * rej_solve / solve_total,
            "cycle_cost_breakdown_totals": cb,
        },
        "early_abort_feed": "ABSENT (Py2.7 abaqus python SyntaxError at live_odb_metrics_producer.py:13; not credited)",
        "artifacts": {
            "combined_raw_csv": str(csvp.relative_to(REPO)).replace("\\", "/"),
            "combined_raw_csv_sha256": sha256(csvp),
            "overlay_png": str(ovp.relative_to(REPO)).replace("\\", "/"),
            "overlay_png_sha256": sha256(ovp),
            "images": imgs,
        },
    }
    rp = H / "HARVEST_1432636_REPORT_20270101.json"
    rp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("WROTE", rp.name, "peak_err=", f"{peak_err:+.4f}%", "term_pct=", f"{term_pct:.4f}%", "elems=", n_elems, "cur_pts=", len(cur))


if __name__ == "__main__":
    build_1432613()
    build_1432636()
