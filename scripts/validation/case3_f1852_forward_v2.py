# -*- coding: utf-8 -*-
"""CASE3_F1852_BOUNDARY_RECONCILIATION_AND_CORRECTED_FORWARD_00505_V2.

Recover receiver BC sets by remesher inheritance rule reproduced
geometrically: donor set labels known; new midpoint nodes inherit set iff
both edge endpoints in set. Equivalently: receiver nodes lying on the
donor boundary curves (hole circles / edges) that are midpoints of donor
boundary edges. Implementation: (1) donor labels for original nids;
(2) for new nids, check all receiver elements edges: if node is midpoint
of an edge whose endpoints (original or recursively new) are in set...
Simpler exact route: re-run the SAME conformal refinement node generation
logic is forbidden (no new meshgen). Instead: new nid is on boundary iff
its coordinates lie on donor boundary segments AND it is collinear
midpoint of two receiver nodes both in the set (recursive closure).
Verify by reproduction gate: receiver state must reproduce mech<=1e-10,
phase<=1e-6, RF2 within 1e-6 rel of 3.8879276459581447. If gate fails,
STOP (do not advance).
Front metric fixed: q_conn/t_conn are zero-based indices into mod arrays.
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
sl=std.sl
START=time.monotonic(); WALL_MAX=3600.0; ASM_MAX=400; PREFLIGHT_ASM_MAX=12; SWEEP_MAX=100; SOLVE_MAX=500
STATE_REL="results/validation/case3_t2_f1852_receiver_state.npz"; STATE_SHA="DB3145C55565A6734FAD96F6531F4BBB74A37E2184AE1D001D86438254FE396B"
MESH_REL="results/validation/case3_t2_f1852_receiver_mesh.json"; MESH_SHA="D68A4472C87DA20E5CEFEC76AECA028E0307A03E87FC0298E06B58AD6915EA0A"
DONOR_DECK="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
RF2_REF=3.8879276459581447; U2_TARGET=0.0505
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
zr=np.load(os.path.join(REPO,STATE_REL))
u_r,d_r,lam_r=zr["u"].copy(),zr["d"].copy(),zr["lam"].copy()
lb_map,hq_map,ht_map=zr["lb"].copy(),zr["hq"].copy(),zr["ht"].copy()
nids_r=[int(x) for x in zr["all_nids"]]
mesh=json.load(open(os.path.join(REPO,MESH_REL)))
recv_nodes={int(k):tuple(v) for k,v in mesh["nodes"].items()}
recv_quads={int(k):list(v) for k,v in mesh["quads"].items()}
recv_tris={int(k):list(v) for k,v in mesh["tris"].items()}
mr_donor=sl.parse_case3_mesh_and_sets_from_inp(os.path.join(REPO,DONOR_DECK))
donor_nodes_set=set(recv_nodes.keys())
# --- Recover sets via midpoint inheritance closure ---
# Build receiver edge list (undirected pairs of node labels)
edges=set()
for conn in list(recv_quads.values())+list(recv_tris.values()):
    m=len(conn)
    for i in range(m):
        a,b=int(conn[i]),int(conn[(i+1)%m]); edges.add((min(a,b),max(a,b)))
def recover_set(sname):
    members=set(int(n) for n in mr_donor["nsets"].get(sname,[]))
    changed=True
    while changed:
        changed=False
        for (a,b) in edges:
            if a in members and b in members: continue
            # find midpoint node of edge (a,b) if exists in receiver mesh
            # candidate: node c with coords = midpoint(a,b)
            xa,ya=recv_nodes[a]; xb,yb=recv_nodes[b]; mx,my=0.5*(xa+xb),0.5*(ya+yb)
            # midpoint node label: search via coord match (build once outside - here linear via dict cache)
            c=COORD2NID.get((round(mx,12),round(my,12)))
            if c is not None and c not in members:
                # c is midpoint of (a,b): if both endpoints in set, c inherits; if exactly the pair (a,b) are its parents.
                # Only add if a,b are the edge endpoints AND c midpoint of that edge AND edge is a receiver edge whose midpoint node exists but is NOT itself an endpoint... 
                # Inheritance rule: c added iff BOTH parents in set. Parents are edge endpoints (a,b).
                if a in members and b in members:
                    members.add(c); changed=True
                # also case: c is endpoint pair member via other edge handled in other iterations
            # Symmetric: if c in members is false but a is midpoint of (c,b)... handled when iterating edge (c,b) if that edge exists in receiver mesh (it does after refinement)
        # second closure direction: for each non-member node c that is midpoint of ANY receiver edge (x,y) with both in set
        for (a,b) in edges:
            xa,ya=recv_nodes[a]; xb,yb=recv_nodes[b]; mx,my=0.5*(xa+xb),0.5*(ya+yb)
            c=COORD2NID.get((round(mx,12),round(my,12)))
            if c is not None and a in members and b in members and c not in members:
                # ensure c lies strictly between (not equal a or b)
                if c!=a and c!=b:
                    members.add(c); changed=True
    return sorted(members)
COORD2NID={}
for nid,xy in recv_nodes.items():
    COORD2NID[(round(float(xy[0]),12),round(float(xy[1]),12))]=int(nid)
nsets_r={}
for sname in ("N_LOWER_HOLE","N_UPPER_HOLE","N_RP"):
    rec=recover_set(sname) if sname!="N_RP" else [int(n) for n in mr_donor["nsets"].get("N_RP",[]) if int(n) in recv_nodes]
    nsets_r[sname]=rec
    print("recovered",sname,"donor",len(mr_donor["nsets"].get(sname,[])),"receiver",len(rec))
# other donor sets keep intersection
for sname,labels in mr_donor["nsets"].items():
    if sname not in nsets_r: nsets_r[sname]=[int(n) for n in labels if int(n) in recv_nodes]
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
def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
def cls(F,Ru,Rdlam,phi): return pdn.classify_coupled_residual(F,Ru,Rdlam,phi,free)
# forward-start floors
hq_upd,ht_upd=gf._update_h_trial(mod_r,u_r,hq_map,ht_map)
lb_fwd=d_r.copy()
fwd_npz=os.path.join(REPO,"results/validation/case3_f1852_forward_start_v2_state.npz")
tmp=fwd_npz+".tmp%d.npz"%os.getpid()
np.savez_compressed(tmp,u=u_r,d=d_r,lam=lam_r,lb=lb_fwd,hq=hq_upd,ht=ht_upd,all_nids=np.asarray(nids2),q_eids=np.asarray(mod_r["q_eids"]),t_eids=np.asarray(mod_r["t_eids"]))
os.replace(tmp,fwd_npz); fwd_sha=sha_file(fwd_npz)
print("forward-start V2 sha:",fwd_sha)
preflight_asm=[0]
def assemble(uu,dd,ll,count_preflight=False):
    budget("assemble"); counters["asm"]+=1
    if count_preflight:
        preflight_asm[0]+=1
        if preflight_asm[0]>PREFLIGHT_ASM_MAX: raise PreflightFail("PREFLIGHT_ASM_EXCEEDED")
    return gf._assemble_monolithic(mod_r,uu,dd,ll,lb_fwd,hq_upd,ht_upd,free,pidx2,include_kdu=True)
ev={"record":"F1852_FORWARD_V2","executor_model":"muse-ember-1.1","recovered_sets":{k:len(v) for k,v in nsets_r.items() if k in ("N_LOWER_HOLE","N_UPPER_HOLE","N_RP")},"forward_start_sha256":fwd_sha}
status="INIT"
try:
    # HARD preflight reproduction with ORIGINAL mapped floors (receiver terminal was computed with lb_map/hq_map)
    F,J,Ru,Rdlam,phi=gf._assemble_monolithic(mod_r,u_r,d_r,lam_r,lb_map,hq_map,ht_map,free,pidx2,include_kdu=True)
    counters["asm"]+=1; preflight_asm[0]+=1
    rep=dict(cls(F,Ru,Rdlam,phi),rf2=rf2c(Ru))
    ev["reproduction_original_floors"]=rep
    print("reproduction:",rep)
    if not (rep["mechanical_inf"]<=1e-10 and rep["phase_stationarity_inf"]<=1e-6):
        raise PreflightFail("REPRODUCTION_RESIDUAL_GATE_FAIL mech=%g phase=%g"%(rep["mechanical_inf"],rep["phase_stationarity_inf"]))
    if abs(rep["rf2"]/RF2_REF-1)>1e-6:
        raise PreflightFail("REPRODUCTION_FORCE_GATE_FAIL rf2=%r ref=%r"%(rep["rf2"],RF2_REF))
    lower_p=lb_fwd[pidx2].copy(); upper_p=np.ones(npd2); fixed_p=np.abs(upper_p-lower_p)<=1e-14
    def kkt_lam(d_p,Rd_raw):
        lam=np.zeros(npd2)
        at_lo=(~fixed_p)&(np.abs(d_p-lower_p)<=1e-14); at_ub=(~fixed_p)&(np.abs(d_p-upper_p)<=1e-14)
        lam[at_lo]=-np.maximum(Rd_raw[at_lo],0.0); lam[at_ub]=-np.minimum(Rd_raw[at_ub],0.0); lam[fixed_p]=-Rd_raw[fixed_p]
        return lam
    u_cur=u_r.copy(); d_cur=d_r.copy()
    for sname in ("N_UPPER_HOLE","N_RP"):
        for n in nsets_r.get(sname,[]):
            if int(n) in ix2: u_cur[ix2[int(n)],1]=U2_TARGET
    for n in nsets_r.get("N_LOWER_HOLE",[]):
        if int(n) in ix2: u_cur[ix2[int(n)]]=0.0
    sweeps=[]; status="SWEEP_LIMIT"; last=None
    for sweep in range(1,SWEEP_MAX+1):
        budget("sweep%d"%sweep)
        F,J,Ru,Rdlam,phi=assemble(u_cur,d_cur,np.zeros(len(nids2)))
        cc0=cls(F,Ru,Rdlam,phi)
        if cc0["phase_stationarity_inf"]>1e-6 or cc0["mechanical_inf"]>1e-10:
            if cc0["phase_stationarity_inf"]>1e-6:
                Kdd=J[nf:nf+npd2,nf:nf+npd2].tocsc()
                cnt={"solves":0,"ls":0}
                d_opt,info=direct_active_set_qp(Kdd,Rdlam.copy(),d_cur[pidx2].copy(),lower_p,upper_p,fixed_p,30,cnt)
                counters["phase_iters"]+=info["iterations"]; counters["solves"]+=cnt.get("solves",0)
                if counters["solves"]>SOLVE_MAX: raise BudgetExhausted("SOLVE in QP")
                d_cand=d_cur.copy(); d_cand[pidx2]=d_opt
                if float(np.min(d_cand[pidx2]-lower_p))<-1e-7:
                    status="FAIL_IRREVERSIBILITY_VS_LB"; break
                d_cur=d_cand
                F,J,Ru,Rdlam,phi=assemble(u_cur,d_cur,np.zeros(len(nids2)))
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
                F,J,Ru,Rdlam,phi=assemble(u_cur,d_cur,np.zeros(len(nids2)))
        lam_p=kkt_lam(d_cur[pidx2],Rdlam.copy())
        lam_cur=np.zeros(len(nids2)); lam_cur[pidx2]=lam_p
        Ff,Jf,Ruf,Rdlamf,phif=assemble(u_cur,d_cur,lam_cur)
        cc={"mechanical_inf":float(np.max(np.abs(Ruf[free]))) if nf else 0.0,
            "phase_stationarity_inf":float(np.max(np.abs(Rdlamf))) if npd2 else 0.0,
            "projection_inf":float(np.max(np.abs(phif))) if phif.size else 0.0}
        cc["combined_inf"]=max(cc.values())
        rec={"sweep":sweep,**cc,"rf2":rf2c(Ruf),"min_d_minus_lb":float(np.min(d_cur[pidx2]-lower_p))}
        sweeps.append(rec); last=(u_cur.copy(),d_cur.copy(),lam_cur.copy(),dict(cc,rf2=rf2c(Ruf)))
        if cc["mechanical_inf"]<=1e-10 and cc["phase_stationarity_inf"]<=1e-6 and cc["projection_inf"]<=1e-7:
            status="PASS"; break
    ev["sweeps"]=sweeps; ev["status"]=status; ev["terminal"]=last[3] if last else None
except PreflightFail as exc:
    status="PREFLIGHT_FAIL: %s"%exc; ev["status"]=status; ev["terminal"]=None
except BudgetExhausted as exc:
    status="FAIL_RESOURCE_LIMIT: %s"%exc; ev["status"]=status
# crack front FIXED: q_conn/t_conn zero-based indices
def front_x(dd):
    # mod node coords in index order
    coords=np.array([recv_nodes[int(n)] for n in nids2],dtype=float)
    xs=[]
    for conn in mod_r["q_conn"]:
        idx=np.asarray(conn)
        if float(np.max(dd[idx]))>=0.5: xs.append(float(np.mean(coords[idx,0])))
    for conn in mod_r["t_conn"]:
        idx=np.asarray(conn)
        if float(np.max(dd[idx]))>=0.5: xs.append(float(np.mean(coords[idx,0])))
    return max(xs) if xs else None
ev["front_start_mm"]=front_x(d_r)
ev["front_final_mm"]=front_x(last[1]) if (ev.get("terminal") and 'last' in dir()) else None
try:
    ev["front_final_mm"]=front_x(last[1])
except Exception:
    ev["front_final_mm"]=None
ev["counters"]=counters; ev["preflight_assemblies"]=preflight_asm[0]; ev["elapsed_s"]=float(time.monotonic()-START); ev["target_u2_mm"]=U2_TARGET
if ev.get("terminal"):
    out_npz=os.path.join(REPO,"results/validation/case3_f1852_forward_v2_state.npz")
    tmp2=out_npz+".tmp%d.npz"%os.getpid()
    hq_f,ht_f=gf._update_h_trial(mod_r,last[0],hq_upd,ht_upd)
    np.savez_compressed(tmp2,u=last[0],d=last[1],lam=last[2],lb=lb_fwd,hq=hq_f,ht=ht_f,all_nids=np.asarray(nids2),q_eids=np.asarray(mod_r["q_eids"]),t_eids=np.asarray(mod_r["t_eids"]))
    os.replace(tmp2,out_npz); ev["state_npz"]="results/validation/case3_f1852_forward_v2_state.npz"; ev["state_sha256"]=sha_file(out_npz)
out_json=os.path.join(REPO,"results/validation/case3_f1852_forward_v2.json")
with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
print(json.dumps({"status":status,"reproduction":ev.get("reproduction_original_floors"),"terminal":ev.get("terminal"),"front_start":ev["front_start_mm"],"front_final":ev["front_final_mm"],"counters":counters,"preflight_asm":preflight_asm[0],"state_sha256":ev.get("state_sha256")},indent=1)[:4500])
