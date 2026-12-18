"""Plot actual thresholded element centroids and deck boundaries from harvested ODB."""
from collections import Counter
from pathlib import Path
import json, sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'results/validation/cross_benchmark_resolution_v2'))
import audit_p0_c1_donor_v4_six_gates as reader
deck=root/'models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_candidates/case4/PK_NORMAL_R3_CASE4.inp'
data=json.loads((root/'project_coordination/NORMAL_BASELINES_R3_CASE4_1429968_DAMAGE_20261218.json').read_text())
mesh=reader.parse_case1_inp_mesh(deck)
edges=Counter(tuple(sorted((a,b))) for c in list(mesh['quads'].values())+list(mesh['tris'].values()) for a,b in zip(c,c[1:]+c[:1]))
segments=[(mesh['nodes'][a],mesh['nodes'][b]) for (a,b),n in edges.items() if n==1]
fig,ax=plt.subplots(figsize=(7.8,7.0),layout='constrained')
ax.add_collection(LineCollection(segments,colors='#405160',linewidths=0.9))
for i,comp in enumerate(data['components']):
    xy=comp['element_centroids_x_y_damage']
    ax.scatter([p[0] for p in xy],[p[1] for p in xy],s=7,label='Component %d: %d elements'%(i,comp['elements']),rasterized=True)
ax.set(xlim=(-.035,1.035),ylim=(-.035,1.035),xlabel='x (mm)',ylabel='y (mm)',title='Seven-hole normal baseline: saved damage field')
ax.set_aspect('equal'); ax.legend(loc='lower left',frameon=True)
ax.text(.01,-.11,'Step 2, increment 280 | element-mean SDV1 >= 0.5 | markers: element centroids',transform=ax.transAxes,fontsize=8)
out=root/'results/validation/normal_baseline_20261218/case4_1429968_damage_inc280.png'
out.parent.mkdir(parents=True,exist_ok=True)
fig.savefig(out,dpi=180); plt.close(fig)
print(out)
