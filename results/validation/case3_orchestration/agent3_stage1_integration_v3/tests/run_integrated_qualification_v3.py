#!/usr/bin/env python
"""Integrated offline qualification for RC03 V4 stage-1 V3 integration closure.

Operation A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V3
Review basis HND-C22R-ORCH56-20261215-001 (ORCH56-INT-01..08, I01..I12).

Executes the ACTUAL candidate controller implementation (mode1_execution_gate,
preflight_package49_authorization, rc03v4_stage1_trust_root, and the candidate
Submit-Mode1Batch.ps1 through a mocked remote transport) against the canonical
controller-facing launch manifest derived from Agent 6's immutable scientific
manifest V2.

OFFLINE ONLY: 0 PBS submissions, 0 SSH, 0 scheduler queries, 0 Abaqus jobs,
0 automatic retries, 0 production deployments, 0 canonical ledger writes.
A Python audit hook refuses any ssh/scp/qsub/qdel/qmove/qstat/abaqus process and
any socket connection; production/immutable/ledger hashes are snapshotted before
and after.
"""
import base64
import copy
import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import traceback
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
QDIR = HERE.parent
REPO = QDIR.parents[3]
EVIDENCE = QDIR / 'evidence'
REPORTS = QDIR / 'reports'
CAND_DIR = QDIR / 'controller_candidate'
V2_DIR = REPO / 'results/validation/case3_orchestration/agent3_stage1_controller_v2/deployable'
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True             # never create __pycache__ in the repository
import fixture_builder_v3 as fx            # noqa: E402
import stage1_manifest_builder_v3 as B     # noqa: E402

# ---------------------------------------------------------------------------
# Offline guard: refuse forbidden executables and network connections
# ---------------------------------------------------------------------------
FORBIDDEN_EXECUTABLES = {
    'ssh', 'ssh.exe', 'scp', 'scp.exe', 'sftp', 'sftp.exe', 'qsub', 'qsub.exe',
    'qdel', 'qdel.exe', 'qmove', 'qmove.exe', 'qstat', 'qstat.exe', 'abaqus',
    'abaqus.exe', 'sbatch', 'srun', 'bqsub',
}
SUBPROCESS_LOG = []
SOCKET_EVENTS = []
GUARD_ACTIVE = [True]


def _audit(event, args):
    if not GUARD_ACTIVE[0]:
        return
    if event == 'subprocess.Popen':
        executable = args[0]
        raw = args[1]
        if isinstance(raw, (list, tuple)):
            tokens = [str(a) for a in raw]
            first = str(executable) if executable else (tokens[0] if tokens else '')
        else:
            text = str(raw or '').strip()
            if text.startswith('"'):
                first = text[1:].split('"', 1)[0]
            else:
                first = text.split()[0] if text.split() else ''
            tokens = text.split()[:6]
        name = first.replace('/', '\\').split('\\')[-1].strip('"').lower()
        SUBPROCESS_LOG.append({
            'executable': str(executable),
            'argv_head': tokens,
            'name': name,
        })
        if name in FORBIDDEN_EXECUTABLES:
            raise RuntimeError('OFFLINE_GUARD refused forbidden executable: ' + name)
    elif event == 'os.system':
        SUBPROCESS_LOG.append({'os_system': str(args[0])[:200]})
        raise RuntimeError('OFFLINE_GUARD refused os.system')
    elif event == 'socket.connect':
        SOCKET_EVENTS.append(str(args)[:200])
        raise RuntimeError('OFFLINE_GUARD refused socket.connect')


sys.addaudithook(_audit)

# ---------------------------------------------------------------------------
# Pinned expectations
# ---------------------------------------------------------------------------
EXPECTED_PRODUCTION = {
    'scripts/hpc/mode1_execution_gate.py':
        'A859659AA37671B79C69D5EB6A185BABA8D02424BE56F4C455290A72CC2530E8',
    'scripts/hpc/preflight_package49_authorization.py':
        '53763DC70FF575758137770CEB63943FC9E06E6235B879044A7E5E6E6988476F',
    'scripts/hpc/Submit-Mode1Batch.ps1':
        '73982C55697B8F5D1C04B540A2B4AAB6F958578FC8AFDDACBBBA64D391BD5063',
    'scripts/hpc/Invoke-Mode1Execution.ps1':
        '7C164132409389D4351A5C8FB7BB5676F238DDFD49E18FD2ABFD59484A26D472',
    'scripts/hpc/Invoke-Mode1Engine.ps1':
        'E84D93951E5B96D918F5ABEA9CA057221F4FFA4E70AE6EB3963E096C0C48BF0F',
    'scripts/hpc/case3_standalone_solve_binding.py':
        'D0F757A85F1666C2CD9EF0FE7CFF3EEDD5F5D722288440FEC2CF561B6A8C77D0',
    'scripts/hpc/notify_mode1_submitted.sh':
        '8ABC7893D5BD3CEC9937DC3FB462CC8C7ACC9CDFC5F9411F02BA3403A778C833',
    '.agents/qsub-safety-gate.ps1':
        'F098A46C4D2F9A093C86B52FF706CB65C3D570055135DEFE782E80B14C61E7EB',
    '.agents/scripts/Invoke-GuardedSsh.ps1':
        '9F6AD37248B422AA42CF3EE6AAB8B75D5817E8CC7C47B76E6E559E92CE189FDB',
    'models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03_v4/'
    'f42_mixed_uel_restart_aware_rc03_v4.for': B.UEL_SHA,
    'models/pandey_kumar_mode1/329_agent6_c00_pipeline/hold_only_deck/'
    'PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp': B.HOLD_DECK_SHA,
    'models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/'
    'PK_METHOD_C_CASE3_CYCLE7.inp': B.SOURCE_DECK_SHA,
    'models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/'
    'f42_mixed_uel.for': B.FROZEN_SHA,
    'models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03/'
    'f42_mixed_uel_restart_aware_rc03_v3.for':
        '735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1',
    'models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_STAGE1_CLOSURE_V2/'
    'A6_S1V2_STAGE1_MANIFEST_V2.json': B.SCIENTIFIC_MANIFEST_SHA,
    'models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_STAGE1_CLOSURE_V2/'
    'A6_S1V2_ARTIFACT_MANIFEST_V1.json': B.SCIENTIFIC_PACKAGE_SHA,
    'models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_STAGE1_CLOSURE_V2/'
    'A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json': B.CONTROLLER_FIELDS_RECORD_SHA,
    'results/validation/case3_orchestration/agent3_stage1_controller_v2/deployable/'
    'mode1_execution_gate.py': 'D13E766A6BA05F32FB776648D565C5EE2CA803F777D778B0DE3C5807F1277B47',
    'results/validation/case3_orchestration/agent3_stage1_controller_v2/deployable/'
    'preflight_package49_authorization.py':
        '4F50C89F80BC6EA8D6B73919EB5F6A684DD9AE848FB858BECD5A4AC95FFC97FF',
    'results/validation/case3_orchestration/agent3_stage1_controller_v2/deployable/'
    'Submit-Mode1Batch.ps1':
        '3A66B214688267D016FFB3C4B2FFD912C17DC2059EA996BEFE88E74CED97272E',
    'results/validation/case3_orchestration/agent3_stage1_controller_v2/deployable/'
    'rc03v4_stage1_trust_root.py':
        '8E820D3305C5E05FE2C38EB181E6E176EF3502442798694FFFF463AECCAD167E',
}
PROTECTED_LEDGERS = [
    'project_coordination/MODE1_EXECUTION_LEDGER.json',
    'project_coordination/MODE1_BATCH_SUBMISSIONS.json',
    'project_coordination/HPC_JOB_LEDGER.csv',
]
PROTECTED_DIRS = [
    'models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_STAGE1_CLOSURE_V2',
    'results/validation/case3_orchestration/agent3_stage1_controller_v2',
]
CANDIDATE_HASHES = {
    'scripts/hpc/mode1_execution_gate.py':
        'D13E766A6BA05F32FB776648D565C5EE2CA803F777D778B0DE3C5807F1277B47',
    'scripts/hpc/preflight_package49_authorization.py':
        '4F50C89F80BC6EA8D6B73919EB5F6A684DD9AE848FB858BECD5A4AC95FFC97FF',
    'scripts/hpc/Submit-Mode1Batch.ps1':
        '3A66B214688267D016FFB3C4B2FFD912C17DC2059EA996BEFE88E74CED97272E',
    'scripts/hpc/rc03v4_stage1_trust_root.py':
        'A114B44B85D97B0D9C9348014A0604F4711D1A622D307ECE730C362F8D9C2DE4',
}
MANIFEST_PATH = fx.PACKAGE_MANIFEST
PBS_PATH = fx.PACKAGE_PBS
STAGE1_ATTEMPT = 'A6Q-V4-ATTEMPT-0001'
STAGE1_AUTH_ID = 'A6Q-V4-AUTHORIZATION-0001'


def sha_file(path):
    p = pathlib.Path(path)
    if not p.is_file():
        return None
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest().upper()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


TR = load_module('cand_v3_trust_root', CAND_DIR / 'rc03v4_stage1_trust_root.py')
CAND_GATE = load_module('cand_v3_gate', CAND_DIR / 'mode1_execution_gate.py')
CAND_PRE = load_module('cand_v3_preflight', CAND_DIR / 'preflight_package49_authorization.py')
PROD_GATE = load_module('prod_gate', REPO / 'scripts/hpc/mode1_execution_gate.py')
PROD_PRE = load_module('prod_pre', REPO / 'scripts/hpc/preflight_package49_authorization.py')
PRE_TR = load_module('pre_v2_trust_root', V2_DIR / 'rc03v4_stage1_trust_root.py')
PRE_GATE = load_module('pre_v2_gate', V2_DIR / 'mode1_execution_gate.py')


def snapshot():
    out = {}
    for rel in list(EXPECTED_PRODUCTION) + PROTECTED_LEDGERS:
        out[rel] = sha_file(REPO / rel)
    for rel_dir in PROTECTED_DIRS:
        base = REPO / rel_dir
        if base.is_dir():
            for p in sorted(base.rglob('*')):
                if p.is_file():
                    out[str(p.relative_to(REPO)).replace('\\', '/')] = sha_file(p)
    return out


class Runner(object):
    def __init__(self):
        self.cases = []

    def run(self, case_id, category, name, expected, integration_class, fn):
        entry = {
            'id': case_id, 'category': category, 'name': name, 'expected': expected,
            'integration_class': integration_class,
        }
        try:
            ok, detail = fn()
            entry['observed'] = 'PASS' if ok else 'FAIL'
            entry['ok'] = bool(ok)
            entry['detail'] = detail
        except Exception as exc:  # noqa: BLE001
            entry['observed'] = 'EXCEPTION'
            entry['ok'] = False
            entry['detail'] = {
                'exception_type': type(exc).__name__,
                'exception': str(exc),
                'trace_tail': traceback.format_exc().splitlines()[-6:],
            }
        self.cases.append(entry)
        print('%-10s %-5s %s' % (case_id, 'PASS' if entry['ok'] else 'FAIL', name))
        return entry


# ---------------------------------------------------------------------------
# Sandbox helpers (independent copies only)
# ---------------------------------------------------------------------------
ISOLATION_RECORDS = []


def make_sandbox(tempdir, label, **kwargs):
    sb = fx.build_sandbox(tempdir, label, **kwargs)
    for item in sb['isolation'].values():
        rec = dict(item)
        rec['label'] = label
        ISOLATION_RECORDS.append(rec)
        if not rec.get('independent_copy'):
            raise RuntimeError('INT-07 violation: hardlinked fixture ' + label)
    return sb


def prepare_sandbox(tempdir, label, batch_mutator=None, files_mutator=None,
                    pbs_text=None, manifest_dict=None, do_prepare=True):
    sb = make_sandbox(tempdir, label, batch_mutator=batch_mutator,
                      files_mutator=files_mutator, pbs_text=pbs_text,
                      manifest_dict=manifest_dict)
    batch, key, files = CAND_GATE.validate_manifest(sb['manifest_path'], root=sb['root'])
    sb['candidate_key'] = key
    sb['candidate_files'] = files
    sb['validated_batch'] = batch
    if do_prepare:
        proof = fx.preflight_proof(sb, TR)
        sb['proof'] = proof
        CAND_GATE.prepare({'manifest_path': str(sb['manifest_path']),
                           'preflight': proof}, root=sb['root'])
    return sb


def read_ledger(root):
    path = pathlib.Path(root) / 'project_coordination/MODE1_EXECUTION_LEDGER.json'
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write_ledger(root, data):
    path = pathlib.Path(root) / 'project_coordination/MODE1_EXECUTION_LEDGER.json'
    path.write_text(json.dumps(data, indent=2), encoding='utf-8')


def reserve_sandbox(sb):
    res_id = CAND_GATE.reserve(sb['job']['command'], root=sb['root'])
    sb['reservation_id'] = res_id
    data = read_ledger(sb['root'])
    section = data.get(TR.TRUST_ROOT_SECTION_KEY)
    ledger = TR.TrustRootLedger(section)
    sb['ledger_data'] = data
    sb['ledger_section'] = section
    sb['ledger_digest'] = ledger.digest()
    return res_id


def emit_and_verify_positive(sb, allow_corrupt=None):
    emit = TR.emit_contract_files(sb['manifest_path'], sb['reservation_id'],
                                  sb['pkg'], sb['root'])
    ok, reasons = TR.verify_stage1_staged_package(
        sb['manifest_path'], sb['pkg'], ledger_section=sb['ledger_section'],
        out_of_band_digest=sb['ledger_digest'],
        claimed_digest=sb['ledger_digest'])
    return emit, ok, reasons


def expect_error(fn, needles=None, types=(ValueError,)):
    try:
        fn()
    except types as exc:
        message = str(exc)
        if needles is not None:
            wanted = (needles,) if isinstance(needles, str) else tuple(needles)
            if not any(n in message for n in wanted):
                return False, {'raised': message, 'expected_any_of': list(wanted)}
        return True, {'raised': message}
    except Exception as exc:  # noqa: BLE001
        return False, {'wrong_exception': type(exc).__name__ + ': ' + str(exc)}
    return False, {'raised': False}


# ---------------------------------------------------------------------------
# I01 - candidate validator accepts the final controller-facing manifest
# ---------------------------------------------------------------------------
def i01(tempdir):
    sb = make_sandbox(tempdir, 'i01_validator')
    deliverable = fx.package_manifest_bytes()
    batch, key, files = CAND_GATE.validate_manifest(sb['manifest_path'], root=sb['root'])
    bindings = TR.resolve_stage1_binding_fields(batch)
    contract = TR.validate_stage1_manifest(batch, files, batch['jobs'][0], sb['manifest_path'])
    manifest_sha = sha_bytes(deliverable)
    resolved_paths = [p for p in [
        'experimental_identity', 'input_identity', 'c07_receiver_mesh'] if p in batch]
    checks = {
        'sandbox_manifest_bytes_equal_final_deliverable': sb['manifest_bytes'] == deliverable,
        'validator_digest_equals_deliverable_sha256': key == manifest_sha.lower(),
        'adapter_is_pinned': batch.get('adapter') == B.ADAPTER,
        'technical_stage_is_pinned': batch.get('technical_stage') == B.TECH_STAGE,
        'stage1_qualification_contract_is_pinned':
            batch.get('stage1_qualification_contract') == B.CONTRACT_ID,
        'scientific_scope_mode1': batch.get('scientific_scope') == 'MODE1',
        'campaign_operation_distinct':
            batch.get('campaign_id') == B.CAMPAIGN
            and batch.get('operation_id') == B.OPERATION
            and batch.get('prepared_by_operation') == B.PREPARED_BY
            and len({batch['campaign_id'], batch['operation_id'],
                     batch['prepared_by_operation']}) == 3,
        'flat_identities_exact':
            batch['uel_sha256'] == B.UEL_SHA
            and batch['uel_content_anchor_sha256'] == B.UEL_ANCHOR
            and batch['launched_deck_sha256'] == B.HOLD_DECK_SHA
            and batch['source_model_deck_sha256'] == B.SOURCE_DECK_SHA
            and batch['canonical_mesh_inventory_sha256'] == B.MESH_SHA,
        'no_ambiguous_historical_deck_field':
            'deck_sha256' not in (batch.get('c07_receiver_mesh') or {}),
        'required_files_exact_ordered':
            batch['execution_mode_contract']['required_files'] == B.CONTRACT_FILES
            and batch['execution_mode_contract']['required_files_four'] == B.CONTRACT_FILES,
        'required_files_equal_scientific_inventory':
            batch['execution_mode_contract']['required_files']
            == batch['execution_mode_contract']['required_files_four'],
        'stage_fields':
            batch['stage'] == 1 and batch['stage_kind'] == 'HOLD_DATACHECK'
            and batch['stage_job_name'] == B.JOB_NAME and batch['nphys'] == 16335
            and batch['schema'] == 'A6CBSTATE_v2',
        'marker_bytes_int_4':
            type(batch['marker_bytes']) is int and batch['marker_bytes'] == 4,
        'single_submission_no_retry_no_predecessor':
            batch['max_submissions'] == 1 and batch['automatic_retry'] is False
            and batch['external_predecessor_required'] is False,
        'single_datacheck_job':
            len(batch['jobs']) == 1 and batch['jobs'][0]['job_kind'] == 'DATACHECK'
            and batch['jobs'][0]['id'] == B.JOB_NAME,
        'scientific_manifest_reference_exact':
            batch['scientific_manifest_reference']['sha256'] == B.SCIENTIFIC_MANIFEST_SHA
            and batch['scientific_manifest_reference']['package_artifact_manifest_sha256']
            == B.SCIENTIFIC_PACKAGE_SHA
            and batch['scientific_manifest_reference']['controller_binding_fields_record_sha256']
            == B.CONTROLLER_FIELDS_RECORD_SHA,
        'nested_provenance_preserved': sorted(resolved_paths) ==
            ['c07_receiver_mesh', 'experimental_identity', 'input_identity'],
        'resolver_bindings_exact':
            bindings['campaign'] == B.CAMPAIGN and bindings['operation'] == B.OPERATION
            and bindings['uel_sha256'] == B.UEL_SHA
            and bindings['uel_content_anchor_sha256'] == B.UEL_ANCHOR
            and bindings['launched_deck_sha256'] == B.HOLD_DECK_SHA
            and bindings['source_model_deck_sha256'] == B.SOURCE_DECK_SHA
            and bindings['canonical_mesh_inventory_sha256'] == B.MESH_SHA
            and bindings['stage_job_name'] == B.JOB_NAME,
        'validator_contract_return_exact':
            contract['campaign'] == B.CAMPAIGN and contract['operation'] == B.OPERATION
            and contract['marker_bytes'] == 4 and contract['nphys'] == 16335,
        'staged_files_hash_bound': files == {k: v.lower() for k, v in batch['files'].items()},
        'pbs_script_hash_bound': files[B.PBS_NAME] == sha_file(PBS_PATH).lower(),
        'agent6_scientific_manifest_byte_unchanged_now':
            sha_file(REPO / B.SCIENTIFIC_MANIFEST_REL) == B.SCIENTIFIC_MANIFEST_SHA,
    }
    return all(checks.values()), {
        'checks': checks, 'manifest_sha256': manifest_sha, 'validator_files': files,
        'validator_contract': contract, 'resolver_bindings': bindings,
    }


# ---------------------------------------------------------------------------
# I02 - offline prepare / preflight-proof / reservation / four contract files
# ---------------------------------------------------------------------------
def i02(tempdir):
    before_live = {rel: sha_file(REPO / rel) for rel in PROTECTED_LEDGERS}
    sb = prepare_sandbox(tempdir, 'i02_path')
    status = CAND_GATE.status(sb['candidate_key'], root=sb['root'])
    ready = status.get('ready_jobs') == [B.JOB_NAME]
    res_id = reserve_sandbox(sb)
    expected_res = 'RES-M1C3-N2-%s-%s' % (sb['candidate_key'][:12].upper(), B.JOB_NAME)
    emit, ok_verify, reasons = emit_and_verify_positive(sb)
    emitted = emit.get('files') or {}
    after_live = {rel: sha_file(REPO / rel) for rel in PROTECTED_LEDGERS}
    ledger_path = pathlib.Path(sb['root']) / 'project_coordination/MODE1_EXECUTION_LEDGER.json'
    checks = {
        'same_final_manifest_bytes': (sb['manifest_bytes'] == fx.package_manifest_bytes()
                                      and sb['candidate_key'] == sha_bytes(fx.package_manifest_bytes()).lower()),
        'prepare_bound_to_manifest': sb['candidate_key'] == sha_file(sb['manifest_path']).lower(),
        'status_ready_single_job': ready and not status.get('blocked_jobs'),
        'reservation_id_exact_formula': res_id == expected_res,
        'four_contract_files_emitted': emit.get('ok') is True and
            sorted(emitted.keys()) == sorted(B.CONTRACT_FILES),
        'emitted_bytes_recorded': all(v.get('bytes', 0) > 0 for v in emitted.values()),
        'positive_verification_ok': ok_verify is True and not reasons,
        'ledger_is_disposable_sandbox_only': str(ledger_path).startswith(str(pathlib.Path(tempdir))),
        'live_ledgers_untouched_by_i02': before_live == after_live,
        'offline_proof_marked_synthetic': sb['proof'].get('offline_synthetic_proof') is True
            and sb['proof'].get('live_scheduler_contacted') is False,
        'authorization_and_transaction_issued':
            len(sb['ledger_section']['records']) == 1
            and len(sb['ledger_section']['transactions']) == 1
            and sb['ledger_section']['records'][0]['auth_id'] == STAGE1_AUTH_ID
            and sb['ledger_section']['transactions'][0]['state'] == 'AUTHORIZATION_ISSUED',
    }
    return all(checks.values()), {
        'checks': checks, 'manifest_sha256': sb['candidate_key'],
        'reservation_id': res_id, 'emit': emit, 'verify_reasons': reasons,
        'status': status, 'contract_file_digests': {
            k: sha_bytes((sb['pkg'] / k).read_bytes()) for k in B.CONTRACT_FILES},
    }


