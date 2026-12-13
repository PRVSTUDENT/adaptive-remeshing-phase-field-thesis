"""One authorized same-target consistent-history semismooth coupled Newton diagnostic,
Case 3 job 1427568 increment 16. SUCCESSOR of diagnose_1427568_coupled_block.py.

Authorized by matching independent review HND-METHODC-CASE3-1427568-COUPLED-BLOCK-20261210-001
(decision=APPROVE, approval_scope=BOUNDED_NEGATIVE_DIAGNOSTIC_RECORD_ONLY, action=DIAGNOSE,
master_goal_status=OPEN), reviewer-selected next operation
METHOD-C-CASE3-1427568-CONSISTENT-COUPLED-NEWTON-20261210.

Local / offline only. ZERO additional PBS (cumulative preserved at 138). Exactly one
attempt under the reviewer's execution limits (100 Newton iterations, 200 coupled linear
solves, 20/1000 backtracking trials, 2000 residual/Jacobian assembly calls, 500
phase-preflight iterations, release batch 128, 1800 s wall). No production deck /
frozen UEL / tolerance / load-target change. Diagnostic arrays are NEVER a physical
restart checkpoint. No production restart or forward-propagation claim is authorized.

Critical reviewer finding F02 implemented here:
  gf._assemble_monolithic builds the history activation mask as act = psi_p > hb,
  where hb is the SUPPLIED history floor. The predecessor coupled-block driver
  supplied the already-maximized trial history H_trial = max(H15, psi), so act was
  never true and the displacement-derivative block Kdu assembled to zero. The
  CONSISTENT coupled tangent is therefore assembled with the IMMUTABLE
  increment-15 committed history H15 as the floor (include_kdu=True): the residual
  is unchanged exactly (hist = max(H15, psi) = H_trial) while Kdu carries the
  active-branch displacement derivative. Stage B verifies the F02 suppression,
  residual equivalence, and deterministic branch-aware directional finite
  differences before any Newton step.
"""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'; os.environ['OMP_NUM_THREADS'] = '1'
import hashlib, json, time
from pathlib import Path
import numpy as np
import scipy.sparse.linalg as spla
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import resolve_qa07_to_qa10_and_donor_212 as qa
from scripts.validation import coupled_newton_derivative_verification as cdv

start_wall = time.monotonic()
ev = Path('results/validation/evidence_stage_n3_1427568_dc_ext_r1_solve')
r1 = Path('models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n3_early_r1_dc_ext/r1/PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1.inp')
uel = r1.parent / 'f42_mixed_uel_v3_r2_incr_u.for'
input_dir = os.environ.get('MODE1_INPUT_DIR')
if input_dir:
    ev = Path(input_dir)
    r1 = ev / 'PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1.inp'
    uel = ev / 'f42_mixed_uel_v3_r2_incr_u.for'
out_dir = Path(os.environ.get('MODE1_OUTPUT_DIR', str(ev)))
if not out_dir.is_dir():
    raise RuntimeError('Attempt output directory must already exist')
donor_npz = ev / 'dc_ext_r1_step3_terminal_state_prebound.npz'
prior = json.loads((ev / 'production_1427568_prebound_scientific_audit.json').read_text())
batch = json.loads((ev / 'increment16_1427568_batch_release.json').read_text())
coupled = json.loads((ev / 'increment16_1427568_coupled_block.json').read_text())
resp_path = Path('project_coordination/bridge_thesis_review/HND-METHODC-CASE3-1427568-COUPLED-BLOCK-20261210-001.user-pasted-response.json')
if input_dir:
    resp_path = ev / resp_path.name

# Reviewer immutable_inputs (next_experiment.immutable_inputs)
IMMUTABLE = {
    'production_deck_sha256': '49AF2689484329082A5E3569782D2814B3A89AA6A6BA73661DE39A864A6D7FBC',
    'frozen_uel_sha256': '244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696',
    'committed_increment15_donor_sha256': '23BF5B62656EC4CE794F3688585594EDFD61643FC930E6C5147CB7397AB3D3D0',
    'donor_increment': 15, 'target_increment': 16,
    'target_u2_mm': 0.04625080951092959,
    'phase_upper_bounds': 1.0, 'unit_projection_penalty': 1.0,
    'near_equality_fixed_dofs': 43, 'near_equality_classification_tolerance': 1e-14,
    'diagnostic_acceptance_threshold': 1e-12,
    'production_stationarity_tolerance': 1e-6, 'production_feasibility_tolerance': 1e-7,
}
LIM = {
    'maximum_coupled_newton_iterations': 100,
    'maximum_total_coupled_linear_solves': 200,
    'maximum_backtracking_trials_per_iteration': 20,
    'maximum_total_backtracking_trials': 1000,
    'maximum_total_residual_and_jacobian_assembly_calls': 2000,
    'maximum_phase_preflight_iterations': 500,
    'maximum_phase_release_batch': 128,
    'maximum_wall_seconds': 1800,
    'automatic_retry': False, 'production_execution': False,
    'production_artifact_modification': False, 'load_target_change': False,
    'tolerance_relaxation': False, 'additional_remeshing': False,
    'restart_from_diagnostic_arrays': False,
}
THR = IMMUTABLE['diagnostic_acceptance_threshold']
# Operation 031 (R31-03): fail-closed Stage C mode. Default (absent the
# authenticated release environment set by the guarded wrapper manifest)
# is Stage A/B-only. Stage C runs ONLY when the wrapper-provided token
# matches this operation's authenticated release.
STAGE_C_RELEASE_TOKEN = os.environ.get('MODE1_STAGE_C_RELEASE_031', '')
STAGE_C_ACCEPTED_TOKENS = ('OP042_AUTHENTICATED_RELEASE', 'OP047_AUTHENTICATED_RELEASE', 'OP048_AUTHENTICATED_RELEASE', 'OP049_AUTHENTICATED_RELEASE', 'OP050_AUTHENTICATED_RELEASE', 'OP051_AUTHENTICATED_RELEASE', 'OP052_AUTHENTICATED_RELEASE', 'OP053_AUTHENTICATED_RELEASE')
# Operation 047 (R46): isolated experimental tolerance continuation.
# Global THR (1e-12) and all Stage A/B/production-audit semantics are
# UNCHANGED. The experimental 1e-10 classification is a separate,
# explicitly gated path (env MODE1_EXPERIMENTAL_TOLERANCE=1) evaluated
# only after the strict Stage C loop, at identical states, with the
# strict audit outcome always recorded separately.
# R47-11: experimental path requires BOTH the exact Op047 token AND the
# experimental flag (fail closed on any mismatch).
EXP_TOL_ENABLED = bool(STAGE_C_RELEASE_TOKEN in ('OP047_AUTHENTICATED_RELEASE', 'OP048_AUTHENTICATED_RELEASE', 'OP049_AUTHENTICATED_RELEASE', 'OP050_AUTHENTICATED_RELEASE', 'OP051_AUTHENTICATED_RELEASE', 'OP052_AUTHENTICATED_RELEASE', 'OP053_AUTHENTICATED_RELEASE')
                       and os.environ.get('MODE1_EXPERIMENTAL_TOLERANCE', '') == '1')
EXP_THR = 1e-10
EXP_THR_INTERMEDIATE = 1e-11
EXP_FORWARD_TARGET = 0.04630080946092959  # RELEASE9 half increment: donor + 5e-5 mm (R9A-04)
EXP_REPEAT_COUNT = 3
STAGE_C_AUTHORIZED = bool(STAGE_C_RELEASE_TOKEN in STAGE_C_ACCEPTED_TOKENS)
RUN_STAGE_AB_ONLY = not STAGE_C_AUTHORIZED
if RUN_STAGE_AB_ONLY:
    LIM['maximum_wall_seconds'] = 600
    LIM['maximum_total_residual_and_jacobian_assembly_calls'] = 200
else:
    LIM['maximum_wall_seconds'] = 1800
    LIM['maximum_total_residual_and_jacobian_assembly_calls'] = 2000

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()

# ---- Stage A: input authentication (exact byte identity of all immutable inputs) ----
auth_rows = []
def auth_check(name, got, want):
    ok = got == want
    auth_rows.append({'artifact': name, 'sha256': got, 'expected': want, 'match': ok})
    if not ok:
        raise RuntimeError('FAIL_INPUT_AUTHENTICATION: ' + name)
auth_check('production_deck', sha(r1), IMMUTABLE['production_deck_sha256'])
auth_check('frozen_uel', sha(uel), IMMUTABLE['frozen_uel_sha256'])
auth_check('increment15_donor', sha(donor_npz), IMMUTABLE['committed_increment15_donor_sha256'])
auth_check('matching_review_response_archive', sha(resp_path), 'A7BE0CE424F991E16D65CC6A5766CC9B9629A4BC5210E8A3D92192D24F870E7C')
assert prior['all_increments_seven_residual_pass'] and prior['all_rollbacks_pass']
assert batch['status'] == 'PHASE_PASS'
assert coupled['status'] == 'FAIL_OUTER_SWEEP_LIMIT'
auth = json.loads((ev / 'increment16_1427568_feasible_blocks.json').read_text())['model_authentication']
assert auth['r1_sha256'] == IMMUTABLE['production_deck_sha256'] and auth['uel_sha256'] == IMMUTABLE['frozen_uel_sha256']
assert auth['unit_projection_penalty'] == 1.0 and auth['production_commit_feasibility_tolerance'] == 1e-7
assert auth['upper_bound_count'] == 11792 and auth['upper_bound_min'] == auth['upper_bound_max'] == 1.0

m = v.sl.parse_case3_mesh_and_sets_from_inp(r1)
nodes, quads, tris, nsets = m['nodes'], m['quads'], m['tris'], m['nsets']
mod = v.pr.build_sparse_model(nodes, quads, tris, nsets, v.pr.PROPS_MAT)
nids, ix, pidx = mod['all_nids'], mod['nid_to_idx'], mod['phase_idx']
z = np.load(donor_npz)
assert np.array_equal(nids, z['all_nids']) and np.array_equal(mod['q_eids'], z['q_eids']) and np.array_equal(mod['t_eids'], z['t_eids'])
u = z['u'].copy(); d = z['d'].copy(); lam = z['lam'].copy(); lb = z['lb'].copy()
hq0 = z['hq'].copy(); ht0 = z['ht'].copy()          # IMMUTABLE increment-15 committed history
assert hq0.shape == (len(mod['q_eids']), 4) and ht0.shape == (len(mod['t_eids']),)
upper = np.ones(len(pidx)); lower = lb[pidx].copy()
assert np.all(lower <= upper) and np.all(upper == 1.0)
fixed = np.abs(upper - lower) <= IMMUTABLE['near_equality_classification_tolerance']
assert int(fixed.sum()) == IMMUTABLE['near_equality_fixed_dofs']
donor_u = float(z['u2_total_mm']); target = donor_u + 0.005e-8
assert abs(target - IMMUTABLE['target_u2_mm']) <= 1e-15, (repr(target), IMMUTABLE['target_u2_mm'])
fixedset = set()
for s in ('N_LOWER_HOLE', 'N_UPPER_HOLE', 'N_RP'):
    for n in nsets[s]:
        fixedset.update((2 * ix[n], 2 * ix[n] + 1))
free = np.array([k for k in range(2 * len(nids)) if k not in fixedset], dtype=np.int64)
nf, npd = len(free), len(pidx)
for n in nsets['N_UPPER_HOLE']:
    u[ix[n], 1] = target
u[ix[int(nsets['N_RP'][0])], 1] = target
donor_d_clip = np.clip(d[pidx], lower, upper)
donor_lam = lam[pidx].copy()
assembly_calls = [0]
linear_solves = [0]

def budget_guard(tag):
    if time.monotonic() - start_wall >= LIM['maximum_wall_seconds']:
        raise ExecutionLimit('WALL', tag)
    if assembly_calls[0] >= LIM['maximum_total_residual_and_jacobian_assembly_calls']:
        raise ExecutionLimit('ASSEMBLY_BUDGET', tag)

class ExecutionLimit(Exception):
    def __init__(self, which, tag):
        super().__init__('execution limit: ' + which + ' at ' + tag)
        self.which = which

class StageABBoundary(Exception):
    pass

# Consistent coupled assembly: IMMUTABLE H15 floor; original KKT-projection residuals.
# include_kdu selects the Kdu block only; the residual r_tot is flag-independent.
def assemble_c(uu, dd, ll, kdu):
    budget_guard('assemble_c')
    assembly_calls[0] += 1
    return gf._assemble_monolithic(mod, uu, dd, ll, lb, hq0, ht0, free, pidx, include_kdu=kdu)

def original(x, g):
    la = -g; zv = x + la
    return np.where(fixed, lower - x, np.where(zv < lower, lower - x, np.where(zv > upper, upper - x, la)))

def state_from(xx):
    uu = u.copy(); uu.ravel()[free] = xx[0:nf]
    dd = d.copy(); dd[pidx] = xx[nf:nf + npd]
    ll = lam.copy(); ll[pidx] = xx[nf + npd:nf + 2 * npd]
    return uu, dd, ll

# Accepted original-projection batch-release working-set phase solver (port of the accepted
# inner loop; used ONLY for the Stage-A preflight reproduction, budget 500).
def phase_ws_solve(K, base, g0, iters_budget, wall_deadline, lower_b, upper_b, fixed_b, nodes_p, seen_set, total_budget):
    x = base.copy(); x[fixed_b] = lower_b[fixed_b]
    ws = np.zeros(len(x), dtype=np.int8); ws[x == lower_b] = 1; ws[x == upper_b] = 2; ws[fixed_b] = 3
    g = g0 + K @ (x - base)
    def objective(xx):
        q = xx - base; return float(0.5 * q @ (K @ q) + g0 @ q)
    trace = []; status = 'ITERATION_LIMIT'
    for it in range(1, iters_budget + 1):
        if total_budget[0] >= LIM['maximum_phase_preflight_iterations']:
            status = 'TOTAL_INNER_LIMIT'; break
        if time.monotonic() >= wall_deadline:
            status = 'WALL_LIMIT'; break
        total_budget[0] += 1
        if np.any(~np.isfinite(x)) or np.any(x < lower_b) or np.any(x > upper_b) or np.any(x[fixed_b] != lower_b[fixed_b]):
            status = 'FEASIBILITY_OR_NONFINITE'; break
        q = x - base; g = g0 + K @ q; phi = original(x, g)
        fr = np.flatnonzero(ws == 0)
        norm = float(np.max(np.abs(phi)))
        trace.append({'iteration': it, 'uel_phi_inf': norm,
                      'restricted_gradient_inf': float(np.max(np.abs(g[fr]))) if len(fr) else 0.0,
                      'free_count': int(len(fr)), 'objective': objective(x)})
        if norm < THR:
            status = 'PHASE_PASS_PENDING_REASSEMBLY'; break
        key = (hashlib.sha256(ws.tobytes()).digest(), hashlib.sha256(x.tobytes()).digest())
        if key in seen_set:
            status = 'RECURRENT_CYCLE'; break
        seen_set.add(key)
        if trace[-1]['restricted_gradient_inf'] < 1e-14:
            bad = np.flatnonzero((((ws == 1) & (g < 0)) | ((ws == 2) & (g > 0))) & (np.abs(phi) >= THR))
            order = np.lexsort((nodes_p[bad], -np.abs(phi[bad]))); release = bad[order[:LIM['maximum_phase_release_batch']]]
            if not len(release):
                status = 'NO_RELEASABLE_VIOLATION'; break
            ws[release] = 0; continue
        if not len(fr):
            status = 'NO_FREE_DOF'; break
        A = K[fr, :][:, fr].tocsr(); p = np.zeros_like(x); p[fr] = spla.spsolve(A, -g[fr])
        if np.any(~np.isfinite(p)) or float(g @ p) > 0:
            status = 'INVALID_DIRECTION'; break
        ratio = np.full(len(x), np.inf); pos = p > 0; neg = p < 0
        ratio[pos] = (upper_b[pos] - x[pos]) / p[pos]; ratio[neg] = (lower_b[neg] - x[neg]) / p[neg]
        alpha = min(1., float(np.min(ratio)))
        if not np.isfinite(alpha) or alpha < 0:
            status = 'INVALID_STEP'; break
        hits = np.flatnonzero((ratio == alpha) & (ratio <= 1)); raw = x + alpha * p; new = np.clip(raw, lower_b, upper_b)
        cor = new - raw; allow = 4 * np.maximum(np.abs(np.spacing(raw)), np.maximum(np.abs(np.spacing(lower_b)), np.abs(np.spacing(upper_b))))
        if np.any(np.abs(cor) > allow):
            status = 'CLIPPING_EXCEEDS_ULP_GUARD'; break
        new[hits[p[hits] < 0]] = lower_b[hits[p[hits] < 0]]; new[hits[p[hits] > 0]] = upper_b[hits[p[hits] > 0]]
        step = new - x
        if float(g @ step + 0.5 * step @ (K @ step)) > float(64 * np.finfo(float).eps * (np.sum(np.abs(g * step)) + 0.5 * np.sum(np.abs(step * (K @ step))) + np.finfo(float).tiny)):
            status = 'OBJECTIVE_INCREASE'; break
        ws[hits[p[hits] < 0]] = 1; ws[hits[p[hits] > 0]] = 2
        if float(np.max(np.abs(step))) == 0 and not len(hits):
            status = 'ARITHMETIC_STAGNATION'; break
        x = new
    return x, g0 + K @ (x - base), status, trace, ws

def ahash(a):
    a = np.ascontiguousarray(a); return hashlib.sha256(str(a.dtype).encode() + str(a.shape).encode() + a.tobytes()).hexdigest().upper()

def mh(K):
    h = hashlib.sha256(str(K.shape).encode())
    for a in (K.indptr, K.indices, K.data):
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest().upper()

def block_stats(J, i0, i1, j0, j1, name, outd):
    B = J[i0:i1, j0:j1]
    outd[name] = {'shape': [int(B.shape[0]), int(B.shape[1])], 'nnz': int(B.nnz),
                  'finite': bool(np.all(np.isfinite(B.data))) if B.nnz else True,
                  'abs_sum': float(np.sum(np.abs(B.data))) if B.nnz else 0.0}

# deterministic branch/projection signature for branch-preserving FD checks.
# G03: the signature separates the MATHEMATICAL branch identity from the
# near-switch proximity diagnostic.
#   branch signature (used for central-difference compatibility):
#     - active/inactive history Gauss flags (psi_p > floor)
#     - volumetric-split kink flags (tr <= 0)
#     - per-DOF projection class (0 free / 1 lower / 2 upper / 3 fixed)
#   proximity signature (evidence only, never a rejection criterion):
#     - near-switch flags (psi_p within switching_tol of the floor but inactive)
# A central difference is valid only when the BRANCH signature is identical on
# both perturbed states and at x0; a proximity mismatch alone is not a Jacobian
# error and must not be described as one.
def full_sig(uu, dd, ll):
    uf = uu.ravel()
    bparts = []
    pparts = []
    if len(mod['q_eids']) > 0:
        qc = mod['q_conn']
        uc_idx = np.stack([np.stack([2 * qc[:, a], 2 * qc[:, a] + 1], axis=1) for a in range(4)], axis=1).reshape(-1, 8)
        for g_i, (_, nv, gnx, gny, detj, B) in enumerate(mod['q_data']):
            strain = np.einsum('eij,ej->ei', B, uf[uc_idx])
            tr = strain[:, 0] + strain[:, 1]; e_pos = np.maximum(tr, 0.0); e12 = 0.5 * strain[:, 2]
            psi_p = 0.5 * gf.C12_0 * e_pos ** 2 + gf.C33_0 * (strain[:, 0] ** 2 + strain[:, 1] ** 2 + 2.0 * e12 ** 2)
            hb = hq0[:, g_i]
            act = psi_p > hb
            sw = (psi_p <= hb) & (psi_p >= hb - 1e-14 * np.maximum(1.0, np.abs(psi_p)))
            ts = tr <= 0.0
            # The volumetric sign ts = (tr <= 0) is NOT a branch for the derivative:
            # e_pos^2 = max(tr,0)^2 has a continuous first derivative at tr=0
            # (d(max(tr,0)^2)/dtr = 2*max(tr,0) -> 0 from both sides). It is recorded
            # as proximity evidence only, never a branch-rejection criterion.
            bparts.append(act.astype(np.uint8).tobytes())
            pparts.append(sw.astype(np.uint8).tobytes())
            pparts.append(ts.astype(np.uint8).tobytes())
    if mod['t_data'] is not None:
        tc = mod['t_conn']; nv, gnx, gny, cj, Bt = mod['t_data']
        uc_idx = np.stack([np.stack([2 * tc[:, a], 2 * tc[:, a] + 1], axis=1) for a in range(3)], axis=1).reshape(-1, 6)
        strain = np.einsum('eij,ej->ei', Bt, uf[uc_idx])
        tr = strain[:, 0] + strain[:, 1]; e_pos = np.maximum(tr, 0.0); e12 = 0.5 * strain[:, 2]
        psi_p = 0.5 * gf.C12_0 * e_pos ** 2 + gf.C33_0 * (strain[:, 0] ** 2 + strain[:, 1] ** 2 + 2.0 * e12 ** 2)
        act = psi_p > ht0
        sw = (psi_p <= ht0) & (psi_p >= ht0 - 1e-14 * np.maximum(1.0, np.abs(psi_p)))
        ts = tr <= 0.0
        bparts.append(act.astype(np.uint8).tobytes())
        pparts.append(sw.astype(np.uint8).tobytes())
        pparts.append(ts.astype(np.uint8).tobytes())
    zv = dd[pidx] + ll[pidx]
    sig = np.zeros(len(pidx), np.int8); sig[fixed] = 3
    mfree = ~fixed
    sig[mfree & (zv < lower)] = 1
    sig[mfree & (zv > 1.0)] = 2
    bparts.append(sig.astype(np.uint8).tobytes())
    return b''.join(bparts), b''.join(pparts)

