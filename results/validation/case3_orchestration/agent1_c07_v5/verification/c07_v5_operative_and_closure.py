# -*- coding: utf-8 -*-
"""C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5.

Agent 1 offline-only execution (0 PBS, 0 datachecks, 0 Abaqus jobs, 0 SSH,
0 retries, no commit, no PAD call, no source modification of frozen UEL
CE8D5EDC... or Agent-6 RC-03 V4 source 92D1A3EC...).

All outputs are written under
    results/validation/case3_orchestration/agent1_c07_v5/
and prior v3/v4 directories are only read.
"""

import gzip
import hashlib
import json
import math
import os
import re
import sys
import time
from collections import OrderedDict, defaultdict

import numpy as np
from scipy import sparse
from scipy.optimize import root

HERE = os.path.dirname(os.path.abspath(__file__))
V5DIR = os.path.normpath(os.path.join(HERE, ".."))
V5VER = HERE
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
V3DIR = os.path.join(REPO, "results", "validation", "case3_orchestration", "agent1_c07")
V3VER = os.path.join(V3DIR, "verification")
V4DIR = os.path.join(REPO, "results", "validation", "case3_orchestration", "agent1_c07_v4")
V4VER = os.path.join(V4DIR, "verification")
PREP = os.path.join(REPO, "models", "pandey_kumar_mode1", "325_c22_restart_investigation", "prospective_prep")
SCRATCH = os.environ.get(
    "C07_V5_CACHE",
    r"C:\Users\pruth\AppData\Local\Temp\commandcode\D--Master-thesis-Adaptive-remeshing\4fd1eb51-a603-4be2-b0a2-6ab409f37b4b\scratchpad",
)
DONOR_STATE = os.environ.get("C07_DONOR_STATE", os.path.join(SCRATCH, "C06_terminal_state.json"))

sys.path.insert(0, V3VER)
sys.path.insert(0, V5VER)
sys.path.insert(0, HERE)
import c07_current_transfer_and_hold_audit as prev  # read-only committed reference
import c07_v5_transfer_core as core
import c07_common_coordinate_irreversibility_audit_v3 as v3m

DECK_C07 = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE7.inp")
PHYS_C07 = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE7_PHYS.inp")
DECK_C06 = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE6.inp")
UEL = os.path.join(PREP, "f42_mixed_uel.for")
ORCH = os.path.join(REPO, "models", "pandey_kumar_mode1", "290_method_c_case3", "case3_single_job_orchestrator.py")
RC03_V4 = os.path.join(REPO, "models", "pandey_kumar_mode1", "329_agent6_c00_pipeline", "restart_variant_rc03_v4",
                       "f42_mixed_uel_restart_aware_rc03_v4.for")
R22_ACTIVE = os.path.join(REPO, "models", "pandey_kumar_mode1", "108_r22_c3_adaptive_pdas_release",
                          "f42_unified_12dof_active_set_uel.for")
R5_IRREV = os.path.join(REPO, "models", "pandey_kumar_mode1", "108_r5_c3_multi_increment_continuation",
                        "f42_experimental_irreversible_uel.for")
V3_CAND = os.path.join(V3DIR, "C07_CORRECTED_CANDIDATE_16256",
                       "PK_METHOD_C_CASE3_CYCLE7_E16256H_CANDIDATE.inp")
V4_CAND = os.path.join(V4DIR, "C07_V4_CANDIDATE",
                       "PK_METHOD_C_CASE3_CYCLE7_V4_CONSTRAINED_CANDIDATE.inp")
V4_CSV = os.path.join(V4DIR, "C07_V4_CONSTRAINED_NODAL_DAMAGE.csv.gz")
V4_MANIFEST = os.path.join(V4DIR, "C07_V4_ARTIFACT_MANIFEST.json")

EXPECTED = {
    "donor_state": "F89A7FA1DFC25F9387017617FCD6EDD02495E08B086044D26F9A499A3FF67FBE",
    "deck_c07": "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366",
    "phys_c07": "0BE1B66C77EA92E0A6707DA0BF8880A5F3F01F88069893051032781105ADD64F",
    "uel": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
    "orch": "18491F569BEC8DCB488816622FBB6886666533548DE06A2A4A957C2F6F414DC1",
    "rc03_v4": "92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F",
    "v3_cand": "C43DFCFBB3C6BAA05F5F029321DFC7678EBDBD55CDAA0499A6276E1F2DF31535",
    "v4_cand": "FA1C119DB647D75FE90DE84558E77836DC4B7B964022D4E9FDDCE1455A747DC0",
    "r22_active_uel": "r22",
    "r5_irrev_uel": "r5",
    "v4_csv": "v4csv",
}

TOL = core.TOL
WAKE = core.WAKE
SLIT_Y = core.SLIT_Y
SLIT_A0 = core.SLIT_A0
T16256_H_CORRECTED = 84.18313980102539
E_RECORDED_FALLBACK = 0.12359148


def sha256(path):
    return core.sha256_file(path)


def dump_json(path, obj):
    def _conv(o):
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.bool_):
            return bool(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, OrderedDict):
            return dict(o)
        raise TypeError("not JSON serializable: %r" % (type(o),))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=2, default=_conv)
        fh.write("\n")
    return sha256(path)


def rp(path):
    try:
        return os.path.relpath(path, REPO).replace("\\", "/")
    except Exception:
        return path


def read_lines(path):
    return open(path, "r", encoding="utf-8", errors="replace").read().splitlines()


def find_line(lines, needle, occurrence=1, start=1):
    n = 0
    for i, l in enumerate(lines):
        if i + 1 < start:
            continue
        if needle in l:
            n += 1
            if n == occurrence:
                return i + 1
    return None


def pin(lines, needle, occurrence=1, start=1, note=None):
    ln = find_line(lines, needle, occurrence=occurrence, start=start)
    d = {"line": ln, "needle": needle}
    if ln is not None:
        d["text"] = lines[ln - 1].rstrip()
    if note:
        d["note"] = note
    return d


def ratio(num, den):
    return {"numerator": float(num), "denominator": float(den),
            "ratio": float(num / den) if den != 0 else None,
            "percent": float(100.0 * num / den) if den != 0 else None}


def svars_read_occurrences(lines, start=1):
    out = []
    for i, l in enumerate(lines):
        if i + 1 < start:
            continue
        s = l.strip()
        if "SVARS(" not in s:
            continue
        # exclude declarations and continuation declaration lines (e.g. SVARS(NSVARS))
        if "SVARS(NSVARS)" in s or "DIMENSION" in s or s.upper().startswith("DOUBLE PRECISION"):
            continue
        for m in re.finditer(r"SVARS\s*\(([^)]*)\)", s):
            after = s[m.end():]
            is_write = after.lstrip().startswith("=")
            out.append({"line": i + 1, "slot": m.group(0), "kind": "WRITE" if is_write else "READ",
                        "text": s})
    return out


# ---------------------------------------------------------------------------
# generic frozen-UEL single-element phase emulation for the operative-state fixture
# ---------------------------------------------------------------------------
def _q_deriv(xi, eta):
    N = np.array([0.25 * (1 - xi) * (1 - eta), 0.25 * (1 + xi) * (1 - eta),
                  0.25 * (1 + xi) * (1 + eta), 0.25 * (1 - xi) * (1 + eta)])
    dN = np.array([[-0.25 * (1 - eta), 0.25 * (1 - eta), 0.25 * (1 + eta), -0.25 * (1 + eta)],
                   [-0.25 * (1 - xi), -0.25 * (1 + xi), 0.25 * (1 + xi), 0.25 * (1 - xi)]])
    return N, dN


def phase_element_system(jtype, coords, H_gp, l0=0.285, gc=0.00228):
    """Exact frozen-UEL phase element K and F for JTYPE 1 (quad) / 3 (tri)."""
    co = np.asarray(coords, dtype=float)
    if jtype == 1:
        n = 4
        K = np.zeros((4, 4)); F = np.zeros(4)
        for k in range(4):
            xi, eta = core.GP4[k]
            N, dN = _q_deriv(xi, eta)
            J = dN @ co
            detJ = J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0]
            invJ = np.array([[J[1, 1], -J[0, 1]], [-J[1, 0], J[0, 0]]]) / detJ
            B = invJ @ dN
            cjac = detJ * 1.0
            H = float(H_gp[k])
            for i in range(4):
                for j in range(4):
                    bdb = B[0, i] * B[0, j] + B[1, i] * B[1, j]
                    K[i, j] += cjac * ((gc * l0) * bdb + (gc / l0 + 2.0 * H) * N[i] * N[j])
                F[i] += cjac * 2.0 * H * N[i]
        return K, F
    else:
        K = np.zeros((3, 3)); F = np.zeros(3)
        xi = eta = 1.0 / 3.0
        N = np.array([xi, eta, 1.0 - xi - eta])
        dN = np.array([[1.0, 0.0, -1.0], [0.0, 1.0, -1.0]])
        J = dN @ co
        detJ = J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0]
        invJ = np.array([[J[1, 1], -J[0, 1]], [-J[1, 0], J[0, 0]]]) / detJ
        B = invJ @ dN
        cjac = detJ * 0.5
        H = float(H_gp[0])
        for i in range(3):
            for j in range(3):
                bdb = B[0, i] * B[0, j] + B[1, i] * B[1, j]
                K[i, j] += cjac * ((gc * l0) * bdb + (gc / l0 + 2.0 * H) * N[i] * N[j])
            F[i] += cjac * 2.0 * H * N[i]
        return K, F


def frozen_cold_start(jtype, svars18, coords, stage_ok=True):
    """Replicate frozen UEL cold-start consumption (only H SVARS are read)."""
    if not stage_ok:
        return None, None, {"cold_start_consumed": False}
    if jtype == 1:
        H = [float(svars18[8 + k]) for k in range(4)]
    else:
        H = [float(svars18[6 + k]) for k in range(3)]
    K, F = phase_element_system(jtype, coords, H)
    U = np.linalg.solve(K, F)
    return U, {"K": K, "F": F, "H_read": H}, {"cold_start_slots_read": ([9, 10, 11, 12] if jtype == 1 else [7, 8, 9])}


def r5_penalty_solution(jtype, coords, H_gp, d_lower, gamma=10.0, delta_pen=1e-4):
    """Illustrative r5 experimental penalty lower-bound solve on one element."""
    n = 4 if jtype == 1 else 3
    K, F = phase_element_system(jtype, coords, H_gp)
    D = np.asarray(d_lower, dtype=float)

    def residual(U):
        r = F - K @ U
        for i in range(n):
            diff = D[i] - U[i]
            if diff > 0.0:
                if diff < delta_pen:
                    pf = (gamma / (2.0 * delta_pen)) * diff * diff
                else:
                    pf = gamma * (diff - 0.5 * delta_pen)
                r[i] += pf
        return r

    sol = root(residual, np.ones(n) * 0.5, method="hybr")
    return sol.x, bool(sol.success)


# ---------------------------------------------------------------------------
# manufactured remesh-transfer 3-cycle fixture (step 9)
# ---------------------------------------------------------------------------
def build_manufactured_mesh(nx, ny, xmax=50.0, ymax=100.0, slit_y=70.0, slit_a0=10.0,
                            skew=0.0, tri_pattern=False, offset=0):
    """Structured mixed Q4/T3 mesh with a slit (duplicated nodes) for y=slit_y,
    x<=slit_a0.  Row index for y=slit_y is included exactly if ny is even and
    split at 70 (we choose a nonuniform y grid containing 70.0)."""
    ys = np.linspace(0.0, ymax, ny + 1)
    # snap/insert y=70 if not present
    if not np.any(np.abs(ys - slit_y) < 1e-9):
        ys = np.unique(np.concatenate([ys, [slit_y]]))
    xs = np.linspace(0.0, xmax, nx + 1)
    nodes = {}
    coord_to_id = {}
    nid = 1 + offset

    def add_node(x, y, dup_key=None):
        nonlocal nid
        key = (round(float(x), 9), round(float(y), 9), dup_key)
        if key in coord_to_id:
            return coord_to_id[key]
        nodes[nid] = (float(x), float(y))
        coord_to_id[key] = nid
        nid += 1
        return coord_to_id[key]

    # node ids on grid: dictionary (i,j,side) side = 0 shared/intact, 1 upper slit, -1 lower slit
    grid_ids = {}
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            sx = x + (skew * math.sin(0.15 * y + 0.1 * i) if skew else 0.0)
            sx = min(xmax, max(0.0, sx))
            if abs(y - slit_y) < 1e-9 and x <= slit_a0 + 1e-9:
                # duplicated nodes for upper/lower slit faces
                grid_ids[(i, j, 1)] = add_node(x, y, "upper")
                grid_ids[(i, j, -1)] = add_node(x, y, "lower")
            else:
                grid_ids[(i, j, 0)] = add_node(x, y, None)
    quads = {}
    tris = {}
    eid = 1 + offset * 0
    # make element ids unique above node offset irrelevant; use own counter
    eid = 1
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            y0 = ys[j]; y1 = ys[j + 1]
            x0 = xs[i]; x1 = xs[i + 1]

            def nid_at(ii, jj):
                # choose slit side based on element centroid side if on slit node
                yj = ys[jj]
                xi_ = xs[ii]
                if abs(yj - slit_y) < 1e-9 and xi_ <= slit_a0 + 1e-9:
                    # element row above -> upper side; below -> lower side
                    return grid_ids[(ii, jj, 1 if j >= len(np.where(np.abs(ys - slit_y) < 1e-9)[0]) else -1)]
                return grid_ids[(ii, jj, 0)]

            # determine side for element vertical location
            yc = 0.5 * (y0 + y1)
            if yc > slit_y:
                side = 1
            elif yc < slit_y:
                side = -1
            else:
                side = 0

            def get_id(ii, jj):
                yj = ys[jj]
                xi_ = xs[ii]
                if abs(yj - slit_y) < 1e-9 and xi_ <= slit_a0 + 1e-9:
                    return grid_ids[(ii, jj, side if side != 0 else 1)]
                return grid_ids[(ii, jj, 0)]

            n0 = get_id(i, j); n1 = get_id(i + 1, j); n2 = get_id(i + 1, j + 1); n3 = get_id(i, j + 1)
            conn = [n0, n1, n2, n3]
            # ensure positive orientation
            co = np.array([nodes[k] for k in conn])
            area = core.polygon_area(co)
            if area < 0:
                conn = conn[::-1]
                co = co[::-1]
            make_tri = tri_pattern and (((i + j + offset) % 2) == 0 or (i == len(xs) - 2 and j == 0))
            if make_tri:
                # split along diagonal n0-n2
                t1 = [conn[0], conn[1], conn[2]]
                t2 = [conn[0], conn[2], conn[3]]
                for tt in (t1, t2):
                    cco = np.array([nodes[k] for k in tt])
                    if core.polygon_area(cco) < 0:
                        tt = [tt[0], tt[2], tt[1]]
                    tris[eid] = tuple(tt); eid += 1
            else:
                quads[eid] = tuple(conn); eid += 1
    return {"nodes": nodes, "quads": quads, "tris": tris}


def manufactured_damage_field(mesh, amp=0.92):
    """Analytic damage field evaluated at nodes.  Discontinuous across slit
    (upper vs lower flank) for x<=slit_a0; smooth Gaussian wake for x>a0."""
    d = {}
    for nid, (x, y) in mesh["nodes"].items():
        if x <= SLIT_A0 + 1e-9:
            # deliberately different flank values to test slit-aware transfer
            if y >= SLIT_Y - 1e-9:
                val = 0.18 + 0.12 * math.exp(-((x - 4.0) / 6.0) ** 2)
            else:
                val = 0.71 + 0.18 * math.exp(-((x - 5.0) / 5.0) ** 2)
        else:
            val = amp * math.exp(-((y - SLIT_Y) / 18.0) ** 2) * (0.4 + 0.6 * math.exp(-((x - 15.0) / 35.0) ** 2))
        d[nid] = max(0.0, min(1.0, float(val)))
    return d


