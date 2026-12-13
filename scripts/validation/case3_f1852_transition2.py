# -*- coding: utf-8 -*-
"""CASE3_T2_F1852_GENUINE_ADAPTIVE_TRANSFER_V1 (HND-T2-F1852-20261213-001).

ONE meshgen + ONE transfer + ONE fixed-load re-equilibration (Python route).
Budgets: sweeps<=100, assemblies<=400, solves<=500, wall<=3600s, 0 PBS/Abaqus.
Stage0: history reconstruction check (max(hq0,psi+(u_T2)) vs stored hq1/ht1),
full BC audit. Stage1: F1852 conformal receiver mesh (damage envelope).
Stage2: GP history transfer (nearest donor GP, quad/tri separate).
Stage3: staggered re-equilibration at fixed u2 (V8 sweep body, guard vs
receiver lb floors, H floors fixed = transferred donor H1).
"""
from __future__ import division, print_function
import hashlib, json, os, sys, time
os.environ.setdefault("OPENBLAS_NUM_THREADS","1"); os.environ.setdefault("OMP_NUM_THREADS","1"); os.environ.setdefault("MKL_NUM_THREADS","1")
import numpy as np
import scipy.sparse.linalg as spla
from scipy.spatial import cKDTree
REPO=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
if REPO not in sys.path: sys.path.insert(0,REPO)
PKG=os.path.join(REPO,"models","pandey_kumar_mode1","312_method_c_case3_n2_n3_hpc","src")
if PKG not in sys.path: sys.path.insert(0,PKG)
import state_transfer_and_deck as std
from scripts.validation import probe_case3_stage_n2_physics as pr
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import reduced_space_pdas_newton as pdn
from scripts.validation.case3_t1_direct_kdd_recovery import direct_active_set_qp
from conformal_f1852_remesher import generate_f1852_conformal_receiver_mesh, evaluate_f1852_marking
sl=std.sl
START=time.monotonic(); WALL_MAX=3600.0; ASM_MAX=400; SWEEP_MAX=100; SOLVE_MAX=500
T2_REL="results/validation/case3_f1852_forward_v3_state.npz"; T2_SHA="6382400F77291A5686AA529156A139E173EEE6BF694517B764F04DC2D9B99681"
FORBIDDEN_SHA="84C10C8794B90FD082A618841C9F26925AF15FBAE509099107A417588BDE67AC"
RECV_REL="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
MESH1_REL="results/validation/case3_t2_f1852_receiver_mesh.json"; MESH1_SHA="D68A4472C87DA20E5CEFEC76AECA028E0307A03E87FC0298E06B58AD6915EA0A"
FWDSTART2_REL="results/validation/case3_f1852_forward_start_v2_state.npz"; FWDSTART2_SHA="3B9A1A9A0C353C19B17714B9F6383FD68C0B1A962D6AB399D33CD44CDF0602C1"
DONOR_RF2_REF=3.9048472084549446
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
counters={"asm":0,"solves":0,"phase_iters":0}
class BudgetExhausted(RuntimeError): pass
def budget(tag):
    if time.monotonic()-START>WALL_MAX: raise BudgetExhausted("WALL "+tag)
    if counters["asm"]>=ASM_MAX: raise BudgetExhausted("ASM "+tag)
    if counters["solves"]>=SOLVE_MAX: raise BudgetExhausted("SOLVE "+tag)
