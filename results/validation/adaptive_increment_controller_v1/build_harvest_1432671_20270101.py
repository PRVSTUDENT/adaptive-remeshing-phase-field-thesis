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
from matplotlib.patches import Rectangle
from PIL import Image

REPO = Path(r"D:\Master thesis\autonomous-driver-v1")
BASE = REPO / "results/validation/adaptive_increment_controller_v1"
H = BASE / "harvest_1432671_final_20270101"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def render_pair(snap: dict, out_dir: Path, prefix: str, title: str, sub1: str, sub2: str):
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
    imgs = []
    for kind in ("mesh_only", "damage_only"):
        fig = Figure(figsize=(14.4, 11.6), dpi=125, facecolor="white")
        canvas = FigureCanvasAgg(fig)
        hdr_col = "#0b5c2b"
        l1 = f"{title} — {'MESH ONLY' if kind == 'mesh_only' else 'DAMAGE ONLY'}"
        fig.text(0.5, 0.972, l1, ha="center", va="center", fontsize=12.4, fontweight="bold", color=hdr_col)
        fig.text(0.5, 0.943, sub1, ha="center", va="center", fontsize=9.0, color="#222222")
        fig.text(0.5, 0.916, sub2, ha="center", va="center", fontsize=8.4, color=hdr_col, fontweight="bold")
        axrect = [0.15, 0.09, 0.62, 0.79]
        ax = fig.add_axes(axrect)
        ax.set_xlim(0.0, 1.0)
        ax.set_ylim(0.0, 1.0)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("x (mm)")
        ax.set_ylabel("y (mm)")
        ax.set_title("MESH ONLY" if kind == "mesh_only" else "DAMAGE ONLY (inferno 0–1)", fontsize=12, color=hdr_col)
        if kind == "mesh_only":
            ax.add_collection(LineCollection([[nodes[a], nodes[b]] for a, b in edges], colors="#202020", linewidths=0.10, antialiased=False))
        else:
            pc = PolyCollection(polys, array=dvals, cmap="inferno", norm=Normalize(0.0, 1.0), edgecolors="none", linewidths=0, antialiased=False)
            ax.add_collection(pc)
            cax = fig.add_axes([0.82, axrect[1], 0.016, axrect[3]])
            cb = fig.colorbar(pc, cax=cax)
            cb.set_ticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
            cb.set_label("Phase-field damage d (inferno 0–1)")
        outp = out_dir / f"{prefix}_{kind}.png"
        canvas.draw()
        Image.fromarray(np.asarray(canvas.buffer_rgba())[:, :, :3]).save(outp)
        imgs.append({"kind": kind, "path": str(outp.relative_to(REPO)).replace("\\", "/"), "sha256": sha256(outp), "bytes": outp.stat().st_size})
        print("WROTE", outp.name, outp.stat().st_size, "bytes")
    return imgs


def load_curve_from_donor_and_attempts(h_dir: Path, hist_rows: list):
    donor = next((r for r in hist_rows if r.get("kind") == "COARSE_DONOR"), None)
    cutoff = int(donor.get("cutoff_inc") or 0) if donor else 0
    dr = json.load(gzip.open(h_dir / "donor/coarse_donor/odb_extract.json.gz", "rt", encoding="utf-8"))
    meta, cur = [], []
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


