"""Reconstruct live Hold residuals and committed GP history from original outputs."""
import json
from pathlib import Path
import numpy as np
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import resolve_qa07_to_qa10_and_donor_212 as qa

ev=Path('results/validation/evidence_stage_n3_1427382_n3_early_r1_solve')
def load(name):
    t=(ev/name).read_text(encoding='utf-8-sig')
    return json.loads(t.split('JSON_BEGIN',1)[1].split('JSON_END',1)[0])
snap=load('hold_committed_snapshot_raw.txt'); odb=load('odb_hold_full_nodes_raw.txt')
odb_u={int(n):x for n,x in odb['U']}; odb_rf={int(n):x for n,x in odb['RF']}
assert len(odb_u)==len(odb['U']) and len(odb_rf)==len(odb['RF'])
m=v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH)
nodes,quads,tris,nsets=m['nodes'],m['quads'],m['tris'],m['nsets']
mod=v.pr.build_sparse_model(nodes,quads,tris,nsets,v.pr.PROPS_MAT)
zr=np.load(v.TRANS_NPZ_PATH); ze=np.load(v.EQ_NPZ_PATH)
u0={int(n):xy for n,xy in zip(zr['all_nids'],zr['u_mapped'])}
ue={n:[float(u0[n][i])+float(odb_u[n][i]) for i in range(2)] for n in mod['all_nids']}
rf={n:odb_rf[n] for n in mod['all_nids']}
hn={int(n):x for n,x in snap['nodes'].items()}
d={n:x[1] for n,x in hn.items()}; lb={n:x[2] for n,x in hn.items()}; ub={n:x[3] for n,x in hn.items()}; lam={n:x[5] for n,x in hn.items()}
he={(int(x[0]),int(x[1])):float(x[3]) for x in snap['gps']}
assert len(he)==len(snap['gps'])==42410
de={int(n):float(x) for n,x in zip(ze['phase_nids'],ze['d_eq'])}
hm={(int(e),int(g)):float(x) for e,g,x in zip(zr['gp_eids'],zr['gp_kpts'],zr['h_mapped'])}
assert set(de)==set(d) and set(he)==set(hm)
res=v.sl.audit_full_geometry_case3_increment(nodes,quads,tris,nsets,v.pr.PROPS_MAT,ue,rf,d,lam,he,lb,ub,d_prev_by_nid=de,pen_c=1.0)
uq=np.array([ue[n] for n in mod['all_nids']],dtype=np.float64)
hq=np.array([[hm[(int(e),g)] for g in range(1,5)] for e in mod['q_eids']]); ht=np.array([hm[(int(e),1)] for e in mod['t_eids']])
eqh_q,eqh_t=gf._update_h_trial(mod,uq,hq,ht)
diff=[]
for i,e in enumerate(mod['q_eids']):
    for g in range(1,5): diff.append(he[(int(e),g)]-float(eqh_q[i,g-1]))
for i,e in enumerate(mod['t_eids']): diff.append(he[(int(e),1)]-float(eqh_t[i]))
dd=np.array([d[n]-de[n] for n in de]); history_delta=np.array([he[k]-hm[k] for k in he])
out={'method':'ODB float32 U/RF plus original lossless UEL committed Hold node and GP snapshot; compare numerical tolerance with finite ODB precision','live_hold_residuals':qa.compact_7res(res),'nodes':len(d),'gps':len(he),'nodal_d_hold_minus_offline_eq_min':float(dd.min()),'nodal_d_hold_minus_offline_eq_max_abs':float(np.max(np.abs(dd))),'nodal_healing_below_1e_7_count':int(np.sum(dd < -1e-7)),'committed_history_minus_expected_max_abs':float(np.max(np.abs(diff))),'committed_history_minus_mapped_min':float(history_delta.min()),'history_growth_gp_count':int(np.sum(history_delta>1e-12)),'scope':'Same receiver mesh nodal comparison is pointwise for linear triangles and bilinear quads; direct donor-to-Hold common-point test remains separate. Live residual and history-law checks inherit ODB float32 displacement precision.'}
out['hold_damage_minus_transferred_lb_nodal_min']=min(d[n]-lb[n] for n in d)
out['donor_to_hold_dense_sample_bound']='Prior frozen QA15 lower-bound minus donor minimum -2.296292844761183e-08 at 507824 sampled points; since same-mesh Hold damage minus lower bound is >= nodal minimum and shape functions are nonnegative, the same sampled points inherit at least that minimum plus the nodal minimum. This is a sampled bound, not a proof over the whole domain.'
(ev/'hold_direct_audit_1427382.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps(out,indent=2))
