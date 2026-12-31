import hashlib,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); F=REPO/"results/validation/adaptive_increment_controller_v1/final_1432575_harvest_20261231"
mesh=Image.open(F/"C2_PREDICTIVE_V2_1432575_FINAL_CYCLE09_ATT02_ACCEPTED_mesh_only.png").convert("RGB"); dmg=Image.open(F/"C2_PREDICTIVE_V2_1432575_FINAL_CYCLE09_ATT02_ACCEPTED_damage_only.png").convert("RGB"); ov=Image.open(F/"C2_PREDICTIVE_V2_1432575_FINAL_RF_u_VS_FIXED_OVERLAY_20261231.png").convert("RGB")
W,H=2600,2100; canvas=Image.new("RGB",(W,H),"white"); cellw,cellh=W//2,H//2
def place(im,box):
 im2=ImageOps.contain(im,(box[2]-box[0]-20,box[3]-box[1]-20)); x=box[0]+(box[2]-box[0]-im2.width)//2; y=box[1]+(box[3]-box[1]-im2.height)//2; canvas.paste(im2,(x,y))
place(mesh,(0,0,cellw,cellh)); place(dmg,(cellw,0,W,cellh)); place(ov,(0,cellh,cellw,H))
d=ImageDraw.Draw(canvas)
try: f1=ImageFont.truetype("arial.ttf",38); f2=ImageFont.truetype("arial.ttf",27); f3=ImageFont.truetype("arial.ttf",24)
except Exception: f1=f2=f3=ImageFont.load_default()
x0=cellw+30; y=cellh+30; d.text((x0,y),"Job 1432575 Predictive V2 Case 2 — FINAL HARVEST",fill="#111111",font=f1); y+=60
lines=["PBS F longq | walltime 04:26:39 | COMPLETED_SEVERANCE","Accepted cycles 9 | rejected attempts 4 | cycle attempts 13","Complete accepted-solver peak 0.56245789 kN (+3.2570% vs fixed 0.54471624 kN; <=3.2911% benchmark)","All-attempts diagnostic peak 0.56281775 kN (+3.3231%; within 5%, worse than benchmark)","Endpoint/retained history peak 0.52066708 kN (-4.4128%; within 5%)","Terminal RF2 0.000351111 kN = 0.0624% complete peak / 0.0674% retained peak","Right-edge exit x=1.0 | central-hole rim touched (min clearance 0.00093 mm) | 2 secondary components","Healing d/h 0/0 | one accepted snap exception -14.7120% at cycle9 att2","Final 12,982 elems (10,111 Q4 + 2,871 T3) | max prepared 13,240 <= 14,000 never >16,000","Rejected solver 5,830.458 s = 38.69% of 15,070.773 s solver (fail <=15%)","Total driver wall 16,681.816 s = 4.6338 h (>2.52h/9,072s and >12,600s; <18,404.01s old baseline)","FAILED V3 targets: cycle count, rejected attempts/share, cost; accuracy/severance PASS","Criterion note: all-attempts/retained peaks disclosed separately; rejected attempts excluded from overlay curve.","Final mesh-only + damage-only + RF-u overlay are committed; corrected raw data no smoothing."]
for ln in lines:
 d.text((x0,y),ln,fill="#111111",font=f2); y+=45
out=F/"C2_PREDICTIVE_V2_1432575_FINAL_HARVEST_2x2_COMPOSITE_20261231.png"; canvas.save(out); print("WROTE",out.name,out.stat().st_size)
manp=F/"C2_PREDICTIVE_V2_1432575_FINAL_HARVEST_IMAGES_MANIFEST_20261231.json"; man=json.loads(manp.read_text()); man["composite"]={"path":str(out.relative_to(REPO)).replace("\\","/"),"sha256":hashlib.sha256(out.read_bytes()).hexdigest().upper(),"caption":"2x2 final harvest composite: mesh-only, damage-only, RF-u overlay vs fixed, numerical summary panel"}; manp.write_text(json.dumps(man,indent=2)+"\n",encoding="utf-8")
