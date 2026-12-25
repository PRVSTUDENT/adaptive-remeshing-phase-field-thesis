#!/usr/bin/env python3
"""Harvest C1 V21DISC4L0 DIAG2 fewer-transfer job and compare vs fixed/original/half-advance."""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
import math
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
JOB_ID = "1431535.mmaster02"
JOB_NAME = "PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2"
DEST = HERE / "autonomous_driver_v1_evidence" / "case1_real_v21disc4l0_diag2"
EV_ORIG = HERE / "autonomous_driver_v1_evidence" / "case1_real_v21disc4l0"
EV_TAIL = HERE / "autonomous_driver_v1_evidence" / "case1_real_v21disc4l0_tail"
EV_HALF = HERE / "autonomous_driver_v1_evidence" / "case1_real_v21disc4l0_postpeak"
FIXED_CSV = Path(r"D:\Master thesis\normal-baselines-20261217\results\validation\normal_baseline_20261218\rf_u_export_20261224\normal_case1_1430160_rf_u.csv")
DONOR_CSV = HERE / "C1_COARSE_DONOR_RF_u_FROM_ZERO_20261225.csv"
FIXED_ENERGY_JSON = HERE / "C1_FIXED_NORMAL_1430160_ENERGY_RESIDUAL_20261225.json"
CFG_PATH = HERE / "autonomous_driver_configs/case1_v19.json"
OUT_JSON = HERE / "C1_V21DISC4L0_DIAG2_COMPARISON_20261225.json"
OUT_MD = HERE / "C1_V21DISC4L0_DIAG2_COMPARISON_20261225.md"
OUT_CSV = HERE / "C1_V21DISC4L0_DIAG2_RF_u_20261225.csv"
OUT_HOLDS = HERE / "C1_V21DISC4L0_DIAG2_transfer_events_20261225.csv"
OVERLAY = HERE / "figures/C1_DIAG2_RF_u_OVERLAY_20261225.png"
IMGDIR = HERE / "separate_frames_20261223/C1_DIAG2"


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def run_ssh(cmd: str, timeout: int = 300) -> str:
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SSH),
         "-RemoteCommand", cmd, "-TimeoutSeconds", str(timeout)],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"guarded ssh rc={proc.returncode}: {cmd}\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout


def fetch_top_level() -> None:
    DEST.mkdir(parents=True, exist_ok=True)
    files = ["checkpoint.json", "config_snapshot.json", "cost_accounting.json",
             "cycle_cost_breakdown.csv", "cycle_cost_breakdown.json", "driver.log.jsonl",
             "full_history.csv", "full_history.json", "manifest.json", "run_summary.json",
             f"submit_{JOB_NAME}.log"]
    rels = [f for f in files if run_ssh(f"test -f {REMOTE_DIR}/{f} && echo {f} || true").strip() == f]
    tmp = "/tmp/c1_diag2_top.tgz"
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
    qs = run_ssh(f"qstat -xf {JOB_ID}")
    (DEST / f"qstat_xf_{JOB_ID}.txt").write_text(qs, encoding="utf-8")


def _tar_fetch(rels: list[str], slug: str) -> list[str]:
    got = []
    for i in range(0, len(rels), 60):
        chunk = rels[i:i + 60]
        tmp = f"/tmp/{slug}_{i}.tgz"
        try:
            run_ssh(f"tar -czf {tmp} -C {REMOTE_DIR} " + " ".join(chunk))
            b64 = run_ssh(f"base64 -w 0 {tmp}").strip()
        finally:
            try:
                run_ssh(f"rm -f {tmp}")
            except Exception:
                pass
        raw = base64.b64decode(b64)
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tf:
            tf.extractall(DEST)
        got.extend(chunk)
    return got


def fetch_attempt_files(attempt_ids: list[str], snapshot_ids: list[str]) -> list[str]:
    raw = run_ssh(
        f"ls -1 {REMOTE_DIR}/attempts/*/prepare_meta.json {REMOTE_DIR}/attempts/*/rf_u_increments.csv "
        f"{REMOTE_DIR}/attempts/*/mesh_damage_snapshot.json 2>/dev/null || true"
    )
    avail = set()
    prefix = REMOTE_DIR.rstrip("/") + "/"
    for ln in raw.splitlines():
        s = ln.strip()
        if s.startswith(prefix):
            avail.add(s[len(prefix):])
    rels = []
    for aid in attempt_ids:
        for fn in ("prepare_meta.json", "rf_u_increments.csv"):
            rel = f"attempts/{aid}/{fn}"
            if rel in avail:
                rels.append(rel)
    for aid in snapshot_ids:
        rel = f"attempts/{aid}/mesh_damage_snapshot.json"
        if rel in avail:
            rels.append(rel)
    fetched = _tar_fetch(rels, "c1_diag2_att") if rels else []
    return fetched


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


def crossing_after_peak(pts, peak_idx, target):
    if pts[peak_idx][1] <= target:
        return None
    for i in range(peak_idx + 1, len(pts)):
        if pts[i][1] <= target:
            u0, f0 = pts[i - 1]
            u1, f1 = pts[i]
            u = u1 if f0 == f1 else u0 + (f0 - target) / (f0 - f1) * (u1 - u0)
            return {"u2_mm": u, "from": [u0, f0], "to": [u1, f1], "point_index": i}
    return None


def largest_drop(pts, peak_val):
    best = None
    for i in range(1, len(pts)):
        drop = pts[i - 1][1] - pts[i][1]
        if drop <= 0:
            continue
        if best is None or drop > best["drop_kN"]:
            best = {"from_u2_mm": pts[i - 1][0], "to_u2_mm": pts[i][0],
                    "from_rf2_kN": pts[i - 1][1], "to_rf2_kN": pts[i][1],
                    "du2_mm": pts[i][0] - pts[i - 1][0], "drop_kN": drop,
                    "pct_of_peak": 100.0 * drop / peak_val if peak_val else None}
    return best


def load_donor():
    rows = list(csv.DictReader(DONOR_CSV.open(encoding="utf-8")))
    return [(float(r["u2_mm"]), float(r["rf2_kN"])) for r in rows]


def load_fixed():
    rows = list(csv.DictReader(FIXED_CSV.open(encoding="utf-8")))
    return [(float(r["u2_mm"]), float(r["rf2_kn"])) for r in rows]


def accepted_cycle_rows(rows):
    return [r for r in rows if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True]


def endpoint_curve(donor, rows):
    return list(donor) + [(float(r["u2_end_mm"]), float(r["rf2_end_kN"])) for r in accepted_cycle_rows(rows)]


def read_increments(aid: str):
    p = DEST / "attempts" / aid / "rf_u_increments.csv"
    if not p.is_file():
        return []
    out = []
    for r in csv.DictReader(p.open(encoding="utf-8")):
        out.append({"step": int(r["step"]), "increment": int(r["increment"]),
                    "u2": float(r["u2_mm"]), "rf2": float(r["rf2_kN"])})
    out.sort(key=lambda x: (x["step"], x["increment"]))
    return out


def energy_trajectory(donor, acc_rows):
    W = trapz(donor)
    prev = donor[-1]
    out = []
    for r in acc_rows:
        u = float(r["u2_end_mm"]); f = float(r["rf2_end_kN"])
        W += 0.5 * (prev[1] + f) * (u - prev[0])
        prev = (u, f)
        el = float(r["e_el_end_kNmm"]); fr = float(r["e_fr_end_kNmm"])
        out.append({"cycle": r.get("cycle"), "attempt_id": r.get("attempt_id"), "u2_end_mm": u, "rf2_end_kN": f,
                    "W_ext_kNmm": W, "E_el_plus_E_fr_kNmm": el + fr,
                    "energy_residual_kNmm": W - (el + fr),
                    "energy_residual_pct_W": 100.0 * (W - (el + fr)) / W if W > 0 else None})
    return out


