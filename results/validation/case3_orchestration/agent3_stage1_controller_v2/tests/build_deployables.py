#!/usr/bin/env python
"""Build the isolated RC03 V4 stage-1 controller candidate files.

Production `scripts/hpc/*` is READ-ONLY for this operation: this script copies
the three production baselines into `deployable/` and applies the reviewed
minimal RC03 V4 stage-1 adapter patches to the copies only.  The new module
`deployable/rc03v4_stage1_trust_root.py` is hand-authored and preserved
byte-for-byte.
"""
import hashlib
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
QDIR = HERE.parent
REPO = QDIR.parents[3]
DEPL = QDIR / "deployable"

BASELINES = {
    "mode1_execution_gate.py": "scripts/hpc/mode1_execution_gate.py",
    "preflight_package49_authorization.py": "scripts/hpc/preflight_package49_authorization.py",
    "Submit-Mode1Batch.ps1": "scripts/hpc/Submit-Mode1Batch.ps1",
}
BASELINE_SHA = {
    "mode1_execution_gate.py": "A859659AA37671B79C69D5EB6A185BABA8D02424BE56F4C455290A72CC2530E8",
    "preflight_package49_authorization.py": "53763DC70FF575758137770CEB63943FC9E06E6235B879044A7E5E6E6988476F",
    "Submit-Mode1Batch.ps1": "73982C55697B8F5D1C04B540A2B4AAB6F958578FC8AFDDACBBBA64D391BD5063",
}


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest().upper()


_NEWLINE = {}


def read_text(path):
    p = pathlib.Path(path)
    raw = p.read_bytes().decode("utf-8")
    _NEWLINE[str(p)] = "\r\n" if "\r\n" in raw else "\n"
    return raw.replace("\r\n", "\n")


def write_text(path, text):
    p = pathlib.Path(path)
    newline = _NEWLINE.get(str(p), "\n")
    body = text.replace("\r\n", "\n")
    if newline == "\r\n":
        body = body.replace("\n", "\r\n")
    p.write_bytes(body.encode("utf-8"))


def patch(text, old, new, count=1, label=""):
    found = text.count(old)
    if found != count:
        raise SystemExit("patch anchor mismatch (%s): expected %d got %d for %r"
                         % (label, count, found, old[:80]))
    return text.replace(old, new, count)


