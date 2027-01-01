import hashlib,json
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); H=REPO/"results/validation/adaptive_increment_controller_v1/harvest_1432649_final_20270101"
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest().upper()
files=["HARVEST_1432649_REPORT_20270101.json","C2_GENV4_2_1432649_FINAL_RF_u_VS_FIXED_FROM_ZERO_20270101.csv","C2_GENV4_2_1432649_FINAL_RF_u_VS_FIXED_OVERLAY_20270101.png","C2_GENV4_2_1432649_FINAL_CYCLE04_ATT02_ACCEPTED_mesh_only.png","C2_GENV4_2_1432649_FINAL_CYCLE04_ATT02_ACCEPTED_damage_only.png","feed_c5.json","snapshot_c4.json","prepare_c5.json"]
m={"schema":"HARVEST_1432649_FINAL_IMAGES_MANIFEST_20270101_V1","date":"2027-01-01","job_id":"1432649.mmaster02","source_revision":"V4.2 continuation from 1432641 accepted c4 mixed V4.1/V4.2 lineage","files":{f:{"path":str((H/f).relative_to(REPO)).replace("\\","/"),"bytes":(H/f).stat().st_size,"sha256":sha(H/f)} for f in files}}
(H/"HARVEST_1432649_IMAGES_MANIFEST_20270101.json").write_text(json.dumps(m,indent=2)+"\n",encoding="utf-8"); print("WROTE manifest")
