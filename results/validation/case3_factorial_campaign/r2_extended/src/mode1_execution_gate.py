"""Technical execution checks and once-only accounting; no permission credentials.

The user removed per-job authorization on 2026-10-16. This module checks
qualified Mode-I manifests, resources, duplicates and scientific dependencies.
Historical controller permits and issuer pins are deliberately not consulted.
"""
import argparse
import base64
import contextlib
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[2]
FROZEN_UEL = 'ce8d5edcd2911dcb018bb15275271f874e7ea62b8fb48cf4a8297469a83acdd6'
EXPERIMENTAL_OFFSET_UEL = 'ef92ed58dbe3ea921b48cb328128ab950ba2cafd698e05381e2b29f61412514d'
EXPERIMENTAL_IRREVERSIBLE_UEL = 'e72e00d338e355b370fc5ebabfe6679f49bc07458d333b642b593c6710b16dad'
EXPERIMENTAL_UNIFIED_12DOF_UEL = 'a33de85124681766ea362f11d28440c55f40dd85f7d80c19186e44c343d9129b'
EXPERIMENTAL_UNIFIED_12DOF_REPAIRED_UEL = 'ab0a5a71335ecb445e91ec13a645e280ff3310b561a5e78aba4a49c8e81dd8ac'
EXPERIMENTAL_STAGGERED_UEL = 'a0ebb58ddc0309d2afc2bf45c2ea3b74a8d2aba5719c05af1b69b57086afa633'
AMOR_SPLIT_UEL = '6778b6857c4acc83ebbb1f921947e089ba09910c8e2361f62863dae61f7491ff'
AMOR_SPLIT_UEL_V2 = '91612e94e7a2e3f30845ae80815ef4337f582044e25e33bed80072e4aec40243'
F1721_STAGGERED_COUPLING_UEL = '2eceb8b3b945d56a53d94b9d853f07d59bc2467901cd26df614d8ba3e5604e5c'
CASE3_COUPLED_UEL = 'df936c9f7d970902a3ba70cce0888c22f382644da9c3b15c4162d951da47e64e'
CASE3_INCR_U_CANDIDATE_UEL = '244b5a2c57f6877cf2e21848769f2a83c35e60d7e1d9727e937d1f5de0fed696'
CASE3_METHODC_ADAPTERS = ('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(command):
    return ' '.join(command.strip().split())


def load(path):
    with Path(path).open(encoding='utf-8-sig') as stream:
        try:return json.load(stream)
        except json.JSONDecodeError as error:raise ValueError('Malformed execution metadata: '+str(path)) from error


def validate_manifest(path, root=ROOT):
    path=Path(path).resolve()
    require(path.is_relative_to((root/'models/pandey_kumar_mode1').resolve()), 'Manifest outside Mode-I models')
    batch=load(path)
    require(batch.get('adapter') in ('mode1-qualified-batch-v2', 'mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1', 'mode1-experimental-offset-v1', 'mode1-continuum-preanalysis-v1', 'mode1-uel-trace-v1', 'mode1-pdas-iterative-v1', 'mode1-experimental-irrev-v1', 'mode1-experimental-12dof-v1', 'mode1-experimental-staggered-v1', 'mode1-five-hole-amor-v1', 'mode1-five-hole-amor-v2', 'mode1-five-hole-staggered-v1', 'five-hole-qualified-batch-v1', 'mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1') and batch.get('scientific_scope') in ('MODE1', 'FIVE_HOLE'), 'Qualified manifest required')
    require(batch.get('technical_stage') in ('C1-0','C1-1','C1-2','CASE3_METHOD_C_N2','MODE1_BASELINE','EXPERIMENTAL_OFFSET','CONTINUUM_PREANALYSIS','UEL_TRACE','EXPERIMENTAL_IRREVERSIBLE','STAGGERED_SOLVER','FIVE_HOLE_AMOR','FIVE_HOLE_ADAPTED','FIVE_HOLE_CAUSAL_PILOT','PYTHON_COUPLED_NEWTON'), 'Outside active scientific stages')
    require(batch.get('automatic_retry') is False, 'Blind automatic retries disallowed')
    jobs=batch['jobs']
    require(1 <= len(jobs)==batch['max_submissions'] <= 2, 'Batch must contain 1-2 named jobs')
    require(len({j['id'] for j in jobs})==len(jobs), 'Duplicate job IDs')
    run=batch.get('remote_run_dir','')
    require(re.fullmatch(r'/scratch(?:9|temp)/pr21vyci/runs/mode1_[a-z0-9_/]+',run) and '..' not in run,'Unsafe scratch directory')
    files={}
    for name,expected in batch['files'].items():
        require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*',name) and re.fullmatch(r'[0-9a-f]{64}',expected),'Unsafe filename/digest')
        actual=digest((path.parent/name).read_bytes())
        require(actual==expected,'Candidate hash mismatch: '+name)
        files[name]=actual
    is_experimental = (batch.get('adapter') == 'mode1-experimental-offset-v1' or batch.get('configuration') == 'EXPERIMENTAL_OFFSET')
    is_experimental_irrev = (batch.get('adapter') == 'mode1-experimental-irrev-v1' or batch.get('configuration') == 'STAGGERED_IRREVERSIBLE')
    is_experimental_12dof = (batch.get('adapter') == 'mode1-experimental-12dof-v1' or batch.get('configuration') in ('UNIFIED_12DOF_ACTIVE_SET', 'UNIFIED_12DOF_AUTONOMOUS_ACTIVE_SET'))
    is_experimental_staggered = (batch.get('adapter') == 'mode1-experimental-staggered-v1' or batch.get('configuration') == 'STAGGERED_SOLVER')
    is_five_hole_amor = (batch.get('adapter') in ('mode1-five-hole-amor-v1', 'mode1-five-hole-amor-v2', 'mode1-five-hole-staggered-v1', 'five-hole-qualified-batch-v1') or batch.get('configuration') in ('FIVE_HOLE_AMOR', 'FIVE_HOLE_STAGGERED') or batch.get('technical_stage') in ('FIVE_HOLE_AMOR', 'FIVE_HOLE_ADAPTED', 'FIVE_HOLE_CAUSAL_PILOT') or batch.get('scientific_scope') == 'FIVE_HOLE')
    is_continuum = (batch.get('adapter') == 'mode1-continuum-preanalysis-v1' or batch.get('configuration') == 'CONTINUUM_PREANALYSIS')
    is_trace = batch.get('adapter') == 'mode1-uel-trace-v1'
    is_case3_method_c = (batch.get('adapter') in CASE3_METHODC_ADAPTERS)
    is_case3_incr_u = (batch.get('adapter') == 'mode1-case3-methodc-incr-u-v1')
    is_python_cn = (batch.get('adapter') in ('mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1'))
    is_method_c_demo = (batch.get('batch_name', '').startswith('MODE1_METHOD_C') or 'demo' in str(path).lower())
    if is_trace:
        require(batch.get('diagnostic_kind')=='NONINVASIVE_HISTORY_CALL_TRACE' and batch.get('hypothesis'), 'Reviewed trace hypothesis required')
        require(files.get('f42_experimental_offset_uel.for')==EXPERIMENTAL_OFFSET_UEL and files.get('job_notifications.sh'), 'Pinned trace parent/notifications required')
        sys.path.insert(0,str(ROOT/'scripts/validation'))
        from probe_mode1_f1597_uel_call_trace import instrument
        require((path.parent/'f42_history_trace_uel.for').read_bytes()==instrument((path.parent/'f42_experimental_offset_uel.for').read_bytes(),absolute_trace=batch.get('instrumentation_revision')==2), 'Only deterministic logging instrumentation is qualified')
        require(len(jobs)==1 and jobs[0].get('user_subroutine')=='f42_history_trace_uel.for' and jobs[0]['id']==('M1_F1597_HISTORY_TRACE_R2' if batch.get('instrumentation_revision')==2 else 'M1_F1597_HISTORY_TRACE_650'), 'Exact trace job/source required')
        require(files.get(jobs[0]['input'])=='58b1e69f40c5a65c7b9f1049e42ad745152ab8b5cf6b0f15547ed3276cd54964' and files.get('offset_state_table.csv')=='87c7954efef0134094bbfb03d7ada03d66f9a84281d0bb50f524ae88dfc65add', 'Authentic unchanged receiver state required')
        require('USER_SUB="f42_history_trace_uel.for"' in (path.parent/jobs[0]['pbs']).read_text(), 'PBS trace source differs')
    elif is_experimental:
        require(batch.get('hypothesis'), 'Scientific hypothesis required for experimental configuration')
        require(files.get('f42_experimental_offset_uel.for')==EXPERIMENTAL_OFFSET_UEL and files.get('job_notifications.sh'), 'Experimental offset UEL and notifications required')
    elif is_experimental_irrev:
        require(batch.get('hypothesis'), 'Scientific hypothesis required for experimental irreversible configuration')
        require(files.get('f42_experimental_irreversible_uel.for')==EXPERIMENTAL_IRREVERSIBLE_UEL and files.get('job_notifications.sh'), 'Experimental irreversible UEL and notifications required')
    elif is_experimental_12dof:
        require(batch.get('hypothesis'), 'Scientific hypothesis required for unified 12-DOF configuration')
        require(files.get('f42_unified_12dof_active_set_uel.for') in (EXPERIMENTAL_UNIFIED_12DOF_UEL, EXPERIMENTAL_UNIFIED_12DOF_REPAIRED_UEL) and files.get('job_notifications.sh'), 'Unified 12-DOF UEL and notifications required')
    elif is_experimental_staggered:
        require(batch.get('hypothesis'), 'Scientific hypothesis required for staggered solver configuration')
        require(files.get('f42_staggered_variant_uel.for')==EXPERIMENTAL_STAGGERED_UEL and files.get('job_notifications.sh'), 'Staggered variant UEL and notifications required')
    elif is_continuum:
        require(batch.get('hypothesis'), 'Scientific hypothesis required for continuum pre-analysis configuration')
        require(files.get('job_notifications.sh'), 'Notifications required for continuum pre-analysis configuration')
    elif is_five_hole_amor:
        require(batch.get('purpose') or any(j.get('purpose') for j in jobs), 'Scientific purpose required for five-hole Amor configuration')
        uel_hash = files.get('f1721_proposed_staggered_coupling_uel.for') or files.get('f42_amor_split_uel_v2.for') or files.get('f42_amor_split_uel.for')
        require(uel_hash in (AMOR_SPLIT_UEL, AMOR_SPLIT_UEL_V2, F1721_STAGGERED_COUPLING_UEL) and files.get('job_notifications.sh'), 'Versioned Amor UEL and notifications required')
    elif is_case3_incr_u:
        require(batch.get('hypothesis'), 'Scientific hypothesis required for isolated Case 3 INCR_U candidate')
        require(files.get('f42_mixed_uel_v3_r2_incr_u.for')==CASE3_INCR_U_CANDIDATE_UEL and files.get('job_notifications.sh'), 'Pinned isolated Case 3 INCR_U UEL and notifications required')
    elif is_case3_method_c:
        require(files.get('f42_mixed_uel_v3_r2.for')==CASE3_COUPLED_UEL and files.get('job_notifications.sh'), 'Frozen Case 3 UEL and notifications required')
    elif is_python_cn:
        require(batch.get('hypothesis'), 'Scientific hypothesis required for standalone Python coupled Newton')
        require(files.get('job_notifications.sh'), 'Notifications required for standalone Python coupled Newton')
        entry = batch.get('python_entrypoint')
        require(entry and entry.endswith('.py') and entry in files, 'Python entrypoint must be a staged .py file')
        require(b'PLACEHOLDER_ENTRYPOINT_SENTINEL' not in (path.parent / entry).read_bytes(),
                'Placeholder entrypoint is not a final execution artifact')
        imm = batch.get('immutable_inputs') or {}
        require(isinstance(imm, dict) and imm, 'Immutable inputs required for standalone Python coupled Newton')
        for name, expected in imm.items():
            require(name == Path(name).name and name in files and re.fullmatch(r'[0-9a-f]{64}', expected)
                    and files[name] == expected, 'Immutable input missing or hash mismatch: ' + name)
        runtime = batch.get('runtime_source_hashes') or {}
        require(isinstance(runtime, dict) and runtime, 'Runtime dependency source-hashes required')
        if batch.get('runtime_execution_model') == 'pinned-git-checkout':
            require(re.fullmatch(r'[0-9a-f]{40}', batch.get('pinned_checkout_commit', '')),
                    'Full immutable checkout commit required')
            require(re.fullmatch(r'/home/pr21vyci/projects/adaptive-remeshing-worktrees/[a-z0-9_-]+',
                                 batch.get('pinned_checkout_path', '')),
                    'Unsafe isolated checkout path')
            require(batch.get('runtime_root') == batch['pinned_checkout_path'],
                    'Runtime root must equal isolated checkout')
            ancestor = subprocess.run(['git', 'merge-base', '--is-ancestor',
                                       batch['pinned_checkout_commit'], 'HEAD'],
                                      cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      timeout=30)
            require(ancestor.returncode == 0, 'Pinned commit is not an ancestor of the active checkout')
        else:
            require(not batch.get('runtime_execution_model'), 'Unknown Python runtime model')
            require(batch.get('runtime_root'), 'Python runtime root required')
        for rel, expected in runtime.items():
            require(not Path(rel).is_absolute() and '..' not in Path(rel).parts and rel.endswith('.py')
                    and re.fullmatch(r'[0-9a-f]{64}', expected), 'Unsafe Python runtime source: ' + rel)
            require((root / rel).is_file() and digest((root / rel).read_bytes()) == expected,
                    'Runtime dependency missing or hash mismatch: ' + rel)
            if batch.get('runtime_execution_model') == 'pinned-git-checkout':
                blob = subprocess.run(['git', 'show', batch['pinned_checkout_commit'] + ':' + rel],
                                      cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      timeout=30)
                require(blob.returncode == 0 and digest(blob.stdout) == expected,
                        'Runtime dependency differs from pinned commit: ' + rel)
        for job in jobs:
            require(job.get('input') == entry and job['input'].endswith('.py'), 'Python job input must equal the staged entrypoint')
            require(job.get('dependency_files') and set(job['dependency_files']) <= set(files), 'Python dependency files must be a subset of the staged files')
    else:
        require(files.get('f42_mixed_uel.for')==FROZEN_UEL and files.get('job_notifications.sh'), 'Frozen UEL and notifications required')
    require(batch.get('acceptance'),'Scientific acceptance criteria required')
    seen=set()
    for job in jobs:
        if is_five_hole_amor:
            require(job['cpus'] in (1, 4) and type(job['memory_gb']) is int and 1<=job['memory_gb']<=32 and type(job['walltime_hours']) is int and 1<=job['walltime_hours']<=24,'Resource bounds exceeded')
            require(job['execution'] in ('single-rank serial', 'shared-memory SMP') and job['queue']=='entry_imfdfkmq','Single-rank serial or SMP routing required')
        elif is_method_c_demo:
            require(job['cpus'] in (1, 8, 16) and type(job['memory_gb']) is int and 1<=job['memory_gb']<=48 and type(job['walltime_hours']) is int and 1<=job['walltime_hours']<=72,'Resource bounds exceeded')
            require(job['execution'] in ('single-rank serial', 'shared-memory SMP', '16-cpu shared-memory SMP') and job['queue']=='entry_imfdfkmq','Single-rank serial or SMP routing required')
        else:
            # HPC campaign reconciliation (Decision A B0758A7F, owner Dec15):
            # generic adapter admits qualified multicore Python diagnostics;
            # Abaqus UEL execution stays single-rank serial (NOT SMP/MPI safe).
            require(job['cpus'] in (1, 8, 16, 32, 64) and type(job['memory_gb']) is int and 1<=job['memory_gb']<=64 and type(job['walltime_hours']) is int and 1<=job['walltime_hours']<=12,'Resource bounds exceeded')
            require(job['execution'] in ('single-rank serial', 'shared-memory SMP') and job['queue']=='entry_imfdfkmq','Serial/SMP routing required (Abaqus UEL: serial only)')
            if job.get('job_kind') == 'SOLVE' and files.get('f42_mixed_uel.for') == FROZEN_UEL:
                require(job['cpus']==1 and job['execution']=='single-rank serial','Abaqus UEL SOLVE must remain single-rank serial')
        require(job['max_submissions']==1 and job.get('purpose') and job.get('input') in files,'Bound input/purpose/once-only limit required')
        require(re.fullmatch(r'submit_(?:M1_)?[A-Za-z0-9_]+[.]pbs',job['pbs']) and job['pbs'] in files,'Unbound/unsafe PBS script')
        expected='powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq '+run+'/'+job['pbs']+'"'
        require(job['command']==expected and digest(canonical(expected).encode())==job['command_sha256'],'Command differs from exact guarded manifest')
        require(set(job.get('depends_on',[]))<=seen,'Unknown or cyclic predecessor')
        seen.add(job['id'])
    if is_case3_method_c:
        require(len(jobs)==2 and jobs[0].get('job_kind')=='DATACHECK_BOOTSTRAP' and not jobs[0].get('depends_on'), 'Case 3 adapter requires explicit DATACHECK_BOOTSTRAP first job')
        require(jobs[1].get('job_kind')=='SOLVE' and jobs[1].get('depends_on')==[jobs[0]['id']], 'Case 3 adapter requires explicit SOLVE dependent second job')
    return batch,digest(path.read_bytes()),files


@contextlib.contextmanager
def locked(root=ROOT):
    # An OS lock outside coordination avoids committing a runtime lock artifact.
    lockpath=Path(tempfile.gettempdir())/('mode1-execution-'+digest(str(root.resolve()).encode())[:20]+'.lock')
    with lockpath.open('a+b') as stream:
        if os.name=='nt':
            import msvcrt
            if stream.tell()==0:stream.write(b'0');stream.flush()
            stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_LOCK,1)
        else:
            import fcntl
            fcntl.flock(stream,fcntl.LOCK_EX)
        try:yield
        finally:
            if os.name=='nt':stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(stream,fcntl.LOCK_UN)


