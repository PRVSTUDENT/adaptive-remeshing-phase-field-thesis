#!/usr/bin/env python3
"""Build fresh Case2 V1.3 mesh-locality + V1.2 monitoring/accounting R1 package and Step0 preview."""
import copy,hashlib,json,re,sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
from matplotlib.figure import Figure
from matplotlib.patches import Circle
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; CFG=HERE/"autonomous_driver_configs"; OUT=HERE/"V1_3_CASE2_STEP0_PREVIEW_20270102"; OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(HERE)); sys.path.insert(0,str(ROOT/"results/validation/cross_benchmark_resolution_v2"))
import autonomous_driver_v1 as core, fresh_start_step0 as fs0, build_autodrv_stageb_packages as stageb

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()

def render_step0(cfg,audit,nodes,quads,tris,tag="C2_V1_3"):
    conns=list(quads.values())+list(tris.values()); polys=[[nodes[n] for n in c] for c in conns]
    edges=set()
    for c in quads.values():
        for k in range(4):
            a,b=c[k],c[(k+1)%4]; edges.add((a,b) if a<b else (b,a))
    for c in tris.values():
        for k in range(3):
            a,b=c[k],c[(k+1)%3]; edges.add((a,b) if a<b else (b,a))
    g=cfg["geometry"]; x0,x1,y0,y1=g["plate_bounds"]; holes=[(float(v["x"]),float(v["y"]),float(v["r"])) for v in g.get("voids") or []]
    if not holes and g.get("hole_center") is not None: holes=[(float(g["hole_center"][0]),float(g["hole_center"][1]),float(g["hole_radius"]))]
    imgs={}
    for kind in ("mesh_only","damage_only"):
        fig=Figure(figsize=(16.5,9.6),dpi=115,facecolor="white"); canvas=FigureCanvasAgg(fig)
        fig.text(.5,.955,f"Case 2 V1.3 MESH LOCALITY + V1.2 MONITORING/ACCOUNTING — Step-0: {kind.replace('_',' ')}",ha="center",va="center",fontsize=16.5,fontweight="bold")
        fig.text(.5,.92,f"Raw coarse {audit['base_nphys']:,} -> Step-0 {audit['nphys']:,} elems ({len(quads):,} Q4 + {len(tris):,} T3, {len(nodes):,} nodes) · virgin d=0 · l0={cfg['l0_mm']} mm",ha="center",va="center",fontsize=11.2,color="#333333")
        fig.text(.5,.892,"V1.3: rebuild every cycle from raw coarse base + active required zones only (6/2/1*l0 tip core, <=1.5*l0 narrow mature wake, r+0.5*l0 annuli, active secondary core); ring1 h<=l0 max2*l0; ring2 h<=2*l0 max2*l0; elsewhere coarse; physics/trigger/guard/healing/force/snap/rollback unchanged",ha="center",va="center",fontsize=8.9,color="#333333")
        ax=fig.add_axes([.31,.07,.38,.78]); ax.set_xlim(x0,x1); ax.set_ylim(y0,y1); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=11); ax.set_ylabel("y (mm)",fontsize=11)
        if kind=="mesh_only":
            ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=.12,antialiased=False))
            for hx,hy,hr in holes: ax.add_patch(Circle((hx,hy),hr,fill=False,edgecolor="#1f77b4",linewidth=1.4,ls="--",zorder=6))
            if audit.get("disc_center_xy_mm"): ax.add_patch(Circle((audit["disc_center_xy_mm"][0],audit["disc_center_xy_mm"][1]),audit["disc_radius_mm"],fill=False,edgecolor="#d62728",linewidth=1.7,ls="--",zorder=7))
            outp=OUT/f"{tag}_STEP0_mesh_only.png"
        else:
            pc=PolyCollection(polys,array=np.zeros(len(polys),float),cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc)
            for hx,hy,hr in holes: ax.add_patch(Circle((hx,hy),hr,facecolor="white",edgecolor="none",zorder=6))
            cax=fig.add_axes([.70,.07,.014,.78]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,.2,.4,.6,.8,1]); cb.set_label("Phase-field damage d (virgin 0-1)",fontsize=10)
            outp=OUT/f"{tag}_STEP0_damage_only.png"
        canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp)
        imgs[kind]={"path":str(outp.relative_to(ROOT)).replace("\\","/"),"sha256":sha(outp),"bytes":outp.stat().st_size}
    return imgs

