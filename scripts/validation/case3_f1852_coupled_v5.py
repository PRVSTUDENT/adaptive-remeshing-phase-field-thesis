# -*- coding: utf-8 -*-
"""CASE3_F1852_V3_COUPLED_FORWARD_00505_V5 (HND-F1852-T2NOADAPT-20261213-001).

Stage1 donor qualification (fail-closed): hashes, original-floor reproduction,
updated-floor audit, history preservation (V3 stored H vs reconstruction),
energies. Stage2: coupled reduced-PDAS Newton iterations: direction via
reduced_kkt_solve_full (sparse_direct, schur=False) on assembled blocks at
current state; feasible alpha; Armijo on merit 0.5||F||^2 with directional
slope; <=50 outer, <=8 resolves/dir, <=12 LS/dir. Budgets: asm<=400
(incl preflight<=24), solves<=500 prospective, wall<=3600s. 0 PBS/meshgen.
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
from scripts.validation.case3_t3_v8_half_increment import energy as v8_energy
sl=std.sl
START=time.monotonic(); WALL_MAX=3600.0; ASM_MAX=400; SOLVE_MAX=500; OUTER_MAX=50; RESOLVE_MAX=8; LS_MAX=12
C_ARM=1e-4
V3_REL="results/validation/case3_f1852_forward_v3_state.npz"; V3_SHA="6382400F77291A5686AA529156A139E173EEE6BF694517B764F04DC2D9B99681"
MESH_REL="results/validation/case3_t2_f1852_receiver_mesh.json"; MESH_SHA="D68A4472C87DA20E5CEFEC76AECA028E0307A03E87FC0298E06B58AD6915EA0A"
FWD2_REL="results/validation/case3_f1852_forward_start_v2_state.npz"; FWD2_SHA="3B9A1A9A0C353C19B17714B9F6383FD68C0B1A962D6AB399D33CD44CDF0602C1"
FWD4_REL="results/validation/case3_f1852_forward_start_v4_state.npz"; FWD4_SHA="2B706B2AA9671CC0C57F4ABE11A480C2DFB7B46DF6543B27DC786F8E4C6C61B3"
FORBIDDEN_SHA="84C10C8794B90FD082A618841C9F26925AF15FBAE509099107A417588BDE67AC"
DONOR_DECK="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
RF2_REF=3.9048472084549446; U2_TARGET=0.0505
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
counters={"asm":0,"solves":0,"resolves":0,"trials":0}
class BudgetExhausted(RuntimeError): pass
class Blocked(RuntimeError): pass
def budget(tag):
    if time.monotonic()-START>WALL_MAX: raise BudgetExhausted("WALL "+tag)
    if counters["asm"]>=ASM_MAX: raise BudgetExhausted("ASM "+tag)
    if counters["solves"]>=SOLVE_MAX: raise BudgetExhausted("SOLVE "+tag)
assert sha_file(os.path.join(REPO,V3_REL))==V3_SHA and sha_file(os.path.join(REPO,V3_REL))!=FORBIDDEN_SHA
assert sha_file(os.path.join(REPO,MESH_REL))==MESH_SHA
assert sha_file(os.path.join(REPO,FWD2_REL))==FWD2_SHA
assert sha_file(os.path.join(REPO,FWD4_REL))==FWD4_SHA
zv=np.load(os.path.join(REPO,V3_REL)); zf2=np.load(os.path.join(REPO,FWD2_REL)); zf4=np.load(os.path.join(REPO,FWD4_REL))
u_v3,d_v3,lam_v3=zv["u"].copy(),zv["d"].copy(),zv["lam"].copy()
lb2,hq2,ht2=zf2["lb"].copy(),zf2["hq"].copy(),zf2["ht"].copy()          # V3-run floors
hq_v3,ht_v3=zv["hq"].copy(),zv["ht"].copy()                              # updated at V3 terminal (stored in V3 npz hq/ht)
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
def asm_with(lb,hqf,htf,uu,dd,ll):
    budget("asm_pre"); counters["asm"]+=1
    F,J,Ru,Rdlam,phi=gf._assemble_monolithic(mod_r,uu,dd,ll,lb,hqf,htf,free,pidx2,include_kdu=True)
    if not np.all(np.isfinite(F)): raise Blocked("NONFINITE_F")
    return F,J,Ru,Rdlam,phi
ev={"record":"F1852_COUPLED_FORWARD_V5","executor_model":"muse-ember-1.1","target_u2_mm":U2_TARGET}
history=[]; status="INIT"; last=None
try:
    # --- Stage1 qualification (fail-closed) ---
    F,J,Ru,Rdlam,phi=asm_with(lb2,hq2,ht2,u_v3,d_v3,lam_v3)
    rep=dict(cls(F,Ru,Rdlam,phi),rf2=rf2c(Ru)); ev["reproduction_original"]=rep
    if not (rep["mechanical_inf"]<=1e-10 and rep["phase_stationarity_inf"]<=1e-6 and rep["projection_inf"]<=1e-7 and abs(rep["rf2"]/RF2_REF-1)<=1e-6):
        raise Blocked("DONOR_REPRO_FAIL %s"%rep)
    # history preservation: stored V3 H vs reconstruction max(hq2,psi+(u_v3))
    hq_rec,ht_rec=gf._update_h_trial(mod_r,u_v3,hq2,ht2)
    hist={"hq_max_diff":float(np.max(np.abs(hq_rec-hq_v3))),"ht_max_diff":float(np.max(np.abs(ht_rec-ht_v3))),
          "hq_min_diff_vs_floor":float(np.min(hq_v3-hq2)),"ht_min_diff_vs_floor":float(np.min(ht_v3-ht2))}
    ev["history_check"]=hist
    if hist["hq_max_diff"]>1e-12 or hist["ht_max_diff"]>1e-12:
        raise Blocked("HISTORY_RECONSTRUCTION_MISMATCH %s"%hist)
    en_start=v8_energy(mod_r,u_v3,d_v3); ev["energy_start"]=en_start
    # V5 floors: lb:=d_v3, H:=hq_v3/ht_v3 (updated committed)
    lb_fwd=d_v3.copy(); hq_fwd,ht_fwd=hq_v3.copy(),ht_v3.copy()
    # compare with V4 forward-start floors (zf4 lb/hq/ht were built from V3 terminal too in V4 run? zf4 is V4 start built by V4 driver from V3)
    ev["floor_diff_vs_v4start"]={"lb_max":float(np.max(np.abs(lb_fwd-zf4["lb"]))) if "lb" in zf4.files else None}
    lower_p=lb_fwd[pidx2].copy(); upper_p=np.ones(npd); fixed_p=np.abs(upper_p-lower_p)<=1e-14
    def kkt_lam(d_p,Rd_raw):
        lam=np.zeros(npd)
        at_lo=(~fixed_p)&(np.abs(d_p-lower_p)<=1e-14); at_ub=(~fixed_p)&(np.abs(d_p-upper_p)<=1e-14)
        lam[at_lo]=-np.maximum(Rd_raw[at_lo],0.0); lam[at_ub]=-np.minimum(Rd_raw[at_ub],0.0); lam[fixed_p]=-Rd_raw[fixed_p]
        return lam
    # updated-floor audit at unchanged load (consistent lam)
    F0,J0,Ru0,Rd0,phi0=asm_with(lb_fwd,hq_fwd,ht_fwd,u_v3,d_v3,np.zeros(len(nids2)))
    lam_p0=kkt_lam(d_v3[pidx2],Rd0.copy()); lam0f=np.zeros(len(nids2)); lam0f[pidx2]=lam_p0
    F0b,J0b,Ru0b,Rd0b,phi0b=asm_with(lb_fwd,hq_fwd,ht_fwd,u_v3,d_v3,lam0f)
    aud=dict(cls(F0b,Ru0b,Rd0b,phi0b),rf2=rf2c(Ru0b)); ev["forward_start_audit"]=aud
    if not (aud["mechanical_inf"]<=1e-10 and aud["phase_stationarity_inf"]<=1e-6):
        raise Blocked("FORWARD_START_AUDIT_FAIL %s"%aud)
    print("qualification PASS. repro:",rep,"audit:",aud,"hist:",hist)
    # --- Stage3 coupled forward ---
    u_cur=u_v3.copy(); d_cur=d_v3.copy(); lam_cur=lam0f.copy()
    for sname in ("N_UPPER_HOLE","N_RP"):
        for n in nsets_r.get(sname,[]):
            if int(n) in ix2: u_cur[ix2[int(n)],1]=U2_TARGET
    for n in nsets_r.get("N_LOWER_HOLE",[]):
        if int(n) in ix2: u_cur[ix2[int(n)]]=0.0
    F,J,Ru,Rdlam,phi=asm_with(lb_fwd,hq_fwd,ht_fwd,u_cur,d_cur,lam_cur)
    cur=dict(cls(F,Ru,Rdlam,phi),rf2=rf2c(Ru),merit=0.5*float(np.dot(F,F)))
    history.append({"iter":0,"event":"predictor_applied",**{k:cur[k] for k in ("mechanical_inf","phase_stationarity_inf","projection_inf","rf2","merit")}})
    status="OUTER_LIMIT"
    for it in range(1,OUTER_MAX+1):
        if cur["mechanical_inf"]<=1e-10 and cur["phase_stationarity_inf"]<=1e-6 and cur["projection_inf"]<=1e-7:
            status="PASS"; break
        budget("outer%d"%it)
        Kuu=J[:nf,:nf].tocsr(); Kud=J[:nf,nf:nf+npd].tocsr(); Kdu=J[nf:nf+npd,:nf].tocsr(); Kdd=J[nf:nf+npd,nf:nf+npd].tocsr()
        lam_p=lam_cur[pidx2].copy(); Rd_raw=Rdlam-lam_p
        z_vec=d_cur[pidx2]+lam_p
        active_idx=pdn.initial_active_membership(z_vec,lower_p,upper_p,fixed_p)
        active_idx=np.union1d(active_idx,np.flatnonzero(fixed_p))
        def solve_reduced(active):
            dd_A=pdn.prescribed_damage_increments(d_cur[pidx2],lower_p,upper_p,
                np.isin(np.arange(npd),active)&(np.abs(d_cur[pidx2]-lower_p)<=1e-14)&(~fixed_p),
                np.isin(np.arange(npd),active)&(np.abs(d_cur[pidx2]-upper_p)<=1e-14)&(~fixed_p),fixed_p)
            budget("solve_pre"); counters["solves"]+=1
            return pdn.reduced_kkt_solve_full(Kuu,Kud,Kdu,Kdd,Ru[free],Rd_raw,lam_p,active,dd_A,sparse_direct=True,schur=False)
        du,dd_full,dlam,diag=solve_reduced(active_idx); counters["resolves"]+=1; nres=1
        while nres<RESOLVE_MAX:
            d_new=d_cur[pidx2]+dd_full; cand=pdn.initial_active_membership(d_new+(lam_p+dlam),lower_p,upper_p,fixed_p)
            cand=np.union1d(cand,np.flatnonzero(fixed_p))
            if np.array_equal(np.sort(cand),np.sort(active_idx)): break
            active_idx=cand
            du,dd_full,dlam,diag=solve_reduced(active_idx); counters["resolves"]+=1; nres+=1
        if not (np.all(np.isfinite(du)) and np.all(np.isfinite(dd_full)) and np.all(np.isfinite(dlam))):
            status="BLOCKED_NONFINITE_DIRECTION"; break
        amax=1.0
        neg=dd_full<0; pos=dd_full>0
        if np.any(neg): amax=min(amax,float(np.min((lower_p[neg]-d_cur[pidx2][neg])/dd_full[neg])))
        if np.any(pos): amax=min(amax,float(np.min((upper_p[pos]-d_cur[pidx2][pos])/dd_full[pos])))
        amax=max(0.0,min(1.0,amax))
        p_full=np.concatenate([du,dd_full,dlam]); slope=float(np.dot(F,J@p_full))
        if amax<=0:
            history.append({"iter":it,"event":"amax_zero","slope":slope}); status="FAIL_AMAX_ZERO"; break
        if slope>=0:
            history.append({"iter":it,"event":"slope_reject","slope":slope}); status="FAIL_NON_DESCENT"; break
        accepted=False; alpha=amax
        for trial in range(LS_MAX):
            budget("ls_pre"); counters["trials"]+=1
            u_try=u_cur.copy(); u_try.ravel()[free]=u_try.ravel()[free]+alpha*du
            d_try=d_cur.copy(); d_try[pidx2]=d_cur[pidx2]+alpha*dd_full
            lam_try=np.zeros(len(nids2)); lam_try[pidx2]=lam_p+alpha*dlam
            if not (np.all(np.isfinite(u_try)) and np.all(np.isfinite(d_try))): alpha*=0.5; continue
            Ftr,Jtr,Rutr,Rdltr,phitr=asm_with(lb_fwd,hq_fwd,ht_fwd,u_try,d_try,lam_try)
            evtr=dict(cls(Ftr,Rutr,Rdltr,phitr),rf2=rf2c(Rutr),merit=0.5*float(np.dot(Ftr,Ftr)))
            if evtr["merit"] <= cur["merit"] + C_ARM*alpha*slope and evtr["merit"] < cur["merit"]:
                history.append({"iter":it,"event":"accept","trial":trial+1,"alpha":alpha,"slope":slope,"resolves":nres,"berr_eta":float(diag.get("backward_error_eta",float("nan"))),**{k:evtr[k] for k in ("mechanical_inf","phase_stationarity_inf","projection_inf","rf2","merit")},"du_inf":float(np.max(np.abs(alpha*du))),"dd_inf":float(np.max(np.abs(alpha*dd_full)))})
                u_cur,d_cur,lam_cur=u_try,d_try,lam_try; F,J,Ru,Rdlam,phi=Ftr,Jtr,Rutr,Rdltr,phitr; cur=evtr; accepted=True; break
            else:
                history.append({"iter":it,"event":"reject_armijo","trial":trial+1,"alpha":alpha,"merit_try":evtr["merit"],"phase_try":evtr["phase_stationarity_inf"]})
                alpha*=0.5
                if alpha<=0: break
        last=(u_cur.copy(),d_cur.copy(),lam_cur.copy(),dict(cur))
        ev["history"]=history; ev["counters"]=dict(counters); ev["status"]=status if accepted else status
        # persist intermediate (labeled in status history; final persist below)
        if not accepted:
            if status in ("INIT","OUTER_LIMIT"): status="FAIL_NO_ADMISSIBLE_DESCENT"
            break
        if cur["mechanical_inf"]<=1e-10 and cur["phase_stationarity_inf"]<=1e-6 and cur["projection_inf"]<=1e-7:
            status="PASS"; break
    else:
        status="OUTER_LIMIT" if status=="INIT" else status
    if status=="INIT": status="OUTER_LIMIT"
    ev["status"]=status; ev["terminal"]={k:cur[k] for k in ("mechanical_inf","phase_stationarity_inf","projection_inf","rf2","merit")}
    ev["energy_terminal"]=v8_energy(mod_r,u_cur,d_cur)
    last=(u_cur.copy(),d_cur.copy(),lam_cur.copy(),dict(cur))
except BudgetExhausted as exc:
    status="FAIL_RESOURCE_LIMIT: %s"%exc; ev["status"]=status
except Blocked as exc:
    status="BLOCKED: %s"%exc; ev["status"]=status
    try: ev["terminal"]={k:cur[k] for k in ("mechanical_inf","phase_stationarity_inf","projection_inf","rf2","merit")}
    except Exception: ev["terminal"]=None
def front_x(dd):
    coords=np.array([recv_nodes[int(n)] for n in nids2],dtype=float); xs=[]
    for conn in mod_r["q_conn"]:
        idx=np.asarray(conn)
        if float(np.max(dd[idx]))>=0.5: xs.append(float(np.mean(coords[idx,0])))
    for conn in mod_r["t_conn"]:
        idx=np.asarray(conn)
        if float(np.max(dd[idx]))>=0.5: xs.append(float(np.mean(coords[idx,0])))
    return max(xs) if xs else None
ev["front_start_mm"]=front_x(d_v3); ev["front_final_mm"]=front_x(last[1]) if last else None
ev["history"]=history; ev["counters"]=counters; ev["elapsed_s"]=float(time.monotonic()-START)
if last is not None:
    out_npz=os.path.join(REPO,"results/validation/case3_f1852_coupled_v5_state.npz")
    tmp=out_npz+".tmp%d.npz"%os.getpid()
    hq_f,ht_f=gf._update_h_trial(mod_r,last[0],hq_fwd,ht_fwd)
    np.savez_compressed(tmp,u=last[0],d=last[1],lam=last[2],lb=lb_fwd,hq=hq_f,ht=ht_f,all_nids=np.asarray(nids2),q_eids=np.asarray(mod_r["q_eids"]),t_eids=np.asarray(mod_r["t_eids"]))
    os.replace(tmp,out_npz); ev["state_npz"]="results/validation/case3_f1852_coupled_v5_state.npz"; ev["state_sha256"]=sha_file(out_npz)
    ev["state_label"]="ACCEPTED" if status=="PASS" else "NONCONVERGED_DIAGNOSTIC_ONLY"
out_json=os.path.join(REPO,"results/validation/case3_f1852_coupled_v5.json")
with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
print(json.dumps({"status":status,"terminal":ev.get("terminal"),"front_start":ev["front_start_mm"],"front_final":ev["front_final_mm"],"counters":counters,"state_sha256":ev.get("state_sha256"),"state_label":ev.get("state_label")},indent=1)[:4000])
