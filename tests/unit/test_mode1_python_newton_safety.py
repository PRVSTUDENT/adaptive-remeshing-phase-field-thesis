"""Synthetic launcher and review-binding tests; no Case 3 or scheduler work."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
LAUNCH = ROOT / 'models/pandey_kumar_mode1/313_method_c_case3_python_coupled_newton_hpc/run_coupled_newton.py'
spec = importlib.util.spec_from_file_location('newton_launcher_test', LAUNCH)
launcher = importlib.util.module_from_spec(spec); spec.loader.exec_module(launcher)
from scripts.hpc import mode1_execution_gate as gate

CHILD = r'''
import hashlib,json,os,pathlib,subprocess,sys,time
out=pathlib.Path(os.environ['MODE1_OUTPUT_DIR']); case=os.environ['SYNTHETIC_CASE']
if case=='timeout':
 p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'])
 (out/'descendant.pid').write_text(str(p.pid));time.sleep(60)
if case=='nonzero':sys.exit(7)
if case=='missing':sys.exit(0)
if case=='malformed':(out/'increment16_1427568_consistent_coupled_newton_r3.json').write_text('{');sys.exit(0)
if case=='mutate':(pathlib.Path(os.environ['MODE1_INPUT_DIR'])/'increment16_1427568_coupled_block.json').write_text('changed')
if case=='mutate_source':(pathlib.Path(os.environ.get('PYTHONPATH',''))/'tampered_runtime.py').write_text('changed')
e=out/'increment16_1427568_consistent_coupled_newton_r3.json'
req=['row_u:col_u','row_u:col_d','row_d:col_u','row_d:col_d','row_d:col_lam','row_lam:col_d','row_lam:col_lam']
d={'status':'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW','stage_c_executed':False,'coupled_linear_solves_used':0,'assembly_calls_used':2,'immutable_inputs_unchanged_final':True,'committed_history_immutable_final':True,'preflight':{'phase_pass':True,'identities_match':True,'preflight_solves_used':0},'jacobian_verification':{'directional_fd_pass':True,'residual_equivalence_pass':True,'nonzero_selected_block_coverage':{k:True for k in req},'required_nonzero_selected_block_coverage':req}}
e.write_text(json.dumps(d)); m=out/'increment16_1427568_consistent_coupled_newton_r3_manifest.json';m.write_text(json.dumps({'evidence_json_sha256':hashlib.sha256(e.read_bytes()).hexdigest()}))
'''


@unittest.skipUnless(os.name == 'posix', 'process-group test requires Linux')
class TestLauncher(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); base = Path(self.temp.name)
        self.checkout = base/'checkout'; self.checkout.mkdir(); self.run = base/'run'; self.run.mkdir()
        module = self.checkout/'scripts/validation/diagnose_1427568_consistent_coupled_newton.py'
        module.parent.mkdir(parents=True); module.write_text(CHILD)
        for args in (['git','init','-q'], ['git','add','.'],
                     ['git','-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','fixture'],
                     ['git','checkout','--detach','-q']):
            subprocess.run(args,cwd=self.checkout,check=True,capture_output=True)
        commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=self.checkout,text=True).strip()
        imm={}
        for name in launcher.INPUT_NAMES:
            p=self.run/name;p.write_bytes(name.encode());imm[name]=launcher.sha(p)
        rel=module.relative_to(self.checkout).as_posix()
        config={'pinned_checkout_path':str(self.checkout),'pinned_checkout_commit':commit,
                'immutable_inputs':imm,'runtime_source_hashes':{rel:launcher.sha(module)}}
        (self.run/'METHOD_C_PYTHON_COUPLED_NEWTON_AUTHORIZATION.json').write_text(json.dumps(config))
        self.env=mock.patch.dict(os.environ,{'RUN_DIR':str(self.run),'PBS_JOBID':'123.test','SYNTHETIC_CASE':'ok'})
        self.env.start(); self.old_limit=launcher.LIMIT_SECONDS; launcher.LIMIT_SECONDS=1.5

    def tearDown(self):
        launcher.LIMIT_SECONDS=self.old_limit; self.env.stop(); self.temp.cleanup()

    def result(self):
        return json.loads((self.run/'attempt_123.test/launcher_manifest.json').read_text())

    def test_success_and_final_hashes(self):
        self.assertEqual(launcher.main(),0); result=self.result(); self.assertEqual(result['status'],'CHILD_FINISHED')
        for name,digest in result['artifacts'].items(): self.assertEqual(launcher.sha(self.run/'attempt_123.test'/name),digest)
        with self.assertRaises(FileExistsError): launcher.main()

    def test_nonzero_missing_and_malformed_rejected(self):
        for i,case in enumerate(('nonzero','missing','malformed')):
            os.environ['PBS_JOBID']='%s.test'%i;os.environ['SYNTHETIC_CASE']=case
            self.assertEqual(launcher.main(),1)
            result=json.loads((self.run/('attempt_%s.test'%i)/'launcher_manifest.json').read_text())
            self.assertNotEqual(result.get('diagnostic_status'),'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW')

    def test_input_mutation_rejected(self):
        os.environ['SYNTHETIC_CASE']='mutate';self.assertEqual(launcher.main(),1)
        self.assertEqual(self.result()['status'],'FAIL_INPUT_AUTHENTICATION')

    def test_timeout_kills_descendant_group(self):
        os.environ['SYNTHETIC_CASE']='timeout';self.assertEqual(launcher.main(),1)
        self.assertEqual(self.result()['reason'],'PROCESS_WATCHDOG')
        pid=int((self.run/'attempt_123.test/descendant.pid').read_text())
        # A reparented zombie is dead even before init reaps its process table entry.
        proc=Path('/proc')/str(pid)/'stat'
        deadline=time.monotonic()+3
        while proc.exists() and proc.read_text().split()[2] != 'Z' and time.monotonic()<deadline: time.sleep(.05)
        self.assertTrue(not proc.exists() or proc.read_text().split()[2]=='Z')

    def test_runtime_source_mutation_rejected(self):
        os.environ['SYNTHETIC_CASE']='mutate_source';self.assertEqual(launcher.main(),1)
        self.assertEqual(self.result()['status'],'FAIL_INPUT_AUTHENTICATION')

    def test_parent_interruption_reaps_child_and_distinct_status(self):
        # An OS interruption of the parent must be distinguishable from a successful
        # terminal diagnostic, and the child process group must be reaped.
        os.environ['SYNTHETIC_CASE']='timeout'
        real_wait=subprocess.Popen.wait; observed={}
        def wait_raise_once(child,*a,**k):
            args = child.args if isinstance(child.args, (list, tuple)) else []
            if ('scripts.validation.diagnose_1427568_consistent_coupled_newton' in args
                    and not observed):
                attempt = self.run/'attempt_123.test'
                marker = attempt/'descendant.pid'
                deadline = time.monotonic() + 5
                while not marker.exists() and child.poll() is None and time.monotonic() < deadline:
                    time.sleep(.02)
                self.assertTrue(marker.exists(), 'diagnostic child did not create its descendant')
                self.assertIsNone(child.poll())
                observed.update(child=child, descendant=int(marker.read_text()))
                raise KeyboardInterrupt
            return real_wait(child,*a,**k)
        with mock.patch.object(subprocess.Popen,'wait',wait_raise_once):
            with self.assertRaises(KeyboardInterrupt):
                launcher.main()
        result=self.result()
        self.assertTrue(observed, 'interruption did not reach the diagnostic child')
        self.assertEqual(result['status'],'INTERRUPTED')
        self.assertEqual(result['reason'],'PARENT_OS_INTERRUPTION')
        self.assertNotEqual(result.get('diagnostic_status'),'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW')
        self.assertIsNotNone(observed['child'].returncode)
        proc=Path('/proc')/str(observed['descendant'])/'stat'
        deadline=time.monotonic()+3
        while proc.exists() and proc.read_text().split()[2] != 'Z' and time.monotonic()<deadline: time.sleep(.05)
        self.assertTrue(not proc.exists() or proc.read_text().split()[2]=='Z')


class TestReviewBinding(unittest.TestCase):
    def test_missing_and_mismatched_review_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); script=root/'scripts/controller/review_dispatcher.py'; script.parent.mkdir(parents=True)
            batch={'independent_review_operation':'case3_stage_ab_test','review_task_id':'task',
                   'pinned_checkout_commit':'a'*40,'immutable_inputs':{'input':'b'*64},
                   'stage_ab_limits':{'maximum_wall_seconds':600,'maximum_assembly_calls':200,
                    'maximum_phase_preflight_iterations':500,'phase_release_batch_size':128,
                    'maximum_stage_c_iterations':0,'maximum_coupled_newton_solves':0},
                   'jobs':[{'cpus':1,'memory_gb':16,'walltime_hours':4,'execution':'single-rank serial'}]}
            script.write_text('def approved_review(root, operation):\n    raise ValueError("missing authenticated review")\n')
            with self.assertRaises(ValueError):gate.require_python_review(batch,'c'*64,root)
            script.write_text('def approved_review(root, operation):\n    return {"review":{"decision":{"approval_scope":"SOFTWARE_ONLY"}}}\n')
            with self.assertRaises(ValueError):gate.require_python_review(batch,'c'*64,root)


    def test_exact_authorization_and_each_binding(self):
        import copy
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); script=root/'scripts/controller/review_dispatcher.py'; script.parent.mkdir(parents=True)
            limits={'maximum_wall_seconds':600,'maximum_assembly_calls':200,
                'maximum_phase_preflight_iterations':500,'phase_release_batch_size':128,
                'maximum_stage_c_iterations':0,'maximum_coupled_newton_solves':0}
            resources={'cpus':1,'memory_gb':16,'walltime_hours':4,'execution':'single-rank serial'}
            batch={'independent_review_operation':'case3_stage_ab_test','review_task_id':'task',
                'review_correlation_id':'HND-TEST-0001',
                'pinned_checkout_commit':'a'*40,'immutable_inputs':{'input':'b'*64},
                'stage_ab_limits':limits,'jobs':[resources.copy()]}
            decision={'approval_scope':'STAGE_A_B_REEXECUTION_ONLY','reauthorizes_consumed_attempt':True,
                'goal_id':'METHOD_C_NORMAL_BASELINE_RESOLUTION_V1','task_id':'task',
                'reviewer':'ChatGPT-independent-review','correlation_id':'HND-TEST-0001',
                'reviewed_commit':'a'*40,'manifest_sha256':'c'*64,'execution_limits':limits,
                'resources':resources,'immutable_inputs':batch['immutable_inputs']}
            def run(d, b=batch, status='REVIEWED'):
                script.write_text('def approved_review(root, operation):\n    return '
                                  +repr({'status':status,'review':{'decision':d}})+'\n')
                # Avoid bytecode timestamp reuse when the fixture changes rapidly.
                import shutil
                shutil.rmtree(script.parent/'__pycache__',ignore_errors=True)
                gate.require_python_review(b,'c'*64,root)
            run(decision)
            for field,value in [('approval_scope','SOFTWARE_ONLY'),('reauthorizes_consumed_attempt',False),
                                ('reviewed_commit','d'*40),('manifest_sha256','d'*64),
                                ('immutable_inputs',{}),('execution_limits',{}),
                                ('goal_id','WRONG_GOAL'),('task_id','wrong_task')]:
                bad=copy.deepcopy(decision);bad[field]=value
                with self.subTest(field=field), self.assertRaises(ValueError):run(bad)
            # Provenance binding: a reviewer label alone, an unverified state, or a
            # mismatched/missing correlation id cannot authorize the adapter.
            for field,value in [('reviewer','SomeOtherReviewer'),('correlation_id','HND-WRONG-0001')]:
                bad=copy.deepcopy(decision);bad[field]=value
                with self.subTest(field=field), self.assertRaises(ValueError):run(bad)
            with self.subTest(field='status'), self.assertRaises(ValueError):run(decision,status='PREPARED')
            bad_batch=copy.deepcopy(batch);bad_batch['review_correlation_id']='HND-WRONG-0001'
            with self.subTest(field='declared_correlation'), self.assertRaises(ValueError):run(decision,bad_batch)
            # Explicit Python-adapter rejection of resources outside the exact
            # reviewed allocation (1 CPU / 16 GB / 4 h / single-rank serial).
            for field,value in [('cpus',8),('memory_gb',32),('walltime_hours',8),('execution','shared-memory SMP')]:
                bad_batch=copy.deepcopy(batch);bad_batch['jobs'][0][field]=value
                bad_decision=copy.deepcopy(decision);bad_decision['resources'][field]=value
                with self.subTest(field=field), self.assertRaises(ValueError):run(bad_decision,bad_batch)


if __name__ == '__main__': unittest.main()
