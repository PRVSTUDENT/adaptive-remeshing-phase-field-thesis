#!/usr/bin/env python3
"""Build distinct 36h R3 packages using the already-reviewed fixed decks."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217'

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()

def main(case):
    source = BASE / ('benchmark_candidates/case4' if case == 'case4' else 'benchmark_candidates_refined/case3')
    target = BASE / 'benchmark_36h' / case
    if target.exists():
        raise RuntimeError('Refusing to overwrite ' + str(target))
    target.mkdir(parents=True)
    for fn in ('CANDIDATE_AUDIT.json', f'PK_NORMAL_R3_{case.upper()}.inp', 'cb_obstacle_v1.txt', 'cb_obstacle_v1.sha256'):
        shutil.copyfile(source / fn, target / fn)
    original = (ROOT / 'scripts/analysis/normal_baseline_r3_packages.py').read_text(encoding='utf-8')
    replacements = {
        "BASE / 'benchmark_candidates' / case": "BASE / 'benchmark_36h' / case",
        "f'PK_NORM_R3_{case.upper()}_EQ'": "f'PK_NORM_R3_{case.upper()}_36H_EQ'",
        "f'NORMAL_BASELINE_R3_{case.upper()}'": "f'NORMAL_BASELINE_R3_{case.upper()}_36H'",
        "f'/scratchtemp/pr21vyci/runs/mode1_normal_r3_{case}_{kind}'": "f'/scratchtemp/pr21vyci/runs/mode1_normal_r3_{case}_36h_{kind}'",
        "f'NORMAL_BASELINE_R3_{case.upper()}_{kind.upper()}_V1'": "f'NORMAL_BASELINE_R3_{case.upper()}_36H_{kind.upper()}_V1'",
        "'#PBS -l walltime=12:00:00'": "'#PBS -l walltime=36:00:00'",
        "'--wall-s 42900'": "'--wall-s 129300'",
        "walltime_hours=1 if kind == 'dc' else 12": "walltime_hours=1 if kind == 'dc' else 36",
    }
    for old, new in replacements.items():
        if original.count(old) != 1:
            raise RuntimeError('Unexpected template match: ' + old)
        original = original.replace(old, new)
    ns = {'__file__': str(ROOT / 'scripts/analysis/normal_baseline_r3_packages.py'), '__name__': 'derived_36h'}
    exec(compile(original, ns['__file__'], 'exec'), ns)
    sys.argv = [sys.argv[0], case]
    ns['main']()
    for kind in ('dc', 'solve'):
        deck = f'PK_NORMAL_R3_{case.upper()}.inp'
        assert sha(source / kind / deck) == sha(target / kind / deck)
        uel = 'f42_mixed_uel_committed_obstacle_exp_v5_r3.for'
        assert sha(source / kind / uel) == sha(target / kind / uel)

if __name__ == '__main__':
    for case in sys.argv[1:]:
        if case not in ('case4', 'case3'):
            raise ValueError(case)
        main(case)
