# -*- coding: utf-8 -*-
"""
Generates Fig 4.6: Load-displacement (|R2| vs u2) comparison for Mode-I Cases 1 and 2
from results/validation/post_meeting_dec2/cases12_rf_curves.json, including the
completed Case 2 fixed area-refined *STATIC, RIKS baseline (Job 1425704).
"""
import json
import pathlib
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.axes_grid1.inset_locator import inset_axes

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 10.0,
    "axes.labelsize": 10.5,
    "axes.titlesize": 11.5,
    "xtick.labelsize": 9.2,
    "ytick.labelsize": 9.2,
    "legend.fontsize": 8.0,
    "grid.alpha": 0.35,
})

ROOT = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
DATA_JSON = ROOT / "results" / "validation" / "post_meeting_dec2" / "cases12_rf_curves.json"
OUT_PDF = pathlib.Path(__file__).resolve().parent / "fig_ch4_cases12_rf_curves.pdf"


def observed_points(series):
    a = np.asarray(series, dtype=float)
    # The upstream extraction can prepend an assumed origin, not a printed record.
    return a[1:] if len(a) and np.array_equal(a[0], [0.0, 0.0]) else a

def main():
    d = json.loads(DATA_JSON.read_text(encoding="utf-8"))
    c1 = d["case1"]
    c2 = d["case2"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.4), facecolor="white")

    # (a) Case 1
    p_c1n = observed_points(c1["normal_1425082"]["points"])
    p_c1m_n = observed_points(c1["adaptive_narrow_1425061"]["points"])
    p_c1m_f = observed_points(c1["adaptive_final_stage_band_1425914"]["points"])

    ax1.plot(p_c1n[:, 0], p_c1n[:, 1], color="#526575", lw=1.9, ls=":",
             label="Fixed *STATIC 1425082 (peak 0.7633, term 0.000725 kN)")
    ax1.plot(p_c1m_n[:, 0], p_c1m_n[:, 1], color="#e67e22", lw=1.7, ls="--",
             label="Narrow adaptive 1425061 (peak 0.8247, term 0.010084 kN)")
    ax1.plot(p_c1m_f[:, 0], p_c1m_f[:, 1], color="#0f4c81", lw=2.0,
             label="Final-band adaptive 1425914 (peak 0.8247, term 0.000507 kN)")
    ax1.set_xlim(0.0, 0.0108)
    ax1.set_ylim(-0.02, 1.08)
    ax1.set_xlabel(r"Displacement $u_2$ (mm)", weight="bold")
    ax1.set_ylabel(r"Reaction Force Magnitude $|R_2|$ (kN)", weight="bold")
    ax1.set_title("(a) Case 1: Edge-Cracked Plate", weight="bold", color="#14283c")
    ax1.grid(True)
    ax1.legend(loc="upper right", framealpha=0.94)

    ins1 = inset_axes(ax1, width="36%", height="34%", loc="upper left",
                      bbox_to_anchor=(0.06, -0.18, 0.92, 0.92), bbox_transform=ax1.transAxes)
    ins1.plot(p_c1n[:, 0], p_c1n[:, 1], color="#526575", lw=1.4, ls=":")
    ins1.plot(p_c1m_n[:, 0], p_c1m_n[:, 1], color="#e67e22", lw=1.4, ls="--")
    ins1.plot(p_c1m_f[:, 0], p_c1m_f[:, 1], color="#0f4c81", lw=1.6)
    ins1.set_xlim(0.0080, 0.0106)
    ins1.set_xticks([0.0080, 0.0090, 0.0100])
    ins1.set_ylim(-0.001, 0.026)
    ins1.set_title("Severance tail", fontsize=8.2, pad=2)
    ins1.tick_params(labelsize=7.5)
    ins1.grid(True, alpha=0.35)

    # (b) Case 2 (including completed RIKS 1425704)
    p_c2s = observed_points(c2["normal_static_1425097"]["points"])
    p_c2r = observed_points(c2["normal_riks_1425704"]["points"])
    p_c2m_n = observed_points(c2["adaptive_narrow_1425064"]["points"])
    p_c2m_f = observed_points(c2["adaptive_final_stage_band_1425915"]["points"])

    ax2.plot(p_c2s[:, 0], p_c2s[:, 1], color="#7f8c8d", lw=1.6, ls=":",
             label="Fixed *STATIC 1425097 (peak 0.5528, locked 0.4531 kN)")
    ax2.plot(p_c2s[-1, 0], p_c2s[-1, 1], marker="X", ms=7.0, color="#526575", zorder=6)
    ax2.plot(p_c2r[:, 0], p_c2r[:, 1], color="#c0392b", lw=1.8, ls="-.",
             label="Fixed RIKS 1425704 (peak 0.5615, term 0.002221 kN)")
    ax2.plot(p_c2m_n[:, 0], p_c2m_n[:, 1], color="#e67e22", lw=1.6, ls="--",
             label="Narrow adaptive 1425064 (peak 0.6200, term 0.011462 kN)")
    ax2.plot(p_c2m_f[:, 0], p_c2m_f[:, 1], color="#0f4c81", lw=2.0,
             label="Final-band adaptive 1425915 (peak 0.6200, term 0.000919 kN)")
    ax2.set_xlim(0.0, 0.0097)
    ax2.set_ylim(-0.02, 0.88)
    ax2.set_xlabel(r"Displacement $u_2$ (mm)", weight="bold")
    ax2.set_ylabel(r"Reaction Force Magnitude $|R_2|$ (kN)", weight="bold")
    ax2.set_title("(b) Case 2: Edge-Notched Plate with Off-Axis Void", weight="bold", color="#14283c")
    ax2.grid(True)
    ax2.legend(loc="upper right", framealpha=0.94)

    ins2 = inset_axes(ax2, width="36%", height="34%", loc="upper left",
                      bbox_to_anchor=(0.06, -0.22, 0.92, 0.92), bbox_transform=ax2.transAxes)
    ins2.plot(p_c2r[:, 0], p_c2r[:, 1], color="#c0392b", lw=1.4, ls="-.")
    ins2.plot(p_c2m_n[:, 0], p_c2m_n[:, 1], color="#e67e22", lw=1.4, ls="--")
    ins2.plot(p_c2m_f[:, 0], p_c2m_f[:, 1], color="#0f4c81", lw=1.6)
    ins2.set_xlim(0.0076, 0.0095)
    ins2.set_xticks([0.0080, 0.0085, 0.0090, 0.0095])
    ins2.set_ylim(-0.001, 0.026)
    ins2.set_title("Severance tail", fontsize=8.2, pad=2)
    ins2.tick_params(labelsize=7.5)
    ins2.grid(True, alpha=0.35)

    fig.subplots_adjust(left=0.06, right=0.985, top=0.92, bottom=0.11, wspace=0.22)
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PDF, bbox_inches="tight")
    plt.close(fig)
    # Standalone vector figures: preserve input record order, including RIKS reversals.
    for case, series in [(1, [(p_c1n, '#526575', ':', 'Fixed STATIC 1425082'),
                              (p_c1m_n, '#e67e22', '--', 'Narrow adaptive 1425061'),
                              (p_c1m_f, '#0f4c81', '-', 'Final-band adaptive 1425914')]),
                         (2, [(p_c2s, '#526575', ':', 'Fixed STATIC 1425097'),
                              (p_c2r, '#c0392b', '-.', 'Fixed RIKS 1425704'),
                              (p_c2m_n, '#e67e22', '--', 'Narrow adaptive 1425064'),
                              (p_c2m_f, '#0f4c81', '-', 'Final-band adaptive 1425915')])]:
        fig, ax = plt.subplots(figsize=(7.1, 4.7), constrained_layout=True)
        for points, color, style, label in series:
            ax.plot(points[:,0], points[:,1], color=color, linestyle=style, lw=2, label=label)
        if case == 2:
            ax.scatter([p_c2s[-1,0]],[p_c2s[-1,1]],marker='X',s=55,color='#526575',zorder=5,label='Fixed STATIC termination')
        ax.set(xlim=(0,.0108 if case==1 else .0097), ylim=(-.02,1.08 if case==1 else .88),
               xlabel=r'Displacement $u_2$ (mm)', ylabel=r'Reaction magnitude $|R_2|$ (kN)')
        ax.grid(True); ax.legend(loc='upper right', fontsize=9)
        fig.savefig(OUT_PDF.parent / f'fig_ch4_case{case}_response.pdf'); plt.close(fig)
    print("WROTE:", OUT_PDF)


if __name__ == "__main__":
    main()
