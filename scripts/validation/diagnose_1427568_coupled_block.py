"""One reviewed same-target coupled-block equilibrium diagnostic for job 1427568 increment 16.

Local / offline only. Zero additional PBS. Reuses the accepted original-projection
batch-release phase solver (scripts/validation/diagnose_1427568_batch_release.py)
and the shared monolithic assembly / trial-history helpers from
generate_1427139_forensics_and_figure. No production deck, frozen UEL, tolerance or
load-target change. All results are diagnostic and uncommitted pending independent
review. Diagnostic arrays are NEVER a physical restart checkpoint.

Reviewed plan source: HND-METHODC-CASE3-1427568-BATCH-20261210-001 future_session_plan.
"""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'; os.environ['OMP_NUM_THREADS'] = '1'
import csv, hashlib, json, time
from pathlib import Path
import numpy as np
import scipy.sparse.linalg as spla
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import resolve_qa07_to_qa10_and_donor_212 as qa

start = time.monotonic()
ev = Path('results/validation/evidence_stage_n3_1427568_dc_ext_r1_solve')
r1 = Path('models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n3_early_r1_dc_ext/r1/PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1.inp')
uel = r1.parent / 'f42_mixed_uel_v3_r2_incr_u.for'
donor = ev / 'dc_ext_r1_step3_terminal_state_prebound.npz'
prior = json.loads((ev / 'production_1427568_prebound_scientific_audit.json').read_text())
expected = prior['exported_donors']['terminal_state'][1]
batch = json.loads((ev / 'increment16_1427568_batch_release.json').read_text())

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest().upper()
assert sha(r1) == '49AF2689484329082A5E3569782D2814B3A89AA6A6BA73661DE39A864A6D7FBC'
assert sha(uel) == '244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696'
assert sha(donor) == expected and prior['all_increments_seven_residual_pass'] and prior['all_rollbacks_pass']
assert batch['status'] == 'PHASE_PASS'

# Reviewed model authentication (identical inputs to the accepted batch-release diagnostic).
auth = json.loads((ev / 'increment16_1427568_feasible_blocks.json').read_text())['model_authentication']
assert auth['r1_sha256'] == sha(r1) and auth['uel_sha256'] == sha(uel) and auth['donor_sha256'] == expected
assert auth['unit_projection_penalty'] == 1.0 and auth['production_commit_feasibility_tolerance'] == 1e-7
assert auth['upper_bound_count'] == 11792 and auth['upper_bound_min'] == auth['upper_bound_max'] == 1.0

m = v.sl.parse_case3_mesh_and_sets_from_inp(r1)
nodes, quads, tris, nsets = m['nodes'], m['quads'], m['tris'], m['nsets']
mod = v.pr.build_sparse_model(nodes, quads, tris, nsets, v.pr.PROPS_MAT)
nids, ix, pidx = mod['all_nids'], mod['nid_to_idx'], mod['phase_idx']
z = np.load(donor)
assert np.array_equal(nids, z['all_nids']) and np.array_equal(mod['q_eids'], z['q_eids']) and np.array_equal(mod['t_eids'], z['t_eids'])
u = z['u'].copy(); d = z['d'].copy(); lam = z['lam'].copy(); lb = z['lb'].copy(); hq0 = z['hq'].copy(); ht0 = z['ht'].copy()
assert hq0.shape == (len(mod['q_eids']), 4) and ht0.shape == (len(mod['t_eids']),)
upper = np.ones(len(pidx)); lower = lb[pidx].copy()
assert np.all(lower <= upper) and len(upper) == auth['upper_bound_count'] and np.all(upper == 1.0)
lb0, hq0, ht0, d0 = lb.copy(), z['hq'].copy(), z['ht'].copy(), z['d'].copy()
fixed = np.abs(upper - lower) <= 1e-14
assert int(fixed.sum()) == 43
donor_u = float(z['u2_total_mm']); target = donor_u + 0.005e-8
fixedset = set()
for s in ('N_LOWER_HOLE', 'N_UPPER_HOLE', 'N_RP'):
    for n in nsets[s]:
        fixedset.update((2 * ix[n], 2 * ix[n] + 1))
free = np.array([k for k in range(2 * len(nids)) if k not in fixedset], dtype=np.int64)
nf, npd = len(free), len(pidx)
for n in nsets['N_UPPER_HOLE']:
    u[ix[n], 1] = target
