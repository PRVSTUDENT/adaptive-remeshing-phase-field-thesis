# -*- coding: utf-8 -*-
"""C1Q Reduced-Space PDAS Feasible Coupled V5 (HND-C1Q-V4-RESULTS-20261213-001).

Blocks extracted from assembled J = [[Kuu,Kud,0],[Kdu,Kdd,I],[0,diag(jpd),diag(jpl)]].
Active set: complementarity-consistent (at-bound & sign-consistent stay active;
violators released) via initial_active_membership + correct_active_set loops.
Direction via reduced_kkt_solve_full(sparse_direct=True, schur=False).
Globalization: feasible alpha (no clip), slope F^T(Jp_reduced-applied) via
assembled F response on merit, Armijo c=1e-4 on actual reassembled merit.
Prospective budgets: asm<=100 solves<=60 trials<=24 fd<=6 accepted<=3.
Also emits V4 addendum data (outward-node count from V4 direction recomputed
cheaply? No - uses stored V4 history amax only; outward count computed here
for the reduced direction's first construction pre-fix diagnostic).
"""
from __future__ import division, print_function
import hashlib, json, os, sys, time
os.environ.setdefault("OPENBLAS_NUM_THREADS","1"); os.environ.setdefault("OMP_NUM_THREADS","1"); os.environ.setdefault("MKL_NUM_THREADS","1")
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
REPO=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
if REPO not in sys.path: sys.path.insert(0,REPO)
PKG=os.path.join(REPO,"models","pandey_kumar_mode1","312_method_c_case3_n2_n3_hpc","src")
if PKG not in sys.path: sys.path.insert(0,PKG)
import state_transfer_and_deck as std
from scripts.validation import probe_case3_stage_n2_physics as pr
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import reduced_space_pdas_newton as pdn
sl=std.sl
START=time.monotonic(); WALL_MAX=1800.0; ASM_MAX=100; SOLVE_MAX=60; TRIAL_MAX=24; FD_MAX=6; ACCEPT_MAX=3; RESOLVE_MAX=8
C_ARM=1e-4
BEST_REL="results/validation/case3_t3_v8_best_state.npz"; BEST_SHA="E02DE2EE2BA64CE1452609786E231C57D986B112BA92A4E26BFBCABB4F1AE1F4"
RECV_REL="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
counters={"asm":0,"solves":0,"trials":0,"accepted":0,"fd":0,"resolves":0}
class BudgetExhausted(RuntimeError): pass
class Blocked(RuntimeError): pass
def check_budget(tag=""):
    if time.monotonic()-START>WALL_MAX: raise BudgetExhausted("WALL "+tag)
    if counters["asm"]>=ASM_MAX: raise BudgetExhausted("ASM "+tag)
    if counters["solves"]>=SOLVE_MAX: raise BudgetExhausted("SOLVE "+tag)
    if counters["trials"]>=TRIAL_MAX: raise BudgetExhausted("TRIAL "+tag)
    if counters["fd"]>FD_MAX: raise BudgetExhausted("FD "+tag)

