#!/usr/bin/env python3
"""generate_energy_balance.py: Chronological energy decomposition (E_el, E_frac, E_tot, W_ext, signed/abs gap)."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot_energy_csv(energy_rows, out_png, title, dpi=200, normalize=False):
    if not energy_rows:
        return None
    keys = set(energy_rows[0].keys())
    idx = np.arange(1, len(energy_rows) + 1)
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=dpi)
    if {"e_elas_kNmm", "e_frac_kNmm", "e_total_kNmm"}.issubset(keys) or {"E_elastic_kNmm", "E_fracture_kNmm", "E_total_kNmm"}.issubset(keys):
        ek = "e_elas_kNmm" if "e_elas_kNmm" in keys else "E_elastic_kNmm"
        fk = "e_frac_kNmm" if "e_frac_kNmm" in keys else "E_fracture_kNmm"
        tk = "e_total_kNmm" if "e_total_kNmm" in keys else "E_total_kNmm"
        ee = np.array([float(r[ek]) for r in energy_rows])
        ef = np.array([float(r[fk]) for r in energy_rows])
        et = np.array([float(r[tk]) for r in energy_rows])
        scale = float(np.max(et)) if (normalize and np.max(et) > 0) else 1.0
        axes[0].plot(idx, et / scale, color="#1f4e79", lw=2.0, label="E_total")
        axes[0].plot(idx, ee / scale, color="#3182bd", lw=1.6, label="E_elastic")
        axes[0].plot(idx, ef / scale, color="#d95f02", lw=1.6, label="E_fracture")
        if "w_ext_cum_kNmm" in keys:
            wc = np.array([float(r["w_ext_cum_kNmm"]) for r in energy_rows])
            axes[0].plot(idx, wc / scale, color="#222222", ls="--", lw=1.6, label="W_ext (signed)")
            gap = wc - et
            axes[1].plot(idx, gap, color="#e7298a", lw=1.7, label="Signed gap W_ext - E_tot")
            axes[1].set_ylabel("Signed Energy Residual (kNmm)")
        else:
            axes[1].plot(idx, ef, color="#d95f02", lw=1.7, label="Fracture energy E_frac (W_ext unavailable in CSV)")
            axes[1].set_ylabel("Fracture Energy (kNmm)")
    elif {"dw_ext_signed_kNmm", "cum_signed_gap_kNmm"}.issubset(keys):
        dw = np.cumsum([float(r["dw_ext_signed_kNmm"]) for r in energy_rows])
        de = np.cumsum([float(r["de_total_kNmm"]) for r in energy_rows])
        gap = np.array([float(r["cum_signed_gap_kNmm"]) for r in energy_rows])
        axes[0].plot(idx, dw, color="#222222", ls="--", lw=1.8, label="Cum. Signed dW_ext")
        axes[0].plot(idx, de, color="#1f4e79", lw=1.8, label="Cum. dE_total")
        axes[1].plot(idx, gap, color="#e7298a", lw=1.8, label="Cum. Signed Gap (CASE3-ENERGY-01 OPEN)")
        axes[1].set_ylabel("Cumulative Signed Gap (kNmm)")
    else:
        plt.close(fig)
        return None
    for ax in axes:
        ax.set_xlabel("Chronological Accepted Increment")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8.2)
    axes[0].set_ylabel("Normalized Energy" if normalize else "Energy / Work (kNmm)")
    axes[0].set_title(f"{title} — Stored Energy & Work")
    axes[1].set_title(f"{title} — Residual / Dissipation Diagnostic")
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png
