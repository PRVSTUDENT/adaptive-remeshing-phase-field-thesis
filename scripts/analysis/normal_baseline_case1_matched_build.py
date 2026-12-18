"""Build Case 1 candidate from job 1425082 mesh and 1429623 donor loading."""
import hashlib
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'results/validation/cross_benchmark_resolution_v2'))
import audit_p0_c1_donor_v4_six_gates as mesh_reader
import shared_deck_and_pkg_builder_v2 as shared

BASE = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/case1_matched'
SOURCE = BASE / 'source/PK_COST_CASE1_NORMAL.inp'
DONOR = ROOT / 'models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r2_donor_v7_entryq/solve/PK_C1_C00_EXP5R2_DONOR_V7.inp'
OUT = BASE / 'candidate'
ANCHOR = 'E76B563DAF3817B7392A6194A6CF56056EB9032C0F78C352BF2E13AD715953B5'

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

def main():
    if OUT.exists(): raise RuntimeError('Refuse to overwrite candidate')
    assert sha(SOURCE)=='7f852d7a7e6a1568e0fd7015c2196bbeadc0cd6658255fc12dd7912ab4382f0f'
    assert sha(DONOR)=='1f228a229a0f5b1b6341fdfd39c762ff5edec6a27fefc990202416011e46afdd'
    original=SOURCE.read_text(encoding='utf-8'); donor=DONOR.read_text(encoding='utf-8')
    prop='0.0075, 0.002700, 210.0, 0.30, 1.0e-07, '
    assert original.count(prop+'30056.0')==4 and donor.count(prop+'2906.0')==4
    support='N_BOTTOM, 2, 2, 0.0\nN_PIN, 1, 1, 0.0\nN_TOP, 1, 1, 0.0\n'
    assert support in original and support in donor
    assert '*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0\n' in original
    assert '*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0\n' in donor
    assert '0.0, 0.0, 0.20, 0.5813953488372093, 0.90, 1.0, 1.0, 1.0' in donor
    mesh=mesh_reader.parse_case1_inp_mesh(SOURCE); nodes,quads,tris=mesh['nodes'],mesh['quads'],mesh['tris']
    nn,ne=len(nodes),len(quads)+len(tris)
    assert (nn,ne)==(26958,30056) and set(nodes)==set(range(1,nn+1)) and set(quads)|set(tris)==set(range(1,ne+1))
    elems=[(i,1,4,quads[i]) if i in quads else (i,3,3,tris[i]) for i in range(1,ne+1)]
    widths=[]
    for _,_,_,conn in elems:
        pts=[nodes[n] for n in conn]; x=sum(p[0] for p in pts)/len(pts); y=sum(p[1] for p in pts)/len(pts)
        if .5 <= x <= 1 and abs(y-.5)<=.0075:
            widths.append(max(math.dist(pts[i][:2],pts[(i+1)%len(pts)][:2]) for i in range(len(pts))))
    assert widths and max(widths)<=.00375*(1+1e-8)
    a6=shared._load_a6_module(); bounds=[(i,0.,1.) for i in range(1,nn+1)]
    dlb,conn_hash=a6.obst_digests(nn,bounds,elems)
    conn='\n'.join(f'{eid} {jt} {nloc} '+' '.join(map(str,c)) for eid,jt,nloc,c in elems)
    mesh_sha=hashlib.sha256(conn.encode('ascii')).hexdigest().upper()
    OUT.mkdir(parents=True)
    obst=OUT/'cb_obstacle_v1.txt'
    with obst.open('w',encoding='ascii',newline='\n') as f:
        f.write(f'A6OBSTACLE v1\nuel_anchor={ANCHOR}\nnphys={ne}\nnnode={nn}\nmesh_sha256={mesh_sha}\nd_lb_digest={a6.hex16(dlb)}\nconn_digest={a6.hex16(conn_hash)}\nBEGIND_LB\n')
        for i in range(1,nn+1): f.write(f'{i} 0 1\n')
        f.write('ENDOFD_LB\nBEGINCONN\n'+conn+'\nENDOFCONN\nENDOFOBSTACLE\n')
    (OUT/'cb_obstacle_v1.sha256').write_text(sha(obst)+'\n',encoding='ascii')
    prefix=original[:original.index('*STEP, NAME=Step-1')]
    prefix=prefix.replace('** Subroutine: f42_mixed_uel.for (CE8D5EDC... bitwise frozen)','** Benchmark UEL: EXP_V5_R3 capacity-only from R2 plus authorized anchors')
    ramp=donor[donor.index('*AMPLITUDE, NAME=RAMP_HOLD_C1_V6'):]
    assert ramp.count('*STEP, NAME=Step-1')==1 and ramp.count('*END STEP')==1
    ramp=ramp.replace('*OUTPUT, FIELD, FREQUENCY=1','*OUTPUT, FIELD, FREQUENCY=20')
    ramp=ramp.replace('*NODE PRINT, FREQ=1, NSET=N_PHYS\nU1, U2, U3\n','')
    continuation='''** Continuation after donor ramp/hold to the recorded Case 1 C08 endpoint.
*STEP, NAME=Step-2, NLGEOM=NO, INC=4000
*STATIC
0.002, 1.0, 1.0e-11, 0.002
*CONTROLS, PARAMETERS=TIME INCREMENTATION
20, 20, 25, 35, 30, 4, 50, 10
*CONTROLS, PARAMETERS=LINE SEARCH
4
*BOUNDARY, OP=MOD
N_RP, 2, 2, 0.009734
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
    deck=OUT/'PK_NORMAL_R3_CASE1.inp'; deck.write_bytes((prefix+f'*NSET, NSET=N_PHYS, GENERATE\n1, {nn}, 1\n'+ramp+continuation).encode('utf-8'))
    meta={'status':'OFFLINE_CANDIDATE_NOT_QUALIFIED','case':'case1','source_deck_sha256':sha(SOURCE),'donor_deck_sha256':sha(DONOR),'deck_sha256':sha(deck),'obstacle_sha256':sha(obst),'mesh_connectivity_sha256':mesh_sha,'nphys':ne,'nnode':nn,'l0':.0075,'gc':.0027,'E_GPa':210.,'nu':.3,'thickness':1.,'crack_band_definition':'centroid x in [0.5,1], |y-0.5|<=0.0075 mm','crack_band_elements':len(widths),'max_band_element_edge_mm':max(widths),'donor_ramp':'u=0.0086 * [(0,0),(.2,.5813953488372093),(.9,1),(1,1)]','continuation_target_mm':.009734,'limitations':['fixed-mesh static ramp may fail before peak','continuation after donor hold is not a replay of adaptive hold cycles','severance and datacheck unproven']}
    (OUT/'CANDIDATE_AUDIT.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(meta,indent=2))

if __name__=='__main__': main()
