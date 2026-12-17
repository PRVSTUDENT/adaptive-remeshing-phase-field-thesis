#!/usr/bin/env python3
"""Build final THESIS_COMPARISON_TABLE_20261217_FINAL.{csv,md}: base HND-020 table + R125 NOLS C01-C08 + Case 1 C01-C04 + Case 4 V7C."""
from __future__ import annotations

import csv, json
from pathlib import Path

THIS = Path(__file__).resolve().parent
SRC = THIS / "THESIS_COMPARISON_TABLE_20261217.csv"
OUT_CSV = THIS / "THESIS_COMPARISON_TABLE_20261217_FINAL.csv"
OUT_MD = THIS / "THESIS_COMPARISON_TABLE_20261217_FINAL.md"


def main() -> int:
    rows = list(csv.DictReader(SRC.open(encoding="utf-8", newline="")))
    cols = list(rows[0].keys())
    c2 = json.loads((THIS / "C2_R125_NOLS_CYCLE_METRICS.json").read_text(encoding="utf-8"))["cycles"]
    c1 = [json.loads((THIS / f"C1_C0{i}_CYCLE_METRICS.json").read_text(encoding="utf-8")) for i in (1, 2, 3, 4, 5)]
    lab = [c["label"].split("_")[0] for c in c2]
    c2_jobs = "C00 1429595; " + "; ".join(f"{l} {c['dc_pbs_job_id'].split('.')[0]}/{c['pbs_job_id'].split('.')[0]}" for l, c in zip(lab, c2)) + "; C05 DC 1429907/SOLVE 1429908 FAIL; C05B DC 1429909/SOLVE 1429910 FAIL"
    c2_jumps = "; ".join(f"{l}: hold RF2 {c['rf2_hold_end_jump_pct']:+.3f}% E_fr {c['e_fr_hold_end_jump_pct']:+.2f}%" for l, c in zip(lab, c2))
    c2_row = {
        "case": "Case 2 (Off-Axis Hole)",
        "workflow": "EXP_V5_R2 R125 NOLS smaller-step conforming loop C01-C08 (NOLS-hold declared protocol; hole-rim breach at C06; post-hole severance at C08) + ROLLBACK-ON-GATE-BREACH",
        "provenance": "DIRECTLY_VERIFIED (harvested DAT/ODB/qstat; C2_R125_NOLS_CYCLE_METRICS.json)",
        "source_job_ids": c2_jobs,
        "peak_rf2_kN": "0.6398 (C03 end); C08 max 0.5406 @inc271",
        "elements_min_max": "2906(C00)->2983->3204->3211->3234->3249->3233->3310->3310 (0 hanging ties)",
        "walltime_s": "sum of solve runtimes ~61 min incl C08 26:36",
        "per_cycle_transfer_jumps": c2_jumps,
        "terminal_state": "C06 1429954 hole-rim breach (rim 0.0000 mm); C07 1429956 arrest; C08 1429959 post-hole re-nucleation (53+36 d>=0.5 nodes; far side to x=1.0) and RF2 0.4895->0.0232 kN (-95.3%) -> SEVERANCE; C05/C05B hold LS-pinning failures preserved; C06 hold RF2 -12.14% (gate-exceeding motivating event)",
    }
    c1_jobs = "; ".join(f"C0{i+1} {r['dc_pbs_job_id'].split('.')[0]}/{r['pbs_job_id'].split('.')[0]}" for i, r in enumerate(c1))
    c1_row = {
        "case": "Case 1 (Single Edge Notch)",
        "workflow": "EXP_V5_R2 R125 NOLS conforming loop C01-C05 (donor 1429623 Step-1 Inc288 early trigger max_d 0.375; NOLS-hold protocol; ROLLBACK-ON-GATE-BREACH)",
        "provenance": "DIRECTLY_VERIFIED (C1_C01..C05_CYCLE_METRICS.json; harvested DAT/ODB/qstat)",
        "source_job_ids": c1_jobs,
        "peak_rf2_kN": "1.0330 (C05 end)",
        "elements_min_max": "2906(Inc288)->2953->3085->3431->4121->4929 (0 hanging ties)",
        "walltime_s": "sum 3:33+3:00+2:00+3:18+5:50 = 17:41 (solves), DC ~25 s each",
        "per_cycle_transfer_jumps": "; ".join(f"C0{i+1}: hold RF2 {r['rf2_hold_end_jump_pct']:+.3f}% E_el {r['e_el_hold_end_jump_pct']:+.3f}% E_fr {r['e_fr_hold_end_jump_pct']:+.2f}%" for i, r in enumerate(c1)),
        "terminal_state": "C01-C05 all Exit 0 gate PASS (heal 0): u2 0.006934->0.008434 mm; max_d 0.3748->0.4423->0.4921->0.5479->0.6253->0.7815; RF2_end 0.925->0.955->0.984->1.012->1.033 kN; C05 tip (0.520,0.498), 10 nodes d>=0.5; severance not yet reached",
    }
    v7c_row = {
        "case": "Case 4/5 (Seven-Hole)",
        "workflow": "EXP_V5_R2 V7C cosine donor (u2_hold 0.00650, dt 0.0005 -> 2000 inc)",
        "provenance": "DIRECTLY_VERIFIED (1429962 evidence; G_CKPT_AUDIT_1429962_C4_V7C_COSINE_HOLD.json)",
        "source_job_ids": "1429961 (DC) / 1429962 (SOLVE Exit 0 00:29:05)",
        "peak_rf2_kN": "0.557348 (terminal u2=0.0065)",
        "elements_min_max": "2566 (2465 Q4 + 101 T3; 2688 nodes; 7 holes)",
        "walltime_s": "1745.0 (PBS 00:29:05, cput 00:26:16)",
        "per_cycle_transfer_jumps": "Donor hold only (no transfer); G6 hold inc 2.90e-10 / cum -1.84e-9 PASS; G6 ramp inc 3.784e-5 / cum -2.516e-4 FAIL",
        "terminal_state": "Exit 0; audit overall FAIL: G1 PASS 4.18e-8, G2 FAIL 5.958e-6>1e-6, G3 PASS, G4 PASS, G5 PASS max_d 1.0 (x_tip 0.774) [V6 0.4957 FAIL], G6 FAIL; V7 1429960 DC Ex1 preserved; Case 4 first-remesh preparation assessment written (no receiver yet)",
    }
    rows += [c2_row, c1_row, v7c_row]
    with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    lines = [
        "# Thesis Comparison Table: Normal Refined vs Method C (FINAL 2026-12-17)",
        "",
        "Provenance labels: `DIRECTLY_VERIFIED` | `REPORTED_ONLY`. Protocol: `project_coordination/PROTOCOL_ROLLBACK_ON_GATE_BREACH_20261217.md`.",
        "",
        "| Case | Workflow | Provenance | Source Job IDs | Peak RF2 (kN) | Elements | Walltime (s) | Per-Cycle Transfer Jumps | Terminal State |",
        "|---|---|---|---|---|---:|---|---|---|",
    ]
    for r in rows:
        lines.append("| " + " | ".join(str(r[c]).replace("|", "/") for c in cols) + " |")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("WROTE", OUT_CSV.name, OUT_MD.name, "rows", len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
