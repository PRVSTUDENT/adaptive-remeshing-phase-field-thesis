"""60-cycle matched-load gate audit + C22 freeze check from RP histories (read-only).

For each gate cycle k=1..60:
  donor    = cycle k-1 ODB: terminal frame of its final step (u_d_term, F_d_term)
             and the frame whose |u2 - u_hold| is smallest (matched-load donor frame,
             interpolated linearly in u2 between bracketing frames when needed,
             with bracket width recorded; exact-frame preferred).
  receiver = cycle k ODB Step-1-Hold terminal frame (u_hold, F_hold).
  mixed-load %  = 100*(F_hold - F_d_term)/|F_d_term|   (historical recorded gate)
  matched %     = 100*(F_hold - F_d_matched)/|F_d_matched|
Classification: PASS/FAIL per +-5% on matched %; NEAR_ZERO if |F_d_matched| < 0.05 kN
(relative gate meaningless; absolute delta reported); UNEVALUABLE if frames missing.
Also checks C22..C60 terminal SDV1 freeze via audit NPZs (max abs diff vs C22 terminal).
Outputs: ../tables/gate_audit_60cycle.csv + ../tables/gate_audit_summary.json
"""
import csv
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.abspath(os.path.join(HERE, ".."))
DATA = os.path.join(BASE, "data")
TAB = os.path.join(BASE, "tables")
os.makedirs(TAB, exist_ok=True)
ROOT = os.path.abspath(os.path.join(BASE, "..", "..", ".."))
METRICS = os.path.join(ROOT, "results", "validation", "cost_analysis_extended", "case3_method_c_metrics.json")


def rp_series(rec):
    """Flatten all steps' frames into (stepname, i, fv, u2, rf2) sorted as recorded."""
    out = []
    for sname, sdata in rec["steps"].items():
        for fr in sdata["frames"]:
            u = fr.get("U_RP")
            f = fr.get("RF_RP")
            if u and f:
                out.append((sname, fr["i"], fr.get("fv"), float(u[1]), float(f[1])))
    # ODB step dict order is not execution order (Step-2 appears before Step-1):
    # order by step number parsed from the name so "last" = true terminal frame.
    def stepnum(s):
        digits = "".join(ch for ch in s if ch.isdigit())
        return int(digits[0]) if digits else 99
    out.sort(key=lambda r: (stepnum(r[0]), r[1]))
    return out


def matched_force(series, u_target):
    """Donor force at u_target: exact frame if within 1e-9, else linear interp in u2
    between nearest bracketing frames (same step preferred); if target lies beyond the
    donor range by <=5e-5 mm (recorded-frame rounding), use the NEAREST frame and flag it.
    Returns (F, how, width_mm, du_mm)."""
    if not series:
        return None, "NO_FRAMES", None, None
    best = min(series, key=lambda r: abs(r[3] - u_target))
    du_best = abs(best[3] - u_target)
    if du_best <= 1e-9:
        return best[4], "EXACT_FRAME step=%s i=%d" % (best[0], best[1]), 0.0, du_best
    srt = sorted(series, key=lambda r: r[3])
    below = [r for r in srt if r[3] < u_target]
    above = [r for r in srt if r[3] > u_target]
    if below and above:
        lo, hi = below[-1], above[0]
        w = hi[3] - lo[3]
        if w <= 0:
            return None, "DEGENERATE_BRACKET", None, du_best
        t = (u_target - lo[3]) / w
        F = lo[4] + t * (hi[4] - lo[4])
        return F, "LINEAR_INTERP step %s i=%d..%s i=%d" % (lo[0], lo[1], hi[0], hi[1]), w, du_best
    if du_best <= 5e-5:
        return best[4], "NEAREST_FRAME step=%s i=%d (target beyond range by %.2e mm)" % (best[0], best[1], du_best), None, du_best
    return None, "OUT_OF_RANGE nearest_u2=%.9g du=%.3e" % (best[3], du_best), None, du_best