u[ix[int(nsets['N_RP'][0])], 1] = target

def assemble(uu, dd, ll, hq, ht):
    return gf._assemble_monolithic(mod, uu, dd, ll, lb, hq, ht, free, pidx, include_kdu=False)

def original(x, g):
    la = -g; zv = x + la
    return np.where(fixed, lower - x, np.where(zv < lower, lower - x, np.where(zv > upper, upper - x, la)))

def mech_solve(uu, dd, ll, hq, ht):
    """One linear solve of the free mechanical block at fixed phase + trial history.
    Returns (mech_residual_inf, J, phase_K, base, g0, R_u, R_d, phi)."""
    r, J, ru, rd, ph = assemble(uu, dd, ll, hq, ht)
    du = spla.spsolve(J[:nf, :nf], -ru[free])
    uu.ravel()[free] += du
    r2, J2, ru2, rd2, ph2 = assemble(uu, dd, ll, hq, ht)
    K = J2[nf:nf + npd, nf:nf + npd].tocsr(); K.sort_indices()
    base = dd[pidx].copy(); g0 = rd2 - ll[pidx]
    return float(np.max(np.abs(ru2[free]))), J2, K, base, g0

def ahash(a):
    a = np.ascontiguousarray(a); return hashlib.sha256(str(a.dtype).encode() + str(a.shape).encode() + a.tobytes()).hexdigest().upper()

def mh(K):
    h = hashlib.sha256(str(K.shape).encode())
    for a in (K.indptr, K.indices, K.data):
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest().upper()

# Reviewed original-projection batch-release working-set phase solver (port of the accepted
# diagnose_1427568_batch_release.py inner loop). The phase quadratic (K, base, g0) is FIXED
# for the duration of one inner solve; only its identity changes between outer sweeps.
def phase_ws_solve(K, base, g0, iters_budget, wall_deadline, lower, upper, fixed, nodes, seen_set, total_budget, counters):
    x = base.copy(); x[fixed] = lower[fixed]
    ws = np.zeros(len(x), dtype=np.int8); ws[x == lower] = 1; ws[x == upper] = 2; ws[fixed] = 3
    fr0 = np.flatnonzero(ws == 0)
    g = g0 + K @ (x - base)
    def objective(xx):
        q = xx - base; return float(0.5 * q @ (K @ q) + g0 @ q)
    def distribution(phi, ws):
        a = np.abs(phi)
        return {'max': float(a.max()), 'count_ge_1e_12': int(np.sum(a >= 1e-12)),
                'groups': {str(k): {'count': int(np.sum(ws == k)), 'violations': int(np.sum((ws == k) & (a >= 1e-12))),
                                    'max': float(np.max(a[ws == k])) if np.any(ws == k) else 0.0} for k in range(4)}}
    trace = []; status = 'ITERATION_LIMIT'
    for it in range(1, iters_budget + 1):
        if total_budget[0] >= counters['max_total_inner']:
            status = 'TOTAL_INNER_LIMIT'; break
        if time.monotonic() >= wall_deadline:
            status = 'WALL_LIMIT'; break
        total_budget[0] += 1
        if np.any(~np.isfinite(x)) or np.any(x < lower) or np.any(x > upper) or np.any(x[fixed] != lower[fixed]):
            status = 'FEASIBILITY_OR_NONFINITE'; break
        q = x - base; g = g0 + K @ q; phi = original(x, g)
        fr = np.flatnonzero(ws == 0)
        norm = float(np.max(np.abs(phi)))
        row = {'iteration': it, 'uel_phi_inf': norm, 'restricted_gradient_inf': float(np.max(np.abs(g[fr]))) if len(fr) else 0.0,
               'free_count': int(len(fr)), 'objective': objective(x)}
        trace.append(row)
        if norm < 1e-12:
            status = 'PHASE_PASS_PENDING_REASSEMBLY'; break
        key = (hashlib.sha256(ws.tobytes()).digest(), hashlib.sha256(x.tobytes()).digest())
        if key in seen_set:
            status = 'RECURRENT_CYCLE'; break
        seen_set.add(key)
        if row['restricted_gradient_inf'] < 1e-14:
            bad = np.flatnonzero((((ws == 1) & (g < 0)) | ((ws == 2) & (g > 0))) & (np.abs(phi) >= 1e-12))
            order = np.lexsort((nodes[bad], -np.abs(phi[bad]))); release = bad[order[:128]]
            if not len(release):
                status = 'NO_RELEASABLE_VIOLATION'; break
            ws[release] = 0; continue
        if not len(fr):
            status = 'NO_FREE_DOF'; break
        A = K[fr, :][:, fr].tocsr(); p = np.zeros_like(x); p[fr] = spla.spsolve(A, -g[fr])
        row['linear_residual_inf'] = float(np.max(np.abs(A @ p[fr] + g[fr]))); row['directional_derivative'] = float(g @ p)
        if np.any(~np.isfinite(p)) or row['directional_derivative'] > 0:
            status = 'INVALID_DIRECTION'; break
        ratio = np.full(len(x), np.inf); pos = p > 0; neg = p < 0
        ratio[pos] = (upper[pos] - x[pos]) / p[pos]; ratio[neg] = (lower[neg] - x[neg]) / p[neg]
        alpha = min(1., float(np.min(ratio))); row['step_length'] = alpha
        if not np.isfinite(alpha) or alpha < 0:
            status = 'INVALID_STEP'; break
        hits = np.flatnonzero((ratio == alpha) & (ratio <= 1)); raw = x + alpha * p; new = np.clip(raw, lower, upper)
        cor = new - raw; changed = np.flatnonzero(cor != 0)
        allow = 4 * np.maximum(np.abs(np.spacing(raw)), np.maximum(np.abs(np.spacing(lower)), np.abs(np.spacing(upper))))
        if np.any(np.abs(cor) > allow):
            status = 'CLIPPING_EXCEEDS_ULP_GUARD'; break
        new[hits[p[hits] < 0]] = lower[hits[p[hits] < 0]]; new[hits[p[hits] > 0]] = upper[hits[p[hits] > 0]]
        step = new - x; row['actual_update_inf'] = float(np.max(np.abs(step)))
        delta = float(g @ step + 0.5 * step @ (K @ step))
        allow_obj = float(64 * np.finfo(float).eps * (np.sum(np.abs(g * step)) + 0.5 * np.sum(np.abs(step * (K @ step))) + np.finfo(float).tiny))
        row['delta_q_independent'] = delta; row['delta_q_allowance'] = allow_obj
        if delta > allow_obj:
            status = 'OBJECTIVE_INCREASE'; break
        ws[hits[p[hits] < 0]] = 1; ws[hits[p[hits] > 0]] = 2
        if row['actual_update_inf'] == 0 and not len(hits):
            status = 'ARITHMETIC_STAGNATION'; break
        x = new
    g = g0 + K @ (x - base)
    return x, g, status, trace, ws, distribution(original(x, g), ws)