assert sha_file(os.path.join(REPO,T2_REL))==T2_SHA, "donor hash mismatch"
assert sha_file(os.path.join(REPO,T2_REL))!=FORBIDDEN_SHA
assert sha_file(os.path.join(REPO,MESH1_REL))==MESH1_SHA
assert sha_file(os.path.join(REPO,FWDSTART2_REL))==FWDSTART2_SHA
zt=np.load(os.path.join(REPO,T2_REL)); zfs=np.load(os.path.join(REPO,FWDSTART2_REL))
u_T2,d_T2,lam_T2=zt["u"].copy(),zt["d"].copy(),zt["lam"].copy()
# V3-run floors (for reproduction/history check) from previous forward-start; donor committed H = V3 stored hq/ht (updated at V3 terminal)
lb0,hq0,ht0=zfs["lb"].copy(),zfs["hq"].copy(),zfs["ht"].copy()
hq1,ht1=zt["hq"].copy(),zt["ht"].copy()
all_nids_T2=[int(x) for x in zt["all_nids"]]
_m1=json.load(open(os.path.join(REPO,MESH1_REL)))
donor_nodes={int(k):tuple(v) for k,v in _m1["nodes"].items()}
donor_quads={int(k):list(v) for k,v in _m1["quads"].items()}; donor_tris={int(k):list(v) for k,v in _m1["tris"].items()}
mr=sl.parse_case3_mesh_and_sets_from_inp(os.path.join(REPO,RECV_REL))
# recovered sets (must match V2/V3 recovery: 26/24/1) via midpoint inheritance
_C2N={}
for _nid,_xy in donor_nodes.items(): _C2N[(round(float(_xy[0]),9),round(float(_xy[1]),9))]=int(_nid)
def _recover(sname):
    members=set(int(n) for n in mr["nsets"].get(sname,[]) if int(n) in donor_nodes)
    changed=True
    while changed:
        changed=False; mem=sorted(members)
        for c in [n for n in donor_nodes if n not in members]:
            cx,cy=float(donor_nodes[c][0]),float(donor_nodes[c][1]); found=False
            for a in mem:
                ax,ay=float(donor_nodes[a][0]),float(donor_nodes[a][1])
                b=_C2N.get((round(2*cx-ax,9),round(2*cy-ay,9)))
                if b is not None and b in members and b!=a: found=True; break
            if found: members.add(c); changed=True
    return sorted(members)
nsets0={}
for _s in ("N_LOWER_HOLE","N_UPPER_HOLE"): nsets0[_s]=_recover(_s)
nsets0["N_RP"]=[int(n) for n in mr["nsets"].get("N_RP",[]) if int(n) in donor_nodes]
for _s,_labs in mr["nsets"].items():
    if _s not in nsets0: nsets0[_s]=[int(n) for n in _labs if int(n) in donor_nodes]
equations0=mr.get("equations")
print("recovered donor sets:",{k:len(v) for k,v in nsets0.items() if k in ("N_LOWER_HOLE","N_UPPER_HOLE","N_RP")})
print("donor mesh nodes",len(donor_nodes),"quads",len(donor_quads),"tris",len(donor_tris),"nsets",list(nsets0.keys()))
mod_d=pr.build_sparse_model(donor_nodes,donor_quads,donor_tris,nsets0,pr.PROPS_MAT)
# arrays in mod_r ordering vs NPZ ordering: NPZ all_nids should equal mod all_nids
nids_d=[int(x) for x in mod_d["all_nids"]]
print("nids match NPZ:", nids_d==all_nids_T2, len(nids_d), len(all_nids_T2))
# Stage0a history reconstruction: max(h0, psi+(u_T2)) vs stored hq1/ht1
hq_rec,ht_rec=gf._update_h_trial(mod_d,u_T2,hq0,ht0)
hist_check={"hq_max_abs_diff":float(np.max(np.abs(hq_rec-hq1))),"ht_max_abs_diff":float(np.max(np.abs(ht_rec-ht1))),
            "hq_rms_diff":float(np.sqrt(np.mean((hq_rec-hq1)**2))),"ht_rms_diff":float(np.sqrt(np.mean((ht_rec-ht1)**2)))}
print("history reconstruction:",hist_check)
# Stage0b BC audit (full sets)
ix_d=mod_d["nid_to_idx"]
def set_stats(name):
    idx=[ix_d[int(n)] for n in nsets0.get(name,[]) if int(n) in ix_d]
    if not idx: return {"n":0}
    u2v=u_T2[idx,1]; u1v=u_T2[idx,0]
    return {"n":len(idx),"u1_min":float(u1v.min()),"u1_max":float(u1v.max()),"u2_min":float(u2v.min()),"u2_max":float(u2v.max()),"u2_unique_rounded10":sorted(set(np.round(u2v,10).tolist()))[:5]}
