"""Provisional offline Case 3 checkpoint-to-receiver-deck preparation.

This path never launches Abaqus. It does not confer scientific acceptance;
independent review, common-point and energy audits, datacheck, Hold, and
Advance remain required before any proposed execution.
"""
import math
from case3_donor import load_case3_donor
from receiver_transfer import prepare_receiver_state
from case3_deck_candidate import write_candidate
from case3_common_point import audit_lower_bound_against_donor_damage
from case3_mapping_energy import measure_mapping_energy


def prepare_case3_candidate(donor_inp, donor_npz, output, *, uel_path,
                            expected_inp_sha256, expected_npz_sha256,
                            expected_step, expected_increment, props_mat,
                            h_bg_mm, max_levels, bin_size, slit_y, slit_a0,
                            causal_halo_radius_mm, halo_h_target_mm,
                            delta_u2_mm, advance_inc_limit, riks_init_arc,
                            riks_max_arc, multiplier_policy, heading):
    """Prepare one candidate from a specified integrity-checked checkpoint.

    This is based on the recorded Package 312 Case 3 preparation. The only
    implemented multiplier policy is an explicit zero reset, as used in the
    recorded cycle; it is not silently selected or generalized to other cases.
    Caller-supplied settings and expected hashes require scientific review.
    """
    if multiplier_policy != 'zero_reset_recorded_case3':
        raise ValueError('Explicit recorded Case 3 multiplier policy required')
    if len(props_mat)!=5: raise ValueError('Five material parameters are required')
    try: l0,gc,young,nu,kres=map(float,props_mat)
    except (TypeError,ValueError) as exc: raise ValueError('Invalid material data') from exc
    if not all(math.isfinite(x) for x in (l0,gc,young,nu,kres)) or l0<=0 or gc<=0 or young<=0 or not -1.0<nu<.5 or kres<=0:
        raise ValueError('Invalid material data')
    donor=load_case3_donor(str(donor_inp),str(donor_npz),
                            expected_inp_sha256=expected_inp_sha256,
                            expected_npz_sha256=expected_npz_sha256,
                            expected_step=expected_step,expected_increment=expected_increment)
    mesh=donor['mesh']
    prepared=prepare_receiver_state(mesh['nodes'],mesh['quads'],mesh['tris'],
              donor['u_by_nid'],donor['d_by_nid'],donor['lb_by_nid'],donor['h_gp'],
              slit_y=slit_y,slit_a0=slit_a0,l0_mm=float(props_mat[0]),h_bg_mm=h_bg_mm,
              max_levels=max_levels,bin_size=bin_size,causal_halo_radius_mm=causal_halo_radius_mm,
              halo_h_target_mm=halo_h_target_mm,nsets=mesh['nsets'],equations=mesh['equations'])
    receiver=prepared['receiver']
    sampled_donor=dict(mesh);sampled_donor['d_by_nid']=donor['d_by_nid']
    no_healing=audit_lower_bound_against_donor_damage(sampled_donor,receiver)
    sets=receiver['nsets'];rp=sets.get('N_RP',[])
    if len(rp)!=1: raise ValueError('A single reference point is required')
    rp_id=int(rp[0]);uv=receiver['u_by_nid'][rp_id];hold=donor['terminal_u2_mm']
    correction=max(abs(float(uv[0])),abs(float(uv[1])-float(hold)))
    if not math.isfinite(correction) or correction>1e-10:
        raise ValueError('Mapped reference-point displacement is incompatible with Hold')
    # The recorded preparation explicitly sets this reference-point value.
    u_base=dict(receiver['u_by_nid']);u_base[rp_id]=(0.0,float(hold))
    phase={n for conn in list(receiver['quads'].values())+list(receiver['tris'].values()) for n in conn}
    energy_receiver=dict(receiver);energy_receiver['u_by_nid']=u_base;energy_receiver['h_gp']=prepared['history']
    mapping_energy=measure_mapping_energy(donor,energy_receiver,props_mat)
    lb=receiver['lb_by_nid']; zeros={n:0.0 for n in phase}; upper={n:1.0 for n in phase}
    deck=write_candidate(output,uel_path=uel_path,receiver=receiver,props_mat=props_mat,
          h_init=prepared['history'],u_base=u_base,d_base=lb,lower_bound=lb,
          upper_bound=upper,lambda_base=zeros,hold_u2_mm=hold,delta_u2_mm=delta_u2_mm,
          advance_inc_limit=advance_inc_limit,riks_init_arc=riks_init_arc,
          riks_max_arc=riks_max_arc,heading=heading)
    return {'status':'CANDIDATE_NOT_SCIENTIFICALLY_ACCEPTED',
            'donor_integrity_status':donor['integrity_status'],
            'donor_inp_sha256':donor['inp_sha256'],'donor_npz_sha256':donor['npz_sha256'],
            'donor_step':donor['terminal_step'],'donor_increment':donor['terminal_increment'],
            'donor_u2_mm':hold,'donor_rf2_kN':donor['terminal_rf2_kN'],
            'donor_elements':len(mesh['quads'])+len(mesh['tris']),
            'receiver_elements':len(receiver['quads'])+len(receiver['tris']),
            'reference_point_correction_mm':correction,'multiplier_policy':multiplier_policy,
            'history_audit':prepared['history_audit'],'sampled_no_healing':no_healing,
            'mapping_energy':mapping_energy,
            'mesh_quality':receiver['quality_summary'],
            'core_h_max_mm':receiver['core_h_max_mm'],'deck':deck,
            'pending':['independent donor provenance and scientific review',
                       'common-point displacement and damage comparison','independent interpretation of mapping energy',
                       'boundary-condition and mesh-quality acceptance','Abaqus datacheck',
                       'fixed-load Hold and reaction-force continuity','damage irreversibility',
                       'Advance and connected crack propagation']}