# ---------------------------------------------------------------------------
def build_gate():
    src = DEPL / "mode1_execution_gate.py"
    text = read_text(src)

    anchor = "CASE3_METHODC_ADAPTERS = ('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1')\n"
    insert = anchor + """
# ---------------------------------------------------------------------------
# RC03 V4 STAGE-1 EXACT EXPERIMENTAL QUALIFICATION ADAPTER (isolated revision).
# HND-C22R-ORCH55-20261215-001 W05/W06.  This candidate admits ONLY the exact
# proposed RC03 V4 stage-1 HOLD datacheck classification.  The trust-root and
# reservation binding implementation lives in the sibling isolated module
# rc03v4_stage1_trust_root.py and reuses this module's canonical once-only
# ledger file (project_coordination/MODE1_EXECUTION_LEDGER.json).
# ---------------------------------------------------------------------------
import importlib.util as _rc03v4_importlib_util
_RC03V4_TRUST_ROOT_PATH = Path(__file__).resolve().parent / 'rc03v4_stage1_trust_root.py'
_RC03V4_SPEC = _rc03v4_importlib_util.spec_from_file_location('rc03v4_stage1_trust_root', _RC03V4_TRUST_ROOT_PATH)
rc03v4 = _rc03v4_importlib_util.module_from_spec(_RC03V4_SPEC)
_RC03V4_SPEC.loader.exec_module(rc03v4)
RC03V4_STAGE1_ADAPTER = rc03v4.RC03V4_STAGE1_ADAPTER
RC03V4_STAGE1_TECHNICAL_STAGE = rc03v4.RC03V4_STAGE1_TECHNICAL_STAGE
"""
    text = patch(text, anchor, insert, label="gate constants/import")

    # validate_manifest adapter and technical stage lists
    text = patch(text,
                 "require(batch.get('adapter') in ('mode1-qualified-batch-v2', 'mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1', 'mode1-experimental-offset-v1', 'mode1-continuum-preanalysis-v1', 'mode1-uel-trace-v1', 'mode1-pdas-iterative-v1', 'mode1-experimental-irrev-v1', 'mode1-experimental-12dof-v1', 'mode1-experimental-staggered-v1', 'mode1-five-hole-amor-v1', 'mode1-five-hole-amor-v2', 'mode1-five-hole-staggered-v1', 'five-hole-qualified-batch-v1', 'mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1') and batch.get('scientific_scope') in ('MODE1', 'FIVE_HOLE'), 'Qualified manifest required')",
                 "require(batch.get('adapter') in ('mode1-qualified-batch-v2', 'mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1', 'mode1-experimental-offset-v1', 'mode1-continuum-preanalysis-v1', 'mode1-uel-trace-v1', 'mode1-pdas-iterative-v1', 'mode1-experimental-irrev-v1', 'mode1-experimental-12dof-v1', 'mode1-experimental-staggered-v1', 'mode1-five-hole-amor-v1', 'mode1-five-hole-amor-v2', 'mode1-five-hole-staggered-v1', 'five-hole-qualified-batch-v1', 'mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1', RC03V4_STAGE1_ADAPTER) and batch.get('scientific_scope') in ('MODE1', 'FIVE_HOLE'), 'Qualified manifest required')",
                 label="gate adapter list")
    text = patch(text,
                 "require(batch.get('technical_stage') in ('C1-0','C1-1','C1-2','CASE3_METHOD_C_N2','MODE1_BASELINE','EXPERIMENTAL_OFFSET','CONTINUUM_PREANALYSIS','UEL_TRACE','EXPERIMENTAL_IRREVERSIBLE','STAGGERED_SOLVER','FIVE_HOLE_AMOR','FIVE_HOLE_ADAPTED','FIVE_HOLE_CAUSAL_PILOT','PYTHON_COUPLED_NEWTON'), 'Outside active scientific stages')",
                 "require(batch.get('technical_stage') in ('C1-0','C1-1','C1-2','CASE3_METHOD_C_N2','MODE1_BASELINE','EXPERIMENTAL_OFFSET','CONTINUUM_PREANALYSIS','UEL_TRACE','EXPERIMENTAL_IRREVERSIBLE','STAGGERED_SOLVER','FIVE_HOLE_AMOR','FIVE_HOLE_ADAPTED','FIVE_HOLE_CAUSAL_PILOT','PYTHON_COUPLED_NEWTON', RC03V4_STAGE1_TECHNICAL_STAGE), 'Outside active scientific stages')",
                 label="gate technical stage list")

    anchor = "    is_method_c_demo = (batch.get('batch_name', '').startswith('MODE1_METHOD_C') or 'demo' in str(path).lower())\n"
    insert = anchor + """    is_rc03v4_stage1 = (batch.get('adapter') == RC03V4_STAGE1_ADAPTER)
    # Fail-closed: any RC03 V4 stage-1 marker without the isolated adapter must
    # never fall through to the frozen generic route.
    if (not is_rc03v4_stage1) and (
            batch.get('technical_stage') == RC03V4_STAGE1_TECHNICAL_STAGE
            or batch.get('stage1_qualification_contract') == rc03v4.RC03V4_STAGE1_CONTRACT_ID
            or any(str(name).endswith('f42_mixed_uel_restart_aware_rc03_v4.for') for name in files)
            or UEL_EXPERIMENTAL_RC03V4 in [str(v).lower() for v in files.values()]):
        require(False, 'RC03 V4 stage-1 classification requires the isolated experimental qualification adapter')
"""
    # define the constant next to the adapter constant block via a second insertion
    insert = insert.replace("    is_rc03v4_stage1 = (batch.get('adapter') == RC03V4_STAGE1_ADAPTER)",
                            "    UEL_EXPERIMENTAL_RC03V4 = rc03v4.UEL_SHA.lower()\n    is_rc03v4_stage1 = (batch.get('adapter') == RC03V4_STAGE1_ADAPTER)")
    text = patch(text, anchor, insert, label="gate is_rc03v4 predicate")

    anchor = "    if is_trace:\n"
    insert = """    if is_rc03v4_stage1:
        require(len(jobs) == 1 and batch.get('max_submissions') == 1,
                'RC03 V4 stage-1 requires exactly one job and one submission')
        rc03v4.validate_stage1_manifest(batch, files, jobs[0], path)
    elif is_trace:
"""
    text = patch(text, anchor, insert, label="gate adapter validation branch")

    text = patch(text,
                 "    require(batch.get('acceptance'),'Scientific acceptance criteria required')",
                 "    require(batch.get('acceptance') or (is_rc03v4_stage1 and batch.get('acceptance_criteria')),'Scientific acceptance criteria required')",
                 label="gate acceptance criteria")

    anchor = "        if is_five_hole_amor:\n"
    insert = """        if is_rc03v4_stage1:
            require(job['cpus'] == rc03v4.STAGE1_CPUS and job['memory_gb'] == rc03v4.STAGE1_MEMORY_GB
                    and job['walltime_hours'] == rc03v4.STAGE1_WALLTIME_HOURS
                    and job['execution'] == rc03v4.STAGE1_EXECUTION
                    and job['queue'] == rc03v4.STAGE1_QUEUE
                    and job.get('mpi', False) is False and job.get('smp', False) is False,
                    'RC03 V4 stage-1 exact resource envelope mismatch')
        elif is_five_hole_amor:
"""
    text = patch(text, anchor, insert, label="gate resource branch")

    # ---- prepare: preflight branch + no prior attempt ----
    anchor = "        elif batch.get('adapter') in ('mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1'):\n"
    insert = """        elif batch.get('adapter') == RC03V4_STAGE1_ADAPTER:
            rc03v4.require_stage1_preflight_proof(batch, proof, dc, files, job)
        elif batch.get('adapter') in ('mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1'):
"""
    text = patch(text, anchor, insert, label="gate prepare preflight branch")

    anchor = "        data=read_ledger(root)\n        named_job_ledger(data, root)\n"
    insert = """        data=read_ledger(root)
        named_job_ledger(data, root)
        if batch.get('adapter') == RC03V4_STAGE1_ADAPTER:
            rc03v4.assert_no_prior_stage1_attempt(data, manifest_key=key, batch=batch)
"""
    text = patch(text, anchor, insert, label="gate prepare prior-attempt guard")

    # ---- dependency_error: stage-1 readiness gate ----
    anchor = "    if not job.get('depends_on'):return None\n"
    insert = """    if batch.get('adapter') == RC03V4_STAGE1_ADAPTER:
        try:
            rc03v4.assert_dependency_ready(batch, key, job, read_ledger(root))
        except (ValueError, KeyError, TypeError) as error:
            return 'RC03 V4 stage-1 qualification invalid: ' + str(error)
        return None
    if not job.get('depends_on'):return None
"""
    text = patch(text, anchor, insert, label="gate dependency_error stage1")

    # ---- reserve: issue trust-root authorization atomically ----
    anchor = "            res_id = 'RES-M1C3-N2-%s-%s' % (key[:12].upper(), job['id'])\n            record.setdefault('reservations', {})[job['id']] = res_id\n"
    insert = """            res_id = 'RES-M1C3-N2-%s-%s' % (key[:12].upper(), job['id'])
            stage1_auth_record = None
            if batch.get('adapter') == RC03V4_STAGE1_ADAPTER:
                # Reuse the existing locked ledger transaction: reservation +
                # named-job consumption + audit + trust-root authorization are
                # committed together or not at all.
                stage1_auth_record = rc03v4.issue_stage1_authorization(data, key, batch, job, res_id)
            record.setdefault('reservations', {})[job['id']] = res_id
"""
    text = patch(text, anchor, insert, label="gate reserve issue authorization")

    anchor = "            if standalone_pin is not None:\n                audit_event['allowance_id']=standalone_pin['allowance_id']\n"
    insert = """            if stage1_auth_record is not None:
                audit_event['stage1_authorization_id'] = stage1_auth_record['auth_id']
                audit_event['stage1_attempt'] = stage1_auth_record['attempt']
                audit_event['stage1_launched_deck_sha256'] = rc03v4.HOLD_DECK_SHA
                audit_event['stage1_mesh_sha256'] = rc03v4.MESH_INVENTORY_SHA
                audit_event['stage1_contract_file_sha256'] = stage1_auth_record['contract_file_sha256']
            if standalone_pin is not None:
                audit_event['allowance_id']=standalone_pin['allowance_id']
"""
    text = patch(text, anchor, insert, label="gate reserve audit binding")

    write_text(src, text)
    return src


