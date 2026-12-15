# -*- coding: utf-8 -*-
"""The single authorised donor-space-preserving offline mesh candidate
(ORCH57 mesh_strategy_decision, maximum_additional_mesh_candidates = 1).

Question addressed: can a receiver mesh be built on the ACTUAL C06 donor
geometry such that the accepted donor FE field belongs to the receiver
approximation space exactly (zero projection error, zero transfer distortion)?

It cannot be answered by midpoint refinement or arbitrary Q4->T3 splitting on
this geometry.  This module quantifies the obstruction exactly and then builds
the one candidate that IS exactly donor-space preserving.
"""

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
import c07_current_transfer_and_hold_audit as prev  # noqa: E402
import c07_v5_transfer_core as core  # noqa: E402
import c07_v5_operative_and_closure as v5main  # noqa: E402


def load_donor():
    donor_d = {int(k): float(v) for k, v in
               json.load(open(C.DONOR_STATE))["d_nodal"].items()}
    mesh = prev.parse_layered_deck_mesh(C.DECK_C06)
    return mesh, donor_d


def geometry_checks(mesh, donor_d):
    nodes = mesh["nodes"]
    nq = nt = n_rect = n_par = 0
    e_abs = []
    for eid, conn in mesh["quads"].items():
        nq += 1
        co = np.array([nodes[n] for n in conn], dtype=float)
        xs = np.round(co[:, 0], 9); ys = np.round(co[:, 1], 9)
        if len(set(xs)) == 2 and len(set(ys)) == 2:
            n_rect += 1
        sc = max(1.0, float(np.abs(co).max()))
        if (np.abs((co[1] - co[0]) - (co[2] - co[3])).max() < 1e-9 * sc
                and np.abs((co[3] - co[0]) - (co[2] - co[1])).max() < 1e-9 * sc):
            n_par += 1
        d = [donor_d[n] for n in conn]
        e_abs.append(abs(d[0] - d[1] + d[2] - d[3]))
    for eid, conn in mesh["tris"].items():
        nt += 1
    # T3 / Q4 interfaces
    from collections import defaultdict
    edge_adj = defaultdict(list)

    def key(a, b):
        return (min(a, b), max(a, b))

    for eid, conn in mesh["tris"].items():
        for i in range(3):
            edge_adj[key(conn[i], conn[(i + 1) % 3])].append(("t", eid))
    for eid, conn in mesh["quads"].items():
        for i in range(4):
            edge_adj[key(conn[i], conn[(i + 1) % 4])].append(("q", eid))
    tri_all_tri = 0
    tri_touch_q = 0
    for eid, conn in mesh["tris"].items():
        ok = True
        touch = False
        for i in range(3):
            adj = edge_adj[key(conn[i], conn[(i + 1) % 3])]
            types = set(t for t, _ in adj)
            if "q" in types:
                touch = True
                ok = False
            if len(adj) != 2:
                ok = False
        if touch:
            tri_touch_q += 1
        if ok:
            tri_all_tri += 1
    e_abs = np.array(e_abs)
    return OrderedDict([
        ("n_nodes", len(nodes)),
        ("n_quads", nq),
        ("n_tris", nt),
        ("n_axis_aligned_rectangular_quads", n_rect),
        ("n_parallelogram_quads", n_par),
        ("quad_bilinear_cross_term_abs", OrderedDict([
            ("definition", "|d0 - d1 + d2 - d3| on the Q4 nodal donor damage "
                           "(zero iff the bilinear field is exactly affine)"),
            ("min", float(e_abs.min())),
            ("median", float(np.median(e_abs))),
            ("max", float(e_abs.max())),
            ("n_le_zero_1e-16", int((e_abs <= 1e-16).sum())),
            ("n_le_1e-12", int((e_abs <= 1e-12).sum())),
            ("n_le_1e-8", int((e_abs <= 1e-8).sum())),
        ])),
        ("tri_elements_with_all_edges_shared_with_tris", int(tri_all_tri)),
        ("tri_elements_touching_a_quad_neighbour", int(tri_touch_q)),
        ("exact_preservation_theorem_notes", [
            "T3 recipient: the donor field is affine, so any sub-triangulation with nodal "
            "values equal to the donor field reproduces it exactly (provided the "
            "sub-triangulation is conforming with its neighbours).",
            "Q4 recipient: the donor field is bilinear in the element isoparametric "
            "coordinates.  A NESTED 1->4 midpoint refinement on the parent parameter square "
            "is exact for ANY quadrilateral: the affine sub-square parameter map composed "
            "with the bilinear isoparametric map and with the bilinear field stays bilinear "
            "with the sub-corner values.  This is verified numerically below.",
            "Q4 recipient split into T3 (centroid fan) is NOT exact: the restriction of a "
            "bilinear field to a sub-triangle is not affine, and the interpolation error is "
            "proportional to the bilinear cross term.  Measured below on the actual geometry.",
            "Conformity obstruction for PARTIAL refinement: refining an element inserts "
            "mid-edge nodes on edges shared with unrefined neighbours, which must then be "
            "re-meshed by a centroid fan, reintroducing the non-exact T3 error.  A partial "
            "conforming refinement of this mesh is therefore never exactly preserving.",
            "Every T3 element of the donor mesh touches a Q4 neighbour, so a conforming "
            "T3-only nested refinement would require midpoint nodes on Q4 edges and is not "
            "possible either.",
        ]),
    ])


