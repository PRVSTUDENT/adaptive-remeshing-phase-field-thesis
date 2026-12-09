"""Reproduce the recorded Case 3 donor-to-candidate preparation offline.

This is not a solver execution, independent donor acceptance, energy audit,
common-point irreversibility audit, Hold, or Advance qualification.
"""
import argparse
import json
import sys
import tempfile
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from case3_preparation import prepare_case3_candidate

DONOR_INP='A3C1D8E3D9C82D42EEF9B6AA1EBAC929FC01093EEF0ABF375432342A500C53C7'
DONOR_NPZ='137854526C5F06AC115720FD9574DF33B16F85AE42C3D3ABC6CF4E2C0A6A7B1E'
RECEIVER='6E241C5D7BFD7DDC265FBFB63DE752C43F21381B273EAC2B822D4787AE05F74C'

def run(donor_inp,donor_npz):
    start=time.monotonic()
    with tempfile.TemporaryDirectory() as td:
        candidate=Path(td)/'receiver.inp'
        result=prepare_case3_candidate(donor_inp,donor_npz,candidate,uel_path=ROOT/'uel/f42_mixed_uel_v3_r2_incr_u.for',expected_inp_sha256=DONOR_INP,expected_npz_sha256=DONOR_NPZ,expected_step=2,expected_increment=400,props_mat=(.285,.00228,210.,.3,1e-7),h_bg_mm=2.,max_levels=3,bin_size=.4,slit_y=70.,slit_a0=10.,causal_halo_radius_mm=3.,halo_h_target_mm=.1425,delta_u2_mm=.01,advance_inc_limit=800,riks_init_arc=.02,riks_max_arc=.01,multiplier_policy='zero_reset_recorded_case3',heading='PK_C3_N1_RES_INCR_U: LIVE CAUSAL F1852 CYCLE 1 (N0_RES 1426939 -> N1_RES, INCR_U)')
        if result['deck']['inp_sha256']!=RECEIVER:raise ValueError('Candidate differs from recorded receiver deck')
        result['deck'].pop('inp_path',None)
    result['audit_status']='OFFLINE_CHECKPOINT_TO_DECK_BYTE_PARITY_PASS'
    result['expected_receiver_sha256']=RECEIVER
    result['elapsed_seconds']=time.monotonic()-start
    result['limitations']=['offline reproduction using hash-checked historical donor','no independent donor acceptance, full-domain proof of no-healing, mapping-energy acceptance, Abaqus datacheck, Hold, or Advance']
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--donor-inp',required=True,type=Path);p.add_argument('--donor-npz',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    if a.output.exists():raise FileExistsError('Refusing to overwrite audit')
    result=run(a.donor_inp,a.donor_npz);a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
