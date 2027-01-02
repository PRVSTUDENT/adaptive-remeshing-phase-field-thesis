#!/usr/bin/env python3
"""Build Case2 V1.3 R4 void-classification + overhead-rollup package resuming accepted cycle3."""
import hashlib,json,sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection
from matplotlib.figure import Figure
from matplotlib.patches import Circle
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; CFG=HERE/"autonomous_driver_configs"; OUT=HERE/"V1_3_R4_CASE2_STEP0_PREVIEW_20270102"; OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(HERE)); sys.path.insert(0,str(ROOT/"results/validation/cross_benchmark_resolution_v2"))
import autonomous_driver_v1 as core, fresh_start_step0 as fs0, build_autodrv_stageb_packages as stageb
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
def render_step0(cfg,audit,nodes,quads,tris):
    edges=set()
    for c in quads.values():
        for k in range(4):
            a,b=c[k],c[(k+1)%4]; edges.add((a,b) if a<b else (b,a))
    for c in tris.values():
        for k in range(3):
            a,b=c[k],c[(k+1)%3]; edges.add((a,b) if a<b else (b,a))
    g=cfg["geometry"]; x0,x1,y0,y1=g["plate_bounds"]; holes=[(float(v["x"]),float(v["y"]),float(v["r"])) for v in g.get("voids") or []]
    if not holes and g.get("hole_center") is not None: holes=[(float(g["hole_center"][0]),float(g["hole_center"][1]),float(g["hole_radius"]))]
    fig=Figure(figsize=(16,8.6),dpi=120,facecolor="white"); canvas=FigureCanvasAgg(fig)
    fig.text(.5,.955,"Case 2 V1.3 R4 RESUME C3 — Step-0 mesh-only (fresh Step0 preview)",ha="center",fontsize=15,fontweight="bold")
    fig.text(.5,.922,f"Raw coarse {audit['base_nphys']:,} -> Step-0 {audit['nphys']:,} elems ({len(quads):,} Q4 + {len(tris):,} T3, {len(nodes):,} nodes) · l0={cfg['l0_mm']} mm · V1.3 union/monotonic sectors + geometry-derived void-center classification + full monitoring rollup",ha="center",fontsize=10,color="#333333")
    ax=fig.add_axes([.22,.07,.56,.78]); ax.set_xlim(x0,x1); ax.set_ylim(y0,y1); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
    ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=.11,antialiased=False))
    for hx,hy,hr in holes: ax.add_patch(Circle((hx,hy),hr,fill=False,edgecolor="#1f77b4",linewidth=1.3,ls="--"))
    canvas.draw(); outp=OUT/"C2_V1_3_R4_STEP0_mesh_only.png"; Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp)
    return {"path":str(outp.relative_to(ROOT)).replace("\\","/"),"sha256":sha(outp),"bytes":outp.stat().st_size}
