# -*- coding: utf-8 -*-
"""C1Q Stage-1 residual consistency (HND-C1Q-V2-RESULTS-20261213-001).

At the unchanged V8 sweep16 checkpoint (u,d): evaluate (a) stored lam,
(b) zero lam (raw), (c) corrected KKT lam incl. fixed nodes lam=-Rd_raw.
Classify worst nodes lower/upper/fixed/interior. 3 assemblies total.
"""
from __future__ import division, print_function
import hashlib, json, os, sys
os.environ.setdefault("OPENBLAS_NUM_THREADS","1"); os.environ.setdefault("OMP_NUM_THREADS","1"); os.environ.setdefault("MKL_NUM_THREADS","1")
import numpy as np
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
if REPO not in sys.path: sys.path.insert(0,REPO)
PKG=os.path.join(REPO,"models","pandey_kumar_mode1","312_method_c_case3_n2_n3_hpc","src")
if PKG not in sys.path: sys.path.insert(0,PKG)
import state_transfer_and_deck as std
from scripts.validation import probe_case3_stage_n2_physics as pr
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import reduced_space_pdas_newton as pdn
sl=std.sl
BEST_REL="results/validation/case3_t3_v8_best_state.npz"
BEST_SHA="E02DE2EE2BA64CE1452609786E231C57D986B112BA92A4E26BFBCABB4F1AE1F4"
RECV_REL="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
assert sha_file(os.path.join(REPO,BEST_REL))==BEST_SHA
zb=np.load(os.path.join(REPO,BEST_REL))
u0,d0,lam0=zb["u"].copy(),zb["d"].copy(),zb["lam"].copy()
lb,hq,ht=zb["lb"].copy(),zb["hq"].copy(),zb["ht"].copy()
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
lower_p=lb[pidx].copy(); upper_p=np.ones(npd); fixed_p=np.abs(upper_p-lower_p)<=1e-14
def assemble(uu,dd,ll):
    return gf._assemble_monolithic(mod_r,uu,dd,ll,lb,hq,ht,free,pidx,include_kdu=True)
def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
def metrics(Ru,Rdlam,phi):
    return {"mechanical_inf":float(np.max(np.abs(Ru[free]))) if nf else 0.0,
            "phase_stationarity_inf":float(np.max(np.abs(Rdlam))) if npd else 0.0,
            "projection_inf":float(np.max(np.abs(phi))) if phi.size else 0.0,
            "rf2":rf2c(Ru)}
# (a) stored lam
Fa,Ja,Rua,Rdla,phia=assemble(u0,d0,lam0)
ma=metrics(Rua,Rdla,phia)
# raw Rd (lam=0): Rdlam returned = Rd_raw+lam => raw = Rdla - lam0[pidx]
lam0_p=lam0[pidx].copy(); Rd_raw=Rdla-lam0_p
# (b) zero-lam assembly (verifies raw independently)
Fb,Jb,Rub,Rdlb,phib=assemble(u0,d0,np.zeros(len(nids_r)))
mb=metrics(Rub,Rdlb,phib)
# (c) corrected KKT lam at same state: free:0; at lb: lam=-min(Rd,0)?? sign per assembler: stationarity Rd+lam=0 with lam<=0 at lb.
# Assembler V8 convention (kkt_lam): at_lo lam=-max(Rd,0); at_ub lam=-min(Rd,0). Fixed: lam=-Rd_raw (stationarity exact).
d_p=d0[pidx].copy()
lam_c=np.zeros(npd)
at_lo=(~fixed_p)&(np.abs(d_p-lower_p)<=1e-14); at_ub=(~fixed_p)&(np.abs(d_p-upper_p)<=1e-14)
lam_c[at_lo]=-np.maximum(Rd_raw[at_lo],0.0); lam_c[at_ub]=-np.minimum(Rd_raw[at_ub],0.0)
lam_c[fixed_p]=-Rd_raw[fixed_p]
lam_full=np.zeros(len(nids_r)); lam_full[pidx]=lam_c
Fc,Jc,Ruc,Rdlc,phic=assemble(u0,d0,lam_full)
mc=metrics(Ruc,Rdlc,phic)
# node classification of worst corrected residuals + stored residuals
stat_c=np.abs(Rdlc); stat_a=np.abs(Rdla)
def classify(idx_list, vals):
    out=[]
    for j in idx_list:
        kind="fixed" if fixed_p[j] else ("lower" if abs(d_p[j]-lower_p[j])<=1e-14 else ("upper" if abs(d_p[j]-upper_p[j])<=1e-14 else "interior"))
        out.append({"phase_idx":int(j),"node":int(nids_r[pidx[j]]),"kind":kind,"d":float(d_p[j]),"lb":float(lower_p[j]),"Rd_raw":float(Rd_raw[j]),"resid":float(vals[j])})
    return out
worst_c=np.argsort(stat_c)[-10:][::-1]; worst_a=np.argsort(stat_a)[-10:][::-1]
# natural residual (unscaled box): d - clip(d - Rd_raw, lb, 1) inf-norm (predeclared scaling=1)
nat=float(np.max(np.abs(d_p-np.clip(d_p-Rd_raw,lower_p,upper_p)))) if npd else 0.0
ev={"record":"C1Q_STAGE1_RESIDUAL_CONSISTENCY","executor_model":"muse-ember-1.1",
    "checkpoint_sha256":sha_file(os.path.join(REPO,BEST_REL)),"assemblies":3,
    "stored_lam":ma,"zero_lam_raw":mb,"corrected_kkt_lam":mc,
    "natural_residual_inf":nat,
    "worst_corrected_nodes":classify(worst_c,stat_c),"worst_stored_nodes":classify(worst_a,stat_a),
    "counts":{"fixed":int(fixed_p.sum()),"at_lower":int(at_lo.sum()),"at_upper":int(at_ub.sum())},
    "raw_vs_Rdlam_minus_stored_maxdiff":float(np.max(np.abs(Rdlb-Rd_raw)))}
out_json=os.path.join(REPO,"results/validation/case3_c1q_stage1.json")
with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
print(json.dumps({"stored":ma,"zero_raw":mb,"corrected":mc,"natural":nat,"counts":ev["counts"],"worst_corrected":ev["worst_corrected_nodes"][:5],"rawdiff":ev["raw_vs_Rdlam_minus_stored_maxdiff"]},indent=1)[:4000])