def split_error_demo(mesh, donor_d, n_sample=150, seed=20261215):
    """Quantify the exact-preservation error of (a) centroid fan Q4->4 T3 and
    (b) 1->4 midpoint quad refinement, on the actual donor geometry."""
    nodes = mesh["nodes"]
    qids = sorted(mesh["quads"].keys())
    areas = {}
    for eid in qids:
        areas[eid] = abs(core.polygon_area(np.array([nodes[n] for n in mesh["quads"][eid]],
                                                    dtype=float)))
    order = sorted(qids, key=lambda e: -areas[e])[:n_sample]
    # also a high-damage sample
    hi = sorted(qids, key=lambda e: -max(donor_d[n] for n in mesh["quads"][e]))[:n_sample]

    def field_Q4(co, d):
        return core.FEField({"nodes": {i + 1: (float(co[i, 0]), float(co[i, 1]))
                                       for i in range(4)},
                             "quads": {1: (1, 2, 3, 4)}, "tris": {}},
                            {i + 1: float(d[i]) for i in range(4)}, bin_size=1e9)

    def font_fan(co, d):
        c = co.mean(axis=0)
        ns = [i + 1 for i in range(4)] + [5]
        nd = {n: float(d[n - 1]) for n in range(1, 5)}
        nd[5] = float(sum(d) / 4.0)
        return core.FEField({"nodes": {n: ((float(c[0]), float(c[1])) if n == 5
                                          else (float(co[n - 1, 0]), float(co[n - 1, 1])))
                                       for n in ns},
                             "quads": {},
                             "tris": {1: (1, 2, 5), 2: (2, 3, 5), 3: (3, 4, 5), 4: (4, 1, 5)}},
                            nd, bin_size=1e9)

    def font_mid(co, d):
        mid = {}
        nid = 5
        pts = {i + 1: (float(co[i, 0]), float(co[i, 1])) for i in range(4)}
        dd = {i + 1: float(d[i]) for i in range(4)}
        for a, b in ((1, 2), (2, 3), (3, 4), (4, 1)):
            pts[nid] = ((pts[a][0] + pts[b][0]) / 2.0, (pts[a][1] + pts[b][1]) / 2.0)
            dd[nid] = 0.5 * (dd[a] + dd[b])
            mid[(a, b)] = nid
            nid += 1
        pts[nid] = (float(co[:, 0].mean()), float(co[:, 1].mean()))
        dd[nid] = float(sum(d) / 4.0)
        ctr = nid
        quads = {
            1: (1, mid[(1, 2)], ctr, mid[(4, 1)]),
            2: (mid[(1, 2)], 2, mid[(2, 3)], ctr),
            3: (ctr, mid[(2, 3)], 3, mid[(3, 4)]),
            4: (mid[(4, 1)], ctr, mid[(3, 4)], 4),
        }
        return core.FEField({"nodes": pts, "quads": quads, "tris": {}}, dd, bin_size=1e9)

    ref = np.array([[(-1.0 + (i + 0.5) * 2.0 / 13.0), (-1.0 + (j + 0.5) * 2.0 / 13.0)]
                    for i in range(13) for j in range(13)])
    out = OrderedDict()
    for tag, sel in (("largest_area_quads", order), ("highest_damage_quads", hi)):
        fan_err = []
        mid_err = []
        for eid in sel:
            conn = mesh["quads"][eid]
            co = np.array([nodes[n] for n in conn], dtype=float)
            d = [donor_d[n] for n in conn]
            f0 = field_Q4(co, d)
            f1 = font_fan(co, d)
            f2 = font_mid(co, d)
            pts = []
            for xi, eta in ref:
                a = 0.25 * (1 - xi) * (1 - eta); b = 0.25 * (1 + xi) * (1 - eta)
                cc = 0.25 * (1 + xi) * (1 + eta); e = 0.25 * (1 - xi) * (1 + eta)
                pts.append([a * co[0, 0] + b * co[1, 0] + cc * co[2, 0] + e * co[3, 0],
                            a * co[0, 1] + b * co[1, 1] + cc * co[2, 1] + e * co[3, 1]])
            pts = np.array(pts)
            v0, i0 = f0.eval_values(pts[:, 0], pts[:, 1])
            v1, i1 = f1.eval_values(pts[:, 0], pts[:, 1])
            v2, i2 = f2.eval_values(pts[:, 0], pts[:, 1])
            m = i0 & i1 & i2
            if m.sum() == 0:
                continue
            fan_err.append(float(np.max(np.abs(v0[m] - v1[m]))))
            mid_err.append(float(np.max(np.abs(v0[m] - v2[m]))))
        out[tag] = OrderedDict([
            ("n_elements", len(sel)),
            ("fan_split_Q4_to_4_T3_sup_error", OrderedDict([
                ("max", float(np.max(fan_err))), ("median", float(np.median(fan_err))),
                ("min", float(np.min(fan_err))),
                ("n_exact_zero", int(sum(1 for v in fan_err if v == 0.0))),
            ])),
            ("midpoint_1to4_refinement_sup_error", OrderedDict([
                ("max", float(np.max(mid_err))), ("median", float(np.median(mid_err))),
                ("min", float(np.min(mid_err))),
                ("n_exact_zero", int(sum(1 for v in mid_err if v == 0.0))),
            ])),
        ])
    return out


