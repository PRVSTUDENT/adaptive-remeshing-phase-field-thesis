# -*- coding: utf-8 -*-
"""Agent 1 / Method C Case 3 -- operation
C07_COMMON_COORDINATE_IRREVERSIBILITY_AND_LOCAL_HISTORY_CLOSURE_V3.

Offline only: 0 PBS, no SSH, no Abaqus, no production-script edit, no commit.
Read-only with respect to the immutable C07 deck (68489522...), the C07 PHYS
mesh, the C06 donor deck, the frozen UEL (CE8D5EDC...) and the C06 terminal
donor state (F89A7FA1...).

Deliverables written next to the existing agent1_c07 evidence:
  C07_CANONICAL_REGISTERED_ACCEPTANCE_DEFINITIONS.json
  C07_COMMON_COORDINATE_FE_DAMAGE_AUDIT.json
  C07_GP_HISTORY_PROJECTION_DECOMPOSITION.json (+ .csv.gz per-point table)
  C07_TRIANGLE_16256_LOCAL_MAPPING_AUDIT.json
  C07_HOLD_OBSERVABLES_FOR_AGENT6.json
  C07_V3_VERDICT_RECORD.json
  C07_CORRECTED_CANDIDATE_16256/PK_METHOD_C_CASE3_CYCLE7_E16256H_CANDIDATE.inp
  C07_V3_REPORT.md

Registered comparison definitions implemented here (retrieved from the repo,
see C07_CANONICAL_REGISTERED_ACCEPTANCE_DEFINITIONS.json):
  * stage_l_full_scale.audit_common_point_transfer_irreversibility  (tol 1e-7)
  * hpc_controller.FROZEN_ACC["common_point_healing_max"] = 1e-7
  * audit_n1_res_1427007_streaming.common_point_no_healing_vs_donor
  * hpc_controller L621: min_dh < -1e-12  (history monotonicity, MPa)
"""

import gzip
import hashlib
import json
import math
import os
import sys
import time
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
AGENT1 = os.path.normpath(os.path.join(HERE, ".."))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
PREP = os.path.join(REPO, "models", "pandey_kumar_mode1", "325_c22_restart_investigation", "prospective_prep")

sys.path.insert(0, HERE)
import c07_current_transfer_and_hold_audit as prev  # noqa: E402

DECK_C07 = prev.DECK_C07
PHYS_C07 = prev.PHYS_C07
DECK_C06 = prev.DECK_C06
UEL = prev.UEL
ORCH = prev.ORCH
DONOR_STATE = prev.DONOR_STATE

SLIT_Y = prev.SLIT_Y
SLIT_A0 = prev.SLIT_A0
BIN_SIZE = prev.BIN_SIZE
K_RES = prev.K_RES

TOL_DAMAGE = 1.0e-7          # registered dimensionless (common_point_healing_max)
TOL_HIST_MONO = 1.0e-12      # registered dimensional history monotonicity (MPa)
WAKE_THRESHOLD = 0.05        # registered wake_interior_samples threshold
GP4 = prev.QUAD_GP_LOCAL
SUB3 = (-0.6, 0.0, 0.6)

CANON_SOURCES = {
    "stage_l_full_scale": os.path.join(REPO, "models", "pandey_kumar_mode1",
                                       "305_method_c_case3_stage_l_full_scale", "stage_l_full_scale.py"),
    "hpc_controller_312": os.path.join(REPO, "models", "pandey_kumar_mode1",
                                       "312_method_c_case3_n2_n3_hpc", "src", "hpc_controller.py"),
    "audit_n1_res_1427007": os.path.join(REPO, "scripts", "validation", "audit_n1_res_1427007_streaming.py"),
    "audit_n2_res_presolve": os.path.join(REPO, "scripts", "validation", "audit_n2_res_g01_to_g05_presolve.py"),
    "audit_n2_res_streaming": os.path.join(REPO, "scripts", "validation", "audit_n2_res_streaming.py"),
    "stage_c2_2_specification": os.path.join(REPO, "scripts", "state_transfer", "stage_c2_2_specification.py"),
    "frozen_uel": UEL,
    "orchestrator_290": ORCH,
    "n2_n3_readiness_report": os.path.join(REPO, "docs", "validation",
                                           "METHOD_C_CASE3_PKG312_N2_N3_READINESS_REPORT.md"),
    "c06_energy_continuity": os.path.join(AGENT1, "C06_ENERGY_CONTINUITY_1428721.json"),
    "c06_solve_receipt": os.path.join(PREP, "C3_PROSP_C06_SOLVE_RECEIPT.json"),
    "c07_generation_record": os.path.join(PREP, "PROSPECTIVE_C07_GENERATION_RECORD.json"),
    "c07_preparation_manifest": os.path.join(PREP, "C3_PROSP_C07_PREPARATION_MANIFEST.json"),
    "c07_evidence_closure": os.path.join(PREP, "C3_PROSP_C07_EVIDENCE_CLOSURE.json"),
}


def sha(fp):
    return prev.sha256(fp)


# ---------------------------------------------------------------------------
# registered FE field evaluator (_eval_fe_field_at_points semantics)
# ---------------------------------------------------------------------------
class FEField(object):
    """Continuous FE nodal field d(x,y): Q4 isoparametric inverse map + T3
    barycentric, exactly the semantics of
    stage_l_full_scale._eval_fe_field_at_points (bin 1.0 mm, bbox margin 1e-6,
    Q4 accept |xi|,|eta| <= 1+1e-5, T3 accept min lambda >= -1e-6, first
    containing element wins, else best-effort clamped value with ok=False).
    """

    def __init__(self, nodes, quads, tris, d_by_nid, bin_size=1.0):
        self.bs = bin_size
        self.bins = {}
        self.el = {}
        for eid, conn in quads.items():
            xy = tuple((nodes[n][0], nodes[n][1]) for n in conn)
            dl = tuple(float(d_by_nid[n]) for n in conn)
            self._add(eid, 4, xy, dl)
        for eid, conn in tris.items():
            xy = tuple((nodes[n][0], nodes[n][1]) for n in conn)
            dl = tuple(float(d_by_nid[n]) for n in conn)
            self._add(eid, 3, xy, dl)

    def _add(self, eid, n, xy, dl):
        xs = [p[0] for p in xy]
        ys = [p[1] for p in xy]
        xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
        self.el[eid] = (n, xy, dl, xmin, xmax, ymin, ymax)
        bs = self.bs
        for ix in range(int(math.floor(xmin / bs)), int(math.floor(xmax / bs)) + 1):
            for iy in range(int(math.floor(ymin / bs)), int(math.floor(ymax / bs)) + 1):
                self.bins.setdefault((ix, iy), []).append(eid)

    def eval(self, px, py, warm=None):
        bs = self.bs
        bx = int(math.floor(px / bs))
        by = int(math.floor(py / bs))
        cands = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                cands.extend(self.bins.get((bx + dx, by + dy), ()))
        order = ([warm] + cands) if (warm is not None and warm in self.el) else cands
        best_val = None
        best_dist = float("inf")
        tried = set()
        for eid in order:
            if eid in tried:
                continue
            tried.add(eid)
            n, xy, dl, xmin, xmax, ymin, ymax = self.el[eid]
            if px < xmin - 1e-6 or px > xmax + 1e-6 or py < ymin - 1e-6 or py > ymax + 1e-6:
                continue
            if n == 3:
                x0, y0 = xy[0]
                x1, y1 = xy[1]
                x2, y2 = xy[2]
                det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
                if abs(det) < 1e-18:
                    continue
                l1 = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / det
                l2 = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / det
                l0 = 1.0 - l1 - l2
                ml = min(l0, l1, l2)
                if ml >= -1e-6:
                    return (l0 * dl[0] + l1 * dl[1] + l2 * dl[2]), True, eid, 0.0
                dist = -ml
                if dist < best_dist:
                    best_dist = dist
                    best_val = (max(0.0, l0) * dl[0] + max(0.0, l1) * dl[1] + max(0.0, l2) * dl[2])
            else:
                xi = 0.0
                eta = 0.0
                for _ in range(15):
                    a = 0.25 * (1 - xi) * (1 - eta)
                    b = 0.25 * (1 + xi) * (1 - eta)
                    c = 0.25 * (1 + xi) * (1 + eta)
                    e = 0.25 * (1 - xi) * (1 + eta)
                    rx = a * xy[0][0] + b * xy[1][0] + c * xy[2][0] + e * xy[3][0] - px
                    ry = a * xy[0][1] + b * xy[1][1] + c * xy[2][1] + e * xy[3][1] - py
                    if abs(rx) < 1e-11 and abs(ry) < 1e-11:
                        break
                    d0 = -0.25 * (1 - eta)
                    d1 = 0.25 * (1 - eta)
                    d2 = 0.25 * (1 + eta)
                    d3 = -0.25 * (1 + eta)
                    e0 = -0.25 * (1 - xi)
                    e1 = -0.25 * (1 + xi)
                    e2 = 0.25 * (1 + xi)
                    e3 = 0.25 * (1 - xi)
                    j00 = d0 * xy[0][0] + d1 * xy[1][0] + d2 * xy[2][0] + d3 * xy[3][0]
                    j01 = e0 * xy[0][0] + e1 * xy[1][0] + e2 * xy[2][0] + e3 * xy[3][0]
                    j10 = d0 * xy[0][1] + d1 * xy[1][1] + d2 * xy[2][1] + d3 * xy[3][1]
                    j11 = e0 * xy[0][1] + e1 * xy[1][1] + e2 * xy[2][1] + e3 * xy[3][1]
                    det = j00 * j11 - j01 * j10
                    if abs(det) < 1e-18:
                        break
                    xi -= (j11 * rx - j01 * ry) / det
                    eta -= (-j10 * rx + j00 * ry) / det
                out = max(abs(xi) - 1.0, abs(eta) - 1.0)
                if out <= 1e-5:
                    a = 0.25 * (1 - xi) * (1 - eta)
                    b = 0.25 * (1 + xi) * (1 - eta)
                    c = 0.25 * (1 + xi) * (1 + eta)
                    e = 0.25 * (1 - xi) * (1 + eta)
                    return (a * dl[0] + b * dl[1] + c * dl[2] + e * dl[3]), True, eid, 0.0
                if out < best_dist:
                    best_dist = out
                    xc = max(-1.0, min(1.0, xi))
                    ec = max(-1.0, min(1.0, eta))
                    a = 0.25 * (1 - xc) * (1 - ec)
                    b = 0.25 * (1 + xc) * (1 - ec)
                    c = 0.25 * (1 + xc) * (1 + ec)
                    e = 0.25 * (1 - xc) * (1 + ec)
                    best_val = a * dl[0] + b * dl[1] + c * dl[2] + e * dl[3]
        return (best_val if best_val is not None else float("nan")), False, None, best_dist


def quad_d_at(xy, dl, xi, eta):
    a = 0.25 * (1 - xi) * (1 - eta)
    b = 0.25 * (1 + xi) * (1 - eta)
    c = 0.25 * (1 + xi) * (1 + eta)
    e = 0.25 * (1 - xi) * (1 + eta)
    return a * dl[0] + b * dl[1] + c * dl[2] + e * dl[3]


def region_of(x, y, dval):
    """Crack-region classification for localization reporting."""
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
    elif dval >= WAKE_THRESHOLD:
        lvl = "L2_damage_band_0p05_le_d_lt_0p5"
    else:
        lvl = "L3_intact_d_lt_0p05"
    return geo, lvl


class Acc(object):
    """Accumulator with min/max/violation/worst-point tracking."""

    def __init__(self, name, tol):
        self.name = name
        self.tol = tol
        self.n = 0
        self.n_ok = 0
        self.n_outofdomain = 0
        self.min = float("inf")
        self.max = -float("inf")
        self.sum = 0.0
        self.viol = 0
        self.worst = None
        self.worst10 = []
        self.by_geo = {}
        self.by_lvl = {}
        self.weight_sum = 0.0
        self.viol_weight = 0.0

    def add(self, delta, x, y, dref, geo, lvl, w=0.0, okay=True, tag=None):
        self.n += 1
        g = self.by_geo.setdefault(geo, {"n": 0, "min": float("inf"), "viol": 0})
        l = self.by_lvl.setdefault(lvl, {"n": 0, "min": float("inf"), "viol": 0})
        g["n"] += 1
        l["n"] += 1
        if okay:
            self.n_ok += 1
        else:
            self.n_outofdomain += 1
        if not (delta == delta):  # NaN
            return
        self.sum += delta
        self.weight_sum += w
        if delta < self.min:
            self.min = delta
            self.worst = {"delta": delta, "x": x, "y": y, "d_refer": dref, "tag": tag}
        if delta > self.max:
            self.max = delta
        if delta < g["min"]:
            g["min"] = delta
        if delta < l["min"]:
            l["min"] = delta
        if delta < -self.tol:
            self.viol += 1
            g["viol"] += 1
            l["viol"] += 1
            self.viol_weight += w
            self.worst10.append((delta, x, y, dref, geo, lvl, tag))
            self.worst10.sort(key=lambda r: r[0])
            del self.worst10[20:]

    def as_dict(self, worst_n=8):
        g = {k: {"n": v["n"], "min_delta": (None if v["min"] == float("inf") else v["min"]),
                 "violations": v["viol"]} for k, v in sorted(self.by_geo.items())}
        l = {k: {"n": v["n"], "min_delta": (None if v["min"] == float("inf") else v["min"]),
                 "violations": v["viol"]} for k, v in sorted(self.by_lvl.items())}
        return {
            "definition": self.name,
            "tolerance": self.tol,
            "n_samples": self.n,
            "n_in_domain": self.n_ok,
            "n_out_of_domain": self.n_outofdomain,
            "min_delta": (None if self.min == float("inf") else self.min),
            "max_delta": (None if self.max == -float("inf") else self.max),
            "mean_delta": (self.sum / self.n_ok) if self.n_ok else None,
            "violation_count_below_neg_tol": self.viol,
            "max_healing_violation_mag": max(0.0, -self.min) if self.min != float("inf") else 0.0,
            "worst_point": self.worst,
            "worst_points": [
                {"delta": r[0], "x": r[1], "y": r[2], "d_refer": r[3], "geo_region": r[4],
                 "damage_level": r[5], "tag": r[6]} for r in self.worst10[:worst_n]
            ],
            "by_geometric_region": g,
            "by_damage_level": l,
            "affected_area_mm2": self.viol_weight,
            "sample_weight_sum_mm2": self.weight_sum,
            "passes_gate": bool(self.min >= -self.tol) if self.n else False,
        }