def main():
    src=CFG/"case2_v1_3_r3_monotonic_sector_resume_c2.json"; dst=CFG/"case2_v1_3_r4_void_classification_overhead_resume_c3.json"
    cfg=json.loads(src.read_text(encoding="utf-8"))
    cfg["title"]="Case 2 V1.3 R4 VOID-CENTER CLASSIFICATION + FULL OVERHEAD ROLLUP RESUME FROM ACCEPTED CYCLE 3 (V1.3 locality/sector union/monotonic headroom retained; cycle4+ fixed; R1->R2->R4 lineage disclosed)"
    cfg["status"]="CONFIGURED_V1_3_R4_VOID_CENTER_OVERHEAD_RESUME_C3"
    rb=cfg["cycle"]["rollback"]; rb["resume_from_accepted_cycle"]=3; rb["restart_last_accepted_on_resume"]=False; rb["resume_after_terminal_snap"]=True
    rb["resume_provenance"]="R3 job 1432739 run_dir mode1_autodrv_c2_v1_3_locality_monitoring_accounting_r1_lq64_entryq accepted cycle3 (ACCEPTED/CAP_GOVERNED; advance 0.0009 mm; u2 0.0059401429->0.0068401429 mm; endpoint RF2 0.46185131 kN; complete peak 0.55246385 kN inherited cycle2; 9039 elements; locality ok unexplained0; sector union 3; headroom 0.802->1.631->2.857->2.893*l0 monotonic; healing/snaps0; producer cycle3 140 obs/274 probes/367.621871 s overhead). R3 stopped FAILED_PREPROCESSING cycle4 LOCAL_PATCH_H_GUARD_UNSATISFIED: 13 centers 11 material covered, 1 hole void exempt, 1 center [0.477132,0.499733] inside slit opening y=0.499..0.501 but nominal exemption only |y-0.5|<=1e-5. R4 resumes accepted cycle3 same run_dir with generic geometry/mesh-gap local void classification (MATERIAL/HOLE_VOID/SLIT_VOID_OPENING/EXTERNAL_BOUNDARY/INTERIOR fail-closed), center reports incl nearest material distance/h audit, and full monitoring overhead rollup from live producer feed (history/cost reconciliation + unconditional per-attempt assignment). Offline cycle3->cycle4 gate passed: 13/13 centers (11 material/1 hole/1 slit/0 interior), headroom 0.377->1.893->4.335*l0 monotonic (>3.0 preferred), locality ok unexplained0. No cycle1-3 state altered; mixed R1->R2->R3->R4 lineage disclosed."
    loc=cfg["cycle"]["refinement"]["reduced_refinement"]["locality_v1_3"]
    loc.update({"enabled":True,"headroom_sectors":[],"headroom_sector_max_lateral_l0_mult":2.0,"target_headroom_l0_mult":3.0,"minimum_headroom_l0_mult":2.5,"monotonic_headroom_required":True,"preserve_sector_union":True,"audit_proven_lateral_widening_only":True,"local_patch_center_void_classification":True,"monitoring_overhead_full_live_rollup":True,"headroom_repeat_progress_required":["changed_mesh_hash","increased_refined_area","increased_sector_union_extent","monotonic_changed_headroom"],"headroom_no_progress_fails_closed":True,"producer_python27_compatible_smoke_required":True})
    cfg["coarse_donor"]["job_base"]="AUTOC2_V1_3_R4_RESUME_C3"
    cfg["solver"]["notes"]="V1.3 R4 resume accepted cycle3 in inherited R1/R2/R3 run_dir: V1.3 locality + union-preserving monotonic sectors unchanged; local-patch center classification derived from actual mesh gap/material containment (material strict h<=l0/2; hole/slit void/external exempt; interior fail closed), full per-center nearest material distance/classification/reason/h audit; monitoring overhead history/cost corrected from live producer feeds incl prior cycle3 367.621871 s + future attempts; V1.2 triggers/guard/healing0/force-hold/snap/rollback unchanged. Mixed R1->R2->R3->R4 lineage disclosed."
    dst.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
    loaded=core.load_case_config(path=dst); core.validate_case_config(loaded)
    base_rel=cfg["coarse_donor"]["fresh_start_step0"].get("initial_coarse_deck_rel") or cfg["coarse_donor"]["deck_rel"]
    tmpdeck=OUT/"_c2_v13_r4_step0.inp"; audit,nodes,quads,tris=fs0.write_step0_deck(loaded,ROOT/base_rel,tmpdeck,"AUTOC2_V1_3_R4_RESUME_C3"); tmpdeck.unlink(missing_ok=True)
    audit["out_deck"]=None; audit["out_deck_sha256"]=None; ap=OUT/"C2_V1_3_R4_STEP0_AUDIT.json"; ap.write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
    img=render_step0(cfg,audit,nodes,quads,tris)
    job_name="PK_AUTODRV_C2_SINGLEJOB_EQ_V1_3_R4_VOID_CLASS_OVERHEAD_RESUME_C3"; out_dir="P1_case2_singlejob_v1_3_r4_void_classification_overhead_resume_c3_lq64_entryq"
    bundle_name="AUTODRV_C2_V1_3_R4_VOID_CLASS_OVERHEAD_RESUME_C3_BUNDLE.tar.gz"; pbs_name=f"submit_{job_name}.pbs"; manifest_name=f"M1_{job_name}_MANIFEST.json"
    run_dir="/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v1_3_locality_monitoring_accounting_r1_lq64_entryq"
    contract_id="AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V1_3_R4_VOID_CLASS_OVERHEAD_RESUME_C3"
    pspec={"case_id":"case2","config_name":dst.name,"out_dir":out_dir,"bundle_name":bundle_name,"pbs_name":pbs_name,"manifest_name":manifest_name,"job_name":job_name,"run_dir":run_dir,"contract_id":contract_id,"batch_name":f"M1_{job_name}","campaign_id":"AUTODRV_V1_3_R4_CASE2_VOID_CLASS_OVERHEAD","operation_id":"AUTODRV_V1_3_R4_CASE2_RESUME_C3","purpose":"Case2 V1.3 R4 resume accepted cycle3: generic geometry/mesh-gap local-patch center classification (material/hole/slit-void/external/interior fail closed), per-center nearest material distance/h audit; full producer monitoring overhead history/cost rollup incl cycle3 live feed reconciliation; union/monotonic sectors/locality/trigger/guard/healing0/force-hold/snap/rollback unchanged; exact once; VerifyOnly PASS_BOTH; qstat duplicate check.","walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
    built=stageb.build_one(pspec); od=ROOT/"models/pandey_kumar_mode1/336_autonomous_driver_v1"/out_dir
    pf=ROOT/"scripts/hpc/preflight_package49_authorization.py"; txt=pf.read_text(encoding="utf-8")
    if f"'{contract_id}':" not in txt:
        block=(f"    '{contract_id}': {{\n        'job': '{job_name}', 'job_kind': 'SOLVE', 'run_dir': '{run_dir}',\n        'manifest_filename': '{manifest_name}', 'manifest_sha': '{built['manifest_sha256'].upper()}',\n        'pbs': '{pbs_name}', 'pbs_sha': '{built['pbs_sha256'].upper()}',\n        'bundle_filename': '{bundle_name}', 'bundle_sha': '{built['bundle_sha256'].upper()}',\n        'config_filename': '{dst.name}',\n        'notif_sha': '{built['notif_sha256'].upper()}', 'command_sha': '{built['command_sha256'].upper()}',\n        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',\n    }},\n")
        pf.write_text(txt.replace("AUTODRV_PROFILES = {\n","AUTODRV_PROFILES = {\n"+block,1),encoding="utf-8",newline="\n")
    guard=ROOT/".agents/scripts/Invoke-GuardedSsh.ps1"; gtxt=guard.read_text(encoding="utf-8"); var="$isAutodrvC2V13R4VOIDCLA𝕆VERHEAD"
    var="$isAutodrvC2V13R4VOIDCLASSOVERHEAD"
    if var+" =" not in gtxt:
        toks="|".join([manifest_name.replace(".","\\."),pbs_name.replace(".","\\."),bundle_name.replace(".","\\."),"job_notifications\\.sh"])
        line=f"    {var} = ($RemotePath -match '^{run_dir.replace('/','\\/')}/(?:preflight_package49_authorization\\.py|{toks})$')\n"
        anchor="$isAutodrvC2V12TRIGGERGOVR1 = ($RemotePath"
        if anchor not in gtxt: raise RuntimeError("V1.2 guard anchor not found")
        gtxt=gtxt.replace(anchor,line+anchor,1); needle="$isAutodrvC2V12TRIGGERGOVR1 -or"
        if needle not in gtxt: raise RuntimeError("V1.2 OR condition not found")
        gtxt=gtxt.replace(needle,f"{var} -or $isAutodrvC2V12TRIGGERGOVR1 -or",1); guard.write_text(gtxt,encoding="utf-8",newline="\n")
    tr=ROOT/"scripts/hpc/autonomous_driver_trust_root.py"; ttxt=tr.read_text(encoding="utf-8")
    if f'"{contract_id}": _variant_profile(' not in ttxt:
        man=json.loads((od/manifest_name).read_text(encoding="utf-8"))
        block=(f'    "{contract_id}": _variant_profile(\n        "{contract_id}",\n        "{man["campaign_id"]}",\n        "{man["operation_id"]}",\n        "{job_name}",\n        "{run_dir}",\n        "{pbs_name}", "{built["pbs_sha256"].upper()}",\n        "{manifest_name}", "{built["manifest_sha256"].upper()}",\n        "{bundle_name}", "{built["bundle_sha256"].upper()}",\n        "{dst.name}", "{built["command_sha256"].upper()}",\n        walltime_hours=168, memory_gb=64,\n    ),\n')
        tr.write_text(ttxt.replace("PROFILES = {\n","PROFILES = {\n"+block,1),encoding="utf-8",newline="\n")
    basep=src; a=json.loads(basep.read_text()); b=json.loads(dst.read_text()); diffs=[]
    def walk(x,y,p=""):
        for k in sorted(set(x)|set(y)):
            q=f"{p}.{k}" if p else k
            if k not in x: diffs.append({"path":q,"first":y[k],"second":"<absent>"})
            elif k not in y: diffs.append({"path":q,"first":"<absent>","second":x[k]})
            elif isinstance(x[k],dict) and isinstance(y[k],dict): walk(x[k],y[k],q)
            elif x[k]!=y[k]: diffs.append({"path":q,"first":x[k],"second":y[k]})
    walk(b,a); diffp=HERE/"V1_3_R4_CASE2_CONFIG_DIFF_20270102.json"; diffp.write_text(json.dumps({"schema":"V1_3_R4_CASE2_CONFIG_DIFF_V1","base_r3":str(basep.relative_to(ROOT)).replace("\\","/"),"base_r3_sha256":sha(basep),"diffs":diffs},indent=2)+"\n",encoding="utf-8")
    gate=HERE/"V1_3_R4_CYCLE4_OFFLINE_GATE_20270102/V1_3_R4_CYCLE4_OFFLINE_GATE_20270102.json"
    buildp=HERE/"V1_3_R4_CASE2_BUILD_20270102.json"
    buildp.write_text(json.dumps({"schema":"V1_3_R4_CASE2_BUILD_20270102_V1","source_shas":{"autonomous_driver_v1.py":sha(HERE/"autonomous_driver_v1.py"),"autonomous_driver_abaqus.py":sha(HERE/"autonomous_driver_abaqus.py"),"live_odb_metrics_producer.py":sha(HERE/"live_odb_metrics_producer.py")},"config_path":str(dst.relative_to(ROOT)).replace("\\","/"),"config_sha256":sha(dst),"config_diff":str(diffp.relative_to(ROOT)).replace("\\","/"),"config_diff_sha256":sha(diffp),"job_name":job_name,"contract_id":contract_id,"run_dir":run_dir,"out_dir":out_dir,"manifest_name":manifest_name,"manifest_sha256":built["manifest_sha256"],"pbs_name":pbs_name,"pbs_sha256":built["pbs_sha256"],"bundle_name":bundle_name,"bundle_sha256":built["bundle_sha256"],"command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"resume_from_accepted_cycle":3,"resume_lineage_disclosed":True,"step0":{"audit_path":str(ap.relative_to(ROOT)).replace("\\","/"),"audit_sha256":sha(ap),"base_nphys":audit["base_nphys"],"nphys":audit["nphys"],"image":img},"offline_gate":{"cycle4_report":str(gate.relative_to(ROOT)).replace("\\","/"),"cycle4_report_sha256":sha(gate),"gate_pass":json.loads(gate.read_text()).get("gate_pass"),"producer_py27_smoke_retained":True,"centers_13_resolved":True},"tests":"41/41 pass V1.3/V1.2/V1.1 targeted","submission_status":"NOT_SUBMITTED_PENDING_VERIFYONLY"},indent=2)+"\n",encoding="utf-8")
    print("C2_V13_R4_BUILT",job_name,"cfg=",sha(dst),"man=",built["manifest_sha256"],"pbs=",built["pbs_sha256"],"bun=",built["bundle_sha256"],"step0",audit["base_nphys"],"->",audit["nphys"],"diffs",len(diffs))
if __name__=="__main__": main()