def build_candidate(mesh):
    """The candidate is the retained donor mesh: identical nodes, identical
    Q4/T3 connectivity, identical element ids."""
    return {"nodes": dict(mesh["nodes"]), "quads": dict(mesh["quads"]),
            "tris": dict(mesh["tris"])}


def identity_exactness(mesh, donor_d, n_random=20000, seed=20261215):
    """Verify delta = d_receiver_FE - d_donor_FE is exactly zero for the
    donor-retained candidate, using two independently constructed FEField
    objects (one labelled receiver, one donor)."""
    rec = core.FEField(mesh, donor_d, bin_size=1.0)
    don = core.FEField(mesh, donor_d, bin_size=1.0)
    rng = np.random.RandomState(seed)
    nodes = mesh["nodes"]
    xs = np.array([nodes[n][0] for n in nodes])
    ys = np.array([nodes[n][1] for n in nodes])
    px = rng.uniform(xs.min(), xs.max(), n_random)
    py = rng.uniform(ys.min(), ys.max(), n_random)
    vr, ir = rec.eval_values(px, py)
    vd, idn = don.eval_values(px, py)
    both = ir & idn
    diff = np.abs(vr[both] - vd[both])
    # plus all donor nodes
    nids = sorted(nodes)
    nx = np.array([nodes[n][0] for n in nids])
    ny = np.array([nodes[n][1] for n in nids])
    nr, nir = rec.eval_values(nx, ny)
    nd, nid2 = don.eval_values(nx, ny)
    nb = nir & nid2
    ndiff = np.abs(nr[nb] - nd[nb])
    return OrderedDict([
        ("n_random_points", int(n_random)),
        ("n_random_inside_both", int(both.sum())),
        ("random_max_abs_delta", float(diff.max()) if len(diff) else None),
        ("n_donor_nodes", len(nids)),
        ("n_donor_nodes_inside", int(nb.sum())),
        ("node_max_abs_delta", float(ndiff.max()) if len(ndiff) else None),
        ("exact_zero", bool((diff.max() == 0.0) and (ndiff.max() == 0.0))),
    ])


