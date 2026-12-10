"""Join chronological trajectory, UEL active set and STA attempts at reviewed turns."""
import csv
import json
import re
from pathlib import Path
ev=Path('results/validation/evidence_stage_n3_1427382_n3_early_r1_solve')
def rows(name):
    with (ev/name).open(encoding='utf-8',newline='') as f: return list(csv.DictReader(f))
traj=rows('trajectory_1427382_codex.csv'); uel=rows('uel_u5_state_audit.csv')
assert len(traj)==len(uel)==451
sel=[]
for t,u in zip(traj,uel):
    assert (int(t['step']),int(t['inc']))==(int(u['Step']),int(u['Increment']))
    if int(t['step'])==2 and int(t['inc']) in (10,11,12,15,16,19,20,21,37,38,39,45,46,47,48,49,50,51):
        sel.append({'increment':int(t['inc']),'u2_total_mm':float(t['u2_total_mm']),'rf2_kN':float(t['rf2_kN']),'fracture_energy_kNmm':float(t['fracture_kNmm']),'active_lower':int(u['ActiveLower']),'active_upper':int(u['ActiveUpper']),'active_free':int(u['FreeCount']),'max_phi_abs':float(u['MaxPhiAbs']),'max_rd_abs':float(u['MaxAssembledRdAbs'])})
sta=(ev/'PK_C3_N3_EARLY_R1_INCR_U.sta').read_text(encoding='utf-8',errors='replace')
sta_lines=[line for line in sta.splitlines() if line.split() and len(line.split())>=3 and line.split()[0]=='2' and line.split()[1] in ('45','46','47','48','49','50','51')]
out={'selected_states':sel,'sta_attempts_45_to_51':sta_lines,'interpretation':'At 48 to 49 the active-lower count changes from 1658 to 1926 while the solution unloads; temporal coincidence does not establish cause. STA increment 46 records two rejected attempts, while 49 is accepted on attempt 1 after eight equilibrium iterations.'}
msg=(ev/'PK_C3_N3_EARLY_R1_INCR_U.msg').read_text(encoding='utf-8',errors='replace')
starts=list(re.finditer(r'INCREMENT\s+(\d+) STARTS\. ATTEMPT NUMBER\s+(\d+)',msg))
attempts=[]
for i,match in enumerate(starts):
    inc=int(match.group(1)); att=int(match.group(2))
    if inc not in set(range(10,17))|set(range(19,23))|set(range(37,41))|set(range(45,52)): continue
    body=msg[match.end():starts[i+1].start() if i+1<len(starts) else len(msg)]
    relevant=[x.strip() for x in body.splitlines() if '1001610' in x]
    attempts.append({'increment':inc,'attempt':att,'negative_eigenvalue_warnings':len(re.findall(r'WARNING: THE SYSTEM MATRIX HAS \d+ NEGATIVE EIGENVALUES',body)),'wake_node_1001610_lines':relevant[:30]})
out['msg_selected_attempts']=attempts
(ev/'branch_turns_1427382.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')
print(json.dumps(out,indent=2))
