"""Verify the GP history law at the 48 to 49 branch transition."""
import json
import sys
from pathlib import Path
import numpy as np
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import resolve_qa07_to_qa10_and_donor_212 as qa
ev=Path('results/validation/evidence_stage_n3_1427382_n3_early_r1_solve')
def load(name):
    t=(ev/name).read_text(encoding='utf-8-sig'); return json.loads(t.split('JSON_BEGIN',1)[1].split('JSON_END',1)[0])
worst=len(sys.argv)>1 and sys.argv[-1]=='worst'
fil=len(sys.argv)>1 and sys.argv[-1]=='fil'
snap=load('worst_committed_snapshots_raw.txt' if worst else 'turn_committed_snapshots_raw.txt'); odb=load('odb_worst_nodes_raw.txt' if worst else 'odb_turn_nodes_raw.txt')
if fil:
    snap.update(load('worst_committed_snapshots_raw.txt')); odb.update(load('odb_worst_nodes_raw.txt'))
    precise=load('fil_selected_nodes_raw.txt')
    for key in ('48','49','356'):
        odb[key]['U']=[[n,u] for n,u in zip(precise['nids'],precise['states'][key]['u_inc'])]
m=v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH); mod=v.pr.build_sparse_model(m['nodes'],m['quads'],m['tris'],m['nsets'],v.pr.PROPS_MAT)
z=np.load(v.TRANS_NPZ_PATH); u0={int(n):u for n,u in zip(z['all_nids'],z['u_mapped'])}
out={}
for inc in ((48,49,356) if fil else ((356,) if worst else (48,49))):
    previous={(int(x[0]),int(x[1])):float(x[3]) for x in snap[str(inc-1)]['gps']}
    current={(int(x[0]),int(x[1])):float(x[3]) for x in snap[str(inc)]['gps']}
    un={int(n):u for n,u in odb[str(inc)]['U']}; u=np.array([[float(u0[n][i])+float(un[n][i]) for i in range(2)] for n in mod['all_nids']])
    hq=np.array([[previous[(int(e),g)] for g in range(1,5)] for e in mod['q_eids']]); ht=np.array([previous[(int(e),1)] for e in mod['t_eids']])
    q,t=gf._update_h_trial(mod,u,hq,ht); delta=[]
    for i,e in enumerate(mod['q_eids']):
        for g in range(1,5): delta.append(current[(int(e),g)]-float(q[i,g-1]))
    for i,e in enumerate(mod['t_eids']): delta.append(current[(int(e),1)]-float(t[i]))
    unow={n:u[i].tolist() for i,n in enumerate(mod['all_nids'])}; rf={int(n):x for n,x in odb[str(inc)]['RF']}
    cur={int(n):x for n,x in snap[str(inc)]['nodes'].items()}; prev={int(n):x for n,x in snap[str(inc-1)]['nodes'].items()}
    damage={n:x[1] for n,x in cur.items()}; lower={n:prev[n][1] for n in cur}; upper={n:x[3] for n,x in cur.items()}; lam={n:x[5] for n,x in cur.items()}
    residual=v.sl.audit_full_geometry_case3_increment(m['nodes'],m['quads'],m['tris'],m['nsets'],v.pr.PROPS_MAT,unow,rf,damage,lam,current,lower,upper,d_prev_by_nid=lower,pen_c=1.0)
    d_array=np.array([damage.get(n,0.0) for n in mod['all_nids']]); rp=int(m['nsets']['N_RP'][0]); target=unow[rp][1]
    recovered,rf_rec,ru_rec,mpc_rec=v.pr.solve_u_linear(mod,d_array,target)
    q64,t64=gf._update_h_trial(mod,recovered,hq,ht); delta64=[]
    for i,e in enumerate(mod['q_eids']):
        for g in range(1,5): delta64.append(current[(int(e),g)]-float(q64[i,g-1]))
    for i,e in enumerate(mod['t_eids']): delta64.append(current[(int(e),1)]-float(t64[i]))
    out[str(inc)]={'gp_count':len(delta),'max_abs_committed_history_minus_update_raw':float(np.max(np.abs(delta))),'reconstructed_residuals_raw':qa.compact_7res(residual),'mechanical_recovery':{'max_abs_recovered_minus_raw_displacement_mm':float(np.max(np.abs(recovered-u))),'rf2_recovered_kN':float(rf_rec),'max_free_mech_residual_kN':float(ru_rec),'mpc_err_mm':float(mpc_rec),'max_abs_committed_history_minus_update_recovered':float(np.max(np.abs(delta64)))},'qualification':('FIL D22.15 displacement, ODB float32 reaction; ' if fil else 'ODB displacement is float32; ')+'mechanically recovered displacement is an independent equilibrium reconstruction, not the original stored displacement. Lower bounds reconstructed from previous committed nodal damage.'}
name='fil_selected_history_residuals_1427382.json' if fil else ('worst_history_law_1427382.json' if worst else 'turn_history_law_1427382.json')
(ev/name).write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8'); print(json.dumps(out,indent=2))
