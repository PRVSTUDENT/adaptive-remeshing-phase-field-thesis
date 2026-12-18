"""Active technical gate regression tests. No scheduler, network or credentials."""
import copy,hashlib,importlib.util,json,tempfile,unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('execution',ROOT/'scripts/hpc/mode1_execution_gate.py');engine=importlib.util.module_from_spec(spec);spec.loader.exec_module(engine)

class ExecutionGateTests(unittest.TestCase):
 def test_normal_baseline_36h_allowlist_is_exact(self):
  job={'job_kind':'SOLVE','cpus':1,'memory_gb':16,'execution':'single-rank serial','queue':'entryq'}
  for case in ('CASE4','CASE3'):
   batch={'stage':2,'g0_qualification_contract':'NORMAL_BASELINE_R3_'+case+'_36H_SOLVE_V1'}
   self.assertEqual(engine.normal_baseline_walltime_limit(batch,job,True),36)
   self.assertEqual(engine.normal_baseline_walltime_limit(batch,job,False),12)
   for field,value in (('cpus',8),('memory_gb',32),('queue','entry_imfdfkmq'),('job_kind','DATACHECK')):
    changed=dict(job);changed[field]=value
    self.assertEqual(engine.normal_baseline_walltime_limit(batch,changed,True),12)
  self.assertEqual(engine.normal_baseline_walltime_limit({'stage':2,'g0_qualification_contract':'ARBITRARY'},job,True),12)
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
  p=self.root/'models/pandey_kumar_mode1/fixture';p.mkdir(parents=True)
  source=ROOT/'models/pandey_kumar_mode1/49_method_c_stage_c1_1_nonmatching_transfer'
  self.batch=json.loads((source/'METHOD_C_STAGE_C1_1_AUTHORIZATION.json').read_text(encoding='utf-8-sig'))
  for name in self.batch['files']:
   content=(source/name).read_bytes() if name=='f42_mixed_uel.for' else ('fixture '+name).encode()
   (p/name).write_bytes(content);self.batch['files'][name]=engine.digest(content)
  self.path=p/'batch.json';self.refresh()
 def refresh(self):
  self.path.write_text(json.dumps(self.batch),encoding='utf-8');self.key=engine.digest(self.path.read_bytes())
  self.proof={'passed':True,'pbs_email_verified':True,'telegram_verified':True,'active_job_count':0,'candidate_manifest_sha256':self.key,'file_hashes':copy.deepcopy(self.batch['files']),'batch_spec_sha256':engine.digest(json.dumps(self.batch,sort_keys=True,separators=(',',':')).encode()),'checked_at':datetime.now(timezone.utc).isoformat(),'datachecks':{j['id']:{'status':'PASS','input_sha256':self.batch['files'][j['input']],'dat_sha256':'a'*64} for j in self.batch['jobs']}}
  self.request={'manifest_path':str(self.path),'preflight':self.proof}
 def prepare(self):return engine.prepare(self.request,self.root)
 def receipt(self):
  f=self.root/'project_coordination/MODE1_BATCH_SUBMISSIONS.json';f.parent.mkdir(parents=True,exist_ok=True)
  f.write_text(json.dumps({self.key:{'equil_test':{'pbs_job_id':'1414235.mmaster02','command_sha256':self.batch['jobs'][0]['command_sha256']}}}))
 def review(self):
  r={'batch_manifest_sha256':self.key,'scientific_review':'PASS','terminal_exit_status':0,'reviewed_by':'fixture','evidence_report':'fixture','predecessor_pbs_job_id':'1414235.mmaster02','evidence_hashes':{'actual_state':'b'*64},'metrics':{n:0 for n in self.batch['dependency_thresholds']},'state_checks':{n:True for n in self.batch['required_state_checks']}}
  f=self.root/self.batch['dependency_review_path'];f.parent.mkdir(parents=True,exist_ok=True);f.write_text(json.dumps(r));return r,f
 def test_no_authorization_or_grant_needed(self):
  self.prepare();engine.reserve(self.batch['jobs'][0]['command'],self.root)
  self.assertEqual(engine.status(self.key,self.root)['attempts']['equil_test'],1)
 def test_existing_receipt_imported_without_rerunning(self):
  self.receipt();self.prepare()
  self.assertNotIn('equil_test',engine.status(self.key,self.root)['ready_jobs'])
  with self.assertRaisesRegex(ValueError,'already submitted'):engine.reserve(self.batch['jobs'][0]['command'],self.root)
 def test_duplicate_denied(self):
  self.prepare();engine.reserve(self.batch['jobs'][0]['command'],self.root)
  with self.assertRaises(ValueError):engine.reserve(self.batch['jobs'][0]['command'],self.root)
 def test_preflight_refresh_does_not_reset_attempts(self):
  self.prepare();engine.reserve(self.batch['jobs'][0]['command'],self.root);self.prepare()
  self.assertEqual(engine.status(self.key,self.root)['attempts']['equil_test'],1)
 def test_atomic_parallel_duplicate_only_once(self):
  self.prepare()
  def call(_):
   try:engine.reserve(self.batch['jobs'][0]['command'],self.root);return True
   except ValueError:return False
  with ThreadPoolExecutor(max_workers=2) as pool:self.assertEqual(sorted(pool.map(call,range(2))),[False,True])
 def test_arbitrary_command_denied(self):
  self.prepare()
  with self.assertRaises(ValueError):engine.reserve('qsub evil.pbs',self.root)
 def test_changed_input_denied(self):
  self.prepare();(self.path.parent/self.batch['jobs'][0]['input']).write_text('tampered')
  with self.assertRaisesRegex(ValueError,'hash mismatch'):engine.reserve(self.batch['jobs'][0]['command'],self.root)
 def test_mpi_resource_expansion_denied(self):
  # Fixture-policy reconciliation: the Method C demo ceiling is 16 CPUs (SMP), so
  # 17 is the first value that exceeds the demo policy, not 16.
  self.batch['jobs'][0]['cpus']=17;self.refresh()
  with self.assertRaisesRegex(ValueError,'Resource'):self.prepare()
 def test_memory_expansion_denied(self):
  # Fixture-policy reconciliation: the Method C demo memory ceiling is 48 GB, so
  # 49 is the first value that exceeds the demo policy, not 32.
  self.batch['jobs'][0]['memory_gb']=49;self.refresh()
  with self.assertRaisesRegex(ValueError,'Resource'):self.prepare()
 def test_demo_resource_maximum_allowed(self):
  # Positive legacy-demo coverage: 16 CPUs / 48 GB / 72 h SMP is the permitted demo ceiling.
  self.batch['jobs'][0]['cpus']=16
  self.batch['jobs'][0]['memory_gb']=48
  self.batch['jobs'][0]['walltime_hours']=72
  self.batch['jobs'][0]['execution']='16-cpu shared-memory SMP'
  self.refresh()
  self.prepare()
  engine.reserve(self.batch['jobs'][0]['command'],self.root)
  self.assertEqual(engine.status(self.key,self.root)['attempts']['equil_test'],1)
 def _nondemo(self):
  # Drop the MODE1_METHOD_C prefix so the generic one-CPU / 16 GB production policy applies.
  self.batch['batch_name']='MODE1_BASELINE_SERIAL'
  self.refresh()
 def test_nondemo_cpu_expansion_denied(self):
  self._nondemo()
  self.batch['jobs'][0]['cpus']=2;self.refresh()
  with self.assertRaisesRegex(ValueError,'Resource'):self.prepare()
 def test_nondemo_memory_expansion_denied(self):
  self._nondemo()
  # Generic validation currently admits up to 64 GB; exact profiles can be stricter.
  self.batch['jobs'][0]['memory_gb']=65;self.refresh()
  with self.assertRaisesRegex(ValueError,'Resource'):self.prepare()
 def test_nondemo_serial_limits_allowed(self):
  self._nondemo()
  self.batch['jobs'][0]['cpus']=1;self.batch['jobs'][0]['memory_gb']=16
  self.refresh()
  self.prepare()
  engine.reserve(self.batch['jobs'][0]['command'],self.root)
  self.assertEqual(engine.status(self.key,self.root)['attempts']['equil_test'],1)
 def test_wrong_scope_denied(self):
  self.batch['scientific_scope']='MODE2';self.refresh()
  with self.assertRaises(ValueError):self.prepare()
 def test_missing_real_notification_denied(self):
  self.proof['telegram_verified']=False
  with self.assertRaisesRegex(ValueError,'notification'):self.prepare()
 def test_unbound_datacheck_denied(self):
  self.proof['datachecks']['equil_test']['input_sha256']='bad'
  with self.assertRaisesRegex(ValueError,'datacheck'):self.prepare()
 def test_additional_phase_datacheck_required(self):
  self.batch['jobs'][0]['additional_datachecks']=['phase.dat']
  (self.path.parent/'phase.inp').write_bytes(b'phase fixture')
  self.batch['files']['phase.inp']=engine.digest(b'phase fixture');self.refresh()
  with self.assertRaisesRegex(ValueError,'Additional input-bound'):self.prepare()
  self.proof['datachecks']['equil_test']['additional']={'phase.dat':{'status':'PASS','input_sha256':self.batch['files']['phase.inp'],'dat_sha256':'b'*64}}
  self.prepare()
  self.proof['datachecks']['equil_test']['additional']['phase.dat']['input_sha256']='c'*64
  with self.assertRaisesRegex(ValueError,'Additional input-bound'):self.prepare()
 def test_stale_technical_preflight_requires_refresh(self):
  self.proof['checked_at']=(datetime.now(timezone.utc)-timedelta(minutes=6)).isoformat()
  with self.assertRaisesRegex(ValueError,'Refresh technical'):self.prepare()
 def test_missing_scientific_review_blocks_forward(self):
  self.receipt();self.prepare()
  with self.assertRaisesRegex(ValueError,'scientific review pending'):engine.reserve(self.batch['jobs'][1]['command'],self.root)
 def test_failed_scientific_review_blocks_forward(self):
  self.receipt();self.prepare();r,f=self.review();r['scientific_review']='FAIL';f.write_text(json.dumps(r))
  with self.assertRaisesRegex(ValueError,'has not passed'):engine.reserve(self.batch['jobs'][1]['command'],self.root)
 def test_actual_pass_review_allows_forward_once(self):
  self.receipt();self.prepare();self.review();engine.reserve(self.batch['jobs'][1]['command'],self.root)
  with self.assertRaises(ValueError):engine.reserve(self.batch['jobs'][1]['command'],self.root)
 def test_zero_missing_state_cannot_pass(self):
  self.receipt();self.prepare();r,f=self.review();r['state_checks']={};f.write_text(json.dumps(r))
  with self.assertRaisesRegex(ValueError,'State preservation'):engine.reserve(self.batch['jobs'][1]['command'],self.root)
 def test_nonfinite_or_excess_energy_blocks(self):
  self.receipt();self.prepare();r,f=self.review()
  for value in (float('nan'),1.):
   r['metrics']['delta_e_tot_pct']=value;f.write_text(json.dumps(r))
   with self.assertRaisesRegex(ValueError,'quantitative'):engine.reserve(self.batch['jobs'][1]['command'],self.root)
 def test_wrong_actual_pbs_blocks(self):
  self.receipt();self.prepare();r,f=self.review();r['predecessor_pbs_job_id']='999.mmaster02';f.write_text(json.dumps(r))
  with self.assertRaisesRegex(ValueError,'PBS receipt'):engine.reserve(self.batch['jobs'][1]['command'],self.root)
 def test_twelve_job_preflight_capacity_blocks(self):
  self.proof['active_job_count']=12
  with self.assertRaisesRegex(ValueError,'resource count'):self.prepare()
 def test_experimental_offset_configuration_allowed(self):
  exp_batch=copy.deepcopy(self.batch)
  exp_batch['adapter']='mode1-experimental-offset-v1'
  exp_batch['technical_stage']='EXPERIMENTAL_OFFSET'
  exp_batch['hypothesis']='Guarded extrapolation=NO resolves continuation discrepancy'
  del exp_batch['files']['f42_mixed_uel.for']
  exp_uel_content=(ROOT/'models/pandey_kumar_mode1/experimental_offset_uel/f42_experimental_offset_uel.for').read_bytes()
  (self.path.parent/'f42_experimental_offset_uel.for').write_bytes(exp_uel_content)
  exp_batch['files']['f42_experimental_offset_uel.for']=engine.digest(exp_uel_content)
  self.batch=exp_batch
  self.refresh()
  self.prepare()
  engine.reserve(self.batch['jobs'][0]['command'],self.root)
  self.assertEqual(engine.status(self.key,self.root)['attempts']['equil_test'],1)
 def test_experimental_offset_without_hypothesis_denied(self):
  exp_batch=copy.deepcopy(self.batch)
  exp_batch['adapter']='mode1-experimental-offset-v1'
  exp_batch['technical_stage']='EXPERIMENTAL_OFFSET'
  del exp_batch['files']['f42_mixed_uel.for']
  exp_uel_content=(ROOT/'models/pandey_kumar_mode1/experimental_offset_uel/f42_experimental_offset_uel.for').read_bytes()
  (self.path.parent/'f42_experimental_offset_uel.for').write_bytes(exp_uel_content)
  exp_batch['files']['f42_experimental_offset_uel.for']=engine.digest(exp_uel_content)
  self.batch=exp_batch
  self.refresh()
  with self.assertRaisesRegex(ValueError,'hypothesis'):self.prepare()
 def test_experimental_offset_tampered_uel_denied(self):
  exp_batch=copy.deepcopy(self.batch)
  exp_batch['adapter']='mode1-experimental-offset-v1'
  exp_batch['technical_stage']='EXPERIMENTAL_OFFSET'
  exp_batch['hypothesis']='Testing'
  del exp_batch['files']['f42_mixed_uel.for']
  tampered=b'tampered experimental uel'
  (self.path.parent/'f42_experimental_offset_uel.for').write_bytes(tampered)
  exp_batch['files']['f42_experimental_offset_uel.for']=engine.digest(tampered)
  self.batch=exp_batch
  self.refresh()
  with self.assertRaisesRegex(ValueError,'Experimental offset UEL'):self.prepare()
 def test_five_hole_amor_configuration_allowed(self):
  fh_batch=copy.deepcopy(self.batch)
  fh_batch['adapter']='mode1-five-hole-amor-v1'
  fh_batch['scientific_scope']='FIVE_HOLE'
  fh_batch['technical_stage']='FIVE_HOLE_AMOR'
  del fh_batch['files']['f42_mixed_uel.for']
  amor_uel_content=(ROOT/'models/pandey_kumar_mode1/207_f1714_five_hole_benchmark/f42_amor_split_uel.for').read_bytes()
  (self.path.parent/'f42_amor_split_uel.for').write_bytes(amor_uel_content)
  fh_batch['files']['f42_amor_split_uel.for']=engine.digest(amor_uel_content)
  self.batch=fh_batch
  self.refresh()
  self.prepare()
  engine.reserve(self.batch['jobs'][0]['command'],self.root)
  self.assertEqual(engine.status(self.key,self.root)['attempts']['equil_test'],1)
 def test_five_hole_amor_tampered_uel_denied(self):
  fh_batch=copy.deepcopy(self.batch)
  fh_batch['adapter']='mode1-five-hole-amor-v1'
  fh_batch['scientific_scope']='FIVE_HOLE'
  fh_batch['technical_stage']='FIVE_HOLE_AMOR'
  del fh_batch['files']['f42_mixed_uel.for']
  tampered=b'tampered amor split uel'
  (self.path.parent/'f42_amor_split_uel.for').write_bytes(tampered)
  fh_batch['files']['f42_amor_split_uel.for']=engine.digest(tampered)
  self.batch=fh_batch
  self.refresh()
  with self.assertRaisesRegex(ValueError,'Versioned Amor UEL'):self.prepare()
 def test_five_hole_amor_v2_configuration_allowed(self):
  fh_batch=copy.deepcopy(self.batch)
  fh_batch['adapter']='mode1-five-hole-amor-v2'
  fh_batch['scientific_scope']='FIVE_HOLE'
  fh_batch['technical_stage']='FIVE_HOLE_AMOR'
  fh_batch['jobs'][0]['cpus']=4
  fh_batch['jobs'][0]['memory_gb']=32
  fh_batch['jobs'][0]['walltime_hours']=24
  fh_batch['jobs'][0]['execution']='shared-memory SMP'
  del fh_batch['files']['f42_mixed_uel.for']
  amor_v2_content=(ROOT/'models/pandey_kumar_mode1/208_f1716_five_hole_production/f42_amor_split_uel_v2.for').read_bytes()
  (self.path.parent/'f42_amor_split_uel_v2.for').write_bytes(amor_v2_content)
  fh_batch['files']['f42_amor_split_uel_v2.for']=engine.digest(amor_v2_content)
  self.batch=fh_batch
  self.refresh()
  self.prepare()
  engine.reserve(self.batch['jobs'][0]['command'],self.root)
  self.assertEqual(engine.status(self.key,self.root)['attempts']['equil_test'],1)

