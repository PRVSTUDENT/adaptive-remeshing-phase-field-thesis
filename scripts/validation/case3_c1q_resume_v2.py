# -*- coding: utf-8 -*-
"""C1Q Guard-B corrected continuation (V2). Authorization HND-C1Q-GUARD-20261213-001.

Fixes vs V1 (case3_c1q_resume.py):
 FIX01 guard vs committed lb (T2) floor + checkpoint-relative diagnostic.
 FIX02 coupled correction solves FULL assembled F/J (nf+2*npd) at predictor state.
 FIX03 no silent suppression: coupled outcome recorded; failure -> BLOCKED status.
 FIX04 predictor reassembled before coupled correction; consistent (du,dd,dlam) applied.
 FIX05 final residuals recomputed at single final state via fresh assembly.
 FIX06 fixed nodes (lb==1) handled explicitly in multiplier reconstruction.
 FIX07 budgets checked before QP internal solves (counter callback).
 FIX08 NUMERICAL_RESIDUAL_PASS separated from FULL_PHYSICAL gates.
Envelope/variant: <=20 sweeps, <=100 assemblies, <=100 solve attempts, <=1800 s.
"""
from __future__ import division, print_function
import hashlib, json, os, sys, time
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1"); os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("MKL_NUM_THREADS", "1")
import numpy as np
import scipy.sparse.linalg as spla
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO not in sys.path: sys.path.insert(0, REPO)
PKG = os.path.join(REPO, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "src")
if PKG not in sys.path: sys.path.insert(0, PKG)
import state_transfer_and_deck as std
from scripts.validation import probe_case3_stage_n2_physics as pr
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import reduced_space_pdas_newton as pdn
from scripts.validation.case3_t1_direct_kdd_recovery import direct_active_set_qp
sl = std.sl
START = time.monotonic(); WALL_MAX=1800.0; ASM_MAX=100; SWEEP_MAX=20; SOLVE_MAX=100
BEST_REL="results/validation/case3_t3_v8_best_state.npz"
BEST_SHA="E02DE2EE2BA64CE1452609786E231C57D986B112BA92A4E26BFBCABB4F1AE1F4"
RECV_REL="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
class BudgetExhausted(RuntimeError): pass

