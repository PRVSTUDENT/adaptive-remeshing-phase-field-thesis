# -*- coding: utf-8 -*-
"""IRR-T10 bounded stronger continuum-certification comparison driver.

Compares, with ONE bounded stronger certification implementation:
  A1  existing fixed receiver (C07)              + V5 round-3 constrained field
  A2  existing fixed receiver (C07)              + unconstrained transfer baseline
  B   existing localized wake-refinement candidate (17599/18946) + unconstrained transfer
  C   the single new donor-space-preserving candidate (donor mesh retained) + identity transfer

For every case the V5 (weak, element-level Lipschitz) classifier is re-run on
the SAME field so the comparison is exact.
"""

import gzip
import json
import os
import sys
import time
from collections import OrderedDict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import irr_common as C  # noqa: E402
import irr_certify as IC  # noqa: E402
import irr_certify2 as IC2  # noqa: E402
import c07_current_transfer_and_hold_audit as prev  # noqa: E402
import c07_v5_transfer_core as core  # noqa: E402

V5DONOR = C.DONOR_STATE
V5_ROUND3_CSV = os.path.join(C.V5DIR, "C07_V5_ROUND3_CONSTRAINED_NODAL_DAMAGE.csv.gz")
V5_MESH_JSON = os.path.join(C.V5DIR, "C07_V5_LOCAL_WAKE_REFINEMENT_MESH_CANDIDATE.json")
V5_V4_VIOL_CSV = os.path.join(C.V5DIR, "C07_V5_V4_21X21_REFINE_VIOLATIONS.csv.gz")
IRR_MESH_JSON = os.path.join(C.IRRDIR, "C07_IRR_V1_DONOR_SPACE_PRESERVING_MESH_CANDIDATE.json")


def mesh_from_candidate_json(path):
    obj = json.load(open(path, "r"))
    nodes = {int(n): (float(x), float(y)) for n, x, y in obj["nodes"]}
    quads = {int(e): tuple(int(v) for v in conn) for e, conn in obj["quads"]}
    tris = {int(e): tuple(int(v) for v in conn) for e, conn in obj["tris"]}
    return {"nodes": nodes, "quads": quads, "tris": tris}


def load_fields():
    donor = json.load(open(V5DONOR, "r"))
    donor_d = {int(k): float(v) for k, v in donor["d_nodal"].items()}
    donor_mesh = prev.parse_layered_deck_mesh(C.DECK_C06)
    rec_mesh = prev.parse_layered_deck_mesh(C.DECK_C07)
    rnids = sorted(rec_mesh["nodes"])
    ridx = {n: i for i, n in enumerate(rnids)}
    d_base = np.zeros(len(rnids))
    d_round3 = np.zeros(len(rnids))
    with gzip.open(V5_ROUND3_CSV, "rt", encoding="utf-8") as fh:
        fh.readline()
        for line in fh:
            p = line.strip().split(",")
            i = ridx[int(p[0])]
            d_base[i] = float(p[3])
            d_round3[i] = float(p[5])
    base_dict = {n: float(d_base[ridx[n]]) for n in rnids}
    r3_dict = {n: float(d_round3[ridx[n]]) for n in rnids}
    return donor_mesh, donor_d, rec_mesh, base_dict, r3_dict


def case_definitions():
    donor_mesh, donor_d, rec_mesh, base_dict, r3_dict = load_fields()
    out = []

    out.append(OrderedDict([
        ("id", "A1_fixed_receiver_V5_round3"),
        ("receiver_mesh", rec_mesh), ("d_rec", r3_dict),
        ("donor_mesh", donor_mesh), ("d_don", donor_d),
        ("field_description", "V5 round-3 constrained (minimax adaptive) nodal field on the "
                              "fixed C07 receiver mesh"),
        ("field_provenance", C.rp(V5_ROUND3_CSV)),
    ]))
    out.append(OrderedDict([
        ("id", "A2_fixed_receiver_unconstrained"),
        ("receiver_mesh", rec_mesh), ("d_rec", base_dict),
        ("donor_mesh", donor_mesh), ("d_don", donor_d),
        ("field_description", "unconstrained slit-aware generalized transfer baseline "
                              "(d_baseline column of the same V5 CSV)"),
        ("field_provenance", C.rp(V5_ROUND3_CSV)),
    ]))
    mesh_b = mesh_from_candidate_json(V5_MESH_JSON)
    bn = sorted(mesh_b["nodes"])
    d_b = core.transfer_nodal_generalized(donor_mesh, donor_d, mesh_b)
    out.append(OrderedDict([
        ("id", "B_wake_refinement_candidate"),
        ("receiver_mesh", mesh_b),
        ("d_rec", {n: float(d_b[n]) for n in bn}),
        ("donor_mesh", donor_mesh), ("d_don", donor_d),
        ("field_description", "unconstrained slit-aware generalized transfer onto the V5 "
                              "localized wake-refinement candidate mesh (17599 nodes / "
                              "18946 elements) using the same read-only transfer operator"),
        ("field_provenance", C.rp(V5_MESH_JSON) + " + c07_v5_transfer_core."
                                                   "transfer_nodal_generalized"),
    ]))
    mesh_c = mesh_from_candidate_json(IRR_MESH_JSON)
    out.append(OrderedDict([
        ("id", "C_donor_retained_identity"),
        ("receiver_mesh", mesh_c),
        ("d_rec", {n: float(donor_d[n]) for n in mesh_c["nodes"]}),
        ("donor_mesh", donor_mesh), ("d_don", donor_d),
        ("field_description", "identity transfer: receiver mesh = retained C06 donor mesh "
                              "and receiver nodal obstacle = donor nodal damage "
                              "(node-for-node)"),
        ("field_provenance", C.rp(IRR_MESH_JSON)),
    ]))
    return out


