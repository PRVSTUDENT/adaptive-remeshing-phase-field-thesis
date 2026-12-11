"""Synthetic (offline, no-submission) test for adapter mode1-python-coupled-newton-v1.

Exercises mode1_execution_gate.validate_manifest only (deterministic, local). No HPC,
no qsub, no notification transport. Verifies:

  * a well-formed standalone Python coupled-Newton manifest is accepted;
  * placeholder entrypoints are rejected;
  * missing / modified immutable inputs are rejected;
  * missing runtime dependencies and incorrect runtime source hashes are rejected;
  * existing Abaqus adapters still hard-require the frozen UEL (no global relaxation).

Also emits the candidate manifest skeleton with real hashes for every staged artifact.
"""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'scripts' / 'hpc'))
import mode1_execution_gate as gate  # noqa: E402
from build_runtime_package import compute_closure  # noqa: E402

RUN = '/scratch9/pr21vyci/runs/mode1_python_coupled_newton'
PBS = 'submit_python_coupled_newton.pbs'
ENTRY = 'run_coupled_newton.py'
NOTIFY = 'job_notifications.sh'

PKG_DIR = REPO / 'models/pandey_kumar_mode1/313_method_c_case3_python_coupled_newton_hpc'

IMMUTABLE_BASENAMES = [
    'dc_ext_r1_step3_terminal_state_prebound.npz',
    'PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1.inp',
    'f42_mixed_uel_v3_r2_incr_u.for',
    'production_1427568_prebound_scientific_audit.json',
    'increment16_1427568_batch_release.json',
    'increment16_1427568_coupled_block.json',
    'increment16_1427568_feasible_blocks.json',
    'HND-METHODC-CASE3-1427568-COUPLED-BLOCK-20261210-001.user-pasted-response.json',
]


def canonical(cmd):
    return ' '.join(cmd.strip().split())


def expected_command(run, pbs):
    return ('powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\'
            'Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq ' + run + '/' + pbs + '"')


def sha(b):
    return hashlib.sha256(b).hexdigest()


def build(entrypoint_content, imm_inputs, runtime_files, dependency_files, hypothesis=True):
    cmd = expected_command(RUN, PBS)
    flat = {ENTRY: entrypoint_content, NOTIFY: b'notify', PBS: b'pbs'}
    flat.update(imm_inputs)
    files = {n: sha(c) for n, c in flat.items()}
    imm_hashes = {n: sha(c) for n, c in imm_inputs.items()}
    runtime_hashes = {rel: sha(c) for rel, c in runtime_files.items()}
    manifest = {
        'batch_name': 'MODE1_PYTHON_COUPLED_NEWTON',
        'max_submissions': 1,
        'automatic_retry': False,
        'adapter': 'mode1-python-coupled-newton-v1',
        'scientific_scope': 'MODE1',
        'technical_stage': 'PYTHON_COUPLED_NEWTON',
        'hypothesis': ('branch-preserving tangent verification' if hypothesis else None),
        'python_entrypoint': ENTRY,
        'immutable_inputs': imm_hashes,
        'runtime_source_hashes': runtime_hashes,
        'runtime_root': RUN + '/runtime',
        'files': files,
        'remote_run_dir': RUN,
        'jobs': [{
            'id': 'python_coupled_newton', 'pbs': PBS, 'command': cmd,
            'command_sha256': sha(canonical(cmd).encode()), 'max_submissions': 1,
            'depends_on': [], 'purpose': 'standalone python coupled newton',
            'cpus': 1, 'memory_gb': 16, 'walltime_hours': 4, 'queue': 'entry_imfdfkmq',
            'execution': 'single-rank serial', 'input': ENTRY,
            'dependency_files': dependency_files,
        }],
        'acceptance': {'python_coupled_newton': 'deterministic gate criteria'},
    }
    return manifest, flat, runtime_files


