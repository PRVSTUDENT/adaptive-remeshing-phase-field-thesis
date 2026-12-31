import copy,hashlib,json,sys
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); BASE=REPO/"results/validation/adaptive_increment_controller_v1"; sys.path.insert(0,str(BASE)); import fresh_start_step0 as fs
old=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_r1.json").read_text(encoding="utf-8")); new=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v2_r1.json").read_text(encoding="utf-8"))
src=REPO/new["coarse_donor"]["fresh_start_step0"]["initial_coarse_deck_rel"]; outdir=BASE/"C2_PREDICTIVE_V2_OFFLINE_20261231/step0_verify"; outdir.mkdir(parents=True,exist_ok=True)
h=[]
for tag,cfg in [("old",old),("new",new)]:
 out=outdir/f"STEP0_{tag}.inp"; audit,_,_,_=fs.write_step0_deck(cfg,src,out,"AUTOC2_REDUCED_FRESH_V2D030_STEP0"); h.append(hashlib.sha256(out.read_bytes()).hexdigest().upper()); print(tag,h[-1],audit.get("nphys"),audit.get("base_nphys"),audit.get("disc_elems"),audit.get("annulus_elems"))
print("STEP0_IDENTICAL",h[0]==h[1],"EXPECTED",h[1]=="2A3114838478CA8CE9C32ECE0F80DB5CDEAABEA79F43739B21271864905349D1")
(BASE/"C2_PREDICTIVE_V2_OFFLINE_20261231/STEP0_HASH_VERIFY_20261231.json").write_text(json.dumps({"old_sha256":h[0],"new_sha256":h[1],"expected":"2A3114838478CA8CE9C32ECE0F80DB5CDEAABEA79F43739B21271864905349D1","identical":h[0]==h[1],"matches_expected":h[1]=="2A3114838478CA8CE9C32ECE0F80DB5CDEAABEA79F43739B21271864905349D1"},indent=2)+"\n",encoding="utf-8")
