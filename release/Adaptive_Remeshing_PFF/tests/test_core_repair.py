import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
import run_benchmark

class StandaloneCoreRepairTests(unittest.TestCase):
    def test_remesher_in_clean_interpreter_and_mesh_transition(self):
        code = '''import sys
sys.path.insert(0, sys.argv[1])
import conformal_f1852_remesher as r
nodes = {1:(0.,0.),2:(1.,0.),3:(1.,1.),4:(0.,1.)}
quads = {1:(1,2,3,4)}
d = {1:1.,2:1.,3:1.,4:1.}
mark = r.evaluate_f1852_marking(nodes, quads, {}, d, l0_mm=.285)
assert mark["marked_elements"] == [1]
out = r.refine_mesh_conformal_once(nodes, quads, {}, [1], d)
assert len(out["quads"]) == 4
assert all(v >= 0. for v in out["d_by_nid"].values())
'''
        with tempfile.TemporaryDirectory() as td:
            env = dict(os.environ)
            env.pop('PYTHONPATH', None)
            p = subprocess.run([sys.executable, '-I', '-c', code, os.path.join(ROOT, 'src')], cwd=td, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)

    def test_nonmanifold_boundary_is_rejected(self):
        sys.path.insert(0, os.path.join(ROOT, 'src'))
        from qualified_primitives import extract_and_validate_manifold_boundary_loops
        nodes = {1:(0.,0.), 2:(1.,0.), 3:(0.,1.), 4:(0.,-1.), 5:(.5,1.)}
        with self.assertRaises(ValueError):
            extract_and_validate_manifold_boundary_loops(nodes, {}, {1:(1,2,3), 2:(2,1,4), 3:(1,2,5)})

    def test_history_transfer_requires_explicit_slit_geometry(self):
        sys.path.insert(0, os.path.join(ROOT, 'src'))
        import portable_state_transfer as transfer
        with self.assertRaises(TypeError):
            transfer.transfer_gp_history_portable({}, {}, {}, {}, {}, {}, {})

    def test_history_transfer_preserves_same_mesh_gp_values(self):
        sys.path.insert(0, os.path.join(ROOT, 'src'))
        import portable_state_transfer as transfer
        nodes = {1:(0.,0.), 2:(1.,0.), 3:(1.,1.), 4:(0.,1.)}
        quads = {1:(1,2,3,4)}
        history = {(1,1):1.0, (1,2):2.0, (1,3):3.0, (1,4):4.0}
        result = transfer.transfer_gp_history_portable(nodes, quads, {}, history, nodes, quads, {}, slit_y=0.5, slit_a0=0.5)
        self.assertEqual(result['transferred_history_dict'], history)

    def test_history_transfer_to_refined_mesh_preserves_constant_field(self):
        sys.path.insert(0, os.path.join(ROOT, 'src'))
        import portable_state_transfer as transfer
        import conformal_f1852_remesher as remesh
        nodes = {1:(0.,0.), 2:(1.,0.), 3:(1.,1.), 4:(0.,1.)}
        quads = {1:(1,2,3,4)}
        history = {(1,i):2.0 for i in range(1,5)}
        receiver = remesh.refine_mesh_conformal_once(nodes, quads, {}, [1], {n:1.0 for n in nodes})
        result = transfer.transfer_gp_history_portable(nodes, quads, {}, history, receiver['nodes'], receiver['quads'], receiver['tris'], bin_size=1.0, slit_y=-10.0, slit_a0=-10.0)
        self.assertEqual(len(result['transferred_history_dict']), 16)
        self.assertTrue(all(abs(v - 2.0) < 1e-12 for v in result['transferred_history_dict'].values()))

    def test_adaptive_does_not_launch_single_solver_as_workflow(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.object(run_benchmark.shutil, 'which', return_value='abaqus'), mock.patch.object(run_benchmark.subprocess, 'run') as launch:
            self.assertEqual(run_benchmark.run_solver_mode('Case_1','historical','adaptive',td,1,'abaqus',None),7)
            launch.assert_not_called()

    def test_conventional_does_not_run_mislabeled_coarse_deck(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.object(run_benchmark.shutil, 'which', return_value='abaqus'), mock.patch.object(run_benchmark.subprocess, 'run') as launch:
            for case in ('Case_1', 'Case_3'):
                self.assertEqual(run_benchmark.run_solver_mode(case, 'historical', 'conventional', td, 1, 'abaqus', None), 8)
            launch.assert_not_called()

    def test_release_manifest_hashes_match(self):
        import hashlib
        with open(os.path.join(ROOT, 'RELEASE_MANIFEST.json'), encoding='utf-8') as fh:
            manifest = json.load(fh)
        self.assertEqual(manifest['packaged_artifact_count'], len(manifest['packaged_artifacts']))
        for entry in manifest['packaged_artifacts']:
            with open(os.path.join(ROOT, entry['release_path']), 'rb') as fh:
                self.assertEqual(hashlib.sha256(fh.read()).hexdigest().upper(), entry['release_sha256'], entry['release_path'])

    def test_four_case_configs_validate_and_invalid_geometry_fails(self):
        import copy
        sys.path.insert(0, os.path.join(ROOT, 'src'))
        from config_validation import validate_config
        for case, rel in run_benchmark.CFG_MAP.items():
            with open(os.path.join(ROOT, rel), encoding='utf-8') as fh:
                cfg = json.load(fh)
            self.assertTrue(validate_config(cfg, case, ROOT))
            broken = copy.deepcopy(cfg)
            broken['material']['l0_mm'] = 0
            with self.assertRaises(ValueError): validate_config(broken, case, ROOT)
            broken = copy.deepcopy(cfg)
            broken['implementations']['historical']['uel'] = '../outside.for'
            with self.assertRaises(ValueError): validate_config(broken, case, ROOT)

    def test_historical_conventional_deck_and_uel_pairings(self):
        import hashlib
        for case in ('Case_2', 'Case_4'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as td, mock.patch.object(run_benchmark.shutil, 'which', return_value='abaqus'), mock.patch.object(run_benchmark.subprocess, 'run') as launch:
                launch.return_value.returncode = 0
                self.assertEqual(run_benchmark.run_solver_mode(case, 'historical', 'conventional', td, 1, 'abaqus', None), 0)
                with open(os.path.join(ROOT, run_benchmark.CFG_MAP[case]), encoding='utf-8') as fh: cfg=json.load(fh)['implementations']['conventional']
                with open(os.path.join(td, case+'_conventional_conventional.inp'), 'rb') as fh: self.assertEqual(hashlib.sha256(fh.read()).hexdigest().upper(), cfg['input_sha256'])
                with open(os.path.join(td, os.path.basename(cfg['uel'])), 'rb') as fh: self.assertEqual(hashlib.sha256(fh.read()).hexdigest().upper(), cfg['uel_sha256'])
                launch.assert_called_once()

    def test_conventional_rejects_wrong_uel_without_launching(self):
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as source, mock.patch.object(run_benchmark.shutil, 'which', return_value='abaqus'), mock.patch.object(run_benchmark.subprocess, 'run') as launch:
            bad = os.path.join(source, 'wrong.for')
            with open(bad, 'w', encoding='utf-8') as fh: fh.write('wrong')
            self.assertEqual(run_benchmark.run_solver_mode('Case_4', 'historical', 'conventional', td, 1, 'abaqus', bad), 9)
            launch.assert_not_called()

    def test_environment_never_claims_live_solver_from_path_detection(self):
        from io import StringIO
        with mock.patch.object(run_benchmark.shutil, 'which', return_value='/some/tool'), mock.patch('sys.stdout', new_callable=StringIO) as out:
            self.assertEqual(run_benchmark.check_env('abaqus'),0)
        result=json.loads(out.getvalue())
        self.assertEqual(result['offline_readiness'],'PASS')
        self.assertEqual(result['live_solver_readiness'],'UNVERIFIED')

if __name__ == '__main__':
    unittest.main()

