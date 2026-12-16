# -*- coding: utf-8 -*-
"""
Regenerates Chapter 4 load-displacement/cost figures for Cases 3 and 5 from
committed bundles so line colors, linestyles, method names, and |R2| labels match
fig_ch4_cases12_rf_curves.pdf consistently across the entire chapter:
  - Fixed *STATIC:               #526575 dotted (:)
  - Fixed *STATIC, RIKS:         #c0392b dash-dot (-.)
  - Incremental Adaptive (main): #0f4c81 solid (-)
  - Incremental Adaptive (var.): #e67e22 dashed (--)
"""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 10.0,
    "axes.labelsize": 10.8,
    "axes.titlesize": 11.6,
    "xtick.labelsize": 9.4,
    "ytick.labelsize": 9.4,
    "legend.fontsize": 8.4,
    "figure.titlesize": 13.0,
    "grid.alpha": 0.35,
})

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
C3_BUNDLE = ROOT / "results/validation/post_meeting_dec2/case3_sensitivity_w15_vs_w10_bundle.json"
C5_BUNDLE = ROOT / "results/validation/normal_baseline_resolution/case5_riks_vs_method_c_bundle.json"
OUT_C3 = Path(__file__).resolve().parent / "fig_ch4_case3_sensitivity.pdf"
FIXED_C3 = Path(__file__).resolve().parent / "case3_fixed_1425098.csv"
OUT_C5 = Path(__file__).resolve().parent / "fig_ch4_case4_riks_comparison.pdf"


def make_case3():
    c3 = json.loads(C3_BUNDLE.read_text(encoding="utf-8"))
    w10, w15 = c3["w10_baseline_1425070"], c3["w15_sensitivity_1425369_plus_1425778"]
    p10, p15 = np.array(w10["rf_curve_points"]), np.array(w15["rf_curve_points"])
    if np.array_equal(p10[0], [0.0, 0.0]): p10 = p10[1:]
    if np.array_equal(p15[0], [0.0, 0.0]): p15 = p15[1:]
    fixed = np.genfromtxt(FIXED_C3, delimiter=",", names=True)
    fig, ax = plt.subplots(figsize=(7.1, 4.7), constrained_layout=True)
    ax.plot(p10[:,0],p10[:,1],color="#0f4c81",lw=2.2,label="Adaptive, 1.0 mm (1425070)")
    ax.plot(p15[:,0],p15[:,1],color="#e67e22",lw=1.8,ls="--",label="Adaptive, 1.5 mm (1425369 + 1425778)")
    ax.plot(fixed["u2_mm"],np.abs(fixed["rf2_kn"]),color="#526575",lw=2.3,ls=":",label="Fixed STATIC (1425098)")
    ax.scatter([fixed["u2_mm"][-1]],[abs(fixed["rf2_kn"][-1])],color="#526575",marker="X",s=64,zorder=6,label="Fixed solver termination")
    # Hold reactions occur at the preceding donor's terminal displacement.
    # These are failed diagnostics, not physically validated fracture events.
    for data, cyc, label, offset in [(w10,1,'C01: -11.33%',(8,-18)),
                                      (w10,22,'C22: -92.03%',(-90,18)),
                                      (w15,28,'C28: +29.34%',(-100,20))]:
        metrics={row['cycle']:row for row in data['per_cycle_metrics']}
        x=metrics[cyc-1]['terminal_u2_mm']; y=metrics[cyc]['gate']['step1_reequilibration_rf2_kn']
        ax.scatter([x],[y],marker='x',s=55,linewidths=1.8,color='#a42124',zorder=8)
        ax.annotate(label,(x,y),xytext=offset,textcoords='offset points',fontsize=9.5,
                    color='#9e2424',arrowprops={'arrowstyle':'-','color':'#9e2424','lw':.7})
    ax.axvline(.258518,color="#7f8c8d",ls=":",lw=1.0,label="Adaptive resume boundary")
    ax.set(xlim=(0,.295),ylim=(-.05,5.5),xlabel=r"Displacement $u_2$ (mm)",ylabel=r"Reaction magnitude $|R_2|$ (kN)")
    ax.grid(True);ax.legend(loc="upper right",fontsize=8.5,framealpha=.95)
    fig.savefig(OUT_C3.parent / "fig_ch4_case3_response.pdf");plt.close(fig)
    fig,axs=plt.subplots(3,1,figsize=(7.0,9.0),constrained_layout=True)
    c10=[x["cycle"] for x in w10["per_cycle_metrics"]];c15=[x["cycle"] for x in w15["per_cycle_metrics"]]
    for ax,cycs,key,scale in [(axs[0],None,"physical_elements",1000.),(axs[1],None,"tip_x_mm",1.)]:
        ax.plot(c10,[x[key]/scale for x in w10["per_cycle_metrics"]],color="#0f4c81",lw=2,label="Adaptive, 1.0 mm")
        ax.plot(c15,[x[key]/scale for x in w15["per_cycle_metrics"]],color="#e67e22",lw=1.8,ls="--",label="Adaptive, 1.5 mm")
        ax.grid(True);ax.legend(fontsize=8.5);ax.set_xlabel("Adaptive cycle")
    axs[0].set_ylabel(r"Physical elements ($\times 10^3$)")
    axs[1].set_ylabel(r"Damage-tip $x_{\mathrm{tip}}$ (mm)")
    axs[1].axhline(46.5,color="#27ae60",ls="-.",lw=1,label="Central hole far edge")
    axs[1].axhline(65,color="#34495e",ls=":",lw=1,label="Right boundary")
    axs[1].legend(fontsize=8.5,loc="lower right")
    axs[2].plot(c10,np.cumsum([x["wall_time_s"] for x in w10["per_cycle_metrics"]])/3600,color="#0f4c81",lw=2,label="Adaptive, 1.0 mm")
    axs[2].plot(c15,np.cumsum([x["wall_time_s"] for x in w15["per_cycle_metrics"]])/3600,color="#e67e22",lw=1.8,ls="--",label="Adaptive, 1.5 mm")
    axs[2].set(xlabel="Adaptive cycle",ylabel="Cumulative solver wall time (h)");axs[2].grid(True);axs[2].legend(fontsize=8.5)
    fig.savefig(OUT_C3);plt.close(fig)
    print("WROTE:", OUT_C3)


