# -*- coding: utf-8 -*-
"""CASE3_F1852_V8_BOUNDED_FULL_FORWARD_TR_SOLVE (HND-F1852-TRV7-20261213-001).

Iterated trust-region directions from exact V5 predictor to 0.0505.
Per iteration: assemble (F,J) at current accepted state -> trust_region_step
(delta_tr=0.02 fixed) -> validate_trust_region_direction -> Armijo
backtracking on actual merit (c1=1e-4, factor 0.5, <=12 trials).
Commit only when gates pass (mech<=1e-10 phase<=1e-6 proj<=1e-7 feas<=1e-7);
else terminal labeled NONCONVERGED. Budgets: outer<=50 asm<=400 TR<=50
wall<=3600s prospective (deadline passed to TR helper).
"""
from __future__ import division, print_function
import hashlib, json, os, sys, time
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
from scripts.validation.case3_t3_v8_half_increment import energy as v8_energy
sl=std.sl
START=time.monotonic(); WALL_MAX=3600.0; ASM_MAX=400; OUTER_MAX=50; TR_MAX=50; LS_MAX=12
C_ARM=1e-4; DELTA_TR=0.02
V3_REL="results/validation/case3_f1852_forward_v3_state.npz"; V3_SHA="6382400F77291A5686AA529156A139E173EEE6BF694517B764F04DC2D9B99681"
MESH_REL="results/validation/case3_t2_f1852_receiver_mesh.json"; MESH_SHA="D68A4472C87DA20E5CEFEC76AECA028E0307A03E87FC0298E06B58AD6915EA0A"
FORBIDDEN=["84C10C8794B90FD082A618841C9F26925AF15FBAE509099107A417588BDE67AC","D595E63080C1999C7516F0B129D7D337DBD3DB6CFB4A126159C977B22D8AE972"]
DONOR_DECK="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
U2_TARGET=0.0505
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
counters={"asm":0,"tr_calls":0,"trials":0}
class BudgetExhausted(RuntimeError): pass
class Blocked(RuntimeError): pass
def budget(tag):
    if time.monotonic()-START>WALL_MAX: raise BudgetExhausted("WALL "+tag)
    if counters["asm"]>=ASM_MAX: raise BudgetExhausted("ASM "+tag)
    if counters["tr_calls"]>=TR_MAX: raise BudgetExhausted("TR "+tag)
assert sha_file(os.path.join(REPO,V3_REL))==V3_SHA and sha_file(os.path.join(REPO,V3_REL)) not in FORBIDDEN
assert sha_file(os.path.join(REPO,MESH_REL))==MESH_SHA
zv=np.load(os.path.join(REPO,V3_REL))
u_v3,d_v3=zv["u"].copy(),zv["d"].copy()
hq_v3,ht_v3=zv["hq"].copy(),zv["ht"].copy()
nids_v=[int(x) for x in zv["all_nids"]]
mesh=json.load(open(os.path.join(REPO,MESH_REL)))
recv_nodes={int(k):tuple(v) for k,v in mesh["nodes"].items()}
recv_quads={int(k):list(v) for k,v in mesh["quads"].items()}; recv_tris={int(k):list(v) for k,v in mesh["tris"].items()}
mr_donor=sl.parse_case3_mesh_and_sets_from_inp(os.path.join(REPO,DONOR_DECK))
C2N={}
for nid,xy in recv_nodes.items(): C2N[(round(float(xy[0]),9),round(float(xy[1]),9))]=int(nid)
def recover_set(sname):
    members=set(int(n) for n in mr_donor["nsets"].get(sname,[]) if int(n) in recv_nodes)
    changed=True
    while changed:
        changed=False; mem=sorted(members)
        for c in [n for n in recv_nodes if n not in members]:
            cx,cy=float(recv_nodes[c][0]),float(recv_nodes[c][1]); found=False
            for a in mem:
                ax,ay=float(recv_nodes[a][0]),float(recv_nodes[a][1])
                b=C2N.get((round(2*cx-ax,9),round(2*cy-ay,9)))
                if b is not None and b in members and b!=a: found=True; break
            if found: members.add(c); changed=True
    return sorted(members)
nsets_r={}
for s in ("N_LOWER_HOLE","N_UPPER_HOLE"): nsets_r[s]=recover_set(s)
nsets_r["N_RP"]=[int(n) for n in mr_donor["nsets"].get("N_RP",[]) if int(n) in recv_nodes]
for s,labs in mr_donor["nsets"].items():
    if s not in nsets_r: nsets_r[s]=[int(n) for n in labs if int(n) in recv_nodes]
mod_r=pr.build_sparse_model(recv_nodes,recv_quads,recv_tris,nsets_r,pr.PROPS_MAT)
nids2,ix2,pidx2=mod_r["all_nids"],mod_r["nid_to_idx"],mod_r["phase_idx"]
assert [int(x) for x in nids2]==nids_v
fixedset=set()
for s in ("N_LOWER_HOLE","N_UPPER_HOLE","N_RP"):
    for n in nsets_r.get(s,[]):
        if int(n) in ix2: fixedset.update((2*ix2[int(n)],2*ix2[int(n)]+1))