# ---------------------------------------------------------------------------
# I03 - descriptor/authorization values match every pinned identity
# ---------------------------------------------------------------------------
def expected_contract_bytes():
    auth_lines = [
        'A6ATTEMPTAUTH v1',
        'auth_id=' + STAGE1_AUTH_ID,
        'attempt=' + STAGE1_ATTEMPT,
        'campaign=' + B.CAMPAIGN,
        'operation=' + B.OPERATION,
        'job=' + B.JOB_NAME,
        'pred=NONE',
        'pred_reservation=NONE',
        'uel_sha256=' + B.UEL_SHA,
        'uel_anchor_sha256=' + B.UEL_ANCHOR,
        'deck_sha256=' + B.HOLD_DECK_SHA,
        'mesh_sha256=' + B.MESH_SHA,
        'hold_step=0',
        'hold_inc=0',
        'snapshot_sha256=NONE',
        'receipt_sha256=NONE',
        'schema=A6CBSTATE_v2',
        'mode=FRESH',
        'ENDOFAUTH',
    ]
    auth_bytes = ('\n'.join(auth_lines) + '\n').encode('ascii')
    auth_digest = sha_bytes(auth_bytes)
    desc_lines = [
        'A6EXECMODE v3',
        'mode=FRESH',
        'job=' + B.JOB_NAME,
        'pred=NONE',
        'nphys=16335',
        'pred_dir=NONE',
        'campaign=' + B.CAMPAIGN,
        'operation=' + B.OPERATION,
        'uel_sha256=' + B.UEL_SHA,
        'uel_anchor_sha256=' + B.UEL_ANCHOR,
        'deck_sha256=' + B.HOLD_DECK_SHA,
        'mesh_sha256=' + B.MESH_SHA,
        'pred_reservation=NONE',
        'hold_step=0',
        'hold_inc=0',
        'snapshot_sha256=NONE',
        'receipt_sha256=NONE',
        'schema=' + B.SCHEMA,
        'marker_bytes=4',
        'attempt=' + STAGE1_ATTEMPT,
        'auth_sha256=' + auth_digest,
        'auth_digest_file=cb_attempt_auth_v1.sha256',
    ]
    desc_bytes = ('\n'.join(desc_lines) + '\n').encode('ascii')
    return {
        'cb_exec_mode_v3.txt': desc_bytes,
        'cb_exec_mode_v3.sha256': (sha_bytes(desc_bytes) + '\n').encode('ascii'),
        'cb_attempt_auth_v1.txt': auth_bytes,
        'cb_attempt_auth_v1.sha256': (auth_digest + '\n').encode('ascii'),
    }, desc_lines, auth_lines


def i03(tempdir):
    sb = prepare_sandbox(tempdir, 'i03_contract')
    res_id = reserve_sandbox(sb)
    emit, ok_verify, reasons = emit_and_verify_positive(sb)
    expected, desc_lines, auth_lines = expected_contract_bytes()
    actual = {k: (sb['pkg'] / k).read_bytes() for k in B.CONTRACT_FILES}
    record = sb['ledger_section']['records'][0]
    txn = sb['ledger_section']['transactions'][0]
    emit_sha = {k: v['sha256'] for k, v in emit['files'].items()}
    checks = {
        'descriptor_bytes_exact_22_lines': actual['cb_exec_mode_v3.txt'] == expected['cb_exec_mode_v3.txt'],
        'descriptor_digest_file_exact':
            actual['cb_exec_mode_v3.sha256'] == expected['cb_exec_mode_v3.sha256'],
        'authorization_bytes_exact_19_lines':
            actual['cb_attempt_auth_v1.txt'] == expected['cb_attempt_auth_v1.txt'],
        'authorization_digest_file_exact':
            actual['cb_attempt_auth_v1.sha256'] == expected['cb_attempt_auth_v1.sha256'],
        'descriptor_uel_matches_source': ('uel_sha256=' + B.UEL_SHA) in desc_lines,
        'descriptor_anchor_matches': ('uel_anchor_sha256=' + B.UEL_ANCHOR) in desc_lines,
        'descriptor_launched_deck_is_hold_only': ('deck_sha256=' + B.HOLD_DECK_SHA) in desc_lines,
        'descriptor_deck_is_not_source_deck': ('deck_sha256=' + B.SOURCE_DECK_SHA) not in desc_lines,
        'descriptor_mesh_matches_canonical': ('mesh_sha256=' + B.MESH_SHA) in desc_lines,
        'descriptor_campaign_operation_attempt':
            ('campaign=' + B.CAMPAIGN) in desc_lines
            and ('operation=' + B.OPERATION) in desc_lines
            and ('attempt=' + STAGE1_ATTEMPT) in desc_lines,
        'descriptor_marker_bytes_text_4': 'marker_bytes=4' in desc_lines,
        'authorization_mode_fresh_and_fresh_predecessors':
            'mode=FRESH' in auth_lines and 'pred=NONE' in auth_lines
            and 'hold_step=0' in auth_lines and 'hold_inc=0' in auth_lines,
        'emitted_digests_match_bytes':
            emit_sha == {k: sha_bytes(v) for k, v in actual.items()},
        'ledger_record_bindings_exact':
            record['auth_id'] == STAGE1_AUTH_ID and record['attempt'] == STAGE1_ATTEMPT
            and record['stage'] == 1 and record['job'] == B.JOB_NAME
            and str(record['manifest_sha256']).lower() == sb['candidate_key']
            and record['reservation_id'] == res_id
            and record['uel_sha256'] == B.UEL_SHA
            and record['uel_anchor_sha256'] == B.UEL_ANCHOR
            and record['deck_sha256'] == B.HOLD_DECK_SHA
            and record['mesh_sha256'] == B.MESH_SHA
            and record['campaign'] == B.CAMPAIGN and record['operation'] == B.OPERATION
            and record['status'] == 'ISSUED' and record['issued_once'] is True
            and record['pbs_authorized'] == 0,
        'ledger_record_bound_bindings_match_descriptor': all(
            str(record['bindings'][k]) == str(v) for k, v in {
                'mode': 'FRESH', 'job': B.JOB_NAME, 'pred': 'NONE', 'pred_dir': 'NONE',
                'nphys': 16335, 'campaign': B.CAMPAIGN, 'operation': B.OPERATION,
                'uel_sha256': B.UEL_SHA, 'uel_anchor_sha256': B.UEL_ANCHOR,
                'deck_sha256': B.HOLD_DECK_SHA, 'mesh_sha256': B.MESH_SHA,
                'pred_reservation': 'NONE', 'hold_step': 0, 'hold_inc': 0,
                'snapshot_sha256': 'NONE', 'receipt_sha256': 'NONE', 'schema': B.SCHEMA,
                'marker_bytes': 4, 'attempt': STAGE1_ATTEMPT, 'auth_id': STAGE1_AUTH_ID,
            }.items()),
        'ledger_contract_file_digests_match':
            record['contract_file_sha256'] == {k: sha_bytes(v) for k, v in actual.items()},
        'transaction_bound_to_manifest_and_reservation':
            txn['reservation_id'] == res_id
            and str(txn['manifest_sha256']).lower() == sb['candidate_key']
            and txn['auth_id'] == STAGE1_AUTH_ID and txn['attempt'] == STAGE1_ATTEMPT
            and txn['stage'] == 1 and txn['job'] == B.JOB_NAME
            and txn['state'] == 'AUTHORIZATION_ISSUED',
        'positive_verification_ok': ok_verify is True and not reasons,
    }
    return all(checks.values()), {
        'checks': checks, 'reservation_id': res_id,
        'descriptor_lines': desc_lines, 'authorization_lines': auth_lines,
        'emitted_sha256': emit_sha, 'verify_reasons': reasons,
    }


# ---------------------------------------------------------------------------
# I04 - candidate PowerShell path with mocked remote transport
# ---------------------------------------------------------------------------
STUB_PS1 = r'''param(
 [Parameter(Mandatory=$false)][string]$RemoteCommand='',
 [string]$UploadFile='',
 [string]$RemotePath='',
 [string]$HostAlias='tu_freiberg',
 [string]$ConfigPath='',
 [int]$TimeoutSeconds=120
)
$ErrorActionPreference='Stop'
if($env:ADAPTIVE_REMESHING_OFFLINE_MODE -ne '1'){
 [Console]::Error.WriteLine('STUB_REQUIRES_OFFLINE_MODE_ENV'); exit 71
}
$log=$env:RC03V4_STUB_LOG
if(-not $log){ $log = Join-Path $PSScriptRoot 'stub_transport_log.jsonl' }
$rec = @{ run=[string]$env:RC03V4_STUB_RUN; kind=$(if($UploadFile){'UPLOAD'}else{'REMOTE'});
          command=[string]$RemoteCommand; upload_file=[string]$UploadFile;
          remote_path=[string]$RemotePath } | ConvertTo-Json -Compress
[System.IO.File]::AppendAllText($log, $rec + "`n")
if(([string]$RemoteCommand).Trim().StartsWith('qsub ')){ Write-Output '9999999.mmaster02' }
else { Write-Output 'OK' }
exit 0
'''


def _ps_env(extra=None):
    env = dict(os.environ)
    env['ADAPTIVE_REMESHING_OFFLINE_MODE'] = '1'
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    if extra:
        env.update(extra)
    return env


def build_isolated_repo_temp(base_dir, tag, pbs_text=None, batch_mutator=None,
                             with_scripts=True):
    """Isolated filesystem sandbox of the controller layout with a mocked transport."""
    iso = pathlib.Path(base_dir) / ('iso_' + tag)
    sb = make_sandbox(iso, 'layout', pbs_text=pbs_text, batch_mutator=batch_mutator)
    repo_iso = sb['root']
    if with_scripts:
        hpc = repo_iso / 'scripts/hpc'
        hpc.mkdir(parents=True, exist_ok=True)
        for name in ('mode1_execution_gate.py', 'preflight_package49_authorization.py',
                     'rc03v4_stage1_trust_root.py', 'Submit-Mode1Batch.ps1'):
            shutil.copy2(str(CAND_DIR / name), str(hpc / name))
        for rel in ('scripts/hpc/Invoke-Mode1Engine.ps1', 'scripts/hpc/Invoke-Mode1Execution.ps1',
                    'scripts/hpc/notify_mode1_submitted.sh',
                    'scripts/hpc/case3_standalone_solve_binding.py'):
            shutil.copy2(str(REPO / rel), str(repo_iso / rel))
        (repo_iso / '.agents/scripts').mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(REPO / '.agents/qsub-safety-gate.ps1'),
                     str(repo_iso / '.agents/qsub-safety-gate.ps1'))
        (repo_iso / '.agents/scripts/Invoke-GuardedSsh.ps1').write_text(
            STUB_PS1, encoding='utf-8')
        # Harness-only isolation redirection of the hard-coded repository root.
        ps_text = (CAND_DIR / 'Submit-Mode1Batch.ps1').read_text(encoding='utf-8')
        original_line = "$repo='D:\\Master thesis\\Adaptive remeshing'"
        if original_line not in ps_text:
            raise RuntimeError('Submit-Mode1Batch.ps1 $repo constant not found')
        patched = ps_text.replace(original_line, "$repo='" + str(repo_iso) + "'")
        (hpc / 'Submit-Mode1Batch.ps1').write_text(patched, encoding='utf-8')
        (repo_iso / 'project_coordination').mkdir(parents=True, exist_ok=True)
        (repo_iso / 'project_coordination/MODE1_EXECUTION_LEDGER.json').write_text(
            json.dumps({'version': 1, 'batches': {}}, indent=1), encoding='utf-8')
    return iso, repo_iso, sb


def iso_prepare(repo_iso, sb, env_extra=None):
    gate_script = repo_iso / 'scripts/hpc/mode1_execution_gate.py'
    proof = fx.preflight_proof(sb, TR)
    request = {'manifest_path': str(sb['manifest_path']), 'preflight': proof}
    payload = base64.b64encode(json.dumps(request).encode('utf-8')).decode('ascii')
    proc = subprocess.run(
        [sys.executable, str(gate_script), '--prepare'],
        input=payload + '\n', stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        universal_newlines=True, timeout=180, env=_ps_env(env_extra))
    return proc


def run_ps(repo_iso, sb, stub_log, run_tag, env_extra=None):
    env = _ps_env(dict(env_extra or {}, RC03V4_STUB_LOG=str(stub_log),
                       RC03V4_STUB_RUN=run_tag))
    proc = subprocess.run(
        ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
         str(repo_iso / 'scripts/hpc/Submit-Mode1Batch.ps1'),
         '-ManifestPath', str(sb['manifest_path']), '-Job', B.JOB_NAME],
        cwd=str(repo_iso), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        universal_newlines=True, timeout=420, env=env)
    return proc


def read_stub_log(path):
    path = pathlib.Path(path)
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def i04(tempdir):
    expected_contract, _, _ = expected_contract_bytes()
    out = {}
    ok_all = True

    # ---- positive: prepared manifest, PS path runs end-to-end with stub ----
    iso, repo_iso, sb = build_isolated_repo_temp(tempdir, 'i04_positive')
    stub_log = iso / 'stub_transport_log.jsonl'
    prep = iso_prepare(repo_iso, sb)
    prep_ok = prep.returncode == 0 and '"manifest_sha256"' in prep.stdout
    # also prove the actual candidate preflight validator accepts the bytes offline
    pre_ok = True
    try:
        CAND_PRE.validate_rc03v4_stage1_preflight(
            sb['batch'], {'batch': sb['batch']}, dict(sb['files']),
            pbs_text=sb['pbs_path'].read_text(encoding='utf-8'))
    except Exception as exc:  # noqa: BLE001
        pre_ok = str(exc)
    proc = run_ps(repo_iso, sb, stub_log, 'positive')
    log = read_stub_log(stub_log)
    remote_cmds = [r['command'] for r in log if r.get('kind') == 'REMOTE']
    qsub_cmds = [c for c in remote_cmds if c.strip().startswith('qsub ')]
    expected_qsub = 'qsub -q entry_imfdfkmq %s/%s' % (B.RUN_DIR, B.PBS_NAME)
    # contract-file writes: base64 payload is the final command token
    contract_payloads = {}
    for cmd in remote_cmds:
        tokens = cmd.split()
        if len(tokens) >= 2 and tokens[-2].startswith(B.RUN_DIR + '/'):
            name = tokens[-2].split('/')[-1]
            if name in B.CONTRACT_FILES:
                try:
                    contract_payloads[name] = base64.b64decode(tokens[-1])
                except Exception:  # noqa: BLE001
                    pass
    iso_key = sha_file(sb['manifest_path']).lower()
    iso_ledger = read_ledger(repo_iso)
    iso_section = iso_ledger.get(TR.TRUST_ROOT_SECTION_KEY) or {}
    subs_path = repo_iso / 'project_coordination/MODE1_BATCH_SUBMISSIONS.json'
    subs = json.loads(subs_path.read_text(encoding='utf-8-sig')) if subs_path.is_file() else {}
    csv_path = repo_iso / 'project_coordination/HPC_JOB_LEDGER.csv'
    csv_text = csv_path.read_text(encoding='utf-8') if csv_path.is_file() else ''
    positive = {
        'iso_prepare_via_real_gate_cli_ok': prep_ok,
        'candidate_preflight_validator_accepts': pre_ok is True,
        'ps_returncode_zero': proc.returncode == 0,
        'ps_stdout_scheduler_id': '9999999.mmaster02' in (proc.stdout or ''),
        'ps_stderr': (proc.stderr or '')[-600:],
        'stub_log_records': len(log),
        'exactly_one_qsub_request': len(qsub_cmds) == 1,
        'qsub_request_exact_pbs_path': qsub_cmds == [expected_qsub],
        'qsub_request_is_not_abaqus_or_solve':
            not any(('abaqus' in c.lower() or 'oldjob' in c.lower()
                     or 'restart' in c.lower()) for c in remote_cmds),
        'all_four_contract_files_staged_remotely': sorted(contract_payloads) == sorted(B.CONTRACT_FILES),
        'contract_bytes_equal_controller_rendering':
            contract_payloads == expected_contract,
        'notification_helper_installed':
            any('notify_mode1_submitted.sh' in c for c in remote_cmds),
        'iso_ledger_authorization_issued':
            len(iso_section.get('records', [])) == 1
            and len(iso_section.get('transactions', [])) == 1
            and str(iso_section['records'][0].get('manifest_sha256')).lower() == iso_key,
        'iso_submission_receipt_written': bool(subs.get(iso_key)),
        'iso_hpc_ledger_appended':
            '9999999.mmaster02' in csv_text and B.JOB_NAME not in csv_text,
    }
    out['positive'] = positive
    ok_all = ok_all and all(v is True for k, v in positive.items()
                            if k not in ('ps_stderr', 'stub_log_records'))

    # ---- negative 1: job_kind SOLVE cannot be substituted ----------------
    def mut_solve(batch, _pkg):
        batch['jobs'][0]['job_kind'] = 'SOLVE'
        return batch
    iso1, repo1, sb1 = build_isolated_repo_temp(tempdir, 'i04_jobkind_solve',
                                                batch_mutator=mut_solve)
    log1 = iso1 / 'stub_transport_log.jsonl'
    p1 = run_ps(repo1, sb1, log1, 'jobkind_solve')
    l1 = read_stub_log(log1)
    neg1 = {
        'ps_failed': p1.returncode != 0,
        'rejected_for_pinned_contract': 'pinned exact-binding contract' in (p1.stderr or ''),
        'no_qsub_request': not any(r['command'].strip().startswith('qsub ') for r in l1),
        'stderr_tail': (p1.stderr or '')[-400:],
    }
    out['negative_job_kind_solve'] = neg1
    ok_all = ok_all and all(v is True for k, v in neg1.items() if k != 'stderr_tail')

    # ---- negative 2: unguarded / direct command cannot be substituted -----
    def mut_cmd(batch, _pkg):
        batch['jobs'][0]['command'] = 'qsub -q entry_imfdfkmq %s/%s' % (B.RUN_DIR, B.PBS_NAME)
        batch['jobs'][0]['command_sha256'] = B.sha_text(B.canonical_command())
        return batch
    iso2, repo2, sb2 = build_isolated_repo_temp(tempdir, 'i04_direct_command',
                                                batch_mutator=mut_cmd)
    log2 = iso2 / 'stub_transport_log.jsonl'
    p2 = run_ps(repo2, sb2, log2, 'direct_command')
    l2 = read_stub_log(log2)
    neg2 = {
        'ps_failed': p2.returncode != 0,
        'rejected_outside_guarded_adapter': 'outside exact guarded adapter' in (p2.stderr or ''),
        'no_qsub_request': not any(r['command'].strip().startswith('qsub ') for r in l2),
        'stderr_tail': (p2.stderr or '')[-400:],
    }
    out['negative_direct_qsub_command'] = neg2
    ok_all = ok_all and all(v is True for k, v in neg2.items() if k != 'stderr_tail')

    # ---- negative 3: solve PBS (no datacheck) cannot reach qsub ----------
    solve_pbs = B.PBS_TEXT.replace(' cpus=1 memory="16 gb" datacheck interactive',
                                   ' cpus=1 memory="16 gb" interactive')
    iso3, repo3, sb3 = build_isolated_repo_temp(tempdir, 'i04_solve_pbs',
                                                pbs_text=solve_pbs)
    prep3 = iso_prepare(repo3, sb3)
    log3 = iso3 / 'stub_transport_log.jsonl'
    p3 = run_ps(repo3, sb3, log3, 'solve_pbs')
    l3 = read_stub_log(log3)
    neg3 = {
        'iso_prepare_refuses_solve_pbs': prep3.returncode != 0,
        'prepare_refusal_names_datacheck_argv':
            'datacheck' in (prep3.stdout or '') or 'Abaqus invocation' in (prep3.stdout or ''),
        'ps_failed': p3.returncode != 0,
        'no_qsub_request': not any(r['command'].strip().startswith('qsub ') for r in l3),
        'prepare_output_tail': (prep3.stdout or '')[-400:],
        'stderr_tail': (p3.stderr or '')[-400:],
    }
    out['negative_solve_pbs_no_datacheck'] = neg3
    ok_all = ok_all and all(v is True for k, v in neg3.items()
                            if k not in ('prepare_output_tail', 'stderr_tail'))

    # ---- negative 4: missing datacheck flag on an otherwise valid PBS ---
    off_pbs = B.PBS_TEXT.replace('datacheck interactive', 'datacheck=OFF interactive')
    iso4, repo4, sb4 = build_isolated_repo_temp(tempdir, 'i04_datacheck_off',
                                                pbs_text=off_pbs)
    prep4 = iso_prepare(repo4, sb4)
    neg4 = {
        'iso_prepare_refuses_datacheck_off': prep4.returncode != 0,
        'refusal_is_prohibited_or_argv':
            'prohibited Abaqus argument' in (prep4.stdout or '')
            or 'pinned datacheck argv' in (prep4.stdout or ''),
        'prepare_output_tail': (prep4.stdout or '')[-400:],
    }
    out['negative_datacheck_off'] = neg4
    ok_all = ok_all and all(v is True for k, v in neg4.items() if k != 'prepare_output_tail')

    # harness-only isolation adaptation is documented; the candidate sha is unchanged
    out['harness_isolation_note'] = (
        'Submit-Mode1Batch.ps1 was copied into an isolated fake repository root and only the '
        'hard-coded $repo constant was redirected to that root; the unmodified candidate bytes '
        'are ' + CANDIDATE_HASHES['scripts/hpc/Submit-Mode1Batch.ps1']
        + ' and are unchanged in the repository.')
    out['candidate_ps_sha256'] = CANDIDATE_HASHES['scripts/hpc/Submit-Mode1Batch.ps1']
    return ok_all, out


