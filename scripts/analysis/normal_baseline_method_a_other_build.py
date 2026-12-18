"""Build offline F1852 Method A R3 candidates with recorded R2 donor ramps."""
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'results/validation/cross_benchmark_resolution_v2'))
import audit_p0_c1_donor_v4_six_gates as reader
import shared_deck_and_pkg_builder_v2 as shared

BASE=ROOT/'models/pandey_kumar_mode1/normal_baseline_20261217/method_a_r3'
R2=ROOT/'models/pandey_kumar_mode1/335_crossbench_exp_v5_packages'
CFG={
 2:dict(repo=2,n=17280,nn=17289,donor=R2/'P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp',amp='RAMP_HOLD_C2_V3',end='.012',inc='.002',gc='.0027'),
 3:dict(repo=3,n=45009,donor=BASE/'reference/PK_C3_C00_EXP5R2_DONOR_V1.inp',amp='RAMP_HOLD_C3_V1_COSINE',end='.271923',inc='.001',gc='.00228'),
 4:dict(repo=5,n=15411,donor=BASE/'reference/PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C.inp',amp='RAMP_HOLD_C4_V7C_COSINE',end='.0125',inc='.0005',gc='.0027'),
}
ANCHOR='E76B563DAF3817B7392A6194A6CF56056EB9032C0F78C352BF2E13AD715953B5'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    a6=shared._load_a6_module()
    for case in (2,3,4):
        c=CFG[case]; n=c['repo']
        src=ROOT/f'models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/job2_adaptive_case{n}/PK_F1859_J2_C{n}.inp'
        out=BASE/f'case{case}'/'candidate'
        if out.exists(): raise RuntimeError(f'Refuse to overwrite {out}')
        original=src.read_text(encoding='utf-8'); donor=c['donor'].read_text(encoding='utf-8')
        mesh=reader.parse_case1_inp_mesh(src); nodes,quads,tris=mesh['nodes'],mesh['quads'],mesh['tris']
        nn,ne=len(nodes),len(quads)+len(tris)
        assert ne==c['n'] and set(nodes)==set(range(1,nn+1)) and set(quads)|set(tris)==set(range(1,ne+1))
        elems=[(i,1,4,quads[i]) if i in quads else (i,3,3,tris[i]) for i in range(1,ne+1)]
        dlb,connh=a6.obst_digests(nn,[(i,0.,1.) for i in range(1,nn+1)],elems)
        conn='\n'.join(f'{eid} {jt} {nloc} '+' '.join(map(str,con)) for eid,jt,nloc,con in elems)
        mesh_sha=hashlib.sha256(conn.encode('ascii')).hexdigest().upper()
        out.mkdir(parents=True)
        obstacle=out/'cb_obstacle_v1.txt'
        with obstacle.open('w',encoding='ascii',newline='\n') as f:
            f.write(f'A6OBSTACLE v1\nuel_anchor={ANCHOR}\nnphys={ne}\nnnode={nn}\nmesh_sha256={mesh_sha}\nd_lb_digest={a6.hex16(dlb)}\nconn_digest={a6.hex16(connh)}\nBEGIND_LB\n')
            for i in range(1,nn+1): f.write(f'{i} 0 1\n')
            f.write('ENDOFD_LB\nBEGINCONN\n'+conn+'\nENDOFCONN\nENDOFOBSTACLE\n')
        (out/'cb_obstacle_v1.sha256').write_text(sha(obstacle)+'\n',encoding='ascii')
        prefix=original[:original.index('*STEP, NAME=Step-1')]
        prefix=prefix.replace('** Subroutine: f42_mixed_uel.for (CE8D5EDC... bitwise frozen)','** Method A rerun UEL: EXP_V5_R3 capacity-only from R2 plus authorized anchors')
        extra=''
        if case==3:
            old=f'0.2850, 0.0023, 210.0, 0.30, 1.0e-07, {ne}.0'
            assert prefix.count(old)==4
            prefix=prefix.replace(old,f'0.2850, 0.00228, 210.0, 0.30, 1.0e-07, {ne}.0')
            match=re.search(r'^\*NSET, NSET=N_LOWER_HOLE\s*\n([^*]+)',prefix,re.M|re.I); assert match
            lower=[int(x) for x in re.findall(r'\d+',match.group(1))]
            match2=re.search(r'^\*NSET, NSET=N_UPPER_HOLE\s*\n([^*]+)',prefix,re.M|re.I); assert match2
            upper=[int(x) for x in re.findall(r'\d+',match2.group(1))]
            def rows(ids): return ''.join(', '.join(map(str,ids[i:i+10]))+'\n' for i in range(0,len(ids),10))
            extra=f'*NSET, NSET=N_BOTTOM\n{rows(lower)}*NSET, NSET=N_TOP\n{rows(upper)}*NSET, NSET=N_PIN\n{lower[0]}\n'
        ramp=donor[donor.index('*AMPLITUDE, NAME='+c['amp']):]
        assert ramp.count('*STEP, NAME=Step-1')==1 and ramp.count('*END STEP')==1
        ramp=ramp.replace('*OUTPUT, FIELD, FREQUENCY=1','*OUTPUT, FIELD, FREQUENCY=20')
        ramp=ramp.replace('*NODE PRINT, FREQ=1, NSET=N_PHYS\nU1, U2, U3\n','')
        continuation=f'''** Fixed-mesh continuation to comparison endpoint; severance is not assumed.
*STEP, NAME=Step-2, NLGEOM=NO, INC=6000
*STATIC
{c['inc']}, 1.0, 1.0e-11, {c['inc']}
*CONTROLS, PARAMETERS=TIME INCREMENTATION
20, 20, 25, 35, 30, 4, 50, 10
*CONTROLS, PARAMETERS=LINE SEARCH
4
*BOUNDARY, OP=MOD
N_RP, 2, 2, {c['end']}
*OUTPUT, FIELD, FREQUENCY=20
*NODE OUTPUT, NSET=N_PHYS
U
*NODE OUTPUT, NSET=N_RP
U, RF
*ELEMENT OUTPUT, ELSET=umatelem
S, SDV
*NODE PRINT, FREQ=1, NSET=N_RP
U2, RF2
*END STEP
'''
        deck=out/f'PK_NORMAL_R3_METHODA{case}.inp'
        deck.write_bytes((prefix+f'*NSET, NSET=N_PHYS, GENERATE\n1, {nn}, 1\n'+extra+ramp+continuation).encode('utf-8'))
        meta={'status':'OFFLINE_CANDIDATE_NOT_QUALIFIED','case':f'methoda{case}','repo_case':n,
              'source_deck_sha256':sha(src),'donor_deck_sha256':sha(c['donor']),'deck_sha256':sha(deck),
              'obstacle_sha256':sha(obstacle),'mesh_connectivity_sha256':mesh_sha,'nphys':ne,'nnode':nn,
              'gc':float(c['gc']),'continuation_target_mm':float(c['end']),
              'limitations':['unchanged F1852 polygon differs from Method C coarse polygon',
                  'fixed-mesh continuation does not replay adaptive holds; may fail near snap-through',
                  'severance and datacheck unproven']}
        if case==2: meta['limitations'].append('0.012 endpoint is reported post a Method C gate breach')
        if case==3: meta['limitations'].append('0.271923 endpoint is historical frozen-UEL reported severance, not a current R2 severance result')
        if case==4: meta['limitations'].append('0.0125 endpoint is current Method C C06 metric reported from the other lane')
        (out/'CANDIDATE_AUDIT.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
        print(case,nn,ne,sha(deck),flush=True)
if __name__=='__main__': main()