def main():
    assert sha_file(os.path.join(REPO,BEST_REL))==BEST_SHA
    zb=np.load(os.path.join(REPO,BEST_REL))
    u0,d0,lam0=zb["u"].copy(),zb["d"].copy(),zb["lam"].copy()
    lb_arr,hq,ht=zb["lb"].copy(),zb["hq"].copy(),zb["ht"].copy()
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
    lower_p=lb_arr[pidx].copy(); upper_p=np.ones(npd); fixed_p=np.abs(upper_p-lower_p)<=1e-14
    d0_p=d0[pidx].copy()
    def assemble(uu,dd,ll):
        check_budget("asm_pre"); counters["asm"]+=1
        F,J,Ru,Rdlam,phi=gf._assemble_monolithic(mod_r,uu,dd,ll,lb_arr,hq,ht,free,pidx,include_kdu=True)
        assert J.shape[0]==nf+2*npd==len(F)
        if not np.all(np.isfinite(F)): raise Blocked("NONFINITE_F")
        return F,J,Ru,Rdlam,phi
    def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
    def ev_of(F,Ru,Rdlam,phi):
        return {"mech":float(np.max(np.abs(Ru[free]))) if nf else 0.0,
                "phase":float(np.max(np.abs(Rdlam))) if npd else 0.0,
                "proj":float(np.max(np.abs(phi))) if phi.size else 0.0,
                "merit":0.5*float(np.dot(F,F)),"rf2":rf2c(Ru)}
    def blocks(J):
        Kuu=J[:nf,:nf].tocsr(); Kud=J[:nf,nf:nf+npd].tocsr(); Kdu=J[nf:nf+npd,:nf].tocsr(); Kdd=J[nf:nf+npd,nf:nf+npd].tocsr()
        return Kuu,Kud,Kdu,Kdd
    u_cur,d_cur,lam_cur=u0.copy(),d0.copy(),lam0.copy()
    F,J,Ru,Rdlam,phi=assemble(u_cur,d_cur,lam_cur)
    cur=ev_of(F,Ru,Rdlam,phi); init=dict(cur)
    history=[{"event":"init",**init}]
    best=(u_cur.copy(),d_cur.copy(),lam_cur.copy(),dict(cur))
    status="INIT"; fd_done=False
    try:
        for corr in range(1,ACCEPT_MAX+1):
            if cur["mech"]<=1e-10 and cur["phase"]<=1e-6 and cur["proj"]<=1e-7:
                status="PASS"; break
            check_budget("direction_pre")
            Kuu,Kud,Kdu,Kdd=blocks(J)
            # raw phase residual (lam=0): Rd_raw = Rdlam - lam_p
            lam_p_cur=lam_cur[pidx].copy(); Rd_raw=Rdlam-lam_p_cur
            z_vec=d_cur[pidx]+lam_p_cur
            active_idx=pdn.initial_active_membership(z_vec,lower_p,upper_p,fixed_p)
            # include fixed in active set for prescribed increments
            active_idx=np.union1d(active_idx,np.flatnonzero(fixed_p))
            dd_A_full=pdn.prescribed_damage_increments(d_cur[pidx],lower_p,upper_p,
                np.isin(np.arange(npd),active_idx)&(np.abs(d_cur[pidx]-lower_p)<=1e-14)&(~fixed_p),
                np.isin(np.arange(npd),active_idx)&(np.abs(d_cur[pidx]-upper_p)<=1e-14)&(~fixed_p),fixed_p)
            # reduced solve (counted: internal spsolve = 1 attempt per resolve, prospective check)
            counters["solves"]+=1; check_budget("resolve_pre")
            du,dd_full,dlam,diag=pdn.reduced_kkt_solve_full(Kuu,Kud,Kdu,Kdd,Ru[free],Rd_raw,lam_p_cur,active_idx,dd_A_full,sparse_direct=True,schur=False)
            counters["resolves"]+=1
            # active-set correction loop (<=8 resolves total per direction incl first)
            resolves_this=1
            while resolves_this<RESOLVE_MAX:
                # complementarity check on free set: new d at bounds with wrong-sign lam increments -> activate; active with release condition -> deactivate (existing routine)
                d_new=d_cur[pidx]+dd_full; lam_new=lam_p_cur+dlam
                new_active,changed=pdn.correct_active_set(dd_full,dlam,z_vec+dd_full+dlam if False else d_new+lam_new,lower_p,upper_p,fixed_p,active_idx) if False else (active_idx,False)
                # Use existing correct_active_set signature inspection fallback: recompute membership from new z
                z_new=d_new+lam_new
                cand=pdn.initial_active_membership(z_new,lower_p,upper_p,fixed_p)
                cand=np.union1d(cand,np.flatnonzero(fixed_p))
                if np.array_equal(np.sort(cand),np.sort(active_idx)):
                    break
                active_idx=cand
                dd_A_full=pdn.prescribed_damage_increments(d_new,lower_p,upper_p,
                    np.isin(np.arange(npd),active_idx)&(np.abs(d_new-lower_p)<=1e-14)&(~fixed_p),
                    np.isin(np.arange(npd),active_idx)&(np.abs(d_new-upper_p)<=1e-14)&(~fixed_p),fixed_p)
                # resolve from ORIGINAL state with new active set (direction reconstruction)
                counters["solves"]+=1; check_budget("resolve_pre")
                du,dd_full,dlam,diag=pdn.reduced_kkt_solve_full(Kuu,Kud,Kdu,Kdd,Ru[free],Rd_raw,lam_p_cur,active_idx,dd_A_full,sparse_direct=True,schur=False)
                counters["resolves"]+=1; resolves_this+=1
            if not (np.all(np.isfinite(du)) and np.all(np.isfinite(dd_full)) and np.all(np.isfinite(dlam))):
                status="BLOCKED_NONFINITE_DIRECTION"; break
            # feasible alpha (no clip)
            amax=1.0
            neg=dd_full<0; pos=dd_full>0
            if np.any(neg): amax=min(amax,float(np.min((lower_p[neg]-d_cur[pidx][neg])/dd_full[neg])))
            if np.any(pos): amax=min(amax,float(np.min((upper_p[pos]-d_cur[pidx][pos])/dd_full[pos])))
            amax=max(0.0,min(1.0,amax))
            outward=int(np.sum((dd_full<0)&(np.abs(d_cur[pidx]-lower_p)<=1e-14)))+int(np.sum((dd_full>0)&(np.abs(d_cur[pidx]-upper_p)<=1e-14)))
            history.append({"event":"direction","corr":corr,"amax":amax,"outward_at_bounds":outward,"active_count":int(len(active_idx)),"berr_eta":float(diag.get("backward_error_eta",float("nan"))),"red_res":float(diag.get("reduced_residual_inf",float("nan")))})
            if corr==1 and not fd_done and counters["fd"]<FD_MAX:
                eps=min(1e-6,amax) if amax>0 else 0.0
                if eps>0:
                    check_budget("fd_pre"); counters["fd"]+=1
                    u_fd=u_cur.copy(); u_fd.ravel()[free]=u_fd.ravel()[free]+eps*du
                    d_fd=d_cur.copy(); d_fd[pidx]=d_cur[pidx]+eps*dd_full
                    lam_fd=np.zeros(len(nids_r)); lam_fd[pidx]=lam_p_cur+eps*dlam
                    Ffd,Jfd,Rufd,Rdlfd,phifd=assemble(u_fd.map if False else u_fd,d_fd,lam_fd)
                    # model response: J @ [du;dd;dlam] restricted note J is full; construct p_full
                    p_full=np.concatenate([du,dd_full,dlam]); Jp=J@p_full
                    fd_resp=(Ffd-F)/eps
                    rel=float(np.max(np.abs(fd_resp-Jp)))/max(float(np.max(np.abs(Jp))),1e-300)
                    history.append({"event":"fd_check","corr":corr,"eps":eps,"rel_mismatch":rel})
                    fd_done=True
                    if rel>0.5:
                        status="BLOCKED_FD_MISMATCH"; break
            if amax<=0:
                status="STOP_AMAX_ZERO"; break
            # directional slope of merit along applied direction: F^T J p_full
            p_full=np.concatenate([du,dd_full,dlam]); slope=float(np.dot(F,J@p_full))
            if slope>=0:
                status="BLOCKED_NON_DESCENT_SLOPE"; history.append({"event":"slope_reject","corr":corr,"slope":slope}); break
            accepted=False; alpha=amax
            for trial in range(8):
                check_budget("trial_pre"); counters["trials"]+=1
                u_try=u_cur.copy(); u_try.ravel()[free]=u_try.ravel()[free]+alpha*du
                d_try=d_cur.copy(); d_try[pidx]=d_cur[pidx]+alpha*dd_full
                lam_try=np.zeros(len(nids_r)); lam_try[pidx]=lam_p_cur+alpha*dlam
                if not (np.all(np.isfinite(u_try)) and np.all(np.isfinite(d_try))):
                    alpha*=0.5; continue
                Ftr,Jtr,Rutr,Rdltr,phitr=assemble(u_try,d_try,lam_try)
                evtr=ev_of(Ftr,Rutr,Rdltr,phitr)
                if evtr["merit"] <= cur["merit"] + C_ARM*alpha*slope and evtr["merit"] < cur["merit"]:
                    history.append({"event":"accept","corr":corr,"trial":counters["trials"],"alpha":alpha,"slope":slope,**{k:evtr[k] for k in ("mech","phase","proj","merit","rf2")}})
                    u_cur,d_cur,lam_cur=u_try,d_try,lam_try; F,J,Ru,Rdlam,phi=Ftr,Jtr,Rutr,Rdltr,phitr; cur=evtr; counters["accepted"]+=1; accepted=True
                    if cur["phase"]<best[3]["phase"]: best=(u_cur.copy(),d_cur.copy(),lam_cur.copy(),dict(cur))
                    break
                else:
                    history.append({"event":"reject_armijo","corr":corr,"trial":counters["trials"],"alpha":alpha,"slope":slope,"merit_try":evtr["merit"],"phase_try":evtr["phase"]})
                    alpha*=0.5
                    if alpha<=0: break
            if not accepted:
                status="STOP_NO_ADMISSIBLE_DESCENT"; break
            if cur["mech"]<=1e-10 and cur["phase"]<=1e-6 and cur["proj"]<=1e-7:
                status="PASS"; break
        if status=="INIT":
            status="PASS" if (cur["mech"]<=1e-10 and cur["phase"]<=1e-6 and cur["proj"]<=1e-7) else "ACCEPT_LIMIT_REACHED"
    except BudgetExhausted as exc:
        status="FAIL_RESOURCE_LIMIT: %s"%exc; history.append({"event":"budget","detail":str(exc)})
    except Blocked as exc:
        status="BLOCKED: %s"%exc; history.append({"event":"blocked","detail":str(exc)})
    audit={"min_d_minus_lb":float(np.min(d_cur[pidx]-lower_p)),"min_d_minus_checkpoint":float(np.min(d_cur[pidx]-d0_p)),
           "n_decrease_vs_checkpoint_gt_1e-7":int(np.sum((d0_p-d_cur[pidx])>1e-7)),
           "n_decrease_vs_lb_gt_1e-7":int(np.sum((lower_p-d_cur[pidx])>1e-7)),
           "max_upper_violation":float(np.max(d_cur[pidx]-upper_p)),"rf2":cur["rf2"],"best_phase":best[3]["phase"]}
    num_pass=bool(cur["mech"]<=1e-10 and cur["phase"]<=1e-6 and cur["proj"]<=1e-7)
    ev={"record":"C1Q_REDUCED_SPACE_PDAS_V5","executor_model":"muse-ember-1.1","formulation":"reduced_kkt_solve_full sparse_direct schur=False + feasible alpha Armijo",
        "initial":init,"final":{k:cur[k] for k in ("mech","phase","proj","merit","rf2")},"status":status,
        "NUMERICAL_RESIDUAL_PASS":num_pass,"counters":counters,"elapsed_s":float(time.monotonic()-START),
        "history":history,"audit":audit,"checkpoint_sha256":sha_file(os.path.join(REPO,BEST_REL))}
    out_npz=os.path.join(REPO,"results/validation/case3_c1q_v5_state.npz")
    tmp=out_npz+".tmp%d.npz"%os.getpid(); np.savez_compressed(tmp,u=u_cur,d=d_cur,lam=lam_cur,lb=lb_arr,hq=hq,ht=ht); os.replace(tmp,out_npz)
    ev["state_npz"]="results/validation/case3_c1q_v5_state.npz"; ev["state_sha256"]=sha_file(out_npz)
    out_json=os.path.join(REPO,"results/validation/case3_c1q_v5.json")
    with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
    print(json.dumps({"status":status,"NUMERICAL_RESIDUAL_PASS":num_pass,"initial":init,"final":ev["final"],"counters":counters,"audit":audit,"state_sha256":ev["state_sha256"],"history_tail":history[-4:]},indent=1)[:4500])
    return ev

if __name__=="__main__":
    ev=main(); raise SystemExit(0 if ev["status"]=="PASS" else 1)