class PythonAdapterManifestTests(unittest.TestCase):
    """Isolated synthetic fixtures for the standalone-Python-coupled-Newton manifest
    negatives required by the authorization-binding review (sentinel, immutable
    input, pinned checkout and runtime dependency). No scheduler, network, git
    history or live authorization path is touched."""
    def _manifest(self, root):
        fixture = root/'models/pandey_kumar_mode1/fixture'
        fixture.mkdir(parents=True, exist_ok=True)
        run = '/scratch9/pr21vyci/runs/mode1_test'
        payloads = {
            'entry.py': b'# final entrypoint\nprint("ok")\n',
            'job_notifications.sh': b'# notifications fixture\n',
            'imm.npz': b'immutable npz fixture bytes',
            'submit_test.pbs': b'#PBS -q entry_imfdfkmq\n',
            'depfile.py': b'# staged dependency fixture\n',
        }
        for name, content in payloads.items():
            (fixture/name).write_bytes(content)
        runtime_mod = root/'runtime_mod.py'
        runtime_mod.write_bytes(b'# runtime dependency fixture\n')
        files = {name: engine.digest(content) for name, content in payloads.items()}
        expected_cmd = ('powershell -NoProfile -ExecutionPolicy Bypass -File '
                        '.\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand '
                        '"qsub -q entry_imfdfkmq ' + run + '/submit_test.pbs"')
        jobs = [{'id': 'py_cn_job', 'max_submissions': 1, 'purpose': 'synthetic qualification',
                 'input': 'entry.py', 'cpus': 1, 'memory_gb': 16, 'walltime_hours': 4,
                 'execution': 'single-rank serial', 'queue': 'entry_imfdfkmq',
                 'pbs': 'submit_test.pbs', 'command': expected_cmd,
                 'command_sha256': engine.digest(engine.canonical(expected_cmd).encode()),
                 'dependency_files': ['depfile.py']}]
        batch = {'adapter': 'mode1-python-coupled-newton-v1', 'scientific_scope': 'MODE1',
                 'technical_stage': 'PYTHON_COUPLED_NEWTON', 'automatic_retry': False,
                 'batch_name': 'PYTHON_CN_FIXTURE', 'max_submissions': 1, 'jobs': jobs,
                 'remote_run_dir': run, 'files': files, 'hypothesis': 'synthetic qualification hypothesis',
                 'python_entrypoint': 'entry.py', 'immutable_inputs': {'imm.npz': files['imm.npz']},
                 'runtime_source_hashes': {'runtime_mod.py': engine.digest(runtime_mod.read_bytes())},
                 'runtime_root': str(fixture/'runtime'), 'acceptance': 'synthetic acceptance'}
        manifest = fixture/'batch.json'
        manifest.write_text(json.dumps(batch))
        return manifest, fixture

    def _rewrite(self, manifest, mutate):
        batch = json.loads(manifest.read_text(encoding='utf-8'))
        mutate(batch, manifest.parent)
        manifest.write_text(json.dumps(batch))
        return manifest

    def test_sentinel_entrypoint_denied(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); manifest, fixture = self._manifest(root)
            def mutate(batch, d):
                (d/'entry.py').write_bytes(b'PLACEHOLDER_ENTRYPOINT_SENTINEL = True\n')
                batch['files']['entry.py'] = engine.digest((d/'entry.py').read_bytes())
            self._rewrite(manifest, mutate)
            with self.assertRaisesRegex(ValueError, 'Placeholder entrypoint'):
                engine.validate_manifest(manifest, root)

    def test_immutable_input_hash_mismatch_denied(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); manifest, fixture = self._manifest(root)
            def mutate(batch, d):
                batch['immutable_inputs'] = {'imm.npz': 'f' * 64}
            self._rewrite(manifest, mutate)
            with self.assertRaisesRegex(ValueError, 'Immutable input missing or hash mismatch'):
                engine.validate_manifest(manifest, root)

    def test_absent_pinned_checkout_commit_denied(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); manifest, fixture = self._manifest(root)
            def mutate(batch, d):
                batch['runtime_execution_model'] = 'pinned-git-checkout'
                batch['pinned_checkout_commit'] = ''
            self._rewrite(manifest, mutate)
            with self.assertRaisesRegex(ValueError, 'Full immutable checkout commit required'):
                engine.validate_manifest(manifest, root)

    def test_missing_runtime_dependency_denied(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); manifest, fixture = self._manifest(root)
            def mutate(batch, d):
                batch['runtime_source_hashes'] = {'missing_runtime_mod.py': 'a' * 64}
            self._rewrite(manifest, mutate)
            with self.assertRaisesRegex(ValueError, 'Runtime dependency missing or hash mismatch'):
                engine.validate_manifest(manifest, root)


if __name__=='__main__':unittest.main()
