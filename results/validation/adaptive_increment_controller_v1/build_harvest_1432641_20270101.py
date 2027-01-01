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
H = BASE / "harvest_1432641_final_20270101"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def qfield(text: str, name: str):
    m = re.search(r"^\s*" + re.escape(name) + r"\s*=\s*(.+)$", text, re.M)
    return m.group(1).strip() if m else None


def render_pair(snap: dict, cfg: dict, out_dir: Path, prefix: str, title: str, sub1: str, sub2: str, red_flag: bool = True):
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
    imgs = []
    for kind in ("mesh_only", "damage_only"):
        fig = Figure(figsize=(14.4, 11.6), dpi=125, facecolor="white")
        canvas = FigureCanvasAgg(fig)
        hdr_col = "#b30000" if red_flag else "#0b5c2b"
        l1 = f"{title} — {'MESH ONLY' if kind == 'mesh_only' else 'DAMAGE ONLY'}"
        fig.text(0.5, 0.972, l1, ha="center", va="center", fontsize=12.6, fontweight="bold", color=hdr_col)
        fig.text(0.5, 0.943, sub1, ha="center", va="center", fontsize=9.1)
        fig.text(0.5, 0.916, sub2, ha="center", va="center", fontsize=8.6, color=("#b30000" if red_flag else "#333333"), fontweight=("bold" if red_flag else "normal"))
        axrect = [0.15, 0.09, 0.62, 0.79]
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


def plot_overlay(outp: Path, title: str, subtitle: str, cur_label: str, fixed_label: str, cur: list, meta: list, fixed: list, panel_lines: list):
    fig = Figure(figsize=(17.2, 10.8), dpi=140, facecolor="white")
    canvas = FigureCanvasAgg(fig)
    fig.text(0.5, 0.972, title, ha="center", va="center", fontsize=13.6, fontweight="bold")
    fig.text(0.5, 0.947, subtitle, ha="center", va="center", fontsize=9.2, color="#333333")
    ax = fig.add_axes([0.06, 0.105, 0.585, 0.785])
    col_cur = "#d62728"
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
    ax.annotate(f"Current peak c{cpm['cycle']} s{cpm['step']} i{cpm['increment']}\n{cpeak[1]:.8f} kN", xy=cpeak, xytext=(-18, 22), ha="right", textcoords="offset points", fontsize=7.9, color=col_cur, arrowprops=dict(arrowstyle="->", color=col_cur, lw=0.9))
    ax.annotate(f"Fixed peak\n{fpeak[1]:.8f} kN", xy=fpeak, xytext=(28, 12), ha="left", textcoords="offset points", fontsize=7.9, color="#111111", arrowprops=dict(arrowstyle="->", color="#111111", lw=0.9))
    ax.annotate(f"Current end\n{cterm[1]:.8f} kN", xy=cterm, xytext=(14, 22), ha="left", textcoords="offset points", fontsize=7.8, color=col_cur, arrowprops=dict(arrowstyle="->", color=col_cur, lw=0.9))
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


