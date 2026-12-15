# -*- coding: utf-8 -*-
"""Read-only native gate check of the C07 R2 manifest (no ledger write, no PBS).

Calls mode1_execution_gate.validate_manifest() exactly as the qualified
entrypoint would, and reports the result. It never calls prepare()/reserve()
so no reservation is consumed and nothing is submitted.
"""

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
GATE = ROOT / 'scripts' / 'hpc' / 'mode1_execution_gate.py'
MANIFEST = ROOT / 'models' / 'pandey_kumar_mode1' / '325_c22_restart_investigation' / 'prospective_prep' / 'C3_PROSP_C07_AUTHORIZATION_R2.json'


def main():
    spec = importlib.util.spec_from_file_location('c07_gate_probe', GATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        batch, key, files = module.validate_manifest(MANIFEST, root=ROOT)
    except Exception as exc:
        print(json.dumps({'validate_manifest': 'FAIL', 'error': str(exc)}, indent=2))
        return 1
    print(json.dumps({'validate_manifest': 'PASS', 'manifest_key_sha256': key.upper(),
                      'files_verified': sorted(files), 'jobs': [j['id'] for j in batch['jobs']]}, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
