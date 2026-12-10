"""Show first-sweep residuals of the failed feasible block diagnostic."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=Path('results/validation/evidence_stage_n3_1427568_dc_ext_r1_solve/increment16_1427568_feasible_blocks.json')
a=json.loads(p.read_text());r=a['sweeps'][0]
names=['Mechanical\nafter solve','Phase KKT','Coupled\nafter phase'];vals=[r['mechanical_solve_residual_inf'],r['phase_subproblem_kkt_inf'],r['coupled_residual_inf']]
fig,ax=plt.subplots(figsize=(7,4.5),constrained_layout=True);ax.bar(names,vals,color=['#427a9b','#d88345','#aa4b48']);ax.set_yscale('log');ax.axhline(1e-12,color='black',linestyle='--',label='Required tolerance');ax.set_ylabel('Infinity norm');ax.set_title('1427568 feasible block test: phase KKT did not pass');ax.grid(axis='y',which='both',alpha=.25);ax.legend()
fig.savefig('results/figures/method_c_case3_n3_res/fig_1427568_feasible_blocks.png',dpi=180)
