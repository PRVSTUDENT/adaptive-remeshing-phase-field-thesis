"""Extract exact N_RP (u2, RF2) curves from area-refined normal .dat files on HPC."""
import json
import os


def parse_dat_nrp(dat_path):
    pts = [(0.0, 0.0)]
    if not os.path.exists(dat_path):
        raise FileNotFoundError(dat_path)
    with open(dat_path, "r", errors="ignore") as f:
        text = f.read()
    marker = "THE FOLLOWING TABLE IS PRINTED FOR NODES BELONGING TO NODE SET N_RP"
    if marker not in text:
        marker = "THE FOLLOWING TABLE IS PRINTED FOR NODES"
    sections = text.split(marker)
    for sec in sections[1:]:
        for line in sec.split("\n")[1:]:
            parts = line.strip().split()
            if len(parts) >= 3 and parts[0].isdigit():
                try:
                    u_val = abs(float(parts[1]))
                    rf_val = abs(float(parts[2]))
                    pts.append([u_val, rf_val])
                    break
                except ValueError:
                    pass
    return pts


def main():
    base = "/scratchtemp/pr21vyci/runs/cost_analysis_extended"
    targets = {
        "case1": os.path.join(base, "case1_normal", "PK_COST_CASE1_NORMAL.dat"),
        "case2": os.path.join(base, "case2_normal", "PK_COST_CASE2_NORMAL.dat"),
        "case5": os.path.join(base, "case5_normal", "PK_COST_CASE5_NORMAL.dat"),
    }
    out = {}
    for cid, path in targets.items():
        pts = parse_dat_nrp(path)
        peak_pt = max(pts, key=lambda p: p[1])
        last_pt = pts[-1]
        out[cid] = {
            "source_dat": path,
            "num_points": len(pts),
            "peak_u2_mm": peak_pt[0],
            "peak_rf2_kn": peak_pt[1],
            "terminal_u2_mm": last_pt[0],
            "terminal_rf2_kn": last_pt[1],
            "points": pts,
        }
    print(json.dumps(out))


if __name__ == "__main__":
    main()
