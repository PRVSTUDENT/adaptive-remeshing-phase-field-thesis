"""Pinned-checkout Stage A/B launcher; preparation only until qualified.

The independent parent enforces the wall limit even when the child is in native
code. It records terminal evidence on timeout and does not promote state arrays.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

# The controller must continue to reject this candidate until its adapter,
# independent watchdog, input closure and review have all been qualified.
PLACEHOLDER_ENTRYPOINT_SENTINEL = True

LIMIT_SECONDS = 600
INPUT_NAMES = (
    'dc_ext_r1_step3_terminal_state_prebound.npz',
    'PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1.inp',
    'f42_mixed_uel_v3_r2_incr_u.for',
    'production_1427568_prebound_scientific_audit.json',
    'increment16_1427568_batch_release.json',
    'increment16_1427568_coupled_block.json',
    'increment16_1427568_feasible_blocks.json',
    'HND-METHODC-CASE3-1427568-COUPLED-BLOCK-20261210-001.user-pasted-response.json',
)


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def command(*args, cwd=None):
    return subprocess.run(args, cwd=cwd, check=True, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.strip()


def authenticate_diagnostic_evidence(attempt):
    evidence = attempt / 'increment16_1427568_consistent_coupled_newton_r3.json'
    manifest = attempt / 'increment16_1427568_consistent_coupled_newton_r3_manifest.json'
    result = json.loads(evidence.read_text(encoding='utf-8'))
    proof = json.loads(manifest.read_text(encoding='utf-8'))
    jv = result.get('jacobian_verification') or {}
    pf = result.get('preflight') or {}
    if proof.get('evidence_json_sha256', '').lower() != sha(evidence):
        raise ValueError('Evidence/manifest hash disagreement')
    mandatory = {
        'status': 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW',
        'stage_c_executed': False,
        'coupled_linear_solves_used': 0,
        'immutable_inputs_unchanged_final': True,
        'committed_history_immutable_final': True,
    }
    for key, expected in mandatory.items():
        if result.get(key) != expected:
            raise ValueError('Missing or inconsistent mandatory field: ' + key)
    assembly = result.get('assembly_calls_used')
    if type(assembly) is not int or not 0 <= assembly <= 200:
        raise ValueError('Assembly accounting out of bounds')
    # Phase-preflight accounting within the 500-iteration budget.
    preflight_solves = pf.get('preflight_solves_used')
    if type(preflight_solves) is not int or not 0 <= preflight_solves <= 500:
        raise ValueError('Phase-preflight accounting out of bounds')
    # Predecessor reproduction: fixed-quadratic identity match and phase pass.
    if pf.get('identities_match') is not True or pf.get('phase_pass') is not True:
        raise ValueError('Predecessor reproduction not established')
    if jv.get('directional_fd_pass') is not True or jv.get('residual_equivalence_pass') is not True:
        raise ValueError('Jacobian directional or residual-equivalence gate not passed')
    # Complete Jacobian block coverage gate: every required block must be nonzero.
    coverage = jv.get('nonzero_selected_block_coverage') or {}
    required_coverage = jv.get('required_nonzero_selected_block_coverage') or []
    if required_coverage and not all(coverage.get(k) for k in required_coverage):
        raise ValueError('Jacobian block coverage gate not satisfied')
    return result['status']


def _terminate_child_group(child):
    """Terminate and reap the child process group on parent interruption.

    A live process group is signalled first with SIGTERM and, if it does not exit
    promptly, with SIGKILL; the direct child is always reaped so no zombie remains.
    """
    try:
        os.killpg(child.pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        return
    try:
        child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        child.wait()


def main():
    run_dir = Path(os.environ['RUN_DIR']).resolve(strict=True)
    manifest_path = run_dir / 'METHOD_C_PYTHON_COUPLED_NEWTON_AUTHORIZATION.json'
    config = json.loads(manifest_path.read_text(encoding='utf-8'))
    checkout = Path(config['pinned_checkout_path']).resolve(strict=True)
    commit = config['pinned_checkout_commit']
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise RuntimeError('Expected immutable full Git commit')
    if command('git', 'rev-parse', '--verify', 'HEAD', cwd=checkout) != commit:
        raise RuntimeError('Pinned checkout commit mismatch')
    detached = subprocess.run(['git', 'symbolic-ref', '-q', 'HEAD'], cwd=checkout,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if detached.returncode != 1:
        raise RuntimeError('Pinned checkout must be detached')
    if command('git', 'status', '--porcelain', '--ignored', '--untracked-files=all', cwd=checkout):
        raise RuntimeError('Pinned checkout contains changed, untracked or ignored paths')
    expected = config['immutable_inputs']
    if set(expected) != set(INPUT_NAMES):
        raise RuntimeError('Expected exactly eight named immutable inputs')
    def authenticate_inputs():
        actual = {name: sha(run_dir / name) for name in INPUT_NAMES}
        if actual != expected:
            raise RuntimeError('Immutable input hash mismatch')
        return actual
    before = authenticate_inputs()
    def authenticate_sources():
        actual = {}
        for rel, digest in config['runtime_source_hashes'].items():
            path = Path(rel)
            source = (checkout / path).resolve(strict=True)
            if (path.is_absolute() or '..' in path.parts or checkout not in source.parents
                    or sha(source) != digest):
                raise RuntimeError('Runtime source authentication failed: ' + rel)
            actual[rel] = digest
        return actual
    sources_before = authenticate_sources()

    attempt_id = os.environ.get('PBS_JOBID', '')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+', attempt_id):
        raise RuntimeError('A scheduler-provided attempt identity is required')
    attempt = run_dir / ('attempt_' + attempt_id)
    attempt.mkdir(mode=0o700, exist_ok=False)
    started = time.monotonic()
    env = os.environ.copy()
    env.update(MODE1_INPUT_DIR=str(run_dir), MODE1_OUTPUT_DIR=str(attempt),
               OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1',
               PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(checkout))
    result = {'checkout_commit': commit, 'input_hashes_before': before,
              'runtime_source_hashes_before': sources_before,
              'attempt_id': attempt_id, 'wall_limit_seconds': LIMIT_SECONDS,
              'status': 'LAUNCH_FAILED'}
    try:
        with (attempt / 'child_output.txt').open('xb') as log:
            child = subprocess.Popen([sys.executable, '-m',
                                      'scripts.validation.diagnose_1427568_consistent_coupled_newton'],
                                     cwd=checkout, env=env, stdout=log,
                                     stderr=subprocess.STDOUT, start_new_session=True)
            try:
                result['child_returncode'] = child.wait(timeout=LIMIT_SECONDS)
                result['status'] = 'CHILD_FINISHED'
                result['diagnostic_status'] = authenticate_diagnostic_evidence(attempt)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
                result.update(status='FAIL_EXECUTION_LIMIT', reason='PROCESS_WATCHDOG')
            except KeyboardInterrupt:
                # OS interruption of the parent is distinct from a successful
                # terminal diagnostic: terminate and reap the child group and
                # record an explicit INTERRUPTED status before re-raising.
                _terminate_child_group(child)
                result.update(status='INTERRUPTED', reason='PARENT_OS_INTERRUPTION')
                raise
    except Exception as exc:
        result['status'] = 'FAIL_CHILD_OR_EVIDENCE'
        result['error'] = repr(exc)
    finally:
        result['elapsed_seconds'] = time.monotonic() - started
        try:
            result['input_hashes_after'] = authenticate_inputs()
            result['runtime_source_hashes_after'] = authenticate_sources()
            if (command('git', 'rev-parse', '--verify', 'HEAD', cwd=checkout) != commit
                    or command('git', 'status', '--porcelain', '--ignored', '--untracked-files=all', cwd=checkout)):
                raise RuntimeError('Pinned checkout changed during execution')
        except Exception as exc:
            result['status'] = 'FAIL_INPUT_AUTHENTICATION'
            result['input_authentication_error'] = repr(exc)
        result['artifacts'] = {p.name: sha(p) for p in attempt.iterdir() if p.is_file()}
        tmp = attempt / 'launcher_manifest.json.tmp'
        tmp.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        tmp.replace(attempt / 'launcher_manifest.json')
    return 0 if (result['status'] == 'CHILD_FINISHED'
                 and result.get('child_returncode') == 0
                 and result.get('diagnostic_status') == 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW') else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        # Preserve early authentication failures even before the attempt
        # directory can safely be created; never overwrite an earlier receipt.
        job_id = os.environ.get('PBS_JOBID', '')
        run = os.environ.get('RUN_DIR', '')
        if run and re.fullmatch(r'[A-Za-z0-9_.-]+', job_id):
            try:
                target = Path(run) / ('startup_failure_' + job_id + '.json')
                with target.open('x', encoding='utf-8') as stream:
                    json.dump({'status': 'FAIL_STARTUP', 'error': repr(exc),
                               'attempt_id': job_id}, stream, indent=2)
            except Exception as evidence_error:
                print('STARTUP_EVIDENCE_ERROR', repr(evidence_error), file=sys.stderr)
        print('STARTUP_FAILURE', repr(exc), file=sys.stderr)
        sys.exit(1)