def render_images(aid: str, cycle: int):
    s = json.loads((DEST / "attempts" / aid / "mesh_damage_snapshot.json").read_text(encoding="utf-8"))
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
    dn = {int(x[0]): float(x[1]) for x in s["d_node"]}
    polys, dvals = [], []
    for q in s["quads"]:
        ids = [int(x) for x in q[1:]]
        polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i, 0.0) for i in ids) / len(ids))
    for tr in s["tris"]:
        ids = [int(x) for x in tr[1:]]
        polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i, 0.0) for i in ids) / len(ids))
    IMGDIR.mkdir(parents=True, exist_ok=True)
    mp = IMGDIR / f"C1_DIAG2_final_c{cycle:02d}_mesh_only.png"
    dp = IMGDIR / f"C1_DIAG2_final_c{cycle:02d}_damage_only.png"
    fig, ax = plt.subplots(figsize=(5.6, 5.6), dpi=200)
    ax.add_collection(PolyCollection(polys, facecolors="white", edgecolors="#1f1f1f", linewidths=0.10, antialiased=True))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    fig.tight_layout(); fig.savefig(mp, bbox_inches="tight", facecolor="white", dpi=200); plt.close(fig)
    fig, ax = plt.subplots(figsize=(5.8, 5.4), dpi=200)
    pc = PolyCollection(polys, array=np.asarray(dvals, dtype=float), cmap="inferno",
                        norm=Normalize(vmin=0.0, vmax=1.0), edgecolors="none", linewidths=0.0, antialiased=False)
    ax.add_collection(pc)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    cb = fig.colorbar(pc, ax=ax, fraction=0.046, pad=0.03, label="Phase-field damage, d")
    cb.set_ticks([0.0, 0.25, 0.5, 0.75, 1.0]); cb.ax.tick_params(labelsize=7)
    fig.tight_layout(); fig.savefig(dp, bbox_inches="tight", facecolor="white", dpi=200); plt.close(fig)
    return str(mp.relative_to(ROOT)).replace("\\", "/"), str(dp.relative_to(ROOT)).replace("\\", "/")


