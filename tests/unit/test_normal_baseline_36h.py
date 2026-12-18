"""Full validation for the exact 36-hour benchmark contracts; no HPC calls."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('normal36gate', ROOT / 'scripts/hpc/mode1_execution_gate.py')
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
BASE = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_36h'

@pytest.mark.parametrize('case', ['case4', 'case3', 'case2'])
def test_complete_solve_manifest(case):
    folder = BASE / case / 'solve'
    manifest = next(folder.glob('*_MANIFEST.json'))
    # Full validation includes the trusted profile and hashes of every staged file.
    gate.validate_manifest(manifest, ROOT)

def test_unrelated_pinned_36h_profile_rejected():
    folder = BASE / 'case4' / 'solve'
    manifest = next(folder.glob('*_MANIFEST.json'))
    batch = json.loads(manifest.read_text(encoding='utf-8'))
    original_id = batch['g0_qualification_contract']
    other_id = 'TEST_UNRELATED_36H_PROFILE'
    batch['g0_qualification_contract'] = other_id
    prof = copy.deepcopy(gate.g0exp5.G0_PROFILES[original_id])
    prof['contract_id'] = other_id
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', dir=folder, encoding='utf-8', delete=False) as f:
        path = Path(f.name)
        json.dump(batch, f)
    try:
        prof['manifest_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest().upper()
        gate.g0exp5.G0_PROFILES[other_id] = prof
        with pytest.raises(ValueError, match='walltime exceeds contract limit'):
            gate.validate_manifest(path, ROOT)
    finally:
        gate.g0exp5.G0_PROFILES.pop(other_id, None)
        path.unlink()

def test_case2_36h_dc_and_solve_walltime_binding():
    # The 36-hour exception must apply to the exact SOLVE contract only; the
    # paired 1-hour datacheck and any foreign contract keep the 12-hour limit.
    solve_manifest = next((BASE / 'case2' / 'solve').glob('*_MANIFEST.json'))
    solve_batch = json.loads(solve_manifest.read_text(encoding='utf-8'))
    solve_job = solve_batch['jobs'][0]
    assert gate.normal_baseline_walltime_limit(solve_batch, solve_job, True) == 36

    dc_manifest = next((BASE / 'case2' / 'dc').glob('*_MANIFEST.json'))
    dc_batch = json.loads(dc_manifest.read_text(encoding='utf-8'))
    dc_job = dc_batch['jobs'][0]
    assert gate.normal_baseline_walltime_limit(dc_batch, dc_job, True) == 12

    foreign = copy.deepcopy(solve_batch)
    foreign['g0_qualification_contract'] = 'NORMAL_BASELINE_R3_CASE2R2_SOLVE_V1'
    assert gate.normal_baseline_walltime_limit(foreign, solve_job, True) == 12


def test_case2_36h_concurrency_exemption_is_exact_contract_only():
    # The owner's no-job-count-limit instruction is reconciled narrowly: only
    # the two exact registered Case 2 36h contracts may exceed four active jobs.
    for cid in ('NORMAL_BASELINE_R3_CASE2R2_36H_DC_V1', 'NORMAL_BASELINE_R3_CASE2R2_36H_SOLVE_V1'):
        assert gate.benchmark_36h_parallel_approved(
            {'adapter': gate.G0_EXP5_ADAPTER, 'g0_qualification_contract': cid})
        assert not gate.benchmark_36h_parallel_approved(
            {'adapter': 'unrelated', 'g0_qualification_contract': cid})
    for cid in ('NORMAL_BASELINE_R3_CASE2R2_SOLVE_V1', 'NORMAL_BASELINE_R3_CASE3_36H_SOLVE_V1'):
        assert not gate.benchmark_36h_parallel_approved(
            {'adapter': gate.G0_EXP5_ADAPTER, 'g0_qualification_contract': cid})


def test_case2_36h_package_is_deck_identical_to_correction():
    correction = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_candidates_refined/case2_correction'
    for kind in ('dc', 'solve'):
        new = BASE / 'case2' / kind / 'PK_NORMAL_R3_CASE2.inp'
        old = correction / kind / 'PK_NORMAL_R3_CASE2.inp'
        assert hashlib.sha256(new.read_bytes()).hexdigest() == hashlib.sha256(old.read_bytes()).hexdigest() == \
            '929c466d44f5d4e2bbd83d72e2995bf4a2e7047ae5be1a51b180567fc38717b3'
