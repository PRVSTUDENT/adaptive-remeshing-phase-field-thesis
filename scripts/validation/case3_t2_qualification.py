# -*- coding: utf-8 -*-
"""T2 donor qualification audit (HND-C1Q-V5-RESULTS Decision A).
Static assemblies only (<=8): (1) original floors stored lam, (2) original
floors corrected lam (=raw check), (3) recommitted floors (lb:=d_T2,
H:=hq1/ht1 updated) stored lam. Plus history monotonicity, force, energy
via V8 energy(), F1852 damage-envelope driver stats. 0 solves.
"""
from __future__ import division, print_function
import hashlib, json, os, sys
os.environ.setdefault("OPENBLAS_NUM_THREADS","1"); os.environ.setdefault("OMP_NUM_THREADS","1"); os.environ.setdefault("MKL_NUM_THREADS","1")
import numpy as np
REPO=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
if REPO not in sys.path: sys.path.insert(0,REPO)
PKG=os.path.join(REPO,"models","pandey_kumar_mode1","312_method_c_case3_n2_n3_hpc","src")
if PKG not in sys.path: sys.path.insert(0,PKG)
import state_transfer_and_deck as std
from scripts.validation import probe_case3_stage_n2_physics as pr
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import reduced_space_pdas_newton as pdn
sl=std.sl
T2_REL="results/validation/case3_t2_v2_terminal_state.npz"; T2_SHA="698BAD2049B7F548BB44EECD30D4A9DF238C99256DE103DC4A586E1BC9D1F7BA"
RECV_REL="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
assert sha_file(os.path.join(REPO,T2_REL))==T2_SHA
zt=np.load(os.path.join(REPO,T2_REL))
u_T2,d_T2,lam_T2=zt["u"].copy(),zt["d"].copy(),zt["lam"].copy()
lb0,hq0,ht0=zt["lb"].copy(),zt["hq"].copy(),zt["ht"].copy()
hq1,ht1=zt["hq1"].copy(),zt["ht1"].copy()
mr=sl.parse_case3_mesh_and_sets_from_inp(os.path.join(REPO,RECV_REL))
mod_r=pr.build_sparse_model(mr["nodes"],mr["quads"],mr["tris"],mr["nsets"],pr.PROPS_MAT)
nids_r,ix_r,pidx=mod_r["all_nids"],mod_r["nid_to_idx"],mod_r["phase_idx"]
fixedset=set()
for s in ("N_LOWER_HOLE","N_UPPER_HOLE","N_RP"):
    for n in mr["nsets"].get(s,[]):
        if int(n) in ix_r: fixedset.update((2*ix_r[int(n)],2*ix_r[int(n)]+1))
free=np.array([k for k in range(2*len(nids_r)) if k not in fixedset],dtype=np.int64)
nf=len(free); npd=len(pidx)
uh_idx=[ix_r[int(n)] for n in mr["nsets"].get("N_UPPER_HOLE",[]) if int(n) in ix_r]
uh_nodes=[int(nids_r[i]) for i in uh_idx]
def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
asm=0
def assemble(lb,hqf,htf,ll):
    global asm; asm+=1
    assert asm<=8
    return gf._assemble_monolithic(mod_r,u_T2,d_T2,ll,lb,hqf,htf,free,pidx,include_kdu=True)
def metrics(Ru,Rdlam,phi):
    return {"mech":float(np.max(np.abs(Ru[free]))) if nf else 0.0,
            "phase":float(np.max(np.abs(Rdlam))) if npd else 0.0,
            "proj":float(np.max(np.abs(phi))) if phi.size else 0.0,"rf2":rf2c(Ru)}
