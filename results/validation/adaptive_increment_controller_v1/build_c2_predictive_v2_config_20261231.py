import base64,json,re,subprocess
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); BASE=REPO/"results/validation/adaptive_increment_controller_v1"; G=REPO/".agents/scripts/Invoke-GuardedSsh.ps1"; OFFLINE=BASE/"C2_PREDICTIVE_V2_OFFLINE_20261231"; OFFLINE.mkdir(parents=True,exist_ok=True)
src=BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_r1.json"; dst=BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v2_r1.json"
cfg=json.loads(src.read_text(encoding="utf-8")); pc=cfg["cycle"]["predictive_refinement"]
pc["version"]="v2"; pc["v2_enabled"]=True
pc["capsule"].update({"max_ahead_l0_mult":10.0,"min_lateral_half_l0_mult":2.5,"lateral_half_fraction":0.30,"ring1_width_l0_mult":1.0,"ring2_width_l0_mult":1.0,"behind_l0_mult":0.5})
pc["v2"]={"enabled":True,"policy":"predictive_v2_fresh_rebuild_active_only_downgrade","rebuild_from_base_mesh":True,
 "active_growth_l0_mult":0.05,"wake_half_width_l0_mult":1.5,"strict_core_radius_l0_mult":1.5,
 "wake_ring1_width_l0_mult":1.0,"wake_ring2_width_l0_mult":1.0,"strict_ring1_width_l0_mult":1.0,"strict_ring2_width_l0_mult":1.0,
 "hole_downgrade_mature_clearance_l0_mult":1.5,"remove_expired_regions":True,"retry_expires_after_retry_cycle":True,
 "ring1_h_over_l0":1.0,"ring2_h_over_l0":2.0,"core_h_over_l0":0.5,
 "element_budget":{"target_max":14000,"review_max":16000,"shrink_scales":[1.0,0.75,0.5,0.25,0.1]}}
pc["adaptive_advance"].update({"min_factor":0.5,"max_factor":1.0,"restore_multiplier":1.25,"low_growth_streak_required":2})
cfg["cycle"]["adaptive_advance"]["min_factor"]=0.5
cfg["variant"]="CASE2_V2_D030_PB_LPC_REDUCED_PREDICTIVE_V2_R1"
cfg["solver"]["notes"]="Fresh Case2 Predictive V2 validation; clone predictive R1 config with only Predictive V2 settings (fresh rebuild/narrow wake/active-only/downgrade/element budget/adaptive .5-1 bounds)."
dst.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8")
print("WROTE",dst)
# fetch Step0 frozen deck read-only from completed 1432534 run
def sh(c): return subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(G),"-RemoteCommand",c,"-TimeoutSeconds","120"],capture_output=True,text=True,cwd=str(REPO))
rem="/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_predictive_r1_lq64_entryq/donor/coarse_donor/AUTOC2_REDUCED_FRESH_V2D030_STEP0.inp"; r=sh("base64 -w 0 "+rem); lines=[x.strip() for x in r.stdout.splitlines() if re.fullmatch(r"[A-Za-z0-9+/=]+",(x.strip() or "!"))]; d=base64.b64decode(max(lines,key=len)); p=OFFLINE/"step0_coarse_donor_AUTOC2_REDUCED_FRESH_V2D030_STEP0.inp"; p.write_bytes(d); print("FETCHED",p,len(d))
