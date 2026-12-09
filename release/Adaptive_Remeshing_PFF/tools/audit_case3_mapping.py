"""Reproduce one recorded Case 3 transfer given four externally supplied artifacts.

This offline audit is not a solver, Hold, energy, or crack-propagation test.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'), str(ROOT/'visualization')]
from generate_mesh_images import parse_inp_mesh
from conformal_f1852_remesher import generate_f1852_conformal_receiver_mesh
from portable_state_transfer import canonical_mesh_fingerprint, transfer_gp_history_portable


def sha(path):
    digest = hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda: f.read(1048576), b''): digest.update(block)
    return digest.hexdigest().upper()


def run(donor_inp, donor_npz, receiver_inp, receiver_npz):
    start=time.monotonic()
    paths=[donor_inp,donor_npz,receiver_inp,receiver_npz]
    hashes=[sha(p) for p in paths]
    expected=['A3C1D8E3D9C82D42EEF9B6AA1EBAC929FC01093EEF0ABF375432342A500C53C7','137854526C5F06AC115720FD9574DF33B16F85AE42C3D3ABC6CF4E2C0A6A7B1E','6E241C5D7BFD7DDC265FBFB63DE752C43F21381B273EAC2B822D4787AE05F74C','E7F85A45877774423C339CF21143B126FB016196AA916501EC278C02AA184B1C']
    if hashes != expected: raise ValueError('Input artifacts do not match the recorded donor and receiver hashes')
    n,q,t=parse_inp_mesh(str(donor_inp));rn,rq,rt=parse_inp_mesh(str(receiver_inp))
    with np.load(donor_npz,allow_pickle=False) as z, np.load(receiver_npz,allow_pickle=False) as ref:
        d={int(i):float(v) for i,v in zip(z['phase_nids'],z['d_term'])}
        lb={int(i):float(v) for i,v in zip(z['phase_nids'],z['lb_term'])}
        u={int(i):tuple(map(float,v)) for i,v in zip(z['all_nids'],z['u_term'])}
        out=generate_f1852_conformal_receiver_mesh(n,q,t,d,donor_u_by_nid=u,donor_lb_by_nid=lb,l0_mm=.285,h_bg_mm=2.,max_levels=3,causal_halo_radius_mm=3.,halo_h_target_mm=.1425)
        if set(out['nodes'])!=set(rn) or out['quads']!=rq or out['tris']!=rt:
            raise ValueError('Receiver node IDs or connectivity differ')
        coord=max(abs(out['nodes'][i][k]-rn[i][k]) for i in rn for k in (0,1))
        du=max(abs(out['u_by_nid'][int(i)][k]-float(ref['u_mapped'][j,k])) for j,i in enumerate(ref['all_nids']) for k in (0,1))
        dd=max(abs(out['d_by_nid'][int(i)]-float(ref['d_mapped'][j])) for j,i in enumerate(ref['phase_nids']))
        dl=max(abs(out['lb_by_nid'][int(i)]-float(ref['lb_mapped'][j])) for j,i in enumerate(ref['phase_nids']))
        history={(int(e),int(k)):float(h) for e,k,h in zip(z['gp_eids'],z['gp_kpts'],z['h_term'])}
        actual=transfer_gp_history_portable(n,q,t,history,rn,rq,rt,slit_y=70.,slit_a0=10.,bin_size=.4,limiter_mode='convex_clamp')
        mapped=actual['transferred_history_dict']
        reference={(int(e),int(k)):float(h) for e,k,h in zip(ref['gp_eids'],ref['gp_kpts'],ref['h_mapped'])}
        if set(mapped)!=set(reference): raise ValueError('History point coverage differs')
        dh=max(abs(mapped[k]-reference[k]) for k in reference)
    # These are comparison tolerances for this offline reproduction, not new scientific acceptance limits.
    if coord>1e-10 or max(du,dd,dl)>1e-12 or dh>1e-12: raise ValueError('Recorded offline reproduction tolerance exceeded')
    return {'status':'OFFLINE_REPRODUCTION_PASS','source':'historical 1426939 donor / 1427007 receiver preparation','hashes_sha256':dict(zip(['donor_inp','donor_state','receiver_inp','receiver_state'],hashes)), 'donor_elements':len(q)+len(t),'receiver_elements':len(rq)+len(rt),'node_ids_and_connectivity_equal':True,'max_coordinate_diff_mm':coord,'max_u_diff_mm':du,'max_d_diff':dd,'max_lb_diff':dl,'history_points':len(mapped),'max_history_diff':dh,'gp_extrapolation_count':actual['extrapolation_count'],'gp_fallback_count':actual['fallback_total_count'],'gp_coverage_pct':actual['gp_coverage_pct'],'gp_exceptional_mapping_count':actual['exceptional_mapping_count'],'donor_mesh_fingerprint':canonical_mesh_fingerprint(n,q,t),'receiver_generated_fingerprint':canonical_mesh_fingerprint(out['nodes'],out['quads'],out['tris']),'receiver_serialized_fingerprint':canonical_mesh_fingerprint(rn,rq,rt),'fingerprint_note':'Quantized hashes differ at a rounding boundary despite identical node IDs/connectivity and the reported coordinate difference.','elapsed_seconds':time.monotonic()-start,'limitations':['offline data comparison only','no Abaqus, Hold, energy audit or advance performed','full state transfer and four-case qualification remain open','raw shared engine triangle fallback requires wrapper; independent review remains open']}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--donor-inp',required=True,type=Path);p.add_argument('--donor-npz',required=True,type=Path);p.add_argument('--receiver-inp',required=True,type=Path);p.add_argument('--receiver-npz',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    if a.output.exists(): raise FileExistsError('Refusing to overwrite audit')
    result=run(a.donor_inp,a.donor_npz,a.receiver_inp,a.receiver_npz)
    a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
