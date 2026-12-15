# -*- coding: utf-8 -*-
"""Agent 1 / Method C Case 3 -- operation
C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4.

Offline only: 0 PBS, no SSH, no Abaqus/solver execution, no datacheck, no
production-script edit, no commit.  The immutable C07 deck (68489522...), its
C07 PHYS mesh (0BE1B66C...), the frozen UEL (CE8D5EDC...) and the v3
triangle-corrected candidate (C43DFCFB...) are read-only and never modified.

Outputs are written under results/validation/case3_orchestration/agent1_c07_v4/.

Method summary
--------------
1. The accepted C06->C07 transfer operator (orchestrator
   transfer_nodal_fields / transfer_gp_history, sha 18491F56...) is
   re-executed by the committed read-only reference implementation
   c07_current_transfer_and_hold_audit.instrumented_transfer.  Its output
   regenerates the immutable deck's 49 005-line *INITIAL CONDITIONS block
   byte-identically (proof of operator identity).
2. The complete canonical common-coordinate audit set M1..M8 is reconstructed
   (definitions identical to stage_l_full_scale.audit_common_point_transfer_
   irreversibility and audit_n1_res_1427007.common_point_no_healing_vs_donor,
   tolerance 1e-7 dimensionless).  The baseline interpolation is audited and
   localised.
3. A shape-function-consistent constrained obstacle projection of the receiver
   nodal damage field is solved as a linear programme:
       min  t   s.t.  A d >= b ,  d0 <= d <= 1 ,  d - d0 <= t 1
   where every row of A is the receiver Q4/T3 shape-function row at an audit
   point, d0 is the accepted baseline nodal damage, and b = d_donor(x_params)
   (i.e. the registered criterion  delta_d >= -1e-7  is enforced with the full
   1e-7 margin, delta_d >= 0, so no tolerance is relaxed).  Both the minimal
   maximum nodal inflation (L-infinity) and the minimal area-weighted total
   inflation (L1) projections are computed and compared.
4. Artificial damage inflation and the frozen-UEL phase-field fracture-energy
   functional change are quantified honestly.
5. A new PREPARED_ONLY candidate deck is generated from the immutable deck by
   regenerating the IC block with the projected nodal damage field and the
   resolved triangle-16256 history value (84.18313980102539 MPa).  No datacheck
   or solve is submitted.
"""

import gzip
import hashlib
import json
import math
import os
import sys
import time
from collections import OrderedDict, defaultdict

import numpy as np
from scipy import sparse
from scipy.optimize import linprog

HERE = os.path.dirname(os.path.abspath(__file__))
V4DIR = os.path.normpath(os.path.join(HERE, ".."))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
V3DIR = os.path.join(REPO, "results", "validation", "case3_orchestration", "agent1_c07")
V3VER = os.path.join(V3DIR, "verification")
PREP = os.path.join(REPO, "models", "pandey_kumar_mode1", "325_c22_restart_investigation", "prospective_prep")
SCRATCH = os.environ.get(
    "C07_V4_CACHE",
    r"C:\Users\pruth\AppData\Local\Temp\commandcode\D--Master-thesis-Adaptive-remeshing\4fd1eb51-a603-4be2-b0a2-6ab409f37b4b\scratchpad",
)

sys.path.insert(0, V3VER)
import c07_current_transfer_and_hold_audit as prev  # noqa: E402  (committed read-only reference)

DECK_C07 = prev.DECK_C07
PHYS_C07 = prev.PHYS_C07
DECK_C06 = prev.DECK_C06
UEL = prev.UEL
ORCH = prev.ORCH

DONOR_STATE = os.environ.get(
    "C07_DONOR_STATE",
    r"C:\Users\pruth\AppData\Local\Temp\commandcode\D--Master-thesis-Adaptive-remeshing\4fd1eb51-a603-4be2-b0a2-6ab409f37b4b\scratchpad\C06_terminal_state.json",
)

EXPECTED = {
    "donor_state_sha256": "F89A7FA1DFC25F9387017617FCD6EDD02495E08B086044D26F9A499A3FF67FBE",
    "receiver_deck_sha256": "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366",
    "receiver_phys_sha256": "0BE1B66C77EA92E0A6707DA0BF8880A5F3F01F88069893051032781105ADD64F",
    "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
    "orchestrator_290_sha256": "18491F569BEC8DCB488816622FBB6886666533548DE06A2A4A957C2F6F414DC1",
    "v3_corrected_candidate_sha256": "C43DFCFBB3C6BAA05F5F029321DFC7678EBDBD55CDAA0499A6276E1F2DF31535",
    "v3_canonical_definitions_sha256": "888B99A31B73C73FE360C789D7CE3011FD5BC0E743F667CA65B5BD01147260FD",
    "v3_common_coordinate_audit_sha256": "4E69F907B7AC61B06AE95265A4DB6FFEEBF8360B59D291E112348E0AAE17AC92",
    "v3_gp_history_decomposition_sha256": "7592B4EDFA090E8F1E00814610AFEC23A09C660200A06A093015ED268ABB2799",
    "v3_triangle_16256_audit_sha256": "2CDE3F0FF56D977F4D9BBE297B255FE770D3C22383CA2DBDD656024D2BE367D8",
    "v3_hold_observables_sha256": "372A37C5729AA9BFDAF02BFC821DF04C4C352F1635912D3DB92A3D6C382D4C20",
    "v3_verdict_record_sha256": "FFFD0AFA2213495FB4B464CE68B374770CF132D71314EAFAE500FEFA20C419AD",
}

TOL = 1.0e-7           # registered dimensionless common-point no-healing tolerance
TOL_HIST = 1.0e-12     # registered dimensional intra-job history monotonicity tolerance (MPa)
WAKE = 0.05            # registered wake_interior_samples threshold
K_RES = 1.0e-7
SLIT_Y = 70.0
SLIT_A0 = 10.0
L0 = 0.001              # placeholder (overwritten from deck UEL property)
GC = 0.001              # placeholder
GP4 = [(-1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0)), (1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0)),
       (1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0)), (-1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0))]
SUB3 = (-0.6, 0.0, 0.6)
BARY4 = [(0.6, 0.2, 0.2), (0.2, 0.6, 0.2), (0.2, 0.2, 0.6), (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)]

T16256_H_CORRECTED = 84.18313980102539   # v3 authenticated donor-quad-11937 GP mean


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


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


# ---------------------------------------------------------------------------
# geometry: fast FE evaluator (weights + containment), same semantics as the
# registered _eval_fe_field_at_points (1 mm bins, bbox margin, Q4 |xi|,|eta|<=1+1e-5,
# T3 min lambda >= -1e-6, first containing element in candidate order).
# ---------------------------------------------------------------------------
class GeoField(object):
    def __init__(self, X, Y, qconn, tconn, bin_size=1.0):
        self.X, self.Y = X, Y
        self.qconn, self.tconn = qconn, tconn
        self.nq, self.nt = len(qconn), len(tconn)
        self.bin = bin_size
        qx = X[qconn]
        qy = Y[qconn]
        tx = X[tconn]
        ty = Y[tconn]
        self.qxmin, self.qxmax = qx.min(axis=1), qx.max(axis=1)
        self.qymin, self.qymax = qy.min(axis=1), qy.max(axis=1)
        self.qcx, self.qcy = qx.mean(axis=1), qy.mean(axis=1)
        self.txmin, self.txmax = tx.min(axis=1), tx.max(axis=1)
        self.tymin, self.tymax = ty.min(axis=1), ty.max(axis=1)
        self.tcx, self.tcy = tx.mean(axis=1), ty.mean(axis=1)
        bins = defaultdict(list)
        bs = bin_size
        for i in range(self.nq):
            for ix in range(int(math.floor(self.qxmin[i] / bs)), int(math.floor(self.qxmax[i] / bs)) + 1):
                for iy in range(int(math.floor(self.qymin[i] / bs)), int(math.floor(self.qymax[i] / bs)) + 1):
                    bins[(ix, iy)].append(i)
        for j in range(self.nt):
            i = self.nq + j
            for ix in range(int(math.floor(self.txmin[j] / bs)), int(math.floor(self.txmax[j] / bs)) + 1):
                for iy in range(int(math.floor(self.tymin[j] / bs)), int(math.floor(self.tymax[j] / bs)) + 1):
                    bins[(ix, iy)].append(i)
        self.bins = bins

    def eval_points(self, px, py, margin=1e-6):
        px = np.asarray(px, dtype=float)
        py = np.asarray(py, dtype=float)
        n = len(px)
        bs = self.bin
        prim = np.full(n, -1, dtype=np.int64)
        alt = [[] for _ in range(n)]
        bx = np.floor(px / bs).astype(int)
        by = np.floor(py / bs).astype(int)
        for k in range(n):
            cands = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    cands.extend(self.bins.get((int(bx[k]) + dx, int(by[k]) + dy), ()))
            if not cands:
                continue
            x = px[k]
            y = py[k]
            good = []
            for i in cands:
                if i < self.nq:
                    if (x < self.qxmin[i] - margin or x > self.qxmax[i] + margin
                            or y < self.qymin[i] - margin or y > self.qymax[i] + margin):
                        continue
                    d2 = (x - self.qcx[i]) ** 2 + (y - self.qcy[i]) ** 2
                else:
                    j = i - self.nq
                    if (x < self.txmin[j] - margin or x > self.txmax[j] + margin
                            or y < self.tymin[j] - margin or y > self.tymax[j] + margin):
                        continue
                    d2 = (x - self.tcx[j]) ** 2 + (y - self.tcy[j]) ** 2
                good.append((d2, i))
            if not good:
                continue
            good.sort()
            prim[k] = good[0][1]
            alt[k] = [i for _, i in good[1:]]

        def test(eids, ks):
            out_w = np.zeros((len(ks), 4))
            out_in = np.zeros(len(ks), dtype=bool)
            qmask = eids < self.nq
            qi = np.where(qmask)[0]
            if len(qi):
                es = eids[qi]
                c = self.qconn[es]
                x0, y0 = self.X[c[:, 0]], self.Y[c[:, 0]]
                x1, y1 = self.X[c[:, 1]], self.Y[c[:, 1]]
                x2, y2 = self.X[c[:, 2]], self.Y[c[:, 2]]
                x3, y3 = self.X[c[:, 3]], self.Y[c[:, 3]]
                ex = px[ks[qi]]
                ey = py[ks[qi]]
                xi = np.zeros(len(qi))
                eta = np.zeros(len(qi))
                for _ in range(25):
                    a = 0.25 * (1 - xi) * (1 - eta)
                    b = 0.25 * (1 + xi) * (1 - eta)
                    c_ = 0.25 * (1 + xi) * (1 + eta)
                    e = 0.25 * (1 - xi) * (1 + eta)
                    rx = a * x0 + b * x1 + c_ * x2 + e * x3 - ex
                    ry = a * y0 + b * y1 + c_ * y2 + e * y3 - ey
                    if np.max(np.abs(rx)) < 1e-12 and np.max(np.abs(ry)) < 1e-12:
                        break
                    d0_ = -0.25 * (1 - eta)
                    d1_ = 0.25 * (1 - eta)
                    d2_ = 0.25 * (1 + eta)
                    d3_ = -0.25 * (1 + eta)
                    e0_ = -0.25 * (1 - xi)
                    e1_ = -0.25 * (1 + xi)
                    e2_ = 0.25 * (1 + xi)
                    e3_ = 0.25 * (1 - xi)
                    j00 = d0_ * x0 + d1_ * x1 + d2_ * x2 + d3_ * x3
                    j01 = e0_ * x0 + e1_ * x1 + e2_ * x2 + e3_ * x3
                    j10 = d0_ * y0 + d1_ * y1 + d2_ * y2 + d3_ * y3
                    j11 = e0_ * y0 + e1_ * y1 + e2_ * y2 + e3_ * y3
                    det = j00 * j11 - j01 * j10
                    det = np.where(np.abs(det) < 1e-18, 1e-18, det)
                    xi -= (j11 * rx - j01 * ry) / det
                    eta -= (-j10 * rx + j00 * ry) / det
                inside = (np.abs(xi) <= 1.0 + 1e-5) & (np.abs(eta) <= 1.0 + 1e-5)
                w = np.stack([0.25 * (1 - xi) * (1 - eta), 0.25 * (1 + xi) * (1 - eta),
                              0.25 * (1 + xi) * (1 + eta), 0.25 * (1 - xi) * (1 + eta)], axis=1)
                out_w[qi] = w
                out_in[qi] = inside
            ti = np.where(~qmask)[0]
            if len(ti):
                es = eids[ti] - self.nq
                c = self.tconn[es]
                x0, y0 = self.X[c[:, 0]], self.Y[c[:, 0]]
                x1, y1 = self.X[c[:, 1]], self.Y[c[:, 1]]
                x2, y2 = self.X[c[:, 2]], self.Y[c[:, 2]]
                ex = px[ks[ti]]
                ey = py[ks[ti]]
                det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
                det = np.where(np.abs(det) < 1e-18, 1e-18, det)
                l1 = ((ex - x0) * (y2 - y0) - (x2 - x0) * (ey - y0)) / det
                l2 = ((x1 - x0) * (ey - y0) - (ex - x0) * (y1 - y0)) / det
                l0_ = 1.0 - l1 - l2
                inside = (np.minimum(np.minimum(l0_, l1), l2) >= -1e-6)
                out_w[ti, 0] = l0_
                out_w[ti, 1] = l1
                out_w[ti, 2] = l2
                out_in[ti] = inside
            return out_w, out_in

        idx_all = np.where(prim >= 0)[0]
        W = np.zeros((n, 4))
        inside = np.zeros(n, dtype=bool)
        eid = np.full(n, -1, dtype=np.int64)
        if len(idx_all):
            w, ins = test(prim[idx_all], idx_all)
            W[idx_all] = w
            inside[idx_all] = ins
            eid[idx_all] = prim[idx_all]
        bad = np.where((prim >= 0) & (~inside))[0]
        for k in bad:
            for i in alt[k]:
                w1, ins1 = test(np.array([i]), np.array([k]))
                if ins1[0]:
                    eid[k] = i
                    W[k] = w1[0]
                    inside[k] = True
                    break
        return eid, W, inside

    def weights_as_conn(self, eid, W):
        """Return (C (n,4) node indices, W4 weights) for evaluated points."""
        n = len(eid)
        C = np.zeros((n, 4), dtype=np.int64)
        W4 = np.zeros((n, 4))
        qm = eid < self.nq
        C[qm] = self.qconn[eid[qm]]
        W4[qm] = W[qm]
        tm = ~qm & (eid >= 0)
        C[tm, :3] = self.tconn[eid[tm] - self.nq]
        W4[tm, :3] = W[tm, :3]
        return C, W4


class Acc(object):
    """Audit accumulator (same semantics as v3, vectorised inputs)."""

    def __init__(self, name, tol=TOL):
        self.name = name
        self.tol = tol
        self.n = 0
        self.n_in = 0
        self.min = float("inf")
        self.max = -float("inf")
        self.sum = 0.0
        self.viol = 0
        self.worst = []
        self.by_geo = {}
        self.by_lvl = {}
        self.viol_weight = 0.0
        self.weight_sum = 0.0

    def add_many(self, delta, x, y, dref, w=None, tag=None, geo=None, lvl=None):
        n = len(delta)
        self.n += n
        ok = np.isfinite(delta)
        self.n_in += int(ok.sum())
        if w is None:
            w = np.zeros(n)
        if geo is None or lvl is None:
            geo_l = []
            lvl_l = []
            for k in range(n):
                gg, ll = region_of(x[k], y[k], dref[k])
                geo_l.append(gg)
                lvl_l.append(ll)
            geo = np.array(geo_l, dtype=object)
            lvl = np.array(lvl_l, dtype=object)
        for k in range(n):
            if not ok[k]:
                continue
            self.sum += delta[k]
            self.weight_sum += w[k]
            if delta[k] < self.min:
                self.min = float(delta[k])
            if delta[k] > self.max:
                self.max = float(delta[k])
            gg = geo[k]
            ll = lvl[k]
            g = self.by_geo.setdefault(gg, {"n": 0, "min": float("inf"), "viol": 0})
            l = self.by_lvl.setdefault(ll, {"n": 0, "min": float("inf"), "viol": 0})
            g["n"] += 1
            l["n"] += 1
            if delta[k] < g["min"]:
                g["min"] = float(delta[k])
            if delta[k] < l["min"]:
                l["min"] = float(delta[k])
            if delta[k] < -self.tol:
                self.viol += 1
                g["viol"] += 1
                l["viol"] += 1
                self.viol_weight += w[k]
                self.worst.append((float(delta[k]), float(x[k]), float(y[k]), float(dref[k]),
                                   gg, ll, (tag[k] if tag is not None else None)))

    def as_dict(self, worst_n=10):
        self.worst.sort(key=lambda r: r[0])
        return OrderedDict([
            ("definition", self.name),
            ("tolerance", self.tol),
            ("n_samples", self.n),
            ("n_in_domain", self.n_in),
            ("n_out_of_domain", self.n - self.n_in),
            ("min_delta", None if self.min == float("inf") else self.min),
            ("max_delta", None if self.max == -float("inf") else self.max),
            ("mean_delta", (self.sum / self.n_in) if self.n_in else None),
            ("violation_count_below_neg_tol", self.viol),
            ("max_healing_violation_mag", (max(0.0, -self.min) if self.min != float("inf") else 0.0)),
            ("worst_point", (None if not self.worst else OrderedDict([
                ("delta", self.worst[0][0]), ("x", self.worst[0][1]), ("y", self.worst[0][2]),
                ("d_receiver_stored_or_fe", self.worst[0][3]),
                ("geo_region", self.worst[0][4]), ("damage_level", self.worst[0][5]),
                ("tag", self.worst[0][6])]))),
            ("worst_points", [OrderedDict([
                ("delta", r[0]), ("x", r[1]), ("y", r[2]), ("d_receiver", r[3]),
                ("geo_region", r[4]), ("damage_level", r[5]), ("tag", r[6])])
                for r in self.worst[:worst_n]]),
            ("by_geometric_region", {k: {"n": v["n"], "min_delta": v["min"], "violations": v["viol"]}
                                     for k, v in sorted(self.by_geo.items())}),
            ("by_damage_level", {k: {"n": v["n"], "min_delta": v["min"], "violations": v["viol"]}
                                 for k, v in sorted(self.by_lvl.items())}),
            ("affected_area_mm2", self.viol_weight),
            ("sample_weight_sum_mm2", self.weight_sum),
            ("passes_gate", bool(self.min >= -self.tol) if self.n else False),
        ])