def field_stats(mesh, dd):
    v = np.array(list(dd.values()), dtype=float)
    return OrderedDict([
        ("n_nodes", int(len(mesh["nodes"]))),
        ("n_quads", int(len(mesh["quads"]))),
        ("n_tris", int(len(mesh["tris"]))),
        ("d_min", float(v.min())), ("d_max", float(v.max())), ("d_mean", float(v.mean())),
    ])


def main(selected=None):
    t0 = time.time()
    limits = IC.ensure_limits()
    cases = case_definitions()
    results = []
    for cd in cases:
        if selected and cd["id"] not in selected:
            continue
        t1 = time.time()
        print("[T10] case", cd["id"], flush=True)
        summary, witnesses, pairdata = IC2.certify_case(
            cd["receiver_mesh"], cd["d_rec"], cd["donor_mesh"], cd["d_don"], limits,
            cd["id"], verbose=True, also_v5_method=True)
        print("[T10] case %s done in %.1fs: pass=%.3f fail=%.3f unres=%.3f leaves=%d stopped=%s"
              % (cd["id"], time.time() - t1, summary["area_pass_fraction"],
                 summary["area_fail_fraction"], summary["area_unresolved_fraction"],
                 summary["total_leaves"], summary["stopped_by"]), flush=True)
        npz = os.path.join(C.IRRDIR, "IRR_T10_PAIRDETAIL_%s.npz" % cd["id"])
        np.savez_compressed(npz, **pairdata)
        rec = OrderedDict([
            ("id", cd["id"]),
            ("field_description", cd["field_description"]),
            ("field_provenance", cd["field_provenance"]),
            ("field_stats", field_stats(cd["receiver_mesh"], cd["d_rec"])),
            ("stronger_certification", summary),
            ("v5_weak_method_reference", summary.pop("v5_method_reference", None)),
            ("n_witnesses_recorded", len(witnesses)),
            ("witness_sample", witnesses[:20]),
            ("pair_detail_npz", {"path": C.rp(npz), "sha256": C.sha256(npz)}),
        ])
        results.append(rec)

    out = OrderedDict()
    out["record"] = "IRR_T10_STRONGER_CERTIFICATION_COMPARISON"
    out["operation_id"] = "METHOD_C_SHARED_OPERATIVE_IRREVERSIBILITY_EXPERIMENTAL_CLOSURE_V1"
    out["executor_agent"] = "AGENT_1"
    out["pbs_this_operation"] = 0
    out["addressed_findings"] = ["ORCH57-F08", "ORCH57-E05", "IRR-T10"]
    out["authorisation"] = ("mesh_strategy_decision.certification_work_limit: ONE bounded stronger "
                            "certification implementation; max additional fixed-mesh "
                            "constraint-generation rounds = 0; max additional mesh candidates = 1")
    out["registered_limits"] = limits
    out["registered_limits_file"] = {"path": C.rp(IC.LIMITS_PATH), "sha256": C.sha256(IC.LIMITS_PATH)}
    out["method"] = OrderedDict([
        ("name", "local difference-field bound with adaptive subdivision of the "
                 "receiver/donor element-pair intersection polygons"),
        ("difference_from_v5", "V5 used ONE element-level first-order Lipschitz bound per "
                               "intersection polygon with a fixed level-1 fan triangulation. "
                               "Here the bound is recomputed locally on each adaptively "
                               "subdivided cell (preimage-box Jacobian and derivative "
                               "extremes) and cells are refined until the bound is conclusive "
                               "or the registered limits are reached."),
        ("delta_definition", "delta(x) = d_receiver_FE(x) - d_donor_FE(x) >= -1e-7 (registered, "
                             "unchanged)"),
        ("same_element_optimisation", "when receiver and donor element have identical global "
                                      "connectivity and coordinates, delta is itself one "
                                      "Q4/T3 field with nodal values (d_rec - d_don) and the "
                                      "bound is computed on the difference directly"),
        ("t3_t3", "exact in one shot: both fields are affine, delta attains its minimum at a "
                  "polygon vertex"),
        ("rigour_caveats", [
            "The Q4 preimage box of a cell is taken as the bounding box of the vertex "
            "preimages padded by |grad xi|_el * 2r and clamped to [-1,1]^2.  This is a "
            "conservative superset of the true preimage because every point of the cell is "
            "within 2r of a vertex.",
            "min det(J) is evaluated at box corners using bilinearity of det(J); positive "
            "definiteness of the element map is required on the whole box, otherwise the cell "
            "is UNRESOLVED (fail closed).",
            "Floating-point safety: derivative bounds are inflated by 1.000001, det(J) is "
            "deflated by 0.999999 and a fixed 1e-13 is subtracted from every certified lower "
            "bound.",
            "Certification is of the FE difference field on the intersection polygons; it is "
            "not a certification of any physical admissibility of the transferred damage.",
        ]),
    ])
    out["preserved_v5_counterexamples"] = OrderedDict([
        ("v5_v4_refine_violations_csv", {"path": C.rp(V5_V4_VIOL_CSV),
                                         "sha256": C.sha256(V5_V4_VIOL_CSV) if
                                         os.path.isfile(V5_V4_VIOL_CSV) else None}),
        ("v5_recorded_certification",
         "C07_V5: 68024 pairs; CERTIFIED_PASS 2.4740235 mm2 (76), CERTIFIED_FAIL 94.2264193 mm2 "
         "(859), UNRESOLVED 7234.2135157 mm2 (67089); min_sample_delta -1.009747e-03"),
        ("preserved_unchanged", True),
    ])
    out["cases"] = results
    out["comparison_table"] = [
        OrderedDict([
            ("case", r["id"]),
            ("n_nodes", r["field_stats"]["n_nodes"]),
            ("n_elements", r["field_stats"]["n_quads"] + r["field_stats"]["n_tris"]),
            ("stronger_pass_mm2", r["stronger_certification"]["area_CERTIFIED_PASS_mm2"]),
            ("stronger_fail_mm2", r["stronger_certification"]["area_CERTIFIED_FAIL_mm2"]),
            ("stronger_unresolved_mm2", r["stronger_certification"]["area_UNRESOLVED_mm2"]),
            ("stronger_pass_fraction", r["stronger_certification"]["area_pass_fraction"]),
            ("stronger_fail_fraction", r["stronger_certification"]["area_fail_fraction"]),
            ("stronger_unresolved_fraction", r["stronger_certification"]["area_unresolved_fraction"]),
            ("min_sample_delta", r["stronger_certification"]["min_sample_delta_overall"]),
            ("total_leaves", r["stronger_certification"]["total_leaves"]),
            ("stopped_by", r["stronger_certification"]["stopped_by"]),
            ("v5_weak_pass_mm2",
             (r["v5_weak_method_reference"] or {}).get("by_class", {}).get(
                 "CERTIFIED_PASS", {}).get("area_mm2")),
            ("v5_weak_fail_mm2",
             (r["v5_weak_method_reference"] or {}).get("by_class", {}).get(
                 "CERTIFIED_FAIL", {}).get("area_mm2")),
            ("v5_weak_unresolved_mm2",
             (r["v5_weak_method_reference"] or {}).get("by_class", {}).get(
                 "UNRESOLVED", {}).get("area_mm2")),
            ("certified_for_physical_acceptance",
             r["stronger_certification"]["certified_for_physical_acceptance"]),
        ]) for r in results
    ]
    out["decision"] = ("QUANTIFIED_COMPARISON_ONLY__NO_MESH_SELECTED_FOR_PHYSICAL_ACCEPTANCE")
    out["runtime_s"] = float(time.time() - t0)
    p = os.path.join(C.IRRDIR, "IRR_T10_STRONGER_CERTIFICATION_COMPARISON.json")
    sha = C.dump_json(p, out)
    print("WROTE", C.rp(p), sha, "runtime %.1f" % (time.time() - t0))
    return 0


if __name__ == "__main__":
    sel = sys.argv[1:] if len(sys.argv) > 1 else None
    sys.exit(main(sel))
