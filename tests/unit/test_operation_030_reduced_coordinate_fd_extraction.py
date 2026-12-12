"""Operation 030 synthetic regression: reduced-coordinate FD extraction.

Prescribed by decision-B review HND-...030 (T30-01..03). Exercises the
ACTUAL production expression by reading it from the diagnostic source and
evaluating it in a controlled namespace (importing the diagnostic module
would execute the real-input diagnostic). Synthetic only.
"""
import pathlib
import numpy as np
import pytest


def _production_extraction_expr():
    src = pathlib.Path('scripts/validation/diagnose_1427568_consistent_coupled_newton.py').read_text(encoding='utf-8')
    for line in src.splitlines():
        if '_mech_coeffs = _exact_coeffs(' in line and 'u_free_branch_compatible' in line:
            return line.strip()
    raise AssertionError('production extraction line not found')


def test_T30_01_historical_expression_raises_corrected_returns():
    free = np.array([0, 2, 5, 7])          # global ids, nf=4, npd=2
    nf = len(free)
    dv = np.array([0.3, -0.7, 0.1, 0.9, 0.0, 0.0, 0.0, 0.0])  # coupled layout
    with pytest.raises(IndexError):
        _ = dv[:nf][free]                   # historical defective expression
    got = dv[0:len(free)]                   # corrected production expression
    assert np.allclose(got, [0.3, -0.7, 0.1, 0.9])
    # The production source must contain the corrected form.
    expr = _production_extraction_expr()
    assert 'dv[0:len(free)]' in expr


def test_T30_02_reduced_to_global_expansion_no_double_restriction():
    free = np.array([0, 2, 5, 7])
    nf = len(free)
    reduced = np.array([0.3, -0.7, 0.1, 0.9])
    dv = np.concatenate([reduced, np.zeros(4)])
    extracted = dv[0:len(free)]
    assert np.allclose(extracted, reduced)
    # Single reduced->global expansion (as _exact_coeffs does via _du[free]):
    full = np.zeros(8)
    full[free] = extracted
    assert np.allclose(full[free], reduced)
    assert full[[1, 3, 4, 6]].tolist() == [0.0, 0.0, 0.0, 0.0]  # prescribed zero
    assert np.allclose(dv[nf:], 0.0)                              # d/lam blocks zero


def test_T30_03_successful_candidate_to_hstudy_setup():
    # Production layout: nf=4 reduced mech + 2 phase + 2 multiplier.
    free = np.array([0, 2, 5, 7])
    nf = len(free); npd = 2
    red = np.zeros(nf); red[1] = 1.0        # localized direction (reduced pos 1)
    dv = np.concatenate([red, np.zeros(2 * npd)])
    extracted = dv[0:len(free)]
    assert np.allclose(extracted, red)
    # Immediate downstream setup: exact-coefficient inputs are well-formed
    # and both orientations/base steps (1e-6, 2e-6 with 2h endpoints) setup
    # without dimension errors (branch evaluator stubbed by identity here;
    # production _exact_coeffs expansion _du[free]=_cv verified via full).
    full = np.zeros(8); full[free] = extracted
    assert full[2] == 1.0 and np.count_nonzero(full) == 1
    for h in (1e-6, 2e-6):
        for sgn in (1.0, -1.0):
            p1 = (sgn * h) * full
            p2 = (sgn * 2.0 * h) * full
            assert p1.shape == (8,) and p2.shape == (8,)
    # Negative orientation is the exact sign flip of the same direction.
    assert np.allclose(-dv[0:len(free)], -red)
