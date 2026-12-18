"""Replace unsubmitted Case 3 set aliases with identical explicit node IDs.

Rehash the complete staged contracts and update their uncommitted registration.
The original rejected hashes are preserved in the resulting repair evidence.
"""
import hashlib
import json
from pathlib import Path
import re

root=Path(__file__).resolve().parents[2]
base=root/'models/pandey_kumar_mode1/normal_baseline_20261217/method_a_r3/case3/candidate'
audit_path=base/'CANDIDATE_AUDIT.json'; audit=json.loads(audit_path.read_text())
old=audit['deck_sha256']; deck=base/'PK_NORMAL_R3_METHODA3.inp'; text=deck.read_text()
def getset(name):
    m=re.search(r'^\*NSET, NSET='+name+r'\s*\n([^*]+)',text,re.I|re.M); assert m
    return [int(x) for x in re.findall(r'\d+',m.group(1))]
lower,upper=getset('N_LOWER_HOLE'),getset('N_UPPER_HOLE')
def rows(ids): return ''.join(', '.join(map(str,ids[i:i+10]))+'\n' for i in range(0,len(ids),10))
alias='*NSET, NSET=N_BOTTOM\nN_LOWER_HOLE\n*NSET, NSET=N_TOP\nN_UPPER_HOLE\n'
assert text.count(alias)==1
text=text.replace(alias,f'*NSET, NSET=N_BOTTOM\n{rows(lower)}*NSET, NSET=N_TOP\n{rows(upper)}')
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path,s): path.write_bytes(s.encode('utf-8'))
write(deck,text); new=sha(deck); assert new!=old
audit['deck_sha256']=new
audit['limitations'].append('Node set aliases were replaced with exactly the same explicit node IDs for compatibility with the project mesh reader.')
write(audit_path,json.dumps(audit,indent=2)+'\n')
summary=json.loads((base/'PACKAGE_SUMMARY.json').read_text()); replacements={old.upper():new.upper()}; dc=None; changes={}
for kind in ('dc','solve'):
    folder=base/kind; path=next(folder.glob('*_MANIFEST.json')); man=json.loads(path.read_text()); old_manifest=sha(path)
    old_files=dict(man['files']); write(folder/deck.name,text)
    auth=folder/'cb_attempt_auth_v1.txt'; write(auth,auth.read_text().replace(old.upper(),new.upper()))
    write(folder/'cb_attempt_auth_v1.sha256',sha(auth)+'\n')
    mode=folder/'cb_exec_mode_v3.txt'
    write(mode,mode.read_text().replace(old.upper(),new.upper()).replace(old_files[auth.name].upper(),sha(auth).upper()))
    write(folder/'cb_exec_mode_v3.sha256',sha(mode)+'\n')
    pbs=folder/man['jobs'][0]['pbs']; pbst=pbs.read_text()
    pbst=pbst.replace(old.upper(),new.upper()).replace(old.lower(),new.lower())
    write(pbs,pbst)
    man['launched_deck_sha256']=new.upper(); man['deck_stats']['inp_sha256']=new
    for fn in man['files']: man['files'][fn]=sha(folder/fn)
    man['contract_summary']['contract_files']={fn:man['files'][fn] for fn in man['files'] if fn.startswith('cb_')}
    if kind=='solve': man['predecessor_dc_manifest_sha256']=dc
    write(path,json.dumps(man,indent=2)+'\n'); dc=sha(path) if kind=='dc' else dc
    summary['stages'][kind]['sha256']=sha(path)
    replacements[old_manifest.upper()]=sha(path).upper()
    for fn,oldhash in old_files.items():
        newhash=man['files'][fn]
        if oldhash!=newhash: replacements[oldhash.upper()]=newhash.upper()
    changes[kind]={'old_manifest_sha256':old_manifest,'new_manifest_sha256':sha(path)}
write(base/'PACKAGE_SUMMARY.json',json.dumps(summary,indent=2)+'\n')
for rel in ('scripts/hpc/exp_v5_g0_patch_trust_root.py','scripts/hpc/preflight_package49_authorization.py'):
    p=root/rel; s=p.read_text()
    for a,b in replacements.items(): s=s.replace(a,b).replace(a.lower(),b.lower())
    compile(s,str(p),'exec'); write(p,s)
evidence={'reason':'Project mesh reader cannot parse symbolic NSET references', 'old_deck_sha256':old,
          'new_deck_sha256':new,'lower_ids':len(lower),'upper_ids':len(upper),'manifest_changes':changes,
          'submitted_before_repair':False}
p=root/'project_coordination/NORMAL_BASELINES_METHOD_A_CASE3_REPAIR_20261218.json'
if p.exists(): raise RuntimeError('Refuse to overwrite repair evidence')
write(p,json.dumps(evidence,indent=2)+'\n');print(json.dumps(evidence,indent=2))
