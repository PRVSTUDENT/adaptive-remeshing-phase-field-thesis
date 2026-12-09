#!/usr/bin/env python3
"""
generate_energy_balance.py (RELEASE-G09)
========================================
Chronological energy accounting:
  - Uses W_ext vs (E_total - E_initial) (handles nonzero E_initial accurately!)
  - Reports signed incremental residual r_i = dW_ext_i - dE_total_i,
    cumulative signed sum(r_i), accumulated absolute sum(|r_i|), and normalized residual
  - Explicitly distinguishes ENERGY_BALANCE_AUDIT (when W_ext present) from
    ENERGY_DECOMPOSITION_ONLY (when W_ext absent in historical CSV).
"""
import json
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot_energy_csv(energy_rows, out_png, title, dpi=180, normalize=False):
    if not energy_rows:
        return None, {"classification": "UNAVAILABLE"}
    keys = set(energy_rows[0].keys())
    idx = np.arange(1, len(energy_rows) + 1)
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 4.5), dpi=dpi)
    summary = {"n_increments": len(energy_rows)}

    if {"dw_ext_signed_kNmm", "de_total_kNmm", "cum_signed_gap_kNmm"}.issubset(keys):
        dw = np.array([float(r["dw_ext_signed_kNmm"]) for r in energy_rows])
        de = np.array([float(r["de_total_kNmm"]) for r in energy_rows])
        w_cum = np.cumsum(dw)
        de_cum = np.cumsum(de)
        r_inc = dw - de
        r_cum_signed = np.cumsum(r_inc)
        r_cum_abs = np.cumsum(np.abs(r_inc))
        w_abs_tot = float(np.sum(np.abs(dw)))
        scale = max(float(np.max(np.abs(w_cum))), 1e-15) if normalize else 1.0
        axes[0].plot(idx, w_cum / scale, color="#222222", ls="--", lw=1.8, label="Cum. Signed W_ext")
        axes[0].plot(idx, de_cum / scale, color="#1f4e79", lw=1.9, label="Cum. (E_total - E_initial)")
        axes[1].plot(idx, r_cum_signed, color="#e7298a", lw=1.8, label="Cum. Signed sum(r_i)")
        axes[1].plot(idx, r_cum_abs, color="#d95f02", ls=":", lw=1.6, label="Cum. Abs sum(|r_i|)")
        axes[1].set_ylabel("Energy Balance Residual (kNmm)")
        summary.update({
            "classification": "ENERGY_BALANCE_AUDIT",
            "cum_signed_w_ext_kNmm": float(w_cum[-1]),
            "cum_abs_w_ext_kNmm": w_abs_tot,
            "cum_delta_e_total_kNmm": float(de_cum[-1]),
            "cum_signed_residual_kNmm": float(r_cum_signed[-1]),
            "cum_abs_residual_kNmm": float(r_cum_abs[-1]),
            "normalized_abs_residual_pct": float(100.0 * r_cum_abs[-1] / w_abs_tot) if w_abs_tot > 0 else 0.0,
        })
    elif {"E_elastic_kNmm", "E_fracture_kNmm", "E_total_kNmm"}.issubset(keys) or {"e_elas_kNmm", "e_frac_kNmm", "e_total_kNmm"}.issubset(keys):
        ek = "e_elas_kNmm" if "e_elas_kNmm" in keys else "E_elastic_kNmm"
        fk = "e_frac_kNmm" if "e_frac_kNmm" in keys else "E_fracture_kNmm"
        tk = "e_total_kNmm" if "e_total_kNmm" in keys else "E_total_kNmm"
        ee = np.array([float(r[ek]) for r in energy_rows])
        ef = np.array([float(r[fk]) for r in energy_rows])
        et = np.array([float(r[tk]) for r in energy_rows])
        e0 = float(et[0])
        scale = max(float(np.max(et)), 1e-15) if normalize else 1.0
        axes[0].plot(idx, et / scale, color="#1f4e79", lw=2.0, label="E_total = E_el + E_frac")
        axes[0].plot(idx, ee / scale, color="#3182bd", lw=1.6, label="E_elastic")
        axes[0].plot(idx, ef / scale, color="#d95f02", lw=1.6, label="E_fracture")
        if "w_ext_cum_kNmm" in keys:
            wc = np.array([float(r["w_ext_cum_kNmm"]) for r in energy_rows])
            de_from_init = et - e0
            axes[0].plot(idx, (wc + e0) / scale, color="#222222", ls="--", lw=1.6, label="E_initial + W_ext")
            r_cum = wc - de_from_init
            axes[1].plot(idx, r_cum, color="#e7298a", lw=1.7, label="W_ext - (E_total - E_initial)")
            axes[1].set_ylabel("Signed Residual (kNmm)")
            summary["classification"] = "ENERGY_BALANCE_AUDIT"
        else:
            axes[1].plot(idx, ef, color="#d95f02", lw=1.7, label="E_fracture (W_ext absent: decomposition only)")
            axes[1].set_ylabel("Fracture Energy (kNmm)")
            summary["classification"] = "ENERGY_DECOMPOSITION_ONLY_NO_WEXT_IN_CSV"
        summary.update({"e_initial_kNmm": e0, "e_terminal_total_kNmm": float(et[-1]), "e_terminal_frac_kNmm": float(ef[-1])})
    else:
        plt.close(fig)
        return None, {"classification": "UNRECOGNIZED_CSV_SCHEMA"}

    for ax in axes:
        ax.set_xlabel("Chronological Accepted Increment")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8.2)
    axes[0].set_ylabel("Normalized Energy" if normalize else "Energy / Work (kNmm)")
    axes[0].set_title(f"{title} — {summary['classification']}")
    axes[1].set_title(f"{title} — Residual / Dissipation")
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png, summary
