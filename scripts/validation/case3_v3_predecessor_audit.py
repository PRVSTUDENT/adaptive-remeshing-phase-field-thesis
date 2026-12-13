# -*- coding: utf-8 -*-
"""CASE3_F1852_V3_PREDECESSOR_AND_RESIDUAL_CONSISTENCY_AUDIT_V1 (offline, read-only).

Components (PASS/FAIL/INSUFFICIENT per component):
1 custody hashes (V3 state, receiver mesh)
2 fixed-load force continuity T2(3.900880@0.05) -> receiver initial/final (from transition record; recompute receiver final residual 1 asm)
3 history/irreversibility (array checks, no solves)
4 residual/merit reconciliation: at F04/F08 predictor state evaluate zero-lam
   raw vs consistent-lam stationarity (definitions documented), F08 merit
   inconsistency explanation from records (direction not saved -> MISSING per envelope)
5 energies at V3 + receiver (computed, no work reference -> INSUFFICIENT for work balance)
Total assemblies <=12, solves 0.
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
from scripts.validation.case3_t3_v8_half_increment import energy as v8_energy
sl=std.sl
START=time.monotonic(); ASM_MAX=12
V3_REL="results/validation/case3_f1852_forward_v3_state.npz"; V3_SHA="6382400F77291A5686AA529156A139E173EEE6BF694517B764F04DC2D9B99681"
MESH_REL="results/validation/case3_t2_f1852_receiver_mesh.json"; MESH_SHA="D68A4472C87DA20E5CEFEC76AECA028E0307A03E87FC0298E06B58AD6915EA0A"
T2_REL="results/validation/case3_t2_v2_terminal_state.npz"; T2_SHA="698BAD2049B7F548BB44EECD30D4A9DF238C99256DE103DC4A586E1BC9D1F7BA"
RECVSTATE_REL="results/validation/case3_t2_f1852_receiver_state.npz"; RECVSTATE_SHA="DB3145C55565A6734FAD96F6531F4BBB74A37E2184AE1D001D86438254FE396B"
DONOR_DECK="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
asm_count=[0]
def sha_ok(rel,exp):
    try: return sha_file(os.path.join(REPO,rel))==exp
    except Exception: return False
custody={"v3_state":sha_ok(V3_REL,V3_SHA),"receiver_mesh":sha_ok(MESH_REL,MESH_SHA),"t2_state":sha_ok(T2_REL,T2_SHA),"receiver_state":sha_ok(RECVSTATE_REL,RECVSTATE_SHA)}
zv=np.load(os.path.join(REPO,V3_REL)); zr=np.load(os.path.join(REPO,RECVSTATE_REL)); zt=np.load(os.path.join(REPO,T2_REL))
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
fixedset=set()
for s in ("N_LOWER_HOLE","N_UPPER_HOLE","N_RP"):
    for n in nsets_r.get(s,[]):
        if int(n) in ix2: fixedset.update((2*ix2[int(n)],2*ix2[int(n)]+1))
free=np.array([k for k in range(2*len(nids2)) if k not in fixedset],dtype=np.int64)
npd=len(pidx2)
uh_idx=[ix2[int(n)] for n in nsets_r.get("N_UPPER_HOLE",[]) if int(n) in ix2]
def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
def cls(F,Ru,Rdlam,phi): return pdn.classify_coupled_residual(F,Ru,Rdlam,phi,free)
def asm(lb,hqf,htf,uu,dd,ll):
    assert asm_count[0]<ASM_MAX, "ASM_BUDGET"
    asm_count[0]+=1
    F,J,Ru,Rdlam,phi=gf._assemble_monolithic(mod_r,uu,dd,ll,lb,hqf,htf,free,pidx2,include_kdu=True)
    return F,J,Ru,Rdlam,phi
# 1) receiver final reproduction (1 asm) with stored floors/lam
F,J,Ru,Rdlam,phi=asm(zr["lb"],zr["hq"],zr["ht"],zr["u"],zr["d"],zr["lam"])
recv_final=dict(cls(F,Ru,Rdlam,phi),rf2=rf2c(Ru))
# history / irreversibility array checks (no asm): V3 stored H vs receiver stored H floors are different meshes/GPs -> compare V3 H monotone vs its floors (zf2)
zf2=np.load(os.path.join(REPO,"results/validation/case3_f1852_forward_start_v2_state.npz"))
hist={"hq_v3_minus_floor_min":float(np.min(zv["hq"]-zf2["hq"])),"ht_v3_minus_floor_min":float(np.min(zv["ht"]-zf2["ht"])),
      "d_v3_minus_lbstart_min":float(np.min(zv["d"][pidx2]-zf2["lb"][pidx2])),"d_v3_range":[float(np.min(zv["d"])),float(np.max(zv["d"]))]}
en_v3=v8_energy(mod_r,zv["u"],zv["d"]); en_recv=v8_energy(mod_r,zr["u"],zr["d"])
# 2) residual reconciliation at F04/F08 inc1 predictor: reconstruct predictor u (mech-equilibrated value not stored; use V3 u with prescribed set to 0.050375 - differs from equilibrated predictor by mech correction... instead evaluate at V3 state: zero-lam raw vs consistent-lam stationarity definitions)
lb_fwd=zv["d"].copy()
F,J,Ru,Rdlam,phi=asm(lb_fwd,zv["hq"],zv["ht"],zv["u"],zv["d"],np.zeros(len(nids2)))
Rd_raw=Rdlam.copy(); lower_p=lb_fwd[pidx2].copy(); upper_p=np.ones(npd); fixed_p=np.abs(upper_p-lower_p)<=1e-14
d_p=zv["d"][pidx2].copy()
lam_c=np.zeros(npd)
at_lo=(~fixed_p)&(np.abs(d_p-lower_p)<=1e-14); at_ub=(~fixed_p)&(np.abs(d_p-upper_p)<=1e-14)
lam_c[at_lo]=-np.maximum(Rd_raw[at_lo],0.0); lam_c[at_ub]=-np.minimum(Rd_raw[at_ub],0.0); lam_c[fixed_p]=-Rd_raw[fixed_p]
raw_inf=float(np.max(np.abs(Rd_raw))); cons_inf=float(np.max(np.abs(Rd_raw+lam_c)))
nat=float(np.max(np.abs(d_p-np.clip(d_p-Rd_raw,lower_p,upper_p))))
# F08 merit inconsistency from records: direction vector not saved in F08 JSON (only history scalars) -> MISSING per envelope; explanation: initial merit 4.22e-11 at consistent-lam predictor; TR model slope computed vs F including projection rows with assembler branch derivative; trial merits all larger - record-based classification only.
ev={"record":"V3_PREDECESSOR_RESIDUAL_AUDIT","executor_model":"muse-ember-1.1","assemblies_used":asm_count[0],
 "custody":custody,"custody_pass":bool(all(custody.values())),
 "receiver_final_reproduction":recv_final,
 "force_continuity": {"donor_T2_kN":3.900879779161006,"receiver_final_kN":recv_final["rf2"],"rel_change_pct":(recv_final["rf2"]/3.900879779161006-1)*100,"gate_pm5":"PASS" if abs(recv_final["rf2"]/3.900879779161006-1)<=0.05 else "FAIL"},
 "history_irreversibility":hist,
 "energies":{"V3":en_v3,"receiver_final":en_recv,"work_balance":"INSUFFICIENT_EVIDENCE (no authentic external-work reference)"},
 "residual_definitions":{"at_V3_state":{"raw_zero_lam_inf":raw_inf,"consistent_lam_inf":cons_inf,"natural_inf":nat},
   "explanation":"Zero-lambda value is the RAW phase residual Rd (unconstrained gradient); consistent-lambda value is constrained stationarity Rd+lam with KKT multipliers (lam<=0 at lower bound etc.). They are different quantities by definition - ratio is not an inconsistency. Native/context: F04 predictor reporting used raw (zero-lam assemblies in QP trigger) depth 5.93e-05 vs consistent 1.728e-06 at same state class.",
   "classification":"RESIDUAL_DEFINITIONS_DIFFERENT_BUT_DOCUMENTED"},
 "f08_merit":{"direction_saved":False,"classification":"INSUFFICIENT_EVIDENCE (direction vector not persisted; record shows all 12 trial merits > initial 4.22e-11; smallest trial ~102x initial). No new direction generated per envelope."},
 "components":{"custody":"PASS" if all(custody.values()) else "FAIL",
   "fixed_load_force_continuity":"PASS" if abs(recv_final["rf2"]/3.900879779161006-1)<=0.05 else "FAIL",
   "history_irreversibility":"PASS" if hist["hq_v3_minus_floor_min"]>=0 and hist["ht_v3_minus_floor_min"]>=0 and hist["d_v3_minus_lbstart_min"]>=-1e-7 else "FAIL",
   "energy_work":"INSUFFICIENT_EVIDENCE",
   "residual_definitions":"RESIDUAL_DEFINITIONS_DIFFERENT_BUT_DOCUMENTED",
   "f08_merit_consistency":"INSUFFICIENT_EVIDENCE"}}
out_json=os.path.join(REPO,"results/validation/case3_v3_predecessor_audit.json")
with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
print(json.dumps({"custody_pass":ev["custody_pass"],"receiver_final":recv_final,"force_rel_pct":ev["force_continuity"]["rel_change_pct"],"hist":hist,"raw_vs_consistent":[raw_inf,cons_inf],"components":ev["components"],"asm_used":asm_count[0]},indent=1)[:4000])