def main():
    rs = json.loads((H / "run_summary.json").read_text(encoding="utf-8"))
    cp = json.loads((H / "checkpoint.json").read_text(encoding="utf-8"))
    hist = json.loads((H / "full_history.json").read_text(encoding="utf-8"))["rows"]
    cost = json.loads((H / "cost_accounting.json").read_text(encoding="utf-8"))["totals"]
    cb_rows = list(csv.DictReader((H / "cycle_cost_breakdown.csv").open(encoding="utf-8")))
    snap22 = json.loads((H / "attempts/cycle22_att01_h0/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
    pm22 = json.loads((H / "attempts/cycle22_att01_h0/prepare_meta.json").read_text(encoding="utf-8"))

    cur, meta, acc = load_curve_from_donor_and_attempts(H, hist)
    fixed_csv = BASE / "c1_guardfix_final_harvest_20261226/evidence/normal_case1_1430160_rf_u.csv"
    fixed = load_fixed_csv(fixed_csv)

    csvp = H / "C1_REDUCED_FRESH_R1_1432671_FINAL_RF_u_VS_FIXED_FROM_ZERO_20270101.csv"
    with csvp.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["series", "cycle", "attempt_id", "step", "increment", "u2_mm", "rf2_kN", "point_index"])
        for i, m in enumerate(meta):
            w.writerow([m["series"], m["cycle"], m["attempt_id"], m["step"], m["increment"], f"{m['u2_mm']:.12g}", f"{m['rf2_kN']:.12g}", i])
        for i, (u, rf) in enumerate(fixed):
            w.writerow(["fixed_1430160", "", "", "", "", f"{u:.12g}", f"{rf:.12g}", i])

    fpidx = max(range(len(fixed)), key=lambda i: fixed[i][1])
    cpidx = max(range(len(cur)), key=lambda i: cur[i][1])
    fpeak, fterm = fixed[fpidx], fixed[-1]
    cpeak, cpm, cterm = cur[cpidx], meta[cpidx], cur[-1]

    fixed_peak = fpeak[1]
    own_peak = cpeak[1]
    peak_err = 100.0 * (own_peak - fixed_peak) / fixed_peak
    endpoint_peak = max(float(r["rf2_end_kN"]) for r in acc)
    endpoint_peak_err = 100.0 * (endpoint_peak - fixed_peak) / fixed_peak
    term_rf2, term_u2 = cterm[1], cterm[0]
    term_pct = 100.0 * term_rf2 / own_peak

    n_elems = len(snap22["quads"]) + len(snap22["tris"])
    d_vals = [float(x[1]) for x in snap22["d_elem"]]
    zones = ((pm22.get("refinement") or {}).get("reduced_refinement") or {}).get("zone_elem_counts") or {}

    by_status = {}
    for r in cb_rows:
        st = r["status"]
        e = by_status.setdefault(st, {"count": 0, "sol_sec": 0.0, "drv_sec": 0.0})
        e["count"] += 1
        e["sol_sec"] += float(r["abaqus_solve_sec"] or 0.0)
        e["drv_sec"] += float(r["total_cycle_sec"] or 0.0)

    strict_rej_rows = [r for r in cb_rows if r["status"].startswith("REJECTED")]
    strict_rej_sol = sum(float(r["abaqus_solve_sec"] or 0.0) for r in strict_rej_rows)
    strict_rej_drv = sum(float(r["total_cycle_sec"] or 0.0) for r in strict_rej_rows)
    tot_drv = float(cost["total_driver_wall_sec"])
    tot_sol = float(cost["total_solver_wall_sec_incl_rejected"])
    snaps = [
        {"cycle": int(r["cycle"]), "attempt_id": r["attempt_id"], "status": r["status"], "elems": int(float(r["elems"])), "rf2_hold_end_jump_pct": float(r["rf2_hold_end_jump_pct"]), "sol_sec": float(r["abaqus_solve_sec"])}
        for r in cb_rows if "SNAP" in r["status"]
    ]
    d_heal = sum(int(float(r.get("d_healing_count") or 0)) for r in hist)
    h_heal = sum(int(float(r.get("h_healing_count") or 0)) for r in hist)
    min_dd = min(float(r["min_dd"]) for r in hist if r.get("min_dd") not in (None, ""))
    min_dh = min(float(r["min_dh"]) for r in hist if r.get("min_dh") not in (None, ""))

    # Overlay plot
    fig = Figure(figsize=(17.2, 10.8), dpi=140, facecolor="white")
    canvas = FigureCanvasAgg(fig)
    fig.text(0.5, 0.972, "CASE 1 RF2 vs u2 — Reduced Fresh R1 1432671 (COMPLETED_SEVERANCE, 22 cycles) vs Fixed 1430160", ha="center", va="center", fontsize=13.2, fontweight="bold")
    fig.text(0.5, 0.947, "Complete raw solver increment traces from (0,0), unsmoothed; staircase preserved; exact right-edge exit (1.0, 0.5) mm; healing 0/0", ha="center", va="center", fontsize=9.1, color="#333333")
    ax = fig.add_axes([0.06, 0.105, 0.585, 0.785])
    col_cur = "#0b5c2b"
    ax.plot([p[0] for p in fixed], [p[1] for p in fixed], color="#111111", lw=1.35, label=f"Fixed 1430160 ({len(fixed):,} pts)", zorder=2)
    ax.plot([p[0] for p in cur], [p[1] for p in cur], color=col_cur, lw=1.6, label=f"Reduced R1 1432671 ({len(cur):,} pts)", zorder=3)
    ax.scatter([fpeak[0]], [fpeak[1]], marker="o", s=80, facecolor="#111111", edgecolor="white", zorder=6)
    ax.scatter([fterm[0]], [fterm[1]], marker="X", s=100, color="#111111", zorder=6)
    ax.scatter([cpeak[0]], [cpeak[1]], marker="o", s=85, facecolor=col_cur, edgecolor="white", zorder=7)
    ax.scatter([cterm[0]], [cterm[1]], marker="X", s=105, color=col_cur, zorder=7)
    ax.annotate(f"Current peak c{cpm['cycle']} s{cpm['step']} i{cpm['increment']}\n{cpeak[1]:.8f} kN", xy=cpeak, xytext=(-18, 22), ha="right", textcoords="offset points", fontsize=7.9, color=col_cur, arrowprops=dict(arrowstyle="->", color=col_cur, lw=0.9))
    ax.annotate(f"Fixed peak\n{fpeak[1]:.8f} kN", xy=fpeak, xytext=(28, 18), ha="left", textcoords="offset points", fontsize=7.9, color="#111111", arrowprops=dict(arrowstyle="->", color="#111111", lw=0.9))
    ax.annotate(f"Severed end (c22)\n{cterm[1]:.7f} kN ({term_pct:.4f}%)", xy=cterm, xytext=(-10, 48), ha="right", textcoords="offset points", fontsize=7.8, color=col_cur, arrowprops=dict(arrowstyle="->", color=col_cur, lw=0.9))
    ax.annotate(f"Fixed end\n{fterm[1]:.7f} kN", xy=fterm, xytext=(-10, 26), ha="right", textcoords="offset points", fontsize=7.8, color="#111111", arrowprops=dict(arrowstyle="->", color="#111111", lw=0.9))
    xmax = max(max(p[0] for p in cur), max(p[0] for p in fixed)) * 1.05
    ymax = max(max(p[1] for p in cur), max(p[1] for p in fixed)) * 1.20
    ax.set_xlim(0.0, xmax)
    ax.set_ylim(0.0, ymax)
    ax.grid(True, color="#d0d0d0", ls=":", lw=0.65, alpha=0.85)
    ax.set_xlabel("Prescribed displacement u2 (mm)", fontsize=11)
    ax.set_ylabel("Reaction force RF2 (kN)", fontsize=11)
    ax.legend(loc="upper right", fontsize=8.4, framealpha=0.94)
    info = fig.add_axes([0.665, 0.055, 0.325, 0.845])
    info.axis("off")
    info.set_xlim(0, 1)
    info.set_ylim(0, 1)
    info.add_patch(Rectangle((0, 0), 1, 1, facecolor="#f7f7f7", edgecolor="#888888", lw=1.1, zorder=0))

    panel = [
        ("CASE 1 REDUCED FRESH R1 — COMPLETED SEVERANCE", 10.4, "bold", "#0b5c2b"),
        ("Job 1432671 (PK_AUTODRV_C1_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1)", 8.0, "bold", "#0b5c2b"),
        ("• PBS: F, Exit_status=0, wall 03:45:12 (obittime 16:51:57 CET)", 8.0, "bold", "#0b5c2b"),
        ("• Status: COMPLETED_SEVERANCE (severance_achieved=true)", 8.0, "bold", "#0b5c2b"),
        ("• Reason: RF2_TERMINAL_LE_SEVERANCE_FRACTION_OF_PEAK", 7.8, "normal", "#111111"),
        (f"• Complete peak: {own_peak:.8f} kN ({peak_err:+.4f}% vs fixed 1430160)", 8.1, "bold", "#0b5c2b"),
        (f"  Loc: c{cpm['cycle']} s{cpm['step']} inc{cpm['increment']}, u2={cpeak[0]:.8f} mm", 7.9, "normal", "#333333"),
        (f"• Endpoint peak: {endpoint_peak:.8f} kN ({endpoint_peak_err:+.4f}% vs fixed)", 8.0, "normal", "#111111"),
        (f"• Terminal: u2={term_u2:.7f} mm, RF2={term_rf2:.9f} kN ({term_pct:.4f}% peak)", 8.0, "normal", "#111111"),
        (f"• Final/max elems: {n_elems:,} (6,457 Q4 / 4,840 T3, 9,035 nodes) <= 14k", 8.0, "normal", "#111111"),
        ("• Exit: tip=(1.0, 0.5) mm — exact right-edge exit!", 8.0, "bold", "#0b5c2b"),
        (f"• Healing: d={d_heal}, h={h_heal} all 44 rows (min_dd={min_dd:.2e})", 8.0, "normal", "#111111"),
        ("• Snaps (6 accepted, all hold-jump disclosed):", 8.0, "bold", "#111111"),
        ("  c17:-5.01%  c18:-5.79%  c19:-6.10% (DOCUMENTED_SNAP)", 7.7, "normal", "#333333"),
        ("  c20:-8.37%  c21:-14.12% c22:-98.46% (SNAP_EXCEPTION)", 7.7, "normal", "#333333"),
        ("", 4, "normal", "#111111"),
        ("Cost accounting (44 rows: 1 donor + 22 acc + 21 rej):", 8.2, "bold", "#111111"),
        (f"• Total drv: {tot_drv:,.2f} s ({tot_drv/3600:.2f} h), sol: {tot_sol:,.2f} s ({tot_sol/3600:.2f} h)", 8.0, "bold", "#111111"),
        (f"• Strict rej (21): {strict_rej_sol:,.1f} s ({100*strict_rej_sol/tot_sol:.2f}% sol) / {100*strict_rej_drv/tot_drv:.2f}% drv", 7.9, "normal", "#111111"),
        ("  (Note: cost_accounting 'rejected' 62.77% lumps 6 snap rows)", 7.6, "normal", "#555555"),
        ("• vs report Stage-14 (1409953, 4.82 h, 0.7437 kN): -22.2% drv time", 7.9, "normal", "#333333"),
        ("• vs fixed 1430160 (0.793233 kN, 0.2471% term): -2.03% peak", 7.9, "normal", "#333333"),
        ("• Zones c22: core 4,505 | wake 4,160 | r1 2,129 | r2 1,466", 7.7, "normal", "#333333"),
        ("Raw unsmoothed increments from (0,0); staircase preserved.", 7.8, "normal", "#333333"),
    ]
    y = 0.958
    for txt, fs, fw, col in panel:
        if txt:
            for sub in (textwrap.wrap(txt, width=66) or [""]):
                info.text(0.03, y, sub, ha="left", va="top", fontsize=fs, fontweight=fw, color=col)
                y -= (fs + 1.35) / 380.0
        else:
            y -= 0.016
    ovp = H / "C1_REDUCED_FRESH_R1_1432671_FINAL_RF_u_VS_FIXED_OVERLAY_20270101.png"
    canvas.draw()
    Image.fromarray(np.asarray(canvas.buffer_rgba())[:, :, :3]).save(ovp)
    print("WROTE", ovp.name, ovp.stat().st_size, "bytes")

    imgs = render_pair(
        snap22,
        H,
        "C1_REDUCED_FRESH_R1_1432671_FINAL_CYCLE22_ATT01_ACCEPTED",
        "Case 1 Reduced Fresh R1 (1432671) — Final Accepted Cycle 22 (SEVERED)",
        f"u2 = {term_u2:.7f} mm | RF2 = {term_rf2:.9f} kN ({term_pct:.4f}% of complete peak {own_peak:.7f} kN) | 11,297 el (6,457 Q4 / 4,840 T3, 9,035 nodes)",
        f"Exact right-edge exit tip = (1.0, 0.5) mm | max d_elem = {max(d_vals):.4f} (d>=0.9: {sum(v>=0.9 for v in d_vals)}) | Healing 0/0 | 3.75 h drv / 3.41 h sol",
    )

    report = {
        "schema": "HARVEST_1432671_REPORT_20270101_V1",
        "job_id": "1432671.mmaster02",
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1",
        "pbs": {"state": "F", "exit_status": 0, "walltime": "03:45:12", "cput": "03:37:14", "mem": "14074388kb", "exec_host": "mnode005/0", "obittime": "Fri Jan 1 16:51:57 2027"},
        "severance": {"achieved": True, "status": rs["status"], "termination_reason": rs["termination_reason"], "severance_threshold_kN": rs["severance_threshold_kN"]},
        "peaks_and_terminal": {
            "fixed_ref_1430160_peak_kN": fixed_peak,
            "fixed_ref_1430160_peak_u2_mm": fpeak[0],
            "fixed_ref_1430160_term_kN": fterm[1],
            "complete_peak_kN": own_peak,
            "complete_peak_location": cpm,
            "complete_peak_vs_fixed_pct": round(peak_err, 4),
            "endpoint_peak_kN": endpoint_peak,
            "endpoint_peak_vs_fixed_pct": round(endpoint_peak_err, 4),
            "final_u2_mm": term_u2,
            "final_rf2_kN": term_rf2,
            "final_pct_of_complete_peak": round(term_pct, 4),
            "tip_xy_mm": [1.0, 0.5],
            "right_edge_exit": True,
        },
        "mesh_and_zones": {"final_elems": n_elems, "q4": len(snap22["quads"]), "t3": len(snap22["tris"]), "nodes": len(snap22["nodes"]), "zones_c22": zones, "budget_target": 14000, "budget_status": "PASS_TARGET"},
        "healing_and_snaps": {"d_healing_sum": d_heal, "h_healing_sum": h_heal, "min_dd": min_dd, "min_dh": min_dh, "snaps": snaps},
        "cost": {
            "total_driver_wall_sec": tot_drv,
            "total_driver_wall_h": round(tot_drv / 3600, 4),
            "total_solver_wall_sec": tot_sol,
            "total_solver_wall_h": round(tot_sol / 3600, 4),
            "strict_rejected_count": len(strict_rej_rows),
            "strict_rejected_solver_sec": round(strict_rej_sol, 3),
            "strict_rejected_solver_pct": round(100 * strict_rej_sol / tot_sol, 2),
            "strict_rejected_driver_sec": round(strict_rej_drv, 3),
            "strict_rejected_driver_pct": round(100 * strict_rej_drv / tot_drv, 2),
            "cost_accounting_lumped_rejected_solver_sec": cost["rejected_solver_wall_sec"],
            "by_status": by_status,
            "vs_report_stage14_1409953_17341s_pct": round(100 * (tot_drv - 17341.0) / 17341.0, 2),
        },
        "artifacts": {
            "raw_csv": {"path": str(csvp.relative_to(REPO)).replace("\\", "/"), "sha256": sha256(csvp), "rows": len(meta) + len(fixed)},
            "overlay_png": {"path": str(ovp.relative_to(REPO)).replace("\\", "/"), "sha256": sha256(ovp)},
            "mesh_only_png": imgs[0],
            "damage_only_png": imgs[1],
        },
    }
    rp = H / "HARVEST_1432671_REPORT_20270101.json"
    rp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("WROTE", rp.name, rp.stat().st_size, "sha256=", sha256(rp))


if __name__ == "__main__":
    main()