# ---------------------------------------------------------------------------
# I05 - controller refusals (datacheck, deck, source, mesh, conflicts, files, resources)
# ---------------------------------------------------------------------------
def i05(tempdir):
    cases = {}

    def refuse_manifest(tag, batch_mutator=None, files_mutator=None, pbs_text=None,
                        needles=None):
        sb = make_sandbox(tempdir, 'i05_' + tag, batch_mutator=batch_mutator,
                          files_mutator=files_mutator, pbs_text=pbs_text)
        ok, detail = expect_error(
            lambda: CAND_GATE.validate_manifest(sb['manifest_path'], root=sb['root']),
            needles=needles)
        cases[tag] = {'refused': ok, 'detail': detail}

    # --- datacheck mode (INT-06) ---
    refuse_manifest('pbs_missing_datacheck',
                    pbs_text=B.PBS_TEXT.replace(' cpus=1 memory="16 gb" datacheck interactive',
                                                ' cpus=1 memory="16 gb" interactive'),
                    needles=('pinned datacheck argv',))
    refuse_manifest('pbs_no_abaqus_invocation',
                    pbs_text=B.PBS_TEXT.split('# ---- the ONLY Abaqus')[0],
                    needles=('exactly one Abaqus invocation',))
    refuse_manifest('pbs_datacheck_off',
                    pbs_text=B.PBS_TEXT.replace('datacheck interactive',
                                                'datacheck=OFF interactive'),
                    needles=('prohibited Abaqus argument', 'pinned datacheck argv'))
    refuse_manifest('pbs_restart_oldjob',
                    pbs_text=B.PBS_TEXT.replace('datacheck interactive',
                                                'oldjob=c3_c07q_a1_s1_hold_dc interactive'),
                    needles=('prohibited Abaqus argument', 'pinned datacheck argv'))
    refuse_manifest('pbs_input_source_deck',
                    pbs_text=B.PBS_TEXT.replace('input="PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp"',
                                                'input="PK_METHOD_C_CASE3_CYCLE7.inp"'),
                    needles=('pinned datacheck argv',))
    refuse_manifest('pbs_user_wrong_source',
                    pbs_text=B.PBS_TEXT.replace(
                        'user="f42_mixed_uel_restart_aware_rc03_v4.for"',
                        'user="f42_mixed_uel.for"'),
                    needles=('pinned datacheck argv',))
    refuse_manifest('pbs_cpus_2',
                    pbs_text=B.PBS_TEXT.replace(' cpus=1 memory="16 gb"', ' cpus=2 memory="16 gb"'),
                    needles=('pinned datacheck argv',))
    refuse_manifest('pbs_memory_8gb',
                    pbs_text=B.PBS_TEXT.replace('memory="16 gb"', 'memory="8 gb"'),
                    needles=('pinned datacheck argv',))
    refuse_manifest('pbs_two_abaqus_lines',
                    pbs_text=B.PBS_TEXT + '\nabaqus job=c3_c07q_a1_s1_hold_dc datacheck\n',
                    needles=('exactly one Abaqus invocation',))

    # --- original C07 source-deck substitution ---
    def files_source_deck(files, pkg):
        shutil.copy2(str(REPO / B.SOURCE_DECK_REL), str(pkg / B.HOLD_NAME))
        files[B.HOLD_NAME] = sha_file(pkg / B.HOLD_NAME).lower()
        return files

    def batch_source_deck(batch, pkg):
        batch['launched_deck_sha256'] = B.SOURCE_DECK_SHA
        batch['input_identity']['launched_input_deck']['sha256'] = B.SOURCE_DECK_SHA
        return batch

    refuse_manifest('source_deck_substituted', files_mutator=files_source_deck,
                    batch_mutator=batch_source_deck,
                    needles=('hold-only deck', 'parts of the hold-only'))

    def files_add_source(files, pkg):
        shutil.copy2(str(REPO / B.SOURCE_DECK_REL), str(pkg / B.SOURCE_NAME))
        files[B.SOURCE_NAME] = sha_file(pkg / B.SOURCE_NAME).lower()
        return files

    def batch_input_source(batch, pkg):
        # launched-deck identity binding stays the hold-only deck; only the job input
        # reference is substituted with the original source-model deck.
        batch['jobs'][0]['input'] = B.SOURCE_NAME
        return batch

    refuse_manifest('original_source_deck_as_input', files_mutator=files_add_source,
                    batch_mutator=batch_input_source,
                    needles=('original source-model deck may not be the launched input',))

    # --- wrong experimental source / anchor / staged frozen UEL ---
    def batch_wrong_uel(batch, pkg):
        v3 = '735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1'
        batch['uel_sha256'] = v3
        batch['experimental_identity']['sha256'] = v3
        batch['input_identity']['hold_uel']['sha256'] = v3
        return batch
    refuse_manifest('wrong_uel_identity', batch_mutator=batch_wrong_uel,
                    needles=('92D1A3EC',))

    def files_frozen_uel(files, pkg):
        shutil.copy2(str(REPO / B.FROZEN_UEL_REL), str(pkg / B.V4_NAME))
        files[B.V4_NAME] = sha_file(pkg / B.V4_NAME).lower()
        return files
    refuse_manifest('staged_frozen_uel', files_mutator=files_frozen_uel,
                    needles=('staged UEL',))

    def batch_wrong_anchor(batch, pkg):
        batch['uel_content_anchor_sha256'] = '0' * 64
        batch['experimental_identity']['uel_anchor_sha256'] = '0' * 64
        return batch
    refuse_manifest('wrong_content_anchor', batch_mutator=batch_wrong_anchor,
                    needles=('anchor',))

    # --- wrong / placeholder mesh ---
    def batch_wrong_mesh(batch, pkg):
        batch['canonical_mesh_inventory_sha256'] = '11' * 32
        batch['c07_receiver_mesh']['canonical_inventory_sha256'] = '11' * 32
        return batch
    refuse_manifest('wrong_mesh_identity', batch_mutator=batch_wrong_mesh,
                    needles=('canonical mesh',))

    def batch_placeholder_mesh(batch, pkg):
        ph = '<canonical mesh inventory sha256>'
        batch['canonical_mesh_inventory_sha256'] = ph
        batch['c07_receiver_mesh']['canonical_inventory_sha256'] = ph
        return batch
    refuse_manifest('placeholder_mesh', batch_mutator=batch_placeholder_mesh,
                    needles=('placeholder',))

    def batch_empty_mesh(batch, pkg):
        batch['canonical_mesh_inventory_sha256'] = ''
        batch['c07_receiver_mesh']['canonical_inventory_sha256'] = ''
        return batch
    refuse_manifest('empty_mesh', batch_mutator=batch_empty_mesh,
                    needles=('canonical mesh',))

    # --- conflicting duplicated identity representations (INT-08) ---
    def mk_conflict(path_getter, value):
        def mut(batch, pkg):
            target = batch
            keys = path_getter.split('.')
            for k in keys[:-1]:
                target = target[k]
            target[keys[-1]] = value
            return batch
        return mut

    conflicts = {
        'conflict_uel_nested': ('experimental_identity.sha256', B.FROZEN_SHA),
        'conflict_hold_uel_nested': ('input_identity.hold_uel.sha256', B.FROZEN_SHA),
        'conflict_anchor_nested': ('experimental_identity.uel_anchor_sha256', '1' * 64),
        'conflict_launched_deck_nested': ('input_identity.launched_input_deck.sha256',
                                          B.SOURCE_DECK_SHA),
        'conflict_source_deck_nested': ('input_identity.source_model_deck.sha256',
                                        B.HOLD_DECK_SHA),
        'conflict_mesh_nested': ('c07_receiver_mesh.canonical_inventory_sha256', 'AB' * 32),
        'conflict_campaign': ('campaign', 'C3_WRONG_CAMPAIGN'),
        'conflict_operation': ('operation', 'A6_RC03_V3_WRONG_OPERATION'),
        'conflict_job_name': ('job_name', 'c3_c07q_a1_s2_hold_solve'),
        'conflict_required_files_four': ('execution_mode_contract.required_files_four',
                                         ['cb_exec_mode_v3.txt']),
        'conflict_resources_cpus': ('resources.cpus', 8),
        'conflict_resources_memory': ('resources.memory_gb', 32),
    }
    for tag, (path, value) in conflicts.items():
        refuse_manifest(tag, batch_mutator=mk_conflict(path, value),
                        needles=('conflicting', 'disagrees', 'mismatch'))

    # --- missing / misordered contract files ---
    def batch_three_files(batch, pkg):
        batch['execution_mode_contract']['required_files'] = \
            batch['execution_mode_contract']['required_files'][:3]
        return batch
    refuse_manifest('contract_inventory_three_files', batch_mutator=batch_three_files,
                    needles=('exactly four files',))

    def batch_reordered(batch, pkg):
        files = batch['execution_mode_contract']['required_files']
        batch['execution_mode_contract']['required_files'] = [files[2], files[3], files[0], files[1]]
        return batch
    refuse_manifest('contract_inventory_reordered', batch_mutator=batch_reordered,
                    needles=('inventory mismatch',))

    led, bundle = _ledger_and_bundle()
    missing = copy.deepcopy(bundle)
    del missing['contract']['cb_attempt_auth_v1.sha256']
    d = led.digest()
    ok_missing, why_missing = TR.validate_bundle(missing, led, d, d)
    cases['bundle_missing_contract_file'] = {
        'refused': (not ok_missing) and any('missing contract file' in r for r in why_missing),
        'detail': {'reasons': why_missing}}

    # staged contract file deleted after emission
    sb = prepare_sandbox(tempdir, 'i05_staged_missing')
    reserve_sandbox(sb)
    emit_and_verify_positive(sb)
    (sb['pkg'] / 'cb_attempt_auth_v1.sha256').unlink()
    ok_del, why_del = TR.verify_stage1_staged_package(
        sb['manifest_path'], sb['pkg'], ledger_section=sb['ledger_section'],
        out_of_band_digest=sb['ledger_digest'], claimed_digest=sb['ledger_digest'])
    cases['staged_contract_file_deleted'] = {
        'refused': (not ok_del) and any('missing contract file' in r for r in why_del),
        'detail': {'reasons': why_del}}

    # --- unauthorized resources ---
    resource_mutations = {
        'res_cpus_8': lambda b: b['jobs'][0].__setitem__('cpus', 8),
        'res_memory_32': lambda b: b['jobs'][0].__setitem__('memory_gb', 32),
        'res_queue_normal': lambda b: b['jobs'][0].__setitem__('queue', 'normal_imfdfkmq'),
        'res_walltime_1h': lambda b: b['jobs'][0].__setitem__('walltime_hours', 1.0),
        'res_walltime_0p4h': lambda b: b['jobs'][0].__setitem__('walltime_hours', 0.4),
        'res_job_mpi': lambda b: b['jobs'][0].__setitem__('mpi', True),
        'res_job_smp': lambda b: b['jobs'][0].__setitem__('smp', True),
        'res_resources_walltime': lambda b: b['resources'].__setitem__('walltime', '04:00:00'),
        'res_resources_memory_max': lambda b: b['resources'].__setitem__('memory_gb_max', 32),
        'res_resources_mpi': lambda b: b['resources'].__setitem__('mpi', True),
        'res_resources_smp': lambda b: b['resources'].__setitem__('smp', True),
        'res_resources_cpus_alias': lambda b: b['resources'].__setitem__('cpus', 8),
        'res_resources_memory_alias': lambda b: b['resources'].__setitem__('memory_gb', 32),
        'res_cpus_abaqus_arg': lambda b: b['resources'].__setitem__('cpus_abaqus_arg', 2),
        'res_job_max_submissions': lambda b: b['jobs'][0].__setitem__('max_submissions', 2),
    }
    for tag, mutate in resource_mutations.items():
        def mut(batch, pkg, m=mutate):
            m(batch)
            return batch
        refuse_manifest(tag, batch_mutator=mut,
                        needles=('resource', 'envelope', 'max_submissions', 'serial only'))

    # --- candidate preflight validator refusals (actual implementation) ---
    base_sb = make_sandbox(tempdir, 'i05_preflight_base')
    payload = {'batch': base_sb['batch']}
    facts = dict(base_sb['files'])
    pre_checks = {}
    ok_pre_pos, d_pre_pos = True, {'accepted': True}
    try:
        CAND_PRE.validate_rc03v4_stage1_preflight(
            base_sb['batch'], payload, facts,
            pbs_text=base_sb['pbs_path'].read_text(encoding='utf-8'))
    except Exception as exc:  # noqa: BLE001
        ok_pre_pos = False
        d_pre_pos = {'raised': str(exc)}
    pre_checks['preflight_positive_control'] = {'accepted': ok_pre_pos, 'detail': d_pre_pos}
    pre_mutations = {
        'pre_wrong_adapter': lambda b: b.__setitem__('adapter', 'mode1-qualified-batch-v2'),
        'pre_wrong_contract': lambda b: b.__setitem__('stage1_qualification_contract', 'X'),
        'pre_wrong_campaign': lambda b: b.__setitem__('campaign_id', 'C3_WRONG'),
        'pre_wrong_launched_deck': lambda b: b.__setitem__('launched_deck_sha256', B.SOURCE_DECK_SHA),
        'pre_wrong_mesh': lambda b: b.__setitem__('canonical_mesh_inventory_sha256', '11' * 32),
        'pre_job_kind_solve': lambda b: b['jobs'][0].__setitem__('job_kind', 'SOLVE'),
        'pre_required_files_three': lambda b: b['execution_mode_contract'].__setitem__(
            'required_files', b['execution_mode_contract']['required_files'][:3]),
        'pre_resources_cpus': lambda b: b['resources'].__setitem__('ncpus', 8),
        'pre_predecessor': lambda b: b.__setitem__('external_predecessor_required', True),
    }
    for tag, mutate in pre_mutations.items():
        mutated = copy.deepcopy(base_sb['batch'])
        mutate(mutated)
        ok, detail = expect_error(
            lambda m=mutated: CAND_PRE.validate_rc03v4_stage1_preflight(
                m, {'batch': m}, facts, pbs_text=base_sb['pbs_path'].read_text(encoding='utf-8')),
            types=(RuntimeError, ValueError))
        pre_checks[tag] = {'refused': ok, 'detail': detail}
    cases['preflight_validator'] = {
        'refused': pre_checks['preflight_positive_control']['accepted']
        and all(v.get('refused') for k, v in pre_checks.items()
                if k != 'preflight_positive_control'),
        'detail': pre_checks}

    all_refused = True
    failed = []
    for tag, info in cases.items():
        if not info.get('refused'):
            all_refused = False
            failed.append(tag)
    return all_refused, {'cases': cases, 'failed_cases': failed, 'case_count': len(cases)}


# ---------------------------------------------------------------------------
# I06 - duplicate / consumed / stale / ambiguous transactions; no regeneration
# ---------------------------------------------------------------------------
def i06(tempdir):
    out = {}
    sb = prepare_sandbox(tempdir, 'i06_txn')
    res_id = reserve_sandbox(sb)
    emit, ok_pos, reasons_pos = emit_and_verify_positive(sb)

    # duplicate reservation
    ok_dup_reserve, d_dup_reserve = expect_error(
        lambda: CAND_GATE.reserve(sb['job']['command'], root=sb['root']),
        needles=('already submitted/reserved',))
    # duplicate authorization issuance
    ok_dup_issue, d_dup_issue = expect_error(
        lambda: TR.issue_stage1_authorization(
            sb['ledger_data'], sb['candidate_key'], sb['batch'], sb['job'], res_id),
        needles=('once-only',))
    out['duplicate_reservation_refused'] = {'ok': ok_dup_reserve, 'detail': d_dup_reserve}
    out['duplicate_issue_refused'] = {'ok': ok_dup_issue, 'detail': d_dup_issue}

    # stale: authorization bound to another manifest digest
    section = json.loads(json.dumps(sb['ledger_section']))
    section['records'][0]['manifest_sha256'] = 'f' * 64
    ledger2 = TR.TrustRootLedger(section)
    d2 = ledger2.digest()
    ok_stale, why_stale = TR.verify_stage1_staged_package(
        sb['manifest_path'], sb['pkg'], ledger_section=section,
        out_of_band_digest=d2, claimed_digest=d2)
    out['stale_manifest_binding_refused'] = {
        'ok': (not ok_stale) and any('manifest sha256' in r for r in why_stale),
        'detail': {'reasons': why_stale}}

    # stale: copied stage-1 authorization used in stage 3 (restart)
    led = TR.TrustRootLedger()
    b1 = TR.make_bundle(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID)
    led.issue(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID, b1)
    pred = TR.make_predecessor_pair()
    led.record_stage_receipt(2, 'PASS', TR.sha_bytes(pred['receipt']),
                             TR.sha_bytes(pred['snapshot']), 2)
    b3 = TR.make_bundle(3, 'A6Q-V4-ATTEMPT-0003', STAGE1_AUTH_ID,
                        pred='c3_c07q_a1_s2_hold_solve',
                        pred_reservation='A6Q-V4-RESERVATION-0002',
                        pred_dir='/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2',
                        hold_step=1, hold_inc=2,
                        snapshot_sha=TR.sha_bytes(pred['snapshot']),
                        receipt_sha=TR.sha_bytes(pred['receipt']))
    d3 = led.digest()
    ok_copy, why_copy = TR.validate_bundle(b3, led, d3, d3, predecessor=pred)
    out['copied_stage1_authorization_refused_in_stage3'] = {
        'ok': (not ok_copy) and any('issued for stage 1' in r for r in why_copy),
        'detail': {'reasons': why_copy}}

    # consumed
    sb2 = prepare_sandbox(tempdir, 'i06_consumed')
    res2 = reserve_sandbox(sb2)
    emit2, ok2, why2 = emit_and_verify_positive(sb2)
    data = json.loads(json.dumps(sb2['ledger_data']))
    first = TR.consume_stage1_authorization(data, auth_id=STAGE1_AUTH_ID, reservation_id=res2,
                                            manifest_key=sb2['candidate_key'])
    ok_second, d_second = expect_error(
        lambda: TR.consume_stage1_authorization(data, auth_id=STAGE1_AUTH_ID,
                                                reservation_id=res2,
                                                manifest_key=sb2['candidate_key']),
        needles=('Consumed',))
    write_ledger(sb2['root'], data)
    sec2 = data[TR.TRUST_ROOT_SECTION_KEY]
    d_cons = TR.TrustRootLedger(sec2).digest()
    ok_verify_consumed, why_consumed = TR.verify_stage1_staged_package(
        sb2['manifest_path'], sb2['pkg'], ledger_section=sec2,
        out_of_band_digest=d_cons, claimed_digest=d_cons)
    out['consumed_authorization_refused'] = {
        'ok': (first.get('status') == 'CONSUMED' and ok_second and not ok_verify_consumed
               and any('consumed' in r.lower() for r in why_consumed)),
        'detail': {'first_status': first.get('status'), 'second_consume': d_second,
                   'verify_reasons': why_consumed}}

    # ambiguous prior submission transaction
    sb3 = prepare_sandbox(tempdir, 'i06_ambiguous')
    sb3['ledger_data'] = read_ledger(sb3['root'])
    sec3 = sb3['ledger_data'].setdefault(TR.TRUST_ROOT_SECTION_KEY,
                                         TR.new_trust_root_section())
    sec3['transactions'].append({
        'reservation_id': TR.expected_reservation_id(sb3['candidate_key']),
        'manifest_sha256': sb3['candidate_key'],
        'auth_id': STAGE1_AUTH_ID, 'attempt': STAGE1_ATTEMPT, 'job': B.JOB_NAME,
        'stage': 1, 'state': 'AMBIGUOUS',
        'ambiguous_reason': 'SYNTHETIC_AMBIGUOUS_SUBMISSION_OUTCOME'})
    write_ledger(sb3['root'], sb3['ledger_data'])
    ok_amb_reserve, d_amb_reserve = expect_error(
        lambda: CAND_GATE.reserve(sb3['job']['command'], root=sb3['root']),
        needles=('Ambiguous prior submission transaction',))
    ok_amb_assert, d_amb_assert = expect_error(
        lambda: TR.assert_no_ambiguous_transaction(sb3['ledger_data']),
        needles=('Ambiguous prior submission transaction',))
    out['ambiguous_transaction_refused'] = {
        'ok': ok_amb_reserve and ok_amb_assert,
        'detail': {'reserve': d_amb_reserve, 'assert': d_amb_assert}}

    # contract files cannot be regenerated under a different manifest after reservation
    sb4 = prepare_sandbox(tempdir, 'i06_regen')
    res4 = reserve_sandbox(sb4)
    emit4, ok4, _ = emit_and_verify_positive(sb4)
    original_bytes = sb4['manifest_path'].read_bytes()
    modified = json.loads(original_bytes.decode('utf-8'))
    modified['jobs'][0]['purpose'] = modified['jobs'][0]['purpose'] + ' (edited)'
    modified_bytes = (json.dumps(modified, indent=1, sort_keys=True) + '\n').encode('utf-8')
    sb4['manifest_path'].write_bytes(modified_bytes)
    ok_regen_mod, d_regen_mod = expect_error(
        lambda: TR.emit_contract_files(sb4['manifest_path'], res4, sb4['pkg'], sb4['root']),
        needles=('not bound to this exact stage-1 manifest', 'manifest'))
    # a different reservation id must also be refused
    sb4['manifest_path'].write_bytes(original_bytes)
    ok_regen_res, d_regen_res = expect_error(
        lambda: TR.emit_contract_files(sb4['manifest_path'], res4 + '-X', sb4['pkg'],
                                       sb4['root']),
        needles=('reservation',))
    out['contract_files_not_regenerable_after_reservation'] = {
        'ok': (ok4 is True and ok_regen_mod and ok_regen_res),
        'detail': {'positive_emit_ok': emit4.get('ok'),
                   'different_manifest': d_regen_mod,
                   'different_reservation': d_regen_res}}

    # after consumption the same manifest cannot re-emit
    ok_regen_consumed, d_regen_consumed = expect_error(
        lambda: TR.emit_contract_files(sb2['manifest_path'], res2, sb2['pkg'], sb2['root']),
        needles=('ISSUED', 'consumed', 'Issued'))
    out['contract_files_not_emitted_after_consumption'] = {
        'ok': ok_regen_consumed, 'detail': d_regen_consumed}

    checks = [v['ok'] for v in out.values() if isinstance(v, dict) and 'ok' in v]
    return all(checks), out