def ledger_path(root):
    return root/'project_coordination/MODE1_EXECUTION_LEDGER.json'


def read_ledger(root):
    return load(ledger_path(root)) if ledger_path(root).is_file() else {'version':1,'batches':{}}


def save_ledger(data,root):
    path=ledger_path(root);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.name+'.'+str(uuid.uuid4())+'.tmp.json')
    with temp.open('x',encoding='utf-8') as stream:
        json.dump(data,stream,indent=2);stream.flush();os.fsync(stream.fileno())
    try:
        os.replace(temp,path)
    except (PermissionError, OSError):
        with path.open('w',encoding='utf-8') as stream:
            json.dump(data,stream,indent=2);stream.flush();os.fsync(stream.fileno())
        if temp.exists():
            try: temp.unlink()
            except OSError: pass


def receipts(root,key):
    path=root/'project_coordination/MODE1_BATCH_SUBMISSIONS.json'
    return load(path).get(key,{}) if path.is_file() else {}


def named_job_identity(batch, job):
    """Durable once-only identity independent of manifest hash (Dec 2026 fix).

    Identity = campaign :: variant :: kind, derived from stable manifest
    fields with fallbacks to job id parsing. Editing a manifest (new hash)
    must never mint fresh submission authority for a consumed named job.
    """
    campaign = str(batch.get('campaign_id') or batch.get('batch_name') or '').strip()
    job_id = str(job.get('id') or '')
    kind = str(job.get('job_kind') or '')
    if not kind:
        kind = 'DATACHECK' if job_id.endswith('_DC') else 'SOLVE'
    # Normalize kind so relabeling (e.g. DATACHECK_BOOTSTRAP <-> DATACHECK)
    # cannot evade once-only accounting.
    kind_up = kind.upper()
    if 'DATACHECK' in kind_up or kind_up == 'DC':
        kind = 'DATACHECK'
    elif 'SOLVE' in kind_up:
        kind = 'SOLVE'
    variant = str(job.get('variant_id') or batch.get('variant_id') or '').strip()
    if not variant:
        # Derive variant token from job id, e.g. M1_C22V3_P20_DC -> P20,
        # M1_C22_V2_F111 -> F111, M1_MC_C3_N2_RES_R3_SOLVE -> (whole id).
        stem = job_id[:-3] if job_id.endswith('_DC') else job_id
        for suffix in ('_SOLVE', '_DC'):
            if stem.endswith(suffix):
                stem = stem[:-len(suffix)]
                break
        variant = stem
    if not campaign:
        campaign = variant
    return f"{campaign}::{variant}::{kind}"