def build_preflight():
    src = DEPL / "preflight_package49_authorization.py"
    text = read_text(src)

    anchor = "CASE3_STANDALONE_SOLVE_VERIFIER_SHA256 = 'D0F757A85F1666C2CD9EF0FE7CFF3EEDD5F5D722288440FEC2CF561B6A8C77D0'\n"
    insert = anchor + """
# ---------------------------------------------------------------------------
# RC03 V4 STAGE-1 EXACT EXPERIMENTAL QUALIFICATION ADAPTER (isolated revision).
# Pins are duplicated from the sibling rc03v4_stage1_trust_root.py because this
# script is uploaded standalone to the login node; tests assert exact parity.
# ---------------------------------------------------------------------------
RC03V4_STAGE1_ADAPTER = 'mode1-rc03v4-stage1-qualification-v1'
RC03V4_STAGE1_TECHNICAL_STAGE = 'RC03_V4_STAGE1_HOLD_DATACHECK'
RC03V4_STAGE1_CONTRACT_ID = 'RC03_V4_STAGE1_EXACT_BINDING_V1'
RC03V4_UEL_SHA = '92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F'
RC03V4_UEL_ANCHOR = '05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA'
RC03V4_HOLD_DECK_SHA = '64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E'
RC03V4_SOURCE_DECK_SHA = '684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366'
RC03V4_MESH_SHA = 'A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97'
RC03V4_CAMPAIGN = 'C3_C07_HOLD_GATE_QUALIFICATION_V1'
RC03V4_OPERATION = 'A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4'
RC03V4_CONTRACT_FILES = ['cb_exec_mode_v3.txt', 'cb_exec_mode_v3.sha256',
                         'cb_attempt_auth_v1.txt', 'cb_attempt_auth_v1.sha256']


def rc03v4_stage1_preflight_binding():
    return {
        'adapter': RC03V4_STAGE1_ADAPTER, 'campaign': RC03V4_CAMPAIGN,
        'operation': RC03V4_OPERATION, 'stage': 1,
        'job': 'c3_c07q_a1_s1_hold_dc', 'uel_sha256': RC03V4_UEL_SHA,
        'uel_content_anchor_sha256': RC03V4_UEL_ANCHOR,
        'launched_deck_sha256': RC03V4_HOLD_DECK_SHA,
        'source_model_deck_sha256': RC03V4_SOURCE_DECK_SHA,
        'canonical_mesh_inventory_sha256': RC03V4_MESH_SHA,
        'nphys': 16335, 'schema': 'A6CBSTATE_v2', 'marker_bytes': 4,
        'reservation_status': 'NOT_YET_RESERVED',
    }


def validate_rc03v4_stage1_preflight(batch, payload, facts, pbs_text=None):
    require(batch.get('adapter') == RC03V4_STAGE1_ADAPTER,
            'RC03 V4 stage-1 adapter required')
    require(batch.get('technical_stage') == RC03V4_STAGE1_TECHNICAL_STAGE,
            'RC03 V4 stage-1 technical stage mismatch')
    require(batch.get('stage1_qualification_contract') == RC03V4_STAGE1_CONTRACT_ID,
            'RC03 V4 stage-1 opt-in contract identifier missing')
    require(batch.get('campaign_id') == RC03V4_CAMPAIGN
            and batch.get('operation_id') == RC03V4_OPERATION,
            'RC03 V4 stage-1 campaign/operation identity mismatch')
    require(batch.get('stage') == 1 and batch.get('stage_kind') == 'HOLD_DATACHECK'
            and batch.get('stage_job_name') == 'c3_c07q_a1_s1_hold_dc',
            'RC03 V4 stage-1 manifest stage identity mismatch')
    require(str(batch.get('uel_sha256') or '').upper() == RC03V4_UEL_SHA
            and str(batch.get('uel_content_anchor_sha256') or '').upper() == RC03V4_UEL_ANCHOR,
            'RC03 V4 stage-1 UEL/anchor identity mismatch')
    require(str(batch.get('source_model_deck_sha256') or '').upper() == RC03V4_SOURCE_DECK_SHA
            and str(batch.get('launched_deck_sha256') or '').upper() == RC03V4_HOLD_DECK_SHA,
            'RC03 V4 stage-1 deck binding mismatch')
    require(str(batch.get('canonical_mesh_inventory_sha256') or '').upper() == RC03V4_MESH_SHA,
            'RC03 V4 stage-1 canonical mesh identity mismatch')
    require(int(batch.get('nphys', -1)) == 16335 and batch.get('schema') == 'A6CBSTATE_v2'
            and int(batch.get('marker_bytes', -1)) == 4,
            'RC03 V4 stage-1 state ABI binding mismatch')
    require(not batch.get('external_predecessor_required')
            and not batch.get('predecessor_required')
            and not batch.get('standalone_solve_contract'),
            'RC03 V4 stage-1 must not carry a predecessor requirement')
    require(batch.get('max_submissions') == 1 and batch.get('automatic_retry') is False,
            'RC03 V4 stage-1 must be one-shot with automatic_retry=false')
    mode_contract = batch.get('execution_mode_contract') or {}
    required = [str(entry).split()[0] for entry in (mode_contract.get('required_files') or [])]
    require(required == RC03V4_CONTRACT_FILES,
            'RC03 V4 stage-1 four-file contract inventory mismatch')
    criteria = batch.get('acceptance_criteria')
    require(isinstance(criteria, list) and criteria
            and any(str(c).strip().upper().startswith('AC1-') for c in criteria),
            'RC03 V4 stage-1 acceptance criteria required')
    resources = batch.get('resources') or {}
    require(resources.get('ncpus') == 1 and resources.get('memory_gb_max') == 16
            and resources.get('walltime') == '00:30:00'
            and resources.get('mpi', False) is False and resources.get('smp', False) is False,
            'RC03 V4 stage-1 exact resource declaration mismatch')
    jobs = batch.get('jobs') or []
    require(len(jobs) == 1, 'RC03 V4 stage-1 requires exactly one job')
    job = jobs[0]
    require(job.get('id') == 'c3_c07q_a1_s1_hold_dc' and job.get('job_kind') == 'DATACHECK'
            and job.get('cpus') == 1 and job.get('memory_gb') == 16
            and job.get('walltime_hours') == 0.5
            and job.get('execution') == 'single-rank serial'
            and job.get('queue') == 'entry_imfdfkmq'
            and job.get('mpi', False) is False and job.get('smp', False) is False
            and job.get('max_submissions') == 1 and not job.get('depends_on'),
            'RC03 V4 stage-1 job/resource envelope mismatch')
    require(job.get('input') in facts and job.get('user_subroutine') in facts
            and job.get('pbs') in facts and 'job_notifications.sh' in facts,
            'RC03 V4 stage-1 required staged files missing')
    require(facts[job['input']].upper() == RC03V4_HOLD_DECK_SHA,
            'RC03 V4 stage-1 launched input is not the hold-only deck 64450983')
    require(facts[job['user_subroutine']].upper() == RC03V4_UEL_SHA,
            'RC03 V4 stage-1 staged UEL is not the V4 source 92D1A3EC')
    for name in RC03V4_CONTRACT_FILES:
        require(name not in batch.get('files', {}),
                'RC03 V4 stage-1 contract files are controller-written only: ' + name)
    if pbs_text is not None:
        for directive in (
                '#PBS -q entry_imfdfkmq',
                '#PBS -l select=1:ncpus=1:mem=16gb',
                '#PBS -l walltime=00:30:00',
                '#PBS -r n'):
            require(directive in pbs_text,
                    'RC03 V4 stage-1 PBS contract missing: ' + directive)
    return rc03v4_stage1_preflight_binding()
"""
    text = patch(text, anchor, insert, label="preflight constants/validator")

    text = patch(text,
                 "'mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1'):\n        target=payload['batch'].get('remote_run_dir','')",
                 "'mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1', 'mode1-rc03v4-stage1-qualification-v1'):\n        target=payload['batch'].get('remote_run_dir','')",
                 label="preflight adapter list")

    anchor = "    standalone_pin = standalone_solve_pin(batch)\n\n    for job in batch['jobs']:\n"
    insert = """    standalone_pin = standalone_solve_pin(batch)
    is_rc03v4_stage1 = (batch.get('adapter') == RC03V4_STAGE1_ADAPTER)
    rc03v4_binding = None
    if is_rc03v4_stage1:
        require(not standalone_pin, 'RC03 V4 stage-1 must not activate the standalone SOLVE route')
        rc03v4_binding = validate_rc03v4_stage1_preflight(batch, payload, facts)

    for job in batch['jobs']:
"""
    text = patch(text, anchor, insert, label="preflight rc03 branch")

    anchor = "                          '#PBS -l walltime='+str(job['walltime_hours']).zfill(2)+':00:00',\n"
    insert = "                          '#PBS -l walltime='+('00:30:00' if is_rc03v4_stage1 else str(job['walltime_hours']).zfill(2)+':00:00'),\n"
    # replace both occurrences (python and abaqus directive lists)
    text = patch(text, anchor, insert, count=2, label="preflight walltime directives")

    anchor = "        if standalone_pin is not None:\n            verify_standalone_pbs_contract(text, standalone_pin)\n"
    insert = """        if standalone_pin is not None:
            verify_standalone_pbs_contract(text, standalone_pin)
        if is_rc03v4_stage1:
            validate_rc03v4_stage1_preflight(batch, payload, facts, pbs_text=text)
"""
    text = patch(text, anchor, insert, label="preflight pbs contract branch")

    anchor = "        if is_python_cn:\n            require(job['input'] in facts, 'Unbound Python entrypoint input')\n"
    insert = """        if is_rc03v4_stage1:
            require(job['input'] in facts, 'Unbound RC03 V4 stage-1 input')
            datachecks[job['id']] = {
                'status': 'RC03V4_STAGE1_READY', 'job_kind': 'DATACHECK',
                'input_sha256': facts[job['input']], 'dat_sha256': None,
                'rc03v4_stage1_binding': rc03v4_binding,
                'contract_files': list(RC03V4_CONTRACT_FILES),
            }
            continue
        if is_python_cn:
            require(job['input'] in facts, 'Unbound Python entrypoint input')
"""
    text = patch(text, anchor, insert, label="preflight datacheck branch")

    text = patch(text,
                 "    if standalone_pin is not None:\n        dc_summary_status = 'EXTERNAL_PREDECESSOR_ACCEPTED'\n",
                 "    if is_rc03v4_stage1:\n        dc_summary_status = 'RC03V4_STAGE1_READY'\n    elif standalone_pin is not None:\n        dc_summary_status = 'EXTERNAL_PREDECESSOR_ACCEPTED'\n",
                 label="preflight summary status")

    anchor = "    return dict(active_job_count=active_count, adapter_contract=adapter_name, datachecks=datachecks,\n"
    insert = """    proof = dict(active_job_count=active_count, adapter_contract=adapter_name, datachecks=datachecks,
"""
    # easier: append rc03v4_stage1_binding to returned dict via insertion
    text = patch(text, anchor, insert, label="preflight return head")
    anchor2 = "                compute_node_delivery='UNRESOLVED', lifecycle_tests='PASS')\n"
    insert2 = "                compute_node_delivery='UNRESOLVED', lifecycle_tests='PASS')\n    if is_rc03v4_stage1:\n        proof['rc03v4_stage1_binding'] = rc03v4_binding\n    return proof\n"
    text = patch(text, anchor2, insert2, label="preflight return tail")

    write_text(src, text)
    return src


