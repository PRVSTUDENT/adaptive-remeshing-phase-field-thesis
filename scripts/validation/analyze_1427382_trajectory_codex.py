"""Reconcile accepted solver increments, RP output, energy and UEL audit logs."""
import csv
import json
import re
from collections import Counter
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scripts.validation.resolve_qa04_1427145_trajectory import parse_sta_accepted

EV = Path('results/validation/evidence_stage_n3_1427382_n3_early_r1_solve')
STEM = 'PK_C3_N3_EARLY_R1_INCR_U'
BASE = 0.045136140991636375
def read_csv(name):
    with (EV / name).open(newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))

sta = parse_sta_accepted(EV / (STEM + '.sta'))
energy = read_csv('uel_energy_balance.csv')
u5 = read_csv('uel_u5_state_audit.csv')
commits = read_csv('uel_commit_rollback_audit.csv')
dat = (EV / (STEM + '.dat')).read_text(encoding='utf-8', errors='replace')
pattern = r'INCREMENT\s+(\d+)\s+SUMMARY.*?NODE FOOT-\s+U1\s+U2\s+RF1\s+RF2.*?\n\s*999999\s+([-\d.E+]+)\s+([-\d.E+]+)'
rp = re.findall(pattern, dat, re.S)
assert len(sta) == len(energy) == len(u5) == len(rp) == 451, (len(sta), len(energy), len(u5), len(rp))
rows = []
work = 0.0
e0 = float(energy[0]['E_total_kNmm'])
for er, ur, dr in zip(energy, u5, rp):
    step, inc = int(er['Step']), int(er['Increment'])
    assert (step, inc) in sta and (step, inc) == (int(ur['Step']), int(ur['Increment']))
    assert inc == int(dr[0])
    du, rf = float(dr[1]), float(dr[2])
    total = BASE + du
    if rows:
        work += .5 * (rf + rows[-1]['rf2_kN']) * (total - rows[-1]['u2_total_mm'])
    en = float(er['E_total_kNmm'])
    rows.append({'step': step, 'inc': inc, 'sta_lpf': sta[(step, inc)]['solver_lpf_from_sta'],
                 'uel_step_time': float(er['StepTime']), 'u2_increment_mm': du, 'u2_total_mm': total,
                 'rf2_kN': rf, 'elastic_kNmm': float(er['E_elastic_kNmm']),
                 'fracture_kNmm': float(er['E_fracture_kNmm']), 'total_energy_kNmm': en,
                 'signed_work_kNmm': work, 'energy_defect_kNmm': work - (en-e0),
                 'min_delta_d_committed': float(ur['MinDeltaDCommitted']),
                 'max_phi_abs': float(ur['MaxPhiAbs']), 'max_rd_abs': float(ur['MaxAssembledRdAbs'])})
with (EV / 'trajectory_1427382_codex.csv').open('w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=rows[0]); w.writeheader(); w.writerows(rows)
counts = Counter(x['Event'].strip() for x in commits)
summary = {'accepted_rows': len(rows), 'events': dict(counts), 'hold': rows[0],
           'selected': [r for r in rows if r['step'] == 2 and r['inc'] in (11, 48, 60, 183, 450)],
           'min_delta_d_committed': min(r['min_delta_d_committed'] for r in rows),
           'max_phi_abs': max(r['max_phi_abs'] for r in rows), 'max_rd_abs': max(r['max_rd_abs'] for r in rows),
           'hold_rf_relative_to_donor_percent': 100*(rows[0]['rf2_kN']/3.054940902-1),
           'hold_rf_relative_to_offline_percent': 100*(rows[0]['rf2_kN']/3.036792050-1),
           'warning': 'RP DAT precision and STA LPF are rounded; energy defect excludes any unaccounted external work. Irreversibility log is not a full donor/GP audit.'}
odb_text = (EV/'odb_reference_point_extraction_raw.txt').read_text(encoding='utf-8-sig')
odb = json.loads(odb_text.split('JSON_BEGIN',1)[1].split('JSON_END',1)[0])
odb_rows = {('Step-1-Hold' if r['step'] == 1 else 'Step-2-Advance', r['inc']): r for r in rows}
du_errors=[]; rf_errors=[]
for step, frames in odb['steps'].items():
    for frame in frames:
        key=(step,frame['increment'])
        if key in odb_rows:
            assert 'U' in frame and 'RF' in frame
            du_errors.append(abs(frame['U'][1]-odb_rows[key]['u2_increment_mm']))
            rf_errors.append(abs(frame['RF'][1]-odb_rows[key]['rf2_kN']))
assert len(du_errors) == 451
summary['odb_dat_max_abs_increment_u2_mm']=max(du_errors)
summary['odb_dat_max_abs_rf2_kN']=max(rf_errors)
commit_keys=[(int(x['Step']),int(x['Increment'])) for x in commits if x['Event'].strip()=='LOP2_COMMIT']
assert len(commit_keys)==len(set(commit_keys))==len(sta) and set(commit_keys)==set(sta)
summary['unique_commits_match_accepted_increments']=True
(EV / 'trajectory_1427382_codex_summary.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
fig, axs=plt.subplots(1,2,figsize=(11,4.2),constrained_layout=True)
for a in axs: a.axvline(0,color='gray',lw=.7)
axs[0].plot([r['u2_total_mm'] for r in rows],[r['rf2_kN'] for r in rows], lw=1.5)
axs[0].scatter([rows[i]['u2_total_mm'] for i in (0,48,183,450)], [rows[i]['rf2_kN'] for i in (0,48,183,450)], c=['black','green','orange','red'])
for i, offset in ((0,(-30,-18)),(48,(-10,10)),(183,(7,7)),(450,(8,6))):
    axs[0].annotate(str(rows[i]['inc']) if i else 'Hold',(rows[i]['u2_total_mm'],rows[i]['rf2_kN']),xytext=offset,textcoords='offset points')
axs[0].set(xlabel='Total reference displacement (mm)',ylabel='Reaction RF2 (kN)',title='Chronological equilibrium path')
axs[1].plot([r['inc'] for r in rows[1:]],[r['elastic_kNmm'] for r in rows[1:]],label='Elastic')
axs[1].plot([r['inc'] for r in rows[1:]],[r['fracture_kNmm'] for r in rows[1:]],label='Fracture')
axs[1].plot([r['inc'] for r in rows[1:]],[r['signed_work_kNmm'] for r in rows[1:]],label='Signed work since Hold')
axs[1].axvline(48,color='green',ls='--',lw=.8); axs[1].axvline(183,color='orange',ls='--',lw=.8)
axs[1].set(xlabel='Advance increment',ylabel='Energy / work (kN mm)',title='Energy along the accepted path'); axs[1].legend()
fig.savefig('results/figures/method_c_case3_n3_res/fig_1427382_trajectory_codex.png',dpi=180); plt.close(fig)
print(json.dumps(summary, indent=2))
