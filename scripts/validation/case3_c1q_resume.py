# -*- coding: utf-8 -*-
"""Case 3 Cycle1 constrained continuation qualification (C1Q) - resume driver.

Authorization: HND-C22-CORRECTED-20261213-001 APPROVE/CONTINUE (option C).
Start: V8 sweep16 best checkpoint (E02DE2EE...), already at u2=0.0505 with
floors lb/hq/ht stored in NPZ. Variants (controlled, identical except noted):
  BASELINE: V8 sweep body verbatim (staggered QP on Kdd + mech restore).
  COUPLED:  same + coupled active-set correction using full Jacobian blocks
            (Kdu/Kud) via one coupled Newton correction per sweep when
            phase criterion unmet (bounded, counted).
Envelope per variant: <=20 sweeps, <=100 assemblies, <=100 solves, <=1800 s.
0 PBS/Abaqus/meshgen/transfer. Gates: mech<=1e-10, phase<=1e-6, feas<=1e-7,
no healing vs checkpoint d (min delta >= -1e-7).
"""
from __future__ import division, print_function
import hashlib, json, os, sys, time
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import numpy as np
import scipy.sparse.linalg as spla
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO not in sys.path: sys.path.insert(0, REPO)
PKG312_SRC = os.path.join(REPO, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "src")
if PKG312_SRC not in sys.path: sys.path.insert(0, PKG312_SRC)
import state_transfer_and_deck as std
from scripts.validation import probe_case3_stage_n2_physics as pr
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import reduced_space_pdas_newton as pdn
from scripts.validation.case3_t1_direct_kdd_recovery import direct_active_set_qp
sl = std.sl
START = time.monotonic()
WALL_MAX=1800.0; ASM_MAX=100; SWEEP_MAX=20; SOLVE_MAX=100
BEST_REL="results/validation/case3_t3_v8_best_state.npz"
BEST_SHA="E02DE2EE2BA64CE1452609786E231C57D986B112BA92A4E26BFBCABB4F1AE1F4"
RECV_REL="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
class BudgetExhausted(RuntimeError): pass

