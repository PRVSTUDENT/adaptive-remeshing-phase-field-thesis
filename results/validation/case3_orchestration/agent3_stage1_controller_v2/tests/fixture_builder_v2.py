#!/usr/bin/env python
"""Clearly-labelled synthetic RC03 V4 stage-1 fixtures for offline qualification.

These fixtures use the REAL immutable hold-only deck bytes and the REAL frozen
RC03 V4 source bytes (hash-verified), while the manifest and PBS script are
explicitly synthetic (record name SYNTHETIC_RC03_V4_STAGE1_CONTRACT_FIXTURE_V2).
They stand in for Agent 6's corrected versioned stage-1 manifest, which is not
yet available; no corrected-manifest hash is fabricated or assumed.
"""
import hashlib
import json
import os
import pathlib
import shutil

REPO = pathlib.Path(__file__).resolve().parents[5]
QDIR = pathlib.Path(__file__).resolve().parents[1]

HOLD_DECK = REPO / 'models/pandey_kumar_mode1/329_agent6_c00_pipeline/hold_only_deck/PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp'
SOURCE_DECK = REPO / 'models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/PK_METHOD_C_CASE3_CYCLE7.inp'
V4_SOURCE = REPO / 'models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for'
NOTIFY = REPO / 'scripts/hpc/notify_mode1_submitted.sh'

HOLD_NAME = 'PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp'
SOURCE_NAME = 'PK_METHOD_C_CASE3_CYCLE7.inp'
V4_NAME = 'f42_mixed_uel_restart_aware_rc03_v4.for'
PBS_NAME = 'submit_M1_RC03V4_S1_HOLD_DC.pbs'
RUN_DIR = '/scratchtemp/pr21vyci/runs/mode1_a6_v4_stage1'
JOB_NAME = 'c3_c07q_a1_s1_hold_dc'

UEL_SHA = '92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F'
UEL_ANCHOR = '05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA'
SOURCE_DECK_SHA = '684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366'
HOLD_DECK_SHA = '64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E'
MESH_SHA = 'A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97'
ADAPTER = 'mode1-rc03v4-stage1-qualification-v1'
TECH_STAGE = 'RC03_V4_STAGE1_HOLD_DATACHECK'
CONTRACT_ID = 'RC03_V4_STAGE1_EXACT_BINDING_V1'
CAMPAIGN = 'C3_C07_HOLD_GATE_QUALIFICATION_V1'
OPERATION = 'A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4'


