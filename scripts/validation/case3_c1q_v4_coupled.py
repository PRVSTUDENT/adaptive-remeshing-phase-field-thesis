# -*- coding: utf-8 -*-
"""C1Q True Coupled Globalized PDAS V4 (HND-C1Q-STAGE3-20261213-001 option A).

Formulation (ONE, documented): full-space semismooth Newton on assembled
(F,J) with blocks [Ru; Rd+lam; phi]. Direction p solves J*p=-F at current
accepted state. Feasible alpha from damage bounds (no clipping as direction;
alpha shortening only). Acceptance: merit M=0.5||F||^2 with directional slope
F^T(Jp) [should = -||F||^2 for exact Newton] + Armijo c=1e-4 on actual
reassembled merit; phase-inf regression guard records best-phase state.
Budgets prospectively enforced BEFORE each asm/solve/trial: asm<=100,
solves<=60, trials<=24, FD<=6, accepted<=3, 1800s. 0 PBS/Abaqus.
"""
from __future__ import division, print_function
import hashlib, json, os, sys, time
os.environ.setdefault("OPENBLAS_NUM_THREADS","1"); os.environ.setdefault("OMP_NUM_THREADS","1"); os.environ.setdefault("MKL_NUM_THREADS","1")
import numpy as np
import scipy.sparse.linalg as spla
REPO=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
if REPO not in sys.path: sys.path.insert(0,REPO)
PKG=os.path.join(REPO,"models","pandey_kumar_mode1","312_method_c_case3_n2_n3_hpc","src")
if PKG not in sys.path: sys.path.insert(0,PKG)
import state_transfer_and_deck as std
from scripts.validation import probe_case3_stage_n2_physics as pr
from scripts.validation import generate_1427139_forensics_and_figure as gf
sl=std.sl
START=time.monotonic(); WALL_MAX=1800.0; ASM_MAX=100; SOLVE_MAX=60; TRIAL_MAX=24; FD_MAX=6; ACCEPT_MAX=3
C_ARM=1e-4
BEST_REL="results/validation/case3_t3_v8_best_state.npz"; BEST_SHA="E02DE2EE2BA64CE1452609786E231C57D986B112BA92A4E26BFBCABB4F1AE1F4"
RECV_REL="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
counters={"asm":0,"solves":0,"trials":0,"accepted":0,"fd":0}
class BudgetExhausted(RuntimeError): pass
class Blocked(RuntimeError): pass
def check_budget(tag=""):
    if time.monotonic()-START>WALL_MAX: raise BudgetExhausted("WALL "+tag)
    if counters["asm"]>=ASM_MAX: raise BudgetExhausted("ASM "+tag)
    if counters["solves"]>=SOLVE_MAX: raise BudgetExhausted("SOLVE "+tag)
    if counters["trials"]>=TRIAL_MAX: raise BudgetExhausted("TRIAL "+tag)
    if counters["fd"]>FD_MAX: raise BudgetExhausted("FD "+tag)
