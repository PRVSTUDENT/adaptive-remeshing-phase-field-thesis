import importlib.util
from pathlib import Path
import pytest

ROOT=Path(__file__).resolve().parents[2]
s=importlib.util.spec_from_file_location('compare',ROOT/'scripts/analysis/normal_baseline_case1_curve_compare.py')
m=importlib.util.module_from_spec(s);s.loader.exec_module(m)

def test_common_interval_l2_and_peak(tmp_path):
    n=tmp_path/'n.csv';a=tmp_path/'a.csv'
    n.write_text('u2_mm,rf2_kn\n0,0\n1,1\n2,2\n')
    a.write_text('u2_mm,rf2_kn\n0,0\n1,2\n')
    result=m.compare(n,a)
    assert result['common_u2_interval_mm']==[0.,1.]
    assert result['normalized_l2_error_percent']==pytest.approx(100.)
    assert result['peak_error_percent']==pytest.approx(0.)

def test_reversal_rejected(tmp_path):
    p=tmp_path/'r.csv';p.write_text('u2_mm,rf2_kn\n0,0\n1,1\n0.5,2\n')
    with pytest.raises(ValueError,match='reversal'): m.load(p)