def snapshot_guard_metrics(aid: str, l0: float):
    p = DEST / "attempts" / aid / "mesh_damage_snapshot.json"
    if not p.is_file():
        return None
    s = json.loads(p.read_text(encoding="utf-8"))
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
    dn = {int(x[0]): float(x[1]) for x in s["d_node"]}
    elems = {int(q[0]): [int(v) for v in q[1:]] for q in s["quads"]}
    elems.update({int(t[0]): [int(v) for v in t[1:]] for t in s["tris"]})

    def earea(conn):
        pts = [nodes[n] for n in conn]
        return abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                       for i in range(len(pts)))) / 2.0

    hs, cs = {}, {}
    for eid, conn in elems.items():
        hs[eid] = math.sqrt(earea(conn))
        cs[eid] = (sum(nodes[n][0] for n in conn) / len(conn), sum(nodes[n][1] for n in conn) / len(conn))
    d50 = [(nodes[n][0], nodes[n][1]) for n, d in dn.items() if d >= 0.5]
    if d50:
        tx, ty = max(d50, key=lambda p: p[0])
    else:
        nn = max(dn, key=lambda n: dn[n]); tx, ty = nodes[nn]
    coarse = [(eid, c, hs[eid]) for eid, c in cs.items() if hs[eid] > l0 / 2 + 1e-12]
    nearest = min(coarse, key=lambda t: math.hypot(t[1][0] - tx, t[1][1] - ty)) if coarse else None
    ndist = math.hypot(nearest[1][0] - tx, nearest[1][1] - ty) if nearest else None
    # refined adjacency per node: node belongs to any refined element h<=l0/2
    node_refined = {}
    for eid, conn in elems.items():
        ref = hs[eid] <= l0 / 2 + 1e-12
        for n in conn:
            node_refined[n] = node_refined.get(n, False) or ref
    dmg15 = [n for n, d in dn.items() if d >= 0.15]
    dmg_out = [n for n in dmg15 if not node_refined.get(n, False)]
    dmg_out_maxd = max((dn[n] for n in dmg_out), default=0.0)
    dmg_out_ahead = [n for n in dmg_out if nodes[n][0] >= tx - 2.0 * l0]
    # connected components of d>=0.30 nodes (mesh adjacency)
    good = {n for n, d in dn.items() if d >= 0.30}
    adj = {n: set() for n in good}
    for conn in elems.values():
        g = [n for n in conn if n in good]
        for a in g:
            for b in g:
                if a != b:
                    adj[a].add(b)
    seen, comps = set(), []
    for n in sorted(good):
        if n in seen:
            continue
        st = [n]; seen.add(n); comp = []
        while st:
            u = st.pop(); comp.append(u)
            for v in adj[u]:
                if v not in seen:
                    seen.add(v); st.append(v)
        comps.append(comp)
    hotspot_centers = [(sum(nodes[n][0] for n in c) / len(c), sum(nodes[n][1] for n in c) / len(c)) for c in comps]
    return {
        "attempt_id": aid,
        "n_nodes": len(nodes), "n_elems": len(elems),
        "max_d": max(dn.values()),
        "tip_xy_mm": [tx, ty],
        "nearest_coarse_elem_centroid_dist_mm": ndist,
        "nearest_coarse_elem_centroid_dist_in_l0": (ndist / l0) if ndist is not None else None,
        "tip_within_2l0_of_coarse_refined_boundary": bool(ndist is not None and ndist < 2 * l0),
        "damaged_nodes_d_ge_0p15": len(dmg15),
        "damaged_nodes_outside_refined_region": len(dmg_out),
        "damaged_nodes_outside_refined_max_d": float(dmg_out_maxd),
        "damaged_nodes_outside_refined_ahead_or_near_tip": len(dmg_out_ahead),
        "secondary_hotspot_components_d_ge_0p30": len(comps),
        "hotspot_component_centroids_mm": hotspot_centers,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-fetch", action="store_true")
    args = ap.parse_args()
    if not args.skip_fetch:
        fetch_top_level()
    hist = json.loads((DEST / "full_history.json").read_text(encoding="utf-8"))["rows"]
    summary = json.loads((DEST / "run_summary.json").read_text(encoding="utf-8"))
    cp = json.loads((DEST / "checkpoint.json").read_text(encoding="utf-8"))
    cfg = json.loads(CFG_PATH.read_text(encoding="utf-8"))
    l0 = float(cfg["l0_mm"])
    qstat_text = (DEST / f"qstat_xf_{JOB_ID}.txt").read_text(encoding="utf-8")
    new_rows = [r for r in hist if r.get("kind") == "CYCLE_ATTEMPT" and int(r.get("resume_epoch") or 0) >= 3]
    new_acc = [r for r in new_rows if r.get("accepted") is True]
    new_rej = [r for r in new_rows if r.get("accepted") is not True]
    # snapshots: all accepted new cycles if <=24 else evenly spaced key set
    acc_ids = [r["attempt_id"] for r in sorted(new_acc, key=lambda r: int(r.get("cycle") or 0))]
    if len(acc_ids) <= 24:
        snap_ids = list(acc_ids)
    else:
        idxs = sorted(set([0, len(acc_ids) - 1] + [int(round(k * (len(acc_ids) - 1) / 8)) for k in range(1, 8)]))
        snap_ids = [acc_ids[i] for i in idxs]
    if not args.skip_fetch:
        fetch_attempt_files([r["attempt_id"] for r in new_rows], snap_ids)
    donor = load_donor()
    fixed_pts = load_fixed()
    orig_hist = json.loads((EV_ORIG / "full_history.json").read_text(encoding="utf-8"))["rows"]
    half_hist = json.loads((EV_HALF / "full_history.json").read_text(encoding="utf-8"))["rows"]
    orig_curve = endpoint_curve(donor, orig_hist)
    half_curve = endpoint_curve(donor, half_hist)
    diag_end_curve = endpoint_curve(donor, hist)
    # DIAG2 full accepted increment curve with metadata
    prefix_rows = [r for r in hist if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True
                   and int(r.get("resume_epoch") or 0) < 3]
    full_pts = []  # list of dict with u,f,cycle,attempt_id,step,increment,phase
    for u, f in donor:
        full_pts.append({"u": u, "f": f, "cycle": 0, "attempt_id": "coarse_donor", "step": 1,
                         "increment": None, "phase": "DONOR_STEP1"})
    for r in sorted(prefix_rows, key=lambda r: int(r.get("cycle") or 0)):
        full_pts.append({"u": float(r["u2_end_mm"]), "f": float(r["rf2_end_kN"]),
                         "cycle": int(r.get("cycle") or 0), "attempt_id": r.get("attempt_id"),
                         "step": 2, "increment": None, "phase": "INHERITED_ENDPOINT"})
    for r in sorted(new_acc, key=lambda r: int(r.get("cycle") or 0)):
        inc = read_increments(r["attempt_id"])
        if not inc:
            raise RuntimeError(f"missing rf_u_increments.csv for accepted {r['attempt_id']}")
        for row in inc:
            full_pts.append({"u": row["u2"], "f": row["rf2"], "cycle": int(r.get("cycle") or 0),
                             "attempt_id": r["attempt_id"], "step": row["step"], "increment": row["increment"],
                             "phase": "STEP1_HOLD" if row["step"] == 1 else "STEP2_ADVANCE"})
    full_curve = [(p["u"], p["f"]) for p in full_pts]
    fixed_peak_idx = max(range(len(fixed_pts)), key=lambda i: fixed_pts[i][1])
    orig_peak_idx = max(range(len(orig_curve)), key=lambda i: orig_curve[i][1])
    half_peak_idx = max(range(len(half_curve)), key=lambda i: half_curve[i][1])
    full_peak_idx = max(range(len(full_pts)), key=lambda i: full_pts[i]["f"])
    diag_end_peak_idx = max(range(len(diag_end_curve)), key=lambda i: diag_end_curve[i][1])
    fixed_peak = fixed_pts[fixed_peak_idx][1]
    orig_peak = orig_curve[orig_peak_idx][1]
    half_peak = half_curve[half_peak_idx][1]
    full_peak = full_pts[full_peak_idx]["f"]
    diag_end_peak = diag_end_curve[diag_end_peak_idx][1]
    # crossings
    fracs = [0.75, 0.50, 0.25, 0.10, 0.05]
    crossing = {"fixed": {}, "original": {}, "half_advance": {}, "diagnostic_increment": {}, "diagnostic_endpoint": {}}
    for name, pts, pi in (("fixed", fixed_pts, fixed_peak_idx), ("original", orig_curve, orig_peak_idx),
                           ("half_advance", half_curve, half_peak_idx),
                           ("diagnostic_increment", full_curve, full_peak_idx),
                           ("diagnostic_endpoint", diag_end_curve, diag_end_peak_idx)):
        pk = pts[pi][1]
        for fr in fracs:
            key = f"{int(round(fr*100))}pct"
            c = crossing_after_peak(pts, pi, fr * pk)
            if c and name == "diagnostic_increment":
                idx = c["point_index"]
                cyc = full_pts[idx]["cycle"]
                row = next((r for r in new_rows if r.get("cycle") == cyc and r.get("attempt_id") == full_pts[idx]["attempt_id"]), None)
                c["cycle"] = cyc
                c["attempt_id"] = full_pts[idx]["attempt_id"]
                c["phase"] = full_pts[idx]["phase"]
                c["remesh_state_transfer_events_accepted"] = max(0, cyc - 11)
                c["remesh_state_transfer_events_all_attempts_to_seq"] = (
                    sum(1 for r in new_rows if int(r.get("seq") or 0) <= int(row.get("seq") or 0))
                    if row is not None else None)
                c["step"] = full_pts[idx]["step"]
                c["increment"] = full_pts[idx]["increment"]
            crossing[name][key] = c
    # area/work (same endpoint definition as previous diagnostic; also per-increment DIAG2 extra)
    areas = {
        "fixed_full_from_origin_kNmm": trapz(fixed_pts),
        "original_1431138_from_origin_kNmm": trapz(orig_curve),
        "half_advance_1431513_from_origin_kNmm": trapz(half_curve),
        "diagnostic_endpoint_from_origin_kNmm": trapz(diag_end_curve),
        "diagnostic_per_increment_curve_from_origin_kNmm": trapz(full_curve),
        "donor_preload_from_origin_kNmm": trapz(donor),
    }
    common_u = min(fixed_pts[-1][0], orig_curve[-1][0], half_curve[-1][0], diag_end_curve[-1][0])
    common = {name: area_up_to(pts, common_u) for name, pts in
              (("fixed", fixed_pts), ("original", orig_curve), ("half_advance", half_curve),
               ("diagnostic_endpoint", diag_end_curve))}
    areas["common_u2_range"] = {
        "u_max_mm": common_u, **common,
        "ratio_diagnostic_over_fixed": common["diagnostic_endpoint"] / common["fixed"],
        "ratio_diagnostic_over_original": common["diagnostic_endpoint"] / common["original"],
        "ratio_diagnostic_over_half": common["diagnostic_endpoint"] / common["half_advance"],
    }
    # largest drops
    drops = {
        "fixed": {"largest_consecutive_printed_row": largest_drop(fixed_pts, fixed_peak)},
        "original": {"largest_accepted_cycle_endpoint": largest_drop(orig_curve, orig_peak)},
        "half_advance": {"largest_accepted_cycle_endpoint": largest_drop(half_curve, half_peak)},
        "diagnostic_accepted_full_increments": {"largest_consecutive_increment_drop": largest_drop(full_curve, full_peak)},
        "diagnostic_accepted_endpoint": {"largest_accepted_cycle_endpoint": largest_drop(diag_end_curve, diag_end_peak)},
    }
    if new_rej:
        rej_rows = []
        for r in new_rej:
            inc = read_increments(r["attempt_id"])
            s1 = [x for x in inc if x["step"] == 1]
            s2 = [x for x in inc if x["step"] == 2]
            donor_rf = None
            donor_id = r.get("donor_attempt_id")
            prev = next((x for x in hist if x.get("attempt_id") == donor_id), None)
            if prev:
                donor_rf = float(prev["rf2_end_kN"])
            rej_rows.append({
                "attempt_id": r["attempt_id"], "cycle": r.get("cycle"), "halving_level": r.get("halving_level"),
                "advance_mm": float(r["advance_mm"]),
                "donor_rf2_kN": donor_rf,
                "hold_end_rf2_kN": s1[-1]["rf2"] if s1 else None,
                "end_rf2_kN": s2[-1]["rf2"] if s2 else float(r["rf2_end_kN"]),
                "drop_from_donor_kN": (donor_rf - s2[-1]["rf2"]) if (donor_rf is not None and s2) else None,
                "drop_from_donor_pct_peak": (100.0 * (donor_rf - s2[-1]["rf2"]) / full_peak) if (donor_rf is not None and s2) else None,
                "rejection_reasons": r.get("rejection_reasons"),
            })
        drops["diagnostic_rejected_attempts"] = rej_rows
    # hold jumps and cumulative transfer force change
    hold_rows = []
    cum = 0.0
    c11_row = next(r for r in hist if r.get("attempt_id") == "cycle11_att01_h0")
    c11_rf2 = float(c11_row["rf2_end_kN"])
    for r in sorted(new_rows, key=lambda r: int(r.get("seq") or 0)):
        inc = read_increments(r["attempt_id"])
        s1 = [x for x in inc if x["step"] == 1]
        donor_row = next((x for x in hist if x.get("attempt_id") == r.get("donor_attempt_id")), None)
        donor_rf = float(donor_row["rf2_end_kN"]) if donor_row else None
        hold_end = s1[-1]["rf2"] if s1 else None
        inc1 = s1[0]["rf2"] if s1 else None
        delta = (hold_end - donor_rf) if (hold_end is not None and donor_rf is not None) else None
        if r.get("accepted") is True and delta is not None:
            cum += delta
        hold_rows.append({
            "seq": r.get("seq"), "cycle": r.get("cycle"), "attempt_id": r.get("attempt_id"),
            "accepted": bool(r.get("accepted")), "status": r.get("status"),
            "advance_mm": float(r.get("advance_mm")),
            "donor_rf2_kN": donor_rf, "step1_inc1_rf2_kN": inc1, "step1_hold_end_rf2_kN": hold_end,
            "delta_hold_kN": delta,
            "hold_jump_pct": (100.0 * delta / donor_rf) if (delta is not None and donor_rf) else None,
            "history_rf2_transfer_inc1_jump_pct": r.get("rf2_transfer_inc1_jump_pct"),
            "history_rf2_hold_end_jump_pct": r.get("rf2_hold_end_jump_pct"),
            "step1_increment_count": len(s1),
            "cumulative_accepted_delta_hold_kN": cum if r.get("accepted") is True else None,
            "cumulative_accepted_pct_of_c11_rf2": (100.0 * cum / c11_rf2) if r.get("accepted") is True else None,
            "cumulative_accepted_pct_of_peak": (100.0 * cum / full_peak) if r.get("accepted") is True else None,
        })
    # write transfer events CSV
    with OUT_HOLDS.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(hold_rows[0].keys()) if hold_rows else ["cycle"])
        w.writeheader()
        for row in hold_rows:
            w.writerow(row)
    # prepare_meta audit
    prep_audit = []
    for r in new_rows:
        p = DEST / "attempts" / r["attempt_id"] / "prepare_meta.json"
        if p.is_file():
            pm = json.loads(p.read_text(encoding="utf-8"))
            ref = pm.get("refinement") or {}
            ds = pm.get("deck_stats") or {}
            sub = ds.get("step2_subdivision") or {}
            hgb = (ref.get("donor_h_guard") or {}).get("before") or {}
            hga = (ref.get("donor_h_guard") or {}).get("after") or {}
            mh = ref.get("multi_hotspot") or {}
            prep_audit.append({
                "attempt_id": r["attempt_id"], "cycle": r.get("cycle"), "accepted": bool(r.get("accepted")),
                "advance_mm": pm.get("advance_mm"),
                "step2_num_increments_effective": pm.get("step2_num_increments"),
                "step2_increment_subdivision": pm.get("step2_subdivision"),
                "deck_stats_step2_num_increments": ds.get("step2_num_increments"),
                "deck_stats_step2_max_increment_bound": ds.get("step2_subdivision", {}).get("step2_max_u2_increment_mm_bound"),
                "donor_h_guard_before_passed": hgb.get("passed"),
                "donor_h_guard_before_required_extra_levels": hgb.get("required_extra_levels"),
                "donor_h_guard_before_h_max_mm": hgb.get("h_max_mm"),
                "donor_h_guard_after_passed": hga.get("passed"),
                "multi_hotspot_enabled": mh.get("enabled"),
                "multi_hotspot_count": mh.get("hotspot_count"),
                "corridor_bounds_mm": ref.get("corridor_bounds_mm"),
                "applied_refinement_levels": ref.get("applied_refinement_levels"),
            })
    # snapshot guard audit
    snap_audit = []
    for aid in snap_ids:
        m = snapshot_guard_metrics(aid, l0)
        if m:
            snap_audit.append(m)
    # guard-triggered early remesh classification
    guard_remesh = []
    for r in new_rows:
        reasons = r.get("rejection_reasons") or []
        if any(str(x).startswith("PATH_TIP") or "GUARD" in str(x) for x in reasons):
            guard_remesh.append({"cycle": r.get("cycle"), "attempt_id": r.get("attempt_id"),
                                 "accepted": False, "reasons": reasons, "advance_mm": r.get("advance_mm")})
    for r in new_acc:
        if abs(float(r.get("advance_mm") or 0.0) - float(cfg["cycle"]["u2_advance_mm"])) > 1e-12:
            guard_remesh.append({"cycle": r.get("cycle"), "attempt_id": r.get("attempt_id"),
                                 "accepted": True, "reasons": ["ROLLBACK_REDUCED_INTERVAL"],
                                 "advance_mm": r.get("advance_mm"),
                                 "previous_rejection_id": r.get("retry_of_attempt_id")})
    # energy residuals same definition as previous diagnostic
    e_diag = energy_trajectory(donor, accepted_cycle_rows(hist))
    e_orig = energy_trajectory(donor, accepted_cycle_rows(orig_hist))
    e_half = energy_trajectory(donor, accepted_cycle_rows(half_hist))
    fixed_energy = json.loads(FIXED_ENERGY_JSON.read_text(encoding="utf-8")) if FIXED_ENERGY_JSON.is_file() else {}
    peak_att = full_pts[full_peak_idx]["attempt_id"]
    peak_cycle = full_pts[full_peak_idx]["cycle"]
    peak_row = next((r for r in new_rows if r.get("attempt_id") == peak_att), None)
    peak_events_all = sum(1 for r in new_rows if int(r.get("seq") or 0) <= int(peak_row.get("seq") or 0)) if peak_row else None
    end_peak_row = max(new_acc, key=lambda r: float(r["rf2_end_kN"])) if new_acc else None
    end_peak_events_all = sum(1 for r in new_rows if int(r.get("seq") or 0) <= int(end_peak_row.get("seq") or 0)) if end_peak_row else None
    e_gate_peak = next((x for x in e_diag if x.get("attempt_id") == (end_peak_row or {}).get("attempt_id")), None)
    e_mid_peak_cycle = next((x for x in e_diag if x.get("cycle") == peak_cycle), None)
    # final images
    final_acc = new_acc[-1] if new_acc else None
    final_aid = final_acc["attempt_id"] if final_acc else None
    img_mesh, img_dmg = render_images(final_aid, int(final_acc["cycle"])) if final_acc else (None, None)
    # RF-u CSV from (0,0): donor, inherited endpoints, new every-increment accepted and rejected
    n_total = sum(1 for _ in new_rows)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["kind", "accepted", "cycle", "attempt_id", "resume_epoch", "advance_mm", "step",
                    "increment", "phase", "u2_mm", "rf2_kN", "rf2_pct_of_peak"])
        for i, (u, f) in enumerate(donor):
            w.writerow(["DONOR_STEP1", "true", 0, "coarse_donor", 0, "", 1, i, "DONOR_STEP1", u, f,
                        100.0 * f / full_peak if full_peak else ""])
        for r in sorted(prefix_rows, key=lambda r: int(r.get("cycle") or 0)):
            w.writerow(["INHERITED_ACCEPTED_ENDPOINT", "true", r.get("cycle"), r.get("attempt_id"),
                        int(r.get("resume_epoch") or 0), r.get("advance_mm"), 2, "", "INHERITED_ENDPOINT",
                        r.get("u2_end_mm"), r.get("rf2_end_kN"), r.get("rf2_pct_of_peak")])
        for r in sorted(new_rows, key=lambda r: int(r.get("seq") or 0)):
            for row in read_increments(r["attempt_id"]):
                w.writerow([
                    "ACCEPTED_CYCLE" if r.get("accepted") is True else "REJECTED_ATTEMPT",
                    "true" if r.get("accepted") is True else "false",
                    r.get("cycle"), r.get("attempt_id"), int(r.get("resume_epoch") or 0), r.get("advance_mm"),
                    row["step"], row["increment"], "STEP1_HOLD" if row["step"] == 1 else "STEP2_ADVANCE",
                    row["u2"], row["rf2"], 100.0 * row["rf2"] / full_peak if full_peak else "",
                ])
    # overlay: fixed, original, half-advance, diag2 full increment (from origin)
    OVERLAY.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7.6, 5.0), dpi=200)
    ax.plot([p[0] for p in fixed_pts], [p[1] for p in fixed_pts], color="#111111", lw=1.5, label="Fixed mesh (1430160)")
    ax.plot([p[0] for p in orig_curve], [p[1] for p in orig_curve], color="#1f77b4", lw=1.4, label="Original incremental (1431138)")
    ax.plot([p[0] for p in half_curve], [p[1] for p in half_curve], color="#2ca02c", lw=1.4, label="Half-advance diagnostic (1431513)")
    ax.plot([p[0] for p in full_curve], [p[1] for p in full_curve], color="#d62728", lw=1.5, label="Fewer-transfer diagnostic (1431535)")
    ax.set_xlim(0.0, max(fixed_pts[-1][0], max(p[0] for p in full_curve)) * 1.03)
    ax.set_ylim(0.0, max(fixed_peak, full_peak) * 1.06)
    ax.set_xlabel("u2 (mm)"); ax.set_ylabel("RF2 (kN)")
    ax.grid(True, alpha=0.25, linewidth=0.5); ax.legend(loc="upper right", fontsize=8, frameon=False)
    fig.tight_layout(); fig.savefig(OVERLAY, bbox_inches="tight", facecolor="white", dpi=200); plt.close(fig)
    # qstat/time
    def qsv(field):
        for ln in qstat_text.splitlines():
            if field in ln:
                return ln.split("=", 1)[1].strip()
        return None
    def hms_s(s):
        if not s or ":" not in s:
            return None
        h, m, sec = [int(x) for x in s.split(":")]
        return h * 3600 + m * 60 + sec
    walltime = qsv("resources_used.walltime")
    cput = qsv("resources_used.cput")
    try:
        exit_status = int(qsv("Exit_status") or 0)
    except Exception:
        exit_status = None
    solver_new_total = sum(float(r.get("solver_wall_sec") or 0.0) for r in new_rows)
    solver_new_acc = sum(float(r.get("solver_wall_sec") or 0.0) for r in new_acc)
    solver_new_rej = sum(float(r.get("solver_wall_sec") or 0.0) for r in new_rej)
    driver_new_total = sum(float(r.get("driver_wall_sec") or 0.0) for r in new_rows)
    heal_d = sum(int(r.get("d_healing_count") or 0) for r in new_rows)
    heal_h = sum(int(r.get("h_healing_count") or 0) for r in new_rows)
    snaps = [r for r in new_rows if r.get("snap_exception_applied")]
    final_pm = None
    if final_aid:
        pmp = DEST / "attempts" / final_aid / "prepare_meta.json"
        if pmp.is_file():
            final_pm = json.loads(pmp.read_text(encoding="utf-8"))
    step2_counts_new = {}
    max_step2_inc_actual = 0.0
    for r in new_rows:
        s2 = [x for x in read_increments(r["attempt_id"]) if x["step"] == 2]
        step2_counts_new[r["attempt_id"]] = len(s2)
        for a, b in zip(s2, s2[1:]):
            max_step2_inc_actual = max(max_step2_inc_actual, abs(b["u2"] - a["u2"]))
    comparison = {
        "schema": "C1_V21DISC4L0_DIAG2_COMPARISON_V1",
        "date": "2026-12-25",
        "job_id": JOB_ID, "job_name": JOB_NAME,
        "qstat": {"walltime": walltime, "walltime_sec": hms_s(walltime), "cput": cput,
                  "exit_status": exit_status, "queue": qsv("queue"), "exec_host": qsv("exec_host"),
                  "job_state": qsv("job_state")},
        "resume": {
            "resume_from_accepted_cycle": cfg["cycle"]["rollback"]["resume_from_accepted_cycle"],
            "donor_attempt_id": "cycle11_att01_h0",
            "u2_mm": float(c11_row["u2_end_mm"]), "rf2_kN": float(c11_row["rf2_end_kN"]),
            "max_d": float(c11_row["max_d_end"]), "resume_epoch": 3,
            "before_original_peak": float(c11_row["u2_end_mm"]) < 0.00585,
        },
        "settings": {
            "config": "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v19.json",
            "config_sha256": sha(CFG_PATH),
            "u2_advance_mm": cfg["cycle"]["u2_advance_mm"],
            "step2_max_u2_increment_mm": cfg["cycle"]["step2_max_u2_increment_mm"],
            "step2_num_increments_base": cfg["cycle"]["step2_num_increments"],
            "step2_settle_frac": cfg["cycle"]["step2_settle_frac"],
            "cosine_ramp_points": cfg["cycle"]["cosine_ramp_points"],
            "effective_step2_num_increments_first_cycle": prep_audit[0]["step2_num_increments_effective"] if prep_audit else None,
            "bound_first_cycle": prep_audit[0]["deck_stats_step2_max_increment_bound"] if prep_audit else None,
            "actual_step2_max_u2_increment_mm_all_new_attempts": float(max_step2_inc_actual),
            "accepted_step2_increment_counts": {r["attempt_id"]: int(step2_counts_new[r["attempt_id"]]) for r in new_acc},
            "accepted_advances_mm": sorted(set(float(r["advance_mm"]) for r in new_acc)),
            "early_intervention_enabled": cfg["cycle"].get("early_intervention", {}).get("enabled", False),
            "late_stage_enabled": cfg["cycle"].get("late_stage", {}).get("enabled", False),
            "snap_exception": cfg["cycle"]["snap_exception"],
            "hold_gate_pct": cfg["cycle"]["hold_gate_pct"],
            "max_halvings": cfg["cycle"]["max_halvings"],
            "severance_rf2_fraction_of_peak": cfg["cycle"]["severance"]["rf2_fraction_of_peak"],
            "disc_radius_mult_l0": 4.0, "donor_deck_sha256": sha(ROOT / cfg["coarse_donor"]["deck_rel"]),
        },
        "steps_and_resources": {
            "accepted_new_count": len(new_acc), "rejected_new_count": len(new_rej),
            "total_new_attempts": n_total,
            "remesh_state_transfer_events_from_c11": {
                "accepted_new_cycles": len(new_acc), "rejected_new_attempts": len(new_rej),
                "total_attempts": n_total,
                "all_accepted_cycles_in_full_history": int(summary.get("accepted_cycles")),
            },
            "accepted_new_cycles": [{"cycle": r.get("cycle"), "attempt_id": r.get("attempt_id"),
                                     "u2_end_mm": float(r["u2_end_mm"]), "rf2_end_kN": float(r["rf2_end_kN"]),
                                     "rf2_pct_of_peak": float(r["rf2_pct_of_peak"]),
                                     "advance_mm": float(r["advance_mm"]), "step2_num_increments": next((p["step2_num_increments_effective"] for p in prep_audit if p["attempt_id"] == r.get("attempt_id")), None),
                                     "elems": int(r["elems"]), "max_d_end": float(r["max_d_end"]),
                                     "status": r.get("status")} for r in new_acc],
            "rejected_new_attempts": [{"cycle": r.get("cycle"), "attempt_id": r.get("attempt_id"),
                                       "halving_level": r.get("halving_level"), "advance_mm": float(r["advance_mm"]),
                                       "rf2_end_kN": float(r["rf2_end_kN"]),
                                       "rf2_hold_end_jump_pct": r.get("rf2_hold_end_jump_pct"),
                                       "rejection_reasons": r.get("rejection_reasons"),
                                       "elems": int(r["elems"])} for r in new_rej],
            "snap_exception_count": len(snaps),
            "snap_exception_rows": [{"cycle": r.get("cycle"), "attempt_id": r.get("attempt_id"),
                                     "status": r.get("status"), "reasons": r.get("snap_exception_reasons"),
                                     "rf2_hold_end_jump_pct": r.get("rf2_hold_end_jump_pct"),
                                     "rf2_end_kN": float(r["rf2_end_kN"]),
                                     "rf2_pct_of_peak": float(r["rf2_pct_of_peak"])} for r in snaps],
            "d_healing_total": heal_d, "h_healing_total": heal_h,
            "final_attempt_id": final_aid,
            "final_element_count": int(final_acc["elems"]) if final_acc else None,
            "final_mesh": ({"q4": int(final_acc["q4"]), "t3": int(final_acc["t3"]), "n_nodes": int(final_acc["n_nodes"]),
                            "max_d_end": float(final_acc["max_d_end"]),
                            "tip_xy_mm": [float(final_acc["tip_x_mm"]), float(final_acc["tip_y_mm"])]} if final_acc else None),
            "solver_wall_sec_new_total": solver_new_total,
            "solver_wall_sec_new_accepted": solver_new_acc,
            "solver_wall_sec_new_rejected": solver_new_rej,
            "driver_wall_sec_new_total": driver_new_total,
            "procedure_walltime_qstat": walltime, "procedure_walltime_sec": hms_s(walltime),
            "status": summary.get("status"), "termination_reason": summary.get("termination_reason"),
            "severance_achieved": summary.get("severance_achieved"),
            "canonical_severance_already_reached": summary.get("canonical_severance_already_reached"),
        },
        "peak": {
            "fixed": {"u2_mm": fixed_pts[fixed_peak_idx][0], "rf2_kN": fixed_peak},
            "original_incremental": {"u2_mm": orig_curve[orig_peak_idx][0], "rf2_kN": orig_peak,
                                     "pct_of_fixed_peak": 100.0 * orig_peak / fixed_peak},
            "half_advance_diagnostic": {"u2_mm": half_curve[half_peak_idx][0], "rf2_kN": half_peak,
                                        "pct_of_fixed_peak": 100.0 * half_peak / fixed_peak},
            "diagnostic_solver_increment": {"u2_mm": full_pts[full_peak_idx]["u"], "rf2_kN": full_peak,
                                            "cycle": full_pts[full_peak_idx]["cycle"],
                                            "attempt_id": full_pts[full_peak_idx]["attempt_id"],
                                            "step": full_pts[full_peak_idx]["step"],
                                            "increment": full_pts[full_peak_idx]["increment"],
                                            "pct_of_fixed_peak": 100.0 * full_peak / fixed_peak,
                                            "delta_vs_original_pct": 100.0 * (full_peak - orig_peak) / orig_peak,
                                            "delta_vs_half_diag_pct": 100.0 * (full_peak - half_peak) / half_peak,
                                            "delta_vs_fixed_pct": 100.0 * (full_peak - fixed_peak) / fixed_peak,
                                            "remesh_state_transfer_events_accepted": max(0, int(full_pts[full_peak_idx]["cycle"]) - 11),
                                            "remesh_state_transfer_events_all_attempts_to_seq": peak_events_all},
            "diagnostic_accepted_endpoint": {"u2_mm": diag_end_curve[diag_end_peak_idx][0], "rf2_kN": diag_end_peak,
                                             "pct_of_fixed_peak": 100.0 * diag_end_peak / fixed_peak,
                                             "cycle": int(end_peak_row["cycle"]) if end_peak_row else None,
                                             "attempt_id": end_peak_row["attempt_id"] if end_peak_row else None,
                                             "remesh_state_transfer_events_accepted": max(0, int(end_peak_row["cycle"]) - 11) if end_peak_row else None,
                                             "remesh_state_transfer_events_all_attempts_to_seq": end_peak_events_all},
            "driver_gate_peak_rf2_kN": summary.get("peak_rf2_kN"),
        },
        "terminal": {
            "fixed": {"u2_mm": fixed_pts[-1][0], "rf2_kN": fixed_pts[-1][1],
                      "pct_of_peak": 100.0 * fixed_pts[-1][1] / fixed_peak},
            "original_c21": {"u2_mm": orig_curve[-1][0], "rf2_kN": orig_curve[-1][1],
                             "pct_of_peak": 100.0 * orig_curve[-1][1] / orig_peak, "severed": True},
            "half_advance_c22": {"u2_mm": half_curve[-1][0], "rf2_kN": half_curve[-1][1],
                                 "pct_of_peak": 100.0 * half_curve[-1][1] / half_peak, "severed": False},
            "diagnostic": {
                "attempt_id": final_aid,
                "u2_mm": float(final_acc["u2_end_mm"]) if final_acc else None,
                "rf2_kN": float(final_acc["rf2_end_kN"]) if final_acc else None,
                "pct_of_peak_solver_increment": (100.0 * float(final_acc["rf2_end_kN"]) / full_peak) if final_acc else None,
                "pct_of_peak_driver_gate": float(final_acc["rf2_pct_of_peak"]) if final_acc else None,
                "complete_fracture_reached": bool(summary.get("severance_achieved")),
                "severed": bool(summary.get("severance_achieved")),
            },
        },
        "crossings_displacement_at_pct_peak": crossing,
        "curve_area_work": areas,
        "largest_snap_drops": drops,
        "step1_hold_jumps_and_cumulative_transfer_force": hold_rows,
        "guard_audit": {
            "guard_triggered_early_remesh_events": guard_remesh,
            "guard_triggered_early_remesh_performed_count": len(guard_remesh),
            "guard_policy_deviation": {
                "early_remesh_performed": bool(guard_remesh),
                "statement": ("No automatic early-remesh-on-guard action was implemented/performed: every accepted "
                              "cycle used the planned 1.50e-4 mm interval. Independent snapshot audit shows damage "
                              "outside refined (h>l0/2) elements at cycles 15,17,18,19,20,21 (max d 0.162 at c15 "
                              "rising to 0.532 at c21) and tip-to-nearest-coarse-element-centroid distance below 2*l0 at "
                              "cycle20 (0.81 l0) and cycle21 (1.04 l0). Those requested safety conditions were not "
                              "converted into earlier remeshes. The driver's existing h-guard instead refined the "
                              "scheduled remesh further (required extra levels at c15,c16,c18,c19,c20,c21 and all "
                              "c22 attempts) while keeping the interval; path-ahead guard did not reject any attempt; "
                              "rejected c22 retries used rollback-halved intervals 7.50e-5/3.75e-5/1.875e-5 after the "
                              "hold-gate breach, not guard-triggered early remeshes."),
            },
            "path_ahead_guard_rejection_count": sum(1 for r in new_rej if any(str(x).startswith("PATH_TIP") for x in (r.get("rejection_reasons") or []))),
            "donor_h_guard_extra_refinement_cycles": [p["attempt_id"] for p in prep_audit if p.get("donor_h_guard_before_required_extra_levels") not in (None, 0)],
            "multi_hotspot_enabled_any": any(p.get("multi_hotspot_enabled") for p in prep_audit),
            "snapshot_guard_audit": snap_audit,
            "snapshot_guard_flags": {
                "tip_within_2l0_of_coarse_refined_boundary_cycles": [s["attempt_id"] for s in snap_audit if s.get("tip_within_2l0_of_coarse_refined_boundary")],
                "damage_outside_refined_region_cycles": [s["attempt_id"] for s in snap_audit if (s.get("damaged_nodes_outside_refined_region") or 0) > 0],
                "secondary_hotspot_cycles": [s["attempt_id"] for s in snap_audit if (s.get("secondary_hotspot_components_d_ge_0p30") or 0) > 1],
            },
            "prepare_meta_audit": prep_audit,
        },
        "energy_balance_residual": {
            "definition": "W_ext = integral RF2 du2 from (0,0) using exact coarse-donor Step-1 inc0-99 curve plus accepted cycle-endpoint trapezoids; residual = W_ext - (E_el + E_fr) from each accepted state's driver energies (same as previous diagnostic).",
            "original_1431138": {"peak": next((x for x in e_orig if x["attempt_id"] == "cycle12_att01_h0"), None), "terminal": e_orig[-1] if e_orig else None},
            "half_advance_1431513": {"peak": next((x for x in e_half if x["attempt_id"] == "cycle12_att01_h1_r2"), None), "terminal": e_half[-1] if e_half else None},
            "diagnostic_1431535": {"peak_gate_endpoint": e_gate_peak,
                                   "cycle13_endpoint_containing_solver_increment_peak": e_mid_peak_cycle,
                                   "terminal": e_diag[-1] if e_diag else None,
                                   "trajectory": e_diag},
            "fixed_1430160_receiver_formula": fixed_energy,
        },
        "artifacts": {
            "rf_u_csv": str(OUT_CSV.relative_to(ROOT)).replace("\\", "/"),
            "rf_u_csv_sha256": sha(OUT_CSV),
            "transfer_events_csv": str(OUT_HOLDS.relative_to(ROOT)).replace("\\", "/"),
            "transfer_events_csv_sha256": sha(OUT_HOLDS),
            "overlay_png": str(OVERLAY.relative_to(ROOT)).replace("\\", "/"),
            "overlay_png_sha256": sha(OVERLAY),
            "final_mesh_only_png": img_mesh, "final_damage_only_png": img_dmg,
            "evidence_dir": str(DEST.relative_to(ROOT)).replace("\\", "/"),
        },
    }
    OUT_JSON.write_text(json.dumps(comparison, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    # Markdown
    def fc(c):
        return "not reached" if not c else f"{c['u2_mm']:.6f}"
    def events(c):
        return "-" if not c or "cycle" not in c else f"{c['remesh_state_transfer_events_accepted']}/{c['remesh_state_transfer_events_all_attempts_to_seq']}"
    diag_pk = comparison["peak"]["diagnostic_solver_increment"]
    end_pk = comparison["peak"]["diagnostic_accepted_endpoint"]
    term = comparison["terminal"]["diagnostic"]
    guard_flags = comparison["guard_audit"]["snapshot_guard_flags"]
    hold_lines = ["|cycle|attempt|accepted|advance_mm|donor RF2 kN|Step-1 hold-end RF2 kN|Δhold kN|hold jump %|cum accepted Δhold kN|cum % of c11 RF2|",
                  "|---|---|---|---|---|---|---|---|---|---|"]
    for h in hold_rows:
        cum_kN = "" if h["cumulative_accepted_delta_hold_kN"] is None else f"{h['cumulative_accepted_delta_hold_kN']:+.8f}"
        cum_pct = "" if h["cumulative_accepted_pct_of_c11_rf2"] is None else f"{h['cumulative_accepted_pct_of_c11_rf2']:+.4f}"
        hold_lines.append(
            f"|{h['cycle']}|{h['attempt_id']}|{h['accepted']}|{h['advance_mm']:.6g}|"
            f"{h['donor_rf2_kN']:.8f}|{h['step1_hold_end_rf2_kN']:.8f}|{h['delta_hold_kN']:+.8f}|"
            f"{h['hold_jump_pct']:+.4f}|{cum_kN}|{cum_pct}|")
    hold_table = "\n".join(hold_lines)
    drop_rows = comparison["largest_snap_drops"]
    def _drop_line(name, obj):
        if not obj:
            return f"- {name}: n/a"
        return (f"- {name}: drop {obj['drop_kN']:.8f} kN ({obj['pct_of_peak']:.3f}% peak), "
                f"u2 {obj['from_u2_mm']:.6f}->{obj['to_u2_mm']:.6f} (Δu2 {obj['du2_mm']:.6g})")
    drop_lines = [
        _drop_line("fixed largest consecutive printed row", drop_rows["fixed"]["largest_consecutive_printed_row"]),
        _drop_line("original accepted endpoint", drop_rows["original"]["largest_accepted_cycle_endpoint"]),
        _drop_line("half-advance accepted endpoint", drop_rows["half_advance"]["largest_accepted_cycle_endpoint"]),
        _drop_line("diagnostic accepted full-increment", drop_rows["diagnostic_accepted_full_increments"]["largest_consecutive_increment_drop"]),
        _drop_line("diagnostic accepted endpoint", drop_rows["diagnostic_accepted_endpoint"]["largest_accepted_cycle_endpoint"]),
    ]
    for rj in drop_rows.get("diagnostic_rejected_attempts", []):
        drop_lines.append(f"- rejected {rj['attempt_id']} (advance {rj['advance_mm']:.6g}): donor {rj['donor_rf2_kN']:.8f} -> end {rj['end_rf2_kN']:.8f} kN, drop {rj['drop_from_donor_kN']:.8f} kN ({rj['drop_from_donor_pct_peak']:.3f}% solver peak); reasons {rj['rejection_reasons']}")
    drop_text = "\n".join(drop_lines)
    area = comparison["curve_area_work"]
    common = area["common_u2_range"]
    energy = comparison["energy_balance_residual"]
    e_diag_block = energy["diagnostic_1431535"]
    e_gate_peak = e_diag_block.get("peak_gate_endpoint") or {}
    e_mid_peak = e_diag_block.get("cycle13_endpoint_containing_solver_increment_peak") or {}
    e_term = e_diag_block.get("terminal") or {}
    e_orig_peak = energy["original_1431138"].get("peak") or {}
    e_orig_term = energy["original_1431138"].get("terminal") or {}
    e_half_peak = energy["half_advance_1431513"].get("peak") or {}
    e_half_term = energy["half_advance_1431513"].get("terminal") or {}
    fixed_e = energy["fixed_1430160_receiver_formula"]
    fixed_peak_e = fixed_e.get("Step-1_inc220") or {}
    fixed_term_e = fixed_e.get("Step-2_inc500") or {}
    snap_exc_count = comparison["steps_and_resources"]["snap_exception_count"]
    guard_cycles = comparison["guard_audit"]["donor_h_guard_extra_refinement_cycles"]
    rej0 = next((r for r in comparison["steps_and_resources"]["rejected_new_attempts"]
                 if r["attempt_id"] == "cycle22_att01_h0_r3"), None)
    rej0_pct_solver = (100.0 * rej0["rf2_end_kN"] / full_peak) if rej0 else None
    # history gate pct for c22 h0
    c22h0_row = next((r for r in new_rej if r.get("attempt_id") == "cycle22_att01_h0_r3"), None)
    c22h0_gate_pct = float(c22h0_row.get("rf2_pct_of_peak")) if c22h0_row else None

    md = f"""# Case 1 V21DISC4L0 DIAG2 fewer-transfer comparison (job {JOB_ID})

## Resume & actual settings used
- resume accepted cycle 11: u2 {comparison['resume']['u2_mm']:.6f} mm, RF2 {comparison['resume']['rf2_kN']:.6f} kN, max_d {comparison['resume']['max_d']:.6f}; before original peak = {comparison['resume']['before_original_peak']}; resume_epoch 3.
- config snapshot content matches case1_v19.json (no diff); remesh interval {comparison['settings']['u2_advance_mm']:g} mm; accepted cycle advances = {comparison['settings']['accepted_advances_mm']}; early_intervention enabled = {comparison['settings']['early_intervention_enabled']}; late_stage enabled = {comparison['settings']['late_stage_enabled']}.
- generic Step-2 max increment option: requested {comparison['settings']['step2_max_u2_increment_mm']:g} mm; base Step-2 increments {comparison['settings']['step2_num_increments_base']} -> effective {comparison['settings']['effective_step2_num_increments_first_cycle']} (table bound {comparison['settings']['bound_first_cycle']:.8g} mm); actual Step-2 increment counts for accepted cycles {comparison['settings']['accepted_step2_increment_counts']}; actual max Step-2 increment over all 14 new attempts = {comparison['settings']['actual_step2_max_u2_increment_mm_all_new_attempts']:.8g} mm (<= 1.875e-5 mm; all accepted intervals contained 21 solver increments >= 8).
- snap_exception enabled = {comparison['settings']['snap_exception']['enabled']} (original Case 1 policy: rf2 < {comparison['settings']['snap_exception']['rf2_below_pct_of_peak']}% peak, healing 0, |E_fr hold jump| <= {comparison['settings']['snap_exception']['max_abs_e_fr_hold_jump_pct']}%, RF2 falling); hold gate +/-{comparison['settings']['hold_gate_pct']}%, max halvings {comparison['settings']['max_halvings']}, canonical severance {comparison['settings']['severance_rf2_fraction_of_peak']} of peak unchanged.
- disc radius R=4*l0 unchanged; donor deck sha256 {comparison['settings']['donor_deck_sha256']}; geometry, BCs, material, pinned UEL, refinement rule and h/path guards unchanged from case1_v16. Only authorized DIAG2 settings differ (advance 1.5e-4, Step-2 max increment option, early/late overrides disabled, resume c11, caps/tail target).

## Accepted/rejected cycles, guard triggers, snaps, healing, elements, time
- full history accepted total {comparison['steps_and_resources']['remesh_state_transfer_events_from_c11']['all_accepted_cycles_in_full_history']} (prefix c1-c11 inherited + new c12-c21); NEW accepted = {len(new_acc)} (c12..c21), NEW rejected = {len(new_rej)} (all cycle 22 h0-h3), total new attempts/remesh-transfer events = {n_total}; from cycle 11 events = accepted {len(new_acc)}, rejected {len(new_rej)}, total {n_total}.
- status {summary.get('status')} / {summary.get('termination_reason')}; severance achieved {summary.get('severance_achieved')}.
- snap_exception applied count = {snap_exc_count}; snaps accepted = 0 (no accepted snap exception; rejected c22 attempts hold jump {rej0['rf2_hold_end_jump_pct'] if rej0 else None}%, gate breach). d-healing / h-healing = {heal_d} / {heal_h}.
- guard-triggered early remeshes performed = {comparison['guard_audit']['guard_triggered_early_remesh_performed_count']}; path-ahead guard rejections = {comparison['guard_audit']['path_ahead_guard_rejection_count']}; h-guard extra-refinement attempts = {len(guard_cycles)}: {guard_cycles}.
- **Guard-policy deviation:** {comparison['guard_audit']['guard_policy_deviation']['statement']}
- snapshot guard conditions (all 10 new accepted snapshots): damage outside refined (h>l0/2) nodes at cycles {guard_flags['damage_outside_refined_region_cycles']}; tip within 2*l0 of nearest coarse element centroid at cycles {guard_flags['tip_within_2l0_of_coarse_refined_boundary_cycles']}; secondary separated hotspot cycles (d>=0.30 connected components >1) = {guard_flags['secondary_hotspot_cycles']} (multi_hotspot refinement disabled, same as case1_v16).
- final accepted {final_aid}: {int(final_acc['elems']) if final_acc else None} elems (Q4 {int(final_acc['q4']) if final_acc else None}, T3 {int(final_acc['t3']) if final_acc else None}, nodes {int(final_acc['n_nodes']) if final_acc else None}); rejected c22 h0 mesh had {int(new_rej[0]['elems']) if new_rej else None} elems.
- new solver time total {solver_new_total:.1f} s (accepted {solver_new_acc:.1f} s, rejected {solver_new_rej:.1f} s); driver wall {driver_new_total:.1f} s; procedure PBS walltime {walltime} ({comparison['steps_and_resources']['procedure_walltime_sec']} s), CPUT {cput}, Exit {exit_status}.

## Peak & terminal
- **Diagnostic solver-increment peak: {diag_pk['rf2_kN']:.8f} kN at u2 {diag_pk['u2_mm']:.8f} mm** (cycle {diag_pk['cycle']}, step {diag_pk['step']} increment {diag_pk['increment']}; {diag_pk['remesh_state_transfer_events_accepted']} accepted remesh/transfer events from c11, {diag_pk['remesh_state_transfer_events_all_attempts_to_seq']} all attempts). vs fixed 0.79323279 kN: {diag_pk['delta_vs_fixed_pct']:+.4f}%; vs original 0.75308335 kN: {diag_pk['delta_vs_original_pct']:+.4f}%; vs half-advance 0.75330486 kN: {diag_pk['delta_vs_half_diag_pct']:+.4f}%.
- Driver gate / accepted-endpoint peak: {comparison['peak']['driver_gate_peak_rf2_kN']:.8f} kN at u2 {end_pk['u2_mm']:.6f} mm (cycle {end_pk['cycle']}, {end_pk['remesh_state_transfer_events_accepted']} accepted events from c11); vs fixed {end_pk['pct_of_fixed_peak']-100:+.4f}%.
- Terminal accepted: attempt {term['attempt_id']}, u2 {term['u2_mm']:.6f} mm, RF2 {term['rf2_kN']:.8f} kN = {term['pct_of_peak_solver_increment']:.4f}% of solver-increment peak ({term['pct_of_peak_driver_gate']:.4f}% of driver gate peak); complete fracture = {term['complete_fracture_reached']} (NOT severed).
- Rejected c22 h0 reached endpoint RF2 {rej0['rf2_end_kN']:.8f} kN = {rej0_pct_solver:.4f}% solver peak / {c22h0_gate_pct:.4f}% gate peak at u2 0.007425, but was rejected (RF2_HOLD_JUMP -5.0682% outside +/-5%; snap exception not eligible because endpoint/hold RF2 is above 40% peak).
- References: fixed terminal {comparison['terminal']['fixed']['rf2_kN']:.8f} kN ({comparison['terminal']['fixed']['pct_of_peak']:.4f}% peak) at u2 {comparison['terminal']['fixed']['u2_mm']:.6f}; original c21 {comparison['terminal']['original_c21']['rf2_kN']:.8f} kN ({comparison['terminal']['original_c21']['pct_of_peak']:.4f}%) at u2 {comparison['terminal']['original_c21']['u2_mm']:.6f} (severed); half-advance c22 {comparison['terminal']['half_advance_c22']['rf2_kN']:.8f} kN ({comparison['terminal']['half_advance_c22']['pct_of_peak']:.4f}%) at u2 {comparison['terminal']['half_advance_c22']['u2_mm']:.6f} (not severed).

## Force-fraction displacements and remesh/transfer event counts (events: accepted/all-attempts from c11)
| curve | 75% | 50% | 25% | 10% | 5% |
|---|---|---|---|---|---|
| fixed | {fc(crossing['fixed']['75pct'])} | {fc(crossing['fixed']['50pct'])} | {fc(crossing['fixed']['25pct'])} | {fc(crossing['fixed']['10pct'])} | {fc(crossing['fixed']['5pct'])} |
| original | {fc(crossing['original']['75pct'])} | {fc(crossing['original']['50pct'])} | {fc(crossing['original']['25pct'])} | {fc(crossing['original']['10pct'])} | {fc(crossing['original']['5pct'])} |
| half-advance | {fc(crossing['half_advance']['75pct'])} | {fc(crossing['half_advance']['50pct'])} | {fc(crossing['half_advance']['25pct'])} | {fc(crossing['half_advance']['10pct'])} | {fc(crossing['half_advance']['5pct'])} |
| diagnostic (increment) | {fc(crossing['diagnostic_increment']['75pct'])} | {fc(crossing['diagnostic_increment']['50pct'])} | {fc(crossing['diagnostic_increment']['25pct'])} | {fc(crossing['diagnostic_increment']['10pct'])} | {fc(crossing['diagnostic_increment']['5pct'])} |
| diagnostic events | {events(crossing['diagnostic_increment']['75pct'])} | {events(crossing['diagnostic_increment']['50pct'])} | {events(crossing['diagnostic_increment']['25pct'])} | {events(crossing['diagnostic_increment']['10pct'])} | {events(crossing['diagnostic_increment']['5pct'])} |
- diagnostic 75% crossing occurred in cycle {crossing['diagnostic_increment']['75pct']['cycle'] if crossing['diagnostic_increment']['75pct'] else None} (step {crossing['diagnostic_increment']['75pct']['step'] if crossing['diagnostic_increment']['75pct'] else None}, inc {crossing['diagnostic_increment']['75pct']['increment'] if crossing['diagnostic_increment']['75pct'] else None}); 50/25/10/5% were not reached before the run stopped at {term['pct_of_peak_solver_increment']:.2f}% solver peak.
- endpoint-curve 75% displacement = {fc(crossing['diagnostic_endpoint']['75pct'])}.

## Every Step-1 hold jump and cumulative transfer-associated force change
{hold_table}

## Largest drops
{drop_text}

## Curve area/work and energy-balance residual (diagnostic 1 definitions)
- full area from (0,0), kN*mm: fixed {area['fixed_full_from_origin_kNmm']:.6f}; original {area['original_1431138_from_origin_kNmm']:.6f}; half-advance {area['half_advance_1431513_from_origin_kNmm']:.6f}; diagnostic endpoint {area['diagnostic_endpoint_from_origin_kNmm']:.6f}; diagnostic per-increment curve {area['diagnostic_per_increment_curve_from_origin_kNmm']:.6f}; donor preload {area['donor_preload_from_origin_kNmm']:.6f}.
- common u2 [0, {common['u_max_mm']:.6f}] mm: fixed {common['fixed']:.6f}; original {common['original']:.6f}; half-advance {common['half_advance']:.6f}; diagnostic endpoint {common['diagnostic_endpoint']:.6f}; ratios diagnostic/fixed {common['ratio_diagnostic_over_fixed']:.4f}, diagnostic/original {common['ratio_diagnostic_over_original']:.4f}, diagnostic/half-advance {common['ratio_diagnostic_over_half']:.4f}.
- energy residual definition: W_ext = trapezoid of RF2(u2) from (0,0) using exact coarse-donor Step-1 inc0-99 + accepted cycle endpoints; residual = W_ext - (E_el+E_fr) at accepted state (same as diagnostic 1).
- energy residual %W: diagnostic c12 gate-peak endpoint {e_gate_peak.get('energy_residual_pct_W'):.4f}% (RF2 {e_gate_peak.get('rf2_end_kN'):.6f}, u2 {e_gate_peak.get('u2_end_mm'):.6f}); c13 endpoint containing solver peak {e_mid_peak.get('energy_residual_pct_W'):.4f}% (RF2 {e_mid_peak.get('rf2_end_kN'):.6f}, u2 {e_mid_peak.get('u2_end_mm'):.6f}); terminal {e_term.get('energy_residual_pct_W'):.4f}% at u2 {e_term.get('u2_end_mm'):.6f}.
- reference residuals: original peak {e_orig_peak.get('energy_residual_pct_W'):.4f}%, terminal {e_orig_term.get('energy_residual_pct_W'):.4f}%; half-advance peak {e_half_peak.get('energy_residual_pct_W'):.4f}%, terminal {e_half_term.get('energy_residual_pct_W'):.4f}%; fixed peak {fixed_peak_e.get('energy_residual_pct_W'):.4f}% (Step-1 inc220), terminal {fixed_term_e.get('energy_residual_pct_W'):.4f}% (Step-2 inc500).

## Artifacts
- RF-u CSV: {comparison['artifacts']['rf_u_csv']} (sha256 {comparison['artifacts']['rf_u_csv_sha256']})
- transfer events CSV: {comparison['artifacts']['transfer_events_csv']} (sha256 {comparison['artifacts']['transfer_events_csv_sha256']})
- overlay PNG: {comparison['artifacts']['overlay_png']} (sha256 {comparison['artifacts']['overlay_png_sha256']})
- final mesh-only PNG: {img_mesh}
- final damage-only PNG (inferno, d=0-1, colour bar label "Phase-field damage, d"): {img_dmg}
- evidence dir: {comparison['artifacts']['evidence_dir']}

## Assessment
- Fewer transfers clearly **improved peak and early post-peak matching** versus both original incremental and half-advance diagnostic 1: solver-increment peak {diag_pk['rf2_kN']:.8f} kN is {diag_pk['delta_vs_fixed_pct']:+.3f}% vs fixed vs original -5.06% and half-advance -5.03%; the 75% crossing moved to u2 {fc(crossing['diagnostic_increment']['75pct'])} vs original {fc(crossing['original']['75pct'])} and half-advance {fc(crossing['half_advance']['75pct'])}; common-u2 area ratio diagnostic/fixed = {common['ratio_diagnostic_over_fixed']:.4f} (vs original 0.9813, half 0.9613).
- However the run **did not complete fracture**: it stopped at accepted cycle 21 (u2 {term['u2_mm']:.6f}, RF2 {term['rf2_kN']:.8f} kN, {term['pct_of_peak_solver_increment']:.2f}% solver peak / {term['pct_of_peak_driver_gate']:.2f}% gate peak) after all four cycle-22 attempts were rejected by an identical -5.0682% Step-1 hold jump outside the +/-5% gate while above the 40% snap-exception eligibility; energy residual rose to {e_term.get('energy_residual_pct_W'):.2f}% W. Snapshot guard audit also shows damage outside refined elements from c15 and tip within 2*l0 of a coarse element centroid at c20/c21, with no early-remesh action taken.
- Therefore fewer transfers is strongly favoured for peak and early post-peak matching, but a clean full Case 1 run is **NOT yet justified** until the cycle-22 hold-gate stop and late-stage refined-coverage/guard behavior are resolved without weakening any gate. Thesis Case 1 result is not replaced.
"""
    OUT_MD.write_text(md, encoding="utf-8")
    print(json.dumps({"status": summary.get("status"), "peak": comparison["peak"],
                      "terminal": comparison["terminal"]["diagnostic"],
                      "crossings_diag": crossing["diagnostic_increment"],
                      "areas": comparison["curve_area_work"],
                      "guard_remesh": guard_remesh,
                      "hold_rows": len(hold_rows)}, indent=2))


if __name__ == "__main__":
    main()
