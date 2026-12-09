"""Reconstruct the archived Case 3 receiver deck from supplied recorded artifacts.

Offline serializer parity only: no Abaqus, donor provenance, energy, Hold, or
Advance qualification is performed by this tool.
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from qualified_case3_deck import compute_sha256, parse_case3_mesh_and_sets_from_inp
from case3_deck_candidate import write_candidate, EXPECTED_UEL_SHA256

REFERENCE='6E241C5D7BFD7DDC265FBFB63DE752C43F21381B273EAC2B822D4787AE05F74C'
STATE='E7F85A45877774423C339CF21143B126FB016196AA916501EC278C02AA184B1C'

def run(reference,state):
    if compute_sha256(str(reference))!=REFERENCE or compute_sha256(str(state))!=STATE:
        raise ValueError('Historical receiver inputs do not match recorded hashes')
    mesh=parse_case3_mesh_and_sets_from_inp(str(reference))
    with np.load(state,allow_pickle=False) as z:
        u={int(n):tuple(map(float,v)) for n,v in zip(z['all_nids'],z['u_mapped'])}
        d={int(n):float(v) for n,v in zip(z['phase_nids'],z['d_base'])}
        lb={int(n):float(v) for n,v in zip(z['phase_nids'],z['lb_mapped'])}
        h={(int(e),int(g)):float(v) for e,g,v in zip(z['gp_eids'],z['gp_kpts'],z['h_mapped'])}
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'receiver.inp'
            result=write_candidate(out,uel_path=ROOT/'uel/f42_mixed_uel_v3_r2_incr_u.for',receiver=mesh,props_mat=(.285,.00228,210.,.3,1e-7),h_init=h,u_base=u,d_base=d,lower_bound=lb,upper_bound={n:1. for n in d},lambda_base={n:0. for n in d},hold_u2_mm=float(z['donor_u2_mm']),delta_u2_mm=.01,advance_inc_limit=800,riks_init_arc=.02,riks_max_arc=.01,heading='PK_C3_N1_RES_INCR_U: LIVE CAUSAL F1852 CYCLE 1 (N0_RES 1426939 -> N1_RES, INCR_U)')
            if result['inp_sha256']!=REFERENCE: raise ValueError('Reconstructed deck differs from archived input')
    return {'status':'OFFLINE_BYTE_PARITY_PASS','candidate_status':result['status'],'reference_deck_sha256':REFERENCE,'reconstructed_deck_sha256':result['inp_sha256'],'receiver_state_sha256':STATE,'uel_sha256':EXPECTED_UEL_SHA256,'physical_elements':result['n_phys'],'u5_nodes':result['n_u5'],'topology':result['topology'],'limitations':['offline serializer parity using archived receiver mesh and state','no new donor provenance, mapping energy, Abaqus datacheck, Hold, Advance or scientific acceptance']}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--reference-inp',required=True,type=Path);p.add_argument('--receiver-npz',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    if a.output.exists():raise FileExistsError('Refusing to overwrite audit')
    result=run(a.reference_inp,a.receiver_npz);a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
