from pathlib import Path
import sys

TESTS_DIR = Path(__file__).resolve().parent
CTRL_DIR = TESTS_DIR.parent
if str(CTRL_DIR) not in sys.path:
    sys.path.insert(0, str(CTRL_DIR))

import harvest_autodrv_run as harv


def test_forbidden_paths_blocked():
    for bad in [
        "coarse.odb",
        "attempts/c1/run.DAT",
        "donor/coarse_donor/odb_extract.json.gz",
        "run.res",
        "run.stt",
        "run.msg",
        "../secret.json",
        "/etc/passwd",
    ]:
        assert harv._is_forbidden_path(bad), f"Expected forbidden: {bad}"

    for good in [
        "run_summary.json",
        "full_history.csv",
        "driver.log.jsonl",
        "attempts/cycle01_att01_h0/prepare_meta.json",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V2.log",
        "donor/coarse_donor/cb_hold_receipt_v3.manifest",
    ]:
        assert not harv._is_forbidden_path(good), f"Expected allowed: {good}"


def test_parse_qstat_xf_on_real_v1_evidence():
    ev_root = CTRL_DIR / "autonomous_driver_v1_evidence"
    q1 = harv.parse_qstat_xf(
        (ev_root / "case1_real_v1" / "qstat_xf_1430241.mmaster02.txt").read_text(encoding="utf-8")
    )
    assert q1["job_name"] == "PK_AUTODRV_C1_SINGLEJOB_EQ_V1"
    assert q1["job_state"] == "F"
    assert q1["exit_status"] == 0
    assert q1["walltime"] == "00:59:42"

    q4 = harv.parse_qstat_xf(
        (ev_root / "case4_real_v1" / "qstat_xf_1430242.mmaster02.txt").read_text(encoding="utf-8")
    )
    assert q4["job_name"] == "PK_AUTODRV_C4_SINGLEJOB_EQ_V1"
    assert q4["exit_status"] == 137
    assert q4["mem"] == "16777220kb"


def test_summarize_harvest_on_case2_v5():
    ev_c2 = CTRL_DIR / "autonomous_driver_v1_evidence" / "case2_real_v5"
    summary = harv.summarize_harvest(ev_c2, {"exit_status": 0})
    assert summary["run_summary"]["status"] == "COMPLETED_SEVERANCE"
    assert abs(summary["run_summary"]["final_rf2_pct_of_peak"] - 4.893) < 1e-6
    hm = summary["history_metrics"]
    assert hm["accepted_cycles"] == 23
    assert hm["rejected_attempts"] == 0
    assert hm["total_d_healing_accepted"] == 0
    assert hm["total_h_healing_accepted"] == 0
    assert hm["max_hanging_ties_accepted"] == 0
    assert hm["all_holes_untouched_accepted"] is True
    assert hm["max_abs_rf2_hold_jump_pct_accepted"] <= 5.0
    assert "run_summary.json" in summary["file_hashes_sha256"]