def build_submit():
    src = DEPL / "Submit-Mode1Batch.ps1"
    text = read_text(src)

    anchor = "$standalonePred=$false\n"
    insert = """# RC03 V4 STAGE-1 EXACT EXPERIMENTAL QUALIFICATION ADAPTER (isolated revision).
# Explicit opt-in, exact-pinned.  Any manifest that carries the stage-1
# contract marker but mismatches any pinned value throws before reservation,
# contract deployment or qsub; any V4 adapter manifest without the marker
# also throws (fail-closed, no fallback to the generic route).
$rc03v4Stage1Pred=$false
$rc03v4Stage1Binding=$null
if($batch.PSObject.Properties['stage1_qualification_contract'] -and $batch.stage1_qualification_contract){
 $rc03v4Contract=[string]$batch.stage1_qualification_contract
 if($rc03v4Contract -ne 'RC03_V4_STAGE1_EXACT_BINDING_V1'){throw 'Unknown RC03 V4 stage-1 contract'}
 $rc03Files=$batch.files.PSObject.Properties
 function Get-Rc03FileHash([string]$name){
  $prop=$rc03Files[$name]
  if(-not $prop){return ''}
  return ([string]$prop.Value).ToUpperInvariant()
 }
 $rc03ok = ($batch.adapter -eq 'mode1-rc03v4-stage1-qualification-v1' -and ([string]$batch.technical_stage) -eq 'RC03_V4_STAGE1_HOLD_DATACHECK' -and ([string]$batch.campaign_id) -eq 'C3_C07_HOLD_GATE_QUALIFICATION_V1' -and ([string]$batch.operation_id) -eq 'A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4' -and ([string]$batch.stage_job_name) -eq 'c3_c07q_a1_s1_hold_dc' -and $batch.stage -eq 1 -and ([string]$batch.stage_kind) -eq 'HOLD_DATACHECK' -and ([string]$batch.uel_sha256).ToUpperInvariant() -eq '92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F' -and ([string]$batch.uel_content_anchor_sha256).ToUpperInvariant() -eq '05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA' -and ([string]$batch.source_model_deck_sha256).ToUpperInvariant() -eq '684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366' -and ([string]$batch.launched_deck_sha256).ToUpperInvariant() -eq '64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E' -and ([string]$batch.canonical_mesh_inventory_sha256).ToUpperInvariant() -eq 'A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97' -and $batch.nphys -eq 16335 -and ([string]$batch.schema) -eq 'A6CBSTATE_v2' -and $batch.marker_bytes -eq 4 -and @($batch.jobs).Count -eq 1 -and $batch.max_submissions -eq 1 -and $batch.automatic_retry -eq $false)
 $rc03j=@($batch.jobs)[0]
 $rc03jobOk = ($rc03j.id -eq 'c3_c07q_a1_s1_hold_dc' -and $rc03j.job_kind -eq 'DATACHECK' -and $rc03j.cpus -eq 1 -and $rc03j.memory_gb -eq 16 -and $rc03j.walltime_hours -eq 0.5 -and $rc03j.execution -eq 'single-rank serial' -and $rc03j.queue -eq 'entry_imfdfkmq' -and -not $rc03j.depends_on -and $rc03j.max_submissions -eq 1 -and $rc03j.mpi -ne $true -and $rc03j.smp -ne $true)
 $rc03filesOk = ((Get-Rc03FileHash ([string]$rc03j.input)) -eq '64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E' -and (Get-Rc03FileHash ([string]$rc03j.user_subroutine)) -eq '92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F' -and (Get-Rc03FileHash ([string]$rc03j.pbs)) -ne '' -and (Get-Rc03FileHash 'job_notifications.sh') -ne '')
 if($batch.PSObject.Properties['external_predecessor_required'] -and $batch.external_predecessor_required -eq $true){$rc03ok=$false}
 if(-not ($rc03ok -and $rc03jobOk -and $rc03filesOk)){throw 'RC03 V4 stage-1 manifest does not match the pinned exact-binding contract'}
 $rc03v4Stage1Pred=$true
 $rc03v4Stage1Binding=@{stage1_contract=$rc03v4Contract;stage=1;job='c3_c07q_a1_s1_hold_dc';launched_deck_sha256='64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E';source_model_deck_sha256='684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366';uel_sha256='92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F';mesh_sha256='A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97'}
}elseif($batch.PSObject.Properties['adapter'] -and ([string]$batch.adapter) -eq 'mode1-rc03v4-stage1-qualification-v1'){
 throw 'RC03 V4 stage-1 contract identifier missing'
}
$standalonePred=$false
"""
    text = patch(text, anchor, insert, label="submit rc03v4 predicate")

    text = patch(text,
                 "if(($batch.adapter -in @('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1')) -or $isBootstrapDc -or $standalonePred){",
                 "if(($batch.adapter -in @('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1')) -or $isBootstrapDc -or $standalonePred -or $rc03v4Stage1Pred){",
                 label="submit outer gate")

    anchor = "  }elseif($standalonePred){\n"
    insert = """  }elseif($rc03v4Stage1Pred){
    # RC03 V4 stage-1: the controller trust root that issued this exact
    # reservation emits the four contract files (descriptor, descriptor digest,
    # attempt authorisation, authorisation digest). They are staged atomically
    # into GETOUTDIR before qsub. The emission fails closed unless the live
    # manifest bytes, the managed issuance record and the exact reservation id
    # all mutually bind.
    $pythonExe=(Get-Command python -ErrorAction Stop).Source
    $trustRootHelper=Join-Path $repo 'scripts/hpc/rc03v4_stage1_trust_root.py'
    $stage1Out=Join-Path ([IO.Path]::GetTempPath()) ('rc03v4_stage1_'+[Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $stage1Out | Out-Null
    try{
     $emit=& $pythonExe $trustRootHelper --emit-contract-files --manifest $ManifestPath --reservation $resId --out-dir $stage1Out --root $repo | Out-String | ConvertFrom-Json
     if(-not $emit.ok){throw 'RC03 V4 stage-1 contract file emission failed'}
     $writeExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)"))
     foreach($cfn in @('cb_exec_mode_v3.txt','cb_exec_mode_v3.sha256','cb_attempt_auth_v1.txt','cb_attempt_auth_v1.sha256')){
      $cfb64=[Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $stage1Out $cfn)))
      & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $writeExec $run/$cfn $cfb64"
      if($LASTEXITCODE -ne 0){throw "RC03 V4 stage-1 contract file deploy failed before qsub: $cfn"}
     }
    } finally {
     if(Test-Path -LiteralPath $stage1Out){Remove-Item -LiteralPath $stage1Out -Recurse -Force}
    }
   }elseif($standalonePred){
"""
    text = patch(text, anchor, insert, label="submit contract emission branch")

    write_text(src, text)
    return src


def main():
    for name, rel in BASELINES.items():
        prod = REPO / rel
        if not prod.is_file():
            raise SystemExit("missing production baseline: " + str(prod))
        actual = sha(prod)
        if actual != BASELINE_SHA[name]:
            raise SystemExit("production baseline changed for %s: expected %s got %s"
                             % (name, BASELINE_SHA[name], actual))
        (DEPL / name).write_bytes(prod.read_bytes())
    build_gate()
    build_preflight()
    build_submit()
    for name in list(BASELINES) + ["rc03v4_stage1_trust_root.py"]:
        p = DEPL / name
        print("%s %s %d" % (sha(p), name, p.stat().st_size))
    return 0


if __name__ == "__main__":
    sys.exit(main())