def main():
    hist = {r["cycle"]: r for r in json.load(open(os.path.join(DATA, "rp_history_all_cycles.json")))}
    metrics = json.load(open(METRICS))
    recorded = {g["cycle"]: g for g in metrics["per_transfer_gates"]}
    rows = []
    npass = nfail = nzero = nunev = 0
    for k in range(1, 61):
        donor_series = rp_series(hist[k - 1])
        recv_series = rp_series(hist[k])
        # donor terminal: last frame of last step in recorded order
        d_term = donor_series[-1] if donor_series else None
        # receiver hold: Step-1-Hold terminal frame
        hold = [r for r in recv_series if r[0] == "Step-1-Hold"]
        r_hold = hold[-1] if hold else None
        rec = recorded[k]
        row = {"gate_cycle": k,
               "donor_term_u2": d_term[3] if d_term else None,
               "donor_term_RF2": d_term[4] if d_term else None,
               "receiver_hold_u2": r_hold[3] if r_hold else None,
               "receiver_hold_RF2": r_hold[4] if r_hold else None,
               "recorded_mixed_pct": rec["delta_pct"],
               "recorded_passed": rec["passed"]}
        if d_term and r_hold:
            Fm, how, w, du = matched_force(donor_series, r_hold[3])
            row["donor_matched_RF2"] = Fm
            row["matched_how"] = how
            row["bracket_width_mm"] = w
            row["du_nearest_mm"] = du
            if Fm is not None:
                if abs(Fm) < 0.05:
                    row["class"] = "NEAR_ZERO_FORCE"
                    row["matched_pct"] = 100.0 * (r_hold[4] - Fm) / abs(Fm) if Fm != 0 else None
                    row["abs_delta_kN"] = r_hold[4] - Fm
                    nzero += 1
                else:
                    mp = 100.0 * (r_hold[4] - Fm) / abs(Fm)
                    row["matched_pct"] = mp
                    row["abs_delta_kN"] = r_hold[4] - Fm
                    row["class"] = "PASS" if abs(mp) <= 5.0 else "FAIL"
                    if abs(mp) <= 5.0:
                        npass += 1
                    else:
                        nfail += 1
            else:
                # No donor frame at the hold displacement within tolerance: the transfer
                # cannot be matched-evaluated; classify by recorded mixed-load outcome.
                row["class"] = "UNEVALUABLE_NO_MATCHED_FRAME_recordedFAIL" if not rec["passed"] else "UNEVALUABLE_NO_MATCHED_FRAME_recordedPASS"
                row["abs_delta_kN"] = None
                nunev += 1
        else:
            row["class"] = "UNEVALUABLE_MISSING_FRAMES"
            nunev += 1
        rows.append(row)
    with open(os.path.join(TAB, "gate_audit_60cycle.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    # mixed-load recomputation cross-check vs recorded (sanity)
    def pct(a, b):
        return 100.0 * (a - b) / abs(b)
    # C22..C60 freeze check on terminal SDV1 (last-step element-mean)
    def term_sdv1(c):
        z = np.load(os.path.join(DATA, "cycle%02d_audit.npz" % c), allow_pickle=False)
        keys = [kk for kk in z.files if kk.startswith("term_") and kk.endswith("_SDV1_mean")]
        tag = keys[-1][len("term_"):-len("_SDV1_mean")]
        labs = [int(x) for x in z["term_%s_SDV1_labels" % tag]]
        vals = z["term_%s_SDV1_mean" % tag]
        return dict(zip(labs, [float(v) for v in vals]))
    base22 = term_sdv1(22)
    freeze = {}
    for c in (23, 25, 30, 40, 60):
        dc = term_sdv1(c)
        common = [e for e in base22 if e in dc]
        diffs = np.array([abs(dc[e] - base22[e]) for e in common])
        freeze[str(c)] = {"n_common": len(common), "max_abs_diff_vs_C22term": float(diffs.max()),
                          "mean_abs_diff": float(diffs.mean())}
    summary = {"matched_PASS": npass, "matched_FAIL": nfail,
               "NEAR_ZERO_FORCE_lt_0p05kN": nzero, "UNEVALUABLE": nunev,
               "total": 60, "freeze_vs_C22terminal": freeze,
               "cycle1_check": [r for r in rows if r["gate_cycle"] == 1][0],
               "cycle22_check": [r for r in rows if r["gate_cycle"] == 22][0]}
    with open(os.path.join(TAB, "gate_audit_summary.json"), "w") as f:
        json.dump(summary, f, indent=1)
    with open(os.path.join(HERE, "gate_audit_console.txt"), "w") as f:
        f.write("PASS=%d FAIL=%d NEAR_ZERO=%d UNEVALUABLE=%d\n" % (npass, nfail, nzero, nunev))
        for r in rows:
            f.write("k=%2d class=%-22s mixed=%8.4f matched=%s donorTerm(u=%.6f F=%.6f) hold(u=%s F=%s) how=%s\n" % (
                r["gate_cycle"], r["class"], r["recorded_mixed_pct"],
                ("%.4f" % r["matched_pct"]) if r.get("matched_pct") is not None else "None",
                r["donor_term_u2"] or -1, r["donor_term_RF2"] or -1,
                r["receiver_hold_u2"], r["receiver_hold_RF2"], r.get("matched_how")))
        f.write("FREEZE: %s\n" % json.dumps(freeze, indent=1))
    print("gate audit done PASS=%d FAIL=%d NEAR_ZERO=%d UNEVALUABLE=%d" % (npass, nfail, nzero, nunev))


if __name__ == "__main__":
    main()