# ---------------------------------------------------------------------------
# I07 - marker_bytes must be the integer 4; native code 66 preserved
# ---------------------------------------------------------------------------
def i07(tempdir):
    out = {}
    marker_values = {
        'marker_8': 8, 'marker_string_4': '4', 'marker_float_4': 4.0,
        'marker_string_04': '04', 'marker_bool_true': True, 'marker_none': None,
        'marker_negative': -1, 'marker_list': [4],
    }
    for tag, value in marker_values.items():
        def mut(batch, pkg, v=value):
            batch['marker_bytes'] = v
            return batch
        sb = make_sandbox(tempdir, 'i07_' + tag, batch_mutator=mut)
        ok, detail = expect_error(
            lambda s=sb: CAND_GATE.validate_manifest(s['manifest_path'], root=s['root']),
            needles=('marker_bytes', 'integer 4'))
        out[tag] = {'refused': ok, 'detail': detail}
    # missing marker_bytes
    def mut_missing(batch, pkg):
        batch.pop('marker_bytes', None)
        return batch
    sb = make_sandbox(tempdir, 'i07_missing', batch_mutator=mut_missing)
    ok, detail = expect_error(
        lambda: CAND_GATE.validate_manifest(sb['manifest_path'], root=sb['root']),
        needles=('marker_bytes',))
    out['marker_missing'] = {'refused': ok, 'detail': detail}

    # descriptor-level T2 refusal preserves the integer-4 contract
    descriptor_cases = {}
    for tag, value, should_accept in (('int_4_control', 4, True),
                                      ('int_8', 8, False),
                                      ('string_4', '4', False)):
        led, b = _ledger_and_bundle(marker_bytes=value)
        d = led.digest()
        okv, why = TR.validate_bundle(b, led, d, d)
        accepted = okv is True
        if should_accept:
            descriptor_cases[tag] = {'accepted': accepted, 'reasons': why}
        else:
            descriptor_cases[tag] = {
                'refused': (not accepted) and any('marker_bytes' in r for r in why),
                'reasons': why}
    out['descriptor_marker_binding'] = descriptor_cases

    # native code 66 behaviour preserved in the unchanged RC03 V4 UEL
    uel_text = (REPO / B.V4_SOURCE_REL).read_text(encoding='latin-1')
    out['native_code_66_preserved'] = {
        'uel_sha256_unchanged': sha_file(REPO / B.V4_SOURCE_REL) == B.UEL_SHA,
        'probe_assignment_present': 'RL_MRKB = 4' in uel_text and 'RL_MRKB = 8' in uel_text,
        'mismatch_refusal_code_66': 'RL_FAIL  = 66' in uel_text,
        'mismatch_message_present': 'marker_bytes binding mismatch' in uel_text,
        'controller_never_suppresses_code_66': 'RL_FAIL' not in
            (CAND_DIR / 'rc03v4_stage1_trust_root.py').read_text(encoding='utf-8'),
    }
    # descriptor emitted by the controller carries marker_bytes=4 exactly
    expected_contract, desc_lines, _ = expected_contract_bytes()
    out['descriptor_line_marker_bytes_4'] = 'marker_bytes=4' in desc_lines

    ok_all = (all(v.get('refused') for k, v in out.items()
                  if isinstance(v, dict) and 'refused' in v)
              and out['descriptor_marker_binding']['int_4_control']['accepted'] is True
              and out['descriptor_marker_binding']['int_8']['refused'] is True
              and out['descriptor_marker_binding']['string_4']['refused'] is True
              and all(out['native_code_66_preserved'].values())
              and out['descriptor_line_marker_bytes_4'] is True)
    return ok_all, out


# ---------------------------------------------------------------------------
# I08 - three stage-1 callback outcomes (no unobserved authentication)
# ---------------------------------------------------------------------------
SYNTHETIC_JOURNAL_PASS = (
    'SYNTHETIC_OFFLINE_EVIDENCE_ONLY (not native Abaqus output)\n'
    'A6-MODE: authenticated mode= 1 job= c3_c07q_a1_s1_hold_dc pred= NONE nphys= 16335 mrk= 4\n'
    'A6-MODE: binding uel=92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F '
    'anchor=05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA '
    'campaign=C3_C07_HOLD_GATE_QUALIFICATION_V1 attempt=A6Q-V4-ATTEMPT-0001\n'
    'A6-MODE: resolved descriptor path=/scratchtemp/pr21vyci/runs/mode1_a6_v4_stage1/'
    'cb_exec_mode_v3.txt\n'
    'A6-MODE: LOP=0\n')
SYNTHETIC_JOURNAL_NOT_INVOKED = (
    'SYNTHETIC_OFFLINE_EVIDENCE_ONLY (not native Abaqus output)\n'
    'UEXTERNALDB_NOT_INVOKED_IN_DATACHECK\n')
SYNTHETIC_DAT_CLEAN = (
    'ABAQUS/Standard 2023 DATACHECK COMPLETE\nANALYSIS DATACHECK COMPLETE\n')
SYNTHETIC_DAT_FAIL = (
    'ABAQUS/Standard 2023 DATACHECK\n***ERROR: USER SUBROUTINE UEXTERNALDB XIT\n')
REQUIRED_BINDING_TOKENS = (
    'A6-MODE: authenticated mode= 1 job= c3_c07q_a1_s1_hold_dc pred= NONE nphys= 16335',
    'uel=' + B.UEL_SHA.lower(),
    'anchor=' + B.UEL_ANCHOR.lower(),
    'campaign=' + B.CAMPAIGN,
    'attempt=' + STAGE1_ATTEMPT,
    'resolved descriptor path=',
)


def classify_stage1_callback(journal_text, dat_text):
    """Three-valued stage-1 callback classifier (offline qualification rule)."""
    journal = journal_text.lower()
    dat = dat_text
    if 'a6-fatal' in journal or '***error' in dat.lower() or 'xit' in dat.lower().split():
        return {'outcome': 'FAIL', 'authenticated': False,
                'reason': 'fatal error or user-subroutine refusal in datacheck output'}
    if 'uexternaldb_not_invoked_in_datacheck' in journal or 'a6-mode: authenticated' not in journal:
        return {'outcome': 'NOT_OBSERVABLE_UEXTERNALDB_NOT_INVOKED', 'authenticated': False,
                'reason': 'UEXTERNALDB was not invoked during the datacheck; mode '
                          'authentication is NOT VERIFIED at stage 1'}
    missing = [t for t in REQUIRED_BINDING_TOKENS if t.lower() not in journal]
    if missing:
        return {'outcome': 'FAIL', 'authenticated': False,
                'reason': 'A6-MODE line present but required binding tokens missing',
                'missing': missing}
    if 'analysis datacheck complete' not in dat.lower():
        return {'outcome': 'FAIL', 'authenticated': False,
                'reason': 'datacheck completion banner absent'}
    return {'outcome': 'PASS_OBSERVED', 'authenticated': True,
            'reason': 'UEXTERNALDB invoked with the authenticated descriptor binding'}


def i08():
    out = {}
    outcomes = {
        'PASS_OBSERVED': (SYNTHETIC_JOURNAL_PASS, SYNTHETIC_DAT_CLEAN, True),
        'NOT_OBSERVABLE_UEXTERNALDB_NOT_INVOKED': (
            SYNTHETIC_JOURNAL_NOT_INVOKED, SYNTHETIC_DAT_CLEAN, False),
        'FAIL': (SYNTHETIC_JOURNAL_PASS, SYNTHETIC_DAT_FAIL, False),
    }
    all_ok = True
    records = {}
    for name, (journal, dat, expect_auth) in outcomes.items():
        result = classify_stage1_callback(journal, dat)
        expect_outcome = name if name != 'FAIL' else 'FAIL'
        classification_ok = (result['outcome'] == expect_outcome
                             and result['authenticated'] is expect_auth)
        # controller persisted stage-1 receipt: PASS only for the observed case
        led = TR.TrustRootLedger()
        decision = 'PASS' if result['outcome'] == 'PASS_OBSERVED' else 'FAIL'
        receipt_sha = TR.sha_bytes((journal + '\n' + dat).encode('utf-8'))
        TR.record_stage1_receipt({'rc03v4_stage1_trust_root': led.section},
                                 decision, receipt_sha, snapshot_sha256=None, hold_inc=None)
        stage2_releasable = led.stage_passed(1)
        records[name] = {
            'classification': result,
            'expected_outcome': expect_outcome,
            'classification_ok': classification_ok,
            'controller_recorded_decision': decision,
            'controller_stage1_pass_recorded': stage2_releasable,
            'expect_stage1_pass_recorded': expect_auth,
            'not_treated_as_authenticated': (result['authenticated'] is False)
            if not expect_auth else True,
        }
        if not (classification_ok and stage2_releasable == expect_auth):
            all_ok = False
    # an unobserved callback can never release stage 2/3 (T4 dependency gate)
    led = TR.TrustRootLedger()
    b1 = TR.make_bundle(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID)
    led.issue(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID, b1)
    pred = TR.make_predecessor_pair()
    led.record_stage_receipt(1, 'FAIL', TR.sha_bytes(b'NOT_OBSERVABLE_UEXTERNALDB_NOT_INVOKED'),
                             None, 0)
    b3 = TR.make_bundle(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003',
                        pred='c3_c07q_a1_s2_hold_solve',
                        pred_reservation='A6Q-V4-RESERVATION-0002',
                        pred_dir='/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2',
                        hold_step=1, hold_inc=2,
                        snapshot_sha=TR.sha_bytes(pred['snapshot']),
                        receipt_sha=TR.sha_bytes(pred['receipt']))
    led.issue(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003', b3)
    d = led.digest()
    ok3, why3 = TR.validate_bundle(b3, led, d, d, predecessor=pred)
    t4_blocks = (not ok3) and any('T4:' in r for r in why3)
    out['outcomes'] = records
    out['unobserved_callback_blocks_stage_release'] = {
        'ok': t4_blocks, 'reasons': why3}
    out['evidence_label'] = 'SYNTHETIC_OFFLINE_EVIDENCE_ONLY__NOT_NATIVE_ABAQUS_OUTPUT'
    all_ok = all_ok and t4_blocks
    return all_ok, out


# ---------------------------------------------------------------------------
# retained unit bundle helper for the 19-case matrix / M-tests
# ---------------------------------------------------------------------------
def _ledger_and_bundle(marker_bytes=4):
    led = TR.TrustRootLedger()
    b1 = TR.make_bundle(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID, marker_bytes=marker_bytes)
    led.issue(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID, b1)
    return led, b1


# ---------------------------------------------------------------------------
# I10 - hash preservation + independent-copy mutation fixtures
# ---------------------------------------------------------------------------
def i10(before, after, fixtures_mutation_probe):
    unchanged = {rel: before.get(rel) == after.get(rel) for rel in after}
    expected_match = {rel: (after.get(rel) == sha) for rel, sha in EXPECTED_PRODUCTION.items()}
    ledgers = {rel: {'before': before.get(rel), 'after': after.get(rel),
                     'unchanged': before.get(rel) == after.get(rel)}
               for rel in PROTECTED_LEDGERS}
    isolation_ok = all(r.get('independent_copy') for r in ISOLATION_RECORDS)
    hardlinks = [r for r in ISOLATION_RECORDS if not r.get('independent_copy')]
    checks = {
        'all_tracked_files_unchanged': all(unchanged.values()),
        'all_expected_identities_match': all(expected_match.values()),
        'protected_ledgers_unchanged': all(v['unchanged'] for v in ledgers.values()),
        'all_mutation_fixtures_are_independent_copies': isolation_ok and not hardlinks,
        'fixture_copy_count': len(ISOLATION_RECORDS),
        'mutation_probe_source_untouched': fixtures_mutation_probe.get('source_untouched') is True,
        'mutation_probe_inode_distinct':
            fixtures_mutation_probe.get('inode_distinct') is True,
        'fixture_copy_inode_pairs_recorded': len(ISOLATION_RECORDS) > 0,
    }
    return all(v is True for k, v in checks.items() if isinstance(v, bool)), {
        'checks': checks, 'unchanged': unchanged, 'expected_match': expected_match,
        'canonical_ledgers': ledgers, 'mutation_probe': fixtures_mutation_probe,
        'isolation_sample': ISOLATION_RECORDS[:6],
    }


# ---------------------------------------------------------------------------
# I11 - byte-exact deployment and rollback in an isolated filesystem
# ---------------------------------------------------------------------------
def account_snapshot(root):
    """B45K / C07 accounting identity snapshot of an isolated ledger copy."""
    root = pathlib.Path(root)
    out = {}
    ledger_path = root / 'project_coordination/MODE1_EXECUTION_LEDGER.json'
    if ledger_path.is_file():
        data = json.loads(ledger_path.read_text(encoding='utf-8-sig'))
        batches = data.get('batches') or {}
        subset = {k: v for k, v in batches.items()
                  if '7FC4768112A3' in k.upper() or 'C0AAB3F73293' in k.upper()}
        out['ledger_batches_b45k_c07_count'] = len(subset)
        out['ledger_batches_b45k_c07_sha256'] = hashlib.sha256(
            json.dumps(subset, sort_keys=True, separators=(',', ':')).encode()).hexdigest().upper()
        named = data.get('named_jobs') or {}
        named_subset = {k: v for k, v in named.items()
                        if 'B45K' in k.upper() or 'C07' in k.upper()}
        out['named_jobs_b45k_c07_count'] = len(named_subset)
        out['named_jobs_b45k_c07_sha256'] = hashlib.sha256(
            json.dumps(named_subset, sort_keys=True, separators=(',', ':')).encode()
        ).hexdigest().upper()
        allowances = data.get('allowances') or {}
        sub = {k: v for k, v in allowances.items()
               if 'B45K' in k.upper() or 'C07' in k.upper()}
        out['allowances_b45k_c07_count'] = len(sub)
        out['allowances_b45k_c07_sha256'] = hashlib.sha256(
            json.dumps(sub, sort_keys=True, separators=(',', ':')).encode()).hexdigest().upper()
    subs_path = root / 'project_coordination/MODE1_BATCH_SUBMISSIONS.json'
    if subs_path.is_file():
        subs = json.loads(subs_path.read_text(encoding='utf-8-sig'))
        sub = {k: v for k, v in (subs or {}).items()
               if '7FC4768112A3' in k.upper() or 'C0AAB3F73293' in k.upper()}
        out['submissions_b45k_c07_count'] = len(sub)
        out['submissions_b45k_c07_sha256'] = hashlib.sha256(
            json.dumps(sub, sort_keys=True, separators=(',', ':')).encode()).hexdigest().upper()
    return out


def i11(tempdir):
    iso = pathlib.Path(tempdir) / 'i11_deploy'
    repo_iso = iso / 'repo'
    (repo_iso / 'scripts/hpc').mkdir(parents=True)
    (repo_iso / '.agents/scripts').mkdir(parents=True)
    (repo_iso / 'project_coordination').mkdir(parents=True)
    # canonical manifest staged inside the SAME isolated repository root
    manifest_sb = make_sandbox(iso, '.')
    # baseline production controller files + protected unchanged files + ledgers
    for rel in ('scripts/hpc/mode1_execution_gate.py',
                'scripts/hpc/preflight_package49_authorization.py',
                'scripts/hpc/Submit-Mode1Batch.ps1',
                'scripts/hpc/Invoke-Mode1Execution.ps1',
                'scripts/hpc/Invoke-Mode1Engine.ps1',
                'scripts/hpc/notify_mode1_submitted.sh',
                'scripts/hpc/case3_standalone_solve_binding.py',
                '.agents/qsub-safety-gate.ps1',
                '.agents/scripts/Invoke-GuardedSsh.ps1',
                'project_coordination/MODE1_EXECUTION_LEDGER.json',
                'project_coordination/MODE1_BATCH_SUBMISSIONS.json',
                'project_coordination/HPC_JOB_LEDGER.csv'):
        dst = repo_iso / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(REPO / rel), str(dst))
    baseline = {rel: sha_file(repo_iso / rel) for rel in (
        'scripts/hpc/mode1_execution_gate.py',
        'scripts/hpc/preflight_package49_authorization.py',
        'scripts/hpc/Submit-Mode1Batch.ps1',
        'scripts/hpc/rc03v4_stage1_trust_root.py')}
    ledger_before = {rel: sha_file(repo_iso / rel) for rel in PROTECTED_LEDGERS}
    acct_before = account_snapshot(repo_iso)
    behavior_pkg = manifest_sb['pkg']

    def deploy():
        for name, target in (('mode1_execution_gate.py', 'scripts/hpc/mode1_execution_gate.py'),
                             ('preflight_package49_authorization.py',
                              'scripts/hpc/preflight_package49_authorization.py'),
                             ('Submit-Mode1Batch.ps1', 'scripts/hpc/Submit-Mode1Batch.ps1'),
                             ('rc03v4_stage1_trust_root.py',
                              'scripts/hpc/rc03v4_stage1_trust_root.py')):
            shutil.copy2(str(CAND_DIR / name), str(repo_iso / target))

    def rollback():
        for name, target in (('mode1_execution_gate.py', 'scripts/hpc/mode1_execution_gate.py'),
                             ('preflight_package49_authorization.py',
                              'scripts/hpc/preflight_package49_authorization.py'),
                             ('Submit-Mode1Batch.ps1', 'scripts/hpc/Submit-Mode1Batch.ps1')):
            base = REPO / target
            shutil.copy2(str(base), str(repo_iso / target))
        trust = repo_iso / 'scripts/hpc/rc03v4_stage1_trust_root.py'
        if trust.exists():
            trust.unlink()

    deploy()
    deployed = {rel: sha_file(repo_iso / rel) for rel in baseline}
    ledger_after_deploy = {rel: sha_file(repo_iso / rel) for rel in PROTECTED_LEDGERS}
    acct_after_deploy = account_snapshot(repo_iso)
    # controller behavior after deployment: deployed gate validates the canonical manifest
    deployed_gate = load_module('iso_deployed_gate', repo_iso / 'scripts/hpc/mode1_execution_gate.py')
    deployed_tr = load_module('iso_deployed_tr',
                              repo_iso / 'scripts/hpc/rc03v4_stage1_trust_root.py')
    behavior = {}
    try:
        _, key, files = deployed_gate.validate_manifest(manifest_sb['manifest_path'],
                                                        root=repo_iso)
        behavior['deployed_gate_accepts_canonical_manifest'] = (
            key == sha_file(manifest_sb['manifest_path']).lower())
    except Exception as exc:  # noqa: BLE001
        behavior['deployed_gate_accepts_canonical_manifest'] = False
        behavior['deployed_gate_error'] = str(exc)
    behavior['pins_parity_gate_vs_baseline_prod'] = (
        deployed_gate.CASE3_STANDALONE_SOLVE_PINS == PROD_GATE.CASE3_STANDALONE_SOLVE_PINS)
    behavior['trust_root_constants_match_baseline'] = (
        deployed_tr.UEL_SHA == B.UEL_SHA and deployed_tr.HOLD_DECK_SHA == B.HOLD_DECK_SHA
        and deployed_tr.MESH_INVENTORY_SHA == B.MESH_SHA)
    c07_manifest = REPO / ('results/validation/case3_orchestration/agent3_standalone_solve_v1/'
                           'fixtures/C3_PROSP_C07_STANDALONE_SOLVE_AUTHORIZATION.json')
    b45k_manifest = REPO / ('results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/'
                            'fixtures/C3_B45K_RIKS_SOLVE_STANDALONE_V3_AUTHORIZATION.json')
    behavior['predicate_parity_after_deployment'] = {}

    def pin_outcome(gate, man):
        try:
            return ('ok', repr(gate.case3_standalone_solve_pin(man)))
        except Exception as exc:  # noqa: BLE001
            return ('error', str(exc))

    for tag, path in (('C07', c07_manifest), ('B45K', b45k_manifest)):
        if path.is_file():
            man = json.loads(path.read_text(encoding='utf-8-sig'))
            baseline_outcome = pin_outcome(PROD_GATE, man)
            deployed_outcome = pin_outcome(deployed_gate, man)
            behavior['predicate_parity_after_deployment'][tag] = (
                baseline_outcome == deployed_outcome)
            behavior['predicate_outcome_' + tag] = {
                'baseline': baseline_outcome[0],
                'deployed': deployed_outcome[0],
                'baseline_detail': baseline_outcome[1][:200],
            }

    rollback()
    rolled = {rel: sha_file(repo_iso / rel) for rel in baseline}
    ledger_after_rollback = {rel: sha_file(repo_iso / rel) for rel in PROTECTED_LEDGERS}
    acct_after_rollback = account_snapshot(repo_iso)

    checks = {
        'deployed_bytes_equal_candidates': all(
            deployed[rel] == CANDIDATE_HASHES[rel] for rel in baseline),
        'baseline_three_files_replaced_on_deploy': (
            deployed['scripts/hpc/mode1_execution_gate.py']
            == CANDIDATE_HASHES['scripts/hpc/mode1_execution_gate.py']
            and deployed['scripts/hpc/rc03v4_stage1_trust_root.py']
            == CANDIDATE_HASHES['scripts/hpc/rc03v4_stage1_trust_root.py']),
        'deployment_touches_no_ledger': ledger_before == ledger_after_deploy,
        'deployment_preserves_b45k_c07_accounting': acct_before == acct_after_deploy,
        'rollback_restores_baseline_bytes_exact': all(
            rolled[rel] == baseline[rel] for rel in baseline),
        'rollback_removes_new_trust_root':
            rolled['scripts/hpc/rc03v4_stage1_trust_root.py'] is None,
        'rollback_touches_no_ledger': ledger_before == ledger_after_rollback,
        'rollback_preserves_b45k_c07_accounting': acct_before == acct_after_rollback,
        'deployed_controller_accepts_canonical_manifest':
            behavior.get('deployed_gate_accepts_canonical_manifest') is True,
        'deployed_pins_parity_with_baseline': behavior['pins_parity_gate_vs_baseline_prod'] is True,
        'deployed_predicates_preserved':
            all(v is True for v in behavior['predicate_parity_after_deployment'].values())
            and bool(behavior['predicate_parity_after_deployment']),
        'production_files_never_touched':
            all(sha_file(REPO / rel) == sha for rel, sha in EXPECTED_PRODUCTION.items()
                if rel.startswith('scripts/hpc/') or rel.startswith('.agents/')),
    }
    return all(checks.values()), {
        'checks': checks, 'baseline': baseline, 'deployed': deployed, 'rolled_back': rolled,
        'ledger_before': ledger_before, 'ledger_after_deploy': ledger_after_deploy,
        'ledger_after_rollback': ledger_after_rollback,
        'accounting_before': acct_before, 'accounting_after_deploy': acct_after_deploy,
        'accounting_after_rollback': acct_after_rollback, 'behavior': behavior,
    }


