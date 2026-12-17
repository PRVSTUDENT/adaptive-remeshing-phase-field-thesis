#!/usr/bin/env python3
"""Compare explicitly supplied RF2/u2 curves and metadata; never infer completion.

Input manifest: {"series": [{"case": "2", "name": "normal", "curve_csv":
"path.csv", "elements": 33085, "walltime_s": 2650, "crack_tip": null,
"crack_path": null, "source": "..."}]} with CSV columns u2_mm,rf2_kn.
Paths are relative to the manifest. Force is compared by magnitude; row order is
preserved, including Riks reversals. Reference percent differences use the
series named by --reference. Output does not certify meshes or results.
"""
import argparse
import csv
import json
import math
from pathlib import Path


def load_curve(path):
    with path.open(newline='', encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError(f'empty curve: {path}')
    curve = [(float(r['u2_mm']), float(r['rf2_kn'])) for r in rows]
    if not all(math.isfinite(x) and math.isfinite(y) for x, y in curve):
        raise ValueError(f'nonfinite curve: {path}')
    if curve[0] != (0.0, 0.0):
        curve.insert(0, (0.0, 0.0))
    return curve


def summarize(series, root):
    curve_path = root / series['curve_csv']
    with curve_path.open(newline='', encoding='utf-8-sig') as stream:
        first = next(csv.DictReader(stream), None)
    origin_added = bool(first and (float(first['u2_mm']), float(first['rf2_kn'])) != (0.0, 0.0))
    curve = load_curve(curve_path)
    peak = max(curve, key=lambda point: abs(point[1]))
    terminal = curve[-1]
    return {'case': str(series['case']), 'name': series['name'],
            'source': series.get('source'), 'peak_rf2_kn': abs(peak[1]),
            'u2_at_peak_mm': peak[0], 'terminal_rf2_kn': abs(terminal[1]),
            'terminal_u2_mm': terminal[0], 'elements': series.get('elements'),
            'walltime_s': series.get('walltime_s'),
            'crack_path': series.get('crack_path'), 'crack_tip': series.get('crack_tip'),
            'completion': series.get('completion', 'MISSING'), 'origin_inserted': origin_added,
            'curve_with_origin': [[x, y] for x, y in curve]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--reference', default='normal')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    data = json.loads(args.manifest.read_text(encoding='utf-8'))
    summaries = [summarize(s, args.manifest.parent) for s in data['series']]
    for row in summaries:
        refs = [r for r in summaries if r['case'] == row['case'] and r['name'] == args.reference]
        if len(refs) > 1:
            raise ValueError(f"duplicate reference for case {row['case']}")
        row['difference_percent_vs_reference'] = {}
        for key in ('peak_rf2_kn', 'u2_at_peak_mm', 'terminal_rf2_kn', 'elements', 'walltime_s'):
            base = refs[0].get(key) if refs else None
            val = row.get(key)
            row['difference_percent_vs_reference'][key] = (
                100.0 * (val - base) / abs(base) if base is not None and val is not None and base != 0 else None)
    args.output.write_text(json.dumps({'reference': args.reference, 'series': summaries}, indent=2, allow_nan=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
