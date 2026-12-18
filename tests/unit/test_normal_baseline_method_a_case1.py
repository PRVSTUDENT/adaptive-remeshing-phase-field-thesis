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