# History branch classification (replicates the assembly psi_p law; deterministic:
# active when psi > H15 strictly; equality within roundoff is the switching branch).
def branch_counts(uu):
    u_flat = uu.ravel(); act_q = act_t = sw_q = sw_t = 0
    if len(mod['q_eids']) > 0:
        qc = mod['q_conn']
        uc_idx = np.stack([np.stack([2 * qc[:, a], 2 * qc[:, a] + 1], axis=1) for a in range(4)], axis=1).reshape(-1, 8)
        for g_i, (_, nv, gnx, gny, detj, B) in enumerate(mod['q_data']):
            strain = np.einsum('eij,ej->ei', B, u_flat[uc_idx])
            tr = strain[:, 0] + strain[:, 1]; e_pos = np.maximum(tr, 0.0); e12 = 0.5 * strain[:, 2]
            psi_p = 0.5 * gf.C12_0 * e_pos ** 2 + gf.C33_0 * (strain[:, 0] ** 2 + strain[:, 1] ** 2 + 2.0 * e12 ** 2)
            hb = hq0[:, g_i]
            act_q += int(np.sum(psi_p > hb))
            sw_q += int(np.sum((psi_p <= hb) & (psi_p >= hb - 1e-14 * np.maximum(1.0, np.abs(psi_p)))))
    if mod['t_data'] is not None:
        tc = mod['t_conn']; nv, gnx, gny, cj, Bt = mod['t_data']
        uc_idx = np.stack([np.stack([2 * tc[:, a], 2 * tc[:, a] + 1], axis=1) for a in range(3)], axis=1).reshape(-1, 6)
        strain = np.einsum('eij,ej->ei', Bt, u_flat[uc_idx])
        tr = strain[:, 0] + strain[:, 1]; e_pos = np.maximum(tr, 0.0); e12 = 0.5 * strain[:, 2]
        psi_p = 0.5 * gf.C12_0 * e_pos ** 2 + gf.C33_0 * (strain[:, 0] ** 2 + strain[:, 1] ** 2 + 2.0 * e12 ** 2)
        act_t += int(np.sum(psi_p > ht0))
        sw_t += int(np.sum((psi_p <= ht0) & (psi_p >= ht0 - 1e-14 * np.maximum(1.0, np.abs(psi_p)))))
    return {'active_q': act_q, 'active_t': act_t, 'switching_q': sw_q, 'switching_t': sw_t}

out = {
    'status': 'RUNNING', 'task_id': 'METHOD-C-CASE3-1427568-CONSISTENT-COUPLED-NEWTON-20261210',
    'goal_id': 'METHOD_C_NORMAL_BASELINE_RESOLUTION_V1',
    'review_authorization': 'HND-METHODC-CASE3-1427568-COUPLED-BLOCK-20261210-001 (APPROVE / BOUNDED_NEGATIVE_RECORD_ONLY / DIAGNOSE / master OPEN)',
    'predecessor_status_record': 'FAIL_OUTER_SWEEP_LIMIT (accepted bounded negative result)',
    'execution_scope': 'LOCAL_OFFLINE_ONLY', 'attempts': 1,
    'additional_pbs_submissions': 0, 'cumulative_pbs_submissions': 138,
    'immutable_inputs': IMMUTABLE, 'limits': LIM,
    'input_authentication': auth_rows,
    'solve_convention': 'One constrained least-squares direction call (bounded TRF/LSMR subproblem) is charged once per outer iteration and reused across that iteration backtracking trials; TRF iterations, counted operator evaluations and accepted outer updates are recorded separately. Preflight phase-solve iterations are billed to the separate 500-iteration phase-preflight budget, not the 200 direction-subproblem budget.',
    'warning': 'Diagnostic arrays are nonphysical, noncommitted and must never be used as a continuation checkpoint. '
               'No production restart or forward-propagation claim is authorized by the matching review.',
    'preflight': None, 'jacobian_verification': None, 'newton_trace': [],
    # Operation 042 bounded-inexact config + durable progress journal
    # (Decision B 041): explicit subproblem limits recorded before any
    # expensive solver call; progress events appended and saved at Stage C
    # entry, before each subproblem, and every 50 counted operator evals.
    'bounded_solver_config': {
        'trf_max_iter': 10, 'lsmr_maxiter': 100, 'lsmr_tol': 1e-6,
        'trf_tol': 1e-8, 'max_operator_evals_per_subproblem': 4000,
        # HPCAD Decision B (38794CB9): budget-only remedy 120->600s.
        # Effective deadline = min(now+600, now+cumulative_remaining,
        # soft_deadline); cumulative 1200s/soft 1680s/4000-eval cap unchanged.
        'max_subproblem_wall_seconds': 600,
        'max_cumulative_subproblem_wall_seconds': 1200,
        'internal_soft_deadline_seconds_from_start': 1680,
        'external_wall_seconds': 1800,
        'progress_operator_interval': 50},
    'stage_c_progress': [],
}
EVIDENCE_PATH = out_dir / 'increment16_1427568_consistent_coupled_newton_r3.json'
MANIFEST_PATH = out_dir / 'increment16_1427568_consistent_coupled_newton_r3_manifest.json'
write_lock = __import__('threading').RLock()

PROGRESS_JOURNAL_PATH = out_dir / 'stage_c_progress_journal.jsonl'

