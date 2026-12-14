"""Case 3 fixed-mesh reference qualification (Agent 4). Read-only over committed evidence; 0 PBS."""
import csv, json, hashlib, pathlib, subprocess
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = ROOT / "results/validation/case3_reference_qualification"
HEAD = subprocess.run(["git","rev-parse","HEAD"],cwd=ROOT,capture_output=True,text=True).stdout.strip()

def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for chunk in iter(lambda: f.read(1<<20), b''): h.update(chunk)
    return h.hexdigest().upper()

def load_rfu(p):
    rows=list(csv.DictReader(open(p)))
    pts=[]
    for r in rows:
        try: pts.append((float(r['u2_mm']), float(r['rf2_kn']), float(r.get('max_damage') or 0)))
        except Exception: pass
    pts=sorted(pts)
    return pts

def interp(pts,u):
    xs=[p[0] for p in pts]; ys=[p[1] for p in pts]
    if u<xs[0] or u>xs[-1]: return None
    return float(np.interp(u,xs,ys))

def peak_term(pts):
    pk=max(pts,key=lambda x:x[1]); return pk, pts[-1]

ref_p = ROOT/"models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/ref_solve_case3/PK_F1859_REF_C3_rf_u.csv"
j2_p  = ROOT/"models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/job2_adaptive_case3/PK_F1859_J2_C3_rf_u.csv"
ref, j2 = load_rfu(ref_p), load_rfu(j2_p)
rp, rt = peak_term(ref); jp, jt = peak_term(j2)

# Method C envelope from committed per-cycle metrics (terminal + peak per cycle)
mc = json.load(open(ROOT/"results/validation/cost_analysis_extended/case3_method_c_metrics.json"))
mc_pts=[]
for c in mc['per_cycle_metrics']:
    mc_pts.append((c['terminal_u2_mm'], c['terminal_rf2_kn']))
    mc_pts.append((c['terminal_u2_mm'], c['peak_rf2_kn']))
mc_pts=sorted(set(mc_pts))

# matched-u grid
grid=[0.01,0.02,0.03,0.04,0.045,0.05,0.055,0.056]
rows=[]
for u in grid:
    a,b,c = interp(ref,u), interp(j2,u), interp(mc_pts,u)
    def pct(x,y): return None if (x is None or y is None or y==0) else 100*(x-y)/y
    rows.append({"u2_mm":u,"RF2_REF_C3_1424422_12110el_kN":a,"RF2_B45k_J2_C3_1424426_kN":b,
                 "RF2_MethodC_1425070_envelope_kN":c,
                 "J2_vs_REF_pct":pct(b,a),"MC_vs_REF_pct":pct(c,a),
                 "REF_available": a is not None,"J2_available": b is not None,"MC_available": c is not None})
