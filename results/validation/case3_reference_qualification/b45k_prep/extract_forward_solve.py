"""Extract B45K forward-solve observables (offline; requires a completed solve ODB/dat — prepared, not run)."""
import json, pathlib
# Registered severance criteria (preserved, not relaxed): RF2 < 5% of peak with both-ligament connectivity broken;
# chronological accepted-increment order; LPF/u2 may be nonmonotonic (REF-CORR-07).
def classify(rfu_rows, peak_rf2):
    """rfu_rows: chronological [(step, inc, lpf, u2, rf2, max_damage)] accepted increments only."""
    term = rfu_rows[-1]
    severed = term[4] < 0.05 * peak_rf2
    return {"peak_rf2_kn": peak_rf2, "terminal": term, "severed_by_force": severed,
            "n_accepted": len(rfu_rows),
            "note": "Connectivity/severance must ALSO be confirmed from SDV fields; force-only is necessary, not sufficient."}
def matched_compare(ref_rows, mc_envelope_rows, grid):
    """Linear-interp both curves at matched u2 grid (RIKS: use chronological order, report LPF too)."""
    import numpy as np
    def series(rows):
        rows = sorted(rows, key=lambda r: r[3])
        return [r[3] for r in rows], [r[4] for r in rows]
    rx, ry = series(ref_rows); mx, my = series(mc_envelope_rows)
    out = []
    for u in grid:
        def interp(xs, ys):
            return None if (u < xs[0] or u > xs[-1]) else float(np.interp(u, xs, ys))
        a, b = interp(rx, ry), interp(mx, my)
        out.append({"u2_mm": u, "RF2_B45K_RIKS_kN": a, "RF2_MethodC_envelope_kN": b,
                    "pct_diff_B45K_vs_MC": None if (a is None or b in (None, 0)) else 100 * (a - b) / b})
    return out
if __name__ == "__main__":
    print("extractor ready — supplies classify() severance + matched_compare() vs Agent-1 Method C envelope; run only on authenticated solve evidence.")