# ---- output scaffold ----
path = ev / 'increment16_1427568_coupled_block.json'
arrays = ev / 'increment16_1427568_coupled_block_DIAGNOSTIC_ONLY.npz'
counters = {'max_total_inner': 10000, 'max_outer_sweeps': 200, 'max_inner_per_sweep': 500, 'max_batch': 128, 'wall_seconds': 1800, 'threshold': 1e-12}
wall_deadline = start + counters['wall_seconds']
out = {
    'status': 'RUNNING', 'pbs_submissions': 0, 'additional_pbs_submissions': 0,
    'model_authentication': auth, 'donor_u2_mm': donor_u, 'target_u2_mm': target,
    'limits': counters, 'mechanical_residual_gate': 1e-12,
    'warning': 'Diagnostic arrays are nonphysical, noncommitted and must never be used as a continuation checkpoint. '
               'The centered quadratic objective is a phase-subproblem quantity, not the physical fracture energy.',
    'reproduction': None, 'sweeps': [], 'inner_trace': [],
}
def save():
    path.write_text(json.dumps(out, indent=2, allow_nan=False) + '\n', encoding='utf-8')

def identities(K, base, g0):
    return {'matrix': mh(K), 'base': ahash(base), 'gradient': ahash(g0), 'lower': ahash(lower), 'upper': ahash(upper)}

