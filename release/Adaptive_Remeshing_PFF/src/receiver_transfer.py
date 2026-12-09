"""Provisional receiver-state preparation using the recorded Method C operators.

This component does not write an Abaqus deck, execute Hold or Advance, audit
common-point irreversibility, or confer scientific acceptance. Callers must
verify donor provenance and all formulation-specific gates separately.
"""
import math
from conformal_f1852_remesher import generate_f1852_conformal_receiver_mesh
from portable_state_transfer import transfer_gp_history_portable


def prepare_receiver_state(donor_nodes, donor_quads, donor_tris, donor_u, donor_d,
                           donor_lb, donor_history, *, slit_y, slit_a0, l0_mm,
                           h_bg_mm, max_levels, bin_size, causal_halo_radius_mm=0.0,
                           halo_h_target_mm=None, nsets=None, equations=None):
    """Prepare a conformally refined receiver from the supplied donor state.

    All numeric options must come from the selected, reviewed benchmark; this
    function never derives a future crack path. History fallbacks are refused,
    matching the recorded Case 3 preparation, not asserting a new acceptance gate.
    """
    options={'slit_y':slit_y,'slit_a0':slit_a0,'l0_mm':l0_mm,'h_bg_mm':h_bg_mm,
             'bin_size':bin_size,'causal_halo_radius_mm':causal_halo_radius_mm}
    for key,value in options.items():
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
            raise ValueError('Invalid %s' % key)
    if l0_mm<=0 or h_bg_mm<=0 or bin_size<=0 or causal_halo_radius_mm<0:
        raise ValueError('Mesh sizes and bin size must be positive; halo cannot be negative')
    if isinstance(max_levels,bool) or not isinstance(max_levels,int) or max_levels<1:
        raise ValueError('max_levels must be a positive integer')
    if halo_h_target_mm is not None and (isinstance(halo_h_target_mm,bool) or not isinstance(halo_h_target_mm,(int,float)) or not math.isfinite(halo_h_target_mm) or halo_h_target_mm<=0):
        raise ValueError('Invalid halo target')
    if not donor_quads and not donor_tris: raise ValueError('Empty donor mesh')
    overlap=set(donor_quads)&set(donor_tris)
    if overlap: raise ValueError('Donor element IDs overlap')
    phase_nodes={n for conn in list(donor_quads.values())+list(donor_tris.values()) for n in conn}
    if not phase_nodes.issubset(donor_nodes) or not phase_nodes.issubset(donor_d) or not phase_nodes.issubset(donor_lb) or not set(donor_nodes).issubset(donor_u):
        raise ValueError('Incomplete donor mesh or state coverage')
    for nid in phase_nodes:
        dv,lv=float(donor_d[nid]),float(donor_lb[nid])
        if not (math.isfinite(dv) and math.isfinite(lv) and 0.0<=dv<=1.0 and 0.0<=lv<=1.0):
            raise ValueError('Invalid donor damage or lower bound at node %s' % nid)
    for nid in donor_nodes:
        xy=donor_nodes[nid];uv=donor_u[nid]
        if len(xy)!=2 or len(uv)!=2 or not all(math.isfinite(float(v)) for v in tuple(xy)+tuple(uv)):
            raise ValueError('Invalid donor coordinates or displacement at node %s' % nid)
    refined=generate_f1852_conformal_receiver_mesh(
        donor_nodes,donor_quads,donor_tris,donor_d,donor_u_by_nid=donor_u,
        donor_lb_by_nid=donor_lb,nsets=nsets,equations=equations,l0_mm=l0_mm,
        h_bg_mm=h_bg_mm,max_levels=max_levels,causal_halo_radius_mm=causal_halo_radius_mm,
        halo_h_target_mm=halo_h_target_mm)
    mapped=transfer_gp_history_portable(
        donor_nodes,donor_quads,donor_tris,donor_history,
        refined['nodes'],refined['quads'],refined['tris'],slit_y=slit_y,
        slit_a0=slit_a0,bin_size=bin_size,limiter_mode='convex_clamp')
    if mapped['fallback_total_count']!=0 or mapped['gp_coverage_pct']!=100.0:
        raise ValueError('History mapping used fallback or lacks complete coverage')
    return {'status':'PREPARED_NOT_SCIENTIFICALLY_ACCEPTED','receiver':refined,
            'history':mapped['transferred_history_dict'],
            'history_audit':{k:mapped[k] for k in ('n_total_gps','gp_coverage_pct','fallback_total_count','extrapolation_count','max_extrapolation_distance')},
            'pending':['donor provenance verification','common-point displacement and damage comparison',
                       'mapping energy audit','formulation-specific internal-state transfer',
                       'boundary-condition and mesh-quality acceptance','receiver deck and datacheck','fixed-load Hold equilibrium',
                       'reaction-force continuity','damage irreversibility','Advance and crack propagation']}
