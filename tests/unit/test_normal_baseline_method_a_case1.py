"""The F1852 candidate must preserve connectivity and its exact DC dependency."""
import importlib.util
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'results/validation/cross_benchmark_resolution_v2'))
import audit_p0_c1_donor_v4_six_gates as reader


def test_method_a_case1_mesh_and_registered_manifests():
    original=ROOT/'models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/job2_adaptive_case1/PK_F1859_J2_C1.inp'
    base=ROOT/'models/pandey_kumar_mode1/normal_baseline_20261217/method_a_r3/case1/candidate'
    candidate=base/'PK_NORMAL_R3_CASE1.inp'
    old,new=reader.parse_case1_inp_mesh(original),reader.parse_case1_inp_mesh(candidate)
    assert old['nodes']==new['nodes'] and old['quads']==new['quads'] and old['tris']==new['tris']
    assert len(new['quads'])+len(new['tris'])==20193
    spec=importlib.util.spec_from_file_location('method_a_gate',ROOT/'scripts/hpc/mode1_execution_gate.py')
    gate=importlib.util.module_from_spec(spec); spec.loader.exec_module(gate)
    for kind in ('dc','solve'):
        path=next((base/kind).glob('*_MANIFEST.json'))
        gate.validate_manifest(path,ROOT)
        manifest=json.loads(path.read_text(encoding='utf-8'))
        assert manifest['jobs'][0]['walltime_hours']==(1 if kind=='dc' else 12)


def test_parallel_exception_is_exact_in_both_checks():
    modules=[]
    for name in ('mode1_execution_gate','preflight_package49_authorization'):
        spec=importlib.util.spec_from_file_location('method_a_'+name,ROOT/'scripts/hpc'/f'{name}.py')
        mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); modules.append(mod)
    gate,preflight=modules
    for cid in (f'NORMAL_BASELINE_R3_METHODA{case}_{stage}_V1' for case in (1,2,3,4) for stage in ('DC','SOLVE')):
        assert gate.method_a_parallel_approved({'adapter':gate.G0_EXP5_ADAPTER,'g0_qualification_contract':cid})
        assert preflight.method_a_parallel_approved(preflight.G0_EXP5_ADAPTER,cid)
        assert not gate.method_a_parallel_approved({'adapter':'unrelated','g0_qualification_contract':cid})
        assert not preflight.method_a_parallel_approved('unrelated',cid)
    for cid in ('NORMAL_BASELINE_R3_CASE1_SOLVE_V1','ARBITRARY'):
        assert not gate.method_a_parallel_approved({'adapter':gate.G0_EXP5_ADAPTER,'g0_qualification_contract':cid})
        assert not preflight.method_a_parallel_approved(preflight.G0_EXP5_ADAPTER,cid)
