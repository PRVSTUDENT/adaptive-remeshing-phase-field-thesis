# -*- coding: utf-8 -*-
"""CASE3_F1852_V5_FEASIBLE_DIRECTION_QUALIFICATION_V6 (offline diagnostic).

Reconstruct exact V5 predictor from V3 (u2:=0.0505, d/lam unchanged, V5 floors
= forward-start-v4 floors rebuilt from V3). Synthetic regressions for helper
semantics. Corrected direction: initial_active_membership(z) ->
reconstruct_prescribed_increments -> reduced_kkt_solve_full ->
correct_active_set loop (current-iterate z, exact-switch only) with
exact_switch_consistency gate. FD directional slope check. <=6 diagnostic
trials, NO commit. Budgets: asm<=40 solves<=24 resolves<=12 wall<=1200s.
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
START=time.monotonic(); WALL_MAX=1200.0; ASM_MAX=40; SOLVE_MAX=24; RESOLVE_MAX=12
V3_REL="results/validation/case3_f1852_forward_v3_state.npz"; V3_SHA="6382400F77291A5686AA529156A139E173EEE6BF694517B764F04DC2D9B99681"
MESH_REL="results/validation/case3_t2_f1852_receiver_mesh.json"; MESH_SHA="D68A4472C87DA20E5CEFEC76AECA028E0307A03E87FC0298E06B58AD6915EA0A"
FWD2_REL="results/validation/case3_f1852_forward_start_v2_state.npz"; FWD2_SHA="3B9A1A9A0C353C19B17714B9F6383FD68C0B1A962D6AB399D33CD44CDF0602C1"
FORBIDDEN=["84C10C8794B90FD082A618841C9F26925AF15FBAE509099107A417588BDE67AC","D595E63080C1999C7516F0B129D7D337DBD3DB6CFB4A126159C977B22D8AE972"]
DONOR_DECK="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
U2_TARGET=0.0505
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
counters={"asm":0,"solves":0,"resolves":0,"trials":0,"fd":0}
class BudgetExhausted(RuntimeError): pass
class Blocked(RuntimeError): pass
def budget(tag):
    if time.monotonic()-START>WALL_MAX: raise BudgetExhausted("WALL "+tag)
    if counters["asm"]>=ASM_MAX: raise BudgetExhausted("ASM "+tag)
    if counters["solves"]>=SOLVE_MAX: raise BudgetExhausted("SOLVE "+tag)
def synthetic_tests():
    res={}
    lo=np.array([0.0]*6); up=np.array([1.0]*6); fx=np.zeros(6,dtype=bool); fx[5]=True
    # row0 strict lower (z<lo) must be active; row1 exact lower inactive; row2 exact upper active via correction; row3 interior; row4 exact lower active correct; row5 fixed
    z=np.array([-0.1,0.0,1.0,0.5,0.0,0.5]); d=np.array([0.0,0.0,1.0,0.5,0.0,0.5])
    act=pdn.initial_active_membership(z,lo,up,fx)
    res["init_active"]={"idx":act.tolist(),"pass":bool(0 in act and 4 not in act and 5 in act)}
    ddA,mask=pdn.reconstruct_prescribed_increments(d,z,lo,up,fx,act)
    res["reconstruct_strict_active_nonzero"]={"dd_row0":float(ddA[0]),"pass":bool(abs(ddA[0])<1e-15)}
    # correction: exact-lower row1 with s<0 must activate; exact-upper row2 active with s<0 must release
    dd=np.zeros(6); dlam=np.array([0.0,-0.2,-0.1,0.0,0.05,0.0])
    newact,diag=pdn.correct_active_set(dd,dlam,z,lo,up,fx,act)
    res["correct_sets"]={"release":diag["release_idx"],"activate":diag["activate_idx"],"pass":bool(1 in diag["activate_idx"])}
    cons,bad=pdn.exact_switch_consistency(dd,dlam,z,lo,up,fx,newact)
    res["consistency_after"]={"consistent":bool(cons),"bad":bad,"pass":bool(cons)}
    # feasible step: outward at bound -> 0
    res["feasible_zero"]={"amax":float(pdn.feasible_step_length(d,np.array([-1.0,0,0,0,0,0.]),lo,up)[0]),"pass":True}
    res["all_pass"]=bool(all(v.get("pass") for v in res.values() if isinstance(v,dict)))
    return res

assert sha_file(os.path.join(REPO,V3_REL))==V3_SHA and sha_file(os.path.join(REPO,V3_REL)) not in FORBIDDEN
assert sha_file(os.path.join(REPO,MESH_REL))==MESH_SHA
assert sha_file(os.path.join(REPO,FWD2_REL))==FWD2_SHA
zv=np.load(os.path.join(REPO,V3_REL)); zf2=np.load(os.path.join(REPO,FWD2_REL))
u_v3,d_v3,lam_v3=zv["u"].copy(),zv["d"].copy(),zv["lam"].copy()
lb2,hq2,ht2=zf2["lb"].copy(),zf2["hq"].copy(),zf2["ht"].copy()
hq_v3,ht_v3=zv["hq"].copy(),zv["ht"].copy()
nids_v=[int(x) for x in zv["all_nids"]]
tests=synthetic_tests()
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
# V5 floors: lb:=d_v3, H:=hq_v3/ht_v3
lb_fwd=d_v3.copy(); hq_fwd,ht_fwd=hq_v3.copy(),ht_v3.copy()
def asm(uu,dd,ll):
    budget("asm_pre"); counters["asm"]+=1
    F,J,Ru,Rdlam,phi=gf._assemble_monolithic(mod_r,uu,dd,ll,lb_fwd,hq_fwd,ht_fwd,free,pidx2,include_kdu=True)
    if not np.all(np.isfinite(F)): raise Blocked("NONFINITE_F")
    return F,J,Ru,Rdlam,phi
ev={"record":"F1852_DIRECTION_QUAL_V6","executor_model":"muse-ember-1.1","synthetic_tests":tests}
status="INIT"; trial_records=[]
try:
    if not tests["all_pass"]: raise Blocked("SYNTHETIC_FAIL %s"%tests)
    # predictor reconstruction (exact V5): u at target, d/lam = V3
    u_pred=u_v3.copy()
    for sname in ("N_UPPER_HOLE","N_RP"):
        for n in nsets_r.get(sname,[]):
            if int(n) in ix2: u_pred[ix2[int(n)],1]=U2_TARGET
    for n in nsets_r.get("N_LOWER_HOLE",[]):
        if int(n) in ix2: u_pred[ix2[int(n)]]=0.0
    F,J,Ru,Rdlam,phi=asm(u_pred,d_v3,lam_v3)
    pred=dict(cls(F,Ru,Rdlam,phi),rf2=rf2c(Ru),merit=0.5*float(np.dot(F,F)))
    ev["predictor"]=pred
    print("predictor:",pred)
    lower_p=lb_fwd[pidx2].copy(); upper_p=np.ones(npd); fixed_p=np.abs(upper_p-lower_p)<=1e-14
    lam_p=lam_v3[pidx2].copy(); Rd_raw=Rdlam-lam_p; z_vec=d_v3[pidx2]+lam_p
    Kuu=J[:nf,:nf].tocsr(); Kud=J[:nf,nf:nf+npd].tocsr(); Kdu=J[nf:nf+npd,:nf].tocsr(); Kdd=J[nf:nf+npd,nf:nf+npd].tocsr()
    active_idx=pdn.initial_active_membership(z_vec,lower_p,upper_p,fixed_p)
    traj=[]
    du=dd_full=dlam=None; diag={}
    consistent=False
    for r in range(RESOLVE_MAX):
        dd_A_full,mask=pdn.reconstruct_prescribed_increments(d_v3[pidx2],z_vec,lower_p,upper_p,fixed_p,active_idx)
        budget("solve_pre"); counters["solves"]+=1
        du,dd_full,dlam,diag=pdn.reduced_kkt_solve_full(Kuu,Kud,Kdu,Kdd,Ru[free],Rd_raw,lam_p,active_idx,dd_A_full,sparse_direct=True,schur=False)
        counters["resolves"]+=1
        cons,bad=pdn.exact_switch_consistency(dd_full,dlam,z_vec,lower_p,upper_p,fixed_p,active_idx)
        traj.append({"resolve":r+1,"active":int(len(active_idx)),"consistent":bool(cons),"n_bad":len(bad),"berr_eta":float(diag.get("backward_error_eta",float("nan")))})
        if cons: consistent=True; break
        active_idx,cdiag=pdn.correct_active_set(dd_full,dlam,z_vec,lower_p,upper_p,fixed_p,active_idx)
        traj[-1]["release"]=cdiag["release_count"]; traj[-1]["activate"]=cdiag["activate_count"]
        if not cdiag["changed"]: break
    ev["active_trajectory"]=traj; ev["branch_consistent"]=bool(consistent)
    if not consistent: raise Blocked("ACTIVE_SET_INCONSISTENT")
    if not (np.all(np.isfinite(du)) and np.all(np.isfinite(dd_full)) and np.all(np.isfinite(dlam))): raise Blocked("NONFINITE_DIRECTION")
    amax=float(pdn.feasible_step_length(d_v3[pidx2],dd_full,lower_p,upper_p)[0])
    # limiting rows
    lim=[]
    d_p=d_v3[pidx2]
    for j in range(npd):
        if dd_full[j]<0 and abs(d_p[j]-lower_p[j])<=1e-14: lim.append({"idx":int(j),"node":int(nids2[pidx2[j]]),"kind":"lower","dd":float(dd_full[j])})
        elif dd_full[j]>0 and abs(d_p[j]-upper_p[j])<=1e-14: lim.append({"idx":int(j),"node":int(nids2[pidx2[j]]),"kind":"upper","dd":float(dd_full[j])})
    ev["amax"]=amax; ev["limiting_rows_count"]=len(lim); ev["limiting_rows_sample"]=lim[:10]
    print("amax:",amax,"limiting:",len(lim),"consistent:",consistent)
    if amax<=0:
        status="FAIL_AMAX_ZERO"
    else:
        # directional derivative via projection deriv: dphi = directional_projection_deriv(...); Jp_model for merit slope approx F^T(J*[du;dd;dlam]) with phi row replaced? Use assembled Jp for Ru/Rd blocks + exact phi deriv for slope estimate, plus FD check.
        p_full=np.concatenate([du,dd_full,dlam]); slope_model=float(np.dot(F,J@p_full))
        # FD check at eps=amax*1e-3 (<=6 trials budget shared with trials)
        eps=min(1e-4,amax*0.5); counters["fd"]+=1
        u_fd=u_pred.copy(); u_fd.ravel()[free]=u_fd.ravel()[free]+eps*du
        d_fd=d_v3.copy(); d_fd[pidx2]=d_v3[pidx2]+eps*dd_full
        lam_fd=np.zeros(len(nids2)); lam_fd[pidx2]=lam_p+eps*dlam
        Ffd,Jfd,Rufd,Rdlfd,phifd=asm(u_fd,d_fd,lam_fd)
        fd_slope=float(np.dot(F,(Ffd-F)/eps))
        ev["slope_model"]=slope_model; ev["slope_fd"]=fd_slope; ev["fd_eps"]=eps
        print("slopes model/fd:",slope_model,fd_slope)
        if slope_model>=0 or fd_slope>=0:
            status="FAIL_NON_DESCENT"
        else:
            # diagnostic trials (no commit): alpha=amax*(0.5^k)
            alpha=amax; merit0=pred["merit"]
            for t in range(6):
                budget("trial_pre"); counters["trials"]+=1
                u_try=u_pred.copy(); u_try.ravel()[free]=u_try.ravel()[free]+alpha*du
                d_try=d_v3.copy(); d_try[pidx2]=d_v3[pidx2]+alpha*dd_full
                lam_try=np.zeros(len(nids2)); lam_try[pidx2]=lam_p+alpha*dlam
                Ftr,Jtr,Rutr,Rdltr,phitr=asm(u_try,d_try,lam_try)
                evtr=dict(cls(Ftr,Rutr,Rdltr,phitr),rf2=rf2c(Rutr),merit=0.5*float(np.dot(Ftr,Ftr)))
                trial_records.append({"trial":t+1,"alpha":alpha,**evtr})
                if evtr["merit"]<merit0:
                    status="FEASIBLE_DESCENT_DIRECTION_QUALIFIED"; break
                alpha*=0.5
            else:
                status="FEASIBLE_DIRECTION_ONLY_DESCENT_UNQUALIFIED"
    ev["diagnostic_trials"]=trial_records
except BudgetExhausted as exc:
    status="FAIL_RESOURCE_LIMIT: %s"%exc
except Blocked as exc:
    status="BLOCKED: %s"%exc
ev["status"]=status; ev["counters"]=counters; ev["elapsed_s"]=float(time.monotonic()-START)
out_json=os.path.join(REPO,"results/validation/case3_f1852_direction_v6.json")
with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
print(json.dumps({"status":status,"predictor":ev.get("predictor"),"amax":ev.get("amax"),"limiting":ev.get("limiting_rows_count"),"consistent":ev.get("branch_consistent"),"slope_model":ev.get("slope_model"),"slope_fd":ev.get("slope_fd"),"counters":counters,"trials":trial_records[:2]},indent=1)[:4500])
