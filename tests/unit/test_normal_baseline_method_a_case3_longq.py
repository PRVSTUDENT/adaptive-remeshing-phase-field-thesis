import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/method_a_r3/case3_longq'
SRC = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/method_a_r3/case3/candidate'


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def test_method_a_case3_longq_byte_identical_inputs():
    for kind in ('dc', 'solve'):
        for fn in ('PK_NORMAL_R3_METHODA3.inp',
                   'f42_mixed_uel_committed_obstacle_exp_v5_r3.for',
                   'cb_obstacle_v1.txt', 'cb_obstacle_v1.sha256',
                   'job_notifications.sh', 'n2_execution_guard.py'):
            assert sha(PKG / kind / fn) == sha(SRC / kind / fn), f'{kind}/{fn} mismatch'


def test_method_a_case3_longq_manifests_pass_gate_and_trust_root():
    gate = load('gate_longq', 'scripts/hpc/mode1_execution_gate.py')
    trust = load('trust_longq', 'scripts/hpc/exp_v5_g0_patch_trust_root.py')
    dc_path = PKG / 'dc/M1_PK_NORM_R3_METHODA3_LONGQ_EQ_DC_MANIFEST.json'
    solve_path = PKG / 'solve/M1_PK_NORM_R3_METHODA3_LONGQ_EQ_MANIFEST.json'

    dc_batch, _, dc_files = gate.validate_manifest(dc_path, ROOT)
    assert dc_batch['jobs'][0]['walltime_hours'] == 1
    assert dc_batch['jobs'][0]['queue'] == 'entryq'
    trust.validate_g0_manifest(dc_batch, dc_files, dc_batch['jobs'][0], dc_path)

    solve_batch, _, solve_files = gate.validate_manifest(solve_path, ROOT)
    assert solve_batch['jobs'][0]['walltime_hours'] == 168
    assert solve_batch['jobs'][0]['queue'] == 'entryq'
    assert solve_batch['predecessor_dc_manifest_sha256'].upper() == sha(dc_path)
    trust.validate_g0_manifest(solve_batch, solve_files, solve_batch['jobs'][0], solve_path)

    pbs = (PKG / 'solve/submit_PK_NORM_R3_METHODA3_LONGQ_EQ.pbs').read_text(encoding='utf-8')
    assert '#PBS -l walltime=168:00:00' in pbs
    assert '--wall-s 604500' in pbs
    assert '#PBS -q entryq' in pbs


def test_unrelated_168h_profile_rejected_by_gate_and_trust_root():
    gate = load('gate_longq_rej', 'scripts/hpc/mode1_execution_gate.py')
    trust = load('trust_longq_rej', 'scripts/hpc/exp_v5_g0_patch_trust_root.py')
    other_path = SRC / 'solve/M1_PK_NORM_R3_METHODA3_EQ_MANIFEST.json'
    other_batch = json.loads(other_path.read_text(encoding='utf-8'))
    other_job = copy.deepcopy(other_batch['jobs'][0])
    other_job['walltime_hours'] = 168
    assert gate.normal_baseline_walltime_limit(other_batch, other_job, True) == 12

    prof = copy.deepcopy(trust.G0_PROFILES['NORMAL_BASELINE_R3_METHODA3_SOLVE_V1'])
    prof['walltime_hours'] = 168
    orig = trust.G0_PROFILES['NORMAL_BASELINE_R3_METHODA3_SOLVE_V1']
    try:
        trust.G0_PROFILES['NORMAL_BASELINE_R3_METHODA3_SOLVE_V1'] = prof
        with pytest.raises(ValueError, match='walltime'):
            trust.validate_g0_manifest(other_batch, other_batch['files'], other_job, other_path)
    finally:
        trust.G0_PROFILES['NORMAL_BASELINE_R3_METHODA3_SOLVE_V1'] = orig


def test_method_a_case3_longq_parallel_exemption_exact_only():
    gate = load('gate_par_longq', 'scripts/hpc/mode1_execution_gate.py')
    pf = load('pf_par_longq', 'scripts/hpc/preflight_package49_authorization.py')
    adapter = gate.G0_EXP5_ADAPTER
    for cid in ('NORMAL_BASELINE_R3_METHODA3_LONGQ_DC_V1', 'NORMAL_BASELINE_R3_METHODA3_LONGQ_SOLVE_V1'):
        assert gate.method_a_parallel_approved({'adapter': adapter, 'g0_qualification_contract': cid})
        assert pf.method_a_parallel_approved(adapter, cid)
        assert not gate.method_a_parallel_approved({'adapter': 'mode1-qualified-batch-v2', 'g0_qualification_contract': cid})
        assert not pf.method_a_parallel_approved('mode1-qualified-batch-v2', cid)
    assert not gate.method_a_parallel_approved({'adapter': adapter, 'g0_qualification_contract': 'NORMAL_BASELINE_R3_CASE3_SOLVE_V1'})
    assert not pf.method_a_parallel_approved(adapter, 'NORMAL_BASELINE_R3_CASE3_SOLVE_V1')
