#!/usr/bin/env python3
"""Generate Case 1 three-way RF2 vs u2 overlay (dimensional + peak inset + normalized).

Inputs (read-only):
  - Normal benchmark 1430160: project_coordination/NORMAL_BASELINES_R3_CASE1_1430160_TERMINAL_CURVE_20261218.csv
  - Method A 1430211:         project_coordination/NORMAL_BASELINES_METHOD_A_C1_1430211_CURVE_20261218.csv
  - Method C (donor+C01-C08): project_coordination/NORMAL_BASELINES_C1_METHODC_FULL_HISTORY_20261218.csv

Outputs:
  - results/validation/normal_baseline_20261218/case1_three_way_rf_u2_overlay.png
  - results/validation/normal_baseline_20261218/case1_three_way_rf_u2_data.csv
  - results/validation/normal_baseline_20261218/case1_three_way_rf_u2_metadata.json
"""
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.axes_grid1.inset_locator import inset_axes, mark_inset

ROOT = Path(__file__).resolve().parents[2]
IN_NORMAL = ROOT / 'project_coordination/NORMAL_BASELINES_R3_CASE1_1430160_TERMINAL_CURVE_20261218.csv'
IN_METHOD_A = ROOT / 'project_coordination/NORMAL_BASELINES_METHOD_A_C1_1430211_CURVE_20261218.csv'
IN_METHOD_C = ROOT / 'project_coordination/NORMAL_BASELINES_C1_METHODC_FULL_HISTORY_20261218.csv'

OUT_DIR = ROOT / 'results/validation/normal_baseline_20261218'
OUT_PNG = OUT_DIR / 'case1_three_way_rf_u2_overlay.png'
OUT_CSV = OUT_DIR / 'case1_three_way_rf_u2_data.csv'
OUT_META = OUT_DIR / 'case1_three_way_rf_u2_metadata.json'


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest().upper()


