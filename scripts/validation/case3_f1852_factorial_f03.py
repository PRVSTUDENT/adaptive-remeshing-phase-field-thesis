# -*- coding: utf-8 -*-
"""CASE3_F1852_FACTORIAL_F03_V1 (HND-F1852-TRV8-20261213-001).

A0 staggered constrained, B1 mechanically-equilibrated predictor (fixed
damage/history, mech solve), C1 two half-increments 0.05025->0.050375->
0.0505. Combined budgets: outer<=100 asm<=400 solves<=500 wall<=1800s.
Increment 2 only if increment 1 passes all gates. Commit only on PASS.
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
from scripts.validation import reduced_space_pdas_newton as pdn
from scripts.validation.case3_t1_direct_kdd_recovery import direct_active_set_qp
from scripts.validation.case3_t3_v8_half_increment import energy as v8_energy
sl=std.sl
START=time.monotonic(); WALL_MAX=1800.0; ASM_MAX=400; SOLVE_MAX=500; OUTER_MAX=100
V3_REL="results/validation/case3_f1852_forward_v3_state.npz"; V3_SHA="6382400F77291A5686AA529156A139E173EEE6BF694517B764F04DC2D9B99681"
MESH_REL="results/validation/case3_t2_f1852_receiver_mesh.json"; MESH_SHA="D68A4472C87DA20E5CEFEC76AECA028E0307A03E87FC0298E06B58AD6915EA0A"
FORBIDDEN=["84C10C8794B90FD082A618841C9F26925AF15FBAE509099107A417588BDE67AC","D595E63080C1999C7516F0B129D7D337DBD3DB6CFB4A126159C977B22D8AE972","EEBE7151892DF5411A42D8DA9C49A98A598D30DD66A22C51FADF897622D1ADBE"]
DONOR_DECK="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
TARGETS=[0.0505]
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
counters={"asm":0,"solves":0,"phase_iters":0,"outer":0}
class BudgetExhausted(RuntimeError): pass
class Blocked(RuntimeError): pass
def budget(tag):
    if time.monotonic()-START>WALL_MAX: raise BudgetExhausted("WALL "+tag)
    if counters["asm"]>=ASM_MAX: raise BudgetExhausted("ASM "+tag)
    if counters["solves"]>=SOLVE_MAX: raise BudgetExhausted("SOLVE "+tag)
    if counters["outer"]>=OUTER_MAX: raise BudgetExhausted("OUTER "+tag)
assert sha_file(os.path.join(REPO,V3_REL))==V3_SHA and sha_file(os.path.join(REPO,V3_REL)) not in FORBIDDEN
assert sha_file(os.path.join(REPO,MESH_REL))==MESH_SHA
zv=np.load(os.path.join(REPO,V3_REL))
u0,d0=zv["u"].copy(),zv["d"].copy()
hq0,ht0=zv["hq"].copy(),zv["ht"].copy()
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
def front_x(dd):
    coords=np.array([recv_nodes[int(n)] for n in nids2],dtype=float); xs=[]
    for conn in mod_r["q_conn"]:
        idx=np.asarray(conn)
        if float(np.max(dd[idx]))>=0.5: xs.append(float(np.mean(coords[idx,0])))
    for conn in mod_r["t_conn"]:
        idx=np.asarray(conn)
        if float(np.max(dd[idx]))>=0.5: xs.append(float(np.mean(coords[idx,0])))
    return max(xs) if xs else None
ev={"record":"FACTORIAL_F03","executor_model":"muse-ember-1.1","factors":{"A":"STAGGERED","B":"EQUILIBRATED_PREDICTOR","C":"ONE_FULL_INCREMENT"}}
history=[]; status="INIT"; last=None
try:
    # Mandatory preflight (<=4 asm): V3 reproduction under ORIGINAL V3-run floors (forward-start v2)
    _zf2=np.load(os.path.join(REPO,"results/validation/case3_f1852_forward_start_v2_state.npz"))
    assert sha_file(os.path.join(REPO,"results/validation/case3_f1852_forward_start_v2_state.npz"))=="3B9A1A9A0C353C19B17714B9F6383FD68C0B1A962D6AB399D33CD44CDF0602C1"
    budget("preflight_asm"); counters["asm"]+=1
    _Fp,_Jp,_Rup,_Rdlp,_phip=gf._assemble_monolithic(mod_r,u0.copy(),d0.copy(),zv["lam"].copy(),_zf2["lb"].copy(),_zf2["hq"].copy(),_zf2["ht"].copy(),free,pidx2,include_kdu=True)
    _rep=dict(cls(_Fp,_Rup,_Rdlp,_phip),rf2=rf2c(_Rup)); ev["preflight_reproduction"]=_rep
    print("preflight reproduction:",_rep)
    if not (_rep["mechanical_inf"]<=1e-10 and _rep["phase_stationarity_inf"]<=1e-6 and _rep["projection_inf"]<=1e-7):
        raise Blocked("PREFLIGHT_REPRO_FAIL %s"%_rep)
    lb_cur=d0.copy(); hq_cur,ht_cur=hq0.copy(),ht0.copy()
    u_acc,d_acc=u0.copy(),d0.copy()
    for inc_idx,target in enumerate(TARGETS):
        lower_p=lb_cur[pidx2].copy(); upper_p=np.ones(npd); fixed_p=np.abs(upper_p-lower_p)<=1e-14
        def asm(uu,dd,ll,lb_=lb_cur,hqf_=hq_cur,htf_=ht_cur):
            budget("asm_pre"); counters["asm"]+=1
            F,J,Ru,Rdlam,phi=gf._assemble_monolithic(mod_r,uu,dd,ll,lb_,hqf_,htf_,free,pidx2,include_kdu=True)
            if not np.all(np.isfinite(F)): raise Blocked("NONFINITE_F")
            return F,J,Ru,Rdlam,phi
        def kkt_lam(d_p,Rd_raw):
            lam=np.zeros(npd)
            at_lo=(~fixed_p)&(np.abs(d_p-lower_p)<=1e-14); at_ub=(~fixed_p)&(np.abs(d_p-upper_p)<=1e-14)
            lam[at_lo]=-np.maximum(Rd_raw[at_lo],0.0); lam[at_ub]=-np.minimum(Rd_raw[at_ub],0.0); lam[fixed_p]=-Rd_raw[fixed_p]
            return lam
        def enforce_prescribed(uu):
            for sname in ("N_UPPER_HOLE","N_RP"):
                for n in nsets_r.get(sname,[]):
                    if int(n) in ix2: uu[ix2[int(n)],1]=target
            for n in nsets_r.get("N_LOWER_HOLE",[]):
                if int(n) in ix2: uu[ix2[int(n)]]=0.0
            return uu
        # B1 predictor: prescribed u update, fixed d, mech equilibrate (<=3 Newton corrections, floors fixed)
        u_cur=enforce_prescribed(u_acc.copy()); d_cur=d_acc.copy()
        pred_ok=False
        for pi in range(3):
            Fp,Jp,Rup,Rdlp,phip=asm(u_cur,d_cur,np.zeros(len(nids2)))
            if float(np.max(np.abs(Rup[free])))<=1e-10: pred_ok=True; break
            budget("pred_solve"); du=spla.spsolve(Jp[:nf,:nf].tocsc(),-Rup[free]); counters["solves"]+=1
            if not np.all(np.isfinite(du)): break
            u_cur=u_cur.copy(); u_cur.ravel()[free]=u_cur.ravel()[free]+du; u_cur=enforce_prescribed(u_cur)
        Fp,Jp,Rup,Rdlp,phip=asm(u_cur,d_cur,np.zeros(len(nids2)))
        pred=dict(cls(Fp,Rup,Rdlp,phip),rf2=rf2c(Rup))
        history.append({"increment":inc_idx+1,"event":"predictor_equilibrated","target":target,**pred})
        print(f"inc{inc_idx+1} predictor:",pred)
        if not pred_ok and pred["mechanical_inf"]>1e-10:
            status="FAIL_PREDICTOR_MECH"; break
        # staggered sweeps
        inc_status="SWEEP_LIMIT"; lam_cur=np.zeros(len(nids2)); last_inc=None
        for sweep in range(1,1000):
            counters["outer"]+=1; budget("sweep")
            F,J,Ru,Rdlam,phi=asm(u_cur,d_cur,np.zeros(len(nids2)))
            cc0=cls(F,Ru,Rdlam,phi); qp_info=None
            if cc0["phase_stationarity_inf"]>1e-6 or cc0["mechanical_inf"]>1e-10:
                if cc0["phase_stationarity_inf"]>1e-6:
                    Kdd=J[nf:nf+npd,nf:nf+npd].tocsc(); cnt={"solves":0,"ls":0}
                    d_opt,qp_info=direct_active_set_qp(Kdd,Rdlam.copy(),d_cur[pidx2].copy(),lower_p,upper_p,fixed_p,30,cnt)
                    counters["phase_iters"]+=qp_info.get("iterations",0); counters["solves"]+=cnt.get("solves",0)
                    if counters["solves"]>SOLVE_MAX: raise BudgetExhausted("SOLVE in QP")
                    d_cand=d_cur.copy(); d_cand[pidx2]=d_opt
                    if float(np.min(d_cand[pidx2]-lower_p))<-1e-7:
                        inc_status="FAIL_IRREVERSIBILITY"; break
                    d_cur=d_cand
                    F,J,Ru,Rdlam,phi=asm(u_cur,d_cur,np.zeros(len(nids2)))
                if float(np.max(np.abs(Ru[free])))>1e-10:
                    budget("mech_solve"); du=spla.spsolve(J[:nf,:nf].tocsc(),-Ru[free]); counters["solves"]+=1
                    if not np.all(np.isfinite(du)): inc_status="FAIL_MECH_NONFINITE"; break
                    u_cur=u_cur.copy(); u_cur.ravel()[free]=u_cur.ravel()[free]+du; u_cur=enforce_prescribed(u_cur)
                    F,J,Ru,Rdlam,phi=asm(u_cur,d_cur,np.zeros(len(nids2)))
            lam_p=kkt_lam(d_cur[pidx2],Rdlam.copy()); lam_cur=np.zeros(len(nids2)); lam_cur[pidx2]=lam_p
            Ff,Jf,Ruf,Rdlamf,phif=asm(u_cur,d_cur,lam_cur)
            cc={"mechanical_inf":float(np.max(np.abs(Ruf[free]))) if nf else 0.0,
                "phase_stationarity_inf":float(np.max(np.abs(Rdlamf))) if npd else 0.0,
                "projection_inf":float(np.max(np.abs(phif))) if phif.size else 0.0}
            en=v8_energy(mod_r,u_cur,d_cur)
            rec={"increment":inc_idx+1,"sweep":sweep,**cc,"rf2":rf2c(Ruf),"min_d_minus_lb":float(np.min(d_cur[pidx2]-lower_p)),"max_d_minus_1":float(np.max(d_cur[pidx2]-upper_p)),"E_el":float(en.get("E_el_kNmm",float("nan"))),"E_fr":float(en.get("E_fr_kNmm",float("nan"))),"qp_kkt":(float(qp_info.get("kkt_residual_inf",-1)) if qp_info else None),"asm":counters["asm"],"solves":counters["solves"]}
            history.append(rec); last_inc=(u_cur.copy(),d_cur.copy(),lam_cur.copy(),dict(cc,rf2=rf2c(Ruf),target=target))
            ev["history"]=history; ev["counters"]=dict(counters)
            if cc["mechanical_inf"]<=1e-10 and cc["phase_stationarity_inf"]<=1e-6 and cc["projection_inf"]<=1e-7 and rec["min_d_minus_lb"]>=-1e-7 and rec["max_d_minus_1"]<=1e-7:
                inc_status="PASS"; break
        last=last_inc
        print(f"inc{inc_idx+1} status:",inc_status)
        if inc_status!="PASS":
            status="FAIL_INCREMENT_%d_%s"%(inc_idx+1,inc_status); break
        # commit increment: update floors for next increment
        u_acc,d_acc=u_cur.copy(),d_cur.copy()
        hq_new,ht_new=gf._update_h_trial(mod_r,u_acc,hq_cur,ht_cur)
        lb_cur=d_acc.copy(); hq_cur,ht_cur=hq_new,ht_new
        if inc_idx==0:
            history.append({"increment":1,"event":"accepted_intermediate","target":target})
        else:
            status="PASS"
    ev["status"]=status
    ev["terminal"]=(last[3] if last else None)
    ev["energy_terminal"]=v8_energy(mod_r,last[0],last[1]) if last else None
except BudgetExhausted as exc:
    status="FAIL_RESOURCE_LIMIT: %s"%exc; ev["status"]=status
    try: ev["terminal"]=last[3] if last else None
    except Exception: ev["terminal"]=None
except Blocked as exc:
    status="BLOCKED: %s"%exc; ev["status"]=status
ev["front_start_mm"]=front_x(d0); ev["front_final_mm"]=front_x(last[1]) if last else None
ev["history"]=history; ev["counters"]=counters; ev["elapsed_s"]=float(time.monotonic()-START)
ev["status"]=status
ev["state_label"]="ACCEPTED" if status=="PASS" else "NONCONVERGED_DIAGNOSTIC_ONLY"
if last is not None:
    out_npz=os.path.join(REPO,"results/validation/case3_f1852_factorial_f03_state.npz")
    tmp=out_npz+".tmp%d.npz"%os.getpid()
    # stored floors: if PASS both increments, lb/hq/ht = committed after inc2; else last increment floors (diagnostic)
    np.savez_compressed(tmp,u=last[0],d=last[1],lam=last[2],lb=lb_cur,hq=hq_cur,ht=ht_cur,all_nids=np.asarray(nids2),q_eids=np.asarray(mod_r["q_eids"]),t_eids=np.asarray(mod_r["t_eids"]))
    os.replace(tmp,out_npz); ev["state_npz"]="results/validation/case3_f1852_factorial_f03_state.npz"; ev["state_sha256"]=sha_file(out_npz)
out_json=os.path.join(REPO,"results/validation/case3_f1852_factorial_f03.json")
with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
print(json.dumps({"status":status,"terminal":ev.get("terminal"),"front_start":ev["front_start_mm"],"front_final":ev["front_final_mm"],"counters":counters,"state_sha256":ev.get("state_sha256"),"label":ev["state_label"]},indent=1)[:4500])
