# -*- coding: utf-8 -*-
"""Independent offline reproduction tests for
C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4.

Deterministic, python-only (numpy), no Abaqus/SSH/PBS.  The tests do NOT import
the main V4 script or the v3 audit module; they re-implement parsing, geometry
lookups, shape functions, UEL source checks, serialization checks, the
fracture-energy functional and the candidate-deck regeneration independently,
then compare against the produced artifacts.
"""

import gzip
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V4DIR = os.path.normpath(os.path.join(HERE, ".."))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
VDIR = os.path.join(REPO, "results", "validation", "case3_orchestration", "agent1_c07")
PREP = os.path.join(REPO, "models", "pandey_kumar_mode1", "325_c22_restart_investigation", "prospective_prep")
DECK = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE7.inp")
PHYS = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE7_PHYS.inp")
DECK6 = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE6.inp")
UEL = os.path.join(PREP, "f42_mixed_uel.for")
ORCH = os.path.join(REPO, "models", "pandey_kumar_mode1", "290_method_c_case3", "case3_single_job_orchestrator.py")
DONOR = os.environ.get(
    "C07_DONOR_STATE",
    r"C:\Users\pruth\AppData\Local\Temp\commandcode\D--Master-thesis-Adaptive-remeshing\4fd1eb51-a603-4be2-b0a2-6ab409f37b4b\scratchpad\C06_terminal_state.json",
)
EXPECTED = {
    "donor": "F89A7FA1DFC25F9387017617FCD6EDD02495E08B086044D26F9A499A3FF67FBE",
    "deck": "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366",
    "phys": "0BE1B66C77EA92E0A6707DA0BF8880A5F3F01F88069893051032781105ADD64F",
    "uel": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
    "orch": "18491F569BEC8DCB488816622FBB6886666533548DE06A2A4A957C2F6F414DC1",
    "v3cand": "C43DFCFBB3C6BAA05F5F029321DFC7678EBDBD55CDAA0499A6276E1F2DF31535",
}
TOL = 1e-7
L0 = 0.2850
GC = 0.002280
GP4 = [(-1 / math.sqrt(3.0), -1 / math.sqrt(3.0)), (1 / math.sqrt(3.0), -1 / math.sqrt(3.0)),
       (1 / math.sqrt(3.0), 1 / math.sqrt(3.0)), (-1 / math.sqrt(3.0), 1 / math.sqrt(3.0))]
T16256 = 16256
H16256 = 84.18313980102539

RESULTS = []