def _san(o):
    if isinstance(o, dict):
        return {k: _san(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_san(v) for v in o]
    if isinstance(o, float) and not np.isfinite(o):
        return ('nan' if np.isnan(o) else ('inf' if o > 0 else '-inf'))
    return o

def save():
    # Operation 042-R1 (R42A-03): atomic full-snapshot publication via a
    # temporary sibling + os.replace, so an interrupted write can never
    # destroy the last valid evidence snapshot.
    import os as _os
    with write_lock:
        _payload = json.dumps(_san(out), indent=2, allow_nan=False) + '\n'
        _tmp = EVIDENCE_PATH.with_suffix(EVIDENCE_PATH.suffix + '.tmp')
        _tmp.write_text(_payload, encoding='utf-8')
        _os.replace(str(_tmp), str(EVIDENCE_PATH))

def append_progress(record):
    # Compact append-only progress journal for frequent callbacks instead
    # of rewriting the full Stage A/B snapshot. Errors are recorded in
    # the journal/out rather than silently swallowed (R42A-03).
    try:
        with write_lock:
            with open(PROGRESS_JOURNAL_PATH, 'a', encoding='utf-8') as _f:
                _f.write(json.dumps(_san(record), allow_nan=False) + '\n')
    except Exception as _je:
        out.setdefault('progress_journal_errors', []).append({
            'record_event': str(record.get('event', '?')),
            'error': repr(_je)})

wall_deadline = start_wall + LIM['maximum_wall_seconds']
import threading
def _hard_watchdog(deadline):
    while time.monotonic() < deadline:
        time.sleep(0.5)
    try:
        with write_lock:
            out['status'] = 'FAIL_EXECUTION_LIMIT'; out['execution_limit_which'] = 'WALL_WATCHDOG'
            save()
    except Exception:
        pass
    import os as _os
    _os._exit(3)
threading.Thread(target=_hard_watchdog, args=(wall_deadline,), daemon=True).start()
nodes_p = np.asarray(nids)[pidx]
try:
    # ================= STAGE A: predecessor reproduction (hard gate, F07) =================
    preflight_solves = [0]
    d[pidx] = np.clip(d[pidx], lower, upper); lam[pidx] = donor_lam.copy()
    total_budget = [0]
    r, J, ru, rd, ph = assemble_c(u, d, lam, False)
    du = spla.spsolve(J[:nf, :nf].tocsr(), -ru[free]); preflight_solves[0] += 1
    u.ravel()[free] += du
    r, J, ru, rd, ph = assemble_c(u, d, lam, False)
    K = J[nf:nf + npd, nf:nf + npd].tocsr(); K.sort_indices()
    base = d[pidx].copy(); g0 = rd - lam[pidx]
    ident0 = {'matrix': mh(K), 'base': ahash(base), 'gradient': ahash(g0),
              'lower': ahash(lower), 'upper': ahash(upper)}
    accepted = batch['initial_identities']
    out['preflight'] = {
        'donor_mechanical_residual_inf_after_solve': float(np.max(np.abs(ru[free]))),
        'initial_identities': ident0, 'accepted_identities': accepted,
        'identities_match': ident0 == accepted}
    if out['preflight']['identities_match'] is False:
        raise RuntimeError('FAIL_PREDECESSOR_REPRODUCTION: fixed-quadratic identity mismatch vs accepted batch release')
    if float(np.max(np.abs(ru[free]))) >= THR:
        raise RuntimeError('FAIL_PREDECESSOR_REPRODUCTION: preflight mechanical residual gate')
    x_re, g_re, st_re, tr_re, ws_re = phase_ws_solve(K, base, g0, LIM['maximum_phase_preflight_iterations'], wall_deadline,
                                                     lower, upper, fixed, nodes_p, set(), total_budget)
    out['preflight']['reproduction_status'] = st_re
    out['preflight']['reproduction_iterations'] = len(tr_re)
    out['preflight']['predecessor_expected_iterations'] = 28
    if st_re == 'PHASE_PASS_PENDING_REASSEMBLY':
        d[pidx] = x_re; lam[pidx] = -g_re
        _, _, _, rd_re, ph_re = assemble_c(u, d, lam, False)
        out['preflight']['final_original_projection_inf'] = float(np.max(np.abs(ph_re)))
        out['preflight']['final_stationarity_inf'] = float(np.max(np.abs(rd_re)))
        out['preflight']['phase_pass'] = bool(np.max(np.abs(ph_re)) < THR and np.max(np.abs(rd_re)) < THR)
        if not out['preflight']['phase_pass']:
            raise RuntimeError('FAIL_PREDECESSOR_REPRODUCTION: reassembled predecessor gate')
    else:
        out['preflight']['phase_pass'] = False
        raise RuntimeError('FAIL_PREDECESSOR_REPRODUCTION: ' + st_re)
    # Historical phase result is a preflight test only: reinitialize from the authenticated donor.
    d[pidx] = donor_d_clip.copy(); lam[pidx] = donor_lam.copy()
    r, J, ru, rd, ph = assemble_c(u, d, lam, False)
    du = spla.spsolve(J[:nf, :nf].tocsr(), -ru[free]); preflight_solves[0] += 1
    u.ravel()[free] += du
    out['preflight']['reinitialized_from_donor'] = True
    out['preflight']['donor_mechanical_equilibration_residual_inf'] = float(np.max(np.abs(assemble_c(u, d, lam, False)[2][free])))
    out['preflight']['preflight_solves_used'] = preflight_solves[0]
    save(); print('STAGE_A OK', out['preflight']['reproduction_iterations'], 'iters; donor mech equilibrated', flush=True)

    # ============ STAGE B: consistent history and Jacobian verification (F02) ============
    F0v, Jf, Ru0, Rd0, phi0 = assemble_c(u, d, lam, True)
    Jf = Jf.tocsc()
    js = {}
    block_stats(Jf, 0, nf, 0, nf, 'Kuu', js)
    block_stats(Jf, 0, nf, nf, nf + npd, 'Kud', js)
    block_stats(Jf, nf, nf + npd, 0, nf, 'Kdu', js)
    block_stats(Jf, nf, nf + npd, nf, nf + npd, 'Kdd', js)
    block_stats(Jf, nf, nf + npd, nf + npd, nf + 2 * npd, 'multiplier_identity', js)
    block_stats(Jf, nf + npd, nf + 2 * npd, nf, nf + npd, 'P_d', js)
    block_stats(Jf, nf + npd, nf + 2 * npd, nf + npd, nf + 2 * npd, 'P_lambda', js)
    kv = {'block_stats': js}
    out['jacobian_verification'] = kv
    # F02 demonstration: Kdu assembled with the ALREADY-MAXIMIZED trial floor is suppressed
    hq_t, ht_t = gf._update_h_trial(mod, u, hq0, ht0)
    budget_guard('stageB_trial_assembly')
    assembly_calls[0] += 1
    _, Jtrial, _, _, _ = gf._assemble_monolithic(mod, u, d, lam, lb, hq_t, ht_t, free, pidx, include_kdu=True)
    kv['kdu_suppression_demo'] = {
        'kdu_nnz_H15_floor': int(Jf[nf:nf + npd, 0:nf].nnz),
        'kdu_nnz_trial_history_floor': int(Jtrial[nf:nf + npd, 0:nf].nnz),
        'kdu_not_suppressed_at_H15_floor': bool(Jf[nf:nf + npd, 0:nf].nnz > 0)}
    if not kv['kdu_suppression_demo']['kdu_not_suppressed_at_H15_floor']:
        raise RuntimeError('FAIL_COUPLED_JACOBIAN_VERIFICATION: Kdu still suppressed at H15 floor')
    # Residual equivalence: H15-floor residual == explicit trial-history-floor residual
    budget_guard('stageB_residual_equivalence')
    rC = gf._assemble_monolithic(mod, u, d, lam, lb, hq_t, ht_t, free, pidx, include_kdu=False)[0]
    assembly_calls[0] += 1
    kv['residual_equivalence_H15_floor_vs_explicit_trial'] = float(np.max(np.abs(F0v - rC)))
    kv['residual_equivalence_pass'] = bool(kv['residual_equivalence_H15_floor_vs_explicit_trial'] <= THR)
    if not kv['residual_equivalence_pass']:
        raise RuntimeError('FAIL_COUPLED_JACOBIAN_VERIFICATION: residual equivalence')
    kv['history_branches_at_x0'] = branch_counts(u)
    # Deterministic directional finite-difference verification (G02/G05).
    # No random seeding. Every direction is deterministic and predeclared as either
    # a mandatory compatible direction or a deliberately incompatible negative
    # control. Negative controls must not authenticate the selected Jacobian and
    # never contribute positive coverage.
    x0v = np.concatenate([u.ravel()[free], donor_d_clip, donor_lam])
    base_sig, base_prox = full_sig(u, d, lam)
    # Operation 018 (H04): residual-specific branch signatures. The history part
    # gates only Kdu; the projection part gates only the projection blocks.
    # full_sig concatenates [history bytes (quad gp-by-gp, then tri), projection
    # bytes (npd)] -- split at the projection tail.
    _nhist = len(base_sig) - npd
    base_hist_sig = base_sig[:_nhist]
    base_proj_sig = base_sig[_nhist:]
    zbase = donor_d_clip + donor_lam
    at_lower = (~fixed) & (zbase == lower)
    at_upper = (~fixed) & (zbase == upper)
    def selected_projection_direction(v):
        # The assembler selects the interior Jacobian at exact switches.
        v = v.copy()
        v[at_lower] = np.abs(v[at_lower])
        v[at_upper] = -np.abs(v[at_upper])
        return v
    def unit(v):
        n = float(np.linalg.norm(v))
        return (v / n) if n > 0 else v
    d_seed = np.linspace(-1.0, 1.0, npd)
    lam_seed = np.linspace(1.0, -1.0, npd)
    dirs = []
    # R01/R02: deterministic free-DOF branch-compatible displacement direction and a
    # genuinely branch-crossing negative control, both verified against the actual
    # selected history/volumetric signature instead of assumed from negating uf0.
    mech = gf.build_free_mech_directions(mod, u, hq0, ht0, free)
    kv['free_mech_direction_construction'] = mech
    # Operation 020 (K04): fallback candidates must satisfy BOTH informative
    # assembled Kdu@v AND actual history compatibility at an admissible h
    # (verified against the base history signature). The availability flag is
    # set from the FINALLY selected candidate, not the builder's first choice.
    _fb = gf.branch_and_direction_state(mod, u, hq0, ht0, free, None)
    _base_hist = _fb['signature']
    # Operation 027 (M02/M04): STENCIL-AWARE qualification. A candidate is
    # eligible only if it supports the derivative stencil actually required:
    # a central-compatible endpoint, or two separated (factor>=2) base steps
    # whose same-side endpoints (h and 2h) ALL preserve the base history
    # signature on the targeted factor-two grid. Screening uses branch-state
    # evaluation only (no residual assembly per candidate).
    _C12 = float(gf.C12_0)
    def _exact_coeffs(_cv):
        # Operation 027 closure (R27_QUADRATIC_MARGIN_MODEL): exact
        # piecewise margin coefficients. a_s/b_s are the globally-quadratic
        # strain part; the volumetric part stays piecewise and is handled
        # exactly by interval_branch_clean_piecewise. g1 at t=1 is used ONLY
        # through the branch-subtracted formula, never as a raw difference.
        _du = np.zeros(2 * int(mod['n_tot'])); _du[free] = _cv
        _b0 = gf.branch_and_direction_state(mod, u, hq0, ht0, free, _cv)
        _b1 = gf.branch_and_direction_state(
            mod, (u.ravel() + _du).reshape(u.shape), hq0, ht0, free, _cv)
        _a_s, _b_s = cdv.exact_margin_coefficients(
            np.asarray(_b0['margin'], dtype=float),
            np.asarray(_b0.get('dpsi'), dtype=float),
            np.asarray(_b1.get('dpsi'), dtype=float),
            np.asarray(_b0['tr'], dtype=float),
            np.asarray(_b0.get('dtr'), dtype=float), _C12)
        return (_a_s, _b_s, np.asarray(_b0['margin'], dtype=float),
                np.asarray(_b0['tr'], dtype=float),
                np.asarray(_b0.get('dtr'), dtype=float),
                np.asarray(_b0['hist_active'], dtype=bool))
    def _stencil_info(_cv):
        _du = np.zeros(2 * int(mod['n_tot'])); _du[free] = _cv
        _m0 = np.asarray(gf.branch_and_direction_state(mod, u, hq0, ht0, free, None)['margin'], dtype=float)
        _a_s, _b_s, _m0c, _r, _q, _act0 = _exact_coeffs(_cv)
        _m0 = _m0c
        _cache = {}
        def _compat(_t):
            if _t not in _cache:
                _st = gf.branch_and_direction_state(
                    mod, (u.ravel() + _t * _du).reshape(u.shape), hq0, ht0, free, None)
                _cache[_t] = bool(_st['signature'] == _base_hist)
            return _cache[_t]
        _plus_raw, _minus_raw = cdv.stencil_compatible_steps(_compat)
        _central_raw = tuple(h for h in cdv.TARGETED_H_GRID
                             if _compat(h) and _compat(-h))
        # Operation 027 closure: drop any base step whose same-side segment
        # contains an interior history switch under the EXACT piecewise
        # margin (volumetric transitions split the interval; endpoint
        # signature checks remain mandatory and authoritative).
        def _clean(t_lo, t_hi):
            return cdv.interval_branch_clean_piecewise(
                _m0, _a_s, _b_s, _r, _q, _C12, t_lo, t_hi)
        _plus = [h for h in _plus_raw if _clean(0.0, 2.0 * h)]
        _minus = [h for h in _minus_raw if _clean(-2.0 * h, 0.0)]
        _central = tuple(h for h in _central_raw if _clean(-h, h))
        _lim = float(np.min(np.abs(_m0))) if np.size(_m0) else 0.0
        return _plus, _minus, _central, (_plus_raw, _minus_raw, _central_raw), _lim
    _mech_candidates = []
    if mech['compatible'] is not None:
        _mech_candidates.append(('builder_compatible', unit(np.asarray(mech['compatible'], dtype=float))))
    _mech_candidates.append(('neg_psi_grad_full', unit(-_fb['grad_psi_free'])))
    _mech_candidates.append(('neg_tr_grad_full', unit(-_fb['grad_tr_free'])))
    _mech_tried = []
    _mech_eligible = []
    _n_cand = [0]  # Operation 027 closure: ONE exact global counter.
    # Operation 029 (R28_CANDIDATE_FAMILY_STARVATION): explicit family
    # budgets allocated BEFORE screening so a failed earlier family can
    # never starve later distributed families (op027 measured: 509
    # localized consumed the cap; ZERO combinations evaluated).
    _FAM_BUDGET = {'seed': 3, 'localized': 128, 'combination': 128,
                   'margin': 128, 'reserve': 125}
    _fam_used = {k: 0 for k in _FAM_BUDGET}
    def _consider(_cid, _cv, _family='seed'):
        if _n_cand[0] >= 512 or _fam_used[_family] >= _FAM_BUDGET[_family]:
            return False
        _n_cand[0] += 1
        _fam_used[_family] += 1
        if _cv is None or not np.any(np.abs(_cv) > 0.0):
            _mech_tried.append({'id': _cid, 'family': _family, 'kdu_product_max': 0.0,
                                'eligible': False, 'rejection_reason': 'zero_direction'})
            return True
        _kdu = Jf[nf:nf + npd, 0:nf] @ _cv
        _kmax = float(np.max(np.abs(_kdu))) if npd else 0.0
        if not (_kmax > 1e-9):
            _mech_tried.append({'id': _cid, 'family': _family, 'kdu_product_max': _kmax,
                                'eligible': False, 'rejection_reason': 'uninformative'})
            return True
        _plus, _minus, _central, _raw, _lim_margin = _stencil_info(_cv)
        _q = cdv.qualify_mechanical_candidate(_kmax, _plus, _minus, _central)
        _rej = None if _q['eligible'] else (
            'no_separated_stencil_pair' if (_plus or _minus or _central)
            else 'no_compatible_stencil_step')
        _mech_tried.append({'id': _cid, 'family': _family, 'kdu_product_max': _kmax,
                            'eligible': bool(_q['eligible']), 'route': _q['route'],
                            'base_steps': list(_q['base_steps']),
                            'plus_steps': list(_plus), 'minus_steps': list(_minus),
                            'central_steps': list(_central),
                            'raw_plus_steps': list(_raw[0]), 'raw_minus_steps': list(_raw[1]),
                            'raw_central_steps': list(_raw[2]),
                            'support_count': int(np.count_nonzero(np.abs(_cv) > 0.0)),
                            'limiting_margin_min_abs': _lim_margin,
                            'direction_norm': float(np.linalg.norm(_cv)),
                            'rejection_reason': _rej,
                            'interval_width': float(_q['interval_width'])})
        if _q['eligible']:
            _mech_eligible.append({'id': _cid, 'vector': _cv,
                                   'kdu_product_max': _kmax,
                                   'route': _q['route'],
                                   'base_steps': tuple(_q['base_steps']),
                                   'interval_width': float(_q['interval_width'])})
        return True
    # Sparse Kdu column strengths (R28_NONINFORMATIVE_BUDGET_CONSUMPTION):
    # max |Kdu[:, free_pos]| per free DOF from the assembled sparse block,
    # no per-unit-vector matvecs.
    _Kdu_blk = Jf[nf:nf + npd, 0:nf]
    # R29 correction: REDUCED column positions + ABSOLUTE magnitudes via the
    # shared production helper (cdv.kdu_column_strengths). _Kdu_blk columns
    # are already reduced free-DOF coordinates; free[_pos] is only the
    # external global DOF identifier.
    try:
        from scipy import sparse as _sp
        _Kdu_mat = _Kdu_blk.tocsc() if _sp.issparse(_Kdu_blk) else _sp.csc_matrix(np.asarray(_Kdu_blk))
        _colstr = cdv.kdu_column_strengths(_Kdu_mat)
    except Exception:
        _colstr = np.zeros(len(free))
    _strength = sorted(((float(_colstr[_p]), _p) for _p in range(len(free))
                        if np.isfinite(_colstr[_p])),
                       key=lambda t: (-t[0], t[1]))
    _informative = [(s, p) for (s, p) in _strength if s > 1e-9]
    # R29_MEASURED_DOF_PRIORITY: explicitly include measured informative
    # DOFs 7071/11077 (global ids) at the head of the localized ranking.
    _measured_pos = []
    for _mid in (7071, 11077):
        _hit = np.nonzero(np.asarray(free) == _mid)[0]
        if _hit.size and float(_colstr[int(_hit[0])]) > 1e-9:
            _measured_pos.append((float(_colstr[int(_hit[0])]), int(_hit[0])))
    _seen_pos = set(p for (_s, p) in _measured_pos)
    _informative = _measured_pos + [(s, p) for (s, p) in _informative if p not in _seen_pos]
    _informative = _informative[:64]
    # R29_RESERVE_REPEATS_LOCALIZED: normalized-direction identity set for
    # duplicate suppression across families (reserve must be distinct).
    _seen_dirs = set()
    def _dir_key(_cv):
        return hashlib.sha256(np.asarray(_cv, dtype='<f8').tobytes()).hexdigest()
    _consider_orig = _consider
    def _consider(_cid, _cv, _family='seed'):
        if _cv is not None and np.any(np.abs(_cv) > 0.0):
            _k = _dir_key(unit(np.asarray(_cv, dtype=float)))
            if _k in _seen_dirs:
                _mech_tried.append({'id': _cid, 'family': _family, 'kdu_product_max': 0.0,
                                    'eligible': False, 'rejection_reason': 'duplicate_direction'})
                return True
            _seen_dirs.add(_k)
        return _consider_orig(_cid, _cv, _family)
    for _cid, _cv in _mech_candidates:
        _consider(_cid, _cv, 'seed')
    if not _mech_eligible:
        # Localized family: strongest informative columns first, both signs.
        for _s, _pos in _informative:
            for _sgn in (1.0, -1.0):
                _ek = np.zeros(len(free)); _ek[_pos] = _sgn
                if not _consider('localized_dof_%d_%s' % (int(free[_pos]),
                            'plus' if _sgn > 0 else 'minus'), _ek, 'localized'):
                    break
            if _mech_eligible or _fam_used['localized'] >= _FAM_BUDGET['localized']:
                break
    if not _mech_eligible and _informative:
        # Combination family: deterministic signed/mixed/weighted combos of
        # informative DOFs (both signs, mixed signs, unequal weights).
        _top = [p for (_s, p) in _informative[:16]]
        _combo_specs = []
        for _w in (2, 3, 4, 8, 16):
            if len(_top) >= _w:
                _combo_specs.append(('combo_top%d_plus' % _w,
                                     [(p, 1.0) for p in _top[:_w]]))
                _combo_specs.append(('combo_top%d_minus' % _w,
                                     [(p, -1.0) for p in _top[:_w]]))
                _combo_specs.append(('combo_top%d_mixed' % _w,
                                     [(p, (1.0 if i % 2 == 0 else -1.0))
                                      for i, p in enumerate(_top[:_w])]))
                _combo_specs.append(('combo_top%d_weighted' % _w,
                                     [(p, (1.0 / (1.0 + i)))
                                      for i, p in enumerate(_top[:_w])]))
        for _cid2, _spec in _combo_specs:
            _cv = np.zeros(len(free))
            for _pos, _wgt in _spec:
                _cv[_pos] = _wgt
            _cv = unit(_cv)
            if not _consider(_cid2, _cv, 'combination'):
                break
            if _mech_eligible:
                break
    if not _mech_eligible:
        # Margin-aware family: distribute the perturbation over the
        # informative support (equal weights) and over ALL free DOFs weighted
        # by column strength, avoiding single-DOF strain concentrations at
        # low-margin integration points. Screening remains exact.
        _support = np.zeros(len(free))
        for _s, _pos in _informative:
            _support[_pos] = 1.0
        if np.any(_support):
            _consider('margin_informative_support', unit(_support), 'margin')
        _wfull = np.zeros(len(free))
        for _s, _pos in _strength:
            if _s > 0:
                _wfull[_pos] = _s
        if np.any(_wfull) and not _mech_eligible:
            _consider('margin_strength_weighted', unit(_wfull), 'margin')
        if np.any(_wfull) and not _mech_eligible:
            _consider('margin_strength_weighted_neg', unit(-_wfull), 'margin')
        if not _mech_eligible:
            # R29_MARGIN_AWARE_CONSTRUCTION: genuinely margin-informed
            # direction (strength down-weighted by directional history
            # sensitivity relative to the margin scale; shared helper).
            _bdir_m = gf.branch_and_direction_state(mod, u, hq0, ht0, free, None)
            _str_full = np.zeros(len(free))
            for _s2, _p2 in _strength:
                _str_full[_p2] = _s2
            _mv = cdv.margin_aware_direction(
                np.asarray(_fb.get('grad_psi_free'), dtype=float),
                np.asarray(_bdir_m['margin'], dtype=float), _str_full, free)
            if np.any(np.abs(_mv) > 0.0):
                _consider('margin_aware_suppressed', unit(np.asarray(_mv, dtype=float)), 'margin')
    if not _mech_eligible:
        # Reserve family (R29R): previously UNEVALUATED informative columns
        # beyond the localized subset (dedup additionally guards identity).
        _loc_positions = set(p for (_s, p) in _informative[:64])
        _reserve_cols = [(s, p) for (s, p) in _strength
                         if s > 1e-9 and p not in _loc_positions][:64]
        for _s, _pos in _reserve_cols:
            for _sgn in (1.0, -1.0):
                _ek = np.zeros(len(free)); _ek[_pos] = _sgn
                if not _consider('reserve_dof_%d_%s' % (int(free[_pos]),
                            'plus' if _sgn > 0 else 'minus'), _ek, 'reserve'):
                    break
            if _mech_eligible or _n_cand[0] >= 512:
                break
    kv['free_mech_candidates_screened'] = int(_n_cand[0])
    kv['free_mech_family_counts'] = {k: int(v) for k, v in _fam_used.items()}
    kv['free_mech_informative_columns'] = int(len(_informative))
    _mech_selected = None
    if _mech_eligible:
        # Operation 027 (M04): shared deterministic ranking (central first,
        # widest interval, strongest informative product).
        _ranked = cdv.rank_mechanical_candidates(_mech_eligible)
        _best = _ranked[0]
        _mech_selected = (_best['id'], _best['vector'], float(_best['kdu_product_max']))
        kv['free_mech_selected_route'] = _best['route']
        kv['free_mech_selected_base_steps'] = list(_best['base_steps'])
    kv['free_mech_direction_available'] = bool(_mech_selected is not None)
    kv['free_mech_candidate_trials'] = _mech_tried
    kv['free_mech_kdu_product_max'] = float(_mech_selected[2]) if _mech_selected else 0.0
    kv['free_mech_kdu_informative'] = bool(_mech_selected is not None)
    if _mech_selected is not None:
        dirs.append({'id': 'u_free_branch_compatible', 'col_block': 'col_u', 'role': 'mandatory',
                     'vector': np.concatenate([_mech_selected[1], np.zeros(2 * npd)])})
    # If still none: explicitly recorded; the fail-closed aggregate cannot pass
    # on Kuu/Kdu coverage (no silent substitution).
    if mech['negative_control'] is not None and mech.get('negative_control_crosses'):
        kv['genuine_negative_control_available'] = True
        dirs.append({'id': 'u_switch_crossing_negative_control', 'col_block': 'col_u', 'role': 'negative_control',
                     'vector': np.concatenate([unit(np.asarray(mech['negative_control'], dtype=float)), np.zeros(2 * npd)])})
    else:
        kv['genuine_negative_control_available'] = False
    # Margin-aware projection directions (operations 015->016 F04): support, signs and
    # admissible steps are derived from the ACTUAL z=d+lambda distances to the bounds
    # (cdv.build_projection_direction), so a normalized perturbation at the registered
    # steps stays on the selected branch componentwise. The d-block derivative P_d is
    # nonzero only on bound rows (strict lower / strict upper / fixed) and P_lambda only
    # on interior rows; exact-switch rows are excluded from smooth central tests.
    # Empty / uninformative subsets are recorded explicitly and never made mandatory.
    proj_branch = cdv.projection_classify(zbase, lower, upper, fixed, exact_tol=0.0)
    # Operation 019 (J06): bounded fallback across the registered admissible h
    # values -- try h_target 1e-3, then 1e-4, 1e-5, 1e-6 before declaring the
    # subset unavailable. Actual signature verification downstream is unchanged.
    def _build_proj_with_fallback(comp):
        for _ht in (1e-3, 1e-4, 1e-5, 1e-6):
            _d, _h, _s = cdv.build_projection_direction(
                proj_branch, zbase, lower, upper, fixed, comp, h_target=_ht)
            if _d is not None:
                return _d, _h, _s, _ht
        return None, 0.0, np.zeros(len(zbase), dtype=bool), None
    _pd_dir, _pd_h, _pd_sup, _pd_ht = _build_proj_with_fallback('d')
    _pl_dir, _pl_h, _pl_sup, _pl_ht = _build_proj_with_fallback('lam')
    # Operation 025 (R25_LAMBDA): when the strict-interior constructor yields
    # nothing (the recovered-run failure), fall back to the SELECTED-branch
    # multiplier direction (exact switches inward, strict interior toward
    # larger margin). Publish the actual branch distribution as evidence.
    kv['projection_branch_counts'] = {
        'strict_interior': int(np.sum(proj_branch == 0)),
        'strict_lower': int(np.sum(proj_branch == 1)),
        'strict_upper': int(np.sum(proj_branch == 2)),
        'fixed': int(np.sum(proj_branch == 3)),
        'exact_lower': int(np.sum(proj_branch == 4)),
        'exact_upper': int(np.sum(proj_branch == 5))}
    if _pl_dir is None:
        _sel_dir, _sel_sup, _sel_signs = cdv.build_selected_multiplier_direction(
            proj_branch, zbase, lower, upper, fixed, h_target=1e-6)
        kv['selected_multiplier_direction'] = {
            'available': bool(_sel_dir is not None),
            'support_count': int(np.sum(_sel_sup)) if _sel_dir is not None else 0}
        if _sel_dir is not None:
            _pl_dir, _pl_sup, _pl_ht = _sel_dir, _sel_sup, 1e-6
    # Smooth identity/zero fallback: if STILL nothing projection-sensitive is
    # attainable, register a pure multiplier direction over selected-free rows
    # for row_d:col_lam + dRu_dlambda ONLY (never credits P_lambda: its
    # relevant-branch flag stays False on bound rows by construction of the
    # per-block relevance check in the FD loop... verified by actual
    # endpoint signatures downstream).
    if _pl_dir is None:
        _free_sel = (proj_branch == 0) | (proj_branch == 4) | (proj_branch == 5)
        if np.any(_free_sel):
            _pure = np.where(_free_sel, 1.0, 0.0)
            _pure = _pure / float(np.linalg.norm(_pure))
            dirs.append({'id': 'lam_pure_identity_direction', 'col_block': 'col_lam',
                         'role': 'mandatory',
                         'vector': np.concatenate([np.zeros(nf + npd), _pure])})
            kv['selected_multiplier_direction'] = {
                'available': True, 'support_count': int(np.sum(_free_sel)),
                'pure_identity_fallback': True}
    kv['projection_direction_construction'] = {
        'd_bound': {'available': bool(_pd_dir is not None),
                    'support_count': int(np.sum(_pd_sup)) if _pd_dir is not None else 0,
                    'admissible_step_base': float(_pd_h), 'h_target_used': _pd_ht},
        'lam_interior': {'available': bool(_pl_dir is not None),
                         'support_count': int(np.sum(_pl_sup)) if _pl_dir is not None else 0,
                         'admissible_step_base': float(_pl_h), 'h_target_used': _pl_ht}}
    if _pd_dir is not None:
        dirs.append({'id': 'd_bound_direction', 'col_block': 'col_d', 'role': 'mandatory',
                     'vector': np.concatenate([np.zeros(nf), _pd_dir, np.zeros(npd)])})
    if _pl_dir is not None:
        dirs.append({'id': 'lam_interior_direction', 'col_block': 'col_lam', 'role': 'mandatory',
                     'vector': np.concatenate([np.zeros(nf + npd), _pl_dir])})
    dphase = np.where(fixed, 0.0, 1.0)
    if np.any(dphase):
        dirs.append({'id': 'phase_unit_free_direction', 'col_block': 'col_d', 'role': 'mandatory',
                     'vector': np.concatenate([np.zeros(nf), unit(dphase), np.zeros(npd)])})
    # Operation 017 (G05): explicit projection crossing negative control (in addition
    # to the genuine history crossing control above). A positive damage direction
    # supported ONLY on strict-lower rows pushes z across the lower bound into the
    # interior at sufficiently large h: verified by actually classifying the
    # perturbed projection branches. Evaluated per sampled interval downstream;
    # crossing samples never authenticate and never contribute coverage.
    _sl = (proj_branch == 1)
    kv['projection_negative_control_available'] = bool(np.any(_sl))
    if np.any(_sl):
        _pc = np.where(_sl, 1.0, 0.0)
        _pc = _pc / float(np.linalg.norm(_pc))
        _crosses = False
        for _hv in (1e-2, 1e-3):
            _up, _dp2, _lp2 = state_from(x0v + _hv * np.concatenate([np.zeros(nf), _pc, np.zeros(npd)]))
            _bs, _ = full_sig(_up, _dp2, _lp2)
            if _bs != base_sig:
                _crosses = True
                break
        kv['projection_negative_control_crosses'] = bool(_crosses)
        if _crosses:
            dirs.append({'id': 'd_projection_crossing_negative_control', 'col_block': 'col_d',
                         'role': 'negative_control',
                         'vector': np.concatenate([np.zeros(nf), _pc, np.zeros(npd)])})
    ROWS = {'row_u': (0, nf), 'row_d': (nf, nf + npd), 'row_lam': (nf + npd, nf + 2 * npd)}
    COLBLK = {'col_u': (0, nf), 'col_d': (nf, nf + npd), 'col_lam': (nf + npd, nf + 2 * npd)}
    RES_SCALE = 1e-3
    kv_fd_pass = True
    coverage = {}
    for dr in dirs:
        dv = dr['vector']
        c0, c1 = COLBLK[dr['col_block']]
        per_h = []
        # projection branch classification at x0 for this direction (used for row_lam)
        z0 = x0v[nf:nf + npd] + x0v[nf + npd:nf + 2 * npd]
        proj_branch = cdv.projection_classify(z0, lower, upper, fixed, exact_tol=0.0)
        # Operation 019 (J01): delta_d/delta_lam are ALWAYS defined (zero outside
        # their block). Operation 018 left them undefined for col_u, so a mechanical
        # one-sided row_lam comparison raised NameError (or reused stale values).
        # For col_u the projection derivative w.r.t. u is the structural zero.
        delta_d = dv[nf:nf + npd].copy()
        delta_lam = dv[nf + npd:nf + 2 * npd].copy()
        if dr['col_block'] == 'col_d':
            analytic_proj = cdv.projection_directional_derivative(proj_branch, delta_d, delta_lam, 'd')
        elif dr['col_block'] == 'col_lam':
            analytic_proj = cdv.projection_directional_derivative(proj_branch, delta_d, delta_lam, 'lam')
        else:
            analytic_proj = np.zeros(npd)
        # Operation 027 closure (R27_ASSEMBLY_EFFICIENCY): the enlarged
        # targeted grid applies ONLY to the mechanical (Kdu-targeted)
        # direction; resolved blocks keep the operation-025 sampling path.
        # Out-of-range diagnostics are retained on the mechanical path only.
        if dr['col_block'] == 'col_u':
            _h_grid = (1e-2,) + cdv.TARGETED_H_GRID[::-1] + (1e-7, 1e-8)
            _sel_steps = set()
            if dr['id'] == 'u_free_branch_compatible':
                _sel_steps = set(float(s) for s in kv.get('free_mech_selected_base_steps', []))
            # Op030 correction (R30-03 comment): nf == len(free) by
            # definition; dv[:nf] is ALREADY the reduced-space mechanical
            # block. Applying global `free` indices to it (dv[0:nf][free])
            # double-restricts and indexes out of bounds (global id 23484
            # in a length-23484 reduced vector). Pass the reduced block
            # directly; _exact_coeffs performs the single reduced->global
            # expansion (_du[free] = _cv).
            _mech_coeffs = _exact_coeffs(dv[0:len(free)]) if dr['id'] == 'u_free_branch_compatible' else None
        else:
            _h_grid = (1e-2, 1e-3, 1e-4, 1e-5, 1e-6, 1e-7, 1e-8)
            _sel_steps = set()
            _mech_coeffs = None
        _res_cache = {}
        def _assemble_cached(_u, _d, _l):
            _key = (hashlib.sha256(np.asarray(_u, dtype='<f8').tobytes()).hexdigest(),
                    hashlib.sha256(np.asarray(_d, dtype='<f8').tobytes()).hexdigest(),
                    hashlib.sha256(np.asarray(_l, dtype='<f8').tobytes()).hexdigest())
            if _key not in _res_cache:
                _res_cache[_key] = assemble_c(_u, _d, _l, False)[0]
            return _res_cache[_key]
        for h in _h_grid:
            up_, dp_, lp_ = state_from(x0v + h * dv)
            um_, dm_, lm_ = state_from(x0v - h * dv)
            plus_sig, plus_prox = full_sig(up_, dp_, lp_)
            minus_sig, minus_prox = full_sig(um_, dm_, lm_)
            # Operation 018 (H04): residual-specific endpoint compatibility --
            # history part gates Kdu only; projection part gates projection blocks.
            plus_hist_ok = bool(plus_sig[:_nhist] == base_hist_sig)
            minus_hist_ok = bool(minus_sig[:_nhist] == base_hist_sig)
            plus_proj_ok = bool(plus_sig[_nhist:] == base_proj_sig)
            minus_proj_ok = bool(minus_sig[_nhist:] == base_proj_sig)
            plus_compatible = bool(plus_sig == base_sig)
            minus_compatible = bool(minus_sig == base_sig)
            # Operation 018 (H01/H03): evaluate BOTH one-sided intervals explicitly
            # so a crossing orientation is retained as tested evidence even when
            # the opposite interval is compatible. Global classification still
            # drives the recorded FD interval; per-block relevance below uses the
            # endpoint-specific flags.
            interval_class = cdv.classify_fd_interval(plus_compatible, minus_compatible)
            crossing_secant = bool(interval_class == 'crossing_secant')
            stable = bool(interval_class == 'central')
            one_sided = bool(interval_class in ('one_sided_plus', 'one_sided_minus'))
            # Operation 020 (K02): Fp/Fm evaluated ONCE per h and reused; each
            # residual block selects its own quotient from ITS relevant endpoint
            # compatibility only (smooth blocks are central even when history
            # AND projection both cross at the endpoints).
            Fp = _assemble_cached(up_, dp_, lp_)
            Fm = _assemble_cached(um_, dm_, lm_)
            # Operation 025 (R25_KDU): second same-side endpoints for the
            # history-dependent Kdu block, each authenticated against the
            # selected history branch before use. Only evaluated when the
            # corresponding first endpoint is history-compatible.
            Fp2 = Fm2 = None
            _ep2p = {'first_distance': float(h), 'second_distance': float(2.0 * h),
                     'first_compatible': bool(plus_hist_ok),
                     'second_evaluated': False, 'second_compatible': False,
                     'second_rejection_reason': 'first_endpoint_incompatible'}
            _ep2m = {'first_distance': float(-h), 'second_distance': float(-2.0 * h),
                     'first_compatible': bool(minus_hist_ok),
                     'second_evaluated': False, 'second_compatible': False,
                     'second_rejection_reason': 'first_endpoint_incompatible'}
            if plus_hist_ok and dr['col_block'] == 'col_u':
                up2_, dp2_, lp2_ = state_from(x0v + 2.0 * h * dv)
                s2p, _ = full_sig(up2_, dp2_, lp2_)
                _ep2p['second_evaluated'] = True
                _ep2p['base_history_sha256'] = hashlib.sha256(base_hist_sig).hexdigest()
                _ep2p['first_history_sha256'] = hashlib.sha256(plus_sig[:_nhist]).hexdigest()
                _ep2p['second_history_sha256'] = hashlib.sha256(s2p[:_nhist]).hexdigest()
                _ep2p['second_projection_sha256'] = hashlib.sha256(s2p[_nhist:]).hexdigest()
                if s2p[:_nhist] == base_hist_sig:
                    Fp2 = _assemble_cached(up2_, dp2_, lp2_)
                    _ep2p['second_compatible'] = True
                    _ep2p['second_rejection_reason'] = None
                else:
                    _ep2p['second_rejection_reason'] = 'second_endpoint_history_incompatible'
            elif dr['col_block'] != 'col_u':
                _ep2p['second_rejection_reason'] = 'not_mechanical_direction'
                _ep2m['second_rejection_reason'] = 'not_mechanical_direction'
            if minus_hist_ok and dr['col_block'] == 'col_u':
                um2_, dm2_, lm2_ = state_from(x0v - 2.0 * h * dv)
                s2m, _ = full_sig(um2_, dm2_, lm2_)
                _ep2m['second_evaluated'] = True
                _ep2m['base_history_sha256'] = hashlib.sha256(base_hist_sig).hexdigest()
                _ep2m['first_history_sha256'] = hashlib.sha256(minus_sig[:_nhist]).hexdigest()
                _ep2m['second_history_sha256'] = hashlib.sha256(s2m[:_nhist]).hexdigest()
                _ep2m['second_projection_sha256'] = hashlib.sha256(s2m[_nhist:]).hexdigest()
                if s2m[:_nhist] == base_hist_sig:
                    Fm2 = _assemble_cached(um2_, dm2_, lm2_)
                    _ep2m['second_compatible'] = True
                    _ep2m['second_rejection_reason'] = None
                else:
                    _ep2m['second_rejection_reason'] = 'second_endpoint_history_incompatible'
            row = {'h': h, 'branch_stable': stable, 'one_sided': one_sided,
                   'plus_matches_selected_branches': plus_compatible,
                   'minus_matches_selected_branches': minus_compatible,
                   'plus_hist_ok': plus_hist_ok, 'minus_hist_ok': minus_hist_ok,
                   'plus_proj_ok': plus_proj_ok, 'minus_proj_ok': minus_proj_ok,
                   'positive_interval_crosses': bool(plus_compatible is False),
                   'negative_interval_crosses': bool(minus_compatible is False),
                   'crossing_secant': crossing_secant,
                   'orientation': ('negative' if interval_class == 'one_sided_minus'
                                   else ('positive' if interval_class == 'one_sided_plus' else 'central')),
                   'classification': interval_class,
                   'base_signature_sha256': hashlib.sha256(base_sig).hexdigest(),
                   'plus_signature_sha256': hashlib.sha256(plus_sig).hexdigest(),
                   'minus_signature_sha256': hashlib.sha256(minus_sig).hexdigest(),
                   'proximity_only_mismatch': bool(plus_compatible and (plus_prox != base_prox or minus_prox != base_prox))}
            errs = {}
            for rname, (r0, re) in ROWS.items():
                rv = Jf[r0:re, c0:c1] @ dv[c0:c1]
                # Operation 021 (L03): per-block quotient selection via the
                # SHARED helper (identical to the synthetic fixture path).
                FD_b, _bcls = cdv.select_block_quotient(
                    Fp[r0:re], Fm[r0:re], F0v[r0:re], h, (rname, dr['col_block']),
                    plus_hist_ok, plus_proj_ok, minus_hist_ok, minus_proj_ok,
                    Fp2_blk=(Fp2[r0:re] if Fp2 is not None else None),
                    Fm2_blk=(Fm2[r0:re] if Fm2 is not None else None))
                fe = FD_b - rv
                amax = float(np.max(np.abs(rv))) if len(rv) else 0.0
                rel = float(np.max(np.abs(fe))) / max(amax, 1e-300)
                absm = float(np.max(np.abs(fe)))
                gate, well = cdv.block_gate_pass(rel, absm, amax, res_scale=RES_SCALE)
                # Operation 027 (M05): diagnostic first-order quotient alongside
                # the selected stencil (demonstrates O(h) removal; never gated).
                _fo_err = None
                if _bcls in ('one_sided_plus_2nd', 'one_sided_minus_2nd'):
                    if _bcls == 'one_sided_plus_2nd':
                        _fo = (Fp[r0:re] - F0v[r0:re]) / h
                    else:
                        _fo = (F0v[r0:re] - Fm[r0:re]) / h
                    _fo_err = float(np.max(np.abs(_fo - rv))) if len(rv) else 0.0
                rel_ok = bool(_bcls != 'crossing_secant')
                analytic_errors = None
                # H01/J01/K02: orientation-correct analytic projection comparison
                # for the block's OWN selected quotient orientation.
                if (rname == 'row_lam') and _bcls in ('one_sided_plus', 'one_sided_minus'):
                    if dr['col_block'] == 'col_u':
                        expected = np.zeros(npd)
                    elif _bcls == 'one_sided_plus':
                        expected = analytic_proj
                    else:
                        expected = cdv.negative_side_projection_expected(
                            proj_branch, delta_d, delta_lam,
                            'd' if dr['col_block'] == 'col_d' else 'lam')
                    fe_an = FD_b - expected
                    rel_an = float(np.max(np.abs(fe_an))) / max(float(np.max(np.abs(expected))) if len(expected) else 0.0, 1e-300)
                    abs_an = float(np.max(np.abs(fe_an)))
                    gate_an, _well_an = cdv.block_gate_pass(rel_an, abs_an,
                                                            float(np.max(np.abs(expected))) if len(expected) else 0.0,
                                                            res_scale=RES_SCALE)
                    analytic_errors = {'rel_err': rel_an, 'abs_err': abs_an}
                    gate = bool(gate and gate_an)
                gate = bool(gate and np.isfinite(rel) and np.isfinite(absm))
                errs[rname] = {'rel_err': rel, 'abs_err': absm, 'well_resolved': well,
                                'relevant_branch_ok': rel_ok,
                                'first_order_abs_err_diagnostic': _fo_err,
                                'block_classification': _bcls,
                                'analytic_product_max': amax,
                                'fd_block_max': float(np.max(np.abs(FD_b))) if (re - r0) else 0.0,
                                'selected_jacobian_product_sha256': hashlib.sha256(np.asarray(rv, dtype='<f8').tobytes()).hexdigest(),
                                'selected_jacobian_product_min': float(np.min(rv)) if len(rv) else 0.0,
                                'selected_jacobian_product_max': float(np.max(rv)) if len(rv) else 0.0,
                                'selected_jacobian_product_sample': np.asarray(rv[:8], dtype=float).tolist(),
                                'analytic_projection_errors': analytic_errors,
                                'gate_pass': gate,
                                'fd_vs_analytic': (one_sided and rname == 'row_lam')}
            row['block_errors'] = errs
            # Operation 027 closure (R27_INTERVAL_CREDIT): per-sample
            # authenticated-interval qualification for the mechanical
            # direction. Only samples inside the authenticated stencil
            # interval (exact piecewise margin, endpoint signatures agree)
            # may receive positive Kdu coverage (enforced in the shared
            # accepted-sample rule). Non-mechanical rows carry None.
            _iq = None
            if _mech_coeffs is not None:
                _a_s2, _b_s2, _m02, _r2, _q2, _act02 = _mech_coeffs
                def _clean2(t_lo, t_hi):
                    return cdv.interval_branch_clean_piecewise(
                        _m02, _a_s2, _b_s2, _r2, _q2, _C12, t_lo, t_hi)
                _iq_plus = bool(_ep2p['second_compatible'] and _clean2(0.0, 2.0 * h))
                _iq_minus = bool(_ep2m['second_compatible'] and _clean2(-2.0 * h, 0.0))
                _iq_central = bool(plus_compatible and minus_compatible and _clean2(-h, h))
                # A sample is interval-qualified only for the orientation
                # its own endpoints actually use (central / +2nd / -2nd).
                _bcls_map = {rn: ev.get('block_classification') for rn, ev in errs.items()}
                _kdu_cls = _bcls_map.get('row_d')
                # Final reconciliation: NO orientation OR-fallback. The
                # qualification matches the row's own credited orientation;
                # first-order/crossing classifications never qualify.
                if _kdu_cls == 'one_sided_plus_2nd':
                    _iq = _iq_plus
                elif _kdu_cls == 'one_sided_minus_2nd':
                    _iq = _iq_minus
                elif _kdu_cls == 'central':
                    _iq = _iq_central
                else:
                    _iq = False
                _ep2p['interval_clean'] = _iq_plus
                _ep2m['interval_clean'] = _iq_minus
            # Operation 027 (R26_ENDPOINT_PROVENANCE): explicit signed
            # first/second endpoint authentication per sampled h.
            row['endpoint_provenance'] = {'plus': _ep2p, 'minus': _ep2m,
                                          'interval_qualified': _iq,
                                          'selected_base_steps': sorted(_sel_steps)}
            # Qualification closure: explicit targeted-block marker so the
            # shared interval gate scopes to row_d:col_u only (R27R scope).
            row['target_block'] = 'row_d:' + dr['col_block']
            # Operation 019 (J02): row-level gate_pass is DIAGNOSTIC ONLY (all
            # blocks). Acceptance/coverage are per-block via the shared
            # accepted-sample rule below, so smooth blocks credit independently
            # even when an unrelated nonsmooth block crosses in the same row.
            row['gate_pass'] = bool((not crossing_secant)
                                    and all(v['gate_pass'] and v.get('relevant_branch_ok', True)
                                            for v in errs.values()))
            per_h.append(row)
        # Operation 018 (H02/H05/H06): direction acceptance and coverage come from
        # the SHARED accepted-sample rule -- central passes, or same-orientation
        # one-sided pairs -- never from arbitrary passing samples. Negative
        # controls are evaluated per sampled interval: a compatible small-h
        # interval on a control direction is NOT an authenticated crossing and
        # does not fail the gate; only credited crossing intervals would (the
        # shared aggregate structurally excludes them and reports this).
        _accepted = cdv.accepted_samples_for_direction(per_h)
        stable_pass = any(r.get('classification') == 'central' for r in _accepted)
        one_sided_pass = any(r.get('classification') in ('one_sided_plus', 'one_sided_minus') for r in _accepted)
        dr['h_study'] = per_h
        dr['accepted_samples'] = [{'h': r['h'], 'classification': r['classification']} for r in _accepted]
        dr['pass_some_h_in_1e_6_to_1e_3'] = bool(_accepted)
        if dr['role'] == 'negative_control':
            # H03: retain the actual crossing intervals as evidence; they are
            # excluded from positive coverage by construction (controls never
            # contribute coverage) and do NOT fail the aggregate merely because
            # a compatible interval exists elsewhere on the same direction.
            _cross = [(r['h'], r['classification']) for r in per_h
                      if r.get('positive_interval_crosses') or r.get('negative_interval_crosses')]
            kv.setdefault('negative_control_crossing_evidence', {})[dr['id']] = _cross
            continue
        kv_fd_pass = kv_fd_pass and dr['pass_some_h_in_1e_6_to_1e_3']
        if dr['pass_some_h_in_1e_6_to_1e_3']:
            for row in _accepted:
                _credited = row.get('accepted_blocks')
                for rname, evidence in row['block_errors'].items():
                    if _credited is not None and rname not in _credited:
                        continue  # J02: credit only blocks accepted for this row
                    if not evidence.get('gate_pass', False):
                        continue
                    if not evidence.get('relevant_branch_ok', True):
                        continue
                    key = rname + ':' + dr['col_block']
                    coverage[key] = coverage.get(key, False) or float(evidence.get('analytic_product_max', 0.0)) > 1e-9
    required_coverage = ['row_u:col_u', 'row_u:col_d', 'row_d:col_u', 'row_d:col_d', 'row_d:col_lam', 'row_lam:col_d', 'row_lam:col_lam']
    # F06: the two structural zero blocks are verified explicitly -- sparse-structure
    # absence (assembled Jf) AND numerical directional response ~ 0 for every accepted
    # (non-crossing) FD sample. The coverage gate below now requires BOTH kinds of
    # evidence instead of silently excluding the zero blocks.
    kv['structural_zero_blocks'] = {
        'dRu_dlambda': {
            'sparse_nnz': int(Jf[0:nf, nf + npd:nf + 2 * npd].nnz),
            'sparse_absent': bool(Jf[0:nf, nf + npd:nf + 2 * npd].nnz == 0)},
        'dP_du': {
            'sparse_nnz': int(Jf[nf + npd:nf + 2 * npd, 0:nf].nnz),
            'sparse_absent': bool(Jf[nf + npd:nf + 2 * npd, 0:nf].nnz == 0)}}
    for _dr in dirs:
        if _dr['role'] == 'negative_control':
            continue  # H05: structural-zero evidence only from mandatory accepted samples
        _c0, _c1 = COLBLK[_dr['col_block']]
        _acc_rows = cdv.accepted_samples_for_direction(_dr.get('h_study', []))
        for _row in _acc_rows:
            if _row.get('crossing_secant', False):
                continue
            # Operation 020 (K03): require the SPECIFIC structural-zero block in
            # this row's accepted_blocks, and fail CLOSED on missing/nonfinite
            # norms (never default missing evidence to zero).
            _cred = _row.get('accepted_blocks') or []
            for _rname in ('row_u', 'row_lam'):
                if _rname not in _cred:
                    continue
                _ev = _row['block_errors'].get(_rname, {})
                _colvec = _dr['vector'][_c0:_c1]
                _informative = bool(len(_colvec) and float(np.max(np.abs(_colvec))) > 0.0)
                _szblk = ('dRu_dlambda' if (_dr['col_block'] == 'col_lam' and _rname == 'row_u')
                          else ('dP_du' if (_dr['col_block'] == 'col_u' and _rname == 'row_lam') else None))
                if _szblk is not None and _ev:
                    _am = _ev.get('analytic_product_max', None)
                    _fm = _ev.get('fd_block_max', None)
                    if _am is None or _fm is None or not np.isfinite(_am) or not np.isfinite(_fm) or _am < 0 or _fm < 0:
                        continue  # K03: missing/invalid evidence fails closed
                    _pass = cdv.structural_zero_pass(
                        float(_am), float(_fm),
                        _informative,
                        bool(kv['structural_zero_blocks'][_szblk]['sparse_absent']))
                    if _pass:
                        kv['structural_zero_blocks'][_szblk]['fd_zero_evidence'] = True
                        kv['structural_zero_blocks'][_szblk]['evidence'] = {
                            'direction_id': _dr['id'], 'h': _row.get('h'),
                            'classification': _row.get('classification'),
                            'analytic_product_max': float(_ev.get('analytic_product_max', 0.0)),
                            'fd_block_max': float(_ev.get('fd_block_max', 0.0))}
    _sz = kv['structural_zero_blocks']
    # Operation 022 (M01): _complete is computed BEFORE its first use below.
    # (Operation 021 read _complete at the former line 810 before assigning it
    # at line 830 -- a definite NameError on the production path.)
    # Operation 023 (M03 remainder): preserve each direction's FULL vector (and
    # its column slices) with the evidence so structural-zero acceptance can
    # evaluate SAMPLE-SPECIFIC informativeness. No global column flag.
    _agg_in = [{'id': _d['id'], 'role': _d['role'], 'col_block': _d['col_block'],
                'vector': _d['vector'],
                'u_slice': slice(0, nf), 'lam_slice': slice(nf + npd, nf + 2 * npd),
                'per_h': _d.get('h_study', [])} for _d in dirs]
    _complete = cdv.complete_fd_acceptance(
        _agg_in, required_coverage,
        sparse_absent={'dRu_dlambda': bool(kv['structural_zero_blocks']['dRu_dlambda']['sparse_absent']),
                       'dP_du': bool(kv['structural_zero_blocks']['dP_du']['sparse_absent'])})
    kv['complete_fd_acceptance'] = _complete
    _sz_complete = bool(_complete.get('zeros_complete'))
    # (The detailed per-block zero evidence above is retained in
    # kv['structural_zero_blocks'] for diagnostics; the gate uses the shared
    # complete acceptance outcome.)
    kv['structural_zero_coverage_complete'] = _sz_complete
    kv.setdefault('negative_controls_authenticated', [])
    kv['nonzero_selected_block_coverage'] = coverage
    kv['required_nonzero_selected_block_coverage'] = required_coverage
    kv['mandatory_directions'] = [dr['id'] for dr in dirs if dr['role'] == 'mandatory']
    # Operation 018 (H02/H06): negative-control failure is credited-crossing only.
    # The shared aggregate structurally excludes crossing secants and control
    # directions from positive coverage; crossing intervals are retained as
    # evidence (kv['negative_control_crossing_evidence']) rather than failing the
    # gate merely because a compatible small-h interval exists on the same
    # direction. Recompute measured coverage through the shared aggregate and
    # require exact equality with the seven required identities.
    _agg_cov, _agg_fail, _agg_cross = cdv.aggregate_fd_coverage(_agg_in, required_coverage)
    kv['aggregate_measured_coverage'] = _agg_cov
    kv['aggregate_credited_crossing_failures'] = [list(f) for f in _agg_fail]
    kv['aggregate_crossing_excluded'] = [list(c) for c in _agg_cross]
    coverage = _agg_cov
    negative_controls_authenticated = [f for f in _agg_fail]
    kv['negative_controls_authenticated'] = negative_controls_authenticated
    kv['negative_control_fail_closed'] = bool(not negative_controls_authenticated)
    # Operation 019 (J04): EXACT measured equality with the seven required
    # identities (no subset/superset tolerance).
    coverage_complete = bool(_complete.get('nonzero_exact'))
    kv['coverage_complete'] = coverage_complete
    # Fail-closed aggregate acceptance: a branch-compatible free-DOF direction must
    # exist, every required block must be covered, and no declared incompatible
    # negative control may have authenticated the selected Jacobian.
    kv_fd_pass = bool(kv_fd_pass and cdv.fail_closed_fd_pass(
        kv.get('free_mech_direction_available', False),
        bool(coverage_complete and _sz_complete),
        negative_controls_authenticated))
    kv['directional_fd'] = [{k: dr[k] for k in ('id', 'col_block', 'role', 'pass_some_h_in_1e_6_to_1e_3', 'h_study')} for dr in dirs]
    kv['directional_fd_pass'] = bool(kv_fd_pass)
    kv['derivative_gate'] = 'relative directional error <= 1e-5 for well-resolved smooth nonzero block tests; near-zero blocks judged by absolute error <= 1e-9; branch-preserving central differences, one-sided tests accepted only if the projection derivative is analytically authenticated and two distinct h values pass'
    kv['coverage_gate'] = 'blockwise nonzero coverage required for Kuu/Kud/Kdu/Kdd/multiplier_identity/P_d/P_lambda from accepted samples; structural-zero blocks dRu/dlambda and dP/du verified explicitly (sparse absence + FD zero response); crossing secants never contribute positive coverage; near-switch proximity is diagnostic-only'
    kv['directional_fd_inconclusive'] = (not kv['directional_fd_pass'])
    save(); print('STAGE_B OK kdu_nnz(H15)=%d kdu_nnz(trial)=%d equiv=%.3e fd_pass=%s' % (
        kv['kdu_suppression_demo']['kdu_nnz_H15_floor'], kv['kdu_suppression_demo']['kdu_nnz_trial_history_floor'],
        kv['residual_equivalence_H15_floor_vs_explicit_trial'], kv['directional_fd_pass']), flush=True)
    if RUN_STAGE_AB_ONLY:
        out['stage_c_executed'] = False
        out['status'] = ('STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW' if kv['directional_fd_pass']
                         else 'JACOBIAN_VERIFICATION_INCONCLUSIVE')
        raise StageABBoundary()
    # Operation 031 (R31-03): explicit Stage C entry gate -- authenticated
    # release token AND successful Stage A + history-floor + complete
    # Stage B acceptance are ALL required before the first coupled iteration.
    # Op034 (R33A-01): import BEFORE first executable use (was after call).
    from reduced_space_pdas_newton import stage_c_entry_authorized as _entry_pred
    # R47R4-08: fail closed on inconsistent token/flag/review combinations.
    _exp_flag47 = os.environ.get('MODE1_EXPERIMENTAL_TOLERANCE', '')
    # Op048: expected identity is selected by the ACTUAL token via the
    # SHARED production predicate (driver/manifest/wrapper agree by
    # construction; tests import this same predicate).
    from reduced_space_pdas_newton import op047_identity_mismatch as _id47
    _expected_by_token47 = {
        'OP047_AUTHENTICATED_RELEASE': 'HND-METHODC-CASE3-047-TOLERANCE-CONTINUATION-RELEASE7-20261212-001',
        'OP048_AUTHENTICATED_RELEASE': 'HND-METHODC-CASE3-048-TOLERANCE-CONTINUATION-RELEASE2-20261212-001',
        'OP049_AUTHENTICATED_RELEASE': 'HND-METHODC-CASE3-049-FORWARD-PREDICTOR-RELEASE2-20261212-001',
        'OP050_AUTHENTICATED_RELEASE': 'HND-METHODC-CASE3-050-FORWARD-PREDICTOR-RELEASE1-20261212-001',
        'OP051_AUTHENTICATED_RELEASE': 'HND-METHODC-CASE3-051-MODEL-AWARE-RELEASE4-20261212-001',
        'OP052_AUTHENTICATED_RELEASE': 'HND-METHODC-CASE3-052-COLUMN-SCALING-RELEASE2-20261212-001',
        'OP053_AUTHENTICATED_RELEASE': 'HND-PREP-PARALLEL-ORCH-HPCA-20261213-001'}
    _expected_review47 = _expected_by_token47.get(STAGE_C_RELEASE_TOKEN, '')
    _identity_mismatch47 = bool(_id47(
        STAGE_C_RELEASE_TOKEN, _exp_flag47,
        os.environ.get('MODE1_REVIEW_HANDOFF_ID', ''), _expected_review47))
    if _identity_mismatch47:
        out['stage_c_executed'] = False
        out['status'] = 'FAIL_IDENTITY_MISMATCH'
        raise StageABBoundary()
    _stage_b_ok = bool(kv.get('directional_fd_pass') and kv['kdu_suppression_demo']['kdu_nnz_H15_floor'] > 0
            and kv.get('residual_equivalence_pass', False))
    if not _entry_pred(STAGE_C_RELEASE_TOKEN, _stage_b_ok, STAGE_C_ACCEPTED_TOKENS):
        out['stage_c_executed'] = False
        out['status'] = 'FAIL_STAGE_C_NOT_AUTHORIZED'
        raise StageABBoundary()
    if not _stage_b_ok:
        out['stage_c_executed'] = False
        out['status'] = 'FAIL_STAGE_B_ENTRY_GATE'
        raise StageABBoundary()
    from reduced_space_pdas_newton import (reduced_kkt_solve_full,
        prescribed_damage_increments, feasible_step_length,
        exact_switch_active_move, directional_projection_deriv, full_backward_error,
        exact_switch_consistency, stage_c_entry_authorized, correct_active_set,
        reconstruct_prescribed_increments, initial_active_membership,
        feasible_step_is_valid, active_set_digest, changed_rows_digest,
        trust_region_step, validate_trust_region_direction, armijo_acceptance,
        prospective_subproblem_allowance, deadline_expired)
    out['stage_c_entry_gate'] = 'PASS_STAGE_AB_AND_RELEASE_AUTHENTICATED'
    out['stage_c_executed'] = True
    # Operation 042: durable Stage C entry record BEFORE any direction
    # subproblem (Decision B 041 observability). Internal soft deadline
    # 1680s from diagnostic start reserves terminal handling before the
    # external 1800s hard watchdog.
    _cfg42 = out['bounded_solver_config']
    _soft_deadline = start_wall + float(_cfg42['internal_soft_deadline_seconds_from_start'])
    _cum_subproblem_s = [0.0]
    # R42A2-02: provenance from the authenticated runtime binding (env
    # token set by the guarded wrapper from the active manifest), never a
    # hardcoded historical/cancelled correlation.
    _entry42 = {
        'event': 'stage_c_entry',
        'operation_id': ('method_c_case3_local_stagec_20261212_053'
                         if STAGE_C_RELEASE_TOKEN == 'OP053_AUTHENTICATED_RELEASE'
                         else 'method_c_case3_local_stagec_20261212_052'
                         if STAGE_C_RELEASE_TOKEN == 'OP052_AUTHENTICATED_RELEASE'
                         else 'method_c_case3_local_stagec_20261212_051'
                         if STAGE_C_RELEASE_TOKEN == 'OP051_AUTHENTICATED_RELEASE'
                         else 'method_c_case3_local_stagec_20261212_050'
                         if STAGE_C_RELEASE_TOKEN == 'OP050_AUTHENTICATED_RELEASE'
                         else 'method_c_case3_local_stagec_20261212_049'
                         if STAGE_C_RELEASE_TOKEN == 'OP049_AUTHENTICATED_RELEASE'
                         else 'method_c_case3_local_stagec_20261212_048'
                         if STAGE_C_RELEASE_TOKEN == 'OP048_AUTHENTICATED_RELEASE'
                         else 'method_c_case3_local_stagec_20261212_047' if EXP_TOL_ENABLED
                         else 'method_c_case3_local_stagec_20261212_042'),
        'review_id': os.environ.get('MODE1_REVIEW_HANDOFF_ID', ''),
        'attempt_id': ('method_c_case3_local_stagec_20261212_053'
                       if STAGE_C_RELEASE_TOKEN == 'OP053_AUTHENTICATED_RELEASE'
                       else 'method_c_case3_local_stagec_20261212_052'
                       if STAGE_C_RELEASE_TOKEN == 'OP052_AUTHENTICATED_RELEASE'
                       else 'method_c_case3_local_stagec_20261212_051'
                       if STAGE_C_RELEASE_TOKEN == 'OP051_AUTHENTICATED_RELEASE'
                       else 'method_c_case3_local_stagec_20261212_050'
                       if STAGE_C_RELEASE_TOKEN == 'OP050_AUTHENTICATED_RELEASE'
                       else 'method_c_case3_local_stagec_20261212_049'
                       if STAGE_C_RELEASE_TOKEN == 'OP049_AUTHENTICATED_RELEASE'
                       else 'method_c_case3_local_stagec_20261212_048'
                       if STAGE_C_RELEASE_TOKEN == 'OP048_AUTHENTICATED_RELEASE'
                       else 'method_c_case3_local_stagec_20261212_047' if EXP_TOL_ENABLED
                       else 'method_c_case3_local_stagec_20261212_042'),
        'release_token': STAGE_C_RELEASE_TOKEN,
        'accepted_release_tokens': list(STAGE_C_ACCEPTED_TOKENS),
        'launch_elapsed_seconds': float(time.monotonic() - start_wall)}
    out.setdefault('stage_c_progress', []).append(_entry42)
    append_progress(_entry42)
    save()

    # R47R3-02: shared counters initialized ONCE before either path and
    # never reset between experimental states or branches.
    total_trials = 0
    total_trials47 = [0]
    exp_outer47 = [0]
    # ---- Operation 047 RELEASE3: experimental branch BEFORE strict loop ----
    # R47R2-05/06: after strict Stage A/B, evaluate the experimental
    # criterion first; invoke qualified Gauss-Newton only if needed.
    if EXP_TOL_ENABLED:
        from reduced_space_pdas_newton import (
            classify_coupled_residual as _c47, passes_threshold as _p47,
            tolerance_classifications as _t47, reconstruct_load_state_checked as _recon47,
            projection_residual_inf as _proj47, scatter_full_state as _scatter47,
            advance_lower_bound as _adv_lb47)
        _exp = {'enabled': True, 'strict_thr': THR, 'intermediate_thr': EXP_THR_INTERMEDIATE,
                'experimental_thr': EXP_THR, 'repeat_count': EXP_REPEAT_COUNT,
                'forward_target_u2_mm': EXP_FORWARD_TARGET, 'load_states': []}
        out['experimental_tolerance_continuation'] = _exp
        _exp['projection_decomposition'] = {
            'raw_donor': _proj47(z['d'][pidx], lam[pidx], lower, upper),
            'clipped_donor_copied_lambda': _proj47(donor_d_clip, donor_lam, lower, upper)}
        def _assemble_exp47(_uu, _dd, _ll, _lb_full, _hq, _ht, _kdu=False):
            # Common guarded accounting (R47R2-11): wall + assembly budget.
            budget_guard('assemble_exp47')
            assembly_calls[0] += 1
            return gf._assemble_monolithic(mod, _uu, _dd, _ll, _lb_full, _hq, _ht,
                                           free, pidx, include_kdu=_kdu)
        _exp_hq = hq0.copy(); _exp_ht = ht0.copy()
        _exp_lb_red = lower.copy()
        _exp_lb_full = lb.copy()
        _exp_x = x0v.copy()
        _upper_idx47 = [int(ix[n]) for n in nsets['N_UPPER_HOLE']]
        _rp_idx47 = int(ix[int(nsets['N_RP'][0])])
        _prev_ok47 = True
        for _lname, _ltarget in [('historical_increment16', float(target)),
                                 ('forward_target', float(EXP_FORWARD_TARGET))]:
            if not _prev_ok47:
                _exp['load_states'].append({'load_state': _lname, 'target_u2_mm': _ltarget,
                                             'accepted': False, 'blocked_by_prerequisite': True})
                append_progress({'event': 'experimental_load_state_blocked', 'load_state': _lname})
                save()
                break
            _snap = (_exp_hq.copy(), _exp_ht.copy(), _exp_lb_red.copy(),
                     _exp_lb_full.copy(), _exp_x.copy())
            _state47 = {'load_state': _lname, 'target_u2_mm': _ltarget, 'repeats': []}
            _exp['load_states'].append(_state47)
            # Load-aware full state (R47R2-01/04): scatter reduced -> full,
            # prescribe+verify U2, assemble FULL arrays with exp history.
            _u_t, _d_t, _l_t = _scatter47(u, d, lam, _exp_x, nf, npd, pidx)
            _u_full = _recon47(_u_t, _exp_x[0:nf], free, _ltarget, _upper_idx47, _rp_idx47)
            _state47['actual_rp_u2_mm'] = float(_u_full[_rp_idx47, 1])
            _d_full = _d_t.copy(); _l_full = _l_t.copy()
            # Op049: fixed-damage mechanical re-equilibration predictor at
            # forward load (existing qualified mechanical component logic:
            # Newton on free mechanical DOFs only, damage/multiplier held).
            if _lname == 'forward_target':
                _pred47 = {'before': None, 'after': None, 'iterations': 0,
                           'registered_max_iterations': 50, 'status': 'NOT_STARTED'}
                _r_pre47 = _assemble_exp47(_u_full, _d_full, _l_full, _exp_lb_full,
                                           _exp_hq, _exp_ht, False)
                _pred47['before'] = _c47(_r_pre47[0], _r_pre47[2], _r_pre47[3], _r_pre47[4], free)
                for _pit in range(50):
                    _rJ47 = _assemble_exp47(_u_full, _d_full, _l_full, _exp_lb_full,
                                            _exp_hq, _exp_ht, True)
                    _Ru47 = np.asarray(_rJ47[2])[free]
                    _pred47['iterations'] = _pit + 1
                    if float(np.max(np.abs(_Ru47))) < 1e-12:
                        _pred47['status'] = 'MECHANICALLY_EQUILIBRATED'
                        break
                    _Kuu47 = _rJ47[1][0:nf, 0:nf]
                    try:
                        _du47 = spla.spsolve(_Kuu47.tocsc(), -_Ru47)
                    except Exception:
                        _du47 = spla.lsmr(_Kuu47, -_Ru47, maxiter=200)[0]
                    if not np.all(np.isfinite(_du47)):
                        _pred47['failure'] = 'nonfinite mechanical predictor step'
                        break
                    _u_full.ravel()[free] = _u_full.ravel()[free] + _du47
                    _u_full = _recon47(_u_full, _u_full.ravel()[free], free,
                                       _ltarget, _upper_idx47, _rp_idx47)
                if _pred47['status'] == 'NOT_STARTED':
                    _pred47['status'] = 'PREDICTOR_ALLOWANCE_EXHAUSTED_NOT_EQUILIBRATED'
                _r_post47 = _assemble_exp47(_u_full, _d_full, _l_full, _exp_lb_full,
                                            _exp_hq, _exp_ht, False)
                _pred47['after'] = _c47(_r_post47[0], _r_post47[2], _r_post47[3], _r_post47[4], free)
                _state47['mechanical_predictor'] = _pred47
                append_progress({'event': 'forward_mechanical_predictor',
                                 'before': _pred47['before'], 'after': _pred47['after'],
                                 'iterations': _pred47['iterations']})
                save()
            _state47['shapes'] = {'u': list(_u_full.shape), 'd': list(_d_full.shape),
                                  'lam': list(_l_full.shape)}
            _exp_pass47 = False
            for _rep in range(EXP_REPEAT_COUNT):
                _r5 = _assemble_exp47(_u_full, _d_full, _l_full, _exp_lb_full,
                                      _exp_hq, _exp_ht, False)
                _c5 = _c47(_r5[0], _r5[2], _r5[3], _r5[4], free)
                _rec47 = {'repeat': _rep, 'residuals': _c5,
                          'classifications': _t47(_c5, (THR, EXP_THR_INTERMEDIATE, EXP_THR))}
                _state47['repeats'].append(_rec47)
                append_progress({'event': 'experimental_repeat', 'load_state': _lname,
                                 'repeat': _rep, 'residuals': _c5})
                save()
            _reps47 = [r for r in _state47['repeats'] if 'residuals' in r]
            _exp_pass47 = bool(len(_reps47) == EXP_REPEAT_COUNT
                               and all(_p47(r['residuals'], EXP_THR) for r in _reps47))
            _state47['experimental_pass_1e-10'] = _exp_pass47
            _state47['strict_pass_1e-12'] = bool(_reps47 and all(_p47(r['residuals'], THR) for r in _reps47))
            if not _exp_pass47:
                # Qualified bounded Gauss-Newton correction at THIS load with
                # experimental history/bounds (R47R2-06). Reuses production
                # trust_region_step/validator/Armijo mathematics unchanged.
                _corr_pass47 = False
                _state47['correction_trace'] = []
                # Op049: shared outer-iteration allowance (registered 100
                # across BOTH load states); no hidden 20-cap.
                for _cit in range(1, int(LIM['maximum_coupled_newton_iterations']) + 1):
                    if exp_outer47[0] >= int(LIM['maximum_coupled_newton_iterations']):
                        _state47['correction_trace'].append({'iteration': _cit, 'event': 'shared_outer_limit'})
                        _state47['termination_mechanism'] = 'SHARED_OUTER_LIMIT'
                        break
                    exp_outer47[0] += 1
                    if _cit == int(LIM['maximum_coupled_newton_iterations']):
                        _state47['termination_mechanism'] = 'SHARED_OUTER_NATURAL_EXHAUSTION'
                    # R47R3-05: fixed-row classification recomputed from
                    # CURRENT experimental bounds each iteration.
                    _fixed47 = np.abs(upper - _exp_lb_red) <= IMMUTABLE['near_equality_classification_tolerance']
                    _rJ = _assemble_exp47(_u_full, _d_full, _l_full, _exp_lb_full,
                                          _exp_hq, _exp_ht, True)
                    _F47 = _rJ[0]
                    _J47 = _rJ[1].tocsc()
                    if float(np.max(np.abs(_F47))) < EXP_THR:
                        _corr_pass47 = True
                        _state47['termination_mechanism'] = 'EXPERIMENTAL_TOLERANCE_MET'
                        break
                    if linear_solves[0] >= LIM['maximum_total_coupled_linear_solves']:
                        _state47['correction_trace'].append({'iteration': _cit, 'event': 'linear_solve_limit'})
                        _state47['termination_mechanism'] = 'LINEAR_SOLVE_LIMIT'
                        break
                    _rem47, _dl47 = prospective_subproblem_allowance(
                        _cum_subproblem_s[0],
                        float(_cfg42['max_cumulative_subproblem_wall_seconds']),
                        float(_cfg42['max_subproblem_wall_seconds']),
                        time.monotonic(), _soft_deadline)
                    if _dl47 is None:
                        _state47['correction_trace'].append({'iteration': _cit, 'event': 'cumulative_subproblem_limit'})
                        _state47['termination_mechanism'] = 'CUMULATIVE_SUBPROBLEM_LIMIT'
                        break
                    linear_solves[0] += 1
                    _t47s = time.monotonic()
                    # HPCAE instrumentation: durable per-50-eval progress +
                    # subproblem entry record (mirrors strict path _prog42).
                    def _prog47(_n, _it=_cit):
                        if _n == 0:
                            return
                        _rec47 = {'event': 'subproblem_progress', 'iteration': _it,
                                  'operator_evals_completed': int(_n),
                                  'elapsed_seconds': float(time.monotonic() - start_wall),
                                  'subproblem_elapsed_seconds': float(time.monotonic() - _t47s)}
                        out.setdefault('stage_c_progress', []).append(_rec47)
                        append_progress(_rec47)
                    _entry47 = {'event': 'subproblem_entry', 'iteration': _cit,
                                'solve_attempt_reserved': int(linear_solves[0]),
                                'combined_residual_inf': float(np.max(np.abs(_F47))) if _F47.size else 0.0,
                                'subproblem_deadline_in_seconds': float(_dl47 - time.monotonic()),
                                'elapsed_seconds': float(time.monotonic() - start_wall)}
                    out.setdefault('stage_c_progress', []).append(_entry47)
                    append_progress(_entry47)
                    _p47v = None; _td47 = None; _se47 = None
                    try:
                        _p47v, _td47 = trust_region_step(
                            _J47, _F47, _d_full[pidx],
                            np.full(npd, -np.inf), np.full(npd, np.inf),
                            _exp_lb_red, upper, _fixed47, float(out.get('trust_region_delta', 0.05)),
                            max_solves=max(1, LIM['maximum_total_coupled_linear_solves'] - linear_solves[0]),
                            deadline=_dl47, progress_cb=_prog47,
                            column_scaling=(STAGE_C_RELEASE_TOKEN in ('OP052_AUTHENTICATED_RELEASE', 'OP053_AUTHENTICATED_RELEASE')),
                            descent_safeguard=(STAGE_C_RELEASE_TOKEN == 'OP053_AUTHENTICATED_RELEASE'),
                            pdas_direction=(STAGE_C_RELEASE_TOKEN == 'OP053_AUTHENTICATED_RELEASE'),
                            pdas_sparse_direct=(STAGE_C_RELEASE_TOKEN == 'OP053_AUTHENTICATED_RELEASE'),
                            pdas_schur=(STAGE_C_RELEASE_TOKEN == 'OP053_AUTHENTICATED_RELEASE'),
                            # HPC variants (Decision A CBB85C3A): semismooth/staggered
                            # flags are no-ops beyond the existing PDAS branch.
                            semismooth_newton=os.environ.get('OP053_VARIANT_SEMI') == '1',
                            staggered_accel=os.environ.get('OP053_VARIANT_STAG') == '1',
                            pdas_lam=(_l_full[pidx] if STAGE_C_RELEASE_TOKEN == 'OP053_AUTHENTICATED_RELEASE' else None),
                            safeguard_z=(_d_full[pidx] + _l_full[pidx]))
                    except Exception as _ex47:
                        _se47 = _ex47
                    _cum_subproblem_s[0] += float(time.monotonic() - _t47s)
                    # RELEASE5 (R4-04): fail closed on invalid safeguard prerequisites.
                    if (_se47 is None and STAGE_C_RELEASE_TOKEN == 'OP053_AUTHENTICATED_RELEASE'
                            and str((_td47 or {}).get('descent_safeguard', {}).get('failure', '')) in (
                                'NONFINITE_PRIMARY_SLOPE', 'INVALID_SAFEGUARD_Z', 'NO_FEASIBLE_STEP')):
                        _se47 = ValueError('descent safeguard prerequisite failure: %s'
                                           % (_td47 or {})['descent_safeguard']['failure'])
                    if _se47 is not None:
                        _state47['correction_trace'].append({
                            'iteration': _cit, 'event': 'trust_region_failure',
                            'detail': repr(_se47),
                            'counter_snapshot': getattr(_se47, 'counter_snapshot', {})})
                        _state47['termination_mechanism'] = 'TRUST_REGION_FAILURE'
                        break
                    try:
                        _vd47 = validate_trust_region_direction(
                            _p47v, _F47, _J47,
                            _d_full[pidx] + _l_full[pidx], _exp_lb_red, upper, _fixed47, _d_full[pidx])
                    except Exception as _ve47:
                        _state47['correction_trace'].append({
                            'iteration': _cit, 'event': 'validation_failure', 'detail': repr(_ve47),
                            'residuals_before': _c47(_rJ[0], _rJ[2], _rJ[3], _rJ[4], free),
                            'primary_tr_diag': _td47})
                        _state47['termination_mechanism'] = 'VALIDATION_FAILURE'
                        break
                    if _vd47['directional_merit_slope'] >= 0.0:
                        _state47['correction_trace'].append({
                            'iteration': _cit, 'event': 'nondescent',
                            'slope': _vd47['directional_merit_slope'],
                            'tr_diag': _td47})
                        _state47['termination_mechanism'] = 'NON_DESCENT_DIRECTION'
                        break
                    def _resid47(_xt, _hq=_exp_hq, _ht=_exp_ht, _lb=_exp_lb_full,
                                 _ut=_u_full, _dt=_d_full, _lt=_l_full):
                        _uu47 = _ut.copy(); _uu47.ravel()[free] = _xt[0:nf]
                        _dd47 = _dt.copy(); _dd47[pidx] = _xt[nf:nf + npd]
                        _ll47 = _lt.copy(); _ll47[pidx] = _xt[nf + npd:nf + 2 * npd]
                        _rr = _assemble_exp47(_uu47, _dd47, _ll47, _lb, _hq, _ht, False)
                        return _rr[0]
                    _x47 = np.concatenate([_u_full.ravel()[free], _d_full[pidx], _l_full[pidx]])
                    _rem_trials47 = int(LIM['maximum_total_backtracking_trials']) - int(total_trials47[0])
                    _allowed47 = max(0, min(int(LIM['maximum_backtracking_trials_per_iteration']), _rem_trials47))
                    if _allowed47 <= 0:
                        _state47['correction_trace'].append({'iteration': _cit, 'event': 'trial_budget_exhausted'})
                        _state47['termination_mechanism'] = 'TRIAL_BUDGET_EXHAUSTED'
                        break
                    _ev47 = []; _cnt47 = [0]
                    _acc47 = False; _alp47 = 0.0; _tr47 = _ev47; _ls_exc47 = None
                    try:
                        _acc47, _alp47, _Fa47, _ma47, _tr47 = armijo_acceptance(
                            _resid47, _x47, _F47, _p47v, float(_vd47['directional_merit_slope']),
                            _exp_lb_red, upper, _fixed47, nf, max_trials=_allowed47,
                            model_slope=float(_vd47['selected_model_slope']),
                            model_alpha_bound=float(_vd47['selected_model_decrease_alpha_bound']),
                            trial_evidence=_ev47, attempted_counter=_cnt47,
                            exact_line_search=(STAGE_C_RELEASE_TOKEN == 'OP053_AUTHENTICATED_RELEASE'))
                    except Exception as _ae47:
                        # R47R5-07: charge attempted candidates exactly once
                        # and preserve partial evidence on exceptional exit.
                        _ls_exc47 = _ae47
                        total_trials47[0] += int(_cnt47[0])
                        _state47['correction_trace'].append({
                            'iteration': _cit, 'event': 'armijo_exception',
                            'detail': repr(_ae47), 'trials': list(_ev47),
                            'attempted_candidates': int(_cnt47[0]),
                            'additive_accounting': False})
                        _acc47 = False
                    else:
                        total_trials47[0] += int(_cnt47[0])
                    _oi47 = float(np.max(np.abs(_F47))); _l2i47 = float(np.linalg.norm(_F47))
                    _mb47 = float(_vd47['selected_model_decrease_alpha_bound'])
                    _cand47 = [r for r in _tr47 if isinstance(r, dict) and 'trial' in r]
                    _state47['correction_trace'].append({
                        'iteration': _cit, 'accepted': bool(_acc47), 'alpha': float(_alp47),
                        'tr_diag': _td47, 'directional_slope': float(_vd47['directional_merit_slope']),
                        'selected_model_slope': float(_vd47['selected_model_slope']),
                        'trials': _tr47, 'attempted_candidates': int(_cnt47[0]),
                        'initial_inf': _oi47, 'initial_l2': _l2i47,
                        'initial_merit': 0.5 * float(_F47 @ _F47),
                        'model_alpha_bound': _mb47,
                        'model_minimizer_alpha': 0.5 * _mb47 if np.isfinite(_mb47) else None,
                        'first_attempted_alpha': (float(_cand47[0]['alpha']) if _cand47 else None),
                        'last_attempted_alpha': (float(_cand47[-1]['alpha']) if _cand47 else None),
                        'residuals_before': _c47(_rJ[0], _rJ[2], _rJ[3], _rJ[4], free),
                        'candidate_classes': {
                            'infeasible': int(sum(1 for r in _cand47 if r.get('feasible') is False)),
                            'model_invalid': int(sum(1 for r in _cand47 if r.get('model_valid') is False)),
                            'callback_attempted': int(sum(1 for r in _cand47 if r.get('callback_attempted'))),
                            'callback_completed': int(sum(1 for r in _cand47 if r.get('callback_completed'))),
                            'callback_exception': int(sum(1 for r in _cand47 if r.get('callback_attempted') and not r.get('callback_completed'))),
                            'nonfinite': int(sum(1 for r in _cand47 if r.get('callback_completed') and not r.get('residual_finite'))),
                            'finite_nonlinear_evaluated': int(sum(1 for r in _cand47 if r.get('callback_completed') and r.get('residual_finite'))),
                            'nonlinear_evaluated': int(sum(1 for r in _cand47 if r.get('callback_completed'))),
                            'armijo_rejected': int(sum(1 for r in _cand47 if r.get('callback_completed') and r.get('residual_finite') and not r.get('accepted'))),
                            'accepted': int(sum(1 for r in _cand47 if r.get('accepted')))},
                        'feasible_max_alpha': _vd47.get('feasible_amax'),
                        'next_untested_alpha': (None if _ls_exc47 is not None else (float(_alp47) if not _acc47 else None)),
                        'predicted_model_reduction_at_accepted': None,
                        'best_predicted_model_reduction': None})
                    _s47b = float(_vd47['selected_model_slope']); _mb47b = float(_vd47['selected_model_decrease_alpha_bound'])
                    _q47b = (-2.0 * _s47b / _mb47b) if (np.isfinite(_mb47b) and _mb47b > 0) else None
                    if _q47b is not None:
                        _adm47 = [float(r['alpha']) for r in _cand47
                                  if r.get('feasible') and r.get('model_valid') is not False and isinstance(r.get('alpha'), (int, float))]
                        if _adm47:
                            _state47['correction_trace'][-1]['best_predicted_model_reduction'] = float(
                                max(-(a * _s47b + 0.5 * a * a * _q47b) for a in _adm47))
                    if _acc47:
                        _s47 = float(_vd47['selected_model_slope']); _q47 = (-2.0 * _s47 / _mb47) if (np.isfinite(_mb47) and _mb47 > 0) else None
                        _state47['correction_trace'][-1]['predicted_model_reduction_at_accepted'] = (
                            -(float(_alp47) * _s47 + 0.5 * float(_alp47) ** 2 * _q47) if _q47 is not None else None)
                        _state47['correction_trace'][-1]['accepted_merit'] = float(_ma47)
                        _state47['correction_trace'][-1]['accepted_residual_inf'] = float(np.max(np.abs(_Fa47)))
                        _state47['correction_trace'][-1]['accepted_residual_l2'] = float(np.linalg.norm(_Fa47))
                        _state47['correction_trace'][-1]['actual_merit_reduction'] = float(0.5 * float(_F47 @ _F47) - float(_ma47))
                        append_progress({'event': 'experimental_correction_accepted', 'load_state': _lname,
                                         'iteration': _cit, 'accepted_alpha': float(_alp47)})
                        save()
                    if not _acc47:
                        _state47['termination_mechanism'] = 'ARMIJO_EXCEPTION' if _ls_exc47 is not None else 'BACKTRACKING_EXHAUSTED'
                        break
                    _x47 = _x47 + _alp47 * _p47v
                    _u_full.ravel()[free] = _x47[0:nf]
                    _d_full[pidx] = _x47[nf:nf + npd]; _l_full[pidx] = _x47[nf + npd:nf + 2 * npd]
                    _r5 = _assemble_exp47(_u_full, _d_full, _l_full, _exp_lb_full,
                                          _exp_hq, _exp_ht, False)
                    _c5 = _c47(_r5[0], _r5[2], _r5[3], _r5[4], free)
                    _state47['correction_trace'][-1]['residuals_after'] = _c5
                    _state47['correction_trace'][-1]['accepted_merit'] = float(_ma47) if '_ma47' in dir() else None
                    save()
                    if _p47(_c5, EXP_THR):
                        _corr_pass47 = True
                        _state47['termination_mechanism'] = 'EXPERIMENTAL_TOLERANCE_MET'
                        break
                # R47R3-04: FINAL candidate repeatability (3 identical-state
                # evaluations, recomputed classifications) before acceptance.
                if _corr_pass47:
                    _final_reps47 = []
                    for _frep in range(EXP_REPEAT_COUNT):
                        _rF = _assemble_exp47(_u_full, _d_full, _l_full, _exp_lb_full,
                                              _exp_hq, _exp_ht, False)
                        _cF = _c47(_rF[0], _rF[2], _rF[3], _rF[4], free)
                        _final_reps47.append({'repeat': _frep, 'residuals': _cF,
                                               'classifications': _t47(_cF, (THR, EXP_THR_INTERMEDIATE, EXP_THR))})
                    _state47['final_candidate_repeats'] = _final_reps47
                    _state47['strict_pass_1e-12'] = bool(all(_p47(r['residuals'], THR) for r in _final_reps47))
                    _corr_pass47 = bool(all(_p47(r['residuals'], EXP_THR) for r in _final_reps47))
                _state47['correction_applied'] = bool(_corr_pass47)
                _exp_pass47 = bool(_corr_pass47)
                _state47['experimental_pass_1e-10'] = _exp_pass47
            if _exp_pass47:
                # Separated experimental physical audit BEFORE advancing
                # history/bounds (R47R2-07/R47R3-06): RF + existing
                # seven-residual audit on the ACTUAL candidate. Energy
                # completeness honestly False (endpoint estimate only).
                _rA = _assemble_exp47(_u_full, _d_full, _l_full, _exp_lb_full,
                                      _exp_hq, _exp_ht, False)
                _rf2_47 = sum(float(_rA[2][2 * ix[n] + 1]) for n in nsets['N_UPPER_HOLE'])
                _state47['reaction_force_sum_kN'] = float(_rf2_47)
                _state47['candidate_reassembled_residuals'] = _c47(_rA[0], _rA[2], _rA[3], _rA[4], free)
                # R47R4-07: audit-time reassembly must pass 1e-10 to advance.
                _state47['audit_time_pass_1e-10'] = bool(_p47(_state47['candidate_reassembled_residuals'], EXP_THR))
                # R47R4-03/04: candidate-updated history (temporary, floor
                # preserved) + authentic PREVIOUS damage reference.
                _cand_hq47, _cand_ht47 = gf._update_h_trial(mod, _u_full, _exp_hq, _exp_ht)
                # R47R5-04: authentic RAW donor field is z['d'] (working
                # `d` was clipped); forward reference = preceding accepted.
                _prev_full47 = z['d'].copy()
                if _lname != 'historical_increment16':
                    _prev_full47[pidx] = _snap[4][nf:nf + npd].copy()
                _state47['previous_damage_reference'] = (
                    'raw_donor_increment15' if _lname == 'historical_increment16'
                    else 'preceding_accepted_experimental_state')
                try:
                    _rf47 = {int(n): (0.0, 0.0) for n in nids}
                    for _n47 in nsets['N_LOWER_HOLE']:
                        _rf47[int(_n47)] = (float(_rA[2][2 * ix[_n47]]), float(_rA[2][2 * ix[_n47] + 1]))
                    for _n47 in nsets['N_UPPER_HOLE']:
                        _rf47[int(_n47)] = (float(_rA[2][2 * ix[_n47]]), 0.0)
                    _rf47[int(nsets['N_RP'][0])] = (0.0, float(_rf2_47))
                    _hnew47 = {}
                    for _i47, _e47 in enumerate(mod['q_eids']):
                        for _g47 in range(1, 5):
                            _hnew47[(int(_e47), _g47)] = float(_cand_hq47[_i47, _g47 - 1])
                    for _i47, _e47 in enumerate(mod['t_eids']):
                        _hnew47[(int(_e47), 1)] = float(_cand_ht47[_i47])
                    _ud47 = {n: _u_full[ix[n]].tolist() for n in nids}
                    _ddm47 = {n: float(_d_full[ix[n]]) for n in mod['phase_nids']}
                    _ldm47 = {n: float(_l_full[ix[n]]) for n in mod['phase_nids']}
                    _lbd47 = {n: float(_exp_lb_full[ix[n]]) for n in mod['phase_nids']}
                    _prev47 = {int(n): float(_prev_full47[ix[n]]) for n in mod['phase_nids']}
                    _ubd47 = {int(nids[i]): float(upper[j]) for j, i in enumerate(pidx)}
                    _a47 = v.sl.audit_full_geometry_case3_increment(
                        nodes, quads, tris, nsets, v.pr.PROPS_MAT, _ud47, _rf47,
                        _ddm47, _ldm47, _hnew47, _lbd47, _ubd47,
                        d_prev_by_nid=_prev47, pen_c=1.0)
                    _state47['seven_residuals'] = qa.compact_7res(_a47)
                    _state47['audit_pass'] = bool(_a47.get('pass', False))
                    _state47['physical_elastic_energy_kNmm'] = float(_a47['e_elas_kNmm']) if 'e_elas_kNmm' in _a47 else None
                    _state47['physical_fracture_energy_kNmm'] = float(_a47['e_frac_kNmm']) if 'e_frac_kNmm' in _a47 else None
                except Exception as _ae47:
                    _state47['seven_residuals'] = {'error': repr(_ae47)}
                    _state47['audit_pass'] = False
                _state47['physical_audit_status'] = (
                    'EXPERIMENTAL_PHYSICAL_AUDIT_PASS' if _state47.get('audit_pass')
                    else 'EXPERIMENTAL_PHYSICAL_AUDIT_INCOMPLETE')
                _state47['external_work_evidence_complete'] = False
                if not (_state47.get('audit_pass') and _state47.get('audit_time_pass_1e-10')):
                    # R47R3-06: incomplete/failed audit does NOT advance
                    # history/bounds as a physically accepted state.
                    _state47['accepted'] = False
                    _state47['rolled_back'] = True
                    _exp_hq, _exp_ht, _exp_lb_red, _exp_lb_full, _exp_x = _snap
                    _prev_ok47 = False
                    append_progress({'event': 'experimental_load_state', 'load_state': _lname,
                                     'experimental_pass_1e-10': _exp_pass47,
                                     'physical_audit_status': _state47['physical_audit_status']})
                    save()
                    continue
                # Advance experimental lifecycle (monotonic recurrence).
                _nhq, _nht = gf._update_h_trial(mod, _u_full, _exp_hq, _exp_ht)
                _exp_hq = np.maximum(_exp_hq, _nhq); _exp_ht = np.maximum(_exp_ht, _nht)
                _exp_lb_red = _adv_lb47(_exp_lb_red, _d_full[pidx], upper)
                _exp_lb_full = _exp_lb_full.copy(); _exp_lb_full[pidx] = _exp_lb_red
                _exp_x = _exp_x.copy()
                _exp_x[0:nf] = _u_full.ravel()[free]
                _exp_x[nf:nf + npd] = _d_full[pidx]; _exp_x[nf + npd:nf + 2 * npd] = _l_full[pidx]
                _state47['accepted'] = True
                # R47R5-08: durable diagnostic-only snapshot of the actual
                # accepted experimental state (never a production restart).
                _snap47 = {'load_state': _lname, 'target_u2_mm': _ltarget,
                           'displacement': _u_full.copy(), 'damage': _d_full.copy(),
                           'multiplier': _l_full.copy(),
                           'candidate_history_q': _cand_hq47, 'candidate_history_t': _cand_ht47,
                           'lower_bounds_full': _exp_lb_full.copy(),
                           'upper_bounds_reduced': upper.copy(),
                           'previous_damage_full': _prev_full47.copy()}
                _state47['signed_damage_change_vs_reference'] = {
                    'min': float(np.min(_d_full[pidx] - _prev_full47[pidx])),
                    'max': float(np.max(_d_full[pidx] - _prev_full47[pidx]))}
                _snap_path47 = out_dir / ('experimental_%s_DIAGNOSTIC_ONLY.npz' % _lname)
                np.savez_compressed(_snap_path47, **_snap47)
                _state47['diagnostic_snapshot'] = str(_snap_path47.name)
                _state47['snapshot_sha256'] = sha(_snap_path47)
                _prev_ok47 = True
            else:
                _exp_hq, _exp_ht, _exp_lb_red, _exp_lb_full, _exp_x = _snap
                _state47['accepted'] = False
                _state47['rolled_back'] = True
                _prev_ok47 = False
            append_progress({'event': 'experimental_load_state', 'load_state': _lname,
                             'experimental_pass_1e-10': _exp_pass47,
                             'actual_rp_u2_mm': _state47.get('actual_rp_u2_mm')})
            save()
        _exp['committed_H15_immutable'] = bool(
            np.array_equal(hq0, z['hq']) and np.array_equal(ht0, z['ht']) and np.array_equal(lb, z['lb']))
        out['experimental_precheck_status'] = (
            'EXPERIMENTAL_FORWARD_TARGET_REACHED' if (_prev_ok47 and len(_exp['load_states']) == 2
            and _exp['load_states'][-1].get('accepted')) else 'EXPERIMENTAL_PRECHECK_RECORDED')
        # R47R5-03: explicit wrapper-facing experimental terminal status.
        if _prev_ok47 and len(_exp['load_states']) == 2 and _exp['load_states'][-1].get('accepted'):
            out['status'] = 'EXPERIMENTAL_FORWARD_TARGET_REACHED'
        elif _exp['load_states'] and _exp['load_states'][0].get('accepted'):
            out['status'] = 'HISTORICAL_TARGET_PHYSICAL_AUDIT_PASS'
        elif _exp['load_states'] and not _exp['load_states'][0].get('accepted'):
            out['status'] = 'BOUNDED_NUMERICAL_FAILURE'
        else:
            out['status'] = 'EXPERIMENTAL_PRECHECK_RECORDED'

    # ================= STAGE C: bounded Gauss-Newton coupled Newton (active path) =================
    # R47R3-03: mutually exclusive with the experimental branch above.
    x = x0v.copy()
    seen_states = set()
    stagnation = 0
    newton_status = 'ITERATION_LIMIT'
    xfin = x.copy()
    _strict_loop_range = range(0) if EXP_TOL_ENABLED else range(1, LIM['maximum_coupled_newton_iterations'] + 1)
    for it in _strict_loop_range:
        if time.monotonic() >= wall_deadline:
            newton_status = 'WALL_LIMIT'; out['status'] = 'FAIL_EXECUTION_LIMIT'; break
        if time.monotonic() >= _soft_deadline:
            newton_status = 'INTERNAL_SOFT_DEADLINE'; out['status'] = 'FAIL_EXECUTION_LIMIT'
            out.setdefault('stage_c_progress', []).append({
                'event': 'internal_soft_deadline', 'iteration': it,
                'elapsed_seconds': float(time.monotonic() - start_wall)})
            save(); break
        if linear_solves[0] >= LIM['maximum_total_coupled_linear_solves']:
            newton_status = 'LINEAR_SOLVE_LIMIT'; out['status'] = 'FAIL_EXECUTION_LIMIT'; break
        uu, dd, ll = state_from(x)
        F, Jcur, _, _, _ = assemble_c(uu, dd, ll, True)
        Jcur = Jcur.tocsc()
        # R42A2-03: record ALL initial residual blocks immediately after
        # assembly, BEFORE either early-termination check, and persist.
        _finite42 = bool(np.all(np.isfinite(F)))
        out.setdefault('stage_c_initial_residuals', []).append({
            'iteration': it,
            'finite': _finite42,
            'combined_inf': float(np.max(np.abs(F))) if F.size else 0.0,
            'mechanical_inf': float(np.max(np.abs(F[0:nf]))) if nf else 0.0,
            'phase_stationarity_inf': float(np.max(np.abs(F[nf:nf + npd]))) if npd else 0.0,
            'projection_inf': float(np.max(np.abs(F[nf + npd:]))) if npd else 0.0,
            'jacobian_shape': [int(Jcur.shape[0]), int(Jcur.shape[1])],
            'jacobian_nnz': int(Jcur.nnz),
            'residual_scale_inf': float(np.max(np.abs(F))) if F.size else 0.0})
        save()
        if not _finite42:
            newton_status = 'NONFINITE_STATE'; out['status'] = 'FAIL_FEASIBILITY'; save(); break
        # Op034 (R33A-07): convergence pre-check BEFORE any factorization.
        if float(np.max(np.abs(F))) < THR:
            newton_status = 'CONVERGED'; out['status'] = 'COUPLED_RESIDUAL_PASS'; xfin = x.copy(); save(); break
        # Operation 038: trust-region Gauss-Newton direction (primary).
        # Bounds are enforced by the QP subproblem directly; no membership
        # switching iteration is performed. Each TR solve is pre-charged.
        _delta_tr = float(out.get('trust_region_delta', 0.05))
        if linear_solves[0] >= LIM['maximum_total_coupled_linear_solves']:
            newton_status = 'LINEAR_SOLVE_LIMIT'; out['status'] = 'FAIL_EXECUTION_LIMIT'; break
        # Operation 042-R1 (R42A-02): PROSPECTIVE cumulative allowance.
        # Remaining = 1200 - already-charged caller-side seconds. If
        # exhausted, terminate BEFORE invoking the helper. The deadline
        # is min(per-call 120s, remaining cumulative, soft deadline).
        _now42 = time.monotonic()
        _remaining42, _sub_deadline = prospective_subproblem_allowance(
            _cum_subproblem_s[0],
            float(_cfg42['max_cumulative_subproblem_wall_seconds']),
            float(_cfg42['max_subproblem_wall_seconds']),
            _now42, _soft_deadline)
        if _sub_deadline is None:
            newton_status = 'CUMULATIVE_SUBPROBLEM_LIMIT'
            out['status'] = 'FAIL_SUBPROBLEM_WORK_LIMIT'
            _rec = {'event': 'cumulative_subproblem_limit', 'iteration': it,
                    'cumulative_subproblem_seconds': float(_cum_subproblem_s[0]),
                    'remaining_seconds': 0.0,
                    'elapsed_seconds': float(_now42 - start_wall)}
            out.setdefault('stage_c_progress', []).append(_rec)
            append_progress(_rec)
            out['newton_trace'].append({'iteration': it, 'event': 'cumulative_subproblem_limit',
                                        'factorization_attempt': int(linear_solves[0])})
            save(); break
        # R42A3-05: charge the actual helper invocation only at the
        # immediate pre-call boundary below; this entry record labels
        # the reserved (not yet invoked) attempt distinctly.
        _entry_rec = {
            'event': 'subproblem_entry', 'iteration': it,
            'solve_attempt_reserved': int(linear_solves[0] + 1),
            'helper_invocations_so_far': int(linear_solves[0]),
            'combined_residual_inf': float(np.max(np.abs(F))) if F.size else 0.0,
            'mechanical_inf': float(np.max(np.abs(F[0:nf]))) if nf else 0.0,
            'phase_stationarity_inf': float(np.max(np.abs(F[nf:nf + npd]))) if npd else 0.0,
            'projection_inf': float(np.max(np.abs(F[nf + npd:]))) if npd else 0.0,
            'jacobian_shape': [int(Jcur.shape[0]), int(Jcur.shape[1])],
            'jacobian_nnz': int(Jcur.nnz),
            'residual_scale_inf': float(np.max(np.abs(F))) if F.size else 0.0,
            'remaining_cumulative_seconds': float(_remaining42),
            'subproblem_deadline_in_seconds': float(_sub_deadline - _now42),
            'elapsed_seconds': float(_now42 - start_wall)}
        out.setdefault('stage_c_progress', []).append(_entry_rec)
        append_progress(_entry_rec)
        save()
        def _prog42(_n, _it=it):
            if _n == 0:
                return
            _rec = {'event': 'subproblem_progress', 'iteration': _it,
                    'operator_evals_completed': int(_n),
                    'elapsed_seconds': float(time.monotonic() - start_wall)}
            out.setdefault('stage_c_progress', []).append(_rec)
            append_progress(_rec)
        # R42A2-04: immediate pre-invocation recheck (entry publication
        # above may itself have consumed the allowance).
        if deadline_expired(_sub_deadline):
            newton_status = 'SUBPROBLEM_WORK_LIMIT'; out['status'] = 'FAIL_SUBPROBLEM_WORK_LIMIT'
            _rec = {'event': 'subproblem_expired_before_invocation', 'iteration': it,
                    'cumulative_subproblem_seconds': float(_cum_subproblem_s[0]),
                    'elapsed_seconds': float(time.monotonic() - start_wall)}
            out.setdefault('stage_c_progress', []).append(_rec)
            append_progress(_rec)
            out['newton_trace'].append({'iteration': it, 'event': 'subproblem_expired_before_invocation',
                                        'factorization_attempt': int(linear_solves[0])})
            save(); break
        _sub_start42 = time.monotonic()
        linear_solves[0] += 1  # actual helper invocation charged here
        _p_tr = None; _tr_diag = None; _se = None
        try:
            _p_tr, _tr_diag = trust_region_step(
                Jcur, F, x[nf:nf + npd],
                np.full(npd, -np.inf), np.full(npd, np.inf),
                lower, upper, fixed, _delta_tr,
                max_solves=max(1, LIM['maximum_total_coupled_linear_solves'] - linear_solves[0]),
                deadline=_sub_deadline, progress_cb=_prog42)
        except Exception as _exc:
            _se = _exc
        finally:
            # Caller-side COMPLETE invocation time (setup + solve +
            # failure paths), charged exactly once (R42A-02/R42A-08).
            _elapsed42 = float(time.monotonic() - _sub_start42)
            _cum_subproblem_s[0] += _elapsed42
            if _tr_diag is not None:
                _tr_diag['caller_elapsed_seconds'] = _elapsed42
                _tr_diag['cumulative_subproblem_seconds'] = float(_cum_subproblem_s[0])
        if _se is not None:
            # Operation 042: distinguished bounded-work failure (no
            # candidate returned) vs numerical breakdown.
            try:
                from reduced_space_pdas_newton import SubproblemWorkLimitExceeded as _SWLE
            except Exception:
                _SWLE = ()
            if _SWLE and isinstance(_se, _SWLE):
                newton_status = 'SUBPROBLEM_WORK_LIMIT'; out['status'] = 'FAIL_SUBPROBLEM_WORK_LIMIT'
                _snap = getattr(_se, 'counter_snapshot', {}) or {}
                _rec = {'event': 'subproblem_work_limit', 'iteration': it,
                        'detail': repr(_se),
                        'counter_snapshot': _snap,
                        'caller_elapsed_seconds': float(_elapsed42),
                        'cumulative_subproblem_seconds': float(_cum_subproblem_s[0]),
                        'elapsed_seconds': float(time.monotonic() - start_wall)}
                out.setdefault('stage_c_progress', []).append(_rec)
                append_progress(_rec)
                out['newton_trace'].append({'iteration': it, 'event': 'subproblem_work_limit',
                                            'detail': repr(_se),
                                            'counter_snapshot': _snap,
                                            'caller_elapsed_seconds': float(_elapsed42),
                                            'factorization_attempt': int(linear_solves[0])})
                save(); break
            newton_status = 'SINGULAR_OR_FAILED_LINEAR_SOLVE'; out['status'] = 'FAIL_COUPLED_LINEAR_SOLVE'
            out['newton_trace'].append({'iteration': it, 'event': 'trust_region_failure', 'detail': repr(_se),
                                        'factorization_attempt': int(linear_solves[0])}); save(); break
        _du_r = _p_tr[0:nf]; _dd_r = _p_tr[nf:nf + npd]; _dlam_r = _p_tr[nf + npd:nf + 2 * npd]
        p = _p_tr
        _diag = {'backward_error_eta': float(_tr_diag.get('model_backward_error_eta', np.inf))}
        # R38A-01/02: TRUE directional validation (piecewise projection
        # derivative), genuine backward error kept separate from the
        # absolute model residual. Fail-closed on any violation.
        try:
            _vdiag = validate_trust_region_direction(
                _p_tr, F, Jcur, x[nf:nf + npd] + x[nf + npd:nf + 2 * npd],
                lower, upper, fixed, x[nf:nf + npd])
        except Exception as _ve:
            newton_status = 'FAIL_FEASIBLE_NEWTON_DIRECTION'; out['status'] = 'FAIL_FEASIBLE_NEWTON_DIRECTION'
            out['newton_trace'].append({'iteration': it, 'event': 'trust_region_validation_failure',
                                        'detail': repr(_ve), 'factorization_attempt': int(linear_solves[0])}); save(); break
        if (not np.isfinite(_vdiag['directional_merit_slope'])
                or (_vdiag['directional_merit_slope'] >= 0.0 and float(np.max(np.abs(F))) >= THR)):
            newton_status = 'NON_DESCENT_LINEAR_DIRECTION'; out['status'] = 'FAIL_COUPLED_LINEAR_SOLVE'
            out['newton_trace'].append({'iteration': it, 'event': 'trust_region_nondescent',
                                        'slope': _vdiag['directional_merit_slope'],
                                        'factorization_attempt': int(linear_solves[0])}); save(); break
        # R42A2-01: enforce selected-model decrease BEFORE Armijo (the
        # validator already fails closed; this production gate makes the
        # contract explicit and records the rejection event).
        _mslope = float(_vdiag.get('selected_model_slope', np.nan))
        _mbound = float(_vdiag.get('selected_model_decrease_alpha_bound', 0.0))
        if not (np.isfinite(_mslope) and _mslope < 0.0 and _mbound > 0.0):
            newton_status = 'FAIL_SELECTED_MODEL_DESCENT'; out['status'] = 'FAIL_SELECTED_MODEL_DESCENT'
            out['newton_trace'].append({'iteration': it, 'event': 'selected_model_nondescent',
                                        'selected_model_slope': _mslope,
                                        'selected_model_decrease_alpha_bound': _mbound,
                                        'factorization_attempt': int(linear_solves[0])}); save(); break
        _act_idx = initial_active_membership(
            x[nf:nf + npd] + x[nf + npd:nf + 2 * npd], lower, upper, fixed)
        # Defensive invariant only (R42A-02): prospective enforcement
        # already prevents invocation with insufficient allowance; this
        # guards against accounting drift.
        if _cum_subproblem_s[0] > float(_cfg42['max_cumulative_subproblem_wall_seconds']):
            newton_status = 'CUMULATIVE_SUBPROBLEM_LIMIT'
            out['status'] = 'FAIL_SUBPROBLEM_WORK_LIMIT'
            _rec = {'event': 'cumulative_subproblem_limit', 'iteration': it,
                    'cumulative_subproblem_seconds': float(_cum_subproblem_s[0])}
            out.setdefault('stage_c_progress', []).append(_rec)
            append_progress(_rec)
            out['newton_trace'].append({'iteration': it, 'event': 'cumulative_subproblem_limit',
                                        'factorization_attempt': int(linear_solves[0])})
            save(); break
        out['newton_trace'].append({'iteration': it, 'event': 'trust_region_direction',
                                    'delta_tr': _delta_tr, 'tr_status': _tr_diag.get('status'),
                                    'tr_inexact': _tr_diag.get('inexact'),
                                    'tr_niter': _tr_diag.get('trf_niter'),
                                    'operator_evals': _tr_diag.get('operator_evals'),
                                    'operator_attempted': _tr_diag.get('operator_attempted'),
                                    'operator_forward_completed': _tr_diag.get('operator_forward_completed'),
                                    'operator_transpose_completed': _tr_diag.get('operator_transpose_completed'),
                                    'subproblem_seconds': _tr_diag.get('subproblem_seconds'),
                                    'caller_elapsed_seconds': _tr_diag.get('caller_elapsed_seconds'),
                                    'cumulative_subproblem_seconds': _tr_diag.get('cumulative_subproblem_seconds'),
                                    'selected_model_slope': _vdiag.get('selected_model_slope'),
                                    'selected_model_decrease_alpha_bound': _vdiag.get('selected_model_decrease_alpha_bound'),
                                    'tr_optimality': _tr_diag.get('optimality'),
                                    'model_residual_inf': _tr_diag.get('model_residual_inf'),
                                    'model_backward_error_eta': _tr_diag.get('model_backward_error_eta'),
                                    'directional_residual_inf': _vdiag.get('directional_residual_inf'),
                                    'directional_merit_slope': _vdiag.get('directional_merit_slope'),
                                    'feasible_amax': _vdiag.get('feasible_amax'),
                                    'p_d_inf_norm': _tr_diag.get('p_d_inf_norm'),
                                    'factorization_attempt': int(linear_solves[0])})
        _resolved = True
        _z_tr = x[nf:nf + npd] + x[nf + npd:nf + 2 * npd]
        _z = _z_tr
        # Op038-R3: shared actual-residual Armijo acceptance on the TR path.
        # The legacy exact-Newton guard below is bypassed ONLY for this
        # validated Gauss-Newton direction class (slope/feasibility already
        # verified by validate_trust_region_direction); the fallback path
        # keeps the exact-Newton guard unchanged.
        # Operation 042-R1 (R42A-09): charge each attempted Armijo trial
        # prospectively inside the residual callback, so a callback
        # exception cannot erase trial accounting. Execution-limit
        # exceptions are classified separately from direction failure.
        _trial_attempts42 = [0]
        def _resid_cb(_xt):
            _trial_attempts42[0] += 1
            _u, _d, _l = state_from(_xt)
            return assemble_c(_u, _d, _l, False)[0]
        _remaining_trials = int(LIM['maximum_total_backtracking_trials']) - int(total_trials)
        if _remaining_trials <= 0:
            newton_status = 'BACKTRACKING_TOTAL_LIMIT'; out['status'] = 'FAIL_BACKTRACKING'; save(); break
        _allowed_trials = min(int(LIM['maximum_backtracking_trials_per_iteration']), _remaining_trials)
        _trial_rows = []
        _attempted_cands42 = [0]
        try:
            _acc, _alpha_acc, _F_acc, _m_acc, _trial_rows = armijo_acceptance(
                _resid_cb, x, F, _p_tr, float(_vdiag['directional_merit_slope']),
                lower, upper, fixed, nf,
                max_trials=_allowed_trials,
                model_slope=_mslope, model_alpha_bound=_mbound,
                trial_evidence=_trial_rows, attempted_counter=_attempted_cands42)
        except Exception as _ae:
            # R42A3-03: caller-owned evidence/counter survive interruption.
            total_trials += max(int(_trial_attempts42[0]), int(_attempted_cands42[0]))
            # assemble_c raises ExecutionLimit('WALL'/'ASSEMBLY_BUDGET')
            # on the registered wall/assembly budgets (see budget_guard).
            if type(_ae).__name__ == 'ExecutionLimit' or 'ExecutionLimit' in repr(_ae) or 'ASSEMBLY_BUDGET' in repr(_ae):
                newton_status = 'FAIL_EXECUTION_LIMIT'; out['status'] = 'FAIL_EXECUTION_LIMIT'
                out['newton_trace'].append({'iteration': it, 'event': 'armijo_execution_limit',
                                            'detail': repr(_ae),
                                            'attempted_trials': int(_trial_attempts42[0]),
                                            'trials': _trial_rows,
                                            'factorization_attempt': int(linear_solves[0])}); save(); break
            newton_status = 'FAIL_FEASIBLE_NEWTON_DIRECTION'; out['status'] = 'FAIL_FEASIBLE_NEWTON_DIRECTION'
            out['newton_trace'].append({'iteration': it, 'event': 'armijo_acceptance_failure',
                                        'detail': repr(_ae),
                                        'attempted_trials': int(_trial_attempts42[0]),
                                        'trials': _trial_rows,
                                        'factorization_attempt': int(linear_solves[0])}); save(); break
        _attempted_cands = max(int(_trial_attempts42[0]), int(_attempted_cands42[0]))
        for _r in _trial_rows:
            if isinstance(_r, dict) and 'attempted_candidates' in _r:
                _attempted_cands = max(_attempted_cands, int(_r['attempted_candidates']))
        total_trials += _attempted_cands
        if total_trials > LIM['maximum_total_backtracking_trials']:
            # Defensive only: _allowed_trials prospectively prevents exceedance.
            newton_status = 'BACKTRACKING_TOTAL_LIMIT'; out['status'] = 'FAIL_BACKTRACKING'; save(); break
        if not _acc:
            newton_status = 'BACKTRACKING_EXHAUSTED'; out['status'] = 'FAIL_BACKTRACKING'
            out['newton_trace'].append({'iteration': it, 'event': 'armijo_exhausted',
                                        'trials': _trial_rows,
                                        'attempted_trials': int(_trial_attempts42[0]),
                                        'factorization_attempt': int(linear_solves[0])}); save(); break
        # R42A3-01: model-decrease interval is enforced per-trial inside
        # armijo_acceptance (backtracking, never post-hoc termination).
        _x_prev_tr = x.copy()
        x = x + _alpha_acc * _p_tr
        xfin = x.copy()
        _Fx_tr, _Jx_tr, _Ru_tr, _Rd_tr, _Ph_tr = assemble_c(state_from(x)[0], state_from(x)[1], state_from(x)[2], False)
        _Fu_tr = float(np.max(np.abs(_Ru_tr[free]))); _Fd_tr = float(np.max(np.abs(_Rd_tr))); _Fp_tr = float(np.max(np.abs(_Ph_tr)))
        out['newton_trace'].append({'iteration': it, 'event': 'accepted_step',
                                    'F_combined_inf': float(np.max(np.abs(_Fx_tr))),
                                    'F_mechanical_inf': _Fu_tr, 'F_phase_stationarity_inf': _Fd_tr,
                                    'F_projection_inf': _Fp_tr,
                                    'direction_class': 'GAUSS_NEWTON_FEASIBLE_DESCENT',
                                    'directional_merit_slope': float(_vdiag['directional_merit_slope']),
                                    'directional_residual_inf': float(_vdiag['directional_residual_inf']),
                                    'model_backward_error_eta': float(_tr_diag.get('model_backward_error_eta', np.inf)),
                                    'step_length_final': float(_alpha_acc),
                                    'step_inf': float(np.max(np.abs(x - _x_prev_tr))),
                                    'merit_prev': 0.5 * float(F @ F), 'merit_new': float(_m_acc),
                                    'trials': _trial_rows,
                                    'factorization_attempt': int(linear_solves[0])})
        save()
        if _Fu_tr < THR and _Fd_tr < THR and _Fp_tr < THR:
            newton_status = 'CONVERGED'; out['status'] = 'COUPLED_RESIDUAL_PASS'; break
        continue
        # Operation 031/032 legacy fallback below executes only when the
        # trust-region primary did not resolve (never on the TR path).
        # inner active-set correction loop (R31A-01). Exact-switch rows may
        # move to the active branch (direction-consistent generalized
        # derivative); strictly interior blockers fail closed.
        if not _resolved:
            _z = x[nf:nf + npd] + x[nf + npd:nf + 2 * npd]
            _branch = cdv.projection_classify(_z, lower, upper, fixed, exact_tol=0.0)
            _act_idx = initial_active_membership(_z, lower, upper, fixed)
            _classifier_idx = np.flatnonzero((_branch == 1) | (_branch == 2) | (_branch == 3))
            if not np.array_equal(_act_idx, _classifier_idx):
                newton_status = 'FAIL_FEASIBLE_NEWTON_DIRECTION'; out['status'] = 'FAIL_FEASIBLE_NEWTON_DIRECTION'
                out['newton_trace'].append({'iteration': it, 'event': 'initial_membership_mismatch',
                                            'helper_sha256': active_set_digest(_act_idx),
                                            'classifier_sha256': active_set_digest(_classifier_idx)}); save(); break
            out.setdefault('stage_c_initial_residuals', []).append({
                'iteration': it,
                'combined_inf': float(np.max(np.abs(F))) if F.size else 0.0,
                'mechanical_inf': float(np.max(np.abs(F[0:nf]))) if nf else 0.0,
                'phase_stationarity_inf': float(np.max(np.abs(F[nf:nf + npd]))) if npd else 0.0,
                'projection_inf': float(np.max(np.abs(F[nf + npd:]))) if npd else 0.0,
                'branch_counts': {str(int(v)): int(np.sum(_branch == v)) for v in range(6)},
                'initial_active_sha256': active_set_digest(_act_idx)})
            _dd_A, _act_mask = reconstruct_prescribed_increments(
                x[nf:nf + npd], _z, lower, upper, fixed, _act_idx)
            _Rd_raw = F[nf:nf + npd] - x[nf + npd:nf + 2 * npd]
            _Kuu = Jcur[0:nf, 0:nf]; _Kud = Jcur[0:nf, nf:nf + npd]
            _Kdu = Jcur[nf:nf + npd, 0:nf]; _Kdd = Jcur[nf:nf + npd, nf:nf + npd]
            _seen_act = set()
            p = None; lin_res = None; _eta = None; _diag = None
            _resolved = False
            for _corr in range(21):
                _sig_act = hashlib.sha256(_act_idx.tobytes()).digest()
                if _sig_act in _seen_act:
                    newton_status = 'FAIL_FEASIBLE_NEWTON_DIRECTION'; out['status'] = 'FAIL_FEASIBLE_NEWTON_DIRECTION'
                    out['newton_trace'].append({'iteration': it, 'event': 'active_set_cycle', 'corr': _corr}); save(); break
                _seen_act.add(_sig_act)
                if linear_solves[0] >= LIM['maximum_total_coupled_linear_solves']:
                    newton_status = 'LINEAR_SOLVE_LIMIT'; out['status'] = 'FAIL_EXECUTION_LIMIT'; save(); break
                linear_solves[0] += 1  # R32A-08: charge attempt BEFORE invocation
                _cons_ok, _cons_bad = (True, [])
                try:
                    _du_r, _dd_r, _dlam_r, _diag = reduced_kkt_solve_full(
                        _Kuu, _Kud, _Kdu, _Kdd, F[0:nf], _Rd_raw, x[nf + npd:nf + 2 * npd],
                        _act_idx, _dd_A)
                    _cons_ok, _cons_bad = exact_switch_consistency(
                        _dd_r, _dlam_r, _z, lower, upper, fixed, _act_idx)
                except Exception as se:
                    newton_status = 'SINGULAR_OR_FAILED_LINEAR_SOLVE'; out['status'] = 'FAIL_COUPLED_LINEAR_SOLVE'
                    out['newton_trace'].append({'iteration': it, 'event': 'linear_solve_failure', 'detail': repr(se)}); save(); break
                p = np.concatenate([_du_r, _dd_r, _dlam_r])
                if np.any(~np.isfinite(p)) or not np.isfinite(_diag['backward_error_eta']):
                    newton_status = 'INVALID_LINEAR_DIRECTION'; out['status'] = 'FAIL_COUPLED_LINEAR_SOLVE'; save(); break
                _amax_c, _blk_c = feasible_step_length(x[nf:nf + npd], _dd_r, lower, upper)
                # Finite-step policy: only positive finite or +inf admit a step.
                if not feasible_step_is_valid(_amax_c) and _amax_c != 0.0:
                    newton_status = 'FAIL_FEASIBLE_NEWTON_DIRECTION'; out['status'] = 'FAIL_FEASIBLE_NEWTON_DIRECTION'
                    out['newton_trace'].append({'iteration': it, 'event': 'invalid_feasible_step',
                                                'corr': _corr, 'amax': ('nan' if np.isnan(_amax_c) else float(_amax_c)),
                                                'blocker_idx': int(_blk_c) if _blk_c is not None else -1,
                                                'active_set_sha256': active_set_digest(_act_idx),
                                                'changed_rows_sha256': changed_rows_digest([], []),
                                                'factorization_attempt': int(linear_solves[0])}); save(); break
                # Op036 bidirectional correction (simultaneous release+activate)
                # with complete per-factorization diagnostics on every attempt:
                _new_act, _cdiag = correct_active_set(_dd_r, _dlam_r, _z, lower, upper, fixed, _act_idx)
                _corr_record = {'iteration': it, 'event': 'correction',
                                'corr': _corr, 'factorization_attempt': int(linear_solves[0]),
                                'active_before': int(len(_act_idx)),
                                'active_after': int(len(_new_act)),
                                'active_before_sha256': active_set_digest(_act_idx),
                                'active_after_sha256': active_set_digest(_new_act),
                                'changed_rows_sha256': changed_rows_digest(
                                    _cdiag['release_idx'], _cdiag['activate_idx']),
                                'release_count': _cdiag['release_count'],
                                'activate_count': _cdiag['activate_count'],
                                'release_idx': _cdiag['release_idx'][:50],
                                'activate_idx': _cdiag['activate_idx'][:50],
                                'max_violation_lower': _cdiag['max_violation_lower'],
                                'max_violation_upper': _cdiag['max_violation_upper'],
                                'amax': float(_amax_c) if np.isfinite(_amax_c) else 'inf',
                                'blocker_idx': int(_blk_c) if _blk_c is not None else -1,
                                'eta_reduced': float(_diag['backward_error_eta']),
                                'exact_switch_consistent_before': bool(_cons_ok)}
                out['newton_trace'].append(_corr_record)
                if _cdiag['changed']:
                    _act_idx = _new_act
                    _dd_A, _act_mask = reconstruct_prescribed_increments(
                        x[nf:nf + npd], _z, lower, upper, fixed, _act_idx)
                    continue
                if feasible_step_is_valid(_amax_c):
                    _resolved = True
                    _corr_record['terminal_reason'] = 'consistent_positive_step'
                    break
                # Zero-blocking at _blk_c: admissible only at an exact switch.
                # Use the SAME complete-membership reconstruction as every other
                # membership change; never patch a single prescribed increment.
                _at_lo_sw, _at_up_sw = exact_switch_active_move(_z, x[nf:nf + npd], x[nf + npd:nf + 2 * npd], lower, upper, fixed)
                if _blk_c is not None and _blk_c >= 0 and (_at_lo_sw[_blk_c] or _at_up_sw[_blk_c]):
                    if _blk_c in _act_idx:
                        _corr_record['terminal_reason'] = 'zero_blocker_already_active'
                        newton_status = 'FAIL_FEASIBLE_NEWTON_DIRECTION'; out['status'] = 'FAIL_FEASIBLE_NEWTON_DIRECTION'; save(); break
                    _act_before_zero = _act_idx.copy()
                    _act_idx = np.sort(np.append(_act_idx, _blk_c))
                    _dd_A, _act_mask = reconstruct_prescribed_increments(
                        x[nf:nf + npd], _z, lower, upper, fixed, _act_idx)
                    _corr_record.update({
                        'zero_blocking_activation_idx': int(_blk_c),
                        'zero_blocking_active_before_sha256': active_set_digest(_act_before_zero),
                        'zero_blocking_active_after_sha256': active_set_digest(_act_idx),
                        'zero_blocking_changed_rows_sha256': changed_rows_digest([], [_blk_c]),
                        'terminal_reason': 'zero_blocking_exact_switch_activation'})
                    continue
                newton_status = 'FAIL_FEASIBLE_NEWTON_DIRECTION'; out['status'] = 'FAIL_FEASIBLE_NEWTON_DIRECTION'
                out['newton_trace'].append({'iteration': it, 'event': 'interior_blocker_unresolved',
                                            'blocker_idx': int(_blk_c) if _blk_c is not None else -1, 'corr': _corr}); save(); break
        if p is None or not _resolved:
            if newton_status in ('ITERATION_LIMIT',):
                newton_status = 'FAIL_FEASIBLE_NEWTON_DIRECTION'; out['status'] = 'FAIL_FEASIBLE_NEWTON_DIRECTION'
            save(); break
        # Full linearized residual + FULL backward error guard (R31A-03)
        # on the SELECTED-branch Jacobian (R32A-03): projection rows for
        # the final corrected active set (active/fixed: Pd=-1, Pl=0;
        # inactive: Pd=0, Pl=1). Physical F unchanged.
        _Jsel = Jcur.tolil()
        _pd_row = np.where(np.isin(np.arange(npd), _act_idx), -1.0, 0.0)
        _pl_row = np.where(np.isin(np.arange(npd), _act_idx), 0.0, 1.0)
        for _ri in range(npd):
            _Jsel[nf + npd + _ri, nf + _ri] = _pd_row[_ri]
            _Jsel[nf + npd + _ri, nf + npd + _ri] = _pl_row[_ri]
        _Jsel = _Jsel.tocsc()
        lin_res = float(np.max(np.abs(_Jsel @ p + F)))
        _eta_red = float(_diag['backward_error_eta'])
        _eta_full = float(full_backward_error(_Jsel, p, F))
        _eta = max(_eta_red, _eta_full)
        _finite_ok = bool(np.all(np.isfinite(_Jsel.data)) and np.isfinite(lin_res)
                          and np.isfinite(_eta_red) and np.isfinite(_eta_full) and np.isfinite(_eta))
        if (not _finite_ok) or lin_res >= 1e-8 * max(1.0, float(np.max(np.abs(F)))) or _eta > 1e-10:
            newton_status = 'INACCURATE_LINEAR_DIRECTION'; out['status'] = 'FAIL_COUPLED_LINEAR_SOLVE'
            out['newton_trace'].append({'iteration': it, 'event': 'linear_guard_reject',
                                        'lin_res': lin_res, 'eta_reduced': _eta_red, 'eta_full': _eta_full}); save(); break
        Fnorm = float(np.max(np.abs(F)))
        m_prev = 0.5 * float(F @ F)
        # Direction-consistent slope (R31A-02): projection rows use the
        # one-sided directional derivative at exact switches (all six
        # branch classes via the corrected production helper).
        _Jp = _Jsel @ p
        _Jp[nf + npd:] = directional_projection_deriv(_dd_r, _dlam_r, _z, lower, upper, fixed)
        slope = float(F @ _Jp)
        _converged_now = bool(Fnorm < THR)
        if not np.isfinite(slope) or (slope >= 0.0 and not _converged_now):
            newton_status = 'NON_DESCENT_LINEAR_DIRECTION'; out['status'] = 'FAIL_COUPLED_LINEAR_SOLVE'; save(); break
        dblk = x[nf:nf + npd]; pblk = _dd_r
        a_dmax, _blocker = feasible_step_length(dblk, pblk, lower, upper)
        if not feasible_step_is_valid(a_dmax):
            newton_status = 'FAIL_FEASIBLE_NEWTON_DIRECTION'; out['status'] = 'FAIL_FEASIBLE_NEWTON_DIRECTION'
            out['newton_trace'].append({'iteration': it, 'event': 'invalid_feasible_step_final',
                                        'amax': ('nan' if np.isnan(a_dmax) else float(a_dmax)),
                                        'blocker_idx': int(_blocker) if _blocker is not None else -1}); save(); break
        a0 = min(1.0, float(a_dmax)) if np.isfinite(a_dmax) else 1.0
        act_lo = ((dd[pidx] <= lower + 1e-14) & ~fixed)
        act_up = ((dd[pidx] >= upper - 1e-14) & ~fixed)
        sig = (hashlib.sha256(np.round(x, 12).tobytes()).digest(),
               hashlib.sha256(act_lo.tobytes() + act_up.tobytes()).digest())
        if sig in seen_states:
            newton_status = 'RECURRENT_CYCLE'; out['status'] = 'FAIL_RECURRENT_CYCLE'; save(); break
        seen_states.add(sig)
        # Safeguarded residual merit (m = 0.5*||F||^2, Armijo c=0.1 with the documented
        # descent surrogate grad_m.p := -||F||^2 for the unsymmetric generalized KKT
        # tangent; a globalization safeguard, not a physical potential) with feasible
        # backtracking. ONE KKT factorization per Newton iteration is reused across all
        # backtracking trials (documented solve convention). A zero blocking step is
        # resolved against a consistent active set: u advances by its Newton component, d
        # is held at its feasible value (material bounds exact, no silent clipping),
        # multipliers are refit at the resolved active set, and a zero-length state step
        # is recorded but never counted as accepted progress.
        # Operation 031 globalization: feasible Armijo backtracking on the
        # ACTUAL reduced direction. No clipping, no post-direction refit.
        # Zero-blocking (a0==0) is resolved at the NEXT iteration by the
        # recomputed active set (blocker row recorded), never by reusing a
        # mechanical component computed with discarded damage increments.
        x_prev = x.copy()
        alpha = a0
        trial_rows = []
        accepted = False
        if a0 == 0.0 and not _converged_now:
            # Unreachable after inner correction loop resolution (a0>0 by
            # construction); retained fail-closed guard only.
            newton_status = 'FAIL_FEASIBLE_NEWTON_DIRECTION'; out['status'] = 'FAIL_FEASIBLE_NEWTON_DIRECTION'
            out['newton_trace'].append({'iteration': it, 'event': 'zero_blocking_unresolved',
                                        'blocker_idx': int(_blocker) if _blocker is not None else -1,
                                        'linear_solve_residual_inf': lin_res,
                                        'backward_error_eta': _eta, 'merit_prev': m_prev,
                                        'accepted': False, 'step_length_final': 0.0,
                                        'trials': trial_rows})
            save(); break
        for tr in range(1, LIM['maximum_backtracking_trials_per_iteration'] + 1):
            if total_trials >= LIM['maximum_total_backtracking_trials']:
                newton_status = 'BACKTRACKING_TOTAL_LIMIT'; out['status'] = 'FAIL_BACKTRACKING'; save(); break
            total_trials += 1
            xn = x_prev + alpha * p
            un, dn, ln = state_from(xn)
            dn_ph = dn[pidx]
            feasible = bool(np.all(dn_ph >= lower - 1e-15) and np.all(dn_ph <= upper + 1e-15)
                            and np.all(np.isfinite(xn)))
            if not feasible:
                trial_rows.append({'trial': tr - 1, 'alpha': alpha, 'merit': None,
                                   'armijo_pass': False, 'feasible': False, 'clipped': False})
                alpha *= 0.5
                continue
            Fe = assemble_c(un, dn, ln, False)[0]
            if not np.all(np.isfinite(Fe)):
                trial_rows.append({'trial': tr - 1, 'alpha': alpha, 'merit': None,
                                   'armijo_pass': False, 'feasible': True, 'clipped': False})
                alpha *= 0.5
                continue
            m_new = 0.5 * float(Fe @ Fe)
            armijo = m_new <= m_prev + 0.1 * alpha * slope
            act_sizes = {'lower_tight': int(np.sum((dn[pidx] <= lower + 1e-14) & ~fixed)),
                         'upper_tight': int(np.sum((dn[pidx] >= upper - 1e-14) & ~fixed)),
                         'interior': int(np.sum(((dn[pidx] > lower + 1e-14) & (dn[pidx] < upper - 1e-14)) & ~fixed)),
                         'fixed': int(fixed.sum())}
            row = {'trial': tr - 1, 'alpha': alpha, 'merit': m_new, 'armijo_pass': bool(armijo),
                   'feasible': True,
                   'active_sizes': act_sizes,
                   'signed_damage_move_inf': float(np.max(np.abs(dn[pidx] - x_prev[nf:nf + npd]))),
                   'signed_damage_move_min': float(np.min(dn[pidx] - x_prev[nf:nf + npd])),
                   'clipped': False}
            trial_rows.append(row)
            if armijo:
                x = xn.copy()
                xfin = x.copy()  # R31A-07: authoritative accepted state NOW
                accepted = True; break
            alpha *= 0.5
        if not accepted:
            newton_status = 'BACKTRACKING_EXHAUSTED'; out['status'] = 'FAIL_BACKTRACKING'; save(); break
        Fx, Jx2, Ru, Rd, Ph = assemble_c(state_from(x)[0], state_from(x)[1], state_from(x)[2], False)
        Fu, Fd, Fp = float(np.max(np.abs(Ru[free]))), float(np.max(np.abs(Rd))), float(np.max(np.abs(Ph)))
        step_inf = float(np.max(np.abs(x - x_prev)))
        xfin = x.copy()
        out['newton_trace'].append({'iteration': it, 'F_combined_inf': float(np.max(np.abs(Fx))),
                                    'F_mechanical_inf': Fu, 'F_phase_stationarity_inf': Fd, 'F_projection_inf': Fp,
                                    'linear_solve_residual_inf': lin_res, 'backward_error_eta': _eta,
                                    'blocker_idx': int(_blocker) if _blocker is not None else -1,
                                    'merit_prev': m_prev,
                                    'accepted': True, 'step_length_final': alpha, 'step_inf': step_inf,
                                    'trials': trial_rows})
        save()
        if step_inf < 1e-15 * max(1.0, float(np.max(np.abs(x)))):
            stagnation += 1
            if stagnation >= 3:
                newton_status = 'ARITHMETIC_STAGNATION'; out['status'] = 'FAIL_ARITHMETIC_STAGNATION'; save(); break
        else:
            stagnation = 0
        if Fu < THR and Fd < THR and Fp < THR:
            newton_status = 'CONVERGED'
            out['status'] = 'COUPLED_RESIDUAL_PASS'
            break
        if it % 5 == 0:
            print('NEWTON', it, 'combined', float(np.max(np.abs(Fx))), 'trials', len(trial_rows), flush=True)
    else:
        # R47R4-02: empty experimental-mode loop must NOT overwrite the
        # experimental terminal outcome with a strict iteration limit.
        if not EXP_TOL_ENABLED:
            newton_status = 'NEWTON_ITERATION_LIMIT'
            out['status'] = 'FAIL_EXECUTION_LIMIT'
        else:
            newton_status = out.get('experimental_precheck_status', 'EXPERIMENTAL_PRECHECK_RECORDED')
    out['newton_status'] = newton_status
    # Operation 047 experimental continuation now runs BEFORE the strict loop (RELEASE3, R47R2-05).
    # The former post-loop evaluator block was removed (superseded; strict outcome below preserved).
    out['newton_iterations_used'] = min(len(out['newton_trace']), LIM['maximum_coupled_newton_iterations'])
    out['coupled_linear_solves_used'] = linear_solves[0]
    out['backtracking_trials_used'] = int(total_trials47[0]) if EXP_TOL_ENABLED else int(total_trials)
    out['backtracking_trials_strict_path'] = int(total_trials)
    out['backtracking_trials_experimental_path'] = int(total_trials47[0])
    out['assembly_calls_used'] = assembly_calls[0]
    out['committed_history_immutable'] = bool(np.array_equal(hq0, z['hq']) and np.array_equal(ht0, z['ht']) and np.array_equal(lb, z['lb']))
    dfin = xfin[nf:nf + npd]
    raw_donor_d = z['d'][pidx]
    out['signed_damage_change_vs_raw_donor'] = {'min': float(np.min(dfin - raw_donor_d)), 'max': float(np.max(dfin - raw_donor_d))}
    out['signed_damage_change_vs_clipped_donor'] = {'min': float(np.min(dfin - donor_d_clip)), 'max': float(np.max(dfin - donor_d_clip))}
    hfq, hft = gf._update_h_trial(mod, state_from(xfin)[0], hq0, ht0)
    out['signed_history_change_vs_H15'] = {'min': float(min(np.min(hfq - hq0), np.min(hft - ht0))),
                                           'max': float(max(np.max(hfq - hq0), np.max(hft - ht0)))}
    out['phase_lower_violation_max'] = float(np.max(lower - dfin))
    out['phase_upper_violation_max'] = float(np.max(dfin - upper))

    # ================= STAGE D: candidate scientific audit (residual pass only) =================
    if out['status'] == 'COUPLED_RESIDUAL_PASS':
        uu, dd, ll = state_from(xfin)
        rf_v, _, Ru_f, Rd_f, Ph_f = assemble_c(uu, dd, ll, False)
        out['candidate_reassembled_residuals'] = {
            'mechanical_inf': float(np.max(np.abs(Ru_f[free]))),
            'phase_stationarity_inf': float(np.max(np.abs(Rd_f))),
            'projection_inf': float(np.max(np.abs(Ph_f))),
            'combined_inf': float(np.max(np.abs(rf_v)))}
        if not (out['candidate_reassembled_residuals']['combined_inf'] < THR):
            out['status'] = 'FAIL_FULL_AUDIT'; out['audit_failure'] = 'reassembled residual gate'
        rf2 = sum(float(Ru_f[2 * ix[n] + 1]) for n in nsets['N_UPPER_HOLE'])
        out['reaction_force_sum_kN'] = rf2
        rf = {int(n): (0.0, 0.0) for n in nids}
        for n in nsets['N_LOWER_HOLE']:
            rf[int(n)] = (float(Ru_f[2 * ix[n]]), float(Ru_f[2 * ix[n] + 1]))
        for n in nsets['N_UPPER_HOLE']:
            rf[int(n)] = (float(Ru_f[2 * ix[n]]), 0.0)
        rf[int(nsets['N_RP'][0])] = (0.0, rf2)
        min_dc = out['signed_damage_change_vs_raw_donor']['min']; min_hc = out['signed_history_change_vs_H15']['min']
        hnew = {}
        for i, e in enumerate(mod['q_eids']):
            for g in range(1, 5):
                hnew[(int(e), g)] = float(hfq[i, g - 1])
        for i, e in enumerate(mod['t_eids']):
            hnew[(int(e), 1)] = float(hft[i])
        ud = {n: uu[ix[n]].tolist() for n in nids}
        dd_map = {n: float(dd[ix[n]]) for n in mod['phase_nids']}
        ld_map = {n: float(ll[ix[n]]) for n in mod['phase_nids']}
        lbd = {n: float(lb[ix[n]]) for n in mod['phase_nids']}
        prev = {int(n): float(z['d'][ix[n]]) for n in mod['phase_nids']}
        ubd = {int(nids[i]): float(upper[j]) for j, i in enumerate(pidx)}
        a = v.sl.audit_full_geometry_case3_increment(nodes, quads, tris, nsets, v.pr.PROPS_MAT, ud, rf, dd_map, ld_map, hnew, lbd, ubd, d_prev_by_nid=prev, pen_c=1.0)
        out['seven_residuals'] = qa.compact_7res(a)
        energy_keys = ('e_elas_kNmm', 'e_frac_kNmm', 'e_total_kNmm')
        energy_complete = bool(all(('e_elas_kNmm' in a) and ('e_frac_kNmm' in a) and ('e_total_kNmm' in a)
                                   and np.isfinite(a.get(k, np.nan)) for k in energy_keys))
        out['physical_elastic_energy_kNmm'] = float(a['e_elas_kNmm']) if 'e_elas_kNmm' in a else None
        out['physical_fracture_energy_kNmm'] = float(a['e_frac_kNmm']) if 'e_frac_kNmm' in a else None
        out['energy_evidence_complete'] = energy_complete
        last_inc = prior['increments'][-1]
        rf2_recon_prev = last_inc.get('rf2_recon_kN')
        e_tot_prev = last_inc.get('e_total_audit_kNmm')
        work_endpoint = (0.5 * (rf2_recon_prev + rf2) * (target - donor_u)) if rf2_recon_prev is not None else None
        de = (a['e_total_kNmm'] - e_tot_prev) if ('e_total_kNmm' in a and e_tot_prev is not None) else None
        out['external_work'] = {'endpoint_trapezoidal_estimate_kNmm': (float(work_endpoint) if work_endpoint is not None else None),
                                 'path_integrated_work': 'NOT_ESTABLISHED (no path-integrated channel; endpoint trapezoid only)',
                                 'energy_change_vs_donor_kNmm': (float(de) if de is not None else None),
                                 'energy_defect_kNmm': (float(work_endpoint - de) if (work_endpoint is not None and de is not None) else None),
                                 'path_integrated_established': False,
                                 'evidence_complete': False}
        out['audit_pass'] = bool(a['pass'])
        if out['status'] == 'COUPLED_RESIDUAL_PASS':
            if not a['pass']:
                out['status'] = 'FAIL_FULL_AUDIT'; out['audit_failure'] = 'seven-residual audit'
            elif not energy_complete or de is None:
                out['status'] = 'COUPLED_RESIDUAL_PASS_AUDIT_INCOMPLETE'
            elif not out['external_work']['evidence_complete']:
                out['status'] = 'COUPLED_RESIDUAL_PASS_AUDIT_INCOMPLETE'; out['audit_failure'] = 'external work evidence incomplete (path-integrated work not established)'
            elif min_dc < -1e-7 or min_hc < -1e-7:
                out['status'] = 'FAIL_FULL_AUDIT'; out['audit_failure'] = 'signed irreversibility violation vs committed donor'
            elif out['phase_lower_violation_max'] > THR or out['phase_upper_violation_max'] > THR:
                out['status'] = 'FAIL_FULL_AUDIT'; out['audit_failure'] = 'phase bound violation'
            else:
                out['status'] = 'COUPLED_PASS_DIAGNOSTIC_PENDING_REVIEW'
                cand = dict(final_damage=dd.copy(), final_displacement=uu.copy(), final_multiplier=ll.copy(),
                            phase_lower=lower, phase_upper=upper, donor_damage_clipped=donor_d_clip)
                npz = out_dir / 'increment16_1427568_consistent_coupled_newton_r3_DIAGNOSTIC_ONLY.npz'
                np.savez_compressed(npz, **cand, phase_index=np.arange(len(pidx)), final_node=nodes_p,
                                    newton_iterations=len(out['newton_trace']))
                out['candidate_arrays'] = {k: ahash(vv) for k, vv in cand.items()}
    out['physical_candidate_exported'] = out['status'].startswith('COUPLED_PASS')
    out['forward_crack_propagation_established'] = False
    out['noncommitted_diagnostic_only'] = True

    # ================= STAGE E: evidence publication =================
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(14, 4.5))
        its = [t['iteration'] for t in out['newton_trace'] if 'F_combined_inf' in t]
        cm = [t['F_combined_inf'] for t in out['newton_trace'] if 'F_combined_inf' in t]
        def _series(key):
            return [t[key] for t in out['newton_trace'] if key in t]
        me = _series('F_mechanical_inf'); ps = _series('F_phase_stationarity_inf'); pj = _series('F_projection_inf')
        its_m = [t['iteration'] for t in out['newton_trace'] if 'F_mechanical_inf' in t]
        ax[0].semilogy(its, cm, '-', label='combined')
        if its_m:
            ax[0].semilogy(its_m, me, '--', label='mechanical'); ax[0].semilogy(its_m, ps, '--', label='phase stat')
            ax[0].semilogy(its_m, pj, '--', label='projection')
        ax[0].axhline(1e-12, color='r', lw=0.8)
        ax[0].set_xlabel('coupled Newton iteration'); ax[0].set_ylabel('unscaled residual inf-norm')
        ax[0].legend(); ax[0].grid(True, which='both', alpha=0.3)
        nxy = np.array([nodes[n] for n in nids], dtype=float)
        xlim = (float(nxy[:, 0].min()), float(nxy[:, 0].max())); ylim = (float(nxy[:, 1].min()), float(nxy[:, 1].max()))
        dfin = xfin[nf:nf + npd]
        inc = dfin - donor_d_clip
        c0 = max(float(np.abs(inc).max()), 1e-30)
        normD = plt.Normalize(0.0, 1.0); normI = plt.Normalize(-c0, c0)
        pid_of = {int(nids[j]): jj for jj, j in enumerate(pidx)}
        def elmean(arr):
            def _f(e, c):
                idx = np.asarray([pid_of[n] for n in c], dtype=np.int64)
                return float(np.mean(arr[idx]))
            return _f
        ax[1].add_collection(gf._poly_collection_from_mesh(nodes, quads, tris, xlim, ylim, elmean(dfin), cmap='viridis', norm=normD))
        ax[1].set_xlim(xlim); ax[1].set_ylim(ylim); ax[1].set_aspect('equal')
        ax[1].set_title('final nodal-averaged damage (spatial)'); ax[1].axis('off')
        fig2, ax2 = plt.subplots(1, 2, figsize=(14, 4.5))
        ax2[0].add_collection(gf._poly_collection_from_mesh(nodes, quads, tris, xlim, ylim, elmean(donor_d_clip), cmap='viridis', norm=normD))
        ax2[0].set_xlim(xlim); ax2[0].set_ylim(ylim); ax2[0].set_aspect('equal')
        ax2[0].set_title('donor (increment-15) damage'); ax2[0].axis('off')
        ax2[1].add_collection(gf._poly_collection_from_mesh(nodes, quads, tris, xlim, ylim, elmean(inc), cmap='RdBu_r', norm=normI))
        ax2[1].set_xlim(xlim); ax2[1].set_ylim(ylim); ax2[1].set_aspect('equal')
        ax2[1].set_title('signed damage increment (final - donor)'); ax2[1].axis('off')
        fig.tight_layout(); fig.savefig(out_dir / 'fig_1427568_consistent_coupled_newton_r3.png', dpi=140)
        fig2.tight_layout(); fig2.savefig(out_dir / 'fig_1427568_consistent_coupled_newton_increment_r3.png', dpi=140)
        plt.close(fig); plt.close(fig2)
        out['figures'] = ['fig_1427568_consistent_coupled_newton_r3.png', 'fig_1427568_consistent_coupled_newton_increment_r3.png']
    except Exception as fe:
        out['figures'] = None; out['figure_error'] = repr(fe)
    out['cpu_seconds'] = time.process_time()
    out['elapsed_seconds'] = time.monotonic() - start_wall
    save()
    manifest = {
        'task_id': out['task_id'], 'status': out['status'],
        'note': 'Commit-pinned: record the repository SHA at the evidence commit alongside this manifest. '
                'All diagnostic states are DIAGNOSTIC_ONLY, noncommitted, and require independent review before any production continuation.',
        'immutable_inputs': {'production_deck': IMMUTABLE['production_deck_sha256'], 'frozen_uel': IMMUTABLE['frozen_uel_sha256'],
                             'increment15_donor': IMMUTABLE['committed_increment15_donor_sha256']},
        'predecessor_evidence': {'coupled_block_json': sha(ev / 'increment16_1427568_coupled_block.json'),
                                 'batch_release_json': sha(ev / 'increment16_1427568_batch_release.json')},
        'review_authorization_archive': sha(resp_path),
        'artifacts': {},
    }
    manifest['artifacts']['diagnostic_script'] = sha('scripts/validation/diagnose_1427568_consistent_coupled_newton.py')
    manifest['artifacts']['evidence_json'] = sha(EVIDENCE_PATH)
    for f in (out.get('figures') or []):
        manifest['artifacts'][f] = sha(out_dir / f)
    npz = out_dir / 'increment16_1427568_consistent_coupled_newton_r3_DIAGNOSTIC_ONLY.npz'
    if npz.exists():
        manifest['artifacts']['diagnostic_arrays_npz'] = sha(npz)
    with write_lock:
        MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
        out['manifest'] = str(MANIFEST_PATH)
        save()
