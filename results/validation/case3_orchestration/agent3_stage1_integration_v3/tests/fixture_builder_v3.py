#!/usr/bin/env python
"""Isolated sandbox fixtures for the integrated RC03 V4 stage-1 qualification (V3).

INT-07 (ORCH56): every staged file is an INDEPENDENT COPY (shutil.copy2).  No
hardlink is ever created for a fixture that can overwrite file content; the
helper records the source/fixture inode pair so the harness can prove isolation.

All manipulation happens inside temporary sandboxes under the package evidence
directory or the OS temp dir; the repository's immutable decks, UEL sources and
canonical ledgers are never written.
"""
import copy
import hashlib
import json
import os
import pathlib
import shutil

import stage1_manifest_builder_v3 as B

REPO = B.REPO
QDIR = B.QDIR

PACKAGE_MANIFEST = QDIR / 'manifest' / 'STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V1.json'
PACKAGE_PBS = QDIR / 'staged' / B.PBS_NAME


def sha_file(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest().upper()


def sha_text(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _copy_isolated(src, dst):
    src = pathlib.Path(src)
    dst = pathlib.Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    shutil.copy2(str(src), str(dst))
    return {
        'source': str(src),
        'fixture': str(dst),
        'source_inode': os.stat(str(src)).st_ino,
        'fixture_inode': os.stat(str(dst)).st_ino,
        'independent_copy': os.stat(str(src)).st_ino != os.stat(str(dst)).st_ino,
        'source_nlink': os.stat(str(src)).st_nlink,
        'fixture_nlink': os.stat(str(dst)).st_nlink,
    }


def _write_isolated(dst, data):
    dst = pathlib.Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    dst.write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))
    return {'source': None, 'fixture': str(dst),
            'fixture_inode': os.stat(str(dst)).st_ino,
            'independent_copy': True,
            'fixture_nlink': os.stat(str(dst)).st_nlink}


def package_manifest_dict():
    return json.loads(PACKAGE_MANIFEST.read_text(encoding='utf-8'))


def package_manifest_bytes():
    return PACKAGE_MANIFEST.read_bytes()


def build_sandbox(base_dir, label='sb', batch_mutator=None, files_mutator=None,
                  pbs_text=None, pkg_relpath=None, manifest_dict=None,
                  manifest_name=None):
    """Create a self-contained sandbox root with independent staged copies."""
    base = pathlib.Path(base_dir) / label
    root = base / 'repo'
    pkg_rel = pkg_relpath or 'models/pandey_kumar_mode1/329_agent6_c00_pipeline/rc03v4_stage1_v3_contract'
    pkg = root / pkg_rel
    coord = root / 'project_coordination'
    pkg.mkdir(parents=True, exist_ok=True)
    coord.mkdir(parents=True, exist_ok=True)

    isolation = {}
    isolation['hold'] = _copy_isolated(REPO / B.HOLD_DECK_REL, pkg / B.HOLD_NAME)
    isolation['uel'] = _copy_isolated(REPO / B.V4_SOURCE_REL, pkg / B.V4_NAME)
    isolation['notify'] = _copy_isolated(REPO / B.NOTIFY_REL, pkg / B.NOTIFY_NAME)
    isolation['pbs'] = _write_isolated(
        pkg / B.PBS_NAME,
        (pbs_text if pbs_text is not None
         else PACKAGE_PBS.read_text(encoding='utf-8')).encode('utf-8'))

    files = {
        B.HOLD_NAME: sha_file(pkg / B.HOLD_NAME).lower(),
        B.V4_NAME: sha_file(pkg / B.V4_NAME).lower(),
        B.PBS_NAME: sha_file(pkg / B.PBS_NAME).lower(),
        B.NOTIFY_NAME: sha_file(pkg / B.NOTIFY_NAME).lower(),
    }
    if files_mutator is not None:
        files = files_mutator(dict(files), pkg)

    batch = copy.deepcopy(manifest_dict if manifest_dict is not None else package_manifest_dict())
    batch['files'] = dict(files)
    if batch_mutator is not None:
        batch = batch_mutator(batch, pkg)
    if batch is None:
        batch = copy.deepcopy(manifest_dict if manifest_dict is not None else package_manifest_dict())
        batch['files'] = dict(files)

    mname = manifest_name or 'STAGE1_HOLD_DATACHECK_MANIFEST_V1.json'
    manifest_path = pkg / mname
    manifest_raw = (json.dumps(batch, indent=1, sort_keys=True) + '\n').encode('utf-8')
    isolation['manifest'] = _write_isolated(manifest_path, manifest_raw)
    key = hashlib.sha256(manifest_raw).hexdigest().lower()
    return {
        'base': base,
        'root': root,
        'pkg': pkg,
        'coord': coord,
        'manifest_path': manifest_path,
        'manifest_key': key,
        'manifest_bytes': manifest_raw,
        'batch': batch,
        'files': files,
        'job': batch['jobs'][0],
        'pbs_path': pkg / B.PBS_NAME,
        'hold_path': pkg / B.HOLD_NAME,
        'source_path': pkg / B.V4_NAME,
        'job_name': B.JOB_NAME,
        'isolation': isolation,
    }


def preflight_proof(sandbox, trust_root_module):
    """Flattened offline preflight proof bound to the exact sandbox bytes.

    Mirrors the structure produced by preflight_package49_authorization.check()
    for the RC03 V4 stage-1 adapter; the live scheduler/notification probes are
    NOT executed offline (0 SSH, 0 qstat, 0 qsub).
    """
    from datetime import datetime, timezone
    expected = trust_root_module.stage1_preflight_binding_expected()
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
        'contract_files': list(trust_root_module.CONTRACT_FILES),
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
        'adapter_contract': trust_root_module.RC03V4_STAGE1_ADAPTER,
        'datacheck_verified': 'RC03V4_STAGE1_READY',
        'offline_synthetic_proof': True,
        'live_scheduler_contacted': False,
    }