def load_curve(path: Path, default_source: str):
    rows = []
    with path.open(newline='', encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            u2 = float(r['u2_mm'])
            rf2 = float(r['rf2_kn'])
            rows.append({
                'u2_mm': u2,
                'rf2_kn': rf2,
                'source': r.get('source', default_source),
                'step': int(float(r.get('step', 0))),
                'increment': int(float(r.get('increment', 0))),
            })
    if not rows:
        raise ValueError(f'Empty curve: {path}')
    if abs(rows[0]['u2_mm']) > 1e-15 or abs(rows[0]['rf2_kn']) > 1e-15:
        raise ValueError(f'Curve does not start at (0, 0): {path}')
    # Verify monotonic non-decreasing u2 (causal order; holds allowed at equal u2)
    for i in range(1, len(rows)):
        if rows[i]['u2_mm'] < rows[i - 1]['u2_mm'] - 1e-12:
            raise ValueError(
                f'Displacement reversal in {path} at row {i}: '
                f"{rows[i - 1]['u2_mm']} -> {rows[i]['u2_mm']}"
            )
    pk_idx = max(range(len(rows)), key=lambda i: abs(rows[i]['rf2_kn']))
    return rows, rows[pk_idx], rows[-1]


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    norm_rows, norm_pk, norm_end = load_curve(IN_NORMAL, '1430160')
    ma_rows, ma_pk, ma_end = load_curve(IN_METHOD_A, '1430211')
    mc_rows, mc_pk, mc_end = load_curve(IN_METHOD_C, 'Method C')

    # Identify exact Method C donor cutoff (last row of 1429623 donor before C01)
    donor_rows = [r for r in mc_rows if '1429623' in r['source']]
    if not donor_rows:
        raise ValueError('Could not locate 1429623 donor prefix in Method C history')
    mc_donor_cutoff = donor_rows[-1]
    assert mc_donor_cutoff['rf2_kn'] > norm_pk['rf2_kn'], 'Expected donor cutoff above Normal peak'

    # Export combined tidy CSV (dimensional + normalized)
    datasets = [
        ('normal_benchmark', '1430160.mmaster02', norm_rows, norm_pk),
        ('method_a_f1852', '1430211.mmaster02', ma_rows, ma_pk),
        ('method_c_causal_c01_c08', '1429623+1429967..1429999', mc_rows, mc_pk),
    ]
    with OUT_CSV.open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['workflow', 'pbs_id', 'source', 'step', 'increment',
                    'u2_mm', 'rf2_kn', 'u2_norm', 'rf2_norm'])
        for wf, pbs, rows, pk in datasets:
            upk, fpk = pk['u2_mm'], pk['rf2_kn']
            for r in rows:
                w.writerow([
                    wf, pbs, r['source'], r['step'], r['increment'],
                    f"{r['u2_mm']:.10g}", f"{r['rf2_kn']:.10g}",
                    f"{r['u2_mm'] / upk:.10g}", f"{r['rf2_kn'] / fpk:.10g}",
                ])

    # Styling
    plt.rcParams.update({
        'font.family': 'DejaVu Sans',
        'font.size': 10,
        'axes.titlesize': 11.5,
        'axes.labelsize': 10.5,
        'legend.fontsize': 8.8,
        'xtick.labelsize': 9.2,
        'ytick.labelsize': 9.2,
    })

    c_norm = '#1B365D'   # deep navy
    c_ma = '#D95F02'     # vivid vermilion-orange
    c_mc = '#008080'     # rich teal
    c_donor = '#B2182B'  # crimson highlight for donor cutoff warning

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.8, 7.2), dpi=300)
    fig.subplots_adjust(left=0.06, right=0.985, top=0.895, bottom=0.225, wspace=0.20)

    u_n = [r['u2_mm'] for r in norm_rows]
    f_n = [r['rf2_kn'] for r in norm_rows]
    u_a = [r['u2_mm'] for r in ma_rows]
    f_a = [r['rf2_kn'] for r in ma_rows]
    u_c = [r['u2_mm'] for r in mc_rows]
    f_c = [r['rf2_kn'] for r in mc_rows]

    # Split Method C into coarse donor prefix vs adaptive C01-C08 for visual clarity
    split_idx = len(donor_rows)  # includes origin at index 0 -> donor ends at split_idx
    u_c_don, f_c_don = u_c[:split_idx + 1], f_c[:split_idx + 1]
    u_c_adp, f_c_adp = u_c[split_idx:], f_c[split_idx:]

    # --- Panel (a): Dimensional RF2 vs u2 ---
    ax1.axhline(norm_pk['rf2_kn'], color=c_norm, linestyle=':', linewidth=1.0, alpha=0.55, zorder=1)
    ax1.plot(u_n, f_n, color=c_norm, linewidth=2.2,
             label='Normal R3 (1430160, 30,056 el)', zorder=4)
    ax1.plot(u_a, f_a, color=c_ma, linewidth=2.0, linestyle='--',
             label='Method A R3 (1430211, 20,193 el)', zorder=5)
    ax1.plot(u_c_don, f_c_don, color=c_mc, linewidth=1.9, linestyle='-.',
             label='Method C R2 donor (1429623, 2,906 el)', zorder=3)
    ax1.plot(u_c_adp, f_c_adp, color=c_mc, linewidth=2.2, linestyle='-',
             label='Method C R2 adaptive C01–C08 (→6,897 el)', zorder=4)

    # Peak markers & donor cutoff marker
    ax1.scatter([norm_pk['u2_mm']], [norm_pk['rf2_kn']], color=c_norm, marker='o', s=58,
                edgecolor='white', linewidth=0.9, zorder=7)
    ax1.scatter([ma_pk['u2_mm']], [ma_pk['rf2_kn']], color=c_ma, marker='s', s=54,
                edgecolor='white', linewidth=0.9, zorder=7)
    ax1.scatter([mc_pk['u2_mm']], [mc_pk['rf2_kn']], color=c_mc, marker='^', s=66,
                edgecolor='white', linewidth=0.9, zorder=7)
    ax1.scatter([mc_donor_cutoff['u2_mm']], [mc_donor_cutoff['rf2_kn']], color=c_donor,
                marker='D', s=58, edgecolor='white', linewidth=0.9, zorder=8,
                label='Method C donor cutoff (Inc 288, pre-C01)')

    # Clean non-overlapping peak & donor annotations on Panel (a)
    pct_ma = 100.0 * (ma_pk['rf2_kn'] - norm_pk['rf2_kn']) / norm_pk['rf2_kn']
    pct_mc = 100.0 * (mc_pk['rf2_kn'] - norm_pk['rf2_kn']) / norm_pk['rf2_kn']
    pct_don = 100.0 * (mc_donor_cutoff['rf2_kn'] - norm_pk['rf2_kn']) / norm_pk['rf2_kn']

    ax1.annotate(
        f"Normal peak\n{norm_pk['rf2_kn']:.4f} kN @ {norm_pk['u2_mm']:.5f} mm",
        xy=(norm_pk['u2_mm'], norm_pk['rf2_kn']),
        xytext=(0.00440, 0.50),
        fontsize=7.9, color=c_norm, fontweight='bold',
        bbox=dict(boxstyle='round,pad=0.22', fc='white', ec=c_norm, alpha=0.94, lw=0.8),
        arrowprops=dict(arrowstyle='->', color=c_norm, lw=1.0, connectionstyle='arc3,rad=0.14'),
        zorder=9,
    )
    ax1.annotate(
        f"Method A peak (+{pct_ma:.2f}%)\n{ma_pk['rf2_kn']:.4f} kN @ {ma_pk['u2_mm']:.5f} mm",
        xy=(ma_pk['u2_mm'], ma_pk['rf2_kn']),
        xytext=(0.00405, 0.34),
        fontsize=7.9, color=c_ma, fontweight='bold',
        bbox=dict(boxstyle='round,pad=0.22', fc='white', ec=c_ma, alpha=0.94, lw=0.8),
        arrowprops=dict(arrowstyle='->', color=c_ma, lw=1.0, connectionstyle='arc3,rad=0.16'),
        zorder=9,
    )
    ax1.annotate(
        f"Donor cutoff pre-C01\n"
        f"{mc_donor_cutoff['rf2_kn']:.4f} kN (+{pct_don:.1f}% vs Norm.)",
        xy=(mc_donor_cutoff['u2_mm'], mc_donor_cutoff['rf2_kn']),
        xytext=(0.00490, 1.215),
        fontsize=7.6, color=c_donor, fontweight='bold',
        bbox=dict(boxstyle='round,pad=0.22', fc='#FFF5F5', ec=c_donor, alpha=0.96, lw=0.9),
        arrowprops=dict(arrowstyle='->', color=c_donor, lw=1.1, connectionstyle='arc3,rad=0.14'),
        zorder=9,
    )
    ax1.annotate(
        f"Method C peak (+{pct_mc:.2f}%)\n{mc_pk['rf2_kn']:.4f} kN @ {mc_pk['u2_mm']:.5f} mm",
        xy=(mc_pk['u2_mm'], mc_pk['rf2_kn']),
        xytext=(0.00740, 1.105),
        fontsize=7.6, color=c_mc, fontweight='bold',
        bbox=dict(boxstyle='round,pad=0.22', fc='white', ec=c_mc, alpha=0.94, lw=0.8),
        arrowprops=dict(arrowstyle='->', color=c_mc, lw=1.0, connectionstyle='arc3,rad=-0.10'),
        zorder=9,
    )

    ax1.set_xlim(0.0, 0.0102)
    ax1.set_ylim(0.0, 1.33)
    ax1.set_xlabel(r'Prescribed Top Displacement $u_2$ (mm)')
    ax1.set_ylabel(r'Reaction Force $RF_2$ (kN)')
    ax1.set_title('(a) Case 1 Dimensional Load–Displacement ($RF_2$ vs. $u_2$)')
    ax1.grid(True, linestyle='--', alpha=0.35)
    ax1.legend(loc='lower center', bbox_to_anchor=(0.45, 0.015), fontsize=7.9,
               frameon=True, framealpha=0.95, edgecolor='#CCCCCC')

    # Inset zoom on peak region placed cleanly in the open upper-left whitespace
    axins = inset_axes(ax1, width='42%', height='37%', loc='upper left',
                       bbox_to_anchor=(0.055, -0.02, 0.95, 0.97),
                       bbox_transform=ax1.transAxes)
    axins.axhline(norm_pk['rf2_kn'], color=c_norm, linestyle=':', linewidth=0.9, alpha=0.6)
    axins.plot(u_n, f_n, color=c_norm, linewidth=1.8)
    axins.plot(u_a, f_a, color=c_ma, linewidth=1.7, linestyle='--')
    axins.plot(u_c_don, f_c_don, color=c_mc, linewidth=1.6, linestyle='-.')
    axins.plot(u_c_adp, f_c_adp, color=c_mc, linewidth=1.8, linestyle='-')
    axins.scatter([norm_pk['u2_mm']], [norm_pk['rf2_kn']], color=c_norm, marker='o', s=36, edgecolor='white', lw=0.7, zorder=6)
    axins.scatter([ma_pk['u2_mm']], [ma_pk['rf2_kn']], color=c_ma, marker='s', s=34, edgecolor='white', lw=0.7, zorder=6)
    axins.scatter([mc_pk['u2_mm']], [mc_pk['rf2_kn']], color=c_mc, marker='^', s=42, edgecolor='white', lw=0.7, zorder=6)
    axins.scatter([mc_donor_cutoff['u2_mm']], [mc_donor_cutoff['rf2_kn']], color=c_donor, marker='D', s=38, edgecolor='white', lw=0.7, zorder=7)
    axins.set_xlim(0.0057, 0.00885)
    axins.set_ylim(0.71, 1.07)
    axins.set_title('Peak Region Zoom', fontsize=8.4, pad=3)
    axins.tick_params(labelsize=7.3)
    axins.grid(True, linestyle=':', alpha=0.45)
    axins.text(0.00578, 0.728, 'Normal\n0.793 kN', fontsize=6.9, color=c_norm, fontweight='bold')
    axins.text(0.00695, 0.775, 'Meth A\n0.818 kN', fontsize=6.9, color=c_ma, fontweight='bold')
    axins.text(0.00705, 0.865, 'Donor\n0.894 kN', fontsize=6.9, color=c_donor, fontweight='bold')
    axins.text(0.00742, 1.005, 'Meth C\n1.033 kN', fontsize=6.9, color=c_mc, fontweight='bold')
    mark_inset(ax1, axins, loc1=1, loc2=4, fc='none', ec='#777777', lw=0.7, ls='--')

    # --- Panel (b): Normalized RF2 / RF2_peak vs u2 / u2_peak ---
    un_n = [x / norm_pk['u2_mm'] for x in u_n]
    fn_n = [y / norm_pk['rf2_kn'] for y in f_n]
    un_a = [x / ma_pk['u2_mm'] for x in u_a]
    fn_a = [y / ma_pk['rf2_kn'] for y in f_a]
    un_c_don = [x / mc_pk['u2_mm'] for x in u_c_don]
    fn_c_don = [y / mc_pk['rf2_kn'] for y in f_c_don]
    un_c_adp = [x / mc_pk['u2_mm'] for x in u_c_adp]
    fn_c_adp = [y / mc_pk['rf2_kn'] for y in f_c_adp]

    ax2.axvline(1.0, color='#666666', linestyle=':', linewidth=1.0, alpha=0.6)
    ax2.axhline(1.0, color='#666666', linestyle=':', linewidth=1.0, alpha=0.6)
    ax2.plot(un_n, fn_n, color=c_norm, linewidth=2.2,
             label=f"Normal R3 ($u_{{peak}}$={norm_pk['u2_mm']:.5f} mm)")
    ax2.plot(un_a, fn_a, color=c_ma, linewidth=2.0, linestyle='--',
             label=f"Method A R3 ($u_{{peak}}$={ma_pk['u2_mm']:.5f} mm)")
    ax2.plot(un_c_don, fn_c_don, color=c_mc, linewidth=1.9, linestyle='-.',
             label='Method C R2 donor prefix')
    ax2.plot(un_c_adp, fn_c_adp, color=c_mc, linewidth=2.2, linestyle='-',
             label=f"Method C R2 C01–C08 ($u_{{peak}}$={mc_pk['u2_mm']:.5f} mm)")
    ax2.scatter([1.0], [1.0], color='#222222', marker='o', s=54, zorder=7,
                label='Normalized peak (1.0, 1.0)')

    don_un = mc_donor_cutoff['u2_mm'] / mc_pk['u2_mm']
    don_fn = mc_donor_cutoff['rf2_kn'] / mc_pk['rf2_kn']
    ax2.scatter([don_un], [don_fn], color=c_donor, marker='D', s=58, edgecolor='white',
                linewidth=0.9, zorder=8, label='Method C donor cutoff (Inc 288)')
    ax2.annotate(
        f"Method C donor cutoff\n({don_un:.3f}, {don_fn:.3f}) of Meth C peak\n"
        f"[already {mc_donor_cutoff['rf2_kn']/norm_pk['rf2_kn']:.3f}× Normal peak]",
        xy=(don_un, don_fn),
        xytext=(0.06, 0.91),
        fontsize=7.9, color=c_donor, fontweight='bold',
        bbox=dict(boxstyle='round,pad=0.25', fc='#FFF5F5', ec=c_donor, alpha=0.96, lw=0.9),
        arrowprops=dict(arrowstyle='->', color=c_donor, lw=1.1, connectionstyle='arc3,rad=-0.10'),
        zorder=9,
    )

    metrics_txt = (
        "Three-Way Metrics vs Normal 1430160\n"
        "Common interval: u2 ∈ [0, 0.009734] mm\n"
        f"• Method A: Peak +{pct_ma:.2f}%, Norm. L2 = 41.73%\n"
        f"• Method C: Peak +{pct_mc:.2f}%, Norm. L2 = 54.44%\n"
        "• Terminal RF2/peak: 0.25% / 0.48% / 1.16% (severed)"
    )
    ax2.text(
        0.03, 0.72, metrics_txt, transform=ax2.transAxes,
        ha='left', va='top', fontsize=7.9,
        bbox=dict(boxstyle='round,pad=0.32', fc='#F8F9FA', ec='#888888', alpha=0.95, lw=0.8),
        zorder=8,
    )

    ax2.set_xlim(0.0, 1.62)
    ax2.set_ylim(0.0, 1.14)
    ax2.set_xlabel(r'Normalized Displacement $u_2 / u_{2,\mathrm{peak}}$ (–)')
    ax2.set_ylabel(r'Normalized Reaction Force $RF_2 / RF_{2,\mathrm{peak}}$ (–)')
    ax2.set_title(r'(b) Normalized Shape Comparison ($RF_2/RF_{2,\mathrm{peak}}$ vs. $u_2/u_{2,\mathrm{peak}}$)')
    ax2.grid(True, linestyle='--', alpha=0.35)
    ax2.legend(loc='lower center', bbox_to_anchor=(0.40, 0.015), fontsize=7.8,
               frameon=True, framealpha=0.95, edgecolor='#CCCCCC')

    fig.suptitle(
        'Case 1 Mode-I Single-Notch Plate: Three-Way Load–Displacement Overlay (Normal vs. Method A vs. Method C)',
        fontsize=12.6, fontweight='bold', y=0.965,
    )

    caption = (
        "Disclosure & Caveat: Method C coarse donor (1429623, 2,906 elements, Step-1 Inc 288: u2 = 0.006934 mm, RF2 = 0.8945 kN) is ALREADY +12.77% ABOVE\n"
        "the Normal benchmark peak (1430160, 30,056 elements: 0.7932 kN @ 0.006245 mm) BEFORE adaptive Cycle C01 begins. All curves start at (0, 0) and reach full severance\n"
        "(<1.2% of respective peak at u2 = 0.009734 mm). Normal (1430160) & Method A (1430211) use EXP_V5_R3 (capacity-only from R2 + 2 approved anchor lines, 50-state parity PASS);\n"
        "Method C uses EXP_V5_R2; frozen CE8D5EDC untouched. Total workflow cost ratios remain MISSING."
    )
    fig.text(0.5, 0.018, caption, ha='center', va='bottom', fontsize=8.0, color='#222222',
             bbox=dict(boxstyle='round,pad=0.38', fc='#FFFBF0', ec='#C9A227', lw=0.9))

    fig.savefig(OUT_PNG, dpi=300)
    plt.close(fig)

    meta = {
        'task': 'CASE1_THREE_WAY_RF_PLOT_V1',
        'model_used': 'Antigravity (Gemini)',
        'master_goal_status': 'OPEN',
        'inputs': {
            'normal_csv': str(IN_NORMAL.relative_to(ROOT)).replace('\\', '/'),
            'normal_csv_sha256': sha256_file(IN_NORMAL),
            'method_a_csv': str(IN_METHOD_A.relative_to(ROOT)).replace('\\', '/'),
            'method_a_csv_sha256': sha256_file(IN_METHOD_A),
            'method_c_csv': str(IN_METHOD_C.relative_to(ROOT)).replace('\\', '/'),
            'method_c_csv_sha256': sha256_file(IN_METHOD_C),
        },
        'outputs': {
            'png': str(OUT_PNG.relative_to(ROOT)).replace('\\', '/'),
            'png_sha256': sha256_file(OUT_PNG),
            'csv': str(OUT_CSV.relative_to(ROOT)).replace('\\', '/'),
            'csv_sha256': sha256_file(OUT_CSV),
            'csv_rows': len(norm_rows) + len(ma_rows) + len(mc_rows),
        },
        'summary': {
            'normal_peak': norm_pk,
            'normal_terminal': norm_end,
            'method_a_peak': ma_pk,
            'method_a_terminal': ma_end,
            'method_c_peak': mc_pk,
            'method_c_terminal': mc_end,
            'method_c_donor_cutoff': mc_donor_cutoff,
            'method_c_donor_above_normal_peak_percent': pct_don,
            'method_a_peak_error_percent': pct_ma,
            'method_c_peak_error_percent': pct_mc,
        },
        'disclosures': [
            'Method C coarse donor (1429623, 2,906 el, Step-1 Inc 288: u2=0.006934 mm, RF2=0.894492 kN) already exceeds Normal 1430160 peak (0.793233 kN @ 0.006245 mm) by +12.77% before Cycle C01 remeshing begins.',
            'Normal and Method A use EXP_V5_R3 (capacity-only from R2 + 2 approved anchor lines, 50-state parity PASS); Method C uses EXP_V5_R2; frozen CE8D5EDC untouched.',
            'Total workflow cost ratios remain MISSING (single-solve walltimes exclude remesh/transfer/preparation overhead).',
        ],
    }
    OUT_META.write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(meta['outputs'], indent=2))
    print(json.dumps(meta['summary'], indent=2))


if __name__ == '__main__':
    main()