# (1) original floors, stored lam (u_T2 at 0.05)
F1,J1,Ru1,Rdl1,phi1=assemble(lb0,hq0,ht0,lam_T2); m1=metrics(Ru1,Rdl1,phi1)
# (2) original floors, zero lam -> raw; corrected lam check via Rd_raw
F2,J2,Ru2,Rdl2,phi2=assemble(lb0,hq0,ht0,np.zeros(len(nids_r))); m2=metrics(Ru2,Rdl2,phi2)
Rd_raw=Rdl2.copy()
lower_p=lb0[pidx].copy(); upper_p=np.ones(npd); fixed_p=np.abs(upper_p-lower_p)<=1e-14
d_p=d_T2[pidx].copy()
lam_c=np.zeros(npd)
at_lo=(~fixed_p)&(np.abs(d_p-lower_p)<=1e-14); at_ub=(~fixed_p)&(np.abs(d_p-upper_p)<=1e-14)
lam_c[at_lo]=-np.maximum(Rd_raw[at_lo],0.0); lam_c[at_ub]=-np.minimum(Rd_raw[at_ub],0.0); lam_c[fixed_p]=-Rd_raw[fixed_p]
# stored-lam vs corrected diff (no extra assembly needed: stationarity with corrected = Rd_raw+lam_c)
phase_corr=float(np.max(np.abs(Rd_raw+lam_c))) if npd else 0.0
# (3) recommitted floors: lb:=d_T2, H:=hq1/ht1 (updated trial), stored lam
F3,J3,Ru3,Rdl3,phi3=assemble(d_T2.copy(),hq1,ht1,lam_T2); m3=metrics(Ru3,Rdl3,phi3)
# energy at T2 (V8 energy fn inline reuse via gf? use V8 module energy if importable without run)
try:
    from scripts.validation.case3_t3_v8_half_increment import energy as v8_energy
    en=v8_energy(mod_r,u_T2,d_T2)
except Exception as exc:
    en={"error":str(exc)}
# history monotonicity: hq1>=hq0? ht1>=ht0?
hist={"hq1_ge_hq0_min_diff":float(np.min(hq1-hq0)),"ht1_ge_ht0_min_diff":float(np.min(ht1-ht0)),
      "hq1_max":float(np.max(hq1)),"ht1_max":float(np.max(ht1)),
      "d_T2_min":float(np.min(d_T2)),"d_T2_max":float(np.max(d_T2)),
      "n_d_above_1":int(np.sum(d_T2>1)),"n_d_below_lb0_beyond_1e-7":int(np.sum((lb0[pidx]-d_p)>1e-7)),
      "min_d_minus_lb0":float(np.min(d_p-lower_p))}
# prescribed disp check
rp_idx=[ix_r[int(n)] for n in mr["nsets"].get("N_UPPER_HOLE",[]) if int(n) in ix_r]
rp_u2=[float(u_T2[i,1]) for i in rp_idx]
driver={"max_d_T2":float(np.max(d_T2)),"damage_envelope_trigger_ge_0p5":bool(float(np.max(d_T2))>=0.5),
        "n_nodes_d_ge_0p5":int(np.sum(d_T2>=0.5))}
ev={"record":"T2_QUALIFICATION_AUDIT","executor_model":"muse-ember-1.1","assemblies":asm,
    "checkpoint_sha256":sha_file(os.path.join(REPO,T2_REL)),
    "original_floors_stored_lam":m1,"original_floors_zero_lam_raw":m2,"corrected_kkt_phase_inf":phase_corr,
    "recommitted_floors_stored_lam":m3,"energy_T2":en,"history":hist,"driver":driver,
    "rp_u2_values_mm":rp_u2[:5],"uh_nodes":uh_nodes[:10],
    "gates":{"mech_le_1e-10_orig":bool(m1["mech"]<=1e-10),"phase_le_1e-6_orig_stored":bool(m1["phase"]<=1e-6),
             "phase_le_1e-6_orig_corrected":bool(phase_corr<=1e-6),"proj_le_1e-7_orig":bool(m1["proj"]<=1e-7),
             "phase_le_1e-6_recommitted":bool(m3["phase"]<=1e-6)}}
out_json=os.path.join(REPO,"results/validation/case3_t2_qualification.json")
with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
print(json.dumps({"original_stored":m1,"original_raw_phase":m2["phase"],"corrected_phase":phase_corr,"recommitted":m3,"energy":en,"history":hist,"driver":driver,"gates":ev["gates"],"rp_u2":rp_u2[:3]},indent=1)[:4500])
