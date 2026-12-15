# -*- coding: utf-8 -*-
"""PBS-side verifier for the Case 3 STANDALONE SOLVE external-predecessor binding.

Agent 3, CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_BINDING_V1 (iter42
ORCH42-03 / HND-C22R-C07RECON-20261215-001 clarification 1).

The PBS launch path calls this module BEFORE the solver launch and aborts
(exit 89, fail-closed) on any missing, stale, unrelated or modified evidence:

  * the engine-deployed ``M1_MC_C3_SOLVE_BINDING.json`` is opened O_NOFOLLOW
    and parsed from the same descriptor that was hashed;
  * the binding must be the one produced for EXACTLY this manifest
    (``manifest_sha256``), this job id and the engine reservation pattern
    ``RES-M1C3-N2-<manifest[:12]>-<job_id>``;
  * the executed attempt deck/UEL copies must hash to the manifest pins and
    the frozen UEL ``CE8D5EDC...``;
  * the accepted external predecessor receipt bytes must hash to the pinned
    receipt hash and carry the pinned PBS job id, reservation identity,
    deck/UEL hashes, executed manifest identity and accepted datacheck
    evidence;
  * the scientific review evidence bytes must hash to the binding's
    ``expected_scientific_review_sha256`` and be bound to this exact manifest,
    the Decision A correlation and the same accepted predecessor;
  * the one-shot allowance identity and every external-predecessor pin must
    agree across manifest, binding, receipt and review AND against the exact
    pins compiled into this module (a crafted manifest cannot relax them).

Pure standard library so the identical module runs in the PBS bash runtime and
under the offline qualification harness. It contains NO abaqus launch code.
"""

import argparse
import hashlib
import json
import os
import stat
import sys

FROZEN_UEL = 'CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6'
STANDALONE_CONTRACT = 'CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1'
# Small JSON evidence files (manifest/binding/review/receipt) are bounded at
# 1 MiB; executed deck/UEL attempt copies are bounded at 512 MiB (the frozen
# C07 fresh-receiver deck is multi-megabyte).
MAX_DOC_BYTES = 1024 * 1024
MAX_ARTIFACT_BYTES = 512 * 1024 * 1024

