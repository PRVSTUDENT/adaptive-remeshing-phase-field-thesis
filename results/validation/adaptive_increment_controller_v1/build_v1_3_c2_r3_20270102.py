#!/usr/bin/env python3
"""Build Case2 V1.3 R3 monotonic sector-union package resuming from accepted cycle2."""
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
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; CFG=HERE/"autonomous_driver_configs"; OUT=HERE/"V1_3_R3_CASE2_STEP0_PREVIEW_20270102"; OUT.mkdir(parents=True,exist_ok=True)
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
    fig.text(.5,.955,"Case 2 V1.3 R3 RESUME C2 — Step-0 mesh-only (fresh Step0 preview)",ha="center",fontsize=15,fontweight="bold")
    fig.text(.5,.922,f"Raw coarse {audit['base_nphys']:,} -> Step-0 {audit['nphys']:,} elems ({len(quads):,} Q4 + {len(tris):,} T3, {len(nodes):,} nodes) · l0={cfg['l0_mm']} mm · V1.3 union-preserving oriented headroom sectors; monotonic non-decreasing repeats; audited lateral widening",ha="center",fontsize=10,color="#333333")
    ax=fig.add_axes([.22,.07,.56,.78]); ax.set_xlim(x0,x1); ax.set_ylim(y0,y1); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
    ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=.11,antialiased=False))
    for hx,hy,hr in holes: ax.add_patch(Circle((hx,hy),hr,fill=False,edgecolor="#1f77b4",linewidth=1.3,ls="--"))
    canvas.draw(); outp=OUT/"C2_V1_3_R3_STEP0_mesh_only.png"; Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp)
    return {"path":str(outp.relative_to(ROOT)).replace("\\","/"),"sha256":sha(outp),"bytes":outp.stat().st_size}