def make_case5():
    c5=json.loads(C5_BUNDLE.read_text(encoding="utf-8"))
    riks=c5["case5_normal_riks_1425705"]; stat=c5["case5_normal_static_1425228"]; mc=c5["case5_method_c_1425158"]
    arr_r=np.array(riks["dat"]["points"]);arr_s=np.array(stat["dat"]["points"]);arr_mc=np.array(mc["rf_curve_points"])
    if np.array_equal(arr_mc[0], [0.0,0.0]): arr_mc=arr_mc[1:]
    fig,ax=plt.subplots(figsize=(7.1,4.7),constrained_layout=True)
    ax.plot(arr_s[:,0],arr_s[:,1],color="#526575",lw=2.2,ls=":",label="Fixed STATIC (1425228, stalled)")
    ax.plot(arr_r[:,0],arr_r[:,1],color="#c0392b",lw=2,ls="-.",label="Fixed RIKS (1425705)")
    ax.plot(arr_mc[:,0],arr_mc[:,1],color="#0f4c81",lw=2,label="Adaptive (1425158, 5 cycles)")
    local = np.genfromtxt(OUT_C5.parent / "case4_local_11cycle_history.csv", delimiter=",", names=True)
    for cycle in np.unique(local["cycle"]):
        rows = local[local["cycle"] == cycle]
        ax.plot(rows["u2_mm"], np.abs(rows["rf2_kn"]), color="#2e7d32", lw=1.6, ls="--",
                label="Local adaptive (11 cycles)" if cycle == 0 else "_nolegend_")
    ax.scatter([arr_s[-1,0]],[arr_s[-1,1]],marker="X",color="#526575",s=55,zorder=6)
    ax.set(xlim=(0,.0108),ylim=(-.03,.98),xlabel=r"Displacement $u_2$ (mm)",ylabel=r"Reaction magnitude $|R_2|$ (kN)")
    ax.grid(True);ax.legend(fontsize=8.5,loc="upper right");fig.savefig(OUT_C5);plt.close(fig)
    fig,axs=plt.subplots(2,1,figsize=(7.1,5.4),constrained_layout=True)
    labels=["Fixed STATIC\n1425228","Fixed RIKS\n1425705","Adaptive\n1425158"]
    x=np.arange(3);colors=["#526575","#c0392b","#0f4c81"]
    axs[0].bar(x,[5011/60,28601/60,791.3/60],color=colors);axs[0].set_ylabel("Solver time (min)");axs[0].grid(True,axis="y",alpha=.35)
    axs[1].bar(x,[155.054,155.054,15.708],color=colors);axs[1].set_ylabel(r"Peak elements ($\times 10^3$)");axs[1].grid(True,axis="y",alpha=.35)
    for ax in axs: ax.set_xticks(x,labels)
    fig.savefig(OUT_C5.parent/"fig_ch4_case4_cost.pdf");plt.close(fig)
    print("WROTE:",OUT_C5)


if __name__ == "__main__":
    make_case3()
    make_case5()
