"""Plot the one failed local replay, including every rejected trial."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=Path('results/validation/evidence_stage_n3_1427568_dc_ext_r1_solve/increment16_1427568_offline_replay.json')
a=json.loads(p.read_text()); rows=a['iterations']; fig,axes=plt.subplots(1,2,figsize=(10,4),constrained_layout=True)
axes[0].semilogy([r['evaluation'] for r in rows],[r['residual_inf'] for r in rows],'o-',label='Coupled residual')
axes[0].axhline(1e-12,color='black',linestyle='--',label='Tolerance');axes[0].set(xlabel='Residual evaluation',ylabel='Infinity norm',title='One accepted Newton correction');axes[0].legend()
t=rows[-1]['trials']; axes[1].loglog([r['alpha'] for r in t],[r['residual_inf'] for r in t],'o-')
axes[1].axhline(rows[-1]['residual_inf'],color='black',linestyle='--',label='Required strict decrease');axes[1].invert_xaxis();axes[1].set(xlabel='Trial damping factor',ylabel='Trial infinity norm',title='Second correction: all trials rejected');axes[1].legend()
for ax in axes: ax.grid(alpha=.3,which='both')
fig.suptitle('Job 1427568 increment 16: offline replay stopped without convergence')
fig.savefig('results/figures/method_c_case3_n3_res/fig_1427568_replay_residual.png',dpi=180)