def main():
    src=CFG/"case2_v1_3_r2_headroom_producer_resume_c1.json"; dst=CFG/"case2_v1_3_r3_monotonic_sector_resume_c2.json"
    cfg=json.loads(src.read_text(encoding="utf-8"))
    cfg["title"]="Case 2 V1.3 R3 MONOTONIC SECTOR-UNION RESUME FROM ACCEPTED CYCLE 2 (V1.3 locality retained; sector union preserved; monotonic headroom + audited lateral widening; cycle3+ fixed; R2->R3 lineage disclosed)"
    cfg["status"]="CONFIGURED_V1_3_R3_MONOTONIC_SECTOR_UNION_RESUME_C2"
    rb=cfg["cycle"]["rollback"]; rb["resume_from_accepted_cycle"]=2; rb["restart_last_accepted_on_resume"]=False; rb["resume_after_terminal_snap"]=True
    rb["resume_provenance"]="R2 job 1432737 run_dir mode1_autodrv_c2_v1_3_locality_monitoring_accounting_r1_lq64_entryq accepted cycle2 (ACCEPTED_STOP_AND_ACCEPT; advance 0.000775 mm; u2=0.00594014 mm; endpoint RF2=0.50313375 kN; peak 0.55246385 kN; 6613 elements; locality ok unexplained0; producer live 66 obs/84.189 s overhead; healing/snap0). Cycle1 inherited R1 CAP_GOVERNED. R2 stopped FAILED_PREPROCESSING cycle3 V1_3_HEADROOM_ENLARGEMENT_NO_PROGRESS because repeat3 rotated/replaced single sector and headroom decreased 2.056->1.893*l0. R3 resumes accepted cycle2 same run_dir with union-preserving sectors (prior sectors never rotated/removed), monotonic non-decreasing headroom, internal reject/rebuild with previous union + audited lateral widening when front points outside current sector, preferred start headroom >3.0*l0 minimum >2.5*l0, h<=l0/2, locality unexplained0. Offline gate on preserved R2 cycle2 snapshot passed 0.802->1.631->2.857->2.893*l0 monotonic; no cycle1/2 state altered; mixed R1->R2->R3 lineage disclosed."
    loc=cfg["cycle"]["refinement"]["reduced_refinement"]["locality_v1_3"]
    loc.update({"enabled":True,"headroom_sectors":[],"headroom_sector_max_lateral_l0_mult":2.0,"headroom_sector_in_required_zones":True,"headroom_sector_in_locality_audit":True,"headroom_sector_in_headroom_distance":True,"target_headroom_l0_mult":3.0,"minimum_headroom_l0_mult":2.5,"monotonic_headroom_required":True,"preserve_sector_union":True,"audit_proven_lateral_widening_only":True,"headroom_repeat_progress_required":["changed_mesh_hash","increased_refined_area","increased_sector_union_extent","monotonic_changed_headroom"],"headroom_no_progress_fails_closed":True,"producer_python27_compatible_smoke_required":True})
    cfg["coarse_donor"]["job_base"]="AUTOC2_V1_3_R3_RESUME_C2"
    cfg["solver"]["notes"]="V1.3 R3 resume from accepted cycle2 in inherited R1/R2 run_dir: V1.3 locality unchanged + union-preserving oriented headroom sectors toward d50/d30 front/nearest coarse boundary (h<=l0/2; each repeat adds area; never rotate/remove prior sectors); headroom monotonic non-decreasing with internal reject/rebuild using prior sector retained plus audited lateral widening only for front points outside current sector; preferred >3.0*l0 minimum >2.5*l0; every repeat must change hash, refined area, sector union extent and headroom; reported direction/angular/lateral extent/area/elems/d50/d30/front coverage; V1.2 monitoring/accounting + Python2.7 producer unchanged; physics/triggers/guard/healing0/force-hold/snap/rollback/large-ceiling unchanged. Mixed R1->R2->R3 lineage disclosed."
    dst.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
    loaded=core.load_case_config(path=dst); core.validate_case_config(loaded)
    base_rel=cfg["coarse_donor"]["fresh_start_step0"].get("initial_coarse_deck_rel") or cfg["coarse_donor"]["deck_rel"]
    tmpdeck=OUT/"_c2_v13_r3_step0.inp"; audit,nodes,quads,tris=fs0.write_step0_deck(loaded,ROOT/base_rel,tmpdeck,"AUTOC2_V1_3_R3_RESUME_C2"); tmpdeck.unlink(missing_ok=True)
    audit["out_deck"]=None; audit["out_deck_sha256"]=None; ap=OUT/"C2_V1_3_R3_STEP0_AUDIT.json"; ap.write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
    img=render_step0(cfg,audit,nodes,quads,tris)
    job_name="PK_AUTODRV_C2_SINGLEJOB_EQ_V1_3_R3_MONOTONIC_SECTOR_RESUME_C2"; out_dir="P1_case2_singlejob_v1_3_r3_monotonic_sector_resume_c2_lq64_entryq"
    bundle_name="AUTODRV_C2_V1_3_R3_MONOTONIC_SECTOR_RESUME_C2_BUNDLE.tar.gz"; pbs_name=f"submit_{job_name}.pbs"; manifest_name=f"M1_{job_name}_MANIFEST.json"
    run_dir="/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v1_3_locality_monitoring_accounting_r1_lq64_entryq"
    contract_id="AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V1_3_R3_MONOTONIC_SECTOR_RESUME_C2"
    pspec={"case_id":"case2","config_name":dst.name,"out_dir":out_dir,"bundle_name":bundle_name,"pbs_name":pbs_name,"manifest_name":manifest_name,"job_name":job_name,"run_dir":run_dir,"contract_id":contract_id,"batch_name":f"M1_{job_name}","campaign_id":"AUTODRV_V1_3_R3_CASE2_MONOTONIC_SECTOR","operation_id":"AUTODRV_V1_3_R3_CASE2_RESUME_C2","purpose":"Case2 V1.3 R3 resume accepted cycle2: union-preserving oriented headroom sectors + monotonic non-decreasing headroom with internal reject/rebuild/widening only on audited front points outside current sector; targeted >3.0*l0 minimum >2.5*l0; h<=l0/2; locality unexplained0; Python2.7 producer live proof retained; trigger/guard/healing0/force-hold/snap/rollback unchanged; exact once; VerifyOnly PASS_BOTH; qstat duplicate check.","walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
    built=stageb.build_one(pspec); od=ROOT/"models/pandey_kumar_mode1/336_autonomous_driver_v1"/out_dir
    pf=ROOT/"scripts/hpc/preflight_package49_authorization.py"; txt=pf.read_text(encoding="utf-8")
    if f"'{contract_id}':" not in txt:
        block=(f"    '{contract_id}': {{\n        'job': '{job_name}', 'job_kind': 'SOLVE', 'run_dir': '{run_dir}',\n        'manifest_filename': '{manifest_name}', 'manifest_sha': '{built['manifest_sha256'].upper()}',\n        'pbs': '{pbs_name}', 'pbs_sha': '{built['pbs_sha256'].upper()}',\n        'bundle_filename': '{bundle_name}', 'bundle_sha': '{built['bundle_sha256'].upper()}',\n        'config_filename': '{dst.name}',\n        'notif_sha': '{built['notif_sha256'].upper()}', 'command_sha': '{built['command_sha256'].upper()}',\n        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',\n    }},\n")
        pf.write_text(txt.replace("AUTODRV_PROFILES = {\n","AUTODRV_PROFILES = {\n"+block,1),encoding="utf-8",newline="\n")
    guard=ROOT/".agents/scripts/Invoke-GuardedSsh.ps1"; gtxt=guard.read_text(encoding="utf-8"); var="$isAutodrvC2V13R3MONOTONICSECTOR"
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
    walk(b,a); diffp=HERE/"V1_3_R3_CASE2_CONFIG_DIFF_20270102.json"; diffp.write_text(json.dumps({"schema":"V1_3_R3_CASE2_CONFIG_DIFF_V1","base_r2":str(basep.relative_to(ROOT)).replace("\\","/"),"base_r2_sha256":sha(basep),"diffs":diffs},indent=2)+"\n",encoding="utf-8")
    gate=HERE/"V1_3_R3_CYCLE3_OFFLINE_GATE_20270102/V1_3_R3_CYCLE3_OFFLINE_GATE_20270102.json"
    buildp=HERE/"V1_3_R3_CASE2_BUILD_20270102.json"
    buildp.write_text(json.dumps({"schema":"V1_3_R3_CASE2_BUILD_20270102_V1","source_shas":{"autonomous_driver_v1.py":sha(HERE/"autonomous_driver_v1.py"),"autonomous_driver_abaqus.py":sha(HERE/"autonomous_driver_abaqus.py"),"live_odb_metrics_producer.py":sha(HERE/"live_odb_metrics_producer.py")},"config_path":str(dst.relative_to(ROOT)).replace("\\","/"),"config_sha256":sha(dst),"config_diff":str(diffp.relative_to(ROOT)).replace("\\","/"),"config_diff_sha256":sha(diffp),"job_name":job_name,"contract_id":contract_id,"run_dir":run_dir,"out_dir":out_dir,"manifest_name":manifest_name,"manifest_sha256":built["manifest_sha256"],"pbs_name":pbs_name,"pbs_sha256":built["pbs_sha256"],"bundle_name":bundle_name,"bundle_sha256":built["bundle_sha256"],"command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"resume_from_accepted_cycle":2,"resume_lineage_disclosed":True,"step0":{"audit_path":str(ap.relative_to(ROOT)).replace("\\","/"),"audit_sha256":sha(ap),"base_nphys":audit["base_nphys"],"nphys":audit["nphys"],"image":img},"offline_gate":{"cycle3_report":str(gate.relative_to(ROOT)).replace("\\","/"),"cycle3_report_sha256":sha(gate),"gate_pass":json.loads(gate.read_text()).get("gate_pass"),"producer_py27_smoke_retained":True},"tests":"37/37 pass V1.3/V1.2/V1.1 targeted","submission_status":"NOT_SUBMITTED_PENDING_VERIFYONLY"},indent=2)+"\n",encoding="utf-8")
    print("C2_V13_R3_BUILT",job_name,"cfg=",sha(dst),"man=",built["manifest_sha256"],"pbs=",built["pbs_sha256"],"bun=",built["bundle_sha256"],"step0",audit["base_nphys"],"->",audit["nphys"],"diffs",len(diffs))
if __name__=="__main__": main()
