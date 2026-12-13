# -*- coding: utf-8 -*-
"""CASE3_F1852_FORWARD_HALF_INCREMENT_005025_V3 (HND-F1852-FWDV2-20261213-001).

Identical mesh/sets/floors as V2; target 0.05025. Per-sweep records appended
and persisted even on budget exhaustion (last state labeled NONCONVERGED).
QP info (kkt_residual_inf etc.) recorded per call. Preflight: hashes +
original-floor reproduction + forward-start audit (updated floors at 0.05).
Budgets prospective: asm<=400 solves<=500 sweeps<=100 wall<=3600s.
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
START=time.monotonic(); WALL_MAX=3600.0; ASM_MAX=400; SWEEP_MAX=100; SOLVE_MAX=500
STATE_REL="results/validation/case3_t2_f1852_receiver_state.npz"; STATE_SHA="DB3145C55565A6734FAD96F6531F4BBB74A37E2184AE1D001D86438254FE396B"
MESH_REL="results/validation/case3_t2_f1852_receiver_mesh.json"; MESH_SHA="D68A4472C87DA20E5CEFEC76AECA028E0307A03E87FC0298E06B58AD6915EA0A"
V3STATE_REL="results/validation/case3_f1852_forward_v3_state.npz"; V3STATE_SHA="6382400F77291A5686AA529156A139E173EEE6BF694517B764F04DC2D9B99681"
FWDSTART_REL="results/validation/case3_f1852_forward_start_v2_state.npz"; FWDSTART_SHA="3B9A1A9A0C353C19B17714B9F6383FD68C0B1A962D6AB399D33CD44CDF0602C1"
DONOR_DECK="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
RF2_REF=3.9048472084549446; U2_TARGET=0.0505
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
counters={"asm":0,"solves":0,"phase_iters":0}
class BudgetExhausted(RuntimeError): pass
class PreflightFail(RuntimeError): pass
def budget(tag):
    if time.monotonic()-START>WALL_MAX: raise BudgetExhausted("WALL "+tag)
    if counters["asm"]>=ASM_MAX: raise BudgetExhausted("ASM "+tag)
    if counters["solves"]>=SOLVE_MAX: raise BudgetExhausted("SOLVE "+tag)
assert sha_file(os.path.join(REPO,STATE_REL))==STATE_SHA
assert sha_file(os.path.join(REPO,MESH_REL))==MESH_SHA
assert sha_file(os.path.join(REPO,FWDSTART_REL))==FWDSTART_SHA
assert sha_file(os.path.join(REPO,V3STATE_REL))==V3STATE_SHA
zr=np.load(os.path.join(REPO,V3STATE_REL)); zf=np.load(os.path.join(REPO,FWDSTART_REL))
u_r,d_r,lam_r=zr["u"].copy(),zr["d"].copy(),zr["lam"].copy()
lb_map,hq_map,ht_map=zf["lb"].copy(),zf["hq"].copy(),zf["ht"].copy()  # V3-run floors = previous forward-start
nids_r=[int(x) for x in zr["all_nids"]]
# V4 forward floors rebuilt below after model build (lb:=V3 terminal d, H updated)
lb_fwd=None; hq_upd=None; ht_upd=None
mesh=json.load(open(os.path.join(REPO,MESH_REL)))
recv_nodes={int(k):tuple(v) for k,v in mesh["nodes"].items()}
recv_quads={int(k):list(v) for k,v in mesh["quads"].items()}; recv_tris={int(k):list(v) for k,v in mesh["tris"].items()}
mr_donor=sl.parse_case3_mesh_and_sets_from_inp(os.path.join(REPO,DONOR_DECK))
COORD2NID={}
for nid,xy in recv_nodes.items(): COORD2NID[(round(float(xy[0]),9),round(float(xy[1]),9))]=int(nid)
def recover_set(sname):
    members=set(int(n) for n in mr_donor["nsets"].get(sname,[]) if int(n) in recv_nodes)
    changed=True
    while changed:
        changed=False; mem=sorted(members)
        for c in [n for n in recv_nodes if n not in members]:
            cx,cy=float(recv_nodes[c][0]),float(recv_nodes[c][1]); found=False
            for a in mem:
                ax,ay=float(recv_nodes[a][0]),float(recv_nodes[a][1])
                b=COORD2NID.get((round(2*cx-ax,9),round(2*cy-ay,9)))
                if b is not None and b in members and b!=a: found=True; break
            if found: members.add(c); changed=True
    return sorted(members)
nsets_r={}
for sname in ("N_LOWER_HOLE","N_UPPER_HOLE"):
    nsets_r[sname]=recover_set(sname)
nsets_r["N_RP"]=[int(n) for n in mr_donor["nsets"].get("N_RP",[]) if int(n) in recv_nodes]
for sname,labels in mr_donor["nsets"].items():
    if sname not in nsets_r: nsets_r[sname]=[int(n) for n in labels if int(n) in recv_nodes]
print("recovered:",{k:len(v) for k,v in nsets_r.items() if k in ("N_LOWER_HOLE","N_UPPER_HOLE","N_RP")})
mod_r=pr.build_sparse_model(recv_nodes,recv_quads,recv_tris,nsets_r,pr.PROPS_MAT)
nids2,ix2,pidx2=mod_r["all_nids"],mod_r["nid_to_idx"],mod_r["phase_idx"]
assert [int(x) for x in nids2]==nids_r
fixedset=set()
for s in ("N_LOWER_HOLE","N_UPPER_HOLE","N_RP"):
    for n in nsets_r.get(s,[]):
        if int(n) in ix2: fixedset.update((2*ix2[int(n)],2*ix2[int(n)]+1))
free=np.array([k for k in range(2*len(nids2)) if k not in fixedset],dtype=np.int64)
nf=len(free); npd2=len(pidx2)
uh_idx=[ix2[int(n)] for n in nsets_r.get("N_UPPER_HOLE",[]) if int(n) in ix2]
lb_fwd=d_r.copy()
hq_upd,ht_upd=gf._update_h_trial(mod_r,u_r,hq_map,ht_map)
_fwd4_npz=os.path.join(REPO,"results/validation/case3_f1852_forward_start_v4_state.npz")
_tmp4=_fwd4_npz+".tmp%d.npz"%os.getpid()
np.savez_compressed(_tmp4,u=u_r,d=d_r,lam=lam_r,lb=lb_fwd,hq=hq_upd,ht=ht_upd,all_nids=np.asarray(nids2),q_eids=np.asarray(mod_r["q_eids"]),t_eids=np.asarray(mod_r["t_eids"]))
os.replace(_tmp4,_fwd4_npz)
print("forward-start V4 sha:",sha_file(_fwd4_npz))
def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
def cls(F,Ru,Rdlam,phi): return pdn.classify_coupled_residual(F,Ru,Rdlam,phi,free)
def asm_fwd(uu,dd,ll):
    budget("asm_pre"); counters["asm"]+=1
    return gf._assemble_monolithic(mod_r,uu,dd,ll,lb_fwd,hq_upd,ht_upd,free,pidx2,include_kdu=True)
lower_p=lb_fwd[pidx2].copy(); upper_p=np.ones(npd2); fixed_p=np.abs(upper_p-lower_p)<=1e-14
def kkt_lam(d_p,Rd_raw):
    lam=np.zeros(npd2)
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
ev={"record":"F1852_FORWARD_SECOND_HALF_V4","executor_model":"muse-ember-1.1","recovered_sets":{k:len(v) for k,v in nsets_r.items() if k in ("N_LOWER_HOLE","N_UPPER_HOLE","N_RP")},"target_u2_mm":U2_TARGET}
sweeps=[]; status="INIT"; last=None
def persist_partial():
    ev["sweeps"]=list(sweeps); ev["counters"]=dict(counters); ev["status"]=status
    ev["terminal"]=last[3] if last else None
    ev["front_start_mm"]=front_x(d_r); ev["front_final_mm"]=front_x(last[1]) if last else None
    ev["elapsed_s"]=float(time.monotonic()-START)
    out_json=os.path.join(REPO,"results/validation/case3_f1852_forward_v4.json")
    with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
    if last is not None:
        out_npz=os.path.join(REPO,"results/validation/case3_f1852_forward_v4_state.npz")
        tmp=out_npz+".tmp%d.npz"%os.getpid()
        hq_f,ht_f=gf._update_h_trial(mod_r,last[0],hq_upd,ht_upd)
        np.savez_compressed(tmp,u=last[0],d=last[1],lam=last[2],lb=lb_fwd,hq=hq_f,ht=ht_f,all_nids=np.asarray(nids2),q_eids=np.asarray(mod_r["q_eids"]),t_eids=np.asarray(mod_r["t_eids"]))
        os.replace(tmp,out_npz); ev["state_npz"]="results/validation/case3_f1852_forward_v4_state.npz"; ev["state_sha256"]=sha_file(out_npz)
        with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
try:
    # preflight 1: original-floor reproduction
    budget("preflight_asm"); counters["asm"]+=1
    F,J,Ru,Rdlam,phi=gf._assemble_monolithic(mod_r,u_r,d_r,lam_r,lb_map,hq_map,ht_map,free,pidx2,include_kdu=True)
    rep=dict(cls(F,Ru,Rdlam,phi),rf2=rf2c(Ru)); ev["reproduction_original"]=rep
    if not (rep["mechanical_inf"]<=1e-10 and rep["phase_stationarity_inf"]<=1e-6 and abs(rep["rf2"]/RF2_REF-1)<=1e-6):
        raise PreflightFail("REPRO_FAIL %s"%rep)
    # preflight 2: forward-start audit at 0.05 with updated floors + consistent lam
    Fs,Js,Rus,Rdls,phis=asm_fwd(u_r,d_r,lam_r)
    lam_p0=kkt_lam(d_r[pidx2],(Rdls-lam_r[pidx2]).copy())
    lam0f=np.zeros(len(nids2)); lam0f[pidx2]=lam_p0
    Fs2,Js2,Rus2,Rdls2,phis2=asm_fwd(u_r,d_r,lam0f)
    aud=dict(cls(Fs2,Rus2,Rdls2,phis2),rf2=rf2c(Rus2)); ev["forward_start_audit"]=aud
    print("preflight repro:",rep); print("forward-start audit:",aud)
    if not (aud["mechanical_inf"]<=1e-10 and aud["phase_stationarity_inf"]<=1e-6):
        raise PreflightFail("FORWARD_START_AUDIT_FAIL %s"%aud)
    u_cur=u_r.copy(); d_cur=d_r.copy(); lam_cur=lam_r.copy()
    for sname in ("N_UPPER_HOLE","N_RP"):
        for n in nsets_r.get(sname,[]):
            if int(n) in ix2: u_cur[ix2[int(n)],1]=U2_TARGET
    for n in nsets_r.get("N_LOWER_HOLE",[]):
        if int(n) in ix2: u_cur[ix2[int(n)]]=0.0
    u_prev=u_cur.copy(); d_prev=d_cur.copy()
    status="SWEEP_LIMIT"
    for sweep in range(1,SWEEP_MAX+1):
        budget("sweep%d"%sweep)
        F,J,Ru,Rdlam,phi=asm_fwd(u_cur,d_cur,np.zeros(len(nids2)))
        cc0=cls(F,Ru,Rdlam,phi); qp_info=None
        if cc0["phase_stationarity_inf"]>1e-6 or cc0["mechanical_inf"]>1e-10:
            if cc0["phase_stationarity_inf"]>1e-6:
                Kdd=J[nf:nf+npd2,nf:nf+npd2].tocsc(); cnt={"solves":0,"ls":0}
                d_opt,qp_info=direct_active_set_qp(Kdd,Rdlam.copy(),d_cur[pidx2].copy(),lower_p,upper_p,fixed_p,30,cnt)
                counters["phase_iters"]+=qp_info.get("iterations",0); counters["solves"]+=cnt.get("solves",0)
                if counters["solves"]>SOLVE_MAX: raise BudgetExhausted("SOLVE in QP")
                d_cand=d_cur.copy(); d_cand[pidx2]=d_opt
                if float(np.min(d_cand[pidx2]-lower_p))<-1e-7:
                    status="FAIL_IRREVERSIBILITY_VS_LB"; sweeps.append({"sweep":sweep,"event":"stop_irrev"}); last=(u_cur.copy(),d_cur.copy(),lam_cur.copy(),dict(cc0,rf2=rf2c(Ru))); break
                d_cur=d_cand
                F,J,Ru,Rdlam,phi=asm_fwd(u_cur,d_cur,np.zeros(len(nids2)))
            if float(np.max(np.abs(Ru[free])))>1e-10:
                budget("mech_solve")
                du=spla.spsolve(J[:nf,:nf].tocsc(),-Ru[free]); counters["solves"]+=1
                if not np.all(np.isfinite(du)): status="FAIL_MECH_NONFINITE"; break
                u_cur=u_cur.copy(); u_cur.ravel()[free]=u_cur.ravel()[free]+du
                for sname in ("N_UPPER_HOLE","N_RP"):
                    for n in nsets_r.get(sname,[]):
                        if int(n) in ix2: u_cur[ix2[int(n)],1]=U2_TARGET
                for n in nsets_r.get("N_LOWER_HOLE",[]):
                    if int(n) in ix2: u_cur[ix2[int(n)]]=0.0
                F,J,Ru,Rdlam,phi=asm_fwd(u_cur,d_cur,np.zeros(len(nids2)))
        lam_p=kkt_lam(d_cur[pidx2],Rdlam.copy()); lam_cur=np.zeros(len(nids2)); lam_cur[pidx2]=lam_p
        Ff,Jf,Ruf,Rdlamf,phif=asm_fwd(u_cur,d_cur,lam_cur)
        cc={"mechanical_inf":float(np.max(np.abs(Ruf[free]))) if nf else 0.0,
            "phase_stationarity_inf":float(np.max(np.abs(Rdlamf))) if npd2 else 0.0,
            "projection_inf":float(np.max(np.abs(phif))) if phif.size else 0.0}
        en=v8_energy(mod_r,u_cur,d_cur)
        rec={"sweep":sweep,**cc,"rf2":rf2c(Ruf),"raw_phase_zero_lam":float(np.max(np.abs(Rdlam))) if npd2 else 0.0,
             "min_d_minus_lb":float(np.min(d_cur[pidx2]-lower_p)),"max_d_minus_1":float(np.max(d_cur[pidx2]-upper_p)),
             "qp":({"kkt_residual_inf":float(qp_info.get("kkt_residual_inf",-1)),"iterations":int(qp_info.get("iterations",-1)),"raw_grad_inf":float(qp_info.get("raw_grad_inf",-1))} if qp_info else None),
             "du_inf":float(np.max(np.abs(u_cur-u_prev))) if sweep>1 else 0.0,"dd_inf":float(np.max(np.abs(d_cur-d_prev))),
             "E_el":float(en.get("E_el_kNmm",float("nan"))),"E_fr":float(en.get("E_fr_kNmm",float("nan"))),
             "asm":counters["asm"],"solves":counters["solves"]}
        sweeps.append(rec); u_prev=u_cur.copy(); d_prev=d_cur.copy()
        last=(u_cur.copy(),d_cur.copy(),lam_cur.copy(),dict(cc,rf2=rf2c(Ruf)))
        persist_partial()
        if cc["mechanical_inf"]<=1e-10 and cc["phase_stationarity_inf"]<=1e-6 and cc["projection_inf"]<=1e-7 and rec["min_d_minus_lb"]>=-1e-7 and rec["max_d_minus_1"]<=1e-7:
            status="PASS"; break
except PreflightFail as exc:
    status="PREFLIGHT_FAIL: %s"%exc
except BudgetExhausted as exc:
    status="FAIL_RESOURCE_LIMIT: %s"%exc
persist_partial()
ev["status"]=status
print(json.dumps({"status":status,"reproduction":ev.get("reproduction_original"),"terminal":ev.get("terminal"),"front_start":ev.get("front_start_mm"),"front_final":ev.get("front_final_mm"),"counters":ev.get("counters"),"nsweeps":len(sweeps),"state_sha256":ev.get("state_sha256")},indent=1)[:4500])