free=np.array([k for k in range(2*len(nids2)) if k not in fixedset],dtype=np.int64)
nf=len(free); npd=len(pidx2)
uh_idx=[ix2[int(n)] for n in nsets_r.get("N_UPPER_HOLE",[]) if int(n) in ix2]
def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
def cls(F,Ru,Rdlam,phi): return pdn.classify_coupled_residual(F,Ru,Rdlam,phi,free)
lb_fwd=d_v3.copy(); hq_fwd,ht_fwd=hq_v3.copy(),ht_v3.copy()
def asm(uu,dd,ll):
    budget("asm_pre"); counters["asm"]+=1
    F,J,Ru,Rdlam,phi=gf._assemble_monolithic(mod_r,uu,dd,ll,lb_fwd,hq_fwd,ht_fwd,free,pidx2,include_kdu=True)
    if not np.all(np.isfinite(F)): raise Blocked("NONFINITE_F")
    return F,J,Ru,Rdlam,phi
lower_p=lb_fwd[pidx2].copy(); upper_p=np.ones(npd); fixed_p=np.abs(upper_p-lower_p)<=1e-14
def kkt_lam(d_p,Rd_raw):
    lam=np.zeros(npd)
    at_lo=(~fixed_p)&(np.abs(d_p-lower_p)<=1e-14); at_ub=(~fixed_p)&(np.abs(d_p-upper_p)<=1e-14)
    lam[at_lo]=-np.maximum(Rd_raw[at_lo],0.0); lam[at_ub]=-np.minimum(Rd_raw[at_ub],0.0); lam[fixed_p]=-Rd_raw[fixed_p]
    return lam
def front_x(dd):
    coords=np.array([recv_nodes[int(n)] for n in nids2],dtype=float); xs=[]
    for conn in mod_r["q_conn"]:
        idx=np.asarray(conn)
        if float(np.max(dd[idx]))>=0.5: xs.append(float(np.mean(coords[idx,0])))
    for conn in mod_r["t_conn"]:
        idx=np.asarray(conn)
        if float(np.max(dd[idx]))>=0.5: xs.append(float(np.mean(coords[idx,0])))
    return max(xs) if xs else None
