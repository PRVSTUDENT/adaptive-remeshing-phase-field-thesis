#!/usr/bin/env python3
"""Offline checks for the R3 capacity-only experiment and exact C01 contracts."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'results/validation/cross_benchmark_resolution_v2/scripts'))
from build_exp_v5_and_verify import recompute_and_embed_anchor

src = root / 'models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r2_seven_hole_v6_cosine_entryq/dc/f42_mixed_uel_committed_obstacle_exp_v5_r2.for'
dest = root / 'models/pandey_kumar_mode1/normal_baseline_20261217/f42_mixed_uel_committed_obstacle_exp_v5_r3.for'
r2 = src.read_bytes()
assert hashlib.sha256(r2).hexdigest() == '3dce168bb5658db6d8a2a150dd84772459b91e7ff4abb806834942fd24cf8e35'
assert r2.count(b'N_CAPACITY=150000') == 16
expected, anchor = recompute_and_embed_anchor(r2.replace(b'N_CAPACITY=150000', b'N_CAPACITY=400000').decode('latin-1'))
assert expected.encode('latin-1') == dest.read_bytes()
assert anchor == 'E76B563DAF3817B7392A6194A6CF56056EB9032C0F78C352BF2E13AD715953B5'
assert hashlib.sha256(dest.read_bytes()).hexdigest() == '0f8649330769c1be515f52684cdd27e36ea668cb244dab68810298c7abb24e4a'
spec = importlib.util.spec_from_file_location('trust', root / 'scripts/hpc/exp_v5_g0_patch_trust_root.py')
trust = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trust)
spec_pf = importlib.util.spec_from_file_location('preflight', root / 'scripts/hpc/preflight_package49_authorization.py')
preflight = importlib.util.module_from_spec(spec_pf)
spec_pf.loader.exec_module(preflight)
spec_gate = importlib.util.spec_from_file_location('gate', root / 'scripts/hpc/mode1_execution_gate.py')
gate = importlib.util.module_from_spec(spec_gate)
spec_gate.loader.exec_module(gate)
base = dest.parent / 'regression_c2_c01'
for stage in ('dc', 'solve'):
    paths = list((base / stage).glob('*_MANIFEST.json'))
    assert len(paths) == 1
    man = json.loads(paths[0].read_text(encoding='utf-8'))
    for name, digest in man['files'].items():
        assert hashlib.sha256((paths[0].parent / name).read_bytes()).hexdigest() == digest
    trust.validate_g0_manifest(man, man['files'], man['jobs'][0], paths[0])
    gate.validate_manifest(paths[0], root=root)
    pf = preflight.G0_EXP5_PREFLIGHT_PROFILES[man['g0_qualification_contract']]
    assert pf['manifest_sha'] == hashlib.sha256(paths[0].read_bytes()).hexdigest().upper()
    assert pf['uel_sha'] == man['uel_sha256'] and pf['job'] == man['jobs'][0]['id']
    if stage == 'solve':
        dc = list((base / 'dc').glob('*_MANIFEST.json'))[0]
        assert pf['dc_manifest_sha'] == hashlib.sha256(dc.read_bytes()).hexdigest().upper()
        assert man['predecessor_dc_manifest_sha256'] == hashlib.sha256(dc.read_bytes()).hexdigest()
    print(stage, 'exact manifest validation PASS')
print('capacity/anchor-only source audit PASS')
for case in ('case2', 'case4', 'case3'):
    for stage in ('dc', 'solve'):
        path = next((dest.parent / 'benchmark_candidates' / case / stage).glob('*_MANIFEST.json'))
        gate.validate_manifest(path, root=root)
        man = json.loads(path.read_text(encoding='utf-8'))
        pf = preflight.G0_EXP5_PREFLIGHT_PROFILES[man['g0_qualification_contract']]
        assert pf['manifest_sha'] == hashlib.sha256(path.read_bytes()).hexdigest().upper()
        print(case, stage, 'controller manifest PASS', flush=True)