bc={s:set_stats(s) for s in ("N_LOWER_HOLE","N_UPPER_HOLE","N_RP")}
print("BC audit:",json.dumps(bc)[:1200])
# donor dicts by nid
d_by_nid={int(n):float(d_T2[i]) for i,n in enumerate(all_nids_T2)}
u_by_nid={int(n):(float(u_T2[i,0]),float(u_T2[i,1])) for i,n in enumerate(all_nids_T2)}
lb_by_nid={int(n):float(lb0[i]) for i,n in enumerate(all_nids_T2)}
# for transfer lb we want committed T2 damage as floor for receiver? Engine lb transfer: use d_T2 as lb (recommitted) per reviewer Stage2 (mapped committed damage lower bound = donor T2 d)
lb_committed_by_nid={int(n):float(d_T2[i]) for i,n in enumerate(all_nids_T2)}
ind0=evaluate_f1852_marking(donor_nodes,donor_quads,donor_tris,d_by_nid,l0_mm=0.285,h_bg_mm=2.0)
print("F1852 indicator:",ind0["signal"],"selected:",ind0["selected_driver"],"marked:",len(ind0["marked_elements"]))
# Stage1 meshgen (ONE run)
res=generate_f1852_conformal_receiver_mesh(donor_nodes,donor_quads,donor_tris,d_by_nid,donor_u_by_nid=u_by_nid,donor_lb_by_nid=lb_committed_by_nid,nsets=nsets0,equations=equations0,l0_mm=0.285,h_bg_mm=2.0,max_levels=2)
recv_nodes,recv_quads,recv_tris=res["nodes"],res["quads"],res["tris"]
print("receiver elems:",len(recv_quads)+len(recv_tris),"vs donor",len(donor_quads)+len(donor_tris),"quality:",res["quality_summary"],"core_h_max:",res["core_h_max_mm"])
# Stage2 GP history transfer: donor GP coords + H (hq1/ht1 recomputed-verified values use stored hq1/ht1)
def quad_gp_coords(nodes,conn):
    pts=np.array([nodes[n] for n in conn],dtype=float); g=1/np.sqrt(3); out=[]
    for xi,eta in ((-g,-g),(g,-g),(g,g),(-g,g)):
        N=np.array([0.25*(1-xi)*(1-eta),0.25*(1+xi)*(1-eta),0.25*(1+xi)*(1+eta),0.25*(1-xi)*(1+eta)])
        out.append(N@pts)
    return out
def tri_gp_coords(nodes,conn):
    pts=np.array([nodes[n] for n in conn],dtype=float); return [np.mean(pts,axis=0)]
donor_gp=[]; donor_H=[]; donor_gp_isquad=[]
qids_sorted=sorted(donor_quads.keys()); tids_sorted=sorted(donor_tris.keys())
# NPZ hq rows order = q_eids order; map eid->row
qpos={int(e):i for i,e in enumerate(zt["q_eids"])}; tpos={int(e):i for i,e in enumerate(zt["t_eids"])}
for eid in qids_sorted:
    if eid not in qpos: continue
    for gi,xy in enumerate(quad_gp_coords(donor_nodes,donor_quads[eid])):
        donor_gp.append(xy); donor_H.append(float(hq1[qpos[eid],gi])); donor_gp_isquad.append(True)
for eid in tids_sorted:
    if eid not in tpos: continue
    for xy in tri_gp_coords(donor_nodes,donor_tris[eid]):
        donor_gp.append(xy); donor_H.append(float(ht1[tpos[eid]])); donor_gp_isquad.append(False)
donor_gp=np.array(donor_gp); donor_H=np.array(donor_H)
tree=cKDTree(donor_gp)
def receiver_H(quads,tris):
    hq_r={}; ht_r={}
    for eid,conn in quads.items():
        vals=[]
        for xy in quad_gp_coords(recv_nodes,conn):
            dist,j=tree.query(xy); vals.append(float(donor_H[j]))
        hq_r[eid]=vals
    for eid,conn in tris.items():
        xy=tri_gp_coords(recv_nodes,conn)[0]; dist,j=tree.query(xy); ht_r[eid]=float(donor_H[j])
    return hq_r,ht_r
hq_r_dict,ht_r_dict=receiver_H(recv_quads,recv_tris)
# Build receiver model + state arrays in mod_r2 ordering
mod_r2=pr.build_sparse_model(recv_nodes,recv_quads,recv_tris,res["nsets"],pr.PROPS_MAT)
nids2,ix2,pidx2=mod_r2["all_nids"],mod_r2["nid_to_idx"],mod_r2["phase_idx"]
fixedset2=set()
for s in ("N_LOWER_HOLE","N_UPPER_HOLE","N_RP"):
    for n in res["nsets"].get(s,[]):
        if int(n) in ix2: fixedset2.update((2*ix2[int(n)],2*ix2[int(n)]+1))
free2=np.array([k for k in range(2*len(nids2)) if k not in fixedset2],dtype=np.int64)
nf2=len(free2); npd2=len(pidx2)
uh_idx2=[ix2[int(n)] for n in res["nsets"].get("N_UPPER_HOLE",[]) if int(n) in ix2]
u_recv=np.zeros((len(nids2),2)); d_recv=np.zeros(len(nids2)); lb_recv=np.zeros(len(nids2))
for i,n in enumerate(nids2):
    n=int(n)
    if n in res["u_by_nid"]: u_recv[i]=res["u_by_nid"][n]
    if n in res["d_by_nid"]: d_recv[i]=res["d_by_nid"][n]
    if n in res["lb_by_nid"]: lb_recv[i]=res["lb_by_nid"][n]
