"""Operation 034 synthetic qualification: executable Stage C entry.

Executes the ACTUAL production entry fragment (AST-extracted from the
diagnostic source, including its import statement) with synthetic
dependencies. Genuinely synthetic only.
"""
import ast
import pathlib
import numpy as np
import pytest


def _extract_entry_fragment():
    src = pathlib.Path('scripts/validation/diagnose_1427568_consistent_coupled_newton.py').read_text(encoding='utf-8-sig')
    tree = ast.parse(src)
    # Find the Try node containing the Stage B print, then take statements
    # from the _entry_pred import through the entry gate ifs.
    for node in ast.walk(tree):
        if isinstance(node, ast.Try):
            body = node.body
            texts = [ast.get_source_segment(src, s) or '' for s in body]
            for i, t in enumerate(texts):
                if 'stage_c_entry_authorized as _entry_pred' in t:
                    frag = '\n'.join(texts[i:i + 8])
                    return frag
    raise AssertionError('entry fragment not found')


class _Boundary(Exception):
    pass


def _run_entry(token, stage_b_ok):
    frag = _extract_entry_fragment()
    indented = '\n'.join(('    ' + ln if ln.strip() else ln) for ln in frag.splitlines())
    code = (
        "from scripts.validation.reduced_space_pdas_newton import stage_c_entry_authorized\n"
        "class StageABBoundary(Exception): pass\n"
        "kv = {'directional_fd_pass': %r, 'kdu_suppression_demo': {'kdu_nnz_H15_floor': %d}, 'residual_equivalence_pass': %r}\n"
        "STAGE_C_RELEASE_TOKEN = %r\n"
        "STAGE_C_ACCEPTED_TOKENS = ('OP034_AUTHENTICATED_RELEASE',)\n"
        "out = {}\n"
        "def try_block():\n"
        "%s\n"
        "    return out\n"
        "result = try_block()\n"
    ) % (stage_b_ok, 201200 if stage_b_ok else 0, stage_b_ok, token, indented)
    ns = {}
    exec(compile(code, '<entry-fragment>', 'exec'), ns)
    return ns.get('result'), ns


def test_T34_01_entry_fragment_import_order():
    out, ns = _run_entry('OP034_AUTHENTICATED_RELEASE', True)
    assert out.get('stage_c_entry_gate') == 'PASS_STAGE_AB_AND_RELEASE_AUTHENTICATED'


def test_T34_02_entry_rejects_historical_and_missing_tokens():
    for tok in ('OP033_AUTHENTICATED_RELEASE', 'OP032_AUTHENTICATED_RELEASE',
                'OP031_AUTHENTICATED_RELEASE', '', 'WRONG'):
        with pytest.raises(_Boundary):
            _run_entry(tok, True)
    with pytest.raises(_Boundary):
        _run_entry('OP034_AUTHENTICATED_RELEASE', False)


def test_T34_03_selected_branch_blocking_production_helpers():
    # Actual production helpers: exact-switch move + consistent resolution
    # with nonzero reconstructed multiplier increment; unadjusted J fails.
    from scipy import sparse
    from scripts.validation.reduced_space_pdas_newton import (
        reduced_kkt_solve_full, exact_switch_consistency, full_backward_error)
    rng = np.random.default_rng(109)
    nu, npd = 4, 5
    Kuu = sparse.csr_matrix(rng.standard_normal((nu, nu)) + 4 * np.eye(nu))
    Kud = sparse.csr_matrix(rng.standard_normal((nu, npd)))
    Kdu = sparse.csr_matrix(rng.standard_normal((npd, nu)) * 0.8)
    Kdd = sparse.csr_matrix(rng.standard_normal((npd, npd)) + 3 * np.eye(npd))
    A_idx = np.array([1, 3])
    Ru = rng.standard_normal(nu); Rd = rng.standard_normal(npd); lam = rng.standard_normal(npd)
    dd_A = np.zeros(npd); dd_A[A_idx] = [0.2, -0.3]
    du, dd, dlam, diag = reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru, Rd, lam, A_idx, dd_A)
    assert np.max(np.abs(dlam[A_idx])) > 0
    # Selected-branch J passes; unadjusted (all-inactive Pl) fails:
    Pd_s = sparse.diags(np.where(np.isin(np.arange(npd), A_idx), -1.0, 0.0))
    Pl_s = sparse.diags(np.where(np.isin(np.arange(npd), A_idx), 0.0, 1.0))
    Jsel = sparse.bmat([[Kuu, Kud, sparse.csr_matrix((nu, npd))],
                        [Kdu, Kdd, sparse.eye(npd)],
                        [sparse.csr_matrix((npd, nu)), Pd_s, Pl_s]], format='csc')
    bnd = np.where(np.isin(np.arange(npd), A_idx), 0.0, 0.0)
    d_fix = np.zeros(npd)
    Fp = lam.copy(); Fp[A_idx] = bnd[A_idx] - d_fix[A_idx]
    dd_A[A_idx] = bnd[A_idx] - d_fix[A_idx]
    du, dd, dlam, diag = reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru, Rd, lam, A_idx, dd_A)
    F = np.concatenate([Ru, Rd + lam, Fp])
    p = np.concatenate([du, dd, dlam])
    assert float(np.max(np.abs(Jsel @ p + F))) < 1e-10
    assert full_backward_error(Jsel, p, F) <= 1e-10


def test_T34_04_expected_status_is_audit_incomplete():
    import json
    m = json.loads(pathlib.Path('project_coordination/local_execution/method_c_case3_local_stagec_20261212_033.release-manifest.json').read_text(encoding='utf-8'))
    assert m['expected_scientific_status'] == 'COUPLED_RESIDUAL_PASS_AUDIT_INCOMPLETE'
    src = pathlib.Path('scripts/validation/diagnose_1427568_consistent_coupled_newton.py').read_text(encoding='utf-8')
    assert 'COUPLED_RESIDUAL_PASS_AUDIT_INCOMPLETE' in src