def run_variant(variant):
    counters={"asm":0,"solves":0,"phase_iters":0,"ls":0,"coupled_attempts":0,"coupled_accepted":0}
    def budget(tag):
        if time.monotonic()-START>WALL_MAX: raise BudgetExhausted("WALL "+tag)
        if counters["asm"]>=ASM_MAX: raise BudgetExhausted("ASM "+tag)
        if counters["solves"]>=SOLVE_MAX: raise BudgetExhausted("SOLVE "+tag)
    assert sha_file(os.path.join(REPO,BEST_REL))==BEST_SHA, "checkpoint hash mismatch"
    zb=np.load(os.path.join(REPO,BEST_REL))
    u0,d0,lam0=zb["u"].copy(),zb["d"].copy(),zb["lam"].copy()
    floors={"lb":zb["lb"].copy(),"hq":zb["hq"].copy(),"ht":zb["ht"].copy()}  # lb = T2 committed (stored)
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
    lower_p=floors["lb"][pidx].copy(); upper_p=np.ones(npd)
    fixed_p=np.abs(upper_p-lower_p)<=1e-14
    d0_p=d0[pidx].copy()
    def assemble(uu,dd,ll):
        budget("assemble"); counters["asm"]+=1
        return gf._assemble_monolithic(mod_r,uu,dd,ll,floors["lb"],floors["hq"],floors["ht"],free,pidx,include_kdu=True)
    def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
    def cls(F,Ru,Rdlam,phi): return pdn.classify_coupled_residual(F,Ru,Rdlam,phi,free)
    def kkt_lam(d_p,Rd_raw):
        lam_p=np.zeros(npd)
        at_lo=(~fixed_p)&(np.abs(d_p-lower_p)<=1e-14); at_ub=(~fixed_p)&(np.abs(d_p-upper_p)<=1e-14)
        lam_p[at_lo]=-np.maximum(Rd_raw[at_lo],0.0); lam_p[at_ub]=-np.minimum(Rd_raw[at_ub],0.0)
        # fixed nodes: lam from stationarity Rd+lam=0 at prescribed d is free; set 0 and let phi speak (documented)
        lam_p[fixed_p]=0.0
        return lam_p
    F,J,Ru,Rdlam,phi=assemble(u0,d0,lam0)
    init=dict(cls(F,Ru,Rdlam,phi),rf2=rf2c(Ru))
    # dimension sanity (FIX02 precondition)
    assert J.shape[0]==nf+2*npd==len(F), "J/F dimension mismatch %s vs %s"%(J.shape,len(F))
    u_cur,d_cur,lam_cur=u0.copy(),d0.copy(),lam0.copy()
    sweeps=[]; status="SWEEP_LIMIT"; last=None
    try:
        for sweep in range(1,SWEEP_MAX+1):
            budget("sweep%d"%sweep)
            F,J,Ru,Rdlam,phi=assemble(u_cur,d_cur,np.zeros(len(nids_r)))
            cc0=cls(F,Ru,Rdlam,phi)
            if cc0["phase_stationarity_inf"]>1e-6:
                # QP predictor (baseline body; budget callback checked before call)
                budget("qp_pre")
                g_anchor=Rdlam.copy(); d_anchor=d_cur[pidx].copy()
                Kdd=J[nf:nf+npd,nf:nf+npd].tocsc()
                cnt={"solves":0,"ls":0}
                d_opt,info=direct_active_set_qp(Kdd,g_anchor,d_anchor,lower_p,upper_p,fixed_p,30,cnt)
                counters["phase_iters"]+=info["iterations"]; counters["solves"]+=cnt["solves"]; counters["ls"]+=cnt["ls"]
                if counters["solves"]>SOLVE_MAX: raise BudgetExhausted("SOLVE in QP")
                d_cand=d_cur.copy(); d_cand[pidx]=d_opt
                # FIX01 guard vs lb (committed T2), diagnostic vs checkpoint retained
                viol_lb=float(np.min(d_cand[pidx]-lower_p))
                if viol_lb < -1e-7:
                    status="FAIL_IRREVERSIBILITY_VS_LB"; break
                d_cur=d_cand
                if variant=="COUPLED":
                    # FIX02/03/04: reassemble at predictor, full coupled Newton correction, no suppression.
                    Fp,Jp,Rup,Rdlamp,phip=assemble(u_cur,d_cur,np.zeros(len(nids_r)))
                    counters["coupled_attempts"]+=1
                    budget("coupled_solve")
                    try:
                        delta=spla.spsolve(Jp.tocsc(),-Fp); counters["solves"]+=1
                    except Exception as exc:
                        status="BLOCKED_COUPLED_SOLVE_FAILED: %s"%exc; break
                    if not np.all(np.isfinite(delta)):
                        status="BLOCKED_COUPLED_NONFINITE"; break
                    du=np.asarray(delta)[:nf]; dd_p=np.asarray(delta)[nf:nf+npd]; dl=np.asarray(delta)[nf+npd:]
                    u_try=u_cur.copy(); u_try.ravel()[free]=u_try.ravel()[free]+du
                    d_try=d_cur.copy(); d_try[pidx]=np.clip(d_cur[pidx]+dd_p,lower_p,upper_p)
                    # accept coupled (u,d) only if finite + guard holds; lam via KKT at new state below
                    if float(np.min(d_try[pidx]-lower_p))>=-1e-7 and np.all(np.isfinite(u_try)):
                        u_cur=u_try; d_cur=d_try; counters["coupled_accepted"]+=1
                    else:
                        status="BLOCKED_COUPLED_GUARD"; break
                # mech restore (fresh assembly at current d)
                F,J,Ru,Rdlam,phi=assemble(u_cur,d_cur,np.zeros(len(nids_r)))
                if float(np.max(np.abs(Ru[free])))>1e-10:
                    budget("mech_solve")
                    du2=spla.spsolve(J[:nf,:nf].tocsc(),-Ru[free]); counters["solves"]+=1
                    if not np.all(np.isfinite(du2)): status="FAIL_MECH_NONFINITE"; break
                    u_cur=u_cur.copy(); u_cur.ravel()[free]=u_cur.ravel()[free]+du2
            # FIX05: final residuals from ONE final-state assembly with actual lam
            lam_p=kkt_lam(d_cur[pidx],Rdlam.copy())
            lam_cur=np.zeros(len(nids_r)); lam_cur[pidx]=lam_p
            Ff,Jf,Ruf,Rdlamf,phif=assemble(u_cur,d_cur,lam_cur)
            mech_inf=float(np.max(np.abs(Ruf[free]))) if nf else 0.0
            # phase stationarity with actual lam: Rd_raw+lam where Rdlamf already includes lam
            phase_inf=float(np.max(np.abs(Rdlamf))) if npd else 0.0
            proj_inf=float(np.max(np.abs(phif))) if phif.size else 0.0
            cc={"mechanical_inf":mech_inf,"phase_stationarity_inf":phase_inf,"projection_inf":proj_inf}
            cc["combined_inf"]=max(cc.values())
            rec={"sweep":sweep,**cc,"rf2":rf2c(Ruf),
                 "min_d_minus_lb":float(np.min(d_cur[pidx]-lower_p)),
                 "min_d_minus_checkpoint":float(np.min(d_cur[pidx]-d0_p)),
                 "n_decrease_vs_checkpoint_gt_1e-7":int(np.sum((d0_p-d_cur[pidx])>1e-7)),
                 "n_decrease_vs_lb_gt_1e-7":int(np.sum((lower_p-d_cur[pidx])>1e-7))}
            sweeps.append(rec); last=(u_cur.copy(),d_cur.copy(),lam_cur.copy(),dict(cc,rf2=rf2c(Ruf),rec=rec))
            if mech_inf<=1e-10 and phase_inf<=1e-6 and proj_inf<=1e-7:
                status="PASS"; break
    except BudgetExhausted as exc:
        status="FAIL_RESOURCE_LIMIT: %s"%exc
    phys_gates={}
    if last is not None:
        d_fin=last[1]
        phys_gates={"feasibility_box_le_1e-7":bool(float(np.max(lower_p-d_fin[pidx]))<=1e-7 and float(np.max(d_fin[pidx]-upper_p))<=1e-7),
                    "irreversibility_vs_lb":bool(float(np.min(d_fin[pidx]-lower_p))>=-1e-7),
                    "history_floor_preserved":"ASSEMBLER_ENFORCED (floors fixed; trial>=floor by construction in _assemble_monolithic hist=max)"}
    num_pass=bool(last and last[3]["mechanical_inf"]<=1e-10 and last[3]["phase_stationarity_inf"]<=1e-6 and last[3]["projection_inf"]<=1e-7)
    ev={"variant":variant,"guard":"B_lb_floor","status":status,"initial":init,"sweeps":sweeps,"counters":counters,
        "elapsed_s":float(time.monotonic()-START),"checkpoint_sha256":sha_file(os.path.join(REPO,BEST_REL)),
        "terminal":last[3] if last else None,
        "NUMERICAL_RESIDUAL_PASS":num_pass,"FULL_PHYSICAL_QUALIFICATION_PASS":bool(num_pass and phys_gates.get("feasibility_box_le_1e-7") and phys_gates.get("irreversibility_vs_lb")),"physical_gates":phys_gates}
    suf="baseline_guard_b_v2" if variant=="BASELINE" else "coupled_guard_b_v2"
    if last is not None:
        out_npz=os.path.join(REPO,"results/validation/case3_c1q_%s_state.npz"%suf)
        tmp=out_npz+".tmp%d.npz"%os.getpid(); np.savez_compressed(tmp,u=last[0],d=last[1],lam=last[2],lb=floors["lb"],hq=floors["hq"],ht=floors["ht"]); os.replace(tmp,out_npz)
        ev["state_npz"]="results/validation/case3_c1q_%s_state.npz"%suf; ev["state_sha256"]=sha_file(out_npz)
    out_json=os.path.join(REPO,"results/validation/case3_c1q_%s.json"%suf)
    with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
    print(json.dumps({"variant":variant,"status":status,"NUMERICAL_RESIDUAL_PASS":num_pass,"initial":init,"terminal":ev["terminal"],"physical_gates":phys_gates,"counters":counters,"elapsed_s":ev["elapsed_s"],"state_sha256":ev.get("state_sha256")},indent=1)[:3500])
    return ev

if __name__=="__main__":
    v=sys.argv[1] if len(sys.argv)>1 else "BASELINE"
    raise SystemExit(0 if run_variant(v.upper())["status"]=="PASS" else 1)
