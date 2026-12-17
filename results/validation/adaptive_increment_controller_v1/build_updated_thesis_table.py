#!/usr/bin/env python3
"""Build THESIS_COMPARISON_TABLE_20261217_UPDATED.{csv,md} from the committed HND-020 table + new verified rows."""
from __future__ import annotations

import csv
import json
from pathlib import Path

THIS = Path(__file__).resolve().parent
SRC = THIS / "THESIS_COMPARISON_TABLE_20261217.csv"
MET = THIS / "C2_R125_NOLS_CYCLE_METRICS.json"
OUT_CSV = THIS / "THESIS_COMPARISON_TABLE_20261217_UPDATED.csv"
OUT_MD = THIS / "THESIS_COMPARISON_TABLE_20261217_UPDATED.md"


def main() -> int:
    rows = list(csv.DictReader(SRC.open(encoding="utf-8", newline="")))
    cols = list(rows[0].keys())
    cyc = json.loads(MET.read_text(encoding="utf-8"))["cycles"]
    labels = [f"C0{i+1}" if c["label"].startswith(f"C0{i+1}_") else c["label"].split("_")[0] for i, c in enumerate(cyc)]
    elems_seq = "2906(C00) -> " + " -> ".join(str(c["elems"]) for c in cyc)
    job_ids = "C00 1429595; " + "; ".join(f"{lab} {c['dc_pbs_job_id'].split('.')[0]}/{c['pbs_job_id'].split('.')[0]}" for lab, c in zip(labels, cyc))
    # failures
    job_ids += "; C05 FAIL 1429908; C05B FAIL 1429910"
    jumps = "; ".join(
        f"{lab}: HoldEnd RF2 {c['rf2_hold_end_jump_pct']:+.3f}% (inc1 {c['rf2_transfer_inc1_jump_pct']:+.3f}%), E_el {c['e_el_hold_end_jump_pct']:+.3f}%, E_fr {c['e_fr_hold_end_jump_pct']:+.3f}%"
        for lab, c in zip(labels, cyc)
    )
    total_wall = sum(int(c["pbs_walltime"].split(":")[0]) * 60 + int(c["pbs_walltime"].split(":")[1]) for c in cyc)
    new_case2 = {
        "case": "Case 2 (Off-Axis Hole)",
        "workflow": "EXP_V5_R2 R125 NOLS smaller-step conforming loop (C01-C07; Step-2 NOLS; Step-1 NOLS-hold diagnostic from C05C)",
        "provenance": "DIRECTLY_VERIFIED (harvested DAT/ODB/qstat + C2_R125_NOLS_CYCLE_METRICS.json)",
        "source_job_ids": job_ids,
        "peak_rf2_kN": "0.639831 (C03 end; per-cycle terminal maxima)",
        "elements_min_max": elems_seq + " (0 hanging ties)",
        "walltime_s": f"{total_wall} (sum of 7 SOLVE runtimes; DCs ~26 s each)",
        "per_cycle_transfer_jumps": jumps,
        "terminal_state": "C06/C07 Exit 0: crack reaches hole rim, tip (0.5888,0.5709), rim_dist=0.0000 mm (C00 0.1128 mm), arrest at rim; C05 (1429908) and C05B (1429910) Step-1 Hold Exit 1 (LINE SEARCH pinning at d=1.0 donor); C06 hold RF2 -12.1% (68 inc) exceeds +/-5%",
    }
    new_case4 = {
        "case": "Case 4/5 (Seven-Hole)",
        "workflow": "EXP_V5_R2 Near-Peak Donor V6 Cosine (C2 raised-cosine tabular amplitude) - Abaqus verified",
        "provenance": "DIRECTLY_VERIFIED (1429890 evidence + G_CKPT_AUDIT_1429890_C4_V6_COSINE_HOLD.json; independent rerun by free-auditor)",
        "source_job_ids": "1429888 (DC) / 1429890 (SOLVE); parent 1429651 (V5)",
        "peak_rf2_kN": "0.803840 (hold terminal u2=0.006350)",
        "elements_min_max": "2566 (2465 Q4 + 101 T3; 2688 nodes)",
        "walltime_s": "703.8 (PBS 00:11:47, 1000/1000 increments)",
        "per_cycle_transfer_jumps": "Donor hold only (no transfer yet); G_CKPT_06: ramp incremental 8.09e-8 PASS, ramp cumulative 1.697e-6 FAIL; hold inc 1.42e-9 / cum 2.17e-8 PASS",
        "terminal_state": "Exit 0; G_CKPT audit overall FAIL: G1 PASS 4.38e-8, G2 FAIL 2.208e-6>1e-6, G3 PASS, G4 PASS, G5 FAIL max_d 0.4957<0.50, G6 FAIL (cumulative)",
    }
    rows.append(new_case2)
    rows.append(new_case4)
    with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    # markdown
    lines = [
        "# Thesis Comparison Table: Normal Refined vs Method C (updated 2026-12-17, HND-020 continuation)",
        "",
        "Provenance labels: `DIRECTLY_VERIFIED` (parsed/recomputed directly from harvested ODB/DAT/qstat/audit) | `REPORTED_ONLY` (historical records not re-parsed from raw cluster ODBs).",
        "",
        "| Case | Workflow | Provenance | Source Job IDs | Peak RF2 (kN) | Elements | Walltime (s) | Per-Cycle Transfer Jumps | Terminal State |",
        "|---|---|---|---|---|---:|---|---|---|",
    ]
    for r in rows:
        lines.append("| " + " | ".join(str(r[c]).replace("|", "/") for c in cols) + " |")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("WROTE", OUT_CSV, OUT_MD)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
