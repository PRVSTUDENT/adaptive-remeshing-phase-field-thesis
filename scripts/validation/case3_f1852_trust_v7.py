# -*- coding: utf-8 -*-
"""CASE3_F1852_V5_BOUNDED_TRUST_REGION_DIRECTION_V7 (HND-F1852-DIRV6-20261213-001).

Exact V5 predictor: V3 state, updated floors (lb:=d_v3,H:=hq_v3/ht_v3),
consistent lam0f reconstructed at u_v3, then prescribed u2:=0.0505.
ONE trust_region_step call (delta_tr=0.02, deadline+progress ceilings,
max_solves=1 accounting), validate_trust_region_direction, FD slope check,
<=6 diagnostic trials. NO commit. asm<=40 budget guard.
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
sl=std.sl
START=time.monotonic(); WALL_MAX=1200.0; ASM_MAX=40
V3_REL="results/validation/case3_f1852_forward_v3_state.npz"; V3_SHA="6382400F77291A5686AA529156A139E173EEE6BF694517B764F04DC2D9B99681"
MESH_REL="results/validation/case3_t2_f1852_receiver_mesh.json"; MESH_SHA="D68A4472C87DA20E5CEFEC76AECA028E0307A03E87FC0298E06B58AD6915EA0A"
FWD2_REL="results/validation/case3_f1852_forward_start_v2_state.npz"; FWD2_SHA="3B9A1A9A0C353C19B17714B9F6383FD68C0B1A962D6AB399D33CD44CDF0602C1"
FORBIDDEN=["84C10C8794B90FD082A618841C9F26925AF15FBAE509099107A417588BDE67AC","D595E63080C1999C7516F0B129D7D337DBD3DB6CFB4A126159C977B22D8AE972"]
DONOR_DECK="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
U2_TARGET=0.0505; DELTA_TR=0.02
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
counters={"asm":0,"tr_calls":0,"trials":0,"fd":0}
class BudgetExhausted(RuntimeError): pass
class Blocked(RuntimeError): pass
def budget(tag):
    if time.monotonic()-START>WALL_MAX: raise BudgetExhausted("WALL "+tag)
    if counters["asm"]>=ASM_MAX: raise BudgetExhausted("ASM "+tag)
assert sha_file(os.path.join(REPO,V3_REL))==V3_SHA and sha_file(os.path.join(REPO,V3_REL)) not in FORBIDDEN
assert sha_file(os.path.join(REPO,MESH_REL))==MESH_SHA
assert sha_file(os.path.join(REPO,FWD2_REL))==FWD2_SHA
zv=np.load(os.path.join(REPO,V3_REL))
u_v3,d_v3,lam_v3stored=zv["u"].copy(),zv["d"].copy(),zv["lam"].copy()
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
ev={"record":"F1852_TRUST_REGION_V7","executor_model":"muse-ember-1.1"}
status="INIT"; trials=[]
try:
    # consistent lam at u_v3 (exact V5 predictor construction)
    F0,J0,Ru0,Rd0,phi0=asm(u_v3,d_v3,np.zeros(len(nids2)))
    lam_p0=kkt_lam(d_v3[pidx2],Rd0.copy()); lam0f=np.zeros(len(nids2)); lam0f[pidx2]=lam_p0
    u_pred=u_v3.copy()
    for sname in ("N_UPPER_HOLE","N_RP"):
        for n in nsets_r.get(sname,[]):
            if int(n) in ix2: u_pred[ix2[int(n)],1]=U2_TARGET
    for n in nsets_r.get("N_LOWER_HOLE",[]):
        if int(n) in ix2: u_pred[ix2[int(n)]]=0.0
    F,J,Ru,Rdlam,phi=asm(u_pred,d_v3,lam0f)
    pred=dict(cls(F,Ru,Rdlam,phi),rf2=rf2c(Ru),merit=0.5*float(np.dot(F,F)))
    ev["predictor"]=pred; print("predictor:",pred)
    d_p=d_v3[pidx2].copy(); z_vec=d_p+lam_p0
    # dd bounds for TR: damage increments bounded by trust radius and box
    dd_lo=np.maximum(lower_p-d_p,-DELTA_TR); dd_hi=np.minimum(upper_p-d_p,DELTA_TR)
    dd_lo[fixed_p]=lower_p[fixed_p]-d_p[fixed_p]; dd_hi[fixed_p]=lower_p[fixed_p]-d_p[fixed_p]
    deadline=START+WALL_MAX-60
    counters["tr_calls"]+=1
    p_diag=None
    try:
        p,diag=pdn.trust_region_step(J,F,d_p,dd_lo,dd_hi,lower_p,upper_p,fixed_p,DELTA_TR,max_solves=1,deadline=deadline)
        p_diag=diag
    except Exception as exc:
        ev["tr_error"]="%s: %s"%(type(exc).__name__,str(exc)[:500]); status="FAIL_TRUST_REGION_ERROR"
        raise Blocked("TR_ERROR")
    ev["tr_diag_keys"]=list(p_diag.keys()) if isinstance(p_diag,dict) else str(type(p_diag))
    try:
        ev["tr_diag"]={k:(float(v) if isinstance(v,(int,float,np.floating)) else str(v)[:200]) for k,v in p_diag.items()} if isinstance(p_diag,dict) else None
    except Exception:
        ev["tr_diag"]=None
    if not np.all(np.isfinite(p)): raise Blocked("NONFINITE_P")
    val=pdn.validate_trust_region_direction(p,F,J,z_vec,lower_p,upper_p,fixed_p,d_p)
    ev["validation"]=val
    print("validation:",val)
    if val["directional_merit_slope"]>=0: raise Blocked("TRUE_SLOPE_NONNEGATIVE")
    du=p[:nf]; dd=p[nf:nf+npd]; dlam=p[nf+npd:]
    # FD slope check (1 asm)
    amax=float(val["feasible_amax"]) if val["feasible_amax"]!="inf" else 1.0
    eps=min(1e-4,0.5*amax) if amax>0 else 0.0
    if eps>0:
        counters["fd"]+=1
        u_fd=u_pred.copy(); u_fd.ravel()[free]=u_fd.ravel()[free]+eps*du
        d_fd=d_v3.copy(); d_fd[pidx2]=d_v3[pidx2]+eps*dd
        lam_fd=np.zeros(len(nids2)); lam_fd[pidx2]=lam_p0+eps*dlam
        Ffd,Jfd,Rufd,Rdlfd,phifd=asm(u_fd,d_fd,lam_fd)
        ev["slope_fd"]=float(np.dot(F,(Ffd-F)/eps)); ev["fd_eps"]=eps
        print("slope_true/fd:",val["directional_merit_slope"],ev["slope_fd"])
    else:
        ev["slope_fd"]=None
    # diagnostic trials (no commit)
    alpha=min(1.0,amax); merit0=pred["merit"]; status="FEASIBLE_DIRECTION_ONLY_DESCENT_UNQUALIFIED"
    for t in range(6):
        budget("trial_pre"); counters["trials"]+=1
        u_try=u_pred.copy(); u_try.ravel()[free]=u_try.ravel()[free]+alpha*du
        d_try=d_v3.copy(); d_try[pidx2]=d_v3[pidx2]+alpha*dd
        lam_try=np.zeros(len(nids2)); lam_try[pidx2]=lam_p0+alpha*dlam
        Ftr,Jtr,Rutr,Rdltr,phitr=asm(u_try,d_try,lam_try)
        evtr=dict(cls(Ftr,Rutr,Rdltr,phitr),rf2=rf2c(Rutr),merit=0.5*float(np.dot(Ftr,Ftr)))
        trials.append({"trial":t+1,"alpha":alpha,**evtr})
        if evtr["merit"]<merit0:
            status="TRUST_REGION_DIRECTION_QUALIFIED"; break
        alpha*=0.5
    ev["diagnostic_trials"]=trials
except BudgetExhausted as exc:
    status="FAIL_RESOURCE_LIMIT: %s"%exc
except Blocked as exc:
    if status=="INIT": status="BLOCKED: %s"%exc
ev["status"]=status; ev["counters"]=counters; ev["elapsed_s"]=float(time.monotonic()-START)
ev["state_label"]="DIAGNOSTIC_ONLY_NO_COMMIT"
out_json=os.path.join(REPO,"results/validation/case3_f1852_trust_v7.json")
with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
print(json.dumps({"status":status,"predictor":ev.get("predictor"),"validation":ev.get("validation"),"slope_fd":ev.get("slope_fd"),"counters":counters,"trials":trials[:2]},indent=1)[:4500])