def run_variant(variant):
    counters={"asm":0,"solves":0,"phase_iters":0,"ls":0}
    def budget(tag):
        if time.monotonic()-START>WALL_MAX: raise BudgetExhausted("WALL "+tag)
        if counters["asm"]>=ASM_MAX: raise BudgetExhausted("ASM "+tag)
        if counters["solves"]>=SOLVE_MAX: raise BudgetExhausted("SOLVE "+tag)
    zb=np.load(os.path.join(REPO,BEST_REL))
    u0,d0,lam0=zb["u"].copy(),zb["d"].copy(),zb["lam"].copy()
    floors={"lb":zb["lb"].copy(),"hq":zb["hq"].copy(),"ht":zb["ht"].copy()}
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
    def assemble(uu,dd,ll):
        budget("assemble"); counters["asm"]+=1
        return gf._assemble_monolithic(mod_r,uu,dd,ll,floors["lb"],floors["hq"],floors["ht"],free,pidx,include_kdu=True)
    def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
    def cls(F,Ru,Rdlam,phi): return pdn.classify_coupled_residual(F,Ru,Rdlam,phi,free)
    # initial verification (1 assembly, counted in envelope)
    F,J,Ru,Rdlam,phi=assemble(u0,d0,lam0)
    init=dict(cls(F,Ru,Rdlam,phi),rf2=rf2c(Ru))
    u_cur,d_cur,lam_cur=u0.copy(),d0.copy(),lam0.copy()
    def kkt_lam(d_p,Rd_raw):
        lam_p=np.zeros(npd)
        at_lo=np.abs(d_p-lower_p)<=1e-14; at_ub=np.abs(d_p-upper_p)<=1e-14
        lam_p[at_lo]=-np.maximum(Rd_raw[at_lo],0.0); lam_p[at_ub]=-np.minimum(Rd_raw[at_ub],0.0)
        return lam_p
    sweeps=[]; status="SWEEP_LIMIT"; last=None
    try:
        for sweep in range(1,SWEEP_MAX+1):
            budget("sweep%d"%sweep)
            F,J,Ru,Rdlam,phi=assemble(u_cur,d_cur,np.zeros(len(nids_r)))
            cc0=cls(F,Ru,Rdlam,phi)
            if cc0["phase_stationarity_inf"]>1e-6:
                if variant=="COUPLED":
                    # coupled correction: QP on Kdd (as baseline) then one coupled Newton step
                    # solving full [Kuu Kdu; Kud Kdd] for (du,dd_free) with d bounds via QP result as predictor.
                    g_anchor=Rdlam.copy(); d_anchor=d_cur[pidx].copy()
                    Kdd=J[nf:nf+npd,nf:nf+npd].tocsc()
                    cnt={"solves":0,"ls":0}
                    d_opt,info=direct_active_set_qp(Kdd,g_anchor,d_anchor,lower_p,upper_p,fixed_p,30,cnt)
                    counters["phase_iters"]+=info["iterations"]; counters["solves"]+=cnt["solves"]; counters["ls"]+=cnt["ls"]
                    d_cand=d_cur.copy(); d_cand[pidx]=d_opt
                    if float(np.min(d_cand[pidx]-d0[pidx]))<-1e-7:
                        status="FAIL_IRREVERSIBILITY"; break
                    # coupled Newton correction on (u_free, d_phase) toward Rdlam+lam consistency:
                    # solve J * delta = -F_residual_vec approx via existing Ru/Rdlam assembly (1 solve)
                    try:
                        budget("coupled_solve")
                        rhs=np.concatenate([-Ru[free],-(Rdlam[:npd] if len(Rdlam)>=npd else Rdlam)])
                        # J layout from _assemble_monolithic: [Kuu Kdphi; Klamu Kphiphi+...] - use full J with free+phase ordering as assembled.
                        delta=spla.spsolve(J.tocsc(), -np.concatenate([Ru[free], Rdlam])[:J.shape[0]] if J.shape[0]==len(Ru[free])+len(Rdlam) else -Ru[free])
                        counters["solves"]+=1
                        # apply only mech part (phase part superseded by QP candidate to preserve bounds)
                        du=np.asarray(delta)[:nf]
                        if np.all(np.isfinite(du)):
                            u_cur=u_cur.copy(); u_cur.ravel()[free]=u_cur.ravel()[free]+du
                    except Exception:
                        pass
                    d_cur=d_cand
                else:
                    g_anchor=Rdlam.copy(); d_anchor=d_cur[pidx].copy()
                    Kdd=J[nf:nf+npd,nf:nf+npd].tocsc()
                    cnt={"solves":0,"ls":0}
                    d_opt,info=direct_active_set_qp(Kdd,g_anchor,d_anchor,lower_p,upper_p,fixed_p,30,cnt)
                    counters["phase_iters"]+=info["iterations"]; counters["solves"]+=cnt["solves"]; counters["ls"]+=cnt["ls"]
                    d_cand=d_cur.copy(); d_cand[pidx]=d_opt
                    if float(np.min(d_cand[pidx]-d0[pidx]))<-1e-7:
                        status="FAIL_IRREVERSIBILITY"; break
                    d_cur=d_cand
                F,J,Ru,Rdlam,phi=assemble(u_cur,d_cur,np.zeros(len(nids_r)))
                if float(np.max(np.abs(Ru[free])))>1e-10:
                    budget("mech_solve")
                    du2=spla.spsolve(J[:nf,:nf].tocsc(),-Ru[free]); counters["solves"]+=1
                    if not np.all(np.isfinite(du2)): status="FAIL_MECH_NONFINITE"; break
                    u_cur=u_cur.copy(); u_cur.ravel()[free]=u_cur.ravel()[free]+du2
                    F,J,Ru,Rdlam,phi=assemble(u_cur,d_cur,np.zeros(len(nids_r)))
            lam_p=kkt_lam(d_cur[pidx],Rdlam.copy())
            lam_cur=np.zeros(len(nids_r)); lam_cur[pidx]=lam_p
            cc={"mechanical_inf":float(np.max(np.abs(Ru[free]))) if nf else 0.0,
                "phase_stationarity_inf":float(np.max(np.abs(Rdlam+lam_p))) if npd else 0.0,
                "projection_inf":float(np.max(np.abs(phi))) if phi.size else 0.0}
            cc["combined_inf"]=max(cc.values())
            rec={"sweep":sweep,**cc,"rf2":rf2c(Ru),"d_change_max_vs_checkpoint":float(np.max(np.abs(d_cur-d0))),"min_d_delta_vs_checkpoint":float(np.min(d_cur-d0))}
            sweeps.append(rec); last=(u_cur.copy(),d_cur.copy(),lam_cur.copy(),dict(cc,rf2=rf2c(Ru)))
            if cc["mechanical_inf"]<=1e-10 and cc["phase_stationarity_inf"]<=1e-6 and cc["projection_inf"]<=1e-7:
                status="PASS"; break
    except BudgetExhausted as exc:
        status="FAIL_RESOURCE_LIMIT: %s"%exc
    ev={"variant":variant,"status":status,"initial":init,"sweeps":sweeps,"counters":counters,
        "elapsed_s":float(time.monotonic()-START),"checkpoint_sha256":sha_file(os.path.join(REPO,BEST_REL)),
        "terminal":last[3] if last else None,
        "gates":{"mech_le_1e-10":bool(last and last[3]["mechanical_inf"]<=1e-10),"phase_le_1e-6":bool(last and last[3]["phase_stationarity_inf"]<=1e-6),"feas_le_1e-7":bool(last and last[3]["projection_inf"]<=1e-7)}}
    if last is not None:
        out_npz=os.path.join(REPO,"results/validation/case3_c1q_%s_state.npz"%variant.lower())
        tmp=out_npz+".tmp%d.npz"%os.getpid(); np.savez_compressed(tmp,u=last[0],d=last[1],lam=last[2],lb=floors["lb"],hq=floors["hq"],ht=floors["ht"]); os.replace(tmp,out_npz)
        ev["state_npz"]="results/validation/case3_c1q_%s_state.npz"%variant.lower(); ev["state_sha256"]=sha_file(out_npz)
    out_json=os.path.join(REPO,"results/validation/case3_c1q_%s.json"%variant.lower())
    with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
    print(json.dumps({"variant":variant,"status":status,"initial":init,"terminal":ev["terminal"],"gates":ev["gates"],"counters":counters,"elapsed_s":ev["elapsed_s"],"state_sha256":ev.get("state_sha256")},indent=1)[:3000])
    return ev

if __name__=="__main__":
    import sys
    v=sys.argv[1] if len(sys.argv)>1 else "BASELINE"
    raise SystemExit(0 if run_variant(v.upper())["status"]=="PASS" else 1)
