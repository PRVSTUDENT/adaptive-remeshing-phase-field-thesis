"""Review figures for one failed same-target direction diagnostic."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=Path('results/validation/evidence_stage_n3_1427568_dc_ext_r1_solve/increment16_1427568_direction_globalization.json')
a=json.loads(p.read_text());rows=a['iterations'];r=rows[1];t=r['trials']
fig,axes=plt.subplots(1,2,figsize=(11,4),constrained_layout=True)
axes[0].semilogy([x['evaluation'] for x in rows],[x['residual_inf'] for x in rows],'o-',ms=3,label='Coupled residual');axes[0].axhline(1e-12,color='k',ls='--',label='Target');axes[0].set(xlabel='Residual evaluation',ylabel='Infinity norm',title='Same-target local diagnostic');axes[0].legend()
axes[1].loglog([x['alpha'] for x in t],[x['residual_inf'] for x in t],'o-');axes[1].axhline(r['residual_inf'],color='k',ls='--',label='Required decrease');axes[1].invert_xaxis();axes[1].set(xlabel='Damping factor',ylabel='Trial residual norm',title='Reproduced second correction');axes[1].legend()
for ax in axes:ax.grid(which='both',alpha=.3)
fig.suptitle('1427568 increment 16: extended globalization did not converge')
fig.savefig('results/figures/method_c_case3_n3_res/fig_1427568_globalization.png',dpi=180)
