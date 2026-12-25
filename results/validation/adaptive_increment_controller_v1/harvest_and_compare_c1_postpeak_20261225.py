#!/usr/bin/env python3
"""Harvest C1 V21DISC4L0 POSTPEAK run 1431513, render key mesh/damage views, export RF-u, and compare to fixed Normal Case 1 (0.79323279 kN)."""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
import re
import subprocess
import tarfile
from pathlib import Path
from typing import Any

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SSH = ROOT / ".agents" / "scripts" / "Invoke-GuardedSsh.ps1"
REMOTE_DIR = "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq"
JOB_ID = "1431513.mmaster02"
JOB_NAME = "PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_POSTPEAK"
DEST = HERE / "autonomous_driver_v1_evidence" / "case1_real_v21disc4l0_postpeak"
FIXED_CSV = Path(
    r"D:\Master thesis\normal-baselines-20261217\results\validation\normal_baseline_20261218"
    r"\rf_u_export_20261224\normal_case1_1430160_rf_u.csv"
)
FIXED_ENERGY_JSON = HERE / "C1_FIXED_NORMAL_1430160_ENERGY_RESIDUAL_20261225.json"
OUT_JSON = HERE / "C1_V21DISC4L0_POSTPEAK_HARVEST_20261225.json"
OUT_MD = HERE / "C1_V21DISC4L0_POSTPEAK_HARVEST_20261225.md"
SEO_DIR = HERE / "separate_frames_20261223" / "C1_POSTPEAK"


def run_ssh(cmd: str, timeout: int = 300) -> str:
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SSH),
         "-RemoteCommand", cmd, "-TimeoutSeconds", str(timeout)],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"guarded ssh failed rc={proc.returncode}: {cmd}\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout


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


def fetch_top_level() -> None:
    DEST.mkdir(parents=True, exist_ok=True)
    files = [
        "checkpoint.json", "config_snapshot.json", "cost_accounting.json",
        "cycle_cost_breakdown.csv", "cycle_cost_breakdown.json", "driver.log.jsonl",
        "full_history.csv", "full_history.json", "manifest.json", "run_summary.json",
        f"submit_{JOB_NAME}.log",
    ]
    rels = [f for f in files if run_ssh(f"test -f {REMOTE_DIR}/{f} && echo {f} || true").strip() == f]
    slug = "c1_postpeak_top"
    tmp = f"/tmp/{slug}.tgz"
    try:
        run_ssh(f"tar -czf {tmp} -C {REMOTE_DIR} " + " ".join(rels))
        b64 = run_ssh(f"base64 -w 0 {tmp}").strip()
    finally:
        try:
            run_ssh(f"rm -f {tmp}")
        except Exception:
            pass
    raw = base64.b64decode(b64)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tf:
        tf.extractall(DEST)
    # qstat xf
    qs = run_ssh(f"qstat -xf {JOB_ID}")
    (DEST / f"qstat_xf_{JOB_ID}.txt").write_text(qs, encoding="utf-8")


def fetch_attempt_files(attempt_ids: list[str]) -> list[str]:
    avail_raw = run_ssh(
        f"ls -1 {REMOTE_DIR}/attempts/*/mesh_damage_snapshot.json {REMOTE_DIR}/attempts/*/prepare_meta.json "
        f"{REMOTE_DIR}/attempts/*/uel_energy_balance.csv 2>/dev/null || true"
    )
    avail = set()
    prefix = REMOTE_DIR.rstrip("/") + "/"
    for ln in avail_raw.splitlines():
        s = ln.strip()
        if s.startswith(prefix):
            avail.add(s[len(prefix):])
    rels = []
    for aid in attempt_ids:
        for fn in ("mesh_damage_snapshot.json", "prepare_meta.json", "uel_energy_balance.csv"):
            rel = f"attempts/{aid}/{fn}"
            if rel in avail:
                rels.append(rel)
    if not rels:
        return []
    slug = "c1_postpeak_att"
    tmp = f"/tmp/{slug}.tgz"
    try:
        run_ssh(f"tar -czf {tmp} -C {REMOTE_DIR} " + " ".join(rels))
        b64 = run_ssh(f"base64 -w 0 {tmp}").strip()
    finally:
        try:
            run_ssh(f"rm -f {tmp}")
        except Exception:
            pass
    raw = base64.b64decode(b64)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tf:
        tf.extractall(DEST)
    return rels