def main():
    rs = json.loads((H / "run_summary.json").read_text(encoding="utf-8"))
    cp = json.loads((H / "checkpoint.json").read_text(encoding="utf-8"))
    hist = json.loads((H / "full_history.json").read_text(encoding="utf-8"))["rows"]
    cost = json.loads((H / "cost_accounting.json").read_text(encoding="utf-8"))["totals"]
    cb = json.loads((H / "cycle_cost_breakdown.json").read_text(encoding="utf-8"))["totals"]
    cfg_raw = json.loads((H / "config_snapshot.json").read_text(encoding="utf-8"))
    cfg = cfg_raw.get("config", cfg_raw)
    snap4 = json.loads((H / "attempts/cycle04_att02_h0/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
    pm4 = json.loads((H / "attempts/cycle04_att02_h0/prepare_meta.json").read_text(encoding="utf-8"))
    v2f = json.loads((H / "attempts/cycle05_att01_h0/v2_element_budget_failure.json").read_text(encoding="utf-8"))
    qtxt = (H / "pbs_qstat_x_f_1432641.txt").read_text(encoding="utf-8", errors="ignore")
    feed4 = json.loads((H / "attempts/cycle04_att02_h0/early_abort_live_metrics.json").read_text(encoding="utf-8"))
    feed0 = json.loads((H / "donor/coarse_donor/early_abort_live_metrics.json").read_text(encoding="utf-8"))

    cur, meta, acc = load_curve_from_donor_and_attempts(H, hist)
    fixed_csv = BASE / "c2_r3_1431591_harvest_20261227/evidence/clean_fixed_1431472_rf_u.csv"
    fixed = load_fixed_csv(fixed_csv)

    csvp = H / "C2_GENV4_1_1432641_FINAL_RF_u_VS_FIXED_FROM_ZERO_20270101.csv"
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
    n_elems = len(snap4["quads"]) + len(snap4["tris"])
    zones = ((pm4.get("refinement") or {}).get("reduced_refinement") or {}).get("zone_elem_counts") or {}
    bud = (pm4.get("refinement") or {}).get("element_budget") or {}
    rej_rows = [r for r in hist if r.get("kind") == "CYCLE_ATTEMPT" and not r.get("accepted")]
    rej_solve = float(cost["rejected_solver_wall_sec"])
    solve_total = float(cost["total_solver_wall_sec_incl_rejected"])
    drv_total = float(cost["total_driver_wall_sec"])
    rej_drv = sum(float(r.get("driver_wall_sec") or 0.0) for r in rej_rows)
    report_c2_sec = 2.52 * 3600.0

    # Verify seq 70 hole_sector_0 parameters
    hole_sector = None
    for line in (H / "driver.log.jsonl").read_text(encoding="utf-8").splitlines():
        obj = json.loads(line)
        if obj.get("seq") == 70:
            hole_sector = next((c for c in (obj.get("capsules") or []) if c.get("id") == "hole_sector_0"), None)

    panel = [
        ("CASE 2 GEN-V4.1 STOPPED (UNSEVERED, EXIT 0)", 10.8, "bold", "#b30000"),
        ("Job 1432641 (PK_AUTODRV_C2_PREDICTIVE_V4_1_GENERALISED_R1)", 8.8, "bold", "#b30000"),
        ("• PBS: F, Exit_status=0, wall 01:30:35 (5435 s; ckpt 01:54:47Z)", 8.2, "bold", "#b30000"),
        ("• Status: FAILED_PREPROCESSING (NOT severed; Exit 0 != severance)", 8.2, "bold", "#b30000"),
        ("• C5 budget fail: 50,464->49,928 el > review_max 16,000 (solver skip)", 8.1, "normal", "#111111"),
        ("  Cause: hole_sector_0 far-side half-disc r=0.3934 mm to y=1.0", 8.0, "normal", "#333333"),
        (f"• True complete peak: {own_peak:.8f} kN ({peak_err:+.4f}% vs fixed)", 8.3, "bold", "#0b5c2b"),
        (f"• Endpoint/retained peak: {endpoint_peak:.8f} kN ({endpoint_peak_err:+.4f}% vs fixed)", 8.1, "normal", "#111111"),
        (f"• Terminal accepted: c4_att02_h0, u2={term_u2:.8f} mm, RF2={term_rf2:.8g} kN", 8.2, "normal", "#111111"),
        (f"• Terminal %: {term_pct:.4f}% complete / {term_pct_ep:.4f}% retained peak", 8.1, "normal", "#111111"),
        (f"• Final/max elems: {n_elems:,} acc (c5 prep max 50,464/49,928 fail)", 8.2, "normal", "#111111"),
        ("• Healing: d=0, h=0 all 8 rows; snaps: 0 (0%); cutbacks: 0", 8.2, "normal", "#111111"),
        ("• Tip (0.5767, 0.5302) mm; rim 0.0404 mm; hole untouched", 8.2, "normal", "#111111"),
        ("", 4, "normal", "#111111"),
        ("Cost (8 rows: 1 donor + 4 acc + 3 rej [2 cov + 1 c5 prep]):", 8.5, "bold", "#111111"),
        (f"• Driver wall: {drv_total:,.3f} s = {drv_total/3600:.4f} h ({100*(drv_total-report_c2_sec)/report_c2_sec:+.2f}% vs 2.52 h)", 8.2, "normal", "#111111"),
        (f"• Solver wall: {solve_total:,.3f} s = {solve_total/3600:.4f} h ({100*solve_total/drv_total:.2f}% drv)", 8.2, "normal", "#111111"),
        (f"• Rejected solve (2 run): {rej_solve:,.3f} s ({100*rej_solve/solve_total:.2f}% solver)", 8.2, "normal", "#111111"),
        (f"• Rejected driver (3 att): {rej_drv:,.3f} s ({100*rej_drv/drv_total:.2f}% driver)", 8.2, "normal", "#111111"),
        ("• Early-abort feed: NOT CREDITED (Repository.get AttributeError)", 8.0, "normal", "#b30000"),
        ("", 4, "normal", "#111111"),
        ("Fixed ref: Job 1431472, 50,024 el, peak 0.54471624 kN", 8.5, "bold", "#111111"),
        ("Report Case 2 ref: 2.52 h (9,072 s), ~-0.5% peak (unsevered V4.1).", 8.1, "normal", "#333333"),
        ("Raw unsmoothed increments from (0,0); staircase preserved.", 7.9, "normal", "#333333"),
    ]
    ovp = H / "C2_GENV4_1_1432641_FINAL_RF_u_VS_FIXED_OVERLAY_20270101.png"
    cpeak, cpm, cterm, fpeak, fterm = plot_overlay(
        ovp,
        "CASE 2 RF2 vs u2 — Generalised V4.1 1432641 (FAILED_PREPROCESSING C5) vs Fixed 1431472 (50,024 el)",
        "Complete raw solver increment traces from (0,0), unsmoothed; staircase preserved; Exit 0 from PBS wrapper, NOT severed (c5 49,928 el > 16,000 cap)",
        "Gen-V4.1 Case 2 1432641 (4 acc cycles, unsevered)",
        "Fixed Case 2 1431472 (50,024 el)",
        cur, meta, fixed, panel
    )

    imgs = render_pair(
        snap4, cfg, H,
        "C2_GENV4_1_1432641_FINAL_CYCLE04_ATT02_ACCEPTED",
        "Job 1432641 Gen-V4.1 Case 2 — FINAL ACCEPTED Cycle 4 Attempt 2 h0 — FAILED_PREPROCESSING_C5",
        f"u2 {term_u2:.8f} mm · RF2 {term_rf2:.8g} kN = {term_pct:.4f}% peak {own_peak:.8f} kN ({peak_err:+.4f}% vs fixed 0.54471624) · {n_elems:,} elems",
        "PBS Exit 0 / FAILED_PREPROCESSING @ C5: hole_sector_0 r=0.3934 mm -> 49,928 el > 16,000 cap (solver skipped) · healing 0/0 · snaps 0",
        red_flag=True
    )

    report = {
        "schema": "HARVEST_1432641_CASE2_GENV4_1_FAILED_PREP_20270101_V1",
        "date": "2027-01-01",
        "job_id": "1432641.mmaster02",
        "job_name": "PK_AUTODRV_C2_PREDICTIVE_V4_1_GENERALISED_R1",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_predictive_v4_1_generalised_r1_lq64_entryq",
        "pbs": {
            "state": qfield(qtxt, "job_state"),
            "exit_status": qfield(qtxt, "Exit_status"),
            "walltime": qfield(qtxt, "resources_used.walltime"),
            "cput": qfield(qtxt, "resources_used.cput"),
            "mem": qfield(qtxt, "resources_used.mem"),
            "vmem": qfield(qtxt, "resources_used.vmem"),
            "exec_host": qfield(qtxt, "exec_host"),
            "session_id": qfield(qtxt, "session_id"),
            "stime": qfield(qtxt, "stime"),
            "obittime": qfield(qtxt, "obittime"),
            "checkpoint_saved_at_utc": cp.get("saved_at_utc"),
        },
        "severance_and_termination": {
            "severance_achieved": False,
            "status": rs.get("status"),
            "termination_reason": rs.get("termination_reason"),
            "exit_0_note": "PBS Exit_status=0 reflects clean driver exit after catching preprocessing budget failure; NOT severance.",
            "root_cause": "After V4.1 fixed the NameError 'l0' bug from 1432636, build_hole_secondary_protection_sectors executed at cycle05_att01_h0 with sector_radius_policy='hole_rim_to_nearest_far_side_boundary', producing a far-side half-disc (hole_sector_0) of radius 0.39344667 mm to top boundary y=1.0 mm at core_h=0.00375 mm. Element count jumped 8,001 -> 50,464 (49,928 even at width_scale=0.1), exceeding review_max=16,000; solver not run.",
            "c5_element_budget_failure": v2f,
            "c5_hole_sector_0": hole_sector,
        },
        "attempts": {
            "total_rows": len(hist),
            "coarse_donor_count": 1,
            "accepted_cycle_attempts_count": 4,
            "rejected_attempts_count": 3,
            "rejected_details": [
                {
                    "attempt_id": r.get("attempt_id"),
                    "cycle": r.get("cycle"),
                    "status": r.get("status"),
                    "elems": r.get("elems"),
                    "solver_wall_sec": r.get("solver_wall_sec"),
                    "driver_wall_sec": r.get("driver_wall_sec"),
                    "preprocessing_wall_sec": r.get("preprocessing_wall_sec"),
                    "reasons": r.get("rejection_reasons"),
                }
                for r in rej_rows
            ],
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
            "endpoint_retained_peak_attempt_id": rs.get("endpoint_peak_attempt_id"),
            "endpoint_retained_peak_error_pct": endpoint_peak_err,
            "report_case2_peak_comparison_note": "Report Case 2 ~-0.5% peak vs fixed; 1432641 complete peak is +0.4651% (endpoint peak -0.5549%) before stopping unsevered at C5.",
            "terminal_u2_mm": term_u2,
            "terminal_rf2_kN": term_rf2,
            "terminal_pct_of_complete_peak": term_pct,
            "terminal_pct_of_retained_peak": term_pct_ep,
            "terminal_pct_of_fixed_ref": 100.0 * term_rf2 / fixed_peak,
        },
        "crack_path_and_elements": {
            "final_accepted_elems": n_elems,
            "final_accepted_q4": len(snap4["quads"]),
            "final_accepted_t3": len(snap4["tris"]),
            "final_accepted_nodes": len(snap4["nodes"]),
            "max_attempted_prep_elems_c5_width_1p0": 50464,
            "final_failed_prep_elems_c5_width_0p1": 49928,
            "c5_failed_snapshot_q4_t3_nodes": [45064, 4864, 47979],
            "tip_xy_mm_accepted_c4": snap4.get("tip_xy_mm"),
            "tip_to_hole_rim_mm": la.get("tip_to_hole_rim_mm"),
            "hole_arrival": False,
            "hole_re_nucleation": False,
            "hole_untouched": True,
            "right_edge_exit": False,
            "right_edge_exit_coords": None,
            "zone_elem_counts_c4": zones,
            "element_budget_c4": bud,
        },
        "healing_and_snaps": {
            "d_healing_count_all_8_rows": 0,
            "h_healing_count_all_8_rows": 0,
            "min_dd_observed": min(float(r["min_dd"]) for r in hist if r.get("min_dd") is not None),
            "min_dh_observed": min(float(r["min_dh"]) for r in hist if r.get("min_dh") is not None),
            "accepted_documented_snap_count": 0,
            "accepted_snap_exception_count": 0,
            "snap_pct_of_attempts": 0.0,
            "hold_rf2_jump_range_pct": [
                min(float(r["rf2_hold_end_jump_pct"]) for r in hist if r.get("rf2_hold_end_jump_pct") is not None),
                max(float(r["rf2_hold_end_jump_pct"]) for r in hist if r.get("rf2_hold_end_jump_pct") is not None),
            ],
        },
        "cost": {
            "driver_wall_sec": drv_total,
            "driver_wall_h": drv_total / 3600.0,
            "solver_wall_sec_incl_rejected": solve_total,
            "solver_wall_h_incl_rejected": solve_total / 3600.0,
            "accepted_solver_wall_sec": float(cost["accepted_solver_wall_sec"]),
            "coarse_donor_solver_wall_sec": float(cost["coarse_donor_solver_wall_sec"]),
            "rejected_solver_wall_sec": rej_solve,
            "rejected_solver_share_pct": 100.0 * rej_solve / solve_total,
            "rejected_driver_wall_sec": rej_drv,
            "rejected_driver_share_pct": 100.0 * rej_drv / drv_total,
            "c5_failed_preprocessing_sec": float(hist[-1]["preprocessing_wall_sec"]),
            "cycle_cost_breakdown_totals": cb,
            "report_case2_ref_h": 2.52,
            "driver_vs_report_case2_pct": 100.0 * (drv_total - report_c2_sec) / report_c2_sec,
            "solver_vs_report_case2_pct": 100.0 * (solve_total - report_c2_sec) / report_c2_sec,
            "comparison_note": "1432641 stopped unsevered at C5 (u2=0.00576514 mm); runtime is NOT comparable as a full-severance speedup against report Case 2 (2.52 h).",
            "fixed_ref_1431472_wall_sec": 204263.0,
        },
        "early_abort_feed": {
            "credited": False,
            "status": "PRESENT_BROKEN_NOT_CREDITED",
            "donor_feed": feed0,
            "c4_feed": feed4,
            "note": "All 7 run attempts wrote empty observations=[] with AttributeError:'Repository' object has no attribute 'get'.",
        },
        "artifacts": {
            "combined_raw_csv": str(csvp.relative_to(REPO)).replace("\\", "/"),
            "combined_raw_csv_sha256": sha256(csvp),
            "overlay_png": str(ovp.relative_to(REPO)).replace("\\", "/"),
            "overlay_png_sha256": sha256(ovp),
            "images": imgs,
        },
    }
    rp = H / "HARVEST_1432641_REPORT_20270101.json"
    rp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("WROTE", rp.name, "peak_err=", f"{peak_err:+.4f}%", "ep_err=", f"{endpoint_peak_err:+.4f}%", "term_pct=", f"{term_pct:.4f}%", "cur_pts=", len(cur))


if __name__ == "__main__":
    main()
