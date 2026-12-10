"""Plot the full chronological trajectory with reviewed early turning points."""
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p='results/validation/evidence_stage_n3_1427382_n3_early_r1_solve/trajectory_1427382_codex.csv'
rows=list(csv.DictReader(open(p,encoding='utf-8')))
advance=[x for x in rows if x['step']=='2']; by_inc={int(x['inc']):x for x in advance}
fig,(ax,az)=plt.subplots(1,2,figsize=(12,5),constrained_layout=True)
ax.plot([float(x['u2_total_mm']) for x in advance],[float(x['rf2_kN']) for x in advance],color='slateblue')
ax.axvline(0,color='gray',lw=.8); ax.set(xlabel='Total reference displacement (mm)',ylabel='RF2 (kN)',title='Complete chronological path')
az.plot([float(x['u2_total_mm']) for x in advance[:60]],[float(x['rf2_kN']) for x in advance[:60]],color='slateblue',marker='.',ms=2)
for inc,offset in [(11,(8,8)),(15,(-35,8)),(20,(8,-17)),(38,(-25,-14)),(48,(8,8))]:
    x=by_inc[inc]; u=float(x['u2_total_mm']); rf=float(x['rf2_kN']); az.scatter([u],[rf],s=25); az.annotate(str(inc),(u,rf),xytext=offset,textcoords='offset points')
az.set(xlabel='Total reference displacement (mm)',ylabel='RF2 (kN)',title='Early positive-displacement reversals')
fig.savefig('results/figures/method_c_case3_n3_res/fig_1427382_branch_turns_r1.png',dpi=180)