# enforce prescribed u2 exactly = donor median upper u2 on upper/RP sets
target_u2=float(np.median([u_T2[ix_d[int(n)],1] for n in nsets0.get("N_UPPER_HOLE",[]) if int(n) in ix_d])) if nsets0.get("N_UPPER_HOLE") else 0.05
for sname in ("N_UPPER_HOLE","N_RP"):
    for n in res["nsets"].get(sname,[]):
        if int(n) in ix2: u_recv[ix2[int(n)],1]=target_u2
for n in res["nsets"].get("N_LOWER_HOLE",[]):
    if int(n) in ix2: u_recv[ix2[int(n)]]=0.0
# receiver H arrays in mod_r2 GP order (q_eids/t_eids order of receiver model)
hq_recv=np.zeros((len(mod_r2["q_eids"]),4)); ht_recv=np.zeros(len(mod_r2["t_eids"]))
for i,eid in enumerate(mod_r2["q_eids"]):
    if int(eid) in hq_r_dict: hq_recv[i]=hq_r_dict[int(eid)]
for i,eid in enumerate(mod_r2["t_eids"]):
    if int(eid) in ht_r_dict: ht_recv[i]=ht_r_dict[int(eid)]
def assemble(uu,dd,ll):
    budget("assemble"); counters["asm"]+=1
    return gf._assemble_monolithic(mod_r2,uu,dd,ll,lb_recv,hq_recv,ht_recv,free2,pidx2,include_kdu=True)
def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx2))
def cls(F,Ru,Rdlam,phi): return pdn.classify_coupled_residual(F,Ru,Rdlam,phi,free2)
lam_recv=np.zeros(len(nids2))
F,J,Ru,Rdlam,phi=assemble(u_recv,d_recv,lam_recv)
init_recv=dict(cls(F,Ru,Rdlam,phi),rf2=rf2c(Ru))
print("receiver initial:",init_recv)
lower_p=lb_recv[pidx2].copy(); upper_p=np.ones(npd2); fixed_p=np.abs(upper_p-lower_p)<=1e-14
def kkt_lam(d_p,Rd_raw):
    lam=np.zeros(npd2)
    at_lo=(~fixed_p)&(np.abs(d_p-lower_p)<=1e-14); at_ub=(~fixed_p)&(np.abs(d_p-upper_p)<=1e-14)
    lam[at_lo]=-np.maximum(Rd_raw[at_lo],0.0); lam[at_ub]=-np.minimum(Rd_raw[at_ub],0.0); lam[fixed_p]=-Rd_raw[fixed_p]
    return lam
