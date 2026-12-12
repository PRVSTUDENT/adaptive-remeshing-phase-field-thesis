"""Operation 034 synthetic qualification: executable Stage C entry (final).

Executes the ACTUAL production entry fragment by AST node extraction
(no source-string concatenation), with the shared exception identity and
scoped import resolution. Terminates extraction immediately after
out['stage_c_executed'] = True (before x0v initialization).
Genuinely synthetic only.
"""
import ast
import copy
import pathlib
import sys

import numpy as np
import pytest


def _extract_entry_nodes():
    src = pathlib.Path('scripts/validation/diagnose_1427568_consistent_coupled_newton.py').read_text(encoding='utf-8-sig')
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Try):
            body = node.body
            start = None
            for i, stmt in enumerate(body):
                seg = ast.get_source_segment(src, stmt) or ''
                if 'stage_c_entry_authorized as _entry_pred' in seg:
                    start = i
                    break
            if start is None:
                continue
            picked = []
            for stmt in body[start:]:
                picked.append(stmt)
                seg = ast.get_source_segment(src, stmt) or ''
                if "out['stage_c_executed'] = True" in seg:
                    break
                if 'x = x0v.copy()' in seg:
                    break
            assert any("out['stage_c_executed'] = True" in (ast.get_source_segment(src, s) or '') for s in picked)
            assert not any('x0v' in (ast.get_source_segment(src, s) or '') for s in picked)
            return copy.deepcopy(picked)
    raise AssertionError('entry fragment not found')


class _Boundary(Exception):
    pass


def _run_entry(token, fd_pass, nnz, equiv):
    nodes = _extract_entry_nodes()
    func = ast.FunctionDef(
        name='_entry_frag', args=ast.arguments(posonlyargs=[], args=[], kwonlyargs=[],
                                               kw_defaults=[], defaults=[]),
        body=nodes, decorator_list=[], returns=None)
    mod = ast.Module(body=[func], type_ignores=[])
    ast.fix_missing_locations(mod)
    ns = {
        'StageABBoundary': _Boundary,
        'STAGE_C_RELEASE_TOKEN': token,
        'STAGE_C_ACCEPTED_TOKENS': ('OP034_AUTHENTICATED_RELEASE',),
        'kv': {'directional_fd_pass': fd_pass,
               'kdu_suppression_demo': {'kdu_nnz_H15_floor': nnz},
               'residual_equivalence_pass': equiv},
        'out': {},
    }
    added = 'scripts/validation' not in sys.path
    if added:
        sys.path.insert(0, 'scripts/validation')
    try:
        exec(compile(mod, '<production-entry-fragment>', 'exec'), ns)
        ns['_entry_frag']()
        return ns['out']
    finally:
        if added:
            sys.path.remove('scripts/validation')


def test_T34_01_entry_fragment_import_order():
    out = _run_entry('OP034_AUTHENTICATED_RELEASE', True, 201200, True)
    assert out.get('stage_c_entry_gate') == 'PASS_STAGE_AB_AND_RELEASE_AUTHENTICATED'
    assert out.get('stage_c_executed') is True


def test_T34_02_entry_rejects_historical_and_missing_tokens():
    for tok in ('OP033_AUTHENTICATED_RELEASE', 'OP032_AUTHENTICATED_RELEASE',
                'OP031_AUTHENTICATED_RELEASE', '', 'WRONG'):
        with pytest.raises(_Boundary):
            _run_entry(tok, True, 201200, True)
    with pytest.raises(_Boundary):
        _run_entry('OP034_AUTHENTICATED_RELEASE', False, 201200, True)
    with pytest.raises(_Boundary):
        _run_entry('OP034_AUTHENTICATED_RELEASE', True, 0, True)
    with pytest.raises(_Boundary):
        _run_entry('OP034_AUTHENTICATED_RELEASE', True, 201200, False)


def test_T34_03_selected_branch_blocking_production_helpers():
    from scipy import sparse
    from scripts.validation.reduced_space_pdas_newton import (
        reduced_kkt_solve_full, full_backward_error)
    rng = np.random.default_rng(109)
    nu, npd = 4, 5
    Kuu = sparse.csr_matrix(rng.standard_normal((nu, nu)) + 4 * np.eye(nu))
    Kud = sparse.csr_matrix(rng.standard_normal((nu, npd)))
    Kdu = sparse.csr_matrix(rng.standard_normal((npd, nu)) * 0.8)
    Kdd = sparse.csr_matrix(rng.standard_normal((npd, npd)) + 3 * np.eye(npd))
    A_idx = np.array([1, 3])
    Ru = rng.standard_normal(nu); Rd = rng.standard_normal(npd); lam = rng.standard_normal(npd)
    bnd = np.where(np.isin(np.arange(npd), A_idx), 0.0, 0.0)
    d_fix = np.zeros(npd)
    dd_A = np.zeros(npd); dd_A[A_idx] = bnd[A_idx] - d_fix[A_idx]
    du, dd, dlam, diag = reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru, Rd, lam, A_idx, dd_A)
    assert np.max(np.abs(dlam[A_idx])) > 0
    Pd_s = sparse.diags(np.where(np.isin(np.arange(npd), A_idx), -1.0, 0.0))
    Pl_s = sparse.diags(np.where(np.isin(np.arange(npd), A_idx), 0.0, 1.0))
    Jsel = sparse.bmat([[Kuu, Kud, sparse.csr_matrix((nu, npd))],
                        [Kdu, Kdd, sparse.eye(npd)],
                        [sparse.csr_matrix((npd, nu)), Pd_s, Pl_s]], format='csc')
    Fp = lam.copy(); Fp[A_idx] = bnd[A_idx] - d_fix[A_idx]
    F = np.concatenate([Ru, Rd + lam, Fp])
    p = np.concatenate([du, dd, dlam])
    assert float(np.max(np.abs(Jsel @ p + F))) < 1e-10
    assert full_backward_error(Jsel, p, F) <= 1e-10


def test_T34_04_expected_status_is_audit_incomplete():
    import json
    m = json.loads(pathlib.Path('project_coordination/local_execution/method_c_case3_local_stagec_20261212_034.release-manifest.json').read_text(encoding='utf-8'))
    assert m['expected_scientific_status'] == 'COUPLED_RESIDUAL_PASS_AUDIT_INCOMPLETE'
    src = pathlib.Path('scripts/validation/diagnose_1427568_consistent_coupled_newton.py').read_text(encoding='utf-8-sig')
    assert 'COUPLED_RESIDUAL_PASS_AUDIT_INCOMPLETE' in src