try:
    projected = np.clip(d[pidx], lower, upper)
    out['initial_projection_max_abs'] = float(np.max(np.abs(projected - d[pidx])))
    d[pidx] = projected
    seen_all = set(); total_budget = [0]

    # --- Preflight: reproduce the accepted initial fixed quadratic (donor committed history h0). ---
    hq_p, ht_p = hq0.copy(), ht0.copy()
    mech0, J0, K0, base0, g0_0 = mech_solve(u, d, lam, hq_p, ht_p)
    out['preflight_mechanical_residual_inf'] = mech0
    if not np.isfinite(mech0) or mech0 >= 1e-12:
        raise RuntimeError('preflight mechanical residual gate')
    ident0 = identities(K0, base0, g0_0)
    accepted = batch['initial_identities']
    out['reproduction'] = {'initial_identities': ident0, 'accepted_identities': accepted,
                           'identities_match': ident0 == accepted,
                           'matrix_match': ident0['matrix'] == accepted['matrix'],
                           'base_match': ident0['base'] == accepted['base'],
                           'gradient_match': ident0['gradient'] == accepted['gradient'],
                           'lower_match': ident0['lower'] == accepted['lower'],
                           'upper_match': ident0['upper'] == accepted['upper']}
    if out['reproduction']['identities_match'] is False:
        raise RuntimeError('fixed quadratic identity mismatch vs accepted batch release')
    # Reproduce the accepted first-phase result within the original threshold before coupling.
    x_re, g_re, st_re, tr_re, ws_re, dist_re = phase_ws_solve(K0, base0, g0_0, 500, wall_deadline, lower, upper, fixed, np.asarray(nids)[pidx], set(), total_budget, counters)
    if st_re == 'PHASE_PASS_PENDING_REASSEMBLY':
        d[pidx] = x_re; lam[pidx] = -g_re
        _, _, _, rd_re, ph_re = assemble(u, d, lam, hq_p, ht_p)
        out['reproduction']['final_original_projection_inf'] = float(np.max(np.abs(ph_re)))
        out['reproduction']['final_stationarity_inf'] = float(np.max(np.abs(rd_re)))
        out['reproduction']['iterations'] = len(tr_re)
        out['reproduction']['phase_pass'] = bool(np.max(np.abs(ph_re)) < 1e-12 and np.max(np.abs(rd_re)) < 1e-12)
        d[pidx] = base0.copy(); lam[pidx] = -g0_0.copy()   # do not carry repro state; restart coupled from donor
    else:
        out['reproduction']['iterations'] = len(tr_re); out['reproduction']['status'] = st_re; out['reproduction']['phase_pass'] = False
        raise RuntimeError('failed to reproduce accepted first-phase result: ' + st_re)
    save(); print('REPRO', out['reproduction'].get('iterations'), out['reproduction'].get('final_original_projection_inf'), flush=True)

    # --- Coupled-block loop: alternate mechanical equilibration and phase minimization at the
    #     identical displacement target. Committed increment-15 history and lower bounds are
    #     immutable; trial driving history is recomputed from the current displacement each sweep.
    seen_all = set()
    for sweep in range(1, counters['max_outer_sweeps'] + 1):
        if time.monotonic() >= wall_deadline:
            out['status'] = 'WALL_LIMIT'; break
        d_before = d.copy(); u_before = u.copy()
        # step 3: mechanical equilibrium for the current phase field (trial history from committed h0).
        hq_t, ht_t = gf._update_h_trial(mod, u, hq0, ht0)
        mech, J, K, base, g0 = mech_solve(u, d, lam, hq_t, ht_t)
        row = {'sweep': sweep, 'mechanical_residual_inf': mech}
        if not np.isfinite(mech) or mech >= 1e-12:
            out['status'] = 'FAIL_MECHANICAL_RESIDUAL'; out['sweeps'].append(row); save(); break
        # steps 4-5: recompute trial history at the updated displacement and reassemble the
        #             displacement-dependent phase quadratic (K/base/g0 may differ from preflight).
        hq_t, ht_t = gf._update_h_trial(mod, u, hq0, ht0)
        rJ, J2, ru2, rd2, ph2 = assemble(u, d, lam, hq_t, ht_t)
        K = J2[nf:nf + npd, nf:nf + npd].tocsr(); K.sort_indices()
        base = d[pidx].copy(); g0 = rd2 - lam[pidx]
        id_s = identities(K, base, g0)
        # step 6: accepted batched working-set phase solve (phase matrix fixed within this sweep).
        x_new, g_new, st_ph, tr_in, ws_new, dist_new = phase_ws_solve(K, base, g0, counters['max_inner_per_sweep'], wall_deadline, lower, upper, fixed, np.asarray(nids)[pidx], seen_all, total_budget, counters)
        out['inner_trace'].extend(tr_in)
        if st_ph != 'PHASE_PASS_PENDING_REASSEMBLY':
            row['phase_solver_status'] = st_ph; row['phase_iterations'] = len(tr_in); out['sweeps'].append(row)
            out['status'] = 'FAIL_PHASE_SUBPROBLEM_' + st_ph; save(); break
        row['phase_iterations'] = len(tr_in); row['phase_matrix'] = id_s
        d[pidx] = x_new; lam[pidx] = -g_new
        # step 7: reassemble the complete coupled residual at the resulting state.
        hq_t, ht_t = gf._update_h_trial(mod, u, hq0, ht0)
        rc, Jc, ru_c, rd_c, ph_c = assemble(u, d, lam, hq_t, ht_t)
        row['coupled_residual_inf'] = float(np.max(np.abs(rc)))
        row['mechanical_after_phase_inf'] = float(np.max(np.abs(ru_c[free])))
        row['phase_stationarity_inf'] = float(np.max(np.abs(rd_c)))
        row['phase_projection_inf'] = float(np.max(np.abs(ph_c)))
        row['relative_damage_change'] = float(np.max(np.abs(d - d_before)) / max(1., np.max(np.abs(d_before))))
        row['relative_displacement_change'] = float(np.max(np.abs(u - u_before)) / max(1., np.max(np.abs(u_before))))
        row['trial_history_increase_min'] = float(min(np.min(hq_t - hq0), np.min(ht_t - ht0)))
        out['sweeps'].append(row); save()
        # step 8: coupled success criterion.
        if row['coupled_residual_inf'] < 1e-12 and row['phase_stationarity_inf'] < 1e-12 and row['phase_projection_inf'] < 1e-12:
            out['status'] = 'COUPLED_PASS_PENDING_REVIEW'; break
        # stagnation guard: no material change for 3 consecutive sweeps.
        if sweep >= 3:
            prev = out['sweeps'][sweep - 3:sweep]
            if all(p.get('relative_damage_change', 0) < 1e-14 and p.get('relative_displacement_change', 0) < 1e-14 for p in prev):
                out['status'] = 'ARITHMETIC_STAGNATION'; break
        if sweep % 5 == 0:
            print('SWEEP', sweep, 'coupled', row['coupled_residual_inf'], 'mech', row['mechanical_after_phase_inf'], flush=True)
    else:
        out['status'] = 'FAIL_OUTER_SWEEP_LIMIT'

    out['final_inner_iterations_used'] = total_budget[0]
    out['trial_history_changes'] = 'recomputed from committed increment-15 h0 each sweep; no accumulation'
    out['committed_history_immutable'] = bool(np.array_equal(hq0, z['hq']) and np.array_equal(ht0, z['ht']) and np.array_equal(lb, lb0))
    if out['status'] == 'COUPLED_PASS_PENDING_REVIEW':
        r, Jf, ru, rd, ph = assemble(u, d, lam, hq_t, ht_t)
        rf = {int(n): (0., 0.) for n in nids}
        for n in nsets['N_LOWER_HOLE']:
            rf[int(n)] = (float(ru[2 * ix[n]]), float(ru[2 * ix[n] + 1]))
        for n in nsets['N_UPPER_HOLE']:
            rf[int(n)] = (float(ru[2 * ix[n]]), 0.)
        rf2 = sum(float(ru[2 * ix[n] + 1]) for n in nsets['N_UPPER_HOLE'])
        rf[int(nsets['N_RP'][0])] = (0., rf2)
        hq_c, ht_c = gf._update_h_trial(mod, u, hq0, ht0)
        hnew = {}
        for i, e in enumerate(mod['q_eids']):
            for g in range(1, 5):
                hnew[(int(e), g)] = float(hq_c[i, g - 1])
        for i, e in enumerate(mod['t_eids']):
            hnew[(int(e), 1)] = float(ht_c[i])
        ud = {n: u[ix[n]].tolist() for n in nids}
        dd = {n: float(d[ix[n]]) for n in mod['phase_nids']}
        ld = {n: float(lam[ix[n]]) for n in mod['phase_nids']}
        lbd = {n: float(lb[ix[n]]) for n in mod['phase_nids']}
        prev = {n: float(d0[ix[n]]) for n in mod['phase_nids']}
        ubd = {int(nids[i]): float(upper[j]) for j, i in enumerate(pidx)}
        a = v.sl.audit_full_geometry_case3_increment(nodes, quads, tris, nsets, v.pr.PROPS_MAT, ud, rf, dd, ld, hnew, lbd, ubd, d_prev_by_nid=prev, pen_c=1.)
        work = 0.5 * (prior['increments'][-1]['rf2_recon_kN'] + rf2) * (target - donor_u)
        de = a['e_total_kNmm'] - prior['increments'][-1]['e_total_audit_kNmm']
        out.update(seven_residuals=qa.compact_7res(a), audit_pass=bool(a['pass']), rf2_kN=rf2,
                   min_damage_change=float(np.min(d[pidx] - d0[pidx])),
                   min_history_change=float(min(np.min(hq_c - hq0), np.min(ht_c - ht0))),
                   signed_rp_work_kNmm=float(work), energy_change_kNmm=float(de), energy_defect_kNmm=float(work - de),
                   reaction_force_sum_kN=float(rf2),
                   qualification='Diagnostic same-target coupled state; original-implementation history law; external-work channels unverified; not a production restart.')
        if not a['pass'] or out['min_damage_change'] < -1e-7 or out['min_history_change'] < -1e-7:
            out['status'] = 'FAIL_FULL_AUDIT'
        else:
            out['status'] = 'COUPLED_PASS_DIAGNOSTIC_PENDING_REVIEW'
        # Physical energy + external work + irreversibility evidence (record, do not equate phase objective).
        out['physical_elastic_energy_kNmm'] = float(a.get('e_elas_kNmm', 0.0))
        out['physical_fracture_energy_kNmm'] = float(a.get('e_frac_kNmm', 0.0))
        out['damage_irreversibility_pass'] = bool(out['min_damage_change'] >= -1e-7)
        out['history_irreversibility_pass'] = bool(out['min_history_change'] >= -1e-7)
        cand = dict(final_damage=d.copy(), final_displacement=u.copy(), final_multiplier=lam.copy(),
                    phase_lower=lower, phase_upper=upper)
        np.savez_compressed(arrays, **cand, phase_index=np.arange(len(pidx)), final_node=np.asarray(nids)[pidx],
                            inner_trace_len=len(out['inner_trace']))
        out['candidate_arrays'] = {k: ahash(vv) for k, vv in cand.items()}
    out['physical_candidate_exported'] = out['status'].startswith('COUPLED_PASS')
    out['forward_crack_propagation_established'] = False
    out['extended_precision'] = 'numpy.longdouble is float64 on this platform; no genuine extended precision'
    out['elapsed_seconds'] = time.monotonic() - start
    # Genuine convergence figure (guard: a plotting failure must not mask a numerical result).
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(11, 4))
        cs = [s['coupled_residual_inf'] for s in out['sweeps'] if 'coupled_residual_inf' in s]
        ph = [s['phase_stationarity_inf'] for s in out['sweeps'] if 'phase_stationarity_inf' in s]
        me = [s['mechanical_after_phase_inf'] for s in out['sweeps'] if 'mechanical_after_phase_inf' in s]
        sw = [s['sweep'] for s in out['sweeps'] if 'coupled_residual_inf' in s]
        ax[0].semilogy(sw, cs, '-', label='coupled'); ax[0].semilogy(sw, ph, '--', label='phase stat')
        ax[0].semilogy(sw, me, '--', label='mechanical'); ax[0].axhline(1e-12, color='r', lw=0.8)
        ax[0].set_xscale('linear'); ax[0].set_xlabel('outer sweep'); ax[0].set_ylabel('residual inf-norm'); ax[0].legend(); ax[0].grid(True, which='both', alpha=0.3)
        dd_all = np.clip(d[pidx], 0, 1)
        ax[1].hist(dd_all, bins=50, range=(0, 1)); ax[1].set_title('damage distribution (final)'); ax[1].set_xlabel('phase field'); ax[1].set_ylabel('nodes')
        fig.tight_layout(); fig.savefig(ev / 'fig_1427568_coupled_block.png', dpi=140); plt.close(fig)
        out['figure'] = 'fig_1427568_coupled_block.png'
    except Exception as fe:
        out['figure'] = None; out['figure_error'] = repr(fe)
except Exception as e:
    out['status'] = 'EXCEPTION'; out['error'] = repr(e); out['elapsed_seconds'] = time.monotonic() - start
finally:
    save(); print('RESULT', out['status'], 'sweeps', len(out['sweeps']), 'inner_used', out.get('final_inner_iterations_used', total_budget[0]), flush=True)
