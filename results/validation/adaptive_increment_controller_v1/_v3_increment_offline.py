import csv
from pathlib import Path
H=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1\harvest_1432575_20261231")
pts=[]; meta=[]
for p in sorted((H/'attempt_rfu').glob('*.csv')):
 for r in csv.DictReader(p.open()):
  pts.append((p.stem,float(r['u2_mm']),float(r['rf2_kN']),int(r['step']),int(r['increment'])))
base_peak=max(x[2] for x in pts)
print('BASE',base_peak)
for k in [2,3,4]:
 for keep_last in [True]:
  ss=[x for i,x in enumerate(pts) if x[3]==1 or (i%k==0) or (keep_last and i==len(pts)-1)]
  pk=max(x[2] for x in ss); print('stride',k,'n',len(ss),'peak',pk,'rel%',100*(pk-base_peak)/base_peak,'abs',pk-base_peak)
# per step2 uniform downsample by fraction of increment index every k-th (approximate)
for k in [2,3]:
 ss=[]
 for aid in sorted(set(x[0] for x in pts)):
  a=[x for x in pts if x[0]==aid]; s2=[x for x in a if x[3]==2]; s1=[x for x in a if x[3]==1]; ss+=s1+s2[::k]+([s2[-1]] if s2 and s2[-1] not in s2[::k] else [])
 pk=max(x[2] for x in ss); print('step2_every',k,'n',len(ss),'peak',pk,'rel%',100*(pk-base_peak)/base_peak)
