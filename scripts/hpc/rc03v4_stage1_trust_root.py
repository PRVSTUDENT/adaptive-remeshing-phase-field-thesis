#!/usr/bin/env python
"""RC03 V4 stage-1 exact experimental qualification adapter and trust root.

ISOLATED CANDIDATE (offline operation
A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V2).
This module is NOT deployed to scripts/hpc.  It is the proposed extension of
the existing qualified controller architecture (`scripts/hpc/mode1_execution_gate.py`)
and reuses its once-only ledger file (`project_coordination/MODE1_EXECUTION_LEDGER.json`)
through a single new section `rc03v4_stage1_trust_root`; no competing ledger
file is created.

Scope (fail-closed, exact pins):
  * adapter             mode1-rc03v4-stage1-qualification-v1
  * technical_stage     RC03_V4_STAGE1_HOLD_DATACHECK
  * stage               ONLY 1 (HOLD datacheck); stages 2/3/4 are refused
  * source UEL          92D1A3EC... (content anchor 05301E72...)
  * launched deck       64450983... (the hold-only deck; source C07 deck
                        68489522... is recorded as lineage and refused as a
                        launch input)
  * canonical mesh      A53C80B5...
  * nphys 16335, schema A6CBSTATE_v2, marker_bytes 4
  * resources           1 CPU, 16 GB, 00:30:00, entry_imfdfkmq, serial only
  * no predecessor      stage 1 is FRESH; any predecessor requirement refused

The trust root is the controller's own issuance/receipt record.  Its digest is
supplied out-of-band by the reviewer/coordinator; the bundle under test never
supplies its own root.  Offline fixture receipts are explicitly NOT native
predecessor receipts.
"""
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# Pinned reviewed identities (recomputed from immutable repository bytes)
# ---------------------------------------------------------------------------
RC03V4_STAGE1_ADAPTER = 'mode1-rc03v4-stage1-qualification-v1'
RC03V4_STAGE1_TECHNICAL_STAGE = 'RC03_V4_STAGE1_HOLD_DATACHECK'
RC03V4_STAGE1_CONTRACT_ID = 'RC03_V4_STAGE1_EXACT_BINDING_V1'

UEL_SHA = '92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F'
UEL_ANCHOR = '05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA'
FROZEN_SHA = 'CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6'
V3_SHA = '735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1'
V1_SHA = 'C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D'
SOURCE_DECK_SHA = '684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366'
HOLD_DECK_SHA = '64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E'
MESH_INVENTORY_SHA = 'A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97'

CAMPAIGN = 'C3_C07_HOLD_GATE_QUALIFICATION_V1'
OPERATION = 'A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4'
NPHYS = 16335
SCHEMA = 'A6CBSTATE_v2'
MARKER_BYTES = 4

STAGE_JOB = {
    1: 'c3_c07q_a1_s1_hold_dc',
    2: 'c3_c07q_a1_s2_hold_solve',
    3: 'c3_c07q_a1_s3_fwd_dc',
    4: 'c3_c07q_a1_s4_fwd_solve',
}
STAGE_MANIFEST_SHA = {
    1: '92C1B3596AEBE2711DD43346B8B5CA1E055826EDD65491BEE4D35D70F7D5BB9E',
    2: 'FE5788E522486CE1DEAF9DF6A8965B7CA84372C43773838F42F54B510DC4A5E6',
    3: 'F4E579F8AB7AD6411E8DE9F52E11A1FE2A53CC3C39D80CBD78F843BD45440A1F',
    4: 'C750EF96BACF2B9C7C6800664A577E81288AEED107FC8D38B4B549C48C0F1C3E',
}
STAGE_REQUIRES = {1: [], 2: [1], 3: [2], 4: [3]}
RESTART_STAGES = (3, 4)

# Fixed once-only stage-1 attempt identity (maximum_submissions = 1).
STAGE1_ATTEMPT = 'A6Q-V4-ATTEMPT-0001'
STAGE1_AUTH_ID = 'A6Q-V4-AUTHORIZATION-0001'
STAGE1_AUTH_ALLOWANCE = 'RC03V4_STAGE1_SINGLE_ATTEMPT_ALLOWANCE'

RC03V4_R3_STAGE1_CONTRACT_ID = 'RC03_V4_R3_STAGE1_EXACT_BINDING_V1'
RC03V4_R3_UEL_SHA = '83AB2F60CE8F2713CE54F1CB2FE919B356BA72BCCC89FFBE0771DDF804665AB5'
RC03V4_R3_UEL_ANCHOR = '13EF641127EF45E401139D7514DBA0EFE26F82B6ED63FF657532FD194BF6FC36'
RC03V4_R3_OPERATION = 'A6_RC03_V4_R3_TRISTATE_STAGE1_DC'
RC03V4_R3_STAGE_JOB = 'c3_c07q_a1_s1_hold_dc_r3'
RC03V4_R3_ATTEMPT = 'A6Q-V4-ATTEMPT-R3-0001'
RC03V4_R3_AUTH_ID = 'A6Q-V4-AUTHORIZATION-R3-0001'
RC03V4_R3_AUTH_ALLOWANCE = 'RC03V4_STAGE1_R3_CORRECTIVE_ATTEMPT_ALLOWANCE'
RC03V4_R3_PBS_SOURCE = 'f42_mixed_uel_restart_aware_rc03_v4_r3.for'
RC03V4_R3_MANIFEST_SHA = '5AF6E91C8D4AC76E2904BE4EA12737CCCC3F22CF71EE9220AEEB53334D0CAEBB'

STAGE1_PROFILES = {
    RC03V4_STAGE1_CONTRACT_ID: {
        'contract_id': RC03V4_STAGE1_CONTRACT_ID,
        'uel_sha256': UEL_SHA,
        'uel_anchor_sha256': UEL_ANCHOR,
        'operation': OPERATION,
        'stage_job': STAGE_JOB[1],
        'attempt': STAGE1_ATTEMPT,
        'auth_id': STAGE1_AUTH_ID,
        'allowance_id': STAGE1_AUTH_ALLOWANCE,
        'pbs_source': 'f42_mixed_uel_restart_aware_rc03_v4.for',
        'manifest_sha256': 'D13321FFDC47724E5715760B10DF168F45CD31ACAE2AAD89786075E64D17F049',
        'scoped_once_only': False,
    },
    RC03V4_R3_STAGE1_CONTRACT_ID: {
        'contract_id': RC03V4_R3_STAGE1_CONTRACT_ID,
        'uel_sha256': RC03V4_R3_UEL_SHA,
        'uel_anchor_sha256': RC03V4_R3_UEL_ANCHOR,
        'operation': RC03V4_R3_OPERATION,
        'stage_job': RC03V4_R3_STAGE_JOB,
        'attempt': RC03V4_R3_ATTEMPT,
        'auth_id': RC03V4_R3_AUTH_ID,
        'allowance_id': RC03V4_R3_AUTH_ALLOWANCE,
        'pbs_source': RC03V4_R3_PBS_SOURCE,
        'manifest_sha256': RC03V4_R3_MANIFEST_SHA,
        'scoped_once_only': True,
    },
}


# Exact stage-1 resource envelope (HND-C22R-ORCH55-20261215-001).
STAGE1_CPUS = 1
STAGE1_MEMORY_GB = 16
STAGE1_WALLTIME_HOURS = 0.5
STAGE1_WALLTIME_PBS = '00:30:00'
STAGE1_QUEUE = 'entry_imfdfkmq'
STAGE1_EXECUTION = 'single-rank serial'

# Four controller-written contract files (contract file set fixed at four).
CONTRACT_FILES = ['cb_exec_mode_v3.txt', 'cb_exec_mode_v3.sha256',
                  'cb_attempt_auth_v1.txt', 'cb_attempt_auth_v1.sha256']

# ---------------------------------------------------------------------------
# ORCH56 INTEGRATION CORRECTION (operation
# A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V3,
# HND-C22R-ORCH56-20261215-001 ORCH56-INT-06).
# Exact offline PBS contract for the single stage-1 HOLD datacheck.  The Abaqus
# invocation argv is pinned exactly and MUST carry the explicit `datacheck`
# argument on the pinned hold-only input and pinned RC03 V4 source with cpus=1
# and 16 gb memory.  A mechanical solve or a restart cannot be substituted by
# changing any argument: any deviation from the pinned argv is refused
# fail-closed before a reservation or contract-file emission can occur.
# ---------------------------------------------------------------------------
STAGE1_PBS_RUN_DIR = '/scratchtemp/pr21vyci/runs/mode1_a6_v4_stage1'
STAGE1_PBS_INPUT = 'PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp'
STAGE1_PBS_SOURCE = 'f42_mixed_uel_restart_aware_rc03_v4.for'
STAGE1_PBS_ABAQUS_ARGV = [
    'abaqus',
    'job=' + STAGE_JOB[1],
    'input=' + STAGE1_PBS_INPUT,
    'user=' + STAGE1_PBS_SOURCE,
    'cpus=1',
    'memory=16 gb',
    'datacheck',
    'interactive',
]
STAGE1_PBS_REQUIRED_LINES = [
    '#PBS -N ' + STAGE_JOB[1],
    '#PBS -q entry_imfdfkmq',
    '#PBS -l select=1:ncpus=1:mem=16gb',
    '#PBS -l walltime=00:30:00',
    '#PBS -r n',
    '#PBS -m abe',
    'set -euo pipefail',
    'cd "${RUN_DIR}"',
    'notification_load_config',
    'notification_install_terminal_trap',
    'notify_start',
    'module load gcc/11.4.0 intel/2024.2.0 abaqus/2023',
    'command -v ifort',
    HOLD_DECK_SHA.lower(),
    UEL_SHA.lower(),
]
STAGE1_PBS_FORBIDDEN_ARGV_TOKENS = (
    'restart', 'recover', 'continue', 'oldjob', 'convert', 'resume',
    'solve', 'datacheck=OFF', 'no_datacheck', 'oldjob=',
)
PREDECESSOR_FILES = ['cb_committed_state_v2.bin', 'cb_hold_receipt_v2.manifest']
PREDECESSOR_REQUIREMENT_KEY = 'external_predecessor_required'

