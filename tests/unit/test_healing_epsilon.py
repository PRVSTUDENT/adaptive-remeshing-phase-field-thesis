"""Regression: Muse 093 healing gate epsilon dd < -1e-6 (roundoff -2.98e-8 is not healing)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENG = ROOT / "results/validation/pathahead_lanes/_engine"
for p in (str(ROOT), str(ENG), str(ROOT / "results/validation/adaptive_increment_controller_v1"),
          str(ROOT / "results/validation/cross_benchmark_resolution_v2")):
    if p not in sys.path:
        sys.path.insert(0, p)
import pa_measure as pm


def test_healing_tolerance_constant():
    assert pm.HEALING_D_TOL == -1.0e-6


def test_roundoff_not_healing():
    assert pm.is_damage_healing(-2.9802322387695312e-8) is False
    assert pm.is_damage_healing(-1.49e-8) is False
    assert pm.is_damage_healing(-1.0e-6) is False
    assert pm.is_damage_healing(0.0) is False


def test_real_healing_detected():
    assert pm.is_damage_healing(-1.0001e-6) is True
    assert pm.is_damage_healing(-1.0e-5) is True