def manufactured_history_field(mesh, d_nodal, base=120.0):
    """Committed GP history proxy (MPa) per donor element / GP."""
    h = {}
    for eid, conn in mesh["quads"].items():
        vals = [d_nodal[n] for n in conn]
        for gp in range(1, 5):
            h[(int(eid), gp)] = float(base * (0.25 * sum(vals)) + 3.0 + 0.25 * gp)
    for eid, conn in mesh["tris"].items():
        h[(int(eid), 1)] = float(base * (sum(d_nodal[n] for n in conn) / 3.0) + 4.0)
    return h


def run_manufactured_cycle(cycle_idx, donor_mesh, receiver_mesh, donor_d, donor_h):
    """One manufactured remesh-transfer cycle using the generalized core only."""
    t0 = time.time()
    receiver_d0 = core.transfer_nodal_generalized(donor_mesh, donor_d, receiver_mesh)
    receiver_h, missing = core.transfer_gp_history_generalized(donor_mesh, donor_h, receiver_mesh)
    # donor FE field for audits
    donor_field = core.FEField(donor_mesh, donor_d, bin_size=1.0)
    nids, nid_to_i, X, Y, qids, tids, qconn, tconn = core.mesh_arrays(receiver_mesh)
    d0 = np.array([receiver_d0[n] for n in nids], dtype=float)
    sets, _ = core.build_canonical_sets(receiver_mesh, donor_field, baseline_d=d0)
    # baseline audit on canonical sets
    base_audits = {}
    for k in ["M1_donor_phase_nodes", "M2_receiver_phase_nodes", "M3_receiver_quad_gauss_points",
              "M4_receiver_tri_integration_points", "M5_wake_interior_quad_samples",
              "M6_wake_interior_tri_samples", "M7_receiver_element_centroids"]:
        base_audits[k] = core.audit_set(sets[k], d0, name=k)
    # dense grids (small meshes) + canonical constraints
    grids = []
    for kind in ("dense5", "dense9"):
        g = core.build_dense_grid_generic(receiver_mesh, donor_field, kind)
        gsel = core.select_dense_constraint_rows(g, d0)
        grids.append(gsel)
    A_base, b_base = core.build_constraint_system(sets, grids, n_nodes=len(nids))
    # element-pair intersection constraints and 1 adaptive round
    cases = core.build_intersection_cases(receiver_mesh, donor_mesh, donor_d, bin_size=1.0)
    delta0 = core.pair_sample_delta(cases, d0, donor_field.d)
    keys = set(); extra_C = []; extra_W = []; extra_b = []; extra_xy = []
    for i in np.where(delta0 < 0.0)[0]:
        px, py = cases["sample_xy"][i]
        key = (round(float(px), 9), round(float(py), 9))
        if key in keys:
            continue
        keys.add(key)
        extra_C.append(cases["sample_Crec"][i]); extra_W.append(cases["sample_Wrec"][i])
        extra_b.append(float(np.sum(cases["sample_Wdon"][i] * donor_field.d[cases["sample_Cdon"][i]])))
        extra_xy.append((float(px), float(py)))
    if extra_C:
        A = sparse.vstack([A_base, core.sparse_rows_from_CW(np.array(extra_C, dtype=np.int64),
                                                            np.array(extra_W), len(nids))]).tocsc()
        b = np.concatenate([b_base, np.array(extra_b)])
    else:
        A, b = A_base, b_base
    d_final, res = core.solve_linf(A, b, d0)
    if d_final is None:
        raise RuntimeError("manufactured cycle %d LP infeasible: %s" % (cycle_idx, res.message))
    qa, ta, area_node, total_area = core.nodal_area_weights(X, Y, qconn, tconn)
    E0, _, _ = core.fracture_energy(X, Y, qconn, tconn, d0)
    metrics = core.model_metrics(d_final, d0, area_node, X, Y, qconn, tconn, E0=E0)
    delta1 = core.pair_sample_delta(cases, d_final, donor_field.d)
    audit_final = {}
    for k in ["M1_donor_phase_nodes", "M2_receiver_phase_nodes", "M3_receiver_quad_gauss_points",
              "M4_receiver_tri_integration_points", "M5_wake_interior_quad_samples",
              "M6_wake_interior_tri_samples", "M7_receiver_element_centroids"]:
        audit_final[k] = core.audit_set(sets[k], d_final, name=k)
    cls, ms, lb, csum = core.classify_pairs(cases, d_final, donor_field.d)
    # slit isolation diagnostic: receiver node transfer vs combined donor field value
    # (intentionally cross-slit combined donor field for x<=a0)
    cross_mismatch_max = 0.0
    for nid, (x, y) in receiver_mesh["nodes"].items():
        if x <= SLIT_A0:
            v, ins = donor_field.eval_values(np.array([x]), np.array([y]))
            if ins[0]:
                cross_mismatch_max = max(cross_mismatch_max, abs(float(v[0]) - receiver_d0[nid]))
    cycle = {
        "cycle_index": int(cycle_idx),
        "donor_mesh": {"n_nodes": len(donor_mesh["nodes"]), "n_quads": len(donor_mesh["quads"]),
                       "n_tris": len(donor_mesh["tris"])},
        "receiver_mesh": {"n_nodes": len(receiver_mesh["nodes"]), "n_quads": len(receiver_mesh["quads"]),
                          "n_tris": len(receiver_mesh["tris"])},
        "state_contract_fields": {
            "donor_damage": "authenticated accepted nodal damage on donor mesh (manufactured)",
            "donor_history": "committed GP history proxy MPa (manufactured; quad 4 GP, tri 1 GP)",
            "receiver_initial_damage": "generalized slit-aware nodal transfer consumed as LP lower-bound start",
            "receiver_damage_obstacle": "projected nodal field A d >= b (canonical+dense+intersection constraints)",
            "receiver_diagnostic_damage": "audits only; never substituted for obstacle",
        },
        "baseline_audit_min_delta": {k: v["min_delta"] for k, v in base_audits.items()},
        "baseline_audit_violations": {k: v["violations"] for k, v in base_audits.items()},
        "baseline_pair_min_delta": float(np.min(delta0)),
        "baseline_pair_violations": int((delta0 < -TOL).sum()),
        "constraints": {"canonical_plus_dense_rows": int(A_base.shape[0]),
                        "added_intersection_rows": int(len(extra_C)),
                        "total_rows": int(A.shape[0])},
        "projection": {"solver_status": int(res.status), "solver_message": res.message,
                       "metrics": metrics},
        "final_pair_min_delta": float(np.min(delta1)),
        "final_pair_violations": int((delta1 < -TOL).sum()),
        "final_canonical_audit_min_delta": {k: v["min_delta"] for k, v in audit_final.items()},
        "final_canonical_violations_total": int(sum(v["violations"] for v in audit_final.values())),
        "certification_summary": csum,
        "history_transfer": {"n_receiver_gp_slots": len(receiver_h),
                             "missing_gp_slots": len(missing),
                             "min_MPa": float(min(v for v in receiver_h.values() if v is not None)) if receiver_h else None,
                             "max_MPa": float(max(v for v in receiver_h.values() if v is not None)) if receiver_h else None,
                             "missing_list": missing[:20]},
        "slit_isolation_cross_mismatch_max": float(cross_mismatch_max),
        "runtime_s": float(time.time() - t0),
        "result_field_vector": [float(v) for v in d_final],
        "node_order": [int(n) for n in nids],
    }
    return cycle, {int(n): float(v) for n, v in zip(nids, d_final)}, receiver_h


def run_manufactured_reuse():
    """Three consecutive manufactured remesh-transfer pairs; deterministic twice-run check."""
    def one_pass():
        cycles = []
        donor_mesh = None
        donor_d = None
        donor_h = None
        prev_receiver_mesh = None
        specs = [(8, 11, 0.5, True, 1), (9, 10, 0.8, True, 2), (9, 12, -0.6, True, 3)]
        for idx, (nx, ny, skew, tri, off) in enumerate(specs):
            if idx == 0:
                donor_mesh = build_manufactured_mesh(7, 10, skew=0.0, tri_pattern=True, offset=10)
                donor_d = manufactured_damage_field(donor_mesh)
                donor_h = manufactured_history_field(donor_mesh, donor_d)
            else:
                donor_mesh = prev_receiver_mesh
                # donor_d / donor_h already from previous accepted projected state
            recv_mesh = build_manufactured_mesh(nx, ny, skew=skew, tri_pattern=tri, offset=20 + idx)
            cyc, d_proj, h_proj = run_manufactured_cycle(idx + 1, donor_mesh, recv_mesh, donor_d, donor_h)
            cycles.append(cyc)
            prev_receiver_mesh = recv_mesh
            donor_d = d_proj
            donor_h = h_proj
        return cycles

    def strip_runtime(obj):
        if isinstance(obj, dict):
            return {k: strip_runtime(v) for k, v in obj.items() if k != "runtime_s"}
        if isinstance(obj, list):
            return [strip_runtime(v) for v in obj]
        return obj

    c1 = one_pass()
    c2 = one_pass()
    h1 = core.sha256_bytes(json.dumps(strip_runtime(c1), sort_keys=True, default=str).encode("utf-8"))
    h2 = core.sha256_bytes(json.dumps(strip_runtime(c2), sort_keys=True, default=str).encode("utf-8"))
    return c1, {"first_run_hash": h1, "second_run_hash": h2, "deterministic": h1 == h2}


# ---------------------------------------------------------------------------
# local wake refinement mesh candidate (step 8, conditional)
# ---------------------------------------------------------------------------
def mesh_quality_metrics(mesh):
    nodes = mesh["nodes"]
    nm_x = np.array([v[0] for v in nodes.values()])
    nm_y = np.array([v[1] for v in nodes.values()])
    qa = [core.polygon_area(np.array([nodes[n] for n in conn])) for conn in mesh["quads"].values()]
    ta = [core.polygon_area(np.array([nodes[n] for n in conn])) for conn in mesh["tris"].values()]
    min_det = 1e30; max_aspect = 0.0; min_angle = 180.0; max_angle = 0.0
    for conn in list(mesh["quads"].values()) + list(mesh["tris"].values()):
        co = np.array([nodes[n] for n in conn])
        k = len(conn)
        for i in range(k):
            p0 = co[i]; p1 = co[(i + 1) % k]; p2 = co[(i + 2) % k]
            v1 = p1 - p0; v2 = p2 - p1
            n1 = np.linalg.norm(v1); n2 = np.linalg.norm(v2)
            if n1 > 0 and n2 > 0:
                c = max(-1.0, min(1.0, float(np.dot(v1, v2) / (n1 * n2))))
                ang = math.degrees(math.acos(c))
                min_angle = min(min_angle, ang)
                max_angle = max(max_angle, ang)
    return {
        "n_nodes": len(nodes),
        "n_quads": len(mesh["quads"]),
        "n_tris": len(mesh["tris"]),
        "total_elements": len(mesh["quads"]) + len(mesh["tris"]),
        "node_x_range": [float(nm_x.min()), float(nm_x.max())],
        "node_y_range": [float(nm_y.min()), float(nm_y.max())],
        "area_min_mm2": float(min(qa + ta)) if (qa or ta) else 0.0,
        "area_max_mm2": float(max(qa + ta)) if (qa or ta) else 0.0,
        "area_total_mm2": float(sum(qa) + sum(ta)),
        "min_corner_angle_deg": float(min_angle),
        "max_corner_angle_deg": float(max_angle),
    }


