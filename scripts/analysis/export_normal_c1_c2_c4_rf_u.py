#!/usr/bin/env python3
"""Export authoritative Normal baseline RF-u (RF2 vs u2) CSVs for Cases 1, 2, and 4.

Copies the three verified authoritative Normal baseline curve CSVs byte-for-byte
under standardized names, writes a single combined tidy CSV, and generates a JSON
manifest with SHA-256 hashes, source .dat/.sta hashes, peak/terminal metrics, and
mandatory truncation/snap-back disclosures.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "results" / "validation" / "normal_baseline_20261218" / "rf_u_export_20261224"

CASES: list[dict[str, Any]] = [
    {
        "case": 1,
        "pbs_id": "1430160.mmaster02",
        "source_csv": "project_coordination/NORMAL_BASELINES_R3_CASE1_1430160_TERMINAL_CURVE_20261218.csv",
        "curve_meta_json": "project_coordination/NORMAL_BASELINES_R3_CASE1_1430160_TERMINAL_CURVE_20261218.json",
        "terminal_meta_json": "project_coordination/NORMAL_BASELINES_R3_CASE1_1430160_ODB_20261218.json",
        "export_csv": "normal_case1_1430160_rf_u.csv",
        "exit_status": 0,
        "run_status": "complete_severed",
        "queue": "shortq",
        "walltime": "05:35:41",
        "physical_elements": 30056,
        "solver_dat": "models/pandey_kumar_mode1/normal_baseline_20261217/harvest_20261218/1430160_terminal/solver.dat",
        "solver_sta": "models/pandey_kumar_mode1/normal_baseline_20261217/harvest_20261218/1430160_terminal/solver.sta",
        "disclosure": "Exit 0 complete run; 50 zero-delta u2 plateaus at u2=0.0086 mm (Step 1 inc 451..500) reflect hold protocol.",
    },
    {
        "case": 2,
        "pbs_id": "1430228.mmaster02",
        "source_csv": "project_coordination/NORMAL_BASELINES_R3_CASE2_1430228_CURVE_20261218.csv",
        "curve_meta_json": "project_coordination/NORMAL_BASELINES_R3_CASE2_1430228_CURVE_20261218.json",
        "terminal_meta_json": "project_coordination/NORMAL_BASELINES_R3_CASE2_1430228_TERMINAL_20261218.json",
        "export_csv": "normal_case2_1430228_rf_u.csv",
        "exit_status": 247,
        "run_status": "truncated_exit247_severed_by_rule",
        "queue": "mediumq",
        "walltime": "35:55:12",
        "physical_elements": 50024,
        "solver_dat": "models/pandey_kumar_mode1/normal_baseline_20261217/harvest_20261218/normal_case2_1430228/solver.dat",
        "solver_sta": "models/pandey_kumar_mode1/normal_baseline_20261217/harvest_20261218/normal_case2_1430228/solver.sta",
        "disclosure": "36 h watchdog kill (Exit 247) at 35:55:12; terminal RF2 (0.431% of peak) is a truncation value meeting the <=5% severance rule, not an Exit 0 completion. Contains expected Riks arc-length snap-back (u2 decreases) in Step 2.",
    },
    {
        "case": 4,
        "pbs_id": "1430588.mmaster02",
        "source_csv": "project_coordination/NORMAL_BASELINES_R3_CASE4_1430588_CURVE_20261218.csv",
        "curve_meta_json": "project_coordination/NORMAL_BASELINES_R3_CASE4_1430588_CURVE_20261218.json",
        "terminal_meta_json": "project_coordination/NORMAL_BASELINES_R3_CASE4_1430588_TERMINAL_20261218.json",
        "export_csv": "normal_case4_1430588_rf_u.csv",
        "exit_status": 0,
        "run_status": "complete_severed_exit0",
        "queue": "longq",
        "walltime": "32:38:42",
        "physical_elements": 155054,
        "solver_dat": "models/pandey_kumar_mode1/normal_baseline_20261217/harvest_20261218/normal_case4_1430588/solver.dat",
        "solver_sta": "models/pandey_kumar_mode1/normal_baseline_20261217/harvest_20261218/normal_case4_1430588/solver.sta",
        "disclosure": "Exit 0 complete run (32:38:42); severed at 0.110% of peak. Contains expected Riks arc-length snap-back (u2 decreases) in Step 2. Companion curve JSON retains legacy label TERMINAL_PBS_F while terminal JSON records state=F, exit_status=0.",
    },
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def inspect_curve(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        expected = ["u2_mm", "rf2_kn", "step", "increment"]
        if reader.fieldnames != expected:
            raise ValueError(f"{path}: unexpected header {reader.fieldnames!r}, expected {expected!r}")
        rows = list(reader)

    if not rows:
        raise ValueError(f"{path}: empty CSV")

    seen_keys: set[tuple[int, int]] = set()
    prev_key: tuple[int, int] | None = None
    prev_u2: float | None = None
    u2_decreases = 0
    u2_plateaus = 0
    peak_row: dict[str, Any] | None = None
    peak_rf2 = -math.inf

    for idx, r in enumerate(rows, start=1):
        u2 = float(r["u2_mm"])
        rf2 = float(r["rf2_kn"])
        step = int(r["step"])
        inc = int(r["increment"])
        if not (math.isfinite(u2) and math.isfinite(rf2)):
            raise ValueError(f"{path}: non-finite value at data row {idx}: {r}")
        if rf2 < 0:
            raise ValueError(f"{path}: negative rf2_kn at data row {idx}: {r}")
        key = (step, inc)
        if key in seen_keys:
            raise ValueError(f"{path}: duplicate (step, increment) {key} at data row {idx}")
        if prev_key is not None and key <= prev_key:
            raise ValueError(f"{path}: non-increasing (step, increment) {prev_key} -> {key}")
        seen_keys.add(key)
        prev_key = key

        if prev_u2 is not None:
            if u2 < prev_u2:
                u2_decreases += 1
            elif u2 == prev_u2:
                u2_plateaus += 1
        prev_u2 = u2

        if rf2 > peak_rf2:
            peak_rf2 = rf2
            peak_row = {"step": step, "increment": inc, "u2_mm": u2, "rf2_kn": rf2, "u2_raw": r["u2_mm"], "rf2_raw": r["rf2_kn"]}

    first = rows[0]
    last = rows[-1]
    term_rf2 = float(last["rf2_kn"])
    assert peak_row is not None
    return {
        "header": expected,
        "data_rows": len(rows),
        "first_row": {"step": int(first["step"]), "increment": int(first["increment"]), "u2_mm": first["u2_mm"], "rf2_kn": first["rf2_kn"]},
        "peak": {
            "step": peak_row["step"],
            "increment": peak_row["increment"],
            "u2_mm": peak_row["u2_raw"],
            "rf2_kn": peak_row["rf2_raw"],
        },
        "terminal": {
            "step": int(last["step"]),
            "increment": int(last["increment"]),
            "u2_mm": last["u2_mm"],
            "rf2_kn": last["rf2_kn"],
        },
        "terminal_pct_peak": round(100.0 * term_rf2 / peak_rf2, 4),
        "u2_strict_decreases": u2_decreases,
        "u2_zero_delta_plateaus": u2_plateaus,
        "rows_raw": rows,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    combined_path = OUT_DIR / "normal_c1_c2_c4_rf_u_combined.csv"
    combined_rows = 0
    manifest_cases: list[dict[str, Any]] = []

    with combined_path.open("w", encoding="utf-8", newline="\n") as cfh:
        writer = csv.writer(cfh, lineterminator="\n")
        writer.writerow(["case", "pbs_id", "exit_status", "run_status", "step", "increment", "u2_mm", "rf2_kn"])

        for spec in CASES:
            src_csv = REPO_ROOT / spec["source_csv"]
            dst_csv = OUT_DIR / spec["export_csv"]
            curve_meta = json.loads((REPO_ROOT / spec["curve_meta_json"]).read_text(encoding="utf-8"))
            src_dat = REPO_ROOT / spec["solver_dat"]
            src_sta = REPO_ROOT / spec["solver_sta"]

            dat_sha = sha256_file(src_dat)
            sta_sha = sha256_file(src_sta)
            if dat_sha != curve_meta["source_sha256"].upper():
                raise ValueError(f"Case {spec['case']} solver.dat SHA mismatch: {dat_sha} != {curve_meta['source_sha256']}")
            if sta_sha != curve_meta["status_sha256"].upper():
                raise ValueError(f"Case {spec['case']} solver.sta SHA mismatch: {sta_sha} != {curve_meta['status_sha256']}")

            shutil.copyfile(src_csv, dst_csv)
            src_sha = sha256_file(src_csv)
            dst_sha = sha256_file(dst_csv)
            if src_sha != dst_sha:
                raise ValueError(f"Case {spec['case']} byte-copy hash mismatch")

            stats = inspect_curve(dst_csv)
            if stats["data_rows"] != 1 + int(curve_meta["printed_accepted_states"]):
                raise ValueError(f"Case {spec['case']} row count mismatch vs curve metadata")

            for r in stats["rows_raw"]:
                writer.writerow([
                    spec["case"],
                    spec["pbs_id"],
                    spec["exit_status"],
                    spec["run_status"],
                    r["step"],
                    r["increment"],
                    r["u2_mm"],
                    r["rf2_kn"],
                ])
                combined_rows += 1

            manifest_cases.append({
                "case": spec["case"],
                "pbs_id": spec["pbs_id"],
                "queue": spec["queue"],
                "walltime": spec["walltime"],
                "exit_status": spec["exit_status"],
                "run_status": spec["run_status"],
                "physical_elements": spec["physical_elements"],
                "source_csv": spec["source_csv"],
                "export_csv": str(dst_csv.relative_to(REPO_ROOT)).replace("\\", "/"),
                "export_bytes": dst_csv.stat().st_size,
                "export_sha256": dst_sha,
                "source_csv_sha256": src_sha,
                "byte_identical_to_source": True,
                "solver_dat_path": spec["solver_dat"],
                "solver_dat_sha256": dat_sha,
                "solver_sta_path": spec["solver_sta"],
                "solver_sta_sha256": sta_sha,
                "curve_meta_json": spec["curve_meta_json"],
                "terminal_meta_json": spec["terminal_meta_json"],
                "header": stats["header"],
                "data_rows": stats["data_rows"],
                "printed_accepted_states": int(curve_meta["printed_accepted_states"]),
                "first_row": stats["first_row"],
                "peak": stats["peak"],
                "terminal": stats["terminal"],
                "terminal_pct_peak": stats["terminal_pct_peak"],
                "u2_strict_decreases": stats["u2_strict_decreases"],
                "u2_zero_delta_plateaus": stats["u2_zero_delta_plateaus"],
                "disclosure": spec["disclosure"],
            })

    manifest = {
        "schema": "normal_baseline_rf_u_export_v1",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "branch": "exp/normal-baselines-20261217",
        "uel": "EXP_V5_R3",
        "severance_rule": "RF2_terminal <= 5% of peak RF2",
        "combined_csv": {
            "path": str(combined_path.relative_to(REPO_ROOT)).replace("\\", "/"),
            "bytes": combined_path.stat().st_size,
            "sha256": sha256_file(combined_path),
            "header": ["case", "pbs_id", "exit_status", "run_status", "step", "increment", "u2_mm", "rf2_kn"],
            "data_rows": combined_rows,
        },
        "cases": manifest_cases,
        "excluded_case_note": "Case 3 Normal benchmark (1430156) was abandoned/user-stopped at 29h09m and is excluded; Case 3 BAND6 (1431420) is running on longq.",
        "master_goal_status": "OPEN",
    }

    manifest_path = OUT_DIR / "normal_c1_c2_c4_rf_u_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Exported {len(manifest_cases)} per-case CSVs + combined CSV ({combined_rows} rows) -> {OUT_DIR}")
    print(f"Manifest SHA-256: {sha256_file(manifest_path)}")


if __name__ == "__main__":
    main()
