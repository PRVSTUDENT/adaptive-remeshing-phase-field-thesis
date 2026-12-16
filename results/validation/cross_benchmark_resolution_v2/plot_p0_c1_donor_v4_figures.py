#!/usr/bin/env python3
"""Generate publication-quality P0 Case 1 Donor V4 six-gate verification & mesh/damage PNG figures."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
from matplotlib.collections import LineCollection
import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

import audit_g0_r1_1429277_seven_groups as g0a  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as audit  # noqa: E402


FIG_DIR = THIS_DIR / "figures"


def _build_triangulation_and_edges(mesh: dict) -> tuple[mtri.Triangulation, list]:
    nodes = mesh["nodes"]
    nn = len(nodes)
    xs = np.array([nodes[i][0] for i in range(1, nn + 1)], dtype=float)
    ys = np.array([nodes[i][1] for i in range(1, nn + 1)], dtype=float)
    tris = []
    edges = []
    for _eid, conn in sorted(mesh["quads"].items()):
        c0 = [n - 1 for n in conn]
        tris.append([c0[0], c0[1], c0[2]])
        tris.append([c0[0], c0[2], c0[3]])
        for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
            edges.append([nodes[conn[a]], nodes[conn[b]]])
    for _eid, conn in sorted(mesh["tris"].items()):
        c0 = [n - 1 for n in conn]
        tris.append(c0)
        for a, b in ((0, 1), (1, 2), (2, 0)):
            edges.append([nodes[conn[a]], nodes[conn[b]]])
    return mtri.Triangulation(xs, ys, np.array(tris)), edges


def generate_figures(
    ev_dir: Path,
    inp_path: Path,
    audit_json: Path,
    out_dir: Path = FIG_DIR,
    job_label: str = "1429337.mmaster02",
) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    mesh = audit.parse_case1_inp_mesh(inp_path)
    triang, edges = _build_triangulation_and_edges(mesh)
    audit_res = json.loads(audit_json.read_text(encoding="utf-8"))
    snap = g0a.parse_fortran_snapshot_bin(ev_dir / "cb_committed_state_v3.bin")
    dat_candidates = sorted(ev_dir.glob("*.dat"))
    dat_incs = g0a.parse_dat_increments(dat_candidates[0])

    # Load ODB if available (.json or .json.gz)
    odb_path = ev_dir / "odb_extract.json"
    if not odb_path.is_file() and (ev_dir / "odb_extract.json.gz").is_file():
        odb_path = ev_dir / "odb_extract.json.gz"
    import gzip
    odb_data = None
    if odb_path.is_file():
        odb_data = json.loads(
            gzip.decompress(odb_path.read_bytes()).decode("utf-8")
            if odb_path.name.endswith(".gz")
            else odb_path.read_text(encoding="utf-8")
        )
    rp_hist = audit._collect_rp_history(dat_incs, odb_data)

    # Read uel_energy_balance.csv
    eb_path = ev_dir / "uel_energy_balance.csv"
    with eb_path.open("r", encoding="utf-8") as f:
        eb_rows = list(csv.DictReader(f))

    steps, incs, t_steps, u2s, rf2s, e_els, e_frs, inc_errs = [], [], [], [], [], [], [], []
    prev_u2, prev_rf2, prev_tot = 0.0, 0.0, 0.0
    for r in eb_rows:
        st = int((r.get("Step") or r.get("step")).strip())
        inc = int((r.get("Increment") or r.get("inc")).strip())
        ts = float((r.get("StepTime") or r.get("step_time")).strip())
        eel = float((r.get("E_elastic_kNmm") or r.get("e_elastic")).strip())
        efr = float((r.get("E_fracture_kNmm") or r.get("e_fracture")).strip())
        if "u2" in r and "rf2" in r and r["u2"].strip():
            u2 = float(r["u2"].strip())
            rf2 = float(r["rf2"].strip())
        else:
            u2 = float(rp_hist[(st, inc)]["u2"])
            rf2 = float(rp_hist[(st, inc)]["rf2"])
        tot = eel + efr
        dw = 0.5 * (prev_rf2 + rf2) * (u2 - prev_u2)
        inc_errs.append(abs((tot - prev_tot) - dw))
        steps.append(st)
        incs.append(inc)
        t_steps.append(ts)
        u2s.append(u2)
        rf2s.append(rf2)
        e_els.append(eel)
        e_frs.append(efr)
        prev_u2, prev_rf2, prev_tot = u2, rf2, tot

    ckpt_u2 = float(audit_res["checkpoint"]["u2_mm"])
    ckpt_rf2 = float(audit_res["checkpoint"]["rf2_kN"])

    # ---- Figure 6: 2x2 Six-Gate Verification Dashboard ----
    fig, axes = plt.subplots(2, 2, figsize=(13.6, 10.2))
    fig.suptitle(
        f"P0 Case 1 C00 Donor V4 Six-Gate Verification ({job_label}, EXP_V5_R1 40D3803C, Disposition={audit_res['overall_scientific_disposition']})",
        fontsize=12.0,
        fontweight="bold",
        y=0.985,
    )

    # (a) Load-Displacement Curve
    ax = axes[0, 0]
    s1_ramp_idx = [i for i, (st, ts) in enumerate(zip(steps, t_steps)) if st == 1 and ts <= 0.90 + 1e-12]
    s1_hold_idx = [i for i, (st, ts) in enumerate(zip(steps, t_steps)) if st == 1 and ts > 0.90 + 1e-12]
    s2_idx = [i for i, st in enumerate(steps) if st >= 2]
    if s1_ramp_idx:
        ax.plot([0.0] + [u2s[i] for i in s1_ramp_idx], [0.0] + [rf2s[i] for i in s1_ramp_idx], "-", lw=2.0, color="#1b6ca8", label="Step-1 Ramp")
    if s1_hold_idx:
        ax.plot([u2s[i] for i in s1_hold_idx], [rf2s[i] for i in s1_hold_idx], "-o", ms=3.5, lw=1.6, color="#d9822b", label="Step-1 Constant-u2 Hold")
    if s2_idx:
        ax.plot([u2s[i] for i in s2_idx], [rf2s[i] for i in s2_idx], "-", lw=2.0, color="#2e9f6b", label="Step-2 Continuation")
    ax.scatter([ckpt_u2], [ckpt_rf2], s=85, marker="*", color="#c0392b", edgecolor="black", zorder=6,
               label=f"Donor Ckpt ({ckpt_u2:.6f} mm, {ckpt_rf2:.4f} kN)")
    ax.set_xlabel("Applied Displacement u2 (mm)", fontsize=9.5)
    ax.set_ylabel("Reaction Force RF2 (kN)", fontsize=9.5)
    ax.set_title("(a) Mode-I Load-Displacement Trajectory", fontsize=10.5, fontweight="bold")
    ax.grid(True, ls="--", alpha=0.4)
    ax.legend(loc="upper right", fontsize=8.0)

    # (b) Hold Equilibration Convergence (or Step-1 Evolution)
    ax = axes[0, 1]
    if s1_hold_idx:
        hx = [t_steps[i] for i in s1_hold_idx]
        hrf = [rf2s[i] for i in s1_hold_idx]
        ax.plot(hx, hrf, "-o", ms=4.0, lw=1.8, color="#1b6ca8", label="RF2 during hold (kN)")
        ax.set_xlabel("Step-1 Normalized Time (hold window)", fontsize=9.5)
        ax.set_ylabel("Reaction Force RF2 (kN)", fontsize=9.5, color="#1b6ca8")
        ax2 = ax.twinx()
        hef = [e_frs[i] for i in s1_hold_idx]
        ax2.plot(hx, hef, "--s", ms=3.5, lw=1.5, color="#8e44ad", label="E_fracture (kN*mm)")
        ax2.set_ylabel("Fracture Energy E_frac (kN*mm)", fontsize=9.5, color="#8e44ad")
    ax.set_title("(b) Fixed-u2 Hold Equilibration Telemetry", fontsize=10.5, fontweight="bold")
    ax.grid(True, ls="--", alpha=0.4)

    # (c) Step-1 Terminal Checkpoint 64-bit DN_C
    ax = axes[1, 0]
    nn = len(mesh["nodes"])
    z_ckpt = np.array([snap["dn_c"][i] for i in range(1, nn + 1)], dtype=float)
    tpc = ax.tripcolor(triang, z_ckpt, shading="gouraud", cmap="inferno", vmin=0.0, vmax=1.0)
    ax.add_collection(LineCollection(edges, colors="black", linewidths=0.18, alpha=0.35))
    cb = fig.colorbar(tpc, ax=ax, fraction=0.046, pad=0.04)
    cb.set_label("64-bit Committed DN_C", fontsize=9.0)
    xtip = audit_res["G_CKPT_05_causal_damage_trigger_and_incomplete_fracture"].get("x_tip_d_ge_05_mm")
    if xtip is not None:
        ax.axvline(xtip, color="#00e5ff", ls="--", lw=1.2, label=f"x_tip(d>=0.5)={xtip:.4f} mm")
        ax.legend(loc="lower right", fontsize=8.0)
    ax.set_aspect("equal")
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    ax.set_xlabel("x (mm)", fontsize=9.5)
    ax.set_ylabel("y (mm)", fontsize=9.5)
    ax.set_title(f"(c) Step-1 Donor Ckpt Phase Field (max DN_C={max(z_ckpt):.4f})", fontsize=10.5, fontweight="bold")

    # (d) Incremental Work-Energy Discrepancy
    ax = axes[1, 1]
    x_idx = np.arange(1, len(inc_errs) + 1)
    floor_v = 1e-16
    ax.semilogy(x_idx, [max(v, floor_v) for v in inc_errs], "-", lw=1.4, color="#c0392b", label="|dE_int - dW_ext| per inc")
    ax.axhline(1e-7, color="#1b6ca8", ls="--", lw=1.0, label="Tolerance 1e-7 kN*mm")
    g1_val = audit_res["G_CKPT_01_newly_committed_mechanical_equilibrium"]["sv_phase_committed_operator"]["max_abs_free_dof_residual_kN"]
    g2_val = audit_res["G_CKPT_02_committed_phase_kkt_stationarity"]["max_phase_kkt_residual_kNmm"]
    if g1_val is not None:
        ax.scatter([s1_hold_idx[-1] + 1 if s1_hold_idx else len(inc_errs)], [max(g1_val, floor_v)], s=65, marker="*", color="#1b6ca8", label=f"G1 Mech ({g1_val:.2e} kN)")
    if g2_val is not None:
        ax.scatter([s1_hold_idx[-1] + 1 if s1_hold_idx else len(inc_errs)], [max(g2_val, floor_v)], s=55, marker="^", color="#8e44ad", label=f"G2 KKT ({g2_val:.2e} kN*mm)")
    ax.set_xlabel("Chronological Accepted Increment", fontsize=9.5)
    ax.set_ylabel("Error / Residual (log scale)", fontsize=9.5)
    ax.set_title("(d) Incremental Energy & Equilibrium Residuals", fontsize=10.5, fontweight="bold")
    ax.set_ylim(floor_v * 0.5, max(1e-2, max(inc_errs) * 2.0))
    ax.grid(True, which="both", ls="--", alpha=0.35)
    ax.legend(loc="best", fontsize=7.8)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    fig6 = out_dir / "fig06_p0_c1_donor_v4_six_gates.png"
    fig.savefig(fig6, dpi=200)
    plt.close(fig)

    # ---- Figure 7: Full-Resolution Checkpoint vs Step-2 Terminal U3 Contour ----
    step2_keys = sorted(k for k in dat_incs if k[0] == 2 and len(dat_incs[k].get("phys", {})) == nn)
    term_key = step2_keys[-1] if step2_keys else max(k for k in dat_incs if len(dat_incs[k].get("phys", {})) == nn)
    z_term = np.array([dat_incs[term_key]["phys"][i][2] for i in range(1, nn + 1)], dtype=float)

    fig, axes = plt.subplots(1, 2, figsize=(13.0, 5.8))
    fig.suptitle(
        f"P0 Case 1 Mixed Q4/T3 Mesh & Phase Field ({job_label}: Step-1 Donor Ckpt vs Step-{term_key[0]} Inc {term_key[1]})",
        fontsize=11.5,
        fontweight="bold",
        y=0.98,
    )
    for ax, zvals, ttl in [
        (axes[0], z_ckpt, f"(a) Step-1 Donor Ckpt (u2={ckpt_u2:.6f} mm, max d={z_ckpt.max():.4f})"),
        (axes[1], z_term, f"(b) Terminal DAT U3 Step {term_key[0]} Inc {term_key[1]} (max d={z_term.max():.4f})"),
    ]:
        tpc = ax.tripcolor(triang, zvals, shading="gouraud", cmap="inferno", vmin=0.0, vmax=1.0)
        ax.add_collection(LineCollection(edges, colors="black", linewidths=0.22, alpha=0.38))
        fig.colorbar(tpc, ax=ax, fraction=0.046, pad=0.04).set_label("Nodal Damage d / U3", fontsize=9.0)
        ax.set_aspect("equal")
        ax.set_xlim(0.0, 1.0)
        ax.set_ylim(0.0, 1.0)
        ax.set_xlabel("x (mm)", fontsize=9.5)
        ax.set_ylabel("y (mm)", fontsize=9.5)
        ax.set_title(ttl, fontsize=10.0, fontweight="bold")
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig7 = out_dir / "fig07_p0_c1_donor_v4_mesh_and_damage.png"
    fig.savefig(fig7, dpi=200)
    plt.close(fig)
    return fig6, fig7


def _selftest() -> int:
    tests_dir = THIS_DIR / "tests"
    if str(tests_dir) not in sys.path:
        sys.path.insert(0, str(tests_dir))
    import test_p0_c1_donor_v4_six_gates as t6  # noqa: E402
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        t6._build_canonical_fixture(p)
        aj = p / "audit.json"
        res = audit.audit_donor_solve(p, t6.INP_PATH, obs_path=t6.OBS_PATH, out_json=aj, require_step2=True)
        assert res["overall_scientific_disposition"] == "PASS"
        f6, f7 = generate_figures(p, t6.INP_PATH, aj, out_dir=p / "figs", job_label="SYNTHETIC_SELFTEST")
        assert f6.is_file() and f6.stat().st_size > 10000
        assert f7.is_file() and f7.stat().st_size > 10000
        print(json.dumps({"plot_selftest": "PASS", "fig6_bytes": f6.stat().st_size, "fig7_bytes": f7.stat().st_size}, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--ev-dir", type=Path, default=audit.DEFAULT_EV_DIR)
    ap.add_argument("--inp", type=Path, default=audit.PKG_SOLVE_DIR / "PK_C1_C00_EXP5R1_DONOR_V3.inp")
    ap.add_argument("--audit-json", type=Path, default=THIS_DIR / "P0_C1_DONOR_V4_SIX_GATE_AUDIT.json")
    ap.add_argument("--out-dir", type=Path, default=FIG_DIR)
    ap.add_argument("--job-label", default="1429337.mmaster02")
    args = ap.parse_args()
    if args.selftest:
        return _selftest()
    f6, f7 = generate_figures(args.ev_dir, args.inp, args.audit_json, out_dir=args.out_dir, job_label=args.job_label)
    print(json.dumps({"fig06": str(f6), "fig07": str(f7)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
