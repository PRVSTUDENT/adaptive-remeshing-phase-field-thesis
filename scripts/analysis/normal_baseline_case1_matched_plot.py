"""Plot the actual fixed and donor meshes around the Case 1 notch tip."""
from pathlib import Path
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'results/validation/cross_benchmark_resolution_v2'))
import audit_p0_c1_donor_v4_six_gates as reader
paths=[root/'models/pandey_kumar_mode1/normal_baseline_20261217/case1_matched/source/PK_COST_CASE1_NORMAL.inp',root/'models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r2_donor_v7_entryq/solve/PK_C1_C00_EXP5R2_DONOR_V7.inp']
fig,axes=plt.subplots(1,2,figsize=(11,4.7),constrained_layout=True)
for ax,path,title in zip(axes,paths,['30,056-element fixed mesh','2,906-element Method C donor']):
    m=reader.parse_case1_inp_mesh(path); nodes=m['nodes']; segments=[]
    for c in list(m['quads'].values())+list(m['tris'].values()):
        pts=[nodes[i] for i in c]; cx=sum(p[0] for p in pts)/len(pts);cy=sum(p[1] for p in pts)/len(pts)
        if .44<=cx<=.66 and .44<=cy<=.56:
            segments.extend([(pts[i][:2],pts[(i+1)%len(pts)][:2]) for i in range(len(pts))])
    ax.add_collection(LineCollection(segments,colors='#253a52',linewidths=.35))
    ax.plot([.5],[.5],marker='x',color='#bf3333',markersize=7,label='initial notch tip')
    ax.set(xlim=(.44,.66),ylim=(.44,.56),xlabel='x (mm)',ylabel='y (mm)',title=title,aspect='equal')
    ax.legend(loc='upper right',fontsize=8)
out=root/'results/validation/normal_baseline_20261218/case1_matched_mesh_comparison.png'
out.parent.mkdir(parents=True,exist_ok=True)
fig.savefig(out,dpi=220);plt.close(fig);print(out)