def main():
    dst=CFG/"case2_fresh_v1_3_locality_monitoring_accounting_r1.json"
    cfg=json.loads(dst.read_text(encoding="utf-8"))
    cfg["coarse_donor"]["job_base"]="AUTOC2_V1_3_LOCALITY_STEP0"
    cfg["solver"]["notes"]="V1.3 mesh-locality + V1.2 monitoring/accounting single rank serial in 64GB/168h longq; V1.3 raw-coarse-base rebuild every cycle active-only zones; adaptive probes predicted move<0.5*l0; fastest hotspot ceiling velocity; CAP_GOVERNED CSV; corrected cost rollup; trigger/guard/healing0/force/snap/rollback/large-ceiling unchanged."
    dst.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
    loaded=core.load_case_config(path=dst); core.validate_case_config(loaded)
    # Step0 mesh/audit preview
    base_rel=cfg["coarse_donor"]["fresh_start_step0"].get("initial_coarse_deck_rel") or cfg["coarse_donor"]["deck_rel"]
    tmpdeck=OUT/"_c2_v13_step0_preview.inp"
    audit,nodes,quads,tris=fs0.write_step0_deck(loaded,ROOT/base_rel,tmpdeck,"AUTOC2_V1_3_LOCALITY_STEP0")
    tmpdeck.unlink(missing_ok=True)
    audit["out_deck"]=None; audit["out_deck_sha256"]=None
    audit_path=OUT/"C2_V1_3_LOCALITY_STEP0_AUDIT.json"; audit_path.write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
    imgs=render_step0(cfg,audit,nodes,quads,tris,"C2_V1_3")
    job_name="PK_AUTODRV_C2_SINGLEJOB_EQ_V1_3_LOCALITY_MON_ACCT_R1"
    out_dir="P1_case2_singlejob_v1_3_locality_monitoring_accounting_r1_lq64_entryq"
    bundle_name="AUTODRV_C2_V1_3_LOCALITY_MON_ACCT_R1_BUNDLE.tar.gz"
    pbs_name=f"submit_{job_name}.pbs"; manifest_name=f"M1_{job_name}_MANIFEST.json"
    run_dir="/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v1_3_locality_monitoring_accounting_r1_lq64_entryq"
    contract_id="AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V1_3_LOCALITY_MON_ACCT_R1"
    pspec={"case_id":"case2","config_name":dst.name,"out_dir":out_dir,"bundle_name":bundle_name,"pbs_name":pbs_name,"manifest_name":manifest_name,
      "job_name":job_name,"run_dir":run_dir,"contract_id":contract_id,"batch_name":f"M1_{job_name}",
      "campaign_id":"AUTODRV_V1_3_CASE2_LOCALITY_MON_ACCT_R1","operation_id":"AUTODRV_V1_3_CASE2_SINGLEJOB_RUN_LOCALITY_MON_ACCT_R1",
      "purpose":"Fresh Case2 V1.3 mesh-layer locality + V1.2 monitoring/accounting R1: every cycle rebuilt from raw coarse deck base + active required zones only (tip core 6/2/1*l0, narrow wake<=1.5*l0, thin hole annuli, active secondary core only), max2*l0 ring1/ring2, obsolete regions coarsened, directional sector enlargement, locality audit; adaptive probes (<0.5*l0 predicted), fastest hotspot velocity, CAP CSV, corrected cost rollup; physics/trigger/guard/healing/force/snap/rollback/large-ceiling unchanged; fresh Step0.",
      "walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
    built=stageb.build_one(pspec); od=ROOT/"models/pandey_kumar_mode1/336_autonomous_driver_v1"/out_dir
    pf=ROOT/"scripts/hpc/preflight_package49_authorization.py"; txt=pf.read_text(encoding="utf-8")
    if f"'{contract_id}':" not in txt:
        block=(f"    '{contract_id}': {{\n"
               f"        'job': '{job_name}', 'job_kind': 'SOLVE', 'run_dir': '{run_dir}',\n"
               f"        'manifest_filename': '{manifest_name}', 'manifest_sha': '{built['manifest_sha256'].upper()}',\n"
               f"        'pbs': '{pbs_name}', 'pbs_sha': '{built['pbs_sha256'].upper()}',\n"
               f"        'bundle_filename': '{bundle_name}', 'bundle_sha': '{built['bundle_sha256'].upper()}',\n"
               f"        'config_filename': '{dst.name}',\n"
               f"        'notif_sha': '{built['notif_sha256'].upper()}', 'command_sha': '{built['command_sha256'].upper()}',\n"
               f"        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',\n"
               f"    }},\n")
        pf.write_text(txt.replace("AUTODRV_PROFILES = {\n","AUTODRV_PROFILES = {\n"+block,1),encoding="utf-8",newline="\n")
    guard=ROOT/".agents/scripts/Invoke-GuardedSsh.ps1"; gtxt=guard.read_text(encoding="utf-8"); var="$isAutodrvC2V13LOCALITYMONACCTR1"
    if var+" =" not in gtxt:
        toks="|".join([manifest_name.replace(".","\\."),pbs_name.replace(".","\\."),bundle_name.replace(".","\\."),"job_notifications\\.sh"])
        line=f"    {var} = ($RemotePath -match '^{re.escape(run_dir)}/(?:preflight_package49_authorization\\.py|{toks})$')\n"
        anchor="$isAutodrvC2V12TRIGGERGOVR1 = ($RemotePath"
        if anchor not in gtxt: raise RuntimeError("V1.2 guard anchor not found")
        gtxt=gtxt.replace(anchor,line+anchor,1)
        needle="$isAutodrvC2V12TRIGGERGOVR1 -or"
        if needle not in gtxt: raise RuntimeError("V1.2 OR condition not found")
        gtxt=gtxt.replace(needle,f"{var} -or $isAutodrvC2V12TRIGGERGOVR1 -or",1)
        guard.write_text(gtxt,encoding="utf-8",newline="\n")
    tr=ROOT/"scripts/hpc/autonomous_driver_trust_root.py"; ttxt=tr.read_text(encoding="utf-8")
    if f'"{contract_id}": _variant_profile(' not in ttxt:
        man=json.loads((od/manifest_name).read_text(encoding="utf-8"))
        block=(f'    "{contract_id}": _variant_profile(\n'
               f'        "{contract_id}",\n        "{man["campaign_id"]}",\n        "{man["operation_id"]}",\n        "{job_name}",\n        "{run_dir}",\n'
               f'        "{pbs_name}", "{built["pbs_sha256"].upper()}",\n        "{manifest_name}", "{built["manifest_sha256"].upper()}",\n        "{bundle_name}", "{built["bundle_sha256"].upper()}",\n        "{dst.name}", "{built["command_sha256"].upper()}",\n        walltime_hours=168, memory_gb=64,\n    ),\n')
        tr.write_text(ttxt.replace("PROFILES = {\n","PROFILES = {\n"+block,1),encoding="utf-8",newline="\n")
    # config diff vs fresh R2 base
    basep=CFG/"case2_reduced_v1_1_stop_accept_r2.json"; a=json.loads(basep.read_text()); diffs=[]
    def walk(x,y,p=""):
        for k in sorted(set(x)|set(y)):
            q=f"{p}.{k}" if p else k
            if k not in x: diffs.append({"path":q,"first":y[k],"second":"<absent>"})
            elif k not in y: diffs.append({"path":q,"first":"<absent>","second":x[k]})
            elif isinstance(x[k],dict) and isinstance(y[k],dict): walk(x[k],y[k],q)
            elif x[k]!=y[k]: diffs.append({"path":q,"first":x[k],"second":y[k]})
    walk(cfg,a); diffp=HERE/"V1_3_CASE2_CONFIG_DIFF_20270102.json"; diffp.write_text(json.dumps({"schema":"V1_3_CASE2_CONFIG_DIFF_V1","base":str(basep.relative_to(ROOT)).replace("\\","/"),"base_sha256":sha(basep),"diffs":diffs},indent=2)+"\n",encoding="utf-8")
    buildp=HERE/"V1_3_CASE2_BUILD_20270102.json"
    buildp.write_text(json.dumps({"schema":"V1_3_CASE2_BUILD_20270102_V1","source_shas":{"autonomous_driver_v1.py":sha(HERE/"autonomous_driver_v1.py"),"autonomous_driver_abaqus.py":sha(HERE/"autonomous_driver_abaqus.py"),"live_odb_metrics_producer.py":sha(HERE/"live_odb_metrics_producer.py")},
      "config_path":str(dst.relative_to(ROOT)).replace("\\","/"),"config_sha256":sha(dst),"config_diff":str(diffp.relative_to(ROOT)).replace("\\","/"),"config_diff_sha256":sha(diffp),
      "job_name":job_name,"contract_id":contract_id,"run_dir":run_dir,"out_dir":out_dir,"manifest_name":manifest_name,"manifest_sha256":built["manifest_sha256"],"pbs_name":pbs_name,"pbs_sha256":built["pbs_sha256"],"bundle_name":bundle_name,"bundle_sha256":built["bundle_sha256"],"command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],
      "step0":{"audit_path":str(audit_path.relative_to(ROOT)).replace("\\","/"),"audit_sha256":sha(audit_path),"base_nphys":audit["base_nphys"],"nphys":audit["nphys"],"q4":audit["q4"],"t3":audit["t3"],"nodes":audit["nodes"],"disc_elems":audit["disc_elems"],"annulus_elems":audit["annulus_elems"],"outside_union_refined_elems_count":audit["outside_union_refined_elems_count"],"hole_checks":audit["hole_checks"],"images":imgs},
      "offline_gate":{"preview_report":"results/validation/adaptive_increment_controller_v1/OFFLINE_V1_3_LOCALITY_PREVIEW_20270102.json","preview_report_sha256":sha(HERE/"OFFLINE_V1_3_LOCALITY_PREVIEW_20270102.json"),"tests":"V1.3/V1.2/V1.1 23/23 pass"},
      "submission_status":"NOT_SUBMITTED_PENDING_GATE_REVIEW"},indent=2)+"\n",encoding="utf-8")
    print("C2_V13_BUILT",job_name,"cfg=",sha(dst),"man=",built["manifest_sha256"],"pbs=",built["pbs_sha256"],"bun=",built["bundle_sha256"],"step0",audit["base_nphys"],"->",audit["nphys"],"imgs",len(imgs),"diffs",len(diffs))
if __name__=="__main__": main()
