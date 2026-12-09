"""Case 3 mapping-energy measurement, not an acceptance criterion."""
import math
from qualified_case3_energy import _compute_energy_direct


def measure_mapping_energy(donor, receiver, props_mat):
    """Use recorded Case 3 energy assembly; leave CASE3-ENERGY-01 open."""
    dm=donor['mesh'];phase={n for c in list(receiver['quads'].values())+list(receiver['tris'].values()) for n in c}
    mapped_lambda={n:0.0 for n in phase}
    before=_compute_energy_direct(dm['nodes'],dm['quads'],dm['tris'],donor['u_by_nid'],donor['d_by_nid'],donor['lb_by_nid'],donor['lam_by_nid'],donor['h_gp'],props_mat)
    after=_compute_energy_direct(receiver['nodes'],receiver['quads'],receiver['tris'],receiver['u_by_nid'],receiver['lb_by_nid'],receiver['lb_by_nid'],mapped_lambda,receiver['h_gp'],props_mat)
    if not all(math.isfinite(v) for v in list(before.values())+list(after.values())):raise ValueError('Non-finite mapping energy')
    delta=after['e_total_kNmm']-before['e_total_kNmm']
    relative=100.0*delta/before['e_total_kNmm'] if before['e_total_kNmm']!=0.0 else None
    return {'status':'MEASURED_NOT_SCIENTIFIC_ACCEPTANCE','issue':'CASE3-ENERGY-01 OPEN','donor':before,'mapped':after,'difference_kNmm':delta,'relative_difference_percent':relative,'note':'No new energy threshold or solver acceptance inferred.'}