def named_job_ledger(data, root=ROOT):
    """Return (and lazily backfill) the durable named-job consumption map.

    Backfill is append-only reconciliation: existing batch attempts/audit
    events and submission receipts are imported; nothing is deleted or
    reset. Historical overruns (V1/V2 repeats) become visible as counts>1
    but historical records are preserved verbatim.
    """
    named = data.setdefault('named_jobs', {})
    if data.get('named_jobs_backfilled'):
        return named
    for key, record in data.get('batches', {}).items():
        # Collect consumed job ids from attempts, audit reservations, receipts.
        consumed = {}
        for jid, n in (record.get('attempts') or {}).items():
            try:
                consumed[jid] = max(consumed.get(jid, 0), int(n))
            except Exception:
                consumed[jid] = max(consumed.get(jid, 0), 1)
        for ev in record.get('audit', []) or []:
            if ev.get('event') == 'SUBMISSION_RESERVED' and ev.get('job'):
                jid = ev['job']
                consumed[jid] = max(consumed.get(jid, 0), 1)
        for jid in receipts(root, key):
            consumed[jid] = max(consumed.get(jid, 0), 1)
        if not consumed:
            continue
        # Batch context for identity derivation.
        batch_ctx = {}
        mpath = record.get('manifest_path')
        if mpath and Path(mpath).is_file() and digest(Path(mpath).read_bytes()) == key:
            try:
                batch_ctx = load(mpath)
            except Exception:
                batch_ctx = {}
        for jid, n in consumed.items():
            job_stub = {'id': jid}
            # Enrich kind/variant from live batch when available.
            for j in batch_ctx.get('jobs', []) or []:
                if j.get('id') == jid:
                    job_stub = j
                    break
            ident = named_job_identity(batch_ctx, job_stub)
            entry = named.setdefault(ident, {'count': 0, 'job_ids': [], 'manifest_keys': [], 'events': []})
            entry['count'] = max(entry['count'], n) if jid not in entry['job_ids'] else entry['count'] + n
            if jid not in entry['job_ids']:
                entry['job_ids'].append(jid)
            if key not in entry['manifest_keys']:
                entry['manifest_keys'].append(key)
            entry['events'].append({'job': jid, 'count': n, 'source': 'backfill', 'manifest_key': key})
    data['named_jobs_backfilled'] = True
    return named