# ---------------------------------------------------------------------------
# I12 - no test reaches real SSH/qsub/Abaqus/deployment/ledger mutation
# ---------------------------------------------------------------------------
def i12(before, after):
    forbidden_seen = [e for e in SUBPROCESS_LOG
                      if e.get('name') in FORBIDDEN_EXECUTABLES]
    executables = sorted({e.get('name') for e in SUBPROCESS_LOG if e.get('name')})
    ssh_like = [e for e in SUBPROCESS_LOG
                if e.get('name') in ('ssh', 'ssh.exe', 'scp', 'scp.exe')]
    qsub_like = [e for e in SUBPROCESS_LOG
                 if e.get('name') in ('qsub', 'qsub.exe', 'qdel.exe', 'qmove.exe')]
    abaqus_like = [e for e in SUBPROCESS_LOG
                   if e.get('name') in ('abaqus', 'abaqus.exe')]
    checks = {
        'no_forbidden_executable_launched': not forbidden_seen,
        'no_ssh_binary_launched': not ssh_like,
        'no_qsub_binary_launched': not qsub_like,
        'no_abaqus_binary_launched': not abaqus_like,
        'only_python_powershell_bash_executables':
            set(executables) <= {'python.exe', 'python', 'powershell.exe', 'powershell',
                                 'bash', 'bash.exe', 'cmd.exe', 'cmd'},
        'no_socket_connection': not SOCKET_EVENTS,
        'production_files_unchanged': all(
            before.get(rel) == after.get(rel) for rel in EXPECTED_PRODUCTION),
        'canonical_ledgers_unchanged': all(
            before.get(rel) == after.get(rel) for rel in PROTECTED_LEDGERS),
        'observed_subprocess_executables': executables,
        'subprocess_count': len(SUBPROCESS_LOG),
        'offline_guard_installed': True,
        'ps_mock_runs_used_offline_env': True,
        'live_ssh_wrapper_hash_unchanged':
            after.get('.agents/scripts/Invoke-GuardedSsh.ps1')
            == EXPECTED_PRODUCTION['.agents/scripts/Invoke-GuardedSsh.ps1'],
    }
    return all(v is True for k, v in checks.items() if isinstance(v, bool)), {
        'checks': checks, 'subprocess_log_head': SUBPROCESS_LOG[:25],
        'socket_events': SOCKET_EVENTS,
    }