def check(cid, desc, passed, detail=""):
    RESULTS.append({"id": cid, "description": desc, "passed": bool(passed), "detail": detail})
    print("%s %-6s %s%s" % ("PASS" if passed else "FAIL", cid, desc, (" :: " + str(detail)) if detail != "" else ""),
          flush=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def load_json(path):
    return json.load(open(path, "r", encoding="utf-8"))


def parse_mesh(path):
    """Independent parser: *NODE (excluding RP 999999) and PHASE_QUAD / PHASE_TRI sets."""
    nodes, quads, tris = {}, {}, {}
    mode = None
    elemset = None
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            s = raw.strip()
            if not s or s.startswith("**"):
                continue
            if s.startswith("*"):
                u = s.upper()
                mode = None
                elemset = None
                if u.startswith("*NODE"):
                    mode = "node"
                elif u.startswith("*ELEMENT") and "ELSET=" in u:
                    elemset = u.split("ELSET=")[1].split(",")[0].strip()
                    if elemset in ("PHASE_QUAD", "PHASE_TRI"):
                        mode = elemset
                continue
            p = [x.strip() for x in s.split(",") if x.strip()]
            if mode == "node" and len(p) >= 3:
                nid = int(p[0])
                if nid != 999999:
                    nodes[nid] = (float(p[1]), float(p[2]))
            elif mode == "PHASE_QUAD" and len(p) >= 5:
                quads[int(p[0])] = tuple(int(x) for x in p[1:5])
            elif mode == "PHASE_TRI" and len(p) >= 4:
                tris[int(p[0])] = tuple(int(x) for x in p[1:4])
    return {"nodes": nodes, "quads": quads, "tris": tris}


def parse_phys(path):
    nodes, quads, tris = {}, {}, {}
    mode = None
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            s = raw.strip()
            if not s or s.startswith("**"):
                continue
            if s.startswith("*"):
                u = s.upper()
                mode = None
                if u.startswith("*NODE"):
                    mode = "n"
                elif u.startswith("*ELEMENT") and ("CPE4" in u or "QUAD" in u):
                    mode = "q"
                elif u.startswith("*ELEMENT") and ("CPE3" in u or "TRI" in u):
                    mode = "t"
                continue
            p = [x.strip() for x in s.split(",") if x.strip()]
            if mode == "n" and len(p) >= 3:
                nodes[int(p[0])] = (float(p[1]), float(p[2]))
            elif mode == "q" and len(p) >= 5:
                quads[int(p[0])] = tuple(int(x) for x in p[1:5])
            elif mode == "t" and len(p) >= 4:
                tris[int(p[0])] = tuple(int(x) for x in p[1:4])
    return {"nodes": nodes, "quads": quads, "tris": tris}


def parse_ic(path):
    lines = open(path, "r", encoding="utf-8", errors="replace").read().splitlines()
    idx = next(i for i, l in enumerate(lines) if l.upper().startswith("*INITIAL CONDITIONS, TYPE=SOLUTION"))
    recs = {}
    cur = None
    vals = []
    j = idx + 1
    while j < len(lines):
        l = lines[j]
        if l.startswith("*"):
            break
        if not l.strip():
            j += 1
            continue
        p = [x.strip() for x in l.split(",") if x.strip()]
        if l.split(",")[0].strip().isdigit():
            if cur is not None:
                recs[cur] = vals
            cur = int(p[0])
            vals = [float(x) for x in p[1:]]
        else:
            vals.extend(float(x) for x in p)
        j += 1
    if cur is not None:
        recs[cur] = vals
    return lines, idx, j, recs


def qN(xi, eta):
    return np.array([0.25 * (1 - xi) * (1 - eta), 0.25 * (1 + xi) * (1 - eta),
                     0.25 * (1 + xi) * (1 + eta), 0.25 * (1 - xi) * (1 + eta)])


def quad_weights(coords, px, py):
    x = coords[:, 0]; y = coords[:, 1]
    xi = eta = 0.0
    for _ in range(30):
        N = qN(xi, eta)
        rx = N @ x - px; ry = N @ y - py
        if abs(rx) < 1e-12 and abs(ry) < 1e-12:
            break
        d0 = -0.25 * (1 - eta); d1 = 0.25 * (1 - eta); d2 = 0.25 * (1 + eta); d3 = -0.25 * (1 + eta)
        e0 = -0.25 * (1 - xi); e1 = -0.25 * (1 + xi); e2 = 0.25 * (1 + xi); e3 = 0.25 * (1 - xi)
        j00 = d0 * x[0] + d1 * x[1] + d2 * x[2] + d3 * x[3]
        j01 = e0 * x[0] + e1 * x[1] + e2 * x[2] + e3 * x[3]
        j10 = d0 * y[0] + d1 * y[1] + d2 * y[2] + d3 * y[3]
        j11 = e0 * y[0] + e1 * y[1] + e2 * y[2] + e3 * y[3]
        det = j00 * j11 - j01 * j10
        if abs(det) < 1e-18:
            return None
        xi -= (j11 * rx - j01 * ry) / det
        eta -= (-j10 * rx + j00 * ry) / det
    if abs(xi) <= 1 + 1e-5 and abs(eta) <= 1 + 1e-5:
        return qN(xi, eta)
    return None


def tri_weights(coords, px, py):
    (x1, y1), (x2, y2), (x3, y3) = coords
    det = (x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1)
    if abs(det) < 1e-18:
        return None
    l1 = ((y2 - y3) * (px - x3) + (x3 - x2) * (py - y3)) / det
    l2 = ((y3 - y1) * (px - x3) + (x1 - x3) * (py - y3)) / det
    l3 = 1 - l1 - l2
    if min(l1, l2, l3) >= -1e-6:
        return np.array([l1, l2, l3])
    return None


def locate_element(mesh, px, py):
    """Brute-force bbox-filter containment search (independent, slow but exact)."""
    nd = mesh["nodes"]
    for eid, conn in mesh["quads"].items():
        co = np.array([nd[n] for n in conn], dtype=float)
        if px < co[:, 0].min() - 1e-6 or px > co[:, 0].max() + 1e-6 or py < co[:, 1].min() - 1e-6 or py > co[:, 1].max() + 1e-6:
            continue
        w = quad_weights(co, px, py)
        if w is not None:
            return ("quad", eid, conn, w)
    for eid, conn in mesh["tris"].items():
        co = np.array([nd[n] for n in conn], dtype=float)
        if px < co[:, 0].min() - 1e-6 or px > co[:, 0].max() + 1e-6 or py < co[:, 1].min() - 1e-6 or py > co[:, 1].max() + 1e-6:
            continue
        w = tri_weights(co, px, py)
        if w is not None:
            return ("tri", eid, conn, w)
    return None


def field_at(mesh, elem, dmap, px, py):
    kind, eid, conn, w = elem
    return sum(w[i] * dmap[conn[i]] for i in range(len(conn)))


def fracture_energy(mesh, dmap):
    nd = mesh["nodes"]
    Ef = 0.0
    for eid, conn in mesh["quads"].items():
        co = np.array([nd[n] for n in conn], dtype=float)
        for xi, eta in GP4:
            N = qN(xi, eta)
            dN = np.array([[-0.25 * (1 - eta), 0.25 * (1 - eta), 0.25 * (1 + eta), -0.25 * (1 + eta)],
                           [-0.25 * (1 - xi), -0.25 * (1 + xi), 0.25 * (1 + xi), 0.25 * (1 - xi)]])
            J = dN @ co
            detJ = J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0]
            invJ = np.array([[J[1, 1], -J[0, 1]], [-J[1, 0], J[0, 0]]]) / detJ
            dv = np.array([dmap[n] for n in conn])
            grad = invJ @ (dN @ dv)
            dg = N @ dv
            Ef += detJ * GC * (0.5 * dg * dg / L0 + 0.5 * L0 * float(grad @ grad))
    for eid, conn in mesh["tris"].items():
        co = np.array([nd[n] for n in conn], dtype=float)
        dN = np.array([[1.0, 0.0, -1.0], [0.0, 1.0, -1.0]])
        J = dN @ co
        detJ = J[0, 0] * J[1, 1] - J[0, 1] * J[1, 0]
        invJ = np.array([[J[1, 1], -J[0, 1]], [-J[1, 0], J[0, 0]]]) / detJ
        dv = np.array([dmap[n] for n in conn])
        grad = invJ @ (dN @ dv)
        dg = dv.mean()
        Ef += detJ * 0.5 * GC * (0.5 * dg * dg / L0 + 0.5 * L0 * float(grad @ grad))
    return Ef


