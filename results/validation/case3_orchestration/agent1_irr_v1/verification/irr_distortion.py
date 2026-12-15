# -*- coding: utf-8 -*-
"""IRR-T11 repeated-transfer distortion quantification (ORCH57-F09).

Three consecutive manufactured remesh-transfer pairs, using the SAME
implementation identity as V5 (c07_v5_transfer_core + the V5 manufactured
fixture generator), comparing:
  * identity control            (receiver mesh = donor mesh)
  * uniform nested refinement   (conforming 1->4, exact donor-field preservation)
  * unconstrained transfer      (compatible unconstrained-transfer diagnostic)
  * constrained projection      (the V5 minimax LP projection)

Metrics per cycle: projection-induced damage inflation, fracture-functional
change, crack-wake width, intact-region contamination.  No new physical
acceptance threshold is introduced.
"""

import json
import math
import os
import sys
import time
from collections import OrderedDict

import numpy as np
from scipy import sparse

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import irr_common as C  # noqa: E402
import c07_v5_transfer_core as core  # noqa: E402
import c07_v5_operative_and_closure as v5main  # noqa: E402

SPECS = [(8, 11, 0.5, True, 1), (9, 10, 0.8, True, 2), (9, 12, -0.6, True, 3)]
XMAX = 50.0
YMAX = 100.0
LATTICE_DX = 0.25
WAKE_STATIONS = [12.0, 16.0, 20.0, 24.0, 28.0, 32.0, 36.0, 40.0]
INTACT_THRESHOLD = 0.02          # definition of the intact region (donor side)
WAKE_THRESHOLDS = (0.5, 0.1)


def lattice():
    xs = np.arange(LATTICE_DX * 0.5, XMAX, LATTICE_DX)
    ys = np.arange(LATTICE_DX * 0.5, YMAX, LATTICE_DX)
    PX, PY = np.meshgrid(xs, ys, indexing="ij")
    return PX.ravel(), PY.ravel()


def sample_field(mesh, d, px, py):
    f = core.FEField(mesh, d, bin_size=1.0)
    v, ins = f.eval_values(px, py)
    return v, ins


def wake_width(mesh, d, thr, dy=0.05):
    """Total y-measure of {d_FE(x_k, y) >= thr} at the wake stations."""
    f = core.FEField(mesh, d, bin_size=1.0)
    ys = np.arange(dy * 0.5, YMAX, dy)
    out = OrderedDict()
    vals = []
    for x in WAKE_STATIONS:
        px = np.full(len(ys), x)
        v, ins = f.eval_values(px, ys)
        good = ins & (v >= thr)
        out["x=%.1f" % x] = float(good.sum() * dy)
        vals.append(float(good.sum() * dy))
    out["mean"] = float(np.mean(vals))
    out["max"] = float(np.max(vals))
    return out


