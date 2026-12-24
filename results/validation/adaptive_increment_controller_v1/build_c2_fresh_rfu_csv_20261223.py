#!/usr/bin/env python3
"""Build full RF-u CSV (donor increments 0-311 + accepted cycles 1-23) for C2 fresh run."""
import csv, gzip, hashlib, json
from pathlib import Path
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1")
HERE=ROOT/"results/validation/adaptive_increment_controller_v1"
EV=HERE/"autonomous_driver_v1_evidence/case2_real_v21disc4l0_fresh"
HIST=EV/"full_history.json"
GZ=HERE/"C2_fresh_donor_coarse_odb_extract_20261223.json.gz"
OUT_FULL=HERE/"C2_FRESH_V21DISC4L0_RFu_donor_cycles1_23_20261223.csv"
OUT_CYC=HERE/"C2_FRESH_V21DISC4L0_RFu_cycles1_23_20261223.csv"
def sha(p):
 h=hashlib.sha256(); h.update(p.read_bytes()); return h.hexdigest().upper()
def main():
 rows=json.loads(HIST.read_text())["rows"]
 coarse=[r for r in rows if r.get("kind")=="COARSE_DONOR"][0]
 acc=[r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted") is True]
 acc.sort(key=lambda r:int(r["cycle"]))
 cutoff=int(coarse.get("cutoff_inc") or 311)
 g=json.load(gzip.open(GZ,"rt")); frames=g["steps"][0]["frames"]
 donor=[]
 for f in frames:
  inc=int(f["increment"])
  if inc>cutoff: continue
  donor.append((inc,float(f["rp_u"]["999999"][1]),float(f["rp_rf"]["999999"][1])))
 assert donor[0][0]==0 and abs(donor[0][1])<1e-15 and abs(donor[0][2])<1e-15
 assert donor[-1][0]==cutoff
 assert abs(donor[-1][1]-float(coarse["u2_end_mm"]))<5e-9
 assert abs(donor[-1][2]-float(coarse["rf2_end_kN"]))<5e-4
 cols=["sequence","curve_kind","cycle","attempt_id","status","increment","u2_mm","rf2_kN","rf2_pct_of_peak","rf2_hold_end_jump_pct","d_healing_count","h_healing_count","elems","source"]
 full=[]; seq=0
 for inc,u,rf in donor:
  seq+=1; full.append([seq,"DONOR_INCREMENT",0,"coarse_donor","ACCEPTED",inc,f"{u:.12f}",f"{rf:.12f}","","","","",int(coarse["elems"]),"coarse_donor_odb_extract"])
 for r in acc:
  seq+=1; full.append([seq,"ACCEPTED_CYCLE",int(r["cycle"]),r["attempt_id"],r.get("status"),"",f"{float(r['u2_end_mm']):.12f}",f"{float(r['rf2_end_kN']):.12f}",f"{float(r.get('rf2_pct_of_peak') or 0):.6f}",f"{float(r.get('rf2_hold_end_jump_pct') or 0):.6f}",r.get("d_healing_count"),r.get("h_healing_count"),int(r.get("elems") or 0),f"attempts/{r['attempt_id']}/mesh_damage_snapshot.json"])
 with OUT_FULL.open("w",newline="",encoding="utf-8") as fh:
  w=csv.writer(fh); w.writerow(cols); w.writerows(full)
 cyc=[row for row in full if row[1]=="ACCEPTED_CYCLE"]
 with OUT_CYC.open("w",newline="",encoding="utf-8") as fh:
  w=csv.writer(fh); w.writerow(cols); w.writerows(cyc)
 meta={"schema":"C2_FRESH_RFU_CSV_20261223_V1","full_csv":str(OUT_FULL.relative_to(ROOT)).replace("\\","/"),"full_csv_sha256":sha(OUT_FULL),"cycles_csv":str(OUT_CYC.relative_to(ROOT)).replace("\\","/"),"cycles_csv_sha256":sha(OUT_CYC),"donor_increments":len(donor),"donor_cutoff_inc":cutoff,"donor_endpoint_u2_mm":donor[-1][1],"donor_endpoint_rf2_kN":donor[-1][2],"accepted_cycles":len(acc),"peak_rf2_kN":float(acc[-1]["peak_rf2_kN"]),"terminal_rf2_kN":float(acc[-1]["rf2_end_kN"]),"terminal_rf2_pct_of_peak":float(acc[-1]["rf2_pct_of_peak"])}
 (HERE/"C2_FRESH_RFU_CSV_20261223.json").write_text(json.dumps(meta,indent=2,sort_keys=True)+"\n",encoding="utf-8")
 print(json.dumps(meta,indent=2))
if __name__=="__main__": main()