def main():
    t0 = time.time()
    n_pass = n_fail = 0
    try:
        results_paths = [
            "C07_V4_FAILURE_LOCALIZATION_MAP.json",
            "C07_V4_CANONICAL_DEFINITIONS_AND_AUDIT_POINTS.json",
            "C07_V4_BASELINE_VS_CONSTRAINED_COMPARISON.json",
            "C07_V4_SHAPE_FUNCTION_TREATMENT_AND_T16256.json",
            "C07_V4_SERIALIZED_DAMAGE_AND_GP_HISTORY_AUDIT.json",
            "C07_V4_MONOTONICITY_RESULT.json",
            "C07_V4_SAMPLED_VS_CONTINUUM_QUALIFICATION.json",
            "C07_V4_ARTIFICIAL_DAMAGE_INFLATION_AND_ENERGY_CHANGE.json",
            "C07_V4_T16256_AND_HISTORY_PROVENANCE.json",
            "C07_V4_TRANSFER_MANIFEST_RECEIPT.json",
            "C07_V4_RECOMMENDATION.json",
            "C07_V4_ARTIFACT_MANIFEST.json",
            "C07_V4_CONSTRAINED_NODAL_DAMAGE.csv.gz",
            "C07_V4_ELEMENT_DAMAGE_DELTA.csv.gz",
            "C07_V4_CANDIDATE/PK_METHOD_C_CASE3_CYCLE7_V4_CONSTRAINED_CANDIDATE.inp",
        ]
        # ---- T01 provenance hashes ----
        ok = True
        det = []
        for tag, path, exp in (("donor", DONOR, EXPECTED["donor"]), ("deck", DECK, EXPECTED["deck"]),
                               ("phys", PHYS, EXPECTED["phys"]), ("uel", UEL, EXPECTED["uel"]),
                               ("orch", ORCH, EXPECTED["orch"])):
            s = sha256(path)
            ok = ok and (s == exp)
            det.append("%s:%s" % (tag, "OK" if s == exp else s))
        v3cand = os.path.join(VDIR, "C07_CORRECTED_CANDIDATE_16256",
                              "PK_METHOD_C_CASE3_CYCLE7_E16256H_CANDIDATE.inp")
        s = sha256(v3cand)
        ok = ok and (s == EXPECTED["v3cand"])
        det.append("v3candidate:%s" % ("OK" if s == EXPECTED["v3cand"] else s))
        check("T01", "immutable input and v3 candidate SHA-256 hashes match recorded values", ok, "; ".join(det))

        # ---- T02 artifact presence ----
        missing = [p for p in results_paths if not os.path.isfile(os.path.join(V4DIR, p))]
        check("T02", "all required V4 artifacts exist", len(missing) == 0, "missing=%s" % missing)

        # ---- T03 mesh identity C07 deck vs PHYS ----
        m7 = parse_mesh(DECK)
        mp_ = parse_phys(PHYS)
        ok = (m7["nodes"] == mp_["nodes"] and m7["quads"] == mp_["quads"] and m7["tris"] == mp_["tris"])
        check("T03", "C07 deck phase mesh equals C07 PHYS mesh (nodes, quads, tris)", ok,
              "nodes %d/%d quads %d/%d tris %d/%d" % (len(m7["nodes"]), len(mp_["nodes"]), len(m7["quads"]),
                                                       len(mp_["quads"]), len(m7["tris"]), len(mp_["tris"])))
        m6 = parse_mesh(DECK6)

        # ---- T04 donor state identity ----
        donor = load_json(DONOR)
        ok = (len(donor["u_nodal"]) == 15085 and len(donor["d_nodal"]) == 15085 and len(donor["h_gp"]) == 59071
              and abs(donor["max_history_MPa"] - 229.899765) < 1e-6 and donor["max_damage"] == 1.0)
        check("T04", "donor terminal state counts/identity match authenticated C06 values", ok,
              "u=%d d=%d h=%d maxH=%.9g maxD=%.9g" % (len(donor["u_nodal"]), len(donor["d_nodal"]),
                                                       len(donor["h_gp"]), donor["max_history_MPa"], donor["max_damage"]))
        donor_d = {int(k): float(v) for k, v in donor["d_nodal"].items()}
        donor_h = {}
        for k, v in donor["h_gp"].items():
            a, b = k.split("_")
            donor_h[(int(a), int(b))] = float(v)

        # load constrained nodal CSV
        dmap_base = {}
        dmap_con = {}
        area_node = {}
        with gzip.open(os.path.join(V4DIR, "C07_V4_CONSTRAINED_NODAL_DAMAGE.csv.gz"), "rt", encoding="utf-8") as fh:
            header = fh.readline()
            for line in fh:
                p = line.strip().split(",")
                nid = int(p[0])
                dmap_base[nid] = float(p[3])
                dmap_con[nid] = float(p[4])
                area_node[nid] = float(p[6])
        check("T05", "constrained nodal field CSV loads 16364 nodes and matches mesh node ids",
              len(dmap_con) == 16364 and set(dmap_con.keys()) == set(m7["nodes"].keys()),
              "n=%d" % len(dmap_con))

        comp = load_json(os.path.join(V4DIR, "C07_V4_BASELINE_VS_CONSTRAINED_COMPARISON.json"))
        loc = load_json(os.path.join(V4DIR, "C07_V4_FAILURE_LOCALIZATION_MAP.json"))
        mono = load_json(os.path.join(V4DIR, "C07_V4_MONOTONICITY_RESULT.json"))
        infl = load_json(os.path.join(V4DIR, "C07_V4_ARTIFICIAL_DAMAGE_INFLATION_AND_ENERGY_CHANGE.json"))
        tis = load_json(os.path.join(V4DIR, "C07_V4_SERIALIZED_DAMAGE_AND_GP_HISTORY_AUDIT.json"))
        man = load_json(os.path.join(V4DIR, "C07_V4_TRANSFER_MANIFEST_RECEIPT.json"))
        t16256 = load_json(os.path.join(V4DIR, "C07_V4_T16256_AND_HISTORY_PROVENANCE.json"))
        defs = load_json(os.path.join(V4DIR, "C07_V4_CANONICAL_DEFINITIONS_AND_AUDIT_POINTS.json"))
        cont = load_json(os.path.join(V4DIR, "C07_V4_SAMPLED_VS_CONTINUUM_QUALIFICATION.json"))

        # ---- T06 bounds and monotone consistency of constrained field ----
        ok = True
        maxinc = -1e9
        for nid in dmap_con:
            b = dmap_base[nid]; c = dmap_con[nid]
            if not (0.0 <= c <= 1.0 and c >= b - 1e-12):
                ok = False
            maxinc = max(maxinc, c - b)
        opt = man["projection"]["optimal_max_nodal_inflation"]
        ok = ok and abs(maxinc - opt) < 1e-9
        check("T06", "constrained nodal field in [0,1], >= baseline, max inflation equals LP optimum", ok,
              "max_inc=%.12g opt=%.12g" % (maxinc, opt))

        # ---- T07 baseline failure independent reproduction at worst M1 and M3 points ----
        ok = True; det = []
        # M1 worst point from localization JSON
        w1 = loc["baseline_registered_audit"]["M1_donor_phase_nodes"]["worst_point"]
        x, y, dd_ref = w1["x"], w1["y"], w1["delta"]
        # locate receiver element independently (brute force; 16335 elems)
        elem = locate_element(m7, x, y)
        drecv = field_at(m7, elem, dmap_base, x, y)
        donor_nid = None
        for nid, xy in m7["nodes"].items():
            if abs(xy[0] - x) < 1e-9 and abs(xy[1] - y) < 1e-9:
                donor_nid = nid  # same coordinate; find donor node id from donor mesh
        # for donor node coordinate, donor nodal value is the donor state value at the donor node id:
        # find donor node id by exact coordinate in m6
        dnid = None
        for nid, xy in m6["nodes"].items():
            if abs(xy[0] - x) < 1e-9 and abs(xy[1] - y) < 1e-9:
                dnid = nid
                break
        if dnid is not None:
            ddon = donor_d[dnid]
            delta = drecv - ddon
            ok = ok and abs(delta - dd_ref) < 2e-6 and delta < -TOL
            det.append("M1 worst: rec %.9f don %.9f delta %.9f json %.9f" % (drecv, ddon, delta, dd_ref))
        else:
            ok = False
            det.append("M1 worst donor node not found")
        # M3 worst point from baseline RC2 JSON
        w3 = loc["baseline_registered_audit"]["M3_receiver_quad_gauss_points"]["worst_point"]
        x3, y3, dd3 = w3["x"], w3["y"], w3["delta"]
        e3r = locate_element(m7, x3, y3)
        e3d = locate_element(m6, x3, y3)
        drecv3 = field_at(m7, e3r, dmap_base, x3, y3)
        ddon3 = field_at(m6, e3d, donor_d, x3, y3)
        delta3 = drecv3 - ddon3
        ok = ok and abs(delta3 - dd3) < 2e-6 and delta3 < -TOL
        det.append("M3 worst: delta %.9f json %.9f" % (delta3, dd3))
        check("T07", "baseline gate failure independently reproduced at worst M1/M3 points", ok, "; ".join(det))

        # ---- T08 baseline minima match v3 audit ----
        v3a = load_json(os.path.join(VDIR, "C07_COMMON_COORDINATE_FE_DAMAGE_AUDIT.json"))
        mapping = {"M1_donor_phase_nodes": "M1_donor_phase_nodes",
                   "M2_receiver_phase_nodes": "M2_receiver_phase_nodes",
                   "M3_receiver_quad_gauss_points": "M3_receiver_quad_gauss_points",
                   "M4_receiver_tri_integration_points": "M4_receiver_tri_integration_points",
                   "M5_wake_interior_quad_samples": "M5_wake_interior_quad_samples",
                   "M6_wake_interior_tri_samples": "M6_wake_interior_tri_samples",
                   "M7_receiver_element_centroids": "M7_receiver_element_centroids"}
        ok = True; det = []
        for k, vk in mapping.items():
            a = loc["baseline_registered_audit"][k]["min_delta"]
            b = v3a[vk]["min_delta"]
            va = loc["baseline_registered_audit"][k]["violation_count_below_neg_tol"]
            vb = v3a[vk]["violation_count_below_neg_tol"]
            if abs(a - b) > 1e-9 or abs(va - vb) > 1:
                ok = False
                det.append("%s mismatch min %.3g/%.3g viol %d/%d" % (k, a, b, va, vb))
        check("T08", "baseline canonical audit minima reproduce the v3 audit (counts within 1 boundary sample)", ok,
              "; ".join(det) if det else "all matched")

        # ---- T09 constrained audit zero violations from artifacts ----
        ok = True; det = []
        for tag in ("constrained_V4_Linf_recommended", "constrained_V4_L1"):
            for k in mapping:
                a = comp["audit_results"][tag][k]["min_delta"]
                v = comp["audit_results"][tag][k]["violation_count_below_neg_tol"]
                if a < -TOL or v != 0:
                    ok = False
                    det.append("%s/%s min %.3g viol %d" % (tag, k, a, v))
        check("T09", "constrained projections have zero violations on M1..M7 in artifacts", ok,
              "; ".join(det) if det else "0 violations all sets for both projections")

        # ---- T10 independent constraint check at sampled points of each canonical set ----
        # recompute delta for the previously-worst baseline point of each set using the constrained field
        ok = True; det = []
        for k, vk in mapping.items():
            if k == "M2_receiver_phase_nodes":
                continue
            w = loc["baseline_registered_audit"][k]["worst_point"]
            xw, yw = w["x"], w["y"]
            if k == "M1_donor_phase_nodes":
                er = locate_element(m7, xw, yw)
                drecv = field_at(m7, er, dmap_con, xw, yw)
                dnid = None
                for nid, xy in m6["nodes"].items():
                    if abs(xy[0] - xw) < 1e-9 and abs(xy[1] - yw) < 1e-9:
                        dnid = nid; break
                ddon = donor_d[dnid]
            else:
                er = locate_element(m7, xw, yw)
                ed = locate_element(m6, xw, yw)
                drecv = field_at(m7, er, dmap_con, xw, yw)
                ddon = field_at(m6, ed, donor_d, xw, yw)
            delta = drecv - ddon
            if delta < -TOL:
                ok = False
            det.append("%s:%.2e" % (k, delta))
        check("T10", "constrained field at the former worst point of every set satisfies delta_d >= -1e-7", ok,
              " ".join(det))

        # ---- T11 UEL source conventions ----
        ulines = open(UEL, "r", encoding="utf-8", errors="replace").read().splitlines()
        def has(sub, lo=None):
            for i, l in enumerate(ulines):
                if sub in l and (lo is None or i + 1 >= lo):
                    return i + 1
            return None
        ok = True; det = []
        checks = [
            ("SVARS(8+KPT)", 248, 255),
            ("SVARS(6+KPT)", 256, 260),
            ("HIST = SV_H_TRIAL(PHYSIDX, 1)", 620, 626),
            ("SVARS(7)  = D_AVG", 650, 670),
            ("SVARS(8)  = HIST", 650, 670),
            ("SVARS(9)  = HIST", 650, 670),
            ("SVARS(16) = HIST", 650, 670),
            ("IF (KSTEP .EQ. 1 .AND. KINC .LE. 1)", 245, 252),
        ]
        for sub, lo, hi in checks:
            ln = has(sub)
            good = ln is not None and lo <= ln <= hi
            ok = ok and good
            det.append("%s@%s" % (sub, ln))
        check("T11", "frozen UEL triangle/quad SVARS read/output conventions present at expected lines", ok,
              "; ".join(det))

        # ---- T12 triangle 16256 independent reconstruction ----
        conn = m7["tris"][T16256]
        co = np.array([m7["nodes"][n] for n in conn], dtype=float)
        cx, cy = co[:, 0].mean(), co[:, 1].mean()
        ed = locate_element(m6, cx, cy)
        ok = (ed is not None and ed[0] == "quad")
        if ok:
            deid = ed[1]
            gp_h = [donor_h.get((deid, gg), 0.0) for gg in range(1, 5)]
            hm = max(0.0, sum(gp_h) / 4.0)
            ok = (abs(hm - H16256) < 1e-8 and deid == 11937 and cx > 10.0 and cy < 70.0
                  and sum(co[:, 1]) / 3.0 < 70.0)
            det = "centroid=(%.7f,%.7f) donor_eid=%d H=%.14g" % (cx, cy, deid, hm)
        else:
            det = "no donor element found"
        check("T12", "triangle 16256 independently mapped to donor quad 11937 and H=84.18313980102539 MPa", ok, det)

        # ---- T13 immutable deck IC audit ----
        lines_deck, ic_start, ic_end, recs_deck = parse_ic(DECK)
        ok = (len(recs_deck) == 16335 and len(lines_deck) == len(open(DECK, "r", encoding="utf-8", errors="replace").read().splitlines()))
        # stored damage matches baseline element mean within quantization
        maxdd = 0.0
        for qid, conn in m7["quads"].items():
            da = sum(dmap_base[n] for n in conn) / 4.0
            maxdd = max(maxdd, abs(recs_deck[qid][0] - da))
        for tid, conn in m7["tris"].items():
            da = sum(dmap_base[n] for n in conn) / 3.0
            maxdd = max(maxdd, abs(recs_deck[tid][0] - da))
        ok = ok and maxdd < TOL
        # T16256 stored H == 0.0
        h16256_stored = recs_deck[T16256][4]
        ok = ok and h16256_stored == 0.0
        # history nonneg and one zero slot at tri 16256
        zeros = []
        above = 0
        for eid, rec in recs_deck.items():
            if eid in m7["quads"]:
                hh = [rec[3 + g] for g in range(1, 5)]
            else:
                hh = [rec[4]]
            for v in hh:
                if v < 0:
                    ok = False
                if v == 0.0:
                    zeros.append(eid)
            above = max(above, max(hh))
        ok = ok and zeros == [T16256] and abs(above - 229.899765) < 1e-5
        check("T13", "immutable deck IC: 16335 records, d_avg matches baseline nodal mean within 1e-7, "
                     "stored H>=0 with single zero at tri 16256, max H 229.899765", ok,
              "records=%d max|dser-recon|=%.3e zeros=%s maxH=%.6f" % (len(recs_deck), maxdd, zeros, above))

        # ---- T14 candidate deck checks ----
        cand_path = os.path.join(V4DIR, "C07_V4_CANDIDATE",
                                 "PK_METHOD_C_CASE3_CYCLE7_V4_CONSTRAINED_CANDIDATE.inp")
        cand_sha = sha256(cand_path)
        ok = (cand_sha == man["candidate_deck"]["sha256"])
        lines_c, ics_c, ice_c, recs_c = parse_ic(cand_path)
        # IC location identical, only IC lines changed, same total lines
        ok = ok and (len(lines_c) == len(lines_deck) and ics_c == ic_start and ice_c == ic_end)
        raw_a = open(DECK, "rb").read().splitlines(keepends=True)
        raw_b = open(cand_path, "rb").read().splitlines(keepends=True)
        diffs = [i for i, (a, b) in enumerate(zip(raw_a, raw_b)) if a != b]
        ok = ok and len(diffs) == len(raw_a) - len(raw_b) + len(diffs)  # same length
        ok = ok and all(ic_start < i < ic_end for i in diffs)
        # candidate d_avg matches constrained element mean
        maxdc = 0.0
        for qid, conn in m7["quads"].items():
            da = sum(dmap_con[n] for n in conn) / 4.0
            maxdc = max(maxdc, abs(recs_c[qid][0] - da))
            deg = (1 - da) ** 2 + 1e-7
            if abs(recs_c[qid][14] - deg) > 2e-7:
                ok = False
        for tid, conn in m7["tris"].items():
            da = sum(dmap_con[n] for n in conn) / 3.0
            maxdc = max(maxdc, abs(recs_c[tid][0] - da))
            deg = (1 - da) ** 2 + 1e-7
            if abs(recs_c[tid][14] - deg) > 2e-7:
                ok = False
        ok = ok and maxdc < TOL
        # candidate history identical to immutable except triangle 16256 -> H16256 in slots 5..9 & 16
        h_ok = True
        for eid in recs_deck:
            if eid == T16256:
                continue
            if eid in m7["quads"]:
                sl = [3 + g for g in range(1, 5)] + [7 + g for g in range(1, 5)] + [15]
                # compare H-related slots only: SVARS 5..8 (idx4..7), 9..12 (idx8..11), 16 (idx15)
                if any(abs(recs_c[eid][j] - recs_deck[eid][j]) > 0 for j in [4, 5, 6, 7, 8, 9, 10, 11, 15]):
                    h_ok = False
            else:
                if any(abs(recs_c[eid][j] - recs_deck[eid][j]) > 0 for j in [4, 5, 6, 7, 8, 15]):
                    h_ok = False
        rc = recs_c[T16256]
        hok2 = all(abs(rc[j] - H16256) < 1e-5 for j in [4, 5, 6, 7, 8, 15])
        ok = ok and h_ok and hok2
        check("T14", "candidate deck: SHA matches manifest, same line count/IC location, changes only in IC, "
                     "d_avg/deg match constrained field, history unchanged except tri 16256 H corrected",
              ok, "sha=%s changed_lines=%d max|dser-recon|=%.3e t16256_slots_ok=%s"
              % (cand_sha[:16] + "...", len(diffs), maxdc, hok2))

        # ---- T15 candidate deterministic regeneration from artifacts ----
        # Rebuild the IC block from the CSV constrained field + immutable history + 16256 fix, using an
        # independent formatter, and compare the resulting deck bytes to the candidate file.
        def fmt(v):
            return "%14.7e" % v
        out = list(raw_a)
        k = 0
        for eid in sorted(m7["quads"]):
            conn = m7["quads"][eid]
            da = sum(dmap_con[n] for n in conn) / 4.0
            h1, h2, h3, h4 = [recs_deck[eid][4 + g] for g in range(4)]
            deg = (1 - da) ** 2 + 1e-7
            sv = [da, da, da, da, h1, h2, h3, h4, h1, h2, h3, h4, da, da, deg, h1, 0.0, 0.0]
            s1 = "%8d, " % eid + ", ".join(fmt(v) for v in sv[:7])
            s2 = "  " + ", ".join(fmt(v) for v in sv[7:15])
            s3 = "  " + ", ".join(fmt(v) for v in sv[15:18])
            for ss in (s1, s2, s3):
                out[ic_start + 1 + k] = (ss.encode() + b"\r\n" if b"\r\n" in raw_a[ic_start] else ss.encode() + b"\n")
                k += 1
        for eid in sorted(m7["tris"]):
            conn = m7["tris"][eid]
            da = sum(dmap_con[n] for n in conn) / 3.0
            h1 = H16256 if eid == T16256 else recs_deck[eid][4]
            deg = (1 - da) ** 2 + 1e-7
            sv = [da, da, da, 0.0, h1, h1, h1, h1, h1, 0.0, 0.0, 0.0, da, da, deg, h1, 0.0, 0.0]
            s1 = "%8d, " % eid + ", ".join(fmt(v) for v in sv[:7])
            s2 = "  " + ", ".join(fmt(v) for v in sv[7:15])
            s3 = "  " + ", ".join(fmt(v) for v in sv[15:18])
            for ss in (s1, s2, s3):
                out[ic_start + 1 + k] = (ss.encode() + b"\r\n" if b"\r\n" in raw_a[ic_start] else ss.encode() + b"\n")
                k += 1
        regen = b"".join(out)
        ok = (hashlib.sha256(regen).hexdigest().upper() == cand_sha)
        check("T15", "candidate deck deterministically regenerated from the constrained nodal CSV + immutable "
                     "history + 16256 fix (independent formatter)", ok, "regen_sha=%s" % hashlib.sha256(regen).hexdigest().upper()[:16])

        # ---- T16 fracture energy independent recomputation ----
        Eb = fracture_energy(m7, dmap_base)
        Ec = fracture_energy(m7, dmap_con)
        Ed = fracture_energy(m6, donor_d)
        fe = infl["V4_Linf_recommended"]["fracture_energy_functional_kNmm"]
        ok = (abs(Eb - fe["receiver_baseline"]["E_f_total"]) < 1e-6
              and abs(Ec - fe["receiver_V4_Linf"]["E_f_total"]) < 1e-6
              and abs(Ed - fe["donor_mesh_recomputed"]["E_f_total"]) < 1e-6)
        check("T16", "fracture-energy functional independently recomputed on receiver/donor meshes matches JSON",
              ok, "Eb=%.8f Ec=%.8f Ed=%.8f json=(%.8f %.8f %.8f)"
              % (Eb, Ec, Ed, fe["receiver_baseline"]["E_f_total"],
                 fe["receiver_V4_Linf"]["E_f_total"], fe["donor_mesh_recomputed"]["E_f_total"]))

        # ---- T17 M8 informational remains negative (honest) ----
        ok = (comp["M8_informational"]["baseline"]["min_delta"] < -TOL
              and comp["M8_informational"]["V4_Linf"]["min_delta"] < -TOL)
        check("T17", "M8 informational element-mean comparison remains violating (not hidden)", ok,
              "base %.4g V4 %.4g" % (comp["M8_informational"]["baseline"]["min_delta"],
                                     comp["M8_informational"]["V4_Linf"]["min_delta"]))

        # ---- T18 continuum residual disclosed ----
        ok = (cont["refined_continuum_check"]["V4_Linf"]["min_delta"] < -TOL
              and cont["refined_continuum_check"]["V4_Linf"]["violations_below_neg_1e-7"] > 0)
        check("T18", "continuum refined residual disclosed and negative (no fake continuum certificate)", ok,
              "refined min %.4g viol %d" % (cont["refined_continuum_check"]["V4_Linf"]["min_delta"],
                                            cont["refined_continuum_check"]["V4_Linf"]["violations_below_neg_1e-7"]))

        # ---- T19 definitions / tolerance unchanged ----
        ok = (defs["registered_tolerance"]["value"] == TOL
              and defs["sample_sets_M1_to_M7"]["M1_donor_phase_nodes"]["n_points"] == 15084
              and defs["sample_sets_M1_to_M7"]["M2_receiver_phase_nodes"]["n_points"] == 16364
              and defs["sample_sets_M1_to_M7"]["M3_receiver_quad_gauss_points"]["n_points"] == 63752
              and defs["sample_sets_M1_to_M7"]["M4_receiver_tri_integration_points"]["n_points"] == 397)
        check("T19", "canonical definitions preserve the registered 1e-7 tolerance and audit-point counts", ok,
              "tol=%s" % defs["registered_tolerance"]["value"])

        # ---- T20 artifact manifest sha list matches files on disk ----
        aman = load_json(os.path.join(V4DIR, "C07_V4_ARTIFACT_MANIFEST.json"))
        ok = True; det = []
        for relp, s in aman["files"].items():
            fp = os.path.join(REPO, relp)
            if not os.path.isfile(fp):
                ok = False; det.append("missing:" + relp)
            elif sha256(fp) != s:
                ok = False; det.append("sha:" + relp)
        check("T20", "manifest file list matches on-disk SHA-256 for every produced artifact", ok,
              "; ".join(det) if det else "%d files verified" % len(aman["files"]))

        # ---- T21 status / no execution claims ----
        ok = (man["status"] == "PREPARED_ONLY" and man["pbs_consumed"] == 0
              and man["datacheck_submitted"] is False and man["solve_submitted"] is False
              and man["abaqus_executed"] is False and man["ssh_used"] is False)
        check("T21", "receipt is PREPARED_ONLY with 0 PBS and no datacheck/solve/Abaqus/SSH", ok,
              "status=%s pbs=%s" % (man["status"], man["pbs_consumed"]))

        # ---- T22 immutable inputs unchanged after tests ----
        ok = all(sha256(p) == e for p, e in ((DONOR, EXPECTED["donor"]), (DECK, EXPECTED["deck"]),
                                             (PHYS, EXPECTED["phys"]), (UEL, EXPECTED["uel"]),
                                             (ORCH, EXPECTED["orch"])))
        ok = ok and sha256(v3cand) == EXPECTED["v3cand"]
        check("T22", "immutable inputs and v3 candidate still byte-unchanged after all tests", ok, "")

        n_pass = sum(1 for r in RESULTS if r["passed"])
        n_fail = sum(1 for r in RESULTS if not r["passed"])
    except Exception as ex:
        import traceback
        traceback.print_exc()
        n_fail += 1
        RESULTS.append({"id": "EXC", "description": "unhandled exception in tests", "passed": False,
                        "detail": repr(ex)})

    out = {
        "record": "C07_V4_TEST_RESULTS",
        "operation_id": "C07_CONSTRAINED_COMMON_COORDINATE_TRANSFER_CORRECTION_V4",
        "executor_agent": "AGENT_1",
        "pbs_this_operation": 0,
        "test_script": os.path.relpath(os.path.abspath(__file__), REPO).replace("\\", "/"),
        "n_checks": len(RESULTS),
        "n_pass": n_pass,
        "n_fail": n_fail,
        "overall": "PASS" if (n_fail == 0) else "FAIL",
        "checks": RESULTS,
    }
    outp = os.path.join(V4DIR, "C07_V4_TEST_RESULTS.json")
    with open(outp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=2)
        fh.write("\n")
    print("\nTESTS: %d passed, %d failed -> %s (%.1fs)" % (n_pass, n_fail, out["overall"], time.time() - t0))
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
