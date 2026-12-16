"""Plot recorded C02--C06 energies and receiver-hold continuity."""
from pathlib import Path
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

here = Path(__file__).resolve().parent
def read(name):
    with (here/name).open(newline='') as f:
        return list(csv.DictReader(f, skipinitialspace=True))
allrows = {f'C{i:02}': read(f'case3_c{i:02}_energy_uel.csv') for i in (2, 3, 4)}
last = read('case3_c05_c06_energy_uel.csv')
for i in (5, 6):
    rows = [r for r in last if r['cycle'] == f'C{i:02}']
    allrows[f'C{i:02}'] = [{'Step': r['step'], 'StepTime': r['step_time'],
       'E_elastic_kNmm': r['e_elastic_kNmm'], 'E_fracture_kNmm': r['e_fracture_kNmm'],
       'E_total_kNmm': r['e_total_kNmm']} for r in rows]
keys=['E_elastic_kNmm','E_fracture_kNmm','E_total_kNmm']
colors=['#175787','#bc453b','#27743f']
fig, axs=plt.subplots(2, 1, figsize=(7.5, 6.8), gridspec_kw={'height_ratios':[2, 1]})
for j,(cycle,rows) in enumerate(allrows.items()):
    for k,(key,color) in enumerate(zip(keys,colors)):
        advance=[r for r in rows if int(r['Step'])==2]
        # RIKS step time need not end at one; normalize within each cycle only.
        scale=max(float(r['StepTime']) for r in advance)
        x=[j+float(r['StepTime'])/scale for r in advance]
        axs[0].plot(x,[float(r[key]) for r in advance], color=color, lw=1.5,
                    label=['Elastic','Fracture','Total'][k] if j==0 else None)
        axs[0].scatter([j],[float(rows[0][key])],color=color,marker='o',s=14,zorder=3)
axs[0].set_ylabel('Recorded energy (kN mm)')
axs[0].set_xticks([.5,1.5,2.5,3.5,4.5],list(allrows))
axs[0].set_xlabel('Solver cycle (step time normalized within each cycle)')
axs[0].legend(ncol=3,fontsize=9); axs[0].grid(alpha=.25)
transitions=[]; deltas=[]
for a,b in zip(list(allrows)[:-1], list(allrows)[1:]):
    transitions.append(a+' to '+b)
    deltas.append([100*(float(allrows[b][0][key])-float(allrows[a][-1][key]))/
                   float(allrows[a][-1][key]) for key in keys])
for j,(label,color) in enumerate(zip(['Elastic','Fracture','Total'],colors)):
    positions=[i+(j-1)*.23 for i in range(len(transitions))]
    axs[1].bar(positions,[row[j] for row in deltas],width=.22,color=color,label=label)
axs[1].axhline(0,color='black',lw=.8)
axs[1].set_xticks(range(len(transitions)), transitions)
axs[1].set_ylabel('Hold change (%)'); axs[1].grid(axis='y',alpha=.25)
axs[1].legend(ncol=3,fontsize=8,loc='lower right')
fig.tight_layout(); fig.savefig(here/'fig_ch4_case3_c02c06_energy.pdf'); print('rows', {k:len(v) for k,v in allrows.items()}, 'deltas',deltas)
