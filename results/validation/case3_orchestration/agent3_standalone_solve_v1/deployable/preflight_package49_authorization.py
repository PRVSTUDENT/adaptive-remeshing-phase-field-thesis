"""Read-only Package 49 qualification; never issues permits or invokes qsub."""
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone

RUN = Path('/scratch9/pr21vyci/runs/mode1_stage_c1_1_nonmatching_transfer')


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


# ---------------------------------------------------------------------------
# Case 3 STANDALONE SOLVE external predecessor (Agent 3, iter42 ORCH42-03).
# Pins are duplicated from scripts/hpc/mode1_execution_gate.py because this
# script is uploaded standalone to the login node; the qualification test
# asserts the two pin dictionaries are byte-identical.
# ---------------------------------------------------------------------------
CASE3_STANDALONE_SOLVE_CONTRACT = 'CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1'
CASE3_STANDALONE_SOLVE_PINS = {
    'C07': {
        'adapter': 'mode1-qualified-batch-v2',
        'job_kind': 'SOLVE',
        'authorization_correlation_id': 'HND-C22R-C07B45K-20261215-001',
        'external_predecessor_pbs_job_id': '1428732.mmaster02',
        'external_predecessor_reservation': 'RES-C3PROSP-C07-DC-325',
        'external_predecessor_executed_manifest_prefix': 'C0AAB3F7',
        'external_predecessor_executed_manifest_sha256': 'C0AAB3F73293472AF58837F0DB59BC65A2D5473F2899C3C2858B064488731D0D',
        'external_predecessor_compliance_classification': 'TECHNICAL_PASS_WITH_DISCLOSED_PRE_R2_NONCOMPLIANCE',
        'predecessor_receipt_file': 'C3_PROSP_C07_DC_RECEIPT.json',
        'predecessor_receipt_sha256': '3E5B6BF8D2C50909592920A3DEA697C28CBB2D96922CE1F9E729D7FF8AC59724',
        'predecessor_dat_sha256': '45F1D8ACBC6538EE4990F76242497BF7C024AAC47DE0B467AF388640761D6052',
        'input_sha256': '684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366',
        'uel_sha256': 'CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6',
        'allowance_id': 'C07_FORWARD_SOLVE_CONDITIONAL_HND-C22R-C07B45K-20261215-001',
    },
}


def standalone_solve_pin(batch):
    """Exact same opt-in predicate as mode1_execution_gate.case3_standalone_solve_pin."""
    contract = batch.get('standalone_solve_contract')
    opted_in = (contract is not None
                or batch.get('external_predecessor_required') is True
                or batch.get('external_predecessor_pbs_job_id') is not None
                or batch.get('external_predecessor_reservation') is not None)
    if not opted_in:
        return None
    require(contract == CASE3_STANDALONE_SOLVE_CONTRACT, 'Unknown standalone SOLVE contract')
    key = str(batch.get('standalone_solve_contract_key') or '').strip()
    require(key in CASE3_STANDALONE_SOLVE_PINS, 'Unknown standalone SOLVE contract identity')
    pin = CASE3_STANDALONE_SOLVE_PINS[key]
    jobs = batch.get('jobs') or []
    require(batch.get('adapter') == pin['adapter'] and len(jobs) == 1,
            'Standalone SOLVE requires adapter mode1-qualified-batch-v2 and exactly one job')
    job = jobs[0]
    require(job.get('job_kind') == pin['job_kind'] and job.get('depends_on') == [],
            'Standalone SOLVE job must be SOLVE with depends_on=[]')
    require(batch.get('max_submissions') == 1 and job.get('max_submissions') == 1
            and batch.get('automatic_retry') is False and batch.get('allowance_max_submissions') == 1,
            'Standalone SOLVE must be one-shot with automatic_retry=false')
    require(batch.get('external_predecessor_required') is True,
            'Standalone SOLVE requires external_predecessor_required=true')
    require(str(batch.get('authorization_correlation_id') or '') == pin['authorization_correlation_id'],
            'Standalone SOLVE Decision A correlation identity mismatch')
    require(str(batch.get('external_predecessor_pbs_job_id') or '') == pin['external_predecessor_pbs_job_id'],
            'Standalone SOLVE external predecessor PBS job id mismatch')
    require(str(batch.get('external_predecessor_reservation') or '') == pin['external_predecessor_reservation'],
            'Standalone SOLVE external predecessor reservation mismatch')
    require(str(batch.get('external_predecessor_executed_manifest') or '').upper()
            == pin['external_predecessor_executed_manifest_prefix'],
            'Standalone SOLVE external predecessor executed-manifest identity mismatch')
    require(str(batch.get('external_predecessor_compliance_classification') or '')
            == pin['external_predecessor_compliance_classification'],
            'Standalone SOLVE external predecessor compliance classification mismatch')
    require(str(batch.get('external_predecessor_receipt_file') or '') == pin['predecessor_receipt_file'],
            'Standalone SOLVE external predecessor receipt file mismatch')
    require(str(batch.get('external_predecessor_receipt_sha256') or '').upper()
            == pin['predecessor_receipt_sha256'].upper(),
            'Standalone SOLVE external predecessor receipt hash mismatch')
    require(str(batch.get('input_sha256') or '').lower() == pin['input_sha256'].lower(),
            'Standalone SOLVE immutable input hash mismatch')
    require(str(batch.get('uel_sha256') or '').lower() == pin['uel_sha256'].lower(),
            'Standalone SOLVE immutable UEL hash mismatch')
    require(str(batch.get('allowance_id') or '') == pin['allowance_id'],
            'Standalone SOLVE one-shot allowance identity mismatch')
    return pin


