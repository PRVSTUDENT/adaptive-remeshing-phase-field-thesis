"""Guarded sampled no-healing comparison, not live solver acceptance."""
import math
from qualified_common_point import audit_common_point_transfer_irreversibility


def audit_lower_bound_against_donor_damage(donor, receiver):
    """Use recorded sampling and 1e-7 tolerance; require complete coverage."""
    for mesh,field_name in ((donor,'d_by_nid'),(receiver,'lb_by_nid')):
        phase={n for conn in list(mesh['quads'].values())+list(mesh['tris'].values()) for n in conn}
        if not phase or not phase.issubset(mesh['nodes']) or not phase.issubset(mesh[field_name]):
            raise ValueError('Incomplete sampled field input')
        if any(not math.isfinite(float(mesh[field_name][n])) or len(mesh['nodes'][n])!=2 or
               not all(math.isfinite(float(v)) for v in mesh['nodes'][n]) for n in phase):
            raise ValueError('Non-finite sampled field input')
    result=audit_common_point_transfer_irreversibility(
        donor['nodes'],donor['quads'],donor['tris'],donor['d_by_nid'],
        receiver['nodes'],receiver['quads'],receiver['tris'],receiver['lb_by_nid'],tol=1e-7)
    groups=('donor_nodes','receiver_nodes','receiver_gauss_points','wake_interior_samples')
    expected_donor=len({n for conn in list(donor['quads'].values())+list(donor['tris'].values()) for n in conn})
    expected_receiver=len({n for conn in list(receiver['quads'].values())+list(receiver['tris'].values()) for n in conn})
    expected_gp=4*len(receiver['quads'])+len(receiver['tris'])
    if (result['donor_nodes']['n_points']!=expected_donor or
        result['receiver_nodes']['n_points']!=expected_receiver or
        result['receiver_gauss_points']['n_points']!=expected_gp):
        raise ValueError('Incomplete common-point sample counts')
    if any(result[g]['n_out_of_domain']!=0 for g in groups):
        raise ValueError('Incomplete common-point field evaluation coverage')
    if not result['common_point_irreversibility_pass'] or result['overall_violation_count']:
        raise ValueError('Sampled lower bound violates donor damage irreversibility')
    return {'status':'OFFLINE_SAMPLED_NO_HEALING_PASS_NOT_SOLVER_ACCEPTANCE','audit':result}