def sha_file(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest().upper()


def sha_text(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def canonical_command():
    return ('powershell -NoProfile -ExecutionPolicy Bypass -File '
            '.\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand '
            '"qsub -q entry_imfdfkmq ' + RUN_DIR + '/' + PBS_NAME + '"')


def _stage_file(src, dst):
    # Always copy: a hardlink would let a negative-test mutation overwrite the
    # immutable repository file in place. Copies keep production bytes safe.
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(src), str(dst))


PBS_TEXT = """#!/bin/bash
#PBS -N c3_c07q_a1_s1_hold_dc
#PBS -q entry_imfdfkmq
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de
#PBS -l select=1:ncpus=1:mem=16gb
#PBS -l walltime=00:30:00
#PBS -r n
set -euo pipefail
cd "${RUN_DIR}"
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
"""


def make_base_batch(files):
    command = canonical_command()
    job = {
        'id': JOB_NAME,
        'job_kind': 'DATACHECK',
        'input': HOLD_NAME,
        'user_subroutine': V4_NAME,
        'pbs': PBS_NAME,
        'cpus': 1,
        'memory_gb': 16,
        'walltime_hours': 0.5,
        'execution': 'single-rank serial',
        'queue': 'entry_imfdfkmq',
        'max_submissions': 1,
        'retry': False,
        'purpose': 'RC03 V4 stage-1 HOLD datacheck software and interface qualification only',
        'mpi': False,
        'smp': False,
        'depends_on': [],
        'command': command,
        'command_sha256': sha_text(' '.join(command.strip().split())),
    }
    return {
        'record': 'SYNTHETIC_RC03_V4_STAGE1_CONTRACT_FIXTURE_V2',
        'synthetic_fixture': True,
        'synthetic_fixture_note': (
            'Clearly-labelled offline synthetic fixture standing in for Agent 6 '
            'corrected versioned stage-1 manifest; no corrected manifest hash is '
            'assumed. Uses real immutable hold-only deck and RC03 V4 source bytes.'),
        'adapter': ADAPTER,
        'technical_stage': TECH_STAGE,
        'stage1_qualification_contract': CONTRACT_ID,
        'scientific_scope': 'MODE1',
        'batch_name': 'MODE1_RC03V4_STAGE1_HOLD_DC_QUALIFICATION_V2',
        'campaign_id': CAMPAIGN,
        'operation_id': OPERATION,
        'stage': 1,
        'stage_kind': 'HOLD_DATACHECK',
        'stage_job_name': JOB_NAME,
        'uel_sha256': UEL_SHA,
        'uel_content_anchor_sha256': UEL_ANCHOR,
        'source_model_deck_sha256': SOURCE_DECK_SHA,
        'launched_deck_sha256': HOLD_DECK_SHA,
        'canonical_mesh_inventory_sha256': MESH_SHA,
        'nphys': 16335,
        'schema': 'A6CBSTATE_v2',
        'marker_bytes': 4,
        'remote_run_dir': RUN_DIR,
        'max_submissions': 1,
        'automatic_retry': False,
        'acceptance': 'RC03 V4 stage-1 HOLD datacheck acceptance AC1-1..AC1-5',
        'acceptance_criteria': [
            'AC1-1: datacheck completes; .dat/.msg contain no error line and no A6-FATAL line.',
            'AC1-2: log records A6-MODE mode=1 job=c3_c07q_a1_s1_hold_dc pred=NONE nphys=16335 and resolved descriptor path.',
            'AC1-3: log records whether UEXTERNALDB ran at LOP=0/1/3.',
            'AC1-4: no snapshot and no receipt are produced by the datacheck.',
            'AC1-5: controller records sha256 of the four contract files and compiler environment in the stage receipt.',
        ],
        'execution_mode_contract': {
            'contract_id': CONTRACT_ID,
            'descriptor_file': 'cb_exec_mode_v3.txt',
            'controller_written': True,
            'required_files': [
                'cb_exec_mode_v3.txt',
                'cb_exec_mode_v3.sha256',
                'cb_attempt_auth_v1.txt',
                'cb_attempt_auth_v1.sha256',
            ],
        },
        'resources': {
            'ncpus': 1, 'cpus_abaqus_arg': 1, 'memory_gb_max': 16,
            'walltime': '00:30:00', 'nodes': 1, 'mpi': False, 'smp': False,
        },
        'files': files,
        'jobs': [job],
    }


def build_stage1_sandbox(base_dir, manifest_name='STAGE1_HOLD_DATACHECK_MANIFEST_V2.json',
                         batch_mutator=None, files_mutator=None):
    """Create a self-contained sandbox root with exact staged bytes + manifest."""
    base_dir = pathlib.Path(base_dir)
    root = base_dir / 'repo'
    pkg = root / 'models/pandey_kumar_mode1/329_agent6_c00_pipeline/rc03v4_stage1_v2_contract'
    coord = root / 'project_coordination'
    pkg.mkdir(parents=True, exist_ok=True)
    coord.mkdir(parents=True, exist_ok=True)
    _stage_file(HOLD_DECK, pkg / HOLD_NAME)
    _stage_file(V4_SOURCE, pkg / V4_NAME)
    _stage_file(NOTIFY, pkg / 'job_notifications.sh')
    (pkg / PBS_NAME).write_text(PBS_TEXT, encoding='utf-8')
    files = {
        HOLD_NAME: sha_file(pkg / HOLD_NAME).lower(),
        V4_NAME: sha_file(pkg / V4_NAME).lower(),
        PBS_NAME: sha_file(pkg / PBS_NAME).lower(),
        'job_notifications.sh': sha_file(pkg / 'job_notifications.sh').lower(),
    }
    if files_mutator is not None:
        files = files_mutator(dict(files), pkg)
    batch = make_base_batch(files)
    if batch_mutator is not None:
        batch = batch_mutator(batch, pkg)
    manifest_path = pkg / manifest_name
    manifest_bytes = (json.dumps(batch, indent=1, sort_keys=True) + '\n').encode('utf-8')
    manifest_path.write_bytes(manifest_bytes)
    key = hashlib.sha256(manifest_bytes).hexdigest().lower()
    return {
        'root': root, 'pkg': pkg, 'coord': coord,
        'manifest_path': manifest_path, 'manifest_key': key,
        'batch': batch, 'files': files, 'job': batch['jobs'][0],
        'pbs_path': pkg / PBS_NAME, 'hold_path': pkg / HOLD_NAME,
        'source_path': pkg / V4_NAME,
        'job_name': JOB_NAME,
    }


def build_preflight_proof(sandbox):
    """Flattened offline preflight proof bound to the sandbox package bytes."""
    from datetime import datetime, timezone
    tr = _load_trust_root()
    expected = tr.stage1_preflight_binding_expected()
    batch = sandbox['batch']
    files = sandbox['files']
    batch_spec_sha = hashlib.sha256(
        json.dumps(batch, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    dc = {
        'status': 'RC03V4_STAGE1_READY',
        'job_kind': 'DATACHECK',
        'input_sha256': files[sandbox['job']['input']],
        'dat_sha256': None,
        'rc03v4_stage1_binding': expected,
        'contract_files': list(tr.CONTRACT_FILES),
    }
    return {
        'passed': True,
        'pbs_email_verified': True,
        'telegram_verified': True,
        'candidate_manifest_sha256': sandbox['manifest_key'],
        'file_hashes': files,
        'batch_spec_sha256': batch_spec_sha,
        'checked_at': datetime.now(timezone.utc).isoformat(),
        'active_job_count': 0,
        'datachecks': {sandbox['job_name']: dc},
        'rc03v4_stage1_binding': expected,
        'adapter_contract': ADAPTER,
    }


def _load_trust_root():
    import importlib.util
    path = QDIR / 'deployable' / 'rc03v4_stage1_trust_root.py'
    spec = importlib.util.spec_from_file_location('rc03v4_stage1_trust_root_fixture', str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