def run_shell(body, expected_status=0):
    with tempfile.TemporaryDirectory(prefix='p49-preflight-') as directory:
        script = Path(directory) / 'check.sh'
        script.write_text('set -euo pipefail\n' + body)
        result = subprocess.run(['bash', str(script)], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, universal_newlines=True, timeout=75)
        require(result.returncode == expected_status, 'Notification transport/lifecycle check failed')
        return result.stdout.strip()


def check(payload):
    global RUN
    if payload.get('batch', {}).get('adapter') in ('mode1-qualified-batch-v2', 'mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1', 'mode1-experimental-offset-v1', 'mode1-continuum-preanalysis-v1', 'mode1-pdas-iterative-v1', 'mode1-experimental-irrev-v1', 'mode1-experimental-12dof-v1', 'mode1-experimental-staggered-v1', 'mode1-five-hole-amor-v1', 'mode1-five-hole-amor-v2', 'mode1-five-hole-staggered-v1', 'five-hole-qualified-batch-v1', 'mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1'):
        target=payload['batch'].get('remote_run_dir','')
        require(re.fullmatch(r'/scratch(?:9|temp)/pr21vyci/runs/mode1_[a-z0-9_/]+',target) and '..' not in target, 'Unsafe Mode-I scratch path')
        RUN=Path(target)
    # Live scheduler capacity is a technical resource check, not an approval.
    active=subprocess.run(['qstat','-f','-u','pr21vyci'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,universal_newlines=True,timeout=20)
    require(active.returncode==0,'Cannot verify live scheduler capacity')
    active_count=len(re.findall(r'\bjob_state\s*=\s*[Q R H T W E S B]\b',active.stdout))
    is_case3_mc = payload.get('batch', {}).get('adapter') in ('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1')
    is_python_cn = payload.get('batch', {}).get('adapter') in ('mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1')
    if is_case3_mc:
        require(active_count == 0, 'Case 3 single-job scheduler exclusivity violated: active PBS job present')
    else:
        require(active_count < 4,'Four-job project resource limit reached; preserve running jobs')
    facts = {}
    queue = payload.get('submission_queue', 'entry_imfdfkmq')
    require(queue in ('normal_imfdfkmq', 'entry_imfdfkmq'), 'Unapproved queue')
    query = subprocess.run(['qstat', '-Qf', queue], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True, timeout=20)
    require(query.returncode == 0, 'Queue query failed')
    require('from_route_only = True' not in query.stdout,
            'Direct submission prohibited: use authorized entry_imfdfkmq routing queue')
    for key in ('enabled', 'started'):
        require(re.search(r'\b' + key + r'\s*=\s*True', query.stdout), 'Queue not ' + key)
    if queue == 'entry_imfdfkmq':
        require('queue_type = Route' in query.stdout and
                'normal_imfdfkmq' in query.stdout, 'Routing destination mismatch')
    for name, digest in payload['files'].items():
        require(Path(name).name == name, 'Invalid package filename')
        path = RUN / name
        require(path.is_file(), 'Missing staged file: ' + name)
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        require(actual == digest.lower(), 'Staged hash mismatch: ' + name)
        facts[name] = actual

    manifest_filename = payload.get('manifest_filename')
    if manifest_filename:
        require(Path(manifest_filename).name == manifest_filename, 'Invalid manifest filename')
        mpath = RUN / manifest_filename
        require(mpath.is_file(), 'Missing staged runtime dependency (manifest): ' + manifest_filename)
        m_actual = hashlib.sha256(mpath.read_bytes()).hexdigest()
        require(m_actual == payload['manifest_sha256'].lower(), 'Staged manifest hash mismatch: ' + manifest_filename)

    batch = payload.get('batch')
    require(batch is not None, 'Batch specification required')
    if batch.get('runtime_source_hashes'):
        if batch.get('runtime_execution_model') == 'pinned-git-checkout':
            path = batch.get('pinned_checkout_path', '')
            commit = batch.get('pinned_checkout_commit', '')
            require(re.fullmatch(r'/home/pr21vyci/projects/adaptive-remeshing-worktrees/[a-z0-9_-]+', path),
                    'Unsafe isolated checkout path')
            require(re.fullmatch(r'[0-9a-f]{40}', commit), 'Full pinned commit required')
            checkout = Path(path).resolve(strict=True)
            require(str(checkout) == path and batch.get('runtime_root') == path,
                    'Checkout path must be canonical and equal runtime root')
            def git(*args):
                return subprocess.run(['git', *args], cwd=checkout, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, universal_newlines=True, timeout=30)
            rev = git('rev-parse', '--verify', 'HEAD')
            top = git('rev-parse', '--show-toplevel')
            detached = git('symbolic-ref', '-q', 'HEAD')
            status = git('status', '--porcelain', '--ignored', '--untracked-files=all')
            require(rev.returncode == 0 and rev.stdout.strip() == commit and
                    top.returncode == 0 and top.stdout.strip() == path and
                    detached.returncode == 1 and status.returncode == 0 and not status.stdout.strip(),
                    'Pinned checkout must be exact, detached and clean including ignored files')
            runtime_root = checkout
            facts['pinned_checkout_commit'] = commit
        else:
            require(not batch.get('runtime_execution_model'), 'Unknown Python runtime model')
            require(batch.get('runtime_root') == str(RUN / 'runtime'), 'Runtime must be isolated within exact package')
            runtime_root = RUN / 'runtime'
        for name, expected in batch['runtime_source_hashes'].items():
            require(not Path(name).is_absolute() and '..' not in Path(name).parts, 'Unsafe runtime dependency')
            source = (runtime_root / name).resolve(strict=True)
            require(runtime_root.resolve() in source.parents, 'Runtime dependency escapes its root')
            require(source.is_file() and hashlib.sha256(source.read_bytes()).hexdigest().upper() == expected.upper(), 'Staged runtime dependency changed: '+name)
    require((batch['batch_name'].startswith('MODE1_') or batch['batch_name'].startswith('M1_') or batch['batch_name'].startswith('FIVE_HOLE_')) and batch.get('scientific_scope') in ('MODE1', 'FIVE_HOLE'), 'Outside registered scientific scope (MODE1, FIVE_HOLE)')
    require(1 <= len(batch['jobs']) == batch['max_submissions'] <= 2, 'Invalid batch size')
    standalone_pin = standalone_solve_pin(batch)

    for job in batch['jobs']:
        pbs_path = RUN / job['pbs']
        require(pbs_path.is_file(), 'Missing PBS script: ' + job['pbs'])
        text = pbs_path.read_text()
        cpus = job.get('cpus', 1)
        if cpus == 1:
            select_directive = '#PBS -l select=1:ncpus=1:mem='+str(job['memory_gb'])+'gb'
        else:
            select_directive = '#PBS -l select=1:ncpus='+str(cpus)+':mpiprocs=1:ompthreads='+str(cpus)+':mem='+str(job['memory_gb'])+'gb'
        if is_python_cn:
            directives = ['#PBS -q entry_imfdfkmq', '#PBS -m abe',
                          '#PBS -M pr21vyci@mailserver.tu-freiberg.de',
                          select_directive,
                          '#PBS -l walltime='+str(job['walltime_hours']).zfill(2)+':00:00',
                          '#PBS -r n', 'cd "${RUN_DIR}"', 'notification_load_config',
                          'module load python/gcc/11.4.0/3.11.7',
                          'export OPENBLAS_NUM_THREADS=1', 'export OMP_NUM_THREADS=1',
                          'notification_install_terminal_trap', 'notify_start']
        else:
            directives = ['#PBS -q entry_imfdfkmq', '#PBS -m abe',
                          '#PBS -M pr21vyci@mailserver.tu-freiberg.de',
                          select_directive,
                          '#PBS -l walltime='+str(job['walltime_hours']).zfill(2)+':00:00',
                          '#PBS -r n', 'cd "${RUN_DIR}"', 'notification_load_config', 'command -v ifort',
                          'module load gcc/11.4.0 intel/2024.2.0 abaqus/2023',
                          'notification_install_terminal_trap', 'notify_start']
        for directive in directives:
            require(directive in text, 'Batch PBS contract missing: ' + job['pbs'])
        require(subprocess.call(['bash', '-n', str(pbs_path)]) == 0,
                'Batch PBS syntax failure: ' + job['pbs'])
        for m_auth in re.findall(r'open\(\s*["\']([A-Za-z0-9_.-]+AUTHORIZATION\.json)["\']', text):
            ap = RUN / m_auth
            require(ap.is_file(), 'Missing staged runtime dependency (manifest): ' + m_auth)
            require(hashlib.sha256(ap.read_bytes()).hexdigest().lower() == payload['manifest_sha256'].lower(),
                    'Staged manifest hash mismatch: ' + m_auth)
        for dep in re.findall(r'(?:source|python3?|cp\s+(?:-p\s+)?)\s+["\']?\$\{RUN_DIR\}/([A-Za-z0-9_.-]+)["\']?', text):
            require((RUN / dep).is_file(), 'Missing staged runtime dependency: ' + dep)

    helper = RUN / 'job_notifications.sh'
    require(helper.is_file(), 'Missing staged notification helper')
    cfg = Path.home() / '.config/adaptive-remeshing/notifications.env'
    require(cfg.is_file() and cfg.stat().st_mode & 0o777 == 0o600,
            'Notification configuration must exist with mode 600')
    require(shutil.which('sendmail'), 'sendmail unavailable; email acceptance unverified')

    python_env = None
    prefix = 'export NOTIFICATION_CONFIG=' + str(cfg) + '\nsource ' + str(helper) + '\n'
    if is_python_cn:
        python_env_out = run_shell('''if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load python/gcc/11.4.0/3.11.7
python3 -c 'import numpy, scipy, matplotlib; print("PYOK", numpy.__version__, scipy.__version__, matplotlib.__version__)'
''')
        require('PYOK' in python_env_out, 'Python environment verification failed (numpy/scipy/matplotlib unavailable)')
        python_env = {'versions': python_env_out.strip().split()[-3:], 'raw': python_env_out.strip()}
    else:
        run_shell('''if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort
''')

    lifecycle = prefix + '''
notification_send_telegram() { printf '%s\\n' "$1" >> "$CAPTURE"; }
notification_send_email() { :; }
export PBS_JOBID=PREFLIGHT_TEST PBS_JOBNAME=P49_PREFLIGHT_TEST
notify_submitted PREFLIGHT_TEST P49_PREFLIGHT_TEST Synthetic
notify_start
notify_completed P49_PREFLIGHT_TEST PREFLIGHT_TEST 0
notify_failed P49_PREFLIGHT_TEST PREFLIGHT_TEST 1 0
notify_terminated P49_PREFLIGHT_TEST PREFLIGHT_TEST TERM 0
NOTIFICATION_TERMINAL_SENT=0
notification_terminal_trap 0
notification_terminal_trap 0
'''
    with tempfile.TemporaryDirectory(prefix='p49-events-') as directory:
        capture = Path(directory) / 'events'
        run_shell('export CAPTURE=' + str(capture) + '\n' + lifecycle)
        text = capture.read_text()
        for event, count in [('SUBMITTED', 1), ('STARTED', 1), ('COMPLETED', 2),
                             ('FAILED', 1), ('TERMINATED', 1)]:
            require(text.count(' - ' + event + ']') == count,
                    'Lifecycle/exactly-once contract failed: ' + event)
        for ending, rc, event in [('exit 0', 0, 'COMPLETED'),
                                 ('exit 1', 1, 'FAILED'),
                                 ('kill -TERM $$', 143, 'TERMINATED')]:
            capture.write_text('')
            run_shell('export CAPTURE=' + str(capture) + '\n' + prefix + '''
notification_send_telegram() { printf '%s\\n' "$1" >> "$CAPTURE"; }
notification_send_email() { :; }
export PBS_JOBID=PREFLIGHT_TEST PBS_JOBNAME=P49_PREFLIGHT_TEST
notification_install_terminal_trap
''' + ending + '\n', expected_status=rc)
            require(capture.read_text().count(' - ' + event + ']') == 1,
                    'Installed terminal trap failed: ' + event)

    # Real transport tests: helper requires Telegram HTTP 200 and JSON ok=true.
    run_shell(prefix + '''
unset NOTIFICATION_MOCK_TELEGRAM NOTIFICATION_MOCK_FAIL
notification_load_config
notification_send_telegram_once 'Package 49 authorization PREFLIGHT TEST; no PBS job submitted.'
notification_send_email_once 'Package 49 authorization PREFLIGHT TEST' 'No PBS job submitted. Mail transport verification.'
''')

    # Bind actual checked datacheck artifacts to the unchanged candidate inputs.
    datachecks={}
    for job in batch['jobs']:
        if standalone_pin is not None and job.get('job_kind') == 'SOLVE' and not job.get('depends_on'):
            # Case 3 standalone SOLVE: the predecessor datacheck was executed
            # outside this manifest. Verify the STAGED accepted predecessor
            # receipt bytes against the pinned identity before accepting it.
            rf = standalone_pin['predecessor_receipt_file']
            require(rf in facts, 'Accepted external predecessor receipt not staged')
            rbytes = (RUN / rf).read_bytes()
            require(hashlib.sha256(rbytes).hexdigest().upper()
                    == standalone_pin['predecessor_receipt_sha256'].upper(),
                    'Accepted external predecessor receipt hash mismatch')
            rcpt = json.loads(rbytes.decode('utf-8'))
            require(str(rcpt.get('pbs_job_id') or '') == standalone_pin['external_predecessor_pbs_job_id'],
                    'External predecessor PBS job id mismatch')
            ev = rcpt.get('evidence') or {}
            require(str(ev.get('reservation') or '') == standalone_pin['external_predecessor_reservation'],
                    'External predecessor reservation mismatch')
            require(str(rcpt.get('deck_sha256') or '').lower()
                    == standalone_pin['input_sha256'].lower() == facts[job['input']],
                    'External predecessor deck hash mismatch')
            require(str(rcpt.get('uel_sha256') or '').lower()
                    == standalone_pin['uel_sha256'].lower(),
                    'External predecessor UEL hash mismatch')
            require(str(((rcpt.get('executed_package') or {}).get('manifest_sha256')) or '').upper()
                    == standalone_pin['external_predecessor_executed_manifest_sha256'].upper(),
                    'External predecessor executed manifest mismatch')
            require(ev.get('rc') == 0 and ev.get('banner') == 'ANALYSIS DATACHECK COMPLETE',
                    'External predecessor datacheck not accepted')
            require(str(ev.get('dat_sha256') or '').lower()
                    == standalone_pin['predecessor_dat_sha256'].lower(),
                    'External predecessor DAT hash mismatch')
            require('DATACHECK_PASSED' in str(rcpt.get('classification') or ''),
                    'External predecessor compliance classification missing')
            require((rcpt.get('accounting') or {}).get('ledger_reconciled') is True,
                    'External predecessor not reconciled')
            datachecks[job['id']] = {
                'status': 'EXTERNAL_PREDECESSOR_ACCEPTED', 'job_kind': 'SOLVE',
                'external_predecessor': True,
                'input_sha256': facts[job['input']],
                'dat_sha256': standalone_pin['predecessor_dat_sha256'].lower(),
                'receipt_sha256': hashlib.sha256(rbytes).hexdigest().upper(),
                'receipt_reservation_id': standalone_pin['external_predecessor_reservation'],
                'receipt_pbs_job_id': standalone_pin['external_predecessor_pbs_job_id'],
                'artifact_hashes': {
                    'dat': standalone_pin['predecessor_dat_sha256'].lower(),
                    'msg': str(ev.get('msg_sha256') or '').lower(),
                    'inp': facts[job['input']],
                    'uel': facts[job['user_subroutine']],
                },
            }
            continue
        if is_python_cn:
            require(job['input'] in facts, 'Unbound Python entrypoint input')
            datachecks[job['id']] = {'status':'PYTHON_ENV_PASS', 'input_sha256':facts[job['input']],
                                     'dependency_hashes':{d: facts[d] for d in job.get('dependency_files',[]) if d in facts},
                                     'python_env': python_env or {}}
            continue
        require(Path(job['datacheck']).name == job['datacheck'], 'Unsafe datacheck filename')
        dat_file=RUN/job['datacheck']
        # R2 job-scoped bootstrap predicate (iter30 APPROVE): used ONLY at this branch.
        is_bootstrap_dc = (job.get('job_kind') == 'DATACHECK_BOOTSTRAP' and payload.get('batch', {}).get('adapter') in ('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1', 'mode1-qualified-batch-v2') and not job.get('depends_on'))
        if is_bootstrap_dc:
            require(job['input'] in facts, 'Unbound datacheck input')
            dc_rec = {'status':'BOOTSTRAP_READY','job_kind':'DATACHECK_BOOTSTRAP','input_sha256':facts[job['input']],'dat_sha256':None}
            if dat_file.is_file():
                dbytes = dat_file.read_bytes()
                dtxt = dbytes.decode(errors='replace')
                if 'ANALYSIS DATACHECK COMPLETE' in dtxt and '***ERROR' not in dtxt:
                    dc_rec['dat_sha256'] = hashlib.sha256(dbytes).hexdigest()
            datachecks[job['id']] = dc_rec
            continue
        if is_case3_mc and not dat_file.is_file() and job.get('depends_on'):
            require(job['input'] in facts, 'Unbound solve input')
            datachecks[job['id']] = {'status':'PENDING_PREDECESSOR_DATACHECK','job_kind':'SOLVE','input_sha256':facts[job['input']],'dat_sha256':None}
            continue
        require(dat_file.is_file(), 'Datacheck output missing: '+job['datacheck'])
        data=dat_file.read_bytes()
        text=data.decode(errors='replace')
        require('ANALYSIS DATACHECK COMPLETE' in text and '***ERROR' not in text, 'Datacheck failed')
        require(job['input'] in facts,'Unbound datacheck input')
        entry = {'status':'PASS','input_sha256':facts[job['input']], 'dat_sha256':hashlib.sha256(data).hexdigest()}
        if is_case3_mc:
            rcpt_path = RUN / 'N2_DATACHECK_RECEIPT.json'
            require(rcpt_path.is_file(), 'Missing N2_DATACHECK_RECEIPT.json on compute scratch')
            rcpt_bytes = rcpt_path.read_bytes()
            rcpt = json.loads(rcpt_bytes.decode('utf-8'))
            require(rcpt.get('passed') is True and rcpt.get('dc_rc') == 0 and rcpt.get('solver_process_exited') is True and rcpt.get('timed_out_reason') is None, 'N2_DATACHECK_RECEIPT failed')
            require(str(rcpt.get('manifest_sha256','')).upper() == payload['manifest_sha256'].upper(), 'DC receipt manifest mismatch')
            require(bool(rcpt.get('reservation_id')), 'DC receipt missing mandatory reservation_id')
            require(bool(str(rcpt.get('pbs_job_id') or '').strip()), 'DC receipt missing mandatory pbs_job_id')
            require(str(rcpt.get('inp_sha256','')).lower() == facts[job['input']], 'DC receipt input hash mismatch')
            art_hashes = {}
            for ak, pk, hk in (
                ('dat', 'dc_dat_path', 'dat_sha256'),
                ('msg', 'dc_msg_path', 'msg_sha256'),
                ('stdout', 'dc_stdout_path', 'stdout_sha256'),
                ('exec_record', 'exec_record_path', 'exec_record_sha256'),
                ('inp', 'attempt_inp_path', 'inp_sha256'),
                ('uel', 'attempt_uel_path', 'uel_sha256'),
            ):
                ap = Path(rcpt.get(pk) or '')
                eh = str(rcpt.get(hk) or '').upper()
                require(ap.is_file() and hashlib.sha256(ap.read_bytes()).hexdigest().upper() == eh, 'DC receipt reopened artifact hash mismatch: ' + ak)
                art_hashes[ak] = eh.lower()
            entry['job_kind'] = 'SOLVE'
            entry['receipt_sha256'] = hashlib.sha256(rcpt_bytes).hexdigest().upper()
            entry['receipt_reservation_id'] = rcpt.get('reservation_id')
            entry['receipt_pbs_job_id'] = rcpt.get('pbs_job_id')
            entry['artifact_hashes'] = art_hashes
        datachecks[job['id']] = entry
        for extra in job.get('additional_datachecks', []):
            require(Path(extra).name == extra, 'Unsafe additional datacheck')
            require(extra.endswith('.dat'), 'Additional datacheck must be a DAT file')
            inp = extra[:-4] + '.inp'
            require(inp in facts, 'Unbound additional datacheck input')
            extra_path = RUN / extra
            require(extra_path.is_file(), 'Additional datacheck missing: '+extra)
            extra_data = extra_path.read_bytes()
            extra_text = extra_data.decode(errors='replace')
            require('ANALYSIS DATACHECK COMPLETE' in extra_text and '***ERROR' not in extra_text, 'Additional datacheck failed')
            datachecks[job['id']].setdefault('additional', {})[extra] = {'status':'PASS', 'input_sha256':facts[inp], 'dat_sha256':hashlib.sha256(extra_data).hexdigest()}

    adapter_name = payload.get('batch', {}).get('adapter', 'mode1-qualified-batch-v2')
    if standalone_pin is not None:
        dc_summary_status = 'EXTERNAL_PREDECESSOR_ACCEPTED'
    elif is_python_cn:
        dc_summary_status = 'PYTHON_ENV_PASS'
    else:
        dc_summary_status = 'BOOTSTRAP_DC_READY__SOLVE_PENDING' if any(isinstance(v, dict) and v.get('status') == 'PENDING_PREDECESSOR_DATACHECK' for v in datachecks.values()) else 'PASS_BOTH'
    return dict(active_job_count=active_count, adapter_contract=adapter_name, datachecks=datachecks,
                batch_spec_sha256=hashlib.sha256(json.dumps(batch,sort_keys=True,separators=(",",":")).encode()).hexdigest(), passed=True, pbs_email_verified=True, telegram_verified=True,
                submission_queue=queue, queue_access_preflight='PASS',
                compiler_environment='PASS_LOGIN_NODE',
                python_environment=python_env or {},
                datacheck_verified=dc_summary_status,
                candidate_manifest_sha256=payload['manifest_sha256'],
                authorized_command_sha256=payload['command_sha256'],
                checked_at=datetime.now(timezone.utc).isoformat(),
                config_path=str(cfg), config_mode='600', file_hashes=facts,
                helper_sha256=hashlib.sha256(helper.read_bytes()).hexdigest(),
                email_evidence='sendmail accepted test message; PBS abe directives verified',
                telegram_notification_contract='PASS_LOGIN_NODE',
                compute_node_delivery='UNRESOLVED', lifecycle_tests='PASS')


if __name__ == '__main__':
    import base64
    import gzip
    import sys
    try:
        data = base64.b64decode(sys.argv[1], validate=True)
        payload = json.loads(gzip.decompress(data) if data.startswith(b'\x1f\x8b') else data)
        print(json.dumps(check(payload)))
    except Exception as error:
        print(json.dumps({'passed': False, 'reason': str(error)}))
        sys.exit(1)
