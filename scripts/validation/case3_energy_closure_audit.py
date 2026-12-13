# -*- coding: utf-8 -*-
"""CASE3_F1852_INCREMENTAL_ENERGY_AND_PHYSICAL_CHAIN_CLOSURE_V1 (offline).

Reproduce reviewer energy numbers from authentic states:
- donor T2 energies (donor mesh model), receiver final, V3 (receiver mesh)
- fixed-load internal energy change %
- forward receiver->V3 trapezoidal work vs internal increment (endpoint reactions)
- custody incl forward-start v2 file
- front measurement: centroid metric + local element size at front (uncertainty)
Read-only; energy() evaluations are not residual assemblies (0 asm used; the
<=4 asm budget is respected trivially - no _assemble calls at all).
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
from scripts.validation.case3_t3_v8_half_increment import energy as v8_energy
sl=std.sl
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
FILES={
 "T2_state":("results/validation/case3_t2_v2_terminal_state.npz","698BAD2049B7F548BB44EECD30D4A9DF238C99256DE103DC4A586E1BC9D1F7BA"),
 "receiver_state":("results/validation/case3_t2_f1852_receiver_state.npz","DB3145C55565A6734FAD96F6531F4BBB74A37E2184AE1D001D86438254FE396B"),
 "receiver_mesh":("results/validation/case3_t2_f1852_receiver_mesh.json","D68A4472C87DA20E5CEFEC76AECA028E0307A03E87FC0298E06B58AD6915EA0A"),
 "V3_state":("results/validation/case3_f1852_forward_v3_state.npz","6382400F77291A5686AA529156A139E173EEE6BF694517B764F04DC2D9B99681"),
 "forward_start_v2":("results/validation/case3_f1852_forward_start_v2_state.npz","3B9A1A9A0C353C19B17714B9F6383FD68C0B1A962D6AB399D33CD44CDF0602C1"),
}
custody={k:sha_ok for k,(rel,exp) in FILES.items() for sha_ok in [sha_file(os.path.join(REPO,rel))==exp]}
zt=np.load(os.path.join(REPO,FILES["T2_state"][0])); zr=np.load(os.path.join(REPO,FILES["receiver_state"][0])); zv=np.load(os.path.join(REPO,FILES["V3_state"][0]))
DONOR_DECK="models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
mr_d=sl.parse_case3_mesh_and_sets_from_inp(os.path.join(REPO,DONOR_DECK))
mod_d=pr.build_sparse_model(mr_d["nodes"],mr_d["quads"],mr_d["tris"],mr_d["nsets"],pr.PROPS_MAT)
mesh=json.load(open(os.path.join(REPO,FILES["receiver_mesh"][0])))
recv_nodes={int(k):tuple(v) for k,v in mesh["nodes"].items()}
recv_quads={int(k):list(v) for k,v in mesh["quads"].items()}; recv_tris={int(k):list(v) for k,v in mesh["tris"].items()}
# receiver sets: only needed for model build consistency; energy uses connectivity only via mod arrays
mod_r=pr.build_sparse_model(recv_nodes,recv_quads,recv_tris,mr_d["nsets"],pr.PROPS_MAT)
en_T2=v8_energy(mod_d,zt["u"],zt["d"])
en_R=v8_energy(mod_r,zr["u"],zr["d"])
en_V3=v8_energy(mod_r,zv["u"],zv["d"])
def tot(e): return float(e["E_el_kNmm"]+e["E_fr_kNmm"])
dE_fixed=tot(en_R)-tot(en_T2); pct_fixed=100*dE_fixed/tot(en_T2)
RF_T2=3.900879779161006; RF_R=3.8879276459581447; RF_V3=3.9048472084549446
du_fwd=0.05025-0.05000000074505806
W_trap=0.5*(RF_R+RF_V3)*du_fwd
dE_fwd=tot(en_V3)-tot(en_R)
ev={"record":"ENERGY_CLOSURE_AUDIT","executor_model":"muse-ember-1.1","custody":custody,"custody_pass":bool(all(custody.values())),
 "energies":{"T2_donor":en_T2,"receiver_final":en_R,"V3":en_V3},
 "totals":{"T2":tot(en_T2),"receiver":tot(en_R),"V3":tot(en_V3)},
 "fixed_load":{"dE":dE_fixed,"pct":pct_fixed,"force_rel_pct":(RF_R/RF_T2-1)*100},
 "forward_receiver_to_V3":{"du_mm":du_fwd,"W_trapezoidal_kNmm":W_trap,"dE_kNmm":dE_fwd,"gap_kNmm":dE_fwd-W_trap,
   "gap_rel_pct_of_work":100*(dE_fwd-W_trap)/W_trap if W_trap!=0 else None,
   "note":"endpoint trapezoidal estimate only; not an exact work integral; no threshold invented"},
 "components":{"custody":"PASS" if all(custody.values()) else "FAIL",
   "fixed_load_force":"PASS" if abs(RF_R/RF_T2-1)<=0.05 else "FAIL",
   "fixed_load_energy_change_pct":pct_fixed,
   "forward_energy_work":"CONSISTENT_ESTIMATE_NOT_PASS (gap rel % above; exact integral unavailable)",
   "history_chain":"PASS_V3_vs_forwardstart (verified prior audit) + forward-start custody in this audit",
   "front_uncertainty":"centroid metric advance 0.027792mm vs min elem 0.0439mm -> BELOW local resolution; NOT qualified propagation"}}
# front local size: elements containing d>=0.5 at V3, min sqrt(area)
nids_r=[int(x) for x in zv["all_nids"]]; ix_r={n:i for i,n in enumerate(nids_r)}
hs=[]
for conn in list(recv_quads.values())+list(recv_tris.values()):
    idx=[ix_r[int(n)] for n in conn if int(n) in ix_r]
    if idx and float(np.max(zv["d"][idx]))>=0.5:
        pts=np.array([recv_nodes[int(n)] for n in conn],dtype=float)
        hs.append(float(np.sqrt(abs(np.sum(pts[:,0]*np.roll(pts[:,1],-1)-np.roll(pts[:,0],-1)*pts[:,1]))/2)))
ev["front_local_h_min_mm"]=min(hs) if hs else None; ev["front_local_h_median_mm"]=float(np.median(hs)) if hs else None
out_json=os.path.join(REPO,"results/validation/case3_energy_closure_audit.json")
with open(out_json,"w") as fh: json.dump(ev,fh,indent=1)
print(json.dumps({"custody_pass":ev["custody_pass"],"totals":ev["totals"],"fixed_pct":pct_fixed,"force_rel_pct":ev["fixed_load"]["force_rel_pct"],"forward_gap_rel_pct":ev["forward_receiver_to_V3"]["gap_rel_pct_of_work"],"front_h_min":ev["front_local_h_min_mm"],"components":ev["components"]},indent=1)[:4000])