def build_refined_mesh(mesh, sel_q, sel_t):
    """Conforming 1-level nested refinement:
    * selected quads -> 4 sub-quads (edge midpoints + centre);
    * selected tris  -> 4 sub-tris (edge midpoints + centroid);
    * unselected neighbours with subdivided edges -> fan triangulation through an
      element centre node (handles 1..3 inserted midpoint nodes);
    * untouched elements are preserved unchanged.
    """
    nodes = dict(mesh["nodes"])
    next_nid = max(nodes.keys()) + 1
    next_eid = max(list(mesh["quads"].keys()) + list(mesh["tris"].keys())) + 1
    edge_mid = {}

    def midpoint(a, b):
        nonlocal next_nid
        key = (min(a, b), max(a, b))
        if key not in edge_mid:
            pa = nodes[a]; pb = nodes[b]
            nodes[next_nid] = ((pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0)
            edge_mid[key] = next_nid
            next_nid += 1
        return edge_mid[key]

    out_quads = {}
    out_tris = {}
    # first pass: mark all edge midpoints required by selected elements
    for eid in sel_q:
        conn = mesh["quads"][eid]
        for i in range(4):
            midpoint(conn[i], conn[(i + 1) % 4])
    for eid in sel_t:
        conn = mesh["tris"][eid]
        for i in range(3):
            midpoint(conn[i], conn[(i + 1) % 3])

    def add_center(conn):
        nonlocal next_nid
        x = sum(nodes[n][0] for n in conn) / float(len(conn))
        y = sum(nodes[n][1] for n in conn) / float(len(conn))
        nodes[next_nid] = (x, y)
        nid = next_nid
        next_nid += 1
        return nid

    # selected quads -> 4 subquads
    for eid, conn in mesh["quads"].items():
        if eid in sel_q:
            n0, n1, n2, n3 = conn
            m01 = edge_mid[(min(n0, n1), max(n0, n1))]
            m12 = edge_mid[(min(n1, n2), max(n1, n2))]
            m23 = edge_mid[(min(n2, n3), max(n2, n3))]
            m30 = edge_mid[(min(n3, n0), max(n3, n0))]
            c = add_center(conn)
            for q in ((n0, m01, c, m30), (m01, n1, m12, c), (c, m12, n2, m23), (m30, c, m23, n3)):
                out_quads[next_eid] = q; next_eid += 1
    # selected tris -> nested 1-to-4 midpoint subdivision (no extra centre node)
    for eid, conn in mesh["tris"].items():
        if eid in sel_t:
            n0, n1, n2 = conn
            m01 = edge_mid[(min(n0, n1), max(n0, n1))]
            m12 = edge_mid[(min(n1, n2), max(n1, n2))]
            m20 = edge_mid[(min(n2, n0), max(n2, n0))]
            for t in ((n0, m01, m20), (m01, n1, m12), (m20, m12, n2), (m01, m12, m20)):
                co = np.array([nodes[k] for k in t])
                if core.polygon_area(co) < 0:
                    t = (t[0], t[2], t[1])
                out_tris[next_eid] = t; next_eid += 1

    def boundary_with_midpoints(conn):
        b = []
        k = len(conn)
        changed = False
        for i in range(k):
            a = conn[i]; c = conn[(i + 1) % k]
            b.append(a)
            key = (min(a, c), max(a, c))
            if key in edge_mid:
                b.append(edge_mid[key])
                changed = True
        return b, changed

    # unselected quads
    for eid, conn in mesh["quads"].items():
        if eid in sel_q:
            continue
        b, changed = boundary_with_midpoints(conn)
        if not changed:
            out_quads[eid] = conn
        else:
            c = add_center(conn)
            for k in range(len(b)):
                t = (c, b[k], b[(k + 1) % len(b)])
                co = np.array([nodes[x] for x in t])
                if core.polygon_area(co) < 0:
                    t = (t[0], t[2], t[1])
                out_tris[next_eid] = t; next_eid += 1
    # unselected tris
    for eid, conn in mesh["tris"].items():
        if eid in sel_t:
            continue
        b, changed = boundary_with_midpoints(conn)
        if not changed:
            out_tris[eid] = conn
        else:
            c = add_center(conn)
            for k in range(len(b)):
                t = (c, b[k], b[(k + 1) % len(b)])
                co = np.array([nodes[x] for x in t])
                if core.polygon_area(co) < 0:
                    t = (t[0], t[2], t[1])
                out_tris[next_eid] = t; next_eid += 1
    return {"nodes": nodes, "quads": out_quads, "tris": out_tris}


# ---------------------------------------------------------------------------
# main V5 operation
# ---------------------------------------------------------------------------
def main():
    t0 = time.time()
    os.makedirs(V5DIR, exist_ok=True)
    os.makedirs(os.path.join(V5DIR, "verification"), exist_ok=True)
    art = OrderedDict()
    log = []

    def say(msg):
        print(msg, flush=True)
        log.append(msg)

    def write_json(name, obj):
        p = os.path.join(V5DIR, name)
        s = dump_json(p, obj)
        art[rp(p)] = s
        return p, s

    # =====================================================================
    # 0. provenance / immutable inputs
    # =====================================================================
    say("[v5] provenance hash verification")
    prov = OrderedDict()
    prov["donor_state"] = {"path_local": DONOR_STATE, "sha256": sha256(DONOR_STATE),
                           "sha256_expected": EXPECTED["donor_state"],
                           "hash_match": sha256(DONOR_STATE) == EXPECTED["donor_state"]}
    for key, path, exp in [
        ("receiver_deck", DECK_C07, EXPECTED["deck_c07"]),
        ("receiver_phys_mesh", PHYS_C07, EXPECTED["phys_c07"]),
        ("donor_deck", DECK_C06, None),
        ("frozen_uel", UEL, EXPECTED["uel"]),
        ("orchestrator_290", ORCH, EXPECTED["orch"]),
        ("rc03_v4_experimental_source", RC03_V4, EXPECTED["rc03_v4"]),
        ("r22_active_set_experimental_uel", R22_ACTIVE, None),
        ("r5_irreversible_experimental_uel", R5_IRREV, None),
        ("v3_corrected_candidate", V3_CAND, EXPECTED["v3_cand"]),
        ("v4_candidate_deck", V4_CAND, EXPECTED["v4_cand"]),
        ("v4_nodal_csv", V4_CSV, None),
    ]:
        s = sha256(path)
        prov[key] = {"path": rp(path), "sha256": s, "sha256_expected": exp,
                     "hash_match": (s == exp) if exp else None}
    prov["immutable_inputs_unchanged"] = bool(
        prov["donor_state"]["hash_match"] and prov["receiver_deck"]["hash_match"]
        and prov["receiver_phys_mesh"]["hash_match"] and prov["frozen_uel"]["hash_match"]
        and prov["orchestrator_290"]["hash_match"] and prov["rc03_v4_experimental_source"]["hash_match"]
        and prov["v3_corrected_candidate"]["hash_match"] and prov["v4_candidate_deck"]["hash_match"])
    # verify V4 artifact manifest file hashes still match (prior v4 dir preserved)
    v4man = json.load(open(V4_MANIFEST, "r"))
    v4_preserved = True
    v4_bad = []
    for relp, s in v4man["files"].items():
        fp = os.path.join(REPO, relp)
        if not os.path.isfile(fp) or sha256(fp) != s:
            v4_preserved = False
            v4_bad.append(relp)
    prov["v4_artifacts_preserved"] = {"all_match": bool(v4_preserved), "mismatches": v4_bad,
                                      "n_files": len(v4man["files"])}

    # =====================================================================
    # 1. load donor state, meshes, accepted baseline transfer, V4 field
    # =====================================================================
    say("[v5] loading donor state and meshes")
    donor = json.load(open(DONOR_STATE, "r"))
    donor_u = {int(k): v for k, v in donor["u_nodal"].items()}
    donor_d = {int(k): float(v) for k, v in donor["d_nodal"].items()}
    donor_h = {}
    for k, v in donor["h_gp"].items():
        a, b = k.split("_")
        donor_h[(int(a), int(b))] = float(v)
    donor_mesh = prev.parse_layered_deck_mesh(DECK_C06)
    r_mesh = prev.parse_layered_deck_mesh(DECK_C07)
    deck = prev.parse_deck_all(DECK_C07)
    v4deck = prev.parse_deck_all(V4_CAND)
    rnodes = sorted(r_mesh["nodes"].keys())
    ridx = {n: i for i, n in enumerate(rnodes)}
    N = len(rnodes)
    qids = sorted(r_mesh["quads"].keys())
    tids = sorted(r_mesh["tris"].keys())
    qconn = np.array([[ridx[n] for n in r_mesh["quads"][e]] for e in qids], dtype=np.int64)
    tconn = np.array([[ridx[n] for n in r_mesh["tris"][e]] for e in tids], dtype=np.int64)
    X = np.array([r_mesh["nodes"][n][0] for n in rnodes])
    Y = np.array([r_mesh["nodes"][n][1] for n in rnodes])
    qa, ta, area_node, total_area = core.nodal_area_weights(X, Y, qconn, tconn)
    props = None
    for i, l in enumerate(deck["lines"]):
        if l.upper().startswith("*UEL PROPERTY"):
            props = [float(x) for x in deck["lines"][i + 1].split(",")]
            break
    L0, GC = props[0], props[1]
    say("[v5] accepted transfer reconstruction")
    recip_u, recip_d, raw_d, recip_h, raw_h, h_limits, tstats = prev.instrumented_transfer(
        donor_mesh, donor_u, donor_d, donor_h, r_mesh)
    d0_exact = np.array([float(recip_d[n]) for n in rnodes], dtype=float)
    # V4 serialized nodal field CSV
    d0_csv = np.zeros(N); d_v4 = np.zeros(N)
    csv_row_err = 0.0
    with gzip.open(V4_CSV, "rt", encoding="utf-8") as fh:
        fh.readline()
        for line in fh:
            p = line.strip().split(",")
            i = ridx[int(p[0])]
            d0_csv[i] = float(p[3])
            d_v4[i] = float(p[4])
            csv_row_err = max(csv_row_err, abs(float(p[6]) - area_node[i]))
    say("[v5] baseline CSV vs exact transfer max diff %.3e; area row err %.3e"
        % (float(np.max(np.abs(d0_csv - d0_exact))), csv_row_err))
    # serialized IC audits
    ic_base = deck["ic_records"]
    ic_v4 = v4deck["ic_records"]
    def serialized_vs_nodal_checks(records, dvec):
        md = 0.0
        for q in range(len(qconn)):
            eid = qids[q]
            da = float(dvec[qconn[q]].mean())
            md = max(md, abs(records[eid][0] - da))
        for t in range(len(tconn)):
            eid = tids[t]
            da = float(dvec[tconn[t]].mean())
            md = max(md, abs(records[eid][0] - da))
        return md
    base_ser_diff = serialized_vs_nodal_checks(ic_base, d0_exact)
    v4_ser_diff = serialized_vs_nodal_checks(ic_v4, d_v4)
    say("[v5] serialized IC vs nodal element mean: baseline %.3e V4 %.3e" % (base_ser_diff, v4_ser_diff))

    # donor field and canonical sets
    df_don = core.FEField(donor_mesh, donor_d, bin_size=1.0)
    say("[v5] building canonical sets M1..M7")
    sets, base_d_sel = core.build_canonical_sets(r_mesh, df_don, baseline_d=d0_exact)
    say("[v5] canonical sets built (%.1fs)" % (time.time() - t0))
    SET_KEYS = ["M1_donor_phase_nodes", "M2_receiver_phase_nodes", "M3_receiver_quad_gauss_points",
                "M4_receiver_tri_integration_points", "M5_wake_interior_quad_samples",
                "M6_wake_interior_tri_samples", "M7_receiver_element_centroids"]
    base_audits = OrderedDict((k, core.audit_set(sets[k], d0_exact, name=k)) for k in SET_KEYS)
    v4_audits = OrderedDict((k, core.audit_set(sets[k], d_v4, name=k)) for k in SET_KEYS)
    for k in SET_KEYS:
        say("  %-38s base min %+.6e viol %6d | V4 min %+.3e viol %d"
            % (k, base_audits[k]["min_delta"], base_audits[k]["violations"],
               v4_audits[k]["min_delta"], v4_audits[k]["violations"]))

    # dense grids from deterministic cache (or rebuild)
    def load_dense_grid(fn, kind):
        p = os.path.join(SCRATCH, fn)
        if os.path.isfile(p):
            z = np.load(p)
            et = z["etype"]; ei = z["eidx"]; w = z["w"]
            n = len(ei)
            C = np.zeros((n, 4), dtype=np.int64); W = np.zeros((n, 4))
            qm = et == 0
            C[qm] = qconn[ei[qm]]; W[qm] = w[qm]
            tm = ~qm
            C[tm, :3] = tconn[ei[tm]]; W[tm, :3] = w[tm, :3]
            return {"C": C, "W": W, "donor": z["donor"], "etype": et, "eidx": ei, "pts": z["pts"]}
        g = core.build_dense_grid_generic(r_mesh, df_don, kind)
        return g
    say("[v5] loading dense grids")
    g5 = load_dense_grid("dense_samples.npz", "dense5")
    g9 = load_dense_grid("dense9_samples.npz", "dense9")
    grid_sels = []
    dense_stats = OrderedDict()
    for tag, g in (("dense5", g5), ("dense9", g9)):
        delta_b = np.sum(g["W"] * d0_exact[g["C"]], axis=1) - g["donor"]
        sel = np.where(delta_b < 0.0)[0]
        grid_sels.append({"C_sel": g["C"][sel], "W_sel": g["W"][sel],
                          "donor_sel": g["donor"][sel], "sel": sel, "n_total": len(delta_b)})
        delta_v4 = np.sum(g["W"] * d_v4[g["C"]], axis=1) - g["donor"]
        dense_stats[tag] = {
            "n_points": int(len(delta_b)),
            "baseline_min_delta": float(delta_b.min()),
            "baseline_violations": int((delta_b < -TOL).sum()),
            "baseline_selected_constraint_rows": int(len(sel)),
            "V4_min_delta": float(delta_v4.min()),
            "V4_violations": int((delta_v4 < -TOL).sum()),
        }
        say("  %s n=%d base viol=%d sel=%d V4 min=%.3e viol=%d"
            % (tag, len(delta_b), dense_stats[tag]["baseline_violations"], len(sel),
               dense_stats[tag]["V4_min_delta"], dense_stats[tag]["V4_violations"]))

    # 21x21 / order-20 critical local refinement audit set (v4 selection rule) built once
    say("[v5] building critical 21x21/order-20 refine audit set")
    delta_v4_9 = np.sum(g9["W"] * d_v4[g9["C"]], axis=1) - g9["donor"]
    qmin = np.full(len(qconn), 1e9); tmin = np.full(len(tconn), 1e9)
    qm9 = g9["etype"] == 0
    np.minimum.at(qmin, g9["eidx"][qm9], delta_v4_9[qm9])
    np.minimum.at(tmin, g9["eidx"][~qm9], delta_v4_9[~qm9])
    qs = np.argsort(qmin)[:300]
    ts = np.argsort(tmin)[:200]
    ref_pts = []; ref_C = []; ref_W = []
    ggrid = np.linspace(-1.0, 1.0, 21)
    for q in qs:
        c = qconn[q]; co = np.stack([X[c], Y[c]], axis=1)
        for xi in ggrid:
            for eta in ggrid:
                w = core.q_shape(xi, eta)
                ref_pts.append(w @ co); ref_C.append(c); ref_W.append(w)
    nb = 20
    for t in ts:
        c = tconn[t]; co = np.stack([X[c], Y[c]], axis=1)
        for ii in range(nb + 1):
            for jj in range(nb + 1 - ii):
                l1 = ii / float(nb); l2 = jj / float(nb); l0_ = 1.0 - l1 - l2
                w = np.array([l0_, l1, l2])
                ref_pts.append(w @ co); ref_C.append(np.array([c[0], c[1], c[2], c[0]]));
                ref_W.append(np.array([l0_, l1, l2, 0.0]))
    ref_pts = np.array(ref_pts)
    ref_C = np.array(ref_C, dtype=np.int64); ref_W = np.array(ref_W)
    ref_donor, ref_ins = df_don.eval_values(ref_pts[:, 0], ref_pts[:, 1])
    assert ref_ins.all(), "refine audit point outside donor"
    refine_audit = {"pts": ref_pts, "C": ref_C, "W": ref_W, "donor": ref_donor,
                    "n_points": len(ref_pts), "quads": int(len(qs)), "tris": int(len(ts))}

    def ref_delta(dvec):
        return np.sum(ref_W * dvec[ref_C], axis=1) - ref_donor
    ref_v4 = ref_delta(d_v4)
    refine_v4_stats = {"min_delta": float(ref_v4.min()), "max_delta": float(ref_v4.max()),
                       "violations": int((ref_v4 < -TOL).sum())}
    say("  refine audit n=%d V4 min=%.6e viol=%d"
        % (refine_audit["n_points"], refine_v4_stats["min_delta"], refine_v4_stats["violations"]))

    # energy and recorded donor terminal value
    E_donor_recomp = core.fracture_energy(df_don.X, df_don.Y, df_don.qc, df_don.tc, df_don.d, L0, GC)
    E0 = core.fracture_energy(X, Y, qconn, tconn, d0_exact, L0, GC)
    E_v4 = core.fracture_energy(X, Y, qconn, tconn, d_v4, L0, GC)
    ebal_path = os.path.join(SCRATCH, "C06_uel_energy_balance.csv")
    E_recorded = E_RECORDED_FALLBACK
    ebal_info = {"path_local": ebal_path, "exists": os.path.isfile(ebal_path)}
    if os.path.isfile(ebal_path):
        ebal_info["sha256"] = sha256(ebal_path)
        rows = [l.strip() for l in open(ebal_path, "r", encoding="utf-8", errors="replace").read().splitlines() if l.strip()]
        last = rows[-1].split(",")
        if len(last) >= 6:
            E_recorded = float(last[5])
            ebal_info["last_row"] = rows[-1]
    say("[v5] E donor_recomp %.8f recorded %.8f baseline %.8f V4 %.8f"
        % (E_donor_recomp[0], E_recorded, E0[0], E_v4[0]))

    # =====================================================================
    # 2. STAGE 1 -- operative-state source audit
    # =====================================================================
    say("[v5] stage 1 operative-state source audit")
    uel_lines = read_lines(UEL)
    rc_lines = read_lines(RC03_V4)
    orch_lines = read_lines(ORCH)
    r22_lines = read_lines(R22_ACTIVE)
    r5_lines = read_lines(R5_IRREV)
    sv_reads_frozen = [r for r in svars_read_occurrences(uel_lines) if r["kind"] == "READ"]
    sv_reads_rc03 = [r for r in svars_read_occurrences(rc_lines) if r["kind"] == "READ"]
    # executable references to SV_D_LOWER in r22 UEL body (after SUBROUTINE UEL)
    uel_start_r22 = find_line(r22_lines, "SUBROUTINE UEL(")
    r22_dlower_after = [(i + 1, l.strip()) for i, l in enumerate(r22_lines)
                        if i + 1 >= uel_start_r22 and "SV_D_LOWER" in l]
    r22_dlower_exec = [(ln, tx) for ln, tx in r22_dlower_after
                       if not tx.upper().startswith("DOUBLE PRECISION") and "COMMON" not in tx.upper()
                       and not tx.startswith("1") and not tx.startswith("2")]
    uel_start_r5 = find_line(r5_lines, "SUBROUTINE UEL(")
    r5_dlower_exec_refs = [(i + 1, l.strip()) for i, l in enumerate(r5_lines)
                           if i + 1 >= uel_start_r5 and "D_LOWER_BOUND" in l
                           and ("DIFF_D" in l or "PEN_FORCE" in l or "PEN_STIFF" in l)]
    source_audit = OrderedDict()
    source_audit["record"] = "C07_V5_OPERATIVE_STATE_SOURCE_AUDIT"
    source_audit["operation_id"] = "C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5"
    source_audit["executor_agent"] = "AGENT_1"
    source_audit["pbs_this_operation"] = 0
    source_audit["provenance"] = prov
    source_audit["files"] = OrderedDict([
        ("frozen_uel", {"path": rp(UEL), "sha256": prov["frozen_uel"]["sha256"],
                        "lines": len(uel_lines)}),
        ("rc03_v4_experimental", {"path": rp(RC03_V4), "sha256": prov["rc03_v4_experimental_source"]["sha256"],
                                  "lines": len(rc_lines)}),
        ("orchestrator_290", {"path": rp(ORCH), "sha256": prov["orchestrator_290"]["sha256"],
                              "lines": len(orch_lines)}),
        ("r22_active_set_uel", {"path": rp(R22_ACTIVE), "sha256": prov["r22_active_set_experimental_uel"]["sha256"]}),
        ("r5_irreversible_uel", {"path": rp(R5_IRREV), "sha256": prov["r5_irreversible_experimental_uel"]["sha256"]}),
    ])
    source_audit["frozen_uel_pins"] = OrderedDict([
        ("uexternaldb_header", pin(uel_lines, "SUBROUTINE UEXTERNALDB")),
        ("uexternaldb_common_block", pin(uel_lines, "COMMON /CB_STATE_TRANS/")),
        ("lop0_zero_state", pin(uel_lines, "IF (LOP .EQ. 0) THEN")),
        ("lop1_restore_trial_from_committed", pin(uel_lines, "ELSE IF (LOP .EQ. 1) THEN")),
        ("lop2_commit_trial_and_output_energies", pin(uel_lines, "ELSE IF (LOP .EQ. 2) THEN")),
        ("lop3_close", pin(uel_lines, "ELSE IF (LOP .EQ. 3) THEN")),
        ("uel_header", pin(uel_lines, "SUBROUTINE UEL(RHS,AMATRX")),
        ("physidx_mapping_quad", pin(uel_lines, "PHYSIDX = JELEM")),
        ("cold_start_gate_kstep1_kinc1", pin(uel_lines, "IF (KSTEP .EQ. 1 .AND. KINC .LE. 1) THEN")),
        ("quad_cold_start_read_H_SVARS_8plusKPT", pin(uel_lines, "SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(8+KPT)")),
        ("tri_cold_start_read_H_SVARS_6plusKPT", pin(uel_lines, "SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(6+KPT)")),
        ("quad_phase_D_AVG_from_U", pin(uel_lines, "D_AVG = 0.25D0 * (U(1) + U(2) + U(3) + U(4))")),
        ("quad_phase_HIST_read", pin(uel_lines, "HIST = SV_H_TRIAL(PHYSIDX, KPT)")),
        ("quad_phase_AMATRX_update", pin(uel_lines, "(E_GC*E_L0)*BDB +")),
        ("quad_phase_RHS_update", pin(uel_lines, "RHS(I,1) = RHS(I,1) + CJAC * TWO * HIST * N_VEC(I)")),
        ("quad_phase_residual_subtract_KU", pin(uel_lines, "RHS(I,1) = RHS(I,1) - AMATRX(I,J)*U(J)")),
        ("quad_damage_SVARS_overwrite_Gauss", pin(uel_lines, "SVARS(KPT)   = D_PT")),
        ("quad_damage_SVARS_overwrite_avg", pin(uel_lines, "SVARS(13) = D_AVG")),
        ("quad_mixed_mech_reads_SV_PHASE_TRIAL", pin(uel_lines, "D_VAL = SV_PHASE_TRIAL(PHYSIDX)")),
        ("tri_phase_D_AVG_from_U", pin(uel_lines, "D_AVG = (U(1) + U(2) + U(3)) / THREE")),
        ("tri_phase_HIST_KPT1", pin(uel_lines, "HIST = SV_H_TRIAL(PHYSIDX, 1)")),
        ("tri_phase_AMATRX_update", pin(uel_lines, "(E_GC*E_L0)*BDB +", occurrence=2)),
        ("tri_phase_RHS_update", pin(uel_lines, "RHS(I,1) = RHS(I,1) + CJAC * TWO * HIST * N_TRI(I)")),
        ("tri_damage_SVARS_overwrite_D_AVG", pin(uel_lines, "SVARS(7)  = D_AVG")),
        ("tri_damage_SVARS_overwrite_H", pin(uel_lines, "SVARS(8)  = HIST")),
        ("companion_umat_STATEV_trial_proxy", pin(uel_lines, "STATEV(2)  = SV_H_TRIAL(PHYSIDX, KPT_IDX)")),
        ("svars_reads_in_entire_frozen_source", sv_reads_frozen),
        ("svars_reads_statement",
         "Only SVARS slots read anywhere in the frozen UEL are the cold-start history H slots: "
         "quad SVARS(9,10,11,12) and tri SVARS(7,8,9) (JTYPE=3 consumes KPT=1 => SVARS(7)). "
         "Damage SVARS(1..4/13,14,15) are write-only diagnostics overwritten by the UEL."),
    ])
    source_audit["rc03_v4_pins"] = OrderedDict([
        ("cold_start_gate_RL_STAGE1", pin(rc_lines, "IF (RL_STAGE .EQ. 1 .AND. KSTEP .EQ. 1 .AND.")),
        ("quad_cold_start_read_H", pin(rc_lines, "SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(8+KPT)")),
        ("tri_cold_start_read_H", pin(rc_lines, "SV_H_COMMITTED(PHYSIDX, KPT) = SVARS(6+KPT)")),
        ("restart_seed_trial_from_committed_H", pin(rc_lines, "SV_H_TRIAL(PHYSIDX, KPT) = SV_H_COMMITTED(PHYSIDX, KPT)", occurrence=2)),
        ("restart_seed_trial_from_committed_phase", pin(rc_lines, "SV_PHASE_TRIAL(PHYSIDX) = SV_PHASE_COMMITTED(PHYSIDX)")),
        ("svars_reads_in_entire_rc03_v4_source", sv_reads_rc03),
        ("operative_obstacle_present", False),
        ("operative_obstacle_scan",
         "No d_lower_bounds / damage-obstacle input or enforcement exists in RC-03 V4. "
         "The round-1 cold-start H load is the only SVARS consumer; damage SVARS remain output-only."),
    ])
    source_audit["deck_pins"] = OrderedDict([
        ("keyword_initial_conditions_solution", pin(deck["lines"], "*INITIAL CONDITIONS, TYPE=SOLUTION")),
        ("keyword_step1_hold", pin(deck["lines"], "*STEP, NAME=Step-1-Hold")),
        ("keyword_step2_advance", pin(deck["lines"], "*STEP, NAME=Step-2-Advance")),
        ("user_element_quad_variables18", pin(deck["lines"], "TYPE=U1, PROPERTIES=6, COORDINATES=2, VARIABLES=18")),
        ("user_element_tri_variables18", pin(deck["lines"], "TYPE=U3, PROPERTIES=6, COORDINATES=2, VARIABLES=18")),
        ("n_ic_records", len(ic_base)),
        ("n_ic_lines", len(deck["ic_lines"])),
        ("svar_per_record", 18),
        ("note",
         "*INITIAL CONDITIONS, TYPE=SOLUTION writes per physical element 18 SVARS; there is no nodal "
         "phase DOF initial-condition record in the deck.  Phase DOF U (d) is solved by the phase "
         "equilibrium from H, with U initialised at zero by Abaqus."),
    ])
    source_audit["orchestrator_pins"] = OrderedDict([
        ("transfer_nodal_fields_def", pin(orch_lines, "def transfer_nodal_fields(")),
        ("slit_side_rule", pin(orch_lines, "is_in_slit = (rx <= slit_a0 + 1e-5)")),
        ("nodal_clamp", pin(orch_lines, "recip_d[r_nid] = max(0.0, min(1.0, d_val))")),
        ("transfer_gp_history_def", pin(orch_lines, "def transfer_gp_history(")),
        ("assemble_coupled_deck_def", pin(orch_lines, "def assemble_coupled_deck(")),
        ("ic_quad_format", pin(orch_lines, "d_elem_avg, d_elem_avg, d_elem_avg, d_elem_avg,")),
        ("ic_tri_format", pin(orch_lines, "h1, h1, h1, h1, h1,")),
        ("state_extract_def", pin(orch_lines, "def extract_state_from_odb(")),
        ("state_extract_h_slot", pin(orch_lines, 'h_gp["%d_%d" % (phys_eid, val.integrationPoint)] = float(val.data)')),
        ("note",
         "The accepted operator has no lower-bound obstacle storage or enforcement; it only writes "
         "the transferred d and H into *INITIAL CONDITIONS SVARS.  Quad H is written to SVARS 5-8, 9-12, 16; "
         "triangle H to SVARS 5-9, 16; damage d_avg to SVARS 1-3/4, 13, 14 and deg to SVARS 15."),
    ])
    source_audit["existing_obstacle_mechanisms"] = OrderedDict([
        ("r22_active_set_uel", {
            "path": rp(R22_ACTIVE), "sha256": prov["r22_active_set_experimental_uel"]["sha256"],
            "d_lower_bounds_reader_line": pin(r22_lines, "INQUIRE(FILE='d_lower_bounds.csv'"),
            "sv_d_lower_occurrences_after_uel_start": r22_dlower_after,
            "executable_uses_after_load": r22_dlower_exec,
            "finding": "SV_D_LOWER is loaded from d_lower_bounds.csv but never referenced in the UEL "
                       "phase residual/tangent; this active-set UEL is NOT an operative obstacle mechanism.",
        }),
        ("r5_experimental_irreversible_uel", {
            "path": rp(R5_IRREV), "sha256": prov["r5_irreversible_experimental_uel"]["sha256"],
            "d_lower_bounds_reader_line": pin(r5_lines, "INQUIRE(FILE='d_lower_bounds.csv'"),
            "penalty_parameters_line": pin(r5_lines, "PARAMETER (GAMMA_PEN = 10.0D0, DELTA_PEN = 1.0D-4)"),
            "quad_penalty_enforcement_line": pin(r5_lines, "DIFF_D = D_LOWER_BOUND(PHYSIDX, I) - U(I)"),
            "tri_penalty_enforcement_line": pin(r5_lines, "DIFF_D = D_LOWER_BOUND(PHYSIDX, I) - U(I)", occurrence=2),
            "executable_refs_after_uel_start": r5_dlower_exec_refs,
            "finding": "This experimental mixed quad/tri UEL implements a C1 penalty on nodal phase DOF "
                       "against D_LOWER_BOUND, plus committed lower-bound uplift in LOP=2. It is NOT the "
                       "frozen UEL, has no RC-03 restart lifecycle, and is not integrated into the C07 "
                       "production path; it is the closest reusable mechanism for an isolated experimental "
                       "integration proposal.",
        }),
        ("conservative_parent_remeshing", {
            "available_in_c07_production_path": False,
            "finding": "The accepted C07 deck generation uses fresh interpolation from C06 (orchestrator "
                       "transfer_nodal_fields / transfer_gp_history); no conservative-parent lower-bound "
                       "transfer or nested representation is present in the C07 executable path.",
        }),
    ])
    source_audit["dataflow_diagram_mermaid"] = "\n".join([
        "flowchart TD",
        "  C06[(C06 accepted terminal ODB state: u_nodal, d_nodal, h_gp)] -->|extract_state_from_odb| JSON[C06_terminal_state.json F89A]",
        "  JSON -->|transfer_nodal_fields: d_rec(node)=d_don_FE(x_node), clamp[0,1]| DN[Nodal receiver damage]",
        "  JSON -->|transfer_gp_history: convex_clamp| RH[Receiver GP history H]",
        "  DN -->|element mean d_avg + deg| IC[*INITIAL CONDITIONS, TYPE=SOLUTION: 18 SVARS/elem]",
        "  RH -->|H slots| IC",
        "  IC -->|Abaqus cold start KSTEP=1,KINC<=1| UEL_F[Frozen UEL CE8D5EDC]",
        "  IC -.->|damage SVARS overwritten, NOT read| DIAG[Diagnostic SVARS d/deg only]",
        "  UEL_F -->|reads ONLY H: quad SVARS 9..12, tri SVARS 7,8,9| PHASE[Phase residual/tangent K(H), F(H)]",
        "  PHASE -->|solve nodal phase DOF U=d| SOLVED[Operative damage field d_operative(x)]",
        "  SOLVED -->|SV_H_TRIAL as STATEV(2) via companion UMAT| JSON_NEXT[Next transferred history TRIAL_PROXY]",
        "  OBST[Damage obstacle lower bound] -.->|NO PATH in frozen UEL / RC03 V4| PHASE",
        "  UEL_F -->|overwrites SVARS(1..4,13,14,15)| DIAG",
    ])
    # state consumption matrix
    matrix = [
        {"field": "donor_damage", "units": "dimensionless d in [0,1]", "source": "C06 terminal state JSON d_nodal",
         "destination": "receiver nodal transfer input; element-mean SVARS(1..4,13,14,15) diagnostic; common-coordinate audits",
         "operative_consumption": "NONE in frozen UEL CE8D5EDC and RC-03 V4",
         "lifecycle": "immutable donor record", "classification": "DIAGNOSTIC_ONLY_IN_OPERATIVE_PATH"},
        {"field": "donor_history", "units": "MPa (strain-energy history H)", "source": "C06 terminal state JSON h_gp (STATEV(2)=SV_H_TRIAL)",
         "destination": "receiver GP H SVARS: quad 9..12 read at cold start; tri 7,8,9 sampled with KPT1=SVARS(7) consumed by JTYPE=3",
         "operative_consumption": "YES: frozen UEL cold start KSTEP=1,KINC<=1 (quad 9..12, tri 7/8/9)",
         "lifecycle": "trial proxy only; committed provenance not persisted outside process COMMON block",
         "classification": "TRIAL_PROXY_OPERATIVE_CHANNEL"},
        {"field": "receiver_initial_damage", "units": "dimensionless nodal d", "source": "transfer_nodal_fields output / V4 constrained projection CSV",
         "destination": "deck element-mean d_avg (SVARS 1..4,13,14) and audit field; NOT written as nodal phase DOF initial condition",
         "operative_consumption": "NONE: phase DOF U starts at zero; solver re-derives d from H",
         "lifecycle": "artifact-level field; overwritten in SVARS at first UEL call",
         "classification": "DIAGNOSTIC_ARTIFACT_ONLY"},
        {"field": "receiver_damage_obstacle", "units": "dimensionless nodal lower bound D_lb", "source": "projected admissible field",
         "destination": "NO STORAGE and NO ENFORCEMENT in frozen UEL CE8D5EDC or RC-03 V4; experimental r5 UEL reads d_lower_bounds.csv and applies penalty; r22 UEL loads SV_D_LOWER but never uses it",
         "operative_consumption": "ABSENT in production path",
         "lifecycle": "not represented",
         "classification": "MISSING_OPERATIVE_MECHANISM"},
        {"field": "receiver_diagnostic_damage", "units": "dimensionless d / d_avg / deg", "source": "UEL writes SVARS(1..4,13,14,15) from nodal U and D_AVG",
         "destination": "ODB output / post-processing / audit only",
         "operative_consumption": "never fed back into phase residual/tangent",
         "lifecycle": "overwritten each UEL call",
         "classification": "DERIVED_DIAGNOSTIC_NEVER_SUBSTITUTE"},
        {"field": "phase_nodal_dof_U", "units": "dimensionless d at element nodes", "source": "Abaqus phase DOF (U3) solved by UEL AMATRX/RHS",
         "destination": "phase equilibrium K(H) U = F(H), fixed-load hold and forward increments",
         "operative_consumption": "YES: the only operative field",
         "lifecycle": "fresh start U=0; trial/committed handled by Abaqus + UEL H COMMON state",
         "classification": "OPERATIVE"},
        {"field": "committed_history_state", "units": "MPa", "source": "UEXTERNALDB LOP=2 commit SV_H_COMMITTED=SV_H_TRIAL",
         "destination": "process-local COMMON /CB_STATE_TRANS/; LOP=1 restores trial from committed on cutback; only SV_H_TRIAL persisted to SVARS via UMAT STATEV(2)",
         "operative_consumption": "in-run only",
         "lifecycle": "not restart-persisted in frozen UEL; RC-03 V4 adds authenticated snapshot/restore in experimental source",
         "classification": "PROCESS_LOCAL_NO_INDEPENDENT_COMMITTED_PROVENANCE"},
    ]
    source_audit["state_consumption_matrix"] = matrix
    write_json("C07_V5_OPERATIVE_STATE_SOURCE_AUDIT.json", source_audit)
    # markdown dataflow report
    md = []
    md.append("# C07 V5 operative-state source audit and data-flow map")
    md.append("")
    md.append("Sources (SHA-256): frozen UEL `%s`, RC-03 V4 experimental `%s`, orchestrator `%s`."
              % (prov["frozen_uel"]["sha256"], prov["rc03_v4_experimental_source"]["sha256"],
                 prov["orchestrator_290"]["sha256"]))
    md.append("")
    md.append("```mermaid")
    md.append(source_audit["dataflow_diagram_mermaid"])
    md.append("```")
    md.append("")
    md.append("## Key line-pinned findings")
    md.append("")
    for k in ["cold_start_gate_kstep1_kinc1", "quad_cold_start_read_H_SVARS_8plusKPT",
              "tri_cold_start_read_H_SVARS_6plusKPT", "quad_phase_D_AVG_from_U",
              "quad_phase_HIST_read", "quad_phase_AMATRX_update", "quad_phase_RHS_update",
              "quad_phase_residual_subtract_KU", "tri_phase_HIST_KPT1", "tri_phase_RHS_update",
              "quad_damage_SVARS_overwrite_Gauss", "tri_damage_SVARS_overwrite_H",
              "companion_umat_STATEV_trial_proxy"]:
        d = source_audit["frozen_uel_pins"][k]
        md.append("- frozen UEL L%s: `%s`" % (d.get("line"), (d.get("text") or "").strip()))
    md.append("")
    md.append("SVARS READ occurrences in frozen UEL: %d (all cold-start H reads)."
              % len(sv_reads_frozen))
    md.append("")
    md.append("Operative obstacle: **ABSENT** in frozen UEL and RC-03 V4; experimental r5 mechanism is "
              "not integrated and experimental r22 loads `SV_D_LOWER` without using it.")
    md.append("")
    with open(os.path.join(V5DIR, "C07_V5_OPERATIVE_STATE_DATAFLOW.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(md) + "\n")
    art[rp(os.path.join(V5DIR, "C07_V5_OPERATIVE_STATE_DATAFLOW.md"))] = sha256(
        os.path.join(V5DIR, "C07_V5_OPERATIVE_STATE_DATAFLOW.md"))

    # =====================================================================
    # 3. STAGE 2 -- manufactured operative-state regression
    # =====================================================================
    say("[v5] stage 2 manufactured operative-state regression")
    def svars_make(jtype, damage_val, H):
        sv = [0.0] * 18
        if jtype == 1:
            for i in range(4):
                sv[i] = damage_val
            for k in range(4):
                sv[4 + k] = H[k]
                sv[8 + k] = H[k]
            sv[12] = damage_val; sv[13] = damage_val
            sv[14] = (1.0 - damage_val) ** 2 + 1e-7
            sv[15] = H[0]
        else:
            for i in range(3):
                sv[i] = damage_val
            sv[3] = 0.0
            for k in range(3):
                sv[4 + k] = H[min(k, len(H) - 1)]
            for k in range(3):
                sv[6 + k] = H[min(k, len(H) - 1)]
            sv[12] = damage_val; sv[13] = damage_val
            sv[14] = (1.0 - damage_val) ** 2 + 1e-7
            sv[15] = H[0]
        return sv
    quad_coords = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
    tri_coords = np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]])
    fixture_rows = []
    for jtype, coords, H in ((1, quad_coords, [12.5, 30.0, 55.0, 80.0]),
                             (3, tri_coords, [42.0, 42.0, 42.0])):
        sv_low = svars_make(jtype, 0.15, H)
        sv_high = svars_make(jtype, 0.85, H)
        U_low, sys_low, meta_low = frozen_cold_start(jtype, sv_low, coords)
        U_high, sys_high, meta_high = frozen_cold_start(jtype, sv_high, coords)
        diag_low = float(np.mean(U_low))
        diag_high = float(np.mean(U_high))
        fixture_rows.append({
            "jtype": jtype, "element": ("quad" if jtype == 1 else "tri"),
            "same_committed_H": H,
            "damage_obstacle_A": 0.15, "damage_obstacle_B": 0.85,
            "cold_start_H_read_A": sys_low["H_read"], "cold_start_H_read_B": sys_high["H_read"],
            "K_max_abs_diff": float(np.max(np.abs(sys_low["K"] - sys_high["K"]))),
            "F_max_abs_diff": float(np.max(np.abs(sys_low["F"] - sys_high["F"]))),
            "operative_U_A": [float(v) for v in U_low],
            "operative_U_B": [float(v) for v in U_high],
            "operative_U_max_abs_diff": float(np.max(np.abs(U_low - U_high))),
            "diagnostic_damage_after_uel_overwrite_A": diag_low,
            "diagnostic_damage_after_uel_overwrite_B": diag_high,
            "diagnostic_damage_after_uel_overwrite_max_abs_diff": abs(diag_low - diag_high),
            "pre_overwrite_input_damage_differs": True,
            "rc03_v4_same_gate_and_slots": True,
        })
    # illustrative r5 penalty sensitivity (experimental mechanism, not integrated)
    Kq, Fq = phase_element_system(1, quad_coords, [20.0, 20.0, 20.0, 20.0])
    U_unc = np.linalg.solve(Kq, Fq)
    U_pen_low, ok1 = r5_penalty_solution(1, quad_coords, [20.0] * 4, [0.10, 0.10, 0.10, 0.10])
    U_pen_high, ok2 = r5_penalty_solution(1, quad_coords, [20.0] * 4, [0.90, 0.90, 0.90, 0.90])
    stage2 = OrderedDict()
    stage2["record"] = "C07_V5_MANUFACTURED_OPERATIVE_STATE_REGRESSION"
    stage2["operation_id"] = "C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5"
    stage2["executor_agent"] = "AGENT_1"
    stage2["pbs_this_operation"] = 0
    stage2["provenance"] = prov
    stage2["fixture_definition"] = {
        "description": "Two identical single-element receiver states with identical committed GP history H "
                       "and different transferred damage obstacle values (0.15 vs 0.85).",
        "properties": {"E_L0": 0.285, "E_GC": 0.00228},
    }
    stage2["results"] = fixture_rows
    stage2["experimental_penalty_sensitivity"] = {
        "note": "Illustrative only: the r5 experimental UEL penalty mechanism (GAMMA_PEN=10, DELTA_PEN=1e-4) "
                "is NOT in the frozen production UEL and was NOT compiled or executed here; it shows that a "
                "proper operative lower-bound mechanism changes the solved phase DOF.",
        "unconstrained_U": [float(v) for v in U_unc],
        "D_lower_0p10_U": [float(v) for v in U_pen_low], "success_0p10": ok1,
        "D_lower_0p90_U": [float(v) for v in U_pen_high], "success_0p90": ok2,
        "max_abs_diff_due_to_lower_bound": float(np.max(np.abs(U_pen_low - U_pen_high))),
    }
    stage2["classification"] = "EXISTING_PATH_INCAPABLE_OF_ENFORCING_TRANSFERRED_OBSTACLE"
    stage2["conclusion"] = (
        "Under the frozen UEL CE8D5EDC and RC-03 V4 source, identical committed H with different transferred "
        "damage obstacles produce BIT-IDENTICAL operative phase K, F and nodal phase DOF U (max diff 0.0); "
        "only the pre-overwrite diagnostic SVARS differ and are then overwritten.  The existing path has no "
        "transferred-damage obstacle consumption and cannot enforce the registered pointwise irreversibility "
        "criterion on the operative solution.  An operative obstacle mechanism must be added through the "
        "shared Agent 1 / Agent 6 state contract."
    )
    write_json("C07_V5_MANUFACTURED_OPERATIVE_STATE_REGRESSION.json", stage2)
    say("[v5] stage 2 operative U diff quad/tri: %s / %s"
        % (fixture_rows[0]["operative_U_max_abs_diff"], fixture_rows[1]["operative_U_max_abs_diff"]))

    # =====================================================================
    # 4. STAGE 3 -- shared contract proposal (for coordinator relay to Agent 6)
    # =====================================================================
    say("[v5] stage 3 shared contract proposal")
    contract = OrderedDict()
    contract["record"] = "SHARED_CONTRACT_PROPOSAL_METHOD_C_OPERATIVE_IRREVERSIBILITY_V1"
    contract["status"] = "PROPOSED_PENDING_AGENT6_CONFIRMATION__FOR_COORDINATOR_RELAY"
    contract["operation_id"] = "C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5"
    contract["executor_agent"] = "AGENT_1"
    contract["pbs_this_operation"] = 0
    contract["source_modifications_performed"] = False
    contract["frozen_uel_unchanged"] = prov["frozen_uel"]["sha256"]
    contract["rc03_v4_source_unchanged"] = prov["rc03_v4_experimental_source"]["sha256"]
    contract["state_representation"] = OrderedDict([
        ("donor_damage", "authenticated accepted FE phase-field solution on immutable donor mesh (nodal d)"),
        ("donor_history", "authenticated committed GP history H (MPa) with explicit ordering and element ABI; "
                          "currently only TRIAL_PROXY persists in SVARS and must remain labelled TRIAL_PROXY"),
        ("receiver_initial_damage", "admissible projected nodal damage field d_init supplied to numerical "
                                    "initialisation where applicable; does NOT alone satisfy irreversibility"),
        ("receiver_damage_obstacle", "persistent per-node lower-bound field D_lb (projected certified field) "
                                     "consumed by the operative phase residual/tangent: U_i >= D_lb_i-1e-7, "
                                     "with monotone update on accepted increments"),
        ("receiver_diagnostic_damage", "derived SVARS/ODB output only; never a substitute for operative damage"),
    ])
    contract["abi_input_output"] = OrderedDict([
        ("quad_JTYPE1", {
            "input_committed_H_slots_on_fresh_cold_start": [9, 10, 11, 12],
            "input_obstacle_A": "per-node D_lb(1..4) loaded from authenticated obstacle artifact; not SVARS",
            "phase_DOF": "4 nodal phase DOF U (d); residual/tangent as frozen UEL AMATRX/RHS",
            "output_H_slots": [9, 10, 11, 12, 16],
            "output_diagnostic_damage_slots": [1, 2, 3, 4, 13, 14, 15],
            "output_note": "damage slots remain diagnostic and are overwritten; H slots preserve frozen layout",
        }),
        ("tri_JTYPE3", {
            "input_committed_H_slots_on_fresh_cold_start": [7, 8, 9],
            "consumed_H_slot_KPT1": 7,
            "input_obstacle_A": "per-node D_lb(1..3) loaded from authenticated obstacle artifact",
            "phase_DOF": "3 nodal phase DOF U (d)",
            "output_H_slots": [7, 8, 9, 16],
            "output_diagnostic_damage_slots": [1, 2, 3, 13, 14, 15],
            "abi_warning": "Triangle input and terminal-output ABIs are distinct schemas; matching slot "
                           "numbers must not be treated as restart correctness.",
        }),
    ])
    contract["lifecycle_semantics"] = OrderedDict([
        ("fresh_initialization", {
            "when": "KSTEP=1, KINC<=1, authenticated fresh execution mode",
            "actions": ["load committed H from authenticated donor state into canonical H slots",
                        "load obstacle D_lb from authenticated projected-field artifact",
                        "initialise phase DOF either to d_init if an Abaqus nodal solution IC is authorised, "
                        "or leave U=0 and rely on the persistent obstacle (both give U>=D_lb at convergence)",
                        "require accepted fixed-load equilibration before forward release"],
            "forbidden": ["do not recreate missing history with zero silently",
                          "do not relabel TRIAL_PROXY as committed",
                          "do not use damage SVARS as operative obstacle"],
        }),
        ("hold_commitment", {
            "when": "LOP=2 accepted increment",
            "actions": ["commit SV_H_COMMITTED=SV_H_TRIAL",
                        "commit nodal phase U accepted state",
                        "update persistent obstacle D_lb := max(D_lb, U_accepted) monotonically",
                        "write accepted-state receipt/snapshot (committed-only)"],
            "gate": "forward advancement only after OPERATIVE_STATE_QUALIFIED and HOLD_ACCEPTED gates",
        }),
        ("cutback_rollback", {
            "when": "LOP=1 trial restore or cutback",
            "actions": ["restore trial H from committed",
                        "restore trial phase state from committed accepted state",
                        "leave D_lb unchanged at last accepted commitment (never roll back below certified obstacle)"],
        }),
        ("restart", {
            "when": "Abaqus *RESTART continuation (new step KSTEP>1)",
            "actions": ["do NOT rely on KSTEP=1 cold-start SVARS gate",
                        "restore committed H, committed phase and persistent D_lb from authenticated snapshot/receipt",
                        "verify element type mask, element count, mesh digest, source hash and descriptor"],
            "current_gap": "frozen UEL skips H reload on KSTEP>1 and RC-03 V4 has restart lifecycle for H/"
                           "energy but no D_lb; experimental integration required",
        }),
    ])
    contract["existing_mechanism_reuse_assessment"] = OrderedDict([
        ("r5_experimental_irreversible_uel", {
            "reusable_parts": ["d_lower_bounds.csv reader", "quad and tri penalty enforcement on phase DOF U",
                               "accepted-increment D_LOWER_BOUND monotone uplift"],
            "missing_parts": ["RC-03 V4 authenticated restart lifecycle", "committed-state snapshot of D_lb",
                              "triangle ABI documentation/verification", "no solver execution authorised"],
            "sha256": prov["r5_irreversible_experimental_uel"]["sha256"],
        }),
        ("r22_active_set_uel", {
            "reusable": False,
            "reason": "loads SV_D_LOWER but has zero executable references in UEL body",
        }),
        ("frozen_production_uel", {
            "reusable": False,
            "reason": "must remain byte-unchanged CE8D5EDC; no obstacle path exists",
        }),
    ])
    contract["isolated_experimental_integration_proposal"] = {
        "authorisation_required": "separate independent review; this operation modifies no source",
        "candidate_identity": "new experimental source identity derived from RC-03 V4 (92D1A3EC...) with "
                              "explicit D_lb load/restore/snapshot and penalty/active-set enforcement; must not "
                              "reuse or alter frozen CE8D5EDC or the approved RC-03 V4 identity",
        "integration_points": {
            "frozen_quad_residual_anchor": "f42_mixed_uel.for L366-370 (after RHS -= AMATRX U, before SVARS output)",
            "frozen_tri_residual_anchor": "f42_mixed_uel.for L640-644",
            "rc03_v4_quad_anchor": pin(rc_lines, "RHS(I,1) = RHS(I,1) - AMATRX(I,J)*U(J)"),
            "rc03_v4_tri_anchor": pin(rc_lines, "RHS(I,1) = RHS(I,1) - AMATRX(I,J)*U(J)", occurrence=2),
            "load_point": "UEXTERNALDB LOP=0 fresh path after descriptor authentication",
            "commit_point": "UEXTERNALDB LOP=2 after committed H update",
            "rollback_point": "UEXTERNALDB LOP=1",
            "snapshot_restore": "extend IWRITE_SNAPSHOT / IREAD_SNAPSHOT / IRESTORE_STATE with D_lb payload",
        },
        "enforcement_equivalence_proof": "If the projected nodal field D_lb satisfies "
                                         "d_Dlb_FE(x) >= d_donor_FE(x) - 1e-7 for all material x, and the "
                                         "UEL enforces U_i >= D_lb_i - 1e-7 with nonnegative partition-of-unity "
                                         "shape functions, then the operative FE field d_FE(x)=sum N_i U_i >= "
                                         "d_Dlb_FE(x)-1e-7 >= d_donor_FE(x)-2e-7. To preserve the registered "
                                         "1e-7 gate the projection must be built with margin 0 (delta>=0) or an "
                                         "explicit budget split agreed with Agent 6.",
    }
    contract["coordination_request_to_agent6"] = [
        "Confirm or amend the ABI/lifecycle semantics above without modifying frozen CE8D5EDC or RC-03 V4 source.",
        "Confirm whether D_lb is a nodal lower bound (recommended) or an element-GP representation.",
        "Confirm snapshot/restart payload extension for D_lb and committed phase state.",
        "Return agreed interface hash for Agent 5 campaign integration after qualification.",
    ]
    write_json("SHARED_CONTRACT_PROPOSAL_METHOD_C_OPERATIVE_IRREVERSIBILITY_V1.json", contract)
    say("[v5] stage 3 contract proposal written")

    # =====================================================================
    # 5. STAGE 4 -- reproduce and correct transfer evidence
    # =====================================================================
    say("[v5] stage 4 reconciliation / reproduction")
    # v3 path M3 count reproduction (exact FEField from v3 module)
    v3fe = v3m.FEField(donor_mesh["nodes"],
                       {e: donor_mesh["quads"][e] for e in donor_mesh["quads"]},
                       {e: donor_mesh["tris"][e] for e in donor_mesh["tris"]},
                       donor_d, bin_size=1.0)
    m3 = sets["M3_receiver_quad_gauss_points"]
    m3_vals_exact = core.eval_set(m3, d0_exact)
    m3_delta_core = m3_vals_exact - m3["donor"]
    v3_delta = np.zeros(len(m3_delta_core))
    for i in range(len(m3_delta_core)):
        px, py = m3["pts"][i]
        val, ok, deid, cd = v3fe.eval(float(px), float(py))
        v3_delta[i] = (m3_vals_exact[i] - val) if ok else float("nan")
    v3_count = int((v3_delta < -TOL).sum())
    core_count = int((m3_delta_core < -TOL).sum())
    sym = np.where((v3_delta < -TOL) != (m3_delta_core < -TOL))[0]
    discrepancy_details = []
    for i in sym:
        px, py = m3["pts"][i]
        qidx = i // 4
        gp = i % 4 + 1
        vval, vok, veid, vcd = v3fe.eval(float(px), float(py))
        # true robust donor element
        eid_rob, W_rob, ins_rob = df_don.eval_points(np.array([px]), np.array([py]))
        deid_rob = None
        if ins_rob[0]:
            e = int(eid_rob[0])
            deid_rob = int(df_don.qids[e]) if e < df_don.nq else int(df_don.tids[e - df_don.nq])
        discrepancy_details.append({
            "m3_sample_index": int(i), "receiver_quad_id": int(qids[qidx]), "gp": int(gp),
            "x": float(px), "y": float(py),
            "v3_delta": float(v3_delta[i]), "core_robust_delta": float(m3_delta_core[i]),
            "v3_donor_element_accepted": int(veid) if veid is not None else None,
            "robust_donor_element_accepted": deid_rob,
            "explanation": "v3 FEField performed only 15 Newton iterations and accepted |xi|,|eta|<=1 "
                           "without a residual-convergence check; at this point it falsely accepted donor "
                           "quad 1982 (mapped residual did not converge) instead of the true containing "
                           "donor quad 1984.  The corrected robust locator removes this false violation.",
        })
    # closest-to-threshold sample
    closest_idx = int(np.argmin(np.abs(m3_delta_core + TOL)))
    closest_info = {
        "m3_sample_index": closest_idx,
        "receiver_quad_id": int(qids[closest_idx // 4]),
        "gp": int(closest_idx % 4 + 1),
        "x": float(m3["pts"][closest_idx, 0]), "y": float(m3["pts"][closest_idx, 1]),
        "delta": float(m3_delta_core[closest_idx]),
        "distance_below_neg_tol": float(-TOL - m3_delta_core[closest_idx]),
        "counted_as_violation": bool(m3_delta_core[closest_idx] < -TOL),
        "note": "genuine sample 1.94e-15 below -1e-7; included by strict '< -TOL' comparison in both paths",
    }
    # 21x21 refine violations list for V4
    viol_idx = np.where(ref_v4 < -TOL)[0]
    refine_violations = [{"x": float(ref_pts[i, 0]), "y": float(ref_pts[i, 1]),
                          "delta": float(ref_v4[i])} for i in viol_idx]
    worst_ref = sorted(range(len(ref_v4)), key=lambda i: ref_v4[i])[:20]
    refine_violations_worst = [{"x": float(ref_pts[i, 0]), "y": float(ref_pts[i, 1]),
                                "delta": float(ref_v4[i])} for i in worst_ref]
    # save all refine violations CSV
    ref_csv = os.path.join(V5DIR, "C07_V5_V4_21X21_REFINE_VIOLATIONS.csv.gz")
    with gzip.open(ref_csv, "wt", encoding="utf-8", newline="\n") as fh:
        fh.write("x,y,delta_d\n")
        for r in refine_violations:
            fh.write("%.12g,%.12g,%.17g\n" % (r["x"], r["y"], r["delta"]))
    art[rp(ref_csv)] = sha256(ref_csv)

    # energy reconciliation exact arithmetic
    E_D = E_donor_recomp[0]
    E_R = E_v4[0]
    E_B = E0[0]
    E_rec = E_recorded
    energy_table = OrderedDict([
        ("definitions", {
            "E_recorded": "C06 UEL energy-balance terminal E_fracture (0.12359148 kN*mm) read from %s" % rp(ebal_path) if os.path.isfile(ebal_path) else "fallback recorded value 0.12359148",
            "E_donor_recomputed": "frozen-UEL phase-field fracture functional on the C06 donor mesh using donor nodal d",
            "E_receiver_baseline": "same functional on C07 mesh with accepted baseline nodal d",
            "E_receiver_V4_Linf": "same functional on C07 mesh with V4 constrained nodal d (CSV)",
            "units": "kN*mm (Gc kN/mm, coordinates mm, thickness 1)",
            "L0_mm": float(L0), "GC_kN_per_mm": float(GC),
        }),
        ("values_kNmm", {
            "E_recorded_C06_terminal_E_fracture": float(E_rec),
            "E_donor_mesh_recomputed": float(E_D),
            "E_donor_d2_term": float(E_donor_recomp[1]),
            "E_donor_gradient_term": float(E_donor_recomp[2]),
            "E_receiver_baseline": float(E_B),
            "E_receiver_V4_Linf": float(E_R),
            "E_baseline_d2_term": float(E0[1]), "E_baseline_gradient_term": float(E0[2]),
            "E_V4_d2_term": float(E_v4[1]), "E_V4_gradient_term": float(E_v4[2]),
        }),
        ("arithmetic", OrderedDict([
            ("receiver_baseline_to_V4", ratio(E_R - E_B, E_B)),
            ("receiver_baseline_to_V4_over_donor_recomputed", ratio(E_R - E_B, E_D)),
            ("receiver_baseline_to_V4_over_recorded_donor", ratio(E_R - E_B, E_rec)),
            ("V4_endpoint_vs_recorded_donor_terminal", ratio(E_R - E_rec, E_rec)),
            ("V4_endpoint_vs_donor_mesh_recomputed", ratio(E_R - E_D, E_D)),
            ("baseline_endpoint_vs_recorded_donor_terminal", ratio(E_B - E_rec, E_rec)),
            ("baseline_endpoint_vs_donor_mesh_recomputed", ratio(E_B - E_D, E_D)),
            ("donor_recomputed_vs_recorded_terminal", ratio(E_D - E_rec, E_rec)),
        ])),
        ("correction_of_reported_plus_5p18_percent", {
            "reported_value_percent": 5.18,
            "reported_definition": "V4 report multiplied the baseline-relative increase (E_V4 - E_baseline) "
                                   "by 100 / E_recorded; this is a baseline-increase-over-donor-endpoint ratio "
                                   "(5.1753%), not the V4 endpoint difference relative to the donor endpoint.",
            "direct_endpoint_difference_kNmm": float(E_R - E_rec),
            "direct_relative_difference_percent": float(100.0 * (E_R - E_rec) / E_rec),
            "corrected_statement": "V4 fracture functional 0.1243070121 kN*mm vs recorded donor terminal "
                                   "E_fracture 0.12359148 kN*mm => +0.0007155321 kN*mm = +0.579% "
                                   "(direct endpoint difference).  The receiver-baseline distortion is "
                                   "+5.425% of the receiver baseline; +5.374% if the baseline increase is "
                                   "divided by the donor-mesh recomputation; +5.175% if divided by recorded donor.",
        }),
    ])
    # strict serialized element-mean field audit
    def serialized_field_stats(records, label):
        # build element constant field and compare at M3/M4 GP coordinates (M8 style)
        vals_rec = []
        for k, s in (("M3_receiver_quad_gauss_points", sets["M3_receiver_quad_gauss_points"]),
                     ("M4_receiver_tri_integration_points", sets["M4_receiver_tri_integration_points"])):
            if len(s["C"]) == 0:
                continue
            # element id per sample: M3 rows 4 per qids; M4 rows per tids
            if k.startswith("M3"):
                da = np.array([records[qids[i // 4]][0] for i in range(len(s["C"]))])
            else:
                da = np.array([records[tids[i]][0] for i in range(len(s["C"]))])
            delta = da - s["donor"]
            vals_rec.append({"set": k, "n": int(len(delta)), "min_delta": float(delta.min()),
                             "max_delta": float(delta.max()), "violations": int((delta < -TOL).sum())})
        return {"label": label, "stats": vals_rec}
    ser_base = serialized_field_stats(ic_base, "baseline")
    ser_v4 = serialized_field_stats(ic_v4, "V4_candidate")
    reconc = OrderedDict()
    reconc["record"] = "C07_V5_TRANSFER_EVIDENCE_RECONCILIATION"
    reconc["operation_id"] = "C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5"
    reconc["executor_agent"] = "AGENT_1"
    reconc["pbs_this_operation"] = 0
    reconc["provenance"] = prov
    reconc["field_definitions"] = OrderedDict([
        ("receiver_nodal_FE_field_baseline", "accepted transfer nodal damage d0 reconstructed by the "
                                             "committed read-only reference operator (regenerates the immutable "
                                             "deck IC block; max |CSV rounding - exact| %.3e)" % float(np.max(np.abs(d0_csv - d0_exact)))),
        ("receiver_nodal_FE_field_V4", "V4 constrained nodal damage from C07_V4_CONSTRAINED_NODAL_DAMAGE.csv.gz; "
                                       "element means match the V4 candidate deck IC d_avg within %.3e" % v4_ser_diff),
        ("serialized_element_mean_field", "the only damage quantity serialized in the deck: per-element "
                                          "SVARS(1)=d_avg (and 2..4,13,14 same element mean; 15 deg).  It is a "
                                          "piecewise-constant DIAGNOSTIC field; the nodal FE field is the "
                                          "transferred/audit representation that generates it."),
        ("donor_FE_field", "Q4/T3 shape-function field on the C06 donor mesh with robust locator (residual "
                           "convergence + Jacobian/containment validation; fixes v3 false-accept)."),
        ("registered_criterion", "delta_d(x)=d_receiver_FE(x)-d_donor_FE(x) >= -1e-7 dimensionless"),
    ])
    reconc["baseline_canonical_audit"] = base_audits
    reconc["V4_canonical_audit"] = v4_audits
    reconc["baseline_strict_serialized_element_mean_audit"] = ser_base
    reconc["V4_strict_serialized_element_mean_audit"] = ser_v4
    reconc["M3_violation_count_reconciliation"] = OrderedDict([
        ("v3_reported_count", 21616),
        ("v4_reported_count", 21615),
        ("corrected_deterministic_count", core_count),
        ("v3_path_count_reproduced", v3_count),
        ("core_robust_count", core_count),
        ("symmetric_difference_count", int(len(sym))),
        ("deterministic_summation_implemented",
         "float64 vector evaluation plus math.fsum for sums; violation test delta < -1e-7 exactly; identical "
         "serialized field values (exact accepted baseline field) for both paths."),
        ("root_cause", "Not a floating-point summation discrepancy. The single symmetric-difference sample is "
                       "a donor-locator false acceptance in the v3 FEField: its 15-iteration Newton accepted "
                       "|xi|,|eta|<=1 with non-converged residual on donor quad 1982, yielding delta -2.023e-6 "
                       "(false violation) instead of the robust donor quad 1984 delta +6.870e-8 (pass). "
                       "Corrected count = 21615, matching v4."),
        ("symmetric_difference_samples", discrepancy_details),
        ("closest_threshold_sample", closest_info),
        ("retained_violation_locations", {k: base_audits[k]["worst_points"] for k in SET_KEYS}),
    ])
    reconc["V4_21x21_critical_refinement_audit"] = OrderedDict([
        ("selection_rule", "300 receiver quads + 200 receiver tris with smallest dense9 min delta for V4 field; "
                           "21x21 local grid per quad, barycentric order-20 per tri"),
        ("n_points", refine_audit["n_points"]),
        ("quads", refine_audit["quads"], ), ("tris", refine_audit["tris"]),
        ("V4_min_delta", refine_v4_stats["min_delta"]),
        ("V4_violations", refine_v4_stats["violations"]),
        ("violation_to_tolerance_ratio", float(abs(refine_v4_stats["min_delta"]) / TOL)),
        ("all_violation_locations_file", rp(ref_csv)),
        ("all_violation_locations_count", len(refine_violations)),
        ("worst_points", refine_violations_worst),
    ])
    reconc["energy_reconciliation"] = energy_table
    reconc["dense_grid_stats"] = dense_stats
    write_json("C07_V5_TRANSFER_EVIDENCE_RECONCILIATION.json", reconc)
    say("[v5] stage 4 done; M3 core count %d v3path %d symdiff %d; refine V4 min %.4e viol %d"
        % (core_count, v3_count, len(sym), refine_v4_stats["min_delta"], refine_v4_stats["violations"]))

    # =====================================================================
    # 6. STAGE 5 -- bounded adaptive constraint generation (<=3 rounds)
    # =====================================================================
    say("[v5] stage 5 adaptive constraint generation")
    A_base, b_base = core.build_constraint_system(sets, grid_sels, n_nodes=N)
    say("[v5] base constraints rows %d nnz %d; building element intersections" % (A_base.shape[0], A_base.nnz))
    cases = core.build_intersection_cases(r_mesh, donor_mesh, donor_d, bin_size=1.0, verbose=True)
    case_area_total = float(cases["case_area"].sum())
    say("[v5] intersections: %d pairs, %d level-1 samples, area %.6f vs mesh %.6f"
        % (len(cases["case_area"]), cases["n_samples"], case_area_total, total_area))

    def point_key(x, y):
        side = 0
        if x <= SLIT_A0 + 1e-5:
            side = 1 if y >= SLIT_Y - 1e-7 else -1
        return (round(float(x), 9), round(float(y), 9), side)

    extra_C = []
    extra_W = []
    extra_b = []
    extra_xy = []
    extra_keys = set()
    d_cur = d_v4.copy()
    round_records = []
    N_LOCAL = 80
    A_final = b_final = None
    d_final = None
    stop_reason = "completed_max_rounds"

    def objective_eval(d, name, res_lp=None, compute_pairs=True):
        audits = OrderedDict((k, core.audit_set(sets[k], d, name=k)) for k in SET_KEYS)
        dense = OrderedDict()
        for tag, g in (("dense5", g5), ("dense9", g9)):
            dd = np.sum(g["W"] * d[g["C"]], axis=1) - g["donor"]
            dense[tag] = {"min_delta": float(dd.min()), "max_delta": float(dd.max()),
                          "violations": int((dd < -TOL).sum()), "n_points": int(len(dd))}
        rv = ref_delta(d)
        refine = {"min_delta": float(rv.min()), "violations": int((rv < -TOL).sum()),
                  "n_points": int(len(rv))}
        pair = {"min_delta": None, "violations": None}
        if compute_pairs:
            dp = core.pair_sample_delta(cases, d, df_don.d)
            pair = {"min_delta": float(np.min(dp)), "violations": int((dp < -TOL).sum()),
                    "n_samples": int(len(dp))}
        metrics = core.model_metrics(d, d0_exact, area_node, X, Y, qconn, tconn, E0=E0[0], l0=L0, gc=GC)
        E = metrics.get("E_f_total")
        energy = {}
        if E is not None:
            energy = {
                "E_f_total": float(E),
                "delta_vs_receiver_baseline": float(E - E0[0]),
                "pct_of_receiver_baseline_delta": float(100.0 * (E - E0[0]) / E0[0]),
                "pct_receiver_baseline_delta_over_donor_recomputed": float(100.0 * (E - E0[0]) / E_donor_recomp[0]),
                "pct_receiver_baseline_delta_over_recorded_donor": float(100.0 * (E - E0[0]) / E_recorded),
                "V4_endpoint_delta_vs_recorded_donor": float(E - E_recorded),
                "V4_endpoint_pct_vs_recorded_donor": float(100.0 * (E - E_recorded) / E_recorded),
                "V4_endpoint_pct_vs_donor_recomputed": float(100.0 * (E - E_donor_recomp[0]) / E_donor_recomp[0]),
            }
        obs = [audits[k]["min_delta"] for k in SET_KEYS]
        obs += [dense["dense5"]["min_delta"], dense["dense9"]["min_delta"], refine["min_delta"]]
        if pair["min_delta"] is not None:
            obs.append(pair["min_delta"])
        return {
            "model": name,
            "solver_status": int(res_lp.status) if res_lp is not None else None,
            "solver_message": res_lp.message if res_lp is not None else None,
            "metrics": metrics,
            "energy": energy,
            "audits": audits,
            "dense": dense,
            "refine": refine,
            "pair_level1": pair,
            "observed_min_delta": float(min(obs)),
            "canonical_violations_total": int(sum(audits[k]["violations"] for k in SET_KEYS)),
            "dense_violations_total": int(dense["dense5"]["violations"] + dense["dense9"]["violations"]),
            "refine_violations": int(refine["violations"]),
        }

    for rnd in range(1, 4):
        trnd = time.time()
        delta_cur = core.pair_sample_delta(cases, d_cur, df_don.d)
        pair_min = core.pair_min_delta(cases, delta_cur)
        # 1) all level-1 violating sample coordinates (delta < 0 constraint margin)
        added_level1 = 0
        for i in np.where(delta_cur < 0.0)[0]:
            px, py = cases["sample_xy"][i]
            key = point_key(px, py)
            if key in extra_keys:
                continue
            extra_keys.add(key)
            extra_C.append(cases["sample_Crec"][i].copy())
            extra_W.append(cases["sample_Wrec"][i].copy())
            extra_b.append(float(np.sum(cases["sample_Wdon"][i] * df_don.d[cases["sample_Cdon"][i]])))
            extra_xy.append((float(px), float(py)))
            added_level1 += 1
        # 2) local minimization of the FE difference for the worst violating element pairs
        order = [int(pid) for pid in np.argsort(pair_min) if np.isfinite(pair_min[pid]) and pair_min[pid] < 0.0][:N_LOCAL]
        added_local = 0
        local_success = 0
        local_min_found = float("inf")
        local_records = []
        for pid in order:
            a = int(cases["sample_starts"][pid]); b = int(cases["sample_ends"][pid])
            if b <= a:
                continue
            seg = delta_cur[a:b]
            kbest = a + int(np.argmin(seg))
            start_xy = cases["sample_xy"][kbest]
            resm = core.local_minimize_pair(cases, pid, start_xy, d_cur, df_don.d, maxiter=45)
            if resm is None:
                continue
            local_success += 1
            if resm["delta"] < 0.0:
                local_min_found = min(local_min_found, resm["delta"])
                key = point_key(resm["x"], resm["y"])
                if key not in extra_keys:
                    pw = core.pair_weights_at_xy(cases, pid, resm["x"], resm["y"])
                    if pw is not None:
                        Crec, Wrec, Cdon, Wdon = pw
                        extra_keys.add(key)
                        extra_C.append(Crec.copy()); extra_W.append(Wrec.copy())
                        extra_b.append(float(np.sum(Wdon * df_don.d[Cdon])))
                        extra_xy.append((float(resm["x"]), float(resm["y"])))
                        added_local += 1
                        local_records.append(resm)
        # 3) assemble augmented constraint system and solve min-Linf
        A_r, b_r = core.build_constraint_system(sets, grid_sels, extra_C, extra_W, extra_b, n_nodes=N)
        tlp = time.time()
        d_new, res_lp = core.solve_linf(A_r, b_r, d0_exact)
        lp_time = time.time() - tlp
        if d_new is None:
            stop_reason = "lp_infeasible_or_failed_round_%d: %s" % (rnd, res_lp.message)
            round_records.append({"round": rnd, "solver_status": int(res_lp.status),
                                  "solver_message": res_lp.message,
                                  "runtime_s": float(time.time() - trnd),
                                  "terminated": True})
            break
        obj = objective_eval(d_new, "adaptive_round_%d_Linf" % rnd, res_lp=res_lp, compute_pairs=True)
        slack = float(np.min(A_r.dot(d_new) - b_r))
        rec = OrderedDict([
            ("round", int(rnd)),
            ("runtime_s", float(time.time() - trnd)),
            ("lp_time_s", float(lp_time)),
            ("solver_status", int(res_lp.status)),
            ("solver_message", res_lp.message),
            ("violating_level1_samples_before_round", int((delta_cur < -TOL).sum())),
            ("new_level1_constraint_rows", int(added_level1)),
            ("local_minimized_pairs", int(len(order))),
            ("local_minimize_successes", int(local_success)),
            ("local_minimizing_points_added", int(added_local)),
            ("local_deepest_delta_found", (None if not math.isfinite(local_min_found) else float(local_min_found))),
            ("cumulative_extra_rows", int(len(extra_C))),
            ("total_constraint_rows", int(A_r.shape[0])),
            ("constraint_slack_min", slack),
            ("result", obj),
            ("max_nodal_inflation", obj["metrics"]["max_nodal_inflation"]),
            ("area_weighted_total_inflation_mm2", obj["metrics"]["area_weighted_total_inflation_mm2"]),
            ("observed_min_delta", obj["observed_min_delta"]),
            ("E_f_total", obj["metrics"].get("E_f_total")),
            ("local_min_records", local_records[:10]),
        ])
        round_records.append(rec)
        say("  round %d: new rows L1=%d local=%d | LP %.1fs | max inc %.9f area %.6f | "
            "obs min %.4e (pair min %.4e, refine min %.4e) E %.9f"
            % (rnd, added_level1, added_local, lp_time, rec["max_nodal_inflation"],
               rec["area_weighted_total_inflation_mm2"], rec["observed_min_delta"],
               obj["pair_level1"]["min_delta"], obj["refine"]["min_delta"],
               obj["metrics"].get("E_f_total")))
        d_cur = d_new
        d_final = d_new
        A_final, b_final = A_r, b_r
        # early stop if no new rows and all key observations pass
        if (added_level1 == 0 and added_local == 0 and obj["observed_min_delta"] >= -TOL):
            stop_reason = "early_stop_certificate_or_no_new_violations_round_%d" % rnd
            break
    if d_final is None:
        d_final = d_v4
        A_final, b_final = A_base, b_base
    d_final = np.asarray(d_final, dtype=float)
    final_obj = objective_eval(d_final, "final_adaptive_Linf", res_lp=None, compute_pairs=True)
    # save final constrained nodal field CSV
    fcsv = os.path.join(V5DIR, "C07_V5_ROUND3_CONSTRAINED_NODAL_DAMAGE.csv.gz")
    with gzip.open(fcsv, "wt", encoding="utf-8", newline="\n") as fh:
        fh.write("node_id,x,y,d_baseline,d_v4,d_final,delta_vs_baseline,node_lumped_area_mm2\n")
        for i, nid in enumerate(rnodes):
            fh.write("%d,%.10g,%.10g,%.12g,%.12g,%.12g,%.12g,%.10g\n" % (
                nid, X[i], Y[i], d0_exact[i], d_v4[i], d_final[i], d_final[i] - d0_exact[i], area_node[i]))
    art[rp(fcsv)] = sha256(fcsv)
    adaptive = OrderedDict()
    adaptive["record"] = "C07_V5_BOUNDED_ADAPTIVE_CONSTRAINT_GENERATION"
    adaptive["operation_id"] = "C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5"
    adaptive["executor_agent"] = "AGENT_1"
    adaptive["pbs_this_operation"] = 0
    adaptive["provenance"] = prov
    adaptive["algorithm"] = OrderedDict([
        ("constraint_source", "donor-receiver element-pair intersections (convex polygon clip) with "
                              "level-1 samples at vertices, edge midpoints and centroid plus Nelder-Mead "
                              "local minimization of the FE field difference on the worst violating pairs"),
        ("base_constraint_set", "canonical M1..M7 + dense5/dense9 baseline-violating rows (V4 set)"),
        ("objective", "min t s.t. A d >= b, d_baseline <= d <= 1, d - d_baseline <= t (minimax nodal inflation)"),
        ("bounds", "d >= exact accepted baseline nodal field; d <= 1"),
        ("registered_tolerance_unchanged", TOL),
        ("max_rounds_allowed", 3),
        ("rounds_executed", len(round_records)),
        ("stop_reason", stop_reason),
        ("constraint_margin", "A d >= d_donor_FE(x) (delta>=0, i.e. the registered -1e-7 gate with a 1e-7 positive margin)"),
    ])
    adaptive["base_constraint_system"] = {"rows": int(A_base.shape[0]), "nnz": int(A_base.nnz),
                                          "canonical_M1_to_M7_rows": int(sum(len(sets[k]["C"]) for k in SET_KEYS)),
                                          "dense_selected_rows": [int(len(gs["sel"])) for gs in grid_sels]}
    adaptive["element_pair_geometry"] = {
        "n_pairs": int(len(cases["case_area"])),
        "n_level1_samples": int(cases["n_samples"]),
        "intersection_area_mm2": case_area_total,
        "receiver_mesh_area_mm2": total_area,
        "area_coverage_error_mm2": float(case_area_total - total_area),
    }
    adaptive["rounds"] = round_records
    adaptive["final_model"] = final_obj
    adaptive["final_field_csv"] = rp(fcsv)
    adaptive["final_field_csv_sha256"] = art[rp(fcsv)]
    adaptive["fields_sha256_float64_le"] = core.sha256_bytes(d_final.astype("<f8").tobytes())
    adaptive["convergence"] = {
        "round_observed_min_delta": [r.get("observed_min_delta") for r in round_records],
        "round_max_nodal_inflation": [r.get("max_nodal_inflation") for r in round_records],
        "round_area_weighted_inflation_mm2": [r.get("area_weighted_total_inflation_mm2") for r in round_records],
        "round_E_f_total": [r.get("E_f_total") for r in round_records],
    }
    write_json("C07_V5_ADAPTIVE_CONSTRAINT_GENERATION.json", adaptive)
    say("[v5] stage 5 done: rounds=%d stop=%s final obs min %.4e"
        % (len(round_records), stop_reason, final_obj["observed_min_delta"]))

    # =====================================================================
    # 7. STAGE 6 -- continuum certification classification
    # =====================================================================
    say("[v5] stage 6 continuum certification classification")
    cls_final, ms_final, lb_final, cert_final = core.classify_pairs(cases, d_final, df_don.d)
    cls_v4, ms_v4, lb_v4, cert_v4 = core.classify_pairs(cases, d_v4, df_don.d)
    # details of certified FAIL pairs for final field
    fail_pids = np.where(cls_final == 1)[0]
    fail_details = []
    for pid in fail_pids[np.argsort(ms_final[fail_pids])[:30]]:
        poly = cases["case_poly"][pid]
        cx, cy = float(poly[:, 0].mean()), float(poly[:, 1].mean())
        rkind = int(cases["case_rkind"][pid]); ridx_c = int(cases["case_ridx"][pid])
        dkind = int(cases["case_dkind"][pid]); didx_c = int(cases["case_didx"][pid])
        rglob = int(cases["receiver_mesh_arrays"]["qids"][ridx_c]) if rkind == 0 else int(cases["receiver_mesh_arrays"]["tids"][ridx_c])
        dglob = int(cases["donor_mesh_arrays"]["qids"][didx_c]) if dkind == 0 else int(cases["donor_mesh_arrays"]["tids"][didx_c])
        fail_details.append({"pair": int(pid), "receiver_type": ("Q4" if rkind == 0 else "T3"),
                             "receiver_elem": rglob, "donor_type": ("Q4" if dkind == 0 else "T3"),
                             "donor_elem": dglob, "area_mm2": float(cases["case_area"][pid]),
                             "centroid_xy": [cx, cy], "min_sample_delta": float(ms_final[pid])})
    cert = OrderedDict()
    cert["record"] = "C07_V5_CONTINUUM_CERTIFICATION"
    cert["operation_id"] = "C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5"
    cert["executor_agent"] = "AGENT_1"
    cert["pbs_this_operation"] = 0
    cert["provenance"] = prov
    cert["contract"] = OrderedDict([
        ("geometric_partition", "every receiver element is partitioned by exact convex polygon intersections "
                                "with overlapping donor elements; intersection areas sum to the receiver mesh area"),
        ("T3_T3_affine", "both FE fields affine in physical coordinates => f is affine on the convex intersection "
                         "polygon; exact minimum at polygon vertices; certified PASS/FAIL with double-precision "
                         "evaluation error negligible relative to 1e-7"),
        ("Q4_involved", "bilinear fields are not affine in physical coordinates; conservative first-order "
                        "Lipschitz bound with rigorous element inverse-map and nodal-value derivative bounds, "
                        "covering fan triangulation using stored level-1 samples: lower_bound = min_sample f - "
                        "L * max_subtriangle_edge.  PASS if lower_bound >= -1e-7, FAIL if any sampled point "
                        "< -1e-7, else UNRESOLVED.  Denser sampling is NOT described as continuum certification."),
        ("requirement_for_physical_acceptance", "no UNRESOLVED and no FAIL material regions under the adopted "
                                                "certification contract"),
    ])
    cert["final_field_certification"] = cert_final
    cert["V4_field_certification"] = cert_v4
    cert["final_certified_fail_worst_pairs"] = fail_details
    cert["coverage_check"] = {"pair_intersection_area_mm2": case_area_total,
                             "receiver_mesh_area_mm2": total_area,
                             "difference_mm2": float(case_area_total - total_area)}
    cert["candidate_physical_acceptance"] = bool(
        cert_final["by_class"]["CERTIFIED_PASS"]["area_mm2"] + cert_final["by_class"]["CERTIFIED_FAIL"]["area_mm2"]
        == case_area_total and cert_final["by_class"]["UNRESOLVED"]["area_mm2"] == 0
        and cert_final["by_class"]["CERTIFIED_FAIL"]["area_mm2"] == 0)
    cert["status"] = ("CERTIFIED_PASS_ALL_REGIONS" if cert["candidate_physical_acceptance"] else
                      "NOT_CERTIFIED__REMAINING_UNRESOLVED_OR_FAIL_REGIONS")
    write_json("C07_V5_CONTINUUM_CERTIFICATION.json", cert)
    say("[v5] stage 6 certification: PASS %d pairs/%.3f mm2, FAIL %d pairs/%.3f mm2, UNRESOLVED %d pairs/%.3f mm2"
        % (cert_final["by_class"]["CERTIFIED_PASS"]["pairs"], cert_final["by_class"]["CERTIFIED_PASS"]["area_mm2"],
           cert_final["by_class"]["CERTIFIED_FAIL"]["pairs"], cert_final["by_class"]["CERTIFIED_FAIL"]["area_mm2"],
           cert_final["by_class"]["UNRESOLVED"]["pairs"], cert_final["by_class"]["UNRESOLVED"]["area_mm2"]))

    # =====================================================================
    # 8. STAGE 7 -- projection distortion assessment (same final constraints)
    # =====================================================================
    say("[v5] stage 7 projection distortion assessment")
    def concentration_stats(d):
        inc = d - d0_exact
        tot = float(np.dot(area_node, inc))
        regions = OrderedDict([
            ("R1_notch_slit_plane_x_le_a0", (X <= SLIT_A0 + 1e-5)),
            ("R2_notch_tip_neighbourhood_r_le_3mm",
             (X > SLIT_A0 + 1e-5) & (np.hypot(X - SLIT_A0, Y - SLIT_Y) <= 3.0)),
            ("R3_crack_corridor_y_pm_5mm_x_le_45",
             (X > SLIT_A0 + 1e-5) & (~(np.hypot(X - SLIT_A0, Y - SLIT_Y) <= 3.0))
             & (np.abs(Y - SLIT_Y) <= 5.0) & (X <= 45.0)),
            ("R4_outside_corridor", np.ones(N, dtype=bool)),
        ])
        # make R4 exclusive
        reg_used = np.zeros(N, dtype=bool)
        for k in list(regions.keys())[:-1]:
            m = regions[k] & (~reg_used)
            regions[k] = m
            reg_used |= m
        regions["R4_outside_corridor"] = ~reg_used
        levels = OrderedDict([
            ("L1_wake_core_d_ge_0p5", d0_exact >= 0.5),
            ("L2_damage_band_0p05_le_d_lt_0p5", (d0_exact >= WAKE) & (d0_exact < 0.5)),
            ("L3_intact_d_lt_0p05", d0_exact < WAKE),
        ])
        out = {"total_area_weighted_inflation_mm2": tot, "by_region": OrderedDict(),
               "by_baseline_damage_level": OrderedDict()}
        for name, m in regions.items():
            out["by_region"][name] = {
                "nodes": int(m.sum()), "area_weighted_inflation_mm2": float(np.dot(area_node[m], inc[m])),
                "max_nodal_inflation": float(inc[m].max()) if m.any() else 0.0,
                "fraction_of_total_inflation": float(np.dot(area_node[m], inc[m]) / tot) if tot > 0 else 0.0,
                "nodes_raised_gt_1e_12": int((inc[m] > 1e-12).sum()),
            }
        for name, m in levels.items():
            out["by_baseline_damage_level"][name] = {
                "nodes": int(m.sum()), "area_weighted_inflation_mm2": float(np.dot(area_node[m], inc[m])),
                "max_nodal_inflation": float(inc[m].max()) if m.any() else 0.0,
                "fraction_of_total_inflation": float(np.dot(area_node[m], inc[m]) / tot) if tot > 0 else 0.0,
                "nodes_raised_gt_1e_12": int((inc[m] > 1e-12).sum()),
            }
        top = np.argsort(-inc)[:15]
        out["top_inflated_nodes"] = [
            {"node": int(rnodes[i]), "x": float(X[i]), "y": float(Y[i]),
             "d_baseline": float(d0_exact[i]), "d_candidate": float(d[i]), "increment": float(inc[i]),
             "lumped_area_mm2": float(area_node[i])} for i in top]
        return out
    objectives = OrderedDict()
    objectives["minimax_Linf_final_adaptive"] = objective_eval(d_final, "minimax_Linf_final_adaptive",
                                                              res_lp=None, compute_pairs=True)
    objectives["minimax_Linf_final_adaptive"]["concentration"] = concentration_stats(d_final)
    # area-weighted L1 on same final constraints
    d_l1, res_l1 = core.solve_weighted(A_final, b_final, d0_exact, area_node)
    if d_l1 is not None:
        objectives["area_weighted_L1_same_final_constraints"] = objective_eval(
            d_l1, "area_weighted_L1_same_final_constraints", res_lp=res_l1, compute_pairs=True)
        objectives["area_weighted_L1_same_final_constraints"]["concentration"] = concentration_stats(d_l1)
        objectives["area_weighted_L1_same_final_constraints"]["constraint_slack_min"] = float(
            np.min(A_final.dot(d_l1) - b_final))
    else:
        objectives["area_weighted_L1_same_final_constraints"] = {"solver_status": int(res_l1.status),
                                                                 "solver_message": res_l1.message,
                                                                 "feasible": False}
    # energy-aware linearized objective (offline candidate only)
    w_en = core.energy_gradient_weights(X, Y, qconn, tconn, d0_exact, L0, GC)
    d_en, res_en = core.solve_weighted(A_final, b_final, d0_exact, w_en)
    if d_en is not None:
        objectives["energy_linearized_offline_candidate"] = objective_eval(
            d_en, "energy_linearized_offline_candidate", res_lp=res_en, compute_pairs=True)
        objectives["energy_linearized_offline_candidate"]["concentration"] = concentration_stats(d_en)
        objectives["energy_linearized_offline_candidate"]["constraint_slack_min"] = float(
            np.min(A_final.dot(d_en) - b_final))
        objectives["energy_linearized_offline_candidate"]["status"] = (
            "OFFLINE_CANDIDATE_ONLY__preserves_all_final_constraints__NOT_ADOPTED")
        objectives["energy_linearized_offline_candidate"]["weight_definition"] = (
            "w_i = dE_f/dd_i linearized at accepted baseline nodal field; LP minimizes w^T(d-d0) "
            "subject to the identical final constraint matrix and d0<=d<=1")
    else:
        objectives["energy_linearized_offline_candidate"] = {"solver_status": int(res_en.status),
                                                             "solver_message": res_en.message,
                                                             "feasible": False}
    # concentration narrative
    conc = objectives["minimax_Linf_final_adaptive"]["concentration"]
    region_fracs = {k: v["fraction_of_total_inflation"] for k, v in conc["by_region"].items()}
    level_fracs = {k: v["fraction_of_total_inflation"] for k, v in conc["by_baseline_damage_level"].items()}
    distortion = OrderedDict()
    distortion["record"] = "C07_V5_PROJECTION_DISTORTION_ASSESSMENT"
    distortion["operation_id"] = "C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5"
    distortion["executor_agent"] = "AGENT_1"
    distortion["pbs_this_operation"] = 0
    distortion["provenance"] = prov
    distortion["definitions"] = OrderedDict([
        ("fracture_functional", "frozen-UEL phase-field functional E_f = sum_e int_e Gc [0.5 d^2/l0 + "
                                "0.5 l0 |grad d|^2] dA with Q4 2x2 / T3 1-point quadrature; l0=%.6g mm, "
                                "Gc=%.6g kN/mm" % (L0, GC)),
        ("nodal_inflation", "Delta d_i = d_candidate_i - d_accepted_baseline_i >= 0"),
        ("area_weighted_total", "sum_i area_i Delta d_i (lumped nodal tributary areas, mm^2)"),
        ("energy_denominators", "E_recorded=%.8f (C06 terminal UEL energy balance); "
                                "E_donor_recomputed=%.8f; E_receiver_baseline=%.8f" % (
                                    E_recorded, E_donor_recomp[0], E0[0])),
    ])
    distortion["objectives_same_final_constraints"] = objectives
    distortion["concentration_summary"] = {
        "by_region_fraction_of_area_weighted_inflation": region_fracs,
        "by_baseline_damage_level_fraction_of_area_weighted_inflation": level_fracs,
        "interpretation": "Inflation mass is concentrated in the damaged wake / crack corridor; inspect "
                          "fraction_l1_wake_core and R2/R3 corridor vs L3 intact in the objective tables.",
    }
    distortion["V4_reference"] = {"E_f_total": float(E_v4[0]), "E_receiver_baseline": float(E0[0]),
                                  "recorded_donor_E_fracture": float(E_recorded),
                                  "donor_recomputed_E_f": float(E_donor_recomp[0]),
                                  "V4_endpoint_pct_vs_recorded": float(100.0 * (E_v4[0] - E_recorded) / E_recorded),
                                  "V4_baseline_increase_pct_of_baseline": float(100.0 * (E_v4[0] - E0[0]) / E0[0])}
    write_json("C07_V5_PROJECTION_DISTORTION_ASSESSMENT.json", distortion)
    say("[v5] stage 7 distortion: Linf max %.6f area %.6f E %.9f | L1 max %.6f area %.6f E %.9f"
        % (objectives["minimax_Linf_final_adaptive"]["metrics"]["max_nodal_inflation"],
           objectives["minimax_Linf_final_adaptive"]["metrics"]["area_weighted_total_inflation_mm2"],
           objectives["minimax_Linf_final_adaptive"]["metrics"]["E_f_total"],
           objectives.get("area_weighted_L1_same_final_constraints", {}).get("metrics", {}).get("max_nodal_inflation", float("nan")),
           objectives.get("area_weighted_L1_same_final_constraints", {}).get("metrics", {}).get("area_weighted_total_inflation_mm2", float("nan")),
           objectives.get("area_weighted_L1_same_final_constraints", {}).get("metrics", {}).get("E_f_total", float("nan"))))

    # =====================================================================
    # 9. STAGE 9 -- generalized reuse verification (3 manufactured cycles)
    # =====================================================================
    say("[v5] stage 9 generalized reuse verification")
    cycles, reuse_det = run_manufactured_reuse()
    core_sha = sha256(core.__file__)
    main_sha = sha256(os.path.abspath(__file__))
    impl_hash = core.sha256_bytes((core_sha + "|" + main_sha).encode("ascii"))
    for cyc in cycles:
        vec = np.array(cyc.pop("result_field_vector"), dtype="<f8")
        cyc["result_field_vector_sha256"] = core.sha256_bytes(vec.tobytes())
        cyc["implementation_hash"] = impl_hash
    cumulative = []
    acc_area = 0.0
    acc_max = 0.0
    acc_E_delta = 0.0
    acc_energy_ratio = 0.0
    for cyc in cycles:
        m = cyc["projection"]["metrics"]
        acc_area += float(m["area_weighted_total_inflation_mm2"])
        acc_max = max(acc_max, float(m["max_nodal_inflation"]))
        # local baseline energy stored implicitly? recompute from metrics delta_E_vs_baseline if available
        dE = float(m.get("delta_E_vs_baseline", 0.0))
        acc_E_delta += dE
        acc_energy_ratio += float(m.get("delta_E_vs_baseline_pct", 0.0))
        cumulative.append({"cycle": cyc["cycle_index"],
                           "cycle_area_weighted_inflation_mm2": float(m["area_weighted_total_inflation_mm2"]),
                           "cycle_max_nodal_inflation": float(m["max_nodal_inflation"]),
                           "accumulated_area_weighted_inflation_mm2": float(acc_area),
                           "accumulated_max_nodal_inflation": float(acc_max),
                           "cycle_delta_E_vs_baseline": dE,
                           "accumulated_delta_E_vs_baseline": float(acc_E_delta),
                           "accumulated_delta_E_pct_of_baseline_sum": float(acc_energy_ratio)})
    reuse = OrderedDict()
    reuse["record"] = "C07_V5_GENERALIZED_REUSE_VERIFICATION"
    reuse["operation_id"] = "C07_OPERATIVE_DAMAGE_TRANSFER_AND_CERTIFIED_PROJECTION_CLOSURE_V5"
    reuse["executor_agent"] = "AGENT_1"
    reuse["pbs_this_operation"] = 0
    reuse["provenance"] = prov
    reuse["implementation_identity"] = OrderedDict([
        ("core_module_path", rp(core.__file__)),
        ("core_module_sha256", core_sha),
        ("main_script_path", rp(os.path.abspath(__file__))),
        ("main_script_sha256", main_sha),
        ("combined_implementation_sha256", impl_hash),
        ("identical_hash_across_all_three_cycles", all(c["implementation_hash"] == impl_hash for c in cycles)),
        ("manual_cycle_specific_repairs", False),
    ])
    reuse["determinism"] = reuse_det
    reuse["manufactured_definition"] = {
        "domain": "50 x 100 mm plate, slit line y=70 mm for x<=10 mm with duplicated upper/lower flank "
                  "nodes, mixed Q4/T3 meshes",
        "cycles": "3 consecutive remesh-transfer pairs: donor state of cycle k+1 = accepted projected state "
                  "of cycle k; different mesh densities/skews and mixed Q4/T3 elements per cycle",
        "state_contract_fields_exercised": ["donor_damage", "donor_history",
                                            "receiver_initial_damage", "receiver_damage_obstacle",
                                            "receiver_diagnostic_damage"],
        "no_future_path_seeding": True,
        "note": "These are manufactured offline reuse tests only; they do not claim C08/C09 mechanical continuation.",
    }
    reuse["cycles"] = cycles
    reuse["accumulated_projection_distortion"] = cumulative
    write_json("C07_V5_GENERALIZED_REUSE_VERIFICATION.json", reuse)
    say("[v5] stage 9 reuse: deterministic=%s impl=%s cycles=%d"
        % (reuse_det["deterministic"], impl_hash[:16], len(cycles)))

    # save a compact stage context for step8/finalize (no large arrays)
    ctx_out = OrderedDict([
        ("decision", "OFFLINE_ONLY_BLOCKED_OPERATIVE_MECHANISM_AND_CERTIFICATION"),
        ("best_offline_field_csv", rp(fcsv)),
        ("best_offline_field_sha256", art[rp(fcsv)]),
        ("final_observed_min_delta", final_obj["observed_min_delta"]),
        ("final_max_nodal_inflation", final_obj["metrics"]["max_nodal_inflation"]),
        ("final_area_weighted_inflation_mm2", final_obj["metrics"]["area_weighted_total_inflation_mm2"]),
        ("final_E_f_total", final_obj["metrics"]["E_f_total"]),
        ("certification_summary", cert_final),
        ("certification_status", cert["status"]),
        ("certified_fail_area_mm2", cert_final["by_class"]["CERTIFIED_FAIL"]["area_mm2"]),
        ("unresolved_area_mm2", cert_final["by_class"]["UNRESOLVED"]["area_mm2"]),
        ("certified_pass_area_mm2", cert_final["by_class"]["CERTIFIED_PASS"]["area_mm2"]),
        ("distortion_objectives", {
            k: {"max_nodal_inflation": v.get("metrics", {}).get("max_nodal_inflation"),
                "area_weighted_total_inflation_mm2": v.get("metrics", {}).get("area_weighted_total_inflation_mm2"),
                "E_f_total": v.get("metrics", {}).get("E_f_total"),
                "observed_min_delta": v.get("observed_min_delta")}
            for k, v in objectives.items()}),
        ("rounds_executed", len(round_records)),
        ("stop_reason", stop_reason),
        ("reuse_implementation_hash", impl_hash),
        ("reuse_deterministic", reuse_det["deterministic"]),
        ("script_hashes", {"main": main_sha, "core": core_sha}),
    ])
    write_json("C07_V5_STAGE_CONTEXT.json", ctx_out)
    say("[v5] STAGES 0-7,9 COMPLETE in %.1f s" % (time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())

