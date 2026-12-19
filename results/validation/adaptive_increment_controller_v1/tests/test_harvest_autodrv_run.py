from pathlib import Path
import json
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


def _make_synthetic_snapshot(dest: Path, cycle: int, attempt_id: str, d_scale: float) -> None:
    snap_dir = dest / "attempts" / attempt_id
    snap_dir.mkdir(parents=True, exist_ok=True)
    nodes = []
    for j in range(3):
        for i in range(3):
            nodes.append([j * 3 + i + 1, float(i), float(j)])
    quads = []
    eid = 100
    for j in range(2):
        for i in range(2):
            n1 = j * 3 + i + 1
            n2 = n1 + 1
            n3 = (j + 1) * 3 + i + 1
            n4 = n3 + 1
            quads.append([eid, n1, n2, n4, n3])
            eid += 1
    d_node = [[n[0], (n[0] % 5) * 0.2 * d_scale + 0.1] for n in nodes]
    snap = {
        "schema": "AUTONOMOUS_DRIVER_MESH_DAMAGE_SNAPSHOT_V1",
        "attempt_id": attempt_id,
        "cycle": cycle,
        "attempt_index": 1,
        "accepted": True,
        "status": "OK",
        "phase": "post_solve",
        "label": "synthetic",
        "case_id": "case1",
        "u2_mm": 1.0,
        "rf2_kN": 2.0,
        "max_d": 0.9,
        "tip_xy_mm": [1.0, 1.0],
        "nodes": nodes,
        "quads": quads,
        "tris": [],
        "d_node": d_node,
        "d_elem": [],
    }
    (snap_dir / "mesh_damage_snapshot.json").write_text(json.dumps(snap), encoding="utf-8")


def test_render_per_cycle_mesh_damage_images(tmp_path):
    dest = tmp_path / "dest"
    dest.mkdir()
    _make_synthetic_snapshot(dest, 1, "cycle01_att01_h0", 1.0)
    _make_synthetic_snapshot(dest, 2, "cycle02_att01_h0", 0.5)

    result = harv.render_per_cycle_mesh_damage_images(dest)
    assert len(result) == 2

    out_dir = dest / "figures" / "cycle_mesh_damage"
    pngs = sorted(out_dir.glob("*.png"))
    assert len(pngs) == 2
    assert all(p.stat().st_size > 0 for p in pngs)

    summary = harv.summarize_harvest(dest, {"exit_status": 0})
    assert "per_cycle_images" in summary
    assert len(summary["per_cycle_images"]) == 2
