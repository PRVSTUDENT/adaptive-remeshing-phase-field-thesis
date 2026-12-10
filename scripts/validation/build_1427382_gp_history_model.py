"""Build frozen per-GP interpolation data for the read-only all-increment audit."""
from pathlib import Path
import numpy as np
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v
m=v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH)
mod=v.pr.build_sparse_model(m['nodes'],m['quads'],m['tris'],m['nsets'],v.pr.PROPS_MAT)
z=np.load(v.TRANS_NPZ_PATH)
assert np.array_equal(np.array(mod['all_nids']),z['all_nids'])
hm={(int(e),int(g)):float(h) for e,g,h in zip(z['gp_eids'],z['gp_kpts'],z['h_mapped'])}
qids=np.array(mod['q_eids']); tids=np.array(mod['t_eids'])
hq=np.array([[hm[(int(e),g)] for g in range(1,5)] for e in qids]); ht=np.array([hm[(int(e),1)] for e in tids])
p=Path('results/validation/evidence_stage_n3_1427382_n3_early_r1_solve/gp_history_model_1427382.npz')
np.savez_compressed(p,all_nids=np.array(mod['all_nids']),u_base=z['u_mapped'],q_eids=qids,t_eids=tids,q_conn=mod['q_conn'],t_conn=mod['t_conn'],q_b=np.stack([x[5] for x in mod['q_data']]),t_b=mod['t_data'][4],h_init_q=hq,h_init_t=ht)
print(p,p.stat().st_size)
