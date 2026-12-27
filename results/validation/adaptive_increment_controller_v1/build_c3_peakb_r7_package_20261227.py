import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[2]; sys.path.insert(0,str(HERE))
import build_autodrv_stageb_packages as stageb
import autonomous_driver_v1 as core
CFG_DIR=HERE/"autonomous_driver_configs"; CFG=CFG_DIR/"case3_v22.json"; OUT=HERE/"C3_PEAKB_R7_PACKAGE_BUILD_20261227.json"
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
base=json.loads((CFG_DIR/"case3_v21.json").read_text(encoding="utf-8")); cfg=copy.deepcopy(base)
cfg["title"]="C3 V21DISC6L0_PEAKB_FIX_LQ64_R7 damage-band threshold alignment continuation from accepted cycle16"
cfg["status"]="CONFIGURED_R7_DAMAGE_BAND_015_CYCLE16"; cfg["variant"]="C3_PEAKB_R7_DAMAGEBAND_CYCLE16"
rb=cfg["cycle"]["rollback"]; rb.update({"resume_from_accepted_cycle":16,"restart_last_accepted_on_resume":False,"allow_config_change_on_resume":True,"allow_config_change_on_snap_resume":True,"resume_after_terminal_snap":True})
cfg["cycle"]["retained_peak_rf2_kN"]=4.7555836
cfg["cycle"]["u2_hold_compare_tol_mm"]=1.0e-8
cg=cfg["coverage_guard"]
cg["band_include_damage_threshold"]=0.15
cg["notes"]="R7 continuation from accepted c16 after R6 c17 exhausted max coverage halvings8 on 6 right-side central-hole damage nodes (x~46-47,y~50-52) d=0.1502-0.1576 just beyond hole_clearance0.5mm, i.e. early re-nucleation hotspot outside refined. Generic receiver-coverage alignment: include donor nodes with d>=damage_threshold0.15 as refinement/h-guard band centers via band_include_damage_threshold=0.15 (default was 0.5), so right-rim damage is refined rather than exempted; hole_clearance0.5 unchanged; thresholds h<=l0/2, damage>=0.15, coarse-ahead4*l0, enlargements3, halvings8, hold5%, healing0, 5% severance unchanged. Resume c16 u2=0.15575595 mm RF2=1.670192 kN 50954 elems, peak4.7555836 target0.23777918."
cfg["v22_change_note"]="27 Dec 2026 Case3 R7 continuation from accepted c16 after R6 STOPPED_COVERAGE_GUARD_LIMIT max halvings8 at c17 h8 on right-side central-hole re-nucleation nodes d0.1502-0.1576 just outside 0.5mm hole-clearance zone. Generic band alignment: band_include_damage_threshold 0.5->0.15 so all damage>=0.15 donor nodes become receiver refinement/h-guard centers; thresholds/hole clearance unchanged; no exemption widening. Tests: band centers near right rim 3 at 0.15 vs 0 at 0.5."
CFG.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
loaded=core.load_case_config(path=CFG); assert loaded["case_id"]=="case3" and loaded["cycle"]["retained_peak_rf2_kN"]==4.7555836
spec={"case_id":"case3","config_name":"case3_v22.json","out_dir":"P3_case3_singlejob_v21disc6l0_peakb_guardfix_r7_lq64_entryq","bundle_name":"AUTODRV_C3_BUNDLE.tar.gz",
 "pbs_name":"submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R7.pbs","manifest_name":"M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R7_MANIFEST.json",
 "job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R7","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_r7_entryq",
 "contract_id":"AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64_R7","batch_name":"M1_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R7",
 "campaign_id":"AUTODRV_V1_CASE3_V21DISC6L0_PEAKB_R7","operation_id":"AUTODRV_V1_CASE3_SINGLEJOB_RUN_V21DISC6L0_PEAKB_FIX_LQ64_R7",
 "purpose":"Case3 R7 continuation from accepted c16 after R6 max halvings8 at c17 on right-side central-hole re-nucleation damage nodes d0.1502-0.1576 just outside hole clearance0.5; generic band_include_damage_threshold0.15 aligns receiver band centers with coverage damage threshold, refining rather than exempting; thresholds unchanged; priority Case3; do not disturb Case2 R5 1431691 or Case4 R4 1431676.","walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
built=stageb.build_one(spec)
out={"schema":"C3_PEAKB_R7_PACKAGE_BUILD_V1","date":"2026-12-27","status":"BUILT_VERIFY_PENDING","job_name":spec["job_name"],"run_dir":spec["run_dir"],"out_dir":spec["out_dir"],
 "config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v22.json","config_sha256":sha(CFG),
 "manifest_path":"models/pandey_kumar_mode1/336_autonomous_driver_v1/"+spec["out_dir"]+"/"+spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],
 "pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],
 "command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"walltime_hours":168,"memory_gb":64,"ncpus":1,
 "resume_from":{"cycle":16,"attempt_id":"cycle16_att01_h0_r6","u2_mm":0.15575595,"rf2_kN":1.670192,"elements":50954},"retained_peak_rf2_kN":4.7555836,"severance_threshold_kN":0.23777918,"band_include_damage_threshold":0.15,"hole_clearance_mm":0.5}
OUT.write_text(json.dumps(out,indent=2)+"\n"); print(json.dumps(out,indent=2))