except RuntimeError as e:
    msg = str(e)
    if msg.startswith('FAIL_PREDECESSOR_REPRODUCTION'):
        out['status'] = 'FAIL_PREDECESSOR_REPRODUCTION'
    elif msg.startswith('FAIL_COUPLED_JACOBIAN_VERIFICATION'):
        out['status'] = 'FAIL_COUPLED_JACOBIAN_VERIFICATION'
    else:
        out['status'] = 'EXCEPTION'; out['error'] = msg
except ExecutionLimit as e:
    out['status'] = 'FAIL_EXECUTION_LIMIT'; out['execution_limit_which'] = e.which
except StageABBoundary:
    pass
except Exception as e:
    out['status'] = 'EXCEPTION'; out['error'] = repr(e)
    import traceback
    out['traceback'] = traceback.format_exc()
finally:
    out['elapsed_seconds'] = time.monotonic() - start_wall
    out['cpu_seconds'] = time.process_time()
    out['assembly_calls_used'] = assembly_calls[0]
    out['coupled_linear_solves_used'] = linear_solves[0]
    out['preflight_solves_used'] = preflight_solves[0] if 'preflight_solves' in dir() else None
    out['immutable_inputs_unchanged_final'] = (
        sha(r1) == IMMUTABLE['production_deck_sha256']
        and sha(uel) == IMMUTABLE['frozen_uel_sha256']
        and sha(donor_npz) == IMMUTABLE['committed_increment15_donor_sha256'])
    out['committed_history_immutable_final'] = bool(np.array_equal(hq0, z['hq']) and np.array_equal(ht0, z['ht']))
    with write_lock:
        out['manifest'] = str(MANIFEST_PATH)
        save()
    try:
        manifest = {
            'task_id': out.get('task_id'), 'status': out.get('status'),
            'evidence_json_sha256': sha(EVIDENCE_PATH),
            'immutable_inputs_unchanged_final': out.get('immutable_inputs_unchanged_final'),
            'assembly_calls_used': out.get('assembly_calls_used'),
            'coupled_linear_solves_used': out.get('coupled_linear_solves_used'),
            'preflight_solves_used': out.get('preflight_solves_used'),
            'elapsed_seconds': out.get('elapsed_seconds'), 'cpu_seconds': out.get('cpu_seconds'),
        }
        with write_lock:
            MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    except Exception:
        pass
    print('RESULT', out['status'], '| newton_iters', len(out['newton_trace']), '| solves', out.get('coupled_linear_solves_used', linear_solves[0]),
          '| assembly_calls', assembly_calls[0], '| trials', out.get('backtracking_trials_used', 0), flush=True)
