"""Full validation for the exact R3 normal-benchmark longq (168h) contracts; no HPC calls."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_longq'
SRC = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_36h'

CASES = {
    'case4': {'deck': 'PK_NORMAL_R3_CASE4.inp',
              'dc_manifest': 'M1_PK_NORM_R3_CASE4_LONGQ_EQ_DC_MANIFEST.json',
              'solve_manifest': 'M1_PK_NORM_R3_CASE4_LONGQ_EQ_MANIFEST.json',
              'solve_pbs': 'submit_PK_NORM_R3_CASE4_LONGQ_EQ.pbs',
              'dc_pbs': 'submit_PK_NORM_R3_CASE4_LONGQ_EQ_DC.pbs',
              'dc_cid': 'NORMAL_BASELINE_R3_CASE4_LONGQ_DC_V1',
              'solve_cid': 'NORMAL_BASELINE_R3_CASE4_LONGQ_SOLVE_V1',
              'src_cid': 'NORMAL_BASELINE_R3_CASE4_36H_SOLVE_V1'},
    'case3': {'deck': 'PK_NORMAL_R3_CASE3.inp',
              'dc_manifest': 'M1_PK_NORM_R3_CASE3_LONGQ_EQ_DC_MANIFEST.json',
              'solve_manifest': 'M1_PK_NORM_R3_CASE3_LONGQ_EQ_MANIFEST.json',
              'solve_pbs': 'submit_PK_NORM_R3_CASE3_LONGQ_EQ.pbs',
              'dc_pbs': 'submit_PK_NORM_R3_CASE3_LONGQ_EQ_DC.pbs',
              'dc_cid': 'NORMAL_BASELINE_R3_CASE3_LONGQ_DC_V1',
              'solve_cid': 'NORMAL_BASELINE_R3_CASE3_LONGQ_SOLVE_V1',
              'src_cid': 'NORMAL_BASELINE_R3_CASE3_36H_SOLVE_V1'},
    'case2': {'deck': 'PK_NORMAL_R3_CASE2.inp',
              'dc_manifest': 'M1_PK_NORM_R3_CASE2R2_LONGQ_EQ_DC_MANIFEST.json',
              'solve_manifest': 'M1_PK_NORM_R3_CASE2R2_LONGQ_EQ_MANIFEST.json',
              'solve_pbs': 'submit_PK_NORM_R3_CASE2R2_LONGQ_EQ.pbs',
              'dc_pbs': 'submit_PK_NORM_R3_CASE2R2_LONGQ_EQ_DC.pbs',
              'dc_cid': 'NORMAL_BASELINE_R3_CASE2R2_LONGQ_DC_V1',
              'solve_cid': 'NORMAL_BASELINE_R3_CASE2R2_LONGQ_SOLVE_V1',
              'src_cid': 'NORMAL_BASELINE_R3_CASE2R2_36H_SOLVE_V1'},
}


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


@pytest.mark.parametrize('case', ['case4', 'case3', 'case2'])
def test_longq_byte_identical_inputs(case):
    cfg = CASES[case]
    for kind in ('dc', 'solve'):
        for fn in (cfg['deck'], 'f42_mixed_uel_committed_obstacle_exp_v5_r3.for',
                   'cb_obstacle_v1.txt', 'cb_obstacle_v1.sha256',
                   'job_notifications.sh', 'n2_execution_guard.py'):
            assert sha(BASE / case / kind / fn) == sha(SRC / case / kind / fn), f'{case}/{kind}/{fn} mismatch'


@pytest.mark.parametrize('case', ['case4', 'case3', 'case2'])
def test_longq_manifests_pass_gate_and_trust_root(case):
    cfg = CASES[case]
    gate = load('gate_longq_' + case, 'scripts/hpc/mode1_execution_gate.py')
    trust = load('trust_longq_' + case, 'scripts/hpc/exp_v5_g0_patch_trust_root.py')
    dc_path = BASE / case / 'dc' / cfg['dc_manifest']
    solve_path = BASE / case / 'solve' / cfg['solve_manifest']

    dc_batch, _, dc_files = gate.validate_manifest(dc_path, ROOT)
    assert dc_batch['jobs'][0]['walltime_hours'] == 1
    assert dc_batch['jobs'][0]['queue'] == 'entryq'
    assert dc_batch['g0_qualification_contract'] == cfg['dc_cid']
    trust.validate_g0_manifest(dc_batch, dc_files, dc_batch['jobs'][0], dc_path)

    solve_batch, _, solve_files = gate.validate_manifest(solve_path, ROOT)
    assert solve_batch['jobs'][0]['walltime_hours'] == 168
    assert solve_batch['jobs'][0]['queue'] == 'entryq'
    assert solve_batch['g0_qualification_contract'] == cfg['solve_cid']
    assert solve_batch['predecessor_dc_manifest_sha256'].upper() == sha(dc_path)
    trust.validate_g0_manifest(solve_batch, solve_files, solve_batch['jobs'][0], solve_path)

    pbs = (BASE / case / 'solve' / cfg['solve_pbs']).read_text(encoding='utf-8')
    assert '#PBS -l walltime=168:00:00' in pbs
    assert '--wall-s 604500' in pbs
    assert '#PBS -q entryq' in pbs
    dc_pbs = (BASE / case / 'dc' / cfg['dc_pbs']).read_text(encoding='utf-8')
    assert '#PBS -l walltime=01:00:00' in dc_pbs


@pytest.mark.parametrize('case', ['case4', 'case3', 'case2'])
def test_longq_walltime_exception_exact_only(case):
    cfg = CASES[case]
    gate = load('gate_longq_wt_' + case, 'scripts/hpc/mode1_execution_gate.py')
    solve_batch = json.loads((BASE / case / 'solve' / cfg['solve_manifest']).read_text(encoding='utf-8'))
    assert gate.normal_baseline_walltime_limit(solve_batch, solve_batch['jobs'][0], True) == 168
    dc_batch = json.loads((BASE / case / 'dc' / cfg['dc_manifest']).read_text(encoding='utf-8'))
    assert gate.normal_baseline_walltime_limit(dc_batch, dc_batch['jobs'][0], True) == 12
    # The unchanged 36h contract keeps its 36h limit, never 168h.
    src_batch = json.loads((SRC / case / 'solve' / cfg['solve_manifest'].replace('LONGQ', '36H')).read_text(encoding='utf-8'))
    assert gate.normal_baseline_walltime_limit(src_batch, src_batch['jobs'][0], True) == 36


def test_unrelated_168h_profile_rejected_by_trust_root():
    trust = load('trust_longq_rej', 'scripts/hpc/exp_v5_g0_patch_trust_root.py')
    src_path = SRC / 'case4' / 'solve' / 'M1_PK_NORM_R3_CASE4_36H_EQ_MANIFEST.json'
    other_batch = json.loads(src_path.read_text(encoding='utf-8'))
    other_job = copy.deepcopy(other_batch['jobs'][0])
    other_job['walltime_hours'] = 168
    prof = copy.deepcopy(trust.G0_PROFILES['NORMAL_BASELINE_R3_CASE4_36H_SOLVE_V1'])
    prof['walltime_hours'] = 168
    orig = trust.G0_PROFILES['NORMAL_BASELINE_R3_CASE4_36H_SOLVE_V1']
    try:
        trust.G0_PROFILES['NORMAL_BASELINE_R3_CASE4_36H_SOLVE_V1'] = prof
        with pytest.raises(ValueError, match='walltime'):
            trust.validate_g0_manifest(other_batch, other_batch['files'], other_job, src_path)
    finally:
        trust.G0_PROFILES['NORMAL_BASELINE_R3_CASE4_36H_SOLVE_V1'] = orig


def test_longq_parallel_exemption_exact_only():
    gate = load('gate_longq_par', 'scripts/hpc/mode1_execution_gate.py')
    pf = load('pf_longq_par', 'scripts/hpc/preflight_package49_authorization.py')
    adapter = gate.G0_EXP5_ADAPTER
    longq_ids = []
    for cfg in CASES.values():
        longq_ids += [cfg['dc_cid'], cfg['solve_cid']]
    for cid in longq_ids:
        assert gate.benchmark_36h_parallel_approved({'adapter': adapter, 'g0_qualification_contract': cid})
        assert pf.benchmark_36h_parallel_approved(adapter, cid)
        assert not gate.benchmark_36h_parallel_approved({'adapter': 'mode1-qualified-batch-v2', 'g0_qualification_contract': cid})
        assert not pf.benchmark_36h_parallel_approved('mode1-qualified-batch-v2', cid)
    assert not gate.benchmark_36h_parallel_approved({'adapter': adapter, 'g0_qualification_contract': 'NORMAL_BASELINE_R3_CASE3_SOLVE_V1'})
    assert not pf.benchmark_36h_parallel_approved(adapter, 'NORMAL_BASELINE_R3_CASE4_SOLVE_V1')
