"""Provisional Case 3 incremental receiver-deck interface.

This produces a candidate only. It does not run Abaqus, establish donor
provenance, perform common-point or energy audits, or accept Hold/Advance.
"""
import math
import os
import shutil
import tempfile
from pathlib import Path
from qualified_case3_deck import (build_incremental_u_step_lines_validated,
                                  compute_sha256, write_case3_incr_u_deck_hp)

EXPECTED_UEL_SHA256 = '244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696'


def write_candidate(output, *, uel_path, receiver, props_mat, h_init, u_base,
                    d_base, lower_bound, upper_bound, lambda_base, hold_u2_mm,
                    delta_u2_mm, advance_inc_limit, riks_init_arc, riks_max_arc,
                    heading):
    """Write a new Case 3 candidate with explicit state and qualified UEL hash."""
    output=Path(output); uel_path=Path(uel_path)
    if output.exists(): raise FileExistsError('Refusing to overwrite an existing deck')
    if not output.parent.is_dir(): raise FileNotFoundError('Output directory does not exist')
    if not uel_path.is_file() or compute_sha256(str(uel_path)) != EXPECTED_UEL_SHA256:
        raise ValueError('Case 3 incremental UEL missing or hash mismatch')
    if not isinstance(heading,str) or not heading.strip() or '\n' in heading or '\r' in heading:
        raise ValueError('Heading must be a nonempty single line')
    for key in ('nodes','quads','tris','nsets','equations'):
        if key not in receiver: raise ValueError('Receiver missing '+key)
    sets=receiver['nsets']
    for key in ('N_LOWER_HOLE','N_UPPER_HOLE','N_RP'):
        if not sets.get(key): raise ValueError('Required boundary set missing: '+key)
    if len(sets['N_RP'])!=1 or not receiver['equations']:
        raise ValueError('A single reference point and coupling equations are required')
    all_nodes=set(receiver['nodes'])
    for key in ('N_LOWER_HOLE','N_UPPER_HOLE','N_RP'):
        if not set(sets[key]).issubset(all_nodes): raise ValueError('Boundary set references missing nodes')
    for equation in receiver['equations']:
        if not equation or any(len(term)!=3 or term[0] not in all_nodes or int(term[1]) not in (1,2) or not math.isfinite(float(term[2])) for term in equation):
            raise ValueError('Invalid coupling equation')
    phase={n for conn in list(receiver['quads'].values())+list(receiver['tris'].values()) for n in conn}
    if not phase: raise ValueError('Empty receiver phase mesh')
    for label,field in [('d_base',d_base),('lower_bound',lower_bound),('upper_bound',upper_bound),('lambda_base',lambda_base)]:
        if field is None or not phase.issubset(field): raise ValueError('Incomplete '+label)
        if any(not math.isfinite(float(field[n])) for n in phase): raise ValueError('Non-finite '+label)
    if u_base is None or not set(receiver['nodes']).issubset(u_base): raise ValueError('Incomplete displacement base')
    for nid,xy in receiver['nodes'].items():
        uv=u_base[nid]
        if len(xy)!=2 or len(uv)!=2 or not all(math.isfinite(float(v)) for v in tuple(xy)+tuple(uv)):
            raise ValueError('Invalid coordinates or displacement base')
    if len(props_mat)!=5 or any(not math.isfinite(float(v)) for v in props_mat): raise ValueError('Invalid material data')
    l0,gc,young,nu,kres=map(float,props_mat)
    if l0<=0 or gc<=0 or young<=0 or not -1.0<nu<.5 or kres<=0: raise ValueError('Invalid material data')
    if not (math.isfinite(float(hold_u2_mm)) and math.isfinite(float(delta_u2_mm)) and float(delta_u2_mm)>0): raise ValueError('Invalid load state')
    if isinstance(advance_inc_limit,bool) or not isinstance(advance_inc_limit,int) or advance_inc_limit<1: raise ValueError('Invalid increment limit')
    if any(not math.isfinite(float(x)) or float(x)<=0 for x in (riks_init_arc,riks_max_arc)): raise ValueError('Invalid RIKS controls')
    steps=build_incremental_u_step_lines_validated(delta_u2_mm=delta_u2_mm,rp_nid=int(sets['N_RP'][0]),advance_inc_limit=advance_inc_limit,riks_init_arc=riks_init_arc,riks_max_arc=riks_max_arc)
    fd,temp=tempfile.mkstemp(prefix='.case3_deck_',suffix='.inp',dir=str(output.parent));os.close(fd)
    try:
        result=write_case3_incr_u_deck_hp(temp,receiver['nodes'],receiver['quads'],receiver['tris'],sets,receiver['equations'],props_mat,h_init,steps,u_base_by_nid=u_base,d_base_by_nid=d_base,lb_by_nid=lower_bound,ub_by_nid=upper_bound,lam_base_by_nid=lambda_base,hold_u2_mm=hold_u2_mm,heading=heading)
        with open(temp,'rb') as src, open(output,'xb') as dst: shutil.copyfileobj(src,dst)
        if compute_sha256(str(output)) != result['inp_sha256']: raise IOError('Written deck hash mismatch')
        result['inp_path']=str(output);result['status']='CANDIDATE_NOT_SCIENTIFICALLY_ACCEPTED'
        return result
    finally:
        if os.path.isfile(temp): os.remove(temp)