ev={"record":"F1852_TR_FORWARD_V8","executor_model":"muse-ember-1.1"}
history=[]; status="INIT"; last=None
try:
    F0,J0,Ru0,Rd0,phi0=asm(u_v3,d_v3,np.zeros(len(nids2)))
    lam_p0=kkt_lam(d_v3[pidx2],Rd0.copy()); lam0f=np.zeros(len(nids2)); lam0f[pidx2]=lam_p0
    u_cur=u_v3.copy()
    for sname in ("N_UPPER_HOLE","N_RP"):
        for n in nsets_r.get(sname,[]):
            if int(n) in ix2: u_cur[ix2[int(n)],1]=U2_TARGET
    for n in nsets_r.get("N_LOWER_HOLE",[]):
        if int(n) in ix2: u_cur[ix2[int(n)]]=0.0
    d_cur=d_v3.copy(); lam_cur=lam0f.copy()
    F,J,Ru,Rdlam,phi=asm(u_cur,d_cur,lam_cur)
    cur=dict(cls(F,Ru,Rdlam,phi),rf2=rf2c(Ru),merit=0.5*float(np.dot(F,F)))
    history.append({"iter":0,"event":"predictor",**{k:cur[k] for k in ("mechanical_inf","phase_stationarity_inf","projection_inf","rf2","merit")}})
    last=(u_cur.copy(),d_cur.copy(),lam_cur.copy(),dict(cur))
    status="OUTER_LIMIT"
    for it in range(1,OUTER_MAX+1):
        if cur["mechanical_inf"]<=1e-10 and cur["phase_stationarity_inf"]<=1e-6 and cur["projection_inf"]<=1e-7:
            status="PASS"; break
        budget("outer%d"%it)
        d_p=d_cur[pidx2].copy(); lam_p=lam_cur[pidx2].copy(); z_vec=d_p+lam_p
        dd_lo=np.maximum(lower_p-d_p,-DELTA_TR); dd_hi=np.minimum(upper_p-d_p,DELTA_TR)
        dd_lo[fixed_p]=lower_p[fixed_p]-d_p[fixed_p]; dd_hi[fixed_p]=lower_p[fixed_p]-d_p[fixed_p]
        counters["tr_calls"]+=1
        try:
            p,diag=pdn.trust_region_step(J,F,d_p,dd_lo,dd_hi,lower_p,upper_p,fixed_p,DELTA_TR,max_solves=1,deadline=START+WALL_MAX-30)
        except Exception as exc:
            history.append({"iter":it,"event":"tr_error","detail":"%s: %s"%(type(exc).__name__,str(exc)[:300])}); status="FAIL_TRUST_REGION_ERROR"; break
        if not np.all(np.isfinite(p)):
            history.append({"iter":it,"event":"nonfinite_p"}); status="FAIL_NONFINITE_DIRECTION"; break
        try:
            val=pdn.validate_trust_region_direction(p,F,J,z_vec,lower_p,upper_p,fixed_p,d_p)
        except Exception as exc:
            history.append({"iter":it,"event":"validation_fail","detail":str(exc)[:300]}); status="FAIL_VALIDATION"; break
        if val["directional_merit_slope"]>=0:
            history.append({"iter":it,"event":"slope_nonneg","slope":val["directional_merit_slope"]}); status="FAIL_NON_DESCENT"; break
        du=p[:nf]; dd=p[nf:nf+npd]; dlam=p[nf+npd:]
        amax=float(val["feasible_amax"]) if val["feasible_amax"]!="inf" else 1.0
        alpha=min(1.0,amax); accepted=False
        for trial in range(LS_MAX):
            budget("ls_pre"); counters["trials"]+=1
            u_try=u_cur.copy(); u_try.ravel()[free]=u_try.ravel()[free]+alpha*du
            d_try=d_cur.copy(); d_try[pidx2]=d_cur[pidx2]+alpha*dd
            lam_try=np.zeros(len(nids2)); lam_try[pidx2]=lam_p+alpha*dlam
            if not (np.all(np.isfinite(u_try)) and np.all(np.isfinite(d_try))): alpha*=0.5; continue
            Ftr,Jtr,Rutr,Rdltr,phitr=asm(u_try,d_try,lam_try)
            evtr=dict(cls(Ftr,Rutr,Rdltr,phitr),rf2=rf2c(Rutr),merit=0.5*float(np.dot(Ftr,Ftr)))
            if evtr["merit"] <= cur["merit"] + C_ARM*alpha*val["directional_merit_slope"] and evtr["merit"] < cur["merit"]:
                history.append({"iter":it,"event":"accept","trial":trial+1,"alpha":alpha,"slope_true":val["directional_merit_slope"],"eta":val["model_backward_error_eta"],**{k:evtr[k] for k in ("mechanical_inf","phase_stationarity_inf","projection_inf","rf2","merit")},"min_d_minus_lb":float(np.min(d_try[pidx2]-lower_p)),"max_d_minus_1":float(np.max(d_try[pidx2]-upper_p))})
                u_cur,d_cur,lam_cur=u_try,d_try,lam_try; F,J,Ru,Rdlam,phi=Ftr,Jtr,Rutr,Rdltr,phitr; cur=evtr; accepted=True
                last=(u_cur.copy(),d_cur.copy(),lam_cur.copy(),dict(cur))
                ev["history"]=history; ev["counters"]=dict(counters)
                break
            else:
                history.append({"iter":it,"event":"reject_armijo","trial":trial+1,"alpha":alpha,"merit_try":evtr["merit"]})
                alpha*=0.5
                if alpha<=0: break
        if not accepted:
            status="FAIL_NO_ADMISSIBLE_DESCENT"; break
        if cur["mechanical_inf"]<=1e-10 and cur["phase_stationarity_inf"]<=1e-6 and cur["projection_inf"]<=1e-7:
            status="PASS"; break
    ev["status"]=status; ev["terminal"]={k:cur[k] for k in ("mechanical_inf","phase_stationarity_inf","projection_inf","rf2","merit")}
    ev["energy_terminal"]=v8_energy(mod_r,u_cur,d_cur)
except BudgetExhausted as exc:
    status="FAIL_RESOURCE_LIMIT: %s"%exc; ev["status"]=status
except Blocked as exc:
    status="BLOCKED: %s"%exc; ev["status"]=status
ev["front_start_mm"]=front_x(d_v3); ev["front_final_mm"]=front_x(last[1]) if last else None
ev["history"]=history; ev["counters"]=counters; ev["elapsed_s"]=float(time.monotonic()-START)
ev["state_label"]="ACCEPTED" if status=="PASS" else "NONCONVERGED_DIAGNOSTIC_ONLY"
if last is not None:
    out_npz=os.path.join(REPO,"results/validation/case3_f1852_trforward_v8_state.npz")
    tmp=out_npz+".tmp%d.npz"%os.getpid()
    hq_f,ht_f=gf._update_h_trial(mod_r,last[0],hq_fwd,ht_fwd)
    np.savez_compressed(tmp,u=last[0],d=last[1],lam=last[2],lb=lb_fwd,hq=hq_f,ht=ht_f,all_nids=np.asarray(nids2),q_eids=np.asarray(mod_r["q_eids"]),t_eids=np.asarray(mod_r["t_eids"]))
    os.replace(tmp,out_npz); ev["state_npz"]="results/validation/case3_f1852_trforward_v8_state.npz"; ev["state_sha256"]=sha_file(out_npz)
out_json=os.path.join(REPO,"results/validation/case3_f1852_trforward_v8.json")
with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
print(json.dumps({"status":status,"terminal":ev.get("terminal"),"front_start":ev["front_start_mm"],"front_final":ev["front_final_mm"],"counters":counters,"state_sha256":ev.get("state_sha256"),"label":ev["state_label"],"nhist":len(history)},indent=1)[:4500])
