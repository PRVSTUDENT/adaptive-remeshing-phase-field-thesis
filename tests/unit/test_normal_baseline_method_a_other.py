"""Check preserved F1852 meshes, selected R2 ramp blocks, and exact manifests."""
import importlib.util
import json
import re
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'results/validation/cross_benchmark_resolution_v2'))
import audit_p0_c1_donor_v4_six_gates as reader

def test_method_a_three_candidates():
    spec=importlib.util.spec_from_file_location('other_gate',ROOT/'scripts/hpc/mode1_execution_gate.py')
    gate=importlib.util.module_from_spec(spec);spec.loader.exec_module(gate)
    paths={2:'335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp',
           3:'normal_baseline_20261217/method_a_r3/reference/PK_C3_C00_EXP5R2_DONOR_V1.inp',
           4:'normal_baseline_20261217/method_a_r3/reference/PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C.inp'}
    names={2:'RAMP_HOLD_C2_V3',3:'RAMP_HOLD_C3_V1_COSINE',4:'RAMP_HOLD_C4_V7C_COSINE'}
    for case,repo in ((2,2),(3,3),(4,5)):
        base=ROOT/f'models/pandey_kumar_mode1/normal_baseline_20261217/method_a_r3/case{case}/candidate'
        old=ROOT/f'models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/job2_adaptive_case{repo}/PK_F1859_J2_C{repo}.inp'
        new=base/f'PK_NORMAL_R3_METHODA{case}.inp'
        a,b=reader.parse_case1_inp_mesh(old),reader.parse_case1_inp_mesh(new)
        assert a['nodes']==b['nodes'] and a['quads']==b['quads'] and a['tris']==b['tris']
        donor=(ROOT/'models/pandey_kumar_mode1'/paths[case]).read_text()
        deck=new.read_text(); start='*AMPLITUDE, NAME='+names[case]
        assert donor[donor.index(start):donor.index('*STEP, NAME=Step-1')]==deck[deck.index(start):deck.index('*STEP, NAME=Step-1')]
        if case==3:
            assert deck.count('0.2850, 0.00228, 210.0, 0.30, 1.0e-07, 45009.0')==4
            assert 'N_RP, 1, 1, 0.0' in deck
            def ids(name):
                m=re.search(r'^\*NSET, NSET='+name+r'\s*\n([^*]+)',deck,re.M|re.I)
                assert m
                return set(re.findall(r'\d+',m.group(1)))
            assert ids('N_BOTTOM')==ids('N_LOWER_HOLE')
            assert ids('N_TOP')==ids('N_UPPER_HOLE')
        for kind in ('dc','solve'):
            path=next((base/kind).glob('*_MANIFEST.json'));gate.validate_manifest(path,ROOT)
            assert json.loads(path.read_text())['jobs'][0]['walltime_hours']==(1 if kind=='dc' else 12)
