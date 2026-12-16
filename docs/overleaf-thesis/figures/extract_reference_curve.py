"""Extract printed RP output rows in chronological order from a preserved Abaqus .dat.

Usage: python extract_reference_curve.py input.dat output.csv
Records are not resampled, sorted, extrapolated, or deduplicated.
"""
from pathlib import Path
import argparse, csv, hashlib
p=argparse.ArgumentParser();p.add_argument('input',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
raw=a.input.read_bytes(); rows=[]
for line_number,line in enumerate(raw.decode('ascii',errors='replace').splitlines(),1):
 parts=line.split()
 if len(parts)>=3 and parts[0]=='999999':
  try: rows.append((line_number,float(parts[1]),float(parts[2])))
  except ValueError: continue
if not rows: raise SystemExit('No reference-point rows found; do not write an empty curve')
with a.output.open('w',newline='',encoding='utf-8') as f:
 w=csv.writer(f);w.writerow(['source_line','u2_mm','rf2_kn']);w.writerows(rows)
peak=max(rows,key=lambda x:abs(x[2]))
print('source_sha256:',hashlib.sha256(raw).hexdigest(),'rows:',len(rows),'peak:',peak,'terminal:',rows[-1])