u_cur,d_cur=u_recv.copy(),d_recv.copy()
sweeps=[]; status="SWEEP_LIMIT"; last=None
try:
    for sweep in range(1,SWEEP_MAX+1):
        budget("sweep%d"%sweep)
        F,J,Ru,Rdlam,phi=assemble(u_cur,d_cur,np.zeros(len(nids2)))
        cc0=cls(F,Ru,Rdlam,phi)
        if cc0["phase_stationarity_inf"]>1e-6 or cc0["mechanical_inf"]>1e-10:
            if cc0["phase_stationarity_inf"]>1e-6:
                Kdd=J[nf2:nf2+npd2,nf2:nf2+npd2].tocsc()
                cnt={"solves":0,"ls":0}
                d_opt,info=direct_active_set_qp(Kdd,Rdlam.copy(),d_cur[pidx2].copy(),lower_p,upper_p,fixed_p,30,cnt)
                counters["phase_iters"]+=info["iterations"]; counters["solves"]+=cnt.get("solves",0)
                if counters["solves"]>SOLVE_MAX: raise BudgetExhausted("SOLVE in QP")
                d_cand=d_cur.copy(); d_cand[pidx2]=d_opt
                if float(np.min(d_cand[pidx2]-lower_p))<-1e-7:
                    status="FAIL_IRREVERSIBILITY_VS_LB"; break
                d_cur=d_cand
                F,J,Ru,Rdlam,phi=assemble(u_cur,d_cur,np.zeros(len(nids2)))
            if float(np.max(np.abs(Ru[free2])))>1e-10:
                budget("mech_solve")
                du=spla.spsolve(J[:nf2,:nf2].tocsc(),-Ru[free2]); counters["solves"]+=1
                if not np.all(np.isfinite(du)): status="FAIL_MECH_NONFINITE"; break
                u_cur=u_cur.copy(); u_cur.ravel()[free2]=u_cur.ravel()[free2]+du
                # re-enforce prescribed
                for sname in ("N_UPPER_HOLE","N_RP"):
                    for n in res["nsets"].get(sname,[]):
                        if int(n) in ix2: u_cur[ix2[int(n)],1]=target_u2
                F,J,Ru,Rdlam,phi=assemble(u_cur,d_cur,np.zeros(len(nids2)))
        lam_p=kkt_lam(d_cur[pidx2],Rdlam.copy())
        lam_cur=np.zeros(len(nids2)); lam_cur[pidx2]=lam_p
        Ff,Jf,Ruf,Rdlamf,phif=assemble(u_cur,d_cur,lam_cur)
        cc={"mechanical_inf":float(np.max(np.abs(Ruf[free2]))) if nf2 else 0.0,
            "phase_stationarity_inf":float(np.max(np.abs(Rdlamf))) if npd2 else 0.0,
            "projection_inf":float(np.max(np.abs(phif))) if phif.size else 0.0}
        cc["combined_inf"]=max(cc.values())
        rec={"sweep":sweep,**cc,"rf2":rf2c(Ruf)}
        sweeps.append(rec); last=(u_cur.copy(),d_cur.copy(),lam_cur.copy(),dict(cc,rf2=rf2c(Ruf)))
        if cc["mechanical_inf"]<=1e-10 and cc["phase_stationarity_inf"]<=1e-6 and cc["projection_inf"]<=1e-7:
            status="PASS"; break
except BudgetExhausted as exc:
    status="FAIL_RESOURCE_LIMIT: %s"%exc
ev={"record":"F1852_TRANSITION2","executor_model":"muse-ember-1.1","status":status,
    "history_reconstruction":hist_check,"bc_audit":bc,"f1852_signal":ind0["signal"],
    "mesh":{"donor_elems":len(donor_quads)+len(donor_tris),"receiver_elems":len(recv_quads)+len(recv_tris),
            "receiver_quads":len(recv_quads),"receiver_tris":len(recv_tris),"quality":res["quality_summary"],
            "core_h_max_mm":res["core_h_max_mm"],"pass_records":res["pass_records"]},
    "receiver_initial":init_recv,"target_u2_mm":target_u2,"sweeps":sweeps,
    "terminal":last[3] if last else None,"counters":counters,"elapsed_s":float(time.monotonic()-START),
    "force_ref_kN":3.9048472084549446,
    "force_err_pct_final":((last[3]["rf2"]/3.9048472084549446-1)*100 if last else None)}
if last is not None:
    ev["force_err_pct_initial"]=(init_recv["rf2"]/3.9048472084549446-1)*100
    out_npz=os.path.join(REPO,"results/validation/case3_f1852_transition2_receiver_state.npz")
    tmp=out_npz+".tmp%d.npz"%os.getpid()
    np.savez_compressed(tmp,u=last[0],d=last[1],lam=last[2],lb=lb_recv,hq=hq_recv,ht=ht_recv,all_nids=np.asarray(nids2),q_eids=np.asarray(mod_r2["q_eids"]),t_eids=np.asarray(mod_r2["t_eids"]))
    os.replace(tmp,out_npz); ev["state_npz"]="results/validation/case3_f1852_transition2_receiver_state.npz"; ev["state_sha256"]=sha_file(out_npz)
    # receiver mesh file for inspection
    mesh_out=os.path.join(REPO,"results/validation/case3_f1852_transition2_receiver_mesh.json")
    with open(mesh_out,"w") as fh:
        json.dump({"nodes":{str(k):list(v) for k,v in recv_nodes.items()},"quads":{str(k):list(v) for k,v in recv_quads.items()},"tris":{str(k):list(v) for k,v in recv_tris.items()}},fh)
    ev["mesh_json_sha256"]=sha_file(mesh_out)
out_json=os.path.join(REPO,"results/validation/case3_f1852_transition2.json")
with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
print(json.dumps({"status":status,"receiver_initial":init_recv,"terminal":ev["terminal"],"mesh":ev["mesh"],"force_err_pct_initial":ev.get("force_err_pct_initial"),"force_err_pct_final":ev.get("force_err_pct_final"),"counters":counters,"elapsed_s":ev["elapsed_s"],"state_sha256":ev.get("state_sha256")},indent=1)[:4500])
