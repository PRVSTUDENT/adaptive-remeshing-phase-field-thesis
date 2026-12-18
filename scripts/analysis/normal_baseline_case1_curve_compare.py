"""Compare accepted monotonic Case 1 curves on their common displacement range.

For repeated displacements caused by holds, the last accepted reaction is used
for interpolation; the original CSVs retain all holds. Reversals fail closed.
Normalized L2 = sqrt(integral (C-N)^2 / integral N^2), on common range only.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import numpy as np

def load(path):
    with path.open(newline='',encoding='utf-8-sig') as f: rows=list(csv.DictReader(f))
    pts=[(float(r['u2_mm']),float(r['rf2_kn'])) for r in rows]
    if not pts or not all(math.isfinite(x) and math.isfinite(y) for x,y in pts): raise ValueError('Empty or nonfinite curve')
    if pts[0]!=(0.,0.): pts.insert(0,(0.,0.))
    unique=[]
    for x,y in pts:
        if unique and x<unique[-1][0]-1e-10: raise ValueError('Displacement reversal: branch selection required')
        if unique and abs(x-unique[-1][0])<=1e-10: unique[-1]=(x,y)
        else: unique.append((x,y))
    return pts,unique

def compare(normal,adaptive):
    nr,n=load(normal); ar,a=load(adaptive)
    lo=max(n[0][0],a[0][0]);hi=min(n[-1][0],a[-1][0])
    if hi<=lo: raise ValueError('No common displacement interval')
    grid=np.array(sorted({lo,hi}|{x for x,_ in n if lo<x<hi}|{x for x,_ in a if lo<x<hi}))
    nf=np.interp(grid,[x for x,_ in n],[y for _,y in n]); af=np.interp(grid,[x for x,_ in a],[y for _,y in a])
    # Exact integral for the square of a piecewise-linear function.
    def square_integral(y): return float(np.sum(np.diff(grid)*(y[:-1]**2+y[:-1]*y[1:]+y[1:]**2)/3))
    denom=square_integral(nf)
    if denom<=0: raise ValueError('Zero reference L2 norm')
    npk=max(nr,key=lambda p:abs(p[1]));apk=max(ar,key=lambda p:abs(p[1]))
    return {'normal_peak':{'u2_mm':npk[0],'rf2_kn':npk[1]},'method_c_peak':{'u2_mm':apk[0],'rf2_kn':apk[1]},'peak_error_percent':100*(abs(apk[1])-abs(npk[1]))/abs(npk[1]) if npk[1] else None,'normalized_l2_error_percent':100*math.sqrt(square_integral(af-nf)/denom),'common_u2_interval_mm':[lo,hi],'normal_terminal':{'u2_mm':nr[-1][0],'rf2_kn':nr[-1][1]},'method_c_terminal':{'u2_mm':ar[-1][0],'rf2_kn':ar[-1][1]},'cost_ratio':'MISSING until complete remesh/transfer/rejected-attempt accounting','limitations':['Common range only; no extrapolation','Repeated displacement uses last accepted reaction','Peak comparison requires sufficient completed curves']}

def main():
    p=argparse.ArgumentParser();p.add_argument('normal',type=Path);p.add_argument('method_c',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists(): raise ValueError('Preserve existing result')
    a.output.write_text(json.dumps(compare(a.normal,a.method_c),indent=2,allow_nan=False)+'\n',encoding='utf-8')

if __name__=='__main__':main()
