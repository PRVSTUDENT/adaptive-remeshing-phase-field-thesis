import importlib.util
import pathlib
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


def load_module(rel_path, mod_name):
    p = REPO_ROOT / rel_path
    spec = importlib.util.spec_from_file_location(mod_name, str(p))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestFinalStageRefinementTrigger(unittest.TestCase):
    def test_case1_earlier_stage_unchanged(self):
        c1 = load_module(
            "models/pandey_kumar_mode1/291_method_c_case1/generate_case1_adaptive_corridor_mesh.py",
            "gen_c1_test"
        )
        spec = c1.compute_narrow_band_spec(tip_x=0.7417, tip_y=0.5000)
        self.assertFalse(spec["final_stage_full_area"])
        self.assertEqual(spec["band_type"], "NARROW_DAMAGE_FOLLOWING_BAND")
        self.assertAlmostEqual(spec["x_max"], 0.7917, places=4)
        self.assertIsNone(spec["final_stage_x_min"])

    def test_case1_forward_90pct_trigger(self):
        c1 = load_module(
            "models/pandey_kumar_mode1/291_method_c_case1/generate_case1_adaptive_corridor_mesh.py",
            "gen_c1_test2"
        )
        spec = c1.compute_narrow_band_spec(tip_x=0.9050, tip_y=0.5000)
        self.assertTrue(spec["final_stage_full_area"])
        self.assertEqual(spec["band_type"], "FINAL_STAGE_FULL_REMAINING_AREA")
        self.assertAlmostEqual(spec["x_max"], 1.0000, places=4)
        self.assertLessEqual(spec["final_stage_x_min"], 0.9000)
        self.assertGreaterEqual(spec["final_stage_x_min"], 0.5500)

    def test_case1_explicit_rollback_trigger(self):
        c1 = load_module(
            "models/pandey_kumar_mode1/291_method_c_case1/generate_case1_adaptive_corridor_mesh.py",
            "gen_c1_test3"
        )
        spec = c1.compute_narrow_band_spec(tip_x=0.7417, tip_y=0.5000, final_stage_full_area=True, final_stage_x_min=0.7817)
        self.assertTrue(spec["final_stage_full_area"])
        self.assertAlmostEqual(spec["final_stage_x_min"], 0.7817, places=4)
        self.assertAlmostEqual(spec["x_max"], 1.0000, places=4)

    def test_case2_earlier_stage_unchanged(self):
        c2 = load_module(
            "models/pandey_kumar_mode1/292_method_c_case2/generate_case2_adaptive_corridor_mesh.py",
            "gen_c2_test"
        )
        spec = c2.compute_corridor_spec(tip_x=0.5859, tip_y=0.5733)
        self.assertFalse(spec["final_stage_full_area"])
        self.assertEqual(spec["band_type"], "CASE2_DUAL_CORRIDOR_WAKE_PRESERVING")
        self.assertAlmostEqual(spec["secondary_band"]["x_max"], 0.8500, places=4)

    def test_case2_forward_90pct_and_rollback_clear_of_hole(self):
        c2 = load_module(
            "models/pandey_kumar_mode1/292_method_c_case2/generate_case2_adaptive_corridor_mesh.py",
            "gen_c2_test2"
        )
        spec_fwd = c2.compute_corridor_spec(tip_x=0.9100, tip_y=0.6300)
        self.assertTrue(spec_fwd["final_stage_full_area"])
        self.assertEqual(spec_fwd["band_type"], "CASE2_FINAL_STAGE_FULL_REMAINING_AREA")
        self.assertGreater(spec_fwd["final_stage_x_min"], c2.HOLE_X + c2.HOLE_R)

        spec_rb = c2.compute_corridor_spec(tip_x=0.5859, tip_y=0.5733, final_stage_full_area=True, final_stage_x_min=0.8400)
        self.assertTrue(spec_rb["final_stage_full_area"])
        self.assertAlmostEqual(spec_rb["final_stage_x_min"], 0.8400, places=4)
        self.assertAlmostEqual(spec_rb["secondary_band"]["x_max"], 0.8400, places=4)


if __name__ == "__main__":
    unittest.main()