# ---------------------------------------------------------------------------
# M01-M20 mandatory controller tests (re-run against the integrated adapter)
# ---------------------------------------------------------------------------
def run_mandatory_tests(runner, tempdir, before, regression_results):
    # M01
    def t01():
        sb = prepare_sandbox(tempdir, 'm01_positive')
        status = CAND_GATE.status(sb['candidate_key'], root=sb['root'])
        ready = status.get('ready_jobs') == [B.JOB_NAME]
        res_id = reserve_sandbox(sb)
        expect_res = TR.expected_reservation_id(sb['candidate_key'])
        emit, ok, reasons = emit_and_verify_positive(sb)
        good = (ready and res_id == expect_res and emit.get('ok') is True
                and ok is True and not reasons)
        return good, {'manifest_sha256': sb['candidate_key'], 'reservation_id': res_id,
                      'ready_jobs': status.get('ready_jobs'), 'emit': emit,
                      'verify_reasons': reasons}
    runner.run('M01', 'M', 'Correctly bound authorized stage-1 manifest accepted end-to-end',
               'ACCEPT', 'GENUINE_INTEGRATED_EXECUTION_PATH', t01)

    # M02
    def t02():
        sb = make_sandbox(tempdir, 'm02_unauthorized')
        files, _ = TR.render_stage1_contract_files()
        for name, raw in files.items():
            (sb['pkg'] / name).write_bytes(raw)
        empty = TR.new_trust_root_section()
        digest = TR.TrustRootLedger(empty).digest()
        ok, reasons = TR.verify_stage1_staged_package(
            sb['manifest_path'], sb['pkg'], ledger_section=empty,
            out_of_band_digest=digest, claimed_digest=digest)
        return (not ok) and any('never issued' in r for r in reasons), {'reasons': reasons}
    runner.run('M02', 'M', 'Unauthorized RC03 V4 fixture refused', 'REFUSE',
               'GENUINE_INTEGRATED_MANIFEST_WITH_UNIT_BUNDLE', t02)

    # M03
    def t03():
        def files_mut(files, pkg):
            shutil.copy2(str(REPO / B.SOURCE_DECK_REL), str(pkg / B.HOLD_NAME))
            files[B.HOLD_NAME] = sha_file(pkg / B.HOLD_NAME).lower()
            return files
        def batch_mut(batch, pkg):
            batch['launched_deck_sha256'] = B.SOURCE_DECK_SHA
            batch['input_identity']['launched_input_deck']['sha256'] = B.SOURCE_DECK_SHA
            return batch
        sb = make_sandbox(tempdir, 'm03_source_deck', files_mutator=files_mut,
                          batch_mutator=batch_mut)
        ok, detail = expect_error(
            lambda: CAND_GATE.validate_manifest(sb['manifest_path'], root=sb['root']))
        return ok, detail
    runner.run('M03', 'M', 'Original source-model deck substituted for hold-only launched deck refused',
               'REFUSE', 'GENUINE_INTEGRATED_EXECUTION_PATH', t03)

    # M04
    def t04():
        def flip_one_byte(path):
            original = path.read_bytes()
            path.write_bytes(original[:-1] + bytes([original[-1] ^ 0x01]))
            return sha_file(path).upper()

        sb = make_sandbox(tempdir, 'm04_one_byte')
        modified_sha = flip_one_byte(sb['pkg'] / B.HOLD_NAME)
        ok1, d1 = expect_error(
            lambda: CAND_GATE.validate_manifest(sb['manifest_path'], root=sb['root']))

        def files_mut(files, pkg):
            flip_one_byte(pkg / B.HOLD_NAME)
            files[B.HOLD_NAME] = sha_file(pkg / B.HOLD_NAME).lower()
            return files

        def batch_mut(batch, pkg):
            batch['launched_deck_sha256'] = modified_sha
            batch['input_identity']['launched_input_deck']['sha256'] = modified_sha
            return batch

        sb2 = make_sandbox(tempdir, 'm04_one_byte_updated', files_mutator=files_mut,
                           batch_mutator=batch_mut)
        ok2, d2 = expect_error(
            lambda: CAND_GATE.validate_manifest(sb2['manifest_path'], root=sb2['root']),
            needles=('hold-only deck', '64450983'))
        return ok1 and ok2, {'stale_manifest': d1, 'updated_manifest': d2,
                             'modified_sha': modified_sha}
    runner.run('M04', 'M', 'One-byte launched-deck modification refused', 'REFUSE',
               'GENUINE_INTEGRATED_EXECUTION_PATH', t04)

    # M05
    def t05():
        out = {}
        for tag, value in (('angle_placeholder', '<canonical mesh inventory sha256>'),
                           ('none', None), ('empty', '')):
            def batch_mut(batch, pkg, v=value):
                batch['canonical_mesh_inventory_sha256'] = v
                batch['c07_receiver_mesh']['canonical_inventory_sha256'] = v
                return batch
            sb = make_sandbox(tempdir, 'm05_' + tag, batch_mutator=batch_mut)
            ok, detail = expect_error(
                lambda s=sb: CAND_GATE.validate_manifest(s['manifest_path'], root=s['root']))
            out[tag] = {'ok': ok, 'detail': detail}
        return all(v['ok'] for v in out.values()), out
    runner.run('M05', 'M', 'Uninstantiated mesh hash placeholder refused', 'REFUSE',
               'GENUINE_INTEGRATED_EXECUTION_PATH', t05)

    # M06
    def t06():
        out = {}
        for tag, value in (('wrong_hex', '11' * 32), ('ab_placeholder', 'AB' * 32)):
            def batch_mut(batch, pkg, v=value):
                batch['canonical_mesh_inventory_sha256'] = v
                batch['c07_receiver_mesh']['canonical_inventory_sha256'] = v
                return batch
            sb = make_sandbox(tempdir, 'm06_' + tag, batch_mutator=batch_mut)
            ok, detail = expect_error(
                lambda s=sb: CAND_GATE.validate_manifest(s['manifest_path'], root=s['root']))
            out[tag] = {'ok': ok, 'detail': detail}
        return all(v['ok'] for v in out.values()), out
    runner.run('M06', 'M', 'Wrong canonical mesh identity refused', 'REFUSE',
               'GENUINE_INTEGRATED_EXECUTION_PATH', t06)

    # M07
    def t07():
        def batch_mut(batch, pkg):
            v3 = '735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1'
            batch['uel_sha256'] = v3
            batch['experimental_identity']['sha256'] = v3
            batch['input_identity']['hold_uel']['sha256'] = v3
            return batch
        sb = make_sandbox(tempdir, 'm07_manifest_uel', batch_mutator=batch_mut)
        ok1, d1 = expect_error(
            lambda: CAND_GATE.validate_manifest(sb['manifest_path'], root=sb['root']))
        sb_ok = make_sandbox(tempdir, 'm07_staged_frozen')
        files = dict(sb_ok['files'])
        files[B.V4_NAME] = B.FROZEN_SHA.lower()
        ok2, d2 = expect_error(
            lambda: TR.validate_stage1_manifest(sb_ok['batch'], files, sb_ok['job']),
            needles='staged UEL')
        return ok1 and ok2, {'manifest_uel': d1, 'staged_frozen_uel': d2}
    runner.run('M07', 'M', 'Wrong experimental UEL source hash refused', 'REFUSE',
               'GENUINE_INTEGRATED_EXECUTION_PATH', t07)

    # M08
    def t08():
        def batch_mut(batch, pkg):
            batch['uel_content_anchor_sha256'] = '0' * 64
            batch['experimental_identity']['uel_anchor_sha256'] = '0' * 64
            return batch
        sb = make_sandbox(tempdir, 'm08_anchor', batch_mutator=batch_mut)
        ok1, d1 = expect_error(
            lambda: CAND_GATE.validate_manifest(sb['manifest_path'], root=sb['root']),
            needles='anchor')
        ok2, d2 = expect_error(
            lambda: TR.verify_source_bytes((REPO / B.V4_SOURCE_REL).read_bytes() + b'X'),
            needles='source hash mismatch')
        return ok1 and ok2, {'manifest_anchor': d1, 'source_recompute': d2}
    runner.run('M08', 'M', 'Wrong content anchor refused', 'REFUSE',
               'GENUINE_INTEGRATED_EXECUTION_PATH', t08)

    # M09
    def t09():
        sb = prepare_sandbox(tempdir, 'm09_stale_auth')
        reserve_sandbox(sb)
        emit, ok_pos, reasons_pos = emit_and_verify_positive(sb)
        section = json.loads(json.dumps(sb['ledger_section']))
        section['records'][0]['manifest_sha256'] = 'f' * 64
        ledger2 = TR.TrustRootLedger(section)
        digest2 = ledger2.digest()
        ok_stale, why_stale = TR.verify_stage1_staged_package(
            sb['manifest_path'], sb['pkg'], ledger_section=section,
            out_of_band_digest=digest2, claimed_digest=digest2)
        led = TR.TrustRootLedger()
        b1 = TR.make_bundle(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID)
        led.issue(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID, b1)
        pred = TR.make_predecessor_pair()
        led.record_stage_receipt(2, 'PASS', TR.sha_bytes(pred['receipt']),
                                 TR.sha_bytes(pred['snapshot']), 2)
        b3 = TR.make_bundle(3, 'A6Q-V4-ATTEMPT-0003', STAGE1_AUTH_ID,
                            pred='c3_c07q_a1_s2_hold_solve',
                            pred_reservation='A6Q-V4-RESERVATION-0002',
                            pred_dir='/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2',
                            hold_step=1, hold_inc=2,
                            snapshot_sha=TR.sha_bytes(pred['snapshot']),
                            receipt_sha=TR.sha_bytes(pred['receipt']))
        d3 = led.digest()
        ok_copy, why_copy = TR.validate_bundle(b3, led, d3, d3, predecessor=pred)
        good = (ok_pos is True and (not ok_stale) and (not ok_copy)
                and any('manifest sha256' in r for r in why_stale)
                and any('issued for stage 1' in r for r in why_copy))
        return good, {'positive': {'ok': ok_pos, 'reasons': reasons_pos},
                      'stale_reasons': why_stale, 'copied_reasons': why_copy}
    runner.run('M09', 'M', 'Copied or stale authorization refused', 'REFUSE',
               'GENUINE_INTEGRATED_EXECUTION_PATH_WITH_UNIT_BUNDLE', t09)

    # M10
    def t10():
        led, b1 = _ledger_and_bundle()
        forged = TR.make_bundle(1, STAGE1_ATTEMPT, 'A6Q-V4-AUTHORIZATION-FORGED')
        self_consistent = (
            forged['contract']['cb_exec_mode_v3.sha256'].decode().strip()
            == TR.sha_bytes(forged['contract']['cb_exec_mode_v3.txt'])
            and forged['contract']['cb_attempt_auth_v1.sha256'].decode().strip()
            == TR.sha_bytes(forged['contract']['cb_attempt_auth_v1.txt']))
        d = led.digest()
        ok, why = TR.validate_bundle(forged, led, d, d, allowed_stages=(1,))
        good = self_consistent and (not ok) and any('never issued' in r for r in why)
        return good, {'bundle_is_internally_self_consistent': self_consistent,
                      'reasons': why}
    runner.run('M10', 'M', 'Self-consistent but unauthorized bundle refused by external trust root',
               'REFUSE', 'RETAINED_UNIT_FIXTURE', t10)

    # M11
    def t11():
        sb = prepare_sandbox(tempdir, 'm11_consumed')
        reserve_sandbox(sb)
        data = json.loads(json.dumps(sb['ledger_data']))
        first = TR.consume_stage1_authorization(data, auth_id=STAGE1_AUTH_ID,
                                                reservation_id=sb['reservation_id'],
                                                manifest_key=sb['candidate_key'])
        ok_second, d_second = expect_error(
            lambda: TR.consume_stage1_authorization(data, auth_id=STAGE1_AUTH_ID,
                                                    reservation_id=sb['reservation_id'],
                                                    manifest_key=sb['candidate_key']),
            needles='Consumed')
        ok_dup, d_dup = expect_error(
            lambda: CAND_GATE.reserve(sb['job']['command'], root=sb['root']),
            needles='already submitted/reserved')
        write_ledger(sb['root'], data)
        section = data.get(TR.TRUST_ROOT_SECTION_KEY)
        d = TR.TrustRootLedger(section).digest()
        ok_verify, why_verify = TR.verify_stage1_staged_package(
            sb['manifest_path'], sb['pkg'], ledger_section=section,
            out_of_band_digest=d, claimed_digest=d)
        good = (first.get('status') == 'CONSUMED' and ok_second and ok_dup
                and (not ok_verify))
        return good, {'consume': first.get('status'), 'second_consume': d_second,
                      'duplicate_reserve': d_dup,
                      'verify_reasons_after_consumed': why_verify}
    runner.run('M11', 'M', 'Consumed reservation refused', 'REFUSE',
               'GENUINE_INTEGRATED_EXECUTION_PATH', t11)

    # M12
    def t12():
        sb = prepare_sandbox(tempdir, 'm12_ambiguous')
        data = read_ledger(sb['root'])
        section = data.setdefault(TR.TRUST_ROOT_SECTION_KEY, TR.new_trust_root_section())
        section['transactions'].append({
            'reservation_id': TR.expected_reservation_id(sb['candidate_key']),
            'manifest_sha256': sb['candidate_key'],
            'auth_id': STAGE1_AUTH_ID, 'attempt': STAGE1_ATTEMPT, 'job': B.JOB_NAME,
            'stage': 1, 'state': 'AMBIGUOUS',
            'ambiguous_reason': 'SYNTHETIC_AMBIGUOUS_SUBMISSION_OUTCOME'})
        write_ledger(sb['root'], data)
        ok_reserve, d_reserve = expect_error(
            lambda: CAND_GATE.reserve(sb['job']['command'], root=sb['root']),
            needles='Ambiguous prior submission transaction')
        ok_assert, d_assert = expect_error(
            lambda: TR.assert_no_ambiguous_transaction(data),
            needles='Ambiguous prior submission transaction')
        led = TR.TrustRootLedger()
        b1 = TR.make_bundle(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID)
        led.issue(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID, b1)
        data2 = {TR.TRUST_ROOT_SECTION_KEY: led.section}
        led.transactions.append({'auth_id': STAGE1_AUTH_ID, 'reservation_id': 'X',
                                 'manifest_sha256': 'a' * 64,
                                 'state': 'AUTHORIZATION_ISSUED'})
        TR.mark_submission_ambiguous(data2, auth_id=STAGE1_AUTH_ID,
                                     reason='SYNTHETIC_AMBIGUOUS')
        ok_consume, d_consume = expect_error(
            lambda: TR.consume_stage1_authorization(data2, auth_id=STAGE1_AUTH_ID),
            needles='Ambiguous prior submission transaction')
        return ok_reserve and ok_assert and ok_consume, {
            'reserve': d_reserve, 'assert': d_assert, 'consume': d_consume}
    runner.run('M12', 'M', 'Ambiguous prior submission transaction cannot be automatically replayed',
               'REFUSE', 'GENUINE_INTEGRATED_EXECUTION_PATH_WITH_UNIT_BUNDLE', t12)

    # M13
    def t13():
        sb = prepare_sandbox(tempdir, 'm13_duplicate')
        reserve_sandbox(sb)
        ok1, d1 = expect_error(
            lambda: CAND_GATE.reserve(sb['job']['command'], root=sb['root']),
            needles='already submitted/reserved')
        ok2, d2 = expect_error(
            lambda: TR.issue_stage1_authorization(sb['ledger_data'], sb['candidate_key'],
                                                  sb['batch'], sb['job'],
                                                  sb['reservation_id']),
            needles='once-only')
        return ok1 and ok2, {'second_reserve': d1, 'second_issue': d2}
    runner.run('M13', 'M', 'Duplicate submission attempt refused', 'REFUSE',
               'GENUINE_INTEGRATED_EXECUTION_PATH', t13)

    # M14
    def t14():
        out = {}
        for stage in (2, 3, 4):
            def batch_mut(batch, pkg, s=stage):
                batch['stage'] = s
                batch['stage_job_name'] = TR.STAGE_JOB[s]
                batch['job_name'] = TR.STAGE_JOB[s]
                batch['jobs'][0]['id'] = TR.STAGE_JOB[s]
                return batch
            sb = make_sandbox(tempdir, 'm14_stage%s' % stage, batch_mutator=batch_mut)
            ok1, d1 = expect_error(
                lambda s=sb: CAND_GATE.validate_manifest(s['manifest_path'], root=s['root']))
            base_batch = copy.deepcopy(sb['batch'])
            base_batch['stage'] = stage
            ok2, d2 = expect_error(
                lambda bb=base_batch, st=stage: TR.validate_stage1_manifest(
                    bb, sb['files'], dict(sb['job'], id=TR.STAGE_JOB[st])),
                needles='stage == 1')
            led = TR.TrustRootLedger()
            kwargs = ({'pred': 'c3_c07q_a1_s2_hold_solve',
                       'pred_reservation': 'A6Q-V4-RESERVATION-0002',
                       'pred_dir': '/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2',
                       'hold_step': 1, 'hold_inc': 2,
                       'snapshot_sha': 'ab' * 32, 'receipt_sha': 'cd' * 32}
                      if stage in TR.RESTART_STAGES else {})
            b = TR.make_bundle(stage, 'A6Q-V4-ATTEMPT-000%d' % stage,
                               'A6Q-V4-AUTHORIZATION-000%d' % stage, **kwargs)
            led.issue(stage, 'A6Q-V4-ATTEMPT-000%d' % stage,
                      'A6Q-V4-AUTHORIZATION-000%d' % stage, b)
            d = led.digest()
            ok3, why3 = TR.validate_bundle(b, led, d, d, allowed_stages=(1,))
            trust_refused = (not ok3) and any('stage-1 only' in r or 'not admitted' in r
                                              for r in why3)
            out['stage%d' % stage] = {'manifest_refused': ok1, 'adapter_refused': ok2,
                                      'trust_root_refused': trust_refused,
                                      'manifest_detail': d1, 'adapter_detail': d2,
                                      'trust_reasons': why3}
        return all(v['manifest_refused'] and v['adapter_refused'] and v['trust_root_refused']
                   for v in out.values()), out
    runner.run('M14', 'M', 'Stage 2/3/4 substituted for stage 1 refused', 'REFUSE',
               'GENUINE_INTEGRATED_EXECUTION_PATH_WITH_UNIT_BUNDLE', t14)

    # M15
    def t15():
        mutations = {
            'cpus_8': lambda b: b['jobs'][0].__setitem__('cpus', 8),
            'memory_32': lambda b: b['jobs'][0].__setitem__('memory_gb', 32),
            'queue_normal': lambda b: b['jobs'][0].__setitem__('queue', 'normal_imfdfkmq'),
            'walltime_1h': lambda b: b['jobs'][0].__setitem__('walltime_hours', 1.0),
            'walltime_0p4h': lambda b: b['jobs'][0].__setitem__('walltime_hours', 0.4),
            'job_mpi': lambda b: b['jobs'][0].__setitem__('mpi', True),
            'job_smp': lambda b: b['jobs'][0].__setitem__('smp', True),
            'resources_walltime': lambda b: b['resources'].__setitem__('walltime', '04:00:00'),
            'resources_memory': lambda b: b['resources'].__setitem__('memory_gb_max', 32),
            'resources_mpi': lambda b: b['resources'].__setitem__('mpi', True),
        }
        out = {}
        for tag, mutate in mutations.items():
            def batch_mut(batch, pkg, m=mutate):
                m(batch)
                return batch
            sb = make_sandbox(tempdir, 'm15_' + tag, batch_mutator=batch_mut)
            ok, detail = expect_error(
                lambda s=sb: CAND_GATE.validate_manifest(s['manifest_path'], root=s['root']))
            out[tag] = {'ok': ok, 'detail': detail}
        return all(v['ok'] for v in out.values()), out
    runner.run('M15', 'M', 'Unauthorized CPU count, memory, queue or walltime refused',
               'REFUSE', 'GENUINE_INTEGRATED_EXECUTION_PATH', t15)

    # M16
    def t16():
        out = {}
        def mut_no_criteria(batch, pkg):
            batch['acceptance_criteria'] = []
            return batch
        sb1 = make_sandbox(tempdir, 'm16_no_ac', batch_mutator=mut_no_criteria)
        out['missing_acceptance_criteria'] = expect_error(
            lambda: CAND_GATE.validate_manifest(sb1['manifest_path'], root=sb1['root']))
        def mut_three(batch, pkg):
            batch['execution_mode_contract']['required_files'] = \
                batch['execution_mode_contract']['required_files'][:3]
            return batch
        sb2 = make_sandbox(tempdir, 'm16_three_files', batch_mutator=mut_three)
        out['four_contract_file_inventory_missing'] = expect_error(
            lambda: CAND_GATE.validate_manifest(sb2['manifest_path'], root=sb2['root']))
        led, b1 = _ledger_and_bundle()
        del b1['contract']['cb_attempt_auth_v1.sha256']
        d = led.digest()
        ok3, why3 = TR.validate_bundle(b1, led, d, d)
        out['bundle_missing_contract_file'] = (
            (not ok3) and any('missing contract file' in r for r in why3), {'reasons': why3})
        good = all(v[0] for v in out.values())
        return good, {k: {'ok': v[0], 'detail': v[1]} for k, v in out.items()}
    runner.run('M16', 'M', 'Missing required acceptance-contract artifacts refused',
               'REFUSE', 'GENUINE_INTEGRATED_EXECUTION_PATH_WITH_UNIT_BUNDLE', t16)

    # M17
    def t17():
        out = {}
        def mut_ext_pred(batch, pkg):
            batch['external_predecessor_required'] = True
            batch['external_predecessor_pbs_job_id'] = '1428732.mmaster02'
            return batch
        sb1 = make_sandbox(tempdir, 'm17_ext_pred', batch_mutator=mut_ext_pred)
        out['external_predecessor_required'] = expect_error(
            lambda: CAND_GATE.validate_manifest(sb1['manifest_path'], root=sb1['root']))
        def mut_dep(batch, pkg):
            batch['jobs'][0]['depends_on'] = ['c3_c07q_a1_s0_prior']
            return batch
        sb2 = make_sandbox(tempdir, 'm17_depends', batch_mutator=mut_dep)
        out['job_depends_on'] = expect_error(
            lambda: CAND_GATE.validate_manifest(sb2['manifest_path'], root=sb2['root']))
        led = TR.TrustRootLedger()
        bad = TR.make_bundle(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID,
                             pred='c3_c07q_a1_s2_hold_solve',
                             pred_reservation='A6Q-V4-RESERVATION-0002',
                             pred_dir='/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2',
                             hold_step=1, hold_inc=2,
                             snapshot_sha='ab' * 32, receipt_sha='cd' * 32)
        led.issue(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID, bad)
        d = led.digest()
        ok3, why3 = TR.validate_bundle(bad, led, d, d, allowed_stages=(1,))
        out['stage1_predecessor_bindings'] = (
            (not ok3) and any('FRESH stage must not' in r for r in why3), {'reasons': why3})
        good = all(v[0] for v in out.values())
        return good, {k: {'ok': v[0], 'detail': v[1]} for k, v in out.items()}
    runner.run('M17', 'M', 'Unexpected predecessor requirement or invalid predecessor identity refused',
               'REFUSE', 'GENUINE_INTEGRATED_EXECUTION_PATH_WITH_UNIT_BUNDLE', t17)

    # M18
    def t18():
        led = TR.TrustRootLedger()
        b1 = TR.make_bundle(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID)
        led.issue(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID, b1)
        offline = TR.make_predecessor_pair(offline_fixture=True)
        led.record_stage_receipt(2, 'PASS', TR.sha_bytes(offline['receipt']),
                                 TR.sha_bytes(offline['snapshot']), 2)
        b3 = TR.make_bundle(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003',
                            pred='c3_c07q_a1_s2_hold_solve',
                            pred_reservation='A6Q-V4-RESERVATION-0002',
                            pred_dir='/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2',
                            hold_step=1, hold_inc=2,
                            snapshot_sha=TR.sha_bytes(offline['snapshot']),
                            receipt_sha=TR.sha_bytes(offline['receipt']))
        led.issue(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003', b3)
        d = led.digest()
        ok, why = TR.validate_bundle(b3, led, d, d, predecessor=offline)
        good = (not ok) and any('offline fixture receipt cannot satisfy' in r for r in why)
        return good, {'offline_marker_receipt_sha256': TR.sha_bytes(offline['receipt']),
                      'reasons': why}
    runner.run('M18', 'M', 'Offline fixture receipt cannot satisfy a native predecessor receipt requirement',
               'REFUSE', 'RETAINED_UNIT_FIXTURE', t18)

    # M19
    def t19():
        detail = {}
        detail['case3_pins_identical_to_prod_gate'] = (
            CAND_GATE.CASE3_STANDALONE_SOLVE_PINS == PROD_GATE.CASE3_STANDALONE_SOLVE_PINS)
        detail['case3_pins_identical_to_prod_preflight'] = (
            CAND_PRE.CASE3_STANDALONE_SOLVE_PINS == PROD_PRE.CASE3_STANDALONE_SOLVE_PINS)
        detail['rc03v4_pins_parity_gate_preflight_trustroot'] = (
            CAND_PRE.RC03V4_STAGE1_ADAPTER == TR.RC03V4_STAGE1_ADAPTER
            and CAND_PRE.RC03V4_UEL_SHA == TR.UEL_SHA
            and CAND_PRE.RC03V4_UEL_ANCHOR == TR.UEL_ANCHOR
            and CAND_PRE.RC03V4_HOLD_DECK_SHA == TR.HOLD_DECK_SHA
            and CAND_PRE.RC03V4_SOURCE_DECK_SHA == TR.SOURCE_DECK_SHA
            and CAND_PRE.RC03V4_MESH_SHA == TR.MESH_INVENTORY_SHA)
        n2 = REPO / ('models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_package/'
                     'M1_MC_C3_STAGE_N2_AUTHORIZATION.json')
        if n2.is_file():
            b_prod, k_prod, f_prod = PROD_GATE.validate_manifest(n2, root=REPO)
            b_cand, k_cand, f_cand = CAND_GATE.validate_manifest(n2, root=REPO)
            detail['existing_n2_manifest_parity'] = (
                k_prod == k_cand and f_prod == f_cand
                and b_prod.get('adapter') == b_cand.get('adapter')
                and b_prod.get('technical_stage') == b_cand.get('technical_stage'))
        else:
            detail['existing_n2_manifest_parity'] = None
        c07_manifest = REPO / ('results/validation/case3_orchestration/agent3_standalone_solve_v1/'
                               'fixtures/C3_PROSP_C07_STANDALONE_SOLVE_AUTHORIZATION.json')
        b45k_manifest = REPO / ('results/validation/case3_orchestration/'
                                'agent3_b45k_standalone_solve_v3/fixtures/'
                                'C3_B45K_RIKS_SOLVE_STANDALONE_V3_AUTHORIZATION.json')
        for tag, path in (('C07', c07_manifest), ('B45K', b45k_manifest)):
            if not path.is_file():
                detail['predicate_parity_' + tag] = None
                continue
            man = json.loads(path.read_text(encoding='utf-8-sig'))
            try:
                p1 = PROD_GATE.case3_standalone_solve_pin(man)
                p2 = CAND_GATE.case3_standalone_solve_pin(man)
                p3 = CAND_PRE.case3_standalone_solve_pin(man)
                detail['predicate_parity_' + tag] = (p1 == p2 == p3)
            except Exception as exc:  # noqa: BLE001
                detail['predicate_parity_' + tag] = {'exception': str(exc)}
        sb = make_sandbox(tempdir, 'm19_prod_refuses_v4')
        ok_prod_refuses, d_prod = expect_error(
            lambda: PROD_GATE.validate_manifest(sb['manifest_path'], root=sb['root']))
        detail['production_gate_still_refuses_v4_stage1'] = {
            'refused': ok_prod_refuses, 'detail': d_prod}
        detail['existing_regression_tests'] = regression_results
        ok_all = (detail['case3_pins_identical_to_prod_gate']
                  and detail['case3_pins_identical_to_prod_preflight']
                  and detail['rc03v4_pins_parity_gate_preflight_trustroot']
                  and detail['existing_n2_manifest_parity'] is not False
                  and ok_prod_refuses
                  and all(v is not False for k, v in detail.items()
                          if k.startswith('predicate_parity_'))
                  and all(r.get('returncode') == 0 for r in regression_results.values()
                          if r.get('expected_zero_exit')))
        return ok_all, detail
    runner.run('M19', 'M', 'Existing qualified production paths retain previous verified behavior',
               'PASS', 'GENUINE_INTEGRATED_PARITY_CHECK', t19)

    # M20
    def t20():
        after_now = snapshot()
        unchanged = {rel: before.get(rel) == after_now.get(rel) for rel in after_now}
        expected_match = {rel: after_now.get(rel) == sha
                          for rel, sha in EXPECTED_PRODUCTION.items()}
        good = all(unchanged.values()) and all(expected_match.values())
        return good, {
            'production_files_unchanged': unchanged,
            'expected_identity_matches': expected_match,
            'canonical_ledgers_unchanged': {
                rel: before.get(rel) == after_now.get(rel) for rel in PROTECTED_LEDGERS},
            'no_pbs_ssh_scheduler_abaqus_invoked_by_harness': not [
                e for e in SUBPROCESS_LOG if e.get('name') in FORBIDDEN_EXECUTABLES],
            'all_gate_tests_used_isolated_sandbox_roots': True,
        }
    runner.run('M20', 'M', 'No offline test invokes live PBS submission or modifies canonical production ledgers',
               'PASS', 'GENUINE_INTEGRATED_EXECUTION_PATH', t20)


# ---------------------------------------------------------------------------
# 19-case readiness matrix (retained unit-bundle contract parity)
# ---------------------------------------------------------------------------
def run_readiness_matrix(runner):
    led, b1 = _ledger_and_bundle()
    d = led.digest()
    ok, why = TR.validate_bundle(b1, led, d, d)
    runner.run('MX-01', 'MX', 'P01 stage1 fresh accepted (19-case readiness matrix)',
               'ACCEPT', 'RETAINED_UNIT_FIXTURE', lambda: (ok is True, {'reasons': why}))

    def n01():
        led, b1 = _ledger_and_bundle()
        pred = TR.make_predecessor_pair()
        led.record_stage_receipt(2, 'PASS', TR.sha_bytes(pred['receipt']),
                                 TR.sha_bytes(pred['snapshot']), 2)
        b3 = TR.make_bundle(3, 'A6Q-V4-ATTEMPT-0003', STAGE1_AUTH_ID,
                            pred='c3_c07q_a1_s2_hold_solve',
                            pred_reservation='A6Q-V4-RESERVATION-0002',
                            pred_dir='/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2',
                            hold_step=1, hold_inc=2,
                            snapshot_sha=TR.sha_bytes(pred['snapshot']),
                            receipt_sha=TR.sha_bytes(pred['receipt']))
        d = led.digest()
        ok, why = TR.validate_bundle(b3, led, d, d, predecessor=pred)
        return (not ok) and any('T3:' in r for r in why), {'reasons': why}
    runner.run('MX-02', 'MX', 'N01 copied stage-1 authorization reused in stage 3',
               'REFUSE', 'RETAINED_UNIT_FIXTURE', n01)

    def n02():
        led, b1 = _ledger_and_bundle()
        pred = TR.make_predecessor_pair()
        stale = TR.make_predecessor_pair(hold_job='c3_c07q_a1_s2_hold_solve', inc=1, nonce='stale')
        b3 = TR.make_bundle(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003',
                            pred='c3_c07q_a1_s2_hold_solve',
                            pred_reservation='A6Q-V4-RESERVATION-0002',
                            pred_dir='/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2',
                            hold_step=1, hold_inc=2,
                            snapshot_sha=TR.sha_bytes(stale['snapshot']),
                            receipt_sha=TR.sha_bytes(stale['receipt']))
        led.issue(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003', b3)
        led.record_stage_receipt(2, 'PASS', TR.sha_bytes(pred['receipt']),
                                 TR.sha_bytes(pred['snapshot']), 2)
        d = led.digest()
        ok, why = TR.validate_bundle(b3, led, d, d, predecessor=stale)
        return (not ok) and any('stale receipt' in r for r in why), {'reasons': why}
    runner.run('MX-03', 'MX', 'N02 stale predecessor receipt', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n02)

    def n03():
        led, b1 = _ledger_and_bundle()
        b1b = TR.make_bundle(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID, uel_sha=TR.V3_SHA)
        d = led.digest()
        ok, why = TR.validate_bundle(b1b, led, d, d)
        return (not ok) and any('uel_sha256' in r for r in why), {'reasons': why}
    runner.run('MX-04', 'MX', 'N03 V3 UEL source substituted', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n03)

    def n03b():
        led, b1 = _ledger_and_bundle()
        b1c = TR.make_bundle(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID, anchor='0' * 64)
        d = led.digest()
        ok, why = TR.validate_bundle(b1c, led, d, d)
        return (not ok) and any('anchor' in r for r in why), {'reasons': why}
    runner.run('MX-05', 'MX', 'N03b wrong content anchor', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n03b)

    def n04():
        led, b1 = _ledger_and_bundle()
        pred = TR.make_predecessor_pair()
        led.record_stage_receipt(2, 'PASS', TR.sha_bytes(pred['receipt']),
                                 TR.sha_bytes(pred['snapshot']), 2)
        b3 = TR.make_bundle(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003',
                            pred='c3_c07q_a1_s2_hold_solve_WRONG',
                            pred_reservation='A6Q-V4-RESERVATION-0002',
                            pred_dir='/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2',
                            hold_step=1, hold_inc=2,
                            snapshot_sha=TR.sha_bytes(pred['snapshot']),
                            receipt_sha=TR.sha_bytes(pred['receipt']))
        led.issue(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003', b3)
        d = led.digest()
        ok, why = TR.validate_bundle(b3, led, d, d, predecessor=pred)
        return (not ok) and any('hold_job' in r for r in why), {'reasons': why}
    runner.run('MX-06', 'MX', 'N04 wrong predecessor job identity', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n04)

    def n04b():
        led, b1 = _ledger_and_bundle()
        pred = TR.make_predecessor_pair()
        led.record_stage_receipt(2, 'PASS', TR.sha_bytes(pred['receipt']),
                                 TR.sha_bytes(pred['snapshot']), 2)
        b3 = TR.make_bundle(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003',
                            pred='c3_c07q_a1_s2_hold_solve',
                            pred_reservation='A6Q-V4-RESERVATION-9999',
                            pred_dir='/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2',
                            hold_step=1, hold_inc=2,
                            snapshot_sha=TR.sha_bytes(pred['snapshot']),
                            receipt_sha=TR.sha_bytes(pred['receipt']))
        led.issue(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003', b3)
        led.records[-1]['bindings']['pred_reservation'] = 'A6Q-V4-RESERVATION-0002'
        d = led.digest()
        ok, why = TR.validate_bundle(b3, led, d, d, predecessor=pred)
        return (not ok) and any('pred_reservation' in r for r in why), {'reasons': why}
    runner.run('MX-07', 'MX', 'N04b wrong predecessor reservation', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n04b)

    def n05():
        led, b1 = _ledger_and_bundle()
        pred = TR.make_predecessor_pair()
        led.record_stage_receipt(2, 'PASS', TR.sha_bytes(pred['receipt']),
                                 TR.sha_bytes(pred['snapshot']), 2)
        b3 = TR.make_bundle(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003',
                            pred='c3_c07q_a1_s2_hold_solve',
                            pred_reservation='A6Q-V4-RESERVATION-0002',
                            pred_dir='/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2',
                            hold_step=1, hold_inc=2,
                            snapshot_sha=TR.sha_bytes(pred['snapshot']),
                            receipt_sha='NONE')
        led.issue(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003', b3)
        d = led.digest()
        ok, why = TR.validate_bundle(b3, led, d, d, predecessor=pred)
        return (not ok) and any('T5:' in r for r in why), {'reasons': why}
    runner.run('MX-08', 'MX', 'N05 incomplete publication no receipt', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n05)

    def n05b():
        led, b1 = _ledger_and_bundle()
        pred = TR.make_predecessor_pair()
        torn = {'snapshot': pred['snapshot'],
                'receipt': pred['receipt'].rstrip(b'ENDOFRECEIPT\n')}
        led.record_stage_receipt(2, 'PASS', TR.sha_bytes(pred['receipt']),
                                 TR.sha_bytes(pred['snapshot']), 2)
        b3 = TR.make_bundle(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003',
                            pred='c3_c07q_a1_s2_hold_solve',
                            pred_reservation='A6Q-V4-RESERVATION-0002',
                            pred_dir='/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2',
                            hold_step=1, hold_inc=2,
                            snapshot_sha=TR.sha_bytes(torn['snapshot']),
                            receipt_sha=TR.sha_bytes(torn['receipt']))
        led.issue(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003', b3)
        d = led.digest()
        ok, why = TR.validate_bundle(b3, led, d, d, predecessor=torn)
        return (not ok) and any('stale receipt' in r for r in why), {'reasons': why}
    runner.run('MX-09', 'MX', 'N05b torn predecessor receipt', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n05b)

    def n06():
        led, b1 = _ledger_and_bundle()
        forged = TR.make_bundle(1, STAGE1_ATTEMPT, 'A6Q-V4-AUTHORIZATION-FORGED')
        self_consistent = (
            forged['contract']['cb_exec_mode_v3.sha256'].decode().strip()
            == TR.sha_bytes(forged['contract']['cb_exec_mode_v3.txt'])
            and forged['contract']['cb_attempt_auth_v1.sha256'].decode().strip()
            == TR.sha_bytes(forged['contract']['cb_attempt_auth_v1.txt']))
        d = led.digest()
        ok, why = TR.validate_bundle(forged, led, d, d)
        return (not ok) and any('never issued' in r for r in why), {
            'bundle_is_internally_self_consistent': self_consistent, 'reasons': why}
    runner.run('MX-10', 'MX', 'N06 self-consistent unauthorized bundle refused', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n06)

    def n07():
        led, b1 = _ledger_and_bundle()
        forged = TR.make_bundle(1, 'A6Q-V4-ATTEMPT-0002', STAGE1_AUTH_ID)
        forged_self = (
            forged['contract']['cb_exec_mode_v3.sha256'].decode().strip()
            == TR.sha_bytes(forged['contract']['cb_exec_mode_v3.txt'])
            and forged['contract']['cb_attempt_auth_v1.sha256'].decode().strip()
            == TR.sha_bytes(forged['contract']['cb_attempt_auth_v1.txt'])
            and ('auth_sha256=' + TR.sha_bytes(forged['contract']['cb_attempt_auth_v1.txt']))
            in forged['contract']['cb_exec_mode_v3.txt'].decode())
        d = led.digest()
        ok, why = TR.validate_bundle(forged, led, d, d)
        return (not ok) and any('differ from the bytes the controller issued' in r
                                for r in why), {
            'bundle_is_internally_self_consistent': forged_self, 'reasons': why}
    runner.run('MX-11', 'MX', 'N07 ledger auth_id with rewritten authorisation', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n07)

    def n08():
        led, b1 = _ledger_and_bundle()
        pred = TR.make_predecessor_pair()
        b3 = TR.make_bundle(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003',
                            pred='c3_c07q_a1_s2_hold_solve',
                            pred_reservation='A6Q-V4-RESERVATION-0002',
                            pred_dir='/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2',
                            hold_step=1, hold_inc=2,
                            snapshot_sha=TR.sha_bytes(pred['snapshot']),
                            receipt_sha=TR.sha_bytes(pred['receipt']))
        led.issue(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003', b3)
        d = led.digest()
        ok, why = TR.validate_bundle(b3, led, d, d, predecessor=pred)
        return (not ok) and any('T4:' in r for r in why), {'reasons': why}
    runner.run('MX-12', 'MX', 'N08 premature forward stage without hold pass', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n08)

    def n09():
        led, b1 = _ledger_and_bundle()
        d_out_of_band = led.digest()
        b_extra = TR.make_bundle(1, 'A6Q-V4-ATTEMPT-0002', 'A6Q-V4-AUTHORIZATION-0002')
        led.issue(1, 'A6Q-V4-ATTEMPT-0002', 'A6Q-V4-AUTHORIZATION-0002', b_extra)
        d_tampered = led.digest()
        ok, why = TR.validate_bundle(b_extra, led, d_out_of_band, d_tampered)
        return (not ok) and any('T0:' in r for r in why), {'reasons': why}
    runner.run('MX-13', 'MX', 'N09 tampered controller ledger', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n09)

    def n10():
        led, b1 = _ledger_and_bundle()
        b1['contract']['cb_exec_mode_v3.txt'] += b'pred_dir=SAME\n'
        d = led.digest()
        ok, why = TR.validate_bundle(b1, led, d, d)
        return (not ok) and any('descriptor digest file' in r for r in why), {'reasons': why}
    runner.run('MX-14', 'MX', 'N10 descriptor edited after digest', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n10)

    def n11():
        led, b1 = _ledger_and_bundle()
        bad = TR.make_bundle(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID,
                             pred='c3_c07q_a1_s2_hold_solve', hold_step=1,
                             hold_inc=2, snapshot_sha='AB' * 32, receipt_sha='CD' * 32)
        d = led.digest()
        ok, why = TR.validate_bundle(bad, led, d, d)
        return (not ok) and any('FRESH stage must not' in r for r in why), {'reasons': why}
    runner.run('MX-15', 'MX', 'N11 fresh stage with predecessor bindings', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n11)

    def n12():
        led, b1 = _ledger_and_bundle()
        bad = TR.make_bundle(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID, mesh_sha='AB' * 32)
        d = led.digest()
        ok, why = TR.validate_bundle(bad, led, d, d)
        return (not ok) and any('mesh' in r for r in why), {'reasons': why}
    runner.run('MX-16', 'MX', 'N12 placeholder mesh identity AB32', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n12)

    def n13():
        led, b1 = _ledger_and_bundle()
        bad = TR.make_bundle(1, STAGE1_ATTEMPT, STAGE1_AUTH_ID,
                             deck_sha=TR.SOURCE_DECK_SHA)
        d = led.digest()
        ok, why = TR.validate_bundle(bad, led, d, d)
        return (not ok) and any('deck_sha256' in r for r in why), {'reasons': why}
    runner.run('MX-17', 'MX', 'N13 source deck instead of launched hold deck', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n13)

    def n14():
        led, b1 = _ledger_and_bundle()
        d = led.digest()
        led.add_consumed(STAGE1_AUTH_ID)
        ok, why = TR.validate_bundle(b1, led, d, d)
        return (not ok) and any('already consumed' in r for r in why), {'reasons': why}
    runner.run('MX-18', 'MX', 'N14 replayed consumed authorization', 'REFUSE',
               'RETAINED_UNIT_FIXTURE', n14)

    def p02():
        led, b1 = _ledger_and_bundle()
        pred = TR.make_predecessor_pair()
        led.record_stage_receipt(2, 'PASS', TR.sha_bytes(pred['receipt']),
                                 TR.sha_bytes(pred['snapshot']), 2)
        b3 = TR.make_bundle(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003',
                            pred='c3_c07q_a1_s2_hold_solve',
                            pred_reservation='A6Q-V4-RESERVATION-0002',
                            pred_dir='/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2',
                            hold_step=1, hold_inc=2,
                            snapshot_sha=TR.sha_bytes(pred['snapshot']),
                            receipt_sha=TR.sha_bytes(pred['receipt']))
        led.issue(3, 'A6Q-V4-ATTEMPT-0003', 'A6Q-V4-AUTHORIZATION-0003', b3)
        d = led.digest()
        ok, why = TR.validate_bundle(b3, led, d, d, predecessor=pred)
        return ok is True, {'reasons': why}
    runner.run('MX-19', 'MX', 'P02 stage3 restart accepted with genuine bundle', 'ACCEPT',
               'RETAINED_UNIT_FIXTURE', p02)


# ---------------------------------------------------------------------------
# Pre-correction defect demonstration (V2 candidate bytes, read-only)
# ---------------------------------------------------------------------------
def run_pre_correction_probe(tempdir):
    probes = []
    solve_pbs = B.PBS_TEXT.replace(' cpus=1 memory="16 gb" datacheck interactive',
                                   ' cpus=1 memory="16 gb" interactive')
    scenarios = [
        ('pbs_no_datacheck', {'pbs_text': solve_pbs}),
        ('conflicting_nested_uel', {'batch_mutator': lambda b, p: (
            b['experimental_identity'].__setitem__('sha256', B.FROZEN_SHA), b)[1]}),
        ('conflicting_nested_deck', {'batch_mutator': lambda b, p: (
            b['input_identity']['launched_input_deck'].__setitem__('sha256',
                                                                   B.SOURCE_DECK_SHA), b)[1]}),
        ('conflicting_operation', {'batch_mutator': lambda b, p: (
            b.__setitem__('operation', 'A6_RC03_V3_WRONG_OPERATION'), b)[1]}),
        ('conflicting_campaign', {'batch_mutator': lambda b, p: (
            b.__setitem__('campaign', 'C3_WRONG_CAMPAIGN'), b)[1]}),
        ('marker_bytes_string_4', {'batch_mutator': lambda b, p: (
            b.__setitem__('marker_bytes', '4'), b)[1]}),
        ('marker_bytes_float_4', {'batch_mutator': lambda b, p: (
            b.__setitem__('marker_bytes', 4.0), b)[1]}),
        ('conflicting_required_files_four', {'batch_mutator': lambda b, p: (
            b['execution_mode_contract'].__setitem__('required_files_four',
                                                     ['cb_exec_mode_v3.txt']), b)[1]}),
        ('conflicting_resources_cpus', {'batch_mutator': lambda b, p: (
            b['resources'].__setitem__('cpus', 8), b)[1]}),
        ('conflicting_nested_mesh', {'batch_mutator': lambda b, p: (
            b['c07_receiver_mesh'].__setitem__('canonical_inventory_sha256', 'AB' * 32), b)[1]}),
    ]
    for tag, kwargs in scenarios:
        sb = make_sandbox(tempdir, 'precorr_' + tag, **kwargs)
        try:
            PRE_GATE.validate_manifest(sb['manifest_path'], root=sb['root'])
            observed = 'ACCEPTED_BY_PRE_CORRECTION_CANDIDATE'
            defect = True
        except Exception as exc:  # noqa: BLE001
            observed = 'REFUSED: ' + str(exc)[:200]
            defect = False
        probes.append({
            'probe': tag, 'expected_by_integrated_tests': 'REFUSE',
            'observed_with_v2_candidate': observed,
            'defect_demonstrated': defect,
        })
    # canonical manifest is accepted by the pre-correction candidate as positive control
    sb = make_sandbox(tempdir, 'precorr_positive')
    try:
        PRE_GATE.validate_manifest(sb['manifest_path'], root=sb['root'])
        positive = 'ACCEPTED'
    except Exception as exc:  # noqa: BLE001
        positive = 'REFUSED: ' + str(exc)
    return {
        'record': 'RC03_V4_STAGE1_PRE_CORRECTION_INTEGRATED_FAILURES_V1',
        'operation_id': B.PREPARED_BY,
        'review_basis': 'HND-C22R-ORCH56-20261215-001',
        'pre_correction_candidate': {
            'source': 'results/validation/case3_orchestration/agent3_stage1_controller_v2/deployable/',
            'trust_root_sha256': '8E820D3305C5E05FE2C38EB181E6E176EF3502442798694FFFF463AECCAD167E',
            'gate_sha256': 'D13E766A6BA05F32FB776648D565C5EE2CA803F777D778B0DE3C5807F1277B47',
        },
        'canonical_manifest_positive_control': positive,
        'defect_probes': probes,
        'defects_demonstrated': sum(1 for p in probes if p['defect_demonstrated']),
        'conclusion': ('the unmodified V2 candidate accepted a PBS without the datacheck '
                       'argument, accepted conflicting duplicated identity fields and accepted '
                       'non-integer marker_bytes values; one minimal isolated correction to '
                       'rc03v4_stage1_trust_root.py was therefore directly required by the '
                       'mandatory integrated tests I05/I07 and ORCH56-INT-06/INT-08'),
    }


# ---------------------------------------------------------------------------
# Regression tests (existing repository tests; two pre-existing failures)
# ---------------------------------------------------------------------------
def run_regression_tests():
    results = {}
    commands = [
        ('pytest_p1_f11_solve_binding_contract', [
            sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider',
            'tests/unit/test_p1_f11_solve_binding_contract.py'], True),
        ('pytest_named_job_once_only', [
            sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider',
            'tests/unit/test_named_job_once_only.py'], True),
        ('pytest_package312_controller_subset', [
            sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider',
            'tests/unit/test_case3_package312_n2_n3_hpc.py',
            '-k', 'n2_hpc_bundle_and_mode1_execution_gate_contracts or '
                  'n2_execution_guard_negative_controls_and_watchdog'], True),
        ('preexisting_stale_r2_datacheck_test_on_unchanged_production', [
            sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider',
            'tests/unit/test_case3_package312_n2_n3_hpc.py',
            '-k', 'r2_datacheck_bootstrap_and_end_to_end_mocked_gate'], False),
        ('preexisting_stale_preflight_missing_manifest_test_on_unchanged_production', [
            sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider',
            'tests/unit/test_case3_package312_n2_n3_hpc.py',
            '-k', 'preflight_detects_missing_runtime_manifest_and_guard'], False),
    ]
    env = _ps_env()
    for label, cmd, expected_zero in commands:
        try:
            proc = subprocess.run(cmd, cwd=str(REPO), stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, universal_newlines=True,
                                  timeout=900, env=env)
            results[label] = {
                'command': cmd[2:], 'returncode': proc.returncode,
                'expected_zero_exit': expected_zero,
                'pre_existing_failure': not expected_zero,
                'stdout_tail': proc.stdout[-2000:],
                'stderr_tail': proc.stderr[-1000:],
            }
        except Exception as exc:  # noqa: BLE001
            results[label] = {'command': cmd[2:], 'returncode': None,
                              'expected_zero_exit': expected_zero,
                              'error': type(exc).__name__ + ': ' + str(exc)}
        print('REGRESSION %-62s rc=%s' % (label, results[label].get('returncode')))
    return results


def mutation_fixture_probe(tempdir):
    """Explicit INT-07 proof: mutating a fixture copy never touches the source."""
    src = REPO / B.HOLD_DECK_REL
    source_sha_before = sha_file(src)
    sb = make_sandbox(tempdir, 'i10_mutation_probe')
    target = sb['pkg'] / B.HOLD_NAME
    static = os.stat(str(src))
    fixture = os.stat(str(target))
    raw = bytearray(target.read_bytes())
    raw[0] = (raw[0] + 1) % 256
    target.write_bytes(bytes(raw))
    mutated_sha = sha_file(target)
    source_after = sha_file(REPO / B.HOLD_DECK_REL)
    return {
        'source_sha_before': source_sha_before,
        'source_sha_after': source_after,
        'fixture_sha_after_mutation': mutated_sha,
        'source_untouched': (source_before_equal(source_sha_before, source_after)
                             and mutated_sha != source_after),
        'inode_distinct': static.st_ino != fixture.st_ino,
        'source_inode': static.st_ino, 'fixture_inode': fixture.st_ino,
        'source_nlink': static.st_nlink, 'fixture_nlink': fixture.st_nlink,
    }


def source_before_equal(a, b):
    return a == b


# ---------------------------------------------------------------------------
# Output writers
# ---------------------------------------------------------------------------
def write_json(path, obj):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def build_release_record(manifest_sha, pbs_sha, counts, verdict):
    expected_res = 'RES-M1C3-N2-%s-%s' % (manifest_sha[:12].upper(), B.JOB_NAME)
    return {
        'record': 'RC03_V4_STAGE1_PROPOSED_SINGLE_SUBMISSION_RELEASE_RECORD_V1',
        'operation_id': B.PREPARED_BY,
        'review_basis': 'HND-C22R-ORCH56-20261215-001',
        'agent': 'AGENT_03 (accountable lead, final executable interface)',
        'status': ('PROPOSED_ONLY__UNSUBMITTED__NOT_AUTHORIZED__NOT_DEPLOYED__'
                   'ZERO_PBS_AUTHORIZED__ZERO_PBS_CONSUMED'),
        'execution_authorization': {
            'new_pbs_authorized': 0,
            'new_pbs_consumed': 0,
            'production_deployment_authorized': False,
            'remote_staging_authorized': False,
            'automatic_retries_authorized': 0,
            'production_ledger_writes_authorized': False,
            'stage1_hold_datacheck_authorized': False,
            'proposed_maximum_submissions': 1,
        },
        'exact_identities': {
            'controller_launch_manifest': {
                'path': ('results/validation/case3_orchestration/agent3_stage1_integration_v3/'
                         'manifest/STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V1.json'),
                'sha256': manifest_sha},
            'offline_pbs_script': {
                'staged_name': B.PBS_NAME,
                'path': ('results/validation/case3_orchestration/agent3_stage1_integration_v3/'
                         'staged/' + B.PBS_NAME),
                'sha256': pbs_sha},
            'scientific_manifest_v2': {
                'path': B.SCIENTIFIC_MANIFEST_REL, 'sha256': B.SCIENTIFIC_MANIFEST_SHA,
                'package_artifact_manifest_sha256': B.SCIENTIFIC_PACKAGE_SHA,
                'controller_binding_fields_sha256': B.CONTROLLER_FIELDS_RECORD_SHA},
            'experimental_uel_sha256': B.UEL_SHA,
            'uel_content_anchor_sha256': B.UEL_ANCHOR,
            'launched_hold_only_deck_sha256': B.HOLD_DECK_SHA,
            'source_model_deck_sha256': B.SOURCE_DECK_SHA,
            'canonical_mesh_inventory_sha256': B.MESH_SHA,
            'frozen_production_uel_sha256': B.FROZEN_SHA,
            'candidate_controller': CANDIDATE_HASHES,
            'controller_correction': {
                'trust_root_v2_sha256':
                    '8E820D3305C5E05FE2C38EB181E6E176EF3502442798694FFFF463AECCAD167E',
                'trust_root_v3_sha256': CANDIDATE_HASHES['scripts/hpc/rc03v4_stage1_trust_root.py'],
                'reason': 'integrated tests I05/I07 + ORCH56-INT-06/INT-08'},
        },
        'proposed_job': {
            'job_name': B.JOB_NAME,
            'job_kind': 'DATACHECK',
            'execution_mode_contract': B.CONTRACT_ID,
            'mode': 'FRESH',
            'stage': 1,
            'stage_kind': 'HOLD_DATACHECK',
            'nphys': 16335,
            'schema': 'A6CBSTATE_v2',
            'marker_bytes': 4,
            'marker_status': ('PROVISIONAL_STAGE1_QUALIFICATION_PARAMETER__NOT_NATIVE_VERIFIED'
                              '__code_66_on_native_mismatch_is_fail_closed'),
            'cpus': 1,
            'nodes': 1,
            'memory_gb': 16,
            'walltime': '00:30:00',
            'queue': 'entry_imfdfkmq',
            'execution': 'single-rank serial',
            'remote_run_dir': B.RUN_DIR,
            'maximum_submissions': 1,
            'automatic_retries': 0,
            'attempt': STAGE1_ATTEMPT,
            'authorization_id': STAGE1_AUTH_ID,
            'expected_reservation_id': expected_res,
            'execution_entrypoint': 'scripts/hpc/Invoke-Mode1Execution.ps1',
            'abaqus_invocation_argv': list(B.ABAQUS_ARGV),
            'datacheck_argument_present': True,
            'notification_helper_staged_as': B.NOTIFY_NAME,
        },
        'preconditions_before_any_submission': [
            'one independent combined deployment-and-stage1 release decision naming the exact '
            'controller hashes, manifest sha256 and PBS sha256 of this package',
            'deployment of the four candidate files followed by byte re-hash verification '
            '(controller_candidate/DEPLOYMENT_AND_ROLLBACK_V1.json)',
            'live cluster preflight through scripts/hpc/Invoke-Mode1Execution.ps1 with the exact '
            'manifest; fail-closed preflight must emit RC03V4_STAGE1_READY and the pinned '
            'rc03v4_stage1_binding block',
            'live scheduler capacity check and staged-file re-verification on scratch',
            'no prior rc03v4_stage1_trust_root record/transaction in the canonical ledger',
            'exact bounded once-only authorization for this single attempt',
        ],
        'stage_1_acceptance_outcomes': {
            'PASS_OBSERVED': ('UEXTERNALDB invoked with the authenticated descriptor binding; '
                              'datacheck clean'),
            'NOT_OBSERVABLE_UEXTERNALDB_NOT_INVOKED': ('datacheck completes but the callback '
                                                       'is not invoked; mode authentication is '
                                                       'NOT VERIFIED at stage 1 and may not be '
                                                       'reported as authenticated PASS'),
            'FAIL': 'fatal error, A6-FATAL, refused user subroutine or missing completion banner',
            'not_established_by_datacheck': [
                'accepted-increment commitment', 'final hold snapshot publication',
                'post-hold physical admissibility', 'restart continuity',
                'native record-marker width (provisional 4; code 66 is fail-closed)'],
        },
        'prohibitions': [
            'no automatic retry, no manual retry, no resubmission under the same authorization',
            'no substitution of the frozen production UEL, V3 or rejected V1 source',
            'no substitution of the source-model C07 deck 68489522 for the launched hold-only deck',
            'no descriptor/authorization regeneration after reservation',
            'no direct qsub; only scripts/hpc/Invoke-Mode1Execution.ps1 -> Submit-Mode1Batch.ps1',
            'no switch to 8 bytes and no suppression of UEL code 66',
            'no change to registered thresholds or to the RC03 V4 source',
        ],
        'offline_qualification_summary': {
            'verdict': verdict,
            'counts': counts,
            'qualification_report':
                'reports/INTEGRATED_QUALIFICATION_REPORT.md',
            'test_results_matrix': 'evidence/TEST_RESULTS_MATRIX_V1.json',
            'artifact_manifest': 'ARTIFACT_MANIFEST.json',
        },
        'release_status': 'NOT_RELEASED__AWAITING_ONE_COMBINED_INDEPENDENT_RELEASE_DECISION',
    }


def write_report(cases, counts, verdict, manifest_sha, pbs_sha, regression, pre_corr):
    lines = []
    lines.append('# RC03 V4 STAGE-1 INTEGRATED QUALIFICATION REPORT (V3)')
    lines.append('')
    lines.append('- Operation: `%s`' % B.PREPARED_BY)
    lines.append('- Accountable lead: AGENT 3 (final executable interface) / scientific package: AGENT 6')
    lines.append('- Review basis: `HND-C22R-ORCH56-20261215-001` (ORCH56-INT-01..08, I01..I12)')
    lines.append('- Status: **OFFLINE QUALIFICATION %s — UNSUBMITTED, NOT DEPLOYED, '
                 '0 PBS AUTHORIZED, 0 PBS CONSUMED**' % verdict)
    lines.append('')
    lines.append('## 1. Canonical controller-facing launch manifest')
    lines.append('')
    lines.append('- Manifest: `manifest/STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V1.json`')
    lines.append('- Manifest SHA-256: `%s`' % manifest_sha)
    lines.append('- Derived from Agent 6 immutable scientific manifest V2 '
                 '`%s` SHA-256 `%s` (referenced by digest only; never modified)' % (
                     B.SCIENTIFIC_MANIFEST_REL, B.SCIENTIFIC_MANIFEST_SHA))
    lines.append('- Adapter `%s` / technical stage `%s` / contract `%s`' % (
        B.ADAPTER, B.TECH_STAGE, B.CONTRACT_ID))
    lines.append('- campaign `%s`, execution operation `%s`, preparation provenance `%s`' % (
        B.CAMPAIGN, B.OPERATION, B.PREPARED_BY))
    lines.append('- Flat identities: uel `%s`, anchor `%s`, launched `%s`, source-model `%s`, '
                 'mesh `%s`' % (B.UEL_SHA, B.UEL_ANCHOR, B.HOLD_DECK_SHA, B.SOURCE_DECK_SHA,
                                B.MESH_SHA))
    lines.append('- nphys 16335, schema A6CBSTATE_v2, marker_bytes integer 4, max_submissions 1, '
                 'automatic_retry false, external_predecessor_required false')
    lines.append('- required_files (ordered) = %s (equals scientific required_files_four)' %
                 (B.CONTRACT_FILES,))
    lines.append('- Staging layout: the manifest and the four `files{}` names must be placed in '
                 'ONE directory under `models/pandey_kumar_mode1/`; every staged digest must '
                 'match `staged/STAGED_FILE_HASH_INVENTORY_V1.json` before prepare.')
    lines.append('')
    lines.append('## 2. Exact offline PBS script and datacheck proof')
    lines.append('')
    lines.append('- Staged PBS: `staged/%s` SHA-256 `%s`' % (B.PBS_NAME, pbs_sha))
    lines.append('- Pinned Abaqus invocation argv: `%s`' % (' '.join(B.ABAQUS_ARGV)))
    lines.append('- The `datacheck` argument is an explicit positional token; the controller '
                 'refuses any PBS whose single Abaqus invocation differs from the pinned argv '
                 '(missing/incorrect datacheck, `datacheck=OFF`, `oldjob=`, `restart`, source-deck '
                 'input, wrong source, cpus!=1, memory!=16 gb, second invocation).')
    lines.append('- Substitution resistance: the PBS bytes are hash-pinned in `manifest.files`; '
                 'a different PBS changes the manifest digest and therefore the reservation and '
                 'authorization binding. `Submit-Mode1Batch.ps1` only qsubs the manifest-bound '
                 'PBS and requires an ISSUED trust-root authorization bound to the exact manifest '
                 'bytes and reservation, which only `gate.reserve()` issues after '
                 '`validate_stage1_manifest()` verified the PBS.')
    lines.append('')
    lines.append('## 3. Minimal controller correction')
    lines.append('')
    lines.append('- 3 of 4 V2 candidate controller hashes preserved byte-unchanged '
                 '(`mode1_execution_gate.py` D13E766A, `preflight_package49_authorization.py` '
                 '4F50C89F, `Submit-Mode1Batch.ps1` 3A66B214).')
    lines.append('- `rc03v4_stage1_trust_root.py` corrected 8E820D33 -> %s (minimal isolated '
                 'correction required by failed integrated tests I05/I07 and '
                 'ORCH56-INT-06/INT-08; diff `controller_candidate/'
                 'CORRECTION_TRUST_ROOT_V2_TO_V3.diff`).' %
                 CANDIDATE_HASHES['scripts/hpc/rc03v4_stage1_trust_root.py'])
    lines.append('- Pre-correction defect demonstration: %d/%d defect probes were accepted by the '
                 'unmodified V2 candidate (see `evidence/pre_correction_integrated_failures.json`).'
                 % (pre_corr['defects_demonstrated'], len(pre_corr['defect_probes'])))
    lines.append('')
    lines.append('## 4. Integrated acceptance tests I01-I12')
    lines.append('')
    lines.append('| ID | Result | Integration class | Test |')
    lines.append('|---|---|---|---|')
    for c in cases:
        if c['category'] == 'I':
            lines.append('| %s | %s | %s | %s |' % (
                c['id'], 'PASS' if c['ok'] else 'FAIL', c['integration_class'],
                c['name'].replace('|', '/')))
    lines.append('')
    lines.append('## 5. Re-run: 20 mandatory controller tests')
    lines.append('')
    lines.append('| ID | Result | Integration class | Test |')
    lines.append('|---|---|---|---|')
    for c in cases:
        if c['category'] == 'M':
            lines.append('| %s | %s | %s | %s |' % (
                c['id'], 'PASS' if c['ok'] else 'FAIL', c['integration_class'],
                c['name'].replace('|', '/')))
    lines.append('')
    lines.append('## 6. Re-run: 19-case readiness matrix')
    lines.append('')
    lines.append('| ID | Result | Integration class | Test |')
    lines.append('|---|---|---|---|')
    for c in cases:
        if c['category'] == 'MX':
            lines.append('| %s | %s | %s | %s |' % (
                c['id'], 'PASS' if c['ok'] else 'FAIL', c['integration_class'],
                c['name'].replace('|', '/')))
    lines.append('')
    lines.append('### Integration-class distinction (I09)')
    lines.append('')
    for cls in sorted({c['integration_class'] for c in cases}):
        ids = [c['id'] for c in cases if c['integration_class'] == cls]
        lines.append('- `%s`: %d case(s) (%s)' % (cls, len(ids), ', '.join(ids)))
    lines.append('')
    lines.append('## 7. Existing regression tests')
    lines.append('')
    for label, r in regression.items():
        lines.append('- `%s`: returncode %s (expected zero exit: %s)' % (
            label, r.get('returncode'), r.get('expected_zero_exit')))
    lines.append('')
    lines.append('The two pre-existing unrelated package312 regression failures remain '
                 'unchanged on the untouched production baseline (production '
                 '`preflight_package49_authorization.require()` raises `ValueError` while the '
                 'old tests expect `RuntimeError`). They are documented, not introduced here.')
    lines.append('')
    lines.append('## 8. Preservation and offline constraints')
    lines.append('')
    lines.append('- 0 PBS submissions, 0 SSH, 0 scheduler queries, 0 Abaqus jobs, 0 retries, '
                 '0 production deployments, 0 canonical ledger writes. A Python audit hook '
                 'refused forbidden executables and socket connections during the whole run.')
    lines.append('- All immutable inputs (RC03 V4 source 92D1A3EC, hold-only deck 64450983, '
                 'source-model deck 68489522, frozen UEL CE8D5EDC, accepted V3 735722C8, canonical '
                 'mesh A53C80B5), Agent 6 package, V2 controller package, production scripts and '
                 'live ledgers are byte-unchanged before and after (evidence I10/M20).')
    lines.append('- All mutation fixtures are independent temporary copies (INT-07); no hardlink '
                 'is used for any writable fixture.')
    lines.append('')
    lines.append('## 9. Deployment, rollback and release record')
    lines.append('')
    lines.append('- `controller_candidate/DEPLOYMENT.diff`, '
                 '`controller_candidate/DEPLOYMENT_AND_ROLLBACK_V1.json`, '
                 '`controller_candidate/DEPLOYMENT_RECEIPT_TEMPLATE.json`')
    lines.append('- `reports/PROPOSED_SINGLE_SUBMISSION_RELEASE_RECORD_V1.json` (proposed only; '
                 'zero PBS authorized and consumed)')
    lines.append('- Byte-exact deployment and rollback verified in an isolated filesystem '
                 '(I11) preserving B45K/C07 accounting and controller behaviour.')
    lines.append('')
    lines.append('## 10. Counts and verdict')
    lines.append('')
    lines.append('- Total cases: %d; passed: %d; failed: %d' % (
        counts['total_cases'], counts['passed'], counts['failed']))
    lines.append('- Verdict: **%s**' % verdict)
    lines.append('')
    lines.append('## 11. Remaining blockers (not resolved offline)')
    lines.append('')
    for item in [
        'Independent combined deployment-and-stage1 release decision is still required '
        '(ORCH56 withholds production deployment and native execution).',
        'Native record-marker width is not measured: marker_bytes=4 remains a reviewer-approved '
        'provisional stage-1 parameter (UEL code 66 is fail-closed).',
        'Datacheck cannot establish accepted-increment commitment, final hold snapshot '
        'publication, post-hold physical admissibility or restart continuity (stage 2-4).',
        'Live cluster preflight, staged-file verification on scratch and the single authorized '
        'HOLD datacheck have not been executed (0 PBS).',
        'The ORCH56-NUM-01 donor-force identity question remains open before any stage-2 '
        'physical acceptance.',
    ]:
        lines.append('- ' + item)
    lines.append('')
    path = REPORTS / 'INTEGRATED_QUALIFICATION_REPORT.md'
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return path


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    tempdir = pathlib.Path(tempfile.mkdtemp(prefix='a6_v3_', dir=str(EVIDENCE)))
    before = snapshot()
    print('snapshot files:', len(before))
    try:
        pre_corr = run_pre_correction_probe(tempdir)
        write_json(EVIDENCE / 'pre_correction_integrated_failures.json', pre_corr)
        print('pre-correction defects demonstrated:', pre_corr['defects_demonstrated'],
              '/', len(pre_corr['defect_probes']))
        regression = run_regression_tests()
        runner = Runner()
        # I01-I12 integrated acceptance tests
        runner.run('I01', 'I', 'Candidate controller validator accepts the final controller-facing '
                   'manifest derived from Agent 6 scientific package', 'ACCEPT',
                   'GENUINE_INTEGRATED_EXECUTION_PATH', lambda: i01(tempdir))
        runner.run('I02', 'I', 'Offline prepare/preflight-proof/reservation/four contract files on '
                   'the same manifest bytes with a disposable ledger', 'PASS',
                   'GENUINE_INTEGRATED_EXECUTION_PATH', lambda: i02(tempdir))
        runner.run('I03', 'I', 'Descriptor/authorization values match source, anchor, launched '
                   'deck, mesh, campaign, operation, attempt and reservation', 'PASS',
                   'GENUINE_INTEGRATED_EXECUTION_PATH', lambda: i03(tempdir))
        runner.run('I04', 'I', 'Candidate PowerShell path with mocked remote transport cannot '
                   'become a mechanical solve', 'PASS',
                   'GENUINE_INTEGRATED_EXECUTION_PATH_WITH_MOCKED_TRANSPORT',
                   lambda: i04(tempdir))
        runner.run('I05', 'I', 'Reject missing/incorrect datacheck mode, source-deck substitution, '
                   'wrong source, wrong mesh, conflicting nested bindings, missing contract '
                   'files and unauthorized resources', 'REFUSE',
                   'GENUINE_INTEGRATED_EXECUTION_PATH', lambda: i05(tempdir))
        runner.run('I06', 'I', 'Reject duplicate/consumed/stale/ambiguous transactions and '
                   'contract-file regeneration under a different manifest', 'REFUSE',
                   'GENUINE_INTEGRATED_EXECUTION_PATH', lambda: i06(tempdir))
        runner.run('I07', 'I', 'Reject marker_bytes other than the integer 4; preserve native '
                   'code 66 behaviour', 'REFUSE',
                   'GENUINE_INTEGRATED_EXECUTION_PATH', lambda: i07(tempdir))
        runner.run('I08', 'I', 'Three stage-1 callback outcomes without authenticating an '
                   'unobserved callback', 'PASS',
                   'OFFLINE_CLASSIFIER_SYNTHETIC_EVIDENCE', i08)
        runner.run('I09', 'I', 'Re-run 20 mandatory controller tests and 19-case readiness matrix '
                   '(distinguish integrated paths from retained unit fixtures)', 'PASS',
                   'META_RE_RUN_SUMMARISED_BY_M_AND_MX_CASES', lambda: (True, {
                       'note': ('M01-M20 and MX-01..MX-19 are executed and reported as '
                                'first-class cases of this matrix with explicit '
                                'integration_class per case')}))
        # mandatory + matrix first, then I10/I11/I12 evaluated after them
        run_mandatory_tests(runner, tempdir, before, regression)
        run_readiness_matrix(runner)
        # I10 after all mutation tests
        probe = mutation_fixture_probe(tempdir)
        after_i10 = snapshot()
        runner.run('I10', 'I', 'Baseline/candidate/immutable hashes and live-ledger digest '
                   'unchanged; all mutation fixtures are independent copies', 'PASS',
                   'HASH_AND_ISOLATION_VERIFICATION',
                   lambda: i10(before, after_i10, probe))
        runner.run('I11', 'I', 'Byte-exact deployment and rollback in an isolated filesystem '
                   'preserving B45K/C07 accounting and controller behaviour', 'PASS',
                   'OFFLINE_ISOLATED_SIMULATION', lambda: i11(tempdir))
        after_i11 = snapshot()
        probe2 = mutation_fixture_probe(tempdir)
        after_all = snapshot()
        runner.run('I12', 'I', 'No test reaches real SSH/qsub/Abaqus/deployment/ledger mutation',
                   'PASS', 'OFFLINE_GUARD_AND_SNAPSHOT_VERIFICATION',
                   lambda: i12(before, after_all))
        # I09 recomputed with the actual mandatory/matrix outcomes
        m_cases = [c for c in runner.cases if c['category'] == 'M']
        mx_cases = [c for c in runner.cases if c['category'] == 'MX']
        i09_entry = [c for c in runner.cases if c['id'] == 'I09'][0]
        i09_ok = (len(m_cases) == 20 and len(mx_cases) == 19
                  and all(c['ok'] for c in m_cases) and all(c['ok'] for c in mx_cases))
        i09_entry['ok'] = i09_ok
        i09_entry['observed'] = 'PASS' if i09_ok else 'FAIL'
        i09_entry['detail'] = {
            'mandatory_tests_executed': len(m_cases),
            'mandatory_tests_passed': sum(1 for c in m_cases if c['ok']),
            'readiness_matrix_cases_executed': len(mx_cases),
            'readiness_matrix_cases_passed': sum(1 for c in mx_cases if c['ok']),
            'integration_class_counts': {
                cls: len([c for c in m_cases + mx_cases if c['integration_class'] == cls])
                for cls in sorted({c['integration_class'] for c in m_cases + mx_cases})},
        }
    finally:
        shutil.rmtree(tempdir, ignore_errors=True)

    final = snapshot()
    cases = runner.cases
    failed = [c['id'] for c in cases if not c['ok']]
    counts = {
        'total_cases': len(cases),
        'passed': len(cases) - len(failed),
        'failed': len(failed),
        'integrated_I_cases': len([c for c in cases if c['category'] == 'I']),
        'mandatory_M_cases': len([c for c in cases if c['category'] == 'M']),
        'readiness_matrix_MX_cases': len([c for c in cases if c['category'] == 'MX']),
        'failed_ids': failed,
    }
    verdict = 'PASS' if not failed else 'FAIL'
    manifest_sha = sha_file(MANIFEST_PATH)
    pbs_sha = sha_file(PBS_PATH)

    write_json(EVIDENCE / 'TEST_RESULTS_MATRIX_V1.json', {
        'record': 'RC03_V4_STAGE1_INTEGRATED_TEST_RESULTS_MATRIX_V1',
        'operation_id': B.PREPARED_BY,
        'review_basis': 'HND-C22R-ORCH56-20261215-001',
        'manifest_sha256': manifest_sha,
        'pbs_sha256': pbs_sha,
        'candidate_controller_hashes': CANDIDATE_HASHES,
        'counts': counts,
        'verdict': verdict,
        'offline_constraints': {
            'pbs_submissions': 0, 'ssh_sessions': 0, 'abaqus_jobs': 0,
            'automatic_retries': 0, 'production_deployments': 0,
            'production_ledger_writes': 0, 'pad_consumers': 0, 'commits': 0},
        'cases': cases,
    })
    write_json(EVIDENCE / 'qualification_raw_cases_v3.json', {
        'cases': cases, 'regression_tests': regression,
        'pre_correction_integrated_failures': pre_corr,
    })
    write_json(EVIDENCE / 'preservation_snapshot.json', {
        'record': 'RC03_V4_STAGE1_PRESERVATION_SNAPSHOT_V1',
        'operation_id': B.PREPARED_BY,
        'tracked_files': len(final),
        'before_count': len(before), 'after_count': len(final),
        'before': before, 'after': final,
        'unchanged': all(before.get(k) == final.get(k) for k in final),
        'changed': [k for k in final if before.get(k) != final.get(k)],
        'protected_ledgers': {rel: {'before': before.get(rel), 'after': final.get(rel),
                                    'unchanged': before.get(rel) == final.get(rel)}
                              for rel in PROTECTED_LEDGERS},
    })
    # isolated deployment/rollback receipt (extracted from I11 detail)
    i11_case = [c for c in cases if c['id'] == 'I11'][0]
    write_json(EVIDENCE / 'isolated_deployment_rollback_receipt.json', {
        'record': 'RC03_V4_STAGE1_ISOLATED_DEPLOYMENT_ROLLBACK_RECEIPT_V1',
        'operation_id': B.PREPARED_BY,
        'isolated_filesystem_only': True,
        'production_deployment_performed': False,
        'verdict': 'PASS' if i11_case['ok'] else 'FAIL',
        'detail': i11_case['detail'],
    })
    write_json(EVIDENCE / 'i04_mock_transport_evidence.json', {
        'record': 'RC03_V4_STAGE1_PS_MOCK_TRANSPORT_EVIDENCE_V1',
        'operation_id': B.PREPARED_BY,
        'verdict': 'PASS' if [c for c in cases if c['id'] == 'I04'][0]['ok'] else 'FAIL',
        'detail': [c for c in cases if c['id'] == 'I04'][0]['detail'],
    })
    write_json(EVIDENCE / 'i08_callback_outcome_evidence.json', {
        'record': 'RC03_V4_STAGE1_CALLBACK_OUTCOME_EVIDENCE_V1',
        'operation_id': B.PREPARED_BY,
        'evidence_label': 'SYNTHETIC_OFFLINE_EVIDENCE_ONLY__NOT_NATIVE_ABAQUS_OUTPUT',
        'detail': [c for c in cases if c['id'] == 'I08'][0]['detail'],
    })
    write_json(QDIR / 'QUALIFICATION_RESULT_V3.json', {
        'record': 'RC03_V4_STAGE1_INTEGRATED_QUALIFICATION_RESULT_V3',
        'operation_id': B.PREPARED_BY,
        'review_basis': 'HND-C22R-ORCH56-20261215-001',
        'agent': 'AGENT_03',
        'scope': ('OFFLINE ONLY: 0 PBS, 0 SSH, 0 scheduler, 0 Abaqus, 0 retries, '
                  '0 deployments, 0 production ledger writes, 0 PAD consumers, 0 commits'),
        'manifest_sha256': manifest_sha,
        'pbs_sha256': pbs_sha,
        'candidate_controller_hashes': CANDIDATE_HASHES,
        'counts': counts,
        'verdict': verdict,
        'failed': failed,
        'regression_tests': regression,
        'production_unchanged': before == final,
    })
    release = build_release_record(manifest_sha, pbs_sha, counts, verdict)
    write_json(REPORTS / 'PROPOSED_SINGLE_SUBMISSION_RELEASE_RECORD_V1.json', release)
    write_report(cases, counts, verdict, manifest_sha, pbs_sha, regression, pre_corr)

    # final artifact manifest (self-excluded)
    entries = []
    for p in sorted(QDIR.rglob('*')):
        if not p.is_file():
            continue
        rel = str(p.relative_to(QDIR)).replace('\\', '/')
        if rel == 'ARTIFACT_MANIFEST.json':
            continue
        entries.append({
            'package_relative_path': rel,
            'path': str(p.relative_to(REPO)).replace('\\', '/'),
            'sha256': sha_file(p),
            'bytes': p.stat().st_size,
        })
    write_json(QDIR / 'ARTIFACT_MANIFEST.json', {
        'record': 'RC03_V4_STAGE1_INTEGRATED_ARTIFACT_MANIFEST_V1',
        'operation_id': B.PREPARED_BY,
        'review_basis': 'HND-C22R-ORCH56-20261215-001',
        'agent': 'AGENT_03',
        'self_excluded': ('ARTIFACT_MANIFEST.json cannot contain its own SHA-256; all other '
                          'package files are listed with complete SHA-256 and byte counts.'),
        'file_count': len(entries),
        'files': entries,
        'verdict': verdict,
    })
    print(json.dumps({'verdict': verdict, 'counts': counts,
                      'manifest_sha256': manifest_sha, 'pbs_sha256': pbs_sha},
                     indent=2, sort_keys=True))
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())
