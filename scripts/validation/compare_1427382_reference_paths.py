"""Evaluation-only near-displacement comparison; no future field enters a donor."""
import csv
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root=Path('results/validation')
def load(p):
    with p.open(encoding='utf-8',newline='') as f: return list(csv.DictReader(f))
test=load(root/'evidence_stage_n3_1427382_n3_early_r1_solve/trajectory_1427382_codex.csv')
r3=load(root/'evidence_stage_n2_1427313_n2_res_r3_solve/n2_res_r3_1427313_trajectory.csv')
ctrl=load(root/'evidence_stage_n2_1427145_n1_ctrl_solve_pass/n1_ctrl_1427145_trajectory.csv')
test=[r for r in test if r['step']=='2' and int(r['inc'])<=49]
r3=[r for r in r3 if r['step']=='2' and int(r['inc'])>=124]
ctrl=[r for r in ctrl if r['step']=='2']
out={'qualification':'Nearest displacement only; trajectories can revisit displacement at different damage/history states. This is evaluation of held-out later frames, not a causal input or a matched-state stability test.','comparisons':[]}
for inc in (11,38,48,49):
    t=next(r for r in test if int(r['inc'])==inc); u=float(t['u2_total_mm']); match={}
    for label,seq in (('r3_after_donor',r3),('same_mesh_control',ctrl)):
        r=min(seq,key=lambda x:abs(float(x['u2_total_mm'])-u))
        match[label]={k:r[k] for k in ('inc','u2_total_mm','rf2_kN','e_fracture_kNmm')}
    out['comparisons'].append({'n3_increment':inc,'n3_u2_mm':u,'n3_rf2_kN':float(t['rf2_kN']),'n3_fracture_energy_kNmm':float(t['fracture_kNmm']),'nearest':match})
dest=root/'evidence_stage_n3_1427382_n3_early_r1_solve'; (dest/'reference_path_comparison_1427382.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')
fig,ax=plt.subplots(figsize=(8,5),constrained_layout=True)
for label,seq in [('N3 early, increments 1–49',test),('R3 after donor inc 124',r3),('N1 same-mesh control',ctrl)]:
    ax.plot([float(r['u2_total_mm']) for r in seq],[float(r['rf2_kN']) for r in seq],label=label)
ax.set(xlim=(0.044,0.055),xlabel='Total reference displacement (mm)',ylabel='RF2 (kN)',title='Evaluation only: histories need not match'); ax.legend(fontsize=8)
fig.savefig('results/figures/method_c_case3_n3_res/fig_1427382_reference_paths.png',dpi=180)
print(json.dumps(out,indent=2))
