#!/usr/bin/env python3
"""Compare matching C01 DAT increments using reviewed thresholds (nodal phase DOF)."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
parser_path = ROOT / 'results/validation/cross_benchmark_resolution_v2/audit_g0_r1_1429277_seven_groups.py'
spec = importlib.util.spec_from_file_location('reference_dat_parser', parser_path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('reference', type=Path)
    cli.add_argument('candidate', type=Path)
    cli.add_argument('--output', type=Path, required=True)
    args = cli.parse_args()
    ref = module.parse_dat_increments(args.reference)
    test = module.parse_dat_increments(args.candidate)
    valid_ref = {k for k, v in ref.items() if v['rp'] and v['phys']}
    valid_test = {k for k, v in test.items() if v['rp'] and v['phys']}
    # Do not silently drop extra or missing accepted output states.
    errors = []
    if not valid_ref or valid_ref != valid_test:
        errors.append('missing_or_different_printed_step_increment_set')
    rows = []
    for key in sorted(valid_ref & valid_test):
        a, b = ref[key], test[key]
        if set(a['phys']) != set(b['phys']):
            errors.append(f'physical_node_set_mismatch:{key}')
            continue
        ar, br = a['rp']['rf2'], b['rp']['rf2']
        if ar == 0:
            rel = 0.0 if br == 0 else None
        else:
            rel = abs((br - ar) / ar)
        da = max(v[2] for v in a['phys'].values())
        db = max(v[2] for v in b['phys'].values())
        same_u2 = a['rp']['u2'] == b['rp']['u2']
        passed = same_u2 and rel is not None and rel <= 1e-6 and abs(db - da) <= 1e-7
        if not passed:
            errors.append(f'comparison_failure:{key}')
        rows.append({'step': key[0], 'increment': key[1], 'u2_reference': a['rp']['u2'],
                     'u2_r3': b['rp']['u2'], 'rf2_reference': ar, 'rf2_r3': br,
                     'rf2_relative_difference': rel, 'max_nodal_d_reference': da,
                     'max_nodal_d_r3': db, 'max_nodal_d_absolute_difference': abs(db - da), 'pass': passed})
    report = {'status': 'PASS' if not errors else 'FAIL', 'errors': errors,
              'reference_sha256': sha(args.reference), 'candidate_sha256': sha(args.candidate),
              'scope': 'Printed N_PHYS phase DOF U3 and N_RP RF2; not an integration-point SDV comparison',
              'thresholds': {'rf2_relative': 1e-6, 'max_nodal_d_absolute': 1e-7},
              'state_count': len(rows), 'rows': rows}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(report['status'], len(rows), 'matched printed states')
    return 0 if not errors else 2


if __name__ == '__main__':
    sys.exit(main())