# Exact pinned predecessor contracts (mirrors mode1_execution_gate.py /
# preflight_package49_authorization.py; the offline qualification test asserts
# identical values across all three modules).
STANDALONE_PINS = {
    'C07': {
        'adapter': 'mode1-qualified-batch-v2',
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


def sha256_upper(data):
    return hashlib.sha256(data).hexdigest().upper()


def _read_regular(path, max_bytes=MAX_DOC_BYTES):
    """O_NOFOLLOW regular-file read: hash and parse the same bytes."""
    flags = os.O_RDONLY | getattr(os, 'O_CLOEXEC', 0)
    if hasattr(os, 'O_BINARY'):
        flags |= os.O_BINARY
    if hasattr(os, 'O_NOFOLLOW'):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError('not a regular file: %s' % path)
        if st.st_size > max_bytes:
            raise ValueError('file exceeds %d bytes: %s' % (max_bytes, path))
        chunks = []
        total = 0
        while True:
            block = os.read(fd, 1024 * 1024)
            if not block:
                break
            total += len(block)
            if total > max_bytes:
                raise ValueError('file grew beyond limit: %s' % path)
            chunks.append(block)
        return b''.join(chunks)
    finally:
        os.close(fd)


def _load_json(path, max_bytes=MAX_DOC_BYTES):
    raw = _read_regular(path, max_bytes)
    return json.loads(raw.decode('utf-8')), raw, sha256_upper(raw)


def verify(attempt_dir, manifest_path, binding_path, inp_path, uel_path, review_path, receipt_path):
    """Fail-closed verification; returns {'ok': bool, 'reasons': [...]}."""
    reasons = []

    def fail(message):
        reasons.append(message)

    result = {'ok': False, 'reasons': reasons, 'reservation_id': None,
              'binding_sha256': None, 'manifest_sha256': None,
              'review_sha256': None, 'receipt_sha256': None,
              'inp_sha256': None, 'uel_sha256': None, 'attempt_dir': attempt_dir}

    try:
        manifest, _mraw, manifest_sha = _load_json(manifest_path)
    except Exception as exc:  # noqa: BLE001 - fail closed on any read error
        fail('staged manifest unreadable: %s' % exc)
        return result
    result['manifest_sha256'] = manifest_sha
    if not isinstance(manifest, dict):
        fail('staged manifest is not a JSON object')
        return result

    try:
        binding, _braw, binding_sha = _load_json(binding_path)
    except Exception as exc:  # noqa: BLE001
        fail('binding missing or unreadable: %s' % exc)
        return result
    result['binding_sha256'] = binding_sha
    if not isinstance(binding, dict):
        fail('binding is not a JSON object')
        return result

    contract = manifest.get('standalone_solve_contract')
    contract_key = str(manifest.get('standalone_solve_contract_key') or '').strip()
    if contract != STANDALONE_CONTRACT:
        fail('manifest does not opt in to the standalone SOLVE contract')
        return result
    if contract_key not in STANDALONE_PINS:
        fail('manifest standalone_solve_contract_key is not a pinned contract identity')
        return result
    pin = STANDALONE_PINS[contract_key]

    jobs = manifest.get('jobs') or []
    if len(jobs) != 1:
        fail('manifest does not contain exactly one job')
        return result
    job = jobs[0]
    job_id = str(job.get('id') or '')
    if job.get('job_kind') != 'SOLVE' or job.get('depends_on') != []:
        fail('manifest job is not a standalone SOLVE with depends_on=[]')
    if manifest.get('adapter') != pin['adapter']:
        fail('manifest adapter is not mode1-qualified-batch-v2')
    if manifest.get('external_predecessor_required') is not True:
        fail('manifest external_predecessor_required is not true')
    if manifest.get('max_submissions') != 1 or job.get('max_submissions') != 1 \
            or manifest.get('automatic_retry') is not False \
            or manifest.get('allowance_max_submissions') != 1:
        fail('manifest is not one-shot with automatic_retry=false')

    # ---- Attempt copy hashes (executed deck / UEL) -------------------------
    try:
        inp_sha = sha256_upper(_read_regular(inp_path, MAX_ARTIFACT_BYTES))
        uel_sha = sha256_upper(_read_regular(uel_path, MAX_ARTIFACT_BYTES))
    except Exception as exc:  # noqa: BLE001
        fail('attempt input/UEL unreadable: %s' % exc)
        return result
    result['inp_sha256'] = inp_sha
    result['uel_sha256'] = uel_sha

    files = manifest.get('files') or {}
    if inp_sha != pin['input_sha256'].upper():
        fail('attempt input hash differs from the pinned immutable deck')
    if inp_sha != str(manifest.get('input_sha256') or '').upper():
        fail('attempt input hash differs from manifest input_sha256 pin')
    if str(files.get(job.get('input')) or '').upper() != inp_sha:
        fail('attempt input hash differs from manifest files pin')
    if uel_sha != FROZEN_UEL:
        fail('attempt UEL is not the frozen CE8D5EDC UEL')
    if uel_sha != pin['uel_sha256'].upper():
        fail('attempt UEL hash differs from the pinned UEL')
    if uel_sha != str(manifest.get('uel_sha256') or '').upper():
        fail('attempt UEL hash differs from manifest uel_sha256 pin')
    if str(files.get(job.get('user_subroutine')) or '').upper() != uel_sha:
        fail('attempt UEL hash differs from manifest files pin')

    # ---- Binding identity / reservation anchor -----------------------------
    if binding.get('standalone_contract') != STANDALONE_CONTRACT:
        fail('binding standalone_contract mismatch')
    if str(binding.get('manifest_sha256') or '').upper() != manifest_sha:
        fail('binding manifest_sha256 does not match the staged manifest bytes')
    if str(binding.get('job_id') or '') != job_id:
        fail('binding job_id does not match the manifest job')
    expected_reservation = 'RES-M1C3-N2-%s-%s' % (manifest_sha[:12].upper(), job_id)
    if str(binding.get('solve_reservation_id') or '') != expected_reservation:
        fail('binding solve_reservation_id is not the engine-issued reservation for this manifest/job')
    result['reservation_id'] = str(binding.get('solve_reservation_id') or '') or None
    if str(binding.get('inp_sha256') or '').upper() != inp_sha:
        fail('binding inp_sha256 mismatch')
    if str(binding.get('uel_sha256') or '').upper() != uel_sha:
        fail('binding uel_sha256 mismatch')

    # ---- Accepted external predecessor receipt -----------------------------
    try:
        receipt, _rraw, receipt_sha = _load_json(receipt_path)
    except Exception as exc:  # noqa: BLE001
        fail('accepted predecessor receipt missing or unreadable: %s' % exc)
        return result
    result['receipt_sha256'] = receipt_sha
    if receipt_sha != pin['predecessor_receipt_sha256'].upper():
        fail('accepted predecessor receipt bytes differ from the pinned receipt')
    if receipt_sha != str(manifest.get('external_predecessor_receipt_sha256') or '').upper():
        fail('accepted predecessor receipt bytes differ from the manifest pin')
    if str(binding.get('external_predecessor_receipt_sha256') or '').upper() != receipt_sha:
        fail('binding external_predecessor_receipt_sha256 mismatch')
    if str(files.get(pin['predecessor_receipt_file']) or '').upper() != receipt_sha:
        fail('manifest files pin for the accepted predecessor receipt mismatch')
    ev = receipt.get('evidence') or {}
    pbs_pin = pin['external_predecessor_pbs_job_id']
    res_pin = pin['external_predecessor_reservation']
    exec_prefix = pin['external_predecessor_executed_manifest_prefix'].upper()
    executed = receipt.get('executed_package') or {}
    if str(receipt.get('pbs_job_id') or '') != pbs_pin:
        fail('accepted predecessor receipt PBS job id mismatch')
    if str(ev.get('reservation') or '') != res_pin:
        fail('accepted predecessor receipt reservation mismatch')
    if str(receipt.get('deck_sha256') or '').upper() != inp_sha:
        fail('accepted predecessor receipt deck hash mismatch')
    if str(receipt.get('uel_sha256') or '').upper() != uel_sha:
        fail('accepted predecessor receipt UEL hash mismatch')
    if str(executed.get('manifest_sha256') or '').upper() \
            != pin['external_predecessor_executed_manifest_sha256'].upper():
        fail('accepted predecessor receipt executed manifest mismatch')
    if not str(executed.get('manifest_sha256') or '').upper().startswith(exec_prefix):
        fail('accepted predecessor receipt executed manifest prefix mismatch')
    if str(ev.get('dat_sha256') or '').upper() != pin['predecessor_dat_sha256'].upper():
        fail('accepted predecessor receipt DAT evidence hash mismatch')
    if ev.get('rc') != 0 or ev.get('banner') != 'ANALYSIS DATACHECK COMPLETE':
        fail('accepted predecessor receipt is not an accepted datacheck')
    if 'DATACHECK_PASSED' not in str(receipt.get('classification') or ''):
        fail('accepted predecessor datacheck classification missing')
    if (receipt.get('accounting') or {}).get('ledger_reconciled') is not True:
        fail('accepted predecessor receipt is not reconciled')
    if str(manifest.get('external_predecessor_pbs_job_id') or '') != pbs_pin:
        fail('manifest external_predecessor_pbs_job_id mismatch')
    if str(manifest.get('external_predecessor_reservation') or '') != res_pin:
        fail('manifest external_predecessor_reservation mismatch')
    if str(manifest.get('external_predecessor_executed_manifest') or '').upper() != exec_prefix:
        fail('manifest external_predecessor_executed_manifest mismatch')
    if str(manifest.get('external_predecessor_compliance_classification') or '') \
            != pin['external_predecessor_compliance_classification']:
        fail('manifest external predecessor compliance classification mismatch')
    if str(manifest.get('external_predecessor_receipt_file') or '') != pin['predecessor_receipt_file']:
        fail('manifest external predecessor receipt file mismatch')
    if str(binding.get('external_predecessor_pbs_job_id') or '') != pbs_pin:
        fail('binding external_predecessor_pbs_job_id mismatch')
    if str(binding.get('external_predecessor_reservation') or '') != res_pin:
        fail('binding external_predecessor_reservation mismatch')
    if str(binding.get('external_predecessor_executed_manifest') or '').upper() != exec_prefix:
        fail('binding external_predecessor_executed_manifest mismatch')

    # ---- Scientific review evidence ---------------------------------------
    try:
        review, _vraw, review_sha = _load_json(review_path)
    except Exception as exc:  # noqa: BLE001
        fail('scientific review evidence missing or unreadable: %s' % exc)
        return result
    result['review_sha256'] = review_sha
    if str(binding.get('expected_scientific_review_sha256') or '').upper() != review_sha:
        fail('scientific review bytes differ from the binding expected_scientific_review_sha256')
    if review.get('scientific_review') != 'PASS':
        fail('scientific review has not passed')
    if str(review.get('batch_manifest_sha256') or '').lower() != manifest_sha.lower():
        fail('scientific review is not bound to this exact manifest')
    if review.get('terminal_exit_status') != 0:
        fail('scientific review terminal exit status invalid')
    if not review.get('reviewed_by') or not review.get('evidence_report'):
        fail('scientific review provenance incomplete')
    corr = pin['authorization_correlation_id']
    if str(manifest.get('authorization_correlation_id') or '') != corr:
        fail('manifest authorization_correlation_id mismatch')
    if str(review.get('authorization_correlation_id') or '') != corr:
        fail('scientific review Decision A correlation mismatch')
    if str(binding.get('authorization_correlation_id') or '') != corr:
        fail('binding authorization_correlation_id mismatch')
    if str(review.get('predecessor_pbs_job_id') or '') != pbs_pin:
        fail('scientific review predecessor PBS job id mismatch')
    if str(review.get('predecessor_reservation_id') or '') != res_pin:
        fail('scientific review predecessor reservation mismatch')
    if str(review.get('datacheck_receipt_sha256') or '').upper() != receipt_sha:
        fail('scientific review is not bound to the accepted predecessor receipt hash')
    if not str(review.get('external_predecessor_executed_manifest') or '').upper().startswith(exec_prefix):
        fail('scientific review executed-manifest identity mismatch')
    thresholds = manifest.get('dependency_thresholds') or {}
    metrics = review.get('metrics') or {}
    if not thresholds:
        fail('manifest declares no scientific dependency thresholds')
    for name, limit in thresholds.items():
        try:
            value = float(metrics[name])
        except (KeyError, TypeError, ValueError):
            fail('scientific review metric missing: %s' % name)
            continue
        if value != value or value in (float('inf'), float('-inf')) or value < 0 or value > float(limit):
            fail('failed quantitative criterion: %s' % name)
    required_state = manifest.get('required_state_checks') or []
    if not required_state:
        fail('manifest declares no required state checks')
    for name in required_state:
        if (review.get('state_checks') or {}).get(name) is not True:
            fail('state preservation unverified: %s' % name)
    hashes = review.get('evidence_hashes') or {}
    if not hashes:
        fail('scientific review carries no hashed evidence')
    expected_hashes = {
        'inp': inp_sha,
        'uel': uel_sha,
        'dat': pin['predecessor_dat_sha256'].upper(),
        'receipt': receipt_sha,
    }
    for key, expected in expected_hashes.items():
        if str(hashes.get(key) or '').upper() != expected:
            fail('scientific review evidence_hashes[%s] mismatch' % key)

    # ---- One-shot allowance identity --------------------------------------
    if str(manifest.get('allowance_id') or '') != pin['allowance_id']:
        fail('manifest allowance_id mismatch')
    if str(binding.get('allowance_id') or '') != pin['allowance_id']:
        fail('binding allowance_id mismatch')

    result['ok'] = len(reasons) == 0
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='Case 3 standalone SOLVE external-predecessor binding verifier (no launch)')
    parser.add_argument('--attempt-dir', required=True)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--binding', required=True)
    parser.add_argument('--inp', required=True)
    parser.add_argument('--uel', required=True)
    parser.add_argument('--review', required=True)
    parser.add_argument('--receipt', required=True)
    parser.add_argument('--identity-out', default=None)
    args = parser.parse_args(argv)
    result = verify(args.attempt_dir, args.manifest, args.binding, args.inp,
                    args.uel, args.review, args.receipt)
    text = json.dumps(result, indent=2, sort_keys=True)
    if args.identity_out:
        tmp = args.identity_out + '.tmp'
        with open(tmp, 'w', encoding='utf-8', newline='\n') as stream:
            stream.write(text + '\n')
        os.replace(tmp, args.identity_out)
    print(text)
    if not result['ok']:
        print('C3_STANDALONE_SOLVE_BINDING_REJECTED reasons=%d' % len(result['reasons']))
        return 89
    print('C3_STANDALONE_SOLVE_BINDING_VERIFIED reservation=%s' % result['reservation_id'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
