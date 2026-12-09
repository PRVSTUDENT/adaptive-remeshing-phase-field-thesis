"""Work-directory visualization tests using synthetic, explicitly labeled data."""
import csv
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'visualization'))
import generate_all_visualizations as visual
from generate_comparison_plots import plot_load_displacement

class WorkdirVisualizationTests(unittest.TestCase):
    def test_synthetic_new_results_for_each_case(self):
        for case in ('Case_1','Case_2','Case_3','Case_4'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as td:
                root=Path(td); source=root/'results'; (source/'raw_data').mkdir(parents=True); (source/'load_displacement').mkdir()
                frame={'node_coords':{'1':[0,0],'2':[1,0],'3':[1,1],'4':[0,1]},'elements':[[1,2,3,4]],'d_nodal':{'1':0,'2':0.1,'3':0.5,'4':1.0}}
                (source/'raw_data/frame.json').write_text(json.dumps(frame), encoding='utf-8')
                manifest={'case_id':case,'frames':[{'cycle':0,'step':1,'increment':1,'kind':'cycle_json','path':'raw_data/frame.json'}]}
                (source/'raw_data/frame_manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
                (source/'load_displacement/curve.csv').write_text('u2_rp_mm,rf2_rp_kN\n0,0\n0.1,1\n0.08,0.8\n',encoding='utf-8')
                result=visual.run_for_case(case,'workdir',str(source),str(root/'out'),60,2,False,True,True)
                self.assertEqual(result['source_kind'],'workdir')
                self.assertEqual(result['status'],'PARTIAL_WORKDIR_AVAILABILITY')
                self.assertTrue((root/'out'/case/(case+'_load_displacement_curve.png')).is_file())
                self.assertTrue(any('energy_balance CSV' in m for m in result['missing_or_limitations']))
    def test_plot_preserves_snapback_order_and_sign(self):
        import matplotlib.axes
        rows=[{'u2_rp_mm':'0','rf2_rp_kN':'0'},{'u2_rp_mm':'1','rf2_rp_kN':'-2'},{'u2_rp_mm':'0.5','rf2_rp_kN':'-1'}]
        observed=[]; original=matplotlib.axes.Axes.plot
        def spy(self, *args, **kwargs):
            observed.append((args[0],args[1]));return original(self,*args,**kwargs)
        with tempfile.TemporaryDirectory() as td, mock.patch.object(matplotlib.axes.Axes,'plot',spy):
            plot_load_displacement(rows, os.path.join(td,'curve.png'),'synthetic',dpi=60)
        self.assertEqual(observed[0],([0.,1.,.5],[0.,-2.,-1.]))
    def test_nonfinite_curve_fails(self):
        with tempfile.TemporaryDirectory() as td, self.assertRaises(ValueError):
            plot_load_displacement([{'u2_rp_mm':'nan','rf2_rp_kN':'1'}],os.path.join(td,'curve.png'),'invalid')
    def test_frame_path_cannot_escape_source(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                visual.resolve_source_file(td, '../outside.json')

    def test_wrong_case_manifest_fails(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'raw_data').mkdir();(p/'raw_data/frame_manifest.json').write_text(json.dumps({'case_id':'Case_2','frames':[{'cycle':0}]}),encoding='utf-8')
            with self.assertRaises(ValueError):visual.run_for_case('Case_1','workdir',td,str(p/'out'),60,2,False,True,True)

if __name__ == '__main__': unittest.main()