with open(OUT/"MATCHED_DISPLACEMENT_COMPARISON.csv","w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

# B deck identity
b_decks=list((ROOT/"models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/job2_adaptive_case3").glob("*.inp"))
b_info=[{"path":str(p.relative_to(ROOT)),"sha256":sha(p),"bytes":p.stat().st_size} for p in b_decks]

inventory={
 "record":"CASE3_FIXED_REFERENCE_INVENTORY_V1","task_id":"METHOD_C_CASE3_REFERENCE_QUALIFICATION_V1",
 "master_goal":"METHOD_C_NORMAL_BASELINE_RESOLUTION_V1","reviewed_commit":HEAD,
 "executor_model":"muse-ember-1.1","new_pbs_submissions":0,
 "frozen_uel_sha256":"CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
 "runs":[
  {"id":"REF_A","job":"1424422.mmaster02","name":"F1859_REF_C3","kind":"fixed literature reference",
   "elements":12110,"exit":1,"wall_s":605,"pbs_s":642,
   "peak":{"u2_mm":rp[0],"RF2_kN":rp[1]},"terminal":{"u2_mm":rt[0],"RF2_kN":rt[1],"max_damage":rt[2]},
   "load_drop_pct":100*(1-rt[1]/rp[1]),"severance":False,
   "source_csv":str(ref_p.relative_to(ROOT)),"source_csv_sha256":sha(ref_p),"csv_rows":len(ref)},
  {"id":"REF_B_METHODA","job":"1424426.mmaster02","name":"F1859_J2_C3","kind":"F1852 one-shot adaptive (45k B mesh, STATIC)",
   "elements":45009,"exit":1,"wall_s":7214,"pbs_s":7276,
   "peak":{"u2_mm":jp[0],"RF2_kN":jp[1]},"terminal":{"u2_mm":jt[0],"RF2_kN":jt[1],"max_damage":jt[2]},
   "load_drop_pct":100*(1-jt[1]/jp[1]),"severance":False,
   "source_csv":str(j2_p.relative_to(ROOT)),"source_csv_sha256":sha(j2_p),"csv_rows":len(j2),
   "deck_files":b_info},
  {"id":"REF_C_NARROW","job":"1425269.mmaster02","name":"PK_C3_N_ODB","kind":"fixed narrow-band RIKS (26,431 el corridor)",
   "elements":26431,"exit":"wrapper 0 / analysis NOT COMPLETED","wall_s":3158,
   "terminal":{"u2_mm":0.058158480,"RF2_kN":2.444674},"severance":False,
   "note":"Step-2 inc176 2U arc collapse; base deck 39A34B8F... (325 prep manifest). Only run traversing past peak toward hole arrest.",
   "source":"models/pandey_kumar_mode1/325_c22_restart_investigation/c3_fixed_riks_prep/C3_FIXED_RIKS_PREP_MANIFEST_V2.json"},
  {"id":"REF_D_BROAD","job":"1425098.mmaster02","name":"PK_COST_EXT_C3_N","kind":"fixed area-refined STATIC",
   "elements":146747,"exit":1,"wall_s":16876,"cpu_s":16800,
   "peak":{"RF2_kN":5.134822},"terminal":{"u2_mm":0.070048,"RF2_kN":4.128885},
   "load_drop_pct":100*(1-4.128885/5.134822),"severance":False,
   "note":"Peak +18.5% vs 4.33 kN family = mesh-suspect; scalar metrics only (ODB purged). dt_min locked.",
   "source":"results/validation/cost_analysis_extended/case3_normal_metrics.json"},
  {"id":"RIKS_V1_ON_C","job":"1428557.mmaster02","name":"C3_FIXED_RIKS_V1_SOLVE","kind":"fixed RIKS retry on C mesh (max-arc 0.002)",
   "elements":26431,"exit":1,"wall_s":2781,"cpu_s":2690,"accepted":219,"deck_sha256":"C93C950E1AEE29320E4C5C705CFF24C3CC7B8AD01B0D16C43DF5A3E65399C662",
   "outcome":"NUMERICAL_STALL arc-collapse at Step-2 inc162; severance NOT reached; did NOT traverse Ref-C death.",
   "source":"models/pandey_kumar_mode1/325_c22_restart_investigation/c3_fixed_riks_prep/C3_FIXED_RIKS_V1_SOLVE_RECEIPT.json"},
  {"id":"F1861_UNIFORM","job":"1424466.mmaster02","name":"F1861_REF_C3","kind":"uniform reference (85,798 el intended)",
   "elements":85798,"exit":1,"wall_s":6,"increments":0,"severance":False,
   "outcome":"FAILED pre-solver staging gate (subroutine SHA mismatch c593dcb5 vs e5c98b6f); 0 increments; no ODB/RF-u. NOT a reference; recovery not repeated.",
   "source":"results/validation/case3_sync_20261214/F1861_RECOVERY_RECORD.json","deck_sha256":"04C1F7A216226E507E0203FD204F22EBF5906F7808BBDC4E3ADD90187DFF305C"},
  {"id":"METHOD_C_1425070","job":"1425070.mmaster02","name":"PK_COST_EXT_C3_MC","kind":"Method C 60-cycle adaptive (comparator, not fixed reference)",
   "elements_initial":4671,"elements_peak":26611,"exit":0,"wall_s":72944,"cpu_s":72229,
   "peak_RF2_kN":4.331822,"terminal":{"u2_mm":0.271923,"RF2_kN":0.001695},"severance":True,
   "note":"Only Case 3 run reaching 2-ligament severance. Force gates 20/60 PASS, 1 FAIL, 38 near-zero (matched-load recomputation).",
   "source":"results/validation/cost_analysis_extended/case3_method_c_metrics.json"},
 ],
 "qualification_verdict":"PARTIALLY_QUALIFIED",
 "qualified_range":{"u2_mm":[0.0,0.050],"basis":"Joint agreement of REF_A, REF_B and Method C envelope to u=0.050; REF_C extends evidence to 0.058158 but single-mesh/single-run, so post-0.050 is evidence-only, not qualified."},
 "unqualified_range":"u > 0.058158 mm: no fixed-mesh accepted path; all fixed runs stalled/failed before severance."
}
json.dump(inventory, open(OUT/"FIXED_REFERENCE_INVENTORY.json","w"), indent=2)

diagnosis={
 "record":"CASE3_REFERENCE_FAILURE_DIAGNOSIS_V1","reviewed_commit":HEAD,
 "evidence":{
  "STATIC_DISPLACEMENT_CONTROL_BLINDNESS":"VERIFIED — STATIC runs (REF_A, REF_B, REF_D) cannot traverse snap-back; terminal points sit at/just past peak (REF_A 4.65% drop, REF_B 0.33% drop) where dRF/du turns negative. dt_min cutback exhaustion is the recorded death mode in ledger/F1859 audit.",
  "RIKS_ARC_COLLAPSE":"VERIFIED — RIKS runs (REF_C base max-arc 0.05; V1 max-arc 0.002) both die by arc-length collapse (inc176 / inc162) with dArc~1e-4, zero negative eigenvalues reported in V1 receipt. V1 3-change bundle (init-arc, max-arc, CONTROLS-15) prevents isolated attribution.",
  "MESH_RESOLUTION":"PARTIAL — 12k/26k/45k agree on peak ~4.33 kN (REF_A/REF_B/MethodC peaks within 0.2%); 147k broad mesh peak +18.5% is mesh-suspect/outlier, NOT finer-is-truer. No fixed mesh demonstrated eastern-ligament completion, so mesh sufficiency for severance is UNPROVEN, not disproven.",
  "CONSTITUTIVE_IMPLEMENTATION":"NO EVIDENCE OF DEFECT in fixed solves — identical frozen CE8D5EDC UEL across REF_A/B/C/D/V1; elastic-branch agreement to 0.05 mm across independent meshes supports implementation parity pre-initiation. Post-initiation divergence is path/arc instability, not demonstrated constitutive error.",
  "F1861":"VERIFIED NON-NUMERICAL — staging hash gate, 0 increments. Excluded from all numerical rankings."
 },
 "hypotheses_not_evidence":[
   "That a single RIKS parameter change (e.g. max-arc alone) would sever on B mesh — V1 bundle confounds init-arc+max-arc+iterations.",
   "That 45k B mesh resolution alone guarantees eastern-ligament traversal — B died at peak under STATIC, RIKS-on-B untested.",
   "That 147k mesh is the truth — its +18.5% peak contradicts the 3-way ~4.33 kN consensus and it also failed to sever."
 ],
 "smallest_discriminating_experiment":"ONE bounded RIKS solve on existing 45,009-el B mesh (deck in inventory), frozen CE8D5EDC, Step-1 STATIC to 0.05 unchanged, Step-2 RIKS with SINGLE declared change vs REF_C base family (max-arc 0.002, init-arc retained 0.002, NO CONTROLS card) so max-arc effect isolates vs V1 bundle. Fresh Decision A required; not executed here."
}
json.dump(diagnosis, open(OUT/"REFERENCE_FAILURE_DIAGNOSIS.json","w"), indent=2)

# --- plots ---
fig,axes=plt.subplots(1,3,figsize=(15,4.6))
for pts,lab,c in [(ref,"REF-A 1424422 (12,110 el, STATIC)","C0"),(j2,"REF-B 1424426 (45,009 el, STATIC)","C3")]:
    axes[0].plot([p[0] for p in pts],[p[1] for p in pts],label=lab,color=c,lw=1.6)
axes[0].plot([p[0] for p in mc_pts],[p[1] for p in mc_pts],label="Method C 1425070 envelope (comparator)",color="C2",lw=1.2,alpha=.7)
axes[0].axvline(0.058158,color="k",ls="--",lw=1); axes[0].text(0.062,3.4,"Ref-C death\n0.058158",fontsize=8)
axes[0].set_xlabel("u2 (mm)"); axes[0].set_ylabel("RF2 (kN)"); axes[0].set_title("Force-displacement (full range)"); axes[0].legend(fontsize=8); axes[0].grid(alpha=.3)
# zoom onset
for pts,lab,c in [(ref,"REF-A","C0"),(j2,"REF-B","C3")]:
    z=[p for p in pts if p[0]<=0.062]
    axes[1].plot([p[0] for p in z],[p[1] for p in z],label=lab,color=c,lw=1.8,marker="o",ms=2)
axes[1].plot([0.058158],[2.444674],"ks",ms=7,label="Ref-C terminal (26,431 el)")
axes[1].axvline(0.050,color="gray",ls=":",lw=1); axes[1].text(0.0505,2.0,"qualified ≤0.050",fontsize=8)
axes[1].set_xlim(0.04,0.062); axes[1].set_xlabel("u2 (mm)"); axes[1].set_ylabel("RF2 (kN)")
axes[1].set_title("Initiation / snap-back onset zoom"); axes[1].legend(fontsize=8); axes[1].grid(alpha=.3)
# cost
labels=["REF-A\n12k","REF-B\n45k","REF-C\n26k","REF-D\n147k","RIKS-V1\n26k","MethodC\n4.7→26k"]
walls=[605,7214,3158,16876,2781,72944]; peaks=[rp[1],jp[1],float('nan'),5.134822,float('nan'),4.331822]; els=[12110,45009,26431,146747,26431,26611]
ax=axes[2]; ax.bar(labels,walls,color="C1",alpha=.75); ax.set_ylabel("wall (s)"); ax.set_title("Solver walltime vs elements"); ax.tick_params(axis='x',labelsize=8)
for i,(w,p) in enumerate(zip(walls,peaks)):
    ax.text(i,w+1200,(f"{w/3600:.1f}h" if w>=3600 else f"{w}s"),ha="center",fontsize=8)
    if p==p: ax.text(i,300,f"peak {p:.2f}",ha="center",fontsize=7)
ax2=ax.twinx(); ax2.plot(labels,els,color="k",marker="s",ms=5); ax2.set_ylabel("elements")
fig.tight_layout(); fig.savefig(OUT/"fig_reference_comparison.png",dpi=220); fig.savefig(OUT/"fig_reference_comparison.pdf")
plt.close(fig)

# crack-path schematic — CORRECTED geometry (REF-CORR-03): 65x120 mm deck domain, notch tip (10,70), hole centre (36.5,51) r=10
fig,ax=plt.subplots(figsize=(6.5,10))
ax.set_xlim(-3,68); ax.set_ylim(-3,123); ax.set_aspect("equal"); ax.set_xlabel("x (mm) — Case 3 deck geometry (65 x 120)"); ax.set_ylabel("y (mm)")
ax.add_patch(plt.Rectangle((0,0),65,120,fill=False,ec="k",lw=1.5))
ax.plot([0,10],[70,70],"k-",lw=3); ax.text(1,73,"notch tip (10,70)",fontsize=9)
ax.add_patch(plt.Circle((36.5,51),10,fill=False,ec="k",lw=1.5)); ax.text(24,63,"central hole (36.5,51) r=10",fontsize=9)
ax.plot([10,26.5],[70,65],"C2-",lw=2.5,label="notch→hole ligament region (Ref-C traversed toward hole)")
ax.plot([46.5,65],[51,51],"C3--",lw=2.5,label="hole→right edge (NOT severed by any fixed run)")
ax.set_title("Case 3 ligaments (deck geometry) — no fixed severance path to plot"); ax.legend(fontsize=8,loc="upper right"); ax.grid(alpha=.3)
fig.tight_layout(); fig.savefig(OUT/"fig_crack_path_ligaments.png",dpi=220); fig.savefig(OUT/"fig_crack_path_ligaments.pdf")
plt.close(fig)
print("OK", HEAD)
print(json.dumps({"ref_peak":rp,"ref_term":rt,"j2_peak":jp,"j2_term":jt,"b_decks":b_info},indent=1))