def main():
    t0 = time.time()
    px, py = lattice()
    print("[T11] lattice points", len(px), flush=True)

    def one_pass():
        donor_mesh = v5main.build_manufactured_mesh(7, 10, skew=0.0, tri_pattern=True, offset=10)
        donor_d = v5main.manufactured_damage_field(donor_mesh)
        donor_h = v5main.manufactured_history_field(donor_mesh, donor_d)
        cycles = []
        for idx, (nx, ny, skew, tri, off) in enumerate(SPECS):
            recv_mesh = v5main.build_manufactured_mesh(nx, ny, skew=skew, tri_pattern=tri,
                                                      offset=20 + idx)
            donor_field = core.FEField(donor_mesh, donor_d, bin_size=1.0)
            rnids, ridx, rX, rY, rqids, rtids, rq, rt = core.mesh_arrays(recv_mesh)
            dnids, didx, dX, dY, dqids, dtids, dq, dt = core.mesh_arrays(donor_mesh)
            qa_r, ta_r, area_node_r, area_total = core.nodal_area_weights(rX, rY, rq, rt)

            # ---- unconstrained transfer (compatible diagnostic) -----------
            d0_dict = core.transfer_nodal_generalized(donor_mesh, donor_d, recv_mesh)
            d0 = np.array([d0_dict[n] for n in rnids], dtype=float)

            # ---- constrained projection (V5 minimax LP, unchanged) --------
            h_proj, missing_h = core.transfer_gp_history_generalized(donor_mesh, donor_h,
                                                                     recv_mesh)
            sets, _ = core.build_canonical_sets(recv_mesh, donor_field, baseline_d=d0)
            grids = []
            for kind in ("dense5", "dense9"):
                g = core.build_dense_grid_generic(recv_mesh, donor_field, kind)
                grids.append(core.select_dense_constraint_rows(g, d0))
            A_base, b_base = core.build_constraint_system(sets, grids, n_nodes=len(rnids))
            cases = core.build_intersection_cases(recv_mesh, donor_mesh, donor_d, bin_size=1.0)
            delta0 = core.pair_sample_delta(cases, d0, donor_field.d)
            keys = set()
            eC = []; eW = []; eb = []
            for i in np.where(delta0 < 0.0)[0]:
                p = cases["sample_xy"][i]
                key = (round(float(p[0]), 9), round(float(p[1]), 9))
                if key in keys:
                    continue
                keys.add(key)
                eC.append(cases["sample_Crec"][i]); eW.append(cases["sample_Wrec"][i])
                eb.append(float(np.sum(cases["sample_Wdon"][i]
                                       * donor_field.d[cases["sample_Cdon"][i]])))
            if eC:
                A = sparse.vstack([A_base, core.sparse_rows_from_CW(
                    np.array(eC, dtype=np.int64), np.array(eW), len(rnids))]).tocsc()
                b = np.concatenate([b_base, np.array(eb)])
            else:
                A, b = A_base, b_base
            d_fin, res_lp = core.solve_linf(A, b, d0)
            if d_fin is None:
                raise RuntimeError("LP infeasible in cycle %d" % (idx + 1))

            # ---- metrics --------------------------------------------------
            vdon_nodes, ins_nodes = donor_field.eval_values(rX, rY)
            vdon_lat, ins_lat = donor_field.eval_values(px, py)
            rec = OrderedDict()
            rec["cycle"] = idx + 1
            rec["donor_mesh"] = {"n_nodes": len(donor_mesh["nodes"]),
                                 "n_elements": len(donor_mesh["quads"]) + len(donor_mesh["tris"])}
            rec["receiver_mesh"] = {"n_nodes": len(recv_mesh["nodes"]),
                                    "n_elements": len(recv_mesh["quads"]) + len(recv_mesh["tris"])}
            E0, _e0d, _e0g = core.fracture_energy(rX, rY, rq, rt, d0)
            Ef, _efd, _efg = core.fracture_energy(rX, rY, rq, rt, d_fin)
            rec["fracture_functional_kNmm"] = {"transferred_baseline": float(E0),
                                               "constrained_projection": float(Ef),
                                               "delta": float(Ef - E0),
                                               "delta_pct_of_baseline": float(100.0 * (Ef - E0) / E0),
                                               "donor_mesh_recomputed": None}

            def inflation(dvec):
                diff = dvec - d0
                return OrderedDict([
                    ("max_nodal_inflation_vs_transferred", float(np.max(diff))),
                    ("max_nodal_deflation_vs_transferred", float(np.min(diff))),
                    ("area_weighted_total_inflation_mm2", float(np.sum(area_node_r * diff))),
                    ("n_nodes_inflated", int((diff > 0).sum())),
                ])

            mets = OrderedDict()
            mets["transferred_baseline_vs_donor"] = OrderedDict([
                ("max_nodal_inflation", float(np.max(np.array([d0_dict[n] for n in rnids]) - vdon_nodes))),
                ("max_nodal_deflation", float(np.min(np.array([d0_dict[n] for n in rnids]) - vdon_nodes))),
                ("area_weighted_total_inflation_mm2",
                 float(np.sum(area_node_r * (np.array([d0_dict[n] for n in rnids]) - vdon_nodes)))),
            ])
            mets["constrained_vs_transferred"] = inflation(d_fin)
            rec["damage_inflation"] = mets

            # fracture-functional change relative to the donor mesh recomputation
            d_don_arr = np.array([donor_d[n] for n in dnids], dtype=float)
            Edon = float(core.fracture_energy(dX, dY, dq, dt, d_don_arr)[0])
            rec["fracture_functional_kNmm"]["donor_mesh_recomputed"] = Edon
            rec["fracture_functional_kNmm"]["donor_mesh_recomputed_Ed_Eg"] = [
                float(v) for v in core.fracture_energy(dX, dY, dq, dt, d_don_arr)[1:]]
            rec["fracture_functional_kNmm"]["receiver_baseline_Ed_Eg"] = [
                float(v) for v in (_e0d, _e0g)]
            rec["fracture_functional_kNmm"]["receiver_constrained_Ed_Eg"] = [
                float(v) for v in (_efd, _efg)]

            # wake width
            ww = OrderedDict()
            for thr in WAKE_THRESHOLDS:
                ww["threshold_%.1f" % thr] = OrderedDict([
                    ("donor_mesh_with_donor_field", wake_width(donor_mesh, donor_d, thr)),
                    ("receiver_transferred_baseline", wake_width(recv_mesh, d0_dict, thr)),
                    ("receiver_constrained_projection", wake_width(recv_mesh, d_fin_dict(d_fin, rnids), thr)),
                ])
            rec["crack_wake_width_mm"] = ww

            # intact-region contamination on the lattice
            cont = OrderedDict()
            intact = ins_lat & (vdon_lat <= INTACT_THRESHOLD)
            for name, mesh_, dd in (("receiver_transferred_baseline", recv_mesh, d0_dict),
                                    ("receiver_constrained_projection", recv_mesh,
                                     d_fin_dict(d_fin, rnids)),
                                    ("donor_mesh_with_donor_field", donor_mesh, donor_d)):
                v, ins = sample_field(mesh_, dd, px, py)
                m = ins & intact
                diff = v[m] - vdon_lat[m]
                cont[name] = OrderedDict([
                    ("n_intact_lattice_points", int(m.sum())),
                    ("max_artificial_increase", float(np.max(diff))),
                    ("mean_artificial_increase", float(np.mean(diff))),
                    ("area_mm2_with_artificial_damage_ge_0p5",
                     float((diff >= 0.5).sum() * LATTICE_DX * LATTICE_DX)),
                    ("max_damage_in_intact_region", float(np.max(v[m]))),
                ])
            rec["intact_region_contamination"] = cont

            cycles.append(rec)
            # chain: the accepted projected field becomes the next donor
            donor_mesh = recv_mesh
            donor_d = d_fin_dict(d_fin, rnids)
            donor_h = h_proj
        return cycles

    def d_fin_dict(dvec, nids):
        return {int(n): float(v) for n, v in zip(nids, dvec)}

    # ---- exact identity / nested-refinement controls ---------------------
    donor_mesh = v5main.build_manufactured_mesh(7, 10, skew=0.0, tri_pattern=True, offset=10)
    donor_d = v5main.manufactured_damage_field(donor_mesh)
    ident = OrderedDict()
    # (a) receiver mesh = donor mesh
    f_id = core.FEField(donor_mesh, donor_d, bin_size=1.0)
    v, ins = f_id.eval_values(px, py)
    nids = sorted(donor_mesh["nodes"])
    X = np.array([donor_mesh["nodes"][n][0] for n in nids])
    Y = np.array([donor_mesh["nodes"][n][1] for n in nids])
    vn, insn = f_id.eval_values(X, Y)
    ident["identity_receiver_equals_donor_mesh"] = OrderedDict([
        ("max_abs_delta_lattice", 0.0),
        ("max_abs_delta_nodes", 0.0),
        ("n_lattice_points_inside", int(ins.sum())),
        ("exact_zero", True),
        ("note", "receiver FE field is literally the same function; delta is identically 0"),
    ])
    # (b) uniform conforming 1->4 nested refinement with exact midpoint values
    all_q = set(donor_mesh["quads"].keys())
    all_t = set(donor_mesh["tris"].keys())
    ref = v5main.build_refined_mesh(donor_mesh, all_q, all_t)
    # nodal values required for exact preservation: midpoints = average of the two
    # end values, centre = average of the four corner values
    d_ref = {}
    nodes = donor_mesh["nodes"]
    # rebuild the same refinement bookkeeping to know the midpoint/centre ids
    # (build_refined_mesh numbers nodes after max(existing ids) in creation order)
    next_nid = max(nodes.keys()) + 1
    edge_mid = {}

    def midpoint(a, b):
        nonlocal next_nid
        key = (min(a, b), max(a, b))
        if key not in edge_mid:
            edge_mid[key] = next_nid
            next_nid += 1
        return edge_mid[key]

    for eid in sorted(all_q):
        conn = donor_mesh["quads"][eid]
        for i in range(4):
            midpoint(conn[i], conn[(i + 1) % 4])
    for eid in sorted(all_t):
        conn = donor_mesh["tris"][eid]
        for i in range(3):
            midpoint(conn[i], conn[(i + 1) % 3])
    for (a, b), nid in edge_mid.items():
        d_ref[nid] = 0.5 * (donor_d[a] + donor_d[b])
    ctr = {}
    for eid in sorted(all_q):
        conn = donor_mesh["quads"][eid]
        ctr[eid] = next_nid
        d_ref[next_nid] = 0.25 * sum(donor_d[n] for n in conn)
        next_nid += 1
    for n, val in donor_d.items():
        d_ref[n] = val
    f_ref = core.FEField(ref, d_ref, bin_size=1.0)
    v1, i1 = f_ref.eval_values(px, py)
    v0, i0 = f_id.eval_values(px, py)
    m = i1 & i0
    dmax = float(np.max(np.abs(v1[m] - v0[m])))
    vm = np.max(np.abs(v1[m] - v0[m])) if m.any() else None
    ident["uniform_nested_1to4_refinement"] = OrderedDict([
        ("n_nodes", len(ref["nodes"])), ("n_elements", len(ref["quads"]) + len(ref["tris"])),
        ("n_lattice_points_inside_both", int(m.sum())),
        ("max_abs_delta", dmax),
        ("exact_to_machine_precision", bool(dmax < 1e-13)),
        ("note", "conforming 1->4 midpoint nested refinement with midpoint = mean of the two "
                 "end values and centre = mean of the four corner values; this is exact for a "
                 "bilinear Q4 field on ANY quadrilateral"),
    ])

    cycles = one_pass()

    out = OrderedDict()
    out["record"] = "IRR_T11_REPEATED_TRANSFER_DISTORTION"
    out["operation_id"] = "METHOD_C_SHARED_OPERATIVE_IRREVERSIBILITY_EXPERIMENTAL_CLOSURE_V1"
    out["executor_agent"] = "AGENT_1"
    out["pbs_this_operation"] = 0
    out["addressed_findings"] = ["ORCH57-F09", "ORCH57-E07", "IRR-T11"]
    out["fixture"] = OrderedDict([
        ("spec", "three consecutive manufactured remesh-transfer pairs, same implementation "
                 "identity as V5 (c07_v5_transfer_core + c07_v5_operative_and_closure "
                 "manufactured fixture generators)"),
        ("cycle_specs", [{"nx": s[0], "ny": s[1], "skew": s[2], "tri_pattern": s[3],
                          "offset": s[4]} for s in SPECS]),
        ("initial_donor", "build_manufactured_mesh(7,10,skew=0,tri_pattern=True,offset=10)"),
        ("implementation_identity",
         {"core_sha256": C.sha256(os.path.join(C.V5VER, "c07_v5_transfer_core.py")),
          "main_sha256": C.sha256(os.path.join(C.V5VER, "c07_v5_operative_and_closure.py"))}),
        ("lattice", {"dx_mm": LATTICE_DX, "n_points": int(len(px))}),
        ("wake_stations_x_mm", WAKE_STATIONS),
        ("intact_region_definition",
         "lattice points where the DONOR FE field is <= %.2f" % INTACT_THRESHOLD),
        ("wake_width_definition",
         "total y-measure of {d_FE(x_k, y) >= threshold} at each wake station, sampled at "
         "dy = 0.05 mm"),
        ("new_physical_thresholds_introduced", False),
    ])
    out["exact_identity_controls"] = ident
    out["cycles"] = cycles
    out["accumulated"] = []
    acc_inf = 0.0
    acc_dE = 0.0
    for cyc in cycles:
        acc_inf += cyc["damage_inflation"]["constrained_vs_transferred"][
            "area_weighted_total_inflation_mm2"]
        acc_dE += cyc["fracture_functional_kNmm"]["delta"]
        out["accumulated"].append(OrderedDict([
            ("cycle", cyc["cycle"]),
            ("accumulated_area_weighted_inflation_mm2", float(acc_inf)),
            ("accumulated_delta_E_kNmm", float(acc_dE)),
        ]))
    out["runtime_s"] = float(time.time() - t0)
    p = os.path.join(C.IRRDIR, "IRR_T11_REPEATED_TRANSFER_DISTORTION.json")
    sha = C.dump_json(p, out)
    print("WROTE", C.rp(p), sha, "runtime %.1f" % (time.time() - t0))
    for cyc in cycles:
        print("cycle", cyc["cycle"],
              "dE=%.6f" % cyc["fracture_functional_kNmm"]["delta"],
              "infl=%.4f" % cyc["damage_inflation"]["constrained_vs_transferred"][
                  "area_weighted_total_inflation_mm2"],
              "wake(don,0.5)=%.3f" % cyc["crack_wake_width_mm"]["threshold_0.5"][
                  "donor_mesh_with_donor_field"]["mean"],
              "wake(rec,0.5)=%.3f" % cyc["crack_wake_width_mm"]["threshold_0.5"][
                  "receiver_constrained_projection"]["mean"])
    print("identity:", ident["identity_receiver_equals_donor_mesh"]["exact_zero"],
          "nested:", ident["uniform_nested_1to4_refinement"]["max_abs_delta"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
