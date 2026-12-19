from pathlib import Path
import sys

TESTS_DIR = Path(__file__).resolve().parent
CTRL_DIR = TESTS_DIR.parent
if str(CTRL_DIR) not in sys.path:
    sys.path.insert(0, str(CTRL_DIR))

import build_autodrv_comparison_table as tbl
import plot_autodrv_summary as plt_mod


def test_single_and_multi_case_plotting(tmp_path: Path):
    ev_root = CTRL_DIR / "autonomous_driver_v1_evidence"
    c2 = ev_root / "case2_real_v5"
    c1 = ev_root / "case1_real_v1"

    saved_single = plt_mod.plot_single_run(c2, tmp_path / "c2_single")
    assert len(saved_single) == 2
    for p in saved_single:
        assert p.is_file() and p.stat().st_size > 5000

    saved_multi = plt_mod.plot_multi_case_comparison(
        [("Case 2 V5", c2), ("Case 1 V1 (snap)", c1)],
        tmp_path / "multi_cmp",
    )
    assert len(saved_multi) == 2
    for p in saved_multi:
        assert p.is_file() and p.stat().st_size > 5000


def test_build_comparison_table(tmp_path: Path):
    ev_root = CTRL_DIR / "autonomous_driver_v1_evidence"
    out_csv = tmp_path / "cmp.csv"
    out_md = tmp_path / "cmp.md"
    rows = tbl.build_table(ev_root, out_csv, out_md)
    assert len(rows) >= 3
    by_dir = {r["evidence_dir"]: r for r in rows}
    assert by_dir["case2_real_v5"]["status"] == "COMPLETED_SEVERANCE"
    assert by_dir["case2_real_v5"]["severance_achieved"] is True
    assert by_dir["case1_real_v1"]["status"] == "STOPPED_PHYSICAL_SNAP_EVENT"
    assert by_dir["case4_real_v1"]["status"] == "FAILED_OOM_EXIT_137"
    assert out_csv.is_file() and out_md.is_file()