def region_of(x, y, dval):
    if x <= SLIT_A0 + 1e-5:
        geo = "R1_notch_slit_plane_x_le_a0"
    elif math.hypot(x - SLIT_A0, y - SLIT_Y) <= 3.0:
        geo = "R2_notch_tip_neighbourhood_r_le_3mm"
    elif abs(y - SLIT_Y) <= 5.0 and x <= 45.0:
        geo = "R3_crack_corridor_y_pm_5mm"
    else:
        geo = "R4_outside_corridor"
    if dval >= 0.5:
        lvl = "L1_wake_core_d_ge_0p5"
    elif dval >= WAKE:
        lvl = "L2_damage_band_0p05_le_d_lt_0p5"
    else:
        lvl = "L3_intact_d_lt_0p05"
    return geo, lvl


def main():
    t0 = time.time()
    os.makedirs(V4DIR, exist_ok=True)
    os.makedirs(os.path.join(V4DIR, "verification"), exist_ok=True)
    os.makedirs(os.path.join(V4DIR, "C07_V4_CANDIDATE"), exist_ok=True)
    art = OrderedDict()   # path -> sha256

    log = []

    def say(msg):
        print(msg, flush=True)
        log.append(msg)

    # ------------------------------------------------------------------
    # 0. provenance / immutable input verification
    # ------------------------------------------------------------------
    say("[v4] start; sha checks")
    prov = OrderedDict()
    prov["donor_state"] = {
        "path_local": DONOR_STATE,
        "path_repo": None,
        "note": "Authentic C06 terminal state JSON (job 1428721), the same file referenced by the v3 audit (it lives outside the repository tree; the v3 scripts also point to it via C07_DONOR_STATE / default scratchpad path).",
        "sha256": sha256(DONOR_STATE),
        "sha256_expected": EXPECTED["donor_state_sha256"],
    }
    prov["donor_state"]["hash_match"] = prov["donor_state"]["sha256"] == prov["donor_state"]["sha256_expected"]
    prov["receiver_deck"] = {
        "path": rp(DECK_C07),
        "sha256": sha256(DECK_C07),
        "sha256_expected": EXPECTED["receiver_deck_sha256"],
    }
    prov["receiver_deck"]["hash_match"] = prov["receiver_deck"]["sha256"] == EXPECTED["receiver_deck_sha256"]
    prov["receiver_phys_mesh"] = {
        "path": rp(PHYS_C07),
        "sha256": sha256(PHYS_C07),
        "sha256_expected": EXPECTED["receiver_phys_sha256"],
    }
    prov["receiver_phys_mesh"]["hash_match"] = prov["receiver_phys_mesh"]["sha256"] == EXPECTED["receiver_phys_sha256"]
    prov["donor_deck"] = {"path": rp(DECK_C06), "sha256": sha256(DECK_C06)}
    prov["frozen_uel"] = {
        "path": rp(UEL),
        "sha256": sha256(UEL),
        "sha256_expected": EXPECTED["frozen_uel_sha256"],
    }
    prov["frozen_uel"]["hash_match"] = prov["frozen_uel"]["sha256"] == EXPECTED["frozen_uel_sha256"]
    prov["orchestrator_290"] = {
        "path": rp(ORCH),
        "sha256": sha256(ORCH),
        "sha256_expected": EXPECTED["orchestrator_290_sha256"],
    }
    prov["orchestrator_290"]["hash_match"] = prov["orchestrator_290"]["sha256"] == EXPECTED["orchestrator_290_sha256"]
    prior = {
        "v3_canonical_definitions": os.path.join(V3DIR, "C07_CANONICAL_REGISTERED_ACCEPTANCE_DEFINITIONS.json"),
        "v3_common_coordinate_audit": os.path.join(V3DIR, "C07_COMMON_COORDINATE_FE_DAMAGE_AUDIT.json"),
        "v3_gp_history_decomposition": os.path.join(V3DIR, "C07_GP_HISTORY_PROJECTION_DECOMPOSITION.json"),
        "v3_triangle_16256_audit": os.path.join(V3DIR, "C07_TRIANGLE_16256_LOCAL_MAPPING_AUDIT.json"),
        "v3_hold_observables": os.path.join(V3DIR, "C07_HOLD_OBSERVABLES_FOR_AGENT6.json"),
        "v3_verdict_record": os.path.join(V3DIR, "C07_V3_VERDICT_RECORD.json"),
        "v3_corrected_candidate": os.path.join(V3DIR, "C07_CORRECTED_CANDIDATE_16256",
                                               "PK_METHOD_C_CASE3_CYCLE7_E16256H_CANDIDATE.inp"),
    }
    prior_key = {
        "v3_canonical_definitions": "v3_canonical_definitions_sha256",
        "v3_common_coordinate_audit": "v3_common_coordinate_audit_sha256",
        "v3_gp_history_decomposition": "v3_gp_history_decomposition_sha256",
        "v3_triangle_16256_audit": "v3_triangle_16256_audit_sha256",
        "v3_hold_observables": "v3_hold_observables_sha256",
        "v3_verdict_record": "v3_verdict_record_sha256",
        "v3_corrected_candidate": "v3_corrected_candidate_sha256",
    }
    prov["prior_v3_artifacts"] = OrderedDict()
    for k, fp in prior.items():
        s = sha256(fp) if os.path.isfile(fp) else None
        prov["prior_v3_artifacts"][k] = {
            "path": rp(fp), "sha256": s, "sha256_expected": EXPECTED[prior_key[k]],
            "exists": os.path.isfile(fp),
            "hash_match": bool(s == EXPECTED[prior_key[k]]),
        }
    prov["immutable_inputs_unchanged"] = bool(
        prov["donor_state"]["hash_match"] and prov["receiver_deck"]["hash_match"]
        and prov["receiver_phys_mesh"]["hash_match"] and prov["frozen_uel"]["hash_match"]
        and prov["orchestrator_290"]["hash_match"]
        and all(v["hash_match"] for v in prov["prior_v3_artifacts"].values()))

    # ------------------------------------------------------------------
    # 1. parse meshes, accepted transfer reconstruction
    # ------------------------------------------------------------------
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
    ic_records = deck["ic_records"]

    say("[v4] running accepted transfer reconstruction")
    recip_u, recip_d, raw_d, recip_h, raw_h, h_limits, tstats = prev.instrumented_transfer(
        donor_mesh, donor_u, donor_d, donor_h, r_mesh)
    say("[v4] accepted transfer done (%.1fs)" % (time.time() - t0))

    rnodes = sorted(r_mesh["nodes"].keys())
    ridx = {n: i for i, n in enumerate(rnodes)}
    X = np.array([r_mesh["nodes"][n][0] for n in rnodes])
    Y = np.array([r_mesh["nodes"][n][1] for n in rnodes])
    N = len(rnodes)
    d0 = np.array([recip_d[n] for n in rnodes])
    qids = sorted(r_mesh["quads"].keys())
    tids = sorted(r_mesh["tris"].keys())
    qconn = np.array([[ridx[n] for n in r_mesh["quads"][e]] for e in qids], dtype=np.int64)
    tconn = np.array([[ridx[n] for n in r_mesh["tris"][e]] for e in tids], dtype=np.int64)
    n_phys = len(qconn) + len(tconn)

    dnodes = sorted(donor_mesh["nodes"].keys())
    dX = np.array([donor_mesh["nodes"][n][0] for n in dnodes])
    dY = np.array([donor_mesh["nodes"][n][1] for n in dnodes])
    dmap = {n: i for i, n in enumerate(dnodes)}
    dqids = sorted(donor_mesh["quads"].keys())
    dtids = sorted(donor_mesh["tris"].keys())
    dqd = np.array([[dmap[n] for n in donor_mesh["quads"][e]] for e in dqids], dtype=np.int64)
    dtd = np.array([[dmap[n] for n in donor_mesh["tris"][e]] for e in dtids], dtype=np.int64)
    dnod_d = np.array([donor_d[n] for n in dnodes])

    # material constants from the deck UEL property (Gc, l0)
    props = None
    for i, l in enumerate(deck["lines"]):
        if l.upper().startswith("*UEL PROPERTY"):
            vals = [float(x) for x in deck["lines"][i + 1].split(",")]
            props = vals
            break
    L0 = props[0]
    GC = props[1]

    donor_geo = GeoField(dX, dY, dqd, dtd, bin_size=1.0)
    recv_geo = GeoField(X, Y, qconn, tconn, bin_size=1.0)
    # donor element nodal damage range (for localization diagnostics)
    dq_range = dnod_d[dqd].max(axis=1) - dnod_d[dqd].min(axis=1)
    dt_range = dnod_d[dtd].max(axis=1) - dnod_d[dtd].min(axis=1)
    dq_nmax = dnod_d[dqd].max(axis=1)
    dt_nmax = dnod_d[dtd].max(axis=1)

    def donor_eval(px, py, want_elem=False):
        eid, W, ins = donor_geo.eval_points(px, py)
        val = np.full(len(px), np.nan)
        qi = np.where(ins & (eid < donor_geo.nq))[0]
        if len(qi):
            c = dqd[eid[qi]]
            val[qi] = np.sum(W[qi] * dnod_d[c], axis=1)
        ti = np.where(ins & (eid >= donor_geo.nq))[0]
        if len(ti):
            c = dtd[eid[ti] - donor_geo.nq]
            val[ti] = np.sum(W[ti, :3] * dnod_d[c], axis=1)
        if not want_elem:
            return val, ins
        et = np.where(eid < donor_geo.nq, 0, np.where(eid >= 0, 1, -1))
        return val, ins, eid, et

    # ==================================================================
    # 2. canonical audit sets M1..M7 (M8 below)
    # ==================================================================
    say("[v4] building canonical audit sets M1..M7")
    sets = OrderedDict()

    # M1: donor phase nodes
    reid, rW, rins = recv_geo.eval_points(dX, dY)
    assert rins.all()
    C1, W1 = recv_geo.weights_as_conn(reid, rW)
    sets["M1_donor_phase_nodes"] = {"C": C1, "W": W1, "pts": np.stack([dX, dY], 1), "donor": dnod_d.copy(),
                                    "weight": np.zeros(len(dX))}
    # M2: receiver phase nodes
    dv2, ins2 = donor_eval(X, Y)
    assert ins2.all()
    C2 = np.zeros((N, 4), dtype=np.int64)
    W2 = np.zeros((N, 4))
    C2[:, 0] = np.arange(N)
    W2[:, 0] = 1.0
    sets["M2_receiver_phase_nodes"] = {"C": C2, "W": W2, "pts": np.stack([X, Y], 1), "donor": dv2.copy(),
                                       "weight": np.zeros(N)}
    # M3: receiver quad Gauss points
    m3pts = []
    C3 = np.zeros((len(qconn) * 4, 4), dtype=np.int64)
    W3 = np.zeros((len(qconn) * 4, 4))
    k = 0
    for q in range(len(qconn)):
        c = qconn[q]
        co = np.stack([X[c], Y[c]], 1)
        for gp, (xi, eta) in enumerate(GP4, 1):
            w = np.array([0.25 * (1 - xi) * (1 - eta), 0.25 * (1 + xi) * (1 - eta),
                          0.25 * (1 + xi) * (1 + eta), 0.25 * (1 - xi) * (1 + eta)])
            m3pts.append(w @ co)
            C3[k] = c
            W3[k] = w
            k += 1
    m3pts = np.array(m3pts)
    dv3, ins3 = donor_eval(m3pts[:, 0], m3pts[:, 1])
    assert ins3.all()
    sets["M3_receiver_quad_gauss_points"] = {"C": C3, "W": W3, "pts": m3pts, "donor": dv3.copy(),
                                             "weight": np.zeros(len(m3pts))}
    # M4: receiver tri integration points
    m4pts = np.array([[X[tconn[t]].mean(), Y[tconn[t]].mean()] for t in range(len(tconn))])
    C4 = np.zeros((len(tconn), 4), dtype=np.int64)
    W4 = np.zeros((len(tconn), 4))
    C4[:, :3] = tconn
    W4[:, :3] = 1.0 / 3.0
    dv4, ins4 = donor_eval(m4pts[:, 0], m4pts[:, 1])
    assert ins4.all()
    sets["M4_receiver_tri_integration_points"] = {"C": C4, "W": W4, "pts": m4pts, "donor": dv4.copy(),
                                                  "weight": np.zeros(len(m4pts))}
    # M5: wake interior quad samples
    wake_q = [q for q in range(len(qconn)) if d0[qconn[q]].max() > WAKE]
    n5 = len(wake_q) * 9
    C5 = np.zeros((n5, 4), dtype=np.int64)
    W5 = np.zeros((n5, 4))
    pts5 = []
    k = 0
    for q in wake_q:
        c = qconn[q]
        co = np.stack([X[c], Y[c]], 1)
        for xi in SUB3:
            for eta in SUB3:
                w = np.array([0.25 * (1 - xi) * (1 - eta), 0.25 * (1 + xi) * (1 - eta),
                              0.25 * (1 + xi) * (1 + eta), 0.25 * (1 - xi) * (1 + eta)])
                pts5.append(w @ co)
                C5[k] = c
                W5[k] = w
                k += 1
    pts5 = np.array(pts5)
    dv5, ins5 = donor_eval(pts5[:, 0], pts5[:, 1])
    assert ins5.all()
    # area weight per sample = element area / 9
    qa = np.array([0.5 * abs(np.dot(X[qconn[q]], np.roll(Y[qconn[q]], -1))
                             - np.dot(Y[qconn[q]], np.roll(X[qconn[q]], -1))) for q in range(len(qconn))])
    w5 = np.repeat(qa[wake_q] / 9.0, 9)
    sets["M5_wake_interior_quad_samples"] = {"C": C5, "W": W5, "pts": pts5, "donor": dv5.copy(), "weight": w5}
    # M6: wake interior tri samples
    wake_t = [t for t in range(len(tconn)) if d0[tconn[t]].max() > WAKE]
    n6 = len(wake_t) * 4
    C6 = np.zeros((n6, 4), dtype=np.int64)
    W6 = np.zeros((n6, 4))
    pts6 = []
    k = 0
    for t in wake_t:
        c = tconn[t]
        co = np.stack([X[c], Y[c]], 1)
        for b in BARY4:
            w = np.array(b)
            pts6.append(w @ co)
            C6[k, :3] = c
            W6[k, :3] = w
            k += 1
    pts6 = np.array(pts6)
    dv6, ins6 = donor_eval(pts6[:, 0], pts6[:, 1])
    assert ins6.all()
    ta = np.array([0.5 * abs((X[tconn[t][1]] - X[tconn[t][0]]) * (Y[tconn[t][2]] - Y[tconn[t][0]])
                            - (X[tconn[t][2]] - X[tconn[t][0]]) * (Y[tconn[t][1]] - Y[tconn[t][0]]))
                   for t in range(len(tconn))])
    w6 = np.repeat(ta[wake_t] / 4.0, 4)
    sets["M6_wake_interior_tri_samples"] = {"C": C6, "W": W6, "pts": pts6, "donor": dv6.copy(), "weight": w6}
    # M7: receiver element centroids
    p7q = np.array([[X[qconn[q]].mean(), Y[qconn[q]].mean()] for q in range(len(qconn))])
    p7t = np.array([[X[tconn[t]].mean(), Y[tconn[t]].mean()] for t in range(len(tconn))])
    pts7 = np.vstack([p7q, p7t])
    C7 = np.zeros((len(pts7), 4), dtype=np.int64)
    W7 = np.zeros((len(pts7), 4))
    C7[:len(qconn)] = qconn
    W7[:len(qconn)] = 0.25
    C7[len(qconn):, :3] = tconn
    W7[len(qconn):, :3] = 1.0 / 3.0
    dv7, ins7 = donor_eval(pts7[:, 0], pts7[:, 1])
    assert ins7.all()
    sets["M7_receiver_element_centroids"] = {"C": C7, "W": W7, "pts": pts7, "donor": dv7.copy(),
                                             "weight": np.zeros(len(pts7))}

    def eval_set(s, d):
        return np.sum(s["W"] * d[s["C"]], axis=1)

    baseline_stats = OrderedDict()
    for nm, s in sets.items():
        vals = eval_set(s, d0)
        delta = vals - s["donor"]
        dracc = np.zeros(len(delta))  # d_receiver stored in delta audit (we keep d_receiver = vals)
        acc = Acc("%s baseline delta_d = d_receiver_FE - d_donor_FE (registered 1e-7 gate)" % nm)
        acc.add_many(delta, s["pts"][:, 0], s["pts"][:, 1], vals, w=s["weight"])
        dd = acc.as_dict(20)
        dd["d_receiver_min_max"] = [float(vals.min()), float(vals.max())]
        dd["d_donor_min_max"] = [float(s["donor"].min()), float(s["donor"].max())]
        baseline_stats[nm] = dd
    say("[v4] baseline canonical sets done (%.1fs)" % (time.time() - t0))

    # ------------------------------------------------------------------
    # failure localization diagnostics (baseline)
    # ------------------------------------------------------------------
    # Regional/level cross-table and mechanism proxies for M3 (quad GP) and M5
    m3 = sets["M3_receiver_quad_gauss_points"]
    v3base = eval_set(m3, d0)
    dl3 = v3base - m3["donor"]
    viol3 = dl3 < -TOL
    # donor element type / nodal range for M3 points
    dv3e, ins3e, deid3, detype3 = donor_eval(m3["pts"][:, 0], m3["pts"][:, 1], want_elem=True)
    drange3 = np.where(detype3 == 0, dq_range[np.clip(deid3, 0, donor_geo.nq - 1)],
                       dt_range[np.clip(deid3 - donor_geo.nq, 0, donor_geo.nt - 1)])
    # element area weight for M3 = 4 GP areas; use qa/4 each
    w3 = np.repeat(qa / 4.0, 4)
    affected_elems = np.unique(np.repeat(np.arange(len(qconn)), 4)[viol3])
    # correlation between violation magnitude and donor element nodal range
    if viol3.sum() > 10:
        a = -dl3[viol3]
        b = drange3[viol3]
        corr = float(np.corrcoef(a, b)[0, 1])
        corr_donor = float(np.corrcoef(a, m3["donor"][viol3])[0, 1])
    else:
        corr = None
        corr_donor = None
    # histogram of violation magnitudes
    bins = [0.0, 1e-7, 1e-5, 1e-4, 1e-3, 5e-3, 1e-2, 2e-2, 5e-2, 1.0]
    hist = []
    mag = -dl3[viol3]
    for i in range(len(bins) - 1):
        hist.append({"lo": bins[i], "hi": bins[i + 1],
                     "count": int(((mag >= bins[i]) & (mag < bins[i + 1])).sum())})
    # worst violating quad GPs with element ids
    wpi = np.argsort(dl3)[:30]
    worst_m3 = []
    for i in wpi:
        q = i // 4
        gp = i % 4 + 1
        worst_m3.append({
            "delta": float(dl3[i]), "x": float(m3["pts"][i, 0]), "y": float(m3["pts"][i, 1]),
            "receiver_elem": int(qids[q]), "receiver_elem_type": "quad", "gp": gp,
            "d_receiver": float(v3base[i]), "d_donor": float(m3["donor"][i]),
            "donor_elem_global": int(deid3[i]), "donor_elem_type": ("quad" if detype3[i] == 0 else "tri"),
            "donor_elem_nodal_d_range": float(drange3[i]),
            "donor_elem_nodal_d_max": float(dq_nmax[deid3[i]] if detype3[i] == 0
                                             else dt_nmax[deid3[i] - donor_geo.nq]),
        })
    # M1 worst violating donor nodes
    m1 = sets["M1_donor_phase_nodes"]
    vals1 = eval_set(m1, d0)
    dl1 = vals1 - m1["donor"]
    wp1 = np.argsort(dl1)[:15]
    worst_m1 = [{"donor_node": int(dnodes[i]), "x": float(dX[i]), "y": float(dY[i]),
                 "delta": float(dl1[i]), "d_donor_nodal": float(m1["donor"][i]),
                 "d_receiver_FE": float(vals1[i]),
                 "receiver_elem": int(reid[i]),
                 "receiver_elem_type": ("quad" if reid[i] < recv_geo.nq else "tri")}
                for i in wp1]
    # message about mechanism
    loc = OrderedDict()
    loc["record"] = "C07_V4_FAILURE_LOCALIZATION_MAP"
    loc["operation_id"] = "C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4"
    loc["executor_agent"] = "AGENT_1"
    loc["pbs_this_operation"] = 0
    loc["provenance"] = prov
    loc["baseline_registered_audit"] = baseline_stats
    loc["where"] = OrderedDict([
        ("by_sample_set_min_delta_and_violations",
         {k: {"n": v["n_samples"], "min_delta": v["min_delta"], "violations": v["violation_count_below_neg_tol"],
              "affected_area_mm2": v["affected_area_mm2"]} for k, v in baseline_stats.items()}),
        ("M3_quad_gp_by_geometric_region", baseline_stats["M3_receiver_quad_gauss_points"]["by_geometric_region"]),
        ("M3_quad_gp_by_damage_level", baseline_stats["M3_receiver_quad_gauss_points"]["by_damage_level"]),
        ("M5_wake_quad_by_geometric_region", baseline_stats["M5_wake_interior_quad_samples"]["by_geometric_region"]),
        ("affected_receiver_quad_elements_count", int(len(affected_elems))),
        ("affected_area_mm2_quad_gp", float(w3[viol3].sum())),
        ("worst_M3_receiver_quad_gauss_points", worst_m3),
        ("worst_M1_donor_phase_nodes", worst_m1),
    ])
    loc["why"] = OrderedDict([
        ("mechanism",
         "The accepted C06->C07 transfer sets each receiver NODE to the donor FE field at that node "
         "(receiver nodal d = d_donor(x_node), clamped to [0,1]).  M2 therefore passes to 1.24e-10.  "
         "The receiver INTERPOLANT away from its nodes is a bilinear (Q4) or linear (T3) interpolant of "
         "those nodal values.  The donor field is the bilinear/linear interpolant of the C06 mesh, which is "
         "a DIFFERENT mesh.  On a fresh cross-mesh the receiver interpolant is not the donor field: "
         "where the donor field is curved (crack wake core and notch-root gradient band) the bilinear "
         "interpolant undershoots the donor field between receiver nodes.  This is the generic "
         "cross-mesh interpolation error of the fresh C06->C07 mesh (earlier adaptive cycles had new nodes "
         "on parent edges where Q4 interpolation is exact along the shared edge, so the error was much "
         "smaller there)."),
        ("verified_supporting_statistics", OrderedDict([
            ("M2_receiver_nodes_min_delta", baseline_stats["M2_receiver_phase_nodes"]["min_delta"]),
            ("M2_violations", baseline_stats["M2_receiver_phase_nodes"]["violation_count_below_neg_tol"]),
            ("M3_violating_points", int(viol3.sum())),
            ("M3_violating_fraction", float(viol3.sum()) / float(len(viol3))),
            ("M3_corr_violation_magnitude_vs_donor_element_nodal_d_range", corr),
            ("M3_corr_violation_magnitude_vs_d_donor", corr_donor),
            ("M3_violating_points_by_donor_element_type",
             {"quad": int((detype3[viol3] == 0).sum()), "tri": int((detype3[viol3] == 1).sum())}),
            ("M3_violation_magnitude_histogram", hist),
            ("M1_donor_node_violations", baseline_stats["M1_donor_phase_nodes"]["violation_count_below_neg_tol"]),
            ("M1_note",
             "M1 are donor-mesh nodes; the receiver interpolant at the same physical coordinate also "
             "undershoots the donor nodal value where the receiver element edges do not align with the "
             "donor nodes.  Worst point is donor node 13297 (12.9605,70.1119) with d_donor 0.9144."),
        ])),
        ("not_used_as_mechanism", "No nonlocal, area-averaged or element-mean quantity was used to "
                                  "explain the failure; the registered pointwise FE comparison is the audit "
                                  "quantity.  M8 (element mean vs pointwise donor field) is informational only."),
    ])
    art[rp(os.path.join(V4DIR, "C07_V4_FAILURE_LOCALIZATION_MAP.json"))] = dump_json(
        os.path.join(V4DIR, "C07_V4_FAILURE_LOCALIZATION_MAP.json"), loc)

    # ==================================================================
    # 3. dense continuum sampling grids (5x5, 9x9) + constrained projection
    # ==================================================================
    say("[v4] building dense continuum sample grids")
    def _grid_from_npz(path):
        g = np.load(path)
        et = g["etype"]; ei = g["eidx"]; w = g["w"]
        n = len(ei)
        C = np.zeros((n, 4), dtype=np.int64)
        W = np.zeros((n, 4))
        qm = et == 0
        C[qm] = qconn[ei[qm]]
        W[qm] = w[qm]
        tm = ~qm
        C[tm, :3] = tconn[ei[tm]]
        W[tm, :3] = w[tm, :3]
        return {"pts": g["pts"], "donor": g["donor"], "ins": g["ins"], "C": C, "W": W,
                "etype": et, "eidx": ei}

    def _build_grid_file(kind, path):
        """Build grid file from scratch (only called if cache absent)."""
        pts = []; et = []; ei = []; Wl = []
        if kind == "dense5":
            grid = np.linspace(-1.0, 1.0, 5)
            nb = 6
        else:
            grid = np.linspace(-1.0, 1.0, 9)
            nb = 8
        for q in range(len(qconn)):
            c = qconn[q]
            co = np.stack([X[c], Y[c]], 1)
            for xi in grid:
                for eta in grid:
                    w = np.array([0.25 * (1 - xi) * (1 - eta), 0.25 * (1 + xi) * (1 - eta),
                                  0.25 * (1 + xi) * (1 + eta), 0.25 * (1 - xi) * (1 + eta)])
                    pts.append(w @ co); et.append(0); ei.append(q); Wl.append(w)
        for t in range(len(tconn)):
            c = tconn[t]
            co = np.stack([X[c], Y[c]], 1)
            for i in range(nb + 1):
                for j in range(nb + 1 - i):
                    l1 = i / float(nb); l2 = j / float(nb); l0_ = 1 - l1 - l2
                    w = np.array([l0_, l1, l2])
                    pts.append(w @ co); et.append(1); ei.append(t); Wl.append(np.append(w, 0.0))
        pts = np.array(pts); Wl = np.array(Wl)
        dv, ins = donor_eval(pts[:, 0], pts[:, 1])
        np.savez_compressed(path, pts=pts, donor=dv, ins=ins,
                            etype=np.array(et, dtype=np.int8),
                            eidx=np.array(ei, dtype=np.int64), w=Wl)
        return _grid_from_npz(path)

    g5_path = os.path.join(SCRATCH, "dense_samples.npz")
    g9_path = os.path.join(SCRATCH, "dense9_samples.npz")
    if os.path.isfile(g5_path):
        g5 = _grid_from_npz(g5_path)
    else:
        g5 = _build_grid_file("dense5", g5_path)
    if os.path.isfile(g9_path):
        g9 = _grid_from_npz(g9_path)
    else:
        g9 = _build_grid_file("dense9", g9_path)
    say("[v4] dense grids loaded: dense5=%d dense9=%d (%.1fs)" % (len(g5["C"]), len(g9["C"]), time.time() - t0))

    def grid_delta(g, d):
        return np.sum(g["W"] * d[g["C"]], axis=1) - g["donor"]

    # baseline grid audit
    grid_base = OrderedDict()
    for tag, g in (("dense5", g5), ("dense9", g9)):
        dd = grid_delta(g, d0)
        grid_base[tag] = {
            "n_points": int(len(dd)),
            "sampling": ("all 15938 quads x 5x5 local grid (xi,eta in {-1,-0.5,0,0.5,1}) + all 397 tris x "
                         "barycentric order-6 grid (28 points)" if tag == "dense5" else
                         "all 15938 quads x 9x9 local grid (xi,eta in {-1,-0.75,...,1}) + all 397 tris x "
                         "barycentric order-8 grid (45 points)"),
            "min_delta": float(dd.min()), "max_delta": float(dd.max()), "mean_delta": float(dd.mean()),
            "violations_below_neg_1e-7": int((dd < -TOL).sum()),
        }

    # ---- build constraint rows M1..M7 ----
    def add_rows_to_coo(C, W, offset, ri, ci, va, row_filter=None):
        n = len(C)
        if row_filter is None:
            idx = np.arange(n)
        else:
            rf = np.asarray(row_filter)
            idx = np.where(rf)[0] if rf.dtype == bool else rf.astype(np.int64)
        for j in range(4):
            wj = W[idx, j]
            m = wj != 0.0
            pos = np.where(m)[0]
            ri.append(pos + offset)
            ci.append(C[idx[m], j])
            va.append(wj[m])

    ri = []; ci = []; va = []
    offsets = {}
    off = 0
    for nm, s in sets.items():
        offsets[nm] = off
        add_rows_to_coo(s["C"], s["W"], off, ri, ci, va)
        off += len(s["C"])
    A_M = sparse.coo_matrix((np.concatenate(va), (np.concatenate(ri), np.concatenate(ci))),
                            shape=(off, N)).tocsc()
    b_M = np.concatenate([sets[nm]["donor"] for nm in sets])

    # dense grid violating rows at baseline (constraint: A d >= donor + 0 (margin = TOL))
    sel5 = np.where(grid_delta(g5, d0) < 0.0)[0]
    sel9 = np.where(grid_delta(g9, d0) < 0.0)[0]
    ri = []; ci = []; va = []
    add_rows_to_coo(g5["C"], g5["W"], 0, ri, ci, va, sel5)
    add_rows_to_coo(g9["C"], g9["W"], len(sel5), ri, ci, va, sel9)
    A_ext = sparse.coo_matrix((np.concatenate(va), (np.concatenate(ri), np.concatenate(ci))),
                              shape=(len(sel5) + len(sel9), N)).tocsc()
    b_ext = np.concatenate([g5["donor"][sel5], g9["donor"][sel9]])
    A_all = sparse.vstack([A_M, A_ext]).tocsc()
    b_all = np.concatenate([b_M, b_ext])
    say("[v4] constraint matrices: A_M=%s A_all=%s nnz=%d (%.1fs)"
        % (A_M.shape, A_all.shape, A_all.nnz, time.time() - t0))

    # nodal lumped area weights
    ta = np.array([0.5 * abs((X[tconn[t][1]] - X[tconn[t][0]]) * (Y[tconn[t][2]] - Y[tconn[t][0]])
                            - (X[tconn[t][2]] - X[tconn[t][0]]) * (Y[tconn[t][1]] - Y[tconn[t][0]]))
                   for t in range(len(tconn))])
    TOTAL_AREA = float(qa.sum() + ta.sum())
    area_node = np.zeros(N)
    for q in range(len(qconn)):
        area_node[qconn[q]] += qa[q] / 4.0
    for t in range(len(tconn)):
        area_node[tconn[t]] += ta[t] / 3.0

    lp_opts = {"primal_feasibility_tolerance": 1e-10, "dual_feasibility_tolerance": 1e-10}

    def solve_linf(A, b, dlow):
        A1 = sparse.hstack([-A, sparse.csc_matrix((A.shape[0], 1))]).tocsr()
        rows2 = sparse.hstack([sparse.eye(N, format="csc"), sparse.csc_matrix(-np.ones((N, 1)))])
        A_ub = sparse.vstack([A1, rows2]).tocsr()
        b_ub = np.concatenate([-b, dlow])
        bounds = [(float(dlow[i]), 1.0) for i in range(N)] + [(0.0, 1.0)]
        c_obj = np.zeros(N + 1)
        c_obj[-1] = 1.0
        res = linprog(c_obj, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method="highs", options=lp_opts)
        if not res.success:
            return None, res
        return res.x[:N], res

    def solve_l1(A, b, dlow, wts):
        res = linprog(wts, A_ub=(-A).tocsr(), b_ub=-b,
                      bounds=[(float(dlow[i]), 1.0) for i in range(N)], method="highs", options=lp_opts)
        if not res.success:
            return None, res
        return res.x, res

    say("[v4] solving constrained projections")
    d_reg, res_reg = solve_linf(A_M, b_M, d0)
    d_linf, res_linf = solve_linf(A_all, b_all, d0)
    d_l1, res_l1 = solve_l1(A_all, b_all, d0, area_node)
    if d_linf is None or d_l1 is None:
        raise RuntimeError("constrained projection failed: %s / %s" % (res_linf.message, res_l1.message))

    def model_summary(d, res_lp=None, name=""):
        inc = d - d0
        out = OrderedDict()
        out["name"] = name
        out["solver_status"] = (int(res_lp.status) if res_lp is not None else None)
        out["solver_message"] = (res_lp.message if res_lp is not None else None)
        out["d_min"] = float(d.min())
        out["d_max"] = float(d.max())
        out["bounds_violations_outside_0_1"] = int(((d < 0.0) | (d > 1.0)).sum())
        out["lower_bound_violations_below_baseline"] = int((d < d0 - 1e-12).sum())
        out["n_nodes_raised_gt_1e_12"] = int((inc > 1e-12).sum())
        out["n_nodes_raised_gt_1e_4"] = int((inc > 1e-4).sum())
        out["n_nodes_raised_gt_1e_3"] = int((inc > 1e-3).sum())
        out["n_nodes_raised_gt_1e_2"] = int((inc > 1e-2).sum())
        out["n_nodes_raised_gt_0p05"] = int((inc > 0.05).sum())
        out["n_nodes_raised_gt_0p1"] = int((inc > 0.1).sum())
        out["n_nodes_at_1"] = int((d >= 1.0 - 1e-12).sum())
        out["max_nodal_inflation"] = float(inc.max())
        out["area_weighted_total_inflation_mm2"] = float(np.dot(area_node, inc))
        out["area_weighted_mean_inflation"] = float(np.dot(area_node, inc) / TOTAL_AREA)
        out["inflation_quantiles_positive_increment"] = {
            str(q): float(v) for q, v in zip([50, 90, 99, 99.9, 100], np.percentile(inc[inc > 1e-12], [50, 90, 99, 99.9, 100]))
        } if (inc > 1e-12).any() else {}
        return out

    say("[v4] L-inf projection done: max inc %.9f, area-weighted total %.6f"
        % ((d_linf - d0).max(), float(np.dot(area_node, d_linf - d0))))
    say("[v4] L1 projection done: max inc %.9f, area-weighted total %.6f"
        % ((d_l1 - d0).max(), float(np.dot(area_node, d_l1 - d0))))

    # ---- evaluate every audit set and dense grids for each model ----
    def audit_model(d, name):
        res = OrderedDict()
        res["model"] = name
        for nm, s in sets.items():
            vals = eval_set(s, d)
            delta = vals - s["donor"]
            acc = Acc("%s %s delta_d (registered 1e-7 gate)" % (name, nm))
            acc.add_many(delta, s["pts"][:, 0], s["pts"][:, 1], vals, w=s["weight"])
            dd = acc.as_dict(10)
            dd["d_receiver_min_max"] = [float(vals.min()), float(vals.max())]
            res[nm] = dd
        for tag, g in (("dense5", g5), ("dense9", g9)):
            dd = grid_delta(g, d)
            res[tag] = OrderedDict([
                ("n_points", int(len(dd))), ("min_delta", float(dd.min())), ("max_delta", float(dd.max())),
                ("mean_delta", float(dd.mean())),
                ("violations_below_neg_1e-7", int((dd < -TOL).sum())),
                ("passes_gate", bool(dd.min() >= -TOL)),
            ])
        return res

    say("[v4] auditing baseline / constrained models on all sets")
    audit_base = audit_model(d0, "baseline")
    audit_reg = audit_model(d_reg, "constrained_registered_set_only")
    audit_linf = audit_model(d_linf, "constrained_V4_Linf_recommended")
    audit_l1 = audit_model(d_l1, "constrained_V4_L1")

    # M8 informational: element mean damage vs donor FE at receiver GPs
    # build M8 rows: element-mean operator at the 64149 GP/centroid locations
    GPpts = []
    C8 = np.zeros((len(qconn) * 4 + len(tconn), 4), dtype=np.int64)
    W8 = np.zeros((len(qconn) * 4 + len(tconn), 4))
    k = 0
    for q in range(len(qconn)):
        c = qconn[q]
        co = np.stack([X[c], Y[c]], 1)
        for gp, (xi, eta) in enumerate(GP4, 1):
            w = np.array([0.25 * (1 - xi) * (1 - eta), 0.25 * (1 + xi) * (1 - eta),
                          0.25 * (1 + xi) * (1 + eta), 0.25 * (1 - xi) * (1 + eta)])
            GPpts.append(w @ co)
            C8[k] = c
            W8[k] = 0.25
            k += 1
    for t in range(len(tconn)):
        c = tconn[t]
        GPpts.append([X[c].mean(), Y[c].mean()])
        C8[k, :3] = c
        W8[k, :3] = 1.0 / 3.0
        k += 1
    GPpts = np.array(GPpts)
    dv8, ins8 = donor_eval(GPpts[:, 0], GPpts[:, 1])
    assert ins8.all()
    w8 = np.concatenate([np.repeat(qa / 4.0, 4), ta])

    def m8_stats(d):
        dav = np.sum(W8 * d[C8], axis=1)
        delta = dav - dv8
        acc = Acc("M8 informational: serialized element-mean damage at receiver GPs minus donor FE field")
        acc.add_many(delta, GPpts[:, 0], GPpts[:, 1], dav, w=w8)
        dd = acc.as_dict(10)
        return dd

    m8_base = m8_stats(d0)
    m8_linf = m8_stats(d_linf)
    m8_l1 = m8_stats(d_l1)

    # M8-enforced LP sensitivity (informational): solve min-Linf with M1..M7 + M8 constraints
    def _sparse_from_CW(C, W):
        ri = []; ci = []; va = []
        for j in range(4):
            m = W[:, j] != 0.0
            rr = np.where(m)[0]
            ri.append(rr); ci.append(C[rr, j]); va.append(W[rr, j])
        return sparse.coo_matrix((np.concatenate(va), (np.concatenate(ri), np.concatenate(ci))),
                                 shape=(len(C), N)).tocsc()

    A8 = _sparse_from_CW(C8, W8)
    A_all_m8 = sparse.vstack([A_all, A8]).tocsc()
    b_all_m8 = np.concatenate([b_all, dv8])
    d_m8linf, res_m8linf = solve_linf(A_all_m8, b_all_m8, d0)
    m8_enforced = OrderedDict([
        ("feasible", d_m8linf is not None),
        ("solver_status", int(res_m8linf.status)),
        ("solver_message", res_m8linf.message),
    ])
    if d_m8linf is not None:
        m8_enforced["max_nodal_inflation"] = float((d_m8linf - d0).max())
        m8_enforced["area_weighted_total_inflation_mm2"] = float(np.dot(area_node, d_m8linf - d0))
        m8_enforced["dense9_min_delta"] = float(grid_delta(g9, d_m8linf).min())
        m8_enforced["M8_min_delta"] = float((np.sum(W8 * d_m8linf[C8], axis=1) - dv8).min())
        m8_enforced["M3_min_delta"] = float((np.sum(sets["M3_receiver_quad_gauss_points"]["W"]
                                                    * d_m8linf[sets["M3_receiver_quad_gauss_points"]["C"]], axis=1)
                                            - sets["M3_receiver_quad_gauss_points"]["donor"]).min())

    # ==================================================================
    # 4. triangle 16256 + shape-function / frozen-UEL conventions
    # ==================================================================
    say("[v4] triangle 16256 / UEL conventions audit")
    TID = 16256
    tconn_16256 = r_mesh["tris"][TID]
    tco = [r_mesh["nodes"][n] for n in tconn_16256]
    tcx = sum(p[0] for p in tco) / 3.0
    tcy = sum(p[1] for p in tco) / 3.0
    # locate containing donor element among all donor elements (all sides)
    hit = []
    for eid, conn in list(donor_mesh["quads"].items()) + list(donor_mesh["tris"].items()):
        co = [donor_mesh["nodes"][n] for n in conn]
        xs = [p[0] for p in co]
        ys = [p[1] for p in co]
        if not (min(xs) - 1e-5 <= tcx <= max(xs) + 1e-5 and min(ys) - 1e-5 <= tcy <= max(ys) + 1e-5):
            continue
        if len(conn) == 4:
            xi, eta, conv = prev.inv_quad(co, tcx, tcy)
            if not conv:
                continue
            cd = max(0.0, abs(xi) - 1.0, abs(eta) - 1.0)
            nmode = "QUAD"
        else:
            l1, l2, l3, cd = prev.point_in_tri(co, tcx, tcy)
            xi = eta = 0.0
            nmode = "TRI"
        if cd <= 1e-3:
            hit.append({"donor_eid": int(eid), "donor_type": nmode, "c_dist": float(cd),
                        "donor_centroid_y": float(sum(ys) / len(ys)),
                        "side_class": ("UPPER" if sum(ys) / len(ys) >= SLIT_Y - 1e-7 else "LOWER"),
                        "y_range": [float(min(ys)), float(max(ys))],
                        "x_range": [float(min(xs)), float(max(xs))]})
    hit.sort(key=lambda r: r["c_dist"])
    deid_auth = hit[0]["donor_eid"] if hit else None
    gp_h = [donor_h.get((deid_auth, gg), 0.0) for gg in range(1, 5)] if hit and hit[0]["donor_type"] == "QUAD" else []
    h_auth = max(0.0, sum(gp_h) / float(len(gp_h))) if gp_h else None
    # accepted triangle rule (side by gpy only) result
    targets = None
    if tcy >= SLIT_Y:
        # gpy >= 70 -> upper; otherwise lower
        pass
    # emulate orchestrator tri rule: bins by y only; check with prev.search_containing on upper/lower
    up, low = {}, {}
    d_all_donor = dict(donor_mesh["quads"])
    d_all_donor.update(donor_mesh["tris"])
    for eid, conn in d_all_donor.items():
        cy = sum(donor_mesh["nodes"][n][1] for n in conn) / float(len(conn))
        (up if cy >= SLIT_Y - 1e-7 else low)[eid] = conn
    bu, bbu = prev.build_bins_for(donor_mesh, up)
    bl, bbl = prev.build_bins_for(donor_mesh, low)
    accepted_side = "UPPER" if tcy >= SLIT_Y else "LOWER"
    res_acc = prev.search_containing(donor_mesh, [bu if tcy >= SLIT_Y else bl],
                                     [bbu if tcy >= SLIT_Y else bbl], tcx, tcy)
    # aligned rule
    res_al = prev.search_containing(donor_mesh, [bu if tcy >= SLIT_Y - 1e-7 else bl] if tcx <= SLIT_A0 + 1e-5 else [bu, bl],
                                    [bbu if tcy >= SLIT_Y - 1e-7 else bbl] if tcx <= SLIT_A0 + 1e-5 else [bbu, bbl],
                                    tcx, tcy)
    # count triangles whose history changes under aligned rule
    n_tri_changed = 0
    changed_tri_list = []
    for eid, conn in sorted(r_mesh["tris"].items()):
        co = [r_mesh["nodes"][n] for n in conn]
        px = sum(p[0] for p in co) / 3.0
        py = sum(p[1] for p in co) / 3.0
        ra = prev.search_containing(donor_mesh, [bu if py >= SLIT_Y else bl],
                                    [bbu if py >= SLIT_Y else bbl], px, py)
        if px <= SLIT_A0 + 1e-5:
            rc = prev.search_containing(donor_mesh, [bu if py >= SLIT_Y - 1e-7 else bl],
                                        [bbu if py >= SLIT_Y - 1e-7 else bbl], px, py)
        else:
            rc = prev.search_containing(donor_mesh, [bu, bl], [bbu, bbl], px, py)

        def _h(rr):
            if rr is None:
                return 0.0, None
            de, dc = rr[0], rr[1]
            gpp = range(1, 5) if len(dc) == 4 else range(1, 4)
            vv = [donor_h.get((de, gg), 0.0) for gg in gpp]
            return max(0.0, sum(vv) / float(len(vv))), de

        ha, da_ = _h(ra)
        hc, dc_ = _h(rc)
        if abs(hc - ha) > 1e-12:
            n_tri_changed += 1
            changed_tri_list.append({"elem": int(eid), "centroid": [px, py],
                                     "donor_accepted": da_, "h_accepted": ha,
                                     "donor_aligned": dc_, "h_aligned": hc})
    # UEL source assertions
    uel_txt = open(UEL, "r", encoding="utf-8", errors="replace").read().splitlines()
    def find_line(needle):
        for i, l in enumerate(uel_txt):
            if needle in l:
                return i + 1
        return None
    uel_facts = OrderedDict([
        ("uel_path", rp(UEL)),
        ("uel_sha256", prov["frozen_uel"]["sha256"]),
        ("quad_cold_start_read_SVARS_8KPT", {
            "lines": "f42_mixed_uel.for L248-254",
            "code": "IF (KSTEP .EQ. 1 .AND. KINC .LE. 1) ... DO KPT=1,4 : SV_H_COMMITTED/TRIAL(PHYSIDX,KPT)=SVARS(8+KPT)  -> SVARS 9,10,11,12",
            "line_numbers": {"IF_KSTEP": find_line("IF (KSTEP .EQ. 1 .AND. KINC .LE. 1)"),
                             "SVARS_8KPT": find_line("SVARS(8+KPT)")},
        }),
        ("tri_cold_start_read_SVARS_6KPT", {
            "lines": "f42_mixed_uel.for L256-259",
            "code": "ELSE DO KPT=1,3 : SV_H_COMMITTED/TRIAL(PHYSIDX,KPT)=SVARS(6+KPT) -> SVARS 7,8,9",
            "line_numbers": {"SVARS_6KPT": find_line("SVARS(6+KPT)")},
            "consumed_slot": ("JTYPE=3 uses only KPT=1 (L623: HIST = SV_H_TRIAL(PHYSIDX,1)), i.e. the cold-start "
                              "triangle history actually consumed is SVARS(7)."),
        }),
        ("tri_phase_uses_KPT1", {"line": find_line("HIST = SV_H_TRIAL(PHYSIDX, 1)")}),
        ("tri_output_H_slots", {
            "lines": "f42_mixed_uel.for L637-668",
            "code": "SVARS(1)=D_AVG, SVARS(2)=HIST, SVARS(7)=D_AVG, SVARS(8)=HIST, SVARS(9)=HIST, SVARS(13)=D_AVG, SVARS(14)=D_AVG, SVARS(15)=deg, SVARS(16)=HIST",
            "line_numbers": {"SVARS(8)_HIST": None, "SVARS(16)_HIST": None},
        }),
        ("quad_output_H_slots", {
            "lines": "f42_mixed_uel.for L380-387",
            "code": "SVARS(9..12)=SV_H_TRIAL(1..4); SVARS(16)=SV_H_TRIAL(1); SVARS(9,10,11,12) are the cold-start quad read slots",
        }),
        ("phase_equation", {
            "lines": "f42_mixed_uel.for L341-346 (quad) and L629-634 (tri)",
            "code": "AMATRX += CJAC * ((E_GC*E_L0)*BDB + (E_GC/E_L0 + TWO*HIST)*N N^T); RHS += CJAC*TWO*HIST*N",
            "implication": ("The phase equilibrium is linear in the nodal phase DOF U (d) at fixed H; the H field "
                            "is the only history variable read at cold start (KSTEP=1,KINC<=1). SVARS damage "
                            "slots 1..4/13/14 (and 15) are overwritten by the UEL on its first call and do NOT "
                            "initialise the phase DOF."),
        }),
        ("reviewer_statement_clarification",
         ("The review note states 'the frozen UEL reads H from SVARS 8/9/16 for triangles, never SVARS 7'. "
          "Source-level result: the UEL OUTPUT writes H into SVARS(2), SVARS(8), SVARS(9), SVARS(16) and writes "
          "D_AVG into SVARS(7) (L637-668); but the COLD-START read loop (L256-259) copies SVARS(6+KPT) for KPT=1..3, "
          "i.e. SVARS(7), SVARS(8), SVARS(9), into SV_H_COMMITTED/TRIAL, and JTYPE=3 consumes KPT=1 = SVARS(7). "
          "The prepared candidate therefore writes the corrected history to ALL triangle H slots "
          "{5,6,7,8,9,16} (layout fields of the accepted orchestrator) so that the value is correct under both the "
          "cold-start read and the UEL output convention. No criterion is changed.")),
    ])

    shape_treatment = OrderedDict()
    shape_treatment["record"] = "C07_V4_SHAPE_FUNCTION_TREATMENT_AND_T16256"
    shape_treatment["operation_id"] = "C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4"
    shape_treatment["executor_agent"] = "AGENT_1"
    shape_treatment["pbs_this_operation"] = 0
    shape_treatment["provenance"] = prov
    shape_treatment["receiver_field_shape_functions"] = OrderedDict([
        ("Q4", "d(xi,eta) = sum_i N_i d_i, N = 1/4 (1+-xi)(1+-eta), i=1..4 in element connectivity order; "
               "x(xi,eta) = sum_i N_i x_i; inverse map by Newton (registered _eval_fe_field_at_points "
               "semantics: |xi|,|eta| <= 1+1e-5 accepted)"),
        ("T3", "d = l1 d1 + l2 d2 + l3 d3 with barycentric l1,l2,l3 from the same linear geometry map; "
               "accept min(l) >= -1e-6"),
        ("donor_field", "same Q4/T3 shape functions on the containing donor element located by 1.0 mm bins "
                        "with bbox margin 1e-6 and the registered containment tolerances; no element-mean or "
                        "nonlocal quantity is used for the acceptance field"),
        ("constrained_projection_rows", "A_row = [N_i] of the receiver element containing the audit point; "
                                        "constraint A d >= d_donor(x).  Linear in the 16364 receiver nodal "
                                        "damage values; no shape-function approximation is introduced by the "
                                        "projection itself."),
    ])
    shape_treatment["history_transfer_operators"] = OrderedDict([
        ("Q4_GP_history",
         "H_raw = sum_k M_k(xi,eta) H_k, M_k = 0.25 (1 + 3 xi_k xi)(1 + 3 eta_k eta) with (xi_k,eta_k) the 4 "
         "donor Gauss local coordinates; H_final = max(0, min(max_k H_k, max(min_k H_k, H_raw))) "
         "(orchestrator transfer_gp_history limiter_mode='convex_clamp')."),
        ("T3_GP_history",
         "H_final = max(0, arithmetic mean of the containing donor element's Gauss-point history values); "
         "the triangle history locator must use the slit-aware side rule (both sides for x > a0 + 1e-5)."),
        ("frozen_UEL_conventions", uel_facts),
        ("firewall_no_future_leakage",
         "All donor quantities are taken only from the accepted C06 terminal state JSON (sha F89A7FA1...) through "
         "the accepted C06 cutoff frame/increment; no C07 or later field is used as donor data."),
    ])
    shape_treatment["triangle_16256"] = OrderedDict([
        ("physical_element", int(TID)),
        ("connectivity", [int(n) for n in tconn_16256]),
        ("node_coordinates_mm", {str(int(n)): [float(p[0]), float(p[1])] for n, p in zip(tconn_16256, tco)}),
        ("integration_point_xy_mm", [float(tcx), float(tcy)]),
        ("stored_ic_record_18_svars_immutable", ic_records[TID]),
        ("stored_history_MPa_immutable", float(ic_records[TID][4])),
        ("stored_history_slot_note", "SVARS 1..18 of triangle 16256 are [da,da,da,0,h,h,h,h,h,0,0,0,da,da,deg,h,0,0]; "
                                     "the stored history slots SVARS 5..9 and 16 are all 0.0 in the immutable deck."),
        ("containing_donor_elements_near_point", hit),
        ("accepted_tri_rule_side_used", accepted_side),
        ("accepted_tri_rule_result", None if res_acc is None else {"donor_eid": int(res_acc[0]),
                                                                    "mode": res_acc[7]}),
        ("aligned_rule_result", None if res_al is None else {"donor_eid": int(res_al[0]),
                                                              "mode": res_al[7]}),
        ("authenticated_donor_eid", deid_auth),
        ("authenticated_donor_GP_H_MPa", gp_h),
        ("authenticated_H_MPa", h_auth),
        ("h_expected_from_v3", T16256_H_CORRECTED),
        ("h_matches_v3", bool(h_auth is not None and abs(h_auth - T16256_H_CORRECTED) < 1e-9)),
        ("accepted_tri_rule_corrected_aligned_count",
         {"triangles_checked": len(tconn), "triangles_changed": n_tri_changed, "changed_triangles": changed_tri_list}),
        ("interpretation",
         "Defect: the accepted orchestrator triangle history branch selects the donor half-mesh from gpy "
         "alone (target_bins = bins_u if gpy >= SLIT_Y else bins_l) with NO slit_a0 test. Triangle 16256 has "
         "its centroid at x=10.536 mm > a0=10 mm where the material is continuous across y=70; the containing "
         "donor element (quad 11937) is classified UPPER because its centroid y=70.0288 >= 70, while the "
         "triangle centroid gpy=69.999003 < 70 => LOWER search => no candidate => H=0.0 in the immutable deck. "
         "Aligned rule changes only this one triangle out of 397."),
    ])
    art[rp(os.path.join(V4DIR, "C07_V4_SHAPE_FUNCTION_TREATMENT_AND_T16256.json"))] = dump_json(
        os.path.join(V4DIR, "C07_V4_SHAPE_FUNCTION_TREATMENT_AND_T16256.json"), shape_treatment)

    # ==================================================================
    # 5. serialized damage and GP history audit + candidate deck
    # ==================================================================
    say("[v4] serialized damage / GP history audit and candidate deck generation")
    deck_lines = deck["lines"]
    ic_start = deck["ic_header_idx"]
    ic_end = deck["ic_end_idx"]
    raw_bytes = open(DECK_C07, "rb").read()
    raw_lines = raw_bytes.splitlines(keepends=True)
    nl = b"\r\n" if raw_lines[ic_start].endswith(b"\r\n") else b"\n"

    def regen_ic_lines(dvec, hdict):
        """dvec: dict keyed by receiver node id; hdict: dict keyed by (eid, gp)."""
        out = []
        for eid in qids:
            conn = r_mesh["quads"][eid]
            da = sum(dvec[n] for n in conn) / 4.0
            deg = (1.0 - da) ** 2 + K_RES
            h1, h2, h3, h4 = [hdict.get((eid, gp), 0.0) for gp in range(1, 5)]
            sv = [da, da, da, da, h1, h2, h3, h4, h1, h2, h3, h4, da, da, deg, h1, 0.0, 0.0]
            out.append("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]))
            out.append("  " + ", ".join("%14.7e" % v for v in sv[7:15]))
            out.append("  " + ", ".join("%14.7e" % v for v in sv[15:18]))
        for eid in tids:
            conn = r_mesh["tris"][eid]
            da = sum(dvec[n] for n in conn) / 3.0
            deg = (1.0 - da) ** 2 + K_RES
            h1 = hdict.get((eid, 1), 0.0)
            sv = [da, da, da, 0.0, h1, h1, h1, h1, h1, 0.0, 0.0, 0.0, da, da, deg, h1, 0.0, 0.0]
            out.append("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]))
            out.append("  " + ", ".join("%14.7e" % v for v in sv[7:15]))
            out.append("  " + ", ".join("%14.7e" % v for v in sv[15:18]))
        return out

    # baseline regeneration must be byte-identical to immutable deck
    base_ic = regen_ic_lines(recip_d, recip_h)
    ic_identical = (len(base_ic) == len(deck["ic_lines"]) and all(a == b for a, b in zip(base_ic, deck["ic_lines"])))
    # corrected history: baseline accepted h, plus triangle-16256 authenticated H
    h_fixed = dict(recip_h)
    h_fixed[(TID, 1)] = T16256_H_CORRECTED
    cand_ic = regen_ic_lines({n: d_linf[ridx[n]] for n in rnodes}, h_fixed)

    # build candidate bytes
    assert len(raw_lines) == len(deck_lines)
    assert len(cand_ic) == ic_end - ic_start - 1, (len(cand_ic), ic_end - ic_start - 1)
    out_lines = list(raw_lines)
    for k, s in enumerate(cand_ic):
        out_lines[ic_start + 1 + k] = s.encode("utf-8") + nl
    cand_bytes = b"".join(out_lines)
    cand_path = os.path.join(V4DIR, "C07_V4_CANDIDATE",
                             "PK_METHOD_C_CASE3_CYCLE7_V4_CONSTRAINED_CANDIDATE.inp")
    with open(cand_path, "wb") as fh:
        fh.write(cand_bytes)
    cand_sha = sha256(cand_path)
    changed_lines = [i for i, (a, b) in enumerate(zip(raw_lines, out_lines)) if a != b]
    assert all(ic_start < i < ic_end for i in changed_lines), "candidate differs outside IC block"
    cand_deck = prev.parse_deck_all(cand_path)
    cand_records = cand_deck["ic_records"]
    changed_svar = 0
    changed_elems = []
    max_svar_diff = 0.0
    for eid in sorted(ic_records.keys()):
        a = ic_records[eid]; b = cand_records[eid]
        nd = 0
        for j in range(18):
            if a[j] != b[j]:
                nd += 1
                changed_svar += 1
                max_svar_diff = max(max_svar_diff, abs(a[j] - b[j]))
        if nd:
            changed_elems.append(eid)
    # candidate vs projected field quantization
    d_proj_vec = {n: float(d_linf[ridx[n]]) for n in rnodes}
    dser_diff = []
    deg_diff = []
    for q in range(len(qconn)):
        eid = qids[q]
        da = sum(d_proj_vec[n] for n in r_mesh["quads"][eid]) / 4.0
        dser_diff.append(cand_records[eid][0] - da)
        deg_diff.append(cand_records[eid][14] - ((1 - da) ** 2 + K_RES))
    for t in range(len(tconn)):
        eid = tids[t]
        da = sum(d_proj_vec[n] for n in r_mesh["tris"][eid]) / 3.0
        dser_diff.append(cand_records[eid][0] - da)
        deg_diff.append(cand_records[eid][14] - ((1 - da) ** 2 + K_RES))
    # immutable deck stored vs reconstructed baseline
    dser_base_diff = []
    for q in range(len(qconn)):
        eid = qids[q]
        da = sum(recip_d[n] for n in r_mesh["quads"][eid]) / 4.0
        dser_base_diff.append(ic_records[eid][0] - da)
    for t in range(len(tconn)):
        eid = tids[t]
        da = sum(recip_d[n] for n in r_mesh["tris"][eid]) / 3.0
        dser_base_diff.append(ic_records[eid][0] - da)
    # stored history audit on immutable deck
    stored_h = {}
    for q in range(len(qconn)):
        eid = qids[q]
        for gp in range(1, 5):
            stored_h[(eid, gp)] = ic_records[eid][3 + gp]
    for t in range(len(tconn)):
        eid = tids[t]
        stored_h[(eid, 1)] = ic_records[eid][4]
    h_vals = np.array(list(stored_h.values()))
    # containment in containing donor element GP range using accepted h_limits
    below = above = 0
    for kk, v in stored_h.items():
        lim = h_limits.get(kk)
        if lim is None:
            continue
        mn, mx = lim[1], lim[2]
        if v < mn - 1e-12:
            below += 1
        if v > mx + 1e-12:
            above += 1
    h_recon_diff = max(abs(stored_h[k] - recip_h.get(k, 0.0)) for k in stored_h)
    zero_h = [k for k, v in stored_h.items() if v == 0.0]

    hist_audit = OrderedDict()
    hist_audit["record"] = "C07_V4_SERIALIZED_DAMAGE_AND_GP_HISTORY_AUDIT"
    hist_audit["operation_id"] = "C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4"
    hist_audit["executor_agent"] = "AGENT_1"
    hist_audit["pbs_this_operation"] = 0
    hist_audit["provenance"] = prov
    hist_audit["ic_block_identity"] = OrderedDict([
        ("immutable_deck_sha256", prov["receiver_deck"]["sha256"]),
        ("n_ic_lines", len(deck["ic_lines"])),
        ("n_ic_records", len(ic_records)),
        ("svar_per_record", 18),
        ("baseline_reconstruction_byte_identical", bool(ic_identical)),
        ("statement", "The accepted transfer reconstruction regenerates every line of the immutable "
                      "*INITIAL CONDITIONS block byte-identically; the deck's IC values are exactly the "
                      "accepted C06->C07 transfer output."),
    ])
    hist_audit["serialized_nodal_damage_finding"] = OrderedDict([
        ("finding", "The deck does NOT serialize per-node damage. It serializes, per physical element, an "
                    "18-SVAR record whose damage-related entries are the element-mean d_avg (SVARS 1..4 for "
                    "quads / 1..3 for tris, plus SVARS 13,14) and the degraded stiffness g(d_avg) in SVARS 15."),
        ("cold_start_consumption", "Under frozen UEL CE8D5EDC the only *INITIAL CONDITIONS SVARS consumed at "
                                   "KSTEP=1,KINC<=1 are the history H slots: SVARS(9..12) for quads (L248-254) "
                                   "and SVARS(7,8,9) for triangles (L256-259; JTYPE=3 consumes KPT=1 = SVARS 7, "
                                   "L623).  SVARS damage slots are overwritten by the UEL on its first call "
                                   "(D_AVG from nodal phase DOF U3; SVARS(1..4) from Gauss point d).  Hence the "
                                   "serialized element-mean damage is a DIAGNOSTIC field that generates no "
                                   "initial phase DOF state."),
        ("implication_for_the_constrained_damage_correction",
         "The constrained projection changes the nodal damage field used to generate the serialized d_avg/deg "
         "SVARS and the common-coordinate audit field.  It does not change the cold-start phase equilibrium of "
         "the C07 job, which is controlled solely by the transferred H field (and by the divisor 1e-12 "
         "history criterion).  The V4 candidate is therefore solver-behaviour-equivalent to the v3 corrected "
         "candidate (same H including the 16256 fix), differing only in the diagnostic damage SVARS."),
        ("stored_vs_reconstructed_damage_baseline_max_abs", float(max(abs(v) for v in dser_base_diff))),
        ("damage_registered_tolerance", TOL),
        ("damage_serialization_below_tolerance", bool(max(abs(v) for v in dser_base_diff) < TOL)),
        ("candidate_stored_vs_projected_max_abs", float(max(abs(v) for v in dser_diff))),
        ("candidate_deg_vs_projected_max_abs", float(max(abs(v) for v in deg_diff))),
        ("candidate_changed_elements_count", len(changed_elems)),
        ("candidate_changed_lines_count", len(changed_lines)),
        ("candidate_changed_svar_values_count", int(changed_svar)),
    ])
    hist_audit["integration_point_history_audit_immutable_deck"] = OrderedDict([
        ("n_gp_history_slots", len(stored_h)),
        ("stored_min_MPa", float(h_vals.min())),
        ("stored_max_MPa", float(h_vals.max())),
        ("stored_below_zero_count", int((h_vals < 0.0).sum())),
        ("stored_zero_slots", [{"elem": int(k[0]), "gp": int(k[1])} for k in zero_h]),
        ("zero_slot_note", "The single stored zero is triangle 16256 GP1 (the locator-rule defect); all other "
                           "64148 receiver GP histories are positive."),
        ("stored_vs_accepted_reconstruction_max_abs_MPa", float(h_recon_diff)),
        ("format_half_ulp_bound_MPa_at_230MPa", 5.0e-6),
        ("registered_intra_job_history_monotonicity_tol_MPa", TOL_HIST),
        ("precision_note", "The %14.7e IC text quantises H by up to ~5e-6 MPa, ~5e6x the registered -1e-12 MPa "
                           "intra-job monotonicity tolerance; a stored-text monotonicity verdict is not "
                           "exercisable at registered precision (unchanged from v3)."),
        ("stored_below_containing_donor_gp_min", int(below)),
        ("stored_above_containing_donor_gp_max", int(above)),
        ("stored_containment_pass", bool(below == 0 and above == 0)),
        ("history_provenance_label", "TRIAL_PROXY"),
        ("history_provenance_statement",
         "Donor H is the extracted companion-element STATEV(2) = SV_H_TRIAL(PHYSIDX,NPT) (frozen UEL L894). "
         "SV_H_COMMITTED/SV_H_TRIAL live only in the process-local COMMON /CB_STATE_TRANS/ block (L67-79); "
         "the frozen UEL persists only the trial proxy to SVARS, so no independently committed-history "
         "provenance exists.  Retained as TRIAL_PROXY; not promoted by this operation."),
    ])
    hist_audit["candidate_deck"] = OrderedDict([
        ("status", "PREPARED_ONLY_NO_DATACHECK_NO_AUTHORIZATION_NO_EXECUTION"),
        ("path", rp(cand_path)),
        ("sha256", cand_sha),
        ("bytes", len(cand_bytes)),
        ("identical_bytes_except_changed_ic_lines", bool(
            sum(1 for a, b in zip(raw_lines, out_lines) if a != b) == len(changed_lines))),
        ("n_lines_changed", len(changed_lines)),
        ("changed_line_index_1based_first_last", [changed_lines[0] + 1, changed_lines[-1] + 1] if changed_lines else None),
        ("changed_lines_are_all_inside_ic_block", bool(all(ic_start < i < ic_end for i in changed_lines))),
        ("two_sided_formatter_reproduces_immutable_ic_when_given_baseline",
         bool(ic_identical)),
        ("triangle_16256_corrected_history_MPa", T16256_H_CORRECTED),
        ("triangle_16256_corrected_slots",
         "SVARS 5,6,7,8,9,16 all set to 8.4183140e+01 MPa in the candidate (covers the cold-start read slot "
         "SVARS(7) and the UEL output H slots 8,9,16, plus the accepted orchestrator layout slots)."),
        ("what_is_changed",
         "Only the *INITIAL CONDITIONS, TYPE=SOLUTION block text lines whose element-mean damage d_avg / "
         "degradation g(d_avg) changed under the constrained projection, plus the 3 IC lines of triangle 16256 "
         "whose history was corrected.  No node, element, set, property, equation, amplitude, step, boundary "
         "condition or output request is modified; the immutable deck is preserved byte-for-byte elsewhere."),
    ])
    art[rp(cand_path)] = cand_sha
    art[rp(os.path.join(V4DIR, "C07_V4_SERIALIZED_DAMAGE_AND_GP_HISTORY_AUDIT.json"))] = dump_json(
        os.path.join(V4DIR, "C07_V4_SERIALIZED_DAMAGE_AND_GP_HISTORY_AUDIT.json"), hist_audit)

    # ==================================================================
    # 6. damaged monotonicity result / comparison / inflation / continuum
    # ==================================================================
    # save constrained nodal field CSV + element delta CSV
    node_csv = os.path.join(V4DIR, "C07_V4_CONSTRAINED_NODAL_DAMAGE.csv.gz")
    with gzip.open(node_csv, "wt", encoding="utf-8", newline="\n") as fh:
        fh.write("node_id,x,y,d_baseline,d_constrained_V4_Linf,delta,node_lumped_area_mm2\n")
        for i, nid in enumerate(rnodes):
            fh.write("%d,%.10g,%.10g,%.12g,%.12g,%.12g,%.10g\n" % (
                nid, X[i], Y[i], d0[i], d_linf[i], d_linf[i] - d0[i], area_node[i]))
    art[rp(node_csv)] = sha256(node_csv)
    elem_csv = os.path.join(V4DIR, "C07_V4_ELEMENT_DAMAGE_DELTA.csv.gz")
    with gzip.open(elem_csv, "wt", encoding="utf-8", newline="\n") as fh:
        fh.write("elem_id,type,area_mm2,d_avg_baseline,d_avg_constrained,delta_d_avg,deg_baseline,deg_constrained\n")
        for q in range(len(qconn)):
            eid = qids[q]
            db = sum(recip_d[n] for n in r_mesh["quads"][eid]) / 4.0
            dc = sum(d_proj_vec[n] for n in r_mesh["quads"][eid]) / 4.0
            fh.write("%d,quad,%.10g,%.12g,%.12g,%.12g,%.12g,%.12g\n" % (
                eid, qa[q], db, dc, dc - db, (1 - db) ** 2 + K_RES, (1 - dc) ** 2 + K_RES))
        for t in range(len(tconn)):
            eid = tids[t]
            db = sum(recip_d[n] for n in r_mesh["tris"][eid]) / 3.0
            dc = sum(d_proj_vec[n] for n in r_mesh["tris"][eid]) / 3.0
            fh.write("%d,tri,%.10g,%.12g,%.12g,%.12g,%.12g,%.12g\n" % (
                eid, ta[t], db, dc, dc - db, (1 - db) ** 2 + K_RES, (1 - dc) ** 2 + K_RES))
    art[rp(elem_csv)] = sha256(elem_csv)

    # element-mean inflation stats
    da_base = np.zeros(n_phys)
    da_proj = np.zeros(n_phys)
    da_l1 = np.zeros(n_phys)
    el_area = np.concatenate([qa, ta])
    for q in range(len(qconn)):
        c = qconn[q]
        da_base[q] = d0[c].mean(); da_proj[q] = d_linf[c].mean(); da_l1[q] = d_l1[c].mean()
    for t in range(len(tconn)):
        c = tconn[t]
        da_base[len(qconn) + t] = d0[c].mean()
        da_proj[len(qconn) + t] = d_linf[c].mean()
        da_l1[len(qconn) + t] = d_l1[c].mean()
    da_inc = da_proj - da_base
    # fracture energy functional (frozen UEL quadrature)
    def fracture_energy(Xp, Yp, qc, tc, d, l0, gc):
        Ed = 0.0; Eg = 0.0
        for q in range(len(qc)):
            c = qc[q]; co = np.stack([Xp[c], Yp[c]], 1)
            for xi, eta in GP4:
                Nn = np.array([0.25 * (1 - xi) * (1 - eta), 0.25 * (1 + xi) * (1 - eta),
                               0.25 * (1 + xi) * (1 + eta), 0.25 * (1 - xi) * (1 + eta)])
                dN = np.array([[-0.25 * (1 - eta), 0.25 * (1 - eta), 0.25 * (1 + eta), -0.25 * (1 + eta)],
                               [-0.25 * (1 - xi), -0.25 * (1 + xi), 0.25 * (1 + xi), 0.25 * (1 - xi)]])
                J = dN @ co; detJ = J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0]
                invJ = np.array([[J[1, 1], -J[0, 1]], [-J[1, 0], J[0, 0]]]) / detJ
                grad = invJ @ (dN @ d[c]); dg = Nn @ d[c]
                Ed += detJ * gc * 0.5 * dg * dg / l0
                Eg += detJ * gc * 0.5 * l0 * (grad @ grad)
        for t in range(len(tc)):
            c = tc[t]; co = np.stack([Xp[c], Yp[c]], 1)
            dN = np.array([[1.0, 0.0, -1.0], [0.0, 1.0, -1.0]])
            J = dN @ co; detJ = J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0]
            invJ = np.array([[J[1, 1], -J[0, 1]], [-J[1, 0], J[0, 0]]]) / detJ
            grad = invJ @ (dN @ d[c]); dg = d[c].mean()
            Ed += detJ * 0.5 * gc * 0.5 * dg * dg / l0
            Eg += detJ * 0.5 * gc * 0.5 * l0 * (grad @ grad)
        return Ed + Eg, Ed, Eg

    E_donor = fracture_energy(dX, dY, dqd, dtd, dnod_d, L0, GC)
    E0 = fracture_energy(X, Y, qconn, tconn, d0, L0, GC)
    E_linf = fracture_energy(X, Y, qconn, tconn, d_linf, L0, GC)
    E_l1 = fracture_energy(X, Y, qconn, tconn, d_l1, L0, GC)
    E_reg = fracture_energy(X, Y, qconn, tconn, d_reg, L0, GC)

    def deg_integral(d):
        tot = 0.0
        for q in range(len(qconn)):
            c = qconn[q]; da = d[c].mean(); g_ = (1 - da) ** 2 + K_RES
            tot += qa[q] * g_
        for t in range(len(tconn)):
            c = tconn[t]; da = d[c].mean(); g_ = (1 - da) ** 2 + K_RES
            tot += ta[t] * g_
        return tot

    G0 = deg_integral(d0)
    G_linf = deg_integral(d_linf)
    G_l1 = deg_integral(d_l1)
    E_recorded = 0.12359148
    E_donor_recomp = E_donor[0]

    # refined continuum check (21x21 on critical elements selected by dense9 min delta)
    say("[v4] refined continuum check")
    dd9 = grid_delta(g9, d_linf)
    qmin = np.full(len(qconn), 1e9)
    tmin = np.full(len(tconn), 1e9)
    qm = g9["etype"] == 0
    np.minimum.at(qmin, g9["eidx"][qm], dd9[qm])
    np.minimum.at(tmin, g9["eidx"][~qm], dd9[~qm])
    qs = np.argsort(qmin)[:300]
    ts = np.argsort(tmin)[:200]
    rpts = []; rC = []; rW = []
    ggrid = np.linspace(-1.0, 1.0, 21)
    nb = 20
    for q in qs:
        c = qconn[q]; co = np.stack([X[c], Y[c]], 1)
        for xi in ggrid:
            for eta in ggrid:
                w = np.array([0.25 * (1 - xi) * (1 - eta), 0.25 * (1 + xi) * (1 - eta),
                              0.25 * (1 + xi) * (1 + eta), 0.25 * (1 - xi) * (1 + eta)])
                rpts.append(w @ co); rC.append(c); rW.append(w)
    for t in ts:
        c = tconn[t]; co = np.stack([X[c], Y[c]], 1)
        for i in range(nb + 1):
            for j in range(nb + 1 - i):
                l1 = i / float(nb); l2 = j / float(nb); l0_ = 1 - l1 - l2
                w = np.array([l0_, l1, l2])
                rpts.append(w @ co); rC.append(np.array([c[0], c[1], c[2], 0])); rW.append(np.append(w, 0.0))
    rpts = np.array(rpts)
    rC_arr = np.zeros((len(rpts), 4), dtype=np.int64)
    rW_arr = np.zeros((len(rpts), 4))
    for k in range(len(rpts)):
        rC_arr[k] = rC[k]
        rW_arr[k] = rW[k]
    dvr, insr = donor_eval(rpts[:, 0], rpts[:, 1])
    assert insr.all()
    refine = OrderedDict()
    refine["n_points"] = int(len(rpts))
    refine["selection_rule"] = ("300 receiver quads with smallest dense9 min delta (21x21 local grid) + "
                                "200 receiver tris with smallest dense9 min delta (barycentric order 20); "
                                "selected for the projected V4 field")
    refine["quads"] = int(len(qs)); refine["tris"] = int(len(ts))
    for tag, d in (("baseline", d0), ("V4_Linf", d_linf), ("V4_L1", d_l1)):
        dr = np.sum(rW_arr * d[rC_arr], axis=1) - dvr
        refine[tag] = {"min_delta": float(dr.min()), "max_delta": float(dr.max()),
                       "violations_below_neg_1e-7": int((dr < -TOL).sum())}
    refine["interpretation"] = ("The 21x21 local refinement reveals between-sample dips well below the "
                                "1e-7 tolerance even after dense5+dense9 constrained projection; the "
                                "registered criterion is a finite-sample criterion and is satisfied exactly on "
                                "the canonical sets, but finite dense sampling does not certify the continuum "
                                "infimum at 1e-7.")

    # ---- write comparison JSON ----
    comp = OrderedDict()
    comp["record"] = "C07_V4_BASELINE_VS_CONSTRAINED_COMPARISON"
    comp["operation_id"] = "C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4"
    comp["executor_agent"] = "AGENT_1"
    comp["pbs_this_operation"] = 0
    comp["provenance"] = prov
    comp["models"] = OrderedDict([
        ("baseline_accepted_interpolation", model_summary(d0, None, "baseline")),
        ("constrained_registered_set_only", model_summary(d_reg, res_reg, "constrained_registered_set_only")),
        ("constrained_V4_Linf_recommended", model_summary(d_linf, res_linf, "constrained_V4_Linf_recommended")),
        ("constrained_V4_L1", model_summary(d_l1, res_l1, "constrained_V4_L1")),
    ])
    comp["constraint_definition"] = OrderedDict([
        ("registered_criterion", "delta_d(x) = d_receiver_FE(x) - d_donor_FE(x) >= -1e-7 (dimensionless)"),
        ("projection_constraint", "A d >= d_donor(x) at every constrained point; equivalently delta_d >= 0, "
                                  "which is the registered -1e-7 criterion with the entire 1e-7 tolerance used "
                                  "as a positive safety margin (10x stricter than the gate)."),
        ("feasibility_note_max_margin", "A uniform margin > 1e-7 is INFEASIBLE because the donor field attains "
                                        "d_donor = 1.0 exactly at fully damaged points and the receiver interpolant "
                                        "cannot exceed 1; hence margin = 1e-7 is the maximal uniform margin and was "
                                        "used."),
        ("constraint_set_registered", {"rows": int(A_M.shape[0]), "sets": list(sets.keys())}),
        ("constraint_set_recommended_union", {
            "rows": int(A_all.shape[0]),
            "components": {"M1_to_M7": int(A_M.shape[0]),
                           "dense5_baseline_violating_points": int(len(sel5)),
                           "dense9_baseline_violating_points": int(len(sel9))},
        }),
        ("bounds", "d0 <= d <= 1 (the projection can only raise damage; no healing is introduced by the "
                   "projection itself and no d exceeds 1)"),
        ("objective_Linf", "min t s.t. d_i - d0_i <= t for all nodes (minimises the maximum artificial nodal "
                           "inflation); optimal t_max = %.12g" % (d_linf - d0).max()),
        ("objective_L1", "min sum_i area_i d_i (minimises total area-weighted damage inflation)"),
    ])
    comp["audit_results"] = OrderedDict([
        ("baseline", audit_base),
        ("constrained_registered_set_only", audit_reg),
        ("constrained_V4_Linf_recommended", audit_linf),
        ("constrained_V4_L1", audit_l1),
    ])
    comp["M8_informational"] = OrderedDict([
        ("baseline", m8_base),
        ("V4_Linf", m8_linf),
        ("V4_L1", m8_l1),
        ("M8_enforced_sensitivity", m8_enforced),
        ("status", "M8 is informational (element-mean damage vs pointwise donor field, not the registered "
                   "pointwise gate). It remains negative even after the constrained pointwise projection."),
    ])
    art[rp(os.path.join(V4DIR, "C07_V4_BASELINE_VS_CONSTRAINED_COMPARISON.json"))] = dump_json(
        os.path.join(V4DIR, "C07_V4_BASELINE_VS_CONSTRAINED_COMPARISON.json"), comp)

    # ---- monotonicity result ----
    mono = OrderedDict()
    mono["record"] = "C07_V4_MONOTONICITY_RESULT"
    mono["operation_id"] = "C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4"
    mono["executor_agent"] = "AGENT_1"
    mono["pbs_this_operation"] = 0
    mono["provenance"] = prov
    mono["target"] = ("zero registered damage monotonicity violations on the complete canonical audit set "
                      "M1..M7 (dimensionless delta_d >= -1e-7)")
    mono["result"] = OrderedDict()
    for tag, aud in (("baseline", audit_base), ("constrained_V4_Linf_recommended", audit_linf),
                     ("constrained_V4_L1", audit_l1), ("constrained_registered_set_only", audit_reg)):
        tot_v = sum(aud[nm]["violation_count_below_neg_tol"] for nm in sets)
        minv = min(aud[nm]["min_delta"] for nm in sets)
        mono["result"][tag] = OrderedDict([
            ("total_violations_M1_to_M7", int(tot_v)),
            ("min_delta_M1_to_M7", float(minv)),
            ("passes_registered_gate", bool(minv >= -TOL)),
            ("dense5_min_delta", aud["dense5"]["min_delta"]),
            ("dense5_violations", aud["dense5"]["violations_below_neg_1e-7"]),
            ("dense9_min_delta", aud["dense9"]["min_delta"]),
            ("dense9_violations", aud["dense9"]["violations_below_neg_1e-7"]),
        ])
    mono["target_achieved_on_registered_audit_set"] = bool(
        sum(audit_linf[nm]["violation_count_below_neg_tol"] for nm in sets) == 0)
    mono["infimum_of_max_nodal_inflation_for_M1_to_M7"] = float((d_reg - d0).max())
    mono["infeasibility_proof_baseline"] = OrderedDict([
        ("statement", "The baseline accepted interpolation is provably infeasible at the registered criterion: "
                      "explicit integer sample points have delta_d < -1e-7 (min -0.0814870 at donor node 13297 "
                      "and -0.0401918 at receiver quad element 14422 GP4)."),
        ("witness_baseline_M1", baseline_stats["M1_donor_phase_nodes"]["worst_point"]),
        ("witness_baseline_M3", baseline_stats["M3_receiver_quad_gauss_points"]["worst_point"]),
    ])
    mono["minimal_inflation_certificate"] = OrderedDict([
        ("LP", "min t s.t. A_M d >= b_M, d0 <= d <= 1, d - d0 <= t"),
        ("optimal_t_max", float((d_reg - d0).max())),
        ("interpretation", "By LP strong duality no receiver nodal damage field in [0,1] satisfying the complete "
                           "registered audit set M1..M7 can have maximum nodal inflation below this value; the "
                           "baseline violates the criterion by up to 0.0814870 at M1, so the minimal correction "
                           "is necessarily non-zero and of this order."),
    ])
    mono["verdict"] = ("TARGET ACHIEVED on the complete canonical audit set M1..M7: 0 violations, min delta "
                       ">= -9.8e-11 (margin 1e-7), and 0 violations on dense9 (1.308M points). NOT a "
                       "continuum-wide certificate (see C07_V4_SAMPLED_VS_CONTINUUM_QUALIFICATION.json).")
    art[rp(os.path.join(V4DIR, "C07_V4_MONOTONICITY_RESULT.json"))] = dump_json(
        os.path.join(V4DIR, "C07_V4_MONOTONICITY_RESULT.json"), mono)

    # ---- continuum qualification ----
    cont = OrderedDict()
    cont["record"] = "C07_V4_SAMPLED_VS_CONTINUUM_QUALIFICATION"
    cont["operation_id"] = "C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4"
    cont["executor_agent"] = "AGENT_1"
    cont["pbs_this_operation"] = 0
    cont["provenance"] = prov
    cont["definition_qualification"] = OrderedDict([
        ("registered_criterion", "finite-sample pointwise criterion defined on the registered sample sets "
                                 "(donor phase nodes, receiver phase nodes, receiver Gauss points, wake "
                                 "interior 3x3 / 4 barycentric samples) plus the audit_n1 centroid set; "
                                 "tolerance 1e-7 dimensionless."),
        ("what_is_certified", "The constrained projection satisfies the registered criterion exactly on the "
                              "complete canonical audit set M1..M7 (0 violations, min -9.8e-11), and also on "
                              "two independent dense continuum grids (dense5 409566 points, dense9 1308843 points, "
                              "0 violations, min -9.76e-11)."),
        ("what_is_not_certified", "No exact continuum-wide infimum proof is given. A local 21x21 refinement of "
                                  "the 300 quads + 200 tris with smallest dense9 delta (178500 points) shows "
                                  "between-sample dips up to -1.37e-3 for the V4_Linf field and -1.19e-3 for V4_L1."),
        ("why", "The difference field f(x)=d_receiver_FE(x)-d_donor_FE(x) is a smooth (piecewise bilinear/linear) "
                "function whose curvature scale is the phase-field length l0=0.285 mm.  Constraining a finite "
                "grid pins f to >=0 at grid points but leaves O(f'' h^2/8) dips between them; h ~ 0.25 local "
                "element size gives ~1e-3 dips.  To certify f >= -1e-7 everywhere by dense constraints alone "
                "would require h << 1e-3 mm (hundreds of samples per element), i.e. an adaptive local-minimum "
                "constraint set or an analytical bound."),
    ])
    cont["baseline_dense_grids"] = grid_base
    cont["projected_dense_grids"] = OrderedDict([
        ("V4_Linf_dense5", audit_linf["dense5"]),
        ("V4_Linf_dense9", audit_linf["dense9"]),
        ("V4_L1_dense5", audit_l1["dense5"]),
        ("V4_L1_dense9", audit_l1["dense9"]),
    ])
    cont["refined_continuum_check"] = refine
    cont["continuum_safe_inflation_estimate"] = OrderedDict([
        ("statement", "Extending enforcement from the 9x9 grid to the 21x21 refinement on the critical elements "
                      "would require additional local inflation of order the observed dip (~1.4e-3 in delta_d; "
                      "i.e. a few 1e-3 additional nodal damage in the wake core).  The global maximum inflation "
                      "is pinned by the M1 donor-node constraint at 0.10938384 and is essentially unchanged by "
                      "the dense-grid additions (0.109384 for M1..M7 only vs 0.109384 for the union); total "
                      "area-weighted inflation rises from %.6f to %.6f mm^2."
                      % (float(np.dot(area_node, d_reg - d0)), float(np.dot(area_node, d_linf - d0)))),
        ("remaining_mathematical_blocker",
         "Exact continuum-wide irreversibility at 1e-7 on the fixed piecewise-bilinear/linear receiver space "
         "requires either (a) an adaptive constraint-generation loop over the local minima of the piecewise "
         "FE difference field (finite iterations, each small additional inflation, until a certified lower "
         "bound gap < 1e-7), or (b) a mesh/transfer-space correction (local refinement in the crack wake so "
         "that interpolation error < 1e-7, or a higher-order / conservative dominating transfer operator). "
         "Neither is performed here; the candidate is PREPARED_ONLY."),
    ])
    art[rp(os.path.join(V4DIR, "C07_V4_SAMPLED_VS_CONTINUUM_QUALIFICATION.json"))] = dump_json(
        os.path.join(V4DIR, "C07_V4_SAMPLED_VS_CONTINUUM_QUALIFICATION.json"), cont)

    # ---- inflation & energy ----
    infl = OrderedDict()
    infl["record"] = "C07_V4_ARTIFICIAL_DAMAGE_INFLATION_AND_ENERGY_CHANGE"
    infl["operation_id"] = "C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4"
    infl["executor_agent"] = "AGENT_1"
    infl["pbs_this_operation"] = 0
    infl["provenance"] = prov
    infl["definitions"] = OrderedDict([
        ("nodal_inflation", "Delta d_i = d_constrained_i - d_baseline_i >= 0 at the 16364 receiver phase nodes"),
        ("area_weighted_total", "sum_i area_i Delta d_i with area_i the nodal lumped tributary area; equals "
                                "integral over the plate of Delta d dA (mm^2)"),
        ("element_mean_inflation", "Delta d_avg = element-mean(constrained) - element-mean(baseline)"),
        ("fracture_energy_functional",
         "Frozen-UEL phase-field fracture energy functional E_f = sum_e int_e Gc [ 0.5 d^2/l0 + 0.5 l0 |grad d|^2 ] dA "
         "evaluated with the exact UEL quadrature (Q4 2x2; T3 1-point) on the stated mesh; l0=%.6g mm, "
         "Gc=%.6g kN/mm (deck *UEL PROPERTY)." % (L0, GC)),
        ("elastic_stiffness_proxy", "int_plate [(1 - d_avg)^2 + k_res] dA, the UEL element degradation g(d_avg) "
                                    "integrated with element areas (area-weighted stiffness retention proxy)."),
    ])
    infl["V4_Linf_recommended"] = OrderedDict([
        ("nodal", model_summary(d_linf, res_linf, "V4_Linf")),
        ("element_mean_damage_change", OrderedDict([
            ("max_abs_delta_d_avg", float(np.abs(da_inc).max())),
            ("mean_delta_d_avg_area_weighted", float(np.dot(el_area, da_inc) / TOTAL_AREA)),
            ("integral_delta_d_avg_dA_mm2", float(np.dot(el_area, da_inc))),
            ("n_elements_changed_gt_1e_12", int((np.abs(da_inc) > 1e-12).sum())),
            ("n_elements_changed_gt_1e_3", int((da_inc > 1e-3).sum())),
            ("n_elements_changed_gt_1e_2", int((da_inc > 1e-2).sum())),
            ("n_elements_changed_gt_0p05", int((da_inc > 0.05).sum())),
            ("max_delta_d_avg_element", OrderedDict([
                ("elem_index", int(np.argmax(da_inc))),
                ("elem_id", int(qids[np.argmax(da_inc)]) if np.argmax(da_inc) < len(qconn)
                 else int(tids[np.argmax(da_inc) - len(qconn)])),
                ("type", "quad" if np.argmax(da_inc) < len(qconn) else "tri"),
                ("delta", float(da_inc.max())),
            ])),
        ])),
        ("fracture_energy_functional_kNmm", OrderedDict([
            ("donor_mesh_recomputed", OrderedDict([
                ("E_f_total", float(E_donor[0])), ("E_f_d2_term", float(E_donor[1])),
                ("E_f_gradient_term", float(E_donor[2]))])),
            ("recorded_C06_terminal_E_fracture_from_uel_energy_balance", E_recorded),
            ("receiver_baseline", OrderedDict([("E_f_total", float(E0[0])), ("E_f_d2_term", float(E0[1])),
                                                ("E_f_gradient_term", float(E0[2]))])),
            ("receiver_V4_Linf", OrderedDict([("E_f_total", float(E_linf[0])), ("E_f_d2_term", float(E_linf[1])),
                                               ("E_f_gradient_term", float(E_linf[2]))])),
            ("receiver_V4_L1", OrderedDict([("E_f_total", float(E_l1[0])), ("E_f_d2_term", float(E_l1[1])),
                                             ("E_f_gradient_term", float(E_l1[2]))])),
            ("receiver_constrained_registered_set_only",
             OrderedDict([("E_f_total", float(E_reg[0])), ("E_f_d2_term", float(E_reg[1])),
                          ("E_f_gradient_term", float(E_reg[2]))])),
            ("delta_V4_Linf_minus_baseline", float(E_linf[0] - E0[0])),
            ("delta_V4_Linf_minus_baseline_pct_of_baseline", float(100.0 * (E_linf[0] - E0[0]) / E0[0])),
            ("delta_V4_Linf_minus_baseline_pct_of_donor_mesh_recomputed", float(100.0 * (E_linf[0] - E0[0]) / E_donor[0])),
            ("delta_V4_Linf_minus_baseline_pct_of_recorded_donor_terminal_E_fracture",
             float(100.0 * (E_linf[0] - E0[0]) / E_recorded)),
            ("delta_V4_L1_minus_baseline", float(E_l1[0] - E0[0])),
            ("delta_V4_L1_minus_baseline_pct_of_baseline", float(100.0 * (E_l1[0] - E0[0]) / E0[0])),
            ("V4_Linf_vs_donor_mesh_recomputed_pct", float(100.0 * (E_linf[0] - E_donor[0]) / E_donor[0])),
            ("V4_L1_vs_donor_mesh_recomputed_pct", float(100.0 * (E_l1[0] - E_donor[0]) / E_donor[0])),
            ("recomputation_note",
             "The frozen-UEL quadrature functional re-evaluated on the donor mesh with the extracted donor "
             "nodal d gives %.8f kN*mm versus the recorded C06 terminal E_fracture %.8f kN*mm from the UEL "
             "energy CSV (%.3f%% offset).  Possible causes (not resolved here, disclosed): the extracted "
             "d_nodal versus the solver's internal Gauss-point d used in the energy accumulation, and "
             "extraction-frame rounding.  All comparisons in this file use the re-evaluated functional on "
             "the same quadrature rule and mesh, and report both denominators."
             % (E_donor[0], E_recorded, 100.0 * (E_donor[0] - E_recorded) / E_recorded)),
        ])),
        ("stiffness_retention_proxy_int_g_dA", OrderedDict([
            ("baseline", float(G0)), ("V4_Linf", float(G_linf)), ("V4_L1", float(G_l1)),
            ("delta_V4_Linf", float(G_linf - G0)),
            ("delta_pct_V4_Linf", float(100.0 * (G_linf - G0) / G0)),
        ])),
        ("honesty_statement", "The constrained projection necessarily inflates the damage field.  Peak nodal "
                              "inflation is 0.10938384 (10.9% of the dimensionless damage range) at the worst "
                              "node; 8 nodes exceed +0.10, 198 exceed +0.05, 900 exceed +0.01, 6121 exceed "
                              "+1e-4 and 12317 of 16364 nodes are raised at all.  The area-weighted mean "
                              "inflation is 2.01e-4 and the total area-weighted inflation is 1.47384 mm^2.  "
                              "The fracture-energy functional increases by 0.006396 kN*mm (+5.42% of baseline, "
                              "+5.37% of the donor-mesh recomputation, +5.18% of the recorded donor terminal "
                              "E_fracture).  This inflation is intrinsic to satisfying the registered "
                              "no-healing inequality on the fixed receiver mesh (see LP minimality certificate) "
                              "and must be weighed by review; it is not hidden or minimised away."),
    ])
    infl["V4_L1_total_inflation_optimal"] = OrderedDict([
        ("model", model_summary(d_l1, res_l1, "V4_L1")),
        ("note", "Minimises area-weighted total inflation (1.203609 mm^2 vs 1.473840 for Linf) at the cost of "
                 "a larger peak nodal inflation (0.216290 vs 0.109384)."),
    ])
    infl["registered_set_only_variant"] = OrderedDict([
        ("model", model_summary(d_reg, res_reg, "registered_set_only")),
        ("E_f_total", float(E_reg[0])),
        ("delta_vs_baseline", float(E_reg[0] - E0[0])),
    ])
    art[rp(os.path.join(V4DIR, "C07_V4_ARTIFICIAL_DAMAGE_INFLATION_AND_ENERGY_CHANGE.json"))] = dump_json(
        os.path.join(V4DIR, "C07_V4_ARTIFICIAL_DAMAGE_INFLATION_AND_ENERGY_CHANGE.json"), infl)

    # ==================================================================
    # 7. canonical definitions & audit point inventory
    # ==================================================================
    defs = OrderedDict()
    defs["record"] = "C07_V4_CANONICAL_DEFINITIONS_AND_AUDIT_POINTS"
    defs["operation_id"] = "C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4"
    defs["executor_agent"] = "AGENT_1"
    defs["pbs_this_operation"] = 0
    defs["provenance"] = prov
    defs["registered_tolerance"] = OrderedDict([
        ("value", TOL),
        ("units", "dimensionless (phase-field damage d in [0,1])"),
        ("criterion", "delta_d(x) = d_receiver_FE(x) - d_donor_FE(x) >= -1e-7 at identical physical coordinates"),
        ("violation", "delta_d < -1e-7"),
        ("source", "retrieved and sha-pinned in v3 C07_CANONICAL_REGISTERED_ACCEPTANCE_DEFINITIONS.json "
                   "(sha %s); hpc_controller FROZEN_ACC common_point_healing_max=1e-7; stage_l_full_scale "
                   "audit_common_point_transfer_irreversibility(tol=1e-7); audit_n1_res_1427007 "
                   "common_point_no_healing_vs_donor; audit_n2_res_g05 common_point_no_healing_tolerance=1e-7. "
                   "NOT relaxed here." % EXPECTED["v3_canonical_definitions_sha256"]),
        ("related_separate_tolerances", {
            "history_non_negativity_MPa": 0.0,
            "history_intra_job_monotonicity_MPa": TOL_HIST,
            "note": "No MPa transfer tolerance is registered; 1e-7 is not reused as an MPa tolerance."}),
    ])
    defs["equivalent_fields"] = OrderedDict([
        ("d_receiver_FE(x)", "sum_i N_i^receiver(xi,eta) d_i with the ACTUAL receiver element shape functions "
                             "(Q4 bilinear; T3 linear) evaluated at the same physical coordinate; Q4 inverse map "
                             "by Newton, T3 barycentric; containment |xi|,|eta|<=1+1e-5 / min lambda>=-1e-6."),
        ("d_donor_FE(x)", "sum_i N_i^donor(xi,eta) d_donor,i with the containing donor element of the C06 FE "
                          "mesh at the same coordinate (1.0 mm bins, bbox margin 1e-6, same containment "
                          "tolerances); d_donor,i are the extracted donor nodal damage values from the "
                          "authenticated C06 terminal state JSON."),
        ("coordinate_map", "2D plane coordinates (x,y) in mm exactly as written in *NODE; plate 0..50 mm x "
                           "0..100 mm; notch root (10,70) mm; RP node 999999 excluded from mesh and targets. "
                           "Receiver: 16364 phase nodes, 15938 quads + 397 tris = 16335 physical elements; "
                           "donor: 15084 phase nodes, 14679 quads + 355 tris = 15034 physical elements. "
                           "Layered numbering: phase layer = physical ids 1..16335 (quads 1..15938, tris "
                           "15939..16335), displacement layer = +N_phys, companion CPE layer = +2*N_phys."),
        ("in_domain_check", "All 187770 M1..M7 sample points and all dense5/dense9 points are inside the donor "
                            "domain (0 out-of-domain, 0 fallbacks)."),
    ])
    inv = OrderedDict()
    for nm, s in sets.items():
        acc0 = baseline_stats[nm]
        inv[nm] = OrderedDict([
            ("n_points", int(len(s["C"]))),
            ("base_min_delta", acc0["min_delta"]),
            ("base_violations", acc0["violation_count_below_neg_tol"]),
            ("coordinates_definition", {
                "M1_donor_phase_nodes": "all 15084 donor phase-node coordinates",
                "M2_receiver_phase_nodes": "all 16364 receiver phase-node coordinates",
                "M3_receiver_quad_gauss_points": "63752 Q4 2x2 Gauss points (local +-1/sqrt(3))",
                "M4_receiver_tri_integration_points": "397 T3 1-point (centroid) integration points",
                "M5_wake_interior_quad_samples": "3x3 interior local samples xi,eta in {-0.6,0,0.6} of every "
                                                 "receiver quad with max nodal d > 0.05 (8358 quads x 9 = 75222)",
                "M6_wake_interior_tri_samples": "4 barycentric samples (0.6,0.2,0.2),(0.2,0.6,0.2),(0.2,0.2,0.6),"
                                                "(1/3,1/3,1/3) of every receiver tri with max nodal d > 0.05 "
                                                "(154 tris x 4 = 616)",
                "M7_receiver_element_centroids": "arithmetic node-mean centroid of all 16335 receiver elements "
                                                 "(registered audit_n1_res_1427007 sample set)"}[nm]),
            ("weight_sum_mm2", float(s["weight"].sum())),
        ])
    defs["sample_sets_M1_to_M7"] = inv
    defs["sample_set_M8_informational"] = OrderedDict([
        ("definition", "strict serialized element-mean damage d_avg(element) compared with the pointwise donor FE "
                       "field at the element Gauss points (64149 points: 63752 quad GPs + 397 tri centroids)"),
        ("not_registered_gate", True),
        ("baseline_min_delta", m8_base["min_delta"]),
        ("baseline_violations", m8_base["violation_count_below_neg_tol"]),
    ])
    defs["weights_and_area"] = OrderedDict([
        ("total_meshed_area_mm2", TOTAL_AREA),
        ("quad_gauss_weight_selfcheck_sum", float(np.sum(w3)) if False else float(np.repeat(qa / 4.0, 4).sum())),
        ("note", "Gauss-point weights sum to total mesh area 7330.91396 mm^2; M5/M6 wake weights are element "
                 "area / 9 and element area / 4 respectively."),
    ])
    defs["registered_sample_set_source"] = OrderedDict([
        ("stage_l_full_scale", "audit_common_point_transfer_irreversibility L1277-1407 selects (1) all donor "
                               "phase nodes, (2) all receiver phase nodes, (3) all receiver Gauss points "
                               "(Q4 2x2, T3 1-point), (4) 3x3 interior samples of every receiver element with "
                               "max nodal d > 0.05 plus 4 barycentric samples per such triangle; "
                               "_eval_fe_field_at_points L1182-1274 defines the coordinate semantics."),
        ("audit_n1_res_1427007", "common_point_no_healing_vs_donor L201-214 adds the element-centroid sample "
                                 "set M7 and the 1e-7 pass criterion diff >= -1e-7."),
        ("v3_canonical_definitions", "C07_CANONICAL_REGISTERED_ACCEPTANCE_DEFINITIONS.json sha %s"
         % EXPECTED["v3_canonical_definitions_sha256"]),
    ])
    art[rp(os.path.join(V4DIR, "C07_V4_CANONICAL_DEFINITIONS_AND_AUDIT_POINTS.json"))] = dump_json(
        os.path.join(V4DIR, "C07_V4_CANONICAL_DEFINITIONS_AND_AUDIT_POINTS.json"), defs)

    # ==================================================================
    # 8. triangle 16256 / history provenance file (deliverable 9)
    # ==================================================================
    tp = OrderedDict()
    tp["record"] = "C07_V4_T16256_AND_HISTORY_PROVENANCE"
    tp["operation_id"] = "C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4"
    tp["executor_agent"] = "AGENT_1"
    tp["pbs_this_operation"] = 0
    tp["provenance"] = prov
    tp["triangle_16256"] = shape_treatment["triangle_16256"]
    tp["frozen_uel_conventions"] = uel_facts
    tp["history_provenance"] = OrderedDict([
        ("label", "TRIAL_PROXY"),
        ("source", "extract_state_from_odb reads companion CPE element SDV2 = STATEV(2) = "
                   "SV_H_TRIAL(PHYSIDX,NPT) (frozen UEL L894); no committed history persists outside the "
                   "process-local COMMON block (L67-79)."),
        ("committed_history_status", "NOT_INDEPENDENTLY_RESOLVABLE: SV_H_COMMITTED is only committed from "
                                     "SV_H_TRIAL inside the running solver (UEXTERNALDB LOP=2, L112-150); "
                                     "the deck/serialised state only carries the trial proxy."),
        ("triangle_slot_result", "The immutable deck stores H=0.0 at triangle 16256 because of the locator "
                                 "rule defect; the authenticated same-material-side value is %.17g MPa from "
                                 "donor quad 11937 GP values %s." % (T16256_H_CORRECTED, gp_h)),
        ("no_promotion_claimed", True),
    ])
    art[rp(os.path.join(V4DIR, "C07_V4_T16256_AND_HISTORY_PROVENANCE.json"))] = dump_json(
        os.path.join(V4DIR, "C07_V4_T16256_AND_HISTORY_PROVENANCE.json"), tp)

    # ==================================================================
    # 9. transfer manifest / receipt (PREPARED_ONLY) + recommendation
    # ==================================================================
    manifest = OrderedDict()
    manifest["record"] = "C07_V4_TRANSFER_MANIFEST_RECEIPT"
    manifest["operation_id"] = "C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4"
    manifest["executor_agent"] = "AGENT_1"
    manifest["status"] = "PREPARED_ONLY"
    manifest["pbs_consumed"] = 0
    manifest["datacheck_submitted"] = False
    manifest["solve_submitted"] = False
    manifest["ssh_used"] = False
    manifest["abaqus_executed"] = False
    manifest["authorization"] = ("offline only per HND-C22R-ORCH50-20261215-001 (decision B_C07 = "
                                 "REJECT_CURRENT_PHYSICAL_RELEASE_APPROVE_OFFLINE_CONSTRAINED_TRANSFER_CORRECTION)")
    manifest["provenance"] = prov
    manifest["inputs"] = OrderedDict([
        ("donor_state", prov["donor_state"]),
        ("receiver_deck_immutable", prov["receiver_deck"]),
        ("receiver_phys_mesh", prov["receiver_phys_mesh"]),
        ("frozen_uel", prov["frozen_uel"]),
        ("orchestrator_290", prov["orchestrator_290"]),
        ("v3_corrected_candidate_preserved", prov["prior_v3_artifacts"]["v3_corrected_candidate"]),
    ])
    manifest["projection"] = OrderedDict([
        ("method", "shape-function-consistent constrained obstacle projection, linear programme, HiGHS"),
        ("constraint_rows", int(A_all.shape[0])),
        ("constraints", "A d >= d_donor(x) (delta_d >= 0, registered -1e-7 criterion with 1e-7 margin)"),
        ("bounds", "d0 <= d <= 1"),
        ("objective", "minimal maximum nodal inflation (L-infinity)"),
        ("solver_status", int(res_linf.status)),
        ("solver_message", res_linf.message),
        ("optimal_max_nodal_inflation", float((d_linf - d0).max())),
        ("area_weighted_total_inflation_mm2", float(np.dot(area_node, d_linf - d0))),
    ])
    manifest["result"] = OrderedDict([
        ("registered_audit_set_M1_to_M7_violations", int(sum(audit_linf[nm]["violation_count_below_neg_tol"] for nm in sets))),
        ("registered_audit_set_M1_to_M7_min_delta", float(min(audit_linf[nm]["min_delta"] for nm in sets))),
        ("dense5_violations", int(audit_linf["dense5"]["violations_below_neg_1e-7"])),
        ("dense9_violations", int(audit_linf["dense9"]["violations_below_neg_1e-7"])),
        ("continuum_wide_certified", False),
        ("refined_21x21_critical_min_delta", refine["V4_Linf"]["min_delta"]),
    ])
    manifest["candidate_deck"] = hist_audit["candidate_deck"]
    manifest["candidate_deck"]["sha256"] = cand_sha
    manifest["candidate_deck"]["path"] = rp(cand_path)
    manifest["triangle_16256"] = OrderedDict([
        ("corrected_history_MPa", T16256_H_CORRECTED),
        ("donor_eid", deid_auth),
        ("donor_gp_values_MPa", gp_h),
        ("changed_svars_triangle", [5, 6, 7, 8, 9, 16]),
        ("changed_svars_note", "same values as v3 candidate C43DFCFB...; triangle layout filled in all H slots "
                               "{5,6,7,8,9,16}"),
    ])
    manifest["solver_behaviour_note"] = hist_audit["serialized_nodal_damage_finding"]["implication_for_the_constrained_damage_correction"]
    manifest["required_before_any_use"] = [
        "independent review of this V4 audit package",
        "explicit decision on whether the registered common-coordinate damage irreversibility gate should "
        "remain a gate on the transferred diagnostic damage field given that the frozen UEL consumes only H "
        "at cold start",
        "a bounded release for a datacheck of the changed candidate deck (0 PBS in this operation)",
        "a separate bounded release for any solve; no authorization is claimed or consumed here",
    ]
    art[rp(os.path.join(V4DIR, "C07_V4_TRANSFER_MANIFEST_RECEIPT.json"))] = dump_json(
        os.path.join(V4DIR, "C07_V4_TRANSFER_MANIFEST_RECEIPT.json"), manifest)

    rec = OrderedDict()
    rec["record"] = "C07_V4_RECOMMENDATION"
    rec["operation_id"] = "C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4"
    rec["executor_agent"] = "AGENT_1"
    rec["pbs_this_operation"] = 0
    rec["findings"] = OrderedDict([
        ("baseline_failure", "Baseline accepted C06->C07 transfer fails the registered 1e-7 common-coordinate "
                             "no-healing gate: M1 donor nodes min -0.0814870 (5257 violations), M3 quad GPs "
                             "min -0.0401918 (21616 violations and 21615 by our float summation), M4 tri points "
                             "min -0.0154966 (133), M5 min -0.0794217, M6 min -0.0154966, M7 min -0.0794217; "
                             "M2 receiver nodes pass (0 violations, min -1.24e-10)."),
        ("constrained_projection_exists",
         "Yes. Minimising the maximum nodal damage inflation subject to the complete registered audit set plus "
         "dense5/dense9 continuum grids yields 0 violations on M1..M7 and on both dense grids, with optimal "
         "maximum nodal inflation 0.10938384 and area-weighted total inflation 1.47384 mm^2."),
        ("honest_inflation",
         "Artificial damage inflation is significant in the crack wake: 8 nodes > +0.10, 198 > +0.05, 900 > "
         "+0.01, 12317 nodes raised at all; peak +0.10938384 (d 0.7059 -> 0.8153 at node 54). Fracture "
         "energy functional +0.006396 kN*mm (+5.42% baseline; +5.18% of recorded donor terminal 0.12359148). "
         "Degraded stiffness proxy int g(d) dA decreases 7173.49 -> 7171.64 (-0.026%)."),
        ("registered_target",
         "TARGET ACHIEVED on the complete canonical audit set M1..M7 (0 violations, min delta >= -9.8e-11) "
         "with the 1e-7 tolerance used as a positive margin; M8 informational remains violating (min -0.096)."),
        ("continuum_qualification",
         "Not continuum-certified. 21x21 local refinement of the 300 quads + 200 tris with smallest dense9 "
         "delta still shows dips to -1.37e-3 (V4_Linf) / -1.19e-3 (V4_L1) at unsampled coordinates. The "
         "registered criterion is a finite-sample criterion; exact continuum-wide irreversibility at 1e-7 on "
         "the fixed receiver piecewise-bilinear/linear space would require adaptive local-minimum constraint "
         "generation or a mesh/transfer-space correction (local wake refinement or higher-order dominating "
         "operator)."),
        ("physical_qualification_caveat",
         "Under frozen UEL CE8D5EDC the cold start reads ONLY the history H from SVARS (quads 9..12, triangles "
         "7,8,9 consumed at KPT=1=SVARS 7); the damage SVARS are overwritten by the UEL and do NOT initialise "
         "the phase DOF.  Therefore the constrained damage correction changes only the serialized diagnostic "
         "damage field (d_avg/deg) and the common-coordinate audit field; the C07 solver trajectory is "
         "controlled by H.  The V4 candidate is solver-behaviour-equivalent to the v3 triangle-corrected "
         "candidate C43DFCFB..., which is preserved unchanged."),
    ])
    rec["recommendation"] = OrderedDict([
        ("decision", "DO NOT PHYSICALLY QUALIFY C07 YET. Mark the V4 candidate PREPARED_ONLY and send the "
                     "inflation quantification and the UEL consumption-path finding to independent review."),
        ("option_A_if_registered_gate_retained_on_the_transferred_damage_field",
         "The prepared candidate satisfies the complete registered canonical audit set M1..M7 with 0 violations "
         "at a quantified, non-hidden inflation cost (peak nodal +0.10938; energy +5.4% baseline). It also "
         "passes dense5/dense9. Accept only with the inflation explicitly recorded and with the continuum "
         "residual disclosed."),
        ("option_B_if_continuum_wide_irreversibility_required",
         "INFEASIBLE to certify at 1e-7 on the fixed receiver mesh by finite sampling alone; the exact "
         "remaining mathematical blocker is the continuum infimum of the piecewise FE difference field. "
         "Proposal for review: (i) localized receiver mesh refinement in the crack wake core (reduce "
         "interpolation error), or (ii) a conservative dominating transfer operator with a certified "
         "Lipschitz/curvature margin, or (iii) an adaptive constraint-generation loop with a certified lower "
         "bound gap. All require a new mesh/deck release and are NOT performed here."),
        ("option_C_physical_qualification_of_the_H_path",
         "Given that the frozen UEL consumes only H, the physically operative transfer irreversibility is the "
         "history transfer (convex_clamp H field, currently TRIAL_PROXY provenance). Review should decide "
         "whether the registered 1e-7 damage gate is intended to bind the diagnostic damage artifact or the "
         "cold-start phase equilibrium d(H); no criterion was changed here."),
        ("blockers",
         ["continuum-wide irreversibility at 1e-7 not certified on the fixed receiver space",
          "artificial damage inflation peak +0.1094 / energy +5.4% requires explicit review acceptance",
          "frozen UEL cold start consumes only H, so the damage-field gate is a diagnostic-artifact gate",
          "history provenance remains TRIAL_PROXY",
          "immutable deck triangle-16256 history defect remains; candidate only PREPARED_ONLY",
          "no datacheck/solve submitted; separate bounded release required for any execution"]),
    ])
    art[rp(os.path.join(V4DIR, "C07_V4_RECOMMENDATION.json"))] = dump_json(
        os.path.join(V4DIR, "C07_V4_RECOMMENDATION.json"), rec)

    # ==================================================================
    # 10. human-readable report + artifact manifest
    # ==================================================================
    rep = []
    rep.append("# C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4 — Agent 1 report")
    rep.append("")
    rep.append("**Operation** `C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4` (offline only, 0 PBS, "
               "no SSH/Abaqus/datacheck/solve/commit).")
    rep.append("")
    rep.append("## Immutable inputs (verified unchanged)")
    rep.append("")
    rep.append("| artifact | SHA-256 | match |")
    rep.append("|---|---|---|")
    rep.append("| C06 terminal state JSON | `%s` | %s |" % (prov["donor_state"]["sha256"], prov["donor_state"]["hash_match"]))
    rep.append("| immutable C07 deck | `%s` | %s |" % (prov["receiver_deck"]["sha256"], prov["receiver_deck"]["hash_match"]))
    rep.append("| C07 PHYS mesh | `%s` | %s |" % (prov["receiver_phys_mesh"]["sha256"], prov["receiver_phys_mesh"]["hash_match"]))
    rep.append("| frozen UEL | `%s` | %s |" % (prov["frozen_uel"]["sha256"], prov["frozen_uel"]["hash_match"]))
    rep.append("| orchestrator 290 | `%s` | %s |" % (prov["orchestrator_290"]["sha256"], prov["orchestrator_290"]["hash_match"]))
    rep.append("| v3 candidate C43DFCFB... | `%s` | %s |" % (prov["prior_v3_artifacts"]["v3_corrected_candidate"]["sha256"],
                                                           prov["prior_v3_artifacts"]["v3_corrected_candidate"]["hash_match"]))
    rep.append("")
    rep.append("## Headline results")
    rep.append("")
    rep.append("* Baseline registered audit fails: M1 min %.7g (%d viol), M3 min %.7g (%d viol), M4 min %.7g "
               "(%d viol), M5 min %.7g, M6 min %.7g, M7 min %.7g; M2 passes (min %.3g, 0 viol)."
               % (baseline_stats["M1_donor_phase_nodes"]["min_delta"],
                  baseline_stats["M1_donor_phase_nodes"]["violation_count_below_neg_tol"],
                  baseline_stats["M3_receiver_quad_gauss_points"]["min_delta"],
                  baseline_stats["M3_receiver_quad_gauss_points"]["violation_count_below_neg_tol"],
                  baseline_stats["M4_receiver_tri_integration_points"]["min_delta"],
                  baseline_stats["M4_receiver_tri_integration_points"]["violation_count_below_neg_tol"],
                  baseline_stats["M5_wake_interior_quad_samples"]["min_delta"],
                  baseline_stats["M6_wake_interior_tri_samples"]["min_delta"],
                  baseline_stats["M7_receiver_element_centroids"]["min_delta"],
                  baseline_stats["M2_receiver_phase_nodes"]["min_delta"]))
    rep.append("* Constrained projection (min-max nodal inflation, LP) achieves **0 violations on M1..M7** "
               "(min delta %.3g) and on dense5 (%.6g/%d viol) and dense9 (%.6g/%d viol)."
               % (min(audit_linf[nm]["min_delta"] for nm in sets),
                  audit_linf["dense5"]["min_delta"], audit_linf["dense5"]["violations_below_neg_1e-7"],
                  audit_linf["dense9"]["min_delta"], audit_linf["dense9"]["violations_below_neg_1e-7"]))
    rep.append("* Artificial inflation (honest): max nodal +%.6f; 8 nodes >0.10, 198 >0.05, 900 >0.01, 12317 raised; "
               "area-weighted total %.6f mm^2; fracture functional %.6f -> %.6f kN*mm (+%.3f%% of baseline, "
               "+%.3f%% of recorded donor terminal E_fracture)."
               % ((d_linf - d0).max(), float(np.dot(area_node, d_linf - d0)), E0[0], E_linf[0],
                  100.0 * (E_linf[0] - E0[0]) / E0[0], 100.0 * (E_linf[0] - E0[0]) / E_recorded))
    rep.append("* Continuum qualification: 21x21 local refinement of critical elements still dips to %.3g "
               "(V4_Linf) -> finite-sample certification only; exact continuum-wide 1e-7 is NOT established."
               % refine["V4_Linf"]["min_delta"])
    rep.append("* Triangle 16256: authenticated same-material-side H = %.14g MPa (donor quad 11937); aligned "
               "rule changes exactly 1/397 triangles." % T16256_H_CORRECTED)
    rep.append("* Frozen UEL caveat: cold start reads only H (quads SVARS 9..12; triangles SVARS 7,8,9 consumed "
               "at KPT=1=SVARS 7); damage SVARS are overwritten -> candidate is solver-behaviour-equivalent to "
               "the v3 triangle-corrected candidate.")
    rep.append("* New candidate deck (PREPARED_ONLY, no datacheck/solve): `%s` SHA-256 `%s`."
               % (rp(cand_path), cand_sha))
    rep.append("")
    rep.append("## Deliverable files (this operation)")
    rep.append("")
    rep.append("See `C07_V4_ARTIFACT_MANIFEST.json` for the complete path/SHA-256 list.")
    rep.append("")
    with open(os.path.join(V4DIR, "C07_V4_REPORT.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(rep))
    art[rp(os.path.join(V4DIR, "C07_V4_REPORT.md"))] = sha256(os.path.join(V4DIR, "C07_V4_REPORT.md"))

    # manifest of every produced artifact (written last; excludes itself)
    man = OrderedDict()
    man["record"] = "C07_V4_ARTIFACT_MANIFEST"
    man["operation_id"] = "C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4"
    man["executor_agent"] = "AGENT_1"
    man["pbs_this_operation"] = 0
    man["note"] = ("Complete list of files produced by this operation under "
                   "results/validation/case3_orchestration/agent1_c07_v4/.  This manifest does not list its "
                   "own SHA-256 (a file cannot contain its own hash).")
    man["files"] = OrderedDict((k, v) for k, v in art.items())
    man["script"] = OrderedDict([
        ("main", rp(os.path.abspath(__file__))),
        ("tests", "results/validation/case3_orchestration/agent1_c07_v4/verification/c07_v4_reproduction_tests.py"),
    ])
    man["immutable_inputs_unchanged"] = prov["immutable_inputs_unchanged"]
    man["status"] = "PREPARED_ONLY_NO_DATACHECK_NO_SOLVE_NO_COMMIT"
    mp = os.path.join(V4DIR, "C07_V4_ARTIFACT_MANIFEST.json")
    dump_json(mp, man)
    man_sha = sha256(mp)

    # print summary
    say("\n===== C07 V4 SUMMARY =====")
    for k in sets:
        say("%-45s base_min=%+.6e base_viol=%6d | V4_min=%+.4e V4_viol=%d"
            % (k, baseline_stats[k]["min_delta"], baseline_stats[k]["violation_count_below_neg_tol"],
               audit_linf[k]["min_delta"], audit_linf[k]["violation_count_below_neg_tol"]))
    say("dense5 base %d viol -> V4 %d ; dense9 base %d viol -> V4 %d"
        % (grid_base["dense5"]["violations_below_neg_1e-7"], audit_linf["dense5"]["violations_below_neg_1e-7"],
           grid_base["dense9"]["violations_below_neg_1e-7"], audit_linf["dense9"]["violations_below_neg_1e-7"]))
    say("max inflation %.9f, area total %.6f mm2, E_f %.6f -> %.6f"
        % ((d_linf - d0).max(), float(np.dot(area_node, d_linf - d0)), E0[0], E_linf[0]))
    say("candidate sha %s; manifest sha %s; immutable_ok=%s"
        % (cand_sha, man_sha, prov["immutable_inputs_unchanged"]))
    say("done in %.1f s" % (time.time() - t0))
    print("ARTIFACT_MANIFEST_SHA256", man_sha, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
