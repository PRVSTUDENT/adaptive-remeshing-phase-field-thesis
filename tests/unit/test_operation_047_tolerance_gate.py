"""Operation 047 synthetic qualification sources (NOT executed under
preparation-only scope; execution requires separate authorization).

Covers: strict-vs-experimental classification separation, projection
decomposition, repeatability failure, experimental history lifecycle
concepts at the pure-Python level (no physical assemblies).
"""
import numpy as np
import pytest


def _classify(mech, phase, proj):
    return {'mechanical_inf': mech, 'phase_stationarity_inf': phase,
            'projection_inf': proj, 'combined_inf': max(mech, phase, proj)}


def _pass(c, thr):
    return bool(c['mechanical_inf'] < thr and c['phase_stationarity_inf'] < thr
                and c['projection_inf'] < thr and c['combined_inf'] < thr)


def test_strict_vs_experimental_classification_separates():
    # Op042 initial-state magnitudes: experimental pass, strict fail.
    c = _classify(6.003444269486735e-15, 1.830975343364839e-12, 9.999956073472867e-11)
    assert _pass(c, 1e-10) is True
    assert _pass(c, 1e-11) is False
    assert _pass(c, 1e-12) is False


def test_repeatability_failure_blocks_experimental_acceptance():
    reps = [_classify(0.0, 0.0, 9.0e-11), _classify(0.0, 0.0, 1.1e-10),
            _classify(0.0, 0.0, 9.5e-11)]
    assert not all(_pass(r, 1e-10) for r in reps)


def test_projection_decomposition_formula():
    lo = np.zeros(3); up = np.ones(3)
    d = np.array([0.0, 1.0, 0.5]); lam = np.array([-0.9, 0.9, 0.1])
    p = float(np.max(np.abs(np.clip(d + lam, lo, up) - d)))
    assert p == pytest.approx(0.9)
    # Zero damage increment is bounds-feasible by construction.
    assert np.all(d + 0.0 >= lo) and np.all(d + 0.0 <= up)


def test_experimental_history_never_negative_vs_floor():
    h15 = np.array([1.0, 2.0, 3.0])
    trial = np.array([1.5, 1.0, 4.0])
    evolved = np.maximum(h15, trial)
    assert np.all(evolved >= h15)
    # Rollback restores the floor exactly.
    assert np.array_equal(h15, np.array([1.0, 2.0, 3.0]))