def solve_counted(A,b):
    check_budget("solve_pre")
    counters["solves"]+=1  # count attempt prospectively (before solve)
    return spla.spsolve(A.tocsc(),b)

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
        if not (np.all(np.isfinite(F))): raise Blocked("NONFINITE_F")
        return F,J,Ru,Rdlam,phi
    def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
    def ev_of(F,Ru,Rdlam,phi):
        return {"mech":float(np.max(np.abs(Ru[free]))) if nf else 0.0,
                "phase":float(np.max(np.abs(Rdlam))) if npd else 0.0,
                "proj":float(np.max(np.abs(phi))) if phi.size else 0.0,
                "merit":0.5*float(np.dot(F,F)),"rf2":rf2c(Ru)}
    def kkt_lam(d_p,Rd_raw):
        lam=np.zeros(npd)
        at_lo=(~fixed_p)&(np.abs(d_p-lower_p)<=1e-14); at_ub=(~fixed_p)&(np.abs(d_p-upper_p)<=1e-14)
        lam[at_lo]=-np.maximum(Rd_raw[at_lo],0.0); lam[at_ub]=-np.minimum(Rd_raw[at_ub],0.0); lam[fixed_p]=-Rd_raw[fixed_p]
        return lam
    u_cur,d_cur,lam_cur=u0.copy(),d0.copy(),lam0.copy()
    F,J,Ru,Rdlam,phi=assemble(u_cur,d_cur,lam_cur)
    cur=ev_of(F,Ru,Rdlam,phi); init=dict(cur)
    history=[{"event":"init",**init}]
    best_phase_state=(u_cur.copy(),d_cur.copy(),lam_cur.copy(),dict(cur))
    status="INIT"
    try:
        # --- Direction + FD check (first direction only) ---
        for corr in range(1,ACCEPT_MAX+1):
            if cur["mech"]<=1e-10 and cur["phase"]<=1e-6 and cur["proj"]<=1e-7:
                status="PASS"; break
            check_budget("direction")
            # Newton direction p=J^{-1}(-F) at current state (counted solve)
            p=solve_counted(J,-F)
            if not np.all(np.isfinite(p)): raise Blocked("NONFINITE_DIRECTION")
            # directional slope: dM/dalpha at 0 = F^T (Jp) ; exact Newton => -||F||^2
            Jp=J@p; slope=float(np.dot(F,Jp))
            # backward error: ||Jp+F|| / (||J||_inf-ish scale) - use residual ratio
            berr=float(np.max(np.abs(Jp+F)))/max(1.0,float(np.max(np.abs(F))))
            du=p[:nf]; dd_p=p[nf:nf+npd].copy(); dl=p[nf+npd:]
            dd_p[fixed_p]=0.0
            # feasible alpha_max from damage bounds along dd (no clipping of direction)
            amax=1.0
            neg=dd_p<0; pos=dd_p>0
            if np.any(neg): amax=min(amax,float(np.min((lower_p[neg]-d_cur[pidx][neg])/dd_p[neg])))
            if np.any(pos): amax=min(amax,float(np.min((upper_p[pos]-d_cur[pidx][pos])/dd_p[pos])))
            amax=max(0.0,min(1.0,amax))
            if corr==1 and counters["fd"]<FD_MAX:
                # one-sided FD directional check: eps feasible step, compare (F(x+e p)-F)/e vs Jp
                eps=min(1e-6,amax) if amax>0 else 1e-6
                if eps>0:
                    check_budget("fd_pre"); counters["fd"]+=1
                    u_fd=u_cur.copy(); u_fd.ravel()[free]=u_fd.ravel()[free]+eps*du
                    d_fd=d_cur.copy(); d_fd[pidx]=d_cur[pidx]+eps*dd_p
                    lam_fd=np.zeros(len(nids_r)); lam_fd[pidx]=lam_cur[pidx]+eps*dl
                    Ffd,Jfd,Rufd,Rdlfd,phifd=assemble(u_fd,d_fd,lam_fd)
                    fd_resp=(Ffd-F)/eps
                    denom=max(float(np.max(np.abs(Jp))),1e-300)
                    rel_mismatch=float(np.max(np.abs(fd_resp-Jp)))/denom
                    history.append({"event":"fd_check","corr":corr,"eps":eps,"rel_mismatch":rel_mismatch,"slope":slope,"berr":berr,"amax":amax})
                    if rel_mismatch>0.5:
                        status="BLOCKED_FD_MISMATCH"; break
                else:
                    history.append({"event":"fd_skip","corr":corr,"reason":"amax_zero"})
            if slope>=0:
                status="BLOCKED_NON_DESCENT_SLOPE"; history.append({"event":"slope_reject","corr":corr,"slope":slope}); break
            accepted=False; alpha=amax
            for trial in range(8):
                check_budget("trial_pre"); counters["trials"]+=1
                u_try=u_cur.copy(); u_try.ravel()[free]=u_try.ravel()[free]+alpha*du
                d_try=d_cur.copy(); d_try[pidx]=d_cur[pidx]+alpha*dd_p
                lam_try=np.zeros(len(nids_r)); lam_try[pidx]=lam_cur[pidx]+alpha*dl
                if not (np.all(np.isfinite(u_try)) and np.all(np.isfinite(d_try))):
                    alpha*=0.5; history.append({"event":"reject_nonfinite","corr":corr,"alpha":alpha}); continue
                Ftr,Jtr,Rutr,Rdltr,phitr=assemble(u_try,d_try,lam_try)
                evtr=ev_of(Ftr,Rutr,Rdltr,phitr)
                # Armijo: M_try <= M + c*alpha*slope (slope<0)
                if evtr["merit"] <= cur["merit"] + C_ARM*alpha*slope and evtr["merit"] < cur["merit"]:
                    history.append({"event":"accept","corr":corr,"trial":counters["trials"],"alpha":alpha,"slope":slope,**{k:evtr[k] for k in ("mech","phase","proj","merit","rf2")}})
                    u_cur,d_cur,lam_cur=u_try,d_try,lam_try
                    F,J,Ru,Rdlam,phi=Ftr,Jtr,Rutr,Rdltr,phitr; cur=evtr; counters["accepted"]+=1; accepted=True
                    if cur["phase"]<best_phase_state[3]["phase"]:
                        best_phase_state=(u_cur.copy(),d_cur.copy(),lam_cur.copy(),dict(cur))
                    break
                else:
                    history.append({"event":"reject_armijo","corr":corr,"trial":counters["trials"],"alpha":alpha,"slope":slope,"merit_try":evtr["merit"],"merit_cur":cur["merit"],"phase_try":evtr["phase"]})
                    alpha*=0.5
                    if alpha==0: break
            if not accepted:
                status="STOP_NO_ADMISSIBLE_DESCENT"; break
        if status=="INIT":
            status="PASS" if (cur["mech"]<=1e-10 and cur["phase"]<=1e-6 and cur["proj"]<=1e-7) else "ACCEPT_LIMIT_REACHED"
    except BudgetExhausted as exc:
        status="FAIL_RESOURCE_LIMIT: %s"%exc; history.append({"event":"budget","detail":str(exc)})
    except Blocked as exc:
        status="BLOCKED: %s"%exc; history.append({"event":"blocked","detail":str(exc)})
    # terminal audit at accepted state (stored lam consistent by construction)
    audit={"min_d_minus_lb":float(np.min(d_cur[pidx]-lower_p)),"min_d_minus_checkpoint":float(np.min(d_cur[pidx]-d0_p)),
           "n_decrease_vs_checkpoint_gt_1e-7":int(np.sum((d0_p-d_cur[pidx])>1e-7)),
           "n_decrease_vs_lb_gt_1e-7":int(np.sum((lower_p-d_cur[pidx])>1e-7)),
           "max_upper_violation":float(np.max(d_cur[pidx]-upper_p)),"rf2":cur["rf2"],
           "best_phase_state_phase":best_phase_state[3]["phase"]}
    num_pass=bool(cur["mech"]<=1e-10 and cur["phase"]<=1e-6 and cur["proj"]<=1e-7)
    ev={"record":"C1Q_TRUE_COUPLED_GLOBALIZED_V4","executor_model":"muse-ember-1.1","formulation":"full-space semismooth Newton Jp=-F, feasible-alpha Armijo c=1e-4 on merit",
        "initial":init,"final":{k:cur[k] for k in ("mech","phase","proj","merit","rf2")},"status":status,
        "NUMERICAL_RESIDUAL_PASS":num_pass,"counters":counters,"elapsed_s":float(time.monotonic()-START),
        "history":history,"audit":audit,"checkpoint_sha256":sha_file(os.path.join(REPO,BEST_REL))}
    out_npz=os.path.join(REPO,"results/validation/case3_c1q_v4_state.npz")
    tmp=out_npz+".tmp%d.npz"%os.getpid(); np.savez_compressed(tmp,u=u_cur,d=d_cur,lam=lam_cur,lb=lb_arr,hq=hq,ht=ht); os.replace(tmp,out_npz)
    ev["state_npz"]="results/validation/case3_c1q_v4_state.npz"; ev["state_sha256"]=sha_file(out_npz)
    # also save best-phase state if different
    ev["best_phase_state_sha256"]=None
    if not np.array_equal(best_phase_state[1],d_cur):
        bp=os.path.join(REPO,"results/validation/case3_c1q_v4_bestphase_state.npz")
        tmp2=bp+".tmp%d.npz"%os.getpid(); np.savez_compressed(tmp2,u=best_phase_state[0],d=best_phase_state[1],lam=best_phase_state[2],lb=lb_arr,hq=hq,ht=ht); os.replace(tmp2,bp)
        ev["best_phase_state_sha256"]=sha_file(bp); ev["best_phase_npz"]="results/validation/case3_c1q_v4_bestphase_state.npz"
    out_json=os.path.join(REPO,"results/validation/case3_c1q_v4.json")
    with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
    print(json.dumps({"status":status,"NUMERICAL_RESIDUAL_PASS":num_pass,"initial":init,"final":ev["final"],"counters":counters,"audit":audit,"state_sha256":ev["state_sha256"]},indent=1)[:4000])
    return ev

if __name__=="__main__":
    ev=main(); raise SystemExit(0 if ev["status"]=="PASS" else 1)