def render_cycle(aid: str, row: dict[str, Any], outdir: Path) -> tuple[str, str]:
    sp = DEST / "attempts" / aid / "mesh_damage_snapshot.json"
    s = json.loads(sp.read_text(encoding="utf-8"))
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
    tip = s.get("tip_xy_mm") or [None, None]
    cyc = row.get("cycle")
    label = (f"C1 POSTPEAK cycle {cyc} ({aid}, RF2={float(row['rf2_end_kN']):.6f} kN = "
             f"{float(row['rf2_pct_of_peak']):.4f}% peak, adv={float(row['advance_mm']):.3g} mm, max_d={row.get('max_d_end')})")
    fig, ax = plt.subplots(figsize=(6.0, 6.0), dpi=130)
    ax.add_collection(PolyCollection(polys, facecolors="white", edgecolors="#1f1f1f", linewidths=0.12, antialiased=True))
    ax.set_xlim(0.0, 1.0); ax.set_ylim(0.0, 1.0); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{label}\nmesh-only ({len(polys)} elems)", fontsize=7.6)
    fig.tight_layout()
    mp = outdir / f"C1_POSTPEAK_cycle{int(cyc):02d}_mesh_only.png"
    fig.savefig(mp, bbox_inches="tight", facecolor="white"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.0, 6.0), dpi=130)
    pc = PolyCollection(polys, array=np.asarray(dvals, dtype=float), cmap="viridis",
                        norm=Normalize(0.0, 1.0), edgecolors="none", linewidths=0.0, antialiased=False)
    ax.add_collection(pc)
    if tip[0] is not None:
        ax.plot(float(tip[0]), float(tip[1]), marker="*", color="#ff2d2d", markersize=10, zorder=6)
    ax.set_xlim(0.0, 1.0); ax.set_ylim(0.0, 1.0); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{label}\ndamage-only (no mesh edges)", fontsize=7.6)
    cb = fig.colorbar(pc, ax=ax, fraction=0.046, pad=0.03, label="damage d"); cb.ax.tick_params(labelsize=6)
    fig.tight_layout()
    dp = outdir / f"C1_POSTPEAK_cycle{int(cyc):02d}_damage_only.png"
    fig.savefig(dp, bbox_inches="tight", facecolor="white"); plt.close(fig)
    return str(mp.relative_to(ROOT)).replace("\\", "/"), str(dp.relative_to(ROOT)).replace("\\", "/")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-fetch", action="store_true")
    args = ap.parse_args()
    if not args.skip_fetch:
        fetch_top_level()

    hist = json.loads((DEST / "full_history.json").read_text(encoding="utf-8"))["rows"]
    summary = json.loads((DEST / "run_summary.json").read_text(encoding="utf-8"))
    acc = [r for r in hist if r["kind"] == "COARSE_DONOR" or (r["kind"] == "CYCLE_ATTEMPT" and r.get("accepted") is True)]
    new_acc = [r for r in acc if r.get("kind") == "CYCLE_ATTEMPT" and int(r.get("resume_epoch") or 0) >= 2]
    all_attempts = [r for r in hist if r.get("kind") == "CYCLE_ATTEMPT"]

    # select key attempts: resume donor c11 + new peak + evenly spaced new cycles + final + any rejected/snap
    peak_row = max(acc, key=lambda r: float(r["rf2_end_kN"]))
    final_row = acc[-1]
    sel = {}
    for r in acc:
        if r.get("attempt_id") == "cycle11_att01_h0":
            sel[r["attempt_id"]] = r
    sel[peak_row["attempt_id"]] = peak_row
    sel[final_row["attempt_id"]] = final_row
    if new_acc:
        n = len(new_acc)
        idxs = sorted(set([0, n - 1] + [int(round(k * (n - 1) / 5)) for k in range(1, 5)] if n > 1 else [0]))
        for i in idxs:
            sel[new_acc[i]["attempt_id"]] = new_acc[i]
    for r in all_attempts:
        if r.get("accepted") is not True and int(r.get("resume_epoch") or 0) >= 2:
            sel[r["attempt_id"]] = r
    attempt_ids = sorted(sel.keys())
    if not args.skip_fetch:
        fetch_attempt_files(attempt_ids)
    available = {a for a in attempt_ids if (DEST / "attempts" / a / "mesh_damage_snapshot.json").is_file()}
    render_rows = [r for r in hist if r.get("attempt_id") in available]
    render_rows.sort(key=lambda r: (int(r.get("cycle") or 0), str(r.get("attempt_id"))))
    SEO_DIR.mkdir(parents=True, exist_ok=True)
    images = []
    for r in render_rows:
        mp, dp = render_cycle(r["attempt_id"], r, SEO_DIR)
        images.append({"attempt_id": r["attempt_id"], "cycle": r.get("cycle"),
                       "status": r.get("status"), "mesh_only_png": mp, "damage_only_png": dp})

    # RF-u CSV from (0,0)
    csv_rows = []
    csv_path = HERE / "C1_V21DISC4L0_POSTPEAK_RF_u_20261225.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["seq", "cycle", "attempt_id", "status", "resume_epoch", "advance_mm", "u2_end_mm",
                    "rf2_end_kN", "rf2_pct_of_peak", "max_d_end", "tip_x_mm", "tip_y_mm",
                    "rf2_hold_end_jump_pct", "elems", "d_healing_count", "h_healing_count", "severance_reached"])
        w.writerow([0, 0, "origin", "ORIGIN", 0, "", 0.0, 0.0, 0.0, "", "", "", "", "", "", "", ""])
        for r in acc:
            w.writerow([r.get("seq"), r.get("cycle"), r.get("attempt_id"), r.get("status"),
                        r.get("resume_epoch"), r.get("advance_mm"), r.get("u2_end_mm"), r.get("rf2_end_kN"),
                        r.get("rf2_pct_of_peak"), r.get("max_d_end"), r.get("tip_x_mm"), r.get("tip_y_mm"),
                        r.get("rf2_hold_end_jump_pct"), r.get("elems"), r.get("d_healing_count"),
                        r.get("h_healing_count"), r.get("severance_reached")])
    # comparison
    normal_rows = list(csv.DictReader(FIXED_CSV.open(encoding="utf-8")))
    npts = [(float(r["u2_mm"]), float(r["rf2_kn"])) for r in normal_rows]
    n_peak = max(npts, key=lambda p: p[1]); n_term = npts[-1]
    n_area = trapz(npts)
    dpts = [(float(r["u2_end_mm"]), float(r["rf2_end_kN"])) for r in acc]
    d_peak = max(dpts, key=lambda p: p[1]); d_term = dpts[-1]
    common_u = min(d_term[0], n_term[0])
    d_area_common = area_up_to(dpts, common_u)
    n_area_common = area_up_to(npts, common_u)
    d_area_from_origin_linear = trapz([(0.0, 0.0)] + dpts)
    # energy residual trajectory
    W = 0.0; prev = (0.0, 0.0); res = []
    for r in acc:
        u = float(r["u2_end_mm"]); f = float(r["rf2_end_kN"])
        W += 0.5 * (prev[1] + f) * (u - prev[0])
        el = float(r["e_el_end_kNmm"]); fr = float(r["e_fr_end_kNmm"])
        prev = (u, f)
        res.append({"cycle": r.get("cycle"), "attempt_id": r.get("attempt_id"), "status": r.get("status"),
                    "u2_end_mm": u, "rf2_end_kN": f, "W_ext_kNmm": W,
                    "E_el_plus_E_fr_kNmm": el + fr, "energy_residual_kNmm": W - (el + fr),
                    "energy_residual_pct_W": 100.0 * (W - (el + fr)) / W if W > 0 else None})
    key = sorted(new_acc, key=lambda r: int(r.get("cycle") or 0))
    fixed_energy = json.loads(FIXED_ENERGY_JSON.read_text(encoding="utf-8")) if FIXED_ENERGY_JSON.is_file() else {}
    max_hold_new = max((abs(float(r.get("rf2_hold_end_jump_pct") or 0.0)) for r in new_acc), default=None)
    snaps_new = [r for r in all_attempts if int(r.get("resume_epoch") or 0) >= 2 and r.get("snap_exception_applied")]
    rejects_new = [r for r in all_attempts if int(r.get("resume_epoch") or 0) >= 2 and r.get("accepted") is not True]
    out = {
        "schema": "C1_V21DISC4L0_POSTPEAK_HARVEST_V1",
        "job_id": JOB_ID, "job_name": JOB_NAME,
        "summary": summary,
        "fixed_reference_1430160": {
            "peak": {"u2_mm": n_peak[0], "rf2_kN": n_peak[1]},
            "terminal": {"u2_mm": n_term[0], "rf2_kN": n_term[1], "pct_peak": 100.0 * n_term[1] / n_peak[1]},
            "rf_u_area_full_kNmm": n_area,
            "energy_residual_frames": fixed_energy,
        },
        "adaptive_postpeak": {
            "accepted_cycles_total": len([r for r in acc if r.get("kind") == "CYCLE_ATTEMPT"]),
            "new_resumed_cycles": len(new_acc),
            "peak": {"cycle": peak_row.get("cycle"), "attempt_id": peak_row.get("attempt_id"),
                     "u2_mm": d_peak[0], "rf2_kN": d_peak[1],
                     "pct_of_fixed_peak": 100.0 * d_peak[1] / n_peak[1]},
            "terminal": {"cycle": final_row.get("cycle"), "attempt_id": final_row.get("attempt_id"),
                         "u2_mm": d_term[0], "rf2_kN": d_term[1],
                         "pct_of_peak": 100.0 * d_term[1] / d_peak[1]},
            "rf_u_area_from_origin_linear_kNmm": d_area_from_origin_linear,
            "rf_u_area_common_range_kNmm": {"u_max": common_u, "adaptive": d_area_common,
                                             "fixed": n_area_common,
                                             "ratio_adaptive_over_fixed": d_area_common / n_area_common},
            "max_hold_jump_pct_new": max_hold_new,
            "snap_exception_applied_new": len(snaps_new),
            "rejected_attempts_new": len(rejects_new),
            "energy_residual_key_cycles": {str(r["cycle"]): r for r in res
                                            if r["attempt_id"] in sel or r["cycle"] in (11, 12, 13, 20, 21, 22, 40)},
            "energy_residual_terminal": res[-1],
            "energy_residual_peak": next((r for r in res if r["attempt_id"] == peak_row.get("attempt_id")), None),
            "gates_unchanged": {"hold_gate_pct": 5.0, "severance_rf2_fraction_of_peak": 0.05,
                               "max_halvings": 3, "snap_exception_enabled": False},
        },
        "rf_u_csv": str(csv_path.relative_to(ROOT)).replace("\\", "/"),
        "rf_u_csv_sha256": sha256_file(csv_path),
        "key_images": images,
        "harvested_attempt_ids": attempt_ids,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    term = out["adaptive_postpeak"]["terminal"]
    pk = out["adaptive_postpeak"]["peak"]
    comm = out["adaptive_postpeak"]["rf_u_area_common_range_kNmm"]
    pk_er = (out["adaptive_postpeak"]["energy_residual_peak"] or {}).get("energy_residual_pct_W")
    pk_er_s = f"{pk_er:.3f}" if pk_er is not None else "n/a"
    md = f"""# Case 1 V21DISC4L0 POSTPEAK harvest (job {JOB_ID})

Status: {summary.get('status')} / {summary.get('termination_reason')}; accepted cycles total {out['adaptive_postpeak']['accepted_cycles_total']} (new resumed {out['adaptive_postpeak']['new_resumed_cycles']}); new rejected attempts {out['adaptive_postpeak']['rejected_attempts_new']}; new snap-exception accepted {out['adaptive_postpeak']['snap_exception_applied_new']}.

| metric | adaptive POSTPEAK | fixed Normal 1430160 | delta |
|---|---|---|---|
| peak RF2 (kN) | {pk['rf2_kN']:.8f} @ u2 {pk['u2_mm']:.6f} (c{pk['cycle']}) | {n_peak[1]:.8f} @ u2 {n_peak[0]:.10f} | {100.0*pk['rf2_kN']/n_peak[1]-100.0:+.3f}% |
| terminal RF2 (kN) | {term['rf2_kN']:.10f} @ u2 {term['u2_mm']:.6f} ({term['pct_of_peak']:.4f}% peak) | {n_term[1]:.10f} @ u2 {n_term[0]:.6f} ({100.0*n_term[1]/n_peak[1]:.4f}% peak) | RF {100.0*term['rf2_kN']/n_term[1]-100.0:+.2f}% |
| RF-u area common u2[0,{common['u_max']:.5f}] (kN*mm) | {comm['adaptive']:.6f} | {comm['fixed']:.6f} | ratio {comm['ratio_adaptive_over_fixed']:.4f} |
| RF-u area from origin (linear donor ramp) (kN*mm) | {out['adaptive_postpeak']['rf_u_area_from_origin_linear_kNmm']:.6f} | {n_area:.6f} | ratio {out['adaptive_postpeak']['rf_u_area_from_origin_linear_kNmm']/n_area:.4f} |
| energy residual peak (% W) | {pk_er_s} | +0.118% (Step-1 inc220 formula) | - |
| energy residual terminal (% W) | {out['adaptive_postpeak']['energy_residual_terminal']['energy_residual_pct_W']:.3f} | +5.607% (Step-2 inc500 formula) | - |

RF-u CSV: `{out['rf_u_csv']}` (sha256 {out['rf_u_csv_sha256']}).
"""
    OUT_MD.write_text(md, encoding="utf-8")
    print(json.dumps({"status": summary.get("status"), "terminal": term, "peak": pk,
                      "common_area": comm, "images": len(images)}, indent=2))


if __name__ == "__main__":
    main()
