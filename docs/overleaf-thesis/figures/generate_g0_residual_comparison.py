"""Visualize reported G0 residuals; not an independent replay of the audit."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
fig,ax=plt.subplots(figsize=(7,2.8),constrained_layout=True)
labels=['Lagged subproblem','Committed state','Tolerance']
values=[9.05e-9,0.0589071,1e-7]
ax.barh(labels,values,color=['#577e9c','#b33c32','#525252'])
ax.set_xscale('log');ax.set_xlim(1e-10,1)
ax.set_xlabel('Reported mechanical residual (kN)')
for i,(v,s) in enumerate(zip(values,['9.05e-9','0.0589071 (fail)','1e-7'])):
 ax.text(v*1.35,i,s,va='center',fontsize=9)
ax.grid(axis='x',alpha=.3,which='both')
fig.savefig(Path(__file__).parent/'fig_g0_residual_comparison.pdf')
