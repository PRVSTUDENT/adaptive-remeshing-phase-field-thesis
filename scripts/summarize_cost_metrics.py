import json
from pathlib import Path

p = Path("results/validation/cost_analysis_extended").resolve()
print("Searching in:", p)
files = sorted(p.glob("*_metrics.json"))
print("Found files:", len(files))
rows = []
for f in files:
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
        rows.append({
            "file": f.name.replace("_metrics.json", ""),
            "type": data.get("analysis_type", "N/A"),
            "wall_s": data.get("wall_time_s", 0.0),
            "cpu_s": data.get("cpu_time_s", 0.0),
            "incs": data.get("total_increments", 0),
            "iters": data.get("total_iterations", 0),
            "elems": data.get("peak_elements") or data.get("physical_elements", 0),
            "dofs": data.get("peak_active_dofs", 0),
            "peak_rf2": data.get("peak_rf2_kn", 0.0),
            "term_rf2": data.get("terminal_rf2_kn", 0.0),
            "term_disp": data.get("terminal_displacement_mm", 0.0),
            "damage_mono": data.get("damage_monotonicity", "N/A")
        })
    except Exception as e:
        print(f"Error reading {f.name}: {e}")

header = f"| {'Case / Run':<25} | {'Type':<18} | {'Wall (s)':>10} | {'CPU (s)':>10} | {'Incs':>6} | {'Peak Elem':>10} | {'Peak RF2 (kN)':>13} | {'Term Disp (mm)':>14} |"
sep = f"|{'-'*27}|{'-'*20}|{'-'*12}|{'-'*12}|{'-'*8}|{'-'*12}|{'-'*15}|{'-'*16}|"
print(header)
print(sep)
for r in rows:
        rf2_str = f"{r['peak_rf2']:13.4f}" if r['peak_rf2'] is not None else "         None"
        disp_str = f"{r['term_disp']:14.6f}" if r['term_disp'] is not None else "          None"
        print(f"| {r['file']:<25} | {r['type']:<18} | {r['wall_s']:10.1f} | {r['cpu_s']:10.1f} | {r['incs']:6d} | {r['elems']:10d} | {rf2_str} | {disp_str} |")