# Explicit offline fixture marker tokens that may never satisfy a native
# predecessor receipt requirement (ORCH55-A6-03 / mandatory test 18).
OFFLINE_FIXTURE_RECEIPT_MARKERS = (
    'OFFLINE_FIXTURE', 'offline_fixture', 'FIXTURE_ONLY', 'SYNTHETIC_OFFLINE',
    'OFFLINE_REPRESENTATION_ONLY',
)

# Readiness contract names used by the generic bundle validator (19-case
# matrix parity with A6_V4_READINESS/a6_v4_trust_root_validator.py).
DESC_KEYS = ['magic', 'mode', 'job', 'pred', 'nphys', 'pred_dir', 'campaign',
             'operation', 'uel_sha256', 'uel_anchor_sha256', 'deck_sha256',
             'mesh_sha256', 'pred_reservation', 'hold_step', 'hold_inc',
             'snapshot_sha256', 'receipt_sha256', 'schema', 'marker_bytes',
             'attempt', 'auth_sha256', 'auth_digest_file']
AUTH_KEYS = ['auth_id', 'attempt', 'campaign', 'operation', 'job', 'pred',
             'pred_reservation', 'uel_sha256', 'uel_anchor_sha256',
             'deck_sha256', 'mesh_sha256', 'hold_step', 'hold_inc',
             'snapshot_sha256', 'receipt_sha256', 'schema', 'mode']
CROSS_FIELDS = ['attempt', 'campaign', 'operation', 'job', 'pred',
                'pred_reservation', 'uel_sha256', 'uel_anchor_sha256',
                'deck_sha256', 'mesh_sha256', 'hold_step', 'hold_inc',
                'snapshot_sha256', 'receipt_sha256', 'schema', 'mode']
LEDGER_BOUND_FIELDS = ['mode', 'job', 'pred', 'pred_dir', 'nphys', 'campaign',
                       'operation', 'uel_sha256', 'uel_anchor_sha256',
                       'deck_sha256', 'mesh_sha256', 'pred_reservation',
                       'hold_step', 'hold_inc', 'snapshot_sha256',
                       'receipt_sha256', 'schema', 'marker_bytes', 'attempt',
                       'auth_id']
STAGE1_EXTRA_BINDINGS = ['reservation_id', 'manifest_sha256', 'stage']

TRUST_ROOT_SECTION_KEY = 'rc03v4_stage1_trust_root'
TRUST_ROOT_SCHEMA = 'RC03V4_STAGE1_TRUST_ROOT_V1'
TRUST_ROOT_OUT_OF_BAND_FIELDS = [
    'adapter', 'campaign', 'operation', 'stage', 'job',
    'uel_sha256', 'uel_content_anchor_sha256',
    'launched_deck_sha256', 'source_model_deck_sha256',
    'canonical_mesh_inventory_sha256', 'nphys', 'schema', 'marker_bytes',
]


# ---------------------------------------------------------------------------
# basic helpers
# ---------------------------------------------------------------------------
def sha_bytes(data):
    return hashlib.sha256(data).hexdigest().upper()


