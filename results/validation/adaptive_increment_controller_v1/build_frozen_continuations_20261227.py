import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE))
import autonomous_driver_v1 as core
import build_autodrv_stageb_packages as stageb
CFG_DIR=HERE/"autonomous_driver_configs"; VER=HERE/"frozen_checkpoint_verify_20261227"
def sha(p):
 h=hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest().upper()
# Update only Case4 dynamic run-state target 9 -> latest verified accepted cycle 10; frozen framework unchanged.
c4p=CFG_DIR/"case4_consolidated_v24.json"; c4=json.loads(c4p.read_text(encoding="utf-8"))
assert c4.get("framework_version")=="CONSOLIDATED_GUARD_RECEIVER_V1"
c4["cycle"]["rollback"]["resume_from_accepted_cycle"]=10
c4["cycle"].setdefault("retained_peak_rf2_kN",0.71750227)
c4["status"]="CONFIGURED_CONSOLIDATED_FROZEN_V1_RESUME_CYCLE10"
c4p.write_text(json.dumps(c4,indent=2,sort_keys=False)+"\n",encoding="utf-8",newline="\n"); core.load_case_config(path=c4p)
JOBS=[
 {"case":"case3","config_file":"case3_consolidated_v23.json","resume_cycle":16,"attempt":"cycle16_att01_h0_r6","u2_mm":0.15575595,"rf2_kN":1.670192,"elems":50954,"retained_peak":4.7555836,"threshold":0.23777918,
  "out_dir":"P3_case3_singlejob_v21disc6l0_peakb_guardfix_r8_lq64_entryq","bundle":"AUTODRV_C3_BUNDLE.tar.gz",
  "pbs":"submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R8.pbs","manifest":"M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R8_MANIFEST.json",
  "job":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R8","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq",
  "contract":"AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64_R8","campaign":"AUTODRV_V1_CASE3_V21DISC6L0_PEAKB_R8","operation":"AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21DISC6L0_PEAKB_FIX_LQ64_R8"},
 {"case":"case2","config_file":"case2_consolidated_v32.json","resume_cycle":2,"attempt":"cycle02_att03_h0","u2_mm":0.0054651429,"rf2_kN":0.49761119,"elems":7553,"retained_peak":0.52064362,"threshold":0.026032181,
  "out_dir":"P1_case2_singlejob_v21disc6l0_guardfix_r7_lq64_entryq","bundle":"AUTODRV_C2_BUNDLE.tar.gz",
  "pbs":"submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R7.pbs","manifest":"M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R7_MANIFEST.json",
  "job":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R7","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_r5_entryq",
  "contract":"AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX_R7","campaign":"AUTODRV_V1_CASE2_V21DISC6L0_GUARDFIX_R7","operation":"AUTODRV_V1_CASE2_SINGLEJOB_RUN_V21DISC6L0_GUARDFIX_R7"},
 {"case":"case4","config_file":"case4_consolidated_v24.json","resume_cycle":10,"attempt":"cycle10_att01_h0","u2_mm":0.0070200653,"rf2_kN":0.15310248,"elems":22812,"retained_peak":0.71750227,"threshold":0.035875113,
  "out_dir":"P2_case4_singlejob_v21disc4l0_guardfix_r5_lq64_entryq","bundle":"AUTODRV_C4_BUNDLE.tar.gz",
  "pbs":"submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R5.pbs","manifest":"M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R5_MANIFEST.json",
  "job":"PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R5","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_guardfix_r4_entryq",
  "contract":"AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_GUARDFIX_R5","campaign":"AUTODRV_V1_CASE4_V21DISC4L0_GUARDFIX_R5","operation":"AUTODRV_V1_CASE4_SINGLEJOB_RUN_V21DISC4L0_GUARDFIX_R5"},
]
results=[]
for j in JOBS:
 cfgp=CFG_DIR/j["config_file"]; cfg=core.load_case_config(path=cfgp)
 rb=cfg["cycle"]["rollback"]
 assert int(rb["resume_from_accepted_cycle"])==j["resume_cycle"], (j["case"],rb["resume_from_accepted_cycle"],j["resume_cycle"])
 cpv=VER/j["case"]
 assert (cpv/"checkpoint.json").is_file() and (cpv/"mesh_damage_snapshot.json").is_file()
 cp=core.assert_resume_checkpoint(cpv,cfg)
 assert cp["case_id"]==j["case"] and int(cp["accepted_cycles"])>=j["resume_cycle"]
 # build package
 spec={"case_id":j["case"],"config_name":j["config_file"],"out_dir":j["out_dir"],"bundle_name":j["bundle"],"pbs_name":j["pbs"],"manifest_name":j["manifest"],"job_name":j["job"],"run_dir":j["run_dir"],"contract_id":j["contract"],"batch_name":"M1_"+j["job"],"campaign_id":j["campaign"],"operation_id":j["operation"],
  "purpose":f"{j['case']} consolidated CONSOLIDATED_GUARD_RECEIVER_V1 continuation from verified accepted cycle {j['resume_cycle']} ({j['attempt']}) after stopping prior job; checkpoint inheritance asserted; frozen template only; no patch-by-patch changes.","walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
 built=stageb.build_one(spec)
 rec={"case":j["case"],"config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/"+j["config_file"],"config_sha256":sha(cfgp),"framework_version":cfg.get("framework_version"),"resume_cycle":j["resume_cycle"],"attempt":j["attempt"],"retained_peak_rf2_kN":j["retained_peak"],"severance_threshold_kN":j["threshold"],"out_dir":j["out_dir"],"run_dir":j["run_dir"],"job_name":j["job"],"pbs_name":j["pbs"],"pbs_sha256":built["pbs_sha256"],"manifest_name":j["manifest"],"manifest_sha256":built["manifest_sha256"],"bundle_name":j["bundle"],"bundle_sha256":built["bundle_sha256"],"command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],
  "checkpoint_assertion":{"pass":True,"case_id":cp["case_id"],"accepted_cycles":cp["accepted_cycles"],"target_cycle":j["resume_cycle"],"checkpoint_status":cp.get("status"),"checkpoint_config_sha256":cp.get("config_sha256")}}
 results.append(rec); print(j["case"],"BUILT",rec["config_sha256"],rec["manifest_sha256"],rec["pbs_sha256"],rec["bundle_sha256"],rec["command_sha256"],"assert PASS")
(HERE/"FROZEN_CONTINUATION_PACKAGES_20261227.json").write_text(json.dumps({"framework_version":"CONSOLIDATED_GUARD_RECEIVER_V1","template_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/CONSOLIDATED_GENERIC_FRAMEWORK_TEMPLATE_V1.json","jobs":results},indent=2)+"\n",encoding="utf-8")