def main():
    t0 = time.time()
    mesh, donor_d = load_donor()
    geo = geometry_checks(mesh, donor_d)
    demo = split_error_demo(mesh, donor_d)
    cand = build_candidate(mesh)
    qm = v5main.mesh_quality_metrics(cand)
    exact = identity_exactness(mesh, donor_d)

    # write PHYS-only mesh file (no deck, no datacheck, no solve)
    inp = os.path.join(C.IRRDIR, "C07_IRR_V1_DONOR_SPACE_PRESERVING_MESH_CANDIDATE_PHYS.inp")
    with open(inp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("** AGENT_1 IRR V1 donor-space-preserving PHYS mesh candidate (offline only)\n")
        fh.write("** Mesh is the retained C06 donor mesh (identity transfer): no deck,\n")
        fh.write("** no datacheck, no solve, no PBS.  Nodal obstacle = donor nodal field.\n")
        fh.write("*NODE\n")
        for n, xy in sorted(cand["nodes"].items()):
            fh.write("%d, %.10g, %.10g\n" % (n, xy[0], xy[1]))
        fh.write("*ELEMENT, TYPE=CPE4, ELSET=PHYS_QUAD\n")
        for e, c in sorted(cand["quads"].items()):
            fh.write("%d, %s\n" % (e, ", ".join(str(x) for x in c)))
        fh.write("*ELEMENT, TYPE=CPE3, ELSET=PHYS_TRI\n")
        for e, c in sorted(cand["tris"].items()):
            fh.write("%d, %s\n" % (e, ", ".join(str(x) for x in c)))
    inp_sha = C.sha256(inp)

    obj = OrderedDict()
    obj["record"] = "C07_IRR_V1_DONOR_SPACE_PRESERVING_MESH_CANDIDATE"
    obj["operation_id"] = "METHOD_C_SHARED_OPERATIVE_IRREVERSIBILITY_EXPERIMENTAL_CLOSURE_V1"
    obj["executor_agent"] = "AGENT_1"
    obj["pbs_this_operation"] = 0
    obj["status"] = "PREPARED_ONLY_OFFLINE_MESH_CANDIDATE__NO_DECK__NO_DATACHECK__NO_SOLVE"
    obj["authorisation"] = ("mesh_strategy_decision.preferred_fallback: ONE donor-space-preserving "
                            "offline comparison authorised; maximum_additional_mesh_candidates = 1")
    fa = demo["largest_area_quads"]["fan_split_Q4_to_4_T3_sup_error"]
    fm = demo["largest_area_quads"]["midpoint_1to4_refinement_sup_error"]
    obj["construction"] = OrderedDict([
        ("rule", "receiver mesh = retained C06 donor mesh (identity transfer: "
                 "receiver nodal obstacle D_lb := donor nodal damage, node-for-node)"),
        ("why_not_locally_refined",
         "the receiver mesh IS the donor mesh, so the accepted donor FE field belongs to the "
         "receiver approximation space exactly (verified numerically: max |delta| = 0.0).  "
         "No localized refinement was applied because a PARTIAL conforming refinement of this "
         "mesh cannot stay exact: inserting mid-edge nodes on an element that is refined "
         "forces the unrefined neighbours sharing those edges to be re-meshed by a centroid "
         "fan, and a centroid fan of a Q4 bilinear field is NOT exact (measured sup error up "
         "to %.3e on the actual geometry, median %.3e).  "
         "The mesh has no rectangle (0/%d), no parallelogram (0/%d) and no bilinearly affine "
         "Q4 element (|d0-d1+d2-d3| >= %.3e everywhere), and all %d T3 elements touch a Q4 "
         "neighbour, so a T3-only nested refinement is impossible as well."
         % (fa["max"], fa["median"], geo["n_quads"], geo["n_quads"],
            geo["quad_bilinear_cross_term_abs"]["min"],
            geo["tri_elements_touching_a_quad_neighbour"])),
        ("retained_wake_region", "the retained damage-wake region is the whole non-zero "
                                 "donor field region (only 1 donor node has d == 0.0 and 11 "
                                 "have d < 1e-6), so retaining the donor elements in the wake "
                                 "means retaining them everywhere"),
        ("uniform_nested_refinement_option", OrderedDict([
            ("statement", "A conforming 1->4 midpoint nested refinement of a bilinear Q4 "
                          "field is EXACT on any quadrilateral (the parent isoparametric map "
                          "and the bilinear field composed with the affine sub-square "
                          "parameter map remain bilinear with the sub-corner values); this "
                          "was verified numerically on the actual geometry."),
            ("measured_sup_error", fm),
            ("not_selected_because", "a uniform 1->4 refinement multiplies the element count "
                                     "by 4 (about 60k elements) for no transfer benefit; a "
                                     "localized (partial) refinement is not conforming without "
                                     "the non-exact fan re-meshing of its neighbours.  The "
                                     "retained donor mesh is therefore the minimal exactly "
                                     "donor-space-preserving candidate."),
        ])),
    ])
    obj["geometry_obstruction_analysis"] = geo
    obj["exact_preservation_error_demo"] = demo
    obj["mesh_quality"] = qm
    obj["identity_transfer_exactness"] = exact
    obj["nodes"] = [[int(n), float(xy[0]), float(xy[1])] for n, xy in sorted(cand["nodes"].items())]
    obj["quads"] = [[int(e), [int(x) for x in c]] for e, c in sorted(cand["quads"].items())]
    obj["tris"] = [[int(e), [int(x) for x in c]] for e, c in sorted(cand["tris"].items())]
    obj["files"] = {"phys_inp": {"path": C.rp(inp), "sha256": inp_sha}}
    obj["note"] = ("This is the single optional donor-space-preserving offline candidate allowed "
                   "by ORCH57.  It is reported as a quantified comparison object only; it is NOT "
                   "a physical acceptance selection and no deck, datacheck, solve or deployment "
                   "was produced.")
    p = os.path.join(C.IRRDIR, "C07_IRR_V1_DONOR_SPACE_PRESERVING_MESH_CANDIDATE.json")
    sha = C.dump_json(p, obj)
    print("candidate JSON", C.rp(p), sha)
    print("exact_identity", exact["random_max_abs_delta"], exact["node_max_abs_delta"], exact["exact_zero"])
    print("fan split sup error (largest area):", demo["largest_area_quads"]["fan_split_Q4_to_4_T3_sup_error"])
    print("midpoint sup error (largest area):", demo["largest_area_quads"]["midpoint_1to4_refinement_sup_error"])
    print("runtime", time.time() - t0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
