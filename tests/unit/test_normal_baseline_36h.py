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

@pytest.mark.parametrize('case', ['case4', 'case3'])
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
