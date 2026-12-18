import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('threeway',ROOT/'scripts/analysis/normal_baseline_three_way_compare.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

def test_complete_and_partial_metrics_and_reversal(tmp_path):
    a=tmp_path/'a.csv'; b=tmp_path/'b.csv'; c=tmp_path/'c.csv'
    a.write_text('u2_mm,rf2_kn\n0,0\n1,2\n2,1\n')
    b.write_text('u2_mm,rf2_kn\n0,0\n1,1\n2,0.5\n')
    c.write_text('u2_mm,rf2_kn\n0,0\n1,2\n0.9,1\n')
    payload={'cases':{'1':{'normal':{'curve':str(a),'status':'complete','complete_total_wall_seconds':10},
        'method_a':{'curve':str(b),'status':'complete','complete_total_wall_seconds':5},
        'method_c':{'curve':str(c),'status':'complete'}}}}
    result=mod.summarize(payload)['cases']['1']
    assert result['method_a']['vs_normal']['peak_error_percent']==-50
    assert abs(result['method_a']['vs_normal']['normalized_l2_error_percent']-50)<1e-10
    assert result['method_a']['vs_normal']['cost_ratio']==0.5
    assert result['method_c']['peak']['rf2_kn']==2
    assert result['method_c']['vs_normal']['normalized_l2_error_percent'] is None
    assert 'reversal' in result['method_c']['vs_normal']['reason'].lower()
    payload['cases']['1']['method_a']['status']='partial'
    assert mod.summarize(payload)['cases']['1']['method_a']['vs_normal']['peak_error_percent'] is None
