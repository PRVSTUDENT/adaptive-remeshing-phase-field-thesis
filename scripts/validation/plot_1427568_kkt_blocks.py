"""Visualize the bounded sparse active-set phase diagnostic."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=Path('results/validation/evidence_stage_n3_1427568_dc_ext_r1_solve/increment16_1427568_kkt_blocks.json')
a=json.loads(p.read_text());rows=a['sweeps'][0]['phase_solver']['iterations']
fig,axes=plt.subplots(1,2,figsize=(11,4),constrained_layout=True)
axes[0].semilogy([r['iteration'] for r in rows],[r['projection_kkt_inf'] for r in rows],label='Unscaled phase KKT');axes[0].axhline(1e-12,color='k',ls='--',label='Required tolerance');axes[0].set(xlabel='Active-set iteration',ylabel='Infinity norm',title='Phase subproblem');axes[0].legend()
tail=[r for r in rows if 'max_change' in r and r['max_change']>0];axes[1].semilogy([r['iteration'] for r in tail],[r['max_change'] for r in tail]);axes[1].set(xlabel='Active-set iteration',ylabel='Max damage update',title='Finite-precision progress')
for ax in axes:ax.grid(which='both',alpha=.3)
fig.suptitle('1427568: bounded KKT-driven phase solve reached iteration limit')
fig.savefig('results/figures/method_c_case3_n3_res/fig_1427568_kkt_blocks.png',dpi=180)