def sha_file(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest().upper()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def resolve_stage1_profile(contract_id=None):
    cid = str(contract_id or RC03V4_STAGE1_CONTRACT_ID)
    require(cid in STAGE1_PROFILES, 'RC03 V4 stage-1 unknown contract profile: ' + cid)
    return STAGE1_PROFILES[cid]

def resolve_stage1_profile_for_batch(batch):
    cid = (batch or {}).get('stage1_qualification_contract')
    if not cid:
        return STAGE1_PROFILES[RC03V4_STAGE1_CONTRACT_ID]
    return resolve_stage1_profile(cid)


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _is_hex64(value):
    s = str(value or '')
    return len(s) == 64 and all(c in '0123456789abcdefABCDEF' for c in s)


def _is_placeholder_mesh(value):
    s = str(value or '').strip()
    return (not s) or ('<' in s) or ('>' in s) or ('PLACEHOLDER' in s.upper()) \
        or s.upper() in ('NONE', 'NULL', 'TBD', 'AB' * 32)


def anchor_of(source_bytes, expected_anchor=None):
    """Recompute the V4 content anchor from exact source bytes."""
    import re as _re
    text = source_bytes.decode('latin-1')
    zero = '0' * 32
    candidates = [expected_anchor] if expected_anchor else [UEL_ANCHOR, RC03V4_R3_UEL_ANCHOR]
    for anc in candidates:
        pat = _re.compile(anc[:32] + r"'//\s*\n\s*1\s*'" + anc[32:], _re.IGNORECASE)
        if pat.search(text):
            return sha_bytes(pat.sub(zero + "'//\n     1                '" + zero, text, count=1).encode('latin-1'))
    return None


def verify_source_bytes(source_bytes, expected_sha=UEL_SHA, expected_anchor=UEL_ANCHOR):
    require(sha_bytes(source_bytes) == expected_sha.upper(),
            'RC03 V4 experimental UEL source hash mismatch')
    anchor = anchor_of(source_bytes, expected_anchor=expected_anchor)
    require(anchor is not None and anchor == expected_anchor.upper(),
            'RC03 V4 experimental UEL content anchor mismatch')
    return {'uel_sha256': expected_sha.upper(), 'uel_content_anchor_sha256': expected_anchor.upper()}


# ---------------------------------------------------------------------------
# contract file rendering (controller-owned, deterministic)
# ---------------------------------------------------------------------------
def stage1_descriptor_fields(attempt=STAGE1_ATTEMPT, profile=None):
    p = profile or STAGE1_PROFILES[RC03V4_STAGE1_CONTRACT_ID]
    return {
        'magic': 'A6EXECMODE v3',
        'mode': 'FRESH',
        'job': p['stage_job'],
        'pred': 'NONE',
        'nphys': NPHYS,
        'pred_dir': 'NONE',
        'campaign': CAMPAIGN,
        'operation': p['operation'],
        'uel_sha256': p['uel_sha256'],
        'uel_anchor_sha256': p['uel_anchor_sha256'],
        'deck_sha256': HOLD_DECK_SHA,
        'mesh_sha256': MESH_INVENTORY_SHA,
        'pred_reservation': 'NONE',
        'hold_step': 0,
        'hold_inc': 0,
        'snapshot_sha256': 'NONE',
        'receipt_sha256': 'NONE',
        'schema': SCHEMA,
        'marker_bytes': MARKER_BYTES,
        'attempt': attempt,
        'auth_sha256': None,
        'auth_digest_file': 'cb_attempt_auth_v1.sha256',
        'auth_id': p['auth_id'],
    }


def desc_lines(fields):
    out = []
    for key in DESC_KEYS:
        value = fields[key]
        if key == 'magic':
            out.append(value)
        elif key == 'auth_sha256':
            out.append('auth_sha256=%s' % (value if value else '0' * 64))
        else:
            out.append('%s=%s' % (key, value))
    return out


def auth_lines(fields):
    out = ['A6ATTEMPTAUTH v1']
    for key in AUTH_KEYS:
        out.append('%s=%s' % (key, fields[key]))
    out.append('ENDOFAUTH')
    return out


def render_stage1_contract_files(attempt=None, auth_id=None, profile=None):
    p = profile or STAGE1_PROFILES[RC03V4_STAGE1_CONTRACT_ID]
    fields = stage1_descriptor_fields(attempt=attempt or p['attempt'], profile=p)
    auth_id = auth_id or p['auth_id']
    fields['auth_id'] = auth_id
    auth_bytes = ('\n'.join(auth_lines(fields)) + '\n').encode('ascii')
    auth_digest = sha_bytes(auth_bytes)
    fields['auth_sha256'] = auth_digest
    desc_bytes = ('\n'.join(desc_lines(fields)) + '\n').encode('ascii')
    files = {
        'cb_exec_mode_v3.txt': desc_bytes,
        'cb_exec_mode_v3.sha256': (sha_bytes(desc_bytes) + '\n').encode('ascii'),
        'cb_attempt_auth_v1.txt': auth_bytes,
        'cb_attempt_auth_v1.sha256': (auth_digest + '\n').encode('ascii'),
    }
    return files, fields


def parse_descriptor(data):
    text = data.decode('ascii')
    lines = text.splitlines()
    require(lines and lines[0] == 'A6EXECMODE v3', 'descriptor magic is not A6EXECMODE v3')
    fields = {'magic': lines[0]}
    for line in lines[1:]:
        require('=' in line, 'descriptor line lacks =')
        key, value = line.split('=', 1)
        require(key not in fields, 'duplicate descriptor field: ' + key)
        fields[key] = value
    return fields


def parse_auth(data):
    text = data.decode('ascii')
    lines = text.splitlines()
    require(lines and lines[0] == 'A6ATTEMPTAUTH v1', 'authorisation magic invalid')
    require(lines[-1] == 'ENDOFAUTH', 'authorisation sentinel invalid')
    fields = {}
    for line in lines[1:-1]:
        require('=' in line, 'authorisation line lacks =')
        key, value = line.split('=', 1)
        require(key not in fields, 'duplicate authorisation field: ' + key)
        fields[key] = value
    return fields


# ---------------------------------------------------------------------------
# generic bundle construction / mutation (contract parity for 19-case matrix)
# ---------------------------------------------------------------------------
def make_bundle(stage, attempt, auth_id, pred='NONE', pred_reservation='NONE',
                pred_dir='NONE', hold_step=0, hold_inc=0,
                snapshot_sha='NONE', receipt_sha='NONE',
                uel_sha=UEL_SHA, anchor=UEL_ANCHOR, deck_sha=HOLD_DECK_SHA,
                mesh_sha=MESH_INVENTORY_SHA, campaign=CAMPAIGN,
                operation=OPERATION, schema=SCHEMA, marker_bytes=MARKER_BYTES):
    mode = 'RESTART' if stage in RESTART_STAGES else 'FRESH'
    fields = {
        'magic': 'A6EXECMODE v3', 'mode': mode, 'job': STAGE_JOB[stage],
        'pred': pred, 'nphys': NPHYS, 'pred_dir': pred_dir,
        'campaign': campaign, 'operation': operation,
        'uel_sha256': uel_sha, 'uel_anchor_sha256': anchor,
        'deck_sha256': deck_sha, 'mesh_sha256': mesh_sha,
        'pred_reservation': pred_reservation, 'hold_step': hold_step,
        'hold_inc': hold_inc, 'snapshot_sha256': snapshot_sha,
        'receipt_sha256': receipt_sha, 'schema': schema,
        'marker_bytes': marker_bytes, 'attempt': attempt,
        'auth_id': auth_id, 'auth_sha256': None,
        'auth_digest_file': 'cb_attempt_auth_v1.sha256',
    }
    auth_bytes = ('\n'.join(auth_lines(fields)) + '\n').encode('ascii')
    auth_digest = sha_bytes(auth_bytes)
    fields['auth_sha256'] = auth_digest
    desc_bytes = ('\n'.join(desc_lines(fields)) + '\n').encode('ascii')
    return {
        'stage': stage,
        'contract': {
            'cb_exec_mode_v3.txt': desc_bytes,
            'cb_exec_mode_v3.sha256': (sha_bytes(desc_bytes) + '\n').encode('ascii'),
            'cb_attempt_auth_v1.txt': auth_bytes,
            'cb_attempt_auth_v1.sha256': (auth_digest + '\n').encode('ascii'),
        },
        'fields': fields,
    }


def rehash_descriptor(bundle):
    fields = bundle['fields']
    auth_bytes = bundle['contract']['cb_attempt_auth_v1.txt']
    auth_digest = sha_bytes(auth_bytes)
    fields['auth_sha256'] = auth_digest
    desc_bytes = ('\n'.join(desc_lines(fields)) + '\n').encode('ascii')
    bundle['contract']['cb_exec_mode_v3.txt'] = desc_bytes
    bundle['contract']['cb_exec_mode_v3.sha256'] = (sha_bytes(desc_bytes) + '\n').encode('ascii')
    bundle['contract']['cb_attempt_auth_v1.sha256'] = (auth_digest + '\n').encode('ascii')
    return bundle


def rehash_auth(bundle):
    fields = bundle['fields']
    auth_bytes = ('\n'.join(auth_lines(fields)) + '\n').encode('ascii')
    bundle['contract']['cb_attempt_auth_v1.txt'] = auth_bytes
    return rehash_descriptor(bundle)


def make_predecessor_pair(hold_job='c3_c07q_a1_s2_hold_solve', inc=2,
                          nonce='current', offline_fixture=False):
    """Synthetic predecessor snapshot + receipt obeying the V4 receipt contract."""
    snap = b'A6CBSTATE_v2' + nonce.encode() + b'|' + b'0' * 64
    lines = [
        'A6HOLD_RECEIPT v2',
        'snapshot=cb_committed_state_v2.bin',
        'hold_job=' + hold_job,
        'nrec=16335',
        'nphys_decl=16335',
        'step=1',
        'inc=%d' % inc,
        'step_time=  1.0000000000000000E+00',
        'total_time=  1.0000000000000000E+00',
        'file_bytes=1440596',
        'marker_bytes=4',
        'digest=1234567890123456789',
        'dir=/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2',
        'snapshot_path=/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2/cb_committed_state_v2.bin',
        'wrote_at_lop=6',
        'manifest_digest=-123456789012345678',
    ]
    if offline_fixture:
        lines.append('origin=OFFLINE_FIXTURE_REPRESENTATION_ONLY')
    lines.append('ENDOFRECEIPT')
    receipt = ('\n'.join(lines) + '\n').encode('ascii')
    return {'snapshot': snap, 'receipt': receipt}


# ---------------------------------------------------------------------------
# trust-root ledger (section inside the existing canonical MODE1 ledger)
# ---------------------------------------------------------------------------
def new_trust_root_section():
    return {
        'schema': TRUST_ROOT_SCHEMA,
        'records': [],
        'receipts': [],
        'consumed': [],
        'transactions': [],
    }


class TrustRootLedger(object):
    """The controller's own once-only authorization issuance record.

    The ledger object can either wrap the isolated module's own section dict
    (used in the 19-case contract matrix) or the section embedded in the
    existing canonical MODE1_EXECUTION_LEDGER.json data dict (used by the
    qualified controller integration).  Never derived from the bundle.
    """

    def __init__(self, section=None):
        if section is None:
            section = new_trust_root_section()
        for key, default in (('schema', TRUST_ROOT_SCHEMA), ('records', []),
                             ('receipts', []), ('consumed', []),
                             ('transactions', [])):
            section.setdefault(key, default)
        self.section = section

    @classmethod
    def from_gate_ledger_data(cls, ledger_data, create=False):
        if create:
            section = ledger_data.setdefault(TRUST_ROOT_SECTION_KEY,
                                             new_trust_root_section())
        else:
            section = ledger_data.get(TRUST_ROOT_SECTION_KEY) or new_trust_root_section()
        return cls(section)

    # convenience views preserving the historical attribute names
    @property
    def records(self):
        return self.section['records']

    @property
    def receipts(self):
        return self.section['receipts']

    @property
    def consumed(self):
        return self.section['consumed']

    @property
    def transactions(self):
        return self.section['transactions']

    def add_consumed(self, auth_id):
        if auth_id not in self.section['consumed']:
            self.section['consumed'].append(auth_id)

    def issue(self, stage, attempt, auth_id, bundle, manifest_sha256=None,
              reservation_id=None, profile=None):
        fields = bundle['fields']
        require(stage in STAGE_JOB, 'Unknown stage')
        _p = profile or STAGE1_PROFILES[RC03V4_STAGE1_CONTRACT_ID]
        _exp_job = _p['stage_job'] if stage == 1 else STAGE_JOB[stage]
        require(fields['job'] == _exp_job, 'Job does not belong to stage')
        require(fields['attempt'] == attempt, 'Attempt binding mismatch')
        for rec in self.section['records']:
            require(rec.get('auth_id') != auth_id,
                    'Duplicate authorization id (once-only): ' + str(auth_id))
            require(rec.get('attempt') != attempt,
                    'Duplicate attempt identity (once-only): ' + str(attempt))
        if not manifest_sha256:
            manifest_sha256 = STAGE_MANIFEST_SHA.get(stage)
        record = {
            'auth_id': auth_id,
            'stage': stage,
            'attempt': attempt,
            'job': _exp_job,
            'manifest_sha256': manifest_sha256,
            'uel_sha256': _p['uel_sha256'] if stage == 1 else UEL_SHA,
            'uel_anchor_sha256': _p['uel_anchor_sha256'] if stage == 1 else UEL_ANCHOR,
            'deck_sha256': HOLD_DECK_SHA,
            'mesh_sha256': MESH_INVENTORY_SHA,
            'campaign': CAMPAIGN,
            'operation': _p['operation'] if stage == 1 else OPERATION,
            'auth_file_sha256': sha_bytes(bundle['contract']['cb_attempt_auth_v1.txt']),
            'auth_file_bytes': len(bundle['contract']['cb_attempt_auth_v1.txt']),
            'issued_once': True,
            'pbs_authorized': 0,
            'status': 'ISSUED',
            'bindings': {key: fields[key] for key in LEDGER_BOUND_FIELDS},
        }
        if reservation_id is not None:
            record['reservation_id'] = reservation_id
            record['bindings']['reservation_id'] = reservation_id
        self.section['records'].append(record)
        return record

    def digest(self):
        """Digest of {records, receipts} with sorted-key compact JSON."""
        payload = json.dumps({'records': self.section['records'],
                              'receipts': self.section['receipts']},
                             sort_keys=True, separators=(',', ':'))
        return sha_bytes(payload.encode('utf-8'))

    def record_stage_receipt(self, stage, decision, receipt_sha256,
                             snapshot_sha256=None, hold_inc=None):
        self.section['receipts'].append({
            'stage': stage, 'decision': decision,
            'receipt_sha256': receipt_sha256,
            'snapshot_sha256': snapshot_sha256, 'hold_inc': hold_inc,
        })

    def stage_passed(self, stage):
        return any(r.get('stage') == stage and r.get('decision') == 'PASS'
                   for r in self.section['receipts'])

    def receipt_for(self, stage):
        for rec in reversed(self.section['receipts']):
            if rec.get('stage') == stage:
                return rec
        return None

    def record_for(self, auth_id):
        for rec in self.section['records']:
            if rec.get('auth_id') == auth_id:
                return rec
        return None

    def transaction_for(self, auth_id=None, reservation_id=None, manifest_sha256=None):
        for txn in self.section['transactions']:
            if auth_id is not None and txn.get('auth_id') != auth_id:
                continue
            if reservation_id is not None and txn.get('reservation_id') != reservation_id:
                continue
            if manifest_sha256 is not None and txn.get('manifest_sha256') != manifest_sha256:
                continue
            return txn
        return None


# ---------------------------------------------------------------------------
# stage-1 manifest contract validation (fail-closed)
# ---------------------------------------------------------------------------
def _stage1_identity_values(candidates, label, upper=False):
    """ORCH56-INT-08: every populated duplicate representation must agree.

    A single canonical value is accepted only when all populated flat fields and
    documented nested provenance aliases carry the same value.  Any missing or
    disagreeing representation is refused fail-closed.
    """
    values = []
    for value in candidates:
        if value is None:
            continue
        text = str(value).strip()
        if not text:
            continue
        values.append(text.upper() if upper else text)
    require(values, 'RC03 V4 stage-1 missing ' + label)
    require(len(set(values)) == 1,
            'RC03 V4 stage-1 conflicting ' + label + ' representations refused: '
            + repr(sorted(set(values))))
    return values[0]


def resolve_stage1_binding_fields(batch):
    """Resolve exact stage-1 binding identities from the manifest.

    Preferred flat fields are listed in
    fixtures/STAGE1_MANIFEST_EXPECTED_BINDINGS_V2.json.  Documented aliases
    from the historical A6 stage-1 manifest schema are resolved to the same
    exact values; placeholders and substituted identities are never accepted.

    ORCH56-INT-08: every populated duplicate representation (preferred flat
    field and every documented nested provenance alias) is compared against ONE
    canonical value; any disagreement is refused fail-closed.  Campaign
    identity, execution-operation identity and package-preparation provenance
    remain distinct (ORCH56-INT-02): prepared_by_operation is treated as the
    execution operation only when no explicit operation representation exists.
    """
    exp = batch.get('experimental_identity') or {}
    c07 = batch.get('c07_receiver_mesh') or {}
    inp = batch.get('input_identity') or {}
    hold = inp.get('hold_only_deck') or {}
    launched = inp.get('launched_input_deck') or {}
    source_model = inp.get('source_model_deck') or {}
    hold_uel = inp.get('hold_uel') or {}
    operation_id = str(batch.get('operation_id') or '')
    campaign = _stage1_identity_values([
        batch.get('campaign_id'),
        batch.get('campaign'),
        batch.get('operation_id') if operation_id.upper() == CAMPAIGN else None,
    ], 'campaign identity')
    operation_values = []
    profile = resolve_stage1_profile_for_batch(batch)
    expected_op = profile['operation']
    if operation_id.upper() == expected_op:
        operation_values.append(batch.get('operation_id'))
    if batch.get('operation'):
        operation_values.append(batch.get('operation'))
    if not operation_values:
        operation_values.append(batch.get('prepared_by_operation'))
    elif str(batch.get('prepared_by_operation') or '').upper() == expected_op:
        operation_values.append(batch.get('prepared_by_operation'))
    operation = _stage1_identity_values(operation_values, 'operation identity')
    return {
        'campaign': campaign,
        'operation': operation,
        'stage_job_name': _stage1_identity_values(
            [batch.get('stage_job_name'), batch.get('job_name')],
            'stage job name'),
        'uel_sha256': _stage1_identity_values(
            [batch.get('uel_sha256'), exp.get('sha256'), hold_uel.get('sha256')],
            'UEL source identity', upper=True),
        'uel_content_anchor_sha256': _stage1_identity_values(
            [batch.get('uel_content_anchor_sha256'), exp.get('uel_anchor_sha256')],
            'UEL content anchor', upper=True),
        'source_model_deck_sha256': _stage1_identity_values(
            [batch.get('source_model_deck_sha256'), c07.get('deck_sha256'),
             source_model.get('sha256')],
            'source model deck identity', upper=True),
        'launched_deck_sha256': _stage1_identity_values(
            [batch.get('launched_deck_sha256'), hold.get('sha256'),
             launched.get('sha256'), batch.get('input_sha256')],
            'launched deck identity', upper=True),
        'canonical_mesh_inventory_sha256': _stage1_identity_values(
            [batch.get('canonical_mesh_inventory_sha256'),
             c07.get('canonical_inventory_sha256'), batch.get('mesh_sha256')],
            'canonical mesh identity', upper=True),
    }


def verify_stage1_pbs_contract(text, profile=None):
    p = profile or STAGE1_PROFILES[RC03V4_STAGE1_CONTRACT_ID]
    """Fail-closed exact stage-1 PBS contract (ORCH56-INT-06).

    The single Abaqus invocation must equal the pinned datacheck argv exactly:
    explicit `datacheck` argument, pinned hold-only input deck, pinned RC03 V4
    experimental source, cpus=1 and 16 gb memory.  No solve-like or restart-like
    argument may exist and no second Abaqus invocation may be present.  Any
    deviation raises ValueError.
    """
    import shlex
    require(isinstance(text, str) and text.strip(),
            'RC03 V4 stage-1 PBS script is empty')
    require('RUN_DIR="%s"' % STAGE1_PBS_RUN_DIR in text,
            'RC03 V4 stage-1 PBS run directory is not the exact pinned directory')
    req_lines = [('#PBS -N ' + p['stage_job']) if ln == ('#PBS -N ' + STAGE_JOB[1]) else (p['uel_sha256'].lower() if ln == UEL_SHA.lower() else ln) for ln in STAGE1_PBS_REQUIRED_LINES]
    expected_argv = ['abaqus', 'job=' + p['stage_job'], 'input=' + STAGE1_PBS_INPUT, 'user=' + p['pbs_source'], 'cpus=1', 'memory=16 gb', 'datacheck', 'interactive']
    for directive in req_lines:
        require(directive in text,
                'RC03 V4 stage-1 PBS contract missing: ' + directive)
    invocations = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        try:
            argv = shlex.split(line)
        except ValueError as error:
            raise ValueError('RC03 V4 stage-1 PBS line is not parseable: '
                             + str(error))
        if argv and argv[0] == 'abaqus':
            invocations.append(argv)
    require(len(invocations) == 1,
            'RC03 V4 stage-1 PBS must contain exactly one Abaqus invocation '
            '(found %d)' % len(invocations))
    argv = invocations[0]
    for token in argv:
        lowered = token.strip().lower()
        for forbidden in STAGE1_PBS_FORBIDDEN_ARGV_TOKENS:
            require(lowered != forbidden and not lowered.startswith(forbidden + '='),
                    'RC03 V4 stage-1 PBS carries a prohibited Abaqus argument: '
                    + token)
    require(argv == expected_argv,
            'RC03 V4 stage-1 PBS Abaqus invocation differs from the pinned '
            'datacheck argv: ' + repr(argv))
    require('datacheck' in argv,
            'RC03 V4 stage-1 PBS Abaqus invocation is missing the datacheck '
            'argument')
    return {'abaqus_argv': argv, 'datacheck_present': True}


def validate_stage1_manifest(batch, files, job, manifest_path=None):
    """Validate the exact RC03 V4 stage-1 manifest binding. Raises ValueError."""
    require(isinstance(batch, dict) and isinstance(files, dict) and isinstance(job, dict),
            'RC03 V4 stage-1 manifest structure invalid')
    require(batch.get('adapter') == RC03V4_STAGE1_ADAPTER,
            'RC03 V4 stage-1 requires the isolated qualification adapter')
    require(batch.get('technical_stage') == RC03V4_STAGE1_TECHNICAL_STAGE,
            'RC03 V4 stage-1 technical stage token mismatch')
    profile = resolve_stage1_profile(batch.get('stage1_qualification_contract'))
    require(batch.get('scientific_scope') == 'MODE1', 'RC03 V4 stage-1 scientific scope must be MODE1')
    require(str(batch.get('batch_name') or '').startswith(('MODE1_', 'M1_')),
            'RC03 V4 stage-1 batch name outside registered scope')
    bindings = resolve_stage1_binding_fields(batch)
    require(bindings['campaign'] == CAMPAIGN, 'RC03 V4 stage-1 campaign identity mismatch')
    require(bindings['operation'] == profile['operation'], 'RC03 V4 stage-1 operation identity mismatch')
    require(batch.get('stage') == 1, 'RC03 V4 stage-1 manifest must declare stage == 1')
    require(batch.get('stage_kind') == 'HOLD_DATACHECK',
            'RC03 V4 stage-1 stage kind must be HOLD_DATACHECK')
    require(bindings['stage_job_name'] == profile['stage_job'],
            'RC03 V4 stage-1 stage job name mismatch')
    require(str(bindings['uel_sha256'] or '').upper() == profile['uel_sha256'],
            'RC03 V4 stage-1 UEL source hash mismatch for contract ' + profile['contract_id'])
    require(str(bindings['uel_content_anchor_sha256'] or '').upper() == profile['uel_anchor_sha256'],
            'RC03 V4 stage-1 UEL content anchor mismatch for contract ' + profile['contract_id'])
    require(str(bindings['source_model_deck_sha256'] or '').upper() == SOURCE_DECK_SHA,
            'RC03 V4 stage-1 source model deck lineage identity mismatch')
    require(str(bindings['launched_deck_sha256'] or '').upper() == HOLD_DECK_SHA,
            'RC03 V4 stage-1 launched deck identity must be the hold-only deck 64450983')
    require(str(bindings['launched_deck_sha256'] or '').upper()
            != str(bindings['source_model_deck_sha256'] or '').upper(),
            'RC03 V4 stage-1 source deck is substituted for the launched deck')
    mesh = bindings['canonical_mesh_inventory_sha256']
    require(not _is_placeholder_mesh(mesh),
            'RC03 V4 stage-1 uninstantiated mesh hash placeholder refused')
    require(str(mesh or '').upper() == MESH_INVENTORY_SHA,
            'RC03 V4 stage-1 canonical mesh identity is not the C07 receiver inventory')
    require(int(batch.get('nphys', -1)) == NPHYS, 'RC03 V4 stage-1 nphys must be 16335')
    require(batch.get('schema') == SCHEMA, 'RC03 V4 stage-1 schema must be A6CBSTATE_v2')
    # ORCH56 / I07: only the registered INTEGER 4 is admitted; a string, float
    # or boolean carrying the digit 4 is refused at the controller interface.
    require(type(batch.get('marker_bytes')) is int
            and batch.get('marker_bytes') == MARKER_BYTES,
            'RC03 V4 stage-1 marker_bytes must be the integer 4')
    require(batch.get('automatic_retry') is False, 'RC03 V4 stage-1 blind automatic retries disallowed')
    require(batch.get('max_submissions') == 1, 'RC03 V4 stage-1 max_submissions must be exactly 1')

    # Stage 1 is FRESH: any predecessor requirement/identity is refused.
    if PREDECESSOR_REQUIREMENT_KEY in batch:
        require(batch.get(PREDECESSOR_REQUIREMENT_KEY) in (False, None),
                'RC03 V4 stage-1 must not carry an external predecessor requirement')
    for key in ('predecessor_required', 'predecessor_identity', 'predecessor_receipt_sha256',
                'external_predecessor_pbs_job_id', 'external_predecessor_reservation',
                'standalone_solve_contract', 'standalone_solve_contract_key'):
        if key in batch and batch.get(key) not in (None, False, '', 'NONE'):
            require(False, 'RC03 V4 stage-1 unexpected predecessor requirement: ' + key)
    require(not batch.get('depends_on'),
            'RC03 V4 stage-1 must not declare in-manifest predecessor dependencies')

    # Acceptance contract / controller contract file inventory.
    criteria = batch.get('acceptance_criteria')
    require(isinstance(criteria, list) and len(criteria) >= 1
            and all(isinstance(c, str) and c.strip() for c in criteria),
            'RC03 V4 stage-1 required acceptance-contract artifacts missing: acceptance_criteria')
    require(any(str(c).strip().upper().startswith('AC1-') for c in criteria),
            'RC03 V4 stage-1 measurable AC1 acceptance definitions required')
    mode_contract = batch.get('execution_mode_contract')
    require(isinstance(mode_contract, dict),
            'RC03 V4 stage-1 required acceptance-contract artifacts missing: execution_mode_contract')
    required_files = mode_contract.get('required_files')
    require(isinstance(required_files, list) and len(required_files) == 4,
            'RC03 V4 stage-1 contract file inventory must contain exactly four files')
    normalized = [str(entry).split()[0] for entry in required_files if str(entry).strip()]
    require(normalized == CONTRACT_FILES,
            'RC03 V4 stage-1 contract file inventory mismatch: ' + repr(normalized))
    # ORCH56-INT-04 / INT-08: the preserved scientific four-file inventory must
    # agree exactly with the controller-facing required_files inventory.
    if 'required_files_four' in mode_contract:
        four = mode_contract.get('required_files_four')
        require(isinstance(four, list)
                and [str(entry).split()[0] for entry in four if str(entry).strip()]
                == CONTRACT_FILES,
                'RC03 V4 stage-1 required_files_four disagrees with the four-file '
                'contract inventory')

    # Resource envelope declared by the manifest.
    resources = batch.get('resources')
    require(isinstance(resources, dict),
            'RC03 V4 stage-1 exact resource envelope declaration required')
    require(resources.get('ncpus') == STAGE1_CPUS
            and resources.get('cpus_abaqus_arg', STAGE1_CPUS) == STAGE1_CPUS,
            'RC03 V4 stage-1 resource envelope mismatch: cpus')
    require(resources.get('memory_gb_max') == STAGE1_MEMORY_GB,
            'RC03 V4 stage-1 resource envelope mismatch: memory_gb')
    # ORCH56-INT-05 reconciliation: the documented alias names cpus / memory_gb
    # are admitted only when they agree with the validated ncpus / memory_gb_max.
    if 'cpus' in resources:
        require(resources.get('cpus') == STAGE1_CPUS,
                'RC03 V4 stage-1 resource envelope mismatch: resources.cpus')
    if 'memory_gb' in resources:
        require(resources.get('memory_gb') == STAGE1_MEMORY_GB,
                'RC03 V4 stage-1 resource envelope mismatch: resources.memory_gb')
    require(resources.get('walltime') == STAGE1_WALLTIME_PBS,
            'RC03 V4 stage-1 resource envelope mismatch: walltime')
    require(resources.get('mpi', False) is False and resources.get('smp', False) is False,
            'RC03 V4 stage-1 must be serial only (mpi/smp false)')

    # Single exact job.
    require(len(batch.get('jobs') or []) == 1, 'RC03 V4 stage-1 must contain exactly one job')
    require(job.get('id') == profile['stage_job'], 'RC03 V4 stage-1 job identity mismatch')
    require(job.get('job_kind') == 'DATACHECK', 'RC03 V4 stage-1 job kind must be DATACHECK')
    require(job.get('cpus') == STAGE1_CPUS, 'RC03 V4 stage-1 resource envelope mismatch: cpus')
    require(job.get('memory_gb') == STAGE1_MEMORY_GB,
            'RC03 V4 stage-1 resource envelope mismatch: memory_gb')
    require(job.get('walltime_hours') == STAGE1_WALLTIME_HOURS,
            'RC03 V4 stage-1 resource envelope mismatch: walltime')
    require(job.get('execution') == STAGE1_EXECUTION,
            'RC03 V4 stage-1 must be single-rank serial')
    require(job.get('queue') == STAGE1_QUEUE,
            'RC03 V4 stage-1 resource envelope mismatch: queue')
    require(job.get('mpi', False) is False and job.get('smp', False) is False,
            'RC03 V4 stage-1 must be serial only (mpi/smp false)')
    require(job.get('max_submissions') == 1, 'RC03 V4 stage-1 job max_submissions must be 1')
    require(not job.get('depends_on'), 'RC03 V4 stage-1 job must have no dependencies')
    require(job.get('purpose'), 'RC03 V4 stage-1 job purpose required')

    # Staged files binding.
    input_name = str(job.get('input') or '')
    uel_name = str(job.get('user_subroutine') or '')
    pbs_name = str(job.get('pbs') or '')
    require(input_name in files and uel_name in files and pbs_name in files,
            'RC03 V4 stage-1 job input/UEL/PBS files must be staged and hash-bound')
    require(Path(input_name).name == input_name
            and Path(input_name).name != 'PK_METHOD_C_CASE3_CYCLE7.inp',
            'RC03 V4 stage-1 original source-model deck may not be the launched input')
    require(str(files.get(input_name) or '').upper() == HOLD_DECK_SHA,
            'RC03 V4 stage-1 launched input is not the exact hold-only deck bytes 64450983')
    require(str(files.get(uel_name) or '').upper() == profile['uel_sha256'],
            'RC03 V4 stage-1 staged UEL hash mismatch for contract ' + profile['contract_id'])
    require('job_notifications.sh' in files,
            'RC03 V4 stage-1 notification helper must be staged and hash-bound')
    for name, sha in files.items():
        require(_is_hex64(sha), 'RC03 V4 stage-1 unsafe file digest: ' + str(name))
        require(str(sha).upper() not in (FROZEN_SHA, V3_SHA, V1_SHA),
                'RC03 V4 stage-1 frozen/V3/rejected UEL identity substituted: ' + str(name))
    for contract_name in CONTRACT_FILES:
        require(contract_name not in files,
                'RC03 V4 stage-1 contract files are controller-written and may not be staged: ' +
                contract_name)
    # ORCH56-INT-06: the staged PBS script must carry the exact datacheck argv.
    if manifest_path is not None:
        pbs_path = Path(manifest_path).parent / pbs_name
        require(pbs_path.is_file(),
                'RC03 V4 stage-1 PBS script is not staged: ' + pbs_name)
        verify_stage1_pbs_contract(pbs_path.read_text(encoding='utf-8-sig'), profile=profile)
    return {
        'campaign': CAMPAIGN, 'operation': profile['operation'], 'stage': 1,
        'job': profile['stage_job'], 'uel_sha256': profile['uel_sha256'],
        'uel_content_anchor_sha256': profile['uel_anchor_sha256'],
        'launched_deck_sha256': HOLD_DECK_SHA,
        'source_model_deck_sha256': SOURCE_DECK_SHA,
        'canonical_mesh_inventory_sha256': MESH_INVENTORY_SHA,
        'nphys': NPHYS, 'schema': SCHEMA, 'marker_bytes': MARKER_BYTES,
    }


def stage1_preflight_binding_expected(contract_id=RC03V4_STAGE1_CONTRACT_ID):
    p = resolve_stage1_profile(contract_id)
    return {
        'adapter': RC03V4_STAGE1_ADAPTER,
        'campaign': CAMPAIGN,
        'operation': p['operation'],
        'stage': 1,
        'job': p['stage_job'],
        'uel_sha256': p['uel_sha256'],
        'uel_content_anchor_sha256': p['uel_anchor_sha256'],
        'launched_deck_sha256': HOLD_DECK_SHA,
        'source_model_deck_sha256': SOURCE_DECK_SHA,
        'canonical_mesh_inventory_sha256': MESH_INVENTORY_SHA,
        'nphys': NPHYS,
        'schema': SCHEMA,
        'marker_bytes': MARKER_BYTES,
        'reservation_status': 'NOT_YET_RESERVED',
    }


def require_stage1_preflight_proof(batch, proof, dc, files, job):
    expected = stage1_preflight_binding_expected(batch.get('stage1_qualification_contract') or RC03V4_STAGE1_CONTRACT_ID)
    require(isinstance(dc, dict) and dc.get('status') == 'RC03V4_STAGE1_READY',
            'RC03 V4 stage-1 preflight status RC03V4_STAGE1_READY required')
    require(dc.get('input_sha256') == files.get(job.get('input')),
            'RC03 V4 stage-1 preflight input binding mismatch')
    require(dc.get('rc03v4_stage1_binding') == expected,
            'RC03 V4 stage-1 preflight binding block mismatch')
    require(proof.get('rc03v4_stage1_binding') == expected,
            'RC03 V4 stage-1 proof binding block mismatch')
    return expected


# ---------------------------------------------------------------------------
# the bundle / trust-root validator (T0-T5, fail-closed)
# ---------------------------------------------------------------------------
def validate_bundle(bundle, ledger, ledger_digest_out_of_band,
                    ledger_claimed_digest, predecessor=None,
                    check_ledger_digest=True, allowed_stages=None,
                    expected_manifest_sha256=None, expected_job=None,
                    profile=None):
    """Return (ok, [reasons]).  Fail-closed: any single failure refuses.

    This is the shared implementation of the contract's T0-T5 checks.  The
    stage-1 qualification adapter additionally passes allowed_stages=(1,) and
    expected_manifest_sha256=<live manifest sha> and expected_job=<job name>.
    """
    reasons = []
    if not isinstance(bundle, dict) or 'contract' not in bundle or 'fields' not in bundle:
        return False, ['T1: malformed bundle structure']
    cf = bundle['contract']
    c = bundle['fields']
    stage = bundle.get('stage')
    if stage not in STAGE_JOB:
        reasons.append('T1: unknown stage')
        return False, reasons
    if allowed_stages is not None and stage not in allowed_stages:
        reasons.append('T2: stage %s is not admitted by this qualification adapter '
                       '(stage-1 only); stage 2/3/4 substitution refused' % (stage,))
    if expected_job is not None and c.get('job') != expected_job:
        reasons.append('T2: descriptor job is not the exact stage-1 qualification job')

    # ---- 0. the trust root itself --------------------------------------
    if check_ledger_digest:
        live = ledger.digest()
        if ledger_digest_out_of_band is None or ledger_claimed_digest is None:
            reasons.append('T0: out-of-band controller ledger digest required')
        else:
            if str(ledger_claimed_digest).upper() != str(ledger_digest_out_of_band).upper():
                reasons.append('T0: controller ledger digest does not match the '
                               'out-of-band digest supplied by the reviewer')
            if live != str(ledger_digest_out_of_band).upper():
                reasons.append('T0: live controller ledger was altered after the '
                               'out-of-band digest was issued')

    # ---- 1. bundle structural self-consistency (the UEL checks) --------
    for fname in CONTRACT_FILES:
        if fname not in cf:
            reasons.append('T1: missing contract file ' + fname)
    if reasons:
        return False, reasons
    desc_bytes = cf['cb_exec_mode_v3.txt']
    auth_bytes = cf['cb_attempt_auth_v1.txt']
    if cf['cb_exec_mode_v3.sha256'].decode('ascii').strip() != sha_bytes(desc_bytes):
        reasons.append('T1: descriptor digest file does not match the descriptor '
                       'bytes (UEL code 64)')
    if cf['cb_attempt_auth_v1.sha256'].decode('ascii').strip() != sha_bytes(auth_bytes):
        reasons.append('T1: authorisation digest file does not match the '
                       'authorisation bytes (UEL code 68)')
    if ('auth_sha256=' + sha_bytes(auth_bytes)) not in desc_bytes.decode('ascii'):
        reasons.append('T1: descriptor auth_sha256 does not name the authorisation '
                       'bytes (UEL code 69)')
    if not desc_bytes.decode('ascii').startswith('A6EXECMODE v3\n'):
        reasons.append('T1: descriptor magic is not A6EXECMODE v3')
    if not auth_bytes.decode('ascii').startswith('A6ATTEMPTAUTH v1\n') or \
            not auth_bytes.decode('ascii').rstrip('\n').endswith('ENDOFAUTH'):
        reasons.append('T1: authorisation magic/sentinel invalid')
    try:
        amap = parse_auth(auth_bytes)
    except Exception as exc:
        reasons.append('T1: authorisation parse failed: ' + str(exc))
        amap = {}
    for key in CROSS_FIELDS:
        dv = None
        for line in desc_bytes.decode('ascii').splitlines():
            if line.startswith(key + '='):
                dv = line.split('=', 1)[1]
                break
        if dv is None:
            reasons.append('T1: descriptor missing field ' + key)
        elif amap.get(key) != dv:
            reasons.append('T1: descriptor/authorisation disagree on ' + key +
                           ' (UEL code 69)')

    # ---- 2. identity binding (controller-enforced values) --------------
    _p = profile or STAGE1_PROFILES[RC03V4_STAGE1_CONTRACT_ID]
    if c.get('uel_sha256') != _p['uel_sha256']:
        reasons.append('T2: descriptor uel_sha256 mismatch')
    if c.get('uel_anchor_sha256') != _p['uel_anchor_sha256']:
        reasons.append('T2: descriptor uel_anchor_sha256 mismatch (UEL code 65)')
    if c.get('uel_sha256') in (FROZEN_SHA, V3_SHA, V1_SHA):
        reasons.append('T2: frozen/V3/rejected identity substituted')
    if c.get('campaign') != CAMPAIGN:
        reasons.append('T2: campaign identity differs')
    if c.get('operation') != _p['operation']:
        reasons.append('T2: operation identity differs')
    if c.get('deck_sha256') != HOLD_DECK_SHA:
        if c.get('deck_sha256') == SOURCE_DECK_SHA:
            reasons.append('T2: source C07 deck 68489522 substituted for the exact '
                           'launched hold-only deck bytes 64450983')
        else:
            reasons.append('T2: descriptor deck_sha256 is not the exact launched '
                           'hold-only deck bytes ' + HOLD_DECK_SHA[:8] + '...')
    if _is_placeholder_mesh(c.get('mesh_sha256')):
        reasons.append('T2: uninstantiated mesh hash placeholder refused')
    elif c.get('mesh_sha256') != MESH_INVENTORY_SHA:
        reasons.append('T2: descriptor mesh_sha256 is not the canonical C07 '
                       'receiver mesh inventory digest')
    try:
        if int(c.get('nphys')) != NPHYS:
            reasons.append('T2: descriptor nphys is not 16335')
        if type(c.get('marker_bytes')) is not int or c.get('marker_bytes') != MARKER_BYTES:
            reasons.append('T2: marker_bytes is not the registered integer 4')
        if int(c.get('hold_step')) not in (0, 1):
            reasons.append('T2: hold_step outside {0,1}')
        if int(c.get('hold_inc')) < 0:
            reasons.append('T2: hold_inc negative')
    except Exception:
        reasons.append('T2: non-numeric nphys/marker_bytes/hold_step/hold_inc')
    if c.get('schema') != SCHEMA:
        reasons.append('T2: schema is not A6CBSTATE_v2 (UEL code 67)')
    expected_job_for_stage = _p['stage_job'] if stage == 1 else STAGE_JOB[stage]
    if c.get('job') != expected_job_for_stage:
        reasons.append('T2: job name does not belong to this stage')
    if c.get('mode') != ('RESTART' if stage in RESTART_STAGES else 'FRESH'):
        reasons.append('T2: mode contradicts the stage kind')
    if c.get('auth_digest_file') != 'cb_attempt_auth_v1.sha256':
        reasons.append('T2: auth_digest_file is not the contracted name')

    # ---- 3. controller ledger membership (THE trust root) --------------
    rec = ledger.record_for(c.get('auth_id'))
    if rec is None:
        reasons.append('T3: authorization was never issued by the controller '
                       '(auth_id absent from the ledger)')
    else:
        if rec.get('auth_file_sha256') != sha_bytes(auth_bytes):
            reasons.append('T3: authorisation bytes differ from the bytes the '
                           'controller issued')
        if rec.get('stage') != stage:
            reasons.append('T3: authorization was issued for stage %s, not stage %s '
                           '(copied authorization)' % (rec.get('stage'), stage))
        if rec.get('attempt') != c.get('attempt'):
            reasons.append('T3: authorization was issued for attempt %s, not %s'
                           % (rec.get('attempt'), c.get('attempt')))
        if expected_manifest_sha256 is not None:
            if str(rec.get('manifest_sha256') or '').lower() != str(expected_manifest_sha256).lower():
                reasons.append('T3: authorization is not bound to this stage manifest sha256')
        else:
            if rec.get('manifest_sha256') != STAGE_MANIFEST_SHA[stage]:
                reasons.append('T3: authorization is not bound to this stage manifest sha256')
        if rec.get('job') != c.get('job'):
            reasons.append('T3: authorization job differs from the descriptor')
        if rec.get('status') in ('CONSUMED', 'AMBIGUOUS'):
            reasons.append('T3: authorization already consumed or ambiguous')
        for key in LEDGER_BOUND_FIELDS:
            if key in (rec.get('bindings') or {}) and \
                    str(rec['bindings'][key]) != str(c.get(key)):
                reasons.append(
                    'T3: descriptor %s=%s differs from the value the controller '
                    'issued (%s)' % (key, c.get(key), rec['bindings'][key]))
        if c.get('auth_id') in ledger.section['consumed']:
            reasons.append('T3: authorization already consumed')

    # ---- 4. stage dependency gate --------------------------------------
    for need in STAGE_REQUIRES[stage]:
        if not ledger.stage_passed(need):
            reasons.append('T4: stage %d has no controller-recorded PASS receipt; '
                           'stage %d may not be released' % (need, stage))

    # ---- 5. predecessor evidence binding -------------------------------
    if stage in RESTART_STAGES:
        if c.get('pred') in ('NONE', '') or c.get('pred_reservation') in ('NONE', ''):
            reasons.append('T5: restart stage without a predecessor job or reservation')
        if c.get('pred_dir') in ('NONE', ''):
            reasons.append('T5: restart stage without a resolved predecessor directory')
        if c.get('snapshot_sha256') in ('NONE', '') or \
                c.get('receipt_sha256') in ('NONE', ''):
            reasons.append('T5: restart stage without bound snapshot/receipt digests')
        if predecessor is None:
            reasons.append('T5: no predecessor pair supplied')
        else:
            receipt_text = predecessor['receipt'].decode('latin-1', errors='replace')
            for marker in OFFLINE_FIXTURE_RECEIPT_MARKERS:
                if marker in receipt_text:
                    reasons.append('T5: offline fixture receipt cannot satisfy a '
                                   'native predecessor receipt requirement (marker %s)'
                                   % marker)
                    break
            if c.get('snapshot_sha256') != sha_bytes(predecessor['snapshot']):
                reasons.append('T5: descriptor snapshot_sha256 does not equal the '
                               'supplied predecessor snapshot bytes (UEL code 70)')
            if c.get('receipt_sha256') != sha_bytes(predecessor['receipt']):
                reasons.append('T5: descriptor receipt_sha256 does not equal the '
                               'supplied predecessor receipt bytes (UEL code 70)')
            rmap = {}
            for line in receipt_text.splitlines():
                if '=' in line:
                    k, v = line.split('=', 1)
                    rmap[k.strip()] = v.strip()
            if rmap.get('hold_job') != c.get('pred'):
                reasons.append('T5: predecessor receipt hold_job does not equal '
                               'descriptor pred= (UEL code 35)')
            if rmap.get('step') != str(c.get('hold_step')) or \
                    rmap.get('inc') != str(c.get('hold_inc')):
                reasons.append('T5: predecessor receipt step/inc do not equal the '
                               'descriptor hold_step/hold_inc (UEL code 70)')
            p2 = ledger.receipt_for(2)
            if p2 is None or p2.get('decision') != 'PASS':
                reasons.append('T5: no controller-recorded accepted hold '
                               'publication to bind to')
            elif p2.get('receipt_sha256') != sha_bytes(predecessor['receipt']):
                reasons.append('T5: predecessor receipt is not the receipt the '
                               'controller recorded as the accepted stage-2 output '
                               '(stale receipt)')
    else:
        if c.get('pred') != 'NONE' or c.get('pred_reservation') != 'NONE' or \
                c.get('snapshot_sha256') != 'NONE' or c.get('receipt_sha256') != 'NONE':
            reasons.append('T5: a FRESH stage must not carry predecessor bindings')
        if int(c.get('hold_step')) != 0 or int(c.get('hold_inc')) != 0:
            reasons.append('T5: a FRESH stage must declare hold_step=0 hold_inc=0')
        if stage == 1 and c.get('mode') == 'RESTART':
            reasons.append('T5: stage 1 must be FRESH')

    return (len(reasons) == 0), reasons


# ---------------------------------------------------------------------------
# controller integration: issue / consume / transaction state
# ---------------------------------------------------------------------------
def expected_reservation_id(manifest_key, job_name=STAGE_JOB[1]):
    return 'RES-M1C3-N2-%s-%s' % (str(manifest_key).upper()[:12], job_name)


def stage1_section(data):
    return data.setdefault(TRUST_ROOT_SECTION_KEY, new_trust_root_section())


def assert_no_prior_stage1_attempt(data, manifest_key=None, batch=None):
    profile = resolve_stage1_profile_for_batch(batch)
    ledger = TrustRootLedger.from_gate_ledger_data(data, create=False)
    for txn in ledger.transactions:
        if txn.get('state') == 'AMBIGUOUS':
            raise ValueError('Ambiguous prior submission transaction cannot be '
                             'automatically replayed: ' + str(txn.get('reservation_id')))
    if not profile.get('scoped_once_only'):
        for rec in ledger.records:
            if rec.get('stage') == 1 or rec.get('campaign') == CAMPAIGN:
                raise ValueError('RC03 V4 stage-1 once-only authorization already issued: '
                                 + str(rec.get('auth_id')))
        for txn in ledger.transactions:
            if txn.get('reservation_id') or txn.get('manifest_sha256'):
                raise ValueError('RC03 V4 stage-1 prior submission transaction exists; '
                                 'no automatic replay')
        if ledger.section['consumed']:
            raise ValueError('RC03 V4 stage-1 reservation/authorization already consumed')
        return None
    for rec in ledger.records:
        if (rec.get('auth_id') == profile['auth_id']
                or rec.get('attempt') == profile['attempt']
                or rec.get('job') == profile['stage_job']
                or rec.get('operation') == profile['operation']):
            raise ValueError('RC03 V4 corrective stage-1 once-only authorization already issued: '
                             + str(rec.get('auth_id')))
    for txn in ledger.transactions:
        if (txn.get('auth_id') == profile['auth_id']
                or txn.get('attempt') == profile['attempt']
                or txn.get('job') == profile['stage_job']):
            raise ValueError('RC03 V4 corrective stage-1 prior submission transaction exists; '
                             'no automatic replay')
    if profile['auth_id'] in ledger.section['consumed']:
        raise ValueError('RC03 V4 corrective stage-1 reservation/authorization already consumed')
    return None


def assert_dependency_ready(batch, key, job, ledger_data):
    require(batch.get('adapter') == RC03V4_STAGE1_ADAPTER,
            'RC03 V4 stage-1 adapter identity required')
    require(batch.get('technical_stage') == RC03V4_STAGE1_TECHNICAL_STAGE,
            'RC03 V4 stage-1 technical stage identity required')
    profile = resolve_stage1_profile_for_batch(batch)
    require(job.get('id') == profile['stage_job'], 'RC03 V4 stage-1 job identity required')
    assert_no_prior_stage1_attempt(ledger_data, manifest_key=key, batch=batch)
    return None


def assert_no_ambiguous_transaction(data):
    ledger = TrustRootLedger.from_gate_ledger_data(data, create=False)
    for txn in ledger.transactions:
        if txn.get('state') == 'AMBIGUOUS':
            raise ValueError('Ambiguous prior submission transaction cannot be '
                             'automatically replayed')
    for rec in ledger.records:
        if rec.get('status') == 'AMBIGUOUS':
            raise ValueError('Ambiguous prior submission transaction cannot be '
                             'automatically replayed')
    return None


def issue_stage1_authorization(data, manifest_key, batch, job, reservation_id,
                               attempt=None, auth_id=None):
    """Atomically issue the single once-only stage-1 authorization.

    Called inside gate.reserve() within the existing locked() transaction, so
    the reservation, named-job consumption, audit event and trust-root
    authorization issuance are committed together or not at all.
    """
    profile = resolve_stage1_profile_for_batch(batch)
    attempt = attempt or profile['attempt']
    auth_id = auth_id or profile['auth_id']
    key = str(manifest_key).lower()
    require(_is_hex64(key), 'RC03 V4 stage-1 manifest digest must be 64 hex')
    require(manifest_key is not None and batch.get('adapter') == RC03V4_STAGE1_ADAPTER,
            'RC03 V4 stage-1 adapter identity required')
    require(job.get('id') == profile['stage_job'], 'RC03 V4 stage-1 job identity required')
    require(reservation_id == expected_reservation_id(key, job_name=profile['stage_job']),
            'RC03 V4 stage-1 reservation identity is not bound to this manifest/job')
    assert_no_prior_stage1_attempt(data, manifest_key=key, batch=batch)
    ledger = TrustRootLedger.from_gate_ledger_data(data, create=True)
    files, fields = render_stage1_contract_files(attempt=attempt, auth_id=auth_id, profile=profile)
    bundle = {'stage': 1, 'contract': files, 'fields': fields}
    record = ledger.issue(1, attempt, auth_id, bundle,
                          manifest_sha256=key, reservation_id=reservation_id, profile=profile)
    record['operation'] = profile['operation']
    record['bindings']['manifest_sha256'] = key
    record['bindings']['stage'] = 1
    record['bindings']['reservation_id'] = reservation_id
    record['contract_file_sha256'] = {name: sha_bytes(raw) for name, raw in files.items()}
    record['contract_file_bytes'] = {name: len(raw) for name, raw in files.items()}
    record['issued_at'] = _now_iso()
    record['allowance_id'] = profile['allowance_id']
    ledger.transactions.append({
        'reservation_id': reservation_id,
        'manifest_sha256': key,
        'auth_id': auth_id,
        'attempt': attempt,
        'job': profile['stage_job'],
        'stage': 1,
        'state': 'AUTHORIZATION_ISSUED',
        'issued_at': _now_iso(),
    })
    return record


def mark_submission_pending(data, auth_id=STAGE1_AUTH_ID, reservation_id=None,
                            pbs_job_id=None):
    ledger = TrustRootLedger.from_gate_ledger_data(data, create=False)
    txn = ledger.transaction_for(auth_id=auth_id)
    require(txn is not None, 'Unknown RC03 V4 stage-1 authorization transaction')
    if txn.get('state') == 'AMBIGUOUS':
        raise ValueError('Ambiguous prior submission transaction cannot be automatically replayed')
    require(txn.get('state') == 'AUTHORIZATION_ISSUED',
            'Duplicate submission attempt refused: transaction already ' + str(txn.get('state')))
    if reservation_id is not None:
        require(txn.get('reservation_id') == reservation_id,
                'Reservation identity mismatch for submission')
    txn['state'] = 'SUBMISSION_PENDING'
    txn['pending_at'] = _now_iso()
    if pbs_job_id:
        txn['pbs_job_id'] = pbs_job_id
    return txn


def consume_stage1_authorization(data, auth_id=STAGE1_AUTH_ID, reservation_id=None,
                                 manifest_key=None, allow_pending=True):
    ledger = TrustRootLedger.from_gate_ledger_data(data, create=False)
    record = ledger.record_for(auth_id)
    require(record is not None, 'Authorization was never issued by the controller')
    if auth_id in ledger.section['consumed'] or record.get('status') == 'CONSUMED':
        raise ValueError('Consumed reservation/authorization refused: ' + auth_id)
    txn = ledger.transaction_for(auth_id=auth_id)
    require(txn is not None, 'Unknown RC03 V4 stage-1 authorization transaction')
    if txn.get('state') == 'AMBIGUOUS' or record.get('status') == 'AMBIGUOUS':
        raise ValueError('Ambiguous prior submission transaction cannot be automatically replayed')
    if reservation_id is not None:
        require(txn.get('reservation_id') == reservation_id,
                'Consumed reservation identity mismatch')
    if manifest_key is not None:
        require(str(txn.get('manifest_sha256') or '').lower() == str(manifest_key).lower(),
                'Authorization is not bound to this stage manifest sha256')
    allowed_states = ('AUTHORIZATION_ISSUED', 'SUBMISSION_PENDING') if allow_pending \
        else ('AUTHORIZATION_ISSUED',)
    require(txn.get('state') in allowed_states,
            'Duplicate submission attempt refused: transaction state ' + str(txn.get('state')))
    record['status'] = 'CONSUMED'
    record['consumed_at'] = _now_iso()
    ledger.add_consumed(auth_id)
    txn['state'] = 'LAUNCH_COMMITTED_CONSUMED'
    txn['consumed_at'] = _now_iso()
    return record


def mark_submission_ambiguous(data, auth_id=STAGE1_AUTH_ID, reason='UNKNOWN_SUBMISSION_OUTCOME'):
    ledger = TrustRootLedger.from_gate_ledger_data(data, create=False)
    txn = ledger.transaction_for(auth_id=auth_id)
    require(txn is not None, 'Unknown RC03 V4 stage-1 authorization transaction')
    txn['state'] = 'AMBIGUOUS'
    txn['ambiguous_reason'] = reason
    txn['ambiguous_at'] = _now_iso()
    record = ledger.record_for(auth_id)
    if record is not None:
        record['status'] = 'AMBIGUOUS'
    return txn


def record_stage1_receipt(data, decision, receipt_sha256, snapshot_sha256=None,
                          hold_inc=None):
    ledger = TrustRootLedger.from_gate_ledger_data(data, create=True)
    require(decision in ('PASS', 'FAIL'), 'Stage receipt decision must be PASS|FAIL')
    require(_is_hex64(receipt_sha256), 'Stage receipt sha256 must be 64 hex')
    ledger.record_stage_receipt(1, decision, receipt_sha256,
                                snapshot_sha256=snapshot_sha256, hold_inc=hold_inc)
    return ledger.receipt_for(1)


# ---------------------------------------------------------------------------
# isolated staged-package verifier (manifest + staged bytes + contract files)
# ---------------------------------------------------------------------------
def verify_stage1_staged_package(manifest_path, staged_dir,
                                 ledger_section=None, gate_root=None,
                                 out_of_band_digest=None,
                                 claimed_digest=None,
                                 require_controller_contract_bytes=True):
    """Accept a correctly bound, authorized stage-1 package; refuse otherwise.

    Returns (ok, [reasons]) and never raises on a refused package.
    """
    reasons = []
    manifest_path = Path(manifest_path)
    staged_dir = Path(staged_dir)
    try:
        manifest_bytes = manifest_path.read_bytes()
    except OSError as exc:
        return False, ['manifest unreadable: ' + str(exc)]
    manifest_key = sha_bytes(manifest_bytes).lower()
    try:
        batch = json.loads(manifest_bytes.decode('utf-8-sig'))
    except Exception as exc:
        return False, ['manifest malformed: ' + str(exc)]
    if not isinstance(batch, dict):
        return False, ['manifest is not an object']
    files_declared = batch.get('files')
    if not isinstance(files_declared, dict) or not files_declared:
        return False, ['manifest files{} binding missing']
    actual_files = {}
    for name, expected in files_declared.items():
        if Path(str(name)).name != str(name):
            reasons.append('unsafe manifest filename: ' + str(name))
            continue
        path = staged_dir / str(name)
        if not path.is_file():
            reasons.append('staged file missing: ' + str(name))
            continue
        actual = sha_file(path)
        if str(expected).lower() != actual.lower():
            reasons.append('staged file hash differs from manifest binding: ' + str(name))
        actual_files[str(name)] = actual.lower()
    if reasons:
        return False, reasons
    jobs = batch.get('jobs')
    if not isinstance(jobs, list) or len(jobs) != 1:
        return False, ['manifest must contain exactly one job']
    job = jobs[0]
    try:
        validate_stage1_manifest(batch, actual_files, job, manifest_path)
    except Exception as exc:
        reasons.append('manifest contract: ' + str(exc))
        return False, reasons
    profile = resolve_stage1_profile_for_batch(batch)
    # Recompute actual source anchor and deck bytes from staged bytes.
    try:
        source_bytes = (staged_dir / str(job['user_subroutine'])).read_bytes()
        verify_source_bytes(source_bytes, expected_sha=profile['uel_sha256'], expected_anchor=profile['uel_anchor_sha256'])
    except Exception as exc:
        reasons.append('staged source: ' + str(exc))
    try:
        deck_bytes = (staged_dir / str(job['input'])).read_bytes()
        require(sha_bytes(deck_bytes) == HOLD_DECK_SHA,
                'staged launched deck is not the exact hold-only deck bytes')
    except Exception as exc:
        reasons.append('staged deck: ' + str(exc))
    if reasons:
        return False, reasons
    # Four controller-written contract files.
    contract = {}
    for fname in CONTRACT_FILES:
        path = staged_dir / fname
        if not path.is_file():
            reasons.append('T1: missing contract file ' + fname)
            continue
        contract[fname] = path.read_bytes()
    if reasons:
        return False, reasons
    # Controller contract bytes must equal the deterministic rendering for the
    # exact authorized stage-1 attempt.
    rendered, rendered_fields = render_stage1_contract_files(profile=profile)
    if require_controller_contract_bytes:
        for fname, raw in rendered.items():
            if contract.get(fname) != raw:
                reasons.append('T1: contract file is not the controller-rendered '
                               'stage-1 bytes: ' + fname)
        if reasons:
            return False, reasons
    try:
        desc_fields = parse_descriptor(contract['cb_exec_mode_v3.txt'])
        auth_fields = parse_auth(contract['cb_attempt_auth_v1.txt'])
        fields = dict(rendered_fields)
        fields.update(auth_fields)
        fields.update(desc_fields)
        fields['auth_id'] = auth_fields.get('auth_id')
        # keep numeric fields parsed as ints for validator comparisons
        fields['nphys'] = int(fields.get('nphys', -1))
        fields['marker_bytes'] = int(fields.get('marker_bytes', -1))
        fields['hold_step'] = int(fields.get('hold_step', -1))
        fields['hold_inc'] = int(fields.get('hold_inc', -1))
    except Exception as exc:
        return False, ['bundle parse failed: ' + str(exc)]
    bundle = {'stage': 1, 'contract': contract, 'fields': fields}
    # Trust root ledger section.
    if ledger_section is None and gate_root is not None:
        ledger_path = Path(gate_root) / 'project_coordination/MODE1_EXECUTION_LEDGER.json'
        try:
            data = json.loads(ledger_path.read_text(encoding='utf-8-sig'))
            ledger_section = data.get(TRUST_ROOT_SECTION_KEY)
        except Exception as exc:
            return False, ['controller ledger unreadable: ' + str(exc)]
    ledger = TrustRootLedger(ledger_section)
    if out_of_band_digest is None and claimed_digest is None:
        # Fail closed: the trust root digest must be supplied out-of-band.
        return False, ['T0: out-of-band controller ledger digest required']
    ok, why = validate_bundle(
        bundle, ledger, out_of_band_digest, claimed_digest,
        allowed_stages=(1,), expected_manifest_sha256=manifest_key,
        expected_job=profile['stage_job'], profile=profile)
    reasons.extend(why)
    return (len(reasons) == 0), reasons


# ---------------------------------------------------------------------------
# controller contract-file emission CLI (used by Submit-Mode1Batch candidate)
# ---------------------------------------------------------------------------
def _ledger_from_root(root):
    ledger_path = Path(root) / 'project_coordination/MODE1_EXECUTION_LEDGER.json'
    require(ledger_path.is_file(), 'Controller execution ledger missing: ' + str(ledger_path))
    data = json.loads(ledger_path.read_text(encoding='utf-8-sig'))
    require(isinstance(data, dict), 'Malformed controller execution ledger')
    return data


def emit_contract_files(manifest_path, reservation_id, out_dir, root):
    """Emit the four contract files for an AUTHORIZED stage-1 reservation.

    Verifies the issued trust-root record against the live manifest bytes and
    the exact reservation identity before writing anything.
    """
    manifest_path = Path(manifest_path)
    out_dir = Path(out_dir)
    manifest_bytes = manifest_path.read_bytes()
    manifest_key = sha_bytes(manifest_bytes).lower()
    batch = json.loads(manifest_bytes.decode('utf-8-sig'))
    files_declared = batch.get('files') or {}
    actual_files = {}
    for name in files_declared:
        path = manifest_path.parent / str(name)
        require(path.is_file(), 'Staged file missing: ' + str(name))
        actual_files[str(name)] = sha_file(path).lower()
    require(len(batch.get('jobs') or []) == 1, 'Exactly one stage-1 job required')
    profile = resolve_stage1_profile_for_batch(batch)
    validate_stage1_manifest(batch, actual_files, batch['jobs'][0], manifest_path)
    data = _ledger_from_root(root)
    ledger = TrustRootLedger.from_gate_ledger_data(data, create=False)
    require_no_ambiguity = assert_no_ambiguous_transaction(data)
    record = ledger.record_for(profile['auth_id'])
    require(record is not None, 'No controller-issued stage-1 authorization record for ' + profile['auth_id'])
    require(record.get('stage') == 1, 'Authorization is not for stage 1')
    require(str(record.get('manifest_sha256') or '').lower() == manifest_key,
            'Authorization is not bound to this exact stage-1 manifest')
    require(record.get('reservation_id') == reservation_id,
            'Authorization is not bound to this exact reservation')
    require(record.get('status') == 'ISSUED',
            'Authorization status is not ISSUED (consumed/ambiguous refused)')
    txn = ledger.transaction_for(auth_id=profile['auth_id'])
    require(txn is not None and txn.get('state') == 'AUTHORIZATION_ISSUED'
            and txn.get('reservation_id') == reservation_id
            and str(txn.get('manifest_sha256') or '').lower() == manifest_key,
            'Submission transaction does not bind this exact reservation/manifest')
    files, fields = render_stage1_contract_files(profile=profile)
    for name, raw in files.items():
        require(record.get('contract_file_sha256', {}).get(name) == sha_bytes(raw),
                'Rendered contract file differs from issued digest: ' + name)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = {}
    for name, raw in files.items():
        path = out_dir / name
        path.write_bytes(raw)
        written[name] = {'sha256': sha_bytes(raw), 'bytes': len(raw)}
    return {'ok': True, 'auth_id': profile['auth_id'], 'attempt': profile['attempt'],
            'reservation_id': reservation_id, 'manifest_sha256': manifest_key,
            'files': written}


def _main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description='RC03 V4 stage-1 trust-root helper')
    parser.add_argument('--emit-contract-files', action='store_true')
    parser.add_argument('--manifest')
    parser.add_argument('--reservation')
    parser.add_argument('--out-dir')
    parser.add_argument('--root')
    args = parser.parse_args(argv)
    if args.emit_contract_files:
        try:
            result = emit_contract_files(args.manifest, args.reservation,
                                         args.out_dir, args.root)
        except Exception as error:
            print(json.dumps({'ok': False, 'reason': str(error)}))
            return 1
        print(json.dumps(result, sort_keys=True))
        return 0
    print(json.dumps({'ok': False, 'reason': 'Missing RC03 V4 stage-1 action'}))
    return 1


if __name__ == '__main__':
    sys.exit(_main())