def require_named_job_fresh(batch, root=ROOT, manifest_key=None):
    """Fail closed if a consumed named identity is re-qualified under a NEW manifest hash.

    Re-preflight (``prepare``) of the *same* manifest hash must remain
    allowed (refresh does not reset attempts; ``reserve`` still enforces
    once-only). The loophole is an edited manifest — new hash, same
    campaign/variant/kind — minting fresh authority. That is blocked here.
    """
    data = read_ledger(root)
    named = named_job_ledger(data, root)
    for job in batch.get('jobs', []):
        ident = named_job_identity(batch, job)
        entry = named.get(ident)
        if not entry or entry.get('count', 0) <= 0:
            continue
        if manifest_key is not None and manifest_key in entry.get('manifest_keys', []):
            continue  # Same-hash refresh; reserve() enforces once-only.
        raise ValueError(
            f'Named job already consumed (once-only): {ident} count={entry["count"]} '
            f'jobs={entry.get("job_ids")} — manifest edits do not mint new authority')


def require_python_review(batch, key, root=ROOT):
    """Require dispatcher-verified provenance and exact Stage A/B binding."""
    operation = batch.get('independent_review_operation', '')
    require(re.fullmatch(r'[a-z][a-z0-9_]{5,140}', operation) is not None,
            'Python Stage A/B review operation required')
    import importlib.util
    path = root / 'scripts/controller/review_dispatcher.py'
    require(path.is_file(), 'Authenticated review dispatcher missing')
    spec = importlib.util.spec_from_file_location('mode1_review_dispatcher', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    state = module.approved_review(root, operation)
    decision = state['review']['decision']
    # Dispatcher-verified provenance is required, not just a decision dict: the
    # review must be in the verified REVIEWED state, carry the authenticated
    # reviewer identity and a well-formed correlation id bound to the manifest.
    require(state.get('status') == 'REVIEWED',
            'Review provenance must be in verified REVIEWED state')
    require(decision.get('reviewer') == 'ChatGPT-independent-review',
            'Authenticated reviewer identity required')
    corr = str(decision.get('correlation_id') or '')
    require(bool(corr) and re.fullmatch(r'HND-[A-Za-z0-9_-]+', corr),
            'Review correlation id missing or malformed')
    declared = batch.get('review_correlation_id')
    if declared:
        require(str(declared) == corr,
                'Review correlation id does not match manifest declaration')
    require(decision.get('approval_scope') == 'STAGE_A_B_REEXECUTION_ONLY'
            and decision.get('reauthorizes_consumed_attempt') is True
            and decision.get('goal_id') == 'METHOD_C_NORMAL_BASELINE_RESOLUTION_V1'
            and decision.get('task_id') == batch.get('review_task_id')
            and decision.get('reviewed_commit') == batch.get('pinned_checkout_commit')
            and str(decision.get('manifest_sha256', '')).lower() == key.lower(),
            'Review does not explicitly authorize this consumed Stage A/B attempt')
    limits = {'maximum_wall_seconds': 600, 'maximum_assembly_calls': 200,
              'maximum_phase_preflight_iterations': 500, 'phase_release_batch_size': 128,
              'maximum_stage_c_iterations': 0, 'maximum_coupled_newton_solves': 0}
    require(decision.get('execution_limits') == limits and batch.get('stage_ab_limits') == limits,
            'Review Stage A/B limits mismatch')
    job = batch['jobs'][0]
    resources = {'cpus': job['cpus'], 'memory_gb': job['memory_gb'],
                 'walltime_hours': job['walltime_hours'], 'execution': job['execution']}
    require(len(batch['jobs']) == 1 and resources == {'cpus': 1, 'memory_gb': 16,
            'walltime_hours': 4, 'execution': 'single-rank serial'}
            and decision.get('resources') == resources,
            'Review resource binding mismatch')
    require(decision.get('immutable_inputs') == batch.get('immutable_inputs'),
            'Review immutable input binding mismatch')


def require_stagec_review(batch, key, root=ROOT):
    """HPCAH (E626949D): dedicated Stage C Python adapter review binding.

    Distinct from require_python_review (Stage A/B re-execution only,
    preserved unchanged). Requires dispatcher REVIEWED state with scope
    STAGE_C_FORWARD_DIAGNOSTIC for THIS manifest, bounded Stage C limits
    (600s per-subproblem is a driver config value, recorded here for
    binding), 8CPU/32GB envelope, and exact immutable-input match."""
    operation = batch.get('independent_review_operation', '')
    require(re.fullmatch(r'[a-z][a-z0-9_]{5,140}', operation) is not None,
            'Stage C review operation required')
    import importlib.util
    path = root / 'scripts/controller/review_dispatcher.py'
    require(path.is_file(), 'Authenticated review dispatcher missing')
    spec = importlib.util.spec_from_file_location('mode1_review_dispatcher', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    state = module.approved_review(root, operation)
    decision = state['review']['decision']
    require(state.get('status') == 'REVIEWED',
            'Stage C review provenance must be REVIEWED')
    require(decision.get('reviewer') == 'ChatGPT-independent-review',
            'Authenticated reviewer identity required')
    corr = str(decision.get('correlation_id') or '')
    require(bool(corr) and re.fullmatch(r'HND-[A-Za-z0-9_-]+', corr),
            'Stage C review correlation missing or malformed')
    # HPCAJ mandatory bindings: correlation is REQUIRED (not optional),
    # attempt identity must be exact nonempty, reviewed commit pinned.
    declared = batch.get('review_correlation_id')
    require(bool(declared), 'Stage C manifest correlation binding required')
    require(str(declared) == corr, 'Stage C correlation mismatch')
    ident = str(batch.get('single_attempt_identity') or '')
    require(bool(ident) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{7,127}', ident),
            'Stage C attempt identity missing or malformed')
    require(str(decision.get('single_attempt_identity') or '') == ident,
            'Stage C attempt identity mismatch')
    reviewed_commit = str(batch.get('pinned_checkout_commit') or '')
    require(re.fullmatch(r'[0-9a-f]{40}', reviewed_commit),
            'Stage C reviewed runtime commit required (40-hex)')
    require(str(decision.get('reviewed_commit') or '') == reviewed_commit,
            'Stage C reviewed commit mismatch')
    require(decision.get('approval_scope') == 'STAGE_C_FORWARD_DIAGNOSTIC'
            and decision.get('goal_id') == 'METHOD_C_NORMAL_BASELINE_RESOLUTION_V1'
            and decision.get('task_id') == batch.get('review_task_id')
            and decision.get('single_attempt_identity') == batch.get('single_attempt_identity')
            and str(decision.get('manifest_sha256', '')).lower() == key.lower(),
            'Stage C review does not authorize this exact manifest')
    limits = {'maximum_wall_seconds': 14400, 'maximum_assembly_calls': 2000,
              'maximum_subproblem_wall_seconds': 600,
              'maximum_cumulative_subproblem_seconds': 1200,
              'maximum_operator_evals_per_subproblem': 4000,
              'maximum_stage_c_iterations': 100,
              'internal_soft_deadline_seconds_from_start': 1680,
              'external_wall_seconds': 1800}
    require(decision.get('execution_limits') == limits and batch.get('stage_c_limits') == limits,
            'Stage C execution limits mismatch')
    job = batch['jobs'][0]
    resources = {'cpus': job['cpus'], 'memory_gb': job['memory_gb'],
                 'walltime_hours': job['walltime_hours'], 'execution': job['execution']}
    require(len(batch['jobs']) == 1 and resources == {'cpus': 8, 'memory_gb': 32,
            'walltime_hours': 4, 'execution': 'shared-memory SMP'}
            and decision.get('resources') == resources,
            'Stage C resource binding mismatch')
    require(decision.get('immutable_inputs') == batch.get('immutable_inputs'),
            'Stage C immutable input binding mismatch')


def prepare(request,root=ROOT):
    batch,key,files=validate_manifest(request['manifest_path'],root)
    if batch.get('adapter') == 'mode1-python-coupled-newton-v1':
        require_python_review(batch, key, root)
    if batch.get('adapter') == 'mode1-python-stagec-v1':
        require_stagec_review(batch, key, root)
    proof=request['preflight']
    require(all(proof.get(k) is True for k in ('passed','pbs_email_verified','telegram_verified')),'Actual notification preflight failed')
    require(proof.get('candidate_manifest_sha256')==key and proof.get('file_hashes')==files,'Preflight is not bound to current manifest/files')
    require(proof.get('batch_spec_sha256')==digest(json.dumps(batch,sort_keys=True,separators=(',',':')).encode()),'Preflight batch mismatch')
    require(-30 <= (datetime.now(timezone.utc)-datetime.fromisoformat(proof['checked_at'])).total_seconds()<300,'Refresh technical preflight')
    # HPC reconciliation: resource-aware concurrency (was 1 for Case3 adapters).
    # Per-operation once-only reservations/identities still enforced downstream.
    max_active_limit = 12 if batch.get('adapter') in CASE3_METHODC_ADAPTERS else 12
    require(type(proof.get('active_job_count')) is int and 0<=proof['active_job_count']<max_active_limit,'Live scheduler resource count required')
    is_c3mc = (batch.get('adapter') in CASE3_METHODC_ADAPTERS)
    for job in batch['jobs']:
        dc=proof.get('datachecks',{}).get(job['id'],{})
        # R2 job-scoped bootstrap predicate (iter30 APPROVE): mirrors preflight scope.
        is_bootstrap_dc = (job.get('job_kind')=='DATACHECK_BOOTSTRAP' and (batch.get('adapter') in CASE3_METHODC_ADAPTERS or batch.get('adapter')=='mode1-qualified-batch-v2') and not job.get('depends_on'))
        if batch.get('adapter') in ('mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1'):
            require(dc.get('status')=='PYTHON_ENV_PASS' and dc.get('input_sha256')==files[job['input']], 'Python environment verification required')
            require(all(dc.get('dependency_hashes',{}).get(d)==files[d] for d in job.get('dependency_files',[])), 'Python dependency source-hash mismatch')
        elif is_bootstrap_dc:
            require(dc.get('status') in ('BOOTSTRAP_READY','PASS') and dc.get('input_sha256')==files[job['input']], 'Bootstrap datacheck input mismatch')
        elif is_c3mc and dc.get('status')=='PENDING_PREDECESSOR_DATACHECK' and job.get('depends_on'):
            require(dc.get('input_sha256')==files[job['input']], 'Pending solve input mismatch')
        else:
            require(dc.get('status')=='PASS' and dc.get('input_sha256')==files[job['input']] and re.fullmatch(r'[0-9a-f]{64}',dc.get('dat_sha256','')),'Input-bound datacheck required')
        for name in job.get('additional_datachecks', []):
            require(name.endswith('.dat') and Path(name).name == name, 'Unsafe additional datacheck')
            extra=dc.get('additional',{}).get(name,{})
            require(extra.get('status')=='PASS' and extra.get('input_sha256')==files.get(name[:-4]+'.inp') and
                    re.fullmatch(r'[0-9a-f]{64}',extra.get('dat_sha256','')), 'Additional input-bound datacheck required')
        if batch.get('adapter')=='mode1-uel-trace-v1':
            require(dc.get('source_sha256')==files[job['user_subroutine']] and proof.get('trace_datacheck_binding')=='PASS','Source-bound trace datacheck required')
    with locked(root):
        # Durable named-job once-only: a consumed (campaign,variant,kind)
        # can never be re-qualified by editing the manifest (new hash).
        # Same-hash refresh remains allowed; reserve() enforces once-only.
        require_named_job_fresh(batch, root, manifest_key=key)
        data=read_ledger(root)
        named_job_ledger(data, root)
        record=data['batches'].setdefault(key,{'manifest_path':str(Path(request['manifest_path']).resolve()),'attempts':{},'audit':[]})
        for jobid,item in receipts(root,key).items():
            require(any(j['id']==jobid and j['command_sha256']==item.get('command_sha256') for j in batch['jobs']),'Receipt command mismatch')
            require(re.fullmatch(r'\d+[.]mmaster02',item.get('pbs_job_id','')),'Malformed actual PBS receipt')
            # Import existing accepted jobs; never rerun after removing permits.
            record['attempts'][jobid]=max(1,record['attempts'].get(jobid,0))
        record['preflight']=proof
        record['qualified_at']=datetime.now(timezone.utc).isoformat()
        save_ledger(data,root)
    return key


def dependency_error(batch,key,job,root=ROOT,proof=None,record=None):
    if batch.get('adapter') == 'mode1-python-coupled-newton-v1':
        try:
            require_python_review(batch, key, root)
        except Exception as error:
            return 'Python Stage A/B independent review invalid: ' + str(error)
    if batch.get('adapter') == 'mode1-python-stagec-v1':
        try:
            require_stagec_review(batch, key, root)
        except Exception as error:
            return 'Python Stage C independent review invalid: ' + str(error)
    if not job.get('depends_on'):return None
    try:
        is_c3mc = (batch.get('adapter') in CASE3_METHODC_ADAPTERS)
        if is_c3mc:
            require(proof is not None, 'Preflight proof required for Case 3 dependent SOLVE')
            dc = proof.get('datachecks',{}).get(job['id'],{})
            require(dc.get('status')=='PASS' and re.fullmatch(r'[0-9a-f]{64}',dc.get('dat_sha256','')), 'Predecessor datacheck not completed/verified on scratch')
            require(re.fullmatch(r'[0-9a-fA-F]{64}', str(dc.get('receipt_sha256',''))), 'Missing compute-side N2_DATACHECK_RECEIPT hash')
            require(bool(dc.get('receipt_reservation_id')), 'Missing compute-side datacheck reservation_id')
        path=(root/batch['dependency_review_path']).resolve()
        require(path.is_relative_to((root/'project_coordination').resolve()),'Review outside coordination')
        require(path.is_file(),'Predecessor scientific review pending')
        review=load(path)
        require(review.get('scientific_review')=='PASS','Predecessor scientific review has not passed')
        require(review.get('batch_manifest_sha256')==key and review.get('terminal_exit_status')==0 and review.get('reviewed_by') and review.get('evidence_report'),'Incomplete predecessor review')
        actual=receipts(root,key)
        for predecessor in job['depends_on']:
            require(actual.get(predecessor,{}).get('pbs_job_id')==review.get('predecessor_pbs_job_id') and re.fullmatch(r'\d+[.]mmaster02',review.get('predecessor_pbs_job_id','')),'Actual predecessor PBS receipt missing')
            if is_c3mc:
                pred_res = actual.get(predecessor,{}).get('reservation_id') or (record or {}).get('reservations',{}).get(predecessor)
                require(bool(pred_res) and review.get('predecessor_reservation_id')==pred_res, 'Predecessor reservation_id mismatch with review')
                require(dc.get('receipt_reservation_id')==pred_res, 'Compute receipt reservation_id does not match predecessor reservation')
                require(str(review.get('datacheck_receipt_sha256','')).upper()==str(dc.get('receipt_sha256','')).upper(), 'Scientific review not bound to exact N2_DATACHECK_RECEIPT SHA-256')
                require(bool(str(dc.get('receipt_pbs_job_id') or '').strip()) and dc.get('receipt_pbs_job_id')==review.get('predecessor_pbs_job_id'), 'Compute receipt missing/mismatched pbs_job_id')
        require(batch.get('dependency_thresholds') and batch.get('required_state_checks'),'Scientific gates missing')
        for name,limit in batch['dependency_thresholds'].items():
            value=float(review['metrics'][name]);require(math.isfinite(value) and 0<=value<=limit,'Failed quantitative criterion: '+name)
        require(all(review.get('state_checks',{}).get(name) is True for name in batch['required_state_checks']),'State preservation unverified')
        hashes=review.get('evidence_hashes',{})
        require(hashes and all(re.fullmatch(r'[0-9a-fA-F]{64}',h) for h in hashes.values()),'Actual hashed evidence required')
        if is_c3mc:
            art_hashes = dc.get('artifact_hashes') or {}
            require(art_hashes.get('dat','')==str(hashes.get('dat','')).lower(), 'Review dat hash mismatches compute receipt dat')
            require(art_hashes.get('msg','')==str(hashes.get('msg','')).lower(), 'Review msg hash mismatches compute receipt msg')
            require(art_hashes.get('inp','')==str(hashes.get('inp','')).lower(), 'Review inp hash mismatches compute receipt inp')
            require(art_hashes.get('uel','')==str(hashes.get('uel','')).lower(), 'Review uel hash mismatches compute receipt uel')
            local_ev = review.get('local_evidence_paths') or {}
            for lk, lp_rel in local_ev.items():
                lp = (root / lp_rel).resolve()
                require(lp.is_relative_to(root.resolve()) and lp.is_file(), 'Missing local review evidence file: ' + lk)
                require(digest(lp.read_bytes()).lower() == str(hashes.get(lk,'')).lower(), 'Reopened local review evidence byte mismatch: ' + lk)
    except (ValueError,KeyError,TypeError) as error:return str(error)
    return None


def reserve(command,root=ROOT):
    with locked(root):
        data=read_ledger(root)
        for key,record in data['batches'].items():
            path=Path(record['manifest_path'])
            if not path.is_file() or digest(path.read_bytes())!=key:continue  # Superseded frozen revision, audit retained.
            try:
                candidate_batch=load(path)
            except Exception:
                continue
            matches=[j for j in candidate_batch.get('jobs',[]) if canonical(j.get('command',''))==canonical(command)]
            if not matches:continue
            batch,livekey,_=validate_manifest(record['manifest_path'],root)
            require(livekey==key,'Manifest changed; refresh technical preflight')
            require(len(matches)==1,'Ambiguous job command')
            job=matches[0]
            proof=record['preflight']
            checked=datetime.fromisoformat(proof['checked_at'])
            reservations=sum(1 for b in data['batches'].values() for event in b.get('audit',[]) if event.get('event')=='SUBMISSION_RESERVED' and datetime.fromisoformat(event['at'])>=checked)
            if batch.get('adapter') in CASE3_METHODC_ADAPTERS:
                require(proof['active_job_count']+reservations==0,'Case 3 single-job scheduler exclusivity violated: active job or pending reservation exists')
            else:
                require(proof['active_job_count']+reservations<4,'Project resource slots occupied; refresh technical scheduler preflight')
            require(record['attempts'].get(job['id'],0)==0 and job['id'] not in receipts(root,key),'Job already submitted/reserved; reconcile scheduler; no duplicate')
            # Durable named-job check across ALL manifest-hash revisions.
            named=named_job_ledger(data, root)
            ident=named_job_identity(batch, job)
            require(not (named.get(ident) or {}).get('count',0),'Named job already consumed (once-only, hash-independent): '+ident)
            error=dependency_error(batch,key,job,root,proof=proof,record=record);require(error is None,error)
            res_id = 'RES-M1C3-N2-%s-%s' % (key[:12].upper(), job['id'])
            record.setdefault('reservations', {})[job['id']] = res_id
            record['attempts'][job['id']]=1
            now_iso=datetime.now(timezone.utc).isoformat()
            record['audit'].append({'job':job['id'],'event':'SUBMISSION_RESERVED','reservation_id':res_id,'at':now_iso,'command_sha256':job['command_sha256']})
            entry=named.setdefault(ident,{'count':0,'job_ids':[],'manifest_keys':[],'events':[]})
            entry['count']=entry.get('count',0)+1
            if job['id'] not in entry['job_ids']: entry['job_ids'].append(job['id'])
            if key not in entry['manifest_keys']: entry['manifest_keys'].append(key)
            entry['events'].append({'job':job['id'],'count':1,'event':'SUBMISSION_RESERVED','reservation_id':res_id,'at':now_iso,'manifest_key':key})
            save_ledger(data,root);return res_id
        raise ValueError('No matching technically qualified manifest; run Invoke-Mode1Execution.ps1')


def status(key,root=ROOT):
    data=read_ledger(root);record=data['batches'][key];batch,actual,_=validate_manifest(record['manifest_path'],root)
    require(actual==key,'Manifest changed; refresh preflight')
    proof=record.get('preflight')
    ready=[];blocked=[]
    for job in batch['jobs']:
        if record['attempts'].get(job['id'],0) or job['id'] in receipts(root,key):continue
        error=dependency_error(batch,key,job,root,proof=proof,record=record)
        if error:blocked.append({'job':job['id'],'reason':error})
        else:ready.append(job['id'])
    return {'ready_jobs':ready,'blocked_jobs':blocked,'attempts':record['attempts']}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--prepare',action='store_true');parser.add_argument('--command64');parser.add_argument('--status')
    args=parser.parse_args()
    try:
        if args.prepare:
            incoming=sys.stdin.read().lstrip('\ufeff\xef\xbb\xbf')
            require(bool(incoming.strip()),'Empty technical preflight transport')
            try:
                if not incoming.lstrip().startswith('{'):incoming=base64.b64decode(incoming.strip(),validate=True).decode('utf-8')
                request=json.loads(incoming)
            except json.JSONDecodeError as error:raise ValueError('Invalid technical preflight JSON transport') from error
            print(json.dumps({'manifest_sha256':prepare(request)}))
        elif args.status:print(json.dumps(status(args.status)))
        elif args.command64:
            res_id=reserve(base64.b64decode(args.command64,validate=True).decode());print(json.dumps({'decision':'allow','reservation_id':res_id}))
        else:raise ValueError('Missing technical execution action')
    except Exception as error:
        print(json.dumps({'decision':'deny','reason':str(error)}));return 1
    return 0

if __name__=='__main__':sys.exit(main())
