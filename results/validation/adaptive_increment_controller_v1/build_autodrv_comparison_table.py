#!/usr/bin/env python3
"""Build versioned CSV + Markdown summary table across autonomous driver runs."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from harvest_autodrv_run import parse_qstat_xf, summarize_harvest

CTRL_DIR = Path(__file__).resolve().parent
EV_ROOT = CTRL_DIR / "autonomous_driver_v1_evidence"

DEFAULT_RUNS = [
    ("Case 2 V5 (1-hole)", "case2_real_v5"),
    ("Case 1 V1 (SENP, preserved snap stop)", "case1_real_v1"),
    ("Case 4 V1 (7-hole, preserved OOM)", "case4_real_v1"),
    ("Case 1 V2 (SENP)", "case1_real_v2"),
    ("Case 4 V2 (7-hole)", "case4_real_v2"),
    ("Case 3 V1 (3-hole pin-hole BC)", "case3_real_v1"),
]

CSV_COLUMNS = [
    "run_label",
    "evidence_dir",
    "job_id",
    "exit_status",
    "status",
    "severance_achieved",
    "accepted_cycles",
    "rejected_attempts",
    "coarse_elems",
    "final_elems",
    "max_hanging_ties",
    "peak_rf2_kN",
    "final_rf2_kN",
    "final_rf2_pct_of_peak",
    "max_abs_rf2_hold_jump_pct",
    "d_healing_total",
    "h_healing_total",
    "holes_untouched",
    "walltime",
    "peak_mem",
]


def _extract_row(label: str, ev_dir: Path) -> dict[str, Any]:
    qstat_files = sorted(ev_dir.glob("qstat_xf_*.txt"))
    qinfo: dict[str, Any] = {}
    job_id = ""
    if qstat_files:
        qf = qstat_files[-1]
        job_id = qf.stem.replace("qstat_xf_", "")
        qinfo = parse_qstat_xf(qf.read_text(encoding="utf-8"))

    summary = summarize_harvest(ev_dir, qinfo)
    rs = summary.get("run_summary") or {}
    hm = summary.get("history_metrics") or {}

    coarse_elems = ""
    fh_path = ev_dir / "full_history.csv"
    if fh_path.is_file():
        with fh_path.open("r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                if row.get("kind") == "COARSE_DONOR":
                    coarse_elems = row.get("elems", "")
                    break

    status = rs.get("status")
    if not status and qinfo.get("exit_status") == 137:
        status = "FAILED_OOM_EXIT_137"

    return {
        "run_label": label,
        "evidence_dir": ev_dir.name,
        "job_id": job_id,
        "exit_status": qinfo.get("exit_status", ""),
        "status": status or "UNKNOWN",
        "severance_achieved": rs.get("severance_achieved", False),
        "accepted_cycles": hm.get("accepted_cycles", 0),
        "rejected_attempts": hm.get("rejected_attempts", 0),
        "coarse_elems": coarse_elems,
        "final_elems": hm.get("max_elems_accepted", ""),
        "max_hanging_ties": hm.get("max_hanging_ties_accepted", ""),
        "peak_rf2_kN": rs.get("peak_rf2_kN", ""),
        "final_rf2_kN": rs.get("final_rf2_kN", ""),
        "final_rf2_pct_of_peak": rs.get("final_rf2_pct_of_peak", ""),
        "max_abs_rf2_hold_jump_pct": hm.get("max_abs_rf2_hold_jump_pct_accepted", ""),
        "d_healing_total": hm.get("total_d_healing_accepted", ""),
        "h_healing_total": hm.get("total_h_healing_accepted", ""),
        "holes_untouched": hm.get("all_holes_untouched_accepted", ""),
        "walltime": qinfo.get("walltime", ""),
        "peak_mem": qinfo.get("mem", ""),
    }


def build_table(ev_root: Path, out_csv: Path, out_md: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for label, dirname in DEFAULT_RUNS:
        d = ev_root / dirname
        if d.is_dir():
            rows.append(_extract_row(label, d))

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    md_lines = [
        "# Autonomous Driver v1 Multi-Case Comparison Table",
        "",
        "| Run | Job ID | Exit | Status | Acc/Rej | Elems (C0 -> End) | Peak RF2 [kN] | Final RF2 (% Peak) | Max abs(Hold Jump) [%] | Heal (d/H) | Ties | Walltime | Peak Mem |",
        "|---|---|---:|---|---|---|---:|---:|---:|---|---:|---|---|",
    ]
    for r in rows:
        elems = f"{r['coarse_elems']} -> {r['final_elems']}" if r["coarse_elems"] != "" else "—"
        rf_end = (
            f"{r['final_rf2_kN']:.4f} ({r['final_rf2_pct_of_peak']:.2f}%)"
            if isinstance(r["final_rf2_kN"], (int, float))
            and isinstance(r["final_rf2_pct_of_peak"], (int, float))
            else "—"
        )
        peak_s = f"{r['peak_rf2_kN']:.4f}" if isinstance(r["peak_rf2_kN"], (int, float)) else "—"
        jump_s = (
            f"{r['max_abs_rf2_hold_jump_pct']:.3f}%"
            if isinstance(r["max_abs_rf2_hold_jump_pct"], (int, float))
            else "—"
        )
        heal_s = (
            f"{r['d_healing_total']}/{r['h_healing_total']}"
            if r["d_healing_total"] != ""
            else "—"
        )
        ties_s = str(r["max_hanging_ties"]) if r["max_hanging_ties"] not in ("", None) else "—"
        md_lines.append(
            f"| {r['run_label']} | `{r['job_id']}` | {r['exit_status']} | `{r['status']}` "
            f"| {r['accepted_cycles']}/{r['rejected_attempts']} | {elems} | {peak_s} | {rf_end} "
            f"| {jump_s} | {heal_s} | {ties_s} | {r['walltime']} | {r['peak_mem']} |"
        )
    out_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", default=str(EV_ROOT))
    parser.add_argument(
        "--out-csv",
        default=str(CTRL_DIR / "AUTONOMOUS_DRIVER_V1_COMPARISON_TABLE.csv"),
    )
    parser.add_argument(
        "--out-md",
        default=str(CTRL_DIR / "AUTONOMOUS_DRIVER_V1_COMPARISON_TABLE.md"),
    )
    args = parser.parse_args(argv)
    rows = build_table(Path(args.evidence_root), Path(args.out_csv), Path(args.out_md))
    print(json.dumps({"rows_written": len(rows), "out_csv": args.out_csv, "out_md": args.out_md}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