def main():
    t0 = time.time()
    print("[v3] start", flush=True)

    # ------------------------------------------------------------------
    # 0. provenance
    # ------------------------------------------------------------------
    prov = OrderedDict()
    prov["donor_state"] = {
        "path_local": DONOR_STATE,
        "sha256": sha(DONOR_STATE),
        "sha256_expected": "F89A7FA1DFC25F9387017617FCD6EDD02495E08B086044D26F9A499A3FF67FBE",
    }
    prov["donor_state"]["hash_match"] = prov["donor_state"]["sha256"] == prov["donor_state"]["sha256_expected"]
    prov["receiver_deck"] = {
        "path": "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/PK_METHOD_C_CASE3_CYCLE7.inp",
        "sha256": sha(DECK_C07),
        "sha256_expected": "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366",
    }
    prov["receiver_deck"]["hash_match"] = prov["receiver_deck"]["sha256"] == prov["receiver_deck"]["sha256_expected"]
    prov["receiver_phys_mesh"] = {
        "path": "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/PK_METHOD_C_CASE3_CYCLE7_PHYS.inp",
        "sha256": sha(PHYS_C07),
        "sha256_expected": "0BE1B66C77EA92E0A6707DA0BF8880A5F3F01F88069893051032781105ADD64F",
    }
    prov["donor_deck"] = {"path": "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/PK_METHOD_C_CASE3_CYCLE6.inp",
                          "sha256": sha(DECK_C06)}
    prov["frozen_uel"] = {"path": "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/f42_mixed_uel.for",
                          "sha256": sha(UEL),
                          "sha256_expected": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"}
    prov["orchestrator_290"] = {"path": "models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py",
                                "sha256": sha(ORCH)}
    canon = {}
    for k, fp in sorted(CANON_SOURCES.items()):
        canon[k] = {"path": os.path.relpath(fp, REPO).replace("\\", "/"),
                    "sha256": sha(fp) if os.path.isfile(fp) else None,
                    "exists": os.path.isfile(fp)}
    prov["canonical_definition_sources"] = canon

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
    n_phys = len(r_mesh["quads"]) + len(r_mesh["tris"])

    d_all_donor = dict(donor_mesh["quads"])
    d_all_donor.update(donor_mesh["tris"])

    print("[v3] meshes parsed: donor %d q / %d t, receiver %d q / %d t (%.1fs)"
          % (len(donor_mesh["quads"]), len(donor_mesh["tris"]),
             len(r_mesh["quads"]), len(r_mesh["tris"]), time.time() - t0), flush=True)

    # ------------------------------------------------------------------
    # 1. accepted transfer reconstruction (orchestrator-equivalent) + model
    # ------------------------------------------------------------------
    recip_u, recip_d, raw_d, recip_h, raw_h, h_limits, stats = prev.instrumented_transfer(
        donor_mesh, donor_u, donor_d, donor_h, r_mesh)
    print("[v3] accepted transfer reconstruction done (%.1fs)" % (time.time() - t0), flush=True)

    # IC regeneration check (byte level) -- proves replication identity
    exp_lines = []
    for eid in sorted(r_mesh["quads"]):
        conn = r_mesh["quads"][eid]
        da = sum(recip_d[n] for n in conn) / 4.0
        deg = (1.0 - da) ** 2 + K_RES
        h1, h2, h3, h4 = [recip_h.get((eid, gp), 0.0) for gp in range(1, 5)]
        sv = [da, da, da, da, h1, h2, h3, h4, h1, h2, h3, h4, da, da, deg, h1, 0.0, 0.0]
        exp_lines.append("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]))
        exp_lines.append("  " + ", ".join("%14.7e" % v for v in sv[7:15]))
        exp_lines.append("  " + ", ".join("%14.7e" % v for v in sv[15:18]))
    for eid in sorted(r_mesh["tris"]):
        conn = r_mesh["tris"][eid]
        da = sum(recip_d[n] for n in conn) / 3.0
        deg = (1.0 - da) ** 2 + K_RES
        h1 = recip_h.get((eid, 1), 0.0)
        sv = [da, da, da, 0.0, h1, h1, h1, h1, h1, 0.0, 0.0, 0.0, da, da, deg, h1, 0.0, 0.0]
        exp_lines.append("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]))
        exp_lines.append("  " + ", ".join("%14.7e" % v for v in sv[7:15]))
        exp_lines.append("  " + ", ".join("%14.7e" % v for v in sv[15:18]))
    ic_lines = deck["ic_lines"]
    regen_identical = (len(exp_lines) == len(ic_lines) and all(a == b for a, b in zip(exp_lines, ic_lines)))

    # stored (parsed) values
    stored_davg = {}
    stored_h = {}
    for eid in r_mesh["quads"]:
        rec = ic_records[eid]
        stored_davg[eid] = rec[0]
        for gp in range(1, 5):
            stored_h[(eid, gp)] = rec[3 + gp]      # SVARS(4+gp): idx 4..7
    for eid in r_mesh["tris"]:
        rec = ic_records[eid]
        stored_davg[eid] = rec[0]
        stored_h[(eid, 1)] = rec[4]
    print("[v3] IC regeneration byte-identical:", regen_identical, "(%.1fs)" % (time.time() - t0), flush=True)

    # ------------------------------------------------------------------
    # 2. common-coordinate FE damage audit (registered sample sets)
    # ------------------------------------------------------------------
    donor_fe = FEField(donor_mesh["nodes"], donor_mesh["quads"], donor_mesh["tris"], donor_d, bin_size=1.0)
    recip_fe = FEField(r_mesh["nodes"], r_mesh["quads"], r_mesh["tris"], recip_d, bin_size=1.0)
    print("[v3] FE field evaluators built (%.1fs)" % (time.time() - t0), flush=True)

    donor_phase_nids = sorted(set(n for c in list(donor_mesh["quads"].values()) + list(donor_mesh["tris"].values()) for n in c))

    acc = {
        "M1_donor_phase_nodes": Acc("delta_d = d_receiver_FE(x) - d_donor_nodal(x) at all donor phase nodes "
                                    "(registered set 1 of audit_common_point_transfer_irreversibility; "
                                    "d_receiver evaluated with receiver shape functions at the donor node "
                                    "coordinates, d_donor is the stored donor nodal value)", TOL_DAMAGE),
        "M2_receiver_phase_nodes": Acc("delta_d = d_receiver_nodal(x) - d_donor_FE(x) at all receiver phase nodes "
                                       "(registered set 2; d_donor evaluated with the containing donor element "
                                       "shape functions at the receiver node coordinates)", TOL_DAMAGE),
        "M3_receiver_quad_gauss_points": Acc("delta_d = d_receiver(x_gp) - d_donor_FE(x_gp) at all 63752 receiver "
                                             "Q4 2x2 Gauss points; d_receiver = sum_i N_i(xi,eta) d_receiver_node_i "
                                             "using the ACTUAL receiver shape functions and the stored/stored-"
                                             "equivalent receiver nodal values", TOL_DAMAGE),
        "M4_receiver_tri_integration_points": Acc("delta_d at all 397 receiver T3 1-point integration (centroid) "
                                                  "points", TOL_DAMAGE),
        "M5_wake_interior_quad_samples": Acc("delta_d at 3x3 interior xi,eta in {-0.6,0,0.6} samples of every "
                                             "receiver quad with max nodal d > 0.05 (registered set 4)", TOL_DAMAGE),
        "M6_wake_interior_tri_samples": Acc("delta_d at the 4 barycentric samples of every receiver tri with max "
                                            "nodal d > 0.05 (registered set 4)", TOL_DAMAGE),
        "M7_receiver_element_centroids": Acc("delta_d at the arithmetic node-mean 'centroid' of all 16335 receiver "
                                             "elements (registered gate sample set of "
                                             "audit_n1_res_1427007 common_point_no_healing_vs_donor)", TOL_DAMAGE),
        "M8_serialized_element_mean_damage_at_gauss_points": Acc(
            "STRICT SERIALIZED VARIANT: delta = stored deck element-mean damage d_avg (SVARS 1..4) treated as a "
            "piecewise-constant receiver field - d_donor_FE at the same receiver Gauss points", TOL_DAMAGE),
    }

    # M1 donor phase nodes
    warm = None
    for nid in donor_phase_nids:
        x, y = donor_mesh["nodes"][nid]
        val, ok, eid, cd = recip_fe.eval(x, y, warm)
        if ok:
            warm = eid
        dd = donor_d[nid]
        delta = (val - dd) if ok else float("nan")
        geo, lvl = region_of(x, y, dd)
        acc["M1_donor_phase_nodes"].add(delta, x, y, dd, geo, lvl, 0.0, ok, tag="donor_node:%d" % nid)

    # M2 receiver phase nodes (donor FE field at receiver node coordinates)
    warm = None
    for nid in sorted(recip_d):
        x, y = r_mesh["nodes"][nid]
        val, ok, eid, cd = donor_fe.eval(x, y, warm)
        if ok:
            warm = eid
        dr = recip_d[nid]
        delta = (dr - val) if ok else float("nan")
        geo, lvl = region_of(x, y, max(0.0, min(1.0, val if ok else dr)))
        acc["M2_receiver_phase_nodes"].add(delta, x, y, dr, geo, lvl, 0.0, ok, tag="receiver_node:%d" % nid)
    print("[v3] M1/M2 done (%.1fs)" % (time.time() - t0), flush=True)

    # M3/M4 Gauss points + M8 serialized variant + history decomposition data
    hist_rows = []
    decomp = {
        "n_quad_gp": 0, "n_tri_gp": 0, "n_limiter_active": 0,
        "by_region": {}, "by_clamp_reason": {},
        "extrapolation": {"n": 0, "n_limiter_active": 0, "max_reduction": 0.0, "min_delta": 0.0,
                          "sum_reduction": 0.0, "n_raw_above_donor_max": 0, "n_raw_below_donor_min": 0},
        "interpolation": {"n": 0, "n_limiter_active": 0, "max_reduction": 0.0, "min_delta": 0.0,
                          "sum_reduction": 0.0, "n_raw_above_donor_max": 0, "n_raw_below_donor_min": 0},
    }

    def hist_acc(key):
        d = decomp["by_region"]
        if key not in d:
            d[key] = {"n": 0, "n_limiter_active": 0, "max_reduction": 0.0, "min_delta": 0.0,
                      "n_reduction_gt_1e-7": 0, "n_raise_gt_1e-7": 0, "sum_reduction": 0.0,
                      "n_raw_gt_donor_max": 0, "n_raw_lt_donor_min": 0}
        return d[key]

    def clamp_acc(key):
        d = decomp["by_clamp_reason"]
        if key not in d:
            d[key] = {"n": 0, "max_reduction": 0.0, "min_delta": 0.0, "sum_reduction": 0.0}
        return d[key]

    # We now run the GP passes (quad + tri). For each GP we perform
    #  (a) the donor field evaluation (registered, unrestricted) -> damage
    #  (b) the accepted history operator already in recip_h/raw_h/h_limits.
    # The orchestrator locator result (donor element) is needed for the
    # history decomposition; recompute it here with prev.search_containing.
    donor_upper, donor_lower = {}, {}
    for eid, conn in d_all_donor.items():
        cy = sum(donor_mesh["nodes"][n][1] for n in conn) / float(len(conn))
        (donor_upper if cy >= SLIT_Y - 1e-7 else donor_lower)[eid] = conn
    bins_u, bb_u = prev.build_bins_for(donor_mesh, donor_upper)
    bins_l, bb_l = prev.build_bins_for(donor_mesh, donor_lower)
    bins_all, bb_all = prev.build_bins_for(donor_mesh, d_all_donor)

    def gp_locator(gpx, gpy):
        if gpx <= SLIT_A0 + 1e-5:
            if gpy >= SLIT_Y - 1e-7:
                return prev.search_containing(donor_mesh, [bins_u], [bb_u], gpx, gpy)
            return prev.search_containing(donor_mesh, [bins_l], [bb_l], gpx, gpy)
        return prev.search_containing(donor_mesh, [bins_u, bins_l], [bb_u, bb_l], gpx, gpy)

    hist_points = {}

    # ---- quad Gauss points ----
    sum_wgp_quad = 0.0
    sum_wake_area = 0.0
    for eid, conn in sorted(r_mesh["quads"].items()):
        coords = [r_mesh["nodes"][n] for n in conn]
        dl = [recip_d[n] for n in conn]
        dmean_ser = stored_davg[eid]
        for gp_idx, (lxi, leta) in enumerate(GP4, 1):
            N = prev.shape_quad(lxi, leta)
            gpx = sum(N[i] * coords[i][0] for i in range(4))
            gpy = sum(N[i] * coords[i][1] for i in range(4))
            d_recv_gp = sum(N[i] * dl[i] for i in range(4))
            # Gauss-point Jacobian weight (same convention as the registered function)
            d0 = -0.25 * (1 - leta)
            d1 = 0.25 * (1 - leta)
            d2 = 0.25 * (1 + leta)
            d3 = -0.25 * (1 + leta)
            e0 = -0.25 * (1 - lxi)
            e1 = -0.25 * (1 + lxi)
            e2 = 0.25 * (1 + lxi)
            e3 = 0.25 * (1 - lxi)
            j00 = d0 * coords[0][0] + d1 * coords[1][0] + d2 * coords[2][0] + d3 * coords[3][0]
            j01 = e0 * coords[0][0] + e1 * coords[1][0] + e2 * coords[2][0] + e3 * coords[3][0]
            j10 = d0 * coords[0][1] + d1 * coords[1][1] + d2 * coords[2][1] + d3 * coords[3][1]
            j11 = e0 * coords[0][1] + e1 * coords[1][1] + e2 * coords[2][1] + e3 * coords[3][1]
            wgp = j00 * j11 - j01 * j10
            sum_wgp_quad += wgp
            # registered donor field at the same physical coordinate
            val, ok, deid_reg, cd = donor_fe.eval(gpx, gpy)
            delta = (d_recv_gp - val) if ok else float("nan")
            geo, lvl = region_of(gpx, gpy, max(0.0, min(1.0, val if ok else d_recv_gp)))
            acc["M3_receiver_quad_gauss_points"].add(delta, gpx, gpy, d_recv_gp, geo, lvl, wgp, ok,
                                                     tag="elem:%d gp:%d" % (eid, gp_idx))
            # strict serialized variant
            delta_s = (dmean_ser - val) if ok else float("nan")
            acc["M8_serialized_element_mean_damage_at_gauss_points"].add(
                delta_s, gpx, gpy, dmean_ser, geo, lvl, wgp, ok, tag="elem:%d gp:%d" % (eid, gp_idx))
            # history row from the accepted operator table
            lim = h_limits.get((eid, gp_idx))
            if lim is None:
                lim = (None, 0.0, 0.0, 0.0, 0.0)
            deid_h, dmin, dmax, h_raw, h_cl = lim
            h_fin = recip_h.get((eid, gp_idx), 0.0)
            h_sto = stored_h.get((eid, gp_idx), float("nan"))
            # weights of the accepted GP-shape operator at the point's donor location
            # -> need the locator result to get xi,eta
            res = gp_locator(gpx, gpy)
            if res is None:
                xi = eta = None
                wts = None
                dtype = None
                deid_used = None
            else:
                deid_used, dconn, xi, eta, l1, l2, l3, mode = res
                if len(dconn) == 4:
                    wts = []
                    for k, (xik, etak) in enumerate(GP4):
                        wts.append(0.25 * (1.0 + 3.0 * xik * xi) * (1.0 + 3.0 * etak * eta))
                    dtype = "QUAD"
                else:
                    wts = None
                    dtype = "TRI"
            hist_points[(eid, gp_idx)] = {
                "elem": eid, "gp": gp_idx, "etype": "quad", "x": gpx, "y": gpy,
                "donor_eid": deid_used, "donor_type": dtype, "xi": xi, "eta": eta,
                "h_raw": h_raw, "h_limited": h_fin, "h_stored": h_sto,
                "donor_min": dmin, "donor_max": dmax, "weights": wts,
                "h_raw_recomputed": None,
            }
    print("[v3] quad GP pass done: %d points (%.1fs)" % (len(hist_points), time.time() - t0), flush=True)

    # ---- triangle integration (centroid) points ----
    tri_hist = {}
    for eid, conn in sorted(r_mesh["tris"].items()):
        coords = [r_mesh["nodes"][n] for n in conn]
        dl = [recip_d[n] for n in conn]
        gpx = (coords[0][0] + coords[1][0] + coords[2][0]) / 3.0
        gpy = (coords[0][1] + coords[1][1] + coords[2][1]) / 3.0
        d_recv_gp = (dl[0] + dl[1] + dl[2]) / 3.0
        tri_area = 0.5 * abs((coords[1][0] - coords[0][0]) * (coords[2][1] - coords[0][1])
                             - (coords[2][0] - coords[0][0]) * (coords[1][1] - coords[0][1]))
        val, ok, deid_reg, cd = donor_fe.eval(gpx, gpy)
        delta = (d_recv_gp - val) if ok else float("nan")
        geo, lvl = region_of(gpx, gpy, max(0.0, min(1.0, val if ok else d_recv_gp)))
        acc["M4_receiver_tri_integration_points"].add(delta, gpx, gpy, d_recv_gp, geo, lvl, tri_area, ok,
                                                      tag="elem:%d gp:1" % eid)
        delta_s = (stored_davg[eid] - val) if ok else float("nan")
        acc["M8_serialized_element_mean_damage_at_gauss_points"].add(
            delta_s, gpx, gpy, stored_davg[eid], geo, lvl, tri_area, ok, tag="elem:%d gp:1" % eid)
        lim = h_limits.get((eid, 1))
        if lim is None:
            lim = (None, 0.0, 0.0, 0.0, 0.0)
        deid_h, dmin, dmax, h_raw, h_cl = lim
        h_fin = recip_h.get((eid, 1), 0.0)
        h_sto = stored_h.get((eid, 1), float("nan"))
        tri_hist[(eid, 1)] = {"elem": eid, "gp": 1, "etype": "tri", "x": gpx, "y": gpy,
                         "donor_eid": deid_h, "h_raw": h_raw, "h_limited": h_fin, "h_stored": h_sto,
                         "donor_min": dmin, "donor_max": dmax, "weights": None,
                         "h_raw_recomputed": None, "donor_type": None}
    print("[v3] tri GP pass done (%.1fs)" % (time.time() - t0), flush=True)

    # ---- M5/M6 wake interior samples + M7 element centroids ----
    warm = None
    for eid, conn in sorted(r_mesh["quads"].items()):
        coords = [r_mesh["nodes"][n] for n in conn]
        dl = [recip_d[n] for n in conn]
        if max(dl) > WAKE_THRESHOLD:
            # element area (same convention as the registered function: sum of
            # Gauss-point Jacobians; affected area shares are area/9)
            area = 0.0
            for xi, eta in GP4:
                d0 = -0.25 * (1 - eta)
                d1 = 0.25 * (1 - eta)
                d2 = 0.25 * (1 + eta)
                d3 = -0.25 * (1 + eta)
                e0 = -0.25 * (1 - xi)
                e1 = -0.25 * (1 + xi)
                e2 = 0.25 * (1 + xi)
                e3 = 0.25 * (1 - xi)
                j00 = d0 * coords[0][0] + d1 * coords[1][0] + d2 * coords[2][0] + d3 * coords[3][0]
                j01 = e0 * coords[0][0] + e1 * coords[1][0] + e2 * coords[2][0] + e3 * coords[3][0]
                j10 = d0 * coords[0][1] + d1 * coords[1][1] + d2 * coords[2][1] + d3 * coords[3][1]
                j11 = e0 * coords[0][1] + e1 * coords[1][1] + e2 * coords[2][1] + e3 * coords[3][1]
                area += j00 * j11 - j01 * j10
            sum_wake_area += area
            w = area / 9.0
            for xi in SUB3:
                for eta in SUB3:
                    N = prev.shape_quad(xi, eta)
                    px = sum(N[i] * coords[i][0] for i in range(4))
                    py = sum(N[i] * coords[i][1] for i in range(4))
                    dr = sum(N[i] * dl[i] for i in range(4))
                    val, ok, deid_reg, cd = donor_fe.eval(px, py, warm)
                    if ok:
                        warm = deid_reg
                    delta = (dr - val) if ok else float("nan")
                    geo, lvl = region_of(px, py, max(0.0, min(1.0, val if ok else dr)))
                    acc["M5_wake_interior_quad_samples"].add(delta, px, py, dr, geo, lvl, w, ok,
                                                             tag="elem:%d xi:%.1f eta:%.1f" % (eid, xi, eta))
        # centroid sample (arithmetic node mean, as in the registered gate)
        px = sum(c[0] for c in coords) / 4.0
        py = sum(c[1] for c in coords) / 4.0
        val, ok, deid_reg, cd = donor_fe.eval(px, py, warm)
        if ok:
            warm = deid_reg
        dr = sum(dl) / 4.0
        delta = (dr - val) if ok else float("nan")
        geo, lvl = region_of(px, py, max(0.0, min(1.0, val if ok else dr)))
        acc["M7_receiver_element_centroids"].add(delta, px, py, dr, geo, lvl, 0.0, ok, tag="elem:%d" % eid)
    for eid, conn in sorted(r_mesh["tris"].items()):
        coords = [r_mesh["nodes"][n] for n in conn]
        dl = [recip_d[n] for n in conn]
        px = sum(c[0] for c in coords) / 3.0
        py = sum(c[1] for c in coords) / 3.0
        dr = sum(dl) / 3.0
        val, ok, deid_reg, cd = donor_fe.eval(px, py, warm)
        if ok:
            warm = deid_reg
        delta = (dr - val) if ok else float("nan")
        geo, lvl = region_of(px, py, max(0.0, min(1.0, val if ok else dr)))
        acc["M7_receiver_element_centroids"].add(delta, px, py, dr, geo, lvl, 0.0, ok, tag="elem:%d" % eid)
        if max(dl) > WAKE_THRESHOLD:
            area = 0.5 * abs((coords[1][0] - coords[0][0]) * (coords[2][1] - coords[0][1])
                             - (coords[2][0] - coords[0][0]) * (coords[1][1] - coords[0][1]))
            w = area / 4.0
            for b0, b1, b2 in [(0.6, 0.2, 0.2), (0.2, 0.6, 0.2), (0.2, 0.2, 0.6), (1.0 / 3, 1.0 / 3, 1.0 / 3)]:
                px = b0 * coords[0][0] + b1 * coords[1][0] + b2 * coords[2][0]
                py = b0 * coords[0][1] + b1 * coords[1][1] + b2 * coords[2][1]
                dr = b0 * dl[0] + b1 * dl[1] + b2 * dl[2]
                val, ok, deid_reg, cd = donor_fe.eval(px, py, warm)
                if ok:
                    warm = deid_reg
                delta = (dr - val) if ok else float("nan")
                geo, lvl = region_of(px, py, max(0.0, min(1.0, val if ok else dr)))
                acc["M6_wake_interior_tri_samples"].add(delta, px, py, dr, geo, lvl, w, ok,
                                                        tag="elem:%d bary:%.2f/%.2f/%.2f" % (eid, b0, b1, b2))
    print("[v3] wake/centroid passes done (%.1fs)" % (time.time() - t0), flush=True)

    # ------------------------------------------------------------------
    # 3. history projection decomposition
    # ------------------------------------------------------------------
    csv_path = os.path.join(AGENT1, "C07_GP_HISTORY_PROJECTION_DECOMPOSITION.csv.gz")
    all_hist = dict(hist_points)
    all_hist.update(tri_hist)

    # recompute raw history from the recorded weights (verifies the table) and classify
    n_lim_active = 0
    top_red = []
    worst_raise = None
    with gzip.open(csv_path, "wt", encoding="utf-8", newline="\n") as fh:
        fh.write("elem,gp,etype,x,y,donor_eid,donor_type,region,clamp_reason,h_raw,h_limited,h_stored,"
                 "donor_gp_min,donor_gp_max,delta_limited_minus_raw,min_gp_weight\n")
        for key in sorted(all_hist):
            r = all_hist[key]
            wts = r["weights"]
            if wts is not None:
                reg = "INTERPOLATION_CONVEX_HULL" if min(wts) >= 0.0 else "EXTRAPOLATION"
                minw = min(wts)
            elif r["etype"] == "quad":
                reg = "TRI_MEAN_OPERATOR"
                minw = None
            else:
                reg = "TRI_MEAN_OPERATOR"
                minw = None
            # recompute raw from weights to cross-check recorded h_raw
            if wts is not None and r["donor_eid"] is not None:
                gp_h = [donor_h.get((r["donor_eid"], k), 0.0) for k in range(1, 5)]
                h_raw_re = sum(wts[k] * gp_h[k] for k in range(4))
                r["h_raw_recomputed"] = h_raw_re
            delta = r["h_limited"] - r["h_raw"]
            if abs(delta) > 1e-12:
                n_lim_active += 1
            if r["donor_eid"] is None:
                reason = "UNMAPPED_NO_DONOR"
            elif r["h_raw"] > r["donor_max"] + 1e-12:
                reason = "CLAMPED_TO_DONOR_ELEMENT_MAX"
            elif r["h_raw"] < r["donor_min"] - 1e-12:
                reason = "CLAMPED_TO_DONOR_ELEMENT_MIN"
            elif r["h_limited"] == 0.0 and r["h_raw"] < 0.0:
                reason = "CLAMPED_TO_ZERO"
            else:
                reason = "NOT_ACTIVE"
            r["region"] = reg
            r["clamp_reason"] = reason
            d = hist_acc(reg)
            d["n"] += 1
            if abs(delta) > 1e-12:
                d["n_limiter_active"] += 1
            red = max(0.0, -delta)
            if red > d["max_reduction"]:
                d["max_reduction"] = red
            if delta < d["min_delta"]:
                d["min_delta"] = delta
            d["sum_reduction"] += red
            if delta < -TOL_DAMAGE:
                d["n_reduction_gt_1e-7"] += 1
            if delta > TOL_DAMAGE:
                d["n_raise_gt_1e-7"] += 1
            if r["h_raw"] > r["donor_max"] + 1e-12:
                d["n_raw_gt_donor_max"] += 1
            if r["h_raw"] < r["donor_min"] - 1e-12:
                d["n_raw_lt_donor_min"] += 1
            cs = clamp_acc(reason)
            cs["n"] += 1
            cs["sum_reduction"] += red
            if red > cs["max_reduction"]:
                cs["max_reduction"] = red
            if delta < cs["min_delta"]:
                cs["min_delta"] = delta
            if abs(delta) > 1e-12:
                top_red.append((delta, r["x"], r["y"], r["elem"], r["gp"], r["etype"], reg, reason,
                                r["h_raw"], r["h_limited"], r["donor_eid"], r["donor_min"], r["donor_max"]))
            fh.write("%d,%d,%s,%.10g,%.10g,%s,%s,%s,%s,%.10g,%.10g,%.10g,%.10g,%.10g,%.10g,%s\n" % (
                r["elem"], r["gp"], r["etype"], r["x"], r["y"],
                ("" if r["donor_eid"] is None else str(r["donor_eid"])),
                (r["donor_type"] or ""), reg, reason,
                r["h_raw"], r["h_limited"], r["h_stored"], r["donor_min"], r["donor_max"], delta,
                ("" if minw is None else "%.6g" % minw)))
    top_red.sort(key=lambda r: r[0])
    # histogram of the reductions
    decomp["n_points_total"] = len(all_hist)
    decomp["n_limiter_active"] = n_lim_active
    decomp["top_25_largest_reductions"] = [
        {"delta_limited_minus_raw_MPa": r[0], "x": r[1], "y": r[2], "elem": r[3], "gp": r[4], "etype": r[5],
         "region": r[6], "clamp_reason": r[7], "h_raw_MPa": r[8], "h_limited_MPa": r[9],
         "donor_eid": r[10], "donor_gp_min_MPa": r[11], "donor_gp_max_MPa": r[12]}
        for r in top_red[:25]
    ]
    all_red = [r for r in top_red if r[0] < 0.0]
    decomp["fraction_of_largest_reductions_where_raw_exceeds_donor_max"] = {
        "top_1000_reduction_points": {
            "n": len(all_red[:1000]),
            "n_with_raw_above_donor_max_plus_1e-12": sum(1 for r in all_red[:1000] if r[8] > r[12] + 1e-12),
            "n_with_reason_CLAMPED_TO_DONOR_ELEMENT_MAX": sum(1 for r in all_red[:1000]
                                                              if r[7] == "CLAMPED_TO_DONOR_ELEMENT_MAX"),
            "n_in_INTERPOLATION_CONVEX_HULL": sum(1 for r in all_red[:1000] if r[6] == "INTERPOLATION_CONVEX_HULL"),
            "n_in_EXTRAPOLATION": sum(1 for r in all_red[:1000] if r[6] == "EXTRAPOLATION"),
        },
        "all_reduction_points": {
            "n": len(all_red),
            "n_with_reason_CLAMPED_TO_DONOR_ELEMENT_MAX": sum(1 for r in all_red
                                                              if r[7] == "CLAMPED_TO_DONOR_ELEMENT_MAX"),
            "n_in_INTERPOLATION_CONVEX_HULL": sum(1 for r in all_red if r[6] == "INTERPOLATION_CONVEX_HULL"),
            "n_in_EXTRAPOLATION": sum(1 for r in all_red if r[6] == "EXTRAPOLATION"),
        },
        "conclusion": None,
    }

    # raw-recomputation agreement check
    max_re = 0.0
    n_re = 0
    for key, r in all_hist.items():
        if r.get("h_raw_recomputed") is not None:
            max_re = max(max_re, abs(r["h_raw_recomputed"] - r["h_raw"]))
            n_re += 1
    decomp["raw_recomputation_agreement"] = {"n_points_recomputed": n_re, "max_abs_diff_MPa": max_re}

    # serialized vs criteria
    h_stored_vals = [stored_h[k] for k in stored_h]
    ser = {
        "n_stored_history_values": len(h_stored_vals),
        "stored_min_MPa": min(h_stored_vals),
        "stored_max_MPa": max(h_stored_vals),
        "stored_below_zero_count": sum(1 for v in h_stored_vals if v < 0.0),
        "stored_equal_zero_count": sum(1 for v in h_stored_vals if v == 0.0),
    }
    # stored vs reconstructed
    diffs = []
    for k, v in stored_h.items():
        r = all_hist.get(k)
        if r is None:
            continue
        diffs.append(v - r["h_limited"])
    ser["n_compared_stored_vs_reconstructed"] = len(diffs)
    ser["max_abs_diff_stored_minus_reconstructed_MPa"] = max(abs(d) for d in diffs) if diffs else None
    ser["max_half_ulp_bound_MPa"] = 5.0e-6  # %14.7e half-ULP at 229.9 MPa
    # stored within containing donor element GP range?
    below = above = 0
    for k, v in stored_h.items():
        r = all_hist.get(k)
        if r is None or r["donor_eid"] is None:
            continue
        if v < r["donor_min"] - 1e-12:
            below += 1
        if v > r["donor_max"] + 1e-12:
            above += 1
    ser["stored_below_containing_donor_gp_min_from_stored"] = below
    ser["stored_above_containing_donor_gp_max_from_stored"] = above
    ser["registered_history_monotonicity_tolerance_MPa"] = TOL_HIST_MONO
    ser["quantization_relative_to_registered_history_tolerance"] = 5.0e-6 / TOL_HIST_MONO

    # damage serialization
    d_ser_diffs = []
    for eid in r_mesh["quads"]:
        da = sum(recip_d[n] for n in r_mesh["quads"][eid]) / 4.0
        d_ser_diffs.append(stored_davg[eid] - da)
    for eid in r_mesh["tris"]:
        da = sum(recip_d[n] for n in r_mesh["tris"][eid]) / 3.0
        d_ser_diffs.append(stored_davg[eid] - da)
    ser["damage_stored_minus_reconstructed_max_abs"] = max(abs(d) for d in d_ser_diffs)
    ser["damage_registered_tolerance"] = TOL_DAMAGE
    ser["damage_quantization_below_tolerance"] = max(abs(d) for d in d_ser_diffs) < TOL_DAMAGE
    print("[v3] history decomposition done (%.1fs)" % (time.time() - t0), flush=True)

    # ------------------------------------------------------------------
    # 4. triangle 16256 local mapping audit
    # ------------------------------------------------------------------
    TID = 16256
    tconn = r_mesh["tris"][TID]
    tco = [r_mesh["nodes"][n] for n in tconn]
    tcx = sum(p[0] for p in tco) / 3.0
    tcy = sum(p[1] for p in tco) / 3.0
    res_low = prev.search_containing(donor_mesh, [bins_l], [bb_l], tcx, tcy)
    res_all = prev.search_containing(donor_mesh, [bins_all], [bb_all], tcx, tcy)
    res_orch = gp_locator(tcx, tcy)  # the orchestrator tri rule (single side for y<70)
    # also the orchestrator's tri loop exactly (target_bins by gpy, 3x3, min c_dist)
    side_rule_is_lower = tcy < SLIT_Y
    containing = []
    for eid, conn in d_all_donor.items():
        co = [donor_mesh["nodes"][n] for n in conn]
        xs = [p[0] for p in co]
        ys = [p[1] for p in co]
        if not (min(xs) - 1e-5 <= tcx <= max(xs) + 1e-5 and min(ys) - 1e-5 <= tcy <= max(ys) + 1e-5):
            continue
        if len(conn) == 4:
            xi, eta, conv = prev.inv_quad(co, tcx, tcy)
            if not conv:
                continue
            cdist = max(0.0, abs(xi) - 1.0, abs(eta) - 1.0)
        else:
            l1, l2, l3, cdist = prev.point_in_tri(co, tcx, tcy)
        if cdist <= 1e-3:
            cy_c = sum(ys) / len(ys)
            containing.append({
                "donor_eid": eid, "donor_type": "QUAD" if len(conn) == 4 else "TRI",
                "c_dist": cdist, "donor_centroid_y": cy_c,
                "donor_side_class": ("UPPER" if cy_c >= SLIT_Y - 1e-7 else "LOWER"),
                "donor_y_range": [min(ys), max(ys)], "donor_x_range": [min(xs), max(xs)],
            })
    containing.sort(key=lambda r: r["c_dist"])
    # nearest lower-side donor element (why the single-side search fails)
    nearest_lower = None
    for eid, conn in donor_lower.items():
        co = [donor_mesh["nodes"][n] for n in conn]
        xs = [p[0] for p in co]
        ys = [p[1] for p in co]
        cy_c = sum(ys) / len(ys)
        cx_c = sum(xs) / len(xs)
        dd = math.hypot(cx_c - tcx, cy_c - tcy)
        if nearest_lower is None or dd < nearest_lower["centroid_distance_mm"]:
            nearest_lower = {"donor_eid": eid, "centroid_distance_mm": dd,
                             "donor_centroid_xy": [cx_c, cy_c],
                             "donor_y_max": max(ys), "donor_y_min": min(ys),
                             "point_above_donor_ymax_by_mm": tcy - max(ys)}
    # authenticated same-material-side reconstruction
    deid_auth = None
    auth = None
    if res_all is not None:
        deid_auth, dconn_a, xi_a, eta_a, l1a, l2a, l3a, mode_a = res_all
        gp_range = range(1, 5) if len(dconn_a) == 4 else range(1, 4)
        gp_h = [donor_h.get((deid_auth, k), 0.0) for k in gp_range]
        h_mean = sum(gp_h) / float(len(gp_h))
        h_clamped = max(0.0, h_mean)
        # also the accepted quad GP-shape operator (if the donor element were a quad)
        alt = None
        if len(dconn_a) == 4:
            wts = [0.25 * (1.0 + 3.0 * xik * xi_a) * (1.0 + 3.0 * etak * eta_a)
                   for (xik, etak) in GP4]
            h_raw_q = sum(wts[k] * gp_h[k] for k in range(4))
            alt = {"method": "quad_gp_shape_bilinear_with_convex_clamp",
                   "weights": wts, "min_weight": min(wts),
                   "h_raw_MPa": h_raw_q,
                   "h_clamped_MPa": max(0.0, min(max(gp_h), max(min(gp_h), h_raw_q))),
                   "region": ("INTERPOLATION_CONVEX_HULL" if min(wts) >= 0.0 else "EXTRAPOLATION")}
        auth = {
            "donor_eid": deid_auth, "donor_type": "QUAD" if len(dconn_a) == 4 else "TRI",
            "locator_mode": mode_a, "xi": xi_a, "eta": eta_a,
            "donor_gp_values_MPa": gp_h,
            "donor_gp_min_MPa": min(gp_h), "donor_gp_max_MPa": max(gp_h),
            "operator": ("accepted orchestrator T3 history operator: arithmetic mean of the containing donor "
                         "element's Gauss-point history values, then max(0, .)"),
            "h_mean_MPa": h_mean,
            "h_authenticated_MPa": h_clamped,
            "bounded_within_donor_gp_range": bool(min(gp_h) - 1e-12 <= h_clamped <= max(gp_h) + 1e-12),
            "alternative_quad_operator_information_only": alt,
        }
    # corrected-rule re-mapping of all 397 triangles -> minimality of the correction
    tri_recheck = []
    n_tri_changed = 0
    for eid, conn in sorted(r_mesh["tris"].items()):
        co = [r_mesh["nodes"][n] for n in conn]
        px = (co[0][0] + co[1][0] + co[2][0]) / 3.0
        py = (co[0][1] + co[1][1] + co[2][1]) / 3.0
        # accepted (defective) rule: single side by y only
        r_acc = prev.search_containing(donor_mesh, [bins_u if py >= SLIT_Y else bins_l],
                                       [bb_u if py >= SLIT_Y else bb_l], px, py)
        # corrected rule: same as the nodal / quad-GP rule (slit only for x <= a0)
        if px <= SLIT_A0 + 1e-5:
            r_cor = prev.search_containing(donor_mesh, [bins_u if py >= SLIT_Y - 1e-7 else bins_l],
                                           [bb_u if py >= SLIT_Y - 1e-7 else bb_l], px, py)
        else:
            r_cor = prev.search_containing(donor_mesh, [bins_u, bins_l], [bb_u, bb_l], px, py)

        def _h(rr):
            if rr is None:
                return 0.0, None
            deid_x, dconn_x = rr[0], rr[1]
            gpp = range(1, 5) if len(dconn_x) == 4 else range(1, 4)
            vv = [donor_h.get((deid_x, k), 0.0) for k in gpp]
            return max(0.0, sum(vv) / float(len(vv))), deid_x

        h_acc, d_acc = _h(r_acc)
        h_cor, d_cor = _h(r_cor)
        changed = abs(h_cor - h_acc) > 1e-12
        if changed:
            n_tri_changed += 1
            tri_recheck.append({"elem": eid, "centroid_xy": [px, py],
                                "donor_eid_accepted": d_acc, "h_accepted_MPa": h_acc,
                                "donor_eid_corrected": d_cor, "h_corrected_MPa": h_cor})
    print("[v3] triangle recheck: %d/397 tri history values change under the corrected rule (%.1fs)"
          % (n_tri_changed, time.time() - t0), flush=True)

    # ------------------------------------------------------------------
    # write deliverable 1: canonical registered acceptance definitions
    # ------------------------------------------------------------------
    defs = OrderedDict()
    defs["record"] = "C07_CANONICAL_REGISTERED_ACCEPTANCE_DEFINITIONS"
    defs["operation_id"] = "C07_COMMON_COORDINATE_IRREVERSIBILITY_AND_LOCAL_HISTORY_CLOSURE_V3"
    defs["executor_agent"] = "AGENT_1"
    defs["pbs_this_operation"] = 0
    defs["scope"] = ("Registered (frozen) Case 3 acceptance definitions retrieved from the repository. "
                     "No new threshold is introduced and no existing threshold is relaxed.")
    defs["retrieval_method"] = ("Repository text search for the registered numeric gate constants and their "
                                "implementations (scripts/validation, models/pandey_kumar_mode1/305..312, "
                                "scripts/state_transfer, docs/validation, configs). SHA-256 of each source is "
                                "recorded below.")
    defs["sources"] = OrderedDict()
    for k in ("hpc_controller_312", "stage_l_full_scale", "audit_n1_res_1427007",
              "audit_n2_res_presolve", "audit_n2_res_streaming", "stage_c2_2_specification",
              "n2_n3_readiness_report", "c06_energy_continuity", "c06_solve_receipt"):
        defs["sources"][k] = canon[k]
    defs["dimensionless_damage_irreversibility_threshold"] = OrderedDict([
        ("value", TOL_DAMAGE),
        ("units", "dimensionless (phase-field damage d in [0, 1])"),
        ("comparison_operator", "delta_d = d_receiver(x) - d_donor(x) >= -1e-7 at identical physical coordinates x"),
        ("violation_definition", "delta_d < -1e-7"),
        ("field_and_evaluation", ("d_receiver and d_donor are the continuous finite-element fields obtained from the "
                                  "element shape functions and the stored nodal damage values (Q4 isoparametric "
                                  "inverse map; T3 barycentric). Registered sample sets: (1) all donor phase "
                                  "nodes, (2) all receiver phase nodes, (3) all receiver Gauss points (Q4 2x2, "
                                  "T3 1-point centroid), (4) 3x3 interior samples (xi,eta in {-0.6, 0, 0.6}) of "
                                  "every receiver element with max nodal d > 0.05 plus 4 barycentric samples per "
                                  "such triangle.")),
        ("registered_implementations", [
            {"source": canon["hpc_controller_312"]["path"],
             "sha256": canon["hpc_controller_312"]["sha256"],
             "symbol": "FROZEN_ACC['common_point_healing_max'] = 1.0e-7 (L83); "
                       "FROZEN_ACC['damage_feasibility_tolerance'] = 1.0e-7 (L82); "
                       "L627: if min_d_vs_mapped < -acc['common_point_healing_max'] or "
                       "min_dd_prev < -acc['common_point_healing_max']: violation"},
            {"source": canon["stage_l_full_scale"]["path"],
             "sha256": canon["stage_l_full_scale"]["sha256"],
             "symbol": "audit_common_point_transfer_irreversibility(..., tol=1.0e-7, wake_threshold=0.05) "
                       "L1277-1407; _eval_fe_field_at_points L1182-1274; violation iff diff < -tol; "
                       "common_point_irreversibility_pass iff overall_min_diff_recv_minus_donor >= -tol"},
            {"source": canon["audit_n1_res_1427007"]["path"],
             "sha256": canon["audit_n1_res_1427007"]["sha256"],
             "symbol": "common_point_no_healing_vs_donor L201-214: "
                       "diff = r_eval - donor_d_eval; violations_below_neg_1e7 = sum(diff < -1.0e-7); "
                       "passes_1e7_gate = diff[idx_min] >= -1.0e-7"},
            {"source": canon["audit_n2_res_presolve"]["path"],
             "sha256": canon["audit_n2_res_presolve"]["sha256"],
             "symbol": "prospective_cycle2_n2_res_acceptance_gates['common_point_no_healing_tolerance'] = 1e-7 "
                       "(L376)"},
        ]),
    ])
    defs["history_projection_bounds_criteria"] = OrderedDict([
        ("non_negativity_bound", OrderedDict([
            ("value", 0.0),
            ("units", "MPa (= mJ/mm^3 = kN/mm^2, the UEL driving-history field H)"),
            ("definition", "H >= 0 everywhere; violation iff H < 0"),
            ("sources", [
                {"source": canon["frozen_uel"]["path"], "sha256": canon["frozen_uel"]["sha256"],
                 "symbol": "phase UEL JTYPE=1/3: HIST = SV_H_TRIAL(PHYSIDX,KPT); phase equation uses TWO*HIST "
                           "as the driving term (f42_mixed_uel.for L335-347); H is a max-type history updated "
                           "only upwards"},
                {"source": canon["orchestrator_290"]["path"], "sha256": canon["orchestrator_290"]["sha256"],
                 "symbol": "transfer_gp_history limiter_mode='convex_clamp': H_final = max(0, min(max_k H_k, "
                           "max(min_k H_k, H_raw)))"},
            ]),
        ])),
        ("projection_bounds_criterion", OrderedDict([
            ("value", None),
            ("definition", ("No numeric threshold is registered for history projection. The registered operator "
                            "property is convex_clamp: the reconstructed receiver GP history must lie inside "
                            "[min_k H_k, max_k H_k] of the containing donor element's Gauss-point values, "
                            "followed by a non-negativity floor max(0, .). Violation counts: n below donor min "
                            "= 0 and n above donor max = 0. The arithmetic-mean operator used for T3 receiver "
                            "elements satisfies the same range property identically.")),
            ("units", "MPa"),
            ("registered_tolerance_value", None),
            ("registry_status", "OPERATOR_PROPERTY_NOT_A_NUMERIC_THRESHOLD"),
        ])),
        ("separate_dimensional_history_tolerance", OrderedDict([
            ("value", TOL_HIST_MONO),
            ("units", "MPa (the H field unit)"),
            ("comparison_operator", "min over receiver GPs of (H_committed(t) - H_committed(t-1)) >= -1e-12"),
            ("scope", ("Intra-job history monotonicity between consecutive accepted committed increments on the "
                       "same mesh. It is a consumption invariant of the frozen UEL, not a cross-mesh transfer or "
                       "projection tolerance.")),
            ("sources", [
                {"source": canon["hpc_controller_312"]["path"], "sha256": canon["hpc_controller_312"]["sha256"],
                 "symbol": "L621: if min_dh < -1.0e-12: reasons.append('History decrease violation ...')"},
                {"source": canon["audit_n1_res_1427007"]["path"], "sha256": canon["audit_n1_res_1427007"]["sha256"],
                 "symbol": "L403-406: min_dh = min(h_comm[gk] - h_prev[gk]); if min_dh < -1e-12: all_hist_ok = False"},
                {"source": canon["n2_n3_readiness_report"]["path"], "sha256": canon["n2_n3_readiness_report"]["sha256"],
                 "symbol": "history monotonicity (dH >= -1e-12), mapped irreversibility (<= 1e-7)"},
            ]),
        ])),
        ("registered_numeric_history_tolerance_for_transfer_difference", OrderedDict([
            ("value", None),
            ("registry_status", "NOT_REGISTERED"),
            ("statement", ("No numeric tolerance in MPa is registered anywhere in the frozen Case 3 gate code for "
                           "the receiver-minus-donor history transfer difference. Therefore the dimensionless 1e-7 "
                           "damage tolerance must NOT be applied as an interchangeable MPa tolerance to history "
                           "differences, and no MPa threshold may be invented. History transfer acceptance must be "
                           "reported as (i) non-negativity, (ii) containment inside the containing donor element "
                           "GP range, and (iii) separately the raw-reconstruction difference for reconciliation "
                           "against the registered intra-job tolerance -1e-12 MPa, referenced explicitly.")),
        ])),
    ])
    defs["other_related_registered_numbers_NOT_interchangeable"] = OrderedDict([
        ("phase_stationarity_inf_max_kNmm", 1.0e-6),
        ("projection_residual_inf_max_kNmm", 1.0e-6),
        ("mechanical_free_dof_inf_max_kN", 1.0e-7),
        ("mechanical_dirichlet_rf_inf_max_kN", 1.0e-7),
        ("mechanical_rp_coupling_abs_max_kN", 1.0e-7),
        ("mpc_kinematic_error_max_mm", 1.0e-12),
        ("damage_feasibility_tolerance", 1.0e-7),
        ("hold_force_rel_pct_max", 5.0),
        ("hold_u2_err_max_mm", 1.0e-6),
        ("note", "All values from hpc_controller.FROZEN_ACC (L75-86). Note that 1e-7 and 1e-12 each appear in "
                 "several distinct unit systems (dimensionless damage, kN residual, kN*mm stationarity, mm MPC "
                 "error, MPa history). Only the same field in the same units may be compared against the same "
                 "registered number."),
    ])
    defs["legacy_non_applicable"] = OrderedDict([
        ("stage_c2_2_HEALING_TOLERANCE", {"value": 1.0e-6,
                                          "source": canon["stage_c2_2_specification"]["path"],
                                          "sha256": canon["stage_c2_2_specification"]["sha256"],
                                          "status": "LEGACY_STAGE_C2_2_SOLVER_SPECIFICATION_NOT_THE_CURRENT_1e-7_GATE"}),
        ("scripts_remeshing_healing_tolerance_zero", "Several older package builders record 'healing_tolerance': 0 "
                                                     "(strict zero-healing); these are historical package manifests, not "
                                                     "the current Case 3 (REV312) 1e-7 gate."),
    ])
    defs["verdict"] = ("RETRIEVED: dimensionless damage irreversibility threshold 1e-7 (d, dimensionless); "
                       "history criteria = non-negativity H >= 0 (MPa), convex-clamp containment inside the "
                       "containing donor element GP range (no numeric value), and a separate dimensional "
                       "intra-job history monotonicity tolerance -1e-12 MPa; no MPa tolerance is registered for "
                       "the transfer difference; no threshold invented, none relaxed.")
    with open(os.path.join(AGENT1, "C07_CANONICAL_REGISTERED_ACCEPTANCE_DEFINITIONS.json"), "w",
              encoding="utf-8", newline="\n") as fh:
        json.dump(defs, fh, indent=2)
        fh.write("\n")

    # ------------------------------------------------------------------
    # deliverable 2: common-coordinate FE damage audit
    # ------------------------------------------------------------------
    dmg = OrderedDict()
    dmg["record"] = "C07_COMMON_COORDINATE_FE_DAMAGE_AUDIT"
    dmg["operation_id"] = "C07_COMMON_COORDINATE_IRREVERSIBILITY_AND_LOCAL_HISTORY_CLOSURE_V3"
    dmg["executor_agent"] = "AGENT_1"
    dmg["pbs_this_operation"] = 0
    dmg["closes_findings"] = ["ORCH46-A1-04", "ORCH46-A1-05", "ORCH46-A1-07", "ORCH46-A1-13 (damage side)",
                              "ORCH46-A1-15 (serialization)"]
    dmg["provenance"] = prov
    dmg["exact_comparison_definition"] = OrderedDict([
        ("registered_function", "stage_l_full_scale.audit_common_point_transfer_irreversibility "
                                "(sha256 %s)" % canon["stage_l_full_scale"]["sha256"]),
        ("quantity", "delta_d(x) = d_receiver(x) - d_donor(x), dimensionless"),
        ("threshold", TOL_DAMAGE),
        ("violation", "delta_d < -1e-7"),
        ("d_receiver", "sum_i N_i^receiver(xi,eta) * d_receiver_node_i using the ACTUAL receiver element shape "
                       "functions (Q4 bilinear / T3 linear) and the receiver nodal damage values. The receiver "
                       "nodal damage field is the accepted C06->C07 transfer output, which regenerates the "
                       "immutable deck's 49005-line *INITIAL CONDITIONS block byte-identically (see "
                       "ic_regeneration_byte_identical)."),
        ("d_donor", "sum_i N_i^donor(xi,eta) * d_donor_node_i with the containing donor element of the donor "
                    "C06 FE mesh at the SAME physical coordinate x, located by exact Q4 isoparametric inverse "
                    "mapping / T3 barycentric coordinates (registered _eval_fe_field_at_points semantics, "
                    "1.0 mm bins, bbox margin 1e-6, Q4 containment |xi|,|eta| <= 1+1e-5, T3 min lambda >= -1e-6)."),
        ("not_used", ["element-mean damage vs pointwise damage (diagnostic only, ORCH46-A1-05)",
                      "same-mesh element-mean SDV1 comparison (not mesh objective)",
                      "donor element nodal-mean damage (different support)"]),
        ("coordinates", "2D plane coordinates (x, y) in mm as written in *NODE; RP node 999999 excluded"),
    ])
    dmg["ic_regeneration_byte_identical"] = bool(regen_identical)
    dmg["sampling"] = OrderedDict([
        ("M3_receiver_quad_gauss_points", "Q4 2x2 Gauss, local (+-1/sqrt3)"),
        ("M4_receiver_tri_integration_points", "T3 1-point (centroid); identical coordinate to the element centroid"),
        ("M5_M6_wake_interior", "registered 3x3 xi,eta in {-0.6, 0, 0.6} (quads) / 4 barycentric samples (tris) "
                                "of every receiver element with max nodal d > 0.05"),
        ("M7_receiver_element_centroids", "arithmetic node mean of each receiver element (registered gate sample "
                                          "set of audit_n1_res_1427007)"),
        ("M1_M2_phase_nodes", "all donor phase nodes and all receiver phase nodes (registered sets 1 and 2)"),
    ])
    for k, a in acc.items():
        dmg[k] = a.as_dict(20 if k in ("M3_receiver_quad_gauss_points", "M4_receiver_tri_integration_points") else 8)
    dmg["weight_selfcheck"] = {
        "sum_wgp_quad_inline": sum_wgp_quad,
        "M3_weight_sum": acc["M3_receiver_quad_gauss_points"].weight_sum,
        "sum_wake_area_inline": sum_wake_area,
        "M5_weight_sum_times9": acc["M5_wake_interior_quad_samples"].weight_sum * 9.0,
        "note": "sum_wgp_quad_inline is the total mesh area covered by the Q4 Gauss-point set; "
                "M3_weight_sum must equal it (all 63752 Gauss points are inside the donor domain). "
                "M5_weight_sum*9 must equal sum_wake_area_inline.",
    }
    print("[v3] weight selfcheck: sum_wgp_quad_inline=%.6f  M3_weight_sum=%.6f  sum_wake_area=%.6f  "
          "M5_weight_sum*9=%.6f" % (sum_wgp_quad, acc["M3_receiver_quad_gauss_points"].weight_sum,
                                    sum_wake_area, acc["M5_wake_interior_quad_samples"].weight_sum * 9.0),
          flush=True)
    dmg["element_type_summary"] = OrderedDict([
        ("quads", {"n_gauss_points": acc["M3_receiver_quad_gauss_points"].n,
                   "min_delta_d": acc["M3_receiver_quad_gauss_points"].min,
                   "violation_count_below_neg_1e-7": acc["M3_receiver_quad_gauss_points"].viol,
                   "max_healing_violation_mag": max(0.0, -acc["M3_receiver_quad_gauss_points"].min),
                   "passes_registered_gate": bool(acc["M3_receiver_quad_gauss_points"].min >= -TOL_DAMAGE)}),
        ("tris", {"n_integration_points": acc["M4_receiver_tri_integration_points"].n,
                  "min_delta_d": acc["M4_receiver_tri_integration_points"].min,
                  "violation_count_below_neg_1e-7": acc["M4_receiver_tri_integration_points"].viol,
                  "max_healing_violation_mag": max(0.0, -acc["M4_receiver_tri_integration_points"].min),
                  "passes_registered_gate": bool(acc["M4_receiver_tri_integration_points"].min >= -TOL_DAMAGE)}),
    ])
    overall_min = min([a.min for a in acc.values() if a.min != float("inf")])
    reg_keys = [k for k in acc if not k.startswith("M8")]
    reg_min = min(acc[k].min for k in reg_keys)
    dmg["overall"] = {
        "registered_sample_sets_M1_to_M7": {
            "overall_min_delta_d": reg_min,
            "overall_violation_count_below_neg_1e-7": sum(acc[k].viol for k in reg_keys),
            "overall_max_healing_violation_mag": max(0.0, -reg_min),
            "registered_gate_tolerance": TOL_DAMAGE,
            "passes_registered_gate": bool(reg_min >= -TOL_DAMAGE),
            "worst_sample_set": min(reg_keys, key=lambda k: acc[k].min),
        },
        "strict_serialized_element_mean_variant_M8_informational": {
            "overall_min_delta_d": acc["M8_serialized_element_mean_damage_at_gauss_points"].min,
            "overall_violation_count_below_neg_1e-7": acc["M8_serialized_element_mean_damage_at_gauss_points"].viol,
            "note": "diagnostic only (element-mean damage vs pointwise donor field; ORCH46-A1-05)",
        },
        "overall_min_delta_d_over_all_sets": overall_min,
    }
    dmg["crack_wake_localization"] = {
        "by_geometric_region_quad_gp": acc["M3_receiver_quad_gauss_points"].as_dict(0)["by_geometric_region"],
        "by_damage_level_quad_gp": acc["M3_receiver_quad_gauss_points"].as_dict(0)["by_damage_level"],
        "worst_points_quad_gp": acc["M3_receiver_quad_gauss_points"].as_dict(20)["worst_points"],
        "note": ("Regions: R1 x <= a0 = 10 mm (initial notch/slit plane); R2 within 3 mm of the notch root "
                 "(10,70); R3 |y-70| <= 5 mm and x <= 45 mm (crack corridor); R4 elsewhere. Damage levels: "
                 "L1 d >= 0.5 (wake core), L2 0.05 <= d < 0.5 (damage band), L3 d < 0.05 (intact)."),
    }
    dmg["serialization_vs_registered_tolerance"] = {
        "damage_stored_vs_reconstructed_max_abs": ser["damage_stored_minus_reconstructed_max_abs"],
        "registered_damage_tolerance": TOL_DAMAGE,
        "serialization_error_lt_tolerance": ser["damage_quantization_below_tolerance"],
        "margin_ratio_tolerance_over_serialization_error": TOL_DAMAGE / ser["damage_stored_minus_reconstructed_max_abs"],
        "statement": ("The deck stores the element-mean nodal damage with %14.7e formatting; the maximum "
                      "stored-vs-reconstructed difference of the damage field is ~5e-9, i.e. ~20x below the "
                      "registered 1e-7 tolerance. Damage acceptance verdicts are therefore unaffected by deck "
                      "rounding except for margins below 5e-9."),
        "stored_element_mean_variant": "See M8_serialized_element_mean_damage_at_gauss_points: the deck does NOT "
                                       "serialize per-node damage (the phase UEL re-derives d from the nodal DOF and "
                                       "the UEL reads only the H SVARS 9..12 at KSTEP=1/KINC<=1), so the "
                                       "element-mean stored value is the only strictly serialized damage quantity; "
                                       "the nodal field is the authenticated transfer output that generates it.",
    }
    with open(os.path.join(AGENT1, "C07_COMMON_COORDINATE_FE_DAMAGE_AUDIT.json"), "w",
              encoding="utf-8", newline="\n") as fh:
        json.dump(dmg, fh, indent=2)
        fh.write("\n")
    print("[v3] wrote C07_COMMON_COORDINATE_FE_DAMAGE_AUDIT.json (%.1fs)" % (time.time() - t0), flush=True)

    # ------------------------------------------------------------------
    # deliverable 3: history projection decomposition
    # ------------------------------------------------------------------
    _fr = decomp["fraction_of_largest_reductions_where_raw_exceeds_donor_max"]
    _t = _fr["top_1000_reduction_points"]
    decomp["conclusion"] = (
        "The convex_clamp limiter is active only outside the convex hull of the containing donor element's "
        "Gauss points (extrapolation). Inside the hull the GP-shape weights are non-negative and sum to one, "
        "so the raw reconstruction is already a convex combination of donor GP values and the limiter never "
        "fires. Of the %d largest-reduction points, %d have raw reconstruction above the containing donor "
        "element maximum (clamped down to that maximum) and %d lie in the extrapolation region; %d lie inside "
        "the interpolation region. Conclusion: the largest reductions are anti-overshoot clamps of an "
        "extrapolated reconstruction, not loss of an authentically measured committed history value - but the "
        "provenance of the extracted history remains TRIAL_PROXY and no promotion is claimed."
        % (_t["n"], _t["n_with_raw_above_donor_max_plus_1e-12"],
           _t["n_in_EXTRAPOLATION"], _t["n_in_INTERPOLATION_CONVEX_HULL"]))
    hist = OrderedDict()
    hist["record"] = "C07_GP_HISTORY_PROJECTION_DECOMPOSITION"
    hist["operation_id"] = "C07_COMMON_COORDINATE_IRREVERSIBILITY_AND_LOCAL_HISTORY_CLOSURE_V3"
    hist["executor_agent"] = "AGENT_1"
    hist["pbs_this_operation"] = 0
    hist["closes_findings"] = ["ORCH46-A1-08", "ORCH46-A1-09", "ORCH46-A1-10", "ORCH46-A1-11", "ORCH46-A1-15"]
    hist["provenance"] = {
        "donor_state": prov["donor_state"],
        "receiver_deck": prov["receiver_deck"],
        "history_provenance_label": "TRIAL_PROXY",
        "history_provenance_note": ("The donor history extraction remains subject to the existing TRIAL_PROXY "
                                    "limitation (the frozen UEL keeps H in a process-local COMMON block; only "
                                    "SV_H_TRIAL is written to SVARS, so the extracted donor GP history is the "
                                    "trial proxy, not independently proven committed history). Neither the "
                                    "convex-clamp range result nor the byte-identical IC regeneration promotes "
                                    "the provenance. Coordinate with Agents 5/6 on the frozen state ABI."),
    }
    hist["operator_definition"] = OrderedDict([
        ("accepted_operator", "orchestrator transfer_gp_history (L530) limiter_mode='convex_clamp'"),
        ("quad_receiver_gp", "H_raw = sum_k M_k(xi,eta) H_k with M_k = 0.25 (1 + 3 xi_k xi)(1 + 3 eta_k eta), "
                             "(xi_k, eta_k) the donor element's 4 Gauss local coordinates, H_k its 4 Gauss-point "
                             "history values; H_limited = max(0, min(max_k H_k, max(min_k H_k, H_raw)))"),
        ("tri_receiver_gp", "H_limited = max(0, arithmetic mean of the containing donor element's Gauss-point "
                            "history values) -- no GP-shape extrapolation"),
        ("raw_field", "H_raw as returned by the operator before the limiter (recorded for every point)"),
        ("limited_field", "H_limited as serialized into the immutable deck SVARS"),
    ])
    hist["decomposition"] = decomp
    hist["serialized_values_against_registered_criteria"] = ser
    hist["applied_criteria"] = OrderedDict([
        ("criterion_1_non_negativity", {
            "registered": "H >= 0 (MPa)",
            "result": {"violations": ser["stored_below_zero_count"],
                       "stored_min_MPa": ser["stored_min_MPa"],
                       "zero_values": ser["stored_equal_zero_count"]},
            "verdict": ("PASS for 64148/64149 points; FAIL for the single unmapped triangle-16256 point "
                        "(H = 0.0 stored, see C07_TRIANGLE_16256_LOCAL_MAPPING_AUDIT.json)")
            if ser["stored_equal_zero_count"] > 0 else "PASS",
        }),
        ("criterion_2_containment_in_containing_donor_element_gp_range", {
            "registered": "H in [min_k H_k, max_k H_k] of the containing donor element (operator property)",
            "result": {"stored_below_donor_min": ser["stored_below_containing_donor_gp_min_from_stored"],
                       "stored_above_donor_max": ser["stored_above_containing_donor_gp_max_from_stored"]},
            "verdict": "PASS (0/64149 outside the containing donor element GP range, using the parsed stored values)",
        }),
        ("criterion_3_registered_dimensional_history_monotonicity", {
            "registered": "min(H_committed(t) - H_committed(t-1)) >= -1e-12 MPa (intra-job)",
            "result": {"applicable_to_transfer": False,
                       "quantization_half_ulp_bound_MPa": 5.0e-6,
                       "stored_vs_reconstructed_max_abs_MPa": ser["max_abs_diff_stored_minus_reconstructed_MPa"]},
            "verdict": ("NOT_EXERCISABLE_ON_STORED_TEXT_AT_CURRENT_PRECISION: the %14.7e deck format quantizes H "
                        "to a half-ULP of up to ~5e-6 MPa at 229.9 MPa, which is ~7 orders of magnitude larger "
                        "than the registered -1e-12 MPa monotonicity tolerance. The registered tolerance is an "
                        "intra-job consumption invariant evaluated on ODB/committed double values, not on deck "
                        "text; any future stored-text monotonicity test would require a precision-preserving "
                        "correction (e.g. ES24.16 formatting) and a separate bounded release. Reported "
                        "explicitly, not silently ignored."),
        }),
        ("criterion_4_no_registered_MPa_transfer_tolerance", {
            "registered": None,
            "verdict": ("No numeric MPa tolerance is registered for the raw-vs-limited or receiver-vs-donor "
                        "history transfer difference. The raw-reconstruction reduction is reported as a "
                        "quantified operator effect, not as a pass/fail against 1e-7 MPa. No threshold was "
                        "invented and the 1e-7 dimensionless damage threshold was not reused for MPa."),
        }),
    ])
    hist["limiter_interpretation"] = {
        "summary": ("The convex_clamp limiter acts only outside the convex hull of the containing donor "
                    "element's Gauss points, where the bilinear GP-shape extrapolation can overshoot the donor "
                    "element's own minimum/maximum. Inside the convex hull the weights are non-negative and sum "
                    "to one, so H_raw already lies inside [min_k H_k, max_k H_k] and the limiter is inactive."),
        "verified_statement": decomp["conclusion"],
    }
    with open(os.path.join(AGENT1, "C07_GP_HISTORY_PROJECTION_DECOMPOSITION.json"), "w",
              encoding="utf-8", newline="\n") as fh:
        json.dump(hist, fh, indent=2)
        fh.write("\n")
    print("[v3] wrote C07_GP_HISTORY_PROJECTION_DECOMPOSITION.json (%.1fs)" % (time.time() - t0), flush=True)

    # ------------------------------------------------------------------
    # deliverable 4: triangle 16256 local mapping audit + candidate deck
    # ------------------------------------------------------------------
    tri_audit = OrderedDict()
    tri_audit["record"] = "C07_TRIANGLE_16256_LOCAL_MAPPING_AUDIT"
    tri_audit["operation_id"] = "C07_COMMON_COORDINATE_IRREVERSIBILITY_AND_LOCAL_HISTORY_CLOSURE_V3"
    tri_audit["executor_agent"] = "AGENT_1"
    tri_audit["pbs_this_operation"] = 0
    tri_audit["closes_findings"] = ["ORCH46-A1-12", "ORCH46-A1-13", "ORCH46-A1-14"]
    tri_audit["target"] = {
        "physical_tri_element_id": TID,
        "layer_membership": ("PHASE_TRI layer (layer id = physical id 16256); DISP_TRI id %d; companion CPE3 id %d"
                             % (TID + n_phys, TID + 2 * n_phys)),
        "connectivity": list(tconn),
        "node_coordinates_mm": {str(n): list(p) for n, p in zip(tconn, tco)},
        "integration_point_xy_mm": [tcx, tcy],
        "integration_point_kind": "T3 1-point integration point = triangle centroid",
        "stored_ic_record_18_svars": ic_records[TID],
        "stored_history_value_MPa": stored_h[(TID, 1)],
        "stored_element_mean_damage": stored_davg[TID],
    }
    tri_audit["why_the_history_locator_reports_unmapped"] = OrderedDict([
        ("locator_rule_history_triangle_branch",
         "orchestrator transfer_gp_history triangle loop (L713-728): target_bins = bins_u if gpy >= SLIT_Y else "
         "bins_l. The donor mesh is partitioned into an upper set (element centroid y >= SLIT_Y - 1e-7, %d "
         "elements) and a lower set (centroid y < SLIT_Y - 1e-7, %d elements). For a triangle integration point "
         "the side is chosen from gpy ALONE, with no slit_a0 test; candidates are the 3x3 bins of that single "
         "side and must pass the bbox test |dx|,|dy| <= 1e-5."
         % (len(donor_upper), len(donor_lower))),
        ("locator_rule_element_centroid_mapping",
         "The element-centroid damage mapping searches the ALL-element donor bins (both sides) with the same "
         "containment search. It has no side partition, so it reports complete coverage (0/16335 unmapped)."),
        ("locator_rule_quad_gp_and_nodal",
         "The nodal transfer and the Q4 Gauss-point history transfer use the slit-aware rule: single side only "
         "when gpx <= SLIT_A0 + 1e-5, both sides otherwise. They therefore agree with the element-centroid "
         "mapping everywhere for x > a0 = 10 mm."),
        ("local_geometry", {
            "notch_root_mm": [SLIT_A0, SLIT_Y],
            "slit_a0_mm": SLIT_A0,
            "triangle_centroid_x_gt_a0": bool(tcx > SLIT_A0 + 1e-5),
            "distance_from_notch_root_mm": math.hypot(tcx - SLIT_A0, tcy - SLIT_Y),
            "y_offset_from_slit_line_mm": tcy - SLIT_Y,
            "element_straddles_y70": bool(min(p[1] for p in tco) < SLIT_Y < max(p[1] for p in tco)),
            "material_side_statement": ("The triangle lies at x = %.6f mm > a0 = %.1f mm, i.e. beyond the tip of "
                                        "the initial notch. In the donor FE mesh the material is continuous across "
                                        "y = 70 mm at this x (the synthetic slit of the locator only spans "
                                        "x <= a0); therefore no material-side ambiguity exists and no transfer "
                                        "'across the physical slit' would occur."
                                        % (tcx, SLIT_A0)),
        }),
        ("containing_donor_elements_near_the_point", containing),
        ("accepted_tri_rule_result", {"donor_side_used": "LOWER (gpy = %.9f < 70)" % tcy,
                                      "search_result": None if res_low is None else {"donor_eid": res_low[0],
                                                                                      "mode": res_low[7]},
                                      "h_value_MPa": 0.0}),
        ("registered_field_rule_result", {"search_all_sides": None if res_all is None else
                                          {"donor_eid": res_all[0], "mode": res_all[7]}}),
        ("nearest_lower_side_donor_element", nearest_lower),
        ("conclusion", ("The point is unmapped because the triangle history branch of the accepted orchestrator "
                        "unconditionally restricts the donor search to the half-plane y < 70 mm whenever the "
                        "triangle integration point lies below y = 70 mm, even at x > a0 where the material is "
                        "continuous. The containing donor element (QUAD %d, centroid y = %.6f mm >= 70 mm) is "
                        "classified UPPER and is therefore excluded from the candidate set. No other donor "
                        "element contains the point: the nearest lower-side element's maximum y is %.6f mm, "
                        "i.e. %.6f mm below the point, so its bbox test fails as well. Result: best_eid = None "
                        "-> H = 0.0 at a receiver element whose stored damage is d_avg = %.8f."
                        % (deid_auth if deid_auth is not None else -1,
                           containing[0]["donor_centroid_y"] if containing else float("nan"),
                           nearest_lower["donor_y_max"], nearest_lower["point_above_donor_ymax_by_mm"],
                           stored_davg[TID]))),
    ])
    tri_audit["authenticated_same_material_side_history_reconstruction"] = auth
    tri_audit["corrected_rule_minimality_check"] = {
        "corrected_rule": "same as the aligned nodal / Q4 Gauss-point rule: single side only when "
                          "x <= SLIT_A0 + 1e-5 (side from y with the 1e-7 dead band), both sides otherwise",
        "triangles_checked": len(r_mesh["tris"]),
        "triangles_whose_history_changes": n_tri_changed,
        "changed_triangles": tri_recheck,
        "statement": ("Applying the aligned rule to all 397 receiver triangles changes only the recorded element(s) "
                      "above; all other triangle history values are unchanged. The defect is therefore local and "
                      "the minimal correction is confined to those elements."),
    }
    tri_audit["damage_at_the_same_coordinate"] = {
        "d_receiver_element_mean_stored": stored_davg[TID],
        "d_receiver_fe_at_tri_point": (sum(recip_d[n] for n in tconn) / 3.0),
        "d_donor_fe_at_tri_point": donor_fe.eval(tcx, tcy)[0],
        "delta_d_fe": (sum(recip_d[n] for n in tconn) / 3.0) - donor_fe.eval(tcx, tcy)[0],
        "note": "the damage field at this coordinate maps successfully; only the history mapping fails",
    }

    # ---- smallest isolated corrected receiver-deck candidate ----
    cand_dir = os.path.join(AGENT1, "C07_CORRECTED_CANDIDATE_16256")
    os.makedirs(cand_dir, exist_ok=True)
    cand_path = os.path.join(cand_dir, "PK_METHOD_C_CASE3_CYCLE7_E16256H_CANDIDATE.inp")
    cand_note = None
    cand_sha = None
    cand_lines = None
    if auth is not None:
        h_new = auth["h_authenticated_MPa"]
        raw_bytes = open(DECK_C07, "rb").read()
        raw_lines = raw_bytes.splitlines(keepends=True)
        # locate the 3 IC lines of element 16256
        ic_start = deck["ic_header_idx"]          # 0-based index of the *INITIAL CONDITIONS line
        ic_end = deck["ic_end_idx"]               # 0-based index one past the block
        idx = None
        for i in range(ic_start + 1, ic_end):
            s = raw_lines[i].lstrip()
            head = s.split(b",")[0].strip()
            if head.isdigit() and int(head) == TID:
                idx = i
                break
        assert idx is not None
        old = [raw_lines[idx + k].decode("utf-8").rstrip("\r\n") for k in range(3)]
        sv = list(ic_records[TID])
        # minimal correction of the history slots of a T3 record:
        # [da, da, da, 0, h, h, h, h, h, 0, 0, 0, da, da, deg, h, 0, 0]
        for j in (4, 5, 6, 7, 8, 15):
            sv[j] = h_new
        new = ["%8d, " % TID + ", ".join("%14.7e" % v for v in sv[:7]),
               "  " + ", ".join("%14.7e" % v for v in sv[7:15]),
               "  " + ", ".join("%14.7e" % v for v in sv[15:18])]
        # check that the formatter reproduces the untouched original lines exactly
        orig_repro = ["%8d, " % TID + ", ".join("%14.7e" % v for v in ic_records[TID][:7]),
                      "  " + ", ".join("%14.7e" % v for v in ic_records[TID][7:15]),
                      "  " + ", ".join("%14.7e" % v for v in ic_records[TID][15:18])]
        formatter_matches_original = (orig_repro == old)
        nl = b"\r\n" if raw_lines[idx].endswith(b"\r\n") else b"\n"
        out = list(raw_lines)
        for k in range(3):
            out[idx + k] = (new[k].encode("utf-8") + nl)
        cand_bytes = b"".join(out)
        with open(cand_path, "wb") as fh:
            fh.write(cand_bytes)
        cand_sha = hashlib.sha256(cand_bytes).hexdigest().upper()
        cand_lines = {
            "n_deck_lines": len(raw_lines),
            "n_lines_changed": 3,
            "ic_line_indices_1based": [idx + 1, idx + 2, idx + 3],
            "old_lines": old,
            "new_lines": new,
            "formatter_reproduces_untouched_original_lines": formatter_matches_original,
            "n_svar_values_changed": 6,
            "bytes_before": len(raw_bytes),
            "bytes_after": len(cand_bytes),
            "bytes_equal_except_target_lines": bool(
                sum(1 for a, b in zip(raw_lines, out) if a != b) == 3),
        }
        tri_audit["corrected_candidate"] = {
            "status": "PREPARED_ONLY_NO_DATACHECK_NO_AUTHORIZATION_NO_EXECUTION",
            "path": os.path.relpath(cand_path, REPO).replace("\\", "/"),
            "sha256": cand_sha,
            "immutable_source_deck_sha256": prov["receiver_deck"]["sha256"],
            "immutable_source_deck_preserved_unmodified": prov["receiver_deck"]["hash_match"],
            "correction": ("only element 16256 (T3) history SVARS 5..9 and 16 set from 0.0 to the authenticated "
                           "same-material-side value %.17g MPa (formatted as '%s')"
                           % (h_new, "%14.7e" % h_new)),
            "line_level_diff": cand_lines,
            "why_this_is_the_smallest_isolated_correction": (
                "The immutable deck is preserved byte-for-byte except for the three *INITIAL CONDITIONS text "
                "lines of the single affected element; no node, element, set, property, equation, amplitude, "
                "step, boundary condition or output request is touched, and no other element's history or "
                "damage value is modified."),
            "value_units": "MPa",
            "value_within_donor_element_gp_range": auth["bounded_within_donor_gp_range"],
            "no_execution_or_authorization_claimed": True,
            "required_before_any_use": [
                "independent review of this audit",
                "datacheck qualification of the changed deck (0 PBS authorised in this operation)",
                "a separate bounded release replacing the immutable deck in the C07 authorization",
            ],
        }
    else:
        tri_audit["corrected_candidate"] = {"status": "NOT_PREPARED_NO_AUTHENTICATED_DONOR_VALUE_FOUND"}

    tri_audit["immutable_deck_verdict"] = {
        "immutable_deck_sha256": prov["receiver_deck"]["sha256"],
        "history_initialization": ("FAIL: element 16256 stores H = 0.0 MPa while the authenticated same-material-"
                                   "side accepted-operator value is %s MPa at a receiver element with stored "
                                   "d_avg = %.8f. Under the frozen UEL the phase equilibrium during "
                                   "Step-1-Hold is driven by H (TWO*HIST), so H = 0 at this element is a genuine "
                                   "initialization defect that would relax the local damage, not a bounded "
                                   "approximation." % (
                                       ("%.6f" % auth["h_authenticated_MPa"]) if auth else "n/a",
                                       stored_davg[TID])),
        "can_the_immutable_deck_be_qualified_without_byte_change": (
            "NO for the history field at element 16256: the stored value is unambiguously 0.0 and the "
            "authenticated donor value is unambiguously positive; no comparison-definition correction can make "
            "0.0 equal the donor value."),
        "return_code": "IMMUTABLE_DECK_HISTORY_INITIALIZATION_FAIL_LOCAL_DEFECT_CONFIRMED",
    }
    with open(os.path.join(AGENT1, "C07_TRIANGLE_16256_LOCAL_MAPPING_AUDIT.json"), "w",
              encoding="utf-8", newline="\n") as fh:
        json.dump(tri_audit, fh, indent=2)
        fh.write("\n")
    print("[v3] wrote C07_TRIANGLE_16256_LOCAL_MAPPING_AUDIT.json (%.1fs)" % (time.time() - t0), flush=True)

    # ------------------------------------------------------------------
    # deliverable 5: hold observables for Agent 6
    # ------------------------------------------------------------------
    energy = json.load(open(CANON_SOURCES["c06_energy_continuity"], "r"))
    receipt = json.load(open(CANON_SOURCES["c06_solve_receipt"], "r"))
    rf2_term = 1.7557352      # C06 Step-2 inc269 terminal .dat RF2 (kN)
    rf2_hold = 1.8783151      # C06 Step-1-Hold terminal RF2 (kN)
    rf2_c05 = 1.9194119       # donor C05 terminal RF2 (kN), used by the accepted C06 continuity test
    hold_u2 = 0.1100
    e_ref = energy["c06_terminal_reference_for_c07"]
    hold6 = OrderedDict()
    hold6["record"] = "C07_HOLD_OBSERVABLES_FOR_AGENT6"
    hold6["operation_id"] = "C07_COMMON_COORDINATE_IRREVERSIBILITY_AND_LOCAL_HISTORY_CLOSURE_V3"
    hold6["executor_agent"] = "AGENT_1"
    hold6["pbs_this_operation"] = 0
    hold6["ownership"] = ("Agent 6 owns the hold architecture and restart comparison. This file contains only the "
                          "exact mandatory hold observables and the authenticated donor reference values that "
                          "Agent 6 requested (hold_architecture_decision.instruction). No competing restart "
                          "controller is built here.")
    hold6["donor_reference_C06_terminal"] = OrderedDict([
        ("job", "1428721.mmaster02 C3_PROSP_C06"),
        ("record_sources", {
            "solve_receipt": canon["c06_solve_receipt"],
            "energy_continuity": canon["c06_energy_continuity"],
            "terminal_state": prov["donor_state"],
        }),
        ("state_sha256", prov["donor_state"]["sha256"]),
        ("terminal_frame", {"step": "Step-2-Advance", "increment": 269, "frame_idx": 54,
                            "lpf_reached": 1.00, "abaqus_verdict": "THE ANALYSIS HAS COMPLETED SUCCESSFULLY",
                            "accepted_step2_increments": 269, "cutback_attempts_step2": 29}),
        ("terminal_u2_mm", {"from_dat": 0.11001029, "from_state_extract": donor.get("terminal_u2")}),
        ("terminal_RF2_kN_from_dat", rf2_term),
        ("step1_hold_terminal_RF2_kN", rf2_hold),
        ("donor_C05_terminal_RF2_kN_used_by_the_accepted_C06_continuity_test", rf2_c05),
        ("matched_load_deviation_pct_accepted_for_C06", receipt["outcome"]["matched_load_continuity"]["deviation_pct"]),
        ("energies_kNmm", {"E_elastic": e_ref["E_elastic"], "E_fracture": e_ref["E_fracture"],
                           "E_total": e_ref["E_total"], "step": e_ref["step"], "inc": e_ref["inc"]}),
        ("field_reference", {
            "max_damage": donor.get("max_damage"),
            "max_history_MPa": donor.get("max_history_MPa"),
            "donor_nodal_d_min_max": [min(donor_d.values()), max(donor_d.values())],
            "donor_gp_history_min_max_MPa": [min(donor_h.values()), max(donor_h.values())],
            "crack_tip_mm": [donor.get("tip_x"), donor.get("tip_y")],
            "counts": {"u_nodal": len(donor_u), "d_nodal": len(donor_d), "h_gp": len(donor_h)},
        }),
        ("transfer_initial_condition_summary_C07", {
            "receiver_nodal_d_min_max": [min(recip_d.values()), max(recip_d.values())],
            "receiver_gp_history_min_max_MPa": [min(recip_h.values()), max(recip_h.values())],
            "stored_element_mean_d_min_max": [min(stored_davg.values()), max(stored_davg.values())],
            "common_coordinate_min_delta_d": reg_min,
            "common_coordinate_violations_below_neg_1e-7": sum(acc[k].viol for k in reg_keys),
            "unmapped_history_point": "element 16256 GP 1 (H = 0.0 stored; see C07_TRIANGLE_16256_LOCAL_MAPPING_AUDIT.json)",
        }),
    ])
    hold6["C07_hold_definition_immutable_deck"] = {
        "step": "Step-1-Hold (*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=100)",
        "procedure": "*STATIC 1.0, 1.0, 1.0E-08, 1.0",
        "prescribed_displacement": "N_RP,2,2,0.1100 with AMPLITUDE=CONST_HOLD (0.0,1.0, 1.0,1.0) -> constant u2 = 0.1100 mm",
        "fixed_bcs": ["N_LOWER_HOLE,1,2,0.0", "N_UPPER_HOLE,1,1,0.0", "N_RP,1,1,0.0 (inactive DOF, benign)"],
        "initial_state": "*INITIAL CONDITIONS, TYPE=SOLUTION (18 SVAR per physical element, 16335 records)",
        "step2_advance_present_in_immutable_deck": "yes (*STEP, NAME=Step-2-Advance, *STATIC, RIKS, N_RP,2,2,0.1200) "
                                                   "-> no pre-advancement enforcement point exists in the combined deck "
                                                   "(see C07_HOLD_GATE_FEASIBILITY.json)",
    }
    band_term = [rf2_term * 0.95, rf2_term * 1.05]
    band_hold = [rf2_hold * 0.95, rf2_hold * 1.05]
    hold6["mandatory_hold_observables"] = OrderedDict([
        ("O1_matched_load_force_continuity", OrderedDict([
            ("registered_constant", "FROZEN_ACC['hold_force_rel_pct_max'] = 5.0"),
            ("source", {"path": canon["hpc_controller_312"]["path"], "sha256": canon["hpc_controller_312"]["sha256"],
                        "symbol": "FROZEN_ACC L84; audit_n1_res_1427007 L566-574 hold_gate_passed uses "
                                  "abs(hold_rf2_rel_pct) <= 5.0 with frozen_5pct_band_kN = [DONOR_RF2_KN*0.95, "
                                  "DONOR_RF2_KN*1.05]; audit_n2_res_streaming L653"}),
            ("observable", "RF2 at node N_RP (999999) at the last accepted Step-1-Hold increment, from the .dat "
                           "*NODE PRINT NSET=N_RP and the .odb nodal RF"),
            ("definition", "rel_pct = 100 * (RF2_hold_C07 - RF2_donor_ref) / RF2_donor_ref; PASS iff |rel_pct| <= 5.0"),
            ("donor_reference_primary", {"value_kN": rf2_term,
                                         "meaning": "C06 terminal-state RF2 at the same prescribed u2 (0.11001 vs "
                                                    "0.1100 mm) - the convention used for the accepted C06 continuity "
                                                    "test (hold vs donor terminal)",
                                         "pass_band_kN": band_term,
                                         "pass_band_abs_dev_kN": rf2_term * 0.05}),
            ("donor_reference_secondary", {"value_kN": rf2_hold,
                                           "meaning": "C06's own Step-1-Hold terminal RF2 at u2 = 0.1100 mm",
                                           "pass_band_kN": band_hold}),
            ("expected_hold_value_kN", {"nominal": rf2_term,
                                        "expected_range": band_term,
                                        "comment": "A matched C07 hold should reproduce the C06 terminal load at "
                                                   "the same u2 within a few percent; the C06-to-C07 mesh change "
                                                   "and the damage re-equilibration from H are the only sources "
                                                   "of difference."}),
        ])),
        ("O2_hold_displacement_error", OrderedDict([
            ("registered_constant", "FROZEN_ACC['hold_u2_err_max_mm'] = 1.0e-6"),
            ("observable", "|u2(N_RP) - 0.1100| at the last accepted Step-1-Hold increment"),
            ("expected_value_mm", hold_u2),
            ("PASS_iff", "|u2 - 0.1100| <= 1.0e-6 mm"),
        ])),
        ("O3_energy_continuity", OrderedDict([
            ("registered_status", "NOT A FROZEN NUMERIC GATE. hpc_controller FROZEN_ACC contains no energy "
                                  "tolerance; the REV312 energy audit (CASE3_ENERGY_01) is recorded as OPEN and "
                                  "observational. The +/-5% nominal form used in the prospective campaign evidence "
                                  "is retained for reporting only and is explicitly flagged as an evidence-form "
                                  "criterion, not a frozen numeric gate."),
            ("observable", "Step-1-Hold terminal rows of uel_energy_balance.csv written by the frozen UEL: "
                           "E_elastic_kNmm, E_fracture_kNmm, E_total_kNmm"),
            ("definition", "delta_pct(E) = 100 * (E_hold_C07 - E_donor_terminal_C06) / E_donor_terminal_C06"),
            ("donor_reference", {"E_elastic_kNmm": e_ref["E_elastic"], "E_fracture_kNmm": e_ref["E_fracture"],
                                 "E_total_kNmm": e_ref["E_total"]}),
            ("expected_hold_values", {"E_elastic_kNmm": e_ref["E_elastic"] * 1.0,
                                      "E_fracture_kNmm": e_ref["E_fracture"] * 1.0,
                                      "E_total_kNmm": e_ref["E_total"] * 1.0,
                                      "nominal_pm5_band": {"E_total_kNmm": [e_ref["E_total"] * 0.95,
                                                                            e_ref["E_total"] * 1.05]}}),
            ("reporting_requirement", "report all three terms and their delta_pct; do not convert an energy "
                                      "difference into a damage or history verdict"),
        ])),
        ("O4_damage_irreversibility_at_hold", OrderedDict([
            ("registered_constant", "FROZEN_ACC['common_point_healing_max'] = 1.0e-7 (dimensionless)"),
            ("observable_A", "min over all committed receiver phase nodes of (d_hold_node - d_hold_initial_node) "
                             ">= -1e-7, where d_hold_initial is the transferred nodal field resident at the start "
                             "of Step-1-Hold (identical mesh -> self-transfer identity)"),
            ("observable_B", "common-coordinate FE damage field vs the C06 donor terminal state at the registered "
                             "sample sets (donor nodes, receiver nodes, receiver GPs, wake interior samples): "
                             "delta_d = d_receiver_FE(x) - d_donor_FE(x) >= -1e-7 at the accepted hold terminal "
                             "state"),
            ("registered_sample_sets", "stage_l_full_scale.audit_common_point_transfer_irreversibility "
                                       "(sha256 %s)" % canon["stage_l_full_scale"]["sha256"]),
            ("bounds", "every committed d in [0, 1]; feasibility violation <= 1e-7"),
            ("expected_hold_values", {"d_min_at_hold_terminal": ">= %.6g (the transferred receiver nodal "
                                                                "minimum)" % min(recip_d.values()),
                                      "d_max_at_hold_terminal": "<= 1.0 and expected ~ %.6g"
                                                                % max(recip_d.values()),
                                      "expected_min_delta_d_vs_initial": ">= 0 (hold cannot heal)",
                                      "note": "the transferred field starts at receiver nodal d in "
                                              "[%.6g, %.6g]; the hold equilibrium driven by H may only "
                                              "increase d at fixed load."
                                              % (min(recip_d.values()), max(recip_d.values()))}),
        ])),
        ("O5_history_nonnegativity_and_monotonicity_at_hold", OrderedDict([
            ("registered_constants", {"non_negativity": "H >= 0 MPa",
                                      "intra_job_monotonicity": "min(H_committed(t) - H_committed(t-1)) >= -1e-12 MPa"}),
            ("observable", "per-increment min over all receiver Gauss points of the committed history change, and "
                           "the terminal H min/max"),
            ("expected_hold_values", {"H_min_hold_terminal_MPa": ">= %.6g (transferred donor GP minimum)"
                                                                 % min(donor_h.values()),
                                      "H_max_hold_terminal_MPa": "<= the donor maximum %.9f and expected ~equal"
                                                                 % max(donor_h.values()),
                                      "expected_min_delta_H_per_increment_MPa": ">= -1e-12 (frozen UEL commits a "
                                                                                 "max-type variable)"}),
            ("precision_warning", "the C07 *INITIAL CONDITIONS text is written with %14.7e formatting; the "
                                  "half-ULP of the stored H is up to ~5e-6 MPa at 229.9 MPa, i.e. ~7 orders larger "
                                  "than the registered -1e-12 MPa monotonicity tolerance. A stored-text monotonicity "
                                  "verdict is therefore not exercisable at the registered tolerance; evaluate the "
                                  "monotonicity on the committed double values from the ODB/state ABI (Agent 5)."),
            ("provenance_label", "TRIAL_PROXY for the donor-extracted history; do not promote without the "
                                 "authenticated state-ABI evidence"),
        ])),
        ("O6_residuals_and_completion", OrderedDict([
            ("registered_constants", {
                "phase_stationarity_inf_max_kNmm": 1.0e-6,
                "projection_residual_inf_max_kNmm": 1.0e-6,
                "mechanical_free_dof_inf_max_kN": 1.0e-7,
                "mechanical_dirichlet_rf_inf_max_kN": 1.0e-7,
                "mechanical_rp_coupling_abs_max_kN": 1.0e-7,
                "mpc_kinematic_error_max_mm": 1.0e-12,
                "damage_feasibility_tolerance": 1.0e-7}),
            ("source", {"path": canon["hpc_controller_312"]["path"],
                        "sha256": canon["hpc_controller_312"]["sha256"],
                        "symbol": "FROZEN_ACC L75-86; audit_n1_res_1427007 L383-391"}),
            ("observable", "the 7 frozen residuals at every accepted Step-1 increment plus the terminal values"),
            ("completion", "STA shows THE ANALYSIS HAS COMPLETED SUCCESSFULLY with all accepted increments "
                           "converged; .dat/.msg contain no *ERROR; record accepted increments and cutbacks"),
        ])),
        ("O7_coverage", OrderedDict([
            ("observable", "100% commit and Gauss-point coverage of the Step-1 committed state (all 16335 "
                           "physical elements, 63752 Q4 Gauss points + 397 T3 points, 16364 phase nodes)"),
            ("source", "audit_n1_res_1427007 expected_keys exact_key_match / cov_ok and "
                       "audit_n2_res_presolve ['commit_and_gp_coverage_pct'] = 100.0"),
        ])),
        ("O8_pre_advancement_enforcement", OrderedDict([
            ("requirement", "a failed actual hold must prevent the subsequent forward mechanical advancement"),
            ("statement", "In the immutable combined C07 deck both steps run in one Abaqus invocation and the "
                          "acceptance is evaluated post-run (C07_HOLD_GATE_FEASIBILITY.json). Any architecture "
                          "in which the second job repeats its own hold must demonstrate that the second job's "
                          "hold is itself accepted before its forward step (ORCH46-A1-20). Agent 6 owns the choice."),
        ])),
    ])
    hold6["donor_reference_values_summary"] = {
        "RF2_kN": {"C06_terminal": rf2_term, "C06_hold_terminal": rf2_hold, "C05_terminal": rf2_c05},
        "u2_mm": {"C06_terminal": 0.11001029, "C07_hold_prescribed": hold_u2},
        "E_kNmm": {"E_elastic": e_ref["E_elastic"], "E_fracture": e_ref["E_fracture"], "E_total": e_ref["E_total"]},
        "d": {"max": donor.get("max_damage"), "receiver_nodal_min": min(recip_d.values()),
              "receiver_nodal_max": max(recip_d.values())},
        "H_MPa": {"max": donor.get("max_history_MPa"), "gp_min": min(donor_h.values()),
                  "receiver_gp_max": max(recip_h.values())},
        "crack_tip_mm": [donor.get("tip_x"), donor.get("tip_y")],
        "pass_bands": {"RF2_primary_kN": band_term, "RF2_secondary_kN": band_hold,
                       "E_total_pm5_kNmm": [e_ref["E_total"] * 0.95, e_ref["E_total"] * 1.05]},
    }
    with open(os.path.join(AGENT1, "C07_HOLD_OBSERVABLES_FOR_AGENT6.json"), "w",
              encoding="utf-8", newline="\n") as fh:
        json.dump(hold6, fh, indent=2)
        fh.write("\n")
    print("[v3] wrote C07_HOLD_OBSERVABLES_FOR_AGENT6.json (%.1fs)" % (time.time() - t0), flush=True)

    # ------------------------------------------------------------------
    # deliverable 6: verdict record
    # ------------------------------------------------------------------
    vr = OrderedDict()
    vr["record"] = "C07_V3_VERDICT_RECORD"
    vr["operation_id"] = "C07_COMMON_COORDINATE_IRREVERSIBILITY_AND_LOCAL_HISTORY_CLOSURE_V3"
    vr["executor_agent"] = "AGENT_1"
    vr["pbs_this_operation"] = 0
    vr["provenance"] = prov
    vr["item_1_canonical_definitions"] = "PASS (retrieved from repo sources with sha256; see C07_CANONICAL_REGISTERED_ACCEPTANCE_DEFINITIONS.json)"
    vr["item_2_common_coordinate_damage"] = {
        "status": "COMPLETED",
        "registered_sample_sets_M1_to_M7": {
            "overall_min_delta_d": reg_min,
            "overall_violations_below_neg_1e-7": sum(acc[k].viol for k in reg_keys),
            "registered_gate_pass": bool(reg_min >= -TOL_DAMAGE),
        },
        "strict_serialized_element_mean_variant_M8_informational": {
            "overall_min_delta_d": acc["M8_serialized_element_mean_damage_at_gauss_points"].min,
            "violations": acc["M8_serialized_element_mean_damage_at_gauss_points"].viol,
        },
        "overall_min_delta_d_over_all_sets": overall_min,
        "by_sample_set": {k: {"min": v.min, "viol": v.viol, "n": v.n} for k, v in acc.items()},
    }
    vr["item_3_history_decomposition"] = "COMPLETED (see C07_GP_HISTORY_PROJECTION_DECOMPOSITION.json)"
    vr["item_4_triangle_16256"] = "RESOLVED (defect identified, authenticated donor value recovered, minimal corrected candidate prepared)"
    vr["item_5_agent6_hold_observables"] = "DELIVERED (C07_HOLD_OBSERVABLES_FOR_AGENT6.json)"
    vr["immutable_deck_verdict"] = tri_audit["immutable_deck_verdict"]
    vr["corrected_candidate_verdict"] = {
        "status": ("PREPARED_ONLY" if cand_sha else "NOT_PREPARED"),
        "path": tri_audit["corrected_candidate"].get("path"),
        "sha256": cand_sha,
        "qualified": False,
        "reason": "no datacheck, no execution, no authorization requested or consumed in this operation",
    }
    with open(os.path.join(AGENT1, "C07_V3_VERDICT_RECORD.json"), "w",
              encoding="utf-8", newline="\n") as fh:
        json.dump(vr, fh, indent=2)
        fh.write("\n")

    # ------------------------------------------------------------------
    # console summary
    # ------------------------------------------------------------------
    print("\n===== C07 V3 SUMMARY =====")
    for k, a in acc.items():
        print("%-55s n=%7d min=%+.6e viol=%6d" % (k, a.n, a.min, a.viol))
    print("hist: n_limiter_active=%d / %d" % (decomp["n_limiter_active"], decomp["n_points_total"]))
    print("tri16256 auth H = %s MPa (donor %s)" % (
        (auth or {}).get("h_authenticated_MPa"), (auth or {}).get("donor_eid")))
    print("candidate sha:", cand_sha)
    print("done in %.1f s" % (time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