def write_staged(root, manifest, flat, runtime):
    pkg = root / 'models/pandey_kumar_mode1/pkg'
    pkg.mkdir(parents=True)
    for name, content in flat.items():
        (pkg / name).write_bytes(content)
    for rel, content in runtime.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
    (pkg / 'MANIFEST.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return pkg / 'MANIFEST.json'


def good_entrypoint():
    return b'import numpy\ndef main():\n    return 0\n'


def run_positive():
    imm = {'donor.npz': b'donor', 'deck.inp': b'deck', 'uel.for': b'uel'}
    runtime = {'scripts/validation/solver.py': b'solver',
               'models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/transfer.py': b'transfer'}
    deps = [ENTRY, 'donor.npz', 'deck.inp', 'uel.for']
    manifest, flat, runtime = build(good_entrypoint(), imm, runtime, deps)
    with tempfile.TemporaryDirectory() as td:
        mpath = write_staged(Path(td), manifest, flat, runtime)
        batch, key, files = gate.validate_manifest(str(mpath), Path(td))
        assert batch['adapter'] == 'mode1-python-coupled-newton-v1'
        assert 'donor.npz' in files
    return True


def expect_reject(label, manifest, flat, runtime):
    with tempfile.TemporaryDirectory() as td:
        mpath = write_staged(Path(td), manifest, flat, runtime)
        try:
            gate.validate_manifest(str(mpath), Path(td))
        except (ValueError, AssertionError) as err:
            return str(err)
        raise AssertionError(label + ' was accepted but should have been rejected')


def run_negatives():
    imm = {'donor.npz': b'donor', 'deck.inp': b'deck', 'uel.for': b'uel'}
    runtime = {'scripts/validation/solver.py': b'solver'}
    deps = [ENTRY, 'donor.npz', 'deck.inp', 'uel.for']

    # placeholder entrypoint
    m, f, r = build(b'PLACEHOLDER_ENTRYPOINT_SENTINEL = True\n', imm, runtime, deps)
    expect_reject('placeholder-entrypoint', m, f, r)

    # missing immutable input (declared but not staged)
    m, f, r = build(good_entrypoint(), imm, runtime, deps)
    m['immutable_inputs']['ghost.npz'] = sha(b'ghost')
    expect_reject('missing-immutable-input', m, f, r)

    # modified immutable input (declared hash != staged)
    m, f, r = build(good_entrypoint(), imm, runtime, deps)
    m['immutable_inputs']['donor.npz'] = '0' * 64
    expect_reject('modified-immutable-input', m, f, r)

    # missing runtime dependency (declared but not staged)
    m, f, r = build(good_entrypoint(), imm, runtime, deps)
    m['runtime_source_hashes']['scripts/validation/missing.py'] = sha(b'missing')
    expect_reject('missing-runtime-dependency', m, f, r)

    # incorrect runtime source hash
    m, f, r = build(good_entrypoint(), imm, runtime, deps)
    m['runtime_source_hashes']['scripts/validation/solver.py'] = '0' * 64
    expect_reject('incorrect-runtime-hash', m, f, r)

    # missing hypothesis
    m, f, r = build(good_entrypoint(), imm, runtime, deps, hypothesis=False)
    expect_reject('missing-hypothesis', m, f, r)


def run_abaqus_regression():
    flat = {ENTRY: b'x', NOTIFY: b'n', 'submit_M1_ABAQUS.pbs': b'p', 'M1_INPUT.inp': b'i', 'M1_DC.dat': b'd'}
    cmd = expected_command('/scratch9/pr21vyci/runs/mode1_regression_abaqus', 'submit_M1_ABAQUS.pbs')
    manifest = {
        'batch_name': 'MODE1_REGRESSION_ABAQUS', 'max_submissions': 1, 'automatic_retry': False,
        'adapter': 'mode1-qualified-batch-v2', 'scientific_scope': 'MODE1', 'technical_stage': 'C1-1',
        'files': {n: sha(c) for n, c in flat.items()},
        'remote_run_dir': '/scratch9/pr21vyci/runs/mode1_regression_abaqus',
        'jobs': [{
            'id': 'abaqus_regression', 'pbs': 'submit_M1_ABAQUS.pbs', 'command': cmd,
            'command_sha256': sha(canonical(cmd).encode()), 'max_submissions': 1, 'depends_on': [],
            'purpose': 'regression', 'cpus': 1, 'memory_gb': 8, 'walltime_hours': 1,
            'queue': 'entry_imfdfkmq', 'execution': 'single-rank serial', 'input': 'M1_INPUT.inp',
        }],
        'acceptance': {'abaqus_regression': 'frozen UEL required'},
    }
    reason = expect_reject('abaqus-missing-frozen-uel', manifest, flat, {})
    assert 'Frozen UEL' in reason, reason


def emit_candidate_manifest():
    def fh(name):
        return sha((PKG_DIR / name).read_bytes())

    files = {name: fh(name) for name in (ENTRY, NOTIFY, PBS)}
    files.update({n: fh(n) for n in IMMUTABLE_BASENAMES})
    imm = {n: fh(n) for n in IMMUTABLE_BASENAMES}
    runtime_hashes = {rel: sha((REPO / rel).read_bytes()) for rel in compute_closure()}
    cmd = expected_command(RUN, PBS)
    manifest = {
        'batch_name': 'MODE1_PYTHON_COUPLED_NEWTON', 'max_submissions': 1, 'hours_valid': 24,
        'automatic_retry': False, 'adapter': 'mode1-python-coupled-newton-v1',
        'scientific_scope': 'MODE1', 'technical_stage': 'PYTHON_COUPLED_NEWTON',
        'hypothesis': ('Branch-preserving consistent-history coupled-Newton tangent verification '
                       'on a frozen Case 3 increment-15 donor; deterministic Stage A/B only.'),
        'python_entrypoint': ENTRY, 'immutable_inputs': imm,
        'runtime_source_hashes': runtime_hashes, 'runtime_root': RUN + '/runtime',
        'files': files, 'remote_run_dir': RUN,
        'jobs': [{
            'id': 'python_coupled_newton', 'pbs': PBS, 'command': cmd,
            'command_sha256': sha(canonical(cmd).encode()), 'max_submissions': 1, 'depends_on': [],
            'purpose': 'Standalone Python coupled-Newton HPC experiment (4 h walltime ceiling)',
            'cpus': 1, 'memory_gb': 16, 'walltime_hours': 4, 'queue': 'entry_imfdfkmq',
            'execution': 'single-rank serial', 'input': ENTRY,
            'dependency_files': [ENTRY] + list(imm),
        }],
        'acceptance': {
            'python_coupled_newton': ('Branch-aware directional derivative verification passes; '
                                      'residual equivalence; deterministic iteration/assembly limits respected; '
                                      'no production restart claim.')
        },
        'execution_policy': ('Single named Python job. 4 h walltime is a scheduler ceiling, not '
                             'authorization to lift the solver iteration/assembly/backtracking caps.'),
        'staging_notes': ('PENDING AIDER FREEZE: the entrypoint and the two Aider-owned solver modules '
                          '(diagnostic + assembler) are placeholders until Aider completes; the manifest '
                          'is therefore rejected by the placeholder-entrypoint gate until they are replaced.'),
    }
    out = PKG_DIR / 'METHOD_C_PYTHON_COUPLED_NEWTON_AUTHORIZATION.json'
    out.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return out


def main():
    results = []
    for name, fn in (('positive', run_positive),
                     ('negatives', run_negatives),
                     ('abaqus-regression', run_abaqus_regression)):
        try:
            fn()
            results.append((name, 'PASS'))
        except Exception as err:  # noqa: BLE001
            results.append((name, 'FAIL: ' + str(err)))
    out = emit_candidate_manifest()
    print('SYNTHETIC_ADAPTER_TEST_RESULTS')
    for name, status in results:
        print('  %-18s %s' % (name, status))
    print('  candidate-manifest   -> %s' % out)
    ok = all(s == 'PASS' for _, s in results)
    print('OVERALL: %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
